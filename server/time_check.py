"""Read back a specific saved visit. No scheduling functions are called when evaluating a reply."""

import re
from datetime import datetime

from . import calendar_service as cal
from .answers import MONTHS
from .intake import HMONTHS, extract_date, language, norm, numbers, safety, service
from .intake import MONTHS as EN_MONTHS


def parse(text, today, pending=None):
    """Return a time and optional date, a meridiem question or a request to repeat."""
    s = norm(text)
    s = re.sub(r"^(.{2,90}) \1$", r"\1", s)
    s = s.replace("quarter after ", "quarter past ")
    if not s or re.search(
        r"\b(?:or|and|maybe|instead|before|after|earlier|later|not|change|cancel|book|move|reschedule|ya|nahi|badal)\b|या तो| या |नहीं|बदल|रद्द|शायद|पहले|बाद",
        s,
    ):
        return {}
    day = extract_date(s, today)
    if day == "invalid":
        return {}
    s = re.sub(r"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(?:/\d{4})?\b", " ", s)
    months = "|".join(EN_MONTHS + HMONTHS)
    s = re.sub(
        rf"(?:\d{{1,2}}(?:st|nd|rd|th)? (?:{months})|(?:{months}) \d{{1,2}})(?: \d{{4}})?",
        " ",
        s,
    )
    s = re.sub(r"ए ?एम|ए ?म |(?<![a-z])a m\b", " am ", s)
    s = re.sub(r"पी ?एम|(?<![a-z])p m\b", " pm ", s)
    # Local pronunciation variants from the speech model. A quarter-to expression
    # must still include its hour. Never substitute the expected booking time.
    s = re.sub(r"सुभा|सुबा|सबा(?= दस)", "सुबह", s)
    # A short final syllable in दोपहर and a joined सवा can both be
    # clipped by a microphone. Only repair a complete quarter-past phrase
    # with an explicit daypart, hour and बजे, without consulting the visit.
    s = re.sub(r"(?<!\S)[दड][ॉो]पर(?= (?:स्वा|सवा) )", "दोपहर", s)
    s = re.sub(
        r"(?<!\S)(सुबह|दोपहर|शाम) (?:स्वा|सवा) (बाराह|\S+) ?बजे(?= |$)",
        lambda m: f"{m[1]} सवा {'बारह' if m[2] == 'बाराह' else m[2]} बजे",
        s,
    )
    if re.search(r"(?<!\S)स्वा(?= |$)", s):
        return {}
    s = re.sub(
        r"(?<!\S)(?:पने|पुने|पोने|पाने|पौने) (?:ग्यार|गारा|गयारा|ग्यारा|ग्यारह)(?= |$)",
        "पौने ग्यारह",
        s,
    )
    s = re.sub(r"(?<=दस )बचकर", "बजकर", s)
    s = s.replace("i am ", "i ")
    am = re.search(r"(?<![a-z])am\b|morning|subah|savere|सुबह|सवेरे|midnight|आधी रात", s)
    pm = re.search(
        r"(?<![a-z])pm\b|afternoon|evening|noon|midday|dopahar|dopaher|shaam|दोपहर|शाम",
        s,
    )
    night = re.search(r"at night|tonight|\braat\b|रात", s)
    if am and pm:
        return {}
    meridiem = "am" if am else "pm" if pm else None
    s = re.sub(r"(?<=\d)(?=[ap]m\b|बजे)", " ", s)
    s = re.sub(r"\b(?:gyaara|gyara|gyaarah|gyarah)\b|ग्यारह|ग्यारां|ग्यारा", "11", s)
    s = re.sub(r"\b(?:paintalis|paintaalis|paitalis)\b|पैंतालिस|पैतालीस|पेंतालीस", "45", s)
    s = re.sub(r"\bdo(?= |$)", "2", s)
    n = numbers(s)
    n = re.sub(r"(?<=\d) (?:बजकर|बज कर|बजे|bajkar|baje|baj kar) (?=\d)", " ", n)
    n = re.sub(r"(?<!\d)(\d{1,2}) (?:oh|0) ([1-9])\b", r"\1:0\2", n)
    n = re.sub(r"\b(20|30|40|50) ([1-9])\b", lambda m: str(int(m[1]) + int(m[2])), n)
    frac = [
        i
        for i, pat in enumerate(
            (
                r"quarter (?:past|after)|sawa|sava|सवा",
                r"half past|सा[ढढ़]+े|साढ़े|saadhe|sadhe|saade",
                r"quarter (?:to|till)|paune|paunay|pone|पौने|पौना|पोने",
            )
        )
        if re.search(pat, n)
    ]
    if len(frac) > 1:
        return {}
    if re.search(r"बजकर|बज कर|bajkar|baj kar|पूइंटमें", n):
        return {}
    matches = list(re.finditer(r"\d+(?::\d+)?", n))
    if len(matches) > 2 or re.search(r"\d\s*[-/]\s*\d|\d: *[^\d]", n):
        return {}
    if not matches:
        if pending and (meridiem or night):
            h, m = pending["hour"], pending["minute"]
            if day and pending.get("date") and day != pending["date"]:
                return {}
            day = day or pending.get("date")
        elif re.search(r"\bnoon\b|midday|midnight|आधी रात", s):
            h, m = 12, 0
        else:
            return {}
    else:
        token = matches[0][0]
        if token.count(":") > 1 or len(token) > 5:
            return {}
        if len(matches) == 2:
            if (
                ":" in token
                or ":" in matches[1][0]
                or n[matches[0].end() : matches[1].start()].strip()
                or len(matches[1][0]) != 2
            ):
                return {}
            token += ":" + matches[1][0]
        if ":" not in token and len(token) in (3, 4):
            token = token[:-2] + ":" + token[-2:]
        parts = token.split(":")
        if len(parts[0]) > 2 or (len(parts) == 2 and len(parts[1]) != 2):
            return {}
        h, m = int(parts[0]), int(parts[1]) if len(parts) == 2 else 0
        if h > 23 or m > 59 or (meridiem and not 1 <= h <= 12):
            return {}
        if frac:
            if len(parts) > 1 or not 1 <= h <= 12:
                return {}
            if frac[0] == 2:
                h = (h - 1) or 12
            m = (15, 30, 45)[frac[0]]
        # A fully spoken quarter has only one possible occurrence during clinic hours.
        # An unqualified number never borrows AM/PM from the expected answer.
        if 1 <= h <= 12 and not meridiem and not night:
            if frac:
                possible = [
                    v for v in (h % 12, 12 + h % 12) if 420 <= 60 * v + m <= 1140
                ]
                if len(possible) == 1:
                    return {"time": f"{possible[0]:02}:{m:02}", "date": day}
            return {"hour": h, "minute": m, "date": day}
    if night and 1 <= h <= 12:
        # Night cannot be resolved as a morning clinic slot, even with a quarter-hour phrase.
        actual = "am" if h == 12 or h < 6 else "pm"
        if meridiem and actual != meridiem:
            return {}
        meridiem = actual
    if meridiem:
        h = h % 12 + (12 if meridiem == "pm" else 0)
    return {"time": f"{h:02}:{m:02}", "date": day}


