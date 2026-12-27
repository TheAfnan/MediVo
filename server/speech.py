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
from .intake import REPLIES, language, mentions_bus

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


def say(text, name):
    buf = io.BytesIO()
    with tts_lock, wave.open(buf, "wb") as out:
        voice(name).synthesize_wav(text, out)
    return buf.getvalue()


@lru_cache(maxsize=56)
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


@lru_cache(maxsize=32)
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
        prompt = model.get_prompt(tokens, [], without_timestamps=True, hotwords=hints)
        result = model.model.generate(
            encoded,
            [prompt],
            beam_size=(5 if code == "hi" else 4)
            if travel_pass
            else 4
            if retry
            else (2 if code == "hi" else 1),
            max_length=min(400, len(prompt) + 55 + len(a) // 1300),
            return_scores=True,
            return_no_speech_prob=True,
            no_repeat_ngram_size=3 if retry and not travel_pass else 4,
        )[0]
        text = tokens.decode(result.sequences_ids[0]).strip()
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
    lang = language(text)
    if code == "hi" and lang == "en" and not re.search("[a-zA-Z]", text):
        lang = "hi"
    return {
        "text": text,
        "language": lang if mode == "auto" else mode,
        "uncertain": (retry and (not travel_pass or first_text != text))
        or score < -0.56
        or (mode == "auto" and (prob < 0.6 or detected not in ("<|hi|>", "<|en|>"))),
    }


def transcribe(raw, mode):
    try:
        audio = decode(raw)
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
