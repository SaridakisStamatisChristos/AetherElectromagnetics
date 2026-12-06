"""Read-only, physically located scientific views of immutable run data.

Display transformations do not alter native arrays or numerical diagnostics.
Every derived physical-wave field is labeled as an approximate collocation.
"""
import math
import numpy as np
from .workspace import Run,load_run,load_project
from .diagnostics import physical_wave_snapshot
from .validation import DomainError,integer,scalar

NATIVE_FIELDS=("phi_V","A_z_T_m","E_z_V_m","E_y_V_m","B_T","E_V_m",
    "D_C_m2","D_x_C_m2","D_y_C_m2","E_x_V_m","H_z_A_m","H_x_A_m","H_y_A_m",
    "B_x_T","B_y_T","H_A_m","E_interface_x_left_V_m","E_interface_x_right_V_m",
    "E_interface_y_lower_V_m","E_interface_y_upper_V_m","B_x_compatible_T","B_y_compatible_T",
    "compatible_A_z_T_m","dipole_far_phi_V","dipole_far_E_V_m",
    "B_interface_x_left_T","B_interface_x_right_T","B_interface_y_lower_T","B_interface_y_upper_T",
        "phi_reference_V","phi_error_V",
    "A_z_reference_T_m","A_z_error_T_m","residual","material_coefficient","source_density",
    "eps_F_m","mu_H_m","mu_x_H_m","mu_y_H_m","sigma_S_m","joule_density_J_m3")
PHYSICAL_UNITS={"energy_density_J_m3":"J/m^3","S_x_W_m2":"W/m^2","S_y_W_m2":"W/m^2",
                "H_z_A_m":"A/m","H_x_A_m":"A/m","H_y_A_m":"A/m",
                "B_z_T":"T","B_x_T":"T","B_y_T":"T"}

def as_run(run):
    return run if isinstance(run,Run) else load_run(run)

def default_field(run):
    a=as_run(run).arrays
    for name in NATIVE_FIELDS:
        if name in a:
            return name
    raise DomainError("no plottable fields")

def view_spec(run,name=None):
    run=as_run(run)
    name=name or default_field(run)
    a=run.arrays
    if not isinstance(name,str):
        raise DomainError("field name")
    if name.startswith("physical:"):
        key=name.split(":",1)[1]
        one="time_E_s" in a and "E_y_V_m" in a
        two="time_E_s" in a and "E_z_V_m" in a
        allowed=("energy_density_J_m3","S_x_W_m2","H_z_A_m","B_z_T") if one else ("energy_density_J_m3",
            "S_x_W_m2","S_y_W_m2","H_x_A_m","H_y_A_m","B_x_T","B_y_T") if two else ()
        if key not in allowed:
            raise DomainError("unsupported physical collocation")
        return {"name":name,"base":key,"unit":PHYSICAL_UNITS[key],"component":None,
                "time_axis":"time_E_s","kind":"approximate physical collocation",
                    "signed":key!="energy_density_J_m3"}
    parts=name.split(":")
    base=parts[0]
    if len(parts)>2 or base not in NATIVE_FIELDS or base not in a:
        raise DomainError("unknown display field")
    meta=run.manifest["fields"][base]
    axes=meta["axes"]
    component=None
    vector=axes[-1:]==["component"]
    if len(parts)==2:
        if not vector or parts[1] not in ("x","y","z"):
            raise DomainError("invalid vector component")
        component=("x","y","z").index(parts[1])
    temporal=axes[:1]==["time"] and a[base].ndim>=2
    time_axis=("time_H_s" if base.startswith("H_") else "time_E_s") if temporal else None
    signed=component is not None or (not vector and base.startswith(("E_","H_","B_","D_","phi_error",
        "A_z_error","residual")))
    return {"name":name,"base":base,"unit":meta["unit"],"component":component,"time_axis":time_axis,
            "kind":"native vector magnitude" if vector and component is None else "native signed component" if component is not None else "native scalar",
            "signed":signed}

def available_views(run):
    run=as_run(run)
    out=[]
    for base in NATIVE_FIELDS:
        if base not in run.arrays:
            continue
        s=view_spec(run,base)
        out.append(s)
        if s["kind"]=="native vector magnitude":
            out.extend(view_spec(run,base+":"+c) for c in ("x","y","z"))
    for key in PHYSICAL_UNITS:
        try:
            out.append(view_spec(run,"physical:"+key))
        except DomainError:
            pass
    return out

