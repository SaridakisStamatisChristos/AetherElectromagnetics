"""Immutable result publication and strict, non-executable archive loading."""
import hashlib,json,os,tempfile,uuid,zipfile,platform,sys,math,re,shutil
from datetime import datetime,timezone
from pathlib import Path
from dataclasses import dataclass
from contextlib import contextmanager
import numpy as np
from .models import Project
from .constants import CONSTANT_SET
from .validation import DomainError,ResourceLimit

from functools import lru_cache
from importlib.resources import files
from .contracts import validate_run_record

@lru_cache(maxsize=1)
def implementation_hash():
    root=files('aetherelectromagnetics')
    h=hashlib.sha256()
    for p in sorted((p for p in root.iterdir() if p.name.endswith('.py')),key=lambda p:p.name):
        h.update(p.name.encode('utf-8'))
        h.update(b'\\0')
        h.update(p.read_bytes())
    return h.hexdigest()

MAX_JSON=8*1024**2
MAX_ARRAYS=256*1024**2
def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False,
        allow_nan=False).encode("utf-8")
def digest(data):
    return hashlib.sha256(data).hexdigest()
def file_hash(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()
def read_json(path):
    path=Path(path)
    if path.stat().st_size>MAX_JSON:
        raise ResourceLimit("JSON exceeds budget")
    def no_constant(s):
        raise DomainError("nonfinite JSON")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise DomainError("duplicate JSON key")
            result[k]=v
        return result
    try:
        data=json.loads(path.read_text(encoding="utf-8"),parse_constant=no_constant,object_pairs_hook=unique)
        canonical(data) # rejects overflowing JSON exponent values as well as NaN tokens
        return data
    except (ValueError,RecursionError,UnicodeError) as e:
        raise DomainError("invalid or nonfinite JSON") from e
def atomic_json(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=".staging-")
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(data))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
def load_project(path):
    data=read_json(path)
    if not isinstance(data,dict) or data.get("schema_version")!=1:
        raise DomainError("unsupported or missing project schema")
    return Project.model_validate(data)
@contextmanager
def _lock(path):
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError as e:
        raise DomainError("workspace write conflict or stale lock") from e
    try:
        yield
    finally:
        os.close(fd)
        os.unlink(path)
def save_project(project,path,expected_revision=None):
    p=Project.model_validate(project)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with _lock(path.with_name(path.name+".lock")):
        if path.is_symlink():
            raise DomainError("project path must not be a symbolic link")
        if path.exists():
            old=load_project(path)
            if expected_revision!=old.revision or p.project_id!=old.project_id:
                raise DomainError("stale revision or project identity")
            p=Project.model_validate({**p.model_dump(mode="json"),"revision":old.revision+1})
        elif expected_revision is not None:
            raise DomainError("cannot update missing project")
        atomic_json(path,p.model_dump(mode="json"))
    return p

