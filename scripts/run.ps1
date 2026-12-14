$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root

if (-not (Get-Command 'python' -ErrorAction SilentlyContinue)) {
    throw 'Python 3 is required.'
}
if (-not (Get-Command 'npm' -ErrorAction SilentlyContinue)) {
    throw 'Node.js and npm are required.'
}
if (-not (Test-Path (Join-Path $Root 'frontend/node_modules'))) {
    Push-Location (Join-Path $Root 'frontend')
    try { npm install } finally { Pop-Location }
}

$Api = Start-Process -FilePath 'python' -ArgumentList @('-m', 'backend.app', '--host', '127.0.0.1', '--port', '8765') -WorkingDirectory $Root -PassThru -NoNewWindow
try {
    Start-Sleep -Seconds 1
    Push-Location (Join-Path $Root 'frontend')
    npm run dev -- --host 127.0.0.1
} finally {
    Pop-Location
    if ($Api -and -not $Api.HasExited) {
        Stop-Process -Id $Api.Id -Force
    }
}
