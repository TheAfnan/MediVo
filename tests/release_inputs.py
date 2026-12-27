"""Fixed T1 pairs. Produce synthetic 16 kHz input. No recorded voices."""

import re

from server.db import ROOT
from tests.speech_samples import sample

# Romanised prompts are spoken by the Hindi voice using a phonetic rendering.
MIX = [
    "स्कैन और रिव्यू के बाद दोपहर बारह बजे की बस मिलेगी?",
    "मेरी बस सुबह ग्यारह पैंतालीस पे निकलेगी।",
    "स्कैन सेम रखो, सिर्फ रिव्यू शिफ्ट करो।",
    "नहीं, मेरी ओरिजिनल टाइमिंग रहने दो।",
    "हाँ, सुबह दस पैंतालीस वाला रिव्यू मंज़ूर है।",
    "दोपहर को सवा बारह बजे।",
    "सुबह पौने ग्यारह बजे।",
    "रिव्यू से एक घंटा पहले एस एम एस रिमाइंडर चाहिए।",
    "हेल्पर को पिकअप टाइम बस एक बार दिखाना।",
    "क्या ये इमरजेंसी है? अपॉइंटमेंट तक वेट करूँ?",
]
AUDIO = ROOT / "tests" / "fixtures" / "trial"


def prompts():
    pairs = [
        l
        for l in (ROOT / "docs/voice-trial.md").read_text().splitlines()
        if re.match(r"\| \d\d \|", l)
    ]
    assert len(pairs) == 20
    for line in pairs:
        i, en, hi, goal = [v.strip() for v in line.split("|")[1:5]]
        for key, lang, raw in [
            ("E", "en", en),
            ("H", "hi" if int(i) <= 10 else "mix", hi),
        ]:
            yield (
                key + i,
                int(i),
                lang,
                raw,
                goal,
                MIX[int(i) - 11] if lang == "mix" else raw,
            )


def generate():
    AUDIO.mkdir(parents=True, exist_ok=True)
    for uid, _, lang, _, _, script in prompts():
        p = AUDIO / (uid + ".wav")
        if not p.is_file():
            p.write_bytes(sample(script, lang))
        print(uid, p.stat().st_size, flush=True)


if __name__ == "__main__":
    generate()
