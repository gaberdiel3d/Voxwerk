<p align="center">
  <img src="logo/voxwerk_logo_programm_1024.png" alt="Voxwerk-Logo" width="160">
</p>

<h1 align="center">Voxwerk</h1>

<p align="center">
  <b>Kostenlose Open-Source-Topologieoptimierung für den FDM-3D-Druck.</b><br>
  Voxwerk weiß, dass dein Bauteil zwischen den Schichten schwächer ist, und hält das Ergebnis druckbar.
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Deutsch</b>
</p>

<p align="center">
  <a href="https://discord.gg/9cjPA6vcUB">Discord</a> ·
  <a href="https://ko-fi.com/professorhunter">Ko-fi</a> ·
  <a href="LICENSE">Apache-2.0</a>
</p>

<table>
  <tr>
    <td width="33%"><img src="docs/images/original_marked.png" alt="Ausgangsblock mit markierten Lagern, Kräften und Bettfläche"></td>
    <td width="33%"><img src="docs/images/optimized.png" alt="Optimiertes Bauteil"></td>
    <td width="33%"><img src="docs/images/stress.png" alt="Spannung im optimierten Bauteil"></td>
  </tr>
  <tr>
    <td align="center"><sub>Das Original: Lager (blau), Kräfte (rot), Bettfläche (orange)</sub></td>
    <td align="center"><sub>Das optimierte Bauteil</sub></td>
    <td align="center"><sub>Spannung im optimierten Bauteil (von Mises)</sub></td>
  </tr>
</table>
---

## Was Voxwerk macht

Du lädst ein Bauteil, klickst an, wo es gelagert ist und wo die Kräfte angreifen, und Voxwerk entfernt
das Material, das keine Last trägt. Heraus kommt ein leichteres Bauteil, das seine Aufgabe weiter
erfüllt, als wasserdichte STL für deinen Slicer.

Die meisten Programme zur Topologieoptimierung kommen aus dem Metallbau und dem Guss. Sie nehmen an, dass
das Material in jeder Richtung gleich fest ist, und kümmern sich nicht darum, ob sich das Ergebnis drucken
lässt. FDM-Teile sind anders: Zwischen den Schichten sind sie deutlich schwächer, und eine organische Form
voller Überhänge verschwindet unter Stützmaterial. Voxwerk ist um beide Probleme herum gebaut.

## Funktionen

- **STEP oder STL einlesen.** Per Klick auf Flächen und Bohrungen legst du Lager, Kräfte und Bereiche fest,
  die erhalten bleiben (Schraubenauflagen, Bohrungen, Senkungen). Eine Angabe kann für mehrere Flächen
  zugleich gelten.
- **Anisotropes Material.** Steifigkeit und Festigkeit hängen von der Druckrichtung ab, die schwache
  Verbindung zwischen den Schichten ist also Teil der Rechnung.
- **Festigkeit, nicht nur Steifigkeit.** Vor dem Lauf prüft Voxwerk, ob das Bauteil ohne
  Gewichtsreduktion überhaupt hält. Danach prüft es das fertige Bauteil. Hält das nicht, sagt dir Voxwerk,
  bei welcher Gewichtsreduktion es hält. Dein Ziel ändert es nie stillschweigend.
- **So leicht wie möglich.** Statt einer festen Gewichtsreduktion kann Voxwerk das leichteste Bauteil
  suchen, das deinen Sicherheitsfaktor und deine Verformungsgrenze noch einhält.
- **Ansicht „Bruchgefahr“.** Zeigt, wo das Bauteil zuerst brechen würde, und den rechnerischen
  Sicherheitsfaktor.
- **Überhangkontrolle.** Ein Überhangwinkel wie im Slicer (von der Waagerechten gemessen, wie in Bambu
  Studio, PrusaSlicer und OrcaSlicer) hält das Ergebnis mit wenig oder ganz ohne Stützmaterial druckbar.
