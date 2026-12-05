"""Observed-state hold timeline and external FFmpeg encoding."""
from pathlib import Path
import shutil,subprocess,tempfile,os,json,time
import numpy as np
from .workspace import Run,load_run,atomic_json,read_json,file_hash
from .figure import make_figure,scale_for,_field
from .views import view_spec
from .publication import Publication
from .validation import DomainError,ResourceLimit

def validate_timeline(fps,seconds,pixels):
    if type(fps) is not int or not 1<=fps<=60 or type(seconds) not in (int,
        float) or not np.isfinite(seconds) or not 0<seconds<=30:
        raise DomainError("timeline budget")
    count=round(fps*seconds)
    if not 1<=count<=1800:
        raise ResourceLimit("frame count")
    if len(pixels)!=2 or any(type(n) is not int or n%2 or not 320<=n<=4096 for n in pixels):
        raise DomainError("video requires even bounded pixel dimensions")
    if count*pixels[0]*pixels[1]*4>4*1024**3:
        raise ResourceLimit("conservative 4 GiB uncompressed frame budget")
    return count

def frames(run,out,fps=30,seconds=6,field=None,pixels=(1280,720),cancel=None,publication=None):
    run=run if isinstance(run,Run) else load_run(run)
    out=Path(out)
    if out.exists():
        raise DomainError("frames directory exists")
    count=validate_timeline(fps,seconds,pixels)
    field=field or _field(run)
    spec=view_spec(run,field)
    options=Publication.model_validate(publication or {})
    if run.status!="OK" or spec["time_axis"] is None:
        raise DomainError("animation requires successful actual time-series field")
    times=run.arrays[spec["time_axis"]]
    if len(times)<2:
        raise DomainError("animation requires actual time series")
    if len(pixels)!=2 or any(type(n) is not int or n%2 or not 320<=n<=4096 for n in pixels):
        raise DomainError("video requires even bounded pixel dimensions")
    scale=scale_for(run,field)
    out.parent.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(dir=out.parent,prefix=".frames-"))
    records=[]
    rendered={}
    output_bytes=0
    try:
        for i in range(count):
            if cancel and cancel():
                raise DomainError("frame generation cancelled")
            native=int(np.searchsorted(times,times[0]+(times[-1]-times[0])*i/max(count-1,1),side="right")-1)
            name=f"frame_{i:06d}.png"
            target=stage/name
            if native not in rendered:
                make_figure(run,"propagation-and-energy",target,index=native,field=field,scale=scale,
                    pixels=pixels,publication=options)
                rendered[native]=target
            else:
                shutil.copyfile(rendered[native],target)
                shutil.copyfile(rendered[native].with_suffix(".png.json"),target.with_suffix(".png.json"))
            output_bytes+=target.stat().st_size+target.with_suffix(".png.json").stat().st_size
            if output_bytes>4*1024**3:
                raise ResourceLimit("frame disk budget")
            records.append({"file":name,"sha256":file_hash(target),"native_index":native,
                            "physical_time_s":float(times[native]),"presentation_time_s":i/fps,
                                "figure_manifest_sha256":file_hash(target.with_suffix(".png.json"))})
        manifest={"schema_version":1,"run_id":run.run_id,"run_sha256":file_hash(run.path),"fps":fps,
            "pixels":list(pixels),"method":"hold observed native state","field":field,
                "time_axis":spec["time_axis"],"physical_dt_s":run.manifest["diagnostics"].get("dt_s"),
                "publication":options.model_dump(mode="json"),"frames":records}
        atomic_json(stage/"manifest.json",manifest)
        os.rename(stage,out)
    except BaseException:
        shutil.rmtree(stage,ignore_errors=True)
        raise
    return out/"manifest.json"

