"""Published routes only. Never interpolate a patient, date or transcript into a URL."""

import re

from . import regional
from .hospital_data import FACILITIES

ORS = "https://ors.gov.in/orsportal/selectAppointment"
ARAVIND = "https://aravind.org/patient-care-app/"
CHECKED = "2026-12-29"

# Institution, selection on ORS, and the official page that advertises ORS.
ORS_SOURCES = {
    "aiims": (
        "Delhi",
        "https://www.aiims.edu/index.php/en/2015-01-23-06-34-59/2021-02-02-05-34-28",
    ),
    "lko-kgmu": ("Uttar Pradesh", "https://www.kgmu.org/"),
    **{
        f"lko-{k}": ("Uttar Pradesh", ORS)
        for k in ("civil", "avanti", "jhalkari", "rlb")
    },
    "gnec": ("Delhi", ORS),  # Listed under Delhi on the ORS selector.
    "maids": ("Delhi", "https://maids.delhi.gov.in/maids/contact-us"),
    "rishikesh": ("Uttarakhand", "https://aiimsrishikesh.edu.in/a1_1/"),
    "chandigarh": ("Chandigarh", "https://gmch.gov.in/"),
    "deoghar": ("Jharkhand", "https://www.aiimsdeoghar.edu.in/hospital/opd"),
    "mangalagiri": (
        "Andhra Pradesh",
        "https://www.aiimsmangalagiri.edu.in/booking-appointment/",
    ),
    "shillong": ("Meghalaya", "https://neigrihms.gov.in/"),
    "tezpur": ("Assam", "https://www.lgbrimh.gov.in/opd.html"),
}


def route(kind, url, source=None, state=None):
    return {
        "kind": kind,
        "url": url,
        "source": source or url,
        "state": state,
        "checked": CHECKED,
    }


ROUTES = {
    **{
        k: route("ors", ORS, source, state)
        for k, (state, source) in ORS_SOURCES.items()
    },
    "lko-sam": route("request", FACILITIES["lko-sam"]["sources"]["Hospital source"]),
    **{
        key: route("provider", url, FACILITIES[key]["sources"]["Hospital source"])
        for key, url in {
            "lko-aliganj": "https://www.eyeqindia.com/book-an-appointment/",
            "lko-rajaji": "https://www.eyeqindia.com/book-an-appointment/",
            "lko-nirala": "https://www.asgeyehospital.com/book-your-appointment/",
            "lko-asg-gomti": "https://www.asgeyehospital.com/book-your-appointment/",
            "lko-agarwal": "https://www.dragarwal.com/eye-hospital/lucknow-up/",
            "lko-max": "https://www.maxhealthcare.in/book-an-appointment",
            "lko-medanta": "https://care.medanta.org/landing",
        }.items()
    },
    "manipal": route(
        "doctors",
        "https://www.manipalhospitals.com/jaipur/doctors-list/",
        "https://www.manipalhospitals.com/jaipur/contact-us/",
    ),
    **{
        k: route("request", FACILITIES[k]["sources"]["Branch page"])
        for k in ("malviya", "vaishali")
    },
    "bilaspur": route(
        "app", "https://www.aiimsbilaspur.edu.in/aiims-bilaspur-swasthya-mobile-app"
    ),
    **{k: route("preregister", ARAVIND) for k in ("chennai", "coimbatore", "madurai")},
    # State service only. Department or SSKM availability cannot be checked before login.
    "sskm": route(
        "state",
        "https://onlinehmis.wbhealth.gov.in/NewLogin.aspx?A=0",
        "https://onlinehmis.wbhealth.gov.in/",
    ),
}
for _id, _b in regional.BRANCHES.items():
    ROUTES[_id] = dict(
        route(_b["route"], _b["url"], _b["source"]), checked=regional.CHECKED
    )

PORTAL = re.compile(
    r"\b(?:portal|real booking|booking link|online booking|real appointment|official booking|ors|o r s|hospital website)\b|पोर्टल|पोरटल|ओ ?आर ?एस|ऑनलाइन बुकिंग|बुकिंग लिंक|ऑफिशियल बुकिंग|असली अपॉइंट"
)
REQUEST = re.compile(
    r"\b(?:book(?:ing|ed)?|reserve|appointment|appoint|slot|register online|online registration)\b|बुक|अप[ॉोा]इ[ंँनणट]|ऑनलाइन पंजीकरण|स्लॉट"
)
MANAGE = re.compile(
    r"\b(?:cancel\w*|reschedul\w*|swap|confirm\w*|move|delete|change|postpone|remind\w*|status|check my)\b|रद्द|कैंसिल|कैंसल|कन्फर्म|पुष्टि|स्वैप|रिस्केड्यूल|बदल|रिमाइंडर|स्थिति"
)
DECLINE = re.compile(
    r"\b(?:no|not|never|nahi|nahin|mat|don't|dont|without)\b|नहीं|नही|मत खोल|मत कर"
)
# Only a standalone instruction after the selected destination was offered
# may navigate. A yes, a language switch or a mixed command cannot do so.
OPEN = re.compile(
    r"(?:please )?(?:open|launch) (?:(?:the|my|official|booking|hospital|ors) )*(?:portal|website|link)(?: please)?"
    r"|(?:please )?(?:booking |official |hospital |ors )?(?:portal|website|link) (?:kholo|khol do|kholiye|open karo|open kar do)"
    r"|(?:प्लीज |प्लीज़ )?(?:बुकिंग |ऑफिशियल |अस्पताल का |हॉस्पिटल का |ओ आर एस )?(?:पोर्टल|पोरटल|लिंक|वेबसाइट) (?:खोलो|खोल दो|खोलें|खोलिए|खोलिये|खोल दीजिए|ओपन करो|ओपन कर दो)"
    r"|ओपन (?:द )?पोर्टल"
)


