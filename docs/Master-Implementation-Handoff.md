# AetherElectromagnetics — Master Implementation Handoff

**Wave III / 06 · Revision 1.0 · 2026-12-03**  
**Target:** https://github.com/SaridakisStamatisChristos/AetherElectromagnetics  
**Predecessor:** AetherThermo. **Successor:** AetherMaterials.  
**Authority:** specification and numerical reference work only; no repository creation, commit, push, merge or modification authorized in this session.  
**Scope:** 12 campaigns A–L, exactly five subcampaigns each. A–F constitute the initial release; G–L are advanced research expansions. Every implementation acceptance gate is initially OPEN.

## 1. Product vision and boundaries

AetherElectromagnetics is a local scientific field laboratory for exploring electric and magnetic fields, material response, wave propagation, boundary conditions, conservation laws and the numerical structure of Maxwell's equations. The same typed experiment is editable in a local browser, runnable as a Python calculation, reproducible from the CLI, and publishable as a scientific figure or film. The workstation should show why a field changes, not merely display colored vectors: every result declares the governing approximation, source and boundary model, units, discretization, validity mask, numerical error diagnostics and data lineage. It is an educational and research platform for bounded, reproducible scientific experiments, not certified industrial design or a universal electromagnetic simulator.

A–F must be realistically executable by a fast engineering model within an ambitious two-day sprint, using mature array, sparse and plotting libraries. This is a planning estimate, not a deadline overriding correctness. The initial CPU engine includes analytic electrostatic and magnetostatic experiments, conservative 2D electrostatic and magnetostatic scalar potential calculations, analytic plane waves and normal-incidence dielectric interfaces, 1D FDTD and a bounded 2D TMz Yee solver, scientific rendering, a full editable browser workflow, local CLI/SDK, and native platform acceptance. Advanced absorbing boundaries, dispersive media, full vector FEM, 3D waves, coupled thermal models and high-performance execution belong to G–L. Do not claim a method that is not actually implemented, or silently implement a restricted approximation under a general name.

### 1.1 User workflows

1. **Electrostatic explorer:** select a point-charge pair, dipole, uniform field or parallel-plate model; edit source locations, signed charges and material properties; examine potential and field at chosen points, trace field lines with explicit singularity termination, and compare analytic results with the numerical model on nonsingular regions. The view labels physical length, potential and field units. The user can distinguish an ideal point charge from a regularized or distributed source.
2. **Poisson laboratory:** define a rectangular domain with conductor-potential boundaries, insulating faces and material rectangles, set volumetric charge in C/m³, inspect a 2D cross-section assumed invariant along z, solve, display flux and potential contours, and inspect the charge balance and refinement behavior. Export electrode charge per length and capacitance per length under appropriate two-conductor conditions, not an unexplained total capacitance.
3. **Magnetostatic explorer:** change the current of an infinite straight wire, thin circular loop or prescribed uniform magnetic field, examine the force-free field and analytic symmetry, plot B, H and vector potential where applicable; solve a 2D A_z problem with specified out-of-plane current density and linear isotropic permeability. Display the distinction between B in tesla and H in A/m. No field values at wire singularities.
4. **Wave laboratory:** explore plane waves, standing waves, polarization and dielectric reflection/transmission; configure a 1D periodic or PEC cavity, run a pulse or admissible impressed source, inspect real E and H fields and the energy diagnostics. In the 2D TMz lab, edit dielectric regions, select a bounded source, see wavefronts and probes, pause at observed timesteps, and compare numerical dispersion under refinement. The first release is not an open-domain radiation solver; a PEC wall really reflects, and must be drawn and named as such.
5. **Scientific experiment:** duplicate any gallery experiment, change one parameter, run a sweep with a fixed budget, compare results using consistent units and axes, inspect residuals, and save both original and derived revisions. Reopening the project reconstructs the model; reopening a frozen run shows precisely the saved result, not a new unannounced calculation.
6. **Scientific publishing:** assemble a plate with potential contours, field arrows, a time trace, a numerical error table and an annotation. Export SVG/PNG, data in CSV/JSON/NPZ, numbered frames and MP4 with FFmpeg. A schematic may explain a physical concept but must be labeled illustrative; a computed frame uses the frozen data and reports its physical time. No animation fabricated as actual solver evolution.
7. **Integration and research:** use SDK calls to evaluate fields at points, solve scalar problems, simulate waves and exchange material or boundary data. AetherGrid can schedule experiments, AetherMathStudio can illustrate general equations, AetherCircuit can consume explicitly derived lumped parameters, AetherThermo can consume dissipation data, and AetherScholar can store references and calculation provenance. No neighboring project is required for baseline operation.

### 1.2 Requirement ledger

| ID | Hard requirement | Campaign owners | Required implementation evidence |
|---|---|---|---|
| R01 | Local, offline CPU, Windows and Ubuntu, no mandatory GPU/cloud/Blender | A1,F1,F3 | Network-denied installed core tests on both operating systems |
| R02 | Typed SI, coordinates, material domains, boundary/source definitions and reproducible immutable results | A2,A3,A5 | Schema and migration tests; artifact hashes and exact input replay |
| R03 | Analytic electrostatics and numerical scalar electrostatics | B1–B5 | Independent analytic fixtures, local flux balances, manufactured convergence |
| R04 | Analytic magnetostatics and 2D scalar magnetic field solve | C1–C5 | Symmetry, signed current, gauge and constitutive diagnostics |
| R05 | Analytic Maxwell wave models, stable 1D and 2D TMz time stepping | D1–D5 | Yee placement, CFL guard, phase, flux, energy and reflection tests |
| R06 | Interactive graphical editing, probes, sweeps and comparisons | E1,E2,E5 | Browser tests exercising real results, save/reopen, error/cancel handling |
| R07 | Scientific figures and authentic animation, SVG/PNG/data/MP4 | E2–E4 | Artifact inspection, units, masks, true time indices, ffprobe and frame checks |
| R08 | Shared CLI and Python SDK, portable versioned exchange | A4,F2 | Wheel-installed command parity and validated exchange fixtures |
| R09 | Numerical verification independent of production solver | B5,C5,D5,F3,F5 | Reference harness, independent implementations, adversarial and property checks |
| R10 | Honest measurement, reproducibility, licensing and release evidence | A1,F1,F4,F5 | Lockfiles, SBOM, raw timings, revision-scoped test records |
| R11 | Advanced Maxwell capabilities with separate gates | G–L | Capability-specific results, limitations, final advanced matrix |
| R12 | Integration without duplication or forced dependency cycles | F2,K,L | Neutral interchange and explicit native compatibility tests where possible |

Evidence states: OPEN, VERIFIED, PARTIAL, UNVERIFIED, FAILED, N/A with rationale. A requirement is not VERIFIED because a document or file exists. All code, installation, UI, native adapter, performance and release evidence is future work. The calculations in Appendix A check reference expectations only. The architectural risk is high where discrete topology or interface placement changes a physical law; use separate verification paths for those contracts. Core invariants: finite values on defined supports; physical SI dimensional consistency; boundary conditions and source placement explicit; no silent material regularization or PEC substitution; discrete charge/energy accounting with a declared quadrature; no fake global accuracy claim from a small residual; no executable code in imported projects.

### 1.3 Non-goals and assumptions

The project is not a replacement for mature 3D commercial field simulation software, device certification, electrical safety compliance, electromagnetic exposure assessments, production antenna design, plasma/PIC, accelerator design, semiconductor transport, quantum electrodynamics, full general CAD, automatic inverse design or full nonlinear multiphysics. It does not derive measured permittivity or conductivity from a material's name. A–F excludes general anisotropic, nonlinear, dispersive or active media, PML, arbitrary curved 3D geometry, full-vector frequency-domain solves and coupled circuit/field time integration. G–L provide bounded research capabilities with their own domains, not universal promises. Restrict demonstration experiments to generic physics, educational and civil engineering contexts. No runtime network assets or untrusted executable expressions.

Assumptions: (A01) Python 3.11/3.12 x86-64 on native Windows and Ubuntu; verify actual wheel availability and runners. (A02) float64 CPU is reference, with explicit scale-aware tolerances and reproducibility within the declared environment. (A03) local browser via loopback, static assets; no Node runtime required. (A04) core field equations are macroscopic SI, linear passive nondispersive scalar media, time-independent material maps. (A05) model dimensions are physical meters and 2D invariant-axis outputs are per unit length unless explicitly extruded. (A06) FFmpeg is an external optional runtime for core use but mandatory for full video acceptance. (A07) offline after installation or offline wheelhouse preparation. (A08) project licensing preserve existing license; recommend permissive Apache-2.0 for original code if owner approves; no assumed authority to relicense. (A09) inaccessible neighbor repositories imply no verified native contract. (A10) no full application implementation or platform CI executed in this session; the target README request returned 404.

## 2. Existing software, reuse and non-duplication

### 2.1 Read-only repository findings

README retrievals from the GitHub connector on 2026-12-03 are observations of documentation blobs, not independent verification of main commit, CI or advertised performance.

