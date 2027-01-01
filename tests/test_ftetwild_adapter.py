# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests des fTetWild-Adapters, des Tetraedervernetzers des Nachweises.

**Warum fTetWild und nicht mehr Gmsh.** Gmsh steht unter GPL-2+ und sperrt den
Verkauf (docs/stueckliste.md). fTetWild steht unter MPL-2.0; das Wheel
`pytetwild` laeuft unter Windows im selben Prozess, ohne Programmaufruf.
Gemessen (docs/arbeitsstand.md, "Warum rechnet fTetWild weicher als Gmsh",
"Lagerregel, ..."): Randknoten im Mittel 0,0001 mm von der Eingabehaut, q_min
0,4 bis 0,6, keine Splitter; am Rohr stimmen beide Vernetzer mit der
Balkentheorie.

**fTetWild ist nicht deterministisch, und das ist gemessen.** Zweimal dieselbe
Haut, dieselben Parameter, ein Faden (`num_threads=1`): Der 10-mm-Wuerfel bei
h = 2 mm ergab in einem Prozess 778, 694 und 808 Knoten, in zwei frischen
Prozessen 720 und 768 (01.11.2026, pytetwild 0.4.2). Einen Startwert fuer den
Zufall bietet die Schnittstelle nicht an. Getestet wird deshalb nicht Gleichheit,
sondern was jedes Netz erfuellen muss: Volumen, Huelle, Orientierung, Guete.