def guidance(key, i):
    """Every spoken route explicitly identifies the selected facility."""
    facility = FACILITIES[key]
    name = facility["hindi" if i else "name"]
    if key.startswith("lko-"):
        from .lucknow_voice import label

        name = label(key, i).rstrip(".।") + ".\n"
    if key not in ROUTES:
        return (
            name
            + ("" if name.endswith("\n") else ". ")
            + (
                "No online booking link verified. Check registration details or contact the hospital. Nothing was booked.",
                "ऑनलाइन बुकिंग लिंक सत्यापित नहीं है। अस्पताल से पंजीकरण की जानकारी लें। बुकिंग नहीं हुई।",
                "ऑनलाइन लिंक वेरिफाइड नहीं है। हॉस्पिटल से रजिस्ट्रेशन चेक करें। बुकिंग नहीं हुई।",
            )[i]
        )
    kind = ROUTES[key]["kind"]
    if kind in ("enquiry", "call"):
        prompt = (
            (
                "Call the hospital for availability. Say open portal for the official contact page. Nothing booked.",
                "उपलब्धता अस्पताल से फ़ोन पर पूछें। संपर्क पेज के लिए पोर्टल खोलो बोलें। बुकिंग नहीं हुई।",
                "हॉस्पिटल से कॉल पर चेक करें। कॉन्टैक्ट पेज के लिए पोर्टल ओपन बोलें। बुकिंग नहीं हुई।",
            )
            if kind == "enquiry"
            else (
                "Call the appointment desk. Say open portal for its number. Nothing booked.",
                "अपॉइंटमेंट के लिए फ़ोन करें। नंबर के लिए पोर्टल खोलो बोलें। बुकिंग नहीं हुई।",
                "अपॉइंटमेंट के लिए कॉल करें। नंबर के लिए पोर्टल ओपन बोलें। बुकिंग नहीं हुई।",
            )
        )
        return name + ".\n" + prompt[i]
    detail = {
        "ors": (
            "Select the hospital and department on the government ORS portal.",
            "सरकारी ओ आर एस पोर्टल पर अस्पताल और विभाग चुनें।",
            "गवर्नमेंट ओ आर एस पोर्टल पर हॉस्पिटल और डिपार्टमेंट चुनें।",
        ),
        "provider": (
            "Use the provider's appointment page. Check the Lucknow branch and wait for confirmation.",
            "अस्पताल के पेज पर लखनऊ की शाखा जाँचें और पुष्टि का इंतज़ार करें।",
            "अपॉइंटमेंट पेज पर लखनऊ ब्रांच चेक करें और कन्फर्मेशन का वेट करें।",
        ),
        "doctors": (
            "Choose a doctor on Manipal's website.",
            "मणिपाल की वेबसाइट पर डॉक्टर चुनें।",
            "मणिपाल की साइट पर डॉक्टर सेलेक्ट करें।",
        ),
        "request": (
            "Send a request on the branch website. Wait for the centre to confirm.",
            "शाखा की वेबसाइट पर अनुरोध भेजें। केंद्र की पुष्टि का इंतज़ार करें।",
            "ब्रांच की साइट पर रिक्वेस्ट भेजें। सेंटर के कन्फर्मेशन का वेट करें।",
        ),
        "app": (
            "Use the Swasthya app from the hospital website.",
            "अस्पताल की वेबसाइट से स्वास्थ्य ऐप लें।",
            "हॉस्पिटल की साइट से स्वास्थ्य ऐप लें।",
        ),
        "preregister": (
            "New patients can pre-register with the Dhrishti app. This does not reserve a slot.",
            "नए मरीज़ दृष्टि ऐप पर पहले से पंजीकरण कर सकते हैं। समय आरक्षित नहीं होता।",
            "नए पेशेंट दृष्टि ऐप पर प्री रजिस्टर कर सकते हैं। इससे स्लॉट रिज़र्व नहीं होता।",
        ),
        "state": (
            "Check whether your hospital and department are listed on the West Bengal ticket portal.",
            "पश्चिम बंगाल के टिकट पोर्टल पर देखें कि अस्पताल और विभाग उपलब्ध हैं या नहीं।",
            "वेस्ट बंगाल टिकट पोर्टल पर हॉस्पिटल और डिपार्टमेंट की लिस्ट चेक करें।",
        ),
    }[kind][i]
    action = (
        "Nothing booked. Say open portal, or tap the link. Keep your code private.",
        "बुकिंग नहीं हुई। पोर्टल खोलो बोलें या लिंक दबाएँ। अपना कोड किसी को न बताएँ।",
        "बुकिंग नहीं हुई। पोर्टल खोलो बोलें या लिंक टैप करें। अपना कोड शेयर मत करें।",
    )[i]
    return name + ("" if name.endswith("\n") else ". ") + detail + " " + action
