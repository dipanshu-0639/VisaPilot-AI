"""Opt-in PostgreSQL history. The existing /chat endpoint remains temporary."""
import json
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import Field
from sqlalchemy import select

from ..database.models import ChatSession, ChatMessage
from . import chat
from .auth import Account, current_user, database
from .planning import PrivateRoute

router = APIRouter(prefix="/api/v1/chat/saved", tags=["Saved chats"], route_class=PrivateRoute)
Owner = Annotated[Account, Depends(current_user)]
Page = Annotated[int, Query(ge=1, le=50)]
Offset = Annotated[int, Query(ge=0, le=100000000)]


SESSION_PATTERN = r"^(?:[a-fA-F0-9]{32}|[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12})$"
SavedID = Annotated[str, Path(pattern=SESSION_PATTERN, description="Paste the session_id from GET /api/v1/chat/saved. Both compact and hyphenated IDs work.")]


class SavedQuestion(chat.Question):
    session_id: str | None = Field(None, pattern=SESSION_PATTERN)


def owned(db, owner, sid, lock=False):
    query = select(ChatSession).where(ChatSession.id == sid, ChatSession.user_id == owner.id)
    row = db.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Saved chat not found")
    return row


def summary(row):
    return dict(session_id=row.id.hex, destination=row.destination, created_at=row.created_at)


def latest(db, sid):
    message = db.scalar(select(ChatMessage).where(ChatMessage.session_id == sid)
                        .order_by(ChatMessage.sequence.desc()).limit(1))
    if not message:
        return 0, [], False
    if message.role != "assistant" or message.sequence % 2:
        raise HTTPException(409, "Incomplete chat history")
    data = json.loads(message.content)
    return message.sequence, data["last"], data["student"]


@router.get("")
def saved_chats(owner: Owner, limit: Page = 20, offset: Offset = 0):
    """List your saved sessions, newest creation first."""
    with database() as db:
        query = select(ChatSession).where(ChatSession.user_id == owner.id).order_by(
            ChatSession.created_at.desc(), ChatSession.id.desc())
        rows = list(db.scalars(query.limit(limit).offset(offset)))
        first = select(ChatMessage).where(ChatMessage.session_id.in_([r.id for r in rows]),
                                           ChatMessage.sequence == 2, ChatMessage.role == "assistant")
        titles = {m.session_id: json.loads(m.content).get("title") for m in db.scalars(first)}
        return [dict(**summary(row), title=titles.get(row.id)) for row in rows]


class Rename(chat.BaseModel):
    model_config = chat.ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f\x7f]+$")


@router.patch("/{session_id}")
def rename(session_id: SavedID, body: Rename, owner: Owner):
    """Keep display metadata beside the first answer without modifying its text."""
    with database() as db:
        row = owned(db, owner, UUID(session_id), lock=True)
        msg = db.scalar(select(ChatMessage).where(ChatMessage.session_id == row.id,
                        ChatMessage.sequence == 2, ChatMessage.role == "assistant"))
        if not msg:
            raise HTTPException(409, "Missing first answer")
        msg.content = json.dumps({**json.loads(msg.content), "title":body.title})
        db.commit()
        return {"title":body.title}


@router.get("/{session_id}")
def saved_history(session_id: SavedID, owner: Owner, limit: Page = 20, offset: Offset = 0):
    """Read complete question and answer pairs, oldest first. Pagination counts turns."""
    with database() as db:
        row = owned(db, owner, UUID(session_id))
        query = select(ChatMessage).where(ChatMessage.session_id == row.id).order_by(ChatMessage.sequence)
        messages = list(db.scalars(query.offset(offset*2).limit(limit*2)))
        turns = []
        for q,a in zip(messages[::2],messages[1::2]):
            data = json.loads(a.content)
            turns.append(dict(question=q.content, created_at=q.created_at,
                              **data["result"]))
        return dict(**summary(row), turns=turns)


@router.post("")
def saved_question(body: SavedQuestion, owner: Owner):
    """Store this question and answer until deleted. Omit session_id for a new chat.
    Use only non-sensitive questions. Saved guide results may be outdated."""
    if body.question.lower() == "/reset" or "\x00" in body.question:
        raise HTTPException(422, "Use a normal question or start a new saved chat.")
    if not chat.LOCK.acquire(blocking=False):
        raise HTTPException(429, "Chat busy. Retry shortly.")
    try:
        sid = UUID(hex=body.session_id) if body.session_id else uuid4()
        sequence, last, student = 0, [], False
        if body.session_id:
            with database() as db:
                row = owned(db, owner, sid)
                if row.destination != body.destination:
                    raise HTTPException(409, "Start a separate chat for each destination.")
                sequence, last, student = latest(db, sid)
        # No database connection or transaction is held during inference.
        result = chat.generate_reply(body, last, student)
        envelope = {"v":1, "last":result.pop("last"), "student":result.pop("student"), "result":result}
        with database() as db:
            if body.session_id:
                owned(db, owner, sid, lock=True)
                if latest(db, sid)[0] != sequence:
                    raise HTTPException(409, "Conversation changed. Reload and retry.")
            else:
                db.add(ChatSession(id=sid, user_id=owner.id, destination=body.destination))
                db.flush()
            for n, role, content in [(1,"user",body.question),(2,"assistant",json.dumps(envelope))]:
                db.add(ChatMessage(id=uuid4(),session_id=sid,sequence=sequence+n,
                                   role=role,content=content))
            db.commit()
        return dict(session_id=sid.hex, destination=body.destination, **result,
                    turns_retained=sequence//2+1, saved=True,
                    notice="Stored in your account until deleted. Confirm current guidance with the sources.")
    finally:
        chat.LOCK.release()


@router.delete("/{session_id}")
def remove_saved_chat(session_id: SavedID, owner: Owner):
    """Permanently remove one saved chat and its messages."""
    with database() as db:
        row = owned(db, owner, UUID(session_id), lock=True)
        db.delete(row)  # Phase 10B ON DELETE CASCADE removes both sides of every turn.
        db.commit()
    return {"deleted":True}
