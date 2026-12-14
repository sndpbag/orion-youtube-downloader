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

## Creating a One-Click Installer (`Orion-Setup.exe`)

1. Install [Inno Setup 6](https://jrsoftware.org/isinfo.php).
2. Run `.\scripts\build_exe.ps1` first so `dist\orion-dl.exe` exists.
3. Compile `scripts\orion.iss` using Inno Setup Compiler (`ISCC.exe scripts\orion.iss`).
4. The resulting installer (`dist\Orion-Setup.exe`) installs `orion-dl.exe` and adds it to the user's `PATH`.
