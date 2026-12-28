# -*- coding: utf-8 -*-
"""Deep page: REST APIs."""

from diagrams import chain, steps

PAGE = {
 'title': 'REST APIs',
 'standfirst': 'An API is a promise made to code you do not control. REST is the set of conventions that keeps that promise cheap: nouns in the URL, verbs in the method, status codes that mean one thing, and a contract that survives its third client.',
 'what': {
  'plain': 'A REST API is HTTP used as an interface. You name things with URLs, act on them with methods (GET, POST, PATCH, PUT, DELETE), and answer with a status code, headers and usually JSON. The conventions are not enforced by anything: HTTP will happily carry a POST that deletes, or a 200 that means failure. What makes an API RESTful is that another team can guess how it behaves without reading your code, and can retry, cache and page through it using rules that already exist in every HTTP library.',
  'picture': 'A payments API: a partner sends POST /v1/charges with an Idempotency-Key header, gets a 201 with a Location header, and later fetches the same charge with GET. Their network drops the first response, they retry with the same key, and get the original charge back instead of a second one. When the card is declined they get a 402 with a machine-readable error code, and their code branches on that code rather than on the sentence inside it. Six months later the same partner adds a second integration and asks one question, which is whether your docs describe the retry rules, because they already trust the behaviour.',
  'aside': 'Most "REST API" bugs are not about REST at all. They are about what happens on the second request: the retry, the second page, the client on the old version. This page spends most of its length there.',
 },
 'why': {
  'problem': 'Every product you will work on has an API, and the API outlives the frontend that called it first. A mobile app shipped to a phone in 2023 cannot be redeployed by you. A partner integration cannot be rewritten because you renamed a field. So the API has to be designed for callers who will never read your changelog.',
  'before': 'Before REST, integrations were RPC: a URL like /getUserOrders?userId=7&action=list that named a function, not a thing. Every call was bespoke, nothing could be cached, and a retry could mean anything. REST was the move from verbs to nouns, which is what let generic infrastructure (CDNs, proxies, HTTP clients, retry libraries) do work the application used to do by hand. A CDN cannot cache /getOrders?action=list, but it can cache GET /orders/42 with an ETag, and a retry library cannot tell whether a POST is safe, but it can honour an idempotency key.',
  'aside': 'The vocabulary is worth learning precisely because interviewers use it as a filter. "What status code for a validation error" and "how do you make a retry safe" separate people who have run an API from people who have consumed one.',
 },
 'concepts': [
  {'name': 'Resources, verbs and status codes',
   'body': 'A URL names a thing, the method says what to do to it. GET /orders/42 reads, POST /orders creates, PATCH /orders/42 changes some fields, PUT replaces the whole thing, DELETE removes it. GET, PUT and DELETE are idempotent: sending them twice leaves the same state as sending them once, which is what makes a retry safe. POST is not, which is why POST needs an idempotency key. Status codes are the second half of the contract: 200 with a body, 201 with a Location header on create, 204 with no body on delete, 400 for a request that is malformed, 401 for no or bad credentials, 403 for a caller who is known and not allowed, 404 for a thing that does not exist, 409 for a conflict, 422 for a body that parses but fails a rule, 429 for too many requests, 500 for your bug. The failure mode is the 200 that means no: clients branch on the code, so a 200 with {"success": false} teaches every client to parse prose.',
   'code': '''// the shape of a small resource, in Express
app.get("/v1/orders/:id", async (req, res) => {
  const order = await orders.byId(req.params.id, req.user.id);
  if (!order) return res.status(404).json({ code: "order_not_found" });
  res.set("ETag", order.version).json(order);        // 200 with a body
});

app.post("/v1/orders", async (req, res) => {
  const order = await orders.create(req.body, req.user.id);
  res.status(201).set("Location", `/v1/orders/${order.id}`).json(order);
});

app.delete("/v1/orders/:id", async (req, res) => {
  const removed = await orders.remove(req.params.id, req.user.id);
  if (!removed) return res.status(404).json({ code: "order_not_found" });
  res.status(204).end();                              // no body at all
});

// the mistake this prevents: a 200 that means failure
// res.json({ success: false, message: "not found" })  // client retries forever''',
   'lang': 'js'},
  {'name': 'Idempotency: the retry that charges twice',
   'body': 'Every network fails somewhere. A client sends POST /charges, your server creates the charge, and the response is lost. The client retries. Without help you now have two charges, and the customer has two debits. The fix is an idempotency key: the client generates a unique value per logical attempt, sends it in a header, and you store it with the response. A retry with the same key returns the stored response instead of doing the work again. The storage has to be atomic, which in practice means a unique index on the key and a single insert that either wins or tells you the key already exists. Two details make or break it: the key must be scoped per account, and the stored record must be written before the side effect, with a status the second caller can see (in progress, done, failed).',
   'code': '// one unique index is the whole safety mechanism\n// CREATE UNIQUE INDEX charges_idem ON charges (account_id, idempotency_key);\n\napp.post("/v1/charges", async (req, res) => {\n  const key = req.get("Idempotency-Key");\n  if (!key) return res.status(400).json({ code: "idempotency_key_required" });\n\n  const seen = await db.oneOrNone(\n    "SELECT status, body FROM idempotency WHERE account_id=$1 AND key=$2",\n    [req.user.accountId, key]);\n  if (seen?.status === "done") return res.status(200).json(seen.body);\n  if (seen) return res.status(409).json({ code: "request_in_progress" });\n\n  // claim the key with ON CONFLICT DO NOTHING: only the row that inserts proceeds\n  const claim = await db.oneOrNone(\n    "INSERT INTO idempotency (account_id, key, status) VALUES ($1,$2,\'running\') " +\n    "ON CONFLICT DO NOTHING RETURNING id", [req.user.accountId, key]);\n  if (!claim) return res.status(409).json({ code: "request_in_progress" });\n\n  const charge = await gateway.charge(req.body.amount, req.body.source);\n  await db.none("UPDATE idempotency SET status=\'done\', body=$1 WHERE id=$2", [charge, claim.id]);\n  res.status(201).json(charge);\n});',
   'lang': 'js'},
  {'name': 'Errors as a contract',
   'body': 'An error body is part of the API, so it needs a schema. RFC 9457 (which replaced RFC 7807) defines problem details: a JSON object with type, title, status, detail and instance, served as application/problem+json. You do not have to use that exact shape, but you do need a stable machine-readable code, a human message, and the field that failed when it is a validation error. Never put a stack trace, a SQL fragment or an internal hostname in it. The rule that saves the most support time: one error middleware decides the status code, the body and what gets logged, so the client sees the same shape for every failure in the API. Include the request id in the body as well as the logs, because the first thing a partner sends you is a screenshot of the response, and without an id you cannot find the request it came from.',
   'code': '// one shape, decided in one place\nfunction problem(res, status, code, detail, extra = {}) {\n  const body = Object.assign(\n    {\n      type: `https://api.example.com/problems/${code}`,\n      title: code.replace(/_/g, " "),\n      status, code, detail,\n    },\n    extra\n  );\n  res.status(status).type("application/problem+json").json(body);\n}\n\napp.use((err, req, res, next) => {\n  req.log.error({ err, requestId: req.id });\n  if (err.name === "ZodError") {\n    return problem(res, 422, "validation_failed", "One or more fields are invalid",\n      { errors: err.issues.map(i => ({ field: i.path.join("."), message: i.message })) });\n  }\n  if (err.status && err.status < 500) return problem(res, err.status, err.code ?? "request_failed", err.message);\n  problem(res, 500, "internal_error", "Something went wrong on our side", { requestId: req.id });\n});\n\n// what the client gets\n// {"type":"https://api.example.com/problems/validation_failed","title":"validation failed",\n//  "status":422,"code":"validation_failed","detail":"One or more fields are invalid",\n//  "errors":[{"field":"amount","message":"must be at least 100"}]}',
   'lang': 'js'},

  {'name': 'Pagination, filtering and list responses',
   'body': 'A list endpoint is the one clients call most and the one that ages worst. Three decisions matter. First, never return an unbounded list: every list endpoint takes a limit, with a server-side maximum, because one client asking for a million rows is an outage. Second, choose cursor pagination over offset once the table is large. OFFSET 10000 makes the database produce 10,020 rows and throw 10,000 away, and a row inserted mid-scroll shifts every page. A cursor is an opaque string the client passes back, usually the last row\'s sort key encoded, so page 500 costs the same as page 1. Third, keep the envelope stable: {data: [], next_cursor: "<opaque string>"} so you can add fields later without breaking anyone. Filtering is the same discipline: whitelist the fields a client may sort and filter by, because sort=created_at; drop table users is a SQL injection with extra steps. Return the applied filters and the page size in the response too, so a client can tell the difference between an empty result and a filter it spelled wrong.',
   'code': '''// GET /v1/orders?limit=20&cursor=eyJ0IjoiMjAyNi0xMi0wMSJ9
const SORTS = { created_at: "created_at", total: "total" };   // whitelist, never the raw param

app.get("/v1/orders", async (req, res) => {
  const limit = Math.min(Number(req.query.limit) || 20, 100);  // hard maximum
  const sort = SORTS[req.query.sort] ?? "created_at";
  const after = req.query.cursor ? decodeCursor(req.query.cursor) : null;

  const rows = await db.any(
    `SELECT id, total, created_at FROM orders
      WHERE customer_id = $1
        AND ($2::timestamptz IS NULL OR (created_at, id) < ($2, $3))
      ORDER BY created_at DESC, id DESC
      LIMIT $4`,
    [req.user.id, after?.t ?? null, after?.id ?? null, limit + 1]);

  const hasMore = rows.length > limit;
  const page = rows.slice(0, limit);
  res.json({
    data: page,
    next_cursor: hasMore ? encodeCursor(page[page.length - 1]) : null,
    has_more: hasMore,
  });
});

// the envelope is the promise: data, next_cursor, has_more stay forever''',
   'lang': 'js'},
  {'name': 'Auth: keys, tokens and scopes',
   'body': 'Authentication answers who is calling, authorisation answers what they may do, and both belong in middleware so no handler has to remember them. Three shapes cover most APIs. An API key is a long random string in a header, cheap to issue and impossible to scope finely; store only its hash, never the key. OAuth 2 client credentials is the machine-to-machine flow: the partner exchanges a client id and secret for a short-lived access token, and the token carries scopes. A signed JWT lets you verify the caller without a database lookup, at the cost of revocation being delayed until expiry. Whatever the shape, two rules hold: the identity comes from the credential, never from a body field, and the permission check belongs in the query that fetches the row, so a user cannot read someone else\'s order by editing an id. Keys need a rotation path from day one: two active keys per account, an overlap window, and a revoke endpoint that takes effect on the next request rather than at the next deploy.',
   'code': '// client credentials: the partner gets a token, not a password\n// POST /oauth/token  grant_type=client_credentials&client_id=CLIENT_ID&client_secret=CLIENT_SECRET\n// -> {"access_token":"eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJhY2N0XzEyMyJ9.c2ln","token_type":"Bearer","expires_in":3600,"scope":"orders:read"}\n\nfunction requireScope(scope) {\n  return (req, res, next) => {\n    const token = (req.get("authorization") || "").replace(/^Bearer /i, "");\n    if (!token) return res.status(401).set("WWW-Authenticate", "Bearer").json({ code: "missing_token" });\n    try {\n      const claims = jwt.verify(token, publicKey, { algorithms: ["RS256"], audience: "api" });\n      if (!claims.scope.split(" ").includes(scope)) {\n        return res.status(403).json({ code: "insufficient_scope", required: scope });\n      }\n      req.auth = { accountId: claims.sub, scopes: claims.scope.split(" ") };\n      next();\n    } catch (err) {\n      res.status(401).set("WWW-Authenticate", \'Bearer error="invalid_token"\')\n        .json({ code: "invalid_token" });   // expired is a 401, not a 500\n    }\n  };\n}\n\n// ownership is checked in SQL, not in an if after the fetch\napp.get("/v1/orders/:id", requireScope("orders:read"), async (req, res) => {\n  const order = await db.oneOrNone(\n    "SELECT * FROM orders WHERE id=$1 AND account_id=$2", [req.params.id, req.auth.accountId]);\n  if (!order) return res.status(404).json({ code: "order_not_found" });  // 404, not 403: do not confirm it exists\n  res.json(order);\n});',
   'lang': 'js'},
  {'name': 'Versioning and deprecation without breaking clients',
   'body': 'You will change the API, and someone else\'s code will break if you change it in place. The safest versioning is not a version number at all: only make additive changes. Adding a field, adding an optional parameter, adding a new endpoint and adding an enum value a client can ignore are all safe. Removing a field, renaming one, changing a type, making an optional field required, or changing a status code are breaking, and they need a new major version. Put the version in the path (/v1/orders) because it is visible in logs and impossible to forget in a proxy. Then deprecate properly: announce with a Sunset header and a link to the migration doc, log every call to the old version with the client id, and keep the old version alive until the traffic graph is flat rather than until the date you picked. Some teams version by media type instead of the path, which is more correct and much harder to see in a log line; whichever you choose, one API should not use both.',
   'code': '// safe, additive\n// + "courier": {"name": "BlueDart", "tracking": "BD123456"}   new field\n// + ?include=items                                            new optional param\n\n// breaking, needs /v2\n// - remove "customer_name"\n// - "total" was a string, becomes a number\n// - POST /orders returned 200, now returns 201\n\n// deprecation headers on the old version\napp.use("/v1", (req, res, next) => {\n  res.set("Deprecation", "true");\n  res.set("Sunset", "Wed, 31 Mar 2027 23:59:59 GMT");\n  res.set("Link", \'<https://docs.example.com/migrate/v2>; rel="deprecation"\');\n  metrics.increment("api.v1.calls", { client: req.auth?.accountId ?? "anon", route: req.route?.path });\n  next();\n});',
   'lang': 'js'},
  {'name': 'Rate limits, timeouts and retries',
   'body': 'A public API gets called by code that loops on failure, so limits are not optional. Return 429 with a Retry-After header and RateLimit-Limit, RateLimit-Remaining and RateLimit-Reset, and count per credential rather than per IP, because a partner behind one NAT is one IP and a thousand callers. Inside your own service the mirror image applies: every outbound call needs a timeout, because a hung dependency holds a socket until the process runs out of file descriptors, and every retry needs exponential backoff with jitter, because synchronised retries turn a blip into a self-inflicted DDoS. Retry only idempotent operations, and only on 429, 502, 503 and 504, never on a 400 or a 422. Publish the limits in the docs with the burst allowance, because a partner who knows the budget designs around it, and a partner who discovers it in production writes a retry loop that makes it worse.',
   'code': '''// limiting on the way in: token bucket in Redis, per credential
app.use(async (req, res, next) => {
  const who = req.auth?.accountId ?? req.ip;
  const { allowed, remaining, resetSec } = await bucket.take(`rl:${who}`, { rate: 100, burst: 200 });
  res.set("RateLimit-Limit", "100");
  res.set("RateLimit-Remaining", String(remaining));
  res.set("RateLimit-Reset", String(resetSec));
  if (!allowed) return res.status(429).set("Retry-After", String(resetSec))
    .json({ code: "rate_limited", retry_after: resetSec });
  next();
});

// calling out: timeout, retry with jitter, and a cap on attempts
async function withRetry(fn, tries = 3) {
  for (let i = 0; i < tries; i++) {
    try {
      return await fn({ signal: AbortSignal.timeout(3000) });
    } catch (err) {
      const retryable = err.status === 429 || (err.status >= 502 && err.status <= 504) || err.name === "TimeoutError";
      if (!retryable || i === tries - 1) throw err;
      const wait = Math.min(2 ** i * 250, 4000) * (0.5 + Math.random());
      await new Promise(r => setTimeout(r, wait));   // jitter, or every client retries at once
    }
  }
}''',
   'lang': 'js'},
  {'name': 'Caching with ETag and Cache-Control',
   'body': 'HTTP already has a caching system, and using it is cheaper than building one. An ETag is a version tag for a representation: return it on a GET, and the client sends it back in If-None-Match. If nothing changed you answer 304 with no body, which saves the payload and the serialisation. Cache-Control tells clients and CDNs how long they may keep it: private, max-age=60 for a user\'s own data, no-store for anything with a token or a card, and public, s-maxage=300 for data that is the same for everyone. The classic failures are caching a response that carries a session cookie in a shared CDN, and forgetting to vary on the header that changes the response, which is how one user sees another user\'s profile. When a write changes a cached resource, bump the version that feeds the ETag and purge the specific path, never the whole namespace, because a full purge under load is the outage you cause while fixing a stale page.',
   'code': '''app.get("/v1/products/:id", async (req, res) => {
  const product = await products.byId(req.params.id);
  if (!product) return res.status(404).json({ code: "not_found" });

  const etag = `"${product.updated_at.getTime()}"`;
  res.set("ETag", etag);
  res.set("Cache-Control", "public, max-age=60, s-maxage=300, stale-while-revalidate=30");

  if (req.get("If-None-Match") === etag) return res.status(304).end();  // no body at all
  res.json(product);
});

// per-user data: never in a shared cache
res.set("Cache-Control", "private, no-cache");
// anything with a token, a card or a session: no-store
res.set("Cache-Control", "no-store");''',
   'lang': 'js'},
 ],
  'worked': [
   {'title': 'The checkout endpoint that charged twice',
    'problem': 'A mobile client posts to /v1/charges. On a flaky connection the SDK retries automatically after a timeout. Support finds 30 customers with two charges on the same card, minutes apart, and the ledger cannot tell which one to refund.',
    'steps': [
     {'text': 'Reproduce it with curl and a proxy that drops the response: the charge is created, the client sees a timeout, and the retry creates a second charge.',
      'code': '''# first attempt: server charges, response never arrives
curl -sS -X POST https://api.example.com/v1/charges \\
  -H 'authorization: Bearer $TOKEN' -H 'content-type: application/json' \\
  -d '{"amount": 49900, "currency": "INR", "source": "tok_visa"}'

# client retries the same body, no key: a second charge
# -> {"id":"ch_2","amount":49900,"status":"captured"}''',
      'lang': 'bash'},
     {'text': 'Add the idempotency key to the contract and require it, so a client that forgets gets a 400 rather than a double charge.',
      'code': '''# POST /v1/charges
# Idempotency-Key: 8f14e45f-ceea-467a-9a3a-0f6d8f0a1b2c
if (!req.get("Idempotency-Key")) {
  return res.status(400).json({ code: "idempotency_key_required" });
}''',
      'lang': 'js'},
     {'text': 'Store the key with a unique index per account, claim it with an insert that can lose, and replay the stored response on a retry.',
      'code': '''CREATE UNIQUE INDEX charges_idem_key ON idempotency (account_id, key);

-- the claim: exactly one caller gets a row back
INSERT INTO idempotency (account_id, key, status) VALUES ($1, $2, 'running')
ON CONFLICT (account_id, key) DO NOTHING
RETURNING id;''',
      'lang': 'sql'},
     {'text': 'Prove it: fire the same key five times in parallel and count the charges.',
      'code': '''seq 5 | xargs -P5 -I{} curl -sS -o /dev/null -w "%{http_code}\\n" \\
  -X POST https://api.example.com/v1/charges \\
  -H 'authorization: Bearer $TOKEN' -H 'content-type: application/json' \\
  -H 'idempotency-key: fixed-key-123' -d '{"amount":49900,"currency":"INR","source":"tok_visa"}'
# 201 once, 409 three times while running, 200 once after it completed
# charges created: 1''',
      'lang': 'bash'}],
    'final': 'A retry is now a read of the first result. The unique index is the guarantee, the stored body is the convenience, and the 409 tells an honest client to wait rather than guess.'},
   {'title': 'The list endpoint that got slower every month',
    'problem': 'GET /v1/events returns a page of 20 with a total count. At launch it took 40ms. Eight months later page one takes 300ms and page 900 takes 11 seconds, and the count query alone takes longer than the page.',
    'steps': [
     {'text': 'Measure the two halves separately, because the count is usually the hidden cost.',
      'code': '''EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*) FROM events WHERE account_id = 42;
-- Aggregate (actual time=2410.5..2410.5 rows=1)
--   -> Index Scan (rows=1,284,003)   cost grows with the account, not the page''',
      'lang': 'sql'},
     {'text': 'Confirm the offset cost: the database produces 18,020 rows to return 20.',
      'code': '''EXPLAIN (ANALYZE) SELECT id, name, created_at FROM events
WHERE account_id = 42 ORDER BY created_at DESC LIMIT 20 OFFSET 18000;
-- rows=18020 actual, 18000 discarded by the limit''',
      'lang': 'sql'},
     {'text': 'Switch to keyset pagination with a composite index that matches the sort.',
      'code': '''CREATE INDEX CONCURRENTLY events_account_created_id_idx
  ON events (account_id, created_at DESC, id DESC);

SELECT id, name, created_at FROM events
WHERE account_id = 42 AND (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC LIMIT 21;   -- 21 to know if there is a next page''',
      'lang': 'sql'},
     {'text': 'Replace the exact total with a cheap approximation, and say so in the field name so nobody assumes it is exact.',
      'code': '''res.json({
  data: page,
  next_cursor: hasMore ? encodeCursor(last) : null,
  has_more: hasMore,
  approx_total: await estimateRows("events", { account_id: 42 }),  // from planner statistics
});''',
      'lang': 'js'},
     {'text': 'Measure every depth again, and keep the numbers in the pull request.',
      'code': '''# before: page 1 300ms, page 900 11.2s, count 2.4s
# after:  page 1 12ms,  page 900 13ms,   count 9ms (estimate)
#         constant cost because the index walk starts at the cursor''',
      'lang': 'bash'}],
    'final': 'A page whose cost no longer depends on how deep the client is, an index that supports the sort, and a total that is honest about being an estimate.'},
   {'title': 'The field rename that broke forty clients',
    'problem': 'A team renames customer_name to customer in /v1/orders, updates their own web app in the same deploy, and finds out three days later that a partner integration and two internal services were reading the old field. Their retries filled the error budget.',
    'steps': [
     {'text': 'Write down what counts as breaking before touching the endpoint. A rename is a remove plus an add, so it is breaking.',
      'code': '''# safe: adding "customer", keeping "customer_name"
# breaking: removing "customer_name" in the same release
# breaking: "total" 499.00 (number) -> "499.00" (string)''',
      'lang': 'bash'},
     {'text': 'Add the new field alongside the old one, populate both, and announce the deprecation in headers and in the changelog.',
      'code': 'res.json(Object.assign({}, order, { customer: order.customer_name }));   // both fields, for now\n\nres.set("Deprecation", "true");\nres.set("Sunset", "Wed, 31 Mar 2027 23:59:59 GMT");\nres.set("Link", \'<https://docs.example.com/migrate/customer>; rel="deprecation"\');',
      'lang': 'js'},
     {'text': 'Find out who still reads the old field by logging usage per client, rather than asking around.',
      'code': '''SELECT client_id, count(*) AS calls, max(seen_at) AS last_seen
FROM api_field_usage
WHERE field = 'customer_name' AND seen_at > now() - interval '30 days'
GROUP BY 1 ORDER BY 3 DESC;''',
      'lang': 'sql'},
     {'text': 'Remove the field only when the usage table is empty for a full billing cycle, and keep the old version routable meanwhile.',
      'code': '''-- the gate before deletion: zero callers, 30 days, all clients
SELECT count(*) FROM api_field_usage
WHERE field = 'customer_name' AND seen_at > now() - interval '30 days';
-- 0 -> safe to delete in the next major version''',
      'lang': 'sql'}],
    'final': 'A rename done in two releases with evidence of who still used the old name, instead of a rename discovered by a partner at 2am.'},
   {'title': 'The 500 that should have been a 422',
    'problem': 'A validation failure returns 500 with a stack trace. The mobile client treats 5xx as retryable, so a form with a bad phone number is retried five times, five alerts fire, and the on-call engineer spends an hour on a bug that is one line of validation.',
    'steps': [
     {'text': 'Reproduce with a request that fails a business rule, and read what comes back.',
      'code': '''curl -sS -i -X POST https://api.example.com/v1/orders \\
  -H 'authorization: Bearer $TOKEN' -H 'content-type: application/json' \\
  -d '{"items": [], "phone": "123"}'
# HTTP/1.1 500 Internal Server Error
# {"error":"Error: items must not be empty\\n    at createOrder (/app/src/orders.js:44:11)"}''',
      'lang': 'bash'},
     {'text': 'Classify every failure the endpoint can produce, and give each one a code and a status.',
      'code': '''// 400 malformed body        (cannot parse, wrong content type)
// 401 no or expired token
// 403 valid token, wrong scope
// 404 order does not exist
// 409 duplicate idempotency key, or state conflict
// 422 parses, fails a rule  (empty items, phone too short)
// 429 rate limited
// 500 your bug, with a request id and no internals''',
      'lang': 'bash'},
     {'text': 'Move the rule into a schema so the message names the field, and let one handler map it to 422.',
      'code': '''const OrderBody = z.object({
  items: z.array(z.object({ sku: z.string(), qty: z.number().int().positive() })).min(1),
  phone: z.string().regex(/^[6-9]\\d{9}$/, "must be a 10 digit Indian mobile number"),
});

const parsed = OrderBody.safeParse(req.body);
if (!parsed.success) {
  return problem(res, 422, "validation_failed", "One or more fields are invalid",
    { errors: parsed.error.issues.map(i => ({ field: i.path.join("."), message: i.message })) });
}''',
      'lang': 'js'},
     {'text': 'Check the client behaviour, which is the part that actually stops the retry storm.',
      'code': '''// before: 5 retries on any 5xx, 5 alerts per bad form
// after:  0 retries on 4xx, one 422 the form can render under the field''',
      'lang': 'bash'}],
    'final': 'A validation error that is a 422 with a field path, no stack trace on the wire, and a client that stops retrying something that will never succeed.'}],
  'mistakes': [
   {'title': 'Returning 200 with a success flag',
    'wrong': '''res.json({ success: false, error: "not found" });   // HTTP 200''',
    'right': '''res.status(404).json({ code: "order_not_found" });''',
    'why': 'Every HTTP client, retry library, proxy, CDN and dashboard reads the status code, and a 200 that means failure tells all of them the request worked. You find it as a dashboard showing 100 percent success while support tickets climb, and as clients that retry nothing or retry everything because they cannot tell failures apart. Put the outcome in the status line, keep a machine-readable code in the body for the detail, and let the client branch on the code.'},
   {'title': 'A POST with no idempotency key',
    'wrong': '''app.post("/charges", async (req, res) => { res.json(await gateway.charge(req.body)); });''',
    'right': '''require an Idempotency-Key, store it under a unique index, and replay the stored response''',
    'why': 'Any client that retries after a timeout, and every SDK does, will create a second charge or a second order when the first response is lost. You find it as duplicate rows minutes apart with identical amounts, or as a support ticket that says "I was charged twice" and a log that shows two successful requests. The unique index is what makes the fix real, because application-level checks race under concurrency.'},
   {'title': 'An unbounded list with offset pagination',
    'wrong': '''app.get("/events", async (req, res) => res.json(await db.any("SELECT * FROM events")));''',
    'right': '''a limit with a server-side maximum, a cursor for depth, and an envelope that can grow''',
    'why': 'One client asking for everything, or scrolling to page 900, turns into a query that reads millions of rows and a response that is megabytes, and it will happen on the day the table is largest. You find it as p99 latency on one route, memory spikes on the API pods, and a client timing out while the database keeps working. Cap the limit, paginate by cursor, and return a next_cursor instead of a total nobody needs.'},
   {'title': 'Taking the user id from the request body',
    'wrong': '''const order = await orders.byId(req.body.orderId);   // any order, any caller''',
    'right': '''WHERE id = $1 AND account_id = $2, with the account taken from the verified token''',
    'why': 'This is an insecure direct object reference: the caller changes an id and reads someone else\'s data, and no amount of frontend hiding helps because the attacker calls the API directly. You find it in a pen test report, or in an access log showing sequential ids from one token. Take identity from the credential, put the ownership condition in the query, and return 404 rather than 403 so you do not confirm that the row exists.'},
   {'title': 'Shipping a breaking change inside the existing version',
    'wrong': '''// v1 now returns "total" as a string, and "customer_name" is gone''',
    'right': '''add the new field, keep the old one, deprecate with headers, remove it in /v2''',
    'why': 'A client you cannot redeploy, a mobile app on a phone, or a partner\'s cron job will break at a time you do not control, and the failure will look like your outage. You find it as a spike in 400s from one client id, or a partner email. Additive changes only within a version, a new major version for anything else, and a usage log per client so removal is a decision backed by numbers.'}],
  'interview': [
   {'q': 'What makes an API RESTful, in one answer?',
    'a': 'Resources named by URLs, standard methods that carry the verb, a status code that states the outcome, and stateless requests so any server can answer any call. The test I use is whether a client can cache, retry and page through it using rules that already exist in HTTP, without reading my documentation for special cases.'},
   {'q': 'Which methods are idempotent, and why does it matter?',
    'a': 'GET, PUT, DELETE, HEAD and OPTIONS are idempotent: repeating them leaves the same state. POST and PATCH are not, in general. It matters because retries are unavoidable, so a client or proxy may safely retry the idempotent ones, and a POST that moves money needs an idempotency key to become safe.'},
   {'q': 'What status code for a body that parses but fails a business rule?',
    'a': '422, with a machine-readable code and the field that failed. 400 is for a request that cannot be understood at all, 409 for a conflict with current state such as a duplicate, and 500 only for my own bug. The distinction is not pedantry: clients retry 5xx and do not retry 4xx, so a misclassified error becomes a retry storm.'},
   {'q': 'How do you make a POST safe to retry?',
    'a': 'An idempotency key from the client, stored per account under a unique index with the response, written before the side effect. A retry with the same key gets the stored response, or a 409 while the first attempt is still running. The unique index is the guarantee; an application-level check races.'},
   {'q': 'Offset or cursor pagination?',
    'a': 'Cursor for anything that grows. Offset makes the database produce and discard every skipped row, so page 900 costs far more than page 1, and an insert mid-scroll shifts the pages. A cursor on the indexed sort key is constant cost and stable. The trade is no jumping to page 37, which most clients do not need.'},
   {'q': 'How do you version an API without breaking clients?',
    'a': 'Only additive changes inside a version: new fields, new optional parameters, new endpoints. Anything that removes or changes the meaning of an existing field goes in a new major version in the path. Then I deprecate with Sunset and Deprecation headers, log usage per client, and remove the old version when that log is empty, not on a date I guessed.'},
   {'q': 'API key or OAuth?',
    'a': 'An API key for a server-to-server call with coarse permissions, because it is simple and revocable. OAuth client credentials when a partner needs scoped tokens with short lifetimes, and authorisation code when a user grants access to their own data. In both cases I store only a hash of the secret, and identity comes from the credential, never from the body.'},
   {'q': 'What does a 401 mean versus a 403, and why return 404 sometimes?',
    'a': '401 means no valid credentials: missing, malformed or expired. 403 means the caller is authenticated and still not allowed. For another user\'s resource I return 404, because a 403 confirms the row exists, which is information the caller has not earned.'},
   {'q': 'Walk me through a request that is slow and only slow for one customer.',
    'a': 'I look at the route, then the query plan for that customer\'s data, then the response size. The usual causes are a list with no limit, an offset deep in the pages, an exact count over a large filtered set, or an N+1 where the ORM loads a relation per row. I would measure with the same parameters the client uses rather than a query I typed by hand.'},
   {'q': 'How do you handle a partner who calls you in a tight loop after a failure?',
    'a': 'Rate limit per credential, return 429 with Retry-After, and make the failure they are retrying non-retryable if it is a 4xx. Then look at what they are retrying: usually a 5xx that should have been a 422, or a timeout with no idempotency key so their SDK retries a create. The fix is in the contract, not only in the limiter.'}],
  'practice': [
   {'task': 'Take one endpoint and write its full contract: method, path, auth, request schema, every status code it can return, and the error body shape. Then implement it so the contract is the code.',
    'good': 'A table of status codes with the condition for each, one error helper used by every path, and a test per code. A good answer notices that 409 and 422 are missing from most first drafts.'},
   {'task': 'Add idempotency to a create endpoint and prove it with five parallel requests carrying the same key.',
    'good': 'One row created, the rest answered from the stored result, and a 409 for the ones that arrived while the first was running. A good answer shows the unique index and explains what happens if the process dies mid-request.'},
   {'task': 'Convert a list endpoint from offset to cursor pagination, then measure page 1, page 50 and the last page before and after.',
    'good': 'Constant time across depths, the index that supports the sort, and a next_cursor that survives a row being inserted mid-scroll. A good answer also deals with the total count instead of leaving a two second query in the response.'}],
  'next': [
   ('RFC 9110, HTTP semantics (methods, status codes, caching)', 'https://www.rfc-editor.org/rfc/rfc9110.html'),
   ('RFC 9457, problem details for HTTP APIs', 'https://www.rfc-editor.org/rfc/rfc9457.html'),
   ('Stripe API reference, idempotent requests and versioning', 'https://docs.stripe.com/api/idempotent_requests'),
   ('Google API design guide, resource names and standard methods', 'https://cloud.google.com/apis/design/resources'),
   ('MDN, HTTP caching', 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching'),
   ],
}

VIDEOS = {
 'Resources, verbs and status codes': {
  'id': '7YcW25PHnAA', 'title': 'REST API concepts and examples', 'channel': 'WebConcepts',
  'length': '8:53', 'views': '5.9M',
  'why': 'Twelve years old and still the clearest run through resources, verbs and status codes with real requests on screen. It predates JSON-everywhere polish, so treat it as the vocabulary lesson rather than a style guide.'},
 'Idempotency: the retry that charges twice': {
  'id': 'XAccGbtl3Z8', 'title': 'Idempotency - What it is and How to Implement it', 'channel': 'Alex Hyett',
  'length': '8:04', 'views': '98K',
  'why': 'Eight minutes that go from the double-charge problem to the stored-key implementation, which is the exact order this page teaches it. The higher-viewed alternatives stay at the definition.'},
 'Errors as a contract': {
  'id': 'eN4GX5WW87s', 'title': 'Your REST API Errors Are Wrong. Problem Details Will Fix This', 'channel': 'Milan Jovanović',
  'length': '16:14', 'views': '35K',
  'why': 'Takes RFC 9457 problem details from the spec to a working error handler, including the validation shape with a field path. The .NET code is incidental; the body shape and the status mapping are what transfer.'},
 'Pagination, filtering and list responses': {
  'id': 'WUICbOOtAic', 'title': 'Web API Pagination | Offset-based vs Cursor-based', 'channel': 'Ambient Coder',
  'length': '11:02', 'views': '59K',
  'why': 'Builds both and measures them, so the cost of OFFSET is a number rather than an assertion. It is the one video here that shows the skipped rows being thrown away.'},
 'Auth: keys, tokens and scopes': {
  'id': 'ZV5yTm4pT8g', 'title': 'OAuth 2 Explained In Simple Terms', 'channel': 'ByteByteGo',
  'length': '4:32', 'views': '938K',
  'why': 'Four and a half minutes on the flows and what a token carries, which is the part you need before reading a scope list. It does not cover client credentials in depth, so pair it with the grant-type section of the OAuth spec.'},
 'Versioning and deprecation without breaking clients': {
  'id': '42J4KMHUJjE', 'title': 'REST API - Versioning REST APIs', 'channel': 'TutorialsPoint',
  'length': '4:22', 'views': '39K',
  'why': 'Short, and it names the versioning strategies side by side (path, query, header, media type) so you can argue for one. Nothing here covers deprecation headers, which is why this page spends a concept on Sunset and usage logging.'},
 'Rate limits, timeouts and retries': {
  'id': 'YXkOdWBwqaA', 'title': 'Rate Limiter System Design: Token Bucket, Leaky Bucket, Scaling', 'channel': 'ByteByteGo',
  'length': '7:46', 'views': '110K',
  'why': 'The algorithms drawn as buckets filling and draining, which is what makes the burst-versus-rate distinction stick. It stops at the algorithm, so the retry and jitter half of the concept is on this page instead.'},
 'Caching with ETag and Cache-Control': {
  'id': 'TgZnpp5wJWU', 'title': 'HTTP Caching with E-Tags -  (Explained by Example)', 'channel': 'Hussein Nasser',
  'length': '16:47', 'views': '64K',
  'why': 'He runs a server, changes a file, and shows the 304 with the bytes saved, which is the only way a conditional request becomes obvious. Long, and the first half is the part to watch.'},
}

DIAGRAMS = {"concept": {
 'Idempotency: the retry that charges twice': {
  'svg': chain([
   {"t": "Client SDK", "s": "generates one key per logical attempt", "f": "fails here: a new key on every retry, so the server sees two different requests"},
   {"t": "Your API", "s": "requires the header, rejects a request without it", "f": "fails here: the key is optional, so old clients keep double charging"},
   {"t": "Idempotency table", "s": "unique index on (account_id, key), claimed by one insert", "f": "fails here: a read-then-write check races and both callers proceed"},
   {"t": "Payment gateway", "s": "charges once, returns a charge id", "f": "fails here: the charge succeeds and the process dies before the key is marked done"},
   {"t": "Stored response", "s": "replayed to every retry with the same key", "f": "fails here: the record is written after the charge, so a crash leaves no trace of it"},
  ]),
  'caption': "One key, one charge: where the duplicate is actually stopped.",
  'steps': steps(
   ("Client SDK", "creates the key once per attempt the user made, and reuses it for every automatic retry", "POST /v1/charges with Idempotency-Key", "the SDK generates a fresh key inside its retry loop, so the server correctly treats each retry as a new charge"),
   ("Your API", "refuses a create without the header, so the contract is enforced rather than hoped for", "the key plus the parsed body", "the header is optional for backwards compatibility: the one client that matters never sends it and keeps double charging"),
   ("Idempotency table", "claims the key with a single insert that either wins or loses, atomically", "a row id for the winner, a conflict for the loser", "a SELECT then INSERT lets two concurrent requests both pass the check and both charge"),
   ("Payment gateway", "performs the side effect exactly once, for the one caller that won the claim", "a charge id and status", "the charge succeeds and the process is killed before the row is updated, so the key stays running forever"),
   ("Stored response", "answers every later retry with the original body, and a 409 while the first is still running", "the same 201 the first caller received", "the body is stored after the charge, so a crash leaves a running key with no result and the retry is stuck at 409"),
  ),
 },
 'Versioning and deprecation without breaking clients': {
  'svg': chain([
   {"t": "Partner client", "s": "pins one version in its config", "f": "fails here: it sends no version at all, so it silently gets the newest shape"},
   {"t": "Version router", "s": "maps /v1 and /v2 to the same handler", "f": "fails here: an unknown version defaults to the newest, so old callers are silently upgraded"},
   {"t": "Versioned serialiser", "s": "shapes the body for that contract", "f": "fails here: a new field leaks into both versions and a strict client rejects the response"},
   {"t": "Usage log per client", "s": "records who still reads the old field", "f": "fails here: nobody logs field reads, so removal is a guess"},
   {"t": "Sunset and removal", "s": "headers, a migration doc, then deletion in the next major", "f": "fails here: the old version is deleted on a date, not on evidence, and one cron job fails at 2am"},
  ]),
  'caption': "How a rename travels: two versions, one handler, and a deletion gated on evidence.",
  'steps': steps(
   ("Partner client", "pins the version once in its own config and sends it on every call", "a path prefix or a version header on each request", "the client sends nothing and gets the default version, which changes when you change it"),
   ("Version router", "keeps each released version routable and maps it to a handler that is written once", "the handler plus the version identifier", "an unknown or missing version is defaulted to the newest, so an old caller is silently upgraded"),
   ("Versioned serialiser", "shapes one internal object into the contract that account expects", "a response body in the agreed shape", "a new field leaks into the old version, and a client that rejects unknown fields starts returning 400s"),
   ("Usage log per client", "records which client read which field, so removal is a decision with numbers behind it", "per-client field usage counts over a window", "no field-level logging exists, so the team removes a field because nobody uses that, and finds out otherwise"),
   ("Sunset and removal", "announces the date, links the migration doc, and deletes only after the usage log is empty", "a 410 or a 404 for the retired version, plus a changelog entry", "removal happens on the announced date regardless of traffic, and a partner cron job breaks at 2am"),
  ),
 },
}, "company": {
 'A payments API with forty partner integrations': {
  'svg': chain([
   {"t": "Partner server", "s": "calls with a token and an idempotency key", "f": "fails here: the partner retries with a fresh key after a timeout"},
   {"t": "Edge and rate limiter", "s": "auth, per-credential limits, request id", "f": "fails here: limits counted per IP, so one partner behind a NAT is throttled as one caller"},
   {"t": "Version router", "s": "maps /v1 and /v2 to the same handler with different serialisers", "f": "fails here: v1 quietly gains a v2 field and a strict client breaks on it"},
   {"t": "Service and database", "s": "one transaction per request, ownership in the WHERE clause", "f": "fails here: a network call inside the transaction holds locks for seconds"},
   {"t": "Webhook outbox", "s": "signed event, retried with backoff, deduped by event id", "f": "fails here: the event is sent before the commit and describes a state that rolled back"},
  ]),
  'caption': "The five hops a partner request takes, and the failure each one is famous for.",
  'steps': steps(
   ("Partner server", "sends one logical request, however many times the network makes it try", "an access token and an idempotency key", "their SDK retries with a new key: the only defence left is to require the header and document it loudly"),
   ("Edge and rate limiter", "authenticates, attaches a request id, and enforces a per-credential budget", "the request plus its identity and id", "counting per IP instead of per credential throttles a whole office and lets a distributed client through"),
   ("Version router", "pins each account to a contract and serialises the response for that version", "a response body in the shape that account expects", "a field added in v2 leaks into v1 and a client with strict parsing starts returning 400s"),
   ("Service and database", "does the work in one transaction, with ownership in the query", "committed rows", "an HTTP call to the gateway inside the transaction pins locks and blocks every write to that row"),
   ("Webhook outbox", "delivers the event after the commit, signed, with retries and a dedupe key", "an event id the partner can dedupe on", "sending before the commit announces a state that a rollback then undoes"),
  ),
 },
}}

COMPANY = [
 {'title': 'A payments API with forty partner integrations',
  'context': 'A fintech exposes charges, refunds and payouts to forty partners: three marketplaces, two ERP vendors, and a long tail of agencies that built against v1 in 2022 and cannot redeploy quickly. Peak is around 180 requests a second, money moves on about a fifth of them, and the API team is four people. Every design decision here is about callers they cannot see and cannot force to upgrade.',
  'flow': [
   {'step': 'Every request enters through one gateway that authenticates the token, attaches a request id, and applies a per-credential rate limit. The limit is per account, not per IP, because a marketplace calls from one address on behalf of thousands of sellers.',
    'code': '''location /v1/ {
  proxy_set_header X-Request-Id $request_id;
  proxy_set_header X-Account $jwt_account;
  limit_req zone=per_account burst=200 nodelay;
  limit_req_status 429;
  add_header Retry-After 1 always;
  proxy_pass http://api_upstream;
}''',
    'lang': 'bash'},
   {'step': 'The handler writes an idempotency row before it talks to anyone, so a crash mid-request leaves a claim rather than an untracked charge.',
    'code': '''BEGIN;
INSERT INTO idempotency (account_id, key, request_hash, status)
VALUES ($1, $2, $3, 'running')
ON CONFLICT (account_id, key) DO NOTHING
RETURNING id;
-- no row returned: a retry, so read the stored state and answer from it
COMMIT;''',
    'lang': 'sql'},
   {'step': 'The side effect goes out, and the response body is stored against the key so every later retry gets the same answer.',
    'code': '''const charge = await gateway.charge({ amount, currency, source, idempotencyKey: key });
await db.none(
  "UPDATE idempotency SET status='done', body=$1, charge_id=$2 WHERE id=$3",
  [charge, charge.id, claimId]);''',
    'lang': 'js'},
   {'step': 'Events for partners go through an outbox row in the same transaction as the state change, and a worker delivers them with a signature and backoff.',
    'code': '''INSERT INTO outbox (event_id, type, payload, created_at)
VALUES (gen_random_uuid(), 'charge.succeeded', $1, now());   -- same transaction as the charge

-- worker: at least once, deduped by event_id on the partner side
-- header: X-Signature: t=1735300000,v1=hmac_sha256(secret, t + "." + body)''',
    'lang': 'sql'},
   {'step': 'Version is decided per account, not per request, so a partner that never migrates keeps getting the body it was written against.',
    'code': '''const contract = await accounts.apiVersion(req.auth.accountId);   // "2024-06-01" or "2022-01-01"
res.json(serialise(charge, contract));   // the serialiser is versioned, the handler is not''',
    'lang': 'js'}],
  'failures': [
   {'what': 'Thirty duplicate charges in one afternoon after a partner deployed a retry loop',
    'why': 'Their SDK retried on timeout with a freshly generated idempotency key, so the server correctly saw thirty distinct requests. The contract allowed the header to be optional, so nothing rejected them.',
    'fix': 'Make the key required on every create, return 400 idempotency_key_required without it, publish a migration note, and add a duplicate detector that alerts when two charges share a card, an amount and a five minute window.'},
   {'what': 'A partner integration returning 400 for every call for six hours',
    'why': 'A new field was added to the v1 charge object. Their client parsed the body into a strict model that rejected unknown fields, and their error path marked the account as misconfigured.',
    'fix': 'Freeze the shape of a released version, add fields only behind a new version, and run a contract test per published version in CI. The detection came from the partner, which is the part that should not have happened: a per-client 4xx alert would have caught it in minutes.'},
   {'what': 'Payouts stuck for two hours with the database healthy and the API answering 200',
    'why': 'A webhook consumer upstream was slow, the payout worker held a database transaction open while waiting on it, and every subsequent payout update queued behind that lock. Requests returned 200 because they only enqueued.',
    'fix': 'Never do network I/O inside a transaction: commit the state change, then call out, then record the outcome. Alert on idle in transaction and on the age of the oldest pending payout, not on error rate.'}],
  'question': 'Which of these three would your dashboards have caught, and which would a partner have told you about first?'},
 {'title': 'A read-heavy catalogue API behind a CDN',
  'context': 'A travel company serves destination and property data to its own apps and to sixty affiliate sites. Reads are about 4,000 requests a second at peak, writes are 200 a minute from an internal tool, and 92 percent of reads are for data that changes daily at most. The API team learned that the cheapest scaling decision was not more servers: it was telling the CDN what it was allowed to keep.',
  'flow': [
   {'step': 'Read endpoints return an ETag derived from the row version, and a Cache-Control that distinguishes shared caches from browsers.',
    'code': '''res.set("ETag", `"${row.version}"`);
res.set("Cache-Control", "public, max-age=60, s-maxage=600, stale-while-revalidate=60");
// 92 percent of requests now end at the CDN with a 304 or a hit''',
    'lang': 'js'},
   {'step': 'Anything personal or authenticated is marked private, and anything carrying a token or a card is no-store, so a shared cache cannot leak one user into another.',
    'code': '''// per-user endpoint
res.set("Cache-Control", "private, no-cache");
res.set("Vary", "Authorization");
// never: public on a response that varies by token''',
    'lang': 'js'},
   {'step': 'Writes bump the version, which invalidates the ETag, and a purge is issued for the affected path rather than the whole namespace.',
    'code': '''UPDATE properties SET version = version + 1, updated_at = now() WHERE id = $1;
-- then: purge /v1/properties/123 and /v1/destinations/goa
// a full purge is the outage you cause while fixing a stale page''',
    'lang': 'sql'},
   {'step': 'Lists are cursor paginated and capped, because a cache cannot save you from a query that reads a million rows on a miss.',
    'code': '''GET /v1/properties?destination=goa&limit=50&cursor=eyJpZCI6MTIzfQ
# limit max 100; a miss on a 100-row page costs 8ms, a miss on 10,000 costs 4s''',
    'lang': 'bash'}],
  'failures': [
   {'what': 'One affiliate saw another affiliate\'s pricing for forty minutes',
    'why': 'A response that varied by an affiliate header was cached as public without a Vary header, so the CDN served the first caller\'s negotiated price to everyone else.',
    'fix': 'Set Vary on every header the response depends on, and default to private for anything negotiated. Add a test that fetches the same URL with two different headers and asserts the bodies differ.'},
   {'what': 'Cache hit rate collapsed to 12 percent overnight after a "small" response change',
    'why': 'The response began including a server timestamp and a random request id, so every body was new and every ETag changed. Nothing about the data had changed.',
    'fix': 'Never put volatile fields in a cacheable representation. Keep request ids in headers, not bodies, and assert the ETag is stable across two identical requests in CI.'},
   {'what': 'A price change took six hours to appear on the site',
    'why': 'The CDN held a stale-while-revalidate copy and the purge was issued against a path that no longer matched after a routing change. Nobody watched cache age, only error rate.',
    'fix': 'Emit a cache-age metric per route and alert when a mutable resource is older than its intended TTL. Purge by tag rather than by URL so a routing change cannot silently orphan the purge.'}],
  'question': 'If your CDN served a stale price for six hours, which metric would tell you before a customer did?'}]

PROJECTS = [
 {'title': 'A versioned CRUD API with a real contract',
  'brief': 'Build an orders API with five endpoints, a versioned contract, an error shape you can defend, and tests that assert every status code. This is the project that makes the vocabulary real: you will write the table of status codes before the code.',
  'time': '6 to 8 hours',
  'stack': 'Node 22, Express 5, Postgres, Zod, Vitest, supertest',
  'steps': [
   {'text': 'Write the contract first: method, path, auth, request schema, and every status code with the condition that produces it. Two of them will be 409 and 422, which almost nobody includes on the first pass.',
    'code': '''GET    /v1/orders?limit&cursor    200 400 401 429
POST   /v1/orders                 201 400 401 409 422 429
GET    /v1/orders/:id             200 401 404
PATCH  /v1/orders/:id             200 401 403 404 409 422
DELETE /v1/orders/:id             204 401 403 404 409''',
    'lang': 'bash'},
   {'text': 'Build the schema and the one error helper, so no handler invents its own error body.',
    'code': 'export function problem(res, status, code, detail, extra = {}) {\n  return res.status(status).type("application/problem+json")\n    .json(Object.assign({ type: `https://example.com/problems/${code}`, title: code, status, code, detail }, extra));\n}',
    'lang': 'js'},
   {'text': 'Implement the routes with ownership in the query, then write one test per status code against the app object, no listening port.',
    'code': '''it("returns 404 for another account's order", async () => {
  const res = await request(app).get(`/v1/orders/${otherOrder.id}`).set("authorization", `Bearer ${tokenA}`);
  expect(res.status).toBe(404);
});''',
    'lang': 'js'},
   {'text': 'Add a contract test that snapshots the JSON keys of every response, so an accidental field rename fails CI instead of a partner.',
    'code': '''it("keeps the v1 order shape", async () => {
  const res = await request(app).get("/v1/orders").set("authorization", `Bearer ${token}`);
  expect(Object.keys(res.body.data[0]).sort()).toMatchSnapshot();
});''',
    'lang': 'js'}],
  'done': ['Five endpoints with a documented status code table and a test for each code',
           'One error shape across the whole API, with a field path on validation failures',
           'Cursor pagination that costs the same at page 1 and page 500',
           'A contract snapshot test that fails when a response field is renamed',
           'A README with curl examples a stranger can run'],
  'learn': 'You will stop thinking of an API as routes and start thinking of it as a promise with a test suite attached. The status code table is the artefact interviewers ask about.'},
 {'title': 'An idempotent payment endpoint with a webhook receiver',
  'brief': 'Build the two halves of a payment integration: a create endpoint that is safe to retry, and a webhook receiver that is safe to receive the same event five times. Use a fake gateway so you can make it fail on purpose.',
  'time': '5 hours',
  'stack': 'Node, Express, Postgres, a fake gateway that randomly times out',
  'steps': [
   {'text': 'Write the idempotency table with a unique index, and make the claim the first thing the handler does.',
    'code': '''CREATE TABLE idempotency (
  id bigserial PRIMARY KEY,
  account_id bigint NOT NULL,
  key text NOT NULL,
  status text NOT NULL CHECK (status IN ('running','done','failed')),
  body jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX idem_key ON idempotency (account_id, key);''',
    'lang': 'sql'},
   {'text': 'Make the fake gateway fail after charging, so you can see the gap between the side effect and the stored result. That gap is the whole problem.',
    'code': '''async function charge(amount) {
  const id = `ch_${crypto.randomUUID()}`;
  if (Math.random() < 0.3) throw new Error("gateway timeout after capture");   // charged anyway
  return { id, amount, status: "captured" };
}''',
    'lang': 'js'},
   {'text': 'Build the webhook receiver: raw body for the signature, verify, dedupe by event id, then process.',
    'code': '''app.post("/webhooks/gateway", express.raw({ type: "application/json" }), (req, res) => {
  const sig = req.get("x-signature");
  if (!verifyHmac(req.body, sig, process.env.GW_SECRET)) return res.status(400).end();
  const event = JSON.parse(req.body.toString());
  db.none("INSERT INTO webhook_events (event_id, type) VALUES ($1,$2) ON CONFLICT DO NOTHING",
          [event.id, event.type]);        // duplicate is a no-op, not an error
  res.status(200).end();                   // answer fast, process in a worker
});''',
    'lang': 'js'},
   {'text': 'Prove both halves: five parallel creates with one key, then the same webhook five times.',
    'code': '''for i in $(seq 5); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/v1/charges \\
  -H 'content-type: application/json' -H 'idempotency-key: k1' -d '{"amount":1000}'; done; echo
# 201 409 409 409 200  -> one charge in the database

for i in $(seq 5); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/webhooks/gateway \\
  -H "x-signature: $SIG" -d "$BODY"; done; echo
# 200 200 200 200 200  -> one ledger row''',
    'lang': 'bash'}],
  'done': ['One charge created from five concurrent requests with the same key',
           'A 409 for requests that arrive while the first is still running',
           'A webhook receiver that verifies the signature against the raw body and survives five deliveries',
           'A note in the README on what happens if the process dies between the charge and the stored result'],
  'learn': 'You will have handled the exact failure that costs real money: a side effect that happened and a response that did not. The same pattern covers order creation, emails and job enqueueing.'},
 {'title': 'A public data API with keys, limits and an OpenAPI spec',
  'brief': 'Take a dataset you can get (Indian rail timings, air quality, pin codes) and publish it as an API another developer can use without asking you a question. Auth, rate limits, pagination, caching and a spec that generates a client.',
  'time': '8 to 10 hours',
  'stack': 'Node, Express, Postgres or SQLite, Redis for limits, OpenAPI 3.1',
  'steps': [
   {'text': 'Issue keys as hashes, never as plaintext, and show the key once at creation.',
    'code': '''const key = "sk_" + crypto.randomBytes(24).toString("base64url");
await db.none("INSERT INTO api_keys (account_id, prefix, hash, scopes) VALUES ($1,$2,$3,$4)",
  [accountId, key.slice(0, 8), sha256(key), ["read"]]);
return { key };   // the only time the caller sees it''',
    'lang': 'js'},
   {'text': 'Limit per key with a token bucket in Redis, and return the headers a client needs to back off politely.',
    'code': '''// returns [allowed, remaining, resetSeconds]
const lua = `
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], ARGV[2]) end
return {n <= tonumber(ARGV[1]) and 1 or 0, tonumber(ARGV[1]) - n, redis.call('TTL', KEYS[1])}`;''',
    'lang': 'js'},
   {'text': 'Write the OpenAPI document by hand for three endpoints, then generate the spec-driven tests and a typed client from it.',
    'code': '''npx @redocly/cli lint openapi.yaml
npx openapi-typescript openapi.yaml -o src/types/api.d.ts
npx schemathesis run openapi.yaml --base-url http://localhost:3000   # property-based checks''',
    'lang': 'bash'},
   {'text': 'Publish a docs page and a curl example per endpoint, then have someone else call it without your help and fix what confused them.',
    'code': 'curl -sS https://api.example.com/v1/stations?limit=3 \\\n  -H "authorization: Bearer $API_KEY" | jq \'.data[].name\'\n# the first thing a stranger tries must work, or the docs are wrong',
    'lang': 'bash'}],
  'done': ['Keys stored as hashes, with a revoke endpoint that takes effect on the next request',
           'A 429 with Retry-After and RateLimit-* headers that a client can obey',
           'An OpenAPI file that lints clean and generates a typed client',
           'Cursor pagination on every list, with a maximum limit',
           'One stranger who used it without asking you a question'],
  'learn': 'Publishing an API forces every decision this page describes, because there is no frontend to hide behind. The spec and the generated client are also the strongest portfolio artefact of the three.'}]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "system design", "fundamentals", "debugging", "debugging", "system design"]

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "CORS: what the browser blocks, and why your server answers",
  "body": "A browser refuses to let one origin read another origin's response unless the server says so with Access-Control-Allow-Origin. A simple GET is sent and the reading is blocked; a JSON POST with a custom header triggers a preflight OPTIONS that must be answered with the origin, methods and headers it asked for, or the real request never happens. Credentials, cookies and an Authorization header, require an exact origin, never a wildcard, plus Access-Control-Allow-Credentials. CORS is a browser rule, not authentication: curl and another server ignore it completely, so it protects nothing on the server side. A failing preflight appears in the console as a CORS error even when the real cause is a 404 on the OPTIONS route.",
  "code": r'''import cors from "cors";

app.use(cors({
  origin: ["https://app.example.com"],        // exact, not a wildcard
  credentials: true,                          // cookies and Authorization
  methods: ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
  allowedHeaders: ["content-type", "authorization", "idempotency-key"],
  maxAge: 600,                                // cache the preflight for ten minutes
}));

// the browser asks first, for a JSON POST
// OPTIONS /v1/orders
// Origin: https://app.example.com
// Access-Control-Request-Method: POST
// Access-Control-Request-Headers: content-type, idempotency-key

// and the answer that lets the real request through
// 204 No Content
// Access-Control-Allow-Origin: https://app.example.com
// Access-Control-Allow-Credentials: true''', "lang": "js"},
 {"name": "Validation at the edge: a schema, a limit, no surprises",
  "body": "Validate the body, the query and the path against a schema before a handler runs, reject unknown fields instead of dropping them silently, and cap the body size so a 50MB JSON document is a 413 rather than a memory incident. A schema turns a class of type bugs and injection attempts into a 422 that names the field. Coerce deliberately: every query string value is a string, and a path id stays a string until you parse it. Validate the response too, in tests, so a field that became null never reaches a client that assumes a string. The rule of thumb is that a handler should be able to assume its input has the right shape.",
  "code": r'''import { z } from "zod";
import pg from "pg";

const pool = new pg.Pool();

const CreateOrder = z.object({
  customer_id: z.string().uuid(),
  items: z.array(z.object({
    sku: z.string().min(1),
    qty: z.number().int().min(1).max(100),
  })).min(1).max(50),
}).strict();                        // an unknown key is an error, not silently dropped

const ListQuery = z.object({
  limit: z.coerce.number().int().min(1).max(100).default(20),
  cursor: z.string().optional(),
});

async function saveOrder(input) {
  const { rows } = await pool.query(
    "INSERT INTO orders (customer_id, items) VALUES ($1, $2) RETURNING id, customer_id, items",
    [input.customer_id, JSON.stringify(input.items)]
  );
  return rows[0];
}

app.post("/v1/orders", async (req, res, next) => {
  const parsed = CreateOrder.safeParse(req.body);
  if (!parsed.success) {
    return res.status(422).json({
      code: "validation_failed",
      errors: parsed.error.issues.map((i) => ({ field: i.path.join("."), message: i.message })),
    });
  }
  try {
    return res.status(201).json(await saveOrder(parsed.data));
  } catch (err) {
    return next(err);
  }
});

app.get("/v1/orders", (req, res) => {
  const { limit } = ListQuery.parse(req.query);
  return res.json({ limit });
});''', "lang": "js"},
 {"name": "Conditional writes: If-Match and the lost update",
  "body": "Two people open the same order, both edit it, both save, and the second save silently erases the first. The HTTP answer is optimistic concurrency: the read returns an ETag, the write sends If-Match with that tag, and the server refuses with 412 when the resource has changed since. It is the same idea as a version column with WHERE version = $1, expressed in headers so a cache and a proxy understand it too. Use it on anything two people can edit, require it with 428 when a blind overwrite is unacceptable, and return the new ETag on success so the client can write again without re-reading.",
  "code": r'''app.get("/v1/orders/:id", async (req, res) => {
  const order = await db.oneOrNone("SELECT id, status, version FROM orders WHERE id = $1", [req.params.id]);
  if (!order) return res.status(404).json({ code: "order_not_found" });
  res.set("ETag", `"${order.version}"`);
  return res.json(order);
});

app.patch("/v1/orders/:id", async (req, res) => {
  const ifMatch = req.get("If-Match");
  if (!ifMatch) return res.status(428).json({ code: "if_match_required" });   // Precondition Required

  const version = Number(ifMatch.replaceAll('"', ""));
  const updated = await db.oneOrNone(
    `UPDATE orders SET status = $1, version = version + 1
     WHERE id = $2 AND version = $3
     RETURNING id, status, version`,
    [req.body.status, req.params.id, version]
  );
  if (!updated) return res.status(412).json({ code: "version_conflict" });    // Precondition Failed
  res.set("ETag", `"${updated.version}"`);
  return res.json(updated);
});''', "lang": "js"},
 {"name": "Long-running work: 202, a job resource, and a place to poll",
  "body": "A request that takes forty seconds will be cut off somewhere: a proxy, a load balancer, a phone on a train. Accept the work, answer 202 with a Location header pointing at a job resource, and let the client poll that or receive a webhook. The job row is the contract: id, status, result, error and a timestamp for each transition, so a client can tell queued from running from failed. Polling needs Retry-After, or clients hammer the endpoint they were told to wait on. Fetching a finished result must be idempotent, because the client will retry it.",
  "code": r'''app.post("/v1/exports", async (req, res) => {
  const job = await db.one(
    "INSERT INTO jobs (kind, params, status) VALUES ('export', $1, 'queued') RETURNING id",
    [req.body]
  );
  await db.none("NOTIFY export_jobs, $1", [String(job.id)]);   // the worker is listening
  return res.status(202)
    .set("Location", `/v1/jobs/${job.id}`)
    .set("Retry-After", "2")
    .json({ id: job.id, status: "queued" });
});

app.get("/v1/jobs/:id", async (req, res) => {
  const job = await db.oneOrNone(
    "SELECT id, status, result, error, updated_at FROM jobs WHERE id = $1 AND account_id = $2",
    [req.params.id, req.auth.accountId]
  );
  if (!job) return res.status(404).json({ code: "job_not_found" });
  if (job.status !== "done") res.set("Retry-After", "2");
  return res.json(job);
});''', "lang": "js"},
 {"name": "Webhooks: the request you send to a customer",
  "body": "A webhook is an HTTP request you make to a URL a customer registered, so they hear about an event without polling. It has every problem of an outbound call and one more: the receiver is not yours. Expect a slow endpoint, a 500, a URL that no longer exists. So retry with backoff, keep a delivery log with the response and the attempt count, disable an endpoint after sustained failure and tell the customer, and document that delivery is at-least-once and unordered. Sign the raw body with an HMAC over a timestamp so the receiver can prove the request came from you and reject a replay, and send an event id so a duplicate can be dropped.",
  "code": r'''import crypto from "node:crypto";

function sign(secret, timestamp, rawBody) {
  return crypto.createHmac("sha256", secret).update(`${timestamp}.${rawBody}`).digest("hex");
}

async function deliver(endpoint, event) {
  const rawBody = JSON.stringify(event);
  const timestamp = Math.floor(Date.now() / 1000);
  const res = await fetch(endpoint.url, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      "x-event-id": event.id,
      "x-timestamp": String(timestamp),
      "x-signature": `t=${timestamp},v1=${sign(endpoint.secret, timestamp, rawBody)}`,
    },
    body: rawBody,
    signal: AbortSignal.timeout(5000),
  });
  if (!res.ok) throw new Error(`webhook ${res.status}`);   // retry with backoff
}

// the receiver's side: same HMAC, a fresh timestamp, a deduplicated event id
function verify(secret, header, rawBody, nowSeconds = Math.floor(Date.now() / 1000)) {
  const parts = Object.fromEntries(header.split(",").map((p) => p.split("=")));
  if (Math.abs(nowSeconds - Number(parts.t)) > 300) return false;   // replay window
  const expected = sign(secret, parts.t, rawBody);
  return crypto.timingSafeEqual(Buffer.from(expected), Buffer.from(parts.v1));
}''', "lang": "js"},
 {"name": "Uploads: stream it, cap it, or get out of the way",
  "body": "A multipart upload arrives as a stream and should be treated as one: cap the size, check the declared type, and stream it to storage instead of buffering it in memory. For anything large, do not proxy the bytes at all: issue a presigned URL so the client writes straight to object storage, then confirm the object exists before you record it. Never build a path from the uploaded filename, and never serve an upload back from your own domain with a content type the client chose. An upload endpoint that buffers is the easiest way to take a service down with a single request.",
  "code": r'''import crypto from "node:crypto";
import multer from "multer";
import { storage } from "./storage.js";       // a thin wrapper over S3 or GCS

const upload = multer({
  limits: { fileSize: 10 * 1024 * 1024, files: 1 },
  fileFilter: (req, file, cb) => {
    const ok = ["image/png", "image/jpeg", "application/pdf"].includes(file.mimetype);
    cb(ok ? null : new Error("unsupported type"), ok);
  },
});

app.post("/v1/attachments", upload.single("file"), async (req, res) => {
  const key = `uploads/${req.auth.accountId}/${crypto.randomUUID()}`;
  await storage.put(key, req.file.buffer, { contentType: req.file.mimetype });
  return res.status(201).json({ key });
});

// for a 2GB upload the client writes to storage directly and you only sign the URL
app.post("/v1/attachments/presign", async (req, res) => {
  const key = `uploads/${req.auth.accountId}/${crypto.randomUUID()}`;
  const url = await storage.presignPut(key, { expiresIn: 300, contentType: req.body.content_type });
  return res.json({ url, key });
});''', "lang": "js"},
 {"name": "Bulk operations: pick the failure model first",
  "body": "A client with five hundred rows wants one call, not five hundred. Accept an array, cap the batch size, and decide before you write code whether the batch is all-or-nothing in one transaction or per-item with a result for each. A bulk import usually wants partial success, but then it has to return the index of every failure, or the client cannot retry intelligently. Make the request idempotent with a key, because a batch is the most likely thing to be retried after a timeout, and a retry that duplicates five hundred orders is worse than the timeout. Answer 207 when some items failed and 201 when none did.",
  "code": r'''app.post("/v1/orders/bulk", async (req, res) => {
  const items = req.body.items;
  if (!Array.isArray(items) || items.length > 500) {
    return res.status(422).json({ code: "batch_too_large", max: 500 });
  }

  const results = [];
  for (const [index, item] of items.entries()) {
    try {
      const order = await db.tx((t) => t.createOrder(item));   // one transaction per item
      results.push({ index, status: 201, id: order.id });
    } catch (err) {
      results.push({ index, status: 422, error: err.code ?? "insert_failed" });
    }
  }

  const failed = results.filter((r) => r.status !== 201).length;
  return res.status(failed ? 207 : 201).json({ results, failed });
});''', "lang": "js"},
 {"name": "GraphQL, gRPC or REST: what each one is for",
  "body": "REST is a resource model over HTTP, and it inherits the cache, the status codes, the proxies and the logs that every tool already understands, which is why it is the default. GraphQL lets a client ask for exactly the fields it needs across several resources in one request; that is worth the cost when many clients want different shapes, and the cost is that per-query rate limiting, caching and the N+1 inside resolvers become your problem. gRPC is a typed contract over HTTP/2 with streaming, which suits internal service-to-service calls and is awkward from a browser. The answer an interviewer wants is not a favourite, it is the condition: public and cacheable points to REST, many varied clients over one graph points to GraphQL, internal low-latency calls point to gRPC.",
  "code": 'import grpc from "@grpc/grpc-js";\nimport { OrdersClient } from "./gen/orders_grpc_pb.js";\n\nconst { credentials } = grpc;\n\n// REST: one resource, cacheable by any proxy\nconst order = await (await fetch("/v1/orders/42")).json();\n\n// GraphQL: one request, exactly the fields this screen uses\nconst res = await fetch("/graphql", {\n  method: "POST",\n  headers: { "content-type": "application/json" },\n  body: JSON.stringify({\n    query: `query OrderSummary { order(id: "42") { id total customer { name } } }`,\n  }),\n});\nconst { data } = await res.json();\n\n// gRPC: a typed contract over HTTP/2, generated from a .proto file\n// service Orders { rpc GetOrder (GetOrderRequest) returns (Order); }\n// message Order { string id = 1; string customer_name = 2; int64 total_cents = 3; }\nconst client = new OrdersClient("orders.internal:50051", credentials.createInsecure());\nconst summary = await client.getOrder({ id: "42" });', "lang": "js"},
 {"name": "Keeping the contract true: spec, generated types, contract tests",
  "body": "An OpenAPI file that is linted, generated from and tested against is the only documentation that cannot drift, because something fails when it does. Write the spec for each endpoint, generate a typed client and request types from it, and run the tests against the spec so a response that stops matching is a red build rather than a partner's incident. Contract tests cover the half a schema cannot: a field that is sometimes missing, a status code nobody documented, a timeout under load. If partners build on the API, diff the spec in review so a breaking change is visible in the pull request.",
  "code": r'''// package.json scripts
// "spec:lint": "redocly lint openapi.yaml"
// "spec:types": "openapi-typescript openapi.yaml -o src/types/api.d.ts"
// "spec:test": "schemathesis run openapi.yaml --base-url http://localhost:3000"

import { readFileSync } from "node:fs";
import { validate } from "./openapi-validator.js";

const spec = JSON.parse(readFileSync("openapi.yaml", "utf8"));

export function assertMatchesSpec(path, status, body) {
  const errors = validate(spec, path, status, body);
  if (errors.length) throw new Error(`${path} ${status}: ${errors.join("; ")}`);
}

// in a test: the response is checked against the published contract
assertMatchesSpec("/v1/orders/{id}", 200, await (await fetch("/v1/orders/42")).json());''', "lang": "js"},
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {"title": "Answering the preflight with a 404",
  "wrong": "app.get(\"/v1/orders\", listOrders);\n// no OPTIONS route, so the browser's preflight gets a 404\n// and the real POST never leaves the browser",
  "right": "app.use(cors({ origin: [\"https://app.example.com\"], credentials: true }));\napp.get(\"/v1/orders\", listOrders);",
  "why": "A JSON POST with an Authorization header is not a simple request, so the browser sends OPTIONS first and only sends the real request when the preflight is answered with the right Allow-Origin, Allow-Methods and Allow-Headers. A 404 on OPTIONS is reported as a CORS error, which sends people looking at the response headers of a request that never happened. Answer the preflight in one middleware, before the routes."},
 {"title": "Letting a validation error become a 500",
  "wrong": "app.post(\"/v1/orders\", async (req, res) => {\n  const total = req.body.items.reduce((s, i) => s + i.qty * i.price, 0);   // TypeError when items is missing\n  res.status(201).json(await save(total));\n});",
  "right": "const parsed = CreateOrder.safeParse(req.body);\nif (!parsed.success) return res.status(422).json({ code: \"validation_failed\", errors: parsed.error.issues });\nconst total = parsed.data.items.reduce((s, i) => s + i.qty * i.price, 0);",
  "why": "An unvalidated body throws inside the handler, the error middleware turns it into a 500, and the client reads a 500 as your bug and retries it. A 422 tells the client the request was wrong, names the field, and stops the retry loop. It also keeps the 500 graph honest, so a spike means something real."},
 {"title": "Retrying a POST that was never idempotent",
  "wrong": "for (let attempt = 0; attempt < 3; attempt++) {\n  try { return await post(\"/v1/charges\", body); } catch (e) { await sleep(2 ** attempt * 100); }\n}",
  "right": "const key = crypto.randomUUID();\nreturn await post(\"/v1/charges\", body, { \"Idempotency-Key\": key });   // the server dedupes",
  "why": "The retry exists because the response was lost, which is exactly the case where the server may already have done the work. Without a key the second attempt creates a second charge, and the customer sees two debits. Retry only GET, PUT and DELETE by default, and give a POST an idempotency key before you let a client retry it."},
])

