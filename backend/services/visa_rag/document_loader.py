"""Use only the selected country's rules and curated public knowledge folder."""
import json
from pathlib import Path
import pymupdf
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parents[3]
COUNTRIES = ('japan','singapore','thailand','uae')


def load(country, root=ROOT):
    if country not in COUNTRIES:
        raise ValueError("Unsupported destination")
    base = root / "data"
    def profile(folder):
        return json.loads((base / folder / (country+".json")).read_text(encoding="utf-8-sig"))
    r, p = profile("visa_rules"), profile("photo_rules")
    documents = []
    def add(topic, text, source, public=True):
        documents.append(Document(page_content=text, metadata=dict(
            country=country, topic=topic, source=source, cloud=public)))
    ref = " | ".join(r["sources"])
    common = f"{country.upper()} tourism from India, ordinary Indian passport. {r['route']}. Snapshot {r['checked']}. "
    add("documents", common+"Planning checklist: "+", ".join(x.replace("_"," ") for x in r["checklist"])+
        ". "+" ".join(r["review"]),ref)
    months = r["months_from_entry"]
    expiry = (f"Screen for {months} months from arrival." if months else
              "Check validity through departure. Additional buffer unknown, confirm with the mission.")
    add("passport",common+"Passport validity and expiry: "+expiry,ref)
    limits = ", ".join(map(str,r["stay_options_days"]))
    add("stay",common+("Stay options or ceilings in days: "+limits+". " if limits else "No fixed stay modeled. ")+
        " ".join(r["review"]),ref)
    add("route",common+" ".join(r["review"]),ref)
    dimensions = " ".join(k+" (width x height): "+" x ".join(map(str,p[k]))
                          for k in ("pixels","print_mm") if k in p)
    add("photo",f"{country.upper()} photo guidelines, {p['checked']}. "+p["scope"]+" "+dimensions,p["source"])
    folder = base / "knowledge_base" / country
    if folder.is_symlink():
        raise ValueError("Use a local knowledge folder")
    for path in sorted(folder.glob("*")):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in (".txt",".md",".pdf"):
            continue
        if path.stat().st_size > 15*1024*1024:
            raise ValueError("Reference file exceeds 15 MiB")
        if path.suffix.lower()==".pdf":
            with pymupdf.open(path) as pdf:
                if pdf.needs_pass or len(pdf)>150:
                    raise ValueError("Locked or oversized PDF")
                for i,page in enumerate(pdf,1):
                    text = page.get_text().strip()
                    if text:
                        add("reference",text,f"{path.name} p.{i}",False)
        else:
            text=path.read_text(encoding="utf-8-sig").strip()
            if text:
                add("reference",text,path.name,False)
    splitter = RecursiveCharacterTextSplitter(chunk_size=900,chunk_overlap=100)
    return splitter.split_documents(documents)
