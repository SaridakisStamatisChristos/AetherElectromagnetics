import copy,json,time,sys,subprocess
from pathlib import Path
import numpy as np
import pytest
from aetherelectromagnetics import (solve,load_run,validate,exchange,validate_exchange,
    exchange_capabilities,negotiate_exchange,import_experiment,migrate_run,write_schemas,evaluate_points,
    dispersion_study,make_figure,coulomb,wire,interface,magnetostatic,electrostatic)
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.workspace import canonical,digest,atomic_json,file_hash,read_json,_field_metadata,load_project
from aetherelectromagnetics.validation import DomainError,ResourceLimit
from aetherelectromagnetics.study_jobs import StudyJobs
from aetherelectromagnetics.views import field_slice
from aetherelectromagnetics.video import frames,validate_timeline

def test_live_schemas_and_metadata_migration(tmp_path):
    paths=write_schemas(tmp_path/"schemas")
    assert len(paths)==6 and all(Path(p).is_file() for p in paths)
    assert len(read_json(tmp_path/"schemas/exchange-v1.json")["oneOf"])==6
    r=solve(example("periodic-mode"),tmp_path/"old")
    assert r.status=="OK"
    assert r.manifest["metadata_version"]==3
    assert "implementation_sha256" in r.manifest["environment"]
    assert r.manifest["fields"]["x_H_m"]["coordinate_support"]=={}
    assert r.manifest["fields"]["x_H_m"]["native_offsets"]["x"]=="half cell"
    assert r.manifest["fields"]["H_z_A_m"]["coordinate_support"]["x"]=="x_H_m"
    m=read_json(r.path);m["metadata_version"]=2
    m["fields"]={k:_field_metadata(k,v,m["requested_model"],r.arrays,2) for k,v in r.arrays.items()}
    atomic_json(r.path,m);old_hash=file_hash(r.path)
    old=load_run(r.path);new=migrate_run(old.path,tmp_path/"migration")
    assert new.manifest["metadata_version"]==3 and new.run_id!=old.run_id
    assert file_hash(old.path)==old_hash
    assert new.manifest["environment"]==old.manifest["environment"]
    assert new.manifest["diagnostics"]["migration"]["source_manifest_sha256"]==old_hash
    for k in old.arrays:np.testing.assert_equal(new.arrays[k],old.arrays[k])

def test_native_field_exchange_and_experiment(tmp_path):
    r=solve(example("layered-capacitor"),tmp_path/"native")
    packet=exchange(r,"native_field",field="D_x_C_m2")
    assert packet["payload"]["fields"]["D_x_C_m2"]["coordinate_support"]["x"]=="x_face_m"
    assert packet["payload"]["values"]["x_face_m"]==r.arrays["x_face_m"].tolist()
    assert validate_exchange(packet)==packet
    bad=copy.deepcopy(packet);bad["payload"]["fields"]["D_x_C_m2"]["unit"]="T";bad["payload"]["unit"]="T"
    bad["sha256"]=digest(canonical({k:v for k,v in bad.items() if k!="sha256"}))
    with pytest.raises(DomainError):validate_exchange(bad)
    e=exchange(r,"experiment");p=import_experiment(e,tmp_path/"import/project.json")
    assert p==load_project(r.path.parent/"input.json")
    replay=solve(p,tmp_path/"replay");assert replay.manifest["fingerprint"]==r.manifest["fingerprint"]
    assert negotiate_exchange(exchange_capabilities())["kinds"]==exchange_capabilities()["kinds"]
    with pytest.raises(DomainError):negotiate_exchange({"protocol":"bad","schema_versions":[1]})

