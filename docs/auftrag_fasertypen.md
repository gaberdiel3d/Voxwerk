# Auftrag: Materialwerte für Faserwerkstoffe (CF/GF) im Strukturoptimierer

Stand 10.11.2026. Dieses Dokument ist die gemeinsame Ausgangslage für eine Zweitmeinung. Es enthält
Fakten, Zahlen und Optionen. Eine Empfehlung steht bewusst nicht darin.

## Das Programm

3D-Topologieoptimierung (SIMP) für FDM-Bauteile, Python. Das Material wird als **transversal isotrop**
um die Druckrichtung z modelliert (Schichtebene xy isotrop, E1 = E2). Ein Materialprofil hat elf Zahlen:

- Steifigkeit: E1, E3 (Z), ν12, ν13, G13
- Festigkeit: Xt, Xc (Ebene, Zug und Druck), Zt, Zc (quer zu den Schichten), S (Zwischenschichtschub)
- dazu Dichte, Sicherheitsfaktor, Streuung (Zt, S, G13), Datenqualität 1–3, Freitext zur Herkunft

Der Festigkeitsnachweis nutzt fünf Moden aus Xt, Xc, Zt, Zc, S (Maximalspannung). Die Rechnung ist ein
Entwurf; eine zweite Stufe weist am Netz nach.

## Was technische Datenblätter nennen

Typisch nur fünf der elf Zahlen: **Dichte, E1, E3, Xt, Zt** (und oft nur *einen* Modul und *eine*
Zugfestigkeit, ohne Richtung). Es fehlen **ν12, ν13, G13, Xc, Zc, S**. Weder die Datenblätter noch die
Slicer-Profile (OrcaSlicer gelesen: nur Druckparameter) nennen sie. G13 steckt in keiner Kombination der
anderen Konstanten; `G = E/(2(1+ν))` gilt nur isotrop.

## Was schon gebaut ist (Klassen PLA, PETG, ABS, ASA, Nylon)

Klassen PLA, PETG, ABS, ASA, Nylon mit Rückfallwerten:

- E3 und Zt aus Z/XY-Verhältnissen der Klasse, wenn das Datenblatt nur einen Wert nennt. Quelle:
  filamentdb.app (531 Filamente, nur Herstellerdatenblatt-Werte, ohne Norm und Datum je Eintrag; 103 Einträge
  nennen Modul und Zugfestigkeit in XY und Z). Modul: Median. Festigkeit: 25-%-Wert.
- ν12 = ν13 je Klasse 0,35 bis 0,39 (angesetzt, nicht gemessen).
- G13 = E3 / (2 (1 + ν13)) (isotrope Schätzung, Streuung 30–40 %).
- Xc = Xt, Zc = Zt (kein Druckbonus), S = 0,6 · Zt.
- Fünf generische Profile (Name = Klassenname), Dichte, E1, Xt = Median der Klasseneinträge.

Begründung der Ansätze für diese Klassen: gedruckte Druckproben erreichen in Studien teils weniger
als die Zugfestigkeit (Knicken), Schubwerte streuen stark; die Ansätze sind vorsichtig, aber **nicht
nachweisbar konservativ**. Stichproben je Klasse: PLA n = 34, PETG 12, ABS 4, ASA 4, Nylon nur 1–2 (Annahme).

## Das offene Problem: Faserwerkstoffe

