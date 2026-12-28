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
     {
      'name': 'The request lifecycle and middleware order',
      'body': 'An Express app is a stack of functions and a request walks down it until one of them ends the response. Order is the whole design, because each middleware only sees what ran before it. The order that works: a request id first, so every log line after it can be correlated; a logger second, so it can measure the whole request; a body parser third, with an explicit limit; then auth, then validation, then the route, then the error handler last. Three facts people learn the hard way. `app.use` matches every path, while `app.use(\'/admin\', fn)` matches that prefix and everything under it. A middleware that calls `next()` and also sends a response is a bug that shows up as "headers already sent". And the error handler is not a middleware that runs on errors, it is a middleware with four arguments placed after everything else, so a router mounted after it will never have its errors caught.',
      'code': '''const express = require("express");
const crypto = require("node:crypto");

const app = express();

// 1. an id first, so every later log line can be correlated
app.use((req, res, next) => {
  req.id = req.get("x-request-id") || crypto.randomUUID();
  res.set("x-request-id", req.id);
  next();
});

// 2. a logger second, so it measures the whole request
app.use((req, res, next) => {
  const started = process.hrtime.bigint();
  res.on("finish", () => {
    const ms = Number(process.hrtime.bigint() - started) / 1e6;
    console.log(JSON.stringify({ id: req.id, method: req.method, path: req.path, status: res.statusCode, ms }));
  });
  next();
});

// 3. a body parser with a limit, before anything reads req.body
app.use(express.json({ limit: "100kb" }));

// 4. routes, then the 404, then the error handler, in that order
app.use("/orders", require("./routes/orders"));

app.use((req, res) => res.status(404).json({ error: "not_found", requestId: req.id }));

// 5. four arguments is what makes it an error handler, and it must be last
app.use((err, req, res, next) => {
  console.error(JSON.stringify({ id: req.id, err: err.message }));
  res.status(err.status || 500).json({ error: "internal_error", requestId: req.id });
});

module.exports = app;''',
      'lang': 'js',
     },
     {
      'name': 'Routing, params and the handler contract',
      'body': 'A route is a method, a path pattern and one or more handlers, and the pattern language is small enough to state: `:id` captures a segment into `req.params`, `*` matches the rest, and `?` makes a segment optional. The handler contract is three things: call `next()` to pass control, call `res.json()` or `res.send()` to end the response, and never do both. Two rules that prevent most routing bugs. Order matters within a router, so `/orders/new` has to be declared before `/orders/:id` or the literal is captured as an id. And a param arrives as a string, always, so `req.params.id` is `"42"` and a comparison against a number is silently false; parse it and validate it at the edge rather than trusting it downstream. Mounting a router on a prefix is how a service stays readable: one file per resource, mounted at its path, with its own middleware.',
      'code': '''const express = require("express");
const router = express.Router();

// a literal route must come before the param route, or "new" is captured as an id
router.get("/new", (req, res) => res.json({ form: "order-create" }));

router.get("/:id", (req, res, next) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return next(Object.assign(new Error("bad id"), { status: 400 }));   // params are strings
  }
  res.json({ id });
});

// more than one handler on a route: a guard, then the handler
const requireScope = (scope) => (req, res, next) => {
  if (!req.user?.scopes.includes(scope)) {
    return res.status(403).json({ error: "forbidden", scope });
  }
  next();
};

router.post("/", requireScope("orders:write"), (req, res) => {
  res.status(201).json({ id: 1, status: "pending" });
});

const app = express();
app.use(express.json({ limit: "100kb" }));
app.use("/orders", router);          // the prefix lives here, not in every path

module.exports = app;''',
      'lang': 'js',
     },
     {
      'name': 'Validation at the edge, and the status codes that follow',
      'body': 'Validation belongs at the boundary, before any handler runs, so that every handler below it can assume a shape. In Express the two places to put it are a middleware on the route and a schema library that returns a parsed value rather than a boolean: `const parsed = schema.safeParse(req.body)` and, on failure, a 422 with the field names. The status codes are part of the contract and they are not decoration. 400 for a malformed request, 422 for a well-formed body that fails the rules, 401 when there is no identity, 403 when the identity may not do this, 404 when the row does not exist for this user, 409 for a conflict such as a duplicate or an out-of-stock, 429 when the client is over its limit, and 201 with a Location for a creation. A service that returns 500 for a bad body teaches clients to retry, and a service that returns 200 with `{error}` breaks every proxy, cache and monitor in the path.',
      'code': '''const { z } = require("zod");

const OrderIn = z.object({
  items: z.array(z.object({ sku: z.string().min(1), qty: z.number().int().positive() })).min(1),
  coupon: z.string().max(32).optional(),
});

// a validator returns the parsed value, so the handler never re-parses
const validate = (schema) => (req, res, next) => {
  const result = schema.safeParse(req.body);
  if (!result.success) {
    return res.status(422).json({
      error: "invalid_body",
      fields: result.error.issues.map((i) => ({ path: i.path.join("."), message: i.message })),
    });
  }
  req.valid = result.data;
  next();
};

router.post("/", validate(OrderIn), async (req, res) => {
  const order = await orders.create(req.valid);         // already parsed and typed
  res.status(201).location(`/orders/${order.id}`).json(order);
});

// the codes that carry meaning: 400 malformed, 422 rule broken, 401 no identity,
// 403 wrong identity, 404 not found for this user, 409 conflict, 429 too many.
// a 200 with {error} inside breaks every proxy, cache and dashboard in the path.''',
      'lang': 'js',
     },
     {
      'name': 'Async handlers: the rejection Express does not catch',
      'body': 'Express 4 does not await your handler, so a rejected promise inside an `async` function is an unhandled rejection: the request hangs, the client times out, and nothing reaches the error middleware. Express 5 forwards a rejected promise for you, which is the version where this stops being a trap, but the pattern below is what makes a codebase safe on both. Wrap every async handler in a function that catches and calls `next(err)`, and do it once in a helper rather than by hand in eighty places. The same trap exists inside a callback-style handler that calls an async function without awaiting it, and inside a `forEach` over an array of async calls, which starts them all and awaits none. The symptom is always the same: a request that never finishes, a timeout in the logs, and an error handler that never ran.',
      'code': '''// one wrapper, applied at the router, instead of try/catch in every handler
const wrap = (fn) => (req, res, next) => Promise.resolve(fn(req, res, next)).catch(next);

router.get("/:id", wrap(async (req, res) => {
  const order = await orders.byId(req.params.id);
  if (!order) {
    const err = new Error("not found");
    err.status = 404;
    throw err;                      // the wrapper turns this into next(err)
  }
  res.json(order);
}));

// the other shapes of the same bug, all of which hang the request:
//   items.forEach(async (item) => { await save(item); });        // awaits none of them
//   setTimeout(async () => { throw new Error("late"); }, 10);    // outside the chain
//   res.json(await load());  res.send("also");                   // headers already sent

// and the correct way to await a list before responding:
router.post("/bulk", wrap(async (req, res) => {
  const saved = await Promise.all(req.body.items.map((item) => orders.create(item)));
  res.status(201).json({ created: saved.length });
}));''',
      'lang': 'js',
     },
     {
      'name': 'The error middleware contract',
      'body': 'An error handler in Express is a function with four parameters, registered after the routes, and its shape is a contract. It receives the error, the request, the response and `next`, and it has to decide three things: what the client sees, what gets logged, and whether the response has already started. What the client sees is a stable envelope with a code and the request id, never a stack trace and never an internal message, because both leak structure and both end up in a screenshot. What gets logged is the full error with the id, at error level, once, in the handler rather than scattered through the routes. And if `res.headersSent` is true, the only correct move is to delegate to the default handler and destroy the connection, because a response has already begun. A typed error class per domain failure, with a status attached, keeps the handler short: it maps a known type to a code and treats everything else as a 500.',
      'code': '''class AppError extends Error {
  constructor(message, status, code, details) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
    this.expected = true;          // expected failures are logged at warn, not error
  }
}

function errorHandler(err, req, res, next) {
  if (res.headersSent) {
    return next(err);              // the response already started: hand it to Express
  }
  const expected = err.expected === true;
  const status = expected ? err.status : 500;
  const body = {
    error: expected ? err.code : "internal_error",
    requestId: req.id,
  };
  if (expected && err.details) body.details = err.details;

  const line = { id: req.id, status, code: body.error, message: err.message, stack: expected ? undefined : err.stack };
  if (expected) console.warn(JSON.stringify(line));
  else console.error(JSON.stringify(line));

  res.status(status).json(body);
}

app.use(errorHandler);

// and the throw sites stay short:
//   throw new AppError("order not found", 404, "not_found");
//   throw new AppError("out of stock", 409, "out_of_stock", { skus: ["SKU-1"] });''',
      'lang': 'js',
     },
     {
      'name': 'Auth middleware: sessions, tokens, and where the user lives',
      'body': "Authentication in Express is a middleware that resolves an identity and attaches it to the request, and authorisation is a check that reads it. Two rules make that safe. The middleware runs before any handler that needs a user, and it either sets `req.user` or responds 401, never both. And the check for whether this user may touch this row lives in the query, not in a comparison after the fetch: `where id = $1 and user_id = $2`, so another user's row and a missing row are the same 404. For sessions, the cookie carries an opaque id, the server holds the session, and the cookie is `HttpOnly`, `Secure` and `SameSite=Lax`, because a token in `localStorage` is a token any script on the page can read. For tokens, the middleware verifies the signature and the expiry and nothing else, and a role check is a separate middleware so the two can be tested apart.",
      'code': '''const session = require("express-session");
const RedisStore = require("connect-redis").default;

app.use(session({
  store: new RedisStore({ client: redis }),
  secret: process.env.SESSION_SECRET,
  resave: false,
  saveUninitialized: false,
  cookie: {
    httpOnly: true,             // no script can read it
    secure: true,               // https only
    sameSite: "lax",            // not sent on a cross-site POST
    maxAge: 8 * 60 * 60 * 1000,
  },
}));

const requireUser = (req, res, next) => {
  if (!req.session?.userId) {
    return res.status(401).json({ error: "unauthenticated" });
  }
  req.user = { id: req.session.userId };
  next();
};

// authorisation is a second middleware, and the row check is in the query
router.get("/orders/:id", requireUser, wrap(async (req, res) => {
  const order = await db.one(
    "select id, status from orders where id = $1 and user_id = $2",
    [req.params.id, req.user.id],
  );
  if (!order) throw new AppError("order not found", 404, "not_found");
  res.json(order);
}));''',
      'lang': 'js',
     },
     {
      'name': 'Structure for a real service',
      'body': 'Express has no opinion, which is why every Express codebase is a different shape and why the shape has to be decided rather than inherited. The one that survives a team: an `app.js` that composes middleware and mounts routers, one router file per resource, a service layer with the business rules and no `req` or `res` in it, a repository layer with the SQL, and a `server.js` that starts the listener and nothing else. The rule that keeps it honest is that `req` and `res` stop at the router: a function that takes a request object cannot be tested without one, and a service that returns a response object has decided the HTTP status inside the business logic. Two additions worth making early: a `config.js` that reads the environment once and fails at boot when a value is missing, and a health route that reports readiness rather than existence.',
      'code': '''// app.js: composition only, so a test can import it without starting a listener
const express = require("express");
const ordersRouter = require("./routes/orders");
const healthRouter = require("./routes/health");
const { errorHandler, notFound } = require("./middleware/errors");

function createApp(deps) {
  const app = express();
  app.locals.deps = deps;                    // injected, so tests pass fakes
  app.use(express.json({ limit: "100kb" }));
  app.use("/health", healthRouter);
  app.use("/orders", ordersRouter);
  app.use(notFound);
  app.use(errorHandler);
  return app;
}

// server.js: start the listener, handle signals, nothing else
if (require.main === module) {
  const app = createApp({ db: require("./db"), orders: require("./services/orders") });
  const server = app.listen(process.env.PORT || 3000);
  const shutdown = () => {
    server.close(() => process.exit(0));     // stop accepting, finish in flight
    setTimeout(() => process.exit(1), 10000); // a hard deadline for stuck requests
  };
  process.on("SIGTERM", shutdown);
  process.on("SIGINT", shutdown);
}

module.exports = { createApp };

// the rule that keeps the layers apart: req and res stop at the router.
// a service that returns a response object has put the HTTP status in the business logic.''',
      'lang': 'js',
     },
     {
      'name': 'Tests, shutdown and the 3am questions',
      'body': 'Three things make an Express service operable rather than merely working. Tests at the HTTP boundary: `supertest` against the exported app, no listener, no port, with the dependencies injected as fakes, so a route test takes milliseconds and asserts on status and body rather than on internal calls. A shutdown that drains: on SIGTERM stop accepting connections, let in-flight requests finish, close the database pool, then exit, with a hard deadline for the requests that will never finish, because an orchestrator will kill the process anyway. And the questions someone asks at 3am: which version is running, is it ready, what is the request id for the failure, and what does the log line look like. A `/healthz` that returns the version and the commit answers the first two, the request id in every response answers the third, and one structured log line per request answers the fourth.',
      'code': '''const request = require("supertest");
const { createApp } = require("../app");

const fakeOrders = {
  byId: async (id) => (id === "1" ? { id: 1, status: "paid" } : null),
};

test("returns the order for its owner", async () => {
  const app = createApp({ orders: fakeOrders, db: {} });
  const res = await request(app).get("/orders/1").set("x-user-id", "7");
  expect(res.status).toBe(200);
  expect(res.body).toEqual({ id: 1, status: "paid" });
  expect(res.headers["x-request-id"]).toBeDefined();
});

test("a missing order is a 404, not a 500", async () => {
  const app = createApp({ orders: fakeOrders, db: {} });
  const res = await request(app).get("/orders/999").set("x-user-id", "7");
  expect(res.status).toBe(404);
  expect(res.body.error).toBe("not_found");
});

// the 3am questions, answered by one route:
//   GET /healthz -> { status: "ok", version: "8f2c1a9", uptime: 5123 }
// and by one log line per request, with the id the client can quote.''',
      'lang': 'js',
     },
     {
      'name': 'CORS and security headers',
      'body': "Two different mechanisms that both look like headers and solve different problems. CORS is the browser's rule about which origins may read a cross-origin response: the server answers with `Access-Control-Allow-Origin` and friends, and the browser enforces it. A preflight `OPTIONS` arrives before any request with a JSON body or an `Authorization` header, so the CORS middleware has to be mounted before the routes and before auth, or the preflight gets a 401 and the real request never happens. `credentials: true` cannot be combined with a wildcard origin, and the origin list is exact, scheme and port included. Security headers are the other half, and helmet sets the cheap ones: `X-Content-Type-Options`, a frame policy, a referrer policy, HSTS on HTTPS. The content policy is the one worth writing deliberately, because a `default-src 'self'` that breaks an analytics tag is a decision someone has to make rather than a default to inherit.",
      'code': '''const cors = require("cors");
const helmet = require("helmet");

// CORS before auth, or the preflight gets a 401 and the browser never sends the request
app.use(cors({
  origin: ["https://app.example.com", "http://localhost:5173"],   // exact, with the port
  credentials: true,                    // cookies; a wildcard origin is not allowed with this
  methods: ["GET", "POST", "PATCH", "DELETE"],
  allowedHeaders: ["content-type", "authorization", "idempotency-key"],
  exposedHeaders: ["x-request-id", "retry-after"],
  maxAge: 600,                          // cache the preflight for ten minutes
}));

app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'", "https://cdn.example.com"],
      imgSrc: ["'self'", "data:", "https://images.example.com"],
      connectSrc: ["'self'", "https://api.example.com"],
      frameAncestors: ["'none'"],
    },
  },
  hsts: { maxAge: 15552000, includeSubDomains: true },   // only meaningful over HTTPS
}));

// a preflight that fails looks like a network error in the browser and like nothing
// in the server log: log OPTIONS if you want to see it at all.''',
      'lang': 'js',
     },
     {
      'name': 'Rate limiting and abuse control',
      'body': 'A rate limiter in Express is a counter with a key and a window, and the design questions are the key and the store. The key is the identity you want to be fair between: an API key for machine clients, a user id for authenticated traffic, the IP for anonymous traffic, and never the IP alone for a service behind a proxy, where every request looks like it comes from the load balancer unless `trust proxy` is set. The store is memory by default, which is a per-process counter and therefore not a limit at all once there are four workers, so production uses Redis. Three details make it usable: `Retry-After` and the remaining count in the headers, so a well-behaved client backs off; a stricter limit on the login and password-reset routes, because those are the ones attacked; and a cost per route rather than one global number, because a search that fans out to three services is not the same unit of work as a health check.',
      'code': '''const rateLimit = require("express-rate-limit");
const RedisStore = require("rate-limit-redis");

// behind a load balancer, without this every request looks like it comes from the proxy
app.set("trust proxy", 1);

const store = () => new RedisStore({ sendCommand: (...args) => redis.call(...args) });

const general = rateLimit({
  windowMs: 60_000,
  limit: 120,
  standardHeaders: "draft-7",           // ratelimit-limit, ratelimit-remaining, ratelimit-reset
  legacyHeaders: false,
  store: store(),                       // shared across workers; memory is not a limit
  keyGenerator: (req) => req.user?.id || req.ip,
  handler: (req, res) => res.status(429).json({ error: "rate_limited", requestId: req.id }),
});

const login = rateLimit({
  windowMs: 15 * 60_000,
  limit: 10,                            // the route that gets attacked, limited harder
  store: store(),
  keyGenerator: (req) => req.body?.email || req.ip,
  handler: (req, res) => res.status(429).json({ error: "too_many_attempts" }),
});

app.use(general);
app.post("/auth/login", login, loginHandler);

// and the proxy in front should have its own coarse limit, so a flood is refused
// before it reaches node at all.''',
      'lang': 'js',
     },
     {
      'name': 'Static files, templating and the boundary between them',
      'body': "`express.static` serves a directory, and it is the right answer for assets and the wrong answer for anything that needs a check. Three settings decide whether it is safe and fast: `maxAge` and `immutable` for content-hashed filenames, so the browser caches them for a year; `etag` and `lastModified` for everything else, so a conditional request costs a 304 rather than a body; and `dotfiles: 'ignore'` so a stray `.env` in the directory is not served. Mounting it at a path rather than at the root keeps the API's routes unambiguous. Templating is the other half: a server-rendered page needs escaping on by default, which every engine does, and a Content-Security-Policy without `unsafe-inline` if you can, which means no inline scripts. For an API that also serves a single-page app, the fallback route has to come after the API routes and must not swallow a 404 that should be a JSON error.",
      'code': r'''// assets: hashed filenames, cached for a year, and dotfiles never served
app.use("/assets", express.static("public/assets", {
  maxAge: "1y",
  immutable: true,               // safe because the filename contains the hash
  etag: true,
  lastModified: true,
  dotfiles: "ignore",
}));

// API routes first, so they are never shadowed by the static or SPA fallback
app.use("/api", apiRouter);

// a single-page app: send index.html for a client route, but never for /api
app.get(/^\/(?!api\/).*/, (req, res, next) => {
  if (req.accepts("html") !== "html") return next();
  res.sendFile(path.join(__dirname, "public/index.html"));
});

app.use((req, res) => res.status(404).json({ error: "not_found", requestId: req.id }));

// the order is the design: static, then API, then the SPA fallback, then the 404.
// a fallback mounted first turns every typo in an API path into an HTML page.''',
      'lang': 'js',
     },
     {
      'name': 'Performance and clustering',
      'body': 'Express is single-threaded, so one process uses one core and any synchronous work in a handler blocks every other request. Three things follow, in order of effect. Run one process per core: the `cluster` module or, more usually, several containers behind a load balancer, because a single process on a sixteen-core box is using six percent of the machine. Never block the event loop: no `fs.readFileSync` in a handler, no `JSON.parse` of a ten-megabyte body, no synchronous crypto for password hashing, since a hundred milliseconds of blocking is a hundred milliseconds added to every concurrent request. And measure the thing that matters: p99 latency and event loop delay, not average CPU, because the loop delay is what tells you a handler is blocking. The tuning that rarely matters is Express itself; the router is not the bottleneck, and the JSON serialiser is only a problem at a scale where the response shape should change anyway.',
      'code': '''const cluster = require("node:cluster");
const os = require("node:os");
const { monitorEventLoopDelay } = require("node:perf_hooks");

if (cluster.isPrimary) {
  // one process per core; in a container, usually several replicas instead
  for (let i = 0; i < os.availableParallelism(); i += 1) cluster.fork();
  cluster.on("exit", (worker) => {
    console.error(JSON.stringify({ event: "worker_exit", pid: worker.process.pid }));
    cluster.fork();                      // replace it, and count it as a signal
  });
} else {
  const h = monitorEventLoopDelay({ resolution: 20 });
  h.enable();
  setInterval(() => {
    // the metric that catches a blocking handler before a user does
    console.log(JSON.stringify({ loop_p99_ms: h.percentile(99) / 1e6 }));
    h.reset();
  }, 15_000).unref();

  require("./server");                   // the app from the previous concepts
}

// and the blocking work that has to be avoided in a handler:
//   fs.readFileSync / JSON.parse of a huge body / bcrypt.hashSync / a tight loop
// move it to a worker thread, a queue, or the async API - never to the request path.''',
      'lang': 'js',
     },
     {
      'name': 'WebSockets alongside Express',
      'body': 'Express handles HTTP requests, and a WebSocket is an upgrade that leaves the request-response model behind, so the two live side by side rather than inside each other. The usual shape: an `http.Server` created from the Express app, a WebSocket server attached to it with a path, and an `upgrade` handler that authenticates before the handshake completes, because after it there is no cookie-based middleware running. Two operational facts. A socket holds a connection, so capacity is connections times memory per connection, not requests per second, and a process restart drops every one of them, which means a reconnect strategy on the client and a way for the server to resubscribe on behalf of the client. And fan-out across processes needs a broker: a map of sockets in one process only knows its own, so Redis pub/sub or Postgres LISTEN is what makes two instances behave like one.',
      'code': r'''const http = require("node:http");
const { WebSocketServer } = require("ws");
const app = require("./app");

const server = http.createServer(app);
const wss = new WebSocketServer({ noServer: true });

// authenticate before the handshake completes: there is no middleware after it
server.on("upgrade", (req, socket, head) => {
  const token = new URL(req.url, "http://localhost").searchParams.get("token");
  const user = verifyToken(token);
  if (!user) {
    socket.write("HTTP/1.1 401 Unauthorized\r\n\r\n");
    socket.destroy();
    return;
  }
  wss.handleUpgrade(req, socket, head, (ws) => {
    ws.user = user;
    wss.emit("connection", ws, req);
  });
});

const rooms = new Map();                 // room -> Set<WebSocket>, in this process only

wss.on("connection", (ws, req) => {
  const orderId = new URL(req.url, "http://localhost").pathname.split("/").pop();
  if (!rooms.has(orderId)) rooms.set(orderId, new Set());
  rooms.get(orderId).add(ws);

  ws.on("close", () => rooms.get(orderId).delete(ws));
  ws.on("error", () => ws.terminate());
});

// across instances this map is not enough: publish to Redis and let every instance
// forward to its own sockets, which is the only way two pods behave like one.
server.listen(process.env.PORT || 3000);''',
      'lang': 'js',
     },
     {
      'name': 'Alternatives: Fastify, Koa and when to leave Express',
      'body': "Express is the default because it is the oldest and the most documented, not because it is the fastest or the most modern. Fastify is the main alternative and the differences are concrete: a schema-first design where a JSON schema validates the request and serialises the response, which is faster than a generic serialiser and gives you documentation for free; first-class async handlers, so the rejection trap in this page does not exist; and an encapsulated plugin system where a plugin's hooks and decorators are scoped rather than global. Koa is smaller and promise-based, with a `ctx` object instead of separate request and response, and a middleware model that unwinds in both directions. The reason to migrate is usually one of three: throughput at a scale where the serialiser matters, a team that wants schema validation as a first-class feature, or an Express codebase where the middleware order has become unmaintainable. The reason not to is that Express works, has a package for everything, and a migration is a rewrite of the request layer with no product change.",
      'code': '''// the same route in Fastify: schema in, serialiser out, async handled for you
const fastify = require("fastify")({ logger: true });

const orderSchema = {
  body: {
    type: "object",
    required: ["items"],
    properties: {
      items: { type: "array", minItems: 1, items: { type: "object", required: ["sku", "qty"] } },
    },
    additionalProperties: false,
  },
  response: {
    201: { type: "object", properties: { id: { type: "integer" }, status: { type: "string" } } },
  },
};

fastify.post("/orders", { schema: orderSchema }, async (request, reply) => {
  const order = await orders.create(request.body);   // validated and typed by the schema
  reply.code(201).send({ id: order.id, status: order.status });
});

// the differences that decide a migration:
//   validation: a schema at the route, not a middleware library
//   serialisation: compiled from the response schema, faster than JSON.stringify
//   async: a rejected promise reaches the error handler, no wrapper needed
//   encapsulation: a plugin's hooks apply to its routes, not the whole app
fastify.listen({ port: 3000 });''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'An order endpoint that fails in five defined ways',
      'problem': 'A checkout endpoint takes a JSON body, creates an order, applies a coupon and charges a card. Today a bad body returns a 500 with a stack trace, an expired coupon returns a 500, and a duplicate submission creates two orders. Support has three different scripts for "the order did not go through".',
      'steps': [
       {
        'text': 'Define the body as a schema and the failures as a closed set, so the handler has one place to answer from.',
        'code': '''const Body = z.object({ items: z.array(Item).min(1), coupon: z.string().optional() })
type Failure = "invalid_body" | "coupon_expired" | "out_of_stock" | "payment_declined" | "duplicate"''',
       },
       {
        'text': 'Make the service return a discriminated result rather than throwing for expected failures.',
        'code': '''export async function createOrder(body, userId, idempotencyKey) {
  const existing = await repo.byKey(idempotencyKey)
  if (existing) return { kind: "duplicate", order: existing }
  const stock = await inventory.check(body.items)
  if (!stock.ok) return { kind: "out_of_stock", skus: stock.missing }
  const paid = await payments.charge(body, userId, idempotencyKey)
  if (!paid.ok) return { kind: "payment_declined", reason: paid.reason }
  return { kind: "created", order: await repo.insert(body, userId, idempotencyKey) }
}''',
       },
       {
        'text': 'Map each result to exactly one status code in the route, and let the error handler own only the unexpected.',
        'code': '''const STATUS = { invalid_body: 400, coupon_expired: 422, out_of_stock: 409, payment_declined: 402, duplicate: 200 }
router.post("/", wrap(async (req, res) => {
  const parsed = Body.safeParse(req.body)
  if (!parsed.success) return res.status(400).json({ error: "invalid_body", issues: parsed.error.issues })
  const r = await createOrder(parsed.data, req.user.id, req.get("Idempotency-Key"))
  return res.status(STATUS[r.kind]).json(r)
}))''',
       },
      ],
      'final': 'The endpoint now has one answer per failure, and the client can branch on the code instead of parsing prose. A retry with the same idempotency key returns the original order rather than charging twice. The error handler is left for genuine bugs, which is the only thing it should be for.',
     },
     {
      'title': 'A webhook receiver that survives retries and forgeries',
      'problem': 'A payment gateway posts events to your server. The first version read `req.body`, trusted it, and wrote a row. It broke in three ways: the signature check failed because the body had already been parsed, a retry after a timeout wrote the event twice, and a forged request from an unknown sender was processed like any other.',
      'steps': [
       {
        'text': 'Mount a raw body parser on this one route, before the JSON parser, because the signature is computed over the exact bytes.',
        'code': '''app.post("/webhooks/payments", express.raw({ type: "application/json" }), handler)
// and keep express.json() off this path, or the bytes are gone''',
       },
       {
        'text': 'Verify the signature against the raw bytes, and reject before doing anything else.',
        'code': '''const ok = stripe.webhooks.constructEvent(req.body, req.get("stripe-signature"), secret)
if (!ok) return res.status(400).json({ error: "bad_signature" })''',
       },
       {
        'text': 'Make the write idempotent on the event id, so a retry is a no-op rather than a second row.',
        'code': '''await db.query(
  "insert into payment_events (event_id, payload) values ($1, $2) on conflict (event_id) do nothing",
  [event.id, payload]
)''',
       },
       {
        'text': 'Acknowledge fast and do the slow work asynchronously, because the gateway times out in seconds and retries on a timeout.',
        'code': '''res.status(200).json({ received: true })   // then queue the job
await queue.add("payment_event", { eventId: event.id })''',
       },
      ],
      'final': 'The receiver answers in milliseconds, refuses anything unsigned, and is safe to receive the same event five times. The important detail is the ordering of the raw parser: it is the difference between a signature that verifies and one that never can.',
     },
     {
      'title': 'Auth that protects a route without leaking another user data',
      'problem': 'An API has a JWT login and three endpoints. A security review finds that any logged-in user can read any order by changing the id in the URL, that the token check runs inside each handler so two handlers forgot it, and that an expired token returns a 500 with a stack trace.',
      'steps': [
       {
        'text': 'Move verification into one middleware, mounted on the router that needs it.',
        'code': '''router.use(requireAuth)   // every route below is protected
router.get("/orders/:id", wrap(getOrder))''',
       },
       {
        'text': 'Put the ownership check in the query, so a wrong owner is indistinguishable from a missing row.',
        'code': '''const row = await db.oneOrNone("select * from orders where id = $1 and user_id = $2", [id, req.user.id])
if (!row) return res.status(404).json({ error: "not_found" })   // not 403: do not confirm it exists''',
       },
       {
        'text': 'Distinguish expiry from a bad token, so the client knows to refresh rather than to log out.',
        'code': '''} catch (e) {
  if (e.name === "TokenExpiredError") return res.status(401).json({ error: "token_expired" })
  return res.status(401).json({ error: "bad_token" })
}''',
       },
      ],
      'final': 'Every route under the router is authenticated by construction, ownership is enforced in SQL, and the client gets a code it can act on. The 404 instead of 403 is deliberate: a 403 confirms that an order with that id exists, which is information the caller has not earned.',
     },
     {
      'title': 'A shutdown that does not cut a payment in half',
      'problem': 'Deploys happen several times a day. Each one kills the container, and in-flight requests die with a reset connection. One payment ended up charged at the gateway and missing in the database, and the reconciliation took a day.',
      'steps': [
       {
        'text': 'Stop accepting new connections on SIGTERM, then let in-flight requests finish.',
        'code': '''const server = app.listen(port)
process.on("SIGTERM", () => server.close(done))''',
       },
       {
        'text': 'Close the pool after the last request, not before, or the finishing requests fail on a closed connection.',
        'code': 'async function done() { await pool.end(); process.exit(0) }',
       },
       {
        'text': 'Put a hard limit on the wait, so a stuck request cannot block a deploy forever.',
        'code': 'setTimeout(() => process.exit(1), 10_000).unref()',
       },
       {
        'text': 'Make the money path idempotent anyway, because shutdown ordering is a best effort and a crash can still land between two writes.',
        'code': 'await payments.charge({ idempotencyKey: `order:${orderId}` })',
       },
      ],
      'final': 'Deploys stop cutting requests, and the payment path is safe even when a process dies at the worst moment. Graceful shutdown is the cheap half of the fix. Idempotency is the half that holds when the process is killed with no warning at all.',
     },
    ],
    'mistakes': [
     {
      'title': 'An async handler that throws',
      'wrong': 'router.get("/x", async (req, res) => { throw new Error("boom") })',
      'right': 'router.get("/x", wrap(async (req, res) => { throw new Error("boom") }))',
      'why': 'Express 4 does not catch a rejected promise, so the request hangs until the client times out and the error handler never runs. Wrap every async handler, or move to Express 5 and verify it forwards rejections in your version.',
     },
     {
      'title': 'Sending a response and then continuing',
      'wrong': '''if (!order) res.status(404).json({ error: "not_found" })
res.json(order)''',
      'right': '''if (!order) return res.status(404).json({ error: "not_found" })
res.json(order)''',
      'why': 'res.json does not stop the function. Without the return the second call runs and Node throws ERR_HTTP_HEADERS_SENT, which surfaces as a 500 after a 404 was already sent, and the logs show the wrong cause.',
     },
     {
      'title': 'Error middleware registered before the routes',
      'wrong': '''app.use(errorHandler)
app.use("/orders", ordersRouter)''',
      'right': '''app.use("/orders", ordersRouter)
app.use(notFound)
app.use(errorHandler)''',
      'why': 'Middleware runs in registration order, so an error handler placed early only sees errors from what came before it. Every route error then falls through to the default handler, which returns an HTML stack trace.',
     },
     {
      'title': 'Trusting req.body because the type says so',
      'wrong': '''const { amount } = req.body as Order   // TypeScript, no check
await charge(amount)''',
      'right': '''const parsed = Body.safeParse(req.body)
if (!parsed.success) return res.status(400).json({ error: "invalid_body" })
await charge(parsed.data.amount)''',
      'why': 'A body is untrusted input. A type annotation is erased at runtime, so a string amount reaches the payment call and either throws deep inside or, worse, is coerced into a wrong number.',
     },
     {
      'title': 'No body limit and no request id',
      'wrong': 'app.use(express.json())   // unlimited, and nothing identifies the request',
      'right': '''app.use(requestId)
app.use(express.json({ limit: "100kb" }))''',
      'why': 'An unlimited JSON body is a one-request memory exhaustion. And without a request id in every log line, a support ticket that says "it failed at 3pm" cannot be traced to a single request among thousands.',
     },
    ],
    'interview': [
     {
      'q': 'Why does middleware order matter so much in Express?',
      'a': "Because each middleware only sees what ran before it: a body parser after a route means the route sees no body, CORS after auth means the preflight gets a 401, and an error handler before a router means that router's errors are never caught. The order I use is id, logger, body parser, auth, validation, routes, 404, error handler.",
     },
     {
      'q': 'An async handler throws and the request hangs. Why?',
      'a': 'Express 4 does not await the handler, so the rejected promise never reaches the error middleware. Express 5 forwards it. On 4 the fix is a wrapper that catches and calls next(err), applied once at the router rather than as a try/catch in every handler. The same hang comes from a forEach over async calls, which awaits none of them.',
     },
     {
      'q': 'What makes a function an error handler in Express?',
      'a': 'Four parameters, and being registered after the routes. It decides what the client sees (a stable envelope with a code and the request id, never a stack trace), what gets logged (once, with the id), and whether the response already started, in which case it delegates with next(err) because headers are already sent.',
     },
     {
      'q': 'Where does authorisation belong?',
      'a': "In the query, not in a comparison after the fetch. The middleware resolves the identity and attaches it, and the handler queries with the user id in the where clause, so another user's row and a missing row are both a 404. A role check is a separate middleware, so the two can be tested apart.",
     },
     {
      'q': 'Why is a rate limiter in process memory not a rate limiter?',
      'a': 'Because each process has its own counter, so with four workers the real limit is four times what you configured. It needs a shared store such as Redis, a key that identifies the client (API key, user id, and the IP only with trust proxy set correctly), and headers that tell the client when to back off.',
     },
     {
      'q': 'CORS: what has to be true for the browser to accept the response?',
      'a': 'The origin must match exactly, scheme and port included; the preflight must be answered before auth runs, or it gets a 401; and if credentials are used, the origin cannot be a wildcard. A failed preflight looks like a network error in the browser and like nothing in the server log unless OPTIONS is logged.',
     },
     {
      'q': 'A single Express process on a sixteen-core machine is slow. What do you do?',
      'a': 'Run one process per core, with cluster or, more usually, several containers behind a load balancer, because one process uses one core. Then look for blocking work in the handlers: a sync file read, a sync hash, a large JSON.parse. The metric that catches it is event loop delay, not average CPU.',
     },
     {
      'q': 'How do you serve a single-page app and an API from the same Express service?',
      'a': 'Static assets first with hashed filenames and a long max-age, then the API routes, then a fallback that sends index.html only when the request accepts HTML and the path is not under /api, then the JSON 404. A fallback mounted first turns every typo in an API path into an HTML page.',
     },
     {
      'q': 'How do you authenticate a WebSocket in Express?',
      'a': "On the server's upgrade event, before the handshake completes, because Express middleware does not run after it: read the token from the query or the cookie, verify it, and destroy the socket with a 401 if it fails. And remember that fan-out across processes needs a broker, since a map of sockets only knows its own process.",
     },
     {
      'q': 'When would you move from Express to Fastify?',
      'a': 'When throughput at the serialiser level matters, when the team wants schema validation as a first-class route feature with a compiled serialiser, or when the middleware order has become unmaintainable. Not for style: Express works and has a package for everything, and the migration is a rewrite of the request layer with no product change.',
     },
     {
      'q': 'How do you test an Express route?',
      'a': 'At the HTTP boundary with supertest against the exported app, with dependencies injected as fakes: no listener, no port, and assertions on status, body and headers rather than on internal calls. That is why app creation and listener startup are separate files.',
     },
     {
      'q': 'What does graceful shutdown require?',
      'a': 'On SIGTERM, stop accepting new connections, let in-flight requests finish, close the pool, then exit, with a hard deadline because some requests will never finish and the orchestrator will kill the process anyway. Without it, every deploy drops the requests that were in flight.',
     },
     {
      'q': 'What belongs in a service layer rather than a route handler?',
      'a': 'The business rules, with no req or res in the signature. A function that takes a request cannot be tested without one, and a service that returns a response object has put the HTTP status inside the business logic. The router translates; the service decides.',
     },
     {
      'q': 'What security headers are worth setting, and which one needs thought?',
      'a': 'The cheap ones helmet sets: nosniff, a frame policy, a referrer policy, HSTS on HTTPS. The content security policy is the one to write deliberately, because a default-src of self that breaks an analytics tag is a decision someone has to make, and a policy with unsafe-inline gives most of the protection away.',
     },
    ],
    'practice': [
     {
      'task': 'Build an orders API with one validated POST, one GET with ownership enforced in SQL, an error handler that returns a stable code plus a request id, and tests for the 400, 404 and 201 paths.',
      'good': 'No 500 in the tests, one place that decides a status code, and a curl that shows the request id in both the response and the log. A good answer also shows the hang you get from an unwrapped async handler before you add the wrapper.',
     },
     {
      'task': 'Write a webhook receiver for a real provider: raw body on that route only, signature verified, insert with on-conflict-do-nothing, 200 returned before the slow work starts.',
      'good': 'The same event delivered three times produces one row, a forged signature gets a 400, and the response time is under 50ms. The proof is a replay from the provider dashboard.',
     },
     {
      'task': 'Add graceful shutdown and a health check that queries the database, then deploy it and watch a rolling restart with a load test running.',
      'good': 'Zero reset connections during the deploy, in-flight requests completed, and the health check failing when the database is stopped. Screenshot the load test showing no errors across the restart.',
     },
    ],
    'next': [
     ('Express, routing guide', 'https://expressjs.com/en/guide/routing.html'),
     ('Express, error handling', 'https://expressjs.com/en/guide/error-handling.html'),
     ("Node.js, don't block the event loop", 'https://nodejs.org/en/learn/asynchronous-work/dont-block-the-event-loop'),
     ('Zod documentation', 'https://zod.dev/'),
    ],
}
