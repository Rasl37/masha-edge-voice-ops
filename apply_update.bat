@echo off
chcp 65001 >nul
title Обновление Маши V4.0.0 на роботе
color 0B

echo =======================================================================
echo     ПРИМЕНЕНИЕ ОБНОВЛЕНИЯ ДЛЯ МАШИ V4.0.0 (ЧКИ РУК)
echo     GigaAM-v3 int8 + Silero VAD ONNX + RMS Lip-Sync (PyTorch-Free)
echo =======================================================================
echo.

set SCRIPT_DIR=%~dp0
set TARGET_V4=

if exist "%SCRIPT_DIR%venv\Scripts\python.exe" (
    set "TARGET_V4=%SCRIPT_DIR%"
) else if exist "%SCRIPT_DIR%..\venv\Scripts\python.exe" (
    set "TARGET_V4=%SCRIPT_DIR%..\"
) else if exist "C:\Masha_DeployV4.0.0\venv\Scripts\python.exe" (
    set "TARGET_V4=C:\Masha_DeployV4.0.0\"
) else if exist "D:\Masha_DeployV4.0.0\venv\Scripts\python.exe" (
    set "TARGET_V4=D:\Masha_DeployV4.0.0\"
)

if "%TARGET_V4%"=="" (
    echo [-] Папка Masha_DeployV4.0.0 с venv не найдена автоматически.
    echo Пожалуйста, укажите полный путь к папке Masha_DeployV4.0.0 на роботе:
    set /p TARGET_V4="Путь к V4.0.0: "
)

echo [*] Целевая папка V4.0.0: %TARGET_V4%
if not exist "%TARGET_V4%\venv\Scripts\python.exe" (
    echo [!] ОШИБКА: По указанному пути не найден venv\Scripts\python.exe!
    pause
    exit /b 1
)

echo [*] Создание бэкапа скриптов...
set "HH=%time:~0,2%"
if "%HH:~0,1%"==" " set "HH=0%HH:~1,1%"
set "TIMESTAMP=%date:~6,4%%date:~3,2%%date:~0,2%_%HH%%time:~3,2%"
set "BACKUP_DIR=%TARGET_V4%\backup_%TIMESTAMP%"
mkdir "%BACKUP_DIR%" >nul 2>&1

for %%F in (brain_llm.py tts_engine.py normalizer.py robot_core.py config_manager.py name_validator.py fix_robot_network.py fix_robot_network.bat audio_utils.py robot_body.py stt_engine.py setup_robot.py setup_robot.bat requirements.txt start_robot.bat patch_kiosk.bat patch_kiosk.py) do (
    if exist "%TARGET_V4%\%%F" (
        copy /y "%TARGET_V4%\%%F" "%BACKUP_DIR%\" >nul
    )
)

if exist "%TARGET_V4%\pipeline" (
    xcopy /e /i /y "%TARGET_V4%\pipeline" "%BACKUP_DIR%\pipeline" >nul 2>&1
)

if exist "%TARGET_V4%\config" (
    xcopy /e /i /y "%TARGET_V4%\config" "%BACKUP_DIR%\config" >nul 2>&1
)

set "KIOSK_BACKUP=%BACKUP_DIR%\kiosk"
for %%K in (
    "C:\Denwer\home\cheboksary\www\dynrobot.js"
    "C:\Denwer\WebServers\home\cheboksary\www\dynrobot.js"
    "D:\Denwer\home\cheboksary\www\dynrobot.js"
    "C:\DynRobot\scripts\cheboksary.i"
    "D:\DynRobot\scripts\cheboksary.i"
    "C:\DynRobot\config.txt"
    "D:\DynRobot\config.txt"
) do (
    if exist "%%~K" (
        if not exist "%KIOSK_BACKUP%" mkdir "%KIOSK_BACKUP%" >nul 2>&1
        copy /y "%%~K" "%KIOSK_BACKUP%\" >nul
    )
)
echo [+] Бэкап сохранен в: %BACKUP_DIR%

echo [*] Установка скриптов V4.0.0...
set "UPDATE_FAILED=0"
for %%F in (brain_llm.py tts_engine.py normalizer.py robot_core.py config_manager.py name_validator.py fix_robot_network.py fix_robot_network.bat audio_utils.py robot_body.py stt_engine.py setup_robot.py setup_robot.bat requirements.txt start_robot.bat patch_kiosk.bat patch_kiosk.py) do (
    if exist "%SCRIPT_DIR%%%F" (
        copy /y "%SCRIPT_DIR%%%F" "%TARGET_V4%\%%F" >nul
        if errorlevel 1 (
            echo   [-] Ошибка копирования %%F!
            set "UPDATE_FAILED=1"
        ) else (
            echo   + Обновлен: %%F
        )
    )
)

if exist "%SCRIPT_DIR%kiosk_modern" (
    if not exist "%TARGET_V4%\kiosk_modern" mkdir "%TARGET_V4%\kiosk_modern" >nul 2>&1
    xcopy /e /i /y "%SCRIPT_DIR%kiosk_modern" "%TARGET_V4%\kiosk_modern" >nul
    echo   + Обновлена папка: kiosk_modern\
)

