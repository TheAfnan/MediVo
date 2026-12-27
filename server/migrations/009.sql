-- Each patient decision authorises one action on one revision. No external SMS.
CREATE TABLE followups (
 id uuid PRIMARY KEY, owner uuid NOT NULL REFERENCES people,
 visit uuid NOT NULL REFERENCES visits, revision int NOT NULL,
 starts timestamptz NOT NULL, kind text NOT NULL CHECK(kind IN ('reminder','pickup')),
 recipient uuid REFERENCES people, due timestamptz NOT NULL, expires timestamptz NOT NULL,
 request_id uuid NOT NULL, task uuid NOT NULL, offer_version integer NOT NULL,
 lang text NOT NULL CHECK(lang IN ('en','hi','mix')), consented timestamptz NOT NULL DEFAULT now(),
 state text NOT NULL CHECK(state IN ('scheduled','delivered','failed','cancelled','active','used','expired','revoked','superseded')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
 retry_at timestamptz, simulated boolean NOT NULL DEFAULT false, finished timestamptz,
 UNIQUE(owner,request_id), UNIQUE(task,offer_version),
 CHECK ((kind='pickup' AND recipient IS NOT NULL AND due>starts AND expires>due AND
 state IN ('active','used','expired','revoked','superseded')) OR
 (kind='reminder' AND recipient IS NULL AND due<starts AND expires=starts AND
 state IN ('scheduled','delivered','failed','cancelled','superseded')))
);
CREATE UNIQUE INDEX one_active_followup ON followups(visit,kind) WHERE state IN ('scheduled','active');
CREATE INDEX follow_owner ON followups(owner,consented DESC);
CREATE INDEX follow_due ON followups(due) WHERE state='scheduled';
CREATE TABLE follow_receipts(id uuid PRIMARY KEY REFERENCES followups, payload bytea NOT NULL);
CREATE TABLE reminder_inbox(
 id uuid PRIMARY KEY REFERENCES followups, message bytea NOT NULL,
 delivered timestamptz NOT NULL DEFAULT now()
);
CREATE FUNCTION supersede_followups() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 UPDATE followups SET state='superseded',finished=now()
 WHERE visit=OLD.id AND state IN ('scheduled','active');
 RETURN NEW;
END $$;
CREATE TRIGGER retire_followups AFTER UPDATE ON visits
 FOR EACH ROW WHEN (OLD IS DISTINCT FROM NEW) EXECUTE FUNCTION supersede_followups();
