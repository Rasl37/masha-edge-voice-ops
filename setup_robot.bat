@echo off
chcp 65001 >nul
title Setup Masha Robot V4.0.0
cd /d "%~dp0"

if exist ".\venv\Scripts\python.exe" (
    .\venv\Scripts\python.exe setup_robot.py
    goto :DONE
)

where python >nul 2>&1
if %errorlevel% equ 0 (
    python setup_robot.py
    goto :DONE
)

where py >nul 2>&1
if %errorlevel% equ 0 (
    py -3 setup_robot.py
    goto :DONE
)

echo [!] Ошибка: Python не обнаружен в системе.
echo Пожалуйста, установите официальный Python 3.12 x64 с галочкой 'Add Python to PATH'.
pause
exit /b 1

:DONE
pause
