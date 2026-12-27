-- Retain the previous visit with its owner and event history when a slot reopens.
ALTER TABLE visits DROP CONSTRAINT visits_state_check, DROP CONSTRAINT visits_clinician_starts_key,
 ADD CONSTRAINT visits_state_check CHECK(state IN ('open','confirmed','completed','cancelled','rescheduled')),
 ADD COLUMN revision integer NOT NULL DEFAULT 1;
CREATE UNIQUE INDEX one_live_slot ON visits(clinician, starts)
 WHERE state IN ('open','confirmed','completed');

CREATE TABLE clinic_calendar (
 singleton boolean PRIMARY KEY CHECK(singleton),
 delay_minutes int NOT NULL DEFAULT 0 CHECK(delay_minutes BETWEEN 0 AND 180),
 scenario text NOT NULL DEFAULT 'normal' CHECK(scenario IN
 ('normal','full','lose','backup','timeout','mismatch'))
);
INSERT INTO clinic_calendar(singleton) VALUES(true);
CREATE TABLE clinic_days (day date PRIMARY KEY);
CREATE TABLE appointment_changes (
 operation uuid PRIMARY KEY, owner uuid NOT NULL REFERENCES people,
 task uuid NOT NULL, offer_version integer NOT NULL, request_id uuid NOT NULL,
 receipt bytea NOT NULL, created timestamptz NOT NULL DEFAULT now(),
 verified timestamptz, UNIQUE(owner,request_id), UNIQUE(task,offer_version)
);
ALTER TABLE review_cases DROP CONSTRAINT review_cases_reason_check;
ALTER TABLE review_cases ADD CONSTRAINT review_cases_reason_check
 CHECK(reason IN ('clinical','emergency','uncertain','human','guide','directory','calendar','travel'));
