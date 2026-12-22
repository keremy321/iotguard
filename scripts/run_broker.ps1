# Start the local development Mosquitto broker in the foreground (loopback only, port 1883).
# Usage:  .\scripts\run_broker.ps1            (Ctrl+C to stop)
#         .\scripts\run_broker.ps1 -Testbed   (uses configs\mosquitto\mosquitto.testbed.conf, see the .example)
param([switch]$Testbed)

$root = Split-Path -Parent $PSScriptRoot
$exe = "C:\Program Files\mosquitto\mosquitto.exe"
if (-not (Test-Path $exe)) { $exe = (Get-Command mosquitto -ErrorAction Stop).Source }
$conf = if ($Testbed) { Join-Path $root "configs\mosquitto\mosquitto.testbed.conf" } else { Join-Path $root "configs\mosquitto\mosquitto.local.conf" }
if (-not (Test-Path $conf)) { throw "config not found: $conf" }
Push-Location $root
try { & $exe -c $conf -v } finally { Pop-Location }
