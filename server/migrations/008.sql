-- A patient can need help with two different appointment times at once.
-- One review per locked time check, with separate decisions by staff.
DROP INDEX one_open_reason;
CREATE UNIQUE INDEX one_open_reason ON review_cases(owner,reason)
    WHERE seen IS NULL AND reason <> 'repeat_time';