| Repository | Observation and ownership decision |
|---|---|
| [AetherCircuit](https://github.com/SaridakisStamatisChristos/AetherCircuit) | README blob `9ae497472c56eaf930ccff015827ac21aed9eb89`: four-state digital logic, CPU architecture, SI modified nodal analysis, DC, fixed-step RLC transient, complex AC response, DC diode Newton iteration, sampled digital/analog bridge. Circuit owns lumped elements, netlists, connectivity, time integration of circuit models and digital states. EM owns spatial fields, boundary conditions, fluxes and field-derived parameters. Do not clone MNA. |
| [AetherMathStudio](https://github.com/SaridakisStamatisChristos/AetherMathStudio) | README blob `94fe02105a8894d8d263d6b2aa25d944de7a403c`: safe math scenes, vector fields, divergence/curl, bounded streamlines, scalar PDEs, publication formats. EM owns physical field/material interfaces and Maxwell-specific diagnostics; mathematical scenes remain MathStudio. |
| [AetherScholar](https://github.com/SaridakisStamatisChristos/Aetherscholar-) | README blob `cc6fcabb87811499c070bb6acc12594899ddab4d`: immutable source versions and evidence dossiers, structured extraction, JSON packages. Scholar owns literature and citation verification, EM owns computations and assumptions. |
| AetherElectromagnetics, AetherOptics, AetherPhysics, AetherGrid, AetherGeometry, AetherQuantum | README requests returned 404. Treat proposed interfaces as design contracts, not actual installed APIs. |

AetherOptics owns geometrical optics, lenses, diffraction/interference, polarization and Fourier-optics authoring. Maxwell simulation owns discretized electric and magnetic fields, energy and material interfaces; the overlapping plane-wave/Fresnel fixtures are shared verification cases, not a second optical design studio. AetherPhysics owns classical mechanical state and dynamics; EM supplies force density or prescribed force with explicit applicability, not a duplicate motion solver. AetherGeometry owns geometry generation and topology: exchange actual length coordinates, regions, triangles/tetrahedra and face labels; EM owns discretization and material/interface mapping. AetherMaterials owns property provenance and valid frequency/temperature regimes, EM consumes explicitly selected tensors or scalar laws and never invents measured values. AetherQuantum owns quantum state and operators, EM supplies classical field inputs only. AetherThermo owns heat equation and temperature fields; EM supplies cycle-averaged or time-integrated Joule heat with units and quadrature, not a duplicate heat solver. AetherGrid owns tabular orchestration, not the numerical kernel. AetherOptimization owns reusable optimizers, EM supplies an objective and constraints on valid experiments. AetherStatistics owns inference; EM supplies observations and numerical/model uncertainty categories. AetherNumerics (future) owns shared numerical infrastructure; do not make an unavailable repo a dependency. Core SDK independent of all neighbors.

### 2.2 Technology selection

| Candidate | Decision and reason |
|---|---|
| NumPy, SciPy | Core array operations, sparse matrix solves, FFT and quadrature. Reuse sparse solvers; implement only transparent physics-specific stencils, not a new linear algebra library. |
| Matplotlib, Pillow | CPU figures, colormaps, vector exports, PNG; no mandatory OpenGL. |
| FastAPI, Uvicorn, Pydantic | Local typed HTTP service and static browser assets; validate model server-side. No cloud API. |
| scikit-fem | Optional advanced finite-element assembly and H(curl) elements; scalar and vector domains qualified separately. Supports pure-Python finite-element assembly [S3,S4]. |
| Meep | Mature FDTD solver and cross-check for selected cases [S1,S2]; optional user-installed comparison, not required for native Windows. Verify versions, normalization and license separately. |
| openEMS | External advanced FDTD backend; documentation describes 3D fields, PML, ports, Windows/Linux and GPL-3.0-or-later [S5,S6]. Optional separately installed process with a versioned neutral input/output contract, not bundled without license review. |
| Gmsh, meshio | Optional mesh import/generation; verify license and topology semantics at pinned revision. Accept simple neutral mesh fixtures without needing Gmsh. |
| FEniCSx, MFEM | Mature FEM frameworks; evaluate if research needs exceed scikit-fem; native Windows install complexity and compiled dependencies make them inappropriate for A–F. No required wrapper. |
| COMSOL, CST, HFSS | Mature commercial tools. Complement, do not clone; no mandatory licenses, paid service or proprietary file format. |
| Numba, CuPy | Optional L acceleration after profiling and equality checks; CPU remains reference, GPU disabled by default. |

Decision D01: use a narrow finite-volume scalar elliptic solver and Yee reference stencils in the core because their physical conservation can be explicitly audited and teaching traces can be reproduced without native external solvers. D02: use sparse library solve, not custom LU. D03: preserve staggered native grids and time levels; interpolation is a separate derived product. D04: use static browser/SVG+Canvas and canonical Matplotlib export, no dependency on browser GPU. D05: external adapters only after their mapping and licensing gates; do not equate separately installed solvers with independent mathematics if they share the same discretization. D06: no PML label for an arbitrary damping layer. D07: differentiate convergence, residual, and model validity, and differentiate free charge from bound charge. D08: no direct cross-project code changes in this handoff. D09: optional advanced solver not installed must produce capability unavailable, not a simulation result from a silently substituted method.

### 2.3 Source register

Source documents consulted 2026-12-03: [S1: Meep introduction](https://meep.readthedocs.io/en/stable/Introduction/), [S2: Yee lattice](https://meep.readthedocs.io/en/latest/Yee_Lattice/), [S3: scikit-fem API](https://scikit-fem.readthedocs.io/en/stable/api.html), [S4: scikit-fem example gallery](https://scikit-fem.readthedocs.io/en/latest/listofexamples.html), [S5: openEMS introduction and licenses](https://docs.openems.de/en/stable/intro.html), [S6: openEMS platform requirements](https://docs.openems.de/en/latest/install/requirements.html), [S7: SciPy sparse linear algebra](https://docs.scipy.org/doc/scipy/reference/sparse.linalg.html), [S8: SciPy eigsh](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.linalg.eigsh.html). These documents support reuse decisions, not observed installed behavior. Foundational references for implementer review: J. D. Jackson, *Classical Electrodynamics*, 3rd ed.; D. J. Griffiths, *Introduction to Electrodynamics*, 4th ed.; K. S. Yee, 1966, IEEE Transactions on Antennas and Propagation 14(3), 302–307; A. Taflove and S. C. Hagness, *Computational Electrodynamics*, 3rd ed. (2005); J.-M. Jin, *The Finite Element Method in Electromagnetics*, 3rd ed. These bibliographic recommendations are not page-verified citations or imported copyrighted datasets. Obtain license-compatible validation data explicitly. Record exact source/version/date when implementing. No dependency version inferred from a documentation URL.

## 3. Mathematical and scientific contracts

### 3.1 SI, constitutive laws and status

Define c0 = 299792458 m/s (exact), choose a versioned positive vacuum permeability constant mu0 from a named CODATA release or explicitly documented conventional value 4π×10^-7 H/m used for educational fixtures (not exact in modern SI); set eps0 = 1/(mu0*c0²) for internally coherent results and record convention. Electric E V/m, displacement D C/m², magnetic B T, H A/m, phi V, vector potential A T·m, free volume charge rho C/m³, current J A/m², conductivity sigma S/m, permittivity eps F/m and permeability mu H/m. Energy density J/m³, Poynting vector W/m². All stored coordinates in meters, times seconds, frequencies Hz, angles radians. Display conversions explicitly tagged (e.g. GHz, mm, μT). No implicit factor of 2π, vacuum normalization or relative/absolute property ambiguity. Tensor components and convention only advanced; core eps_r>0, mu_r>0, sigma≥0 finite with bounded ranges declared per solver. User-visible validity statuses: OK, DOMAIN_ERROR, UNSUPPORTED, SINGULAR, NONCONVERGED, NUMERIC_FAILURE, RESOURCE_LIMIT, CANCELLED, PARTIAL. Invalid samples represented by null/mask and reason, never zero or arbitrary clipped physical values. A run with partial fields may be inspected but not mistaken for qualified final output.

In macroscopic SI, div D=rho_free, div B=0, curl E=-∂B/∂t, curl H=J_free+∂D/∂t. Core D=eps E, B=mu H, J_free=J_impressed+sigma E. Charge continuity ∂rho_free/∂t+div J_free=0. Distinguish initial conditions, imposed excitations and derived charge. No claim to evolve charge in a reduced polarization if source has a divergence not represented by the model. Energy for nondispersive, time-independent linear media u=0.5(E·D+B·H), S=E×H, ∂u/∂t+div S=-J_free·E. In a discrete scheme report the actually valid discrete energy, or mark collocated physical-energy estimate as approximate; do not require exact conservation from a naive interpolation of staggered samples. At an interface n points from region 1 to 2: n·(D2-D1)=rho_s, n·(B2-B1)=0, n×(E2-E1)=0 (no singular magnetic source), n×(H2-H1)=K_free. Field continuity tests must measure corresponding components, not compare entire vectors indiscriminately.

### 3.2 Analytic electrostatics

For homogeneous 3D medium eps, point charges q_i at r_i: phi(r)=Σ q_i/(4π eps |r-r_i|), E(r)=Σ q_i(r-r_i)/(4π eps |r-r_i|³). Use vectorized blocks and explicit source exclusion radius (0 means exact coincidence only); a positive mask radius marks a region not evaluated, not a regularized physical model. Never compute divergent terms and then sanitize them to zero. A 2D plot of the 3D solution is a slice, not a 2D line-charge solution. Uniform field E0 gives phi=-E0·(r-r_ref)+phi_ref. Electric dipole exact pair vs far-field approximation p=q d, phi≈p·rhat/(4π eps r²) with known far-field regime; compare error as d/r shrinks. For a finite difference estimate of -grad phi use scale-aware stencil and avoid singularity boundaries. Force qE uses external field only (self-term removed by source ID), potential energy for a pair q1q2/(4π eps r). Superposition valid only linear homogeneous law and declared boundary. Parallel ideal plates separation d, area A and neglect of fringing: E=V/d, C=eps A/d, U=0.5 C V². A per-length model multiplies by extrusion length only if explicitly supplied. Flux through a closed sphere equals q/eps for E in uniform material; free electric flux is through D. For finite quadrature report error and exclude singularities on surface. Field-line integration parameter is arc-length-like normalized direction, not particle dynamics; stop at source mask, low magnitude, domain exit or budget. Lines arbitrary seeds, count not physical flux unless explicit weighted construction.

### 3.3 Conservative electrostatic solver

2D domain Cartesian rectangle, cell-centered finite volume, unit out-of-plane length, piecewise constant positive scalar eps on cell centers, rho as volume density. Solve -div(eps grad phi)=rho. Each internal face has coefficient g=A_face/(d_L/eps_L+d_R/eps_R) with distances center-to-face and area per unit length. For uniform cells g uses harmonic eps, not arithmetic for normal flux. Outward displacement flux from L to R = g(phi_L-phi_R) C/m. For a Dirichlet face at known phi_b, distance center-to-face dx/2; add g_b to diagonal and g_b phi_b to RHS. For Neumann prescribe outward D flux density d_n C/m², add -A_face d_n to RHS; sign follows Σ outward flux=rho V. Invariant per cell Σ outward D flux - rho V=0. Core material rectangles aligned to cell faces; if snapping/rasterizing, preview realized grid geometry and record approximation, no implicit interpolation of eps. Electrode labels on boundary faces; internal conductor shapes advanced; no floating unknown voltage in core. Reject contradictory face assignments or uncovered boundaries. Gauge: each connected pure-Neumann component requires compatibility Σ rho V = Σ boundary prescribed flux, then fix one reference cell or zero mean with explicit reference; initially support single connected rectangle. For mixed Dirichlet/Neumann with at least one Dirichlet face SPD. Verify matrix symmetry, positive diagonal and M-matrix off-diagonal signs, solve sparse system; convergence status plus residual scale max(abs(rhoV),abs(face flux), declared abs floor) per face/cell. For pure Neumann after gauge, independently recompute dropped original equation and charge closure. Preserve boundary-face D separately from cell-center approximate E=-grad phi. At interfaces E normal may jump; face D is single oriented quantity; never divide face D by arbitrary average eps and call both side E. Output phi, face D_x/D_y, cell reconstructed E with method and validity, boundary flux by label, global closure and residual norms. Conductor free charge per length = negative outward flux from dielectric domain at electrode surface (normal from conductor into dielectric). Check sign: left electrode at positive voltage has E pointing right, dielectric outward normal left gives negative D flux, positive electrode charge. For two electrodes at ΔV with zero volume charge and no leakage, C'=Q_positive'/ΔV. Energy per length 0.5Σ internal faces g Δphi² + boundary Dirichlet g Δphi² for no prescribed Neumann flux; for general sources clarify energy approximation and use quadrature or identity under supported conditions. This is energy per length, not joules unless extrusion provided. For fixed potential, force from energy requires correct ensemble; not offered in A–F.

Manufactured solution on [0,Lx]×[0,Ly], constant eps, phi=V0 sin(πx/Lx)sin(πy/Ly), rho=eps π²(1/Lx²+1/Ly²)phi, Dirichlet zero. Compare center samples, grid N=16,32,64, relative L2 error and order p=log(e_h/e_h/2)/log 2; target p∈[1.8,2.2] on fixture. For layered dielectric x-normal parallel plates, exact D=ΔV/(d1/eps1+d2/eps2); use piecewise linear phi, harmonic face conductance and center exact values. Check displacement continuity, ratio of E magnitudes eps2/eps1 and series capacitance. A solution residual alone does not demonstrate continuum accuracy. Reject domain grid too coarse to represent requested thin material unless explicitly accepted and labeled underresolution.

### 3.4 Magnetostatics

Biot–Savart in infinite homogeneous linear medium: B=mu/(4π)∫ I dl'×(r-r')/|r-r'|³. Infinite straight wire current +z: B=mu I/(2πr) phihat with direction set by right-hand rule; on axis singular. Circular loop radius a current I, on z-axis B_z=mu I a²/[2(a²+z²)^(3/2)], sign determined by orientation. Off-axis use segmented closed polygon midpoint quadrature with explicitly approximate geometry and refinement; near filament mask, no unsupported closed-form claims. The closed polygon current is divergence-free in distribution; a single open current segment is only an explicitly labeled contribution, not a self-contained steady current distribution. On-axis compare n=32,64,128,256 loop approximations to analytic curve. Force q v×B using externally prescribed v and fields; no self-force; test dot(v,F)=0 within tolerance. Magnetic dipole moment m=I A n, far field model B=mu/(4πr³)(3(m·rhat)rhat-m), compare only far-field. H=B/mu in supported homogeneous cases. For general material B and H are different vectors/fields and magnetization is not silently ignored.

For translationally invariant 2D source J_z and A=A_z(x,y) zhat, B=(∂_y A_z,-∂_x A_z,0). curl H z = -div((1/mu) grad A_z)=J_z. Reuse scalar finite-volume assembler with coefficient nu=1/mu; appropriate SI and outward flux label (-nu ∂_n A_z), not electric D. Dirichlet A_z constant implies B_n=0 at boundary, not a claim of open space; Neumann derivative/flux corresponds to tangential H with sign set by tangent orientation. Gauge change A_z+C leaves B invariant where BC changed consistently; pure Neumann compatibility signed total current vs boundary circulation. A finite Dirichlet box around net nonzero current may alter field; describe boundary dependence and convergence with enlarged boxes rather than claim free-space equality. Discrete B from vertex or compatible face representation; if using scalar FV face flux directly, H tangential derived with orientation and B from material side; for divergence test construct B as discrete curl of a documented vertex A via edge differences (separate reconstruction); do not conflate reconstruction with FV conservation. Store both if computed, with distinct locations. Validate current balance Σ outward nu-grad flux=∫J_z dA and independent Ampere circulation. Magnetic energy per length = 0.5∫ B·H dA, or equivalent quadratic form under defined boundaries; approximate numerical quadrature labeled. Manufactured A_z=A0 sin(πx/Lx)sin(πy/Ly), J_z=(π²/Lx²+π²/Ly²)A_z/mu, validate same convergence with independent B formulas. No arbitrary magnetic vector potential gauge for full 3D promised initially.

### 3.5 Analytic waves, polarization and interfaces

Convention physical field Re{Ehat exp(i(k·r-ωt))}; frequency-domain general notation uses e^-iωt, spatial +ik·r. Peak phasor amplitudes, time average Poynting =0.5 Re(Ehat×Hhat*). In isotropic lossless medium v=1/sqrt(eps mu), Z=sqrt(mu/eps), |k|=ω/v, k·E=0, H=(khat×E)/Z. For linear/circular/elliptical polarization build orthonormal transverse basis (u,v,khat right-handed) and complex amplitudes; handedness depends on viewpoint and time convention, label axes and explicit trajectory rather than ambiguous RH/LH. E and H real instantaneous samples and phasor arrays distinct. Standing wave from two opposite traveling waves superposition; not a traveling wave at nodes. At normal incidence between lossless half-spaces, E amplitude r=(Z2-Z1)/(Z2+Z1), t=2Z2/(Z1+Z2), R=|r|², T=(Z1/Z2)|t|², R+T=1; sign of reflected H follows reversed propagation. T not |t|² alone. PEC limit reflected electric amplitude -1, tangential E=0. Time-domain interface fixture compares separated incident/reflected/transmitted pulse energies, accounting for time and impedance; no interpretation of overlapping standing fields as separate waves without decomposition. Oblique incidence and evanescent phenomena beyond core (G1). In lossy medium advanced use complex wavevector branch with attenuation for +direction and passive sigma; never use real power formula blindly.

### 3.6 Yee FDTD reference: 1D

Propagation along x, E_y on nodes i (integer times n), H_z on intervals i+1/2 (half times n+1/2). Maxwell curl signs: ∂H_z/∂t=-(1/mu)∂E_y/∂x, ∂E_y/∂t=-(1/eps)∂H_z/∂x - J_y/eps. Update H_{i+1/2}^{n+1/2}=H^{n-1/2}-dt/(mu dx)(E_{i+1}^n-E_i^n). Update E with negative difference of H and optional impressed current at time n+1/2. For sigma≥0 trapezoid conduction: a=(eps-sigma dt/2)/(eps+sigma dt/2), b=dt/(eps+sigma dt/2), E_new=a E_old+b[-(H_right-H_left)/dx-J_imp]. A core explicit nonconductive update is special case. Material eps placed at E nodes, mu at H nodes; for a material interface use explicitly documented native sampling; no subpixel accuracy claim. Periodic N E and N H, wrap differences exactly; PEC N+1 E (endpoints clamped zero) and N H, interior E difference. Dirichlet electric endpoints enforced at all times including initialization. Initialize H at half time from consistent analytic traveling wave or leapfrog half-step construction; reject mismatched shapes/invalid BC. Gaussian pulse may be initialized from E and H=-/+ relation depending on direction; exact discrete traveling wave only if proper numerical dispersion and stagger phase are used. A zero initial field with source is valid; a hard overwrite source is excluded from conservation qualification unless energy injection measured. Use additive impressed current with waveform/time support and documented physical dimensions. Source term can be negative/positive; negative work indicates extraction. No source on clamped PEC node. For positive nondispersive eps/mu, conservative CFL bound dt <= safety/(v_bound/dx), v_bound=1/sqrt(min eps * min mu) over native arrays, safety default 0.95, reject larger step. Do not base dt on mean refractive index. Source waveform band and grid resolution warning: default aim ≥20 cells per shortest in-medium wavelength, not guarantee; record actual bandwidth definition. Spatial and temporal resolution independent of output stride. Discrete dispersion in uniform region sin(ωdt/2)=S sin(k dx/2), S=v dt/dx. Validate using exact periodic discrete harmonic, not treating continuum phase as identical at finite grid. Time samples must label E_n and H_{n-1/2} (or H_{n+1/2}), not pretend both measured simultaneously. Centered interpolation for display and approximate physical flux/energy; preserve native arrays for diagnostics.

### 3.7 Yee 2D TMz reference

Invariant z, E_z (integer i,j,n), H_x at (i,j+1/2,n+1/2), H_y at (i+1/2,j,n+1/2). ∂H_x/∂t=-(1/mu)∂_y E_z; ∂H_y/∂t=+(1/mu)∂_x E_z; ∂E_z/∂t=(∂_x H_y-∂_y H_x-J_z-sigma E_z)/eps. Apply differences at native locations: Hx -= dt/mu_x * (Ez[i,j+1]-Ez[i,j])/dy; Hy += dt/mu_y * (Ez[i+1,j]-Ez[i,j])/dx; Ez update curl H with trapezoidal sigma as above. Use array axes (x,y) in numerical storage; browser matrix rows y, conversion explicit, never transpose scientific axes accidentally. PEC E_z=0 on outer boundary, periodic advanced only if both axes periodic with shape/wrap tests; A–F supports PEC box with internal dielectric rectangles, scalar positive eps/mu and bounded impressed J_z. No partially periodic faces in core. For N_x,N_y intervals PEC E shape (N_x+1,N_y+1), Hx (N_x+1,N_y), Hy (N_x,N_y+1); boundary H tangential and normal placements must follow update and not be arbitrarily zeroed. Hx rows along x boundaries may stay at zero if initialized consistent E boundary; Hy columns along y boundaries analogous. Bound dt≤safety/[v_bound sqrt(dx^-2+dy^-2)]. Test square-grid factor sqrt 2; reject a step stable in 1D but unstable in 2D. Source J_z with ∂z=0 is divergence-free in reduced domain, E_z divergence identically zero, no general rho evolution claim. B in-plane discrete divergence uses staggered differences at cell centers, curl-grad cancellation; check compatible initialization and lossless media. Discrete energy for zero impressed current, PEC and time-independent coefficients: for electric integer n and H half times, invariant modified energy U^n=0.5⟨E^n,eps E^n⟩+0.5⟨H^{n-1/2},mu H^{n+1/2}⟩ with matching weights and adjoint curl, ignoring out-of-plane length except per-length factor. Derive and verify implementation boundary weights so integration by parts holds; don't promise exact conservation using inconsistent quadrature. In periodic 1D fixture exact discrete energy to rounding. In PEC use interior E weights and face H weights aligned with discrete difference operator; boundary unused H modes may be fixed/zero or carry constant energy with explicit consistent weights. Conductive/source energy identity uses midpoint E average and same discrete curls, report signed work, nonnegative Joule term and closure; interpolate separately for physical Poynting. Discrete divergence residual computed native, not from color map gradients. Eigenmodes in homogeneous PEC box E_z∝sin(mπx/Lx)sin(nπy/Ly), m,n≥1; f=(v/2)sqrt((m/Lx)²+(n/Ly)²). Discrete dispersion sin²(ωdt/2)=v²dt²[sin²(kx dx/2)/dx²+sin²(ky dy/2)/dy²]; test both exact discrete mode and convergence toward continuum. 2D plots show cross-section per unit length and are not 3D radiation patterns.

### 3.8 Numerical quality policy

Use float64 and finite input/output checks with clear overflow handling. Constants, units, grid origin, physical dimensions, material maps, source sign, sampling, solver version, backend and tolerances in run manifest. Analytic near-zero tolerance abs+rel scale, not relative-only division by 0. Residual comparison independently recomputes original equations, with dimensional absolute floor and scale terms; default fixture normalized residual ≤1e-10 for direct sparse solve on moderate conditioned cases, but do not claim universal error. Manufactured scalar convergence target order ~2 on smooth uniform grids; interfaces and corners may reduce order. Wave phase comparison uses discrete mode exactly then continuum error under refinement; no generic accuracy guarantee from CFL alone. For long simulations monitor finite values and diagnostics every bounded stride; stop on nonfinite or hard limits, retain partial as labeled. No auto dt change without recorded chosen dt, no global time normalization in UI. Memory estimate includes all arrays, sparse matrix fill, snapshots and temporary copies; refuse over-budget before allocation. CPU reference default 256 MiB array budget, 512 MiB estimated overall worker budget, 2 million scalar cells upper hard limit (subject to estimate), 512×512 TMz intervals upper default, max 20,000 steps and max 200 saved frames for core default; overrides only within explicit configured hard caps, tested. Time budget is user-visible; cancellation checked between steps/blocks, sparse solver in isolated worker can be terminated; never report cancelled output as complete. No silent subsampling for numerical calculations; render LOD affects presentation only.

## 4. Architecture, data and interfaces

### 4.1 Topology lock

```mermaid
flowchart TD
  CLI[CLI] --> API[Typed experiment service]
  SDK[Python SDK] --> API
  UI[Local browser] --> HTTP[Loopback HTTP]
  HTTP --> API
  API --> VALID[Schema, units, domain and budget validation]
  VALID --> JOB[Isolated job and immutable snapshot]
  JOB --> STATIC[Analytic and scalar static solvers]
  JOB --> YEE[Yee 1D and TMz 2D]
  JOB -. advanced .-> EXT[Qualified optional adapters]
  STATIC --> CHECK[Independent residual and balance diagnostics]
  YEE --> CHECK
  EXT --> CHECK
  CHECK --> STORE[Result manifest and native arrays]
  STORE --> VIZ[Figure and frame compiler]
  STORE --> EXCHANGE[Versioned exchange and SDK]
  VIZ --> PUB[SVG PNG MP4]
  VIZ --> UI
```

Keep one Python distribution, no microservices, message broker, remote storage or mandatory database. Modules communicate through immutable typed values, not mutable global simulation state. Browser cannot bypass validators. Compute worker receives a frozen project and bounded configuration, writes to staging, and sends small progress messages. Solver functions never import web modules, renderers, CLI or optional engines at module load. Core service owns run state; renderer is pure consumer of a manifest and referenced arrays. Optional backend discovery happens explicitly at `doctor` or execution, never a package import that breaks the core. Build adapters against observed pinned APIs and declared capability tables, not guessed class names.

```text
AetherElectromagnetics/
  AGENTS.md CLAUDE.md README.md LICENSE NOTICE
  pyproject.toml constraints.txt requirements-lock/  # platform-specific locks
  scripts/install.ps1 install.sh wheelhouse.py smoke.py
  schemas/project-v1.json run-v1.json field-v1.json exchange-v1.json
  src/aetherelectromagnetics/
    __init__.py cli.py sdk.py errors.py constants.py units.py
    models/{project,geometry,material,source,boundary,run,field}.py
    io/{canonical,workspace,arrays,migrate,exchange}.py
    core/{registry,budget,service,worker,diagnostics}.py
    electrostatic/{analytic,fv,flux,capacitance}.py
    magnetostatic/{analytic,loop,az,diagnostics}.py
    waves/{analytic,yee1d,tmz2d,sources,probes,energy,dispersion}.py
    viz/{figure,fieldlines,scene,timeline,export,video}.py
    studio/{server,api,assets/}
    examples/                         # packaged JSON, generated data only
    adapters/                         # advanced optional modules G–L
  tests/{unit,reference,properties,adversarial,integration,browser,packaging}/
  fixtures/{analytic,manufactured,exchange,regression}/
  benchmarks/{run,workloads,report}/
  docs/{architecture,science-contracts,api,install,examples,limitations,verification}/
  evidence/{requirements,decisions,gates,experiments,claims}/
  .github/workflows/{ci,release,optional}.yml
```

Paths are proposed topology; create actual files with content only when implementing respective campaigns. Preserve existing layout when equivalent; record mapping in ledger. Use one test root and explicit pytest markers `reference`, `slow`, `browser`, `video`, `optional`, `gpu`. A–F build cannot require optional dependencies. Source distribution includes editable fixtures, schemas, static assets and their notices. Package scripts resolve paths relative to their location, not invocation directory. For scripts choose `scripts/install.sh`, `scripts/install.ps1` and console command `aetherem`. A file batch corresponds to each subcampaign and can be verified without resetting work. A branch checkpoint includes SHA, parent, exact commands, logs, open failures and downstream affected gates.

### 4.2 Project and result schema

Project directory `project.json`, `inputs/`, `runs/`, `figures/`; no run overwrites. Project UUID, revision integer, schema version, title, source and license declarations, coordinate system, model, solver, outputs, view and timeline are validated separately. Each material record has ID, relative or absolute values with explicit unit convention, validity/domain and source locator. Domain has dimensions, origin, interval counts or explicit analytic sample coordinates. Boundary faces have IDs, type, value, units, label. Sources have unique IDs, location or shape, physical density/total conventions, component, timing and mask. Every source's normalization is explicit: a volumetric current density is not a total amperage, a charge point is not a 2D line charge. Overlap rule for materials: core rejects overlapping region interiors; later priority model must be explicit. Source regions may overlap if additive and separately identified. Region bounds must align with realized grid or use an explicit snapped geometry revision. No path outside workspace, arbitrary expressions, URL dereferences, object arrays, pickle, executable plugin definition, embedded shell or network credentials. Schema rejects non-finite numerics and unknown required enum values; extension metadata is namespaced and cannot affect compute semantics without a versioned plugin admission.

Example editable project (illustrative schema target; actual implementation must validate it):

```json
{
  "schema_version": 1,
  "project_id": "4e006486-5a46-45cd-8b2f-b9f0b9871b42",
  "revision": 0,
  "title": "Layered capacitor cross-section",
  "model": {
    "kind": "electrostatic_fv2d",
    "coordinates": {"frame": "cartesian_xy", "unit": "m", "invariant_axis": "z"},
    "domain": {"origin_m": [0,0], "length_m": [0.02,0.01], "cells": [80,40]},
    "materials": [{"id":"vacuum","eps_r":1.0,"mu_r":1.0,"sigma_S_m":0.0},
                  {"id":"dielectric","eps_r":4.0,"mu_r":1.0,"sigma_S_m":0.0}],
    "background_material": "vacuum",
    "regions": [{"id":"slab","kind":"rectangle","bounds_m":[0.01,0.0,0.02,0.01],"material_id":"dielectric"}],
    "sources": [],
    "boundaries": {"xmin":{"kind":"potential","value_V":10,"label":"positive"},
                   "xmax":{"kind":"potential","value_V":0,"label":"reference"},
                   "ymin":{"kind":"normal_D","value_C_m2":0},
                   "ymax":{"kind":"normal_D","value_C_m2":0}}
  },
  "solver":{"method":"fv_direct","dtype":"float64","constant_set":"educational_mu0_v1"},
  "outputs":{"fields":["phi","D_faces","E_centers"],"diagnostics":["charge_balance","capacitance_per_m"]},
  "provenance":{"kind":"synthetic_analytic_fixture","license":"CC0-1.0"},
  "view":{"theme":"scientific_light","show_materials":true}
}
```

Use stable canonical JSON encoding (sorted keys, UTF-8, strict finite numbers, versioned normalization; no claim RFC 8785 unless actually implemented). Hash both raw bytes and canonical semantic model separately where useful. Run fingerprint includes canonical compute inputs, backend/version, constant set, solver settings, numerical environment and seed; presentation edits do not invalidate scientific result unless selecting a derived analysis that changes data. Store `run.json` with `run_id`, project revision, fingerprint, status, timestamps (UTC), elapsed time, backend, requested and realized geometry, source/boundary map, diagnostics and artifact inventory SHA-256. Arrays in NPZ without pickle, manifest gives shape/dtype/axis names, coordinate offsets, times, units, masks, compression and checksums; inspect zip member sizes before load. Complex arrays advanced represented native complex NPZ with explicit real/imag columns for CSV; JSON uses `{real,imag}` only under defined schema. Use `null` for undefined scalars, paired status. Preserve native Yee placement in arrays (`x_m`, `y_m`, `time_s`, `time_offset_s`, axis order). For FV face arrays orientation and boundary signs are explicit. Scientific export never relies on rendered pixels or interpolated labels to recover values. Atomic write temp in same filesystem, fsync where appropriate, validate and rename; manifest publication last; partial/cancelled runs identifiable and never accepted as complete. Save project uses expected revision, reject lost update; no unsafe concurrent writes. Backup and migration copy-on-write, validate before publication; reject future schema with clear upgrade message.

### 4.3 Python SDK and CLI

Public typed functions (implementation may use frozen dataclasses/Pydantic; names below contractual unless existing equivalent documented):

```python
from aetherelectromagnetics import (
    load_project, validate, solve, evaluate_points, load_run,
    export, make_figure, sweep, capabilities,
)
p = load_project("capacitor/project.json")
report = validate(p)              # domain issues, budget, realized parameters
run = solve(p, workspace="capacitor")
assert run.status == "OK"         # still inspect model limitations and diagnostics
export(run, "npz", "fields.npz")
make_figure(run, "potential_and_flux", "plate.svg")
```

`evaluate_points(model, points_m)` only analytic and explicitly supported interpolation of stored fields; returns component masks and coordinate metadata. `solve` returns result and diagnostics, never raises for ordinary domain validation except typed exception at convenience boundary; programmatic result status must distinguish unsupported from numerical failure. `sweep(project, parameter_path, values, budget)` produces child run IDs and per-case status; no invalid sample coerced to zero. `capabilities()` returns backend IDs, supported modes, platform, available versions and missing dependency reason. SDK should not bind sockets. CLI commands:

```bash
aetherem doctor --json
aetherem examples list
aetherem new capacitor --template layered-capacitor
aetherem validate capacitor/project.json
aetherem solve capacitor/project.json --workspace capacitor
aetherem inspect capacitor/runs/RUN_ID/run.json
aetherem export capacitor/runs/RUN_ID/run.json --format npz --out fields.npz
aetherem plot capacitor/runs/RUN_ID/run.json --preset potential-and-flux --out plate.svg
aetherem sweep capacitor/project.json --parameter model.domain.cells --values '[[20,10],[40,20],[80,40]]'
aetherem frames capacitor/runs/RUN_ID/run.json --out frames --fps 30
aetherem video frames/manifest.json --out wave.mp4
aetherem serve --workspace . --host 127.0.0.1 --port 8772
```

`RUN_ID` denotes a returned actual ID, not hardcoded literal in tests. JSON CLI mode machine readable on stdout, logs stderr; exit 0 success, 2 invalid/domain, 3 unsupported dependency, 4 nonconverged/numerical failure, 5 resource/cancel, 6 I/O conflict. `doctor` reports Python, platform, wheel versions, ffmpeg/ffprobe, available methods, optional adapters, and workspace write probe; it does not install or download. No automatic network during run. CLI and SDK numerical parity at same inputs and backend; compare semantic fields and tolerances, not timestamps. `serve` loopback by default, no broad network binding in initial release, random session token for mutating endpoints, exact Origin/Host validation, no permissive CORS, no absolute arbitrary file paths. This is a local single-user boundary, not enterprise auth. APIs GET `/api/v1/capabilities`, `/examples`, `/projects/{id}`, `/runs/{id}`, `/runs/{id}/fields/{field}` (bounded slices); POST `/projects`, `/projects/{id}/validate`, `/projects/{id}/runs`, `/runs/{id}/cancel`, `/runs/{id}/exports`; PUT project expected revision. Job poll status `QUEUED/RUNNING/CANCELLING/terminal`, request ID, progress phase and counts, separate physical simulation time from wall time. No false ETA. Limit request size and output array size; browser preview downsample annotated. Structured errors field path, code, human message, safe details; do not leak local filesystem or tracebacks to browser. HTTP 409 stale revision, 422 invalid model, 413 budget, 503 backend unavailable where applicable.

### 4.4 Interactive workstation and visual system

Three-column desktop workspace: left gallery and project tree with source/material/BC groups, center multi-tab physical field canvas, right inspector with units and domain validation. Bottom time/probe strip and diagnostic drawer; responsive stacking for narrow screens. Layout at 1280×800 and 1920×1080 tested. Top toolbar New/Duplicate/Save/Run/Cancel/Export with accessible names and keyboard focus; run status, solver and model dimension always visible. Light/dark scientific themes, colorblind-aware sequential maps (viridis/cividis) for magnitude, diverging centered zero for signed components, cyclic map only for phase. Fixed common scale when comparing revisions; user can explicitly autoscale but label range and clip count. Field arrows vector direction and selectable length encoding (constant normalized or magnitude, legend); no arrow sampling that changes data. Geometry outline, material boundary, source symbols and electrode labels must be visually distinguishable; show actual grid when requested. Surface plot optional for phi with 2D contours default. Colorbar actual units and range; no unlabeled color gradients. Use physical axis aspect ratio by default; exaggeration explicit. Invalid masks hatched/neutral, not the zero-value color. Streamlines computed on supported valid interpolation with normalized direction and termination; use deterministic seed points and disclose interpolation. Probe location snaps only on explicit request; show requested coordinate, sampled native coordinate and interpolation method. In wave view show time index, dt, current boundary, probe traces E/H at native times, energy drift/work/loss and CFL ratio. Allow scrub, playback, step and loop over recorded states; if frames interpolate, badge `interpolated visualization` and do not provide fake native diagnostics. Time-series plot labels real time, frequency spectrum requires window, sampling interval and FFT normalization; initial D5 wave comparison may use analytic phase and probes without full spectral instrument until H.

Canonical output from Matplotlib CPU Agg/SVG. Avoid browser screenshots as scientific vector exports; use same frozen arrays, extent and scale. Define style profiles scientific_light, scientific_dark, textbook_monochrome, presentation with font fallback and contrast. Test axis tick formatting at nano/micro/milli units and negative values. Export SVG without external resources/scripts, PNG RGBA optional, 300 dpi publication or exact pixel profile; default 1280×720 and 1920×1080 video. Figure manifest contains font/style, crop, units, data hash, scales, panel layout, interpolation policy, field selection, time. MP4 pipeline fixed fps integer or explicit rational, frame timeline maps presentation time to observed data index by hold or labeled interpolation. Native simulation dt not video frame dt. Generate `frame_%06d.png` sequentially, check dimensions, hashes, expected indices and number of frames. FFmpeg subprocess argument list, no shell; H.264 yuv420p even dimensions, no overwrite without flag, ffprobe frame count/duration and size, check first/middle/last frames, publish only after validation. If FFmpeg absent preserve frames, report unsupported MP4; no fake file. Advanced timelines allow synchronized panels and keyframe annotations, not invented simulation data.

### 4.5 Editable initial gallery and fixture ownership

| Template | Primary model | Visible/quantitative result |
|---|---|---|
| charge-and-dipole | 3D Coulomb slice | signs, masks, pair superposition, dipole comparison |
| uniform-field | analytic | linear potential and constant E |
| layered-capacitor | FV | harmonic flux, C' and energy/length |
| poisson-manufactured | FV | three-grid refinement and signed balance |
| wire-field | analytic | inverse radius, right-hand arrows |
| loop-axis | Biot–Savart | analytic vs quadrature error |
| current-box | A_z FV | B orientation, current closure |
| polarized-wave | analytic | instantaneous vector and phasor axes |
| dielectric-interface | analytic | signed reflection and R+T |
| periodic-mode | Yee1D | discrete phase, exact modified energy |
| pec-cavity | Yee1D | nodes, reflection, bounded field |
| tmz-cavity | Yee2D | sine mode and discrete divergence |
| tmz-pulse | Yee2D | source, actual wavefront and probe |
| conductive-decay | Yee1D | uniform E decay, positive Joule heating |

Every example is JSON and derived synthetic data generated by documented commands; include README describing assumptions, analytic reference and invalid parameter changes. No gallery screenshot counted as implemented if computation fails. Fixtures separate exact analytic data from output from current solver; do not regenerate expected values from the code under test. A–F include at least these 14 projects and 4 canonical publication presets (potential/flux, magnetic comparison, propagation/energy, cavity convergence). Advanced examples include absorbing-layer reflection, Lorentz resonance, waveguide cutoff, mesh eigenmode, coupled thermal map, and uncertainty sweep; each is owned by appropriate G–L package.


## 5. Campaign execution graph — 60 mandatory work packages

Each work package below is a bounded implementation batch, not a claim of existing code. Dependencies are hard prerequisites; validate their evidence on the actual branch before starting. Common completion protocol: implement the specified real code, add independent tests and a focused regression reproducer, run applicable checks, capture exact revision/environment/commands and results, record failed attempts and unresolved gates, then advance. All package gates begin OPEN. Preserve failed witnesses. No release acceptance from a generated fixture alone. A–F is the core release; G–L requires F5 and all listed predecessors. Optional backend gates require actual execution in a supported environment, or remain UNVERIFIED; no silent waiver.

### Campaign A — Foundation and scientific contracts

#### A1 — Repository and offline foundation

**Dependencies:** None (inspect target before changes).

**Implementation:** Inspect actual target and AGENTS; reconcile existing code before scaffolding. Establish Python 3.11/3.12 packaging, locked dependencies, scripts and core-only extras; choose Apache-2.0 for new code only if no conflicting existing license. Record platform wheel hashes and upstream licenses. No paid or remote runtime.

**Deliverables:** pyproject, locks, scripts, LICENSE/NOTICE, ADR-001, environment smoke tests.

**Acceptance:** Installed wheel imports without checkout on Windows and Ubuntu; doctor reports absent optional packages without failing; network-denied core smoke completes; no implicit network downloads.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/a1/` with source revision and exact commands; update ledger only from observed evidence.

#### A2 — Typed SI and validation

**Dependencies:** A1.

**Implementation:** Implement frozen material, geometry, source, BC, solver and coordinate schemas. Normalize SI quantities at boundary; preserve explicit units and constant-set version. Validate shape, sign, finite values, rectangular alignment and incompatible combinations before allocating. No user expressions executed.

**Deliverables:** models, units/constants, schemas, schema tests.

**Acceptance:** Round trip layered-capacitor model with exact semantic fields; reject negative eps/mu, NaN, nonaligned material, contradictory BC, invalid sigma and unrecognized units; c² eps0 mu0 agrees to 2e-15 relative.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/a2/` with source revision and exact commands; update ledger only from observed evidence.

#### A3 — Immutable workspace and provenance

**Dependencies:** A2.

**Implementation:** Separate editable projects from frozen runs; canonical hashing, revision compare-and-swap, staging and atomic publication. NPZ native fields with allowlisted numeric dtype, shape, axes, units, location and masks; validate member count and uncompressed bytes before opening. Preserve raw provenance and input fingerprint.

**Deliverables:** workspace, arrays, manifest, migrations, crash tests.

**Acceptance:** Save conflict leaves prior revision intact; corrupted hash and oversized archive rejected; interrupted write never yields complete run; load reproduces array values, masks and native axes without pickle.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/a3/` with source revision and exact commands; update ledger only from observed evidence.

#### A4 — Unified service, CLI and SDK

**Dependencies:** A2,A3.

**Implementation:** Implement method registry, capability declarations, typed service interface, documented CLI exit codes and SDK exports. Enforce budget before compute and isolate execution in spawned worker; progress queue bounded, cancel cooperative then terminate safely. Actual algorithms register only when implemented, not mocked.

**Deliverables:** core/service, worker, cli, sdk, capabilities.

**Acceptance:** Real analytic or validation smoke via both paths; failure codes match; cancellation leaves no OK manifest; SDK does not bind network; reject unknown methods and oversize arrays. Extend coverage as B–D land.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/a4/` with source revision and exact commands; update ledger only from observed evidence.

#### A5 — Scientific verification skeleton

**Dependencies:** A2,A3,A4.

**Implementation:** Establish reference fixture IDs and tolerances independent of production implementation; test status transitions and result shape, units and mask propagation. Property tests for coordinate scaling, signed quantities and array serialization; ledger links each R-ID to gate and artifact.

**Deliverables:** fixtures, pytest markers, evidence ledger, test utilities.

**Acceptance:** At least 12 validation/IO adversarial cases and 10 round trips; malformed, future and incomplete manifests rejected; every R01–R12 has planned owner and gate; no scientific PASS before respective code exists.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/a5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign B — Electrostatic laboratory

#### B1 — Coulomb and uniform-field models

**Dependencies:** A2,A4,A5.

**Implementation:** Implement vectorized blockwise point charge and uniform field evaluation in homogeneous 3D, including signed charges, external-force evaluation and singularity masks. Restrict 2D views to labeled 3D slices; scalar potential reference explicit.

**Deliverables:** electrostatic/analytic, charge and uniform templates.

**Acceptance:** Reference F01–F03 pass; pair superposition and rigid rotation covariance over 50 seeded cases; coincident probe masked, not zero; charge sign reverses field/potential; memory bounded by configured block size.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/b1/` with source revision and exact commands; update ledger only from observed evidence.

#### B2 — Dipoles, flux and field-line geometry

**Dependencies:** B1.

**Implementation:** Exact two-charge dipole and far-field expression, finite-difference gradient comparator and closed-surface D flux via documented quadrature. Integrate field lines from explicit seed list using bounded step, stop at mask/domain/low field. Compute external force without self term.

**Deliverables:** fieldlines, analytic diagnostics, dipole example.

**Acceptance:** F04–F05 pass; far-field relative error decreases as separation/r shrinks; sphere flux converges toward q, not q/eps for D; field-line path terminates by budget, mask or boundary; zero field gives explicit stop.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/b2/` with source revision and exact commands; update ledger only from observed evidence.

#### B3 — Conservative variable-permittivity FV

**Dependencies:** A2,A4,A5,B1.

**Implementation:** Implement sparse cell-centered -div(eps grad phi)=rho with harmonic face conductance, half-cell Dirichlet and signed Neumann flux. Validate pure Neumann compatibility, choose explicit gauge, recheck dropped row. Use direct SciPy sparse solver, memory guard and typed solver failures.

**Deliverables:** electrostatic/fv, assembly tests, manufactured example.

**Acceptance:** F06–F08 pass; matrix symmetric and internal off-diagonals nonpositive; normalized original residual <=1e-10 on fixtures; incompatible pure Neumann rejected; smooth 16/32/64 grid slope >=1.8 using L2 error.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/b3/` with source revision and exact commands; update ledger only from observed evidence.

#### B4 — Electrodes, energy and interface diagnostics

**Dependencies:** B3.

**Implementation:** Reconstruct oriented face D, material-sided normal E and explicitly approximate center E. Sum charge per electrode with correct sign, closure, C per unit length only for eligible source-free two-terminal models and compatible boundary insulation. Provide quadratic field-energy identity with stated quadrature.

**Deliverables:** flux, capacitance, layered capacitor example.

**Acceptance:** F09–F10 pass; layered eps contrast 4:1 yields D continuous and normal E ratio 4; C' agrees series formula within 1e-9 relative for aligned cells; positive electrode positive charge; invalid two-terminal extraction rejected.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/b4/` with source revision and exact commands; update ledger only from observed evidence.

#### B5 — Electrostatic qualification

**Dependencies:** B1,B2,B3,B4.
**Implementation:** Run separate analytic and FV differential checks, generate residual maps and convergence data. Test dimensions, translation, anisotropy rejection, extreme contrast, incompatible flux, tiny source separation, cancellation and gauge invariance. Freeze actual oracle results with revision and input hashes.

**Deliverables:** electrostatic qualification report, regression fixtures.

**Acceptance:** All F01–F10 executed against production; at least 50 seeded charge/flux/metamorphic cases and 3-grid manufactured evidence; test pure-Neumann gauge by changing pinned reference; no silent result on failed residual or budget.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/b5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign C — Magnetostatic laboratory

#### C1 — Straight wire and uniform magnetic field

**Dependencies:** A2,A4,A5.

**Implementation:** Compute infinite wire B and H with signed current, axis orientation and explicit singular mask. General wire coordinate basis normalized and nonzero; test right-hand direction and force qv×B using externally prescribed velocity. Uniform B is a separate analytic model.

**Deliverables:** magnetostatic/analytic, wire-field template.

**Acceptance:** F11–F12 pass; inverse-radius law and sign reversal within 1e-12 relative; B·F and v·F near zero scaled; wire-axis probe masked; zero current yields defined zero off axis.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/c1/` with source revision and exact commands; update ledger only from observed evidence.

#### C2 — Closed current loop and magnetic dipole

**Dependencies:** C1.

**Implementation:** Implement closed circular loop polygon midpoint Biot–Savart quadrature, bounded segment count and filament mask. Compare axis analytic result with polygon refinement; record geometry approximation and far-field dipole limit, not a closed-form off-axis result.

**Deliverables:** loop.py, loop-axis example, convergence plot.

**Acceptance:** F13–F14 pass; 32/64/128/256 segment errors decrease with measured order >=1.8 away from filament; reverse orientation reverses B; reject zero radius and invalid segment counts.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/c2/` with source revision and exact commands; update ledger only from observed evidence.

#### C3 — Scalar magnetostatic A_z solver

**Dependencies:** B3,C1.

**Implementation:** Reuse FV assembly with reluctivity 1/mu and J_z RHS; new magnetic names and units for flux. Derive B=(d_y A,-d_x A,0) with documented location and separate compatible curl reconstruction. Require boundary and gauge semantics; expose finite box limitations.

**Deliverables:** magnetostatic/az, current-box and manufactured fixtures.

**Acceptance:** F15–F16 pass; 3-grid A_z L2 order >=1.8 for constant mu smooth case; original signed current balance <=1e-10 scaled; changing gauge leaves reconstructed B within tolerance; no mislabeled D fields.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/c3/` with source revision and exact commands; update ledger only from observed evidence.

#### C4 — Magnetic energy, Ampere and visualization diagnostics

**Dependencies:** C2,C3.

**Implementation:** Evaluate H using appropriate side material, oriented tangential fields, Ampere loop integral for supported analytic or grid-aligned cases. Report magnetic energy per length with eligibility and quadrature method; no false exactness from generic field interpolation.

**Deliverables:** magnetostatic/diagnostics, circulation and energy fixtures.

**Acceptance:** F17 passes; uniform or wire circular Ampere integral yields I within quadrature tolerance; energy nonnegative for passive mu; reverse current changes field sign but leaves energy unchanged; boundary sensitivity displayed.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/c4/` with source revision and exact commands; update ledger only from observed evidence.

#### C5 — Magnetostatic qualification

**Dependencies:** C1,C2,C3,C4.

**Implementation:** Build independent axis-loop quadrature and manufactured comparators; run signed current, near-wire masks, rectangular axes, mu contrast, gauge and divergence reconstruction tests. Use distinct test path for native circulation and plotted interpolated vectors.

**Deliverables:** magnetic evidence report, property/adversarial tests.

**Acceptance:** All F11–F17 pass against engine; 40 seeded orientation and scaling cases; 3-grid errors and circulation balance archived; verify divergence of compatible reconstruction at roundoff scale, not generic center gradients.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/c5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign D — Maxwell waves and reference Yee FDTD

#### D1 — Analytic Maxwell waves and interface

**Dependencies:** A2,A4,A5.

**Implementation:** Implement plane/standing wave, transverse polarization basis, peak phasors and signed normal-incidence reflection/transmission. Label propagation and time convention; keep instantaneous versus phasor values separate. Handle PEC limiting case explicitly.

**Deliverables:** waves/analytic, polarized-wave and dielectric-interface examples.

**Acceptance:** F18–F20 pass; transverse fields, E/H impedance, R+T=1 for 40 seeded positive impedances; identical media r=0, PEC r=-1; circular trajectory correct sign in declared axes.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/d1/` with source revision and exact commands; update ledger only from observed evidence.

#### D2 — Periodic and PEC Yee1D lossless

**Dependencies:** A2,A4,D1.

**Implementation:** Implement native E_y/H_z leapfrog arrays and staggered initialization. Support uniform or declared sampled nondispersive media, periodic wrap and PEC ends. Validate shape and conservative CFL, native offsets and observation stride. Use periodic discrete harmonic oracle.

**Deliverables:** waves/yee1d, periodic-mode and pec-cavity templates.

**Acceptance:** F21–F23 pass; periodic single-mode field agrees within 1e-10 scaled over 100 steps; modified energy drift <=1e-10 relative on well-scaled fixture; reject dt above bound; PEC endpoints exactly zero.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/d2/` with source revision and exact commands; update ledger only from observed evidence.

#### D3 — Impressed currents and passive conduction
**Dependencies:** D2.

**Implementation:** Add midpoint current waveform and trapezoidal conductivity update on E native support. Separate signed source work from nonnegative Joule term and boundary flux; record midpoint convention. Reject PEC endpoint excitation and nonfinite/material/time inputs. Include source-free uniform conductive decay.

**Deliverables:** waves/sources, energy, conductive-decay fixture.

**Acceptance:** F24–F25 pass; analytic discrete uniform decay matches a^n within 1e-10; Joule term nonnegative and balance closes within 1e-9 scaled on bounded fixture; zero sigma reproduces D2; no source overwrites.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/d3/` with source revision and exact commands; update ledger only from observed evidence.

#### D4 — PEC rectangular TMz Yee2D

**Dependencies:** A2,A4,D2,D3.

**Implementation:** Implement staggered Ez,Hx,Hy on physical xy grid, rectangular dx/dy, dielectric masks and bounded J_z; preserve axes, native times and divergence. Adjoint curl differences with fixed PEC E; enforce conservative 2D CFL and support exact discrete cavity initialization.

**Deliverables:** waves/tmz2d, tmz-cavity and tmz-pulse templates.

**Acceptance:** F26–F28 pass; rectangular mode matches discrete frequency within 1e-8 scaled; modified energy drift <=1e-9 in lossless cavity; native div B residual <=1e-10 scaled; reject 1D-only stable timestep on 2D grid.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/d4/` with source revision and exact commands; update ledger only from observed evidence.

#### D5 — Wave diagnostics and qualification

**Dependencies:** D1,D2,D3,D4.

**Implementation:** Implement probe time histories, separate physical interpolation and discrete energy/work diagnostics, dispersion and resolution warning. Compare exact discrete harmonics and continuum convergence; verify pulse behavior on a closed PEC domain without inventing outgoing boundaries.

**Deliverables:** probe arrays, dispersion report, wave tests.

**Acceptance:** F18–F28 pass against actual code; 3-grid continuum phase error order >=1.8 at fixed CFL; uniform medium and rectangular-grid axis tests; source work closure, invalid timestep and cancellation adversaries included.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/d5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign E — Interactive workstation and publishing

#### E1 — Interactive project editor

**Dependencies:** A3,A4,B5,C5,D5.

**Implementation:** Build local loopback UI with gallery, validated materials, domain, sources and BC editor; revision-aware save, duplicate and run/cancel. Bind controls to real API and disable unsupported mode combinations with reason. Distinguish stale results from current edits.

**Deliverables:** studio assets, API, browser workflows.

**Acceptance:** Browser creates, edits, saves, reopens and runs each model family; stale save returns 409 and preserves disk state; invalid edit visible and no compute launch; no external asset requests.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/e1/` with source revision and exact commands; update ledger only from observed evidence.

#### E2 — Field canvas, probes and comparison

**Dependencies:** E1,B5,C5,D5.

**Implementation:** Implement potential/field panels, material outlines, arrows, contours, mask, physical aspect, native time and point probe. Compare frozen results with common scale; disclose render-only decimation and native-to-view interpolation. Keyboard and narrow-screen operation.

**Deliverables:** field canvas, inspector, time drawer, browser tests.

**Acceptance:** Actual numeric values match SDK at 12 known probes, axes/units correct on rectangular grid; masks not zero-colored; common scales equal; 1280×800 and 1920×1080 screenshots show unclipped labels and focus controls.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/e2/` with source revision and exact commands; update ledger only from observed evidence.

#### E3 — Publication figures and data

**Dependencies:** A3,E2.

**Implementation:** Use Matplotlib SVG/Agg to generate four named presets and CSV/NPZ/JSON scientific data. Output units, scale, hashes, masks and time; validate SVG safety, physical aspect, output dimensions and transparent PNG. No screenshot masquerading as vector figure.

**Deliverables:** viz/figure, export, manifests, publication gallery.

**Acceptance:** All four real presets render from frozen arrays; numeric export reload matches native values and mask; SVG has no script/external ref; PNG size and colorbar units verified; figure manifest resolves actual source hashes.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/e3/` with source revision and exact commands; update ledger only from observed evidence.

#### E4 — Authentic timeline and video

**Dependencies:** E2,E3.

**Implementation:** Implement playback of observed data and frame compiler with separate presentation fps and physical dt. Hold or explicit visual interpolation, annotations, deterministic frame order; use FFmpeg argv, ffprobe and atomic publish. Preserve frames if encoder unavailable.

**Deliverables:** timeline, video, frame manifest, gallery clips.

**Acceptance:** Produce 6 s at 30 fps (180 frames) 1280×720 from actual TMz run; probe decoded count/duration within 1 frame, inspect first/middle/last; absent FFmpeg yields UNSUPPORTED with valid frames; cancellation no complete MP4.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/e4/` with source revision and exact commands; update ledger only from observed evidence.

#### E5 — Editable scientific experiments and sweeps

**Dependencies:** E1,E2,E3,E4.

**Implementation:** Ship 14 editable projects listed in §4.5, parameter sweep with budget, per-child result and comparison, clear model assumptions and reference links. Provide four presets and two editable video demonstrations; no network data.

**Deliverables:** examples, experiment runner, tutorials.

**Acceptance:** Every template validates and runs from installed package; at least 3 sweeps (eps, dx, wave frequency) produce distinct immutable runs; invalid child explicitly marked; all 14 gallery entries can be edited in browser and exported.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/e5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign F — Initial release qualification
#### F1 — Native install and runtime qualification

**Dependencies:** A1,E5.

**Implementation:** Finalize installers resolving their own paths, lock/wheelhouse workflow for Python/platform pairs, doctor and no mandatory GPU. Test path with spaces and Unicode, clean venv, package assets, missing FFmpeg and offline core. Record all tool versions.

**Deliverables:** install scripts, locks, wheel, install docs.

**Acceptance:** Clean Windows and Ubuntu Python 3.11/3.12 wheel install, network-denied doctor/solve/plot; FFmpeg lane validates MP4 both OS; no editable checkout leakage or environment mutation outside project.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/f1/` with source revision and exact commands; update ledger only from observed evidence.

#### F2 — Portable SDK and ecosystem exchange

**Dependencies:** A4,A3,E5.

**Implementation:** Define neutral field and experiment exchange schemas with physical coordinates, native placement, units, hashes and source IDs. Implement import/export round trips and capabilities handshake, with circuit lumped parameter and Scholar evidence packet. Native adapters only when observed contracts tested.

**Deliverables:** exchange schema, adapter docs, round-trip fixtures.

**Acceptance:** At least electrostatic C', thermal loss map and wave probe exchange validate; tampered units/hash rejected; consumer mock validates neutral schema but never counts as native integration; CLI/SDK parity from wheel.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/f2/` with source revision and exact commands; update ledger only from observed evidence.

#### F3 — Independent integrated scientific verification

**Dependencies:** B5,C5,D5,E5,F1,F2.

**Implementation:** Run production fixtures via external reference harness and independent residual checks; property/adversarial suites; browser and install matrix. Check sign, units, stability, finite arrays, singularities and physics conservation; mutation tests deliberately reverse curl sign, arithmetic interface and CFL bound.

**Deliverables:** test logs, residual arrays, coverage and mutation report.

**Acceptance:** Every F01–F28 engine reference gate passes; all 3 named mutations caught; no unreviewed skipped hard test; every core R-ID maps to actual logs; all release CI jobs green on exact candidate revision.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/f3/` with source revision and exact commands; update ledger only from observed evidence.

#### F4 — Performance, licenses and release artifacts

**Dependencies:** F1,F3.

**Implementation:** Benchmark analytic block, FV sparse and 1D/TMz stepping plus rendering using fixed workloads and CPU metadata; separate setup/solve/IO. Audit licenses/asset provenance and SBOM, wheel content and archive. Preserve raw timings, failures and peak memory.

**Deliverables:** benchmark harness, raw data, SBOM, NOTICE, wheel.

**Acceptance:** Measure defined §7 workloads with five repetitions; report medians, tails, memory and failures; no unsupported speedup; core dependencies and assets have exact licenses; artifacts hashes verified.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/f4/` with source revision and exact commands; update ledger only from observed evidence.

#### F5 — A–F release gate

**Dependencies:** F2,F3,F4.

**Implementation:** Reconcile 30 subcampaigns and requirement ledger, read independent checks and inspect actual rendered gallery/video. Publish candidate evidence manifest with current commit, platform and open limitations; no automatic merge/release. Stop if hard gate not verified.

**Deliverables:** release checklist, evidence dossier, release notes.

**Acceptance:** All A1–F5 gates verified or explicitly user-accepted deviations; no optional advanced dependency needed; no unverified backend presented as available; full CI on candidate and final post-integration revision required before qualification.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/f5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign G — Advanced waves, absorption and dispersion

#### G1 — Oblique interfaces and complex waves

**Dependencies:** F5.

**Implementation:** Add TE/TM oblique plane-wave Fresnel coefficients, total internal reflection and evanescent wave branch using exp(i k·r-iωt). Define incident/reflected/transmitted bases explicitly; power uses normal time-averaged flux. Restrict passive isotropic half spaces.

**Deliverables:** waves/fresnel, angle sweep template.

**Acceptance:** At normal angle matches D1 convention; Brewster TM reflection near zero for nonmagnetic n1=1,n2=1.5; TIR normal transmitted power zero within 1e-10 scaled; passive complex branch decays, no gain.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/g1/` with source revision and exact commands; update ledger only from observed evidence.

#### G2 — Absorbing boundaries and reflection instrument

**Dependencies:** D5,F5.

**Implementation:** Implement first-order Mur in 1D homogeneous boundary neighborhood and validated convolutional PML for 1D/TMz as a separately qualified backend. State recurrence and auxiliary units, grade profile, terminate at PEC beyond absorbing region. Measure isolated reflected pulse against large-domain baseline.

**Deliverables:** waves/absorbing, reflection rig, source-free tests.

**Acceptance:** Mur at Courant 1 on uniform grid matches outgoing discrete wave; PML reflected/incident energy <=1e-3 in predeclared normal-incidence pulse fixture and lower than PEC; report oblique/band limitations and stability; no claim perfect absorption.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/g2/` with source revision and exact commands; update ledger only from observed evidence.

#### G3 — Passive Debye and Lorentz material models

**Dependencies:** D3,G2.

**Implementation:** Add explicit auxiliary differential equations for polarization; enforce positive relaxation/resonance parameters and passive strength/damping, stability guard derived for selected integrator. Frequency-domain susceptibility under declared phasor sign; separate stored polarization energy and dissipation.

**Deliverables:** waves/dispersion_material, material schema v2, resonance examples.

**Acceptance:** Independent complex susceptibility checks at three frequencies; loss sign agrees passive convention; refine dt to show prescribed temporal order; zero-strength model recovers nondispersive solver; reject unstable parameters rather than clip.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/g3/` with source revision and exact commands; update ledger only from observed evidence.

#### G4 — Spectral probes and scattering

**Dependencies:** G1,G2,G3.

**Implementation:** Implement FFT window/coherent gain, time gating, reference normalization, complex S11/S21 at specified planes for bounded 1D normal modes, phase de-embedding only in homogeneous region. Guard denominator and spectral leakage; label window and units.

**Deliverables:** waves/spectra, scattering sweep.

**Acceptance:** Known sinusoid amplitude/frequency within stated bin tolerance; two-port lossless slab power closure within 2% over declared passband and grid; zero reference bins masked; repeat with doubled window and resolution.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/g4/` with source revision and exact commands; update ledger only from observed evidence.

#### G5 — Advanced wave qualification

**Dependencies:** G1,G2,G3,G4.

**Implementation:** Separate numerical reflection from physical interface reflection; run large-domain reference and convergence, passive ADE energy accounting, long bounded runs, spectrum normalization tests. Document unsupported parameter ranges and freeze independent reference data.

**Deliverables:** G evidence, absorber and material regressions.

**Acceptance:** All G gates executed; at least 3 frequencies and 3 resolutions, include grazing/unstable adversaries; no generic PML accuracy guarantee; core F5 tests still pass.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/g5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign H — Finite elements and quasistatic extraction

#### H1 — Mesh exchange and scalar FEM assembly

**Dependencies:** F5.

**Implementation:** Use scikit-fem for conforming P1 triangular electrostatic/Poisson problems, explicit tagged regions/edges, SI coordinates, element orientation and Dirichlet/Neumann weak form. Import bounded mesh with independent topology checks; no invented material tags.

**Deliverables:** adapters/fem, mesh schema, FEM fixture.

**Acceptance:** Manufactured sine solution shows L2 order >=1.8 and H1 >=0.9 on 3 regular meshes; reject inverted/degenerate triangle and missing tags; mixed BC flux sign independently checked.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/h1/` with source revision and exact commands; update ledger only from observed evidence.

#### H2 — Internal conductors and capacitance matrices

**Dependencies:** B4,H1.

**Implementation:** Support fixed internal equipotential boundaries on conforming meshes, solve basis excitations relative to reference; integrate reaction charge or weak flux. Define Maxwell capacitance matrix and reference conductor, units per length; floating conductors only with explicit charge constraint.

**Deliverables:** fem/electrodes, multi-terminal example.

**Acceptance:** Two-electrode matrix symmetric within 1e-6 scaled, positive energy and correct off-diagonal sign for declared geometry; refinement C' converges; floating total charge residual verified; ambiguous reference rejected.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/h2/` with source revision and exact commands; update ledger only from observed evidence.

#### H3 — Magnetostatic FEM and inductance

**Dependencies:** C5,H1.

**Implementation:** Add scalar A_z FEM with reluctivity, current regions and tagged boundaries; use energy or flux linkage under explicitly defined return current geometry. Do not equate arbitrary box energy to open-space device inductance.

**Deliverables:** fem/magnetics, inductance extraction.

**Acceptance:** Coaxial ideal per-length reference L'=mu/(2π)ln(b/a) matches refinement within 2% on qualified mesh; current closure and gauge invariance; inductance energy and flux agree within declared error.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/h3/` with source revision and exact commands; update ledger only from observed evidence.

#### H4 — Adaptive mesh/error study

**Dependencies:** H1,H2,H3.

**Implementation:** Implement residual/jump indicators for scalar elliptic problems, marked refinement via supported library, bounded mesh growth, preserve tags; compare energy/goal error against finer reference. Indicators are estimators, not certified global bounds.

**Deliverables:** fem/refine, convergence workflow.

**Acceptance:** Three refinements reduce error on smooth fixture; local refinement preserves conductor tags and region coverage; report DOF and error; terminate at resource cap with status.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/h4/` with source revision and exact commands; update ledger only from observed evidence.

#### H5 — FEM qualification and interoperability

**Dependencies:** H1,H2,H3,H4.

**Implementation:** Check independent analytic solutions and FV comparison on aligned equivalent domains; inspect mesh import/export, incompatible tags and gauge. Validate license/platform availability and separate optional install from core.

**Deliverables:** H gate report, neutral mesh samples.

**Acceptance:** All H cases pass on qualified OS; FV/FEM continuum quantities agree within 2% on specified fine fixture; missing scikit-fem returns unsupported, F5 remains usable; no mesh metadata dropped silently.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/h5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign I — Eigenmodes and frequency-domain fields

#### I1 — Discrete Maxwell operators and mode contracts

**Dependencies:** D4,H1,F5.

**Implementation:** Define frequency-domain H(curl) weak forms and compatible incidence operators, distinguish scalar TE/TM 2D from full vector. Implement discrete grad/curl/div identity checks, nullspace and boundary selection. Adopt appropriate scikit-fem edge-element space only after API verification.

**Deliverables:** modes/operators, topology fixtures.

**Acceptance:** On conforming mesh curl grad=0 to rounding or exact incidence; div curl identity verified for supported complex; rejected incompatible element/boundary; no nodal-vector Maxwell claim.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/i1/` with source revision and exact commands; update ledger only from observed evidence.

#### I2 — Rectangular and scalar waveguide modes

**Dependencies:** I1.

**Implementation:** Analytic rectangular TE/TM cutoff formulas with valid index sets, propagation constant branch and power normalization. Scalar transverse eigenproblem on bounded cross-section with Dirichlet or Neumann and zero mode handling; use sparse symmetric generalized eigensolve.

**Deliverables:** modes/waveguide, cutoff gallery.

**Acceptance:** Rectangular TE10 and TM11 cutoff agree analytic; scalar FEM first 4 positive modes within 2% after mesh refinement; eigenpair residual <=1e-8 scaled; zero Neumann mode explicitly excluded only where physical model requires.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/i2/` with source revision and exact commands; update ledger only from observed evidence.

#### I3 — Full-vector cavity eigenproblem

**Dependencies:** I1,I2.

**Implementation:** Implement bounded PEC cavity H(curl) eigensolve with edge elements, constrained gradient nullspace or projection and mass-weight normalization. Track repeated eigenvalue clusters as subspaces; residual and spurious-mode screening; scope qualified geometry only.

**Deliverables:** modes/cavity, eigenvalue evidence.

**Acceptance:** Compare first distinct positive eigenvalues to analytic rectangular cavity within 3% after refinement; divergence/constraint residual and subspace orthogonality reported; no sorting alone to identify degenerate physical modes.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/i3/` with source revision and exact commands; update ledger only from observed evidence.

#### I4 — Frequency-domain driven fields and ports

**Dependencies:** I1,I2,G4.

**Implementation:** Add limited driven scalar Helmholtz problem with explicit exp(-iωt), complex material loss, boundary source and modal port normalization; reject resonance singularity without physically defined loss or solver status. Report complex power and field residual.

**Deliverables:** frequency solver, port schema, driven guide example.

**Acceptance:** Manufactured complex solution converges; matched 1D/rectangular single-mode port fixture reflection <=0.02 and power balance within 2%; reject unsupported higher-mode port mixture; phase reference documented.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/i4/` with source revision and exact commands; update ledger only from observed evidence.

#### I5 — Mode and frequency qualification

**Dependencies:** I2,I3,I4.

**Implementation:** Run independent analytic eigenfrequency, field symmetry, orthogonality and power checks; sweep mesh and frequency near degeneracy/resonance. Distinguish reported scalar eigenmode from full vector evidence; retain rejected spurious modes.

**Deliverables:** I report, regression dataset.

**Acceptance:** All I gates pass with real solver logs; at least 3 mesh refinements and 2 cavity aspect ratios; no unresolved spurious mode included as physical result; optional install compatibility verified.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/i5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign J — 3D Maxwell and external solvers

#### J1 — Bounded 3D Yee core

**Dependencies:** D5,G5,F5.

**Implementation:** Implement six staggered components on rectangular PEC Yee grid with positive isotropic eps/mu; derive native shapes, curl signs and 3D CFL; start homogeneous source-free modes, then supported additive source with discrete charge continuity or explicitly transverse source. Budget before allocation.

**Deliverables:** waves/yee3d, shape contract, cavity fixture.

**Acceptance:** Plane/cavity analytic and discrete mode checks at 3 grids, divergence identities and lossless energy drift <=1e-8 scaled; reject 2D-stable but 3D-unstable dt; no full charge-evolution claim without verified continuity.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/j1/` with source revision and exact commands; update ledger only from observed evidence.

#### J2 — Geometry and material voxel interchange

**Dependencies:** J1,H5.

**Implementation:** Import axis-aligned material voxel or neutral mesh data with explicit rasterization, coordinate transform, sampling policy and realized geometry fingerprint. AetherGeometry adapter only after inspecting its actual API. Preserve material tags; no hidden subcell averaging.

**Deliverables:** adapters/geometry, voxel import, realized-grid report.

**Acceptance:** Known cuboid voxel count and physical volume exact when aligned; off-grid geometry reports approximation; thin layer underresolution warning; malformed mesh rejected; native adapter separately gated.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/j2/` with source revision and exact commands; update ledger only from observed evidence.

#### J3 — External FDTD solver comparison

**Dependencies:** G5,J1,J2.

**Implementation:** Qualify optional Meep/openEMS adapter only on actually installed supported platform; convert units, field components and native sampling with manifest, isolate subprocess and validate output. Compare restricted generic dielectric slab/cavity; do not make unsupported Windows promise.

**Deliverables:** adapters/external_fdtd, capability matrix.

**Acceptance:** At least one real backend executes on supported environment; compare analytic slab or cavity with same physical model within stated discretization tolerance, report mesh differences; unavailable backend explicit and core unaffected.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/j3/` with source revision and exact commands; update ledger only from observed evidence.

#### J4 — 3D field slicing and physical visualization

**Dependencies:** J1,J2,E4.

**Implementation:** Render orthogonal slices, vector components and bounded volume preview; enforce coordinate axes, physical scale, transparency and data sampling labels. Avoid interpreting isosurface color as measured field beyond valid mask. Provide native 3D NPZ export and animated slice path.

**Deliverables:** viz/volume, 3D probe, gallery.

**Acceptance:** Synthetic vector ramp validates axes and slice interpolation; real 3D run renders 3 orthogonal slices and 90-frame animation; native export preserves six staggering metadata; memory cap honored.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/j4/` with source revision and exact commands; update ledger only from observed evidence.
#### J5 — 3D qualification

**Dependencies:** J1,J2,J3,J4.

**Implementation:** Independent 3D discrete divergence/curl and energy checks, boundary and anisotropic spacing adversaries, resource guard and artifact inspection. Keep external adapter status independent from built-in kernel; record supported OS and actual dependencies.

**Deliverables:** J report, 3D benchmark and regressions.

**Acceptance:** Three-grid analytic mode results, 3D CFL adversary, 2D invariant reduction where compatible and native masks verified; optional external gate only closes on observed backend; no 3D industrial-ready claim.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/j5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign K — Ecosystem experiments and integration

#### K1 — Circuit parameter exchange

**Dependencies:** F2,H5,I4.

**Implementation:** Export eligible C', L', conductance and impedance with frequency, geometry, reference terminal orientation, model assumptions and units; explicit length multiplication only for invariant model. Inspect AetherCircuit MNA schema and validate native mapping before advertising.

**Deliverables:** adapters/circuit, neutral lumped schema, fixture.

**Acceptance:** Ideal parallel plate/coax C',L' match analytic and dimensional conversion; invalid nonquasistatic extraction refused; real AetherCircuit import round trip required for native gate, neutral fixture alone insufficient.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/k1/` with source revision and exact commands; update ledger only from observed evidence.

#### K2 — Thermal loss exchange and bounded coupling

**Dependencies:** D3,G3,F2.

**Implementation:** Export time-averaged Joule density from correctly collocated fields, averaging interval and units. Optional one-way transfer to AetherThermo on verified mesh/grid; conservative remapping and total heat check. Iterative temperature-dependent properties only as bounded experimental fixed-point with validity checks.

**Deliverables:** adapters/thermo, loss mapping and coupling report.

**Acceptance:** Uniform sigma/E analytic heat density (instantaneous or peak-phasor half factor) exact; mapped integrated W agrees within 1% on declared grid; zero conductivity zero heat; no native claim without real integration test.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/k2/` with source revision and exact commands; update ledger only from observed evidence.

#### K3 — Optimization and uncertainty experiments

**Dependencies:** F2,E5,G5.

**Implementation:** Expose typed finite-dimensional objective interface for AetherOptimization; bounded sweeps for educational generic material/interface matching, no unrestricted executable formula. Seed uncertainty samples, report failed cases and nonconvergence; use AetherStatistics exchange for summary, no silently excluded failures.

**Deliverables:** adapters/optimization, sweeps, uncertainty examples.

**Acceptance:** Reference convex scalar parameter fixture agrees known optimum; seeded sweep repeatable within pinned environment; failed evaluations visible; native integration needs actual target API tests; no global-optimality claim from heuristic.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/k3/` with source revision and exact commands; update ledger only from observed evidence.

#### K4 — Scholar, Grid and MathStudio research interchange

**Dependencies:** F2,E5,F5.

**Implementation:** Provide source/version citations, result manifest, neutral figure/timeline, experiment batch input and result status. Inspect actual neighboring contracts and qualify per adapter; never modify neighbor repos or invoke remote services without request. Preserve result identity in imported scenes.

**Deliverables:** adapters/scholar_grid_math, example packets.

**Acceptance:** Three neutral exchange round trips validate hashes and units; replay job gives same scientific values; real consumer tests separately recorded; no automatic write into other project.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/k4/` with source revision and exact commands; update ledger only from observed evidence.

#### K5 — Integrated experimental and evidence qualification

**Dependencies:** K1,K2,K3,K4.

**Implementation:** Author 6 advanced editable experiments with explicit models, assumptions, citations and reference evidence. Run independent balance and conversion tests through exchange, verify provenance after reopen and publication. Record unverified native consumers without claiming compatibility.

**Deliverables:** K gallery, audit report, interoperability ledger.

**Acceptance:** All neutral contracts pass; each actual native adapter passes on pinned revision or remains explicitly UNVERIFIED; 6 real experiments run with result manifests; no downstream repo modified.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/k5/` with source revision and exact commands; update ledger only from observed evidence.


### Campaign L — Scalability and research qualification

#### L1 — Profile-guided CPU scaling

**Dependencies:** F4,J5.

**Implementation:** Measure kernel and memory costs before choosing sparse reuse, vectorization, compiled Numba loops or tiled snapshots. Keep reference math and precision; optimize only measured hotspots. Budget sparse fill and copy; no unsafe fastmath for reference path.

**Deliverables:** perf ADR, profiles, CPU backends.

**Acceptance:** Same output and diagnostic tolerances on frozen matrix; raw before/after five paired repeats and peak RSS; no regression >20% on small workload without explanation; no superiority claim without evidence.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/l1/` with source revision and exact commands; update ledger only from observed evidence.

#### L2 — Optional GPU backend

**Dependencies:** L1,J5.

**Implementation:** Consider CuPy or Numba CUDA only if available, compatible and useful; explicit backend selection, dtype and synchronization. Transfer cost measured, CPU fallback only before computation with recorded reason; no mixed partial results. GPU absence cannot block core.

**Deliverables:** optional GPU adapter, capability and benchmark scripts.

**Acceptance:** Real device CI/manual logs required for GPU qualification; parity on 1D/TMz/qualified 3D fixture within 1e-8 scaled float64; wall clock includes transfers, warmups separate; absent GPU core doctor and tests pass.
**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/l2/` with source revision and exact commands; update ledger only from observed evidence.

#### L3 — Resumable research batches

**Dependencies:** A3,K5,L1.

**Implementation:** Freeze input and backend fingerprint, chunk outputs and checkpoint native staggered state including auxiliary variables, RNG if relevant; atomic manifest, validate prefix/hash and exact restart index. Checkpoint unsupported backend fails explicitly rather than restart unnoticed.

**Deliverables:** batch/checkpoint module, crash injection tests.

**Acceptance:** Interrupted/restored deterministic run equals uninterrupted arrays within declared tolerance; corrupted checkpoint and changed dt/material rejected; no duplicate frames or mixed backend chunks; cancellation status preserved.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/l3/` with source revision and exact commands; update ledger only from observed evidence.

#### L4 — Advanced documentation and cross-platform packaging

**Dependencies:** L1,L2,L3,K5,I5,G5,H5,J5.

**Implementation:** Build optional extras matrix and explicit installation recipes, CPU offline baseline, supported adapter platforms and unavailable reasons. Expand gallery with actual artifacts and limitations; audit source licenses, versioned data and generated assets.

**Deliverables:** release docs, platform matrix, SBOM, gallery.

**Acceptance:** Core matrix green on native Windows/Ubuntu; each claimed optional capability has real tested environment and pinned dependencies; missing optional packages no import crash; evidence hashes and docs commands verified.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/l4/` with source revision and exact commands; update ledger only from observed evidence.

#### L5 — A–L independent research acceptance

**Dependencies:** L4,F5,K5.

**Implementation:** Reconcile all 60 gates against exact revision and evidence; independent adversarial review of numerical errors, convergence, input validity, UI, benchmark fairness and integration claims. Keep original user authority for merges/releases; record residual limitations and next research candidates.

**Deliverables:** final evidence dossier, decision/claim ledger, release candidate manifest.

**Acceptance:** Exactly 60 work packages traced; all applicable hard gates verified or user-accepted deviation documented; optional blocked/unverified not relabeled complete; full final CI, visual artifacts, raw benchmarks and scientific verification records required.

**Evidence:** run focused tests on the actual candidate, retain logs and required numerical/artifact results in `evidence/gates/l5/` with source revision and exact commands; update ledger only from observed evidence.


## 6. Advanced scientific contracts and risk controls

These contracts apply only after their associated advanced package is implemented. An advanced backend is not part of A–F admission. A–F reference semantics must remain unchanged after adding optional functionality.

### 6.1 Wave propagation beyond normal incidence (G)

For an interface x=0, take tangential wavevector k_parallel continuous and choose k_normal in each passive region such that propagation is outgoing and any evanescent amplitude decays away from the boundary. For TE use tangential E amplitude and admittance Y_TE=k_normal/(omega mu); for TM use tangential E amplitude and Y_TM=omega eps/k_normal. In either convention r_tan=(Y1-Y2)/(Y1+Y2), t_tan=1+r_tan. These are tangential-electric conventions, not necessarily coefficients of the usual signed p-polarization basis; define the basis explicitly and validate at normal incidence. The transmitted power ratio for an incident propagating wave is Re(Y2)/Re(Y1) times |t_tan|²; for lossless evanescent waves the normal mean flux vanishes, while the field need not. At grazing incidence or k_normal=0 handle the analytic limit or mark singular. Do not divide by zero in a branch formula. For passive homogeneous conducting material under exp(-i omega t), eps_complex=eps+i sigma/omega for omega>0. Choose Im(k)>=0 for propagation along +x. In a semi-infinite good conductor the skin-depth approximation sqrt(2/(omega mu sigma)) is valid only when conduction dominates displacement. Preserve full complex reference separately.

For the first-order Mur condition at the left boundary in a homogeneous 1D neighborhood, use E_0^(n+1)=E_1^n+((S-1)/(S+1))(E_1^(n+1)-E_0^n), with the symmetric right update and local wave speed. Treat as a limited first-order absorbing boundary, not a PML. A qualified convolutional PML follows a documented complex coordinate stretching with per-direction auxiliary recurrence; record kappa, damping sigma and alpha definitions, physical vs normalized units, thickness, staggering and termination. Do not blindly copy a recurrence with incompatible phasor or Yee placement. A zero-damping test recovers the interior curl update; a uniform outgoing discrete mode is used for Mur; PML is compared to a reference run with boundary too far for return within the observation window. Compute pulse reflection from separated incident and return windows, not a single field peak; integrate energy at probe plane with signed flux and record window. For 2D report incidence angle and polarization, and explicitly limit the validated bandwidth and grid. Source/material interfaces within PML require separate qualification; first implementation permits only homogeneous exterior layer.

Debye polarization satisfies tau dP/dt+P=eps0 Delta_eps E with tau>0 and Delta_eps>=0. Lorentz polarization satisfies P''+gamma P'+omega0² P=eps0 Delta_eps omega0² E, with omega0>0, gamma>=0 and Delta_eps>=0. The susceptibilities in the declared phasor convention are Delta_eps/(1-i omega tau) and Delta_eps omega0²/(omega0²-omega²-i gamma omega). Positive imaginary susceptibility gives passive loss at positive frequency. D=eps0 eps_inf E+P, and eps_inf>0. Check independent sinusoidal steady response and decay. Explicit ADE step restrictions include the material oscillator timestep; the nondispersive electromagnetic CFL guard alone is insufficient. Prefer an integrator with a derived stability condition or documented passive discrete energy estimate. No negative permittivity model without dispersion and declared valid frequency range. Spectral output requires actual sample cadence; if output stride aliases requested frequency, reject quantitative frequency claims. FFT of a windowed real sinusoid requires one-sided scaling for non-DC/non-Nyquist bins and coherent-gain correction; noise density and peak amplitude have different normalization. S-parameters require reference wave amplitude, direction, time convention and reference planes; no inferred scattering coefficient where the denominator falls below a declared scale floor. Preserve phase and power separately.

### 6.2 Meshes, finite elements and quasistatic quantities (H)

Weak electrostatic form on a bounded domain: integrate eps grad(phi)·grad(v) = integrate rho v minus integrate prescribed outward D_n v over Neumann boundary; Dirichlet test functions vanish. Use conforming P1 functions for the scalar problem, validated element orientation and physical Jacobian. Explicit boundary tags are mandatory; visual coincidence is not a boundary condition. Sparse direct reference for small cases and an iterative SPD solver with residual and preconditioner provenance for larger cases. For floating equipotential boundaries introduce one potential unknown per conductor and enforce total free charge with reaction flux; resolve the common gauge by a reference potential or mean, not by arbitrarily grounding a floating terminal. For conductor basis solves with other conductor potentials fixed, Q_i'=sum_j C_ij' V_j. Energy/length is 0.5 V^T C' V when no volume charge and reference conductor included or eliminated consistently. Symmetry and positive semidefiniteness under the supported electrostatic assumptions are verification checks; matrix entries can be geometry-dependent. Reaction flux is distinguished from a raw nodal gradient contour. The coaxial ideal reference C'=2π eps/log(b/a), L'=mu log(b/a)/(2π) for homogeneous dielectric and magnetic medium, inner and outer conductor return currents specified; the product L'C'=mu eps. Fringing and internal conductor inductance are excluded. For mesh adaptivity use cell residual and interior flux jumps with h-scalings appropriate to the PDE; refine marked cells with conforming closure and preserve boundary/material tags. Record actual indicator and reference error, do not claim a rigorous bound without a proved constant and assumptions. Compare on equivalent realized geometry; a different material boundary is not numerical disagreement alone.

### 6.3 Maxwell modes and driven fields (I)

For PEC cavity use E in H(curl), tangential trace zero. Lossless nondispersive eigenproblem curl(mu^-1 curl E)=omega² eps E. Assemble curl-curl and dielectric mass matrices using compatible edge elements; test nullspace from gradients, spurious modes, residual, mass orthogonality and divergence constraint. Zero modes are not resonances. Use subspace overlap rather than eigenvector sign or ordering for repeated eigenvalues. On a rectangular cross section a×b with homogeneous medium, cutoff omega_c=v sqrt((mπ/a)²+(nπ/b)²); TM m,n>=1; TE m,n>=0 excluding (0,0). k_z=sqrt(omega²/v²-k_c²), branch chosen for outgoing/decaying wave, not negative real square root. A scalar Dirichlet eigenproblem represents TM transverse electric longitudinal scalar; Neumann represents TE magnetic longitudinal scalar, not a generic full-vector solver. For driven time-harmonic problem under exp(-i omega t), curl(mu^-1 curl E)-omega² eps_complex E=i omega J_imp. Scalar reduction signs checked by manufactured complex fields. Port power uses 0.5 Re∫(E×H*)·n dA with signed outward normal; reflected and incident powers decomposed using admitted modal basis. Account for absorption and boundary power; residual alone does not establish accuracy near resonance. Frequency sweep records separate failure per frequency. Nullspace, eigensolver convergence and conditioning are separate statuses. Do not manufacture a mode by sorting eigenvalues without verifying mode eligibility.

### 6.4 Full 3D and couplings (J–L)

3D Yee E_x,E_y,E_z reside on oriented edges, B_x,B_y,B_z on faces, H located compatibly with B. Define each native array using integer/half-cell positions and explicit extents. Incidence matrices encode oriented face circulation and volume flux, with boundary elimination consistent across operators. The discrete divergence of curl vanishes in the compatible interior. Uniform grid conservative CFL bound dt <= safety/(v_bound sqrt(dx^-2+dy^-2+dz^-2)). Constitutive averages at native locations must be explicit, particularly discontinuities. Source-free cavity and periodic-compatible tests precede current excitation; the continuity constraint div J=-d rho/dt is mandatory when claiming Gauss law preservation with charges. Where no charge solver is implemented, admit only source classes with verified discrete divergence zero and consistent initialization. No post-hoc projection claimed as conservation unless its effect and method are quantified. For a heterogeneous lossless run test weighted adjoint curl, native div B and discrete modified energy independently; avoid physically interpreting the cross-time energy as pointwise positive field density without qualification.

External adapters have versioned conversion tables and backend-dependent capabilities. Meep uses normalized units; record chosen length scale and convert frequency and field units from the actual backend convention, never assume equality of raw arrays. Compare normalized observables such as R/T and eigenfrequency where absolute source normalization is not shared. openEMS needs explicit mesh/coordinate conversion and its own material/source semantics. Cross-solver agreement is not an independent proof if both share a discretization error; require analytic or manufactured reference where possible. GPL or other copyleft dependencies and redistributed components require legal/provenance review; independent subprocess invocation is not a blanket license exemption.

For thermal transfer, average sigma E² over declared times for instantaneous real fields, or 0.5 sigma |Ehat|² for peak phasors in steady state; avoid mixing material dispersion loss with ohmic heat. Convert 2D W/m to W only with explicit extrusion thickness. Conservative remapping compares integral on source and target grids, reports uncovered support and refuses unsupported extrapolation. Coupling iteration must state physical approximations, material validity domain, relaxation rule, stopping criterion and maximum iteration; nonconvergence remains visible. Circuit exchange carries terminal sign and reference plane, not just numbers; a spatial field is not a lumped circuit without quasistatic or modal assumptions. Optimization uses explicit bounds, error and failure states; an approximate field solve cannot certify global design optimality. No physical design certification is offered.

## 7. Engineering and operational requirements

### 7.1 Release topology and sprint plan

Prioritize A1–A5 then B3 early because the same scalar operator serves C3. B1/B2, C1/C2 and D1 can progress independently after A; D2→D3→D4→D5 is the highest scientific risk chain. Start with headless tests and CLI before E; add gallery data from validated functions, not fabricated UI fixtures. E1–E5 share the service, then F1/F2, F3/F4 and F5. Indicative two-day sprint allocation: first day repository/contract audit, core A, analytic B/C, scalar solve, Yee1D and basic TMz; second day numerical closure, editor and export, packaging, native CI and visual qualification. This is an ambitious engineering plan; actual elapsed time depends on repository state, CI and numerical defects. If any hard gate fails, hold release; do not reduce scope or silently defer mandatory A–F features. G–L start after F5 evidence. Run independent branches only when file ownership and shared interfaces are stable; integrate with actual diff and current head reconciliation. No branch or PR action authorized by this specification alone.

### 7.2 Verification matrix and evidence handling

Fast checks: schema, unit, analytic, small sparse reference, 32-cell wave and serialization on every affected patch. Full core: Python 3.11 and 3.12 on Windows and Ubuntu, lint, type checks where configured, test suite, wheel install from a clean directory, CLI/SDK, offline local browser, actual scientific figures and FFmpeg MP4. Pin browser/runtime/tool versions. Separate optional matrix per G–L dependency and OS; avoid required install of Meep, scikit-fem, openEMS, CuPy or optional mesh backends for A–F. No required GPU runner. If OS or external tool cannot be observed, mark unverified. Archive JUnit, numerical logs, plots, native data manifests, actual screenshots, ffprobe result, license report, wheel hash, benchmark records, git SHA. Red CI must be diagnosed from actual logs; no repeated unchanged retries, no skip or tolerance inflation to green. Final acceptance must refer to exact integrated revision, not branch predecessor. Keep CI workflow timeout and resource thresholds explicit. Tests must exercise real production public paths; a demo screenshot is not an implementation test.

Independent checks: compare analytic solutions with solver output; verify conservation and signs by re-integrating exported fields, not using producer-reported residual only; use independently assembled small matrices, different quadrature, exact discrete eigenmodes and manufactured solutions. Distinguish shared dependency roots: scipy solve in both primary and comparator is not full backend independence; analytic formulas and discrete conservation tests add independent mechanisms, but no claim of separate verifier runtime. Property tests generate bounded valid domain and invalid examples with stored seeds, including transpose axes, reflected coordinate system with proper pseudovector handling, material contrast, zero sources, singularities, incompatible pure-Neumann problem, CFL at strict boundary, negative sigma, overflow, unknown schemas, missing encoder, cancellation, stale project revision, path traversal and oversized ZIP. Mutation gates: change an electric curl sign, replace harmonic face with arithmetic mean, use 1D CFL in TMz, or omit boundary half-cell distance; respective reference tests must fail. Preserve minimal counterexample. Do not loosen a scientific tolerance without a documented model or oracle correction and rerun dependent gates.

### 7.3 Benchmark protocol and targets

Targets are proposed engineering budgets, not measured facts. Reference machine class: ordinary four-core x86-64 CPU, 8–16 GiB RAM, SSD; record actual CPU model, RAM, OS, Python/BLAS and threads. Baseline float64, one worker, fixed seed, pin thread count or report it. Use five repeated measured runs after one explicit warm-up where relevant; record cold startup separately. Report all samples, median, range, p95 only with adequate sample count (otherwise state it is unstable), peak RSS and output size. Include setup/assembly, solve/step, diagnostics, output and renderer timings separately plus end-to-end. Benchmark on identical inputs and output precision; no comparing truncated output to full reference, cached vs uncached without label or CPU vs GPU without transfer/synchronization cost.

| Workload | Proposed budget on reference class | Integrity criterion |
|---|---|---|
| 100 sources × 10,000 points | <3 s, <128 MiB scratch | identical masks and component error within contract |
| 128×128 static FV, variable eps | <5 s, <256 MiB worker RSS increment | original residual and interface flux checked |
| 256×256 static FV | <20 s, <512 MiB estimated overall worker budget | fill measured; fail cleanly if estimate exceeded |
| 4096 1D intervals × 5000 steps, 100 snapshots | <5 s, <128 MiB scratch | actual steps and diagnostic stride equal |
| 128×128 TMz × 1000 steps, 50 snapshots | <10 s, <256 MiB scratch | exact native shapes, no dropped steps |
| one publication figure 1920×1080 | <3 s after data load | source manifest and units valid |
| 180 HD frames and MP4 | <180 s total as target | complete frame count and verified decode |

Do not treat these budgets as verified or promise on old low-power CPUs. Record misses and investigate with profiler before changing algorithms. A real benchmark must measure actual application; Appendix A is arithmetic reference only. Performance target adjustments require documented workload or hardware reason, not convenience. No universal acceleration or SOTA claim.

### 7.4 Installation, offline execution and security

Required runtime: supported Python 3.11/3.12, NumPy/SciPy/Matplotlib and chosen validation/server stack, local browser. Use `scripts/install.ps1` / `scripts/install.sh` to create project-local venv; do not change global PATH, execution policy or registry. Windows invocation `powershell -ExecutionPolicy Bypass -File scripts/install.ps1` applies only to that process; document trusted script review. Ubuntu `bash scripts/install.sh` and python venv package as prerequisite. Installer supports explicit wheelhouse path and uses `pip --no-index --find-links` for offline mode with matching platform/python ABI locks and hashes. No automatically elevated actions, network/model downloads during solve or on app launch. FFmpeg and ffprobe separately installed by user from trusted packages, or explicitly provided binary path; version and encoder capability reported. Browser assets vendored under notices and served locally. Default loopback 127.0.0.1:8772, no network listener outside local interface; protect mutation via session token, Origin/Host checks, no open CORS. File imports are data only with path normalization and limits; no pickle or executable code. ZIP bombs and symlink escapes rejected. Use argument vector for FFmpeg/subprocess, no shell interpolation. Keep output paths contained and never overwrite inputs. Recovery copy-on-write and manifest-last publication; clean staging only under explicit safe operation. Do not send project telemetry. Document local threat model; enterprise auth, Kubernetes, cloud, multi-tenant infrastructure and distributed tracing not applicable to this offline single-user product.

### 7.5 Licensing and provenance

Inspect existing LICENSE before choosing license. For greenfield work, proposed Apache-2.0 for original code and CC0-1.0 or explicit permissive license for synthetic fixture data and original examples, subject to owner approval and dependency compatibility. NumPy/SciPy, Matplotlib, Pydantic/FastAPI or equivalent, scikit-fem and other packages must have exact selected version, upstream URL, SPDX identifier or reviewed license expression and transitive notices. Verify actual installed distribution metadata and upstream license text; do not rely on generic package labels alone. Meep/openEMS optional adapters require separate license review, not vendoring by default. FFmpeg build licensing varies with enabled components; do not redistribute an unreviewed binary. Fonts, JS assets, meshes, material data, screenshots and media each need separate provenance. Include machine-readable SBOM and third-party notice, lockfile hashes, data source, retrieval date, transformation and rights. Material constants are synthetic educational parameters unless cited to a known dataset with domain and uncertainty. No proprietary industrial models or copyrighted textbook datasets bundled without rights.

## 8. Required repository instructions

### AGENTS.md (complete initial content)

```markdown
# AetherElectromagnetics — engineering instructions

## Scope and authority
Implement the currently authorized campaign in the attached Master Implementation Handoff. Read it and repository instructions before editing. Inspect current branch, HEAD, ancestry, open PRs, CI and actual files; do not assume a greenfield repository or treat a prior merge as release acceptance. Reconcile conflicting instructions with the current user request. Do not modify neighboring repositories. Commit, push, PR, merge and release only within explicit user authority. Never weaken a hard gate, fabricate results or use placeholders as completion.

## Scientific invariants
SI internally; explicit coordinates, units, material and constant set. Separate analytic 3D slice from invariant 2D physics. Enforce passive model domain, source placement and valid BC. Undefined values use mask/status, not zero. Preserve native Yee staggering, curl sign, CFL bound, charge/current/energy balance and actual simulation time. Distinguish reconstructed physical energy from valid discrete modified energy. Harmonic face conductance and half-cell boundary distances required in FV. Gauge and Neumann compatibility explicit. No fake open boundaries, hidden material changes or unmarked approximation. No production certification from reference examples.

## Architecture
Core-code-first; one CPU-first package. SDK, CLI and browser share typed service and real algorithms. Computation never imports UI. Optional backends lazy, explicit and separately qualified. Result arrays and manifests immutable; no pickle or executable project code. Use bounded worker, atomic save, validated paths and cancellation. Offline core, Windows and Ubuntu, no mandatory GPU, Blender, paid API, account or cloud. Maintain compatibility with installed wheel; avoid unnecessary new dependencies.

## Development and verification
Follow exact A–L dependency graph. Each package has requirements, deliverables and gates; all begin OPEN. Run targeted reference/property/adversarial tests, then integrated tests at F5 or L5. Record exact commands, environment, SHA, fixture and evidence. Use independent analytic/manufactured checks, not expected values generated by the production implementation. Preserve minimal counterexamples. Fix earliest invalidated phase and rerun dependents; do not inflate tolerances or skip failing tests to obtain green CI. Optional unavailable capability remains UNVERIFIED. Tests and docs must execute the installed application, not mocks of critical computation. Distinguish termination, numerical accuracy and validated model scope. No fabricated performance or SOTA claim.

## Publishing and interfaces
Real computed data behind charts; actual frame times; label illustrative diagrams, interpolation, masks, unit conversions and scale. SVG/PNG/data export share frozen run. MP4 verified via ffprobe; absent encoder preserves frames. Never substitute demo screenshot for tests. Keep public CLI/SDK/schema compatibility and migration tests. Provenance and license checks for every dependency and asset. No unapproved destructive action or overwrite. Do not silently drop unsupported native integration fields.

## Completion and handoff
Maintain evidence/requirements, decisions, gates, experiments and claims. Every gate carries status, source SHA, commands, results, limitations. Only observed applicable evidence closes VERIFIED. Missing evidence is UNVERIFIED. N/A requires rationale. Report current verified scope, blocked items, failed tests, remaining dependencies and next action. Recheck final integrated revision. Preserve core if advanced gate fails. No autonomous release/merge unless authorized.
```

### CLAUDE.md (complete initial content)

```markdown
# AetherElectromagnetics — Claude execution guide

Read AGENTS.md and the Master Implementation Handoff first; AGENTS.md provides shared project rules. Inspect real repository, working tree, branch and CI. Start from the first unmet authorized subcampaign, not from scratch. Use the smallest context required for the next gate; reuse the current evidence ledger and actual changed files. Maintain a causal checkpoint with current SHA, predecessor, finished gates, failed witnesses and next action. Do not reread unrelated files or reimplement accepted work. Confirm stale evidence against current branch.

Core before interface; use NumPy/SciPy and established libraries, no new generic solver unless the educational reference requires it. Follow scientific contracts for SI, units, masks, FV flux, staggered Yee arrays, conservative CFL, discrete energy and source work. Distinguish 2D per-length from 3D quantities. Avoid numerical and physical claims beyond tested regime. Optional libraries cannot break CPU baseline. Install and run on native Windows and Ubuntu; no mandatory external network or GPU. Keep browser/CLI/SDK unified and actual experiments editable.

For each A1–L5 package, implement complete code and independent tests, then run scoped checks. On failure retain reproducer, fix root cause and reverify dependencies. Do not skip tests, relax tolerances or fabricate log output. Test actual package installation, UI and MP4 export in integrated matrix. Only report observed evidence. No neighbor repo modification; no unauthorized merge, release or deploy. For long work, update checkpoint and continue forward from last verified package. Return concise evidence-based status and next action; hard unmet gate blocks qualification. Preserve all advanced campaign requirements for later execution.
```

## 9. Copy-ready execution prompts

### Initial release

```text
Execute the attached AetherElectromagnetics Master Implementation Handoff end to end.
Activate Trillion Protocol.
Use UCS-Pro R7, Trillion Developer++, Algorithm Foundry, Cognitive Expansion Operator v2.0, OmO Controller, Aether Synthesis, Adversarial Reviewer, Assurance Kernel and any other relevant available skills.
Target repository: https://github.com/SaridakisStamatisChristos/AetherElectromagnetics
Inspect actual repository, current branch, code, instructions and CI. Implement Campaigns A–F in full, all 30 subcampaigns A1–F5. Follow core-code-first. Reuse mature libraries; preserve every electromagnetic, numerical, SI, boundary, interface, Yee-grid, conservation, reproducibility and visualization contract. Deliver a local-first offline CPU scientific workstation for native Windows and Ubuntu, CLI, SDK, editable experiments and SVG/PNG/data/MP4 publishing. Run independent reference, adversarial, regression and property tests; maintain requirement/evidence ledger. Use scoped verification then complete final CI. No placeholders, fabricated benchmarks or weakened gates. Do not modify neighboring repositories. Do not declare v1.0 qualified until F5 evidence closes. Preserve G–L for subsequent expansion.
```

### Advanced expansion

```text
Continue AetherElectromagnetics using the attached Master Implementation Handoff. Activate Trillion Protocol and use the same explicitly requested engineering and assurance skills. Target: https://github.com/SaridakisStamatisChristos/AetherElectromagnetics. Inspect actual main and F5 qualification evidence; reconcile any gaps first. Implement G–L in dependency order, all 30 subcampaigns G1–L5, preserving core A–F contracts, API and offline CPU operation. Qualify absorbing boundaries, dispersion, finite elements, eigenmodes, frequency-domain fields, 3D Yee, ecosystem exchange and scalable execution according to the defined gates. Optional backend availability must be observed; no claims from package names. Preserve tested core when optional work is blocked. Run independent scientific and adversarial checks, scoped tests during development, full final integrated matrix. Do not weaken gates, fabricate data, modify neighboring repositories or merge without explicit authority. Report exact revision, evidence, limitations and remaining work.
```

## Appendix A — executable numerical reference fixtures

**Executed here:** standalone Python reference harness, NumPy and SciPy installed in the current container. This is not the future application and does not qualify any solver implementation, CI, backend, platform or UI. The harness deliberately uses dimensionless eps=mu=c=1 for manufactured calculations, rather than confusing normalized units with SI product inputs. Translate to coherent SI and retain analytic expected values in product fixtures. F01–F28 are check groups, not exhaustive coverage; several acceptance gates additionally demand properties, Neumann and failure cases not executed here. F08 checks the manufactured operator symmetry and residual only; pure-Neumann compatibility is a future production gate. F15 shares the scalar assembly with F07, so not an independent backend check. F28 is a numerical counterexample to a wrong stability rule, not a solver validation test. Exact expected results derive from formulae, while FV and wave discretizations exercise representative numerical recurrences independently of future production code.

Save the following block as `reference_em.py` and run `python reference_em.py` with NumPy and SciPy. Do not import this as the production solver; retain as an independent test fixture and extend adversarial coverage in each work package.

```python
"""Independent specification fixtures; not application tests."""
import math
import numpy as np
import scipy
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve
from numpy.testing import assert_allclose as close
passed=[]
def check(id, label, fn):
    fn(); passed.append(id); print(f'{id} PASS {label}')
def require(c):
    if not c: raise AssertionError('condition failed')
# Dimensionless manufactured fixtures use eps=mu=c=1 unless stated.
def field(q, r):
    r=np.asarray(r,float); d=np.linalg.norm(r); return q/(4*np.pi*d),q*r/(4*np.pi*d**3)
def f01():
    p,e=field(4*np.pi,[2,0,0]);close(p,.5);close(e,[.25,0,0]);
def f02():
    p,e=field(1,[1,2,3]);p2,e2=field(-1,[1,2,3]);close(p+p2,0);close(e+e2,0)
def f03():
    x=np.array([.3,.4,.7]);E=np.array([2.,-3.,4.]);h=1e-5;grad=np.array([(-E@(x+h*v)+E@(x-h*v))/(2*h) for v in np.eye(3)]);close(-grad,E,rtol=1e-9)
def f04():
    # axial dipole exact q=1,d=1, far reference 1/(4pi r^2)
    r=np.array([5.,10.,20.]);p=(1/(r-.5)-1/(r+.5))/(4*np.pi);err=abs(p*4*np.pi*r*r-1);require(np.all(np.diff(err)<0))
def f05():
    # exact radial D and midpoint solid-angle quadrature on sphere
    n=256; th=(np.arange(n)+.5)*np.pi/n; flux=(2*np.pi)*(np.pi/n)*np.sin(th).sum()/(4*np.pi);close(flux,1,rtol=1e-5)
# Independent FV assembler with prescribed cell densities; dimensionless unit square.
def fv(n, k=None, rho=None, left=0., right=0., sides='dirichlet'):
    h=1/n; k=np.ones((n,n)) if k is None else k; rho=np.zeros((n,n)) if rho is None else rho
    M=lil_matrix((n*n,n*n)); b=(rho*h*h).ravel().copy()
    for i in range(n):
        for j in range(n):
            a=i*n+j
            for di,dj in [(1,0),(-1,0),(0,1),(0,-1)]:
                ii,jj=i+di,j+dj
                if 0<=ii<n and 0<=jj<n:
                    g=2/(1/k[i,j]+1/k[ii,jj]);M[a,a]+=g;M[a,ii*n+jj]-=g
                elif di or sides=='dirichlet':
                    g=2*k[i,j];M[a,a]+=g;b[a]+=g*(left if ii<0 else right if ii>=n else 0)
    M=M.tocsr();u=spsolve(M,b);return u.reshape(n,n), M,b

def manufactured(n):
    x=(np.arange(n)+.5)/n;u=np.sin(np.pi*x[:,None])*np.sin(np.pi*x[None,:]);v,M,b=fv(n,rho=2*np.pi**2*u);return np.sqrt(np.mean((v-u)**2)),v,M,b

def f06():
    e,_,_,_=manufactured(16);require(e<.005)
def f07():
    errs=[manufactured(n)[0] for n in (16,32,64)];orders=np.log2(np.array(errs[:-1])/errs[1:]);require(min(orders)>1.8);print('  FV errors',errs,'orders',orders.tolist())
def f08():
    _,u,M,b=manufactured(16);close((M-M.T).data,0,atol=1e-14);require(np.max(abs(M@u.ravel()-b))<1e-12);require(np.max(M.data[M.data<0])<0)
def layered():
    n=16;k=np.ones((n,n));k[n//2:]=4.;u,_,_=fv(n,k=k,left=1,right=0,sides='neumann');h=1/n;return u,k,h

def f09():
    u,k,h=layered();D=2*(1-u[0,:])/h;close(D,1.6,rtol=1e-12);g=2/(1/k[:-1]+1/k[1:]);close(g*(u[:-1]-u[1:])/h,1.6,rtol=1e-12)
def f10():
    u,k,h=layered();left=(2*k[0]*(1-u[0])).sum();right=(2*k[-1]*u[-1]).sum();close(left,right);close(left,1.6);U=.5*left;close(U,.8)
def f11():
    mu=2.;I=3.;b=lambda r:mu*I/(2*np.pi*r);close(b(1)/b(2),2);close(b(1)*2*np.pi/mu,I)
def f12():
    v=np.array([1.,2.,3.]);b=np.array([-4.,5.,6.]);F=2*np.cross(v,b);close([v@F,b@F],0,atol=1e-13)
def loop(n,z):
    a=2*np.pi*np.arange(n+1)/n;p=np.stack([np.cos(a),np.sin(a),np.zeros_like(a)],axis=1);dl=np.diff(p,axis=0);r=np.array([0,0,z])-(p[1:]+p[:-1])/2;return np.sum(np.cross(dl,r)/np.linalg.norm(r,axis=1)[:,None]**3,axis=0)/(4*np.pi)
def f13():
    z=.7;target=.5/(1+z*z)**1.5;err=[abs(loop(n,z)[2]-target) for n in [32,64,128,256]];require(min(np.log2(np.array(err[:-1])/err[1:]))>1.8);close(loop(256,z)[:2],0,atol=1e-15);print('  loop errors',err)
def f14():
    z=np.array([5.,10.,20.]);exact=.5/(1+z*z)**1.5;far=.5/z**3;require(np.all(np.diff(abs(exact/far-1))<0))
def f15():
    errs=[manufactured(n)[0] for n in (16,32,64)];require(min(np.log2(np.array(errs[:-1])/errs[1:]))>1.8)
def f16():
    rng=np.random.default_rng(42);a=rng.normal(size=(11,9));bx=np.diff(a,axis=1);by=-np.diff(a,axis=0);close(np.diff(bx,axis=0)+np.diff(by,axis=1),0,atol=2e-15);close(np.diff(a+3,axis=0),np.diff(a,axis=0),atol=2e-15)
def f17():
    n=100;I=2.;r=.7;mu=3.;H=I/(2*np.pi*r);close(np.sum(np.full(n,H*2*np.pi*r/n)),I);require(.5*mu*H**2>0)
def f18():
    k=np.array([0.,0.,1.]);E=np.array([2.,-3.,0.]);Z=5.;H=np.cross(k,E)/Z;close(E@k,0);close(H@k,0);close(np.linalg.norm(E)/np.linalg.norm(H),Z);close(np.cross(E,H),k*(E@E)/Z)
def f19():
    rng=np.random.default_rng(0)
    for a,b in rng.uniform(.1,10,(40,2)):
        r=(b-a)/(a+b);t=2*b/(a+b);close(r*r+a/b*t*t,1,rtol=1e-14)
def f20():
    # Ehat=(1,i,0) under exp(-iwt) traces x to +y
    E=np.array([1,1j,0]);close(np.real(E*np.exp(-1j*np.pi/2)),[0,1,0],atol=1e-15)
def periodic(n=64,S=.6,steps=100):
    dx=1/n;dt=S*dx;k=2*np.pi;w=2/dt*np.arcsin(S*np.sin(k*dx/2));x=np.arange(n)*dx;xh=x+dx/2;e=np.cos(k*x);hm=np.cos(k*xh+w*dt/2);energy=[]
    for j in range(steps):
        hp=hm-S*(np.roll(e,-1)-e);energy.append(.5*dx*(e@e+hm@hp));e=e-S*(hp-np.roll(hp,1));hm=hp
    return e,np.cos(k*x-w*steps*dt),np.array(energy),w

def f21():
    a,b,_,_=periodic();close(a,b,atol=1e-13)
def f22():
    _,_,en,_=periodic();require(np.ptp(en)/en[0]<1e-13)
def f23():
    ws=np.array([periodic(n)[3] for n in (32,64,128)]);err=abs(ws-2*np.pi);require(min(np.log2(err[:-1]/err[1:]))>1.8);print('  wave phase errors',err.tolist())
def f24():
    eps=2.;sigma=.8;dt=.1;a=(eps-sigma*dt/2)/(eps+sigma*dt/2);E=3.;q=0
    for n in range(40):
        new=a*E;q+=sigma*dt*((new+E)/2)**2;E=new
    close(E,3*a**40);close(q,.5*eps*(9-E**2));require(q>=0)
def f25():
    e=0.;dt=.1;eps=2.;J=3.;work=0
    for n in range(10):
        new=e-dt*J/eps;work-=dt*J*(e+new)/2;e=new
    close(.5*eps*e*e,work)
def tmz(nx=24,ny=18,steps=100):
    dx=1/nx;dy=2/ny;dt=.6/np.sqrt(dx**-2+dy**-2);kx=np.pi;ky=np.pi/2;w=2/dt*np.arcsin(dt*np.sqrt((np.sin(kx*dx/2)/dx)**2+(np.sin(ky*dy/2)/dy)**2));x=np.arange(nx+1)*dx;y=np.arange(ny+1)*dy;e=np.sin(kx*x[:,None])*np.sin(ky*y[None,:]);e[[0,-1],:]=0;e[:,[0,-1]]=0;mode=e.copy();hx=.5*dt*np.diff(e,axis=1)/dy;hy=-.5*dt*np.diff(e,axis=0)/dx;energy=[]
    for j in range(steps):
        hp_x=hx-dt*np.diff(e,axis=1)/dy;hp_y=hy+dt*np.diff(e,axis=0)/dx;energy.append(.5*dx*dy*(np.sum(e*e)+np.sum(hx*hp_x)+np.sum(hy*hp_y)));new=e.copy();new[1:-1,1:-1]+=dt*(np.diff(hp_y,axis=0)[:,1:-1]/dx-np.diff(hp_x,axis=1)[1:-1,:]/dy);e,hx,hy=new,hp_x,hp_y
    div=np.diff(hx,axis=0)/dx+np.diff(hy,axis=1)/dy
    return e,mode*np.cos(w*steps*dt),np.array(energy),div

def f26():
    e,ref,_,_=tmz();close(e,ref,atol=2e-13);require(np.all(e[[0,-1],:]==0))
def f27():
    _,_,u,div=tmz();require(np.ptp(u)/u[0]<1e-12);close(div,0,atol=2e-12)
def f28():
    dx=dy=1.;dt=.9;require(dt/dx<1 and dt*np.sqrt(dx**-2+dy**-2)>1)
for i,(label,fn) in enumerate([(x.__name__,x) for x in [f01,f02,f03,f04,f05,f06,f07,f08,f09,f10,f11,f12,f13,f14,f15,f16,f17,f18,f19,f20,f21,f22,f23,f24,f25,f26,f27,f28]],1):check(f'F{i:02}',label,fn)
print(f'{len(passed)}/28 groups passed; NumPy {np.__version__}; SciPy {scipy.__version__}')
```

Observed output from execution:

```text
F01 PASS f01
F02 PASS f02
F03 PASS f03
F04 PASS f04
F05 PASS f05
F06 PASS f06
  FV errors [np.float64(0.001609482220039542), np.float64(0.00040178883968372965), np.float64(0.00010041090484782303)] orders [2.002087242823197, 2.0005215338156956]
F07 PASS f07
F08 PASS f08
F09 PASS f09
F10 PASS f10
F11 PASS f11
F12 PASS f12
  loop errors [np.float64(0.0009002489055446317), np.float64(0.0002252045720712581), np.float64(5.630983610965812e-05), np.float64(1.4077999180073242e-05)]
F13 PASS f13
F14 PASS f14
F15 PASS f15
F16 PASS f16
F17 PASS f17
F18 PASS f18
F19 PASS f19
F20 PASS f20
F21 PASS f21
F22 PASS f22
  wave phase errors [0.006466612459317567, 0.0016153460377319462, 0.0004037547992403745]
F23 PASS f23
F24 PASS f24
F25 PASS f25
F26 PASS f26
F27 PASS f27
F28 PASS f28
28/28 groups passed; NumPy 2.3.5; SciPy 1.17.0
```

Interpretation: F07 measured orders 2.0021 and 2.0005 for smooth scalar FV; F13 polygon midpoint loop errors reduce by approximately 4× per doubling; F23 discrete wave phase error reduces by approximately 4× per doubling. F21/F22 and F26/F27 test the declared native-grid recurrence and modified energy, not arbitrary future boundary implementations. Optional packages, external backends, actual product code and native OS tests have not executed. The advanced gates use the additional analytic contracts of §6 and require real implementations. No independent-provider execution or formal proof claimed.

## Appendix B — specification audit, assumptions and unresolved implementation evidence

Structural audit executed on the assembled document: **60/60** unique ordered work packages, exactly five in each campaign A–L; **165** explicit dependency edges, all reference existing predecessors; topological sort succeeds; F5 transitively covers all prior A–F work, L5 transitively covers all prior A–L work; every G–L package depends transitively on F5; no core package depends on advanced work. Every work package has dependency, implementation, deliverable, acceptance and evidence fields. Reference output contains 28 distinct PASS groups. The first audit exposed a missing F5 prerequisite on K4; corrected it and reran all checks. This checks structural consistency and reference expectations, not implementation acceptance.

Read-only inspection: actual AetherCircuit, AetherMathStudio and AetherScholar README content available in the prior interrupted turn; target and several planned neighbor repository paths returned 404. Native contracts not observed are provisional, and must be inspected during implementation. No repository was modified. OmO native planning fallback only; actual bridge was unavailable. R7 evidence workflow and specialist guidance inform the specification; no separate remote agents, independent provider audit or external CI are claimed.

Material decisions not explicitly prescribed by user: Python scientific stack, typed loopback browser, conservative FV and bounded Yee methods, A–F PEC/periodic rather than open-domain scope, optional advanced FEM/external solvers, proposed licensing and benchmark budgets. These are reversible specification choices, not observed capabilities. No selected backend versions are claimed qualified merely from upstream documentation. Remaining hard blockers for release: actual target inspection, repository implementation and all product tests, native installation matrix, scientific output inspection, actual external integrations and optional backend availability. Every implementation gate remains OPEN.

**Disposition:** specification ready for initial implementation, not a verified software release. Next handoff after this one: AetherMaterials.
