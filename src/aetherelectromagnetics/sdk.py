"""Public local SDK. JSON project imports are data, never Python programs."""
import platform,sys,time,shutil,tempfile
from pathlib import Path
from .resources import project_estimate
import numpy as np
from pydantic import ValidationError
from .models import Project
from .engine import compute,evaluate_points as _analytic_points,METHODS
from .requests import check_requested_fields
from .workspace import load_project,load_run,publish,save_project
from .validation import DomainError,ResourceLimit

def validate(project):
    try:
        p=Project.model_validate(project)
        fields=check_requested_fields(p)
        if p.solver.method=="yee_numba":
            from .backends import select
            select("numba")
        budget=project_estimate(p)
        m=p.model
        realized={"kind":m.kind}
        if hasattr(m,"domain"):
            realized.update(cells=list(m.domain.cells),origin_m=list(m.domain.origin_m),
                spacing_m=(np.array(m.domain.length_m)/m.domain.cells).tolist())
        elif hasattr(m,"intervals"):
            n=np.atleast_1d(m.intervals)
            L=np.atleast_1d(m.length_m)
            realized.update(intervals=n.tolist(),spacing_m=(L/n).tolist())
        return {"status":"OK","project":p.model_dump(mode="json"),"budget":budget.report(),
            "realized":realized,"available_field_family":fields,"issues":[]}
    except ResourceLimit as e:
        return {"status":"RESOURCE_LIMIT","error":str(e),"issues":[{"path":"model","code":"RESOURCE_LIMIT",
            "message":str(e)}]}
    except ValidationError as e:
        return {"status":"DOMAIN_ERROR","error":str(e),"issues":[{"path":".".join(map(str,x["loc"])),
            "code":x["type"],"message":x["msg"]} for x in e.errors(include_url=False,include_context=False,
            include_input=False)]}
    except ValueError as e:
        return {"status":"DOMAIN_ERROR","error":str(e),"issues":[{"path":"model","code":"DOMAIN_ERROR",
            "message":str(e)}]}

def solve(project,workspace="workspace",cancel=None,progress=None):
    p=Project.model_validate(project)
    start=time.perf_counter()
    try:
        result=compute(p,cancel=cancel,progress=progress)
        status=result.pop("status","OK")
        if cancel is not None and cancel():
            result={"error":"cancelled before publication"}
            status="CANCELLED"
    except ResourceLimit as e:
        result={"error":str(e)}
        status="RESOURCE_LIMIT"
    except DomainError as e:
        result={"error":str(e)}
        status="DOMAIN_ERROR"
    except (FloatingPointError,OverflowError,ArithmeticError) as e:
        result={"error":str(e)}
        status="NUMERIC_FAILURE"
    return publish(p,workspace,result,status,time.perf_counter()-start)

def capabilities(workspace=None):
    import scipy
    from importlib.metadata import version,PackageNotFoundError
    versions={}
    for name in ("aetherelectromagnetics","numpy","scipy","matplotlib","pydantic","fastapi","uvicorn",
        "playwright","numba","llvmlite"):
        try:
            versions[name]=version(name)
        except PackageNotFoundError:
            versions[name]=None
    writable=None
    if workspace is not None:
        try:
            with tempfile.NamedTemporaryFile(dir=workspace,prefix=".aether-doctor-"):
                pass
            writable=True
        except OSError:
            writable=False
    from .exchange import exchange_capabilities
    from .backends import numba_status
    return {"accelerated":numba_status(),"exchange":exchange_capabilities(),"versions":versions,"workspace_writable":writable,
        "optional":{"video":{"available":bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),
        "reason":None if shutil.which("ffmpeg") and shutil.which("ffprobe") else "FFmpeg and ffprobe required"}} ,"backend":"reference-v0.1","python":sys.version,"platform":platform.platform(),
            "numpy":np.__version__,"scipy":scipy.__version__,"cpu":True,
                "ffmpeg":shutil.which("ffmpeg") is not None,
            "ffprobe":shutil.which("ffprobe") is not None,
            "models":list(METHODS),"methods":dict(METHODS),
            "advanced":{"pml":"UNSUPPORTED","vector_fem":"UNSUPPORTED","3d_yee":"UNSUPPORTED"}}

