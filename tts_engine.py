import os
import sys
import json
import time
import atexit
import queue
import threading
from pathlib import Path
import warnings

os.environ["TRANSFORMERS_VERBOSITY"] = "error"
warnings.filterwarnings("ignore")

import numpy as np
import onnxruntime as ort
import hashlib
from collections import OrderedDict
from normalizer import clean_text_for_tts

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
CURRENT_DIR = cand_dir if cand_dir.exists() else RAW_DIR

ESPEAK_DIR = r"C:\espeak-ng-data"
if not os.path.exists(ESPEAK_DIR):
    local_espeak = CURRENT_DIR / "espeak-ng-data"
    if not local_espeak.exists():
        local_espeak = RAW_DIR / "espeak-ng-data"
    if local_espeak.exists():
        import shutil
        try:
            shutil.copytree(str(local_espeak), ESPEAK_DIR)
            print(f"[TTS] Автоматически развернут каталог eSpeak-NG: {ESPEAK_DIR}")
        except Exception as e:
            print(f"[TTS Warning] Не удалось скопировать в {ESPEAK_DIR}: {e}, используем локальный путь")
            ESPEAK_DIR = str(local_espeak)

os.environ["ESPEAK_DATA_PATH"] = ESPEAK_DIR

from phonemizer.backend.espeak.wrapper import EspeakWrapper
if os.path.exists(os.path.join(ESPEAK_DIR, "espeak-ng.dll")):
    EspeakWrapper.set_library(os.path.join(ESPEAK_DIR, "espeak-ng.dll"))
    EspeakWrapper.set_data_path(ESPEAK_DIR)

KOKORO_DIR = CURRENT_DIR / "model_tts" / "kokoro"
if not KOKORO_DIR.exists():
    for alt in [
        RAW_DIR / "model_tts" / "kokoro",
        Path(r"C:\Masha_DeployV4.0.0\model_tts\kokoro"),
        CURRENT_DIR.parent / "Masha_DeployV3" / "model_tts" / "kokoro",
        Path(r"C:\Masha_DeployV3\model_tts\kokoro"),
        Path(r"C:\Robot\Masha_DeployV3\model_tts\kokoro"),
        CURRENT_DIR.parent / "Masha_Portable_V4" / "model_tts" / "kokoro"
    ]:
        if alt.exists():
            KOKORO_DIR = alt
            break
sys.path.insert(0, str(KOKORO_DIR))

