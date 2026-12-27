-- Only the previous administrative category may follow an unresolved request.
ALTER TABLE review_cases ADD COLUMN last_task bytea;
