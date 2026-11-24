# Fahrplan bis zum Ende von v1

**Stand 08.11.2026.** Das ist eine Arbeitsliste, kein Konzept. Verbindlich bleibt
`docs/konzept.md`; was hier steht und das Konzept ändert, wird dort erst nach
Vorschlag und Freigabe eingetragen. Der Nutzer streicht und sortiert um.
Reihenfolge nach Empfehlung; Abnahme je Punkt: Tests grün, Durchsicht in
`docs/arbeitsstand.md` (CLAUDE.md).

## 1. STEP-Ausgabe (beschlossen 08.11.2026)

Hintergrund: Offset-Bereiche und alle geschützten Bereiche kommen als exakte
CAD-Körper in die STEP-Datei zurück (gebaut, `docs/archiv/vorschlag_cad_offsetkoerper.md`).
STEP nur auf Wunsch (Export), STL vereinigt alles zu einem Körper.

| Nr | Punkt | Stand |
|---|---|---|
| 1.1 | **Stufe A:** Auflösung vor dem Export festlegen (Netzvereinfachung, Abfrage im Exportdialog, `--aufloesung`) | **erledigt 08.11.2026** (57 s statt 228 s, 65 MB statt 290 MB bei 0,8 mm) |
| 1.2 | **Stufe B:** Ebenen im Netz erkennen und als je eine exakte CAD-Fläche setzen (Zylinder: praktisch keine gefunden, nicht gebaut) | **erledigt 08.11.2026** (Nutzer wollte sie behalten; 161 Ebenen-Flächen am 0,8-mm-Ergebnis, Export 57 s) |
| 1.3 | Glättung einstellbar (heute fest: 10 Taubin-Schritte), Hinweis auf dünne Stege | **erledigt 09.11.2026** (0 bis 50 Schritte, Feld im Fenster, `experte.glaettungsschritte`) |
| 1.4 | Zonen, die das Bauteil anschneiden, und Offset-Quader aus der Oberfläche am echten Teil prüfen | **erledigt 09.11.2026** (an „Test 1“, kein Fehler) |
| 1.5 | Große STEP-Dateien im CAD des Nutzers (290 MB bei 0,8 mm) | Nutzer prüft |

## 2. Ansichten und Auswertung

| Nr | Punkt | Stand |
|---|---|---|
| 2.1 | Reine Originalansicht ohne Markierungen (Ansichten Entwurfsraum, Original, Ergebnis, Spannung; Optimierter Körper entfällt) | erledigt 09.11.2026 |
| 2.2 | **Spannungsbild** (von Mises in MPa, ohne Verformung) am Original und am optimierten Teil, gleiche Farbskala, umschaltbar | erledigt 09.11.2026 (Voxelwerte, Hinweise im Arbeitsstand) |

## 3. Entscheidungen des Nutzers

| Nr | Punkt | Stand |
|---|---|---|
| 3.1 | Mindestdicke-Prüfung am Netz: geschützte Bereiche eigene Zeile statt Mangel (5,47 % von 5,56 % der Schnittfläche am Beispielteil sind die 3-mm-Ringe) | **erledigt 09.11.2026** (Nutzer: ja; eigene Zeile „dünn, aber geschützt“, zählt nicht als Mangel) |
| 3.2 | Mindestgröße, Variante B: fünf Entscheidungen, einzeln mit Rückfrage | **erledigt** (Entscheidungen vom 03. und 04.11.2026; b1n ist im Produkt, `optimize/robust.py`, Abschnitt im Bericht). Der Eintrag stand hier fälschlich noch als offen. |

## 4. Kleinere Nachträge

