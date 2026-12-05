# Scientific workflows and limits

| Experiment | Diagnostic | Invalid or misleading change |
|---|---|---|
| charge-and-dipole | Exact 3D pair, masked field lines, D flux, finite-difference comparator | Charge on integration sphere; overlapping singular sources |
| uniform-field | Linear potential | Nonfinite field |
| ideal-plates (additional) | Uniform gap and total C=eps A/d; exterior masked | Nonpositive area or separation; no fringing |
| layered-capacitor | C' from two insulated terminals, native face D and sided E | Unaligned material rectangle |
| poisson-manufactured | Three-grid continuum L2 refinement, residual map | Nonzero boundary voltage invalidates sine comparator |
| wire-field | Inverse radius, H and B, signed current | Zero axis; on-axis field is masked |
| loop-axis | Polygon midpoint quadrature versus analytic axis, segment refinement, far dipole | Zero radius or out-of-budget segment count |
| uniform-magnetic-field (additional) | Constant prescribed B and H | Negative permeability |
| current-box | Native current circulation, compatible div B, boundary study | Open-space claim from finite box; nonaligned source |
| polarized-wave | Signed real fields, transverse basis, peak phasors | Zero direction |
| dielectric-interface | Signed r,t; power R,T | Nonpositive permittivity/permeability |
| periodic-mode | Exact discrete traveling mode and native time offsets | CFL violation |
| pec-cavity | Reflecting walls, sine mode | Source on wall |
| tmz-cavity | Rectangular discrete mode and native divergence | 1D-only stable timestep |
| tmz-pulse | Impressed Gaussian current and wavefront | Source on clamped boundary |
| conductive-decay | Trapezoidal loss and source work | Negative sigma |

Use the structured inspector or complete JSON, Validate, Save, Run. Diagnostic charts read frozen samples. Compare the same physical component and units; native time mismatch is shown. Grid refinement and magnetic boundary studies make independent child runs. For the latter, select current-box, set a probe in the baseline domain (for example 0.65 m, 0.5 m), and run the study. Rectangular current geometry and density, material, and mesh spacing remain fixed; only distance to the finite constant-A boundary changes. No open-domain convergence is claimed.

For editable video recipes see [video demonstrations](Video-demonstrations.md). For precise physical approximations, equations and acceptance thresholds see the [master handoff](Master-Implementation-Handoff.md).
