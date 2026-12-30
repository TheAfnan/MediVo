"""Lucknow branch facts. A department, opening times and a verified test are separate claims."""

from .lucknow_directory import ADDRESS_SOURCES, DIRECTORY, SOURCE

CITY = "Lucknow"
CHECKED = "2026-12-29"
DISTRICT = "https://lucknow.nic.in/public-utility-category/hospitals/"
ORS = "https://ors.gov.in/orsportal/selectAppointment"
KGMU = "https://www.kgmu.org/department_details.php?dept_type=2&dept_id=21&page_type="
EYE = "Eye care"
MULTI = "Multispeciality"
WOMEN = "Women's health"
GENERIC = (
    "Confirm the department and registration hours before visiting.",
    "आने से पहले विभाग और पंजीकरण के समय की पुष्टि करें।",
)
FACILITIES = {}


def add(
    key,
    name,
    hi,
    area,
    loc,
    address,
    phone,
    source,
    care=MULTI,
    notes=GENERIC,
    *,
    services=(),
    exam=False,
    public=False,
    extra=None,
    directory=False,
    contact=None,
):
    sources = {"Network directory" if directory else "Hospital source": source}
    if extra:
        sources.update(extra)
    FACILITIES["lko-" + key] = {
        "name": name,
        "hindi": hi,
        "city": CITY,
        "area": [area, loc],
        "location": loc + " लखनऊ",
        "address": address,
        "phone": phone,
        "contact": contact or ["Enquiries", "पूछताछ"],
        "sources": sources,
        "checked": "2026-12-30" if key in ADDRESS_SOURCES else CHECKED,
        "care": care,
        "services": list(services),
        "exam": exam,
        "public": public,
        "directory": directory,
        "notes": notes,
    }


add(
    "kgmu",
    "KGMU",
    "के जी एम यू",
    "Chowk",
    "चौक",
    "Shah Mina Road, Chowk, Lucknow 226003",
    "0522 2258880",
    KGMU + "about_us",
    notes=(
        "Refraction for glasses. Eye OPD runs Monday to Saturday on the third floor of the old OPD building.",
        "चश्मे के नंबर की जाँच। नेत्र ओपीडी सोमवार से शनिवार, पुराने ओपीडी भवन की तीसरी मंज़िल पर है।",
    ),
    services=[EYE, "Dental care"],
    exam=True,
    public=True,
    contact=["OPD appointments", "ओपीडी अपॉइंटमेंट"],
    extra={
        "Eye OPD": KGMU + "out_patient_services",
        "Hospital website": "https://www.kgmu.org/",
    },
)

add(
    "aliganj",
    "Eye-Q Aliganj",
    "आई क्यू अलीगंज",
    "Aliganj",
    "अलीगंज",
    "B-60, Aliganj Main Road, Sector B, Lucknow 226024",
    "78240 01110",
    "https://www.eyeqindia.com/hospital/eye-hospitals-lucknow-aliganj/",
    EYE,
    (
        "Basic eye exams and routine check-ups. Call to confirm your visit.",
        "नियमित आँखों की जाँच होती है। जाने से पहले फ़ोन पर समय पूछ लें।",
    ),
    exam=True,
)

add(
    "sam",
    "SAM Eye Hospital, Centre for Sight",
    "सैम आई हॉस्पिटल",
    "Hazratganj",
    "हज़रतगंज",
    "Rana Pratap Marg, near National PG College Ground, Hazratganj, Lucknow 226001",
    "080 65423666",
    "https://www.centreforsight.net/eye-hospitals-in-india/lucknow/sam-eye-hospital-lucknow",
    EYE,
    (
        "Routine eye checks and walk-in consultations. Call to check today's hours.",
        "नियमित जाँच के लिए बिना अपॉइंटमेंट भी जा सकते हैं। आज का समय फ़ोन पर पूछें।",
    ),
    exam=True,
)

add(
    "agarwal",
    "Dr Agarwals Eye Hospital",
    "डॉक्टर अग्रवाल्स आई हॉस्पिटल",
    "Gomti Nagar",
    "गोमती नगर",
    "First floor, TC-16, Trinity Square, Vibhuti Khand, Gomti Nagar, Lucknow 226010",
    "95949 04481",
    "https://www.dragarwal.com/eye-hospital/lucknow-up/",
    EYE,
    (
        "Complete eye check-ups. Branch hours are Monday to Saturday, 9 am to 8 pm. Confirm the last token by phone.",
        "पूरी आँखों की जाँच। शाखा सोमवार से शनिवार सुबह नौ से रात आठ बजे तक खुलती है। आखिरी टोकन का समय पूछ लें।",
    ),
    exam=True,
    extra={"Vision tests": "https://www.dragarwal.com/eye-hospitals/lucknow/"},
)

