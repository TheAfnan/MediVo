"""Fixed synthetic speech for Phase 3, separate from the human trial."""

from pathlib import Path

from tests.speech_samples import sample

CLIPS = [
    ("en", "Where is the eye clinic?", "directory", "eye"),
    ("hi", "आँखों का विभाग कहाँ है?", "directory", "eye"),
    ("mix", "आई क्लिनिक कहाँ है?", "directory", "eye"),
    ("en", "What should I bring for my eye scan?", "prep", "scan"),
    ("hi", "आँखों के स्कैन के लिए क्या लेकर आऊँ?", "prep", "scan"),
    ("mix", "आई स्कैन कहाँ होगा और क्या लाना है?", "prep", "scan"),
    ("en", "Which doctors can I see for an eye review?", "directory", "review"),
    ("hi", "मेरी अगली मुलाकात कब है?", "status", None),
    ("mix", "रिव्यू के लिए क्या लाना है?", "prep", "review"),
]
if __name__ == "__main__":
    for i, (lang, text, *_) in enumerate(CLIPS):
        path = Path(f"tests/fixtures/clinic{i}.wav")
        if not path.exists():
            path.write_bytes(sample(text, lang))
        print(i, path.stat().st_size, flush=True)
