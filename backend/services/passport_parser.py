
import re
import json

from pathlib import Path
from datetime import datetime, date
from rapidfuzz import fuzz

from passport_ocr import (
    extract_passport_text,
    extract_mrz_region,
    extract_file_number
)
from mrz_parser import parse_mrz


# Passport field labels
FIELD_LABELS = {
    "surname": "surname",
    "given_name": "given name",
    "date_of_birth": "date of birth",
    "gender": "sex",
    "place_of_birth": "place of birth",
    "place_of_issue": "place of issue",
    "date_of_issue": "date of issue",
    "date_of_expiry": "date of expiry",
    "father_name": "name of father",
    "mother_name": "name of mother",
    "spouse_name": "name of spouse",
    "address": "address",
    "file_number": "file no"
}


# Normalize OCR text
def normalize_text(text):

    text = text.lower()
    text = re.sub(r"[^a-z0-9 ]", " ", text)

    return " ".join(text.split())


# Identify passport field labels
def identify_label(text):

    normalized = normalize_text(text)

    # A merged "Surname / Given Name(s)" line ends at the given-name label.
    if re.search(r"\bgiven\s*names?\b", normalized):
        return "given_name"
    if re.fullmatch(r"sur name", normalized):
        return "surname"

    aliases = {
        "sumame": "surname",
        "surame": "surname",
        "surname": "surname",
        "given name": "given_name",
        "date of birth": "date_of_birth",
        "sex": "gender",
        "place of birth": "place_of_birth",
        "place of issue": "place_of_issue",
        "pace of issue": "place_of_issue",
        "date of issue": "date_of_issue",
        "dete of tssue": "date_of_issue",
        "date of expiry": "date_of_expiry",
        "da of expiny": "date_of_expiry",
        "name of father": "father_name",
        "name of mother": "mother_name",
        "name of spouse": "spouse_name",
        "nomof spouse": "spouse_name",
        "address": "address",
        "file no": "file_number",
        "narn ofmother": "mother_name",
        "narn of mother": "mother_name",
        "name ofmother": "mother_name",
        "nam of mother": "mother_name",
        "name of mother": "mother_name",
    }

    # Match known labels and OCR mistakes
    for alias, field in aliases.items():

        if re.search(
            r"\b" + re.escape(alias) + r"\b",
            normalized
        ):
            return field

    # Avoid fuzzy matching uppercase passport values
    if text.isupper():
        return None

    best_field = None
    best_score = 0

    # Fuzzy matching for incorrectly recognized labels
    for field, label in FIELD_LABELS.items():

        if len(normalized) < len(label) * 0.7:
            continue

        score = fuzz.partial_ratio(
            normalized, label
        )

        if score > best_score and score >= 80:

            best_field = field
            best_score = score

    return best_field


# Convert dates to YYYY-MM-DD format
def normalize_date(value):

    try:

        return datetime.strptime(
            value, "%d/%m/%Y"
        ).date().isoformat()

    except (ValueError, TypeError):

        return None


# Validate extracted field values
def is_valid_value(field, value):

    if field.startswith("date_"):

        return normalize_date(value) is not None

    if field == "gender":

        return value in ["M", "F", "X"]

    if field == "file_number":

        return bool(
            re.fullmatch(r"[A-Z0-9]{10,20}", value)
        )

    if field in [
        "surname",
        "given_name",
        "father_name",
        "mother_name",
        "spouse_name"
    ]:

        return bool(
            re.fullmatch(r"[A-Z][A-Z .'-]+", value)
        )

    return bool(
        re.search(r"[A-Z]{2,}", value)
    )


