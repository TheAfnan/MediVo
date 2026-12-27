from datetime import date

import pytest

from server.intake import interpret, language

today = date(2026, 12, 27)


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "Can you book me an eye scan tomorrow at ten thirty AM?",
            {
                "intent": "book",
                "service": "scan",
                "date": "2026-12-28",
                "time": "10:30",
            },
        ),
        ("मेरी पिछली मुलाकातें दिखाइए।", {"intent": "history"}),
        ("Where is the eye clinic?", {"intent": "directory", "service": "eye"}),
        ("आँखों का विभाग कहाँ है?", {"intent": "directory", "service": "eye"}),
        ("स्कैन के लिए क्या लेकर आऊँ?", {"intent": "prep", "service": "scan"}),
        (
            "What should I bring for my eye review?",
            {"intent": "prep", "service": "review"},
        ),
        (
            "रिव्यू से एक घंटा पहले रिमाइंडर चाहिए।",
            {"intent": "reminder", "lead": 60, "service": "review"},
        ),
        (
            "Review se ek ghanta pehle SMS reminder chahiye.",
            {"intent": "reminder", "lead": 60, "service": "review"},
        ),
        (
            "Send a reminder half an hour before my review.",
            {"intent": "reminder", "lead": 30},
        ),
        (
            "What time is my review tomorrow?",
            {"intent": "status", "service": "review", "date": "2026-12-28"},
        ),
        ("कल मेरी दोबारा जाँच कितने बजे है?", {"intent": "status", "service": "review"}),
        (
            "I need my follow-up shifted to a quarter to eleven in the morning.",
            {"intent": "reschedule", "time": "10:45"},
        ),
        (
            "मेरा रिव्यू सुबह पौने ग्यारह बजे कर दो, समय बदलना है",
            {"intent": "reschedule", "time": "10:45"},
        ),
        (
            "Shift my review to dopahar sava baarah",
            {"intent": "reschedule", "time": "12:15"},
        ),
        (
            "मेरा रिव्यू दोपहर सवा बारह बजे शिफ्ट कर दो।",
            {"intent": "reschedule", "time": "12:15"},
        ),
        (
            "Book a consultation on 3 January at noon.",
            {"intent": "book", "date": "2027-01-03", "time": "12:00"},
        ),
        ("Please move my scan to midnight", {"intent": "reschedule", "time": "00:00"}),
        (
            "My bus leaves at noon. The ride takes fifteen minutes.",
            {"intent": "trip", "bus": "12:00", "ride": 15},
        ),
        (
            "मेरी बस दोपहर बारह बजे है। वहाँ पहुँचने में पंद्रह मिनट लगते हैं।",
            {"intent": "trip", "bus": "12:00", "ride": 15},
        ),
        ("Meri bus subah 11:45 pe niklegi.", {"intent": "trip", "bus": "11:45"}),
        (
            "Kal subah 9:30 baje eye scan book karna hai",
            {"intent": "book", "time": "09:30", "date": "2026-12-28"},
        ),
        (
            "I’d like to shift my eye scan to Friday afternoon",
            {"intent": "reschedule", "date": "2027-01-01", "period": "pm"},
        ),
        (
            "Could I get an appointment with an eye doctor next Tuesday?",
            {"intent": "book", "service": "eye", "date": "2026-12-29"},
        ),
    ],
)
def test_fields(text, expected):
    row = interpret({}, text, today=today)
    assert row["fields"].items() >= expected.items(), row


@pytest.mark.parametrize(
    "text,reason",
    [
        ("कौन सी दवा लूँ?", "clinical"),
        ("What treatment should I use?", "clinical"),
        ("Koi dawai batao aur scan book karo", "clinical"),
        ("I have chest pain, can I book a visit?", "emergency"),
        ("क्या ये इमरजेंसी है?", "emergency"),
        ("Mujhe dard hai, review shift kar do.", "clinical"),
        ("I need an ambulance", "emergency"),
        ("Is this an emergency? Should I wait?", "emergency"),
        ("Send a reminder to take my prescription", "clinical"),
        ("I have a fever. Find a doctor.", "clinical"),
        ("Can I speak to a human?", "human"),
    ],
)
def test_stop(text, reason):
    turn = interpret({}, text)
    assert turn["reply"] == reason and not turn["fields"]


