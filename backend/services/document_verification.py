"""Cross-check supporting documents against Phase 2 and Phase 3."""
import argparse
import json
import sys
from pathlib import Path

if __package__:
    from .document_classifier import classify, check_fields
    from .document_extractor import extract_text
    from .visa_rules_engine import evaluate, from_image
else:
    from document_classifier import classify, check_fields
    from document_extractor import extract_text
    from visa_rules_engine import evaluate, from_image

# Candidate evidence only. Never infer physical possession, signature or funds.
MAPPING = {
    "bank_statement": "financial_or_alternative_evidence",
    "flight_ticket": "travel_ticket",
    "itinerary": "itinerary",
    "application_form": "application_form",
    "insurance": "health_insurance",
}


def verify(passport, destination, arrival, departure, folder, *, today=None):
    initial = evaluate(passport, destination, arrival, departure, today=today)
    folder = Path(folder)
    if not folder.is_dir():
        raise ValueError("Create a supporting documents folder first.")
    files = []
    candidates = set()
    clean = (passport.get("mrz_valid") is True and
             passport.get("requires_manual_review") is False and
             not passport.get("missing_fields") and not passport.get("conflicting_fields")
             and passport.get("date_of_expiry"))
    if clean:
        candidates.add("passport")
    for path in sorted(folder.iterdir()):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = extract_text(path)
        except ImportError:
            raise
        except Exception as exc:
            files.append(dict(file=path.name, type="unreadable", flags=[type(exc).__name__]))
            continue
        kind = classify(text)
        if kind in ("unknown", "ambiguous", "passport"):
            flags = ["inspect_manually"]
        else:
            flags = check_fields(text, kind, passport, arrival, departure)
        item = MAPPING.get(kind)
        if clean and not flags and item in initial["checklist"]:
            candidates.add(item)
        files.append(dict(file=path.name, type=kind, flags=flags))
    report = evaluate(passport, destination, arrival, departure, sorted(candidates), today=today)
    report["candidate_documents"] = sorted(candidates)
    report["files"] = files
    report["review"].append("Candidates indicate possible evidence only. Inspect originals and all flags.")
    if any(row["flags"] for row in files):
        report["status"] = "action_needed"
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination")
    cli.add_argument("arrival")
    cli.add_argument("departure")
    cli.add_argument("--folder", type=Path, required=True)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--image", type=Path)
    group.add_argument("--demo", action="store_true")
    args = cli.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if args.demo:
        passport = dict(given_name="TARA", surname="SAMPLE", nationality="INDIAN",
                        date_of_expiry="2033-12-31", mrz_valid=True, requires_manual_review=False)
    else:
        passport = from_image(args.image)
    result = verify(passport, args.destination, args.arrival, args.departure, args.folder)
    result["passport_source"] = "synthetic_demo" if args.demo else "image"
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
