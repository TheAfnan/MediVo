"""Filter by stated needs, never infer a ranking, live availability or distance."""

import re

from .intake import norm
from .lucknow_data import CITY, EYE, FACILITIES

CITY_WORD = r"\b(?:lucknow|lucknau|lakh?na[uo]w?|lko)\b|लख[नण]ऊ|लख[नण]उ|लखनौ|लखनऊ|लख नऊ"


def hearing_variants(text):
    # These sound-alikes are only useful in hospital or eye-care context.
    # Never rewrite a name, a number, a decision, or an unrelated sentence.
    if not re.search(
        r"आ[इईँं]|आंख|अस्पताल|हॉस्पिटल|चश्म|नज़र|\b(?:eyes?|hospital|clinic|vision|i test|opd)\b",
        text,
        re.IGNORECASE,
    ):
        return text
    text = re.sub(r"(?<!\S)ल[कख]्?न(?:ोव|ूव|ौ|ो|ऊ|उ)(?=\s|$|[।?,!.])", "लखनऊ", text)
    text = re.sub(r"\bluck now\b", "Lucknow", text, flags=re.IGNORECASE)
    if re.search(CITY_WORD, text, re.IGNORECASE):
        text = re.sub(r"आ[इई] (?:तेस्त|टेस्?त|टेश्ट|टेस|टिस्ट)(?=\s|$|[।?,!.])", "आई टेस्ट", text)
        text = re.sub(r"(आँखों की|आंखों की) जाज(?=\s|$|[।?,!.])", r"\1 जाँच", text)
    return text


EYE_WORD = r"\b(?:eyes?|eyesight|optometry|refraction|ophthal\w*|vision|chashm\w*|chasm\w*|nazar|najar|aankh\w*|ankh\w*)\b|\bi (?:test|check ?up)\b|[आअ]ई ?(?:टेस्ट|टैस्ट|टेस्|चेक|हॉस्पिटल|केयर|एग्जाम|क्यू)|आइ ?(?:टेस्ट|चेक|हॉस्पिटल)|आँख|आंख|नेत्र|चश्म|नज़?र|दृष्टि|विज़?न"
EXAM = r"test|check|power|refraction|glasses|spectacl|exam|chashm|chasm|vision|nazar|najar|best|achh|acch|kaun|kons|ज[ा][ंँ]च|टेस्ट|टेस्त|टैस्ट|चेक|दिखा[नऊ]|चश्म|नज़?र|बेहतर|बेस्ट|अच्छ|कौन|पावर|आँखों का नंबर"
PUBLIC = r"\b(?:govt|government|sarkari|sarkaari|public hospital)\b|सरकारी|गवर्नमेंट"
PRIVATE = r"\bprivate\b|प्राइवेट|निजी"
ALL = r"\b(?:all|every|sabhi|saare|sare|sab)\b|सभी|सारे|सब अस्पताल"
MORE = r"(?:more(?: options| hospitals)?|next(?: options| hospitals)?|show more|aur(?: dikhao| batao| options?)?|और(?: विकल्प| बताओ| बताइए| दिखाओ| ऑप्शन| हॉस्पिटल)?|अगले विकल्प|मोर ऑप्शं?स)"
NEAR = r"\b(?:nearest|near me|nearby|paas|aas ?paas|nazdeek|closest)\b|पास में|आस ?पास|नज़?दीक|नियर मी"
PHONE = r"phone|contact|helpline|call|फ़ोन|फोन|संपर्क|कॉल|मोबाइल"
ADDRESS = r"address|location|where|pata\b|kaha+n?\b|(?:^| )पता|कहाँ|कहां|लोकेशन|एड्रेस"
EXTRA_CARE = {
    "Cardiology": r"\b(?:cardiac|cardio\w*|heart|dil)\b|हृदय|दिल का|दिल की|हार्ट|कार्डियोलॉजी",
    "Dermatology": r"\b(?:dermat\w*|skin|twacha)\b|त्वचा|स्किन|चर्म रोग",
    "Paediatrics": r"\b(?:pa?ediatr\w*|children|kids|child|bachch?on?)\b|बच्चों|बाल रोग|पीडियाट्र",
    "Nephrology": r"\b(?:nephro\w*|kidneys?|gurda|gurde)\b|किडनी|गुर्दे|नेफ्रोलॉजी",
    "ENT": r"\bent\b|ई एन टी|नाक कान|कान नाक",
    "Orthopaedics": r"ortho|हड्डी|हड्डियों|ऑर्थो",
    "Women's health": r"maternity|women|gynaec|gynec|महिला|प्रसूति|मैटरनिटी",
    "Cancer care": r"cancer|oncology|कैंसर",
    "Urology": r"urology|यूरोलॉजी",
}
# Strong names can be spoken before giving a city. Other names use local context.
BRANDS = {
    "kgmu": r"\bk ?g ?m ?u\b|king george|के ?जी ?एम ?यू|किंग जॉर्ज|केजीएमयू",
    "rml": r"\br ?m ?l(?:ims)?\b|lohia|लोहिया|आर ?एम ?एल",
    "sgpgi": r"\bs ?g ?p ?g ?i(?:ms)?\b|एस ?जी ?पी ?जी ?आई|संजय गांधी|sanjay gandhi",
    "aliganj|rajaji": r"\beye ?q\b|\bi q\b|आई ?क्यू|आइ ?क्यू",
    "sam": r"\bsam (?:eye|hospital)|cent(?:er|re) for (?:sight|site)|सैम आई|सेंटर (?:फॉर|फ़ॉर|फोर) साइट",
    "agarwal": r"agarw|aggarw|अग्रवाल|अगरवाल",
    "nirala|asg-gomti": r"\ba ?s ?g\b|garg ophthalmic|ए ?एस ?जी|गर्ग नेत्र",
    "sun-gomti|sun-alambagh": r"sun ?eye|सन आई",
    "vrindavan": r"lucknow eye cent(?:er|re)|लखनऊ आई सेंटर",
    "civil": r"civil hospital|सिविल अस्पताल|सिविल हॉस्पिटल",
    "apollomedics": r"apollo ?medics|अपोलो ?मेडिक्स",
    "max": r"\bmax\b|मैक्स",
    "chandan": r"chandan|चंदन",
    "regency": r"regency|रीजेंसी",
    "medanta": r"medanta|मेदांता",
    "charak": r"charak|चरक",
    "cloudnine": r"cloud ?nine|क्लाउड नाइन",
    "rlb": r"rani laxmi|rani lakshmi|रानी लक्ष्मी",
    "health-city": r"health ?city trauma|हेल्थ सिटी ट्रॉमा",
}
AREA_VARIANTS = {
    "Gomti Nagar": r"gomati ?nagar|गोमतीनगर|गोमति नगर|विभूति खंड|vibhuti khand",
    "Chowk": r"chauk|चौक",
    "Hazratganj": r"hazrat ?ganj|हजरत ?गंज|हज़रत ?गंज",
    "Vrindavan Yojana": r"vrindavan|वृंदावन|वृन्दावन",
    "Rajajipuram": r"rajaji ?puram|राजाजी ?पुरम",
    "Aliganj": r"ali ?ganj|अली ?गंज",
    "Ashiyana": r"a+shi+yana|a+shiana|आशियाना",
}


