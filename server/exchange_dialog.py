"""Private matching has two distinct decisions, opt-in and exact-offer approval."""

import re

from . import calendar_service as cal
from . import catalog, scheduling
from . import exchange as ex
from .intake import extract_date, language, norm, numbers, safety, service

SWAP = r"\b(?:swaps?|swapped|swapping|exchange|matching|match my|adla badli|badla badli|adlabadli)\b|अदला[ -]?ब[दड]ली|अदला ?बद[लि]|अदलाबदली|अदला ?बद्ल|आपस में बदल|स्वैप|स्वेप|स्वाप|एक्सचेंज|मैचिंग"
JOIN = r"(?:start (?:matching|looking|search|the search)|find (?:a |me a )?match|join|opt in|look for a match|yes start matching|(?:हाँ |हां |हा )?(?:खोज|तलाश|मैचिंग|मिलान|सर्च)? ?शुरू (?:कीजिए|करें|कर दो|करो|कीजिये)|(?:haan )?(?:start matching|matching shuru|matching start|search start|shuru|start) (?:karo|kar do))"
YES = r"(?:yes(?: please)?(?: confirm)?|confirm(?: it)?|i confirm|go ahead|हाँ|हां|जी हाँ|जी हां|पुष्टि करें|हा[ँं] पुष्टि करें|haan|haan ji|haan confirm(?: kar do)?|confirm kar do|(?:हाँ |हां |हा )?(?:कन्फर्म|कंफर्म|कन्फ़र्म)(?: करें| कर दो| कर्दो| करो)?)"
APPROVE = r"(?:i agree|yes i agree|yes please confirm|(?:yes )?(?:i )?(?:approve|accept|confirm)(?: the| this| my)? (?:swap|exchange|new time|offer)|(?:haan )?swap (?:confirm|accept|approve) (?:kar do|karo)|(?:हाँ |हां |हा )?(?:स्वैप )?(?:कन्फर्म|कंफर्म|कनफर्म|कन्फ़र्म)(?: करें| कर दो| कर्दो| करो)|(?:हाँ |हां )?(?:(?:अ )?मैं सहमत (?:हूँ|हूं)|मुझे (?:यह|ये) समय (?:मंजूर|मंज़ूर|स्वीकार) है|अदला बदली की पुष्टि करें|मुझे मंजूर है|समय स्वीकार है))"
STOP = r"^(?:no(?: |$)|decline|refuse|stop|cancel(?: my| the)? (?:swap|exchange|matching)|opt out|withdraw|never mind|keep (?:it|my|the)|don't|do not|नहीं|नही|मना|मत |रहने|nahi|nahin|rehne|हटा|बंद)|मत बदल|मत कर|वापस ले|रद्द कर|बंद कर|cancel (?:karo|kar do)|नहीं (?:चाहिए|कर|बदल)|mat (?:karo|badal)"
EDIT = r"change window|edit window|change (?:my )?preference|different time|change my time window|दूसरा समय|समय बदलें|बदलना है|window badal"


def timed_approval(text, offered):
    """Only accept a wholly affirmative phrase with a matching, explicit clock.
    Never infer a meridiem or use a general time preference as consent.
    """
    from .time_check import parse

    patterns = [
        r"(?:yes )?i (?:agree to|accept|approve|confirm) (?:the )?(.+?) (?:review|appointment|slot|swap)",
        r"(?:haan |han )?(.+?) (?:wala |wali )?(?:review|appointment|slot) (?:manzoor|manjur|manzur) hai",
        r"(?:हाँ |हां )?(.+?) (?:वाला |वाली )?(?:रिव्यू|अपॉइंटमेंट|समय|स्लॉट) (?:मंज़ूर|मंजूर|स्वीकार) है",
    ]
    for pattern in patterns:
        match = re.fullmatch(pattern, text)
        if not match:
            continue
        # Restrict the entire time segment to clock vocabulary. This also
        # rejects qualifiers, conditional acceptance and multiple instructions.
        phrase = numbers(match[1])
        if not re.fullmatch(
            r"(?:\d{1,2}[: ]\d{2} (?:am|pm|morning|afternoon)|(?:subah|dopahar|सुबह|दोपहर) \d{1,2}[: ]\d{2}(?: बजे| baje)?)",
            phrase,
        ):
            return False
        return parse(phrase, cal.now().date()).get("time") == offered[11:16]
    return False


