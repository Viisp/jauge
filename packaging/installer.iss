; Inno Setup : assistant d'installation de Jauge.
; Compiler :  ISCC.exe packaging\installer.iss   (après PyInstaller)

#define AppName "Jauge"
#define AppVersion "1.1.0"
#define AppExe "Jauge.exe"
#define AppId "Viisp.Jauge"

[Setup]
AppId={{7B4A6660-B3DB-4F44-A31B-78EBCAE1BF4F}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Viisp
DefaultDirName={code:DefaultDir}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\installer
OutputBaseFilename=Jauge-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "Créer un raccourci sur le bureau"; GroupDescription: "Raccourcis :"

[Files]
Source: "..\dist\Jauge\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppId}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "{#AppId}"

[Run]
; shellexec : Jauge demande les droits administrateur, il doit être lancé comme un double-clic
Filename: "{app}\{#AppExe}"; Description: "Lancer Jauge maintenant"; Flags: nowait postinstall skipifsilent shellexec
; mise à jour automatique (autoupdate.py) : l'installeur discret rouvre l'app une fois fini
Filename: "{app}\{#AppExe}"; Parameters: "{param:relaunch|}"; Flags: nowait shellexec; Check: IsUpdate

[Code]
// installer sur D (D:\Apps\<app>) quand ce disque existe, pour ne pas remplir C
function DefaultDir(Param: String): String;
begin
  if DirExists('D:\') then
    Result := 'D:\Apps\{#AppName}'
  else
    Result := ExpandConstant('{autopf}\{#AppName}');
end;

// /update=1 : installation lancée par l'app elle-même (mise à jour automatique)
function IsUpdate: Boolean;
begin
  Result := ExpandConstant('{param:update|0}') = '1';
end;
