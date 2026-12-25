"""Phase 9D local planning endpoints. No application submission or server-side PDF archive."""
from datetime import date
from typing import Literal
from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from . import scan, review
from ..services import readiness_engine, visa_rules_engine as rules, form_generator as base

from fastapi.routing import APIRoute
from fastapi.exceptions import RequestValidationError


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handler=super().get_route_handler()
        async def safe(request):
            try:
                return await handler(request)
            except RequestValidationError:
                raise HTTPException(422,'Check the request format, destination, dates and input types.') from None
        return safe


router=APIRouter(prefix='/api/v1',route_class=PrivateRoute)
Country=Literal['Japan','Singapore','Thailand','UAE']
binary={'type':'string','format':'binary'}
parts={
    'destination':{'type':'string','enum':review.COUNTRIES},
    'arrival':{'type':'string','format':'date','description':'YYYY-MM-DD'},
    'departure':{'type':'string','format':'date','description':'YYYY-MM-DD'},
    'mode':{'type':'string','enum':['sample','scan'],'description':'Sample uses Tara Sample. Scan requires a passport image.'},
    'passport':binary,'photo':binary,
    'files':{'type':'array','items':binary,'maxItems':6,'description':'Optional supporting PDFs or images'}
}
schema={'requestBody':{'required':True,'content':{'multipart/form-data':{'schema':{
    'type':'object','required':['destination','arrival','departure','mode'],'properties':parts}}}}}


def dates(start,end):
    if not (date.today()<=start<=end and end.year<9999):
        raise HTTPException(422,'Use upcoming dates in trip order.')


def score(params,uploads,linked=False):
    mode=params['mode']
    country=params['destination']
    if mode=='sample':
        passport=dict(base.DEMO,given_name='Tara',surname='Sample')
        flags=[]
    else:
        result=scan.process(uploads['passport'][0])
        flags=result['flags']
        passport=dict(result['fields'],mrz_valid=result['mrz_valid'],
                      missing_fields=result['missing_core_fields'],
                      requires_manual_review=bool(flags),is_expired='expired' in flags)
    name=' '.join(passport.get(k,'') for k in ('given_name','surname')).strip()
    if not name or not passport.get('passport_number') or not passport.get('date_of_expiry'):
        raise HTTPException(422,'Review the scanned name, passport number and expiry.')
    given=dict(destination=country,arrival=params['arrival'],departure=params['departure'],full_name=name)
    review.check_params('verify',given)
    try:
        report=rules.evaluate(passport,country,given['arrival'],given['departure'])
    except (ValueError,OverflowError):
        raise HTTPException(422,'Check Indian ordinary passport scope, trip dates and expiry.') from None
    candidates=[]
    files=[]
    if uploads['files']:
        docs=review.run('verify',given,uploads['files'])
        files=docs['files']
        if not flags:
            candidates.extend(docs['candidate_documents'])
    if not flags:
        candidates.append('passport')
    report.update(candidate_documents=candidates,files=files)
    photo = None
    if uploads['photo']:
        try:
            photo = review.run('photo', {'destination':country}, uploads['photo'])
        except HTTPException as exc:
            if not linked or exc.status_code not in (502,503,504):
                raise
            photo = dict(status='unavailable', suggestions={
                'worker':'Portrait check unavailable. Check OpenCV and the face detector in venv312, then retry.'})
    out=readiness_engine.score(passport,report,photo)
    out.update(passport_source='synthetic_demo' if mode=='sample' else 'image',
               scan_flags=flags,issues=report['issues'],documents_checked=len(files),
               requires_manual_review=True)
    if linked:
        # Keep short classifications tied to upload order. No filenames or OCR text.
        out["document_results"] = [
            dict(index=i, type=row["type"], flags=row.get("flags", []))
            for i,row in enumerate(files,1)
        ]
        out["photo_hints"] = list(photo.get("suggestions",{}).values()) if photo else []
        out["matched_items"] = [k for k in report["checklist"] if k not in out["outstanding"]]
        from .readiness_help import report_pdf
        from .main import PDF_LOCK
        try:
            with PDF_LOCK:
                out["report_pdf"] = report_pdf(out)
        except (ValueError, RuntimeError, KeyError, OSError, ImportError):
            out["report_pdf"] = None
        return out, [item["type"] for item in files]
    return out


