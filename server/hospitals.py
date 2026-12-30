"""Read-only hospital directory. No connection to the simulated slot ledger."""

import re
from datetime import date, datetime, timedelta

from . import booking_portals as portals
from . import care_tools, intake, lucknow, lucknow_voice, nearby, regional, time_check
from .db import IST
from .hospital_data import (
    CLOSURES,
    COUNTER_ONLY,
    EXTRA_SHIFT,
    FACILITIES,
    GOA_TOKENS,
    SUMMER,
    WEEKLY,
)
from .scheduling import select_index

CITIES = {
    lucknow.CITY: lucknow.CITY_WORD,
    "Rishikesh": r"\b(?:rishi ?kesh|hrishikesh)\b|ऋषिकेश|रिशिकेश|रिषिकेश|ऋषि केश",
    "Bilaspur (HP)": r"\bbilas ?pur\b|बिलासपुर|बिलास पुर",
    "Chandigarh": r"\bchandi ?garh?\b|(?:चंडी|चण्डी) ?गढ़?",
    "Deoghar": r"\b(?:deo|dev) ?ghar\b|देवघर|देओघर|देव घर",
    "Mangalagiri": r"\bmangala? ?giri\b|मंगला? ?गिर[िी]",
    "Shillong": r"\bshil+ong\b|शिल(?:्ल)?[ाॉोौ]ंग",
    "Tezpur": r"\bte[zs] ?pur\b|तेज़?पुर|तेज पुर",
    "Dhargal (Goa)": r"\b(?:goa|dhargal|pernem)\b|गोवा|धारगल|पेडणे",
    "Kolkata": r"\b(?:kolk[ao]ta|calcutta)\b|कोलकाता|कलकत्ता",
    "New Delhi": r"\b(?:delhi|dilli|dehli)\b|दिल्ली|देहली|दिली",
    "Jaipur": r"\bjai ?pur\b|जयपुर|जय पुर",
    "Chennai": r"\b(?:chennai|madras)\b|चेन्नई|चेन्नै|चैन्नई",
    "Coimbatore": r"\b(?:coimbatore|kovai)\b|कोयम्बटूर|कोयंबटूर|कोयंबतूर",
    "Madurai": r"\bmadurai\b|मदुरै|मदुरई|मदुराई",
}
CARE = {
    "Mental health": r"mental health|psychiatr|मानसिक स्वास्थ्य|मेंटल हेल्थ",
    "Ayurveda": r"ayurved|आयुर्वेद|आयुर्वेदिक",
    "Eye care": r"\b(?:eye[s]?|i(?= hospital)|ophthalmology|aankh\w*|ankh\w*)\b|आ[ंँ]?ख|नेत्र|आई (?:केयर|हॉस्पिटल|अस्पताल|क्लिनिक|सेंटर|सेन्टर)",
    "Dental care": r"\b(?:dental|teeth|tooth|dentist|daant\w*|dant\w*)\b|द[ा]?[ंँ]त|डेंटल|डेन्टल",
    "Multispeciality": r"multi ?special|मल्टी ?स्पेश",
}
BRANCH = {
    "gnec": r"\bgnec\b|guru ?nan[au]k|गुरु ?नानक|गुरू ?नानक",
    "maids": r"\bmaids\b|maul?ana a[sz]a[d]?|maulana|मौलाना|मौला ना आजाद|मेड्स|मेडस|एम ए आई डी एस",
    "chandigarh": r"\bg ?m ?c ?h\b|जी ?एम ?सी ?एच",
    "shillong": r"\b(?:neigrihms|neigrims)\b|नीग्रिम्स|नेग्रिम्स",
    "tezpur": r"\b(?:lgbrimh|lgb regional|lokopriya gopinath)\b|एल जी बी|लोकप्रिय गोपीनाथ",
    "goa": r"\b(?:aiia|all india institute of ayurveda)\b|अखिल भारतीय आयुर्वेद संस्थान",
    "sskm": r"\b(?:s ?s ?k ?m|ipgme ?r|ipgmer)\b|एस ?एस ?के ?एम",
    "malviya": r"mal[av]+[iy]+a|malviya|calgiri|मालवीय|मालविय|मालवीया",
    "vaishali": r"vaishali|वैशाली|amrapali|आम्रपाली",
    "manipal": r"manipal|vidh?yadhar|मणिपाल|मनिपाल|विद्याधर",
}
CHAINS = {
    "AIIMS": r"\b(?:aiims|aims|a i i m s|all india institute of medical sciences)\b|एम्स|ऐम्स|एमस\b",
    "Centre for Sight": r"cent(?:er|re) for (?:sight|site)|सेंटर (?:फॉर|फ़ॉर|फोर) साइट",
    "Aravind": r"aravind|arvind|अरविंद|अरविन्द|अरविंड",
}
HOSPITAL = r"hospital|अस्पताल|हॉस्पिटल|हास्पिटल|aspata+l|asptal|opd\b|\bo p d\b|ओ ?पी ?डी|पंजीकरण|रजिस्ट्रेशन|registration"
UNSUPPORTED = r"\b(?:udaipur|bombay|mumbai|pune|patna|agra|bengaluru|bangalore|hyderabad|jodhpur|noida|gurgaon|gurugram|kota|indore|surat|ahmedabad|chhattisgarh|chattisgarh|bhopal|apollo|fortis|sms)\b|उदयपुर|मुंबई|मुम्बई|पुणे|पटना|बेंगलुरु|जोधपुर|अपोलो|फोर्टिस|छत्तीसगढ़"
WEEK = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]


