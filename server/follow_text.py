"""Fixed, localised replies built from the current authorised record."""

from datetime import datetime

from .answers import MONTHS
from .follow import HELPERS


def describe(a, i):
    def say(en, hi, mix):
        return (en, hi, mix)[i]

    def at(iso):
        d = datetime.fromisoformat(iso)
        if not i:
            return d.strftime("%-d %B at %-I:%M %p")
        part = (
            "सुबह"
            if d.hour < 12
            else "दोपहर"
            if d.hour < 17
            else "शाम"
            if d.hour < 20
            else "रात"
        )
        return f"{d.day} {MONTHS[d.month - 1]} को {part} {d.hour % 12 or 12}:{d.minute:02} बजे"

    stage = a["stage"]
    sms = a["topic"] == "reminder"
    if stage == "pick":
        choices = "। " if i else ". "
        return say(
            "Which visit? ", "कौन सी मुलाकात? ", "कौन सी अपॉइंटमेंट? "
        ) + choices.join(f"{n}. {at(v['starts'])}" for n, v in enumerate(a["items"], 1))
    if stage == "choose":
        return say(
            "I need separate permission for each. Which comes first, a reminder or a pickup pass?",
            "दोनों के लिए अलग अनुमति चाहिए। पहले संदेश या लेने आने का पास?",
            "दोनों के लिए अलग परमिशन चाहिए। पहले रिमाइंडर या पिकअप पास?",
        )
    if stage == "lead":
        warning = (
            say("That time won’t work. ", "वह समय सही नहीं है। ", "वो टाइम सही नहीं है। ")
            if a.get("invalid")
            else ""
        )
        return warning + say(
            "How long before the visit should I text you? Try thirty minutes or one hour.",
            "मुलाकात से कितनी देर पहले संदेश भेजूँ? तीस मिनट या एक घंटा?",
            "विज़िट से कितनी देर पहले रिमाइंडर चाहिए? तीस मिनट या एक घंटा?",
        )
    if stage == "helper":
        return say(
            "Which verified helper can see the gate and pickup time once? Say Kavya Rao or Dev Singh.",
            "दरवाज़ा और लेने का समय एक बार किसे दिखाऊँ? काव्या राव या देव सिंह?",
            "गेट और पिकअप टाइम एक बार किस हेल्पर को दिखाऊँ? काव्या राव या देव सिंह?",
        )
    if stage == "offer":
        if a.get("remove"):
            if sms:
                return say(
                    "Cancel this reminder? Your appointment will stay booked.",
                    "संदेश बंद कर दूँ? आपकी मुलाकात तय रहेगी।",
                    "रिमाइंडर कैंसल करूँ? आपकी बुकिंग रहेगी।",
                )
            return say(
                "Revoke this unused pass? The helper will lose access.",
                "यह पास रद्द करूँ? सहायक इसे नहीं खोल पाएँगे।",
                "पिकअप पास रद्द करूँ? हेल्पर का ऐक्सेस हट जाएगा।",
            )
        when = at(a["due"])
        if sms:
            digits = " ".join(a["target"][-4:])
            return say(
                f"For your visit on {at(a['visit']['starts'])}, send a test SMS to the number ending in {digits} on {when}?",
                f"{at(a['visit']['starts'])} की मुलाकात के लिए {when} परीक्षण संदेश भेजूँ? नंबर के आखिरी अंक हैं {digits}।",
                f"{at(a['visit']['starts'])} की विज़िट के लिए {when} टेस्ट एस एम एस भेजूँ? नंबर के लास्ट डिजिट हैं {digits}।",
            )
        who = HELPERS[a["helper"]][2 if i else 1]
        return say(
            f"Let {who} see Gate 2 and the pickup time, {when}, just once?",
            f"क्या {who} को केवल गेट दो और लेने का समय, {when}, एक बार दिखाऊँ?",
            f"क्या {who} को सिर्फ़ गेट दो और पिकअप टाइम, {when}, एक बार दिखाऊँ?",
        )
    if stage == "scheduled":
        when = at(a["due"])
        return say(
            f"Your test SMS is scheduled for {when}. It hasn’t been delivered yet.",
            f"{when} का संदेश तय है। अभी भेजा नहीं गया है।",
            f"{when} के लिए रिमाइंडर सेट है। डिलीवरी अभी बाकी है।",
        )
    if stage == "active":
        who = HELPERS[a["helper"]][2 if i else 1]
        return say(
            f"The pass is ready for {who}. It expires on {at(a['expires'])}.",
            f"{who} का पास बन गया है। यह {at(a['expires'])} तक मान्य है।",
            f"{who} का पिकअप पास रेडी है। ये {at(a['expires'])} तक वैलिड है।",
        )
    return say(
        *{
            "declined": ("Nothing changed.", "कोई बदलाव नहीं हुआ।", "कोई चेंज नहीं हुआ।"),
            "empty": (
                "I couldn’t verify a matching upcoming appointment.",
                "ऐसी कोई आगामी मुलाकात सत्यापित नहीं हुई।",
                "मैचिंग अपॉइंटमेंट वेरिफ़ाई नहीं हुई।",
            ),
            "none": (
                "There’s no matching request for this visit.",
                "इस मुलाकात के लिए ऐसा अनुरोध नहीं है।",
                "इस विज़िट के लिए ऐसी कोई रिक्वेस्ट नहीं है।",
            ),
            "changed": (
                "That offer changed or expired. Please check the visit and ask again.",
                "वह प्रस्ताव बदल गया या समय निकल गया। मुलाकात जाँचकर फिर पूछें।",
                "ऑफ़र बदल गया या एक्सपायर हो गया। विज़िट चेक करके फिर पूछें।",
            ),
            "superseded": (
                "This permission ended. Check your latest appointment before setting it up again.",
                "यह अनुमति समाप्त हुई। फिर से अनुमति देने से पहले नई मुलाकात जाँचें।",
                "परमिशन खत्म हुई। लेटेस्ट बुकिंग चेक करके फिर सेट करें।",
            ),
            "cancelled": (
                "The reminder is cancelled. Your appointment hasn’t changed.",
                "संदेश रद्द हुआ। मुलाकात नहीं बदली।",
                "रिमाइंडर कैंसल हुआ। अपॉइंटमेंट वही है।",
            ),
            "delivered": (
                "Your reminder reached the test inbox.",
                "संदेश परीक्षण इनबॉक्स में पहुँच गया।",
                "रिमाइंडर टेस्ट इनबॉक्स में डिलीवर हो गया।",
            ),
            "failed": (
                "The test message failed after three attempts. Please set a new reminder.",
                "तीन प्रयास के बाद भी संदेश नहीं पहुँचा। फिर से समय तय करें।",
                "तीन बार कोशिश की। मैसेज नहीं पहुँचा। नया रिमाइंडर सेट करें।",
            ),
            "revoked": (
                "The pass was revoked. It won’t open.",
                "पास रद्द हो गया। अब यह नहीं खुलेगा।",
                "पास रद्द हो गया। अब ऐक्सेस नहीं है।",
            ),
            "used": (
                "Already viewed once. I can’t erase what the helper saw.",
                "सहायक एक बार देख चुके हैं। देखी गई जानकारी मिटाई नहीं जा सकती।",
                "हेल्पर एक बार देख चुके हैं। देखी हुई डिटेल्स हट नहीं सकतीं।",
            ),
            "expired": (
                "The pickup pass expired.",
                "पास की अवधि समाप्त हुई।",
                "पिकअप पास एक्सपायर हो गया।",
            ),
            "pending": (
                "I couldn’t verify the receipt. Check status before trying again.",
                "रसीद की पुष्टि नहीं हुई। फिर से कोशिश करने से पहले स्थिति जाँचें।",
                "रसीद वेरिफ़ाई नहीं हुई। पहले स्टेटस चेक करें।",
            ),
        }[stage]
    )
