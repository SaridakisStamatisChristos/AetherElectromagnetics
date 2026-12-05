"""Field attribution and RSS checkpoints without modifying any production code."""
import os
for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMBA_NUM_THREADS"):
    os.environ[name]="1"
import argparse
import gc
import json
from pathlib import Path
import subprocess
import sys
import threading
from time import perf_counter
import numpy as np
import psutil
from g1_benchmark import CASES, call
from aetherelectromagnetics.constants import MU0

def compare(name):
    a=call(name,"numpy")
    b=call(name,"numba")
    assert a.keys()==b.keys()
    en=next(k for k in a if k.startswith("modified_energy"))
    scale=max(float(np.max(abs(a[en]))),np.finfo(float).tiny)
    fields={}
    for k,v in a.items():
        w=b[k]
        if not isinstance(v,np.ndarray):
            assert v==w,k
            continue
        assert v.shape==w.shape and v.dtype==w.dtype and np.all(np.isfinite(w)),k
        if k.startswith("closure_"):
            s=scale
            assert np.max(abs(w))/s<=1e-10,k
        elif k=="max_div_B_T_m":
            dx=a["x_E_m"][1]-a["x_E_m"][0]
            dy=a["y_E_m"][1]-a["y_E_m"][0]
            s=max(float(np.max(abs(a["H_x_A_m"]))*MU0/dx),
                  float(np.max(abs(a["H_y_A_m"]))*MU0/dy),np.finfo(float).tiny)
            assert np.max(abs(w))/s<=1e-10,k
        else:
            s=max(float(np.max(abs(v),initial=0)),np.finfo(float).tiny)
        delta=abs(v-w)
        error=float(np.max(delta,initial=0))
        index=tuple(int(i) for i in np.unravel_index(np.argmax(delta),delta.shape)) if delta.size else None
        record=dict(normalized_error=error/s,absolute_error=error,normalization_scale=s,
                    index=index,reference_value=float(v[index]) if index is not None else None,
                    accelerated_value=float(w[index]) if index is not None else None)
        if k.startswith("closure_"):
            record["accelerated_normalized_residual"]=float(np.max(abs(w))/s)
            record["reference_normalized_residual"]=float(np.max(abs(v))/s)
        assert record["normalized_error"]<=2e-12,(k,record)
        fields[k]=record
    worst=max(fields,key=lambda k:fields[k]["normalized_error"])
    return dict(worst_field=worst,worst=fields[worst],fields=fields)

def rss_trial(name,backend):
    process=psutil.Process()
    stop=threading.Event()
    lock=threading.Lock()
    samples=[]
    def rss():return process.memory_info().rss
    def sampler():
        while not stop.wait(.005):
            with lock:samples.append(rss())
    def start_phase():
        with lock:
            samples.clear()
            samples.append(rss())
    def peak():
        with lock:
            samples.append(rss())
            return max(samples)
    thread=threading.Thread(target=sampler,daemon=True)
    thread.start()
    try:
        gc.collect()
        before=rss()
        start_phase()
        from aetherelectromagnetics.backends import select
        t=perf_counter();select(backend);import_s=perf_counter()-t
        imported=rss()
        import_peak=peak()
        start_phase()
        t=perf_counter();first=call(name,backend);cold_s=perf_counter()-t
        assert first["status"]=="OK"
        cold_peak=peak()
        del first;gc.collect()
        retained=rss()
        start_phase()
        t=perf_counter();second=call(name,backend);warm_s=perf_counter()-t
        assert second["status"]=="OK"
        warm_peak=peak()
        del second;gc.collect()
        after_warm=rss()
    finally:
        stop.set();thread.join()
    return dict(pre_backend_import_rss=before,post_backend_import_rss=imported,import_peak_rss=import_peak,
                post_first_gc_rss=retained,post_warm_gc_rss=after_warm,
                cold_peak_rss=cold_peak,warm_peak_rss=warm_peak,
                warm_incremental_peak_rss=warm_peak-retained,
                backend_import_s=import_s,cold_first_s=cold_s,warm_s=warm_s,
                estimated_first_call_overhead_s=max(0.,cold_s-warm_s),
                limitation="RSS checkpoints include allocator retention; not exact LLVM/buffer allocation attribution.")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rss",nargs=2)
    parser.add_argument("--out",type=Path,default=Path("g1-field-evidence.json"))
    args=parser.parse_args()
    if args.rss:
        print(json.dumps(rss_trial(*args.rss)))
        return
    import numba,llvmlite,scipy,platform
    report=dict(source_revision="42c2c4a782c4e6087f00aed0ea1f91e490166229",
                evidence_revision=os.environ.get("GITHUB_SHA","local"),python=sys.version,platform=platform.platform(),
                numpy=np.__version__,scipy=scipy.__version__,numba=numba.__version__,llvmlite=llvmlite.__version__,cases={})
    for name in CASES:
        case=compare(name)
        report["cases"][name]=case
        print(name,json.dumps({"worst_field":case["worst_field"],"worst":case["worst"],
              "conservation":{k:v for k,v in case["fields"].items() if k.startswith("closure_")},
              "divergence":case["fields"].get("max_div_B_T_m")}),flush=True)
    report["memory"]={}
    for name in ("yee_4096_5000","tmz_512_200"):
        report["memory"][name]={}
        for backend in ("numpy","numba"):
            trial=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).resolve()),"--rss",name,backend],text=True))
            report["memory"][name][backend]=trial
            print(name,backend,json.dumps(trial),flush=True)
    args.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
if __name__=="__main__":
    main()
