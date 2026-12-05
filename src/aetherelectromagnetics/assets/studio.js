"use strict";
const $=id=>document.getElementById(id);
let token="",project=null,runId=null,jobId=null,manifest=null,times=[0],timer=null,compareId=null,dirty=false,activeGeneration=0,videoId=null,activeScale=null,lastPreview=null,viewTransform=null;
function status(s){$("status").textContent=s;}
async function api(path,method="GET",body){
  const options={method,headers:{}};
  if(method!=="GET"){options.headers["X-Aether-Token"]=token;options.headers["Content-Type"]="application/json";if(body!==undefined)options.body=JSON.stringify(body);}
  const r=await fetch("/api/v1"+path,options);const value=await r.json();
  if(!r.ok)throw Error(value.error||value.detail||"HTTP "+r.status);
  return value;
}
function bind(id,fn){$(id).addEventListener("click",()=>Promise.resolve().then(fn).catch(e=>status(e.message)));}
function options(el,items){el.replaceChildren();for(const [v,label] of items){const o=document.createElement("option");o.value=v;o.textContent=label;el.append(o);}}
let batchId=null,projectSchema=null,validationGeneration=0,validationTimer=null,validEdit=true;
function resolved(sc,value){
  if(!sc)return {};
  if(sc.$ref){const key=sc.$ref.split("/").pop();return resolved(projectSchema.$defs[key],value);}
  const alternatives=sc.oneOf||sc.anyOf;
  if(alternatives){
    if(value&&typeof value==="object"&&value.kind&&sc.discriminator?.mapping?.[value.kind])
      return resolved({$ref:sc.discriminator.mapping[value.kind]},value);
    const chosen=alternatives.find(a=>value===null?resolved(a).type==="null":resolved(a).type!=="null");
    return chosen?resolved(chosen,value):sc;
  }
  return sc;
}
function valueAt(obj,path){for(const k of path)obj=obj[k];return obj;}
function schemaAt(path,data){
  let sc=projectSchema,v=data;
  for(const key of path){
    sc=resolved(sc,v);
    if(sc.type==="array")sc=sc.prefixItems?.[Number(key)]||sc.items||{};
    else sc=sc.properties?.[key]||sc.additionalProperties||{};
    v=v?.[key];
  }
  return sc;
}
function seedValue(sc,path,p){
  if(sc?.default!==undefined&&sc.default!==null)return structuredClone(sc.default);
  const c=resolved(sc,undefined);
  if(c.default!==undefined&&c.default!==null)return structuredClone(c.default);
  if(c.const!==undefined)return c.const;
  if(c.enum)return c.enum[0];
  const model=p.model, electric=model.kind==="electrostatic_fv2d";
  const domain=model.domain||{origin_m:[0,0],length_m:Array.isArray(model.length_m)?model.length_m:[model.length_m||1,1]};
  const bounds=[...domain.origin_m,domain.origin_m[0]+domain.length_m[0],domain.origin_m[1]+domain.length_m[1]];
  const key=String(path.at(-1)), parent=String(path.at(-2));
  if(key==="id")return "item-"+crypto.randomUUID().slice(0,8);
  if(key==="material_id")return model.background_material||model.material?.id||model.materials?.[0]?.id||"vacuum";
  if(key==="unit"&&parent!=="coordinates")return electric?"C/m^3":"A/m^2";
  if(key==="bounds_m")return parent==="field_lines"?[[-1,-1,-1],[1,1,1]]:model.kind==="yee1d"?[0,model.length_m]:bounds;
  if(key==="position_m"||key==="center_m")return [0,0,0];
  if(key==="radius_m")return Math.min(...domain.length_m)/4;
  if(key==="index")return model.kind==="tmz2d"?model.intervals.map(n=>Math.floor(n/2)):[Math.floor(model.intervals/2)];
  if(key==="seeds_m")return [[.25,0,0]];
  if(key==="step_m")return .01;
  if(key==="bounds_m"&&parent==="field_lines")return [[-1,-1,-1],[1,1,1]];
  if(c.type==="object"){const result={};for(const [k,q] of Object.entries(c.properties||{}))if(q.default!==undefined||q.const!==undefined||(c.required||[]).includes(k))result[k]=seedValue(q,[...path,k],p);return result;}
  if(c.type==="array"){
    if(c.prefixItems)return c.prefixItems.map((q,i)=>seedValue(q,[...path,i],p));
    return Array.from({length:c.minItems||0},(_,i)=>seedValue(c.items,[...path,i],p));
  }
  if(c.type==="integer"||c.type==="number")return c.minimum??(c.exclusiveMinimum!==undefined?Math.max(1,c.exclusiveMinimum+1):0);
  if(c.type==="boolean")return false;
  if(c.type==="null")return null;
  return "";
}
function markEdited(data,rebuild=false){
  $("editor").value=JSON.stringify(data,null,2);dirty=true;$("stale").textContent="Unsaved edits • frozen result unchanged";
  if(rebuild)structured(data);
  scheduleValidation();
}
function updateButtons(){
  $("run").disabled=!!jobId||!!batchId||!validEdit||!project;
  $("save").disabled=!validEdit||!project;
}
function scheduleValidation(){
  const gen=++validationGeneration;clearTimeout(validationTimer);
  // Only latest response may affect controls; Save/Run independently validate on server.
  validationTimer=setTimeout(async()=>{
    try{
      const data=edited();
      if(!project||data.project_id!==project.project_id)throw Error("Project identity cannot be edited");
      const checked=await api("/projects/"+data.project_id+"/validate","POST",data);
      if(gen!==validationGeneration)return;
      validEdit=checked.status==="OK";
      $("validation").textContent=validEdit?JSON.stringify({realized:checked.realized,budget:checked.budget},null,2):JSON.stringify(checked.issues,null,2);
    }catch(e){if(gen!==validationGeneration)return;validEdit=false;$("validation").textContent=e.message;}
    updateButtons();
  },160);
}
function structured(p){
  const root=$("structured"),opened=new Set([...root.querySelectorAll("details[open]")].map(d=>d.dataset.path));root.replaceChildren();
  function button(label,fn,parent){const b=document.createElement("button");b.type="button";b.textContent=label;b.addEventListener("click",()=>{try{fn();}catch(e){status(e.message);}});parent.append(b);return b;}
  function set(path,value,rebuild=false){
    const data=edited();let node=data;for(const k of path.slice(0,-1))node=node[k];node[path.at(-1)]=value;markEdited(data,rebuild);
  }
  function render(value,path,parent){
    const key=path.at(-1),raw=schemaAt(path,p),sc=resolved(raw,value);
    if(path.length>10||(key==="kind"&&!(path[1]==="sources"&&path.length===4))||key==="unit"||key==="unit_convention"||key==="constant_set"||key==="dtype")return;
    if(value===null){
      const alternatives=raw.anyOf||raw.oneOf||[];
      const nonNull=alternatives.find(q=>resolved(q).type!=="null");
      if(nonNull)button("Configure "+String(key),()=>{
        let v=seedValue(nonNull,path,p);
        if(key==="field_lines")v={seeds_m:[[.25,0,0]],bounds_m:[[-1,-1,-1],[1,1,1]],step_m:.01,steps:100,min_field:0};
        if(key==="current")v={index:p.model.kind==="tmz2d"?p.model.intervals.map(n=>Math.floor(n/2)):[Math.max(1,Math.floor(p.model.intervals/2))],amplitude_A_m2:.01,center_s:1e-10,width_s:1e-10};
        if(key==="flux_sphere")v={center_m:[0,0,0],radius_m:.5,orders:[8,16,32,64]};
        if(key==="mode")v=p.model.kind==="tmz2d"?[1,1]:1;
        if(key==="dt_s"){const m=p.model,n=Array.isArray(m.intervals)?m.intervals:[m.intervals],L=Array.isArray(m.length_m)?m.length_m:[m.length_m];v=.5/(299792458*Math.hypot(...n.map((a,i)=>a/L[i])));}
        set(path,v,true);
      },parent);
      return;
    }
    const nullable=(raw.anyOf||[]).some(q=>resolved(q).type==="null");
    if(typeof value==="object"){
      const d=document.createElement("details"),summary=document.createElement("summary");summary.textContent=String(key).replaceAll("_"," ");d.dataset.path=path.join(".");d.open=opened.has(d.dataset.path);d.append(summary);parent.append(d);
      if(raw.discriminator&&path[0]==="model"&&path[1]==="boundaries"){
        const electric=p.model.kind==="electrostatic_fv2d",choices=electric?["potential","normal_D"]:["vector_potential","normal_reluctivity_flux"];
        const select=document.createElement("select");select.setAttribute("aria-label",path.join(".")+".kind");options(select,choices.map(x=>[x,x]));select.value=value.kind;d.append(select);
        select.addEventListener("change",()=>{const v=seedValue({$ref:raw.discriminator.mapping[select.value]},path,p);v.kind=select.value;v.label=value.label;set(path,v,true);});
      }
      for(const [k,v] of Object.entries(value)){
        render(v,[...path,k],d);
        if(Array.isArray(value)&&!sc.prefixItems&&value.length>(sc.minItems||0))button("Remove "+k,()=>{const a=valueAt(edited(),path);a.splice(Number(k),1);set(path,a,true);},d);
      }
      if(Array.isArray(value)&&!sc.prefixItems&&sc.items&&value.length<(sc.maxItems||128))button("Add "+String(key),()=>{const a=valueAt(edited(),path);const v=seedValue(sc.items,[...path,a.length],p);a.push(v);set(path,a,true);},d);
      if(nullable)button("Clear "+String(key),()=>set(path,null,true),d);
      return;
    }
    const label=document.createElement("label");label.textContent=String(key).replaceAll("_"," ");let input;
    let choices=sc.enum;
    if(path.join(".")==="solver.method")choices=["yee1d","tmz2d"].includes(p.model.kind)?["auto","yee_reference","yee_numba"]:["auto",p.model.kind.endsWith("fv2d")||p.model.kind==="magnetostatic_az2d"?"fv_direct":"analytic"];
    if(choices){input=document.createElement("select");options(input,choices.map(x=>[String(x),String(x)]));input.value=value;}
    else{
      input=document.createElement("input");input.type=typeof value==="number"?"number":typeof value==="boolean"?"checkbox":"text";
      if(input.type==="number"){input.step=sc.type==="integer"?"1":"any";if(sc.minimum!==undefined)input.min=sc.minimum;if(sc.maximum!==undefined)input.max=sc.maximum;}
      if(input.type==="checkbox")input.checked=value;else input.value=value;
    }
    input.setAttribute("aria-label",path.join("."));
    input.addEventListener("change",()=>{try{const v=input.type==="number"?Number(input.value):input.type==="checkbox"?input.checked:input.value;if(input.type==="number"&&(input.value.trim()===""||!Number.isFinite(v)||sc.type==="integer"&&!Number.isInteger(v)))throw Error("Valid finite numeric value required");if(key==="kind"&&path[1]==="sources"){const data=edited(),src=valueAt(data,path.slice(0,-1));src.kind=v;src.bounds_m=v==="rectangle"?seedValue({},[...path.slice(0,-1),"bounds_m"],data):null;markEdited(data,true);}else set(path,v);}catch(e){status(e.message);}});
    label.append(input);parent.append(label);
    if(nullable)button("Clear "+String(key),()=>set(path,null,true),parent);
  }
  render(p.model,["model"],root);render(p.solver,["solver"],root);render(p.outputs,["outputs"],root);render(p.timeline,["timeline"],root);render(p.view,["view"],root);
  const m=p.model;
  $("boundaryStudy").disabled=m.kind!=="magnetostatic_az2d";$("boundaryStudy").title="Requires homogeneous finite magnetic box with fixed rectangular currents";
  $("refinementStudy").disabled=!["electrostatic_fv2d","magnetostatic_az2d"].includes(m.kind);$("refinementStudy").title="Requires manufactured homogeneous scalar sine reference";
  $("dispersionStudy").disabled=!["yee1d","tmz2d"].includes(m.kind)||m.mode===null||!!m.current||!!m.regions?.length||!!m.material?.sigma_S_m;
  $("dispersionStudy").title="Requires source-free homogeneous lossless eigenmode";
}
function updateProject(p){++validationGeneration;clearTimeout(validationTimer);validEdit=true;project=p;$("editor").value=JSON.stringify(p,null,2);structured(p);$("title").textContent=p.title;$("revision").textContent="Revision "+p.revision+" • "+p.model.kind;dirty=false;updateButtons();$("stale").textContent=runId?"Selected run may belong to another revision":"";}
function edited(){try{return JSON.parse($("editor").value);}catch(e){throw Error("Invalid JSON: "+e.message);}}
async function refresh(){const p=await api("/projects");options($("projects"),p.map(x=>[x.id,x.title+" · r"+x.revision]));if(project)$("projects").value=project.project_id;if(project){const runs=await api("/projects/"+project.project_id+"/runs");options($("runs"),runs.map(x=>[x.id,x.status+" · r"+x.revision+" · "+x.id.slice(0,8)]));options($("comparison"),runs.map(x=>[x.id,x.status+" · r"+x.revision+" · "+x.id.slice(0,8)]));}}
async function save(){const p=edited();if(!project)throw Error("Select an experiment");if(p.project_id!==project.project_id)throw Error("Project identity cannot be edited");const checked=await api("/projects/"+p.project_id+"/validate","POST",p);if(checked.status!=="OK"){$("validation").textContent=JSON.stringify(checked.issues,null,2);throw Error(checked.error);}const exists=(await api("/projects")).some(x=>x.id===p.project_id);const v=await api(exists?"/projects/"+p.project_id:"/projects",exists?"PUT":"POST",p);updateProject(v);await refresh();status("Saved revision "+v.revision);return v;}
async function newProject(){const name=$("gallery").value;if(!name)throw Error("Choose a gallery example");updateProject(await api("/examples/"+name));await save();}
async function load(id){pausePlayback();$("download").hidden=true;$("downloadMeta").hidden=true;if(!id)throw Error("Select a frozen run");runId=id;compareId=null;$("runs").value=id;manifest=await api("/runs/"+id);const tt=await api("/runs/"+id+"/times");times=tt.E;const config=await api("/runs/"+id+"/presentation");$("videoFps").value=config.fps;$("videoSeconds").value=config.seconds;
  const fields=await api("/runs/"+id+"/views");options($("field"),fields.map(s=>[s.name,s.name+" ["+s.unit+"]"+(s.kind.startsWith("approximate")?" ≈":"")]));
  $("diagnostics").textContent=JSON.stringify(manifest.diagnostics,null,2);$("subtitle").textContent=manifest.status+" • Frozen revision "+manifest.revision+" • "+manifest.backend;
  $("time").max=String(times.length-1);$("time").value="0";$("stale").textContent=dirty||!project||manifest.revision!==project.revision||manifest.project_id!==project.project_id?"Frozen result differs from edited project":"";
  $("canvas2").hidden=true;if(fields.length)await draw();paintHistory(await api("/runs/"+id+"/history"));const charts=await api("/runs/"+id+"/diagnostic-series");options($("diagnosticChoice"),charts.map(x=>[x.id,x.label]));options($("plateDiagnostic"),[["","Preset default"],...(times.length>1?[["probe","Native probe history"]]:[]),...charts.map(x=>[x.id,x.label])]);await diagnosticDraw();status("Loaded immutable run "+id.slice(0,8));}