def phrase(s, word):
    return bool(
        re.search(
            r"(?<![\w\u0900-\u097f])"
            + re.escape(word.casefold()).replace(r"\ ", r"\s*")
            + r"(?![\w\u0900-\u097f])",
            s,
        )
    )


AREAS = dict(row["area"] for row in FACILITIES.values() if row["area"][0] != CITY)
# Resolve a complete directory label before interpreting fragments of a name
# such as "Eye", "Garg" or "Care" as separate service or area preferences.
CITY_LABELS = {
    label: key
    for key, row in FACILITIES.items()
    for city in ("lucknow", "लखनऊ")
    for name in (norm(row["name"]), norm(row["hindi"]))
    for label in (f"{city} {name}", f"{name} {city}")
}


def locality(s):
    found = [
        name
        for name, hi in AREAS.items()
        if phrase(s, name)
        or phrase(s, hi)
        or (name in AREA_VARIANTS and re.search(AREA_VARIANTS[name], s))
    ]
    if "Gomti Nagar Extension" in found and "Gomti Nagar" in found:
        found.remove("Gomti Nagar")
    return found


def brands(s):
    groups = [
        ["lko-" + k for k in keys.split("|")]
        for keys, pattern in BRANDS.items()
        if re.search(pattern, s)
    ]
    if groups:
        return groups
    # Look up exact additional directory names and distinctive local aliases.
    matches = []
    for key, row in FACILITIES.items():
        alias = key[4:].replace("-", " ")
        if (
            phrase(s, row["name"])
            or phrase(s, row["hindi"])
            or (
                len(alias) >= 5
                and alias
                not in (
                    "aliganj",
                    "nirala",
                    "vrindavan",
                    "rajaji",
                    "cancer",
                    "ashiyana",
                    "health city",
                )
                and phrase(s, alias)
            )
        ):
            matches.append(key)
    return [matches] if matches else []


def active(s, cities, old, cares):
    if cities:
        return CITY in cities
    if old.get("city") == CITY:
        return True
    if re.search(BRANDS["kgmu"] + "|" + BRANDS["sgpgi"], s):
        return True
    return bool(
        (cares or re.search(EYE_WORD + r"|hospital|अस्पताल|हॉस्पिटल", s)) and locality(s)
    )


