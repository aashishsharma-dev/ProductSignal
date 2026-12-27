"use strict";
const saved = null;
const $ = id => document.getElementById(id);
const paths = {
 database:"M3 6c0-5 18-5 18 0s-18 5-18 0v12c0 5 18 5 18 0V6 M3 12c0 5 18 5 18 0",
 spark:"M10 3l2.4 7L19 12.5l-6.6 2.2L10 22l-2.4-7.3L1 12.5 7.6 10z M19 2v6 M16 5h6",
 plus:"M5 12h14M12 5v14",
 chart:"M3 3v18h18 M8 16v-6 M13 16V5 M18 16v-8",
 grid:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 pulse:"M2 12h5l3-9 4 18 3-9h5",
 people:"M15 21v-2a5 5 0 0 0-5-5H7a5 5 0 0 0-5 5v2 M12 7.5a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0 M16 4a3.5 3.5 0 0 1 0 7 M18 14q4 1 4 7",
 layers:"M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
 brief:"M6 2h8l5 5v15H5V2z M14 2v6h5 M9 12h6 M9 16h5",
 check:"M9 5H5v17h14V5h-4 M9 2h6v5H9z M8 14l3 3 5-6",
 book:"M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15",
 info:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 11v6 M12 7v.4",
 building:"M3 21h18 M5 21V3h10v18 M15 9h5v12 M8 7h.4 M11.6 7h.4 M8 11h.4 M11.6 11h.4 M9 21v-5h2v5",
 refresh:"M20 10a8 8 0 1 0-1 7 M20 4v6h-6",
 calendar:"M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2 M7 3v4 M17 3v4 M3 10h18 M8 15h.4 M12 15h.4 M16 15h.4",
 message:"M5 4h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-9l-6 4 1-4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2 M8 9h8 M8 13h5",
 dollar:"M17 7c0-4-10-4-10 0 0 6 10 3 10 9 0 5-10 5-10 0 M12 2v20",
 search:"M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
 filter:"M3 7h4m4 0h10M7 5h4v4H7z M3 17h10m4 0h4M13 15h4v4h-4z",
 lab:"M8 2h8 M10 2v8L4 20q-.8 2 2 2h12q3 0 2-2l-6-10V2 M8 14h8",
 down:"M6 9l6 6 6-6",right:"M9 6l6 6-6 6",diagonal:"M5 19L19 5 M6 5h13v13",
 close:"M5 5l14 14 M5 19L19 5",back:"M20 12H4m7-7-7 7 7 7",
 export:"M12 3v12 M7 10l5 5 5-5 M4 15v5h16v-5",
 upload:"M12 16V3 M7 8l5-5 5 5 M4 15v5h16v-5",
 clock:"M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M12 6v6l4 2",
 up:"M12 20V4 M5 11l7-7 7 7",fall:"M12 4v16 M5 13l7 7 7-7",
 warn:"M12 3L2 21h20z M12 10v4 M12 17v.4",
};
const channels = {
 sales_call:["Sales calls","#0a9d8e"],support:["Support cases","#5978d5"],
 portal:["Feedback portal","#9a7cdc"],success:["Customer success","#efa744"],
 email:["Email","#50b7ce"],salesforce:["Salesforce","#ed8172"]
};
const changes = {
 reopened:["Reopened","gold"],new:["New","teal"],changed:["Growing","teal"],
 baseline:["Baseline","blue"],reviewed:["Reviewed","blue"],accepted:["Accepted","teal"],
 assigned:["Assigned","purple"],unchanged:["Unchanged","gray"],insufficient:["No evidence","gray"]
};
const dateText = (day, year=true) => new Date(day.slice(0,10)+"T12:00:00Z").toLocaleDateString("en-US",
 {month:"short",day:"numeric",year:year?"numeric":undefined,timeZone:"UTC"});
