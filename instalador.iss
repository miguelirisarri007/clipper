; Instalador do Clipado (Inno Setup 6)
#define AppVer "3.0"

[Setup]
AppId={{72E02C11-1A2D-4C1F-8B3A-C11FAD00A0B1}
AppName=Clipado
AppVersion={#AppVer}
AppPublisher=Clipado
DefaultDirName={localappdata}\Programs\Clipado
DefaultGroupName=Clipado
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=instalador
OutputBaseFilename=Clipado_Instalador
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\Clipado.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "dist\Clipado\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Clipado"; Filename: "{app}\Clipado.exe"
Name: "{autodesktop}\Clipado"; Filename: "{app}\Clipado.exe"; Tasks: desktopicon

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Run]
Filename: "{app}\Clipado.exe"; Description: "Abrir o Clipado agora"; Flags: nowait postinstall skipifsilent
