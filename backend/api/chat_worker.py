"""Local, single-request-at-a-time worker launched by the API in .venv-rag."""
import json
import os
import re
import sys
import time
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dotenv import dotenv_values

cfg=dotenv_values(ROOT/'.env',interpolate=False) if (ROOT/'.env').is_file() else {}
KEY=(os.getenv('GEMINI_API_KEY') or cfg.get('GEMINI_API_KEY') or '').strip()
MODEL=os.getenv('GEMINI_MODEL') or cfg.get('GEMINI_MODEL') or 'gemini-3.1-flash-lite'
cooldown=0.0


@lru_cache(maxsize=4)
def guides(country):
    # Use only the structured country guide. Do not index local user PDFs.
    from langchain_core.documents import Document
    profile=json.loads((ROOT/'data/visa_guides'/(country+'.json')).read_text(encoding='utf-8-sig'))
    if profile['country']!=country: raise ValueError('Country mismatch')
    docs=[]
    for note in profile['notes']:
        sources=note['sources']
        if not sources or not all(s.startswith('https://') for s in sources):
            raise ValueError('Guide source unavailable')
        docs.append(Document(page_content=note['body'],metadata=dict(topic=note['topic'],country=country,
            cloud=True,checked=profile['checked'],source=sources)))
    return docs


@lru_cache(maxsize=8)
def store(country,semantic):
    from backend.services import visa_chat as chat
    return chat.base.Store(guides(country),semantic)


@lru_cache(maxsize=1)
def model():
    from backend.services import visa_chat as chat
    return chat.base.build_model(KEY,MODEL)


def respond(req):
    global cooldown
    from backend.services import visa_chat as chat
    country=req['destination'].lower()
    docs=guides(country)
    try:
        index=store(country,req['semantic'])
    except Exception:
        if not req['semantic']: raise
        index=store(country,False)
    llm=None
    reason=None
    if req['gemini']:
        if not KEY:
            reason='No server key configured.'
        elif cooldown>time.monotonic():
            reason='Gemini is cooling down.'
        else:
            try:
                llm=model()
            except Exception:
                cooldown=time.monotonic()+60
                reason='Gemini client unavailable.'
    def answer(idx):
        agent=chat.Guide(country,idx,llm)
        agent.student_context=req['student']
        agent.last=list(req['last'])
        return agent, agent.answer(req['question'])
    try:
        bot,raw=answer(index)
    except Exception:
        if index.encoder.model is None: raise
        index=store(country,False)
        bot,raw=answer(index)
    cooldown=max(cooldown,bot.resume)
    body,_,links=raw.partition('Check current requirements\n')
    allowed={url for d in docs for url in d.metadata['source']}
    refs=[]
    for line in links.splitlines():
        url=line.split()[-1] if line.strip() else ''
        if url in allowed:
            refs.append(dict(ids=re.findall(r'\[S\d+\]',line),url=url))
    generated='Gemini summary\n' in body
    if llm is not None and not generated:
        reason='Guide policy, missing evidence or Gemini fallback. See answer.'
    if KEY:
        body=body.replace(KEY,'[redacted]')
    return dict(answer=body.strip(),sources=refs,checked=docs[0].metadata['checked'],
                provider='gemini' if generated else 'local',retrieval='FAISS / '+index.encoder.mode,
                fallback=reason,student=bot.student_context,last=bot.last)


def validate_summary(raw, evidence):
    # Reject invented links, amounts, new source IDs and unreferenced sentences.
    if not isinstance(raw,str) or not raw.strip() or len(raw)>900:
        return False
    refs=r'\[S\d+\]'
    if set(re.findall(refs,raw)) != set(re.findall(refs,evidence)):
        return False
    if re.search(r'https?:|www\.|[<>]|guaranteed|automatically approved',raw,re.I):
        return False
    for line in raw.strip().splitlines():
        if not re.fullmatch(r'[^.?!\[\]\n]+[.!?]?\s*(?:\[S\d+\]\s*)+',line.strip()):
            return False
        for number in re.findall(r'\d+',re.sub(refs,"",line)):
            if number not in re.findall(r'\d+',re.sub(refs,"",evidence)):
                return False
    return True


def safe_failure(exc):
    # Never send exception strings, URLs, keys or provider response bodies to the UI.
    if isinstance(exc, ImportError):
        return "The Gemini client is missing. Check the .venv-rag dependencies."
    message=str(exc)
    if re.search(r"\b429\b|RESOURCE_EXHAUSTED",message,re.I):
        return "Gemini reported a quota or rate limit. Check your quota before retrying."
    if re.search(r"\b(401|403)\b|API_KEY_INVALID|API key not valid",message,re.I):
        return "Gemini rejected access. Check the configured key and project permissions."
    if re.search(r"\b404\b|model not found",message,re.I):
        return "Gemini could not find the requested resource. Check GEMINI_MODEL."
    if isinstance(exc,TimeoutError) or re.search(r"timed? ?out|deadline_exceeded",message,re.I):
        return "Gemini timed out. Try again shortly."
    if re.search(r"\b(500|502|503|504)\b",message):
        return "Gemini reported a service error. Try again later."
    return "The Gemini request failed. Check connectivity and the model configuration."


def guide_summary(req):
    global cooldown
    if not KEY:
        return {"reason":"No Gemini key was found. Set GEMINI_API_KEY in the project .env and restart the API."}
    if time.monotonic()<cooldown:
        return {"reason":"Gemini is paused after a request error. Retry in a minute."}
    try:
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        template=ChatPromptTemplate.from_messages([
            ("system","Summarize the supplied immigration guidance in plain English. Use only these facts. Preserve scope, exceptions and uncertainty. Never predict approval. Use every source ID. One sentence per line ending with its original [S1] style reference. No URLs, markdown or headings. If insufficient return UNKNOWN."),
            ("human","Destination {destination}. Topic {category}. Focus {focus}. Evidence:\n{evidence}")])
        raw=(template | model() | StrOutputParser()).invoke(req).strip()
        # Accept punctuation immediately after the final reference and skip empty lines.
        raw="\n".join(re.sub(r"(\[S\d+\])\.$",r"\1",line.strip())
                      for line in raw.splitlines() if line.strip())
        if not raw or raw.upper()=="UNKNOWN":
            return {"reason":"Gemini returned no usable text for this evidence."}
        if KEY not in raw and validate_summary(raw,req["evidence"]):
            return {"summary":raw}
        return {"reason":"Gemini replied, but the summary failed the citation, number or format checks."}
    except Exception as exc:
        cooldown=time.monotonic()+60
        return {"reason":safe_failure(exc)}


def main():
    # Separate JSON protocol from package progress messages and native stdout.
    pipe=os.fdopen(os.dup(sys.stdout.fileno()),'wb')
    os.dup2(sys.stderr.fileno(),sys.stdout.fileno())
    for line in sys.stdin.buffer:
        try:
            request=json.loads(line)
            if request.get('guide'):
                result=guide_summary(request)
            elif request.get('probe'):
                from backend.services import visa_chat
                result={'gemini_key_configured':bool(KEY),'rag_imported':True}
            else:
                result=respond(request)
        except Exception:
            result={'error':'Check the RAG environment and guide files.'}
        pipe.write(json.dumps(result,ensure_ascii=True).encode('ascii')+b'\n')
        pipe.flush()


if __name__=='__main__':
    main()
