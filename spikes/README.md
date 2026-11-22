# spikes/: Entwicklungswerkzeuge und Messungen

Diese Skripte haben je eine Frage beantwortet (Netzvergleiche, Löser, Zeitmessungen, Mindestgrößen und so
weiter). Sie sind **nicht Teil des Programms**: Das Paket `voxwerk` importiert nichts aus diesem Ordner, und er wird
mit dem Programm nicht ausgeliefert.

**Lizenz:** Für diesen Ordner gilt die Apache License 2.0 des Projekts **nicht pauschal**. Mehrere Skripte benutzen
Gmsh (GPL-2+) für Vergleiche (`gmsh_adapter.py`, `adaptive_netz.py`, `quader_netzvergleich.py`,
`loeser_vergleich.py`, `spannung_konvergenz.py` und Skripte unter `archiv/`). Gmsh ist keine Abhängigkeit des
Programms (siehe `tests/test_kein_gmsh_im_produkt.py`) und steht nur im Extra `vergleich`. Bis die Skripte
einzeln geprüft sind, gelten sie als Arbeitsmaterial ohne Lizenzzusage; bei einer Veröffentlichung des
Repositories ist zu entscheiden, ob der Ordner mit veröffentlicht wird.

**Nicht verwenden als Vorlage für Produktcode:** Vieles hier ist Wegwerfcode mit festen Pfaden und alten Annahmen.
