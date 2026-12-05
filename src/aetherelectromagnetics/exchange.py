"""Neutral versioned exchange, not a claim of native neighbor integration."""
from pathlib import Path
import numpy as np
from .workspace import Run,load_run,load_project,atomic_json,read_json,canonical,digest,file_hash
from .validation import DomainError,ResourceLimit
from .figure import field_slice
from .export import _json_value

SCHEMA="aether-em-exchange-v1"
UNITS={"capacitance_per_length":"F/m","joule_heat_density":"J/m^3","wave_probe":None,"scholar_evidence":"1"}

def _packet(run,kind,payload):
    packet={"schema":SCHEMA,"kind":kind,"run_id":run.run_id,"run_manifest_sha256":file_hash(run.path),
            "project_id":run.manifest["project_id"],"fingerprint":run.manifest["fingerprint"],"payload":payload}
    packet["sha256"]=digest(canonical(packet))
    return packet

def exchange(run,kind,field=None,index=None):
    run=run if isinstance(run,Run) else load_run(run)
    if run.status!="OK":raise DomainError("exchange requires complete OK run")
    a=run.arrays;ds=run.manifest["diagnostics"]
    if kind=="capacitance_per_length":
        value=ds.get("capacitance_F_m")
        if value is None:raise DomainError("ineligible two-terminal capacitance")
        payload={"unit":"F/m","value":value,"invariant_axis":"z","source":"source-free two-electrode finite volume"}
    elif kind=="joule_heat_density":
        if "joule_density_J_m3" not in a:raise DomainError("no accumulated Joule map")
        q=a["joule_density_J_m3"]
        if q.size>250000:raise ResourceLimit("exchange field budget")
        payload={"unit":"J/m^3","values":q.tolist(),"shape":list(q.shape),"x_m":a["x_E_m"].tolist(),
                 "y_m":a["y_E_m"].tolist() if q.ndim==2 else None,
                 "time_s":[float(a["diagnostic_time_s"][0]),float(a["diagnostic_time_s"][-1])],
                 "quadrature":"midpoint electric field squared times sigma and dt","native":"electric nodes"}
    elif kind=="wave_probe":
        if field not in a or field not in ("E_y_V_m","H_z_A_m","E_z_V_m","H_x_A_m","H_y_A_m"):raise DomainError("native wave field required")
        values=a[field];idx=tuple(index or ())
        if len(idx)!=values.ndim-1 or any(not isinstance(i,int) or not 0<=i<n for i,n in zip(idx,values.shape[1:])):raise DomainError("probe index")
        name,_,x,y,_,unit=field_slice(run,field,0)
        t=a["time_H_s"] if field.startswith("H_") else a["time_E_s"]
        payload={"unit":unit,"field":name,"index":list(idx),"coordinates_m":[float(x[idx[0]])]+([float(y[idx[1]])] if y is not None else []),
                 "time_s":t.tolist(),"values":values[(slice(None),*idx)].tolist(),
                 "native_offsets":run.manifest["fields"][field]["native_offsets"]}
    elif kind=="scholar_evidence":
        p=load_project(run.path.parent/"input.json")
        payload={"unit":"1","title":p.title,"model":p.model.kind,"status":run.status,
                 "constant_set":run.manifest["constant_set"],"artifacts":run.manifest["artifacts"],
                 "diagnostics":ds,"provenance":p.provenance.model_dump(mode="json")}
    else:raise DomainError("unsupported exchange kind")
    packet=_packet(run,kind,payload);validate_exchange(packet)
    return packet

def validate_exchange(packet):
    if not isinstance(packet,dict) or set(packet)!={"schema","kind","run_id","run_manifest_sha256","project_id","fingerprint","payload","sha256"} or packet["schema"]!=SCHEMA:raise DomainError("exchange schema")
    kind=packet["kind"];p=packet["payload"]
    if kind not in UNITS or not isinstance(p,dict):raise DomainError("exchange kind")
    if digest(canonical({k:v for k,v in packet.items() if k!="sha256"}))!=packet["sha256"]:raise DomainError("exchange hash mismatch")
    if kind!="wave_probe" and p.get("unit")!=UNITS[kind]:raise DomainError("exchange unit")
    def numeric(v):
        a=np.asarray(v)
        if a.dtype.kind not in "iuf" or not np.all(np.isfinite(a)):raise DomainError("nonfinite/non-numeric exchange field")
        return a
    if kind=="capacitance_per_length":
        v=numeric(p["value"])
        if v.ndim or v<0 or p["invariant_axis"]!="z":raise DomainError("capacitance semantics")
    elif kind=="joule_heat_density":
        a=numeric(p["values"]);x=numeric(p["x_m"]);y=numeric(p["y_m"]) if p["y_m"] is not None else None
        if list(a.shape)!=p["shape"] or np.any(a<0) or a.ndim not in (1,2) or x.shape!=(a.shape[0],) or np.any(np.diff(x)<=0):raise DomainError("loss map shape")
        if a.ndim==2 and (y is None or y.shape!=(a.shape[1],) or np.any(np.diff(y)<=0)) or a.ndim==1 and y is not None:raise DomainError("loss map axes")
        t=numeric(p["time_s"])
        if t.shape!=(2,) or t[0]>t[1] or p["native"]!="electric nodes":raise DomainError("loss timeline")
    elif kind=="wave_probe":
        f=p["field"];unit="V/m" if f in ("E_y_V_m","E_z_V_m") else "A/m" if f in ("H_z_A_m","H_x_A_m","H_y_A_m") else None
        t=numeric(p["time_s"]);a=numeric(p["values"]);coords=numeric(p["coordinates_m"])
        if p["unit"]!=unit or unit is None or t.ndim!=1 or a.shape!=t.shape or np.any(np.diff(t)<=0) or coords.shape!=(len(p["index"]),):raise DomainError("wave probe semantics")
    return packet

def save_exchange(packet,path):
    path=Path(path)
    if path.exists():raise DomainError("exchange output exists")
    validate_exchange(packet);atomic_json(path,packet);return path
def load_exchange(path):return validate_exchange(read_json(path))
