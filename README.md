# AetherElectromagnetics

**Local scientific field laboratory · CPU-first · SI units**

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

Open http://127.0.0.1:8772. Choose one of 14 editable experiments, save, run, probe, compare and export. The browser does not need external assets. Install FFmpeg and ffprobe separately for MP4. No mandatory GPU or account.

```bash
aetherem doctor --json
aetherem examples list
aetherem new capacitor --template layered-capacitor
aetherem solve capacitor/project.json
```

The solve output identifies the immutable run manifest. Pass that path to `aetherem inspect`, `aetherem plot --out figure.svg`, or `aetherem export --format npz --out fields.npz` (the run path is the positional argument).

## Offline installation

On a matching online Python/platform prepare wheels explicitly: `python -m pip install packaging`, then `python scripts/wheelhouse.py wheelhouse`. Transfer the complete wheelhouse, including hash lock, to the offline machine. Run the installer with the wheelhouse path (Windows: `-Wheelhouse wheelhouse`). Installation uses no-index and required hashes. Runtime never requires installation of an advanced backend.

## Scientific boundaries

2D scalar fields are invariant along z; capacitance and energy are per unit length unless explicitly stated. Analytic 3D slices are not 2D charge models. Yee E and H preserve their native staggered space/time coordinates; plotted comparisons use the recorded physical time, not invented frames. PEC boundaries reflect and do not represent open-space radiation. Singular values are masked. Passive linear isotropic materials only in the initial scope. Educational and research use, not production electromagnetic certification.

## Evidence and roadmap

[Master handoff A–L](docs/Master-Implementation-Handoff.md) · [Acceptance ledger](evidence/requirements.md) · [License](LICENSE) · [Notices](NOTICE)

Scoped numerical and workstation CI is distinct from native final qualification. Advanced campaigns G–L remain preserved, not represented as implemented. No release claim without final observed evidence.
