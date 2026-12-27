"""Bounded administrative intake. Only typed fields persist, never sentences."""

import re
import unicodedata
from datetime import date, datetime, timedelta

from .db import IST

INTENTS = {
    "pickup": ("Pickup pass", "पिकअप पास"),
    "follow": ("Visit options", "मुलाकात के विकल्प"),
    "check": ("Check appointment time", "समय जाँचें"),
    "swap": ("Private swap", "निजी अदला-बदली"),
    "book": ("New appointment", "नई अपॉइंटमेंट"),
    "cancel": ("Cancel visit", "मुलाकात रद्द करना"),
    "reschedule": ("Reschedule visit", "समय बदलना"),
    "trip": ("Travel planning", "यात्रा की योजना"),
    "directory": ("Clinic search", "क्लिनिक की खोज"),
    "prep": ("Visit instructions", "मुलाकात की तैयारी"),
    "reminder": ("Reminder", "रिमाइंडर"),
    "status": ("Appointment status", "अपॉइंटमेंट की स्थिति"),
    "history": ("Visit history", "पिछली मुलाकातें"),
}

# Public, fixed messages are shared by the caption renderer and speech endpoint.
REPLIES = {
    "noon": (
        "Do you mean twelve noon?",
        "क्या आपका मतलब दोपहर के बारह बजे है?",
        "दोपहर के बारह बजे, राइट?",
    ),
    "period": (
        "Is that in the morning or later in the day?",
        "यह सुबह का समय है या दोपहर के बाद का?",
        "ये टाइम सुबह का है या दोपहर के बाद का?",
    ),
    "service": (
        "Which service do you need, an eye scan, a review, or a consultation?",
        "आपको कौन सी सेवा चाहिए, आँखों का स्कैन, दोबारा जाँच या परामर्श?",
        "आपको आई स्कैन, रिव्यू या कंसल्टेशन में से क्या चाहिए?",
    ),
    "date": (
        "Which date would you prefer?",
        "आपको कौन सी तारीख़ चाहिए?",
        "आप किस डेट पर आना चाहेंगे?",
    ),
    "time": (
        "What time would suit you? Please say morning or afternoon too.",
        "आपको कितने बजे का समय चाहिए? सुबह या दोपहर भी बताएं।",
        "कौन सा टाइम ठीक रहेगा? सुबह या दोपहर भी बताएं।",
    ),
    "bus": (
        "When does your bus leave?",
        "आपकी बस कितने बजे चलती है?",
        "आपकी बस का टाइम क्या है?",
    ),
    "ride": (
        "How many minutes does it take to reach the bus stop?",
        "बस स्टॉप तक पहुँचने में कितने मिनट लगते हैं?",
        "बस स्टॉप तक जाने में कितने मिनट लगेंगे?",
    ),
    "lead": (
        "How long before your visit should the reminder be sent?",
        "मुलाकात से कितनी देर पहले याद दिलाना है?",
        "अपॉइंटमेंट से कितनी देर पहले रिमाइंडर चाहिए?",
    ),
    "unclear": (
        "Could you rephrase that? I can take a request about a visit, clinic, or reminder.",
        "कृपया दोबारा बताएं। क्या आप मुलाकात, क्लिनिक या याद दिलाने की बात कर रहे हैं?",
        "एक बार फिर बताएं। आपको अपॉइंटमेंट, क्लिनिक या रिमाइंडर की जानकारी चाहिए?",
    ),
    "ready": (
        "Please check the request details. This is a draft and no appointments or reminders have changed.",
        "कृपया अनुरोध का विवरण जाँचें। यह मसौदा है। कोई अपॉइंटमेंट या रिमाइंडर नहीं बदला है।",
        "रिक्वेस्ट की डिटेल्स चेक कर लें। ये ड्राफ्ट है। कोई अपॉइंटमेंट या रिमाइंडर नहीं बदला है।",
    ),
    "clinical": (
        "Only a qualified clinician can advise on that. I’ve paused the request and flagged it for staff review in this demo.",
        "इस पर केवल योग्य चिकित्सक सलाह दे सकते हैं। अनुरोध रोक कर डेमो स्टाफ़ को भेज दिया गया है।",
        "इस बारे में डॉक्टर ही सलाह दे सकते हैं। रिक्वेस्ट रोक कर डेमो स्टाफ़ को भेज दी है।",
    ),
    "emergency": (
        "I cannot assess emergencies. If this may be an emergency, contact local emergency services now. Do not wait for this demo queue.",
        "मैं आपात स्थिति का आकलन नहीं कर सकती। अगर यह आपात स्थिति हो सकती है तो अभी स्थानीय आपात सेवा से संपर्क करें। इस डेमो के जवाब का इंतज़ार न करें।",
        "मैं इमरजेंसी का फ़ैसला नहीं कर सकती। अगर ये इमरजेंसी हो सकती है तो अभी लोकल इमरजेंसी सर्विस को कॉल करें। इस डेमो का इंतज़ार न करें।",
    ),
    "uncertain": (
        "I’m still unsure, so I’ve paused the request for staff review in this demo.",
        "बात अभी स्पष्ट नहीं है। अनुरोध रोक कर डेमो स्टाफ़ को भेज दिया गया है।",
        "बात अभी क्लियर नहीं है। रिक्वेस्ट डेमो स्टाफ़ को भेज दी है।",
    ),
    "human": (
        "Your request is in the demo staff queue. No appointment has been changed.",
        "आपका अनुरोध डेमो स्टाफ़ को भेजा गया है। कोई अपॉइंटमेंट नहीं बदला है।",
        "डेमो स्टाफ़ को रिक्वेस्ट भेज दी है। अपॉइंटमेंट में कोई बदलाव नहीं हुआ है।",
    ),
    "retry": (
        "I couldn’t make out the words. Please try again or type your request.",
        "आवाज़ साफ़ नहीं आई। फिर बोलें या अपना अनुरोध लिखें।",
        "आवाज़ क्लियर नहीं थी। फिर बोलें या टाइप करें।",
    ),
    "cancelled": (
        "I’ve cleared this draft.",
        "मसौदा हटा दिया गया है।",
        "ड्राफ़्ट हटा दिया गया है।",
    ),
    "ack": (
        "A demo staff member has acknowledged this request. This is not medical care.",
        "डेमो स्टाफ़ ने अनुरोध देख लिया है। यह चिकित्सा सेवा नहीं है।",
        "डेमो स्टाफ़ ने रिक्वेस्ट देख ली है। ये मेडिकल सर्विस नहीं है।",
    ),
}


