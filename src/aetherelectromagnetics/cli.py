"""Machine-readable command line for the same project/solver services."""
import argparse,json,sys
from pathlib import Path
from pydantic import ValidationError
from .sdk import load_project,load_run,validate,solve,capabilities,sweep,boundary_sensitivity,refinement_study,dispersion_study
from .workspace import save_project,read_json
from .recovery import backup_project,restore_project,inspect_recovery,copy_project_schema,migrate_run
from .exchange import exchange,save_exchange,load_exchange,exchange_capabilities,negotiate_exchange,import_experiment
from .contracts import schema,write_schemas,SCHEMAS
from .gallery import list_examples,example,additional_examples,additional_example
from .figure import make_figure,PRESETS
from .export import export
from .video import frames,video
from .validation import DomainError,ResourceLimit

def parser():
    p=argparse.ArgumentParser(prog="aetherem")
    s=p.add_subparsers(dest="command",required=True)
    q=s.add_parser("doctor")
    q.add_argument("--json",action="store_true")
    q.add_argument("--workspace",default=".")
    q=s.add_parser("schema")
    q.add_argument("name",choices=[*SCHEMAS,"all"])
    q.add_argument("--out")
    q=s.add_parser("migrate-run")
    q.add_argument("run")
    q.add_argument("--workspace",required=True)
    q=s.add_parser("exchange-capabilities")
    q.add_argument("--peer")
    q=s.add_parser("import-experiment")
    q.add_argument("packet")
    q.add_argument("destination")
    q=s.add_parser("examples")
    q.add_argument("action",choices=["list"])
    q=s.add_parser("new")
    q.add_argument("directory")
    q.add_argument("--template",required=True)
    for name in ("validate","solve"):
        q=s.add_parser(name)
        q.add_argument("project")
        if name=="solve":
            q.add_argument("--workspace")
    q=s.add_parser("inspect")
    q.add_argument("run")
    q=s.add_parser("export")
    q.add_argument("run")
    q.add_argument("--format",choices=["npz","json","csv"],required=True)
    q.add_argument("--out",required=True)
    q=s.add_parser("plot")
    q.add_argument("run")
    q.add_argument("--preset",choices=PRESETS,default=PRESETS[0])
    q.add_argument("--out",required=True)
    q.add_argument("--field")
    q.add_argument("--index",type=int,default=0)
    q.add_argument("--publication")
    q.add_argument("--pixels",default="[1280,720]")
    q.add_argument("--theme",default="scientific_light")
    q.add_argument("--dpi",type=int,default=100)
    q.add_argument("--transparent",action="store_true")
    q=s.add_parser("sweep")
    q.add_argument("project")
    q.add_argument("--parameter",required=True)
    q.add_argument("--values",required=True)
    q.add_argument("--budget",type=int,default=16)
    q=s.add_parser("study")
    q.add_argument("project")
    q.add_argument("--kind",choices=["refinement","boundary","dispersion"],required=True)
    q.add_argument("--point",default="[0.65,0.5]")
    q=s.add_parser("frames")
    q.add_argument("run")
    q.add_argument("--out",required=True)
    q.add_argument("--fps",type=int)
    q.add_argument("--seconds",type=float)
    q.add_argument("--field")
    q.add_argument("--publication")
    q.add_argument("--pixels",default="[1280,720]")
    q=s.add_parser("video")
    q.add_argument("manifest")
    q.add_argument("--out",required=True)
    q=s.add_parser("backup")
    q.add_argument("project")
    q.add_argument("--out")
    q=s.add_parser("restore")
    q.add_argument("backup")
    q.add_argument("project")
    q.add_argument("--expected-revision",required=True,type=int)
    q=s.add_parser("recover")
    q.add_argument("workspace")
    q=s.add_parser("copy-project")
    q.add_argument("source")
    q.add_argument("destination")
    q=s.add_parser("exchange")
    q.add_argument("run")
    q.add_argument("--kind",required=True)
    q.add_argument("--field")
    q.add_argument("--index")
    q.add_argument("--out",required=True)
    q=s.add_parser("validate-exchange")
    q.add_argument("packet")
    q=s.add_parser("serve")
    q.add_argument("--workspace",default=".")
    q.add_argument("--host",default="127.0.0.1")
    q.add_argument("--port",type=int,default=8772)
    return p

