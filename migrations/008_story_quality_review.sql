CREATE TABLE IF NOT EXISTS quality_story_reviews (
 dataset_id TEXT NOT NULL REFERENCES quality_datasets(id) ON DELETE CASCADE,
 page_id TEXT NOT NULL, version INTEGER NOT NULL, binding TEXT NOT NULL,
 digest TEXT NOT NULL, payload TEXT NOT NULL, actor TEXT NOT NULL, created INTEGER NOT NULL,
 PRIMARY KEY(dataset_id,page_id)
);
