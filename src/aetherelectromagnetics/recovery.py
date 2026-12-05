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
