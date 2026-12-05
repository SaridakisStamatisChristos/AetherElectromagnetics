"""Capture installed distribution metadata and exact packaged license text hashes."""
import hashlib,importlib.metadata as md,json,sys
from pathlib import Path
out=Path(sys.argv[1]);licenses=out/"licenses";licenses.mkdir(exist_ok=True)
records=[]
for d in sorted(md.distributions(),key=lambda d:d.metadata["Name"].lower()):
    name=d.metadata["Name"];version=d.version;m=d.metadata
    texts=[]
    for f in d.files or []:
        normalized=str(f).replace("\\","/");basename=Path(normalized).name.lower()
        if not (basename.startswith(("license","copying","notice","authors")) and not basename.endswith((".py",".pyc",".pyd"))):continue
        src=d.locate_file(f)
        if not src.is_file():continue
        data=src.read_bytes();sha=hashlib.sha256(data).hexdigest();target=licenses/(sha+".txt");target.write_bytes(data)
        texts.append({"source":str(f),"sha256":sha,"file":str(target.relative_to(out))})
    records.append({"registry_locator":"https://pypi.org/project/"+name+"/"+version+"/","name":name,"version":version,"license_expression":m.get("License-Expression"),"license_metadata":m.get("License"),"classifiers":m.get_all("Classifier",[]),"project_urls":m.get_all("Project-URL",[]),"home_page":m.get("Home-page"),"license_files":texts})
(out/"sbom.json").write_text(json.dumps({"schema":"aether-installed-distributions-v1","components":records},indent=2),encoding="utf-8")

# Report is an inventory, not a legal clearance for republishing third-party binaries.
(out/"license-review-status.json").write_text(json.dumps({"distribution":"application wheel only; no dependency wheelhouse redistribution","components":[{"name":r["name"],"version":r["version"],"notice_files":len(r["license_files"]),"state":"TEXT_CAPTURED_REVIEW_REQUIRED" if r["license_files"] else "MISSING_LICENSE_TEXT"} for r in records]},indent=2),encoding="utf-8")