def sweep(project,parameter_path,values,budget=16,workspace="workspace"):
    p=Project.model_validate(project)
    if type(budget) is not int or not isinstance(values,(list,
        tuple)) or not 1<=budget<=32 or not 1<=len(values)<=budget:
        raise ResourceLimit("sweep budget")
    if not isinstance(parameter_path,str):
        raise DomainError("sweep model property required")
    parts=parameter_path.split(".")
    if len(parts)<2 or len(parts)>12 or parts[0]!="model" or any(not(part.isidentifier() or part.isascii() and part.isdecimal()) for part in parts) or any(part in ("kind","id","unit","material_id","background_material") for part in parts):
        raise DomainError("sweep existing numerical model property required")
    def member(node,key):
        if isinstance(node,list) and key.isdecimal():
            return int(key)
        if isinstance(node,dict) and key in node:
            return key
        raise KeyError(key)
    children=[]
    for value in values:
        data=p.model_dump(mode="json")
        try:
            target=data
            for key in parts[:-1]:
                target=target[member(target,key)]
            key=member(target,parts[-1])
            old=target[key]
            if not isinstance(old,(int,float,list,tuple)) or isinstance(old,bool):
                raise ValueError("sweep target must be numeric or numeric sequence")
            target[key]=value
            child=Project.model_validate(data)
            run=solve(child,workspace)
            children.append({"value":value,"status":run.status,"run_id":run.run_id})
        except (ValidationError,KeyError,IndexError,TypeError,ValueError) as e:
            children.append({"value":value,"status":"DOMAIN_ERROR","error":str(e)})
    return children

def refinement_study(project,grids=((16,16),(32,32),(64,64)),workspace="workspace"):
    """Run a manufactured scalar experiment at explicitly chosen refinements."""
    p=Project.model_validate(project)
    if p.model.kind not in ("electrostatic_fv2d","magnetostatic_az2d"):
        raise DomainError("scalar manufactured project required")
    if not 2<=len(grids)<=8:
        raise ResourceLimit("refinement grid count")
    result=sweep(p,"model.domain.cells",[list(g) for g in grids],budget=8,workspace=workspace)
    rows=[]
    for case in result:
        if case["status"]!="OK":
            rows.append(case)
            continue
        run=load_run(Path(workspace)/"runs"/case["run_id"])
        error=run.manifest["diagnostics"].get("manufactured_relative_l2")
        if error is None:
            raise DomainError("no nonzero manufactured homogeneous sine reference")
        rows.append({**case,"relative_l2":error,
            "max_spacing_m":max(np.array(p.model.domain.length_m)/case["value"])})
    for a,b in zip(rows,rows[1:]):
        if a["status"]==b["status"]=="OK" and a["relative_l2"]>0 and b["relative_l2"]>0 and a["max_spacing_m"]>b["max_spacing_m"]:
            b["observed_order"]=float(np.log(a["relative_l2"]/b["relative_l2"])/np.log(a["max_spacing_m"]/b["max_spacing_m"]))
    return rows

def boundary_sensitivity(project,point_m,factors=(1,2,3),workspace="workspace"):
    """Enlarge a homogeneous constant-A finite magnetic box at fixed mesh spacing.

    The current rectangles remain at the same physical coordinates and density.
    Only finite boundary distance changes; this is not an open-domain oracle.
    """
    from .figure import probe
    p=Project.model_validate(project)
    m=p.model
    if m.kind!="magnetostatic_az2d" or m.regions or not m.sources or any(s.kind!="rectangle" for s in m.sources):
        raise DomainError("boundary study requires homogeneous magnetic box with fixed rectangular currents")
    values=[b.value_T_m for b in m.boundaries.values() if b.kind=="vector_potential"]
    if len(values)!=4 or len(set(values))!=1:
        raise DomainError("constant vector potential on all boundaries required")
    if len(factors)<2 or len(factors)>4 or tuple(factors)!=tuple(sorted(set(factors))) or factors[0]!=1 or any(type(x) is not int or not 1<=x<=5 for x in factors):
        raise DomainError("boundary factors must be increasing integers beginning at one, maximum five")
    point=np.asarray(point_m,dtype=float)
    origin=np.array(m.domain.origin_m)
    length=np.array(m.domain.length_m)
    cells=np.array(m.domain.cells)
    spacing=length/cells
    if point.shape!=(2,
        ) or not np.isfinite(point).all() or np.any(point<origin+spacing/2) or np.any(point>origin+length-spacing/2):
        raise DomainError("probe must lie on baseline native support")
    rows=[]
    baseline=None
    for factor in factors:
        extra=cells*(factor-1)//2
        data=p.model_dump(mode="json")
        dom=data["model"]["domain"]
        dom["origin_m"]=(origin-extra*spacing).tolist()
        dom["length_m"]=(length*factor).tolist()
        dom["cells"]=(cells*factor).tolist()
        try:
            run=solve(Project.model_validate(data),workspace)
            row={"factor":factor,"status":run.status,"run_id":run.run_id}
            if run.status=="OK":
                bx=probe(run,"B_x_T",0,*point)
                by=probe(run,"B_y_T",0,*point)
                v=np.array([bx["value"],by["value"]])
                if baseline is None:
                    baseline=v.copy()
                row.update(B_T=v.tolist(),native_m=bx["native_m"],
                    delta_from_baseline_T=float(np.linalg.norm(v-baseline)),
                    energy_J_m=run.manifest["diagnostics"]["energy_J_m"],
                    ampere=run.manifest["diagnostics"]["ampere_native"])
            rows.append(row)
        except ResourceLimit as e:
            rows.append({"factor":factor,"status":"RESOURCE_LIMIT","error":str(e)})
        except (ValidationError,DomainError) as e:
            rows.append({"factor":factor,"status":"DOMAIN_ERROR","error":str(e)})
    return {"method":"fixed spacing and current; increasingly distant constant-A boundary; approximate center B","point_m":point.tolist(),"cases":rows}

