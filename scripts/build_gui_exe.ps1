# Build standalone Windows Desktop GUI executable (Orion-UI.exe) with PyInstaller
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $ProjectRoot

try {
    $PyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"
    if (-not (Test-Path $PyInstaller)) {
        throw "PyInstaller not found in .venv. Run: pip install -e '.[dev,build]'"
    }

    Write-Host "Building Orion-UI.exe (CustomTkinter GUI) with PyInstaller..." -ForegroundColor Cyan
    & $PyInstaller `
        --noconfirm `
        --clean `
        --onefile `
        --noconsole `
        --name "Orion-UI" `
        --paths "src" `
        --copy-metadata "yt-dlp" `
        --copy-metadata "orion-youtube-downloader" `
        --collect-all "customtkinter" `
        --collect-submodules "yt_dlp" `
        --collect-data "yt_dlp" `
        --collect-submodules "orion_downloader" `
        "src\orion_downloader\gui\app.py"

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller GUI build failed with exit code $LASTEXITCODE"
    }

    $ExePath = Join-Path $ProjectRoot "dist\Orion-UI.exe"
    Write-Host "GUI Build complete: $ExePath" -ForegroundColor Green
    Get-FileHash $ExePath -Algorithm SHA256 | Format-List
}
finally {
    Pop-Location
}
