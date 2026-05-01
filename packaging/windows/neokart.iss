#define MyAppName "Neokart POS"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "Neokart"
#define MyAppExeName "NeokartPOS.exe"

[Setup]
AppId={{B67569A2-60F9-4A5B-BACA-8359EF2FD4BC}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Neokart POS
DefaultGroupName=Neokart POS
DisableProgramGroupPage=yes
OutputDir=dist\installer
OutputBaseFilename=NeokartPOS-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "dist\NeokartPOS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Neokart POS"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\Neokart POS"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch Neokart POS"; Flags: nowait postinstall skipifsilent
