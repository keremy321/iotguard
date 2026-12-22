# Superseded by scripts\demo.ps1 (single launcher with start / status / stop, duplicate protection,
# simulator service and dashboard). Kept as a thin alias so older notes still work.
param([string]$Session = "")
& (Join-Path $PSScriptRoot "demo.ps1") start -Mode sim -Session $Session
