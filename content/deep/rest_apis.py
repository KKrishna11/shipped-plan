# -*- coding: utf-8 -*-
"""Deep page: REST APIs."""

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
  {
   'name': 'Resources, verbs and status codes',
   'body': 'A URL names a thing and the method says what to do to it, which is the whole of REST and the reason it survives: every proxy, cache and log already understands it. GET /orders/42 reads, POST /orders creates, PATCH /orders/42 changes some fields, PUT replaces the whole representation, DELETE removes it. GET, PUT and DELETE are idempotent, so sending one twice leaves the same state as sending it once, which is what makes a retry safe without an idempotency key; POST is not, which is why POST needs one. Status codes are the second half of the contract and they are not decoration: 201 with a Location header for a create, 204 for a delete with no body, 400 for a malformed request, 404 for something that is not there, 409 for a conflict with the current state, 422 for a body that parsed but failed validation, 429 for a limit. Returning 200 with an error object breaks every client library, cache and monitor that reads the status. The mistake it prevents is the API where everything is 200 and the client has to parse a body to know whether the write happened. The listing runs each verb and prints the status the client actually receives.',
   'code': 'import express from "express";\n\nconst app = express();\napp.use(express.json());\n\nconst orders = new Map([["42", { id: "42", total: 4990, status: "paid" }]]);\n\napp.get("/orders/:id", (req, res) => {\n  const order = orders.get(req.params.id);\n  if (!order) return res.status(404).json({ error: "not found" });\n  return res.status(200).json(order);\n});\n\napp.post("/orders", (req, res) => {\n  const id = String(orders.size + 100);\n  const order = { id, total: req.body.total, status: "pending" };\n  orders.set(id, order);\n  // the Location header is where the new resource can be read\n  return res.status(201).location(`/orders/${id}`).json(order);\n});\n\napp.put("/orders/:id", (req, res) => {\n  if (!orders.has(req.params.id)) return res.status(404).json({ error: "not found" });\n  const order = { id: req.params.id, total: req.body.total, status: req.body.status };\n  orders.set(order.id, order);\n  return res.status(200).json(order);            // PUT twice: same state, same answer\n});\n\napp.delete("/orders/:id", (req, res) => {\n  if (!orders.delete(req.params.id)) return res.status(404).json({ error: "not found" });\n  return res.status(204).end();                   // no body on a 204\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const show = async (label, promise) => {\n    const res = await promise;\n    console.log(label, res.status, res.headers.get("location") ?? "");\n  };\n  await show("GET   /orders/42", fetch(`${base}/orders/42`));\n  await show("GET   /orders/99", fetch(`${base}/orders/99`));\n  await show("POST  /orders", fetch(`${base}/orders`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ total: 1200 }) }));\n  await show("PUT   /orders/42", fetch(`${base}/orders/42`, { method: "PUT",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ total: 4990, status: "shipped" }) }));\n  await show("DEL   /orders/42", fetch(`${base}/orders/42`, { method: "DELETE" }));\n  await show("DEL   again", fetch(`${base}/orders/42`, { method: "DELETE" }));\n  server.close();\n});',
  },
  {
   'name': 'Idempotency: the retry that charges twice',
   'body': 'Every network fails somewhere. A client sends POST /charges, the server creates the charge, and the response is lost; the client retries, and now the customer has two debits. The fix is an idempotency key: the client generates a unique value per logical attempt, sends it in a header, and the server stores it with the response it produced. A retry with the same key returns the stored response instead of doing the work again. Four details decide whether it holds. The key must be stored in the same transaction as the effect, or a crash between them leaves a key with no charge or a charge with no key. A retry that arrives while the first is still running must get 409 or wait, not run twice. The stored response includes the status code, not just the body. And the key belongs to the credential that sent it, so one client cannot replay another\'s. Without a key, the fallback is a natural key with a unique constraint, which works for a create and not for a transfer. The mistake it prevents is the double charge, the duplicate order and the double email, which all look like a client bug and are a missing server guarantee. The listing runs the same key twice.',
   'code': 'import express from "express";\nimport { randomUUID } from "node:crypto";\n\nconst app = express();\napp.use(express.json());\n\nconst charges = new Map();          // chargeId -> charge\nconst idempotency = new Map();      // key -> { status, body }\n\napp.post("/charges", (req, res) => {\n  const key = req.get("idempotency-key");\n  if (!key) return res.status(400).json({ error: "idempotency-key header is required" });\n\n  const seen = idempotency.get(key);\n  if (seen) {\n    // the same request, already done: return the same answer, do not charge again\n    return res.status(seen.status).json(seen.body);\n  }\n\n  const charge = { id: randomUUID(), amount: req.body.amount, status: "captured" };\n  charges.set(charge.id, charge);\n  idempotency.set(key, { status: 201, body: charge });   // in the same commit as the effect\n  return res.status(201).json(charge);\n});\n\napp.get("/charges", (req, res) => res.json([...charges.values()]));\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const key = randomUUID();\n  const body = JSON.stringify({ amount: 4990 });\n\n  const first = await fetch(`${base}/charges`, { method: "POST",\n    headers: { "content-type": "application/json", "idempotency-key": key }, body });\n  const retry = await fetch(`${base}/charges`, { method: "POST",\n    headers: { "content-type": "application/json", "idempotency-key": key }, body });\n  const other = await fetch(`${base}/charges`, { method: "POST",\n    headers: { "content-type": "application/json", "idempotency-key": randomUUID() }, body });\n\n  console.log("first", first.status, "retry", retry.status, "new key", other.status);\n  const list = await (await fetch(`${base}/charges`)).json();\n  console.log("charges in the database:", list.length);    // 2, not 3\n  console.log("same charge returned:", (await retry.json()).id === (await first.json()).id);\n  server.close();\n});',
  },
  {
   'name': 'Errors as a contract',
   'body': 'An error body is part of the API, so it needs a schema and a stable set of codes, not a sentence that changes when someone edits a message. RFC 9457 defines problem details: a JSON object with type, title, status, detail and instance, served as application/problem+json, and even if you do not use that exact shape you need the same three things, a machine-readable code, a human message, and the field that failed when it is a validation error. Never put a stack trace, a SQL string or an internal id in the body: it is a map of your system for anyone probing it, and it changes between deploys. One error handler at the edge turns every exception into that shape, so a handler that throws and a handler that returns an error look the same to the client. Keep the correlation id in the body and the log, so a support ticket can be traced to one request. And document the error codes per endpoint, because a client\'s retry logic depends on them: 409 is retryable after a change, 422 is not retryable without a fix. The mistake it prevents is the client that retries a validation error forever because the body said something went wrong. The listing has one shape and one handler.',
   'code': 'import express from "express";\n\nclass ApiError extends Error {\n  constructor(status, code, detail, field) {\n    super(detail);\n    this.status = status;\n    this.code = code;\n    this.detail = detail;\n    this.field = field;\n  }\n}\n\nconst app = express();\napp.use(express.json());\n\napp.post("/orders", (req, res, next) => {\n  try {\n    if (typeof req.body.amount !== "number") {\n      throw new ApiError(422, "invalid_amount", "amount must be a number", "amount");\n    }\n    if (req.body.amount <= 0) {\n      throw new ApiError(422, "amount_out_of_range", "amount must be at least 1", "amount");\n    }\n    res.status(201).json({ id: "o_4471", amount: req.body.amount });\n  } catch (error) {\n    next(error);\n  }\n});\n\n// one handler: every failure leaves in the same shape, with no internals\napp.use((error, req, res, next) => {\n  const status = error.status ?? 500;\n  const body = {\n    type: `https://api.example.com/problems/${error.code ?? "internal"}`,\n    title: status >= 500 ? "Internal error" : error.message,\n    status,\n    detail: status >= 500 ? "The request could not be completed" : error.detail,\n    code: error.code ?? "internal",\n    field: error.field,\n    trace_id: req.get("x-request-id") ?? "local",\n  };\n  if (status >= 500) console.error(JSON.stringify({ code: body.code, message: error.message }));\n  res.status(status).type("application/problem+json").json(body);\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const post = (body) => fetch(`${base}/orders`, { method: "POST",\n    headers: { "content-type": "application/json", "x-request-id": "req-1" },\n    body: JSON.stringify(body) });\n\n  for (const payload of [{ amount: "4990" }, { amount: -5 }, { amount: 4990 }]) {\n    const res = await post(payload);\n    const body = await res.json();\n    console.log(res.status, res.headers.get("content-type"), body.code ?? "ok", body.field ?? "");\n  }\n  server.close();\n});',
  },
  {
   'name': 'Pagination, filtering and list responses',
   'body': 'A list endpoint is the one clients call most and the one that ages worst. Three decisions matter. Never return an unbounded list: every list takes a limit with a server-side maximum, because one client asking for a million rows is an outage. Choose cursor pagination over offset once the table is large, because OFFSET 10000 makes the database produce 10,020 rows and throw 10,000 away, while a cursor starts at the last row of the previous page and costs the same on page one and page nine hundred. A cursor also does not skip or repeat rows when something is inserted during the walk, which offset does. And put the envelope in the contract: data, next_cursor and has_more, with the cursor opaque to the client so you can change what it encodes. Filters are parameters with a documented type and a whitelist of sortable fields, not a query language, because an arbitrary sort column is an injection and an unindexed sort is a table scan. The mistake it prevents is the mobile app that hangs on page 400 and the export that duplicates rows. The listing has the envelope, the cursor and the whitelist.',
   'code': 'import express from "express";\n\nconst ROWS = Array.from({ length: 250 }, (_, i) => ({\n  id: i + 1,\n  customer: `c${(i % 7) + 1}`,\n  total: 1000 + i * 3,\n}));\n\nconst app = express();\nconst SORTS = new Set(["id", "total"]);\n\napp.get("/orders", (req, res) => {\n  const limit = Math.min(Number(req.query.limit ?? 20), 100);     // a server-side maximum\n  if (!Number.isInteger(limit) || limit < 1) {\n    return res.status(422).json({ error: "limit must be between 1 and 100" });\n  }\n  const sort = String(req.query.sort ?? "id");\n  if (!SORTS.has(sort)) {\n    return res.status(422).json({ error: `sort must be one of ${[...SORTS].join(", ")}` });\n  }\n  const customer = req.query.customer ? String(req.query.customer) : null;\n\n  let rows = ROWS.filter((row) => (customer ? row.customer === customer : true));\n  rows.sort((a, b) => a[sort] - b[sort]);\n\n  const after = req.query.cursor ? Number(Buffer.from(String(req.query.cursor), "base64url").toString()) : 0;\n  const page = rows.filter((row) => row[sort] > after).slice(0, limit);\n  const last = page.at(-1);\n  const hasMore = rows.some((row) => (last ? row[sort] > last[sort] : false));\n\n  return res.json({\n    data: page,\n    next_cursor: last ? Buffer.from(String(last[sort])).toString("base64url") : null,\n    has_more: hasMore,\n  });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  let url = `${base}/orders?limit=10&customer=c3`;\n  let pages = 0;\n  let seen = 0;\n  let body;\n  do {\n    body = await (await fetch(url)).json();\n    pages += 1;\n    seen += body.data.length;\n    url = `${base}/orders?limit=10&customer=c3&cursor=${body.next_cursor}`;\n  } while (body.has_more);\n\n  console.log("pages", pages, "rows", seen, "| first id", body.data[0]?.id);\n  const bad = await fetch(`${base}/orders?sort=total;drop`);\n  console.log("bad sort:", bad.status, (await bad.json()).error);\n  const tooBig = await fetch(`${base}/orders?limit=5000`);\n  console.log("limit capped at:", (await tooBig.json()).data.length);\n  server.close();\n});',
  },
  {
   'name': 'Auth: keys, tokens and scopes',
   'body': 'Authentication answers who is calling and authorisation answers what they may do, and both belong in middleware so no handler has to remember them. Three shapes cover most APIs. An API key is a long random string in a header, cheap to issue and impossible to scope finely; store only its hash, never the key, and compare with a constant-time function so the response time does not leak the prefix. OAuth 2 client credentials is the machine-to-machine flow: the partner exchanges an id and a secret for a short-lived token carrying scopes, which is what lets you revoke one integration without touching the others. A signed token for a user is the third, and it belongs in an Authorization header rather than a cookie for a public API, because a cookie invites CSRF. Whatever the shape, one middleware attaches a principal and its scopes, and every route declares the scope it needs, so a missing check is visible in the route table. The mistake it prevents is the endpoint that forgets to check ownership and returns another customer\'s order because the id was in the path. The listing has the hash, the scope check and the 401 against the 403.',
   'code': 'import express from "express";\nimport { createHash, timingSafeEqual, randomBytes } from "node:crypto";\n\nconst app = express();\napp.use(express.json());\n\n// keys are stored as hashes: a leaked database does not leak credentials\nconst hash = (value) => createHash("sha256").update(value).digest();\nconst KEYS = new Map([\n  [hash("sk_live_alpha").toString("hex"), { id: "alpha", scopes: new Set(["orders:read"]) }],\n  [hash("sk_live_beta").toString("hex"), { id: "beta", scopes: new Set(["orders:read", "orders:write"]) }],\n]);\n\nfunction authenticate(req, res, next) {\n  const raw = (req.get("authorization") ?? "").replace(/^Bearer /, "");\n  if (!raw) return res.status(401).json({ error: "missing credential" });\n\n  const digest = hash(raw).toString("hex");\n  const record = KEYS.get(digest);\n  if (!record) return res.status(401).json({ error: "invalid credential" });\n\n  // constant time: the comparison must not reveal how much of the key matched\n  timingSafeEqual(hash(raw), Buffer.from(digest, "hex"));\n  req.principal = record;\n  return next();\n}\n\nconst requireScope = (scope) => (req, res, next) => {\n  if (!req.principal.scopes.has(scope)) {\n    return res.status(403).json({ error: `requires scope ${scope}` });   // known caller, not allowed\n  }\n  return next();\n};\n\napp.get("/orders", authenticate, requireScope("orders:read"), (req, res) => {\n  res.json({ caller: req.principal.id, orders: [{ id: "o_4471" }] });\n});\n\napp.post("/orders", authenticate, requireScope("orders:write"), (req, res) => {\n  res.status(201).json({ caller: req.principal.id, id: randomBytes(4).toString("hex") });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const call = (path, key, method = "GET") => fetch(`${base}${path}`, {\n    method, headers: key ? { authorization: `Bearer ${key}` } : {},\n  });\n\n  console.log("no key      ", (await call("/orders", null)).status);           // 401\n  console.log("bad key     ", (await call("/orders", "sk_live_nope")).status); // 401\n  console.log("read scope  ", (await call("/orders", "sk_live_alpha")).status); // 200\n  console.log("write denied", (await call("/orders", "sk_live_alpha", "POST")).status); // 403\n  console.log("write ok    ", (await call("/orders", "sk_live_beta", "POST")).status); // 201\n  server.close();\n});',
  },
  {
   'name': 'Versioning and deprecation without breaking clients',
   'body': 'You will change the API and someone else\'s code will break if you change it in place, so the safest versioning is not a version number at all: only make additive changes. Adding a field, adding an optional parameter, adding an endpoint and adding an enum value a client can ignore are all safe. Removing a field, renaming one, changing a type from number to string, making an optional field required, narrowing an enum or changing a status code are all breaking, however small they look. When you must break, version the URL, /v1 and /v2, because it is the one place a client cannot miss; a header is invisible in a browser and a log, and a query parameter gets dropped by proxies. Run both versions from one codebase, mark the old one deprecated with a Sunset header and a date, keep it working for a documented window, and watch the access logs by version before you remove it. The mistake it prevents is the field renamed in a minor release that silently breaks a partner\'s parser, and the version header that half the clients never send. The listing has the additive change, the version switch and the deprecation headers.',
   'code': 'import express from "express";\n\nconst app = express();\napp.use(express.json());\n\nconst ORDER = { id: "o_4471", total: 4990, currency: "INR", status: "paid" };\n\n// additive: v1 keeps its shape, v2 adds a field, both read the same data\napp.get("/v1/orders/:id", (req, res) => {\n  res.set("Deprecation", "true");\n  res.set("Sunset", "Wed, 01 Jul 2027 00:00:00 GMT");\n  res.set("Link", \'</v2/orders/\' + req.params.id + \'>; rel="successor-version"\');\n  res.json(ORDER);\n});\n\napp.get("/v2/orders/:id", (req, res) => {\n  res.json({ ...ORDER, placed_at: "2026-12-28T09:00:00+05:30" });\n});\n\n// a breaking change lives behind a new version, never in the old one\napp.get("/v2/orders/:id/lines", (req, res) => {\n  res.json({ data: [{ sku: "tea", qty: 2, cents: 450 }] });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const v1 = await fetch(`${base}/v1/orders/o_4471`);\n  const v2 = await fetch(`${base}/v2/orders/o_4471`);\n  console.log("v1 keys", Object.keys(await v1.json()).join(","));\n  console.log("v2 keys", Object.keys(await v2.json()).join(","));\n  console.log("sunset header:", v1.headers.get("sunset"));\n  console.log("successor:", v1.headers.get("link"));\n  console.log("v2 new endpoint:", (await fetch(`${base}/v2/orders/o_4471/lines`)).status);\n  server.close();\n});',
  },
  {
   'name': 'Rate limits, timeouts and retries',
   'body': 'A public API gets called by code that loops on failure, so limits are not optional: they are how one client\'s bug stops being everyone\'s outage. Return 429 with Retry-After and the RateLimit-Limit, RateLimit-Remaining and RateLimit-Reset headers, and count per credential rather than per IP, because a partner behind one NAT is one IP and a thousand callers. Use a token bucket so a client can burst and still be bounded over time, and tell the client what the limit is instead of letting it discover the number by failing. Inside your own service the mirror image applies: every outbound call needs a timeout, because a hung dependency holds sockets until the process runs out; retries need exponential backoff with jitter, or every client retries at the same instant and the recovering service is knocked over again; and a retry must only happen for an error that can succeed on the second attempt, which means not for a 400 and not for a POST without an idempotency key. The mistake it prevents is the retry storm that turns a ten-second blip into a ten-minute outage. The listing has the bucket, the headers and a client that respects Retry-After.',
   'code': 'import express from "express";\n\nconst LIMIT = 5;          // requests per window\nconst WINDOW_MS = 1000;\n\nfunction tokenBucket({ limit, windowMs }) {\n  const buckets = new Map();\n  return function limitRequest(req, res, next) {\n    const key = req.get("authorization") ?? req.ip;\n    const now = Date.now();\n    const bucket = buckets.get(key) ?? { tokens: limit, resetAt: now + windowMs };\n\n    if (now >= bucket.resetAt) {\n      bucket.tokens = limit;\n      bucket.resetAt = now + windowMs;\n    }\n\n    res.set("RateLimit-Limit", String(limit));\n    res.set("RateLimit-Remaining", String(Math.max(bucket.tokens - 1, 0)));\n    res.set("RateLimit-Reset", String(Math.ceil((bucket.resetAt - now) / 1000)));\n\n    if (bucket.tokens <= 0) {\n      res.set("Retry-After", String(Math.ceil((bucket.resetAt - now) / 1000)));\n      return res.status(429).json({ error: "rate limit exceeded" });\n    }\n\n    bucket.tokens -= 1;\n    buckets.set(key, bucket);\n    return next();\n  };\n}\n\nconst app = express();\napp.use(tokenBucket({ limit: LIMIT, windowMs: WINDOW_MS }));\napp.get("/orders", (req, res) => res.json({ ok: true }));\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const statuses = [];\n  for (let i = 0; i < 7; i += 1) {\n    const res = await fetch(`${base}/orders`, { headers: { authorization: "Bearer alpha" } });\n    statuses.push(res.status);\n    if (res.status === 429) {\n      console.log("retry after", res.headers.get("retry-after"), "s | remaining",\n        res.headers.get("ratelimit-remaining"));\n    }\n  }\n  console.log("statuses", statuses.join(" "));\n\n  // the client half: backoff with jitter, and only for errors that can succeed later\n  const backoff = (attempt) => {\n    const base = Math.min(2 ** attempt * 100, 5000);\n    return base / 2 + Math.random() * (base / 2);      // full jitter, so clients spread out\n  };\n  console.log("delays ms", [0, 1, 2, 3].map((n) => Math.round(backoff(n))).join(", "));\n  console.log("retryable:", [429, 500, 503].every((s) => s >= 429), "| not retryable:", 400 < 429);\n  server.close();\n});',
  },
  {
   'name': 'Caching with ETag and Cache-Control',
   'body': 'HTTP already has a caching system and using it is cheaper than building one. An ETag is a version tag for a representation: return it on a GET, and the client sends it back in If-None-Match; if nothing changed you answer 304 with no body, which saves the payload and the serialisation on both ends. Cache-Control tells clients and CDNs how long they may keep it: private, max-age=60 for a user\'s own data, no-store for anything with a session or a token in it, and public with s-maxage when a shared cache may hold it. Two mistakes make caching dangerous rather than useful. Caching a response that depends on the caller without Vary, so one user\'s private data is served to another, and caching a mutation or a 500. And an ETag computed from a random value or a timestamp instead of the content, so it changes on every request and the 304 never happens, which is a cache that costs more than it saves. The mistake it prevents is the support dashboard that reloads four megabytes every five seconds and the cached login response that shows one user another\'s orders. The listing has the ETag, the 304 and the no-store on the sensitive route.',
   'code': 'import express from "express";\nimport { createHash } from "node:crypto";\n\nconst app = express();\n\nconst ORDER = { id: "o_4471", total: 4990, status: "paid" };\nconst body = JSON.stringify(ORDER);\n// the tag is a hash of the content: it changes when the content changes, not when the clock does\nconst etag = `"${createHash("sha1").update(body).digest("base64url")}"`;\n\napp.get("/orders/:id", (req, res) => {\n  res.set("Cache-Control", "private, max-age=60, must-revalidate");\n  res.set("ETag", etag);\n  res.set("Vary", "Authorization");            // never share this across callers\n\n  if (req.get("if-none-match") === etag) {\n    return res.status(304).end();              // no body: the client keeps what it has\n  }\n  return res.type("application/json").send(body);\n});\n\napp.get("/session", (req, res) => {\n  res.set("Cache-Control", "no-store");        // a token in the response must never be cached\n  res.json({ token: "short-lived" });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const first = await fetch(`${base}/orders/o_4471`);\n  const tag = first.headers.get("etag");\n  const second = await fetch(`${base}/orders/o_4471`, { headers: { "if-none-match": tag } });\n  const third = await fetch(`${base}/orders/o_4471`, { headers: { "if-none-match": \'"stale"\' } });\n\n  console.log("first", first.status, first.headers.get("cache-control"));\n  console.log("revalidated", second.status, "body bytes", (await second.text()).length);\n  console.log("changed tag", third.status, "| vary:", first.headers.get("vary"));\n  console.log("session cache:", (await fetch(`${base}/session`)).headers.get("cache-control"));\n  server.close();\n});',
  },
  {
   'name': 'CORS: what the browser blocks, and why your server answers',
   'body': 'A browser refuses to let one origin read another origin\'s response unless the server says so, and it enforces that in the browser, not on the server: curl and a server-to-server call ignore CORS entirely, which is why a working integration can still fail in the app. A simple GET is sent and the reading is blocked; a POST with a JSON content type or a custom header triggers a preflight OPTIONS that must be answered with the origin, methods and headers the browser asked for, or the real request never happens. Credentials, cookies and an Authorization header require Access-Control-Allow-Credentials and an exact origin, never a wildcard, because a wildcard with credentials is refused by the browser and would be a hole if it were not. Echo only origins on an allowlist, and answer the preflight with the methods you actually support. CORS is not authorisation: it stops another site reading your API with the user\'s cookie, and does nothing about a server that calls you directly. The mistake it prevents is the wildcard origin added to make the error go away, which lets any site read the response. The listing answers the preflight and refuses an origin off the list.',
   'code': 'import express from "express";\n\nconst ALLOWED = new Set(["https://app.example.com", "https://admin.example.com"]);\n\nconst app = express();\n\napp.use((req, res, next) => {\n  const origin = req.get("origin");\n  if (origin && ALLOWED.has(origin)) {\n    res.set("Access-Control-Allow-Origin", origin);        // echo the exact origin\n    res.set("Access-Control-Allow-Credentials", "true");   // cookies need an exact origin\n    res.set("Vary", "Origin");                             // caches must key on it\n  }\n  if (req.method === "OPTIONS") {\n    // the preflight: say what the real request may do, then end it\n    res.set("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE");\n    res.set("Access-Control-Allow-Headers", "content-type, authorization");\n    res.set("Access-Control-Max-Age", "600");\n    return res.status(204).end();\n  }\n  return next();\n});\n\napp.get("/orders", (req, res) => res.json({ data: [{ id: "o_4471" }] }));\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n\n  const allowed = await fetch(`${base}/orders`, { headers: { origin: "https://app.example.com" } });\n  const denied = await fetch(`${base}/orders`, { headers: { origin: "https://evil.example.net" } });\n  const preflight = await fetch(`${base}/orders`, {\n    method: "OPTIONS",\n    headers: { origin: "https://app.example.com", "access-control-request-method": "POST" },\n  });\n\n  console.log("allowed origin:", allowed.headers.get("access-control-allow-origin"));\n  console.log("other origin:", denied.headers.get("access-control-allow-origin"));   // null\n  console.log("preflight:", preflight.status, preflight.headers.get("access-control-allow-methods"));\n  console.log("vary:", allowed.headers.get("vary"));\n  server.close();\n});',
  },
  {
   'name': 'Validation at the edge: a schema, a limit, no surprises',
   'body': 'Validate the body, the query and the path against a schema before a handler runs, reject unknown fields instead of dropping them silently, and cap the body size so a 50MB JSON document is a 413 rather than a memory incident. A schema turns a class of type bugs and injection attempts into a 422 that names the field, and it is the only place that knows what the endpoint accepts, which makes the handler short and the contract testable. Coerce deliberately: every query string value arrives as a string, so a limit is Number(limit) with a check, and a path id stays a string until the database casts it. Do not validate only in the client, and do not trust a value because it came from your own front end. Reject unknown fields rather than stripping them, because a client that sends a misspelled field and gets a 201 believes the value was stored. Validate on the way out too: a response that leaks a field the schema does not mention is how an internal id reaches a client. The mistake it prevents is the string where a number was expected that becomes a 500 inside a handler, and the extra field that silently overwrote a column. The listing has the schema, the limit and the error shape.',
   'code': 'import express from "express";\n\nconst app = express();\napp.use(express.json({ limit: "100kb" }));       // a body limit is the cheapest defence\n\nconst ORDER_SCHEMA = {\n  amount: { type: "number", required: true, min: 1 },\n  currency: { type: "string", required: true, oneOf: ["INR", "USD"] },\n  note: { type: "string", required: false, maxLength: 140 },\n};\n\nfunction validate(schema, input) {\n  const errors = [];\n  const out = {};\n  for (const [field, rule] of Object.entries(schema)) {\n    const value = input[field];\n    if (value === undefined) {\n      if (rule.required) errors.push({ field, message: "is required" });\n      continue;\n    }\n    if (rule.type === "number" && typeof value !== "number") {\n      errors.push({ field, message: "must be a number" });\n      continue;\n    }\n    if (rule.type === "string" && typeof value !== "string") {\n      errors.push({ field, message: "must be a string" });\n      continue;\n    }\n    if (rule.min !== undefined && value < rule.min) errors.push({ field, message: `must be at least ${rule.min}` });\n    if (rule.oneOf && !rule.oneOf.includes(value)) errors.push({ field, message: `must be one of ${rule.oneOf.join(", ")}` });\n    if (rule.maxLength && value.length > rule.maxLength) errors.push({ field, message: `must be at most ${rule.maxLength} characters` });\n    out[field] = value;\n  }\n  // an unknown field is a client bug, not something to drop quietly\n  for (const key of Object.keys(input)) {\n    if (!(key in schema)) errors.push({ field: key, message: "is not accepted" });\n  }\n  return { value: out, errors };\n}\n\napp.post("/orders", (req, res) => {\n  const { value, errors } = validate(ORDER_SCHEMA, req.body ?? {});\n  if (errors.length > 0) return res.status(422).json({ error: "validation_failed", errors });\n  return res.status(201).json({ id: "o_4471", ...value });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const post = (body) => fetch(`${base}/orders`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify(body) });\n\n  for (const payload of [\n    { amount: "4990", currency: "INR" },\n    { amount: 4990, currency: "GBP", note: "x".repeat(200) },\n    { amount: 4990, currency: "INR", ammount: 1 },\n    { amount: 4990, currency: "INR" },\n  ]) {\n    const res = await post(payload);\n    const body = await res.json();\n    console.log(res.status, body.errors ? body.errors.map((e) => `${e.field} ${e.message}`).join("; ") : "accepted");\n  }\n  server.close();\n});',
  },
  {
   'name': 'Conditional writes: If-Match and the lost update',
   'body': 'Two people open the same order, both edit it, both save, and the second save silently erases the first. The HTTP answer is optimistic concurrency: the read returns an ETag, the write sends If-Match with that tag, and the server refuses with 412 when the resource has changed since. It is the same idea as a version column with WHERE version = $1, expressed in headers so a cache and a proxy understand it, and the two should agree: the ETag should be derived from the version or the content, not from a random value. Three details make it usable. A client that omits If-Match must get 428 Precondition Required rather than a silent overwrite, so the guarantee is not optional. The 412 body should include the current representation, or the client has to re-read before it can merge. And the check and the write must be one statement, or two requests can both pass the check and both write. The mistake it prevents is the concurrent edit that loses a colleague\'s work, which is invisible in logs because both requests succeeded. The listing runs the second write against a stale tag.',
   'code': 'import express from "express";\nimport { createHash } from "node:crypto";\n\nconst app = express();\napp.use(express.json());\n\nlet order = { id: "o_4471", total: 4990, status: "paid", version: 3 };\nconst tagFor = (row) => `"v${row.version}"`;\n\napp.get("/orders/:id", (req, res) => {\n  res.set("ETag", tagFor(order));\n  res.json(order);\n});\n\napp.patch("/orders/:id", (req, res) => {\n  const ifMatch = req.get("if-match");\n  if (!ifMatch) {\n    // no precondition: refuse rather than overwrite whatever is there\n    return res.status(428).json({ error: "If-Match is required for this resource" });\n  }\n  if (ifMatch !== tagFor(order)) {\n    // someone else wrote first: hand back the current state so the client can merge\n    return res.status(412).json({ error: "precondition failed", current: order, etag: tagFor(order) });\n  }\n  // the check and the write happen together, and the version moves on\n  order = { ...order, ...req.body, version: order.version + 1 };\n  res.set("ETag", tagFor(order));\n  return res.json(order);\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const current = await fetch(`${base}/orders/o_4471`);\n  const staleTag = current.headers.get("etag");\n  console.log("read etag", staleTag);\n\n  const patch = (tag, body) => fetch(`${base}/orders/o_4471`, {\n    method: "PATCH",\n    headers: { "content-type": "application/json", ...(tag ? { "if-match": tag } : {}) },\n    body: JSON.stringify(body),\n  });\n\n  const first = await patch(staleTag, { status: "shipped" });\n  console.log("first write", first.status, "new etag", first.headers.get("etag"));\n\n  const second = await patch(staleTag, { status: "refunded" });   // the same stale tag\n  const body = await second.json();\n  console.log("second write", second.status, "current status", body.current.status);\n\n  const noPrecondition = await patch(null, { status: "refunded" });\n  console.log("no precondition", noPrecondition.status);\n\n  console.log("hash of the body is not the tag:", createHash("sha1").update("x").digest("hex").slice(0, 6) !== staleTag);\n  server.close();\n});',
  },
  {
   'name': 'Long-running work: 202, a job resource, and a place to poll',
   'body': 'A request that takes forty seconds will be cut off somewhere: a proxy, a load balancer, a phone on a train, or the user\'s patience. Accept the work, answer 202 Accepted with a Location header pointing at a job resource, and let the client poll that or receive a webhook. The job row is the contract: an id, a status, the result or the error, and a timestamp for each transition, so a client can tell queued from running from failed and a support engineer can tell when it stopped. Polling needs a Retry-After so the client does not hammer you, and an idempotency key on the submit so a retried submit does not start a second job. The worker must be able to resume, because the process that accepted the job is not necessarily the process that finishes it, and a job that was running when the pod died has to be picked up or marked failed rather than left running forever. The mistake it prevents is the synchronous endpoint that times out after doing the work, so the client retries and the work happens twice. The listing has the submit, the job resource and the poll.',
   'code': 'import express from "express";\nimport { randomUUID } from "node:crypto";\n\nconst app = express();\napp.use(express.json());\n\nconst jobs = new Map();       // jobId -> { id, status, result, error, created_at, updated_at }\n\napp.post("/reports", (req, res) => {\n  const id = randomUUID();\n  const job = { id, status: "queued", result: null, error: null,\n    created_at: new Date().toISOString(), updated_at: new Date().toISOString() };\n  jobs.set(id, job);\n\n  // the worker: in a real service this is a queue and another process\n  setTimeout(() => {\n    Object.assign(job, { status: "running", updated_at: new Date().toISOString() });\n    setTimeout(() => {\n      Object.assign(job, { status: "done", result: { rows: 4210 },\n        updated_at: new Date().toISOString() });\n    }, 80);\n  }, 20);\n\n  return res.status(202).location(`/jobs/${id}`).json({ id, status: job.status });\n});\n\napp.get("/jobs/:id", (req, res) => {\n  const job = jobs.get(req.params.id);\n  if (!job) return res.status(404).json({ error: "not found" });\n  if (job.status !== "done") res.set("Retry-After", "1");   // poll again in a second\n  return res.json(job);\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const submit = await fetch(`${base}/reports`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ from: "2026-12-01" }) });\n  const location = submit.headers.get("location");\n  console.log("submit", submit.status, location);\n\n  for (let attempt = 0; attempt < 6; attempt += 1) {\n    const poll = await fetch(`${base}${location}`);\n    const job = await poll.json();\n    console.log("poll", poll.status, job.status, poll.headers.get("retry-after") ?? "", job.result ?? "");\n    if (job.status === "done") break;\n    await new Promise((resolve) => setTimeout(resolve, 40));\n  }\n  server.close();\n});',
  },
  {
   'name': 'Webhooks: the request you send to a customer',
   'body': 'A webhook is an HTTP request you make to a URL a customer registered, so they hear about an event without polling. It has every problem of an outbound call and one more: the receiver is not yours. Expect a slow endpoint, a 500, a URL that no longer exists and a receiver that processes the same event twice. So retry with exponential backoff and jitter, keep a delivery log with the response and the attempt count, and disable an endpoint after sustained failure with a notification to the customer, or you will send to a dead URL forever. Sign every payload with an HMAC over the raw body and a timestamp, so the receiver can verify it came from you and that it is not a replay; a signature over a parsed body is useless, because re-serialising changes the bytes. Send the event id in a header so the receiver can deduplicate, and document that delivery is at least once, because it is. The mistake it prevents is the integration that silently stopped receiving events three weeks ago, and the forged webhook that credits an order nobody paid for. The listing signs, delivers and retries.',
   'code': 'import express from "express";\nimport { createHmac, randomUUID, timingSafeEqual } from "node:crypto";\n\nconst SECRET = "whsec_example";\nconst app = express();\napp.use(express.json());\n\nconst deliveries = [];\n\nfunction sign(rawBody, timestamp) {\n  // sign the exact bytes you send, with the timestamp, so a replay is detectable\n  return createHmac("sha256", SECRET).update(`${timestamp}.${rawBody}`).digest("hex");\n}\n\nasync function deliver(url, event, attempt = 1) {\n  const rawBody = JSON.stringify(event);\n  const timestamp = Math.floor(Date.now() / 1000);\n  const signature = sign(rawBody, timestamp);\n\n  try {\n    const res = await fetch(url, {\n      method: "POST",\n      headers: {\n        "content-type": "application/json",\n        "x-event-id": event.id,\n        "x-timestamp": String(timestamp),\n        "x-signature": `t=${timestamp},v1=${signature}`,\n      },\n      body: rawBody,\n      signal: AbortSignal.timeout(2000),\n    });\n    deliveries.push({ id: event.id, attempt, status: res.status });\n    if (!res.ok && attempt < 3) return deliver(url, event, attempt + 1);\n    return res.status;\n  } catch (error) {\n    deliveries.push({ id: event.id, attempt, status: error.name });\n    if (attempt < 3) return deliver(url, event, attempt + 1);\n    return error.name;\n  }\n}\n\n// the receiver\'s half: verify before trusting, and deduplicate by event id\nconst seen = new Set();\nfunction verify(rawBody, header) {\n  const parts = Object.fromEntries(header.split(",").map((part) => part.split("=")));\n  const expected = sign(rawBody, parts.t);\n  const same = expected.length === parts.v1.length\n    && timingSafeEqual(Buffer.from(expected), Buffer.from(parts.v1));\n  if (!same) return "bad signature";\n  if (Math.abs(Date.now() / 1000 - Number(parts.t)) > 300) return "stale timestamp";\n  return "ok";\n}\n\nconst receiver = express();\nreceiver.use(express.text({ type: "*/*" }));\nreceiver.post("/hook", (req, res) => {\n  const verdict = verify(req.body, req.get("x-signature") ?? "t=0,v1=");\n  if (verdict !== "ok") return res.status(401).json({ error: verdict });\n  if (seen.has(req.get("x-event-id"))) return res.status(200).json({ duplicate: true });\n  seen.add(req.get("x-event-id"));\n  return res.status(200).json({ received: true });\n});\n\nconst hookServer = receiver.listen(0, async () => {\n  const hookUrl = `http://127.0.0.1:${hookServer.address().port}/hook`;\n  const event = { id: randomUUID(), type: "order.paid", data: { order_id: "o_4471" } };\n  console.log("delivery", await deliver(hookUrl, event));\n  console.log("retry of the same event", await deliver(hookUrl, event));\n  console.log("log", JSON.stringify(deliveries));\n  console.log("a forged body is refused:", verify("{}", "t=1,v1=deadbeef") !== "ok");\n  hookServer.close();\n});',
  },
  {
   'name': 'Uploads: stream it, cap it, or get out of the way',
   'body': 'A multipart upload arrives as a stream and should be treated as one: cap the size, check the declared type, and stream it to storage instead of buffering it in memory. For anything large, do not proxy the bytes at all: issue a presigned URL so the client writes straight to object storage, then confirm the object exists and its size and type before you record it, because a presigned URL is a capability and the client can upload something else. Never build a path from the uploaded filename: it can contain ../, a null byte or a name that collides, so generate your own key and keep the original name as metadata. Check the content type from the bytes if the type matters, since the header is whatever the client says. And on the read side, serve with Content-Disposition: attachment and a content type you chose, or an uploaded HTML file becomes stored cross-site scripting on your domain. The mistake it prevents is the upload endpoint that fills the heap and takes the process down, and the file that executes in a customer\'s browser because it was served from your origin with its own type. The listing has the cap, the key and the confirmation.',
   'code': 'import express from "express";\nimport { randomUUID } from "node:crypto";\nimport { createWriteStream } from "node:fs";\nimport { rm, stat } from "node:fs/promises";\nimport { tmpdir } from "node:os";\nimport { join } from "node:path";\nimport { pipeline } from "node:stream/promises";\n\nconst MAX_BYTES = 2 * 1024 * 1024;\nconst ALLOWED = new Set(["image/png", "image/jpeg", "application/pdf"]);\n\nconst app = express();\n\napp.post("/uploads", async (req, res) => {\n  if (!ALLOWED.has(req.get("content-type") ?? "")) {\n    return res.status(415).json({ error: "unsupported content type" });\n  }\n\n  // never build a path from the client\'s filename: the server names the object\n  const key = `${randomUUID()}`;\n  const target = join(tmpdir(), `${key}.bin`);\n  let bytes = 0;\n\n  try {\n    await pipeline(\n      req,\n      async function* limit(source) {\n        for await (const chunk of source) {\n          bytes += chunk.length;\n          if (bytes > MAX_BYTES) throw Object.assign(new Error("too large"), { status: 413 });\n          yield chunk;\n        }\n      },\n      createWriteStream(target),\n    );\n  } catch (error) {\n    await rm(target, { force: true });\n    return res.status(error.status ?? 500).json({ error: error.message });\n  }\n\n  const info = await stat(target);\n  return res.status(201).json({ key, bytes: info.size, content_type: req.get("content-type") });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const small = await fetch(`${base}/uploads`, { method: "POST",\n    headers: { "content-type": "image/png" }, body: Buffer.alloc(1024, 1) });\n  console.log("small:", small.status, JSON.stringify(await small.json()).slice(0, 60));\n\n  const big = await fetch(`${base}/uploads`, { method: "POST",\n    headers: { "content-type": "image/png" }, body: Buffer.alloc(MAX_BYTES + 1, 1) });\n  console.log("too big:", big.status, (await big.json()).error);\n\n  const wrongType = await fetch(`${base}/uploads`, { method: "POST",\n    headers: { "content-type": "text/html" }, body: "<script>alert(1)</script>" });\n  console.log("html refused:", wrongType.status);\n  server.close();\n});',
  },
  {
   'name': 'Bulk operations: pick the failure model first',
   'body': 'A client with five hundred rows wants one call, not five hundred. Accept an array, cap the batch size, and decide before writing code whether the batch is all-or-nothing in one transaction or per-item with a result for each. A bulk import usually wants partial success, but then it has to return the index of every failure with the reason, or the client cannot retry intelligently and will resend the whole batch. An all-or-nothing batch is simpler to reason about and needs the whole thing to fit one transaction, which fails on a batch large enough to hold locks for a minute. Say which one you chose in the response: 201 when every item succeeded, 207 Multi-Status when some did, and a body that maps each index to ok or error. Make the call idempotent with a key on the batch, because a client that times out will retry it, and cap the array length so one request cannot hold a worker for a minute. The mistake it prevents is the partial import where the client cannot tell which rows landed, so it retries everything and duplicates the ones that did. The listing returns a result per item.',
   'code': 'import express from "express";\n\nconst app = express();\napp.use(express.json({ limit: "1mb" }));\n\nconst MAX_BATCH = 100;\nconst skus = new Set(["tea", "mug"]);\n\napp.post("/stock/bulk", (req, res) => {\n  const items = req.body?.items;\n  if (!Array.isArray(items)) return res.status(422).json({ error: "items must be an array" });\n  if (items.length > MAX_BATCH) {\n    return res.status(413).json({ error: `at most ${MAX_BATCH} items per batch`, got: items.length });\n  }\n\n  // partial success: every index gets its own outcome, and the batch never half-fails silently\n  const results = items.map((item, index) => {\n    if (typeof item?.qty !== "number" || item.qty < 1) {\n      return { index, status: 422, error: "qty must be a positive number" };\n    }\n    if (!skus.has(item.sku)) {\n      return { index, status: 422, error: `unknown sku ${item.sku}` };\n    }\n    return { index, status: 200, sku: item.sku, qty: item.qty };\n  });\n\n  const failed = results.filter((row) => row.status !== 200).length;\n  const status = failed === 0 ? 201 : failed === items.length ? 422 : 207;\n  return res.status(status).json({ accepted: items.length - failed, failed, results });\n});\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const post = (items) => fetch(`${base}/stock/bulk`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ items }) });\n\n  const mixed = await post([{ sku: "tea", qty: 2 }, { sku: "nope", qty: 1 }, { sku: "mug", qty: 0 }]);\n  console.log("mixed:", mixed.status, JSON.stringify(await mixed.json()));\n\n  const all = await post([{ sku: "tea", qty: 1 }]);\n  console.log("all good:", all.status);\n\n  const tooMany = await post(Array.from({ length: 101 }, () => ({ sku: "tea", qty: 1 })));\n  console.log("too many:", tooMany.status);\n  server.close();\n});',
  },
  {
   'name': 'GraphQL, gRPC or REST: what each one is for',
   'body': 'REST is a resource model over HTTP and it inherits the cache, the status codes, the proxies and the logs every tool already understands, which is why it is the default and the safest choice for a public API. GraphQL lets a client ask for exactly the fields it needs across several resources in one request; that is worth the cost when many clients want different shapes and the alternative is five round trips, and the cost is that per-query rate limiting, HTTP caching and N+1 detection all stop working by default, so you add a query cost limit, a dataloader and a persisted-query allowlist. gRPC is a typed contract over HTTP/2 with streaming, binary payloads and generated clients, which is right for service-to-service calls inside your own network and awkward in a browser. The honest answer in an interview is not which is better but which constraint decides: public consumers and cacheability point at REST, many client shapes at GraphQL, internal high-volume and streaming at gRPC. The mistake it prevents is adopting GraphQL for a public API and discovering that a single query can ask for ten thousand rows and that your CDN caches nothing. The listing shows the same read in each style.',
   'code': 'import express from "express";\nimport { buildSchema, graphql } from "graphql";\n\n// 1. REST: one resource, cacheable, obvious status codes\nconst rest = express();\nrest.get("/orders/42", (req, res) => res.json({ id: "42", total: 4990, status: "paid" }));\n\n// 2. GraphQL: the client names the fields, the server answers one document\nconst schema = buildSchema(`\n  type Order { id: ID!, total: Int!, status: String! }\n  type Query { order(id: ID!): Order }\n`);\nconst root = { order: ({ id }) => (id === "42" ? { id, total: 4990, status: "paid" } : null) };\n\nconst gql = express();\ngql.use(express.json());\ngql.post("/graphql", async (req, res) => {\n  const result = await graphql({ schema, source: req.body.query, rootValue: root });\n  res.json(result);\n});\n\n// 3. gRPC: the contract is a .proto, the payload is binary, the client is generated\nconst PROTO = `syntax = "proto3";\nservice Orders { rpc GetOrder (OrderRequest) returns (OrderReply); }\nmessage OrderRequest { string id = 1; }\nmessage OrderReply { string id = 1; int64 total = 2; string status = 3; }`;\n\nconst restServer = rest.listen(0, async () => {\n  const gqlServer = gql.listen(0, async () => {\n    const restBase = `http://127.0.0.1:${restServer.address().port}`;\n    const gqlBase = `http://127.0.0.1:${gqlServer.address().port}`;\n\n    const plain = await (await fetch(`${restBase}/orders/42`)).json();\n    const asked = await (await fetch(`${gqlBase}/graphql`, {\n      method: "POST",\n      headers: { "content-type": "application/json" },\n      body: JSON.stringify({ query: "{ order(id: \\"42\\") { id total } }" }),\n    })).json();\n\n    console.log("rest fields:", Object.keys(plain).join(","));\n    console.log("graphql fields:", Object.keys(asked.data.order).join(","));\n    console.log("proto lines:", PROTO.split("\\n").length, "| rpc:", PROTO.includes("rpc GetOrder"));\n    gqlServer.close();\n    restServer.close();\n  });\n});',
  },
  {
   'name': 'Keeping the contract true: spec, generated types, contract tests',
   'body': 'An OpenAPI file that is linted, generated from and tested against is the only documentation that cannot drift, because something fails when it does. Write the spec for each endpoint, generate the typed client and the request types from it, and run the tests against the spec, so a response that stops matching is a red build rather than a partner\'s incident. The spec is also the input for the gateway, the mock server, the SDK and the docs page, which is why writing it once pays for itself. Contract tests cover the half a schema cannot: a field that is present but empty, a status code the spec forgot, a pagination envelope that changed shape. Keep them at the boundary, a real request against a running server, and run them in CI against the branch, not only against a mock, because the mock is your spec and the point is to compare the spec with the code. Version the spec with the API and publish it at a stable URL. The mistake it prevents is the client generated from a spec that was accurate last quarter, and the partner integration that broke on a field nobody knew was in the contract. The listing has the spec, a test that checks a real response against it, and the failure it catches.',
   'code': 'import express from "express";\n\nconst app = express();\n\nconst SPEC = {\n  openapi: "3.1.0",\n  paths: {\n    "/orders/{id}": {\n      get: {\n        responses: {\n          200: {\n            content: {\n              "application/json": {\n                schema: {\n                  type: "object",\n                  required: ["id", "total", "currency"],\n                  properties: {\n                    id: { type: "string" },\n                    total: { type: "integer" },\n                    currency: { type: "string" },\n                  },\n                },\n              },\n            },\n          },\n          404: { description: "not found" },\n        },\n      },\n    },\n  },\n};\n\nconst ORDERS = new Map([["42", { id: "42", total: 4990, currency: "INR" }]]);\napp.get("/orders/:id", (req, res) => {\n  const order = ORDERS.get(req.params.id);\n  if (!order) return res.status(404).json({ error: "not found" });\n  return res.json(order);\n});\n\n// the check the build runs: a real response against the schema the clients were generated from\nfunction checkAgainstSpec(body, schema) {\n  const problems = [];\n  for (const field of schema.required) {\n    if (!(field in body)) problems.push(`missing ${field}`);\n  }\n  for (const [field, rule] of Object.entries(schema.properties)) {\n    if (!(field in body)) continue;\n    const value = body[field];\n    if (rule.type === "integer" && !Number.isInteger(value)) problems.push(`${field} is not an integer`);\n    if (rule.type === "string" && typeof value !== "string") problems.push(`${field} is not a string`);\n  }\n  return problems;\n}\n\nconst server = app.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n  const schema = SPEC.paths["/orders/{id}"].get.responses[200].content["application/json"].schema;\n\n  const ok = await (await fetch(`${base}/orders/42`)).json();\n  console.log("spec match:", checkAgainstSpec(ok, schema));\n\n  // the regression a contract test exists for: a field quietly removed\n  const drifted = { id: "42", total: "4990" };\n  console.log("after a bad refactor:", checkAgainstSpec(drifted, schema));\n  console.log("404 is in the spec:", "404" in SPEC.paths["/orders/{id}"].get.responses);\n  server.close();\n});',
  },
 ],
 'worked': [
  {
   'title': 'The checkout endpoint that charged twice',
   'problem': 'A mobile client posts to /v1/charges. On a flaky connection the SDK retries automatically after a timeout. Support finds 30 customers with two charges on the same card, minutes apart, and the ledger cannot tell which one to refund.',
   'steps': [
    {
     'text': 'Reproduce it with curl and a proxy that drops the response: the charge is created, the client sees a timeout, and the retry creates a second charge.',
     'code': '# first attempt: server charges, response never arrives\ncurl -sS -X POST https://api.example.com/v1/charges \\\n  -H \'authorization: Bearer $TOKEN\' -H \'content-type: application/json\' \\\n  -d \'{"amount": 49900, "currency": "INR", "source": "tok_visa"}\'\n\n# client retries the same body, no key: a second charge\n# -> {"id":"ch_2","amount":49900,"status":"captured"}',
     'lang': 'bash',
    },
    {
     'text': 'Add the idempotency key to the contract and require it, so a client that forgets gets a 400 rather than a double charge.',
     'code': '# POST /v1/charges\n# Idempotency-Key: 8f14e45f-ceea-467a-9a3a-0f6d8f0a1b2c\nif (!req.get("Idempotency-Key")) {\n  return res.status(400).json({ code: "idempotency_key_required" });\n}',
     'lang': 'js',
    },
    {
     'text': 'Store the key with a unique index per account, claim it with an insert that can lose, and replay the stored response on a retry.',
     'code': 'CREATE UNIQUE INDEX charges_idem_key ON idempotency (account_id, key);\n\n-- the claim: exactly one caller gets a row back\nINSERT INTO idempotency (account_id, key, status) VALUES ($1, $2, \'running\')\nON CONFLICT (account_id, key) DO NOTHING\nRETURNING id;',
     'lang': 'sql',
    },
    {
     'text': 'Prove it: fire the same key five times in parallel and count the charges.',
     'code': 'seq 5 | xargs -P5 -I{} curl -sS -o /dev/null -w "%{http_code}\\n" \\\n  -X POST https://api.example.com/v1/charges \\\n  -H \'authorization: Bearer $TOKEN\' -H \'content-type: application/json\' \\\n  -H \'idempotency-key: fixed-key-123\' -d \'{"amount":49900,"currency":"INR","source":"tok_visa"}\'\n# 201 once, 409 three times while running, 200 once after it completed\n# charges created: 1',
     'lang': 'bash',
    },
   ],
   'final': 'A retry is now a read of the first result. The unique index is the guarantee, the stored body is the convenience, and the 409 tells an honest client to wait rather than guess.',
  },
  {
   'title': 'The list endpoint that got slower every month',
   'problem': 'GET /v1/events returns a page of 20 with a total count. At launch it took 40ms. Eight months later page one takes 300ms and page 900 takes 11 seconds, and the count query alone takes longer than the page.',
   'steps': [
    {
     'text': 'Measure the two halves separately, because the count is usually the hidden cost.',
     'code': 'EXPLAIN (ANALYZE, BUFFERS)\nSELECT count(*) FROM events WHERE account_id = 42;\n-- Aggregate (actual time=2410.5..2410.5 rows=1)\n--   -> Index Scan (rows=1,284,003)   cost grows with the account, not the page',
     'lang': 'sql',
    },
    {
     'text': 'Confirm the offset cost: the database produces 18,020 rows to return 20.',
     'code': 'EXPLAIN (ANALYZE) SELECT id, name, created_at FROM events\nWHERE account_id = 42 ORDER BY created_at DESC LIMIT 20 OFFSET 18000;\n-- rows=18020 actual, 18000 discarded by the limit',
     'lang': 'sql',
    },
    {
     'text': 'Switch to keyset pagination with a composite index that matches the sort.',
     'code': 'CREATE INDEX CONCURRENTLY events_account_created_id_idx\n  ON events (account_id, created_at DESC, id DESC);\n\nSELECT id, name, created_at FROM events\nWHERE account_id = 42 AND (created_at, id) < ($1, $2)\nORDER BY created_at DESC, id DESC LIMIT 21;   -- 21 to know if there is a next page',
     'lang': 'sql',
    },
    {
     'text': 'Replace the exact total with a cheap approximation, and say so in the field name so nobody assumes it is exact.',
     'code': 'res.json({\n  data: page,\n  next_cursor: hasMore ? encodeCursor(last) : null,\n  has_more: hasMore,\n  approx_total: await estimateRows("events", { account_id: 42 }),  // from planner statistics\n});',
     'lang': 'js',
    },
    {
     'text': 'Measure every depth again, and keep the numbers in the pull request.',
     'code': '# before: page 1 300ms, page 900 11.2s, count 2.4s\n# after:  page 1 12ms,  page 900 13ms,   count 9ms (estimate)\n#         constant cost because the index walk starts at the cursor',
     'lang': 'bash',
    },
   ],
   'final': 'A page whose cost no longer depends on how deep the client is, an index that supports the sort, and a total that is honest about being an estimate.',
  },
  {
   'title': 'The field rename that broke forty clients',
   'problem': 'A team renames customer_name to customer in /v1/orders, updates their own web app in the same deploy, and finds out three days later that a partner integration and two internal services were reading the old field. Their retries filled the error budget.',
   'steps': [
    {
     'text': 'Write down what counts as breaking before touching the endpoint. A rename is a remove plus an add, so it is breaking.',
     'code': '# safe: adding "customer", keeping "customer_name"\n# breaking: removing "customer_name" in the same release\n# breaking: "total" 499.00 (number) -> "499.00" (string)',
     'lang': 'bash',
    },
    {
     'text': 'Add the new field alongside the old one, populate both, and announce the deprecation in headers and in the changelog.',
     'code': 'res.json(Object.assign({}, order, { customer: order.customer_name }));   // both fields, for now\n\nres.set("Deprecation", "true");\nres.set("Sunset", "Wed, 31 Mar 2027 23:59:59 GMT");\nres.set("Link", \'<https://docs.example.com/migrate/customer>; rel="deprecation"\');',
     'lang': 'js',
    },
    {
     'text': 'Find out who still reads the old field by logging usage per client, rather than asking around.',
     'code': 'SELECT client_id, count(*) AS calls, max(seen_at) AS last_seen\nFROM api_field_usage\nWHERE field = \'customer_name\' AND seen_at > now() - interval \'30 days\'\nGROUP BY 1 ORDER BY 3 DESC;',
     'lang': 'sql',
    },
    {
     'text': 'Remove the field only when the usage table is empty for a full billing cycle, and keep the old version routable meanwhile.',
     'code': '-- the gate before deletion: zero callers, 30 days, all clients\nSELECT count(*) FROM api_field_usage\nWHERE field = \'customer_name\' AND seen_at > now() - interval \'30 days\';\n-- 0 -> safe to delete in the next major version',
     'lang': 'sql',
    },
   ],
   'final': 'A rename done in two releases with evidence of who still used the old name, instead of a rename discovered by a partner at 2am.',
  },
  {
   'title': 'The 500 that should have been a 422',
   'problem': 'A validation failure returns 500 with a stack trace. The mobile client treats 5xx as retryable, so a form with a bad phone number is retried five times, five alerts fire, and the on-call engineer spends an hour on a bug that is one line of validation.',
   'steps': [
    {
     'text': 'Reproduce with a request that fails a business rule, and read what comes back.',
     'code': 'curl -sS -i -X POST https://api.example.com/v1/orders \\\n  -H \'authorization: Bearer $TOKEN\' -H \'content-type: application/json\' \\\n  -d \'{"items": [], "phone": "123"}\'\n# HTTP/1.1 500 Internal Server Error\n# {"error":"Error: items must not be empty\\n    at createOrder (/app/src/orders.js:44:11)"}',
     'lang': 'bash',
    },
    {
     'text': 'Classify every failure the endpoint can produce, and give each one a code and a status.',
     'code': '// 400 malformed body        (cannot parse, wrong content type)\n// 401 no or expired token\n// 403 valid token, wrong scope\n// 404 order does not exist\n// 409 duplicate idempotency key, or state conflict\n// 422 parses, fails a rule  (empty items, phone too short)\n// 429 rate limited\n// 500 your bug, with a request id and no internals',
     'lang': 'bash',
    },
    {
     'text': 'Move the rule into a schema so the message names the field, and let one handler map it to 422.',
     'code': 'const OrderBody = z.object({\n  items: z.array(z.object({ sku: z.string(), qty: z.number().int().positive() })).min(1),\n  phone: z.string().regex(/^[6-9]\\d{9}$/, "must be a 10 digit Indian mobile number"),\n});\n\nconst parsed = OrderBody.safeParse(req.body);\nif (!parsed.success) {\n  return problem(res, 422, "validation_failed", "One or more fields are invalid",\n    { errors: parsed.error.issues.map(i => ({ field: i.path.join("."), message: i.message })) });\n}',
     'lang': 'js',
    },
    {
     'text': 'Check the client behaviour, which is the part that actually stops the retry storm.',
     'code': '// before: 5 retries on any 5xx, 5 alerts per bad form\n// after:  0 retries on 4xx, one 422 the form can render under the field',
     'lang': 'bash',
    },
   ],
   'final': 'A validation error that is a 422 with a field path, no stack trace on the wire, and a client that stops retrying something that will never succeed.',
  },
 ],
 'mistakes': [
  {
   'title': 'Returning 200 with a success flag',
   'wrong': 'res.json({ success: false, error: "not found" });   // HTTP 200',
   'right': 'res.status(404).json({ code: "order_not_found" });',
   'why': 'Every HTTP client, retry library, proxy, CDN and dashboard reads the status code, and a 200 that means failure tells all of them the request worked. You find it as a dashboard showing 100 percent success while support tickets climb, and as clients that retry nothing or retry everything because they cannot tell failures apart. Put the outcome in the status line, keep a machine-readable code in the body for the detail, and let the client branch on the code.',
  },
  {
   'title': 'A POST with no idempotency key',
   'wrong': 'app.post("/charges", async (req, res) => { res.json(await gateway.charge(req.body)); });',
   'right': 'require an Idempotency-Key, store it under a unique index, and replay the stored response',
   'why': 'Any client that retries after a timeout, and every SDK does, will create a second charge or a second order when the first response is lost. You find it as duplicate rows minutes apart with identical amounts, or as a support ticket that says "I was charged twice" and a log that shows two successful requests. The unique index is what makes the fix real, because application-level checks race under concurrency.',
  },
  {
   'title': 'An unbounded list with offset pagination',
   'wrong': 'app.get("/events", async (req, res) => res.json(await db.any("SELECT * FROM events")));',
   'right': 'a limit with a server-side maximum, a cursor for depth, and an envelope that can grow',
   'why': 'One client asking for everything, or scrolling to page 900, turns into a query that reads millions of rows and a response that is megabytes, and it will happen on the day the table is largest. You find it as p99 latency on one route, memory spikes on the API pods, and a client timing out while the database keeps working. Cap the limit, paginate by cursor, and return a next_cursor instead of a total nobody needs.',
  },
  {
   'title': 'Taking the user id from the request body',
   'wrong': 'const order = await orders.byId(req.body.orderId);   // any order, any caller',
   'right': 'WHERE id = $1 AND account_id = $2, with the account taken from the verified token',
   'why': 'This is an insecure direct object reference: the caller changes an id and reads someone else\'s data, and no amount of frontend hiding helps because the attacker calls the API directly. You find it in a pen test report, or in an access log showing sequential ids from one token. Take identity from the credential, put the ownership condition in the query, and return 404 rather than 403 so you do not confirm that the row exists.',
  },
  {
   'title': 'Shipping a breaking change inside the existing version',
   'wrong': '// v1 now returns "total" as a string, and "customer_name" is gone',
   'right': 'add the new field, keep the old one, deprecate with headers, remove it in /v2',
   'why': 'A client you cannot redeploy, a mobile app on a phone, or a partner\'s cron job will break at a time you do not control, and the failure will look like your outage. You find it as a spike in 400s from one client id, or a partner email. Additive changes only within a version, a new major version for anything else, and a usage log per client so removal is a decision backed by numbers.',
  },
  {
   'title': 'Answering the preflight with a 404',
   'wrong': 'app.get("/v1/orders", listOrders);\n// no OPTIONS route, so the browser\'s preflight gets a 404\n// and the real POST never leaves the browser',
   'right': 'app.use(cors({ origin: ["https://app.example.com"], credentials: true }));\napp.get("/v1/orders", listOrders);',
   'why': 'A JSON POST with an Authorization header is not a simple request, so the browser sends OPTIONS first and only sends the real request when the preflight is answered with the right Allow-Origin, Allow-Methods and Allow-Headers. A 404 on OPTIONS is reported as a CORS error, which sends people looking at the response headers of a request that never happened. Answer the preflight in one middleware, before the routes.',
  },
  {
   'title': 'Letting a validation error become a 500',
   'wrong': 'app.post("/v1/orders", async (req, res) => {\n  const total = req.body.items.reduce((s, i) => s + i.qty * i.price, 0);   // TypeError when items is missing\n  res.status(201).json(await save(total));\n});',
   'right': 'const parsed = CreateOrder.safeParse(req.body);\nif (!parsed.success) return res.status(422).json({ code: "validation_failed", errors: parsed.error.issues });\nconst total = parsed.data.items.reduce((s, i) => s + i.qty * i.price, 0);',
   'why': 'An unvalidated body throws inside the handler, the error middleware turns it into a 500, and the client reads a 500 as your bug and retries it. A 422 tells the client the request was wrong, names the field, and stops the retry loop. It also keeps the 500 graph honest, so a spike means something real.',
  },
  {
   'title': 'Retrying a POST that was never idempotent',
   'wrong': 'for (let attempt = 0; attempt < 3; attempt++) {\n  try { return await post("/v1/charges", body); } catch (e) { await sleep(2 ** attempt * 100); }\n}',
   'right': 'const key = crypto.randomUUID();\nreturn await post("/v1/charges", body, { "Idempotency-Key": key });   // the server dedupes',
   'why': 'The retry exists because the response was lost, which is exactly the case where the server may already have done the work. Without a key the second attempt creates a second charge, and the customer sees two debits. Retry only GET, PUT and DELETE by default, and give a POST an idempotency key before you let a client retry it.',
  },
 ],
 'interview': [
  {
   'q': 'What makes an API RESTful, in one answer?',
   'a': 'Resources named by URLs, standard methods that carry the verb, a status code that states the outcome, and stateless requests so any server can answer any call. The test I use is whether a client can cache, retry and page through it using rules that already exist in HTTP, without reading my documentation for special cases.',
  },
  {
   'q': 'Which methods are idempotent, and why does it matter?',
   'a': 'GET, PUT, DELETE, HEAD and OPTIONS are idempotent: repeating them leaves the same state. POST and PATCH are not, in general. It matters because retries are unavoidable, so a client or proxy may safely retry the idempotent ones, and a POST that moves money needs an idempotency key to become safe.',
  },
  {
   'q': 'What status code for a body that parses but fails a business rule?',
   'a': '422, with a machine-readable code and the field that failed. 400 is for a request that cannot be understood at all, 409 for a conflict with current state such as a duplicate, and 500 only for my own bug. The distinction is not pedantry: clients retry 5xx and do not retry 4xx, so a misclassified error becomes a retry storm.',
  },
  {
   'q': 'How do you make a POST safe to retry?',
   'a': 'An idempotency key from the client, stored per account under a unique index with the response, written before the side effect. A retry with the same key gets the stored response, or a 409 while the first attempt is still running. The unique index is the guarantee; an application-level check races.',
  },
  {
   'q': 'Offset or cursor pagination?',
   'a': 'Cursor for anything that grows. Offset makes the database produce and discard every skipped row, so page 900 costs far more than page 1, and an insert mid-scroll shifts the pages. A cursor on the indexed sort key is constant cost and stable. The trade is no jumping to page 37, which most clients do not need.',
  },
  {
   'q': 'How do you version an API without breaking clients?',
   'a': 'Only additive changes inside a version: new fields, new optional parameters, new endpoints. Anything that removes or changes the meaning of an existing field goes in a new major version in the path. Then I deprecate with Sunset and Deprecation headers, log usage per client, and remove the old version when that log is empty, not on a date I guessed.',
  },
  {
   'q': 'API key or OAuth?',
   'a': 'An API key for a server-to-server call with coarse permissions, because it is simple and revocable. OAuth client credentials when a partner needs scoped tokens with short lifetimes, and authorisation code when a user grants access to their own data. In both cases I store only a hash of the secret, and identity comes from the credential, never from the body.',
  },
  {
   'q': 'What does a 401 mean versus a 403, and why return 404 sometimes?',
   'a': '401 means no valid credentials: missing, malformed or expired. 403 means the caller is authenticated and still not allowed. For another user\'s resource I return 404, because a 403 confirms the row exists, which is information the caller has not earned.',
  },
  {
   'q': 'Walk me through a request that is slow and only slow for one customer.',
   'a': 'I look at the route, then the query plan for that customer\'s data, then the response size. The usual causes are a list with no limit, an offset deep in the pages, an exact count over a large filtered set, or an N+1 where the ORM loads a relation per row. I would measure with the same parameters the client uses rather than a query I typed by hand.',
  },
  {
   'q': 'How do you handle a partner who calls you in a tight loop after a failure?',
   'a': 'Rate limit per credential, return 429 with Retry-After, and make the failure they are retrying non-retryable if it is a 4xx. Then look at what they are retrying: usually a 5xx that should have been a 422, or a timeout with no idempotency key so their SDK retries a create. The fix is in the contract, not only in the limiter.',
  },
  {
   'q': 'What is a CORS preflight, and when is it sent?',
   'a': 'An OPTIONS request the browser sends before a request it considers non-simple: a method other than GET, HEAD or POST, a content type other than the three form types, or a custom header such as Authorization. The server answers with the origin, methods and headers it allows, and the browser only then sends the real request. A 404 or a missing header on the preflight shows up as a CORS error, so the fix is usually a middleware before the routes, not a change to the endpoint.',
  },
  {
   'q': 'How do you stop two clients overwriting each other\'s edits?',
   'a': 'Optimistic concurrency: the read returns an ETag or a version, the write sends If-Match or the version in the body, and the update runs with WHERE version = $1. If no row matches, answer 412 and let the client re-read and merge. It costs one column and no locks, and it fails loudly instead of losing an edit. Use SELECT FOR UPDATE only when the transaction must hold the row for its whole length.',
  },
  {
   'q': 'An export takes forty seconds. How do you design the endpoint?',
   'a': 'Return 202 Accepted with a Location header for a job resource, run the work on a worker, and let the client poll the job or receive a webhook. The job row carries status, result, error and timestamps, the poll answers Retry-After while it is running, and fetching a finished result is idempotent. A synchronous forty-second request will be cut off by some proxy you do not control.',
  },
  {
   'q': 'How do you deliver a webhook reliably, and how does the receiver trust it?',
   'a': 'Retry with exponential backoff on a non-2xx or a timeout, log every attempt with the response, disable an endpoint after sustained failure, and document at-least-once delivery with no ordering. Sign the raw body with an HMAC over a timestamp and send the event id, so the receiver can verify the signature, reject a stale timestamp, and drop a duplicate id.',
  },
  {
   'q': 'How does a client upload a 2GB file to your API?',
   'a': 'Not through your API process. Issue a presigned URL for object storage, let the client upload directly, then confirm the object exists and record it. If the bytes must pass through you, stream them with a size cap and a timeout, never buffer. Either way the storage key is generated by the server, never built from the uploaded filename.',
  },
  {
   'q': 'Bulk import: all-or-nothing or partial success?',
   'a': 'Decide by what the client can do with a failure. A financial batch usually wants all-or-nothing in one transaction, so a bad row cannot leave half the money moved. An import usually wants partial success with a result per item, 207, and the index of each failure so the client can fix and resend only those. Both need a cap on the batch size and an idempotency key, because a batch is the thing most likely to be retried.',
  },
  {
   'q': 'When would you choose GraphQL or gRPC over REST?',
   'a': 'GraphQL when many clients need different shapes of the same graph and the round trips are the problem, accepting that caching and per-query rate limiting become yours to solve. gRPC for internal service-to-service calls where a typed contract and streaming matter and the browser is not the client. REST stays the default for anything public, cacheable and long-lived, because every proxy, log and client already understands it.',
  },
  {
   'q': 'How do you keep the API and its documentation in sync?',
   'a': 'Make the spec the source: lint it in CI, generate the client and the types from it, and run contract tests that check real responses against it. Then a change that breaks the contract fails the build instead of surprising a partner. Diff the spec in review so a breaking change is visible in the pull request.',
  },
 ],
 'practice': [
  {
   'task': 'Take one endpoint and write its full contract: method, path, auth, request schema, every status code it can return, and the error body shape. Then implement it so the contract is the code.',
   'good': 'A table of status codes with the condition for each, one error helper used by every path, and a test per code. A good answer notices that 409 and 422 are missing from most first drafts.',
  },
  {
   'task': 'Add idempotency to a create endpoint and prove it with five parallel requests carrying the same key.',
   'good': 'One row created, the rest answered from the stored result, and a 409 for the ones that arrived while the first was running. A good answer shows the unique index and explains what happens if the process dies mid-request.',
  },
  {
   'task': 'Convert a list endpoint from offset to cursor pagination, then measure page 1, page 50 and the last page before and after.',
   'good': 'Constant time across depths, the index that supports the sort, and a next_cursor that survives a row being inserted mid-scroll. A good answer also deals with the total count instead of leaving a two second query in the response.',
  },
 ],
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
  'id': '7YcW25PHnAA',
  'title': 'REST API concepts and examples',
  'channel': 'WebConcepts',
  'length': '8:53',
  'views': '5.9M',
  'why': 'Twelve years old and still the clearest run through resources, verbs and status codes with real requests on screen. It predates JSON-everywhere polish, so treat it as the vocabulary lesson rather than a style guide.',
 },
 'Idempotency: the retry that charges twice': {
  'id': 'XAccGbtl3Z8',
  'title': 'Idempotency - What it is and How to Implement it',
  'channel': 'Alex Hyett',
  'length': '8:04',
  'views': '98K',
  'why': 'Eight minutes that go from the double-charge problem to the stored-key implementation, which is the exact order this page teaches it. The higher-viewed alternatives stay at the definition.',
 },
 'Errors as a contract': {
  'id': 'eN4GX5WW87s',
  'title': 'Your REST API Errors Are Wrong. Problem Details Will Fix This',
  'channel': 'Milan Jovanović',
  'length': '16:14',
  'views': '35K',
  'why': 'Takes RFC 9457 problem details from the spec to a working error handler, including the validation shape with a field path. The .NET code is incidental; the body shape and the status mapping are what transfer.',
 },
 'Pagination, filtering and list responses': {
  'id': 'WUICbOOtAic',
  'title': 'Web API Pagination | Offset-based vs Cursor-based',
  'channel': 'Ambient Coder',
  'length': '11:02',
  'views': '59K',
  'why': 'Builds both and measures them, so the cost of OFFSET is a number rather than an assertion. It is the one video here that shows the skipped rows being thrown away.',
 },
 'Auth: keys, tokens and scopes': {
  'id': 'ZV5yTm4pT8g',
  'title': 'OAuth 2 Explained In Simple Terms',
  'channel': 'ByteByteGo',
  'length': '4:32',
  'views': '938K',
  'why': 'Four and a half minutes on the flows and what a token carries, which is the part you need before reading a scope list. It does not cover client credentials in depth, so pair it with the grant-type section of the OAuth spec.',
 },
 'Versioning and deprecation without breaking clients': {
  'id': '42J4KMHUJjE',
  'title': 'REST API - Versioning REST APIs',
  'channel': 'TutorialsPoint',
  'length': '4:22',
  'views': '39K',
  'why': 'Short, and it names the versioning strategies side by side (path, query, header, media type) so you can argue for one. Nothing here covers deprecation headers, which is why this page spends a concept on Sunset and usage logging.',
 },
 'Rate limits, timeouts and retries': {
  'id': 'YXkOdWBwqaA',
  'title': 'Rate Limiter System Design: Token Bucket, Leaky Bucket, Scaling',
  'channel': 'ByteByteGo',
  'length': '7:46',
  'views': '110K',
  'why': 'The algorithms drawn as buckets filling and draining, which is what makes the burst-versus-rate distinction stick. It stops at the algorithm, so the retry and jitter half of the concept is on this page instead.',
 },
 'Caching with ETag and Cache-Control': {
  'id': 'TgZnpp5wJWU',
  'title': 'HTTP Caching with E-Tags -  (Explained by Example)',
  'channel': 'Hussein Nasser',
  'length': '16:47',
  'views': '64K',
  'why': 'He runs a server, changes a file, and shows the 304 with the bytes saved, which is the only way a conditional request becomes obvious. Long, and the first half is the part to watch.',
 },
}

