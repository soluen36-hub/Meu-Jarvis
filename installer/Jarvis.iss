; ==========================================================
;  J.A.R.V.I.S. 5.0 - script do Inno Setup (https://jrsoftware.org/isinfo.php)
;  1) rode build_exe.bat (gera dist\Jarvis)   2) abra este arquivo no Inno Setup e clique em Compilar
;  Resultado: installer\Output\Jarvis-5.0-Setup.exe
; ==========================================================
#define AppNome "Jarvis"
#define AppVersao "5.0"
#define AppDono "soluen36-hub"

; Barreira: so compila se o build_exe.bat validou o motor local (cria dist\Jarvis\BUILD_LLAMA_OK.txt).
#if !FileExists(SourcePath + "..\dist\Jarvis\BUILD_LLAMA_OK.txt")
  #error "dist\Jarvis nao tem o motor local validado. Rode build_exe.bat de novo (ele precisa terminar sem erros) antes de compilar o Setup."
#endif

[Setup]
AppId={{6F1B7B52-6A0E-4C5B-9C61-5A4D0C9A1A50}
AppName={#AppNome}
AppVersion={#AppVersao}
AppPublisher={#AppDono}
DefaultDirName={autopf}\{#AppNome}
DefaultGroupName={#AppNome}
DisableProgramGroupPage=yes
; instala so para o usuario atual (sem pedir administrador); os dados ficam em %LOCALAPPDATA%\Jarvis
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=Output
OutputBaseFilename=Jarvis-{#AppVersao}-Setup
SetupIconFile=..\logo.ico
UninstallDisplayIcon={app}\Jarvis.exe
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Area de Trabalho"; GroupDescription: "Atalhos:"
Name: "autostart"; Description: "Iniciar o Jarvis em segundo plano com o Windows (bandeja do relogio)"; GroupDescription: "Opcoes:"; Flags: unchecked

[Files]
Source: "..\dist\Jarvis\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Jarvis"; Filename: "{app}\Jarvis.exe"
Name: "{autodesktop}\Jarvis"; Filename: "{app}\Jarvis.exe"; Tasks: desktopicon

[Registry]
; mesma chave que a Central Stark usa em "Iniciar em segundo plano com o Sistema"
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Jarvis"; ValueData: """{app}\Jarvis.exe"" --oculto"; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Jarvis.exe"; Description: "Abrir o Jarvis agora"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; config.json, comandos.json e a pasta models\ (modelos de IA, varios GB) ficam em %LOCALAPPDATA%\Jarvis e NAO sao apagados.
Type: filesandordirs; Name: "{app}"
