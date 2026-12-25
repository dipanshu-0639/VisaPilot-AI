"""Run only in the build layer. Never rewrite the Windows database file."""
import re
from pathlib import Path

def adapt(source):
    pattern = r"""\bhost\s*=\s*(['"])127\.0\.0\.1\1"""
    if len(re.findall(pattern, source)) != 1:
        raise ValueError("Expected one loopback PostgreSQL host in connection.py. Review that file first.")
    return re.sub(pattern, 'host="host.docker.internal"', source)

if __name__ == "__main__":
    if Path.cwd() != Path("/app"):
        raise SystemExit("Image build only")
    file = Path("/app/backend/database/connection.py")
    result = adapt(file.read_text(encoding="utf-8-sig"))
    compile(result, str(file), "exec")
    file.write_text(result, encoding="utf-8")
