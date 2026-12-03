"""List API routes and fail on duplicates.  Run from the repo root:  SECRET_KEY=x python scripts/check_routes.py"""
import os
import sys

os.environ.setdefault("SECRET_KEY", "check-routes")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.main import app  # noqa: E402

seen: set[tuple[str, str]] = set()
dupes: list[tuple[str, str]] = []
for path, methods in sorted(app.openapi()["paths"].items()):
    for method in sorted(methods):
        key = (method.upper(), path)
        if key in seen:
            dupes.append(key)
        seen.add(key)
        print(f"{method.upper():6} {path}")
if dupes:
    print("DUPLICATE ROUTES:", dupes)
    raise SystemExit(1)
print(f"\n{len(seen)} routes OK")