def test_requested_outputs_and_preflight(tmp_path):
    data=example("layered-capacitor").model_dump(mode="json")
    data["outputs"]={"fields":["phi","D_faces"],"diagnostics":["charge_balance","capacitance_per_m"]}
    assert solve(data,tmp_path/"ok").status=="OK"
    data["outputs"]["fields"]=["magnetic_unavailable"]
    assert validate(data)["status"]=="DOMAIN_ERROR"
    assert solve(data,tmp_path/"bad").status=="DOMAIN_ERROR"
    data=example("layered-capacitor").model_dump(mode="json")
    data["model"]["boundaries"]={s:{"kind":"normal_D","value_C_m2":0} for s in ("xmin","xmax","ymin","ymax")}
    data["model"]["sources"]=[{"id":"q","kind":"uniform","value":1,"unit":"C/m^3"}]
    assert validate(data)["status"]=="DOMAIN_ERROR"

def test_vectorized_frozen_sampling_and_interface(tmp_path):
    r=solve(example("layered-capacitor"),tmp_path)
    x=r.arrays["x_face_m"];y=r.arrays["y_m"]
    pts=[[x[i],y[j]] for i,j in [(0,0),(2,5),(10,12),(len(x)-1,len(y)-1)]]
    result=evaluate_points(r,pts+[[-1,0]],field="D_x_C_m2")
    np.testing.assert_equal(result["values"][:4],[r.arrays["D_x_C_m2"][i,j] for i,j in [(0,0),(2,5),(10,12),(len(x)-1,len(y)-1)]])
    assert not result["valid"][-1] and np.isnan(result["values"][-1])
    p=example("dielectric-interface");a=solve(p,tmp_path/"interface")
    pts=np.column_stack([a.arrays["x_m"],np.zeros(len(a.arrays["x_m"])),np.zeros(len(a.arrays["x_m"]))])
    q=evaluate_points(p,pts)
    np.testing.assert_equal(q["E_V_m"][:,1],a.arrays["E_y_V_m"])
    np.testing.assert_equal(q["H_A_m"][:,2],a.arrays["H_z_A_m"])

def test_dispersion_production_and_magnetic_sided_data(tmp_path):
    p=example("periodic-mode").model_dump(mode="json")
    p["model"]["intervals"]=24;p["model"]["steps"]=32;p["model"]["stride"]=2;p["model"]["mode"]=1
    study=dispersion_study(p,workspace=tmp_path/"study")
    assert all(c["status"]=="OK" for c in study["cases"])
    assert min(c["observed_order"] for c in study["cases"][1:])>=1.8
    for row in study["cases"]:
        assert row["mode_probe_max_error_V_m"]<1e-10
        assert load_run(tmp_path/"study/runs"/row["run_id"]).status=="OK"
    q=example("current-box").model_dump(mode="json")
    q["model"]["materials"].append({"id":"high","mu_r":4})
    q["model"]["regions"]=[{"id":"slab","bounds_m":[.5,0,1,1],"material_id":"high"}]
    r=solve(q,tmp_path/"mag");assert r.status=="OK"
    np.testing.assert_allclose(r.arrays["B_interface_x_right_T"][19],4*r.arrays["B_interface_x_left_T"][19],rtol=1e-12,atol=1e-20)

def test_scientific_publication_and_video_guards(tmp_path):
    r=solve(example("periodic-mode"),tmp_path/"run")
    f=make_figure(r,"propagation-and-energy",tmp_path/"plate.svg",publication={"layout":"scientific-plate","annotation":"Native experiment","diagnostic":"probe","probe_m":[.25,0]},pixels=(1280,720))
    text=f.read_text(encoding="utf-8");assert "Native experiment" in text and "Numerical evidence" in text and "<!DOCTYPE" not in text and "<script" not in text
    meta=read_json(f.with_suffix(".svg.json"));assert meta["panel_layout"]=="scientific-plate" and meta["figure_sha256"]==file_hash(f)
    with pytest.raises(DomainError):frames(r,tmp_path/"static",field="eps_F_m")
    with pytest.raises(ResourceLimit):validate_timeline(60,30,(4096,4096))
    with pytest.raises(DomainError):validate_timeline(True,1,(1280,720))
    f=frames(r,tmp_path/"frames",fps=4,seconds=1,field="H_z_A_m",pixels=(640,480),publication={"layout":"field-only","annotation":"H half steps"})
    manifest=read_json(f)
    assert manifest["time_axis"]=="time_H_s"
    for row in manifest["frames"]:
        assert row["physical_time_s"]==r.arrays["time_H_s"][row["native_index"]]
        assert row["figure_manifest_sha256"]==file_hash(f.parent/(row["file"]+".json"))

