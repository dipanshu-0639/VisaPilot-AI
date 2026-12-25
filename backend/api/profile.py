"""Account profile fields are optional and never used for visa decisions."""
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from ..database.models import User, UserProfile
from .auth import Account, current_user, database
from .planning import PrivateRoute

router = APIRouter(prefix="/api/v1/profile", tags=["Profile"], route_class=PrivateRoute)
Owner = Annotated[Account, Depends(current_user)]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, from_attributes=True)
    display_name: str | None = Field(None, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
    nationality_code: str | None = Field(None, pattern="^[A-Z]{3}$", examples=["IND"])


@router.get("")
def profile(owner: Owner) -> Profile:
    with database() as db:
        row = db.scalar(select(UserProfile).where(UserProfile.user_id == owner.id))
        return Profile.model_validate(row) if row else Profile()


@router.patch("")
def edit_profile(data: Profile, owner: Owner) -> Profile:
    """Only supplied fields change. Send null to clear a field."""
    if not data.model_fields_set:
        raise HTTPException(422, "Supply at least one profile field.")
    with database() as db:
        if db.scalar(select(User.id).where(User.id == owner.id, User.is_active).with_for_update()) is None:
            raise HTTPException(401, "Sign in again")
        row = db.scalar(select(UserProfile).where(UserProfile.user_id == owner.id))
        if row is None:
            row = UserProfile(id=uuid4(), user_id=owner.id)
            db.add(row)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(row, field, value)
        result = Profile.model_validate(row)
        db.commit()
        return result
