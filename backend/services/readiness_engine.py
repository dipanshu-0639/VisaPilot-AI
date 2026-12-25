"""Phase 6. Local planning checklist, never an approval prediction."""
import argparse
import contextlib
from datetime import date
import json
from pathlib import Path
import sys

if __package__:
    from .document_verification import verify
    from .visa_rules_engine import from_image
else:
    from document_verification import verify
    from visa_rules_engine import from_image

WEIGHTS = dict(passport=25, trip_checks=20, supporting_documents=25,
               consistency=15, photo=15)


def score(passport, report, photo=None, today=None):
    today = today or date.today()
    candidates = set(report["candidate_documents"])
    problems = list(report["issues"])
    actions = []
    expiry = passport.get("date_of_expiry")
    valid = bool(expiry and date.fromisoformat(expiry) >= today
                 and passport.get("is_expired") is not True)
    clean = (valid and "passport" in candidates and passport.get("mrz_valid") is True
             and passport.get("requires_manual_review") is False
             and not passport.get("missing_fields") and not passport.get("conflicting_fields"))
    if not clean:
        candidates.discard("passport")
        actions.append("Check passport expiry, OCR fields and MRZ before relying on the result.")
    actions.extend(problems)
    checklist = report["checklist"]
    photo_ids = {"photo", "two_recent_colour_photos"}
    supporting = [key for key in checklist if key not in photo_ids | {"passport"}]
    supplied = [key for key in supporting if key in candidates]
    photo_ok = bool(photo and photo.get("status") == "manual_review"
                    and photo.get("metrics", {}).get("faces_detected") == 1
                    and photo.get("suggestions") == {})
    if photo_ok and "photo" in checklist:
        candidates.add("photo")
    if photo is None:
        actions.append("Run with --photo to check the portrait.")
    elif not photo_ok:
        actions.extend(photo.get("suggestions", {}).values())
        actions.append("Review the portrait and rerun the photo checks.")
    missing = [key for key in checklist if key not in candidates]
    if missing:
        actions.append("Confirm outstanding checklist items: " + ", ".join(missing))
    files = report["files"]
    flagged = [{"index": i, "type": f["type"], "flags": f["flags"]}
               for i, f in enumerate(files, 1) if f["flags"]]
    for row in flagged:
        actions.append(f"Check file {row['index']} ({row['type']}): " + ", ".join(row["flags"]))
    if not files:
        actions.append("Add supporting files for cross-document comparisons.")
    points = dict(passport=25 if clean else 0,
                  trip_checks=20 if valid and not problems else 0,
                  supporting_documents=round(25*len(supplied)/len(supporting),2) if supporting else 0,
                  consistency=round(15*(len(files)-len(flagged))/len(files),2) if clean and files else 0,
                  photo=15 if photo_ok else 0)
    return dict(destination=report["destination"], route=report["route"],
                preparedness_points=round(sum(points.values()),2), maximum=100,
                breakdown={k:dict(points=v,maximum=WEIGHTS[k]) for k,v in points.items()},
                status="action_needed" if actions else "manual_review",
                requires_manual_review=True, outstanding=missing, actions=actions,
                file_flags=flagged, photo_screen=photo["status"] if photo else "not_checked",
                manual_checks=report["review"], rules_checked=report["checked"],
                sources=report["sources"], meaning="Prototype checklist points only. No approval prediction.")


def evaluate_trip(passport, destination, arrival, departure, folder, portrait=None, today=None):
    report = verify(passport, destination, arrival, departure, folder, today=today)
    photo = None
    if portrait:
        if __package__:
            from .photo_validation import validate_photo
        else:
            from photo_validation import validate_photo
        country = {"JP":"Japan","JPN":"Japan","SG":"Singapore","SGP":"Singapore",
                   "TH":"Thailand","THA":"Thailand","AE":"UAE","ARE":"UAE",
                   "DUBAI":"UAE","UNITED ARAB EMIRATES":"UAE"}.get(
                       destination.strip().upper().replace("_"," "), destination)
        photo = validate_photo(portrait, country)
    return score(passport, report, photo, today)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination")
    parser.add_argument("arrival")
    parser.add_argument("departure")
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--photo", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo", action="store_true")
    group.add_argument("--image", type=Path)
    args = parser.parse_args()
    try:
        with contextlib.redirect_stdout(sys.stderr):
            if args.demo:
                passport = dict(given_name="Tara", surname="Sample", nationality="INDIAN",
                                date_of_expiry="2033-12-31", mrz_valid=True, requires_manual_review=False)
            else:
                passport = from_image(args.image)
            result = evaluate_trip(passport,args.destination,args.arrival,args.departure,
                                   args.folder,args.photo)
        result["passport_source"] = "synthetic_demo" if args.demo else "image"
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, RuntimeError, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
