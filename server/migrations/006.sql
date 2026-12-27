-- Synthetic provider policy. Only clinic-side tools may change these flags.
ALTER TABLE clinic_calendar ADD COLUMN exchanges_enabled boolean NOT NULL DEFAULT true,
 ADD COLUMN atomic_exchange boolean NOT NULL DEFAULT true,
 ADD COLUMN reject_exchange boolean NOT NULL DEFAULT false;
ALTER TABLE visits ADD COLUMN priority text NOT NULL DEFAULT 'routine'
 CHECK(priority IN ('routine','urgent','protected')), ADD COLUMN waitlisted boolean NOT NULL DEFAULT false;
CREATE FUNCTION protect_visit_revision() RETURNS trigger LANGUAGE plpgsql AS $$
 BEGIN
  IF NEW.priority IS DISTINCT FROM OLD.priority OR NEW.waitlisted IS DISTINCT FROM OLD.waitlisted THEN
    NEW.revision := OLD.revision+1;
  END IF;
  RETURN NEW;
 END
$$;
CREATE TRIGGER priority_update BEFORE UPDATE ON visits FOR EACH ROW EXECUTE FUNCTION protect_visit_revision();
CREATE TABLE swap_pairs (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), created timestamptz NOT NULL,
 expires timestamptz NOT NULL, delay int NOT NULL,
 state text NOT NULL DEFAULT 'open' CHECK(state IN ('open','closed','pending','verified','review')),
 verified timestamptz
);
CREATE TABLE swap_requests (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), owner uuid REFERENCES people NOT NULL,
 visit uuid REFERENCES visits NOT NULL, preference bytea NOT NULL,
 joined timestamptz NOT NULL, until_at timestamptz NOT NULL,
 state text NOT NULL CHECK(state IN ('waiting','offered','accepted','closed','expired','pending','verified','review')),
 pair_id uuid REFERENCES swap_pairs, decision_key uuid UNIQUE,
 approved timestamptz, approval_id uuid UNIQUE,
 replacement uuid REFERENCES visits UNIQUE, receipt bytea,
 UNIQUE(pair_id,owner), CHECK((approved IS NULL)=(approval_id IS NULL))
);
CREATE UNIQUE INDEX one_active_swap ON swap_requests(owner) WHERE state IN ('waiting','offered','accepted','pending','review');
CREATE INDEX swap_queue ON swap_requests(state,joined,id);
CREATE INDEX swap_owner ON swap_requests(owner,joined DESC);
ALTER TABLE review_cases DROP CONSTRAINT review_cases_reason_check;
ALTER TABLE review_cases ADD CONSTRAINT review_cases_reason_check
 CHECK(reason IN ('clinical','emergency','uncertain','human','guide','directory','calendar','travel','exchange'));
