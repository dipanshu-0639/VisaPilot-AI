"""Local travel planning checks for ordinary Indian passport holders in India."""
import argparse
import calendar
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def key(value):
    return "_".join(str(value or "").upper().split())


def add_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, calendar.monthrange(year, month + 1)[1]))


def rules_for(destination):
    for path in sorted((ROOT / "data" / "visa_rules").glob("*.json")):
        raw = path.read_text(encoding="utf-8-sig").strip()
        if not raw:
            continue
        rule = json.loads(raw)
        if key(destination) in map(key, rule["aliases"]):
            return rule
    raise ValueError("Unsupported destination. Try UAE, Singapore, Thailand or Japan.")


def evaluate(passport, destination, travel_date, return_date, documents=(),
             travel_purpose="tourism", passport_type="ordinary", today=None):
    rule = rules_for(destination)
    nationality = key(passport.get("nationality") or passport.get("nationality_code"))
    if nationality in ("INDIA", "INDIAN"):
        nationality = "IND"
    if (nationality != rule["nationality"] or
            key(passport.get("country_code") or nationality) != rule["nationality"] or
            key(travel_purpose) != key(rule["purpose"]) or
            key(passport_type) != key(rule["passport_type"])):
        raise ValueError("Only Indian ordinary passports for tourism are supported.")
    start, end = map(date.fromisoformat, [travel_date, return_date])
    if start < (today or date.today()) or end < start:
        raise ValueError("Use upcoming dates with departure on or after arrival.")
    if rule.get("effective_from", "") > start.isoformat():
        raise ValueError("Trip predates these rules.")
    if isinstance(documents, str):
        raise ValueError("Pass documents as a list of checklist IDs.")
    days = (end - start).days + 1
    options = rule["stay_options_days"]
    limit = next((n for n in options if days <= n), None)
    issues = []
    review = list(rule["review"])
    if options and limit is None:
        issues.append("Trip exceeds the selected route. Check another visa category.")
    months = rule["months_from_entry"]
    threshold = max(end, add_months(start, months or 0))
    expiry = passport.get("date_of_expiry")
    if not expiry:
        issues.append("Missing passport expiry.")
    elif date.fromisoformat(expiry) < threshold:
        issues.append("Passport expires before the screening threshold.")
    if (passport.get("requires_manual_review") is not False or
            passport.get("mrz_valid") is not True or passport.get("missing_fields") or
            passport.get("conflicting_fields")):
        review.append("Review passport extraction and MRZ before relying on these results.")
    supplied = set(documents)
    unknown = supplied.difference(rule["checklist"])
    if unknown:
        raise ValueError("Unknown checklist IDs: " + ", ".join(sorted(unknown)))
    missing = [doc for doc in rule["checklist"] if doc not in supplied]
    return dict(destination=destination, route=rule["route"], days_inclusive=days,
                duration_limit_to_check=limit, minimum_expiry_screen=threshold.isoformat(),
                months_from_entry=months, issues=issues, checklist=rule["checklist"],
                missing_documents=missing, requires_manual_review=True,
                review=review, status="action_needed" if issues or missing else "review_needed",
                checked=rule["checked"], sources=rule["sources"])


def from_image(path):
    # Load PaddleOCR only when requested. Keep crop results out of address parsing.
    import sys
    services = str(Path(__file__).resolve().parent)
    if services not in sys.path:
        sys.path.insert(0, services)
    from passport_ocr import extract_passport_text, extract_mrz_region
    from passport_parser import parse_passport
    from mrz_parser import parse_mrz
    rows = extract_passport_text(path)
    if parse_mrz(rows)["mrz_valid"] is not True:
        crop = extract_mrz_region(path)
        if parse_mrz(crop)["mrz_valid"] is True:
            rows = crop + rows
    return parse_passport(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination")
    cli.add_argument("arrival")
    cli.add_argument("departure")
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--image", type=Path)
    source.add_argument("--passport", type=Path)
    source.add_argument("--demo", action="store_true")
    cli.add_argument("--docs", nargs="*", default=[])
    args = cli.parse_args()
    try:
        if args.demo:
            data = dict(nationality="INDIAN", date_of_expiry="2033-12-31",
                        mrz_valid=True, requires_manual_review=False)
        elif args.passport:
            data = json.loads(args.passport.read_text(encoding="utf-8-sig"))
        else:
            data = from_image(args.image)
        if not isinstance(data, dict):
            raise ValueError("Expected one passport JSON object.")
        result = evaluate(data, args.destination, args.arrival, args.departure, args.docs)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, ImportError, TypeError) as error:
        cli.error(str(error))
