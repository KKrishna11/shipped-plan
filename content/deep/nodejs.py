# -*- coding: utf-8 -*-
"""Deep page: Node.js."""

PAGE = {
 'title': 'Node.js',
 'standfirst': 'Node runs JavaScript on a server with one thread and an event loop. That single fact explains its speed, its most spectacular outages, and why one slow function can take down every request.',
 'what': {
  'plain': 'Node.js is a runtime: the V8 engine plus a small set of APIs for files, network and processes, built around one event loop per process. Every request handler shares that loop, so anything that blocks it blocks everything. The rest of the platform is ordinary server engineering: config, HTTP, streams, errors, shutdown.',
  'picture': 'An API handles 400 requests a second on one process. A new endpoint resizes an image inline, which takes 700ms of CPU. During those 700ms, every other request waits, p99 latency goes from 80ms to 900ms, and health checks start failing. Moving the resize to a worker thread fixes both.',
  'aside': 'Node is excellent at many concurrent connections doing small amounts of work. It is bad at one request doing a lot of work, which is why worker threads and queues exist and why "just add async" does not help a CPU-bound function.',
 },
 'why': {
  'problem': 'A student who can only write browser JavaScript cannot build the thing that makes a project real: an API with a database, auth, uploads and a deploy. Node lets one language cover both sides, and it is the runtime behind most small products a graduate will join.',
  'before': 'Before Node, a server that handled 10,000 idle connections needed 10,000 threads, and threads are expensive. An event loop with non-blocking I/O made that cheap, which is why the same era produced real-time apps, chat, and the single-page app with an API behind it.',
  'aside': 'The trade has not changed: you get cheap concurrency and you take on the responsibility of never blocking the loop. Almost every Node incident is that bill arriving.',
 },
 'concepts': [
  {'name': 'One thread, one event loop, and what blocks it',
   'body': 'Your JavaScript runs on one thread. I/O (network, files, DNS) is handed to libuv, which uses the operating system or a thread pool and queues the callback when it finishes. The loop drains microtasks, then runs ready callbacks. Anything CPU-bound in your code, a big JSON parse, an image resize, a tight loop over a million rows, stops the loop for its whole duration, and every request waits.',
   'code': 'import http from "node:http";\nimport crypto from "node:crypto";\n\nhttp.createServer((req, res) => {\n  if (req.url === "/hash") {\n    // 700ms of CPU on the same thread as every other request\n    const out = crypto.pbkdf2Sync("pw", "salt", 600000, 32, "sha512");\n    return res.end(out.toString("hex"));\n  }\n  res.end("ok");\n}).listen(3000);\n\n// symptom: one slow endpoint, and /health starts timing out too\n// fix: move the CPU work to a worker thread or a separate service'},
  {'name': 'Modules, package.json and the lockfile',
   'body': 'A project is a package.json (name, scripts, dependencies, engines) plus a lockfile that pins the exact tree. ES modules use `import`/`export` and are the modern default; CommonJS uses `require`. `dependencies` ship to production, `devDependencies` do not. A caret range accepts minor upgrades, which is convenient and occasionally how a build breaks on a Tuesday.',
   'code': '{\n  "type": "module",\n  "engines": { "node": ">=22" },\n  "scripts": { "start": "node src/server.js", "dev": "node --watch src/server.js" },\n  "dependencies": { "express": "^5.1.0" },\n  "devDependencies": { "vitest": "^3.0.0" }\n}\n\n// ESM\nimport express from "express";\n\nexport function routes(app) {\n  app.get("/healthz", (req, res) => res.json({ ok: true }));\n  return app;\n}\n\n// commit the lockfile, and install with it in CI\n// npm ci  (not npm install) so the build is the tree you tested'},
  {'name': 'Config and secrets at boot',
   'body': 'Configuration comes from the environment, is validated once at startup, and the process refuses to start if something required is missing. That turns a runtime error three hours later into a crash on deploy, which is the cheapest possible failure. Secrets never live in the repo: they arrive as environment variables or are fetched from a secret manager at boot.',
   'code': 'function config() {\n  const need = ["DATABASE_URL", "JWT_SECRET", "PORT"];\n  const missing = need.filter((k) => !process.env[k]);\n  if (missing.length) throw new Error(`missing env: ${missing.join(", ")}`);\n  return {\n    db: process.env.DATABASE_URL,\n    jwt: process.env.JWT_SECRET,\n    port: Number(process.env.PORT),\n    nodeEnv: process.env.NODE_ENV ?? "development",\n  };\n}\nexport const cfg = config();       // fail fast, once\n\n// never branch on NODE_ENV to choose a key that is committed in the source'},
  {'name': 'HTTP servers and middleware',
   'body': 'A Node HTTP server is a function of request and response. Frameworks add routing and middleware: functions that run in order, can end the request, or pass it on with `next()`. The order is the design. Error handling is middleware too, and it only catches what reaches it, so async errors need to be passed to `next` or thrown inside a handler the framework wraps.',
   'code': 'import express from "express";\nconst app = express();\n\napp.use(express.json({ limit: "100kb" }));      // bound the body\napp.use(requestId);                             // attach an id for logs\napp.get("/orders/:id", async (req, res, next) => {\n  try {\n    const order = await db.orders.find(req.params.id);\n    if (!order) return res.status(404).json({ error: "not found" });\n    res.json(order);\n  } catch (err) { next(err); }                  // async errors need this\n});\n\napp.use((err, req, res, next) => {              // last, four arguments\n  req.log.error({ err });\n  res.status(err.status ?? 500).json({ error: "internal" });\n});'},
  {'name': 'Streams and buffers: the upload that kills the process',
   'body': 'A buffer holds bytes in memory; a stream moves them in chunks. Reading a 200MB upload into memory with `req.body` or `fs.readFile` allocates 200MB per concurrent request, so ten users take down the process. Streams with backpressure keep memory flat: pipe the request to a file or to object storage, with a size limit and a timeout.',
   'code': 'import { pipeline } from "node:stream/promises";\nimport { createWriteStream } from "node:fs";\n\napp.post("/upload", async (req, res) => {\n  let bytes = 0;\n  req.on("data", (c) => { bytes += c.length; if (bytes > 50e6) req.destroy(); });\n  await pipeline(req, createWriteStream(`/tmp/${req.headers["x-file-id"]}`));\n  res.json({ ok: true, bytes });\n});\n\n// for object storage, pipe through the SDK upload stream instead of buffering\n// and always set a body limit on the JSON parser: express.json({ limit: "100kb" })'},
  {'name': 'Errors and the process lifecycle',
   'body': 'A rejected promise nobody awaited is an unhandled rejection, and in modern Node it terminates the process by default. That is correct: an unknown state should not keep serving. What you control is how it ends: a handler that logs, stops accepting new connections, finishes in-flight requests, closes the database pool, then exits with a non-zero code so the supervisor restarts it.',
   'code': 'process.on("unhandledRejection", (err) => {\n  console.error("unhandled rejection", err);\n  shutdown(1);                        // log, then die on purpose\n});\n\nasync function shutdown(code = 0) {\n  server.close();                     // stop accepting new connections\n  await Promise.race([\n    new Promise(r => server.on("close", r)),\n    new Promise(r => setTimeout(r, 10_000)),   // do not hang forever\n  ]);\n  await db.end();\n  process.exit(code);\n}\nprocess.on("SIGTERM", () => shutdown(0));'},
  {'name': 'Scaling: workers, clusters and what has to move out',
   'body': 'One process uses one core. `cluster` forks several processes behind one port, which is fine for an HTTP API with no in-process state. `worker_threads` runs CPU-heavy code off the main loop inside the same process. Neither fixes shared state: sessions, rate limits and job locks belong in Redis or the database, because the next request may land on a different process.',
   'code': '// cluster: one process per core, sharing the port\nimport cluster from "node:cluster";\nimport { availableParallelism } from "node:os";\n\nif (cluster.isPrimary) {\n  for (let i = 0; i < availableParallelism(); i++) cluster.fork();\n} else {\n  startServer();          // each worker runs its own event loop\n}\n\n// worker thread for CPU work\nimport { Worker } from "node:worker_threads";\nconst out = await new Promise((resolve, reject) => {\n  const w = new Worker("./resize.js", { workerData: { path } });\n  w.once("message", resolve); w.once("error", reject);\n});'},
  {'name': 'Operating it: health, logs, timeouts, pools',
   'body': 'A service in production needs four things that a tutorial never mentions: a health endpoint that says whether it can serve, structured logs with a request id, a timeout on every outbound call, and a bounded connection pool. Without the timeout, one slow dependency holds sockets and file descriptors until the process runs out; without the pool, a traffic spike opens hundreds of connections and the database refuses them.',
   'code': 'import pino from "pino";\nexport const log = pino({ level: process.env.LOG_LEVEL ?? "info" });\n\napp.get("/healthz", async (req, res) => {\n  try { await db.query("select 1"); res.json({ ok: true }); }\n  catch { res.status(503).json({ ok: false }); }\n});\n\n// every outbound call gets a timeout\nconst res = await fetch(url, { signal: AbortSignal.timeout(3000) });\n\n// and a bounded pool\nconst pool = new Pool({ connectionString: cfg.db, max: 10, idleTimeoutMillis: 30_000 });'}],
 'worked': [
  {'title': 'The endpoint that froze the whole API',
   'problem': 'An API serves 400 requests a second with p99 at 90ms. A new PDF-generation endpoint takes 700ms of CPU per call, and after it ships every other endpoint starts timing out at peak.',
   'steps': [
    {'text': 'Confirm the diagnosis with a measurement, not a guess: event loop lag while the endpoint is being hit.',
     'code': 'import { monitorEventLoopDelay } from "node:perf_hooks";\nconst h = monitorEventLoopDelay({ resolution: 10 }); h.enable();\nsetInterval(() => log.info({ p99ms: h.percentile(99) / 1e6 }), 5000);\n// before: 3ms. while generating PDFs: 700ms'},
    {'text': 'Move the CPU work to a worker thread, so the main loop only waits for a message.',
     'code': '// pdf.worker.js\nparentPort.on("message", async ({ html }) => {\n  parentPort.postMessage(await renderPdf(html));\n});\n\n// in the handler\nconst pdf = await runInWorker("./pdf.worker.js", { html });'},
    {'text': 'Bound the concurrency, because ten worker threads on four cores is the same problem in a different place.',
     'code': 'const queue = new PQueue({ concurrency: 2 });\nconst pdf = await queue.add(() => runInWorker("./pdf.worker.js", { html }));'},
    {'text': 'Re-measure the same way, and check the p99 of the unrelated endpoints, which is what actually broke.',
     'code': '// loop lag back to 4ms; /orders p99 90ms -> 95ms; PDF p99 1.9s -> 2.1s (accepted)'}],
   'final': 'A diagnosis measured with event loop lag, the work moved off the loop, concurrency bounded, and the unrelated endpoints verified back at their old latency.'},
  {'title': 'Uploads that stop taking the process down',
   'problem': 'A file upload endpoint uses `express.json()` and buffers each file in memory. At 20 concurrent 100MB uploads the container is OOM-killed, and the retry storm makes it worse.',
   'steps': [
    {'text': 'Stop parsing file bodies as JSON, and set a hard limit on the JSON parser for the rest of the API.',
     'code': 'app.use(express.json({ limit: "100kb" }));     // everything except uploads'},
    {'text': 'Stream the upload to a temporary file with a size cap, counting bytes as they arrive.',
     'code': 'let bytes = 0;\nreq.on("data", c => { bytes += c.length; if (bytes > 50e6) req.destroy(); });\nawait pipeline(req, createWriteStream(tmp));'},
    {'text': 'Stream the file from disk to object storage rather than reading it back into memory.',
     'code': 'await pipeline(createReadStream(tmp), s3UploadStream);'},
    {'text': 'Add a request timeout and clean up the temp file in a finally block, so a failed upload leaves nothing behind.',
     'code': 'const ctl = new AbortController();\nconst timer = setTimeout(() => ctl.abort(), 30_000);\ntry {\n  await pipeline(req, createWriteStream(tmp), { signal: ctl.signal });\n} finally {\n  clearTimeout(timer);\n  await rm(tmp, { force: true });\n}'},
    {'text': 'Load test it: twenty concurrent 100MB uploads with memory flat instead of climbing.',
     'code': '// RSS stays near 180MB; previously it crossed 2GB and was killed'}],
   'final': 'Uploads that cost constant memory per request, fail fast above a limit, and leave no temp files behind.'},
  {'title': 'Graceful shutdown, so deploys stop dropping requests',
   'problem': 'Every deploy produces a burst of 502s. The container gets SIGTERM, Node exits immediately, and requests in flight are cut off mid-response.',
   'steps': [
    {'text': 'On SIGTERM, stop accepting new connections first, and tell the load balancer you are going away.',
     'code': 'process.on("SIGTERM", async () => {\n  server.close();                 // no new connections\n  await sleep(2000);              // let the LB notice\n  await drain();\n});'},
    {'text': 'Wait for in-flight requests with a ceiling, so a stuck request cannot block the deploy forever.',
     'code': 'await Promise.race([once(server, "close"), sleep(10_000)]);'},
    {'text': 'Close the database pool and any queues, then exit with code 0 for a clean stop.',
     'code': 'await db.end(); await queue.close(); process.exit(0);'},
    {'text': 'Prove it: run a load test and deploy underneath it, then count non-200 responses.',
     'code': '// before: 340 x 502 during deploy\n// after: 0 x 502, 12 requests retried by the client and succeeded'}],
   'final': 'Deploys that are invisible to users, with a shutdown that is bounded in time and verified under load.'},
  {'title': 'The memory leak nobody could reproduce',
   'problem': 'A service\'s memory climbs about 40MB an hour and the container is restarted nightly. Nothing in the code obviously holds data.',
   'steps': [
    {'text': 'Take two heap snapshots an hour apart and compare the retained sizes by constructor.',
     'code': 'node --inspect=0.0.0.0:9229 src/server.js\n// Chrome devtools -> Memory -> take snapshot, wait, take another, compare'},
    {'text': 'Find the object that grows: a module-level cache keyed by user id, added on every request and never evicted.',
     'code': 'const cache = new Map();        // grows forever\nexport function getUser(id) { if (!cache.has(id)) cache.set(id, fetchUser(id)); return cache.get(id); }'},
    {'text': 'Bound it with a size limit and a TTL, or move it to Redis if it must be shared between processes.',
     'code': 'import { LRUCache } from "lru-cache";\nconst cache = new LRUCache({ max: 5000, ttl: 60_000 });'},
    {'text': 'Watch the same metric after the fix: resident memory should plateau rather than climb.',
     'code': '// before: +40MB/hour. after: flat at 210MB for 48 hours'}],
   'final': 'A leak found by comparison rather than intuition, bounded by construction, and confirmed with the metric that revealed it.'}],
 'mistakes': [
  {'title': 'Doing CPU work inside a request handler',
   'wrong': 'app.get("/report", (req, res) => { const rows = heavyAggregate(allRows); res.json(rows); });',
   'right': 'move it to a worker thread, or to a job queue with a status endpoint',
   'why': 'The handler runs on the same thread as every other request, so the loop is blocked for the whole computation and unrelated endpoints time out. You find it as one slow route dragging down p99 everywhere, and as event loop lag climbing in your metrics. Measure the lag, move the work off the loop with worker_threads for short tasks or a queue for long ones, and bound the concurrency so the workers do not simply move the problem.'},
  {'title': 'Leaving promises unhandled',
   'wrong': 'app.post("/pay", (req, res) => { chargeCard(req.body); res.json({ ok: true }); });',
   'right': 'await the call inside try/catch, and return 500 on failure',
   'why': 'A floating promise rejects into nowhere, the response says ok, and the failure appears later as an unhandled rejection that kills the process or, worse, is silently swallowed. You find it as customers charged with no order, or a process that restarts with no log explaining why. Await every promise on a request path, attach a catch where you deliberately fire and forget, and let unhandled rejections terminate the process so the supervisor restarts a known-bad state.'},
  {'title': 'Buffering large bodies in memory',
   'wrong': 'app.use(express.json({ limit: "50mb" }));   // for every route, including uploads',
   'right': 'a small JSON limit, and streams with a byte cap for uploads',
   'why': 'A buffer per request multiplies by concurrency: twenty 100MB uploads is 2GB of resident memory and an OOM kill that looks like a random restart. You find it in the container memory graph spiking with upload traffic. Stream to disk or to object storage, cap the bytes as they arrive, and set a request timeout so a slow upload cannot hold a socket forever.'},
  {'title': 'Putting secrets in the repo or the image',
   'wrong': 'const JWT_SECRET = "dev-secret-123";        // committed, then reused in prod',
   'right': 'environment variables validated at boot, or a secret manager fetched at startup',
   'why': 'A secret in the repository is in the history forever, in every clone, and in any image built from it. You find it when a key appears in a public fork or a scan. Load config from the environment, validate it once at boot so a missing value fails the deploy rather than the request, and rotate anything that has ever been committed.'},
  {'title': 'Calling a dependency with no timeout',
   'wrong': 'const res = await fetch("https://partner.example/api");',
   'right': 'await fetch(url, { signal: AbortSignal.timeout(3000) })',
   'why': 'Without a timeout a hung dependency holds a socket and a request slot indefinitely, and under load the process runs out of file descriptors while waiting on something that will never answer. You find it as a service that is "up" but stops responding during a partner incident. Put a timeout on every outbound call, retry only idempotent ones with backoff, and add a circuit breaker when a dependency is known to fail.'}],
 'interview': [
  {'q': 'What makes Node good at many connections and bad at heavy computation?',
   'a': 'One thread runs your JavaScript and an event loop multiplexes I/O, so thousands of idle connections cost almost nothing. The same single thread means any CPU-bound work blocks every other request for its duration, which is why heavy work goes to worker threads or a queue.'},
  {'q': 'What is event loop lag and why do you monitor it?',
   'a': 'It is how late the loop is in running its next callback. If the loop is delayed, everything is delayed, so lag is the earliest signal that something is blocking the thread. I monitor p99 lag and alert before latency dashboards notice.'},
  {'q': 'ESM or CommonJS?',
   'a': 'ESM for new code: static imports, top-level await, and the same syntax as the browser. CommonJS still exists in older packages and in tooling, so I know both, but I do not mix them in one file. The package.json type field decides which a .js file is.'},
  {'q': 'How do you handle errors in an Express app?',
   'a': 'Sync errors are caught by the framework; async errors must be passed to next() or thrown inside a wrapper the framework handles. A single error middleware at the end logs with a request id and returns a generic message, never a stack trace. Unhandled rejections terminate the process on purpose.'},
  {'q': 'Streams versus buffers?',
   'a': 'A buffer is the whole payload in memory; a stream is chunks with backpressure. For uploads, downloads and large files I stream, because memory per request stays constant. For small JSON bodies a buffer is simpler and fine, as long as the limit is set.'},
  {'q': 'What happens on SIGTERM during a deploy?',
   'a': 'A well-behaved service stops accepting new connections, waits briefly for the load balancer to notice, drains in-flight requests with a time ceiling, closes the database pool and exits 0. Without that, every deploy drops requests and the error budget pays for it.'},
  {'q': 'Cluster or worker_threads?',
   'a': 'cluster forks processes, one per core, each with its own memory, which suits an HTTP API with no in-process state. worker_threads shares the process and is for CPU-heavy tasks off the main loop. Neither shares state, so sessions and rate limits move to Redis or the database.'},
  {'q': 'How do you debug a memory leak in Node?',
   'a': 'Take heap snapshots an hour apart and compare retained sizes by constructor, then find the collection that grows: an unbounded cache, a listener added per request, or a buffer kept in a closure. Fix by bounding it with a size and TTL, and watch resident memory flatten.'},
  {'q': 'Why do outbound calls need timeouts and pools?',
   'a': 'A hung call without a timeout holds a socket until the process runs out of file descriptors, and an unbounded pool opens connections until the database refuses them. Timeouts plus a bounded pool turn a dependency incident into slow requests rather than an outage.'},
  {'q': 'How would you run background work in a Node service?',
   'a': 'Not in the request handler and not in the same process if it is long. A queue with a worker process: the request enqueues a job and returns an id, the worker processes it, and the client polls or gets a webhook. That gives retries, visibility and a separate scaling story.'}],
 'practice': [
  {'task': 'Build an endpoint that does 700ms of CPU work, measure event loop lag with and without a worker thread, and report both numbers.',
   'good': 'Lag measured with perf_hooks, the work moved to a worker with bounded concurrency, and unrelated endpoints re-measured. A good answer says what would have happened under 100 concurrent requests.'},
  {'task': 'Write an upload endpoint that streams to disk with a byte limit and a timeout, then load test twenty concurrent 100MB uploads.',
   'good': 'Memory flat under load, oversized uploads rejected, temp files cleaned up, and a log line per upload with the byte count. A good answer compares it with the buffered version.'},
  {'task': 'Implement graceful shutdown and prove it with a deploy under load.',
   'good': 'No new connections after SIGTERM, in-flight requests finished, pool closed, exit 0, and a load test showing zero 5xx during the deploy. A good answer states the drain timeout and why.'}],
 'next': [
  ('Node.js documentation', 'https://nodejs.org/docs/latest/api/'),
  ('Node.js, the event loop, timers and nextTick', 'https://nodejs.org/en/learn/asynchronous-work/event-loop-timers-and-nexttick'),
  ('Node.js, worker threads', 'https://nodejs.org/api/worker_threads.html'),
  ('Node.js best practices', 'https://github.com/goldbergyoni/nodebestpractices'),
 ],
}

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "Promises, microtasks and the order things actually run",
  "body": "An await pauses the function and resumes it from the microtask queue, after the current synchronous block and before the next timer or I/O callback. Every then, catch and queueMicrotask lands in that same queue, and the loop drains it completely before moving on, so a microtask that queues another microtask can starve timers and I/O. Promise.all rejects as soon as one input rejects; allSettled waits for every one and reports each outcome; a promise nobody handles becomes an unhandled rejection and, by default, terminates the process. Knowing the order is how you explain a log that looks out of sequence.",
  "code": 'console.log("1 sync");\n\nsetTimeout(() => console.log("5 timer"), 0);\n\nPromise.resolve().then(() => console.log("3 microtask"));\nqueueMicrotask(() => console.log("4 microtask"));\n\nconsole.log("2 sync");\n// 1 sync, 2 sync, 3 microtask, 4 microtask, 5 timer\n\nasync function load() {\n  console.log("a");        // the body runs synchronously until the first await\n  await null;              // pauses here; the rest resumes as a microtask\n  console.log("c");\n}\n\nload();\nconsole.log("b");\n// a, b, c: c resumes only after the synchronous block and the queue above\n\nconst results = await Promise.allSettled([\n  Promise.resolve("ok"),\n  Promise.reject(new Error("upstream 500")),\n]);\nconsole.log(results.map((r) => r.status));   // [\'fulfilled\', \'rejected\']'},
 {"name": "EventEmitter: the callback contract",
  "body": "Most of Node's core objects are emitters: a server emits request, a socket emits data and close, a stream emits error. on adds a listener, once adds one that removes itself after the first call, off removes it, and emit calls the listeners synchronously in the order they were added. An error event with no listener throws, which is why every emitter you own should have one. A listener holds whatever its closure captures, so a listener added per request without removal keeps every response alive: that is a memory leak, and the MaxListenersExceededWarning at eleven listeners is Node telling you about it.",
  "code": r'''import { EventEmitter } from "node:events";

class Orders extends EventEmitter {
  place(order) {
    this.emit("placed", order);
  }
}

const orders = new Orders();
orders.on("error", (err) => console.error("order failed:", err.message));

function onPlaced(order) {
  console.log("email for", order.id);
}

orders.on("placed", onPlaced);
orders.once("placed", (o) => console.log("first order only:", o.id));

orders.place({ id: 1 });
orders.place({ id: 2 });

console.log("listeners:", orders.listenerCount("placed"));   // 1
orders.off("placed", onPlaced);
console.log("listeners:", orders.listenerCount("placed"));   // 0

orders.emit("error", new Error("card declined"));'''},
 {"name": "Files and paths: fs/promises and the write that is atomic",
  "body": "fs/promises returns promises, so it composes with await; the sync calls block the loop for the whole read or write, which is fine at boot and wrong per request. Build paths with path.join, never string concatenation, and in an ES module there is no __dirname: derive it from import.meta.url with fileURLToPath. A write that must not leave a half file behind goes to a temporary name in the same directory and is then renamed, which is atomic on one filesystem, so a reader sees the old file or the new one and never a truncated one. Branch on the error code, ENOENT, EACCES, not on the message.",
  "code": r'''import { readFile, writeFile, rename, mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));   // ESM has no __dirname

async function readConfig(name) {
  const file = path.join(here, "config", name);
  try {
    return JSON.parse(await readFile(file, "utf8"));
  } catch (err) {
    if (err.code === "ENOENT") return {};
    throw err;
  }
}

async function saveConfig(name, value) {
  const dir = path.join(here, "config");
  await mkdir(dir, { recursive: true });
  const file = path.join(dir, name);
  const tmp = file + ".tmp";
  await writeFile(tmp, JSON.stringify(value, null, 2));
  await rename(tmp, file);          // atomic: old file or new file, never half
}

await saveConfig("app.json", { port: 3000 });
console.log(await readConfig("app.json"));'''},
 {"name": "child_process: spawn, exec and the shell",
  "body": "spawn runs a program with an argument array and no shell, streams its output and gives you the exit code and signal. exec runs a command string through a shell, buffers the output, and is where a variable becomes command injection. execFile is the middle ground: no shell, buffered output, a callback. Use spawn for long output or a long-running child, execFile for a short command with arguments, and never exec with a string a user influenced. Handle all three outcomes, error, non-zero exit and signal, and kill your children during shutdown so a deploy does not leave them orphaned.",
  "code": r'''import { execFile, spawn } from "node:child_process";
import { promisify } from "node:util";

const run = promisify(execFile);

// no shell: a filename with a semicolon is just a filename
const { stdout } = await run("ls", ["-1", "/tmp"]);
console.log("entries:", stdout.split("\n").filter(Boolean).length);

// a stream, for output you cannot hold in memory
const child = spawn("node", ["--version"]);
child.stdout.on("data", (chunk) => process.stdout.write(chunk));
child.stderr.on("data", (chunk) => process.stderr.write(chunk));

const code = await new Promise((resolve, reject) => {
  child.on("error", reject);
  child.on("close", resolve);
});
console.log("exit code", code);'''},
 {"name": "Security holes that are specific to Node",
  "body": "A JSON body can carry a __proto__ or constructor key, so merging it into an object can change behaviour somewhere else: that is prototype pollution, and the fix is to pick known keys instead of merging. A regular expression built from user input can hang the single thread, which is ReDoS. eval, new Function and vm with user input are remote code execution. Your dependency tree is code you run with your privileges, so pin it, audit it, and do not install a package you cannot explain. Set the standard headers, limit the body size, validate at the edge, and never branch on NODE_ENV to pick a secret that is committed.",
  "code": r'''import express from "express";

const app = express();
app.use(express.json({ limit: "100kb" }));      // a bound on the body

// copy only the keys you expect: a merge would carry __proto__ through
function pick(body, keys) {
  const out = {};
  for (const key of keys) {
    if (Object.hasOwn(body, key)) out[key] = body[key];
  }
  return out;
}

app.post("/users", (req, res) => {
  const input = pick(req.body, ["email", "name"]);
  if (typeof input.email !== "string" || !input.email.includes("@")) {
    return res.status(422).json({ error: "invalid email" });
  }
  return res.status(201).json({ user: input });
});

app.listen(3000);'''},
 {"name": "Testing a service: node:test and a real request",
  "body": "Inject what a handler depends on, a db object, a clock, an HTTP client, so a test can pass a fake without mocking a module system. Then test the route over a real request on port 0, because the status code and the JSON body are the contract a client sees. node:test and node:assert are built in, so a small service needs no test framework; supertest is only worth adding when you want a fluent request API. Cover the error path and the empty case, not only the happy response, because that is what breaks in production.",
  "code": r'''import express from "express";
import test from "node:test";
import assert from "node:assert/strict";

// in a project this lives in src/app.js and the test imports it
function createApp(db) {
  const app = express();
  app.get("/orders/:id", async (req, res, next) => {
    try {
      const order = await db.findOrder(req.params.id);
      if (!order) return res.status(404).json({ error: "not found" });
      return res.json(order);
    } catch (err) {
      return next(err);
    }
  });
  return app;
}

// run with: node --test app.test.js
test("404 for a missing order", async () => {
  const db = { findOrder: async () => null };
  const server = createApp(db).listen(0);
  const { port } = server.address();
  const res = await fetch(`http://127.0.0.1:${port}/orders/42`);
  assert.equal(res.status, 404);
  assert.deepEqual(await res.json(), { error: "not found" });
  server.close();
});'''},
 {"name": "Memory: what leaks, and how to see it",
  "body": "V8 frees what nothing references, so a leak is a reference you did not mean to keep: a module-level Map used as a cache, a listener added per request, a closure captured by an interval, an unbounded queue. The signal is heapUsed that keeps climbing after a full garbage collection while traffic is flat. Take two heap snapshots under real traffic and compare them by retained size, which points at the object holding the rest. A cache with no bound is a leak with a friendly name, so cap it or use an LRU, and clear timers when the thing they belong to goes away.",
  "code": r'''import v8 from "node:v8";

// node --expose-gc --inspect server.js
// snapshot before the traffic that grows memory, and again after it
console.log(v8.writeHeapSnapshot("/tmp/before.heapsnapshot"));
console.log(v8.writeHeapSnapshot("/tmp/after.heapsnapshot"));

// the numbers to watch: heapUsed should come back down after a collection
setInterval(() => {
  const { heapUsed, heapTotal, rss, external } = process.memoryUsage();
  console.log({
    heapUsedMb: Math.round(heapUsed / 1e6),
    heapTotalMb: Math.round(heapTotal / 1e6),
    rssMb: Math.round(rss / 1e6),
    externalMb: Math.round(external / 1e6),
  });
}, 10_000).unref();'''},
 {"name": "Outbound calls: timeouts, pools and partial failure",
  "body": "fetch has no whole-exchange timeout you can rely on, so pass AbortSignal.timeout and treat the abort as a failure rather than something to retry forever. A 500 is not an exception in fetch: check res.ok, or you will parse an error page as JSON. Promise.allSettled lets one dead dependency degrade part of a page instead of failing all of it. Connections are reused by the global agent, which is what you want, but cap concurrency per origin so one slow dependency cannot take every socket and every pending request with it.",
  "code": r'''async function getJson(url, ms = 3000) {
  const res = await fetch(url, { signal: AbortSignal.timeout(ms) });
  if (!res.ok) throw new Error(`upstream ${res.status} for ${url}`);
  return res.json();
}

const results = await Promise.allSettled([
  getJson("https://example.com"),
  getJson("https://example.org"),
]);

for (const r of results) {
  if (r.status === "fulfilled") console.log("ok", r.value.url ?? r.value);
  else console.log("failed", r.reason.message);
}'''},
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {"title": "Awaiting one request at a time in a loop",
  "wrong": "const out = [];\nfor (const id of ids) {\n  const res = await fetch(`${base}/${id}`);\n  out.push(await res.json());\n}",
  "right": "const out = await Promise.all(\n  ids.map(async (id) => {\n    const res = await fetch(`${base}/${id}`);\n    return res.json();\n  })\n);",
  "why": "Each await waits for the previous round trip, so a hundred ids at 50ms each is five seconds with the loop doing nothing. Promise.all starts them together and waits once. Do not go unbounded either: a thousand sockets at once can exhaust file descriptors or trip a rate limit, so send them in chunks of ten or use a small pool."},
 {"title": "A listener added on every request",
  "wrong": "app.use((req, res, next) => {\n  bus.on(\"order:paid\", () => res.end(\"paid\"));   // added per request, never removed\n  next();\n});",
  "right": "app.use((req, res, next) => {\n  const onPaid = () => res.end(\"paid\");\n  bus.on(\"order:paid\", onPaid);\n  res.on(\"close\", () => bus.off(\"order:paid\", onPaid));\n  next();\n});",
  "why": "Every request adds a listener that closes over its response, so the emitter keeps every response object alive after the request is over. Memory grows with traffic, the same handler runs many times per event, and Node prints MaxListenersExceededWarning at eleven listeners. Remove the listener when the request ends, or use once when one call is all you need."},
 {"title": "Passing a variable to exec",
  "wrong": "import { exec } from \"node:child_process\";\nexec(`convert ${filename} out.png`, done);",
  "right": "import { execFile } from \"node:child_process\";\nexecFile(\"convert\", [filename, \"out.png\"], done);",
  "why": "exec runs the string through a shell, so a filename containing a semicolon, a backtick or $( ) becomes a second command with your process's privileges. execFile passes an argument array with no shell, so the filename stays a filename. If you truly need a pipeline, build it from fixed parts, never from user input."},
])

