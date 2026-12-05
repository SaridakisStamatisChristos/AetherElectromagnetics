"""Offline installed-wheel qualification for G1; not the A-F release matrix."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
SCOPED=("test_reference.py","test_workstation.py","test_properties.py","test_mutations.py",
        "test_benchmark_contract.py","test_r7_scientific.py","test_r7_workspace.py",
        "test_r7_views.py","test_r7_oracles.py","test_r7_exports.py",
        "test_functional_closure.py","test_absolute_closure.py")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheelhouse",type=Path)
    parser.add_argument("evidence",type=Path)
    parser.add_argument("--benchmark",action="store_true")
    args=parser.parse_args()
    house=args.wheelhouse.resolve()
    out=args.evidence.resolve()
    out.mkdir(parents=True,exist_ok=True)
    for name in ("wheelhouse.json","requirements.lock"):
        shutil.copyfile(house/name,out/name)
    revision=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    with tempfile.TemporaryDirectory(prefix="Aether G1 μ ") as temp:
        t=Path(temp)
        venv=t/"native environment"
        subprocess.run([sys.executable,"-m","venv",str(venv)],check=True)
        py=venv/("Scripts/python.exe" if os.name=="nt" else "bin/python")
        env=dict(os.environ,PYTHONPATH=str(ROOT/"scripts/offline_guard"),
                 PIP_NO_INDEX="1",PIP_DISABLE_PIP_VERSION_CHECK="1",
                 OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
                 NUMBA_NUM_THREADS="1",MPLBACKEND="Agg")
        for key in ("PYTHONHOME","VIRTUAL_ENV"):
            env.pop(key,None)
        def run(*cmd,filename=None):
            if filename:
                with (out/filename).open("w",encoding="utf-8") as log:
                    subprocess.run([str(py),*map(str,cmd)],cwd=t,env=env,check=True,stdout=log)
            else:
                subprocess.run([str(py),*map(str,cmd)],cwd=t,env=env,check=True)
        run("-m","pip","install","--no-index","--find-links",house,"--require-hashes",
            "-r",house/"requirements.lock")
        run("-m","pip","check")
        run("-c","import socket; from aetherelectromagnetics import __file__ as f; assert 'site-packages' in f; import numba; assert not numba.config.DISABLE_JIT;\ntry: socket.getaddrinfo('example.com',443)\nexcept OSError: pass\nelse: raise AssertionError('guard failed')")
        run("-m","aetherelectromagnetics.cli","doctor","--json",filename="doctor.json")
        run(ROOT/"scripts/sbom.py",out)
        run("-m","pytest","-q",*[ROOT/"tests"/p for p in SCOPED],
            "--junitxml="+str(out/"reference.xml"))
        run("-m","pytest","-q",ROOT/"qualification/g1",
            "--junitxml="+str(out/"accelerated.xml"))
        if args.benchmark:
            run(ROOT/"scripts/g1_benchmark.py","--repeats","10","--out",out/"g1-benchmark.json")
    counts={}
    for name in ("reference","accelerated"):
        report=ET.parse(out/(name+".xml"))
        cases=list(report.iter("testcase"))
        if not cases or any(any(c.find(tag) is not None for tag in ("failure","error","skipped")) for c in cases):
            raise RuntimeError(f"incomplete {name} qualification")
        counts[name]=len(cases)
    sbom=json.loads((out/"sbom.json").read_text(encoding="utf-8"))
    components={c["name"].lower():c for c in sbom["components"]}
    for name in ("numba","llvmlite"):
        if not components[name]["license_files"]:
            raise RuntimeError("missing installed license evidence: "+name)
    inventory={str(f.relative_to(out)).replace(os.sep,"/"):{"bytes":f.stat().st_size,
              "sha256":hashlib.sha256(f.read_bytes()).hexdigest()} for f in sorted(out.rglob("*")) if f.is_file()}
    (out/"g1-inventory.json").write_text(json.dumps(dict(revision=revision,platform=platform.platform(),
        python=sys.version,tests=counts,artifacts=inventory,license_review="TEXT_CAPTURED_REVIEW_REQUIRED"),indent=2),
        encoding="utf-8")
    print("G1 native installed wheel counts:",counts,flush=True)


if __name__=="__main__":
    main()
