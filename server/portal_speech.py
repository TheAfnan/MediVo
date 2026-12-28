"""Isolated, memory-bounded speech for the public demonstration."""

import math
import os
import re
import struct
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
HI_HINT = "स्कैन, रिव्यू, आई क्लिनिक, रिमाइंडर।"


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


# Browser-local voices are preferred. If none is available, generate a
# short, inexpensive spoken reply without loading a neural model. Pass the
# server-authored text on stdin, never as command-line options or a file.
_quick_gate = threading.BoundedSemaphore(2)


def quick_speech(text, name):
    if name not in speech.VOICES.values() or not (0 < len(text) <= 2000):
        raise speech.SpeechError("speaker_down", 503)
    lang = "en" if name == speech.VOICES["en"] else "hi"
    if not _quick_gate.acquire(timeout=1):
        raise speech.SpeechError("busy", 503)
    try:
        result = subprocess.run(
            ["espeak-ng", "--stdin", "--stdout", "-b", "1", "-v", lang, "-s", "158"],
            input=text.encode(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False,
        )
    finally:
        _quick_gate.release()
    data = result.stdout
    if (
        result.returncode
        or len(data) <= 44
        or data[:4] != b"RIFF"
        or data[8:16] != b"WAVEfmt "
        or data[36:40] != b"data"
    ):
        raise ValueError("unavailable voice")
    # eSpeak's stdout is a stream with placeholder length fields. Web Audio
    # decoders on mobile need the exact RIFF and PCM sizes.
    return (
        data[:4]
        + struct.pack("<I", len(data) - 8)
        + data[8:40]
        + struct.pack("<I", len(data) - 44)
        + data[44:]
    )


def speak(text, name):
    if os.getenv("MEDIVO_QUICK_SPEECH") == "1":
        try:
            return quick_speech(text, name)
        except (OSError, subprocess.TimeoutExpired, ValueError):
            pass  # The existing Piper voice still works on hosts without eSpeak.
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
        r"(?<![अ-ह])(?:आईखो|आएखो|आखो|आंखो)[ंँ]?(?=\s+(?:का|के|की|कि|स्कैन))", "आँखों", text
    )
    text = re.sub(
        r"(?<![अ-ह])(?:आ[इईए][टक]?|आएख) (?:ट्लिनिक|तलिनिक|लिनिक|किलिनिक)(?=\s|$|[।?!,])",
        "आई क्लिनिक",
        text,
    )
    text = re.sub(r"(?<![अ-ह])(?:रेव्यू|रीव्यू|रिव)(?=\s|$)", "रिव्यू", text)
    # Hindi ASR may repeat nasal/vowel signs in the loanword "reminder".
    text = re.sub(
        r"(?<!\S)र[िी]म[ाआइैंँ]{1,7}(?:न्)?[डदट]र(?=\s|$|[।?!,])", "रिमाइंडर", text
    )
    text = (
        text.replace("विबाग", "विभाग")
        .replace("मुला कात", "मुलाकात")
        .replace("शिब्ट", "शिफ्ट")
        .replace("बूक", "बुक")
    )
    text = re.sub(r"(?<!\S)गन्ता(?=\s|$)", "घंटा", text)
    text = re.sub(r"(?<!\S)मुजे(?=\s|$)", "मुझे", text)
    out = language(text)
    if out == "en" and code == "hi" and not re.search("[a-zA-Z]", text):
        out = "hi"
    return {
        "text": text,
        "language": out if mode == "auto" else mode,
        "uncertain": True,
    }


def trim_quiet_edges(audio):
    # Keep a 400ms margin around even weak sounds. Leave internal pauses
    # untouched so that a brief "no" or "मत" cannot be spliced out.
    import numpy as np

    active = np.flatnonzero(np.abs(audio) > 0.001)
    if not active.size:
        return audio
    start = max(0, int(active[0]) - 6400)
    end = min(len(audio), int(active[-1]) + 6401)
    return audio[start:end] if len(audio) - (end - start) >= 8000 else audio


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
        trim_quiet_edges(audio).tobytes(),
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
