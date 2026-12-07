CREATE TABLE generic_products (
    id TEXT PRIMARY KEY,
    owner TEXT NOT NULL,
    created_at TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE INDEX generic_products_owner ON generic_products(owner, created_at);
