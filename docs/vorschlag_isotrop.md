# Vorschlag: Isotroper Modus (15.11.2026)

Stand: Vorschlag, noch nicht gebaut. Er ändert das Konzept (neuer Modus neben FDM) und braucht deshalb die
Freigabe des Nutzers, bevor Stufe 1 beginnt. Ausgangslage und frühere Fragen: `docs/v2.md`, Punkt 1.

## Entscheidungen des Nutzers (15.11.2026)

1. **Isotroper Modus = Nicht-FDM-Modus.** Alles, was FDM betrifft, entfällt: Druckrichtung und Bettfläche,
   Überhang- und Brückenfilter, Brückenprüfung am Netz, Mindestgröße über Wandzahl und Wandbreite,
   Maschineneinstellungen. Markiert werden nur Kräfte, Lager und geschützte Zonen; das Bauteil bekommt ein Material.
2. **Festigkeit: von Mises**, ein Kennwert (Streckgrenze), als neues Kriterium.
3. ~~Kleinste Strukturgröße: ein Feld, Mindestmaß in mm~~ **Überholt (15.11.2026):** Mindestdicke gibt es im isotropen
   Modus nicht („gehört zum Drucken“). Der Filter rechnet nur mit der Rechenuntergrenze von 3 Voxelkanten, in allen
   drei Achsen gleich.

## Entwurf

**Konfiguration.** Neues Feld `modus: fdm | isotrop` (Standard gibt es nicht, `fdm` muss bei alten Dateien erhalten
bleiben: fehlt das Feld, gilt `fdm`, weil alle bestehenden Dateien es nicht kennen -- das ist eine Rückwärts-
verträglichkeit, kein stiller Standardwert für neue Eingaben; der Vorschlag ist, die Version auf 2 zu heben und
`modus` dort zu verlangen). Im Modus `isotrop` ist der Abschnitt `druck` **verboten** (klare Fehlermeldung statt
Ignorieren); ein Abschnitt für Mindestmaße entfällt (siehe Entscheidung 3).

**Material.** Isotropes Profil: E, ν, Dichte, Streckgrenze `Re_MPa`, Sicherheitsfaktor. Die Steifigkeit geht über den
vorhandenen transversal isotropen Kern (E3 = E1, ν13 = ν12, G13 = E / (2 (1 + ν))), getestet in
`tests/test_material_orthotrop.py`. Die Festigkeit braucht ein neues Profilfeld, weil `Festigkeiten` fünf FDM-Moden
verlangt.

**Lage.** Keine Drehung: Die Bettfläche entfällt, das Druckkoordinatensystem ist das Modellsystem
(`Druckkoordinatensystem` mit Einheitsdrehung). Die Konvention „z = Druckrichtung“ bleibt intern, hat im
isotropen Modus aber keine Bedeutung.

**Filter.** Isotroper Kegelfilter: R_xy = R_z = d_min / 0,59 (gleiche Herleitung wie in `docs/konzept.md`, gleiche
Rechenuntergrenze 3 Voxelkanten mit Hinweis). Kein Überhangfilter, keine Brückenprüfung.

**Festigkeit.** von Mises je Element, aggregiert wie in `strength/bedingung.py`; Gradiententest vorab. Ohne dieses
Kriterium läuft der Modus zuerst nur mit kleinster Nachgiebigkeit bei Zielmasse (das gibt es schon).

## Stufen (je ein Auftrag, Tests zuerst)

| Stufe | Inhalt | Prüfung |
|---|---|---|
| 1 | Konfiguration `modus`, isotropes Profil, Aufbau ohne Druckteile, isotroper Filter; Lauf mit Nachgiebigkeit | Kragbalken gegen Handrechnung; isotroper Würfel; Lauf ohne Brücken- und Überhangzeit |
| 2 | von Mises als Festigkeitsbedingung | Index bei einachsigem Zug = σ/Re; Gradiententest; Vergleich CalculiX |
| 3 | Oberfläche: Modusschalter, FDM-Felder ausblenden, Materialeingabe | Ansicht und Projektdatei (.sopt) speichern den Modus |
| 4 | Zeitmessung gegen den FDM-Lauf desselben Bauteils | Vorher-Nachher-Zahlen im Arbeitsstand |

## Offen

- Version 2 des Konfigurationsformats ja oder nein (siehe oben)?
- Bibliothek: eigene Rubrik für isotrope Materialien oder dieselbe Liste mit Kennzeichnung?
- Das Laufzeitversprechen („viel schneller“) ist **nicht gemessen**; Stufe 4 prüft es.
