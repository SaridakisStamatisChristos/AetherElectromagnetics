"""CPU publication compiler reading only frozen native data."""
from pathlib import Path
import math
import numpy as np
from .workspace import Run,load_run,load_project,atomic_json,file_hash
from .validation import DomainError

PRESETS=("potential-and-flux","magnetic-comparison","propagation-and-energy","cavity-convergence")
THEMES=("scientific_light","scientific_dark","textbook_monochrome","presentation")

def _run(run):return run if isinstance(run,Run) else load_run(run)

def _field(run):
    a=run.arrays
    for name in ("phi_V","A_z_T_m","E_z_V_m","E_y_V_m","B_T","E_V_m","H_A_m"):
        if name in a:return name
    raise DomainError("no plottable fields")

def field_slice(run,name=None,index=0):
    run=_run(run);a=run.arrays;name=name or _field(run)
    if name not in a:raise DomainError("unknown field")
    meta=run.manifest["fields"][name];z=a[name];axes=list(meta["axes"]);time=None
    if axes and axes[0]=="time" and z.ndim>=2:
        if not isinstance(index,int) or not 0<=index<len(z):raise DomainError("frame index")
        z=z[index];axes=axes[1:]
        tkey="time_H_s" if name.startswith("H_") else "time_E_s"
        time=float(a[tkey][index])
    if axes and axes[-1]=="component":
        z=np.linalg.norm(z,axis=-1);axes=axes[:-1]
    if z.ndim not in (1,2):raise DomainError("field cannot be shown in this view")
    if (name.startswith(("E_y_","E_z_","H_x_","H_y_","H_z_")) or name=="joule_density_J_m3") and "x_E_m" in a:
        x=a["x_H_m"] if name=="H_z_A_m" else a["x_Hy_m"] if name=="H_y_A_m" and "x_Hy_m" in a else a["x_E_m"]
        y=a["y_Hx_m"] if name=="H_x_A_m" else a.get("y_E_m")
    else:
        x=a.get("x_m");y=a.get("y_m")
        if x is None:raise DomainError("missing physical coordinates")
        if z.ndim==2 and len(x)!=z.shape[0]:
            dx=run.manifest["diagnostics"].get("dx_m")
            if dx is None:raise DomainError("missing x face placement")
            x=(x[:-1]+x[1:])/2 if meta["native_offsets"].get("x")=="internal face" else np.r_[x-dx/2,x[-1]+dx/2]
        if z.ndim==2 and y is not None and len(y)!=z.shape[1]:
            dy=run.manifest["diagnostics"].get("dy_m")
            if dy is None:raise DomainError("missing y face placement")
            y=(y[:-1]+y[1:])/2 if meta["native_offsets"].get("y")=="internal face" else np.r_[y-dy/2,y[-1]+dy/2]
    if len(x)!=z.shape[0] or z.ndim==2 and (y is None or len(y)!=z.shape[1]):raise DomainError("field/axis shape mismatch")
    return name,z,x,y,time,meta["unit"]

def probe(run,name,index,x_m,y_m=None):
    name,z,x,y,time,unit=field_slice(run,name,index)
    if not np.isfinite(x_m) or y_m is not None and not np.isfinite(y_m):raise DomainError("nonfinite probe")
    if x_m<x[0] or x_m>x[-1] or z.ndim==2 and (y_m is None or y_m<y[0] or y_m>y[-1]):raise DomainError("probe outside support")
    i=int(np.argmin(abs(x-x_m)))
    j=int(np.argmin(abs(y-y_m))) if z.ndim==2 else None
    v=z[i] if j is None else z[i,j]
    result={"field":name,"value":float(v) if np.isfinite(v) else None,"valid":bool(np.isfinite(v)),
            "unit":unit,"requested_m":[x_m,y_m],"native_m":[float(x[i]),None if j is None else float(y[j])],
            "method":"explicit nearest native sample","time_s":time}
    r=_run(run)
    if r.manifest["fields"][name]["axes"][-1]=="component":
        vec=r.arrays[name][i] if j is None else r.arrays[name][i,j]
        result["components"]=[float(q) if np.isfinite(q) else None for q in vec]
        result["value_kind"]="vector magnitude"
    return result

