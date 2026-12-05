"""Run each named mutation in a disposable source copy; no production edits."""
import os,shutil,subprocess,sys
from pathlib import Path
import pytest
MUTANTS=[
    ("yee.py","return -(h-np.roll(h,1))/dx","return (h-np.roll(h,1))/dx","test_F21_F23"),
    ("fv.py","gx=dy/(dx/2/k[:-1]+dx/2/k[1:]);","gx=dy/dx*(k[:-1]+k[1:])/2;","test_F09_F10"),
    ("yee.py","np.sqrt(np.sum(1/np.asarray(spacing)**2))","1/np.min(spacing)","test_F26_F28"),
    ("fv.py","g=2*k[sl]*area/h; diag[sl]+=g","g=k[sl]*area/h; diag[sl]+=g","test_F09_F10")
]
@pytest.mark.slow
@pytest.mark.parametrize("filename,old,new,test",MUTANTS)
def test_mutation(tmp_path,filename,old,new,test):
    root=Path(__file__).resolve().parents[1]
    src=tmp_path/"src";shutil.copytree(root/"src",src)
    path=src/"aetherelectromagnetics"/filename
    text=path.read_text(encoding="utf-8");assert text.count(old)==1
    path.write_text(text.replace(old,new),encoding="utf-8")
    env=os.environ.copy();env["PYTHONPATH"]=str(src)
    p=subprocess.run([sys.executable,"-m","pytest","-q",str(root/"tests/test_reference.py")+"::"+test],
                     cwd=tmp_path,env=env,capture_output=True,text=True,timeout=60)
    # A failed assertion in the selected numerical fixture, not import/collection error.
    assert p.returncode==1 and "1 failed" in p.stdout and "ERROR collecting" not in p.stdout,(p.returncode,p.stdout,p.stderr)
