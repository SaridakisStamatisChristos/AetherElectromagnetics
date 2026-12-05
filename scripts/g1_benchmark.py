"""Interleaved end-to-end CPU solver benchmark, plus isolated cold/RSS trials."""
import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import threading
from time import perf_counter

# Fix library threading before importing numerical libraries.
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMBA_NUM_THREADS"):
    os.environ[name] = "1"

import numpy as np
from aetherelectromagnetics.yee import yee1d, tmz2d

CASES = {
    "yee_4096_5000": (yee1d, dict(length_m=1.,intervals=4096,steps=5000,stride=100,mode=3)),
    "tmz_128_1000": (tmz2d, dict(length_m=(1.,1.),intervals=(128,128),steps=1000,stride=50,mode=(1,2))),
    "tmz_256_400": (tmz2d, dict(length_m=(1.,1.),intervals=(256,256),steps=400,stride=100,mode=(1,2))),
    "tmz_512_200": (tmz2d, dict(length_m=(1.,1.),intervals=(512,512),steps=200,stride=200,mode=(1,2))),
}


def call(name, backend, profile=None):
    fn, kwargs = CASES[name]
    return fn(**kwargs, backend=backend, profile=profile)


def elapsed(name, backend, profile=None):
    start = perf_counter()
    result = call(name,backend,profile)
    return perf_counter()-start,result


def compare(a,b):
    en = next(k for k in a if k.startswith("modified_energy"))
    scale = max(np.max(abs(a[en])), np.finfo(float).tiny)
    worst = 0.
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
            from aetherelectromagnetics.constants import MU0
            dx=a["x_E_m"][1]-a["x_E_m"][0]
            dy=a["y_E_m"][1]-a["y_E_m"][0]
            s=max(np.max(abs(a["H_x_A_m"]))*MU0/dx,np.max(abs(a["H_y_A_m"]))*MU0/dy,
                  np.finfo(float).tiny)
            assert np.max(abs(w))/s<=1e-10,k
        else:
            s=max(np.max(abs(v),initial=0),np.finfo(float).tiny)
        error=float(np.max(abs(v-w),initial=0)/s)
        assert error<=2e-12,(k,error)
        worst=max(worst,error)
    return worst


def stats(times):
    q=np.quantile(times,[.25,.75])
    return dict(seconds=times,median_s=statistics.median(times),q1_s=float(q[0]),q3_s=float(q[1]),
                iqr_s=float(q[1]-q[0]),min_s=min(times),max_s=max(times))


def memory_trial(name,backend):
    import psutil
    process=psutil.Process()
    stop=threading.Event()
    samples=[process.memory_info().rss]
    def sample():
        while not stop.wait(.005):
            samples.append(process.memory_info().rss)
    thread=threading.Thread(target=sample,daemon=True)
    thread.start()
    try:
        from aetherelectromagnetics.backends import select
        start=perf_counter()
        select(backend)
        import_s=perf_counter()-start
        profile={}
        cold,result=elapsed(name,backend,profile)
        assert result['status']=='OK'
        samples.append(process.memory_info().rss)
        cold_peak=max(samples)
        del result
        samples.clear()
        samples.append(process.memory_info().rss)
        warm,other=elapsed(name,backend)
        samples.append(process.memory_info().rss)
    finally:
        stop.set()
        thread.join()
    assert other["status"]=="OK"
    return dict(backend_import_s=import_s,cold_first_s=cold,warm_s=warm,
                estimated_first_call_overhead_s=max(0.,cold-warm),first_profile=profile,
                cold_peak_sample_bytes=cold_peak,warm_peak_sample_bytes=max(samples),
                rss_baseline_bytes=samples[0],rss_peak_sample_bytes=max(cold_peak,max(samples)),
                rss_sampling_interval_s=.005)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats",type=int,default=10)
    parser.add_argument("--out",type=Path,default=Path("g1-benchmark.json"))
    parser.add_argument("--memory",nargs=2,choices=None)
    args=parser.parse_args()
    if args.memory:
        print(json.dumps(memory_trial(*args.memory)))
        return
    if args.repeats<5:
        parser.error("at least five paired repetitions")
    import numba,llvmlite,scipy,psutil
    report=dict(python=sys.version,platform=platform.platform(),processor=platform.processor(),
                logical_cpus=os.cpu_count(),ram_bytes=psutil.virtual_memory().total,
                numpy=np.__version__,numba=numba.__version__,llvmlite=llvmlite.__version__,
                scipy=scipy.__version__,threads=1,repeats=args.repeats,revision=os.environ.get("GITHUB_SHA","local"),
                methodology="Alternating paired warm whole-solver times; separate cold/RSS processes; no profiling during timing.",cases={})
    for name in CASES:
        ref=call(name,"numpy")
        other=call(name,"numba")
        worst=compare(ref,other)
        times={b:[] for b in ("numpy","numba")}
        profiles={}
        for i in range(args.repeats):
            for backend in (("numpy","numba") if i%2==0 else ("numba","numpy")):
                duration,result=elapsed(name,backend)
                times[backend].append(duration)
                worst=max(worst,compare(ref,result))
        del ref,other,result
        for backend in times:
            profiles[backend]={}
            elapsed(name,backend,profiles[backend])
        memory={}
        for backend in times:
            memory[backend]=json.loads(subprocess.check_output(
                [sys.executable,str(Path(__file__).resolve()),"--memory",name,backend],text=True))
        a,b=stats(times["numpy"]),stats(times["numba"])
        record=dict(numpy=a,numba=b,median_speedup=a["median_s"]/b["median_s"],
                    paired_speedup={k.replace("_s","").replace("seconds","ratios"):v for k,v in stats([x/y for x,y in zip(times["numpy"],times["numba"])]).items()},
                    worst_normalized_error=worst,profiles=profiles,memory=memory)
        report["cases"][name]=record
        print(f"{name}: {a['median_s']:.6f}s -> {b['median_s']:.6f}s "
              f"({record['median_speedup']:.2f}x), IQR {a['iqr_s']:.6f}/{b['iqr_s']:.6f}s; "
              f"normalized error {worst:.3e}",flush=True)
        args.out.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
