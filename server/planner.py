"""A bounded, read-only LangGraph. All database calls share the patient transaction."""

import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from . import catalog
from .db import IST
from .intake import classify, extract_date, interpret, language, norm, safety, service

# Local use only. No conversation tracing to an external service.
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGSMITH_TRACING"] = "false"

READ = {"prep", "directory", "status", "history"}
WRITE = {"cancel", "book", "reschedule", "trip", "reminder"}
ALIASES = {
    "A": r"\bnisha\b|निशा|नीशा",
    "B": r"\bamit\b|\broy\b|अमित|रॉय|राय",
    "C": r"\bneha\b|नेहा",
    "D": r"\barav\b|\baarav\b|\bjain\b|जैन|आरव",
}


@dataclass
class Context:
    c: object
    db: object
    uid: object


class Plan(TypedDict, total=False):
    draft: dict
    answer: dict
    events: list
    reason: str
    retry: int
    route: str


def query(text):
    """Extract only bounded search keys, never persist raw search strings."""
    s = norm(text)

    def has(pattern):
        return bool(re.search(pattern, s))

    key = service(s)
    if has(r"dental|dentist|teeth|tooth|daant|dant |दाँत|दांत|दंत|डेंटल|बनी पार्क|bani park"):
        key = "dental"
    elif has(
        r"cardio|skin clinic|dermat|neurol|ortho|physio|pediatr|paediatr|ent clinic|radiology|oncolog|हृदय|दिल का|त्वचा|कान का|दिल्ली|delhi|mumbai|मुंबई|कैंसर"
    ):
        key = "unknown"
    elif not key and has(
        r"netra|aank|ophthal|imaging|malviya|मालवीय|नेत्र|इमेजिंग|आँख|आंख|आई (?:क्लिनिक|विभाग|डॉक्टर)"
    ):
        key = "eye" if not has("imaging|इमेजिंग") else "scan"
    if key == "eye" and has(r"जाँच|जांच") and has(r"डॉक्टर|डाक्टर|चिकित्सक|डॉप्टर"):
        key = "review"
    provider = next((k for k, v in ALIASES.items() if has(v)), None)
    if not provider:
        if has(r"patel|पटेल"):
            provider = "patel"
        elif has(
            r"(?:\bdr |डॉ )\S+|doctor (?!is\b|for\b|near\b|at\b|available|can |do |in |will |mil|hai|ka |ki |se |ke )\w+"
        ):
            provider = "unknown"
    goal = classify(s)
    if has(
        r"\b(?:book(?: me| a| an| my)?|reschedule|move|rebook|shift|postpone|schedule|change)\b|बुक कर|बुकिंग कर|बदल|शिफ्ट कर"
    ) and not has(r"booking slip|बुकिंग स्लिप|booked"):
        goal = (
            "reschedule"
            if has(r"resched|move|shift|change|postpone|बदल|शिफ्ट")
            else "book"
        )
    elif goal not in ("trip", "reminder"):
        if has(
            r"bring|prepar|guide|instruction|documents?|what (?:do i|should i|to) (?:need|take|carry)|checklist|carry|for my (?:scan|review).*report|report for|check.?in|booking slip|kya (?:kya )?(?:la|le)|laa?na|laa?u|लेकर|ले कर|लेके|लाना|लाऊ|लाउ|साथ ला|पर्ची|गाइड|तैयारी|दस्तावेज|निर्देश|क्या ले|कागज़|कागज|रिपोर्ट कर|डेस्क|desk|(?:कहाँ|कहां|कहा) जाना"
        ):
            goal = "prep"
        elif (
            has(
                r"where|location|address|kaha|kahaa|kidhar|pata |कहाँ|कहां|कहा |किधर|पता |कौन से डॉक्टर|डॉप्टर|doctors?|department|provider|clinics?|क्लिनिक|विभाग|डॉक्टर|क्लीनिक|find |search |किस कमरे|which room|room number|hospital|अस्पताल"
            )
            or provider
        ):
            goal = "directory"
        elif has(
            r"अगली मुलाकात|अगली जाँच|अगली जांच|अगला अपॉ|agli (?:appointment|visit)|kab hai|कब है|appointment time|my next|next visit"
        ):
            goal = "status"
    return goal, key, provider