function rgb(r,g,b){return "rgb("+Math.round(r)+","+Math.round(g)+","+Math.round(b)+")";}
function palette(t,stops){const p=Math.max(0,Math.min(1,t))*(stops.length-1),i=Math.min(stops.length-2,Math.floor(p)),a=p-i;return rgb(...stops[i].map((v,j)=>v+(stops[i+1][j]-v)*a));}
function color(v,lo,hi){if(v===null)return "#a3a9b0";const t=(v-lo)/(hi-lo);
  return lo<0&&hi>0?palette(t,[[35,73,137],[119,167,206],[248,248,245],[237,163,91],[160,53,31]]):palette(t,[[0,32,77],[62,76,108],[124,123,118],[190,171,94],[255,233,69]]);
}
function edges(values,lo,hi){return [lo,...values.slice(1).map((v,i)=>(v+values[i])/2),hi];}
function contourSegments(data,levels){const x=data.x_m,y=data.y_m,z=data.values,result=[];
  for(const level of levels)for(let i=0;i<x.length-1;i++)for(let j=0;j<y.length-1;j++){
    const corners=[[x[i],y[j],z[i][j]],[x[i+1],y[j],z[i+1][j]],[x[i+1],y[j+1],z[i+1][j+1]],[x[i],y[j+1],z[i][j+1]]];if(corners.some(p=>p[2]===null))continue;
    const points=[];for(let k=0;k<4;k++){const a=corners[k],b=corners[(k+1)%4];if((a[2]<level)===(b[2]<level))continue;const t=(level-a[2])/(b[2]-a[2]);points.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]);}
    if(points.length===2)result.push(points);else if(points.length===4){const center=corners.reduce((s,p)=>s+p[2],0)/4;if((center<level)===(corners[0][2]<level))result.push([points[0],points[1]],[points[2],points[3]]);else result.push([points[0],points[3]],[points[1],points[2]]);}
  }return result;
}
function paint(canvas,data,scale){
  const c=canvas.getContext("2d"),W=canvas.width,H=canvas.height,lo=scale[0],hi=scale[1],x=data.x_m,y=data.y_m,extent=data.extent_m;
  const dark=document.body.classList.contains("dark"),ink=dark?"#e8edf5":"#172b42",bg=dark?"#162438":"#fff";
  c.fillStyle=bg;c.fillRect(0,0,W,H);c.font="14px system-ui";c.fillStyle=ink;
  c.fillText(data.field+" ["+data.unit+"] • "+data.value_kind,55,25);c.fillText("x [m]",W/2,H-12);
  let left=75,top=45,w=W-185,h=H-105;
  const xlo=extent[0],xhi=extent[1],xr=xhi-xlo||1;
  let fy=null;
  if(y){const ylo=extent[2],yhi=extent[3],yr=yhi-ylo||1,ratio=xr/yr;
    if(w/h>ratio){let old=w;w=h*ratio;left+=(old-w)/2;}else{let old=h;h=w/ratio;top+=(old-h)/2;}
    const fx=v=>left+(v-xlo)/xr*w;fy=v=>top+h-(v-ylo)/yr*h;
    const xe=edges(x,xlo,xhi),ye=edges(y,ylo,yhi);
    for(let i=0;i<x.length;i++)for(let j=0;j<y.length;j++){c.fillStyle=color(data.values[i][j],lo,hi);c.fillRect(fx(xe[i]),fy(ye[j+1]),Math.max(1,fx(xe[i+1])-fx(xe[i])+.2),Math.max(1,fy(ye[j])-fy(ye[j+1])+.2));}
    c.save();c.beginPath();c.rect(left,top,w,h);c.clip();
    if($("showGrid").checked){c.strokeStyle="rgba(50,60,70,.23)";c.lineWidth=.5;c.beginPath();for(const v of x){c.moveTo(fx(v),top);c.lineTo(fx(v),top+h);}for(const v of y){c.moveTo(left,fy(v));c.lineTo(left+w,fy(v));}c.stroke();}
    if($("showContours").checked){const levels=Array.from({length:7},(_,i)=>lo+(i+1)*(hi-lo)/8);c.strokeStyle="rgba(15,25,35,.55)";c.lineWidth=.8;c.beginPath();for(const [a,b] of contourSegments(data,levels)){c.moveTo(fx(a[0]),fy(a[1]));c.lineTo(fx(b[0]),fy(b[1]));}c.stroke();}
    if($("showGeometry").checked){
      for(const reg of data.regions){const b=reg.bounds_m;if(b.length!==4)continue;c.strokeStyle="#f1a33a";c.lineWidth=2;c.strokeRect(fx(b[0]),fy(b[3]),fx(b[2])-fx(b[0]),fy(b[1])-fy(b[3]));c.fillStyle="#111";c.font="12px system-ui";c.fillText(reg.material_id,fx(b[0])+4,fy(b[3])+15);}
      for(const src of data.sources){c.strokeStyle=src.sign<0?"#2181b2":"#d94f4d";c.fillStyle=c.strokeStyle;c.lineWidth=2;
        if(src.kind==="rectangle"){const b=src.bounds_m;c.setLineDash([5,3]);c.strokeRect(fx(b[0]),fy(b[3]),fx(b[2])-fx(b[0]),fy(b[1])-fy(b[3]));c.setLineDash([]);c.fillText(src.label,fx(b[0])+4,fy(b[3])+15);}
        else if(src.position_m.length>=2){const u=fx(src.position_m[0]),v=fy(src.position_m[1]);c.beginPath();c.arc(u,v,6,0,Math.PI*2);c.stroke();c.beginPath();c.moveTo(u-4,v);c.lineTo(u+4,v);if(src.sign>=0){c.moveTo(u,v-4);c.lineTo(u,v+4);}c.stroke();c.fillText(src.label+(src.projection?" (projected)":""),u+8,v-8);}}
      c.strokeStyle="#1a747b";c.lineWidth=1.5;for(const line of data.fieldlines){c.beginPath();line.forEach((v,i)=>{if(i)c.lineTo(fx(v[0]),fy(v[1]));else c.moveTo(fx(v[0]),fy(v[1]));});c.stroke();}
    }
    const arrowMode=$("arrowMode").value;
    if(data.vectors&&arrowMode!=="off"){const stride=Math.max(1,Math.ceil(Math.max(x.length,y.length)/16));c.strokeStyle="rgba(25,35,45,.8)";c.fillStyle=c.strokeStyle;c.lineWidth=1;
      for(let i=0;i<x.length;i+=stride)for(let j=0;j<y.length;j+=stride){const u=data.vectors.x[i][j],v=data.vectors.y[i][j];if(u===null||v===null||Math.hypot(u,v)<1e-14)continue;const len=arrowMode==="magnitude"?20*(data.vectors.magnitude[i][j]||0)/(data.vectors.magnitude_max||1):12;if(len<1)continue;const a=fx(x[i]),b=fy(y[j]),X=a+len*u,Y=b-len*v,angle=Math.atan2(Y-b,X-a);c.beginPath();c.moveTo(a,b);c.lineTo(X,Y);c.stroke();c.beginPath();c.moveTo(X,Y);c.lineTo(X-4*Math.cos(angle-.5),Y-4*Math.sin(angle-.5));c.lineTo(X-4*Math.cos(angle+.5),Y-4*Math.sin(angle+.5));c.fill();}}
    c.restore();c.fillStyle=ink;c.fillText("y [m]",5,top+15);c.fillText(ylo.toPrecision(4),5,top+h);c.fillText(yhi.toPrecision(4),5,top+10);
    if($("showGeometry").checked)for(const edge of data.boundaries){const u=edge.side==="xmin"?left:edge.side==="xmax"?left+w: left+w/2,v=edge.side==="ymin"?top+h:edge.side==="ymax"?top:top+h/2;c.font="11px system-ui";c.fillText(edge.label,u+3,v-4);}
    if(canvas.id==="canvas")viewTransform={left,top,w,h,xlo,xhi,ylo,yhi};
  }else{
    c.strokeStyle="#157a99";c.lineWidth=2;c.beginPath();let started=false;
    data.values.forEach((v,i)=>{if(v===null){started=false;return;}const px=left+w*(x[i]-xlo)/xr,py=top+h*(1-(v-lo)/(hi-lo));if(!started)c.moveTo(px,py);else c.lineTo(px,py);started=true;});c.stroke();
    if($("showGeometry").checked)for(const reg of data.regions){if(reg.bounds_m.length!==2)continue;const a=left+w*(reg.bounds_m[0]-xlo)/xr,b=left+w*(reg.bounds_m[1]-xlo)/xr;c.strokeStyle="#e49c30";c.strokeRect(a,top,b-a,h);c.fillStyle=ink;c.fillText(reg.material_id,a+3,top+15);}
    c.fillStyle=ink;c.fillText(hi.toPrecision(4),3,top+10);c.fillText(lo.toPrecision(4),3,top+h);
    if(canvas.id==="canvas")viewTransform={left,top,w,h,xlo,xhi,ylo:null,yhi:null};
  }
  c.strokeStyle=ink;c.lineWidth=1;c.strokeRect(left,top,w,h);c.fillStyle=ink;c.fillText(xlo.toPrecision(4),left,top+h+22);c.fillText(xhi.toPrecision(4),left+w-52,top+h+22);
  for(let i=0;i<100;i++){c.fillStyle=color(hi-(hi-lo)*i/99,lo,hi);c.fillRect(W-80,top+i*h/100,18,h/100+1);}
  c.fillStyle=ink;c.font="11px system-ui";c.fillText(hi.toExponential(2),W-60,top+8);c.fillText(lo.toExponential(2),W-60,top+h);
  c.fillText("Render stride: "+data.render_stride.join(" × ")+" · Grey = masked",left,top+h+43);
  if(data.boundary==="pec")c.fillText("PEC: reflecting walls",W-205,25);
}
function paintHistory(data){
  const c=$("history").getContext("2d"),W=$("history").width,H=$("history").height;
  c.fillStyle="#fff";c.fillRect(0,0,W,H);c.font="12px system-ui";c.fillStyle="#172b42";
  if(!data.series.length||data.time_s.length<2){c.fillText("No time-dependent diagnostics for this result.",20,30);return;}
  const t=data.time_s,vals=data.series.flatMap(s=>s.values.filter(x=>x!==null));if(!vals.length)return;let lo=Infinity,hi=-Infinity;for(const v of vals){lo=Math.min(lo,v);hi=Math.max(hi,v);}const a=65,b=38,w=W-100,h=H-90;
  c.strokeStyle="#98a5b4";c.strokeRect(a,b,w,h);const colors=["#137ca2","#b05c22","#488846"];
  for(let n=0;n<data.series.length;n++){const s=data.series[n];c.strokeStyle=colors[n%3];c.lineWidth=2;c.beginPath();let started=false;s.values.forEach((v,i)=>{if(v===null){started=false;return;}const x=a+w*(t[i]-t[0])/(t[t.length-1]-t[0]),y=b+h*(1-(v-lo)/(hi-lo||1));if(!started)c.moveTo(x,y);else c.lineTo(x,y);started=true;});c.stroke();c.fillStyle=colors[n%3];c.fillText(s.label+" ["+s.unit+"]",a+n*210,20);}
  c.fillStyle="#172b42";c.fillText(hi.toExponential(2),2,b+10);c.fillText(lo.toExponential(2),2,b+h);c.fillText(t[0].toExponential(2),a,b+h+20);c.fillText(t[t.length-1].toExponential(2)+" "+(data.x_unit||"s"),a+w-95,b+h+20);
}
async function draw(){if(!runId||!$("field").value)return;const generation=++activeGeneration,field=$("field").value,index=Number($("time").value),mode=$("scaleMode").value;
  let a,b=null,scale,comparison=null;const q=new URLSearchParams({field,index:String(index),scale_mode:mode});
  if(compareId){try{q.set("other",compareId);comparison=await api("/runs/"+runId+"/compare?"+q);a=comparison.left;b=comparison.right;scale=comparison.common_scale;}catch(e){compareId=null;status("Comparison unavailable: "+e.message);}}
  if(!a){a=await api("/runs/"+runId+"/fields/"+encodeURIComponent(field)+"?index="+index+"&scale_mode="+mode);scale=a.scale;}
  if(generation!==activeGeneration)return;activeScale=scale;lastPreview=a;paint($("canvas"),a,scale);$("canvas2").hidden=!b;if(b)paint($("canvas2"),b,scale);
  $("timeLabel").textContent=a.time_s===null?"Static":index+" • "+a.time_s.toExponential(5)+" s";
  $("viewInfo").textContent=a.value_kind+" • "+mode+" range ["+scale.map(v=>v.toExponential(3)).join(", ")+"] "+a.unit+" • native "+a.native_shape.join("×")+" • "+a.render_method+(a.dt_s?" • dt "+a.dt_s.toExponential(3)+" s • CFL "+a.cfl_ratio.toFixed(3):"")+(comparison&&comparison.time_difference_s!==null?" • comparison index "+comparison.right_index+" • Δt "+comparison.time_difference_s.toExponential(3)+" s":"")+(b?" • common scale":" • clipped "+a.clipped_native_count);
}
async function startRun(){if(!project)throw Error("No saved project");const checked=await api("/projects/"+project.project_id+"/validate","POST",edited());if(checked.status!=="OK"){$("validation").textContent=JSON.stringify(checked.issues,null,2);throw Error(checked.error);}if(dirty)await save();if(jobId)throw Error("A job is already active");let j=await api("/projects/"+project.project_id+"/runs","POST");jobId=j.job_id;$("cancel").disabled=false;$("run").disabled=true;
  const current=jobId;
  async function poll(){try{const v=await api("/jobs/"+current);status(v.status+(v.total?" "+v.completed+"/"+v.total:""));if(["QUEUED","RUNNING","CANCELLING"].includes(v.status)){setTimeout(poll,250);return;}
      jobId=null;$("cancel").disabled=true;updateButtons();await refresh();if(v.run_id)await load(v.run_id);
    }catch(e){jobId=null;updateButtons();$("cancel").disabled=true;status(e.message);}}
  await poll();}
