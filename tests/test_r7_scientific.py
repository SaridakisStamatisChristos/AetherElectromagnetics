"""R7 contract closure: independent physical diagnostics and falsifiers."""
import numpy as np
import pytest
from aetherelectromagnetics import (coulomb,flux_convergence,fieldline_bundle,pair_energy,
    fv_circulation,physical_wave_snapshot,separated_pulse_interface,solve,magnetostatic)
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.models import Project
from aetherelectromagnetics.validation import DomainError

def test_flux_off_center_and_exterior():
    p=[[.3,.1,0],[2.,0,0]];q=[2.,-3.]
    a=flux_convergence([0,0,0],1,p,q,eps=7,orders=(4,8,16,32,64))
    assert a["enclosed_charge_C"]==2
    assert a["abs_error_C"][-1]<1e-10
    assert a["abs_error_C"][0]>a["abs_error_C"][-1]
    with pytest.raises(DomainError):flux_convergence([0,0,0],1,[[1,0,0]],[1])

def test_pair_and_fieldlines():
    p=[[-.5,0,0],[.5,0,0]];q=[2.,-2.]
    assert pair_energy(p,q,eps=1)["potential_energy_J"]==pytest.approx(-1/np.pi)
    assert pair_energy([[0,0,0],[0,0,0]],q)["status"]=="SINGULAR"
    a=fieldline_bundle(lambda p:coulomb(p,[[0,0,0]],[1],eps=1,exclusion_m=.1),
                        [[.3,0,0],[0,0,0]],[[-1]*3,[1]*3],.1,steps=30)
    assert a["stop_reasons"]==["boundary","mask"]
    assert a["offsets"][1]==a["offsets"][2]
    assert np.all(np.diff(a["vertices_m"][:,0])>0)

def test_magnetic_native_circulation_and_boundary():
    n=(16,12);J=np.zeros(n);J[5:10,3:7]=2.5
    b={s:{"kind":"dirichlet","value":2.} for s in ("xmin","xmax","ymin","ymax")}
    a=magnetostatic([2.,1.],n,mu=np.where(np.indices(n)[0]<8,1.,4.),J_z=J,boundaries=b)
    a["source_density"]=J
    for box in (None,(4,2,11,8),(0,0,5,3)):
        v=fv_circulation(a,box)
        assert v["circulation_A"]==pytest.approx(v["enclosed_current_A"],abs=1e-11)
    assert np.all(a["B_x_compatible_T"][[0,-1],:]==0)
    assert np.all(a["B_y_compatible_T"][:,[0,-1]]==0)
    c=magnetostatic([2.,1.],n,mu=np.where(np.indices(n)[0]<8,1.,4.),J_z=-J,boundaries=b)
    np.testing.assert_allclose(c["B_x_T"],-a["B_x_T"],atol=1e-12)
    assert c["energy_J_m"]==pytest.approx(a["energy_J_m"])

def test_separated_pulse_reflection():
    coarse=separated_pulse_interface(1200)
    fine=separated_pulse_interface(2400)
    for result in (coarse,fine):
        assert abs(result["R"]-1/9)<.002
        assert abs(result["T"]-8/9)<.002
        assert abs(result["balance"])<1e-10
        assert result["interface_electric_energy_fraction"]<1e-4
    assert abs(fine["R"]-1/9)<abs(coarse["R"]-1/9)

def test_physical_wave_collocation(tmp_path):
    p=example("periodic-mode");run=solve(p,tmp_path)
    v=physical_wave_snapshot(run,0)
    assert v["time_s"]==0 and v["method"].startswith("approximate")
    assert v["E_y_V_m"].shape==v["H_z_A_m"].shape
    np.testing.assert_allclose(v["S_x_W_m2"],v["E_y_V_m"]*v["H_z_A_m"])
    assert np.all(v["energy_density_J_m3"]>=0)
    assert np.all(run.arrays["boundary_energy_flux_J_m2"]==0)
    q=solve(example("tmz-cavity"),tmp_path)
    a=physical_wave_snapshot(q,2)
    assert a["S_x_W_m2"].shape==q.arrays["E_z_V_m"][2].shape
    np.testing.assert_allclose(a["S_x_W_m2"],-a["E_z_V_m"]*a["H_y_A_m"])
    np.testing.assert_allclose(a["S_y_W_m2"],a["E_z_V_m"]*a["H_x_A_m"])

def test_diagnostics_through_project(tmp_path):
    p=example("charge-and-dipole").model_dump(mode="json")
    p["model"]["flux_sphere"]={"center_m":[0,0,0],"radius_m":.6}
    p["model"]["field_lines"]={"seeds_m":[[.4,0,0]],"bounds_m":[[-1]*3,[1]*3],"step_m":.04,"steps":40}
    r=solve(Project.model_validate(p),tmp_path)
    assert r.status=="OK"
    assert r.arrays["fieldline_vertices_m"].shape[1]==3
    assert abs(r.arrays["flux_C"][-1])<1e-12
    assert r.manifest["diagnostics"]["pair_energy"]["status"]=="OK"
    assert r.manifest["fields"]["fieldline_vertices_m"]["unit"]=="m"
