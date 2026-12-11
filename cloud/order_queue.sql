-- Isolated synthetic cloud queue. Never migrate real customer or payment records here.
CREATE TABLE IF NOT EXISTS cloud_test_orders (
  id TEXT PRIMARY KEY NOT NULL,
  owner_id TEXT NOT NULL,
  request_key TEXT NOT NULL,
  package_id TEXT NOT NULL CHECK(package_id IN ('book','audio','animation')),
  catalog_version TEXT NOT NULL,
  price_mnt INTEGER NOT NULL CHECK(price_mnt > 0),
  state TEXT NOT NULL CHECK(state IN ('AWAITING_SANDBOX_AUTH','QUEUED','RUNNING','INTERRUPTED','ASSEMBLED_TEST')),
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  authorized_by TEXT,
  worker_id TEXT,
  claim_token TEXT,
  lease_until INTEGER,
  manifest_sha256 TEXT,
  UNIQUE(owner_id,request_key),
  CHECK((state='AWAITING_SANDBOX_AUTH') = (authorized_by IS NULL)),
  CHECK((state='RUNNING') = (claim_token IS NOT NULL)),
  CHECK((state='RUNNING') = (lease_until IS NOT NULL)),
  CHECK((state='RUNNING') = (worker_id IS NOT NULL)),
  CHECK((state='ASSEMBLED_TEST') = (manifest_sha256 IS NOT NULL))
) STRICT;
CREATE INDEX IF NOT EXISTS cloud_test_orders_queue ON cloud_test_orders(state,created,id);
CREATE INDEX IF NOT EXISTS cloud_test_orders_leases ON cloud_test_orders(state,lease_until);