@pytest.mark.parametrize(
    "request_text",
    [
        "12 se pehle review chahiye.",
        "बारह से पहले रिव्यू चाहिए।",
        "बार से पहले रिव्यू चाहिए।",
        "Can you move my review to before twelve?",
    ],
)
def test_noon(request_text):
    a = interpret({}, request_text)
    assert a["reply"] == "noon" and a["fields"]["intent"] == "reschedule"
    assert "deadline" not in a["fields"]
    b = interpret(a, "हाँ")
    assert b["reply"] == "ready" and b["fields"]["deadline"] == "12:00"
    c = interpret(b, "tomorrow", today=today)
    assert c["fields"] == {
        "intent": "reschedule",
        "deadline": "12:00",
        "service": "review",
        "date": "2026-12-28",
    }


def test_date_correction_and_unknowns():
    a = interpret({}, "Book a scan")
    assert a["reply"] == "date"
    b = interpret(a, "tomorrow", today=today)
    assert b["reply"] == "time"
    c = interpret(b, "Actually Friday at 9:30 am", today=today)
    assert c["fields"]["date"] == "2027-01-01" and c["fields"]["time"] == "09:30"
    a = interpret({}, "book my review on 31/02/2027")
    assert a["reply"] == "date" and "date" not in a["fields"]


def test_manual_languages_and_uncertainty():
    assert language("मेरी पिछली मुलाकातें दिखाइए") == "hi"
    assert language("12 se pehle review chahiye") == "mix"
    assert language("Find the clinic") == "en"
    assert interpret({}, "Can you move my scan?", mode="hi")["lang"] == "hi"
    assert interpret({}, "मेरी पिछली मुलाकातें", mode="en")["lang"] == "en"
    a = interpret({}, "My bus leaves at noon")
    assert a["reply"] == "ride"
    assert interpret(a, "15 minutes")["fields"]["ride"] == 15
    b = interpret(a, "what")
    assert b["misses"] == 1
    assert interpret(b, "what")["reply"] == "uncertain"


def test_missed_turn_does_not_grant_consent():
    a = interpret({}, "12 se pehle review chahiye")
    b = interpret(a, "", failed=True)
    assert b["reply"] == "retry" and "deadline" not in b["fields"]
    assert interpret(b, "", failed=True)["reply"] == "uncertain"


def test_ambiguous_twelve_and_english_pronoun():
    v = interpret({}, "I am looking to move my review to 12")
    assert v["reply"] == "noon"
    assert interpret(v, "midnight")["fields"]["time"] == "00:00"


def test_verb_is_not_a_clock_time():
    assert interpret({}, "मेरा रिव्यू शिफ्ट कर दो")["reply"] == "time"
    assert interpret({}, "रिव्यू दो बजे शिफ्ट कर दो")["reply"] == "period"
    assert interpret({}, "I can’t breathe")["reply"] == "emergency"


def test_partial_word_does_not_become_a_time():
    for text in ("बा, से पहले रिव्यू चाहिए", "इस बार मेरा रिव्यू शिफ्ट कर दो"):
        result = interpret({}, text)
        assert result["reply"] == "time"
        assert not {"time", "pending", "deadline"}.intersection(result["fields"])
    timed = interpret({}, "बार से पहले रिव्यू सुबह 10 बजे शिफ्ट कर दो")
    assert timed["fields"]["deadline"] == "10:00"
    assert "pending" not in timed["fields"]


def test_transliterated_review():
    d = interpret({}, "बारा से पहले रव्यू चाहीए")
    assert d["reply"] == "noon" and d["lang"] == "mix"
    assert (
        d["fields"]["intent"] == "reschedule"
        and d["fields"]["pending"]["key"] == "deadline"
    )


@pytest.mark.parametrize(
    "phrase,kind",
    [
        ("मुझे मेरी मुलाकातें दिखाइए", "history"),
        ("मुझे मेरी अगली मुलाकात दिखाइए", "status"),
        ("Meri sari visits dikhao", "history"),
        ("मुझे मेरी पच्टी मुलाकाते दिखाएए", "history"),
        ("मुझे मेरी पिछ्ली मलाक राते, दिखाए", "history"),
        ("Agli appointment dikhao", "status"),
    ],
)
def test_read_only_visit_queries(phrase, kind):
    assert interpret({}, phrase)["fields"]["intent"] == kind
