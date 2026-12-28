"""Spoken scripts for Exotel. The build uses only public strings and calendar words."""

from datetime import datetime

from . import catalog, narration
from .answers import MIX_TITLES

# Each group is one complete phrase. Keep key and action in the same recording.
LINES = {
    "welcome": (
        "Welcome to Medivo's demo clinic. For appointments, press one. For clinic directions, press five.",
        "यह मेडिवो का डेमो क्लिनिक है। अपनी मुलाकातों के लिए एक दबाएँ। क्लिनिक का पता जानने के लिए पाँच दबाएँ।",
        "मेडिवो के डेमो क्लिनिक में आपका स्वागत है। अपॉइंटमेंट के लिए एक दबाएँ। क्लिनिक की लोकेशन के लिए पाँच दबाएँ।",
    ),
    "member": (
        "Enter the four digits of your patient I D.",
        "अपनी मरीज़ आईडी के चार अंक दबाएँ।",
        "अपनी पेशेंट आईडी के चार डिजिट डालें।",
    ),
    "retry": (
        "We couldn't verify those details. Please try again.",
        "जानकारी सही नहीं है। फिर से कोशिश करें।",
        "डिटेल्स मैच नहीं हुईं। एक बार फिर ट्राई करें।",
    ),
    "pin": (
        "Enter your six digit clinic phone pin.",
        "क्लिनिक से मिले फ़ोन पिन के छह अंक दबाएँ।",
        "अपना छह डिजिट का क्लिनिक पिन डालें।",
    ),
    "again": ("Please try again.", "फिर से कोशिश करें।", "फिर से ट्राई करें।"),
    "back": (
        "Press star to go back. To repeat, press nine.",
        "पीछे जाने के लिए स्टार दबाएँ। फिर से सुनने के लिए नौ दबाएँ।",
        "बैक जाने के लिए स्टार दबाएँ। रिपीट करने के लिए नौ दबाएँ।",
    ),
    "menu": (
        "To book a visit, press one. To check your appointments, press two.",
        "मुलाकात तय करने के लिए एक दबाएँ। अपनी मुलाकातें सुनने के लिए दो दबाएँ।",
        "अपॉइंटमेंट बुक करने के लिए एक दबाएँ। अपनी बुकिंग चेक करने के लिए दो दबाएँ।",
    ),
    "changes": (
        "To change the time, press three. To cancel, press four.",
        "समय बदलने के लिए तीन दबाएँ। मुलाकात रद्द करने के लिए चार दबाएँ।",
        "टाइम चेंज करने के लिए तीन दबाएँ। कैंसल करने के लिए चार दबाएँ।",
    ),
    "support": (
        "For clinic directions, press five. To request help, press zero.",
        "क्लिनिक का पता जानने के लिए पाँच दबाएँ। मदद माँगने के लिए शून्य दबाएँ।",
        "क्लिनिक की लोकेशन के लिए पाँच दबाएँ। हेल्प के लिए ज़ीरो दबाएँ।",
    ),
    "language": (
        "For Hindi, press eight. To repeat, press nine.",
        "हिंग्लिश के लिए आठ दबाएँ। फिर से सुनने के लिए नौ दबाएँ।",
        "इंग्लिश के लिए आठ दबाएँ। रिपीट करने के लिए नौ दबाएँ।",
    ),
    "services": (
        "For an eye scan, press one. For an eye review, press two.",
        "आँखों के स्कैन के लिए एक दबाएँ। दोबारा जाँच के लिए दो दबाएँ।",
        "आई स्कैन के लिए एक दबाएँ। आई रिव्यू के लिए दो दबाएँ।",
    ),
    "more_services": (
        "For an eye consultation, press three. For a dental check-up, press four.",
        "आँखों के डॉक्टर से मिलने के लिए तीन दबाएँ। दाँतों की जाँच के लिए चार दबाएँ।",
        "आई कंसल्टेशन के लिए तीन दबाएँ। डेंटल चेकअप के लिए चार दबाएँ।",
    ),
    "dates": (
        "Which date works for you?",
        "आप किस दिन आना चाहेंगे?",
        "आप किस डेट पर आना चाहेंगे?",
    ),
    "slots": ("Choose an available time.", "इनमें से एक समय चुनें।", "अपना टाइम स्लॉट चुनें।"),
    "check": (
        "Your appointments. Choose one for directions.",
        "आपकी मुलाकातें। निर्देश सुनने के लिए एक चुनें।",
        "आपकी अपॉइंटमेंट्स। विज़िट गाइड के लिए कोई एक चुनें।",
    ),
    "move": (
        "Which appointment would you like to move?",
        "किस मुलाकात का समय बदलना है?",
        "किस अपॉइंटमेंट का टाइम चेंज करना है?",
    ),
    "cancel": (
        "Which appointment would you like to cancel?",
        "कौन सी मुलाकात रद्द करनी है?",
        "कौन सी अपॉइंटमेंट कैंसल करनी है?",
    ),
    "previous": (
        "For earlier options, press six.",
        "पिछले विकल्पों के लिए छह दबाएँ।",
        "पिछले ऑप्शन्स के लिए छह दबाएँ।",
    ),
    "more": (
        "For more options, press seven.",
        "और विकल्पों के लिए सात दबाएँ।",
        "और ऑप्शन्स के लिए सात दबाएँ।",
    ),
    "offer": (
        "Here are your booking details.",
        "मुलाकात की जानकारी सुनिए।",
        "आपकी बुकिंग की डिटेल्स सुनिए।",
    ),
    "old": ("Your current appointment.", "आपकी मौजूदा मुलाकात।", "आपकी करंट बुकिंग।"),
    "new": (
        "Your proposed new time.",
        "आपके लिए नया समय है।",
        "आपके लिए नया टाइम स्लॉट है।",
    ),
    "release": (
        "You asked to cancel this appointment.",
        "आपने इस मुलाकात को रद्द करने के लिए कहा है।",
        "आपने ये अपॉइंटमेंट कैंसल करने के लिए कहा है।",
    ),
    "approve": (
        "To confirm this booking, press hash.",
        "बुकिंग पक्की करने के लिए हैश दबाएँ।",
        "बुकिंग कन्फर्म करने के लिए हैश दबाएँ।",
    ),
    "approve_move": (
        "To confirm the new time, press hash.",
        "नया समय पक्का करने के लिए हैश दबाएँ।",
        "नया टाइम कन्फर्म करने के लिए हैश दबाएँ।",
    ),
    "approve_cancel": (
        "To confirm cancellation, press hash.",
        "रद्द करने की पुष्टि के लिए हैश दबाएँ।",
        "कैंसलेशन कन्फर्म करने के लिए हैश दबाएँ।",
    ),
    "keep": (
        "To leave your appointments unchanged, press one.",
        "कोई बदलाव नहीं चाहिए तो एक दबाएँ।",
        "कोई चेंज नहीं करना है तो एक दबाएँ।",
    ),
    "confirmed": (
        "Your appointment is booked.",
        "आपकी बुकिंग पक्की हो गई है।",
        "आपका अपॉइंटमेंट बुक हो गया है।",
    ),
    "rescheduled": (
        "Your appointment has been moved.",
        "आपकी मुलाकात का समय बदल गया है।",
        "आपकी अपॉइंटमेंट का टाइम बदल गया है।",
    ),
    "cancelled": (
        "Your appointment has been cancelled.",
        "आपकी मुलाकात रद्द हो गई है।",
        "आपका अपॉइंटमेंट कैंसल हो गया है।",
    ),
    "empty": (
        "No openings that day. Please go back and choose a different date.",
        "उस दिन समय खाली नहीं है। पीछे जाकर दूसरी तारीख चुनें।",
        "उस दिन स्लॉट खाली नहीं है। बैक जाकर कोई और डेट चुनें।",
    ),
    "info": (
        "There are no confirmed upcoming appointments.",
        "अभी कोई मुलाकात तय नहीं है।",
        "अभी कोई अपॉइंटमेंट कन्फर्म नहीं है।",
    ),
    "help": (
        "Would you like to send a request to the demo clinic staff?",
        "क्या आप डेमो क्लिनिक के कर्मचारियों से मदद माँगना चाहते हैं?",
        "क्या आपको डेमो क्लिनिक के स्टाफ़ से हेल्प चाहिए?",
    ),
    "send": (
        "To send this request, press hash.",
        "अनुरोध भेजने के लिए हैश दबाएँ।",
        "रिक्वेस्ट भेजने के लिए हैश दबाएँ।",
    ),
    "staff": (
        "Your request has been sent to the clinic staff.",
        "आपका अनुरोध क्लिनिक के कर्मचारियों तक पहुँच गया है।",
        "आपकी रिक्वेस्ट क्लिनिक स्टाफ़ तक पहुँच गई है।",
    ),
    "issue": (
        "That request changed. Please check your appointments again.",
        "अनुरोध बदल गया है। अपनी मुलाकातें फिर से जाँचें।",
        "रिक्वेस्ट बदल गई है। अपनी बुकिंग फिर से चेक करें।",
    ),
    "unavailable": (
        "The guide is unavailable. Please contact the clinic.",
        "अभी निर्देश उपलब्ध नहीं हैं। क्लिनिक से संपर्क करें।",
        "विज़िट गाइड अभी उपलब्ध नहीं है। क्लिनिक से कॉन्टैक्ट करें।",
    ),
    "interrupted": (
        "The call was interrupted. Check your appointments before trying again.",
        "कॉल रुक गई। दोबारा कोशिश करने से पहले अपनी मुलाकातें जाँचें।",
        "कॉल रुक गई। फिर से ट्राई करने से पहले अपॉइंटमेंट चेक करें।",
    ),
    "closed": (
        "The call has ended. Please contact the clinic for help.",
        "कॉल समाप्त हो गई है। सहायता के लिए क्लिनिक से संपर्क करें।",
        "कॉल खत्म हो गई है। हेल्प के लिए क्लिनिक से कॉन्टैक्ट करें।",
    ),
}
LANGS = ("en", "hi", "mix")