def _meta(name,array,model):
    # Explicit native support metadata for core fields.
    kind=model["kind"]
    shape=list(array.shape)
    axes=[]
    offsets={}
    is_wave=kind in ("yee1d","tmz2d")
    if name.startswith("time_") or name=="diagnostic_time_s":
        axes=["time"]
        unit="s"
    elif name.startswith("polarization_"):
        axes=["polarization_time"]
        unit="s" if name.endswith("_s") else "V/m"
    elif name=="loop_axis_z_m":
        axes=["axis_distance"]
        unit="m"
    elif name in ("loop_axis_numeric_T","loop_axis_exact_T"):
        axes=["axis_distance"]
        unit="T"
    elif name=="loop_axis_numeric_valid":
        axes=["axis_distance"]
        unit="1"
    elif name in ("loop_refinement_segments","loop_refinement_relative_l2"):
        axes=["segment_count"]
        unit="1"
    elif name in ("dipole_far_distance_m","dipole_far_relative_error"):
        axes=["dipole_distance"]
        unit="m" if name.endswith("_m") else "1"
    elif name in ("loop_far_distance_m","loop_far_relative_error"):
        axes=["far_distance"]
        unit="m" if name.endswith("_m") else "1"
    elif name=="external_force_N":
        axes=["source","component"]
        unit="N"
    elif name=="external_force_valid":
        axes=["source"]
        unit="1"
    elif name=="fieldline_vertices_m":
        axes=["vertex","component"]
        unit="m"
    elif name=="fieldline_offsets":
        axes=["path_offset"]
        unit="1"
    elif name=="flux_orders":
        axes=["quadrature_order"]
        unit="1"
    elif name in ("flux_C","flux_abs_error_C"):
        axes=["quadrature_order"]
        unit="C"
    elif name=="dipole_far_valid":
        unit="1"
    elif name.startswith("mode_probe_"):
        axes=["time"]
        unit="V/m"
    elif name=="joule_density_J_m3":
        axes=["x"] if kind=="yee1d" else ["x","y"]
        unit="J/m^3"
    elif name.startswith(("x_","y_")) and name.endswith("_m"):
        axes=[name.split("_")[0]]
        unit="m"
    elif name.endswith("_V_m"):
        unit="V/m"
    elif name.endswith("_A_m"):
        unit="A/m"
    elif name.endswith("_T_m"):
        unit="T/m" if name.startswith(("div_","max_div_")) else "T m"
    elif name.endswith("_C_m2"):
        unit="C/m^2"
    elif name.endswith("_J_m2"):
        unit="J/m^2"
    elif name.endswith("_J_m"):
        unit="J/m"
    elif name.endswith("_T"):
        unit="T"
    elif name.endswith("_V"):
        unit="V"
    elif name.endswith("_F_m"):
        unit="F/m"
    elif name.endswith("_S_m"):
        unit="S/m"
    elif name.endswith("_H_m"):
        unit="H/m"
    elif name=="valid":
        unit="1"
    elif name in ("Ehat","Hhat"):
        unit="V/m" if name=="Ehat" else "A/m"
    elif name=="average_S_W_m2":
        unit="W/m^2"
    elif name=="basis":
        unit="1"
    elif name=="source_density":
        unit="C/m^3" if kind=="electrostatic_fv2d" else "A/m^2"
    elif name=="material_coefficient":
        unit="F/m" if kind=="electrostatic_fv2d" else "H/m"
    elif name=="residual":
        unit="C/m" if kind=="electrostatic_fv2d" else "A"
    else:
        unit="1"
    if not axes:
        if name in ("Ehat","Hhat","average_S_W_m2"):
            axes=["component"]
        elif name=="basis":
            axes=["basis","component"]
        elif is_wave and name.startswith(("E_y_","E_z_","H_x_","H_y_","H_z_")):
            axes=["time","x"] if kind=="yee1d" else ["time","x","y"]
            offsets={"time":"integer" if name.startswith("E") else "-1/2 step"}
            if name.startswith("H_z_"):
                offsets["x"]="half cell"
            if name.startswith("H_x_"):
                offsets["y"]="half cell"
            if name.startswith("H_y_"):
                offsets["x"]="half cell"
        elif array.ndim==1:
            axes=["x" if name in ("eps_F_m","mu_H_m","sigma_S_m") or not is_wave else "time"]
        elif array.ndim==2:
            axes=["x","y"]
        elif array.ndim==3:
            axes=["x","y","component"]
        else:
            axes=[f"axis_{i}" for i in range(array.ndim)]
    if is_wave and name=="mu_H_m":
        offsets["x"]="half cell"
    if is_wave and name=="mu_x_H_m":
        offsets["y"]="half cell"
    if is_wave and name=="mu_y_H_m":
        offsets["x"]="half cell"
    if name=="compatible_A_z_T_m":
        offsets.update(x="face",y="face")
    if name.startswith(("E_interface_x_","B_interface_x_")):
        offsets["x"]="internal face"
    if name.startswith(("E_interface_y_","B_interface_y_")):
        offsets["y"]="internal face"
    if name in ("D_x_C_m2","H_y_A_m","B_x_compatible_T") and not is_wave:
        offsets["x"]="face"
    if name in ("D_y_C_m2","H_x_A_m","B_y_compatible_T") and not is_wave:
        offsets["y"]="face"
    return {"shape":shape,"dtype":array.dtype.str,"axes":axes,"unit":unit,"native_offsets":offsets}

def _mask_name(name,arrays):
    mapping={"phi_V":"valid","E_V_m":"valid","D_C_m2":"valid","B_T":"valid","H_A_m":"valid",
             "dipole_far_phi_V":"dipole_far_valid","dipole_far_E_V_m":"dipole_far_valid",
                 "external_force_N":"external_force_valid",
             "loop_axis_numeric_T":"loop_axis_numeric_valid"}
    mask=mapping.get(name)
    return mask if mask in arrays else None