ASG = (
    "Comprehensive eye exams. Call ahead for the last registration time.",
    "आँखों की पूरी जाँच होती है। पंजीकरण का आखिरी समय फ़ोन पर पूछें।",
)
add(
    "nirala",
    "ASG Garg Ophthalmic Centre",
    "ए एस जी गर्ग नेत्र केंद्र",
    "Nirala Nagar",
    "निराला नगर",
    "B-54, near JC Hotel, Bans Mandi, Nirala Nagar, Lucknow 226020",
    "0522 2788378",
    "https://www.asgeyehospital.com/hospital/nirala-nagar-lucknow/",
    EYE,
    ASG,
    exam=True,
)
add(
    "asg-gomti",
    "ASG Eye Hospital, Gomti Nagar",
    "ए एस जी आई हॉस्पिटल गोमती नगर",
    "Gomti Nagar",
    "गोमती नगर",
    "NH-II, Vipul Khand IV, Gomti Nagar, Lucknow 226010",
    "0522 4024306",
    "https://www.asgeyehospital.com/hospital/gomtinagar-lucknow/",
    EYE,
    ASG,
    exam=True,
)

add(
    "vrindavan",
    "Lucknow Eye Centre",
    "लखनऊ आई सेंटर",
    "Vrindavan Yojana",
    "वृंदावन योजना",
    "2D/NH-1, Vrindavan Yojana, Raebareli Road, Lucknow 226029",
    "74089 99951",
    "https://lucknoweyecentre.com/",
    EYE,
    (
        "Walk-in eye examinations. Confirm hours before travel.",
        "बिना अपॉइंटमेंट आँखों की जाँच होती है। निकलने से पहले समय पूछ लें।",
    ),
    exam=True,
)

add(
    "rml",
    "Dr Ram Manohar Lohia Institute of Medical Sciences",
    "डॉक्टर राम मनोहर लोहिया आयुर्विज्ञान संस्थान",
    "Gomti Nagar",
    "गोमती नगर",
    "Hospital Block, Vibhuti Khand, Gomti Nagar, Lucknow 226010",
    "0522 6692000",
    "https://www.drrmlims.ac.in/QuickLink/Opd_Schedule",
    notes=(
        "Eye OPD in the Hospital Block, Monday to Saturday. Check test availability by phone.",
        "अस्पताल ब्लॉक में नेत्र ओपीडी सोमवार से शनिवार। जाँच के लिए पहले फ़ोन करें।",
    ),
    public=True,
    services=[
        EYE,
        "Dental care",
        "ENT",
        "Mental health",
        "Orthopaedics",
        "Urology",
        "Cardiology",
        "Dermatology",
        "Nephrology",
        "Paediatrics",
        WOMEN,
        "Cancer care",
    ],
    extra={
        "OPD roster": "https://www.drrmlims.ac.in/Assets/pages/common/Opd_Schedule.pdf"
    },
)

add(
    "rajaji",
    "Eye-Q Rajajipuram",
    "आई क्यू राजाजीपुरम",
    "Rajajipuram",
    "राजाजीपुरम",
    "2025, E Block, near Dena Bank, Rajajipuram, Lucknow 226017",
    "78240 01110",
    "https://www.eyeqindia.com/hospital/eye-hospital-rajajipuram-lucknow/",
    EYE,
    (
        "General eye care. Ask about the specific test before visiting.",
        "सामान्य नेत्र सेवा। अपनी जाँच के बारे में पहले फ़ोन करें।",
    ),
)

add(
    "sun-alambagh",
    "Sun Eye Hospital, Alambagh",
    "सन आई हॉस्पिटल आलमबाग",
    "Alambagh",
    "आलमबाग",
    "57-B, Singar Nagar, Alambagh, Lucknow",
    "72330 12345",
    "https://suneyehospital.com/",
    EYE,
)
add(
    "sun-gomti",
    "Sun Eye Hospital, Gomti Nagar",
    "सन आई हॉस्पिटल गोमती नगर",
    "Gomti Nagar",
    "गोमती नगर",
    "NH-2/2, Vishesh Khand, Shaheed Path, Gomti Nagar, Lucknow",
    "72330 12345",
    "https://suneyehospital.com/",
    EYE,
)
add(
    "chandan",
    "Chandan Hospital",
    "चंदन हॉस्पिटल",
    "Gomti Nagar",
    "गोमती नगर",
    "Vijayant Khand, near Chinhat Flyover, Faizabad Road, Gomti Nagar, Lucknow 226010",
    "0522 6666666",
    "https://www.chandanhospital.in/lucknow/speciality-ophthalmology-lasik-surgery.php",
    services=[EYE],
    extra={"Address": SOURCE},
)
add(
    "max",
    "Max Super Speciality Hospital",
    "मैक्स सुपर स्पेशलिटी हॉस्पिटल",
    "Gomti Nagar",
    "गोमती नगर",
    "Hahnemann Chauraha Road, Viraj Khand 1, Gomti Nagar, Lucknow 226010",
    "92688 80303",
    "https://www.maxhealthcare.in/hospital-network/max-super-speciality-hospital-lucknow",
    services=[EYE],
)

