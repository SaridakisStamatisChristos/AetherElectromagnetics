"""Observed-state hold timeline and external FFmpeg encoding."""
from pathlib import Path
import shutil,subprocess,tempfile,os,json,time
import numpy as np
from .workspace import Run,load_run,atomic_json,read_json,file_hash
from .figure import make_figure,scale_for,_field
from .validation import DomainError,ResourceLimit

def frames(run,out,fps=30,seconds=6,field=None,pixels=(1280,720),cancel=None):
    run=run if isinstance(run,Run) else load_run(run);out=Path(out)
    if out.exists():raise DomainError("frames directory exists")
    if not isinstance(fps,int) or not 1<=fps<=60 or not isinstance(seconds,(int,float)) or not 0<seconds<=30:
        raise DomainError("timeline budget")
    count=round(fps*seconds)
    if not 1<=count<=1800:raise ResourceLimit("frame count")
    field=field or _field(run);times=run.arrays.get("time_E_s")
    if times is None or len(times)<2:raise DomainError("animation requires actual time series")
    if field.startswith("H_"):times=run.arrays["time_H_s"]
    scale=scale_for(run,field);out.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(dir=out.parent,prefix=".frames-"))
    records=[];rendered={}
    try:
        for i in range(count):
            if cancel and cancel():raise DomainError("frame generation cancelled")
            native=int(np.searchsorted(times,times[0]+(times[-1]-times[0])*i/max(count-1,1),side="right")-1)
            name=f"frame_{i:06d}.png";target=stage/name
            if native not in rendered:
                make_figure(run,"propagation-and-energy",target,index=native,field=field,scale=scale,pixels=pixels)
                rendered[native]=target
            else:shutil.copyfile(rendered[native],target)
            records.append({"file":name,"sha256":file_hash(target),"native_index":native,
                            "physical_time_s":float(times[native]),"presentation_time_s":i/fps})
        manifest={"schema_version":1,"run_id":run.run_id,"run_sha256":file_hash(run.path),"fps":fps,
            "pixels":list(pixels),"method":"hold observed native state","field":field,"frames":records}
        atomic_json(stage/"manifest.json",manifest);os.rename(stage,out)
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True);raise
    return out/"manifest.json"

def video(manifest_path,out,cancel=None):
    path=Path(manifest_path);manifest=read_json(path);out=Path(out)
    if out.exists() or out.suffix.lower()!=".mp4":raise DomainError("new MP4 path required")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):raise NotImplementedError("FFmpeg/ffprobe unavailable; frames retained")
    if manifest.get("schema_version")!=1:raise DomainError("frame schema")
    fps=manifest["fps"];w,h=manifest["pixels"];records=manifest["frames"]
    if not isinstance(fps,int) or not 1<=fps<=60 or not 1<=len(records)<=1800 or w%2 or h%2 or not (320<=w<=4096 and 320<=h<=4096):
        raise DomainError("frame metadata")
    from PIL import Image
    for i,rec in enumerate(records):
        name=f"frame_{i:06d}.png"
        if rec["file"]!=name or file_hash(path.parent/name)!=rec["sha256"]:raise DomainError("frame hash/order")
        with Image.open(path.parent/name) as image:
            if image.size!=(w,h):raise DomainError("frame dimensions")
            image.verify()
    out.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(suffix=".mp4",dir=out.parent,prefix=".encode-");os.close(fd)
    try:
        argv=["ffmpeg","-v","error","-y","-framerate",str(fps),"-start_number","0","-i",str(path.parent/"frame_%06d.png"),
              "-frames:v",str(len(records)),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",tmp]
        start=time.monotonic()
        with subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            try:
                while True:
                    if cancel and cancel():raise DomainError("video encoding cancelled")
                    if time.monotonic()-start>300:raise ResourceLimit("video encoding timeout")
                    try:_,stderr=proc.communicate(timeout=.25);break
                    except subprocess.TimeoutExpired:pass
                if proc.returncode:raise RuntimeError("FFmpeg encoding failed: "+stderr.decode(errors="replace")[-1000:])
            finally:
                if proc.poll() is None:proc.kill();proc.communicate()
        if cancel and cancel():raise DomainError("video encoding cancelled")
        p=subprocess.run(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries",
                          "stream=width,height,nb_read_frames,duration","-of","json",tmp],check=True,capture_output=True,timeout=60)
        s=json.loads(p.stdout)["streams"][0]
        if int(s["nb_read_frames"])!=len(records) or (s["width"],s["height"])!=(w,h) or abs(float(s["duration"])-len(records)/fps)>1/fps:
            raise DomainError("encoded video qualification failed")
        if cancel and cancel():raise DomainError("video encoding cancelled")
        os.replace(tmp,out)
        atomic_json(out.with_suffix(".mp4.json"),{"sha256":file_hash(out),"source_manifest_sha256":file_hash(path),"probe":s})
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return out