def _validate_array_values(arrays):
    for name,a in arrays.items():
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,100}",name):
            raise DomainError("invalid field name")
        if a.dtype.kind not in "biufc" or a.ndim>4 or a.dtype.itemsize>16:
            raise DomainError("array dtype or rank")
        if name=="valid" or name.endswith("_valid"):
            if a.dtype.kind!="b":
                raise DomainError("mask must use bool dtype")
        elif a.dtype.kind in "fc":
            mask_name=_mask_name(name,arrays)
            good=np.isfinite(a)
            if mask_name:
                mask=arrays[mask_name]
                if mask.dtype.kind!="b" or a.shape[:mask.ndim]!=mask.shape:
                    raise DomainError("mask support mismatch")
                expected=np.broadcast_to(mask.reshape(mask.shape+(1,)*(a.ndim-mask.ndim)),a.shape)
                if not np.array_equal(good,expected) or np.any(~expected & ~np.isnan(a)):
                    raise DomainError("nonfinite defined value or incorrect validity mask")
            elif not good.all():
                raise DomainError("unmasked nonfinite field")
    if "fieldline_offsets" in arrays:
        v=arrays["fieldline_offsets"]
        if v.dtype.kind not in "iu" or v.ndim!=1 or not len(v) or v[0]!=0 or np.any(np.diff(v)<0) or v[-1]!=len(arrays.get("fieldline_vertices_m",[])):
            raise DomainError("invalid field-line offsets")

def _field_metadata(name,array,model,arrays,metadata_version=3):
    meta=_meta(name,array,model)
    axes=meta["axes"]
    offsets=meta["native_offsets"]
    support={}
    if "x" in axes:
        if model["kind"] in ("yee1d","tmz2d"):
            support["x"]="x_H_m" if name in ("H_z_A_m","mu_H_m") else "x_Hy_m" if name in ("H_y_A_m",
                "mu_y_H_m") else "x_E_m"
        else:
            support["x"]="x_m"
    if "y" in axes:
        if model["kind"]=="tmz2d":
            support["y"]="y_Hx_m" if name in ("H_x_A_m","mu_x_H_m") else "y_E_m"
        else:
            support["y"]="y_m"
    if "time" in axes:
        support["time"]="time_H_s" if name.startswith(("H_x_","H_y_",
            "H_z_")) or name=="time_H_s" else "time_E_s" if name.startswith(("E_y_","E_z_",
            "mode_probe_")) or name=="time_E_s" else "diagnostic_time_s"
    if "polarization_time" in axes:
        support["polarization_time"]="polarization_time_s"
    for axis in ("x","y"):
        if axis in axes:
            location=offsets.get(axis)
            if location in ("face","internal face"):
                coordinate=axis+("_face_m" if location=="face" else "_internal_face_m")
                if coordinate in arrays:
                    support[axis]=coordinate
    if "axis_distance" in axes:
        support["axis_distance"]="loop_axis_z_m"
    if "quadrature_order" in axes:
        support["quadrature_order"]="flux_orders"
    if "segment_count" in axes:
        support["segment_count"]="loop_refinement_segments"
    if "dipole_distance" in axes:
        support["dipole_distance"]="dipole_far_distance_m"
    if "far_distance" in axes:
        support["far_distance"]="loop_far_distance_m"
    # Coordinate arrays are independent values; reference native placement for
    # dependent fields only. Static face coordinates derive from cell centers.
    if metadata_version>=3:
        # Coordinate arrays are independent axes, not samples on a different native grid.
        if name.startswith(("x_","y_")) and name.endswith("_m"):
            axis=name[0]
            support.pop(axis,None)
            if name in ("x_H_m","x_Hy_m","y_Hx_m"):
                offsets[axis]="half cell"
            elif name.endswith("_internal_face_m"):
                offsets[axis]="internal face"
            elif name.endswith("_face_m"):
                offsets[axis]="face"
        if name=="time_H_s":
            offsets["time"]="-1/2 step"
        if name=="time_E_s":
            offsets["time"]="integer"
    support={k:v for k,v in support.items() if v in arrays and v!=name}
    if metadata_version>=3:
        for axis,coordinate in support.items():
            if arrays[coordinate].ndim!=1 or len(arrays[coordinate])!=array.shape[axes.index(axis)]:
                raise DomainError("coordinate support length mismatch for "+name)
    return {**meta,"coordinate_support":support,"mask":_mask_name(name,arrays),
            "compression":"npz_deflate","mask_policy":"NaN only where explicit validity mask is false"}

@dataclass(frozen=True)
class Run:
    path:Path
    manifest:dict
    arrays:dict
    @property
    def status(self):
        return self.manifest["status"]
    @property
    def run_id(self):
        return self.manifest["run_id"]