def pending_write(c, db, uid, visit):
    if c.execute(
        "SELECT 1 FROM swap_requests WHERE owner=%s AND replacement=%s AND state IN ('review','pending')",
        (uid, visit),
    ).fetchone():
        return True
    return any(
        (db.unpack(x["receipt"]).get("slot") or {}).get("id") == str(visit)
        for x in c.execute(
            "SELECT receipt FROM appointment_changes WHERE owner=%s AND verified IS NULL",
            (uid,),
        )
    )


def target(c, db, uid, a):
    """Only the verified replacement can be checked. A superseded prompt cannot target its successor."""
    trip = None
    if a.get("stage") == "saved" and a.get("slot"):
        v = a["slot"]
        if a.get("trip"):
            trip = {**a["trip"], "margin": a["margin"]}
    elif a.get("stage") == "verified" and a.get("kind") == "swap":
        v = next(
            (
                v
                for v in cal.future(c, db, uid)
                if v["starts"] == a["starts"]
                and all(
                    v[k] == a["old"][k]
                    for k in ("clinician", "service", "duration", "room")
                )
            ),
            None,
        )
        if v and a.get("travel"):
            trip = {**a["travel"], "margin": a.get("margin")}
    elif a.get("kind") == "time" and a["stage"] == "current":
        v = a["visit"]
    else:
        return
    if not v:
        return
    row = c.execute(
        "SELECT * FROM visits WHERE owner=%s AND id=%s AND state='confirmed' AND starts>%s FOR UPDATE",
        (uid, v["id"], cal.now()),
    ).fetchone()
    if not row or cal.view(db, row)["starts"] != v["starts"]:
        return
    return c.execute(
        """INSERT INTO time_checks(owner,visit,revision,starts,trip)
    VALUES(%s,%s,%s,%s,%s) ON CONFLICT(owner,visit,revision,starts) DO UPDATE SET trip=COALESCE(time_checks.trip,excluded.trip)
    RETURNING *""",
        (
            uid,
            row["id"],
            row["revision"],
            row["starts"],
            db.pack(trip) if trip else None,
        ),
    ).fetchone()


