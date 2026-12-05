"""Local-only HTTP studio. Static assets are included in the wheel."""
from pathlib import Path
from importlib.resources import files
from contextlib import asynccontextmanager
import secrets,uuid,hmac,math,threading
import numpy as np
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,JSONResponse,HTMLResponse,Response
from pydantic import ValidationError
from .models import Project,Timeline
from .workspace import load_project,save_project,load_run
from .sdk import validate,capabilities,sweep,boundary_sensitivity,refinement_study,prescribed_force,dispersion_study
from .gallery import list_examples,example,additional_examples,additional_example
from .worker import Jobs
from .study_jobs import StudyJobs
from .video_jobs import VideoJobs
from .figure import field_slice,probe,scale_for,make_figure,PRESETS
from .views import available_views,preview_field,compare_fields,probe_history,sample_frozen
from .export import export
from .series import diagnostic_series
from .contracts import schema,SCHEMAS
from .exchange import exchange,exchange_capabilities,negotiate_exchange,validate_exchange
from .validation import DomainError,ResourceLimit

def _uuid(s):
    try:
        if str(uuid.UUID(s))!=s:
            raise ValueError()
    except (ValueError,TypeError,AttributeError):
        raise HTTPException(404,"unknown ID")
    return s
def _json_array(a):
    if a.ndim==1:
        return [float(v) if np.isfinite(v) else None for v in a]
    return [_json_array(v) for v in a]

