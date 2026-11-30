@echo off
chcp 65001 >nul
title Исправление сети и DNS робота Маша V4.0.0
cd /d "%~dp0"

set "NO_ELEVATE=0"
set "NO_PAUSE=0"
for %%A in (%*) do (
    if /I "%%~A"=="--no-elevate" set "NO_ELEVATE=1"
    if /I "%%~A"=="--dry-run" set "NO_ELEVATE=1"
    if /I "%%~A"=="--no-pause" set "NO_PAUSE=1"
)

if "%NO_ELEVATE%"=="0" (
    net session >nul 2>&1
    if errorlevel 1 (
        echo [*] Запрос прав Администратора для настройки сетевых адаптеров...
        powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
        exit /b 0
    )
)

set "PY_EXE="
if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=%~dp0venv\Scripts\python.exe"
)
if not defined PY_EXE if exist "C:\Masha_DeployV4.0.0\venv\Scripts\python.exe" (
    "C:\Masha_DeployV4.0.0\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV4.0.0\venv\Scripts\python.exe"
)
if not defined PY_EXE if exist "D:\Masha_DeployV4.0.0\venv\Scripts\python.exe" (
    "D:\Masha_DeployV4.0.0\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=D:\Masha_DeployV4.0.0\venv\Scripts\python.exe"
)
if not defined PY_EXE (
    py -3.12 -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=py -3.12"
)
if not defined PY_EXE (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PY_EXE=python"
)

if not defined PY_EXE (
    echo [!] ОШИБКА: Python не найден!
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

%PY_EXE% "%~dp0fix_robot_network.py" --apply %*
set "SCRIPT_RC=%errorlevel%"
echo.
if "%NO_PAUSE%"=="0" pause
exit /b %SCRIPT_RC%
