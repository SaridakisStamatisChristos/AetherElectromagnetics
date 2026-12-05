# A–F implementation closure

All thirty production work packages are represented in this candidate. This is a traceability inventory, not a declaration that all acceptance gates have passed. Native evidence is generated from actual installed-wheel JUnit and artifacts by `scripts/gate_inventory.py`. The master handoff remains authoritative. Manual visual inspection is deferred to the user by request; screenshots, export validation, native probes and MP4 encoding/decoding remain mandatory. No change to G–L and no merge or release authorization.

| Gate | Production / qualification responsibility | Actual lane evidence |
|---|---|---|
| A1 | Wheel, offline install, doctor, licensing | `gates/a1/record.json` |
| A2 | Typed SI, preflight and generated schemas | `gates/a2/record.json` |
| A3 | Immutable runs, CAS, recovery and migration | `gates/a3/record.json` |
| A4 | Unified SDK, CLI and cancellable bounded jobs | `gates/a4/record.json` |
| A5 | Adversarial and semantic project round trips | `gates/a5/record.json` |
| B1 | Coulomb, uniform electric field and covariance | `gates/b1/record.json` |
| B2 | Dipole, flux, line integration and masks | `gates/b2/record.json` |
| B3 | Harmonic FV and second-order reference | `gates/b3/record.json` |
| B4 | Interface D, sided E, energy and capacitance | `gates/b4/record.json` |
| B5 | Independent electrostatic qualification | `gates/b5/record.json` |
| C1 | Wire, uniform B, forces and orientation | `gates/c1/record.json` |
| C2 | Loop quadrature and dipole limit | `gates/c2/record.json` |
| C3 | Magnetic FV and compatible divergence | `gates/c3/record.json` |
| C4 | Ampere circulation, boundary and sided diagnostics | `gates/c4/record.json` |
| C5 | Independent magnetic qualification | `gates/c5/record.json` |
| D1 | Analytic plane waves, impedance and interfaces | `gates/d1/record.json` |
| D2 | Yee1D discrete modes, energy and dispersion | `gates/d2/record.json` |
| D3 | Passive conductivity and source work | `gates/d3/record.json` |
| D4 | Rectangular TMz, divergence and CFL | `gates/d4/record.json` |
| D5 | Wave studies, reflection and physical collocation | `gates/d5/record.json` |
| E1 | Real offline browser and editable projects | `gates/e1/record.json` |
| E2 | Native axes, probes and common scales | `gates/e2/record.json` |
| E3 | Canonical exports and publication configuration | `gates/e3/record.json` |
| E4 | Native time, 180-frame encoded video and cancellation | `gates/e4/record.json` |
| E5 | 14 editable examples, three sweeps and two videos | `gates/e5/record.json` |
| F1 | Installed native wheel and offline guard | `gates/f1/record.json` |
| F2 | Six neutral exchanges and verified replay | `gates/f2/record.json` |
| F3 | 28 independent references, mutation and coverage | `gates/f3/record.json` |
| F4 | Benchmark measurements and license evidence | `gates/f4/record.json` |
| F5 | Revision-scoped acceptance reconciliation | `gates/f5/record.json` |

The native CI artifact for each OS/Python lane contains the gate index, individual test selectors/results, exact checked-out SHA, wheel lock, installed SBOM/license texts, source schemas, raw JUnit, parent-process Python coverage, and artifact SHA-256 inventory. Worker/browser/subprocess behavior is tested end to end; parent-process coverage does not claim complete subprocess instrumentation. The designated Ubuntu 3.12 lane records seven benchmarks with five repetitions each; timings are not extrapolated to other platforms. Manual inspection and final post-merge qualification are not inferred from automated results. Application wheel only; no permission to redistribute third-party dependency binaries is asserted.