def voice(lang):
    return "en" if lang == "en" else "hi"


def guide_text(service, lang):
    # Only use these public instructions if the live directory matches the approved copy.
    i = LANGS.index(lang)
    row = catalog.RELEASE["directory", service, 2]
    guide = catalog.RELEASE["guide", service, 3]
    n = guide["desk"]
    room = row["room"]
    location = f"{row['clinic'][int(i > 0)]}, {row['area'][int(i > 0)]}."
    steps = (
        f"Check in at desk {n}, then go to room {room}.",
        f"पहले काउंटर {n} पर जाएँ। फिर कमरा नंबर {room} में जाएँ।",
        f"काउंटर {n} पर चेक इन करें। फिर रूम नंबर {room} में जाएँ।",
    )[i]
    return narration.clean(f"{location} {steps} {guide['bring'][i]}", lang == "en")


def phrases(lang):
    i = LANGS.index(lang)
    idx = int(i > 0)
    words = {k: v[i] for k, v in LINES.items()}
    for key, label in enumerate(["one", "two", "three", "four", "five"], 1):
        words[str(key)] = f"Press {label}." if not i else f"{narration.HI[key]} दबाएँ।"
    for key, (title, *_) in catalog.SERVICES.items():
        words[key] = MIX_TITLES[key] if i == 2 else title[idx]
        words["guide_" + key] = guide_text(key, lang)
    for key, doctor in catalog.PROVIDERS.items():
        words["who_" + key] = narration.clean(doctor[idx], not i)
    words["who_scan"] = ("The imaging department", "इमेजिंग विभाग", "इमेजिंग डिपार्टमेंट")[i]
    words["eye"] = catalog.EYE[idx]
    words["dentist"] = catalog.DENTAL[idx]
    return words


