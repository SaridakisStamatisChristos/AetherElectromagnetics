import json,time,sys,subprocess
from pathlib import Path
import numpy as np
import pytest
from pydantic import ValidationError
from fastapi.testclient import TestClient
from aetherelectromagnetics.gallery import example,list_examples
from aetherelectromagnetics import solve,load_run,make_figure,export,sweep
from aetherelectromagnetics.workspace import save_project,load_project,read_json
from aetherelectromagnetics.models import Project
from aetherelectromagnetics.validation import DomainError
from aetherelectromagnetics.figure import probe
from aetherelectromagnetics.studio import create_app

def test_all_14_gallery(tmp_path):
    names=list_examples();assert len(names)==14
    for name in names:
        p=example(name);r=solve(p,tmp_path/name)
        assert r.status=="OK",(name,r.manifest["diagnostics"])
        loaded=load_run(r.path)
        assert loaded.manifest["fingerprint"]==r.manifest["fingerprint"]
        for k,a in r.arrays.items():np.testing.assert_equal(loaded.arrays[k],a)
        assert all(not a.flags.writeable for a in loaded.arrays.values())

def test_immutable_revision_and_tamper(tmp_path):
    p=example("uniform-field");f=tmp_path/"project.json";p=save_project(p,f)
    q=save_project(p,f,expected_revision=0);assert q.revision==1
    with pytest.raises(DomainError):save_project(p,f,expected_revision=0)
    assert load_project(f).revision==1
    r=solve(q,tmp_path)
    with (r.path.parent/"fields.npz").open("ab") as h:h.write(b"tamper")
    with pytest.raises(DomainError):load_run(r.path)

@pytest.mark.parametrize("bad",["nan","eps","future","region","unknown","sigma","bc"])
def test_schema_adversaries(bad):
    p=example("layered-capacitor").model_dump(mode="json")
    if bad=="nan":p["model"]["domain"]["length_m"][0]=float("nan")
    if bad=="eps":p["model"]["materials"][0]["eps_r"]=-1
    if bad=="future":p["schema_version"]=2
    if bad=="region":p["model"]["regions"][0]["bounds_m"][0]=.010001
    if bad=="unknown":p["model"]["exec"]="print(1)"
    if bad=="sigma":p["model"]["materials"][0]["sigma_S_m"]=-2
    if bad=="bc":del p["model"]["boundaries"]["xmin"]
    with pytest.raises(ValidationError):Project.model_validate(p)

def test_exports_and_plot(tmp_path):
    p=example("layered-capacitor");r=solve(p,tmp_path)
    f=make_figure(r,"potential-and-flux",tmp_path/"plate.svg")
    svg=f.read_text(encoding="utf-8")
    assert "<svg" in svg and "<script" not in svg and "phi_V [V]" in svg
    make_figure(r,"potential-and-flux",tmp_path/"plate.png",pixels=(640,480),transparent=True)
    from PIL import Image
    with Image.open(tmp_path/"plate.png") as im:assert im.size==(640,480)
    for fmt in ("npz","json","csv"):assert export(r,fmt,tmp_path/("fields."+fmt)).is_file()
    with np.load(tmp_path/"fields.npz",allow_pickle=False) as a:np.testing.assert_equal(a["phi_V"],r.arrays["phi_V"])
    v=probe(r,"phi_V",0,float(r.arrays["x_m"][7]),float(r.arrays["y_m"][6]))
    assert v["value"]==r.arrays["phi_V"][7,6]
    c=sweep(p,"model.domain.cells",[[20,10],[40,20],[80,40]],workspace=tmp_path)
    assert all(v["status"]=="OK" for v in c) and len({v["run_id"] for v in c})==3

def test_http_workflow(tmp_path):
    base="http://127.0.0.1:8772"
    with TestClient(create_app(tmp_path),base_url=base) as client:
        assert client.get("/").status_code==200
        assert client.get("/assets/studio.js").status_code==200
        assert client.get("/api/v1/examples").status_code==200
        p=client.get("/api/v1/examples/uniform-field").json()
        assert client.post("/api/v1/projects",json=p).status_code==403
        token=client.get("/api/v1/session").json()["token"]
        headers={"origin":base,"x-aether-token":token}
        assert client.post("/api/v1/projects",json=p,headers=headers).status_code==200
        pid=p["project_id"]
        v=client.put("/api/v1/projects/"+pid,json=p,headers=headers)
        assert v.status_code==200,v.text
        assert client.put("/api/v1/projects/"+pid,json=p,headers=headers).status_code==409
        j=client.post("/api/v1/projects/"+pid+"/runs",headers=headers)
        assert j.status_code==202,j.text
        jid=j.json()["job_id"]
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            result=client.get("/api/v1/jobs/"+jid).json()
            if result["status"] not in ("QUEUED","RUNNING","CANCELLING"):break
            time.sleep(.1)
        assert result["status"]=="OK",result
        rid=result["run_id"]
        f=client.get("/api/v1/runs/"+rid+"/fields/phi_V").json()
        assert f["unit"]=="V" and len(f["values"])==64
        assert client.get("/api/v1/runs/"+rid+"/probe",params={"field":"phi_V","index":0,"x_m":0,"y_m":0}).status_code==200
        assert client.get("/api/v1/examples",headers={"host":"evil.example"}).status_code==403

def test_cli(tmp_path):
    f=tmp_path/"space with Unicode μ"
    cmd=[sys.executable,"-m","aetherelectromagnetics.cli"]
    def call(*args):return json.loads(subprocess.check_output([*cmd,*map(str,args)],text=True))
    assert call("doctor","--json")["cpu"]
    call("new",f,"--template","uniform-field")
    a=call("solve",f/"project.json")
    assert a["status"]=="OK"
    assert call("inspect",a["run"])["status"]=="OK"
