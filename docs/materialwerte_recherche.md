# Materialwerte für generische Profile: Recherche

Stand 10.11.2026. Ziel (Nutzer): Standardprofile je Materialklasse (PLA, PETG, ABS, ASA, Nylon/PA-CF …); fehlt
im Profil eines Filaments ein Wert, gilt der Wert des generischen Profils der Klasse, gekennzeichnet.
Grundlage: `Filament Tabelle v1` des Nutzers (Quelle `https://filamentdb.app/`) für E1, E3, Xt, Zt, Dichte.

**Gesucht, aber nicht belegt gefunden** (nur Suchzusammenfassungen, keine Originalartikel gelesen):
G13, S (Zwischenschichtschub), Xc, Zc, ν12/ν13 je Material.

Gefundene Einzelwerte (alle [L], Quelle prüfen, bevor sie in ein Profil gehen):

| Wert | Material | Angabe | Quelle |
| --- | --- | --- | --- |
| E, G, ν (Vollmaterial) | PLA | E = 3500, G = 1287 MPa, ν = 0,36 (isotrop, Referenz; Ursprung der Beispielwerte) | Torres et al. 2015 (ResearchGate 273914704) |
| S (Zwischenschicht) | PLA | ca. 25,7 MPa, reines Schubversagen | ResearchGate 366636186 |
| Grenzfläche | PLA | 33,75 MPa, 22,5 % unter Vollmaterial | Zusammenfassung, Quelle nicht geöffnet |
| E, ν isotrop | ABS | 2400 MPa, ν = 0,37, Fließspannung 26,84 MPa | ScienceDirect S1359836816309052 |
| Druckfestigkeit | ABS | 80 bis 90 % des Spritzgusswerts; axial größer als quer | Zusammenfassung |
| Zwischenschichtschub | PA12 (FDM) | Fließen 27,7 MPa, Bruch über 32 MPa | PMC9572911 |
| Druckfestigkeit, G | PA12 (Vollmaterial) | 49 bis 53 MPa; G = 0,50 bis 0,52 GPa | AZoM (nicht FDM) |

Nicht gefunden: ASA, PETG (Druck, Schub), PA-CF (G13, Xc, Zc), vollständige orthotrope Sätze für ABS und Nylon.
Für PLA nennen die Zusammenfassungen eine Arbeit mit allen drei Schubebenen (ScienceDirect S026382312400243X);
die Tabelle mit G12/G13/E3 ist nicht gelesen.

**Folgerung.** Für G13, S, Xc, Zc gibt es für die meisten Materialien keine belegten Werte. Ein generisches Profil
wäre dort eine Annahme [A] und trüge Datenqualität 1. Ein Weg ohne Quelle wäre z. B. Xc = Xt, Zc = Zt
(sichere Seite), ν = 0,36, G13 aus E1 und ν mit großer Streuung. Das ist ein Vorschlag, noch nicht entschieden.

## Nachtrag 10.11.2026: Volltext-Recherche (drei Teilaufträge)

Gelesen = PDF oder Seite im Volltext; Tabellen waren teils im Layout verschoben, dort ist die Spaltenzuordnung
unsicher. Nicht zugänglich (403, Paywall, Server): Bavapuram-Thesis, ASA-Arbeit NTU, PETG-Arbeit UTS,
Polimerek 2025, MDPI Crystals 11/995, Applied Sciences 12/6812, Stratasys-Datenblätter ASA und Nylon 12CF.

### Belegte Werte (Volltext)

| Material | Wert | Verfahren / Druck | Quelle |
| --- | --- | --- | --- |
| PLA | E1 2669 / 2785, E2 2583 / 2649, E3 2208 / 2251 MPa; ν12 0,43; ν13 0,37 / 0,40; G12 919 / 924; G13 (G31) 844 / 868 MPa (Luftspalt 0 / −0,05 mm) | Zug in 3 Ebenen, Hill48; Ultimaker S5, 100 % Linienfüllung, Linienbreite 0,8 mm, Schicht 0,2 mm, 210 °C; Spaltenzuordnung unsicher | Li et al. 2024, Thin-Walled Struct. 199, 111800 (offene Kopie opus.lib.uts.edu.au) |
| PLA | Zugfestigkeit in Z-Ebene 8,7 (Luftspalt 0, 45 mm/s) bis 30,3 MPa (−0,05 mm, 15 mm/s); Schub S12 ca. 25,5, S31 ca. 22,1 MPa (unsicher) | wie oben | wie oben |
| ABS | ν 0,36 bis 0,38; E ca. 1910 bis 2050 MPa; G ca. 580 bis 770 MPa; Schubfestigkeit ca. 20 bis 29 MPa; Zugfestigkeit flach ca. 33, aufrecht ca. 30 MPa | ASTM D638 Typ IV, D5379 (Iosipescu), DIC; Ultimaker 2, Schicht 0,1 mm, 100 % Füllung | Cantrell et al., Univ. Florida (web.mae.ufl.edu/rapidpro) |
| PA12 | Zwischenschichtschub Fließen 27,7 ± 1,5 MPa, Bruch über 32 MPa; kein Schubmodul | Iosipescu nach D5379 (nicht normkonform); Raise3D Pro3, Schicht 0,4 mm | PMC9572911 |
| PPS (Methodenreferenz) | E in Ebene 1,48, in Baurichtung 1,60 GPa; ν 0,39 bis 0,40; G_LT 0,67, G_TT 0,52 GPa; Zug 30,8 (Ebene) / 15,4 MPa (Baurichtung) | ISO 527-2, 10°-Off-Axis (D3039) | PMC7957491 |

