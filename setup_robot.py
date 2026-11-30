import sys
import shutil
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

BASE_DIR = Path(__file__).resolve().parent
print("=" * 60)
print("  ПОДГОТОВКА И НАСТРОЙКА РОБОТА МАША (ВЕРСИЯ V4.0.0)")
print("=" * 60)
print()

non_interactive = ("--no-interactive" in sys.argv) or (not sys.stdin.isatty())

print("[1/5] Проверка словарей eSpeak-NG...")
espeak_target = Path(r"C:\espeak-ng-data")
espeak_source = BASE_DIR / "espeak-ng-data"

if not espeak_target.exists():
    if espeak_source.exists():
        print(f"[*] Копирование eSpeak-NG в {espeak_target}...")
        try:
            shutil.copytree(str(espeak_source), str(espeak_target))
            print(f"[OK] Данные eSpeak-NG успешно скопированы в {espeak_target}!")
        except Exception as e:
            print(f"[!] Не удалось скопировать в C:\\: {e}. Будет использован локальный путь.")
    else:
        print("[!] Внимание: папка espeak-ng-data не найдена в дистрибутиве.")
else:
    print(f"[OK] Каталог {espeak_target} уже присутствует на диске.")

print("\n[2/5] Проверка моделей GigaAM v3 CTC (int8) и Silero VAD...")
stt_onnx = BASE_DIR / "model_stt" / "gigaam_v3_ctc" / "v3_ctc.int8.onnx"
vad_onnx = BASE_DIR / "model_vad" / "silero_vad.onnx"

if stt_onnx.exists():
    print(f"[OK] GigaAM v3 int8 найдена ({stt_onnx.stat().st_size / (1024*1024):.1f} МБ): {stt_onnx.name}")
else:
    print("[!] Предупреждение: model_stt/gigaam_v3_ctc/v3_ctc.int8.onnx не найден.")

if vad_onnx.exists():
    print(f"[OK] Silero VAD ONNX найден ({vad_onnx.stat().st_size / (1024*1024):.1f} МБ): {vad_onnx.name}")
else:
    print("[!] Предупреждение: model_vad/silero_vad.onnx не найден (будет использован откат на RMS).")

print("\n[3/5] Проверка виртуального окружения venv...")
cfg_path = BASE_DIR / "venv" / "pyvenv.cfg"
venv_python = BASE_DIR / "venv" / "Scripts" / "python.exe"

