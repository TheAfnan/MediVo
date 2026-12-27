"""Generate read-backs entirely from the patient's own view."""

from datetime import datetime

from .answers import MONTHS
from .catalog import PROVIDERS, SERVICES


def describe(a, i):
    def say(en, hi, mix):
        return (en, hi, mix)[i]

    def clock(value):
        h, m = map(int, value.split(":"))
        if i == 0:
            return f"{h % 12 or 12}:{m:02} {'AM' if h < 12 else 'PM'}"
        return (
            "सुबह " if h < 12 else "दोपहर " if h < 16 else "शाम "
        ) + f"{h % 12 or 12}:{m:02} बजे"

    stage = a["stage"]
    if stage == "absent":
        return say(
            "I found no upcoming appointment with a doctor to swap.",
            "डॉक्टर के साथ बदलने योग्य मुलाकात नहीं मिली।",
            "डॉक्टर के साथ स्वैप करने के लिए अपॉइंटमेंट नहीं मिली।",
        )
    if stage == "choose":
        items = ", ".join(
            SERVICES[v["service"]][0][int(i > 0)] + " " + clock(v["starts"][11:16])
            for v in a["items"][:4]
        )
        return (
            say(
                "Which visit? Say the option number. ",
                "कौन सी मुलाकात? क्रमांक बताइए। ",
                "कौन सी अपॉइंटमेंट? ऑप्शन नंबर बोलिए। ",
            )
            + items
        )
    if stage == "busy":
        return say(
            "You already have a search. Open Private swap to manage it.",
            "एक खोज चल रही है। निजी अदला-बदली में उसे देखें।",
            "एक सर्च जारी है। प्राइवेट स्वैप में उसे देखें।",
        )
    if stage == "date":
        return say(
            "A swap must be on the same day. Choose another time or reschedule for a different date.",
            "अदला-बदली उसी दिन की हो सकती है। दूसरी तारीख़ के लिए समय बदलने का विकल्प चुनें।",
            "स्वैप उसी दिन हो सकता है। अलग डेट के लिए रीशेड्यूल करें।",
        )
    if stage == "window":
        return say(
            "What start times work for you? Say morning or lunchtime, or pick a range.",
            "कौन सा समय ठीक रहेगा? सुबह, दोपहर के बारह बजे या अपना समय चुनें।",
            "कौन सा टाइम चाहिए? सुबह, लंच टाइम या अपनी टाइम रेंज चुनें।",
        )
    if stage == "closed":
        return say(
            "This request is closed. No swap was made.",
            "यह अनुरोध बंद है। अदला-बदली नहीं हुई।",
            "रिक्वेस्ट बंद है। स्वैप नहीं हुआ।",
        )
    if stage == "expired":
        return say(
            "The request expired. Nobody was moved by this swap.",
            "समय समाप्त हुआ। अदला-बदली नहीं हुई।",
            "रिक्वेस्ट एक्सपायर हुई। स्वैप नहीं हुआ।",
        )
    if stage == "blocked":
        return say(
            "The clinic cannot offer a private swap for this visit. Your booking is unchanged.",
            "इस मुलाकात की अदला-बदली उपलब्ध नहीं है। समय नहीं बदला।",
            "इस विज़िट पर स्वैप उपलब्ध नहीं है। बुकिंग वही है।",
        )
    if stage == "obsolete":
        return say(
            "Your appointment has since changed. Check My appointments.",
            "अब समय बदल चुका है। अपनी मुलाकातों की सूची देखें।",
            "अपॉइंटमेंट बदल गई है। अपनी लिस्ट चेक करें।",
        )
    if stage in ("review", "pending"):
        return say(
            "I could not verify both records. Demo staff need to check. Do not try the swap again.",
            "दोनों रिकॉर्ड की पुष्टि नहीं हो सकी। कर्मचारी जाँच करेंगे। फिर से अदला-बदली न करें।",
            "दोनों रिकॉर्ड वेरिफ़ाई नहीं हुए। स्टाफ़ चेक करेगा। स्वैप दोबारा न करें।",
        )
    if stage == "vacancy":
        time = clock(a["opening"]["starts"][11:16])
        return say(
            f"There's a regular opening at {time}. Review it first or narrow your times.",
            f"{time} सामान्य समय खाली है। इसे देखें या समय सीमा बदलें।",
            f"{time} स्लॉट खाली है। इसे चेक करें या टाइम रेंज बदलें।",
        )
    if stage == "preferences":
        lo, hi = clock(a["low"]), clock(a["high"])
        return say(
            f"Look for a private swap between {lo} and {hi}? Say yes to search. You will approve the exact time separately.",
            f"{lo} से {hi} तक अदला-बदली की खोज शुरू करें? हाँ कहें। नए समय की सहमति अलग से ली जाएगी।",
            f"{lo} से {hi} तक प्राइवेट स्वैप ढूँढें? हाँ बोलें। नए टाइम का कन्फर्मेशन अलग होगा।",
        )
    if stage == "waiting":
        return say(
            "Searching privately. Your visit stays booked. You can stop the search at any time.",
            "निजी खोज जारी है। आपका समय सुरक्षित है। आप कभी भी खोज रोक सकते हैं।",
            "प्राइवेट सर्च जारी है। आपकी बुकिंग सेफ़ है। सर्च कभी भी रोक सकते हैं।",
        )
    old = a["old"]
    current = clock(old["starts"][11:16])
    target = clock(a["starts"][11:16])
    day = datetime.fromisoformat(old["starts"])
    stamp = day.strftime("%-d %B") if i == 0 else f"{day.day} {MONTHS[day.month - 1]}"
    doctor = PROVIDERS[old["clinician"]][int(i > 0)]
    name = SERVICES[old["service"]][0][int(i > 0)]
    if stage == "offered":
        return say(
            f"Move your {name.lower()} with {doctor} on {stamp} from {current} to {target}? Both patients must agree. Say confirm or no.",
            f"{stamp} को {doctor} के साथ {name} का समय {current} से {target} करें? दोनों की सहमति ज़रूरी है। हाँ या नहीं कहें।",
            f"{stamp} को {doctor} के साथ {name} का टाइम {current} से {target} पर स्वैप करें? दोनों की सहमति चाहिए। कन्फर्म या नहीं बोलें।",
        )
    if stage == "accepted":
        return say(
            f"You approved {target}. Keep your current time of {current} until both visits are verified.",
            f"आपने {target} के लिए सहमति दी। पुष्टि तक आपका समय {current} ही है।",
            f"आपने {target} अप्रूव किया। वेरिफ़िकेशन तक टाइम {current} ही है।",
        )
    if stage == "verified":
        return say(
            f"Swap verified. Your {name.lower()} with {doctor} is on {stamp} at {target}.",
            f"अदला-बदली की पुष्टि हुई। {doctor} के साथ {name} अब {stamp} को {target} है।",
            f"स्वैप वेरिफ़ाई हो गया। {doctor} के साथ {name} अब {stamp} को {target} है।",
        )
    raise ValueError("Unsupported private swap state")
