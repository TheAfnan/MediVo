"""Isolated, memory-bounded speech for the public demonstration."""

import math
import re
import subprocess
import sys
import threading

from . import speech
from .db import ROOT
from .intake import language

# A free instance can hold either the native recognizer or Piper. Process exit
# reliably releases all native allocations. Neither child writes user audio.
_gate = threading.Lock()
EN_HINT = "Eye scan, appointment, clinic, review, doctor, morning, reschedule."
HI_HINT = "स्कैन, रिव्यू, आई क्लिनिक।"


def run(args, data, timeout):
    if not _gate.acquire(timeout=8):
        raise speech.SpeechError("busy", 503)
    try:
        return subprocess.run(
            args,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
        )
    finally:
        _gate.release()


def speak(text, name):
    p = run([sys.executable, "-m", "server.portal_speech", name], text.encode(), 40)
    if p.returncode or not p.stdout.startswith(b"RIFF"):
        raise speech.SpeechError("speaker_down", 503)
    return p.stdout


def caption(output, mode):
    meta, raw = output.decode("utf8", errors="replace").split("\n", 1)
    code, score, noise = meta.split()
    text = " ".join(raw.split())
    if (
        not math.isfinite(float(score))
        or float(score) < -0.82
        or not 0 <= float(noise) < 0.85
        or len(text) > 400
        or not re.search("[a-zA-Zअ-ह0-9]", text)
        or re.search("[\\u0600-\\u06FF\\uFFFD]", text)
        or speech.repeated_caption(text)
    ):
        raise speech.SpeechError("unclear_audio")
    # Keep the draft editable. Only normalize common phonetic spellings of
    # domain terms. Never insert names, dates, times or consent words.
    text = re.sub(r"(?<![अ-ह])(?:क्|श्)?स्कैन(?=\s|$)|श्कैन(?=\s|$)", "स्कैन", text)
    text = re.sub(
        r"(?<![अ-ह])(?:आईखो|आएखो|आखो|आंखो)[ंँ]?(?=\s+(?:का|के|की|स्कैन))", "आँखों", text
    )
    text = re.sub(
        r"(?<![अ-ह])(?:आ[इईए]ट?|आएख) (?:ट्लिनिक|लिनिक|किलिनिक)", "आई क्लिनिक", text
    )
    text = re.sub(r"(?<![अ-ह])(?:रेव्यू|रीव्यू|रिव)(?=\s|$)", "रिव्यू", text)
    text = (
        text.replace("विबाग", "विभाग")
        .replace("मुला कात", "मुलाकात")
        .replace("शिब्ट", "शिफ्ट")
        .replace("रिमाइंटर", "रिमाइंडर")
        .replace("बूक", "बुक")
    )
    out = language(text)
    if out == "en" and code == "hi" and not re.search("[a-zA-Z]", text):
        out = "hi"
    return {
        "text": text,
        "language": out if mode == "auto" else mode,
        "uncertain": True,
    }


def transcribe(audio, mode):
    lang = {"auto": "auto", "en": "en", "hi": "hi", "mix": "hi"}[mode]
    result = run(
        [
            ROOT / "recognize",
            speech.MODELS / "ggml-small-q5_1.bin",
            lang,
            EN_HINT,
            HI_HINT,
        ],
        audio.tobytes(),
        80,
    )
    if result.returncode == 9:
        raise speech.SpeechError("unclear_audio")
    if result.returncode:
        raise speech.SpeechError("speech_down", 503)
    return caption(result.stdout, mode)


if __name__ == "__main__":
    name = sys.argv[1]
    if name not in speech.VOICES.values():
        raise SystemExit(1)
    sys.stdout.buffer.write(
        speech.piper_wav(sys.stdin.buffer.read(16384).decode(), name)
    )
