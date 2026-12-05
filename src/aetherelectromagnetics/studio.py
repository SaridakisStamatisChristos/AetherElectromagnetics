"""Local-only HTTP studio. Static assets are included in the wheel."""
from pathlib import Path
from importlib.resources import files
from contextlib import asynccontextmanager
import secrets,uuid,hmac,math
import numpy as np
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,JSONResponse,HTMLResponse,Response
from pydantic import ValidationError
from .models import Project
from .workspace import load_project,save_project,load_run
from .sdk import validate,capabilities,sweep
from .gallery import list_examples,example
from .worker import Jobs
from .figure import field_slice,probe,scale_for,make_figure,PRESETS
from .export import export
from .validation import DomainError,ResourceLimit

def _uuid(s):
    try:
        if str(uuid.UUID(s))!=s:raise ValueError()
    except (ValueError,TypeError,AttributeError):raise HTTPException(404,"unknown ID")
    return s
def _json_array(a):
    if a.ndim==1:return [float(v) if np.isfinite(v) else None for v in a]
    return [_json_array(v) for v in a]

def create_app(workspace=".",port=8772):
    root=Path(workspace).resolve();root.mkdir(parents=True,exist_ok=True)
    projects=root/"projects";projects.mkdir(exist_ok=True)
    jobs=Jobs(root);token=secrets.token_urlsafe(32)
    origin=f"http://127.0.0.1:{port}";host=f"127.0.0.1:{port}"
    @asynccontextmanager
    async def lifespan(app):
        yield
        jobs.close()
    app=FastAPI(title="AetherElectromagnetics",docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    @app.middleware("http")
    async def guard(request:Request,call_next):
        if request.headers.get("host")!=host:return JSONResponse({"error":"invalid host"},status_code=403)
        if request.method not in ("GET","HEAD"):
            if request.headers.get("origin")!=origin or not hmac.compare_digest(request.headers.get("x-aether-token",""),token):
                return JSONResponse({"error":"invalid local session or origin"},status_code=403)
            try:length=int(request.headers.get("content-length","0"))
            except ValueError:return JSONResponse({"error":"invalid length"},status_code=400)
            if length<0 or length>2*1024**2:return JSONResponse({"error":"request budget"},status_code=413)
            if len(await request.body())>2*1024**2:return JSONResponse({"error":"request budget"},status_code=413)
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
        return JSONResponse({"error":"invalid project","issues":[{"path":".".join(map(str,e["loc"])),"message":e["msg"]} for e in exc.errors()]},status_code=422)
    @app.exception_handler(OSError)
    async def io(request,exc):return JSONResponse({"error":"local I/O failed"},status_code=409)
    def folder(pid):
        p=projects/_uuid(pid)
        if p.is_symlink() or p.resolve().parent!=projects.resolve():raise HTTPException(404,"unknown project")
        return p
    def get_project(pid):
        path=folder(pid)/"project.json"
        if not path.is_file() or path.is_symlink():raise HTTPException(404,"unknown project")
        return load_project(path)
    def find_run(rid):
        rid=_uuid(rid)
        for p in projects.iterdir():
            if p.is_dir() and not p.is_symlink():
                f=p/"runs"/rid/"run.json"
                if f.is_file() and f.resolve().is_relative_to(root) and not f.is_symlink():return load_run(f)
        raise HTTPException(404,"unknown run")
    @app.get("/")
    def index():return HTMLResponse(files("aetherelectromagnetics").joinpath("assets/index.html").read_text(encoding="utf-8"))
    @app.get("/assets/{name}")
    def asset(name):
        types={"studio.js":"text/javascript","studio.css":"text/css"}
        if name not in types:raise HTTPException(404)
        return Response(files("aetherelectromagnetics").joinpath("assets",name).read_bytes(),media_type=types[name])
    @app.get("/api/v1/session")
    def session():return {"token":token}
    @app.get("/api/v1/capabilities")
    def caps():return capabilities()
    @app.get("/api/v1/examples")
    def examples():return list_examples()
    @app.get("/api/v1/examples/{name}")
    def template(name):return example(name).model_dump(mode="json")
    @app.get("/api/v1/projects")
    def list_projects():
        result=[]
        for p in projects.iterdir():
            if p.is_dir() and not p.is_symlink() and (p/"project.json").is_file():
                try:
                    v=get_project(p.name);result.append({"id":str(v.project_id),"title":v.title,"revision":v.revision})
                except (ValueError,OSError,HTTPException):continue
        return sorted(result,key=lambda p:p["title"])
    @app.post("/api/v1/projects")
    def create(data:dict):
        p=Project.model_validate(data);path=folder(str(p.project_id))/"project.json"
        if path.exists():raise HTTPException(409,"project exists")
        try:return save_project(p,path).model_dump(mode="json")
        except DomainError:raise HTTPException(409,"project conflict")
    @app.get("/api/v1/projects/{pid}")
    def read(pid):return get_project(pid).model_dump(mode="json")
    @app.put("/api/v1/projects/{pid}")
    def update(pid,data:dict):
        get_project(pid);p=Project.model_validate(data)
        if str(p.project_id)!=pid:raise HTTPException(409,"identity mismatch")
        try:return save_project(p,folder(pid)/"project.json",expected_revision=p.revision).model_dump(mode="json")
        except DomainError:raise HTTPException(409,"stale revision")
    @app.post("/api/v1/projects/{pid}/validate")
    def check(pid,data:dict):
        _uuid(pid)
        return validate(data)
    @app.post("/api/v1/projects/{pid}/runs",status_code=202)
    def start(pid):return jobs.start(get_project(pid),folder(pid))
    @app.get("/api/v1/jobs/{jid}")
    def job(jid):
        try:return jobs.get(_uuid(jid))
        except KeyError:raise HTTPException(404,"unknown job")
    @app.post("/api/v1/jobs/{jid}/cancel")
    def cancel(jid):
        try:return jobs.cancel(_uuid(jid))
        except KeyError:raise HTTPException(404,"unknown job")
    @app.post("/api/v1/runs/{jid}/cancel")
    def cancel_alias(jid):return cancel(jid)
    @app.get("/api/v1/projects/{pid}/runs")
    def runs(pid):
        get_project(pid);directory=folder(pid)/"runs"
        if not directory.exists():return []
        result=[]
        for p in directory.iterdir():
            if (p/"run.json").is_file() and not p.is_symlink():
                try:
                    r=load_run(p/"run.json");result.append({"id":r.run_id,"status":r.status,"revision":r.manifest["revision"]})
                except (ValueError,OSError):continue
        return result
    @app.get("/api/v1/runs/{rid}")
    def run(rid):return find_run(rid).manifest
    @app.get("/api/v1/runs/{rid}/fields/{field}")
    def field(rid,field,index:int=0):
        r=find_run(rid);name,z,x,y,t,unit=field_slice(r,field,index)
        sx=max(1,math.ceil(len(x)/128));sy=max(1,math.ceil(len(y)/128)) if z.ndim==2 else 1
        data=z[::sx,::sy] if z.ndim==2 else z[::sx]
        return {"field":name,"values":_json_array(data),"x_m":x[::sx].tolist(),
                "y_m":y[::sy].tolist() if z.ndim==2 else None,"time_s":t,"unit":unit,
                "scale":scale_for(r,field),"render_stride":[sx,sy],"native_shape":list(z.shape)}
    @app.get("/api/v1/runs/{rid}/probe")
    def sample(rid,field:str,index:int,x_m:float,y_m:float|None=None):return probe(find_run(rid),field,index,x_m,y_m)
    @app.get("/api/v1/runs/{rid}/times")
    def times(rid):
        a=find_run(rid).arrays
        return {"E":a.get("time_E_s",np.array([0])).tolist(),"H":a.get("time_H_s",np.array([0])).tolist()}
    @app.post("/api/v1/projects/{pid}/sweep")
    def sweep_project(pid,data:dict):
        return sweep(get_project(pid),data["parameter"],data["values"],min(data.get("budget",8),8),folder(pid))
    @app.post("/api/v1/runs/{rid}/exports")
    def make_export(rid,data:dict):
        r=find_run(rid);fmt=data.get("format")
        if fmt not in ("png","svg","npz","json","csv"):raise HTTPException(422,"unknown format")
        directory=r.path.parent.parent.parent/"figures";directory.mkdir(exist_ok=True)
        eid=str(uuid.uuid4());p=directory/(eid+"."+fmt)
        if fmt in ("png","svg"):make_figure(r,data.get("preset",PRESETS[0]),p,index=data.get("index",0),field=data.get("field"))
        else:export(r,fmt,p)
        return {"url":f"/api/v1/exports/{r.manifest['project_id']}/{eid}/{fmt}"}
    @app.get("/api/v1/exports/{pid}/{eid}/{fmt}")
    def download(pid,eid,fmt):
        if fmt not in ("png","svg","npz","json","csv"):raise HTTPException(404)
        p=folder(pid)/"figures"/(_uuid(eid)+"."+fmt)
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root):raise HTTPException(404)
        return FileResponse(p,filename="aetherem-"+eid+"."+fmt)
    return app
