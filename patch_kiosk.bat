@echo off
setlocal
title Masha V4.0.0 - Kiosk Setup
cd /d "%~dp0"

echo ============================================================
echo   MASHA V4.0.0: KIOSK, FACE BRIDGE AND VOICE SETUP
echo ============================================================
echo.

set "PY_EXE="

if exist "%~dp0venv\Scripts\python.exe" (
    "%~dp0venv\Scripts\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=%~dp0venv\Scripts\python.exe"
    ) else (
        echo [*] Adapting venv for user %USERNAME%...
        if exist "%~dp0check_env.py" (
            if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
                "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%~dp0check_env.py" >nul 2>&1
            ) else (
                py -3 "%~dp0check_env.py" >nul 2>&1
            )
        )
        "%~dp0venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 (
            set "PY_EXE=%~dp0venv\Scripts\python.exe"
        )
    )
)

if not defined PY_EXE (
    if exist "%~dp0..\venv\Scripts\python.exe" (
        "%~dp0..\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=%~dp0..\venv\Scripts\python.exe"
    )
)
if not defined PY_EXE (
    if exist "C:\Masha_DeployV4.0.0\venv\Scripts\python.exe" (
        "C:\Masha_DeployV4.0.0\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV4.0.0\venv\Scripts\python.exe"
    )
)
if not defined PY_EXE (
    if exist "C:\Masha_DeployV3.5.0\venv\Scripts\python.exe" (
        "C:\Masha_DeployV3.5.0\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV3.5.0\venv\Scripts\python.exe"
    )
)
if not defined PY_EXE (
    if exist "C:\Masha_DeployV3.3.0\venv\Scripts\python.exe" (
        "C:\Masha_DeployV3.3.0\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV3.3.0\venv\Scripts\python.exe"
    )
)
if not defined PY_EXE (
    if exist "C:\Masha_DeployV3.2.2\venv\Scripts\python.exe" (
        "C:\Masha_DeployV3.2.2\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV3.2.2\venv\Scripts\python.exe"
    )
)
if not defined PY_EXE (
    if exist "C:\Masha_DeployV3\venv\Scripts\python.exe" (
        "C:\Masha_DeployV3\venv\Scripts\python.exe" -c "import sys" >nul 2>&1
        if not errorlevel 1 set "PY_EXE=C:\Masha_DeployV3\venv\Scripts\python.exe"
    )
)

if not defined PY_EXE (
    py -3 -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=py -3"
    )
)

if not defined PY_EXE (
    python -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        set "PY_EXE=python"
    )
)

if not defined PY_EXE (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
        set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    ) else if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" (
        set "PY_EXE=%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    ) else if exist "C:\Python312\python.exe" (
        set "PY_EXE=C:\Python312\python.exe"
    ) else if exist "C:\Python311\python.exe" (
        set "PY_EXE=C:\Python311\python.exe"
    ) else if exist "C:\Python310\python.exe" (
        set "PY_EXE=C:\Python310\python.exe"
    ) else if exist "C:\Program Files\Python312\python.exe" (
        set "PY_EXE=C:\Program Files\Python312\python.exe"
    )
)

if not defined PY_EXE (
    echo [ERROR] Python not found in system!
    echo Please make sure Python 3.10+ is installed or on PATH.
    pause
    exit /b 1
)

echo [*] Python launcher: %PY_EXE%
echo.

%PY_EXE% patch_kiosk.py
if errorlevel 1 (
    echo.
    echo [WARNING] patch_kiosk.py exited with error code: %errorlevel%
)

echo.
pause
