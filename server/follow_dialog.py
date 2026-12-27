"""Typed, spoken and button requests share a single verified follow-up conversation."""

import re
from datetime import datetime, timedelta

from . import calendar_service as cal
from . import follow, intake, scheduling, time_check

REM = r"remind|\bsms\b|\balert\b|text me|yaad|yad dila|रिमाइ|रीमाइ|याद|एसएमएस|संदेश भेज"
PASS = r"pick[ -]?up|\bhelper\b|\bpass\b|sahayak|lene (?:ka|kaa)|प[िी]क[ -]?(?:अप|प|ा पास)|हेल्पर|सहायक|लेने का समय|लेने आने|पास बन|पास भेज|पास रद्द"
REMOVE = r"cancel|revoke|withdraw|disable|delete|remove|turn off|stop|don't|do not|mat (?:bhej|dila)|band kar|hata|wapas|vaapas|रद्द|हटा|बंद|मत |वापस|कैंस|कैनस"
STATUS = r"\bstatus\b|check my|did you|is there|is my|show me my|देखना|स्थिति|स्टेटस|चेक कर"
OPEN = {"pick", "lead", "helper", "offer", "choose"}
LIVE = {"scheduled", "active"}


def topic_of(s):
    reminder = bool(re.search(REM, s))
    pickup = bool(re.search(PASS, s))
    if reminder and pickup:
        return "both"
    return "reminder" if reminder else "pickup" if pickup else None


def offset(s):
    """Only support relative leads. Never silently coerce a time or unit."""
    text = intake.numbers(s)
    text = re.sub(r"एक दिन|1 din|1 day|day before|previous day", "24 hours", text)
    if re.search(r"after|baad|बाद|[0-9]:[0-9]|\d\.\d|-[0-9]", text):
        return -1
    m = re.findall(
        r"(?<!\d)(\d+)\s*(minutes?|mins?|मिनट|मिनिट|ghant[ae]|hours?|hrs?|घंट[ेा]|घण्ट[ेा])",
        text,
    )
    if not m:
        return None
    if len(m) != 1:
        return -1
    n, unit = m[0]
    return int(n) * (1 if re.match("mi|मि", unit) else 60)


def alias_for(s):
    names = [
        a
        for a, p in [
            ("kavya", r"\b(?:kavya|kaavya|kavia|cavia)\b|काव्या|कावया|काविया"),
            ("dev", r"\bdev\b|देव(?: |$)"),
        ]
        if re.search(p, s)
    ]
    return names[0] if len(names) == 1 else None


def eligible(c, db, uid, topic):
    # An unused pass can still be withdrawn during the visit or pickup window.
    # No new permission may be created once the visit has started.
    visits = cal.future(c, db, uid)
    if topic == "pickup":
        now = cal.now()
        rows = c.execute(
            """SELECT v.* FROM visits v JOIN followups f ON f.visit=v.id
        WHERE v.owner=%s AND f.owner=v.owner AND v.state='confirmed' AND v.starts<=%s
        AND f.kind='pickup' AND f.state='active' AND f.expires>%s
        AND v.revision=f.revision ORDER BY v.starts""",
            (uid, now, now),
        )
        visits.extend(cal.view(db, v) for v in rows)
    return [v for v in visits if not time_check.pending_write(c, db, uid, v["id"])]


def project(c, db, uid, a):
    # Do not trust the saved snapshot when a visit, grant or delivery has changed.
    if a.get("ref"):
        return {**a, **follow.status(c, db, uid, a["ref"])}
    if a["stage"] in OPEN and a.get("visit"):
        v = a["visit"]
        if v not in eligible(c, db, uid, a["topic"]):
            return {"kind": "follow", "topic": a["topic"], "stage": "changed"}
        if a["stage"] == "offer":
            old = follow.current(c, uid, v["id"], a["topic"])
            if (
                datetime.fromisoformat(a["until"]) <= cal.now()
                or (str(old["id"]) if old else None) != a.get("prior")
                or (old and old["state"] != a.get("previous_state"))
                or (
                    not a.get("remove")
                    and datetime.fromisoformat(a["due"]) <= cal.now()
                )
            ):
                return {"kind": "follow", "topic": a["topic"], "stage": "changed"}
    return a