DIAGRAMS = {
 'concept': {
  'Idempotency: the retry that charges twice': {
   'svg': '<svg viewBox="0 0 360 454" role="img" aria-label="Client SDK"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Client SDK</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">generates one key per logical attempt</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a new key on every retry, so the server sees</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">two different requests</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Your API</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">requires the header, rejects a request without it</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the key is optional, so old clients keep</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">double charging</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Idempotency table</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">unique index on (account_id, key), claimed by one</text><text x="16" y="247" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">insert</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a read-then-write check races and both</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">callers proceed</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Payment gateway</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">charges once, returns a charge id</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the charge succeeds and the process dies</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">before the key is marked done</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Stored response</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">replayed to every retry with the same key</text></svg>',
   'caption': 'One key, one charge: where the duplicate is actually stopped.',
   'steps': [
    {
     'box': 'Client SDK',
     'does': 'creates the key once per attempt the user made, and reuses it for every automatic retry',
     'sends': 'POST /v1/charges with Idempotency-Key',
     'breaks': 'the SDK generates a fresh key inside its retry loop, so the server correctly treats each retry as a new charge',
    },
    {
     'box': 'Your API',
     'does': 'refuses a create without the header, so the contract is enforced rather than hoped for',
     'sends': 'the key plus the parsed body',
     'breaks': 'the header is optional for backwards compatibility: the one client that matters never sends it and keeps double charging',
    },
    {
     'box': 'Idempotency table',
     'does': 'claims the key with a single insert that either wins or loses, atomically',
     'sends': 'a row id for the winner, a conflict for the loser',
     'breaks': 'a SELECT then INSERT lets two concurrent requests both pass the check and both charge',
    },
    {
     'box': 'Payment gateway',
     'does': 'performs the side effect exactly once, for the one caller that won the claim',
     'sends': 'a charge id and status',
     'breaks': 'the charge succeeds and the process is killed before the row is updated, so the key stays running forever',
    },
    {
     'box': 'Stored response',
     'does': 'answers every later retry with the original body, and a 409 while the first is still running',
     'sends': 'the same 201 the first caller received',
     'breaks': 'the body is stored after the charge, so a crash leaves a running key with no result and the retry is stuck at 409',
    },
   ],
  },
  'Versioning and deprecation without breaking clients': {
   'svg': '<svg viewBox="0 0 360 454" role="img" aria-label="Partner client"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Partner client</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">pins one version in its config</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: it sends no version at all, so it silently</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">gets the newest shape</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Version router</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">maps /v1 and /v2 to the same handler</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: an unknown version defaults to the newest,</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">so old callers are silently upgraded</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Versioned serialiser</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">shapes the body for that contract</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a new field leaks into both versions and a</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">strict client rejects the response</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Usage log per client</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">records who still reads the old field</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: nobody logs field reads, so removal is a</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">guess</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Sunset and removal</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">headers, a migration doc, then deletion in the next</text><text x="16" y="443" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">major</text></svg>',
   'caption': 'How a rename travels: two versions, one handler, and a deletion gated on evidence.',
   'steps': [
    {
     'box': 'Partner client',
     'does': 'pins the version once in its own config and sends it on every call',
     'sends': 'a path prefix or a version header on each request',
     'breaks': 'the client sends nothing and gets the default version, which changes when you change it',
    },
    {
     'box': 'Version router',
     'does': 'keeps each released version routable and maps it to a handler that is written once',
     'sends': 'the handler plus the version identifier',
     'breaks': 'an unknown or missing version is defaulted to the newest, so an old caller is silently upgraded',
    },
    {
     'box': 'Versioned serialiser',
     'does': 'shapes one internal object into the contract that account expects',
     'sends': 'a response body in the agreed shape',
     'breaks': 'a new field leaks into the old version, and a client that rejects unknown fields starts returning 400s',
    },
    {
     'box': 'Usage log per client',
     'does': 'records which client read which field, so removal is a decision with numbers behind it',
     'sends': 'per-client field usage counts over a window',
     'breaks': 'no field-level logging exists, so the team removes a field because nobody uses that, and finds out otherwise',
    },
    {
     'box': 'Sunset and removal',
     'does': 'announces the date, links the migration doc, and deletes only after the usage log is empty',
     'sends': 'a 410 or a 404 for the retired version, plus a changelog entry',
     'breaks': 'removal happens on the announced date regardless of traffic, and a partner cron job breaks at 2am',
    },
   ],
  },
 },
 'company': {
  'A payments API with forty partner integrations': {
   'svg': '<svg viewBox="0 0 360 454" role="img" aria-label="Partner server"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Partner server</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">calls with a token and an idempotency key</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the partner retries with a fresh key after a</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">timeout</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Edge and rate limiter</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">auth, per-credential limits, request id</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: limits counted per IP, so one partner behind</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">a NAT is throttled as one caller</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Version router</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">maps /v1 and /v2 to the same handler with different</text><text x="16" y="247" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">serialisers</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: v1 quietly gains a v2 field and a strict</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">client breaks on it</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Service and database</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">one transaction per request, ownership in the WHERE</text><text x="16" y="345" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">clause</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a network call inside the transaction holds</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">locks for seconds</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Webhook outbox</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">signed event, retried with backoff, deduped by event</text><text x="16" y="443" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">id</text></svg>',
   'caption': 'The five hops a partner request takes, and the failure each one is famous for.',
   'steps': [
    {
     'box': 'Partner server',
     'does': 'sends one logical request, however many times the network makes it try',
     'sends': 'an access token and an idempotency key',
     'breaks': 'their SDK retries with a new key: the only defence left is to require the header and document it loudly',
    },
    {
     'box': 'Edge and rate limiter',
     'does': 'authenticates, attaches a request id, and enforces a per-credential budget',
     'sends': 'the request plus its identity and id',
     'breaks': 'counting per IP instead of per credential throttles a whole office and lets a distributed client through',
    },
    {
     'box': 'Version router',
     'does': 'pins each account to a contract and serialises the response for that version',
     'sends': 'a response body in the shape that account expects',
     'breaks': 'a field added in v2 leaks into v1 and a client with strict parsing starts returning 400s',
    },
    {
     'box': 'Service and database',
     'does': 'does the work in one transaction, with ownership in the query',
     'sends': 'committed rows',
     'breaks': 'an HTTP call to the gateway inside the transaction pins locks and blocks every write to that row',
    },
    {
     'box': 'Webhook outbox',
     'does': 'delivers the event after the commit, signed, with retries and a dedupe key',
     'sends': 'an event id the partner can dedupe on',
     'breaks': 'sending before the commit announces a state that a rollback then undoes',
    },
   ],
  },
 },
}

