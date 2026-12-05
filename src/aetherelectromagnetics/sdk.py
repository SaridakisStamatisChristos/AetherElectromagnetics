"""Public local SDK. JSON project imports are data, never Python programs."""
import platform,sys,time,shutil
import numpy as np
from pydantic import ValidationError
from .models import Project
from .engine import compute,evaluate_points
from .workspace import load_project,load_run,publish,save_project
from .validation import DomainError,ResourceLimit

def validate(project):
    try:
        p=Project.model_validate(project)
        return {"status":"OK","project":p.model_dump(mode="json")}
    except (ValidationError,ValueError) as e:
        return {"status":"DOMAIN_ERROR","error":str(e)}

def solve(project,workspace="workspace",cancel=None,progress=None):
    p=Project.model_validate(project);start=time.perf_counter()
    try:
        result=compute(p,cancel=cancel,progress=progress)
        status=result.pop("status","OK")
    except ResourceLimit as e:result={"error":str(e)};status="RESOURCE_LIMIT"
    except DomainError as e:result={"error":str(e)};status="DOMAIN_ERROR"
    except (FloatingPointError,OverflowError,ArithmeticError) as e:result={"error":str(e)};status="NUMERIC_FAILURE"
    return publish(p,workspace,result,status,time.perf_counter()-start)

def capabilities():
    import scipy
    return {"backend":"reference-v0.1","python":sys.version,"platform":platform.platform(),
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
