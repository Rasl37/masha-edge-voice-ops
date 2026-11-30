import os
import re
import sys
import gc
import csv
import time
import random
import queue
import threading
import logging
from collections import deque
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime
import warnings

os.environ["TRANSFORMERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")

import numpy as np
import cv2
import sounddevice as sd

if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if sys.stdin.encoding and sys.stdin.encoding.lower() != 'utf-8':
    sys.stdin.reconfigure(encoding='utf-8', errors='replace')


def _disable_console_quick_edit():
    if os.name != "nt":
        return
    try:
        import ctypes
        k32 = ctypes.windll.kernel32
        h_in = k32.GetStdHandle(-10)
        if not h_in or h_in == -1:
            return
        mode = ctypes.c_uint32()
        if k32.GetConsoleMode(h_in, ctypes.byref(mode)):
            k32.SetConsoleMode(h_in, (mode.value & ~0x0040) | 0x0080)
    except Exception:
        pass


_disable_console_quick_edit()

LOG_FILE = Path(__file__).resolve().parent / "masha.log"
_orig_stdout = sys.stdout
_log_formatter = logging.Formatter('%(asctime)s [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
_file_handler = RotatingFileHandler(str(LOG_FILE), maxBytes=5 * 1024 * 1024, backupCount=3, encoding='utf-8')
_file_handler.setFormatter(_log_formatter)
_recent_log_lines = deque(maxlen=30)
_recent_logs_lock = threading.Lock()


class _ConsoleTee:

    def __init__(self, stream, file_handler: RotatingFileHandler):
        self._stream = stream
        self._file_handler = file_handler
        self._lock = threading.Lock()
        self._buf = ""

    def _emit_line(self, line: str):
        clean = line.strip()
        if not clean:
            return
        try:
            ts = datetime.now().strftime("%H:%M:%S")
            with _recent_logs_lock:
                _recent_log_lines.append(f"[{ts}] {clean}")
        except Exception:
            pass
        try:
            rec = logging.LogRecord("masha.console", logging.INFO, "", 0, clean, None, None)
            self._file_handler.acquire()
            try:
                self._file_handler.emit(rec)
            finally:
                self._file_handler.release()
        except Exception:
            pass

    def write(self, data):
        if not data:
            return 0
        with self._lock:
            written = self._stream.write(data)
            text = str(data).replace("\r\n", "\n")
            last_idx = len(text) - 1
            for idx, ch in enumerate(text):
                if ch == "\n":
                    self._emit_line(self._buf)
                    self._buf = ""
                elif ch == "\r":
                    if idx == last_idx and self._buf.strip():
                        self._emit_line(self._buf)
                    self._buf = ""
                else:
                    self._buf += ch
            return written if written is not None else len(str(data))

    def flush(self):
        with self._lock:
            self._stream.flush()

    def flush_pending(self):
        with self._lock:
            pending_line = self._buf.strip()
            if pending_line and pending_line != "Вы:":
                self._emit_line(pending_line)
            self._buf = ""

    def isatty(self):
        return getattr(self._stream, "isatty", lambda: False)()

    def fileno(self):
        return self._stream.fileno()

    @property
    def encoding(self):
        return getattr(self._stream, "encoding", "utf-8")

    @property
    def errors(self):
        return getattr(self._stream, "errors", "replace")

    def reconfigure(self, *args, **kwargs):
        if hasattr(self._stream, "reconfigure"):
            return self._stream.reconfigure(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self._stream, name)


_console_tee = _ConsoleTee(_orig_stdout, _file_handler)
sys.stdout = _console_tee
import atexit
atexit.register(_console_tee.flush_pending)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        _file_handler,
        logging.StreamHandler(_orig_stdout)
    ]
)
log = logging.getLogger('masha')
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
CURRENT_DIR = cand_dir if cand_dir.exists() else RAW_DIR
sys.path.insert(0, str(CURRENT_DIR))
sys.path.insert(0, str(RAW_DIR))

import config_manager
import name_validator
from tts_engine import TTSEngine
from stt_engine import STTEngine
from brain_llm import (
    ask_masha_stream, get_last_llm_engine, get_last_llm_stats,
    warmup_gigachat_async, reset_conversation, record_assistant_greeting, set_llm_model,
    set_current_face_person, clear_current_face_person, has_active_context,
    classify_is_real_person_name, is_weather_query, refresh_llm_balance_async,
)
import audio_utils
try:
    import robot_body
except Exception as e:
    robot_body = None

from pipeline import SileroVAD
from pipeline.denoiser import SpeechDenoiser
from pipeline.barge_in import BargeInController
from pipeline.turn_detector import AdaptiveTurnDetector
from pipeline.diagnostics import DiagnosticsManager, summarize_metrics

SCREEN_WIDTH = 768
SCREEN_HEIGHT = 1024
WINDOW_NAME = "Masha Face V4.0.0"

def get_head_screen_layout():
    import ctypes
    try:
        user32 = ctypes.windll.user32
        num_monitors = user32.GetSystemMetrics(80)
        primary_w = user32.GetSystemMetrics(0)
        virtual_w = user32.GetSystemMetrics(78)

        if num_monitors >= 2 and virtual_w > primary_w:
            head_x = 1920 if primary_w == 1920 else primary_w
            return True, head_x, 0, SCREEN_WIDTH, SCREEN_HEIGHT
    except Exception:
        pass
    return False, 50, 50, 480, 640

AVATAR_DIR = CURRENT_DIR / "Avatar" / "DubayGirl"
IDLE_VIDEO = AVATAR_DIR / "streamvideo 3.avi"
TALK_VIDEO = AVATAR_DIR / "streamvideo 12.avi"

METRICS_FILE = CURRENT_DIR / "metrics_v3.csv"
diag = DiagnosticsManager(CURRENT_DIR)

SAMPLE_RATE_STT = 16000
SAMPLE_RATE_TTS = 24000
SILENCE_THRESHOLD = 200

ACOUSTIC_PROFILES = {
    "quiet":  {"vad_engaged": 0.45, "vad_idle": 0.50, "vad_kiosk": 0.56, "floor_mult": 1.05, "floor_add": 25, "rms_mult": 1.40, "rms_add": 50},
    "normal": {"vad_engaged": 0.52, "vad_idle": 0.58, "vad_kiosk": 0.62, "floor_mult": 1.15, "floor_add": 35, "rms_mult": 1.65, "rms_add": 75},
    "noisy":  {"vad_engaged": 0.62, "vad_idle": 0.70, "vad_kiosk": 0.74, "floor_mult": 1.35, "floor_add": 70, "rms_mult": 2.00, "rms_add": 130},
}

current_face_state = "IDLE"

_cfg_init = config_manager.get_state()
is_muted = bool(_cfg_init.get("muted", False))
tts_volume_gain = float(_cfg_init.get("tts_volume", 1.0))
active_acoustic_profile = str(_cfg_init.get("acoustic_profile", "normal") or "normal")
denoiser_enabled = bool(_cfg_init.get("denoiser_enabled", True))
_denoiser_ready = False
_denoiser_backend = ""
current_hud_state = "MUTED" if is_muted else "LISTENING"
is_kiosk_busy = False
is_dialogue_busy = False
is_media_playing = False
current_kiosk_page = "index.php"
last_kiosk_activity = 0.0
last_media_ping = 0.0
_last_stop_req_time = 0.0
_stop_req_lock = threading.Lock()
_face_left_time = 0.0
_last_known_face_ts = 0.0
_current_rolling_noise = 0
_recalibrate_noise_event = threading.Event()
_mic_stream_active = False
_last_mic_chunk_ts = 0.0
_last_face_event_ts = 0.0
_last_face_label = ""
_robot_battery_pct = -1
_robot_charging = False
_robot_telemetry_ts = 0.0
_tts_engine_ref = None
_pending_greeting_meta = {}
_pending_greeting_lock = threading.Lock()
_face_snapshot_req = threading.Event()
_face_snapshot_done = threading.Event()
_face_snapshot_lock = threading.Lock()
_face_snapshot_jpeg: bytes | None = None
_face_loop_active = False


def capture_face_snapshot(timeout: float = 1.0) -> bytes | None:
    if not _face_loop_active:
        return None
    with _face_snapshot_lock:
        global _face_snapshot_jpeg
        _face_snapshot_jpeg = None
        _face_snapshot_done.clear()
        _face_snapshot_req.set()
        if not _face_snapshot_done.wait(timeout=max(0.05, float(timeout))):
            _face_snapshot_req.clear()
            return None
        return _face_snapshot_jpeg


def _idle_hud_state() -> str:
    if is_muted:
        return "MUTED"
    if is_kiosk_busy or is_media_playing:
        return "KIOSK"
    return "LISTENING"

shutdown_event = threading.Event()
dialogue_queue = queue.Queue()
_drain_lock = threading.Lock()

def drain_stale_audio_queue():
    dropped_count = 0
    with _drain_lock:
        items_to_keep = []
        while True:
            try:
                it = dialogue_queue.get_nowait()
                if it[0] == "AUDIO":
                    dropped_count += 1
                else:
                    items_to_keep.append(it)
            except queue.Empty:
                break
        for it in items_to_keep:
            dialogue_queue.put(it)
    if dropped_count > 0:
        print(f"\n[Echo Guard] 🧹 Сброшено {dropped_count} устаревших аудио, сказанных во время речи робота!")


