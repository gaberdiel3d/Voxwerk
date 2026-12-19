/* SPDX-License-Identifier: Apache-2.0
 * Copyright (c) 2026 Voxwerk contributors
 *
 * Matrixfreier Feinkern K x mit AVX2 und FMA (fem/feinkern.py, fem/matrixfrei.py).
 *
 * Dieselbe Rechnung wie `matrixfrei._produkt_quelle` (Herleitung dort, die einzige Stelle):
 * je Knoten der Liste die drei Zeilen aus den bis zu acht angrenzenden Elementen, Ecken in der
 * Reihenfolge cz, cy, cx. Die Summe ueber die 24 Spalten laeuft in Vektoren (4 Teilsummen in
 * double, 8 in float) und wird am Ende des Knotens waagerecht addiert. Die Reihenfolge ist je
 * Knoten fest, das Ergebnis also unabhaengig davon, wie die Bloecke auf Threads verteilt werden;
 * gegenueber Numba ist es nicht bitgleich (andere Summenreihenfolge, FMA).
 *
 * Eine Funktion rechnet die Knoten knoten[k0:k1]; verteilt werden die Bloecke von Numba
 * (`feinkern._verteile`), nicht hier: Ein eigener Thread-Pool (OpenMP) nahm Numbas parallelen
 * Schleifen Rechenzeit weg (Arbeitsstand 19.12.2026).
 *
 * Wiederverwendung entlang x: Die vier Elemente mit ex = ix des Knotens ix sind beim Knoten
 * ix + 1 die Elemente mit cx = 0. Ist der naechste Knoten der Liste der Nachbar in x, werden sie
 * nicht neu eingesammelt. Die Liste muss dafuer nicht aufsteigend sein; die Abfrage prueft den
 * Nachbarn.
 *
 * Erwartet: alle Felder zusammenhaengend, ke zeilenweise 24 x 24, x und fm mit 3 Werten je Knoten.
 */
#include <immintrin.h>
#include <stdint.h>
#include <string.h>

#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT __attribute__((visibility("default")))
#endif

/* Die 24 Verschiebungen eines Elements mit Freimaske: vier Paare von Knoten, die in x
 * nebeneinander liegen und darum 6 zusammenhaengende Werte haben (lokale Knoten 0-1, 2-3, 4-5,
 * 6-7; x am schnellsten). nb: erster Knoten des Elements, sy/sz: Knotenabstand in y und z. */
#define SAMMLE(NAME, T)                                                                           \
    static inline void NAME(const T *x, const T *fm, int64_t nb, int64_t sy, int64_t sz, T *u) { \
        const int64_t o[4] = {3 * nb, 3 * (nb + sy), 3 * (nb + sz), 3 * (nb + sy + sz)};       \
        for (int p = 0; p < 4; p++)                                                               \
            for (int i = 0; i < 6; i++) u[6 * p + i] = x[o[p] + i] * fm[o[p] + i];                \
    }

SAMMLE(sammle_f64, double)
SAMMLE(sammle_f32, float)

static inline double hsum_f64(__m256d v) {
    __m128d lo = _mm256_castpd256_pd128(v), hi = _mm256_extractf128_pd(v, 1);
    lo = _mm_add_pd(lo, hi);
    return _mm_cvtsd_f64(_mm_add_sd(lo, _mm_unpackhi_pd(lo, lo)));
}

static inline float hsum_f32(__m256 v) {
    __m128 lo = _mm256_castps256_ps128(v), hi = _mm256_extractf128_ps(v, 1);
    lo = _mm_add_ps(lo, hi);
    lo = _mm_add_ps(lo, _mm_movehl_ps(lo, lo));
    return _mm_cvtss_f32(_mm_add_ss(lo, _mm_shuffle_ps(lo, lo, 1)));
}

/* Beitrag eines Elements (Skalierung se, eingesammeltes u) zu den Zeilen r0, r0+1, r0+2 von ke. */
static inline void beitrag_f64(const double *ke, int r0, double se, const double *u, __m256d *a0,
                               __m256d *a1, __m256d *a2) {
    const __m256d sv = _mm256_set1_pd(se);
    const double *k0 = ke + r0 * 24, *k1 = k0 + 24, *k2 = k1 + 24;
    __m256d t0 = _mm256_setzero_pd(), t1 = _mm256_setzero_pd(), t2 = _mm256_setzero_pd();
    for (int k = 0; k < 6; k++) {
        const __m256d v = _mm256_loadu_pd(u + 4 * k);
        t0 = _mm256_fmadd_pd(_mm256_loadu_pd(k0 + 4 * k), v, t0);
        t1 = _mm256_fmadd_pd(_mm256_loadu_pd(k1 + 4 * k), v, t1);
        t2 = _mm256_fmadd_pd(_mm256_loadu_pd(k2 + 4 * k), v, t2);
    }
    *a0 = _mm256_fmadd_pd(sv, t0, *a0);
    *a1 = _mm256_fmadd_pd(sv, t1, *a1);
    *a2 = _mm256_fmadd_pd(sv, t2, *a2);
}

