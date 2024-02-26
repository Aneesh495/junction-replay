"use strict";
const $ = id => document.getElementById(id);
const token = location.hash.slice(1);
const headers = {"X-Junction":token};
const el = (type, text, cls) => {
  const node = document.createElement(type);
  if(text !== undefined) node.textContent = text;
  if(cls) node.className = cls;
  return node;
};
const midpoint = span => (span[0]+span[1])/2;
const seconds = n => n.toFixed(3);
const range = span => span.map(seconds).join(" – ");
const button = (label, action) => {
  const b = el("button",label);
  b.onclick = action;
  return b;
};
let report, current, alternative, original, cameraOnly, selected, active, clock, timer;
let start, end, views, stopBars, generation = 0, points = [];
const cache = new Map();

async function api(path, body) {
  const response = await fetch(path,body ? {method:"POST",headers,body:JSON.stringify(body)} : {headers});
  if(!response.ok) throw Error((await response.json()).message);
  return response;
}
async function task(fn){
  $("status").textContent = "Working…";
  try{await fn(); $("status").textContent = "";}
  catch(e){$("status").textContent = e.message;}
}
function pause(){
  clearInterval(timer);
  timer = null;
  $("play").textContent = "▶";
}
function selectTime(t){
  clock = Math.min(end,Math.max(start,t));
  $("clock").textContent = seconds(clock)+" s";
  $("seek").value = clock;
  for(const cursor of document.querySelectorAll(".cursor")) cursor.style.left = percent(clock);
  active = views.map(view => view.frames.reduce((a,b) =>
    Math.abs(midpoint(a.time)-clock) <= Math.abs(midpoint(b.time)-clock) ? a : b));
  drawViews();
}
function percent(t){return 100*(t-start)/(end-start || 1)+"%";}
async function bitmap(frame){
  const key = current+"/"+frame.id;
  if(!cache.has(key)){
    const picture = api("/frame/"+key).then(r=>r.blob()).then(blob=>createImageBitmap(blob));
    cache.set(key,picture);
    if(cache.size > 36){
      const oldest = cache.keys().next().value;
      const previous = cache.get(oldest);
      cache.delete(oldest);
      previous.then(img=>img.close()).catch(()=>{});
    }
  }
  return cache.get(key);
}
function outline(ctx,obj){
  const [first,...rest] = obj.polygon;
  ctx.beginPath();
  ctx.moveTo(...first);
  rest.forEach(point=>ctx.lineTo(...point));
  ctx.closePath();
  ctx.strokeStyle = obj.reliable ? "#86f6d4" : "#ffcd71";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = "#112523";
  ctx.font = "13px monospace";
  const label = obj.track.split("/")[1];
  const x = Math.min(...obj.polygon.map(p=>p[0]));
  const y = Math.max(16,Math.min(...obj.polygon.map(p=>p[1])));
  ctx.fillRect(x,y-18,ctx.measureText(label).width+10,18);
  ctx.fillStyle = ctx.strokeStyle;
  ctx.fillText(label,x+5,y-4);
}
function drawViews(){
  const rev = ++generation;
  $("measurements").replaceChildren();
  const masks = active.flatMap(frame=>frame.privacy?.detections || []);
  const redaction = $("redaction");
  redaction.hidden = !active.some(frame=>frame.privacy);
  const faces = masks.filter(b=>b.kind==="face").length;
  const plates = masks.filter(b=>b.kind==="plate").length;
  redaction.textContent = faces+" face and "+plates+" plate detections. Check all frames before sharing.";
  active.forEach(async (frame,i)=>{
    const card = $("views").children[i];
    const canvas = card.querySelector("canvas");
    const label = card.querySelector(".bar span");
    label.textContent = frame.id+"  ·  "+seconds(midpoint(frame.time))+" s  ·  "+frame.color;
    label.className = frame.color;
    const age = Math.abs(midpoint(frame.time)-clock);
    if(age + (frame.time[1]-frame.time[0])/2 > report.rule.max_gap_s){
      label.textContent = "No aligned frame";
      label.className = "unknown";
      canvas.width = canvas.width;
      card.classList.remove("evidence");
      return;
    }
    for(const obj of frame.objects){
      const speed = report.events.find(e=>e.kind==="speed" && e.track===obj.track && e.refs[1]===frame.id);
      const row = el("div");
      const basis = obj.vehicle_class ? "Image box "+Math.round(obj.confidence*100)+"%" :
        obj.reviewer ? "Reviewer annotation" : "Shape match "+Math.round(obj.confidence*100)+"%";
      row.title = obj.vehicle_class ? basis : basis+" · Front "+range(obj.front)+" m";
      const metric = obj.vehicle_class ? "Image box" : speed ? range(speed.mps)+" m/s" : "Unknown speed";
      row.append(el("span",obj.track),el("span",metric,"mono"));
      $("measurements").append(row);
    }
    try{
      const picture = await bitmap(frame);
      if(rev !== generation) return;
      canvas.width=picture.width;
      canvas.height=picture.height;
      const ctx=canvas.getContext("2d");
      ctx.drawImage(picture,0,0);
      if($("overlay").checked){
        const [a,b] = stopBars[frame.id.split(":")[0]];
        ctx.save();
        ctx.strokeStyle = "#ffca75";
        ctx.lineWidth = 2.5;
        ctx.setLineDash([7,4]);
        ctx.beginPath();
        ctx.moveTo(...a);
        ctx.lineTo(...b);
        ctx.stroke();
        ctx.restore();
        frame.objects.forEach(obj=>outline(ctx,obj));
      }
      card.classList.toggle("evidence",!!selected?.refs.includes(frame.id));
    }catch(e){$("status").textContent = e.message;}
  });
}
function showFinding(event){
  selected = event;
  const verdict = $("verdict");
  $("eventType").textContent = event?.kind==="entry" || !event ? "ENTRY REVIEW" : "EVENT REVIEW";
  const colors = {supported:"Red entry supported",unresolved:"Unresolved",cleared:"Red entry cleared",inapplicable:"Stop control"};
  verdict.textContent = event ? colors[event.red_entry] : "No bracketed crossing";
  verdict.className = event?.red_entry || "";
  $("refs").replaceChildren();
  $("bounds").textContent = event ? range(event.time)+" s" : "";
  const explanations = {
    "visibility":"The camera cannot establish the signal throughout the entry interval.",
    "track gap":"The track breaks across the stop bar.",
    "log gap":"The log leaves the entry interval partly uncovered.",
    "camera":"A continuous camera observation covers the entry.",
    "log":"The synchronized phase log covers the entire entry.",
    "stop":"Check the dwell event for this approach."
  };
  $("explain").textContent=event ? explanations[event.source]+(event.conflict?" Camera and log disagree.":"") : "Review the observed frames.";
  if(!event) return;
  if(event.kind!=="entry"){
    verdict.textContent = event.kind.replaceAll("_"," ");
    verdict.className = "";
    $("explain").textContent = describe(event);
  }
  for(const ref of event.refs){
    if(ref.startsWith("log:")){
      const phase = report.log.phases[Number(ref.split(":")[1])];
      $("refs").append(el("span",ref+" · "+phase.color+" "+phase.start+"–"+phase.end+" s","mono"));
    }else{
      const frame = views.flatMap(v=>v.frames).find(f=>f.id===ref);
      $("refs").append(button(ref,()=>{pause();selectTime(midpoint(frame.time));}));
    }
  }
}
function rail(label,segments){
  const row=el("div",undefined,"band"), track=el("div",undefined,"rail");
  for(const item of segments){
    const left=Math.max(start,item.time[0]),right=Math.min(end,item.time[1]);
    if(right<left) continue;
    const mark=button("",()=>{pause();selectTime(midpoint(item.time));if(item.kind==="entry") showFinding(item);});
    mark.style.left=percent(left);
    mark.style.width=percent(start+right-left);
    mark.className=item.color || "entry";
    if(item.kind==="entry") mark.className="entry";
    mark.title=(item.track || item.color)+" · "+range(item.time)+" s";
    mark.setAttribute("aria-label",mark.title);
    track.append(mark);
  }
  track.append(el("i",undefined,"cursor"));
  row.append(el("span",label),track);
  $("timeline").append(row);
}
function timeline(){
  $("timeline").replaceChildren();
  for(const view of views){
    const frames=view.frames;
    rail(frames[0].id.split(":")[0],frames.map((f,i)=>({
      color:f.color,time:[midpoint(f.time),i+1<frames.length ? midpoint(frames[i+1].time) : end]
    })));
  }
  if(report.log) rail("Log",report.log.phases.map(p=>({time:[p.start,p.end],color:p.color})));
  rail("Entry",report.events.filter(e=>e.kind==="entry"));
}
function describe(e){
  return e.red_entry || e.status || e.color || (e.mps && range(e.mps)+" m/s") ||
    (e.degrees && range(e.degrees)+"°") || (e.lanes && "Lane "+e.lanes.join(", ")) ||
    (e.seconds && range(e.seconds)+" s") || e.after || e.tracks?.join(" + ") || e.track || "";
}
function list(){
  $("list").replaceChildren();
  for(const e of report.events){
    if($("filter").value!=="all" && e.kind!==$("filter").value) continue;
    const row=button("",()=>{
      pause();
      showFinding(e);
      selectTime(midpoint(e.time));
    });
    row.className="row";
    const desc=describe(e);
    row.append(el("time",range(e.time)),el("span",e.kind.replaceAll("_"," ")),
      el("span",e.track || e.tracks?.join(" + ") || e.refs[0]),el("span",desc,e.red_entry));
    $("list").append(row);
  }
}
async function openCase(id){
  pause();
  const payload=await (await api("/case/"+id)).json();
  current=id;
  report=payload.report;
  stopBars=payload.stop_bars;
  views=report.config.cameras.map(c=>report.views[c.name]);
  $("caseID").title=id;
  $("label").textContent=(original ? "GENERATED SCENE" : "LOCAL CASE")+"  /  "+report.rule.id;
  $("label").title=report.status.flags.join(", ");
  $("caseID").textContent=id.slice(0,12)+" · "+report.status.mode;
  $("switch").hidden=!alternative;
  $("log").classList.toggle("active",!!report.log);
  $("camera").classList.toggle("active",!report.log);
  $("studio").hidden=false;
  $("views").replaceChildren();
  $("clips").replaceChildren();
  for(const c of report.config.cameras){
    const card=el("article"),bar=el("div",undefined,"bar");
    bar.append(el("strong",c.name),el("span"));
    card.append(bar,el("canvas"));
    $("views").append(card);
    $("clips").append(button(c.name+" MKV ↓",()=>task(()=>download("/video/"+current+"/"+c.name,c.name+".mkv"))));
  }
  start=Math.min(...views.map(v=>midpoint(v.frames[0].time)));
  end=Math.max(...views.map(v=>midpoint(v.frames.at(-1).time)));
  $("seek").min=start;
  $("seek").max=end;
  const kinds=[...new Set(report.events.map(e=>e.kind))];
  $("filter").replaceChildren(...["all",...kinds].map(k=>new Option(k.replaceAll("_"," "),k)));
  $("filter").value=kinds.includes("entry")?"entry":"all";
  list();
  timeline();
  const first=report.events.find(e=>e.kind==="entry");
  showFinding(first);
  selectTime(first ? midpoint(first.time) : start);
  const stories=$("stories");
  stories.replaceChildren();
  for(const s of report.context.hypotheses) stories.append(el("p",s.assumption+" · "+s.alternative));
  stories.append(el("p","Unobserved: "+report.context.unobserved.join(", ")));
  for(const a of payload.review) stories.append(el("p",a.frame+" · "+a.kind+" · "+a.reason));
}
async function demo(){
  const data=await (await api("/demo",{})).json();
  original=data.case;
  cameraOnly=data.case;
  alternative=data.alternate;
  await openCase(original);
}
$("demo").onclick=()=>task(demo);
$("camera").onclick=()=>task(()=>openCase(cameraOnly));
$("log").onclick=()=>task(()=>openCase(alternative));
$("filter").onchange=list;
$("seek").oninput=()=>{pause();selectTime(Number($("seek").value));};
$("overlay").onchange=drawViews;
$("play").onclick=()=>{
  if(timer){pause();return;}
  if(clock>=end) selectTime(start);
  $("play").textContent="Ⅱ";
  timer=setInterval(()=>{selectTime(clock+.08);if(clock>=end) pause();},80);
};
function step(direction){
  pause();
  const times=views[0].frames.map(f=>midpoint(f.time));
  const next=direction>0 ? times.find(t=>t>clock+.0001) : times.reverse().find(t=>t<clock-.0001);
  if(next!==undefined) selectTime(next);
}
$("next").onclick=()=>step(1);
$("back").onclick=()=>step(-1);
async function download(path,name){
  const url=URL.createObjectURL(await (await api(path)).blob());
  const link=el("a");
  link.href=url;
  link.download=name;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),3000);
}
$("download").onclick=()=>task(async()=>{
  await download("/export/"+current,"review.jr");
  await download("/key","public.key");
});
$("import").onclick=()=>{pause();$("open").showModal();};
for(const b of document.querySelectorAll(".cancel")) b.onclick=()=>b.closest("dialog").close();
$("config").onchange=()=>task(async()=>{
  const config=JSON.parse(await $("config").files[0].text());
  $("files").replaceChildren();
  for(const c of config.cameras){
    const label=el("label",c.name),input=el("input");
    input.type="file";
    input.required=true;
    input.dataset.name=c.name;
    label.append(input);
    $("files").append(label);
  }
});
async function readVideo(file){
  if(file.size>40000000) throw Error("Video exceeds 40 MB");
  const bytes=new Uint8Array(await file.arrayBuffer());
  let raw="";
  for(let i=0;i<bytes.length;i+=8192) raw+=String.fromCharCode(...bytes.slice(i,i+8192));
  return btoa(raw);
}
$("load").onsubmit=e=>{
  e.preventDefault();
  $("open").close();
  task(async()=>{
    const config=JSON.parse(await $("config").files[0].text());
    const log=$("phase").files.length ? JSON.parse(await $("phase").files[0].text()) : null;
    const videos=Object.create(null);
    for(const input of $("files").querySelectorAll("input")) videos[input.dataset.name]=await readVideo(input.files[0]);
    const detector=$("detector").value || null;
    const privacy=$("privacy").value || null;
    const result=await (await api("/ingest",{config,log,videos,detector,privacy})).json();
    original=alternative=null;
    await openCase(result.case);
  });
};
$("resume").onsubmit=e=>{
  e.preventDefault();
  $("open").close();
  original=alternative=null;
  task(()=>openCase($("existing").value));
};
function reviewFrame(){return active.find(f=>f.id===$("frame").value);}
async function sketch(){
  const canvas=$("footprint");
  const masking=$("kind").value==="mask";
  const img=masking ? await createImageBitmap(await (await api("/masked/"+current+"/"+reviewFrame().id)).blob())
    : await bitmap(reviewFrame());
  canvas.width=img.width;
  canvas.height=img.height;
  const ctx=canvas.getContext("2d");
  ctx.drawImage(img,0,0);
  ctx.fillStyle="#83e4c7";
  for(const [x,y] of points) ctx.fillRect(x-4,y-4,8,8);
  if(masking){
    img.close();
    if(points.length===2){
      ctx.fillStyle="#000";
      ctx.fillRect(...maskRect());
    }
  }
}
function maskRect(){
  const [[a,b],[c,d]]=points;
  const x=Math.floor(Math.min(a,c)),y=Math.floor(Math.min(b,d));
  return [x,y,Math.ceil(Math.max(a,c))-x,Math.ceil(Math.max(b,d))-y];
}
function editMode(){
  points=[];
  const kind=$("kind").value;
  $("lamp").hidden=kind!=="signal";
  $("object").hidden=!["remove","replace"].includes(kind);
  $("draw").hidden=!["add","replace","mask"].includes(kind);
  $("objectName").closest("label").hidden=kind==="mask";
  $("instructions").textContent = kind==="mask"
    ? "Click opposite corners of the region on the original frame. Click again to restart."
    : "Click four corners around the ground footprint in order. Click again to restart.";
  $("target").replaceChildren(...reviewFrame().objects.map((obj,i)=>new Option(obj.track,i)));
  if(!$("draw").hidden) sketch();
}
$("challenge").onclick=()=>{
  pause();
  $("frame").replaceChildren(...active.map(f=>new Option(f.id)));
  $("edit").reset();
  editMode();
  $("review").showModal();
};
$("frame").onchange=$("kind").onchange=editMode;
$("footprint").onclick=e=>{
  const canvas=$("footprint");
  if(points.length===($("kind").value==="mask" ? 2 : 4)) points=[];
  points.push([e.offsetX*canvas.width/canvas.clientWidth,e.offsetY*canvas.height/canvas.clientHeight]);
  sketch();
};
$("edit").onsubmit=e=>{
  e.preventDefault();
  const action={frame:$("frame").value,kind:$("kind").value,reason:$("reason").value};
  if(!$("lamp").hidden) action.color=$("color").value;
  if(!$("object").hidden) action.object=Number($("target").value);
  if(action.kind==="mask"){
    if(points.length!==2){$("instructions").textContent="Select two corners before saving.";return;}
    action.rect=maskRect();
  }else if(!$("draw").hidden){action.polygon=points;action.label=$("objectName").value;}
  $("review").close();
  task(async()=>{
    const result=await (await api("/review",{case:current,action})).json();
    alternative=null;
    await openCase(result.case);
  });
};
if(token) task(demo);
else $("status").textContent="Use the private URL printed by junction serve.";