Wichtig: ABS-Schubmodul und Schubfestigkeit schwanken bis 33 % mit Raster und Baurichtung, obwohl E und ν
kaum variieren. **Zugwerte sagen den Schub nicht voraus.** Der Schubmodul der ABS-Proben liegt nur bei
flacher Lage nahe E/(2(1+ν)); die Formel ist also keine verlässliche Ableitung.

### Industriepraxis (Stratasys-Weißbuch und FAA/NIAR-Bericht im Volltext, sonst gekennzeichnet)

- **Richtungen:** XY (flach), XZ (hochkant), ZX (aufrecht). ZX gilt als schwächster Fall und wird bewusst
  als Worst Case gezeigt. Üblich sind zwei bis drei Orientierungen (FAA/NIAR DOT/FAA/TC-24/17, ULTEM 9085).
- **Normen:** Zug ASTM D638 Typ I, Druck ASTM D695 (modifiziert), Biegung D790, Schub ASTM D5379 (Iosipescu).
  Bei ULTEM 9085 konnte Schub nur an XY-Proben mit ±45°-Raster verwertet werden; für XZ und ZX gab es keine
  verwertbaren Schubwerte. Druckfestigkeit wird oft nicht angegeben, weil die Proben knicken; gemeldet werden
  Fließgrenze (0,2-%-Offset) und Modul. Datenblätter (Stratasys ULTEM 9085) enthalten kein G13.
- **Statistik:** Qualifizierung nach CMH-17 (mindestens drei Chargen, mehrere Maschinen); mehrere Proben aus einem
  Druckjob verfälschen die Auswertung. A-/B-Basis-Werte für übliche FDM-Filamente: nicht gefunden.
- **Z-Abminderung (Verhältnis Z zu XY):** Gelesene Quellen liegen bei etwa 0,5 bis 0,9. ULTEM 9085 (Datenblatt,
  aus den Werten gerechnet): Festigkeit ZX/XZ 0,59 bis 0,75, Modul 0,86 bis 0,96. ORNL (Duty et al.): Bindung in Z
  10 bis 25 % schwächer; ABS (MakerBot) ca. 50 % schwächer, Modul ca. 22 % niedriger. Ein einzelner Pauschalwert
  ist nicht gestützt (material-, düsen- und prozessabhängig).
- **Gefüllte Typen:** Stratasys-Weißbuch: Bei Nylon-CF10 steigt die Streckgrenze in XY mit unidirektionalem
  Toolpath um 94 %, das Modul um 152 %; solche XY-Werte nicht auf das Bauteil übertragen. [Volltext]
- **Software:** Keine Dokumentation gefunden, wie Ansys, Autodesk, Digimat, nTop oder Simulia Z-Festigkeit und G13
  bei FDM behandeln (Digimat, nTop, Simulia nicht gesucht). Nur Suchtext: Hexagon MSC Apex erlaubt für FFF eine
  niedrigere Spannungsgrenze in Baurichtung über einen skalierbaren Wert (nicht verifiziert).

### Folgerung für die generischen Profile

Belegt sind nur PLA (ein Set, Sonderfall 100 % Linienfüllung), ABS (Schub und ν) und ein PA12-Wert. Für PETG, ASA,
PA-CF fehlen G13, S, Xc, Zc ganz. Praxis der Hersteller: mehrere Richtungen messen, Z als Worst Case zeigen,
Druck selten angeben. Ein Klassenwert muss deshalb als Annahme gekennzeichnet werden und die Streuung groß
ansetzen; er ersetzt keine eigene Messung (Schubproben nach D5379 oder Zug-Off-Axis).
