"use strict";
const $=id=>document.getElementById(id);
let token="",project=null,runId=null,jobId=null,manifest=null,times=[0],timer=null,compareId=null,dirty=false,activeGeneration=0;
function status(s){$("status").textContent=s;}
async function api(path,method="GET",body){
  const options={method,headers:{}};
  if(method!=="GET"){options.headers["X-Aether-Token"]=token;options.headers["Content-Type"]="application/json";if(body!==undefined)options.body=JSON.stringify(body);}
  const r=await fetch("/api/v1"+path,options);const value=await r.json();
  if(!r.ok)throw Error(value.error||value.detail||"HTTP "+r.status);
  return value;
}
function bind(id,fn){$(id).addEventListener("click",()=>Promise.resolve(fn()).catch(e=>status(e.message)));}
function options(el,items){el.replaceChildren();for(const [v,label] of items){const o=document.createElement("option");o.value=v;o.textContent=label;el.append(o);}}
function updateProject(p){project=p;$("editor").value=JSON.stringify(p,null,2);$("title").textContent=p.title;$("revision").textContent="Revision "+p.revision+" • "+p.model.kind;dirty=false;$("stale").textContent=runId?"Selected run may belong to another revision":"";}
function edited(){try{return JSON.parse($("editor").value);}catch(e){throw Error("Invalid JSON: "+e.message);}}
async function refresh(){const p=await api("/projects");options($("projects"),p.map(x=>[x.id,x.title+" · r"+x.revision]));if(project)$("projects").value=project.project_id;if(project){const runs=await api("/projects/"+project.project_id+"/runs");options($("runs"),runs.map(x=>[x.id,x.status+" · r"+x.revision+" · "+x.id.slice(0,8)]));options($("comparison"),runs.map(x=>[x.id,x.status+" · r"+x.revision+" · "+x.id.slice(0,8)]));}}
async function save(){const p=edited();if(!project)throw Error("Select an experiment");if(p.project_id!==project.project_id)throw Error("Project identity cannot be edited");const exists=(await api("/projects")).some(x=>x.id===p.project_id);const v=await api(exists?"/projects/"+p.project_id:"/projects",exists?"PUT":"POST",p);updateProject(v);await refresh();status("Saved revision "+v.revision);return v;}
async function newProject(){const name=$("gallery").value;if(!name)throw Error("Choose a gallery example");updateProject(await api("/examples/"+name));await save();}
async function load(id){if(!id)throw Error("Select a frozen run");runId=id;compareId=null;manifest=await api("/runs/"+id);const tt=await api("/runs/"+id+"/times");times=tt.E;
  const preferred=["phi_V","A_z_T_m","E_z_V_m","E_y_V_m","B_T","E_V_m","D_x_C_m2","D_y_C_m2","E_x_V_m","H_z_A_m","H_x_A_m","H_y_A_m","B_x_T","B_y_T","H_A_m"];
  const fields=preferred.filter(k=>Object.hasOwn(manifest.fields,k));options($("field"),fields.map(k=>[k,k+" ["+manifest.fields[k].unit+"]"]));
  $("diagnostics").textContent=JSON.stringify(manifest.diagnostics,null,2);$("subtitle").textContent=manifest.status+" • Frozen revision "+manifest.revision+" • "+manifest.backend;
  $("time").max=String(times.length-1);$("time").value="0";$("stale").textContent=dirty||!project||manifest.revision!==project.revision||manifest.project_id!==project.project_id?"Frozen result differs from edited project":"";
  $("canvas2").hidden=true;if(fields.length)await draw();status("Loaded immutable run "+id.slice(0,8));}
