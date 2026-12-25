
import re
from datetime import datetime, date


def calculate_checksum(value):

    weights = [7, 3, 1]
    total = 0

    for index, char in enumerate(value):

        if "0" <= char <= "9":
            number = int(char)

        elif "A" <= char <= "Z":
            number = ord(char) - ord("A") + 10

        elif char == "<":
            number = 0

        else:
            raise ValueError("Invalid MRZ character")

        total += number * weights[index % 3]

    return str(total % 10)


def validate_checksum(value, check_digit):

    return calculate_checksum(value) == check_digit


def extract_mrz_lines(ocr_results):

    candidates = []

    for item in ocr_results:

        text = item["text"].upper()

        text = re.sub(r"\s+", "", text)
        text = text.replace(">", "<")

        if re.fullmatch(r"[A-Z0-9<]{35,46}", text):
            candidates.append(text)

    for index in range(len(candidates) - 1):

        line1 = candidates[index]
        line2 = candidates[index + 1]

        if (
            len(line1) == 44
            and len(line2) == 44
            and line1.startswith("P<")
        ):
            return line1, line2

    return None, None


def format_mrz_date(value, birth=False):

    try:
        parsed = datetime.strptime(value, "%y%m%d").date()

        if birth and parsed > date.today():
            parsed = parsed.replace(
                year=parsed.year - 100
            )

        return parsed.isoformat()

    except ValueError:
        return None


def parse_mrz(ocr_results):

    line1, line2 = extract_mrz_lines(ocr_results)

    if not line1 or not line2:

        return {
            "mrz_valid": None,
            "mrz_status": "Complete MRZ not detected",
            "requires_manual_review": True
        }

    names = line1[5:].split("<<", 1)

    surname = names[0].replace("<", " ").strip()

    given_name = (
        names[1].replace("<", " ").strip()
        if len(names) > 1 else ""
    )

    checks = {
        "passport_number": validate_checksum(
            line2[0:9], line2[9]
        ),
        "date_of_birth": validate_checksum(
            line2[13:19], line2[19]
        ),
        "date_of_expiry": validate_checksum(
            line2[21:27], line2[27]
        ),
        "personal_number": (
            validate_checksum(line2[28:42], line2[42])
            or (
                line2[28:42] == "<" * 14
                and line2[42] == "<"
            )
        ),
        "composite": validate_checksum(
            line2[0:10]
            + line2[13:20]
            + line2[21:43],
            line2[43]
        )
    }

    valid = all(checks.values())

    return {
        "document_type": "passport",
        "country_code": line1[2:5],
        "passport_number": line2[0:9].replace("<", ""),
        "surname": surname,
        "given_name": given_name,
        "nationality_code": line2[10:13],
        "date_of_birth": format_mrz_date(
            line2[13:19], birth=True
        ),
        "gender": line2[20],
        "date_of_expiry": format_mrz_date(
            line2[21:27]
        ),
        "checksum_results": checks,
        "mrz_valid": valid,
        "mrz_status": (
            "Checksums passed"
            if valid else "Checksum mismatch"
        ),
        "requires_manual_review": not valid
    }
