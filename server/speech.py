"""Local short-turn speech. Incoming audio is processed from RAM only."""

import io
import json
import logging
import os
import re
import threading
import wave
from functools import lru_cache

from .db import ROOT
from .intake import REPLIES, language, mentions_bus, norm, numbers

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("CT2_USE_MKL", "0")
MODELS = ROOT / ".models"
VOICES = {"hi": "hi_IN-priyamvada-medium", "en": "en_US-lessac-medium"}
asr_lock = threading.Lock()
tts_lock = threading.Lock()


class SpeechError(Exception):
    def __init__(self, reason, status=422):
        self.reason = reason
        self.status = status
        super().__init__(reason)


@lru_cache(maxsize=1)
def recognizer():
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(MODELS / "whisper"),
        device="cpu",
        compute_type="int8",
        cpu_threads=1,
        num_workers=1,
        local_files_only=True,
    )


@lru_cache(maxsize=3)
def voice(name):
    import onnxruntime as ort
    from piper_tts import PiperVoice
    from piper_tts.config import PiperConfig
    from piper_tts.voice import ESPEAK_DATA_DIR

    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    if os.getenv("MEDIVO_LIGHT_SPEECH") == "1":
        opts.enable_mem_pattern = False
        opts.enable_cpu_mem_arena = False
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    path = MODELS / (name + ".onnx")
    return PiperVoice(
        config=PiperConfig.from_dict(
            json.loads((MODELS / (name + ".onnx.json")).read_text())
        ),
        session=ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        ),
        espeak_data_dir=ESPEAK_DATA_DIR,
        download_dir=MODELS,
    )


_loaded_name = None


def say(text, name):
    if os.getenv("MEDIVO_PORTAL_SPEECH") == "1":
        from . import portal_speech

        return portal_speech.speak(text, name)
    return piper_wav(text, name)


def voice_settings(name):
    from piper_tts.config import SynthesisConfig

    return SynthesisConfig(
        length_scale=1.03 if name == VOICES["hi"] else 1.025,
        noise_scale=0.5,
        noise_w_scale=0.52,
        volume=0.88,
        sentence_silence=0.15,
    )


def piper_wav(text, name):
    from .narration import read_aloud

    global _loaded_name
    buf = io.BytesIO()
    with tts_lock, wave.open(buf, "wb") as out:
        if os.getenv("MEDIVO_LIGHT_SPEECH") == "1" and name != _loaded_name:
            # Keep only one Piper session on the 512 MB demo instance.
            voice.cache_clear()
            _loaded_name = name
        voice(name).synthesize_wav(
            read_aloud(text, name == VOICES["en"]), out, syn_config=voice_settings(name)
        )
    return buf.getvalue()


@lru_cache(maxsize=6 if os.getenv("MEDIVO_PORTAL_SPEECH") == "1" else 56)
def synthesize(reply, lang):
    try:
        text = REPLIES[reply][("en", "hi", "mix").index(lang)]
        return say(text, VOICES["en" if lang == "en" else "hi"])
    except Exception as err:
        raise SpeechError("speaker_down", 503) from err


def speak_answer(text, lang):
    # Never cache a patient-specific response. Caller supplies validated server text.
    try:
        return say(text, VOICES["en" if lang == "en" else "hi"])
    except Exception as exc:
        raise SpeechError("speaker_down", 503) from exc


@lru_cache(maxsize=4 if os.getenv("MEDIVO_PORTAL_SPEECH") == "1" else 32)
def public_answer(text, lang):
    """Only directory/guide templates, never visit history, private times or recordings."""
    return speak_answer(text, lang)


def decode(raw):
    import numpy as np

    try:
        with wave.open(io.BytesIO(raw), "rb") as f:
            if (
                f.getnchannels() != 1
                or f.getsampwidth() != 2
                or f.getframerate() != 16000
            ):
                raise SpeechError("invalid_audio", 415)
            if f.getnframes() > 400000:
                raise SpeechError("too_long", 413)
            audio = (
                np.frombuffer(f.readframes(400000), dtype="<i2").astype(np.float32)
                / 32768
            )
    except (ValueError, EOFError, wave.Error) as err:
        raise SpeechError("invalid_audio", 415) from err
    if (
        len(audio) < 4800
        or np.max(np.abs(audio)) < 0.006
        or np.mean(audio**2) < 0.000001
    ):
        raise SpeechError("silence")
    return audio


