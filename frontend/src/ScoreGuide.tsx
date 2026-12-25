import {useState,useEffect,useRef} from "react";
import {Sparkles,Download,Send,ChevronDown} from "lucide-react";
import type {Result,Props} from "./Verification";
import "./scoreguide.css";
type Topic="documents"|"name"|"dates"|"photo"|"passport"|"trip"|"finance"|"insurance";
type Guide={answer:string;summary?:string;provider:string;fallback?:string;checked:string;sources:string[]};
type Turn={q:string;text:string;topic:Topic;extra?:Guide};
const nice=(x:string)=>x.replaceAll("_"," ").replace(/^./,c=>c.toUpperCase());
const points=(v:number)=>Math.round(v*100)/100;
const topics:Record<string,RegExp>={hotel_booking:/hotel|accommodation|lodging/,flight_ticket:/flight|airline|ticket/,bank_statement:/bank|statement|finance|financial/,employment_letter:/employee|employer|employment/,itinerary:/itinerary|schedule/,insurance:/insurance|policy/,application_form:/application form/};
const advice:Record<string,string>={
 name_mismatch:"The extracted name differs from the passport reference. Compare both originals, including name order and spelling. If the booking is wrong, ask its issuer to correct it.",
 name_unconfirmed:"No labelled traveller name was read. Check the original and try a clearer copy.",
 arrival_mismatch:"The arrival or check-in date differs from the trip start. Check whether this covers only part of the stay.",
 return_mismatch:"The return or check-out date differs from the trip end. Compare the itinerary, including overnight travel, and correct the saved trip or contact the issuer.",
 inspect_manually:"The document type needs manual confirmation. Upload a clear, separate document.",
 read_failed:"Try an unlocked PDF or a sharper image.",
 ocr_dependency_unavailable:"Check the local OCR dependencies before retrying."
};
function explain(r:Result,question:string,previous?:Turn):Turn{
 const q=question.toLowerCase(), rows=r.document_results, bad=rows.filter(x=>x.flags.length);
 const answer=(text:string,topic:Topic="documents")=>({q:question,text,topic});
 const gaps=Object.entries(r.breakdown).map(([name,v])=>({name,value:points(v.maximum-v.points)})).filter(x=>x.value>0);
 const describe=(d:Result["document_results"][number])=>"File "+d.index+" · "+nice(d.type)+" — "+(d.flags.map(f=>advice[f]||nice(f)+". Check the original and upload a legible copy.").join(" ")||"No automated flags. Check the original manually.");
 const missing=r.outstanding.map(nice).join(", ");
 const pic=r.photo_screen==="not_checked"?"No portrait was checked. Upload a separate portrait with your next check.":r.photo_hints.join(" ")||"The portrait earned the available points. Check the original manually.";
 const passport=r.scan_flags.length?"Review the passport first. "+r.scan_flags.map(nice).join(", ")+". Rescan the full page before comparing names.":r.passport_source==="synthetic_demo"?"This check used the fictional Tara Sample passport.":"No passport scan flags were returned. Check every extracted value.";
 const focus=(flags:string[]):Topic=>flags.some(f=>f.startsWith("name"))?"name":flags.some(f=>/arrival|return/.test(f))?"dates":"documents";
 const kind=Object.keys(topics).find(k=>topics[k].test(q)), file=q.match(/file\s*#?(\d+)/);
 if(kind||file){
   const matches=rows.filter(d=>file?d.index===Number(file[1]):d.type===kind);
   return answer(matches.length?matches.map(describe).join("\n"):"I couldn’t identify that file in this check. Compare the document cards with your originals.",kind==="bank_statement"?"finance":kind==="insurance"?"insurance":focus(matches.flatMap(x=>x.flags)));
 }
 if(previous&&/\b(it|that|this)\b/.test(q)&&/fix|correct|resolve|change/.test(q)&&previous.text.startsWith("File ")){
   const n=Number(previous.text.split(" ")[1]),row=rows.find(x=>x.index===n);
   if(row)return answer(describe(row)+" Then run a new check with the complete set of documents. The previous report stays unchanged.",previous.topic);
 }
 if(/photo|portrait|picture/.test(q))return answer(pic+" Photo points remaining: "+points(15-r.breakdown.photo.points)+".","photo");
 if(/passport|mrz/.test(q))return answer(passport,"passport");
 if(/missing|outstanding|which documents do i need/.test(q))return answer(missing?"Still unconfirmed: "+missing+". Some items require manual review. Include all relevant files when you run the check again.":"No outstanding items detected. Review every original.");
 if(/name|date|mismatch|flag|wrong|consisten/.test(q)){
   const matches=bad.filter(d=>d.flags.some(f=>/name/.test(q)?f.startsWith("name"):/date/.test(q)?/arrival|return/.test(f):true));
   return answer([...r.issues,...matches.map(describe)].join("\n")||"No matching discrepancy was reported. Compare the originals manually.",focus(matches.flatMap(x=>x.flags)));
 }
 if(/first|priorit|improve|next|fix|correct|increase|what should i do/.test(q)){
   const tasks=[...(r.breakdown.passport.points<25?[passport]:[]),...r.issues,...bad.map(describe),...(r.breakdown.photo.points<15?[pic]:[]),...(missing?["Check outstanding items: "+missing+"."]:[])];
   return answer(tasks.length?tasks.map((x,i)=>(i+1)+". "+x).join("\n"):"No automated gaps remain. Check the original documents manually.",r.breakdown.passport.points<25?"passport":r.issues.length?"trip":bad.length?focus(bad[0].flags):r.breakdown.photo.points<15?"photo":"documents");
 }
 if(/approval|chance|probability|guarantee/.test(q))return answer("This checklist cannot predict a visa decision or confirm document authenticity.");
 if(/score|point|why|breakdown|recover|^explain|^how much/.test(q)){
   const parts=gaps.map(x=>nice(x.name)+" · "+x.value+" points remaining");
   if(missing)parts.push("Still unconfirmed: "+missing+".");
   if(r.scan_flags.length)parts.push(passport);
   parts.push(...r.issues);
   if(bad.length)parts.push(bad.length+" of "+rows.length+" supporting files have flags. Check "+bad.map(x=>nice(x.type)).join(" and ")+".");
   if(r.breakdown.photo.points<15)parts.push(pic);
   return answer("You earned "+r.preparedness_points+"/100. "+points(100-r.preparedness_points)+" points remain across the checklist.\n"+parts.join("\n"),focus(bad.flatMap(d=>d.flags)));
 }
 if(previous&&/again|repeat|that|this/.test(q))return answer(previous.text,previous.topic);
 return answer("I can explain this check. Ask about a file number, photo, name or date flags, missing items or the score.");
}
export default function ScoreGuide({r,api,token,trip}:Pick<Props,"api"|"token"|"trip">&{r:Result}){
 const [open,toggle]=useState(false),[input,type]=useState(""),[turns,set]=useState<Turn[]>([]),[busy,wait]=useState(false),[error,warn]=useState(""),[selected,choose]=useState<string[]>([]);
 const box=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(box.current)box.current.scrollTop=box.current.scrollHeight},[turns]);
 const gaps=Object.entries(r.breakdown).filter(([,v])=>v.maximum>v.points);
 const extra=points(gaps.reduce((a,[k,v])=>a+(selected.includes(k)?v.maximum-v.points:0),0));
 const last=turns[turns.length-1];
 function ask(q:string){
   if(!q.trim()||busy)return;
   set([...turns.slice(-5),explain(r,q.trim(),last)]);type("");warn("");
 }
 async function guide(){
   wait(true);warn("");
   try{
     const extra=await api("chat?readiness_topic="+last.topic,token,{destination:trip.destination,question:"Explain this checklist topic",gemini:true});
     if(!extra.answer||!Array.isArray(extra.sources))throw Error();
     set([...turns.slice(0,-1),{...last,extra}]);
   }catch{warn("Couldn’t load the extra guide. Your local explanation is still available.")}
   finally{wait(false)}
 }
 function download(){
   if(!r.report_pdf)return;
   const bytes=Uint8Array.from(atob(r.report_pdf),c=>c.charCodeAt(0));
   const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));
   const a=document.createElement("a");a.href=url;a.download="VisaPilot-"+trip.destination+"-readiness.pdf";a.click();
   setTimeout(()=>URL.revokeObjectURL(url),30000);
 }
 return <div className="vpHelp">
 <div className="vpHelpBar">
 <button className="primary" aria-expanded={open} onClick={()=>{toggle(!open);if(!turns.length)ask("Explain my score")}}><Sparkles size={17}/>{open?"Close explanation":"Explain my score"}</button>
 <button className="secondary" disabled={!r.report_pdf} onClick={download}><Download size={16}/> Download report</button>
 </div>
 {!r.report_pdf&&<small>PDF unavailable. Restart the updated API and run a new check.</small>}
 {open&&<section>
 <div className="vpThread" role="log" ref={box}>{turns.map((t,i)=><article key={i}>
 <strong>{t.q}</strong><p>{t.text}</p>
 {t.extra&&<div className="vpAdditional"><b>{t.extra.summary?"Gemini summary":"Local guide"} · {t.extra.checked}</b>
 <p>{t.extra.summary||t.extra.answer}</p>{t.extra.summary&&<details><summary>Review original notes</summary><p>{t.extra.answer}</p></details>}
 {t.extra.fallback&&<small>{t.extra.fallback}</small>}
 <small>[S1] VisaPilot reminder · [S2] Tourism guide</small>
 {t.extra.sources.filter(u=>u.startsWith("https://")).map(u=><a href={u} key={u} className="link" target="_blank" rel="noreferrer">{u.split("/")[2]} ↗ </a>)}</div>}
 </article>)}</div>
 <div className="vpQuestions">{["What should I fix first?","What’s missing?",...r.document_results.filter(d=>d.flags.length).map(d=>"Why was file "+d.index+" flagged?")].map(q=><button key={q} disabled={busy} onClick={()=>ask(q)}>{q}</button>)}</div>
 <form onSubmit={e=>{e.preventDefault();ask(input)}}><input aria-label="Ask about this score" placeholder="Ask about this check…" disabled={busy} maxLength={300} value={input} onChange={e=>type(e.target.value)} autoComplete="off"/><button className="primary" aria-label="Ask about readiness" disabled={busy||!input.trim()}><Send size={17}/></button></form>
 <small>Questions stay in this tab. Leave out personal details. Gemini receives the destination, a general topic and guide notes only.</small>
 {last&&!last.extra&&<button className="link" disabled={busy} onClick={guide}><Sparkles size={15}/>{busy?"Checking guidance…":"Get Gemini tips · "+nice(last.topic)}</button>}
 {error&&<p role="alert">{error}</p>}
 {gaps.length>0&&<details className="vpEstimate"><summary>Explore the remaining points <ChevronDown size={16}/></summary>
 <small>Select categories to see the upper limit if each earned full points. This does not change the saved score.</small>
 {gaps.map(([k,v])=><label key={k}><input type="checkbox" checked={selected.includes(k)} onChange={()=>choose(selected.includes(k)?selected.filter(i=>i!==k):[...selected,k])}/>{nice(k)} <b>+{points(v.maximum-v.points)}</b></label>)}
 <strong>Up to {points(r.preparedness_points+extra)} / 100 · +{extra} points</strong>
 <small>Some items need manual confirmation. A new upload can also lower the score.</small></details>}
 </section>}
 </div>
}