def select(s, a, old, cares, choice, booking, online):
    """Resolve the local directory without ever touching the demo calendar."""
    a["city"] = CITY
    prev = old.get("ids", [])
    local = old.get("city") == CITY
    groups = brands(s)
    areas = locality(s)
    if len(groups) > 1 or len(areas) > 1:
        return "clarify"
    kind = cares[0] if cares else ""
    area = areas[0] if areas else ""
    govt, private = bool(re.search(PUBLIC, s)), bool(re.search(PRIVATE, s))
    if govt and private:
        govt = private = False
    fresh = bool(re.search(CITY_WORD, s))
    reset = bool(re.search(ALL, s))
    exam = bool(re.search(EXAM, s))
    phone = bool(re.search(PHONE, s) or (not kind and re.search(r"number|नंबर|नम्बर", s)))
    if choice is None and prev and not (groups or areas or fresh or kind):
        for n, word in enumerate(
            (
                r"first|pehl[ae]|पहल[ाेी]",
                r"second|doosr[ae]|dusr[ae]|दूसर[ाेी]",
                r"third|teesr[ae]|तीसर[ाेी]",
            )
        ):
            if re.search(r"(?:^| )(?:" + word + r")(?: |$)", s):
                choice = n
                break
    if choice is not None and (groups or areas or fresh or kind or govt or private):
        choice = None
    if choice is not None and len(prev) == 1 and not re.search("option|विकल्प|ऑप्शन", s):
        choice = None
    if (
        local
        and prev
        and not (
            kind
            or area
            or fresh
            or reset
            or groups
            or govt
            or private
            or re.search(NEAR, s)
        )
    ):
        if choice is not None:
            if choice >= len(prev):
                return "clarify"
            ids = [prev[choice]]
        elif re.fullmatch(MORE, s) and len(prev) > 3:
            ids = prev[3:] + prev[:3]
        else:
            ids = prev
        if len(ids) > 1:
            a.update(
                ids=ids,
                care=old.get("care", ""),
                guide=old.get("guide", "list"),
                area=old.get("area", ""),
            )
            if old.get("sector"):
                a["sector"] = old["sector"]
            if old.get("booking") or booking:
                a["booking"] = True
            return "localities"
    else:
        if (
            not kind
            and not (fresh or groups or reset)
            and (
                old.get("stage") in ("localities", "browse")
                or (old.get("guide") == "exam" and (area or govt or private))
            )
        ):
            kind = old.get("care", "")
        if (
            not area
            and local
            and not (fresh or groups or reset)
            and old.get("stage") == "localities"
            and not old.get("nearby")
        ):
            area = old.get("area", "")
        if (
            not (govt or private or fresh or reset or groups)
            and local
            and old.get("stage") == "localities"
        ):
            govt = old.get("sector") == "public"
            private = old.get("sector") == "private"
        if govt or private:
            a["sector"] = "public" if govt else "private"
        exam = (
            kind == EYE
            and not (reset or groups)
            and (exam or (not fresh and old.get("guide") in ("exam", "fallback")))
        )
        ids = [
            k
            for k, r in FACILITIES.items()
            if (not groups or k in groups[0])
            and (
                not area
                or area == r["area"][0]
                or (area == "Gomti Nagar" and r["area"][0] == "Gomti Nagar Extension")
            )
            and (not kind or r["care"] == kind or kind in r["services"])
            and (not govt or r["public"])
            and (not private or (not r["public"] and not r["directory"]))
        ]
        if not ids:
            return "missing"
        a.update(guide="list", area=area)
        if not (kind or groups or area):
            # Start a city-wide search with general hospitals across town.
            ids.sort(key=lambda k: k not in ("lko-kgmu", "lko-rml", "lko-sgpgi"))
        if exam:
            candidates = [k for k in ids if FACILITIES[k]["exam"]]
            a["guide"] = "exam" if candidates else "fallback"
            ids = candidates or ids
        if re.search(NEAR, s) and not area and not groups and len(ids) > 1:
            a["nearby"] = True
    a.update(ids=ids, care=kind)
    if len(ids) > 1:
        if booking:
            a["booking"] = True
        return "localities"
    key = ids[0]
    a["care"] = kind or FACILITIES[key]["care"]
    if booking or (
        old.get("booking")
        and old.get("stage") == "localities"
        and not fresh
        and not phone
    ):
        a["booking"] = True
        return "portal" if key in online else "onsite"
    if phone:
        return "phone"
    if re.search(ADDRESS, s) and not (exam or kind):
        return "address"
    return "detail"
