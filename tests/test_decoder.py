"""A repeated caption must not be sent as a confident patient request."""

import sys
from types import SimpleNamespace

import pytest

from server import speech


@pytest.mark.parametrize(
    "text,loop",
    [
        ("Where is the clinic? Where is the clinic?", False),
        ("Can I see Dr. Patel for an eye review?", False),
        ("Where is the iconic iconic iconic iconic?", True),
        ("स्कैन कहाँ? स्कैन कहाँ? स्कैन कहाँ?", True),
    ],
)
def test_repeated_caption(text, loop):
    assert speech.repeated_caption(text) is loop


@pytest.mark.parametrize("recovers", [True, False])
def test_caption_retry_is_bounded_and_flagged(monkeypatch, recovers):
    loop = "Where is the clinic? Where is the clinic? Where is the clinic?"
    ok = "Where is the eye clinic?"
    calls = []

    def generate(*args, **kw):
        calls.append(kw)
        answer = ok if len(calls) == 2 and recovers else loop
        return [
            SimpleNamespace(sequences_ids=[answer], scores=[-0.1], no_speech_prob=0)
        ]

    class Features:
        shape = (80, 128)

        def __getitem__(self, key):
            return self

    tokens = SimpleNamespace(decode=lambda text: text)
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.tokenizer",
        SimpleNamespace(Tokenizer=lambda *a, **kw: tokens),
    )
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.vad",
        SimpleNamespace(
            VadOptions=lambda **kw: kw,
            get_speech_timestamps=lambda *a: [{"start": 0, "end": 8000}],
        ),
    )
    model = SimpleNamespace(
        model=SimpleNamespace(
            generate=generate, detect_language=lambda x: [[("<|en|>", 0.99)]]
        ),
        feature_extractor=lambda *a, **kw: Features(),
        encode=lambda x: x,
        hf_tokenizer=None,
        get_prompt=lambda *a, **kw: [],
    )
    monkeypatch.setattr(speech, "recognizer", lambda: model)
    if recovers:
        assert speech.recognize(bytes(8000), "auto") == {
            "text": ok,
            "language": "en",
            "uncertain": True,
        }
    else:
        with pytest.raises(speech.SpeechError, match="unclear_audio"):
            speech.recognize(bytes(8000), "auto")
    assert len(calls) == 2
    assert calls[1]["beam_size"] > calls[0]["beam_size"]
