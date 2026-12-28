"""Public prompts, precise read-backs and the private neural fallback."""

import io
import subprocess
import wave

import pytest

from deploy.portal.render_voices import entries
from server import answers, narration, portal_speech, speech, time_check, voice_bank


@pytest.mark.parametrize(
    "source,expected",
    [
        ("31 दिसंबर को सुबह 9:30 बजे", "इकतीस दिसंबर को सुबह साढ़े नौ बजे"),
        ("1 जनवरी को दोपहर 12:15 बजे", "एक जनवरी को दोपहर सवा बारह बजे"),
        ("दोपहर 1:30 बजे", "दोपहर डेढ़ बजे"),
        ("दोपहर 2:30 बजे", "दोपहर ढाई बजे"),
        ("सुबह 10:45 बजे", "सुबह पौने ग्यारह बजे"),
        ("दोपहर 3:07 बजे", "दोपहर तीन बजकर सात मिनट"),
        ("रात 12:00 बजे", "रात बारह बजे"),
        ("रात 12:30 बजे", "रात साढ़े बारह बजे"),
        ("रात 10:45 बजे", "रात पौने ग्यारह बजे"),
        ("कमरा 5", "कमरा पाँच"),
        ("16:30", "शाम साढ़े चार बजे"),
        ("डॉ. नेहा पटेल", "डॉक्टर नेहा पटेल"),
        ("0 2 0 3", "शून्य, दो, शून्य, तीन"),
    ],
)
def test_hindi_speech(source, expected):
    assert narration.read_aloud(source, False) == expected


@pytest.mark.parametrize(
    "source,expected",
    [
        ("29 February at 12:00 PM", "February twenty-ninth at twelve noon"),
        ("2 May at 12:00 AM", "May second at midnight"),
        ("1:05 PM", "one oh five in the afternoon"),
        ("Dr. Nisha Patel, Room 5.", "Doctor Nisha Patel, Room five."),
        ("0 1 4 0", "zero, one, four, zero"),
    ],
)
def test_english_speech(source, expected):
    assert narration.read_aloud(source, True) == expected


def test_library_is_exactly_the_reviewed_set():
    for lang in ["en", "hi"]:
        library = voice_bank.archive(lang)
        assert set(library.namelist()) == {
            voice_bank.key(lang, t) for t in entries(lang)
        }
        assert library.testzip() is None


@pytest.mark.parametrize("lang", ["en", "hi", "mix"])
def test_proposals_and_time_checks_play_without_inference(monkeypatch, lang):
    def slow_path(*args):
        pytest.fail("unnecessary neural inference")

    monkeypatch.setattr(portal_speech, "run", slow_path)
    name = speech.VOICES["en" if lang == "en" else "hi"]
    slot = {
        "service": "scan",
        "room": 2,
        "clinician": "scan",
        "starts": "2028-02-29T09:30:00",
    }
    a = {"kind": "schedule", "stage": "offer", "slot": slot}
    state = {"reply": "schedule", "lang": lang, "answer": a}
    proposal = answers.message(state)
    a["stage"] = "saved"
    state["repeat"] = {"status": "ask"}
    saved = time_check.words(state, answers.message(state))
    recordings = []
    for text in [proposal, saved]:
        wav = portal_speech.speak(text, name)
        with wave.open(io.BytesIO(wav)) as stream:
            assert stream.getnchannels() == 1 and stream.getframerate() == 22050
            assert 2 < stream.getnframes() / 22050 < 30
            assert any(stream.readframes(stream.getnframes()))
        recordings.append(wav)
    assert recordings[0] != recordings[1]
    later = portal_speech.speak(proposal.replace("9:30", "9:45"), name)
    assert later != recordings[0]


def test_private_miss_uses_one_full_neural_readback_over_stdin(monkeypatch):
    sample = "A new sentence mentioning 12 May at 9:30 AM."

    def synth(argv, data, timeout):
        assert argv[1:] == ["-m", "server.portal_speech", speech.VOICES["en"]]
        assert data == sample.encode() and sample not in argv
        return subprocess.CompletedProcess(argv, 0, b"RIFFmock")

    monkeypatch.setattr(portal_speech, "run", synth)
    assert portal_speech.speak(sample, speech.VOICES["en"]) == b"RIFFmock"
    with pytest.raises(speech.SpeechError):
        portal_speech.speak(sample, "other")
