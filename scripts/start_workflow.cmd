@echo off
setlocal

call "%~dp0start_ollama.cmd" --no-pause
if errorlevel 1 goto failed

schtasks /Query /TN "Taiwan Energy Briefing" >nul 2>&1
if errorlevel 1 (
    echo Daily task "Taiwan Energy Briefing" was not found.
    echo Register it first using the documented setup instructions.
    goto failed
)

schtasks /Change /TN "Taiwan Energy Briefing" /ENABLE >nul
if errorlevel 1 (
    echo Could not enable the daily task.
    goto failed
)

echo.
echo Ollama is ready and the daily Taiwan Energy Briefing workflow is enabled.
powershell.exe -NoProfile -Command "$info = Get-ScheduledTaskInfo -TaskName 'Taiwan Energy Briefing'; Write-Output ('Next run: ' + $info.NextRunTime)"
echo This only enables the scheduled workflow; it does not send a report now.
pause
exit /b 0

:failed
echo Workflow startup was not completed.
pause
exit /b 1
