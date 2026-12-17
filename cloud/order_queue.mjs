// Internal D1-compatible synthetic order ledger. No HTTP routes, payment/provider
// calls, customer photos or delivery. Actors MUST come from trusted server auth.
const isId = s => typeof s==='string' && /^[a-f0-9]{32}$/.test(s);
const id = () => crypto.randomUUID().replaceAll('-','');
const leaseMs = 60000;
// One known historical catalog; never rewrite a persisted quote.
const legacyPrices=Object.freeze({book:19900,audio:25900,animation:39900});
const acceptsLegacy=(row,version)=>version==='2026-12-17-hero-preview-v1'&&row.catalog_version==='2026-12-10-v1'&&row.price_mnt===legacyPrices[row.package_id];
function requireId(value) { if(!isId(value)) throw new Error('INVALID_ID'); }
function requireRole(actor,role) {
  if(actor?.role!==role || !isId(actor.id)) throw new Error('ACCESS_DENIED');
}
function view(row) {
  if(!row) return null;
  const {id,package_id,catalog_version,price_mnt,state,created,updated}=row;
  return {id,package_id,catalog_version,price_mnt,state,created,updated,
    mode:'SYNTHETIC_TEST',release_allowed:false,checkout_enabled:false};
}
export function orderStore(db,{catalog,sandboxEnabled=false,clock=Date.now}) {
  // Only a server-owned, quote-only catalog, not client amounts or legacy price.
  if(catalog?.checkout_enabled!==false || catalog.currency!=='MNT' ||
      typeof catalog.catalog_version!=='string' || !/^[a-zA-Z0-9-]{1,64}$/.test(catalog.catalog_version) ||
      !Array.isArray(catalog.packages) || catalog.packages.length!==3 ||
      [...catalog.packages].map(p=>p.id).sort().join(',')!=='animation,audio,book' ||
      !catalog.packages.every(p=>Number.isSafeInteger(p.price_mnt)&&p.price_mnt>0))
    throw new Error('CATALOG_INVALID');
  const prices=new Map(catalog.packages.map(p=>[p.id,p.price_mnt])), version=catalog.catalog_version;
  const enabled=()=>{if(sandboxEnabled!==true) throw new Error('SANDBOX_DISABLED');};
  const time=()=>{const t=clock();if(!Number.isSafeInteger(t)||t<0||t>Number.MAX_SAFE_INTEGER-leaseMs)throw new Error('CLOCK_INVALID');return t;};
  const first=(sql,...args)=>db.prepare(sql).bind(...args).first();
  return {
    async create(actor,key,packageId,...extra) {
      enabled();requireRole(actor,'customer');requireId(key);
      if(extra.length||!prices.has(packageId))throw new Error('PACKAGE_INVALID');
      const price=prices.get(packageId),now=time();
      const row=await first(`INSERT INTO cloud_test_orders
        (id,owner_id,request_key,package_id,catalog_version,price_mnt,state,created,updated)
        VALUES (?,?,?,?,?,?,'AWAITING_SANDBOX_AUTH',?,?)
        ON CONFLICT(owner_id,request_key) DO NOTHING RETURNING *`,
        id(),actor.id,key,packageId,version,price,now,now);
      const saved=row??await first('SELECT * FROM cloud_test_orders WHERE owner_id=? AND request_key=?',actor.id,key);
      if(!saved||saved.package_id!==packageId||!((saved.catalog_version===version&&saved.price_mnt===price)||acceptsLegacy(saved,version)))
        throw new Error('IDEMPOTENCY_CONFLICT');
      return view(saved);
    },
    async get(actor,orderId) {
      requireRole(actor,'customer');requireId(orderId);
      return view(await first('SELECT * FROM cloud_test_orders WHERE owner_id=? AND id=?',actor.id,orderId));
    },
    async assembly(actor,orderId) {
      requireRole(actor,'customer');requireId(orderId);
      const row=await first("SELECT manifest_sha256 FROM cloud_test_orders WHERE owner_id=? AND id=? AND state='ASSEMBLED_TEST'",actor.id,orderId);
      return row?.manifest_sha256??null;
    },
    async authorize(actor,orderId,confirmSynthetic) {
      enabled();requireRole(actor,'admin');requireId(orderId);
      if(confirmSynthetic!==true)throw new Error('SANDBOX_CONFIRMATION_REQUIRED');
      return view(await first(`UPDATE cloud_test_orders SET state='QUEUED',authorized_by=?,updated=?
        WHERE id=? AND state='AWAITING_SANDBOX_AUTH' RETURNING *`,actor.id,time(),orderId));
    },
    async claim(actor,orderId=null) {
      enabled();requireRole(actor,'worker');if(orderId!==null)requireId(orderId);const now=time();
      // Unknown external side effects must be reconciled, not silently retried.
      await first(`UPDATE cloud_test_orders SET state='INTERRUPTED',worker_id=NULL,claim_token=NULL,lease_until=NULL,updated=?
        WHERE state='RUNNING' AND lease_until<=? RETURNING id`,now,now);
      const token=id();
      const row=await first(`UPDATE cloud_test_orders SET state='RUNNING',worker_id=?,claim_token=?,lease_until=?,updated=?
        WHERE id=(SELECT id FROM cloud_test_orders WHERE state='QUEUED' AND (? IS NULL OR id=?) ORDER BY created,id LIMIT 1)
          AND state='QUEUED' RETURNING *`,actor.id,token,now+leaseMs,now,orderId,orderId);
      return row?{...view(row),claim_token:token,lease_until:row.lease_until}:null;
    },
    async complete(actor,orderId,token,manifestSha) {
      enabled();requireRole(actor,'worker');requireId(orderId);requireId(token);
      if(typeof manifestSha!=='string'||!/^[a-f0-9]{64}$/.test(manifestSha))throw new Error('MANIFEST_HASH_REQUIRED');
      const now=time();
      // This is a technical marker only, not a quality, payment or release decision.
      return view(await first(`UPDATE cloud_test_orders SET state='ASSEMBLED_TEST',manifest_sha256=?,
        worker_id=NULL,claim_token=NULL,lease_until=NULL,updated=? WHERE id=? AND state='RUNNING'
        AND worker_id=? AND claim_token=? AND lease_until>? RETURNING *`,manifestSha,now,orderId,actor.id,token,now));
    }
  };
}
