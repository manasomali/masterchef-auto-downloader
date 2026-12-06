; Instalador do MasterChef Auto Downloader (Inno Setup 6).
; Gerado por instalador\build.ps1, que passa AppVersion, SourceDir, OutputDir e IconFile.
; Instala só para o usuário atual (sem pedir permissão de administrador), em
; %LOCALAPPDATA%\Programs. As configurações ficam em %LOCALAPPDATA%\MasterChef Auto Downloader
; e são mantidas ao atualizar ou desinstalar.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\MasterChef"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist"
#endif
#ifndef IconFile
  #define IconFile "..\build\icone.ico"
#endif
#define AppName "MasterChef Auto Downloader"
#define AppExe "MasterChef.exe"
#define AppUrl "https://github.com/manasomali/masterchef-auto-downloader"

[Setup]
AppId={{8C3B5A52-6E1F-4C1D-9E0A-5D2F6B7A9C41}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=manasomali
AppPublisherURL={#AppUrl}
AppSupportURL={#AppUrl}/issues
AppUpdatesURL={#AppUrl}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; o programa cria este mutex; o instalador pede para fechá-lo antes de atualizar
AppMutex=MasterChefAutoDownloader
CloseApplications=yes
OutputDir={#OutputDir}
OutputBaseFilename=MasterChef-Auto-Downloader-{#AppVersion}-instalador
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; remove as bibliotecas da versão anterior antes de copiar as novas
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; "Iniciar com o Windows" é ligado pelo programa; ao desinstalar, a entrada é removida
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "MasterChefAutoDownloader"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