const money = (c, compact=false) => {
 if(compact && c && c%100000===0) return "$"+(c/100000).toLocaleString("en-US")+"K";
 return (c/100).toLocaleString("en-US",{style:"currency",currency:"USD",minimumFractionDigits:c%100?2:0});
};
const quantity = (n,noun) => n+" "+noun+(n===1?"":"s");
const svgNS="http://www.w3.org/2000/svg";
function vector(tag,attrs){
 const v=document.createElementNS(svgNS,tag);
 for(const [key,val] of Object.entries(attrs))v.setAttribute(key,val);
 return v;
}
function icon(name){
 const v=vector("svg",{viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":1.8,
  "stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":true});
 v.append(vector("path",{d:paths[name]}));
 return v;
}
// Treat all source text, saved edits and model responses as text nodes.
function el(tag,cls="",...children){
 const node=document.createElement(tag);
 if(cls)node.className=cls;
 node.append(...children);
 return node;
}
function button(cls,fn,...children){
 const b=el("button",cls,...children);
 b.onclick=fn;
 return b;
}
function tile(name,color){return el("span","tile "+color,icon(name))}
function dot(color){
 const d=el("i","dot");
 d.style.background=color;
 return d;
}
for(const n of document.querySelectorAll("[data-icon]")){
 if(n.closest("nav")){
  n.setAttribute("aria-label",n.title);
  n.replaceChildren(el("span","",n.textContent));
 }
 n.prepend(icon(n.dataset.icon));
}

