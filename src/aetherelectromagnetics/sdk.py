"""Public local SDK. JSON project imports are data, never Python programs."""
import platform,sys,time,shutil,tempfile
from pathlib import Path
from .resources import project_estimate
import numpy as np
from pydantic import ValidationError
from .models import Project
from .engine import compute,evaluate_points
from .workspace import load_project,load_run,publish,save_project
from .validation import DomainError,ResourceLimit

def validate(project):
    try:
        p=Project.model_validate(project)
        budget=project_estimate(p)
        m=p.model
        realized={"kind":m.kind}
        if hasattr(m,"domain"):realized.update(cells=list(m.domain.cells),origin_m=list(m.domain.origin_m),spacing_m=(np.array(m.domain.length_m)/m.domain.cells).tolist())
        elif hasattr(m,"intervals"):
            n=np.atleast_1d(m.intervals);L=np.atleast_1d(m.length_m);realized.update(intervals=n.tolist(),spacing_m=(L/n).tolist())
        return {"status":"OK","project":p.model_dump(mode="json"),"budget":budget.report(),"realized":realized,"issues":[]}
    except ResourceLimit as e:return {"status":"RESOURCE_LIMIT","error":str(e),"issues":[{"path":"model","code":"RESOURCE_LIMIT","message":str(e)}]}
    except ValidationError as e:
        return {"status":"DOMAIN_ERROR","error":str(e),"issues":[{"path":".".join(map(str,x["loc"])),"code":x["type"],"message":x["msg"]} for x in e.errors(include_url=False,include_context=False,include_input=False)]}
    except ValueError as e:return {"status":"DOMAIN_ERROR","error":str(e),"issues":[{"path":"model","code":"DOMAIN_ERROR","message":str(e)}]}

def solve(project,workspace="workspace",cancel=None,progress=None):
    p=Project.model_validate(project);start=time.perf_counter()
    try:
        result=compute(p,cancel=cancel,progress=progress)
        status=result.pop("status","OK")
        if cancel is not None and cancel():result={"error":"cancelled before publication"};status="CANCELLED"
    except ResourceLimit as e:result={"error":str(e)};status="RESOURCE_LIMIT"
    except DomainError as e:result={"error":str(e)};status="DOMAIN_ERROR"
    except (FloatingPointError,OverflowError,ArithmeticError) as e:result={"error":str(e)};status="NUMERIC_FAILURE"
    return publish(p,workspace,result,status,time.perf_counter()-start)

def capabilities(workspace=None):
    import scipy
    from importlib.metadata import version,PackageNotFoundError
    versions={}
    for name in ("aetherelectromagnetics","numpy","scipy","matplotlib","pydantic","fastapi","uvicorn","playwright"):
        try:versions[name]=version(name)
        except PackageNotFoundError:versions[name]=None
    writable=None
    if workspace is not None:
        try:
            with tempfile.NamedTemporaryFile(dir=workspace,prefix=".aether-doctor-"):pass
            writable=True
        except OSError:writable=False
    return {"versions":versions,"workspace_writable":writable,"optional":{"video":{"available":bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),"reason":None if shutil.which("ffmpeg") and shutil.which("ffprobe") else "FFmpeg and ffprobe required"}} ,"backend":"reference-v0.1","python":sys.version,"platform":platform.platform(),
            "numpy":np.__version__,"scipy":scipy.__version__,"cpu":True,"ffmpeg":shutil.which("ffmpeg") is not None,
            "ffprobe":shutil.which("ffprobe") is not None,
            "models":["coulomb","uniform_e","wire","loop","uniform_b","electrostatic_fv2d","magnetostatic_az2d","plane_wave","interface","yee1d","tmz2d"],
            "advanced":{"pml":"UNSUPPORTED","vector_fem":"UNSUPPORTED","3d_yee":"UNSUPPORTED"}}

def sweep(project,parameter_path,values,budget=16,workspace="workspace"):
    p=Project.model_validate(project)
    if not isinstance(budget,int) or not 1<=budget<=32 or len(values)>budget:raise ResourceLimit("sweep budget")
    parts=parameter_path.split(".")
    if not parts or parts[0]!="model" or any(not part.isidentifier() for part in parts):raise DomainError("sweep model property required")
    children=[]
    for value in values:
        data=p.model_dump(mode="json")
        try:
            target=data
            for key in parts[:-1]:target=target[key]
            if parts[-1] not in target:raise KeyError(parts[-1])
            target[parts[-1]]=value
            child=Project.model_validate(data)
            run=solve(child,workspace)
            children.append({"value":value,"status":run.status,"run_id":run.run_id})
        except (ValidationError,KeyError,TypeError) as e:
            children.append({"value":value,"status":"DOMAIN_ERROR","error":str(e)})
    return children