COMPANY = [
 {
  'title': 'A payments API with forty partner integrations',
  'context': 'A fintech exposes charges, refunds and payouts to forty partners: three marketplaces, two ERP vendors, and a long tail of agencies that built against v1 in 2022 and cannot redeploy quickly. Peak is around 180 requests a second, money moves on about a fifth of them, and the API team is four people. Every design decision here is about callers they cannot see and cannot force to upgrade.',
  'flow': [
   {
    'step': 'Every request enters through one gateway that authenticates the token, attaches a request id, and applies a per-credential rate limit. The limit is per account, not per IP, because a marketplace calls from one address on behalf of thousands of sellers.',
    'code': 'location /v1/ {\n  proxy_set_header X-Request-Id $request_id;\n  proxy_set_header X-Account $jwt_account;\n  limit_req zone=per_account burst=200 nodelay;\n  limit_req_status 429;\n  add_header Retry-After 1 always;\n  proxy_pass http://api_upstream;\n}',
    'lang': 'bash',
   },
   {
    'step': 'The handler writes an idempotency row before it talks to anyone, so a crash mid-request leaves a claim rather than an untracked charge.',
    'code': 'BEGIN;\nINSERT INTO idempotency (account_id, key, request_hash, status)\nVALUES ($1, $2, $3, \'running\')\nON CONFLICT (account_id, key) DO NOTHING\nRETURNING id;\n-- no row returned: a retry, so read the stored state and answer from it\nCOMMIT;',
    'lang': 'sql',
   },
   {
    'step': 'The side effect goes out, and the response body is stored against the key so every later retry gets the same answer.',
    'code': 'const charge = await gateway.charge({ amount, currency, source, idempotencyKey: key });\nawait db.none(\n  "UPDATE idempotency SET status=\'done\', body=$1, charge_id=$2 WHERE id=$3",\n  [charge, charge.id, claimId]);',
    'lang': 'js',
   },
   {
    'step': 'Events for partners go through an outbox row in the same transaction as the state change, and a worker delivers them with a signature and backoff.',
    'code': 'INSERT INTO outbox (event_id, type, payload, created_at)\nVALUES (gen_random_uuid(), \'charge.succeeded\', $1, now());   -- same transaction as the charge\n\n-- worker: at least once, deduped by event_id on the partner side\n-- header: X-Signature: t=1735300000,v1=hmac_sha256(secret, t + "." + body)',
    'lang': 'sql',
   },
   {
    'step': 'Version is decided per account, not per request, so a partner that never migrates keeps getting the body it was written against.',
    'code': 'const contract = await accounts.apiVersion(req.auth.accountId);   // "2024-06-01" or "2022-01-01"\nres.json(serialise(charge, contract));   // the serialiser is versioned, the handler is not',
    'lang': 'js',
   },
  ],
  'failures': [
   {
    'what': 'Thirty duplicate charges in one afternoon after a partner deployed a retry loop',
    'why': 'Their SDK retried on timeout with a freshly generated idempotency key, so the server correctly saw thirty distinct requests. The contract allowed the header to be optional, so nothing rejected them.',
    'fix': 'Make the key required on every create, return 400 idempotency_key_required without it, publish a migration note, and add a duplicate detector that alerts when two charges share a card, an amount and a five minute window.',
   },
   {
    'what': 'A partner integration returning 400 for every call for six hours',
    'why': 'A new field was added to the v1 charge object. Their client parsed the body into a strict model that rejected unknown fields, and their error path marked the account as misconfigured.',
    'fix': 'Freeze the shape of a released version, add fields only behind a new version, and run a contract test per published version in CI. The detection came from the partner, which is the part that should not have happened: a per-client 4xx alert would have caught it in minutes.',
   },
   {
    'what': 'Payouts stuck for two hours with the database healthy and the API answering 200',
    'why': 'A webhook consumer upstream was slow, the payout worker held a database transaction open while waiting on it, and every subsequent payout update queued behind that lock. Requests returned 200 because they only enqueued.',
    'fix': 'Never do network I/O inside a transaction: commit the state change, then call out, then record the outcome. Alert on idle in transaction and on the age of the oldest pending payout, not on error rate.',
   },
  ],
  'question': 'Which of these three would your dashboards have caught, and which would a partner have told you about first?',
 },
 {
  'title': 'A read-heavy catalogue API behind a CDN',
  'context': 'A travel company serves destination and property data to its own apps and to sixty affiliate sites. Reads are about 4,000 requests a second at peak, writes are 200 a minute from an internal tool, and 92 percent of reads are for data that changes daily at most. The API team learned that the cheapest scaling decision was not more servers: it was telling the CDN what it was allowed to keep.',
  'flow': [
   {
    'step': 'Read endpoints return an ETag derived from the row version, and a Cache-Control that distinguishes shared caches from browsers.',
    'code': 'res.set("ETag", `"${row.version}"`);\nres.set("Cache-Control", "public, max-age=60, s-maxage=600, stale-while-revalidate=60");\n// 92 percent of requests now end at the CDN with a 304 or a hit',
    'lang': 'js',
   },
   {
    'step': 'Anything personal or authenticated is marked private, and anything carrying a token or a card is no-store, so a shared cache cannot leak one user into another.',
    'code': '// per-user endpoint\nres.set("Cache-Control", "private, no-cache");\nres.set("Vary", "Authorization");\n// never: public on a response that varies by token',
    'lang': 'js',
   },
   {
    'step': 'Writes bump the version, which invalidates the ETag, and a purge is issued for the affected path rather than the whole namespace.',
    'code': 'UPDATE properties SET version = version + 1, updated_at = now() WHERE id = $1;\n-- then: purge /v1/properties/123 and /v1/destinations/goa\n// a full purge is the outage you cause while fixing a stale page',
    'lang': 'sql',
   },
   {
    'step': 'Lists are cursor paginated and capped, because a cache cannot save you from a query that reads a million rows on a miss.',
    'code': 'GET /v1/properties?destination=goa&limit=50&cursor=eyJpZCI6MTIzfQ\n# limit max 100; a miss on a 100-row page costs 8ms, a miss on 10,000 costs 4s',
    'lang': 'bash',
   },
  ],
  'failures': [
   {
    'what': 'One affiliate saw another affiliate\'s pricing for forty minutes',
    'why': 'A response that varied by an affiliate header was cached as public without a Vary header, so the CDN served the first caller\'s negotiated price to everyone else.',
    'fix': 'Set Vary on every header the response depends on, and default to private for anything negotiated. Add a test that fetches the same URL with two different headers and asserts the bodies differ.',
   },
   {
    'what': 'Cache hit rate collapsed to 12 percent overnight after a "small" response change',
    'why': 'The response began including a server timestamp and a random request id, so every body was new and every ETag changed. Nothing about the data had changed.',
    'fix': 'Never put volatile fields in a cacheable representation. Keep request ids in headers, not bodies, and assert the ETag is stable across two identical requests in CI.',
   },
   {
    'what': 'A price change took six hours to appear on the site',
    'why': 'The CDN held a stale-while-revalidate copy and the purge was issued against a path that no longer matched after a routing change. Nobody watched cache age, only error rate.',
    'fix': 'Emit a cache-age metric per route and alert when a mutable resource is older than its intended TTL. Purge by tag rather than by URL so a routing change cannot silently orphan the purge.',
   },
  ],
  'question': 'If your CDN served a stale price for six hours, which metric would tell you before a customer did?',
 },
]

