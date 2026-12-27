CREATE TABLE people (
    id uuid PRIMARY KEY,
    role text NOT NULL CHECK (role IN ('patient','staff','helper')),
    lookup text UNIQUE NOT NULL,
    profile bytea NOT NULL
);
CREATE TABLE visits (
    id uuid PRIMARY KEY,
    owner uuid REFERENCES people,
    starts timestamptz NOT NULL,
    clinician text NOT NULL,
    state text NOT NULL CHECK (state IN ('confirmed','open','completed')),
    details bytea NOT NULL,
    CHECK ((owner IS NULL) = (state = 'open')),
    UNIQUE(clinician, starts)
);
CREATE TABLE history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner uuid REFERENCES people NOT NULL,
    visit uuid REFERENCES visits NOT NULL,
    event text NOT NULL,
    happened timestamptz NOT NULL
);
CREATE TABLE challenges (
    ticket text PRIMARY KEY, owner uuid REFERENCES people NOT NULL,
    code_hash text NOT NULL, inbox bytea, expires timestamptz NOT NULL,
    attempts int DEFAULT 0 NOT NULL, used boolean DEFAULT false NOT NULL
);
CREATE TABLE sessions (
    digest text PRIMARY KEY, owner uuid REFERENCES people,
    kind text NOT NULL CHECK (kind IN ('inbox','patient')),
    CHECK ((owner IS NULL) = (kind='inbox')),
    expires timestamptz NOT NULL
);
CREATE TABLE audit (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    bucket text NOT NULL, event text NOT NULL, happened timestamptz DEFAULT now() NOT NULL
);
CREATE INDEX audit_by_bucket ON audit (bucket,event,happened);
CREATE INDEX visits_by_owner ON visits (owner,starts);
CREATE INDEX events_by_owner ON history (owner,happened);
