"use strict";
const enterpriseDemo = null;
const msDates = Array.from({length:12},(_,i)=>new Date(Date.UTC(2027,0,8+7*i)).toISOString().slice(0,10));
const msChannels={sales_note:["Sales notes","#0c9d89"],...channels};
const msTabs={feedback:"Feedback",accounts:"Accounts",deals:"Opportunities",usage:"Usage",docs:"Product docs"};
const msStage={open:"Open",closed_lost:"Closed lost",closed_won:"Closed won"};
const msNumber=n=>n.toLocaleString("en-US");
const msAmount=c=>c>=100000000&&c%1000000===0?"$"+msNumber(c/100000000)+"M":money(c,true);
let cohort,msAccounts,msDay,msTab="feedback",msPage=0;
function closeEnterprise(){
 $("enterprise").hidden=true;
 $("enterpriseLink").removeAttribute("aria-current");
}
function offlineCohort(day){
 // Portable file includes the whole authorized cohort. Reconstruct the visible cutoff.
 const d=enterpriseDemo;
 const rows=d.feedback.filter(f=>f.occurred<=day);
 const linked=new Set(rows.map(f=>f.opportunity_id));
 const deals=d.deals.filter(r=>r.opened<=day).map(r=>r.closed&&r.closed>day?
   {...r,stage:"open",closed:null,reason:null}:r);
 const open=deals.filter(r=>r.stage==="open"&&linked.has(r.id));
 return {...d,weeks:d.weeks.filter(w=>w<=day),feedback:rows,deals,
  cases:d.cases.filter(r=>r.changed<=day),usage:d.usage.filter(r=>r.week<=day),
  linked_deals:open.length,open_cents:open.reduce((n,d)=>n+d.cents,0)};
}
let analyzing=false;
async function openEnterprise(day, discovery=false, live=false){
 analyzing=discovery;
 const path=discovery?"/enterprise/discovery":"/enterprise";
 const name=discovery?"Signal discovery":"Enterprise data";
 if(!day||!msDates.includes(day))day=msDates.at(-1);
 if(!$("product").hidden&&report)returnDay=report.as_of;
 if(!saved){
  const prev=new URLSearchParams(location.search).get("review");
  returnDay=["2027-01-26","2027-02-02","2027-02-09"].includes(prev)?prev:"2027-02-09";
  $("evalLink").href="/evaluation?as_of="+returnDay;
  $("assistantLink").href="/assistant?as_of="+returnDay;
  history.replaceState(null,"",path+"?as_of="+day+"&review="+returnDay);
 }
 const token=++request;
 stopChat();
 if(panel.open)panel.close();
 $("enterprise").hidden=false;
 $("product").hidden=$("assistant").hidden=$("evaluation").hidden=$("refresh").hidden=true;
 document.querySelectorAll("#rail [aria-current]").forEach(n=>n.removeAttribute("aria-current"));
 $("enterpriseLink").setAttribute("aria-current","page");
 $("msTitle").textContent=document.querySelector(".crumb strong").textContent=name;
 $("scaleSwitch").replaceChildren(icon(discovery?"database":"spark"),discovery?"Source data":"AI discovery");
 $("quality").hidden=discovery;
 $("scaleBody").replaceChildren();
 $("scaleSwitch").disabled=$("scaleBody").hidden=true;
 document.querySelector(".skip").textContent="Skip to "+name.toLowerCase();
 document.title=name+" · ProductSignal";
 $("enterpriseDay").replaceChildren(...msDates.map(d=>new Option("Through "+dateText(d,false),d)));
 $("enterpriseDay").value=day;
 $("enterpriseDay").disabled=$("quality").disabled=$("enterpriseBody").hidden=true;
 $("enterpriseIntro").textContent=live?"Running MiniLM locally on visible excerpts…":"Reading the authorized Meridian records…";
 $("store").textContent="Meridian Systems";
 cohort=msAccounts=null;
 for(const key of ["dataRows","featured","historyChart","enterpriseMetrics"])$(key).replaceChildren();
 window.scrollTo(0,0);
 try{
  let data;
  if(saved)data=offlineCohort(day);
  else{
   const res=live?await fetch("/api/enterprise/discovery/live",{
    method:"POST",cache:"no-store",headers:{"Content-Type":"application/json","X-ProductSignal-Discovery":"1"},
    body:JSON.stringify({as_of:day})}):await fetch("/api"+path+"?as_of="+day,{cache:"no-store"});
   if(res.status===503)throw Error("unavailable");
   if(!res.ok)throw Error();
   data=await res.json();
  }
  if(request!==token)return;
  cohort=data;
  msDay=day;
  msAccounts=new Map(data.accounts.map(a=>[a.account_id,a]));
  $("enterpriseIntro").textContent="Jan 4 – "+dateText(day)+"  ·  "+quantity(data.weeks.length,"week")+"  ·  PM access";
  $("store").textContent=saved?"Read-only demo":"Source dataset";
  $("scaleSwitch").disabled=$("enterpriseDay").disabled=$("quality").disabled=false;
  if(discovery){
   drawScale(saved?scaledDemo[day]:data.analysis);
   $("scaleBody").hidden=false;
  }else{
   $("enterpriseBody").hidden=false;
   drawEnterprise();
  }
 }catch(err){
  if(request!==token)return;
  if(discovery&&err.message==="unavailable"){
   $("enterpriseIntro").replaceChildren(live?"Local MiniLM unavailable. ":"Recorded scores unavailable. ",
    button("traceLink",()=>openEnterprise(day,true,!live),live?"Use recorded scores":"Run MiniLM locally"),
    " · ",button("traceLink",()=>openEnterprise(day),"Source data"));
  }else $("enterpriseIntro").replaceChildren("Couldn’t load this PM dataset. ",button("traceLink",()=>openEnterprise(day,discovery),"Try again"));
 }
}
$("enterpriseLink").onclick=e=>{
 if(saved||!$("enterprise").hidden){
  e.preventDefault();
  if($("enterprise").hidden||analyzing)openEnterprise($("enterprise").hidden?undefined:msDay);
 }
};
$("enterpriseDay").onchange=e=>openEnterprise(e.target.value,analyzing);
$("scaleSwitch").onclick=()=>openEnterprise(msDay,!analyzing);
$("quality").onclick=()=>dataQuality();
function dataQuality(){
 if(!cohort)return;
 const copies=cohort.feedback.reduce((n,r)=>n+r.deliveries-1,0);
 const missing=cohort.feedback.filter(r=>!r.opportunity_id).length;
 const gaps=cohort.usage.filter(r=>r.active_users===null).length;
 const lost=cohort.deals.filter(d=>d.stage==="closed_lost");
 const unknown=lost.filter(d=>!d.reason||d.reason==="timing").length;
 showDetail("Meridian Systems  /  "+dateText(msDay),"Data quality",
  subtle("This separate portfolio dataset contains fictional records. Current PM permissions apply before counting. The weekly AI review still uses the original pilot."),
  subhead("Source records"),...Object.entries(msChannels).filter(([key])=>key!=="salesforce").map(([key,[label]])=>
   labelPair(label,msNumber(cohort.feedback.filter(r=>r.source===key).length))),
  subhead("Checks and gaps"),
  labelPair("Repeated deliveries excluded",copies),labelPair("Feedback without a linked deal",missing),
  labelPair("Account weeks missing telemetry",gaps),labelPair("Losses with timing or no reason",unknown),
  subhead("Counting rules"),subtle("A repeated delivery has the same record ID and identical payload. Distinct notes remain separate. Only explicit open deal links count toward pipeline. An absent usage measurement stays unknown."),
  subhead("Scope"),subtle("The source cohort has its own account grants. Workspace totals cover only visible records through the selected Friday. Search and channel filters affect the list below the charts."));
}
function msMetric(label,value,caption,name,color,tab){
 return button("metric",()=>chooseTab(tab,true),tile(name,color),el("span","name",label),
  el("strong","",value),el("small","",caption));
}
function drawEnterprise(){
 const c=cohort;
 const current=c.usage.filter(u=>u.week===msDay&&u.active_users!==null);
 const users=current.reduce((n,r)=>n+r.active_users,0);
 const distinct=new Set(c.accounts.map(a=>a.industry)).size;
 $("enterpriseMetrics").replaceChildren(
  msMetric("Accounts",msNumber(c.accounts.length),distinct+" industries","building","blue","accounts"),
  msMetric("Feedback records",msNumber(c.feedback.length),quantity(new Set(c.feedback.map(f=>f.source)).size,"channel"),"message","teal","feedback"),
  msMetric("Linked pipeline",msAmount(c.open_cents),quantity(c.linked_deals,"open deal"),"layers","gold","deals"),
  msMetric("Weekly users",msNumber(users),current.length+" accounts reporting","people","purple","usage"));
 const hist=$("historyChart");
 hist.replaceChildren(el("div","row heading",subhead("Weekly feedback"),el("span","meta","By source")));
 const groups={sales_note:"Sales notes",support:"Support",other:"Other channels"};
 const legend=el("div","row msLegend");
 const colors=["#099987","#7596df","#b5a0e4"];
 Object.values(groups).forEach((name,i)=>legend.append(el("span","row",dot(colors[i]),name)));
 const plot=el("div","msPlot");
 const totals=c.weeks.map((day,i)=>{
  const list=c.feedback.filter(r=>r.occurred<=day&&(!i||r.occurred>c.weeks[i-1]));
  return [list.filter(r=>r.source==="sales_note").length,list.filter(r=>r.source==="support").length,
   list.filter(r=>!["sales_note","support"].includes(r.source)).length];
 });
 const max=Math.max(...totals.map(t=>t.reduce((x,y)=>x+y,0)),1);
 msDates.forEach((day,i)=>{
  const vals=totals[i];
  const bar=el("div","msStack");
  const size=vals?vals.reduce((x,y)=>x+y,0):0;
  const col=button("msColumn",()=>openEnterprise(day),bar,el("span","",dateText(day,false)));
  if(vals){
   bar.style.height=(size/max*75)+"%";
   vals.forEach((n,k)=>{
    if(!n)return;
    const part=el("i");
    part.style.height=n/size*100+"%";
    part.style.background=colors[k];
    bar.append(part);
   });
   bar.append(el("b","",size+""));
  }else col.classList.add("msFuture");
  col.title="View through "+dateText(day)+(vals?" · "+vals.join(" / ")+" records":"");
  col.setAttribute("aria-label",col.title);
  plot.append(col);
 });
 hist.append(legend,plot);
 const stories=$("featured");
 stories.replaceChildren(el("div","row heading",subhead("Customer stories"),icon("people")));
 const examples=[
  ["MS-001","One search after a merger","search","blue"],
  ["MS-002","Five notes, one opportunity","layers","teal"],
  ["MS-003","Did sign-in recover?","pulse","gold"]
 ];
 for(const [id,headline,name,color] of examples){
  const a=msAccounts.get(id);
  if(!a)continue;
  const heading=msDay===msDates.at(-1)?headline:a.industry+" account";
  const n=c.feedback.filter(r=>r.account_id===id).length;
  stories.append(button("storyLine",()=>accountView(id),tile(name,color),
    el("span","",el("b","",heading),el("small","",a.name+" · "+quantity(n,"record"))),icon("right")));
 }
 chooseTab(msTab);
}
function chooseTab(tab,scroll=false){
 msTab=tab;
 msPage=0;
 $("enterpriseFind").value="";
 $("enterpriseFind").placeholder=tab==="docs"?"Title, passage or ID":"Account, ID or keyword";
 const labels={feedback:"All channels",accounts:"All industries",deals:"All stages",usage:"All weeks"};
 const entries={feedback:Object.entries(msChannels).filter(([key])=>key!=="salesforce").map(([k,v])=>[k,v[0]]),
  accounts:[...new Set(cohort.accounts.map(a=>a.industry))].sort().map(n=>[n,n]),
  usage:cohort.weeks.map(w=>[w,dateText(w,false)]).reverse(),deals:[["linked","Linked open deals"],...Object.entries(msStage)]};
 $("filterControl").hidden=tab==="docs";
 $("dataFilter").replaceChildren(new Option(labels[tab]||"All",""),...(entries[tab]||[]).map(([v,t])=>new Option(t,v)));
 $("dataTabs").replaceChildren(...Object.entries(msTabs).map(([k,label])=>{
  const b=button("",()=>chooseTab(k),label);
  b.setAttribute("aria-pressed",String(tab===k));
  return b;
 }));
 drawRecords();
 if(scroll&&tab==="deals"){
  $("dataFilter").value="linked";
  drawRecords();
 }
 if(scroll)$("sourceExplorer").scrollIntoView({block:"start"});
}
function msUsage(u){
 return u.active_users===null?"No telemetry":msNumber(u.active_users)+" active · "+msNumber(u.searches)+" searches · "+msNumber(u.reports)+" reports";
}
function msDealText(d){
 return msStage[d.stage]+" · "+money(d.cents)+(d.stage==="closed_lost"?" · "+(d.reason||"Unknown reason"):"");
}
function recordRow(r){
 const a=msAccounts.get(r.account_id);
 const target=()=>accountView(r.account_id,r.id,r.week);
 let headline=a?.name, excerpt, tag, stamp, color="blue", fn=target;
 switch(msTab){
  case "feedback":
   excerpt=r.body;tag=msChannels[r.source][0];stamp=dateText(r.occurred,false);
   color=r.source==="support"?"blue":r.source==="sales_note"?"teal":"purple";
   break;
  case "accounts":
   excerpt=a.industry+" · "+a.region+" · "+msNumber(a.seats)+" seats";tag=a.plan;stamp=a.account_id;break;
  case "deals":
   excerpt=r.description;tag=msStage[r.stage];stamp=money(r.cents,true);color=r.stage==="open"?"teal":"gray";break;
  case "usage":
   excerpt=msUsage(r);tag=r.active_users===null?"Missing":Math.round(r.active_users/a.seats*100)+"% active";stamp=dateText(r.week,false);break;
  case "docs":
   headline=r.title;excerpt=r.passages[0];tag=r.id+" v"+r.version;stamp=dateText(r.effective,false);
   fn=()=>showDetail("Approved · "+tag,r.title,subtle("Effective "+dateText(r.effective)),...r.passages.map(p=>el("blockquote","sourceQuote",p)));
 }
 return button("msRecord",fn,el("span","msWho",el("b","",headline),el("small","",r.id&&a?r.id:r.week?a.account_id:a?.region||"Approved document")),
   el("span","msPreview",excerpt),el("span","msTag "+color,tag),el("span","msStamp",stamp),icon("right"));
}
function drawRecords(){
 const group=msTab, val=$("dataFilter").value, term=$("enterpriseFind").value.toLowerCase().trim();
 const data=group==="docs"?cohort.documents.filter(d=>d.weeks.includes(msDay)):cohort[group];
 const linked=val==="linked"?new Set(cohort.feedback.map(f=>f.opportunity_id)):null;
 const rows=data.filter(r=>{
  const a=msAccounts.get(r.account_id);
  if(linked){
   if(r.stage!=="open"||!linked.has(r.id))return false;
  }else if(val&&(r.source||r.industry||r.stage||r.week)!==val)return false;
  return !term||[r.id,r.account_id,a?.name,a?.region,r.title,r.body,r.opportunity_id,r.description,
   r.reason,r.week,r.passages?.join(" ")].filter(Boolean).join(" ").toLowerCase().includes(term);
 });
 if(group==="usage")rows.sort((a,b)=>b.week.localeCompare(a.week));
 const total=rows.length,start=msPage*10;
 $("results").textContent=msNumber(total)+" "+(total===1?"record":"records");
 $("dataRows").replaceChildren(...rows.slice(start,start+10).map(recordRow));
 if(!total)$("dataRows").append(el("div","noCases","No matches in this view. ",button("traceLink",()=>chooseTab(group),"Clear filters")));
 const pager=$("dataPager");
 pager.replaceChildren();
 if(total>10){
  const jump=step=>{msPage+=step;drawRecords();$("sourceExplorer").scrollIntoView({block:"start"})};
  const prev=button("outline",()=>jump(-1),icon("back"),"Previous"), next=button("outline",()=>jump(1),"Next",icon("right"));
  prev.disabled=msPage===0;next.disabled=start+10>=total;
  pager.append(prev,el("span","meta",msNumber(start+1)+"–"+msNumber(Math.min(start+10,total))+" of "+msNumber(total)),next);
 }
}
$("dataFilter").onchange=$("enterpriseFind").oninput=()=>{msPage=0;drawRecords()};
function accountView(id,selected,selectedWeek){
 const a=msAccounts.get(id);
 const rows=cohort.feedback.filter(r=>r.account_id===id);
 const usage=cohort.usage.filter(r=>r.account_id===id);
 const linked=new Set(rows.map(r=>r.opportunity_id));
 const deals=cohort.deals.filter(r=>r.account_id===id);
 const open=deals.filter(r=>linked.has(r.id)&&r.stage==="open");
 const sum=open.reduce((n,d)=>n+d.cents,0);
 const summary=el("div","box",el("div","row",chip(a.region,"gray"),chip(a.industry,"blue")),
  el("h3","","Linked open pipeline"),el("strong","money",money(sum)),
  subtle(quantity(rows.length,"feedback record")+" · "+quantity(open.length,"linked open deal")));
 showDetail("Account history  /  "+dateText(msDay),a.name,subtle(id+" · "+a.plan+" · "+msNumber(a.seats)+" seats"),summary);
 heading("Weekly active users");
 const chart=el("div","msMini");
 for(const u of usage){
  const label=dateText(u.week,false)+" · "+msUsage(u);
  const bar=el("div","",el("small","",u.active_users===null?"—":Math.round(100*u.active_users/a.seats)+"%"));
  bar.style.height=Math.max(2,100*u.active_users/a.seats)+"%";
  bar.title=label;
  chart.append(bar);
 }
 detail.append(chart,subtle(dateText(usage[0].week,false)+" – "+dateText(msDay,false)+" · Share of licensed seats. A dash means missing telemetry."));
 const weekly=el("details","",el("summary","","Inspect usage by week"));
 for(const u of usage)weekly.append(el("small","",dateText(u.week,false)+" · "+msUsage(u)));
 if(selectedWeek){
  weekly.open=true;
  [...weekly.querySelectorAll("small")][cohort.weeks.indexOf(selectedWeek)].classList.add("msUsageChosen");
 }
 detail.append(weekly);
 heading("CRM opportunities");
 let focus;
 for(const d of deals){
  const box=el("div","box",el("strong","",d.id+" · "+msDealText(d)),
   el("p","",d.description),el("small","",linked.has(d.id)?quantity(rows.filter(r=>r.opportunity_id===d.id).length,"linked record"):"No feedback link",
   " · Opened "+dateText(d.opened,false),d.closed?" · Closed "+dateText(d.closed,false):""));
  detail.append(box);
  if(selected===d.id)focus=box;
 }
 heading("Feedback timeline");
 if(!rows.length)note("No feedback by this date.");
 for(const r of rows){
  const name=msChannels[r.source][0];
  const box=el("div","box",el("div","row",dot(msChannels[r.source][1]),el("strong","",name),el("span","meta",dateText(r.occurred))),
   el("blockquote","",r.body),el("small","",r.id+" · "+(r.opportunity_id||"No opportunity link")));
  if(r.source==="support"){
   const events=cohort.cases.filter(e=>e.id===r.id);
   box.append(el("small","","Opened"+events.map(e=>" → "+e.state+" "+dateText(e.changed,false)).join("")));
  }
  if(r.turns){
   const turns=el("details","",el("summary","","Read full transcript"));
   for(const t of r.turns)turns.append(el("p","",el("strong","",t.speaker==="customer"?"Customer  ":"Seller  "),t.text));
   box.append(turns);
  }
  if(r.deliveries>1)box.append(el("small","",r.deliveries+" deliveries · Counted once"));
  detail.append(box);
  if(selected===r.id)focus=box;
 }
 if(selectedWeek)weekly.scrollIntoView({block:"center"});
 if(focus){focus.classList.add("msChosen");focus.scrollIntoView({block:"center"})}
}
