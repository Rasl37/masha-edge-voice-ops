# Masha v4.0.0 — Edge Voice Pipeline, Kiosk Bridge & Ops Tooling

Комплекс модернизации, системной интеграции и эксплуатации автономного голосового промо-робота «Маша» (ЧКИ РУК) на маломощном бортовом ПК (`Intel Core i5-7500T`, 8 GB RAM, Windows 10 LTSC, **без GPU и без PyTorch**).

Вся обработка звука (шумоподавление, детекция речи, распознавание и синтез голоса) работает **локально на CPU** через `ONNX Runtime`, а во внешнее облако уходят только текстовые запросы к LLM с многоуровневым резервированием.

---

## Контекст и аппаратная платформа

Система разворачивается поверх штатной программной платформы робота `DynRobot` (веб-камера, биометрия/распознавание лиц, сервоприводы головы и шасси) и связывает её с современным голосовым конвейером:

- **Два экрана:** основной сенсорный дисплей на корпусе (веб-киоск для посетителей и скрытая панель оператора) и второй дисплей на голове робота (анимированное лицо с синхронизацией губ под громкость речи).
- **Два сетевых интерфейса:** изолированный локальный Ethernet-канал (`11.0.0.2/24`) к внутреннему контроллеру шасси/телеметрии (без выхода в интернет) и Wi-Fi-адаптер для связи с облачными LLM API и удалённого администрирования.
- **Локальный HTTP-мост (`:8765`):** объединяет веб-киоск (`PHP/JS`), движок робота (`DynRobot`) и голосовой движок (`robot_core.py`).

---

## Архитектура конвейера

```mermaid
flowchart LR
    Mic["Микрофон (16 kHz)"] --> Denoise["DPDFNet-baseline ONNX<br/>(12.9 ms / 64 ms, RTF 0.20)"]
    Denoise --> VAD["Silero VAD ONNX + Adaptive EOU<br/>(0.83 ms / chunk)"]
    VAD --> STT["GigaAM v3 CTC INT8 ONNX<br/>(~0.2 s CPU)"]
    STT --> Guard["Safety & Closed-World Fact Guard"]
    Guard --> LLM["DeepSeek API (Primary)<br/>+ GigaChat 3-tier Failover"]
    LLM --> Agg["SentenceAggregator +<br/>RU G2P / Text Normalizer"]
    Agg --> TTS["Kokoro-RU INT8 ONNX<br/>+ Disk Audio Cache"]
    TTS --> Audio["PortAudio + RMS Lip-Sync (40 Hz)"]

    Kiosk["Сенсорный киоск (PHP/JS)<br/>+ Админ-панель"] <-->|"HTTP JSON :8765"| Bridge["robot_core.py Bridge"]
    Dyn["DynRobot (:5000)<br/>FaceSDK / Сервоприводы"] <-->|"face / telemetry / mute / lock"| Bridge
    Bridge <--> LLM
    Barge["BargeInController (< 250 ms)"] -.->|"Abort / Drain"| TTS
    Barge -.-> Audio
```

---

## Производительность на Edge-устройстве (`i5-7500T`, CPU-Only)

Замеры сняты в реальных условиях работы на бортовом ПК (4C/4T @ 2.70–3.30 GHz, TDP 35 W, ONNX Runtime CPU):

| Компонент | Движок / Модель | Латентность / RTF | Примечание |
| :--- | :--- | :--- | :--- |
| Шумоподавление | `DPDFNet-baseline` ONNX (1 thread) | `12.94 ms` на `64 ms` чанк (`RTF 0.202`) | Fallback на `GTCRN` ONNX |
| Детекция речи | `Silero VAD` ONNX (1 thread) | `0.83 ms` на чанк (`RTF 0.013`) | + адаптивный детектор конца фразы (EOU) |
| Распознавание (STT) | `GigaAM v3 CTC` INT8 ONNX | `~0.18–0.25 s` | Полностью локально на CPU |
| LLM-ответ (TTFA — время до первого звука) | `DeepSeek` + 3-tier `GigaChat` | `~1.0–1.5 s` TTFT | >92% попаданий в prompt cache + потоковый синтез |
| Синтез речи (TTS) | `Kokoro-RU` INT8 ONNX | `0.00 s` из кэша / пофразово | Русский G2P (ударения, числа, `ё`) |
| Прерывание (Barge-In — перебивание голосом/тачем) | `BargeInController` | `< 250 ms` | Моментальный сброс аудио-очередей при касании экрана или новой речи |

---

## Эксплуатация, сеть и отказоустойчивость (Ops / Reliability)

Решения, внедрённые для круглосуточной автономной работы робота в общественном холле:

1. **Разделение локальной и внешней сети (`fix_robot_network.py`, `fix_robot_network.bat`):**
   - На роботе одновременно активны Ethernet-линк к внутренней плате управления (`11.0.0.2/24`) и Wi-Fi с выходом в интернет. Скрипт оставляет локальный интерфейс без шлюза по умолчанию и без DNS (с повышенной метрикой `500`), чтобы Windows не отправляла интернет-трафик в изолированный Ethernet-сегмент, а также проверяет связность DNS и HTTPS.
