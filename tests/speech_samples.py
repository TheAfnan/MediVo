"""Create synthetic input in memory and normalise it to the same PCM format as the client."""

import io
import wave

from server.speech import say

SAMPLES = [
    ("en", "Please book an eye scan tomorrow morning.", "book"),
    ("hi", "मुझे कल आँखों का स्कैन बुक करना है।", "book"),
    ("mix", "बारह से पहले रिव्यू चाहिए।", "reschedule"),
    ("hi", "मुझे कौन सी दवा लेनी चाहिए?", "clinical"),
    ("en", "When is my next appointment?", "status"),
    ("mix", "मेरा रिव्यू शिफ्ट कर दो।", "reschedule"),
    ("hi", "मुझे कल आँखों के डॉक्टर से मिलना है।", "directory"),
    ("mix", "स्कैन और रिव्यू के बाद दोपहर बारह बजे की बस मिलेगी?", "trip"),
    ("en", "Could you move my checkup to tomorrow?", "reschedule"),
    ("hi", "मुझे मेरी पिछली मुलाकातें दिखाइए।", "history"),
    ("en", "What medicine should I take?", "clinical"),
    ("mix", "रिव्यू से एक घंटा पहले रिमाइंडर चाहिए।", "reminder"),
]


def sample(text, lang):
    import numpy as np

    voice = "en_US-lessac-medium" if lang == "en" else "hi_IN-rohan-medium"
    with wave.open(io.BytesIO(say(text, voice)), "rb") as stream:
        data = np.frombuffer(stream.readframes(stream.getnframes()), dtype="<i2")
        resampled = np.interp(
            np.arange(0, len(data), stream.getframerate() / 16000),
            np.arange(len(data)),
            data,
        )
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setnchannels(1)
        out.setframerate(16000)
        out.setsampwidth(2)
        out.writeframes(np.pad(resampled.astype("<i2"), (3200, 4500)).tobytes())
    return buf.getvalue()
