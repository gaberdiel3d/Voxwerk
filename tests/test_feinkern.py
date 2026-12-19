# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""C-Feinkern mit AVX2 (fem/feinkern.py, fem/feinkern.c), 19.12.2026.

Geprüft wird: (a) dasselbe Produkt wie der Numba-Kern bis auf Rundung, in float64 und float32,
mit leeren Elementen, gesperrten Freiheitsgraden, Teillisten und Listen in beliebiger Reihenfolge
(die Wiederverwendung entlang x darf nur echte Nachbarn treffen); (b) bitgleich bei jeder
Threadzahl und Blockgröße; (c) die Wahl des Kerns und ihre Gründe; (d) die Prüfungen vor dem
Aufruf (rohe Zeiger in C); (e) der Operator nimmt den gewählten Kern; (f) Bau und Installer.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import numpy as np
import pytest

from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem import feinkern

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")

PROJEKT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def _frische_wahl(monkeypatch):
    monkeypatch.delenv(feinkern.UMGEBUNGSVARIABLE, raising=False)
    feinkern.waehle.cache_clear()
    yield
    feinkern.waehle.cache_clear()


def _c_kern() -> feinkern.Feinkern:
    kern = feinkern._lade_c()
    if kern.art != "c":
        pytest.skip(f"C-Feinkern hier nicht verfügbar: {kern.grund}")
    return kern


def _fall(abm, leer, keim, typ=np.float64, gesperrt=0.1):
    """Zufällige SPD-artige Elementmatrix, Skalierung mit Nullen, Freimaske mit Sperren."""
    nx, ny, nz = abm
    rng = np.random.default_rng(keim)
    a = rng.standard_normal((24, 24))
    ke = a @ a.T + 24 * np.eye(24)
    s = rng.uniform(0.1, 1.0, nx * ny * nz)
    s[rng.random(s.size) < leer] = 0.0
    ndof = 3 * (nx + 1) * (ny + 1) * (nz + 1)
    fm = np.ones(ndof)
    fm[rng.random(ndof) < gesperrt] = 0.0
    x = rng.standard_normal(ndof)
    return [np.ascontiguousarray(f, dtype=typ) for f in (x, ke, s, fm)]


def _numba(x, ke, s, fm, abm, bcdiag, knoten, block=7):
    from numba import parallel_chunksize

    from voxwerk.fem import matrixfrei as mf

    y = np.full(x.size, np.nan, dtype=x.dtype)
    kern = mf._produkt if x.dtype == np.float64 else mf._produkt_einfach
    null = x.dtype.type(0.0)
    with parallel_chunksize(1):
        kern(x, y, ke, s, fm, *abm, x.dtype.type(bcdiag), knoten, block, null)
    return y


def _c(kern, x, ke, s, fm, abm, bcdiag, knoten, block=7):
    y = np.full(x.size, np.nan, dtype=x.dtype)
    feinkern.produkt_c(kern, x, y, ke, s, fm, *abm, bcdiag, knoten, block)
    return y


ABMESSUNGEN = [(1, 1, 1), (2, 1, 3), (5, 4, 3), (7, 5, 6), (13, 3, 4)]


