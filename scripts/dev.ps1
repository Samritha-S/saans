$apiJob = Start-Job -ScriptBlock {
    Set-Location "$using:PWD\apps\api"
    .\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
}
try {
    Set-Location "$PWD\apps\web"
    npm run dev
} finally {
    Stop-Job $apiJob -ErrorAction SilentlyContinue
    Remove-Job $apiJob -ErrorAction SilentlyContinue
}