def run(c, db, uid, prior, old, body):
    if body.action not in ("begin", "send") or intake.safety(body.text):
        return
    s = intake.norm(body.text)
    s = re.sub(r"^(.{2,32}) \1$", r"\1", s)
    start = body.action == "begin"
    previous = old.get("kind") == "follow" and not start
    new = topic_of(s)
    if start and body.text not in ("pickup", "reminder"):
        return
    if not new and not previous:
        return
    if (
        previous
        and not new
        and (
            intake.service(s)
            or re.search(r"appointment|visit|booking|मुलाकात|अपॉइंटमेंट|dental|डेंटल", s)
        )
        and scheduling.op(s)
        in (
            "cancel",
            "book",
            "reschedule",
            "status",
            "history",
            "prep",
            "trip",
            "directory",
        )
    ):
        return
    stage = old.get("stage") if previous else None
    topic = new or old["topic"]
    mode = scheduling.selected_mode(body.mode, s, prior if previous else {})
    if previous and body.mode == "auto" and not new:
        mode = prior["lang"]
    if body.mode == "auto" and re.search(
        r"पिक[ -]?अप|पिका पास|हेल्पर|\b(ko|bas|baar|bhejo|dikhana|bana|dilana)\b", s
    ):
        mode = "mix"
    cancel = bool(re.search(REMOVE, s))
    ask_status = bool(re.search(STATUS, s))
    lead = offset(s)
    alias = alias_for(s)
    n = scheduling.select_index(s)
    yes = bool(
        re.fullmatch(
            scheduling.YES
            + r"|yes please confirm|yes send it|yes share it|send it|share it|ji haan kar dijiye|हाँ कर दीजिये|हाँ भेज दीजिए|जी हाँ करें",
            s,
        )
    )
    no = bool(
        re.fullmatch(
            scheduling.NO
            + r"|no thank you|no thanks|not now|नहीं रहने दीजिए|अभी नहीं|abhi nahi",
            s,
        )
    )
    followon = previous and stage in OPEN and (not new or new == topic == old["topic"])
    if not new and not (
        followon
        or (
            previous
            and (cancel or ask_status or s in ("status", "refresh", "check again"))
        )
    ):
        return
    if (
        not new
        and not (
            yes
            or no
            or n is not None
            or lead is not None
            or alias
            or cancel
            or ask_status
            or intake.service(s)
            or s in ("refresh", "check again")
        )
        and (scheduling.op(s) or re.search("swap|अदला", s))
    ):
        return
    events = [["visits", "checked"]]
    separate = not previous or start or (new and new != old.get("topic"))
    fields = {"intent": topic if topic != "both" else "follow"}

    def finish(stage, **kw):
        a = {"kind": "follow", "topic": topic, "stage": stage, **kw}
        if a.get("visit"):
            fields["service"] = a["visit"]["service"]
        if a.get("lead"):
            fields["lead"] = a["lead"]
        draft = {"fields": fields, "lang": mode, "misses": 0, "reply": "follow"}
        return {"draft": draft, "answer": a, "events": events}, bool(separate)

    if no or re.search(
        r"^(?:no |neither|नहीं |nahi )|नहीं चाहिए|नहीं है|nahi chahiye|don.t cancel|do not cancel|मत हट|रद्द मत",
        s,
    ):
        events.append(["approval", "declined"])
        return finish("declined")
    if topic == "both":
        return finish("choose")
    cal.settings(c)
    follow.expire(c)
    if followon and stage == "offer" and yes:
        if project(c, db, uid, old)["stage"] != "offer":
            return finish("changed")
        ref = follow.approve(c, db, uid, old, body, mode)
        if not ref:
            return finish("changed")
        events.extend([["approval", "approved"], [topic, "pending"]])
        return finish("pending", ref=ref, visit=old["visit"])
    if (
        followon
        and stage == "offer"
        and not new
        and not alias
        and lead is None
        and not ask_status
        and not cancel
    ):
        # An uncertain answer cannot change the action or recipient.
        return finish(
            "offer",
            **{k: v for k, v in old.items() if k not in ("kind", "stage", "topic")},
        )
    if not new and not followon and not cancel:
        ask_status = True
    entries = eligible(c, db, uid, topic)
    svc = "dental" if re.search("dental|दाँत|डेंटल", s) else intake.service(s)
    if svc and svc != "eye":
        entries = [v for v in entries if v["service"] == svc]
    if start and body.visit_id:
        entries = [v for v in entries if v["id"] == str(body.visit_id)]
    elif previous and old.get("visit") and not (svc and svc != old["visit"]["service"]):
        if old["visit"] not in entries:
            if old.get("ref") and ask_status and old.get("topic") == topic:
                return finish("pending", ref=old["ref"])
            return finish("changed")
        entries = [old["visit"]]
    elif previous and stage == "pick":
        if n is not None:
            chosen = old["items"][n] if n < len(old["items"]) else None
            if chosen not in entries:
                return finish("changed")
            entries = [chosen]
        else:
            entries = [v for v in old["items"] if v in entries]
    elif not start and not svc and old.get("stage") in ("saved", "verified", "current"):
        linked = old.get("slot") or old.get("visit")
        match = [
            v
            for v in entries
            if (v["id"] == linked["id"] if linked else v["starts"] == old.get("starts"))
        ]
        if len(match) == 1:
            entries = match
    if followon and stage == "pick":
        cancel = cancel or old.get("remove", False)
        ask_status = ask_status or old.get("query", False)
        alias = alias or old.get("helper")
        lead = lead if lead is not None else old.get("lead")
    if (cancel or ask_status) and len(entries) > 1:
        matching = [v for v in entries if follow.current(c, uid, v["id"], topic)]
        if matching:
            entries = matching
    if not entries:
        return finish("empty")
    if len(entries) > 1:
        return finish(
            "pick",
            items=entries,
            remove=cancel,
            query=ask_status,
            helper=alias,
            lead=lead,
        )
    v = entries[0]
    existing = follow.current(c, uid, v["id"], topic)
    active = existing and existing["state"] in LIVE
    if (ask_status or cancel) and not existing:
        return finish("none", visit=v)
    if existing and (
        (cancel and not active) or (not cancel and (active or ask_status))
    ):
        events.append(["verification", "checked"])
        return finish("pending", visit=v, ref=str(existing["id"]))
    if cancel:
        saved = follow.status(c, db, uid, existing["id"])
        data = {
            k: saved[k]
            for k in ("due", "expires", "helper", "target", "channel", "gate", "lead")
            if k in saved
        }
        if not data:
            data = {
                "due": follow.stamp(existing["due"]),
                "expires": follow.stamp(existing["expires"]),
            }
    elif topic == "reminder":
        data = follow.details(c, db, uid, v, topic, lead)
        if not data:
            return finish("lead", visit=v, invalid=lead is not None)
    else:
        if followon and stage == "helper" and n in (0, 1):
            alias = list(follow.HELPERS)[n]
        data = follow.details(c, db, uid, v, topic, helper=alias)
        if not data:
            return finish("helper", visit=v)
    return finish(
        "offer",
        visit=v,
        remove=cancel,
        prior=str(existing["id"]) if existing else None,
        previous_state=existing["state"] if existing else None,
        until=follow.stamp(cal.now() + timedelta(minutes=5)),
        **data,
    )