let report, request=0;
const panel=$("panel"), detail=$("detail");
const group=id=>report.signals.find(s=>s.id===id);
function topic(s){
 if(s.id==="search")return ["Cross-tenant search","search","blue"];
 if(s.id==="retention")return ["Log retention","clock","purple"];
 if(s.guidance?.topic==="export")return ["Excel exports","export","teal"];
 if(s.title==="Excel inventory imports" || s.title==="Excel workbook imports")return ["Excel imports","upload","gold"];
 return [s.title,"pulse","gray"];
}
function symbol(s){const [,name,col]=topic(s);return tile(name,col)}
function change(s){
 if(s.change==="changed" && s.accounts<=s.prior.accounts)return ["Changed","blue"];
 return changes[s.change];
}
function pill(s){
 const [name,color]=change(s);
 return el("span","pill "+color,name);
}
function label(s){
 if(s.mixed)return ["filter","Separate intents"];
 if(!s.mentions)return ["warn","Check source"];
 const action=s.guidance?.action;
 if(action==="review")return ["search","Needs verification"];
 if(action==="limitation")return ["warn","Known limitation"];
 if(action)return ["book","Documented"];
 return ["info","No linked guide"];
}
function strength(s){const [name,text]=label(s);return el("span","guide",icon(name),text)}
function metric(key,name,ic,color){
 const n=report.totals[key], prev=report.previous;
 const b=button("metric",()=>go(key==="open_cents"?"pipeline":key),el("span","name",name),
  tile(ic,color),el("strong","",key==="open_cents"?money(n,true):n));
 const hint=el("small");
 if(!prev)hint.append("First review");
 else if(n===prev[key])hint.append("No change vs last week");
 else {
  const diff=n-prev[key], amount=key==="open_cents"?money(Math.abs(diff),true):Math.abs(diff);
  hint.append(el("span","delta "+(diff>0?"teal":"gold"), icon(diff>0?"up":"fall"),amount),"vs last week");
 }
 b.append(hint);
 return b;
}
function renderBars(){
 const signals=[...report.signals].sort((a,b)=>b.accounts-a.accounts);
 const compare=!!report.previous;
 const bars=$("bars");
 bars.replaceChildren();
 $("legend").replaceChildren();
 if(!signals.length){bars.append("No visible signals this week.");return}
 const key=text=>el("span","",el("i"),text);
 $("legend").append(key("This week"));
 if(compare)$("legend").append(key("Last week"));
 const max=Math.max(1,...signals.flatMap(s=>[s.accounts,s.prior?.accounts||0]));
 const step=Math.ceil(max/5), limit=Math.ceil(max/step)*step;
 const axis=el("div");
 for(let i=0;i<=limit;i+=step){
  const tick=el("i","",i);
  tick.style.left=(100*i/limit)+"%";
  axis.append(tick);
 }
 for(const s of signals){
  const plot=el("span","plot");
  for(const tick of axis.children){
   const grid=el("i");grid.style.left=tick.style.left;plot.append(grid);
  }
  function bar(n,prev){
   const band=el("span",prev?"bar previous":"bar");
   band.style.width=(100*n/limit)+"%";
   if(!prev)band.append(el("b","",n));
   plot.append(band);
  }
  bar(s.accounts,false);
  if(s.prior)bar(s.prior.accounts,true);
  const row=button("barRow",()=>go("signal",s.id),el("span","barName",topic(s)[0]),plot);
  row.title=s.title+" · "+quantity(s.accounts,"account")+(s.prior?" • "+s.prior.accounts+" last week":"");
  row.setAttribute("aria-label",row.title);
  bars.append(row);
 }
 bars.append(el("div","axis",axis));
}
function renderSources(){
 const total=report.totals.mentions;
 const ring=button("ring",()=>go("mentions"));
 ring.setAttribute("aria-label","Inspect "+quantity(total,"mention"));
 const chart=vector("svg",{viewBox:"0 0 120 120","aria-hidden":true});
 const list=el("div","sourceList");
 let offset=0;
 for(const [source,[name,color]] of Object.entries(channels)){
  const n=report.channels[source]||0;
  if(!n)continue;
  const part=n*100/total, gap=part===100?0:Math.min(.65,part/3);
  chart.append(vector("circle",{cx:60,cy:60,r:49,pathLength:100,fill:"none",stroke:color,
   "stroke-width":20,"stroke-dasharray":(part-gap)+" 100","stroke-dashoffset":-offset}));
  offset+=part;
  const item=button("source",()=>go("mentions",source),dot(color),name,el("strong","",n));
  item.onmouseenter=()=>{[...chart.children].forEach(c=>c.style.opacity=c.getAttribute("stroke")===color?1:.24)};
  item.onmouseleave=()=>{[...chart.children].forEach(c=>c.style.opacity=1)};
  list.append(item);
 }
 ring.append(chart,el("b","",total,el("small","","Mentions")));
 $("mix").replaceChildren(...(total?[ring,list]:["No included excerpts."]));
}
function clearTable(){
 $("find").value="";
 $("scope").value="all";
 renderTable();
}
function renderTable(){
 const q=$("find").value.trim().toLowerCase(), scope=$("scope").value;
 const filtered=report.signals.filter(s=>(scope==="all" || s.section===scope || s.change===scope)
  && [s.title,topic(s)[0],...s.evidence.map(e=>e.account_name)].some(t=>t.toLowerCase().includes(q)));
 $("count").textContent=filtered.length;
 $("rows").replaceChildren();
 for(const s of filtered){
  const open=()=>go("signal",s.id);
  const name=el("span","",s.title);
  if(s.owner)name.append(el("small","",s.owner));
  const count=el("td","",s.accounts);
  if(s.prior && s.accounts!==s.prior.accounts){
   const d=s.accounts-s.prior.accounts;
   count.append(el("span","delta "+(d>0?"teal":"gold"),(d>0?"+":"")+d));
  }
  const tr=el("tr","",el("td","",button("",open,symbol(s),name)),el("td","",pill(s)),count,
    el("td","",s.deals.length?money(s.open_cents,true):"—"),el("td","",strength(s)),el("td","",icon("right")));
  tr.onclick=e=>{if(!e.target.closest("button"))open()};
  $("rows").append(tr);
 }
 $("empty").hidden=!!filtered.length;
 $("empty").replaceChildren(...(report.signals.length?
  ["No matching signals.",button("",clearTable,"Clear filters")]:["No visible signals for this date."]));
}
function render(){
 const t=report.totals;
 $("store").textContent=saved?"Read-only demo":report.storage+" · "+report.reviewer;
 $("week").replaceChildren(...report.weeks.map(d=>new Option(dateText(d),d)));
 $("week").value=report.as_of;
 const insight=$("insight");
 insight.replaceChildren();
 if(t.agenda)insight.append(button("",()=>go("briefing"),quantity(t.agenda,"signal")+" on the agenda"));
 else insight.append("No signals on the weekly agenda");
 if(t.reopened===1){
  const s=report.signals.find(s=>s.change==="reopened");
  const name=topic(s)[0];
  insight.append("  ·  ",button("",()=>go("signal",s.id),name.length<24?name+" reopened":"1 reopened"));
 }else if(t.reopened)insight.append("  ·  ",button("",()=>explore("reopened"),t.reopened+" reopened"));
 if(t.follow_up)insight.append("  ·  ",button("",()=>explore("follow_up"),quantity(t.follow_up,"follow-up")));
 if(!t.reopened && !t.follow_up)insight.append(report.previous?"  ·  Weekly review":"  ·  First review");
 $("metrics").replaceChildren(metric("signals","Product signals","pulse","teal"),metric("accounts","Accounts","people","blue"),
  metric("mentions","Mentions","message","purple"),metric("open_cents","Linked pipeline","dollar","gold"));
 renderBars();
 renderSources();
 clearTable();
}

