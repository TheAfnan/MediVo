# Medivo · Phase 1 review

[Try it locally](../RUN.md) · [Phase checklist](phases/01-foundation.md) · [Approval log](../PROGRESS.md)

**Result** · All 14 database and API tests and all 12 browser checks passed in the final run. Only Phase 1 is implemented. The clinic records, patient identities, appointments and inbox are fictional.

## What works

| Check | Evidence |
|---|---|
| F1 · Persistent clinic data | The migration can be applied repeatedly. Two independent Python and PostgreSQL process lifetimes returned the same visit IDs, appointment data and activity history. The seed contains two patients, a staff identity and a helper. |
| F2 · Access | Wrong, expired, replaced and reused codes failed. Three concurrent attempts with a single challenge produced exactly one session. One patient could not access another patient’s visit. Expired sessions and signed-out sessions were refused. |
| F3 · Privacy | Patient profiles and visit detail fields use Fernet encryption. The service checks the current role and owner for each protected read. The inbox requires its own operator PIN and session. The audit log uses event names and pseudonymous keys. Test resets have no HTTP route. |
| Interface | Verified sign-in, help, code entry, history, visit details, empty past visits, language changes, logout and offline recovery. Checked layouts at 320, 360, 390, 420, 540, 768, 900, 1024, 1280 and 1440 px. |
| Accessibility | Keyboard navigation and focus tested. Five automated axe scans on sign-in, code entry, dashboard, visit details and the Hindi dashboard produced no flagged violations for the selected WCAG A/AA rules. |
| Delivery | TypeScript and Vite production build, Prettier and Ruff checks passed. The preview server responded over its network interface. An API smoke test using the configured preview origin verified secure cookies, sign-in, inbox privacy and logout. |

[Database and API results](../evidence/api-results.txt) · [Browser results](../evidence/browser-results.json)

## See the interface

[Desktop sign-in](../evidence/sign-in.png) · [Code entry](../evidence/verification.png) · [Desktop dashboard](../evidence/dashboard.png) · [Appointment](../evidence/appointment.png)

[Mobile sign-in](../evidence/mobile-login.png) · [Mobile dashboard](../evidence/mobile-dashboard.png) · [Hindi sign-in](../evidence/hindi-login.png) · [Hindi dashboard](../evidence/hindi-dashboard.png)

## Findings and limits

- The first browser run went offline in both tabs but resumed only the patient tab. The corrected test explicitly retries both tabs, locks the operator inbox and signs out. The second session stays active.
- The mobile illustration initially overlapped the summary. It now sits below the text. The desktop landscape edge was softened, and the rendered screens were rechecked.
- The final backend test run used the current Starlette test client dependency to remove a deprecation warning. No cases were skipped.
- The stack uses React, TypeScript, FastAPI and PostgreSQL 16.2 through pgserver on a private Unix socket. Node 24 and Python 3.12 were used. No Docker service or API keys are required.
- Tests used Chromium on Linux with desktop and mobile viewport sizes. Physical phones, Safari, human assistive technology testing and the user-side cloud authentication redirect remain unverified. Automated checks cannot certify accessibility or production security.
- Dates are a persistent demo snapshot. See the launch guide to reset a local installation when its appointment day passes. The patient dashboard is read-only. Voice, booking changes and real notifications are outside this phase.
- The original Medivo logo is reused. The Jaipur scenes and fictional profile portraits were generated for this interface using OpenAI ImageGen. Fonts and icons are bundled locally. Third-party licences are included in the source package.
