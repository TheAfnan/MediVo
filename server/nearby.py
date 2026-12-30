"""Recognise patient-initiated map requests. Coordinates and map hits stay off the ledger."""

import re

from . import lucknow

NEAR = re.compile(
    r"\b(?:near ?(?:me|by)|nearest|closest|around me|my (?:current )?location|"
    r"mere (?:sabse )?pa+s|a+s[ -]?pa+s|pa+s (?:me|mein|ka|ki|wala)|"
    r"sab ?se pa+s|na[zj]d[ie]+k|kareeb|qar[ie]+b)\b|"
    r"आस[ -]?पास|मेरे पास|पास (?:का|की|में|वाला)|सबसे पास|नज़?दीक|नजदीक|करीब|"
    r"नियर ?(?:मी|बाई|बाय|बाइ|एस्ट)|मेरी लोकेशन"
)
ROUTE = re.compile(
    r"\b(?:directions?|maps?|route|ra+sta|navigate|kaise jau\w*)\b|रास्ता|मैप|नक्शा|दिशा|डायरेक्शं?न?|कैसे जा"
)
SKIP = re.compile(
    r"\b(?:no|not|never|without|don[ ’']?t|stop|mat|nahi\w*|book\w*|remind\w*|cancel\w*|reschedule\w*|appointment\w*)\b|"
    r"नहीं|नही|मत |बिना|बुक|अपॉइंटमेंट|रद्द|कैंसल"
)
ORDINALS = [
    r"\b(?:first|one|1|1st|pehl[aei]|pahl[aei])\b|पहल[ाेी]|फर्स्ट|(?:^| )एक(?: |$)",
    r"\b(?:second|two|2|2nd|d(?:oo|u)sr[aei])\b|दूसर[ाेी]|सेकं?ड",
    r"\b(?:third|three|3|3rd|t(?:ee|i)sr[aei])\b|तीसर[ाेी]|तीन|थर्ड",
]


def request(s, old, cares, explicit_place):
    if (
        explicit_place
        or SKIP.search(s)
        or re.search(
            r"\b(?:i have|i am carrying|mere pa+s (?:hai|ek|do|[0-9]))\b|मेरे पास (?:एक|दो|[0-9])",
            s,
        )
    ):
        return
    same = old.get("stage") == "near_me"
    direction = bool(ROUTE.search(s))
    picks = [i for i, pat in enumerate(ORDINALS) if re.search(pat, s)]
    if same and not NEAR.search(s):
        if not (
            direction
            or picks
            or re.search(r"कितनी दूर|how far|distance|kitn[ai] door", s)
        ):
            return
        if len(picks) > 1 or re.search(
            r"\b(?:[4-9]|\d\d+|fourth|fifth|last|four|five)\b|चौथ|पाँचव", s
        ):
            return {**old, "nearby": True, "pick": -1, "follow": True}
        return {
            **old,
            "pick": picks[0] if picks else old.get("pick", 0),
            "route": direction,
            "follow": True,
        }
    if not NEAR.search(s):
        return
    if not (
        re.search(r"hospital|हॉस्पिटल|अस्पताल|clinic|क्लिनिक|near ?me|नियर मी", s)
        or cares
        or old
        or re.search(lucknow.EYE_WORD, s)
        or NEAR.fullmatch(s)
    ):
        return
    care = "Eye care" if re.search(lucknow.EYE_WORD, s) else next(iter(cares), "")
    inherit = old and not care and not re.search(r"hospital|हॉस्पिटल|अस्पताल", s)
    if inherit:
        care = old.get("care", "")
    exam = care == "Eye care" and (
        re.search(r"test|check|refraction|exam|chashm|जाँच|जांच|टेस्ट|चेक|चश्म", s)
        or (inherit and old.get("guide") == "exam")
    )
    sector = (
        "public"
        if re.search(lucknow.PUBLIC, s)
        else "private"
        if re.search(lucknow.PRIVATE, s)
        else ""
    )
    return {
        "nearby": True,
        "care": care,
        "guide": "exam" if exam else "list",
        "sector": sector,
        "route": direction,
        "pick": 0,
    }
