CREATE TABLE partner_outbox (
    owner TEXT NOT NULL,
    op_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    payload TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TEXT NOT NULL,
    sent_at TEXT,
    PRIMARY KEY (owner, op_id)
);
CREATE INDEX partner_outbox_pending ON partner_outbox(owner, status, created_at);
