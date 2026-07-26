"""The air-gap claim, enforced.

ARCHITECTURE.md makes a set of claims a reviewer can check in ninety seconds.
Each gets a test that fails when it stops being true.

The claim is NOT "this codebase can never talk to a model". It is narrower and
stronger, and these tests pin every clause of it:

    * the DEFAULT build is air-gapped — no key, no import, no outbound call
    * an LLM may live at exactly ONE socket, and nowhere else in the tree
    * that socket is opt-in, and a typo in config yields the air-gapped default
    * it is never handed case data — there is no parameter through which any
      could arrive
    * a policy refusal is never retried through it
"""

from __future__ import annotations

import ast
import inspect
import os
import re
from pathlib import Path

import pytest

from yelda.answer.builder import _is_retryable_refusal
from yelda.semantic import normaliser as norm

API_ROOT = Path(__file__).resolve().parents[1] / "yelda"
REPO = Path(__file__).resolve().parents[2]

# The one file permitted to reference an LLM SDK.
SOCKET = "normaliser.py"


def _py_files() -> list[Path]:
    return [p for p in API_ROOT.rglob("*.py") if "__pycache__" not in str(p)]


# --- the LLM is confined to socket ① ---------------------------------------

LLM_SDKS = [
    "openai", "anthropic", "cohere", "mistralai", "litellm",
    "langchain", "llama_index", "google.generativeai", "replicate",
    "together", "groq",
]


def _declares_llm_sdk(text: str) -> str | None:
    for lib in LLM_SDKS:
        root = lib.split(".")[0]
        if re.search(rf"^\s*[\"']?{re.escape(root)}\b", text.lower(), re.M):
            return root
    return None


def test_the_deployed_function_bundles_no_llm_sdk():
    """What Catalyst actually installs — the thing that gets procured.

    Asserted against the deploy manifest, not against whatever happens to be
    importable on a developer's laptop. The laptop is not the deployment, and
    the previous version of this test could not tell the two apart.
    """
    path = REPO / "functions" / "yelda_api" / "requirements.txt"
    found = _declares_llm_sdk(path.read_text())
    assert found is None, f"the deployed function would install an LLM SDK: {found}"


def test_a_default_install_pulls_in_no_llm_sdk():
    """`pip install -e .` yields the air-gapped build.

    The SDK lives in the `normaliser` extra, so reaching socket ① requires
    typing its name. It cannot arrive as a transitive surprise.
    """
    text = (REPO / "api" / "pyproject.toml").read_text()
    base = text.split("[project.optional-dependencies]")[0]
    found = _declares_llm_sdk(base)
    assert found is None, f"base dependencies include an LLM SDK: {found}"
    assert 'normaliser = ["anthropic' in text, \
        "the socket-① extra is undeclared; installing it would be undocumented"


def test_only_the_designated_socket_may_reference_an_llm_sdk():
    """One file, auditable in one sitting. Every other module stays clean."""
    for path in _py_files():
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for n in names:
                if n.split(".")[0] in LLM_SDKS:
                    assert path.name == SOCKET, \
                        f"{path.name} imports {n}; only {SOCKET} may."


def test_the_socket_imports_lazily_so_the_default_build_cannot_fail():
    """No module-level SDK import anywhere — including in the socket itself.

    A deployment with no SDK installed must import cleanly. If this import moves
    to module scope, the air-gapped default stops booting.
    """
    tree = ast.parse((API_ROOT / "semantic" / SOCKET).read_text())
    for node in tree.body:
        assert not isinstance(node, (ast.Import, ast.ImportFrom)) or \
            not any(a.split(".")[0] in LLM_SDKS
                    for a in ([x.name for x in node.names]
                              if isinstance(node, ast.Import)
                              else [node.module or ""])), \
            "the LLM SDK is imported at module scope"


# --- off by default --------------------------------------------------------

def test_default_configuration_selects_the_null_normaliser(monkeypatch):
    monkeypatch.delenv("YELDA_NORMALISER", raising=False)
    assert isinstance(norm.get_normaliser(), norm.NullNormaliser)


def test_a_typo_in_configuration_fails_closed(monkeypatch):
    """Misconfiguration must yield the air-gapped default, never a surprise call."""
    for value in ["Claude ", "gpt", "true", "1", "yes", ""]:
        monkeypatch.setenv("YELDA_NORMALISER", value)
        assert isinstance(norm.get_normaliser(), norm.NullNormaliser), \
            f"YELDA_NORMALISER={value!r} did not fail closed"


def test_null_normaliser_never_claims_to_have_applied_anything():
    p = norm.NullNormaliser().rephrase("how many cases in Belagavi")
    assert p.applied is False and p.rephrased is None and p.provider == "none"


# --- the socket cannot see case data ---------------------------------------

FORBIDDEN_PARAMS = {"conn", "rows", "principal", "fir", "fir_ids", "results",
                    "answer", "compiled", "cursor", "db"}