def test_spawned_batch_and_cancellation(tmp_path):
    j=StudyJobs(tmp_path)
    try:
        p=example("layered-capacitor")
        s=j.start(p,"sweep",{"parameter":"model.materials.1.eps_r","values":[1,4,-1]},tmp_path/"result")
        result=j.wait(s["id"])
        assert result["status"]=="OK",result
        assert [c["status"] for c in result["result"]]==["OK","OK","DOMAIN_ERROR"]
        assert len(list((tmp_path/"result/runs").glob("*/run.json")))==2
        s=j.start(p,"sweep",{"parameter":"model.materials.1.eps_r","values":[1,2,3,4,5]},tmp_path/"cancel")
        j.cancel(s["id"]);result=j.wait(s["id"])
        assert result["status"]=="CANCELLED" and not list((tmp_path/"cancel/runs").glob("*/run.json"))
    finally:j.close()

def test_seeded_covariance_and_impedance():
    rng=np.random.default_rng(20261205)
    for _ in range(50):
        rot,_=np.linalg.qr(rng.normal(size=(3,3)));rot[:,0]*=np.linalg.det(rot)
        pos=rng.uniform(-1,1,(4,3));q=rng.uniform(-2,2,4);pts=rng.uniform(3,5,(6,3));shift=rng.uniform(-2,2,3)
        a=coulomb(pts,pos,q,eps=1);b=coulomb(pts@rot.T+shift,pos@rot.T+shift,q,eps=1)
        np.testing.assert_allclose(a["phi_V"],b["phi_V"],rtol=1e-12,atol=1e-13)
        np.testing.assert_allclose(a["E_V_m"]@rot.T,b["E_V_m"],rtol=1e-12,atol=1e-13)
        parts=sum((coulomb(pts,pos[i:i+1],q[i:i+1],eps=1)["E_V_m"] for i in range(len(q))))
        np.testing.assert_allclose(a["E_V_m"],parts,rtol=1e-12,atol=1e-13)
    for _ in range(40):
        axis=rng.normal(size=3);axis/=np.linalg.norm(axis);rad=np.cross(axis,np.eye(3)[np.argmin(abs(axis))]);rad/=np.linalg.norm(rad)
        distance=rng.uniform(.1,10);current=rng.uniform(-10,10);mu=rng.uniform(.1,10)
        value=wire([distance*rad],current,axis=axis,mu=mu)["B_T"][0]
        np.testing.assert_allclose(value,mu*current/(2*np.pi*distance)*np.cross(axis,rad),rtol=1e-12,atol=1e-13)
        z1,z2=np.exp(rng.uniform(-15,15,2));a=interface(z1,z2)
        assert abs(a["R"]+a["T"]-1)<2e-15
        assert a["r"]==pytest.approx((z2-z1)/(z2+z1),rel=1e-12,abs=1e-15)

def test_neumann_electric_gauge():
    n=(12,9);rho=np.zeros(n);rho[2,2]=2;rho[8,6]=-2
    b={s:{"kind":"neumann","value":0} for s in ("xmin","xmax","ymin","ymax")}
    a=electrostatic([2.,1.],n,1.,rho,b,gauge=(0,0));c=electrostatic([2.,1.],n,1.,rho,b,gauge=(11,8))
    np.testing.assert_allclose(a["D_x_C_m2"],c["D_x_C_m2"],rtol=1e-10,atol=1e-12)
    np.testing.assert_allclose(a["D_y_C_m2"],c["D_y_C_m2"],rtol=1e-10,atol=1e-12)
