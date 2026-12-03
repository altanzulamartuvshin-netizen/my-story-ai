CREATE TABLE IF NOT EXISTS live_drafts (
 id TEXT PRIMARY KEY, child_id TEXT NOT NULL REFERENCES children(id) ON DELETE CASCADE,
 topic_id TEXT NOT NULL, interest TEXT NOT NULL, kb_version TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('RUNNING','READY','BLOCKED','AMBIGUOUS')),
 plans TEXT, receipt TEXT, created INTEGER NOT NULL,
 UNIQUE(child_id,topic_id,interest,kb_version)
);
CREATE TABLE IF NOT EXISTS live_order_drafts (
 draft_id TEXT PRIMARY KEY REFERENCES live_drafts(id) ON DELETE CASCADE,
 order_id TEXT UNIQUE NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
 idea INTEGER NOT NULL CHECK(idea BETWEEN 0 AND 2)
);