def repeated_caption(text):
    """Detect a decoder loop without treating a repeated short question as noise."""
    words = re.findall(r"[a-z0-9\u0900-\u0963]+", text.casefold())
    return any(
        words[i : i + size] * 3 == words[i : i + size * 3]
        for size in range(1, 7)
        for i in range(len(words) - 3 * size + 1)
    )


# Reuse the acoustic encoding for a second reading of a joined Hindi clock.
# Include every hour and five-minute increment, never the offered time or
# an approval word. The recognizer has no access to the patient's calendar.
CLOCK_TERMS = (
    "समय, सुबह, दोपहर, शाम, बजे, मिनट, वाला रिव्यू, "
    "एक, दो, तीन, चार, पाँच, छह, सात, आठ, नौ, दस, ग्यारह, बारह, "
    "पंद्रह, बीस, पच्चीस, तीस, पैंतीस, चालीस, पैंतालीस, पचास, पचपन।"
)


def review_clock(text, *, phonetic=False):
    """A complete spoken decision, including service and daypart, or no match."""
    # Do not discard a question, a negation, a condition or a second time.
    if re.search(r"[?？/]", text):
        return None
    s = norm(text)
    if phonetic:
        # Boundary errors at the end of the hour and between वाला and रिव्यू.
        s = re.sub(r"(?<!\S)दश्?(?= ?प[ैे])", "दस ", s)
        s = re.sub(r"प[ैे]ं? ?तालीस(?= |$)", "पैंतालीस", s)
        s = re.sub(r"(?<!\S)वालर व्य[ूु](?= |$)", "वाला रिव्यू", s)
    m = re.fullmatch(
        r"(?:(?:अ|आ|हा|हाँ|हां) )?(सुबह|दोपहर) (.+?) "
        r"(?:वाल[ाी] )?रिव्यू (मंजूर|मंज़ूर|स्वीकार) है",
        s,
    )
    if not m:
        return None
    # Parse individual tokens. Never strip unrelated words from the decision.
    digits = " ".join(numbers(w) or "?" for w in m[2].split())
    clock = re.fullmatch(r"(0?[1-9]|1[012])[: ]([0-5][0-9])", digits)
    if not clock:
        return None
    return m[1], int(clock[1]), clock[2], m[3]


def trip_minutes(text):
    """Repair a single colloquial पंद्रह immediately before the minute unit."""
    if not mentions_bus(text) or len(re.findall(r"मिनट|मिनिट|घंट[ाे]", text)) != 1:
        return text
    if re.search(r"नहीं|नही |मत | या |शायद|लगभग|करीब", text):
        return text
    return re.sub(
        r"(?<!\S)(?:पन्र[ाह]|पन्द्रा|पंद्रा)(?=[, ]+मिन(?:ट|िट)(?:[, ।.]|$))",
        "पंद्रह",
        text,
    )