WORDS = {lang: phrases(lang) for lang in LANGS}


def date_words(iso, lang):
    date = datetime.fromisoformat(iso)
    return narration.spoken_day(date.day, date.month, lang == "en")


def clock_words(row, lang):
    stamp = datetime.fromisoformat(row["starts"])
    return narration.spoken_clock(stamp.hour, stamp.minute, lang == "en")


def visit(row, lang):
    return [
        WORDS[lang][row["service"]],
        date_words(row["starts"], lang),
        clock_words(row, lang),
    ]


def options(call):
    """Read exactly the page offered by the clinic, including its original keys."""
    lang = call.lang
    w = WORDS[lang]
    if call.stage == "dates":
        yield w[call.service]
        yield w["dates"]
    elif call.stage == "slots":
        yield date_words(call.rows[0][1]["starts"], lang)
        yield w["slots"]
    else:
        yield w[{"2": "check", "3": "move", "4": "cancel"}[call.op]]
    for key in call.options:
        if key in ("6", "7"):
            yield w["previous" if key == "6" else "more"]
            continue
        row = call.rows[call.page + int(key) - 1][1]
        if call.stage == "dates":
            yield date_words(row, lang)
        elif call.stage == "slots":
            yield clock_words(row, lang)
            yield w["who_" + row["clinician"]]
        else:
            yield from visit(row, lang)
        yield w[key]


