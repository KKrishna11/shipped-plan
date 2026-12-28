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
  {
   'name': 'One thread, one event loop, and what blocks it',
   'body': 'Your JavaScript runs on one thread. Network, file and DNS work is handed to libuv, which uses the operating system or a thread pool and queues the callback when it finishes. The loop drains the microtask queue, then runs whatever is ready, then polls again. Nothing else runs while your code runs, so anything CPU-bound, a big JSON.parse, an image resize, a tight loop over a million rows, stops the loop for its whole duration and every request waits behind it. That is not a performance detail, it is the availability model: one request can make the service unresponsive for everyone. The fixes are to move the work off the loop, with a worker thread or a separate service, to stream instead of buffering, or to bound the work so it cannot grow with input. The signal is event loop delay, which you can measure directly. The mistake it prevents is a 400ms p99 that nobody can explain until someone correlates it with the report endpoint, and the habit of calling an async function and assuming the loop is free. The listing blocks the loop on purpose and measures the timer that fired late because of it.',
   'code': 'import { createServer } from "node:http";\nimport { monitorEventLoopDelay } from "node:perf_hooks";\n\nconst histogram = monitorEventLoopDelay({ resolution: 10 });\nhistogram.enable();\n\nconst server = createServer((req, res) => {\n  if (req.url === "/report") {\n    const start = Date.now();\n    let sum = 0;\n    for (let i = 0; i < 2e7; i += 1) sum += i;   // CPU work on the only thread\n    res.end(`report took ${Date.now() - start} ms on the loop\\n`);\n    return;\n  }\n  res.end("ok\\n");\n});\n\nserver.listen(0, async () => {\n  const { port } = server.address();\n  const started = Date.now();\n\n  // a timer that should fire in 50ms, started before the blocking request\n  const timer = new Promise((resolve) =>\n    setTimeout(() => resolve(`timer fired ${Date.now() - started} ms late`), 50),\n  );\n\n  const [report, late] = await Promise.all([\n    fetch(`http://127.0.0.1:${port}/report`).then((res) => res.text()),\n    timer,\n  ]);\n\n  console.log(report.trim());\n  console.log(late);                       // the timer waits for the loop, not for 50ms\n  console.log("event loop p99 delay", Math.round(histogram.percentile(99) / 1e6), "ms");\n  server.close();\n});',
  },
  {
   'name': 'Modules, package.json and the lockfile',
   'body': 'A project is a package.json, which names the package, its scripts, its engine range and its dependencies, plus a lockfile that pins the exact tree that was installed. The lockfile is the part people skip and the part that makes a build reproducible: without it, a caret range can resolve to a newer minor on the deploy machine than the one you tested, which is how a Tuesday deploy breaks on code nobody changed. ES modules use import and export and are the default for new code; CommonJS uses require, and the two interop through createRequire and default exports. Dependencies ship to production, devDependencies do not, so a test runner or a compiler in the wrong list is either a bloated image or a crash at boot. Engines pins the Node version, which matters because a minor Node upgrade can change behaviour under you. The mistake it prevents is the module that resolves a local file named json.js instead of the standard library, and the build that works locally and fails in CI with a different tree. The listing checks the manifest and the lockfile agree before the process starts serving.',
   'code': '// run from a package directory: node boot-check.mjs\nimport { readFile } from "node:fs/promises";\n\nconst here = new URL("./", import.meta.url);\nconst pkg = JSON.parse(await readFile(new URL("package.json", here), "utf8"));\nconst lock = JSON.parse(await readFile(new URL("package-lock.json", here), "utf8"));\n\nfor (const key of ["name", "version", "engines", "dependencies"]) {\n  if (!(key in pkg)) throw new Error(`package.json is missing ${key}`);\n}\n\nconst wanted = Number(String(pkg.engines.node).replace(/[^0-9]/g, ""));\nconst running = Number(process.versions.node.split(".")[0]);\nif (running < wanted) throw new Error(`needs node ${wanted}, running ${process.versions.node}`);\n\nconst lockedRoot = lock.packages?.[""]?.dependencies ?? {};\nconst drifted = Object.keys(pkg.dependencies).filter((dep) => !(dep in lockedRoot));\nif (drifted.length > 0) throw new Error(`lockfile is stale for: ${drifted.join(", ")}`);\n\nconsole.log("ok", pkg.name, pkg.version, "| deps", Object.keys(pkg.dependencies).length,\n  "| node", process.versions.node);',
  },
  {
   'name': 'Config and secrets at boot',
   'body': 'Configuration comes from the environment, is read and validated once at startup, and the process refuses to start if something required is missing or malformed. That turns a failure three hours later, on the first request that needed the value, into a failure on deploy, which is the cheapest place to find it and the one where a rollback is still easy. Validate the shape as well as the presence: a PORT that is not a number, a secret shorter than the signing library accepts, a URL without a scheme. Freeze the result so nothing can reassign it later, and pass the config object into the things that need it instead of reading process.env in twenty modules, because a value read in twenty places cannot be checked in one. Secrets never live in the repo: they arrive as environment variables or are fetched from a secret manager at boot, and the .env file is for local development only. The mistake it prevents is the service that starts happily with an empty database URL and fails on the first request, and the secret that silently differs between two instances so sessions work on one and not the other. The listing validates a bad environment and a good one.',
   'code': 'const REQUIRED = {\n  DATABASE_URL: "url",\n  PORT: "port",\n  SESSION_SECRET: "secret",\n};\n\nexport function loadConfig(env) {\n  const config = {};\n  const problems = [];\n\n  for (const [key, kind] of Object.entries(REQUIRED)) {\n    const raw = env[key];\n    if (raw === undefined || raw.trim() === "") {\n      problems.push(`${key} is missing`);\n      continue;\n    }\n    if (kind === "port") {\n      const port = Number(raw);\n      if (!Number.isInteger(port) || port < 1 || port > 65535) problems.push(`${key} is not a port`);\n      else config[key] = port;\n    } else if (kind === "url") {\n      try {\n        new URL(raw);\n        config[key] = raw;\n      } catch {\n        problems.push(`${key} is not a url`);\n      }\n    } else {\n      if (raw.length < 32) problems.push(`${key} is shorter than 32 characters`);\n      else config[key] = raw;\n    }\n  }\n\n  if (problems.length > 0) throw new Error(`bad configuration:\\n- ${problems.join("\\n- ")}`);\n  return Object.freeze(config);\n}\n\nconst bad = { DATABASE_URL: "postgres://db/app", PORT: "eighty", SESSION_SECRET: "short" };\ntry {\n  loadConfig(bad);\n} catch (error) {\n  console.log("refused to start:");           // the process dies at boot, not at request time\n  console.log(error.message);\n}\n\nconst good = {\n  DATABASE_URL: "postgres://db/app",\n  PORT: "8080",\n  SESSION_SECRET: "x".repeat(32),\n};\nconst config = loadConfig(good);\nconsole.log("started on", config.PORT, "| frozen:", Object.isFrozen(config));\nconsole.log("read the secret from env only:", process.env.SESSION_SECRET === undefined);',
  },
  {
   'name': 'HTTP servers and middleware',
   'body': 'A Node HTTP server is a function of request and response, and a framework adds routing and middleware: functions that run in order, each of which can end the request or pass it on with next(). The order is the design, not an implementation detail. Parsing and limits come first, then logging with a request id, then auth, then the route, then the error handler last so it can catch everything above it. An error handler is middleware too, and it only catches what reaches it, which is why an async handler that rejects without calling next never reaches it: the promise is simply unhandled. Wrap async handlers so a rejection becomes next(error), and make the error handler the only place that turns an exception into a response, so no stack trace ever leaves the process. The mistake it prevents is the 500 that returns the stack trace and file paths to the client, and the handler that throws in a promise and leaves the request hanging until the client times out. The listing has the order, a wrapped async route, and one error handler that decides what the client sees.',
   'code': 'import express from "express";\n\nconst app = express();\napp.use(express.json({ limit: "100kb" }));       // a body limit, not the default 100mb\n\n// a request id and a structured log line, before anything that can fail\napp.use((req, res, next) => {\n  req.id = req.get("x-request-id") ?? crypto.randomUUID();\n  const started = Date.now();\n  res.on("finish", () => {\n    console.log(JSON.stringify({ id: req.id, method: req.method, path: req.path,\n      status: res.statusCode, ms: Date.now() - started }));\n  });\n  next();\n});\n\n// async handlers must hand their rejection to next, or the request hangs\nconst wrap = (handler) => (req, res, next) => Promise.resolve(handler(req, res, next)).catch(next);\n\napp.get("/orders/:id", wrap(async (req, res) => {\n  if (req.params.id === "0") throw Object.assign(new Error("order not found"), { status: 404 });\n  res.json({ id: req.params.id, total: 4990 });\n}));\n\napp.post("/orders", (req, res) => {\n  if (typeof req.body.amount !== "number") {\n    res.status(422).json({ error: "amount must be a number" });\n    return;\n  }\n  res.status(201).json({ id: "o_4471", amount: req.body.amount });\n});\n\n// last: one place that turns an exception into a response, and never leaks the stack\napp.use((error, req, res, next) => {\n  const status = error.status ?? 500;\n  if (status >= 500) console.error(JSON.stringify({ id: req.id, message: error.message }));\n  res.status(status).json({ error: status >= 500 ? "internal error" : error.message, id: req.id });\n});\n\nconst server = app.listen(0, async () => {\n  const { port } = server.address();\n  const base = `http://127.0.0.1:${port}`;\n  console.log("404:", (await fetch(`${base}/orders/0`)).status);\n  console.log("422:", (await fetch(`${base}/orders`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ amount: "x" }) })).status);\n  console.log("201:", (await fetch(`${base}/orders`, { method: "POST",\n    headers: { "content-type": "application/json" }, body: JSON.stringify({ amount: 4990 }) })).status);\n  server.close();\n});',
  },
  {
   'name': 'Streams and buffers: the upload that kills the process',
   'body': 'A buffer holds bytes in memory; a stream moves them in chunks, and the difference is what happens under load. Reading a 200MB upload with req.body or fs.readFile allocates 200MB per concurrent request, so ten users take the process down, and the crash looks like a memory bug rather than a design choice. A stream keeps memory flat: bytes arrive in 64KB chunks, are processed, and the next chunk is only requested when the consumer is ready, which is backpressure. That last part is the mechanism people miss: without it, a fast source and a slow destination still fill memory, because nothing tells the source to wait. pipeline wires the stages, propagates errors and destroys the whole chain when one stage fails. Put a byte counter and a limit in the chain, so a large upload fails with 413 while it is still arriving rather than after it is stored. The mistake it prevents is the process that dies on a single 2GB upload, and the temporary file left behind when a write fails halfway. The listing streams an oversized file into a limit and shows the 413.',
   'code': 'import { createReadStream, createWriteStream } from "node:fs";\nimport { writeFile } from "node:fs/promises";\nimport { Transform, pipeline } from "node:stream";\nimport { promisify } from "node:util";\nimport { tmpdir } from "node:os";\nimport { join } from "node:path";\n\nconst run = promisify(pipeline);\nconst MAX_BYTES = 5 * 1024 * 1024;\n\nfunction limitBytes(max) {\n  let seen = 0;\n  return new Transform({\n    transform(chunk, _encoding, callback) {\n      seen += chunk.length;\n      if (seen > max) callback(Object.assign(new Error(`upload over ${max} bytes`), { status: 413 }));\n      else callback(null, chunk);          // pass the chunk on, do not accumulate it\n    },\n  });\n}\n\nasync function save(source, dest) {\n  let bytes = 0;\n  const counter = new Transform({\n    transform(chunk, _encoding, callback) {\n      bytes += chunk.length;\n      callback(null, chunk);\n    },\n  });\n  await run(source, limitBytes(MAX_BYTES), counter, createWriteStream(dest));\n  return bytes;\n}\n\nconst big = join(tmpdir(), "big.bin");\nconst small = join(tmpdir(), "small.bin");\nawait writeFile(big, Buffer.alloc(8 * 1024 * 1024));\nawait writeFile(small, Buffer.alloc(1024 * 1024));\n\ntry {\n  await save(createReadStream(big), join(tmpdir(), "out-big.bin"));\n} catch (error) {\n  console.log("rejected mid-stream:", error.status, error.message);   // memory stayed flat\n}\n\nconsole.log("accepted bytes:", await save(createReadStream(small), join(tmpdir(), "out-small.bin")));',
  },
  {
   'name': 'Errors and the process lifecycle',
   'body': 'A rejected promise nobody awaited is an unhandled rejection, and in current Node it terminates the process by default. That is the right default: the process is in a state nobody planned for, and continuing to serve from it hides the damage. What you control is how it ends. A handler stops accepting new connections, lets in-flight requests finish, closes the database pool and any child processes, then exits with a non-zero code so the supervisor restarts it. Give that sequence a deadline: a request that never finishes must not keep the process alive forever, so a timer forces the exit and logs that it was forced. Do the same for SIGTERM, which is what a deploy sends, and make the handler idempotent because two signals can arrive. Log before each step, so a shutdown that hangs says which step hung. The mistake it prevents is the deploy that kills requests mid-flight and returns 502s to users, and the process that restarts with its pool still holding connections until the database refuses new ones. The listing runs a shutdown with one request in flight and prints the order.',
   'code': 'import { createServer } from "node:http";\n\nlet closing = false;\n\nconst server = createServer((req, res) => {\n  setTimeout(() => res.end("done\\n"), 100);      // a request that is in flight when the signal lands\n});\n\nasync function shutdown(signal) {\n  if (closing) return;                            // two signals must not run this twice\n  closing = true;\n  console.log("shutdown: stop accepting new connections", signal);\n\n  const forced = setTimeout(() => {\n    console.error("shutdown: forced after 5s, a request never finished");\n    process.exit(1);\n  }, 5000);\n  forced.unref();\n\n  server.close(() => {\n    console.log("shutdown: in-flight requests finished");\n    // await pool.end();  <- a real service closes the database pool here\n    clearTimeout(forced);\n    console.log("shutdown: exiting 0");\n    process.exit(0);\n  });\n}\n\nprocess.on("SIGTERM", () => shutdown("SIGTERM"));\nprocess.on("SIGINT", () => shutdown("SIGINT"));\nprocess.on("unhandledRejection", (error) => {\n  console.error("unhandled rejection", error.message);\n  shutdown("unhandledRejection");\n});\n\nserver.listen(0, async () => {\n  const { port } = server.address();\n  const inFlight = fetch(`http://127.0.0.1:${port}/`).then((res) => res.text());\n  setTimeout(() => process.kill(process.pid, "SIGTERM"), 20);   // a deploy, mid-request\n  console.log("response:", (await inFlight).trim());            // the user still gets an answer\n});',
  },
  {
   'name': 'Scaling: workers, clusters and what has to move out',
   'body': 'One process uses one core, so a service on a 16-core machine uses a sixteenth of it until you scale out. cluster forks several processes that share one listening port, which is the right shape for an HTTP API that keeps no state in memory; the operating system distributes connections and the master restarts a worker that dies. worker_threads runs CPU-heavy code inside one process, off the main loop, and is the tool for a big parse, a hash, an image transform, because it moves the work rather than duplicating the service. Neither fixes shared state. Sessions, rate-limit counters, job locks and caches live in the process they were created in, so the next request may land on a worker that has never seen them: put that state in Redis or the database, and make the handlers idempotent so a retry on another worker is harmless. The mistake it prevents is the in-memory session store that works perfectly in development and logs everyone out at random in production, and the cluster that doubles throughput while tripling the database connections nobody pooled. The listing moves a CPU job to a worker and shows the loop still answering timers.',
   'code': 'import { Worker } from "node:worker_threads";\nimport { monitorEventLoopDelay } from "node:perf_hooks";\n\nconst delay = monitorEventLoopDelay({ resolution: 5 });\ndelay.enable();\n\n// the same CPU work, run off the main thread instead of on it\nconst workerSource = `\nconst { parentPort, workerData } = require("node:worker_threads");\nconst end = Date.now() + workerData.ms;\nlet rounds = 0;\nwhile (Date.now() < end) rounds += 1;\nparentPort.postMessage({ rounds });\n`;\n\nconst started = Date.now();\nconst ticks = [];\nconst ticker = setInterval(() => ticks.push(Date.now() - started), 25);\n\nconst worker = new Worker(workerSource, { eval: true, workerData: { ms: 300 } });\n\nworker.on("message", ({ rounds }) => {\n  clearInterval(ticker);\n  console.log("worker rounds", rounds, "in", Date.now() - started, "ms");\n  console.log("ticks during the work:", ticks.length, "->", ticks.slice(0, 4).join(", "));\n  console.log("main loop p99 delay", Math.round(delay.percentile(99) / 1e6), "ms");\n});\n\nworker.on("error", (error) => {\n  clearInterval(ticker);\n  console.error("worker failed", error.message);\n});',
  },
  {
   'name': 'Operating it: health, logs, timeouts, pools',
   'body': 'A service in production needs four things a tutorial never mentions. A health endpoint that says whether it can serve, not whether the process is alive, so it checks the database with a short timeout and returns 503 when the check fails; a liveness probe that only says the process is up is a different endpoint with a different job. Structured logs with a request id, so one request can be followed across services and a log line can be filtered by status. A timeout on every outbound call, because without one a slow dependency holds sockets and file descriptors until the process runs out of them, and the failure looks like a memory leak. And a bounded connection pool, so a traffic spike queues in your process instead of opening hundreds of connections the database then refuses. All four are small and all four are missing in most incidents. The mistake it prevents is the 200 from a health check while every request is failing, and the cascade where one slow dependency exhausts the client and takes the service with it. The listing has the timeout, the pool and the health check.',
   'code': 'import { createServer } from "node:http";\n\nclass Pool {\n  constructor(max) {\n    this.max = max;\n    this.active = 0;\n    this.queue = [];\n  }\n\n  async run(task) {\n    if (this.active >= this.max) await new Promise((resolve) => this.queue.push(resolve));\n    this.active += 1;\n    try {\n      return await task();\n    } finally {\n      this.active -= 1;\n      const next = this.queue.shift();\n      if (next) next();\n    }\n  }\n}\n\nconst pool = new Pool(2);                      // two database connections, never more\n\nfunction withTimeout(promise, ms, label) {\n  const controller = new AbortController();\n  const timer = setTimeout(() => controller.abort(new Error(`${label} timed out`)), ms);\n  return Promise.race([\n    promise,\n    new Promise((_, reject) => controller.signal.addEventListener("abort", () => reject(controller.signal.reason))),\n  ]).finally(() => clearTimeout(timer));\n}\n\nasync function dbPing() {\n  await new Promise((resolve) => setTimeout(resolve, 400));   // a dependency that is slow today\n  return true;\n}\n\nconst server = createServer(async (req, res) => {\n  const id = req.headers["x-request-id"] ?? crypto.randomUUID();\n  const started = Date.now();\n\n  if (req.url === "/healthz") {\n    try {\n      await withTimeout(pool.run(dbPing), 200, "db ping");\n      res.writeHead(200).end("ok");\n    } catch (error) {\n      res.writeHead(503).end("unavailable");    // not ready to serve, say so\n    }\n  } else {\n    const value = await pool.run(async () => {\n      await new Promise((resolve) => setTimeout(resolve, 10));\n      return "order";\n    });\n    res.writeHead(200).end(value);\n  }\n\n  console.log(JSON.stringify({ id, path: req.url, status: res.statusCode, ms: Date.now() - started }));\n});\n\nserver.listen(0, async () => {\n  const { port } = server.address();\n  const base = `http://127.0.0.1:${port}`;\n  console.log("health:", (await fetch(`${base}/healthz`)).status);\n  const results = await Promise.all(Array.from({ length: 5 }, () => fetch(`${base}/orders`)));\n  console.log("orders:", results.map((r) => r.status).join(" "), "| pool max", pool.max);\n  server.close();\n});',
  },
  {
   'name': 'Promises, microtasks and the order things actually run',
   'body': 'An await pauses the function and resumes it from the microtask queue, after the current synchronous block and before the next timer or I/O callback. Every then, catch, finally and queueMicrotask lands in that same queue, and the loop drains it completely before it moves on, so a microtask that queues another microtask can starve timers and I/O for as long as the chain continues. The practical consequences are three. A promise callback runs before a setTimeout with zero delay, every time, which is why a log looks out of sequence. Promise.all rejects as soon as one input rejects, so the other requests keep running and their results are lost; allSettled waits for all of them and reports each outcome, which is what you want when one dependency is allowed to fail. And a promise nobody handles becomes an unhandled rejection, which terminates the process by default. The mistake it prevents is a race that only appears under load because two callbacks were assumed to be ordered by the order they were written. The listing prints the actual order and the difference between all and allSettled.',
   'code': 'const order = [];\n\nsetTimeout(() => order.push("timeout 0"), 0);\nPromise.resolve()\n  .then(() => order.push("then 1"))\n  .then(() => order.push("then 2"));\nqueueMicrotask(() => order.push("microtask"));\norder.push("sync");\n\nawait null;                              // resumes as a microtask\norder.push("after await");\n\nawait new Promise((resolve) => setTimeout(resolve, 10));   // let the zero-delay timer fire\nconsole.log(order.join(" -> "));\n// sync -> then 1 -> microtask -> after await -> then 2 -> timeout 0\n\nconst fail = () => Promise.reject(new Error("card declined"));\nconst ok = (value) => Promise.resolve(value);\n\ntry {\n  await Promise.all([ok("a"), fail(), ok("c")]);   // rejects at the first failure\n} catch (error) {\n  console.log("all:", error.message);              // the other results are gone\n}\n\nconst settled = await Promise.allSettled([ok("a"), fail(), ok("c")]);\nconsole.log("allSettled:", settled.map((s) => s.status).join(", "));   // fulfilled, rejected, fulfilled\nconsole.log("kept value:", settled[0].value, "| failure:", settled[1].reason.message);',
  },
  {
   'name': 'EventEmitter: the callback contract',
   'body': 'Most of Node\'s core objects are emitters: a server emits request, a socket emits data and close, a stream emits error and end. on adds a listener, once adds one that removes itself after the first call, off removes a named function, and emit calls the listeners synchronously in the order they were added, which means a listener that throws stops the rest and propagates to the emit caller. An error event with no listener throws, so every emitter you own should have one; that behaviour is deliberate, because an unhandled error is not something to ignore. A listener holds whatever its closure captures, so a listener added per request and never removed keeps every response alive, which is a memory leak with no error message. Node warns at eleven listeners on one event, and that warning is usually telling you that something is adding a listener per request. The mistake it prevents is the response object kept alive by a stale listener, and the error swallowed because it was emitted on an event nobody listened to. The listing shows once, off, the error path and the listener count.',
   'code': 'import { EventEmitter } from "node:events";\n\nconst orders = new EventEmitter();\n\nfunction onPlaced(order) {\n  console.log("charged", order.id);\n}\n\norders.on("placed", onPlaced);\norders.once("placed", (order) => console.log("sent receipt for", order.id));\norders.on("error", (error) => console.log("handler saw:", error.message));\n\norders.emit("placed", { id: "o_4471" });\norders.emit("placed", { id: "o_4472" });      // the once listener is gone\n\norders.off("placed", onPlaced);               // remove by function reference, not by name\norders.emit("placed", { id: "o_4473" });\nconsole.log("listeners for placed:", orders.listenerCount("placed"));\n\norders.emit("error", new Error("card declined"));\n\n// an error event with no listener throws: that is why the handler above exists\nconst bare = new EventEmitter();\ntry {\n  bare.emit("error", new Error("nobody is listening"));\n} catch (error) {\n  console.log("unhandled error event:", error.message);\n}\n\n// the leak: one listener per request, never removed\nconst leaky = new EventEmitter();\nfor (let i = 0; i < 12; i += 1) leaky.on("tick", () => i);\nconsole.log("leaky listener count:", leaky.listenerCount("tick"));   // Node warns at 11',
  },
  {
   'name': 'Files and paths: fs/promises and the write that is atomic',
   'body': 'fs/promises returns promises, so it composes with await; the sync calls block the loop for the whole read or write, which is acceptable at boot and wrong per request. Build paths with path.join, never by concatenating strings, because a trailing slash or a Windows separator is a bug that only appears on someone else\'s machine. In an ES module there is no __dirname, so derive it from import.meta.url with fileURLToPath, or use new URL(relative, import.meta.url), which works for both reads and writes. A write that must not leave a half file behind goes to a temporary name in the same directory and is then renamed: rename is atomic within one filesystem, so a reader sees the old file or the new one and never a truncated one. Write the temp file in the same directory, not /tmp, or the rename crosses a filesystem and stops being atomic. Branch on the error code, ENOENT or EACCES, not on the message, because the message is localised and changes between versions. The mistake it prevents is a config file read at boot that is half-written by a concurrent deploy, and the service that crashes with a confusing error because it treated a missing file as a parse failure. The listing does both.',
   'code': 'import { mkdir, readFile, rename, rm, writeFile } from "node:fs/promises";\nimport { dirname, join } from "node:path";\nimport { fileURLToPath } from "node:url";\n\nconst here = dirname(fileURLToPath(import.meta.url));      // no __dirname in an ES module\nconst dir = join(here, "state");\nconst target = join(dir, "config.json");\n\nasync function writeAtomic(path, text) {\n  const temp = `${path}.${process.pid}.tmp`;               // same directory, so rename is atomic\n  await writeFile(temp, text, "utf8");\n  await rename(temp, path);                                // readers see old or new, never half\n}\n\nasync function readOrDefault(path, fallback) {\n  try {\n    return JSON.parse(await readFile(path, "utf8"));\n  } catch (error) {\n    if (error.code === "ENOENT") return fallback;          // branch on the code, not the message\n    throw error;                                           // a parse error is not "missing"\n  }\n}\n\nawait mkdir(dir, { recursive: true });\nawait writeAtomic(target, JSON.stringify({ retries: 3 }));\nconsole.log("read back:", await readOrDefault(target, {}));\nconsole.log("missing file:", await readOrDefault(join(dir, "nope.json"), { retries: 1 }));\nawait rm(target);\nconsole.log("after delete:", await readOrDefault(target, { retries: 0 }));',
  },
  {
   'name': 'child_process: spawn, exec and the shell',
   'body': 'spawn runs a program with an argument array and no shell, streams its output and gives you the exit code and the signal. exec runs a command string through a shell, buffers the output into memory, and is where a variable becomes command injection: one semicolon in a filename and the child runs whatever follows it. execFile is the middle ground, no shell and buffered output. Use spawn for long output or a long-running child, execFile for a short command with arguments, and never exec with a string a user influenced, however well you think you escaped it. Handle all three outcomes, an error, a non-zero exit and a signal, because a killed child is not an error object and code that only checks for one of them hangs or reports success wrongly. Set a timeout, and kill your children during shutdown so a deploy does not leave them orphaned and still writing. The mistake it prevents is the image converter that turns a filename into arbitrary code, and the worker process that outlives its parent. The listing runs a child with an argument array and reports the exit code.',
   'code': 'import { execFile, spawn } from "node:child_process";\n\nfunction run(command, args, { timeoutMs = 5000 } = {}) {\n  return new Promise((resolve) => {\n    const child = spawn(command, args, { shell: false });   // no shell: args cannot become code\n    let stdout = "";\n    let stderr = "";\n    child.stdout.on("data", (chunk) => { stdout += chunk; });\n    child.stderr.on("data", (chunk) => { stderr += chunk; });\n\n    const timer = setTimeout(() => child.kill("SIGKILL"), timeoutMs);\n\n    child.on("error", (error) => {          // the program could not be started at all\n      clearTimeout(timer);\n      resolve({ code: null, signal: null, stdout, stderr, error: error.message });\n    });\n    child.on("close", (code, signal) => {   // code is null when a signal ended it\n      clearTimeout(timer);\n      resolve({ code, signal, stdout: stdout.trim(), stderr: stderr.trim() });\n    });\n  });\n}\n\nconst listed = await run("node", ["-e", "console.log(process.version)"]);\nconsole.log("exit", listed.code, "| signal", listed.signal, "| out", listed.stdout);\n\nconst missing = await run("definitely-not-a-program", []);\nconsole.log("could not start:", missing.error);\n\n// execFile: short command, buffered, still no shell\nexecFile("node", ["-p", "2 + 2"], (error, stdout) => {\n  if (error) {\n    console.error("failed", error.message);\n    return;\n  }\n  console.log("execFile out", stdout.trim());\n});',
  },
  {
   'name': 'Security holes that are specific to Node',
   'body': 'Four holes are specific to this runtime and they all come from the same place: the process runs everything in one heap and on one thread. A JSON body can carry __proto__ or constructor keys, so a recursive merge of that body into an object can change behaviour somewhere else in the program, which is prototype pollution; the fix is to pick known keys instead of merging, and to build the target with Object.create(null) when it is a dictionary. A regular expression built from user input can backtrack exponentially and hang the only thread, which is ReDoS, so bound the input length and avoid nested quantifiers. eval, new Function and vm with user input are remote code execution, not a sandbox. And your dependency tree runs with your privileges, so pin it, audit it, and do not install a package you cannot explain. On top of that, set the standard headers, cap the body size, and validate at the edge. The mistake it prevents is a merge endpoint that turns one crafted request into an admin flag on every object in the process. The listing shows the pollution, the fix, and a bounded regular expression.',
   'code': '// the vulnerable shape: a recursive merge of a request body\nfunction naiveMerge(target, source) {\n  for (const key of Object.keys(source)) {\n    const value = source[key];\n    if (value !== null && typeof value === "object") {\n      target[key] = target[key] ?? {};\n      naiveMerge(target[key], value);          // "__proto__" reaches Object.prototype\n    } else {\n      target[key] = value;\n    }\n  }\n  return target;\n}\n\nconst attack = JSON.parse(\'{"email":"a@b.c","__proto__":{"isAdmin":true}}\');\nnaiveMerge({}, attack);\nconsole.log("polluted every object:", {}.isAdmin);      // true\ndelete Object.prototype.isAdmin;                        // clean up this process\n\n// the fix: a dictionary with no prototype, and only the keys the endpoint accepts\nconst ALLOWED = new Set(["email", "note"]);\n\nfunction pick(input) {\n  const out = Object.create(null);\n  for (const key of ALLOWED) {\n    if (Object.hasOwn(input, key)) out[key] = input[key];\n  }\n  return out;\n}\n\nconsole.log("after pick:", pick(attack), "| inherited:", {}.isAdmin);\n\n// ReDoS: bound the input and avoid nested quantifiers over user text\nconst SAFE = /^[a-z0-9._-]{1,64}@[a-z0-9.-]{1,253}$/;\nconst check = (value) => (value.length <= 320 ? SAFE.test(value) : false);\nconsole.log("valid:", check("asha@example.com"), "| too long:", check("a".repeat(400)));\n\n// a body limit is the cheapest defence: a 100mb body is a denial of service by itself\nconst LIMIT = 100 * 1024;\nfunction tooBig(body) {\n  return Buffer.byteLength(body) > LIMIT;\n}\nconsole.log("rejects an oversized body:", tooBig("x".repeat(LIMIT + 1)));',
  },
  {
   'name': 'Testing a service: node:test and a real request',
   'body': 'Test the layer you own, and test the contract a client sees. Inject what a handler depends on, a database object, a clock, an HTTP client, so a test can pass a fake without patching the module system; a handler that reads its dependency from a parameter is testable, one that imports a singleton is not. Then test the route over a real request on port 0, because the status code, the headers and the JSON body are the contract, and a test that calls the handler function directly can pass while the route is broken. node:test and node:assert are built in, so a small service needs no test framework at all; run the file with node --test. Cover the error path and the empty case, not only the happy response, because those are the branches that break in production, and cover the second request that arrives while the first is in flight. The mistake it prevents is a green suite that never exercises the 404 or the 422, and a refactor that changes the response shape while every test still passes. The listing tests a route over a real socket and injects the database.',
   'code': 'import { test } from "node:test";\nimport assert from "node:assert/strict";\nimport { createServer } from "node:http";\n\n// the handler takes its dependency as an argument, so a test can pass a fake\nfunction makeServer(db) {\n  return createServer(async (req, res) => {\n    const url = new URL(req.url, "http://localhost");\n    if (req.method === "GET" && url.pathname.startsWith("/orders/")) {\n      const order = await db.find(url.pathname.split("/")[2]);\n      if (!order) {\n        res.writeHead(404, { "content-type": "application/json" });\n        res.end(JSON.stringify({ error: "not found" }));\n        return;\n      }\n      res.writeHead(200, { "content-type": "application/json" });\n      res.end(JSON.stringify(order));\n      return;\n    }\n    res.writeHead(405).end();\n  });\n}\n\nasync function withServer(db, run) {\n  const server = makeServer(db);\n  await new Promise((resolve) => server.listen(0, resolve));\n  const { port } = server.address();\n  try {\n    return await run(`http://127.0.0.1:${port}`);\n  } finally {\n    await new Promise((resolve) => server.close(resolve));\n  }\n}\n\ntest("returns the order a client asked for", async () => {\n  const db = { find: async (id) => (id === "42" ? { id: "42", total: 4990 } : null) };\n  await withServer(db, async (base) => {\n    const res = await fetch(`${base}/orders/42`);\n    assert.equal(res.status, 200);\n    assert.deepEqual(await res.json(), { id: "42", total: 4990 });\n  });\n});\n\ntest("answers 404 with a body the client can read", async () => {\n  const db = { find: async () => null };\n  await withServer(db, async (base) => {\n    const res = await fetch(`${base}/orders/99`);\n    assert.equal(res.status, 404);\n    assert.deepEqual(await res.json(), { error: "not found" });\n  });\n});',
  },
  {
   'name': 'Memory: what leaks, and how to see it',
   'body': 'V8 frees what nothing references, so a leak is a reference you did not mean to keep: a module-level Map used as a cache, a listener added per request, a closure captured by an interval, an unbounded queue, a promise chain that never settles. The signal is heapUsed that keeps climbing after a full garbage collection while traffic is flat, which is different from a heap that grows and drops with load. To find it, take two heap snapshots under real traffic, minutes apart, and compare them by retained size: the object that retained the growth is usually a cache or a list, and the snapshot shows what it holds. A cache with no bound is a leak with a friendly name, so cap it or use an LRU, and clear timers and listeners when the thing they belong to goes away. The mistake it prevents is the process that restarts every six hours for months, which everyone calls a memory leak and nobody can find because the cache that caused it was called cache and looked intentional. The listing keeps a bounded LRU and shows the size holding flat while an unbounded map grows.',
   'code': '// a cache with a bound: the oldest entry is evicted when the cap is reached\nclass LruCache {\n  constructor(max) {\n    this.max = max;\n    this.map = new Map();\n  }\n\n  get(key) {\n    if (!this.map.has(key)) return undefined;\n    const value = this.map.get(key);\n    this.map.delete(key);          // reinsert so the order stays least-recently-used first\n    this.map.set(key, value);\n    return value;\n  }\n\n  set(key, value) {\n    if (this.map.has(key)) this.map.delete(key);\n    this.map.set(key, value);\n    if (this.map.size > this.max) {\n      const oldest = this.map.keys().next().value;\n      this.map.delete(oldest);     // without this line the cache is a leak\n    }\n  }\n\n  get size() {\n    return this.map.size;\n  }\n}\n\nconst bounded = new LruCache(1000);\nconst unbounded = new Map();\nconst before = process.memoryUsage().heapUsed;\n\nfor (let i = 0; i < 200_000; i += 1) {\n  const entry = { id: i, payload: "x".repeat(64) };\n  bounded.set(`k${i}`, entry);\n  unbounded.set(`k${i}`, entry);\n}\n\nconst after = process.memoryUsage().heapUsed;\nconsole.log("bounded size", bounded.size, "| unbounded size", unbounded.size);\nconsole.log("heap delta MB", Math.round((after - before) / 1e6));\nbounded.set("k1", { id: 1 });      // a get or set moves the entry to the recent end\nconsole.log("recent entry still present:", bounded.get("k199999") !== undefined);\nconsole.log("evicted entry gone:", bounded.get("k0") === undefined);',
  },
  {
   'name': 'Outbound calls: timeouts, pools and partial failure',
   'body': 'Every outbound call needs a timeout, and fetch does not give you one you can rely on: the request can hang while a socket is open, so pass AbortSignal.timeout and treat the abort as a failure rather than something to retry forever. A 500 is not an exception in fetch, so check res.ok before parsing, or you will parse an error page as JSON and fail with a confusing message three lines later. When one page needs four services, Promise.allSettled lets one dead dependency degrade part of the page instead of failing all of it, and the render decides what to show for the part that failed. Connections are reused by the global agent, which is what you want, but cap the concurrency per origin so one slow dependency cannot take every socket and every pending request with it; a small semaphore around the call is enough. The mistake it prevents is the cascade where a slow dependency exhausts the client, the service stops answering, and the outage is attributed to the service that was only the victim. The listing has the timeout, the ok check, allSettled and a concurrency cap.',
   'code': 'import { createServer } from "node:http";\n\nconst server = createServer((req, res) => {\n  if (req.url === "/slow") return;                     // never answers: the timeout must fire\n  if (req.url === "/broken") {\n    res.writeHead(500, { "content-type": "text/html" }).end("<h1>oops</h1>");\n    return;\n  }\n  res.writeHead(200, { "content-type": "application/json" }).end(JSON.stringify({ ok: true }));\n});\n\nfunction semaphore(max) {\n  let active = 0;\n  const queue = [];\n  return async function run(task) {\n    if (active >= max) await new Promise((resolve) => queue.push(resolve));\n    active += 1;\n    try {\n      return await task();\n    } finally {\n      active -= 1;\n      const next = queue.shift();\n      if (next) next();\n    }\n  };\n}\n\nconst limit = semaphore(2);        // never more than two sockets to one dependency\n\nasync function call(base, path, ms = 150) {\n  return limit(async () => {\n    const res = await fetch(`${base}${path}`, { signal: AbortSignal.timeout(ms) });\n    if (!res.ok) throw new Error(`${path} returned ${res.status}`);   // 500 is not an exception\n    return res.json();\n  });\n}\n\nserver.listen(0, async () => {\n  const base = `http://127.0.0.1:${server.address().port}`;\n\n  const results = await Promise.allSettled([\n    call(base, "/ok"),\n    call(base, "/broken"),\n    call(base, "/slow"),\n  ]);\n\n  for (const result of results) {\n    if (result.status === "fulfilled") console.log("ok:", JSON.stringify(result.value));\n    else console.log("failed:", result.reason.name, result.reason.message);\n  }\n\n  server.closeAllConnections();      // the hung socket would keep the process alive\n  server.close();\n});',
  },
 ],
 'worked': [
  {
   'title': 'The endpoint that froze the whole API',
   'problem': 'An API serves 400 requests a second with p99 at 90ms. A new PDF-generation endpoint takes 700ms of CPU per call, and after it ships every other endpoint starts timing out at peak.',
   'steps': [
    {
     'text': 'Confirm the diagnosis with a measurement, not a guess: event loop lag while the endpoint is being hit.',
     'code': 'import { monitorEventLoopDelay } from "node:perf_hooks";\nconst h = monitorEventLoopDelay({ resolution: 10 }); h.enable();\nsetInterval(() => log.info({ p99ms: h.percentile(99) / 1e6 }), 5000);\n// before: 3ms. while generating PDFs: 700ms',
    },
    {
     'text': 'Move the CPU work to a worker thread, so the main loop only waits for a message.',
     'code': '// pdf.worker.js\nparentPort.on("message", async ({ html }) => {\n  parentPort.postMessage(await renderPdf(html));\n});\n\n// in the handler\nconst pdf = await runInWorker("./pdf.worker.js", { html });',
    },
    {
     'text': 'Bound the concurrency, because ten worker threads on four cores is the same problem in a different place.',
     'code': 'const queue = new PQueue({ concurrency: 2 });\nconst pdf = await queue.add(() => runInWorker("./pdf.worker.js", { html }));',
    },
    {
     'text': 'Re-measure the same way, and check the p99 of the unrelated endpoints, which is what actually broke.',
     'code': '// loop lag back to 4ms; /orders p99 90ms -> 95ms; PDF p99 1.9s -> 2.1s (accepted)',
    },
   ],
   'final': 'A diagnosis measured with event loop lag, the work moved off the loop, concurrency bounded, and the unrelated endpoints verified back at their old latency.',
  },
  {
   'title': 'Uploads that stop taking the process down',
   'problem': 'A file upload endpoint uses `express.json()` and buffers each file in memory. At 20 concurrent 100MB uploads the container is OOM-killed, and the retry storm makes it worse.',
   'steps': [
    {
     'text': 'Stop parsing file bodies as JSON, and set a hard limit on the JSON parser for the rest of the API.',
     'code': 'app.use(express.json({ limit: "100kb" }));     // everything except uploads',
    },
    {
     'text': 'Stream the upload to a temporary file with a size cap, counting bytes as they arrive.',
     'code': 'let bytes = 0;\nreq.on("data", c => { bytes += c.length; if (bytes > 50e6) req.destroy(); });\nawait pipeline(req, createWriteStream(tmp));',
    },
    {
     'text': 'Stream the file from disk to object storage rather than reading it back into memory.',
     'code': 'await pipeline(createReadStream(tmp), s3UploadStream);',
    },
    {
     'text': 'Add a request timeout and clean up the temp file in a finally block, so a failed upload leaves nothing behind.',
     'code': 'const ctl = new AbortController();\nconst timer = setTimeout(() => ctl.abort(), 30_000);\ntry {\n  await pipeline(req, createWriteStream(tmp), { signal: ctl.signal });\n} finally {\n  clearTimeout(timer);\n  await rm(tmp, { force: true });\n}',
    },
    {
     'text': 'Load test it: twenty concurrent 100MB uploads with memory flat instead of climbing.',
     'code': '// RSS stays near 180MB; previously it crossed 2GB and was killed',
    },
   ],
   'final': 'Uploads that cost constant memory per request, fail fast above a limit, and leave no temp files behind.',
  },
  {
   'title': 'Graceful shutdown, so deploys stop dropping requests',
   'problem': 'Every deploy produces a burst of 502s. The container gets SIGTERM, Node exits immediately, and requests in flight are cut off mid-response.',
   'steps': [
    {
     'text': 'On SIGTERM, stop accepting new connections first, and tell the load balancer you are going away.',
     'code': 'process.on("SIGTERM", async () => {\n  server.close();                 // no new connections\n  await sleep(2000);              // let the LB notice\n  await drain();\n});',
    },
    {
     'text': 'Wait for in-flight requests with a ceiling, so a stuck request cannot block the deploy forever.',
     'code': 'await Promise.race([once(server, "close"), sleep(10_000)]);',
    },
    {
     'text': 'Close the database pool and any queues, then exit with code 0 for a clean stop.',
     'code': 'await db.end(); await queue.close(); process.exit(0);',
    },
    {
     'text': 'Prove it: run a load test and deploy underneath it, then count non-200 responses.',
     'code': '// before: 340 x 502 during deploy\n// after: 0 x 502, 12 requests retried by the client and succeeded',
    },
   ],
   'final': 'Deploys that are invisible to users, with a shutdown that is bounded in time and verified under load.',
  },
  {
   'title': 'The memory leak nobody could reproduce',
   'problem': 'A service\'s memory climbs about 40MB an hour and the container is restarted nightly. Nothing in the code obviously holds data.',
   'steps': [
    {
     'text': 'Take two heap snapshots an hour apart and compare the retained sizes by constructor.',
     'code': 'node --inspect=0.0.0.0:9229 src/server.js\n// Chrome devtools -> Memory -> take snapshot, wait, take another, compare',
    },
    {
     'text': 'Find the object that grows: a module-level cache keyed by user id, added on every request and never evicted.',
     'code': 'const cache = new Map();        // grows forever\nexport function getUser(id) { if (!cache.has(id)) cache.set(id, fetchUser(id)); return cache.get(id); }',
    },
    {
     'text': 'Bound it with a size limit and a TTL, or move it to Redis if it must be shared between processes.',
     'code': 'import { LRUCache } from "lru-cache";\nconst cache = new LRUCache({ max: 5000, ttl: 60_000 });',
    },
    {
     'text': 'Watch the same metric after the fix: resident memory should plateau rather than climb.',
     'code': '// before: +40MB/hour. after: flat at 210MB for 48 hours',
    },
   ],
   'final': 'A leak found by comparison rather than intuition, bounded by construction, and confirmed with the metric that revealed it.',
  },
 ],
 'mistakes': [
  {
   'title': 'Doing CPU work inside a request handler',
   'wrong': 'app.get("/report", (req, res) => { const rows = heavyAggregate(allRows); res.json(rows); });',
   'right': 'move it to a worker thread, or to a job queue with a status endpoint',
   'why': 'The handler runs on the same thread as every other request, so the loop is blocked for the whole computation and unrelated endpoints time out. You find it as one slow route dragging down p99 everywhere, and as event loop lag climbing in your metrics. Measure the lag, move the work off the loop with worker_threads for short tasks or a queue for long ones, and bound the concurrency so the workers do not simply move the problem.',
  },
  {
   'title': 'Leaving promises unhandled',
   'wrong': 'app.post("/pay", (req, res) => { chargeCard(req.body); res.json({ ok: true }); });',
   'right': 'await the call inside try/catch, and return 500 on failure',
   'why': 'A floating promise rejects into nowhere, the response says ok, and the failure appears later as an unhandled rejection that kills the process or, worse, is silently swallowed. You find it as customers charged with no order, or a process that restarts with no log explaining why. Await every promise on a request path, attach a catch where you deliberately fire and forget, and let unhandled rejections terminate the process so the supervisor restarts a known-bad state.',
  },
  {
   'title': 'Buffering large bodies in memory',
   'wrong': 'app.use(express.json({ limit: "50mb" }));   // for every route, including uploads',
   'right': 'a small JSON limit, and streams with a byte cap for uploads',
   'why': 'A buffer per request multiplies by concurrency: twenty 100MB uploads is 2GB of resident memory and an OOM kill that looks like a random restart. You find it in the container memory graph spiking with upload traffic. Stream to disk or to object storage, cap the bytes as they arrive, and set a request timeout so a slow upload cannot hold a socket forever.',
  },
  {
   'title': 'Putting secrets in the repo or the image',
   'wrong': 'const JWT_SECRET = "dev-secret-123";        // committed, then reused in prod',
   'right': 'environment variables validated at boot, or a secret manager fetched at startup',
   'why': 'A secret in the repository is in the history forever, in every clone, and in any image built from it. You find it when a key appears in a public fork or a scan. Load config from the environment, validate it once at boot so a missing value fails the deploy rather than the request, and rotate anything that has ever been committed.',
  },
  {
   'title': 'Calling a dependency with no timeout',
   'wrong': 'const res = await fetch("https://partner.example/api");',
   'right': 'await fetch(url, { signal: AbortSignal.timeout(3000) })',
   'why': 'Without a timeout a hung dependency holds a socket and a request slot indefinitely, and under load the process runs out of file descriptors while waiting on something that will never answer. You find it as a service that is "up" but stops responding during a partner incident. Put a timeout on every outbound call, retry only idempotent ones with backoff, and add a circuit breaker when a dependency is known to fail.',
  },
  {
   'title': 'Awaiting one request at a time in a loop',
   'wrong': 'const out = [];\nfor (const id of ids) {\n  const res = await fetch(`${base}/${id}`);\n  out.push(await res.json());\n}',
   'right': 'const out = await Promise.all(\n  ids.map(async (id) => {\n    const res = await fetch(`${base}/${id}`);\n    return res.json();\n  })\n);',
   'why': 'Each await waits for the previous round trip, so a hundred ids at 50ms each is five seconds with the loop doing nothing. Promise.all starts them together and waits once. Do not go unbounded either: a thousand sockets at once can exhaust file descriptors or trip a rate limit, so send them in chunks of ten or use a small pool.',
  },
  {
   'title': 'A listener added on every request',
   'wrong': 'app.use((req, res, next) => {\n  bus.on("order:paid", () => res.end("paid"));   // added per request, never removed\n  next();\n});',
   'right': 'app.use((req, res, next) => {\n  const onPaid = () => res.end("paid");\n  bus.on("order:paid", onPaid);\n  res.on("close", () => bus.off("order:paid", onPaid));\n  next();\n});',
   'why': 'Every request adds a listener that closes over its response, so the emitter keeps every response object alive after the request is over. Memory grows with traffic, the same handler runs many times per event, and Node prints MaxListenersExceededWarning at eleven listeners. Remove the listener when the request ends, or use once when one call is all you need.',
  },
  {
   'title': 'Passing a variable to exec',
   'wrong': 'import { exec } from "node:child_process";\nexec(`convert ${filename} out.png`, done);',
   'right': 'import { execFile } from "node:child_process";\nexecFile("convert", [filename, "out.png"], done);',
   'why': 'exec runs the string through a shell, so a filename containing a semicolon, a backtick or $( ) becomes a second command with your process\'s privileges. execFile passes an argument array with no shell, so the filename stays a filename. If you truly need a pipeline, build it from fixed parts, never from user input.',
  },
 ],
 'interview': [
  {
   'q': 'What makes Node good at many connections and bad at heavy computation?',
   'a': 'One thread runs your JavaScript and an event loop multiplexes I/O, so thousands of idle connections cost almost nothing. The same single thread means any CPU-bound work blocks every other request for its duration, which is why heavy work goes to worker threads or a queue.',
  },
  {
   'q': 'What is event loop lag and why do you monitor it?',
   'a': 'It is how late the loop is in running its next callback. If the loop is delayed, everything is delayed, so lag is the earliest signal that something is blocking the thread. I monitor p99 lag and alert before latency dashboards notice.',
  },
  {
   'q': 'ESM or CommonJS?',
   'a': 'ESM for new code: static imports, top-level await, and the same syntax as the browser. CommonJS still exists in older packages and in tooling, so I know both, but I do not mix them in one file. The package.json type field decides which a .js file is.',
  },
  {
   'q': 'How do you handle errors in an Express app?',
   'a': 'Sync errors are caught by the framework; async errors must be passed to next() or thrown inside a wrapper the framework handles. A single error middleware at the end logs with a request id and returns a generic message, never a stack trace. Unhandled rejections terminate the process on purpose.',
  },
  {
   'q': 'Streams versus buffers?',
   'a': 'A buffer is the whole payload in memory; a stream is chunks with backpressure. For uploads, downloads and large files I stream, because memory per request stays constant. For small JSON bodies a buffer is simpler and fine, as long as the limit is set.',
  },
  {
   'q': 'What happens on SIGTERM during a deploy?',
   'a': 'A well-behaved service stops accepting new connections, waits briefly for the load balancer to notice, drains in-flight requests with a time ceiling, closes the database pool and exits 0. Without that, every deploy drops requests and the error budget pays for it.',
  },
  {
   'q': 'Cluster or worker_threads?',
   'a': 'cluster forks processes, one per core, each with its own memory, which suits an HTTP API with no in-process state. worker_threads shares the process and is for CPU-heavy tasks off the main loop. Neither shares state, so sessions and rate limits move to Redis or the database.',
  },
  {
   'q': 'How do you debug a memory leak in Node?',
   'a': 'Take heap snapshots an hour apart and compare retained sizes by constructor, then find the collection that grows: an unbounded cache, a listener added per request, or a buffer kept in a closure. Fix by bounding it with a size and TTL, and watch resident memory flatten.',
  },
  {
   'q': 'Why do outbound calls need timeouts and pools?',
   'a': 'A hung call without a timeout holds a socket until the process runs out of file descriptors, and an unbounded pool opens connections until the database refuses them. Timeouts plus a bounded pool turn a dependency incident into slow requests rather than an outage.',
  },
  {
   'q': 'How would you run background work in a Node service?',
   'a': 'Not in the request handler and not in the same process if it is long. A queue with a worker process: the request enqueues a job and returns an id, the worker processes it, and the client polls or gets a webhook. That gives retries, visibility and a separate scaling story.',
  },
  {
   'q': 'What runs first, a promise callback or a setTimeout?',
   'a': 'The promise callback. It is a microtask and runs as soon as the current synchronous block ends; the timer is a macrotask and runs in a later loop iteration. The whole microtask queue drains before the next timer, which is why a chain of microtasks can delay a timer indefinitely.',
  },
  {
   'q': 'How do you stop a CPU-heavy task from blocking requests?',
   'a': 'Move it off the main thread: a worker_thread for CPU work inside the same process, or a separate service or queue for something long. Splitting it into chunks with setImmediate keeps the loop breathing but does not make it fast. The symptom to name is that every endpoint slows down, not just the heavy one, because they share one thread.',
  },
  {
   'q': 'What is an EventEmitter, and what is special about the error event?',
   'a': 'It is Node\'s callback registry: on adds a listener, emit calls them synchronously, once removes itself. An error event with no listener throws instead of being ignored, which is deliberate: an unhandled failure should be loud. Every emitter you own should have an error listener, and every listener you add per request should be removed when the request ends.',
  },
  {
   'q': 'How do you write a file so a crash cannot leave it half written?',
   'a': 'Write to a temporary file in the same directory, then rename it over the target. rename is atomic within one filesystem, so a reader sees either the old file or the complete new one. Writing in place means a crash leaves a truncated file that looks valid.',
  },
  {
   'q': 'spawn or exec?',
   'a': 'spawn when the output is large or the child runs for a while, because it streams and never builds a shell. execFile when you have a short command with arguments, since it buffers and still avoids the shell. exec only when you genuinely need shell features, and never with a string a user influenced, because that is command injection.',
  },
  {
   'q': 'How do you test an HTTP handler?',
   'a': 'Inject its dependencies so the test can pass a fake db or client, then start the app on port 0 and make a real request, asserting on the status and body a client would see. node:test and node:assert are built in. Test the error and empty paths as well as the success path.',
  },
  {
   'q': 'How do you find a memory leak in a Node service?',
   'a': 'Watch heapUsed after a forced collection under steady traffic: if it climbs, take two heap snapshots and diff them by retained size to find what is holding the objects. The usual causes are an unbounded cache, a listener added per request, a timer that is never cleared, and a closure that captures a request.',
  },
  {
   'q': 'How do you call a third-party API without letting it take your service down?',
   'a': 'A timeout on every call, AbortSignal.timeout for fetch, a cap on concurrency per origin so it cannot consume every socket, a check on res.ok because a 500 is not an exception, and allSettled or a circuit breaker so a dead dependency degrades one part of the page instead of all of it.',
  },
 ],
 'practice': [
  {
   'task': 'Build an endpoint that does 700ms of CPU work, measure event loop lag with and without a worker thread, and report both numbers.',
   'good': 'Lag measured with perf_hooks, the work moved to a worker with bounded concurrency, and unrelated endpoints re-measured. A good answer says what would have happened under 100 concurrent requests.',
  },
  {
   'task': 'Write an upload endpoint that streams to disk with a byte limit and a timeout, then load test twenty concurrent 100MB uploads.',
   'good': 'Memory flat under load, oversized uploads rejected, temp files cleaned up, and a log line per upload with the byte count. A good answer compares it with the buffered version.',
  },
  {
   'task': 'Implement graceful shutdown and prove it with a deploy under load.',
   'good': 'No new connections after SIGTERM, in-flight requests finished, pool closed, exit 0, and a load test showing zero 5xx during the deploy. A good answer states the drain timeout and why.',
  },
 ],
 'next': [
  ('Node.js documentation', 'https://nodejs.org/docs/latest/api/'),
  ('Node.js, the event loop, timers and nextTick', 'https://nodejs.org/en/learn/asynchronous-work/event-loop-timers-and-nexttick'),
  ('Node.js, worker threads', 'https://nodejs.org/api/worker_threads.html'),
  ('Node.js best practices', 'https://github.com/goldbergyoni/nodebestpractices'),
  ('The event loop, on its own page', 'https://kkrishna11.github.io/shipped-plan/skill/event-loop/'),
 ],
}
