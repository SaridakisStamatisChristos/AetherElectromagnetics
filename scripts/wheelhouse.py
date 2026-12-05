"""Prepare platform-specific hashed wheels; this explicit operation may access PyPI."""
import argparse,hashlib,json,platform,subprocess,sys
from pathlib import Path
from packaging.utils import parse_wheel_filename

def main():
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--qualification",action="store_true");p.add_argument("--accelerated",action="store_true");a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if any(out.glob("*.whl")):raise SystemExit("use empty wheelhouse to avoid mixing ABI or versions")
    extras=(["test","qualification"] if a.qualification else [])+(["accelerated"] if a.accelerated else [])
    spec=str(root)+("["+",".join(extras)+"]" if extras else "")
    subprocess.run([sys.executable,"-m","pip","wheel","--wheel-dir",str(out),spec],check=True)
    records=[];names=set()
    for f in sorted(out.glob("*.whl")):
        name,version,_,_=parse_wheel_filename(f.name)
        if name in names:raise SystemExit("ambiguous dependency wheels: "+name)
        names.add(name);records.append({"name":name,"version":str(version),"file":f.name,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()})
    if "aetherelectromagnetics" not in names:raise SystemExit("application wheel missing")
    (out/"requirements.lock").write_text("".join(f"{r['name']}=={r['version']} --hash=sha256:{r['sha256']}\n" for r in records),encoding="utf-8")
    (out/"wheelhouse.json").write_text(json.dumps({"python":sys.version,"platform":platform.platform(),"wheels":records},indent=2),encoding="utf-8")
if __name__=="__main__":main()
