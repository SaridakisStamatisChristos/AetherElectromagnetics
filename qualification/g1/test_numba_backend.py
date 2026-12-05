"""Differential and independent scientific oracles for the optional JIT."""
import functools
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests'))
import numpy as np
import pytest
from aetherelectromagnetics.yee import yee1d, tmz2d
from aetherelectromagnetics.validation import DomainError
from aetherelectromagnetics import solve, load_run, validate
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.models import Project

# This suite is explicitly run in the accelerated job, not silently skipped.
TOL = 2e-12


def assert_parity(ref, got):
    assert set(ref) == set(got)
    energy_key = next(k for k in ref if k.startswith("modified_energy"))
    energy_scale = max(float(np.max(abs(ref[energy_key]))), np.finfo(float).tiny)
    for k, expected in ref.items():
        actual = got[k]
        if not isinstance(expected, np.ndarray):
            assert actual == expected, k
            continue
        assert expected.shape == actual.shape and actual.dtype == expected.dtype, k
        assert np.all(np.isfinite(actual)), k
        if k.startswith("closure_"):
            assert np.max(abs(actual - expected)) <= TOL * energy_scale, k
            assert np.max(abs(actual)) <= 1e-10 * energy_scale, k
            continue
        scale = max(float(np.max(abs(expected), initial=0.0)), np.finfo(float).tiny)
        if k == "max_div_B_T_m":
            # Use a physical B/spacing scale, not a near-zero residual itself.
            dx = ref["x_E_m"][1] - ref["x_E_m"][0]
            dy = ref["y_E_m"][1] - ref["y_E_m"][0]
            scale = max(scale, np.max(abs(ref["H_x_A_m"])) / dx,
                        np.max(abs(ref["H_y_A_m"])) / dy)
            # Direct randomized cases below use dimensionless mu near unity;
            # independent nonunit-mu and SI divergence checks are separate.
        np.testing.assert_allclose(actual, expected, rtol=0, atol=TOL * scale, err_msg=k)


@pytest.mark.parametrize("boundary", ["periodic", "pec"])
def test_mode_and_irregular_schedule(boundary):
    args = dict(length_m=1., intervals=64, steps=100, stride=20, eps=1., mu=1.,
                boundary=boundary, mode=3, save_indices=(0, 7, 42, 100))
    assert_parity(yee1d(**args), yee1d(**args, backend="numba"))


@pytest.mark.parametrize("seed", range(12))
def test_heterogeneous_1d(seed):
    rng = np.random.default_rng(seed)
    n = 21 + seed
    periodic = seed % 2 == 0
    size = n if periodic else n + 1
    eps = rng.uniform(1, 4, size)
    mu = rng.uniform(.7, 2, n)
    sigma = rng.uniform(0, .3, size)
    initial = rng.normal(size=size)
    source = rng.normal(size=size)
    if not periodic:
        initial[[0, -1]] = 0
        source[[0, -1]] = 0
    args = dict(length_m=1., intervals=n, steps=60, stride=7, eps=eps, mu=mu,
                sigma=sigma, E0=initial, Hminus=rng.normal(size=n),
                boundary="periodic" if periodic else "pec", current=lambda t: source*np.cos(t))
    assert_parity(yee1d(**args), yee1d(**args, backend="numba"))


@pytest.mark.parametrize("seed", range(12))
def test_anisotropic_heterogeneous_tmz(seed):
    rng = np.random.default_rng(seed+100)
    nx, ny = 10+seed, 9+seed%5
    es = nx+1, ny+1
    e = rng.normal(size=es)
    e[[0,-1],:] = 0
    e[:,[0,-1]] = 0
    source = rng.normal(size=es)
    source[[0,-1],:] = 0
    source[:,[0,-1]] = 0
    # Explicit native B from the discrete curl of a scalar is divergence free.
    dx,dy = 1/nx, 1.5/ny
    potential = rng.normal(size=es)
    mux = rng.uniform(.8,2,(nx+1,ny))
    muy = rng.uniform(.8,2,(nx,ny+1))
    hx = np.diff(potential,axis=1)/dy/mux
    hy = -np.diff(potential,axis=0)/dx/muy
    args = dict(length_m=(1.,1.5),intervals=(nx,ny),steps=60,stride=7,
                eps=rng.uniform(1,3,es), mu_x=mux,mu_y=muy,
                sigma=rng.uniform(0,.3,es), E0=e,Hxminus=hx,Hyminus=hy,
                current=lambda t:source*np.sin(t+1))
    assert_parity(tmz2d(**args), tmz2d(**args,backend="numba"))


