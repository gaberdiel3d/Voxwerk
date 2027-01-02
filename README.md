<p align="center">
  <img src="logo/voxwerk_logo_programm_1024.png" alt="Voxwerk logo" width="160">
</p>

<h1 align="center">Voxwerk</h1>

<p align="center">
  <b>Free, open-source topology optimization made for FDM 3D printing.</b><br>
  It knows your part is weaker between layers, and it keeps the result printable.
</p>

<p align="center">
  <b>English</b> · <a href="README.de.md">Deutsch</a>
</p>

<p align="center">
  <a href="https://discord.gg/9cjPA6vcUB">Discord</a> ·
  <a href="https://ko-fi.com/professorhunter">Ko-fi</a> ·
  <a href="LICENSE">Apache-2.0</a>
</p>

<table>
  <tr>
    <td width="33%"><img src="docs/images/original_marked.png" alt="Original block with mounts, forces and bed face marked"></td>
    <td width="33%"><img src="docs/images/optimized.png" alt="Optimized part"></td>
    <td width="33%"><img src="docs/images/stress.png" alt="Stress in the optimized part"></td>
  </tr>
  <tr>
    <td align="center"><sub>The original: mounts (blue), forces (red), bed face (orange)</sub></td>
    <td align="center"><sub>The optimized part</sub></td>
    <td align="center"><sub>Stress in the optimized part (von Mises)</sub></td>
  </tr>
</table>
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
  countersinks). One definition can cover several faces at once.
- **Anisotropic material.** Stiffness and strength depend on the print direction, so the weak bond
  between layers is part of the calculation.
- **Strength, not just stiffness.** Before the run, Voxwerk checks whether the part holds at all without any
  weight reduction. Afterwards it checks the finished part, and if that does not hold, it tells you which
  weight reduction does. It never quietly changes your target.
- **As light as possible.** Instead of a fixed weight reduction, Voxwerk can search for the lightest part
  that still keeps your safety factor and deformation limit.
- **Failure risk view.** Shows where the part would break first and its calculated safety factor.
- **Overhang control.** A slicer-style overhang angle (measured from horizontal, like Bambu Studio,
  PrusaSlicer and OrcaSlicer) keeps the result printable with little or no support.
- **Minimum thickness** from your nozzle and wall settings, so struts stay printable.
- **Print orientation suggestion.** Give it the orientations you would consider; it ranks them by how
  much load the layer bonds have to carry.
- **Multiple load cases**, with forces, pressure, torsion, moments, gravity, acceleration and point masses
  such as a motor or battery. A load can act in both directions or swing through a range of angles.
- **Fixtures in words**: bolted tight, rotates on a bolt (the bolt only pushes) or slides on the face.
- **Deformation, resonance and buckling** of the finished part. The optimization can also limit deformation,
  for each force separately if you like, and keep frequency ranges free of resonance.
- **Symmetry**: mirror planes, or a pattern that repeats around an axis, for example for wheels and knobs.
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

- **Tested on Windows 11 (64-bit).** On Linux, the setup, the window and a complete run were tested on Ubuntu 24.04 (WSL); a real Linux desktop is still untested.
- Material strength values come from manufacturer datasheets, not from tests on your printer.

## System requirements

|               | Minimum                                    | Recommended     |
|---------------|--------------------------------------------|-----------------|
| OS            | Windows 10/11 or Linux, 64-bit             | same            |
| CPU           | 4 cores                                    | 6 cores or more |
| RAM           | 16 GB                                      | 32 GB           |
| Disk          | about 3 GB, plus space for your projects   | same            |
| Graphics card | not needed, Voxwerk runs on the CPU only   |                 |

**How much your part needs** depends on the number of voxels (elements):

- Memory: roughly **1 GB plus a good 3 GB of RAM per million elements**. Depending on the size of your
  part, the final check needs its own share, often 4 to 8 GB in total.
- Halving the voxel size gives **8 times as many elements**, so 8 times the memory and a much longer run.
- Before each run Voxwerk estimates memory and time and warns you if it won't fit.

To be honest: large parts with very fine voxels are slow right now and can need more memory than a normal
PC has. Making Voxwerk faster and less memory-hungry is one of my main goals for the next updates.

