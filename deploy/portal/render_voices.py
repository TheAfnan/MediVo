"""Build the portal's public phrase library offline, without a database or recordings."""

import calendar

from server import answers, catalog, narration, time_check
from server.follow import HELPERS


def templates(lang):
    i = ("en", "hi", "mix").index(lang)
    for lines in (
        *answers.REPLIES.values(),
        answers.BLOCKED,
        answers.STALE,
        answers.FOLLOW,
    ):
        yield lines[i]

    def msg(reply, kind=None, stage=None, **fields):
        return answers.message(
            {
                "lang": lang,
                "reply": reply,
                "fields": {"intent": fields.pop("intent", "upcoming")},
                "answer": {"kind": kind, "stage": stage, **fields},
            }
        )

    for kind in ("unmatched", "choose_doctor", "choose_service"):
        yield msg("lookup", kind)
    for intent in ["history", "upcoming"]:
        yield msg("lookup", "visits", visits=[], intent=intent)

    rows = [catalog.RELEASE["directory", code, 2] for code in catalog.SERVICES]
    yield msg("lookup", "listing", rows=rows)
    yield msg("lookup", "listing", rows=rows[:3])
    for row in rows:
        yield msg("lookup", "listing", rows=[row])
        for doctor, person in row["providers"].items():
            yield msg("lookup", "listing", rows=[dict(row, providers={doctor: person})])
        yield msg(
            "lookup",
            "guide",
            rows=[row],
            guide=catalog.RELEASE["guide", row["service"], 3],
        )

    when = "2024-01-02T09:30:00+05:30"
    slots = [
        {
            "service": row["service"],
            "room": row["room"],
            "clinician": doctor,
            "starts": when,
        }
        for row in rows
        for doctor in (row["providers"] or ["scan"])
    ]
    for stage in [
        "service",
        "date",
        "doctor",
        "unsupported",
        "absent",
        "changed",
        "empty",
        "declined",
        "obsolete",
        "pending",
        "blocked",
    ]:
        yield msg("schedule", stage=stage)
    yield msg("schedule", stage="date", invalid=True)
    yield msg("schedule", stage="blocked", trip=True)
    for busy in (True, False):
        yield msg("schedule", stage="times", options=slots, unavailable=busy)

    def with_repeat(text):
        for status in ("ask", "resolved"):
            yield time_check.words(
                {
                    "lang": lang,
                    "answer": {"kind": "schedule", "slot": slots[0]},
                    "repeat": {"status": status},
                },
                text,
            )

    for v in slots:
        for intent in ("history", "upcoming"):
            yield msg("lookup", "visits", visits=[v], intent=intent)
        yield msg("schedule", stage="choose", items=[v, v])
        for old, new in [(None, v), (v, None), (v, v)]:
            for stage in ["offer", "saved"]:
                text = msg("schedule", stage=stage, slot=new, old=old)
                yield text
                if stage == "saved" and new:
                    yield from with_repeat(text)
            yield msg("schedule", stage="offer", slot=new, old=old, notice=True)
        if v["clinician"] != "scan":
            for stage in ("offered", "accepted", "verified", "choose"):
                text = msg("swap", stage=stage, old=v, starts=when, items=[v, v])
                yield text
                if stage == "verified":
                    yield from with_repeat(text)
    for margin in (0, 5, 10, 15, 20, 30, 35):
        yield msg("schedule", stage="kept", old=slots[1], trip=True, margin=margin)
        yield msg(
            "schedule",
            stage="offer",
            slot=slots[1],
            old=slots[1],
            trip=True,
            margin=margin,
        )

    for stage in [
        "absent",
        "busy",
        "date",
        "window",
        "closed",
        "expired",
        "blocked",
        "obsolete",
        "review",
        "vacancy",
        "preferences",
        "waiting",
    ]:
        yield msg("swap", stage=stage, opening=slots[0], low="09:00", high="11:30")
    for stage in [
        "pick",
        "choose",
        "lead",
        "helper",
        "scheduled",
        "declined",
        "empty",
        "none",
        "changed",
        "superseded",
        "cancelled",
        "delivered",
        "failed",
        "revoked",
        "used",
        "expired",
        "pending",
    ]:
        yield msg("follow", stage=stage, topic="reminder", due=when, items=slots)
    yield msg("follow", stage="lead", topic="reminder", invalid=True)
    for topic in ("pass", "reminder"):
        yield msg("follow", stage="offer", topic=topic, remove=True)
    for who in HELPERS:
        yield msg("follow", stage="offer", topic="pass", helper=who, due=when)
        yield msg("follow", stage="active", topic="pass", helper=who, expires=when)
    yield msg(
        "follow",
        stage="offer",
        topic="reminder",
        visit=slots[0],
        due=when,
        target="0000",
    )
    for status in (
        "ask",
        "period",
        "clarify",
        "correct",
        "matched",
        "resolved",
        "review",
    ):
        for stage in ("empty", "obsolete", "current", "pick"):
            yield time_check.words(
                {
                    "lang": lang,
                    "answer": {
                        "kind": "time",
                        "stage": stage,
                        "starts": when,
                        "items": slots,
                    },
                    "repeat": {"status": status},
                },
                "",
            )