def main(argv=None):
    a=parser().parse_args(argv)
    try:
        c=a.command
        code=0
        if c=="doctor":
            result=capabilities(a.workspace)
        elif c=="schema":
            if a.name=="all":
                if not a.out:
                    raise DomainError("schema all requires --out directory")
                result={"paths":write_schemas(a.out)}
            else:
                result=schema(a.name)
        elif c=="migrate-run":
            result={"run":str(migrate_run(a.run,a.workspace).path)}
        elif c=="exchange-capabilities":
            result=negotiate_exchange(json.loads(Path(a.peer).read_text(encoding="utf-8"))) if a.peer else exchange_capabilities()
        elif c=="import-experiment":
            result=import_experiment(load_exchange(a.packet),a.destination).model_dump(mode="json")
        elif c=="examples":
            result=list_examples()
        elif c=="new":
            path=Path(a.directory)/"project.json"
            p=save_project((additional_example(a.template) if a.template in additional_examples() else example(a.template)),path)
            result={"path":str(path),"project_id":str(p.project_id)}
        elif c=="validate":
            result=validate(load_project(a.project))
            code=0 if result["status"]=="OK" else 5 if result["status"]=="RESOURCE_LIMIT" else 2
        elif c=="solve":
            r=solve(load_project(a.project),a.workspace or Path(a.project).parent)
            result={"run":str(r.path),"status":r.status}
            code={"OK":0,"DOMAIN_ERROR":2,"UNSUPPORTED":3,"NUMERIC_FAILURE":4,"NONCONVERGED":4,
                "RESOURCE_LIMIT":5,"CANCELLED":5}.get(r.status,4)
        elif c=="inspect":
            result=load_run(a.run).manifest
        elif c=="export":
            result={"path":str(export(a.run,a.format,a.out))}
        elif c=="plot":
            result={"path":str(make_figure(a.run,a.preset,a.out,index=a.index,field=a.field,
                publication=read_json(a.publication) if a.publication else None,
                pixels=tuple(json.loads(a.pixels)),theme=a.theme,dpi=a.dpi,transparent=a.transparent))}
        elif c=="sweep":
            result=sweep(load_project(a.project),a.parameter,json.loads(a.values),a.budget,
                Path(a.project).parent)
        elif c=="study":
            p=load_project(a.project)
            workspace=Path(a.project).parent
            result={"cases":refinement_study(p,
                workspace=workspace)} if a.kind=="refinement" else dispersion_study(p,
                workspace=workspace) if a.kind=="dispersion" else boundary_sensitivity(p,json.loads(a.point),
                workspace=workspace)
        elif c=="frames":
            run=load_run(a.run)
            timeline=load_project(run.path.parent/"input.json").timeline
            result={"manifest":str(frames(run,a.out,a.fps if a.fps is not None else timeline.fps,
                a.seconds if a.seconds is not None else timeline.seconds,field=a.field,
                publication=read_json(a.publication) if a.publication else None,
                pixels=tuple(json.loads(a.pixels))))}
        elif c=="video":
            result={"path":str(video(a.manifest,a.out))}
        elif c=="backup":
            result={"path":str(backup_project(a.project,a.out))}
        elif c=="restore":
            result=restore_project(a.backup,a.project,a.expected_revision).model_dump(mode="json")
        elif c=="recover":
            result=inspect_recovery(a.workspace)
        elif c=="copy-project":
            result={"path":str(copy_project_schema(a.source,a.destination))}
        elif c=="exchange":
            result={"path":str(save_exchange(exchange(a.run,a.kind,a.field,
                json.loads(a.index) if a.index else None),a.out))}
        elif c=="validate-exchange":
            result=load_exchange(a.packet)
        elif c=="serve":
            if a.host!="127.0.0.1":
                raise DomainError("only loopback binding supported")
            import uvicorn
            from .studio import create_app
            uvicorn.run(create_app(a.workspace,a.port),host=a.host,port=a.port)
            return 0
        print(json.dumps(result,ensure_ascii=True,allow_nan=False))
        return code
    except NotImplementedError as e:
        code=3
        message=str(e)
    except ResourceLimit as e:
        code=5
        message=str(e)
    except (ValidationError,DomainError,ValueError) as e:
        code=2
        message=str(e)
    except OSError as e:
        code=6
        message=str(e)
    except (ArithmeticError,RuntimeError) as e:
        code=4
        message=str(e)
    print(json.dumps({"status":"ERROR","exit_code":code,"message":message}),file=sys.stderr)
    return code

if __name__=="__main__":
    raise SystemExit(main())
