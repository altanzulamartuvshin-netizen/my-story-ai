CREATE TABLE IF NOT EXISTS illustration_storyboards (
 book_key TEXT PRIMARY KEY, version INTEGER NOT NULL, binding TEXT NOT NULL,
 data TEXT NOT NULL, approval TEXT NOT NULL, actor TEXT NOT NULL, updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS illustration_reviews (
 book_key TEXT NOT NULL, page_id TEXT NOT NULL, version INTEGER NOT NULL,
 binding TEXT NOT NULL, digest TEXT NOT NULL, payload TEXT NOT NULL,
 actor TEXT NOT NULL, updated INTEGER NOT NULL, PRIMARY KEY(book_key,page_id)
);
CREATE TABLE IF NOT EXISTS illustration_sheet_reviews (
 book_key TEXT NOT NULL, sheet_id TEXT NOT NULL, version INTEGER NOT NULL,
 binding TEXT NOT NULL, decision TEXT NOT NULL, actor TEXT NOT NULL, updated INTEGER NOT NULL,
 PRIMARY KEY(book_key,sheet_id)
);
