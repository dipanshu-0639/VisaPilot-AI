"""VisaPilot Phase 9A. Run from project root on 127.0.0.1 only."""
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Response
from .auth import current_user

protected = [Depends(current_user)]
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..services import visa_rules_engine as rules

ROOT = Path(__file__).resolve().parents[2]
Country = Literal['Japan','Singapore','Thailand','UAE']
COUNTRIES = ('Japan','Singapore','Thailand','UAE')
PDF_LOCK = Lock()
app = FastAPI(title='VisaPilot AI', version='0.10.6',
    description='Local tourism planning for ordinary Indian passports. Rules are saved snapshots. '
                'Demo endpoints use fictional examples. Use synthetic data for local testing. Review all drafts manually.',
    redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost','127.0.0.1','testserver'])


@app.middleware('http')
async def private_response(request, call_next):
    response = await call_next(request)
    response.headers['Cache-Control']='no-store'
    return response


@app.get('/',include_in_schema=False)
def home():
    return RedirectResponse('/docs')


@app.get('/api/v1/health',tags=['Start here'])
def health():
    return {'status':'ok','service':'VisaPilot','phase':'10G'}


def profile(country):
    try:
        return rules.rules_for(country)
    except (ValueError,OSError) as e:
        raise HTTPException(503,'Check data/visa_rules for this destination.') from e


@app.get('/api/v1/countries',tags=['Planning'])
def countries():
    return [{'destination':c,'route':profile(c)['route']} for c in COUNTRIES]


@app.get('/api/v1/rules/{country}',tags=['Planning'])
def rule_snapshot(country:Country):
    return profile(country)


arrival = date.today()+timedelta(days=60)


class Trip(BaseModel):
    model_config=ConfigDict(extra='forbid',json_schema_extra={'example':{
        'destination':'Japan','arrival':arrival.isoformat(),
        'departure':(arrival+timedelta(days=10)).isoformat(),
        'passport_expiry':(arrival+timedelta(days=900)).isoformat(),
        'documents':['passport','itinerary']}})
    destination:Country
    arrival:date
    departure:date
    passport_expiry:date
    documents:list[str]=Field(default_factory=list,max_length=40,
        description='Self-reported checklist IDs from the rules endpoint. No file verification.')

    @model_validator(mode='after')
    def dates(self):
        if self.arrival<date.today() or self.departure<self.arrival or self.departure.year>9998:
            raise ValueError('Use upcoming trip dates in order.')
        return self


@app.post('/api/v1/visa/check',tags=['Planning'],dependencies=protected)
def visa_check(trip:Trip):
    """Screen travel dates and a self-reported checklist against saved rules."""
    rule=profile(trip.destination)
    if set(trip.documents)-set(rule['checklist']):
        raise HTTPException(422,{'message':'Use checklist IDs for this country.','allowed':rule['checklist']})
    try:
        report=rules.evaluate({'nationality':'INDIAN','date_of_expiry':trip.passport_expiry.isoformat()},
            trip.destination,trip.arrival.isoformat(),trip.departure.isoformat(),trip.documents)
    except ValueError as e:
        raise HTTPException(422,'Check dates and route applicability.') from e
    report['evidence']='Self-reported. No documents or MRZ verified.'
    return report


@app.get('/api/v1/demo/readiness/{country}',tags=['Demos'])
def readiness(country:Country):
    """Run the existing readiness engine on only the four example PDFs."""
    from ..services.readiness_engine import evaluate_trip
    demo=dict(given_name='Tara',surname='Sample',nationality='INDIAN',
              date_of_expiry='2033-12-31',mrz_valid=True,requires_manual_review=False)
    try:
        with PDF_LOCK, TemporaryDirectory() as folder:
            for n in range(1,5):
                name=f'{n:02}.pdf'
                src=ROOT/'examples'/'phase4'/name
                if src.is_symlink() or not src.is_file():
                    raise HTTPException(503,'Restore the four Phase 4 example PDFs.')
                (Path(folder)/name).write_bytes(src.read_bytes())
            result=evaluate_trip(demo,country,'2027-03-15','2027-03-25',folder,today=date(2026,12,18))
    except (ValueError,OSError,ImportError) as e:
        raise HTTPException(503,'Check Phase 4 example PDFs and rule files.') from e
    return {'demo':True,'as_of':'2026-12-18','result':result}


@app.get('/api/v1/demo/forms/{country}',tags=['Demos'],response_class=Response,
         responses={200:{'content':{'application/pdf':{}},'description':'Fictional sample PDF'}})
def sample_pdf(country:Country):
    """Download a marked sample. No files are saved on the server."""
    from ..services import form_generator as base
    data=dict(base.DEMO,arrival='2027-03-15',departure='2027-03-25')
    try:
        with PDF_LOCK:
            if country=='Japan':
                from ..services import japan_form as jp
                blob=jp.render(jp.TEMPLATE.read_bytes(),jp.prepare(data,{}),True)
            elif country=='Singapore':
                from ..services import singapore_form as sg
                blob=sg.render(sg.TEMPLATE.read_bytes(),sg.prepare(data,sg.SAMPLE),True)
            else:
                from ..services import travel_prep as prep
                blob=prep.render(prep.plan(country,data,data['arrival'],data['departure'],{}),True)
    except (OSError,ValueError,RuntimeError,ImportError) as e:
        raise HTTPException(503,'Check the Phase 8 service and template for this country.') from e
    return Response(blob,media_type='application/pdf',
                    headers={'Content-Disposition':f'attachment; filename="demo_{country.lower()}.pdf"'})


from .scan import router as passport_router
app.include_router(passport_router, dependencies=protected)


from .review import router as review_router
app.include_router(review_router, dependencies=protected)


from .planning import router as planning_router
app.include_router(planning_router, dependencies=protected)


from .chat import router as chat_router
app.include_router(chat_router, dependencies=protected)

from .database import router as database_router
app.include_router(database_router)

from .auth import router as auth_router
app.include_router(auth_router)

from .applications import router as applications_router
app.include_router(applications_router)

from .profile import router as profile_router
from .saved_chat import router as saved_chat_router
app.include_router(profile_router)
app.include_router(saved_chat_router)

from .history import router as history_router
app.include_router(history_router)
