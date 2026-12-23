# Resonanzfrequenzen des Bauteils (22.12.2026)

Stand: **freigegeben und gebaut (22.12.2026).** Die Regel steht in `docs/konzept.md` (Abschnitt „Nachweis“), Messwerte in
`docs/arbeitsstand.md`. Die erste Fassung verlangte eine Motordrehzahl und urteilte mit 20 % Abstand. Beides ist auf Wunsch
des Nutzers entfallen: Die Resonanzfrequenz gehört zum Bauteil, nicht zum Motor.

## Worum es geht

Jedes Bauteil hat Frequenzen, in denen es von selbst schwingt. Regt etwas genau dort an, kann es sich aufschaukeln. Das
Programm berechnet diese Frequenzen und zeigt, wie sich das Bauteil dabei bewegt. Bewerten muss sie der Nutzer.

## Bedienung

- Reiter Rechnen, „Prüfungen“: Haken **Resonanzfrequenzen berechnen** mit Anzahl (6 vorbelegt, 1 bis 20). Voreinstellung aus,
  nur mit dem Nachweis am fertigen Netz wählbar.
- Ergebnis: Ansicht **Resonanzfrequenzen** mit Liste (Hz, Massenanteil in x, y, z). Eine Zeile anklicken, und das Bauteil bewegt
  sich in dieser Form; anhalten und Ausschlag einstellen geht daneben. Farben nur im Vergleich, keine Millimeter.
- Bericht: dieselbe Liste. Kurzbericht: die niedrigste Frequenz.
- Kommandozeile: `--resonanzfrequenzen N`; im Projekt `resonanzfrequenzen: N` bei den Optimierungsvorgaben.

## So machen es andere

Fusion, SOLIDWORKS, Ansys, SimScale und Inspire rechnen Frequenzen als eigene Untersuchung ohne Drehzahl und zeigen Liste,
Schwingform und meist den Massenanteil. Voreingestellt sind 5 (SOLIDWORKS) oder 6 (Ansys) Frequenzen. Ausschlag und Dämpfung sind dort
eine zweite Untersuchung mit eigenen Messwerten.

## Nicht enthalten

Höhe des Ausschlags und Dämpfung (Werte aus eigenen Tests nötig), Optimierung auf eine Frequenz, frei fliegendes Bauteil
ohne Lager, Versteifung durch Vorspannung oder Fliehkraft, Drehträgheit der Punktmasse. Später dazugekommen (Konzept):
starre Verbindung der Flächen durch das angeschraubte Teil und „alle bis zu einer Frequenz“.
