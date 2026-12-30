"""Public contact details only. Source and review date travel with every listing.
Times below are OPD registration windows in IST, never opening hours or stock.
The order of weekdays is Monday to Sunday. None = no published window.
"""

from . import regional
from .lucknow_data import FACILITIES as LUCKNOW

# Default daily windows. Further shifts and dated overrides are kept
# separately so a midday break is never modelled as an open counter.
REGISTRATION = {
    "rishikesh": [("08:00", "11:30")] * 6 + [None],
    "bilaspur": [("08:00", "12:00")] * 5 + [("08:00", "11:00"), None],
    "chandigarh": [("08:00", "11:00")] * 6 + [None],
    "deoghar": [("08:30", "14:00")] * 5 + [("08:30", "12:00"), None],
    "mangalagiri": [("08:00", "11:30")] * 5 + [("08:00", "10:30"), None],
    "shillong": [("08:30", "14:00")] * 5 + [("08:30", "11:00"), None],
    "tezpur": [("07:00", "14:00")] * 6 + [None],
    "goa": [("08:30", "12:30")] * 6 + [None],
    "gnec": [("08:30", "11:30")] * 5 + [("08:30", "11:00"), None],
    "maids": [("08:30", "10:30")] * 6 + [None],
}

GOA_TOKENS = [("08:00", "12:00"), ("14:00", "16:00")]  # Weekdays only
EXTRA_SHIFT = {"goa": ("14:30", "16:30")}  # Monday to Friday
SUMMER = {"chandigarh": ("07:00", "10:00")}  # May 15 through July 14
CLOSURES = {"tezpur": {(1, 26), (8, 15), (10, 2)}}
# The charter gives a time but no universal weekday schedule.
COUNTER_ONLY = {"sskm": ("09:00", "14:00")}

