import {useState,useEffect,useRef,type FormEvent} from "react";
import {Download,FileText,ExternalLink,ChevronRight} from "lucide-react";
import "./draft.css";

type MapText=Record<string,string>;
export type DraftProps={
  trip:{id:string;destination:string;arrival:string|null;departure:string|null;status:string};
  token:string;
  api:(path:string,token:string,body?:object,method?:string,pdf?:boolean)=>Promise<any>;
  refresh:()=>Promise<void>;
};
const common:MapText={birth_country:"Country of birth",current_address:"Home address",email:"Email address",occupation:"Occupation"};
const japan:MapText={issuing_authority:"Passport issuing authority",port:"Port of entry",airline:"Airline or ship",telephone:"Telephone",mobile:"Mobile",previous_stays:"Previous stays in Japan",hotel_name:"Accommodation name",hotel_address:"Accommodation address",hotel_phone:"Accommodation phone",employer_name:"Employer",employer_address:"Employer address",employer_phone:"Employer phone"};
const singapore:MapText={birth_state:"State or province of birth",residence_country:"Country of origin",residence_state:"State or province of origin",district:"District of origin",phone:"Contact number",sg_block:"Block or house number",sg_street:"Street",sg_building:"Building or hotel",sg_floor:"Floor",sg_unit:"Unit",sg_postal:"Singapore postal code",sg_phone:"Accommodation phone",contact_name:"Local contact or company",contact_relationship:"Relationship to contact",contact_phone:"Local contact phone",contact_email:"Local contact email"};
const clean=(data:MapText):MapText=>Object.fromEntries(Object.entries(data).map(([k,v])=>[k,v.trim()]).filter(([,v])=>v));
const nice=(s:string)=>new Date(s+"T00:00:00").toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"});

export default function Draft({trip,fields,token,api,refresh}:DraftProps & {fields:MapText}){
  const {arrival,departure,destination}=trip;
  const sg=destination==="Singapore";
  const [details,update]=useState<MapText>({}),[open,expand]=useState(false),[busy,wait]=useState(false),
    [error,warn]=useState(""),[pdf,setPdf]=useState<Blob|null>(null),[url,link]=useState("");
  const frame=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    if(!pdf)return;
    const u=URL.createObjectURL(pdf);
    link(u);
    return ()=>URL.revokeObjectURL(u);
  },[pdf]);
  useEffect(()=>{if(url)frame.current?.scrollIntoView({block:"nearest"})},[url]);
  if(!sg && destination!=="Japan")return <p className="muted">Autofill is available for Japan and Singapore trips.</p>;
  if(!arrival||!departure||trip.status==="archived")return <p role="alert">Set both dates on an active trip before scanning for a draft.</p>;
  const data=clean(fields);
  const name=[data.given_name,data.surname].filter(Boolean).join(" ");
  const problems:string[]=[];
  if(!name)problems.push("Add at least one passport name above.");
  if(!data.date_of_issue)problems.push("Add the passport issue date.");
  if(data.date_of_birth>=data.date_of_issue||data.date_of_issue>arrival||arrival>departure||departure>data.date_of_expiry||data.date_of_issue>=data.date_of_expiry)problems.push("Check the order of passport and trip dates.");
  if(!["IND","INDIAN","INDIA"].includes(data.nationality?.toUpperCase())||(data.country_code&&data.country_code.toUpperCase()!=="IND"))problems.push("This draft supports Indian ordinary passports only.");
  if(sg && name.length>50)problems.push("The name exceeds 50 boxes. Complete the blank form manually.");
  if(Object.values(data).some(v=>/[^ -~]/.test(v)))problems.push("Use the passport’s Latin spelling with printable ASCII characters.");
  function invalidate(){setPdf(null);link("");warn("")}
  async function generate(e:FormEvent){
    e.preventDefault();
    if(busy||problems.length)return;
    invalidate();wait(true);
    try{
      const base="applications/"+trip.id;
      const current=await api(base,token);
      if(current.destination!==destination||current.arrival!==arrival||current.departure!==departure||current.status==="archived")throw Error("Trip details changed. Reload the workspace and review this application again.");
      const blob:Blob=await api(base+"/forms",token,{mode:"reviewed",reviewed:true,worksheet:false,fields:data,details:clean(details)},"POST",true);
      if(!blob.type.includes("application/pdf")||await blob.slice(0,5).text()!=="%PDF-")throw Error("No readable PDF was returned.");
      setPdf(blob);
      refresh().catch(()=>warn("The PDF is ready. Reload the workspace to refresh History."));
    }catch(ex){warn(ex instanceof Error?ex.message:"Unable to prepare the draft.")}
    finally{wait(false)}
  }
  function inputs(group:MapText){
    return <div className="vpFields">{Object.entries(group).map(([k,label])=><label key={k}>{label}
      <input type={k.endsWith("email")?"email":"text"} value={details[k]||""}
        maxLength={k==="sg_postal"?6:k==="contact_name"?50:512} pattern={k==="sg_postal"?"[0-9]{6}":"[ -~]*"}
        title={k==="sg_postal"?"Enter six digits.":"Use printable ASCII characters."}
        onChange={e=>{invalidate();update({...details,[k]:e.target.value})}}/>
    </label>)}</div>
  }
  return <div className="vpDraft">
    <div className="vpTicket"><FileText size={24}/><div><strong>{sg?"Singapore · Form 14A":"Japan · Visa application"}</strong>
      <div>{nice(arrival)} – {nice(departure)} · Tourism</div>
      <small>{name} · Passport ending {data.passport_number?.slice(-4)}</small></div></div>
    {problems.length?<ul role="alert">{problems.map(p=><li key={p}>{p}</li>)}</ul>:
      !open?<button className="primary" onClick={()=>expand(true)}>Autofill visa form <ChevronRight size={17}/></button>:
      <form onSubmit={generate} autoComplete="off">
        <h3>Complete your draft</h3>
        <p className="muted">Your reviewed passport and trip fill the supported fields. Add optional details below or complete them manually. Use fictional data only.</p>
        <fieldset disabled={busy}>
          {inputs(common)}
          <details onInvalidCapture={e=>{(e.currentTarget as HTMLDetailsElement).open=true}}>
            <summary>More {destination} details</summary>{inputs(sg?singapore:japan)}
          </details>
        </fieldset>
        <small>{sg?"Check name order, birth details and stay options.":"Check nationality, passport type and page two."} Complete boxes, declarations and signatures manually. Preview records the draft type and trip in History. It does not submit the application.</small>
        {!pdf&&<button className="primary" disabled={busy}>{busy?"Preparing draft…":"Preview PDF"}</button>}
        {error&&<p role="alert">{error}</p>}
        {pdf&&url&&<div ref={frame}>
          <div className="vpDownload">
            <a className="primary" download={destination+"-tourism-draft.pdf"} href={url}><Download size={16}/> Download draft</a>
            <a className="link" href={url} target="_blank" rel="noreferrer">Open PDF <ExternalLink size={15}/></a>
          </div>
          <small>Download before editing the PDF. The button saves the original draft.</small>
          <iframe src={url} title="Visa application preview"/>
        </div>}
      </form>}
  </div>
}
