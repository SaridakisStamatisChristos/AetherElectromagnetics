"""Bounded spawned experiment batches. Partial staging is never exposed as a complete batch."""
from pathlib import Path
import multiprocessing as mp
import os,queue,shutil,threading,time,uuid
from .models import Project
from .sdk import sweep,refinement_study,boundary_sensitivity,dispersion_study
from .workspace import load_run
from .validation import DomainError,ResourceLimit

def _execute(project,kind,data,stage,messages):
    try:
        p=Project.model_validate(project)
        if kind=="sweep":result=sweep(p,data["parameter"],data["values"],min(data.get("budget",8),8),stage)
        elif kind=="refinement":result={"cases":refinement_study(p,workspace=stage),"method":"manufactured three-grid continuum error"}
        elif kind=="boundary":result=boundary_sensitivity(p,data.get("point_m"),tuple(data.get("factors",[1,2,3])),stage)
        elif kind=="dispersion":result=dispersion_study(p,workspace=stage)
        else:raise DomainError("unknown study")
        messages.put(("OK",result),timeout=10)
    except ResourceLimit as e:messages.put(("RESOURCE_LIMIT",str(e)),timeout=5)
    except (ValueError,KeyError,TypeError) as e:messages.put(("DOMAIN_ERROR",str(e)),timeout=5)
    except Exception:messages.put(("NUMERIC_FAILURE","batch execution failed"),timeout=5)

class StudyJobs:
    def __init__(self,root,timeout=240):
        self.root=Path(root);self.timeout=timeout;self.lock=threading.RLock();self.ctx=mp.get_context("spawn");self.jobs={}
    def active(self):
        with self.lock:return any(j["status"]=="RUNNING" for j in self.jobs.values())
    def start(self,p,kind,data,workspace):
        if kind not in ("sweep","refinement","boundary","dispersion"):raise DomainError("unknown study")
        with self.lock:
            if self.active():raise ResourceLimit("one active batch")
            if len(self.jobs)>=32:
                for k in list(self.jobs)[:16]:self.jobs.pop(k)
            jid=str(uuid.uuid4());stage=self.root/".jobs"/jid;stage.mkdir(parents=True)
            messages=self.ctx.Queue(maxsize=1);proc=self.ctx.Process(target=_execute,args=(p.model_dump(mode="json"),kind,data,str(stage),messages),daemon=True)
            j={"id":jid,"status":"RUNNING","result":None,"error":None,"stage":stage,"workspace":Path(workspace),"process":proc,"messages":messages,"cancelled":False}
            self.jobs[jid]=j
            try:proc.start()
            except BaseException:
                self.jobs.pop(jid);messages.close();shutil.rmtree(stage,ignore_errors=True);raise
            threading.Thread(target=self._monitor,args=(j,),daemon=True).start()
            return self.get(jid)
    def _monitor(self,j):
        proc=j["process"];messages=j["messages"];started=time.monotonic();response=None;timedout=False
        moved=[]
        try:
            while proc.is_alive() or response is None:
                try:response=messages.get(timeout=.1)
                except queue.Empty:pass
                with self.lock:
                    timedout=time.monotonic()-started>self.timeout
                    if j["cancelled"] or timedout:
                        if proc.is_alive():proc.terminate()
                        break
                if not proc.is_alive():break
            proc.join(timeout=3)
            if proc.is_alive():proc.terminate();proc.join(timeout=3)
            if response is None:
                try:response=messages.get_nowait()
                except queue.Empty:pass
            with self.lock:
                if j["cancelled"]:j["status"]="CANCELLED";return
                if timedout:j["status"]="RESOURCE_LIMIT";j["error"]="batch timeout";return
                if not response or proc.exitcode!=0:j["status"]="NUMERIC_FAILURE";j["error"]="batch worker failed";return
                status,payload=response
                if status!="OK":j["status"]=status;j["error"]=payload;return
                cases=payload if isinstance(payload,list) else payload["cases"]
                dest=j["workspace"]/"runs";dest.mkdir(parents=True,exist_ok=True)
                if dest.is_symlink():raise DomainError("unsafe run destination")
                # Validate every child before publishing any.
                children=[]
                for case in cases:
                    rid=case.get("run_id")
                    if rid:
                        source=j["stage"]/"runs"/rid;run=load_run(source)
                        if run.status!=case["status"] or (dest/rid).exists():raise DomainError("child result mismatch")
                        children.append((source,dest/rid))
                for source,target in children:os.rename(source,target);moved.append(target)
                j["result"]=payload;j["status"]="OK"
        except Exception:
            for target in moved:shutil.rmtree(target,ignore_errors=True)
            with self.lock:j["status"]="NUMERIC_FAILURE";j["error"]="batch publication failed"
        finally:
            messages.close();shutil.rmtree(j["stage"],ignore_errors=True)
    def get(self,jid):
        with self.lock:
            j=self.jobs[jid]
            return {k:j[k] for k in ("id","status","result","error")}
    def cancel(self,jid):
        with self.lock:
            j=self.jobs[jid]
            if j["status"]=="RUNNING":j["cancelled"]=True
            return self.get(jid)
    def wait(self,jid):
        while True:
            result=self.get(jid)
            if result["status"]!="RUNNING":return result
            time.sleep(.1)
    def close(self):
        with self.lock:
            for j in self.jobs.values():
                if j["status"]=="RUNNING":
                    j["cancelled"]=True
                    if j["process"].is_alive():j["process"].terminate();j["process"].join(timeout=3)
