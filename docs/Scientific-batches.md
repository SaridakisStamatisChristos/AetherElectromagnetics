# Scientific batches

The local studio uses the same typed SDK computations as CLI, but sweeps and studies execute in an isolated spawned worker. One solve or scientific batch may be active at a time. Batch cancellation/timeout removes unpublished staging; successful children are validated before publication. The existing synchronous endpoints are wrappers over the same bounded worker; the UI polls the asynchronous batch endpoint and exposes cancellation.

Magnetic interfaces report native tangential H and material-sided tangential B, separate from the compatible reconstructed normal B. Electric dipole convergence compares exact pair and far-field vector E along the dipole axis at successively larger distances. Wave dispersion study uses three or more grids, keeps physical domain, CFL and observation time fixed, and reports continuum and discrete frequencies and actual native eigenmode errors. No extra solver backend is implied.

The schema-driven editor allows typed arrays, optional source/flux/fieldline configurations, compatible boundary choices, and model-specific solver selection. Numerical and cross-field physical validity is enforced by the server before Save/Run. Invalid raw JSON is not executed.