def test_si_cavity():
    from aetherelectromagnetics.constants import MU0
    args = dict(length_m=(1.,2.),intervals=(32,24),steps=500,stride=50,mode=(2,3))
    ref,got = tmz2d(**args),tmz2d(**args,backend="numba")
    assert_parity(ref,got)
    dx,dy = 1/32,2/24
    div = np.diff(MU0*got["H_x_A_m"],axis=1)/dx + np.diff(MU0*got["H_y_A_m"],axis=2)/dy
    scale = max(np.max(abs(MU0*got["H_x_A_m"]))/dx,np.max(abs(MU0*got["H_y_A_m"]))/dy)
    assert np.max(abs(div)) <= 1e-10*scale
    np.testing.assert_allclose(got["max_div_B_T_m"][::50],np.max(abs(div),axis=(1,2)),rtol=0,atol=2e-12*scale)


@pytest.mark.parametrize("name", ["test_F21_discrete_mode","test_F22_staggered_energy",
    "test_F23_dispersion_order","test_F24_passive_decay","test_F25_source_work",
    "test_F26_rectangular_cavity","test_F27_native_divergence","test_F28_cfl_rejection"])
def test_independent_original_oracles(name, monkeypatch):
    import test_r7_oracles as original
    monkeypatch.setattr(original,"yee1d",functools.partial(yee1d,backend="numba"))
    monkeypatch.setattr(original,"tmz2d",functools.partial(tmz2d,backend="numba"))
    getattr(original,name)()


@pytest.mark.parametrize("backend", ["numpy","numba"])
def test_invalid_and_nonfinite(backend):
    with pytest.raises(DomainError,match="CFL"):
        yee1d(1,10,2,eps=1,mu=1,dt=1,backend=backend)
    with pytest.raises(DomainError,match="divergence"):
        tmz2d((1,1),(4,4),2,Hxminus=np.arange(20).reshape(5,4),backend=backend)
    with pytest.raises(DomainError,match="PEC"):
        tmz2d((1,1),(4,4),2,current=lambda t:1,backend=backend)
    with np.errstate(over="ignore",invalid="ignore"):
        with pytest.raises(FloatingPointError):
            yee1d(1,10,2,eps=1,mu=1,E0=1e308,backend=backend)


def test_callbacks_and_snapshot_order():
    def run(backend):
        events=[]
        count=0
        def cancel():
            nonlocal count
            count+=1
            events.append(("cancel",count))
            return count==12
        def source(t):
            events.append(("source",t))
            return np.zeros((25,25))
        got=tmz2d((1,1),(24,24),40,stride=5,mode=(1,2),current=source,
                  cancel=cancel,progress=lambda i,n:events.append(("progress",i,n)),
                  backend=backend)
        return got,events
    a,ea=run("numpy")
    b,eb=run("numba")
    assert ea==eb and a["status"]==b["status"]=="CANCELLED"
    assert_parity(a,b)


def test_project_provenance_and_default(tmp_path):
    p=example("periodic-mode")
    reference=solve(p,tmp_path/"reference")
    data=p.model_dump(mode="json") if isinstance(p,Project) else p
    data["solver"]["method"]="yee_numba"
    assert validate(data)["status"]=="OK"
    run=solve(data,tmp_path/"accelerated")
    assert run.status=="OK",run.manifest
    loaded=load_run(run.path)
    assert loaded.manifest["backend"]=="numba-v0.1"
    assert loaded.manifest["environment"]["numba"]
    assert loaded.manifest["environment"]["llvmlite"]
    assert reference.manifest["fingerprint"]!=loaded.manifest["fingerprint"]
    for field in ("E_y_V_m","H_z_A_m"):
        np.testing.assert_allclose(reference.arrays[field],loaded.arrays[field],
                                   rtol=0,atol=2e-12*np.max(abs(reference.arrays[field])))
    wrong=example("layered-capacitor").model_dump(mode="json")
    wrong["solver"]["method"]="yee_numba"
    assert validate(wrong)["status"]=="DOMAIN_ERROR"


def test_unavailable_is_explicit(monkeypatch):
    monkeypatch.setitem(sys.modules,"numba",None)
    with pytest.raises(DomainError,match="Numba unavailable"):
        yee1d(1,16,2,backend="numba")
    assert yee1d(1,16,2)["status"]=="OK"


def test_actual_nopython_dispatchers():
    from aetherelectromagnetics import accelerated
    yee1d(1,16,2,backend="numba")
    tmz2d((1,1),(8,8),2,backend="numba")
    for kernel in (accelerated.magnetic_1d,accelerated.electric_1d,
                   accelerated.magnetic_2d,accelerated.electric_2d):
        assert kernel.nopython_signatures
        assert kernel.targetoptions["fastmath"] is False
