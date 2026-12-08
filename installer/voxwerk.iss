; Voxwerk-Installer (Inno Setup 6). Gebaut von scripts/installer_bauen.ps1, nicht von Hand:
; Das Skript stellt die Quelle zusammen und uebergibt /DQuelle=..., /DAppVersion=... und
; /DAusgabe=... aus pyproject.toml.
;
; Der Installer ist klein und laedt nach: Er legt die Quelle ab, laedt Miniforge (nur wenn
; keins da ist) und richtet die Umgebung aus installer\umgebung.yml ein. Voxwerk selbst gibt
; dadurch keine Fremdbinaerdateien weiter (docs/stueckliste.md).
;
; **Ohne PowerShell und ohne sichtbares Konsolenfenster** (Nutzer, 08.12.2026: ein schwarzes
; Fenster wirkt wie ein Virus). conda und pip laufen unsichtbar; ihr Fortschritt erscheint im
; Installerfenster (Schritt oben, letzte Ausgabezeile darunter) und in installation.log.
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
SetupLogging=yes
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
german.SacAus=Smart App Control ist auf diesem PC ausgeschaltet. Es ist nichts zu beachten.%n%nGut zu wissen: Voxwerk lädt während der Installation Python und die nötigen Pakete aus dem Internet (bis etwa 1 GB) und braucht rund 2,5 GB Speicherplatz. Beim ersten Mal dauert das 5 bis 15 Minuten; der Installer zeigt den Fortschritt.
english.SacAus=Smart App Control is turned off on this PC. Nothing to watch out for.%n%nGood to know: during installation Voxwerk downloads Python and the required packages from the internet (up to about 1 GB) and needs about 2.5 GB of disk space. The first time this takes 5 to 15 minutes; the setup shows the progress.
german.SpracheTitel=Sprache des Programms
english.SpracheTitel=Program language
german.SpracheUntertitel=In welcher Sprache soll Voxwerk starten?
english.SpracheUntertitel=Which language should Voxwerk start in?
german.SpracheText=Du kannst die Sprache später jederzeit unter Einstellungen ändern.
english.SpracheText=You can change the language at any time later under Settings.
german.SchrittLaden=Lade Miniforge herunter (%1 von %2 MB) ...
english.SchrittLaden=Downloading Miniforge (%1 of %2 MB) ...
german.SchrittMiniforge=Installiere Miniforge ...
english.SchrittMiniforge=Installing Miniforge ...
german.SchrittAnlegen=Lege die Python-Umgebung an. Beim ersten Mal dauert das 5 bis 15 Minuten ...
english.SchrittAnlegen=Creating the Python environment. The first time this takes 5 to 15 minutes ...
german.SchrittAbgleichen=Gleiche die Python-Umgebung mit der neuen Fassung ab ...
english.SchrittAbgleichen=Updating the Python environment to the new version ...
german.SchrittTausch=Tausche einige Pakete gegen ihre PyPI-Fassung (Smart App Control) ...
english.SchrittTausch=Replacing some packages with their PyPI builds (Smart App Control) ...
german.SchrittProgramm=Installiere Voxwerk ...
english.SchrittProgramm=Installing Voxwerk ...
german.SchrittPruefen=Prüfe die Installation ...
english.SchrittPruefen=Checking the installation ...
german.EinrichtenFehler=Die Einrichtung der Python-Umgebung ist fehlgeschlagen:%n%1%n%nDas Protokoll liegt unter:%n%2%n%nPrüfe die Internetverbindung und starte die Installation erneut. Hilft das nicht, schick das Protokoll im Discord.
english.EinrichtenFehler=Setting up the Python environment failed:%n%1%n%nThe log is at:%n%2%n%nCheck your internet connection and run the setup again. If that does not help, send the log on Discord.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; Ein Update ersetzt die Quelle vollstaendig, damit keine entfernten Module liegen bleiben.
Type: filesandordirs; Name: "{app}\quelle"

[Files]
Source: "{#Quelle}\*"; DestDir: "{app}\quelle"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Quelle}\installer\umgebung.yml"; DestDir: "{app}\installer"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Voxwerk"; Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; IconFilename: "{app}\quelle\src\voxwerk\ressourcen\voxwerk.ico"
Name: "{autodesktop}\Voxwerk"; Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; IconFilename: "{app}\quelle\src\voxwerk\ressourcen\voxwerk.ico"; Tasks: desktopicon