def create_hud_badges(w=190, h=44):
    badges = {}
    try:
        from PIL import Image, ImageDraw, ImageFont
        font_candidates = [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf"
        ]
        font = None
        for fc in font_candidates:
            if os.path.exists(fc):
                try:
                    font = ImageFont.truetype(fc, 17)
                    break
                except Exception:
                    pass
        if font is None:
            font = ImageFont.load_default()

        configs = {
            "LISTENING": ("СЛУШАЮ", (0, 230, 118)),
            "THINKING":  ("ДУМАЮ...", (255, 214, 0)),
            "SPEAKING":  ("ГОВОРЮ", (255, 82, 82)),
            "KIOSK":     ("КИОСК", (68, 138, 255)),
            "MUTED":     ("ТИШИНА", (158, 158, 158)),
        }

        for state, (text, dot_rgb) in configs.items():
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=13, fill=(18, 22, 28, 205), outline=(255, 255, 255, 55), width=1)
            draw.ellipse([14, 14, 27, 27], fill=(*dot_rgb, 255))
            draw.text((36, 10), text, fill=(255, 255, 255, 240), font=font)
            arr = np.array(img)
            bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
            alpha = (arr[:, :, 3].astype(np.float32) / 255.0)[:, :, None]
            inv_alpha = 1.0 - alpha
            premul_bgr = bgr.astype(np.float32) * alpha
            badges[state] = (inv_alpha, premul_bgr, w, h)
    except Exception as e:
        print(f"[HUD Warning] Не удалось инициализировать PIL-плашки ({e}). Создание резервных плашек...")
        configs_fallback = {
            "LISTENING": ("LISTEN", (0, 230, 118)),
            "THINKING":  ("THINK...", (0, 214, 255)),
            "SPEAKING":  ("SPEAK", (82, 82, 255)),
            "KIOSK":     ("KIOSK", (255, 138, 68)),
            "MUTED":     ("MUTED", (158, 158, 158)),
        }
        for state, (label, bgr_dot) in configs_fallback.items():
            bgr = np.full((h, w, 3), (28, 22, 18), dtype=np.uint8)
            cv2.circle(bgr, (20, 22), 7, bgr_dot, -1)
            cv2.putText(bgr, label, (36, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (240, 240, 240), 1, cv2.LINE_AA)
            alpha = np.full((h, w, 1), 0.8, dtype=np.float32)
            inv_alpha = 1.0 - alpha
            premul_bgr = bgr.astype(np.float32) * alpha
            badges[state] = (inv_alpha, premul_bgr, w, h)
    return badges


ENABLE_HEAD_HUD = False
ENABLE_VOICE_BARGE_IN = False


def overlay_hud(frame, badge_info, target_w, target_h):
    if not ENABLE_HEAD_HUD or not badge_info or frame is None:
        return
    inv_alpha, premul_bgr, bw, bh = badge_info
    x = target_w - bw - 25
    y = 25
    if x < 0 or y < 0 or x + bw > target_w or y + bh > target_h:
        return
    roi = frame[y:y+bh, x:x+bw]
    frame[y:y+bh, x:x+bw] = (roi * inv_alpha + premul_bgr).astype(np.uint8)


def log_metrics(recognized_text: str, answer: str, t_stt: float, t_brain: float, t_tts: float, total_latency: float):
    file_exists = METRICS_FILE.exists()
    try:
        with open(METRICS_FILE, mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["timestamp", "stt_text", "answer", "t_stt_sec", "t_brain_sec", "t_tts_sec", "total_latency_sec"])
            writer.writerow([
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                recognized_text,
                answer,
                f"{t_stt:.3f}",
                f"{t_brain:.3f}",
                f"{t_tts:.3f}",
                f"{total_latency:.3f}"
            ])
    except Exception as e:
        print(f"[Metrics Warning] Не удалось записать метрику: {e}")


from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.parse
import urllib.request
import json

_last_stranger_greet_time = 0.0
_vip_greet_times = {}
_last_active_dialogue_time = 0.0
_last_greeting_time = 0.0
_last_voice_turn_time = 0.0

barge_in = BargeInController(robot_body=robot_body, use_sd_stop=False)
abort_speech_event = barge_in.abort_event
turn_detector = AdaptiveTurnDetector(chunk_ms=64)

_audio_out_lock = threading.RLock()
_audio_out_stream = None
_audio_out_sr = None
_audio_out_ch = None

_current_speech_rms = 0.0
_speech_rms_ts = 0.0


def compute_lip_sync_pos(
    rms_norm: float,
    prev_pos: float,
    max_open_idx: float = 8.0,
    max_up: float = 0.85,
    max_down: float = 0.55,
) -> float:
    if rms_norm < 0.04:
        target = 0.0
    else:
        scaled = min(1.0, (rms_norm - 0.04) / 0.52)
        target = (scaled ** 0.72) * max_open_idx
    delta = target - prev_pos
    if delta > max_up:
        delta = max_up
    elif delta < -max_down:
        delta = -max_down
    return max(0.0, min(float(max_open_idx), prev_pos + delta))


def compute_lip_sync_frame(
    rms_norm: float,
    prev_idx: int,
    max_open_idx: int = 8,
    max_step: int = 2,
) -> int:
    if rms_norm < 0.06:
        target = 0
    else:
        scaled = min(1.0, (rms_norm - 0.06) / 0.55)
        target = max(1, int(round(scaled * max_open_idx)))
    delta = max(-max_step, min(max_step, target - prev_idx))
    return max(0, min(max_open_idx, prev_idx + delta))


def _reset_audio_stream_unlocked():
    global _audio_out_stream, _audio_out_sr, _audio_out_ch, _current_speech_rms, _speech_rms_ts
    _current_speech_rms = 0.0
    _speech_rms_ts = 0.0
    if _audio_out_stream is not None:
        try:
            if _audio_out_stream.active:
                _audio_out_stream.abort()
        except Exception:
            pass
        try:
            _audio_out_stream.close()
        except Exception:
            pass
        _audio_out_stream = None
        _audio_out_sr = None
        _audio_out_ch = None


def _ensure_audio_stream(samplerate: int = SAMPLE_RATE_TTS, channels: int = 1):
    global _audio_out_stream, _audio_out_sr, _audio_out_ch
    with _audio_out_lock:
        if _audio_out_stream is not None and (_audio_out_sr != samplerate or _audio_out_ch != channels):
            _reset_audio_stream_unlocked()
        if _audio_out_stream is None:
            _audio_out_stream = sd.OutputStream(samplerate=samplerate, channels=channels, dtype="float32")
            _audio_out_sr = samplerate
            _audio_out_ch = channels
        if not _audio_out_stream.active:
            _audio_out_stream.start()
        return _audio_out_stream


def finish_audio_playback(abort: bool = False):
    global _current_speech_rms, _speech_rms_ts
    _current_speech_rms = 0.0
    _speech_rms_ts = 0.0
    with _audio_out_lock:
        if _audio_out_stream is not None and _audio_out_stream.active:
            try:
                if abort:
                    _audio_out_stream.abort()
                else:
                    _audio_out_stream.stop()
            except Exception:
                _reset_audio_stream_unlocked()


def close_audio_output():
    with _audio_out_lock:
        _reset_audio_stream_unlocked()


def safe_play_audio(audio: np.ndarray, samplerate: int = SAMPLE_RATE_TTS, keep_open: bool = False) -> bool:
    global _current_speech_rms, _speech_rms_ts
    if audio is None or len(audio) == 0:
        return False
    if abort_speech_event.is_set() or shutdown_event.is_set():
        return False

    arr = np.asarray(audio, dtype=np.float32)
    if arr.ndim == 1:
        channels = 1
        arr = np.ascontiguousarray(arr.reshape(-1, 1))
    else:
        channels = arr.shape[1]
        arr = np.ascontiguousarray(arr)

    chunk_samples = max(1, int(samplerate * 0.025))
    total = len(arr)
    with _audio_out_lock:
        for attempt in range(2):
            try:
                out_stream = _ensure_audio_stream(samplerate, channels)
                for offset in range(0, total, chunk_samples):
                    if abort_speech_event.is_set() or shutdown_event.is_set():
                        _current_speech_rms = 0.0
                        _speech_rms_ts = 0.0
                        try:
                            out_stream.abort()
                        except Exception:
                            pass
                        return False
                    chunk = arr[offset:offset + chunk_samples]
                    chunk_rms = float(np.sqrt(np.mean(chunk ** 2)))
                    norm = min(1.0, chunk_rms / 0.22)
                    alpha = 0.50 if norm >= _current_speech_rms else 0.22
                    _current_speech_rms = (1.0 - alpha) * _current_speech_rms + alpha * norm
                    _speech_rms_ts = time.monotonic()
                    gain = float(tts_volume_gain)
                    out_chunk = np.ascontiguousarray(np.clip(chunk * gain, -1.0, 1.0)) if abs(gain - 1.0) > 1e-3 else chunk
                    out_stream.write(out_chunk)
                if not keep_open:
                    _current_speech_rms = 0.0
                    _speech_rms_ts = 0.0
                    try:
                        out_stream.stop()
                    except Exception:
                        _reset_audio_stream_unlocked()
                return not (abort_speech_event.is_set() or shutdown_event.is_set())
            except Exception as e:
                _reset_audio_stream_unlocked()
                if attempt == 0 and not (abort_speech_event.is_set() or shutdown_event.is_set()):
                    continue
                print(f"\n[Audio Out Error]: {e}")
                return False
    return False

GREET_UNKNOWN_FACES = bool(_cfg_init.get("greet_unknown_faces", True))

pending_kiosk_nav = None
pending_nav_lock = threading.Lock()

ALLOWED_KIOSK_PAGES = {
    "index.php", "photoservice.php", "gadanie.php",
    "games.php", "video.php", "gallery.php", "feedback.php",
    "puzzle.php", "colorlines.php", "thrimbles.php",
    "vignetteservice.php", "handchunk.php",
    "present.php", "showphoto.php"
}

def queue_kiosk_navigation(target_page: str):
    global pending_kiosk_nav
    clean_target = str(target_page).strip()
    if clean_target in ALLOWED_KIOSK_PAGES:
        if clean_target == current_kiosk_page:
            print(f"\n[Core Nav] Пропущен повторный переход на текущую страницу: {clean_target}")
            return
        with pending_nav_lock:
            pending_kiosk_nav = clean_target
        print(f"\n[Core Nav] 🌐 Команда переключения экрана поставлена в очередь: {clean_target}")
    else:
        print(f"[Core Nav Warning] ⚠️ Заблокирован недопустимый URL перехода: '{clean_target}' (только белый список киоска)")

try:
    import brain_llm
    brain_llm.set_nav_callback(queue_kiosk_navigation)
except Exception as e:
    print(f"[Core Warning] Не удалось зарегистрировать nav_callback: {e}")

def _parse_query_param(query_str: str, key: str) -> str:
    try:
        raw = urllib.parse.parse_qs(query_str, encoding="latin1").get(key, [""])[0].strip()
        if not raw:
            return ""
        b = raw.encode("latin1")
        try:
            return b.decode("utf-8").strip()
        except UnicodeDecodeError:
            return b.decode("cp1251", errors="replace").strip()
    except Exception:
        return ""

def _is_inappropriate_face_name(name: str) -> bool:
    return name_validator.is_inappropriate_face_name(name)


def _parse_face_name(query_str: str) -> str:
    name = _parse_query_param(query_str, "name")
    if not name:
        return ""
    clean_lower = name.lower().strip()
    if clean_lower in ("null", "none", "undefined", "unknown", "0", "false", "nan", "nil", "-1"):
        return ""
    if clean_lower.isdigit():
        return ""
    if _is_inappropriate_face_name(name):
        print(f"\n[Лицо] ⚠️ Некорректное имя отфильтровано: '{name[:40]}'")
        return ""
    return name[:80]

def _lookup_kiosk_person_name(folder_id: str) -> str:
    clean_id = str(folder_id or "").strip()
    if not clean_id.isdigit():
        return ""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        url = f"http://127.0.0.1/addperson.php?action=get&id={urllib.parse.quote(clean_id)}"
        req = urllib.request.Request(url, headers={"Host": "cheboksary", "User-Agent": "MashaV4"})
        with opener.open(req, timeout=2.5) as resp:
            raw = resp.read()
        try:
            txt = raw.decode("utf-8").strip()
        except UnicodeDecodeError:
            txt = raw.decode("cp1251", errors="replace").strip()
        m = re.match(r'^PERSON\s+(.+)$', txt, re.IGNORECASE)
        if m:
            name = m.group(1).strip()
            if name and name.lower() not in ("null", "none", "undefined"):
                return name[:80]
    except Exception:
        pass
    return ""


def _minimize_chest_windows() -> int:
    try:
        import ctypes
        import ctypes.wintypes as wintypes
        user32 = ctypes.windll.user32
        prim_w = int(user32.GetSystemMetrics(0) or 1920)
        face_hwnd = user32.FindWindowW(None, WINDOW_NAME)
        skip_classes = {
            "Shell_TrayWnd",
            "Shell_SecondaryTrayWnd",
            "Progman",
            "WorkerW",
            "DV2ControlHost",
            "NotifyIconOverflowWindow",
            "EdgeUiInputTopWndClass",
            "TopLevelWindowForOverflowXamlIsland",
            "Windows.UI.Core.CoreWindow",
            "Button",
            "IME",
            "MSCTFIME UI",
        }
        targets = []
        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def _enum_cb(hwnd, _lparam):
            try:
                if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                    return True
                if face_hwnd and hwnd == face_hwnd:
                    return True
                if user32.GetWindow(hwnd, 4):
                    return True
                cls_buf = ctypes.create_unicode_buffer(128)
                user32.GetClassNameW(hwnd, cls_buf, 128)
                if cls_buf.value in skip_classes:
                    return True
                tlen = user32.GetWindowTextLengthW(hwnd)
                if tlen <= 0:
                    return True
                title_buf = ctypes.create_unicode_buffer(tlen + 1)
                user32.GetWindowTextW(hwnd, title_buf, tlen + 1)
                title = title_buf.value.strip()
                if not title or title.lower() == WINDOW_NAME.lower():
                    return True
                rect = wintypes.RECT()
                if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    return True
                if (rect.right - rect.left) < 100 or (rect.bottom - rect.top) < 100:
                    return True
                cx = (rect.left + rect.right) // 2
                if cx >= prim_w:
                    return True
                targets.append(hwnd)
            except Exception:
                pass
            return True

        user32.EnumWindows(enum_proc(_enum_cb), 0)
        count = 0
        for hwnd in targets:
            if user32.ShowWindowAsync(hwnd, 6):
                count += 1
        return count
    except Exception:
        return 0


def _apply_runtime_updates(updates: dict, action: str = "") -> dict:
    global is_muted, GREET_UNKNOWN_FACES, current_face_state, current_hud_state
    global _last_active_dialogue_time, _last_greeting_time, _last_voice_turn_time, _face_left_time, _last_known_face_ts
    global tts_volume_gain, active_acoustic_profile, denoiser_enabled

    prev_state = config_manager.get_state()
    prev_event = prev_state.get("active_event")
    prev_note = prev_state.get("custom_note", "")
    was_muted = is_muted
    new_state = config_manager.update_state(updates)

    is_muted = bool(new_state.get("muted", False))
    GREET_UNKNOWN_FACES = bool(new_state.get("greet_unknown_faces", True))
    tts_volume_gain = float(new_state.get("tts_volume", 1.0))
    active_acoustic_profile = str(new_state.get("acoustic_profile", "normal") or "normal")
    denoiser_enabled = bool(new_state.get("denoiser_enabled", True))
    if new_state.get("llm_model") != prev_state.get("llm_model"):
        set_llm_model(new_state.get("llm_model", "GigaChat-3-Ultra"))
        refresh_llm_balance_async(force=True)

    if _tts_engine_ref is not None:
        target_voice = new_state.get("tts_voice", "sveta")
        if getattr(_tts_engine_ref, "current_voice", target_voice) != target_voice:
            _tts_engine_ref.set_voice(target_voice)

    if action == "stop_speech":
        barge_in.trigger_interruption(reason="admin_stop")
        drain_stale_audio_queue()
        current_face_state = "IDLE"
        current_hud_state = _idle_hud_state()
        print("\n[Админка] ⏹️ Текущая речь остановлена оператором.")
    elif action == "calibrate_noise":
        _recalibrate_noise_event.set()
        print("\n[Админка] 🎚️ Запущена калибровка фонового шума (2-3 сек)...")
    elif action == "clear_debug_audio":
        removed = diag.audio.clear()
        print(f"\n[Админка] 🧹 Очищен аудио-буфер отладки (удалено файлов: {removed}).")
    elif action == "center_head":
        if robot_body:
            robot_body.center_head()
        print("\n[Админка] 🎯 Отправлена команда выравнивания головы (0, 0).")
    elif action == "minimize_windows":
        minimized = _minimize_chest_windows()
        print(f"\n[Админка] 🪟 Свёрнуто окон на основном экране: {minimized} (лицо на 2-м экране не тронуто).")
    elif action == "refresh_llm_balance":
        refresh_llm_balance_async(force=True)

    if is_muted and not was_muted:
        barge_in.trigger_interruption(reason="mute")
        drain_stale_audio_queue()
        _last_active_dialogue_time = 0.0
        _last_greeting_time = 0.0
        current_face_state = "IDLE"
        current_hud_state = "MUTED"
        print("\n[Админка] 🔇 Режим тишины ВКЛЮЧЁН (микрофон и автоприветствия на паузе).")
    elif not is_muted and was_muted:
        current_hud_state = _idle_hud_state()
        print("\n[Админка] 🔊 Режим тишины ВЫКЛЮЧЕН (Маша снова слушает).")
    elif is_muted:
        current_hud_state = "MUTED"

    if (
        action == "reset_dialogue"
        or new_state.get("active_event") != prev_event
        or new_state.get("custom_note", "") != prev_note
    ):
        reset_conversation()
        _last_active_dialogue_time = 0.0
        _last_greeting_time = 0.0
        _last_voice_turn_time = 0.0
        _face_left_time = 0.0
        _last_known_face_ts = 0.0
        if new_state.get("active_event") != prev_event:
            print(f"\n[Админка] 🎯 Режим мероприятия переключён на: {new_state.get('active_event')}")
        elif new_state.get("custom_note", "") != prev_note:
            print("\n[Админка] 📝 Заметка дня обновлена, контекст диалога освежён.")
        elif action == "reset_dialogue":
            print("\n[Админка] 🔄 Диалог сброшен (новый гость).")

    return new_state


class FaceBridgeHandler(BaseHTTPRequestHandler):
    def _safe_write(self, data: bytes):
        try:
            self.wfile.write(data)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, ConnectionError, OSError):
            pass

    def _send_cors_headers(self, code=200):
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.end_headers()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, ConnectionError, OSError):
            pass

    def do_OPTIONS(self):
        self._send_cors_headers(200)

    def do_GET(self):
        try:
            self._handle_get()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, ConnectionError, OSError):
            pass
        except Exception as e:
            log.warning(f"[HTTP GET Error] {self.path}: {e}")
            try:
                self._send_cors_headers(500)
                self._safe_write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            except Exception:
                pass

    def do_POST(self):
        try:
            self._handle_post()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, ConnectionError, OSError):
            pass
        except Exception as e:
            log.warning(f"[HTTP POST Error] {self.path}: {e}")
            try:
                self._send_cors_headers(500)
                self._safe_write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            except Exception:
                pass

    def _handle_post(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query, encoding="utf-8", errors="replace")
        length = int(self.headers.get("Content-Length", "0") or "0")
        body_raw = self.rfile.read(min(length, 16384)) if length > 0 else b"{}"
        try:
            body = json.loads(body_raw.decode("utf-8", errors="replace")) if body_raw else {}
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}

        if parsed.path == "/admin/update":
            pin = str(body.get("pin", params.get("pin", [""])[0])).strip()
            if not config_manager.verify_pin(pin):
                self._send_cors_headers(403)
                self._safe_write(b'{"ok":false,"error":"invalid_pin"}')
                return
            action = str(body.get("action", "")).strip()
            allowed_keys = (
                "active_event", "custom_note", "daily_greeting",
                "acoustic_profile", "tts_volume", "muted",
                "greet_unknown_faces", "llm_model", "tts_voice", "denoiser_enabled",
            )
            updates = {k: body[k] for k in allowed_keys if k in body}
            new_state = _apply_runtime_updates(updates, action=action)
            self._send_cors_headers(200)
            self._safe_write(json.dumps({"ok": True, "state": new_state, "hud": current_hud_state}, ensure_ascii=False).encode("utf-8"))
        else:
            self._send_cors_headers(404)
            self._safe_write(b'{"status":"error","message":"not found"}')

    def _handle_get(self):
        global _last_stranger_greet_time, _vip_greet_times
        global is_kiosk_busy, last_kiosk_activity, current_hud_state, pending_kiosk_nav, _last_active_dialogue_time, _last_greeting_time
        global current_face_state, is_dialogue_busy
        global is_media_playing, current_kiosk_page, last_media_ping, _last_stop_req_time
        global is_muted, _face_left_time, _last_face_event_ts, _last_face_label, _last_known_face_ts
        global _robot_battery_pct, _robot_charging, _robot_telemetry_ts
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query, encoding="utf-8", errors="replace")

        if parsed.path == "/validate_name":
            q_name = _parse_query_param(parsed.query, "name")
            ok_name, reason = name_validator.validate_kiosk_name(q_name, llm_classifier=classify_is_real_person_name)
            self._send_cors_headers(200)
            self._safe_write(json.dumps({"ok": ok_name, "reason": reason}, ensure_ascii=False).encode("utf-8"))
            return

        if parsed.path == "/face":
            _face_left_time = 0.0
            raw_param_name = _parse_query_param(parsed.query, "name")
            raw_name = _parse_face_name(parsed.query)
            if not raw_name and raw_param_name.isdigit() and len(raw_param_name) >= 8:
                resolved_kiosk_name = _lookup_kiosk_person_name(raw_param_name)
                if resolved_kiosk_name:
                    if _is_inappropriate_face_name(resolved_kiosk_name):
                        print(f"\n[Лицо] ⚠️ Некорректное имя из БД отфильтровано: '{resolved_kiosk_name[:40]}'")
                    else:
                        raw_name = resolved_kiosk_name

            vip_info = config_manager.resolve_vip(raw_name) if raw_name else None
            vip_addr = (vip_info["address"] or raw_name) if vip_info else ""
            if raw_name:
                set_current_face_person(vip_addr, vip_info["role"])
                _last_known_face_ts = time.time()

            _last_face_event_ts = time.time()
            _last_face_label = vip_addr or "Гость"

            gender_str = _parse_query_param(parsed.query, "gender")
            age_str = _parse_query_param(parsed.query, "age")
            try:
                gender = int(gender_str) if gender_str else -1
            except ValueError:
                gender = -1
            try:
                age = int(age_str) if age_str else -1
            except ValueError:
                age = -1

            if is_muted:
                self._send_cors_headers(200)
                self._safe_write(b'{"status":"muted"}')
                return

            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')
            print(f"\n[Лицо] 👤 Входящий запрос биометрии: raw_name='{raw_name}', gender={gender}, age={age}")

            now = time.time()
            busy_now = (
                is_dialogue_busy
                or current_face_state == "TALK"
                or current_hud_state in ("THINKING", "SPEAKING")
                or is_media_playing
                or is_kiosk_busy
                or (now - _last_voice_turn_time < 25.0)
            )

            if raw_name:
                key_addr = vip_addr.lower().strip()
                key_raw = raw_name.lower().strip()
                last_vip_time = max(_vip_greet_times.get(key_addr, 0.0), _vip_greet_times.get(key_raw, 0.0))
                if busy_now:
                    if last_vip_time > 0.0:
                        _vip_greet_times[key_addr] = now
                        _vip_greet_times[key_raw] = now
                    return
                if now - last_vip_time < 180.0:
                    return
                _vip_greet_times[key_addr] = now
                _vip_greet_times[key_raw] = now

                greeting = vip_info["greeting"]
                with _pending_greeting_lock:
                    _pending_greeting_meta.setdefault(greeting, deque(maxlen=16)).append((vip_addr, vip_info["role"]))

                print(f"\n[Лицо] 👤 Распознан VIP: \"{raw_name}\" ({vip_addr}) -> Приветствие озвучено: \"{greeting}\"")
                dialogue_queue.put(("GREETING", greeting))
                _last_greeting_time = now
                return

            if now - _last_known_face_ts < 25.0:
                return

            if busy_now:
                return

            greet_unknown = GREET_UNKNOWN_FACES and bool(config_manager.get_state().get("greet_unknown_faces", True))
            if not greet_unknown:
                return
            if now - _last_stranger_greet_time < 20.0:
                return
            _last_stranger_greet_time = now
            _last_greeting_time = now

            daily_greet = str(config_manager.get_state().get("daily_greeting", "") or "").strip()
            if daily_greet:
                greeting = daily_greet
            else:
                preset_greetings = config_manager.get_active_preset().get("unknown_greetings") or [
                    "Здравствуйте! Рада видеть вас в Чебоксарском кооперативном институте!",
                    "Здравствуйте! Чем могу вам помочь?",
                    "Добрый день! Рада приветствовать вас в нашем институте. С удовольствием отвечу на ваши вопросы!",
                    "Здравствуйте! Добро пожаловать в Чебоксарский кооперативный институт!"
                ]
                greeting = random.choice(preset_greetings)
            with _pending_greeting_lock:
                _pending_greeting_meta.setdefault(greeting, deque(maxlen=16)).append(("", ""))

            print(f"\n[Лицо] 👤 Посетитель (пол={gender}, возраст={age}) -> Приветствие: \"{greeting}\"")
            dialogue_queue.put(("GREETING", greeting))

        elif parsed.path == "/face/out":
            _face_left_time = time.time()
            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')

        elif parsed.path == "/telemetry":
            b_raw = (params.get("battery", [""])[0] or "").strip()
            c_raw = (params.get("charging", ["0"])[0] or "0").strip().lower()
            try:
                b_val = int(float(b_raw))
                _robot_battery_pct = max(-1, min(100, b_val))
            except (TypeError, ValueError):
                pass
            _robot_charging = c_raw in ("1", "true", "yes")
            _robot_telemetry_ts = time.time()
            self._send_cors_headers(200)
            self._safe_write(b'{"ok":true}')

        elif parsed.path == "/mute":
            st_param = (params.get("state", ["toggle"])[0] or "toggle").strip().lower()
            was_m = is_muted
            if st_param == "toggle":
                target_mute = not was_m
            else:
                target_mute = st_param in ("1", "true", "yes", "on")
            new_state = _apply_runtime_updates({"muted": target_mute})
            print(f"\n[DynPult /mute] Команда state={st_param} (было muted={was_m}, стало muted={new_state['muted']})")
            self._send_cors_headers(200)
            self._safe_write(json.dumps({"status": "ok", "muted": new_state["muted"], "hud": current_hud_state}).encode("utf-8"))

        elif parsed.path == "/admin/auth":
            pin = (params.get("pin", [""])[0] or "").strip()
            ok = config_manager.verify_pin(pin)
            self._send_cors_headers(200 if ok else 403)
            self._safe_write(json.dumps({"ok": ok}).encode("utf-8"))

        elif parsed.path == "/admin/state":
            pin = (params.get("pin", [""])[0] or "").strip()
            if not config_manager.verify_pin(pin):
                self._send_cors_headers(403)
                self._safe_write(b'{"ok":false,"error":"invalid_pin"}')
                return
            import brain_llm as _bllm
            if (params.get("refresh", [""])[0] or "").strip() in ("1", "true"):
                _bllm.refresh_llm_balance_async(force=True)
            dlg_info = _bllm.get_health_and_dialogue()
            now_mono = time.monotonic()
            mic_alive = _mic_stream_active and (now_mono - _last_mic_chunk_ts < 3.0)
            tts_loaded = _tts_engine_ref is not None
            tts_ready = bool(_tts_engine_ref is not None and getattr(_tts_engine_ref, "ready", False))
            st_now = config_manager.get_state()
            with _recent_logs_lock:
                logs_tail = list(_recent_log_lines)[-15:]
            payload = {
                "ok": True,
                "server_time": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
                "state": st_now,
                "presets": config_manager.get_presets_meta(),
                "noise_level": _current_rolling_noise,
                "denoiser_enabled": denoiser_enabled,
                "denoiser_ready": _denoiser_ready,
                "denoiser_backend": _denoiser_backend,
                "hud": current_hud_state,
                "health": {
                    "llm": {
                        "ready": dlg_info["llm_ready"],
                        "ok": dlg_info["llm_ok"],
                        "error": dlg_info["llm_error"],
                        "ttft": dlg_info["last_ttft"],
                    },
                    "mic": {
                        "active": mic_alive,
                        "noise": _current_rolling_noise,
                    },
                    "tts": {
                        "loaded": tts_loaded,
                        "ready": tts_ready,
                        "voice": st_now.get("tts_voice", "sveta"),
                    },
                    "kiosk": {
                        "page": current_kiosk_page,
                        "busy": is_kiosk_busy,
                        "last_face": _last_face_label,
                        "last_face_age": int(time.time() - _last_face_event_ts) if _last_face_event_ts > 0 else -1,
                    },
                    "battery": {
                        "percent": _robot_battery_pct,
                        "charging": _robot_charging,
                        "age": int(time.time() - _robot_telemetry_ts) if _robot_telemetry_ts > 0 else -1,
                    },
                    "balance": dlg_info.get("llm_balance", {}),
                },
                "recent_dialogue": dlg_info["recent_dialogue"],
                "recent_logs": logs_tail,
            }
            self._send_cors_headers(200)
            self._safe_write(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        elif parsed.path == "/admin/trace":
            pin = (params.get("pin", [""])[0] or "").strip()
            if not config_manager.verify_pin(pin):
                self._send_cors_headers(403)
                self._safe_write(b'{"ok":false,"error":"invalid_pin"}')
                return
            try:
                limit = max(1, min(100, int((params.get("limit", ["20"])[0] or "20").strip())))
            except ValueError:
                limit = 20
            payload = {
                "ok": True,
                "traces": diag.trace.get_recent(limit=limit),
                "debug_audio_files": diag.audio.list_files(),
                "debug_audio_enabled": diag.audio.enabled,
                "summary": summarize_metrics(CURRENT_DIR),
            }
            self._send_cors_headers(200)
            self._safe_write(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

        elif parsed.path == "/admin/face_snapshot":
            pin = (params.get("pin", [""])[0] or "").strip()
            if not config_manager.verify_pin(pin):
                self._send_cors_headers(403)
                self._safe_write(b'{"ok":false,"error":"invalid_pin"}')
                return
            jpg = capture_face_snapshot(timeout=1.0)
            if not jpg:
                self._send_cors_headers(503)
                self._safe_write(b'{"ok":false,"error":"face_window_unavailable"}')
                return
            try:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.end_headers()
                self._safe_write(jpg)
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, ConnectionError, OSError):
                pass

        elif parsed.path == "/admin/update":
            pin = (params.get("pin", [""])[0] or "").strip()
            if not config_manager.verify_pin(pin):
                self._send_cors_headers(403)
                self._safe_write(b'{"ok":false,"error":"invalid_pin"}')
                return
            action = (params.get("action", [""])[0] or "").strip()
            allowed_keys = (
                "active_event", "custom_note", "daily_greeting",
                "acoustic_profile", "tts_volume", "muted",
                "greet_unknown_faces", "llm_model", "tts_voice", "denoiser_enabled",
            )
            updates = {k: params[k][0] for k in allowed_keys if k in params}
            new_state = _apply_runtime_updates(updates, action=action)
            self._send_cors_headers(200)
            self._safe_write(json.dumps({"ok": True, "state": new_state, "hud": current_hud_state}, ensure_ascii=False).encode("utf-8"))

        elif parsed.path == "/kiosk/command":
            page_param = params.get("page", [None])[0]
            media_param = params.get("media", [None])[0]
            if page_param is not None and page_param.strip():
                current_kiosk_page = page_param.strip()
            if media_param is not None:
                new_media = media_param.strip().lower() in ("1", "true", "yes")
                was_media = is_media_playing
                if new_media and not is_media_playing:
                    barge_in.trigger_interruption(reason="kiosk_media")
                    drain_stale_audio_queue()
                    current_face_state = "IDLE"
                is_media_playing = new_media
                if is_media_playing:
                    last_media_ping = time.time()
                    last_kiosk_activity = last_media_ping
                    is_kiosk_busy = True
                    current_hud_state = "MUTED" if is_muted else "KIOSK"
                elif was_media and not is_dialogue_busy and current_face_state != "TALK":
                    current_hud_state = _idle_hud_state()

            target = None
            with pending_nav_lock:
                target = pending_kiosk_nav
                pending_kiosk_nav = None
            self._send_cors_headers(200)
            payload = {
                "navigate": target,
                "hud": current_hud_state,
                "speaking": (current_face_state == "TALK" or current_hud_state == "SPEAKING"),
                "busy": is_dialogue_busy,
                "media": is_media_playing,
                "muted": is_muted,
            }
            self._safe_write(json.dumps(payload).encode("utf-8"))

        elif parsed.path == "/kiosk/context":
            page = params.get("page", ["index.php"])[0].strip()
            media_param = params.get("media", [None])[0]
            current_kiosk_page = page
            page_titles = {
                "index.php": "Главное меню киоска (выбор разделов)",
                "photoservice.php": "Фотобудка (фотографирование гостей и отправка снимка на электронную почту, без печати)",
                "vignetteservice.php": "Сервис создания виньеток и открыток",
                "gadanie.php": "Гадание и предсказание судьбы (карты будущего)",
                "games.php": "Мини-игры и развлечения института",
                "video.php": "Видеоматериалы и презентации об институте",
                "gallery.php": "Фотогалерея института (просмотр и отправка сделанных фото на почту)",
                "feedback.php": "Отзывы и анкета абитуриента",
                "handchunk.php": "Знакомство с роботом (запоминание имени и лица гостя)",
                "present.php": "Режим презентации института",
                "showphoto.php": "Просмотр сделанной фотографии",
                "puzzle.php": "Игра Пазл",
                "colorlines.php": "Игра Линии",
                "thrimbles.php": "Игра Напёрстки"
            }
            desc = page_titles.get(page, f"Раздел: {page}")
            try:
                brain_llm.set_kiosk_context(desc)
            except Exception:
                pass
            now_ctx = time.time()
            last_kiosk_activity = now_ctx
            _last_active_dialogue_time = now_ctx
            is_kiosk_busy = (page != "index.php")
            if media_param is not None:
                media_active = media_param.strip().lower() in ("1", "true", "yes")
            else:
                media_active = (page == "video.php")
            if media_active:
                if not is_media_playing:
                    barge_in.trigger_interruption(reason="kiosk_media")
                    drain_stale_audio_queue()
                    current_face_state = "IDLE"
                is_media_playing = True
                last_media_ping = now_ctx
            else:
                is_media_playing = False
            current_hud_state = _idle_hud_state()
            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')

        elif parsed.path == "/kiosk/stop":
            now_req = time.time()
            should_stop = False
            with _stop_req_lock:
                if (now_req - _last_stop_req_time) >= 0.25:
                    _last_stop_req_time = now_req
                    should_stop = True
            if should_stop:
                barge_in.trigger_interruption(reason="kiosk_touch")
                drain_stale_audio_queue()
                current_face_state = "IDLE"
            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')

        elif parsed.path == "/kiosk":
            busy_param = params.get("busy", ["1"])[0].strip()
            is_busy = busy_param in ("1", "true", "yes")
            is_kiosk_busy = is_busy
            last_kiosk_activity = time.time()
            _last_active_dialogue_time = last_kiosk_activity
            current_hud_state = _idle_hud_state()
            if is_busy:
                print("\n[Киоск] 📱 Активность на экране киоска.")
            else:
                print("\n[Киоск] 📱 Экран киоска освобожден.")
            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')

        elif parsed.path == "/speak":
            text_param = params.get("text", [""])[0].strip()
            if not text_param or "\ufffd" in text_param:
                try:
                    p_cp = urllib.parse.parse_qs(parsed.query, encoding="cp1251", errors="replace")
                    val = p_cp.get("text", [""])[0].strip()
                    if val and "\ufffd" not in val:
                        text_param = val
                except Exception:
                    pass
            text_param = text_param[:400]
            self._send_cors_headers(200)
            self._safe_write(b'{"status":"ok"}')

            if text_param and not is_muted:
                print(f"\n[Киоск] 📢 Запрос озвучки: \"{text_param}\"")
                dialogue_queue.put(("SPEAK_DIRECT", text_param))

        else:
            self._send_cors_headers(404)
            self._safe_write(b'{"status":"error","message":"not found"}')

    def log_message(self, format, *args):
        pass

class SilentHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        pass

def start_face_bridge():
    while not shutdown_event.is_set():
        try:
            server = SilentHTTPServer(('127.0.0.1', 8765), FaceBridgeHandler)
            server.timeout = 1.0
            print("[Core] Мультимодальный шлюз киоска и лиц активен на порту 8765 (DynRobot Bridge).")
            while not shutdown_event.is_set():
                server.handle_request()
        except Exception as e:
            if shutdown_event.is_set():
                break
            print(f"[Core Warning] Шлюз лиц упал: {e}. Перезапуск через 2с...")
            try:
                server.server_close()
            except Exception:
                pass
            time.sleep(2)

DIALOGUE_ENGAGED_SEC = 35.0
GREETING_GRACE_SEC = 10.0
WAKE_WORDS = {
    "маша", "маш", "машка", "мария", "машенька", "машуня", "робот", "девушка"
}
GREETING_WORDS = {
    "привет", "здравствуй", "здравствуйте", "добрый", "доброе", "салют", "хай"
}
DIRECT_COMMANDS = {
    "подскажи", "подскажите", "скажи", "скажите", "помоги", "помогите",
    "расскажи", "расскажите", "покажи", "покажите", "ответь", "ответьте",
    "посоветуй", "посоветуйте"
}
SOFT_INQUIRY_WORDS = {
    "где", "куда", "как", "сколько", "какие", "какой", "какая", "какое",
    "который", "которая", "которое",
    "когда", "кто", "что", "почему", "зачем"
}
SECOND_PERSON_MARKERS = {
    "ты", "тебя", "тебе", "вы", "вас", "вам",
    "умеешь", "умеете", "можешь", "можете", "знаешь", "знаете"
}
STANDBY_FILLER_PHRASES = {
    "как его", "как бы", "как то", "что то", "кто то", "где то",
    "куда то", "когда то", "зачем то", "почему то", "ну как", "ну что"
}
CAMPUS_TRIGGERS = [
    "институт", "колледж", "университет", "чки", "рук", "поступл", "поступить", "поступать", "абитуриент",
    "приемн", "комисси", "документ", "специальност", "професси", "факультет", "направлени",
    "балл", "егэ", "огэ", "стоимост", "цен", "платн", "бюджет", "обучени", "учеб",
    "ректор", "антонов", "елена ивановна", "олег алексеевич", "николаев", "глава чуваш",
    "декан", "директор", "преподават",
    "кабинет", "аудитори", "этаж", "столов", "буфет", "кофе", "гардероб", "туалет",
    "расписани", "сесси", "зачет", "экзамен", "стипенди", "общежити", "библиотек",
    "актовый", "спортзал", "деканат", "бухгалтери", "медпункт", "охрана",
    "погод", "на улице", "градус", "снег", "снегопад", "дожд", "ливень", "ливн",
    "мороз", "ветер", "ветрен", "туман", "гроз", "зонт", "осадк", "гололед",
    "метел", "жарк", "холодн", "тепл",
    "время", "времени", "число", "дата", "познаком", "знакомств", "запомни",
    "гадан", "погада", "гадай", "предскажи", "судьб", "карт",
    "фотобуд", "фотосерв", "фотогалер", "фотограф", "сфото", "фотк", "сфотк", "фотосес", "фотозон", "фотовинь",
    "снимок", "танец", "танцуй", "станцуй",
    "новост", "анонс", "мероприяти", "событи", "форум", "конкурс", "спартакиад", "что нового",
    "анекдот", "шутк", "пошути", "стих", "песн", "спой", "умеешь", "можешь", "зовут"
]
for _vip_trig in config_manager.get_vip_standby_triggers():
    if _vip_trig and _vip_trig not in CAMPUS_TRIGGERS:
        CAMPUS_TRIGGERS.append(_vip_trig)

def is_valid_dialogue_initiator(text: str) -> bool:
    cleaned = text.lower().strip().strip(".!?,")
    words = [w.strip(".!?,") for w in cleaned.split() if w.strip(".!?,")]
    if not words:
        return False
    if cleaned in STANDBY_FILLER_PHRASES:
        return False

    if any(w in WAKE_WORDS for w in words):
        return True
    if any(w in GREETING_WORDS for w in words):
        return True
    if any(w in DIRECT_COMMANDS for w in words):
        return True
    if "фото" in words:
        return True
    if any(trig in cleaned for trig in CAMPUS_TRIGGERS):
        return True
    if is_weather_query(cleaned):
        return True
    if any(w in SECOND_PERSON_MARKERS for w in words) and (
        any(w in SOFT_INQUIRY_WORDS for w in words) or "?" in text
    ):
        return True
    if len(words) >= 2 and (
        words[0] in SOFT_INQUIRY_WORDS
        or (words[0] in {"а", "ну", "эй", "слушай"} and words[1] in SOFT_INQUIRY_WORDS)
    ):
        return True
    if len(words) >= 4 and (
        "?" in text or any(w in words for w in {"можно", "хочу", "хотел", "хотела", "будет", "есть"})
    ):
        return True

    return False


ALWAYS_NOISE_STT = {
    "а", "э", "ээ", "мм", "гм", "и", "о", "ч", "к", "п", "у", "е", "от",
    "бива", "вра", "тоащ", "постч", "музы",
    "ации", "ции", "ения", "ания", "ость", "ства", "ться", "ется"
}
ENGAGED_SHORT_REPLIES = {
    "да", "нет", "не", "неа", "ага", "угу", "ок", "окей", "давай",
    "конечно", "ладно", "хорошо", "спасибо", "привет", "пока", "алло",
    "маш", "маша", "всем", "фото", "игры", "меню", "чай", "кофе",
    "стоп", "хватит", "назад", "закрой", "убери",
    "где", "кто", "что", "как", "кому", "куда", "зачем", "почему"
}

_FAREWELL_RE = re.compile(r'\b(?:пока|до\s+свидания|всего\s+доброго|прощай(?:те)?)\b', re.IGNORECASE)


def _is_farewell_text(text: str) -> bool:
    t = (text or "").lower().strip()
    if "покажи" in t or "пока что" in t:
        t = t.replace("пока что", "")
    return bool(_FAREWELL_RE.search(t))


_ALLOWED_NO_VOWEL_TOKENS = {
    "чки", "квн", "впо", "спо", "мск", "смс", "мфц", "рф", "спб", "вднх", "дтп", "жкх",
}
_GARBLED_VOWEL_RE = re.compile(r"[аеёиоуыэюяaeiouy]", re.IGNORECASE)
_GARBLED_CONSONANT_RUN_RE = re.compile(r"[бвгджзйклмнпрстфхцчшщ]{6,}", re.IGNORECASE)
_PURE_CYRILLIC_RE = re.compile(r"^[а-яё-]+$", re.IGNORECASE)


def is_garbled_stt(user_text: str, audio_meta: dict | None = None) -> bool:
    cleaned = (user_text or "").lower().strip().strip(".!?,")
    if not cleaned:
        return True
    words = [w.strip(".!?,\"'«»()") for w in cleaned.split() if w.strip(".!?,\"'«»()")]
    if not words:
        return True
    if cleaned in WAKE_WORDS or cleaned in GREETING_WORDS or cleaned in ENGAGED_SHORT_REPLIES:
        return False
    for w in words:
        if _GARBLED_CONSONANT_RUN_RE.search(w):
            return True
    if len(words) == 1:
        tok = words[0]
        if _PURE_CYRILLIC_RE.match(tok) and tok not in _ALLOWED_NO_VOWEL_TOKENS and not _GARBLED_VOWEL_RE.search(tok):
            return True
        if audio_meta is not None and not any(t in cleaned for t in CAMPUS_TRIGGERS):
            vad_avg = audio_meta.get("vad_avg")
            speech_chunks = int(audio_meta.get("speech_chunks", 0) or 0)
            if vad_avg is not None and float(vad_avg) < 0.28 and speech_chunks <= 5:
                return True
    return False


def is_low_snr_audio(
    phrase_peak: int,
    rolling_noise: float,
    min_floor: int,
    is_engaged: bool,
    acoustic_profile: str = "normal",
    vad_ready: bool = True,
    active_threshold: int = 200,
) -> bool:
    if not is_engaged:
        if vad_ready:
            return phrase_peak < max(min_floor // 2, int(rolling_noise * 1.25 + 40))
        return phrase_peak < active_threshold
    if vad_ready:
        mult = 1.22 if acoustic_profile == "noisy" else 1.12
        return phrase_peak < max(min_floor // 2, int(rolling_noise * mult + 30))
    return False


def is_phantom_stt(user_text: str, audio_dur_sec: float, is_engaged: bool) -> bool:
    cleaned = user_text.lower().strip().strip(".!?,")
    if not cleaned:
        return True
    if cleaned in WAKE_WORDS:
        return False
    if is_engaged and cleaned in ENGAGED_SHORT_REPLIES:
        return False
    if len(cleaned) <= 2:
        return True
    if cleaned in ALWAYS_NOISE_STT:
        return True
    if len(cleaned.split()) == 1 and len(cleaned) <= 4 and audio_dur_sec < 1.85:
        if cleaned not in GREETING_WORDS and not any(t in cleaned for t in CAMPUS_TRIGGERS):
            return True
    return False


def dialogue_worker(stt: STTEngine, tts: TTSEngine):
    global current_face_state, current_hud_state, _last_active_dialogue_time, _last_greeting_time, _last_voice_turn_time, is_dialogue_busy, _face_left_time, _last_known_face_ts
    print("[Core] Диалоговый воркер запущен (готов к голосу, тексту и киоску)...")

    _last_gc_time = time.time()

    while not shutdown_event.is_set():
        try:
            item = dialogue_queue.get(timeout=0.2)
        except queue.Empty:
            now_idle = time.time()
            if (
                _face_left_time > 0.0
                and not is_dialogue_busy
                and current_face_state != "TALK"
                and (now_idle - _face_left_time) >= 20.0
                and _face_left_time >= max(_last_active_dialogue_time, _last_greeting_time)
            ):
                if has_active_context() or _last_active_dialogue_time > 0.0 or _last_greeting_time > 0.0:
                    reset_conversation()
                    _last_active_dialogue_time = 0.0
                    _last_greeting_time = 0.0
                    _last_voice_turn_time = 0.0
                    _face_left_time = 0.0
                    _last_known_face_ts = 0.0
                    print("\n[Лицо] 👋 Гость ушёл — контекст диалога сброшен для следующего посетителя.")
                else:
                    _face_left_time = 0.0
            if now_idle - _last_gc_time > 45.0 and not is_dialogue_busy and current_face_state != "TALK":
                gc.collect()
                _last_gc_time = now_idle
            continue

        item_type, payload = item
        if is_muted and item_type in ("GREETING", "SPEAK_DIRECT", "AUDIO"):
            current_hud_state = "MUTED"
            continue
        t_start = time.time()
        user_text = ""
        t_stt = 0.0

        if item_type == "GREETING":
            is_dialogue_busy = True
            barge_in.reset_abort_flag()
            if isinstance(payload, tuple) and len(payload) == 3:
                greeting_text, p_name, p_role = payload
            else:
                greeting_text = payload
                with _pending_greeting_lock:
                    q_meta = _pending_greeting_meta.get(greeting_text)
                    p_name, p_role = q_meta.popleft() if q_meta else ("", "")
                    if q_meta is not None and not q_meta:
                        _pending_greeting_meta.pop(greeting_text, None)
            print(f"\n[Лицо] 👤 Обнаружен человек: \"{greeting_text}\"")
            current_hud_state = "THINKING"
            current_face_state = "IDLE"
            try:
                audio, _, _, _ = tts.synthesize_with_meta(greeting_text)
                diag.trace.log_event({
                    "kind": "greeting",
                    "text": greeting_text,
                    "person_name": p_name,
                    "person_role": p_role,
                    "tts_source": tts.get_last_cache_source() if hasattr(tts, "get_last_cache_source") else "unknown",
                })
                if len(audio) > 0 and not abort_speech_event.is_set():
                    current_hud_state = "SPEAKING"
                    current_face_state = "TALK"
                    barge_in.set_speaking_state(True)
                    try:
                        if safe_play_audio(audio, samplerate=SAMPLE_RATE_TTS):
                            record_assistant_greeting(greeting_text, person_name=p_name, person_role=p_role)
                    finally:
                        current_face_state = "IDLE"
                        barge_in.set_speaking_state(False)
            except Exception as e:
                print(f"[Greeting Audio Error]: {e}")
            finally:
                current_face_state = "IDLE"
            time.sleep(0.35)
            drain_stale_audio_queue()
            is_dialogue_busy = False
            _last_greeting_time = time.time()
            current_hud_state = _idle_hud_state()
            print("Вы: ", end="", flush=True)
            continue

        prev_active_dialogue_time = _last_active_dialogue_time
        full_answer_str = ""
        if item_type == "SPEAK_DIRECT":
            is_dialogue_busy = True
            barge_in.reset_abort_flag()
            speak_text = payload
            print(f"\n[Киоск] 🔊 Озвучивание действия: \"{speak_text}\"")
            current_hud_state = "THINKING"
            current_face_state = "IDLE"
            try:
                audio, _, _, _ = tts.synthesize_with_meta(speak_text)
                diag.trace.log_event({
                    "kind": "speak_direct",
                    "text": speak_text,
                    "tts_source": tts.get_last_cache_source() if hasattr(tts, "get_last_cache_source") else "unknown",
                })
                if len(audio) > 0 and not abort_speech_event.is_set():
                    current_hud_state = "SPEAKING"
                    current_face_state = "TALK"
                    barge_in.set_speaking_state(True)
                    try:
                        safe_play_audio(audio, samplerate=SAMPLE_RATE_TTS)
                    finally:
                        current_face_state = "IDLE"
                        barge_in.set_speaking_state(False)
            except Exception as e:
                print(f"[Direct Speech Audio Error]: {e}")
            finally:
                current_face_state = "IDLE"
            time.sleep(0.3)
            drain_stale_audio_queue()
            is_dialogue_busy = False
            _last_active_dialogue_time = time.time()
            current_hud_state = _idle_hud_state()
            continue

        elif item_type == "TEXT":
            is_dialogue_busy = True
            _last_active_dialogue_time = time.time()
            user_text = payload
            current_hud_state = "THINKING"
            print(f"\n[Чат] Получен текст: \"{user_text}\"")

        elif item_type == "AUDIO":
            if isinstance(payload, tuple) and len(payload) == 2 and isinstance(payload[1], dict):
                audio_buf, audio_meta = payload
                audio_meta = dict(audio_meta)
            else:
                audio_buf = payload
                audio_meta = {}

            if audio_buf is None or len(audio_buf) == 0:
                diag.trace.log_event({"kind": "audio_drop", "reason": "empty_buffer", "source": "mic", "audio": audio_meta})
                current_hud_state = _idle_hud_state()
                continue
            is_dialogue_busy = True
            current_hud_state = "THINKING"
            print("\n[Аудио] Запись получена. Распознавание GigaAM...")
            t0 = time.time()
            user_text = stt.transcribe(audio_buf, sample_rate=SAMPLE_RATE_STT)
            t_stt = time.time() - t0
            if not user_text:
                wav_name = diag.audio.enqueue_save(audio_buf, SAMPLE_RATE_STT, tag="empty")
                audio_meta["wav_file"] = wav_name
                diag.trace.log_event({
                    "kind": "audio_drop",
                    "reason": "empty_stt",
                    "source": "mic",
                    "stt_sec": round(t_stt, 3),
                    "audio": audio_meta,
                })
                print("[STT] Речь не распознана (шум/тишина).")
                is_dialogue_busy = False
                current_hud_state = _idle_hud_state()
                continue

            now = time.time()
            is_dialogue_engaged = (now - _last_active_dialogue_time < DIALOGUE_ENGAGED_SEC)
            in_greeting_grace = (now - _last_greeting_time < GREETING_GRACE_SEC)
            is_engaged_for_short = is_dialogue_engaged or in_greeting_grace
            audio_dur = len(audio_buf) / SAMPLE_RATE_STT
            audio_meta.setdefault("dur_sec", round(audio_dur, 3))

            if is_phantom_stt(user_text, audio_dur, is_engaged_for_short) or is_garbled_stt(user_text, audio_meta):
                wav_name = diag.audio.enqueue_save(audio_buf, SAMPLE_RATE_STT, tag="phantom")
                audio_meta["wav_file"] = wav_name
                diag.trace.log_event({
                    "kind": "audio_drop",
                    "reason": "phantom_stt",
                    "source": "mic",
                    "user_text": user_text,
                    "stt_sec": round(t_stt, 3),
                    "audio": audio_meta,
                })
                print(f"[STT Filter] 🛡️ Отсечён короткий шум/вздох: \"{user_text}\" (длительность {audio_dur:.2f}с)")
                is_dialogue_busy = False
                current_hud_state = _idle_hud_state()
                continue

            cleaned_cmd = user_text.lower().strip().strip(".!?,")
            allow_standby = (
                is_dialogue_engaged
                or is_valid_dialogue_initiator(user_text)
                or (in_greeting_grace and cleaned_cmd in ENGAGED_SHORT_REPLIES)
            )
            if not allow_standby:
                wav_name = diag.audio.enqueue_save(audio_buf, SAMPLE_RATE_STT, tag="standby")
                audio_meta["wav_file"] = wav_name
                diag.trace.log_event({
                    "kind": "audio_drop",
                    "reason": "standby_filter",
                    "source": "mic",
                    "user_text": user_text,
                    "stt_sec": round(t_stt, 3),
                    "audio": audio_meta,
                })
                print(f"[STANDBY Filter] 🛡️ Отсечён посторонний разговор в холле: \"{user_text}\"")
                is_dialogue_busy = False
                current_hud_state = _idle_hud_state()
                continue

            wav_name = diag.audio.enqueue_save(audio_buf, SAMPLE_RATE_STT, tag="ok")
            audio_meta["wav_file"] = wav_name
            prev_active_dialogue_time = _last_active_dialogue_time
            _last_active_dialogue_time = now
            _last_greeting_time = 0.0
            print(f"[STT] Распознано ({t_stt:.2f}с): \"{user_text}\"")

        if item_type != "AUDIO":
            audio_meta = None

        if not user_text:
            is_dialogue_busy = False
            current_hud_state = _idle_hud_state()
            continue

        user_said_farewell = _is_farewell_text(user_text)

        barge_in.reset_abort_flag()
        sentence_q = queue.Queue()
        audio_q = queue.Queue()
        barge_in.register_queue(sentence_q)
        barge_in.register_queue(audio_q)
        t_llm_start = time.time()
        timing_meta = {"first_sent": None, "first_tts": 0.0}
        tts_chunks_meta = []
        tts_chunks_lock = threading.Lock()

        def tts_th():
            try:
                while not shutdown_event.is_set() and not abort_speech_event.is_set():
                    try:
                        item = sentence_q.get(timeout=0.15)
                    except queue.Empty:
                        continue
                    try:
                        if item is None or abort_speech_event.is_set():
                            break
                        idx, sent = item
                        try:
                            audio, engine_name, tts_lat, _ = tts.synthesize_with_meta(sent, clean=False)
                            src = tts.get_last_cache_source() if hasattr(tts, "get_last_cache_source") else "unknown"
                            dur_s = round(len(audio) / SAMPLE_RATE_TTS, 3) if audio is not None and len(audio) > 0 else 0.0
                            with tts_chunks_lock:
                                tts_chunks_meta.append({
                                    "idx": idx,
                                    "text": sent,
                                    "latency_sec": round(tts_lat, 3),
                                    "dur_sec": dur_s,
                                    "source": src,
                                })
                            audio_q.put((idx, sent, audio, engine_name, tts_lat))
                        except Exception as e:
                            print(f"\n[TTS Error] Сбой синтеза фрагмента '{sent[:30]}': {e}")
                            with tts_chunks_lock:
                                tts_chunks_meta.append({
                                    "idx": idx,
                                    "text": sent,
                                    "latency_sec": 0.0,
                                    "dur_sec": 0.0,
                                    "source": "error",
                                })
                            audio_q.put((idx, sent, np.zeros(0, dtype=np.float32), "error", 0.0))
                    finally:
                        sentence_q.task_done()
            except Exception as e:
                print(f"\n[TTS Worker Fatal] Сбой воркера синтеза: {e}")
            finally:
                audio_q.put(None)

        worker_th = threading.Thread(target=tts_th, daemon=True)
        worker_th.start()

        def stream_th():
            try:
                s_idx = 0
                for sent in ask_masha_stream(user_text):
                    if abort_speech_event.is_set():
                        break
                    s_idx += 1
                    if s_idx == 1 and timing_meta["first_sent"] is None:
                        timing_meta["first_sent"] = time.time() - t_llm_start
                    sentence_q.put((s_idx, sent))
            except Exception as e:
                print(f"\n[LLM Stream Error] Сбой генерации: {e}")
            finally:
                sentence_q.put(None)

        llm_th = threading.Thread(target=stream_th, daemon=True)
        llm_th.start()

        ttfa = None
        full_answer_list = []
        total_audio_dur = 0.0

        try:
            while not shutdown_event.is_set():
                if abort_speech_event.is_set():
                    print("\n[Barge-In] 🛑 Речь Маши прервана касанием экрана киоска!")
                    break
                wait_start = time.time()
                item = None
                got_item = False
                while not shutdown_event.is_set():
                    if abort_speech_event.is_set():
                        break
                    try:
                        item = audio_q.get(timeout=0.15)
                        got_item = True
                        break
                    except queue.Empty:
                        if time.time() - wait_start >= 12.0:
                            print("\n[Watchdog] ⚠️ Таймаут ожидания синтеза речи (12с)! Завершение реплики.")
                            break
                if not got_item:
                    if abort_speech_event.is_set():
                        print("\n[Barge-In] 🛑 Речь Маши прервана касанием экрана киоска!")
                    break

                if item is None or abort_speech_event.is_set():
                    break
                idx, sent, audio, engine_name, tts_lat = item
                full_answer_list.append(sent)
                if ttfa is None:
                    ttfa = time.time() - t_start
                    timing_meta["first_tts"] = tts_lat
                    voice_label = "Kokoro-RU"
                    llm_label = get_last_llm_engine()
                    print(f"\n[Маша] [{llm_label} | {voice_label}] (реакция: {ttfa:.2f}с): ", end="", flush=True)
                print(f'"{sent}" ', end="", flush=True)

                if len(audio) > 0:
                    current_hud_state = "SPEAKING"
                    current_face_state = "TALK"
                    barge_in.set_speaking_state(True)
                    dur = len(audio) / SAMPLE_RATE_TTS
                    total_audio_dur += dur
                    try:
                        safe_play_audio(audio, samplerate=SAMPLE_RATE_TTS, keep_open=True)
                    except Exception as e:
                        print(f"[Audio Error]: {e}")
                    finally:
                        barge_in.set_speaking_state(False)
                        if audio_q.empty() or abort_speech_event.is_set():
                            current_face_state = "IDLE"

                if abort_speech_event.is_set():
                    break

            finish_audio_playback(abort=abort_speech_event.is_set())
            current_face_state = "IDLE"

            time.sleep(0.18)

            full_answer_str = " ".join(full_answer_list)
            if ttfa is None:
                ttfa = time.time() - t_start
            total_latency = time.time() - t_start
            llm_stats = get_last_llm_stats()
            llm_1st = timing_meta["first_sent"] if timing_meta["first_sent"] is not None else llm_stats.get("first_chunk", 0.0)
            llm_ttft = llm_stats.get("ttft", 0.0)
            tts_1st = timing_meta["first_tts"]
            tts_src = "cache" if tts_1st < 0.02 else "onnx"
            print(
                f"\n[Конвейер V4.0.0] Реакция TTFA: {ttfa:.2f}с "
                f"(STT: {t_stt:.2f}с | LLM: {llm_1st:.2f}с [ttft {llm_ttft:.2f}с] | TTS1: {tts_1st:.2f}с [{tts_src}]) "
                f"| Речь: {total_audio_dur:.2f}с | Полное: {total_latency:.2f}с\n"
            )
            log_metrics(user_text, full_answer_str, t_stt, ttfa, total_audio_dur, total_latency)
            with tts_chunks_lock:
                chunks_snapshot = list(tts_chunks_meta)
            diag.trace.log_event({
                "kind": "turn",
                "source": "mic" if item_type == "AUDIO" else "text",
                "user_text": user_text,
                "answer_text": full_answer_str,
                "aborted": bool(abort_speech_event.is_set()),
                "stt_sec": round(t_stt, 3),
                "ttfa_sec": round(ttfa, 3),
                "speech_dur_sec": round(total_audio_dur, 3),
                "total_sec": round(total_latency, 3),
                "audio": audio_meta if item_type == "AUDIO" else None,
                "llm": {
                    "engine": llm_stats.get("engine") or get_last_llm_engine(),
                    "requested_model": llm_stats.get("requested_model"),
                    "ttft_sec": round(float(llm_stats.get("ttft", 0.0)), 3),
                    "first_chunk_sec": round(float(llm_stats.get("first_chunk", 0.0)), 3),
                    "total_sec": round(float(llm_stats.get("total", 0.0)), 3),
                    "prompt_tokens": int(llm_stats.get("prompt_tokens", 0) or 0),
                    "cache_hit_tokens": int(llm_stats.get("cache_hit_tokens", 0) or 0),
                    "completion_tokens": int(llm_stats.get("completion_tokens", 0) or 0),
                    "failover_used": bool(llm_stats.get("failover_used", False)),
                    "failover_reason": llm_stats.get("failover_reason", ""),
                    "raw_text": llm_stats.get("raw_text", ""),
                    "emitted_chunks": llm_stats.get("emitted_chunks", []),
                    "blocked_fact_reason": llm_stats.get("blocked_fact_reason"),
                    "blocked_nav_targets": llm_stats.get("blocked_nav_targets", []),
                    "nav_target": llm_stats.get("nav_target"),
                    "censored": bool(llm_stats.get("censored", False)),
                    "weather_used": bool(llm_stats.get("weather_used", False)),
                    "external_query": bool(llm_stats.get("external_query", False)),
                },
                "tts_chunks": chunks_snapshot,
                "kiosk_page": current_kiosk_page,
            })

        except Exception as e:
            print(f"\n[Dialogue Error] Ошибка в конвейере диалога: {e}")
        finally:
            finish_audio_playback(abort=True)
            current_face_state = "IDLE"
            drain_stale_audio_queue()
            is_dialogue_busy = False
            if user_said_farewell:
                _last_active_dialogue_time = 0.0
                _last_greeting_time = 0.0
                _last_voice_turn_time = 0.0
                reset_conversation()
            else:
                now_done = time.time()
                ans_low = full_answer_str.strip().lower()
                is_mishear_reply = (
                    item_type == "AUDIO"
                    and (not ans_low or ans_low.startswith(("извините, не расслышала", "извините, не поняла")))
                )
                if is_mishear_reply:
                    _last_active_dialogue_time = prev_active_dialogue_time
                else:
                    _last_active_dialogue_time = now_done
                    _last_voice_turn_time = now_done
            current_hud_state = _idle_hud_state()
            barge_in.unregister_queue(sentence_q)
            barge_in.unregister_queue(audio_q)
            gc.collect()

        print("Вы: ", end="", flush=True)


def console_chat_loop():
    global shutdown_event
    time.sleep(1.5)
    print("\n" + "=" * 55)
    print("   РЕЖИМ ЧАТА АКТИВЕН: ВЫ МОЖЕТЕ ПИСАТЬ В КОНСОЛЬ!")
    print("   (Напишите вопрос и нажмите Enter)")
    print("=" * 55)
    print("Вы: ", end="", flush=True)

    while not shutdown_event.is_set():
        try:
            line = sys.stdin.readline()
            if not line:
                break
            text = line.strip()
            if text:
                if text.lower() in ["exit", "quit", "выход"]:
                    shutdown_event.set()
                    break
                dialogue_queue.put(("TEXT", text))
            elif not is_dialogue_busy:
                print("Вы: ", end="", flush=True)
        except Exception:
            break


def face_rendering_loop():
    global shutdown_event, _face_loop_active, _face_snapshot_jpeg
    try:
        cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

        fullscreen, screen_x, screen_y, target_w, target_h = get_head_screen_layout()
        cv2.moveWindow(WINDOW_NAME, screen_x, screen_y)
        cv2.resizeWindow(WINDOW_NAME, target_w, target_h)
        if fullscreen:
            cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

        cap_idle = cv2.VideoCapture(str(IDLE_VIDEO)) if IDLE_VIDEO.exists() else None
        talk_frames = []
        cap_talk = None
        if TALK_VIDEO.exists():
            tmp_talk = cv2.VideoCapture(str(TALK_VIDEO))
            try:
                while True:
                    ret_t, frm_t = tmp_talk.read()
                    if not ret_t or frm_t is None:
                        break
                    if frm_t.shape[1] != target_w or frm_t.shape[0] != target_h:
                        frm_t = cv2.resize(frm_t, (target_w, target_h))
                    talk_frames.append(frm_t)
            finally:
                tmp_talk.release()
            if not talk_frames:
                cap_talk = cv2.VideoCapture(str(TALK_VIDEO))

        active_cap = cap_idle
        active_state = "IDLE"
        lip_pos = 0.0
        closing_mouth = False
        blend_buf = np.empty_like(talk_frames[0]) if talk_frames else None

        hud_badges = create_hud_badges(w=190, h=44) if ENABLE_HEAD_HUD else {}

        mode_str = f"полноэкранный на X={screen_x}" if fullscreen else f"оконный ({target_w}x{target_h})"
        lip_str = f"плавный RMS lip-sync ({len(talk_frames)} кадр., 40 Гц)" if talk_frames else "потоковый AVI"
        print(f"[Core] Окно лица инициализировано ({mode_str}, {lip_str}). Статус-индикатор активен.", flush=True)

        invisible_streak = 0
        read_fail_streak = 0
        last_rendered_frame = None
        _face_loop_active = True
        while not shutdown_event.is_set():
            try:
                if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                    invisible_streak += 1
                    if invisible_streak >= 3:
                        shutdown_event.set()
                        break
                else:
                    invisible_streak = 0
            except Exception:
                invisible_streak += 1
                if invisible_streak >= 3:
                    shutdown_event.set()
                    break

            if current_face_state != active_state:
                prev_state = active_state
                active_state = current_face_state
                if active_state == "TALK":
                    closing_mouth = False
                    if not talk_frames and cap_talk is not None:
                        active_cap = cap_talk
                        try:
                            active_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        except Exception:
                            pass
                else:
                    if prev_state == "TALK" and talk_frames and lip_pos > 0.25:
                        closing_mouth = True
                    else:
                        closing_mouth = False
                        lip_pos = 0.0
                        active_cap = cap_idle

            if (active_state == "TALK" or closing_mouth) and talk_frames:
                read_fail_streak = 0
                eff_rms = 0.0 if closing_mouth else (
                    _current_speech_rms if (time.monotonic() - _speech_rms_ts) <= 0.14 else 0.0
                )
                max_idx = float(min(8, len(talk_frames) - 1))
                lip_pos = compute_lip_sync_pos(eff_rms, lip_pos, max_open_idx=max_idx)
                idx0 = min(int(lip_pos), len(talk_frames) - 1)
                idx1 = min(idx0 + 1, len(talk_frames) - 1)
                frac = lip_pos - idx0
                if idx0 != idx1 and 0.04 < frac < 0.96 and blend_buf is not None:
                    cv2.addWeighted(talk_frames[idx0], 1.0 - frac, talk_frames[idx1], frac, 0.0, dst=blend_buf)
                    base_frame = blend_buf
                else:
                    idx_pick = idx1 if frac >= 0.5 else idx0
                    base_frame = talk_frames[idx_pick]

                render_frame = base_frame.copy() if ENABLE_HEAD_HUD else base_frame
                if ENABLE_HEAD_HUD:
                    badge_info = hud_badges.get(current_hud_state)
                    overlay_hud(render_frame, badge_info, target_w, target_h)
                last_rendered_frame = render_frame
                cv2.imshow(WINDOW_NAME, render_frame)
                if closing_mouth and lip_pos <= 0.05:
                    closing_mouth = False
                    lip_pos = 0.0
                    active_cap = cap_idle
            elif active_cap is not None:
                try:
                    ret, frame = active_cap.read()
                    if not ret:
                        active_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ret, frame = active_cap.read()

                    if ret and frame is not None:
                        read_fail_streak = 0
                        if frame.shape[1] == target_w and frame.shape[0] == target_h:
                            render_frame = frame
                        else:
                            render_frame = cv2.resize(frame, (target_w, target_h))
                        if ENABLE_HEAD_HUD:
                            badge_info = hud_badges.get(current_hud_state)
                            overlay_hud(render_frame, badge_info, target_w, target_h)
                        last_rendered_frame = render_frame
                        cv2.imshow(WINDOW_NAME, render_frame)
                    else:
                        read_fail_streak += 1
                except Exception as e:
                    read_fail_streak += 1
                    if read_fail_streak == 1:
                        log.warning(f"[Face Render Warning] Ошибка кадра аватара: {e}")

                if read_fail_streak >= 10:
                    read_fail_streak = 0
                    try:
                        if active_state == "TALK" and TALK_VIDEO.exists() and not talk_frames:
                            if cap_talk is not None:
                                cap_talk.release()
                            cap_talk = cv2.VideoCapture(str(TALK_VIDEO))
                            active_cap = cap_talk
                        elif IDLE_VIDEO.exists():
                            if cap_idle is not None:
                                cap_idle.release()
                            cap_idle = cv2.VideoCapture(str(IDLE_VIDEO))
                            active_cap = cap_idle
                    except Exception as reopen_err:
                        log.warning(f"[Face Render Warning] Переоткрытие видеопотока: {reopen_err}")

            if _face_snapshot_req.is_set():
                _face_snapshot_req.clear()
                jpg_bytes = None
                if last_rendered_frame is not None:
                    try:
                        ok_enc, enc_buf = cv2.imencode(".jpg", last_rendered_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                        if ok_enc:
                            jpg_bytes = enc_buf.tobytes()
                    except Exception:
                        jpg_bytes = None
                _face_snapshot_jpeg = jpg_bytes
                _face_snapshot_done.set()

            try:
                wait_ms = 25 if (active_state == "TALK" or closing_mouth) else (55 if current_hud_state == "THINKING" else 33)
                key = cv2.waitKey(wait_ms) & 0xFF
                if key == 27 or key == ord('q'):
                    shutdown_event.set()
                    break
            except Exception:
                time.sleep(0.03)

        if cap_idle: cap_idle.release()
        if cap_talk: cap_talk.release()
        cv2.destroyAllWindows()
    except Exception as e:
        import traceback
        print(f"[Face Error] Ошибка в окне лица: {e}")
        traceback.print_exc()
        shutdown_event.set()
    finally:
        _face_loop_active = False
        _face_snapshot_done.set()


def audio_capture_loop():
    global shutdown_event, is_kiosk_busy, is_media_playing, last_kiosk_activity, last_media_ping, current_hud_state, is_dialogue_busy, current_face_state, _last_active_dialogue_time, _current_rolling_noise, _mic_stream_active, _last_mic_chunk_ts, _denoiser_ready, _denoiser_backend
    from collections import deque

    chunk_ms = 64
    logged_missing_mic = False
    mic_announced = False
    neural_vad = SileroVAD()
    vad_label = "Silero VAD ONNX (1 поток)" if neural_vad.ready else "RMS Fallback"
    denoiser = SpeechDenoiser()
    _denoiser_ready = bool(denoiser.ready)
    _denoiser_backend = denoiser.backend_label if denoiser.ready else "off"
    denoise_label = denoiser.backend_label if denoiser.ready else "отключён"
    print(f"[Core] Шумоподавитель: {denoise_label}")

    while not shutdown_event.is_set():
        stream = None
        try:
            dev_idx, dev_name = audio_utils.get_best_input_device()
            stream, actual_sr, actual_ch = audio_utils.open_input_stream(dev_idx)
            logged_missing_mic = False
        except Exception as e:
            if not logged_missing_mic:
                print(f"[Core Info] Микрофон не обнаружен ({e}). Повторная проверка каждые 2с (текстовый чат активен)!")
                logged_missing_mic = True
            if shutdown_event.wait(2.0):
                break
            continue

        chunk_size = int(actual_sr * (chunk_ms / 1000.0))

        try:
            avg_noise, auto_thresh = audio_utils.calibrate_ambient_noise(stream, chunk_size, actual_ch, num_chunks=12)
        except Exception:
            avg_noise, auto_thresh = 50, SILENCE_THRESHOLD

        cfg = audio_utils.load_audio_config()
        manual_threshold = cfg.get("silence_threshold")
        min_floor = manual_threshold if manual_threshold is not None else SILENCE_THRESHOLD
        mode_label = "ручной" if manual_threshold is not None else "адаптивный"
        prefix = "[Core] Микрофон:" if not mic_announced else "[Core Audio] Микрофон переподключён:"
        print(f"{prefix} \"{dev_name}\" ({actual_sr} Гц, {actual_ch} кан.). Фон шума: {avg_noise}, Порог VAD: {max(min_floor, auto_thresh)} ({mode_label}), Детектор: {vad_label}, Шумодав: {denoise_label}")
        mic_announced = True

        recording = False
        recorded_frames = []
        pre_roll = deque(maxlen=4)
        recorded_clean_frames = []
        pre_roll_clean = deque(maxlen=4)
        rolling_noise = float(avg_noise)
        _current_rolling_noise = int(rolling_noise)
        barge_in_streak = 0
        utt_vad_max = 0.0
        utt_vad_sum = 0.0
        utt_vad_cnt = 0
        turn_detector.reset()
        neural_vad.reset()
        denoiser.reset()

        try:
            with stream:
                _mic_stream_active = True
                while not shutdown_event.is_set():
                    if _recalibrate_noise_event.is_set():
                        _recalibrate_noise_event.clear()
                        try:
                            new_avg, _ = audio_utils.calibrate_ambient_noise(stream, chunk_size, actual_ch, num_chunks=24)
                            rolling_noise = float(new_avg)
                            _current_rolling_noise = int(rolling_noise)
                            print(f"\n[Админка] 🎚️ Калибровка шума завершена: новый базовый фон={_current_rolling_noise}")
                        except Exception as cal_err:
                            print(f"\n[Админка] ⚠️ Ошибка калибровки шума: {cal_err}")
                        denoiser.reset()
                        continue

                    data, overflowed = stream.read(chunk_size)
                    _last_mic_chunk_ts = time.monotonic()
                    if actual_ch > 1:
                        samples = data[:, 0]
                    else:
                        samples = data.flatten()

                    amplitude = int(max(int(samples.max()), -int(samples.min())))
                    now = time.time()
                    is_engaged = (now - _last_active_dialogue_time < DIALOGUE_ENGAGED_SEC)
                    ap = ACOUSTIC_PROFILES.get(active_acoustic_profile, ACOUSTIC_PROFILES["normal"])

                    if not recording and not is_dialogue_busy and not is_media_playing and current_face_state != "TALK" and current_hud_state not in ("THINKING", "SPEAKING"):
                        rolling_noise = 0.96 * rolling_noise + 0.04 * amplitude
                        _current_rolling_noise = int(rolling_noise)

                    if is_media_playing and (now - max(last_kiosk_activity, last_media_ping) > 600.0):
                        is_media_playing = False
                    if is_kiosk_busy and not is_media_playing and (now - last_kiosk_activity > 60.0):
                        is_kiosk_busy = False
                        if current_hud_state == "KIOSK":
                            current_hud_state = _idle_hud_state()

                    base_dyn = max(min_floor, int(rolling_noise * ap["rms_mult"] + ap["rms_add"]))
                    active_threshold = base_dyn + (0 if is_engaged else 120) + (100 if is_kiosk_busy else 0)

                    if ENABLE_VOICE_BARGE_IN and current_face_state == "TALK" and not is_media_playing and not barge_in.is_echo_window_active(cooldown_sec=0.25):
                        if amplitude > active_threshold + 160:
                            barge_in_streak += 1
                            if barge_in_streak >= 3:
                                barge_in.trigger_interruption(reason="voice_barge_in")
                                current_face_state = "IDLE"
                                current_hud_state = "LISTENING"
                                is_dialogue_busy = False
                                barge_in_streak = 0
                                recording = True
                                recorded_frames.clear()
                                pre_roll.clear()
                                recorded_clean_frames.clear()
                                pre_roll_clean.clear()
                                utt_vad_max = 0.0
                                utt_vad_sum = 0.0
                                utt_vad_cnt = 0
                                turn_detector.reset()
                                neural_vad.reset()
                                denoiser.reset()
                                print("\r[Микрофон] ⚡ Перебивание распознано! Слушаю...", end="", flush=True)
                                continue
                        else:
                            barge_in_streak = 0

                    if is_muted:
                        current_hud_state = "MUTED"
                    if is_muted or current_face_state == "TALK" or is_dialogue_busy or is_media_playing or current_hud_state in ("THINKING", "SPEAKING", "MUTED"):
                        recording = False
                        recorded_frames.clear()
                        pre_roll.clear()
                        recorded_clean_frames.clear()
                        pre_roll_clean.clear()
                        utt_vad_max = 0.0
                        utt_vad_sum = 0.0
                        utt_vad_cnt = 0
                        turn_detector.reset()
                        neural_vad.reset()
                        denoiser.reset()
                        barge_in_streak = 0
                        continue

                    if barge_in.is_echo_window_active(cooldown_sec=0.35):
                        recording = False
                        recorded_frames.clear()
                        pre_roll.clear()
                        recorded_clean_frames.clear()
                        pre_roll_clean.clear()
                        utt_vad_max = 0.0
                        utt_vad_sum = 0.0
                        utt_vad_cnt = 0
                        turn_detector.reset()
                        neural_vad.reset()
                        denoiser.reset()
                        continue

                    chunk_16k = samples if actual_sr == 16000 else audio_utils.resample_to_16k(samples, actual_sr)
                    use_denoise = bool(denoiser.ready and denoiser_enabled)
                    if use_denoise:
                        wet_mix = 1.0 if active_acoustic_profile in ("noisy", "normal") else 0.85
                        clean_16k = denoiser.process_chunk(chunk_16k, wet=wet_mix)
                    else:
                        clean_16k = chunk_16k

                    vad_prob = None
                    if neural_vad.ready:
                        vad_input = clean_16k if (use_denoise and len(clean_16k) > 0) else chunk_16k
                        vad_prob = neural_vad.process_chunk(vad_input)
                        vad_thresh = 0.35 if recording else (ap["vad_engaged"] if is_engaged else (ap["vad_kiosk"] if is_kiosk_busy else ap["vad_idle"]))
                        floor_ok = amplitude > max(min_floor // 2, int(rolling_noise * ap["floor_mult"] + ap["floor_add"]))
                        is_speech_chunk = (vad_prob >= vad_thresh) and (recording or floor_ok)
                    else:
                        is_speech_chunk = (amplitude > active_threshold)

                    if is_speech_chunk:
                        if not recording:
                            recording = True
                            utt_vad_max = 0.0
                            utt_vad_sum = 0.0
                            utt_vad_cnt = 0
                            turn_detector.reset()
                            recorded_frames.extend(pre_roll)
                            pre_roll.clear()
                            recorded_clean_frames.extend(pre_roll_clean)
                            pre_roll_clean.clear()
                            print("\r[Микрофон] 🎙️ Слушаю...", end="", flush=True)
                        if vad_prob is not None:
                            vp = float(vad_prob)
                            utt_vad_max = max(utt_vad_max, vp)
                            utt_vad_sum += vp
                            utt_vad_cnt += 1
                        recorded_frames.append(samples)
                        if len(clean_16k) > 0:
                            recorded_clean_frames.append(clean_16k)
                        turn_detector.evaluate_chunk(amplitude, active_threshold, is_engaged, is_kiosk_busy, is_speech_override=True)
                    elif recording:
                        if vad_prob is not None:
                            vp = float(vad_prob)
                            utt_vad_max = max(utt_vad_max, vp)
                            utt_vad_sum += vp
                            utt_vad_cnt += 1
                        recorded_frames.append(samples)
                        if len(clean_16k) > 0:
                            recorded_clean_frames.append(clean_16k)
                        _, should_commit, duration_sec = turn_detector.evaluate_chunk(amplitude, active_threshold, is_engaged, is_kiosk_busy, is_speech_override=False)
                        if should_commit:
                            speech_chunks = turn_detector.speech_frames_count
                            total_td_chunks = turn_detector.speech_frames_count + turn_detector.silence_counter
                            commit_reason = "max_timeout" if total_td_chunks >= turn_detector.max_phrase_chunks else "silence"
                            vad_max_val = round(utt_vad_max, 3) if utt_vad_cnt > 0 else None
                            vad_avg_val = round(utt_vad_sum / utt_vad_cnt, 3) if utt_vad_cnt > 0 else None
                            recording = False
                            utt_vad_max = 0.0
                            utt_vad_sum = 0.0
                            utt_vad_cnt = 0
                            turn_detector.reset()
                            neural_vad.reset()
                            raw_phrase = np.concatenate(recorded_frames)
                            phrase_clean = np.concatenate(recorded_clean_frames) if recorded_clean_frames else None
                            recorded_frames.clear()
                            pre_roll.clear()
                            recorded_clean_frames.clear()
                            pre_roll_clean.clear()

                            min_dur = 0.85 if is_kiosk_busy else (0.35 if is_engaged else 0.60)
                            min_speech_chunks = 6 if is_kiosk_busy else (3 if is_engaged else 5)
                            if speech_chunks >= min_speech_chunks and len(raw_phrase) > actual_sr * min_dur:
                                if is_muted or is_dialogue_busy or is_media_playing or current_hud_state in ("THINKING", "SPEAKING", "MUTED") or current_face_state == "TALK":
                                    continue

                                phrase_i32 = raw_phrase.astype(np.int32)
                                phrase_peak = int(np.max(np.abs(phrase_i32)))
                                phrase_rms = round(float(np.sqrt(np.mean(phrase_i32.astype(np.float64) ** 2))), 1)
                                audio_meta = {
                                    "peak": phrase_peak,
                                    "rms": phrase_rms,
                                    "rolling_noise": int(rolling_noise),
                                    "vad_max": vad_max_val,
                                    "vad_avg": vad_avg_val,
                                    "dur_sec": round(duration_sec, 3),
                                    "speech_chunks": int(speech_chunks),
                                    "commit_reason": commit_reason,
                                    "engaged": bool(is_engaged),
                                    "kiosk_busy": bool(is_kiosk_busy),
                                    "acoustic_profile": active_acoustic_profile,
                                }

                                if is_low_snr_audio(
                                    phrase_peak,
                                    rolling_noise,
                                    min_floor,
                                    is_engaged,
                                    acoustic_profile=active_acoustic_profile,
                                    vad_ready=neural_vad.ready,
                                    active_threshold=active_threshold,
                                ):
                                    phrase_16k_drop = audio_utils.resample_to_16k(raw_phrase, actual_sr)
                                    drop_tag = "lowsnr_eng" if is_engaged else "lowsnr"
                                    drop_reason = "low_snr_engaged" if is_engaged else "low_snr"
                                    audio_meta["wav_file"] = diag.audio.enqueue_save(phrase_16k_drop, SAMPLE_RATE_STT, tag=drop_tag)
                                    diag.trace.log_event({
                                        "kind": "audio_drop",
                                        "reason": drop_reason,
                                        "source": "mic",
                                        "audio": audio_meta,
                                    })
                                    print("\r[Микрофон] 🛡️ Отсечён фоновый шум холла (низкий SNR)        \r", end="", flush=True)
                                    continue

                                if use_denoise and phrase_clean is not None and len(phrase_clean) > 0:
                                    phrase_16k = phrase_clean
                                    clean_rms = round(float(np.sqrt(np.mean(phrase_16k.astype(np.float64) ** 2))), 1)
                                    audio_meta["clean_rms"] = clean_rms
                                    audio_meta["denoised"] = True
                                    if clean_rms < 75.0:
                                        audio_meta["wav_file"] = diag.audio.enqueue_save(phrase_16k, SAMPLE_RATE_STT, tag="dnoise")
                                        diag.trace.log_event({
                                            "kind": "audio_drop",
                                            "reason": "denoiser_silence",
                                            "source": "mic",
                                            "audio": audio_meta,
                                        })
                                        print("\r[Микрофон] 🛡️ Отсечён фоновый шум после шумодава        \r", end="", flush=True)
                                        continue
                                else:
                                    phrase_16k = audio_utils.resample_to_16k(raw_phrase, actual_sr)

                                current_hud_state = "THINKING"
                                dialogue_queue.put(("AUDIO", (phrase_16k, audio_meta)))
                                print(f"\r[Микрофон] ⏳ Записано {duration_sec:.1f}с, распознаю...        ", flush=True)
                            else:
                                print("\r                                                   \r", end="", flush=True)
                    else:
                        pre_roll.append(samples)
                        if len(clean_16k) > 0:
                            pre_roll_clean.append(clean_16k)
        except Exception as e:
            if not shutdown_event.is_set():
                print(f"\n[Core Audio Error] Сбой потока захвата звука: {e}. Переподключение через 2с...")
                log.warning(f"[Audio Reconnect] Сбой потока захвата звука: {e}")
                try:
                    if stream is not None:
                        stream.close()
                except Exception:
                    pass
                if shutdown_event.wait(2.0):
                    break
        finally:
            _mic_stream_active = False


def main():
    global shutdown_event, current_face_state, current_hud_state, _tts_engine_ref
    try:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00008000)
        print("[Core] 🚀 Приоритет процесса повышен до ABOVE_NORMAL (защита от джиттера)")
    except Exception:
        pass

    print("=" * 60, flush=True)
    print("  ПРОМО-РОБОТ «МАША» V4.0.0 ЗАПУЩЕН", flush=True)
    print("=" * 60, flush=True)

    try:
        warmup_gigachat_async()
    except Exception:
        pass
    print("[Core] Загрузка синтеза речи Kokoro TTS...", flush=True)
    tts = TTSEngine(default_voice=config_manager.get_state().get("tts_voice", "sveta"))
    _tts_engine_ref = tts
    print("[Core] Загрузка распознавания речи GigaAM STT...", flush=True)
    stt = STTEngine()

    if robot_body:
        try:
            print("[Core] Активация моторов головы и слежения за лицом...", flush=True)
            robot_body.enable_face_tracking()
        except Exception as e:
            print(f"[Core Warning] Не удалось инициализировать тело: {e}")

    print("[Core] Озвучивание приветственной фразы...", flush=True)
    try:
        with _audio_out_lock:
            _ensure_audio_stream(SAMPLE_RATE_TTS, 1)
        startup_audio = tts.synthesize("Привет! Я готова к общению.")
        if len(startup_audio) > 0:
            current_hud_state = "SPEAKING"
            current_face_state = "TALK"
            try:
                safe_play_audio(startup_audio, samplerate=SAMPLE_RATE_TTS)
            finally:
                current_face_state = "IDLE"
                current_hud_state = _idle_hud_state()
        else:
            finish_audio_playback(abort=False)
    except Exception as e:
        print(f"[Core Warning] ⚠️ Предупреждение: не удалось воспроизвести приветственную фразу ({e}). Продолжение запуска...")
        finish_audio_playback(abort=True)
        current_face_state = "IDLE"
        current_hud_state = _idle_hud_state()

    print("[Core] Запуск диалогового конвейера...", flush=True)
    worker_th = threading.Thread(target=dialogue_worker, args=(stt, tts), daemon=True)
    worker_th.start()

    audio_th = threading.Thread(target=audio_capture_loop, daemon=True)
    audio_th.start()

    chat_th = threading.Thread(target=console_chat_loop, daemon=True)
    chat_th.start()

    bridge_th = threading.Thread(target=start_face_bridge, daemon=True)
    bridge_th.start()

    try:
        face_rendering_loop()
    except KeyboardInterrupt:
        print("\nОстановка по сигналу...", flush=True)
    finally:
        shutdown_event.set()
        try:
            close_audio_output()
            time.sleep(0.12)
        except Exception:
            pass
        try:
            audio_th.join(timeout=0.8)
        except Exception:
            pass
        try:
            worker_th.join(timeout=0.8)
        except Exception:
            pass
        try:
            diag.flush(1.0)
        except Exception:
            pass
        print("Робот Маша V4.0.0 успешно остановлен.", flush=True)


if __name__ == "__main__":
    main()
