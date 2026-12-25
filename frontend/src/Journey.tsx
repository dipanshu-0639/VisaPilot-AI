import {useState,useRef} from "react"
import {ArrowLeft,ArrowRight,Save,Trash2,FileText,ExternalLink} from "lucide-react"
import {guides,duration} from "./guideData"
import "./journey.css"

type Trip={id:string;destination:string;arrival:string|null;departure:string|null}
type Report={preparedness_points?:number;source_mode?:string;recommendations?:string[];created_at:string}
const steps=["Trip","Travellers","Profile","Funding","Passport","Documents","Verify","Review"]
const profiles=["Employed","Student","Self-employed","Dependent"]
const funding=["Self-funded","Family support","Employer support","Other sponsor"]
const balances=["Still planning","Partly covered","Budget covered"]
const ages=["Adult","Minor"]
const notes=[
 "Check whether your agent needs leave approval or employment evidence.",
 "Check whether your agent needs proof of enrolment. This guide covers holidays only.",
 "Check whether business registration or income evidence is needed.",
 "Confirm what relationship and support records are needed."
]
type Plan={step:number;count:number;age:string;profile:string;payer:string;budget:string;ticks:string[]}
const initial=(profile:string):Plan=>({step:1,count:1,age:ages[0],profile:profiles.includes(profile)?profile:"",payer:"",budget:"",ticks:[]})
export function estimate(name:string,n:number,days:number){
  if(!(days>=1))return "Check trip dates"
  const money=(v:number)=>"₹"+(v*n).toLocaleString("en-IN")
  switch(name){
    case "Japan":return money(500)+" + VFS charges"
    case "Singapore":return money(3400)+" including agent fees"
    case "Thailand":return days<=30?"No visa fee if exempt":"Check a longer-stay route"
    case "UAE":return days<=60?"AED "+n*(days<=30?210:315)+" incl. VAT, before extras":"Check a longer-stay route"
    default:return "Confirm with the authority"
  }
}
export function tasks(name:string,p:Plan){
 const list=[...(guides[name]?.docs||[])]
 if(name==="Japan")list.push(...(["Student","Dependent"].includes(p.profile)?
   ["Parent or spouse consent","Their latest tax return or alternative bank statements"]:
   ["Latest income tax return or alternative bank statements"]))
 if(p.profile)list.push(notes[profiles.indexOf(p.profile)])
 if(p.age==="Minor")list.push("Confirm guardian consent and age-specific requirements with the authority.")
 if(p.payer)list.push(p.payer===funding[0]?"Check your own proof of funds.":"Confirm acceptable funding proof for "+p.payer.toLowerCase()+".")
 if(p.budget!==balances[2])list.push("Review the remaining travel budget.")
 return list
}
export function restore(raw:string|null,profile:string):Plan{
 const base=initial(profile)
 try{
  const p=JSON.parse(raw||"null")
  if(!p||!Number.isInteger(p.step)||p.step<1||p.step>8||!Number.isInteger(p.count)||p.count<1||p.count>10||
     !ages.includes(p.age)||![...profiles,""].includes(p.profile)||![...funding,""].includes(p.payer)||
     ![...balances,""].includes(p.budget)||!Array.isArray(p.ticks))return base
  return {step:p.step,count:p.count,age:p.age,profile:p.profile,payer:p.payer,budget:p.budget,ticks:p.ticks.filter((t:unknown)=>typeof t==="string").slice(0,30)}
 }catch{return base}
}
export function useJourney(trip:Trip,profile:string,started=false){
 const key="vp:journey:1:"+trip.id
 const [plan,set]=useState(()=>{
   const base={...initial(profile),step:started?2:1}
   try{const raw=localStorage.getItem(key);return raw?restore(raw,profile):base}catch{return base}
 })
 const [message,note]=useState("")
 const top=useRef<HTMLDivElement>(null)
 function update(delta:Partial<Plan>){
   const fields=Object.keys(delta).filter(k=>k!=="ticks") as (keyof Plan)[]
   if(fields.length&&fields.every(k=>delta[k]===plan[k]))return
   set({...plan,...delta});note("")
 }
 function jump(step:number){
   update({step})
   requestAnimationFrame(()=>top.current?.focus())
 }
 function save(clear=false){
   try{
     if(clear){localStorage.removeItem(key);set(initial(""));note("Browser draft removed. Your saved trip is unchanged.")}
     else{localStorage.setItem(key,JSON.stringify({...plan,ticks:tasks(trip.destination,plan).filter(t=>plan.ticks.includes(t))}));note("Saved on this browser. Open the same trip and select Guide to resume.")}
   }catch{note("Browser storage unavailable. Your guide progress could not be saved.")}
 }
 return {plan,message,top,update,jump,save}
}
type State=ReturnType<typeof useJourney>
function Choices({label,items,value,select}:{label:string;items:string[];value:string;select:(s:string)=>void}){
 return <fieldset><legend>{label}</legend><div className="jpChoices">{items.map(s=><button key={s} aria-pressed={s===value} onClick={()=>select(s)}>{s}</button>)}</div></fieldset>
}
export function Journey({state,trip,report,edit}:{state:State;trip:Trip;report?:Report;edit:()=>void}){
 const {plan:p,message,top,update,jump,save}=state
 const {step,count}=p
 const g=guides[trip.destination]
 const days=duration(trip.arrival||"",trip.departure||"")
 const reminders=tasks(trip.destination,p)
 const pending=reminders.filter(t=>!p.ticks.includes(t))
 const quote=estimate(trip.destination,count,days)
 const missed=[!p.profile&&"profile",!p.payer&&"funding source",!p.budget&&"budget status"].filter(Boolean)
 return <div className="panel jpGuide" ref={top} tabIndex={-1}>
  <div className="jpHead"><strong>Application guide</strong><span aria-live="polite">Step {step} of 8</span></div>
  <progress aria-label="Current step" max={8} value={step}/>
  <div className="jpSteps">{steps.map((s,i)=><button key={s} aria-current={i+1===step?"step":undefined} onClick={()=>jump(i+1)}><b>{i+1}</b>{s}</button>)}</div>
  {step===1&&<><h2>Confirm your trip</h2><p>{trip.destination} · {trip.arrival} – {trip.departure} · {days} days</p><button className="link" onClick={edit}>Edit trip dates</button></>}
  {step===2&&<><h2>Who’s travelling?</h2>
   <div className="jpHead"><strong>Travellers including you</strong><div className="jpCount">
    <button aria-label="Remove traveller" disabled={count<=1} onClick={()=>update({count:count-1})}>−</button>
    <output>{count}</output><button aria-label="Add traveller" disabled={count>=10} onClick={()=>update({count:count+1})}>+</button>
   </div></div>
   <Choices label="Primary applicant" items={ages} value={p.age} select={age=>update({age,ticks:[]})}/>
   <p>Group size is for estimating fees. Prepare a separate application for each traveller. This workspace checks one passport.</p></>}
  {step===3&&<><h2>Traveller profile</h2><Choices label="Choose the closest match" items={profiles} value={p.profile} select={profile=>update({profile,ticks:[]})}/>
    <p>{notes[profiles.indexOf(p.profile)]||"Your choice personalises the document reminders."}</p></>}
  {step===4&&<><h2>Trip funding</h2>
   <Choices label="Who covers the trip?" items={funding} value={p.payer} select={payer=>update({payer,ticks:[]})}/>
   <Choices label="Budget status" items={balances} value={p.budget} select={budget=>update({budget,ticks:[]})}/>
   <p>{g?.funding}</p><p>Keep account numbers and personal details out of this guide.</p></>}
  {step===5&&<><h2>Scan and review</h2><p>Use a fictional passport below. Switching workspace tabs clears this review. Confirm the extracted fields before generating a draft. You can also continue with a sample check.</p></>}
  {step===6&&<><h2>Prepare your documents</h2><p>{pending.length} reminders left · Ticks do not verify a file or change your score.</p>
    {reminders.map(t=><label className="jpTick" key={t}><input type="checkbox" checked={p.ticks.includes(t)} onChange={e=>update({ticks:e.target.checked?[...p.ticks,t]:p.ticks.filter(k=>k!==t)})}/>{t}</label>)}
    <p>Choose files below. Verification reads its own passport image. Use the same fictional page or select sample mode.</p></>}
  {step===7&&<><h2>Check readiness</h2><p>Run the local check below. Inspect any flagged items and use the report’s follow-up tools for explanations. You can return to Documents to change files.</p></>}
  {step===8&&<><h2>Review your plan</h2>
    <p>{trip.destination} · {trip.arrival} – {trip.departure}</p>
    <p>{[p.age,p.profile,p.payer,p.budget].filter(Boolean).join(" · ")}</p>
    {missed.length>0&&<p>Still to choose: {missed.join(", ")}</p>}
    <details open={pending.length>0}><summary>{pending.length} unchecked reminders</summary>{pending.map(t=><p key={t}>{t}</p>)}</details>
    <h3>Last check for these dates</h3>
    {report?<><p>{report.preparedness_points} / 100 · {report.source_mode} · {new Date(report.created_at).toLocaleDateString()}</p>
      {report.recommendations?.map((t,i)=><p key={i}>{t}</p>)}<p>Only the files in that run were checked.</p></>:<button className="link" onClick={()=>jump(7)}>No report yet · Go to verification</button>}
    <h3><FileText size={18}/> PDF draft</h3>
    <p>{["Japan","Singapore"].includes(trip.destination)?"Review the passport below to open form autofill.":"Use the sample PDF option below. Passport autofill is available for Japan and Singapore."} No official submission or payment happens here.</p></>}
  {[1,2,4,8].includes(step)&&<div className="jpQuote"><small>Indicative fees · {count} × same route</small><strong>{quote}</strong><small>{g?.scope} · Same fee assumed for each traveller. Confirm current rates and eligibility.</small>
   {g?.sources.map(([label,url])=><a href={url} target="_blank" rel="noopener noreferrer" key={url}>{label} <ExternalLink size={13}/></a>)}</div>}
  <div className="jpHead"><button className="link" onClick={()=>save()}><Save size={16}/> Save draft</button>
    <button className="link" onClick={()=>{if(window.confirm("Reset this guide and remove its browser draft? The trip and history will stay."))save(true)}}><Trash2 size={15}/> Reset guide</button></div>
  <small>On this device only. Saves your step, group size, profile, funding choices and ticks. No names, scans or files. Use sample data. Save again after changes and before editing dates. Changing profile or funding resets ticks.</small>
  {message&&<p role="status">{message}</p>}
 </div>
}
export function JourneyNav({state,finish}:{state:State;finish:()=>void}){
 const {plan:{step},jump}=state
 return <div className="jpNav">
  <button className="secondary" onClick={()=>jump(step-1)} disabled={step===1}><ArrowLeft size={16}/> Previous</button>
  <button className="primary" onClick={()=>step===8?finish():jump(step+1)}>{step===8?"Back to overview":"Next · "+steps[step]} <ArrowRight size={16}/></button>
 </div>
}
