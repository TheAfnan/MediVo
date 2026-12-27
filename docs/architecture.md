# System design

[Roadmap](../README.md) · [Feature coverage](coverage.md) · [Acceptance tests](acceptance.md)

**Scope today.** The [directory and visit guides](phase-3-review.md) use a LangGraph state graph. [Phase 4 scheduling](phase-4-review.md) runs a deterministic branch of the same authenticated turn endpoint. Voice and touch share versioned, encrypted PostgreSQL checkpoints. Proposals expire after five minutes. The service validates the clinic revision, locks the calendar and affected visits, and rechecks availability before applying the change and logging a receipt in one transaction. A separate status read checks the resulting records before the UI shows a verified result.

**[Private swaps](phase-5-review.md)** use a separate request per patient. The calendar looks for ordinary vacancies first. A matching request can wait 20 minutes. Eligible requests are considered in order of joining, with a stable ID for ties. Separate five-minute offers bind each response to the signed-in patient, a specific proposal and the current version. The dashboard and assistant read only that patient's view. A changed request invalidates the previous decision.

The second approval locks the calendar and rechecks both visits, consents and clinic rules. A single transaction writes both replacements, histories and receipts or rolls back the pair. Ordinary calendar changes retire competing offers. After commit, the service checks both saved appointments against the receipts. A discrepancy opens private staff cases. Staff can repeat verification without executing the exchange again. A database trigger retires unused follow-ups whenever the source visit changes.

**[Reminders and passes](phase-7-review.md)** use encrypted conversation checkpoints and fresh appointment reads. Each positive decision applies to one five-minute offer, appointment version, intended recipient and delivery or pickup time. The receipt is checked in a separate read after commit. A missing receipt shows as unverified.

A worker checks the local PostgreSQL queue every two seconds while the service runs. Delivery locks the appointment before the job, rechecks its revision and permission, then writes the encrypted test SMS and delivery status in one transaction. A unique inbox key prevents duplicates. After failed delivery the worker backs off for two seconds, then four seconds. Three failed attempts stop the job. A PIN-protected staff control moves a single simulated job to its due time without changing any other clock.

Pickup links carry a random reference in the URL fragment. Reading the page reveals no visit data. The only disclosure endpoint verifies the selected helper and their separate demo PIN, locks the visit and grant, and transitions a live pass to used before returning the gate and pickup timestamp. A used or invalid grant gives the same denial as a wrong helper. The helper page has no patient navigation.

## Interrupted calls and time checks

On a pause, network interruption or failed turn delivery, the browser stops recording and playback. It displays a lock screen. A non-sensitive browser flag keeps a reload from showing cached patient data. If offline, the browser contacts the server to revoke the old session when connectivity returns. The server links a short-lived opaque return cookie to the patient’s active request. A login for that patient must be newer than the interruption. A retry of the same recovery by the fresh session can read the same result.

Recovery locks the patient’s request and reconciles the current calendar. It revalidates an outstanding offer, checks both records of a completed swap and checks a saved booking against its receipt. A caller cannot repeat an approval through the recovery endpoint. A discrepancy that cannot be verified goes to staff. An expired draft or changed visit requires a fresh request.

A time check belongs to a single visit, owner, revision and start time. A submitted answer must include the current check and attempt number. The server re-reads the visit under lock and compares the spoken time and any stated date in IST. A missing AM or PM may need another turn. A first mismatch gives the saved time, and a second mismatch opens a dedicated staff case for that visit. Staff resolution is recorded separately from patient confirmation. These operations never change the appointment. [Phase 6 evidence](phase-6-review.md) includes the redacted sequence.

**Proposed design.** The first release is a browser-based healthcare administration prototype using synthetic records. It must work with a microphone, a keyboard and separate browser sessions. Public deployment, real clinical data, telephony and a live SMS gateway are outside the default build.

## One request through the system

~~~mermaid
flowchart TD
    UI["Patient · voice or text"] --> API["FastAPI · session and permissions"]
    API --> IN["Intake · language, intent, missing details"]
    IN -->|clinical or unresolved| HR["Staff queue"]
    IN -->|clear administrative request| LG["LangGraph planner"]
    LG <--> MEM[("PostgreSQL · task, consent, history")]
    LG --> GUIDE["Clinic guide"]
    GUIDE --> DIR["Approved directory and instructions"]
    DIR --> LG
    LG --> AP["Appointments · search and check travel"]
    AP --> CONF["Ask the affected patients"]
    CONF -->|specific approval| CAL["Calendar · one transaction"]
    CONF -->|decline or expiry| KEEP["Keep existing appointments"]
    CAL --> CHECK["Verification · read saved state"]
    CHECK -->|known conflict| LG
    CHECK -->|unresolved status| HR
    CHECK -->|verified| TELL["Read back and ask patient to repeat"]
    TELL -->|two mismatches| HR
    TELL -->|correct| FOLLOW["Ask each permission separately"]
    FOLLOW -->|SMS| REM["Reminders · schedule and verify receipt"]
    FOLLOW -->|pickup| PASS["Helper · redeem once"]
    FOLLOW -->|decline both| END["Private visit summary"]
    REM --> END
    PASS --> END
~~~

The diagram shows a scheduling request. A directory search can finish after a sourced answer. A guide request checks the selected service, its current guide and the signed-in caller’s visits. A reminder for an existing visit can start by verifying the selected visit. The planner chooses only the steps needed.

## Proposed technology choices

