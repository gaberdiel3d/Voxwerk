; Voxwerk-Installer (Inno Setup 6). Gebaut von scripts/installer_bauen.ps1, nicht von Hand:
; Das Skript stellt die Quelle zusammen und uebergibt /DQuelle=..., /DAppVersion=... und
; /DAusgabe=... aus pyproject.toml.
;
; Der Installer ist klein und laedt nach: Er legt die Quelle ab und ruft danach
; installer\einrichten.ps1 auf, das Miniforge (falls noetig) und alle Pakete beim Nutzer
; herunterlaedt. Voxwerk selbst gibt dadurch keine Fremdbinaerdateien weiter
; (docs/stueckliste.md).
;
; Updates: Die AppId bleibt in jeder Fassung gleich. Eine neue Setup.exe installiert sich
; deshalb ueber die alte, ersetzt die Programmdateien und gleicht die Umgebung nur ab,
; wenn sich installer\umgebung.yml geaendert hat (tests/test_installer.py).

#ifndef Quelle
  #error "Quelle fehlt: scripts/installer_bauen.ps1 benutzen"
#endif
#ifndef AppVersion
  #error "AppVersion fehlt: scripts/installer_bauen.ps1 benutzen"
#endif
#ifndef Ausgabe
  #define Ausgabe "dist"
#endif

