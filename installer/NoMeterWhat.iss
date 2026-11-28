; NoMeterWhat installer (Inno Setup 6). Build: iscc /DAppVersion=1.0.0 installer\NoMeterWhat.iss
; Expects: dist\NMWMeter\ (PyInstaller output) and plugin_out\NMWSender.vst3\ (optional)
#ifndef AppVersion
  #define AppVersion "0.0.0-dev"
#endif

[Setup]
AppId={{7B1E2C54-3D6A-4F0B-9A71-5E0C4D8B2F13}
AppName=NoMeterWhat
AppVersion={#AppVersion}
AppPublisher=Prbl Studio
DefaultDirName={autopf}\NoMeterWhat
DefaultGroupName=NoMeterWhat
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\assets\nmw.ico
UninstallDisplayIcon={app}\NMWMeter.exe
OutputDir=..\installer_out
OutputBaseFilename=NoMeterWhat-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Components]
Name: "app"; Description: "NoMeterWhat"; Types: full compact custom; Flags: fixed
Name: "vst3"; Description: "NMW Sender VST3 plugin (for Ableton, Cubase, etc.)"; Types: full

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\NMWMeter\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; Components: app
Source: "..\docs\NMW_Manual_*.html"; DestDir: "{app}"; Flags: ignoreversion; Components: app
Source: "..\README.txt"; DestDir: "{app}"; Flags: ignoreversion; Components: app
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion; Components: app
Source: "..\plugin_out\NMWSender.vst3\*"; DestDir: "{commoncf64}\VST3\NMWSender.vst3"; Flags: recursesubdirs ignoreversion; Components: vst3

[Icons]
Name: "{group}\NoMeterWhat"; Filename: "{app}\NMWMeter.exe"
Name: "{group}\User Manual (Traditional Chinese)"; Filename: "{app}\NMW_Manual_zh.html"
Name: "{group}\User Manual (English)"; Filename: "{app}\NMW_Manual_en.html"
Name: "{group}\README"; Filename: "{app}\README.txt"
Name: "{group}\Uninstall NoMeterWhat"; Filename: "{uninstallexe}"
Name: "{autodesktop}\NoMeterWhat"; Filename: "{app}\NMWMeter.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\NMWMeter.exe"; Description: "Launch NoMeterWhat"; Flags: nowait postinstall skipifsilent
Filename: "{app}\README.txt"; Description: "Open README"; Flags: postinstall shellexec skipifsilent unchecked