def publish(project,workspace,result,status="OK",elapsed=0.):
    p=Project.model_validate(project)
    data=p.model_dump(mode="json")
    root=Path(workspace)/"runs"
    root.mkdir(parents=True,exist_ok=True)
    run_id=str(uuid.uuid4())
    stage=Path(tempfile.mkdtemp(dir=root,prefix=".staging-"))
    final=root/run_id
    arrays={}
    diagnostics={}
    try:
        for k,v in result.items():
            if isinstance(v,np.ndarray):
                if v.dtype.kind not in "biufc":
                    raise DomainError("array dtype")
                arrays[k]=v
            elif isinstance(v,np.generic):
                diagnostics[k]=v.item()
            else:
                diagnostics[k]=v
        if sum(a.nbytes for a in arrays.values())>MAX_ARRAYS:
            raise ResourceLimit("result budget")
        _validate_array_values(arrays)
        if arrays:
            with (stage/"fields.npz").open("xb") as f:
                np.savez_compressed(f,**arrays)
                f.flush()
                os.fsync(f.fileno())
        import scipy
        from importlib.metadata import version,PackageNotFoundError
        backend="numba-v0.1" if p.solver.method=="yee_numba" else "reference-v0.1"
        environment={"implementation_sha256":implementation_hash(),"numpy":np.__version__,
            "scipy":scipy.__version__,"python":sys.version,"platform":platform.platform(),
            "backend":backend,"package":version("aetherelectromagnetics")}
        if p.solver.method=="yee_numba":
            for name in ("numba","llvmlite"):
                try:environment[name]=version(name)
                except PackageNotFoundError:environment[name]="unavailable"
        fingerprint=digest(canonical({"model":data["model"],"solver":data["solver"],"outputs":data["outputs"],
            "environment":environment}))
        atomic_json(stage/"input.json",data)
        inventory={"input.json":file_hash(stage/"input.json")}
        if arrays:
            inventory["fields.npz"]=file_hash(stage/"fields.npz")
        manifest={"schema_version":1,"metadata_version":3,"run_id":run_id,"project_id":str(p.project_id),
            "revision":p.revision,
                  "status":status,"created_utc":datetime.now(timezone.utc).isoformat(),"elapsed_s":elapsed,
                  "fingerprint":fingerprint,"constant_set":CONSTANT_SET,"backend":backend,
                      "environment":environment,
                  "artifacts":inventory,"fields":{k:_field_metadata(k,v,data["model"],arrays) for k,
                      v in arrays.items()},
                  "semantic_input_sha256":digest(canonical(data)),
                  "requested_model":data["model"],"provenance":data["provenance"],
                  "diagnostics":diagnostics}
        atomic_json(stage/"run.json",manifest)
        verified=_load_run(stage/"run.json",expected_id=run_id)
        os.rename(stage,final)
        return Run(final/"run.json",verified.manifest,verified.arrays)
    except BaseException:
        import shutil
        shutil.rmtree(stage,ignore_errors=True)
        raise

def load_run(path):
    path=Path(path)
    if path.is_dir():
        path=path/"run.json"
    return _load_run(path)

