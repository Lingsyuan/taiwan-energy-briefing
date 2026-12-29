$ErrorActionPreference = "Stop"

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Project interpreter not found at $python. Create the .venv first."
}

$action = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "-m energy_briefing" `
    -WorkingDirectory $projectRoot
$trigger = New-ScheduledTaskTrigger -Daily -At "8:00AM"
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName "Taiwan Energy Briefing" `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Description "Collect Taiwan energy legal updates and news, build a PDF, and send it to LINE." `
    -Force | Out-Null

Write-Output "Registered daily run at 7:30 AM local time. Edit the task trigger to change the schedule."