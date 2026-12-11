# Usage: powershell -ExecutionPolicy Bypass -File scripts\run_bot.ps1 -Mode signals|paper|live
param([Parameter(Mandatory=$true)][ValidateSet("signals","paper","live","keepalive")][string]$Mode)
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force -Path logs | Out-Null
& "$root\.venv\Scripts\python.exe" -m donchian --mode $Mode *>> "logs\task.log"