class TTSEngine:

    def __init__(self, default_voice: str = "sveta"):
        self.sample_rate = 24000
        self.ready = False
        self.current_voice = default_voice
        self.voices = {}
        self._tls = threading.local()

        try:
            print(f"[TTS] Загрузка Kokoro-RU (ONNX INT8, голос по умолчанию: {default_voice})...")
            from ru_g2p import RuG2P
            self.g2p = RuG2P(espeak_data=ESPEAK_DIR, vocab_path=KOKORO_DIR / "config.json")
            
            config_path = KOKORO_DIR / "config.json"
            with open(config_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            self.vocab = cfg["vocab"]

            model_onnx_path = KOKORO_DIR / "model_quantized.onnx"
            sess_options = ort.SessionOptions()
            cpu_threads = min(8, max(2, os.cpu_count() or 4))
            sess_options.intra_op_num_threads = cpu_threads
            sess_options.inter_op_num_threads = 1
            sess_options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            sess_options.add_session_config_entry("session.intra_op.allow_spinning", "0")
            self.sess = ort.InferenceSession(
                str(model_onnx_path), 
                sess_options, 
                providers=["CPUExecutionProvider"]
            )

            for v_name in ["masha", "sveta"]:
                v_path = KOKORO_DIR / f"{v_name}.bin"
                if v_path.exists():
                    self.voices[v_name] = np.fromfile(str(v_path), dtype=np.float32).reshape(510, 256)
                    print(f"[TTS] Загружен профиль голоса: {v_name}")

            self._cache_lock = threading.Lock()
            self._ram_cache = OrderedDict()
            self._max_ram_cache = 120
            self._max_disk_cache_files = 400
            self._disk_writes_since_prune = 0
            self.cache_dir = CURRENT_DIR / "cache_tts"
            try:
                self.cache_dir.mkdir(exist_ok=True)
                self._prune_disk_cache()
            except Exception as ce:
                print(f"[TTS Warning] Не удалось создать папку кэша {self.cache_dir}: {ce}")

            self._disk_write_queue = queue.Queue(maxsize=64)
            self._disk_writer_thread = threading.Thread(target=self._disk_writer_loop, daemon=True)
            self._disk_writer_thread.start()
            atexit.register(self.flush_cache)

            self.ready = True

            warmup_phrases = [
                "Привет!", "Здравствуйте!", "Конечно!", "Да, конечно!",
                "С удовольствием!", "Слушаю вас!", "Рада вас видеть!",
                "Добрый день!", "Добрый вечер!", "Доброе утро!",
                "Поняла!", "Отличная идея!", "Хорошо!",
                "Поняла вас.", "Понимаю!", "Отлично!",
                "Включаю фотобудку, улыбнитесь!",
                "Возвращаю в главное меню!",
                "Закрываю, возвращаемся в главное меню!"
            ]
            for wp in warmup_phrases:
                try:
                    self.synthesize(wp, voice=self.current_voice, clean=False)
                except Exception:
                    pass

            print("[TTS] Kokoro-RU успешно инициализирован (Кэш аудио активен)!")
        except Exception as e:
            import traceback
            print(f"[TTS Error] Сбой загрузки Kokoro-RU: {e}")
            traceback.print_exc()

    def _disk_writer_loop(self):
        while True:
            item = self._disk_write_queue.get()
            try:
                if item is None:
                    break
                cache_file, audio = item
                tmp_file = cache_file.with_suffix(".tmp.npy")
                try:
                    np.save(str(tmp_file), audio)
                    os.replace(tmp_file, cache_file)
                    self._disk_writes_since_prune += 1
                    if self._disk_writes_since_prune >= 25:
                        self._disk_writes_since_prune = 0
                        self._prune_disk_cache()
                except Exception:
                    try:
                        if tmp_file.exists():
                            tmp_file.unlink()
                    except OSError:
                        pass
            finally:
                self._disk_write_queue.task_done()

    def flush_cache(self):
        try:
            self._disk_write_queue.join()
        except Exception:
            pass

    def _prune_disk_cache(self):
        try:
            files = [p for p in self.cache_dir.glob("*.npy") if not p.name.endswith(".tmp.npy")]
            if len(files) <= self._max_disk_cache_files:
                return
            keep_count = max(50, self._max_disk_cache_files - 50)
            files_with_mtime = []
            for p in files:
                try:
                    files_with_mtime.append((p.stat().st_mtime, p))
                except OSError:
                    pass
            files_with_mtime.sort(key=lambda x: x[0])
            to_delete = len(files_with_mtime) - keep_count
            for _, p in files_with_mtime[:max(0, to_delete)]:
                try:
                    p.unlink()
                except OSError:
                    pass
        except Exception:
            pass

    def set_voice(self, voice_name: str):
        if voice_name in self.voices:
            self.current_voice = voice_name
            print(f"[TTS] Активный голос переключен на: {voice_name}")
        else:
            print(f"[TTS Warning] Голос '{voice_name}' не найден. Доступны: {list(self.voices.keys())}")

    def get_last_cache_source(self) -> str:
        return getattr(self._tls, "last_source", "empty")

    def synthesize(self, text: str, voice: str = None, clean: bool = True) -> np.ndarray:
        if not text or not str(text).strip() or not self.ready:
            self._tls.last_source = "empty"
            return np.zeros(0, dtype=np.float32)

        if clean:
            try:
                norm_text = clean_text_for_tts(text)
            except Exception:
                norm_text = str(text).strip()
        else:
            norm_text = str(text).strip()

        if not norm_text:
            self._tls.last_source = "empty"
            return np.zeros(0, dtype=np.float32)

        v_name = voice or self.current_voice

        cache_key = hashlib.md5(f"{norm_text}_{v_name}".encode("utf-8")).hexdigest()
        with self._cache_lock:
            if cache_key in self._ram_cache:
                self._ram_cache.move_to_end(cache_key)
                self._tls.last_source = "ram"
                return self._ram_cache[cache_key]

        cache_file = self.cache_dir / f"{cache_key}.npy"
        if cache_file.exists():
            try:
                audio = np.load(str(cache_file))
                try:
                    os.utime(cache_file, None)
                except OSError:
                    pass
                with self._cache_lock:
                    self._ram_cache[cache_key] = audio
                    self._ram_cache.move_to_end(cache_key)
                    if len(self._ram_cache) > self._max_ram_cache:
                        self._ram_cache.popitem(last=False)
                self._tls.last_source = "disk"
                return audio
            except Exception:
                pass

        style = self.voices.get(v_name, self.voices.get("sveta", self.voices.get("masha")))
        if style is None:
            self._tls.last_source = "empty"
            return np.zeros(0, dtype=np.float32)

        try:
            ipa, oov = self.g2p(norm_text)
            ids = [self.vocab[c] for c in ipa if c in self.vocab]
            if not ids:
                self._tls.last_source = "empty"
                return np.zeros(0, dtype=np.float32)
            if len(ids) > len(style):
                ids = ids[:len(style)]

            input_ids = np.array([[0, *ids, 0]], dtype=np.int64)
            style_idx = min(len(ids) - 1, len(style) - 1)
            style_vec = style[style_idx][None]
            speed = np.array([1.10], dtype=np.float32)

            audio = self.sess.run(
                None,
                {
                    "input_ids": input_ids,
                    "style": style_vec,
                    "speed": speed,
                }
            )[0].astype(np.float32)

            with self._cache_lock:
                self._ram_cache[cache_key] = audio
                self._ram_cache.move_to_end(cache_key)
                if len(self._ram_cache) > self._max_ram_cache:
                    self._ram_cache.popitem(last=False)
            try:
                self._disk_write_queue.put_nowait((cache_file, audio))
            except queue.Full:
                pass
            except Exception:
                pass

            self._tls.last_source = "onnx"
            return audio
        except Exception as e:
            print(f"[TTS Error] Ошибка синтеза фразы '{norm_text}': {e}")
            self._tls.last_source = "empty"
            return np.zeros(0, dtype=np.float32)

    def synthesize_with_meta(self, text: str, voice: str = None, clean: bool = True) -> tuple:
        t0 = time.time()
        audio = self.synthesize(text, voice, clean=clean)
        lat = time.time() - t0
        dur = len(audio) / self.sample_rate if len(audio) > 0 else 0.0
        return audio, "Kokoro-RU", lat, dur