venv_ok = False
if venv_python.exists():
    import subprocess
    try:
        res = subprocess.run([str(venv_python), "-c", "import sys; print(sys.version)"], 
                             capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            venv_ok = True
            print("[OK] Виртуальное окружение venv функционирует штатно!")
    except Exception:
        venv_ok = False

if not venv_ok and cfg_path.exists():
    candidates = [
        Path.home() / "AppData" / "Local" / "Programs" / "Python" / "Python312",
        Path(r"C:\Program Files\Python312"),
        Path(r"C:\Python312")
    ]
    base_py = None
    for cand in candidates:
        if (cand / "python.exe").exists():
            base_py = cand
            break
            
    if base_py:
        try:
            cfg_content = f"home = {base_py}\ninclude-system-site-packages = false\nversion = 3.12.3\nexecutable = {base_py / 'python.exe'}\ncommand = {base_py / 'python.exe'} -m venv {BASE_DIR / 'venv'}\n"
            cfg_path.write_text(cfg_content, encoding="utf-8")
            print(f"[OK] pyvenv.cfg успешно перепривязан к системному Python: {base_py}")
        except Exception as e:
            print(f"[!] Не удалось обновить pyvenv.cfg: {e}")
    else:
        print("[!] Системный Python 3.12 не найден по стандартным путям.")

print("\n[4/5] Тестирование инициализации движков TTS и STT...")
sys.path.insert(0, str(BASE_DIR))

try:
    import tts_engine
    tts = tts_engine.TTSEngine()
    print("[OK] Модуль синтеза речи Kokoro-RU (TTS) успешно загружен!")
except Exception as e:
    print(f"[-] Ошибка загрузки TTS: {e}")

try:
    import stt_engine
    stt = stt_engine.STTEngine()
    if stt.ready:
        print("[OK] Модуль распознавания речи GigaAM v3 CTC (int8) успешно загружен!")
    else:
        print("[!] Модуль STT загружен без локальной модели.")
except Exception as e:
    print(f"[-] Ошибка загрузки STT: {e}")

try:
    from pipeline.neural_vad import SileroVAD
    vad = SileroVAD()
    if vad.ready:
        print("[OK] Нейросетевой детектор речи Silero VAD (ONNX) успешно загружен!")
    else:
        print("[!] Silero VAD не загружен (активен резервный RMS VAD).")
except Exception as e:
    print(f"[-] Ошибка загрузки Silero VAD: {e}")

try:
    import brain_llm
    print("[OK] Модуль диалогового интеллекта (GigaChat) проверен!")
except Exception as e:
    print(f"[-] Ошибка загрузки brain_llm: {e}")

print("\n[5/5] Настройка микрофона...")
try:
    import audio_utils
    devices = audio_utils.list_audio_devices()
    cfg = audio_utils.load_audio_config()
    saved_idx = cfg.get("device_index")
    saved_name = cfg.get("device_name")

    if not devices:
        print("[!] Входные аудиоустройства (микрофоны) не обнаружены.")
    else:
        print("Доступные микрофоны:")
        valid_indices = set()
        for d in devices:
            idx = d["index"]
            valid_indices.add(idx)
            tags = []
            if d.get("is_default"):
                tags.append("ПО УМОЛЧАНИЮ WINDOWS")
            if saved_idx is not None and idx == saved_idx:
                tags.append("ТЕКУЩИЙ В CONFIG")
            tag_str = f" [{' | '.join(tags)}]" if tags else ""
            print(f"  [{idx:2d}] {d['name']} ({d['channels']} кан., {d['default_samplerate']} Гц){tag_str}")

        if saved_idx is None:
            print("Сейчас выбран режим: системный микрофон Windows по умолчанию.")
        else:
            print(f"Сейчас в audio_config.json зафиксирован индекс [{saved_idx}] ({saved_name or ''}).")

        if not non_interactive:
            choice = input(
                "\nВведите номер [индекс] микрофона для фиксации, "
                "'default' (или 0) для системного по умолчанию, или Enter чтобы оставить без изменений: "
            ).strip()
            if choice:
                low = choice.lower()
                if low in ("default", "win", "auto"):
                    if audio_utils.clear_audio_device_override():
                        print("[OK] Сброшено: будет использоваться микрофон Windows по умолчанию.")
                elif choice.isdigit():
                    chosen_idx = int(choice)
                    if chosen_idx in valid_indices:
                        chosen_dev = next(d for d in devices if d["index"] == chosen_idx)
                        audio_utils.save_audio_config(device_index=chosen_idx, device_name=chosen_dev["name"])
                        print(f"[OK] Сохранён микрофон [{chosen_idx}] {chosen_dev['name']} в audio_config.json!")
                    elif chosen_idx == 0:
                        if audio_utils.clear_audio_device_override():
                            print("[OK] Сброшено: будет использоваться микрофон Windows по умолчанию.")
                    else:
                        print(f"[!] Индекс [{chosen_idx}] не найден в списке микрофонов. Настройка не изменена.")
                else:
                    print("[!] Некорректный ввод. Настройка микрофона не изменена.")
except Exception as e:
    print(f"[-] Ошибка настройки микрофона: {e}")

print()
print("=" * 60)
print("  НАСТРОЙКА УСПЕШНО ЗАВЕРШЕНА!")
print("=" * 60)
print("Доступные варианты запуска:")
print("  1. chat_masha.bat  — тестовый текстовый чат с озвучкой")
print("  2. start_robot.bat — полный запуск с видео-лицом и микрофоном")
print()
