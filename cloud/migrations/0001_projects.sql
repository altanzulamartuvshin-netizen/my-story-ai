CREATE TABLE IF NOT EXISTS story_projects (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, profile_json TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS story_projects_owner ON story_projects(owner_id, updated_at);
CREATE TABLE IF NOT EXISTS story_project_photos (id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES story_projects(id), object_key TEXT NOT NULL UNIQUE, mime TEXT NOT NULL, bytes INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS story_photos_project ON story_project_photos(project_id);
