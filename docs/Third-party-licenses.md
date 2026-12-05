# Licensing and redistribution boundary

Original code and authored graphical diagrams: Apache-2.0 (LICENSE). Original synthetic example JSON: CC0-1.0. No fonts, FFmpeg or Chromium binary, PyPI wheelhouse, proprietary data or third-party JS is included in the repository. Matplotlib's installed font fallback is not bundled by this project. A wheelhouse is prepared by the local operator from upstream packages and must not be republished without a separate bundle-specific review.

## Observed dependency license inventory

Actual inspected predecessor: Ubuntu / Python 3.12, revision 2193e37b, [native artifact 15946828956](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47554473727). Installed version metadata and archived license text were inspected; this is not a claim that subsequent resolver outputs have identical versions.

| Component | Observed version | License / special obligations |
|---|---:|---|
| NumPy | 2.5.5 | BSD-3-Clause and embedded component terms; OpenBLAS BSD-3-Clause, LAPACK BSD-3-Clause-Open-MPI, GCC runtime GPL-3.0-or-later with GCC-exception-3.1; see complete wheel notices |
| SciPy | 1.18.1 | BSD-3-Clause; OpenBLAS/LAPACK and GCC runtime exceptions, libquadmath LGPL-2.1-or-later; bundled binary review needed for redistribution |
| Matplotlib | 3.11.2 | Matplotlib license (PSF-style); embedded AMS/STIX OFL-1.1, FreeType FTL OR GPL-2.0-or-later, DejaVu, Qhull and other notices in packaged license files |
| Pillow | 13.0.0 | MIT-CMU, bundled-library licenses in packaged notice |
| Pydantic / core | 2.14.4 / 2.50.5 | MIT |
| FastAPI / Starlette | 0.165.2 / 1.10.0 | MIT / BSD-3-Clause |
| Uvicorn | 0.55.0 | BSD-3-Clause |
| AnyIO / h11 | 4.16.0 / 0.16.0 | MIT |
| ContourPy / Cycler / Kiwi | 1.4.0 / 0.12.1 / 1.5.1 | BSD-3-Clause / BSD-3-Clause / modified BSD |
| FontTools | 4.69.1 | MIT, external font notices including OFL |
| Python-dateutil | 4.0.0 | metadata BSD-3-Clause, packaged dual Apache/BSD text; retain actual notice |
| Packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| Click / idna | 8.5.1 / 3.21 | BSD-3-Clause |
| Pyparsing / annotated-types / annotated-doc | 3.3.3 / 0.8.0 / 0.0.7 | MIT |
| typing-extensions / typing-inspection | 4.16.0 / 0.4.5 | PSF-2.0 / MIT |
| OpenTelemetry API / tzdata | 1.46.1 / 2026.6 | Apache-2.0 |
| Test and qualification only | see SBOM | pytest, hypothesis (MPL-2.0), HTTPX, Playwright (Apache-2.0 and packaged Node notices), psutil and transitives |

Upstream URLs, all actual installed versions (including test-only transitives), license metadata and complete license text hashes are captured by `scripts/sbom.py` in each native qualification artifact. The artifact records distinguish exact packaged text from declared metadata. The archive is not the redistributed dependency bundle. FFmpeg licensing depends on the externally installed build and encoder options; no bundled executable is approved. Chromium is used as a separately installed test runtime. Exact candidate platform artifacts require review before F4 can close; no legal compliance claim is made from the inventory alone.

## G1 experimental optional backend

Numba (BSD 2-Clause), llvmlite (BSD 2-Clause, with bundled LLVM under its own license terms) are optional; exact installed wheel notices and LLVM exceptions must be captured and reviewed on each platform before distributing an accelerated wheelhouse. No binary redistribution is authorized by this source-only experiment. See [G1](G1-acceleration.md).
