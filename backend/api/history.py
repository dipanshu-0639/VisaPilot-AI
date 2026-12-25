"""Opt-in records from actual service results. Raw documents and PDFs stay out of history."""
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from ..database.models import Document, GeneratedForm, ReadinessReport
from ..services.document_classifier import PATTERNS
from . import planning, review
from .applications import owned, require_row
from .auth import Account, current_user, database

Owner = Annotated[Account, Depends(current_user)]
router = APIRouter(prefix="/api/v1/applications/{application_id}", tags=["Application history"],
                   route_class=planning.PrivateRoute)
kinds = {"documents":Document,"readiness":ReadinessReport,"forms":GeneratedForm}
types = set(PATTERNS) | {"unknown","ambiguous","unreadable"}
fields = ("id","operation_id","created_at","source_mode","trip_destination","trip_arrival","trip_departure")


def check(db, owner, aid, lock=False):
    query = owned(owner, aid)
    app = require_row(db, query.with_for_update() if lock else query)
    if app.status == "archived":
        raise HTTPException(409,"Restore this application before adding history.")
    return (app.destination, app.arrival, app.departure)


def snapshot(owner, aid, dates=True):
    with database() as db:
        trip = check(db,owner,aid)
    if dates and None in trip:
        raise HTTPException(422,"Add arrival and departure dates to the application first.")
    return trip


def recommendations(report):
    # Only controlled phrases go into PostgreSQL. Never copy OCR or free-text feedback.
    prompts = {"passport":"Review passport details and validity.",
               "trip_checks":"Review travel dates and trip checks.",
               "supporting_documents":"Review outstanding checklist items.",
               "consistency":"Review supporting documents for inconsistencies.",
               "photo":"Check the portrait against the destination rules."}
    result = [text for key,text in prompts.items()
              if report["breakdown"][key]["points"] < report["breakdown"][key]["maximum"]]
    return result + ["Review all original documents manually."]


def store(owner, aid, trip, mode, documents=(), report=None, form=None):
    operation = uuid4()
    values = dict(application_id=aid, trip_destination=trip[0], trip_arrival=trip[1],
                  trip_departure=trip[2], source_mode=mode, operation_id=operation)
    with database() as db:
        if check(db,owner,aid,True) != trip:
            raise HTTPException(409,"Trip changed during processing. Retry with the updated trip.")
        for kind in documents:
            db.add(Document(**values,id=uuid4(),document_type=kind if kind in types else "unknown",
                            requires_review=True))
        if report is not None:
            db.add(ReadinessReport(**values,id=uuid4(),preparedness_points=report["preparedness_points"],
                                   recommendations=recommendations(report)))
        if form is not None:
            db.add(GeneratedForm(**values,id=uuid4(),form_type=form,requires_review=True))
        db.commit()
    return str(operation)


@router.post("/documents",openapi_extra=review.schema("classify"))
async def classify(application_id: UUID, request: Request, owner: Owner):
    """Classify supporting files. Record only document types and review status."""
    trip = await run_in_threadpool(snapshot,owner,application_id,False)
    result = await review.handle(request,"classify")
    operation = await run_in_threadpool(store,owner,application_id,trip,"classify",
                                       [item["type"] for item in result["files"]])
    return dict(result, operation_id=operation)


linked_parts = {k:v for k,v in planning.parts.items() if k in ("mode","passport","photo","files")}
schema = {"requestBody":{"required":True,"content":{"multipart/form-data":{"schema":{
    "type":"object","required":["mode"],"properties":linked_parts}}}}}


@router.post("/readiness",openapi_extra=schema)
async def readiness(application_id: UUID, request: Request, owner: Owner):
    """Use the saved trip. Sample uses a fictional passport. Scan requires an image.
    Record checklist points, standard reminders and supporting document types together."""
    trip = await run_in_threadpool(snapshot,owner,application_id)
    report, kinds_seen = await planning.run_readiness(request,trip)
    mode = "sample" if report["passport_source"] == "synthetic_demo" else "scan"
    operation = await run_in_threadpool(store,owner,application_id,trip,mode,kinds_seen,report)
    return dict(report, operation_id=operation)


class FormRequest(BaseModel):
    model_config = ConfigDict(extra="forbid",json_schema_extra={"example":{"mode":"sample","worksheet":False}})
    mode: Literal["sample","reviewed"]
    worksheet: StrictBool=False
    reviewed: StrictBool=False
    fields: dict[str,str]=Field(default_factory=dict,max_length=15)
    details: dict[str,str]=Field(default_factory=dict,max_length=45)


@router.post("/forms",response_class=Response,responses=planning.pdf_response)
def generate(application_id: UUID, body: FormRequest, owner: Owner):
    """Return a PDF and log its type. Download it now. No PDF copy is retained."""
    trip = snapshot(owner,application_id)
    draft = planning.Draft(destination=trip[0],arrival=trip[1],departure=trip[2],
                           **body.model_dump(exclude={"worksheet"}))
    pdf = planning.make_pdf(draft,body.worksheet)
    pdf.headers["X-Operation-ID"] = store(owner,application_id,trip,body.mode,
                                          form=pdf.headers["X-Document-Type"])
    return pdf


@router.get("/history")
def history(application_id: UUID, owner: Owner, kind: Literal["documents","readiness","forms"] | None=None,
            limit: int=Query(20,ge=1,le=100), offset: int=Query(0,ge=0,le=2147483647)):
    """Newest first. Limit and offset apply to each selected category independently.
    Sample scores are fictional. A score is not an approval prediction."""
    result = {"application_id":application_id}
    with database() as db:
        require_row(db,owned(owner,application_id))
        for name,model in kinds.items():
            if kind and kind != name:
                continue
            query = select(model).where(model.application_id==application_id).order_by(
                model.created_at.desc(),model.id.desc()).offset(offset).limit(limit)
            rows = result[name] = []
            for row in db.scalars(query):
                item = {field:getattr(row,field) for field in fields}
                item["requires_review"] = True if model is ReadinessReport else row.requires_review
                if model is ReadinessReport:
                    item.update(preparedness_points=float(row.preparedness_points),
                                recommendations=row.recommendations)
                elif model is Document:
                    item["document_type"]=row.document_type
                else:
                    item["form_type"]=row.form_type
                rows.append(item)
    return result
