"""Compile public IVR prompts for a small server. No caller audio or database."""

import calendar
import io
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import av
import numpy as np
import soundfile as sf

from deploy.portal.render_voices import render
from server import india_prompts as scripts
from server import narration, voice_bank
from server.line import GREETING

FOLDER = Path(__file__).resolve().parents[2] / "server" / "phone_voices"


def vocabulary(voice):
    for lang in scripts.LANGS:
        if voice == scripts.voice(lang):
            yield from scripts.WORDS[lang].values()
    for lang, line in GREETING:
        if lang == voice:
            yield line
    for month in range(1, 13):
        for day in range(1, calendar.monthrange(2024, month)[1] + 1):
            yield narration.spoken_day(day, month, voice == "en")
    for hour in range(6, 20):
        for minute in (0, 15, 30, 45):
            yield narration.spoken_clock(hour, minute, voice == "en")


def convert(entry):
    lang, phrase = entry
    source = voice_bank.archive(lang)
    try:
        audio = source.read(voice_bank.key(lang, phrase))
    except KeyError:
        audio = render(entry)
    samples, rate = sf.read(io.BytesIO(audio), dtype="float32")
    # Use FFmpeg's low-pass resampler before downsampling. Normalize gently
    # after filtering, leaving headroom for the carrier's phone codec.
    frame = av.AudioFrame.from_ndarray(samples[None, :], format="flt", layout="mono")
    frame.sample_rate = rate
    resampler = av.AudioResampler(format="flt", layout="mono", rate=8000)
    mono = np.concatenate(
        [
            f.to_ndarray()[0]
            for f in resampler.resample(frame) + resampler.resample(None)
        ]
    )
    if len(mono) < 1200 or np.max(abs(mono)) < 0.02:
        raise ValueError("Empty or truncated prompt: " + phrase)
    gain = min(0.84 / np.max(abs(mono)), 0.107 / np.sqrt(np.mean(mono**2)), 1.85)
    mono[:32] *= np.linspace(0, 1, 32)
    mono[-32:] *= np.linspace(1, 0, 32)
    return (mono * gain * 32767).round().astype("<i2").tobytes()


def build(voice, force=False):
    entries = {
        voice_bank.key(voice, line).split(".")[0]: line
        for line in sorted(set(vocabulary(voice)))
    }
    FOLDER.mkdir(exist_ok=True)
    dest = FOLDER / (voice + ".zip")
    clips = {}
    if dest.exists() and not force:
        with zipfile.ZipFile(dest) as old:
            clips = {k: old.read(k) for k in entries if k in old.NameToInfo}
    todo = [k for k in entries if k not in clips]
    if todo:
        with ProcessPoolExecutor(max_workers=3) as pool:
            for k, body in zip(
                todo,
                pool.map(convert, [(voice, entries[k]) for k in todo]),
                strict=True,
            ):
                clips[k] = body
    tmp = dest.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w") as output:
        for k in entries:
            output.writestr(
                zipfile.ZipInfo(k), clips[k], compress_type=zipfile.ZIP_DEFLATED
            )
    tmp.replace(dest)
    print(voice, len(clips), "prompts", dest.stat().st_size, "bytes", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Regenerate after a model or audio change.",
    )
    args = parser.parse_args()
    for name in ("en", "hi"):
        build(name, args.rebuild)