def _coordinates(run,base,z):
    a=run.arrays
    meta=run.manifest["fields"][base]
    d=run.manifest["diagnostics"]
    if run.manifest.get("metadata_version",1)>=3:
        support=meta.get("coordinate_support",{})
        x=a.get(support.get("x",""))
        y=a.get(support.get("y",""))
        if x is not None and len(x)==z.shape[0] and (z.ndim==1 or y is not None and len(y)==z.shape[1]):
            return x,y if z.ndim==2 else None
    if "x_E_m" in a:
        x=a["x_H_m"] if base in ("H_z_A_m","mu_H_m") else a["x_Hy_m"] if base in ("H_y_A_m",
            "mu_y_H_m") else a["x_E_m"]
        y=a["y_Hx_m"] if base in ("H_x_A_m","mu_x_H_m") else a.get("y_E_m")
    else:
        x=a.get("x_m")
        y=a.get("y_m")
        if x is None:
            raise DomainError("missing physical coordinates")
        for ax,coords,dim in (("x",x,0),("y",y,1)):
            if coords is None or dim>=z.ndim or len(coords)==z.shape[dim]:
                continue
            h=d.get("d"+ax+"_m")
            if h is None:
                raise DomainError("missing FV face placement")
            loc=meta["native_offsets"].get(ax)
            if loc=="internal face":
                coords=(coords[:-1]+coords[1:])/2
            elif loc=="face":
                coords=np.r_[coords-h/2,coords[-1]+h/2]
            else:
                raise DomainError("unrecognized native face support")
            if ax=="x":
                x=coords
            else:
                y=coords
    if len(x)!=z.shape[0] or z.ndim==2 and (y is None or len(y)!=z.shape[1]):
        raise DomainError("field/axis shape mismatch")
    return x,y if z.ndim==2 else None

def _reduce_vector(z,spec):
    if spec["kind"]=="native vector magnitude":
        return np.hypot.reduce(z,axis=-1)
    if spec["component"] is not None:
        return z[...,spec["component"]]
    return z

def field_slice(run,name=None,index=0):
    run=as_run(run)
    spec=view_spec(run,name)
    a=run.arrays
    base=spec["base"]
    t=None
    if spec["kind"]=="approximate physical collocation":
        result=physical_wave_snapshot(run,index)
        z=result[base]
        x=result["x_m"]
        y=result.get("y_m")
        t=result["time_s"]
    else:
        z=a[base]
        if spec["time_axis"]:
            index=integer(index,"native frame",0,len(z)-1)
            z=z[index]
            t=float(a[spec["time_axis"]][index])
        elif "time_s" in run.manifest["diagnostics"]:
            t=float(run.manifest["diagnostics"]["time_s"])
        z=_reduce_vector(z,spec)
        if z.ndim not in (1,2):
            raise DomainError("display requires spatial field")
        x,y=_coordinates(run,base,z)
    return spec["name"],z,x,y,t,spec["unit"]

def _range(lo,hi,signed):
    if signed or lo<0<hi:
        v=max(abs(lo),abs(hi),1e-30)
        return [-v,v]
    if lo==hi:
        d=max(abs(lo)*.01,1e-30)
        lower=lo-d
        upper=hi+d
        if not np.isfinite(lower):
            lower=lo
        if not np.isfinite(upper):
            upper=hi
        return [float(lower),float(upper)]
    return [float(lo),float(hi)]

def scale_for(run,name=None,index=0,mode="fixed"):
    run=as_run(run)
    spec=view_spec(run,name)
    if mode not in ("fixed","frame"):
        raise DomainError("scale mode")
    if mode=="frame":
        arrays=[field_slice(run,spec["name"],index)[1]]
    elif spec["kind"]=="approximate physical collocation":
        arrays=(field_slice(run,spec["name"],i)[1] for i in range(len(run.arrays["time_E_s"])))
    else:
        arrays=[_reduce_vector(run.arrays[spec["base"]],spec)]
    lo=math.inf
    hi=-math.inf
    for a in arrays:
        finite=a[np.isfinite(a)]
        if len(finite):
            lo=min(lo,float(finite.min()))
            hi=max(hi,float(finite.max()))
    return [-1.,1.] if lo==math.inf else _range(lo,hi,spec["signed"])

def probe(run,name,index,x_m,y_m=None):
    run=as_run(run)
    spec=view_spec(run,name)
    name,z,x,y,t,unit=field_slice(run,name,index)
    x_m=scalar(x_m,"x")
    if y is not None:
        if y_m is None:
            raise DomainError("y required for 2D probe")
        y_m=scalar(y_m,"y")
    if x_m<x[0] or x_m>x[-1] or y is not None and not y[0]<=y_m<=y[-1]:
        raise DomainError("probe outside native sample support")
    i=int(np.argmin(abs(x-x_m)))
    j=int(np.argmin(abs(y-y_m))) if y is not None else None
    v=z[i] if j is None else z[i,j]
    result={"field":name,"value":float(v) if np.isfinite(v) else None,"valid":bool(np.isfinite(v)),
            "unit":unit,"requested_m":[x_m,y_m],"native_m":[float(x[i]),None if j is None else float(y[j])],
            "method":"explicit nearest native sample" if spec["kind"]!="approximate physical collocation" else "nearest sample of approximate physical collocation",
            "value_kind":spec["kind"],"time_s":t}
    if spec["kind"] in ("native vector magnitude","native signed component"):
        raw=run.arrays[spec["base"]]
        if spec["time_axis"]:
            raw=raw[index]
        vec=raw[i] if j is None else raw[i,j]
        result["components"]=[float(q) if np.isfinite(q) else None for q in vec]
    return result