def intake(previous, text, mode, failed):
    s = norm(text)
    old = previous.get("fields", {})
    prior = old.get("intent")
    lang = language(s) if mode == "auto" else mode
    goal, code, doc = query(text)
    reason = safety(text)
    if reason:
        return {"reply": reason, "lang": lang, "fields": {}, "misses": 0}, reason, False
    # The new goal can never replace a pending write when asking for information.
    separate = (prior in WRITE and goal in READ) or (prior in READ and goal in WRITE)
    if code and goal is None and not failed:
        if prior in READ:
            goal = prior
        elif not prior:
            goal = "directory"
    if previous.get("reply") == "choice" and goal not in WRITE and (code or doc):
        goal = prior
    if goal in READ and not failed:
        clear_filters = bool(
            re.search(
                r"all clinics|saare clinic|sabhi clinic|सभी क्लिनिक|सारे क्लिनिक|show clinics",
                s,
            )
        )
        if not code and not separate and not clear_filters and not doc:
            code = old.get("service")
        if (
            code == "eye"
            and not doc
            and goal == "prep"
            and old.get("service") in ("review", "scan", "consult")
        ):
            code = old["service"]
        if (
            not doc
            and not clear_filters
            and not separate
            and code == old.get("service")
            and not re.search("all doctors|सभी डॉक्टर", s)
        ):
            doc = old.get("provider")
        fields = {"intent": goal}
        if code:
            fields["service"] = code
        if doc:
            fields["provider"] = doc
        when = extract_date(s, datetime.now(IST).date())
        if when and when != "invalid" and goal in ("status", "prep", "directory"):
            fields["date"] = when
        if (
            mode == "auto"
            and not re.search(r"[अ-ह]", s)
            and s in ("scan", "review", "consultation", "nisha", "neha", "patel")
        ):
            lang = previous.get("lang", lang)
        return (
            {"fields": fields, "reply": "lookup", "misses": 0, "lang": lang},
            None,
            separate,
        )
    typed = interpret({} if separate else previous, text, mode, failed=failed)
    if typed["reply"] == "uncertain":
        return typed, "uncertain", False
    if prior in READ and not separate and typed["reply"] != "cancelled":
        misses = previous.get("misses", 0) + 1
        if misses >= 2:
            return (
                {"fields": {}, "reply": "uncertain", "lang": lang, "misses": 2},
                "uncertain",
                False,
            )
        typed.update(fields=old, misses=misses, reply="retry" if failed else "unclear")
    return typed, None, separate


def step(p, tool, outcome, **values):
    return {"events": [*p.get("events", []), [tool, outcome]], **values}


def choose(p: Plan):
    if p.get("reason"):
        route = "staff"
    elif p["draft"]["reply"] != "lookup":
        route = "draft" if p["draft"]["reply"] == "ready" else "clarify"
    elif p["draft"]["fields"]["intent"] in ("status", "history"):
        route = "visits"
    else:
        route = "directory"
    return step(p, "intake", route, route=route)


def stop(p, tool, outcome):
    return step(
        p,
        tool,
        outcome,
        reason=tool,
        answer={},
        route="staff",
        draft={**p["draft"], "reply": "blocked"},
    )


