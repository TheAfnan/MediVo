"""Generate matching captions and speech only from checked data and fixed templates."""

from datetime import datetime

from .catalog import SERVICES
from .intake import REPLIES

MIX_TITLES = {
    "scan": "आई स्कैन",
    "review": "आई रिव्यू",
    "consult": "आई कंसल्टेशन",
    "dental": "डेंटल चेकअप",
}

BLOCKED = [
    "I couldn’t verify the clinic information. I’ve sent this to demo staff for review.",
    "क्लिनिक की जानकारी की पुष्टि नहीं हुई। अनुरोध डेमो स्टाफ़ को भेज दिया है।",
    "क्लिनिक की डिटेल्स वेरिफ़ाई नहीं हुईं। रिक्वेस्ट डेमो स्टाफ़ को भेज दी है।",
]
STALE = [
    "This information has changed. Ask again to check the latest record.",
    "जानकारी बदल गई है। नई जानकारी के लिए फिर पूछें।",
    "डिटेल्स बदल गई हैं। लेटेस्ट रिकॉर्ड के लिए फिर पूछें।",
]
FOLLOW = [
    "Demo staff have reviewed this request. Ask again to check the current information.",
    "डेमो स्टाफ़ ने अनुरोध देख लिया है। नई जानकारी के लिए फिर पूछें।",
    "डेमो स्टाफ़ ने रिक्वेस्ट चेक कर ली है। लेटेस्ट डिटेल्स के लिए फिर पूछें।",
]
MONTHS = [
    "जनवरी",
    "फ़रवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
]


def message(state):
    index = ("en", "hi", "mix").index(state["lang"])
    local = 0 if not index else 1

    def say(en, hi, mix):
        return (en, hi, mix)[index]

    if state.get("queue") == "resolved":
        return FOLLOW[index]
    if state["reply"] == "hospitals":
        from .hospitals import describe as hospital_description

        return hospital_description(state["answer"], index)
    if state["reply"] == "follow":
        from .follow_text import describe as follow_description

        return follow_description(state["answer"], index)
    if state["reply"] == "swap":
        from .exchange_text import describe as exchange_description

        return exchange_description(state["answer"], index)
    if state["reply"] == "schedule":
        from .schedule_text import describe

        return describe(state, index)
    if state["reply"] in REPLIES:
        return REPLIES[state["reply"]][index]
    if state["reply"] == "blocked":
        return BLOCKED[index]
    if state["reply"] == "stale":
        return STALE[index]
    a = state["answer"]
    f = state["fields"]
    kind = a["kind"]
    if kind == "unmatched":
        return say(
            "I found no matching listing. Which clinic or doctor should I look for?",
            "ऐसा नाम नहीं मिला। कौन सा क्लिनिक या डॉक्टर ढूँढना है?",
            "मुझे ये नाम नहीं मिला। किस क्लिनिक या डॉक्टर को ढूँढूँ?",
        )
    if kind == "choose_doctor":
        return say(
            "Which doctor do you mean, Dr. Nisha Patel or Dr. Neha Patel?",
            "किस डॉक्टर की बात कर रहे हैं, डॉक्टर निशा पटेल या डॉक्टर नेहा पटेल?",
            "कौन से डॉक्टर, निशा पटेल या नेहा पटेल?",
        )
    if kind == "choose_service":
        return say(
            "Which visit do you need instructions for?",
            "आपको किस मुलाकात के निर्देश चाहिए?",
            "किस विज़िट की गाइड चाहिए?",
        )
    if kind == "visits":
        history = f["intent"] == "history"
        if not a["visits"]:
            return (
                say(
                    "I found no matching past visit.",
                    "ऐसी कोई पिछली मुलाकात नहीं मिली।",
                    "कोई पिछली विज़िट नहीं मिली।",
                )
                if history
                else say(
                    "You have no matching confirmed visit.",
                    "इस अनुरोध से मेल खाती कोई तय मुलाकात नहीं मिली।",
                    "कोई मैचिंग कन्फर्म अपॉइंटमेंट नहीं मिली।",
                )
            )
        v = a["visits"][0]
        dt = datetime.fromisoformat(v["starts"])
        title = SERVICES[v["service"]][0][local]
        when = dt.strftime("%-d %B at %-I:%M %p")
        h = (
            f"{dt.day} {MONTHS[dt.month - 1]} को "
            + ("सुबह" if dt.hour < 12 else "दोपहर")
            + f" {dt.hour % 12 or 12}:{dt.minute:02d} बजे"
        )
        if history:
            return say(
                f"Your last completed visit was an {title.lower()} on {when}.",
                f"पिछली मुलाकात {h} हुई थी। सेवा थी {title}।",
                f"आपकी लास्ट विज़िट {h} थी। सर्विस थी {title}।",
            )
        if index == 1:
            title = title.replace("आँखों का स्कैन", "आँखों के स्कैन")
        elif index == 2:
            title = MIX_TITLES[v["service"]]
        return say(
            f"Your {title.lower()} is confirmed for {when}, in Room {v['room']}.",
            f"{title} के लिए आपकी मुलाकात {h}, कमरा {v['room']} में तय है।",
            f"{title} की अपॉइंटमेंट {h}, रूम {v['room']} में कन्फर्म है।",
        )
    rows = a["rows"]
    v = rows[0]
    name, area, room = v["clinic"][local], v["area"][local], v["room"]
    if kind == "guide":
        g = a["guide"]
        title = v["name"][local]
        if index == 1:
            title = title.replace("आँखों का स्कैन", "आँखों के स्कैन")
        elif index == 2:
            title = MIX_TITLES[v["service"]]
        desk = g["desk"]
        intro = say(
            f"For your {title.lower()} at {name}, check in at Desk {desk}, then go to Room {room}.",
            f"{title} के लिए {name} में पहले डेस्क {desk} पर जाएँ। फिर कमरा नंबर {room} में जाएँ।",
            f"{title} के लिए {name} में डेस्क {desk} पर चेक इन करें, फिर रूम {room} में जाएँ।",
        )
        return intro + " " + g["bring"][index]
    if len({r["clinic"][0] for r in rows}) > 1:
        return say(
            "I found Jaipur Eye Clinic and Jaipur Dental Clinic. Which would you like?",
            "जयपुर नेत्र क्लिनिक और जयपुर दंत क्लिनिक मिले। कौन सा चाहिए?",
            "आई क्लिनिक और डेंटल क्लिनिक मिले। किसकी डिटेल्स चाहिए?",
        )
    location = say(
        f"{name} is in {area}.", f"{name}, {area} में है।", f"{name}, {area} में है।"
    )
    if len(rows) > 1:
        return location + say(
            " Which service or doctor are you looking for?",
            " आपको किस सेवा या डॉक्टर की जानकारी चाहिए?",
            " आप किस सर्विस या डॉक्टर के बारे में जानना चाहते हैं?",
        )
    people = ", ".join(person[local] for person in v["providers"].values())
    if people:
        return location + say(
            f" {people}, Room {room}. Please confirm availability with the clinic.",
            f" {people}, कमरा नंबर {room}। उपलब्धता की पुष्टि क्लिनिक से करें।",
            f" {people}, रूम {room}। अवेलेबिलिटी क्लिनिक से कन्फर्म करें।",
        )
    listing = v["department"][local]
    return location + say(
        f" {listing}, Room {room}.",
        f" {listing}, कमरा {room}।",
        f" {listing}, रूम {room}।",
    )
