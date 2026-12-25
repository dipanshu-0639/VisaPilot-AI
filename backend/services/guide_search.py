"""Small, destination-scoped evidence index for non-tourism guidance."""
import re
from collections import Counter
from math import log
from .purpose_guide import route, START, MOM, MOFA, ICA, UAE, RES

EP = MOM + "/employment-pass/apply-for-a-pass"
ED = "https://newdelhi.thaiembassy.org/en/page/visa"
# Country, scope, search terms, complete evidence unit, source.
INDEX = [
    ("Singapore","ep","fee price cost charges pay amount",
     "The Singapore Employment Pass application costs S$105 to submit. This is the application charge only.", EP),
    ("Singapore","ep","time processing long wait days weeks how fast",
     "For a standard online Employment Pass submission, MOM aims to process it or provide an update within 10 business days. An update can still leave the application pending. Overseas companies without Singapore registration follow a different timeline.",EP),
    ("Singapore","ep","apply employer sponsor file submits who employment pass",
     "Your employer or its appointed employment agent submits the Employment Pass application. An overseas employer without Singapore registration needs a local sponsor to submit it.",EP),
    ("Singapore","business","meeting conference seminar participant visit notification workshop partner",
     "During a valid Short-Term Visit Pass, attending company meetings or participating in a conference generally needs no MOM notification if there is no service or employment contract with a Singapore employer. Check entry requirements separately.",MOM+"/work-pass-exempt-activities/eligible-activities"),
    ("Singapore","business","speaker trainer teach training workshop speaking",
     "If you speak or train at a workshop or course, MOM requires either notification for an applicable exemption or a Miscellaneous Work Pass. Confirm which applies before the event.",MOM+"/work-pass-exempt-activities/eligible-activities"),
    ("Singapore","transit","baggage luggage bags collect transfer layover transit immigration boarding connecting flight airport",
     "Ask the airline whether you can stay airside. If you must pass arrival immigration to collect baggage or a boarding pass and check in again, ICA treats this as entry into Singapore. Check entry requirements before travel.",ICA+"entry-and-departure/entering-singapore/transit-through-singapore"),
    ("UAE","study","sponsor parent father mother family college university residence student",
     "For UAE study residence, a parent who lives in the UAE or the accredited university or college where you study may sponsor you. Ask the institution to check the conditions for your situation.", RES+"studying-in-the-uae"),
    ("UAE","transit","transit hours layover airline sponsor connecting flight duration",
     "The UAE lists 48-hour and 96-hour transit visas sponsored by UAE-based airlines. If you need one, arrange approval before entering the UAE.",UAE+"residence-visas/transit-visa"),
    ("Thailand","study","study education student course school university ed",
     "The Thai embassy in New Delhi lists study under the non-immigrant ED category. Confirm the course type and supporting evidence with your school and the embassy.",ED),
]
for scope, page in (("study","visa6.html"),("work","visa1.html")):
    name = "Student" if scope=="study" else "Working"
    INDEX.extend([
        ("Japan",scope,"documents paperwork checklist passport application photo",
         f"For an Indian passport holder, Japan’s {name} visa checklist includes a passport, application form, photograph and normally a Certificate of Eligibility (COE). Confirm any extra evidence with the consulate.",MOFA+page),
        ("Japan",scope,"coe certificate eligibility approval guaranteed without proxy",
         f"For the Japanese {name} visa, a representative in Japan can apply for the Certificate of Eligibility. A COE does not guarantee visa issuance. Ask the consulate about the additional steps if applying without one.",MOFA+page),
    ])

def words(s):
    return re.findall("[a-z0-9]+",s.lower())

