-- Keep previous patient drafts on upgrade. At most one conversation is focused.
ALTER TABLE intake DROP CONSTRAINT intake_pkey;
ALTER TABLE intake ADD COLUMN id uuid DEFAULT gen_random_uuid() PRIMARY KEY,
    ADD COLUMN active boolean NOT NULL DEFAULT true,
    ADD COLUMN version integer NOT NULL DEFAULT 1,
    ADD COLUMN answer bytea;
CREATE UNIQUE INDEX intake_focus ON intake(owner) WHERE active;
CREATE INDEX intake_by_owner ON intake(owner,updated);
CREATE TABLE task_steps (
    task uuid NOT NULL REFERENCES intake(id) ON DELETE CASCADE,
    version integer NOT NULL,
    request_id uuid NOT NULL,
    checkpoint bytea NOT NULL,
    events jsonb NOT NULL,
    PRIMARY KEY(task,version),
    UNIQUE(task,request_id)
);
ALTER TABLE review_cases DROP CONSTRAINT review_cases_reason_check;
ALTER TABLE review_cases ADD CONSTRAINT review_cases_reason_check
    CHECK (reason IN ('clinical','emergency','uncertain','human','guide','directory'));
ALTER TABLE review_cases ADD COLUMN claimed timestamptz, ADD COLUMN resolved timestamptz;
CREATE TABLE clinic_sources (
    kind text NOT NULL CHECK (kind IN ('directory','guide')),
    service text NOT NULL,
    revision integer NOT NULL,
    approved boolean NOT NULL DEFAULT true,
    valid_from timestamptz NOT NULL DEFAULT now() - interval '1 day',
    valid_until timestamptz NOT NULL DEFAULT now() + interval '365 days',
    payload jsonb NOT NULL,
    PRIMARY KEY(kind,service,revision)
);
CREATE TABLE demo_conditions (
    fault text PRIMARY KEY CHECK (fault IN ('directory_offline'))
);
