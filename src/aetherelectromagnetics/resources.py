"""Deterministic preflight estimates, not measured memory or elapsed-time claims."""
from dataclasses import asdict,dataclass
from math import prod
from .validation import DomainError,ResourceLimit
ARRAY_BUDGET=256*1024**2
WORKER_BUDGET=512*1024**2
@dataclass(frozen=True)
class Estimate:
    model:str
    native_samples:int
    saved_frames:int
    estimated_array_bytes:int
    estimated_worker_bytes:int
    work_units:int
    method:str
    def report(self):
        return {**asdict(self),"array_budget_bytes":ARRAY_BUDGET,"worker_budget_bytes":WORKER_BUDGET,
                "estimate_only":True}
    def enforce(self):
        if self.estimated_array_bytes>ARRAY_BUDGET or self.estimated_worker_bytes>WORKER_BUDGET:
            raise ResourceLimit("preflight estimate exceeds configured array or worker budget")
        return self

def scalar_estimate(cells,kind="scalar_fv"):
    nx,ny=map(int,cells);n=nx*ny
    if not (2<=nx<=2048 and 2<=ny<=2048 and n<=160000):raise ResourceLimit("scalar reference grid limit")
    # Include field arrays, CSR assembly copies, and conservative band-width
    # estimate for sparse LU fill. Actual RSS depends on SuperLU ordering.
    arrays=8*(22*n+5*(nx+ny+1))
    worker=96*1024**2+3*arrays+n*(200+12*min(nx,ny))
    return Estimate(kind,n,1,arrays,worker,n*min(nx,ny)**2,
                    "field/CSR copies plus bandwidth-based LU planning estimate").enforce()

def project_estimate(p):
    m=p.model;k=m.kind
    if k in ("electrostatic_fv2d","magnetostatic_az2d"):return scalar_estimate(m.domain.cells,k)
    if k in ("yee1d","tmz2d"):
        count=(m.intervals,) if k=="yee1d" else m.intervals
        native=prod(n+1 for n in count)
        frames=1+(m.steps+m.stride-1)//m.stride
        if frames>200:raise ResourceLimit("saved-frame budget")
        arrays=native*8*(frames*(2 if k=="yee1d" else 3)+30)
        # LLVM runtime/JIT allowance is a planning estimate, not a measured cap.
        worker=(256 if p.solver.method=="yee_numba" else 96)*1024**2+2*arrays
        return Estimate(k,native,frames,arrays,worker,native*m.steps,
                        "native staggered fields, saved states and publication copies").enforce()
    if k=="interface":
        return Estimate(k,m.samples,1,m.samples*8*12,96*1024**2+m.samples*8*24,m.samples,"analytic 1D arrays").enforce()
    native=prod(m.grid.samples)
    sources=len(m.sources) if k=="coulomb" else m.segments if k=="loop" else 1
    extra=0
    if k=="coulomb" and m.flux_sphere:extra+=sum(2*n*n for n in m.flux_sphere.orders)*sources
    if getattr(m,"field_lines",None):extra+=2*m.field_lines.steps*len(m.field_lines.seeds_m)*sources
    # A bounded block of pair geometry with six working vector/scalar arrays.
    block=min(native*sources,262144)
    arrays=native*8*18+block*8*12+min(extra,100000)*8*4
    return Estimate(k,native,1,arrays,96*1024**2+2*arrays,native*sources+extra,
                    "blockwise analytic fields, diagnostics and archive copies").enforce()
