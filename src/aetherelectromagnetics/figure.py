"""CPU publication compiler reading only frozen native data."""
from pathlib import Path
import math,os,tempfile,re,threading,functools
import xml.etree.ElementTree as ET
from .publication import Publication
from .series import diagnostic_series
from .views import probe_history
from time import perf_counter
import numpy as np
from .workspace import Run,load_run,load_project,atomic_json,file_hash
from .validation import DomainError

PRESETS=("potential-and-flux","magnetic-comparison","propagation-and-energy","cavity-convergence")
THEMES=("scientific_light","scientific_dark","textbook_monochrome","presentation")

from .views import as_run as _run,default_field as _field,field_slice,probe,scale_for,view_spec,geometry

_FIGURE_LOCK=threading.RLock()

def _serialized(fn):
    @functools.wraps(fn)
    def wrapped(*args,**kwargs):
        with _FIGURE_LOCK:
            return fn(*args,**kwargs)
    return wrapped

def validate_svg(path):
    # Matplotlib's standard SVG doctype references a network DTD. It is not
    # needed to render SVG, so remove it and validate all actual references.
    data=Path(path).read_text(encoding="utf-8")
    data=re.sub(r'<!DOCTYPE svg PUBLIC[^>]*>\s*','',data,count=1)
    if "<!DOCTYPE" in data or "<!ENTITY" in data:
        raise DomainError("unsafe SVG document type")
    root=ET.fromstring(data)
    for element in root.iter():
        if element.tag.rsplit("}",1)[-1].lower() in ("script","foreignobject"):
            raise DomainError("unsafe SVG element")
        for key,value in element.attrib.items():
            local=key.rsplit("}",1)[-1].lower()
            if local.startswith("on"):
                raise DomainError("unsafe SVG handler")
            if local=="href" and not value.startswith(("#","data:image/png;base64,")):
                raise DomainError("external SVG reference")
            if "url(" in value and any(not u.strip().startswith("#") for u in re.findall(r"url\((.*?)\)",
                value)):
                raise DomainError("external SVG style reference")
    Path(path).write_text(data,encoding="utf-8")