// Drill-downs share the same authorized response. Back restores the previous reading position.
let trail=[];
function title(text){detail.append(el("h2","",text));detail.firstChild.id="title"}
function note(text){detail.append(el("p","muted",text))}
function heading(text){detail.append(el("h3","",text))}
function link(path,text,primary=false){
 if(saved)return;
 const a=el("a",primary?"solid":"outline",text,icon("right"));
 a.href=path;
 detail.append(a);
}
function route(name){return "/"+name+"?as_of="+report.as_of}
function signalLink(s,subtitle){
 const body=el("span","",el("strong","",s.title));
 body.append(el("small","",subtitle||quantity(s.accounts,"account")+" · "+quantity(s.mentions,"mention")));
 return button("linkRow",()=>go("signal",s.id),symbol(s),body,icon("right"));
}
function quote(r,s){
 const box=el("div","box");
 if(s)box.append(signalLink(s));
 const row=el("div","row",el("strong","",r.account_name));
 if(r.new_account || r.new_fact)row.append(el("span","pill teal",r.new_account?"New to signal":"Updated evidence"));
 box.append(row,el("small","",channels[r.source][0]+" · "+r.voice+" · "+r.kind),
  el("blockquote","",r.quote),el("small","",r.id+" · Revised "+dateText(r.updated_at)));
 if(r.opportunity_id)box.append(el("small","","Linked opportunity "+r.opportunity_id));
 return box;
}
function references(s){
 const g=s.guidance;
 if(!g){
  note(s.mixed?"Separate export requests from imports before checking product coverage.":
    "No approved question is linked to this group. Verify its scope with a product owner.");
  return;
 }
 const box=el("div","finding"+(g.action==="review"?" warn":""),el("strong","",label(s)[1]),
   el("p","",g.query),el("p","",g.answer||g.reason));
 if(g.passage){
  const p=g.passage;
  box.append(el("small","",g.source+" · Effective "+dateText(p.effective)),
   el("details","",el("summary","","Read approved passage"),el("p","",p.title+" · "+p.section),el("blockquote","",p.text)));
 }
 detail.append(box);
 link(route("knowledge")+"&topic="+encodeURIComponent(g.topic),"Inspect retrieval");
}
function signal(id){
 const s=group(id);
 title(s.title);
 detail.append(el("div","row",pill(s),quantity(s.accounts,"account")+" · "+quantity(s.mentions,"mention")));
 note(s.readout);
 if(s.prior)detail.append(el("small","","Previous group · "+quantity(s.prior.accounts,"account")+" · "+
  quantity(s.prior.mentions,"mention")+(s.change==="reopened"?" · Includes the group before it returned to the agenda.":"")));
 if(s.deals.length)detail.append(button("outline",()=>go("pipeline"),money(s.open_cents)+" linked",icon("right")));
 heading("Product guidance");
 references(s);
 heading(s.edited?"PM recommendation":"Suggested next step");
 detail.append(el("p","",s.recommendation));
 if(s.owner)note("Owner · "+s.owner);
 if(s.draft && !s.edited)detail.append(el("div","box",el("strong","","Hypothesis"),el("p","",s.draft.hypothesis),
   el("p","",s.draft.question),el("small","","Recorded AI question · "+s.draft.citation)));
 link(route("review")+"&signal="+encodeURIComponent(id),"Open in review queue",true);
 heading("Review history");
 if(!s.decisions.length)note("No PM decision on this signal yet.");
 for(const d of s.decisions)detail.append(el("p","",dateText(d.week)+" · "+d.reviewer+" · "+d.action+" · Revision "+d.revision));
 heading("Supporting evidence ("+s.mentions+")");
 if(!s.mentions)note("No included excerpts remain.");
 for(const r of s.evidence)detail.append(quote(r));
}
function pipeline(){
 const t=report.totals;
 title("Linked pipeline");
 detail.append(el("div","money",money(t.open_cents)));
 note((t.deals.length===1?"1 distinct open opportunity":t.deals.length+" distinct open opportunities")+" across visible signals. The amount shows an association. It does not predict wins or losses.");
 for(const d of t.deals){
  const box=el("div","box",el("strong","",d.account_name+" · "+money(d.amount_cents)),
   el("small","","Salesforce · "+d.opportunity_id+" · Open · Revised "+dateText(d.updated_at)));
  for(const id of d.signals){
   const s=group(id);
   const refs=s.evidence.filter(r=>r.opportunity_id===d.opportunity_id).map(r=>r.native_id);
   box.append(signalLink(s,refs.join(" · ")));
  }
  detail.append(box);
  if(d.signals.length>1)detail.append(el("div","finding",el("strong","","Counted once"),
   el("p","",d.signals.length+" signals point to "+d.opportunity_id+". They refer to the same deal, so it contributes "+money(d.amount_cents)+" to the total.")));
 }
 if(!t.deals.length)note("No visible open CRM opportunity is linked to this evidence.");
}
function accounts(){
 title("Accounts");
 note("Each account counts once in the overview, even when it appears in several signals.");
 const index=new Map();
 for(const s of report.signals)for(const r of s.evidence){
  if(!index.has(r.account_id))index.set(r.account_id,{name:r.account_name,items:new Set()});
  index.get(r.account_id).items.add(s);
 }
 for(const {name,items} of [...index.values()].sort((a,b)=>a.name.localeCompare(b.name))){
  const box=el("div","box",el("strong","",name),el("small","",quantity(items.size,"signal")));
  for(const s of items)box.append(signalLink(s));
  detail.append(box);
 }
}
function mentions(source){
 title(source?channels[source][0]:"Feedback mentions");
 if(!source && report.movement){
  const m=report.movement;
  const stats=[m.added+" added",m.returned+" returned",m.removed+" removed"];
  const box=el("div","finding",el("strong","",report.previous.mentions+" → "+report.totals.mentions+" visible mentions"),
   el("p","",stats.join(" · ")));
  if(m.returned)box.append(el("p","","Earlier excerpts became visible again when a signal reopened."));
  box.append(el("small","","A correction to the intent or date on an existing excerpt does not add a mention."));
  detail.append(box);
 }
 note("Each mention is an included excerpt. A single conversation can contain several requests. The date is the source revision, which can change without adding new evidence.");
 for(const s of report.signals)for(const r of s.evidence)if(!source||source===r.source)detail.append(quote(r,s));
}
function brief(){
 title("Weekly briefing");
 const t=report.totals;
 note(quantity(t.accounts,"account")+" · "+quantity(t.mentions,"mention")+" · "+money(t.open_cents)+" in linked pipeline");
 if(!t.agenda)detail.append(el("div","finding","No signals need a new agenda item this week. Check any remaining follow-ups below."));
 for(const [id,name] of [["agenda","On the agenda"],["follow_up","Follow-up"],["monitor","Monitoring"]]){
  const items=report.signals.filter(s=>s.section===id);
  if(!items.length)continue;
  heading(name);
  for(const s of items){
   const box=el("div","box",signalLink(s),pill(s),el("p","",s.readout));
   if(id!=="monitor"){
    box.append(el("p","",s.agenda_line||s.recommendation),el("small","",s.agenda_line?"Recorded AI suggestion · "+s.agenda_citation:
     s.edited?"PM recommendation":"Suggested next step · See signal evidence"));
   }
   detail.append(box);
  }
 }
 link(route("briefing"),"Open full briefing",true);
}
function review(){
 title("Review queue");
 note(saved?"This read-only example shows simulated decisions. The local app supports saving new decisions.":
  "Visible signals and their most recent status. Open the full queue to see dismissed items or save a decision.");
 for(const s of report.signals)detail.append(signalLink(s,[s.status,s.owner].filter(Boolean).join(" · ")));
 link(route("review"),"Open full queue",true);
}
function knowledge(){
 title("Product knowledge");
 note("Product claims require approved guidance in effect on the selected date. Customer requests alone cannot confirm a capability.");
 for(const s of report.signals){
  detail.append(signalLink(s));
  references(s);
 }
 link(route("knowledge"),"Search the knowledge base",true);
}
function signals(){
 title("Product signals");
 note("The overview includes signals on the agenda, follow-ups and monitored topics. Dismissed signals stay hidden until reopened.");
 for(const s of report.signals)detail.append(signalLink(s,change(s)[0]+" · "+s.readout));
 if(report.previous)note("Last week, "+quantity(report.previous.signals,"signal")+" and "+quantity(report.previous.mentions,"mention")+" were visible. A returning signal brings back its earlier excerpts too.");
}
function about(){
 title("How it works");
 note("Meridian Systems, the accounts and the deals are fictional. This is a three-week product review with a simulated PM identity.");
 heading("1. Connect feedback");
 note("Six sources feed one account history. Recorded model results identify individual excerpts. Similarity and intent checks group related requests for review.");
 heading("2. Compare weekly evidence");
 note("Current permissions apply to both weeks. Every open deal counts once across the dashboard. Bars compare each group with its previous size, including a previously dismissed group.");
 heading("3. Make a decision");
 note("The briefing uses matching recorded Qwen suggestions when available. A separate search checks dated product documentation for selected topics. Only the PM can change a decision.");
 heading("Try the example");
 note("Compare February 2 and February 9. Check the Excel evidence, then trace the linked pipeline back to the CRM record.");
 note(saved?"This portable demo runs from recorded data. It cannot change any reviews.":"Refresh to pick up saved changes. The learning lab shows earlier experiments on separate dates.");
}
const views={signal,pipeline,accounts,mentions,briefing:brief,review,knowledge,signals,about};
function drawView(){
 const current=trail.at(-1);
 detail.replaceChildren();
 $("context").textContent="ProductSignal  /  "+dateText(report.as_of);
 $("back").hidden=trail.length<2;
 views[current.view](current.key);
 if(!panel.open)panel.showModal();
 $("close").focus({preventScroll:true});
 panel.scrollTop=current.scroll;
}
function explore(scope){
 $("scope").value=scope;
 $("find").value="";
 renderTable();
 $("explorer").scrollIntoView({block:"start"});
 $("find").focus({preventScroll:true});
}
function go(view,key){
 if(!$("enterprise").hidden){
  if(view==="about"){dataQuality();return}
  leaveEvaluation(view);
  return;
 }
 if(!$("assistant").hidden){
  if(view==="about"){chatHelp();return}
  leaveEvaluation(view);
  return;
 }
 if(!$("evaluation").hidden){
  if(view==="about"){methodology();return}
  leaveEvaluation(view);
  return;
 }
 if(!report)return;
 if(view==="overview"){clearTable();window.scrollTo(0,0);return}
 if(view==="explore"){explore("all");return}
 if(!panel.open)trail=[];
 if(trail.length)trail.at(-1).scroll=panel.scrollTop;
 trail.push({view,key,scroll:0});
 drawView();
}
$("back").onclick=()=>{trail.pop();drawView()};
$("close").onclick=()=>panel.close();
panel.onclick=e=>{if(e.target===panel&&e.clientX<panel.getBoundingClientRect().left)panel.close()};
document.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>go(b.dataset.go));
$("find").oninput=renderTable;
$("scope").onchange=renderTable;

