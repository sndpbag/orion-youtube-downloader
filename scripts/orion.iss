; Inno Setup Script Template for Orion YouTube Downloader (OYD)
; Requires Inno Setup 6+ and dist\orion-dl.exe built via scripts\build_exe.ps1

#define MyAppName "Orion YouTube Downloader"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Orion Contributors"
#define MyAppExeName "orion-dl.exe"

[Setup]
AppId={{8D6B4F9E-4C12-4F4B-9C4D-7F12E9B8C011}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\OrionDownloader
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
ChangesEnvironment=yes
OutputDir=..\dist
OutputBaseFilename=Orion-Setup-{#MyAppVersion}
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\dist\orion-dl.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Orion YouTube Downloader"; Filename: "{app}\{#MyAppExeName}"

[Registry]
; Add {app} to current user PATH safely
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: NeedsAddPath(ExpandConstant('{app}'))

[Code]
function NeedsAddPath(Param: string): boolean;
var
  OrigPath: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, 'Environment', 'Path', OrigPath) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Param + ';', ';' + OrigPath + ';') = 0;
end;
