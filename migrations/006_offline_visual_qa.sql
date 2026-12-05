CREATE TABLE IF NOT EXISTS offline_visual_qa(
    order_id TEXT NOT NULL REFERENCES scene_contract_drafts(order_id) ON DELETE CASCADE,
    page_id TEXT NOT NULL,
    qa_revision INTEGER NOT NULL CHECK(qa_revision > 0),
    data TEXT NOT NULL,
    PRIMARY KEY(order_id,page_id)
);