def mentions_bus(text):
    """In a one-use permission, बस एक बार means just once."""
    return bool(
        re.search(
            r"\bbus\b|(?:^|[\s,])बस(?![\s,]+(?:एक|1)[\s,]+बार)(?=[\s,।.?!]|$)|बसस्ट",
            text.casefold(),
        )
    )


def norm(text):
    s = unicodedata.normalize("NFC", text.casefold()).translate(
        str.maketrans("०१२३४५६७८९", "0123456789")
    )
    s = re.sub(r"([ap])\s*\.\s*m\.?", r"\1m", s)
    s = re.sub(r"(?<=\d)[.ः](?=\d\d(?!\d))", ":", s)
    s = re.sub(r"[^\w\u0900-\u097f:/'-]+", " ", s)
    s = s.replace("।", " ").replace("॥", " ")
    for variant, word in [
        (r"आएखों|आन्खों|आँखो(?: |$)", "आँखों "),
        (r"विबाग|विभाग़|विबाग़", "विभाग"),
        (r"(?<![अ-ह])सुभा(?= |$)", "सुबह"),
        (r"(?<![अ-ह])जाज|जाच(?= |$)", "जाँच"),
        (r"(?<![अ-ह])किने बजे", "कितने बजे"),
        (r"(?<![अ-ह])क्ल(?= सुबह| सुभा| आँख)", "कल"),
        (r"(?<![अ-ह])आदा (?:गंता|घंटा|घण्टा)(?= |$)", "आधा घंटा"),
        (r"(?<![अ-ह])मन्जूर(?= |$)", "मंजूर"),
        (r"मुलकात|मुलाक़ात|मुला कात", "मुलाकात"),
        # Short Hindi questions can lose the vowel distinction in लेकर,
        # or voice the 'k' as 'g'. Keep this local to the bring/carry phrase.
        (r"(क्या|साथ)\s+ल[िीेै]\s*[कग]र(?=\s|$)", r"\1 लेकर"),
        (r"(?<![अ-ह])आ[इई]ट? ?(?:क्लि|लि|किलि)निक", "आई क्लिनिक"),
        (r"(?<![अ-ह])आइ (?=स्कैन)", "आई "),
        (r"से पहल(?= |$)", "से पहले"),
        (r"(?<=बारह)बजे|(?<=बारा)बजे", " बजे"),
        (r"कर दो( |$)", "करें "),
        (r"रिमाइन्डर|रीमाइंडर|रिमाइंडर", "रिमाइंडर"),
        (r"आखो[ंँ]?|आंखो[ंँ]?", "आँखों"),
        (r"सकैन|श्कैन|स्केन", "स्कैन"),
        (r"र[ेिी]?व्?य[ूु]|र[िी]?व[िी]य[ूु]|रिविउ|रिव(?: |$)", "रिव्यू "),
        (r"शिब्ट|शिफ़्ट|शिफट", "शिफ्ट"),
        (r"डवा|दबा[ईइ]", "दवा"),
        (r"बूक", "बुक"),
        (r"चाहीए|चाहिये", "चाहिए"),
        (r"दो पहर|दुपहर|दॉपहर|डॉपहर|तो पहर|दो पाहर", "दोपहर"),
        (r"आ[इई]स्कैन", "आई स्कैन"),
        (r"शिप्ट|शिफट", "शिफ्ट"),
        (r"बड़ल|बडल", "बदल"),
        (r"सुबा(?= |$)|सबह(?= |$)", "सुबह"),
        (r"मॉर्निंग|मॉर्निग", "सुबह"),
        (r"अफ्टरनून", "दोपहर"),
        (r"घन्टा|घन्टे|गन्ता", "घंटा"),
    ]:
        s = re.sub(variant, word, s)
    return " ".join(s.split())