## Planned features

These are plans, not promises, and there are no fixed dates.

- **Faster and leaner calculation** *(in progress)*: shorter runs and less memory per element.
- **Faster strength check** on the finished mesh.
- **Isotropic mode**: isotropic materials such as metals can already be calculated today; this mode will
  be developed further.
- **Infill**: today the part is calculated as solid, so print it at or near 100 % infill. Later the infill
  density will be part of the calculation, with material values that depend on it.
- **More load types**: enforced displacement.
- **Assemblies**: several parts that pass loads to each other, including bolted joints, and you choose which
  ones get optimized.
- **Smoother export**: smooth CAD surfaces instead of triangles.

## Installation (Windows 10/11, 64-bit)

1. Download **`Voxwerk-Setup-<version>.exe`** from the
   [Releases page](https://github.com/gaberdiel3d/Voxwerk/releases/latest).
2. Run it. No administrator rights are needed.
3. Choose the program language (German or English).
4. The setup downloads Python and all required packages (up to about 1 GB; about 2.5 GB of disk
   space). The first installation takes 5 to 15 minutes; the setup shows the progress. If you
   already have Miniforge, it is detected and reused.

Afterwards Voxwerk is in the Start menu (and on the desktop, if you chose that). Language and decimal
separator can be changed later under *Settings*.

**"Windows protected your PC"?** Voxwerk is not digitally signed yet, so Windows SmartScreen warns about
the download. Click **More info → Run anyway**. If **Smart App Control** is turned on, Windows may block
unsigned programs completely. The setup checks this and tells you what it means for your PC.

**Updating:** *File → Check for updates …* shows what has changed and installs the new version for
you. When you are online, Voxwerk also checks quietly at startup; it only asks GitHub for the latest
version number and sends no personal data. Installing a newer setup by hand works too: it installs
over the old version, and your settings and projects stay.

**Uninstalling:** *Settings → Apps → Voxwerk → Uninstall*. This also removes the Python environment that
the setup created.

## Installation (Linux, x86_64 or ARM64)

Download **`Voxwerk-Setup-<version>-linux.sh`** from the
[Releases page](https://github.com/gaberdiel3d/Voxwerk/releases/latest) and run it in a terminal:

```bash
bash Voxwerk-Setup-0.13.0-linux.sh
```

No root rights are needed. Everything goes to `~/.local/share/voxwerk`, and Voxwerk appears in your
application menu. The setup asks for the program language (or pass `--sprache en`); like on Windows it
downloads Miniforge only if you don't have it yet. Updates work the same way from *File → Check for
updates …*. To uninstall, run `~/.local/share/voxwerk/deinstallieren.sh`.

If Qt reports missing system libraries, the setup prints the `apt install` line that usually fixes it.

<details>
<summary>Installing from source (for developers)</summary>

```powershell
winget install --id CondaForge.Miniforge3 -e
powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
conda activate so
python -m voxwerk oberflaeche
```

The script creates a conda environment named `so` with the development tools and checks every
component. Building the setup: `scripts/installer_bauen.ps1` (needs Inno Setup 6).

</details>

## Quick start

1. *File → New from 3D model …* and pick a STEP or STL file.
2. Mark the **bed face**, the **mounts** (blue) and the **forces** (red) by clicking on faces.
   Optionally protect areas such as holes with an offset (green).
3. Choose printer, material and print orientation, then start the run.
4. Check the result and the report, then export the STL and slice it as usual.

There is also a command line (`python -m voxwerk --help`) for running jobs from a YAML file. See
[examples/beispiel_konfiguration.yaml](examples/beispiel_konfiguration.yaml).

## Help, tutorials and bug reports

The [Discord server](https://discord.gg/9cjPA6vcUB) is the main place for Voxwerk and is much more active
than GitHub. There you'll find:

- **Tutorials** in English and German, step by step from installation to the finished part.
- **Questions**: ask anything about using Voxwerk.
- **Bug reports and suggestions**: everything reported there is public, so you can see what is already
  known and join the discussion.

GitHub issues work too, but you'll usually get a faster answer on Discord.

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
