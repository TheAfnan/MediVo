"""ExoML Play responses. Keep caller-specific audio off disk and out of URLs."""

import io
import logging
import secrets
import wave
import zipfile
from functools import lru_cache
from pathlib import Path
from time import monotonic
from xml.etree import ElementTree as ET

from . import india_prompts as scripts
from .gateway import Switchboard, xml
from .line import GREETING
from .voice_bank import key

LIBRARY = Path(__file__).with_name("phone_voices")
RATE = 8000
LIFETIME = 120
CLIP_ERRORS = (OSError, zipfile.BadZipFile, KeyError, ValueError, IndexError)


@lru_cache(maxsize=2)
def archive(lang):
    return zipfile.ZipFile(LIBRARY / (lang + ".zip"))


@lru_cache(maxsize=256)
def clip(lang, text):
    """Only precompiled, public fragments may occupy the audio cache."""
    data = archive(lang).read(key(lang, text).split(".")[0])
    if len(data) < 2400 or len(data) % 2:
        raise ValueError("Invalid PCM")
    return data


def clips(lang, words):
    return tuple(clip(scripts.voice(lang), word) for word in words)


def greeting():
    return tuple(clip(lang, text) for lang, text in GREETING)


def sample(lang):
    if lang == "welcome":
        return greeting()
    if lang not in scripts.LANGS:
        return None
    return clips(lang, [scripts.WORDS[lang]["welcome"], scripts.WORDS[lang]["back"]])


def wav(parts):
    # Protect consonants at both ends from carrier audio cut-in/cut-out.
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        out.writeframesraw(bytes(2 * RATE * 120 // 1000))
        for part in parts:
            out.writeframesraw(part)
            out.writeframesraw(bytes(2 * RATE * 155 // 1000))
    return buf.getvalue()


class ExotelBoard(Switchboard):
    def play(self, session, node, parts):
        token = secrets.token_urlsafe(24)
        session.media[token] = (min(session.call.until, monotonic() + LIFETIME), parts)
        ET.SubElement(node, "Play").text = f"{self.cfg.origin}/media/{token}.wav"

    def render(self, session, action, warning):
        # Keep the shared controller's key limits, timeout and retry semantics.
        original = super().render(session, action, warning)
        session.media.clear()
        call = session.call
        try:
            root = ET.fromstring(original)
            gather = root.find("Gather")
            for say in list(root.findall("Say")):
                root.remove(say)
            for say in list(gather.findall("Say")):
                gather.remove(say)
            before = list(scripts.readback(call))
            if warning:
                before.insert(0, scripts.WORDS[call.lang]["again"])
            if before:
                # Only start collecting # after the uninterruptible read-back.
                lead = ET.Element("Response")
                self.play(session, lead, clips(call.lang, before))
                root.insert(0, lead[0])
            body = (
                greeting()
                if call.stage == "language"
                else clips(call.lang, scripts.choice(call))
            )
            self.play(session, gather, body)
            return xml(root)
        except CLIP_ERRORS:
            # Never reuse partial audio or guess a missing date or doctor.
            session.media.clear()
            logging.getLogger(__name__).warning(
                "Call clips unavailable, using carrier speech"
            )
            return original

    def finish(self, session, failed=False):
        original = super().finish(session, failed)
        session.media.clear()
        if ET.fromstring(original).find("Say") is None:
            return original
        lang = session.call.lang
        root = ET.Element("Response")
        try:
            text = scripts.WORDS[lang]["interrupted" if failed else "closed"]
            self.play(session, root, clips(lang, [text]))
        except CLIP_ERRORS:
            return original
        ET.SubElement(root, "Hangup")
        return xml(root)

    def audio(self, token):
        # Media fetches carry no caller identity. Only an opaque, current
        # capability issued to the carrier can retrieve this call's prompt.
        with self.guard:
            session = next(
                (s for s in self.sessions.values() if token in s.media), None
            )
        if not session:
            return None
        call = session.call
        with call.lock:
            entry = session.media.get(token)
            if not entry or monotonic() >= entry[0]:
                session.media.pop(token, None)
                return None
            if call.verified:
                with self.db.connect() as c:
                    if not call.credential(c):
                        session.media.clear()
                        return None
            return wav(entry[1])