def entries(lang):
    en = lang == "en"
    for m in range(1, 13):
        for day in range(1, calendar.monthrange(2024, m)[1] + 1):
            yield narration.spoken_day(day, m, en)
    for h in range(6, 20):
        for mm in (0, 15, 30, 45):
            value = narration.spoken_clock(h, mm, en)
            yield value
            if en:
                yield "at " + value
    for i in range(10):
        yield narration.number(i, en)
    for mode in ["en"] if en else ["hi", "mix"]:
        for text in templates(mode):
            for phrase, _ in narration.pieces(text, en):
                yield phrase


def render(entry):
    """Synthesise a public phrase and keep a little air around both ends."""
    import io
    import wave

    import numpy as np
    import soundfile as sf

    from server import speech, voice_bank

    lang, text = entry
    name = speech.VOICES[lang]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        speech.voice(name).synthesize_wav(
            text, out, syn_config=speech.voice_settings(name)
        )
    samples, rate = sf.read(io.BytesIO(buf.getvalue()), dtype="float32")
    active = np.flatnonzero(abs(samples) > 0.004)
    if rate != voice_bank.RATE or len(active) < 100:
        raise ValueError("Empty audio or unexpected sample rate")
    samples = samples[max(0, active[0] - 530) : active[-1] + 860]
    samples *= min(
        0.88 / abs(samples).max(), 0.112 / np.sqrt(np.mean(samples * samples))
    )
    # Five millisecond edge fades avoid clicks without clipping consonants.
    ramp = np.linspace(0, 1, 110)
    samples[:110] *= ramp
    samples[-110:] *= ramp[::-1]
    compressed = io.BytesIO()
    sf.write(
        compressed,
        samples,
        rate,
        format="OGG",
        subtype="VORBIS",
        compression_level=0.52,
    )
    return compressed.getvalue()


def opd_entries(lang):
    """Only fixed hospital replies and published facts, without patient details."""
    from datetime import date, timedelta

    from server import hospitals, voice_bank

    def prompts():
        for i in [0] if lang == "en" else [1, 2]:
            for stage in (
                "browse",
                "missing",
                "clarify",
                "invalid",
                "readonly",
                "declined",
                "handoff",
            ):
                yield hospitals.describe({"stage": stage}, i)
            yield hospitals.describe({"stage": "browse", "chain": "AIIMS"}, i)
            for ids in (
                ["malviya", "vaishali"],
                ["malviya", "vaishali", "manipal"],
                ["gnec", "maids", "aiims"],
                ["chennai", "coimbatore", "madurai"],
            ):
                yield hospitals.describe({"stage": "choose", "ids": ids}, i)
            yield hospitals.regional.MORE[i]
            yield hospitals.regional.FIRST[i]
            for prompt in hospitals.care_tools.PROMPTS.values():
                yield prompt[i]
            for row in hospitals.FACILITIES.values():
                yield row["hindi" if i else "name"]
                if row.get("area"):
                    yield row["area"][int(bool(i))]
            for prompt in hospitals.lucknow_voice.PROMPTS.values():
                yield prompt[i]
            for key in hospitals.FACILITIES:
                a = {"ids": [key], "date": "", "plan": hospitals.plan(key, "", "")}
                for stage in ("detail", "address", "phone", "portal"):
                    yield hospitals.describe(dict(a, stage=stage), i)
                if key not in hospitals.WEEKLY:
                    continue
                a["stage"] = "detail"
                yield hospitals.describe(dict(a, pending=True), i)
                dates = [date(2024, 1, 1) + timedelta(days=n) for n in range(7)]
                if key in hospitals.SUMMER:
                    dates.extend(date(2024, 6, 3) + timedelta(days=n) for n in range(6))
                if key in hospitals.CLOSURES:
                    dates.append(date(2024, 1, 26))
                for d in dates:
                    day = d.isoformat()
                    times = ["", "06:00", "09:00", "11:00", "18:00", "22:00"]
                    if key in hospitals.EXTRA_SHIFT:
                        times.extend(["12:10", "13:00", "15:00", "16:10"])
                    for time in times:
                        a.update(date=day, plan=hospitals.plan(key, day, time))
                        yield hospitals.describe(a, i)

    original = voice_bank.archive(lang)
    for prompt in prompts():
        for phrase, _ in narration.pieces(prompt, lang == "en"):
            if voice_bank.key(lang, phrase) not in original.NameToInfo:
                yield phrase


def build(lang, workers=2, rebuild=False, opd=False):
    import zipfile
    from concurrent.futures import ProcessPoolExecutor

    from server import voice_bank

    folder = voice_bank.LIBRARY
    folder.mkdir(exist_ok=True)
    target = folder / (("opd-" if opd else "") + lang + ".zip")
    clips = {
        voice_bank.key(lang, t): t
        for t in sorted(set(opd_entries(lang) if opd else entries(lang)))
    }
    data = {}
    if target.exists() and not rebuild:
        with zipfile.ZipFile(target) as old:
            data = {k: old.read(k) for k in clips if k in old.NameToInfo}
    missing = [k for k in clips if k not in data]
    if missing:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for k, raw in zip(
                missing,
                pool.map(render, [(lang, clips[k]) for k in missing]),
                strict=True,
            ):
                data[k] = raw
    tmp = target.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w") as bank:
        for k in clips:
            bank.writestr(zipfile.ZipInfo(k), data[k])
    tmp.replace(target)
    print(lang, len(data), "phrases")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Regenerate all clips after a model or tuning change.",
    )
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--opd", action="store_true", help="Build the separate OPD supplements"
    )
    args = parser.parse_args()
    for lang in ("en", "hi"):
        build(lang, args.workers, args.rebuild, args.opd)
