CREATE TABLE IF NOT EXISTS quality_datasets (
 id TEXT PRIMARY KEY, binding TEXT NOT NULL, snapshot TEXT NOT NULL, created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS quality_cases (
 dataset_id TEXT NOT NULL REFERENCES quality_datasets(id) ON DELETE CASCADE,
 id TEXT NOT NULL, page_id TEXT NOT NULL, payload TEXT NOT NULL,
 PRIMARY KEY(dataset_id,id)
);
CREATE TABLE IF NOT EXISTS quality_page_reviews (
 dataset_id TEXT NOT NULL REFERENCES quality_datasets(id) ON DELETE CASCADE,
 page_id TEXT NOT NULL, version INTEGER NOT NULL, binding TEXT NOT NULL,
 digest TEXT NOT NULL, payload TEXT NOT NULL, actor TEXT NOT NULL, created INTEGER NOT NULL,
 PRIMARY KEY(dataset_id,page_id)
);
CREATE TABLE IF NOT EXISTS quality_work_drafts (
 dataset_id TEXT NOT NULL REFERENCES quality_datasets(id) ON DELETE CASCADE,
 page_id TEXT NOT NULL, kind TEXT NOT NULL, review_digest TEXT NOT NULL,
 payload TEXT NOT NULL, created INTEGER NOT NULL, PRIMARY KEY(dataset_id,page_id,kind)
);
