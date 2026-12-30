"""Build two opt-in audio packs for devices without installed speech voices.

Each pack is a concatenation of short MP3s indexed by byte ranges. The
browser receives the same public pack for every position in a language.
"""

import io
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from server import narration, voice_bank
from server.hospital_data import FACILITIES

from .render_voices import render

SRC = Path(__file__).resolve().parents[2] / "src"


def phrases(en):
    for key in json.loads((SRC / "hospitalPins.json").read_text()):
        yield key, FACILITIES[key]["name" if en else "hindi"]
    for i in range(1, 101):
        n = narration.number(i // 10, en)
        part = narration.number(i % 10, en)
        if i < 10:
            yield str(i), (part + " hundred metres." if en else part + " सौ मीटर।")
        else:
            decimal = ((" point " if en else " दशमलव ") + part) if i % 10 else ""
            yield str(i), n + decimal + (" kilometres." if en else " किलोमीटर।")
    yield "veryClose", "Less than one hundred metres." if en else "सौ मीटर से कम।"
    yield "distance", "Approximate straight line distance." if en else "लगभग सीधी दूरी।"
    yield (
        "directions",
        "Tap Directions for the route." if en else "रास्ते के लिए दिशा दबाएँ।",
    )
    yield (
        "empty",
        "No matching hospital in this range."
        if en
        else "इस दूरी पर कोई विकल्प नहीं मिला।",
    )
    yield (
        "permission",
        "Check your location permission or search by city."
        if en
        else "लोकेशन की अनुमति जाँचें या शहर से खोजें।",
    )
    if not en:
        yield "mix", "रूट के लिए डायरेक्शन्स पर टैप करें।"


def build(lang):
    en = lang == "en"
    offsets = {}
    pack = bytearray()
    for key, text in phrases(en):
        pieces = []
        for sentence, _ in narration.pieces(text, en):
            name = voice_bank.key(lang, sentence)
            cached = next(
                (
                    bank.read(name)
                    for bank in (
                        voice_bank.archive(lang),
                        voice_bank.archive("opd-" + lang),
                    )
                    if name in bank.NameToInfo
                ),
                None,
            )
            sample, rate = sf.read(
                io.BytesIO(cached or render((lang, sentence))), dtype="float32"
            )
            pieces.append(sample)
        clip = io.BytesIO()
        sf.write(
            clip, np.concatenate(pieces), rate, format="MP3", compression_level=0.78
        )
        start = len(pack)
        pack.extend(clip.getvalue())
        offsets[key] = [start, len(pack)]
    return offsets, pack


if __name__ == "__main__":
    for language in ["en", "hi"]:
        index, data = build(language)
        # Four bytes for index length, followed by UTF-8 JSON and the MP3 payloads.
        header = json.dumps(index, separators=(",", ":")).encode()
        (SRC / f"near-{language}.bin").write_bytes(
            len(header).to_bytes(4, "little") + header + data
        )
        print(language, len(index), len(data), flush=True)
