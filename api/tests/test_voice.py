"""Voice adapters, WER, and the speaking policy."""

from __future__ import annotations

import pytest

from yelda.semantic.resolver import collapse_kannada, kn_flex_pattern
from yelda.voice.evaluate import evaluate
from yelda.voice.fixtures import UTTERANCES
from yelda.voice.providers import (
    FixtureASR, FixtureTTS, IndicConformerASR, IndicTTS, may_speak,
)
from yelda.voice.wer import compute_wer, corpus_wer


# --- honesty about what is loaded ------------------------------------------

def test_real_asr_raises_rather_than_falling_back():
    """A fixture result must never be mistakeable for a model result."""
    with pytest.raises(NotImplementedError) as exc:
        IndicConformerASR().transcribe(b"audio", "kn")
    assert "aikosh" in str(exc.value).lower() or "AIKosh" in str(exc.value)


def test_real_tts_raises_rather_than_falling_back():
    with pytest.raises(NotImplementedError):
        IndicTTS().synthesize("test", "kn")


def test_fixture_provider_declares_its_source():
    asr = FixtureASR()
    asr.register(b"audio-1", "ಬಾಕಿ ಪ್ರಕರಣಗಳು", "kn")
    t = asr.transcribe(b"audio-1", "kn")
    assert t.source == "fixture"
    assert "fixture" in t.to_dict()["source_note"].lower()


def test_fixture_provider_errors_rather_than_guessing():
    """An unknown utterance is an error, never a hallucinated transcript."""
    with pytest.raises(KeyError):
        FixtureASR().transcribe(b"never-registered", "kn")


def test_tts_declares_source():
    assert FixtureTTS().synthesize("hello", "en").source == "fixture"


# --- speaking policy -------------------------------------------------------

def test_answers_may_be_spoken():
    ok, _ = may_speak("VALUE")
    assert ok is True


@pytest.mark.parametrize("rt", ["REFUSAL", "CLARIFICATION"])
def test_refusals_and_clarifications_are_not_spoken_alone(rt):
    ok, reason = may_speak(rt)
    assert ok is False
    assert reason, "a speaking refusal must explain itself"


# --- WER arithmetic --------------------------------------------------------

def test_identical_strings_have_zero_wer():
    assert compute_wer("ಬಾಕಿ ಪ್ರಕರಣಗಳು", "ಬಾಕಿ ಪ್ರಕರಣಗಳು").wer == 0.0


def test_wer_counts_each_operation():
    r = compute_wer("a b c d", "a x c d e")
    assert r.substitutions == 1 and r.insertions == 1
    assert r.wer == pytest.approx(0.5)


def test_corpus_wer_is_not_the_mean_of_utterance_wers():
    """Averaging per-utterance rates over-weights short utterances."""
    out = corpus_wer([("a b c d e f", "a b c d e x"), ("a", "x")])
    assert out["corpus_wer"] != out["mean_utterance_wer"]


# --- the fixture set -------------------------------------------------------

def test_fixture_set_is_forty_utterances():
    assert len(UTTERANCES) == 40


def test_no_hypothesis_equals_its_reference():
    """A fixture set where the ASR is always right measures nothing."""
    for ref, hyp, _, _ in UTTERANCES:
        assert ref != hyp


# --- Kannada compound-split tolerance --------------------------------------

def test_flexible_matching_absorbs_a_compound_split():
    pat = kn_flex_pattern("ಪ್ರಕರಣಗಳು")
    assert pat is not None
    assert pat.search("ಎಷ್ಟು ಪ್ರಕರಣ ಗಳು ದಾಖಲಾಗಿವೆ"), \
        "an ASR compound split defeated synonym matching"


def test_flexible_matching_never_applies_to_english():
    """'the ft' must never match 'theft'."""
    assert kn_flex_pattern("theft") is None


def test_collapse_leaves_english_whitespace_alone():
    assert collapse_kannada("pending cases") == "pending cases"


# --- the measured result ---------------------------------------------------

def test_voice_evaluation_reports_intent_preservation_and_safety():
    r = evaluate()
    assert r["utterances"] == 40
    assert 0.0 <= r["intent_preservation_rate"] <= 1.0
    # The safety split must always be reported, whatever its value.
    assert "failed_safe_refused" in r
    assert "failed_unsafe_wrong_metric" in r
    assert r["source"] == "fixture"
    assert "NOT loaded" in r["model"]


def test_most_voice_failures_fail_safe():
    """A refusal costs a repeat. A wrong metric costs a wrong decision."""
    r = evaluate()
    assert r["unsafe_failure_rate"] <= 0.10, (
        f"{r['failed_unsafe_wrong_metric']} utterance(s) resolved to a WRONG "
        f"metric rather than refusing — that is the dangerous failure mode"
    )