bind("new",newProject);bind("extraNew",async()=>{updateProject(await api("/additional-examples/"+$("extraGallery").value));await save();});bind("save",save);bind("duplicate",async()=>{const p=edited();p.project_id=crypto.randomUUID();p.revision=0;p.title+=" (copy)";updateProject(p);await save();});
bind("validate",async()=>{const p=edited();const r=await api("/projects/"+p.project_id+"/validate","POST",p);$("validation").textContent=r.status==="OK"?JSON.stringify({realized:r.realized,budget:r.budget},null,2):JSON.stringify(r.issues,null,2);status(r.status==="OK"?"Project validated":r.error);});
bind("reopen",async()=>{updateProject(await api("/projects/"+$("projects").value));await refresh();status("Reopened revision "+project.revision);});
bind("run",startRun);bind("cancel",async()=>{if(jobId)status((await api("/jobs/"+jobId+"/cancel","POST")).status);});
bind("loadrun",()=>load($("runs").value));bind("compare",async()=>{compareId=$("comparison").value;await draw();});
bind("probe",async()=>{if(!runId)throw Error("Run an experiment first");const q=new URLSearchParams({field:$("field").value,index:$("time").value,x_m:$("px").value,y_m:$("py").value});const v=await api("/runs/"+runId+"/probe?"+q);$("probeResult").textContent=JSON.stringify(v);if(times.length>1)paintHistory(await api("/runs/"+runId+"/history?"+q));});
bind("force",async()=>{if(!runId)throw Error("Run a magnetic experiment first");const v=await api("/runs/"+runId+"/force","POST",{charge_C:Number($("forceCharge").value),velocity_m_s:JSON.parse($("forceVelocity").value),x_m:Number($("px").value),y_m:Number($("py").value)});$("forceResult").textContent=JSON.stringify(v);});
function publication(){const d=$("plateLayout").value==="field-only"?"":$("plateDiagnostic").value;return {layout:$("plateLayout").value,annotation:$("annotation").value,diagnostic:d||null,probe_m:$("plateProbe").checked||d==="probe"?[Number($("px").value),Number($("py").value)]:null,contours:$("showContours").checked,arrows:$("arrowMode").value!=="off",geometry:$("showGeometry").checked};}
$("plateLayout").addEventListener("change",()=>{$("plateDiagnostic").disabled=$("plateLayout").value==="field-only";});
bind("export",async()=>{if(!runId)throw Error("No frozen result");
  if($("format").value==="mp4"){
    if(videoId)throw Error("A video export is already active");$("download").hidden=true;$("downloadMeta").hidden=true;const j=await api("/runs/"+runId+"/video","POST",{field:$("field").value,fps:Number($("videoFps").value),seconds:Number($("videoSeconds").value),pixels:JSON.parse($("pixels").value),publication:publication()});videoId=j.id;$("videoCancel").disabled=false;
    const id=videoId;async function poll(){try{const v=await api("/video-jobs/"+id);status("Video: "+v.status);if(["RENDERING","ENCODING","CANCELLING"].includes(v.status)){setTimeout(poll,500);return;}videoId=null;$("videoCancel").disabled=true;if(v.url){$("download").href=v.url;$("download").hidden=false;}if(v.manifest_url){$("downloadMeta").href=v.manifest_url;$("downloadMeta").hidden=false;}}catch(e){videoId=null;$("videoCancel").disabled=true;status(e.message);}}await poll();return;
  }
  const r=await api("/runs/"+runId+"/exports","POST",{format:$("format").value,preset:$("preset").value,field:$("field").value,index:Number($("time").value),theme:$("figureTheme").value,scale:activeScale,transparent:$("transparent").checked,pixels:JSON.parse($("pixels").value),dpi:Number($("dpi").value),publication:publication()});$("download").href=r.url;$("download").hidden=false;$("downloadMeta").href=r.manifest_url;$("downloadMeta").hidden=false;status("Export ready");});
