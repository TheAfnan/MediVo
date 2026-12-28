"""Administrative scheduling. Every spoken or visual choice is a proposal until consent."""

import re
from datetime import date, timedelta

from . import calendar_service as cal
from . import catalog
from .intake import (
    classify,
    extract_date,
    language,
    mentions_bus,
    norm,
    period,
    safety,
    service,
    temporal,
)
from .planner import READ, query

ACTIONS = {"book", "reschedule", "cancel", "trip"}
DONE = {"saved", "declined", "obsolete", "kept", "changed", "absent", "pending"}
YES = r"(?:yes(?: please)?(?: confirm(?: it)?)?|(?:please )?confirm(?: it| booking| cancellation| change| appointment| kar do| karo| kar dijiye)?|i confirm|go ahead|please confirm|haan(?: ji| kar do| confirm(?: kar do)?)?|han|ji haan|हाँ|हां|जी हाँ|जी हां|हाँ करें|हां करें|हां कर दीजिए|पुष्टि करें|हा[ँं] पुष्टि करें|हाँ कर दीजिए|हाँ कर दीजिये|(?:हाँ |हां |हा )?(?:कन्फर्म|कंफर्म|कन्फ़र्म)(?: कर दो| करें| कर्दो| करो)?)"
NO = r"(?:no(?: thanks)?|decline|stop|keep (?:it|my appointment)|never mind|don't|do not confirm|नहीं|नही|नहीं चाहिए|मत करो|रहने दो|nahi|nahin|rehne do|cancel|cancel request|रद्द करो)"


def matches(pattern, s):
    return bool(re.fullmatch(pattern, s))


def op(s):
    if re.search(
        r"\bcancel(?:lation)?\b|रद्द|रद कर|कैंस[िल]|कैनस[िल]|केंस[िल]|कैंसल|कंसल कर|रद्|radd?\b",
        s,
    ):
        return "cancel"
    if mentions_bus(s) or re.search(r"departure|ride|travel time", s):
        return "trip"
    if re.search(
        r"resched|rebook|re-book|move |shift|change |postpone|बदल|बद्ल|शि[फप]्?ट|रीशेड्यूल|रिशेड्यूल|बदली|बदलिए|badal|badlo|reshedule",
        s,
    ):
        return "reschedule"
    if re.search(
        r"\bbook(?:ing)?\b|\bschedule\b|reserve|बुक|नयी मुलाकात|नई मुलाकात", s
    ) and not re.search(r"slip|स्लिप|पर्ची|booked|when is|कब है", s):
        return "book"
    return classify(s)


def select_index(s):
    for i, word in enumerate(
        [
            "first|one|pehla|पहला|पहले|पहली|एक",
            "second|two|doosra|दूसरा|दूसरी|दो",
            "third|three|teesra|तीसरा|तीसरी|तीन",
            "fourth|four|चौथा|चार",
            "fifth|five|पाँच",
            "sixth|six|छह",
            "seventh|seven|सात",
            "eighth|eight|आठ",
            "ninth|nine|नौ",
            "tenth|ten|दस",
        ]
    ):
        if matches(
            rf"(?:the |option |number |slot |विकल्प |ऑप्शन )?(?:{word}|{i + 1})(?: one| slot| option| वाला| वाली| टाइम| time)?",
            s,
        ):
            return i
    return None


def selected_mode(mode, s, prior):
    if mode != "auto":
        return mode
    if prior and (
        matches(YES, s)
        or matches(NO, s)
        or select_index(s) is not None
        or re.fullmatch(
            r"[0-9 :/-]+|tomorrow|today|morning|afternoon|more times|another time|scan|consult|dental|review",
            s,
        )
    ):
        return prior["lang"]
    return language(s)