@_serialized
def make_figure(run,preset,out,index=0,field=None,scale=None,theme="scientific_light",pixels=(1280,720),
    transparent=False,dpi=100,profile=None,publication=None):
    """Render a configurable scientific plate from a validated frozen run."""
    start=perf_counter() if profile is not None else 0.
    run=_run(run)
    out=Path(out)
    options=Publication.model_validate(publication or {})
    if run.status!="OK":
        raise DomainError("publication requires successful frozen run")
    preset=preset.replace("_","-") if isinstance(preset,str) else preset
    if preset not in PRESETS or theme not in THEMES:
        raise DomainError("unknown preset or theme")
    if out.suffix.lower() not in (".png",".svg"):
        raise DomainError("figure must be PNG or SVG")
    if out.exists() or out.with_suffix(out.suffix+".json").exists():
        raise DomainError("figure already exists")
    if not isinstance(dpi,int) or not 50<=dpi<=600:
        raise DomainError("invalid dpi")
    if len(pixels)!=2 or any(not isinstance(n,int) or not 320<=n<=4096 for n in pixels):
        raise DomainError("figure size")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import Normalize
    name,z,x,y,t,unit=field_slice(run,field,index)
    spec=view_spec(run,name)
    lo,hi=scale_for(run,name,index) if scale is None else scale
    geo=geometry(run,x,y)
    if not np.isfinite([lo,hi]).all() or lo>=hi:
        raise DomainError("invalid common scale")
    cmap=("gray" if theme=="textbook_monochrome" else "RdBu_r" if lo<0<hi else "cividis")
    cm=matplotlib.colormaps[cmap].copy()
    cm.set_bad("#999999")
    style="dark_background" if theme=="scientific_dark" else "default"
    if profile is not None:
        profile["data_view_s"]=perf_counter()-start
        start=perf_counter()
    with plt.style.context(style),matplotlib.rc_context({"svg.fonttype":"none","font.size":11,
        "text.parse_math":False}):
        fig=plt.figure(figsize=(pixels[0]/dpi,pixels[1]/dpi),dpi=dpi,layout="constrained")
        table=None
        if options.layout=="field-only":
            ax=fig.add_subplot(111)
            diagnostic=None
        elif options.layout=="stacked":
            ax,diagnostic=fig.subplots(2,1,gridspec_kw={"height_ratios":[2,1]})
        elif options.layout=="scientific-plate":
            grid=fig.add_gridspec(2,2,width_ratios=[2.0,1.3],height_ratios=[1.2,1])
            ax=fig.add_subplot(grid[:,0])
            diagnostic=fig.add_subplot(grid[0,1])
            table=fig.add_subplot(grid[1,1])
        else:
            ax,diagnostic=fig.subplots(1,2,gridspec_kw={"width_ratios":[2.3,1]})
        try:
            if z.ndim==2:
                image=ax.pcolormesh(x,y,np.ma.masked_invalid(z.T),shading="nearest",cmap=cm,norm=Normalize(lo,
                    hi))
                ax.set_aspect("equal")
                ax.set_ylabel("y [m]")
                fig.colorbar(image,ax=ax,label=f"{name} [{unit}]")
                valid=np.isfinite(z)
                if options.contours and valid.any() and valid.sum()>4 and np.ptp(z[valid])>0 and min(z.shape)>=3:
                    ax.contour(x,y,np.ma.masked_invalid(z.T),levels=8,linewidths=.5,colors="black",alpha=.4)
                p=load_project(run.path.parent/"input.json")
                from matplotlib.patches import Rectangle
                for region in geo["regions"] if options.geometry else ():
                    a,b,c,d=region["bounds_m"]
                    ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor="#ef8844",linewidth=1.5))
                    ax.text(a,b,region["material_id"],fontsize=8)
                for src in geo["sources"] if options.geometry else ():
                    if src["kind"]=="rectangle":
                        a,b,c,d=src["bounds_m"]
                        ax.add_patch(Rectangle((a,b),c-a,d-b,fill=False,edgecolor="#28a77c",linestyle="--",
                            linewidth=1.4))
                        ax.text(a,b,src["label"],fontsize=8)
                    elif len(src.get("position_m",[]))>=2:
                        a,b=src["position_m"][:2]
                        ax.scatter([a],[b],marker="+" if src["sign"]>=0 else "_",
                            c="#d34d55" if src["sign"]>=0 else "#2683ba",s=90,linewidths=2)
                        ax.annotate(src["label"]+(" (projected)" if src.get("projection") else ""),(a,b),
                            xytext=(4,4),textcoords="offset points",fontsize=8)
                for line in geo["fieldlines"] if options.geometry else ():
                    v=np.asarray(line)
                    ax.plot(v[:,0],v[:,1],color="#126e72",linewidth=.9,alpha=.85)
                left,right,bottom,top=geo["extent_m"]
                ax.set_xlim(left,right)
                ax.set_ylim(bottom,top)
                for boundary in geo["boundaries"] if options.geometry else ():
                    side=boundary["side"]
                    px,py=(left,(bottom+top)/2) if side=="xmin" else (right,
                        (bottom+top)/2) if side=="xmax" else ((left+right)/2,
                        bottom) if side=="ymin" else ((left+right)/2,top)
                    dx,dy,ha,va=(4,0,"left","center") if side=="xmin" else (-4,0,"right",
                        "center") if side=="xmax" else (0,4,"center","bottom") if side=="ymin" else (0,-4,
                        "center","top")
                    ax.annotate(boundary["label"],(px,py),xytext=(dx,dy),textcoords="offset points",ha=ha,
                        va=va,fontsize=8,bbox={"facecolor":"#f7f7f7","alpha":.8,"edgecolor":"none","pad":1},
                        color="#172b42",clip_on=True)
                fields=run.arrays
                vx=vy=None
                if "E_x_V_m" in fields:
                    vx,vy=fields["E_x_V_m"],fields["E_y_V_m"]
                elif "B_x_T" in fields:
                    vx,vy=fields["B_x_T"],fields["B_y_T"]
                elif "E_V_m" in fields:
                    vx,vy=fields["E_V_m"][...,0],fields["E_V_m"][...,1]
                elif "B_T" in fields:
                    vx,vy=fields["B_T"][...,0],fields["B_T"][...,1]
                if options.arrows and vx is not None and vx.shape==z.shape:
                    step=max(1,max(z.shape)//18)
                    sl=(slice(None,None,step),slice(None,None,step))
                    norm=np.hypot(vx,vy)
                    safe=np.where(norm>0,norm,1)
                    ax.quiver(x[::step],y[::step],np.ma.masked_invalid((vx/safe)[sl].T),
                        np.ma.masked_invalid((vy/safe)[sl].T),
                              color="#444444" if theme!="scientific_dark" else "#eeeeee",alpha=.75,scale=24)
            else:
                ax.plot(x,z,linewidth=1.7)
                ax.set_ylabel(f"{name} [{unit}]")
                ax.set_ylim(lo,hi)
            if options.probe_m is not None:
                sample=probe(run,name,index,*options.probe_m)
                px,py=sample["native_m"]
                if py is None:
                    ax.axvline(px,color="#cf8040",linestyle="--",linewidth=1)
                else:
                    ax.scatter([px],[py],marker="x",c="#cf8040",s=60)
            ax.set_xlabel("x [m]")
            ax.set_title(name+(f" • t = {t:.6g} s" if t is not None else "")+("\nApproximate physical collocation" if spec["kind"].startswith("approximate") else ""))
            p=load_project(run.path.parent/"input.json")
            fig.suptitle(p.title+" | "+run.status+("\n"+options.annotation if options.annotation else ""),
                fontsize=15,fontweight="bold",wrap=True)
            a=run.arrays
            ds=run.manifest["diagnostics"]
            energy=next((k for k in a if k.startswith("modified_energy_")),None)
            if diagnostic is not None:
                if options.diagnostic is not None or options.probe_m is not None and spec["time_axis"]:
                    if options.diagnostic=="probe" or options.diagnostic is None:
                        if options.probe_m is None:
                            raise DomainError("probe diagnostic requires coordinates")
                        series=probe_history(run,name,*options.probe_m)
                        label="Native sample history"
                    else:
                        series=diagnostic_series(run).get(options.diagnostic)
                        if series is None:
                            raise DomainError("diagnostic series unavailable for this run")
                        label=series["label"]
                    for item in series["series"]:
                        diagnostic.plot(series["time_s"],
                            np.array([np.nan if v is None else v for v in item["values"]]),
                            label=item["label"])
                    diagnostic.set_xlabel(series.get("x_unit","s"))
                    diagnostic.set_ylabel(series["series"][0]["unit"])
                    diagnostic.set_title(label)
                    diagnostic.legend(fontsize=8)
                elif preset=="magnetic-comparison" and "loop_axis_exact_T" in a:
                    diagnostic.plot(a["loop_axis_z_m"],a["loop_axis_exact_T"],label="Analytic axis")
                    diagnostic.plot(a["loop_axis_z_m"],a["loop_axis_numeric_T"],"--",
                        label="Polygon quadrature")
                    diagnostic.set_xlabel("Distance along axis [m]")
                    diagnostic.set_ylabel("B along axis [T]")
                    diagnostic.legend(fontsize=8)
                    diagnostic.set_title("Independent axis comparison")
                elif preset=="cavity-convergence" and "mode_probe_reference_V_m" in a:
                    diagnostic.plot(a["time_E_s"],a["mode_probe_reference_V_m"],label="Discrete eigenmode")
                    diagnostic.plot(a["time_E_s"],a["mode_probe_actual_V_m"],"--",label="Yee probe")
                    diagnostic.set_xlabel("Time [s]")
                    diagnostic.set_ylabel("E [V/m]")
                    diagnostic.legend(fontsize=8)
                    diagnostic.set_title("Discrete mode comparison")
                elif energy:
                    ts=a["diagnostic_time_s"]
                    diagnostic.plot(ts,a[energy],label="Modified energy")
                    for prefix,label in (("source_work_","Source work"),("joule_","Joule loss")):
                        key=next((k for k in a if k.startswith(prefix)),None)
                        if key:
                            diagnostic.plot(ts,a[key],label=label)
                    diagnostic.set_xlabel("Time [s]")
                    diagnostic.set_ylabel(run.manifest["fields"][energy]["unit"])
                    diagnostic.legend(fontsize=8)
                    diagnostic.set_title("Discrete energy accounting")
                elif "phi_error_V" in a or "A_z_error_T_m" in a:
                    key="phi_error_V" if "phi_error_V" in a else "A_z_error_T_m"
                    error=a[key]
                    im=diagnostic.pcolormesh(a["x_m"],a["y_m"],error.T,shading="nearest",cmap="RdBu_r")
                    diagnostic.set_aspect("equal")
                    diagnostic.set_xlabel("x [m]")
                    diagnostic.set_ylabel("y [m]")
                    fig.colorbar(im,ax=diagnostic,label=run.manifest["fields"][key]["unit"])
                    diagnostic.set_title("Manufactured reference error")
                elif "residual" in a:
                    r=a["residual"]
                    im=diagnostic.pcolormesh(a["x_m"],a["y_m"],np.abs(r).T,shading="nearest",cmap="cividis")
                    diagnostic.set_aspect("equal")
                    diagnostic.set_xlabel("x [m]")
                    diagnostic.set_ylabel("y [m]")
                    fig.colorbar(im,ax=diagnostic,label=run.manifest["fields"]["residual"]["unit"])
                    diagnostic.set_title("Absolute cell balance residual")
                else:
                    diagnostic.axis("off")
                    lines=[f"Valid samples: {int(np.isfinite(z).sum())}/{z.size}",
                        f"Range: [{lo:.6g}, {hi:.6g}] {unit}"]
                    for key in ("R","T","r","t","capacitance_F_m","energy_J_m","normalized_residual",
                        "global_balance"):
                        if key in ds and isinstance(ds[key],(int,float)):
                            lines.append(f"{key}: {ds[key]:.6g}")
                    diagnostic.text(.02,.95,"\n".join(lines),va="top",wrap=True)
            if table is not None:
                table.axis("off")
                table.set_title("Numerical evidence",loc="left",fontsize=11)
                keys=("normalized_residual","normalized_global_balance","manufactured_relative_l2",
                    "mode_probe_max_error_V_m","cfl_ratio","R","T","capacitance_F_m","energy_J_m")
                rows=[[k,f"{ds[k]:.5g}"] for k in keys if isinstance(ds.get(k),(float,int))]
                rows+= [["Valid samples",f"{int(np.isfinite(z).sum())}/{z.size}"],["Run",run.run_id[:12]],
                    ["Data SHA-256",run.manifest["artifacts"]["fields.npz"][:12]]]
                tab=table.table(cellText=rows,colLabels=["Metric","Value"],loc="center",cellLoc="left",
                    colWidths=[.65,.35])
                tab.auto_set_font_size(False)
                tab.set_fontsize(8)
                tab.scale(1,1.25)
            out.parent.mkdir(parents=True,exist_ok=True)
            if profile is not None:
                profile['figure_setup_s']=perf_counter()-start
                start=perf_counter()
            with tempfile.TemporaryDirectory(prefix=".figure-",dir=out.parent) as tmp:
                target=Path(tmp)/out.name
                fig.savefig(target,transparent=transparent,dpi=dpi)
                if out.suffix.lower()==".svg":
                    validate_svg(target)
                os.link(target,out)
            if profile is not None:
                profile['render_output_s']=perf_counter()-start
                start=perf_counter()
        finally:
            plt.close(fig)
    sidecar={"schema_version":1,"run_id":run.run_id,"run_manifest_sha256":file_hash(run.path),
        "figure_sha256":file_hash(out),
             "field":name,"unit":unit,"native_index":index,"physical_time_s":t,"range":[lo,hi],"theme":theme,
             "pixels":list(pixels),"preset":preset,"arrows":"normalized direction; render-only subsampling",
             "dpi":dpi,"font":"Matplotlib DejaVu Sans fallback","panel_layout":options.layout,
                 "publication":options.model_dump(mode="json"),
             "extent_m":geo["extent_m"],"value_kind":spec["kind"],
                 "interpolation":"none for native values; contours are display geometry",
             "data_sha256":run.manifest["artifacts"]["fields.npz"],"transparent":transparent,
             "mask":"nonfinite samples grey","clipped_count":int(np.sum((z<lo)|(z>hi)))}
    side=out.with_suffix(out.suffix+".json")
    try:
        with tempfile.TemporaryDirectory(prefix=".figure-meta-",dir=out.parent) as tmp:
            staged=Path(tmp)/side.name
            atomic_json(staged,sidecar)
            os.link(staged,side)
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    if profile is not None:
        profile['manifest_s']=perf_counter()-start
    return out