def search(p: Plan, runtime: Runtime[Context]):
    f = p["draft"]["fields"]
    try:
        rows = catalog.directory(runtime.context.c, f.get("service"), f.get("provider"))
    except catalog.SourceProblem as err:
        if str(err) == "offline" and not p.get("retry"):
            return step(p, "directory", "retry", retry=1, route="again")
        return stop(p, "directory", str(err))
    a = {"rows": rows}
    reply = "listing"
    if not rows:
        reply = "unmatched"
    elif f.get("provider") == "patel" and len(rows) > 1:
        reply = "choose_doctor"
    elif f["intent"] == "prep" and len(rows) != 1:
        reply = "choose_service"
    if reply != "listing":
        a["kind"] = reply
        return step(
            p,
            "directory",
            reply,
            answer=a,
            route="done",
            draft={**p["draft"], "reply": "choice"},
        )
    if len(rows) == 1:
        f = {**f, "service": rows[0]["service"]}
    a["kind"] = reply
    route = "guide" if f["intent"] == "prep" else "done"
    return step(
        p,
        "directory",
        "found",
        answer=a,
        route=route,
        draft={**p["draft"], "fields": f},
    )


def guide(p: Plan, runtime: Runtime[Context]):
    code = p["answer"]["rows"][0]["service"]
    try:
        record = catalog.lookup(runtime.context.c, "guide", code)
    except catalog.SourceProblem as err:
        return stop(p, "guide", str(err))
    return step(
        p,
        "guide",
        "current",
        answer={**p["answer"], "kind": "guide", "guide": record},
        route="visits",
    )


def verify(p: Plan, runtime: Runtime[Context]):
    f = p["draft"]["fields"]
    ctx = runtime.context
    visits = catalog.verified_visits(
        ctx.c,
        ctx.db,
        ctx.uid,
        f.get("service"),
        f.get("provider"),
        f["intent"] == "history",
        f.get("date"),
    )
    result = p.get("answer", {"kind": "visits"})
    if result.get("guide") and any(
        v["room"] != result["rows"][0]["room"] for v in visits
    ):
        return stop(p, "guide", "conflict")
    return step(
        p,
        "visits",
        "verified" if visits else "none",
        answer={**result, "visits": visits},
        route="done",
    )


graph = StateGraph(Plan, context_schema=Context)
for node, fn in (
    ("intake", choose),
    ("directory", search),
    ("guide", guide),
    ("visits", verify),
):
    graph.add_node(node, fn)
graph.add_edge(START, "intake")
graph.add_conditional_edges(
    "intake",
    lambda p: p["route"],
    {
        "directory": "directory",
        "visits": "visits",
        "staff": END,
        "draft": END,
        "clarify": END,
    },
)
graph.add_conditional_edges(
    "directory",
    lambda p: p["route"],
    {"again": "directory", "guide": "guide", "done": END, "staff": END},
)
graph.add_conditional_edges(
    "guide", lambda p: p["route"], {"visits": "visits", "staff": END}
)
graph.add_edge("visits", END)
planner = graph.compile()


def run(c, db, uid, prior, text, mode, failed):
    draft, reason, separate = intake(prior, text, mode, failed)
    result = planner.invoke(
        {"draft": draft, "reason": reason, "events": []},
        context=Context(c, db, uid),
        config={"recursion_limit": 9},
    )
    if (
        result["draft"]["reply"] == "choice"
        and prior.get("reply") == "choice"
        and result["draft"]["fields"] == prior["fields"]
    ):
        result.update(
            reason="uncertain",
            answer={},
            draft={**draft, "reply": "uncertain", "fields": {}, "misses": 2},
        )
    return result, separate


def fresh(ctx, draft, answer):
    """Revalidate references before redisplay or playback. Never replay stale advice."""
    f = draft["fields"]
    try:
        if (
            "rows" in answer
            and catalog.directory(ctx.c, f.get("service"), f.get("provider"))
            != answer["rows"]
        ):
            return False
        if (
            "guide" in answer
            and catalog.lookup(ctx.c, "guide", f["service"]) != answer["guide"]
        ):
            return False
        if (
            "visits" in answer
            and catalog.verified_visits(
                ctx.c,
                ctx.db,
                ctx.uid,
                f.get("service"),
                f.get("provider"),
                f["intent"] == "history",
                f.get("date"),
            )
            != answer["visits"]
        ):
            return False
    except catalog.SourceProblem:
        return False
    return True
