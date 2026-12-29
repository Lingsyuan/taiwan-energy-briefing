$ErrorActionPreference = "Stop"

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Project interpreter not found at $python. Create the .venv first."
}

$prepareAction = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "-m energy_briefing --prepare" `
    -WorkingDirectory $projectRoot
$sendAction = New-ScheduledTaskAction `
    -Execute $python `
    -Argument "-m energy_briefing --send-prepared" `
    -WorkingDirectory $projectRoot
$prepareTrigger = New-ScheduledTaskTrigger -Daily -At "7:00AM"
$sendTrigger = New-ScheduledTaskTrigger -Daily -At "8:00AM"
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName "Taiwan Energy Briefing Prepare" `
    -Action $prepareAction `
    -Trigger $prepareTrigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Collect and analyze Taiwan energy updates, then prepare the daily PDF locally." `
    -Force | Out-Null

Register-ScheduledTask `
    -TaskName "Taiwan Energy Briefing" `
    -Action $sendAction `
    -Trigger $sendTrigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Upload the prepared Taiwan energy PDF and send the full briefing to LINE." `
    -Force | Out-Null

Write-Output "Registered daily preparation at 7:00 AM and LINE delivery at 8:00 AM local time."