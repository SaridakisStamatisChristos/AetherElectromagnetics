"""Spawn-isolated local job execution with bounded progress and staged publication."""
from pathlib import Path
import multiprocessing as mp
import queue,threading,time,shutil,uuid,os
from .sdk import solve
from .workspace import load_run
from .models import Project
from .validation import DomainError,ResourceLimit
from .resources import project_estimate

def _worker(project,stage,event,messages):
    try:
        def progress(n,total):
            if n==total or n%max(1,total//100)==0:
                try:messages.put_nowait(("progress",n,total))
                except queue.Full:pass
        run=solve(Project.model_validate(project),stage,cancel=event.is_set,progress=progress)
        messages.put(("result",run.run_id,run.status),timeout=10)
    except Exception as e:
        try:messages.put(("error",type(e).__name__),timeout=5)
        except queue.Full:pass

class Jobs:
    def __init__(self,root,timeout=120):
        self.root=Path(root);self.timeout=timeout;self.lock=threading.RLock()
        self.ctx=mp.get_context("spawn");self.jobs={}
    def active(self):
        with self.lock:return any(j["status"] in ("QUEUED","RUNNING","CANCELLING") for j in self.jobs.values())
    def start(self,p,workspace):
        project_estimate(p)
        with self.lock:
            if any(j["status"] in ("QUEUED","RUNNING","CANCELLING") for j in self.jobs.values()):raise ResourceLimit("one active local job allowed")
            if len(self.jobs)>=64:
                done=[k for k,j in self.jobs.items() if j["status"] not in ("QUEUED","RUNNING","CANCELLING")]
                for k in done[:32]:self.jobs.pop(k)
            id=str(uuid.uuid4());stage=self.root/".jobs"/id;stage.mkdir(parents=True)
            event=self.ctx.Event();messages=self.ctx.Queue(maxsize=32)
            proc=self.ctx.Process(target=_worker,args=(p.model_dump(mode="json"),str(stage),event,messages),daemon=True)
            j={"status":"QUEUED","job_id":id,"project_id":str(p.project_id),"revision":p.revision,"completed":0,"total":None,
               "run_id":None,"event":event,"process":proc,"messages":messages,"stage":stage,"workspace":Path(workspace),"cancel_at":None}
            self.jobs[id]=j
            try:proc.start()
            except BaseException:
                self.jobs.pop(id);shutil.rmtree(stage,ignore_errors=True);messages.close();raise
            j["status"]="RUNNING"
            threading.Thread(target=self._monitor,args=(id,),daemon=True).start()
            return self.get(id)
    def _monitor(self,id):
        with self.lock:j=self.jobs[id]
        proc=j["process"];messages=j["messages"];started=time.monotonic();result=None
        timedout=False
        try:
            while True:
                try:
                    msg=messages.get(timeout=.1)
                    if msg[0]=="progress":
                        with self.lock:j["completed"],j["total"]=msg[1:]
                    else:result=msg
                except queue.Empty:pass
                with self.lock:
                    now=time.monotonic()
                    if now-started>self.timeout and j["cancel_at"] is None:
                        timedout=True;j["cancel_at"]=now;j["event"].set();j["status"]="CANCELLING"
                    if j["cancel_at"] is not None and now-j["cancel_at"]>2 and proc.is_alive():proc.terminate()
                if not proc.is_alive():
                    proc.join()
                    while True:
                        try:
                            msg=messages.get_nowait()
                            if msg[0]!="progress":result=msg
                        except queue.Empty:break
                    break
            with self.lock:
                if j["event"].is_set():
                    j["status"]="RESOURCE_LIMIT" if timedout else "CANCELLED"
                elif result and result[0]=="result" and proc.exitcode==0:
                    run_id,status=result[1:]
                    source=j["stage"]/"runs"/run_id
                    run=load_run(source/"run.json")
                    if run.status!=status:raise DomainError("worker status mismatch")
                    dest=j["workspace"]/"runs";dest.mkdir(parents=True,exist_ok=True)
                    os.rename(source,dest/run_id)
                    j["status"]=status;j["run_id"]=run_id
                else:j["status"]="NUMERIC_FAILURE"
        except Exception:
            with self.lock:j["status"]="NUMERIC_FAILURE"
        finally:
            if proc.is_alive():proc.terminate();proc.join(timeout=3)
            messages.close();shutil.rmtree(j["stage"],ignore_errors=True)
    def get(self,id):
        with self.lock:
            if id not in self.jobs:raise KeyError(id)
            j=self.jobs[id]
            return {k:j[k] for k in ("status","job_id","project_id","revision","completed","total","run_id")}
    def cancel(self,id):
        with self.lock:
            j=self.jobs[id]
            if j["status"] in ("QUEUED","RUNNING"):
                j["status"]="CANCELLING";j["cancel_at"]=time.monotonic();j["event"].set()
            return self.get(id)
    def close(self):
        with self.lock:
            for j in self.jobs.values():
                if j["process"].is_alive():
                    j["event"].set();j["process"].terminate();j["process"].join(timeout=3)