# Main passport parser
def parse_passport(ocr_results):

    texts = [
        item["text"].strip()
        for item in ocr_results
        if item.get("text")
    ]

    passport = {
        "document_type": "passport",
        "country_code": None,
        "passport_number": None,
        "surname": None,
        "given_name": None,
        "nationality": None,
        "gender": None,
        "date_of_birth": None,
        "place_of_birth": None,
        "place_of_issue": None,
        "date_of_issue": None,
        "date_of_expiry": None,
        "father_name": None,
        "mother_name": None,
        "spouse_name": None,
        "address": None,
        "file_number": None,
        "is_expired": None,
        "mrz_valid": None,
        "requires_manual_review": True
    }

    # Extract passport number and nationality
    for text in texts:

        upper = text.upper()

        if re.fullmatch(r"[A-Z][0-9]{7}", upper):

            if passport["passport_number"] is None:

                passport["passport_number"] = upper

        if re.search(r"\bINDIAN\b", upper):

            passport["nationality"] = "INDIAN"
            passport["country_code"] = "IND"

    # Extract passport fields
    pending_fields = []
    name_labels = set()
    given_headers = []
    given_from_exact_label = False
    address_lines = []
    collecting_address = False

    for text in texts:

        field = identify_label(text)
        upper = text.upper().strip()

        if field:

            # Never let an empty name take the next labelled field's value.
            # Keep the independent queue for paired dates and gender.
            pending_fields[:] = [key for key in pending_fields
                                 if key not in ("surname", "given_name")]
            if field in ("surname", "given_name"):
                name_labels.add(field)
                if field == "given_name":
                    given_headers.append(normalize_text(text))

            # Stop address collection at the next label
            collecting_address = False

            # Prevent empty spouse field from taking
            # the value of another field
            if "spouse_name" in pending_fields:

                pending_fields.remove("spouse_name")

            # Start collecting multiline address
            if field == "address":

                pending_fields.clear()
                collecting_address = True
                continue

            # Retain consecutive date and gender labels
            # because OCR may detect labels before values
            if field not in pending_fields:

                pending_fields.append(field)

            continue

        # Unmapped headers and short metadata are also name boundaries.
        if (upper in {"IND", "INDIAN", "M", "F", "X", "P"}
                or normalize_text(text) in {"nationality", "passport no",
                                            "passport number", "country code", "type"}
                or "<" in upper or ">" in upper):
            pending_fields[:] = [key for key in pending_fields
                                 if key not in ("surname", "given_name")]
            if normalize_text(text) in {"nationality", "passport no",
                                         "passport number", "country code", "type"}:
                continue

        # Skip MRZ lines
        if len(upper) >= 30 and "<" in upper:

            continue

        # Skip repeated passport numbers
        if re.fullmatch(r"[A-Z][0-9]{7}", upper):

            continue

        # Collect multiline address
        if collecting_address:

            if len(upper) > 3:

                address_lines.append(upper)

            continue

        # Extract normal field values
        for pending in pending_fields.copy():

            if is_valid_value(pending, upper):

                if pending.startswith("date_"):

                    passport[pending] = normalize_date(
                        upper
                    )

                else:

                    passport[pending] = upper
                if pending == "given_name":
                    given_from_exact_label = given_headers[-1] in {
                        "given name", "given names", "given name s"
                    }

                pending_fields.remove(pending)

                break

    # Combine all address lines
    if address_lines:

        passport["address"] = ", ".join(
            address_lines
        )

    # Record the printed values before MRZ fallback can fill a missing name.
    printed_given = passport.get("given_name")
    printed_surname = passport.get("surname")
    # An absent surname label is inconclusive. Require a printed
    # given name from one explicit label plus independent MRZ agreement below.
    single_name_supported = given_from_exact_label and len(given_headers) == 1

    # Parse machine-readable zone
    mrz = parse_mrz(ocr_results)

    passport["mrz_valid"] = mrz["mrz_valid"]
    passport["mrz_status"] = mrz["mrz_status"]

    conflicts = []

    # Compare OCR information with validated MRZ
    if mrz["mrz_valid"] is True:

        fields_to_compare = [
            "passport_number",
            "surname",
            "given_name",
            "country_code",
            "gender",
            "date_of_birth",
            "date_of_expiry"
        ]

        for field in fields_to_compare:

            mrz_value = mrz.get(field)
            visual_value = passport.get(field)

            # The MRZ check digits do not cover the name line. A single
            # printed name can be encoded in the MRZ surname position.
            if field == "surname" and not visual_value and mrz_value and name_labels:
                conflicts.append("surname")
                continue

            if (
                visual_value
                and mrz_value
                and visual_value != mrz_value
            ):

                conflicts.append(field)

            elif mrz_value:

                passport[field] = mrz_value

    # Passport expiry validation
    expiry = passport["date_of_expiry"]

    if expiry:

        passport["is_expired"] = (
            date.fromisoformat(expiry) < date.today()
        )

    # Check required fields
    required_fields = [
        "passport_number",
        "surname",
        "given_name",
        "nationality",
        "date_of_birth",
        "date_of_expiry"
    ]

    given_only = bool(passport["given_name"] and not passport["surname"])
    if given_only:
        required_fields.remove("surname")

    missing_fields = [
        field
        for field in required_fields
        if not passport.get(field)
    ]

    passport["missing_fields"] = missing_fields

    passport["conflicting_fields"] = conflicts

    # Determine whether manual review is required
    passport["requires_manual_review"] = (
        bool(missing_fields)
        or (given_only and not (
            single_name_supported and printed_given and not printed_surname
            and mrz.get("mrz_valid") is True
            and mrz.get("surname") == ""
            and mrz.get("given_name") == printed_given
        ))
        or bool(conflicts)
        or passport["mrz_valid"] is not True
    )

    return passport


# Test the passport parser
if __name__ == "__main__":

    project_root = Path(
        __file__
    ).resolve().parents[2]

    image_path = (
        project_root
        / "data"
        / "raw"
        / "sample_passport.jpg"
    )

    if not image_path.exists():

        print("Passport image not found!")
        print(f"Expected location: {image_path}")

    else:

        try:

            print("Extracting passport information...")

            # Run PaddleOCR
            ocr_results = extract_passport_text(
                image_path
            )

            # Convert OCR results into structured JSON
            # Dedicated MRZ extraction
            mrz_results = extract_mrz_region(image_path)

            # Remove incomplete MRZ candidates
            # from the general OCR output
            general_results = [
                item for item in ocr_results
                if not (
                    len(item["text"]) >= 30
                    and "<" in item["text"]
                )
            ]

            # Combine general OCR and dedicated MRZ
            combined_results = general_results + mrz_results

            # Generate structured passport information
            passport_data = parse_passport(combined_results)

            # Dedicated file number extraction
            passport_data["file_number"] = extract_file_number(
                image_path
            )   

            print("\nStructured Passport Information:\n")

            print(
                json.dumps(
                    passport_data,
                    indent=4,
                    ensure_ascii=False
                )
            )

            print("\nPassport parsing completed!")

        except Exception as e:

            print(f"\nPassport parsing error: {e}")
