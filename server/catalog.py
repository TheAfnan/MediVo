"""Reviewed fictional clinic data. Only allowlisted revisions can reach patients."""

from psycopg.types.json import Jsonb

EYE = ["Jaipur Eye Clinic", "जयपुर नेत्र क्लिनिक"]
DENTAL = ["Jaipur Dental Clinic", "जयपुर दंत क्लिनिक"]
SLIP = [
    "Bring your booking slip.",
    "अपनी बुकिंग की पर्ची साथ लाएँ।",
    "अपनी बुकिंग स्लिप साथ लाएँ।",
]
CARD = [
    "Bring your visit card.",
    "अपना मुलाकात कार्ड साथ लाएँ।",
    "अपना विज़िट कार्ड साथ लाएँ।",
]
PROVIDERS = {
    "A": ["Dr. Nisha Patel", "डॉ. निशा पटेल"],
    "B": ["Dr. Amit Roy", "डॉ. अमित रॉय"],
    "C": ["Dr. Neha Patel", "डॉ. नेहा पटेल"],
    "D": ["Dr. Arav Jain", "डॉ. आरव जैन"],
}
SERVICES = {
    "scan": (["Eye scan", "आँखों का स्कैन"], ["Imaging", "इमेजिंग विभाग"], 2, 2, [], SLIP),
    "review": (
        ["Eye review", "आँखों की दोबारा जाँच"],
        ["Ophthalmology", "नेत्र विभाग"],
        2,
        5,
        ["A", "B"],
        SLIP,
    ),
    "consult": (
        ["Eye consultation", "नेत्र परामर्श"],
        ["Consultations", "परामर्श विभाग"],
        2,
        5,
        ["C"],
        SLIP,
    ),
    "dental": (
        ["Dental check-up", "दाँतों की जाँच"],
        ["Dentistry", "दंत विभाग"],
        1,
        3,
        ["D"],
        CARD,
    ),
}
RELEASE = {}
for code, (name, dept, desk, room, providers, items) in SERVICES.items():
    clinic = DENTAL if code == "dental" else EYE
    address = (
        ["Bani Park, Jaipur", "बनी पार्क, जयपुर"]
        if code == "dental"
        else ["Malviya Nagar, Jaipur", "मालवीय नगर, जयपुर"]
    )
    RELEASE[("directory", code, 2)] = {
        "service": code,
        "name": name,
        "department": dept,
        "clinic": clinic,
        "area": address,
        "room": room,
        "providers": {k: PROVIDERS[k] for k in providers},
    }
    RELEASE[("guide", code, 3)] = {
        "service": code,
        "source": [clinic[0] + " · Visit guide", clinic[1] + " · मुलाकात निर्देश"],
        "desk": desk,
        "bring": items,
    }


def seed_catalog(c):
    for (kind, code, rev), payload in RELEASE.items():
        c.execute(
            "INSERT INTO clinic_sources(kind,service,revision,payload) VALUES (%s,%s,%s,%s)",
            (kind, code, rev, Jsonb(payload)),
        )
    c.execute("""INSERT INTO clinic_sources(kind,service,revision,payload,approved,valid_from,valid_until)
    VALUES ('guide','scan',2,'{"desk": 6}',false,now()-interval '2 years',now()-interval '1 year')""")


class SourceProblem(Exception):
    pass


def lookup(c, kind, code):
    rows = c.execute(
        """SELECT revision,payload,valid_from<=now() AND now()<valid_until AS current
       FROM clinic_sources WHERE approved AND service=%s AND kind=%s ORDER BY revision DESC""",
        (code, kind),
    ).fetchall()
    current = [r for r in rows if r["current"]]
    if not current:
        raise SourceProblem("expired" if rows else "missing")
    if len(current) != 1:
        raise SourceProblem("conflict")
    row = current[0]
    # The reviewed manifest also constrains translations and the applicable service.
    if row["payload"] != RELEASE.get((kind, code, row["revision"])) or not isinstance(
        row["payload"], dict
    ):
        raise SourceProblem("unapproved")
    return {**row["payload"], "revision": row["revision"]}


def directory(c, service, provider):
    if c.execute(
        "SELECT 1 FROM demo_conditions WHERE fault='directory_offline'"
    ).fetchone():
        raise SourceProblem("offline")
    if service == "unknown" or provider == "unknown":
        return []
    codes = (
        SERVICES.keys()
        if not service
        else ["scan", "review", "consult"]
        if service == "eye"
        else [service]
    )
    out = []
    for code in codes:
        entry = lookup(c, "directory", code)
        if provider:
            entry["providers"] = {
                k: v
                for k, v in entry["providers"].items()
                if k == provider or (provider == "patel" and k in ("A", "C"))
            }
            if not entry["providers"]:
                continue
        out.append(entry)
    return out


def verified_visits(c, db, uid, service=None, provider=None, history=False, day=None):
    state = "completed" if history else "confirmed"
    rows = c.execute(
        """SELECT * FROM visits WHERE owner=%s AND state=%s
        AND (%s::date IS NULL OR (starts AT TIME ZONE 'Asia/Kolkata')::date=%s::date)
        ORDER BY starts""",
        (uid, state, day, day),
    ).fetchall()
    result = []
    for row in rows:
        visit = db.visit_data(row)
        if service and service != "eye" and service != visit["service"]:
            continue
        if provider and provider != visit["clinician"]:
            continue
        result.append(
            {k: visit[k] for k in ("service", "starts", "state", "room", "clinician")}
        )
    return result[::-1] if history else result