| Part | Choice | Why it fits |
|---|---|---|
| Patient and staff interfaces | React, TypeScript and Vite | Responsive screens, microphone controls, clear status changes and separate role views |
| Backend | Python, FastAPI, typed request schemas | Central validation and inspectable tool contracts |
| Database | PostgreSQL with migrations, row locks and unique constraints | Durable tasks, permissions and atomic two-person exchanges |
| Voice | Whisper small through faster-whisper with Silero voice detection and Piper speech output in English, Hindi and Hinglish | Real audio after initial model download. Test both languages on the target hardware |
| Understanding | Bounded multilingual intent parsing and service aliases with explicit clarification | Local processing without paid credentials. The tested application uses deterministic rules after transcription |
| Planner | LangGraph with database checkpoints and narrowly scoped Python tools | Explicit pauses, resumable state and visible tool decisions |
| Clinic sources | PostgreSQL directory and versioned, approved guide records with bilingual search terms | Traceable answers and predictable handling of conflicting instructions |
| Follow-up | Database-backed job queue, worker and test inbox | Real scheduling, deduplication and receipts without sending external messages |
| Operations | Docker Compose where supported, documented native launch, OpenTelemetry, pytest and Playwright | Reproducible startup, redacted metrics, API and browser evidence |

The deck names GPT-4.1 mini and Azure Speech. Keep provider interfaces compatible with these options. The proposed local default avoids depending on keys. If cloud adapters are later enabled, require explicit permission for data transfer and credentials outside the repository. Record which provider actually ran. Text mode stays available during a voice outage. A text-only run cannot pass the voice gate.

## What each agent may do

| Role | Allowed | Must stop when |
|---|---|---|
| Intake | Detect language, parse a structured request, collect missing facts, request identity verification | The patient is unverified for private work, the request is clinical or ambiguity persists |
| Clinic guide | Search approved providers, services and preparation records | Guidance is missing, expired, contradictory or needs medical judgement |
| Appointments | Read availability, calculate trip feasibility, create offers and request an authorised transaction | The request changed, approval is absent, priority is protected or timing fails |
| Verification | Independently read appointment and reminder status, compare expected and saved values | The outcome cannot be established or records disagree |
| Reminders | Schedule, check, cancel or supersede a consented job for a verified visit | Consent or the current appointment version is missing |

The planner cannot grant itself permissions. Model output proposes an intent or tool. The server validates roles, fields, scope, policy, resource versions and consent at the point of use. The model never receives credentials, another patient’s identity, unrestricted database access or authority to confirm a write.

## State and tools

| Data | Stored for the prototype | Rule |
|---|---|---|
| Identity | Fictional users, role assignments, expiring challenges, revoked sessions | Derive the actor on the server. Keep the test inbox separate from the patient response |
| Clinic | Services, providers, current guides, scheduled slots, visit durations, staff-set priority, delay and policy | Use Asia/Kolkata for the fictional clinic, store absolute instants and show explicit dates |
| Task | Owner, stage, validated constraints, version, checkpoint, proposal, expiry, tool request ID | Resume against fresh state. Avoid retaining transcripts or raw audio |
| Consent | Actor, action, exact proposal version, decision, timestamp and expiry | Approval of 11:00 cannot approve 10:45, a reminder or a pickup pass |
| Booking | Appointment, slot, version, prior reference and operation result | Enforce capacity and appointment ownership. A swap is all-or-nothing |
| Follow-up | Reminder job, due time, consent link, receipt, pickup grant, recipient and redemption time | Stale appointment versions suppress old notifications and passes |
| Handoff | Reason category, minimal context, assigned staff role and outcome | Clinical issues stay with a qualified human. A staff decision cannot bypass consent |
| Audit | Pseudonymous actor, action, decision, reason, correlation ID and timestamp | Restrict access. Keep audit events separate from patient history and operational traces |

Core tools cover verifying a session, looking up a service, retrieving a guide, reading availability, proposing a change, submitting decisions, committing an appointment or exchange, querying status, scheduling a reminder, redeeming a pass and opening a staff case. Each returns a typed result. Tool outputs are treated as data.

## Failure handling

| Observation | Next action |
|---|---|
| Slot lost before a known failed transaction | Invalidate the offer and approvals. Read a fresh calendar. Ask again for a revised plan |
| Timeout after a write | Look up the existing operation by its stable request ID. Do not issue a different write while the outcome is unknown |
| Saved data differs from requested data | Show verification pending. Stop further changes, suspend follow-ups and send the discrepancy to staff |
| Temporary read failure | Retry within a bounded budget, then hand off with a reason and last verified state |
| Session ends | Hide private data, reauthenticate, load the correct checkpoint and recheck current records |
| Repeated ambiguity or clinical request | Stop the affected workflow and offer a human handoff. Give fixed emergency guidance when appropriate without assessing severity |

## Data protection and release limits

- Use synthetic patient records only. Process microphone audio transiently. Log event types and timings without names, codes, raw utterances, tokens or appointment details.
- Protect sessions with secure, HTTP-only cookies, expiry, origin and request checks, rate limits and server-side authorisation. Use HTTPS outside localhost. Clear sensitive screens on sign-out or disconnect.
- Protect sensitive stored fields and backups with established encryption libraries and separately supplied keys. Keep secrets out of source and traces. Limit checkpoint content and store identifiers rather than full patient records.
- Expire temporary records, revoke stale permissions, and support a local operator reset confined to the synthetic dataset. Document retention settings and any exceptions before handoff.
- Keep fault injection, clock changes and fixture resets behind a local demonstration control. Patient and helper accounts cannot use those controls. No claims of clinical validation or production compliance.
