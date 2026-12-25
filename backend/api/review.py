"""Bounded multipart endpoints for the local VisaPilot development server."""
import json
import os
import subprocess
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi import APIRouter, HTTPException, Request
from PIL import Image, ImageOps
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from . import scan

router=APIRouter(prefix='/api/v1')
WORKER=Path(__file__).with_name('review_worker.py')
COUNTRIES=['Japan','Singapore','Thailand','UAE']
MAX_FILES=6
MAX_FILE=10*1024*1024
MAX_TOTAL=25*1024*1024


def schema(mode):
    binary={'type':'string','format':'binary'}
    fields={}
    if mode!='classify':
        fields['destination']={'type':'string','enum':COUNTRIES}
    if mode=='verify':
        fields['full_name']={'type':'string','description':'Name to compare, e.g. Tara Sample'}
        for k in ('arrival','departure'):
            fields[k]={'type':'string','format':'date','description':'YYYY-MM-DD'}
    if mode=='photo':
        fields['file']=binary
    else:
        fields['files']={'type':'array','minItems':1,'maxItems':MAX_FILES,'items':binary}
    return {'requestBody':{'required':True,'content':{'multipart/form-data':{
        'schema':{'type':'object','required':list(fields),'properties':fields}}}}}


def check_params(mode,params):
    required={'photo':{'destination'},'classify':set(),
              'verify':{'destination','full_name','arrival','departure'}}[mode]
    if set(params)!=required:
        raise HTTPException(422,'Check the required form fields.')
    if 'destination' in params and params['destination'] not in COUNTRIES:
        raise HTTPException(422,'Choose Japan, Singapore, Thailand or UAE.')
    if mode=='verify':
        name=params['full_name']
        if not name or len(name)>160 or not name.isascii() or not name.isprintable() or not any(c.isalpha() for c in name):
            raise HTTPException(422,'Use the full Latin-letter passport name.')
        try:
            start,end=(date.fromisoformat(params[k]) for k in ('arrival','departure'))
            if end<start: raise ValueError()
        except ValueError:
            raise HTTPException(422,'Use YYYY-MM-DD dates in trip order.') from None
        params.update(arrival=start.isoformat(),departure=end.isoformat())


def store(folder,index,blob,mode):
    target=folder/f'{index:02d}'
    if blob.startswith(b'%PDF-') and mode!='photo':
        target.with_suffix('.pdf').write_bytes(blob)
        return
    try:
        with Image.open(BytesIO(blob),formats=['PNG','JPEG','WEBP']) as im:
            if im.width*im.height>20_000_000 or max(im.size)>12000:
                raise HTTPException(413,'Image exceeds 20 megapixels or 12000 pixels per side.')
            if getattr(im,'n_frames',1)!=1:
                raise HTTPException(415,'Only single still images are supported.')
            image=ImageOps.exif_transpose(im).convert('RGB')
            if mode!='photo':
                image.thumbnail((2400,2400),Image.Resampling.LANCZOS)
            image.info.clear()
            dest=target.with_suffix('.png')
            image.save(dest,format='PNG',compress_level=1)
            if dest.stat().st_size>20*1024*1024:
                raise HTTPException(413,'Decoded image is too large. Choose a smaller image.')
    except Image.DecompressionBombError:
        raise HTTPException(413,'Image too large.') from None
    except (ValueError,SyntaxError,OSError,OverflowError):
        raise HTTPException(415,f'File {index} is not a supported image or document.') from None


