"""Read-only neural clips for the free portal. No user-supplied cache entries."""

import hashlib
import io
import wave
import zipfile
from functools import lru_cache
from pathlib import Path

from . import narration

RATE = 22050
LIBRARY = Path(__file__).with_name("voices")


def key(lang, phrase):
    return hashlib.sha256((lang + "|" + phrase).encode()).hexdigest() + ".ogg"


@lru_cache(maxsize=4)
def archive(lang):
    return zipfile.ZipFile(LIBRARY / (lang + ".zip"))


def assembled(text, lang):
    """Compose only exact matches. On any miss synthesize the entire original."""
    import soundfile as sf

    segments = [
        (key(lang, phrase), pause)
        for phrase, pause in narration.pieces(text, lang == "en")
    ]
    buffer = io.BytesIO()
    try:
        library = archive(lang)
        if not segments:
            return None
        sources = {}
        for k, _ in segments:
            source = library if k in library.NameToInfo else archive("opd-" + lang)
            if k not in source.NameToInfo:
                return None
            sources[k] = source
        with wave.open(buffer, "wb") as out:
            out.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            for k, pause in segments:
                with sf.SoundFile(io.BytesIO(sources[k].read(k))) as audio:
                    if (
                        audio.channels != 1
                        or audio.samplerate != RATE
                        or audio.frames <= 0
                    ):
                        return None
                    out.writeframesraw(audio.buffer_read(-1, dtype="int16"))
                out.writeframesraw(bytes(2 * (RATE * pause // 1000)))
    except (zipfile.BadZipFile, OSError, sf.SoundFileError, ValueError):
        return None
    return buffer.getvalue()