- ~~Oberfläche: Wandfelder (Wandzahl, Wandbreite) einstellbar machen.~~ erledigt 09.11.2026 (P5).
- ~~Bericht: Abdeckung der Lager- und Kraftflächen ausweisen~~ erledigt 09.11.2026 (nur Anzeige).
- ~~Voxelschieber: Obergrenze aufheben mit Hinweis~~ erledigt 09.11.2026 (bis 2,0 mm).
- ~~Projekt zeigt das letzte Ergebnis beim Öffnen~~ erledigt 09.11.2026.
- ~~Einheiten: nicht übersetzte Texte in Prüfansicht und Lasten~~ erledigt 09.11.2026.
- ~~Druckausrichtung: Stützbedarf bei Support aus~~ erledigt 09.11.2026 (zählt nicht mehr).
- ~~**Eine Last auf mehrere Flächen oder Bohrungen zugleich**~~ erledigt 12.11.2026 (Nutzer: statisch nach Fläche verteilt, Knopf "Kraft mehrfach", am 16.11.2026 durch Strg+Klick ersetzt; die starre Kopplung ist v2).
- ~~**Mehrere Lastfälle sind der Normalfall**~~ geprüft 15.11.2026: Das Teilen von Matrix und Faktorisierung über die Lastfälle ist überall schon gebaut (`loese_mehrere`, `loese_tetraeder_mehrere`, Nachrechnung mit einer Faktorisierung, `_zustand` einmal je Auswertung); im Profil von `x_achse_lastarten` (60 Iterationen) gibt es keine Faktorisierung je Lastfall. Nichts mehr zu holen.
- Einmaliger, nicht erklärter Fehlschlag des Netznachweises bei 1 mm: nicht reproduzierbar; dabei ein anderer, reproduzierbarer Fehler gefunden und behoben (09.11.2026, Vergröberung öffnete das Netz).

## 4a. Projektdatei wie eine 3MF und Bibliotheken (Wunsch des Nutzers, 08.11.2026)

Eine Projektdatei (ZIP) mit eingebettetem Bauteil und eingebetteten Einstellungen (Material, Maschine,
Optimierung, mit den Namen ihrer Bibliothekseinträge), Bibliotheken für alle Projekte, Vergleich beim
Öffnen, jeder Lauf kopiert die benutzten Werte. **Seit 14.11.2026 stecken auch alle Läufe in der Datei**
(wie bei einer 3MF, Doppelklick öffnet das Projekt; früher lagen sie in `<Name>_ergebnisse` daneben). Vorschlag und Aufträge P1 bis P5:
`docs/archiv/vorschlag_projekt.md`. **P1 (Bibliotheken, Projektdatei `.sopt`, Kommandozeile) und P2 (Projekt im
Fenster: öffnen, speichern ohne Dialog, speichern unter, Schließen-Dialog, zuletzt geöffnet,
Läufe im Projekt) und P3 (Bibliotheken im Fenster, Wahl bei Abweichungen, Bauteil ersetzen) und P4 (Läufe mit Kopie der
Werte, Lauflisten, Archiv-Export) und P5 (Wandfelder im Fenster, Entwurf 2 x 0,45 mm) erledigt 08.11.2026**. Ersetzt die kleineren Nachträge zu Speichern,
Schließen-Dialog, zuletzt geöffnet, Druckerprofil speichern.

## 5. Abnahme vor v1

- **Mehrere Bauteile:** Fast alle Messungen stammen von einem Bauteil. Drei bis fünf
  verschiedene Teile durchlaufen lassen (Zonen, Lasten, Lagen).
- **Nachweis am Netz eichen:** Die Auswertevorschrift ist laut Bericht nicht
  geeicht; gegen eine unabhängige Rechnung (CalculiX) oder Messung.
- **Werkstoffwerte messen:** Kennwerte sind angesetzt, nicht gemessen. Zugproben aus
  dem eigenen Drucker liefert nur der Nutzer.

## 6. Aufräumen und Auslieferung

- `docs/arbeitsstand.md` und `docs/befunde.md` zusammenfassen.
- Lizenzen: übrige Fremd-DLLs von OCP gegen ihre Texte lesen (nur FreeImage und
  LibRaw sind gelesen), Lizenztexte beschaffen, Drittanbieterhinweise für den
  Installer, Anwaltsprüfung vor dem ersten Verkauf (`docs/stueckliste.md`).
