-- Patient access from shared phones never relies on caller ID.
CREATE TABLE line_access (
    owner uuid PRIMARY KEY REFERENCES people(id),
    verifier text NOT NULL,
    revision uuid NOT NULL
);
