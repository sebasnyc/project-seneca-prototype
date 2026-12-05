#ifndef AppVersion
  #define AppVersion "0.16.7-beta.1"
#endif

[Setup]
AppId={{89A3D183-F635-46AE-9B56-7C997DC53CB0}
AppName=Seneca
AppVersion={#AppVersion}
AppPublisher=Sebastian Canales
AppPublisherURL=https://github.com/sebasnyc/project-seneca-prototype
DefaultDirName={localappdata}\Programs\Seneca
DefaultGroupName=Seneca
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=output
OutputBaseFilename=Seneca-{#AppVersion}-Windows-x64-Setup
SetupIconFile=..\seneca_desktop\assets\seneca.ico
UninstallDisplayIcon={app}\Seneca.exe
LicenseFile=..\LICENSE.md
InfoBeforeFile=INSTALLER_NOTICE.txt
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\Seneca\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Seneca\Seneca"; Filename: "{app}\Seneca.exe"; AppUserModelID: "SebastianCanales.Seneca.Desktop"
Name: "{autoprograms}\Seneca\Seneca - Safe mode"; Filename: "{app}\Seneca.exe"; Parameters: "--safe-mode"
Name: "{autodesktop}\Seneca"; Filename: "{app}\Seneca.exe"; Tasks: desktopicon; AppUserModelID: "SebastianCanales.Seneca.Desktop"

[Run]
Filename: "{app}\Seneca.exe"; Description: "Launch Seneca"; Flags: nowait postinstall skipifsilent unchecked

Filename: "{app}\Seneca.exe"; Flags: nowait; Check: IsSenecaUpdate

; Inno's normal uninstall removes installed files only. No wildcard deletion:
; user-created notes placed in the app directory must be left alone.

[Code]
function IsSenecaUpdate(): Boolean;
begin
  Result := ExpandConstant('{param:SENECAUPDATE|0}') = '1';
end;

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Seneca"; ValueType: none; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\seneca-study"; ValueType: string; ValueData: "URL:Seneca sign-in"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\seneca-study"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\seneca-study\shell\open\command"; ValueType: string; ValueData: """{app}\Seneca.exe"" ""%1"""
