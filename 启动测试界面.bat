@echo off
setlocal

cd /d "%~dp0"
set "PYTHONPATH=%cd%\src"
set "LOG_FILE=%cd%\gui_launch.log"
set "PYTHON_EXE=C:\Users\11277\AppData\Local\Programs\Python\Python310\python.exe"

if exist "%PYTHON_EXE%" (
    "%PYTHON_EXE%" -m poker_vision.gui 1>>"%LOG_FILE%" 2>&1
    if errorlevel 1 goto launch_failed
    exit /b 0
)

python -m poker_vision.gui 1>>"%LOG_FILE%" 2>&1
if errorlevel 1 goto launch_failed
exit /b 0

:launch_failed
echo.
echo Launch failed. Check gui_launch.log for details.
pause
exit /b 1
