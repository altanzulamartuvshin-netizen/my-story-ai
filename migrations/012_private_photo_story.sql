CREATE TABLE IF NOT EXISTS photo_stories (
    project_id TEXT PRIMARY KEY REFERENCES photo_cast_projects(id) ON DELETE CASCADE,
    revision TEXT NOT NULL UNIQUE,
    intake_json TEXT NOT NULL,
    intake_sha256 TEXT NOT NULL,
    cast_json TEXT NOT NULL,
    cast_sha256 TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    plan_sha256 TEXT NOT NULL,
    receipt_json TEXT NOT NULL,
    audit_json TEXT,
    audit_sha256 TEXT,
    approved INTEGER NOT NULL DEFAULT 0,
    stale INTEGER NOT NULL DEFAULT 0,
    updated INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS photo_story_art (
    project_id TEXT NOT NULL REFERENCES photo_stories(project_id) ON DELETE CASCADE,
    page INTEGER NOT NULL,
    revision TEXT NOT NULL,
    input_sha256 TEXT NOT NULL,
    data BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    approved INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(project_id,page)
);
