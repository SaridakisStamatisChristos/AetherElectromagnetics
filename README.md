<p align="center"><img src="docs/graphics/hero.svg" alt="AetherElectromagnetics — local scientific field laboratory" width="100%"></p>

<p align="center"><a href="LICENSE">Apache-2.0</a> · Python 3.11 / 3.12 · NumPy / SciPy · Windows / Ubuntu targets · Local-first</p>

# AetherElectromagnetics

A reproducible electromagnetics workstation for scientific education and bounded research, from point charges and magnetic currents to conservative static solves and native staggered Maxwell waves.

![Three analytical reference plots](docs/graphics/reference-atlas.svg)

*Illustrative and analytic reference diagrams; actual simulation outputs are generated from immutable run data.*

> Development candidate, not qualified v1.0. The native release gates remain authoritative.

| Electrostatics | Magnetostatics | Electromagnetic waves |
| --- | --- | --- |
| Coulomb, dipoles, finite-volume potential, electrodes and capacitance | Wire, loop, vector potential, conservative scalar solve | Plane waves, interfaces, periodic/PEC Yee1D, rectangular PEC TMz |

```mermaid
flowchart LR
  A[Editable SI project] --> B[Validation]
  B --> C[Analytic / FV / Yee CPU kernels]
  C --> D[Immutable run + hashes]
  D --> E[Local browser]
  D --> F[SDK / CLI]
  D --> G[Figures / data / MP4]
```

## Workstation capabilities

| Laboratory | Explore | Inspect and export |
|---|---|---|
| Electrostatic | Signed charges, dipoles, ideal plates, aligned materials and electrodes | Potential, D/E, masks, field lines, flux, capacitance, energy |
| Magnetostatic | Wire, uniform B, closed loops, scalar A_z | B/H, signed current balance, axis and far-field comparisons, finite-boundary sensitivity |
| Maxwell | Plane/standing waves, signed interfaces, 1D periodic/PEC, rectangular TMz | Native E/H, CFL, discrete energy, source work, Joule loss, divergence |
| Publishing | 14 canonical editable experiments plus two additional analytic models | Shared-scale comparisons, sweeps, four SVG/PNG presets, data with provenance, observed-state MP4 |

[Scientific experiment guide](docs/Scientific-workflows.md) · [Editable videos](docs/Video-demonstrations.md) · [Graphic provenance](docs/graphics/README.md)

## Quick start

Python 3.11 or 3.12. Install in a local virtual environment:

```bash
bash scripts/install.sh
.venv/bin/aetherem serve --workspace workspace
```

Windows PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/install.ps1
.\.venv\Scripts\aetherem.exe serve --workspace workspace
```

Open http://127.0.0.1:8772. Choose one of 14 canonical editable experiments or an additional analytic model, save, run, probe, compare and export. The browser does not need external assets. Install FFmpeg and ffprobe separately for MP4. No mandatory GPU or account.

```bash
aetherem doctor --json
aetherem examples list
aetherem new capacitor --template layered-capacitor
aetherem solve capacitor/project.json
```

The solve output identifies the immutable run manifest. Pass that path to `aetherem inspect`, `aetherem plot --out figure.svg`, or `aetherem export --format npz --out fields.npz` (the run path is the positional argument).

## Offline installation

On a matching online Python/platform prepare wheels explicitly: `python -m pip install packaging`, then `python scripts/wheelhouse.py wheelhouse`. Transfer the complete wheelhouse, including hash lock, to the offline machine. Run the installer with the wheelhouse path (Windows: `-Wheelhouse wheelhouse`). Installation uses no-index and required hashes. Runtime never requires installation of an advanced backend.

## Numerical data and diagnostics

The SDK supports finite-volume and Yee native diagnostics, pair energy, quadrature flux convergence, field-line geometry, signed vector views, nearest recorded physical-time comparisons, and grid/material/frequency studies. Approximate physical collocation is labeled separately from native field data.

```python
from aetherelectromagnetics import solve, export, read_export, refinement_study
from aetherelectromagnetics.gallery import example

run = solve(example("layered-capacitor"), "workspace")
path = export(run, "npz", "fields.npz")
arrays, metadata = read_export(path)
print(metadata["fields"]["phi_V"]["unit"], arrays["phi_V"].shape)
print(refinement_study(example("poisson-manufactured"), workspace="workspace"))
```

NPZ, CSV and JSON exports use a hash-bearing companion manifest; the reader checks native array inventory, dtype, shape, masks and values. Keep both files together.

## Scientific boundaries

2D scalar fields are invariant along z; capacitance and energy are per unit length unless explicitly stated. Analytic 3D slices are not 2D charge models. Yee E and H preserve their native staggered space/time coordinates; plotted comparisons use the recorded physical time, not invented frames. PEC boundaries reflect and do not represent open-space radiation. Singular values are masked. Passive linear isotropic materials only in the initial scope. Educational and research use, not production electromagnetic certification.

## Scientific studies and publishing

```bash
aetherem new magnetic --template current-box
aetherem study magnetic/project.json --kind boundary --point '[0.65,0.5]'
aetherem new convergence --template poisson-manufactured
aetherem study convergence/project.json --kind refinement
```

These studies create immutable child runs. The boundary study holds source geometry, density and grid spacing constant; only the finite box changes. The refinement study reports measured continuum error. In the studio choose a field, switch diagnostic charts, set a physical probe, compare runs, and download the figure or data **with its separate provenance manifest**. MP4 fps and duration are presentation settings independent of the Yee timestep.

## Portable contracts and configurable publication

```bash
aetherem schema all --out schemas
aetherem exchange-capabilities
aetherem new periodic --template periodic-mode
aetherem study periodic/project.json --kind dispersion
```

[Schema and migration contracts](docs/Schema-contracts.md) · [Publication layouts](docs/Publication.md) · [Isolated scientific batches](docs/Scientific-batches.md)

## Evidence and roadmap

[Master handoff A–L](docs/Master-Implementation-Handoff.md) · [Acceptance ledger](evidence/requirements.md) · [R7 closure evidence](evidence/r7-results.md) · [License](LICENSE) · [Notices](NOTICE) · [Dependency license review](docs/Third-party-licenses.md) · [Functional closure ledger](evidence/r7-functional-closure.md)

Scoped numerical and workstation CI is distinct from native final qualification. Advanced campaigns G–L remain preserved, not represented as implemented. No release claim without final observed evidence.
