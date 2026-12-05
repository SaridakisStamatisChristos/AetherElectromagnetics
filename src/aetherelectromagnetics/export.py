"""Lossless portable numerical exports and bounded, non-executable readers."""
from pathlib import Path
import csv,json,math,os,re,tempfile,zipfile
import numpy as np
from .workspace import Run,load_run,atomic_json,file_hash,read_json,canonical,_validate_array_values,MAX_ARRAYS
from .validation import DomainError,ResourceLimit

MAX_TEXT=64*1024**2
HEADER=["field","unit","index","real","imag","valid"]

def _json_value(v):
    if isinstance(v,np.ndarray):return _json_value(v.tolist())
    if isinstance(v,list):return [_json_value(x) for x in v]
    if isinstance(v,complex):return {"real":_json_value(v.real),"imag":_json_value(v.imag)}
    if isinstance(v,float) and not np.isfinite(v):return None
    return v

def _side(path):
    return path.with_suffix(path.suffix+".manifest.json")

def _schema(fields):
    if not isinstance(fields,dict) or not fields or len(fields)>128:raise DomainError("invalid field inventory")
    result={};total=0
    for name,meta in sorted(fields.items()):
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,100}",name) or not isinstance(meta,dict):raise DomainError("invalid field metadata")
        shape=meta.get("shape");unit=meta.get("unit")
        if not isinstance(shape,list) or len(shape)>4 or any(type(n) is not int or n<0 for n in shape) or not isinstance(unit,str):raise DomainError("invalid shape or unit")
        dtype=np.dtype(meta["dtype"])
        if dtype.kind not in "biufc" or dtype.itemsize>16:raise DomainError("unsupported dtype")
        total+=math.prod(shape)*dtype.itemsize
        if total>MAX_ARRAYS:raise ResourceLimit("export array budget")
        result[name]=(tuple(shape),dtype,unit)
    return result

def _numeric(v,kind):
    if kind=="b":
        if type(v) is not bool:raise DomainError("invalid boolean")
    elif kind in "iu":
        if type(v) is not int:raise DomainError("invalid integer")
    elif type(v) not in (int,float) or not math.isfinite(v):raise DomainError("invalid real")
    return v

def _decode(v,shape,kind):
    if shape:
        if not isinstance(v,list) or len(v)!=shape[0]:raise DomainError("JSON shape mismatch")
        return [_decode(x,shape[1:],kind) for x in v]
    if kind=="c":
        if not isinstance(v,dict) or set(v)!={"real","imag"}:raise DomainError("invalid complex scalar")
        return complex(float("nan") if v["real"] is None else _numeric(v["real"],"f"),
                       float("nan") if v["imag"] is None else _numeric(v["imag"],"f"))
    if v is None and kind=="f":return float("nan")
    return _numeric(v,kind)

def _json_load(path):
    def pairs(xs):
        result={}
        for k,v in xs:
            if k in result:raise DomainError("duplicate JSON key")
            result[k]=v
        return result
    data=json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=pairs,
                    parse_constant=lambda s: (_ for _ in ()).throw(DomainError("nonfinite JSON token")))
    canonical(data)
    return data

def _read_npz(path,schema):
    with zipfile.ZipFile(path) as archive:
        infos=archive.infolist()
        if len(infos)!=len(schema) or {i.filename for i in infos}!={n+".npy" for n in schema}:raise DomainError("archive inventory mismatch")
        for info in infos:
            shape,dtype,_=schema[info.filename[:-4]]
            if info.file_size>math.prod(shape)*dtype.itemsize+65536:raise ResourceLimit("archive entry budget")
            with archive.open(info) as f:
                version=np.lib.format.read_magic(f)
                reader={(1,0):np.lib.format.read_array_header_1_0,(2,0):np.lib.format.read_array_header_2_0}.get(version)
                if reader is None:raise DomainError("unsupported array header")
                actual,_,dt=reader(f)
                if actual!=shape or dt!=dtype or info.file_size!=math.prod(shape)*dtype.itemsize+f.tell():raise DomainError("array header mismatch")
    with np.load(path,allow_pickle=False) as archive:
        return {name:archive[name] for name in schema}

