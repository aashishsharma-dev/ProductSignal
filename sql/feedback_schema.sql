-- A source identity is immutable. A correction adds a version.
CREATE TABLE feedback_items (
    source TEXT NOT NULL CHECK (source IN ('sales_call','support','salesforce','portal','success','email')),
    native_id TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    occurred_at TEXT NOT NULL,
    PRIMARY KEY (source, native_id)
);

-- Timestamps are UTC ISO strings with fixed microsecond precision on both engines.
CREATE TABLE feedback_versions (
    source TEXT NOT NULL,
    native_id TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    opportunity_id TEXT,
    stage TEXT,
    amount_cents BIGINT,
    raw_json TEXT NOT NULL,
    PRIMARY KEY (source, native_id, updated_at),
    FOREIGN KEY (source, native_id) REFERENCES feedback_items(source, native_id),
    CHECK ((source='salesforce' AND opportunity_id IS NOT NULL AND opportunity_id=native_id
           AND stage IS NOT NULL AND stage IN ('open','closed_lost','closed_won')
           AND amount_cents IS NOT NULL AND amount_cents>=0)
        OR (source<>'salesforce' AND stage IS NULL AND amount_cents IS NULL))
);

CREATE VIEW visible_feedback AS
SELECT g.viewer_id, i.account_id, a.name AS account_name, i.occurred_at, v.*
FROM feedback_items i
JOIN account_grants g ON g.account_id=i.account_id
JOIN accounts a ON a.account_id=i.account_id
JOIN feedback_versions v ON v.source=i.source AND v.native_id=i.native_id;
