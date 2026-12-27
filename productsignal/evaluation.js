"use strict";
// The portable version embeds only an already-graded, synthetic comparison.
const benchmark = null;
const taskList = {
 quality:["Signal quality","pulse","How often does discovery connect the right customer needs across accounts?"],
 review:["Review decisions","check","Can we cut the review queue without adding false positives?"],
 retrieval:["Retrieval","book","When search finds the right document, does the seller get a supported answer?"],
 classification:["Classification","message","Can we tell a new request from a refusal or a purchase condition?"],
 grouping:["Clustering","layers","Which feedback belongs together, and what happens when we raise the similarity threshold?"],
 runtime:["Runtime","clock","How long did local inference and stored vector search take?"]
};
const groupLabels={audit:"Final test",original:"Original",challenge:"Challenge"};
const methods={rules:"Keyword rule",minilm:"MiniLM",baseline:"Hybrid + intent",standard:"Standard Qwen",cautious:"Cautious Qwen"};
const actionText={include:"Include",exclude:"Exclude",review:"Review",skip:"Skip"};
const outcomeText={good:"Correct",bad:"Incorrect",hold:"For review"};
const tone={good:"teal",bad:"red",hold:"blue"};
const percent=n=>n==null?"—":+(n*100).toFixed(1)+"%";
const ratio=(a,b)=>a+" / "+b;
const secs=ms=>ms==null?"—":(ms/1000).toFixed(2)+" s";
const evalState={task:"review",qset:"challenge",qmethod:"standard",split:"audit",policy:"cautious",rag:"reserved",floor:"0.36"};
let packet, scores, returnDay, caseFilter;
const currentSet=()=>scores.reviews.groups[evalState.split];
const chip=(text,color="gray")=>el("span","pill "+color,text);
const subtle=text=>el("p","subtle",text);
const labelPair=(name,value)=>el("div","labelPair",el("span","",name),el("b","",value));
const subhead=text=>el("h2","",text);
const section=(...items)=>el("section","panel labCard",...items);
const splitPanels=(a,b)=>el("div","labSplit",a,b);
function selectControl(name,options,selected,callback){
 const select=el("select");
 select.setAttribute("aria-label",name);
 for(const [id,text] of Object.entries(options))select.add(new Option(text,id));
 select.value=selected;
 select.onchange=()=>callback(select.value);
 return el("label","control",icon("filter"),select,icon("down"));
}
function changeOption(key,value){
 evalState[key]=value;
 const active=document.activeElement.getAttribute("aria-label");
 paintEvaluation();
 if(active)[...$("options").querySelectorAll("select")].find(s=>s.getAttribute("aria-label")===active)?.focus({preventScroll:true});
}
function choices(key,name,options){
 $("options").append(selectControl(name,options,evalState[key],v=>changeOption(key,v)));
}
function context(what,more){
 $("scopeInfo").append(el("strong","",what),el("span","",more));
}
function tiles(...rows){
 const colors=["teal","gold","blue","purple"];
 const items=rows.map(([name,value,hint,ic],i)=>el("div","metric",el("span","name",name),
    tile(ic,colors[i]),el("strong","",value),el("small","",hint)));
 $("scores").append(el("div","labTiles",...items));
}
function chartLine(label,n,max,value,color="tealBar"){
 const bar=el("div","fill "+color);
 bar.style.width=(max?100*n/max:0)+"%";
 return el("div","labLine",el("span","",label),el("div","track",bar),el("b","",value));
}
function labTable(head,rows,cls=""){
 const fields=head.map(t=>{const th=el("th","",t);th.scope="col";return th});
 const body=rows.map(row=>{
  const cells=row.map((value,i)=>{
   const c=el("td","",value);
   c.dataset.col=head[i];
   return c;
  });
  return el("tr","",...cells);
 });
 return el("table","labTable "+cls,el("thead","",el("tr","",...fields)),el("tbody","",...body));
}
function showDetail(caption,headingText,...blocks){
 $("back").hidden=true;
 $("context").textContent=caption;
 detail.replaceChildren();
 title(headingText);
 detail.append(...blocks);
 panel.showModal();
 $("close").focus({preventScroll:true});
 panel.scrollTop=0;
}
function methodology(){
 if(!scores)return;
 showDetail("ProductSignal · Recorded evaluation","How to read the scores",
  el("div","finding","These synthetic examples were labeled by the project author. Results describe this replay. They do not estimate production performance."),
  el("h3","","1. Keep the comparisons fair"),
  subtle("Every review method sees the same 24 messages in each set. Original and Challenge informed the cautious policy. Final test was written after both policies were fixed. These cases are now regression examples."),
  el("h3","","2. Decide before grading"),
  subtle("A rule and MiniLM look for outbound Excel requests. The hybrid check inspects their combined candidates for intent. Only unresolved messages go to "+scores.reviews.model+". Two policies check the same saved response. Cautious also defers partial quotes and competing formats."),
  el("h3","","3. Account for deferrals"),
  subtle("Precision asks how many included requests were genuine. Recall asks how many genuine requests were included automatically. A positive held for review lowers recall. It is not an incorrect automatic decision."),
  subtle("F1 balances precision and recall. Decided accuracy excludes pending reviews. Queue reduction counts messages and cannot tell us how many working hours a reviewer saved."),
  el("h3","","4. Grade each task separately"),
  subtle("Retrieval measures passage ranking, citations and abstentions. Classification checks exact labels on fixed excerpts. Clustering checks pairs of records. The runtime tab reports recorded calls and warm ranking trials separately."),
  el("h3","","Reproduce locally"),
  el("div","box",el("code","",".venv/bin/python -m evaluation.scorecard.build")),
  el("small","","Report fingerprint · "+packet.digest));
}
function verdict(c,method){
 const choice=c.choices[method];
 return choice==="review"?"hold":(choice==="include")===c.expected?"good":"bad";
}
function caseExplorer(items,open,filters){
 const search=el("input");
 search.type="search";search.placeholder="Search cases";search.setAttribute("aria-label","Search cases");
 const total=el("span","labCount");
 const list=el("div","resultList");
 let value="all";
 const options={all:"All cases",...filters};
 const control=selectControl("Filter cases",options,value,v=>{value=v;update()});
 const title=el("div","row labTitle",el("div","row",subhead("Case explorer"),total),
   el("div","row tools",el("label","control",icon("search"),search),control));
 const block=el("section","panel caseList",title,list);
 const sorted=[...items].sort((a,b)=>["bad","hold","good"].indexOf(a.state)-["bad","hold","good"].indexOf(b.state));
 function update(){
  const q=search.value.trim().toLowerCase();
  const visible=sorted.filter(r=>(value==="all"||r.filters.includes(value))
    && (r.c.id+" "+r.c.text).toLowerCase().includes(q));
  list.replaceChildren();
  total.textContent=visible.length+" of "+items.length;
  for(const {c,state,summary,status} of visible){
   list.append(button("caseRow",()=>open(c),el("span","caseID",c.id),
    el("span","caseText",c.text,el("small","",summary)),chip(status||outcomeText[state],tone[state]),icon("right")));
  }
  if(!visible.length)list.append(el("p","noCases","No matching cases. ",button("traceLink",()=>caseFilter("all"),"Reset filters")));
 }
 caseFilter=v=>{
  search.value="";
  control.querySelector("select").value=value=v;
  update();
  block.scrollIntoView({block:"start"});
  search.focus({preventScroll:true});
 };
 search.oninput=update;
 update();
 $("scores").append(block);
}
function spotlight(titleText,c,descr,inspect){
 return section(el("div","row spotHeading",subhead(titleText),el("span","caseID",c.id)),
  el("blockquote","spotQuote","“"+c.text+"”"),subtle(descr),
  button("traceLink",()=>inspect(c),"Inspect case",icon("right")));
}
function explainIntent(c){
 const policy=evalState.policy;
 if(c.id==="A02")return "The buyer wants to put data into a register. Both policies counted it as an export.";
 if(c.id==="N12")return "The model recognized praise for uploads and missed a separate request for downloads.";
 if(c.id==="B07")return policy==="cautious"?"The buyer wants PDF. Cautious Qwen sends the competing formats to review.":"Standard Qwen counted a request for PDF as an Excel export.";
 return "Expected "+(c.expected?"an export":"no export")+". "+c.reasons[policy];
}
function reviewDetail(c){
 const blocks=[el("blockquote","",c.text),labelPair("Expected demand",c.expected?"Excel export":"No Excel export"),
   labelPair("MiniLM similarity",c.score.toFixed(3)+" · cutoff "+scores.reviews.threshold)];
 if(c.choices.standard!==c.choices.cautious){
  const avoided=verdict(c,"standard")==="bad";
  blocks.push(el("div","finding"+(avoided?"":" warn"),avoided?
   "Caution avoided an incorrect decision by returning this message to the queue.":
   "Caution returned a correct automatic decision to the queue. This adds reviewer work."));
 }
 for(const [key,name] of Object.entries(methods)){
  const state=verdict(c,key);
  const box=el("div","box",el("div","row",el("strong","",name),chip(actionText[c.choices[key]]+" · "+outcomeText[state],tone[state])));
  if(c.reasons[key])box.append(subtle(c.reasons[key]));
  blocks.push(box);
 }
 if(c.model)blocks.push(el("h3","","Recorded Qwen output"),labelPair("Intent",c.model.intent),
  el("blockquote","",c.model.quote),subtle(secs(c.ms)+" · "+c.tokens+" tokens · One response shared by both policies."));
 if(["A02","N12","B07"].includes(c.id))blocks.push(el("div","finding warn",explainIntent(c)));
 showDetail(groupLabels[evalState.split]+" · "+c.id,"Excel export intent",...blocks);
}
function queueChart(g){
 const initial=g.methods.baseline.reviews;
 const chart=section(subhead("What happened to the review queue?"),
   subtle(quantity(initial,"message")+" deferred by hybrid retrieval and intent checks."));
 const legend=el("div","row segLegend");
 for(const [key,name] of Object.entries({good:"Correct",bad:"Incorrect",hold:"Still in review"}))
  legend.append(el("span","",el("i","seg "+key),name));
 chart.append(legend);
 for(const key of ["baseline","standard","cautious"]){
  const m=g.methods[key], track=el("div","segTrack");
  const counts={good:m.correct||0,bad:m.wrong||0,hold:m.reviews};
  for(const [kind,n] of Object.entries(counts)){
   if(!n)continue;
   const seg=el("span","seg "+kind,n);
   seg.style.flex=n;
   track.append(seg);
  }
  const row=el("div","segRow",el("span","",key==="baseline"?"Before Qwen":methods[key]),track);
  row.setAttribute("aria-label",methods[key]+", "+counts.good+" correct, "+counts.bad+" incorrect, "+counts.hold+" held");
  row.setAttribute("role","img");
  chart.append(row);
 }
 const changed=g.cases.filter(c=>c.choices.standard!==c.choices.cautious);
 chart.append(button("traceLink chartLink",()=>caseFilter("changed"),"Compare "+changed.length+" cases where policies differ",icon("right")));
 return chart;
}
function reviewPage(){
 const g=currentSet(), policy=evalState.policy, m=g.methods[policy], initial=g.methods.baseline.reviews;
 context("Excel export requests",g.cases.length+" messages · "+g.positives+" positive");
 choices("split","Review dataset",groupLabels);
 choices("policy","Decision policy",{cautious:methods.cautious,standard:methods.standard});
 const drop=percent(m.released/initial);
 tiles(["Human reviews",initial+" → "+m.reviews,drop+" fewer in queue","people"],
   ["New errors",m.wrong,m.correct+" of "+m.released+" decisions correct","warn"],
   ["Precision",percent(m.precision),m.tp+" of "+(m.tp+m.fp)+" hits correct","check"],
   ["Recall",percent(m.recall),m.tp+" of "+g.positives+" requests found","search"]);
 const failure=g.cases.find(c=>c.choices.baseline==="review" && verdict(c,policy)==="bad");
 const example=failure||g.cases.find(c=>verdict(c,"standard")==="bad"&&verdict(c,policy)==="hold")||g.cases[0];
 $("scores").append(splitPanels(queueChart(g),spotlight(failure?"Error spotlight":"Caught by caution",example,explainIntent(example),reviewDetail)));
 const table=labTable(["Method","Precision","Recall","F1","False hits","Missed","Review","Decided accuracy"],
   Object.entries(methods).map(([key,name])=>{
    const x=g.methods[key];
    return [name,percent(x.precision),percent(x.recall),percent(x.f1),x.fp,x.fn,x.reviews,percent(x.decided_accuracy)];
   }));
 table.tBodies[0].rows[Object.keys(methods).indexOf(policy)].classList.add("selected");
 const label=subtle("Missed includes genuine requests held for review. Accuracy excludes pending reviews. ");
 label.append(button("traceLink",()=>caseFilter("bad"),"Inspect "+m.errors+" errors ("+m.wrong+" new, "+(m.errors-m.wrong)+" inherited)",icon("right")));
 $("scores").append(el("section","panel comparison",el("div","row labTitle",subhead("Method comparison"),el("span","meta","Same "+g.cases.length+" messages")),table,label));
 const items=g.cases.map(c=>{
  const held=c.choices.baseline==="review", state=verdict(c,policy);
  const filters=[state];
  if(held&&state!=="hold")filters.push("released");
  if(held&&state==="bad")filters.push("newError");
  if(c.choices.standard!==c.choices.cautious)filters.push("changed");
  return {c,state,filters,status:state==="bad"?(held?"New error":"Prior error"):outcomeText[state],
    summary:"Expected "+(c.expected?"export":"no export")+" · "+methods[policy]+" → "+actionText[c.choices[policy]]};
 });
 caseExplorer(items,reviewDetail,{bad:"All errors",newError:"New errors",hold:"For review",released:"Automated by Qwen",changed:"Policies differ",good:"Correct"});
}