def prescribed_force(run,charge_C,velocity_m_s,x_m,y_m):
    """Magnetic Lorentz force at a frozen sample; no particle trajectory is integrated."""
    from .views import probe,as_run
    from .analytic import magnetic_force
    run=as_run(run)
    if run.status!="OK":
        raise DomainError("force requires a successful frozen run")
    if "B_T" in run.arrays:
        v=probe(run,"B_T",0,x_m,y_m)
        if not v["valid"]:
            raise DomainError("magnetic sample is masked")
        B=v["components"]
        native=v["native_m"]
        method=v["method"]
    elif "B_x_T" in run.arrays and "B_y_T" in run.arrays:
        a=probe(run,"B_x_T",0,x_m,y_m)
        b=probe(run,"B_y_T",0,x_m,y_m)
        if not a["valid"] or not b["valid"] or a["native_m"]!=b["native_m"]:
            raise DomainError("invalid or unaligned magnetic sample")
        B=[a["value"],b["value"],0.]
        native=a["native_m"]
        method="nearest reconstructed center B; invariant z"
    else:
        raise DomainError("select a magnetostatic experiment")
    force=magnetic_force(charge_C,velocity_m_s,B)
    return {"B_T":B,"force_N":force.tolist(),"native_m":native,"method":method,
        "law":"q (v cross B), magnetic contribution only"}

def dispersion_study(project,factors=(1,2,4),workspace="workspace"):
    """Run source-free homogeneous eigenmodes at fixed CFL and physical domain."""
    p=Project.model_validate(project)
    m=p.model
    if m.kind not in ("yee1d","tmz2d") or m.mode is None or m.current or m.regions or m.material.sigma_S_m:
        raise DomainError("dispersion study requires a homogeneous lossless source-free eigenmode")
    if len(factors)<3 or len(factors)>5 or tuple(factors)!=tuple(sorted(set(factors))) or factors[0]!=1 or any(type(x) is not int or not 1<=x<=8 for x in factors):
        raise DomainError("use three to five increasing integer factors starting at one")
    from .constants import EPS0,MU0
    base=np.atleast_1d(m.intervals)
    length=np.atleast_1d(m.length_m)
    v=1/np.sqrt(EPS0*m.material.eps_r*MU0*m.material.mu_r)
    limit=1/(v*np.linalg.norm(base/length))
    courant=m.dt_s/limit if m.dt_s is not None else m.safety
    rows=[]
    for factor in factors:
        data=p.model_dump(mode="json")
        model=data["model"]
        n=base*factor
        model["intervals"]=int(n[0]) if m.kind=="yee1d" else n.tolist()
        model["steps"]=m.steps*factor
        model["stride"]=m.stride*factor
        model["dt_s"]=courant/(v*np.linalg.norm(n/length))
        try:
            run=solve(Project.model_validate(data),workspace)
            row={"factor":factor,"status":run.status,"run_id":run.run_id}
            if run.status=="OK":
                ds=run.manifest["diagnostics"]
                f=ds["continuum_frequency_Hz"]
                fd=ds["discrete_frequency_Hz"]
                row.update(spacing_m=(length/n).tolist(),dt_s=ds["dt_s"],cfl_ratio=ds["cfl_ratio"],
                    continuum_frequency_Hz=f,discrete_frequency_Hz=fd,relative_phase_error=abs(fd-f)/f,
                    mode_probe_max_error_V_m=ds["mode_probe_max_error_V_m"])
            rows.append(row)
        except (ValidationError,DomainError) as e:
            rows.append({"factor":factor,"status":"DOMAIN_ERROR","error":str(e)})
    for a,b in zip(rows,rows[1:]):
        if a["status"]==b["status"]=="OK" and a["relative_phase_error"]>0 and b["relative_phase_error"]>0:
            b["observed_order"]=float(np.log(a["relative_phase_error"]/b["relative_phase_error"])/np.log(b["factor"]/a["factor"]))
    return {"method":"actual native eigenmode runs; fixed physical domain, CFL and observation time; discrete-versus-continuum frequency","cases":rows}

def evaluate_points(model,points_m,field=None,index=0,method="nearest"):
    """Analytic 3D evaluation, or explicit nearest sampling of stored native fields."""
    from .workspace import Run
    if isinstance(model,(Run,str,Path)):
        from .views import sample_frozen
        if field is None:
            raise DomainError("stored evaluation requires a named field")
        return sample_frozen(model,field,index,points_m,method)
    if field is not None or index!=0 or method!="nearest":
        raise DomainError("analytic evaluation takes a model and physical points only")
    if isinstance(model,Project):
        model=model.model
    return _analytic_points(model,points_m)
