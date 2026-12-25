"""Single-process local chat. Sessions belong to authenticated accounts."""
import atexit
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, TimeoutError
import json
import os
from pathlib import Path
import secrets
import subprocess
from threading import Lock
import time
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from ..services.purpose_guide import START
from ..services.guide_search import search
from .auth import Account, current_user
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from .planning import PrivateRoute
from .readiness_help import Topic, guide as readiness_guide

ROOT=Path(__file__).resolve().parents[2]
PYTHON=ROOT/'.venv-rag'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
WORKER=Path(__file__).with_name('chat_worker.py')
router=APIRouter(prefix='/api/v1/chat',tags=['Visa chatbot'],route_class=PrivateRoute)
LOCK=Lock()
TTL=1800
SESSIONS=OrderedDict()
MAX_SESSIONS=32
MAX_TURNS=8
TOKEN=r'^[0-9a-f]{32}$'
process=None


class Question(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True,json_schema_extra={'example':{
        'destination':'Japan','question':'What documents do I need for a tourist visa?',
        'semantic':False,'gemini':False}})
    destination:Literal['Japan','Singapore','Thailand','UAE']
    question:str=Field(min_length=1,max_length=600)
    session_id:str|None=Field(None,pattern=TOKEN)
    semantic:StrictBool=False
    gemini:StrictBool=False


class Clear(BaseModel):
    model_config=ConfigDict(extra='forbid')
    session_id:str=Field(pattern=TOKEN)


def stop():
    global process
    proc,process=process,None
    if proc is not None:
        if proc.poll() is None: proc.kill()
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()


atexit.register(stop)


