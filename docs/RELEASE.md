# Release & Publication Checklist

Follow these steps to publish a new version of **Orion YouTube Downloader (OYD)**.

## 1. Pre-Release Verification

```powershell
.\.venv\Scripts\pytest -v
.\.venv\Scripts\ruff check src tests
.\.venv\Scripts\mypy src
```

Update version numbers in:
- `pyproject.toml`
- `src/orion_downloader/__init__.py`
- `CHANGELOG.md`
- `scripts/orion.iss`
- `scripts/winget/*.yaml`

## 2. Build Python Distribution (sdist + wheel)

```powershell
.\.venv\Scripts\python -m build
```

Upload to PyPI (requires your PyPI account / API token):
```powershell
.\.venv\Scripts\python -m twine upload dist\orion_youtube_downloader-*.whl dist\orion_youtube_downloader-*.tar.gz
```

## 3. Build Windows Executable & Installer

```powershell
.\scripts\build_exe.ps1
```

Optionally compile `scripts\orion.iss` with Inno Setup to produce `Orion-Setup.exe`.
Compute the SHA-256 checksum for GitHub Releases and winget:
```powershell
Get-FileHash .\dist\orion-dl.exe -Algorithm SHA256
```

## 4. GitHub Release & Winget Submission

1. Tag the commit (`git tag v1.0.0 && git push origin v1.0.0`) and create a GitHub Release attaching `orion-dl.exe` (and `Orion-Setup.exe` if built).
2. Update `InstallerUrl` and `InstallerSha256` in `scripts/winget/Orion.YouTubeDownloader.installer.yaml`.
3. Submit a PR to `microsoft/winget-pkgs` with the three YAML files from `scripts/winget/`.
