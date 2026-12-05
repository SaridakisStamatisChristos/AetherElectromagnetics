# G0 engineering quality experiment

Baseline: 62f96d50fbd6a662a1b30153e9cb8fc187aded47 (qualified A–F main). This branch is isolated and must not be merged automatically.

- Expand one-line compound statements and semicolon chains in eight orchestration modules; wrap long bracketed expressions. Preserve comments and verify the complete Python AST including type comments against baseline.
- Expand the CSS rules; preserve declarations and selectors. Scientific kernels retain their equation-like layout.
- Remove unused private Yee settings parameters and the unused FV local. Simplify the duplicated FV floor, retain the published residual scale. Rename the TMz initial mode indices.
- Hoist fixed magnetic update coefficients, interior slice and zero-current allocation. Reuse identical native B products in the TMz energy and divergence computations. Preserve every per-step finite-output check, cancellation/progress callback, source evaluation, boundary check, saved state and energy/work/loss diagnostic. No fast-math, altered timestep, reduced diagnostic frequency or new runtime dependency.

## Reproducible verification

Run the existing scoped CI and `python scripts/g0_compare.py` from the repository root with baseline commit available. The comparison checks eight complete ASTs and compares native output hashes across eleven workloads including 512×512 TMz with 200 steps, conductive impressed sources, anisotropic magnetic coefficients, cancellation/progress, invalid PEC source and layered/gauge FV. Three warm-run timings per case, same Python environment, single BLAS thread; timings are observational and not hard speedup gates. No performance guarantee for a 20,000-step job. The original qualification workflow remains unchanged.

## Next decision

If native output parity and numerical tests pass, inspect timing and readability before considering a full native qualification or merging. Numba is not introduced in this experiment: an optional compiled backend requires separate numerical equivalence, cancellation, packaging, resource and native-platform qualification. Do not equate formatting with functionality or code count with scientific quality.
