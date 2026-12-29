"""Read-only hospital directory. No connection to the simulated slot ledger."""

import re
from datetime import date, datetime, timedelta

from . import intake, time_check
from .db import IST
from .hospital_data import FACILITIES, REGISTRATION
from .scheduling import select_index

CITIES = {
    "New Delhi": r"\b(?:delhi|dilli|dehli)\b|दिल्ली|देहली|दिली",
    "Jaipur": r"\bjai ?pur\b|जयपुर|जय पुर",
    "Chennai": r"\b(?:chennai|madras)\b|चेन्नई|चेन्नै|चैन्नई",
    "Coimbatore": r"\b(?:coimbatore|kovai)\b|कोयम्बटूर|कोयंबटूर|कोयंबतूर",
    "Madurai": r"\bmadurai\b|मदुरै|मदुरई|मदुराई",
}
CARE = {
    "Eye care": r"\b(?:eye[s]?|i(?= hospital)|ophthalmology|aankh\w*|ankh\w*)\b|आ[ंँ]?ख|नेत्र|आई (?:केयर|हॉस्पिटल|अस्पताल|क्लिनिक|सेंटर|सेन्टर)",
    "Dental care": r"\b(?:dental|teeth|tooth|dentist|daant\w*|dant\w*)\b|द[ा]?[ंँ]त|डेंटल|डेन्टल",
    "Multispeciality": r"multi ?special|मल्टी ?स्पेश",
}
BRANCH = {
    "gnec": r"\bgnec\b|guru ?nan[au]k|गुरु ?नानक|गुरू ?नानक",
    "maids": r"\bmaids\b|maul?ana a[sz]a[d]?|maulana|मौलाना|मौला ना आजाद|मेड्स|मेडस|एम ए आई डी एस",
    "aiims": r"\b(?:aiims|aims|all india institute)\b|एम्स",
    "malviya": r"mal[av]+[iy]+a|malviya|calgiri|मालवीय|मालविय|मालवीया",
    "vaishali": r"vaishali|वैशाली|amrapali|आम्रपाली",
    "manipal": r"manipal|vidh?yadhar|मणिपाल|मनिपाल|विद्याधर",
}
CHAINS = {
    "Centre for Sight": r"cent(?:er|re) for (?:sight|site)|सेंटर (?:फॉर|फ़ॉर|फोर) साइट",
    "Aravind": r"aravind|arvind|अरविंद|अरविन्द|अरविंड",
}
HOSPITAL = r"hospital|अस्पताल|हॉस्पिटल|हास्पिटल|aspata+l|asptal|opd\b|\bo p d\b|ओ ?पी ?डी|पंजीकरण|रजिस्ट्रेशन|registration"
CHANGE = r"\b(?:book|booking|reserve|reschedule|cancel|swap|appoint(?:ment)?|confirm)\b|बुक|अपॉइंट|अपॉइन्ट|रद्द|कैंसल|स्वैप|कन्फर्म|पुष्टि"
UNSUPPORTED = r"\b(?:udaipur|mumbai|pune|patna|kolkata|agra|goa|bengaluru|bangalore|hyderabad|jodhpur|lucknow|noida|gurgaon|gurugram|kota|indore|surat|ahmedabad|chandigarh|bhopal|apollo|fortis|sms)\b|उदयपुर|मुंबई|मुम्बई|पुणे|पटना|लखनऊ|बेंगलुरु|जोधपुर|अपोलो|फोर्टिस"
WEEK = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


def matches(options, phrase):
    return [k for k, pattern in options.items() if re.search(pattern, phrase)]


def minutes(t):
    return 60 * int(t[:2]) + int(t[-2:])


def plan(key, day, arrival):
    """Compare against published counter hours only. Closing time is exclusive."""
    schedule = REGISTRATION.get(key)
    if not schedule:
        return {"status": "unknown"}
    if not day:
        return {"status": "weekly"}
    d = date.fromisoformat(day)
    window = schedule[d.weekday()]
    result = {"status": "hours" if window else "unlisted", "window": window}
    if window and arrival:
        until = minutes(window[1]) - minutes(arrival)
        wait = minutes(window[0]) - minutes(arrival)
        result.update(
            status="early" if wait > 0 else "late" if until <= 0 else "within",
            minutes=wait if wait > 0 else abs(until),
        )
    if result["status"] in ("unlisted", "late"):
        for i in range(1, 8):
            next_day = d + timedelta(days=i)
            if next_day.year > 9998:
                break
            if periods := schedule[next_day.weekday()]:
                result.update(nextDate=next_day.isoformat(), nextWindow=periods)
                break
    return result


