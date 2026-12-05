import numpy as np
import pytest
from aetherelectromagnetics import solve,available_views,preview_field,compare_fields,probe_history,refinement_study,sweep,make_figure
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.models import Project
from aetherelectromagnetics.figure import field_slice,probe
from aetherelectromagnetics.validation import DomainError

def test_rectangular_native_axes_and_probe(tmp_path):
    p=example("layered-capacitor").model_dump(mode="json")
    p["model"]["domain"]["cells"]=[160,80]
    r=solve(p,tmp_path);d=preview_field(r,"D_x_C_m2")
    assert d["extent_m"]==[0,.02,0,.01]
    assert d["native_shape"]==[161,80]
    assert len(d["x_m"])<=128 and d["x_m"][-1]==pytest.approx(.02)
    assert d["render_indices"][0][-1]==160
    for i,j in ((0,0),(80,40),(160,79),(13,29)):
        x=i*.02/160;y=(j+.5)*.01/80
        v=probe(r,"D_x_C_m2",0,x,y)
        assert v["value"]==pytest.approx(r.arrays["D_x_C_m2"][i,j],rel=1e-14)
    v=preview_field(r,"E_interface_x_left_V_m")
    assert v["native_shape"]==[159,80]
    assert v["x_m"][0]==pytest.approx(.02/160)

def test_signed_views_and_fieldlines(tmp_path):
    r=solve(example("charge-and-dipole"),tmp_path)
    assert "E_V_m:x" in {v["name"] for v in available_views(r)}
    v=preview_field(r,"E_V_m:x");assert v["scale"][0]==-v["scale"][1]
    assert len(v["fieldlines"])>0 and len(v["sources"])==2
    x=r.arrays["x_m"][5];y=r.arrays["y_m"][6]
    q=probe(r,"E_V_m:x",0,x,y)
    assert q["value"]==r.arrays["E_V_m"][5,6,0]
    assert q["components"]==r.arrays["E_V_m"][5,6].tolist()

def test_common_scale_and_actual_time(tmp_path):
    p=example("periodic-mode").model_dump(mode="json")
    a=solve(p,tmp_path);p["model"]["intervals"]=64
    b=solve(p,tmp_path)
    result=compare_fields(a,b,"H_z_A_m",2)
    assert result["right_index"]==int(np.argmin(abs(b.arrays["time_H_s"]-a.arrays["time_H_s"][2])))
    assert result["time_difference_s"]==pytest.approx(result["right"]["time_s"]-result["left"]["time_s"])
    assert result["common_scale"][0]<=min(result["left"]["scale"][0],result["right"]["scale"][0])
    h=probe_history(a,"H_z_A_m",float(a.arrays["x_H_m"][2]))
    np.testing.assert_equal(h["series"][0]["values"],a.arrays["H_z_A_m"][:,2])
    np.testing.assert_equal(h["time_s"],a.arrays["time_H_s"])
    view=preview_field(a,"physical:S_x_W_m2",2,scale_mode="frame")
    assert view["value_kind"].startswith("approximate") and view["time_s"]==a.arrays["time_E_s"][2]

def test_manufactured_refinement_and_three_sweeps(tmp_path):
    rows=refinement_study(example("poisson-manufactured"),workspace=tmp_path)
    assert all(r["status"]=="OK" for r in rows)
    assert len({r["run_id"] for r in rows})==3
    assert min(r["observed_order"] for r in rows[1:])>=1.8
    for p,path,values in ((example("layered-capacitor"),"model.materials.1.eps_r",[1,2,4,-1]),(example("polarized-wave"),"model.frequency_Hz",[1e8,2e8,3e8])):
        rows=sweep(p,path,values,workspace=tmp_path)
        assert all(r["status"]=="OK" for r in rows[:3])
        assert len({r["run_id"] for r in rows[:3]})==3
        if len(values)==4:assert rows[-1]["status"]=="DOMAIN_ERROR"

@pytest.mark.parametrize("name,preset",[
    ("layered-capacitor","potential-and-flux"),("loop-axis","magnetic-comparison"),
    ("periodic-mode","propagation-and-energy"),("tmz-cavity","cavity-convergence")])
def test_four_publication_presets(name,preset,tmp_path):
    from PIL import Image
    r=solve(example(name),tmp_path)
    f=make_figure(r,preset,tmp_path/(preset+".svg"),theme="scientific_dark")
    assert "<svg" in f.read_text(encoding="utf-8")
    f=make_figure(r,preset,tmp_path/(preset+".png"),pixels=(640,480),transparent=True)
    with Image.open(f) as im:assert im.size==(640,480) and im.mode=="RGBA"