PAGE["interview"].extend([
 {"q": "What is a CORS preflight, and when is it sent?",
  "a": "An OPTIONS request the browser sends before a request it considers non-simple: a method other than GET, HEAD or POST, a content type other than the three form types, or a custom header such as Authorization. The server answers with the origin, methods and headers it allows, and the browser only then sends the real request. A 404 or a missing header on the preflight shows up as a CORS error, so the fix is usually a middleware before the routes, not a change to the endpoint."},
 {"q": "How do you stop two clients overwriting each other's edits?",
  "a": "Optimistic concurrency: the read returns an ETag or a version, the write sends If-Match or the version in the body, and the update runs with WHERE version = $1. If no row matches, answer 412 and let the client re-read and merge. It costs one column and no locks, and it fails loudly instead of losing an edit. Use SELECT FOR UPDATE only when the transaction must hold the row for its whole length."},
 {"q": "An export takes forty seconds. How do you design the endpoint?",
  "a": "Return 202 Accepted with a Location header for a job resource, run the work on a worker, and let the client poll the job or receive a webhook. The job row carries status, result, error and timestamps, the poll answers Retry-After while it is running, and fetching a finished result is idempotent. A synchronous forty-second request will be cut off by some proxy you do not control."},
 {"q": "How do you deliver a webhook reliably, and how does the receiver trust it?",
  "a": "Retry with exponential backoff on a non-2xx or a timeout, log every attempt with the response, disable an endpoint after sustained failure, and document at-least-once delivery with no ordering. Sign the raw body with an HMAC over a timestamp and send the event id, so the receiver can verify the signature, reject a stale timestamp, and drop a duplicate id."},
 {"q": "How does a client upload a 2GB file to your API?",
  "a": "Not through your API process. Issue a presigned URL for object storage, let the client upload directly, then confirm the object exists and record it. If the bytes must pass through you, stream them with a size cap and a timeout, never buffer. Either way the storage key is generated by the server, never built from the uploaded filename."},
 {"q": "Bulk import: all-or-nothing or partial success?",
  "a": "Decide by what the client can do with a failure. A financial batch usually wants all-or-nothing in one transaction, so a bad row cannot leave half the money moved. An import usually wants partial success with a result per item, 207, and the index of each failure so the client can fix and resend only those. Both need a cap on the batch size and an idempotency key, because a batch is the thing most likely to be retried."},
 {"q": "When would you choose GraphQL or gRPC over REST?",
  "a": "GraphQL when many clients need different shapes of the same graph and the round trips are the problem, accepting that caching and per-query rate limiting become yours to solve. gRPC for internal service-to-service calls where a typed contract and streaming matter and the browser is not the client. REST stays the default for anything public, cacheable and long-lived, because every proxy, log and client already understands it."},
 {"q": "How do you keep the API and its documentation in sync?",
  "a": "Make the spec the source: lint it in CI, generate the client and the types from it, and run contract tests that check real responses against it. Then a change that breaks the contract fails the build instead of surprising a partner. Diff the spec in review so a breaking change is visible in the pull request."},
])
