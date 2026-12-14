# Windows Setup & Build Guide

## Running from CMD and PowerShell

After installing `orion-dl` (via `Orion-Setup.exe`, `winget`, or `pip`):

1. Open **Command Prompt (`cmd.exe`)** or **PowerShell**.
2. Run:
   ```powershell
   orion-dl --version
   orion-dl doctor
   ```
3. To start the guided beginner menu, simply type:
   ```powershell
   orion-dl
   ```

## Installing FFmpeg on Windows

```powershell
winget install Gyan.FFmpeg
```
Close and reopen CMD/PowerShell so the updated `PATH` takes effect, then run `orion-dl doctor`.

## Building the Standalone Windows `.exe` Locally

From the project root (`orion-youtube-downloader`):

```powershell
.\scripts\build_exe.ps1
```

The standalone executable will be created at:
`dist\orion-dl.exe`

Test it directly without activating `.venv`:
```powershell
.\dist\orion-dl.exe --version
.\dist\orion-dl.exe doctor
```

## Creating an All-in-One Installer (`Orion-Setup-1.0.1.exe`)

The Inno Setup script (`scripts\orion.iss`) builds an All-in-One Windows installer bundling `orion-dl.exe`, `ffmpeg.exe`, and `ffprobe.exe` (so end users do not need Python or FFmpeg installed separately).

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run `.\scripts\build_exe.ps1` first so `dist\orion-dl.exe` exists.
3. Ensure FFmpeg binaries exist in `C:\ffmpeg\bin` (or override with `/DFFmpegDir="C:\path\to\ffmpeg\bin"`):
   ```powershell
   & "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe" scripts\orion.iss
   ```
4. The resulting installer (`dist\Orion-Setup-1.0.1.exe`) installs `orion-dl.exe`, `ffmpeg.exe`, and `ffprobe.exe` and adds the install folder to the user's `PATH`.
