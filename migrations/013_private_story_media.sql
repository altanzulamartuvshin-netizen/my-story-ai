CREATE TABLE IF NOT EXISTS photo_story_media (
 project_id TEXT PRIMARY KEY REFERENCES photo_stories(project_id) ON DELETE CASCADE,
 revision TEXT NOT NULL, plan_sha256 TEXT NOT NULL,
 contract_json TEXT NOT NULL, binding TEXT NOT NULL,
 approved INTEGER NOT NULL DEFAULT 0, consent INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS photo_story_voice_lines (
 project_id TEXT NOT NULL REFERENCES photo_story_media(project_id) ON DELETE CASCADE,
 line INTEGER NOT NULL, binding TEXT NOT NULL, state TEXT NOT NULL,
 wav BLOB, sha256 TEXT, reviewed INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(project_id,line)
);
CREATE TABLE IF NOT EXISTS photo_story_film_shots (
 project_id TEXT NOT NULL REFERENCES photo_story_media(project_id) ON DELETE CASCADE,
 shot INTEGER NOT NULL, binding TEXT NOT NULL, state TEXT NOT NULL, renderer_id TEXT NOT NULL,
 video BLOB, sha256 TEXT, reviewed INTEGER NOT NULL DEFAULT 0,
 PRIMARY KEY(project_id,shot)
);
CREATE TABLE IF NOT EXISTS photo_story_voice_attempts (
 project_id TEXT NOT NULL REFERENCES photo_cast_projects(id) ON DELETE CASCADE,
 binding TEXT NOT NULL, line INTEGER NOT NULL, chars INTEGER NOT NULL, state TEXT NOT NULL,
 PRIMARY KEY(project_id,binding,line)
);
CREATE TABLE IF NOT EXISTS photo_story_movie (
 project_id TEXT PRIMARY KEY REFERENCES photo_story_media(project_id) ON DELETE CASCADE,
 binding TEXT NOT NULL, video BLOB NOT NULL, sha256 TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS photo_cast_fictional_animals (
 person_id TEXT PRIMARY KEY REFERENCES photo_cast_people(id) ON DELETE CASCADE,
 species TEXT NOT NULL, appearance TEXT NOT NULL
);
-- Aggregate utterance-character attempt counter, intentionally contains no
-- project ID, name, text, voice ID or audio. It survives project deletion.
CREATE TABLE IF NOT EXISTS photo_story_voice_meter (
 id INTEGER PRIMARY KEY CHECK(id=1), attempted_chars INTEGER NOT NULL CHECK(attempted_chars>=0)
);
INSERT OR IGNORE INTO photo_story_voice_meter VALUES (1,0);