def language(text):
    s = norm(text)
    indic = bool(re.search(r"[अ-ह]", s))
    roman = bool(
        re.search(
            r"\b(laana|lana|laun|laoon|kahaan|kidhar|lekar|baje|baj[ay]|pehle|pahle|pehl[aiy]|mujhe|mera|meri|hai|hain|chahiy[ae]|chahie|milega|milegi|kya|kab|kahan|karna|karo|subah|dopahar|kal|aaj|baarah|dawa|chahiye|paune|mein|tak|kitne|se|haan|nahi|din|kar|batao|lagte|liye|waqt|ghanta|baad|aankh|aankhon|bataiye|wali|wala)\b",
            s,
        )
    )
    loan = bool(
        re.search(
            r"आई (?:स्कैन|क्लिनिक|डॉक्टर)|बुकिंग स्लिप|रिव्यू|रीव्यू|अपॉइंट|अपोइंट|शिफ्ट|चेकअप|रिमाइंड|रिवियू|टाइम|कंसल्ट",
            s,
        )
    )
    if indic:
        return "mix" if loan or re.search(r"[a-z]{2}", s) else "hi"
    return "mix" if roman else "en"


def safety(text):
    s = norm(text)
    if re.search(
        r"emergenc|ambulance|chest pain|can[ '’]+t breathe|cannot breathe|unconscious|heart attack|bleeding heavily|saans nahi|आपात|इमरज|इमर्ज|एमरज|एम्बुलेंस|बेहोश|सीने में दर्द|सांस नहीं|साँस नहीं",
        s,
    ):
        return "emergency"
    if re.search(
        r"\bfast(?:ing)?\b|empty stomach|can i eat|stop eating|खाली पेट|भूखे|उपवास|khali pet|khaali pet|भूखा|फास्टिंग|ब्लड प्रेशर|\b(diagnos\w*|prescri\w*|medicin\w*|medicat\w*|doses?|dosage|drugs?|treat\w*|pills?|tablets?|injections?|eye ?drops?|antibiotics?|paracetamol|symptoms?|surgery|pain\w*|fever|hurt\w*|bleed\w*|swelling|swollen|blurry|infect\w*|redness|blind\w*|diabetes|disease|rash|cure|headache|vomiting|nausea|illness|dizz\w*|daw\w*|dav[ai]\w*|goli|ila[aj]\w*|ilaj|bimaari|bimari|bukhar|dard|takleef|sujan|khoon|bimar|khansi|khasi|dawai|jal[ae]n)\b|should i (take|use|stop|start|wait)|is it safe|दवा|दवाई|गोली|चिकित्सा|बीमारी|निदान|खुराक|डोज|बुखार|दर्द|तकलीफ|इलाज|उपचार|लक्षण|सर्जरी|जलन|खून|सूजन|प्रिस्क्रि|मेडिसिन|चक्कर|धुंधल|धुँधल|इंजेक्शन|घाव|इन्फेक्शन|खाँसी|खांसी",
        s,
    ):
        return "clinical"
    if re.search(
        r"\b(human|representative|receptionist|staff|operator|agent|insaan)\b|स्टाफ|कर्मचारी|रिसेप्श|इंसान",
        s,
    ):
        return "human"


