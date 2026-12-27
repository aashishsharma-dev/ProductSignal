-- Isolated practice records. Existing weekly imports and receipts remain untouched.
CREATE TABLE discovery_samples (
    as_of DATE NOT NULL REFERENCES snapshots(as_of),
    record_id TEXT NOT NULL CHECK (substr(record_id,1,1)='D'),
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    opportunity_id TEXT,
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    PRIMARY KEY (as_of, record_id),
    FOREIGN KEY (as_of, account_id, opportunity_id)
        REFERENCES opportunities(as_of, account_id, opportunity_id)
);

CREATE VIEW visible_discovery AS
SELECT viewer_id, as_of, record_id, account_id, opportunity_id, body, 0 AS extra
FROM visible_records WHERE source='request'
UNION ALL
SELECT g.viewer_id, s.as_of, s.record_id, s.account_id, s.opportunity_id, s.body, 1 AS extra
FROM account_grants AS g JOIN discovery_samples AS s ON g.account_id=s.account_id;
