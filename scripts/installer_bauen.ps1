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

Write-Host "Baue Voxwerk $Fassung fuer Windows ..."
# Das Skript aus dem eingecheckten Stand, nicht aus dem Arbeitsordner.
& $Iscc "/DQuelle=$Quelle" "/DAppVersion=$Fassung" "/DAusgabe=$Ausgabe" (Join-Path $Quelle "installer\voxwerk.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup meldet einen Fehler (Rueckgabe $LASTEXITCODE)." }

# Linux: ein Skript (installer/linux/kopf.sh) mit angehaengtem tar.gz. Der Kopf braucht
# Unix-Zeilenenden, sonst bricht bash an jedem `\r` ab.
Write-Host "Baue Voxwerk $Fassung fuer Linux ..."
$TarGz = Join-Path $Bau "quelle.tar.gz"
& git -C $Projekt archive --format=tar.gz --prefix=quelle/ --output=$TarGz HEAD -- @Inhalt
if ($LASTEXITCODE -ne 0) { throw "git archive (tar.gz) fehlgeschlagen." }
$Kopf = [IO.File]::ReadAllText((Join-Path $Quelle "installer\linux\kopf.sh"))
$Kopf = $Kopf.Replace("`r`n", "`n").Replace("@FASSUNG@", $Fassung)
if (-not $Kopf.EndsWith("__VOXWERK_ARCHIV__`n")) { throw "kopf.sh muss mit __VOXWERK_ARCHIV__ enden." }
$Linux = Join-Path $Ausgabe "Voxwerk-Setup-$Fassung-linux.sh"
$Strom = [IO.File]::Create($Linux)
try {
    $Bytes = (New-Object Text.UTF8Encoding($false)).GetBytes($Kopf)
    $Strom.Write($Bytes, 0, $Bytes.Length)
    $Nutzlast = [IO.File]::ReadAllBytes($TarGz)
    $Strom.Write($Nutzlast, 0, $Nutzlast.Length)
} finally {
    $Strom.Close()
}

Remove-Item $Bau -Recurse -Force
Write-Host "Fertig: $(Join-Path $Ausgabe "Voxwerk-Setup-$Fassung.exe")"
Write-Host "Fertig: $Linux"
