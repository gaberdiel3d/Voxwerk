# Vorschlag: Material nur aus Datenblattwerten (Datenblatt-Modus)

Stand 11.11.2026. Nutzerwunsch: Im Programm sollen nur die Werte stehen, die ein Filament-Datenblatt
nennt (Liste unten). Die Druckausrichtung bleibt. Dies ist ein Vorschlag; er ändert Profilformat und
Konzept und wird erst nach Freigabe gebaut.

## 1. Die Eingaben (zwölf Werte laut Nutzer-Bild)

| Wert | Richtung | Geht in die Rechnung ein? |
| --- | --- | --- |
| Zug-E-Modul | XY, Z | **ja**: E1 (= E2) und E3 |
| Zugfestigkeit | XY, Z | **ja**: Xt und Zt |
| Bruchdehnung | XY, Z | nein (gespeichert, Hinweis bei Sprödigkeit denkbar) |
| Biegemodul | XY, Z | nein (Plausibilitätsprüfung gegen den Zug-E-Modul denkbar) |
| Biegefestigkeit | XY, Z | nein: Sie folgt aus der Prüfmechanik, nicht aus Druck- oder Schubfestigkeit |
| Charpy gekerbt | XY | nein |
| Charpy ungekerbt | XY, Z | nein |

Dazu kommt die **Dichte** (steht nicht im Bild, wird aber für absolute Massen und die Zielmasse
gebraucht; bei reiner Prozentvorgabe nicht).

Ehrlich gesagt gehen also **vier** der zwölf Werte in die Rechnung ein. Die übrigen acht sind
Information.

## 2. Was daraus abgeleitet wird

Die sechs Werte, die kein Datenblatt nennt, sind **interne Programmkonstanten** (CLAUDE.md erlaubt
das, wenn sie im Konzept und im Bericht stehen). Regeln wie in `material/schaetzung.py`:

- ν12 = ν13 nach dem Modul (0,40 unter 1500 MPa, sonst 0,35; DuPont; darüber Meldung).
- G13 nach Huber aus E1, E3, ν13 (Scapin et al. 2021, Gl. 3).
- Xc = Xt, Zc = Zt (Annahme, nicht als konservativ belegt).
- S = 0,5 · Zt (Ticona, Spritzguss; für Z gedruckter Teile Annahme).
- Streuung Zt 30 %, S 40 %, G13 40 % (angesetzt).

Der Bericht nennt sie als angenommen und sagt: Entwurfsrechnung, kein messtechnisch abgesicherter
Festigkeitsnachweis.

## 3. Was sich nicht ändert

- Druckkoordinatensystem, Drehen des Modells, Druckausrichtung, M7: unverändert.
- Transversal isotropes Modell (E1 = E2) und die Maximalspannungs-Moden aus Xt, Xc, Zt, Zc, S.
- Die XY- und Z-Werte des Bildes entsprechen genau den beiden Richtungen des Modells (XY = Schichtebene,
  Z = Baurichtung).

## 4. Was sich ändert

- **Profil:** Pflichtfelder werden Dichte, E1, E3, Xt, Zt. Die zwölf Datenblattwerte stehen als
  optionale Felder dabei. G13, Xc, Zc, S, ν12, ν13 sind keine Eingaben mehr, sondern berechnet; wer
  sie gemessen hat, kann sie im Expertenfeld des Profils überschreiben.
- **Dialog:** nur die Datenblattfelder; "Fehlende ansetzen" und die Klassenwahl entfallen (die
  Schätzung läuft immer). Fehlt ein Z-Wert im Datenblatt: Meldung, kein stiller Wert; optional ein
  ausdrücklich gewähltes Z/XY-Verhältnis aus einer Klasse (PLA, PETG, ABS, ASA, Nylon).
- **Generische Profile** (PLA, PETG, ABS, ASA, Nylon) tragen die Mediane aller zwölf Werte der
  Datenbank, nicht nur E1, Xt, Dichte.
- **Bericht:** eine feste Zeile zu den angenommenen Werten.
- **Migration:** bestehende Profile bleiben lesbar (die sechs Werte stehen dort schon).

## 5. Offene Fragen an den Nutzer

1. Dichte als Pflichtfeld beibehalten (ja, wenn Gramm ausgegeben werden)?
2. Biegemodul und Biegefestigkeit: nur anzeigen, oder eine Warnung ausgeben, wenn der Biegemodul
   stark vom Zug-E-Modul abweicht (Hinweis auf eine unzuverlässige Datenzeile)?
3. Bruchdehnung in Z: ein sehr kleiner Wert zeigt ein sprödes Zwischenschichtverhalten. Soll das
   Programm dazu einen Hinweis geben (keine Rechenwirkung)?
4. Messwerte (G13, Xc, S aus eigenen Proben) nur im Expertenfeld erlauben, oder ganz streichen?

## 6. Aufwand und Tests (vor dem Bau)

Tests zuerst: Profil mit nur den Datenblattwerten rechnet und liefert genau die Schätzung;
Datenblattwerte werden gespeichert und gelesen; fehlender Z-Wert gibt klare Meldung; Rundlauf alter
Profile. Aufwand nicht gemessen; kleiner als der letzte Umbau des Dialogs, weil `material/schaetzung.py`
schon steht.
