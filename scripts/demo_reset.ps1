$ErrorActionPreference = "Stop"
$res = Invoke-RestMethod -Method Post -Uri "http://localhost:8000/v1/demo/reset"
Write-Output "Demo reset complete:"
$res | ConvertTo-Json