def recognize(audio, mode):
    """Use one short, padded encoder pass for both language and transcription."""
    from faster_whisper.tokenizer import Tokenizer
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    regions = get_speech_timestamps(
        audio, VadOptions(min_speech_duration_ms=120, threshold=0.32, speech_pad_ms=360)
    )
    if not regions:
        raise SpeechError("silence")
    model = recognizer()
    a = audio[regions[0]["start"] : regions[-1]["end"]]
    features = model.feature_extractor(a, padding=20800)
    frames = features.shape[1] // 2 * 2
    encoded = model.encode(features[:, :frames])
    detected, prob = model.model.detect_language(encoded)[0][0]
    code = (
        ("en" if detected == "<|en|>" else "hi")
        if mode == "auto"
        else "en"
        if mode == "en"
        else "hi"
    )
    tokens = Tokenizer(model.hf_tokenizer, True, task="transcribe", language=code)
    terms = (
        "अपॉइंटमेंट, डॉक्टर, बुक, स्कैन, रिव्यू, बस, दवा, शिफ्ट, रिमाइंडर, आँखों, क्लिनिक।"
        if code == "hi"
        else None
    )
    travel_pass = False
    clock_pass = None
    corrected = False
    for retry in (False, True):
        hints = terms
        if retry and code == "en":
            hints = (
                "Appointment, eye clinic, dental clinic, scan, doctor, review, visit."
            )
        # Use a wider search for short travel requests. The first transcript
        # determines the topic only. Never substitute a guessed numeric time.
        if travel_pass:
            hints = (
                "Clinic, appointment, departure, bus, review, scan, morning, noon, afternoon, evening, minutes."
                if code == "en"
                else terms[:-1] + ", सुबह, दोपहर, शाम, बजे, मिनट।"
            )
        if clock_pass:
            hints = CLOCK_TERMS
        prompt = model.get_prompt(tokens, [], without_timestamps=True, hotwords=hints)
        result = model.model.generate(
            encoded,
            [prompt],
            beam_size=3
            if clock_pass
            else (5 if code == "hi" else 4)
            if travel_pass
            else 4
            if retry
            else (2 if code == "hi" else 1),
            max_length=min(400, len(prompt) + 55 + len(a) // 1300),
            return_scores=True,
            return_no_speech_prob=True,
            no_repeat_ngram_size=3 if retry and not (travel_pass or clock_pass) else 4,
        )[0]
        text = tokens.decode(result.sequences_ids[0]).strip()
        if not retry and code == "hi" and not review_clock(text):
            clock_pass = review_clock(text, phonetic=True)
            if clock_pass:
                if result.scores[0] < -0.56 or result.no_speech_prob > 0.5:
                    raise SpeechError("unclear_audio")
                continue
        if not retry and (
            mentions_bus(text) or re.search(r"\b(?:departure|ride)\b", text.casefold())
        ):
            travel_pass = True
            first_text = text
            continue
        if not repeated_caption(text):
            break
    else:
        raise SpeechError("unclear_audio")
    score = result.scores[0]
    if (
        not text
        or not re.search("[a-zA-Z0-9अ-ह]", text)
        or len(text) > 400
        or score < -1.25
        or result.no_speech_prob > 0.85
    ):
        raise SpeechError("unclear_audio")
    if clock_pass:
        # The two readings must agree independently. A disagreement asks for
        # a repeat. Even a match remains editable until the caller sends it.
        if (
            review_clock(text) != clock_pass
            or score < -0.56
            or result.no_speech_prob > 0.5
        ):
            raise SpeechError("unclear_audio")
        daypart, hour, minute, decision = clock_pass
        text = f"{daypart} {hour}:{minute} वाला रिव्यू {decision} है"
        corrected = True
    elif travel_pass and code == "hi":
        revised = trip_minutes(text)
        corrected = revised != text
        text = revised
    lang = language(text)
    if code == "hi" and lang == "en" and not re.search("[a-zA-Z]", text):
        lang = "hi"
    return {
        "text": text,
        "language": lang if mode == "auto" else mode,
        "uncertain": corrected
        or (retry and (not travel_pass or first_text != text))
        or score < -0.56
        or (mode == "auto" and (prob < 0.6 or detected not in ("<|hi|>", "<|en|>"))),
    }


def transcribe(raw, mode):
    try:
        audio = decode(raw)
        if os.getenv("MEDIVO_PORTAL_SPEECH") == "1":
            from . import portal_speech

            return portal_speech.transcribe(audio, mode)
        if not asr_lock.acquire(timeout=8):
            raise SpeechError("busy", 503)
        try:
            return recognize(audio, mode)
        finally:
            asr_lock.release()
    except SpeechError:
        raise
    except Exception as exc:
        raise SpeechError("speech_down", 503) from exc


def warmup():
    if os.getenv("MEDIVO_COLD") == "1":
        return
    # Load the graph off the HTTP startup path, before the first voice turn.
    from importlib import import_module

    import_module(".planner", __package__)
    with asr_lock:
        try:
            recognizer()
        except (RuntimeError, OSError, ImportError, ValueError, SpeechError):
            logging.getLogger(__name__).warning(
                "Local speech warm-up unavailable. Text intake remains active."
            )
    for fn in (lambda: synthesize("service", "en"), lambda: synthesize("noon", "hi")):
        try:
            fn()
        except (RuntimeError, OSError, ImportError, ValueError, SpeechError):
            logging.getLogger(__name__).warning(
                "Local speech warm-up unavailable. Text intake remains active."
            )
