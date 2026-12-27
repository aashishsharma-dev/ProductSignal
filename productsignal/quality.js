"use strict";
const qualityDemo = null;
const qMethods=["keywords","standard","strict"];
function qualityMethod(){
 const set=scores.sets[evalState.qset], g=set.results[evalState.qmethod], p=g.pairs;
 showDetail("Discovery benchmark · Method","What counts as a match?",
  subtle("Two records should be together when they describe the same primary customer need at different accounts. Read the whole message when checking the reference. Two unrelated or out-of-scope records never count as a positive pair."),
  subhead("Two synthetic datasets"),
  subtle("The March audit uses familiar, repetitive language and template-based labels. The challenge contains 120 new statements, six channels, 12 needs and 24 negative examples. One author wrote and labeled them after the policies were defined. Labels are withheld from grouping."),
  subhead("Score the selected method"),
  labelPair("Right connections",msNumber(p.tp)),labelPair("Wrong connections",msNumber(p.fp)),
  labelPair("Missed · split between groups",msNumber(p.split)),labelPair("Missed · one or both outside groups",msNumber(p.omitted)),
  subtle("Precision is the fraction of proposed connections that were correct. Recall is the fraction of expected connections recovered. F1 combines them using their harmonic mean. Unrelated records kept apart cannot inflate these scores."),
  subhead("Account attribution"),
  subtle("Match candidates one-to-one to reference needs to maximize distinct accounts with direct supporting records. Extra groups and missed accounts count against F1. A customer can have several needs."),
  labelPair("Credited account and need combinations",g.accounts.tp),
  labelPair("Extra assignments",g.accounts.fp),labelPair("Missing assignments",g.accounts.fn),
  subhead("Shared constraints"),
  subtle("Every method applies the same excerpt rules, three-account minimum and two-wording minimum. Keywords use a fixed dictionary. MiniLM starts pairs at 0.40 and merges at 0.36 average similarity. The strict version requires 0.45 for both."),
  subhead("Timing and limits"),
  subtle("Median of five local CPU runs after warm-up, including selection and grouping. MiniLM timings include encoding. Data loading and grading are excluded. Synthetic scores are sensitive to wording and the chosen definitions."));
}
function qualityPage(){
 const audit=evalState.qset==="audit", policy=evalState.qmethod, d=scores.sets[evalState.qset];
 const methods=scores.methods, labels=scores.rubric.topics, rows=d.records, keys=Object.keys(rows);
 const g=d.results[policy], p=g.pairs, acc=g.accounts;
 const maps={};
 for(const m of qMethods){
  const index=new Map();
  d.results[m].candidates.forEach((c,i)=>c.members.forEach(k=>index.set(k,i)));
  maps[m]=index;
 }
 const group=(k,m=policy)=>d.results[m].candidates[maps[m].get(k)];
 const linked=(a,b,m=policy)=>maps[m].has(a)&&maps[m].get(a)===maps[m].get(b);
 const expected=(a,b)=>rows[a].gold!=="none"&&rows[a].gold===rows[b].gold;
 const correct=(a,b,m)=>linked(a,b,m)===expected(a,b);
 const pct=(x,y)=>percent(y?x/y:null);
 const total=msNumber(p.tp+p.fn);
 const count=msNumber;
 const textFor=id=>rows[id].body;
 const boxFor=id=>{
  const r=rows[id], c=group(id);
  const b=el("div","box qEvidence",el("div","row",chip(id,"blue"),el("strong","",r.account)),
    el("small","",msChannels[r.source][0]+(r.deal?" · "+r.deal:"")),
    el("blockquote","",textFor(id)),labelPair("Reference",labels[r.gold]),
    labelPair("Candidate",c?.title||"Outside groups"));
  if(r.excerpt&&r.excerpt!==r.body)b.append(el("small","","Selected excerpt · "+r.excerpt));
  b.append(el("small","","Selection · "+r.selection));
  return b;
 };
 function comparePair(a,b){
  const want=expected(a,b);
  showDetail("Inspect a connection · "+methods[policy],want?"Same underlying need":"Keep these separate",
   subtle(want?"The reference links both records to "+labels[rows[a].gold].toLowerCase()+".":"The reference does not link these records. A resolved or withdrawn request falls outside the active needs."),
   ...qMethods.map(m=>labelPair(methods[m],chip(linked(a,b,m)?"Grouped":"Apart",correct(a,b,m)?"teal":"red"))),
   boxFor(a),boxFor(b));
 }
 function evidence(titleText,list,summary){
  showDetail("Record audit · "+methods[policy],titleText,subtle(summary));
  const field=el("input");
  field.type="search";field.placeholder="Record, account ID or wording";
  field.setAttribute("aria-label","Filter benchmark evidence");
  const amount=el("small"),results=el("div");
  detail.append(el("label","control scFind",icon("search"),field),amount,results);
  field.oninput=()=>{
   const filter=field.value.toLowerCase();
   const matches=list.filter(k=>[k,rows[k].account,textFor(k)].join(" ").toLowerCase().includes(filter));
   amount.textContent=quantity(matches.length,"record");
   results.replaceChildren(...matches.map(boxFor));
  };
  field.oninput();
 }
 function inspectTopic(t){
  const list=keys.filter(k=>rows[k].gold===t.topic);
  evidence(labels[t.topic],list,t.fragments+" groups contain part of this need. "+t.unassigned+" of "+t.records+
   " records were left outside. The best one-to-one assignment credits "+t.credited+" of "+t.accounts+" accounts."+
   (audit?" Reference evidence links to "+money(t.cents)+" across "+t.deals+" unique open deals.":""));
 }
 function inspectGroup(c){
  const mix=Object.entries(c.mix).map(([k,n])=>labels[k]+" ("+n+")").join(" · ");
  evidence(c.title,c.members,mix+". "+(c.matched?"Credited to "+labels[c.matched]+".":"No unique reference match. Another group may already represent this need.")+
    (audit?" Linked open pipeline is "+money(c.cents)+" across "+c.deals+" deals.":""));
 }
 context(audit?"March 26 audit":"New wording",count(keys.length)+" records · "+d.accounts+" accounts · "+total+" related pairs");
 choices("qset","Evaluation dataset",{challenge:"New wording",audit:"March 26 audit"});
 choices("qmethod","Discovery method",Object.fromEntries(qMethods.map(k=>[k,methods[k]])));
 tiles(["Pair precision",percent(p.precision),count(p.fp)+" incorrect links","check"],
       ["Pair recall",percent(p.recall),count(p.fn)+" missed links","search"],
       ["Account F1",percent(acc.f1),ratio(acc.tp,acc.tp+acc.fn)+" needs credited","people"],
       ["Records grouped",ratio(g.grouped,count(keys.length)),quantity(g.candidates.length,"candidate group"),"layers"]);
 $("scores").firstChild.classList.add("qTiles");
 const chart=el("div","qChart");
 for(const m of qMethods){
  const val=d.results[m].pairs.f1;
  const line=chartLine(methods[m],val,1,percent(val),m===policy?"tealBar":"blueBar");
  const btn=button("qBar",()=>changeOption("qmethod",m),line);
  btn.setAttribute("aria-pressed",String(m===policy));
  chart.append(btn);
 }
 const main=section(subhead("How well did each method group feedback?"),subtle("Pair F1 balances correct connections and missed ones."),chart,
  el("div","qTime row",icon("clock"),methods[policy]+" · "+d.timing[policy].ms.toFixed(1)+" ms median"),
  button("traceLink",qualityMethod,"How scoring works",icon("right")));
 const [a,b]=audit?["QBR-0001","FR-0005"]:policy==="standard"?["V027","V062"]:["V002","V004"];
 const flag=correct(a,b,policy)?"Correct link":expected(a,b)?"Missed link":"False merge";
 const spotlight=section(el("div","row spotHeading",subhead("Check the evidence"),chip(flag,correct(a,b,policy)?"teal":"red")),
  ...[a,b].map(k=>el("div","qExample",el("small","",k+" · "+labels[rows[k].gold]),el("p","","“"+textFor(k)+"”"))),
  button("traceLink",()=>comparePair(a,b),"Compare this pair",icon("right")));
 const split=splitPanels(main,spotlight);
 split.classList.add("qSplit");
 $("scores").append(split);
 const tabList=el("div","qTabs"),body=el("div","qBody");
 const panelEl=el("section","panel qAudit",tabList,body);
 const tabs={topics:"Customer needs",groups:"Candidate groups",errors:"Pair explorer",risk:"PM impact"};
 function showTab(key){
  for(const b of tabList.children)b.setAttribute("aria-pressed",String(b.dataset.view===key));
  body.replaceChildren();
  if(key==="topics"){
   body.append(subtle("Select a reference need to see all its records, including misses. Account credit uses one matching group per need."),
    labTable(["Reference need","Accounts credited","Pairs found","Groups","Left out"],g.topics.map(t=>[
     button("traceLink",()=>inspectTopic(t),labels[t.topic],icon("right")),ratio(t.credited,t.accounts),
     pct(t.recovered,t.pairs),t.fragments,quantity(t.unassigned,"record")]),"qTable"));
  }else if(key==="groups"){
   body.append(subtle("A clean group can still cover only part of a need. Inspect its reference labels and check for duplicate groups."),
    labTable(["Discovered candidate","Accounts","Records","Wrong links","Matched need"],g.candidates.map(c=>[
     button("traceLink",()=>inspectGroup(c),c.title,icon("right")),c.accounts,c.members.length,c.wrong_pairs,
     c.matched?labels[c.matched]:"Unmatched"]),"qTable"));
  }else if(key==="errors"){
   pairExplorer();
  }else{
   const risk=keys.filter(k=>group(k)&&!scores.rubric.investigate.includes(rows[k].gold));
   const excluded=keys.filter(k=>!group(k)&&rows[k].gold!=="none");
   const negative=keys.filter(k=>group(k)&&rows[k].gold==="none");
   body.append(subhead("Should every match enter product discovery?"),
    subtle("This is a hypothetical routing test. Pricing, permissions, training, retention, incidents and inactive messages call for a different first review. None of these groups establishes an unsupported capability."),
    button("scReason",()=>evidence("Other first responses",risk,"Review these before promoting feedback to a feature backlog."),"Records needing other triage",el("b","",risk.length+" / "+g.grouped),icon("right")),
    button("scReason",()=>evidence("Outside recurring needs",negative,"A reference exclusion entered a candidate group."),"Reference negatives inside groups",el("b","",negative.length),icon("right")),
    button("scReason",()=>evidence("Left outside groups",excluded,"A reference need was missed during selection or grouping."),"Relevant records left out",el("b","",excluded.length),icon("right")));
   if(audit)body.append(labelPair("Reference · "+g.reference_pipeline.deals+" open deals",money(g.reference_pipeline.cents)),
     labelPair("Grouped · "+g.pipeline.deals+" open deals",money(g.pipeline.cents)),
     subtle("Count each open opportunity once across all included records. These figures describe associated pipeline. A difference in coverage is not lost revenue."));
   else body.append(subtle("The new examples have no deal links. Select the March 26 audit to reconcile pipeline."));
  }
 }
 function pairExplorer(){
  const types={wrong:"Incorrect links",split:"Split across groups",outside:"At least one outside",hit:"Correct links"};
  const pairs={wrong:[],split:[],outside:[],hit:[]};
  keys.forEach((a,i)=>{
   for(let j=i+1;j<keys.length;j++){
    const b=keys[j];
    if(rows[a].account===rows[b].account)continue;
    if(linked(a,b))pairs[expected(a,b)?"hit":"wrong"].push([a,b]);
    else if(expected(a,b))pairs[group(a)&&group(b)?"split":"outside"].push([a,b]);
   }
  });
  let kind=Object.keys(types).find(k=>pairs[k].length)||"wrong",page=0;
  const list=el("div"),pager=el("div","qPager row");
  function draw(){
   const all=pairs[kind],n=page*6;
   list.replaceChildren();
   for(const [a,b] of all.slice(n,n+6))list.append(button("qPair",()=>comparePair(a,b),
     ...[a,b].map(k=>el("span","",el("small","",k+" · "+labels[rows[k].gold]),textFor(k))),icon("right")));
   if(!all.length)list.append(subtle("No pairs in this category for this run."));
   const prev=button("outline",()=>{page--;draw()},"Previous"),next=button("outline",()=>{page++;draw()},"Next");
   prev.disabled=!page;next.disabled=n+6>=all.length;
   pager.replaceChildren(prev,el("span","meta",all.length?(n+1)+"–"+Math.min(all.length,n+6)+" of "+count(all.length):"0 pairs"),next);
  }
  const selector=selectControl("Pair outcome",Object.fromEntries(Object.entries(types).map(([k,v])=>[k,v+" ("+count(pairs[k].length)+")"])),kind,k=>{kind=k;page=0;draw()});
  body.append(selector,subtle("Every pair comes from different accounts. Select one to compare all three methods."),list,pager);
  draw();
 }
 for(const [key,label] of Object.entries(tabs)){
  const b=button("",()=>showTab(key),label);b.dataset.view=key;tabList.append(b);
 }
 showTab("topics");
 $("scores").append(panelEl);
}
