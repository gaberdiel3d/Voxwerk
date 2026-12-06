<#
.SYNOPSIS
    Baut dist\Voxwerk-Setup-<Fassung>.exe mit Inno Setup.

.DESCRIPTION
    Nimmt nur den eingecheckten Stand (git archive HEAD), damit nichts Privates oder
    Unfertiges aus dem Arbeitsordner in den Installer gelangt. Die Fassung kommt aus
    pyproject.toml. Inno Setup 6 muss installiert sein:
        winget install --id JRSoftware.InnoSetup -e --scope user

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts/installer_bauen.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$Projekt = Split-Path -Parent $PSScriptRoot
$Ausgabe = Join-Path $Projekt "dist"

# Was der Installer braucht; alles andere (docs, tests, spikes, examples) bleibt draussen.
$Inhalt = @(
    "src", "installer", "pyproject.toml", "README.md",
    "LICENSE", "LICENSE-BRAND", "NOTICE", "THIRD-PARTY-LICENSES.txt", "LICENSES"
)

$Iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
    throw "Inno Setup 6 nicht gefunden. Installieren: winget install --id JRSoftware.InnoSetup -e --scope user"
}

$Treffer = Select-String -Path (Join-Path $Projekt "pyproject.toml") -Pattern '^version\s*=\s*"([^"]+)"'
if (-not $Treffer) { throw "Keine Fassung in pyproject.toml gefunden." }
$Fassung = $Treffer.Matches[0].Groups[1].Value

$Offen = & git -C $Projekt status --porcelain -- @Inhalt
if ($Offen) {
    Write-Warning "Nicht eingecheckte Aenderungen werden NICHT eingebaut:`n$($Offen -join "`n")"
}

$Bau = Join-Path $env:TEMP "voxwerk_installer_bau"
if (Test-Path $Bau) { Remove-Item $Bau -Recurse -Force }
New-Item -ItemType Directory -Path $Bau | Out-Null
$Archiv = Join-Path $Bau "quelle.zip"
& git -C $Projekt archive --format=zip --output=$Archiv HEAD -- @Inhalt
if ($LASTEXITCODE -ne 0) { throw "git archive fehlgeschlagen." }
$Quelle = Join-Path $Bau "quelle"
Expand-Archive -Path $Archiv -DestinationPath $Quelle

Write-Host "Baue Voxwerk $Fassung ..."
& $Iscc "/DQuelle=$Quelle" "/DAppVersion=$Fassung" "/DAusgabe=$Ausgabe" (Join-Path $Projekt "installer\voxwerk.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup meldet einen Fehler (Rueckgabe $LASTEXITCODE)." }

Remove-Item $Bau -Recurse -Force
Write-Host "Fertig: $(Join-Path $Ausgabe "Voxwerk-Setup-$Fassung.exe")"
