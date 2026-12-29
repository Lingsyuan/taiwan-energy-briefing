@echo off
setlocal

set "PROJECT_ROOT=%~dp0.."
set "PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Project interpreter not found at "%PYTHON%".
    echo Create the .venv first.
    exit /b 1
)

"%PYTHON%" -m energy_briefing.webhook
exit /b %errorlevel%