function color(v,lo,hi){if(v===null)return "#a3a9b0";const t=Math.max(0,Math.min(1,(v-lo)/(hi-lo)));
  if(lo<0&&hi>0){const a=t<.5?t*2:(t-.5)*2;return t<.5?rgb(28+220*a,78+170*a,150+98*a):rgb(248-68*a,248-198*a,248-203*a);}
  return rgb(28+220*t,39+190*t,81+16*t);
}
function rgb(r,g,b){return "rgb("+Math.round(r)+","+Math.round(g)+","+Math.round(b)+")";}
function paint(canvas,data,scale){
  const c=canvas.getContext("2d"),W=canvas.width,H=canvas.height;const lo=scale[0],hi=scale[1],x=data.x_m,y=data.y_m;
  c.fillStyle="#ffffff";c.fillRect(0,0,W,H);c.font="14px system-ui";c.fillStyle="#172b42";
  c.fillText(data.field+" ["+data.unit+"]",65,25);c.fillText("x [m]",W/2,H-14);
  let left=75,top=45,w=W-185,h=H-105;
  if(y){const xr=x[x.length-1]-x[0]||1,yr=y[y.length-1]-y[0]||1;const ratio=xr/yr;
    if(w/h>ratio){let old=w;w=h*ratio;left+=(old-w)/2;}else{let old=h;h=w/ratio;top+=(old-h)/2;}
    const dx=w/x.length,dy=h/y.length;
    for(let i=0;i<x.length;i++)for(let j=0;j<y.length;j++){c.fillStyle=color(data.values[i][j],lo,hi);c.fillRect(left+i*dx,top+h-(j+1)*dy,Math.ceil(dx+.1),Math.ceil(dy+.1));}
    c.fillStyle="#172b42";c.fillText("y [m]",5,top+15);c.fillText(y[0].toPrecision(4),5,top+h);c.fillText(y[y.length-1].toPrecision(4),5,top+10);
  }else{
    c.strokeStyle="#157a99";c.lineWidth=2;c.beginPath();let started=false;
    data.values.forEach((v,i)=>{if(v===null){started=false;return;}const px=left+w*i/Math.max(1,x.length-1),py=top+h*(1-(v-lo)/(hi-lo));if(!started)c.moveTo(px,py);else c.lineTo(px,py);started=true;});c.stroke();
    c.fillStyle="#172b42";c.fillText(hi.toPrecision(4),3,top+10);c.fillText(lo.toPrecision(4),3,top+h);
  }
  c.strokeStyle="#172b42";c.lineWidth=1;c.strokeRect(left,top,w,h);c.fillStyle="#172b42";c.fillText(x[0].toPrecision(4),left,top+h+22);c.fillText(x[x.length-1].toPrecision(4),left+w-52,top+h+22);
  for(let i=0;i<100;i++){c.fillStyle=color(hi-(hi-lo)*i/99,lo,hi);c.fillRect(W-80,top+i*h/100,18,h/100+1);}
  c.fillStyle="#172b42";c.font="11px system-ui";c.fillText(hi.toExponential(2),W-60,top+8);c.fillText(lo.toExponential(2),W-60,top+h);
  c.fillText("Render stride: "+data.render_stride.join(" × ")+" · Grey = masked",left,top+h+43);
}
async function draw(){if(!runId||!$("field").value)return;const generation=++activeGeneration,field=$("field").value,index=Number($("time").value);
  const a=await api("/runs/"+runId+"/fields/"+field+"?index="+index);if(generation!==activeGeneration)return;
  let scale=a.scale,b=null;
  if(compareId){try{b=await api("/runs/"+compareId+"/fields/"+field+"?index="+index);if(b.unit!==a.unit)throw Error("Units differ");scale=[Math.min(a.scale[0],b.scale[0]),Math.max(a.scale[1],b.scale[1])];}catch(e){compareId=null;status("Comparison unavailable: "+e.message);}}
  if(generation!==activeGeneration)return;paint($("canvas"),a,scale);$("canvas2").hidden=!b;if(b)paint($("canvas2"),b,scale);
  $("timeLabel").textContent=a.time_s===null?"Static":index+" • "+a.time_s.toExponential(5)+" s";}
async function startRun(){if(dirty)await save();if(!project)throw Error("No saved project");if(jobId)throw Error("A job is already active");let j=await api("/projects/"+project.project_id+"/runs","POST");jobId=j.job_id;$("cancel").disabled=false;$("run").disabled=true;
  const current=jobId;
  async function poll(){try{const v=await api("/jobs/"+current);status(v.status+(v.total?" "+v.completed+"/"+v.total:""));if(["QUEUED","RUNNING","CANCELLING"].includes(v.status)){setTimeout(poll,250);return;}
      jobId=null;$("cancel").disabled=true;$("run").disabled=false;await refresh();if(v.run_id)await load(v.run_id);
    }catch(e){jobId=null;$("run").disabled=false;$("cancel").disabled=true;status(e.message);}}
  await poll();}
bind("new",newProject);bind("save",save);bind("duplicate",async()=>{const p=edited();p.project_id=crypto.randomUUID();p.revision=0;p.title+=" (copy)";updateProject(p);await save();});
bind("validate",async()=>{const p=edited();const r=await api("/projects/"+p.project_id+"/validate","POST",p);status(r.status==="OK"?"Project validated":r.error);});
bind("reopen",async()=>{updateProject(await api("/projects/"+$("projects").value));await refresh();});
bind("run",startRun);bind("cancel",async()=>{if(jobId)status((await api("/jobs/"+jobId+"/cancel","POST")).status);});
bind("loadrun",()=>load($("runs").value));bind("compare",async()=>{compareId=$("comparison").value;await draw();});
bind("probe",async()=>{if(!runId)throw Error("Run an experiment first");const q=new URLSearchParams({field:$("field").value,index:$("time").value,x_m:$("px").value,y_m:$("py").value});const v=await api("/runs/"+runId+"/probe?"+q);$("probeResult").textContent=JSON.stringify(v);});
bind("export",async()=>{if(!runId)throw Error("No frozen result");const r=await api("/runs/"+runId+"/exports","POST",{format:$("format").value,preset:$("preset").value,field:$("field").value,index:Number($("time").value)});$("download").href=r.url;$("download").hidden=false;status("Export ready");});
bind("sweep",async()=>{if(!project)throw Error("No project");if(dirty)await save();const v=await api("/projects/"+project.project_id+"/sweep","POST",{parameter:$("parameter").value,values:JSON.parse($("values").value),budget:8});$("sweepResult").textContent=JSON.stringify(v,null,2);await refresh();});
bind("theme",()=>document.body.classList.toggle("dark"));
bind("step",async()=>{$("time").value=String((Number($("time").value)+1)%times.length);await draw();});
bind("play",()=>{if(timer){clearInterval(timer);timer=null;$("play").textContent="Play";}else{timer=setInterval(()=>{$("time").value=String((Number($("time").value)+1)%times.length);draw().catch(e=>status(e.message));},200);$("play").textContent="Pause";}});
$("time").addEventListener("input",()=>draw().catch(e=>status(e.message)));$("field").addEventListener("change",()=>draw().catch(e=>status(e.message)));
$("editor").addEventListener("input",()=>{dirty=true;$("stale").textContent="Unsaved edits • frozen result unchanged";});
(async()=>{token=(await api("/session")).token;const g=await api("/examples");options($("gallery"),g.map(x=>[x,x]));await refresh();status("Local session ready • choose an experiment");})().catch(e=>status(e.message));
