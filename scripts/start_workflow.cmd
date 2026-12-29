@echo off
setlocal

call "%~dp0start_ollama.cmd" --no-pause
if errorlevel 1 goto failed

schtasks /Query /TN "Taiwan Energy Briefing Prepare" >nul 2>&1
if errorlevel 1 (
    echo Preparation task "Taiwan Energy Briefing Prepare" was not found.
    echo Register it first using the documented setup instructions.
    goto failed
)

schtasks /Query /TN "Taiwan Energy Briefing" >nul 2>&1
if errorlevel 1 (
    echo Delivery task "Taiwan Energy Briefing" was not found.
    echo Register it first using the documented setup instructions.
    goto failed
)

schtasks /Change /TN "Taiwan Energy Briefing Prepare" /ENABLE >nul
if errorlevel 1 (
    echo Could not enable the preparation task.
    goto failed
)

schtasks /Change /TN "Taiwan Energy Briefing" /ENABLE >nul
if errorlevel 1 (
    echo Could not enable the delivery task.
    goto failed
)

schtasks /Query /TN "Taiwan Energy Briefing Webhook" >nul 2>&1
if not errorlevel 1 (
    schtasks /Change /TN "Taiwan Energy Briefing Webhook" /ENABLE >nul
    if errorlevel 1 (
        echo Could not enable the LINE webhook task.
        goto failed
    )
    schtasks /Run /TN "Taiwan Energy Briefing Webhook" >nul
    if errorlevel 1 (
        echo Could not start the LINE webhook task.
        goto failed
    )
) else (
    echo LINE follow webhook is not registered; daily reports remain enabled.
)

echo.
echo Ollama is ready and the daily Taiwan Energy Briefing workflow is enabled.
powershell.exe -NoProfile -Command "$prepare = Get-ScheduledTaskInfo -TaskName 'Taiwan Energy Briefing Prepare'; $send = Get-ScheduledTaskInfo -TaskName 'Taiwan Energy Briefing'; Write-Output ('Next preparation: ' + $prepare.NextRunTime); Write-Output ('Next LINE delivery: ' + $send.NextRunTime)"
echo This only enables the scheduled workflow; it does not send a report now.
pause
exit /b 0

:failed
echo Workflow startup was not completed.
pause
exit /b 1
