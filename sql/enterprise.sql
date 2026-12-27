-- Disposable, isolated workspace. Works with SQLite and PostgreSQL.
CREATE TEMP TABLE ms_accounts (
    account_id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL,
    region TEXT NOT NULL, industry TEXT NOT NULL, plan TEXT NOT NULL,
    seats INTEGER NOT NULL CHECK (seats > 0)
);
CREATE TEMP TABLE ms_grants (
    viewer TEXT NOT NULL, account_id TEXT NOT NULL REFERENCES ms_accounts,
    PRIMARY KEY (viewer, account_id)
);
CREATE TEMP TABLE ms_opportunities (
    id TEXT PRIMARY KEY NOT NULL, account_id TEXT NOT NULL REFERENCES ms_accounts,
    opened TEXT NOT NULL, description TEXT NOT NULL,
    cents BIGINT NOT NULL CHECK (cents >= 0),
    closed TEXT, outcome TEXT, reason TEXT,
    UNIQUE (account_id, id),
    CHECK ((closed IS NULL AND outcome IS NULL) OR
           (closed IS NOT NULL AND closed >= opened AND outcome IS NOT NULL AND outcome IN ('closed_won','closed_lost'))),
    CHECK (reason IS NULL OR (outcome IS NOT NULL AND outcome = 'closed_lost'))
);
CREATE TEMP TABLE ms_feedback (
    id TEXT PRIMARY KEY NOT NULL, source TEXT NOT NULL,
    account_id TEXT NOT NULL REFERENCES ms_accounts, opportunity_id TEXT,
    occurred TEXT NOT NULL, body TEXT NOT NULL CHECK (length(trim(body)) > 0),
    turns TEXT, deliveries INTEGER NOT NULL CHECK (deliveries > 0),
    FOREIGN KEY (account_id, opportunity_id) REFERENCES ms_opportunities(account_id,id)
);
CREATE TEMP TABLE ms_case_events (
    id TEXT NOT NULL REFERENCES ms_feedback, changed TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('resolved','reopened')), PRIMARY KEY(id,changed)
);
CREATE TEMP TABLE ms_usage (
    account_id TEXT NOT NULL REFERENCES ms_accounts,
    week TEXT NOT NULL, active_users INTEGER, searches INTEGER, reports INTEGER,
    PRIMARY KEY(account_id,week),
    CHECK ((active_users IS NULL AND searches IS NULL AND reports IS NULL) OR
          (active_users IS NOT NULL AND searches IS NOT NULL AND reports IS NOT NULL
           AND active_users >= 0 AND searches >= 0 AND reports >= 0))
);
