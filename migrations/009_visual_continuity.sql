CREATE TABLE IF NOT EXISTS continuity_registries (
    book_key TEXT PRIMARY KEY, version INTEGER NOT NULL,
    binding TEXT NOT NULL, registry TEXT NOT NULL, approvals TEXT NOT NULL,
    actor TEXT NOT NULL, updated INTEGER NOT NULL
);
