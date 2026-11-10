# Materialien und Profile

Stand 10.11.2026. Hier stehen die Materialien, die als Standardauswahl ins Programm sollen, und wie ihre
Werte in Materialprofile übergehen. Belege und Quellen aus der Recherche stehen getrennt in
`docs/materialwerte_recherche.md`. Das Profilformat ändert sich erst nach Freigabe (CLAUDE.md: Konzept nicht
eigenmächtig ändern).

## 1. Ausgangstabelle des Nutzers

Quelle: „Filament Tabelle v1" (Nutzer, 10.11.2026), Referenz `https://filamentdb.app/` und
`https://github.com/bossman-lab/filamentdb`. Werte stammen aus Datenblättern der Hersteller (Bambu Lab,
Polymaker, Prusa); Prüfbedingungen der Hersteller sind nicht einheitlich. Die Tabelle hat weitere Spalten
(Bruchdehnung, Biegemodul und -festigkeit, Kerbschlag- und Schlagzähigkeit jeweils XY und Z), die das Programm
heute nicht braucht. Auszug der verwendeten Spalten, Verhältnisse gerechnet:

| Kategorie | Filament | Dichte g/cm� | E XY | E Z | E Z/XY | Zug XY | Zug Z | Zug Z/XY |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ABS | Bambu ABS | 1.050 | 2200 | 1960 | 0.89 | 33.0 | 28.0 | 0.85 |
| ABS | Polymaker ABS | 1.040 | 2246.6 | 2080.9 | 0.93 | 33.4 | 29.7 | 0.89 |
| ASA | Bambu ASA | 1.050 | 2450 | 2120 | 0.87 | 37.0 | 31.0 | 0.84 |
| ASA | Polymaker ASA | 1.130 | 2379 | 1965 | 0.83 | 43.8 | 32.0 | 0.73 |
| ASA | Prusament ASA | 1.070 | 1700 | 1600 | 0.94 | 45.0 | 42.0 | 0.93 |
| HT-PLA | Polymaker HT-PLA | 1.287 | 2945.75 | 2596.43 | 0.88 | 42.86 | 20.83 | 0.49 |
| PA-CF | Bambu PA6-CF | 1.090 | 4430 | 2170 | 0.49 | 102 | 48 | 0.47 |
| PA-CF | Bambu PAHT-CF | 1.060 | 3860 | 2180 | 0.56 | 92 | 47 | 0.51 |
| PA-CF | Polymaker Fiberon PA12-CF10 | 1.060 | 3311 | 1610 | 0.49 | 77.4 | 52 | 0.67 |
| PA-CF | Polymaker Fiberon PA6-CF20 | 1.370 | 8636.2 | 3286 | 0.38 | 110 | 54 | 0.49 |
| PA-CF | Polymaker Fiberon PA612-CF15 | 1.300 | 5136.7 | 2765.4 | 0.54 | 91.4 | 43.9 | 0.48 |
| PA-CF | Prusament PA11 Carbon Fiber | 1.110 | 3300 | 2500 | 0.76 | 49 | 42 | 0.86 |
| PA-GF | Bambu PA6-GF | 1.140 | 2850 | 1950 | 0.68 | 75 | 27 | 0.36 |
| PC | Prusament PC Blend | 1.220 | 2000 | 1900 | 0.95 | 63 | 63 | 1.00 |
| PC-CF | Prusament PC Blend Carbon Fiber | 1.220 | 3200 | 2600 | 0.81 | 70 | 64 | 0.91 |
| PET-CF | Polymaker Fiberon PET-CF17 | 1.340 | 5481 | 3568.8 | 0.65 | 65.9 | 27.9 | 0.42 |
| PETG | Bambu PETG Basic | 1.250 | 2780 | 2550 | 0.92 | 51 | 35 | 0.69 |
| PETG | Polymaker PETG | 1.300 | 1472.23 | 1202.05 | 0.82 | 47.56 | 18.57 | 0.39 |
| PLA Matte | Bambu PLA Matte | 1.310 | 1960 | 1670 | 0.85 | 30 | 22 | 0.73 |
| PLA Matte | Polymaker PolyTerra PLA | 1.310 | 1882 | 1869.7 | 0.99 | 20.9 | 18 | 0.86 |
| PLA Standard | Bambu PLA Basic | 1.240 | 2580 | 2060 | 0.80 | 35 | 31 | 0.89 |
| PLA Standard | Polymaker PolyLite PLA | 1.205 | 2636 | � | � | 46.6 | 43.5 | 0.93 |
| PLA Standard | Prusament PLA | 1.240 | 2400 | 2300 | 0.96 | 59.51 | 51 | 0.86 |
| PLA Tough | Bambu PLA Tough+ | 1.210 | 1860 | 1920 | 1.03 | 34.9 | 20.9 | 0.60 |
| PLA Tough | Polymaker PLA Pro | 1.237 | 2531.08 | 2265.58 | 0.90 | 39.93 | 25.39 | 0.64 |
| PPA-CF | Bambu PPA-CF | 1.250 | 11800 | 4300 | 0.36 | 168 | 57 | 0.34 |

