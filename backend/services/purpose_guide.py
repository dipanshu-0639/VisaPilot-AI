"""Reviewed navigation cards. Keep non-tourism topics out of the tourism index."""
import re

ICA = "https://www.ica.gov.sg/information-and-e-services/"
STUDY = ICA + "long-term-visit-and-study/student-s-pass"
IHL = STUDY + "/student%27s-pass-application-renewal/institutes-of-higher-learning"
MOM = "https://www.mom.gov.sg/passes-and-permits"
MOFA = "https://www.mofa.go.jp/j_info/visit/visa/long/"
INDIA = "https://www.in.emb-japan.go.jp/itpr_en/Visa.html"
UAE = "https://u.ae/en/information-and-services/visa-and-emirates-id/"
RES = UAE + "residence-visas/residence-visa-for-"
TOUR = "Tourist visa documents?"
START = [TOUR, "Student visa?", "Work visa?", "Business visit?", "Transit visa?"]
ROUTES = {
    "Singapore": {
        "work": ("Start with the Ministry of Manpower’s pass directory. Compare the role and employer requirements with your hiring organisation before choosing a pass.", MOM),
        "business": ("What will you do during the visit? Compare meetings and hands-on assignments with MOM’s eligible activities and notification rules. Check entry requirements separately.", MOM + "/work-pass-exempt-activities/eligible-activities"),
        "transit": ("Will you clear immigration to collect baggage or check in again? Confirm this with your airline. If you need to enter Singapore, check entry requirements and ICA’s transit facility conditions before relying on an exemption.", ICA + "entry-and-departure/entering-singapore/transit-through-singapore/visa-free-transit-facility"),
    },
    "Japan": {
        "study": ("Japan has a Student visa route. Ask your school about a Certificate of Eligibility and review the application documents with Japan’s Ministry of Foreign Affairs.", MOFA + "visa6.html"),
        "work": ("Use Japan’s work and long-term stay directory. Ask your employer which category fits the planned duties and check the documents for that category.", MOFA),
        "business": ("Check the Embassy of Japan in India’s short-term business guidance. Confirm the purpose, inviting organisation and supporting documents before applying.", INDIA),
        "transit": ("Check your airport, overnight stay and baggage transfer with your airline, then confirm any entry requirements with the Japanese embassy in India.", INDIA),
    },
    "UAE": {
        "study": ("Open the UAE study residence guide. Ask your institution who can sponsor you and which enrolment evidence to provide.", RES + "studying-in-the-uae"),
        "work": ("Use the UAE work residence guide to compare routes. Confirm the relevant permit with your employer.", RES + "working-in-the-uae"),
        "business": ("Check the UAE visit categories against your activities, especially whether you are exploring opportunities or carrying out paid work.", UAE + "visit-visas"),
        "transit": ("Confirm whether you need to enter the UAE between flights. Check the transit conditions with the operating airline before booking.", UAE + "transit-visa"),
    },
    "Thailand": {key: (f"Select {label} on Thailand’s official e-Visa portal. Check your purpose, passport and application location there for the applicable checklist.", "https://www.thaievisa.go.th/") for key,label in
                 [("study","Studying Visas"), ("work","Work & Business Visas"), ("business","Work & Business Visas"), ("transit","Transit Visas")]},
}
ALIASES = {"Singapore": "singapore|singaporean", "Japan": "japan|tokyo|osaka|japanese",
           "UAE": "uae|dubai|abu dhabi|united arab emirates", "Thailand":"thailand|bangkok|phuket|thai"}