def matches(options, phrase):
    return [k for k, pattern in options.items() if re.search(pattern, phrase)]


def minutes(t):
    return 60 * int(t[:2]) + int(t[-2:])


def windows(key, day):
    """Published intervals on one local calendar day, in start order."""
    if (day.month, day.day) in CLOSURES.get(key, ()):
        return []
    first = WEEKLY[key][day.weekday()]
    if not first:
        return []
    if key in SUMMER and (5, 15) <= (day.month, day.day) <= (7, 14):
        return [SUMMER[key]]
    return (
        [first, EXTRA_SHIFT[key]]
        if key in EXTRA_SHIFT and day.weekday() < 5
        else [first]
    )


def plan(key, day, arrival):
    """Check one arrival. Never infer weekdays, holidays, tickets or availability."""
    if FACILITIES.get(key, {}).get("untilLast"):
        return {"status": "until_last", "start": FACILITIES[key]["untilLast"]}
    if key in COUNTER_ONLY:
        return {"status": "confirm_day", "window": COUNTER_ONLY[key]}
    if key not in WEEKLY:
        return {"status": "unknown"}
    if not day:
        return {"status": "weekly"}
    d = date.fromisoformat(day)
    shifts = windows(key, d)
    result = {"status": "unlisted", "window": None}
    if (d.month, d.day) in CLOSURES.get(key, ()):
        result["status"] = "holiday"
    if shifts:
        result.update(status="hours", window=shifts[0], windows=shifts)
        if not arrival:
            return result
        at = minutes(arrival)
        for n, w in enumerate(shifts):
            start, end = map(minutes, w)
            if at < start:
                result.update(status="early", window=w, minutes=start - at)
                if n:
                    result.update(nextDate=day, nextWindow=w)
                return result
            if at < end:
                result.update(status="within", window=w, minutes=end - at)
                if key == "goa" and d.weekday() < 5 and at >= minutes(GOA_TOKENS[n][1]):
                    result.update(status="token_cutoff", tokenClose=GOA_TOKENS[n][1])
                    if n + 1 < len(shifts):
                        result.update(nextDate=day, nextWindow=shifts[n + 1])
                        return result
                    break
                return result
        else:
            result.update(
                status="late", window=shifts[-1], minutes=at - minutes(shifts[-1][1])
            )
    for i in range(1, 9):
        next_day = d + timedelta(days=i)
        if next_day.year > 9998:
            break
        if periods := windows(key, next_day):
            result.update(nextDate=next_day.isoformat(), nextWindow=periods[0])
            break
    return result


