# Vorschlag: Knicken (22.12.2026)

Stand: **freigegeben und gebaut (22.12.2026).** Die gültige Regel steht im Konzept, Abschnitt „Nachweis“. Gebraucht werden nur Werte aus dem Datenblatt (Steifigkeit des Materialprofils).

## Worum es geht

Eine dünne Strebe unter Druck kann seitlich wegknicken, obwohl die Spannung noch weit unter der Festigkeit liegt. Die
Festigkeitsprüfung sieht das nicht. Neu ist je Lastfall ein **Knickfaktor**: Beim wievielfachen der angegebenen Last knickt das
Bauteil? 5 heißt: erst bei der fünffachen Last.

## Rechnung

Am Tetraedernetz des Nachweises: (K + λ K_σ) φ = 0. K_σ entsteht aus den Spannungen des Lastfalls, λ ist der Knickfaktor. Gesucht
ist der kleinste positive Wert; ein negativer gehört zur umgekehrten Last und wird nicht gezeigt (dafür gibt es „wirkt auch in
Gegenrichtung“). Lager, Federn und Löser wie im Nachweis, Verfahren wie bei den Resonanzfrequenzen.

## Bedienung

- Reiter Rechnen, „Prüfungen“: Haken **Knicken prüfen**, Voreinstellung aus, nur mit dem Nachweis.
- Ergebnis: Ansicht **Knicken** mit dem Faktor je Lastfall und der bewegten Knickform. Sie zeigt, *welche* Strebe ausweicht.
- Bericht: Faktor je Lastfall. Kurzbericht: der kleinste.

## Urteil (Empfehlung)

- unter 1: **beanstandet**, das Bauteil knickt unter der angegebenen Last.
- 1 bis 3: **Hinweis**, kein Mangel. Die Rechnung gilt für ein perfekt gerades Teil; gedruckte Teile sind nie ganz gerade und knicken
  früher. Die 3 ist eine Vorsichtsgrenze [A], kein Datenblattwert.
- über 3: unauffällig.

## Vorversuch (gemessen, außerhalb des Programms)

| Fall | Rechnung | Vergleich |
|---|---|---|
| Stab 100 × 10 × 4 mm, einseitig eingespannt, grobes Netz | 46,50 N | 46,01 N (Euler mit Schub), +1,1 % |
| derselbe Stab, feines Netz | 46,28 N | +0,6 % |
| derselbe Stab, Ausweichen über die breite Seite, feines Netz | 286,5 N | 286,0 N, +0,2 % |
| Motorhalter, 60-g-Motor, 10 g nach unten | Faktor 66 | – |

Das Programm rechnet dort je nach Netz 66,2 bis 68,4.

Zeit am Motorhalter: rund 26 s je Lastfall (214.338 Freiheitsgrade).

## Nicht enthalten

Krumme Ausgangsform, Kriechen unter Dauerlast, Nachgeben der Lager, Verhalten nach dem Knicken, Optimierung gegen Knicken. Ein
Bolzenlager bleibt so anliegend, wie es der Nachweis für den Lastfall gefunden hat [A].
