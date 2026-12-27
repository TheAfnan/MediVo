"""Protect travel durations and spoken consent without depending on a model download."""

import sys
from types import SimpleNamespace

import pytest

from server import speech
from server.intake import norm, temporal
from tests.test_exchange import BEFORE, count, ready, say, times
from tests.test_portal import A, B, client, login
from tests.test_scheduling import answer, turn


@pytest.mark.parametrize("word", ["पन्रा", "पन्रह", "पंद्रा", "पन्द्रा"])
def test_colloquial_minutes_on_different_trips(word):
    caption = speech.trip_minutes(f"मेरी बस सुबह ग्यारह बजे है वहाँ जाने में {word} मिनट लगेंगे")
    fields = {"intent": "trip"}
    temporal(norm(caption), fields, "bus")
    assert fields == {"intent": "trip", "bus": "11:00", "ride": 15}


@pytest.mark.parametrize(
    "caption",
    [
        "पन्रा मिनट पहले याद दिलाना",
        "बस एक बार पिकअप टाइम दिखाना",
        "बस दोपहर बारह बजे पन्रा",
        "बस पन्रा घंटे दूर है",
        "बस पन्रा या तीस मिनट",
        "बस पन्रा मिनट नहीं बीस मिनट",
        "बस के लिए पन्रा मिनट या आधा घंटा",
        "बस के लिए करीब पन्रा मिनट",
        "बस से पचास मिनट",
        "बस पन्रा मिनटों में",
    ],
)
def test_no_unrelated_number_repair(caption):
    assert speech.trip_minutes(caption) == caption


@pytest.mark.parametrize(
    "words",
    [
        "सुबह दश्पै तालीस वालर व्यू मंजूर नहीं है",
        "हां सुबह दश्पै तालीस वालर व्यू मंजूर है अगर बस मिले",
        "शायद सुबह दश्पै तालीस वालर व्यू मंजूर है",
        "सुबह दश्पै तालीस या ग्यारह बजे वालर व्यू मंजूर है",
        "दश्पै तालीस वालर व्यू मंजूर है",
        "सुबह दश्पै तालीस वालर व्यू",
        "सुबह दश्पै तालीस वालर व्यू मंजूर है?",
        "सुबह दश्पै तालीस वाला स्कैन मंजूर है",
        "सुबह पैंतालीस वालर व्यू मंजूर है",
        "सुबह 25:10 वालर व्यू मंजूर है",
        "सुबह 08:72 वालर व्यू मंजूर है",
    ],
)
def test_never_fill_missing_approval_or_time(words):
    assert speech.review_clock(words, phonetic=True) is None


def decode_pair(monkeypatch, first, second, confidence=-0.32):
    """Same encoder output, alternate speech hypotheses. No appointment data."""
    replies = iter([first, second])
    calls = []

    def generate(*args, **kwargs):
        calls.append(kwargs)
        return [
            SimpleNamespace(
                sequences_ids=[next(replies)],
                scores=[confidence if len(calls) == 2 else -0.3],
                no_speech_prob=0.01,
            )
        ]

    class Features:
        shape = (80, 128)

        def __getitem__(self, key):
            return self

    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.tokenizer",
        SimpleNamespace(Tokenizer=lambda *a, **kw: SimpleNamespace(decode=lambda x: x)),
    )
    monkeypatch.setitem(
        sys.modules,
        "faster_whisper.vad",
        SimpleNamespace(
            VadOptions=lambda **kw: kw,
            get_speech_timestamps=lambda *a: [{"start": 0, "end": 8000}],
        ),
    )
    recognizer = SimpleNamespace(
        model=SimpleNamespace(
            generate=generate, detect_language=lambda x: [[("<|hi|>", 0.99)]]
        ),
        feature_extractor=lambda *a, **kw: Features(),
        encode=lambda x: x,
        hf_tokenizer=None,
        get_prompt=lambda *a, **kw: [],
    )
    monkeypatch.setattr(speech, "recognizer", lambda: recognizer)
    try:
        return speech.recognize(bytes(8000), "auto")
    finally:
        assert len(calls) == 2


@pytest.mark.parametrize(
    "second, confidence",
    [
        ("सुबह नौ तीस वाला रिव्यू मंजूर है", -0.3),
        ("दोपहर नौ पैंतालीस वाला रिव्यू मंजूर है", -0.3),
        ("सुबह नौ पैंतालीस वाला रिव्यू मंजूर नहीं है", -0.3),
        ("सुबह नौ पैंतालीस वाला रिव्यू मंजूर है", -0.9),
        ("हाँ", -0.3),
    ],
)
def test_unsafe_second_read_asks_again(monkeypatch, second, confidence):
    with pytest.raises(speech.SpeechError, match="unclear_audio"):
        decode_pair(monkeypatch, "सुबह नौ पै तालीस वालर व्यू मंजूर है", second, confidence)


def test_different_spoken_time_cannot_approve_displayed_offer(
    monkeypatch, patient, inbox, app, db
):
    login(patient, inbox, A)
    other = client(app)
    login(other, inbox, B)
    pair = patient, other
    draft, _ = ready(pair)
    heard = decode_pair(
        monkeypatch, "सुबह नौ पै तालीस वालर व्यू मंजूर है", "सुबह नौ पैंतालीस वाला रिव्यू मंजूर है"
    )
    assert heard["text"] == "सुबह 9:45 वाला रिव्यू मंजूर है" and heard["uncertain"]
    draft = say(patient, heard["text"], draft)
    answer(draft, "offered")
    heard = decode_pair(
        monkeypatch,
        "अ, सुबह, दश्पै तालीस वालर व्यू मन्जूर है",
        "हा, सुबह, दस, पैंतालीस, वाला रिव्यू मन्जूर है",
    )
    assert heard["uncertain"] and heard["language"] == "mix"
    reply = say(patient, heard["text"], draft)
    answer(reply, "accepted")
    assert reply["lang"] == "mix"
    assert not count(db) and times(pair) == BEFORE


def test_complete_trip_is_offer_only(monkeypatch, patient, inbox):
    login(patient, inbox, A)
    before = patient.get("/api/me").json()["visits"]
    draft = turn(patient, "plan my bus trip")
    raw = "मेरी बस दो पहर बारा बजे है, वहा पहचने में पन्रा मिनट लगते हैं"
    heard = decode_pair(monkeypatch, raw, raw)
    assert heard["uncertain"] and heard["language"] == "hi"
    reply = turn(patient, heard["text"], draft)
    answer(reply, "offer")
    assert reply["fields"]["ride"] == 15 and reply["fields"]["bus"] == "12:00"
    assert reply["lang"] == "hi"
    assert patient.get("/api/me").json()["visits"] == before


def test_microphone_noon_variant_does_not_guess_bare_twelve(patient, inbox):
    login(patient, inbox, A)
    caption = "स्कैन और रिव्यू के बाद, डॉपहर, बारा बजे की बस मिलेगी"
    plan = turn(patient, caption)
    assert plan["fields"]["bus"] == "12:00" and plan["reply"] == "ride"
    assert plan["lang"] == "mix"
    bare = {}
    temporal(norm("बारा बजे की बस"), bare, "bus")
    assert "bus" not in bare and bare["pending"]["hour"] == 12
