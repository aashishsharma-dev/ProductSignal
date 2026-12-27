-- One append per successful reviewer command. No mutable status row.
CREATE TABLE IF NOT EXISTS signal_review_events (
    reviewer TEXT NOT NULL,
    grant_scope TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision > 0),
    request_id TEXT NOT NULL,
    as_of TEXT NOT NULL,
    created_at TEXT NOT NULL,
    command_json TEXT NOT NULL,
    snapshot_json TEXT NOT NULL,
    PRIMARY KEY (reviewer, grant_scope, thread_id, revision),
    UNIQUE (reviewer, grant_scope, request_id)
);
