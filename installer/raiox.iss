; Instalador do Raio-X (Inno Setup 6). Compilado pelo GitHub Actions.
; Instala só para o usuário atual: não pede senha de administrador.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6C1F3A52-8E1B-4C1E-9B2A-5A0D3F7E2B11}
AppName=Raio-X
AppVersion={#AppVersion}
AppVerName=Raio-X {#AppVersion}
AppPublisher=DKsix
AppPublisherURL=https://github.com/DKsix/raio-x-windows
DefaultDirName={localappdata}\Programs\Raio-X
DefaultGroupName=Raio-X
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=RaioX-Instalador-{#AppVersion}
SetupIconFile=..\assets\raiox.ico
UninstallDisplayIcon={app}\RaioX.exe
UninstallDisplayName=Raio-X
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\RaioX\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Raio-X"; Filename: "{app}\RaioX.exe"; Comment: "Ver o que ocupa o disco, sem mexer em nada"
Name: "{autodesktop}\Raio-X"; Filename: "{app}\RaioX.exe"; Tasks: atalho

[Run]
Filename: "{app}\RaioX.exe"; Description: "Abrir o Raio-X agora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Só a pasta de dados do próprio app (análises salvas e a janela). Nada dos seus arquivos.
Type: filesandordirs; Name: "{localappdata}\RaioX"
