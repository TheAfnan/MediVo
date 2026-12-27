CREATE TABLE staff_sessions (
    digest text PRIMARY KEY,
    staff uuid NOT NULL REFERENCES people,
    expires timestamptz NOT NULL
);
CREATE TABLE review_cases (
    id uuid PRIMARY KEY,
    owner uuid NOT NULL REFERENCES people,
    reason text NOT NULL CHECK (reason IN ('clinical','emergency','uncertain','human')),
    requested timestamptz NOT NULL DEFAULT now(),
    seen timestamptz,
    staff uuid REFERENCES people
);
CREATE UNIQUE INDEX one_open_reason ON review_cases (owner, reason) WHERE seen IS NULL;
CREATE TABLE intake (
    owner uuid PRIMARY KEY REFERENCES people,
    draft bytea NOT NULL,
    last_turn uuid,
    handoff uuid REFERENCES review_cases,
    updated timestamptz NOT NULL DEFAULT now()
);
