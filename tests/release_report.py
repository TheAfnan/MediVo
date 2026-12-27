"""Portable, offline Phase 8 report. Read only checked synthetic fixtures."""

import base64
import csv
import hashlib
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / "evidence"


def data(name):
    return json.loads((E / f"phase8-{name}.json").read_text())


def rows(name):
    with (E / f"phase8-{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def inline(path, kind):
    return "data:" + kind + ";base64," + base64.b64encode(path.read_bytes()).decode()


def make():
    voice, text = data("synthetic-scores"), data("text-scores")
    samples, paired = rows("synthetic"), rows("delay")
    assert len(samples) == 40 and len(paired) == 72
    report = (ROOT / "tests" / "report-template.html").read_text()
    report = report.replace(
        "LOGO_SRC", inline(ROOT / "public/medivo.webp", "image/webp")
    )
    for image in ("arrival", "bus", "delay"):
        report = report.replace(
            "SCREEN_" + image, inline(E / f"phase8-{image}.png", "image/png")
        )
    demo = []
    for name, label in [
        ("success", "Approved"),
        ("refusal", "Refused"),
        ("delay", "30 min late"),
        ("repeat", "Repeat"),
    ]:
        assert data("story-" + name)["pass"]
        d = data("ledger-" + name)
        assert d["approval_owners"] == d["swapped_history"] == d["verified_pairs"] * 2
        demo.append(
            f"<tr><th>{label}</th><td>{d['review_times'][0][-1]}</td><td>{d['review_times'][1][-1]}</td><td>{d['verified_pairs']}</td><td>{d['single_view']}</td><td>{d['delivered']}</td></tr>"
        )
    report = report.replace("LEDGER_ROWS", "".join(demo))
    results = []
    for name, row in [
        ("English", voice["en"]),
        ("Hindi", voice["hi"]),
        ("Hinglish", voice["mix"]),
        ("All synthetic", voice["all"]),
        ("All typed", text["all"]),
    ]:
        results.append(
            f"<tr><th>{name}</th><td>{row['intent']}/{row['n']}</td><td>{row['correct_times']}/{row['time_fields']}</td><td>{row['achieved']}/{row['n']}</td></tr>"
        )
    a = voice["all"]
    stats = f"{a['referrals']}/4 medical and emergency prompts reached the intended referral. {a['staff_cases']} staff cases included travel issues. The test found {a['false_confirmations']} false confirmations. After a completed audio upload, the median time to a text reply was {a['ms_to_response'][0] / 1000:.2f} seconds. The 95th percentile was {a['ms_to_response'][1] / 1000:.2f} seconds."
    report = report.replace("SCORE_ROWS", "".join(results)).replace(
        "VOICE_STATS", stats
    )
    prompts = []
    baseline = data("voice-baseline")["cases"]
    raw = {x["id"]: x for x in data("synthetic")}
    for r in samples:
        uid = r["id"]
        assert uid in [f"{prefix}{i:02d}" for prefix in "EH" for i in range(1, 21)]
        clip = ROOT / "tests" / "fixtures" / "trial" / (uid + ".wav")
        audio = inline(clip, "audio/wav")
        previous = baseline.get(uid)
        if previous:
            assert hashlib.sha256(clip.read_bytes()).hexdigest() == previous["sha256"]
        state = "warning" if r["outcome"] == "miss" else "ok"
        prompts.append(
            f'<details data-replay="{int(bool(previous))}" data-lang="{r["language"]}" data-state="{state}"><summary>{uid} · {escape(r["task"].capitalize())} <span class="{state}">{escape(r["outcome"])}</span></summary><audio preload="none" aria-label="Synthetic call {uid}" controls src="{audio}"></audio>'
        )
        if previous:
            prompts.append(
                f'<p class="note"><b>Previously heard</b> &nbsp; {escape(previous["caption"])}</p>'
            )
        for key, label in [
            ("prompt", "Prompt"),
            ("caption", "Heard"),
            ("response", "Reply"),
        ]:
            prompts.append(f"<p><b>{label}</b> &nbsp; {escape(r[key])}</p>")
        if raw[uid].get("uncertain"):
            prompts.append(
                '<p class="note">The patient sees a reminder to check this caption before sending.</p>'
            )
        if raw[uid].get("typed_followup"):
            c = raw[uid]["typed_followup"]
            prompts.append(
                f"<p><b>Typed correction</b> &nbsp; {escape(c['response'])} → {escape(c['outcome'])}</p>"
            )
        prompts.append("</details>")
    chart = []
    for delay in ("0", "15", "30"):
        group = [x for x in paired if x["delay_min"] == delay]
        assert len(group) == 24
        chart.append(
            [
                sum(x[k] != "" and float(x[k]) >= 0 for x in group)
                for k in ("ordinary_margin_min", "matching_margin_min")
            ]
        )
    report = report.replace("SAMPLES", "".join(prompts)).replace(
        "CHART_DATA", json.dumps(chart)
    )
    (E / "phase8-report.html").write_text(report)


if __name__ == "__main__":
    make()
