"""Phase 13D. Local evaluation only. No credentials or passport files needed.
Run with your dedicated MLflow interpreter: python VisaPilot_MLflow.py run
Start dashboard: python VisaPilot_MLflow.py ui
Optional comparison: python VisaPilot_MLflow.py compare
"""
import argparse, hashlib, json, os, statistics, subprocess, sys, time
from pathlib import Path

MARK="VP_RESULT="
DATA=Path.home()/"VisaPilot-Experiments"
DB="sqlite:///visapilot.db"
QUESTIONS=[
 ("passport","How long must my passport remain valid?"),
 ("fees","What is the application fee?"),
 ("processing","How many working days does processing take?"),
 ("photo","What size photograph do I need?"),
 ("finance","Do I need bank statements or income proof?"),
 ("insurance","Is travel insurance required?"),
 ("documents","Which documents should I submit?"),
 ("application","Where should I apply?"),
]
CASES=[("VISAPILOT OCR TEST",40),("SAMPLE TRAVELLER",32),
       ("DEMO 801274",38),("TEST DATE 2027",28),("SYNTHETIC TEXT",22)]
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()[:16]

def ocr():
    import tempfile,re
    from PIL import Image,ImageDraw,ImageFont
    sys.path.insert(0,"/app/backend/services")
    source=Path("/app/backend/services/passport_ocr.py").read_text(encoding="utf-8-sig")
    if not all(s in source for s in ["PP-OCRv5_mobile_det","PP-OCRv5_mobile_rec"]):
        raise RuntimeError("Lite OCR configuration not found. Skipping to avoid memory pressure.")
    start=time.perf_counter()
    from passport_ocr import extract_passport_text
    init=time.perf_counter()-start
    def norm(t): return re.sub("[^A-Z0-9]","",t.upper())
    def strings(value):
        if isinstance(value,str): yield value
        elif isinstance(value,dict):
            for v in value.values(): yield from strings(v)
        elif isinstance(value,(tuple,list)):
            for v in value: yield from strings(v)
    times=[]; scores={}
    with tempfile.TemporaryDirectory() as d:
        img=Path(d)/"generated.png"
        for i,(label,size) in enumerate(CASES,1):
            canvas=Image.new("RGB",(900,400),"white")
            ImageDraw.Draw(canvas).text((50,100),label,fill="black",font=ImageFont.load_default(size=size))
            canvas.save(img)
            t=time.perf_counter()
            rows=extract_passport_text(img)
            times.append((time.perf_counter()-t)*1000)
            scores[f"sample_{i}_hit"]=int(norm(label) in norm(" ".join(strings(rows))))
    return (dict(model="PP-OCRv5 mobile",samples=len(CASES),fixture=digest(CASES),
                 source=digest(source),match="normalized phrase present"),
            dict(phrase_hit_rate=sum(scores.values())/len(CASES),median_ms=statistics.median(times),
                 first_scan_ms=times[0],import_seconds=init,**scores))

def retrieval(semantic):
    from backend.api.chat_worker import store
    times=[]; scores={}; corpus=[]
    for country in ["japan","singapore","thailand","uae"]:
        index=store(country,semantic)
        if semantic and index.encoder.model is None:
            raise RuntimeError("MiniLM unavailable. No fallback score recorded as semantic.")
        topics={doc.metadata["topic"] for doc in index.docs}
        corpus.extend((country,d.metadata["topic"],d.page_content) for d in index.docs)
        for expected,question in QUESTIONS:
            if expected not in topics: raise RuntimeError("Missing guide topic "+country+"/"+expected)
            t=time.perf_counter()
            # No gold topic is passed into the retriever.
            picked=index.search(question,[])
            times.append((time.perf_counter()-t)*1000)
            scores[country+"_"+expected]=int(bool(picked) and picked[0].metadata["topic"]==expected)
        if hasattr(store,"cache_clear"): store.cache_clear()
        del index
    return (dict(encoder="MiniLM + TF-IDF" if semantic else "TF-IDF",index="FAISS",
                 corpus=digest(corpus),questions=digest(QUESTIONS),cases=len(scores),topic_hints=False),
            dict(first_topic_hit_rate=sum(scores.values())/len(scores),median_ms=statistics.median(times),
                 **{country+"_hit_rate":sum(v for k,v in scores.items() if k.startswith(country+"_"))/len(QUESTIONS)
                     for country in ["japan","singapore","thailand","uae"]},**scores))

def worker(mode):
    import resource
    for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"): os.environ[k]="2"
    os.environ["PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK"]="True"
    sys.path.insert(0,"/app")
    params,metrics=ocr() if mode=="ocr" else retrieval(mode=="hybrid")
    metrics["worker_peak_rss_mib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    print(MARK+json.dumps([params,metrics]),flush=True)

def evaluate(mode,script):
    interpreter="venv312" if mode=="ocr" else ".venv-rag"
    cmd=["docker","exec","-i","-w","/app","visapilot13b-api-1",
         "/app/"+interpreter+"/bin/python","-B","-","worker",mode]
    p=subprocess.run(cmd,input=script,stdout=subprocess.PIPE)
    if p.returncode:raise RuntimeError("Docker worker exited with code "+str(p.returncode))
    lines=[s for s in p.stdout.decode(errors="replace").splitlines() if s.startswith(MARK)]
    if not lines: raise RuntimeError("No evaluation result received")
    return json.loads(lines[-1][len(MARK):])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["run","ocr","rag","compare","ui"])
    action=parser.parse_args().action
    script=Path(__file__).resolve().read_bytes()
    DATA.mkdir(exist_ok=True)
    os.chdir(DATA)
    for k in list(os.environ):
        if k.startswith("MLFLOW_"):del os.environ[k]
    os.environ["MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR"]="false"
    if action=="ui":
        return subprocess.call([sys.executable,"-m","mlflow","ui","--backend-store-uri",DB,
                                "--host","127.0.0.1","--port","5000"])
    import mlflow
    mlflow.set_tracking_uri(DB)
    modes={"run":["rag","ocr"],"ocr":["ocr"],"rag":["rag"],"compare":["rag","hybrid"]}[action]
    failed=False
    for mode in modes:
        print("Evaluating",mode,flush=True)
        try:
            mlflow.set_experiment("VisaPilot OCR" if mode=="ocr" else "VisaPilot Retrieval")
            with mlflow.start_run(run_name={"ocr":"Mobile synthetic","rag":"TF-IDF","hybrid":"Hybrid MiniLM"}[mode]):
                mlflow.log_param("benchmark","13D.1")
                params,metrics=evaluate(mode,script)
                mlflow.log_params(params)
                mlflow.log_metrics(metrics)
                key="phrase_hit_rate" if mode=="ocr" else "first_topic_hit_rate"
                print(f"{key} = {metrics[key]:.1%}, median = {metrics['median_ms']:.1f} ms, peak worker RSS = {metrics['worker_peak_rss_mib']:.1f} MiB")
        except Exception as e:
            failed=True
            print("FAILED:",mode,str(e),file=sys.stderr)
    print("Results folder:",DATA)
    return int(failed)
if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="worker": worker(sys.argv[2])
    else: sys.exit(main())