def project(answer):
    # Attach facts only from this deployment, never from a transcript or browser.
    return {
        **answer,
        "today": datetime.now(IST).date().isoformat(),
        "catalog": [
            dict(row, id=k, week=REGISTRATION.get(k)) for k, row in FACILITIES.items()
        ],
    }


def run(prior, old, body):
    if body.action not in ("send", "begin", "hospital"):
        return
    begin = body.action == "begin"
    if begin and body.text != "hospitals":
        return
    form = body.action == "hospital"
    s = intake.norm(body.text)
    if not form and intake.safety(s):
        return
    previous = old.get("kind") == "hospitals" and not begin
    cities, names, cares, chains = [
        matches(group, s) for group in (CITIES, BRANCH, CARE, CHAINS)
    ]
    explicit = bool(
        names
        or chains
        or re.search(HOSPITAL, s)
        or (cities and (cares or re.search(r"clinic|क्लिनिक", s)))
    )
    if not (begin or form or explicit or previous):
        return
    lang = body.mode
    if lang == "auto":
        lang = intake.language(s)
        if re.search(r"हॉस्पिटल|सैटरडे|सेटरडे|संडे|डेंटल|रजिस्ट्रेशन", s):
            lang = "mix"
        elif previous and not explicit and len(s.split()) <= 3 and lang == "en":
            lang = prior.get("lang", lang)
    today = datetime.now(IST).date()
    a = {
        "kind": "hospitals",
        "ids": [],
        "city": "",
        "care": "",
        "date": "",
        "arrival": "",
    }

    def finish(stage):
        a["stage"] = stage
        if len(a["ids"]) == 1:
            key = a["ids"][0]
            a["plan"] = plan(key, a["date"], a["arrival"])
        return (
            {
                "draft": {
                    "reply": "hospitals",
                    "lang": lang,
                    "fields": {"intent": "hospitals"},
                    "misses": 0,
                },
                "answer": a,
                "events": [["hospitals", "checked"]],
            },
            not previous,
        )

    if begin:
        return finish("browse")
    if form:
        key = body.text
        if key not in FACILITIES:
            return finish("missing")
        a.update(ids=[key], city=FACILITIES[key]["city"], care=FACILITIES[key]["care"])
        try:
            day = date.fromisoformat(body.opd_date) if body.opd_date else None
            if day and (day < today or day.year > 9998):
                raise ValueError
            if body.opd_time and not (
                day and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", body.opd_time)
            ):
                raise ValueError
        except ValueError:
            return finish("invalid")
        a.update(date=day.isoformat() if day else "", arrival=body.opd_time)
        return finish("detail")

    if re.search(UNSUPPORTED, s):
        return finish("missing")
    if any(len(g) > 1 for g in (cities, names, cares, chains)):
        return finish("clarify")
    # Keep real-facility requests isolated, including a later "book it".
    if re.search(CHANGE, s):
        return finish("readonly")
    # A new search without a recognisable city must never inherit the last
    # branch, even when only one facility covers the requested speciality.
    searching = re.search(r"hospital|अस्पताल|हॉस्पिटल|हास्पिटल|aspata+l|asptal", s)
    followup = re.search(
        r"phone|number|address|contact|helpline|location|timing|hours|इस |उस |this |that |फ़ोन|फोन|नंबर|नम्बर|पता|समय|संपर्क",
        s,
    )
    no_location = not (cities or names or chains)
    if (
        no_location
        and searching
        and not followup
        and (not previous or len(old.get("ids", [])) <= 1)
    ):
        a["care"] = cares[0] if cares else ""
        return finish("browse")
    choice = select_index(s) if previous else None
    prev_ids = old.get("ids", []) if previous else []
    focused = previous and not any((cities, names, chains, cares))
    if (
        choice is not None
        and len(prev_ids) == 1
        and not re.search(r"option|विकल्प|ऑप्शन", s)
    ):
        choice = None
    if choice is not None:
        if choice >= len(prev_ids):
            return finish("clarify")
        ids = [prev_ids[choice]]
    elif focused and prev_ids:
        ids = prev_ids
    else:
        city = (
            cities[0]
            if cities
            else (old.get("city", "") if previous and not names and not chains else "")
        )
        care = (
            cares[0]
            if cares
            else (
                old.get("care", "")
                if previous and cities and not names and not chains and not prev_ids
                else ""
            )
        )
        a.update(city=city, care=care)
        ids = [
            k
            for k, r in FACILITIES.items()
            if (not city or r["city"] == city)
            and (not care or r["care"] == care)
            and (not names or k in names)
            and (not chains or r["name"].startswith(chains[0]))
        ]
    if not ids:
        return finish("missing")
    if len({FACILITIES[k]["city"] for k in ids}) == 1:
        a["city"] = FACILITIES[ids[0]]["city"]
    if len({FACILITIES[k]["care"] for k in ids}) == 1:
        a["care"] = FACILITIES[ids[0]]["care"]
    # A patient may give the arrival before selecting a branch.
    keep = previous and (focused or not prev_ids or bool(set(ids) & set(prev_ids)))
    if keep:
        for field in ("date", "arrival", "pending"):
            if field in old:
                a[field] = old[field]
    if len(ids) <= 3:
        a["ids"] = ids
    s = re.sub(r"\b(?:shanivaar|sanivar|saturday)\b|सैटरडे|सैटरडै|सेटरडे", "saturday", s)
    for word, weekday in zip(
        ("मंडे", "ट्यूज़डे|ट्यूजडे", "वेडनेसडे|वेंसडे", "थर्सडे", "फ्राइडे", "सैटरडे", "संडे"),
        intake.DAYS,
        strict=True,
    ):
        s = re.sub(word, weekday[0], s)
    if choice is None:
        day = intake.extract_date(s, today)
        if (
            day == "invalid"
            or re.search(
                r"\byesterday\b|बीता कल|बीते कल|पिछले|पिछला|\b(?:last|pichhle|pichle) (?:week|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
                s,
            )
            or (day and day.startswith("9999-"))
            or sum(any(w in s for w in group) for group in intake.DAYS) > 1
        ):
            a.pop("pending", None)
            a.update(date="", arrival="")
            return finish("invalid")
        if day:
            a["date"] = day
        # Parse explicit arrival times with the same spoken clock as visit verification.
        clock = re.sub(r"\bi am\b", "i", s)
        clock = re.sub(r"\b(?:and|do)\b(?! baje)", " ", clock)
        parsed = time_check.parse(clock, today, a.get("pending"))
        if "time" in parsed:
            a["arrival"] = parsed["time"]
            a.pop("pending", None)
        elif "hour" in parsed:
            a["pending"] = parsed
            a["arrival"] = ""
        elif re.search(r"\d+:\d+|\d+ *(?:am|pm|बजे|baje)|\b\d{1,2} (?:or|ya) \d", s):
            a.pop("pending", None)
            a["arrival"] = ""
            return finish("invalid")
    if not a["ids"]:
        return finish("browse")
    if len(ids) > 1:
        return finish("choose")
    if re.search(
        r"address|location|where|pata\b|kahan|kaha\b|(?:^| )पता|कहाँ|कहां|लोकेशन|एड्रेस", s
    ):
        return finish("address")
    if re.search(r"phone|number|contact|helpline|फ़ोन|फोन|नंबर|नम्बर|संपर्क|कॉल", s):
        return finish("phone")
    return finish("detail")


