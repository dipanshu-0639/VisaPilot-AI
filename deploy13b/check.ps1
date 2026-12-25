$ErrorActionPreference = "Stop"
foreach ($port in 8000,5173) {
    $url = "http://127.0.0.1:$port/api/v1/database/health"
    $r = Invoke-RestMethod -Uri $url -TimeoutSec 15
    if ($r.status -ne 'ok' -or $r.database -ne 'connected') { throw "Check failed on port $port" }
    Write-Host "Port $port - database connected"
}
$r = Invoke-RestMethod -Uri "http://127.0.0.1:5173/api/v1/passport/status" -TimeoutSec 10
if (!$r.configured) {throw "Check OCR worker files and interpreter"}
Write-Host "OCR files detected. Test recognition separately with a fictional sample."