def probe_history(run,name,x_m,y_m=None):
    run=as_run(run)
    spec=view_spec(run,name)
    if spec["time_axis"] is None:
        raise DomainError("field has no native time history")
    first=probe(run,name,0,x_m,y_m)
    times=run.arrays[spec["time_axis"]]
    values=[probe(run,name,i,x_m,y_m)["value"] for i in range(len(times))]
    return {"time_s":times.tolist(),"series":[{"label":name,"unit":spec["unit"],"values":values}],
            "native_m":first["native_m"],"method":first["method"]}

def _indices(length,limit=128):
    stride=max(1,math.ceil((length-1)/(limit-1)))
    indices=np.arange(0,length,stride)
    if indices[-1]!=length-1:
        indices=np.r_[indices,length-1]
    return indices,stride

def _json_array(a):
    if a.ndim==1:
        return [float(v) if np.isfinite(v) else None for v in a]
    return [_json_array(v) for v in a]

def geometry(run,x,y):
    p=load_project(run.path.parent/"input.json")
    m=p.model
    a=run.arrays
    if hasattr(m,"domain"):
        ox,oy=m.domain.origin_m
        lx,ly=m.domain.length_m
        extent=[ox,ox+lx,oy,oy+ly]
    elif hasattr(m,"intervals"):
        extent=[0,m.length_m] if y is None else [0,m.length_m[0],0,m.length_m[1]]
    else:
        extent=[float(x[0]),float(x[-1])]+([] if y is None else [float(y[0]),float(y[-1])])
    regions=[v.model_dump(mode="json") for v in getattr(m,"regions",())]
    boundaries=[]
    if hasattr(m,"boundaries"):
        boundaries=[{"side":side,"kind":b.kind,"label":b.label or side} for side,b in m.boundaries.items()]
    sources=[]
    for s in getattr(m,"sources",()):
        if hasattr(s,"position_m"):
            z0=float(getattr(m.grid,"z_m",0.))
            sources.append({"kind":"charge","position_m":list(s.position_m),"label":s.id,
                "sign":float(np.sign(s.charge_C)),
                            "projection":not math.isclose(s.position_m[2],z0,rel_tol=0,abs_tol=1e-12)})
        elif getattr(s,"bounds_m",None):
            sources.append({"kind":"rectangle","bounds_m":list(s.bounds_m),"label":s.id})
    if getattr(m,"current",None):
        idx=m.current.index
        spacing=np.atleast_1d(m.length_m)/np.atleast_1d(m.intervals)
        sources.append({"kind":"current","position_m":(np.array(idx)*spacing).tolist(),
            "label":"Impressed current","sign":float(np.sign(m.current.amplitude_A_m2))})
    lines=[]
    if "fieldline_offsets" in a:
        z0=float(getattr(m.grid,"z_m",0.))
        for i,j in zip(a["fieldline_offsets"][:-1],a["fieldline_offsets"][1:]):
            vertices=a["fieldline_vertices_m"][i:j]
            if len(vertices)>1 and np.allclose(vertices[:,2],z0,rtol=0,atol=1e-10):
                selected,_=_indices(len(vertices),160)
                lines.append(vertices[selected,:2].tolist())
    return {"extent_m":extent,"regions":regions,"boundaries":boundaries,"sources":sources,
            "fieldlines":lines,
                "fieldline_method":"native analytic field-line geometry; render-only vertex decimation"}