**Das Volumen ist nicht exakt.** Anders als Gmsh uebernimmt fTetWild die Haut
nicht unveraendert, sondern haelt sie nur innerhalb einer Huelle der Breite
`epsilon * Diagonale`. Gemessen an acht Laeufen: Quader 20 x 10 x 8 mm bei
h = 2 mm -2,7e-6 bis +5,7e-5, 24-Eck-Rohr -3,3e-4 bis -8,0e-5, Randknoten
hoechstens 0,007 und 0,011 mm von der Haut (Huelle 0,024 und 0,021 mm). Die
Schranken unten lassen dazu Abstand, halten aber die Huelle fest.
"""

from __future__ import annotations

import sys

import numpy as np
import pytest

from voxwerk.validation.ftetwild import (
    AUSSEN_FAKTOR,
    AUSSEN_RASTER,
    HUELLE_RELATIV,
    FTetWildFehlt,
    _groessenfeld,
    ftetwild_benutzbar,
    netzmangel,
    ohne_kruemel,
    vernetze_tetraeder_ftetwild,
)

trimesh = pytest.importorskip("trimesh")


def _quader():
    haut = trimesh.creation.box(extents=(20.0, 10.0, 8.0))
    haut.apply_translation((10.0, 5.0, 4.0))
    return haut


def _rohr():
    """24-Eck-Rohr, R 6 / r 3 mm, 20 mm lang: gekruemmt angenaehert, aber eben facettiert."""
    seiten = 24
    winkel = 2.0 * np.pi * np.arange(seiten) / seiten
    aussen = np.c_[6.0 * np.cos(winkel), 6.0 * np.sin(winkel)]
    innen = np.c_[3.0 * np.cos(winkel), 3.0 * np.sin(winkel)]
    from shapely.geometry import Polygon

    return trimesh.creation.extrude_polygon(Polygon(aussen, [innen[::-1]]), 20.0)


def _signiert(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    a, b, c = (knoten[tetraeder[:, i]] - knoten[tetraeder[:, 0]] for i in (1, 2, 3))
    return np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0


def _guete(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """q = 12 (3V)^(2/3) / Summe der Kantenquadrate; 1 fuer das regulaere Tetraeder."""
    volumen = np.abs(_signiert(knoten, tetraeder))
    quadrate = sum(
        np.sum((knoten[tetraeder[:, i]] - knoten[tetraeder[:, j]]) ** 2, axis=1)
        for i in range(4)
        for j in range(i + 1, 4)
    )
    return 12.0 * (3.0 * volumen) ** (2.0 / 3.0) / quadrate


def _randknoten(tetraeder: np.ndarray) -> np.ndarray:
    seiten = np.sort(tetraeder[:, [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]].reshape(-1, 3), 1)
    einzeln, anzahl = np.unique(seiten, axis=0, return_counts=True)
    return np.unique(einzeln[anzahl == 1])


def _vernetze(haut, h: float = 2.0):
    pytest.importorskip("pytetwild")
    return vernetze_tetraeder_ftetwild(
        np.asarray(haut.vertices), np.asarray(haut.faces), elementgroesse_mm=h
    )


@pytest.fixture(scope="module")
def quadernetz():
    haut = _quader()
    return haut, *_vernetze(haut)


@pytest.fixture(scope="module")
def rohrnetz():
    haut = _rohr()
    return haut, *_vernetze(haut)


class TestDasNetz:
    def test_form_und_typen(self, quadernetz):
        _haut, knoten, tetraeder = quadernetz
        assert knoten.dtype == np.float64 and knoten.ndim == 2 and knoten.shape[1] == 3
        assert tetraeder.dtype == np.int64 and tetraeder.ndim == 2 and tetraeder.shape[1] == 4
        assert len(tetraeder) > 100

    @pytest.mark.parametrize("netz", ["quadernetz", "rohrnetz"])
    def test_das_volumen_ist_das_der_haut(self, netz, request):
        """Auf 1e-3 genau, nicht auf 1e-9 wie bei Gmsh: fTetWild haelt die Haut
        nur in seiner Huelle (gemessen bis 3,3e-4 am Rohr, siehe Modulkopf)."""
        haut, knoten, tetraeder = request.getfixturevalue(netz)
        assert _signiert(knoten, tetraeder).sum() == pytest.approx(haut.volume, rel=1e-3)

    def test_am_quader_ist_es_enger(self, quadernetz):
        """Ebene Flaechen, keine Rundung: gemessen hoechstens 5,7e-5."""
        haut, knoten, tetraeder = quadernetz
        assert _signiert(knoten, tetraeder).sum() == pytest.approx(haut.volume, rel=2e-4)

    @pytest.mark.parametrize("netz", ["quadernetz", "rohrnetz"])
    def test_die_randknoten_liegen_in_der_huelle(self, netz, request):
        """Die zugesagte Eigenschaft von fTetWild: Jeder Randknoten liegt
        hoechstens `HUELLE_RELATIV * Diagonale` von der Eingabehaut."""
        haut, knoten, tetraeder = request.getfixturevalue(netz)
        rand = _randknoten(tetraeder)
        abstand = np.abs(trimesh.proximity.signed_distance(haut, knoten[rand]))
        diagonale = float(np.linalg.norm(haut.bounds[1] - haut.bounds[0]))
        assert abstand.max() <= HUELLE_RELATIV * diagonale * (1.0 + 1e-9)

    @pytest.mark.parametrize("netz", ["quadernetz", "rohrnetz"])
    def test_alle_tetraeder_sind_positiv_orientiert(self, netz, request):
        """pytetwild 0.4.2 liefert durchweg negativ orientierte Tetraeder
        (gemessen: alle 3.210 am Wuerfel). Der Adapter dreht sie um."""
        _haut, knoten, tetraeder = request.getfixturevalue(netz)
        assert _signiert(knoten, tetraeder).min() > 0.0

    @pytest.mark.parametrize("netz", ["quadernetz", "rohrnetz"])
    def test_kein_knoten_bleibt_unbenutzt(self, netz, request):
        _haut, knoten, tetraeder = request.getfixturevalue(netz)
        assert tetraeder.min() == 0
        assert tetraeder.max() == len(knoten) - 1
        assert np.unique(tetraeder).size == len(knoten)

    @pytest.mark.parametrize("netz", ["quadernetz", "rohrnetz"])
    def test_keine_splitter(self, netz, request):
        """Gemessen q_min 0,51 (Quader) und 0,42 (Rohr) ueber acht Laeufe; am
        Bauteil 0,23. Gmsh-Netze des Bauteils hatten q_min 0,000."""
        _haut, knoten, tetraeder = request.getfixturevalue(netz)
        assert _guete(knoten, tetraeder).min() > 0.1

    def test_zwei_laeufe_erfuellen_beide_dieselben_schranken(self):
        """fTetWild ist nicht deterministisch (Modulkopf). Was gleich bleiben
        muss, ist das Volumen -- nicht die Knotenzahl."""
        haut = _quader()
        volumen = []
        for _ in range(2):
            knoten, tetraeder = _vernetze(haut)
            assert _signiert(knoten, tetraeder).min() > 0.0
            volumen.append(_signiert(knoten, tetraeder).sum())
        assert volumen[0] == pytest.approx(volumen[1], rel=2e-4)

    def test_eine_groebere_kante_gibt_weniger_tetraeder(self):
        haut = _quader()
        _k, fein = _vernetze(haut, 1.5)
        _k, grob = _vernetze(haut, 4.0)
        assert len(grob) < len(fein)


def _u_teil():
    """U aus einem 80-mm-Quader: in der Mitte ein 50 mm breiter leerer Raum."""
    from shapely.geometry import Polygon

    umriss = [(0, 0), (80, 0), (80, 80), (65, 80), (65, 15), (15, 15), (15, 80), (0, 80)]
    return trimesh.creation.extrude_polygon(Polygon(umriss), 40.0)


class TestDasGroessenfeld:
    """Ausserhalb des Bauteils darf das Netz groeber sein; innen und an der Haut nie."""

    def test_innen_und_an_der_haut_gilt_die_kante(self):
        haut = _u_teil()
        punkte, _tets, werte = _groessenfeld(haut.vertices, haut.faces, 2.0)
        abstand = -trimesh.proximity.signed_distance(haut, punkte)  # aussen positiv
        # Ein Tetraeder des Feldes reicht hoechstens eine Rasterdiagonale weit.
        nah = abstand <= AUSSEN_RASTER * 2.0 * np.sqrt(3.0)
        np.testing.assert_array_equal(werte[nah], 2.0)

    def test_aussen_wird_es_groeber_aber_begrenzt(self):
        haut = _u_teil()
        _punkte, _tets, werte = _groessenfeld(haut.vertices, haut.faces, 2.0)
        assert werte.max() == pytest.approx(AUSSEN_FAKTOR * 2.0)
        assert werte.min() == 2.0

    def test_das_feld_deckt_den_kasten_luckenlos(self):
        haut = _u_teil()
        punkte, tets, _werte = _groessenfeld(haut.vertices, haut.faces, 2.0)
        assert tets.dtype == np.int32
        assert np.all(punkte.min(axis=0) < haut.bounds[0])
        assert np.all(punkte.max(axis=0) > haut.bounds[1])
        volumen = _signiert(punkte, tets)
        assert volumen.min() > 0.0
        assert volumen.sum() == pytest.approx(np.prod(np.ptp(punkte, axis=0)))

    def test_ohne_leeren_raum_kein_feld(self):
        """Am kleinen Quader ist ausserhalb nichts weit genug weg: kein Feld, wie frueher."""
        haut = _quader()
        assert _groessenfeld(haut.vertices, haut.faces, 4.0) is None

    def test_das_netz_innen_bleibt_fein(self):
        """Das U mit Feld: Volumen, Guete und Kantenlaenge wie verlangt."""
        haut = _u_teil()
        knoten, tetraeder = _vernetze(haut, 4.0)
        assert _signiert(knoten, tetraeder).sum() == pytest.approx(haut.volume, rel=1e-3)
        assert _guete(knoten, tetraeder).min() > 0.1
        kanten = np.linalg.norm(knoten[tetraeder[:, 0]] - knoten[tetraeder[:, 1]], axis=1)
        assert kanten.mean() < 1.25 * 4.0
        assert netzmangel(knoten, tetraeder, haut.vertices, haut.faces, 4.0) == ""


class TestDerNetzmangel:
    """Die Kontrolle nach dem Vernetzen: fehlender Span, entartete Tetraeder (17.12.2026)."""

    def test_ein_gutes_netz_hat_keinen(self, quadernetz):
        haut, knoten, tetraeder = quadernetz
        assert netzmangel(knoten, tetraeder, haut.vertices, haut.faces, 2.0) == ""

    def test_ein_fehlender_span_wird_gefunden(self, quadernetz):
        """Alle Tetraeder an einer Ecke weg, wie der Span am U-Halter."""
        haut, knoten, tetraeder = quadernetz
        ecke = np.linalg.norm(knoten - [0.0, 0.0, 0.0], axis=1) < 2.5
        rest = tetraeder[~ecke[tetraeder].any(axis=1)]
        mangel = netzmangel(knoten, rest, haut.vertices, haut.faces, 2.0)
        assert "mm neben der Oberfläche" in mangel

    def test_ein_entartetes_tetraeder_wird_gefunden(self, quadernetz):
        haut, knoten, tetraeder = quadernetz
        knoten = knoten.copy()
        innen = np.setdiff1d(np.arange(len(knoten)), _randknoten(tetraeder))[0]
        a, b, c = next([k for k in t if k != innen] for t in tetraeder if innen in t)
        mitte = knoten[[a, b, c]].mean(axis=0)
        knoten[innen] = mitte + 1e-6 * (knoten[innen] - mitte)
        mangel = netzmangel(knoten, tetraeder, haut.vertices, haut.faces, 2.0)
        assert "entartete Tetraeder" in mangel


class TestDieEingabepruefung:
    """Fehlerhafte Eingaben werden vor dem Aufruf abgelehnt, mit deutscher Meldung.

    Diese Tests brauchen pytetwild nicht: Die Pruefung kommt zuerst.
    """

    def test_eine_kante_von_null(self):
        haut = _quader()
        with pytest.raises(ValueError, match="Elementgröße"):
            vernetze_tetraeder_ftetwild(haut.vertices, haut.faces, 0.0)

    @pytest.mark.parametrize("kante", [-1.0, float("nan"), float("inf")])
    def test_eine_negative_oder_unendliche_kante(self, kante):
        haut = _quader()
        with pytest.raises(ValueError, match="Elementgröße"):
            vernetze_tetraeder_ftetwild(haut.vertices, haut.faces, kante)

    def test_ein_leeres_netz(self):
        with pytest.raises(ValueError, match="leer"):
            vernetze_tetraeder_ftetwild(np.empty((0, 3)), np.empty((0, 3), dtype=np.int64), 2.0)

    def test_falsche_formen(self):
        haut = _quader()
        with pytest.raises(ValueError, match=r"\(n, 3\)"):
            vernetze_tetraeder_ftetwild(haut.vertices[:, :2], haut.faces, 2.0)
        with pytest.raises(ValueError, match=r"\(m, 3\)"):
            vernetze_tetraeder_ftetwild(haut.vertices, haut.faces[:, :2], 2.0)

    def test_ein_verweis_auf_einen_fehlenden_knoten(self):
        haut = _quader()
        flaechen = np.array(haut.faces)
        flaechen[0, 0] = len(haut.vertices)
        with pytest.raises(ValueError, match="Knoten"):
            vernetze_tetraeder_ftetwild(haut.vertices, flaechen, 2.0)

    def test_nicht_endliche_koordinaten(self):
        haut = _quader()
        knoten = np.array(haut.vertices)
        knoten[0, 0] = np.nan
        with pytest.raises(ValueError, match="endlich"):
            vernetze_tetraeder_ftetwild(knoten, haut.faces, 2.0)

    def test_ein_offenes_netz(self):
        """Ein Dreieck fehlt: Ein Tetraedernetz laesst sich nur in eine
        geschlossene Oberflaeche fuellen."""
        haut = _quader()
        with pytest.raises(ValueError, match="nicht dicht"):
            vernetze_tetraeder_ftetwild(haut.vertices, haut.faces[1:], 2.0)


class TestNeuVernetzenBeiMangel:
    """`vernetze_fuer_nachweis` vernetzt ein mangelhaftes Netz neu und sagt, was bleibt."""

    @staticmethod
    def _lauf(monkeypatch, tmp_path, maengel):
        from voxwerk.validation import am_netz, ftetwild

        haut = _quader()
        stl = tmp_path / "ergebnis.stl"
        haut.export(str(stl))
        netze = [(np.full((4, 3), float(i)), np.array([[0, 1, 2, 3]])) for i in range(9)]
        aufrufe = []

        def vernetze(*_a):
            aufrufe.append(1)
            mangel = maengel[len(aufrufe) - 1]
            if isinstance(mangel, Exception):
                raise mangel
            return netze[len(aufrufe) - 1]

        monkeypatch.setattr(ftetwild, "vernetze_tetraeder_ftetwild", vernetze)
        monkeypatch.setattr(ftetwild, "netzmangel", lambda *_a: maengel[len(aufrufe) - 1])
        knoten, _tets, hinweis = am_netz.vernetze_fuer_nachweis(2.0, stl)
        return len(aufrufe), knoten[0, 0], hinweis

    def test_ein_gutes_netz_wird_genommen(self, monkeypatch, tmp_path):
        assert self._lauf(monkeypatch, tmp_path, [""]) == (1, 0.0, "")

    def test_nach_einem_mangel_gilt_das_zweite(self, monkeypatch, tmp_path):
        assert self._lauf(monkeypatch, tmp_path, ["Mangel", ""]) == (2, 1.0, "")

    def test_ein_abbruch_zaehlt_als_mangel(self, monkeypatch, tmp_path):
        assert self._lauf(monkeypatch, tmp_path, [RuntimeError("leer"), ""]) == (2, 1.0, "")

    def test_bleibt_der_mangel_steht_er_im_hinweis(self, monkeypatch, tmp_path):
        anzahl, _k, hinweis = self._lauf(monkeypatch, tmp_path, ["Mangel A", "Mangel B"])
        assert anzahl == 2
        assert "auch im 2. Versuch" in hinweis and "Mangel B" in hinweis

    def test_scheitern_beide_kommt_der_fehler(self, monkeypatch, tmp_path):
        with pytest.raises(RuntimeError, match="zwei"):
            self._lauf(monkeypatch, tmp_path, [RuntimeError("eins"), RuntimeError("zwei")])

    def test_der_hinweis_wird_uebersetzt(self):
        from voxwerk.ui import sprache

        vorher = sprache.sprache()
        sprache.setze_sprache("en")
        try:
            text = sprache.uebersetze(
                "Das Nachweisnetz hat auch im 2. Versuch einen Mangel: 12 entartete Tetraeder."
            )
        finally:
            sprache.setze_sprache(vorher)
        assert "attempt 2" in text
        assert "degenerate" in text and "Tetraeder" not in text


class TestKruemel:
    """Winzige lose Netzteile machen die Steifigkeitsmatrix singulär und kommen weg."""

    @staticmethod
    def _quadernetz(masse=(20.0, 10.0, 8.0), teilung=(4, 2, 2), ort=(0.0, 0.0, 0.0)):
        from skfem import MeshTet

        achsen = [np.linspace(0, m, n + 1) + o for m, n, o in zip(masse, teilung, ort, strict=True)]
        netz = MeshTet.init_tensor(*achsen)
        return netz.p.T.copy(), netz.t.T.astype(np.int64)

    @staticmethod
    def _dazu(netz, knoten, tetraeder):
        return np.vstack([netz[0], knoten]), np.vstack([netz[1], tetraeder])

    def test_ein_heiles_netz_bleibt_unveraendert(self):
        netz = self._quadernetz()
        knoten, tets, weg, lose = ohne_kruemel(*netz)
        assert knoten is netz[0] and tets is netz[1] and (weg, lose) == (0, 0)

    @pytest.mark.parametrize("geteilt", [0, 1, 2])
    def test_kruemel_frei_an_ecke_oder_kante(self, geteilt):
        """`geteilt` gemeinsame Knoten: frei schwebend, an einer Ecke, an einer Kante."""
        netz = self._quadernetz()
        gemeinsam = netz[1][0, :geteilt]
        mitte = netz[0][gemeinsam].mean(axis=0) if geteilt else np.full(3, 30.0)
        neu = mitte + 0.1 * np.eye(4, 3)[: 4 - geteilt] + 0.2
        ecken = np.concatenate([gemeinsam, len(netz[0]) + np.arange(4 - geteilt)])
        # Der Krümel steht vorn: Die Nummern dahinter müssen nachrücken.
        mit = np.vstack([netz[0], neu]), np.vstack([ecken[None], netz[1]])
        knoten, tets, weg, lose = ohne_kruemel(*mit)
        assert (weg, lose) == (1, 0)
        np.testing.assert_array_equal(knoten[tets], netz[0][netz[1]])
        assert np.array_equal(np.unique(tets), np.arange(len(knoten)))

    def test_ein_grosses_loses_teil_bleibt_und_wird_gezaehlt(self):
        netz = self._quadernetz()
        zweites = self._quadernetz((5.0, 5.0, 5.0), (1, 1, 1), (40.0, 0.0, 0.0))
        mit = self._dazu(netz, zweites[0], zweites[1] + len(netz[0]))
        knoten, tets, weg, lose = ohne_kruemel(*mit)
        assert (weg, lose) == (0, 1)
        np.testing.assert_array_equal(knoten[tets], mit[0][mit[1]])

    def test_knicken_rechnet_wieder(self):
        """Mit Krümel bricht das Knicken ab, ohne ihn kommt der alte Faktor heraus."""
        from voxwerk.material import OrthotropeKennwerte, steifigkeit
        from voxwerk.validation import tetraeder_fe as T
        from voxwerk.validation.knicken import rechne_knicken

        c = steifigkeit(
            OrthotropeKennwerte(
                E1_MPa=2000.0, E3_MPa=2000.0, nu12=0.3, nu13=0.3, G13_MPa=2000.0 / 2.6
            )
        )

        def faktor(knoten, tets):
            basis = T.baue_basis(knoten, tets, 2, leicht=True)
            x = T.doflagen(basis)[::3, 0]
            fest = np.flatnonzero(np.repeat(x == 0.0, 3))
            ende = np.flatnonzero(x == 60.0)
            last = np.zeros(int(basis.N))
            last[3 * ende] = -1.0 / len(ende)
            u = T.loese_tetraeder_mehrere(basis, c, fest, [last], loeser="iterativ")[0].verschiebung
            return rechne_knicken(basis, c, 10.0 * u, fest)[0]

        netz = self._quadernetz((60.0, 4.0, 2.0), (20, 2, 1))
        mit = self._dazu(netz, 30.0 + 0.5 * np.eye(4, 3), len(netz[0]) + np.arange(4)[None])
        knoten, tets, weg, _lose = ohne_kruemel(*mit)
        assert weg == 1
        assert faktor(knoten, tets) == pytest.approx(faktor(*netz), rel=1e-6)

    @pytest.mark.parametrize(
        ("masse", "teil"), [((0.5, 0.5, 0.5), "Winzige"), ((5.0, 5.0, 5.0), "Größere")]
    )
    def test_der_hinweis_nennt_lose_teile_in_beiden_sprachen(self, monkeypatch, masse, teil):
        from voxwerk.ui import sprache
        from voxwerk.validation import am_netz, ftetwild

        netz = self._quadernetz()
        zweites = self._quadernetz(masse, (1, 1, 1), (40.0, 0.0, 0.0))
        mit = self._dazu(netz, zweites[0], zweites[1] + len(netz[0]))
        monkeypatch.setattr(ftetwild, "vernetze_tetraeder_ftetwild", lambda *_a: mit)
        monkeypatch.setattr(ftetwild, "netzmangel", lambda *_a: "")
        hinweis = am_netz._vernetze_geprueft(netz[0], netz[1][:, :3], 2.0)[2]
        assert hinweis.startswith(f"{teil} lose Teile im Nachweisnetz: 1.")
        vorher = sprache.sprache()
        sprache.setze_sprache("en")
        try:
            assert "loose pieces in the verification mesh: 1." in sprache.uebersetze(hinweis)
        finally:
            sprache.setze_sprache(vorher)


class TestOhnePytetwild:
    """Fehlt das Paket, gibt es einen deutschen Grund, keinen stillen Rueckfall."""

    def test_benutzbar_nennt_den_grund(self, monkeypatch):
        # None in sys.modules laesst `import pytetwild` mit ModuleNotFoundError scheitern.
        monkeypatch.setitem(sys.modules, "pytetwild", None)
        grund = ftetwild_benutzbar()
        assert grund is not None
        assert "pytetwild" in grund and "nicht installiert" in grund
        assert "pip install pytetwild" in grund

    def test_vernetzen_bricht_mit_klarer_meldung_ab(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "pytetwild", None)
        haut = _quader()
        with pytest.raises(FTetWildFehlt, match="fTetWild ist nicht benutzbar") as info:
            vernetze_tetraeder_ftetwild(haut.vertices, haut.faces, 2.0)
        assert "pytetwild" in str(info.value)

    def test_ein_kaputtes_paket_ist_nicht_dasselbe_wie_ein_fehlendes(self, monkeypatch):
        """Ein DLL-Fehler (z. B. Smart App Control) wird als solcher gemeldet."""
        import builtins

        echt = builtins.__import__

        def blockiert(name, *args, **kwargs):
            if name == "pytetwild":
                raise ImportError("DLL load failed while importing PyfTetWildWrapper")
            return echt(name, *args, **kwargs)

        monkeypatch.delitem(sys.modules, "pytetwild", raising=False)
        monkeypatch.setattr(builtins, "__import__", blockiert)
        grund = ftetwild_benutzbar()
        assert grund is not None
        assert "lässt sich nicht laden" in grund
        assert "DLL load failed" in grund

    def test_eine_fehlende_abhaengigkeit_ist_nicht_ein_fehlendes_paket(self, monkeypatch):
        """Gemessen am 01.11.2026: pytetwild 0.4.2 importiert beim Laden
        `pyvista`, fuehrt es aber nur als Extra. Ohne pyvista scheitert der
        Import mit ModuleNotFoundError fuer *pyvista* -- die Meldung darf dann
        nicht "pytetwild ist nicht installiert" sagen."""
        import builtins

        echt = builtins.__import__

        def ohne_pyvista(name, *args, **kwargs):
            if name == "pytetwild":
                raise ModuleNotFoundError("No module named 'pyvista'", name="pyvista")
            return echt(name, *args, **kwargs)

        monkeypatch.delitem(sys.modules, "pytetwild", raising=False)
        monkeypatch.setattr(builtins, "__import__", ohne_pyvista)
        grund = ftetwild_benutzbar()
        assert grund is not None
        assert "nicht installiert" not in grund
        assert "pyvista" in grund

    def test_mit_paket_kein_grund(self):
        pytest.importorskip("pytetwild")
        assert ftetwild_benutzbar() is None


class TestKeinGmshImNachweis:
    """Nach der Umstellung ruft der Nachweisweg weder das Gmsh-Modul noch das Programm.

    Gmsh steht unter GPL-2+ (docs/stueckliste.md). Seit dem 01.11.2026 liegt
    der Adapter auch nicht mehr im Paket, sondern als Vergleichswerkzeug unter
    `spikes/gmsh_adapter.py`; das ganze Paket prüft
    tests/test_kein_gmsh_im_produkt.py.
    """

    NACHWEISMODULE = (
        "am_netz",
        "ftetwild",
        "netz_vergroebern",
        "tetraeder_fe",
        "festigkeit_netz",
        "nachweis",
    )

    def test_kein_nachweismodul_bindet_gmsh_ein(self):
        """Am Syntaxbaum: kein `import gmsh`, kein Import aus `validation.gmsh`."""
        import ast
        import importlib
        from pathlib import Path

        for name in self.NACHWEISMODULE:
            modul = importlib.import_module(f"voxwerk.validation.{name}")
            baum = ast.parse(Path(modul.__file__).read_text(encoding="utf-8"))
            eingebunden: set[str] = set()
            for knoten in ast.walk(baum):
                if isinstance(knoten, ast.Import):
                    eingebunden.update(a.name for a in knoten.names)
                elif isinstance(knoten, ast.ImportFrom) and knoten.module:
                    eingebunden.add(knoten.module)
            verboten = {
                e
                for e in eingebunden
                if e.split(".")[0] == "gmsh" or e.startswith("voxwerk.validation.gmsh")
            }
            assert not verboten, f"{name} bindet Gmsh ein: {verboten}"

    def test_der_nachweis_laeuft_ohne_gmsh_und_ohne_fremdprogramm(self, tmp_path, monkeypatch):
        """Ende zu Ende an einem Quader: Jeder Gmsh-Einstieg und jeder
        Programmaufruf wirft. Der Nachweis muss trotzdem rechnen."""
        pytest.importorskip("pytetwild")
        pytest.importorskip("skfem")
        import subprocess
        import sys
        from types import SimpleNamespace

        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
        from voxwerk.validation.am_netz import nachweis_am_netz

        def verboten(*_a, **_k):
            raise AssertionError("Im Nachweis wurde Gmsh oder ein Fremdprogramm aufgerufen.")

        # Weder das Gmsh-Modul noch der (verschobene) Adapter lässt sich laden.
        monkeypatch.setitem(sys.modules, "gmsh", None)
        monkeypatch.setitem(sys.modules, "gmsh_adapter", None)
        monkeypatch.setitem(sys.modules, "voxwerk.validation.gmsh", None)
        monkeypatch.setattr(subprocess, "run", verboten)
        monkeypatch.setattr(subprocess, "Popen", verboten)

        laenge = 60.0
        haut = trimesh.creation.box(extents=(laenge, 10.0, 10.0))
        haut.apply_translation((laenge / 2.0, 5.0, 5.0))
        stl = tmp_path / "ergebnis.stl"
        haut.export(str(stl))

        def ebene(punkt, normale):
            return AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.asarray(punkt, dtype=float),
                    "normale": np.asarray(normale, dtype=float),
                },
            )

        konfiguration = SimpleNamespace(
            schwerkraft=None,
            lager=(
                SimpleNamespace(
                    name="links",
                    richtungen=("x", "y", "z"),
                    ist_bolzenlager=False,
                    auswahl=ebene((0, 0, 0), (-1, 0, 0)),
                ),
            ),
            kraefte=(
                SimpleNamespace(
                    name="rechts",
                    lastfall=1,
                    auswahl=ebene((laenge, 0, 0), (1, 0, 0)),
                    kraft_N=np.array([0.0, 0.0, -100.0]),
                    moment_Nmm=np.zeros(3),
                    druck_MPa=None,
                    torsion_Nmm=None,
                    angriffspunkt_mm=None,
                    verteilung="gleichmaessig",
                ),
            ),
        )
        profil = Werkstoffprofil(
            name="PLA Nachweis",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
            ),
            festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
            dichte_t_mm3=1.24e-9,
        )
        aufgabe = SimpleNamespace(
            gitter=SimpleNamespace(h_mm=4.0),
            material=profil,
            ziel=SimpleNamespace(verformung_mm=None),
            kraftgrenzen=(),
        )
        system = Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach"
        )
        nachweis = nachweis_am_netz(
            aufgabe,
            konfiguration,
            system,
            stl,
            nachgiebigkeit_entwurf=None,
            nachgiebigkeit_voxel=None,
            auslastung_voxel=None,
            loeser="superlu",
        )
        assert nachweis.gelaufen, nachweis.grund
        assert nachweis.tetraeder > 0
        assert nachweis.nachgiebigkeit_netz > 0.0
        assert nachweis.auslastung_netz > 0.0
