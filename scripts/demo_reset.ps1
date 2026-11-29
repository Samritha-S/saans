$ErrorActionPreference = "Stop"
$secret = if ($env:DEMO_RESET_SECRET) { $env:DEMO_RESET_SECRET } else { "dev-demo-reset" }
$res = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/demo/reset" -Headers @{ "X-Demo-Reset-Secret" = $secret }
Write-Output "Demo reset complete:"
$res | ConvertTo-Json