def _read_csv(path,schema):
    arrays={}
    with path.open(encoding="utf-8",newline="") as f:
        rows=csv.reader(f)
        if next(rows,None)!=HEADER:raise DomainError("CSV header mismatch")
        for name,(shape,dtype,unit) in schema.items():
            a=np.empty(shape,dtype=dtype)
            for idx in np.ndindex(shape):
                row=next(rows,None)
                if row is None or len(row)!=6 or row[:3]!=[name,unit,":".join(map(str,idx))]:raise DomainError("CSV field/unit/index mismatch")
                re_,im,valid=row[3:]
                if valid=="false":
                    if re_ or im or dtype.kind not in "fc":raise DomainError("invalid missing value")
                    v=complex(float("nan"),float("nan")) if dtype.kind=="c" else float("nan")
                elif valid=="true":
                    if dtype.kind=="c":v=complex(float(re_),float(im))
                    elif im:raise DomainError("unexpected imaginary component")
                    elif dtype.kind=="b":
                        if re_ not in ("0","1"):raise DomainError("invalid boolean")
                        v=re_=="1"
                    elif dtype.kind in "iu":v=int(re_)
                    else:v=float(re_)
                    if not np.isfinite(v):raise DomainError("nonfinite defined value")
                else:raise DomainError("invalid validity flag")
                a[idx]=v
            arrays[name]=a
        if next(rows,None) is not None:raise DomainError("unexpected CSV rows")
    return arrays

def read_export(path):
    """Return read-only native arrays plus verified portable metadata."""
    path=Path(path);side=_side(path)
    try:
        if path.is_symlink() or side.is_symlink():raise DomainError("unsafe export path")
        meta=read_json(side)
        if meta["schema_version"]!=2 or meta["format"] not in ("npz","csv","json"):raise DomainError("unsupported export schema")
        if path.stat().st_size>(MAX_ARRAYS+1024**2 if meta["format"]=="npz" else MAX_TEXT):raise ResourceLimit("export file budget")
        if file_hash(path)!=meta["data_sha256"]:raise DomainError("export hash mismatch")
        schema=_schema(meta["fields"])
        if meta["format"]=="npz":arrays=_read_npz(path,schema)
        elif meta["format"]=="csv":arrays=_read_csv(path,schema)
        else:
            data=_json_load(path)
            if data["schema_version"]!=2 or data["run"]["fields"]!=meta["fields"] or data["run"]["run_id"]!=meta["run_id"] or set(data["fields"])!=set(schema):raise DomainError("JSON metadata mismatch")
            arrays={name:np.asarray(_decode(data["fields"][name],shape,dt.kind),dtype=dt).reshape(shape)
                    for name,(shape,dt,_) in schema.items()}
        for name,(shape,dt,_) in schema.items():
            if arrays[name].shape!=shape or arrays[name].dtype!=dt:raise DomainError("decoded field mismatch")
        _validate_array_values(arrays)
        for a in arrays.values():a.flags.writeable=False
        return arrays,meta
    except (KeyError,TypeError,ValueError,OverflowError,OSError,zipfile.BadZipFile) as e:
        if isinstance(e,(DomainError,ResourceLimit)):raise
        raise DomainError("invalid portable export") from e

def export(run,format,out):
    run=run if isinstance(run,Run) else load_run(run);out=Path(out)
    side=_side(out)
    if out.exists() or out.is_symlink() or side.exists() or side.is_symlink():raise DomainError("output exists")
    if format not in ("npz","csv","json"):raise DomainError("unsupported export")
    if not run.arrays:raise DomainError("run has no arrays")
    if format!="npz" and sum(a.size for a in run.arrays.values())>1_000_000:raise ResourceLimit("text export size; use NPZ")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".export-",dir=out.parent) as tmp:
        staged=Path(tmp)/out.name
        if format=="npz":
            with staged.open("xb") as f:np.savez_compressed(f,**run.arrays)
        elif format=="json":
            atomic_json(staged,{"schema_version":2,"run":run.manifest,"fields":{k:_json_value(v) for k,v in run.arrays.items()}})
        else:
            with staged.open("x",encoding="utf-8",newline="") as f:
                writer=csv.writer(f);writer.writerow(HEADER)
                for name,a in sorted(run.arrays.items()):
                    unit=run.manifest["fields"][name]["unit"]
                    for idx,v in np.ndenumerate(a):
                        good=bool(np.isfinite(v))
                        real=(str(int(v)) if a.dtype.kind in "biu" else repr(float(np.real(v)))) if good else ""
                        imag=repr(float(np.imag(v))) if good and a.dtype.kind=="c" else ""
                        writer.writerow([name,unit,":".join(map(str,idx)),real,imag,str(good).lower()])
        atomic_json(_side(staged),{"schema_version":2,"run_id":run.run_id,
            "run_sha256":file_hash(run.path),"data_sha256":file_hash(staged),"format":format,"fields":run.manifest["fields"]})
        decoded,_=read_export(staged)
        for k,a in run.arrays.items():
            if not np.array_equal(decoded[k],a,equal_nan=True):raise DomainError("export round-trip verification failed")
        # Hard links give non-clobber publication; manifest is the commit marker.
        os.link(staged,out)
        try:os.link(_side(staged),side)
        except BaseException:
            out.unlink()
            raise
    return out
