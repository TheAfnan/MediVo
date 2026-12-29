"""Spoken forms of server-authored replies. Never used to interpret user input."""

import calendar
import re

from .answers import MONTHS

HI = [
    "शून्य",
    "एक",
    "दो",
    "तीन",
    "चार",
    "पाँच",
    "छह",
    "सात",
    "आठ",
    "नौ",
    "दस",
    "ग्यारह",
    "बारह",
    "तेरह",
    "चौदह",
    "पंद्रह",
    "सोलह",
    "सत्रह",
    "अठारह",
    "उन्नीस",
    "बीस",
    "इक्कीस",
    "बाईस",
    "तेईस",
    "चौबीस",
    "पच्चीस",
    "छब्बीस",
    "सत्ताईस",
    "अट्ठाईस",
    "उनतीस",
    "तीस",
    "इकतीस",
    "बत्तीस",
    "तैंतीस",
    "चौंतीस",
    "पैंतीस",
    "छत्तीस",
    "सैंतीस",
    "अड़तीस",
    "उनतालीस",
    "चालीस",
    "इकतालीस",
    "बयालीस",
    "तैंतालीस",
    "चवालीस",
    "पैंतालीस",
    "छियालीस",
    "सैंतालीस",
    "अड़तालीस",
    "उनचास",
    "पचास",
    "इक्यावन",
    "बावन",
    "तिरपन",
    "चौवन",
    "पचपन",
    "छप्पन",
    "सत्तावन",
    "अट्ठावन",
    "उनसठ",
    "साठ",
]
EN = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
ORDINAL = [
    "zeroth",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
    "eleventh",
    "twelfth",
    "thirteenth",
    "fourteenth",
    "fifteenth",
    "sixteenth",
    "seventeenth",
    "eighteenth",
    "nineteenth",
    "twentieth",
    "twenty-first",
    "twenty-second",
    "twenty-third",
    "twenty-fourth",
    "twenty-fifth",
    "twenty-sixth",
    "twenty-seventh",
    "twenty-eighth",
    "twenty-ninth",
    "thirtieth",
    "thirty-first",
]


def number(n, en):
    if not en:
        return HI[n] if 0 <= n < len(HI) else str(n)
    if 20 <= n <= 60:
        tens = ("", "", "twenty", "thirty", "forty", "fifty", "sixty")[n // 10]
        return tens + (" " + EN[n % 10] if n % 10 else "")
    return EN[n] if 0 <= n < len(EN) else str(n)


def spoken_day(day, month, en):
    if en:
        return calendar.month_name[month] + " " + ORDINAL[day]
    return HI[day] + " " + MONTHS[month - 1] + " को"


def spoken_clock(hour, minute, en):
    h = hour % 12 or 12
    if en:
        if hour == 12 and not minute:
            return "twelve noon"
        if not hour and not minute:
            return "midnight"
        tail = (" oh " if minute < 10 else " ") + number(minute, True) if minute else ""
        period = (
            "in the morning"
            if hour < 12
            else "in the afternoon"
            if hour < 17
            else "in the evening"
            if hour < 21
            else "at night"
        )
        return f"{EN[h]}{tail} {period}"
    part = (
        "रात"
        if hour < 5 or hour >= 20
        else "सुबह"
        if hour < 12
        else "दोपहर"
        if hour < 16
        else "शाम"
    )
    if minute == 30:
        at = {1: "डेढ़", 2: "ढाई"}.get(h, "साढ़े " + HI[h])
    elif minute == 15:
        at = "सवा " + HI[h]
    elif minute == 45:
        at = "पौने " + HI[h % 12 + 1]
    elif minute:
        return f"{part} {HI[h]} बजकर {HI[minute]} मिनट"
    else:
        at = HI[h]
    return f"{part} {at} बजे"


# Match only the calendar and clock formats used by Medivo's answer templates.
# A 24-hour clock can also appear without a period in a numbered visit list.
_EN_MONTHS = list(calendar.month_name)[1:]
_TOKENS = {
    en: re.compile(
        r"(?<!\d)(?P<day>[1-9]|[12]\d|3[01]) (?P<month>"
        + "|".join(_EN_MONTHS if en else MONTHS)
        + (r")(?=\s|[,.?]|$)" if en else r") को")
        + r"|(?P<clock>"
        + (
            r"(?:at )?(?:1[0-2]|[1-9]):[0-5]\d (?:AM|PM)"
            if en
            else r"(?:सुबह|दोपहर|शाम|रात) (?:1[0-2]|[1-9]):[0-5]\d बजे"
        )
        + r"|(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d(?!\d))"
        + r"|(?P<digits>(?<!\d)\d \d \d \d(?!\d))"
    )
    for en in (False, True)
}


def clean(text, en):
    # Expand titles and numbers for the speech model only. Leave visible text,
    # recorded facts, negatives, and the words requesting consent intact.
    text = (
        text.replace("Dr. ", "Doctor ")
        .replace("डॉ. ", "डॉक्टर ")
        .replace("SMS", "S M S")
    )
    text = text.replace("’", "'")
    return re.sub(r"(?<![\d:])\d{1,2}(?![\d:])", lambda m: number(int(m[0]), en), text)


def clock_words(value, en):
    h, m = map(int, re.search(r"(\d+):(\d+)", value).groups())
    if value.endswith(("AM", "PM", "बजे")):
        h = h % 12 + (
            12
            if value.endswith("PM")
            or value.startswith(("दोपहर", "शाम"))
            or (value.startswith("रात") and 6 <= h < 12)
            else 0
        )
    return ("at " if value.startswith("at ") else "") + spoken_clock(h, m, en)


def pieces(text, en):
    """Yield (phrase, trailing pause in ms), retaining entire static prompts."""
    if "\n" in text:
        for line in text.splitlines():
            parts = list(pieces(line, en))
            for idx, (phrase, pause) in enumerate(parts):
                yield phrase, max(pause, 155) if idx == len(parts) - 1 else pause
        return
    end = 0
    for match in _TOKENS[en].finditer(text):
        before = text[end : match.start()].strip()
        if before:
            yield clean(before, en), 130 if before.endswith((".", "।", "?")) else 20
        end = match.end()
        stop = text[end : end + 1]
        if stop and stop in ",.?।":
            end += 1
        pause = 190 if stop in (".", "?", "।") else 85 if stop == "," else 15
        if match["day"]:
            month = (_EN_MONTHS if en else MONTHS).index(match["month"]) + 1
            yield spoken_day(int(match["day"]), month, en), pause
        elif match["clock"]:
            yield clock_words(match[0], en), pause
        else:
            for digit in match["digits"].split():
                yield number(int(digit), en), 95
    if rest := text[end:].strip():
        yield clean(rest, en), 0


def read_aloud(text, en):
    """Full utterance for local synthesis or an out-of-catalogue reply."""

    def expand(match):
        if match["day"]:
            month = (_EN_MONTHS if en else MONTHS).index(match["month"]) + 1
            return spoken_day(int(match["day"]), month, en)
        if match["clock"]:
            return clock_words(match[0], en)
        return ", ".join(number(int(digit), en) for digit in match["digits"].split())

    return clean(_TOKENS[en].sub(expand, text), en)