def scale_for(run,name=None):
    run=_run(run);name=name or _field(run)
    a=run.arrays[name]
    if run.manifest["fields"][name]["axes"][-1]=="component":a=np.linalg.norm(a,axis=-1)
    finite=a[np.isfinite(a)]
    if not len(finite):return [-1,1]
    lo,hi=float(finite.min()),float(finite.max())
    if lo==hi:return [lo-max(abs(lo)*.01,1e-30),hi+max(abs(hi)*.01,1e-30)]
    if lo<0<hi:return [-max(-lo,hi),max(-lo,hi)]
    return [lo,hi]

def make_figure(run,preset,out,index=0,field=None,scale=None,theme="scientific_light",pixels=(1280,720),transparent=False,dpi=100):
    run=_run(run);out=Path(out)
    if preset not in PRESETS or theme not in THEMES:raise DomainError("unknown preset or theme")
    if out.suffix.lower() not in (".png",".svg"):raise DomainError("figure must be PNG or SVG")
    if out.exists():raise DomainError("figure already exists")
    if len(pixels)!=2 or any(not isinstance(n,int) or not 320<=n<=4096 for n in pixels):raise DomainError("figure size")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    name,z,x,y,t,unit=field_slice(run,field,index)
    lo,hi=scale_for(run,name) if scale is None else scale
    if not np.isfinite([lo,hi]).all() or lo>=hi:raise DomainError("invalid common scale")
    cmap=("gray" if theme=="textbook_monochrome" else "RdBu_r" if lo<0<hi else "cividis")
    cm=matplotlib.colormaps[cmap].copy();cm.set_bad("#999999")
    style="dark_background" if theme=="scientific_dark" else "default"
    with plt.style.context(style),matplotlib.rc_context({"svg.fonttype":"none","font.size":11}):
        fig,(ax,diagnostic)=plt.subplots(1,2,figsize=(pixels[0]/dpi,pixels[1]/dpi),dpi=dpi,
                                       gridspec_kw={"width_ratios":[2.3,1]},layout="constrained")
        try:
            if z.ndim==2:
                image=ax.pcolormesh(x,y,np.ma.masked_invalid(z.T),shading="nearest",cmap=cm,norm=Normalize(lo,hi))
                ax.set_aspect("equal");ax.set_ylabel("y [m]")
                fig.colorbar(image,ax=ax,label=f"{name} [{unit}]")
                valid=np.isfinite(z)
                if valid.any() and valid.sum()>4 and np.ptp(z[valid])>0 and min(z.shape)>=3:
                    ax.contour(x,y,np.ma.masked_invalid(z.T),levels=8,linewidths=.5,colors="black",alpha=.4)
                p=load_project(run.path.parent/"input.json")
                from matplotlib.patches import Rectangle
                for region in getattr(p.model,"regions",()):
                    a,b,c,d=region.bounds_m
                    ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor="#ef8844",linewidth=1.5))
                    ax.text(a,b,region.material_id,fontsize=8)
                fields=run.arrays
                vx=vy=None
                if "E_x_V_m" in fields:vx,vy=fields["E_x_V_m"],fields["E_y_V_m"]
                elif "B_x_T" in fields:vx,vy=fields["B_x_T"],fields["B_y_T"]
                elif "E_V_m" in fields:vx,vy=fields["E_V_m"][...,0],fields["E_V_m"][...,1]
                elif "B_T" in fields:vx,vy=fields["B_T"][...,0],fields["B_T"][...,1]
                if vx is not None and vx.shape==z.shape:
                    step=max(1,max(z.shape)//18);sl=(slice(None,None,step),slice(None,None,step))
                    norm=np.hypot(vx,vy);safe=np.where(norm>0,norm,1)
                    ax.quiver(x[::step],y[::step],np.ma.masked_invalid((vx/safe)[sl].T),np.ma.masked_invalid((vy/safe)[sl].T),
                              color="#444444" if theme!="scientific_dark" else "#eeeeee",alpha=.75,scale=24)
            else:
                ax.plot(x,z,linewidth=1.7);ax.set_ylabel(f"{name} [{unit}]");ax.set_ylim(lo,hi)
            ax.set_xlabel("x [m]")
            ax.set_title(name+(f" • t = {t:.6g} s" if t is not None else ""))
            p=load_project(run.path.parent/"input.json")
            fig.suptitle(p.title+" | "+run.status,fontsize=15,fontweight="bold")
            a=run.arrays;ds=run.manifest["diagnostics"]
            energy=next((k for k in a if k.startswith("modified_energy_")),None)
            if preset=="magnetic-comparison" and "loop_axis_exact_T" in a:
                diagnostic.plot(a["loop_axis_z_m"],a["loop_axis_exact_T"],label="Analytic axis")
                diagnostic.plot(a["loop_axis_z_m"],a["loop_axis_numeric_T"],"--",label="Polygon quadrature")
                diagnostic.set_xlabel("Distance along axis [m]");diagnostic.set_ylabel("B along axis [T]");diagnostic.legend(fontsize=8);diagnostic.set_title("Independent axis comparison")
            elif preset=="cavity-convergence" and "mode_probe_reference_V_m" in a:
                diagnostic.plot(a["time_E_s"],a["mode_probe_reference_V_m"],label="Discrete eigenmode")
                diagnostic.plot(a["time_E_s"],a["mode_probe_actual_V_m"],"--",label="Yee probe")
                diagnostic.set_xlabel("Time [s]");diagnostic.set_ylabel("E [V/m]");diagnostic.legend(fontsize=8)
                diagnostic.set_title("Discrete mode comparison")
            elif energy:
                ts=a["diagnostic_time_s"];diagnostic.plot(ts,a[energy],label="Modified energy")
                for prefix,label in (("source_work_","Source work"),("joule_","Joule loss")):
                    key=next((k for k in a if k.startswith(prefix)),None)
                    if key:diagnostic.plot(ts,a[key],label=label)
                diagnostic.set_xlabel("Time [s]");diagnostic.set_ylabel(run.manifest["fields"][energy]["unit"])
                diagnostic.legend(fontsize=8);diagnostic.set_title("Discrete energy accounting")
            elif "residual" in a:
                r=a["residual"];im=diagnostic.pcolormesh(a["x_m"],a["y_m"],np.abs(r).T,shading="nearest",cmap="cividis")
                diagnostic.set_aspect("equal");diagnostic.set_xlabel("x [m]");diagnostic.set_ylabel("y [m]")
                fig.colorbar(im,ax=diagnostic,label=run.manifest["fields"]["residual"]["unit"])
                diagnostic.set_title("Absolute cell balance residual")
            else:
                diagnostic.axis("off")
                lines=[f"Valid samples: {int(np.isfinite(z).sum())}/{z.size}",f"Range: [{lo:.6g}, {hi:.6g}] {unit}"]
                for key in ("R","T","r","t","capacitance_F_m","energy_J_m","normalized_residual","global_balance"):
                    if key in ds and isinstance(ds[key],(int,float)):lines.append(f"{key}: {ds[key]:.6g}")
                diagnostic.text(.02,.95,"\n".join(lines),va="top",wrap=True)
            out.parent.mkdir(parents=True,exist_ok=True)
            fig.savefig(out,transparent=transparent,dpi=dpi)
        finally:plt.close(fig)
    sidecar={"schema_version":1,"run_id":run.run_id,"run_manifest_sha256":file_hash(run.path),"figure_sha256":file_hash(out),
             "field":name,"unit":unit,"native_index":index,"physical_time_s":t,"range":[lo,hi],"theme":theme,
             "pixels":list(pixels),"preset":preset,"arrows":"normalized direction; render-only subsampling",
             "mask":"nonfinite samples grey","clipped_count":int(np.sum((z<lo)|(z>hi)))}
    atomic_json(out.with_suffix(out.suffix+".json"),sidecar)
    return out
