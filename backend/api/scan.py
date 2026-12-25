"""Local passport image endpoint. Run with one loopback Uvicorn worker."""
import json
import os
import subprocess
from time import monotonic
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request
from PIL import Image, ImageOps
from starlette.datastructures import UploadFile
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[2]
PYTHON = ROOT/'venv312'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
WORKER = Path(__file__).with_name('scan_worker.py')
MODULES = ('passport_ocr','passport_parser','mrz_parser','visa_rules_engine')
LIMIT = 10 * 1024 * 1024
MAX_BODY = LIMIT + 65536
SLOT = BoundedSemaphore(1)
router = APIRouter(prefix='/api/v1/passport',tags=['Passport'])
TEXT = ('country_code','nationality','passport_number','surname','given_name','gender',
        'date_of_birth','place_of_birth','date_of_issue','place_of_issue','date_of_expiry')


STAGES={'imports','ocr_import','parser_import','page_ocr','mrz_crop','mrz_check','parse','save','result_ready'}
CURRENT=None
LAST=None


def setting(key,default,minimum,maximum):
    try: value=int(os.getenv(key,str(default)))
    except ValueError: return default
    return max(minimum,min(maximum,value))


def phase(marker):
    try:
        lines=marker.read_text(encoding='ascii').splitlines()
        return next((line for line in reversed(lines) if line in STAGES),'starting')
    except (OSError,UnicodeError):
        return 'starting'


def progress():
    active=CURRENT
    if active is None: return LAST or {'state':'idle'}
    marker,start,timeout=active
    return dict(state='running',stage=phase(marker),elapsed_seconds=round(monotonic()-start,1),timeout_seconds=timeout)


@router.get('/status')
def status():
    """File presence and worker progress. This check does not load OCR."""
    missing = [name for name in MODULES if not (ROOT/'backend/services'/(name+'.py')).is_file()]
    if not PYTHON.is_file(): missing.append('venv312')
    if not WORKER.is_file(): missing.append('scan_worker')
    return {'configured': not missing, 'missing': missing, 'scan':progress()}


