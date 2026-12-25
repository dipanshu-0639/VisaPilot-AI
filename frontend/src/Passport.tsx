import Draft, {type DraftProps} from "./Draft";
import { useState, useEffect, useRef } from "react";
import { ScanLine, ShieldCheck, UploadCloud, CheckCircle2, ZoomIn, ZoomOut, Trash2 } from "lucide-react";
import "./passport.css";

const labels:Record<string,string> = {
  passport_number:"Passport number", nationality:"Nationality", surname:"Surname",
  given_name:"Given names", date_of_birth:"Date of birth", place_of_birth:"Place of birth",
  date_of_issue:"Issue date", place_of_issue:"Place of issue", date_of_expiry:"Expiry date",
  country_code:"Country code", gender:"Gender"
};
const core=["passport_number","nationality","date_of_birth","date_of_expiry"];
const stages:Record<string,string>={imports:"Loading scanner",ocr_import:"Loading OCR",parser_import:"Loading parser",page_ocr:"Reading the page",mrz_crop:"Finding the machine-readable zone",mrz_check:"Checking the machine-readable zone",parse:"Reading fields",save:"Preparing results",result_ready:"Finishing"};
const warnings:Record<string,string>={expired:"Expiry flagged",conflicting_fields:"Conflicting readings",parser_review:"Manual review requested",missing_fields:"Incomplete scan",mrz_unverified:"Machine-readable zone unverified"};
type Scan={fields:Record<string,string>;mrz_valid:boolean|null;flags:string[];missing_core_fields:string[]};
export default function Passport({token,trip,api,refresh}:DraftProps){
  const departure=trip.departure;
  const [file,choose]=useState<File|null>(null), [preview,show]=useState(""),
    [result,setResult]=useState<Scan|null>(null),[fields,edit]=useState<Record<string,string>>({}),
    [busy,wait]=useState(false),[status,stage]=useState(""),[error,warn]=useState(""),
    [zoom,magnify]=useState(false),[done,confirm]=useState(false),[over,drag]=useState(false);
  const generation=useRef(0);
  useEffect(()=>()=>{generation.current++},[]);
  useEffect(()=>{
    if(!file){show("");return}
    const url=URL.createObjectURL(file);show(url);
    return ()=>URL.revokeObjectURL(url);
  },[file]);
  useEffect(()=>{
    if(!busy)return;
    let alive=true,pending=false;
    const timer=setInterval(async()=>{
      if(pending)return;
      pending=true;
      try{
        const r=await api("passport/status",token);
        if(alive && r.scan?.state==="running")stage((stages[r.scan.stage]||"Scanning")+" · "+Math.floor(r.scan.elapsed_seconds)+"s");
      }catch{/* Earlier versions have no progress endpoint. */}
      finally{pending=false}
    },1800);
    return ()=>{alive=false;clearInterval(timer)};
  },[busy,token,api]);
  function reset(){
    generation.current++;choose(null);show("");warn("");edit({});setResult(null);confirm(false);magnify(false);wait(false);drag(false);
  }
  function select(files:FileList|null){
    if(!files?.length || busy)return;
    reset();
    const f=files[0];
    if(files.length!==1||!["image/jpeg","image/png","image/webp"].includes(f.type))return warn("Choose one JPEG, PNG or WebP image.");
    if(!f.size||f.size>10*1024*1024)return warn("Choose a nonempty image up to 10 MiB.");
    choose(f);
  }
  async function scan(){
    if(!file||busy)return;
    const id=++generation.current;
    stage("Starting local scanner…");wait(true);warn("");
    try{
      const body=new FormData();body.append("file",file,"sample");
      const r:Scan=await api("passport/scan",token,body);
      if(id!==generation.current)return;
      if(!r.fields||!Array.isArray(r.flags))throw Error("Unexpected scanner response.");
      setResult(r);edit({...r.fields});
    }catch(e){if(id===generation.current)warn(e instanceof Error?e.message:"Unable to scan this image.")}
    finally{if(id===generation.current)wait(false)}
  }
  const missing=core.filter(k=>!fields[k]?.trim());
  const {date_of_birth:birth,date_of_issue:issue,date_of_expiry:expiry}=fields;
  const dateProblem=(birth && issue && birth>issue)||(issue && expiry && issue>=expiry)||(birth && expiry && birth>=expiry);
  const expires=expiry && departure && expiry<departure;
  return <section className="panel appear vpScan">
    <div className="row"><h2><ScanLine size={23}/> Passport scan</h2>
      {file?<button className="link" onClick={reset}><Trash2 size={15}/> Clear</button>:<span className="tag">Sample only</span>}</div>
    <p className="muted">Use a fictional passport image. Scan the full photo page, including both lines at the bottom.</p>
    {!file?<label className={"drop "+(over?"over":"")} onDragOver={e=>{e.preventDefault();drag(true)}} onDragLeave={()=>drag(false)}
      onDrop={e=>{e.preventDefault();select(e.dataTransfer.files)}}>
      <input type="file" aria-label="Choose passport image" accept="image/jpeg,image/png,image/webp" onChange={e=>{select(e.target.files);e.target.value=""}}/>
      <UploadCloud size={32}/><strong>Drop an image or <u>browse files</u></strong>
      <small>JPEG, PNG or WebP · up to 10 MiB</small>
    </label>:<>
      <div className="vpFrame">
        <div className="vpPaper">{preview&&<img alt="Selected passport preview" src={preview} className={zoom?"large":""} onError={()=>{reset();warn("The image could not be displayed. Try a different file.")}}/>}</div>
        <button className="secondary" aria-label={zoom?"Zoom out":"Zoom in"} onClick={()=>magnify(!zoom)}>{zoom?<ZoomOut size={18}/>:<ZoomIn size={18}/>}</button>
      </div>
      {!result && !busy && <button className="primary" onClick={scan}><ScanLine size={18}/> Scan passport</button>}
      {busy && <div role="status"><strong>{status}</strong><progress aria-label="Scan in progress"/>First scans may take several minutes. Clearing the preview won’t stop a running server job.</div>}
    </>}
    {error&&<p role="alert">{error}</p>}
    {result&&<>
      <h3>Review the extracted fields</h3>
      <p className="muted">Compare each value with the image. OCR cannot verify authenticity. * Required for review.</p>
      <div className="vpFlags">
        {result.mrz_valid===true&&<span>MRZ check passed</span>}
        {result.flags.map(f=><span className="warn" key={f}>{warnings[f]||f.replaceAll("_"," ")}</span>)}
      </div>
      <form autoComplete="off" onSubmit={e=>{e.preventDefault();if(!missing.length&&!dateProblem) confirm(true)}}>
        <div className="vpFields">
          {Object.entries(labels).map(([key,label])=><label key={key}>{label}{core.includes(key)?" *":""}
            <input type={key.startsWith("date_")?"date":"text"} required={core.includes(key)} value={fields[key]||""}
              placeholder="Not read" spellCheck={false} onChange={e=>{confirm(false);edit({...fields,[key]:e.target.value})}}/>
          </label>)}
        </div>
        {missing.length>0&&<p role="alert">Fill in {missing.map(k=>labels[k].toLowerCase()).join(", ")}.</p>}
        {dateProblem&&<p role="alert">Check the order of the birth, issue and expiry dates.</p>}
        {expires&&<p role="alert">The passport expires before the trip ends.</p>}
        {done?<p role="status"><CheckCircle2 size={18}/> Passport fields reviewed. Edit any field to restart the draft.</p>:
        <button className="primary" disabled={!!dateProblem||missing.length>0}>I’ve checked the fields</button>}
      </form>
      {done&&<Draft trip={trip} token={token} api={api} fields={fields} refresh={refresh}/>}
    </>}
    <small><ShieldCheck size={16}/> Changing application tabs clears the current review. Download your draft first. The readiness score is unchanged.</small>
  </section>
}