def requested(text):
    return bool(re.search(SWAP, norm(text)))


class Changed(Exception):
    pass


def window(s, old):
    """Inclusive acceptable start times on the same day, in IST."""
    n = numbers(s)
    if m := re.fullmatch(
        r"window ((?:[01]\d|2[0-3]):[0-5]\d) ((?:[01]\d|2[0-3]):[0-5]\d)", s
    ):
        return m[1], m[2]
    # Interpret explicit spoken ranges before broad periods such as morning.
    # If the range is ambiguous, show the picker instead of widening it.
    parts = r"([01]?\d|2[0-3])(?::([0-5]\d))? *(am|pm)?"
    m = re.search(
        r"(?<![\d:])"
        + parts
        + r" *(?:बजे |baje )?(?:to|and|से|se|और|-) *"
        + parts
        + r"(?![\d:])",
        n,
    )
    if m:
        start, sm, ap, end, em, bp = m.groups()

        def minutes(hour, minute, part):
            h = int(hour)
            if part and h > 12:
                return -1
            if part == "pm" and h < 12:
                h += 12
            elif part == "am" and h == 12:
                h = 0
            return h * 60 + int(minute or 0)

        lo = minutes(start, sm, ap or (bp if int(start) <= int(end) else None))
        hi = minutes(end, em, bp or ap)
        if (
            not ap
            and not bp
            and re.search("दोपहर|शाम|afternoon|dopahar|shaam", s)
            and lo < 420
        ):
            lo += 720
        if not bp and hi < 420 and lo >= 420:
            hi += 720
        if not 420 <= lo <= hi <= 1140:
            return None
        return cal.clock(lo), cal.clock(hi)
    if re.search(r"lunch|midday|early afternoon|दोपहर के शुरू|लंच|लन्च|लंचटाइम", s):
        return "12:00", "12:59"
    if re.search(r"before (?:noon|12)|12 (?:बजे )?(?:से पहले|se pehle)", n):
        return "09:00", "11:59"
    if (
        re.search(
            r"(?:after )?noon\b|(?:दोपहर|दूपहर|dopahar|dopaher|तो पहर) (?:के |में )?12|12 (?:pm|दोपहर)|12 (?:से|se|to) (?:1|13)",
            n,
        )
        and "afternoon" not in n
        and "after noon" not in n
    ):
        return "12:00", "12:59"
    if re.search(r"morning|सुबह|सवेरे|मॉर्निंग|subah|savere", s) or re.search("सबा रिव्यू", s):
        return "09:00", "11:59"
    if re.search(r"afternoon|after noon|after 12|दोपहर|dopahar|dopaher|तो पहर", s):
        return "12:00", "17:00"
    if re.search(r"earlier|पहले|pehle|जल्दी", s):
        return "09:00", cal.clock(max(0, cal.mins(old["starts"][11:16]) - 1))
    if re.search(r"later|बाद में|baad mein", s):
        return cal.clock(cal.mins(old["starts"][11:16]) + 1), "17:00"
    return None


