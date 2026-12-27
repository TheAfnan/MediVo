-- A return ticket cannot authenticate its bearer. Login must be newer than the interruption.
ALTER TABLE sessions ADD COLUMN issued timestamptz NOT NULL DEFAULT clock_timestamp();
CREATE TABLE call_returns (
 digest text PRIMARY KEY, owner uuid NOT NULL REFERENCES people, task uuid REFERENCES intake ON DELETE CASCADE,
 interrupted timestamptz NOT NULL DEFAULT clock_timestamp(), redeemed_by text
);
CREATE INDEX call_ttl ON call_returns(interrupted);
ALTER TABLE review_cases DROP CONSTRAINT review_cases_reason_check;
ALTER TABLE review_cases ADD CONSTRAINT review_cases_reason_check CHECK
 (reason IN ('clinical','emergency','uncertain','human','guide','directory','calendar','travel','exchange','repeat_time','save_check'));

CREATE TABLE time_checks (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), owner uuid NOT NULL REFERENCES people,
 visit uuid NOT NULL REFERENCES visits, revision integer NOT NULL, starts timestamptz NOT NULL,
 status text NOT NULL DEFAULT 'ask' CHECK(status IN ('ask','clarify','period','correct','matched','review')),
 errors smallint NOT NULL DEFAULT 0 CHECK(errors BETWEEN 0 AND 2),
 attempts int NOT NULL DEFAULT 0, pending bytea, trip bytea,
 staff_case uuid REFERENCES review_cases ON DELETE SET NULL,
 UNIQUE(owner,visit,revision,starts)
);
CREATE INDEX time_check_owner ON time_checks(owner,visit);
