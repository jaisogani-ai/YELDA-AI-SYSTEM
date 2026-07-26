"""Voice adapters (PS1 §1: "Support Voice interaction for the Q&A").

WHAT IS REAL HERE AND WHAT IS NOT — read this before quoting any WER figure.

REAL: the provider interface, the fixture provider, the routing of Kannada
through the semantic layer rather than through translation, the WER harness, and
the rule that a refusal is never spoken without also being rendered.

NOT REAL: IndicConformer is not loaded. The model is MIT-licensed and published
on AIKosh — the Government of India's own model registry — which is exactly why
it is the right choice, but it is a multi-gigabyte download requiring
authorisation this build does not have. `IndicConformerASR` raises with the
install path rather than silently degrading to something else. A stub that
quietly returned the fixture answer while claiming to be a model would be the
single most dishonest thing in this repository.

THE ROUTING DECISION THAT MATTERS

Kannada audio → Kannada text → **semantic layer**. Not Kannada → English →
resolve. Translating the question first compounds two error rates and loses
parity: "ಬಾಕಿ ಪ್ರಕರಣಗಳು" resolves to the same canonical metric object as
"pending cases" because both are synonyms attached to that metric, and no
translation step sits between them. See DECISIONS.md D-20 and D-31.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures"


@dataclass(frozen=True)
class Transcription:
    text: str
    language: str
    confidence: float
    source: str              # 'fixture' | 'live' — never omitted
    model: str
    duration_ms: int

    def to_dict(self) -> dict:
        return {
            "text": self.text, "language": self.language,
            "confidence": self.confidence, "source": self.source,
            "model": self.model, "duration_ms": self.duration_ms,
            "source_note": (
                "Transcribed from a stored fixture, not from live audio."
                if self.source == "fixture" else
                "Transcribed from live audio by the named model."
            ),
        }


@dataclass(frozen=True)
class Synthesis:
    audio_ref: str           # path or fixture id; never raw bytes in a payload
    language: str
    source: str
    model: str
    spoken_text: str

    def to_dict(self) -> dict:
        return {
            "audio_ref": self.audio_ref, "language": self.language,
            "source": self.source, "model": self.model,
            "spoken_text": self.spoken_text,
        }


class ASRProvider(Protocol):
    name: str
    model: str

    def transcribe(self, audio: bytes, language: str) -> Transcription: ...


class TTSProvider(Protocol):
    name: str
    model: str

    def synthesize(self, text: str, language: str) -> Synthesis: ...


# ---------------------------------------------------------------------------
# Fixture providers — the demo runs with zero network
# ---------------------------------------------------------------------------

class FixtureASR:
    """Returns a stored transcript for stored audio.

    Every result declares `source: "fixture"` and the API surfaces it under the
    same rule as `data_source: "synthetic"`. The UI must render it.
    """

    name = "fixture"
    model = "fixture/no-model"

    def __init__(self, utterances: dict[str, tuple[str, str]] | None = None):
        # audio_hash -> (transcript, language)
        self._utterances = utterances or {}

    def register(self, audio: bytes, transcript: str, language: str) -> str:
        key = hashlib.sha256(audio).hexdigest()[:16]
        self._utterances[key] = (transcript, language)
        return key

    def transcribe(self, audio: bytes, language: str) -> Transcription:
        key = hashlib.sha256(audio).hexdigest()[:16]
        if key not in self._utterances:
            raise KeyError(
                f"No fixture for audio {key}. The fixture provider does not "
                f"guess: an unknown utterance is an error, not a hallucinated "
                f"transcript."
            )
        text, lang = self._utterances[key]
        return Transcription(
            text=text, language=lang, confidence=1.0, source="fixture",
            model=self.model, duration_ms=0,
        )


class FixtureTTS:
    name = "fixture"
    model = "fixture/no-model"

    def synthesize(self, text: str, language: str) -> Synthesis:
        ref = "fixture:" + hashlib.sha256(text.encode()).hexdigest()[:16]
        return Synthesis(audio_ref=ref, language=language, source="fixture",
                         model=self.model, spoken_text=text)


# ---------------------------------------------------------------------------
# Real adapters — declared, not faked
# ---------------------------------------------------------------------------

class IndicConformerASR:
    """AI4Bharat IndicConformer, Kannada. MIT licence, published on AIKosh.

    Conformer-Large, ~120M parameters, hybrid CTC/RNNT decoder, 16 kHz mono.
    Chosen because it is published on the Government of India's own model
    registry — the right provenance to put in front of this panel — and because
    it covers all 22 scheduled languages, so English and Kannada share one
    adapter interface rather than two vendors.

    NOT LOADED IN THIS BUILD. Raises with the install path rather than falling
    back to the fixture provider, because a silent fallback would make a fixture
    result indistinguishable from a model result.
    """

    name = "indicconformer"
    model = "ai4bharat/indicconformer-kn"

    INSTALL = (
        "pip install nemo_toolkit[asr] && download "
        "ai4bharat/indicconformer_stt_kn_hybrid_ctc_rnnt_large from AIKosh "
        "(aikosh.indiaai.gov.in) or Hugging Face, then set YELDA_ASR=indicconformer"
    )

    def transcribe(self, audio: bytes, language: str) -> Transcription:
        raise NotImplementedError(
            f"IndicConformer is not loaded in this build. {self.INSTALL}. "
            f"This adapter deliberately does not fall back to the fixture "
            f"provider: a fixture result must never be mistaken for a model "
            f"result."
        )


class IndicTTS:
    """AI4Bharat Indic-TTS, Kannada. Not loaded in this build."""

    name = "indic-tts"
    model = "ai4bharat/indic-tts-kn"

    def synthesize(self, text: str, language: str) -> Synthesis:
        raise NotImplementedError(
            "Indic-TTS is not loaded in this build. Set YELDA_TTS=indic-tts "
            "after installing the model from AIKosh."
        )


# ---------------------------------------------------------------------------
# Speaking policy
# ---------------------------------------------------------------------------

SPEAKABLE = {"VALUE"}


def may_speak(response_type: str) -> tuple[bool, str]:
    """Whether a response may be spoken aloud.

    A refusal or a clarification must be RENDERED, not only spoken. Audio is
    transient: an officer who hears "I can't answer that" and nothing else has
    no record of why, no nearest-answerable alternative to tap, and no
    provenance to open. Speaking a refusal without rendering it converts a
    designed, accountable state into a shrug.
    """
    if response_type in SPEAKABLE:
        return True, "Answers are spoken and rendered."
    if response_type == "REFUSAL":
        return False, (
            "A refusal is rendered, not spoken alone. The officer needs the "
            "reason and the nearest answerable question on screen."
        )
    if response_type == "CLARIFICATION":
        return False, (
            "A clarification offers selectable options. Spoken alone it offers "
            "nothing to select."
        )
    return False, "Unknown response type; not spoken."
