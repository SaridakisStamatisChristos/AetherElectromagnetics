"""The optional solver must execute through the installed CLI and worker too."""
import json
import subprocess
import sys
import time
import numpy as np
import pytest
from fastapi.testclient import TestClient
from aetherelectromagnetics import load_run
from aetherelectromagnetics.studio import create_app
from aetherelectromagnetics.yee import tmz2d
from test_numba_backend import assert_parity


def test_pec_boundary_faces_and_output_overflow():
    nx,ny=8,11
    pot=np.arange((nx+1)*(ny+1),dtype=float).reshape(nx+1,ny+1)
    args=dict(length_m=(1.,2.),intervals=(nx,ny),steps=30,stride=3,eps=1.,
              mu_x=1.,mu_y=1.,Hxminus=np.diff(pot,axis=1)*ny/2,
              Hyminus=-np.diff(pot,axis=0)*nx,sigma=.4)
    a,b=tmz2d(**args),tmz2d(**args,backend="numba")
    assert_parity(a,b)
    e=b["E_z_V_m"]
    assert np.all(e[:,[0,-1],:]==0) and np.all(e[:,:,[0,-1]]==0)
    assert np.all(b["joule_density_J_m3"][[0,-1],:]==0)
    assert np.all(b["joule_density_J_m3"][:,[0,-1]]==0)
    with pytest.raises(FloatingPointError):
        tmz2d((1,1),(4,4),2,eps=1.,mu_x=1.,mu_y=1.,
              current=lambda t:np.pad(np.full((3,3),1e308),1),backend="numba")


def test_accelerated_cli(tmp_path):
    project=tmp_path/"space with Unicode μ"
    cmd=[sys.executable,"-m","aetherelectromagnetics.cli"]
    def call(*args):
        return json.loads(subprocess.check_output([*cmd,*map(str,args)],text=True))
    call("new",project,"--template","periodic-mode")
    path=project/"project.json"
    data=json.loads(path.read_text(encoding="utf-8"))
    data["solver"]["method"]="yee_numba"
    path.write_text(json.dumps(data),encoding="utf-8")
    result=call("solve",path)
    assert result["status"]=="OK",result
    loaded=load_run(result["run"])
    assert loaded.manifest["backend"]=="numba-v0.1"
    assert loaded.manifest["environment"]["numba"]
    assert call("inspect",result["run"])["status"]=="OK"


def test_accelerated_spawned_http_worker(tmp_path):
    base="http://127.0.0.1:8772"
    with TestClient(create_app(tmp_path),base_url=base) as client:
        project=client.get("/api/v1/examples/periodic-mode").json()
        project["solver"]["method"]="yee_numba"
        token=client.get("/api/v1/session").json()["token"]
        headers={"origin":base,"x-aether-token":token}
        response=client.post("/api/v1/projects",json=project,headers=headers)
        assert response.status_code==200,response.text
        job=client.post("/api/v1/projects/"+project["project_id"]+"/runs",headers=headers)
        assert job.status_code==202,job.text
        jid=job.json()["job_id"]
        deadline=time.monotonic()+60
        while time.monotonic()<deadline:
            result=client.get("/api/v1/jobs/"+jid).json()
            if result["status"] not in ("QUEUED","RUNNING","CANCELLING"):
                break
            time.sleep(.1)
        assert result["status"]=="OK",result
        rid=result["run_id"]
        manifest=client.get("/api/v1/runs/"+rid).json()
        assert manifest["backend"]=="numba-v0.1"
        assert manifest["environment"]["llvmlite"]
        field=client.get("/api/v1/runs/"+rid+"/fields/E_y_V_m")
        assert field.status_code==200,field.text
