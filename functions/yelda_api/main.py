"""Catalyst Advanced I/O entry point.

Catalyst hands an Advanced I/O function a Flask `Request` (WSGI). YELDA's API is
FastAPI (ASGI). `a2wsgi.ASGIMiddleware` bridges the two, so the entire
application — every route, the semantic layer, the DSL compiler, the engines —
runs unmodified. There is no Catalyst-specific fork of the API, and nothing in
`yelda/` knows it is deployed here.

WHAT WORKS ON CATALYST AND WHAT DOES NOT

Reads: everything. The seeded corpus is bundled read-only with the function and
is identical on every cold start.

Writes: NOT DURABLE without Catalyst Data Store. Catalyst Functions run on an
ephemeral filesystem, so a write to the bundled SQLite is lost when the
container recycles and is invisible to concurrent invocations. Rather than
pretend otherwise, `yelda.storage` reports the mode and the API attaches a
warning to every write response. The table-by-table Data Store migration is at
`/governance/storage`.

This file is deliberately thin. Deployment glue that contains logic is
deployment glue that drifts from what was tested.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# The yelda package is vendored alongside this file at build time (see
# tools/build_catalyst.sh), so the function is self-contained.
for candidate in (HERE, HERE / "vendor"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

# Tell the application it is serverless BEFORE importing it, so the storage
# layer picks the honest default rather than assuming durability.
os.environ.setdefault("YELDA_STORAGE", "serverless_ephemeral")
os.environ.setdefault("YELDA_DB", str(HERE / "yelda.db"))

from a2wsgi import ASGIMiddleware          # noqa: E402
from flask import Request, Response        # noqa: E402

from yelda.api import app as fastapi_app   # noqa: E402

_wsgi_app = ASGIMiddleware(fastapi_app)


def handler(request: Request):
    """Catalyst Advanced I/O handler.

    Replays the incoming Flask request through the FastAPI application via its
    WSGI environ and returns the response unchanged. Status, headers and body
    all pass through, so binary responses — the generated brief PDF, the CSV
    template — work without special-casing.
    """
    status_headers: dict = {}

    def start_response(status: str, headers, exc_info=None):
        status_headers["status"] = status
        status_headers["headers"] = headers
        return lambda _b: None

    environ = dict(request.environ)
    # Catalyst mounts the function under a path prefix; strip it so FastAPI's
    # routes match the paths the application actually declares.
    prefix = os.environ.get("YELDA_PATH_PREFIX", "")
    if prefix and environ.get("PATH_INFO", "").startswith(prefix):
        environ["PATH_INFO"] = environ["PATH_INFO"][len(prefix):] or "/"

    chunks = list(_wsgi_app(environ, start_response))
    body = b"".join(chunks)

    status = status_headers.get("status", "500 Internal Server Error")
    code = int(status.split(" ", 1)[0])
    response = Response(body, status=code)
    for key, value in status_headers.get("headers", []):
        # Content-Length is recomputed by Flask; setting it twice truncates.
        if key.lower() == "content-length":
            continue
        response.headers[key] = value
    return response
