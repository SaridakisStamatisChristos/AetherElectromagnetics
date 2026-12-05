# UCS-Pro R7: closure evidence

This is a revision-scoped implementation and verification record, not a release certificate.

| Revision | Scoped CI | Observed outcome |
|---|---|---|
| 56519cd3 | [47552450189](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47552450189) | 42 passed; numerical diagnostics |
| 45830971 | [47552860336](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47552860336) | 63 passed, 12 failed; archive reader variable shadow |
| 7e1abd5e | [47552994732](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47552994732) | 75 passed; selective repair |
| fa658365 | [47553632425](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47553632425) | 83 passed; scientific views and refinements |
| 35a535ac | [47554228979](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47554228979) | 122 passed, 11 warnings; individual F01–F28 production oracles and portable data round trips |

Earlier native matrix [47551677244](https://github.com/SaridakisStamatisChristos/AetherElectromagnetics/actions/runs/47551677244) passed Windows and Ubuntu, Python 3.11/3.12, on baseline 6101c137 only. It is not evidence that the R7 changes passed. The consolidated native matrix must execute again. No tolerance relaxation or mutation deletion was used for the selective repair.

## A–F reconciliation

- A1/A4/F1: installed runtime and CLI/SDK/offline guard available; new head native lanes required.
- A2/A3/A5: typed validation, preflight, archive consistency, CAS, recovery, cancellation and scoped adversarial tests. Full acceptance remains contingent on native rerun and handoff reconciliation.
- B1–B5: production electrostatic fixtures F01–F10 and independent residual/refinement tests passed in scoped CI.
- C1–C5: production magnetic fixtures F11–F17, native circulation, gauge and divergence tests passed.
- D1–D5: production wave fixtures F18–F28 and numerical separated-pulse reflection, energy and approximate collocation tests passed.
- E1–E5: editable experiments, native component and coordinate views, shared scales, physical-time comparisons, field lines, contours, probes, sweeps, four publication presets, data round trips, recorded-state video. Updated browser and decoded-video evidence must be observed; visual artifact review remains open.
- F2: portable neutral exchange and data reload verification; no neighboring repository integration claimed.
- F3: 28 individually identified production oracles, four preserved mutation tests, property and adversarial suites. Qualification inventory is generated only from actual JUnit/artifacts.
- F4: native benchmark and dependency/license artifacts must be inspected at the new revision. No performance target or license review asserted merely from generated scripts.
- F5: OPEN. No automatic release or merge. Full original acceptance gate review and revision-specific native evidence required.

See the unmodified master handoff for exact acceptance criteria and deferred G–L.