@router.post('/readiness',tags=['Readiness'],openapi_extra=schema)
async def readiness(request: Request):
    """Checklist points only. Use sample for Tara Sample, or scan with a passport image.
    Attach the portrait separately from supporting documents. Leave unused uploads empty."""
    return await run_readiness(request)


async def run_readiness(request,trip=None):
    if request.headers.get('origin') not in (None,str(request.base_url).rstrip('/')):
        raise HTTPException(403,'Use same-origin Swagger UI.')
    if request.headers.get('content-type','').split(';')[0].strip().lower()!='multipart/form-data':
        raise HTTPException(415,'Use multipart/form-data.')
    if not scan.SLOT.acquire(blocking=False):
        raise HTTPException(429,'Another scan or review is active.')
    try:
        data=bytearray()
        async for block in request.stream():
            if len(data)+len(block)>review.MAX_TOTAL+65536:
                raise HTTPException(413,'Maximum combined file size is 25 MiB.')
            data.extend(block)
        async def receive():
            return {'type':'http.request','body':bytes(data),'more_body':False}
        params={}
        uploads={'files':[],'photo':[],'passport':[]}
        total=0
        try:
            async with Request(request.scope,receive).form(max_files=8,max_fields=8,max_part_size=1024) as form:
                for key,v in form.multi_items():
                    if key in uploads:
                        if isinstance(v,str) and v=='': continue
                        if not isinstance(v,UploadFile): raise HTTPException(422,'Select valid files.')
                        if not v.filename and not v.size: continue
                        if len(uploads[key])>=(6 if key=='files' else 1):
                            raise HTTPException(422,'One passport, one portrait and up to six supporting files.')
                        blob=await v.read(review.MAX_FILE+1)
                        total+=len(blob)
                        if not blob: raise HTTPException(422,'Empty upload.')
                        if len(blob)>review.MAX_FILE or total>review.MAX_TOTAL:
                            raise HTTPException(413,'Limit 10 MiB per file, 25 MiB total.')
                        uploads[key].append(blob)
                    elif key in parts and isinstance(v,str) and key not in params:
                        params[key]=v.strip()
                    else:
                        raise HTTPException(422,'Unexpected or duplicated form field.')
        except HTTPException: raise
        except Exception:
            raise HTTPException(400,'Check multipart fields and file count.') from None
        if trip is not None:
            if set(params) - {'mode'}:
                raise HTTPException(422,'Edit trip details on the application instead.')
            params.update(destination=trip[0],arrival=trip[1].isoformat(),departure=trip[2].isoformat())
        mode=params.get('mode')
        if mode not in ('scan','sample') or params.get('destination') not in review.COUNTRIES:
            raise HTTPException(422,'Select a mode and destination.')
        if bool(uploads['passport'])!=(mode=='scan'):
            raise HTTPException(422,'Supply a passport only in scan mode. Scan requires a passport.')
        try:
            start,end=(date.fromisoformat(params[k]) for k in ('arrival','departure'))
        except (KeyError,ValueError):
            raise HTTPException(422,'Enter arrival and departure in YYYY-MM-DD format.') from None
        dates(start,end)
        params.update(arrival=start.isoformat(),departure=end.isoformat())
        return await run_in_threadpool(score,params,uploads,trip is not None)
    finally:
        scan.SLOT.release()


