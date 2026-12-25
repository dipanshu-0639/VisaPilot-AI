"""Transparent phrase matching for English-language documents."""
import re
from datetime import datetime

PATTERNS = {
    "employment_letter": (r"employment (?:letter|certificate|verification)|letter of employment|certificate of employment", r"employee|employed|designation|position|salary"),
    "passport": (r"\bpassport\b|p<ind", r"\bsurname\b|p<ind", r"date of birth|nationality"),
    "bank_statement": (r"bank statement|statement of account|account statement",
                       r"balance|transaction|account number"),
    "flight_ticket": (r"flight ticket|e.ticket|boarding pass|flight reservation",
                      r"\bpnr\b|flight number|flight no|airline"),
    "hotel_booking": (r"hotel|accommodation", r"check.in|check.out|reservation number"),
    "itinerary": (r"travel itinerary|schedule of stay|daily itinerary",
                  r"day\s*1\b|activities|arrival date"),
    "application_form": (r"visa application|application for (?:a )?visa",
                         r"surname|applicant|form 14a"),
    "insurance": (r"travel insurance|health insurance", r"policy|coverage"),
}


def classify(text):
    line = " ".join(text.lower().split())
    matches = [kind for kind, rules in PATTERNS.items()
               if all(re.search(rule, line) for rule in rules)]
    if len(matches) > 1:
        return "ambiguous"
    return matches[0] if matches else "unknown"


def tokens(name):
    return sorted(re.findall(r"[a-z]+", name.lower()))


def check_fields(text, kind, passport, arrival, departure):
    flags = []
    names = re.findall(
        r"(?im)^[ \t]*(?:passenger|employee|guest|account holder|travell?er|applicant|insured|full)"
        r"(?: name)?[ \t]*[:\-][ \t]*([^\r\n]+)", text)
    reference = tokens((passport.get("given_name") or "") + " " + (passport.get("surname") or ""))
    if not names or not reference:
        flags.append("name_unconfirmed")
    elif any(tokens(name) != reference for name in names):
        flags.append("name_mismatch")
    if kind in {"hotel_booking", "flight_ticket", "itinerary"}:
        for label, expected, field in [
            (r"arrival date|check[ -]?in(?: date)?|trip start", arrival, "arrival"),
            (r"return date|check[ -]?out(?: date)?|trip end", departure, "return")]:
            values = re.findall(r"(?im)^[ \t]*(?:" + label + r")[ \t]*:[ \t]*([^\r\n]+)", text)
            if not values:
                flags.append(field + "_unconfirmed")
            for value in values:
                try:
                    fmt = "%d/%m/%Y" if "/" in value else "%Y-%m-%d"
                    if datetime.strptime(value.strip(), fmt).date().isoformat() != expected:
                        flags.append(field + "_mismatch")
                except ValueError:
                    flags.append(field + "_unreadable")
    return sorted(set(flags))
