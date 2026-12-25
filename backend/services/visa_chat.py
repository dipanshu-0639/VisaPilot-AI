"""Phase 7.3. Source-linked tourism questions and local Phase 6 explanations."""

import argparse
import getpass
import os
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .visa_rag import retrieval as base
else:
    from visa_rag import retrieval as base
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

MODEL = "gemini-3.1-flash-lite"
PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Use plain text. Write at most four short lines in English. Summarize only the supplied "
            "tourism evidence, preserve qualifications and uncertainties. Each line must end in a supplied "
            "[S1] style citation. Never invent fees or deadlines. No headings, URLs or markdown.",
        ),
        (
            "human",
            "{country} tourism from India, ordinary Indian passport. Topics: {topics}.\n{notes}",
        ),
    ]
)
PATTERNS = {
    "student": r"students?|college|university|dependent|parents?",
    "finance": r"funds?|funding|money|bank|banking|balances?|deposit|financial|finances|itr|tax|cash|statements?|income|savings|sponsor letter",
    "fees": r"costs?|charges?|fees?|price|pay|how much|rupees|vat|courier",
    "processing": r"processing|timeline|turnaround|expedite|how long.*(?:take|process)|how many days.*(?:take|process)|working days|when.*(?:receive|get my visa)",
    "insurance": r"insurance|medical cover|insured",
    "arrival": r"tdac|sgac|arrival card|health declaration",
    "special": r"on arrival|green card|us visa|residence permit",
    "photo": r"photos?|photographs?|picture|portrait|headshot|pixels?|background|dimensions",
    "passport": r"passport requirements|passport validity|validity.*passport|blank pages|expire|expiry|expires|renewal|remain.*valid|travel document.*runs out|valid.*passport|passport.*valid",
    "stay": r"stay|duration|how long|nights?|days?|weeks?",
    "application": r"how.*apply|where.*(?:submit|apply)|application process|appointment|submission|agents?|vfs|application centre|where.*file",
    "documents": r"documents?|documentation|papers|paperwork|checklist|forms?|proof|what.*need|requirements|evidence",
    "route": r"visa|exemption|exempt|eligible|eligibility|entry|tourism|tourist",
}


def classify(q, country):
    text = re.sub("[^a-z0-9]+", " ", q.lower()).strip()
    words = set(text.split())
    if any(k != country and words & v for k, v in base.ALIASES.items()):
        return ["mismatch"]
    if words & (base.legacy.LOCAL | {"breakdown", "preparedness"}):
        return ["report"]
    if re.search(
        r"\b(student visa|study|employment|work visa|transit|business|approval|residency|schengen|canada|australia|usa|uk|china|korea)\b",
        text,
    ):
        return ["outside"]
    hits = [k for k, p in PATTERNS.items() if re.search(r"\b(?:" + p + r")\b", text)]
    if country == "uae" and (
        "on arrival" in text or "us visa" in text or "green card" in text
    ):
        return ["special"]
    if "special" in hits and country != "uae":
        return ["outside"]
    if "arrival" in hits and country not in ("singapore", "thailand"):
        return ["outside"]
    if "insurance" in hits and "fees" in hits:
        return ["outside"]
    if (
        "finance" in hits
        and "fees" in hits
        and "how much" in text
        and not words & {"fee", "fees", "cost", "charge"}
    ):
        hits.remove("fees")
    if "processing" in hits and "stay" in hits and "stay" not in words:
        hits.remove("stay")
    if "passport" in hits and "stay" in hits and "stay" not in words:
        hits.remove("stay")
    if "route" in hits and len(hits) > 1:
        hits.remove("route")
    if (
        "documents" in hits
        and len(hits) > 1
        and not words & {"papers", "documents", "checklist", "paperwork", "forms"}
    ):
        hits.remove("documents")
    if "student" in hits and len(hits) == 1:
        hits.append("documents")
    return hits


