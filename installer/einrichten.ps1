<#
.SYNOPSIS
    Richtet die Python-Umgebung von Voxwerk beim Nutzer ein (vom Installer aufgerufen).

.DESCRIPTION
    1. Sucht ein vorhandenes Miniforge. Ist keins da (oder nur ein Anaconda mit dem
       Kanal "defaults"), laedt es Miniforge von conda-forge und installiert es still
       in den Programmordner.
    2. Legt die Umgebung <Ziel>\umgebung aus installer\umgebung.yml an oder gleicht sie
       ab. Hat sich die Paketliste seit der letzten Installation nicht geaendert, wird
       dieser Schritt uebersprungen (Update in Sekunden).
    3. Tauscht scipy, matplotlib und pyamg gegen die PyPI-Fassung (Smart App Control,
       siehe docs/umgebung.md; derselbe Tausch wie scripts/umgebung_einrichten.ps1).
    4. Installiert Voxwerk aus <Ziel>\quelle und prueft, dass alles laedt.

    Rueckgabe 0 bei Erfolg, sonst 1. Protokoll: <Ziel>\installation.log
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Ziel,
    [ValidateSet("de", "en")][string]$Sprache = "en"
)

$ErrorActionPreference = "Stop"
$Ziel = (Resolve-Path $Ziel).Path
$Quelle = Join-Path $Ziel "quelle"
$Umgebungsdatei = Join-Path $Ziel "installer\umgebung.yml"
$Umgebung = Join-Path $Ziel "umgebung"
$Python = Join-Path $Umgebung "python.exe"
$Stempel = Join-Path $Umgebung "voxwerk_umgebung.sha256"
$EigenesMiniforge = Join-Path $Ziel "miniforge3"
$MiniforgeUrl = "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Windows-x86_64.exe"

$Texte = @{
    de = @{
        Titel        = "Voxwerk wird eingerichtet. Bitte dieses Fenster nicht schließen."
        Gefunden     = "Vorhandenes Miniforge gefunden: {0}"
        Laden        = "Kein Miniforge gefunden. Lade Miniforge herunter (ca. 90 MB) ..."
        Installieren = "Installiere Miniforge nach {0} ..."
        Gleich       = "Die Python-Umgebung ist aktuell, nichts zu tun."
        Anlegen      = "Lege die Python-Umgebung an. Das dauert beim ersten Mal 5 bis 15 Minuten ..."
        Abgleichen   = "Gleiche die Python-Umgebung mit der neuen Fassung ab ..."
        Tausch       = "Tausche scipy, matplotlib und pyamg gegen die PyPI-Fassung (Smart App Control) ..."
        Programm     = "Installiere Voxwerk ..."
        Pruefen      = "Prüfe die Installation ..."
        Fertig       = "Fertig. Voxwerk ist eingerichtet."
        Fehler       = "Die Einrichtung ist fehlgeschlagen: {0}`nDas Protokoll liegt unter {1}"
    }
    en = @{
        Titel        = "Setting up Voxwerk. Please do not close this window."
        Gefunden     = "Found existing Miniforge: {0}"
        Laden        = "No Miniforge found. Downloading Miniforge (about 90 MB) ..."
        Installieren = "Installing Miniforge to {0} ..."
        Gleich       = "The Python environment is up to date, nothing to do."
        Anlegen      = "Creating the Python environment. The first time this takes 5 to 15 minutes ..."
        Abgleichen   = "Updating the Python environment to the new version ..."
        Tausch       = "Replacing scipy, matplotlib and pyamg with their PyPI builds (Smart App Control) ..."
        Programm     = "Installing Voxwerk ..."
        Pruefen      = "Checking the installation ..."
        Fertig       = "Done. Voxwerk is set up."
        Fehler       = "Setup failed: {0}`nThe log is at {1}"
    }
}
$T = $Texte[$Sprache]
$Protokoll = Join-Path $Ziel "installation.log"

