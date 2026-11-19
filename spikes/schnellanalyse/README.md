# Spike Schnellanalyse (19.11.2026)

Frage: Lässt sich aus kurzen Läufen auf grobem Gitter schätzen, bei welcher Gewichtsreduktion ein Teil nicht
mehr hält? Entwurf: `docs/schnellanalyse_entwurf.md`.

* `kurzlauf_r.py <yaml> <ausgabe> <max_it> <p_alle> <beta_alle>`: Lauf **ohne Festigkeitsbedingung** mit
  verkürzter Fortführung (60 Iterationen, p alle 4, beta alle 9). Die Konsole nennt am Ende
  „Auslastung X" (Ergebnis) und „Auslastung des vollen Entwurfsraums Y"; R = X / Y.
* `vorhersage_r.py`: liest die Logs (`K_k60_<teil>_r<reduktion>.log` und die Referenzläufe `R_...`) im
  aktuellen Ordner, passt R(V) durch drei Stützpunkte an (logarithmisch, quadratisch) und vergleicht mit
  der Referenz.

Ergebnis in `docs/arbeitsstand.md` (Nachtrag 19.11.2026). Die Konfigurationen und Logs liegen nicht im
Repository.
