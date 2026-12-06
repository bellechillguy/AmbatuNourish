CREATE TABLE local_users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    salt TEXT NOT NULL,
    password TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE local_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES local_users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);
CREATE INDEX local_sessions_user ON local_sessions(user_id);

CREATE TABLE partner_links (
    owner TEXT NOT NULL,
    partner TEXT NOT NULL,
    partner_user_id TEXT,
    partner_email TEXT,
    partner_name TEXT,
    access_token TEXT NOT NULL,
    linked_at TEXT NOT NULL,
    PRIMARY KEY (owner, partner)
);