def public(row):
    return {
        "id": str(row["id"]),
        "status": row["status"],
        "errors": row["errors"],
        "attempts": row["attempts"],
    }


def history(c, db, uid):
    rows = c.execute(
        """SELECT t.*,r.resolved FROM time_checks t JOIN visits v ON t.visit=v.id AND v.owner=t.owner
    LEFT JOIN review_cases r ON r.id=t.staff_case AND r.owner=t.owner
    WHERE t.owner=%s AND t.starts=v.starts AND t.revision=v.revision AND v.state='confirmed'""",
        (uid,),
    )
    return {
        str(r["visit"]): {
            "status": "resolved" if r["resolved"] else r["status"],
            "trip": db.unpack(r["trip"]) if r["trip"] else None,
        }
        for r in rows
    }


def record(c, db, uid, row, body, intent):
    if (
        not row
        or body.check_id != row["id"]
        or body.attempt != row["attempts"]
        or row["status"] in ("matched", "review")
    ):
        return
    pending = db.unpack(row["pending"]) if row["pending"] else None
    result = parse(body.text, cal.now().date(), pending)
    stamp = row["starts"].astimezone(cal.IST)
    errors = row["errors"]
    case = None
    if "time" not in result:
        status = "period" if "hour" in result else "clarify"
    elif result["time"] == stamp.strftime("%H:%M") and result.get("date") in (
        None,
        stamp.date().isoformat(),
    ):
        status = "matched"
    else:
        errors += 1
        status = "correct" if errors == 1 else "review"
    if status == "review":
        info = {
            "intent": intent,
            "confirmed_at": stamp.isoformat(),
            "visit": str(row["visit"]),
            "revision": row["revision"],
        }
        # The visit lock and attempt guard prevent duplicate cases for this check.
        case = c.execute(
            """INSERT INTO review_cases(id,owner,reason,last_task)
        VALUES(gen_random_uuid(),%s,'repeat_time',%s) RETURNING id""",
            (uid, db.pack(info)),
        ).fetchone()["id"]
    c.execute(
        """UPDATE time_checks SET status=%s,errors=%s,attempts=attempts+1,pending=%s,staff_case=%s
    WHERE id=%s AND owner=%s""",
        (
            status,
            errors,
            db.pack(result) if status == "period" else None,
            case,
            row["id"],
            uid,
        ),
    )
    db.audit(c, db.tag("actor", str(uid)), "time_" + status)
    return status


def start(c, db, uid, prior, old, body):
    from .scheduling import select_index

    if body.action != "send" or safety(body.text):
        return
    text = norm(body.text)
    ongoing = old.get("kind") == "time" and old.get("stage") == "pick"
    explicit = re.search(
        r"verify|check|repeat|जाँच|जांच|चेक|दोहरा|वेरिफ|jaanch|dobara|पुष्टि|कन्फर्म|confirm",
        text,
    ) and re.search(r"\btime\b|समय|टाइम|samay|waqt", text)
    if re.search(r"check[ -]?in|opening|closing|bus|travel|खुलने|बंद होने|बस का", text):
        return
    if not explicit and not ongoing:
        return
    if re.search(r"cancel|shift|reschedule|book (?:a|my)|बुक|रद्द|नया समय|बदल", text):
        return
    cal.settings(c)
    lang = (
        body.mode
        if body.mode != "auto"
        else prior["lang"]
        if ongoing
        else language(text)
    )
    entries = [
        v for v in cal.future(c, db, uid) if not pending_write(c, db, uid, v["id"])
    ]
    if ongoing:
        entries = [v for v in old["items"] if v in entries]
        n = select_index(text)
        if n is not None:
            # Never select the next item by position after an outside edit.
            entries = (
                [old["items"][n]]
                if n < len(old["items"]) and old["items"][n] in entries
                else []
            )
    requested = "dental" if re.search(r"dental|दाँत|दांत|डेंटल", text) else service(text)
    if requested and requested != "eye":
        entries = [v for v in entries if v["service"] == requested]
    fields = {"intent": "check"}
    if len(entries) == 1:
        answer = {"kind": "time", "stage": "current", "visit": entries[0]}
        fields["service"] = entries[0]["service"]
    elif entries:
        answer = {"kind": "time", "stage": "pick", "items": entries}
    else:
        answer = {"kind": "time", "stage": "empty"}
    return {
        "draft": {"fields": fields, "reply": "visit_time", "lang": lang, "misses": 0},
        "answer": answer,
        "events": [["visits", "verified" if entries else "empty"]],
    }, not ongoing


