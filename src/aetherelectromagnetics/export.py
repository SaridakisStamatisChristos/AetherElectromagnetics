"""Portable scientific data exports; no screenshot-derived values."""
from pathlib import Path
import csv,json,shutil
import numpy as np
from .workspace import Run,load_run,atomic_json,file_hash
from .validation import DomainError,ResourceLimit

def _json_value(v):
    if isinstance(v,np.ndarray):return _json_value(v.tolist())
    if isinstance(v,list):return [_json_value(x) for x in v]
    if isinstance(v,complex):return {"real":_json_value(v.real),"imag":_json_value(v.imag)}
    if isinstance(v,float) and not np.isfinite(v):return None
    return v

def export(run,format,out):
    run=run if isinstance(run,Run) else load_run(run);out=Path(out)
    if out.exists():raise DomainError("output exists")
    if format not in ("npz","csv","json"):raise DomainError("unsupported export")
    if not run.arrays:raise DomainError("run has no arrays")
    out.parent.mkdir(parents=True,exist_ok=True)
    if format=="npz":
        shutil.copyfile(run.path.parent/"fields.npz",out)
    elif format=="json":
        if sum(a.size for a in run.arrays.values())>1_000_000:raise ResourceLimit("JSON export size; use NPZ")
        atomic_json(out,{"schema_version":1,"run":run.manifest,"fields":{k:_json_value(v) for k,v in run.arrays.items()}})
    else:
        with out.open("x",encoding="utf-8",newline="") as f:
            writer=csv.writer(f);writer.writerow(["field","unit","index","real","imag","valid"])
            for name,a in run.arrays.items():
                unit=run.manifest["fields"][name]["unit"]
                for idx,v in np.ndenumerate(a):
                    good=bool(np.isfinite(v));writer.writerow([name,unit,":".join(map(str,idx)),float(np.real(v)) if good else "",
                        float(np.imag(v)) if good and np.iscomplexobj(a) else "",str(good).lower()])
    atomic_json(out.with_suffix(out.suffix+".manifest.json"),{"schema_version":1,"run_id":run.run_id,
        "run_sha256":file_hash(run.path),"data_sha256":file_hash(out),"format":format,"fields":run.manifest["fields"]})
    return out
