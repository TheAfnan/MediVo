"""Read-only hospital follow-ups. Browser actions are offered only for the last result set."""

import re

from .hospital_data import FACILITIES

PROMPTS = {
    "near_me": (
        "Allow location to find nearby hospitals on the map. You can ask for directions to the first result.",
        "पास के अस्पताल देखने के लिए लोकेशन की अनुमति दें। आप कह सकते हैं, पहले अस्पताल का रास्ता दिखाओ।",
        "पास के हॉस्पिटल्स देखने के लिए लोकेशन अलाउ करें। फिर बोलें, पहले हॉस्पिटल के डायरेक्शन्स दिखाओ।",
    ),
    "near_option": (
        "Check the hospital on the map. Tap Directions to open the route.",
        "नक्शे पर अस्पताल जाँचें। रास्ते के लिए दिशा का बटन दबाएँ।",
        "मैप पर हॉस्पिटल चेक करें। रूट के लिए डायरेक्शन्स पर टैप करें।",
    ),
    "save_check": (
        "Save this hospital on this device? Say yes or no.",
        "क्या इस अस्पताल को इस डिवाइस पर सहेजें? हाँ या नहीं बोलिए।",
        "इस हॉस्पिटल को इस डिवाइस पर सेव करूँ? हाँ या ना बोलिए।",
    ),
    "skip": (
        "No change to your saved hospitals.",
        "सहेजी गई सूची में कोई बदलाव नहीं हुआ।",
        "सेव्ड लिस्ट में कोई चेंज नहीं हुआ।",
    ),
    "compare": (
        "Here are the first two options.",
        "पहले दो अस्पतालों की तुलना देखिए।",
        "पहले दो ऑप्शंस को कंपेयर कीजिए।",
    ),
    "choose": (
        "Which hospital? Say the option number.",
        "कौन सा अस्पताल? विकल्प का नंबर बताइए।",
        "कौन सा हॉस्पिटल? ऑप्शन नंबर बोलिए।",
    ),
    "save": (
        "Check Saved on this device.",
        "इस डिवाइस पर सहेजे गए अस्पताल देखें।",
        "इस डिवाइस पर सेव्ड सेक्शन देखिए।",
    ),
    "plan": (
        "Choose your arrival time on screen. This is a personal plan only.",
        "स्क्रीन पर पहुँचने का समय चुनें। यह आपकी निजी योजना है।",
        "स्क्रीन पर अराइवल टाइम चुनिए। यह आपका पर्सनल प्लान है।",
    ),
    "map": (
        "Tap directions to check the route in Maps.",
        "रास्ता देखने के लिए दिशा बटन दबाएँ।",
        "मैप्स के लिए डायरेक्शंस पर टैप करें।",
    ),
    "unknown": (
        "Confirm the address with the hospital first.",
        "पहले अस्पताल से पते की पुष्टि करें।",
        "पहले हॉस्पिटल से एड्रेस कन्फर्म करें।",
    ),
    "government": ("Government hospital.", "सरकारी अस्पताल।", "गवर्नमेंट हॉस्पिटल।"),
    "provider": ("Private provider.", "निजी अस्पताल।", "प्राइवेट हॉस्पिटल।"),
    "directory": (
        "Insurer listing. Call to confirm services.",
        "बीमा सूची। फ़ोन पर सेवाएँ पूछें।",
        "इंश्योरेंस लिस्टिंग। सर्विस फ़ोन पर कन्फर्म करें।",
    ),
    "exam": ("Eye exams listed.", "नेत्र जाँच उपलब्ध है।", "आई टेस्ट लिस्टेड है।"),
    "online": ("Booking link available.", "बुकिंग लिंक उपलब्ध है।", "बुकिंग लिंक है।"),
}
# A short, explicit instruction only. No new city, facility or appointment mutation.
CHOICE = [
    r"1|first|pehl[ai]|pahl[ai]|पहल[ाीे]|एक",
    r"2|second|doosr[ai]|dusr[ai]|दूसर[ाीे]|दो",
    r"3|third|teesr[ai]|तीसर[ाीे]|तीन",
]
WORDS = {
    "save": r"save|bookmark|shortlist|सेव|सहेज(?:ें|ो)?|बुकमार्क",
    "map": r"directions?|route|maps?|rasta|raasta|रास्ता|दिशा|मैप|डायरेक्शं?स?",
    "plan": r"plan|प्लान|योजना",
}
FILL = r"my|me|this|that|to|the|for|show|get|a|it|one|hospital|option|visit|trip|please|mujhe|ko|ka|ki|iska|isey|ise|karo|karen|kar|do|lo|dikhao|batao|है|ये|यह|इस|इसका|इसे|को|का|की|करो|करें|कर|दो|लो|रखो|दिखाओ|बताओ|बताइए|अस्पताल|हॉस्पिटल|विकल्प|ऑप्शन|विजिट|विज़िट|मुलाकात|बनाओ|बनाएँ|मुझे|मेरी|मेरा"