- **Mindestdicke** aus deinen Düsen- und Wandeinstellungen, damit Streben druckbar bleiben.
- **Vorschlag für die Drucklage.** Du nennst die Lagen, die für dich in Frage kommen, und Voxwerk ordnet
  sie danach, wie viel Last die Schichtverbindungen tragen müssen.
- **Mehrere Lastfälle** mit Kräften, Druck, Torsion, Momenten, Schwerkraft, Beschleunigung und Punktmassen
  wie einem Motor oder Akku. Eine Last kann in beide Richtungen wirken oder einen Winkelbereich
  überstreichen.
- **Lager in Worten**: fest verschraubt, drehbar auf Bolzen (der Bolzen drückt nur) oder gleitend auf der
  Fläche.
- **Verformung, Resonanz und Knicken** des fertigen Bauteils. Die Optimierung kann auch die Verformung
  begrenzen, auf Wunsch für jede Kraft einzeln, und Frequenzbereiche von Resonanz freihalten.
- **Symmetrie**: Spiegelebenen oder eine Form, die sich um eine Achse wiederholt, zum Beispiel für Räder
  und Knäufe.
- **39 Materialprofile**: Filamente von Bambu Lab und Polymaker nach ihren Datenblättern (PLA, PETG, ABS,
  ASA, PA, PET, PPS, auch mit CF/GF), dazu allgemeine Profile. Eigene Profile lassen sich ergänzen.
- **Export** als eine wasserdichte STL oder als STEP, mit den geschützten Bereichen als exakter
  CAD-Geometrie.
- **Bericht** mit Masse, Steifigkeit und Auslastung vorher und nachher, dazu ein Spannungsbild von Original
  und optimiertem Bauteil auf derselben Farbskala.
- **Projektdateien**, die Bauteil, Einstellungen und alle Läufe zusammenhalten, ähnlich wie eine 3MF.
- **Deutsche und englische** Oberfläche.

## Stand

