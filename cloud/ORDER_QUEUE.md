# Full-cloud integration candidate: isolated order queue

This slice does not enable existing Worker routes, real customer signup, real payments,
AI generation, source-photo upload, or publication. The schema is for synthetic test
orders only. Actors must be supplied by authenticated server-side code, never a JSON
request body. The canonical server-owned pricing catalog remains quote-only.
A valid manifest hash is a format-checked technical marker, not a verified artifact.
The 60-second claim window is for this short synthetic test; long jobs need a
fenced lease/renewal and a durable provider-attempt reconciliation protocol.
Expired jobs stop in INTERRUPTED instead of retrying unknown external effects.

Run the focused test with Node 22:
```sh
node --test cloud/test_order_queue.mjs
```

Tests use a D1-shaped adapter over real local SQLite with two connections.
This is not a deployed Cloudflare D1 integration test or distributed load test.
No Cloudflare resource provisioning or paid calls occurred. Before any deployment,
confirm billing/permissions, connect verified auth, use a dedicated non-production
D1 binding, and test runtime semantics and the real end-to-end pipeline.