def project(answer):
    # Attach facts only from this deployment, never from a transcript or browser.
    return {
        **answer,
        "today": datetime.now(IST).date().isoformat(),
        "portal": portals.ROUTES.get(answer["ids"][0])
        if len(answer["ids"]) == 1
        else None,
        "catalog": [
            dict(
                row,
                id=k,
                week=WEEKLY.get(k),
                summer=SUMMER.get(k),
                extra=EXTRA_SHIFT.get(k),
                counter=COUNTER_ONLY.get(k),
                tokens=GOA_TOKENS if k == "goa" else None,
            )
            for k, row in FACILITIES.items()
        ],
    }


def run(prior, old, body):
    if body.action not in ("send", "begin", "hospital"):
        return
    begin = body.action == "begin"
    if begin and body.text != "hospitals":
        return
    form = body.action == "hospital"
    s = intake.norm(lucknow.hearing_variants(body.text))
    label = lucknow.CITY_LABELS.get(s) if body.action == "send" else None
    # Only the entire city + facility label can disambiguate names like
    # "Human Care Hospital". Any additional request still goes to safety.
    reason = intake.safety(s) if not form else None
    if reason and (not label or reason == "emergency"):
        return
    previous = old.get("kind") == "hospitals" and not begin
    cities, names, cares, chains = [
        matches(group, s) for group in (CITIES, BRANCH, CARE, CHAINS)
    ]
    context = old if previous else {}
    local = lucknow.active(s, cities, context, cares)
    if not local:
        area_matches = regional.names(s)
        brands = matches(regional.BRANDS, s)
        if brands:
            chains.extend(brands)
            # A chain qualifier resolves the overlapping Vaishali Nagar branches.
            if "Dr Agarwals" in brands and "vaishali" in names:
                names.remove("vaishali")
                area_matches.append("jai-gandhi")
        if area_matches:
            names = list(dict.fromkeys(names + area_matches))
        if cities or names or (previous and old.get("city")):
            if not names and re.search(lucknow.EYE_WORD, s) and "Eye care" not in cares:
                cares.append("Eye care")
            if not names:
                cares.extend(matches(lucknow.EXTRA_CARE, s))

    if local:
        if re.search(lucknow.EYE_WORD, s) and lucknow.EYE not in cares:
            cares.append(lucknow.EYE)
        cares.extend(matches(lucknow.EXTRA_CARE, s))
    geo = (
        nearby.request(
            s,
            context,
            [*cares, *matches(lucknow.EXTRA_CARE, s)],
            names or chains or lucknow.locality(s) or lucknow.brands(s),
        )
        if body.action == "send"
        else None
    )
    request = bool(portals.REQUEST.search(s) or portals.PORTAL.search(s))
    explicit = bool(
        local
        or geo
        or portals.PORTAL.search(s)
        or (
            request
            and (
                cities
                or re.search(UNSUPPORTED, s)
                or re.search(
                    r"\b(?:real|official|online)\b|ऑनलाइन|असली|सरकारी वेबसाइट", s
                )
            )
        )
        or names
        or chains
        or re.search(HOSPITAL, s)
        or (cities and (cares or re.search(r"clinic|क्लिनिक", s)))
    )
    if not (begin or form or explicit or previous):
        return
    lang = body.mode
    if lang == "auto":
        lang = intake.language(s)
        if re.search(
            r"आई ?टेस्ट|आई ?चेक|आइ ?टेस्ट|हॉस्पिटल|सैटरडे|सेटरडे|संडे|डेंटल|रजिस्ट्रेशन", s
        ) or (
            local
            and re.search(
                r"\b(?:sa?are|sabhi|dikhao|krdo|kardo|sarka?ari|karwana|kaunsa|konsa|btao|aur)\b",
                s,
            )
        ):
            lang = "mix"
        elif (
            previous
            and (not explicit or (local and not cities))
            and len(s.split()) <= 3
            and lang == "en"
        ):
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
        if (
            stage in ("detail", "address")
            and len(a["ids"]) == 1
            and not form
            and not begin
            and nearby.ROUTE.search(s)
            and not nearby.SKIP.search(s)
        ):
            a["tool"] = "map"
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
        key = getattr(body, "facility_id", "")
        if key:
            if key not in FACILITIES:
                return finish("missing")
            a.update(
                ids=[key], city=FACILITIES[key]["city"], care=FACILITIES[key]["care"]
            )
            return finish("detail")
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

    if geo:
        a.update(geo)
        if cities:
            a["city"] = cities[0]
        if body.mode == "auto" and re.search(
            r"\b(?:mere|mujhe|dikhao|batao|paas|raasta|rasta|karo|aaspaas)\b", s
        ):
            lang = "mix"
        return finish("near_me")
    if (
        previous
        and old.get("stage") == "choose"
        and len(old.get("ids", [])) > 3
        and re.fullmatch(lucknow.MORE, s)
    ):
        a.update(old)
        # Keep every result available on screen. The first three are spoken.
        a["ids"] = old["ids"][3:] + old["ids"][:3]
        return finish("choose")
    if previous and (follow := care_tools.followup(s, old)):
        tool, selected = follow
        a.update(
            ids=selected, tool=tool, city=old.get("city", ""), care=old.get("care", "")
        )
        if len(selected) == 1:
            a.update(
                city=FACILITIES[selected[0]]["city"],
                care=FACILITIES[selected[0]]["care"],
            )
            return finish("detail")
        if old.get("city") == lucknow.CITY:
            a.update(guide=old.get("guide", "list"))
            return finish("localities")
        return finish("choose")
    if label:
        a.update(ids=[label], city=lucknow.CITY, care=FACILITIES[label]["care"])
        return finish("detail")
    check_city = re.sub(lucknow.BRANDS["apollomedics"], "", s) if local else s
    if re.search(UNSUPPORTED, check_city):
        return finish("missing")
    # The directory never touches the practice calendar. Opening a hospital
    # site requires a separate explicit command for the same selected branch.
    manage_text = (
        re.sub(r"\bcheck my (?=(?:eyes?|eyesight|vision|glasses)\b)", "check ", s)
        if local
        else s
    )
    if portals.MANAGE.search(manage_text):
        return finish("readonly")
    offered = previous and old.get("stage") == "portal" and len(old.get("ids", [])) == 1
    if offered and portals.OPEN.fullmatch(s) and body.task_id and body.version:
        k = old["ids"][0]
        if k in portals.ROUTES:
            a.update(ids=[k], city=FACILITIES[k]["city"], care=FACILITIES[k]["care"])
            return finish("handoff")
    if portals.DECLINE.search(s):
        if offered:
            a.update(ids=old["ids"], city=old["city"], care=old["care"])
            return finish("declined")
        if request:
            return finish("readonly")
    choosing = (
        previous
        and old.get("booking")
        and old.get("stage") in ("browse", "choose", "clarify")
    )
    if request or choosing:
        a["booking"] = True
    if any(len(g) > 1 for g in (cities, names, cares, chains)):
        return finish("clarify")
    if local and not names and (not chains or chains == ["Centre for Sight"]):
        return finish(
            lucknow.select(
                s,
                a,
                context,
                cares,
                select_index(s) if previous else None,
                request or choosing,
                portals.ROUTES,
            )
        )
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
    if (
        previous
        and old.get("chain")
        and (not old.get("ids") or old.get("stage") == "choose")
        and cities
        and not (names or chains)
    ):
        chains = [old["chain"]]
    if chains:
        a["chain"] = chains[0]
    choice = select_index(s) if previous else None
    if previous and old.get("stage") == "choose" and choice is None:
        selection = re.sub(
            r"\s+(?:hospital|aspataal|अस्पताल|हॉस्पिटल)(?:\s+(?:please|dikhao|दिखाओ|बताओ))?$",
            "",
            s,
        )
        choice = select_index(selection)
    prev_ids = old.get("ids", []) if previous else []
    focused = previous and not any((cities, names, chains, cares))
    if (
        choice is not None
        and len(prev_ids) == 1
        and not re.search(r"option|विकल्प|ऑप्शन", s)
    ):
        choice = None
    if names or cities or chains:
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
            and (not care or r["care"] == care or care in r.get("services", ()))
            and (not names or k in names)
            and (not chains or r["name"].startswith(chains[0]))
        ]
        if (
            city
            and care == "Eye care"
            and not names
            and re.search(r"test|check|refraction|exam|chashm|जाँच|जांच|टेस्ट|चेक|चश्म", s)
        ):
            confirmed = [k for k in ids if FACILITIES[k].get("exam")]
            if confirmed:
                ids = confirmed
                a["guide"] = "exam"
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
    if len(ids) <= 3 or a.get("city") or len({FACILITIES[k]["city"] for k in ids}) == 1:
        a["ids"] = ids
    s = re.sub(r"\b(?:shanivaar|sanivar|saturday)\b|सैटरडे|सैटरडै|सेटरडे", "saturday", s)
    for word, weekday in zip(
        ("मंडे", "ट्यूज़डे|ट्यूजडे", "वेडनेसडे|वेंसडे", "थर्सडे", "फ्राइडे", "सैटरडे", "संडे"),
        intake.DAYS,
        strict=True,
    ):
        s = re.sub(word, weekday[0], s)
    if a.get("booking"):
        if not a["ids"]:
            return finish("browse")
        if len(ids) > 1:
            return finish("choose")
        return finish("portal" if ids[0] in portals.ROUTES else "onsite")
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
        clock = re.sub(r"(?:sector|सेक्टर) (?:32|22a?|thirty two|बत्तीस|बाईस ए)", "", s)
        clock = re.sub(r"\bi am\b", "i", clock)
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
            part = (
                "सुबह" if h < 12 else "दोपहर" if h < 16 else "शाम" if h < 20 else "रात"
            )
            return f"{part} {h % 12 or 12}:{m:02} बजे"
        return f"{h % 12 or 12}:{m:02} {'AM' if h < 12 else 'PM'}"

    def duration(w):
        return clock(w[0]) + say(" to ", " से ", " से ") + clock(w[1])

    stage = a["stage"]
    if stage == "near_me":
        return care_tools.PROMPTS["near_option" if a.get("follow") else "near_me"][i]
    if a.get("tool"):
        return care_tools.describe(a, i, portals.ROUTES)
    if stage in ("portal", "onsite"):
        return portals.guidance(a["ids"][0], i)
    if stage == "handoff":
        return say(
            "Use the official link to finish. No appointment has been made.",
            "आधिकारिक लिंक पर आगे बढ़ें। बुकिंग नहीं हुई है।",
            "ऑफिशियल लिंक पर आगे बढ़ें। कोई स्लॉट बुक नहीं हुआ है।",
        )
    if stage == "declined":
        return say(
            "The portal is still closed. Nothing was booked.",
            "पोर्टल नहीं खोला। बुकिंग नहीं हुई।",
            "पोर्टल ओपन नहीं हुआ। बुकिंग नहीं हुई।",
        )
    if stage == "localities" or (
        stage in ("detail", "phone", "address") and a["ids"][0].startswith("lko-")
    ):
        return lucknow_voice.describe(a, i)
    if stage == "browse":
        if a.get("chain") == "AIIMS":
            return say(
                "Which AIIMS? Delhi, Rishikesh, Bilaspur in Himachal, Deoghar or Mangalagiri?",
                "कौन सा एम्स? दिल्ली, ऋषिकेश, हिमाचल में बिलासपुर, देवघर या मंगलगिरि?",
                "किस सिटी में एम्स? दिल्ली, ऋषिकेश, हिमाचल में बिलासपुर, देवघर या मंगलगिरि?",
            )
        return say(
            "Which city or hospital? For example, Chandigarh or AIIMS Rishikesh.",
            "शहर या अस्पताल का नाम बताइए। जैसे चंडीगढ़ या एम्स ऋषिकेश।",
            "सिटी या हॉस्पिटल बताइए। जैसे चंडीगढ़ या एम्स ऋषिकेश।",
        )
    if stage == "readonly":
        return say(
            "Contact the hospital to manage a real appointment. Nothing was changed.",
            "अपॉइंटमेंट के लिए अस्पताल से संपर्क करें। कोई बदलाव नहीं हुआ।",
            "अपॉइंटमेंट मैनेज करने के लिए हॉस्पिटल से संपर्क करें। कोई चेंज नहीं हुआ।",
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
    if stage == "choose" and any(k in regional.BRANCHES for k in a["ids"]):
        options = a["ids"][:3]
        prompt = regional.MORE if len(a["ids"]) > 3 else regional.FIRST
        return "\n".join([*(label(k) for k in options), prompt[i]])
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
    if k in regional.BRANCHES:
        return regional.hours_reply(a, i, clock, duration, WEEK, WEEKLY)
    if p["status"] == "confirm_day":
        return (
            name
            + say("General registration, ", "सामान्य पंजीकरण, ", "जनरल रजिस्ट्रेशन, ")
            + duration(p["window"])
            + say(
                ". Confirm the department day before travelling.",
                "। जाने से पहले विभाग का दिन पूछ लें।",
                "। पहले डिपार्टमेंट का दिन कन्फर्म करें।",
            )
        )
    if p["status"] == "unknown":
        return name + say(
            "I could not verify OPD registration hours. Please call the hospital before travelling.",
            "पंजीकरण का समय सत्यापित नहीं है। जाने से पहले अस्पताल को फ़ोन करें।",
            "ओपीडी रजिस्ट्रेशन टाइम वेरिफाइड नहीं है। पहले हॉस्पिटल को कॉल करें।",
        )
    if a.get("pending"):
        return say("Do you mean AM or PM?", "सुबह या दोपहर के बाद?", "ए एम या पी एम?")
    if k in ("bilaspur", "mangalagiri", "deoghar"):
        name += say("General OPD. ", "सामान्य ओपीडी। ", "जनरल ओपीडी। ")
    if not a["date"]:
        week = WEEKLY[k]
        same = week[5] == week[0] and k not in EXTRA_SHIFT
        days = (
            say("Monday to Saturday, ", "सोमवार से शनिवार, ", "मंडे से सैटरडे, ")
            if same
            else say("Monday to Friday, ", "सोमवार से शुक्रवार, ", "मंडे से फ्राइडे, ")
        )
        schedule = days + duration(week[0])
        if k in EXTRA_SHIFT:
            schedule += say(" and ", " और ", " और ") + duration(EXTRA_SHIFT[k])
        if not same:
            schedule += say(". Saturday, ", "। शनिवार, ", "। सैटरडे, ") + duration(
                week[5]
            )
        if k in SUMMER:
            schedule += say(
                ". From 15 May through 14 July, ",
                "। पंद्रह मई से चौदह जुलाई तक, ",
                "। पंद्रह मई से चौदह जुलाई तक, ",
            ) + duration(SUMMER[k])
        if k == "goa":
            schedule += say(
                ". Weekday tokens close at noon and four PM. Confirm Saturday tokens by phone",
                "। सोमवार से शुक्रवार टोकन दोपहर बारह और शाम चार बजे बंद होते हैं। शनिवार के टोकन फ़ोन पर पूछें",
                "। वीकडे टोकन दोपहर बारह और शाम चार बजे बंद होते हैं। सैटरडे के टोकन कॉल करके पूछें",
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
    if p["status"] == "holiday":
        return name + say(
            "The OPD is closed for a national holiday. Please choose another date.",
            "राष्ट्रीय अवकाश पर ओपीडी बंद है। दूसरी तारीख़ बताइए।",
            "नेशनल हॉलिडे पर ओपीडी बंद है। दूसरी डेट बताइए।",
        )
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
        + (
            say(" and ", " और ", " और ") + duration(p["windows"][1])
            if p["status"] == "hours" and len(p.get("windows", [])) > 1
            else ""
        )
        + ". "
    )
    status = p["status"]
    if status == "hours":
        return prefix + say(
            "What time will you arrive?", "आप कितने बजे पहुँचेंगे?", "कितने बजे पहुँचेंगे?"
        )
    if status == "token_cutoff":
        return prefix + say(
            "Token distribution has ended for this shift. Call the hospital before travelling.",
            "इस पाली के टोकन बंद हो गए हैं। जाने से पहले अस्पताल को फ़ोन करें।",
            "इस शिफ्ट के टोकन बंद हो गए हैं। पहले हॉस्पिटल को कॉल करें।",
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