def recognize(path):
    if not status()['configured']:
        raise HTTPException(503,'Check /api/v1/passport/status and the venv312 interpreter.')
    output = path.with_suffix('.json')
    env = {k:v for k,v in os.environ.items() if k.upper() not in
           {'PYTHONHOME','PYTHONPATH','GEMINI_API_KEY','GOOGLE_API_KEY'}}
    global CURRENT,LAST
    env['PYTHONUTF8']='1'
    env['VIRTUAL_ENV']=str(ROOT/'venv312')
    env['PATH']=str(PYTHON.parent)+os.pathsep+env.get('PATH','')
    env.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK','True')
    for key in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        env[key]=str(setting('VISAPILOT_OCR_THREADS',4,1,16))
    timeout=setting('VISAPILOT_OCR_TIMEOUT',420,30,1800)
    marker=path.with_suffix('.stage')
    start=monotonic()
    CURRENT=(marker,start,timeout)
    state='failed'
    try:
        try:
            subprocess.run([str(PYTHON),'-B',str(WORKER),str(path),str(output)],
                cwd=ROOT,env=env,check=True,timeout=timeout,stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            step=phase(marker)
            if step!='result_ready' or not output.is_file():
                state='timeout'
                raise HTTPException(504,f'OCR timed out after {timeout}s at {step}.') from None
            state='shutdown_timeout'
        if output.stat().st_size>131072: raise ValueError()
        result=json.loads(output.read_text(encoding='utf-8'))
        if not isinstance(result,dict): raise ValueError()
        if state!='shutdown_timeout': state='worker_finished'
        return result
    except subprocess.CalledProcessError as e:
        if e.returncode==21:
            raise HTTPException(503,'OCR import failed. Check the venv312 dependencies.') from None
        raise HTTPException(502,'Local OCR failed at '+phase(marker)+'.') from None
    except (OSError,ValueError):
        raise HTTPException(502,'Could not read the local OCR result.') from None
    finally:
        LAST=dict(state=state,stage=phase(marker),elapsed_seconds=round(monotonic()-start,1),timeout_seconds=timeout)
        CURRENT=None


def process(blob):
    with TemporaryDirectory(prefix='vp-scan-') as tmp:
        path=Path(tmp)/'input.png'
        try:
            with Image.open(BytesIO(blob),formats=['JPEG','PNG','WEBP']) as img:
                if img.width*img.height>20_000_000 or max(img.size)>12000:
                    raise HTTPException(413,'Use an image up to 20 megapixels and 12000 pixels per side.')
                if getattr(img,'n_frames',1)!=1:
                    raise HTTPException(415,'Choose a single still image.')
                image=ImageOps.exif_transpose(img).convert('RGB')
                limit=setting('VISAPILOT_OCR_MAX_SIDE',2400,1200,12000)
                image.thumbnail((limit,limit),Image.Resampling.LANCZOS)
                image.info.clear()
                image.save(path,format='PNG',compress_level=1)
        except Image.DecompressionBombError:
            raise HTTPException(413,'Image dimensions too large.') from None
        except (ValueError,OSError,SyntaxError,OverflowError):
            raise HTTPException(415,'Choose a readable JPEG, PNG or WebP image.') from None
        raw=recognize(path)
    fields={k:raw[k].strip() for k in TEXT if isinstance(raw.get(k),str) and raw[k].strip()}
    if not any(k in fields for k in ('passport_number','given_name','surname')):
        raise HTTPException(422,'No usable passport identity fields found. Check image clarity.')
    missing=[k for k in ('passport_number','date_of_birth','date_of_expiry','nationality') if k not in fields]
    mrz=raw.get('mrz_valid')
    flags=[]
    if mrz is not True: flags.append('mrz_unverified')
    if raw.get('conflicting_fields'): flags.append('conflicting_fields')
    if raw.get('missing_fields') or missing: flags.append('missing_fields')
    if raw.get('requires_manual_review') is not False: flags.append('parser_review')
    if raw.get('is_expired') is True: flags.append('expired')
    return {'fields':fields,'mrz_valid':mrz if isinstance(mrz,bool) else None,
            'missing_core_fields':missing,'flags':flags,'requires_manual_review':True,
            'notice':'Compare every value with the original. OCR does not establish authenticity.'}


@router.post('/scan',openapi_extra={'requestBody':{'required':True,'content':{
    'multipart/form-data':{'schema':{'type':'object','required':['file'],'properties':{
        'file':{'type':'string','format':'binary','description':'One JPEG, PNG or WebP, max 10 MiB'}}}}}}})
async def scan(request: Request):
    """Extract selected fields from one local test image using venv312."""
    origin=request.headers.get('origin')
    if origin and origin!=str(request.base_url).rstrip('/'):
        raise HTTPException(403,'Use same-origin local Swagger UI.')
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='multipart/form-data':
        raise HTTPException(415,'Send multipart/form-data with a file field.')
    if not SLOT.acquire(blocking=False):
        raise HTTPException(429,'Another scan is running. Retry shortly.')
    try:
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>MAX_BODY:
                raise HTTPException(413,'Upload too large.')
            data.extend(chunk)
        async def receive():
            return {'type':'http.request','body':bytes(data),'more_body':False}
        bounded=Request(request.scope,receive)
        try:
            async with bounded.form(max_files=1,max_fields=0) as form:
                file=form.get('file')
                if not isinstance(file,UploadFile):
                    raise HTTPException(422,'Choose a file using the file field.')
                blob=await file.read(LIMIT+1)
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400,'Invalid multipart upload. Send one file only.') from None
        if len(blob)>LIMIT: raise HTTPException(413,'Maximum file size is 10 MiB.')
        if not blob: raise HTTPException(422,'Empty file.')
        return await run_in_threadpool(process,blob)
    finally:
        SLOT.release()
