; Instalador do CortesVirais (Inno Setup 6)
#define AppVer "2.0"

[Setup]
AppId={{6F4A2E10-C0DE-4C0F-9A11-C0A7E5F1A2B3}
AppName=CortesVirais
AppVersion={#AppVer}
AppPublisher=CortesVirais
DefaultDirName={localappdata}\Programs\CortesVirais
DefaultGroupName=CortesVirais
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=instalador
OutputBaseFilename=CortesVirais_Instalador
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\CortesVirais.exe
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "dist\CortesVirais\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\CortesVirais"; Filename: "{app}\CortesVirais.exe"
Name: "{autodesktop}\CortesVirais"; Filename: "{app}\CortesVirais.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CortesVirais.exe"; Description: "Abrir o CortesVirais agora"; Flags: nowait postinstall skipifsilent
