-- Small, complete Friday snapshots. All monetary amounts are USD cents.
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL
);

CREATE TABLE account_grants (
    viewer_id TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    PRIMARY KEY (viewer_id, account_id)
);

CREATE TABLE snapshots (
    as_of DATE PRIMARY KEY NOT NULL
);

CREATE TABLE opportunities (
    as_of DATE NOT NULL REFERENCES snapshots(as_of),
    opportunity_id TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    stage TEXT NOT NULL CHECK (stage IN ('open', 'closed_lost', 'closed_won')),
    amount_cents BIGINT NOT NULL CHECK (amount_cents >= 0),
    PRIMARY KEY (as_of, opportunity_id),
    UNIQUE (as_of, account_id, opportunity_id)
);

CREATE TABLE records (
    as_of DATE NOT NULL REFERENCES snapshots(as_of),
    record_id TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    opportunity_id TEXT,
    thread_id TEXT NOT NULL,
    occurred_on DATE NOT NULL,
    updated_on DATE NOT NULL,
    source TEXT NOT NULL,
    event_type TEXT NOT NULL,
    body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    PRIMARY KEY (as_of, record_id),
    FOREIGN KEY (as_of, account_id, opportunity_id)
        REFERENCES opportunities(as_of, account_id, opportunity_id),
    CHECK (occurred_on <= updated_on AND updated_on <= as_of),
    CHECK (
        (source = 'customer_reply' AND event_type = 'confirmed_restored')
        OR (source = 'internal_task' AND event_type = 'admin_open')
        OR (source = 'support_case' AND event_type IN ('outage', 'still_open'))
        OR (source = 'sales_note' AND event_type IN ('comment', 'seller_resolved'))
        OR (source IN ('request', 'feedback', 'loss_reason') AND event_type = 'comment')
    )
);

CREATE TABLE documents (
    document_id TEXT PRIMARY KEY NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('approved', 'draft')),
    published_on DATE NOT NULL,
    body TEXT NOT NULL
);

-- Historical input only. The review interface and writes are future work.
CREATE TABLE prior_reviews (
    review_id TEXT PRIMARY KEY NOT NULL,
    reviewer_id TEXT NOT NULL,
    as_of DATE NOT NULL,
    record_id TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('accept', 'edit', 'assign', 'dismiss')),
    reason TEXT NOT NULL,
    FOREIGN KEY (as_of, record_id) REFERENCES records(as_of, record_id)
);

-- Every consumer must still bind viewer_id and as_of. This is not a login.
CREATE VIEW visible_records AS
SELECT g.viewer_id, r.*
FROM account_grants AS g
JOIN records AS r ON r.account_id = g.account_id;

CREATE INDEX records_by_thread ON records(as_of, account_id, thread_id);
