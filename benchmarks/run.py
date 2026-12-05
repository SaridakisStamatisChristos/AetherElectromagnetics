"""Five measured repetitions on specified workloads, with warmup and raw RSS samples."""
import json,os,platform,statistics,sys,time,threading,traceback,tempfile,contextlib,io
from pathlib import Path
import numpy as np
import scipy,psutil
from aetherelectromagnetics.analytic import coulomb
from aetherelectromagnetics.fv import electrostatic
from aetherelectromagnetics.yee import yee1d,tmz2d
from aetherelectromagnetics import solve,make_figure
from aetherelectromagnetics.gallery import example
from aetherelectromagnetics.video import frames,video
from aetherelectromagnetics.constants import EPS0
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
rng=np.random.default_rng(20261205);p=rng.uniform(-1,1,(10000,3));sources=rng.uniform(-1,1,(100,3));q=rng.uniform(-1e-9,1e-9,100)
process=psutil.Process()
def rss():
    children=process.children(recursive=True);total=process.memory_info().rss
    for ch in children:
        try:total+=ch.memory_info().rss
        except psutil.Error:pass
    return total
def timed(fn):
    stop=threading.Event();before=rss();peak=[before];samples=[]
    def monitor():
        while not stop.wait(.02):
            v=rss();samples.append(v);peak[0]=max(peak[0],v)
    thread=threading.Thread(target=monitor);thread.start();start=time.perf_counter()
    try:
        diagnostic=fn();return {"seconds":time.perf_counter()-start,"rss_baseline_bytes":before,"rss_peak_sample_bytes":max(peak[0],rss()),"rss_sample_period_s":.02,"diagnostics":diagnostic}
    finally:stop.set();thread.join()
def analytic():
    start=time.perf_counter();result=coulomb(p,sources,q,block=1024);kernel=time.perf_counter()-start;start=time.perf_counter()
    d=p[:100,None,:]-sources[None,:,:];r=np.linalg.norm(d,axis=2)
    ref=np.sum(q[None,:,None]*d/r[:,:,None]**3,axis=1)/(4*np.pi*EPS0)
    np.testing.assert_allclose(result["E_V_m"][:100],ref,rtol=1e-10,atol=1e-8)
    assert result["valid"].all();return {"points":len(p),"sources":len(q),"reference_points":100,"phases_s":{"kernel_s":kernel,"independent_check_s":time.perf_counter()-start}}
def fv(n):
    start=time.perf_counter();k=np.full((n,n),EPS0);k[n//2:]*=4
    b={s:{"kind":"neumann","value":0} for s in ("ymin","ymax")};b.update(xmin={"kind":"dirichlet","value":1},xmax={"kind":"dirichlet","value":0})
    profile={"input_setup_s":time.perf_counter()-start};a=electrostatic([1,1],[n,n],eps=k,boundaries=b,profile=profile);start=time.perf_counter()
    np.testing.assert_allclose(a["D_x_C_m2"],EPS0/(.5+.5/4),rtol=1e-9,atol=1e-21)
    return {"cells":[n,n],"normalized_residual":a["normalized_residual"],"matrix_nnz":a["matrix"].nnz,"phases_s":{**profile,"independent_check_s":time.perf_counter()-start}}
def wave1():
    profile={};a=yee1d(1,4096,5000,mode=1,save_indices=np.linspace(0,5000,100,dtype=int),profile=profile)
    assert a["E_y_V_m"].shape==(100,4096) and len(a["diagnostic_time_s"])==5001
    return {"steps":5000,"snapshots":100,"closure_max_J_m2":float(np.max(abs(a["closure_J_m2"]))),"output_bytes":sum(x.nbytes for x in a.values() if isinstance(x,np.ndarray)),"phases_s":profile}
def wave2():
    profile={};a=tmz2d([1,1],[128,128],1000,mode=[1,2],save_indices=np.linspace(0,1000,50,dtype=int),profile=profile)
    assert a["E_z_V_m"].shape==(50,129,129) and len(a["diagnostic_time_s"])==1001
    return {"steps":1000,"snapshots":50,"closure_max_J_m":float(np.max(abs(a["closure_J_m"]))),"output_bytes":sum(x.nbytes for x in a.values() if isinstance(x,np.ndarray)),"phases_s":profile}
with tempfile.TemporaryDirectory() as temp:
    root=Path(temp);r=solve(example("tmz-cavity"),root/"run");assert r.status=="OK"
    def plot():
        with tempfile.TemporaryDirectory(dir=root) as work:
            profile={};f=make_figure(r,"propagation-and-energy",Path(work)/"figure.png",pixels=(1920,1080),profile=profile)
            return {"output_bytes":f.stat().st_size,"pixels":[1920,1080],"phases_s":profile}
    def movie():
        with tempfile.TemporaryDirectory(dir=root) as work:
            start=time.perf_counter();f=frames(r,Path(work)/"frames",fps=30,seconds=6);render=time.perf_counter()-start;start=time.perf_counter();v=video(f,Path(work)/"movie.mp4")
            return {"frame_count":180,"output_bytes":v.stat().st_size,"phases_s":{"frame_render_manifest_s":render,"encode_validate_publish_s":time.perf_counter()-start}}
    report={"revision":os.environ.get("AETHER_SOURCE_REVISION"),"platform":platform.platform(),"processor":platform.processor(),"logical_cores":psutil.cpu_count(),"memory_bytes":psutil.virtual_memory().total,"python":sys.version,"numpy":np.__version__,"scipy":scipy.__version__,"threads":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS")},"workloads":{}}
    cpu=Path("/proc/cpuinfo")
    if cpu.is_file():report["processor"]=next((l.split(":",1)[1].strip() for l in cpu.read_text().splitlines() if l.startswith("model name")),report["processor"])
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream):np.show_config()
    report["numpy_build_configuration"]=stream.getvalue();report["physical_cores"]=psutil.cpu_count(logical=False)
    report["tail_note"]="Five repetitions: maximum is reported; p95 is unstable and not estimated."
    import subprocess
    cold_start=time.perf_counter();subprocess.run([sys.executable,"-m","aetherelectromagnetics.cli","doctor","--json"],stdout=subprocess.DEVNULL,check=True);report["cold_doctor_process_s"]=time.perf_counter()-cold_start
    failed=False
    for name,fn,target in [("coulomb",analytic,3),("fv128",lambda:fv(128),5),("fv256",lambda:fv(256),20),("yee4096",wave1,5),("tmz128",wave2,10),("figure",plot,3),("video",movie,180)]:
        row={"target_seconds":target,"repetitions":[]};report["workloads"][name]=row
        try:
            row["warmup"]=timed(fn)
            for _ in range(5):row["repetitions"].append(timed(fn))
            s=[a["seconds"] for a in row["repetitions"]]
            row.update(median_seconds=statistics.median(s),min_seconds=min(s),max_seconds=max(s),target_median_met=statistics.median(s)<target)
        except Exception:
            failed=True;row["failure"]=traceback.format_exc()
        (out/"raw.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
        print(name,json.dumps(row),flush=True)
    if failed:raise SystemExit(1)