def send(payload,timeout=110):
    global process
    if not PYTHON.is_file() or not WORKER.is_file():
        raise HTTPException(503,'Check .venv-rag and chat_worker.py.')
    try:
        if process is None or process.poll() is not None:
            stop()
            env={k:v for k,v in os.environ.items() if k.upper() not in {'PYTHONHOME','PYTHONPATH'}}
            env.update(VIRTUAL_ENV=str(ROOT/'.venv-rag'),PYTHONUTF8='1',
                       PATH=str(PYTHON.parent)+os.pathsep+env.get('PATH',''))
            env.setdefault('HF_HUB_OFFLINE','1')
            env.setdefault('OMP_NUM_THREADS','2')
            process=subprocess.Popen([str(PYTHON),'-B','-u',str(WORKER)],cwd=ROOT,env=env,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        process.stdin.write(json.dumps(payload).encode()+b'\n')
        process.stdin.flush()
        with ThreadPoolExecutor(max_workers=1) as executor:
            try:
                line=executor.submit(process.stdout.readline,131072).result(timeout=timeout)
            except TimeoutError:
                process.kill()
                raise
        result=json.loads(line)
        if not isinstance(result,dict) or 'error' in result: raise ValueError()
        return result
    except TimeoutError:
        stop()
        raise HTTPException(504,'Chat worker timed out. Retry with semantic and gemini both false.') from None
    except (OSError,ValueError):
        stop()
        raise HTTPException(503,'Check .venv-rag, requirements-langchain.txt and data/visa_guides.') from None


def expire():
    now=time.monotonic()
    for sid in list(SESSIONS):
        if now-SESSIONS[sid]['used']>=TTL:
            del SESSIONS[sid]


@router.get('/status')
def status():
    """Check imports and key presence locally. No Gemini request is sent."""
    if not LOCK.acquire(blocking=False): return {'busy':True}
    try:
        expire()
        info=send({'probe':True})
        return {**info,'gemini_connection_tested':False,'busy':False,'history_limit':MAX_TURNS,
                'session_idle_minutes':TTL//60,'semantic_default':False}
    finally:
        LOCK.release()


def generate_reply(body, last, student):
    guided,intent=search(body.destination,body.question,last)
    if guided is not None:
        if body.gemini and guided["sources"] and intent!="unverified":
            # Only public guide text and controlled intent terms reach the model.
            try:
                summary=send(dict(guide=True, destination=body.destination,
                                  category=guided["category"],focus=intent,
                                  evidence=guided["answer"]))
            except HTTPException as exc:
                summary={"reason": "The guide worker timed out. Try again shortly." if exc.status_code==504
                         else "The guide worker could not respond. Check the .venv-rag environment."}
            if summary.get("summary"):
                guided.update(provider="gemini",summary=summary["summary"])
            else:
                guided.update(fallback=summary.get("reason") or "Gemini did not return a usable summary.")
        return guided
    if last and last[0].startswith("purpose:"):
        last,student=[],False
    payload=body.model_dump(exclude={'session_id'})
    payload.update(last=last,student=student)
    try:
        result=send(payload)
    except HTTPException as exc:
        if exc.status_code not in (503,504) or not (body.semantic or body.gemini): raise
        result=send(dict(payload,semantic=False,gemini=False))
        result['fallback']='Retried with local TF-IDF after worker failure.'
    result["category"]="Tourism"
    result["suggestions"]=["Tourist visa fees?", "Tourist visa processing time?", "Tourist visa documents?"]
    if any(t in result["answer"] for t in ("Outside this tourism guide","No matching evidence")):
        result.update(answer="I couldn’t match this to a verified guide. Which travel purpose do you mean?", suggestions=START,category="Guide")
    return result


@router.post('')
def ask(body:Question, account:Account=Depends(current_user), readiness_topic:Topic|None=None):
    """Travel guide questions for ordinary Indian passports. Omit session_id to start.
    Reuse the returned ID for follow-ups. Do not enter personal details or API keys."""
    if not LOCK.acquire(blocking=False): raise HTTPException(429,'Chat busy. Retry shortly.')
    try:
        if readiness_topic:
            try:
                return readiness_guide(body.destination,readiness_topic,body.gemini,send)
            except HTTPException:
                return dict(readiness_guide(body.destination,readiness_topic,False,send),
                            fallback="Gemini worker unavailable. Showing local notes.")
            except (KeyError,ValueError,OSError):
                raise HTTPException(503,"Check the local destination guide.") from None
        expire()
        sid=body.session_id or secrets.token_hex(16)
        if body.session_id and SESSIONS.get(sid, {}).get('owner') != account.id:
            raise HTTPException(404,'Session expired or cleared. Omit session_id to start again.')
        state=SESSIONS.get(sid,dict(owner=account.id,country=body.destination,last=[],student=False,history=[]))
        if state['country']!=body.destination:
            raise HTTPException(409,'Start a separate session for each destination.')
        if body.question.lower()=='/reset':
            raise HTTPException(422,'Use POST /api/v1/chat/clear with the session_id.')
        if not body.session_id and len(SESSIONS) >= MAX_SESSIONS:
            raise HTTPException(429,'Session limit reached. Clear a session or try later.')
        result=generate_reply(body, state['last'], state['student'])
        state['last']=result.pop('last')
        state['student']=result.pop('student')
        state['history'].append(dict(question=body.question,answer=result['answer'],sources=result['sources']))
        state['history']=state['history'][-MAX_TURNS:]
        state['used']=time.monotonic()
        SESSIONS[sid]=state
        SESSIONS.move_to_end(sid)
        owned = [k for k,v in SESSIONS.items() if v['owner'] == account.id]
        if len(owned) > 8:
            del SESSIONS[owned[0]]
        return dict(session_id=sid,destination=body.destination,**result,
                    history=state['history'][:-1],turns_retained=len(state['history']),
                    notice='Saved guide snapshot. Confirm current requirements with the linked authorities.')
    finally:
        LOCK.release()


@router.post('/clear')
def clear(body:Clear, account:Account=Depends(current_user)):
    """Remove one in-memory conversation. No other sessions are affected."""
    if not LOCK.acquire(blocking=False): raise HTTPException(429,'Wait for the current answer.')
    try:
        expire()
        if SESSIONS.get(body.session_id, {}).get('owner') != account.id:
            return {'cleared':False}
        del SESSIONS[body.session_id]
        return {'cleared':True}
    finally:
        LOCK.release()