[Run]
; Ohne skipifsilent: Nach einem Update aus dem Programm (Setup mit /SILENT, voxwerk/aktualisierung.py)
; startet Voxwerk von selbst wieder.
Filename: "{app}\umgebung\pythonw.exe"; Parameters: "-m voxwerk oberflaeche"; WorkingDir: "{userdocs}"; Description: "{cm:LaunchProgram,Voxwerk}"; Flags: nowait postinstall; Check: EinrichtungGelungen

[UninstallDelete]
; Was die Einrichtung im Code-Abschnitt angelegt hat. Ein schon vorher vorhandenes Miniforge
; des Nutzers liegt nicht im Programmordner und bleibt unberuehrt.
Type: filesandordirs; Name: "{app}\umgebung"
Type: filesandordirs; Name: "{app}\miniforge3"
Type: filesandordirs; Name: "{app}\quelle"
Type: files; Name: "{app}\installation.log"

[Code]
const
  MiniforgeUrl = 'https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Windows-x86_64.exe';
  MiniforgeDatei = 'Miniforge3-Windows-x86_64.exe';
  { Smart App Control blockiert ihre conda-forge-Fassungen; derselbe Tausch wie
    scripts/umgebung_einrichten.ps1 (tests/test_installer.py prueft das). }
  Getauscht = 'scipy matplotlib pyamg';
  Pruefimport = 'import voxwerk, numpy, scipy, matplotlib, pyamg, pyvista, pyvistaqt, OCP, pytetwild, skfem, manifold3d, numba; from PySide6 import QtWidgets; print(''ok'')';

var
  Gelungen: Boolean;
  SprachSeite: TInputOptionWizardPage;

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

  { Nur die Sprache im Programm (Nutzer, 08.12.2026); vorausgewaehlt die des Installers. }
  SprachSeite := CreateInputOptionPage(wpSelectTasks, CustomMessage('SpracheTitel'),
    CustomMessage('SpracheUntertitel'), CustomMessage('SpracheText'), True, False);
  SprachSeite.Add('Deutsch');
  SprachSeite.Add('English');
  if ActiveLanguage() = 'german' then
    SprachSeite.SelectedValueIndex := 0
  else
    SprachSeite.SelectedValueIndex := 1;
end;

procedure SetzeProgrammsprache();
{ Dieselbe Stelle, an der das Programm sie liest (ui/qt/ablage.py, QSettings "Voxwerk",
  "Oberflaeche", Wert "sprache"). Bei einem stillen Update bleibt die Wahl des Nutzers. }
var
  Kuerzel: String;
begin
  if WizardSilent() then
    Exit;
  if SprachSeite.SelectedValueIndex = 0 then
    Kuerzel := 'de'
  else
    Kuerzel := 'en';
  RegWriteStringValue(HKCU, 'Software\Voxwerk\Oberflaeche', 'sprache', Kuerzel);
  Log('sprache: ' + Kuerzel);
end;

function EinrichtungGelungen(): Boolean;
begin
  Result := Gelungen;
end;

function Protokolldatei(): String;
begin
  Result := ExpandConstant('{app}\installation.log');
end;