def guides(country):
    if country not in base.COUNTRIES:
        raise ValueError("Unknown destination")
    profile = base.legacy.read(base.ROOT / "data" / "visa_guides" / (country + ".json"))
    if profile["country"] != country:
        raise ValueError("Wrong guide")
    docs = []
    for n in profile["notes"]:
        if not n["sources"] or any(urlsplit(u).scheme != "https" for u in n["sources"]):
            raise ValueError("Missing source")
        docs.append(
            Document(
                page_content=n["body"],
                metadata=dict(
                    topic=n["topic"],
                    country=country,
                    cloud=True,
                    checked=profile["checked"],
                    source=n["sources"],
                ),
            )
        )
    # Reuse local text/PDF loading only. Keep the older Phase 3 and 5 snapshots separate.
    docs.extend(d for d in base.load(country) if not d.metadata["cloud"])
    return docs


def plain(text):
    return re.sub(
        r"(?m)^\s*(?:#{1,6}|[*])\s+", "", text.replace("**", "").replace("`", "")
    ).strip()


def cited(text, ids):
    lines = plain(text).splitlines()
    found = set(re.findall(r"\[S[0-9]+\]", text))
    return (
        bool(lines)
        and found == ids
        and "http" not in text.lower()
        and all(
            not line.strip() or re.search(r"\[S[0-9]+\][. ]*$", line) for line in lines
        )
    )


