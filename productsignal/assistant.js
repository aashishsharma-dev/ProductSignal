"use strict";
const guidedChats = null;
let chatMenu, chatFocus, chatBusy=false;
const thread=$("thread"), input=$("ask");
const sourceTypes={
 sales_call:["Sales call","message","teal"],support:["Support case","message","blue"],
 portal:["Feedback portal","message","purple"],success:["Customer success","people","gold"],
 email:["Email","message","blue"],salesforce:["Salesforce","layers","gold"],
 document:["Product document","book","purple"],review:["PM review","check","blue"],crm:["Opportunity","dollar","gold"]
};
function chatHelp(){
 showDetail("Product assistant","How answers work",
  subhead("1. Identify the question"),
  subtle(saved?"This file replays a set of guided questions. Use Questions to see what is available. No model runs in this file.":
   "Rules identify familiar questions. For some rephrased follow-ups, local MiniLM can match the question to an example. An unclear request may need clarification."),
  subhead("2. Check the evidence"),
  subtle("Each answer uses the selected PM review. Select a number for the exact excerpt, decision or calculation. An approved document is required for a product claim."),
  subhead("3. Draft a question"),
  subtle(saved?"A buyer question can show a previously validated local Qwen draft.":
   "Asking for a buyer question can run Qwen on this computer. Only selected excerpts from an eligible signal are passed to the model. Invalid drafts fall back to a labeled recording or review."),
  subhead("4. Keep control"),
  subtle("The latest topic helps resolve “it”. New chat, changing the date or leaving this page clears the conversation. No decisions are saved. Use synthetic examples only."));
}
function sourceView(item,n){
 const [label,name,color]=sourceTypes[item.kind];
 const badge=el("div","row",tile(name,color),el("strong","",label),el("span","muted",dateText(item.date)));
 showDetail("Evidence "+n+"  /  "+dateText(chatMenu.as_of),item.title,badge,
  el("blockquote","sourceQuote",item.text),el("strong","sourceRef",item.ref),
  el("p","muted",item.meta),el("small","",item.kind==="document"?"Date shown is the effective date.":"From the selected weekly review."));
}
function sourceCard(item,n){
 const [label,name,color]=sourceTypes[item.kind];
 const head=el("div","row",tile(name,color),el("strong","",label),el("span","muted",dateText(item.date,false)));
 const caption=el("div","row cardRef",el("b","ref",String(n)),el("span","",item.ref),icon("diagonal"));
 return button("sourceCard",()=>sourceView(item,n),head,el("b","",item.title),
  el("p","",channels[item.kind]?"“"+item.text+"”":item.text),caption);
}
function updateSources(rows){
 $("sourceCount").textContent=quantity(rows.length,"source");
 const list=$("sourceList");
 list.replaceChildren(...rows.map((item,i)=>sourceCard(item,i+1)));
 if(!rows.length)list.append(el("div","emptySources",tile("book","teal"),el("strong","","Follow the evidence"),
  el("p","","Cited records from the latest answer will appear here.")));
 list.scrollTop=0;
}
function choosePrompt(prompt){
 if(panel.open)panel.close();
 sendQuestion(prompt);
}
const promptButton=text=>button("question",()=>choosePrompt(text),text);
function suggestionsDialog(){
 if(!chatMenu||chatBusy)return;
 const blocks=[subhead("Weekly review"),...chatMenu.questions.slice(0,4).map(promptButton)];
 if(chatMenu.questions.length>4)blocks.push(subhead("Signals"),...chatMenu.questions.slice(4).map(promptButton));
 if(chatMenu.accounts.length)blocks.push(subhead("Customer feedback"),
   ...chatMenu.accounts.map(name=>promptButton("What did "+name+" say?")));
 showDetail("Suggested questions  /  "+dateText(chatMenu.as_of),"Ask ProductSignal",...blocks);
}
function controls(busy){
 chatBusy=busy;
 input.disabled=$("prompts").disabled=busy||!chatMenu;
 $("send").disabled=input.disabled||!input.value.trim();
 $("newChat").disabled=!chatMenu;
 $("chatWeek").disabled=!chatMenu;
}
function stopChat(){
 chatMenu=chatFocus=null;
 input.value="";
 input.style.height="";
 thread.replaceChildren();
 $("follow").replaceChildren();
 $("focusTopic").hidden=true;
 updateSources([]);
 controls(false);
}
function userBubble(question,example){
 const bubble=el("div","chatUser",el("div","",question));
 if(example)bubble.prepend(el("span","","Example question"));
 thread.append(bubble);
 return bubble;
}
function answerBubble(result){
 const header=el("div","answerMeta",el("strong","","ProductSignal"));
 if(result.subject)header.append(el("span","",result.subject));
 if(result.via!=="Rules")header.append(el("small","",result.via));
 const body=el("div","answerBody",header,el("h2","",result.title));
 for(const section of result.sections){
  const p=el("p","",section.text);
  for(const id of section.refs){
   const item=result.sources[id-1];
   const cite=button("ref",()=>sourceView(item,id),String(id));
   cite.title="Source "+id+" · "+item.title;
   cite.setAttribute("aria-label",cite.title);
   p.append(" ",cite);
  }
  const block=el("div","chatSection");
  if(section.label)block.append(el("strong","",section.label));
  block.append(p);
  body.append(block);
 }
 thread.append(el("article","reply",tile("spark","teal"),body));
 chatFocus=result.focus;
 $("focusTopic").hidden=!result.subject;
 $("focusTopic").textContent=result.subject?"Topic · "+result.subject:"";
 $("follow").replaceChildren(...result.follow.map(promptButton));
 updateSources(result.sources);
}
function offlineTurn(question){
 const lib=guidedChats[returnDay];
 const key=(question.toLowerCase().match(/[a-z0-9]+/g)||[]).join(" ");
 const code=lib.follow[chatFocus]?.[key]??lib.standalone[key];
 if(Object.hasOwn(lib.answers,code))return lib.answers[code];
 return {title:"Choose a guided question",via:"Offline demo",sections:[{label:"",
  text:"The downloadable version covers the questions in the menu. Open the local app for free-form phrasing.",refs:[]}],
  sources:[],follow:chatMenu.questions.slice(0,3)};
}
function chatError(day,message){
 if(panel.open)panel.close();
 stopChat();
 thread.append(el("div","chatError",el("p","",message),button("outline",()=>openAssistant(day),"Reload review")));
}
async function sendQuestion(question){
 question=question.trim();
 if(!question||chatBusy||!chatMenu)return;
 const token=++request;
 controls(true);
 input.value="";
 input.style.height="";
 $("follow").replaceChildren();
 const start=userBubble(question,false);
 const pending=el("div","row pending",tile("spark","teal"),"Checking the review and its sources…");
 thread.append(pending);
 thread.scrollTop=thread.scrollHeight;
 const timer=setTimeout(()=>{pending.lastChild.textContent="Still working locally. You can start a new chat."},2800);
 try{
  let result;
  if(saved)result=offlineTurn(question);
  else{
   const res=await fetch("/api/assistant",{method:"POST",cache:"no-store",
    headers:{"Content-Type":"application/json","X-ProductSignal-Assistant":"1"},
    body:JSON.stringify({as_of:returnDay,version:chatMenu.version,focus:chatFocus,question,live:true})});
   if(token!==request)return;
   if(res.status===409){chatError(returnDay,"The review changed. This chat was cleared to protect the current scope.");return}
   if(res.status===422){
    pending.textContent="Please ask a question between 2 and 280 printable characters.";
    return;
   }
   if(!res.ok)throw Error();
   result=await res.json();
  }
  if(token!==request)return;
  pending.remove();
  answerBubble(result);
  thread.scrollTop=start.offsetTop-16;
 }catch{
  if(token===request)chatError(returnDay,"The review is unavailable. Please reload to check access.");
 }finally{
  clearTimeout(timer);
  if(token===request){
   controls(false);
   if(innerWidth>755)input.focus({preventScroll:true});
  }
 }
}
function welcome(){
 const welcome=el("div","welcome",tile("spark","teal"),el("h2","","Where should we start?"),
   el("p","","Pick a question or explore a customer in the Questions menu."));
 for(const prompt of chatMenu.questions.slice(0,4)){
  welcome.append(button("starter",()=>choosePrompt(prompt),prompt,icon("diagonal")));
 }
 thread.append(welcome);
}
async function openAssistant(day,example=false){
 closeEnterprise();
 const token=++request;
 if(panel.open)panel.close();
 stopChat();
 report=null;
 $("assistant").hidden=false;
 $("product").hidden=$("evaluation").hidden=$("refresh").hidden=true;
 document.querySelectorAll("#rail [aria-current]").forEach(n=>n.removeAttribute("aria-current"));
 $("assistantLink").setAttribute("aria-current","page");
 document.querySelector(".crumb strong").textContent="Product assistant";
 document.querySelector(".skip").textContent="Skip to assistant";
 document.title="Product assistant · ProductSignal";
 $("chatIntro").textContent="Ask about customer requests, product guidance and linked deals.";
 $("chatMode").textContent=saved?"Guided demo · Offline":"Read-only · Local";
 thread.textContent="Loading the weekly review…";
 window.scrollTo(0,0);
 try{
  let data;
  if(saved)data=guidedChats[day||Object.keys(guidedChats).sort().at(-1)].menu;
  else{
   const res=await fetch("/api/assistant"+(day?"?as_of="+encodeURIComponent(day):""),{cache:"no-store"});
   if(!res.ok)throw Error();
   data=await res.json();
  }
  if(token!==request)return;
  chatMenu=data;
  returnDay=data.as_of;
  $("chatWeek").replaceChildren(...data.weeks.map(d=>new Option(dateText(d),d)));
  $("chatWeek").value=returnDay;
  $("store").textContent=saved?"Read-only demo":data.storage+" · pm-1";
  if(!saved){
   history.replaceState(null,"","/assistant?as_of="+returnDay);
   $("enterpriseLink").href="/enterprise?review="+returnDay;
   $("evalLink").href="/evaluation?as_of="+returnDay;
   $("assistantLink").href="/assistant?as_of="+returnDay;
  }
  thread.replaceChildren();
  if(example){
   userBubble(data.example,true);
   answerBubble(data.answer);
  }else welcome();
  thread.scrollTop=0;
  controls(false);
 }catch{
  if(token===request)chatError(null,"Choose a valid review date and check PM access.");
 }
}
$("assistantLink").onclick=e=>{
 if(saved||!$("assistant").hidden){
  e.preventDefault();
  if($("assistant").hidden)openAssistant(!$("product").hidden?report?.as_of:returnDay,true);
 }
};
$("newChat").onclick=()=>openAssistant(returnDay);
$("chatWeek").onchange=e=>openAssistant(e.target.value);
$("chatHelp").onclick=chatHelp;
$("prompts").onclick=suggestionsDialog;
$("composer").onsubmit=e=>{e.preventDefault();sendQuestion(input.value)};
input.oninput=()=>{
 input.style.height="";
 input.style.height=Math.min(input.scrollHeight,86)+"px";
 $("send").disabled=chatBusy||!input.value.trim();
};
input.onkeydown=e=>{
 if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();sendQuestion(input.value)}
};
