@echo off
setlocal

set "NO_PAUSE="
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

set "OLLAMA_DIR=%LOCALAPPDATA%\Programs\Ollama"
set "OLLAMA_APP=%OLLAMA_DIR%\ollama app.exe"
set "OLLAMA_CLI=%OLLAMA_DIR%\ollama.exe"

if not exist "%OLLAMA_APP%" (
    echo Ollama app not found: "%OLLAMA_APP%"
    if not defined NO_PAUSE pause
    exit /b 1
)

if not exist "%OLLAMA_CLI%" (
    echo Ollama CLI not found: "%OLLAMA_CLI%"
    if not defined NO_PAUSE pause
    exit /b 1
)

call :check_api
if not errorlevel 1 goto ready

echo Starting Ollama...
start "" "%OLLAMA_APP%"
set /a attempts=0 >nul

:wait_for_api
set /a attempts+=1 >nul
timeout /t 2 /nobreak >nul
call :check_api
if not errorlevel 1 goto ready
if %attempts% lss 30 goto wait_for_api

echo Ollama did not become ready within 60 seconds.
if not defined NO_PAUSE pause
exit /b 1

:ready
echo Ollama API is ready at http://127.0.0.1:11434
"%OLLAMA_CLI%" list | findstr /I /C:"qwen2.5:7b" >nul
if errorlevel 1 (
    echo Model qwen2.5:7b is not installed. Run: ollama pull qwen2.5:7b
) else (
    echo Model qwen2.5:7b is installed.
)
if not defined NO_PAUSE pause
exit /b 0

:check_api
powershell.exe -NoProfile -Command "try { Invoke-RestMethod -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }" >nul 2>&1
exit /b %errorlevel%
