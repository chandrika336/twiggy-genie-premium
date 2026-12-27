#!/usr/bin/env bash
# Writes dist/twiggy-genie.zip without dependencies, secrets, VCS data or macOS metadata.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=$(command -v python3 || command -v python)
"$PY" - <<'PY'
import os, zipfile
SKIP_DIRS = {"node_modules", ".venv", "venv", ".git", "__MACOSX", ".next", "__pycache__", ".pytest_cache", "dist", ".vercel"}
os.makedirs("dist", exist_ok=True)
with zipfile.ZipFile("dist/twiggy-genie.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk("."):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.endswith(".egg-info"))
        for name in sorted(files):
            secret = name == ".env" or (name.startswith(".env.") and name != ".env.example")
            if secret or name == ".DS_Store" or name.endswith((".pyc", ".db", ".db-wal", ".db-shm", ".zip", ".tsbuildinfo")):
                continue
            path = os.path.join(root, name)
            z.write(path, "twiggy-genie/" + os.path.relpath(path).replace(os.sep, "/"))
print("Wrote dist/twiggy-genie.zip")
PY