def preview_field(run,name=None,index=0,scale_mode="fixed"):
    run=as_run(run)
    spec=view_spec(run,name)
    name,z,x,y,t,unit=field_slice(run,name,index)
    ix,sx=_indices(len(x))
    iy,sy=_indices(len(y)) if y is not None else (None,1)
    data=z[np.ix_(ix,iy)] if iy is not None else z[ix]
    vectors=None
    a=run.arrays
    if z.ndim==2:
        vx=vy=None
        if "E_x_V_m" in a and a["E_x_V_m"].ndim==2:
            vx,vy=a["E_x_V_m"],a["E_y_V_m"]
        elif "B_x_T" in a:
            vx,vy=a["B_x_T"],a["B_y_T"]
        elif "E_V_m" in a:
            vx,vy=a["E_V_m"][...,0],a["E_V_m"][...,1]
        elif "B_T" in a:
            vx,vy=a["B_T"][...,0],a["B_T"][...,1]
        if vx is not None and vx.shape==z.shape:
            n=np.hypot(vx,vy)
            safe=np.where(n>0,n,1)
            sl=np.ix_(ix,iy)
            vectors={"x":_json_array((vx/safe)[sl]),"y":_json_array((vy/safe)[sl]),
                "magnitude":_json_array(n[sl]),
                     "magnitude_max":float(np.max(n[np.isfinite(n)])) if np.isfinite(n).any() else 0.}
    scale=scale_for(run,name,index,scale_mode)
    return {"field":name,"values":_json_array(data),"x_m":x[ix].tolist(),
        "y_m":y[iy].tolist() if iy is not None else None,
            "time_s":t,"unit":unit,"scale":scale,"scale_mode":scale_mode,"native_shape":list(z.shape),
            "render_stride":[sx,sy],"render_indices":[ix.tolist(),iy.tolist() if iy is not None else None],
            "clipped_native_count":int(np.count_nonzero((z<scale[0])|(z>scale[1]))),
            "vectors":vectors,"boundary":run.manifest["diagnostics"].get("boundary",
                run.manifest["diagnostics"].get("boundary_model")),
            "value_kind":spec["kind"],
                "render_method":"native samples; endpoint-preserving render decimation only",
            "dt_s":run.manifest["diagnostics"].get("dt_s"),
                "cfl_ratio":run.manifest["diagnostics"].get("cfl_ratio"),
            **geometry(run,x,y)}

def compare_fields(left,right,name,index=0,scale_mode="fixed"):
    left=as_run(left)
    right=as_run(right)
    a=view_spec(left,name)
    b=view_spec(right,name)
    if a["unit"]!=b["unit"] or a["kind"]!=b["kind"]:
        raise DomainError("incompatible field quantity")
    if bool(a["time_axis"])!=bool(b["time_axis"]):
        raise DomainError("cannot align static and time-series fields")
    other_index=0
    if a["time_axis"]:
        t=float(left.arrays[a["time_axis"]][integer(index,"native index",0,
            len(left.arrays[a["time_axis"]])-1)])
        tt=right.arrays[b["time_axis"]]
        tol=32*np.finfo(float).eps*max(abs(t),abs(float(tt[0])),abs(float(tt[-1])),np.finfo(float).tiny)
        if not tt[0]-tol<=t<=tt[-1]+tol:
            raise DomainError("requested physical time outside comparison history")
        other_index=int(np.argmin(abs(tt-t)))
    u=preview_field(left,name,index,scale_mode)
    v=preview_field(right,name,other_index,scale_mode)
    scale=[min(u["scale"][0],v["scale"][0]),max(u["scale"][1],v["scale"][1])]
    delta=None if u["time_s"] is None or v["time_s"] is None else v["time_s"]-u["time_s"]
    return {"left":u,"right":v,"common_scale":scale,"left_index":index,"right_index":other_index,
        "time_difference_s":delta,
            "method":"same physical quantity, nearest recorded physical time; separate native grids; no invented interpolation or pointwise difference"}

def sample_frozen(run,field,index,points_m,method="nearest"):
    """Bounded vectorized explicit sampling; out-of-support and masks remain undefined."""
    from .validation import finite
    if method!="nearest":
        raise DomainError("only explicit nearest-native sampling is supported")
    name,z,x,y,t,unit=field_slice(run,field,index)
    spec=view_spec(run,field)
    p=finite(points_m,"sample points")
    dims=1 if y is None else 2
    if p.ndim!=2 or p.shape[1]!=dims or len(p)>200000:
        raise DomainError("sample coordinates must be an n-by-spatial-dimension array (maximum 200000)")
    def nearest(axis,values):
        i=np.clip(np.searchsorted(axis,values),0,len(axis)-1)
        j=np.maximum(i-1,0)
        return np.where(abs(axis[j]-values)<=abs(axis[i]-values),j,i)
    good=(p[:,0]>=x[0])&(p[:,0]<=x[-1])
    ix=nearest(x,p[:,0])
    if y is None:
        raw=z[ix]
        native=x[ix,None]
    else:
        good&=(p[:,1]>=y[0])&(p[:,1]<=y[-1])
        iy=nearest(y,p[:,1])
        raw=z[ix,iy]
        native=np.column_stack((x[ix],y[iy]))
    valid=good&np.isfinite(raw)
    values=np.where(valid,raw,np.nan)
    native=np.where(good[:,None],native,np.nan)
    return {"field":name,"unit":unit,"values":values,"valid":valid,"requested_m":p,"native_m":native,
        "time_s":t,
            "reason":np.where(~good,"outside_support",np.where(valid,"OK","masked")),
                "method":"explicit nearest sample","value_kind":spec["kind"]}
