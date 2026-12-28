# -*- coding: utf-8 -*-
"""Deep page: Express.js."""

PAGE = {
    'title': 'Express.js',
    'standfirst': 'Express is a router and a middleware chain, and almost every bug in an Express service is a misunderstanding of one of those two things. This page is about the order requests travel through, what happens to an error, and how to structure a service that survives its first real traffic.',
    'what': {
        'plain': 'Express is a thin web framework for Node. A request arrives, passes through a list of middleware functions in the order you registered them, and one of them eventually sends a response. It gives you routing, request and response objects, and a way to compose handlers. It does not give you validation, authentication, error handling or structure: those are conventions you choose, and choosing them badly is what makes an Express codebase unmaintainable.',
        'picture': 'A checkout API: a request id is attached and logged, the body is parsed and validated, a token is checked and the user put on the request, the handler calls a service that talks to Postgres and a payment gateway, and the response goes out with the request id in the header. When the gateway times out, one error handler decides whether the client sees a 503 or a 200 with a pending status, and it logs the same id the client has.',
        'aside': 'Express is deliberately unopinionated. That is why it is still the default choice for a Node backend and why two Express codebases can look nothing alike. The interview question is never "what is middleware", it is "what order does your middleware run in, and where does an error go".',
    },
    'why': {
        'problem': 'Every Node backend interview in India asks about middleware, error handling and async behaviour, because those are the three things that break in production. The framework itself takes an afternoon. The ordering rules and the failure modes take longer, and they are what this page covers.',
        'before': 'Before Express, a Node HTTP server was a single callback with manual URL parsing and manual routing. Express turned that into a composable chain, which made small services easy and made it possible to forget a middleware and ship a service with no body limit and no error handler.',
        'aside': 'Learn the chain, then learn Fastify or Nest later if a job needs it. The concepts transfer: order, context, validation, error boundary. Express is the clearest place to learn them because it gives you nothing for free.',
    },
    'concepts': [
        {'name': 'The request lifecycle and middleware order',
         'body': 'Every middleware is `(req, res, next)`. It can end the response, or call `next()` to pass control to the next one, or call `next(err)` to jump to the error handler. Order is the whole design: body parsing must come before validation, the request id before the logger, auth before anything that touches user data, and the 404 handler after every route. Two mistakes follow from this. A middleware registered after the routes never runs for them, and a middleware that neither responds nor calls next hangs the request until the client gives up.',
         'code': '''const app = express()

app.use(requestId)                 // 1. id first, so every log line has it
app.use(logger)                    // 2. logs the id and the duration
app.use(express.json({ limit: "100kb" }))  // 3. parse before validating
app.use("/orders", ordersRouter)   // 4. routes
app.use(notFound)                  // 5. nothing matched
app.use(errorHandler)              // 6. always last, 4 arguments

// a middleware that forgets next() hangs the request
function slowAuth(req, res, next) {
  checkToken(req.headers.authorization)   // returns a promise, never awaited
}''', 'lang': 'js'},
        {'name': 'Routing, params and the handler contract',
         'body': 'A route is a method, a path and a chain of handlers. Path params come from the URL, the query string is always strings, and the body is whatever the parser produced. Keep handlers small: read what you need, call one service function, send one response. Two rules prevent most of the weird bugs. Return after sending, because `res.send` does not stop the function, and never send twice. And validate every param and query value, because a path param is a string from the internet and `Number(req.params.id)` on `abc` is `NaN`, which reaches your database as a null.',
         'code': '''router.get("/:id", async (req, res) => {
  const id = Number(req.params.id)
  if (!Number.isInteger(id) || id <= 0) {
    return res.status(400).json({ error: "invalid_id" })   // return, do not fall through
  }
  const order = await orders.byId(id)
  if (!order) return res.status(404).json({ error: "not_found" })
  return res.json(order)
})

// the double-send bug: res.send does not stop execution
res.json({ ok: true })
res.status(500).json({ error: "oops" })   // ERR_HTTP_HEADERS_SENT''', 'lang': 'js'},
        {'name': 'Validation at the edge, and the status codes that follow',
         'body': 'A body is untrusted input. Validate it once, at the edge, and pass a typed value inward. Use a schema library rather than hand-written ifs, because a schema gives you a field path in the error and a type for free. Then be consistent about the answer: 400 when the request is malformed, 422 when it is well-formed but fails a business rule, 409 for a conflict such as a duplicate idempotency key, 401 for no or bad credentials, 403 for a known user without permission. Clients build retry logic on those codes, so a 500 for a validation failure teaches them to retry something that will never work.',
         'code': '''const Body = z.object({
  items: z.array(z.object({ sku: z.string(), qty: z.number().int().min(1) })).min(1),
  coupon: z.string().optional(),
})

router.post("/", async (req, res) => {
  const parsed = Body.safeParse(req.body)
  if (!parsed.success) {
    return res.status(400).json({ error: "invalid_body", issues: parsed.error.issues })
  }
  const result = await orders.create(parsed.data, req.user)
  if (result.kind === "coupon_expired") return res.status(422).json({ error: result.kind })
  return res.status(201).json(result.order)
})''', 'lang': 'js'},
        {'name': 'Async handlers: the rejection Express does not catch',
         'body': 'Express 4 does not catch a rejected promise. An `async` handler that throws produces an unhandled rejection, the request hangs until the client times out, and nothing in your error handler runs. This is the single most common Express bug. The fix is a wrapper that catches and forwards: `Promise.resolve(fn(req,res,next)).catch(next)`. Express 5 forwards rejections for you, but most codebases are still on 4, so know which one you are on. The same rule applies to any async work started in a middleware: if you do not await it, you own its rejection.',
         'code': '''// Express 4: this hangs on a throw
router.get("/boom", async (req, res) => {
  throw new Error("db down")   // unhandled rejection, no response
})

// the wrapper that makes it work
const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next)
router.get("/ok", wrap(async (req, res) => {
  const rows = await db.query("select 1")   // a throw now reaches errorHandler
  res.json(rows)
}))''', 'lang': 'js'},
        {'name': 'The error middleware contract',
         'body': 'An error handler is identified by having four arguments, and it must be registered after the routes. Everything that goes wrong should end there, so there is one place that decides the status code, the body shape and what gets logged. Never send the raw error message to the client: it leaks table names, internal URLs and sometimes tokens. Log the stack with the request id, and send a stable code the client can branch on. And if a response has already started, calling `next(err)` will produce a confusing crash, so check `res.headersSent` and let the connection close instead.',
         'code': '''function errorHandler(err, req, res, next) {
  const id = req.id
  if (res.headersSent) return next(err)      // nothing left to do but close
  const known = err instanceof AppError
  log.error({ id, code: known ? err.code : "internal", stack: err.stack })
  res.status(known ? err.status : 500).json({
    error: known ? err.code : "internal_error",
    requestId: id,
  })
}

class AppError extends Error {
  constructor(code, status = 400, message = code) { super(message); this.code = code; this.status = status }
}''', 'lang': 'js'},
        {'name': 'Auth middleware: sessions, tokens, and where the user lives',
         'body': 'Authentication answers who is calling, and it belongs in middleware so no handler has to remember it. With sessions, the cookie holds an opaque id and the server looks up the session; revocation is instant and every request costs a lookup. With JWTs, the token carries the claims and the server verifies a signature; there is no lookup, and revocation means a short expiry plus a refresh token. Either way, put the verified identity on `req.user` and never trust a user id from the body. Authorisation is a separate step, and it belongs next to the data: check that this user may touch this order, in the query, not in an if after the fetch.',
         'code': '''function requireAuth(req, res, next) {
  const header = req.headers.authorization || ""
  const token = header.startsWith("Bearer ") ? header.slice(7) : null
  if (!token) return res.status(401).json({ error: "no_token" })
  try {
    const claims = jwt.verify(token, process.env.JWT_SECRET, { algorithms: ["HS256"] })
    req.user = { id: claims.sub, role: claims.role }
    return next()
  } catch (e) {
    return res.status(401).json({ error: "bad_token" })
  }
}

// ownership in the query, not in an if afterwards
const row = await db.one("select * from orders where id = $1 and user_id = $2", [id, req.user.id])''', 'lang': 'js'},
        {'name': 'Structure for a real service',
         'body': 'Three layers, and the dependency only points one way. Routes know HTTP: params, status codes, response shapes. Services know the business rule and take plain values, not req and res. A data module knows SQL. That split is what makes a service testable without a server, and it is what stops the 200-line handler that nobody dares touch. Config comes from the environment and is validated at boot, so a missing variable fails the deploy rather than the first request. Anything shared across requests, such as a connection pool or an HTTP client, is created once at startup.',
         'code': '''// src/orders/router.js  -> HTTP only
router.post("/", wrap(async (req, res) => {
  const order = await createOrder(parsed.data, req.user.id)
  res.status(201).json(order)
}))

// src/orders/service.js  -> the rule, no req, no res
export async function createOrder({ items, coupon }, userId) {
  if (coupon && await isExpired(coupon)) return { kind: "coupon_expired" }
  return { kind: "created", order: await repo.insert({ items, userId }) }
}

// src/db.js  -> one pool, created once
export const pool = new Pool({ connectionString: env.DATABASE_URL, max: 10 })''', 'lang': 'js'},
        {'name': 'Tests, shutdown and the 3am questions',
         'body': 'Test the service layer with no server, and the routes with a real request against the app object. Then handle the things that only matter in production: a request id in every log line, a health endpoint that checks the database rather than returning 200 blindly, a body size limit, and graceful shutdown that stops accepting connections, finishes in-flight requests, and closes the pool. A process that dies mid-request leaves the client with a reset connection and leaves a payment in an unknown state, which is the most expensive kind of bug to clean up afterwards.',
         'code': '''// route test without a listening port
const res = await request(app).post("/orders").send({ items: [{ sku: "A1", qty: 1 }] })
expect(res.status).toBe(201)

// graceful shutdown
const server = app.listen(env.PORT)
process.on("SIGTERM", async () => {
  server.close(async () => {          // stop accepting, finish in-flight
    await pool.end()
    process.exit(0)
  })
  setTimeout(() => process.exit(1), 10_000).unref()   // hard stop, so a deploy cannot hang
})''', 'lang': 'js'},
    ],
    'worked': [
        {'title': 'An order endpoint that fails in five defined ways',
         'problem': 'A checkout endpoint takes a JSON body, creates an order, applies a coupon and charges a card. Today a bad body returns a 500 with a stack trace, an expired coupon returns a 500, and a duplicate submission creates two orders. Support has three different scripts for "the order did not go through".',
         'steps': [
             {'text': 'Define the body as a schema and the failures as a closed set, so the handler has one place to answer from.', 'code': '''const Body = z.object({ items: z.array(Item).min(1), coupon: z.string().optional() })
type Failure = "invalid_body" | "coupon_expired" | "out_of_stock" | "payment_declined" | "duplicate"'''},
             {'text': 'Make the service return a discriminated result rather than throwing for expected failures.', 'code': '''export async function createOrder(body, userId, idempotencyKey) {
  const existing = await repo.byKey(idempotencyKey)
  if (existing) return { kind: "duplicate", order: existing }
  const stock = await inventory.check(body.items)
  if (!stock.ok) return { kind: "out_of_stock", skus: stock.missing }
  const paid = await payments.charge(body, userId, idempotencyKey)
  if (!paid.ok) return { kind: "payment_declined", reason: paid.reason }
  return { kind: "created", order: await repo.insert(body, userId, idempotencyKey) }
}'''},
             {'text': 'Map each result to exactly one status code in the route, and let the error handler own only the unexpected.', 'code': '''const STATUS = { invalid_body: 400, coupon_expired: 422, out_of_stock: 409, payment_declined: 402, duplicate: 200 }
router.post("/", wrap(async (req, res) => {
  const parsed = Body.safeParse(req.body)
  if (!parsed.success) return res.status(400).json({ error: "invalid_body", issues: parsed.error.issues })
  const r = await createOrder(parsed.data, req.user.id, req.get("Idempotency-Key"))
  return res.status(STATUS[r.kind]).json(r)
}))'''},
         ],
         'final': 'The endpoint now has one answer per failure, and the client can branch on the code instead of parsing prose. A retry with the same idempotency key returns the original order rather than charging twice. The error handler is left for genuine bugs, which is the only thing it should be for.'},
        {'title': 'A webhook receiver that survives retries and forgeries',
         'problem': 'A payment gateway posts events to your server. The first version read `req.body`, trusted it, and wrote a row. It broke in three ways: the signature check failed because the body had already been parsed, a retry after a timeout wrote the event twice, and a forged request from an unknown sender was processed like any other.',
         'steps': [
             {'text': 'Mount a raw body parser on this one route, before the JSON parser, because the signature is computed over the exact bytes.', 'code': '''app.post("/webhooks/payments", express.raw({ type: "application/json" }), handler)
// and keep express.json() off this path, or the bytes are gone'''},
             {'text': 'Verify the signature against the raw bytes, and reject before doing anything else.', 'code': '''const ok = stripe.webhooks.constructEvent(req.body, req.get("stripe-signature"), secret)
if (!ok) return res.status(400).json({ error: "bad_signature" })'''},
             {'text': 'Make the write idempotent on the event id, so a retry is a no-op rather than a second row.', 'code': '''await db.query(
  "insert into payment_events (event_id, payload) values ($1, $2) on conflict (event_id) do nothing",
  [event.id, payload]
)'''},
             {'text': 'Acknowledge fast and do the slow work asynchronously, because the gateway times out in seconds and retries on a timeout.', 'code': '''res.status(200).json({ received: true })   // then queue the job
await queue.add("payment_event", { eventId: event.id })'''},
         ],
         'final': 'The receiver answers in milliseconds, refuses anything unsigned, and is safe to receive the same event five times. The important detail is the ordering of the raw parser: it is the difference between a signature that verifies and one that never can.'},
        {'title': 'Auth that protects a route without leaking another user data',
         'problem': 'An API has a JWT login and three endpoints. A security review finds that any logged-in user can read any order by changing the id in the URL, that the token check runs inside each handler so two handlers forgot it, and that an expired token returns a 500 with a stack trace.',
         'steps': [
             {'text': 'Move verification into one middleware, mounted on the router that needs it.', 'code': '''router.use(requireAuth)   // every route below is protected
router.get("/orders/:id", wrap(getOrder))'''},
             {'text': 'Put the ownership check in the query, so a wrong owner is indistinguishable from a missing row.', 'code': '''const row = await db.oneOrNone("select * from orders where id = $1 and user_id = $2", [id, req.user.id])
if (!row) return res.status(404).json({ error: "not_found" })   // not 403: do not confirm it exists'''},
             {'text': 'Distinguish expiry from a bad token, so the client knows to refresh rather than to log out.', 'code': '''} catch (e) {
  if (e.name === "TokenExpiredError") return res.status(401).json({ error: "token_expired" })
  return res.status(401).json({ error: "bad_token" })
}'''},
         ],
         'final': 'Every route under the router is authenticated by construction, ownership is enforced in SQL, and the client gets a code it can act on. The 404 instead of 403 is deliberate: a 403 confirms that an order with that id exists, which is information the caller has not earned.'},
        {'title': 'A shutdown that does not cut a payment in half',
         'problem': 'Deploys happen several times a day. Each one kills the container, and in-flight requests die with a reset connection. One payment ended up charged at the gateway and missing in the database, and the reconciliation took a day.',
         'steps': [
             {'text': 'Stop accepting new connections on SIGTERM, then let in-flight requests finish.', 'code': '''const server = app.listen(port)
process.on("SIGTERM", () => server.close(done))'''},
             {'text': 'Close the pool after the last request, not before, or the finishing requests fail on a closed connection.', 'code': '''async function done() { await pool.end(); process.exit(0) }'''},
             {'text': 'Put a hard limit on the wait, so a stuck request cannot block a deploy forever.', 'code': '''setTimeout(() => process.exit(1), 10_000).unref()'''},
             {'text': 'Make the money path idempotent anyway, because shutdown ordering is a best effort and a crash can still land between two writes.', 'code': '''await payments.charge({ idempotencyKey: `order:${orderId}` })'''},
         ],
         'final': 'Deploys stop cutting requests, and the payment path is safe even when a process dies at the worst moment. Graceful shutdown is the cheap half of the fix. Idempotency is the half that holds when the process is killed with no warning at all.'},
    ],
    'mistakes': [
        {'title': 'An async handler that throws',
         'wrong': '''router.get("/x", async (req, res) => { throw new Error("boom") })''',
         'right': '''router.get("/x", wrap(async (req, res) => { throw new Error("boom") }))''',
         'why': 'Express 4 does not catch a rejected promise, so the request hangs until the client times out and the error handler never runs. Wrap every async handler, or move to Express 5 and verify it forwards rejections in your version.'},
        {'title': 'Sending a response and then continuing',
         'wrong': '''if (!order) res.status(404).json({ error: "not_found" })
res.json(order)''',
         'right': '''if (!order) return res.status(404).json({ error: "not_found" })
res.json(order)''',
         'why': 'res.json does not stop the function. Without the return the second call runs and Node throws ERR_HTTP_HEADERS_SENT, which surfaces as a 500 after a 404 was already sent, and the logs show the wrong cause.'},
        {'title': 'Error middleware registered before the routes',
         'wrong': '''app.use(errorHandler)
app.use("/orders", ordersRouter)''',
         'right': '''app.use("/orders", ordersRouter)
app.use(notFound)
app.use(errorHandler)''',
         'why': 'Middleware runs in registration order, so an error handler placed early only sees errors from what came before it. Every route error then falls through to the default handler, which returns an HTML stack trace.'},
        {'title': 'Trusting req.body because the type says so',
         'wrong': '''const { amount } = req.body as Order   // TypeScript, no check
await charge(amount)''',
         'right': '''const parsed = Body.safeParse(req.body)
if (!parsed.success) return res.status(400).json({ error: "invalid_body" })
await charge(parsed.data.amount)''',
         'why': 'A body is untrusted input. A type annotation is erased at runtime, so a string amount reaches the payment call and either throws deep inside or, worse, is coerced into a wrong number.'},
        {'title': 'No body limit and no request id',
         'wrong': '''app.use(express.json())   // unlimited, and nothing identifies the request''',
         'right': '''app.use(requestId)
app.use(express.json({ limit: "100kb" }))''',
         'why': 'An unlimited JSON body is a one-request memory exhaustion. And without a request id in every log line, a support ticket that says "it failed at 3pm" cannot be traced to a single request among thousands.'},
    ],
    'interview': [
        {'q': 'What is middleware in Express, and how does the chain work?', 'a': 'A function of request, response and next. It can end the response, pass control with next(), or forward an error with next(err). The chain runs in registration order, so parsing must come before validation, auth before user data, and the error handler last. A middleware that neither responds nor calls next hangs the request.'},
        {'q': 'Why does an async handler need a wrapper in Express 4?', 'a': 'Express 4 calls the handler and ignores the returned promise, so a rejection is unhandled: no error handler runs and the client waits until it times out. The wrapper returns Promise.resolve(fn(...)).catch(next) so the rejection becomes next(err). Express 5 forwards rejections itself, so check the version.'},
        {'q': 'How does Express identify an error handler?', 'a': 'By arity: four parameters, with the first being the error. It must be registered after the routes. Inside it, check res.headersSent before writing, because a response that has already started cannot be replaced, and send a stable code plus the request id rather than the raw message.'},
        {'q': 'Where does validation belong, and which status code do you return?', 'a': 'At the edge, in the route or in a middleware just before the handler, using a schema so the error names the failing field. 400 for a malformed request, 422 for a well-formed request that fails a business rule, 409 for a conflict, 401 for missing or bad credentials, 403 for a known user without permission. Never 500 for a validation failure.'},
        {'q': 'Sessions or JWT, and what does each cost you?', 'a': 'A session stores state on the server: instant revocation, but a lookup per request and a shared store once you run more than one instance. A JWT is verified locally with no lookup, but revocation means short expiry plus refresh tokens and a denylist if you need immediate cut-off. Choose on whether revocation or statelessness matters more for the product.'},
        {'q': 'How do you make an endpoint idempotent?', 'a': 'A key the client sends, stored with the result, checked before doing the work. The same key returns the stored result instead of repeating the effect, and the unique constraint on the key is what makes it safe under concurrency. For webhooks, use the provider event id as that key and insert with on-conflict-do-nothing.'},
        {'q': 'How do you structure an Express service so it can be tested?', 'a': 'Three layers with dependencies pointing one way: routes know HTTP, services hold the business rules and take plain values, a data module holds the SQL. Then the service can be tested with no server, and the route with a real request against the app object. Config is read and validated at boot, and shared clients such as the pool are created once.'},
        {'q': 'What does graceful shutdown involve?', 'a': 'On SIGTERM, stop accepting connections with server.close, let in-flight requests finish, then close the pool and exit. Add a hard timeout so a stuck request cannot block a deploy, and make money paths idempotent anyway, because a shutdown can still be interrupted.'},
        {'q': 'A request works locally and returns 502 behind the proxy in production. What do you check?', 'a': 'Timeouts first: the proxy timeout may be shorter than the handler, especially on a slow query. Then the listen address and port the process binds. Then body size limits at both layers. Then whether the process is being restarted by a failed health check while it is still serving. The 502 is the proxy saying it did not get a valid response in time.'},
        {'q': 'How do you find the cause of a 500 in production?', 'a': 'One request id, generated at the edge, returned in the error body and present in every log line including the error handler stack. Without it you are grepping timestamps. With it you see the route, the user, the duration and the exact throw, and the client can quote the id in the support ticket.'},
    ],
    'practice': [
        {'task': 'Build an orders API with one validated POST, one GET with ownership enforced in SQL, an error handler that returns a stable code plus a request id, and tests for the 400, 404 and 201 paths.', 'good': 'No 500 in the tests, one place that decides a status code, and a curl that shows the request id in both the response and the log. A good answer also shows the hang you get from an unwrapped async handler before you add the wrapper.'},
        {'task': 'Write a webhook receiver for a real provider: raw body on that route only, signature verified, insert with on-conflict-do-nothing, 200 returned before the slow work starts.', 'good': 'The same event delivered three times produces one row, a forged signature gets a 400, and the response time is under 50ms. The proof is a replay from the provider dashboard.'},
        {'task': 'Add graceful shutdown and a health check that queries the database, then deploy it and watch a rolling restart with a load test running.', 'good': 'Zero reset connections during the deploy, in-flight requests completed, and the health check failing when the database is stopped. Screenshot the load test showing no errors across the restart.'},
    ],
    'next': [
        ('Express, routing guide', 'https://expressjs.com/en/guide/routing.html'),
        ('Express, error handling', 'https://expressjs.com/en/guide/error-handling.html'),
        ('Node.js, don\'t block the event loop', 'https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop'),
        ('Zod documentation', 'https://zod.dev/'),
    ],
}
