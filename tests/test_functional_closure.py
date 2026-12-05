import numpy as np
from aetherelectromagnetics.gallery import additional_example,example
from aetherelectromagnetics import solve,load_run
from aetherelectromagnetics.series import diagnostic_series
from aetherelectromagnetics.analytic import fieldline
from aetherelectromagnetics.diagnostics import physical_wave_snapshot

def test_additional_plates(tmp_path):
    p=additional_example("ideal-plates");r=solve(p,tmp_path)
    assert r.status=="OK",r.manifest
    assert r.manifest["diagnostics"]["capacitance_F"]>0
    np.testing.assert_allclose(r.arrays["E_V_m"][...,0],500)
    assert load_run(r.path).status=="OK"

def test_loop_diagnostic_data(tmp_path):
    r=solve(example("loop-axis"),tmp_path)
    assert r.status=="OK"
    for name in ("loop-refinement","loop-far-field"):
        chart=diagnostic_series(r)[name]
        assert np.all(np.diff(chart["series"][0]["values"])<0)
    assert r.manifest["fields"]["loop_far_distance_m"]["unit"]=="m"

def test_fieldline_cannot_tunnel_sphere():
    def e(p):return {"valid":np.linalg.norm(p,axis=1)>.05,"E_V_m":np.tile([1.,0,0],(len(p),1))}
    path,reason=fieldline(e,[-.3,0,0],[[-1,-1,-1],[1,1,1]],.5,2,exclusion_spheres=([[0,0,0]],[.05]))
    assert reason=="mask" and len(path)==1

def test_passive_physical_energy_nonnegative(tmp_path):
    r=solve(example("tmz-cavity"),tmp_path)
    assert r.status=="OK"
    assert np.min(physical_wave_snapshot(r,1)["energy_density_J_m3"])>=0


def test_prescribed_force_polarization_boundary_study(tmp_path):
    import numpy as np
    from aetherelectromagnetics import solve,prescribed_force,boundary_sensitivity
    from aetherelectromagnetics.gallery import example,additional_example
    from aetherelectromagnetics.series import diagnostic_series
    r=solve(additional_example("uniform-magnetic-field"),tmp_path/"uniform")
    assert r.status=="OK"
    f=prescribed_force(r,2.,[3.,0.,0.],0.,0.)
    np.testing.assert_allclose(f["force_N"],[0.,0.,.006],rtol=1e-12,atol=1e-14)
    name=next(n for n in __import__("aetherelectromagnetics.gallery",fromlist=["list_examples"]).list_examples() if "plane" in n or "polarization" in n)
    w=solve(example(name),tmp_path/"wave")
    assert w.status=="OK"
    assert len(diagnostic_series(w)["polarization"]["time_s"])==129
    study=boundary_sensitivity(example("current-box"),[.6625,.5125],(1,2,3),tmp_path/"study")
    assert [c["status"] for c in study["cases"]]==["OK"]*3
    assert study["cases"][0]["delta_from_baseline_T"]==0
    assert study["cases"][1]["delta_from_baseline_T"]>0
    for case in study["cases"]:
        np.testing.assert_allclose(case["native_m"],[.6625,.5125],atol=1e-12)
