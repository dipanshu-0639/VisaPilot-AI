"""Account-scoped planning records. No submission to external authorities."""
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select

from .auth import Account, current_user, database
from .planning import Country, PrivateRoute
from ..database.models import VisaApplication as Application

router = APIRouter(prefix="/api/v1/applications", tags=["Applications"], route_class=PrivateRoute)
Owner = Annotated[Account, Depends(current_user)]
Stage = Literal["draft", "in_review", "ready", "archived"]


class Dates(BaseModel):
    model_config = ConfigDict(extra="forbid")
    arrival: date | None = None
    departure: date | None = None

    @field_validator("arrival", "departure", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if value is not None and (not isinstance(value, str) or len(value) != 10):
            raise ValueError("Use YYYY-MM-DD")
        return value


class NewApplication(Dates):
    destination: Country


class Changes(Dates):
    destination: Country | None = None
    status: Stage | None = Field(None, description="Personal planning label only.")

    @model_validator(mode="after")
    def nonempty(self):
        if not self.model_fields_set or any(getattr(self, k) is None for k in
                                            self.model_fields_set & {"destination", "status"}):
            raise ValueError("Provide changes. Only dates can be cleared.")
        return self


class Summary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    destination: Country
    arrival: date | None
    departure: date | None
    status: Stage
    created_at: datetime


def owned(owner, application_id=None):
    query = select(Application).where(Application.user_id == owner.id)
    return query if application_id is None else query.where(Application.id == application_id)


def require_row(session, query):
    row = session.scalar(query)
    if row is None:
        raise HTTPException(404, "Application not found")
    return row


def save(session, row):
    if row.arrival and row.departure and row.departure < row.arrival:
        raise HTTPException(422, "Departure cannot precede arrival.")
    session.add(row)
    session.flush()
    result = Summary.model_validate(row)
    session.commit()
    return result


@router.post("", status_code=201)
def create_application(data: NewApplication, owner: Owner) -> Summary:
    """Save a private draft. Dates are optional."""
    with database() as session:
        return save(session, Application(id=uuid4(), user_id=owner.id, status="draft", **data.model_dump()))


@router.get("")
def list_applications(owner: Owner, status: Stage | None = None,
                      limit: int = Query(20, ge=1, le=100),
                      offset: int = Query(0, ge=0, le=2147483647)) -> list[Summary]:
    """Newest first. Includes archived applications unless a status filter is set."""
    query = owned(owner)
    if status is not None:
        query = query.where(Application.status == status)
    query = query.order_by(Application.created_at.desc(), Application.id.desc())
    with database() as session:
        return [Summary.model_validate(row) for row in session.scalars(query.limit(limit).offset(offset))]


@router.get("/{application_id}")
def get_application(application_id: UUID, owner: Owner) -> Summary:
    with database() as session:
        return Summary.model_validate(require_row(session, owned(owner, application_id)))


@router.patch("/{application_id}")
def update_application(application_id: UUID, data: Changes, owner: Owner) -> Summary:
    """Send only changed fields. Set status to archived to archive or draft to restore.
    The status is self-reported and does not indicate a visa decision."""
    with database() as session:
        row = require_row(session, owned(owner, application_id).with_for_update())
        for name, value in data.model_dump(exclude_unset=True).items():
            setattr(row, name, value)
        return save(session, row)


from . import planner  # register itinerary routes


from . import expenses  # travel expense routes
