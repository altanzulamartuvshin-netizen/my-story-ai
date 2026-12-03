CREATE TABLE IF NOT EXISTS child_questionnaires (
 child_id TEXT PRIMARY KEY REFERENCES children(id) ON DELETE CASCADE,
 fictional INTEGER NOT NULL CHECK(fictional IN (0,1)),
 profile_mode TEXT NOT NULL CHECK(profile_mode IN ('description','photo')),
 age_months INTEGER NOT NULL CHECK(age_months BETWEEN 0 AND 131),
 answers TEXT NOT NULL,
 consent_version TEXT NOT NULL, guardian_consent_at INTEGER NOT NULL,
 local_processing_consent INTEGER NOT NULL CHECK(local_processing_consent IN (0,1))
);
CREATE TABLE IF NOT EXISTS child_photos (
 id TEXT PRIMARY KEY,
 child_id TEXT NOT NULL REFERENCES child_questionnaires(child_id) ON DELETE CASCADE,
 data BLOB NOT NULL, sha256 TEXT NOT NULL, quality TEXT NOT NULL,
 single_child_attested INTEGER NOT NULL CHECK(single_child_attested=1),
 created INTEGER NOT NULL, UNIQUE(child_id,sha256)
);
