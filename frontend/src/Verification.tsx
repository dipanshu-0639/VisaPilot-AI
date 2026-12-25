import ScoreGuide from "./ScoreGuide";
import {useState,useRef,useEffect} from "react";
import {ScanLine,Camera,Files,X,ClipboardCheck,CheckCircle2,AlertCircle,ChevronDown,Download,ArrowRight,LoaderCircle} from "lucide-react";
import "./verification.css";
type Group="passport"|"photo"|"files";
type Batch=Record<Group,File[]>;
export type Result={
  report_pdf?:string;
  operation_id:string; passport_source:string;scan_flags:string[];photo_screen:string;photo_hints:string[];
  breakdown:Record<string,{points:number;maximum:number}>;preparedness_points:number;
  matched_items:string[];outstanding:string[];manual_checks:string[];issues:string[];actions:string[];
  document_results:{index:number;type:string;flags:string[]}[];rules_checked:string;
};
export type Props={
  guideStep?:number;
  trip:{id:string;arrival:string|null;departure:string|null;destination:string};
  token:string; api:(path:string,token:string,body?:object)=>Promise<any>;
  sample:()=>void;busy:boolean;locked:boolean;complete:(r:Result)=>void;checklist:()=>void;
};
const empty:Batch={passport:[],photo:[],files:[]};
const names={passport:"Passport page",photo:"Portrait photo",files:"Supporting documents"};
const images="image/png,image/jpeg,image/webp";
const title=(s:string)=>s.replaceAll("_"," ").replace(/^./,c=>c.toUpperCase());
const hints:Record<string,string>={
 name_mismatch:"Name differs from the passport. Compare spelling and name order.",
 name_unconfirmed:"Couldn’t read a labelled name. Check it manually.",
 arrival_mismatch:"Arrival or check-in differs from the trip start.",
 return_mismatch:"Return or check-out differs from the trip end.",
 arrival_unconfirmed:"No labelled arrival or check-in date found.",
 return_unconfirmed:"No labelled return or check-out date found.",
 arrival_unreadable:"Check the arrival date format.",return_unreadable:"Check the return date format.",
 inspect_manually:"Check the document type and contents manually.",
 read_failed:"Unable to read this file. Try an unlocked PDF or a clearer image.",
 ocr_dependency_unavailable:"Check OCR dependencies in venv312.",
 mrz_unverified:"Check the machine-readable lines against the passport.",
 conflicting_fields:"Passport readings disagree. Review the original.",
 parser_review:"The passport parser requested a manual review.",
 missing_fields:"Some passport fields are missing.",expired:"Expiry flagged. Check passport dates."
};
function Card({name,caption,flags,skip=false}:{name:string;caption:string;flags:string[];skip?:boolean}){
 const [open,toggle]=useState(flags.length>0);
 const warn=flags.length>0;
 const Icon=warn?AlertCircle:CheckCircle2;
 return <div className={"vCard "+(skip?"vSkip":warn?"vWarn":"")}>
 <button type="button" disabled={!warn} aria-expanded={warn?open:undefined} onClick={()=>toggle(!open)}>
 {!skip&&<Icon size={19}/>}<span><strong>{name}</strong><small>{caption}</small></span>
 <em>{skip?"Not checked":warn?"Review":"No flags"}</em>{warn&&<ChevronDown size={16}/>}</button>
 {open&&warn&&<ul>{flags.map((f,i)=><li key={i}>{hints[f]||title(f)}</li>)}</ul>}
 </div>
}
export default function Verification({guideStep,trip,token,api,sample,busy,locked,complete,checklist}:Props){
 const [scan,mode]=useState(true),[batch,put]=useState<Batch>(empty),[over,hover]=useState(""),
 [running,wait]=useState(false),[error,warn]=useState(""),[seconds,tick]=useState(0),
 [saved,show]=useState<{r:Result;names:string[]}|null>(null);
 const panel=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(!running)return;const timer=setInterval(()=>tick(s=>s+1),1000);return()=>clearInterval(timer)},[running]);
 const disabled=busy||running;
 function change(k:Group,files:File[]){
   const next={...batch,[k]:files},all=Object.values(next).flat();
   if(files.length>(k==="files"?6:1))return warn("Choose one passport page, one portrait and up to six supporting files.");
   if(files.some(f=>!images.split(",").includes(f.type)&&!(k==="files"&&f.type==="application/pdf")))return warn("Use JPEG, PNG or WebP images. Only supporting documents can be PDFs.");
   if(all.some(f=>!f.size||f.size>10485760)||all.reduce((n,f)=>n+f.size,0)>26214400)return warn("Use nonempty files up to 10 MiB each and 25 MiB combined.");
   warn("");put(next);
 }
 function slot(k:Group){
   const many=k==="files",Icon=many?Files:k==="passport"?ScanLine:Camera;
   function add(list:FileList|null){if(!disabled&&list?.length)change(k,[...(many?batch[k]:[]),...Array.from(list)])}
   return <div className={many?"vAll":""}>
    <label className={"drop "+(over===k?"over":"")} onDragOver={e=>{e.preventDefault();hover(k)}} onDragLeave={()=>hover("")} onDrop={e=>{e.preventDefault();hover("");add(e.dataTransfer.files)}}>
      <input type="file" disabled={disabled} aria-label={names[k]} multiple={many} accept={images+(many?",application/pdf":"")} onChange={e=>{add(e.target.files);e.target.value=""}}/>
      <Icon size={23}/><strong>{names[k]}</strong><small>{many?"Drop up to 6 PDFs or images · Browse":k==="photo"?"Optional · Single image":"Required · Single image"}</small>
    </label>
    {batch[k].map((f,i)=><div className="vFile" key={i}><span>{f.name}</span><button disabled={disabled} aria-label={"Remove "+f.name} onClick={()=>change(k,batch[k].filter((_,j)=>j!==i))}><X size={16}/></button></div>)}
   </div>
 }
 async function run(){
   if(disabled||locked)return;
   if(scan&&!batch.passport.length)return warn("Select a fictional passport page first.");
   warn("");wait(true);tick(0);
   try{
     const path="applications/"+trip.id;
     const latest=await api(path,token);
     if(latest.destination!==trip.destination||latest.arrival!==trip.arrival||latest.departure!==trip.departure||latest.status==="archived")throw Error("Trip changed. Reload before running this check.");
     const form=new FormData();form.set("mode",scan?"scan":"sample");
     for(const k of ["passport","photo","files"] as Group[])batch[k].forEach((f,i)=>form.append(k,f,k+"-"+i));
     const r:Result=await api(path+"/readiness",token,form);
     if(!Array.isArray(r.document_results))throw Error("Restart FastAPI with the Phase 11G update to display document results.");
     show({r,names:batch.files.map(f=>f.name)});put(empty);complete(r);
     requestAnimationFrame(()=>panel.current?.scrollIntoView({block:"start",behavior:"smooth"}));
   }catch(e){warn(e instanceof Error?e.message:"Check failed. Please retry.")}
   finally{wait(false)}
 }
 const r=saved?.r;
 return <section className="panel vCheck">
 <div className="row"><h2>Document verification</h2><span className="tag">Local checks</span></div>
 {locked?<p role="status">Set both trip dates and choose an active application to start.</p>:<>
 <p className="muted">Compare names and travel dates for {trip.destination}. Use fictional test files only.</p>
 {guideStep===7&&<p role="status">{scan?(batch.passport.length?"Passport selected":"Select a passport in Documents"):"Sample passport"} · {batch.files.length} supporting files · {batch.photo.length} photo</p>}
 <div hidden={guideStep===7}>
 <div className="vModes">{[true,false].map(v=><button key={String(v)} disabled={disabled} aria-pressed={scan===v} onClick={()=>{if(v!==scan){mode(v);put(empty);warn("")}}}>{v?"Scan passport":"Sample passport"}</button>)}</div>
 <small>{scan?"This check reads the uploaded passport again. Edits in the Passport tab are separate.":"Uses Tara Sample as the reference. Try the PDFs in examples/phase4."} Switching modes clears selected uploads.</small>
 <div className="vGrid">{scan&&slot("passport")}{slot("photo")}{slot("files")}</div>
 <small>JPEG, PNG or WebP · 10 MiB each · 25 MiB combined. History stores document types, trip details, score and reminders. File contents and names stay out of History.</small>
 </div>
 {error&&<p role="alert">{error}</p>}
 <div hidden={guideStep===6}>
 <div className="vButtons"><button className="primary" disabled={disabled} onClick={run}>{running?<LoaderCircle className="animate-spin" size={17}/>:<ClipboardCheck size={17}/>}{running?"Checking · "+seconds+"s":"Check readiness"}</button>
 <button className="secondary" disabled={disabled} onClick={sample}><Download size={16}/>Sample PDF</button>
 <button className="link" disabled={disabled} onClick={()=>{show(null);put(empty);warn("")}}>Clear files &amp; results</button></div>
 {running&&<p role="status">Reading uploads locally. Scans can take several minutes.</p>}
 {r&&saved&&<div className="vReport" ref={panel} key={r.operation_id}>
 <div className="row"><h3>Last completed check</h3><strong>{r.preparedness_points} / 100</strong></div>
 <small>{r.passport_source==="image"?"Scanned passport":"Sample passport"} · Rules checked {r.rules_checked}. Checklist points only. Inspect originals even when no flags appear.</small>
 <div className="vScores">{Object.entries(r.breakdown).map(([k,v])=><div key={k}><span>{title(k)}</span><progress max={v.maximum} value={v.points}/><span>{v.points} / {v.maximum}</span></div>)}</div>
 <ScoreGuide r={r} api={api} token={token} trip={trip}/>
 <Card name="Passport" caption={r.passport_source==="image"?"OCR screening":"Fictional reference"} flags={r.scan_flags}/>
 <Card name="Portrait photo" skip={r.photo_screen==="not_checked"} caption={r.photo_screen==="unavailable"?"Photo check unavailable":r.photo_screen==="not_checked"?"Upload a separate image":"Image quality and face detection"} flags={r.photo_hints}/>
 {r.document_results.map(d=><Card name={title(d.type)} caption={saved.names[d.index-1]||"File "+d.index} flags={d.flags} key={d.index}/>)}
 {r.matched_items?.length>0&&<details><summary>Potential matches · {r.matched_items.length}</summary><ul>{r.matched_items.map(x=><li key={x}>{title(x)}</li>)}</ul></details>}
 <h3>Outstanding checklist items</h3>
 <p className="muted">These items are missing or couldn’t be confirmed. A recognised file may still need review.</p>
 <div className="vChips">{r.outstanding.length?r.outstanding.map(x=><span key={x}>{title(x)}</span>):"No outstanding items detected."}</div>
 <h3>Next steps</h3><ul>{[...new Set([...r.actions.filter(x=>!x.startsWith("Check file ")&&!x.startsWith("Confirm outstanding")&&!x.includes("--photo")&&!r.photo_hints.includes(x)),...r.manual_checks])].map(x=><li key={x}>{x}</li>)}
 {r.photo_screen==="not_checked"&&<li>Add a separate portrait to check photo quality.</li>}
 <li>Review each original manually before relying on these results.</li></ul>
 <button className="link" onClick={checklist}>Open checklist <ArrowRight size={16}/></button>
 </div>}
 </div>
 </>}
 </section>
}
