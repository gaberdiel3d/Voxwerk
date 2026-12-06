<p align="center">
  <img src="logo/voxwerk_logo_programm_1024.png" alt="Voxwerk logo" width="160">
</p>

<h1 align="center">Voxwerk</h1>

<p align="center">
  <b>Free, open-source topology optimization made for FDM 3D printing.</b><br>
  It knows your part is weaker between layers, and it keeps the result printable.
</p>

<p align="center">
  <a href="https://discord.gg/9cjPA6vcUB">Discord</a> ·
  <a href="https://ko-fi.com/professorhunter">Ko-fi</a> ·
  <a href="LICENSE">Apache-2.0</a>
</p>

<!-- Screenshots: original part → optimized part → stress view → printed part -->

---

## What it does

You load a part, click where it is mounted and where the forces act, and Voxwerk removes the
material that isn't carrying load. The result is a lighter part that still does its job, exported
as a watertight STL for your slicer.

Most topology optimization tools come from metal and casting. They assume the material is equally
strong in every direction and don't care whether the result can be printed. FDM parts are different:
they are much weaker between layers, and an organic shape full of overhangs ends up buried in support.
Voxwerk is built around both problems.

## Features

- **STEP or STL in.** Click faces and holes to set mounts, forces and areas to keep (bolt faces, holes,
  countersinks). Ctrl+click puts one definition on several faces at once.
- **Anisotropic material.** Stiffness and strength depend on the print direction, so the weak bond
  between layers is part of the calculation.
- **Strength, not just stiffness.** Strength is a constraint during the optimization. Afterwards the
  finished part is checked again, and if it does not hold, Voxwerk tells you which weight reduction does.
  It never quietly changes your target.
- **Overhang control.** A slicer-style overhang angle (measured from horizontal, like Bambu Studio,
  PrusaSlicer and OrcaSlicer) keeps the result printable with little or no support.
- **Minimum thickness** from your nozzle and wall settings, so struts stay printable.
- **Print orientation suggestion.** Give it the orientations you would consider; it ranks them by how
  much load the layer bonds have to carry.
- **Multiple load cases**, with forces, pressure, torsion and moments.
- **39 material profiles**: Bambu Lab and Polymaker filaments from their datasheets (PLA, PETG, ABS, ASA,
  PA, PET, PPS, including CF/GF), plus generic profiles. Your own profiles can be added.
- **Export** as one watertight STL, or as STEP with the protected areas as exact CAD geometry.
- **Report** with mass, stiffness and utilization before and after, and a stress view of the original
  and the optimized part on the same color scale.
- **Project files** that keep the part, settings and all runs together, like a 3MF.
- **English and German** user interface.

## Status

Voxwerk is in active development and has not reached version 1.0 yet. It runs and produces printable
parts, but expect rough edges. Feedback and bug reports are very welcome on
[Discord](https://discord.gg/9cjPA6vcUB).

- **Tested on Windows 11 (64-bit).** Linux is planned but not tested yet.
- There is no installer yet. You install it from the source code (see below).
- Material strength values come from manufacturer datasheets, not from tests on your printer.

## Installation (Windows 11)

1. Install Miniforge once (in PowerShell):

   ```powershell
   winget install --id CondaForge.Miniforge3 -e
   ```

2. Download the source code (green **Code** button → *Download ZIP*, then unpack) or clone it with git.

3. In that folder, set up the environment and start the program:

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
   conda activate so
   python -m voxwerk oberflaeche
   ```

The setup script creates a conda environment named `so` and checks every component. Language and
decimal separator can be switched under *Settings*.

**Memory:** finer voxel sizes need more RAM. Voxwerk estimates memory and time before each run and
warns you if it won't fit.

## Quick start

1. *File → New from 3D model …* and pick a STEP or STL file.
2. Mark the **bed face**, the **mounts** (blue) and the **forces** (red) by clicking on faces.
   Optionally protect areas such as holes with an offset (green).
3. Choose printer, material and print orientation, then start the run.
4. Check the result and the report, then export the STL and slice it as usual.

There is also a command line (`python -m voxwerk --help`) for running jobs from a YAML file. See
[examples/beispiel_konfiguration.yaml](examples/beispiel_konfiguration.yaml).

## Safety and liability

Voxwerk gives you **calculation results, not a certification**. The strength values of the material
profiles are taken from datasheets or material classes and were not measured on your printer. The
stress evaluation of the finished mesh has not been calibrated against physical tests. **Do not use the
results for safety-critical parts** without verifying them with your own tests and qualified people.
As stated in the Apache License 2.0, the software is provided without warranty and without liability.

## Support the project

Voxwerk is free and open source. If it helps you, you can support further development with a voluntary
donation on [Ko-fi](https://ko-fi.com/professorhunter). A donation is a gift with no consideration in
return: it does not entitle you to features, support or deadlines.

## Contributing

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). The project is developed in German:
the detailed developer documentation (method, measurements, milestones) is in
[docs/entwicklung.md](docs/entwicklung.md), and the binding technical concept is
[docs/konzept.md](docs/konzept.md).

## License

Voxwerk is open source under the **Apache License 2.0** ([LICENSE](LICENSE)). The name "Voxwerk" and the
logo are excluded ([LICENSE-BRAND](LICENSE-BRAND), [NOTICE](NOTICE)): you may redistribute the program
under its name, but a modified fork needs a different name and logo.

Third-party packages are under their own licenses ([THIRD-PARTY-LICENSES.txt](THIRD-PARTY-LICENSES.txt),
[docs/stueckliste.md](docs/stueckliste.md)). Qt (PySide6), OpenCASCADE and mpir are LGPL, fTetWild is
MPL-2.0; they are used unmodified and dynamically linked.
