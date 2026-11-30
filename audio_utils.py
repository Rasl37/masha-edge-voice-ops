import json
import math
from pathlib import Path
from typing import Tuple, Optional, Dict, Any, List
import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly

RAW_DIR = Path(__file__).resolve().parent
cand_dir = Path(str(RAW_DIR).replace("Робот", "Robot"))
CURRENT_DIR = cand_dir if cand_dir.exists() else RAW_DIR
CONFIG_PATH = CURRENT_DIR / "audio_config.json"


def load_audio_config() -> Dict[str, Any]:
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[Audio Warning] Не удалось прочесть {CONFIG_PATH}: {e}")
    return {}


def save_audio_config(device_index: Optional[int] = None,
                      threshold: Optional[int] = None,
                      device_name: Optional[str] = None) -> bool:
    config = load_audio_config()
    if device_index is not None:
        config["device_index"] = device_index
    if device_name is not None:
        config["device_name"] = device_name
    if threshold is not None:
        config["silence_threshold"] = threshold
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[Audio Error] Ошибка сохранения {CONFIG_PATH}: {e}")
        return False


def clear_audio_device_override() -> bool:
    config = load_audio_config()
    changed = False
    for k in ("device_index", "device_name"):
        if k in config:
            config.pop(k, None)
            changed = True
    if not changed and not CONFIG_PATH.exists():
        return True
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        print(f"[Audio Error] Ошибка очистки устройства в {CONFIG_PATH}: {e}")
        return False


def list_audio_devices() -> List[Dict[str, Any]]:
    devices = sd.query_devices()
    input_devices = []
    default_in = sd.default.device[0] if sd.default.device else -1

    for idx, d in enumerate(devices):
        if d.get("max_input_channels", 0) > 0:
            is_default = (idx == default_in)
            input_devices.append({
                "index": idx,
                "name": d.get("name", "Unknown"),
                "channels": d.get("max_input_channels", 1),
                "default_samplerate": int(d.get("default_samplerate", 44100)),
                "hostapi": d.get("hostapi", 0),
                "is_default": is_default
            })
    return input_devices


def get_best_input_device() -> Tuple[int, str]:
    config = load_audio_config()
    cfg_idx = config.get("device_index")
    devices = sd.query_devices()

    if cfg_idx is not None and isinstance(cfg_idx, int) and 0 <= cfg_idx < len(devices):
        dev = devices[cfg_idx]
        if dev.get("max_input_channels", 0) > 0:
            return cfg_idx, dev.get("name", f"Device #{cfg_idx}")

    default_in = sd.default.device[0] if sd.default.device else -1
    if default_in >= 0 and default_in < len(devices):
        dev = devices[default_in]
        if dev.get("max_input_channels", 0) > 0:
            return default_in, dev.get("name", f"Device #{default_in}")

    for idx, d in enumerate(devices):
        if d.get("max_input_channels", 0) > 0:
            name_lower = d.get("name", "").lower()
            if any(k in name_lower for k in ["микрофон", "mic", "array", "usb", "furo"]):
                return idx, d.get("name", f"Device #{idx}")

    for idx, d in enumerate(devices):
        if d.get("max_input_channels", 0) > 0:
            return idx, d.get("name", f"Device #{idx}")

    return 0, "Default Device"


def open_input_stream(device_idx: Optional[int] = None,
                      target_sr: int = 16000,
                      chunk_ms: int = 64) -> Tuple[sd.InputStream, int, int]:
    if device_idx is None:
        device_idx, _ = get_best_input_device()

    dev_info = sd.query_devices(device_idx)
    def_sr = int(dev_info.get("default_samplerate", 44100))
    max_ch = dev_info.get("max_input_channels", 1)

    candidates = [
        (target_sr, 1),
        (def_sr, 1),
        (def_sr, min(2, max_ch)),
        (48000, 1),
        (48000, min(2, max_ch)),
        (44100, 1),
        (44100, min(2, max_ch))
    ]

    unique_candidates = []
    seen = set()
    for item in candidates:
        if item not in seen:
            seen.add(item)
            unique_candidates.append(item)

    last_error = None
    for sr, ch in unique_candidates:
        chunk_size = int(sr * (chunk_ms / 1000.0))
        try:
            stream = sd.InputStream(
                device=device_idx,
                samplerate=sr,
                channels=ch,
                dtype="int16",
                blocksize=chunk_size
            )
            stream.start()
            return stream, sr, ch
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"Не удалось открыть микрофон (устройство #{device_idx}): {last_error}")


def resample_to_16k(audio_int16: np.ndarray, orig_sr: int) -> np.ndarray:
    if orig_sr == 16000 or len(audio_int16) == 0:
        return audio_int16

    try:
        src_sr = int(orig_sr)
        gcd = math.gcd(src_sr, 16000)
        up = 16000 // gcd
        down = src_sr // gcd
        resampled = resample_poly(audio_int16.astype(np.float32), up, down)
        return np.clip(np.rint(resampled), -32768, 32767).astype(np.int16)
    except Exception:
        old_indices = np.arange(len(audio_int16))
        new_len = int(len(audio_int16) * 16000 / orig_sr)
        new_indices = np.linspace(0, len(audio_int16) - 1, new_len)
        return np.interp(new_indices, old_indices, audio_int16).astype(np.int16)


def calibrate_ambient_noise(stream: sd.InputStream,
                            chunk_size: int,
                            channels: int,
                            num_chunks: int = 15) -> Tuple[int, int]:
    amplitudes = []
    for _ in range(num_chunks):
        data, _ = stream.read(chunk_size)
        if channels > 1:
            samples = data[:, 0]
        else:
            samples = data.flatten()
        amp = int(np.max(np.abs(samples.astype(np.int32))))
        amplitudes.append(amp)

    avg_noise = int(np.mean(amplitudes)) if amplitudes else 80
    threshold = max(250, min(3500, int(avg_noise * 1.65 + 150)))
    return avg_noise, threshold
