# IoTGuard demo launcher (wrapper around: python -m iotguard.testbed.launcher).
#
#   .\scripts\demo.ps1 start              # simulated devices: broker (if needed) + monitor + simulator service
#                                         #   + software alarm display + dashboard, all bound to 127.0.0.1
#   .\scripts\demo.ps1 start -Mode hw     # physical ESP32 nodes (needs configs\mosquitto\mosquitto.testbed.conf,
#                                         #   models\testbed\hw\detectors.joblib and $env:IOTGUARD_MQTT_PASSWORD)
#   .\scripts\demo.ps1 start -Mode hw -AlarmPort COM6   # + Arduino Uno alarm panel on COM6 (single-ESP32 setup)
#   .\scripts\demo.ps1 status
#   .\scripts\demo.ps1 stop               # clean shutdown via stop files (monitor publishes "offline (shutdown)")
#   .\scripts\demo.ps1 open               # open the dashboard in the default browser
#
# Refuses to start a second demo or to run next to another IoTGuard monitor/recorder/simulator
# (no duplicate recordings). Logs: data\run\logs\<session>\.
param(
    [Parameter(Position = 0)][ValidateSet("start", "stop", "status", "open")][string]$Action = "status",
    [ValidateSet("sim", "hw")][string]$Mode = "sim",
    [string]$Session = "",
    [switch]$NoDashboard,
    [switch]$NoDisplay,
    [switch]$NoRetainFlag,
    [switch]$NoBrowser,
    [string]$AlarmPort = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "virtual environment missing: $py (see README, setup)" }

Push-Location $root
try {
    switch ($Action) {
        "start" {
            $argv = @("-m", "iotguard.testbed.launcher", "start", "--mode", $Mode)
            if ($Session) { $argv += @("--session", $Session) }
            if ($NoDashboard) { $argv += "--no-dashboard" }
            if ($NoDisplay) { $argv += "--no-display" }
            if ($NoRetainFlag) { $argv += "--no-retain-flag" }
            if ($AlarmPort) { $argv += @("--alarm-port", $AlarmPort) }
            & $py @argv
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            if (-not $NoDashboard -and -not $NoBrowser) { Start-Process "http://127.0.0.1:8501" }
        }
        "open" { Start-Process "http://127.0.0.1:8501" }
        default {
            & $py -m iotguard.testbed.launcher $Action
            exit $LASTEXITCODE
        }
    }
}
finally { Pop-Location }