FACILITIES = {
    "malviya": {
        "city": "Jaipur",
        "care": "Eye care",
        "name": "Centre for Sight · Malviya Nagar",
        "hindi": "सेंटर फ़ॉर साइट, मालवीय नगर",
        "address": "34, 35, Calgiri Marg, near HDFC Bank, Mauji Colony, Moji Nagar, Malviya Nagar, "
        "Jaipur 302017",
        "location": "कैलगिरी मार्ग, एच डी एफ सी बैंक के पास, मालवीय नगर, जयपुर",
        "phone": "1800 1200 477",
        "contact": ["Enquiries", "पूछताछ"],
        "notes": [
            (
                "The branch page lists two weekday opening times. Call the centre to confirm before "
                "leaving."
            ),
            "शाखा के पेज पर खुलने के दो अलग समय हैं। जाने से पहले फ़ोन करें।",
        ],
        "sources": {
            "Branch page": "https://www.centreforsight.net/eye-hospitals-in-india/jaipur/jaipur-malviya-nagar"
        },
        "checked": "2026-12-29",
    },
    "vaishali": {
        "city": "Jaipur",
        "care": "Eye care",
        "name": "Centre for Sight · Vaishali Nagar",
        "hindi": "सेंटर फ़ॉर साइट, वैशाली नगर",
        "address": "1st and 2nd floors, Unique Aspire, C-13, 14, Cosmos Colony, Amrapali Marg, "
        "Vaishali Nagar, Jaipur 302021",
        "location": "यूनिक एस्पायर, आम्रपाली मार्ग, वैशाली नगर, जयपुर",
        "phone": "1800 1200 477",
        "contact": ["Enquiries", "पूछताछ"],
        "notes": [
            "Ask for the Vaishali Nagar branch when you call.",
            "फ़ोन करते समय वैशाली नगर शाखा के बारे में पूछें।",
        ],
        "sources": {
            "Branch page": "https://www.centreforsight.net/eye-hospitals-in-india/jaipur/vaishali-nagar"
        },
        "checked": "2026-12-29",
    },
    "manipal": {
        "city": "Jaipur",
        "care": "Multispeciality",
        "name": "Manipal Hospitals · Jaipur",
        "hindi": "मणिपाल हॉस्पिटल, जयपुर",
        "address": "Sector 5, Main Sikar Road, Vidhyadhar Nagar, Jaipur 302039",
        "location": "सेक्टर पाँच, मुख्य सीकर रोड, विद्याधर नगर, जयपुर",
        "phone": "91166 56540",
        "contact": ["Doctor enquiries", "डॉक्टर की जानकारी"],
        "notes": [
            (
                "The hospital lists 24-hour emergency care. Check your department’s OPD hours "
                "separately."
            ),
            "आपातकालीन सेवा चौबीस घंटे है। अपने विभाग की ओपीडी का समय अलग से पूछें।",
        ],
        "sources": {
            "Hospital contact": "https://www.manipalhospitals.com/jaipur/contact-us/",
            "Departments": "https://www.manipalhospitals.com/jaipur/",
        },
        "checked": "2026-12-29",
    },
    "gnec": {
        "city": "New Delhi",
        "care": "Eye care",
        "name": "Guru Nanak Eye Centre",
        "hindi": "गुरु नानक नेत्र केंद्र",
        "address": "Maharaja Ranjeet Singh Marg, New Delhi 110002",
        "location": "महाराजा रणजीत सिंह मार्ग, नई दिल्ली",
        "phone": "",
        "contact": ["", ""],
        "notes": [
            (
                "OPD is closed on Sundays and gazetted holidays. A separate counter serves senior "
                "citizens, freedom fighters and people with disabilities."
            ),
            (
                "रविवार और राजपत्रित छुट्टियों पर ओपीडी बंद है। वरिष्ठ नागरिकों, स्वतंत्रता सेनानियों "
                "और दिव्यांगों के लिए अलग पंजीकरण काउंटर है।"
            ),
        ],
        "sources": {
            "OPD services": "https://gnec.delhi.gov.in/gnec/opd-services",
            "Address": "https://gnec.delhi.gov.in/gnec/contact-us",
        },
        "checked": "2026-12-29",
    },
    "maids": {
        "city": "New Delhi",
        "care": "Dental care",
        "name": "Maulana Azad Institute of Dental Sciences",
        "hindi": "मौलाना आज़ाद दंत विज्ञान संस्थान",
        "address": "Maulana Azad Medical College Campus, Bahadur Shah Zafar Marg, New Delhi 110002",
        "location": "मौलाना आज़ाद मेडिकल कॉलेज परिसर, बहादुर शाह ज़फ़र मार्ग, नई दिल्ली",
        "phone": "011 23233925",
        "contact": ["Institute contact", "संस्थान से संपर्क"],
        "notes": [
            "No Sunday registration time is listed. Check holiday arrangements before leaving.",
            "रविवार का पंजीकरण समय प्रकाशित नहीं है। छुट्टी के दिन जाने से पहले पूछें।",
        ],
        "sources": {
            "Registration & contact": "https://maids.delhi.gov.in/maids/contact-us"
        },
        "checked": "2026-12-29",
    },
    "aiims": {
        "city": "New Delhi",
        "care": "Multispeciality",
        "name": "AIIMS New Delhi",
        "hindi": "एम्स, नई दिल्ली",
        "address": "Ansari Nagar, New Delhi 110029",
        "location": "अंसारी नगर, नई दिल्ली",
        "phone": "011 26588500",
        "contact": ["Switchboard", "मुख्य फ़ोन"],
        "notes": [
            "Ask the switchboard for the relevant department.",
            "अपने विभाग का पंजीकरण समय अस्पताल से पूछें।",
        ],
        "sources": {"Hospital website": "https://www.aiims.edu/index.php/en"},
        "checked": "2026-12-28",
    },
    "chennai": {
        "city": "Chennai",
        "care": "Eye care",
        "name": "Aravind Eye Hospital · Chennai",
        "hindi": "अरविंद नेत्र अस्पताल, चेन्नई",
        "address": "10, Ponnamalle High Road, Noombal, Chennai 600077",
        "location": "पूना मल्ली हाई रोड, नूम्बल, चेन्नई",
        "phone": "044 409 56100",
        "contact": ["Official enquiries", "कार्यालय"],
        "notes": [
            (
                "The branch lists Mon–Sat, 7:30 am–5 pm. The group page lists a different opening "
                "time. Confirm before travelling."
            ),
            (
                "शाखा के अनुसार सोम–शनि सुबह 7:30 से शाम 5 बजे तक। समूह के पेज पर अलग समय है। पहले "
                "फ़ोन करें।"
            ),
        ],
        "sources": {
            "Hospital location": "https://aravind.org/hospitals/chennai/",
            "Group hours": "https://aravind.org/what-to-expect-at-aravind/",
        },
        "checked": "2026-12-29",
    },
    "coimbatore": {
        "city": "Coimbatore",
        "care": "Eye care",
        "name": "Aravind Eye Hospital · Coimbatore",
        "hindi": "अरविंद नेत्र अस्पताल, कोयंबटूर",
        "address": "Avinashi Road, Coimbatore 641014",
        "location": "अविनाशी रोड, कोयंबटूर",
        "phone": "0422 436 0400",
        "contact": ["Hospital contact", "अस्पताल से संपर्क"],
        "notes": [
            (
                "The branch lists Mon–Sat, 7:30 am–5 pm. The group page lists a different opening "
                "time. Confirm before travelling."
            ),
            (
                "शाखा के अनुसार सोम–शनि सुबह 7:30 से शाम 5 बजे तक। समूह के पेज पर अलग समय है। "
                "पहले फ़ोन करें।"
            ),
        ],
        "sources": {
            "Hospital location": "https://aravind.org/hospitals/coimbatore/",
            "Group hours": "https://aravind.org/what-to-expect-at-aravind/",
        },
        "checked": "2026-12-29",
    },
    "madurai": {
        "city": "Madurai",
        "care": "Eye care",
        "name": "Aravind Eye Hospital · Madurai",
        "hindi": "अरविंद नेत्र अस्पताल, मदुरै",
        "address": "1, Anna Nagar, Madurai 625020",
        "location": "अन्ना नगर, मदुरै",
        "phone": "0452 435 6105",
        "contact": ["Patient enquiries", "मरीज़ों की पूछताछ"],
        "notes": [
            (
                "The branch lists Mon–Sat, 7:30 am–5 pm. The group page lists a different opening "
                "time. Confirm before travelling."
            ),
            (
                "शाखा के अनुसार सोम–शनि सुबह 7:30 से शाम 5 बजे तक। समूह के पेज पर अलग समय है। पहले "
                "फ़ोन करें।"
            ),
        ],
        "sources": {
            "Hospital location": "https://aravind.org/hospitals/madurai/",
            "Group hours": "https://aravind.org/what-to-expect-at-aravind/",
        },
        "checked": "2026-12-29",
    },
    "rishikesh": {
        "city": "Rishikesh",
        "care": "Multispeciality",
        "name": "AIIMS Rishikesh",
        "hindi": "एम्स ऋषिकेश",
        "address": "Virbhadra Road, Rishikesh, Uttarakhand 249203",
        "location": "वीरभद्र रोड, ऋषिकेश, उत्तराखंड",
        "phone": "0135 2462940",
        "contact": ["Institute landline", "संस्थान का फ़ोन"],
        "notes": [
            "Check the department schedule before you travel.",
            "जाने से पहले अपने विभाग का दिन जाँचें।",
        ],
        "sources": {
            "OPD schedule": "https://aiimsrishikesh.edu.in/a1_1/?page_id=286",
            "Contact": "https://aiimsrishikesh.edu.in/a1_1/?page_id=223",
        },
        "checked": "2026-12-29",
    },
    "bilaspur": {
        "city": "Bilaspur (HP)",
        "care": "Multispeciality",
        "name": "AIIMS Bilaspur",
        "hindi": "एम्स बिलासपुर, हिमाचल प्रदेश",
        "address": "Village Changar Palasiyan, Bilaspur, Himachal Pradesh 174037",
        "location": "गाँव चंगर पलासियाँ, बिलासपुर, हिमाचल प्रदेश",
        "phone": "01978 280500",
        "contact": ["Institute contact", "संस्थान का फ़ोन"],
        "notes": [
            "General OPD only. Geriatric and specialist clinics have separate schedules.",
            "केवल सामान्य ओपीडी। बुज़ुर्गों और विशेषज्ञों के क्लिनिक का समय अलग है।",
        ],
        "sources": {
            "General registration": "https://www.aiimsbilaspur.edu.in/patient-services/opd/opd-registration",
            "Department schedules": "https://www.aiimsbilaspur.edu.in/patient-services/opd/opd-details",
            "Contact": "https://www.aiimsbilaspur.edu.in/contact-us",
        },
        "checked": "2026-12-29",
    },
    "chandigarh": {
        "city": "Chandigarh",
        "care": "Multispeciality",
        "name": "GMCH Sector 32, Chandigarh",
        "hindi": "जी एम सी एच, सेक्टर बत्तीस, चंडीगढ़",
        "address": "Government Medical College & Hospital, Sector 32, Chandigarh",
        "location": "सरकारी मेडिकल कॉलेज और अस्पताल, सेक्टर बत्तीस, चंडीगढ़",
        "phone": "0172 2663301",
        "contact": ["Enquiries", "पूछताछ"],
        "notes": [
            "Summer registration runs one hour earlier from 15 May through 14 July.",
            "15 मई से 14 जुलाई तक गर्मियों में पंजीकरण एक घंटा पहले होता है।",
        ],
        "sources": {
            "Citizen charter": "https://gmch.gov.in/public-forum/citizen-charter",
            "Enquiries": "https://gmch.gov.in/contact-us",
        },
        "checked": "2026-12-29",
    },
    "deoghar": {
        "city": "Deoghar",
        "care": "Multispeciality",
        "name": "AIIMS Deoghar",
        "hindi": "एम्स देवघर",
        "address": "AIIMS Deoghar Road, Deoghar, Jharkhand",
        "location": "एम्स देवघर रोड, देवघर, झारखंड",
        "phone": "",
        "contact": ["", ""],
        "notes": [
            "General registration only. Check the OPD roster for your clinic and day.",
            "सामान्य पंजीकरण। अपने विभाग का दिन और समय ओपीडी सूची में जाँचें।",
        ],
        "sources": {
            "Registration & roster": "https://www.aiimsdeoghar.edu.in/hospital/opd",
            "Directions": "https://www.aiimsdeoghar.edu.in/aboutus/howtoreach",
        },
        "checked": "2026-12-29",
    },
    "mangalagiri": {
        "city": "Mangalagiri",
        "care": "Multispeciality",
        "name": "AIIMS Mangalagiri",
        "hindi": "एम्स मंगलगिरि",
        "address": "AIIMS MG Campus, Mangalagiri, Guntur District, Andhra Pradesh 522503",
        "location": "एम्स एम जी परिसर, मंगलगिरि, गुंटूर ज़िला, आंध्र प्रदेश",
        "phone": "08645 280021",
        "contact": ["Reception", "स्वागत कक्ष"],
        "notes": [
            "General OPD only. Specialty clinics register separately on weekdays from 1 to 2 pm.",
            "सामान्य ओपीडी। विशेषज्ञ क्लिनिक में सोमवार से शुक्रवार दोपहर 1 से 2 बजे अलग पंजीकरण है।",
        ],
        "sources": {
            "Patient services & contact": "https://www.aiimsmangalagiri.edu.in/hospital-services/"
        },
        "checked": "2026-12-29",
    },
    "shillong": {
        "city": "Shillong",
        "care": "Multispeciality",
        "name": "NEIGRIHMS Shillong",
        "hindi": "नीग्रिम्स शिलांग",
        "address": "Mawdiangdiang, Shillong, Meghalaya 793018",
        "location": "मावडियांगडियांग, शिलांग, मेघालय",
        "phone": "0364 2538076",
        "contact": ["Hospital helpline", "अस्पताल हेल्पलाइन"],
        "notes": [
            "On-site registration. The enquiry counter is at the OPD entrance.",
            "अस्पताल में पंजीकरण। पूछताछ काउंटर ओपीडी के प्रवेश द्वार पर है।",
        ],
        "sources": {
            "Citizen charter": "https://neigrihms.gov.in/citizencharter.html",
            "Hospital helpline": "https://neigrihms.gov.in/contact.html",
        },
        "checked": "2026-12-29",
    },
    "tezpur": {
        "city": "Tezpur",
        "care": "Mental health",
        "name": "LGB Regional Institute of Mental Health, Tezpur",
        "hindi": "एल जी बी मानसिक स्वास्थ्य संस्थान, तेज़पुर",
        "address": "LGBRIMH, Tezpur, Sonitpur, Assam 784001",
        "location": "तेज़पुर, सोनितपुर, असम",
        "phone": "",
        "contact": ["", ""],
        "notes": [
            "Register at every visit. Closed on 26 January, 15 August and 2 October.",
            "हर बार पंजीकरण करें। 26 जनवरी, 15 अगस्त और 2 अक्टूबर को बंद।",
        ],
        "sources": {
            "OPD services": "https://www.lgbrimh.gov.in/opd.html",
            "Address": "https://www.lgbrimh.gov.in/contactus.html",
        },
        "checked": "2026-12-29",
    },
    "goa": {
        "city": "Dhargal (Goa)",
        "care": "Ayurveda",
        "name": "All India Institute of Ayurveda, Goa",
        "hindi": "अखिल भारतीय आयुर्वेद संस्थान, गोवा",
        "address": "Village Dhargal, Pernem, Manohar Airport Road, Goa 403513",
        "location": "धारगल, पेडणे, मनोहर एयरपोर्ट रोड, गोवा",
        "phone": "0832 2918205",
        "contact": ["Hospital", "अस्पताल"],
        "notes": [
            "On weekdays, tokens close before registration. Confirm Saturday token times by phone.",
            "सोमवार से शुक्रवार टोकन पंजीकरण से पहले बंद होते हैं। शनिवार के टोकन का समय फ़ोन पर पूछें।",
        ],
        "sources": {
            "Token & registration times": "https://aiiagoa.org/out-patient-department-opd-charges/",
            "Hospital contact": "https://aiiagoa.org/contact-us/",
        },
        "checked": "2026-12-29",
    },
    "sskm": {
        "city": "Kolkata",
        "care": "Multispeciality",
        "name": "IPGME&R and SSKM Hospital, Kolkata",
        "hindi": "एस एस के एम अस्पताल, कोलकाता",
        "address": "244, A.J.C. Bose Road, Kolkata 700020",
        "location": "दो सौ चवालीस, ए जे सी बोस रोड, कोलकाता",
        "phone": "033 2204 1100",
        "contact": ["24-hour helpline", "चौबीस घंटे हेल्पलाइन"],
        "notes": [
            "Check your department’s clinic day in the OPD schedule before travelling.",
            "जाने से पहले ओपीडी सूची में अपने विभाग का दिन जाँचें।",
        ],
        "sources": {
            "Registration & helpline": "https://ipgmer.gov.in/citizenscharter",
            "OPD schedule": "https://ipgmer.gov.in/opd-schedule",
            "Address": "https://ipgmer.gov.in/contact",
        },
        "checked": "2026-12-29",
    },
}

FACILITIES.update(LUCKNOW)

# REGISTRATION remains the source of registration times only. The planner
# also handles consultation and clinic windows with explicit labels.
FACILITIES.update(regional.catalogue())
WEEKLY = dict(REGISTRATION)
for _key, _record in regional.BRANCHES.items():
    if "weekdays" in _record:
        WEEKLY[_key] = [_record["weekdays"]] * 5 + [
            _record["saturday"],
            _record["sunday"],
        ]
    if "undated" in _record:
        COUNTER_ONLY[_key] = tuple(_record["undated"])