Der Nutzer will Fasertypen (CF/GF) als Grundmaterialien im Programm haben, aber **keine** generischen
Profile dafür („Fasern unterscheiden sich stark"). Eine frühere Klasse „PET-CF" beruht auf **einem**
Datensatz (Polymaker Fiberon PET-CF17: E1 5481, E3 3569, Xt 65,9, Zt 27,9 MPa, Dichte 1,34).

### Z/XY-Verhältnisse aus der Datenbank, CF und GF getrennt (Spalten: min / Median / max)

"Einträge" sind alle Filamente der Gruppe; "n" die Zahl, die den jeweiligen Wert in XY **und** Z nennt.

| Matrix + Faser | Einträge | n (Modul) | Modul Z/XY | n (Zug) | Zugfestigkeit Z/XY |
| --- | --- | --- | --- | --- | --- |
| PET-CF | 7 | 4 | 0,46 / 0,59 / 0,65 | 6 | 0,27 / 0,45 / 0,48 |
| PA6-CF | 8 | 2 | 0,44 / 0,46 / 0,49 | 3 | 0,22 / 0,47 / 0,49 |
| PA12-CF | 8 | 2 | 0,55 / 0,56 / 0,56 | 2 | 0,51 / 0,59 / 0,67 |
| PLA-CF | 10 | 3 | 0,67 / 0,73 / 0,77 | 4 | 0,44 / 0,54 / 0,68 |
| PETG-CF | 12 | 2 | 0,54 / 0,63 / 0,71 | 3 | 0,69 / 0,75 / 0,83 |
| ASA-CF | 6 | 3 | 0,53 / 0,55 / 0,57 | 4 | 0,57 / 0,67 / 0,88 |
| PPA-CF | 5 | 3 | 0,36 / 0,47 / 0,52 | 3 | 0,34 / 0,53 / 0,55 |
| ABS-GF | 7 | 2 | 0,71 / 0,73 / 0,76 | 2 | 0,63 / 0,72 / 0,81 |
| PA6-GF | 6 | 2 | 0,63 / 0,66 / 0,68 | 2 | 0,36 / 0,56 / 0,76 |
| PET-GF | 3 | 2 | 0,81 / 0,82 / 0,83 | 2 | 0,54 / 0,67 / 0,80 |

Gruppen mit weniger als zwei Einträgen (PETG-GF, PLA-GF) und PPS-Typen sind nicht aufgeführt. Die
Zuordnung zu CF oder GF stammt aus Stichwörtern im Namen und in der Variante (carbon, -CF, glass, -GF),
nicht aus einer geprüften Angabe. Auch getrennt gibt es kaum eine Gruppe mit mehr als drei bis vier Einträgen.
CF und GF unterscheiden sich deutlich (PA6: Modul 0,46 mit CF, 0,66 mit GF; PET: 0,59 gegen 0,82). Bei
PLA, PETG, ABS und ASA liegt Modul Z/XY meist bei 0,8–0,9.

### Was die Recherche (Details: `docs/materialwerte_recherche.md`) zu Fasern gefunden hat

- Industrie prüft XY/XZ/ZX nach ASTM D638 (Zug), D695 (Druck), D790 (Biegung), D5379 (Schub); ZX ist der
  schlechteste Fall. Es wurden **keine veröffentlichten Abminderungs- oder Sicherheitsfaktoren für AM** gefunden.
- Zugwerte sagen den Schub nicht voraus (bei ABS streut der Schub bis 33 %).
- Bei PAHT-CF15 ist E2/E1 = 0,30 in der Ebene (die Ebene ist **nicht** isotrop); E3/E1 etwa 0,5–0,6.
- Der Zwischenschichtschub steigt durch Fasern nicht (Matrix und Schichthaftung bestimmen ihn).
- Druck in Z liegt bei PLA und ABS nicht unter dem Zugwert (Baker et al.).
- FE-Praxis für Kurzfasern: Mori-Tanaka mit Orientierungstensor aus dem Druckpfad.
- Nicht belegt: Ob „XY" im Datenblatt entlang der Fasern gemeint ist (obere Grenze) oder ein Ebenenmittel.

## Optionen für die fehlenden Werte (ν12, ν13, G13, Xc, Zc, S) bei Fasertypen

- **A. Keine Faserklasse.** Datenblattwerte (Dichte, E1, E3, Xt, Zt) werden übernommen; die sechs fehlenden
  Werte trägt der Nutzer selbst als bestätigte Annahmen ein. Profile dürfen Lücken haben; Rechnungen melden,
  was fehlt. Kein Rückfall auf Matrixklassen (PET-CF → PETG ist falsch, PET ≠ PETG).
- **B. Faserklassen je Matrix und Verstärkung** (z. B. PET-CF, PA6-CF, PA6-GF, PLA-CF, PPA-CF) mit eigenen
  Z/XY-Verhältnissen und Ansätzen: ν12/ν13 eigene Werte, G13 isotrop mit größerer Streuung, Zc = Zt,
  S = 0,6 · Zt, Xc = Xt als ausdrücklich bestätigte Arbeitsannahme (nicht „konservativ"), Hinweis im Bericht.
- **C. Eine neutrale Faserklasse** über alle CF/GF mit einem Satz Annahmen und großer Streuung.

Gemeinsam bei allen: Das Modell bleibt vorerst transversal isotrop (E1 = E2, Xt und Xc gelten in der ganzen
Schichtebene); „XY" wird als effektiver Ebenenwert gelesen; der Bericht sagt, dass Druck-, Schub- und
Querkontraktionswerte überwiegend angesetzt und das Ergebnis eine Entwurfsrechnung ohne messtechnisch
abgesicherten Festigkeitsnachweis ist.

## Fragen

1. **A, B oder C** (oder etwas anderes)? Begründung in zwei bis fünf Sätzen, bezogen auf die oben genannten
   Stichprobengrößen.
2. **Xc = Xt bei Fasern:** Ist das als Arbeitsannahme vertretbar, oder soll Xc bei Fasern leer bleiben oder
   kleiner angesetzt werden? Mit welcher belegbaren Quelle?
3. **G13 bei Fasern:** Isotrope Schätzung mit großer Streuung vertretbar, oder besser leer lassen?
4. **E1 = E2 beibehalten** (homogenisierte Ebene) oder jetzt schon ein orthotropes Modell vorbereiten? Was
   müsste dafür vorliegen?
5. **Was würdest du auf keinen Fall tun**, weil es Sicherheit vortäuscht?

## Hinweise zur Antwort

- Trenne **belegt** (mit Quelle) von **Annahme**. Keine erfundenen Zahlen oder Quellen.
- Keine Programmierung, keine Dateiänderungen; nur eine begründete Empfehlung.
- Kurz (höchstens eine Seite), auf Deutsch.