def manual(c, db, uid, a):
    if a["stage"] == "empty":
        return a
    if a["stage"] == "pick":
        current = cal.future(c, db, uid)
        if all(
            v in current and not pending_write(c, db, uid, v["id"]) for v in a["items"]
        ):
            return a
        return {"kind": "time", "stage": "obsolete"}
    v = a["visit"]
    if v not in cal.future(c, db, uid) or pending_write(c, db, uid, v["id"]):
        return {"kind": "time", "stage": "obsolete"}
    return a


def words(state, base):
    a = state["answer"]
    i = ("en", "hi", "mix").index(state["lang"])

    def say(*values):
        return values[i]

    if a["kind"] == "time" and a["stage"] == "pick":
        from .catalog import SERVICES

        options = ", ".join(
            f"{j + 1}. "
            + SERVICES[v["service"]][0][int(i > 0)]
            + " "
            + v["starts"][11:16]
            for j, v in enumerate(a["items"][:6])
        )
        return (
            say(
                "Which visit? Say its number. ",
                "कौन सी मुलाकात? उसका नंबर बोलें। ",
                "कौन सी अपॉइंटमेंट? उसका नंबर बोलें। ",
            )
            + options
        )
    if a["kind"] == "time" and a["stage"] == "empty":
        return say(
            "There is no confirmed upcoming visit to check.",
            "जाँचने के लिए कोई आगामी मुलाकात नहीं मिली।",
            "चेक करने के लिए कोई कन्फर्म अपॉइंटमेंट नहीं मिली।",
        )
    if a["kind"] == "time" and a["stage"] != "current":
        return say(
            "That visit changed or needs review. Check your appointments.",
            "यह मुलाकात बदल गई है या इसकी जाँच बाकी है। अपनी मुलाकातें देखें।",
            "यह अपॉइंटमेंट बदल गई या चेक बाकी है। अपनी बुकिंग देखें।",
        )
    check = state.get("repeat")
    if not check:
        return base
    dt = datetime.fromisoformat(
        a.get("starts") or (a.get("slot") or a.get("visit"))["starts"]
    )
    hr = int(dt.strftime("%I"))
    clock = (
        dt.strftime("%-I:%M %p")
        if not i
        else ("सुबह " if dt.hour < 12 else "दोपहर " if dt.hour < 16 else "शाम ")
        + f"{hr}:{dt.minute:02} बजे"
    )
    day = dt.strftime("%-d %B") if not i else f"{dt.day} {MONTHS[dt.month - 1]}"
    if a["kind"] == "time":
        base = say(
            f"Your appointment is on {day} at {clock}.",
            f"आपकी मुलाकात {day} को {clock} है।",
            f"आपकी अपॉइंटमेंट {day} को {clock} है।",
        )
    status = check["status"]
    if status == "ask":
        return (
            base
            + " "
            + say(
                "What time will you come? Please repeat it with AM or PM.",
                "आप कितने बजे आएँगे? सुबह या दोपहर बताकर समय दोहराएँ।",
                "अपॉइंटमेंट का टाइम ए एम या पी एम के साथ दोहराएँ।",
            )
        )
    if status == "period":
        return say("Was that AM or PM?", "सुबह या दोपहर?", "ए एम या पी एम?")
    if status == "clarify":
        return say(
            "I couldn’t make out one time. Say or type the hour, minutes and AM or PM.",
            "समय साफ़ नहीं हुआ। घंटे, मिनट और सुबह या दोपहर बोलें या लिखें।",
            "टाइम क्लियर नहीं हुआ। ए एम या पी एम के साथ बोलें या टाइप करें।",
        )
    if status == "correct":
        return say(
            f"The clinic has {day} at {clock}. Please repeat the time once more.",
            f"सही समय {day} को {clock} है। एक बार और समय दोहराएँ।",
            f"बुकिंग {day} को {clock} है। एक बार फिर टाइम बोलें।",
        )
    if status == "matched":
        return say(
            f"That’s right. See you on {day} at {clock}.",
            f"सही है। आपकी मुलाकात {day} को {clock} है।",
            f"सही टाइम है। आपकी अपॉइंटमेंट {day} को {clock} है।",
        )
    if status == "resolved":
        return say(
            "Staff reviewed the time. " + base,
            "कर्मचारियों ने समय जाँच लिया है। " + base,
            "स्टाफ़ ने टाइम चेक कर लिया। " + base,
        )
    return say(
        f"Your booking stays at {clock}. I’ve asked staff to help check the time.",
        f"आपकी मुलाकात {clock} ही है। समय की जाँच के लिए कर्मचारियों से मदद माँगी है।",
        f"बुकिंग {clock} ही है। टाइम चेक के लिए स्टाफ़ को बताया है।",
    )