- Installer und Auslieferung (in der Stückliste vorgesehen, noch nichts gebaut).

## 7. Nach v1

1. **Isotroper Modus** (Nutzer, 08.11.2026: am Ende von v1).
2. **Stufe C:** Freiform-NURBS-Flächen über dem Netz (wie bei Siemens NX); vorher
   mehrwöchige Machbarkeitsstudie, Schätzung nicht gemessen.
   Dazu (Nutzer, 09.11.2026): In den Einstellungen soll die **Art der Glättung** wählbar sein: keine Glättung, die heutige Glättung (Taubin-Schritte, in v1 einstellbar, 0 bis 50) und die Glättung wie in Siemens NX oder Solid Edge (NURBS-Flächen, Stufe C).
3. Mehrkern über das Matrix-Vektor-Produkt hinaus, float32 (verlangt eine
   Abweichung von „float64" in CLAUDE.md), nur nach Messung und Rückfrage.

4. **Adaptive Voxel** (Nutzer, 09.11.2026: nach v1). Die im Programm eingestellte Voxelgröße ist die
   Grundgröße; kleinere Zellen entstehen nur dort, wo sie nötig sind (dünne Wände, Lager, Lasten,
   geschützte Ringe). Anlass: Bei 2 x 0,45 mm Wand ist die Voxelkante auf 0,6 mm begrenzt
   (Drittelregel), das Teil „Test 1" hat dann 1,4 Mio. Elemente und braucht rund 23 GB Speicher.
   Das ist ein Umbau der Rechenkette (Octree mit hängenden Knoten, Filter, Mehrgitter, Mindestgröße,
   Gradiententests je Stufe) und ändert das Konzept; Aufwand nicht gemessen, vorher Machbarkeitsstudie.
   Übergangslösung bis dahin offen: Obergrenze des Voxelschiebers aufheben mit Hinweis (wartet auf Freigabe).

5. **Design und Darstellung des ganzen Programms** (Nutzer, 09.11.2026: nach Abschluss von v1). Anlass:
   Die Ansichten sind noch schlicht. Vorbilder des Nutzers: Siemens-NX-artige Bilder (Körper orange, Offset-Körper
   als durchsichtige Zylinder, Lastpfeile) und die Lasteingabe mit Zylinder, Pfeilen und Offset-Feld. Umgesetzt
   sind vorab nur zwei Punkte (siehe Arbeitsstand, „Darstellung"): schattierter Körper mit Kanten und
   Tiefenschattierung, Schutzzonen als Umrisse mit Längslinien. Offen: einheitliches Erscheinungsbild,
   Beschriftung am Körper, durchsichtige Zonenkörper, Messwerkzeug, Farben und Symbole.
6. **Knopf "kleinstmögliche Masse"** (Nutzer, 09.11.2026: nach v1). Vor dem Optimieren soll ein Knopf die
   kleinste Masse berechnen, die das Bauteil nach dem Optimieren erreichen könnte (untere Schranke der
   Gewichtsreduktion bei den gegebenen Lasten, Lagern, Zonen, Mindestdicke und Druckvorgaben). Offen vor dem
   Bau: Was „möglich" heißt (nur Steifigkeit? mit Festigkeitsgrenze G <= 1 und Sicherheitsfaktor?), ob die
   Zahl geschätzt (billig, grobes Gitter) oder gerechnet (ein Lauf mit freiem Volumenziel) wird, und wie sie
   im Fenster neben dem Zielwert steht. Zusammenhang: Der Speicherbegrenzer und die Hochrechnung der Laufzeit
   liefern ähnliche Vorabzahlen. Vor dem Bau eine Machbarkeitsstudie, Aufwand nicht gemessen.
   **Entschieden am 19.11.2026 (Nutzer): ein einziger Knopf, und zwar die Schnellanalyse** (Engine und
   Kommandozeile gebaut; Entwurf `docs/schnellanalyse_entwurf.md`). Sie beantwortet die Frage mit dem
   Maßstab Festigkeit (hält bis etwa X % Reduktion, Spanne Y bis Z); eine zweite Anzeige nur nach der
   Steifigkeit gibt es nicht, weil sie ohne Grenze für die Weichheit keinen Endpunkt hat. Offen: das
   Fenster (Knopf, Anzeige, Warnung vor dem Lauf), Sicherheitsfaktor, Drucklage, ein viertes Teil.
- Nachtrag 09.11.2026: Glättung in der Optimierungsbibliothek und Spannungsansicht am Tetraedernetz erledigt (siehe Arbeitsstand).
- Nachtrag 10.11.2026: Punkte nach v1 stehen jetzt in docs/v2.md; Verworfenes in docs/verworfen_und_nicht_gebaut.md.

## 8. Reihenfolge ab 16.11.2026 (Nutzer)

Der Nutzer hat die Reihenfolge bis zum Ende von v1 festgelegt:

1. **Nachweis am Netz schneller machen: nach v2 verschoben.** Stand und Messungen: `docs/arbeitsstand.md` (16.11.2026),
   Punkt in `docs/v2.md` Abschnitt 14. Eingebaut ist der Schalter „Spannung am Original“ (ec35b43); dazu kommt noch der Knopf, der die
   Rechnung nachträglich auslöst (siehe 1a).
   - **1a. Spannung am Original: zwei Wege, beide gebaut (16.11.2026).** (1) Beim Lauf zuschalten (Schalter). (2) Per Knopf direkt rechnen,
     vor oder nach der Optimierung, mit Rückfrage; die Ansicht „Spannung Original“ gibt es nur, wenn sie gerechnet ist. Ablage im
     Zwischenspeicher, nicht in der Projektdatei (offen, falls gewünscht).
2. **Abnahme vor v1** (Abschnitt 5): mehrere Bauteile, Nachweis eichen, Werkstoffwerte.
3. **Veröffentlichung** (`VEROEFFENTLICHUNG_Voxwerk.md`): Lizenz, Kopfzeilen, Drittanbieterhinweise, PySide6_Essentials, Installer,
   README, CONTRIBUTING, Profil-Quellen, Validierungsdokument, Markenprüfung.
4. **Aufräumen und Auslieferung** (Abschnitt 6).
5. **Kleine Reste** aus Stufe 3 (Modusfrage beim neuen Projekt, Wortwahl „gedruckt“, englische Combo-Einträge, Mindestgröße nur in XY
   im isotropen Modus, Messwerkzeug und Offset-Feld, Zweig `versuch/tetraeder` löschen). **Erledigt 22.11.2026:** Modusfrage beim neuen Projekt, Wortwahl, Auswahllisten in der Sprache, Messwerkzeug, Offset (stand schon), Zweig (14.11.); „Mindestgröße nur in XY“ war veraltet (im isotropen Modus gilt R_z = R_xy, und die Filter sind dort für den Nutzer unsichtbar).
6. **GUI-Überarbeitung** (Nutzer, 16.11.2026: zum Ende von v1; zuvor „nach v1“): moderneres Erscheinungsbild, siehe `docs/v2.md` Punkt 6 und
   Abschnitt 7 Punkt 5 oben.
7. **Bedienung verbessern** (Nutzer, 16.11.2026): die Steuerung im Programm und die Auswahl mehrerer Stellen für Kräfte, Torsion und die
   übrigen Lasten. Was genau sich ändern soll, legt der Nutzer vor dem Bau fest.
8. **Kraft-Liste überarbeiten -- zurückgestellt** (Nutzer, 23.11.2026: vor dem Ende von v1; am 24.11.2026 angesehen und "kann erst mal so bleiben"): Die Liste der Lager und Kräfte (Knopf "Liste", `ui/qt/lastendialog.py`) bleibt vorerst unverändert. Wenn sie wieder aufgegriffen wird, legt der Nutzer vor dem Bau fest, was sich ändern soll.