DOCS = [set(words(row[2])) for row in INDEX]
DF = Counter(t for doc in DOCS for t in doc)
ALIASES = {
    "fees":"fee","costs":"cost","charges":"fee","much":"cost","expensive":"cost",
    "takes":"time","timeline":"time","duration":"duration","meetings":"meeting",
    "sponsorship":"sponsor","sponsored":"sponsor","parents":"parent","fund":"sponsor",
    "docs":"documents","papers":"documents","document":"documents","suitcase":"baggage",
    "recheck":"baggage","talk":"speaker","presenter":"speaker","attending":"participant",
}
SCOPES={"study","work","business","transit","ep","ihl","private","sponsorship"}
PROMPTS={
    "ep":["Who can apply?", "How much?", "How long?"],
    "business":["Attending a meeting", "Speaking at a workshop", "Business sponsorship?"],
    "transit":["Collecting baggage?", "Tourist visa documents?"],
}
def lookup(country,scope,terms):
    ranked=[]
    for i,(dest,kind,_,fact,url) in enumerate(INDEX):
        if (dest,kind)!=(country,scope):
            continue
        score=sum(log((len(INDEX)+1)/DF[t]) for t in terms & DOCS[i])
        if score:
            ranked.append((score,fact,url))
    return sorted(ranked,reverse=True)[:3]

def response(scope,answer,links,prompts,focus):
    return dict(category={"ep":"Employment Pass","ihl":"Study","private":"Study"}.get(scope,scope.title()),
                last=["purpose:"+scope,focus],student=False,checked="2026-12-22" if links else None,
                provider="local",fallback=None,retrieval="Destination and purpose · weighted keyword index",
                sources=[dict(ids=[f"[S{i}]"],url=u) for i,u in enumerate(links,1)],
                answer=answer,suggestions=prompts)

