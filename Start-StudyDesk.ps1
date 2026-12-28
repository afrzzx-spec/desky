[CmdletBinding()]
param([switch]$Setup, [switch]$Dev, [switch]$Build, [switch]$Check)
$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$api = $null
try {
    $python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    if (!(Test-Path -LiteralPath $python)) {
        if (!$Setup) { throw 'Python environment missing. Run .\Start-StudyDesk.ps1 -Setup' }
        py -3.12 -m venv .venv
        if ($LASTEXITCODE) { throw 'Install Python 3.12 and retry.' }
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE) { throw 'Could not install the Python dependencies.' }
    }
    if ($Setup) {
        & $python -m pip install -r backend/requirements.txt
        if ($LASTEXITCODE) { throw 'Backend setup failed. Check internet access to PyPI.' }
        npm.cmd --prefix frontend install --no-audit --no-fund
        if ($LASTEXITCODE) { throw 'Frontend setup failed. Check internet access to npm.' }
        npm.cmd --prefix frontend run typecheck
        if ($LASTEXITCODE) { throw 'TypeScript check failed.' }
    }
    if ($Setup -or $Build -or !(Test-Path -LiteralPath 'frontend\dist\index.html')) {
        npm.cmd --prefix frontend run build
        if ($LASTEXITCODE) { throw 'Frontend build failed. Run setup with internet access.' }
    }
    & $python -c "from backend.main import FastAPI; print('Backend:', 'FastAPI' if FastAPI else 'Starlette (offline mode)')"
    if ($LASTEXITCODE) { throw 'Backend imports failed. Run setup.' }
    if (!$Check -and !$Dev) {
        Write-Host 'desky.: open http://127.0.0.1:8000 in your browser. Use Ctrl+C to stop.'
        & $python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
        if ($LASTEXITCODE) { throw 'Server exited. Check the terminal output and port 8000.' }
    } else {
        $api = Start-Process -FilePath $python -ArgumentList '-m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1' -WindowStyle Hidden -PassThru
        $ready = $false
        for ($i=0; $i -lt 40; $i++) {
            Start-Sleep -Milliseconds 500
            if ($api.HasExited) { throw 'Backend startup failed. Check port 8000 or run without -Dev for logs.' }
            try {
                $result = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2
                if ($result.data.ready) { $ready = $true; break }
            } catch { continue }
        }
        if (!$ready) { throw 'desky. did not start in time.' }
        if ($Check) {
            $page = Invoke-WebRequest -Uri 'http://127.0.0.1:8000' -UseBasicParsing
            if ($page.Content -notmatch 'id="root"') { throw 'Built React entry missing.' }
            Write-Host 'Local API and React entry are available.'
        } else {
            Write-Host 'desky.: open http://localhost:5173 in your browser.'
            npm.cmd --prefix frontend run dev
            if ($LASTEXITCODE) { throw 'Vite failed to start.' }
        }
    }
} finally {
    if ($null -ne $api -and !$api.HasExited) { Stop-Process -InputObject $api }
    Pop-Location
}