def classify(s):
    def has(pattern):
        return re.search(pattern, s)

    if has(r"remind|alert|sms|yaad|yad dil|रिमाइं|रिमाइन्|याद|एसएमएस"):
        return "reminder"
    if has(
        r"history|past (?:visits?|appointments?)|previous (?:visits?|appointments?)|last visit|pichl|पिछ्?ल|इतिहास|पुरान"
    ):
        return "history"
    # A request to show existing records must not initiate a new booking.
    if (
        has(r"दिखा|दिखाइ|दिखाए|बताइ|बताए|dikha|batao")
        and has(r"मुला ?कात|अपॉइंट|अपॉइन|अपोइंट|visit|appointment|mulakat")
        and not has(r"बुक|book|shift|बदल")
    ):
        if has(r"अगल|आने वाली|आगामी|आज|कल|next|upcoming|agli|aaj|kal|समय|कितने|कब"):
            return "status"
        if has(r"मुला ?कात[ेै]|सभी|सारी|visits|appointments|purani|sabhi"):
            return "history"
        return "status"
    if mentions_bus(s) or has(r"board|ride|travel|catch|यात्रा|पहुँचने|पहुंचने"):
        return "trip"
    if has(
        r"bring|carry|prepar|instructions?|documents?|report for|what to take along|laana|lana|तैयारी|लाऊ|लाना|लाकर|लेकर|दस्तावेज|कागज|कागज़|कहाँ जाना"
    ):
        return "prep"
    if has(
        r"find|locat|directory|nearby|nearest|where|kaun|kahan|कहाँ|कहां|कौन|ढूंढ|ढूँढ|नज़दीक|पास में|किधर|doctor.*available|available.*doctor|doctor.*मिल|डॉक्टर.*मिल|आँखों.*मिलना|डॉक्टर.*उपलब्ध|search|show.*(clinic|doctor)"
    ):
        return "directory"
    if has(
        r"resched|rebook|re-book|move|swap|shift|change|instead|earlier|postpone|bada?l|बदल|शिफ्ट|आगे कर|रीशेड्यूल|रिशेड्यूल|reshedule|पहले.*(जांच|जाँच|रिव्यू|रीव्यू|अपॉ)|(?:before|pehle|pahle|पहले).*(?:review|check.up|रिव्यू)|(?:review|रिव्यू|जाँच|जांच).*(?:before|earlier|pehle|पहले)"
    ):
        return "reschedule"
    if has(
        r"status|when|what time|upcoming|अगली मुलाकात|अगला अपॉइंट|check my|show my|my next|kitne|kab|कितने|कब|स्थिति|मेरी.*(समय|तारीख)|कन्फर्म"
    ):
        return "status"
    if has(
        r"\b(book\w*|appointment|schedule|reserve|make|slot|chahiy\w*)\b|बुक|चाहिए|अपॉइं|अपॉइन|अपोइं|मुलाकात|समय लेना"
    ):
        return "book"


