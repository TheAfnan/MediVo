"""Synthetic inputs for two independent patient sessions. No real recordings."""

from pathlib import Path

LINES = [
    ("en", "morning", "Swap my appointment for the morning."),
    ("en", "noon", "I want to swap my appointment for a noon slot."),
    ("en", "join", "Start matching."),
    ("en", "accept", "I accept the swap."),
    ("en", "decline", "No, thank you."),
    ("hi", "morning", "मुझे सुबह का समय चाहिए। मेरी मुलाकात की अदला बदली करें।"),
    ("hi", "noon", "मुलाकात की अदला बदली करें। बारह से एक बजे के बीच।"),
    ("hi", "join", "हाँ, पुष्टि करें।"),
    ("hi", "accept", "हाँ, मैं सहमत हूँ।"),
    ("hi", "decline", "नहीं, रहने दीजिए।"),
    ("mix", "morning", "मुझे सुबह रिव्यू की अदला बदली करनी है।"),
    ("mix", "noon", "मेरे रिव्यू की अदला बदली करें। लंच टाइम में।"),
    ("mix", "join", "हाँ, कन्फर्म कर दो।"),
    ("mix", "accept", "हाँ, कन्फर्म कर दो।"),
    ("mix", "decline", "नहीं, मेरा टाइम मत बदलो।"),
]


def clip(i):
    return Path(f"tests/fixtures/swap{i}.wav")


if __name__ == "__main__":
    from server.speech import SpeechError, transcribe
    from tests.speech_samples import sample

    for i, (lang, intent, text) in enumerate(LINES):
        if not clip(i).exists():
            clip(i).write_bytes(sample(text, lang))
        try:
            print(i, intent, transcribe(clip(i).read_bytes(), "auto"), flush=True)
        except SpeechError as e:
            print(i, e, flush=True)