class Draft(BaseModel):
    model_config=ConfigDict(extra='forbid',json_schema_extra={'example':{
        'destination':'Japan','arrival':'2027-03-15','departure':'2027-03-25',
        'mode':'sample','reviewed':False,'details':{}}})
    destination: Country
    arrival: date
    departure: date
    mode: Literal['sample','reviewed']
    reviewed: StrictBool=False
    fields: dict[str,str]=Field(default_factory=dict,max_length=15,
        description='In reviewed mode use only the fields object from passport/scan.')
    details: dict[str,str]=Field(default_factory=dict,max_length=45,
        description='Optional country-specific details. For a worksheet use accommodation, email and phone.')


def make_pdf(req,worksheet):
    from .main import PDF_LOCK
    dates(req.arrival,req.departure)
    start,end=req.arrival.isoformat(),req.departure.isoformat()
    country=req.destination
    demo=req.mode=='sample'
    if demo:
        if req.fields or req.details:
            raise HTTPException(422,'Sample mode uses fictional data only. Remove fields and details.')
        src=dict(base.DEMO)
    else:
        if not req.reviewed or not req.fields:
            raise HTTPException(422,'Check the passport fields and set reviewed to true.')
        if set(req.fields)-set(scan.TEXT)-{'address'}:
            raise HTTPException(422,'Use only passport scan fields and optional address.')
        src={k:v.strip() for k,v in req.fields.items()}
        if src.get('nationality','').upper() not in ('IND','INDIA','INDIAN') or src.get('country_code','IND').upper()!='IND':
            raise HTTPException(422,'Supported profile: Indian ordinary passports, tourism.')
        if not (src.get('passport_number') and (src.get('surname') or src.get('given_name'))):
            raise HTTPException(422,'Missing passport name or number.')
        try:
            born,issued,expiry=[date.fromisoformat(src[k]) for k in ('date_of_birth','date_of_issue','date_of_expiry')]
            if not born<issued<=req.arrival<=req.departure<=expiry: raise ValueError()
        except (KeyError,ValueError):
            raise HTTPException(422,'Check birth, issue, trip and expiry dates.') from None
        src['requires_manual_review']=True
    if any(len(v)>512 or not v.isascii() or (v and not v.isprintable()) for v in [*req.fields.values(),*req.details.values()]):
        raise HTTPException(422,'Use short single-line values and Latin passport spelling.')
    src.update(arrival=start,departure=end)
    try:
        with PDF_LOCK:
            if worksheet:
                values,issues=base.prepare(src,country,start,end,req.details)
                blob=base.render(values,issues,demo)
                kind='worksheet'
            elif country=='Japan':
                from ..services import japan_form as jp
                blob=jp.render(jp.TEMPLATE.read_bytes(),jp.prepare(src,req.details),demo)
                kind='application-draft'
            elif country=='Singapore':
                from ..services import singapore_form as sg
                values=sg.prepare(src,sg.SAMPLE if demo else req.details)
                blob=sg.render(sg.TEMPLATE.read_bytes(),values,demo)
                kind='application-draft'
            else:
                from ..services import travel_prep as prep
                blob=prep.render(prep.plan(country,src,start,end,req.details),demo)
                kind='preparation'
    except (OSError,ImportError,RuntimeError):
        raise HTTPException(503,'Check the Phase 8 service and template files.') from None
    except ValueError:
        raise HTTPException(422,'Check field lengths, details keys, dates and template version.') from None
    filename=f"{'demo' if demo else 'review'}-{country.lower()}-{kind}.pdf"
    return Response(blob,media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="{filename}"',
        'Cache-Control':'no-store','X-Document-Type':kind})


pdf_response={200:{'content':{'application/pdf':{}},'description':'Download an editable draft for review'}}


@router.post('/forms/worksheet',tags=['Forms'],response_class=Response,responses=pdf_response)
def worksheet(body:Draft):
    """Download a one-page passport and trip worksheet for any supported destination."""
    return make_pdf(body,True)


@router.post('/forms/generate',tags=['Forms'],response_class=Response,responses=pdf_response)
def generate(body:Draft):
    """Japan and Singapore template drafts, or Thailand and Dubai preparation worksheets.
    No application is submitted. Check all fields and complete any declarations manually."""
    return make_pdf(body,False)
