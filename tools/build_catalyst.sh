#!/usr/bin/env bash
#
# Assemble a deployable Catalyst bundle.
#
# The function must be SELF-CONTAINED: Catalyst installs requirements.txt in the
# build container but does not know about this repo's layout, so the yelda
# package and the seeded database are vendored beside main.py.
#
# The database is seeded HERE, not in the build container, because seeding is
# deterministic and takes ~20s — doing it at deploy time would make every deploy
# slower and could produce a different corpus if the seed script ever changed
# between build and deploy.

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FN="$ROOT/functions/yelda_api"

echo "==> seeding the corpus (deterministic)"
cd "$ROOT/api"
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=python3; fi
$PY -m yelda.seed >/dev/null
$PY -c "import sqlite3; c=sqlite3.connect('yelda.db'); print('   ', format(c.execute('SELECT COUNT(*) FROM fir').fetchone()[0], ','), 'FIRs')"

echo "==> vendoring the yelda package"
rm -rf "$FN/vendor"
mkdir -p "$FN/vendor"
cp -R "$ROOT/api/yelda" "$FN/vendor/yelda"
find "$FN/vendor" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find "$FN/vendor" -name "*.pyc" -delete 2>/dev/null || true

echo "==> compacting and copying the database"
# VACUUM before bundling: the seed leaves free pages behind, and a function
# bundle is uploaded on every deploy.
$PY -c "import sqlite3; c=sqlite3.connect('yelda.db'); c.execute('VACUUM'); c.close()"
cp "$ROOT/api/yelda.db" "$FN/yelda.db"

echo "==> verifying Python 3.9 compatibility"
$PY - <<'PYCHECK'
import ast, pathlib, sys
bad = []
for p in pathlib.Path("../functions/yelda_api/vendor/yelda").rglob("*.py"):
    try:
        ast.parse(p.read_text(), feature_version=(3, 9))
    except SyntaxError as e:
        bad.append(f"{p}:{e.lineno} {e.msg}")
if bad:
    print("    FAIL — not valid Python 3.9:")
    for b in bad:
        print(f"      {b}")
    sys.exit(1)
print("    ok — the vendored package parses as Python 3.9")
PYCHECK

echo "==> building the client"
cd "$ROOT/web"
if [ -d node_modules ]; then
  # The build output is captured rather than discarded. Catalyst's build
  # container runs this same export and fails the whole deploy on a type error,
  # so a silent failure here is a deploy that breaks with no local warning.
  BUILD_LOG="$(mktemp)"
  if CATALYST_EXPORT=1 npx next build >"$BUILD_LOG" 2>&1 && [ -d out ]; then
    find "$ROOT/client" -mindepth 1 -not -name "client-package.json" \
         -exec rm -rf {} + 2>/dev/null || true
    cp -R out/. "$ROOT/client/"
    echo "    ok — $(find "$ROOT/client" -name '*.html' | wc -l | tr -d ' ') pages exported to client/"
    rm -f "$BUILD_LOG"
  else
    echo "    client export FAILED — Catalyst runs this same build and will"
    echo "    reject the deploy. Output follows:"
    echo ""
    sed 's/^/      /' "$BUILD_LOG"
    rm -f "$BUILD_LOG"
    exit 1
  fi
else
  echo "    skipped (run npm install in web/ first)"
fi

echo ""
echo "bundle ready:"
du -sh "$FN/vendor" "$FN/yelda.db" 2>/dev/null | sed 's/^/    /'
echo ""
echo "deploy with:  catalyst deploy"
echo ""
echo "NOTE: writes are not durable on Catalyst until the four write tables move"
echo "      to Data Store. GET /governance/storage returns the migration plan."
