param([ValidateRange(1,65535)][int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Push-Location (Join-Path $PSScriptRoot '..')
try {
    $python = Join-Path (Get-Location) '.venv/Scripts/python.exe'
    if (!(Test-Path -LiteralPath $python)) {
        throw 'Create .venv and install requirements.txt before starting MyFlow.'
    }
    & $python -m uvicorn myflow.app:app --host 127.0.0.1 --port $Port --no-proxy-headers
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
