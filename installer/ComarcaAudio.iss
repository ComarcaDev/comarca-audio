; Instalador de Comarca Audio (Inno Setup 6). Lo compila scripts\build.ps1:
;   ISCC.exe /DAppVersion=1.0.0 installer\ComarcaAudio.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Comarca Audio"
#define AppExe "Comarca Audio.exe"

[Setup]
AppId={{6F4C2B8A-3E1D-4C7B-9A52-C0A7A0D10C01}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=La Comarca Digital
AppPublisherURL=https://github.com/ComarcaDev/comarca-audio
AppSupportURL=https://github.com/ComarcaDev/comarca-audio/issues
AppUpdatesURL=https://github.com/ComarcaDev/comarca-audio/releases
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\release
OutputBaseFilename=ComarcaAudio-{#AppVersion}-Setup
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
LicenseFile=..\LICENSE
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
VersionInfoVersion={#AppVersion}
VersionInfoDescription={#AppName} - Video a MP3 y transcripcion

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\Comarca Audio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\{#AppName}');
    if DirExists(DataDir) and (not UninstallSilent) then
      if MsgBox('¿Borrar también el modelo de transcripción y las librerías de la GPU descargadas (unos 3 GB)?' + #13#10 +
                'Si vas a reinstalar Comarca Audio, elige No para no descargarlos de nuevo.',
                mbConfirmation, MB_YESNO) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
