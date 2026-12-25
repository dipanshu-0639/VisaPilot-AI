"""VisaPilot local Docker Desktop OCR helper. Run from the Phase 13B project root."""
from pathlib import Path
import argparse, ast, subprocess, sys, re, os

BASE = Path('compose.backend.yaml')
SRC = Path('backend/services/passport_ocr.py')
TARGET = '/app/backend/services/passport_ocr.py'
LITE = Path('deploy13b/passport_ocr_lite.py')
PYTHON = '/app/venv312/bin/python'
COMPOSE = ['docker','compose','-f',str(BASE)]
ENV = '    environment:\n      VISAPILOT_OCR_THREADS: "2"\n'
BIND = '      - ./deploy13b/passport_ocr_lite.py:'+TARGET+':ro\n'
ARGS = '''(device="cpu", cpu_threads=2, enable_mkldnn=False,
        use_doc_orientation_classify=False, use_doc_unwarping=False,
        use_textline_orientation=False, text_recognition_batch_size=1,
        text_detection_model_name="PP-OCRv5_mobile_det",
        text_recognition_model_name="PP-OCRv5_mobile_rec")'''
TEST = """
import sys, tempfile, os, re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, '/app/backend/services')
os.environ['PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK']='True'
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[name]='2'
from passport_ocr import extract_passport_text
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'sample.png'
    image=Image.new('RGB',(900,400),'white')
    ImageDraw.Draw(image).text((50,100),'VISAPILOT OCR TEST',fill='black',font=ImageFont.load_default(size=40))
    image.save(p)
    rows=extract_passport_text(p)
    if 'VISAPILOTOCRTEST' not in re.sub('[^A-Z]','',str(rows).upper()):
        raise SystemExit('Expected synthetic phrase was not found.')
    print('PASS - VisaPilot extraction read the synthetic text.')
"""
def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def patch(source):
    tree=ast.parse(source)
    calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and
           (getattr(n.func,'id',None)=='PaddleOCR' or getattr(n.func,'attr',None)=='PaddleOCR')]
    require(len(calls)==1,'Expected one PaddleOCR constructor. No change made.')
    n=calls[0]
    require(not n.args and all(k.arg is not None for k in n.keywords),
            'Custom positional or unpacked OCR arguments found. Review the constructor first.')
    data=source.encode()
    lines=data.splitlines(keepends=True)
    def end(node): return sum(map(len,lines[:node.end_lineno-1]))+node.end_col_offset
    result=(data[:end(n.func)]+ARGS.encode()+data[end(n):]).decode()
    compile(result,str(SRC),'exec')
    return result

def configure(s,undo=False):
    def change(t):
        if undo:
            require(t.count(ENV)==1 and t.count(BIND)==1,'Expected the Lite configuration.')
            return t.replace(ENV,'').replace(BIND,'')
        if ENV in t and BIND in t: return t
        anchor='    volumes:\n'
        require(t.count(anchor)==1 and '    environment:' not in t and TARGET not in t and
                '  api:\n' in t,'Unexpected Compose layout. No change made.')
        return t.replace(anchor,ENV+anchor+BIND)
    nl='\r\n' if '\r\n' in s else '\n'
    return change(s.replace('\r\n','\n')).replace('\n',nl)

def run(*args,capture=False):
    p=subprocess.run(COMPOSE+list(args),stdout=subprocess.PIPE if capture else None,check=True)
    return p.stdout if capture else None

def count():
    data=run('exec','-T','api','cat','/sys/fs/cgroup/memory.events',capture=True)
    return int(dict(x.split() for x in data.decode().splitlines())['oom_kill'])

def test():
    before=count()
    try:
        run('exec','-T','api','timeout','420',PYTHON,'-B','-u','-c',TEST)
    finally:
        after=count()
        print('Container oom_kill before / after:',before,after)
    require(before==after,'A memory kill occurred during the test.')

def start():
    run('up','-d','--no-build','--wait','--wait-timeout','120','api')

def write(path,data):
    tmp=path.with_name(path.name+'.lite-tmp')
    with tmp.open('xb') as f: f.write(data)
    os.replace(tmp,path)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('action',choices=['apply','undo','test'])
    action=ap.parse_args().action
    require(BASE.is_file() and SRC.is_file() and LITE.parent.is_dir(),'Run from VisaPilot-AI.')
    require(not any(p.is_symlink() for p in (BASE,LITE,SRC)), 'Unexpected linked file.')
    if action=='test': return test()
    old=BASE.read_bytes()
    new=configure(old.decode(),action=='undo').encode()
    if action=='undo':
        write(BASE,new)
        start()
        print('Original Docker OCR configuration restored. Lite copy is inactive.')
        return
    if old==new:
        start()
        return test()
    source=SRC.read_text(encoding='utf-8-sig')
    inside=run('exec','-T','api','cat',TARGET,capture=True).decode('utf-8-sig')
    require(inside.replace('\r\n','\n')==source,'Local OCR source differs from running Docker code. No change made.')
    lite=patch(source).encode()
    if LITE.exists(): require(LITE.read_bytes()==lite,'Existing Lite file differs. No change made.')
    else: write(LITE,lite)
    original=BASE.with_name('compose.backend.before-lite.yaml')
    if original.exists(): require(original.read_bytes()==old,'A different configuration backup exists.')
    else:
        with original.open('xb') as f: f.write(old)
    write(BASE,new)
    started=False
    try:
        run('config','--quiet')
        started=True
        start()
        test()
    except (Exception,KeyboardInterrupt):
        print('Lite check failed. Restoring the previous Compose configuration.')
        write(BASE,old)
        if started: start()
        raise
    print('Lite mode enabled. Check a fictional upright sample in the app.')
    print('Undo with python VisaPilot_OCR_Lite.py undo')
if __name__=='__main__':
    try: main()
    except subprocess.CalledProcessError as exc:
        sys.exit('Docker command failed (exit %s). See the error above.' % exc.returncode)
    except (OSError,RuntimeError,SyntaxError,ValueError,KeyError) as exc: sys.exit(str(exc))