class TestGleichDemNumbaKern:
    @pytest.mark.parametrize("abm", ABMESSUNGEN, ids=lambda a: "x".join(map(str, a)))
    @pytest.mark.parametrize("leer", [0.0, 0.5])
    @pytest.mark.parametrize("typ", [np.float64, np.float32], ids=["f64", "f32"])
    def test_alle_knoten(self, abm, leer, typ):
        kern = _c_kern()
        x, ke, s, fm = _fall(abm, leer, keim=sum(abm), typ=typ)
        nn = x.size // 3
        knoten = np.arange(nn, dtype=np.int64)
        y_n = _numba(x, ke, s, fm, abm, 3.5, knoten)
        y_c = _c(kern, x, ke, s, fm, abm, 3.5, knoten)
        grenze = 1e-12 if typ == np.float64 else 1e-5
        skala = np.abs(y_n).max()
        assert np.abs(y_c - y_n).max() <= grenze * skala
        # Gesperrte Freiheitsgrade: genau bcdiag * x, wie im Numba-Kern.
        gesperrt = fm == 0.0
        assert np.array_equal(y_c[gesperrt], (typ(3.5) * x)[gesperrt])

    @pytest.mark.parametrize("reihenfolge", ["aufsteigend", "gemischt", "absteigend"])
    def test_teilliste_in_jeder_reihenfolge(self, reihenfolge):
        """Die Wiederverwendung entlang x nimmt nur den echten Nachbarn; nur die Liste wird
        geschrieben."""
        kern = _c_kern()
        abm = (9, 4, 5)
        x, ke, s, fm = _fall(abm, 0.3, keim=5)
        rng = np.random.default_rng(1)
        nn = x.size // 3
        knoten = np.flatnonzero(rng.random(nn) < 0.7).astype(np.int64)
        if reihenfolge == "gemischt":
            knoten = rng.permutation(knoten)
        elif reihenfolge == "absteigend":
            knoten = knoten[::-1].copy()
        y_n = _numba(x, ke, s, fm, abm, 2.0, knoten)
        y_c = _c(kern, x, ke, s, fm, abm, 2.0, knoten)
        drin = np.zeros(nn, dtype=bool)
        drin[knoten] = True
        drin3 = np.repeat(drin, 3)
        assert np.all(np.isnan(y_c[~drin3]))
        assert np.abs(y_c[drin3] - y_n[drin3]).max() <= 1e-12 * np.abs(y_n[drin3]).max()

    def test_produkt_ist_k_mal_x(self):
        """Gegen die zusammengebaute Matrix aus ke (unabhängig von beiden Kernen)."""
        kern = _c_kern()
        abm = (3, 2, 2)
        nx, ny, nz = abm
        x, ke, s, fm = _fall(abm, 0.2, keim=9, gesperrt=0.0)
        nnx, nny = nx + 1, ny + 1
        ndof = x.size
        k = np.zeros((ndof, ndof))
        for ez in range(nz):
            for ey in range(ny):
                for ex in range(nx):
                    dofs = []
                    for m in range(8):
                        n = (ex + (m & 1)) + nnx * ((ey + ((m >> 1) & 1)) + nny * (ez + (m >> 2)))
                        dofs += [3 * n, 3 * n + 1, 3 * n + 2]
                    k[np.ix_(dofs, dofs)] += s[ex + nx * (ey + ny * ez)] * ke
        y_c = _c(kern, x, ke, s, fm, abm, 1.0, np.arange(ndof // 3, dtype=np.int64))
        np.testing.assert_allclose(y_c, k @ x, rtol=1e-12, atol=1e-12 * np.abs(k @ x).max())


class TestUnabhaengigVonThreads:
    @pytest.mark.parametrize("typ", [np.float64, np.float32], ids=["f64", "f32"])
    def test_bitgleich(self, typ):
        import numba

        kern = _c_kern()
        abm = (17, 9, 8)
        x, ke, s, fm = _fall(abm, 0.4, keim=3, typ=typ)
        knoten = np.arange(x.size // 3, dtype=np.int64)
        alt = numba.get_num_threads()
        try:
            ergebnisse = []
            for threads in sorted({1, 2, alt}):
                numba.set_num_threads(threads)
                for block in (5, 64, 2048):
                    ergebnisse.append(_c(kern, x, ke, s, fm, abm, 1.5, knoten, block=block))
        finally:
            numba.set_num_threads(alt)
        for y in ergebnisse[1:]:
            assert np.array_equal(y, ergebnisse[0])


class TestWahl:
    def test_automatisch_mit_bibliothek(self):
        _c_kern()
        kern = feinkern.waehle()
        assert kern.art == "c"
        assert feinkern.feinkern_info() == "C mit AVX2"

    def test_numba_erzwungen(self, monkeypatch):
        monkeypatch.setenv(feinkern.UMGEBUNGSVARIABLE, "numba")
        kern = feinkern.waehle()
        assert kern.art == "numba"
        assert "VOXWERK_FEINKERN=numba" in feinkern.feinkern_info()

    def test_unbekannte_wahl_ist_ein_fehler(self, monkeypatch):
        monkeypatch.setenv(feinkern.UMGEBUNGSVARIABLE, "fortran")
        with pytest.raises(ValueError, match="unbekannt"):
            feinkern.waehle()

    def test_ohne_bibliothek_rechnet_numba(self, monkeypatch, tmp_path):
        monkeypatch.setattr(feinkern, "bibliothek", lambda: tmp_path / "gibt_es_nicht.dll")
        kern = feinkern.waehle()
        assert (kern.art, kern.grund) == ("numba", "Bibliothek fehlt")
        assert feinkern.feinkern_info() == "Numba (Bibliothek fehlt)"

    def test_c_verlangt_ohne_bibliothek_bricht_ab(self, monkeypatch, tmp_path):
        monkeypatch.setattr(feinkern, "bibliothek", lambda: tmp_path / "gibt_es_nicht.dll")
        monkeypatch.setenv(feinkern.UMGEBUNGSVARIABLE, "c")
        with pytest.raises(ValueError, match="Bibliothek fehlt"):
            feinkern.waehle()

    def test_ohne_avx2_rechnet_numba(self, monkeypatch):
        monkeypatch.setattr(feinkern, "_hat_avx2_fma", lambda: False)
        assert feinkern.waehle().grund == "Prozessor ohne AVX2/FMA"

    def test_anderer_prozessor_rechnet_numba(self, monkeypatch):
        monkeypatch.setattr(feinkern.platform, "machine", lambda: "aarch64")
        assert feinkern.waehle().grund == "kein x86-64-Prozessor"

    def test_gesperrte_bibliothek_rechnet_numba(self, monkeypatch, tmp_path):
        """Smart App Control: Das Laden scheitert mit OSError."""
        kaputt = tmp_path / "feinkern.dll"
        kaputt.write_bytes(b"keine Bibliothek")
        monkeypatch.setattr(feinkern, "bibliothek", lambda: kaputt)
        assert feinkern.waehle().grund == "Bibliothek vom System gesperrt"

    def test_fassung_stimmt_mit_der_quelle(self):
        quelle = (PROJEKT / "src" / "voxwerk" / "fem" / "feinkern.c").read_text(encoding="utf-8")
        treffer = re.search(r"feinkern_fassung\(void\) \{ return (\d+); \}", quelle)
        assert treffer is not None and int(treffer.group(1)) == feinkern.FASSUNG

    def test_alle_gruende_sind_uebersetzt(self):
        from voxwerk.ui import sprache

        texte = [
            "C mit AVX2",
            "Numba (Bibliothek fehlt)",
            "Numba (Prozessor ohne AVX2/FMA)",
            "Numba (kein x86-64-Prozessor)",
            "Numba (Bibliothek vom System gesperrt)",
            "Numba (Bibliothek passt nicht zum Programm)",
            "Numba (Numba fehlt)",
            "Numba (eingestellt mit VOXWERK_FEINKERN=numba)",
            "  Feinkern:       C mit AVX2",
        ]
        alt = sprache.sprache()
        try:
            sprache.setze_sprache("en")
            for text in texte:
                assert sprache.uebersetze(text) != text, text
        finally:
            sprache.setze_sprache(alt)


class TestPruefungVorDemAufruf:
    def _felder(self):
        abm = (3, 2, 2)
        x, ke, s, fm = _fall(abm, 0.0, keim=0)
        return abm, x, ke, s, fm, np.arange(x.size // 3, dtype=np.int64)

    def test_falscher_typ(self):
        kern = _c_kern()
        abm, x, ke, s, fm, kn = self._felder()
        y = np.empty_like(x)
        with pytest.raises(ValueError, match="Feld ke"):
            feinkern.produkt_c(kern, x, y, ke.astype(np.float32), s, fm, *abm, 1.0, kn, 4)

    def test_nicht_zusammenhaengend(self):
        kern = _c_kern()
        abm, x, ke, s, fm, kn = self._felder()
        y = np.empty_like(x)
        x2 = np.repeat(x, 2)[::2]
        with pytest.raises(ValueError, match="Feld x"):
            feinkern.produkt_c(kern, x2, y, ke, s, fm, *abm, 1.0, kn, 4)

    def test_falsche_laenge(self):
        kern = _c_kern()
        abm, x, ke, s, fm, kn = self._felder()
        y = np.empty(x.size - 3)
        with pytest.raises(ValueError, match="müssen"):
            feinkern.produkt_c(kern, x, y, ke, s, fm, *abm, 1.0, kn, 4)

    def test_ohne_c_kern(self):
        abm, x, ke, s, fm, kn = self._felder()
        with pytest.raises(ValueError, match="nicht geladen"):
            feinkern.produkt_c(
                feinkern.Feinkern("numba", "Test"), x, np.empty_like(x), ke, s, fm, *abm, 1.0, kn, 4
            )


class TestOperator:
    def _matrix(self):
        from tests.test_matrixfrei import _operator

        op, s, _ = _operator((7, 5, 6), leer=0.5, mit_feder=True)
        return op, s

    def test_c_und_numba_im_operator(self, monkeypatch):
        _c_kern()
        op, s = self._matrix()
        mat_c = op.zusammenbauen_matrixfrei(s)
        assert mat_c._kern.art == "c"
        monkeypatch.setenv(feinkern.UMGEBUNGSVARIABLE, "numba")
        feinkern.waehle.cache_clear()
        mat_n = op.zusammenbauen_matrixfrei(s)
        assert mat_n._kern.art == "numba"
        x = np.random.default_rng(0).standard_normal(mat_c.shape[0])
        y_c, y_n = mat_c @ x, mat_n @ x
        assert np.abs(y_c - y_n).max() <= 1e-12 * np.abs(y_n).max()
        e_c, e_n = mat_c.einfach() @ x, mat_n.einfach() @ x
        assert np.abs(e_c - e_n).max() <= 1e-5 * np.abs(e_n).max()
        # Ein nicht zusammenhängender Eingang wird kopiert, nicht falsch gelesen.
        breit = np.repeat(x, 2)[::2]
        assert np.array_equal(mat_c @ breit, y_c)

    def test_knoten_ausserhalb_des_gitters(self):
        from voxwerk.fem.matrixfrei import MatrixfreieMatrix

        abm = (2, 2, 2)
        nn = 27
        with pytest.raises(ValueError, match="außerhalb"):
            MatrixfreieMatrix(
                abm,
                np.eye(24),
                np.ones(8),
                np.ones(3 * nn),
                1.0,
                np.zeros(0, dtype=np.int64),
                np.zeros(0),
                lambda: None,
                lebende_knoten=np.array([0, nn], dtype=np.int64),
            )


class TestBau:
    def test_bibliotheken_kommen_ins_paket(self):
        daten = tomllib.loads((PROJEKT / "pyproject.toml").read_text(encoding="utf-8"))
        eintraege = daten["tool"]["setuptools"]["package-data"]["voxwerk"]
        assert "fem/feinkern.dll" in eintraege
        assert "fem/libfeinkern.so" in eintraege

    def test_bibliotheken_sind_nicht_in_git(self):
        ignoriert = (PROJEKT / ".gitignore").read_text(encoding="utf-8")
        assert "src/voxwerk/fem/feinkern.dll" in ignoriert
        assert "src/voxwerk/fem/libfeinkern.so" in ignoriert

    def test_der_installer_baut_und_packt_den_kern(self):
        skript = (PROJEKT / "scripts" / "installer_bauen.ps1").read_text(encoding="utf-8-sig")
        assert "feinkern_bauen.py" in skript
        assert skript.count("--add-file=") >= 2

    def test_lizenzen_stehen_in_der_stueckliste(self):
        liste = (PROJEKT / "docs" / "stueckliste.md").read_text(encoding="utf-8")
        assert "mingw-w64" in liste
        assert "GCC Runtime Library Exception" in liste