procedure Schreibe(const S: String);
begin
  Log(S);
  SaveStringToFile(Protokolldatei(), S + #13#10, True);
end;

procedure Schritt(const Name: String);
begin
  WizardForm.StatusLabel.Caption := CustomMessage(Name);
  WizardForm.FilenameLabel.Caption := '';
  WizardForm.ProgressGauge.Style := npbstMarquee;
  Schreibe('==> ' + CustomMessage(Name));
end;

procedure Ausgabe(const S: String; const Error, FirstLine: Boolean);
{ Jede Zeile von conda und pip: ins Protokoll, die letzte sichtbar unter dem Schritt. }
begin
  Schreibe(S);
  if Trim(S) <> '' then
    WizardForm.FilenameLabel.Caption := Copy(Trim(S), 1, 110);
end;

procedure Fuehre(const Datei, Parameter: String);
var
  Rueckgabe: Integer;
begin
  Schreibe('$ "' + Datei + '" ' + Parameter);
  if not ExecAndLogOutput(Datei, Parameter, ExpandConstant('{app}'), SW_HIDE,
    ewWaitUntilTerminated, Rueckgabe, @Ausgabe) then
    RaiseException(Datei + ': ' + SysErrorMessage(Rueckgabe));
  if Rueckgabe <> 0 then
    RaiseException(ExtractFileName(Datei) + ' ' + Copy(Parameter, 1, 60) + ' ... (exit code '
      + IntToStr(Rueckgabe) + ')');
end;

function Ladefortschritt(const Url, FileName: String; const Progress, ProgressMax: Int64): Boolean;
begin
  WizardForm.ProgressGauge.Style := npbstNormal;
  if ProgressMax > 0 then
  begin
    WizardForm.ProgressGauge.Max := ProgressMax div 1024;
    WizardForm.ProgressGauge.Position := Progress div 1024;
  end;
  WizardForm.StatusLabel.Caption := FmtMessage(CustomMessage('SchrittLaden'), [IntToStr(
    Progress div 1048576), IntToStr(ProgressMax div 1048576)]);
  Result := True;
end;

function FindeConda(): String;
{ Nur Miniforge/Mambaforge: Ein Anaconda nutzt den Kanal "defaults" mit eigenen
  Nutzungsbedingungen und anderen Paketen als die gemessene Umgebung. }
var
  Orte: array of String;
  I: Integer;
begin
  Orte := [ExpandConstant('{app}\miniforge3'), GetEnv('USERPROFILE') + '\miniforge3',
    ExpandConstant('{localappdata}\miniforge3'), GetEnv('ProgramData') + '\miniforge3',
    GetEnv('USERPROFILE') + '\mambaforge'];
  Result := '';
  for I := 0 to GetArrayLength(Orte) - 1 do
    if FileExists(Orte[I] + '\Scripts\conda.exe') then
    begin
      Result := Orte[I] + '\Scripts\conda.exe';
      Exit;
    end;
end;

procedure HoleMiniforge();
var
  Ziel: String;
begin
  DownloadTemporaryFile(MiniforgeUrl, MiniforgeDatei, '', @Ladefortschritt);
  Schritt('SchrittMiniforge');
  Ziel := ExpandConstant('{app}\miniforge3');
  { /D= muss das letzte Argument sein und darf nicht in Anfuehrungszeichen stehen (NSIS). }
  Fuehre(ExpandConstant('{tmp}\') + MiniforgeDatei,
    '/InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=' + Ziel);
end;

procedure RichteEin();
var
  Conda, Umgebung, Python, Datei, Stempel, Soll: String;
  Ist: AnsiString;
begin
  Conda := FindeConda();
  if Conda = '' then
  begin
    HoleMiniforge();
    Conda := FindeConda();
    if Conda = '' then
      RaiseException('Miniforge: conda.exe fehlt / missing');
  end;
  Schreibe('conda: ' + Conda);

  Umgebung := ExpandConstant('{app}\umgebung');
  Python := Umgebung + '\python.exe';
  Datei := ExpandConstant('{app}\installer\umgebung.yml');
  Stempel := Umgebung + '\voxwerk_umgebung.sha256';
  Soll := GetSHA256OfFile(Datei);
  Ist := '';
  if FileExists(Stempel) then
    LoadStringFromFile(Stempel, Ist);

  { Unveraenderte Paketliste: Ein Update ersetzt nur das Programm (Sekunden statt Minuten). }
  if not (FileExists(Python) and (Trim(String(Ist)) = Soll)) then
  begin
    if FileExists(Python) then
    begin
      Schritt('SchrittAbgleichen');
      Fuehre(Conda, 'env update --prefix "' + Umgebung + '" --file "' + Datei + '" --prune');
    end
    else
    begin
      Schritt('SchrittAnlegen');
      Fuehre(Conda, 'env create --prefix "' + Umgebung + '" --file "' + Datei + '" --yes');
    end;
    Schritt('SchrittTausch');
    Fuehre(Python, '-m pip install --force-reinstall --no-deps --disable-pip-version-check '
      + Getauscht);
  end;

  Schritt('SchrittProgramm');
  Fuehre(Python, '-m pip install --no-deps --force-reinstall --disable-pip-version-check "'
    + ExpandConstant('{app}\quelle') + '"');

  Schritt('SchrittPruefen');
  Fuehre(Python, '-c "' + Pruefimport + '"');

  SaveStringToFile(Stempel, Soll, False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep <> ssPostInstall then
    Exit;
  SetzeProgrammsprache();
  try
    RichteEin();
    Gelungen := True;
  except
    Gelungen := False;
    Schreibe('FEHLER: ' + GetExceptionMessage());
    MsgBox(FmtMessage(CustomMessage('EinrichtenFehler'), [GetExceptionMessage(),
      Protokolldatei()]), mbError, MB_OK);
  end;
  WizardForm.ProgressGauge.Style := npbstNormal;
end;