function Melde([string]$Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Pruefe-Rueckgabe([string]$Schritt) {
    if ($LASTEXITCODE -ne 0) { throw "$Schritt (exit code $LASTEXITCODE)" }
}

function Finde-Conda {
    # Nur Miniforge/Mambaforge: Ein Anaconda nutzt den Kanal "defaults" mit eigenen
    # Nutzungsbedingungen und anderen Paketen als die gemessene Umgebung.
    $Kandidaten = @(
        (Join-Path $EigenesMiniforge "condabin\conda.bat"),
        (Get-Command conda -ErrorAction SilentlyContinue).Source,
        "$env:USERPROFILE\miniforge3\condabin\conda.bat",
        "$env:LOCALAPPDATA\miniforge3\condabin\conda.bat",
        "$env:ProgramData\miniforge3\condabin\conda.bat",
        "$env:USERPROFILE\mambaforge\condabin\conda.bat"
    )
    foreach ($Pfad in $Kandidaten) {
        if ($Pfad -and (Test-Path $Pfad) -and ($Pfad -match "(?i)(miniforge|mambaforge)")) {
            return $Pfad
        }
    }
    return $null
}

Start-Transcript -Path $Protokoll -Append | Out-Null
try {
    Write-Host $T.Titel -ForegroundColor Yellow

    # --- 1. conda finden oder Miniforge holen ---
    $Conda = Finde-Conda
    if ($Conda) {
        Melde ($T.Gefunden -f $Conda)
    } else {
        Melde $T.Laden
        $Datei = Join-Path $env:TEMP "Miniforge3-Windows-x86_64.exe"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $ProgressPreference = "SilentlyContinue"   # sonst ist der Download in PS 5.1 sehr langsam
        Invoke-WebRequest -Uri $MiniforgeUrl -OutFile $Datei -UseBasicParsing
        Melde ($T.Installieren -f $EigenesMiniforge)
        # /D= muss das letzte Argument sein und darf nicht in Anführungszeichen stehen (NSIS).
        $Argumente = "/InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=$EigenesMiniforge"
        $Vorgang = Start-Process -FilePath $Datei -ArgumentList $Argumente -Wait -PassThru
        Remove-Item $Datei -ErrorAction SilentlyContinue
        if ($Vorgang.ExitCode -ne 0) { throw "Miniforge (exit code $($Vorgang.ExitCode))" }
        $Conda = Join-Path $EigenesMiniforge "condabin\conda.bat"
        if (-not (Test-Path $Conda)) { throw "Miniforge: $Conda fehlt / missing" }
    }

    # --- 2. Umgebung anlegen oder abgleichen ---
    $Soll = (Get-FileHash -Algorithm SHA256 $Umgebungsdatei).Hash
    $Ist = if (Test-Path $Stempel) { (Get-Content $Stempel -Raw).Trim() } else { "" }
    $Neu = $false
    if ((Test-Path $Python) -and ($Ist -eq $Soll)) {
        Melde $T.Gleich
    } else {
        if (Test-Path $Python) {
            Melde $T.Abgleichen
            & $Conda env update --prefix $Umgebung --file $Umgebungsdatei --prune
        } else {
            Melde $T.Anlegen
            & $Conda env create --prefix $Umgebung --file $Umgebungsdatei --yes
        }
        Pruefe-Rueckgabe "conda"
        $Neu = $true

        # --- 3. Tausch gegen PyPI (wie scripts/umgebung_einrichten.ps1) ---
        Melde $T.Tausch
        & $Python -m pip install --force-reinstall --no-deps --disable-pip-version-check `
            scipy matplotlib pyamg
        Pruefe-Rueckgabe "pip (scipy, matplotlib, pyamg)"
    }

    # --- 4. Voxwerk selbst ---
    Melde $T.Programm
    & $Python -m pip install --no-deps --force-reinstall --disable-pip-version-check $Quelle
    Pruefe-Rueckgabe "pip (voxwerk)"

    Melde $T.Pruefen
    & $Python -c "import voxwerk, numpy, scipy, matplotlib, pyamg, pyvista, pyvistaqt, OCP, pytetwild, skfem, manifold3d, numba; from PySide6 import QtWidgets; print('ok')"
    Pruefe-Rueckgabe "import"

    if ($Neu) { Set-Content -Path $Stempel -Value $Soll -Encoding ascii }
    Melde $T.Fertig
    Stop-Transcript | Out-Null
    exit 0
} catch {
    Write-Host ""
    Write-Host ($T.Fehler -f $_.Exception.Message, $Protokoll) -ForegroundColor Red
    Stop-Transcript | Out-Null
    exit 1
}
