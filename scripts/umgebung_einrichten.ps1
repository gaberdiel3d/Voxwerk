<#
.SYNOPSIS
    Legt die Entwicklungsumgebung "so" an und prueft sie.

.DESCRIPTION
    Vollstaendiger, geprueft funktionierender Ablauf fuer den Zielrechner
    (Windows 11 mit aktivem Smart App Control). Drei Pakete muessen nach dem
    conda-Schritt gegen ihre PyPI-Fassung getauscht werden, weil Smart App
    Control die von conda-forge gebauten Erweiterungsmodule blockiert.
    Hintergrund und Messprotokoll: docs/umgebung.md.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
#>
[CmdletBinding()]
param(
    [string]$Umgebung = "so",
    [switch]$NeuAnlegen
)

$ErrorActionPreference = "Stop"
$Projekt = Split-Path -Parent $PSScriptRoot

# conda finden, ohne auf den Suchpfad angewiesen zu sein.
# Das aeussere @(...) ist noetig: Bei genau einem Treffer gibt Where-Object
# einen String zurueck, und [0] waere dann dessen erstes Zeichen statt des Pfades.
$CondaKandidaten = @(
    @(
        (Get-Command conda -ErrorAction SilentlyContinue).Source,
        "$env:USERPROFILE\miniforge3\condabin\conda.bat",
        "$env:LOCALAPPDATA\miniforge3\condabin\conda.bat",
        "C:\ProgramData\miniforge3\condabin\conda.bat"
    ) | Where-Object { $_ -and (Test-Path $_) }
)

if ($CondaKandidaten.Count -eq 0) {
    throw "conda nicht gefunden. Miniforge installieren: winget install --id CondaForge.Miniforge3 -e"
}
$Conda = $CondaKandidaten[0]
Write-Host "conda: $Conda"

# Schritt 1: Umgebung anlegen
$Vorhanden = (& $Conda env list) -match "^\s*$([regex]::Escape($Umgebung))\s"
if ($Vorhanden -and $NeuAnlegen) {
    Write-Host "`n[1/4] Vorhandene Umgebung '$Umgebung' wird entfernt ..."
    & $Conda env remove -n $Umgebung -y
    $Vorhanden = $false
}
if ($Vorhanden) {
    Write-Host "`n[1/4] Umgebung '$Umgebung' ist vorhanden, wird abgeglichen ..."
    & $Conda env update -n $Umgebung -f "$Projekt\environment.yml" --prune
} else {
    Write-Host "`n[1/4] Umgebung '$Umgebung' wird angelegt ..."
    & $Conda env create -f "$Projekt\environment.yml" -y
}
if ($LASTEXITCODE -ne 0) { throw "conda-Schritt fehlgeschlagen (Rueckgabe $LASTEXITCODE)." }

# Schritt 2: Die von Smart App Control blockierten Pakete gegen PyPI tauschen.
# --no-deps, damit conda-Pakete nicht ueberschrieben werden;
# --force-reinstall, weil pip die conda-Fassung sonst als erfuellt ansieht.
Write-Host "`n[2/4] scipy, matplotlib und pyamg gegen die PyPI-Fassung tauschen ..."
Write-Host "      (conda-forge-Fassungen werden von Smart App Control blockiert)"
& $Conda run -n $Umgebung --no-capture-output python -m pip install `
    --force-reinstall --no-deps --disable-pip-version-check `
    scipy matplotlib pyamg
if ($LASTEXITCODE -ne 0) { throw "pip-Tausch fehlgeschlagen (Rueckgabe $LASTEXITCODE)." }

# Schritt 3: Projekt im Bearbeitungsmodus installieren.
Write-Host "`n[3/4] Projekt im Bearbeitungsmodus installieren ..."
& $Conda run -n $Umgebung --no-capture-output python -m pip install `
    -e "$Projekt" --no-deps --disable-pip-version-check
if ($LASTEXITCODE -ne 0) { throw "Installation des Projekts fehlgeschlagen (Rueckgabe $LASTEXITCODE)." }

# Schritt 4: Pruefen.
Write-Host "`n[4/4] Umgebung pruefen ..."
& $Conda run -n $Umgebung --no-capture-output python "$Projekt\spikes\umgebung_pruefen.py"
$Pruefung = $LASTEXITCODE

Write-Host ""
if ($Pruefung -eq 0) {
    Write-Host "Fertig. Umgebung aktivieren mit:  conda activate $Umgebung"
} else {
    Write-Host "Die Pruefung meldet Fehler. Siehe docs/umgebung.md."
}
exit $Pruefung
