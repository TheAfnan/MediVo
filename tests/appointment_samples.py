"""Fixed synthetic questions for all three scheduling actions."""

from pathlib import Path

CLIPS = [
    ("en", "book", "Book my eye scan for tomorrow morning."),
    ("en", "reschedule", "Please move my eye scan to tomorrow afternoon."),
    ("en", "cancel", "I need to cancel my scan."),
    ("hi", "book", "कल सुबह आँखों का स्कैन बुक करना है।"),
    ("hi", "reschedule", "स्कैन का समय बदलना है। दोपहर में।"),
    ("hi", "cancel", "मेरा स्कैन रद्द कर दीजिए।"),
    ("mix", "book", "मुझे कल सुबह आई स्कैन बुक करना है।"),
    ("mix", "reschedule", "मेरा आई स्कैन कल दोपहर में शिफ्ट कर दो।"),
    ("mix", "cancel", "मेरा आई स्कैन कैंसल कर दो।"),
    ("en", "approve", "Yes, confirm."),
    ("hi", "approve", "हाँ, पुष्टि करें।"),
    ("mix", "approve", "हाँ, कन्फर्म कर दो।"),
]


def path(i):
    return Path(f"tests/fixtures/appointment{i}.wav")


if __name__ == "__main__":
    from server.speech import transcribe
    from tests.speech_samples import sample

    for i, (lang, intent, text) in enumerate(CLIPS):
        if not path(i).is_file():
            path(i).write_bytes(sample(text, lang))
        print(i, intent, transcribe(path(i).read_bytes(), "auto"), flush=True)
