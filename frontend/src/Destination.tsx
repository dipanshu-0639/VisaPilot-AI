import {useState} from "react"
import {ChevronLeft, ArrowRight, ArrowUpRight, MapPin, CalendarDays, Check, CircleHelp, FileCheck2} from "lucide-react"
import "./destination.css"

import {guides,duration} from "./guideData"
export default function Destination({name,cities,image,back,start}:{name:string;cities:string;image:string;back:()=>void;start:(a:string,b:string,profile:string)=>void}){
  const g=guides[name]
  const [profile,setProfile]=useState("Employed"),[arrival,arrive]=useState(""),[departure,leave]=useState("")
  const [done,mark]=useState<string[]>([])
  const now=new Date()
  const today=new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,10)
  const days=duration(arrival,departure)
  const outside=(name==="Thailand"&&days>30)||(name==="UAE"&&days>60)
  const invalid=!!(arrival&&departure&&(days<1||arrival<today))
  const fee=outside?"Check another route":name==="UAE"&&days>0?(days<=30?"AED 200 + 5% VAT":"AED 300 + 5% VAT"):g.fees
  const extra=name==="Japan"?(profile==="Student"||profile==="Dependent"?
    ["Parent or spouse consent","Their latest tax return or six months of bank statements if unavailable"]:
    ["Latest tax return or six months of bank statements if unavailable"]):[]
  const tasks=[...g.docs,...extra]
  const count=tasks.filter(t=>done.includes(t)).length
  const prompts:Record<string,string>={
    Employed:"Ask whether an employer letter or leave approval is needed.",
    Student:"This covers a holiday. For a course, check the study route separately. Ask about student ID and funding evidence.",
    "Self-employed":"Ask whether business registration or income records are needed.",
    Dependent:"Ask what proof of relationship and financial support your contact should provide."
  }
  return <main className="voPage xpWrap">
    <button className="voBack" onClick={back}><ChevronLeft/>Back to destinations</button>
    <div className="voCover" style={{backgroundImage:'linear-gradient(90deg,#052b39f5, #062b3890 49%,#04283410),url('+image+')'}}>
      <span><MapPin/>{g.scope}</span><h1>{name}</h1><p>{cities}</p>
    </div>
    <div className="voColumns">
      <div>
        <section>
          <small>TOURISM FROM INDIA</small><h2>{g.route}</h2>
          <p>For ordinary Indian passport holders. {g.note}</p>
          <h3>Who can sponsor the trip?</h3><p>{g.funding}</p>
          <div className="voLinks">{g.sources.map(([title,url])=><a key={url} href={url} target="_blank" rel="noopener noreferrer">{title}<ArrowUpRight/></a>)}</div>
          <p className="voFine">Reviewed 24 Dec 2026 · Check current rules with the authority before booking.</p>
        </section>
        <section>
          <h2><FileCheck2/>Document checklist</h2>
          <div className="voProfiles" role="group" aria-label="Traveller profile">
            {Object.keys(prompts).map(p=><button key={p} aria-pressed={profile===p} onClick={()=>setProfile(p)}>{p}</button>)}
          </div>
          <p>{prompts[profile]}</p>
          <div className="voProgress" aria-live="polite"><progress value={count} max={tasks.length}/>{count} / {tasks.length}</div>
          {tasks.map(t=><label className="voCheck" key={t}><input type="checkbox" checked={done.includes(t)} onChange={e=>mark(e.target.checked?[...done,t]:done.filter(k=>k!==t))}/>{t}</label>)}
          <p className="voFine">Personal reminders only. These checks reset when you leave this guide and don’t affect your readiness score.</p>
        </section>
        <section><h2><CircleHelp/>Common questions</h2>
          {[[g.question,g.answer],["Does VisaPilot submit my application?","VisaPilot helps prepare a draft. You remain responsible for submission through the correct channel."],["What happens after sign-in?","Review the destination and dates in New application. Your trip is saved only when you confirm the form."]].map(([q,a])=><details key={q}><summary>{q}</summary><p>{a}</p></details>)}
        </section>
      </div>
      <aside>
        <form onSubmit={e=>{e.preventDefault();if(!invalid)start(arrival,departure,profile)}}>
          <h2><CalendarDays/>Plan your trip</h2>
          <dl aria-live="polite"><dt>Indicative fee</dt><dd>{fee}</dd><dt>Processing estimate</dt><dd>{outside?"Confirm eligibility":g.timing}</dd></dl>
          <div className="voDates">
            <label>Arrival<input type="date" required min={today} value={arrival} onChange={e=>arrive(e.target.value)}/></label>
            <label>Departure<input type="date" required min={arrival||today} value={departure} onChange={e=>leave(e.target.value)}/></label>
          </div>
          <div aria-live="polite">
            {invalid?<p role="alert">Choose future or current dates in travel order.</p>:days>0&&<p className="voDays"><Check/>{days} {days===1?"day":"days"} including arrival and departure</p>}
            {outside&&<p role="alert">This stay exceeds the route shown. Confirm another option with the authority. You can still plan a trip here.</p>}
          </div>
          <button className="voStart" disabled={invalid}>{outside||name==="Thailand"?"Start trip plan":"Start application"}<ArrowRight/></button>
          <button type="button" className="voLater" onClick={()=>start("","",profile)}>Choose dates after sign-in</button>
          <p className="voFine">Sign in to review a draft. No payment or government submission. Use sample data only.</p>
        </form>
      </aside>
    </div>
  </main>
}
