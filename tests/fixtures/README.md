# Synthetic microphone fixtures

The first 12 short spoken prompts were synthesized with Piper for a non-commercial prototype. No patient audio or human test calls are included. The index in each filename matches the synthetic input list in [speech_samples.py](../speech_samples.py).

English uses Lessac. Hindi and mixed input use Rohan. Medivo itself speaks with Lessac and Priyamvada. Speech is mono 16 kHz PCM. Original model cards and dataset links are in the licenses directory. Do not use these results as human recognition scores.

Run `.venv/bin/python -m tests.voice_eval` at the project root to reproduce the offline regression check. Source clips stay fixed between runs. To create other samples, install the optional model using `.venv/bin/python -m server.download_models --tests` and call `sample(text, lang)` from the generator. Natural variation in synthesized audio can change the result.


## Clinic queries

The nine clinic fixtures are separate from the original twelve. [clinic_samples.py](../clinic_samples.py) lists the prompt, language, expected intent and service. They use the same synthetic voices. Run the isolated server first, then use `.venv/bin/python -m tests.clinic_audio` from the project root.

| File | Speech |
|---|---|
| clinic0.wav | English eye clinic search |
| clinic1.wav | Hindi eye department search |
| clinic2.wav | Hinglish eye clinic search |
| clinic3.wav | English scan guide |
| clinic4.wav | Hindi scan guide |
| clinic5.wav | Hinglish scan location and guide |
| clinic6.wav | English provider search |
| clinic7.wav | Hindi next visit |
| clinic8.wav | Hinglish review guide |

## Appointment recordings

The twelve synthetic mono WAV files are defined in [appointment_samples.py](../appointment_samples.py). They exercise the real transcription and synthesis services. Each language has three requests and a separate reusable confirmation. The clips use fictional requests and contain no human recordings.

| Language | Book | Reschedule | Cancel | Confirm |
|---|---|---|---|---|
| English | appointment0.wav | appointment1.wav | appointment2.wav | appointment9.wav |
| Hindi | appointment3.wav | appointment4.wav | appointment5.wav | appointment10.wav |
| Hinglish | appointment6.wav | appointment7.wav | appointment8.wav | appointment11.wav |

## Private swap recordings

[exchange_samples.py](../exchange_samples.py) lists the selected synthetic phrases. Each group contains a morning request, a noon request, consent to search, approval of a specific offer and a refusal, in that order. English uses swap0–4.wav, Hindi uses swap5–9.wav and Hinglish uses swap10–14.wav. The two short Hinglish confirmations use the same phrase, sent separately at different stages. The accompanying swap-captions.json preserves the imperfect transcripts from this run for regression tests. The [audio runner](../exchange_audio.py) verifies that a refusal protects both visits before attempting a new exchange. These clean clips are functional fixtures. They cannot measure recognition accuracy with human speakers.

## Appointment time recordings

The [recovery audio test](../recovery_audio.py) submits the six selected Piper recordings below through automatic speech recognition. The suffix **correct** means Medivo should correct an intentionally wrong answer. **Matched** is the answer that agrees with the new 10:45 AM visit. The [sample helper](../speech_samples.py) generated the audio.

| Files | First recording, correct.wav | Second recording, matched.wav |
|---|---|---|
| repeat-en-* | My appointment is at a quarter past twelve in the afternoon. | My appointment is at ten forty five in the morning. |
| repeat-hi-* | सवा बारह। | पौने ग्यारह। |
| repeat-mix-* | मेरा रिव्यू दोपहर सवा बारह बजे है। | मेरी अपॉइंटमेंट सुबह पौने ग्यारह बजे है। |

The two short Hindi captions triggered low-confidence warnings. Review what you hear and edit any misheard words before sending. These are reproducible test cases. They do not measure human speech accuracy.

The separate [browser microphone check](../recovery-mic.mjs) uses **repeat-hi-full.wav** for “मेरी मुलाकात दोपहर सवा बारह बजे है।” and the Hinglish matched clip above. A short Hindi microphone trial produced an incomplete caption and a clarification prompt. The system did not guess the missing hour.

## Phase 7 · Local SMS and one-time pickup

The twelve `follow-*.wav` files are synthetic Piper inputs produced with the existing [sample renderer](../speech_samples.py). The English voice is Lessac and the Hindi and mixed inputs use Rohan. The confirmation recordings reuse the earlier appointment fixtures with separate confirmation turns. These files contain no real callers. In [the audio runner](../follow_audio.py), each language has the sequence `reminder → yes → pickup → helper → yes`. Use a fresh test calendar. The [observed captions](../../evidence/phase7-audio.json) include recognition mistakes and flags. Do not interpret this selected set as an accuracy benchmark.

## Phase 8 trial

The trial folder contains 40 fixed, computer-generated WAVs. E01–E20 are English, H01–H10 Hindi and H11–H20 Hinglish. See the [test script](../../docs/voice-trial.md) and [phonetic renderings](../release_inputs.py). The automatic recognizer is given only the audio. Its first response, including a possible clarification, counts toward the separate synthetic results. Any subsequent typed correction is recorded independently. These fixtures contain no human recordings.

The six opd WAVs feed the Phase 10A browser test, one search and one follow-up per language. They use tests.speech_samples.sample with Lessac for English and Rohan for Hindi and Hinglish. The prompts are “Find an eye hospital in Delhi.” and “I will arrive on Saturday at ten A M.”, “दिल्ली में आँखों का अस्पताल बताइए।” and “शनिवार सुबह दस बजे।”, and “दिल्ली में आई हॉस्पिटल दिखाओ।” and “सैटरडे सुबह दस बजे।” No patient audio is included.

The three Phase 10B city WAVs use the same generator and voices. The search prompts are “Find a hospital in Chandigarh.”, “ऋषिकेश में एम्स का समय बताइए।” and “गोवा में आयुर्वेद हॉस्पिटल दिखाओ।” The second turn uses the corresponding Phase 10A Saturday arrival fixture. Run with TEST_PART=cities.

Phase 10C uses six synthetic microphone clips for `TEST_PART=portal`. The `portal-{en,hi,mix}-book.wav` and `-open.wav` pairs use the same Piper voices as the other call fixtures. They contain respectively “Book an appointment in Chandigarh” and “Open the portal”, “ऋषिकेश में एम्स का अपॉइंटमेंट बुक करो” and “पोर्टल खोलो”, and “दिल्ली एम्स का अपॉइंटमेंट बुक करो” and “पोर्टल ओपन करो”. No patient data or OTP is recorded.

Phase 10D adds six synthetic clips for `TEST_PART=lucknow` with the same generator and voices. The `lucknow-{en,hi,mix}-exam.wav` prompts are “Which hospital is best for an eye test in Lucknow?”, “मुझे लखनऊ में आँखों की जाँच करवानी है। कौन सा अस्पताल अच्छा है?” and “मुझे लखनऊ में आई टेस्ट करवाना है। कौन सा हॉस्पिटल बेस्ट है?” Their `-pick.wav` follow-ups are “First one.”, “पहला विकल्प।” and “अलीगंज।” The voice-note test reuses the three search prompts.

Phase 11 uses the Lucknow eye-test queries and three additional synthetic Piper clips in `TEST_PART=care`. The `lucknow-{en,hi,mix}-save.wav` recordings are “Save the second hospital.”, “दूसरा अस्पताल सहेजें।” and “दूसरा हॉस्पिटल सेव करो।” When Chrome mishears the verb and Medivo asks for confirmation, the test supplies a separate `follow-{language}-yes.wav`. No microphone responses are mocked.