function ragDetail(c){
 const explain=c.id==="R08"?"The guide was retrieved first. The scope check missed “every week” and withheld the citation.":
  c.expected?"The grader looks for the specific document, version and section effective on this date.":
  "The approved library cannot establish this claim. Withholding a citation is the expected outcome.";
 showDetail("Retrieval · "+c.id,"Citation trace",el("blockquote","",c.text),labelPair("As of",dateText(c.date)),
   labelPair("Expected passage",c.expected||"None"),labelPair("Lexical top result",c.lexical),
   el("h3","","Hybrid ranking"),...(c.hits.length?c.hits.map((ref,i)=>labelPair("Rank "+(i+1),ref)):[subtle("Blocked before retrieval.")]),
   labelPair("Final citation",c.selected||"Withheld"),el("div","finding"+(c.selected!==c.expected?" warn":""),explain),
   subtle("This evaluation checks passage identity and when to abstain. It does not score the wording of generated answers."));
}
function retrievalPage(){
 const g=scores.retrieval[evalState.rag], total=g.known;
 context("Product knowledge",g.cases.length+" questions · "+total+" answerable");
 choices("rag","Retrieval dataset",{reserved:"Reserved",development:"Development"});
 tiles(["Hybrid top 1",ratio(g.first,total),"Right passage first","search"],
  ["Correct citations",ratio(g.cited,total),"Answerable questions","book"],
  ["Safe abstentions",ratio(g.abstained,g.unknown),"No approved answer","check"],
  ["Wrong citations",g.unsupported,"Across "+g.cases.length+" questions","warn"]);
 const mismatch=g.cases.find(c=>c.expected!==c.selected);
 const shown=mismatch||g.cases.find(c=>c.expected && c.lexical!==c.expected)||g.cases[0];
 const desc=shown.id==="R08"?"Both methods ranked the correct PDF guide first. The wording “every week” failed the scope check.":
  "Expected "+(shown.expected||"no citation")+". Lexical search ranked "+shown.lexical+" first. Hybrid search returned "+(shown.hits[0]||"no passage")+" first.";
 const bars=section(subhead("Retrieval vs. answering"),subtle("Each row covers the same "+total+" answerable questions."),
   ...[["Lexical top 1",g.lexical,"blueBar"],["Hybrid top 1",g.first],["Hybrid top 3",g.top3],["Final citation",g.cited,"purpleBar"]]
    .map(([name,n,col])=>chartLine(name,n,total,ratio(n,total),col)));
 $("scores").append(splitPanels(bars,spotlight(mismatch?"Where it failed":"Where hybrid helped",shown,desc,ragDetail)));
 caseExplorer(g.cases.map(c=>{
  const state=c.expected===c.selected?"good":"bad";
  return {c,state,filters:[state,c.expected?"known":"unknown"],
   status:state==="bad"?(c.selected?"Wrong source":"Missed answer"):(c.selected?"Correct":"Abstained"),
   summary:"Expected "+(c.expected||"no citation")+" · Returned "+(c.selected||"no citation")};
 }),ragDetail,{bad:"Errors",known:"Answerable",unknown:"Unsupported",good:"Correct"});
}
function classificationDetail(c){
 showDetail("Classification · "+c.id,"Intent label",el("blockquote","",c.text),
  labelPair("Expected",c.expected),labelPair("Rules",c.rule),labelPair("Before checks",c.model),
  labelPair("After checks",c.kind),subtle(c.note||"No rule changed the model label."),
  subtle("The evaluation uses fixed excerpt boundaries. It tests the assigned label, not the ability to find every issue in a long call."));
}
function classificationPage(){
 const g=scores.classification, n=g.cases.length;
 context("Intent classification",g.messages+" messages · "+n+" excerpts");
 const labels={rule:"Rules",model:"Before checks",kind:"After checks"};
 tiles(...Object.entries(labels).map(([k,name],i)=>[name,percent(g.correct[k]/n),g.correct[k]+" of "+n+" correct",["filter","message","check"][i]]),
   ["Label errors",n-g.correct.kind,"After output checks","warn"]);
 const example=g.cases.find(c=>c.rule===c.expected && c.kind!==c.expected);
 $("scores").append(splitPanels(section(subhead("Exact label accuracy"),subtle("Each method shares the initial safety screen."),
  ...Object.entries(labels).map(([k,name],i)=>chartLine(name,g.correct[k],n,ratio(g.correct[k],n),["blueBar","purpleBar","tealBar"][i])),
  subtle("One instruction-like message went straight to review. The model did not classify it.")),
  spotlight("Where rules won",example,"The buyer made the purchase conditional. The rule identified a blocker. Qwen called it a problem.",classificationDetail)));
 caseExplorer(g.cases.map(c=>{
  const state=c.expected===c.kind?"good":"bad", filters=[state];
  if(c.model!==c.kind)filters.push("changed");
  if(c.rule!==c.kind)filters.push("disagree");
  return {c,state,filters,summary:"Expected "+c.expected+" · Rules "+c.rule+" · After checks "+c.kind};
 }),classificationDetail,{bad:"Errors",changed:"Changed by checks",disagree:"Methods differ",good:"Correct"});
}
function groupingPage(){
 const g=scores.grouping, selected=g.trials.find(t=>t.floor===Number(evalState.floor));
 const total=selected.tp+selected.fn;
 context("Signal discovery",g.requests+" requests · "+total+" related pairs");
 choices("floor","Clustering threshold",Object.fromEntries([...g.trials].sort((a,b)=>a.floor-b.floor)
  .map(t=>[t.floor.toFixed(2),"Threshold "+t.floor.toFixed(2)])));
 tiles(["Pair precision",percent(selected.precision),selected.fp+" false links","layers"],
  ["Pair recall",percent(selected.recall),selected.fn+" missed pairs","search"],
  ["Correct pairs",ratio(selected.tp,total),"Related requests","check"],
  ["Exact groups",ratio(selected.exact,g.expected),"At least 3 accounts","people"]);
 const trials=[g.presets,...g.trials.slice().sort((a,b)=>a.floor-b.floor)];
 const table=labTable(["Method","Precision","Recall","False links","Missed","Exact groups"],
  trials.map(t=>[t.floor?"Cluster at "+t.floor.toFixed(2):"Saved searches",percent(t.precision),percent(t.recall),t.fp,t.fn,ratio(t.exact,g.expected)]));
 table.tBodies[0].rows[trials.indexOf(selected)].classList.add("selected");
 $("scores").append(splitPanels(section(subhead("Recovery of related pairs"),subtle("Two requests form a pair if they share a group."),
   chartLine("Saved searches",g.presets.tp,total,ratio(g.presets.tp,total),"blueBar"),
   chartLine("Clustering",selected.tp,total,ratio(selected.tp,total))),
  section(subhead("The threshold trade-off"),el("p","spotQuote",selected.fp?
   "At this threshold, the groups connect an Excel import with export requests.":
   "At this threshold, the groups avoid false links but lose two genuine connections."),
   subtle("Every pair in a group must meet the threshold. Five of these 21 examples informed the original cutoff. This is a development comparison."))),
  el("section","panel comparison",el("div","labTitle",subhead("Clustering sensitivity")),table,
   subtle("The three saved searches cover specific topics. Clustering can discover other topics. Exact groups must match all expected members.")));
}
function runtimePage(){
 const g=currentSet(), t=g.runtime, rank=scores.ranking;
 context("Local model timing",t.calls+" calls · Recorded on one Mac");
 choices("split","Review dataset",groupLabels);
 tiles(["Median call",secs(t.median_ms),"Middle call time","clock"],
   ["95th percentile",secs(t.p95_ms),"Nearest ranked sample","pulse"],
   ["Total tokens",t.tokens.toLocaleString("en-US"),"Across both policies once","layers"],
   ["API fees","$0","Hardware unpriced","dollar"]);
 const calls=g.cases.filter(c=>c.ms!=null).sort((a,b)=>b.ms-a.ms);
 const bars=section(subhead("Slowest model calls"),subtle("Click a case to see its input and decision."));
 for(const c of calls.slice(0,5))bars.append(button("timed",()=>reviewDetail(c),
     chartLine(c.id,c.ms,calls[0].ms,secs(c.ms))));
 const meta=section(subhead("Run details"),labelPair("Model","Qwen2.5 1.5B · Q4_K_M"),
  labelPair("Inference time",secs(t.total_ms)),labelPair("Failed calls",t.failed),
  labelPair("No model needed",g.cases.length-t.calls+" messages"),
  subtle("Both policies use the same recorded calls. Timings exclude startup, network and UI. Reviewer time and electricity were not measured."));
 const rows=Object.entries(rank.methods).map(([key,m])=>[key==="python"?"Python with re-encoding":"Stored pgvector",m.median+" ms",m.p95+" ms"]);
 $("scores").append(splitPanels(bars,meta),el("section","panel comparison",el("div","labTitle",subhead("Vector search latency")),
  labTable(["Search method","Median","95th percentile"],rows),
  subtle(rank.trials+" warm trials on "+rank.requests+" requests using one prepared query. Avoiding repeated encoding accounts for much of the difference. This separate experiment excludes model startup and reporting.")));
}
function paintEvaluation(){
 const here=evalState.task;
 $("task").textContent=taskList[here][2];
 for(const tab of $("benchNav").children)tab.setAttribute("aria-pressed",tab.dataset.task===here);
 for(const id of ["scores","scopeInfo","options"])$(id).replaceChildren();
 const renderers={quality:qualityPage,review:reviewPage,retrieval:retrievalPage,classification:classificationPage,grouping:groupingPage,runtime:runtimePage};
 renderers[here]();
 if(here==="quality"){
  $("provenance").textContent="Local MiniLM · Synthetic, single-author reference labels · Frozen comparison "+packet.digest.slice(0,12)+" · No production accuracy claim";
  return;
 }
 $("provenance").textContent="Recorded synthetic benchmark · Single-author labels · Report "+packet.digest.slice(0,12)+". No live model or customer data.";
}
for(const [key,[name,ic]] of Object.entries(taskList)){
 const tab=button("",()=>{
  const reload=(evalState.task==="quality")!==(key==="quality");
  evalState.task=key;
  if(reload)openEvaluation();else paintEvaluation();
 },icon(ic),name);
 tab.dataset.task=key;
 $("benchNav").append(tab);
}
$("methodology").onclick=()=>evalState.task==="quality"?qualityMethod():methodology();
$("exportRun").onclick=()=>{
 const file=new Blob([JSON.stringify(packet,null,2)],{type:"application/json"});
 const link=el("a");
 link.href=URL.createObjectURL(file);
 link.download="ProductSignal-evaluation-"+packet.digest.slice(0,12)+".json";
 link.click();
 setTimeout(()=>URL.revokeObjectURL(link.href),1500);
};
function activateEvaluation(on){
 closeEnterprise();
 stopChat();
 $("assistant").hidden=true;
 $("assistantLink").removeAttribute("aria-current");
 if(panel.open)panel.close();
 $("product").hidden=on;
 $("evaluation").hidden=!on;
 $("refresh").hidden=on||!!saved;
 const home=document.querySelector('[data-go="overview"]');
 home.removeAttribute("aria-current");
 $("evalLink").removeAttribute("aria-current");
 (on?$("evalLink"):home).setAttribute("aria-current","page");
 document.querySelector(".crumb strong").textContent=on?"AI evaluation":"Overview";
 document.title=(on?"AI evaluation":"Product intelligence")+" · ProductSignal";
 document.querySelector(".skip").textContent=on?"Skip to evaluation":"Skip to overview";
 window.scrollTo(0,0);
}
async function openEvaluation(){
 const token=++request;
 if($("assistant").hidden&&$("enterprise").hidden)returnDay=report?.as_of||requested();
 if(!saved&&returnDay)$("enterpriseLink").href="/enterprise?review="+encodeURIComponent(returnDay);
 if(!saved&&returnDay)$("assistantLink").href="/assistant?as_of="+encodeURIComponent(returnDay);
 activateEvaluation(true);
 $("store").textContent="Recorded results";
 $("scores").replaceChildren();
 $("options").replaceChildren();
 $("scopeInfo").replaceChildren("Loading the recorded evaluation…");
 $("task").textContent="";
 $("provenance").textContent="";
 $("benchNav").hidden=true;
 $("methodology").disabled=$("exportRun").disabled=true;
 packet=scores=null;
 try{
  const testing=evalState.task==="quality";
  let next=testing?qualityDemo:benchmark;
  if(!next){
   const res=await fetch(testing?"/api/evaluation/quality":"/api/evaluation",{cache:"no-store"});
   if(!res.ok)throw Error(res.status===403?"This evaluation requires the original PM account permissions.":"The evaluation report is unavailable.");
   next=await res.json();
  }
  if(token!==request)return;
  if(!saved){
   const destination=testing?"/evaluation/quality":"/evaluation";
   history.replaceState(null,"",destination+(returnDay?"?as_of="+encodeURIComponent(returnDay):""));
  }
  packet=next;
  scores=next.report;
  paintEvaluation();
  $("benchNav").hidden=false;
  $("methodology").disabled=$("exportRun").disabled=false;
 }catch(err){
  if(token!==request)return;
  $("scopeInfo").replaceChildren(err.message,button("traceLink",openEvaluation,"Try again"));
 }
}
const productViews=["overview","explore","accounts","pipeline","briefing","review","knowledge"];
async function leaveEvaluation(view="overview"){
 if(!saved){
  const url=new URL("/dashboard",location.origin);
  if(returnDay)url.searchParams.set("as_of",returnDay);
  if(view!=="overview")url.hash=view;
  location.assign(url);
  return;
 }
 activateEvaluation(false);
 await load(returnDay);
 if(report&&view!=="overview")go(view);
}
$("evalLink").onclick=e=>{
 if(saved||!$("evaluation").hidden){
  e.preventDefault();
  if($("evaluation").hidden)openEvaluation();
 }
};
document.querySelector(".brand").onclick=e=>{
 if($("product").hidden){e.preventDefault();leaveEvaluation()}
};
async function startWorkspace(){
 const view=location.hash.slice(1);
 if(document.body.dataset.start==="quality"||view==="quality"){
  evalState.task="quality";
  await openEvaluation();
 }else if(document.body.dataset.start==="scaled"||view==="discovery"){
  await openEnterprise(requested(),true);
 }else if(document.body.dataset.start==="enterprise"||view==="enterprise"){
  await openEnterprise(requested());
 }else if(document.body.dataset.start==="assistant"||view==="assistant"){
  await openAssistant(requested(),true);
 }else if(document.body.dataset.start==="evaluation"||view==="evaluation"){
  await openEvaluation();
 }else{
  await load(requested());
  if(report && view==="exports" && report.signals.some(s=>s.id==="workbooks"))go("signal","workbooks");
  else if(report && productViews.includes(view))go(view);
 }
}
window.addEventListener("pageshow",e=>{if(e.persisted&&!saved)startWorkspace()});