Korrektur: Polymaker PLA Pro hat Bruchdehnung Z 3,05 % (in der Tabelle als „03.05" geschrieben). Bei Polymaker
PolyLite PLA fehlen E Z und Zug Z; dort lässt sich kein Profil mit Z-Werten bilden.

## 2. Was in ein Profil gehört und woher es kommt

Profilfelder (Beispiel `pla_basic.yaml`):

| Profilfeld | Bedeutung | Quelle in der Tabelle |
| --- | --- | --- |
| E1_MPa (= E2) | Steifigkeit in der Schichtebene | Young's modulus X-Y |
| E3_MPa | Steifigkeit quer zu den Schichten | Young's modulus Z |
| Xt_MPa | Zug in der Schichtebene | Tensile strength X-Y |
| Zt_MPa | Zug quer zu den Schichten | Tensile strength Z |
| dichte_t_mm3 | Dichte, g/cm³ × 1e-9 | Dichte |
| nu12, nu13 | Querkontraktion | **fehlt** |
| G13_MPa | Schubmodul zwischen den Schichten | **fehlt** |
| Xc_MPa, Zc_MPa | Druckfestigkeit in Ebene und quer | **fehlt** |
| S_MPa | Zwischenschichtschub | **fehlt** |
| streuung | ± Anteil für niedrigen und hohen Wert | **fehlt** |
| sicherheitsfaktor | Entscheidung des Nutzers (Voreinstellung 2,0) | – |
| datenqualitaet, probenprofil | Herkunft, im Bericht | – |

## 3. Geplantes Verfahren für fehlende Werte (Vorschlag, nicht gebaut)

Der Nutzer will **generische Profile je Materialklasse** (PLA, PETG, ABS, ASA, Nylon, CF-Typen), aus denen ein
Wert genommen wird, wenn er im Profil eines Filaments fehlt (10.11.2026). Vorschlag zur Rangfolge:

1. eigene Messung des Nutzers (Probenprofil),
2. Datenblattwert des Filaments (Tabelle oben),
3. Wert des Klassenprofils, im Profil und im Bericht als „aus Klassenprofil, nicht gemessen" gekennzeichnet.

Keine stillen Standardwerte (CLAUDE.md): Ein Wert aus dem Klassenprofil steht sichtbar im Profil mit der Angabe
seiner Herkunft und löst einen Hinweis im Bericht aus. Eine Änderung am Profilformat (Herkunftsfeld je Wert,
Klassenverweis) ist Konzeptänderung und liegt dem Nutzer vor dem Bau zur Freigabe vor.

## 4. Offene Punkte

- **CF-Typen:** Die Ebene ist dort vermutlich nicht isotrop (E1 ≠ E2, gemessen z. B. E90°/E0° = 0,30 bei PAHT-CF15,
  siehe Recherche). Das Modell nimmt E1 = E2 an. Ob ein orthotropes Modell nötig ist, ist offen und eine
  Konzeptfrage. Auch die Tabelle nennt nur „X-Y".
- **Z-Verhältnisse:** Bei PLA/PETG/ABS/ASA liegen E Z/XY etwa bei 0,8 bis 1,0, bei Carbonfaser-Typen bei 0,34 bis 0,5
  (Tabelle oben).
- **Vergleichbarkeit:** Werte verschiedener Hersteller stammen aus verschiedenen Prüfaufbauten; sie sind nicht gegeneinander
  messbar. Alle Profile aus dieser Tabelle hätten Datenqualität 1.
- **Fehlende Werte der Tabelle:** PolyLite PLA (Z), mehrere Polymaker-Spalten für Biegung Z und Schlagzähigkeit.
- **Welche Materialien sind Standard?** Alle 26 Zeilen oder eine Auswahl? Offen.
- **Wo liegen die Profile?** Mitgelieferte Profile in `src/strukturoptimierer/` (`mitgelieferte_profile()`); die
  Tabelle selbst (TSV) sollte zur Nachprüfbarkeit im Projekt liegen (Entscheidung steht aus).