2. **Отказоустойчивый LLM-шлюз и контроль ответов (`brain_llm.py`):**
   - 3-уровневый failover (`DeepSeek` → `GigaChat-3-Ultra` → резервный шлюз Сбера `GigaChat-2-Max`) с circuit breaker и очисткой системных прокси-переменных.
   - Детерминированные фильтры фактов и команд (Fact Guard / Nav Guard): сверяют номера телефонов, кабинеты, адреса и команды переключения страниц киоска со справочной базой (`config/knowledge_base.json`) и не дают языковой модели выдумывать несуществующие данные.
3. **Стабильность работы под Windows и панель оператора (`robot_core.py`, `patch_kiosk.py`):**
   - Программное отключение режима выделения `QuickEdit` у консоли Windows (`SetConsoleMode`): в интерактивной сессии случайный клик по окну терминала не замораживает вывод `stdout` и не блокирует встроенный HTTP-сервер.
   - Скрытая веб-админка в киоске (открывается по PIN-коду): переключение сценариев мероприятия, оперативное объявление на день, калибровка уровня шума, контроль баланса API, возврат головы робота в нейтральное положение и сворачивание окон только на основном сенсорном экране (не затрагивая экран лица).
4. **Наблюдаемость и диагностика (`pipeline/diagnostics.py`):**
   - Структурированный журнал событий `trace.jsonl` (тайминги STT/LLM/TTS, параметры аудио, прерывания) и кольцевой буфер WAV-фрагментов (`debug_audio/`) для разбора проблем распознавания в шумном зале.

---

## Структура проекта

```text
.
├── robot_core.py                # Основной оркестратор, HTTP-мост (:8765), аудиоцикл, окно лица
├── brain_llm.py                 # Потоковый LLM, 3-tier failover, prompt caching, Fact/Nav/Safety guards
├── normalizer.py                # Нормализация русского текста, чисел, дат, формул и аббревиатур для TTS
├── name_validator.py            # Фильтр и валидация имён гостей киоска
├── config_manager.py            # Потокобезопасное управление config/*.json и PIN-авторизация
├── stt_engine.py                # Обёртка GigaAM v3 CTC INT8 (ONNX Runtime)
├── tts_engine.py                # Обёртка Kokoro-RU INT8 + дисковый кэш синтеза
├── audio_utils.py               # Детекция микрофона и вывод аудио (PortAudio/sounddevice)
├── robot_body.py                # Интерфейс команд к платформе DynRobot
├── fix_robot_network.py         # Разделение маршрутов Ethernet (11.0.0.2/24) и Wi-Fi + проверка DNS/HTTPS
├── patch_kiosk.py               # Идемпотентный патчер киоска (dynrobot.js, cheboksary.i, config.txt)
├── apply_update.bat             # Скрипт резервного копирования и выкладки обновлений на робота
├── pipeline/                    # Модули real-time аудиоконвейера
│   ├── denoiser.py              # DPDFNet-baseline & GTCRN ONNX шумоподавление
│   ├── neural_vad.py            # Silero VAD ONNX
│   ├── turn_detector.py         # Адаптивный детектор конца фразы (EOU)
│   ├── barge_in.py              # Менеджер мгновенного прерывания речи
│   ├── sentence_aggregator.py   # Потоковая нарезка предложений для TTS
│   └── diagnostics.py           # JSONL-трассировка и отладочная запись аудио
├── model_tts/kokoro/ru_g2p.py   # Русский G2P + защита от ё-омографов
├── kiosk_modern/                # Обновлённый веб-интерфейс киоска (PHP/JS/CSS)
└── config/                      # Конфигурация знаний, пресетов мероприятий и VIP-персон
```

---

## Требования к весам моделей (не включены в Git)

Бинарные веса `.onnx` и `.bin` исключены через `.gitignore`. Для полноценного голосового запуска разложите модели по каталогам:

| Каталог | Файлы | Назначение |
| :--- | :--- | :--- |
| `model_denoise/` | `dpdfnet_baseline.onnx` (опц. `gtcrn_simple.onnx`) | Нейросетевой шумодав 16 кГц |
| `model_vad/` | `silero_vad.onnx` | Голосовая активность (VAD) |
| `model_stt/gigaam_v3_ctc/` | `v3_ctc.int8.onnx` | Распознавание русской речи |
| `model_tts/kokoro/` | `model_quantized.onnx`, `masha.bin`, `sveta.bin` | Синтез речи Kokoro-RU + голоса |
| `espeak-ng-data/` | данные `espeak-ng` | Фонематизация `ru_g2p` |

---

## Настройка и запуск

1. Создайте виртуальное окружение и установите зависимости:
   ```powershell
   python -m venv venv
   .\venv\Scripts\pip install -r requirements.txt
   ```
2. Задайте переменные окружения (ориентир — [`.env.example`](.env.example)):
   ```powershell
   $env:DEEPSEEK_API_KEY="ваш_ключ"
   $env:GIGACHAT_CREDENTIALS="ваш_base64_ключ"   # опционально, для резервного LLM
   ```
3. Запуск сервиса и инструментов эксплуатации:
   ```powershell
   python robot_core.py
   # При необходимости:
   python fix_robot_network.py
   python patch_kiosk.py
   ```
