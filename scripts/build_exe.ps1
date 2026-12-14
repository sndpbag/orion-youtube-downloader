# Build standalone Windows executable for Orion YouTube Downloader (OYD)
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    $PyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"
    if (-not (Test-Path $PyInstaller)) {
        throw "PyInstaller not found in .venv. Run: pip install -e '.[dev,build]'"
    }

    Write-Host "Building orion-dl.exe with PyInstaller..." -ForegroundColor Cyan
    & $PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --name "orion-dl" `
        --paths "src" `
        --copy-metadata "yt-dlp" `
        --copy-metadata "orion-youtube-downloader" `
        --collect-submodules "yt_dlp" `
        --collect-data "yt_dlp" `
        --collect-submodules "orion_downloader" `
        "src\orion_downloader\cli.py"

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }

    $ExePath = Join-Path $ProjectRoot "dist\orion-dl.exe"
    Write-Host "Build complete: $ExePath" -ForegroundColor Green
    Get-FileHash $ExePath -Algorithm SHA256 | Format-List
}
finally {
    Pop-Location
}