def route(destination, question, last):
    q = re.sub(r"[^a-z0-9]+", " ", question.lower()).strip()
    def has(pattern):
        return bool(re.search(r"\b(?:" + pattern + r")\b", q))
    prev = last[0][8:] if last and last[0].startswith("purpose:") else ""
    def card(topic, answer, url=None, prompts=None):
        return dict(category="Study" if topic in ("ihl","private") else topic.title(), provider="local",
                    retrieval="Official guide cards", fallback=None, student=False,
                    checked="2026-12-22" if url else None, last=["purpose:"+topic] if topic else last,
                    answer=answer + (" [S1]" if url else ""),
                    sources=[dict(ids=["[S1]"], url=url)] if url else [],
                    suggestions=prompts or [x for x in START if not x.lower().startswith(topic)][:3])
    if any(country != destination and has(pattern) for country,pattern in ALIASES.items()) or has("canada|australia|usa|uk|china|korea|schengen|germany|france|united states|united kingdom"):
        return card("", f"Destination mismatch. This chat covers {destination}. Start a new chat to select another supported destination.", prompts=START)
    tourist = has("tourist|tourism|holiday|sightseeing|vacation")
    study = has("students? (?:s )?(?:visas?|pass|permit)|study|studying|study abroad|education visa|enrolment|admission|full time course")
    ihl = has("ihl|institutes? of higher learning|ica listed university")
    work = has("work(?:ing)? (?:visa|pass|permit|in|abroad)|employment|job|paid work|work")
    if has("working days|how does .* work") and not has("work visa|work permit|employment"):
        work = False
    sponsorship = has("sponsor(?:s|ed|ing|ships?)?|sponser(?:ship|ed)?|sponsership|sponserships|sponshership|financial support|proof of sponsorship|fund my (?:trip|studies)")
    if sponsorship or (prev=="sponsorship" and has("parents?|family|employer|company|local contact|father|mother|who can|what|how")):
        if destination != "Singapore":
            return card("sponsorship", f"I don’t have verified sponsorship rules for {destination}. Choose your travel purpose, then check the sponsor requirements with the relevant authority.", prompts=START)
        sponsor = STUDY + "/student%27s-pass-sponsorship"
        employer = MOM + "/employment-pass/apply-for-a-pass"
        visit = "https://new-delhi.mfa.gov.sg/consular-services/visa-information/"
        prompts = ["Student sponsorship?", "Employer sponsorship?", "Tourist visa sponsorship?"]
        def reply(topic, paragraphs, links, options):
            result = card(topic, "", links[0],options)
            result.update(category="Sponsorship",
                          answer="\n".join(paragraphs),
                          sources=[dict(ids=[f"[S{i}]"],url=url) for i,url in enumerate(links,1)])
            return result
        broad = has("any|all|every|different|across|types of visas")
        if not broad and (tourist or has("business|visit visa|local contact|invitation|v39a")):
            return reply("sponsorship",[
                "For Indian passport holders visiting Singapore, a letter of introduction (Form V39A) may be requested case by case. A local contact must be a Singapore citizen or permanent resident aged 21 or older. For business visits they must represent the Singapore-registered business. [S1]",
                "If someone is paying your expenses, confirm the financial evidence separately with your authorised visa agent."],
                [visit],["Tourist visa documents?", "Business visit?", "Student sponsorship?"])
        if not broad and (work or has("employer|company|employment pass")):
            return reply("work",[
                "For a Singapore Employment Pass, the employer or its appointed employment agent applies. A company without Singapore registration needs a local sponsor to submit the application. Other work passes have their own rules. [S1]"],
                [employer],["Work visa?", "Student sponsorship?", "Tourist visa sponsorship?"])
        if not broad and (study or ihl or has("students?|college|university|school|studies|ihl") or prev in ("study","ihl","private")):
            return reply(prev if prev in ("ihl","private") else "study",[
                "ICA requires a local Student’s Pass sponsor for government, government-aided and independent schools, and Institutes of Technical Education. The sponsor must be a Singapore citizen or permanent resident. [S1]",
                "ICA-listed Institutes of Higher Learning are outside that list. Their application asks about financial support. If family will pay, confirm what evidence your institution needs. [S2]"],
                [sponsor,IHL],["ICA-listed IHL", "Private school", "Employer sponsorship?"])
        return reply("sponsorship",[
            "No single sponsorship rule covers all Singapore visas and passes. Which situation do you mean?",
            "Study · ICA requires a local sponsor only for certain school types. [S1]",
            "Work · An employer or appointed agent normally files an Employment Pass application. [S2]",
            "Tourism or business from India · A letter of introduction may be requested case by case. [S3]",
            "If a relative is paying your expenses, select your travel purpose to check the separate financial requirements."],
            [sponsor,employer,visit],prompts)
    if prev=="sponsorship":
        if not (tourist or study or ihl or work or has("business|transit|layover|private school")):
            return card("sponsorship","Which travel purpose do you mean? I need that detail to check the right guide.",prompts=START)
        prev=""
    if tourist and not (study or work or has("business|transit")):
        return None
    if has("transit|layover|stopover"):
        topic = "transit"
    elif has("business|meetings?|conference"):
        topic = "business"
    elif work:
        topic = "work"
    elif study or ihl or has("private school|private education institution") or (prev in ("study","ihl","private") and has("university|college|school|institute")):
        topic = "study"
    elif prev:
        topic = prev
    elif q in ("what","what do you mean","hello","hi","help","student","student documents"):
        return card("", f"What are you planning in {destination}? If you’re a student taking a holiday, select tourist documents. For a course abroad, select student visa.", prompts=START)
    else:
        return None
    if destination=="Singapore" and topic in ("study","ihl","private"):
        other = has("private|language school|secondary|short course|part time|not listed|not an? ihl|not on|non ihl")
        if has("private school|private education institution|private college|private university|pei|private") or (prev=="private" and not (ihl or study or other)):
            text = ("Private schools · Singapore\nAsk the school whether it is an approved Private Education Institution (PEI) with EduTrust certification. If it is a foreign system or privately funded school, use the separate school category in ICA’s main directory.")
            if has("fees?|price|cost|how much|processing"):
                text += "\nFor a PEI Student’s Pass, ICA charges a non-refundable S$45 processing fee. Other charges may apply."
            if has("when|apply|time|long|weeks"):
                text += "\nFor a new PEI application, apply two to three months before the course begins. Renewal and transfer windows differ."
            return card("private",text,IHL.rsplit("/",1)[0]+"/approved-private-education-institutions",["PEI fees?", "When should I apply?", "Student visa?"])
        if other or not (ihl or prev=="ihl"):
            return card("study", "Singapore calls it a Student’s Pass. You generally need one after acceptance into an approved full-time course. Exemptions can apply, including for some short courses or existing passes.\nWhich type of institution will you attend? Check ICA’s list before choosing the higher-learning route. Private schools have separate instructions.",
                        STUDY, ["ICA-listed IHL", "Private school", "I’m a student on holiday"])
        details = []
        if has("documents?|checklist|papers|need|requirements"):
            details.append("Prepare your passport biodata page, a recent digital colour passport photo taken within three months, contact details, local address and education, employment and financial support information. Check whether birth and family records apply. Include originals and official translations for non-English documents.")
        if has("fee|fees|cost|price|how much|charges"):
            details.append("The non-refundable processing fee is S$45. This covers processing only.")
        if has("time|long|when|apply|processing|days|weeks|timeline"):
            details.append("Apply online two to three months before the course starts. ICA generally processes new applications within one week, or two weeks if a visa is required, excluding submission day. Some take longer.")
        if not details:
            details.append("For an approved full-time course at an ICA-listed Institute of Higher Learning, use ICA’s online Student’s Pass application. Confirm your school is on the linked list first.")
        return card("ihl", "Singapore Student’s Pass · ICA-listed institutions only\n"+"\n".join(details), IHL, ["Which documents?", "How much?", "When should I apply?"])
    text, url = ROUTES[destination][topic]
    if has("fees?|documents?|how long|cost|processing|timeline|how much"):
        text += " I don’t have verified fees, timing or a full checklist for this route. Use the linked authority for those details."
    return card(topic, text, url, [x for x in START if not x.lower().startswith(topic) and not (topic=="study" and x.startswith("Student"))][:3])