def video(manifest_path,out,cancel=None):
    path=Path(manifest_path)
    manifest=read_json(path)
    out=Path(out)
    side=out.with_suffix(".mp4.json")
    if out.exists() or side.exists() or out.suffix.lower()!=".mp4":
        raise DomainError("new MP4 path required")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise NotImplementedError("FFmpeg/ffprobe unavailable; frames retained")
    if manifest.get("schema_version")!=1:
        raise DomainError("frame schema")
    fps=manifest["fps"]
    w,h=manifest["pixels"]
    records=manifest["frames"]
    if not isinstance(fps,
        int) or not 1<=fps<=60 or not 1<=len(records)<=1800 or w%2 or h%2 or not (320<=w<=4096 and 320<=h<=4096):
        raise DomainError("frame metadata")
    from PIL import Image
    for i,rec in enumerate(records):
        name=f"frame_{i:06d}.png"
        frame=path.parent/name
        if frame.is_symlink() or frame.stat().st_size>128*1024**2 or rec["file"]!=name or file_hash(frame)!=rec["sha256"]:
            raise DomainError("frame hash/order")
        if rec.get("presentation_time_s")!=i/fps or not isinstance(rec.get("native_index"),
            int) or rec["native_index"]<0 or not np.isfinite(rec.get("physical_time_s",float("nan"))):
            raise DomainError("frame timeline")
        if i and (rec["native_index"]<records[i-1]["native_index"] or rec["physical_time_s"]<records[i-1]["physical_time_s"]):
            raise DomainError("nonmonotone observed timeline")
        if "figure_manifest_sha256" in rec:
            sidecar=frame.with_suffix(".png.json")
            if sidecar.is_symlink() or file_hash(sidecar)!=rec["figure_manifest_sha256"]:
                raise DomainError("frame provenance hash")
            meta=read_json(sidecar)
            if meta["native_index"]!=rec["native_index"] or meta["physical_time_s"]!=rec["physical_time_s"] or meta["figure_sha256"]!=rec["sha256"] or meta["run_manifest_sha256"]!=manifest["run_sha256"]:
                raise DomainError("frame provenance mismatch")
        with Image.open(path.parent/name) as image:
            if image.size!=(w,h):
                raise DomainError("frame dimensions")
            image.verify()
    out.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(suffix=".mp4",dir=out.parent,prefix=".encode-")
    os.close(fd)
    try:
        argv=["ffmpeg","-v","error","-y","-framerate",str(fps),"-start_number","0","-i",
            str(path.parent/"frame_%06d.png"),
              "-frames:v",str(len(records)),"-c:v","libx264","-pix_fmt","yuv420p","-movflags","+faststart",
                  tmp]
        start=time.monotonic()
        with subprocess.Popen(argv,stdout=subprocess.PIPE,stderr=subprocess.PIPE) as proc:
            try:
                while True:
                    if cancel and cancel():
                        raise DomainError("video encoding cancelled")
                    if time.monotonic()-start>300:
                        raise ResourceLimit("video encoding timeout")
                    try:
                        _,stderr=proc.communicate(timeout=.25)
                        break
                    except subprocess.TimeoutExpired:
                        pass
                if proc.returncode:
                    raise RuntimeError("FFmpeg encoding failed: "+stderr.decode(errors="replace")[-1000:])
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
        if cancel and cancel():
            raise DomainError("video encoding cancelled")
        p=subprocess.run(["ffprobe","-v","error","-count_frames","-select_streams","v:0","-show_entries",
                          "stream=width,height,nb_read_frames,duration","-of","json",tmp],check=True,
                              capture_output=True,timeout=60)
        s=json.loads(p.stdout)["streams"][0]
        if int(s["nb_read_frames"])!=len(records) or (s["width"],s["height"])!=(w,
            h) or abs(float(s["duration"])-len(records)/fps)>1/fps:
            raise DomainError("encoded video qualification failed")
        if cancel and cancel():
            raise DomainError("video encoding cancelled")
        os.link(tmp,out)
        try:
            with tempfile.TemporaryDirectory(prefix=".video-meta-",dir=out.parent) as folder:
                staged=Path(folder)/"manifest.json"
                atomic_json(staged,{"sha256":file_hash(out),"source_manifest_sha256":file_hash(path),
                    "probe":s})
                os.link(staged,side)
        except BaseException:
            out.unlink(missing_ok=True)
            raise
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return out