class Guide:
    def __init__(self, country, store, llm=None, report=None):
        self.country, self.store, self.report = country, store, report
        self.chain = PROMPT | llm | StrOutputParser() if llm is not None else None
        self.last = []
        self.student_context = False
        self.resume = 0

    def answer(self, question, details=False):
        topics = classify(question, self.country)
        if topics == ["mismatch"]:
            return "Destination mismatch. Restart for the requested country."
        if topics == ["outside"]:
            return "Outside this tourism guide. Check the relevant authority."
        if topics == ["report"]:
            if (
                self.report
                and str(self.report.get("destination", "")).lower() != self.country
            ):
                return "Destination mismatch. Use the matching readiness report."
            return base.legacy.explain(self.report, self.country)
        # Keep the student checklist attached to a follow-up about bank records.
        if question.strip().lower() == "/reset":
            self.student_context = False
            self.last = []
            return "Conversation context reset."
        if "student" in topics:
            self.student_context = True
        if (
            self.country == "japan"
            and "finance" in topics
            and self.student_context
            and "student" not in topics
        ):
            topics.insert(0, "student")
        if not topics and re.search(
            r"\b(that|those|again|repeat|it)\b", question.lower()
        ):
            topics = self.last
        if not question.strip():
            return "Ask about documents, fees, processing, photos, funds or stay."
        docs = self.store.search(question, topics)
        rules = [
            d
            for d in docs
            if d.metadata["cloud"] and (not topics or d.metadata["topic"] in topics)
        ]
        private = [d for d in docs if not d.metadata["cloud"]]
        if not rules and not private:
            return "No matching evidence. Check the relevant authority."
        self.last = [d.metadata["topic"] for d in rules]
        notes = []
        refs = {}
        for i, d in enumerate(rules, 1):
            notes.append(
                d.metadata["topic"].title() + ": " + d.page_content + f" [S{i}]"
            )
            for url in d.metadata["source"]:
                refs.setdefault(url, []).append(f"[S{i}]")
        source_text = "\n".join(notes)
        output = []
        if rules:
            output.append(
                self.country.upper()
                + " | Tourism from India | Checked "
                + rules[0].metadata["checked"]
            )
        show = True
        if self.chain is not None and rules:
            if "Conflicting" in source_text:
                output.append("Sources differ. Showing both positions directly.")
            elif {"student", "finance"}.intersection(self.last):
                output.append(
                    "Financial and student evidence shown directly from the local guide."
                )
            elif time.monotonic() < self.resume:
                output.append("Gemini cooling down. Local notes follow.")
            else:
                try:
                    result = self.chain.invoke(
                        {
                            "country": self.country,
                            "topics": ", ".join(self.last),
                            "notes": source_text,
                        }
                    )
                    ids = {f"[S{i + 1}]" for i in range(len(rules))}
                    if cited(result, ids):
                        output.append("Gemini summary\n" + plain(result))
                        show = details
                    else:
                        output.append(
                            "Gemini citation check failed. Local notes follow."
                        )
                except Exception as exc:
                    code = next(
                        (
                            k
                            for k in (
                                "400",
                                "401",
                                "403",
                                "404",
                                "429",
                                "500",
                                "502",
                                "503",
                                "504",
                            )
                            if re.search(r"\b" + k + r"\b", str(exc))
                        ),
                        "connection or model error",
                    )
                    self.resume = time.monotonic() + 60
                    output.append(
                        f"Gemini unavailable ({code}). Local mode for 60 seconds."
                    )
        if show and notes:
            output.append(source_text)
        for doc in private:
            output.append(
                "Local reference | " + doc.metadata["source"] + "\n" + doc.page_content
            )
        if refs:
            output.append(
                "Check current requirements\n"
                + "\n".join(" ".join(ids) + " " + url for url, ids in refs.items())
            )
        return "\n\n".join(output)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("country", choices=base.COUNTRIES, type=str.lower)
    cli.add_argument("--semantic", action="store_true")
    cli.add_argument("--gemini", action="store_true")
    cli.add_argument("--model")
    cli.add_argument("--report", type=Path)
    cli.add_argument("--details", action="store_true")
    cli.add_argument("--ask")
    cli.add_argument(
        "--engine", choices=("guides", "rules", "keyword"), default="guides"
    )
    cli.add_argument("--diagnose", action="store_true")
    a = cli.parse_args()
    if a.diagnose:
        base.legacy.probe()
        return
    if a.engine == "keyword" and a.semantic:
        cli.error("Use --semantic with guides or rules.")
    key = None
    if a.engine != "keyword":
        docs = guides(a.country) if a.engine == "guides" else base.load(a.country)
        store = base.Store(docs, a.semantic)
        print(
            f"{a.country.upper()} | FAISS | {store.encoder.mode} | {len(docs)} chunks"
        )
    llm = None
    if a.gemini:
        cfg = base.dotenv_values(base.ROOT / ".env", interpolate=False)
        key = (
            os.getenv("GEMINI_API_KEY")
            or cfg.get("GEMINI_API_KEY")
            or getpass.getpass("Gemini key (hidden, Enter for local): ")
        ).strip()
        if key:
            model = (
                a.model or os.getenv("GEMINI_MODEL") or cfg.get("GEMINI_MODEL") or MODEL
            )
            if a.engine == "keyword":
                os.environ["GEMINI_MODEL"] = model
            else:
                try:
                    llm = base.build_model(key, model)
                    print("Model requested:", model)
                except Exception:
                    print("Client unavailable. Local retrieval enabled.")
    report = base.legacy.read(a.report) if a.report else None
    if a.engine == "guides":
        agent = Guide(a.country, store, llm, report)
    elif a.engine == "rules":
        agent = base.Agent(a.country, store, llm, report)
    while True:
        q = a.ask if a.ask is not None else input("You (exit to quit) > ")
        if q.strip().lower() in {"quit", "exit"}:
            break
        if a.engine == "keyword":
            print(base.legacy.answer(a.country, q, key, report))
        elif a.engine == "rules":
            print(agent.answer(q))
        else:
            print(agent.answer(q, a.details))
        if a.ask is not None:
            break


if __name__ == "__main__":
    try:
        main()
    except (EOFError, KeyboardInterrupt):
        pass
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        raise SystemExit(
            "Check guide JSON, Phase 3 and 5 profiles, reference files and optional report."
        )
