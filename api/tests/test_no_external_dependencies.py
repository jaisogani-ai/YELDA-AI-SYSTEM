"""The air-gap claim, enforced.

ARCHITECTURE.md states: no API keys, no outbound calls, no LLM SDK, runs
air-gapped. Each of those is a claim a reviewer can check in ninety seconds, so
each gets a test that fails when it stops being true.
"""

from __future__ import annotations

import ast
import importlib.util
import re
from pathlib import Path

import pytest

API_ROOT = Path(__file__).resolve().parents[1] / "yelda"
REPO = Path(__file__).resolve().parents[2]


def _py_files() -> list[Path]:
    return [p for p in API_ROOT.rglob("*.py") if "__pycache__" not in str(p)]


# --- no LLM in the query path ---------------------------------------------

LLM_SDKS = [
    "openai", "anthropic", "cohere", "mistralai", "litellm",
    "langchain", "llama_index", "google.generativeai", "replicate",
    "together", "groq",
]


def test_no_llm_sdk_is_installed():
    """Not merely unused — not installed, so it cannot be reached."""
    for lib in LLM_SDKS:
        root = lib.split(".")[0]
        assert importlib.util.find_spec(root) is None, \
            f"an LLM SDK is importable: {lib}"


def test_no_module_imports_an_llm_sdk():
    for path in _py_files():
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                assert n.split(".")[0] not in LLM_SDKS, f"{path.name} imports {n}"


# --- no outbound network at runtime ---------------------------------------

OUTBOUND = re.compile(
    r"(requests\.(get|post|put|patch|delete)|urllib\.request\.urlopen|"
    r"httpx\.(get|post|Client)|aiohttp\.|socket\.create_connection)")


def test_no_runtime_module_makes_an_outbound_call():
    """A police platform that phones home on every query is not deployable."""
    for path in _py_files():
        text = path.read_text()
        for m in OUTBOUND.finditer(text):
            line_no = text[: m.start()].count("\n") + 1
            line = text.splitlines()[line_no - 1].strip()
            if line.startswith(("#", "*", '"""', "'''")):
                continue
            pytest.fail(f"{path.name}:{line_no} makes an outbound call: {m.group(0)}")


# --- no secrets ------------------------------------------------------------

SECRET = re.compile(
    r"(api[_-]?key|secret|passwd|password|bearer|access[_-]?token)"
    r"\s*[:=]\s*['\"][^'\"]{8,}['\"]", re.IGNORECASE)

VENDOR_KEY = re.compile(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})")


def test_no_hardcoded_secret_anywhere_in_the_backend():
    for path in _py_files() + list(API_ROOT.rglob("*.yaml")):
        text = path.read_text()
        for pattern, label in ((SECRET, "credential-shaped assignment"),
                               (VENDOR_KEY, "vendor API key")):
            m = pattern.search(text)
            assert m is None, f"{path.name} contains a {label}: {m.group(0)[:24]}…"


def test_every_env_var_is_deployment_config_not_a_secret():
    """The four env vars are all non-secret by construction."""
    found = set()
    for path in _py_files() + [REPO / "functions" / "yelda_api" / "main.py"]:
        if not path.exists():
            continue
        found |= set(re.findall(r"os\.environ(?:\.get)?\(?\[?['\"]([A-Z_]+)['\"]",
                                path.read_text()))
    allowed = {"YELDA_DB", "YELDA_STORAGE", "YELDA_PATH_PREFIX",
               "YELDA_SUPPRESS_HOLDOUT_MARKER", "CATALYST_PROJECT_ID",
               "X_ZOHO_CATALYST_PROJECT_ID", "CATALYST_FUNCTION_NAME",
               "NEXT_PUBLIC_API"}
    unexpected = found - allowed
    assert not unexpected, (
        f"undeclared environment variables: {sorted(unexpected)}. "
        f"Add to the allow-list deliberately, so a secret cannot arrive quietly."
    )


# --- the claim in the docs matches the code -------------------------------

def test_architecture_doc_claims_match_reality():
    doc = (REPO / "ARCHITECTURE.md").read_text()
    for claim in ["no large language model", "air-gapped", "none"]:
        assert claim.lower() in doc.lower()
    # The doc names the single safe socket for an LLM. If that section is
    # removed, the "designed for one" argument stops being true.
    assert "PARAPHRASE NORMALISER" in doc