def choice(call):
    w = WORDS[call.lang]
    stage = call.stage
    if stage == "member":
        if call.attempts:
            yield w["retry"]
        yield w["member"]
        return
    if stage == "pin":
        yield w["pin"]
        return
    if stage == "menu":
        yield from (w[k] for k in ("menu", "changes", "support", "language"))
        return
    if stage == "services":
        yield w["services"]
        yield w["more_services"]
    elif stage in ("dates", "visits", "slots"):
        yield from options(call)
    elif stage == "confirm":
        yield w[{"1": "approve", "3": "approve_move", "4": "approve_cancel"}[call.op]]
        yield w["keep"]
    elif stage == "help":
        yield w["send"]
    elif stage == "guide":
        # The phone controller has already checked the visit and live guide.
        # Never play a stock recording if the approved details have changed.
        directory = catalog.RELEASE["directory", call.service, 2]
        guide = catalog.RELEASE["guide", call.service, 3]
        if call.detail != call.guide_detail(directory, guide):
            raise ValueError("Guide content differs")
        if call.op == "2":
            row = next((v for label, v in call.rows if label == call.title), None)
            if not row:
                raise ValueError("Visit changed")
            yield from visit(row, call.lang)
        else:
            yield w[call.service]
        yield w["guide_" + call.service]
    elif stage == "saved":
        a = call.draft["answer"]
        yield w[a["action"]]
        yield from visit(a.get("slot") or a["old"], call.lang)
    elif stage == "issue" and call.title in ("Guide unavailable", "निर्देश उपलब्ध नहीं"):
        yield w["unavailable"]
    else:
        yield w[stage]
    yield w["back"]


def readback(call):
    """Consent-critical details play outside Gather so keys cannot skip them."""
    w = WORDS[call.lang]
    if call.stage == "help":
        yield w["help"]
    if call.stage != "confirm":
        return
    answer = call.draft["answer"]
    if call.op == "3":
        yield w["old"]
        yield from visit(answer["old"], call.lang)
        yield w["new"]
    else:
        yield w[{"1": "offer", "4": "release"}[call.op]]
    row = answer.get("slot") or answer["old"]
    yield from visit(row, call.lang)
    yield w["who_" + row["clinician"]]
    yield w["dentist" if row["service"] == "dental" else "eye"]
