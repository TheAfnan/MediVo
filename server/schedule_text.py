"""Spoken and visual appointment details come from the same offer or receipt."""

from datetime import datetime

from .answers import MIX_TITLES, MONTHS
from .catalog import PROVIDERS, SERVICES


def describe(state, i):
    def say(en, hi, mix):
        return (en, hi, mix)[i]

    a = state["answer"]
    stage = a["stage"]
    old = a.get("old")
    new = a.get("slot")
    notice = a.get("notice")
    prefix = (
        say("That offer changed. ", "वह समय अब बदल गया है। ", "पिछला स्लॉट बदल गया है। ")
        if notice
        else ""
    )
    if stage == "service":
        return say(
            "Which visit should I book? Choose a scan, review, eye consultation or dental visit.",
            "कौन सी मुलाकात चाहिए? स्कैन, दोबारा जाँच, नेत्र परामर्श या दाँतों की जाँच?",
            "स्कैन, रिव्यू, आई कंसल्टेशन या डेंटल चेकअप में से कौन सा बुक करना है?",
        )
    if stage == "date":
        return (
            say(
                "Choose a date within the next 30 days.",
                "अगले तीस दिनों में कोई तारीख़ चुनिए।",
                "अगले तीस दिनों की कोई डेट चुनिए।",
            )
            if a.get("invalid")
            else say(
                "Which day works for you?",
                "आप किस दिन आना चाहेंगे?",
                "किस दिन का स्लॉट चाहिए?",
            )
        )
    if stage == "doctor":
        return say(
            "Do you mean Dr. Nisha Patel or Dr. Neha Patel?",
            "डॉक्टर निशा पटेल या डॉक्टर नेहा पटेल?",
            "डॉक्टर निशा पटेल या डॉक्टर नेहा पटेल?",
        )
    if stage == "unsupported":
        return say(
            "That service or doctor isn’t listed for this visit. Try another name.",
            "यह सेवा या डॉक्टर सूची में नहीं है। दूसरा नाम बताइए।",
            "ये सर्विस या डॉक्टर लिस्ट में नहीं है। दूसरा नाम बताइए।",
        )
    if stage == "absent":
        return say(
            "I found no matching upcoming appointment. Nothing has changed.",
            "ऐसी कोई आगामी मुलाकात नहीं मिली। कोई बदलाव नहीं हुआ।",
            "ऐसी कोई अपॉइंटमेंट नहीं मिली। कुछ भी चेंज नहीं हुआ।",
        )
    if stage == "changed":
        return say(
            "This appointment changed. Check your visits before trying again.",
            "यह मुलाकात बदल गई है। अपनी सूची दोबारा देखें।",
            "ये अपॉइंटमेंट बदल गई है। लिस्ट चेक करें।",
        )
    if stage == "empty":
        return say(
            "No open time matches. Try another date or time.",
            "इस समय जगह नहीं है। दूसरी तारीख़ या समय बताइए।",
            "इस टाइम पर स्लॉट नहीं है। कोई और डेट या टाइम बताइए।",
        )
    if stage == "declined":
        return say(
            "I made no changes.", "कोई बदलाव नहीं किया गया।", "कोई चेंज नहीं किया है।"
        )
    if stage == "obsolete":
        return say(
            "This record has since changed. Check your appointments for the latest details.",
            "इसके बाद समय बदला है। अपनी मुलाकातों की सूची देखें।",
            "इसके बाद रिकॉर्ड बदल गया। अपनी अपॉइंटमेंट लिस्ट देखें।",
        )
    if stage == "pending":
        return say(
            "I can’t verify the result yet. Check the status before trying again.",
            "अभी पुष्टि नहीं हो सकी। दोबारा कोशिश से पहले स्थिति जाँचें।",
            "अभी वेरिफ़ाई नहीं हुआ। पहले स्टेटस चेक करें।",
        )
    if stage == "blocked":
        if a.get("trip"):
            return say(
                "No opening fits. I kept your visit and alerted staff. Say private swap to look for an exchange.",
                "कोई समय खाली नहीं है। पुराना समय रखा और कर्मचारियों को बताया है। चाहें तो अदला बदली कहें।",
                "स्लॉट नहीं मिला। बुकिंग वही है और स्टाफ़ को बताया है। चाहें तो प्राइवेट स्वैप बोलें।",
            )
        return say(
            "I couldn’t verify a suitable opening. No changes made. I’ve asked staff for help.",
            "उपयुक्त समय की पुष्टि नहीं हुई। कोई बदलाव नहीं हुआ। स्टाफ़ को बताया है।",
            "स्लॉट वेरिफ़ाई नहीं हुआ। कोई चेंज नहीं किया। स्टाफ़ को बताया है।",
        )

    def at(v):
        dt = datetime.fromisoformat(v["starts"])
        if not i:
            return dt.strftime("%-d %B at %-I:%M %p")
        return (
            f"{dt.day} {MONTHS[dt.month - 1]} को "
            + ("सुबह" if dt.hour < 12 else "दोपहर")
            + f" {dt.hour % 12 or 12}:{dt.minute:02} बजे"
        )

    def title(v):
        key = v["service"]
        return MIX_TITLES[key] if i == 2 else SERVICES[key][0][i]

    if stage == "choose":
        variants = ", ".join(title(v) + " " + at(v) for v in a["items"][:3])
        return (
            say(
                "Which visit? Say its number. ",
                "कौन सी मुलाकात? उसका क्रमांक बताएँ। ",
                "कौन सी अपॉइंटमेंट? उसका नंबर बोलिए। ",
            )
            + variants
        )
    if stage == "times":
        items = ", ".join(at(v) for v in a["options"][:3])
        return (
            (
                say(
                    "That time isn’t available. ",
                    "वह समय खाली नहीं है। ",
                    "वो स्लॉट खाली नहीं है। ",
                )
                if a.get("unavailable")
                else ""
            )
            + say(
                "Choose an option by number. ",
                "विकल्प का क्रमांक बताइए। ",
                "ऑप्शन का नंबर बताइए। ",
            )
            + items
        )
    v = new or old
    name = title(v)
    target = at(v)
    former = at(old) if old else ""
    who = PROVIDERS.get(v["clinician"], ["Imaging", "इमेजिंग विभाग"])[int(i > 0)]
    if stage == "saved":
        if not new:
            return say(
                f"Cancelled your {name.lower()} on {target}.",
                f"{target} की मुलाकात रद्द हो गई है।",
                f"{target} का {name} कैंसल हो गया है।",
            )
        return say(
            f"Your {name.lower()} is {'rescheduled' if old else 'booked'} for {target}. Room {v['room']}.",
            f"मुलाकात की पुष्टि हुई। {name}, {target}। कमरा {v['room']}।",
            f"{name} की बुकिंग कन्फर्म है। {target}, रूम {v['room']}।",
        )
    if stage == "kept":
        return say(
            f"Your current review fits. The estimated boarding margin is {a['margin']} minutes. No change needed.",
            f"पुराना समय ठीक है। बस के लिए अनुमानित {a['margin']} मिनट अतिरिक्त हैं।",
            f"मौजूदा रिव्यू ठीक है। करीब {a['margin']} मिनट एक्स्ट्रा हैं।",
        )
    team = f"with {who}" if v["clinician"] in PROVIDERS else "in the imaging department"
    if not new:
        return prefix + say(
            f"Cancel your {name.lower()} on {target} {team}? Say confirm to release it, or no to keep it.",
            f"{name}, {former}। क्या इसे रद्द करना है? हाँ या नहीं कहें।",
            f"{target} का {name} कैंसल करना है? कन्फर्म या नहीं बोलें।",
        )
    if i == 1:
        name = name.replace("आँखों का स्कैन", "आँखों के स्कैन")
    if old:
        line = say(
            f"Move your {name.lower()} from {former} to {target}, {team}?",
            f"{name} का समय {former} से बदलकर {target} करें? {who}।",
            f"{name} को {former} से {target} पर शिफ्ट करें? {who}।",
        )
    else:
        where = f"{who} के साथ" if v["clinician"] in PROVIDERS else f"{who} में"
        line = say(
            f"Shall I book your {name.lower()} on {target}, {team}?",
            f"{name} के लिए {target}, {where} समय खाली है। क्या मैं ये समय तय कर दूँ?",
            f"{name} के लिए {target}, {where} स्लॉट खाली है। क्या मैं बुक कर दूँ?",
        )
    if a.get("trip"):
        line += say(
            f" An estimated {a['margin']} minutes to spare after boarding time.",
            f" बस के लिए करीब {a['margin']} मिनट अतिरिक्त हैं।",
            f" बोर्डिंग के बाद करीब {a['margin']} मिनट एक्स्ट्रा हैं।",
        )
    return (
        prefix
        + line
        + say(" Say confirm or no.", " हाँ या नहीं कहें।", " कन्फर्म या नहीं बोलें।")
    )
