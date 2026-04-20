@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PS1=%SCRIPT_DIR%bring-back.ps1"

if not exist "%PS1%" (
  echo Script not found: "%PS1%"
  exit /b 1
)

if "%~1"=="" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -Maximize
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%PS1%" -ProcessName "%~1" -Maximize
)

endlocal
