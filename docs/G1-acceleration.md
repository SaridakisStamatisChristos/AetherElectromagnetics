# G1 — optional compiled CPU backend (experimental)

Based on G0 31c08eefac294da6cd8bf7c509e2fa2ef0eee26d; main is unchanged. This branch is not a release.

## Use

Install `python -m pip install ".[accelerated]"` in the matching virtual environment. For offline installation, on a connected machine of the same OS, architecture and Python version run `python scripts/wheelhouse.py wheelhouse --accelerated` and use the existing hash-locked offline installer. The optional extra pins Numba 0.64.0 and its supported NumPy range; the reference-only install retains its existing dependency range. Numba/llvmlite wheels are not bundled in the source repository.

- Direct numerical SDK: `yee1d(..., backend="numba")` / `tmz2d(..., backend="numba")`.
- Project JSON, browser solver selector, CLI and SDK: `"solver": {"method": "yee_numba"}`. Use `yee_reference` or `auto` for the established NumPy implementation. Missing or disabled JIT fails explicitly; no unreported fallback.
- The run manifest records selected backend and Numba/llvmlite versions. On a failed run status is authoritative; selection does not imply execution.

## Scientific contract

Serial float64 nopython kernels with fastmath disabled. Separate H and E passes, double buffers, fused field/energy/divergence/work/loss/finite checks. Preserve native staggering, update signs, current shape and PEC boundary checks, CFL, cancellation/progress callback order, saved-frame schedule and full per-step diagnostics. The reference path remains default. Reductions may differ by rounding; compare scale-normalized fields and energy closure and retain original independent scientific tolerances. JIT overhead is measured separately; no disk compilation cache or automatic backend selection. Cold spawned workers pay compilation cost; compiler memory estimate is conservative planning only, not a hard measured RSS guarantee. No multicore, field-line or static-kernel acceleration in this first experiment.

## Evidence

Run `python -m pytest -q qualification/g1/test_numba_backend.py` with the accelerated extra, and `python scripts/g1_benchmark.py --repeats 10`. Scoped Linux experiment first; Windows/Ubuntu native accelerated qualification, measured peak memory and license capture required before integration. No benchmark or release claim until observed.

Second serial candidate: remove modulo from periodic stencils, split native TMz extra row/column, aggregate finite predicates and evaluate them once per pass (every defined cell is still checked), skip provably zero PEC endpoint work with both buffers initialized to zero. Retain the first measured candidate at 6ef5a22e17696d40c7da18ab6705210720f6e921. New independent boundary-face and overflow tests; optional tests live outside the default reference-only qualification suite.

## Native experimental matrix

The G1-only workflow installs a hash-locked accelerated wheel in a fresh Unicode-path environment with the existing Python non-loopback socket guard, runs all original scoped tests plus the explicit accelerated suite, including the actual CLI and spawned HTTP worker, and records the installed SBOM/license texts and SHA-256 evidence inventory on Windows and Ubuntu, Python 3.11 and 3.12. Only Ubuntu 3.11 runs the ten-pair timing experiment to avoid redundant expensive CI. This is not a full A–F release qualification (native Chromium, video and release-specific gates remain separate). Exact dependency text capture is not legal redistribution clearance.
