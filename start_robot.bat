@echo off
chcp 65001 >nul
title Masha Robot V4.0.0 (CHKI RUK) [PyTorch-Free ONNX Release]
cd /d "%~dp0"

powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c >nul 2>&1

echo ============================================================
echo   STARTING PROMO ROBOT MASHA V4.0.0 [PYTORCH-FREE RELEASE]
echo   GigaAM-v3 int8 + Silero VAD + RMS Lip-Sync + Kokoro-RU
echo ============================================================
echo [*] Loading neural models (GigaAM + Kokoro + GigaChat)...
echo [*] Power profile set to High Performance.
echo [*] Please wait a few seconds...
echo.

"%~dp0venv\Scripts\python.exe" -c "import sys" >nul 2>&1
if errorlevel 1 (
    echo [*] Adapting venv to user %USERNAME%...
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%~dp0check_env.py"
    ) else (
        py -3.12 "%~dp0check_env.py"
    )
)

set ESPEAK_DATA_PATH=C:\espeak-ng-data
if not exist "C:\espeak-ng-data" (
    if exist "%~dp0espeak-ng-data" (
        echo [*] Deploying eSpeak-NG data...
        xcopy /E /I /Y /Q "%~dp0espeak-ng-data" "C:\espeak-ng-data" >nul
    )
)

:RUN_LOOP
"%~dp0venv\Scripts\python.exe" -u robot_core.py
set "EXIT_CODE=%errorlevel%"
if "%EXIT_CODE%"=="0" goto CLEAN_EXIT

echo.
echo [-] Robot finished with error code: %EXIT_CODE%. Auto-restarting in 3 seconds...
echo     (Press Ctrl+C to stop Masha completely)
timeout /t 3 /nobreak >nul
goto RUN_LOOP

:CLEAN_EXIT
echo.
echo [+] Robot exited cleanly.
pause
