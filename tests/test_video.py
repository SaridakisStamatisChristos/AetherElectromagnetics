import json,os,shutil,subprocess
from pathlib import Path
import pytest
from PIL import Image
from aetherelectromagnetics import solve
from aetherelectromagnetics.gallery import example,list_examples
from aetherelectromagnetics.video import frames,video
from aetherelectromagnetics.workspace import file_hash
from aetherelectromagnetics.validation import DomainError

@pytest.mark.video
def test_actual_mp4(tmp_path,monkeypatch):
    name=next(n for n in list_examples() if "tmz" in n.lower())
    p=example(name);r=solve(p,tmp_path/"run");assert r.status=="OK"
    m=frames(r,tmp_path/"frames",fps=30,seconds=6)
    d=json.loads(m.read_text(encoding="utf-8"));assert len(d["frames"])==180
    times=r.arrays["time_E_s"]
    for i,f in enumerate(d["frames"]):
        assert f["physical_time_s"]==times[f["native_index"]]
        assert f["presentation_time_s"]==i/30 and file_hash(m.parent/f["file"])==f["sha256"]
    with monkeypatch.context() as mp:
        mp.setattr(shutil,"which",lambda n:None)
        with pytest.raises(NotImplementedError):video(m,tmp_path/"missing.mp4")
    assert m.exists() and not (tmp_path/"missing.mp4").exists()
    with pytest.raises(DomainError):video(m,tmp_path/"cancel.mp4",cancel=lambda:True)
    assert not (tmp_path/"cancel.mp4").exists()
    target=video(m,tmp_path/"clip.mp4")
    evidence=Path(os.environ.get("AETHER_EVIDENCE_DIR",str(tmp_path)))
    evidence.mkdir(parents=True,exist_ok=True)
    for i in (0,90,179):
        dest=evidence/f"decoded-{i}.png"
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(target),"-vf",f"select=eq(n\\,{i})","-frames:v","1",str(dest)],check=True,timeout=60)
        with Image.open(dest) as im:assert im.size==(1280,720);im.verify()
    for f in (target,target.with_suffix(".mp4.json"),m):
        dest=evidence/("video-"+f.name)
        shutil.copyfile(f,dest)
