"""Immutable result publication and strict, non-executable archive loading."""
import hashlib,json,os,tempfile,uuid,zipfile,platform,sys
from datetime import datetime,timezone
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager
import numpy as np
from .models import Project
from .constants import CONSTANT_SET
from .validation import DomainError,ResourceLimit

MAX_JSON=8*1024**2
MAX_ARRAYS=256*1024**2
def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
def digest(data):return hashlib.sha256(data).hexdigest()
def file_hash(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def read_json(path):
    path=Path(path)
    if path.stat().st_size>MAX_JSON:raise ResourceLimit("JSON exceeds budget")
    def no_constant(s):raise DomainError("nonfinite JSON")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:raise DomainError("duplicate JSON key")
            result[k]=v
        return result
    return json.loads(path.read_text(encoding="utf-8"),parse_constant=no_constant,object_pairs_hook=unique)
def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".staging-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(data));f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def load_project(path):
    data=read_json(path)
    if not isinstance(data,dict) or data.get("schema_version")!=1:raise DomainError("unsupported or missing project schema")
    return Project.model_validate(data)
@contextmanager
def _lock(path):
    try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as e:raise DomainError("workspace write conflict or stale lock") from e
    try:yield
    finally:os.close(fd);os.unlink(path)
def save_project(project,path,expected_revision=None):
    p=Project.model_validate(project);path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with _lock(path.with_name(path.name+".lock")):
        if path.exists():
            old=load_project(path)
            if expected_revision!=old.revision or p.project_id!=old.project_id:raise DomainError("stale revision or project identity")
            p=Project.model_validate({**p.model_dump(mode="json"),"revision":old.revision+1})
        elif expected_revision is not None:raise DomainError("cannot update missing project")
        atomic_json(path,p.model_dump(mode="json"))
    return p

def _meta(name,array,model):
    # Explicit native support metadata for core fields.
    kind=model["kind"];shape=list(array.shape);axes=[];offsets={}
    is_wave=kind in ("yee1d","tmz2d")
    if name.startswith("time_") or name=="diagnostic_time_s":axes=["time"];unit="s"
    elif name=="loop_axis_z_m":axes=["axis_distance"];unit="m"
    elif name in ("loop_axis_numeric_T","loop_axis_exact_T"):axes=["axis_distance"];unit="T"
    elif name=="external_force_N":axes=["source","component"];unit="N"
    elif name=="external_force_valid":axes=["source"];unit="1"
    elif name=="fieldline_vertices_m":axes=["vertex","component"];unit="m"
    elif name=="fieldline_offsets":axes=["path_offset"];unit="1"
    elif name=="flux_orders":axes=["quadrature_order"];unit="1"
    elif name in ("flux_C","flux_abs_error_C"):axes=["quadrature_order"];unit="C"
    elif name=="dipole_far_valid":unit="1"
    elif name.startswith("mode_probe_"):axes=["time"];unit="V/m"
    elif name=="joule_density_J_m3":axes=["x"] if kind=="yee1d" else ["x","y"];unit="J/m^3"
    elif name.startswith(("x_","y_")) and name.endswith("_m"):
        axes=[name.split("_")[0]];unit="m"
    elif name.endswith("_V_m"):unit="V/m"
    elif name.endswith("_A_m"):unit="A/m"
    elif name.endswith("_T_m"):unit="T/m" if name.startswith("div_") else "T m"
    elif name.endswith("_C_m2"):unit="C/m^2"
    elif name.endswith("_J_m2"):unit="J/m^2"
    elif name.endswith("_J_m"):unit="J/m"
    elif name.endswith("_T"):unit="T"
    elif name.endswith("_V"):unit="V"
    elif name.endswith("_F_m"):unit="F/m"
    elif name.endswith("_S_m"):unit="S/m"
    elif name.endswith("_H_m"):unit="H/m"
    elif name=="valid":unit="1"
    elif name in ("Ehat","Hhat"):unit="V/m" if name=="Ehat" else "A/m"
    elif name=="average_S_W_m2":unit="W/m^2"
    elif name=="basis":unit="1"
    elif name=="source_density":unit="C/m^3" if kind=="electrostatic_fv2d" else "A/m^2"
    elif name=="material_coefficient":unit="F/m" if kind=="electrostatic_fv2d" else "H/m"
    elif name=="residual":unit="C/m" if kind=="electrostatic_fv2d" else "A"
    else:unit="1"
    if not axes:
        if name in ("Ehat","Hhat","average_S_W_m2"):axes=["component"]
        elif name=="basis":axes=["basis","component"]
        elif is_wave and name.startswith(("E_y_","E_z_","H_x_","H_y_","H_z_")):
            axes=["time","x"] if kind=="yee1d" else ["time","x","y"]
            offsets={"time":"integer" if name.startswith("E") else "-1/2 step"}
            if name.startswith("H_z_"):offsets["x"]="half cell"
            if name.startswith("H_x_"):offsets["y"]="half cell"
            if name.startswith("H_y_"):offsets["x"]="half cell"
        elif array.ndim==1:axes=["x" if name in ("eps_F_m","mu_H_m","sigma_S_m") or not is_wave else "time"]
        elif array.ndim==2:axes=["x","y"]
        elif array.ndim==3:axes=["x","y","component"]
        else:axes=[f"axis_{i}" for i in range(array.ndim)]
    if name=="compatible_A_z_T_m":offsets.update(x="face",y="face")
    if name.startswith("E_interface_x_"):offsets["x"]="internal face"
    if name.startswith("E_interface_y_"):offsets["y"]="internal face"
    if name in ("D_x_C_m2","H_y_A_m","B_x_compatible_T") and not is_wave:offsets["x"]="face"
    if name in ("D_y_C_m2","H_x_A_m","B_y_compatible_T") and not is_wave:offsets["y"]="face"
    return {"shape":shape,"dtype":array.dtype.str,"axes":axes,"unit":unit,"native_offsets":offsets}

@dataclass(frozen=True)
class Run:
    path:Path
    manifest:dict
    arrays:dict
    @property
    def status(self):return self.manifest["status"]
    @property
    def run_id(self):return self.manifest["run_id"]

def publish(project,workspace,result,status="OK",elapsed=0.):
    p=Project.model_validate(project);data=p.model_dump(mode="json")
    root=Path(workspace)/"runs";root.mkdir(parents=True,exist_ok=True)
    run_id=str(uuid.uuid4());stage=Path(tempfile.mkdtemp(dir=root,prefix=".staging-"))
    final=root/run_id
    arrays={};diagnostics={}
    try:
        for k,v in result.items():
            if isinstance(v,np.ndarray):
                if v.dtype.kind not in "biufc":raise DomainError("array dtype")
                arrays[k]=v
            elif isinstance(v,np.generic):diagnostics[k]=v.item()
            else:diagnostics[k]=v
        if sum(a.nbytes for a in arrays.values())>MAX_ARRAYS:raise ResourceLimit("result budget")
        if arrays:np.savez_compressed(stage/"fields.npz",**arrays)
        import scipy
        environment={"numpy":np.__version__,"scipy":scipy.__version__,"python":sys.version,"platform":platform.platform(),"backend":"reference-v0.1"}
        fingerprint=digest(canonical({"model":data["model"],"solver":data["solver"],"outputs":data["outputs"],"environment":environment}))
        atomic_json(stage/"input.json",data)
        inventory={"input.json":file_hash(stage/"input.json")}
        if arrays:inventory["fields.npz"]=file_hash(stage/"fields.npz")
        manifest={"schema_version":1,"run_id":run_id,"project_id":str(p.project_id),"revision":p.revision,
                  "status":status,"created_utc":datetime.now(timezone.utc).isoformat(),"elapsed_s":elapsed,
                  "fingerprint":fingerprint,"constant_set":CONSTANT_SET,"backend":"reference-v0.1","environment":environment,
                  "artifacts":inventory,"fields":{k:_meta(k,v,data["model"]) for k,v in arrays.items()},
                  "diagnostics":diagnostics}
        atomic_json(stage/"run.json",manifest)
        os.rename(stage,final)
        return load_run(final/"run.json")
    except BaseException:
        import shutil
        shutil.rmtree(stage,ignore_errors=True)
        raise

def load_run(path):
    path=Path(path)
    if path.is_dir():path=path/"run.json"
    manifest=read_json(path)
    required={"schema_version","run_id","project_id","revision","status","fingerprint","artifacts","fields","diagnostics"}
    if not required<=manifest.keys() or manifest["schema_version"]!=1:raise DomainError("invalid run schema")
    try:
        if str(uuid.UUID(manifest["run_id"]))!=manifest["run_id"] or manifest["run_id"]!=path.parent.name:raise ValueError()
    except (ValueError,TypeError,AttributeError):raise DomainError("run identity mismatch")
    if manifest["status"] not in ("OK","DOMAIN_ERROR","UNSUPPORTED","SINGULAR","NONCONVERGED","NUMERIC_FAILURE","RESOURCE_LIMIT","CANCELLED","PARTIAL"):raise DomainError("invalid run status")
    names=set(manifest["artifacts"])
    if names not in ({"input.json"},{"input.json","fields.npz"}):raise DomainError("unexpected artifact inventory")
    if manifest["status"]=="OK" and ("fields.npz" not in names or not manifest["fields"]):raise DomainError("OK run without fields")
    for name,checksum in manifest["artifacts"].items():
        if file_hash(path.parent/name)!=checksum:raise DomainError("artifact hash mismatch")
    project=load_project(path.parent/"input.json")
    if str(project.project_id)!=manifest["project_id"] or project.revision!=manifest["revision"]:raise DomainError("input identity mismatch")
    data=project.model_dump(mode="json")
    expected=digest(canonical({"model":data["model"],"solver":data["solver"],"outputs":data["outputs"],"environment":manifest.get("environment")}))
    if manifest.get("constant_set")!=CONSTANT_SET or expected!=manifest["fingerprint"]:raise DomainError("run fingerprint mismatch")
    arrays={}
    if "fields.npz" in names:
        archive=path.parent/"fields.npz"
        with zipfile.ZipFile(archive) as z:
            infos=z.infolist()
            if len(infos)>128 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>MAX_ARRAYS+128*1024:raise ResourceLimit("invalid or oversized array archive")
            if {i.filename for i in infos}!={k+".npy" for k in manifest["fields"]}:raise DomainError("field inventory mismatch")
            # Validate NPY headers before allocating payloads.
            for info in infos:
                with z.open(info) as f:
                    version=np.lib.format.read_magic(f)
                    if version==(1,0):shape,_,dtype=np.lib.format.read_array_header_1_0(f)
                    elif version==(2,0):shape,_,dtype=np.lib.format.read_array_header_2_0(f)
                    else:raise DomainError("unsupported NPY header")
                    meta=manifest["fields"][info.filename[:-4]]
                    import math
                    if dtype.kind not in "biufc" or list(shape)!=meta["shape"] or dtype.str!=meta["dtype"] or math.prod(shape)*dtype.itemsize>info.file_size:raise DomainError("array header mismatch")
        with np.load(archive,allow_pickle=False) as data:
            for k in data.files:
                a=data[k]
                if _meta(k,a,project.model_dump(mode="json")["model"])!=manifest["fields"][k]:raise DomainError("field metadata mismatch")
                a.flags.writeable=False;arrays[k]=a
    elif manifest["fields"]:raise DomainError("missing array artifact")
    return Run(path,manifest,arrays)