[Setup]
AppId={{5E8C7B0A-3F7D-4C55-9A61-2B8D4E1C9F07}
AppName=Voxwerk
AppVersion={#AppVersion}
AppVerName=Voxwerk {#AppVersion}
AppPublisher=Voxwerk
AppPublisherURL=https://github.com/gaberdiel3d/Voxwerk
AppSupportURL=https://discord.gg/9cjPA6vcUB
AppUpdatesURL=https://github.com/gaberdiel3d/Voxwerk/releases
DefaultDirName={localappdata}\Programs\Voxwerk
DefaultGroupName=Voxwerk
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile={#Quelle}\LICENSE
SetupIconFile={#Quelle}\src\voxwerk\ressourcen\voxwerk.ico
UninstallDisplayIcon={app}\quelle\src\voxwerk\ressourcen\voxwerk.ico
OutputDir={#Ausgabe}
OutputBaseFilename=Voxwerk-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
german.SacTitel=Hinweis zu Smart App Control
english.SacTitel=Note on Smart App Control
german.SacUntertitel=Eine Windows-Sicherheitsfunktion, die Programme ohne Signatur blockieren kann
english.SacUntertitel=A Windows security feature that can block unsigned programs
german.SacAn=Smart App Control ist auf diesem PC EINGESCHALTET.%n%nVoxwerk installiert die Pakete, die nachweislich unter Smart App Control laufen. Trotzdem kann Windows einzelne Dateien blockieren, weil Voxwerk (noch) nicht digital signiert ist.%n%nStartet Voxwerk danach nicht oder meldet Windows eine blockierte Datei, schau ins Protokoll (installation.log im Programmordner) und melde dich im Discord. Smart App Control lässt sich nur durch eine Neuinstallation von Windows wieder einschalten; schalte es nicht wegen Voxwerk ab.
english.SacAn=Smart App Control is turned ON on this PC.%n%nVoxwerk installs the packages that are known to run under Smart App Control. Windows may still block individual files because Voxwerk is not digitally signed (yet).%n%nIf Voxwerk does not start afterwards, or Windows reports a blocked file, check the log (installation.log in the program folder) and let us know on Discord. Smart App Control can only be turned back on by reinstalling Windows; do not turn it off just for Voxwerk.
german.SacTest=Smart App Control ist auf diesem PC im TESTMODUS.%n%nWindows beobachtet gerade, welche Programme du nutzt, und entscheidet danach, ob es die Funktion einschaltet. Ist sie später eingeschaltet, kann Windows einzelne Dateien von Voxwerk blockieren, weil Voxwerk (noch) nicht digital signiert ist.%n%nVoxwerk installiert die Pakete, die nachweislich unter Smart App Control laufen. Startet Voxwerk später nicht mehr, melde dich im Discord.
english.SacTest=Smart App Control is in EVALUATION mode on this PC.%n%nWindows is watching which programs you use and will then decide whether to turn the feature on. Once it is on, Windows may block individual Voxwerk files because Voxwerk is not digitally signed (yet).%n%nVoxwerk installs the packages that are known to run under Smart App Control. If Voxwerk stops starting later, let us know on Discord.
german.SacAus=Smart App Control ist auf diesem PC ausgeschaltet. Es ist nichts zu beachten.%n%nGut zu wissen: Voxwerk lädt während der Installation Python und die nötigen Pakete aus dem Internet (bis etwa 1 GB) und braucht rund 2,5 GB Speicherplatz. Beim ersten Mal dauert das 5 bis 15 Minuten; ein Fenster zeigt den Fortschritt.
english.SacAus=Smart App Control is turned off on this PC. Nothing to watch out for.%n%nGood to know: during installation Voxwerk downloads Python and the required packages from the internet (up to about 1 GB) and needs about 2.5 GB of disk space. The first time this takes 5 to 15 minutes; a window shows the progress.
german.Einrichten=Python-Umgebung wird eingerichtet (ein Fenster zeigt den Fortschritt) ...
english.Einrichten=Setting up the Python environment (a window shows the progress) ...
german.EinrichtenFehler=Die Einrichtung der Python-Umgebung ist fehlgeschlagen (Rückgabe %1).%n%nDas Protokoll liegt unter:%n%2%n%nPrüfe die Internetverbindung und starte die Installation erneut. Hilft das nicht, schick das Protokoll im Discord.
english.EinrichtenFehler=Setting up the Python environment failed (exit code %1).%n%nThe log is at:%n%2%n%nCheck your internet connection and run the setup again. If that does not help, send the log on Discord.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Ein Update ersetzt die Quelle vollstaendig, damit keine entfernten Module liegen bleiben.
Type: filesandordirs; Name: "{app}\quelle"

[Files]
Source: "{#Quelle}\*"; DestDir: "{app}\quelle"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Quelle}\installer\einrichten.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
Source: "{#Quelle}\installer\umgebung.yml"; DestDir: "{app}\installer"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Voxwerk"; Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; IconFilename: "{app}\quelle\src\voxwerk\ressourcen\voxwerk.ico"
Name: "{autodesktop}\Voxwerk"; Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; IconFilename: "{app}\quelle\src\voxwerk\ressourcen\voxwerk.ico"; Tasks: desktopicon

[Run]
; Ohne skipifsilent: Nach einem Update aus dem Programm (Setup mit /SILENT, voxwerk/aktualisierung.py)
; startet Voxwerk von selbst wieder.
Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; Description: "{cm:LaunchProgram,Voxwerk}"; Flags: nowait postinstall; Check: EinrichtungGelungen

[UninstallDelete]
; Was einrichten.ps1 angelegt hat. Ein schon vorher vorhandenes Miniforge des Nutzers
; liegt nicht im Programmordner und bleibt unberuehrt.
Type: filesandordirs; Name: "{app}\umgebung"
Type: filesandordirs; Name: "{app}\miniforge3"
Type: filesandordirs; Name: "{app}\quelle"
Type: files; Name: "{app}\installation.log"

[Code]
var
  Gelungen: Boolean;

function SacZustand(): Cardinal;
{ 0 aus, 1 an, 2 Testmodus; fehlt der Wert (aeltere Windows-Fassungen), gilt "aus". }
var
  Wert: Cardinal;
begin
  Result := 0;
  if RegQueryDWordValue(HKLM64, 'SYSTEM\CurrentControlSet\Control\CI\Policy',
    'VerifiedAndReputablePolicyState', Wert) then
    Result := Wert;
end;

procedure InitializeWizard();
var
  Seite: TOutputMsgWizardPage;
  Text: String;
begin
  case SacZustand() of
    1: Text := CustomMessage('SacAn');
    2: Text := CustomMessage('SacTest');
  else
    Text := CustomMessage('SacAus');
  end;
  Seite := CreateOutputMsgPage(wpLicense, CustomMessage('SacTitel'),
    CustomMessage('SacUntertitel'), Text);
end;

function EinrichtungGelungen(): Boolean;
begin
  Result := Gelungen;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Rueckgabe: Integer;
  Sprache, Parameter: String;
begin
  if CurStep <> ssPostInstall then
    Exit;
  if ActiveLanguage() = 'german' then
    Sprache := 'de'
  else
    Sprache := 'en';
  WizardForm.StatusLabel.Caption := CustomMessage('Einrichten');
  Parameter := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\einrichten.ps1')
    + '" -Ziel "' + ExpandConstant('{app}') + '" -Sprache ' + Sprache;
  if Exec('powershell.exe', Parameter, ExpandConstant('{app}'), SW_SHOW,
    ewWaitUntilTerminated, Rueckgabe) and (Rueckgabe = 0) then
    Gelungen := True
  else
  begin
    Gelungen := False;
    MsgBox(FmtMessage(CustomMessage('EinrichtenFehler'), [IntToStr(Rueckgabe),
      ExpandConstant('{app}\installation.log')]), mbError, MB_OK);
  end;
end;