async function load(day){
 const token=++request;
 if(panel.open)panel.close();
 report=null;
 $("board").hidden=true;
 $("alert").hidden=true;
 $("week").disabled=$("refresh").disabled=true;
 $("insight").textContent="Preparing the weekly review…";
 try {
  let result;
  if(saved)result=saved[day||Object.keys(saved).sort().at(-1)];
  else {
   const res=await fetch("/api/dashboard"+(day?"?as_of="+encodeURIComponent(day):""),{cache:"no-store"});
   if(!res.ok)throw Error(res.status===403?"This page requires the PM account.":res.status===422?"Choose one of the available review dates.":"The weekly review could not be loaded.");
   result=await res.json();
  }
  if(request!==token)return;
  if(!result)throw Error("This date is unavailable.");
  report=result;
  render();
  $("board").hidden=false;
  $("week").disabled=false;
  if(!saved){
   history.replaceState(null,"",location.pathname+"?as_of="+report.as_of);
   $("enterpriseLink").href="/enterprise?review="+report.as_of;
   $("assistantLink").href="/assistant?as_of="+report.as_of;
   $("evalLink").href="/evaluation?as_of="+report.as_of;
  }
 }catch(err){
  if(request!==token)return;
  report=null;
  $("board").hidden=true;
  $("insight").textContent="Review unavailable";
  $("alert").hidden=false;
  $("alert").replaceChildren(err.message,button("",()=>load(),"Open latest review"));
 }finally{
  if(request===token)$("refresh").disabled=false;
 }
}
const requested=()=>new URLSearchParams(location.search).get("as_of");
$("week").onchange=()=>load($("week").value);
$("refresh").onclick=()=>load(report?.as_of);
if(saved){
 $("refresh").hidden=$("lab").hidden=true;
 if(location.protocol==="https:"||location.protocol==="http:"){
  const home=el("a","",icon("back"),"Demo home");
  home.href="../index.html";
  home.title="Demo home";
  home.setAttribute("aria-label","Demo home");
  $("lab").after(home);
 }
}
// The shared page starts in assistant.js, after all controllers are defined.
