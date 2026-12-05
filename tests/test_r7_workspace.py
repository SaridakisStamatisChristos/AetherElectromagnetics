import json,sys,subprocess,zipfile,os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pytest
from aetherelectromagnetics import (solve,validate,load_run,backup_project,restore_project,copy_project_schema,inspect_recovery)
from aetherelectromagnetics.gallery import example,list_examples
from aetherelectromagnetics.models import Project
from aetherelectromagnetics.workspace import (save_project,load_project,read_json,atomic_json,file_hash,publish)
from aetherelectromagnetics.validation import DomainError,ResourceLimit
from aetherelectromagnetics.resources import scalar_estimate
from aetherelectromagnetics.worker import Jobs

@pytest.mark.parametrize("name",list_examples())
def test_semantic_project_roundtrip(name,tmp_path):
    p=example(name);f=tmp_path/"project.json"
    save_project(p,f)
    assert p.model_dump(mode="json")==load_project(f).model_dump(mode="json")
    report=validate(p)
    assert report["status"]=="OK" and report["budget"]["estimate_only"]
    assert report["budget"]["estimated_worker_bytes"]<=512*1024**2

@pytest.mark.parametrize("literal",['{"x":1e999}','{"x":NaN}','{"x":1,"x":2}','[1,','{"schema_version":999}'])
def test_nonfinite_or_malformed_json(literal,tmp_path):
    path=tmp_path/"project.json";path.write_text(literal,encoding="utf-8")
    with pytest.raises(DomainError):load_project(path)

@pytest.mark.parametrize("field,value",[("eps_r",-1),("mu_r",0),("sigma_S_m",-1),("eps_r","4"),("eps_r",True)])
def test_material_preflight(field,value):
    p=example("layered-capacitor").model_dump(mode="json")
    p["model"]["materials"][0][field]=value
    report=validate(p)
    assert report["status"]=="DOMAIN_ERROR" and report["issues"]

def test_contradictory_electrode():
    p=example("layered-capacitor").model_dump(mode="json")
    p["model"]["boundaries"]["xmax"]["label"]=p["model"]["boundaries"]["xmin"]["label"]
    assert validate(p)["status"]=="DOMAIN_ERROR"

def test_preflight_memory():
    with pytest.raises(ResourceLimit):scalar_estimate((400,400))
    assert scalar_estimate((256,256)).estimated_worker_bytes<512*1024**2

def test_backup_restore_and_recovery(tmp_path):
    path=tmp_path/"project.json";p=save_project(example("uniform-field"),path)
    backup=backup_project(path)
    q=p.model_copy(update={"title":"new revision"});q=save_project(q,path,expected_revision=0)
    assert q.revision==1
    with pytest.raises(DomainError):restore_project(backup,path,expected_revision=0)
    assert load_project(path).title=="new revision"
    restored=restore_project(backup,path,expected_revision=1)
    assert restored.revision==2 and restored.title==p.title
    copied=copy_project_schema(path,tmp_path/"copy.json")
    assert load_project(copied)==restored
    stage=tmp_path/"runs"/".staging-orphan";stage.mkdir(parents=True)
    assert inspect_recovery(tmp_path)["issues"][0]["kind"]=="unpublished staging"
    assert stage.exists()
    with pytest.raises((DomainError,OSError)):load_run(stage)

def test_cas_concurrent_writers(tmp_path):
    path=tmp_path/"project.json";p=save_project(example("uniform-field"),path)
    def write(i):
        try:return save_project(p.model_copy(update={"title":str(i)}),path,expected_revision=0).revision
        except DomainError:return None
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(write,[1,2]))
    assert sorted(str(x) for x in out)==["1","None"]
    assert load_project(path).revision==1

def test_invalid_publication_never_visible(tmp_path,monkeypatch):
    p=example("uniform-field")
    with pytest.raises(DomainError):publish(p,tmp_path,{"phi_V":np.array([np.inf])})
    assert not list((tmp_path/"runs").iterdir())
    import aetherelectromagnetics.workspace as w
    def fail(*args,**kwargs):raise OSError("injected crash before rename")
    monkeypatch.setattr(w,"_load_run",fail)
    with pytest.raises(OSError):solve(p,tmp_path)
    assert not list((tmp_path/"runs").iterdir())

def test_mask_and_metadata_rejection(tmp_path):
    p=example("charge-and-dipole").model_dump(mode="json")
    p["model"]["grid"]["samples"]=[9,9]
    p["model"]["exclusion_m"]=.3
    r=solve(p,tmp_path);m=r.manifest
    assert m["metadata_version"]==2
    assert m["fields"]["phi_V"]["mask"]=="valid"
    assert np.array_equal(np.isfinite(r.arrays["phi_V"]),r.arrays["valid"])
    q=read_json(r.path);q["fields"]["phi_V"]["unit"]="T";atomic_json(r.path,q)
    with pytest.raises(DomainError):load_run(r.path)

def test_archive_oversized_and_pickle_rejected(tmp_path,monkeypatch):
    r=solve(example("uniform-field"),tmp_path)
    p=r.path.parent/"fields.npz";m=read_json(r.path)
    # Mutate archive but update outer hash: the NPY/zip checks must still reject it.
    with zipfile.ZipFile(p,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("phi_V.npy",b"x"*200000)
    m["artifacts"]["fields.npz"]=file_hash(p);atomic_json(r.path,m)
    import aetherelectromagnetics.workspace as w
    monkeypatch.setattr(w,"MAX_ARRAYS",1024)
    with pytest.raises(ResourceLimit):load_run(r.path)
    monkeypatch.undo()
    p2=solve(example("uniform-field"),tmp_path)
    archive=p2.path.parent/"fields.npz";np.savez(archive,phi_V=np.array([{"x":1}],dtype=object))
    m=read_json(p2.path);m["artifacts"]["fields.npz"]=file_hash(archive);atomic_json(p2.path,m)
    with pytest.raises(DomainError):load_run(p2.path)

def test_cancel_before_compute_no_ok(tmp_path):
    r=solve(example("tmz-cavity"),tmp_path,cancel=lambda:True)
    assert r.status=="CANCELLED" and not r.arrays
    jobs=Jobs(tmp_path)
    try:
        job=jobs.start(example("tmz-cavity"),tmp_path/"worker-output")
        jobs.cancel(job["job_id"])
        import time
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            result=jobs.get(job["job_id"])
            if result["status"] not in ("QUEUED","RUNNING","CANCELLING"):break
            time.sleep(.05)
        assert result["status"]=="CANCELLED" and result["run_id"] is None
        assert not list((tmp_path/"worker-output").glob("runs/*/run.json"))
    finally:jobs.close()

def test_cli_sdk_parity(tmp_path):
    p=example("layered-capacitor");f=tmp_path/"project.json";save_project(p,f)
    a=solve(p,tmp_path/"sdk")
    cmd=[sys.executable,"-m","aetherelectromagnetics.cli","solve",str(f),"--workspace",str(tmp_path/"cli")]
    b=load_run(json.loads(subprocess.check_output(cmd,text=True))["run"])
    assert a.manifest["fingerprint"]==b.manifest["fingerprint"]
    for k in a.arrays:np.testing.assert_equal(a.arrays[k],b.arrays[k])