add(
    "civil",
    "Dr Shyama Prasad Mukherjee Civil Hospital",
    "डॉक्टर श्यामा प्रसाद मुखर्जी सिविल अस्पताल",
    "Hazratganj",
    "हज़रतगंज",
    "Hazratganj, Lucknow",
    "",
    DISTRICT,
    "General hospital",
    public=True,
    extra={"ORS listing": ORS},
)
add(
    "sgpgi",
    "SGPGIMS",
    "एस जी पी जी आई",
    "Raebareli Road",
    "रायबरेली रोड",
    "Raebareli Road, Lucknow 226014",
    "0522 2494070",
    "https://sgpgims.org.in/Home/Contact_us.html",
    public=True,
    contact=["Public relations", "जनसंपर्क"],
)
add(
    "charak",
    "Charak Hospital",
    "चरक हॉस्पिटल",
    "Dubagga",
    "दुबग्गा",
    "Hardoi Road, near Safaid Masjid, Dubagga, Lucknow 226003",
    "0522 6664444",
    "https://www.charakhospital.org/",
    services=["Cardiology", "Orthopaedics", "Urology"],
)
add(
    "medanta",
    "Medanta Lucknow",
    "मेदांता लखनऊ",
    "Sushant Golf City",
    "सुशांत गोल्फ सिटी",
    "Sector A, Pocket 1, Sushant Golf City, Amar Shaheed Path, Lucknow 226030",
    "88000 01068",
    "https://www.medanta.org/hospitals-near-me/lucknow-hospital",
    services=["Cancer care"],
)
add(
    "regency",
    "Regency Hospital",
    "रीजेंसी हॉस्पिटल",
    "Khurram Nagar",
    "खुर्रम नगर",
    "Khurram Nagar, Ring Road, Lucknow",
    "92280 52805",
    "https://regencyhealthcare.in/locations/regency-superspeciality-hospital-lucknow/",
)
add(
    "cloudnine",
    "Cloudnine Hospital",
    "क्लाउड नाइन हॉस्पिटल",
    "Gomti Nagar",
    "गोमती नगर",
    "CP-3, near Hahnemann Road, Viraj Khand 4, Gomti Nagar, Lucknow 226010",
    "",
    "https://www.cloudninecare.com/centre/gomti-nagar",
    WOMEN,
)

for key, name, hi, care in [
    (
        "rlb",
        "Rani Laxmi Bai Combined Hospital",
        "रानी लक्ष्मी बाई संयुक्त अस्पताल",
        "General hospital",
    ),
    (
        "avanti",
        "Veerangana Avanti Bai Women Hospital",
        "वीरांगना अवंती बाई महिला अस्पताल",
        WOMEN,
    ),
    (
        "jhalkari",
        "Veerangana Jhalkaribai Mahila Hospital",
        "वीरांगना झलकारी बाई महिला अस्पताल",
        WOMEN,
    ),
]:
    add(
        key,
        name,
        hi,
        "Lucknow",
        "लखनऊ",
        "Lucknow, Uttar Pradesh",
        "",
        ORS,
        care,
        (
            "Listed under Uttar Pradesh on ORS. Confirm the campus and department before travel.",
            "ओ आर एस पर उत्तर प्रदेश में सूचीबद्ध है। निकलने से पहले पता और विभाग जाँचें।",
        ),
        public=True,
    )

LABELS = {
    "eye": EYE,
    "bones": "Orthopaedics",
    "women": WOMEN,
    "ent": "ENT",
    "uro": "Urology",
    "mind": "Mental health",
    "multi": MULTI,
    "cancer": "Cancer care",
    "directory": "Other facilities",
}
for key, name, hi, area, loc, address, phone, tag in DIRECTORY:
    add(
        key,
        name,
        hi,
        area,
        loc,
        address,
        phone,
        SOURCE,
        LABELS[tag],
        (
            "Insurer directory entry. Confirm the address, services and hours before visiting. Coverage is unverified.",
            "बीमा कंपनी की सूची। पता, सेवा और समय की पुष्टि पहले करें। बीमा कवर की पुष्टि नहीं हुई है।",
        ),
        directory=True,
        extra={"Address": ADDRESS_SOURCES[key]} if key in ADDRESS_SOURCES else None,
        contact=["Directory phone", "सूची में दिया फ़ोन"],
    )
