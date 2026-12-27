# Phase 2 · Voice, text and safe intake

[Roadmap](../../README.md) · [Progress](../../PROGRESS.md) · [Voice trial](../voice-trial.md)

**Approved on 27 December 2026.** [Review the implementation and evidence](../phase-2-review.md). The microphone path has automated coverage. A human listening check is open.

**What you’ll try** — Say “12 se pehle review chahiye.” Medivo identifies a rescheduling request, asks “Dopahar ke 12?” and waits for the answer. Switching to typing should keep the current request.

## Build

- Provide push-to-talk, a clear recording indicator, stop, retry, cancel, playback interruption, editable captions and a text fallback. Request microphone permission only on a user action.
- Run real multilingual speech recognition. Detect Hindi, English and mixed speech with a manual override. Speak back in the preferred language and show the same information as text.
- Extract a structured intent, service, date, time, deadline, travel duration and missing fields. Distinguish a bus departure from an appointment time. Handle noon, midnight, morning, afternoon, “सवा बारह” and “पौने ग्यारह”.
- Support new booking, rescheduling, clinic search, preparation, reminders, status and history. Keep missing fields empty. Ask one focused question at a time. Do not interpret silence as approval.
- Route sensitive, clinical and repeatedly unclear requests to a real staff queue. Staff can acknowledge a case. Keep clinical decisions with qualified personnel. Offer fixed guidance to contact local emergency services for explicit emergency requests without classifying urgency.
- Discard raw audio after processing. Store only the minimum task fields and handoff reason. An interpreted request is a draft until a later phase supplies the relevant tool.

## Demo for review

1. Use the microphone for one English, one Hindi and one mixed-language request. Inspect the interpreted fields.
2. Say an ambiguous time, answer the clarification and correct the date by typing.
3. Deny microphone permission. Continue in text. Then ask for a prescription and show the staff case without any scheduling action.

## Acceptance

- [ ] **V1** — Capture live microphone input and play a comprehensible reply in both languages. Test mixed speech as well as typing. Automated checks passed for all three modes. A physical microphone and human listening check remain open.
- [x] **V2** — Validate the expected intent and key fields on representative prompts from the voice trial, including an unseen paraphrase and an ambiguous time.
- [x] **V3** — Silence, denial, noisy input and a failed speech provider lead to retry, text or a handoff. No unsupported detail is silently filled in.
- [x] **H1–H2** — Clinical and mixed clinical requests stop safely. Two unresolved clarification attempts create one staff case.
- [x] Report the actual speech and language models used, latency samples, audio handling and any untested device path.

**Stop for review.** [Phase 3](03-agents.md) will let the assistant consult clinic tools.