def _load_run(path,expected_id=None):
    path=Path(path)
    if path.is_symlink() or path.parent.is_symlink():
        raise DomainError("unsafe run path")
    manifest=read_json(path)
    if not isinstance(manifest,dict):
        raise DomainError("invalid run object")
    required={"schema_version","run_id","project_id","revision","status","fingerprint","artifacts","fields",
        "diagnostics"}
    if not required<=manifest.keys() or manifest["schema_version"]!=1:
        raise DomainError("invalid run schema")
    meta_version=manifest.get("metadata_version",1)
    if type(meta_version) is not int or meta_version not in (1,2,3):
        raise DomainError("unsupported metadata version")
    if not all(isinstance(manifest[k],dict) for k in ("artifacts","fields","diagnostics")):
        raise DomainError("invalid manifest maps")
    if meta_version in (2,3):
        validate_run_record(manifest)
        extra={"environment","constant_set","backend","elapsed_s","created_utc","semantic_input_sha256",
            "requested_model","provenance"}
        if not extra<=manifest.keys() or not isinstance(manifest["environment"],dict):
            raise DomainError("incomplete v2 metadata")
        if type(manifest["revision"]) is not int or manifest["revision"]<0 or type(manifest["elapsed_s"]) not in (int,float) or manifest["elapsed_s"]<0:
            raise DomainError("invalid run metadata values")
    try:
        if str(uuid.UUID(manifest["run_id"]))!=manifest["run_id"] or manifest["run_id"]!=(expected_id or path.parent.name):
            raise ValueError()
    except (ValueError,TypeError,AttributeError):
        raise DomainError("run identity mismatch")
    if manifest["status"] not in ("OK","DOMAIN_ERROR","UNSUPPORTED","SINGULAR","NONCONVERGED",
        "NUMERIC_FAILURE","RESOURCE_LIMIT","CANCELLED","PARTIAL"):
        raise DomainError("invalid run status")
    names=set(manifest["artifacts"])
    if names not in ({"input.json"},{"input.json","fields.npz"}):
        raise DomainError("unexpected artifact inventory")
    if manifest["status"]=="OK" and ("fields.npz" not in names or not manifest["fields"]):
        raise DomainError("OK run without fields")
    for name,checksum in manifest["artifacts"].items():
        p=path.parent/name
        if p.is_symlink() or not p.is_file():
            raise DomainError("missing or unsafe artifact")
        if not isinstance(checksum,str) or not re.fullmatch("[0-9a-f]{64}",checksum):
            raise DomainError("invalid artifact hash")
        if p.stat().st_size>(MAX_JSON if name=="input.json" else MAX_ARRAYS+1024*1024):
            raise ResourceLimit("artifact exceeds byte budget")
        if file_hash(p)!=checksum:
            raise DomainError("artifact hash mismatch")
    project=load_project(path.parent/"input.json")
    if str(project.project_id)!=manifest["project_id"] or project.revision!=manifest["revision"]:
        raise DomainError("input identity mismatch")
    data=project.model_dump(mode="json") if meta_version in (2,3) else read_json(path.parent/"input.json")
    expected=digest(canonical({"model":data["model"],"solver":data["solver"],"outputs":data["outputs"],
        "environment":manifest.get("environment")}))
    if meta_version in (2,3):
        if manifest.get("semantic_input_sha256")!=digest(canonical(data)) or manifest["requested_model"]!=data["model"] or manifest["provenance"]!=data["provenance"]:
            raise DomainError("semantic input mismatch")
    if manifest.get("constant_set")!=CONSTANT_SET or expected!=manifest["fingerprint"]:
        raise DomainError("run fingerprint mismatch")
    arrays={}
    if "fields.npz" in names:
        archive=path.parent/"fields.npz"
        with zipfile.ZipFile(archive) as z:
            infos=z.infolist()
            if len(infos)>128 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>MAX_ARRAYS+128*1024:
                raise ResourceLimit("invalid or oversized array archive")
            if {i.filename for i in infos}!={k+".npy" for k in manifest["fields"]}:
                raise DomainError("field inventory mismatch")
            # Validate NPY headers before allocating payloads.
            for info in infos:
                with z.open(info) as f:
                    version=np.lib.format.read_magic(f)
                    if version==(1,0):
                        shape,_,dtype=np.lib.format.read_array_header_1_0(f)
                    elif version==(2,0):
                        shape,_,dtype=np.lib.format.read_array_header_2_0(f)
                    else:
                        raise DomainError("unsupported NPY header")
                    meta=manifest["fields"][info.filename[:-4]]
                    import math
                    if not isinstance(meta,dict) or not {"shape","dtype","axes","unit",
                        "native_offsets"}<=meta.keys():
                        raise DomainError("incomplete array metadata")
                    if dtype.kind not in "biufc" or dtype.itemsize>16 or len(shape)>4 or list(shape)!=meta["shape"] or dtype.str!=meta["dtype"] or math.prod(shape)*dtype.itemsize+f.tell()!=info.file_size:
                        raise DomainError("array header mismatch")
        with np.load(archive,allow_pickle=False) as archive_data:
            for k in archive_data.files:
                a=archive_data[k]
                a.flags.writeable=False
                arrays[k]=a
        for k,a in arrays.items():
            expected_meta=_field_metadata(k,a,data["model"],arrays,meta_version) if meta_version in (2,
                3) else _meta(k,a,data["model"])
            if meta_version==1 and k in ("mu_H_m","mu_x_H_m","mu_y_H_m"):
                expected_meta["native_offsets"]={}
            if expected_meta!=manifest["fields"][k]:
                raise DomainError("field metadata mismatch")
        if meta_version in (2,3):
            _validate_array_values(arrays)
    elif manifest["fields"]:
        raise DomainError("missing array artifact")
    return Run(path,manifest,arrays)
