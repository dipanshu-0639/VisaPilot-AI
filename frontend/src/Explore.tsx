import {lazy,Suspense} from "react"
const Destination=lazy(()=>import("./Destination"))
import {useEffect,useState, type ReactNode} from "react"
import {ArrowRight,Compass,Heart,MapPin,Search,LogIn,X,Globe2,Palmtree,Files} from "lucide-react"
import "./explore.css"

const photos = import.meta.glob("./kmap/*.jpg",{eager:true,import:"default"}) as Record<string,string>
const places = [
  {name:"Japan",code:"jp",cities:"Tokyo · Kyoto · Osaka",region:"East Asia",tags:"Culture,Nature,City breaks",form:true},
  {name:"Singapore",code:"sg",cities:"Marina Bay · Sentosa",region:"Southeast Asia",tags:"City breaks,Nature,Beaches",form:true},
  {name:"Thailand",code:"th",cities:"Bangkok · Phuket · Krabi",region:"Southeast Asia",tags:"Beaches,Culture,Nature",form:false},
  {name:"UAE",code:"ae",cities:"Dubai · Abu Dhabi",region:"Middle East",tags:"City breaks,Beaches,Culture",form:false}
]
function Filter({label,options,value,change,children}:{label:string;options:string[];value:string;change:(v:string)=>void;children:ReactNode}){
  return <label className={value?"chosen":""}>{children}
    <select aria-label={label} value={value} onChange={e=>change(e.target.value)}>
      <option value="">{label}</option>
      {options.map(o=><option key={o}>{o}</option>)}
    </select>
  </label>
}
export default function Explore({brand,login}:{brand:ReactNode;login:(d:string,a?:string,b?:string,profile?:string)=>void}){
  const [route,navigate]=useState(location.hash)
  useEffect(()=>{
    const sync=()=>{if(location.hash!=="#signin")navigate(location.hash)}
    window.addEventListener("hashchange",sync)
    return ()=>window.removeEventListener("hashchange",sync)
  },[])
  const place=places.find(p=>route==="#guide-"+p.code)
  const [q,search]=useState(""),[region,zone]=useState(""),[tag,interest]=useState(""),[feature,tool]=useState("")
  const [only,toggle]=useState(false),[saved,save]=useState<string[]>([])
  const query=q.trim().toLowerCase()
  const results=places.filter(p=>(!only||saved.includes(p.name))&&(!region||region===p.region)&&(!tag||p.tags.split(",").includes(tag))&&(!feature||p.form)&&
    [p.name,p.cities,p.name==="UAE"?"United Arab Emirates":"",p.region].join(" ").toLowerCase().includes(query))
  const active=!!(q||tag||region||feature)
  function clear(){search("");zone("");interest("");tool("");toggle(false)}
  if(place) return <div className="xp">
    <div className="xpBar"><div className="xpWrap">{brand}
      <button className="xpLogin" aria-pressed={saved.includes(place.name)} onClick={()=>save(saved.includes(place.name)?saved.filter(n=>n!==place.name):[...saved,place.name])}><Heart fill={saved.includes(place.name)?"currentColor":"none"}/>{saved.includes(place.name)?"Shortlisted":"Shortlist"}</button>
    </div></div>
    <Suspense fallback={<p role="status" className="xpWrap">Loading guide…</p>}><Destination key={place.code} name={place.name} image={photos["./kmap/"+place.name+".jpg"]} cities={place.cities} back={()=>{location.hash="explore"}} start={(a,b,profile)=>login(place.name,a,b,profile)}/></Suspense>
  </div>
  return <div className="xp">
    <div className="xpBar"><div className="xpWrap">
      {brand}
      <div className="xpTabs">
        <button aria-pressed={!only} onClick={()=>toggle(false)}><Compass/>Explore</button>
        <button aria-pressed={only} onClick={()=>toggle(true)}><Heart/>Shortlist {saved.length||""}</button>
      </div>
      <button className="xpLogin" onClick={()=>login("")}><LogIn/>Sign in</button>
    </div></div>
    <main>
      <div className="xpHero">
        <svg aria-hidden="true" viewBox="0 0 1440 300" preserveAspectRatio="none">
          <circle cx="1212" cy="160" r="75" fill="#ffb47e"/>
          <path fill="#fff" opacity=".75" d="M0 113h88q25-45 68-12 34-12 48 8l106 6H0M1034 138l105-6q24-20 45-5 36-30 67 5l120 6Z"/>
          <path fill="#a1d5ca" d="M0 109l244 96 89-12 290 107H0M892 300l208-100 55 6 151-84 134 53v125"/>
          <path fill="#64b0ac" d="M0 186l108-54 218 126 148 42H0M1000 300l212-96 68 14 160-125v207"/>
          <path fill="#307e82" d="M0 181l291 119H0M1120 300l320-114v114"/>
          <path fill="#144e61" d="M0 236l174 64H0M1230 300l210-61v61"/>
          <path className="xpPath" d="M-10 99C135 170 288 100 233 61S171 168 381 54" fill="none" stroke="#237774" strokeWidth="2" strokeDasharray="6 7"/>
          <path fill="#006e65" transform="translate(389 49) rotate(-25)" d="M24 0Q23-4 13-4H6L-8-22H-14L-6-4H-18L-24-10H-27L-24 0-27 10H-24L-18 4H-6L-14 22H-8L6 4H13Q23 4 24 0"/>
        </svg>
        <h1>Where to next?</h1>
        <p>Explore destinations and start your visa application.</p>
        <div className="xpSearch"><Search/><input aria-label="Search destinations" placeholder="Search by country or city" value={q} onChange={e=>search(e.target.value)}/>
        {q&&<button aria-label="Clear search" onClick={()=>search("")}><X/></button>}</div>
      </div>
      <div className="xpWrap xpBody">
        <div className="xpTools">
          <h2 aria-live="polite">{only?"Shortlist":"Destinations"} <span>{results.length}</span></h2>
          {active&&<button onClick={()=>{search("");zone("");interest("");tool("")}}>Reset</button>}
          <Filter label="All regions" options={["East Asia","Southeast Asia","Middle East"]} value={region} change={zone}><Globe2/></Filter>
          <Filter label="Interests" options={["City breaks","Culture","Beaches","Nature"]} value={tag} change={interest}><Palmtree/></Filter>
          <Filter label="All tools" options={["PDF autofill"]} value={feature} change={tool}><Files/></Filter>
        </div>
        <div className="xpGrid">
          {results.map(p=>{
            const liked=saved.includes(p.name)
            return <article key={p.name}>
              <button className="xpCard" onClick={()=>{location.hash="guide-"+p.code}} aria-label={"View visa details for "+p.name}>
                <div className="xpPic">
                  <img src={photos["./kmap/"+p.name+".jpg"]} alt=""/>
                  <div><i className={p.code}/>{p.name}</div>
                </div>
                <div className="xpInfo">
                  <div><MapPin/>{p.cities}</div>
                  <small>Visa checklist{p.form?" + PDF autofill":""}</small>
                  <strong>View visa details <ArrowRight/></strong>
                </div>
              </button>
              <button className="xpHeart" aria-label={"Shortlist "+p.name} aria-pressed={liked} onClick={()=>save(liked?saved.filter(n=>n!==p.name):[...saved,p.name])}><Heart fill={liked?"currentColor":"none"}/></button>
            </article>
          })}
        </div>
        {!results.length&&<div className="xpEmpty"><h2>{only&&!saved.length?"Your shortlist is empty":"No matching destinations"}</h2>
          <p>{only&&!saved.length?"Tap the heart on a destination to keep it here.":"Try another city or clear your filters."}</p>
          <button onClick={clear}>Show all destinations</button></div>}
        <p className="xpNote">Your shortlist stays in this tab until you refresh or sign in. Use sample data only.</p>
      </div>
    </main>
  </div>
}