def followup(text, old):
    ids = old.get("ids", [])
    if not ids or not all(k in FACILITIES for k in ids):
        return
    if old.get("tool") == "save_check" and len(ids) == 1:
        if re.fullmatch(
            r"पुष्टि करें|(?:yes|haan|han|हा[ँं]?|जी हाँ|जी हां)(?: (?:please|confirm|save|save it|करें|कर दो|कर दीजिए|सेव करो|पुष्टि करें|(?:कन्फर्म|कंफर्म|कन्फ़र्म)(?: करें| करो| कर्दो| कर दो)?|confirm kar do))?",
            text,
        ):
            return "save", ids
        if re.fullmatch(r"no|nope|nahi|nahin|नहीं|नही|ना|मत करो|रहने दो", text):
            return "skip", ids
    # A misheard Hindi verb can also be a hospital name. Ask first, never
    # bookmark on the basis of a homophone. Do not match a name alone.
    if re.fullmatch(
        r"(?:पहला|दूसरा|तीसरा) (?:अस्पताल|हॉस्पिटल) (?:सहज|से करो|से करें|सेव कर)", text
    ):
        n = ["पहला", "दूसरा", "तीसरा"].index(text.split()[0])
        if n < len(ids):
            return "save_check", [ids[n]]
        return "choose", ids
    if re.fullmatch(
        r"(?:compare|तुलना|कंपेयर|कम्पेयर|तुलना करो|तुलना करें|compare karo|कंपेयर करो|कंपेयर करें|compare(?: the)? (?:first (?:two|2)(?: hospitals| options)?|both|options|hospitals)|(?:पहले दो|दोनों)(?: की)?(?: अस्पतालों की)? (?:तुलना|कंपेयर) (?:करो|करें)|pehle (?:do|2) compare karo)",
        text,
    ):
        if len(ids) > 1:
            return "compare", ids[:2]
        return
    tokens = text.split()
    if not tokens or len(tokens) > 10:
        return
    tools = [
        k
        for k, pattern in WORDS.items()
        if any(re.fullmatch(pattern, w) for w in tokens)
    ]
    if len(tools) != 1:
        return
    tool = tools[0]
    # In Hindi "कर दो" ends with a verb, not a selection of option two.
    tokens = re.sub(r"कर दो", "करें", text).split()
    choices = []
    for tok in tokens:
        if re.fullmatch(WORDS[tool], tok):
            continue
        index = next(
            (i for i, pattern in enumerate(CHOICE) if re.fullmatch(pattern, tok)), None
        )
        if index is not None:
            choices.append(index)
        elif not re.fullmatch(FILL, tok):
            return
    if (
        len(choices) > 1
        or (not choices and len(ids) != 1)
        or (choices and choices[0] >= min(len(ids), 3))
    ):
        return "choose", ids
    key = ids[choices[0] if choices else 0]
    if (
        tool == "map"
        and FACILITIES[key].get("area", [""])[0] == FACILITIES[key]["city"]
    ):
        tool = "unknown"
    return tool, [key]


def describe(a, i, routes):
    tool = a["tool"]
    if tool == "choose":
        return PROMPTS["choose"][i]
    lines = [PROMPTS[tool][i]] if tool == "compare" else []
    for k in a["ids"]:
        f = FACILITIES[k]
        lines.append(f["hindi" if i else "name"])
        if tool == "compare":
            if f.get("area"):
                lines.append(f["area"][int(bool(i))])
                kind = (
                    "government"
                    if f.get("public")
                    else "directory"
                    if f.get("directory")
                    else "provider"
                )
                lines.append(PROMPTS[kind][i])
            if f.get("exam"):
                lines.append(PROMPTS["exam"][i])
            if k in routes and routes[k]["kind"] not in ("enquiry", "call"):
                lines.append(PROMPTS["online"][i])
        else:
            lines.append(PROMPTS[tool][i])
    return "\n".join(lines)