def run(mode,params,blobs):
    if not scan.PYTHON.is_file() or not WORKER.is_file():
        raise HTTPException(503,'Check venv312 and the Phase 9C worker.')
    with TemporaryDirectory(prefix='vp-review-') as tmp:
        work=Path(tmp)
        folder=work/'files'
        folder.mkdir()
        for index,blob in enumerate(blobs,1):
            store(folder,index,blob,mode)
        env={k:v for k,v in os.environ.items() if k.upper() not in
             {'PYTHONPATH','PYTHONHOME','GOOGLE_API_KEY','GEMINI_API_KEY'}}
        env.update(VIRTUAL_ENV=str(scan.ROOT/'venv312'),PYTHONUTF8='1',
                   PATH=str(scan.PYTHON.parent)+os.pathsep+env.get('PATH',''))
        env.setdefault('PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK','True')
        for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
            env[k]=str(scan.setting('VISAPILOT_OCR_THREADS',4,1,16))
        try:
            subprocess.run([str(scan.PYTHON),'-B',str(WORKER),mode,str(work)],
                input=json.dumps(params).encode(),cwd=scan.ROOT,env=env,check=True,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                timeout=90 if mode=='photo' else scan.setting('VISAPILOT_REVIEW_TIMEOUT',600,30,1800))
            return json.loads((work/'out.json').read_text(encoding='utf-8'))
        except subprocess.TimeoutExpired:
            raise HTTPException(504,'Review timed out. Retry with fewer or smaller files.') from None
        except subprocess.CalledProcessError as e:
            if e.returncode==21: raise HTTPException(503,'Check venv312 dependencies.') from None
            if e.returncode==22: raise HTTPException(422,'Check input and local rule files.') from None
            raise HTTPException(502,'Local verification worker failed.') from None
        except (OSError,ValueError):
            raise HTTPException(502,'Unable to read local verification results.') from None


async def handle(request,mode):
    origin=request.headers.get('origin')
    if origin and origin!=str(request.base_url).rstrip('/'):
        raise HTTPException(403,'Use local same-origin Swagger UI.')
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='multipart/form-data':
        raise HTTPException(415,'Use multipart/form-data.')
    if not scan.SLOT.acquire(blocking=False):
        raise HTTPException(429,'Another review or OCR scan is active.')
    try:
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>MAX_TOTAL+65536:
                raise HTTPException(413,'Total upload exceeds 25 MiB.')
            data.extend(block)
        async def receive():
            return {'type':'http.request','body':bytes(data),'more_body':False}
        params,blobs={},[]
        file_key='file' if mode=='photo' else 'files'
        try:
            async with Request(request.scope,receive).form(max_files=1 if mode=='photo' else MAX_FILES,
                      max_fields=4,max_part_size=2048) as form:
                for key,v in form.multi_items():
                    if isinstance(v,UploadFile):
                        if key!=file_key: raise HTTPException(422,'Use field '+file_key)
                        blob=await v.read(MAX_FILE+1)
                        if not blob: raise HTTPException(422,'Empty file.')
                        if len(blob)>MAX_FILE: raise HTTPException(413,'Each file must be at most 10 MiB.')
                        blobs.append(blob)
                    elif key in params:
                        raise HTTPException(422,'Duplicate field.')
                    else:
                        params[key]=v.strip()
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(400,'Invalid upload. Use one photo or up to six documents.') from None
        if not blobs: raise HTTPException(422,'Select a file.')
        if sum(map(len,blobs))>MAX_TOTAL: raise HTTPException(413,'Total exceeds 25 MiB.')
        check_params(mode,params)
        return await run_in_threadpool(run,mode,params,blobs)
    finally:
        scan.SLOT.release()


@router.post('/documents/classify',tags=['Documents'],openapi_extra=schema('classify'))
async def classify(request:Request):
    """Classify 1-6 PDFs or still images. Index 1 is the first upload."""
    return await handle(request,'classify')


@router.post('/documents/verify',tags=['Documents'],openapi_extra=schema('verify'))
async def verify(request:Request):
    """Compare English document text with the supplied name and trip dates. Manual review required."""
    return await handle(request,'verify')


@router.post('/photo/validate',tags=['Photo'],openapi_extra=schema('photo'))
async def validate_photo(request:Request):
    """Check one JPEG, PNG or WebP portrait against a local country profile."""
    return await handle(request,'photo')