if exist "%SCRIPT_DIR%pipeline" (
    if not exist "%TARGET_V4%\pipeline" mkdir "%TARGET_V4%\pipeline" >nul 2>&1
    xcopy /e /i /y "%SCRIPT_DIR%pipeline" "%TARGET_V4%\pipeline" >nul
    echo   + Обновлен модуль: pipeline\ (SileroVAD ONNX, Barge-In, SentenceAggregator, TurnDetector)
)

if exist "%SCRIPT_DIR%config" (
    if not exist "%TARGET_V4%\config" mkdir "%TARGET_V4%\config" >nul 2>&1
    xcopy /e /i /y "%SCRIPT_DIR%config" "%TARGET_V4%\config" >nul
    echo   + Обновлены конфиги: config\ (knowledge_base, events, vips)
)

if exist "%SCRIPT_DIR%model_vad" (
    if not exist "%TARGET_V4%\model_vad" mkdir "%TARGET_V4%\model_vad" >nul 2>&1
    xcopy /e /i /y "%SCRIPT_DIR%model_vad" "%TARGET_V4%\model_vad" >nul
    echo   + Обновлена папка: model_vad\ (silero_vad.onnx)
)

if exist "%SCRIPT_DIR%model_stt\gigaam_v3_ctc" (
    if not exist "%TARGET_V4%\model_stt\gigaam_v3_ctc" mkdir "%TARGET_V4%\model_stt\gigaam_v3_ctc" >nul 2>&1
    xcopy /e /i /y "%SCRIPT_DIR%model_stt\gigaam_v3_ctc" "%TARGET_V4%\model_stt\gigaam_v3_ctc" >nul
    echo   + Обновлена папка: model_stt\gigaam_v3_ctc\
)

if exist "%SCRIPT_DIR%model_tts\kokoro\ru_g2p.py" (
    if not exist "%TARGET_V4%\model_tts\kokoro" mkdir "%TARGET_V4%\model_tts\kokoro" >nul 2>&1
    copy /y "%SCRIPT_DIR%model_tts\kokoro\ru_g2p.py" "%TARGET_V4%\model_tts\kokoro\ru_g2p.py" >nul
    echo   + Обновлен: model_tts\kokoro\ru_g2p.py (исправление акцента и Е/Ё)
)

for %%A in ("streamvideo 3.avi" "streamvideo 12.avi" "model.xml") do (
    if exist "%SCRIPT_DIR%Avatar\DubayGirl\%%~A" (
        if not exist "%TARGET_V4%\Avatar\DubayGirl" mkdir "%TARGET_V4%\Avatar\DubayGirl" >nul 2>&1
        copy /y "%SCRIPT_DIR%Avatar\DubayGirl\%%~A" "%TARGET_V4%\Avatar\DubayGirl\%%~A" >nul
        echo   + Обновлен аватар: Avatar\DubayGirl\%%~A
    )
)

if exist "%SCRIPT_DIR%FaceDB" (
    echo [*] Проверка и синхронизация базы лиц FaceDB (VIP персоны)...
    for %%D in ("C:\DynRobot\FaceDB" "D:\DynRobot\FaceDB" "C:\dynrobot\FaceDB" "D:\dynrobot\FaceDB") do (
        if exist "%%~dpD" (
            if not exist "%%~D" mkdir "%%~D" >nul 2>&1
            xcopy /e /i /y "%SCRIPT_DIR%FaceDB" "%%~D" >nul
            echo   + База лиц FaceDB синхронизирована: %%~D
        )
    )
)

if "%UPDATE_FAILED%"=="1" (
    echo [!] ОШИБКА: Некоторые файлы не удалось скопировать! Проверьте права доступа.
    pause
    exit /b 1
)

"%TARGET_V4%\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
if errorlevel 1 (
    echo [*] Адаптация venv под текущего пользователя (%USERNAME%)...
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%TARGET_V4%\check_env.py"
    ) else (
        py -3.12 "%TARGET_V4%\check_env.py"
    )
)

"%TARGET_V4%\venv\Scripts\python.exe" -c "import scipy, onnx_asr" >nul 2>&1
if errorlevel 1 (
    echo [*] Доустановка зависимостей V4.0.0...
    "%TARGET_V4%\venv\Scripts\python.exe" -m pip install -r "%TARGET_V4%\requirements.txt" >nul 2>&1
)

if exist "%SCRIPT_DIR%cache_tts" (
    echo [*] Копирование готового кэша стандартных фраз (0 ms задержки)...
    xcopy /e /i /y "%SCRIPT_DIR%cache_tts" "%TARGET_V4%\cache_tts" >nul
    echo   + Аудиокэш стандартных фраз успешно установлен.
)

echo [*] Проверка и валидация кэша речи...
"%TARGET_V4%\venv\Scripts\python.exe" "%TARGET_V4%\prebake_cache.py"
if errorlevel 1 (
    echo [!] ПРЕДУПРЕЖДЕНИЕ: Ошибка при предварительном прогреве кэша речи!
)

echo.
echo [*] Запуск синхронизации киоска и отключения старых звуков...
call "%SCRIPT_DIR%patch_kiosk.bat"
if errorlevel 1 (
    echo [!] ОШИБКА: Сбой при патчинге киоска робота!
    pause
    exit /b 1
)

echo.
echo =======================================================================
echo  [ГОТОВО] Маша V4.0.0 обновлена (GigaAM-v3 int8 + Silero VAD + LipSync)!
echo  Для запуска робота используйте: %TARGET_V4%\start_robot.bat
echo =======================================================================
echo.
pause