def describe(a, i):
    def say(en, hi, mix):
        return (en, hi, mix)[i]

    def label(k):
        row = FACILITIES[k]
        return row["hindi" if i else "name"]

    def clock(t):
        h, m = map(int, t.split(":"))
        if i:
            return f"{'सुबह' if h < 12 else 'दोपहर'} {h % 12 or 12}:{m:02} बजे"
        return f"{h % 12 or 12}:{m:02} {'AM' if h < 12 else 'PM'}"

    def duration(w):
        return clock(w[0]) + say(" to ", " से ", " से ") + clock(w[1])

    stage = a["stage"]
    if stage == "browse":
        return say(
            "Which city? I cover Jaipur, Delhi, Chennai, Coimbatore and Madurai.",
            "कौन सा शहर? जयपुर, दिल्ली, चेन्नई, कोयंबटूर या मदुरै?",
            "किस सिटी में? जयपुर, दिल्ली, चेन्नई, कोयंबटूर या मदुरै?",
        )
    if stage == "readonly":
        return say(
            "I can check published hours only. Contact the hospital for appointments. Nothing was booked.",
            "यहाँ केवल समय देख सकते हैं। बुकिंग नहीं हुई। अस्पताल से संपर्क करें।",
            "यहाँ सिर्फ़ टाइमिंग देख सकते हैं। बुकिंग नहीं हुई। हॉस्पिटल से संपर्क करें।",
        )
    if stage == "missing":
        return say(
            "I have no verified match. Try a listed hospital or a different city.",
            "इसकी पुष्टि नहीं हो सकी। सूची से अस्पताल या दूसरा शहर बताइए।",
            "वेरिफाइड मैच नहीं मिला। लिस्ट से कोई हॉस्पिटल या दूसरी सिटी बताइए।",
        )
    if stage == "clarify":
        return say(
            "Please choose one hospital or city.",
            "एक अस्पताल या शहर बताइए।",
            "एक हॉस्पिटल या सिटी बताइए।",
        )
    if stage == "invalid":
        return say(
            "Please give one valid visit date and arrival time, including AM or PM.",
            "एक सही तारीख़ और सुबह या शाम के साथ पहुँचने का समय बताइए।",
            "एक सही डेट और अराइवल टाइम, ए एम या पी एम के साथ बताइए।",
        )
    if stage == "choose":
        return ", ".join(label(k) for k in a["ids"]) + say(
            ". Which one?", "। कौन सा अस्पताल?", "। कौन सा हॉस्पिटल?"
        )
    k = a["ids"][0]
    row = FACILITIES[k]
    name = label(k) + ". "
    if stage == "phone":
        if not row["phone"]:
            return name + say(
                "No general enquiry number verified. Check the official page.",
                "सामान्य पूछताछ का नंबर सत्यापित नहीं है। आधिकारिक पेज देखें।",
                "जनरल हेल्पलाइन वेरिफाइड नहीं है। ऑफिशियल पेज देखें।",
            )
        return (
            name
            + row["contact"][int(bool(i))]
            + ". "
            + " ".join(row["phone"].replace(" ", ""))
            + "."
        )
    if stage == "address":
        return name + row["location" if i else "address"] + "."
    p = a["plan"]
    if p["status"] == "unknown":
        return name + say(
            "I could not verify OPD registration hours. Please call the hospital before travelling.",
            "पंजीकरण का समय सत्यापित नहीं है। जाने से पहले अस्पताल को फ़ोन करें।",
            "ओपीडी रजिस्ट्रेशन टाइम वेरिफाइड नहीं है। पहले हॉस्पिटल को कॉल करें।",
        )
    if a.get("pending"):
        return say("Do you mean AM or PM?", "सुबह या दोपहर के बाद?", "ए एम या पी एम?")
    if not a["date"]:
        times = duration(REGISTRATION[k][0])
        schedule = (
            say("Monday to Saturday, ", "सोमवार से शनिवार, ", "मंडे से सैटरडे, ") + times
        )
        if k == "gnec":
            schedule = (
                say("Monday to Friday, ", "सोमवार से शुक्रवार, ", "मंडे से फ्राइडे, ")
                + times
                + say(". Saturday until ", "। शनिवार को ", "। सैटरडे को ")
                + clock(REGISTRATION[k][5][1])
                + say("", " तक", " तक")
            )
        return (
            name
            + schedule
            + say(
                ". Which day will you arrive?", "। आप किस दिन पहुँचेंगे?", "। किस दिन पहुँचेंगे?"
            )
        )
    day = date.fromisoformat(a["date"])
    weekday = WEEK[day.weekday()] if i else day.strftime("%A")
    if not p["window"]:
        return name + say(
            "No Sunday registration is listed. Check with the hospital before travelling.",
            "रविवार का पंजीकरण सूची में नहीं है। पहले अस्पताल से पूछें।",
            "संडे का रजिस्ट्रेशन लिस्ट में नहीं है। पहले कॉल करें।",
        )
    prefix = (
        name
        + weekday
        + say(" registration, ", " का पंजीकरण, ", " रजिस्ट्रेशन, ")
        + duration(p["window"])
        + ". "
    )
    status = p["status"]
    if status == "hours":
        return prefix + say(
            "What time will you arrive?", "आप कितने बजे पहुँचेंगे?", "कितने बजे पहुँचेंगे?"
        )
    if status == "late":
        return prefix + say(
            "At or past closing. Try an earlier time.",
            "इस समय पंजीकरण बंद हो जाएगा। पहले पहुँचें।",
            "तब तक काउंटर बंद हो जाएगा। पहले आइए।",
        )
    if status == "early":
        return prefix + say(
            "You would arrive before registration opens.",
            "आप पंजीकरण शुरू होने से पहले पहुँचेंगे।",
            "आप रजिस्ट्रेशन शुरू होने से पहले पहुँचेंगे।",
        )
    return prefix + say(
        "Within published hours. Check holidays and queues before leaving.",
        "समय के अंदर है। छुट्टी और कतार की जानकारी पहले ले लें।",
        "आप टाइम पर पहुँचेंगे। छुट्टी और लाइन पहले चेक करें।",
    )
