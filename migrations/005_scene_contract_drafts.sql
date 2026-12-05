-- Additive review-only storage. No engine order, approval or asset migration.
CREATE TABLE IF NOT EXISTS scene_contract_drafts(
    order_id TEXT PRIMARY KEY REFERENCES orders(id) ON DELETE CASCADE,
    contract_revision INTEGER NOT NULL CHECK(contract_revision > 0),
    data TEXT NOT NULL,
    actor TEXT NOT NULL REFERENCES users(id),
    updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_repair_drafts(
    order_id TEXT NOT NULL REFERENCES scene_contract_drafts(order_id) ON DELETE CASCADE,
    page_id TEXT NOT NULL,
    contract_revision INTEGER NOT NULL,
    repair_revision INTEGER NOT NULL CHECK(repair_revision > 0),
    review_digest TEXT NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY(order_id,page_id)
);