def begin_or_continue(c, db, uid, prior, a, body):
    if body.action not in ("send", "begin") or safety(body.text):
        return None
    s = norm(body.text)
    s = re.sub(r"^(.{2,42}) \1$", r"\1", s)
    explicit = requested(s)
    start = body.action == "begin"
    active = a.get("kind") == "swap"
    # An answer about a displayed exchange can itself contain "slot" or
    # "appointment". Keep ambiguous approvals on the offer for clarification.
    # The other patient's opt-in can turn a saved waiting draft into a
    # live offer. Verify the token against the authoritative row below.
    offer_reply = active and (a.get("stage") == "offered" or bool(body.swap_token))
    responding = bool(
        offer_reply
        and re.search(
            r"\bi (?:accept|approve|agree|confirm)\b|manzoor|manjur|manzur|मंजूर|मंज़ूर|स्वीकार",
            s,
        )
    )
    if (start and s != "swap") or not (explicit or active or (start and s == "swap")):
        return None
    if (
        not start
        and not explicit
        and not responding
        # Do not switch away from an outstanding decision when a clipped
        # response sounds like a booking but has no service or date.
        and not (
            offer_reply
            and body.swap_token
            and scheduling.op(s) == "book"
            and not service(s)
            and not extract_date(s, cal.now().date())
        )
        and (
            scheduling.op(s)
            in ("book", "reschedule", "cancel", "trip", "history", "prep", "directory")
            and not re.search(STOP, s)
            and not re.search(EDIT, s)
            and not (active and re.search(r"earlier|later|पहले|बाद में|pehle", s))
            and not s.startswith(("window ", "confirm ", "yes ", "haan ", "हाँ "))
        )
    ):
        return None
    if active and re.search(r"cancel (?:my )?(?:visit|scan|appointment|review)", s):
        return None
    if (
        active
        and not explicit
        and a.get("stage") in ("closed", "expired", "absent", "blocked", "obsolete")
        and not start
    ):
        return None
    lang = body.mode
    if lang == "auto":
        # A fresh request can switch languages, even when the previous swap
        # ended on the other device. Short responses stay in the offer language.
        fresh_request = explicit and not (
            re.fullmatch(JOIN, s) or re.fullmatch(APPROVE, s) or re.search(STOP, s)
        )
        if active and not start and not fresh_request:
            # A complete reply can switch languages even when the initial
            # matching request was in English. Preserve short yes/no replies.
            lang = prior.get("lang", "en")
            if responding and len(s.split()) >= 4:
                lang = language(s)
        else:
            lang = language(s)
            if re.search(r"स्वैप|स्वेप|एक्सचेंज|लंच टाइम|लंचटाइम", s):
                lang = "mix"
    fields = {"intent": "swap"}
    events = [["intake", "swap"]]
    state = {"reply": "swap", "lang": lang, "misses": 0, "fields": fields}
    separate = bool(prior and (not active or start))

    def result(answer):
        if answer.get("old"):
            fields["service"] = answer["old"]["service"]
        return {"draft": state, "answer": answer, "events": events}, separate

    def finish(stage, **data):
        return result({"kind": "swap", "stage": stage, **data})

    def follow(row):
        fields["service"] = db.unpack(row["preference"])["old"]["service"]
        return result({"kind": "swap", "stage": row["state"], "ref": str(row["id"])})

    policy = cal.settings(c)
    ex.expire(c, db)
    existing = ex.find(c, uid)
    bound = bool(active and body.task_id and body.version and not start)
    stop = bool(
        re.search(STOP, s)
        or s in ("cancel", "no thanks", "keep original", "न", "मत करो", "opt out")
    )
    yes = bool(re.fullmatch(YES, s))
    approve = bool(re.fullmatch(APPROVE, s))
    enter = bool(re.fullmatch(JOIN, s))
    editing = bool(re.search(EDIT, s))
    ref = a.get("ref") if active and not start else None
    ref_row = ex.find(c, uid, ref) if ref else None
    if body.swap_token and (
        not bound or not ref_row or body.swap_token != ref_row["decision_key"]
    ):
        raise Changed()
    if (
        ref_row
        and ref_row["state"] in ex.FINISHED
        and (not explicit or stop or approve or enter or yes)
    ):
        return follow(ref_row)
    if existing:
        if not ref_row or existing["id"] != ref_row["id"] or start:
            if body.visit_id and body.visit_id != existing["visit"]:
                return finish("busy")
            return follow(existing)
        pref = db.unpack(existing["preference"])
        old = pref["old"]
        if not bound or existing["state"] in ("pending", "review"):
            return follow(existing)
        if stop:
            ex.close(
                c,
                db,
                existing,
                "withdrawn" if existing["state"] != "offered" else "declined",
            )
            events.append(["approval", "declined"])
            return finish("closed")
        if existing["state"] == "offered" and body.swap_token:
            receipt = db.unpack(existing["receipt"])
            approve = approve or timed_approval(s, receipt["starts"])
            if not approve and responding and not yes:
                return follow(existing)
        if yes or approve:
            outcome = ex.consent(c, db, existing, body, policy)
            events.append(["approval", outcome])
            return follow(ex.find(c, uid, existing["id"]))
        if not (editing or window(s, old)):
            return follow(existing)
        ex.close(c, db, existing, "preference_changed")
        events.append(["approval", "revoked"])
        a = {
            "kind": "swap",
            "stage": "window",
            "old": old,
            "travel": pref.get("travel"),
        }
    if stop:
        return finish("closed")
    if bound and a.get("stage") == "preferences" and (enter or yes):
        pref = {
            k: v
            for k, v in a.items()
            if k in ("old", "low", "high", "source", "travel")
        }
        events.append(["availability", "checked"])
        answer = ex.join(c, db, uid, pref, policy)
        if answer.get("ref"):
            events.append(["matching", "joined"])
            return follow(ex.find(c, uid, answer["ref"]))
        return result(answer)
    if (
        bound
        and a.get("stage") == "vacancy"
        and s in ("review opening", "show opening", "use opening", "खाली समय देखें")
    ):
        old = a["old"]
        opening = a["opening"]
        f = {
            "intent": "reschedule",
            "service": old["service"],
            "provider": old["clinician"],
            "date": old["starts"][:10],
        }
        if (
            ex.current(c, db, uid, a, policy)
            or ex.vacant(c, db, uid, a, policy) != opening
        ):
            return finish("closed")
        return (
            {
                "draft": {"reply": "schedule", "lang": lang, "fields": f, "misses": 0},
                "answer": {
                    "kind": "schedule",
                    "stage": "offer",
                    "old": old,
                    "source": a["source"],
                    "slot": opening,
                    "options": [opening],
                    "until": (cal.now() + ex.OFFER).isoformat(),
                },
                "events": [["availability", "checked"]],
            },
            True,
        )
    if (
        bound
        and a.get("stage") in ("preferences", "window", "vacancy")
        and (approve or enter or yes)
    ):
        return result(a)
    visits = cal.future(c, db, uid)
    choices = [v for v in visits if v["clinician"] != "scan"]
    trip = (
        a.get("trip")
        if a.get("kind") == "schedule" and a.get("stage") in ("blocked", "offer")
        else None
    )
    old = a.get("old") if (active and not start and not ref or trip) else None
    travel = a.get("travel") if active else None
    if trip:
        travel = {"bus": trip["bus"], "ride": trip["ride"]}
    if start and body.visit_id:
        old = next((v for v in choices if v["id"] == str(body.visit_id)), None)
        if not old:
            return finish("absent")
    idx = scheduling.select_index(s)
    if (
        bound
        and a.get("stage") == "choose"
        and idx is not None
        and idx < len(a["items"])
    ):
        old = a["items"][idx]
    if not old:
        code = service(s)
        if re.search("dental|दंत|दाँत|दांत|डेंटल", s):
            code = "dental"
        if code in catalog.SERVICES:
            choices = [v for v in choices if v["service"] == code]
        if not choices:
            return finish("absent")
        if len(choices) > 1:
            return finish("choose", items=choices)
        old = choices[0]
    if old not in choices:
        return finish("closed")
    fields["service"] = old["service"]
    target = extract_date(s, cal.now().date()) if not start else None
    if target and target != old["starts"][:10]:
        return finish("date", old=old)
    try:
        directory = catalog.directory(c, old["service"], None)
        if not directory:
            return finish("blocked")
    except catalog.SourceProblem:
        return finish("blocked")
    pref = {"old": old, "source": directory[0]["revision"]}
    if travel:
        pref["travel"] = travel
    problem = ex.current(c, db, uid, pref, policy)
    if problem:
        ex.log(c, db, problem)
        return finish("blocked")
    span = window(s, old)
    if travel and not span and not editing:
        limits = cal.travel_limits(travel, visits, old, policy["delay_minutes"])
        span = limits["earliest"], limits["latest"]
    if not span or span[0] > span[1] or span[0] < "07:00" or span[1] > "19:00":
        return finish("window", **pref)
    pref.update(low=span[0], high=span[1])
    opening = ex.vacant(c, db, uid, pref, policy)
    events.append(["availability", "checked"])
    if opening:
        return finish("vacancy", opening=opening, **pref)
    return finish("preferences", **pref)
