from __future__ import annotations

import argparse
import atexit
import csv
import json
import os
import queue
import re
import sys
import threading
import time
import wave
import weakref
from collections import Counter, deque
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np


def save_wav(path: Path | str, audio: np.ndarray, sample_rate: int = 16000) -> Path:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    arr = np.asarray(audio)
    if arr.ndim > 1:
        arr = arr[:, 0]
    if arr.size == 0:
        pcm16 = np.zeros(0, dtype="<i2")
    elif np.issubdtype(arr.dtype, np.floating):
        pcm16 = np.round(np.clip(arr, -1.0, 1.0) * 32767.0).astype("<i2")
    else:
        pcm16 = np.clip(arr.astype(np.int64), -32768, 32767).astype("<i2")

    tmp_path = out_path.with_name(f".{out_path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(max(1, int(sample_rate)))
            wf.writeframes(pcm16.tobytes())
        os.replace(tmp_path, out_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
    return out_path


class TraceLogger:

    def __init__(
        self,
        log_path: Path | str,
        max_bytes: int = 5 * 1024 * 1024,
        backup_count: int = 2,
        recent_maxlen: int = 50,
    ):
        self.log_path = Path(log_path)
        self.max_bytes = max(1024, int(max_bytes))
        self.backup_count = max(0, int(backup_count))
        self._lock = threading.Lock()
        self._recent: deque[dict[str, Any]] = deque(maxlen=max(1, int(recent_maxlen)))

    def _rotate_unlocked(self):
        if not self.log_path.exists():
            return
        try:
            if self.log_path.stat().st_size < self.max_bytes:
                return
        except OSError:
            return

        if self.backup_count <= 0:
            try:
                self.log_path.unlink()
            except OSError:
                pass
            return

        for idx in range(self.backup_count, 1, -1):
            src = Path(f"{self.log_path}.{idx - 1}")
            dst = Path(f"{self.log_path}.{idx}")
            if src.exists():
                try:
                    os.replace(src, dst)
                except OSError:
                    pass
        try:
            os.replace(self.log_path, Path(f"{self.log_path}.1"))
        except OSError:
            pass

    def log_event(self, event: dict[str, Any]) -> dict[str, Any]:
        rec = dict(event)
        rec.setdefault("ts", datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3])
        line = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
        with self._lock:
            self._recent.append(rec)
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                self._rotate_unlocked()
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
                    f.flush()
            except Exception:
                pass
        return rec

    def get_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        lim = max(1, int(limit))
        with self._lock:
            if self._recent:
                return list(self._recent)[-lim:]
            disk_items: deque[dict[str, Any]] = deque(maxlen=lim)
            if self.log_path.exists():
                try:
                    with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                        for raw_line in f:
                            s = raw_line.strip()
                            if not s:
                                continue
                            try:
                                obj = json.loads(s)
                                if isinstance(obj, dict):
                                    disk_items.append(obj)
                            except json.JSONDecodeError:
                                continue
                except OSError:
                    pass
            return list(disk_items)


def _env_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() not in ("0", "false", "no", "off", "")


def _clamp_max_files(value: int | None) -> int:
    if value is None:
        raw = os.environ.get("MASHA_DEBUG_AUDIO_MAX", "15")
        try:
            value = int(raw)
        except ValueError:
            value = 15
    return max(1, min(50, int(value)))


class DebugAudioRingBuffer:

    def __init__(
        self,
        audio_dir: Path | str,
        max_files: int | None = None,
        enabled: bool | None = None,
    ):
        self.audio_dir = Path(audio_dir)
        self.max_files = _clamp_max_files(max_files)
        self.enabled = _env_bool("MASHA_DEBUG_AUDIO", True) if enabled is None else bool(enabled)
        self._lock = threading.Lock()
        self._done_cv = threading.Condition(self._lock)
        self._pending = 0
        self._last_ms = 0
        self._queue: queue.Queue[tuple[Path, np.ndarray, int] | None] = queue.Queue(maxsize=16)

        self._worker = threading.Thread(target=self._writer_loop, name="DebugAudioWriter", daemon=True)
        self._worker.start()

        self_ref = weakref.ref(self)
        atexit.register(lambda: (buf := self_ref()) is not None and buf.flush(1.5))

    def set_enabled(self, flag: bool):
        with self._lock:
            self.enabled = bool(flag)

    def _next_filename_unlocked(self, tag: str) -> str:
        clean_tag = re.sub(r"[^a-zA-Z0-9_-]", "", str(tag or "ok"))[:24] or "ok"
        now_ms = int(time.time() * 1000)
        if now_ms <= self._last_ms:
            now_ms = self._last_ms + 1
        self._last_ms = now_ms
        dt = datetime.fromtimestamp(now_ms / 1000.0)
        ms_part = now_ms % 1000
        return f"mic_{dt.strftime('%Y%m%d_%H%M%S')}_{ms_part:03d}_{clean_tag}.wav"

    def _prune_unlocked(self):
        if not self.audio_dir.exists():
            return
        files = sorted(self.audio_dir.glob("mic_*.wav"), key=lambda p: p.name)
        excess = len(files) - self.max_files
        for p in files[: max(0, excess)]:
            try:
                p.unlink()
            except OSError:
                pass

    def _writer_loop(self):
        while True:
            item = self._queue.get()
            if item is None:
                self._queue.task_done()
                break
            target_path, audio_copy, sr = item
            try:
                save_wav(target_path, audio_copy, sr)
                with self._lock:
                    self._prune_unlocked()
            except Exception:
                pass
            finally:
                with self._lock:
                    self._pending = max(0, self._pending - 1)
                    if self._pending == 0:
                        self._done_cv.notify_all()
                self._queue.task_done()

    def enqueue_save(self, audio: np.ndarray, sample_rate: int = 16000, tag: str = "ok") -> str | None:
        if audio is None:
            return None
        arr = np.asarray(audio)
        if arr.size == 0:
            return None
        audio_copy = arr.copy()
        with self._lock:
            if not self.enabled:
                return None
            fname = self._next_filename_unlocked(tag)
            target_path = self.audio_dir / fname
            try:
                self._queue.put_nowait((target_path, audio_copy, int(sample_rate)))
                self._pending += 1
                return fname
            except queue.Full:
                return None

    def flush(self, timeout: float = 2.0) -> bool:
        deadline = time.monotonic() + max(0.05, float(timeout))
        with self._lock:
            while self._pending > 0:
                rem = deadline - time.monotonic()
                if rem <= 0:
                    return False
                self._done_cv.wait(timeout=rem)
        return True

    def list_files(self) -> list[dict[str, Any]]:
        if not self.audio_dir.exists():
            return []
        files = sorted(self.audio_dir.glob("mic_*.wav"), key=lambda p: p.name, reverse=True)
        out = []
        for p in files:
            try:
                st = p.stat()
                out.append(
                    {
                        "name": p.name,
                        "size_bytes": int(st.st_size),
                        "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    }
                )
            except OSError:
                continue
        return out

    def clear(self) -> int:
        while True:
            try:
                item = self._queue.get_nowait()
                if item is None:
                    self._queue.put_nowait(None)
                    self._queue.task_done()
                    break
                with self._lock:
                    self._pending = max(0, self._pending - 1)
                    if self._pending == 0:
                        self._done_cv.notify_all()
                self._queue.task_done()
            except queue.Empty:
                break
        self.flush(timeout=1.5)
        removed = 0
        if self.audio_dir.exists():
            for p in list(self.audio_dir.glob("mic_*.wav")) + list(self.audio_dir.glob(".*.tmp")):
                is_wav = p.name.endswith(".wav")
                try:
                    p.unlink()
                    if is_wav:
                        removed += 1
                except OSError:
                    pass
        return removed


class DiagnosticsManager:

    def __init__(self, base_dir: Path | str):
        self.base_dir = Path(base_dir)
        self.logs_dir = self.base_dir / "logs"
        self.trace = TraceLogger(self.logs_dir / "trace.jsonl")
        self.audio = DebugAudioRingBuffer(self.logs_dir / "debug_audio")

    def flush(self, timeout: float = 2.0) -> bool:
        return self.audio.flush(timeout=timeout)


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    if len(s) == 1:
        return float(s[0])
    idx = (len(s) - 1) * (q / 100.0)
    lo = int(idx)
    hi = min(len(s) - 1, lo + 1)
    frac = idx - lo
    return float(s[lo] * (1.0 - frac) + s[hi] * frac)


def _safe_float(val: Any) -> float | None:
    try:
        v = float(val)
        return v if np.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def summarize_metrics(base_dir: Path | str) -> dict[str, Any]:
    root = Path(base_dir)
    csv_path = root / "metrics_v3.csv"
    trace_path = root / "logs" / "trace.jsonl"

    csv_rows: list[dict[str, Any]] = []
    if csv_path.exists():
        try:
            with open(csv_path, "r", encoding="utf-8", errors="replace", newline="") as f:
                reader = csv.reader(f)
                for row in reader:
                    if not row or len(row) < 7:
                        continue
                    if row[0].strip().lower() == "timestamp":
                        continue
                    t_stt = _safe_float(row[3])
                    t_ttfa = _safe_float(row[4])
                    t_speech = _safe_float(row[5])
                    t_total = _safe_float(row[6])
                    if t_ttfa is None or t_total is None:
                        continue
                    csv_rows.append(
                        {
                            "ts": row[0].strip(),
                            "user": row[1].strip(),
                            "answer": row[2].strip(),
                            "t_stt_sec": round(t_stt or 0.0, 3),
                            "ttfa_sec": round(t_ttfa, 3),
                            "speech_sec": round(t_speech or 0.0, 3),
                            "total_sec": round(t_total, 3),
                        }
                    )
        except OSError:
            pass

    trace_turns: list[dict[str, Any]] = []
    audio_drop_counts: Counter[str] = Counter()
    if trace_path.exists():
        try:
            with open(trace_path, "r", encoding="utf-8", errors="replace") as f:
                for raw in f:
                    s = raw.strip()
                    if not s:
                        continue
                    try:
                        obj = json.loads(s)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(obj, dict):
                        continue
                    kind = obj.get("kind")
                    if kind == "turn":
                        trace_turns.append(obj)
                    elif kind == "audio_drop":
                        reason = str(obj.get("reason") or "unknown")
                        audio_drop_counts[reason] += 1
        except OSError:
            pass

    ttfa_vals = [r["ttfa_sec"] for r in csv_rows]
    stt_vals = [r["t_stt_sec"] for r in csv_rows]
    speech_vals = [r["speech_sec"] for r in csv_rows]
    total_vals = [r["total_sec"] for r in csv_rows]

    if not ttfa_vals and trace_turns:
        for tr in trace_turns:
            t_ttfa = _safe_float(tr.get("ttfa_sec"))
            t_stt = _safe_float(tr.get("stt_sec"))
            t_speech = _safe_float(tr.get("speech_dur_sec"))
            t_total = _safe_float(tr.get("total_sec"))
            if t_ttfa is not None:
                ttfa_vals.append(t_ttfa)
            if t_stt is not None:
                stt_vals.append(t_stt)
            if t_speech is not None:
                speech_vals.append(t_speech)
            if t_total is not None:
                total_vals.append(t_total)

    failover_count = 0
    tts_sources: Counter[str] = Counter()
    fact_blocks: Counter[str] = Counter()
    trace_by_key: dict[tuple[str, str], dict[str, Any]] = {}

    for tr in trace_turns:
        llm = tr.get("llm") or {}
        if llm.get("failover_used"):
            failover_count += 1
        blk = llm.get("blocked_fact_reason")
        if blk:
            fact_blocks[str(blk)] += 1
        for ch in tr.get("tts_chunks") or []:
            src = str(ch.get("source") or "unknown")
            tts_sources[src] += 1
        ts_sec = str(tr.get("ts", ""))[:19]
        usr = str(tr.get("user_text", ""))[:80]
        trace_by_key[(ts_sec, usr)] = tr

    total_trace_turns = len(trace_turns)
    failover_rate = round(failover_count / total_trace_turns, 4) if total_trace_turns > 0 else 0.0

    enriched_rows = []
    for r in csv_rows:
        tr = trace_by_key.get((r["ts"][:19], r["user"][:80]))
        item = dict(r)
        if tr:
            llm = tr.get("llm") or {}
            chunks = tr.get("tts_chunks") or []
            item["engine"] = llm.get("engine") or ""
            item["failover_used"] = bool(llm.get("failover_used", False))
            item["ttft_sec"] = _safe_float(llm.get("ttft_sec"))
            item["tts1_source"] = chunks[0].get("source") if chunks else None
            item["blocked_fact_reason"] = llm.get("blocked_fact_reason")
            item["wav_file"] = (tr.get("audio") or {}).get("wav_file")
        else:
            item["engine"] = ""
            item["failover_used"] = False
            item["ttft_sec"] = None
            item["tts1_source"] = None
            item["blocked_fact_reason"] = None
            item["wav_file"] = None
        enriched_rows.append(item)

    if enriched_rows:
        slowest = sorted(enriched_rows, key=lambda x: x["ttfa_sec"], reverse=True)[:10]
        recent_series = enriched_rows[-30:]
    else:
        fallback_rows = []
        for tr in trace_turns:
            llm = tr.get("llm") or {}
            chunks = tr.get("tts_chunks") or []
            fallback_rows.append(
                {
                    "ts": str(tr.get("ts", ""))[:19],
                    "user": str(tr.get("user_text", "")),
                    "answer": str(tr.get("answer_text", "")),
                    "t_stt_sec": round(_safe_float(tr.get("stt_sec")) or 0.0, 3),
                    "ttfa_sec": round(_safe_float(tr.get("ttfa_sec")) or 0.0, 3),
                    "speech_sec": round(_safe_float(tr.get("speech_dur_sec")) or 0.0, 3),
                    "total_sec": round(_safe_float(tr.get("total_sec")) or 0.0, 3),
                    "engine": llm.get("engine") or "",
                    "failover_used": bool(llm.get("failover_used", False)),
                    "ttft_sec": _safe_float(llm.get("ttft_sec")),
                    "tts1_source": chunks[0].get("source") if chunks else None,
                    "blocked_fact_reason": llm.get("blocked_fact_reason"),
                    "wav_file": (tr.get("audio") or {}).get("wav_file"),
                }
            )
        slowest = sorted(fallback_rows, key=lambda x: x["ttfa_sec"], reverse=True)[:10]
        recent_series = fallback_rows[-30:]

    return {
        "total_csv_turns": len(csv_rows),
        "total_trace_turns": total_trace_turns,
        "total_audio_drops": int(sum(audio_drop_counts.values())),
        "ttfa": {
            "count": len(ttfa_vals),
            "p50": round(_percentile(ttfa_vals, 50), 3),
            "p90": round(_percentile(ttfa_vals, 90), 3),
            "avg": round(sum(ttfa_vals) / len(ttfa_vals), 3) if ttfa_vals else 0.0,
            "max": round(max(ttfa_vals), 3) if ttfa_vals else 0.0,
            "min": round(min(ttfa_vals), 3) if ttfa_vals else 0.0,
        },
        "stt_avg": round(sum(stt_vals) / len(stt_vals), 3) if stt_vals else 0.0,
        "speech_avg": round(sum(speech_vals) / len(speech_vals), 3) if speech_vals else 0.0,
        "total_latency_avg": round(sum(total_vals) / len(total_vals), 3) if total_vals else 0.0,
        "failover_count": failover_count,
        "failover_rate": failover_rate,
        "tts_sources": dict(tts_sources),
        "fact_guard_blocks": dict(fact_blocks),
        "audio_drops": dict(audio_drop_counts),
        "slowest_turns": slowest,
        "recent_series": recent_series,
    }


def main(argv: list[str] | None = None) -> int:
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Диагностика и сводка метрик Маши V4")
    parser.add_argument("--dir", default=str(Path(__file__).resolve().parent.parent), help="Корневая папка Masha_DeployV4.0.0")
    parser.add_argument("--json", action="store_true", help="Вывести сводку в JSON")
    parser.add_argument("--last", type=int, default=10, help="Сколько последних реплик/трасс показать")
    args = parser.parse_args(argv)

    root = Path(args.dir)
    summary = summarize_metrics(root)
    trace_logger = TraceLogger(root / "logs" / "trace.jsonl")
    audio_buf_dir = root / "logs" / "debug_audio"
    wavs = (
        sorted(audio_buf_dir.glob("mic_*.wav"), key=lambda p: p.name, reverse=True)
        if audio_buf_dir.exists()
        else []
    )

    if args.json:
        payload = {
            "summary": summary,
            "recent_traces": trace_logger.get_recent(limit=max(1, args.last)),
            "debug_audio_count": len(wavs),
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    t = summary["ttfa"]
    print(f"=== СВОДКА ДИАГНОСТИКИ ({root}) ===")
    print(f"Реплик в metrics_v3.csv: {summary['total_csv_turns']} | В trace.jsonl: {summary['total_trace_turns']} | Отсевов аудио: {summary['total_audio_drops']}")
    print(f"TTFA (с): p50={t['p50']:.3f}, p90={t['p90']:.3f}, avg={t['avg']:.3f}, max={t['max']:.3f}")
    print(f"STT avg: {summary['stt_avg']:.3f}с | Речь avg: {summary['speech_avg']:.3f}с | Failover Ultra->Lightning: {summary['failover_count']} ({summary['failover_rate']*100:.1f}%)")
    if summary["tts_sources"]:
        print(f"Источники TTS чанков: {summary['tts_sources']}")
    if summary["fact_guard_blocks"]:
        print(f"Блокировки Fact Guard: {summary['fact_guard_blocks']}")
    if summary["audio_drops"]:
        print(f"Отсевы микрофона: {summary['audio_drops']}")
    print(f"Файлов в кольцевом буфере debug_audio: {len(wavs)}")
    print(f"\nПоследние {min(args.last, len(summary['recent_series']))} реплик:")
    for r in summary["recent_series"][-max(1, args.last):]:
        print(f"  [{r['ts']}] TTFA={r['ttfa_sec']:.2f}с | '{r['user'][:40]}' -> '{r['answer'][:55]}'")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
