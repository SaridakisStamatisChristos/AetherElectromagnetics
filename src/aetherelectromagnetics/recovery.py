"""Copy-on-write project recovery. Inspection never deletes a file.

Schema 1 is the only supported project schema. No undocumented legacy
transform is attempted. Backup restores are new revisions, never rollback
of revision identity or mutation of any immutable run.
"""
from pathlib import Path
from datetime import datetime,timezone
import uuid
from .workspace import load_project,save_project,atomic_json,read_json,file_hash,canonical,digest
from .validation import DomainError
from .models import Project

def backup_project(project_path,backup_dir=None):
    path=Path(project_path);p=load_project(path)
    directory=Path(backup_dir) if backup_dir else path.parent/"backups"
    directory.mkdir(parents=True,exist_ok=True)
    data=p.model_dump(mode="json")
    out=directory/(str(p.project_id)+"-r"+str(p.revision)+"-"+str(uuid.uuid4())+".json")
    record={"schema_version":1,"kind":"aether-project-backup","created_utc":datetime.now(timezone.utc).isoformat(),
            "raw_source_sha256":file_hash(path),"project_sha256":digest(canonical(data)),"project":data}
    atomic_json(out,record)
    return out

def restore_project(backup_path,project_path,expected_revision):
    record=read_json(backup_path)
    if not isinstance(record,dict) or record.get("schema_version")!=1 or record.get("kind")!="aether-project-backup":raise DomainError("invalid project backup")
    if "project" not in record or digest(canonical(record["project"]))!=record.get("project_sha256"):raise DomainError("backup semantic hash mismatch")
    p=Project.model_validate(record["project"])
    current=load_project(project_path)
    if p.project_id!=current.project_id:raise DomainError("backup identity mismatch")
    return save_project(p,project_path,expected_revision=expected_revision)

def copy_project_schema(source,destination):
    """Validated canonical copy; future/unknown versions rejected. No in-place migration."""
    dest=Path(destination)
    if dest.exists():raise DomainError("migration destination exists")
    p=load_project(source)
    save_project(p,dest)
    return dest

def inspect_recovery(workspace):
    root=Path(workspace)
    issues=[]
    # Enumerate only designated workspace directories, never follow symlinks.
    def inspect_directory(directory,scope):
        if not directory.is_dir() or directory.is_symlink():return
        for p in directory.iterdir():
            if p.name.startswith((".staging-",".video-")) or p.name.endswith(".lock") or scope=="jobs":
                issues.append({"path":str(p.relative_to(root)),"kind":"lock" if p.name.endswith(".lock") else "unpublished staging",
                               "action":"inspect manually; may belong to a live writer","symlink":p.is_symlink()})
    inspect_directory(root,"root")
    inspect_directory(root/"runs","runs")
    inspect_directory(root/".jobs","jobs")
    projects=root/"projects"
    if projects.is_dir() and not projects.is_symlink():
        for p in projects.iterdir():
            if p.is_dir() and not p.is_symlink():
                inspect_directory(p,"project");inspect_directory(p/"runs","runs");inspect_directory(p/"figures","figures")
    return {"workspace":str(root.resolve()),"issues":sorted(issues,key=lambda x:x["path"]),"mutated":False}

def migrate_run(source,workspace):
    """Copy a validated historical run into current metadata, without solver replay.

    Preserve its original numerical environment and fingerprint rather than claiming
    the current solver generated historical arrays. The source run is never edited.
    """
    import os,tempfile,shutil
    from .workspace import load_run,_load_run,_field_metadata,_validate_array_values
    old=load_run(source);p=load_project(old.path.parent/"input.json")
    root=Path(workspace)/"runs";root.mkdir(parents=True,exist_ok=True)
    rid=str(uuid.uuid4());stage=Path(tempfile.mkdtemp(prefix=".staging-",dir=root))
    try:
        data=p.model_dump(mode="json");arrays=dict(old.arrays)
        import numpy as np
        if arrays and p.model.kind in ("electrostatic_fv2d","magnetostatic_az2d"):
            ox,oy=p.model.domain.origin_m;nx,ny=p.model.domain.cells;dx,dy=np.asarray(p.model.domain.length_m)/p.model.domain.cells
            for name,axis in {"x_face_m":ox+np.arange(nx+1)*dx,"y_face_m":oy+np.arange(ny+1)*dy,"x_internal_face_m":ox+np.arange(1,nx)*dx,"y_internal_face_m":oy+np.arange(1,ny)*dy}.items():arrays.setdefault(name,axis)
        _validate_array_values(arrays)
        atomic_json(stage/"input.json",data)
        artifacts={"input.json":file_hash(stage/"input.json")}
        if arrays:
            if arrays.keys()==old.arrays.keys():shutil.copyfile(old.path.parent/"fields.npz",stage/"fields.npz")
            else:
                with (stage/"fields.npz").open("xb") as f:np.savez_compressed(f,**arrays);f.flush();os.fsync(f.fileno())
            artifacts["fields.npz"]=file_hash(stage/"fields.npz")
        manifest=dict(old.manifest)
        env=manifest.get("environment")
        if not isinstance(env,dict) or not all(isinstance(k,str) and isinstance(v,str) for k,v in env.items()):
            raise DomainError("historical numerical environment unavailable; migration refused")
        manifest.update(schema_version=1,metadata_version=3,run_id=rid,
            created_utc=datetime.now(timezone.utc).isoformat(),
            semantic_input_sha256=digest(canonical(data)),requested_model=data["model"],provenance=data["provenance"],
            fingerprint=digest(canonical({"model":data["model"],"solver":data["solver"],"outputs":data["outputs"],"environment":env})),
            artifacts=artifacts,fields={k:_field_metadata(k,v,data["model"],arrays) for k,v in arrays.items()},
            diagnostics={**manifest["diagnostics"],"migration":{"source_run_id":old.run_id,"source_manifest_sha256":file_hash(old.path),"source_fingerprint":old.manifest["fingerprint"],"source_metadata_version":old.manifest.get("metadata_version",1),"method":"validated metadata copy; no computation"}})
        atomic_json(stage/"run.json",manifest)
        _load_run(stage/"run.json",expected_id=rid)
        os.rename(stage,root/rid)
        return load_run(root/rid)
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True);raise
