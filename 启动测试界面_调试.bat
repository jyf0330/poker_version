@echo off
setlocal

cd /d "%~dp0"
set "PYTHONPATH=%cd%\src"
if not exist "%cd%\artifacts\logs" mkdir "%cd%\artifacts\logs"
set "LOG_FILE=%cd%\artifacts\logs\gui_launch_debug.log"
set "PYTHON_EXE=C:\Users\11277\AppData\Local\Programs\Python\Python310\python.exe"

if exist "%PYTHON_EXE%" (
    "%PYTHON_EXE%" -m poker_vision.gui 1>>"%LOG_FILE%" 2>&1
) else (
    python -m poker_vision.gui 1>>"%LOG_FILE%" 2>&1
)

if errorlevel 1 (
    echo.
    echo Launch failed. Check artifacts\logs\gui_launch_debug.log for details.
    pause
    exit /b 1
)

endlocal
