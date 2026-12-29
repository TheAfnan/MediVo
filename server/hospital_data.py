"""Public contact details only. Source and review date travel with every listing.
Times below are OPD registration windows in IST, never opening hours or stock.
The order of weekdays is Monday to Sunday. None = no published window.
"""

REGISTRATION = {
    "gnec": [("08:30", "11:30")] * 5 + [("08:30", "11:00"), None],
    "maids": [("08:30", "10:30")] * 6 + [None],
}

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
        "sources": {"Hospital website": "https://www.aiims.edu/index.php/en/"},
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
}
