"""Provision once from the project root. Never display the signing key."""
import re
import secrets
from dotenv import dotenv_values
from backend.database.connection import ENV

NAME = "VISAPILOT_JWT_KEY"


def signing_key():
    value = dotenv_values(ENV, interpolate=False, encoding="utf-8-sig").get(NAME)
    if not value or not re.fullmatch(r"[0-9a-f]{128}", value):
        raise ValueError("Run backend.auth.configure")
    return bytes.fromhex(value)


def configure():
    if not ENV.is_file() or ENV.is_symlink():
        raise SystemExit("Expected the regular Phase 10A .env file.")
    if NAME in dotenv_values(ENV, interpolate=False, encoding="utf-8-sig"):
        try:
            signing_key()
        except ValueError:
            raise SystemExit("Existing JWT key has an unexpected format. No changes made.") from None
        print("JWT key already configured.")
        return
    with ENV.open("a", encoding="utf-8") as f:
        f.write(f"\n{NAME}={secrets.token_hex(64)}\n")
    signing_key()
    print("JWT key configured locally.")


if __name__ == "__main__":
    configure()