PROJECTS = [
 {
  'title': 'A versioned CRUD API with a real contract',
  'brief': 'Build an orders API with five endpoints, a versioned contract, an error shape you can defend, and tests that assert every status code. This is the project that makes the vocabulary real: you will write the table of status codes before the code.',
  'time': '6 to 8 hours',
  'stack': 'Node 22, Express 5, Postgres, Zod, Vitest, supertest',
  'steps': [
   {
    'text': 'Write the contract first: method, path, auth, request schema, and every status code with the condition that produces it. Two of them will be 409 and 422, which almost nobody includes on the first pass.',
    'code': 'GET    /v1/orders?limit&cursor    200 400 401 429\nPOST   /v1/orders                 201 400 401 409 422 429\nGET    /v1/orders/:id             200 401 404\nPATCH  /v1/orders/:id             200 401 403 404 409 422\nDELETE /v1/orders/:id             204 401 403 404 409',
    'lang': 'bash',
   },
   {
    'text': 'Build the schema and the one error helper, so no handler invents its own error body.',
    'code': 'export function problem(res, status, code, detail, extra = {}) {\n  return res.status(status).type("application/problem+json")\n    .json(Object.assign({ type: `https://example.com/problems/${code}`, title: code, status, code, detail }, extra));\n}',
    'lang': 'js',
   },
   {
    'text': 'Implement the routes with ownership in the query, then write one test per status code against the app object, no listening port.',
    'code': 'it("returns 404 for another account\'s order", async () => {\n  const res = await request(app).get(`/v1/orders/${otherOrder.id}`).set("authorization", `Bearer ${tokenA}`);\n  expect(res.status).toBe(404);\n});',
    'lang': 'js',
   },
   {
    'text': 'Add a contract test that snapshots the JSON keys of every response, so an accidental field rename fails CI instead of a partner.',
    'code': 'it("keeps the v1 order shape", async () => {\n  const res = await request(app).get("/v1/orders").set("authorization", `Bearer ${token}`);\n  expect(Object.keys(res.body.data[0]).sort()).toMatchSnapshot();\n});',
    'lang': 'js',
   },
  ],
  'done': [
   'Five endpoints with a documented status code table and a test for each code',
   'One error shape across the whole API, with a field path on validation failures',
   'Cursor pagination that costs the same at page 1 and page 500',
   'A contract snapshot test that fails when a response field is renamed',
   'A README with curl examples a stranger can run',
  ],
  'learn': 'You will stop thinking of an API as routes and start thinking of it as a promise with a test suite attached. The status code table is the artefact interviewers ask about.',
 },
 {
  'title': 'An idempotent payment endpoint with a webhook receiver',
  'brief': 'Build the two halves of a payment integration: a create endpoint that is safe to retry, and a webhook receiver that is safe to receive the same event five times. Use a fake gateway so you can make it fail on purpose.',
  'time': '5 hours',
  'stack': 'Node, Express, Postgres, a fake gateway that randomly times out',
  'steps': [
   {
    'text': 'Write the idempotency table with a unique index, and make the claim the first thing the handler does.',
    'code': 'CREATE TABLE idempotency (\n  id bigserial PRIMARY KEY,\n  account_id bigint NOT NULL,\n  key text NOT NULL,\n  status text NOT NULL CHECK (status IN (\'running\',\'done\',\'failed\')),\n  body jsonb,\n  created_at timestamptz NOT NULL DEFAULT now()\n);\nCREATE UNIQUE INDEX idem_key ON idempotency (account_id, key);',
    'lang': 'sql',
   },
   {
    'text': 'Make the fake gateway fail after charging, so you can see the gap between the side effect and the stored result. That gap is the whole problem.',
    'code': 'async function charge(amount) {\n  const id = `ch_${crypto.randomUUID()}`;\n  if (Math.random() < 0.3) throw new Error("gateway timeout after capture");   // charged anyway\n  return { id, amount, status: "captured" };\n}',
    'lang': 'js',
   },
   {
    'text': 'Build the webhook receiver: raw body for the signature, verify, dedupe by event id, then process.',
    'code': 'app.post("/webhooks/gateway", express.raw({ type: "application/json" }), (req, res) => {\n  const sig = req.get("x-signature");\n  if (!verifyHmac(req.body, sig, process.env.GW_SECRET)) return res.status(400).end();\n  const event = JSON.parse(req.body.toString());\n  db.none("INSERT INTO webhook_events (event_id, type) VALUES ($1,$2) ON CONFLICT DO NOTHING",\n          [event.id, event.type]);        // duplicate is a no-op, not an error\n  res.status(200).end();                   // answer fast, process in a worker\n});',
    'lang': 'js',
   },
   {
    'text': 'Prove both halves: five parallel creates with one key, then the same webhook five times.',
    'code': 'for i in $(seq 5); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/v1/charges \\\n  -H \'content-type: application/json\' -H \'idempotency-key: k1\' -d \'{"amount":1000}\'; done; echo\n# 201 409 409 409 200  -> one charge in the database\n\nfor i in $(seq 5); do curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/webhooks/gateway \\\n  -H "x-signature: $SIG" -d "$BODY"; done; echo\n# 200 200 200 200 200  -> one ledger row',
    'lang': 'bash',
   },
  ],
  'done': [
   'One charge created from five concurrent requests with the same key',
   'A 409 for requests that arrive while the first is still running',
   'A webhook receiver that verifies the signature against the raw body and survives five deliveries',
   'A note in the README on what happens if the process dies between the charge and the stored result',
  ],
  'learn': 'You will have handled the exact failure that costs real money: a side effect that happened and a response that did not. The same pattern covers order creation, emails and job enqueueing.',
 },
 {
  'title': 'A public data API with keys, limits and an OpenAPI spec',
  'brief': 'Take a dataset you can get (Indian rail timings, air quality, pin codes) and publish it as an API another developer can use without asking you a question. Auth, rate limits, pagination, caching and a spec that generates a client.',
  'time': '8 to 10 hours',
  'stack': 'Node, Express, Postgres or SQLite, Redis for limits, OpenAPI 3.1',
  'steps': [
   {
    'text': 'Issue keys as hashes, never as plaintext, and show the key once at creation.',
    'code': 'const key = "sk_" + crypto.randomBytes(24).toString("base64url");\nawait db.none("INSERT INTO api_keys (account_id, prefix, hash, scopes) VALUES ($1,$2,$3,$4)",\n  [accountId, key.slice(0, 8), sha256(key), ["read"]]);\nreturn { key };   // the only time the caller sees it',
    'lang': 'js',
   },
   {
    'text': 'Limit per key with a token bucket in Redis, and return the headers a client needs to back off politely.',
    'code': '// returns [allowed, remaining, resetSeconds]\nconst lua = `\nlocal n = redis.call(\'INCR\', KEYS[1])\nif n == 1 then redis.call(\'EXPIRE\', KEYS[1], ARGV[2]) end\nreturn {n <= tonumber(ARGV[1]) and 1 or 0, tonumber(ARGV[1]) - n, redis.call(\'TTL\', KEYS[1])}`;',
    'lang': 'js',
   },
   {
    'text': 'Write the OpenAPI document by hand for three endpoints, then generate the spec-driven tests and a typed client from it.',
    'code': 'npx @redocly/cli lint openapi.yaml\nnpx openapi-typescript openapi.yaml -o src/types/api.d.ts\nnpx schemathesis run openapi.yaml --base-url http://localhost:3000   # property-based checks',
    'lang': 'bash',
   },
   {
    'text': 'Publish a docs page and a curl example per endpoint, then have someone else call it without your help and fix what confused them.',
    'code': 'curl -sS https://api.example.com/v1/stations?limit=3 \\\n  -H "authorization: Bearer $API_KEY" | jq \'.data[].name\'\n# the first thing a stranger tries must work, or the docs are wrong',
    'lang': 'bash',
   },
  ],
  'done': [
   'Keys stored as hashes, with a revoke endpoint that takes effect on the next request',
   'A 429 with Retry-After and RateLimit-* headers that a client can obey',
   'An OpenAPI file that lints clean and generates a typed client',
   'Cursor pagination on every list, with a maximum limit',
   'One stranger who used it without asking you a question',
  ],
  'learn': 'Publishing an API forces every decision this page describes, because there is no frontend to hide behind. The spec and the generated client are also the strongest portfolio artefact of the three.',
 },
]

INTERVIEW_KINDS = [
 'fundamentals',
 'fundamentals',
 'practical',
 'practical',
 'practical',
 'system design',
 'fundamentals',
 'debugging',
 'debugging',
 'system design',
]
