CREATE TABLE IF NOT EXISTS studio_accounts(
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, salt TEXT NOT NULL, verifier TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS studio_sessions(
 token TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES studio_accounts(id), expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS studio_expiry ON studio_sessions(expires);
CREATE TABLE IF NOT EXISTS studio_limits(
 scope TEXT PRIMARY KEY, until_ms INTEGER NOT NULL, hits INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS studio_until ON studio_limits(until_ms);
CREATE TABLE IF NOT EXISTS studio_assets(
 project TEXT NOT NULL REFERENCES story_projects(id), slot INTEGER NOT NULL,
 revision INTEGER NOT NULL, photo TEXT NOT NULL REFERENCES story_project_photos(id),
 PRIMARY KEY(project,slot,revision)
);
CREATE TABLE IF NOT EXISTS studio_books(
 project TEXT NOT NULL REFERENCES story_projects(id), revision INTEGER NOT NULL,
 book TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
 PRIMARY KEY(project,revision)
);
ALTER TABLE story_projects ADD COLUMN request_id TEXT;
CREATE UNIQUE INDEX studio_create_key ON story_projects(owner_id,request_id);
-- Retain photo links across profile edits only when names and positions still match.
CREATE TRIGGER studio_preserve_assets AFTER UPDATE OF revision ON story_projects
BEGIN
 INSERT INTO studio_assets(project,slot,revision,photo)
 SELECT project,slot,NEW.revision,photo FROM studio_assets
 WHERE project=OLD.id AND revision=OLD.revision AND
 json_extract(OLD.profile_json,CASE WHEN slot=0 THEN '$.name' ELSE '$.characters['||(slot-1)||'].name' END)
 = json_extract(NEW.profile_json,CASE WHEN slot=0 THEN '$.name' ELSE '$.characters['||(slot-1)||'].name' END);
END;
