"""Short spoken choices. Newlines separate independently recorded public phrases."""

from .lucknow_data import FACILITIES

PROMPTS = {
    "exam": (
        "For an eye test in Lucknow, these centres list routine exams or glasses checks.",
        "लखनऊ में आँखों की जाँच या चश्मे का नंबर जाँचने के लिए ये विकल्प हैं।",
        "लखनऊ में आई टेस्ट या चश्मे का नंबर चेक कराने के लिए ये ऑप्शन हैं।",
    ),
    "list": (
        "Here are some options in Lucknow.",
        "लखनऊ में कुछ विकल्प ये हैं।",
        "लखनऊ में ये ऑप्शन हैं।",
    ),
    "fallback": (
        "I couldn't verify this test in that area. Call these eye centres to check.",
        "इस इलाके में इस जाँच की पुष्टि नहीं हुई। इन नेत्र केंद्रों से फ़ोन पर पूछें।",
        "इस एरिया में टेस्ट कन्फर्म नहीं है। इन आई सेंटर्स को कॉल करके पूछें।",
    ),
    "pick": (
        "Say a name, number or area.",
        "नाम, विकल्प का नंबर या इलाका बताइए।",
        "नाम, ऑप्शन नंबर या एरिया बताइए।",
    ),
    "next": (
        "Say a number, an area, or more options.",
        "विकल्प का नंबर, इलाका या और विकल्प बोलिए।",
        "ऑप्शन नंबर, एरिया या मोर ऑप्शंस बोलिए।",
    ),
    "nearest": (
        "Which area of Lucknow should I check?",
        "लखनऊ में किस इलाके में देखूँ?",
        "लखनऊ में कौन सा एरिया चेक करूँ?",
    ),
    "no_phone": (
        "I don't have a verified phone number. Check the source link.",
        "फ़ोन नंबर की पुष्टि नहीं हुई। स्रोत का लिंक देखें।",
        "फ़ोन नंबर वेरिफाइड नहीं है। लिंक चेक करें।",
    ),
    "phone": ("Phone", "फ़ोन", "फ़ोन नंबर"),
    "address": (
        "See the listed address on screen.",
        "पता स्क्रीन पर देखें।",
        "एड्रेस स्क्रीन पर देखें।",
    ),
    "directory": (
        "This is a directory listing. Confirm the service before travelling.",
        "यह सूची की जानकारी है। आने से पहले सेवा की पुष्टि कर लें।",
        "ये डायरेक्टरी की लिस्टिंग है। पहले सर्विस कन्फर्म कर लें।",
    ),
    "location": (
        "Check the hospital address on ORS before visiting.",
        "जाने से पहले ओ आर एस पर अस्पताल का पता जाँच लें।",
        "विज़िट से पहले ओ आर एस पर एड्रेस चेक करें।",
    ),
    "confirm": (
        "Call to check the department and registration hours before visiting.",
        "जाने से पहले विभाग और पंजीकरण का समय फ़ोन पर पूछें।",
        "जाने से पहले डिपार्टमेंट और रजिस्ट्रेशन टाइम फ़ोन पर चेक करें।",
    ),
}


def label(key, i):
    row = FACILITIES[key]
    name = row["hindi" if i else "name"]
    area = row["area"][int(bool(i))]
    if area not in name and area not in ("Lucknow", "लखनऊ"):
        name += ", " + area
    return name + ("।" if i else ".")


def detail(key, stage, i):
    row = FACILITIES[key]
    title = label(key, i)
    if stage == "phone":
        if row["phone"]:
            return (
                title
                + "\n"
                + PROMPTS["phone"][i]
                + " "
                + " ".join(row["phone"].replace(" ", ""))
                + "."
            )
        return title + "\n" + PROMPTS["no_phone"][i]
    if row["area"][0] == "Lucknow":
        body = PROMPTS["location"][i]
    elif stage == "address":
        body = (
            row["address"] + "."
            if not i
            else (DIRECTIONS.get(key) or PROMPTS["address"][i])
        )
    elif row["directory"]:
        body = PROMPTS["directory"][i]
    elif row["exam"] or key in ("lko-rml", "lko-rajaji"):
        body = row["notes"][int(bool(i))]
    else:
        body = PROMPTS["confirm"][i]
    return title + "\n" + body


DIRECTIONS = {
    "lko-kgmu": "शाह मीना रोड, चौक। पुराने ओपीडी भवन की तीसरी मंज़िल।",
    "lko-rml": "अस्पताल ब्लॉक, विभूति खंड, गोमती नगर।",
    "lko-aliganj": "बी साठ, सेक्टर बी, अलीगंज मेन रोड।",
    "lko-sam": "राणा प्रताप मार्ग, नेशनल पी जी कॉलेज ग्राउंड के पास।",
    "lko-agarwal": "ट्रिनिटी स्क्वायर की पहली मंज़िल, विभूति खंड।",
    "lko-asg-gomti": "एन एच दो, विपुल खंड चार, गोमती नगर।",
    "lko-nirala": "बी चौवन, जे सी होटल के पास, बाँस मंडी।",
    "lko-vrindavan": "दो डी, एन एच एक, वृंदावन योजना, रायबरेली रोड।",
    "lko-rajaji": "ई ब्लॉक, देना बैंक के पास।",
}


def describe(a, i):
    if a["stage"] == "localities":
        if a.get("nearby"):
            return PROMPTS["nearest"][i]
        ids = a["ids"]
        return "\n".join(
            [
                PROMPTS[a["guide"]][i],
                *(label(key, i) for key in ids[:3]),
                PROMPTS["next" if len(ids) > 3 else "pick"][i],
            ]
        )
    return detail(a["ids"][0], a["stage"], i)