static inline void beitrag_f32(const float *ke, int r0, float se, const float *u, __m256 *a0,
                               __m256 *a1, __m256 *a2) {
    const __m256 sv = _mm256_set1_ps(se);
    const float *k0 = ke + r0 * 24, *k1 = k0 + 24, *k2 = k1 + 24;
    __m256 t0 = _mm256_setzero_ps(), t1 = _mm256_setzero_ps(), t2 = _mm256_setzero_ps();
    for (int k = 0; k < 3; k++) {
        const __m256 v = _mm256_loadu_ps(u + 8 * k);
        t0 = _mm256_fmadd_ps(_mm256_loadu_ps(k0 + 8 * k), v, t0);
        t1 = _mm256_fmadd_ps(_mm256_loadu_ps(k1 + 8 * k), v, t1);
        t2 = _mm256_fmadd_ps(_mm256_loadu_ps(k2 + 8 * k), v, t2);
    }
    *a0 = _mm256_fmadd_ps(sv, t0, *a0);
    *a1 = _mm256_fmadd_ps(sv, t1, *a1);
    *a2 = _mm256_fmadd_ps(sv, t2, *a2);
}

/* Der Block knoten[k0:k1]. puffer[c][q]: Element ex = ix - 1 + c, ey = iy - 1 + (q & 1),
 * ez = iz - 1 + (q >> 1); se[c][q] seine Skalierung (0 ausserhalb des Gitters oder leer). */
#define BLOCK(NAME, T, VEC, NULLVEK, SAMMLE_T, BEITRAG_T, HSUM_T)                                 \
    EXPORT void NAME(const T *x, T *y, const T *ke, const T *s, const T *fm, int64_t nx,        \
                     int64_t ny, int64_t nz, T bcdiag, const int64_t *knoten, int64_t k0,        \
                     int64_t k1) {                                                               \
        const int64_t nnx = nx + 1, nny = ny + 1, sz = nnx * nny;                                \
        T puffer[2][4][24] __attribute__((aligned(32)));                                          \
        T se[2][4];                                                                               \
        int64_t vorher = -2;                                                                      \
        for (int64_t kk = k0; kk < k1; kk++) {                                                    \
            const int64_t n = knoten[kk];                                                         \
            const int64_t ix = n % nnx, t = n / nnx, iy = t % nny, iz = t / nny;                  \
            const int weiter = (n == vorher + 1) && ix > 0;                                       \
            for (int c = 0; c < 2; c++) {                                                         \
                const int64_t ex = ix - 1 + c;                                                    \
                if (c == 0 && weiter) {                                                           \
                    memcpy(puffer[0], puffer[1], sizeof(puffer[0]));                              \
                    memcpy(se[0], se[1], sizeof(se[0]));                                          \
                    continue;                                                                     \
                }                                                                                 \
                for (int q = 0; q < 4; q++) {                                                     \
                    const int64_t ey = iy - 1 + (q & 1), ez = iz - 1 + (q >> 1);                  \
                    T wert = 0;                                                                   \
                    if (ex >= 0 && ex < nx && ey >= 0 && ey < ny && ez >= 0 && ez < nz)           \
                        wert = s[ex + nx * (ey + ny * ez)];                                       \
                    se[c][q] = wert;                                                              \
                    if (wert != 0)                                                                \
                        SAMMLE_T(x, fm, ex + nnx * (ey + nny * ez), nnx, sz, puffer[c][q]);       \
                }                                                                                 \
            }                                                                                     \
            vorher = n;                                                                           \
            VEC a0 = NULLVEK(), a1 = NULLVEK(), a2 = NULLVEK();                                   \
            for (int cz = 0; cz < 2; cz++)                                                        \
                for (int cy = 0; cy < 2; cy++)                                                    \
                    for (int cx = 0; cx < 2; cx++) {                                              \
                        const int q = cy + 2 * cz;                                                \
                        if (se[cx][q] == 0) continue;                                             \
                        BEITRAG_T(ke, 3 * ((1 - cx) + 2 * (1 - cy) + 4 * (1 - cz)), se[cx][q],     \
                                  puffer[cx][q], &a0, &a1, &a2);                                  \
                    }                                                                             \
            const int64_t i0 = 3 * n;                                                             \
            y[i0] = fm[i0] != 0 ? HSUM_T(a0) : bcdiag * x[i0];                                    \
            y[i0 + 1] = fm[i0 + 1] != 0 ? HSUM_T(a1) : bcdiag * x[i0 + 1];                        \
            y[i0 + 2] = fm[i0 + 2] != 0 ? HSUM_T(a2) : bcdiag * x[i0 + 2];                        \
        }                                                                                         \
    }

BLOCK(feinkern_block_f64, double, __m256d, _mm256_setzero_pd, sammle_f64, beitrag_f64, hsum_f64)
BLOCK(feinkern_block_f32, float, __m256, _mm256_setzero_ps, sammle_f32, beitrag_f32, hsum_f32)

/* Fassung der Schnittstelle; feinkern.py laedt nur eine Bibliothek mit derselben Zahl. */
EXPORT int64_t feinkern_fassung(void) { return 1; }