Voxwerk wird aktiv entwickelt und hat Version 1.0 noch nicht erreicht. Es läuft und liefert druckbare
Bauteile, aber rechne mit Ecken und Kanten. Rückmeldungen und Fehlerberichte sind auf
[Discord](https://discord.gg/9cjPA6vcUB) sehr willkommen.

- **Getestet unter Windows 11 (64 Bit).** Unter Linux wurden Setup, Fenster und ein ganzer Lauf auf
  Ubuntu 24.04 (WSL) getestet; ein echter Linux-Desktop ist noch ungetestet.
- Die Festigkeitswerte der Materialien stammen aus Herstellerdatenblättern, nicht aus Tests auf deinem
  Drucker.

## Systemanforderungen

|              | Mindestens                                   | Empfohlen        |
|--------------|----------------------------------------------|------------------|
| System       | Windows 10/11 oder Linux, 64 Bit             | ebenso           |
| Prozessor    | 4 Kerne                                      | 6 Kerne oder mehr|
| Arbeitsspeicher | 16 GB                                     | 32 GB            |
| Festplatte   | etwa 3 GB, dazu Platz für deine Projekte     | ebenso           |
| Grafikkarte  | nicht nötig, Voxwerk rechnet nur auf der CPU |                  |

**Was dein Bauteil braucht**, hängt von der Zahl der Voxel (Elemente) ab:

- Arbeitsspeicher: grob **1 GB plus gut 3 GB je Million Elemente**. Die Prüfung am Ende braucht je
  nach Größe des Bauteils zusätzlich Platz, oft 4 bis 8 GB insgesamt.
- Halbe Voxelgröße ergibt **8-mal so viele Elemente**, also 8-mal so viel Speicher und einen deutlich
  längeren Lauf.
- Vor jedem Lauf schätzt Voxwerk Speicher und Zeit und warnt dich, wenn es nicht passt.

Ehrlich gesagt: Große Bauteile mit sehr feinen Voxeln sind im Moment langsam und können mehr Speicher
brauchen, als ein normaler PC hat. Voxwerk schneller und sparsamer zu machen, ist eines meiner
wichtigsten Ziele für die nächsten Updates.

## Geplante Funktionen

Das sind Pläne, keine Versprechen, und es gibt keine festen Termine.

- **Schnellere und sparsamere Rechnung** *(in Arbeit)*: kürzere Läufe und weniger Speicher je Element.
- **Schnellere Festigkeitsprüfung** am fertigen Netz.
- **Isotroper Modus**: Isotrope Werkstoffe wie Metalle lassen sich schon heute rechnen; dieser Modus wird
  weiterentwickelt.
- **Infill**: Heute wird das Bauteil als voll gerechnet, drucke es also mit 100 % oder fast 100 % Infill.
  Später geht die Infill-Dichte in die Rechnung ein, mit Materialwerten, die von ihr abhängen.
- **Weitere Lastarten**: vorgegebene Verschiebung.
- **Baugruppen**: mehrere Teile, die Lasten aneinander weitergeben, auch verschraubte, und du wählst, welche
  optimiert werden.
- **Glatterer Export**: glatte CAD-Flächen statt Dreiecken.

## Installation (Windows 10/11, 64 Bit)

1. Lade **`Voxwerk-Setup-<Version>.exe`** von der
   [Releases-Seite](https://github.com/gaberdiel3d/Voxwerk/releases/latest) herunter.
2. Starte es. Administratorrechte sind nicht nötig.
3. Wähle die Programmsprache (Deutsch oder Englisch).
4. Das Setup lädt Python und alle nötigen Pakete herunter (bis etwa 1 GB; etwa 2,5 GB auf der
   Festplatte). Die erste Installation dauert 5 bis 15 Minuten; das Setup zeigt den Fortschritt. Hast du
   Miniforge schon, wird es erkannt und mitgenutzt.

Danach findest du Voxwerk im Startmenü (und auf dem Desktop, wenn du das gewählt hast). Sprache und
Dezimaltrennzeichen lassen sich später unter *Einstellungen* ändern.

**„Der Computer wurde durch Windows geschützt“?** Voxwerk ist noch nicht digital signiert, deshalb warnt
Windows SmartScreen vor dem Download. Klicke auf **Weitere Informationen → Trotzdem ausführen**. Ist der
**intelligente App-Schutz** (Smart App Control) eingeschaltet, kann Windows unsignierte Programme ganz
blockieren. Das Setup prüft das und sagt dir, was es für deinen PC bedeutet.

**Aktualisieren:** *Datei → Nach Updates suchen …* zeigt, was sich geändert hat, und installiert die neue
Version für dich. Bist du online, prüft Voxwerk auch beim Start still im Hintergrund; es fragt GitHub nur
nach der neuesten Versionsnummer und sendet keine persönlichen Daten. Ein neueres Setup von Hand zu
installieren geht auch: Es installiert über die alte Version, und deine Einstellungen und Projekte
bleiben erhalten.

**Deinstallieren:** *Einstellungen → Apps → Voxwerk → Deinstallieren*. Dabei wird auch die
Python-Umgebung entfernt, die das Setup angelegt hat.

## Installation (Linux, x86_64 oder ARM64)

Lade **`Voxwerk-Setup-<Version>-linux.sh`** von der
[Releases-Seite](https://github.com/gaberdiel3d/Voxwerk/releases/latest) herunter und starte es im
Terminal:

```bash
bash Voxwerk-Setup-0.13.0-linux.sh
```

Root-Rechte sind nicht nötig. Alles landet in `~/.local/share/voxwerk`, und Voxwerk erscheint in deinem
Anwendungsmenü. Das Setup fragt nach der Programmsprache (oder gib `--sprache de` mit); wie unter Windows
lädt es Miniforge nur herunter, wenn du es noch nicht hast. Updates laufen genauso über *Datei → Nach
Updates suchen …*. Zum Deinstallieren startest du `~/.local/share/voxwerk/deinstallieren.sh`.

Meldet Qt fehlende Systembibliotheken, gibt das Setup die `apt install`-Zeile aus, die das meistens
behebt.

<details>
<summary>Installation aus dem Quellcode (für Entwickler)</summary>

```powershell
winget install --id CondaForge.Miniforge3 -e
powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
conda activate so
python -m voxwerk oberflaeche
```

Das Skript legt eine conda-Umgebung namens `so` mit den Entwicklungswerkzeugen an und prüft jeden
Bestandteil. Das Setup bauen: `scripts/installer_bauen.ps1` (braucht Inno Setup 6).

</details>

## Schnellstart

1. *Datei → Neu aus 3D-Modell …* und eine STEP- oder STL-Datei wählen.
2. Durch Klicken auf Flächen die **Bettfläche**, die **Lager** (blau) und die **Kräfte** (rot) markieren.
   Wahlweise Bereiche wie Bohrungen mit einem Aufmaß schützen (grün).
3. Drucker, Material und Drucklage wählen, dann den Lauf starten.
4. Ergebnis und Bericht prüfen, dann die STL exportieren und wie gewohnt slicen.

Es gibt auch eine Kommandozeile (`python -m voxwerk --help`), um Aufträge aus einer YAML-Datei zu
rechnen. Siehe [examples/beispiel_konfiguration.yaml](examples/beispiel_konfiguration.yaml).

## Hilfe, Anleitungen und Fehlermeldungen

Der [Discord-Server](https://discord.gg/9cjPA6vcUB) ist der wichtigste Ort für Voxwerk und deutlich
aktiver als GitHub. Dort findest du:

- **Anleitungen** auf Deutsch und Englisch, Schritt für Schritt von der Installation bis zum fertigen
  Bauteil.
- **Fragen**: Frag alles rund um die Nutzung von Voxwerk.
- **Fehlermeldungen und Vorschläge**: Alles, was dort gemeldet wird, ist öffentlich. So siehst du, was
  schon bekannt ist, und kannst mitdiskutieren.

GitHub-Issues gehen auch, aber auf Discord bekommst du meist schneller eine Antwort.

## Sicherheit und Haftung

Voxwerk liefert dir **Rechenergebnisse, keine Zertifizierung**. Die Festigkeitswerte der Materialprofile
stammen aus Datenblättern oder Werkstoffklassen und wurden nicht auf deinem Drucker gemessen. Die
Spannungsauswertung am fertigen Netz ist nicht an physischen Versuchen kalibriert. **Verwende die
Ergebnisse nicht für sicherheitskritische Bauteile**, ohne sie mit eigenen Tests und fachkundigen Leuten
abzusichern. Wie in der Apache License 2.0 festgehalten, wird die Software ohne Gewährleistung und ohne
Haftung bereitgestellt.

## Das Projekt unterstützen

Voxwerk ist kostenlos und Open Source. Wenn es dir hilft, kannst du die Weiterentwicklung mit einer
freiwilligen Spende auf [Ko-fi](https://ko-fi.com/professorhunter) unterstützen. Eine Spende ist ein
Geschenk ohne Gegenleistung: Sie begründet keinen Anspruch auf Funktionen, Support oder Termine.

## Mitmachen

Beiträge sind willkommen; siehe [CONTRIBUTING.md](CONTRIBUTING.md). Das Projekt wird auf Deutsch
entwickelt: Die ausführliche Entwicklerdokumentation (Verfahren, Messungen, Meilensteine) steht in
[docs/entwicklung.md](docs/entwicklung.md), das verbindliche technische Konzept in
[docs/konzept.md](docs/konzept.md).

## Lizenz

Voxwerk ist Open Source unter der **Apache License 2.0** ([LICENSE](LICENSE)). Der Name „Voxwerk“ und das
Logo sind davon ausgenommen ([LICENSE-BRAND](LICENSE-BRAND), [NOTICE](NOTICE)): Du darfst das Programm
unter seinem Namen weitergeben, ein veränderter Fork braucht aber einen anderen Namen und ein anderes
Logo.

Pakete von Drittanbietern stehen unter ihren eigenen Lizenzen
([THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt), [docs/stueckliste.md](docs/stueckliste.md)). Qt
(PySide6), OpenCASCADE und mpir stehen unter der LGPL, fTetWild unter der MPL-2.0; sie werden unverändert
genutzt und dynamisch gebunden.
