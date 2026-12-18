CREATE TABLE IF NOT EXISTS photo_cast_projects (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS photo_cast_people (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES photo_cast_projects(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    label TEXT NOT NULL,
    consent_at INTEGER NOT NULL,
    master BLOB,
    master_sha256 TEXT,
    binding_sha256 TEXT,
    approved INTEGER NOT NULL DEFAULT 0,
    created INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS photo_cast_refs (
    id TEXT PRIMARY KEY,
    person_id TEXT NOT NULL REFERENCES photo_cast_people(id) ON DELETE CASCADE,
    data BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    created INTEGER NOT NULL,
    UNIQUE(person_id,sha256)
);
CREATE TABLE IF NOT EXISTS photo_cast_scenes (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES photo_cast_projects(id) ON DELETE CASCADE,
    cast_json TEXT NOT NULL,
    action TEXT NOT NULL,
    input_sha256 TEXT NOT NULL,
    data BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    approved INTEGER NOT NULL DEFAULT 0,
    created INTEGER NOT NULL
);
