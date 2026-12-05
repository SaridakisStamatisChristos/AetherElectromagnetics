"""Cancellable browser video export with process isolation and manifest-last publication."""
from pathlib import Path
import multiprocessing as mp
import threading,queue,time,uuid,os,shutil
from .validation import DomainError,ResourceLimit
from .video import frames,video,validate_timeline
from .views import view_spec
from .publication import Publication

def _worker(run_path,stage,field,fps,seconds,pixels,publication,event,messages):
    try:
        manifest=frames(run_path,Path(stage)/"frames",fps=fps,seconds=seconds,field=field,cancel=event.is_set,pixels=pixels,publication=publication)
        messages.put(("phase","ENCODING"),timeout=10)
        try:
            video(manifest,Path(stage)/"video.mp4",cancel=event.is_set)
            status="OK"
        except NotImplementedError:status="UNSUPPORTED"
        messages.put(("result",status),timeout=10)
    except Exception as e:
        try:messages.put(("result","CANCELLED" if event.is_set() else "NUMERIC_FAILURE"),timeout=5)
        except queue.Full:pass

class VideoJobs:
    def __init__(self):
        self.ctx=mp.get_context("spawn");self.lock=threading.RLock();self.jobs={}
    def start(self,run,field,directory,fps=30,seconds=6,pixels=(1280,720),publication=None):
        if run.status!="OK" or view_spec(run,field)["time_axis"] is None:
            raise DomainError("video requires frozen wave field")
        validate_timeline(fps,seconds,pixels)
        settings=Publication.model_validate(publication or {}).model_dump(mode="json")
        directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
        if directory.is_symlink():raise DomainError("unsafe figure directory")
        with self.lock:
            if any(j["status"] in ("RENDERING","ENCODING","CANCELLING") for j in self.jobs.values()):raise ResourceLimit("one active video export")
            if len(self.jobs)>=32:
                for k in list(self.jobs)[:16]:self.jobs.pop(k)
            eid=str(uuid.uuid4());stage=directory/(".video-"+eid);stage.mkdir()
            event=self.ctx.Event();messages=self.ctx.Queue(maxsize=4)
            proc=self.ctx.Process(target=_worker,args=(str(run.path),str(stage),field,fps,seconds,pixels,settings,event,messages),daemon=True)
            j={"id":eid,"project_id":run.manifest["project_id"],"status":"RENDERING","directory":directory,
               "stage":stage,"event":event,"messages":messages,"process":proc,"cancel_at":None}
            self.jobs[eid]=j
            try:proc.start()
            except BaseException:
                self.jobs.pop(eid);messages.close();shutil.rmtree(stage,ignore_errors=True);raise
            threading.Thread(target=self._monitor,args=(eid,),daemon=True).start()
            return self.get(eid)
    def _monitor(self,eid):
        with self.lock:j=self.jobs[eid]
        proc=j["process"];messages=j["messages"];started=time.monotonic();result=None
        try:
            while True:
                try:
                    msg=messages.get(timeout=.1)
                    if msg[0]=="phase":
                        with self.lock:
                            if not j["event"].is_set():j["status"]=msg[1]
                    else:result=msg[1]
                except queue.Empty:pass
                with self.lock:
                    now=time.monotonic()
                    if now-started>600 and j["cancel_at"] is None:
                        j["event"].set();j["cancel_at"]=now;j["status"]="CANCELLING"
                    if j["cancel_at"] is not None and now-j["cancel_at"]>3 and proc.is_alive():proc.terminate()
                if not proc.is_alive():
                    proc.join()
                    while True:
                        try:
                            msg=messages.get_nowait()
                            if msg[0]=="result":result=msg[1]
                        except queue.Empty:break
                    break
            with self.lock:
                if j["event"].is_set():j["status"]="CANCELLED"
                elif result in ("OK","UNSUPPORTED") and proc.exitcode==0:
                    os.rename(j["stage"],j["directory"]/eid);j["status"]=result
                else:j["status"]="NUMERIC_FAILURE"
        except Exception:
            with self.lock:j["status"]="NUMERIC_FAILURE"
        finally:
            if proc.is_alive():proc.terminate();proc.join(timeout=3)
            messages.close();shutil.rmtree(j["stage"],ignore_errors=True)
    def get(self,eid):
        with self.lock:
            j=self.jobs[eid];r={k:j[k] for k in ("id","project_id","status")}
            if j["status"] in ("OK","UNSUPPORTED"):
                r["manifest_url"]=f"/api/v1/videos/{j['project_id']}/{eid}/manifest"
                r["url"]=f"/api/v1/videos/{j['project_id']}/{eid}/"+("video" if j["status"]=="OK" else "manifest")
            return r
    def cancel(self,eid):
        with self.lock:
            j=self.jobs[eid]
            if j["status"] in ("RENDERING","ENCODING"):
                j["status"]="CANCELLING";j["cancel_at"]=time.monotonic();j["event"].set()
            return self.get(eid)
    def close(self):
        with self.lock:
            for j in self.jobs.values():
                if j["process"].is_alive():
                    j["event"].set();j["process"].terminate();j["process"].join(timeout=3)
