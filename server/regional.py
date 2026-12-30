"""Reviewed provider records. Clinic hours are never labelled as registration windows."""

import json
import re
from pathlib import Path

CHECKED = "2026-12-30"
BRANCHES = {
    r["id"]: r
    for r in json.loads(
        Path(__file__).with_name("regional_branches.json").read_text(encoding="utf-8")
    )
}
NOTES = {
    "clinic": [
        "Published branch hours. Confirm the doctor’s OPD and last registration before travelling.",
        "शाखा का समय। डॉक्टर की ओपीडी और अंतिम पंजीकरण का समय पहले पूछें।",
    ],
    "opd": [
        "Published outpatient hours. Confirm the department and last registration.",
        "प्रकाशित ओपीडी समय। विभाग और अंतिम पंजीकरण का समय पूछ लें।",
    ],
    "registration": [
        "Outpatient registration. Confirm doctor availability.",
        "ओपीडी पंजीकरण। डॉक्टर की उपलब्धता पूछ लें।",
    ],
    "confirm": [
        "Call the appointment desk for department hours. Round-the-clock emergency cover does not establish OPD hours.",
        "विभाग का समय अपॉइंटमेंट डेस्क से पूछें। आपातकालीन सेवा का समय अलग है।",
    ],
}
BRANDS = {
    "Dr Agarwals": r"\b(?:dr |doctor )?ag+arwa+l(?:s| s)?\b|अग्रवाल|अगरवाल",
    "ASG": r"\ba ?s ?g\b|ए ?एस ?जी",
}
MORE = (
    "Say a number or ask for more hospitals.",
    "नंबर बोलें या और अस्पताल पूछें।",
    "नंबर बोलें या और हॉस्पिटल पूछें।",
)
FIRST = ("Which hospital?", "कौन सा अस्पताल?", "कौन सा हॉस्पिटल?")
LABELS = {
    "registration": ("Registration", "पंजीकरण", "रजिस्ट्रेशन"),
    "opd": ("Outpatient hours", "ओपीडी का समय", "ओपीडी टाइम"),
    "clinic": ("Branch hours", "शाखा का समय", "ब्रांच टाइम"),
}


def catalogue():
    for key, b in BRANCHES.items():
        sources = {
            "Published hours" if b["scope"] != "confirm" else "Contact": b["source"]
        }
        if b["url"] != b["source"]:
            sources["Appointments" if b["route"] != "enquiry" else "Enquiries"] = b[
                "url"
            ]
        if "extra" in b:
            sources["Hospital"] = b["extra"]
        yield (
            key,
            dict(
                {
                    k: b[k]
                    for k in (
                        "name",
                        "hindi",
                        "address",
                        "phone",
                        "city",
                        "care",
                        "area",
                        "scope",
                    )
                },
                location=b["area"][1],
                services=b.get("services", []),
                exam=b.get("exam", False),
                checked=CHECKED,
                sources=sources,
                contact=["Appointments", "अपॉइंटमेंट"]
                if b["route"] == "call"
                else ["Enquiries", "पूछताछ"],
                notes=NOTES[b["scope"]],
                untilLast=b.get("until_last_patient"),
            ),
        )


def names(text):
    """Match complete branch and locality phrases, never infer a chain from a city."""
    found = []
    for key, b in BRANCHES.items():
        terms = [*b["area"], *b.get("aliases", []), b["name"], b["hindi"]]
        if any(
            re.search(r"(?<!\w)" + re.escape(t.lower()) + r"(?!\w)", text)
            for t in terms
        ):
            found.append(key)
    return found


def hours_reply(answer, lang, clock, duration, weekdays, weekly):
    from datetime import date

    key = answer["ids"][0]
    row = BRANCHES[key]
    parts = [row["hindi" if lang else "name"]]
    plan = answer["plan"]
    status = plan["status"]

    def say(en, hi, mix):
        return [en, hi, mix][lang]

    if status == "unknown":
        parts.append(
            say(
                "Call the appointment desk for department hours.",
                "ओपीडी का समय अपॉइंटमेंट डेस्क से पूछें।",
                "ओपीडी टाइम कॉल करके कन्फर्म करें।",
            )
        )
    elif status == "until_last":
        parts.append(
            say(
                "OPD starts at {start} and runs until the last patient. Call to check the day.",
                "ओपीडी {start} से आखिरी मरीज़ तक चलती है। दिन फ़ोन पर पूछें।",
                "ओपीडी {start} से लास्ट पेशेंट तक है। दिन कॉल करके चेक करें।",
            ).format(start=clock(plan["start"]))
        )
    elif answer.get("pending"):
        parts.append(say("AM or PM?", "सुबह या दोपहर के बाद?", "ए एम या पी एम?"))
    elif status == "confirm_day":
        parts.extend(
            [
                LABELS[row["scope"]][lang],
                duration(plan["window"]),
                say(
                    "Confirm the day by phone.",
                    "दिन की पुष्टि फ़ोन पर करें।",
                    "दिन कॉल करके चेक करें।",
                ),
            ]
        )
    elif status == "unlisted":
        parts.append(
            say(
                "No hours are listed for that day. Call before you go.",
                "उस दिन का समय नहीं दिया है। फ़ोन पर पूछें।",
                "इस दिन के आवर्स लिस्टेड नहीं हैं। पहले कॉल करें।",
            )
        )
    else:
        parts.append(LABELS[row["scope"]][lang])
        if not answer["date"]:
            week = weekly[key]
            if all(w == week[0] for w in week):
                parts.extend([say("Every day", "हर दिन", "हर दिन"), duration(week[0])])
            else:
                parts.extend(
                    [
                        say("Monday to Saturday", "सोमवार से शनिवार", "मंडे से सैटरडे")
                        if week[0] == week[5]
                        else say("Monday to Friday", "सोमवार से शुक्रवार", "मंडे से फ्राइडे"),
                        duration(week[0]),
                    ]
                )
                if week[5] != week[0]:
                    parts.extend([say("Saturday", "शनिवार", "सैटरडे"), duration(week[5])])
                if week[6]:
                    parts.extend([say("Sunday", "रविवार", "संडे"), duration(week[6])])
        else:
            day = date.fromisoformat(answer["date"])
            parts.extend(
                [
                    weekdays[day.weekday()] if lang else day.strftime("%A"),
                    duration(plan["window"]),
                ]
            )
            if status == "early":
                parts.append(
                    say(
                        "That is before opening.",
                        "आप समय से पहले पहुँचेंगे।",
                        "ओपन होने से पहले पहुँचेंगे।",
                    )
                )
            elif status == "late":
                parts.append(
                    say(
                        "At or after closing. Arrive earlier.",
                        "तब तक बंद हो जाएगा। पहले पहुँचें।",
                        "क्लोज़िंग तक पहुँचेंगे। पहले आइए।",
                    )
                )
            elif status == "within":
                parts.append(
                    say(
                        "Within published hours.",
                        "दिए गए समय के अंदर।",
                        "लिस्टेड टाइम के अंदर।",
                    )
                )
        if row["scope"] == "clinic":
            parts.append(
                say(
                    "Confirm the doctor's OPD before visiting.",
                    "जाने से पहले डॉक्टर की ओपीडी पूछें।",
                    "पहले डॉक्टर का ओपीडी टाइम कन्फर्म करें।",
                )
            )
    return "\n".join(parts)