def create_app(workspace=".",port=8772):
    root=Path(workspace).resolve()
    root.mkdir(parents=True,exist_ok=True)
    projects=root/"projects"
    projects.mkdir(exist_ok=True)
    if projects.is_symlink() or (root/".jobs").is_symlink():
        raise DomainError("unsafe workspace subdirectory")
    jobs=Jobs(root)
    video_jobs=VideoJobs()
    studies=StudyJobs(root)
    study_lock=threading.Lock()
    token=secrets.token_urlsafe(32)
    origin=f"http://127.0.0.1:{port}"
    host=f"127.0.0.1:{port}"
    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.close()
        video_jobs.close()
        studies.close()
    app=FastAPI(title="AetherElectromagnetics",docs_url=None,redoc_url=None,openapi_url=None,
        lifespan=lifespan)
    @app.middleware("http")
    async def guard(request:Request,call_next):
        if request.headers.get("host")!=host:
            return JSONResponse({"error":"invalid host"},status_code=403)
        if request.method not in ("GET","HEAD"):
            if request.headers.get("origin")!=origin or not hmac.compare_digest(request.headers.get("x-aether-token",""),token):
                return JSONResponse({"error":"invalid local session or origin"},status_code=403)
            if request.headers.get("transfer-encoding"):
                return JSONResponse({"error":"chunked mutation bodies not admitted"},status_code=413)
            try:
                length=int(request.headers.get("content-length","0"))
            except ValueError:
                return JSONResponse({"error":"invalid length"},status_code=400)
            if length<0 or length>2*1024**2:
                return JSONResponse({"error":"request budget"},status_code=413)
            if len(await request.body())>2*1024**2:
                return JSONResponse({"error":"request budget"},status_code=413)
        response=await call_next(request)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Cache-Control"]="no-store"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        return response
    @app.exception_handler(DomainError)
    async def domain(request,exc):
        return JSONResponse({"error":str(exc)},status_code=413 if isinstance(exc,ResourceLimit) else 422)
    @app.exception_handler(ValidationError)
    async def invalid(request,exc):
        return JSONResponse({"error":"invalid project","issues":[{"path":".".join(map(str,e["loc"])),
            "message":e["msg"]} for e in exc.errors()]},status_code=422)
    @app.exception_handler(OSError)
    async def io(request,exc):
        return JSONResponse({"error":"local I/O failed"},status_code=409)
    def folder(pid):
        p=projects/_uuid(pid)
        if p.is_symlink() or p.resolve().parent!=projects.resolve():
            raise HTTPException(404,"unknown project")
        return p
    def get_project(pid):
        path=folder(pid)/"project.json"
        if not path.is_file() or path.is_symlink():
            raise HTTPException(404,"unknown project")
        return load_project(path)
    def find_run(rid):
        rid=_uuid(rid)
        for p in projects.iterdir():
            if p.is_dir() and not p.is_symlink():
                f=p/"runs"/rid/"run.json"
                if f.is_file() and f.resolve().is_relative_to(root) and not f.is_symlink():
                    return load_run(f)
        raise HTTPException(404,"unknown run")
    @app.get("/")
    def index():
        return HTMLResponse(files("aetherelectromagnetics").joinpath("assets/index.html").read_text(encoding="utf-8"))
    @app.get("/assets/{name}")
    def asset(name):
        types={"studio.js":"text/javascript","studio.css":"text/css"}
        if name not in types:
            raise HTTPException(404)
        return Response(files("aetherelectromagnetics").joinpath("assets",name).read_bytes(),
            media_type=types[name])
    @app.get("/api/v1/session")
    def session():
        return {"token":token}
    @app.get("/api/v1/capabilities")
    def caps():
        return capabilities()
    @app.get("/api/v1/schemas/{name}")
    def get_schema(name):
        return schema(name)
    @app.get("/api/v1/exchange-capabilities")
    def exchange_caps():
        return exchange_capabilities()
    @app.post("/api/v1/exchange-negotiate")
    def exchange_negotiate(data:dict):
        return negotiate_exchange(data)
    @app.post("/api/v1/exchange-validate")
    def exchange_validate(data:dict):
        return validate_exchange(data)
    @app.post("/api/v1/runs/{rid}/exchange")
    def exchange_run(rid,data:dict):
        return exchange(find_run(rid),data.get("kind"),data.get("field"),data.get("index"))
    @app.get("/api/v1/examples")
    def examples():
        return list_examples()
    @app.get("/api/v1/additional-examples")
    def extras():
        return additional_examples()
    @app.get("/api/v1/additional-examples/{name}")
    def extra(name):
        return additional_example(name).model_dump(mode="json")
    @app.get("/api/v1/examples/{name}")
    def template(name):
        return example(name).model_dump(mode="json")
    @app.get("/api/v1/projects")
    def list_projects():
        result=[]
        for p in projects.iterdir():
            if p.is_dir() and not p.is_symlink() and (p/"project.json").is_file():
                try:
                    v=get_project(p.name)
                    result.append({"id":str(v.project_id),"title":v.title,"revision":v.revision})
                except (ValueError,OSError,HTTPException):
                    continue
        return sorted(result,key=lambda p:p["title"])
    @app.post("/api/v1/projects")
    def create(data:dict):
        p=Project.model_validate(data)
        path=folder(str(p.project_id))/"project.json"
        if path.exists():
            raise HTTPException(409,"project exists")
        try:
            return save_project(p,path).model_dump(mode="json")
        except DomainError:
            raise HTTPException(409,"project conflict")
    @app.get("/api/v1/projects/{pid}")
    def read(pid):
        return get_project(pid).model_dump(mode="json")
    @app.put("/api/v1/projects/{pid}")
    def update(pid,data:dict):
        get_project(pid)
        p=Project.model_validate(data)
        if str(p.project_id)!=pid:
            raise HTTPException(409,"identity mismatch")
        try:
            return save_project(p,folder(pid)/"project.json",
                expected_revision=p.revision).model_dump(mode="json")
        except DomainError:
            raise HTTPException(409,"stale revision")
    @app.post("/api/v1/projects/{pid}/validate")
    def check(pid,data:dict):
        _uuid(pid)
        return validate(data)
    @app.post("/api/v1/projects/{pid}/runs",status_code=202)
    def start(pid):
        p=folder(pid)
        if (p/"runs").is_symlink():
            raise DomainError("unsafe run directory")
        with study_lock:
            if studies.active():
                raise ResourceLimit("a scientific batch is active")
            return jobs.start(get_project(pid),p)
    @app.get("/api/v1/jobs/{jid}")
    def job(jid):
        try:
            return jobs.get(_uuid(jid))
        except KeyError:
            raise HTTPException(404,"unknown job")
    @app.post("/api/v1/jobs/{jid}/cancel")
    def cancel(jid):
        try:
            return jobs.cancel(_uuid(jid))
        except KeyError:
            raise HTTPException(404,"unknown job")
    @app.post("/api/v1/runs/{jid}/cancel")
    def cancel_alias(jid):
        return cancel(jid)
    @app.get("/api/v1/projects/{pid}/runs")
    def runs(pid):
        get_project(pid)
        directory=folder(pid)/"runs"
        if not directory.exists():
            return []
        result=[]
        for p in directory.iterdir():
            if (p/"run.json").is_file() and not p.is_symlink():
                try:
                    r=load_run(p/"run.json")
                    result.append({"id":r.run_id,"status":r.status,"revision":r.manifest["revision"]})
                except (ValueError,OSError):
                    continue
        return result
    @app.get("/api/v1/runs/{rid}")
    def run(rid):
        return find_run(rid).manifest
    @app.get("/api/v1/runs/{rid}/views")
    def views(rid):
        return available_views(find_run(rid))
    @app.get("/api/v1/runs/{rid}/fields/{field}")
    def field(rid,field,index:int=0,scale_mode:str="fixed"):
        return preview_field(find_run(rid),field,index,scale_mode)
    @app.get("/api/v1/runs/{rid}/compare")
    def compare(rid,other:str,field:str,index:int=0,scale_mode:str="fixed"):
        return compare_fields(find_run(rid),find_run(other),field,index,scale_mode)
    @app.get("/api/v1/runs/{rid}/probe")
    def sample(rid,field:str,index:int,x_m:float,y_m:float|None=None):
        return probe(find_run(rid),field,index,x_m,y_m)
    @app.post("/api/v1/runs/{rid}/sample-points")
    def sample_points(rid,data:dict):
        result=sample_frozen(find_run(rid),data.get("field"),data.get("index",0),data.get("points_m"),
            data.get("method","nearest"))
        from .export import _json_value
        return {k:_json_value(v) for k,v in result.items()}
    @app.post("/api/v1/runs/{rid}/force")
    def force(rid,data:dict):
        return prescribed_force(find_run(rid),data.get("charge_C"),data.get("velocity_m_s"),data.get("x_m"),
            data.get("y_m"))
    @app.get("/api/v1/runs/{rid}/times")
    def times(rid):
        a=find_run(rid).arrays
        return {"E":a.get("time_E_s",np.array([0])).tolist(),"H":a.get("time_H_s",np.array([0])).tolist()}
    @app.get("/api/v1/runs/{rid}/presentation")
    def presentation(rid):
        return load_project(find_run(rid).path.parent/"input.json").timeline.model_dump(mode="json")
    @app.get("/api/v1/runs/{rid}/diagnostic-series")
    def series(rid):
        return [{"id":k,"label":v["label"]} for k,v in diagnostic_series(find_run(rid)).items()]
    @app.get("/api/v1/runs/{rid}/diagnostic-series/{name}")
    def series_data(rid,name):
        data=diagnostic_series(find_run(rid))
        if name not in data:
            raise HTTPException(404,"unknown diagnostic series")
        return data[name]
    @app.get("/api/v1/runs/{rid}/history")
    def history(rid,field:str|None=None,x_m:float|None=None,y_m:float|None=None):
        r=find_run(rid)
        a=r.arrays
        if "diagnostic_time_s" not in a:
            return {"time_s":[],"series":[]}
        if field and x_m is not None:
            return probe_history(r,field,x_m,y_m)
        series=[]
        for prefix,label in (("modified_energy_","Modified energy"),("source_work_","Source work"),("joule_",
            "Joule loss")):
            key=next((k for k in a if k.startswith(prefix) and a[k].ndim==1 and k!="joule_density_J_m3"),None)
            if key:
                series.append({"label":label,"unit":r.manifest["fields"][key]["unit"],
                    "values":_json_array(a[key])})
        return {"time_s":a["diagnostic_time_s"].tolist(),"series":series}
    def start_batch(pid,kind,data):
        with study_lock:
            if jobs.active() or studies.active():
                raise ResourceLimit("another scientific job is active")
            return studies.start(get_project(pid),kind,data,folder(pid))
    def wait_batch(j):
        result=studies.wait(j["id"])
        if result["status"]!="OK":
            raise HTTPException(413 if result["status"]=="RESOURCE_LIMIT" else 422,
                result["error"] or result["status"])
        return result["result"]
    @app.post("/api/v1/projects/{pid}/sweep")
    def sweep_project(pid,data:dict):
        return wait_batch(start_batch(pid,"sweep",data))
    @app.post("/api/v1/projects/{pid}/study")
    def study(pid,data:dict):
        return wait_batch(start_batch(pid,data.get("kind"),data))
    @app.post("/api/v1/projects/{pid}/batch",status_code=202)
    def batch(pid,data:dict):
        return start_batch(pid,data.get("kind"),data)
    @app.get("/api/v1/batches/{jid}")
    def batch_status(jid):
        try:
            return studies.get(_uuid(jid))
        except KeyError:
            raise HTTPException(404,"unknown batch")
    @app.post("/api/v1/batches/{jid}/cancel")
    def batch_cancel(jid):
        try:
            return studies.cancel(_uuid(jid))
        except KeyError:
            raise HTTPException(404,"unknown batch")
    @app.post("/api/v1/runs/{rid}/exports")
    def make_export(rid,data:dict):
        r=find_run(rid)
        fmt=data.get("format")
        if fmt not in ("png","svg","npz","json","csv"):
            raise HTTPException(422,"unknown format")
        directory=r.path.parent.parent.parent/"figures"
        directory.mkdir(exist_ok=True)
        if directory.is_symlink():
            raise DomainError("unsafe figure directory")
        eid=str(uuid.uuid4())
        p=directory/(eid+"."+fmt)
        if fmt in ("png","svg"):
            make_figure(r,data.get("preset",PRESETS[0]),p,index=data.get("index",0),field=data.get("field"),
                theme=data.get("theme","scientific_light"),scale=data.get("scale"),
                transparent=data.get("transparent",False),pixels=tuple(data.get("pixels",[1280,720])),
                dpi=data.get("dpi",100),publication=data.get("publication"))
        else:
            export(r,fmt,p)
        url=f"/api/v1/exports/{r.manifest['project_id']}/{eid}/{fmt}"
        return {"url":url,"manifest_url":url+"/manifest"}
    @app.get("/api/v1/exports/{pid}/{eid}/{fmt}/manifest")
    def download_manifest(pid,eid,fmt):
        if fmt not in ("png","svg","npz","json","csv"):
            raise HTTPException(404)
        suffix=".json" if fmt in ("png","svg") else ".manifest.json"
        p=folder(pid)/"figures"/(_uuid(eid)+"."+fmt+suffix)
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            raise HTTPException(404)
        return FileResponse(p,filename="aetherem-"+eid+"."+fmt+suffix)
    @app.get("/api/v1/exports/{pid}/{eid}/{fmt}")
    def download(pid,eid,fmt):
        if fmt not in ("png","svg","npz","json","csv"):
            raise HTTPException(404)
        p=folder(pid)/"figures"/(_uuid(eid)+"."+fmt)
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            raise HTTPException(404)
        return FileResponse(p,filename="aetherem-"+eid+"."+fmt)
    @app.post("/api/v1/runs/{rid}/video",status_code=202)
    def start_video(rid,data:dict):
        r=find_run(rid)
        defaults=load_project(r.path.parent/"input.json").timeline.model_dump()
        settings=Timeline.model_validate({**defaults,**{k:data[k] for k in ("fps","seconds") if k in data}})
        return video_jobs.start(r,data.get("field"),r.path.parent.parent.parent/"figures",settings.fps,
            settings.seconds,tuple(data.get("pixels",[1280,720])),data.get("publication"))
    @app.get("/api/v1/video-jobs/{eid}")
    def video_status(eid):
        try:
            return video_jobs.get(_uuid(eid))
        except KeyError:
            raise HTTPException(404,"unknown video job")
    @app.post("/api/v1/video-jobs/{eid}/cancel")
    def video_cancel(eid):
        try:
            return video_jobs.cancel(_uuid(eid))
        except KeyError:
            raise HTTPException(404,"unknown video job")
    @app.get("/api/v1/videos/{pid}/{eid}/{kind}")
    def download_video(pid,eid,kind):
        if kind not in ("video","manifest"):
            raise HTTPException(404)
        directory=folder(pid)/"figures"/_uuid(eid)
        p=directory/("video.mp4" if kind=="video" else "frames/manifest.json")
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):
            raise HTTPException(404)
        return FileResponse(p,filename=p.name)
    return app
