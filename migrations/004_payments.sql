-- EXEC06: admin-managed price, invoices, refunds. No card data and no screenshots are stored.
-- invoices intentionally have NO foreign key to orders: financial records survive erasure of
-- the child's order content (they hold only an order id, provider, amount and reference).
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated INTEGER NOT NULL, actor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invoices(
 id TEXT PRIMARY KEY, order_id TEXT NOT NULL, user_id TEXT NOT NULL,
 provider TEXT NOT NULL CHECK(provider IN ('BANK_TRANSFER','SANDBOX','QPAY')),
 amount_mnt INTEGER NOT NULL CHECK(amount_mnt>=0),
 reference TEXT NOT NULL UNIQUE,
 state TEXT NOT NULL CHECK(state IN ('OPEN','PAID','SANDBOX_PAID','CANCELLED','REFUND_REQUESTED','REFUNDED')),
 paid_kind TEXT CHECK(paid_kind IN ('PAID','SANDBOX_PAID')),
 bank_txn TEXT, created INTEGER NOT NULL, settled INTEGER, settled_by TEXT,
 refund_reason TEXT, refund_note TEXT, refund_decided_by TEXT, refund_decided INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_invoice ON invoices(order_id) WHERE state IN ('OPEN','PAID','SANDBOX_PAID','REFUND_REQUESTED');
CREATE UNIQUE INDEX IF NOT EXISTS bank_txn_once ON invoices(bank_txn) WHERE bank_txn IS NOT NULL;
