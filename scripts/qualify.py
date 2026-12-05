"""Run installed package in a clean path, retain actual metadata and evidence."""
import argparse,hashlib,importlib.metadata as md,json,os,platform,shutil,subprocess,sys,tempfile
from pathlib import Path
def main():
    p=argparse.ArgumentParser();p.add_argument("wheelhouse",type=Path);p.add_argument("evidence",type=Path);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];house=a.wheelhouse.resolve();out=a.evidence.resolve();out.mkdir(parents=True,exist_ok=True)
    for name in ("wheelhouse.json","requirements.lock"):shutil.copyfile(house/name,out/name)
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    with tempfile.TemporaryDirectory(prefix="Aether qualification μ ") as temp:
        t=Path(temp);venv=t/"native environment"
        subprocess.run([sys.executable,"-m","venv",str(venv)],check=True)
        py=venv/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        env=dict(os.environ,PYTHONPATH=str(root/"scripts/offline_guard"),PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",
                 AETHER_EVIDENCE_DIR=str(out),AETHER_SOURCE_REVISION=revision,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MPLBACKEND="Agg")
        for key in ("PYTHONHOME","VIRTUAL_ENV"):env.pop(key,None)
        subprocess.run([str(py),"-m","pip","install","--no-index","--find-links",str(house),"--require-hashes","-r",str(house/"requirements.lock")],cwd=t,env=env,check=True)
        subprocess.run([str(py),"-c","import socket; from aetherelectromagnetics import __file__ as f; assert 'site-packages' in f;\ntry: socket.getaddrinfo('example.com',443)\nexcept OSError: pass\nelse: raise AssertionError('guard failed')"],cwd=t,env=env,check=True)
        def run(*args,filename=None):
            if filename:
                with (out/filename).open("w",encoding="utf-8") as log:subprocess.run([str(py),*args],cwd=t,env=env,check=True,stdout=log)
            else:subprocess.run([str(py),*args],cwd=t,env=env,check=True)
        run("-m","aetherelectromagnetics.cli","doctor","--json",filename="doctor.json")
        run("-m","aetherelectromagnetics.cli","new",str(t/"science μ"),"--template","layered-capacitor")
        run("-m","aetherelectromagnetics.cli","solve",str(t/"science μ/project.json"),filename="solve.json")
        record=json.loads((out/"solve.json").read_text(encoding="utf-8"))
        run("-m","aetherelectromagnetics.cli","plot",record["run"],"--out",str(out/"installed-plot.png"))
        run(str(root/"scripts/sbom.py"),str(out))
        run("-m","aetherelectromagnetics.cli","schema","all","--out",str(out/"schemas"))
        run(str(root/"fixtures/reference_em.py"),filename="independent-reference.txt")
        run("-m","coverage","run","--source=aetherelectromagnetics","-m","pytest","-q",str(root/"tests"),"--junitxml="+str(out/"native.xml"))
        run("-m","coverage","json","-o",str(out/"coverage.json"))
        if os.environ.get("AETHER_BENCHMARK")=="1":run(str(root/"benchmarks/run.py"),str(out/"benchmarks"))
    for name in ("ffmpeg","ffprobe"):
        result=subprocess.run([name,"-version"],capture_output=True,text=True,check=True)
        (out/(name+"-version.txt")).write_text(result.stdout,encoding="utf-8")
    (out/"revision.txt").write_text(revision+"\n"+platform.platform()+"\n"+sys.version,encoding="utf-8")
    import xml.etree.ElementTree as ET
    report=ET.parse(out/"native.xml")
    cases={}
    for case in report.iter("testcase"):
        name=case.get("name","")
        if name.startswith("test_F") and case.get("classname","").endswith("test_r7_oracles"):
            key=name[5:8]
            cases[key]={"test":name,"result":"PASS" if not any(case.find(tag) is not None for tag in ("failure","error","skipped")) else "NOT_PASS"}
    expected={f"F{i:02}" for i in range(1,29)}
    if set(cases)!=expected or any(v["result"]!="PASS" for v in cases.values()):
        raise RuntimeError("individual production reference evidence incomplete")
    subprocess.run([sys.executable,str(root/"scripts/gate_inventory.py"),str(out),revision],check=True)
    inventory={str(f.relative_to(out)).replace(os.sep,"/"):{"bytes":f.stat().st_size,"sha256":hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(out.rglob("*")) if f.is_file() and f.name!="qualification-inventory.json"}
    (out/"qualification-inventory.json").write_text(json.dumps({"revision":revision,"platform":platform.platform(),"python":sys.version,"production_oracles":cases,"artifacts":inventory},indent=2),encoding="utf-8")
if __name__=="__main__":main()
