# Revision-scoped acceptance ledger

**Release gate: OPEN.** Current implementation traceability and generated 30-gate evidence: [A–F closure ledger](absolute-closure.md). Manual visual inspection is deferred to the user, not omitted from the release decision. The baseline table below is historical. See [R7 closure results](r7-results.md) for subsequent observed scoped evidence; the table below records the original baseline and must not be interpreted as the current implementation inventory. No v1.0 declaration. The master handoff is authoritative; partial implementation does not waive its gates.

Observed scoped evidence: [initial numerical](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47549099105) (11 passed, SHA f84a0cdc); [integrated](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47549890186) (23 passed, SHA 9bd346ff); [property and mutation](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47550686487) (35 passed, SHA c9888ba8); [structured browser implementation regression](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47551009245) (35 passed, SHA ecd93d4a). Actual observed command: python -m pytest -q tests/test_reference.py tests/test_workstation.py tests/test_properties.py tests/test_mutations.py --junitxml=scoped.xml (last two runs). These checks are Ubuntu, not full native evidence.

| Gate | State | Implementation / remaining evidence |
|---|---|---|
| A1 | PARTIAL | Packaging, scripts, license, CI; native install/locks not yet observed |
| A2 | PARTIAL | models.py and validation tests; full schema and boundary adversaries pending |
| A3 | PARTIAL | workspace.py hashes, CAS and immutable runs; complete migration/recovery adversaries pending |
| A4 | PARTIAL | SDK, CLI, studio worker; wheel parity and complete cancellation contract pending |
| A5 | PARTIAL | reference/property/mutation suites; full independent harness pending |
| B1 | PARTIAL | Coulomb and uniform field; scoped reference pass |
| B2 | PARTIAL | Dipoles, flux quadrature, field lines; complete geometry/UI acceptance pending |
| B3 | PARTIAL | Conservative FV harmonic flux, gauge, residual; scoped reference and mutation pass |
| B4 | PARTIAL | Electrode charge, C', energy, interface fields; full diagnostics acceptance pending |
| B5 | PARTIAL | Analytic/manufactured checks; complete fixture evidence pending |
| C1 | PARTIAL | Wire/uniform magnetic field and signed checks |
| C2 | PARTIAL | Loop polygon quadrature and dipole approximation |
| C3 | PARTIAL | Scalar Az, gauge, compatible curl |
| C4 | PARTIAL | Magnetic energy and Ampere circle; visualization acceptance pending |
| C5 | PARTIAL | Scoped magnetic reference checks; complete fixture evidence pending |
| D1 | PARTIAL | Plane wave, polarization, impedance and interfaces |
| D2 | PARTIAL | Periodic/PEC Yee1D and discrete mode |
| D3 | PARTIAL | Impressed current, passive conduction, integrated loss |
| D4 | PARTIAL | Rectangular native TMz, divergence and CFL checks |
| D5 | PARTIAL | Mode, phase, energy tests; separated-pulse numerical reflection qualification pending |
| E1 | PARTIAL | Local editable studio; real browser qualification pending |
| E2 | PARTIAL | Native canvases/probes/comparison; actual browser review pending |
| E3 | PARTIAL | Frozen SVG/PNG and data; all presets/visual inspection pending |
| E4 | PARTIAL | Authentic hold frames and cancellable encoder; decode evidence pending |
| E5 | PARTIAL | 14 gallery SDK runs pass; browser export/sweep matrix pending |
| F1 | OPEN | Four native wheel lanes and offline guard evidence pending |
| F2 | PARTIAL | Four neutral exchange packet classes and tamper tests; no native neighbor adapter claim |
| F3 | PARTIAL | Scoped independent references and four killed mutations; integrated matrix pending |
| F4 | OPEN | Benchmark and installed license/SBOM evidence pending |
| F5 | OPEN | Full acceptance reconciliation, independent review and post-integration qualification pending |

Requirements R01–R10, R12 remain partial or open according to their gates above. R11 is explicitly deferred to G–L by the user. No native neighbor compatibility asserted. Python network-denial guard is not an OS firewall. No benchmark conclusion is claimed until raw measurements for the current revision are inspected.

Decision: use Apache-2.0 for original code (greenfield, as proposed by the handoff), original gallery fixtures CC0-1.0; dependencies and external tool licenses separately recorded. No merge or release authorized by this ledger.