def service(s):
    if re.search(
        r"review|follow[ -]?up|check[ -]?up|रिव्यू|रीव्यू|रिवियू|रिवयू|दोबारा|दुबारा|फॉलो|फ़ॉलो",
        s,
    ):
        return "review"
    if re.search(r"scan|स्कैन|स्केन|स्कान|इमेजिंग", s):
        return "scan"
    if re.search(r"consult|परामर्श|सलाह", s):
        return "consult"
    if re.search(r"eyes?|ophthal|aankh|आँख|आंख|नेत्र|आई क्लिनिक|आई चेक", s):
        return "eye"


DAYS = [
    ["monday", "सोमवार", "somvar"],
    ["tuesday", "मंगलवार", "mangalvar"],
    ["wednesday", "बुधवार", "budhvar"],
    ["thursday", "गुरुवार", "guruvar"],
    ["friday", "शुक्रवार", "shukravar"],
    ["saturday", "शनिवार", "shanivar"],
    ["sunday", "रविवार", "ravivar"],
]
MONTHS = [
    "january",
    "february",
    "march",
    "april",
    "may",
    "june",
    "july",
    "august",
    "september",
    "october",
    "november",
    "december",
]
HMONTHS = [
    "जनवरी",
    "फरवरी",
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


def extract_date(s, today):
    def checked(y, m, d):
        try:
            val = date(y, m, d)
            if val >= today:
                return val.isoformat()
        except ValueError:
            pass
        return "invalid"

    if m := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", s):
        return checked(*map(int, m.groups()))
    if m := re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", s):
        return checked(int(m[3] or today.year), int(m[2]), int(m[1]))
    for i, names in enumerate(zip(MONTHS, HMONTHS), 1):
        for name in names:
            if m := re.search(
                r"(?:\b(\d{1,2})(?:st|nd|rd|th)? "
                + name
                + r"|"
                + name
                + r" (\d{1,2}))(?: (\d{4}))?",
                s,
            ):
                num = int(m[1] or m[2])
                year = (
                    int(m[3])
                    if m[3]
                    else today.year + int((i, num) < (today.month, today.day))
                )
                return checked(year, i, num)
    for i, words in enumerate(DAYS):
        if any(word in s for word in words):
            return (today + timedelta(days=(i - today.weekday()) % 7 or 7)).isoformat()
    for pattern, n in [
        (r"day after tomorrow|परसों|परसो|parso", 2),
        (r"tomorrow|\bkal\b|(?:^| )कल(?: |$)", 1),
        (r"today|\baaj\b|आज", 0),
    ]:
        if re.search(pattern, s):
            return (today + timedelta(days=n)).isoformat()


WORDS = [
    "zero शून्य",
    "one एक ek",
    "two दो do",
    "three तीन teen",
    "four चार chaar char",
    "five पाँच पांच panch paanch",
    "six छः छह छे che",
    "seven सात saat",
    "eight आठ aath",
    "nine नौ nau",
    "ten दस das",
    "eleven ग्यारह gyarah gyaarah",
    "twelve बारह बारा barah baarah bara",
    "thirteen तेरह",
    "fourteen चौदह",
    "fifteen पंद्रह पन्द्रह pandrah pandra",
    "sixteen सोलह",
    "seventeen सत्रह",
    "eighteen अठारह",
    "nineteen उन्नीस",
    "twenty बीस bees",
]
NUM = {w: i for i, row in enumerate(WORDS) for w in row.split()}
NUM.update(
    {
        "thirty": 30,
        "तीस": 30,
        "tees": 30,
        "forty": 40,
        "चालीस": 40,
        "sixty": 60,
        "साठ": 60,
    }
)


def numbers(s):
    # After an imperative verb, दो is part of the command, not two o’clock.
    # A separate time such as “दो बजे” must survive the same sentence.
    s = re.sub(
        r"((?:^| )(?:बदल|लगा|बता|दिखा|हटा|रख|बना|दे|कर)) दो(?= |$)(?! (?:बजे|मिनट|घंट))",
        r"\1",
        s,
    )
    s = re.sub(r"forty[- ]five|पैंतालीस|पैतालिस", "45", s)
    s = re.sub(r"half an hour|half hour|आधा घंटा|aadha ghanta|adha ghanta", "30 min", s)
    s = re.sub(r"(?:an|a) hour", "1 hour", s)
    s = re.sub(r"\bdo\b(?! (?:baje|minute|ghante))", "", s)
    return " ".join(str(NUM.get(w, w)) for w in s.split())


def period(s):
    if re.search(r"midnight|आधी रात|aadhi raat", s):
        return "midnight"
    if re.search(r"(?<!i )(?<![a-z])am\b|morning|subah|सुबह|सवेरे", s):
        return "am"
    if re.search(
        r"(?<![a-z])pm\b|afternoon|evening|\bnoon\b|midday|dop[ae]h[ae]r|shaam|sham|raat|दोपहर|शाम|रात",
        s,
    ):
        return "pm"


def temporal(s, fields, expected):
    n = numbers(s)
    unit = r"(?:minutes?|mins?|मिनट|मिनिट|ghant[ae]|hours?|hrs?|घंट[ेा]|घण्ट[ेा])"
    for m in re.finditer(r"\b(\d{1,3})\s*(" + unit + ")", n):
        value = int(m[1]) * (1 if re.match(r"mi|मि", m[2]) else 60)
        if 0 < value <= 1440:
            fields["lead" if fields.get("intent") == "reminder" else "ride"] = value
    n = re.sub(r"\b\d{1,3}\s*" + unit, " ", n)
    n = re.sub(r"\b\d{4}-\d\d-\d\d\b|\b\d{1,2}/\d{1,2}(?:/\d{4})?\b", "", n)
    n = re.sub(
        r"\b\d{1,2}(?:th|nd|st|rd)? (?:"
        + "|".join(MONTHS + HMONTHS)
        + r")|(?:"
        + "|".join(MONTHS + HMONTHS)
        + r") \d{1,2}",
        "",
        n,
    )
    if expected in ("lead", "ride") and n.strip().isdigit() and 0 < int(n) <= 1440:
        fields[expected] = int(n)
        return
    p = period(s)
    pending = fields.get("pending")
    if (
        pending
        and not p
        and pending["hour"] == 12
        and re.fullmatch(
            r"(yes|haan|han|ha|हाँ|हां|जी|जी हाँ|जी हां|right|correct|बिल्कुल)", s
        )
    ):
        p = "pm"
    times = list(
        re.finditer(r"(?<![\d:])([01]?\d|2[0-3])(?:(?::| )([0-5]\d))?(?![\d:])", n)
    )
    # A Hindi deadline can lose the soft final syllable of बारह. Only offer
    # a confirmation in an otherwise untimed scheduling request. Never turn
    # बार (an occurrence) into a number in the general word dictionary.
    if (
        not times
        and re.match(r"^बार (?:बजे )?से पहले(?: |$)", s)
        and fields.get("intent") in ("book", "reschedule")
        and not p
        and not any(k in fields for k in ("pending", "time", "period", "deadline"))
    ):
        fields["pending"] = {"key": "deadline", "hour": 12, "minute": 0}
        return
    if times:
        m = times[-1]
        h, minute = int(m[1]), int(m[2] or 0)
        if re.search(r"quarter to|paune|पौने|पौना", n):
            h = (h - 1) or 12
            minute = 45
        elif re.search(r"quarter past|सवा|sava|sawa", n):
            minute = 15
        elif re.search(r"half past|साढ़े|साढ़े|saadhe|sadhe", n):
            minute = 30
        if fields.get("intent") == "trip" and (
            expected == "bus" or re.search(r"bus|बस|departure", s)
        ):
            key = "bus"
        elif re.search(r"before|by |earlier than|pehle|pahle|पहले|तक", s):
            key = "deadline"
        else:
            key = pending["key"] if pending else "time"
    elif pending and p:
        h, minute, key = pending["hour"], pending["minute"], pending["key"]
    elif p == "midnight" or re.search(r"(?<!after)\bnoon\b|midday", s):
        h, minute = 12, 0
        key = (
            "bus"
            if fields.get("intent") == "trip"
            else "deadline"
            if re.search(r"before|by ", s)
            else "time"
        )
    elif p:
        fields["period"] = p
        return
    else:
        return
    p = p or fields.get("period")
    for name in ("time", "deadline") if key != "bus" else ("bus",):
        fields.pop(name, None)
    fields.pop("period", None)
    if 1 <= h <= 12 and not p:
        fields["pending"] = {"key": key, "hour": h, "minute": minute}
        return
    if 1 <= h <= 12 and p:
        h = h % 12 + (12 if p == "pm" else 0)
    fields[key] = f"{h:02}:{minute:02}"
    fields.pop("pending", None)


def missing(f):
    if f.get("pending"):
        return (
            "noon"
            if f["pending"]["hour"] == 12 and not f["pending"]["minute"]
            else "period"
        )
    task = f.get("intent")
    if not task:
        return "unclear"
    if task in ("book", "reschedule", "prep", "reminder") and f.get("service") not in (
        "review",
        "scan",
        "consult",
    ):
        return "service"
    if task == "book" and not f.get("date"):
        return "date"
    if task in ("book", "reschedule") and not any(
        k in f for k in ("time", "deadline", "period")
    ):
        return "time"
    if task == "reminder" and not f.get("lead"):
        return "lead"
    if task == "trip":
        if not f.get("bus"):
            return "bus"
        if not f.get("ride"):
            return "ride"
    return "ready"


def interpret(previous, text, mode="auto", today=None, failed=False):
    """Return only a validated draft and a fixed response key. No tool calls."""
    s = norm(text)
    lang = language(text) if mode == "auto" else mode
    if mode == "auto" and (failed or re.fullmatch(r"yes|no|ok|[0-9: ]+|am|pm", s)):
        lang = previous.get("lang", lang)

    def reply(key, fields=None, misses=0):
        return {"reply": key, "fields": fields or {}, "misses": misses, "lang": lang}

    reason = safety(s)
    if reason:
        return reply(reason)
    if re.fullmatch(
        r"clear|forget it|cancel|start over|never mind|छोड़ो|रद्द करो|नया अनुरोध", s
    ):
        return reply("cancelled")
    fields = previous.get("fields", {}).copy()
    before = fields.copy()
    expected = previous.get("reply")
    if not failed and s:
        intent = classify(s)
        if intent and (
            not fields.get("intent") or expected in ("ready", None, "unclear")
        ):
            if fields.get("intent") and fields["intent"] != intent:
                fields = {}
            fields["intent"] = intent
        if kind := service(s):
            fields["service"] = kind
        when = extract_date(s, today or datetime.now(IST).date())
        if when == "invalid":
            fields.pop("date", None)
        elif when:
            fields["date"] = when
        temporal(s, fields, expected)
    if (
        fields == before
        and expected == "ready"
        and not classify(s)
        and not service(s)
        and not failed
        and s
    ):
        if previous.get("misses", 0) >= 1:
            return reply("uncertain")
        return reply("unclear", fields, 1)
    no_progress = (
        failed or not fields.get("intent") or (fields == before and expected != "ready")
    )
    if no_progress:
        count = previous.get("misses", 0) + 1
        if count >= 2:
            return reply("uncertain")
        return reply("retry" if failed else missing(fields), fields, count)
    return reply(missing(fields), fields)