PAGE["interview"].extend([
 {"q": "What runs first, a promise callback or a setTimeout?",
  "a": "The promise callback. It is a microtask and runs as soon as the current synchronous block ends; the timer is a macrotask and runs in a later loop iteration. The whole microtask queue drains before the next timer, which is why a chain of microtasks can delay a timer indefinitely."},
 {"q": "How do you stop a CPU-heavy task from blocking requests?",
  "a": "Move it off the main thread: a worker_thread for CPU work inside the same process, or a separate service or queue for something long. Splitting it into chunks with setImmediate keeps the loop breathing but does not make it fast. The symptom to name is that every endpoint slows down, not just the heavy one, because they share one thread."},
 {"q": "What is an EventEmitter, and what is special about the error event?",
  "a": "It is Node's callback registry: on adds a listener, emit calls them synchronously, once removes itself. An error event with no listener throws instead of being ignored, which is deliberate: an unhandled failure should be loud. Every emitter you own should have an error listener, and every listener you add per request should be removed when the request ends."},
 {"q": "How do you write a file so a crash cannot leave it half written?",
  "a": "Write to a temporary file in the same directory, then rename it over the target. rename is atomic within one filesystem, so a reader sees either the old file or the complete new one. Writing in place means a crash leaves a truncated file that looks valid."},
 {"q": "spawn or exec?",
  "a": "spawn when the output is large or the child runs for a while, because it streams and never builds a shell. execFile when you have a short command with arguments, since it buffers and still avoids the shell. exec only when you genuinely need shell features, and never with a string a user influenced, because that is command injection."},
 {"q": "How do you test an HTTP handler?",
  "a": "Inject its dependencies so the test can pass a fake db or client, then start the app on port 0 and make a real request, asserting on the status and body a client would see. node:test and node:assert are built in. Test the error and empty paths as well as the success path."},
 {"q": "How do you find a memory leak in a Node service?",
  "a": "Watch heapUsed after a forced collection under steady traffic: if it climbs, take two heap snapshots and diff them by retained size to find what is holding the objects. The usual causes are an unbounded cache, a listener added per request, a timer that is never cleared, and a closure that captures a request."},
 {"q": "How do you call a third-party API without letting it take your service down?",
  "a": "A timeout on every call, AbortSignal.timeout for fetch, a cap on concurrency per origin so it cannot consume every socket, a check on res.ok because a 500 is not an exception, and allSettled or a circuit breaker so a dead dependency degrades one part of the page instead of all of it."},
])

PAGE["next"].append(("The event loop, on its own page", "https://kkrishna11.github.io/shipped-plan/skill/event-loop/"))
