# Installation Guide

## 1. End Users on Windows (No Python Required)

### Standalone Executable (`orion-dl.exe`)
1. Download `orion-dl.exe` from the project's GitHub Releases page.
2. Place it in a folder such as `C:\Tools\Orion\` and add that folder to your Windows `PATH` (or use `Orion-Setup.exe` if provided, which updates `PATH` automatically).
3. Install FFmpeg if you need HD video merging or MP3/M4A/WAV audio conversion:
   ```powershell
   winget install Gyan.FFmpeg
   ```
4. Verify your installation:
   ```powershell
   orion-dl doctor
   ```

### Windows Package Manager (`winget`)
Once the manifest in `scripts/winget/` is published to `winget-pkgs`:
```powershell
winget install Orion.YouTubeDownloader
```

---

## 2. Python Users (`pip` / `pipx`)

Requires **Python 3.12+** and **FFmpeg** on `PATH`.

```powershell
pip install orion-youtube-downloader
```

Or install in an isolated environment using `pipx`:
```powershell
pipx install orion-youtube-downloader
```

Verify:
```powershell
orion-dl --version
orion-dl doctor
```

---

## 3. Source / Developer Installation

```powershell
git clone https://github.com/orion-project/orion-youtube-downloader.git
cd orion-youtube-downloader
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev,build]"
pytest -v
```