bind("videoCancel",async()=>{if(videoId)status("Video: "+(await api("/video-jobs/"+videoId+"/cancel","POST")).status);});
async function runBatch(data){if(batchId)throw Error("A batch is active");const j=await api("/projects/"+project.project_id+"/batch","POST",data);batchId=j.id;$("batchCancel").disabled=false;updateButtons();try{while(true){const v=await api("/batches/"+batchId);if(v.status!=="RUNNING"){if(v.status!=="OK")throw Error(v.error||v.status);return v.result;}await new Promise(resolve=>setTimeout(resolve,200));}}finally{batchId=null;$("batchCancel").disabled=true;updateButtons();}}
bind("batchCancel",async()=>{if(batchId)await api("/batches/"+batchId+"/cancel","POST");});
bind("sweep",async()=>{if(!project)throw Error("No project");if(dirty)await save();const v=await runBatch({kind:"sweep",parameter:$("parameter").value,values:JSON.parse($("values").value),budget:8});$("sweepResult").textContent=JSON.stringify(v,null,2);await refresh();const ok=v.filter(x=>x.status==="OK");if(ok.length){$("runs").value=ok[0].run_id;await load(ok[0].run_id);if(ok.length>1){$("comparison").value=ok[1].run_id;compareId=ok[1].run_id;await draw();}}});
async function study(kind){if(!project)throw Error("No saved project");if(dirty)await save();const v=await runBatch({kind,point_m:[Number($("px").value),Number($("py").value)]});$("studyResult").textContent=JSON.stringify(v,null,2);await refresh();const ok=v.cases.filter(x=>x.status==="OK");if(ok.length){await load(ok[0].run_id);if(ok.length>1){$("comparison").value=ok[ok.length-1].run_id;compareId=ok[ok.length-1].run_id;await draw();}}}
bind("refinementStudy",()=>study("refinement"));bind("dispersionStudy",()=>study("dispersion"));bind("boundaryStudy",()=>study("boundary"));
bind("theme",async()=>{document.body.classList.toggle("dark");if(runId)await draw();});
bind("step",async()=>{$("time").value=String((Number($("time").value)+1)%times.length);await draw();});
function stopPlayback(){if(timer){clearTimeout(timer);timer=null;}$("play").textContent="Play";}
let playing=false;
function pausePlayback(){playing=false;stopPlayback();}
bind("play",()=>{if(playing){pausePlayback();return;}if(times.length<2)throw Error("Static result has no timeline");playing=true;$("play").textContent="Pause";
  async function tick(){if(!playing)return;$("time").value=String((Number($("time").value)+1)%times.length);try{await draw();}catch(e){pausePlayback();status(e.message);return;}if(playing)timer=setTimeout(tick,1000/Number($("playFps").value));}
  timer=setTimeout(tick,0);
});
async function diagnosticDraw(){if(!runId||!$("diagnosticChoice").value)return;paintHistory(await api("/runs/"+runId+"/diagnostic-series/"+$("diagnosticChoice").value));}
$("diagnosticChoice").addEventListener("change",()=>diagnosticDraw().catch(e=>status(e.message)));
$("sweepPreset").addEventListener("change",()=>{try{const v=$("sweepPreset").value;const m=edited().model;
 if(v==="eps"){if(m.materials?.length){$("parameter").value="model.materials."+String(m.kind==="electrostatic_fv2d"&&m.materials.length>1?1:0)+".eps_r";}else if(m.material){$("parameter").value="model.material.eps_r";}else if("eps_r" in m){$("parameter").value="model.eps_r";}else throw Error("No permittivity parameter in this model");$("values").value="[1,2,4]";}
 if(v==="grid"){if(!m.domain)throw Error("Select a scalar FV project");$("parameter").value="model.domain.cells";const [x,y]=m.domain.cells;$("values").value=JSON.stringify([[x,y],[2*x,2*y],[4*x,4*y]]);}
 if(v==="frequency"){if(!("frequency_Hz" in m))throw Error("Select an analytic wave or interface");$("parameter").value="model.frequency_Hz";$("values").value=JSON.stringify([m.frequency_Hz/2,m.frequency_Hz,m.frequency_Hz*2]);}
}catch(e){status(e.message);}});
for(const id of ["scaleMode","arrowMode","showGrid","showContours","showGeometry"])$(id).addEventListener("change",()=>draw().catch(e=>status(e.message)));
$("canvas").addEventListener("click",event=>{if(!viewTransform)return;const v=viewTransform,rect=$("canvas").getBoundingClientRect(),x=(event.clientX-rect.left)*$("canvas").width/rect.width,y=(event.clientY-rect.top)*$("canvas").height/rect.height;if(x<v.left||x>v.left+v.w||y<v.top||y>v.top+v.h)return;$("px").value=String(v.xlo+(x-v.left)/v.w*(v.xhi-v.xlo));if(v.ylo!==null)$("py").value=String(v.yhi-(y-v.top)/v.h*(v.yhi-v.ylo));status("Probe coordinates set; sample nearest explicitly");});
$("time").addEventListener("input",()=>draw().catch(e=>status(e.message)));$("field").addEventListener("change",()=>draw().catch(e=>status(e.message)));
$("canvas").tabIndex=0;$("canvas").addEventListener("keydown",e=>{if(e.key==="ArrowLeft"||e.key==="ArrowRight"){e.preventDefault();$("time").value=String(Math.max(0,Math.min(times.length-1,Number($("time").value)+(e.key==="ArrowRight"?1:-1))));draw().catch(x=>status(x.message));}});
$("editor").addEventListener("input",()=>{dirty=true;$("stale").textContent="Unsaved edits • frozen result unchanged";scheduleValidation();});
(async()=>{token=(await api("/session")).token;projectSchema=await api("/schemas/project-v1");updateButtons();const g=await api("/examples");options($("gallery"),g.map(x=>[x,x]));const extras=await api("/additional-examples");options($("extraGallery"),extras.map(x=>[x,x]));await refresh();status("Local session ready • choose an experiment");})().catch(e=>status(e.message));
