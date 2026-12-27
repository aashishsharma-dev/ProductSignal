"use strict";
const scaledDemo = null;
const scMoney=c=>c>=100000000?"$"+(c/100000000).toLocaleString("en-US",{maximumFractionDigits:2})+"M":msAmount(c);
const scLabel=(label,value)=>el("div","scFact",el("small","",label),el("b","",value));
function scMetric(name,value,caption,symbol,tint,action){
 return button("metric",action,tile(symbol,tint),el("span","name",name),el("strong","",value),el("small","",caption));
}
function scSpark(s,max){
 const plot=el("span","scSpark");
 const label=s.weekly.map((n,i)=>dateText(cohort.weeks[i],false)+" · "+n).join("\n");
 plot.setAttribute("role","img");
 plot.setAttribute("aria-label","Mentions by week. "+label);
 plot.title=label;
 s.weekly.forEach(n=>{
  const bar=el("i","");
  bar.style.height=(n?Math.max(10,n/max*100):5)+"%";
  if(!n)bar.style.background="#dce6ea";
  plot.append(bar);
 });
 return plot;
}
function drawScale(a){
 const r=$("scaleBody"),tot=a.totals;
 const records=new Map(cohort.feedback.map(f=>[f.id,f]));
 const deals=new Map(cohort.deals.map(o=>[o.id,o]));
 const quote=e=>Array.from(records.get(e[0]).body).slice(e[1],e[1]+e[2]).join("");
 const from=e=>records.get(e[0]);
 const account=e=>msAccounts.get(from(e).account_id).name;
 const overlap=a.signals.reduce((n,s)=>n+s.open_cents,0);
 const price=c=>{const n=el("b","",scMoney(c));n.title=money(c);return n};
 const first=a.signals[0],live=a.live_ms!==undefined;
 const source=live?"Local MiniLM":"Recorded MiniLM";
 function how(){
  showDetail(source+" · "+dateText(msDay),"How discovery works",
   subtle("This run covers feedback the product manager can read through the selected Friday. The model compares language. A PM decides whether the pattern warrants action."),
   subhead("1 · Select customer evidence"),
   labelPair("Visible feedback",msNumber(a.processed)),labelPair("Eligible excerpts",a.eligible),
   subtle("Rules select up to one customer excerpt per record. Withdrawals, closed cases and unclear messages stay outside the groups. Reopened cases become eligible again."),
   subhead("2 · Compare meaning"),
   labelPair("Distinct wordings",a.wordings),labelPair("Sentence pairs",msNumber(a.pairs)),
   subtle("MiniLM represents each wording with 384 numbers. Cosine measures how similar two vectors are. Exact repeats share a vector. Each original record still counts once."),
   subhead("3 · Find recurring themes"),
   subtle("Start pairs at "+a.seed.toFixed(2)+" cosine. Merge larger groups at "+a.floor.toFixed(2)+" average similarity or higher. Explicit spreadsheet imports and exports stay apart. Require at least "+a.min_accounts+" accounts and two different wordings."),
   labelPair("Grouped mentions",tot.mentions),labelPair("Candidate signals",a.signals.length),
   subtle("Headings use simple rules after grouping. A high similarity can still hide different intents. Synthetic wording repeats. These candidates have no independent accuracy score."),
   button("outline",heldView,"Inspect exclusions",icon("right")));
 }
 function pipeline(){
  showDetail("Commercial context","Linked open pipeline",
   labelPair("Across all candidate rows",money(overlap)),labelPair("Repeated across rows",money(overlap-tot.open_cents)),
   labelPair("Distinct open pipeline",money(tot.open_cents)),
   subtle("Each open deal counts once in a signal and once in the overall total, even when several themes share that deal. Pipeline describes association. It cannot predict revenue or explain a loss."),
   labelPair("Open opportunities",tot.open_deals),labelPair("Closed lost · separate",money(tot.lost_cents)),
   subhead("Deals shared by multiple candidates"));
  for(const d of cohort.deals){
   if(d.stage!=="open")continue;
   const list=a.signals.filter(s=>s.evidence.some(e=>from(e).opportunity_id===d.id));
   if(list.length<2)continue;
   detail.append(el("div","box",labelPair(d.id,money(d.cents)),el("strong","",msAccounts.get(d.account_id).name),
    subtle(list.map(s=>s.title).join(" · "))));
  }
 }
 function heldView(){
  showDetail("Coverage · "+dateText(msDay),"Outside the candidates",
   subtle((a.eligible-tot.mentions)+" eligible records had too little variety or account coverage. "+(a.processed-a.eligible)+" were set aside by the selection rules. Check for missed signals here."));
  for(const h of [...a.held].sort((x,y)=>y.ids.length-x.ids.length)){
   detail.append(button("scReason",()=>listView(null,h),el("span","",h.reason),el("b","",h.ids.length),icon("right")));
  }
  detail.append(button("outline",how,"How discovery works"));
 }
 function overview(){
  showDetail("Signal coverage","Accounts with grouped feedback",
   subtle(tot.accounts+" of "+cohort.accounts.length+" visible accounts contribute evidence. Each customer counts once across the entire view."));
  for(const acct of cohort.accounts){
   const matches=a.signals.filter(s=>s.evidence.some(e=>from(e).account_id===acct.account_id));
   if(!matches.length)continue;
   detail.append(el("div","box",button("traceLink",()=>accountView(acct.account_id),acct.name,icon("right")),
    subtle(matches.map(s=>s.title).join(" · "))));
  }
 }
 function listView(s,h,term="",mode="all"){
  const entries=s?s.evidence:h.ids.map(id=>[id]);
  showDetail("Source evidence · "+dateText(msDay),s?s.title:h.reason);
  if(s){
   detail.append(el("div","scFacts",scLabel("Accounts",s.accounts),scLabel("Mentions",s.mentions),scLabel("Wordings",s.wordings)),
    labelPair("Open pipeline · "+s.open_deals+" deals",money(s.open_cents)),
    labelPair("Closed lost · "+s.lost_deals+" deals",money(s.lost_cents)));
   const method=el("details","",el("summary","","How close are these statements?"));
   method.append(subtle("The most representative wording has the highest average cosine to other wordings in this group. Each match below is compared to that wording. Similarity is not a probability."),
    el("blockquote","",quote(entries.find(e=>e[0]===s.representative))),
    labelPair("Mean across all pairs",s.mean.toFixed(3)),labelPair("Lowest pair",s.weakest.toFixed(3)),
    subtle("A group can contain weak pairs because merges use an average. Check ambiguous matches before acting."));
   detail.append(method);
   const trend=el("details","",el("summary","","Mentions by week"));
   s.weekly.forEach((count,i)=>trend.append(labelPair("Through "+dateText(cohort.weeks[i],false),count)));
   detail.append(trend,subtle("Weeks show the dates of records in this group at the selected cutoff."));
  }else detail.append(button("traceLink",heldView,icon("back"),"All exclusions"));
  const filter=el("input","");
  filter.type="search";filter.placeholder="Account, quote, record or deal ID";filter.value=term;
  filter.setAttribute("aria-label","Search evidence");
  const hits=el("div","scHits"),count=el("small","scCount");
  const match=el("div","scMatch");
  match.setAttribute("role","group");
  match.setAttribute("aria-label","Search mode");
  for(const [key,name] of [["all","All fields"],["with","Quote includes"],["without","Quote excludes"]]){
   const option=button("",()=>{mode=key;refresh()},name);
   option.dataset.mode=key;
   match.append(option);
  }
  function refresh(){
   for(const option of match.children)option.setAttribute("aria-pressed",String(mode===option.dataset.mode));
   filter.placeholder=mode==="all"?"Account, quote, record or deal ID":"Enter a word or phrase";
   const q=filter.value.trim().toLowerCase();
   const list=entries.filter(e=>{
    if(!q)return true;
    const text=s?quote(e):from(e).body;
    if(mode!=="all")return text.toLowerCase().includes(q)===(mode==="with");
    return [account(e),from(e).account_id,from(e).opportunity_id,text,e[0],msChannels[from(e).source][0]].join(" ").toLowerCase().includes(q);
   });
   hits.replaceChildren();
   const open=new Set(list.map(e=>from(e).opportunity_id).filter(id=>deals.get(id)?.stage==="open"));
   const amount=Array.from(open).reduce((v,id)=>v+deals.get(id).cents,0);
   count.textContent=quantity(list.length,"record")+" · "+quantity(open.size,"open deal")+" · "+money(amount)+" linked";
   for(const e of list){
    const f=from(e),d=deals.get(f.opportunity_id),ch=msChannels[f.source];
    const box=el("div","box",el("div","row",dot(ch[1]),el("strong","",account(e))),
     el("small","",e[0]+" · "+ch[0]+" · "+dateText(f.occurred,false)),
     el("blockquote","",s?quote(e):f.body));
    if(s)box.append(el("small","",e[3]+" · "+(s.representative===e[0]?"Representative excerpt":"Cosine "+e[4].toFixed(3))));
    box.append(el("small","",d?d.id+" · "+msStage[d.stage]+" · "+money(d.cents):"No opportunity link"),
     button("traceLink",()=>{
      accountView(f.account_id,e[0]);
      detail.prepend(button("traceLink",()=>listView(s,h,filter.value,mode),icon("back"),"Back to evidence"));
     },"Account history",icon("right")));
    hits.append(box);
   }
  }
  filter.oninput=refresh;
  detail.append(el("label","control scFind",icon("search"),filter),match,count,hits);
  refresh();
 }
 const metrics=el("section","labTiles scTiles",
  scMetric("Records analyzed",msNumber(a.processed),msNumber(a.eligible)+" eligible excerpts","message","blue",how),
  scMetric("Candidate signals",a.signals.length,tot.mentions+" grouped mentions","spark","teal",how),
  scMetric("Accounts in groups",tot.accounts,"of "+cohort.accounts.length+" visible accounts","people","purple",overview),
  scMetric("Linked pipeline",scMoney(tot.open_cents),tot.open_deals+" unique open deals","layers","gold",pipeline));
 const table=el("section","panel scTable"),preview=el("section","panel scPreview");
 const sort=el("select","");
 sort.setAttribute("aria-label","Rank candidates by");
 for(const [key,label] of [["accounts","Most accounts"],["first_this_week","New accounts"],["mentions","Most mentions"],["open_cents","Linked pipeline"]])sort.add(new Option(label,key));
 const rank=el("div","scRank");
 table.append(el("div","heading row",subhead("Recurring needs"),el("label","control",icon("filter"),sort,icon("down"))),
  el("div","scGrid scHead",el("span","","Candidate"),el("span","","Accounts"),el("span","","Weekly mentions"),el("span","","Pipeline")),rank);
 const max=Math.max(1,...a.signals.flatMap(s=>s.weekly));
 function select(s,b){
  for(const row of rank.children)row.setAttribute("aria-pressed",row===b?"true":"false");
  const rep=s.evidence.find(e=>e[0]===s.representative);
  const alt=s.evidence.filter(e=>from(e).account_id!==from(rep).account_id&&quote(e)!==quote(rep)).sort((x,y)=>
    Number(from(x).source===from(rep).source)-Number(from(y).source===from(rep).source)||y[4]-x[4])[0];
  preview.replaceChildren(el("div","row scEyebrow",icon("spark"),"Evidence spotlight"),subhead(s.title),
   el("p","scSummary",quantity(s.first_this_week,"account")+" first mentioned this theme this week."),
   el("div","scFacts",scLabel("Records",s.mentions),scLabel("Wordings",s.wordings),scLabel("Sources",s.channels)));
  for(const e of [rep,alt].filter(Boolean)){
   const f=from(e),ch=msChannels[f.source];
   preview.append(button("scQuote",()=>listView(s,null,e[0]),
    el("span","row",dot(ch[1]),ch[0]," · "+dateText(f.occurred,false)),
    el("span","scWords","“"+quote(e)+"”"),el("strong","",account(e),icon("right"))));
  }
  preview.append(button("solid",()=>listView(s),"View all "+s.mentions+" records",icon("right")));
 }
 function order(){
  rank.replaceChildren();
  const sorted=[...a.signals].sort((x,y)=>y[sort.value]-x[sort.value]);
  for(const s of sorted){
   const b=button("scGrid scRow",()=>{
    const active=b.getAttribute("aria-pressed")==="true";
    select(s,b);
    if(active||matchMedia("(max-width:1080px)").matches)listView(s);
   },
    el("span","scName",el("b","",s.title),el("small","",s.mentions+" mentions · "+s.channels+" sources")),
    el("span","scAccounts",el("b","",s.accounts),el("small","","+"+s.first_this_week+" new")),
    scSpark(s,max),el("span","scPrice",price(s.open_cents),icon("right")));
   b.title="Inspect "+s.title+" · "+money(s.open_cents)+" in linked open pipeline";
   rank.append(b);
  }
  if(sorted.length)select(sorted[0],rank.firstChild);
 }
 sort.onchange=order;
 order();
 const tools=el("div","scTools row",el("span","row",icon("spark"),live?"MiniLM · "+msNumber(a.live_ms)+" ms":"MiniLM · Recorded similarities"),
  button("traceLink",how,"How it works",icon("info")),button("traceLink",heldView,"Outside groups ("+(a.processed-tot.mentions)+")",icon("right")));
 tools.insertBefore(button("traceLink",()=>{
  evalState.task="quality";evalState.qset="audit";evalState.qmethod="standard";openEvaluation();
 },"Signal quality",icon("chart")),tools.lastChild);
 if(!saved)tools.insertBefore(button("traceLink",()=>openEnterprise(msDay,true,!live),live?"Use replay":"Run MiniLM",icon("refresh")),tools.lastChild);
 if(live){
  const match=a.matches_replay===null?"No matching replay available":a.matches_replay?"Same groups as replay":"Groups differ from replay";
  tools.firstChild.append(" · "+match);
 }
 r.replaceChildren(metrics,tools,first?el("div","scLayout",table,preview):el("div","panel noCases","No recurring themes in this period."),
  el("footer","","Candidates for PM review · New accounts are first mentions within the current group. Shared deals count once in the total. Linked pipeline is not a revenue forecast."));
}
startWorkspace();
