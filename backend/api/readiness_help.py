"""Generate a local checklist report and select public evidence for optional summaries."""
from base64 import b64encode
from datetime import date
import json
from pathlib import Path
from typing import Literal, get_args

Topic = Literal["name","dates","photo","passport","documents","finance","insurance","trip"]
GUIDES = Path(__file__).resolve().parents[2]/"data"/"visa_guides"
HELP = {
    "name": ("documents","Compare the traveller name on the original with the passport. If the issuer recorded a different name, ask them for a corrected copy. If the original matches, check the scan and spelling."),
    "dates": ("documents","Compare arrival and return dates with the booked itinerary. A partial stay or overnight flight can explain a difference. Correct the saved trip if needed or contact the booking provider about an error."),
    "photo": ("photo","Upload a separate portrait. Check image quality, crop, lighting and the number of faces. Use a clear original and review the destination guidance."),
    "passport": ("passport","Check the expiry, names and machine-readable lines against the photo page. Rescan without glare and include every edge. Resolve discrepancies before checking supporting documents."),
    "documents": ("documents","Compare outstanding items with the checklist. Supply legible copies, then rerun the full set together. Some checklist items require manual confirmation."),
    "finance": ("finance","Check the account holder and statement period on the original. If the account holder is a sponsor, confirm the evidence needed for that situation. Never change a statement yourself."),
    "insurance": ("insurance","Check the insured name and travel period on the original policy. Contact the insurer if a correction is needed."),
    "trip": ("stay","Check the actual arrival and departure dates in the application. Review any stay-length warnings before rerunning the check."),
}
def guide(country,topic,cloud,send):
    # This function accepts no OCR, question, filenames, scores or user details.
    if country not in ("Japan","Thailand","Singapore","UAE") or topic not in get_args(Topic):
        raise ValueError("Unsupported topic")
    key,step=HELP[topic]
    data=json.loads((GUIDES/(country.lower()+".json")).read_text(encoding="utf-8-sig"))
    note=next((n for n in data["notes"] if n["topic"]==key),None)
    if not note or data["country"]!=country.lower():
        raise ValueError("Guide missing")
    urls=[s for s in note["sources"] if s.startswith("https://")]
    if not urls:
        raise ValueError("Source missing")
    evidence=step+" [S1]\n"+note["body"]+" [S2]"
    result=dict(provider="local",answer=evidence,checked=data["checked"],sources=urls)
    if cloud:
        out=send(dict(guide=True,destination=country,category="Tourism checklist review",
                      focus=topic+" correction. S1 is an app reminder, S2 is a guide excerpt. Keep the two separate.",
                      evidence=evidence))
        if out.get("summary"):
            result.update(provider="gemini",summary=out["summary"])
        else:
            result["fallback"]=out.get("reason","Gemini unavailable. Showing local notes.")
    return result

def points(n):
    return f"{n:.2f}".rstrip("0").rstrip(".")

def report_pdf(r):
    import pymupdf as pdf
    import textwrap
    ink=(.05,.19,.24)
    teal=(.0,.41,.37)
    gray=(.29,.38,.41)
    def clean(s):
        return str(s).replace("_"," ").replace("’","'").replace("–","-").encode("latin-1","replace").decode("latin-1")
    with pdf.open() as doc:
        def page():
            nonlocal p,y
            p=doc.new_page(width=595,height=842)
            p.draw_rect((0,0,595,72),fill=ink,color=ink)
            p.insert_text((36,44),"VisaPilot   /   Readiness report",fontname="hebo",fontsize=19,color=(1,1,1))
            p.insert_text((446,43),date.today().isoformat(),fontsize=11,color=(1,1,1))
            p.draw_line((36,793),(559,793),color=teal)
            p.insert_text((36,813),"Checklist only  /  Review originals manually  /  No approval prediction",fontsize=9,color=gray)
            p.insert_text((528,813),str(len(doc)),fontsize=9,color=gray)
            y=100
        def room(h):
            if y+h>780: page()
        def line(text,bold=False):
            nonlocal y
            for bit in textwrap.wrap(clean(text),width=70 if bold else 86):
                room(20)
                p.insert_text((36,y),bit,fontsize=11 if bold else 10,fontname="hebo" if bold else "helv",color=ink)
                y+=16
        def heading(s):
            nonlocal y
            room(60);y+=12
            p.insert_text((36,y),s,fontname="hebo",fontsize=13,color=teal)
            y+=20
        p=None
        y=0
        page()
        score=r["preparedness_points"]
        demo=r["passport_source"]=="synthetic_demo"
        line(r["destination"]+"   /   "+("Sample passport" if demo else "Passport scan")+"   /   Rules checked "+r["rules_checked"],True)
        y+=8
        p.insert_text((36,y+9),points(score)+" / 100",fontname="hebo",fontsize=23,color=teal)
        p.insert_text((195,y+7),points(100-score)+" unearned points across the checklist",fontsize=11,color=gray)
        y+=39
        for key,v in r["breakdown"].items():
            n,m=v["points"],v["maximum"]
            p.insert_text((36,y),clean(key).capitalize(),fontsize=10,color=ink)
            p.draw_line((207,y-4),(426,y-4),color=(.89,.94,.93),width=7)
            if n:p.draw_line((207,y-4),(207+219*n/m,y-4),color=teal,width=7)
            p.insert_text((446,y),f"{points(n)} / {m}    (+{points(m-n)} max)",fontsize=9,color=ink)
            y+=23
        line("The maximum gain assumes full points in each category. Adding files can raise or lower your score. Check the originals manually.")
        heading("Screening results")
        line("Passport - "+(", ".join(r["scan_flags"]) or "no scan flags"))
        line("Portrait - "+r["photo_screen"])
        for row in r["document_results"]:
            line(f"File {row['index']} / {row['type']} - "+(", ".join(row["flags"]) or "no flags detected"))
        heading("Outstanding items")
        line(", ".join(r["outstanding"]) or "No outstanding items detected.")
        heading("What to check next")
        steps=list(r["issues"])+list(r["photo_hints"])
        if r["scan_flags"]:steps.insert(0,HELP["passport"][1])
        for row in r["document_results"]:
            for flag in row["flags"]:
                steps.append(HELP["name" if flag.startswith("name") else "dates" if flag.startswith(("arrival","return")) else "documents"][1])
        if r["photo_screen"]=="not_checked":steps.append(HELP["photo"][1])
        if r["outstanding"]:steps.append(HELP["documents"][1])
        for i,text in enumerate(dict.fromkeys(steps+r["manual_checks"]),1):
            line(str(i)+". "+text)
        return b64encode(doc.tobytes(garbage=3,deflate=True)).decode("ascii")