def test_the_prompt_builder_has_no_parameter_that_could_carry_case_data():
    """Structural, not aspirational: there is no argument to pass data through."""
    params = set(inspect.signature(norm.build_prompt).parameters)
    assert not params & FORBIDDEN_PARAMS, f"case data could reach the model: {params}"
    assert params == {"question", "vocabulary"}


def test_the_prompt_carries_only_the_question_and_governed_labels():
    vocabulary = ["Cases registered", "Conviction rate"]
    prompt = norm.build_prompt("how many in Belagavi", vocabulary)
    for leak in ["SELECT", "FROM fir", "station_id", "schema", "sqlite", "JOIN"]:
        assert leak.lower() not in prompt.lower(), f"prompt leaks {leak}"
    assert "how many in Belagavi" in prompt
    for label in vocabulary:
        assert label in prompt


def test_governed_vocabulary_is_labels_only_and_names_no_column():
    for label in norm.governed_vocabulary():
        assert "." not in label and "_" not in label, \
            f"vocabulary entry looks like an identifier, not a label: {label}"


# --- egress guard ----------------------------------------------------------

@pytest.mark.parametrize("question", [
    "status of FIR 214/2025",
    "cases linked to 9876543210",
    "complainant aadhaar 123456789012",
    "who filed ramesh@example.com",
    "x" * 250,
])
def test_identifier_bearing_questions_are_withheld_from_egress(question):
    assert norm.egress_block_reason(question) is not None, \
        "a question carrying an identifier was cleared for egress"


@pytest.mark.parametrize("question", [
    "how many cases transferred to CID last quarter",
    "ಬೆಳಗಾವಿಯಲ್ಲಿ ಎಷ್ಟು ಪ್ರಕರಣಗಳು",
    "conviction rate by district in 2025",
])
def test_ordinary_questions_are_permitted(question):
    assert norm.egress_block_reason(question) is None


# --- a policy refusal is never retried -------------------------------------

class _Answer:
    def __init__(self, code):
        self.response_type = "REFUSAL"
        self.refusal = {"reason_code": code}


def test_only_an_unresolved_measure_is_eligible_for_a_second_pass():
    assert _is_retryable_refusal(_Answer("UNRESOLVED_METRIC")) is True
    # Rephrasing a banned question until it resolves is the attack the refusal
    # layer exists to stop. These must never reach the socket.
    for banned in ["PERSON_LEVEL_SCORING", "PROTECTED_ATTRIBUTE",
                   "BELOW_CONFIDENCE_THRESHOLD", "OUT_OF_SCOPE"]:
        assert _is_retryable_refusal(_Answer(banned)) is False, \
            f"{banned} was eligible for retry through the normaliser"


# --- no outbound network outside the socket --------------------------------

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


def test_the_code_never_reads_a_credential_itself():
    """The key is the SDK's business, not ours.

    Nothing in this tree reads ANTHROPIC_API_KEY. The SDK resolves it from the
    environment, so no credential ever passes through code we wrote, appears in
    a traceback, or lands in a log line.
    """
    for path in _py_files():
        text = path.read_text()
        for name in ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_AUTH_TOKEN"]:
            for m in re.finditer(re.escape(name), text):
                line = text.splitlines()[text[: m.start()].count("\n")].strip()
                assert line.startswith(("#", "*")), \
                    f"{path.name} reads {name} in code, not just documentation"


def test_every_env_var_is_deployment_config_not_a_secret():
    found = set()
    for path in _py_files() + [REPO / "functions" / "yelda_api" / "main.py"]:
        if not path.exists():
            continue
        found |= set(re.findall(r"os\.environ(?:\.get)?\(?\[?['\"]([A-Z_]+)['\"]",
                                path.read_text()))
    allowed = {"YELDA_DB", "YELDA_STORAGE", "YELDA_PATH_PREFIX",
               "YELDA_SUPPRESS_HOLDOUT_MARKER", "CATALYST_PROJECT_ID",
               "X_ZOHO_CATALYST_PROJECT_ID", "CATALYST_FUNCTION_NAME",
               "NEXT_PUBLIC_API",
               # Selects the socket-① implementation. A mode name, not a secret:
               # its only legal value is "claude". See test_a_typo_fails_closed.
               "YELDA_NORMALISER",
               # CORS origin pattern for a public demo tunnel. Not a secret —
               # an origin allow-list is public by nature. Unset by default so
               # the shipped configuration stays localhost-only.
               "YELDA_PUBLIC_ORIGIN_REGEX"}
    unexpected = found - allowed
    assert not unexpected, (
        f"undeclared environment variables: {sorted(unexpected)}. "
        f"Add to the allow-list deliberately, so a secret cannot arrive quietly."
    )


# --- the claim in the docs matches the code -------------------------------

def test_architecture_doc_claims_match_reality():
    doc = (REPO / "ARCHITECTURE.md").read_text()
    for claim in ["air-gapped", "PARAPHRASE NORMALISER", "YELDA_NORMALISER"]:
        assert claim.lower() in doc.lower(), f"ARCHITECTURE.md no longer states: {claim}"