def run(c, db, uid, prior, a, body, *, refresh=False):
    """Return None for requests handled by the directory, safety or other intake tools."""
    if body.action not in ("send", "begin") or safety(body.text):
        return None
    s = norm(body.text)
    # Simple repetition can occur in a short speech transcript.
    s = re.sub(r"^(.{2,32}) \1$", r"\1", s)
    focused = a.get("kind") == "schedule" and a.get("stage") not in DONE
    prev = prior.get("fields", {})
    prior_op = (
        prev.get("intent")
        if focused
        or prior.get("reply")
        in (
            "noon",
            "period",
            "bus",
            "ride",
            "time",
            "date",
            "service",
            "retry",
            "ready",
        )
        else None
    )
    if prior_op not in ACTIONS:
        prior_op = None
    intent = op(s)
    start = body.action == "begin"
    if start:
        intent = s
        prior_op = None
        focused = False
    if not start and (
        matches(NO, s)
        or re.search(r"^(?:don't|do not|never|not now|मत |नहीं |nahi )|मत कर|नहीं कर", s)
    ):
        if not prior_op and not re.search("cancel|रद्द|book|move|shift", s):
            return None
        intent = "decline"
    if (
        not start
        and intent in READ
        and not matches(YES, s)
        and not (prior_op and s in ("doctor", "same doctor"))
    ):
        return None
    if not start and not prior_op and intent not in ACTIONS:
        return None
    if intent == "reminder":
        return None
    same = bool(
        prior_op
        and (not intent or intent == prior_op or matches(YES, s) or intent == "decline")
    )
    if (
        prior_op
        and not start
        and (
            s.startswith(
                ("instead", "actually", "rather", "change to", "move it", "make it")
            )
            or s.endswith(" instead")
            or s in ("change time", "change date", "another time", "more times")
        )
    ):
        same = True
    if prior_op and not start and select_index(s) is not None:
        same = True
    if same:
        intended = prior_op
    else:
        intended = intent
    if intended not in ACTIONS and intent != "decline":
        return None
    separate = bool(prior and not same)
    language_code = selected_mode(body.mode, s, prior if same else None)
    f = prev.copy() if same else {"intent": intended}
    if not same:
        a = {}
    events = [["intake", "scheduling"]]
    draft = {"fields": f, "reply": "schedule", "lang": language_code, "misses": 0}

    def finish(stage, reason=None, **data):
        ans = {"kind": "schedule", "stage": stage, **data}
        result = {"draft": draft, "answer": ans, "events": events}
        if reason:
            result["reason"] = reason
        return result, separate

    def clarify(reply):
        draft["reply"] = reply
        return {"draft": draft, "events": events}, separate

    if intent == "decline":
        events.append(["approval", "declined"])
        if not prior_op:
            f.clear()
        return finish("declined", old=a.get("old"))

    policy = cal.settings(c)
    old = a.get("old")
    approved = matches(YES, s)
    idx = select_index(s) if same else None
    action = intended
    visit_choice = None
    if idx is not None and a.get("stage") == "service":
        if idx >= 4:
            return finish("service")
        f["service"] = ("scan", "review", "consult", "dental")[idx]
    if idx is not None and a.get("stage") == "choose":
        if idx >= len(a["items"]):
            return finish("choose", items=a["items"])
        visit_choice = a["items"][idx]
    selected = None
    if idx is not None and a.get("options") and a.get("stage") in ("offer", "times"):
        if idx < len(a.get("options", [])):
            selected = a["options"][idx]
        else:
            return finish("times", old=old, options=a["options"], trip=a.get("trip"))
    replan = "expired" if refresh else None
    if approved and not refresh and a.get("stage") == "offer":
        # An action named in an approval must agree with the visible offer.
        # E.g. "confirm booking" must never release a visit.
        scoped = {
            "booking": {"book"},
            "change": {"reschedule", "trip"},
            "cancellation": {"cancel"},
        }
        if action not in scoped.get(s.split()[-1], ACTIONS):
            events.append(["approval", "declined"])
            return finish("declined", old=old)
        try:
            listing = catalog.directory(c, f["service"], None)
            if not listing or listing[0]["revision"] != a["source"]:
                raise catalog.SourceProblem("changed")
        except catalog.SourceProblem:
            events.append(["directory", "offline"])
            return finish("blocked", "directory")
        replan = cal.commit(
            c,
            db,
            uid,
            body.task_id,
            body.version,
            body.request_id,
            f,
            a,
            policy,
            events,
        )
        if not replan:
            return {"draft": draft, "answer": a, "events": events}, False
        events.extend([["availability", replan], ["approval", "revoked"]])
        if replan == "changed":
            return finish("changed")
    # Resolve the requested service and doctor from bounded, reviewed names.
    code = service(s)
    if re.search(r"dental|dentist|teeth|दाँत|दांत|दंत|डेंटल|daant|dant", s):
        code = "dental"
    _, key, doc = query(s)
    if key == "unknown" or doc == "unknown":
        return finish("unsupported")
    if not start and not replan and idx is None and not approved:
        if code in catalog.SERVICES:
            if code != f.get("service"):
                old = None
                f.pop("provider", None)
            f["service"] = code
        if doc and doc != "patel":
            f["provider"] = doc
        elif doc == "patel" and f.get("service") not in ("review", "consult"):
            return finish("doctor")
        elif doc == "patel":
            f["provider"] = "A" if f.get("service") == "review" else "C"
        if doc in ("A", "B", "C", "D") and not f.get("service"):
            f["service"] = {
                "A": "review",
                "B": "review",
                "C": "consult",
                "D": "dental",
            }[doc]
        if re.search(r"same doctor|same clinician|वही डॉक्टर|उसी डॉक्टर|same dr", s):
            f["provider"] = "same"
        if re.search(r"any doctor|कोई भी डॉक्टर", s):
            f.pop("provider", None)
    if action == "trip":
        f["service"] = "review"
    when = extract_date(s, cal.now().date()) if not start else None
    if when == "invalid" or (
        when
        and date.fromisoformat(when) > cal.now().date() + timedelta(days=cal.WINDOW)
    ):
        f.pop("date", None)
        return finish("date", old=old, invalid=True)
    if when:
        f["date"] = when
    if action in ("reschedule", "cancel", "trip"):
        owned = cal.future(c, db, uid)
        if start and body.visit_id:
            old = next((v for v in owned if v["id"] == str(body.visit_id)), None)
            if not old:
                return finish("changed")
        if visit_choice:
            old = visit_choice
        if old and old not in owned:
            return finish("changed")
        if action == "cancel" and when and old and old["starts"][:10] != when:
            old = None
        if not old:
            items = [
                v for v in owned if not f.get("service") or v["service"] == f["service"]
            ]
            if action == "cancel":
                if f.get("date"):
                    items = [v for v in items if v["starts"][:10] == f["date"]]
                if f.get("provider"):
                    items = [v for v in items if v["clinician"] == f["provider"]]
                constraints = {"intent": "cancel"}
                temporal(s, constraints, None)
                if constraints.get("time"):
                    items = [
                        v for v in items if v["starts"][11:16] == constraints["time"]
                    ]
                if constraints.get("pending"):
                    clock = constraints["pending"]
                    items = [
                        v
                        for v in items
                        if int(v["starts"][11:13]) % 12 == clock["hour"] % 12
                        and int(v["starts"][14:16]) == clock["minute"]
                    ]
                if constraints.get("period"):
                    items = [
                        v
                        for v in items
                        if ("am" if int(v["starts"][11:13]) < 12 else "pm")
                        == constraints["period"]
                    ]
            if not items:
                return finish("absent")
            if len(items) > 1:
                if action == "reschedule" and not idx and not start:
                    temporal(s, f, None)
                    # Resolve an ambiguous clock while the speaker still has
                    # it in mind. No visit is inferred from that answer.
                    pending = f.get("pending")
                    if pending:
                        return clarify(
                            "noon"
                            if pending["hour"] == 12 and not pending["minute"]
                            else "period"
                        )
                return finish("choose", items=items)
            old = items[0]
        f["service"] = old["service"]
        if action == "trip" or (action == "reschedule" and not f.get("date")):
            f["date"] = old["starts"][:10]
        if f.get("provider") == "same":
            f["provider"] = old["clinician"]
        events.append(["visits", "verified"])
    if f.get("service") not in catalog.SERVICES:
        if not start:
            temporal(s, f, None)
        return finish("service")
    try:
        rows = catalog.directory(c, f["service"], f.get("provider"))
        if not rows:
            return finish("unsupported")
        events.append(["directory", "found"])
    except catalog.SourceProblem:
        events.append(["directory", "offline"])
        return finish("blocked", "directory")
    expires = (cal.now() + timedelta(minutes=5)).isoformat()
    common = {
        "old": old,
        "source": rows[0]["revision"],
        "until": expires,
        "notice": replan,
    }
    if action == "cancel":
        return finish("offer", **common)

    more = s in (
        "more times",
        "another time",
        "change time",
        "change date",
        "show all",
        "और समय",
        "दूसरा समय",
        "सभी समय",
    )
    if more:
        for k in ("period", "deadline", "time", "pending"):
            f.pop(k, None)
    if not start and idx is None and not replan and not more:
        if period(s) and not f.get("pending") and action != "trip":
            for k in ("period", "time", "deadline"):
                f.pop(k, None)
        # Interpret Hindi time and period follow-ups separately from affirmative consent.
        # A new departure or ride statement supersedes the old value even
        # if speech recognition dropped its digits. Clarify instead of
        # presenting the stale offer for another approval.
        if same and action == "trip" and not approved:
            if re.search(
                r"leaves|departs|departure|my bus (?:is|at)|nikleg|छूट|निकल|रवाना|बस (?:सुबह|दोपहर|शाम|रात)",
                s,
            ):
                f.pop("bus", None)
            if re.search(
                r"ride takes|takes? (?:me )?.*to (?:reach|get)|travel time|लगेंगे|लगेगा|लगते|सफ़र|मिनट|minutes?|घंट[ाे]|hours?",
                s,
            ):
                f.pop("ride", None)
        temporal(s, f, prior.get("reply") if same else None)
        if action == "trip" and re.search(
            r"noon|दोपहर (?:के )?(?:बारह|12)|dopahar (?:12|baarah)", s
        ):
            f["bus"] = "12:00"
            f.pop("pending", None)
    if f.get("pending"):
        return clarify(
            "noon"
            if f["pending"]["hour"] == 12 and f["pending"]["minute"] == 0
            else "period"
        )
    if action == "trip":
        if not f.get("bus"):
            return clarify("bus")
        if not f.get("ride"):
            return clarify("ride")
    if (
        action == "reschedule"
        and not any(f.get(k) for k in ("period", "deadline", "time"))
        and not start
        and not when
        and not more
        and not selected
        and not replan
        and intent == "reschedule"
        and code == "review"
    ):
        return clarify("time")
    if not f.get("date"):
        return finish("date")
    options, trip, keep = cal.choices(c, db, uid, f, old, policy)
    events.append(["availability", "checked"])
    if trip:
        events.append(["travel", "checked"])
    if keep:
        return finish("kept", old=old, trip=trip, margin=cal.margin(trip, old))
    if not options:
        if replan or trip:
            return finish(
                "blocked",
                "travel" if trip else "calendar",
                old=old,
                trip=trip,
                notice=replan,
            )
        return finish("empty", old=old, options=[])
    if selected and selected not in options:
        selected = None
        common["notice"] = "conflict"
        events.append(["approval", "revoked"])
    if more or (
        not selected
        and not replan
        and f.get("time")
        and f["time"] != options[0]["starts"][11:16]
    ):
        return finish(
            "times", old=old, options=options, trip=trip, unavailable=not more
        )
    slot = selected or options[0]
    return finish(
        "offer",
        slot=slot,
        options=options,
        trip=trip,
        margin=cal.margin(trip, slot) if trip else None,
        **common,
    )