def search(country,question,last):
    q=" ".join(words(question))
    def has(pattern):
        return re.search(r"\b(?:"+pattern+r")\b",q)
    prev=last[0][8:] if last and last[0].startswith("purpose:") else ""
    focus=last[1] if prev and len(last)>1 else ""
    old=["purpose:work"] if prev=="ep" else last[:1]
    probe=route(country,question,old)
    if probe and "mismatch" in probe["answer"]:
        return probe,"destination"
    if has("tourist|tourism|holiday|vacation|sightseeing") and not has("sponsor[a-z]*|student visa|work visa"):
        return None,"tourism"
    explicit=""
    if has("employment pass|ep") and country=="Singapore":
        explicit="ep"
    elif has("transit|layover|connecting flight|airport transfer|stopover"):
        explicit="transit"
    elif has("business|meetings?|conference|workshop|seminar"):
        explicit="business"
    elif has("work visa|work permit|working abroad|job offer|employment visa|work pass|hired|work in"):
        explicit="work"
    elif has("student visa|student s pass|study|studying|enroll|enrol|study permit|pursue a degree|accepted into|admitted to|education visa|university admission|masters degree|higher studies"):
        explicit="study"
    elif has("private school|private college|pei|private university"):
        explicit="private" if country=="Singapore" else "study"
    elif has("ihl") and country=="Singapore":
        explicit="ihl"
    scope=explicit or prev
    if scope not in SCOPES:
        scope=""
    terms={ALIASES.get(w,w) for w in words(q)}
    if has("how long|how soon|how many days"):
        terms.add("time")
    if has("what about my parents|can my (?:father|mother|parents|family) (?:pay|cover)|who can pay|family funding"):
        terms.add("sponsor")
    if country=="Singapore" and has("sponsor[a-z]*|sponser[a-z]*") and has("any|every|all|different"):
        return route(country,"sponsorship for any visa",[]),"sponsorship"
    if country=="Singapore" and has("sponsor[a-z]*|sponser[a-z]*|financial support|letter of introduction|v39a|who can pay|family funding") and scope!="ep":
        result=route(country,question+" sponsorship",old)
        if result["last"]==["purpose:work"] and "Employment Pass" in result["answer"]:
            result.update(last=["purpose:ep","employer"],suggestions=PROMPTS["ep"])
        return result,"sponsorship"
    if country=="Singapore" and "sponsor" in terms and scope in ("ihl","private","study"):
        return route(country,"student sponsorship",old),"sponsorship"
    if not scope:
        return probe,"overview"
    if scope=="sponsorship" and not explicit and has("student|employer|parents|family|company|local contact"):
        return route(country,question+" sponsorship",old),"sponsorship"
    if not explicit and has("repeat|say that again|remind me") and focus:
        terms=set(focus.split())
    specific=terms & {"fee","cost","price","time","long","processing","documents","checklist","paperwork","sponsor","coe","baggage","speaker","trainer"}
    if specific:
        keys=specific
    else:
        keys=terms & set(DF)
    if country=="Singapore" and scope=="ep" and has("student|tourist|visit visa") and "sponsor" in terms:
        return route(country,question,[]),"sponsorship"
    if scope=="ep" and not keys and explicit:
        keys={"apply"}
    if scope=="ep" and has("employment pass") and not specific:
        keys.add("apply")
    unknown=has("refund|rejection|reject|appeal|insurance|medical|criminal|scholarship|weather|salary|minimum|permanent residence|dependent|dependant|renewal|renew|extend|extension|cancel|part time work|work while|work on|bring my|bank balance")
    if country=="Singapore" and scope=="work" and explicit and not unknown and not specific:
        return response("work","Which work pass do you mean? Singapore has several routes. Choose Employment Pass only if it matches your role. [S1]",[MOM],["Employment Pass","Employer sponsorship?","Business visit?"],"work"),"work"
    if country=="Singapore" and scope=="ep" and has("who can apply|how to apply|who applies"):
        keys={"apply"}
    docs=[] if unknown else lookup(country,scope,keys)
    prompts=PROMPTS.get(scope,START[:3]) if country=="Singapore" else START[:3]
    if country=="Japan" and scope in ("study","work"):
        prompts=["Which documents?", "What is a COE?", "Tourist visa documents?"]
    if country=="UAE" and scope=="study":
        prompts=["Can my parents sponsor me?", "Transit visa?", "Tourist visa documents?"]
    if docs:
        links=[]
        lines=[]
        for _,fact,url in docs:
            if url not in links:
                links.append(url)
            lines.append(f"{fact} [S{links.index(url)+1}]")
        return response(scope,"\n".join(lines),links,prompts," ".join(sorted(keys)))," ".join(sorted(keys))
    if explicit and (not probe or not probe.get("sources") or (probe["last"][0] != "purpose:"+scope and scope not in ("study","private","ihl"))):
        probe=route(country,scope+" visa "+question,[])
    if country=="Singapore" and scope in ("study","private","ihl") and not unknown:
        if explicit=="study" and not has("ihl|private") and prev in ("ihl","private"):
            probe=route(country,"student visa "+question,[])
        if not explicit and not specific and not has("apply|when|what|school|university|course|college|how|requirements|repeat|again|private|public|institute|passport"):
            unknown=True
        elif not (probe and probe.get("sources")):
            probe=route(country,"student visa "+question,[])
        if not unknown and probe:
            if scope=="ihl" and (keys & {"cost","price","fee","documents","time"}) and not has("fee|fees|cost|price|how much|charges|document|documents|checklist|papers|need|requirements|time|long|when|apply|processing|days|weeks|timeline"):
                probe=route(country," ".join(sorted(keys)),old)
            if not explicit and has("repeat|again") and focus:
                probe=route(country,focus,old)
            if probe and probe["last"]:
                probe["last"]=probe["last"][:1]+[" ".join(sorted(keys))]
            return probe," ".join(sorted(keys)) or "study"
    if not unknown and probe and (explicit or prev=="sponsorship") and not specific:
        return probe,"overview"
    links=[s["url"] for s in (probe or {}).get("sources",[])][:1]
    if scope=="ep":
        links=[EP]
    if country=="Singapore" and scope=="work":
        prompts=["Employment Pass","Employer sponsorship?","Business visit?"]
    msg=f"I don’t have verified evidence for that detail in the {country} guide."
    msg+=" Check the official page for this route. [S1]" if links else " Which travel purpose do you mean?"
    return response(scope,msg,links,prompts,""),"unverified"
