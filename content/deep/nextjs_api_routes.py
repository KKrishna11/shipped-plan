# -*- coding: utf-8 -*-
"""Deep page: Next.js API routes."""
from diagrams import chain, steps

PAGE = {
 'title': 'Next.js API routes',
 'standfirst': 'A route handler is an HTTP endpoint that lives inside your Next.js project. It looks like a function, it is a public URL, and every mistake you would make in a hand written API is available to you here.',
 'what': {
  'plain': 'In the App Router, a file at app/api/orders/route.ts exports functions named after HTTP methods: GET, POST, PUT, DELETE, PATCH. Next.js maps them to URLs and hands you a Request and a context with params. That is the whole API: no controller layer, no router configuration, no separate service to deploy. Webhooks, mobile clients, third party callbacks and internal fetch calls all land here.',
  'picture': 'A payment provider posts a webhook to your route handler. The handler reads the JSON, trusts a header, and creates an order. The provider retries on a timeout, so three orders exist for one payment, and the signature that would have proved the call came from them was never checked.',
  'aside': 'Route handlers are the one part of a Next.js app that other systems call. That changes the requirements: versioning, error shapes, idempotency and rate limits stop being optional.',
 },
 'why': {
  'problem': 'Every product needs an endpoint something else can call: a webhook, a mobile app, a partner integration. A frontend developer who can only render pages ends up putting business logic in a Server Action that was never designed to be called by a payment provider, or in a route handler with no validation and no idempotency. Knowing the difference between an action for your own UI and an endpoint for the world is the skill.',
  'before': 'Before route handlers, the same job was done by API routes under pages/api, or by a separate Express service. Both still exist in older projects. The App Router version uses the standard Request and Response objects, so the code you write is closer to the web platform and easier to move.',
  'aside': 'The trade: colocating the API with the app removes a deployment and a CORS problem, and it also means one deploy changes both the pages and the public contract at once.',
 },
 'concepts': [],
}

PAGE['concepts'] += [
  {'name': 'Validation and the error contract',
   'body': 'Validate at the edge of the handler with a schema, and return one error shape for every failure so a client can handle it once. Zod or Valibot gives you a parsed, typed value or a list of issues; the handler turns those into a 400 with field level detail, and never leaks a stack trace. The contract matters more than the library: a stable envelope like {error: {code, message, fields}} lets the mobile app, the web app and a partner integration share one error handler. A 500 should carry a request id and nothing else, because the detail belongs in your logs.',
   'lang': 'ts',
   'code': """import { z } from "zod";

const Order = z.object({
  customerId: z.string().uuid(),
  items: z.array(z.object({ sku: z.string().min(1), qty: z.number().int().positive() })).min(1),
});

export async function POST(request: Request) {
  const requestId = crypto.randomUUID();
  let body: unknown;
  try { body = await request.json(); }
  catch { return fail(400, "invalid_json", requestId); }

  const parsed = Order.safeParse(body);
  if (!parsed.success) {
    return Response.json(
      { error: { code: "validation_failed", requestId,
                 fields: parsed.error.issues.map(i => ({ path: i.path.join("."), message: i.message })) } },
      { status: 422 }
    );
  }

  try {
    const order = await createOrder(parsed.data);
    return Response.json(order, { status: 201, headers: { "x-request-id": requestId } });
  } catch (err) {
    log.error({ err, requestId }, "create order failed");
    return fail(500, "internal_error", requestId);   // no stack, no message
  }
}

function fail(status: number, code: string, requestId: string) {
  return Response.json({ error: { code, requestId } }, { status });
}""",
  },
  {'name': 'Auth in a route handler, and why the proxy is not enough',
   'body': 'A route handler is a public URL, so it authorizes on every request: read the session cookie or the bearer token, verify it, and scope every query by the identity it proves. proxy.ts can redirect unauthenticated page requests, and it is a fine coarse gate, but it is not authorization: it does not know whether this user owns this order, and a route handler called directly does not have to pass through it at all. The rule that survives review is one line: the identity comes from the request, and the ownership check happens in the query.',
   'lang': 'ts',
   'code': """// lib/auth.ts
import { cookies } from "next/headers";

export async function requireUser(request: Request) {
  const header = request.headers.get("authorization");
  const token = header?.startsWith("Bearer ") ? header.slice(7) : (await cookies()).get("session")?.value;
  if (!token) return null;
  const claims = await verifyJwt(token);        // signature and expiry
  return claims ? { userId: claims.sub } : null;
}

// app/api/orders/[id]/route.ts
export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const user = await requireUser(request);
  if (!user) return Response.json({ error: "unauthorized" }, { status: 401 });
  const { id } = await params;

  // ownership in the query, not in an if statement after the fetch
  const order = await db.order.findFirst({ where: { id, userId: user.userId } });
  if (!order) return Response.json({ error: "not_found" }, { status: 404 });
  return Response.json(order);
}

// proxy.ts gates pages; it does not replace this
// export const config = { matcher: ["/dashboard/:path*"] };""",
  },
  {'name': 'Idempotency: the header that makes retries safe',
   'body': 'Clients retry, and mobile networks retry more. If a POST creates a payment, a retry must not create a second one. The pattern is an Idempotency-Key header the client generates once per intent, stored with the response, and a unique constraint on the key so a race loses cleanly. The second request returns the stored response instead of doing the work again. The key must be scoped to the user and the endpoint, and the stored response should expire, because a key that lives forever is a table that grows forever.',
   'lang': 'ts',
   'code': """export async function POST(request: Request) {
  const key = request.headers.get("idempotency-key");
  if (!key) return Response.json({ error: "idempotency_key_required" }, { status: 400 });

  const user = await requireUser(request);
  if (!user) return Response.json({ error: "unauthorized" }, { status: 401 });

  // the unique constraint is the guarantee, not the check above it
  const existing = await db.idempotency.findUnique({
    where: { userId_key: { userId: user.userId, key } },
  });
  if (existing) return Response.json(existing.response, { status: existing.status });

  const body = await request.json();
  const result = await db.$transaction(async (tx) => {
    const payment = await charge(body);                       // provider takes the key too
    await tx.idempotency.create({
      data: { userId: user.userId, key, status: 201, response: payment, expiresAt: inDays(1) },
    });
    return payment;
  });

  return Response.json(result, { status: 201 });
}
// a retry with the same key returns the stored body, and no second charge""",
  },
  {'name': 'Webhooks: raw bodies, signatures and replays',
   'body': 'A webhook is an unauthenticated POST from a third party until you verify the signature, and the verification needs the raw body, not the parsed object, because the signature is over bytes. So read request.text(), verify with the provider library, then parse. Handle replay: a provider may deliver the same event twice, and sometimes out of order, so store the event id and ignore duplicates. Respond fast with a 2xx and do the work asynchronously, because a provider that times out will retry and multiply the work.',
   'lang': 'ts',
   'code': """import Stripe from "stripe";
const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);

export async function POST(request: Request) {
  const raw = await request.text();                     // bytes, not JSON
  const signature = request.headers.get("stripe-signature");
  if (!signature) return new Response(null, { status: 400 });

  let event: Stripe.Event;
  try {
    event = stripe.webhooks.constructEvent(raw, signature, process.env.STRIPE_WEBHOOK_SECRET!);
  } catch {
    return new Response(null, { status: 400 });          // forged or tampered
  }

  // replay protection: the event id is the dedupe key
  const seen = await db.webhookEvent.findUnique({ where: { id: event.id } });
  if (seen) return Response.json({ received: true });
  await db.webhookEvent.create({ data: { id: event.id, type: event.type } });

  await enqueue(event);                                  // do the work off the request
  return Response.json({ received: true });              // fast 200 so they stop retrying
}""",
  },
  {'name': 'Rate limiting and quotas',
   'body': 'A public endpoint will be hit by a script, a buggy client loop or someone testing your patience. A token bucket in Redis is the standard answer: one key per identity (user id, or IP for anonymous), a refill rate, and a burst size. Return 429 with Retry-After so a well behaved client backs off, and count the cost per endpoint rather than the requests, because a search is not the same as a login attempt. On a serverless host the limiter must live outside the process, since every instance has its own memory.',
   'lang': 'ts',
   'code': """import { Redis } from "@upstash/redis";
const redis = Redis.fromEnv();

export async function rateLimit(key: string, limit: number, windowSec: number) {
  const bucket = `rl:${key}:${Math.floor(Date.now() / 1000 / windowSec)}`;
  const count = await redis.incr(bucket);
  if (count === 1) await redis.expire(bucket, windowSec);
  return { allowed: count <= limit, remaining: Math.max(0, limit - count) };
}

export async function POST(request: Request) {
  const user = await requireUser(request);
  const key = user?.userId ?? request.headers.get("x-forwarded-for")?.split(",")[0] ?? "anon";

  const { allowed, remaining } = await rateLimit(`login:${key}`, 5, 60);
  if (!allowed) {
    return Response.json({ error: "rate_limited" }, {
      status: 429,
      headers: { "retry-after": "60", "x-ratelimit-remaining": "0" },
    });
  }
  // login: set the cookie, then redirect
  return Response.json({ ok: true }, { headers: { "x-ratelimit-remaining": String(remaining) } });
}""",
  },
  {'name': 'Runtime, timeouts and streaming',
   'body': 'A route handler runs on the Node runtime by default and can be pinned to the edge runtime for low latency and no Node APIs. The choice is a trade: edge has no filesystem, a smaller API surface and shorter limits, Node has everything and slower cold starts. Every host imposes a maximum duration, so a handler that waits on a slow third party needs its own timeout, well inside the platform limit, and a job queue for anything that legitimately takes minutes. Streaming responses are supported, which is how you send progress or an LLM token stream without holding a whole body in memory.',
   'lang': 'ts',
   'code': """// pin the runtime per route, and say why
export const runtime = "nodejs";         // needs the postgres driver, not edge
export const maxDuration = 30;           // seconds, and the host may cap it lower

export async function GET() {
  const upstream = await fetch(process.env.PRICING_URL!, {
    signal: AbortSignal.timeout(3_000),    // your timeout, inside the platform's
  });
  if (!upstream.ok) return Response.json({ error: "upstream_failed" }, { status: 502 });
  return Response.json(await upstream.json());
}

// streaming: the client sees the first bytes immediately
export async function POST(request: Request) {
  const stream = new ReadableStream({
    async start(controller) {
      for await (const chunk of generate(await request.json())) {
        controller.enqueue(new TextEncoder().encode(chunk));
      }
      controller.close();
    },
  });
  return new Response(stream, { headers: { "content-type": "text/plain; charset=utf-8" } });
}""",
  },
]

PAGE['worked'] = [
  {'title': 'The webhook that charged the same customer three times',
   'problem': 'A payment provider posted to /api/webhooks/payments. The handler parsed the body, trusted a header, and inserted an order. When the provider retried after a slow response, two more orders were created, and the customer was charged for all three. The provider said the signature header was there all along.',
   'steps': [
    {'text': 'Reproduce it the way the provider does: post the same body twice and compare the rows.',
     'code': """curl -X POST localhost:3000/api/webhooks/payments -H 'content-type: application/json' -d @event.json
curl -X POST localhost:3000/api/webhooks/payments -H 'content-type: application/json' -d @event.json
# two orders, one payment intent"""},
    {'text': 'Check the signature over the raw body before parsing anything.',
     'code': """const raw = await request.text();
const event = stripe.webhooks.constructEvent(raw, sig, process.env.STRIPE_WEBHOOK_SECRET!);"""},
    {'text': 'Dedupe on the event id, with a unique constraint, so a concurrent retry loses cleanly.',
     'code': """await db.webhookEvent.create({ data: { id: event.id, type: event.type } });
// unique violation on the second delivery means "already handled\""""},
    {'text': 'Return 200 fast and do the work off the request, so the provider stops retrying.',
     'code': """await queue.add("payment.succeeded", event.data.object);
return Response.json({ received: true });"""},
    {'text': 'Prove it with three deliveries of the same event and one order.',
     'code': """# 3 deliveries, 1 order, 0 errors, p99 response 40ms"""}],
   'final': 'A verified signature, an event id that is unique in the database, and a fast 200 with the work queued. The handler is safe to deliver twice, which is the only guarantee a webhook gives you.'},
  {'title': 'The endpoint that returned 200 with an error inside',
   'problem': 'A mobile app showed "order placed" for orders that had failed. The API returned HTTP 200 with {success: false} in the body for validation failures, and the client only checked the status code. Support spent a week reconciling orders that existed in the app and nowhere else.',
   'steps': [
    {'text': 'Reproduce from the client side, which is where the bug is visible.',
     'code': """const res = await fetch("/api/orders", { method: "POST", body: JSON.stringify(bad) });
console.log(res.status, await res.json());     // 200 { success: false }"""},
    {'text': 'Move the failure into the status code, and keep one error shape.',
     'code': """return Response.json({ error: { code: "validation_failed", fields } }, { status: 422 });"""},
    {'text': 'Make the client branch on the status, not on a body flag.',
     'code': """if (!res.ok) throw new ApiError((await res.json()).error);"""},
    {'text': 'Add the contract test: every failure path asserts a 4xx or 5xx and the envelope.',
     'code': """for (const [input, status] of cases) {
  const res = await POST(req(input));
  expect(res.status).toBe(status);
  expect((await res.json()).error.code).toBeDefined();
}"""}],
   'final': 'Failures that are failures at the protocol level, one error envelope for every path, and a contract test per case so a 200 can never mean "it did not work".'},
]

PAGE['worked'] += [
  {'title': 'The report endpoint that hit the platform timeout',
   'problem': 'An admin endpoint generated a PDF from 90 days of orders. It worked for small ranges and returned a 504 after 30 seconds for real ones. The client retried, so each attempt added another full render on the server, and the database connection pool was exhausted within minutes.',
   'steps': [
    {'text': 'Confirm where the time goes, because the fix depends on whether it is CPU or waiting.',
     'code': """# 38s: 31s in the query, 6s rendering, 1s writing the file"""},
    {'text': 'Stop doing the work inside the request: return 202 and a job id.',
     'code': """const job = await queue.add("report", { from, to, userId: user.userId });
return Response.json({ jobId: job.id, statusUrl: `/api/reports/${job.id}` }, { status: 202 });"""},
    {'text': 'Make the status endpoint cheap and honest.',
     'code': """const job = await queue.getJob(id);
return Response.json({ status: await job.getState(), url: job.returnvalue ?? null });"""},
    {'text': 'Add a dedupe key so a retry does not start a second render for the same range.',
     'code': """queue.add("report", payload, { jobId: `report:${userId}:${from}:${to}` });"""},
    {'text': 'Re-measure from the client: time to first response, and time to a downloadable file.',
     'code': """# before: 504 at 30s, 3 retries, pool exhausted
# after:  180ms to the 202, file ready in 42s, one render"""}],
   'final': 'A 202 and a job, a cheap status endpoint, a dedupe key, and a client that polls instead of retrying a timeout. The endpoint now has a bounded cost per request.'},
  {'title': 'The rate limit that locked out an entire office',
   'problem': 'A login endpoint limited by IP address to five attempts a minute. A company with 200 employees behind one NAT gateway hit the limit at 9am, and everyone in that office was locked out of the product while a single attacker elsewhere was unaffected.',
   'steps': [
    {'text': 'Confirm the key is the problem: the limiter was counting a shared IP, not a person.',
     'code': """# 200 users, one public IP, 5 requests per minute
# 429 for everyone after the first five logins of the morning"""},
    {'text': 'Limit the attempt, not the address: key on the account being attacked, with the IP as a secondary signal.',
     'code': """await rateLimit(`login:user:${email}`, 5, 60);          // per account
await rateLimit(`login:ip:${ip}`, 100, 60);              // per address, much higher"""},
    {'text': 'Trust the right header, because behind a proxy request.ip is the proxy.',
     'code': """const ip = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? "unknown";
// and make sure only your proxy can set it"""},
    {'text': 'Add the response headers a client can obey, and a lockout that expires.',
     'code': """headers: { "retry-after": "60", "x-ratelimit-remaining": String(remaining) }"""},
    {'text': 'Test it with a load script that behaves like an office, not like one user.',
     'code': """k6 run --vus 200 --duration 1m login.js     # 0 unexpected 429s"""}],
   'final': 'Per account limiting for the security case, a much higher per address limit for the NAT case, and a load test that models an office rather than a person.'},
]

PAGE['mistakes'] = [
  {'title': 'Trusting the proxy for authorization',
   'wrong': '// proxy.ts redirects /dashboard when there is no cookie, and nothing else checks',
   'right': 'verify the session and the ownership in every route handler',
   'why': 'A proxy redirect protects page navigations; it knows nothing about whether this user owns this order, and a route handler invoked directly does not have to pass through it. You find it as an endpoint that returns another user data when called with a valid session and a guessed id. Read the identity from the request in the handler, and put the ownership check in the query, so a wrong id returns 404 rather than 200.'},
  {'title': 'Parsing a body with no size limit and no error handling',
   'wrong': 'const body = await request.json();',
   'right': 'check content-length, try/catch the parse, and validate with a schema',
   'why': 'request.json() throws on malformed input, so a bad client produces a 500 instead of a 400, and with no size limit a large POST is buffered into memory until the function dies. You find it as 500s with a JSON parse error in the logs, and as memory spikes from one client. Check the length first, wrap the parse, then validate the shape and return 422 with field detail.'},
  {'title': 'Returning 200 with a failure in the body',
   'wrong': 'return Response.json({ success: false, message: "invalid" });',
   'right': 'a 4xx status and one error envelope',
   'why': 'Clients, proxies, retries and dashboards all read the status code, so a 200 that means failure makes the error invisible to everything except the one client that remembered to check a flag. You find it as an app that says "order placed" for orders that do not exist. Put the failure in the status, keep one error shape, and assert both in a contract test per case.'},
  {'title': 'No idempotency on a write endpoint',
   'wrong': 'export async function POST() { await charge(body); }',
   'right': 'an Idempotency-Key header, a unique constraint, and the stored response',
   'why': 'Every client retries: mobile networks drop, gateways time out, users tap twice. Without a key the second request does the work again, and money moves twice. You find it as duplicate rows with the same payload milliseconds apart, and as a support queue full of double charges. Take the key, store the response under a unique constraint, and return the stored one on a retry.'},
  {'title': 'Doing slow work inside the request',
   'wrong': 'export async function POST() { await renderPdf(90); await upload(); }',
   'right': 'a 202 with a job id, and a status endpoint the client polls',
   'why': 'The platform has a maximum duration and the client has a timeout, both shorter than a real report, so the request fails and the retry multiplies the work. You find it as 504s on one endpoint and a database pool that empties at the same time. Queue the job, return 202 with a dedupe key, and make the status endpoint cheap enough to poll.'},
]

PAGE['interview'] = [
  {'q': 'What is a route handler and when do you use one instead of a Server Action?',
   'a': 'A route handler is an HTTP endpoint exported from route.ts, callable by anything: webhooks, mobile apps, partners. A Server Action is for your own UI calling the server, and it is tied to the app. If the caller is not your own page, it is a route handler, because the contract needs a URL, a method and a status code.'},
  {'q': 'Why does the signature check need the raw body?',
   'a': 'Because the signature is computed over the exact bytes. Parsing to JSON and re-serialising changes key order and whitespace, so the verification fails or, worse, you are verifying something different from what you act on. Read request.text(), verify, then parse.'},
  {'q': 'How do you make a POST endpoint safe to retry?',
   'a': 'An Idempotency-Key header generated per intent by the client, a unique constraint on user plus key, the response stored with the key, and the second request returning the stored response. The database constraint is the guarantee; a check before the write is not, because two requests can pass it at once.'},
  {'q': 'Where does authorization belong in an App Router project?',
   'a': 'Next to the data, in the route handler or the query, with the identity read from the request. The proxy can gate page navigations, but it cannot check ownership and does not cover every path into the handler. A query scoped by user id turns an authorization bug into a 404 instead of a leak.'},
  {'q': 'How would you rate limit an endpoint on a serverless host?',
   'a': 'Outside the process: a token bucket in Redis, keyed by identity, with a refill rate and a burst, returning 429 with Retry-After. In process memory it does nothing, because each instance has its own memory and the limit multiplies by the number of instances.'},
  {'q': 'What status codes do you return for the common failures?',
   'a': '400 for a malformed request, 401 for no valid identity, 403 for a valid identity without permission, 404 when the resource is not visible to this user, 409 for a conflict like a duplicate key, 422 for a body that parses but fails validation, 429 for rate limits, and 502 when a dependency failed rather than you.'},
  {'q': 'How do you handle a webhook that must not be lost?',
   'a': 'Verify the signature, store the event id with a unique constraint, enqueue the work, and return 200 fast. If the queue write fails, return a 5xx so the provider retries. Dedupe on the event id makes the retry harmless, which is the only way to be at least once without acting twice.'},
  {'q': 'Node or edge runtime for an API route?',
   'a': 'Node by default, because it has the full API surface and every driver works. Edge when latency to the user dominates and the handler only needs fetch and Web APIs, accepting shorter limits and no filesystem. The decision is per route, and it should be written in the file so the next person does not guess.'},
  {'q': 'How do you stop a slow third party from taking your endpoint down?',
   'a': 'A timeout on the outbound call, shorter than the platform limit; a bounded retry with backoff for transient failures; a circuit breaker when the dependency is known to fail; and a queue for work that does not have to finish inside the request. Without the timeout, the endpoint waits as long as the dependency does and holds a slot.'},
  {'q': 'How do you test a route handler properly?',
   'a': 'Call the exported function with a real Request and assert the status, the headers and the body, not just the payload. Then add the cases that fail: no session, another user id, malformed JSON, a body over the limit, a duplicate idempotency key. Those are the paths that break in production and the ones a happy path test never touches.'},
]

PAGE['practice'] = [
  {'task': 'Build a webhook endpoint for a provider of your choice: signature verification over the raw body, event id dedupe, a queue, and a test that delivers the same event three times and asserts one effect.',
   'good': 'Three deliveries, one row, a 200 within 100ms, and a rejected request with a tampered signature. A good answer explains why the raw body matters and what happens if the queue write fails.'},
  {'task': 'Add idempotency to a write endpoint and prove it: fire the same request twice concurrently and assert one effect and two identical responses.',
   'good': 'A unique constraint doing the work, the stored response returned on the retry, and a test that runs the two requests in parallel. A good answer says why a check before the insert is not enough.'},
  {'task': 'Take an endpoint that returns 200 with an error flag and convert it to a status code contract with one envelope, then write the contract test for every failure path.',
   'good': 'A table of cases with the status each returns, the same envelope for all of them, and a client that branches on res.ok. A good answer mentions what the mobile app has to change.'},
]

PAGE['next'] = [
  ('Next.js, route handlers', 'https://nextjs.org/docs/app/api-reference/file-conventions/route'),
  ('Next.js, route handler and caching behaviour', 'https://nextjs.org/docs/app/getting-started/route-handlers'),
  ('MDN, HTTP response status codes', 'https://developer.mozilla.org/en-US/docs/Web/HTTP/Status'),
  ('Stripe, idempotent requests', 'https://docs.stripe.com/api/idempotent_requests'),
]

COMPANY = [
 {'title': 'The partner integration that broke on a Friday deploy',
  'context': 'A logistics partner called an order status endpoint on a Next.js app. A deploy renamed a field from order_id to orderId, because the internal TypeScript style said camelCase. The partner parser broke, their retries piled up, and the first anyone knew was a support ticket on Saturday morning.',
  'flow': [
   {'step': 'The response shape was whatever the internal type happened to be, so a refactor became a breaking change.',
    'code': """return Response.json({ order_id: order.id, status: order.status });   // then renamed"""},
   {'step': 'There was no version in the path and no contract test, so nothing caught the rename.',
    'code': """// /api/orders/4471     one shape, forever, for every consumer"""},
   {'step': 'The fix was an explicit version and a mapping layer, so the internal model can change freely.',
    'code': """// /api/v1/orders/4471  -> a response mapper, not the domain object
return Response.json(toV1(order));"""},
   {'step': 'The contract went into a test with the partner example payload committed as a fixture.',
    'code': """expect(await GET(req, ctx)).toMatchSnapshot();   // any shape change fails CI"""}],
  'failures': [
   {'what': 'The field rename was reviewed as an internal change.',
    'why': 'A response body is a public interface, and the internal type it happens to match is a coincidence: renaming it is a breaking change for every consumer you cannot see.',
    'fix': 'Map the domain object to a response type at the boundary, version the path, and snapshot the response in a test so a rename is a failing build.'},
   {'what': 'The first fix was to ask the partner to accept both fields.',
    'why': 'Coordination with an external team takes days, and the next internal refactor would need the same conversation, so the coupling stayed.',
    'fix': 'Put the compatibility in your code, not in their parser: accept both shapes on input, emit the documented one on output.'},
   {'what': 'Nobody knew which endpoints were public.',
    'why': 'Handlers for the UI and endpoints for partners lived in the same folder with no marker, so "is this used externally" had no answer in the code.',
    'fix': 'Name the public ones: a folder per version, a comment, and an OpenAPI document generated from the schemas you validate with.'}],
  'question': 'Which of your endpoints can someone outside your team call, and how would you know if you broke one?'},
 {'title': 'The public report endpoint that took the database down at 9am',
  'context': 'A dashboard exposed an unauthenticated summary endpoint because it only returned aggregate numbers. At 9am a customer script called it every 200ms, the aggregate query ran for two seconds each time, and the connection pool was gone within minutes.',
  'flow': [
   {'step': 'An expensive query was reachable without a key, so one script could consume every connection.',
    'code': """const rows = await db.$queryRaw`SELECT date_trunc('day', placed_at) AS day, count(*) FROM orders GROUP BY day`;   // 2s"""},
   {'step': 'Nothing counted requests, so the pattern was invisible until the pool was exhausted.',
    'code': """// no limiter, no metric, no cache"""},
   {'step': 'The fix was three layers: authenticate, cache for a minute, and limit per key.',
    'code': """const cached = await redis.get(key) ?? await computeAndCache(key, 60);
if (!(await rateLimit(`report:${user.id}`, 30, 60)).allowed) return tooManyRequests();"""},
   {'step': 'The query itself was made cheap with a materialised daily rollup, so even a cache miss is fast.',
    'code': """SELECT * FROM daily_rollup WHERE day >= now() - interval '90 days';   // 12ms"""}],
  'failures': [
   {'what': 'The endpoint was left open because it "only returns aggregates".',
    'why': 'Aggregates over a large table are the most expensive queries in the system, and an open endpoint that computes one is a free denial of service.',
    'fix': 'Authenticate it, cache it, limit it, and make the underlying query cheap with a rollup table. Any one of those alone would have prevented the outage.'},
   {'what': 'The cache was added without the identity in the key.',
    'why': 'A shared cache key leaked one customer numbers to another, which is worse than the outage it was meant to fix.',
    'fix': 'Include the identity in the key, or cache the shared aggregate and filter per user after it.'},
   {'what': 'The rate limiter was in process memory.',
    'why': 'On a serverless host each instance has its own memory, so 30 per minute became 30 per instance per minute, and the instance count was elastic.',
    'fix': 'Put the counter in Redis, keyed by identity and window, so the limit is global regardless of how many instances run.'}],
  'question': 'Which endpoint would a script with no key hammer first, and what stops it?'},
]

PROJECTS = [
 {'title': 'A webhook endpoint you can trust',
  'brief': 'Build a webhook receiver: raw body signature verification, event id dedupe with a unique constraint, enqueue and return fast, and a replay test that delivers the same event three times.',
  'time': 'A weekend',
  'stack': 'Next.js route handlers, Postgres or SQLite, a queue table if you have no broker',
  'steps': [
   {'text': 'Read the raw body and verify the signature before parsing anything.',
    'code': """const raw = await request.text(); const event = verify(raw, sig);"""},
   {'text': 'Store the event id with a unique constraint, so a duplicate delivery loses cleanly.',
    'code': """await db.webhookEvent.create({ data: { id: event.id, type: event.type } });"""},
   {'text': 'Enqueue the work and return 200 within 100ms.',
    'code': """await db.job.create({ data: { kind: "payment", payload: event.data } });
return Response.json({ received: true });"""},
   {'text': 'Prove it: three deliveries, one effect, and a tampered signature rejected.',
    'code': """curl -X POST https://api.example.com/api/webhooks/stripe -H 'stripe-signature: t=...,v1=...' -d @event.json   # x3 -> 1 job row, 3 x 200"""}],
  'done': ['One effect from three deliveries.', 'A 400 for a tampered signature with no database write.', 'A response under 100ms measured with curl.', 'A job row the worker picks up, so the work survives a restart.'],
  'learn': 'A webhook is at least once by design, so the handler has to be idempotent by design.'},
 {'title': 'An idempotent payments endpoint with a rate limit',
  'brief': 'Build a payments endpoint that takes an Idempotency-Key, charges a provider, stores the response, returns it on a retry, and limits requests per user in Redis.',
  'time': 'A weekend',
  'stack': 'Next.js, Redis, a mock payment provider',
  'steps': [
   {'text': 'Require the key and store it with a unique constraint on user plus key.',
    'code': """@@unique([userId, key])"""},
   {'text': 'Charge inside a transaction that also writes the stored response, passing the key to the provider.',
    'code': """await provider.charge({ amount, idempotencyKey: key });"""},
   {'text': 'Return the stored response for a repeat, including the original status code.',
    'code': """return Response.json(existing.response, { status: existing.status });"""},
   {'text': 'Add the limiter and the contract tests, including two concurrent requests with the same key.',
    'code': """await Promise.all([POST(req), POST(req)]);   // one charge, two identical bodies"""}],
  'done': ['Two concurrent requests, one charge.', 'A 429 with Retry-After when the limit is hit.', 'Contract tests for 400, 401, 409, 422 and 429.', 'A stored response that expires, so the table does not grow forever.'],
  'learn': 'Idempotency is a database constraint plus a stored response, not a check in application code.'},
 {'title': 'A versioned, contract tested API surface',
  'brief': 'Turn three internal endpoints into a public API: versioned paths, response mappers, one error envelope, an OpenAPI document generated from the validation schemas, and snapshot tests on every response.',
  'time': 'A weekend',
  'stack': 'Next.js, Zod, zod-to-openapi, Vitest',
  'steps': [
   {'text': 'Separate the domain model from the response type, and map explicitly.',
    'code': """return Response.json(toV1Order(order));"""},
   {'text': 'Generate the OpenAPI document from the same schemas you validate with.',
    'code': """registry.registerPath({ method: "get", path: "/api/v1/orders/{id}", responses: { 200: { description: "the order", content: { "application/json": { schema: OrderSchema } } } } });"""},
   {'text': 'Snapshot every response in a test, so a field rename fails CI.',
    'code': """expect(res).toMatchSnapshot();"""},
   {'text': 'Add one breaking change behind v2 and show v1 still works.',
    'code': """// both routes, one domain model, two mappers"""}],
  'done': ['An OpenAPI document that matches the code because both come from the schemas.', 'A snapshot test that fails on a field rename.', 'Two versions served from one implementation.', 'A note on when v1 gets retired.'],
  'learn': 'A public endpoint is a contract, and the only way to keep a contract is to test the shape you emit.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "fundamentals", "system design", "system design",
                   "practical", "practical", "practical", "system design", "practical"]

VIDEOS = {
 'Route handlers: the HTTP surface of an app router project': {
  'id': 'bD_Be8WiFvg',
  'title': 'Next.js 15 Tutorial - 36 - Handling GET Requests', 'channel': 'Codevolution', 'length': '2:55', 'views': '28K',
  'why': 'Under three minutes to see a route handler created, called with curl and returning JSON, which is the whole mental model before the details matter.'},
 'Reading a request: params, query, body and size limits': {
  'id': 't9y3DSmir6A',
  'title': 'Next.js Dynamic Route Handler Explained | Dynamic API Routes in Next.js', 'channel': 'College Coders', 'length': '7:37', 'views': '551',
  'why': 'A small channel, and it is one of the few that shows a dynamic segment being read inside a route handler, which is where the params Promise trips people up.'},
 'Validation and the error contract': {
  'id': 'dcicL7Nmahg',
  'title': 'Data Validation on Next.js API Route Handlers with Zod', 'channel': 'Sakura Dev', 'length': '15:42', 'views': '3.3K',
  'why': 'Exactly the topic: a Zod schema at the edge of a route handler and the failure response it produces. Small channel, and the closest match found.'},
 'Auth in a route handler, and why the proxy is not enough': {
  'id': 'N_sUsq_y10U',
  'title': 'Next.js Patterns: Authentication (Best Practices for Server Components, Actions, Middleware)', 'channel': 'Delba', 'length': '12:14', 'views': '249,509',
  'why': 'From the Next.js team: where auth checks belong across components, actions and middleware, which is exactly the boundary this concept argues about. Watch it after reading why the proxy alone is not authorization.'},
 'Idempotency: the header that makes retries safe': {
  'id': 'm6DtqSb1BDM',
  'title': 'Build a robust Payments service using Idempotency Keys', 'channel': 'Arpit Bhayani', 'length': '16:36', 'views': '93K',
  'why': 'The best explanation found of why a retry creates a second payment and how a key plus a constraint prevents it, with the storage and race conditions covered.'},
 'Webhooks: raw bodies, signatures and replays': {
  'id': 'St1U1nuU-04',
  'title': 'Stripe Webhook Signature Error - Fix Raw Body and whsec Secret', 'channel': 'PatchM8', 'length': '1:23', 'views': '64',
  'why': 'A 64 view video, and it is the specific failure everyone hits first: parsing the JSON before verifying the signature. Ninety seconds, and it saves an afternoon.'},
 'Rate limiting and quotas': {
  'id': 'hFNnNVawHhk',
  'title': 'Redis Full Course 2026 | Caching, Rate Limiting, Pub/Sub', 'channel': 'Sangam Mukherjee', 'length': '138:27', 'views': '23,894',
  'why': 'A long course, so use the rate limiting section: counters, windows and the Redis commands behind a token bucket. It is the only substantial treatment of the mechanism found.'},
 'Runtime, timeouts and streaming': {
  'id': 'WT27vtx9_1g',
  'title': 'Node vs Edge vs VPS | Next.js Production Reality', 'channel': 'Death Code', 'length': '15:25', 'views': '66',
  'why': 'A 66 view video that compares the runtimes by actually deploying the same route on each, which is the decision this concept asks you to make deliberately.'},
}

DIAGRAMS = {"concept": {
  'Route handlers: the HTTP surface of an app router project': {
    'svg': chain([
      {'t': 'Request hits the URL', 's': 'matched to app/api/orders/route.ts', 'f': 'fails here: a typo in the folder means a 404 nobody notices until a partner calls'},
      {'t': 'Method dispatch', 's': 'GET, POST and friends by export name', 'f': 'fails here: no export for that method returns 405, which is correct and often unexpected'},
      {'t': 'Handler runs', 's': 'parse, authorize, delegate', 'f': 'fails here: the body is parsed before the session is checked, so unauthenticated work happens'},
      {'t': 'Response returned', 's': 'status, headers, body', 'f': 'fails here: per user data returned with a cacheable header'},
      {'t': 'Client or platform', 's': 'a browser, an app, or a provider retrying', 'f': 'fails here: no idempotency means the retry does the work again'},
    ]),
    'caption': 'One call into a route handler, and the five places it goes wrong.',
    'steps': steps(
      ('Request hits the URL', 'is matched to a route file by path', 'a Request, and the route context', 'a folder typo or a route group mistake produces a 404 that only shows up when an external caller tries it: test the URL, not the function'),
      ('Method dispatch', 'calls the export named after the HTTP method', 'a handler invocation, or 405', 'only the methods you export exist, so a PUT that was never written returns 405: that is correct, and it is also how a client discovers your surface'),
      ('Handler runs', 'parses, authorizes, delegates and responds', 'a Response object', 'parsing the body before checking the session means unauthenticated callers can make the server do work: authorize first, then parse'),
      ('Response returned', 'carries the status and headers that decide caching', 'bytes and headers to the caller', 'per user data with a cacheable header is a data leak through a shared cache: set private, no-store on anything identity scoped'),
      ('Client or platform', 'may retry, cache or ignore the response', 'a second identical request', 'a write with no idempotency key turns a retry into a duplicate: the key and the constraint are what make retries safe')),
  },
  'Webhooks: raw bodies, signatures and replays': {
    'svg': chain([
      {'t': 'Provider posts an event', 's': 'signed, and retried on failure', 'f': 'fails here: the endpoint is public, so anyone can post to it'},
      {'t': 'Read the raw body', 's': 'bytes, not parsed JSON', 'f': 'fails here: parsing first changes the bytes and the signature never verifies'},
      {'t': 'Verify the signature', 's': 'the provider secret, the timestamp', 'f': 'fails here: a skipped check means a forged event creates a real order'},
      {'t': 'Dedupe by event id', 's': 'a unique constraint in the database', 'f': 'fails here: a retry after a timeout does the work twice'},
      {'t': 'Enqueue and return 200', 's': 'fast, so the provider stops retrying', 'f': 'fails here: slow work in the request causes the retry that causes the duplicate'},
    ]),
    'caption': 'One webhook delivery, and the five things that must be true before you trust it.',
    'steps': steps(
      ('Provider posts an event', 'delivers at least once, with retries', 'an HTTP request with a signature header', 'the URL is public, so the signature is the only thing separating the provider from an attacker: treat an unsigned request as hostile'),
      ('Read the raw body', 'keeps the exact bytes the signature covers', 'a string, still unparsed', 'calling request.json() first re-serialises the body, so verification fails or verifies different bytes: read text, verify, then parse'),
      ('Verify the signature', 'proves the sender and that the payload was not altered', 'a verified event object', 'skipping it is the bug that creates orders from forged requests, and it is invisible in testing because your own test payloads are unsigned'),
      ('Dedupe by event id', 'turns at least once delivery into one effect', 'one row per event, or a clean conflict', 'a retry after your timeout arrives with the same id: without the constraint you process it again, which for a payment means charging twice'),
      ('Enqueue and return 200', 'ends the delivery quickly', 'a 2xx, and a job waiting', 'doing the work inline makes the response slow, the provider retries, and the retry multiplies the work you were already too slow to finish')),
  },
}}
C = []

C.append({
 "name": "Route handlers: the HTTP surface of an app router",
 "lang": "ts",
 "body": "A route handler is a function exported per HTTP method from a file whose path is the URL, and it is the place where the framework stops being a framework and you are writing HTTP. The file lives under app, the folder names are the segments, a folder in brackets is a dynamic segment, and a folder in parentheses is a group that does not appear in the URL, which is how you organise code without changing addresses. The handler receives a Request and returns a Response, so anything the platform offers for those two objects works, and the framework's own helpers are conveniences on top. Then the parts that are decisions rather than syntax: the runtime, because edge and node have different APIs; the caching behaviour, because a GET handler is cached by default in some versions and a fetch inside it carries its own cache policy; and the fact that a handler is stateless between requests, so anything that has to survive belongs in a database or a cache rather than a module level variable. Route handlers are for the endpoints a client outside the app calls: webhooks, mobile clients, third parties, and the odd server side integration. The mistake people make is building every endpoint as a route handler when the app's own pages can call a server action or read the data directly in a server component, which adds a network hop and a serialisation boundary for nothing.",
 "code": """// app/api/orders/[id]/route.ts
import { NextRequest, NextResponse } from "next/server";

type Params = { params: Promise<{ id: string }> };

export async function GET(request: NextRequest, { params }: Params) {
  const { id } = await params;
  const order = await findOrder(id);
  if (!order) {
    return NextResponse.json({ error: "not_found" }, { status: 404 });
  }
  return NextResponse.json(order, {
    headers: { "cache-control": "private, max-age=0, must-revalidate" },
  });
}

export async function PATCH(request: NextRequest, { params }: Params) {
  const { id } = await params;
  const body = await request.json();
  const updated = await updateOrder(id, body);
  return NextResponse.json(updated, { status: 200 });
}

export async function DELETE(_request: NextRequest, { params }: Params) {
  const { id } = await params;
  const deleted = await deleteOrder(id);
  return deleted
    ? new Response(null, { status: 204 })
    : NextResponse.json({ error: "not_found" }, { status: 404 });
}

// a folder in parentheses is a group: app/(internal)/api/health/route.ts serves /api/health
export async function HEAD() {
  return new Response(null, { status: 200 });
}

async function findOrder(id: string) {
  return id === "o-1" ? { id, totalCents: 4200 } : null;
}
async function updateOrder(id: string, body: unknown) {
  return { id, body };
}
async function deleteOrder(id: string) {
  return id === "o-1";
}""",
})

C.append({
 "name": "Reading a request: params, query, body and size",
 "lang": "ts",
 "body": "Everything a route handler receives is untrusted, and the four places it comes from each need their own treatment. The path params are already decoded by the framework, but they are still strings, so an id that should be a uuid has to be validated rather than passed to the database. The query string is a URLSearchParams, so a repeated key is an array, a missing key is null, and everything is a string, which is why a page parameter arrives as the text twenty and has to be parsed with a bound rather than trusted. The body has to be read as a stream, so the size limit is a platform setting rather than something you check after reading a hundred megabytes into memory, and the content type decides whether it is JSON, form data or a file. The headers are where authentication, content negotiation and idempotency live, and header names are case insensitive while the lookup in the Request object is not, which is why you always use the get method rather than indexing the object. Then the client's address, which behind a proxy is in a forwarded header that a client can also set, so it is only trustworthy when your own proxy overwrites it. The mistake people make is parsing the body in a route handler that only needs one query parameter, which reads the whole payload before it can reject the request.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest) {
  const search = request.nextUrl.searchParams;
  const rawPage = search.get("page") ?? "1";
  const page = Number.parseInt(rawPage, 10);
  if (!Number.isInteger(page) || page < 1 || page > 1000) {
    return NextResponse.json({ error: "invalid_page" }, { status: 400 });
  }

  const statuses = search.getAll("status");        // repeated key becomes an array
  const cursor = search.get("cursor");             // absent is null

  const idempotencyKey = request.headers.get("idempotency-key");
  const contentType = request.headers.get("content-type") ?? "";

  return NextResponse.json({ page, statuses, cursor, idempotencyKey, contentType });
}

export async function POST(request: NextRequest) {
  const contentType = request.headers.get("content-type") ?? "";
  if (!contentType.startsWith("application/json")) {
    return NextResponse.json({ error: "unsupported_media_type" }, { status: 415 });
  }

  const declared = Number(request.headers.get("content-length") ?? "0");
  if (declared > 64 * 1024) {
    return NextResponse.json({ error: "payload_too_large" }, { status: 413 });
  }

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "invalid_json" }, { status: 400 });
  }

  // the forwarded header is only trustworthy if your own proxy overwrites it
  const forwardedFor = request.headers.get("x-forwarded-for");
  const clientIp = forwardedFor ? forwardedFor.split(",")[0].trim() : "unknown";

  return NextResponse.json({ ok: true, clientIp, received: body }, { status: 201 });
}""",
})

C.append({
 "name": "Validation and the error contract",
 "lang": "ts",
 "body": "Validation in a route handler has to answer three questions with one answer: what shape is acceptable, what happens when it is not, and how does the caller tell a client mistake from a server fault. A schema library gives the first, and the second is a decision you make once: a 400 with a machine readable code and a list of fields, not a stack trace and not a sentence. The third is the contract, and the useful shape is a stable envelope with a code, a message for a human, and optionally the field errors, returned for every failure from every handler, so the client has one parser rather than a special case per endpoint. Then the distinction that matters operationally: a validation failure is a 422 or a 400 and is logged at debug, a not found is a 404, an authentication failure is a 401, an authorisation failure is a 403, and anything else is a 500 that gets logged with an id the client can quote. Zod, Valibot or a hand written parser all work, and the important property is that the parsed result is a new typed value rather than the original object, so nothing unvalidated reaches the next line. The mistake people make is validating in the handler and then passing the raw body to the database as well, which makes the schema advisory rather than binding.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";

const CreateOrder = z.object({
  customerId: z.string().uuid(),
  lines: z.array(
    z.object({
      sku: z.string().min(1).max(64),
      quantity: z.number().int().min(1).max(100),
    }),
  ).min(1).max(50),
});

type ApiError = { error: { code: string; message: string; fields?: Record<string, string[]> } };

function fail(code: string, message: string, status: number, fields?: Record<string, string[]>): NextResponse<ApiError> {
  return NextResponse.json({ error: { code, message, fields } }, { status });
}

export async function POST(request: NextRequest) {
  let raw: unknown;
  try {
    raw = await request.json();
  } catch {
    return fail("invalid_json", "body is not valid JSON", 400);
  }

  const parsed = CreateOrder.safeParse(raw);
  if (!parsed.success) {
    return fail("validation_failed", "one or more fields are invalid", 422,
      parsed.error.flatten().fieldErrors);
  }

  const input = parsed.data;                    // typed, and the only value used below
  try {
    const order = await createOrder(input);
    return NextResponse.json(order, { status: 201 });
  } catch (error) {
    const requestId = crypto.randomUUID();
    console.error("order_create_failed", { requestId, error });
    return fail("internal_error", "could not create the order", 500, { requestId: [requestId] });
  }
}

async function createOrder(input: z.infer<typeof CreateOrder>) {
  return { id: "o-1", ...input };
}""",
})

C.append({
 "name": "Auth in a route handler, and why the proxy is not enough",
 "lang": "ts",
 "body": "Authentication in a route handler is a verification step, not a redirect: the handler reads the credential, verifies it against the issuer, and decides whether the request proceeds. A middleware or proxy runs before the handler and can reject a request early, which is good for cheap checks such as is there a session cookie at all, and it is the wrong place for the decision, because middleware does not know what the handler does, it runs on the edge runtime with a limited API surface, and a matcher that misses a path silently leaves an endpoint unauthenticated. So the pattern is: middleware for the coarse gate, the handler for the real check, and the authorisation decision next to the data it protects. Verify a token properly, which means the signature against the issuer's keys, the audience, the issuer and the expiry, rather than decoding the payload and reading the claims, and cache the keys rather than fetching them per request. Then the session cookie, which is HttpOnly, Secure and SameSite, and which the handler reads from the cookie jar rather than from a header the client can set. The mistake people make is trusting a header such as x-user-id that a proxy sets, without ensuring the proxy strips it from the incoming request, which turns a convenience into an authentication bypass.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";
import { jwtVerify, createRemoteJWKSet } from "jose";

const JWKS = createRemoteJWKSet(new URL(process.env.JWKS_URL ?? "https://idp.example.com/.well-known/jwks.json"));
const ISSUER = process.env.JWT_ISSUER ?? "https://idp.example.com";
const AUDIENCE = process.env.JWT_AUDIENCE ?? "api";

type Principal = { sub: string; scopes: string[] };

async function principalFrom(request: NextRequest): Promise<Principal | null> {
  const header = request.headers.get("authorization") ?? "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : null;
  if (!token) return null;

  try {
    const { payload } = await jwtVerify(token, JWKS, { issuer: ISSUER, audience: AUDIENCE });
    const scopes = typeof payload.scope === "string" ? payload.scope.split(" ") : [];
    return { sub: String(payload.sub), scopes };
  } catch {
    return null;
  }
}

export async function GET(request: NextRequest) {
  const principal = await principalFrom(request);
  if (!principal) {
    return NextResponse.json({ error: "unauthorized" }, { status: 401 });
  }
  if (!principal.scopes.includes("orders:read")) {
    return NextResponse.json({ error: "forbidden" }, { status: 403 });
  }
  return NextResponse.json({ orders: [], for: principal.sub });
}

// middleware is a coarse gate, and a matcher that misses a path leaves it open
// middleware.ts
// export const config = { matcher: ["/api/orders/:path*", "/api/invoices/:path*"] };""",
})

C.append({
 "name": "Idempotency: the header that makes retries safe",
 "lang": "ts",
 "body": "A client that times out does not know whether the request succeeded, so it retries, and a route handler that creates a row on every POST turns one order into two. The fix is an idempotency key: the client generates a value per logical attempt, sends it in a header, and the server stores the outcome against that key so a replay returns the original response instead of doing the work again. The implementation details are what make it correct. The key has to be scoped to the caller, or one client's key can read another's response. The record has to be written in the same transaction as the effect, or a crash between them loses the mapping. A second request that arrives while the first is still running needs a defined answer, usually a 409 conflict rather than a duplicate execution. The stored response needs a TTL long enough to cover the client's retry window, and the payload should be hashed so a key reused with a different body is rejected rather than answered with the wrong result. Then the retry side: a client should retry only on a network error, a timeout or a 5xx, never on a 4xx, and with exponential backoff and jitter. The mistake people make is accepting the header and never storing anything, which is worse than not having it, because the client now believes retries are safe.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";
import { createHash } from "node:crypto";

type Stored = { requestHash: string; status: number; body: unknown };

export async function POST(request: NextRequest) {
  const key = request.headers.get("idempotency-key");
  if (!key || key.length < 8 || key.length > 128) {
    return NextResponse.json({ error: "idempotency_key_required" }, { status: 400 });
  }

  const raw = await request.text();
  const requestHash = createHash("sha256").update(raw).digest("hex");
  const caller = request.headers.get("authorization") ?? "anonymous";
  const scopedKey = caller.slice(-16) + ":" + key;

  const existing = await store.get(scopedKey);
  if (existing) {
    if (existing.requestHash !== requestHash) {
      return NextResponse.json({ error: "idempotency_key_reused" }, { status: 422 });
    }
    return NextResponse.json(existing.body, { status: existing.status });
  }

  const claimed = await store.claim(scopedKey, requestHash);
  if (!claimed) {
    return NextResponse.json({ error: "request_in_progress" }, { status: 409 });
  }

  try {
    const order = await createOrder(JSON.parse(raw));
    const body = { id: order.id };
    await store.complete(scopedKey, { requestHash, status: 201, body }, 24 * 60 * 60);
    return NextResponse.json(body, { status: 201 });
  } catch (error) {
    await store.release(scopedKey);
    console.error("order_create_failed", error);
    return NextResponse.json({ error: "internal_error" }, { status: 500 });
  }
}

async function createOrder(input: { customerId?: string }) {
  return { id: "o-" + Math.random().toString(36).slice(2, 8), input };
}

const store = {
  rows: new Map<string, Stored>(),
  async get(key: string) {
    return this.rows.get(key) ?? null;
  },
  async claim(key: string, requestHash: string) {
    if (this.rows.has(key)) return false;
    this.rows.set(key, { requestHash, status: 0, body: null });
    return true;
  },
  async complete(key: string, value: Stored, _ttlSeconds: number) {
    this.rows.set(key, value);
  },
  async release(key: string) {
    this.rows.delete(key);
  },
};""",
})

C.append({
 "name": "Webhooks: raw bodies, signatures and replays",
 "lang": "ts",
 "body": "A webhook is an unauthenticated endpoint that anyone on the internet can call, so the only thing that makes it trustworthy is a signature over the exact bytes the provider sent. That means the body has to be read as raw text or an array buffer, before any JSON parsing, because parsing and re-serialising changes the bytes and the signature no longer matches. The signature is an HMAC over the timestamp and the payload with a shared secret, compared with a timing safe function, and the timestamp is checked against a tolerance so a captured request cannot be replayed a week later. Then the operational rules: respond quickly with a 2xx and do the work asynchronously, because a slow handler makes the provider retry and you get duplicates; store the provider's event id and ignore a repeat, since providers deliver at least once; and handle out of order delivery, because two events for the same object can arrive in either order, so the handler should compare versions or timestamps rather than assume sequence. Keep the secret per environment and rotate it with an overlap, and log the event id for every request so a missing event can be traced. The mistake people make is verifying the signature against the parsed object or against JSON.stringify of it, which passes in testing and fails in production the moment a provider changes whitespace.",
 "code": """// app/api/webhooks/stripe/route.ts
import { NextRequest, NextResponse } from "next/server";
import { createHmac, timingSafeEqual } from "node:crypto";

const SECRET = process.env.WEBHOOK_SECRET ?? "";
const TOLERANCE_SECONDS = 300;

function verify(raw: string, header: string | null): boolean {
  if (!header) return false;
  const parts = new Map(header.split(",").map((p) => p.split("=") as [string, string]));
  const timestamp = Number(parts.get("t"));
  const provided = parts.get("v1");
  if (!timestamp || !provided) return false;
  if (Math.abs(Date.now() / 1000 - timestamp) > TOLERANCE_SECONDS) return false;

  const expected = createHmac("sha256", SECRET).update(timestamp + "." + raw).digest("hex");
  const a = Buffer.from(expected, "utf8");
  const b = Buffer.from(provided, "utf8");
  return a.length === b.length && timingSafeEqual(a, b);
}

export async function POST(request: NextRequest) {
  const raw = await request.text();                 // raw bytes, before any parsing
  if (!verify(raw, request.headers.get("stripe-signature"))) {
    return NextResponse.json({ error: "invalid_signature" }, { status: 400 });
  }

  const event = JSON.parse(raw) as { id: string; type: string; created: number; data: object };

  const seen = await events.seen(event.id);
  if (seen) {
    return NextResponse.json({ received: true, duplicate: true });
  }
  await events.record(event.id, event.type);

  // out of order delivery: compare the version, do not assume sequence
  await events.enqueue({ id: event.id, type: event.type, createdAt: event.created, payload: event.data });

  return NextResponse.json({ received: true }, { status: 200 });
}

const events = {
  ids: new Set<string>(),
  async seen(id: string) {
    return this.ids.has(id);
  },
  async record(id: string, _type: string) {
    this.ids.add(id);
  },
  async enqueue(_job: { id: string; type: string; createdAt: number; payload: object }) {
    return true;
  },
};""",
})

C.append({
 "name": "Rate limiting and quotas",
 "lang": "ts",
 "body": "Rate limiting is a policy about fairness and cost, and the design question is what the limit is per, which is almost never the IP address alone. Per user or per API key is the useful dimension, because a shared office IP is one address for a hundred people and a mobile network is one address for thousands. Then the algorithm: a fixed window is simple and lets a caller burst twice the limit across a boundary; a sliding window or a token bucket is fairer and costs a little more state. In a serverless deployment the counter has to live in a shared store, because each instance has its own memory, so the limit is enforced with an atomic increment in a cache with a TTL rather than in a module level variable. The response matters as much as the limit: a 429 with a retry-after header and a limit header tells a well behaved client how to back off, and the absence of them turns a throttle into a retry storm. Then the distinction between a rate limit and a quota, since a plan with a monthly allowance is a different counter with a different window and a different error. The mistake people make is adding a limit in middleware that returns 429 for every path, including the health check and the login, so an incident causes a lockout rather than a slowdown.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";

type Bucket = { tokens: number; updatedAt: number };
const buckets = new Map<string, Bucket>();          // in production: Redis, atomic

const CAPACITY = 60;
const REFILL_PER_SECOND = 1;

function take(key: string): { allowed: boolean; remaining: number; retryAfter: number } {
  const now = Date.now();
  const bucket = buckets.get(key) ?? { tokens: CAPACITY, updatedAt: now };
  const elapsed = (now - bucket.updatedAt) / 1000;
  bucket.tokens = Math.min(CAPACITY, bucket.tokens + elapsed * REFILL_PER_SECOND);
  bucket.updatedAt = now;

  if (bucket.tokens < 1) {
    buckets.set(key, bucket);
    return { allowed: false, remaining: 0, retryAfter: Math.ceil((1 - bucket.tokens) / REFILL_PER_SECOND) };
  }

  bucket.tokens -= 1;
  buckets.set(key, bucket);
  return { allowed: true, remaining: Math.floor(bucket.tokens), retryAfter: 0 };
}

export async function GET(request: NextRequest) {
  const apiKey = request.headers.get("x-api-key") ?? "anonymous";
  const limit = take(apiKey);

  if (!limit.allowed) {
    return NextResponse.json(
      { error: "rate_limited" },
      { status: 429, headers: { "retry-after": String(limit.retryAfter), "x-ratelimit-limit": String(CAPACITY) } },
    );
  }

  return NextResponse.json(
    { orders: [] },
    { headers: { "x-ratelimit-remaining": String(limit.remaining), "x-ratelimit-limit": String(CAPACITY) } },
  );
}

// the health check and the login must not share the bucket with the API
// middleware.ts: skip the limiter for /api/health and /api/auth/*""",
})

C.append({
 "name": "Runtime, timeouts and streaming",
 "lang": "ts",
 "body": "A route handler runs on one of two runtimes and the choice changes what you can do rather than how fast it is. The node runtime gives you the full API surface, a database driver, a filesystem and long lived connections. The edge runtime is a smaller, faster starting environment with web standard APIs only, no filesystem, and a driver that has to be HTTP based. The runtime is declared per route, so a codebase can mix them, and the mistake is importing a node only module into an edge route, which fails at build time in some cases and at request time in others. Then the limits: a platform imposes a maximum duration on a request, and a handler that exceeds it is killed rather than returned, so anything longer than the limit has to be a job with a queue rather than a request. Streaming is the escape for the case where the work is long but the response can start early, using a ReadableStream to send progress or a partial result, which keeps the connection alive while the total time stays under the platform's ceiling. Finally the connection budget, because a serverless function that opens a database connection per invocation will exhaust the database's connection limit, which is why pooling or a proxy is part of the design rather than an optimisation. The mistake people make is doing a five minute report inside a request handler, which works in development and times out in production.",
 "code": """// app/api/reports/route.ts
export const runtime = "nodejs";        // full API surface: database driver, filesystem
export const dynamic = "force-dynamic"; // never cached, this depends on the caller
export const maxDuration = 60;          // the platform ceiling, in seconds

import { NextRequest } from "next/server";

export async function GET(request: NextRequest) {
  const encoder = new TextEncoder();

  const stream = new ReadableStream({
    async start(controller) {
      controller.enqueue(encoder.encode("status: started\\n"));
      for (let page = 1; page <= 3; page += 1) {
        const rows = await loadPage(page);            // bounded work per chunk
        controller.enqueue(encoder.encode("rows: " + rows.length + "\\n"));
      }
      controller.enqueue(encoder.encode("status: done\\n"));
      controller.close();
    },
    cancel() {
      // the client went away: stop doing work, do not keep the job running
    },
  });

  return new Response(stream, {
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" },
  });
}

async function loadPage(page: number) {
  return Array.from({ length: 100 }, (_, i) => ({ id: page * 1000 + i }));
}

// anything longer than the ceiling is a job, not a request
// await queue.enqueue({ type: "report.generate", params });
// return NextResponse.json({ jobId }, { status: 202 });""",
})

C.append({
 "name": "Status codes and the response contract",
 "lang": "ts",
 "body": "A status code is the first thing a client and a proxy read, so getting it right is part of the API rather than a detail. The ones that matter in a route handler: 200 for a successful read, 201 with a location header for a create, 204 for a success with no body, 400 for a malformed request, 401 when the caller is not authenticated and 403 when they are but not allowed, 404 for a resource that does not exist, 409 for a conflict such as a duplicate or an in progress operation, 422 for a well formed request that fails validation, 429 for a limit, and 5xx only when the fault is yours. The distinctions that are commonly wrong: 401 versus 403, which is about identity versus permission; 400 versus 422, which is about syntax versus semantics; and 404 versus 403 on a resource that exists but belongs to another tenant, where 404 is usually the right answer because a 403 confirms the resource exists. Then the body: a success returns the resource or a small envelope, a failure returns a stable error shape with a code, and both are documented, because a client that has to guess is a client that breaks on the next release. The mistake people make is returning 200 with an error in the body, which hides the failure from every proxy, monitor and retry policy in the path.",
 "code": """// app/api/orders/[id]/route.ts
import { NextRequest, NextResponse } from "next/server";

export async function GET(request: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;

  if (!/^[0-9a-f-]{36}$/.test(id)) {
    return NextResponse.json({ error: { code: "invalid_id" } }, { status: 400 });
  }

  const caller = await authenticate(request);
  if (!caller) {
    return NextResponse.json({ error: { code: "unauthenticated" } }, { status: 401 });
  }

  const order = await loadOrder(id);
  if (!order) {
    return NextResponse.json({ error: { code: "not_found" } }, { status: 404 });
  }

  // another tenant's order is a 404, not a 403: a 403 confirms it exists
  if (order.tenantId !== caller.tenantId) {
    return NextResponse.json({ error: { code: "not_found" } }, { status: 404 });
  }

  if (!caller.scopes.includes("orders:read")) {
    return NextResponse.json({ error: { code: "forbidden" } }, { status: 403 });
  }

  return NextResponse.json({ data: order }, { status: 200 });
}

export async function POST(request: NextRequest) {
  const body = await request.json();
  if (typeof body.customerId !== "string") {
    return NextResponse.json({ error: { code: "validation_failed", fields: ["customerId"] } }, { status: 422 });
  }
  const created = await createOrder(body.customerId);
  return NextResponse.json(
    { data: created },
    { status: 201, headers: { location: "/api/orders/" + created.id } },
  );
}

async function authenticate(_request: NextRequest) {
  return { tenantId: "t-1", scopes: ["orders:read"] };
}
async function loadOrder(id: string) {
  return { id, tenantId: "t-1", totalCents: 4200 };
}
async function createOrder(customerId: string) {
  return { id: crypto.randomUUID(), customerId };
}""",
})

C.append({
 "name": "Middleware is not authorisation",
 "lang": "ts",
 "body": "Middleware in the app router is a function that runs before a request reaches a route, and it is the right place for a redirect, a locale header, a coarse gate and a rewrite. It is the wrong place for the decision that protects data, for four reasons. It does not know what the handler does, so it can only apply a rule that is true for every matched path. It runs on a restricted runtime with no database driver, so the check it can do is limited to what a token or a cookie contains. Its matcher is a configuration string, and a path that is not matched is a route with no gate at all, which is the failure that shows up as one endpoint open in production. And it runs for pages as well as APIs, so a rule written for one leaks into the other. The workable pattern is to use middleware for the cheap, universal checks and to put the real authorisation in the handler or in the data layer next to the query, so the check and the data it protects are in the same place and a new endpoint cannot forget it. The mistake people make is a matcher that lists the paths to protect, which means every new endpoint is unprotected until someone remembers to add it, instead of a matcher that protects everything and an explicit allowlist of public paths.",
 "code": """// middleware.ts
import { NextRequest, NextResponse } from "next/server";

const PUBLIC_PATHS = ["/api/health", "/api/auth/login", "/api/webhooks/"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // protect everything, then allow the explicit public list: a new endpoint is safe by default
  const isPublic = PUBLIC_PATHS.some((path) => pathname.startsWith(path));
  if (isPublic) {
    return NextResponse.next();
  }

  const session = request.cookies.get("session")?.value;
  if (!session) {
    if (pathname.startsWith("/api/")) {
      return NextResponse.json({ error: { code: "unauthenticated" } }, { status: 401 });
    }
    const login = new URL("/login", request.url);
    login.searchParams.set("next", pathname);
    return NextResponse.redirect(login);
  }

  // a coarse gate only: the handler still verifies the token and checks the permission
  const headers = new Headers(request.headers);
  headers.set("x-has-session", "1");
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};""",
})

C.append({
 "name": "CSRF and CORS in a route handler",
 "lang": "ts",
 "body": "Two browser protections, often confused, and a route handler has to handle both. CORS decides whether a page on another origin may read your response, and it is enforced by the browser, so the request still arrives even when the response is blocked; a handler that relies on CORS for protection has protected nothing. CSRF is the one that matters for a cookie authenticated endpoint: another site can make the browser send your cookie, so a state changing request needs a token the attacker cannot read, or a cookie the browser will not attach cross site. The practical setup is SameSite=Lax or Strict on the session cookie, an origin check on state changing methods, and a CSRF token for forms, compared with a timing safe function. For CORS, an explicit allowlist of origins, credentials only when the origin is exact, and a preflight response that names the methods and headers the client may use, because a wildcard origin with credentials is refused by the browser and a reflected origin is a vulnerability. Then the methods that do not change state should be exempt from CSRF, and the endpoints that are called by a server rather than a browser should not use cookies at all. The mistake people make is adding a permissive CORS header to fix a staging front end, which turns every site into an allowed caller for an API that authenticates with cookies.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";
import { timingSafeEqual } from "node:crypto";

const ALLOWED_ORIGINS = ["https://app.example.com", "https://admin.example.com"];

function corsHeaders(origin: string | null): Record<string, string> {
  const allowed = origin && ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0];
  return {
    "access-control-allow-origin": allowed,
    "access-control-allow-credentials": "true",
    "access-control-allow-methods": "GET,POST,PATCH,DELETE,OPTIONS",
    "access-control-allow-headers": "content-type,authorization,x-csrf-token",
    "vary": "origin",
  };
}

export async function OPTIONS(request: NextRequest) {
  return new Response(null, { status: 204, headers: corsHeaders(request.headers.get("origin")) });
}

export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  if (origin && !ALLOWED_ORIGINS.includes(origin)) {
    return NextResponse.json({ error: { code: "origin_not_allowed" } }, { status: 403 });
  }

  const cookieToken = request.cookies.get("csrf")?.value ?? "";
  const headerToken = request.headers.get("x-csrf-token") ?? "";
  const a = Buffer.from(cookieToken);
  const b = Buffer.from(headerToken);
  if (a.length === 0 || a.length !== b.length || !timingSafeEqual(a, b)) {
    return NextResponse.json({ error: { code: "csrf_failed" } }, { status: 403 });
  }

  return NextResponse.json({ ok: true }, { status: 201, headers: corsHeaders(origin) });
}""",
})

C.append({
 "name": "Background work: what a route handler cannot do",
 "lang": "ts",
 "body": "A route handler is a request with a deadline, and the platform is allowed to stop it the moment the response is sent, so any work that outlives the response is a guess rather than a guarantee. A fire and forget promise after the return runs in development and is dropped in production, a setInterval keeps a timer that the platform kills, and a long loop that continues after the response is killed at the timeout. The reliable pattern is a queue: the handler does the minimum, writes a job record, and returns 202 with a location, and a separate worker with its own lifetime does the work. Where a queue is too much, a platform feature designed for post response work is the next best thing, and it still has a shorter lifetime than a queue. Then the parts that make the job system correct: the job has an idempotency key so a retry does not duplicate the effect, a visibility timeout so a crashed worker does not hold the job forever, a dead letter destination after N attempts, and an observability hook so a stuck queue is visible. Anything the client must know about the outcome becomes a webhook or a poll on the job status, not a response that never comes. The mistake people make is sending the confirmation email after returning the response, which works in testing and silently stops working once the function is frozen, and nobody notices until a customer asks where their receipt is.",
 "code": """// app/api/orders/route.ts
import { NextRequest, NextResponse } from "next/server";

export async function POST(request: NextRequest) {
  const input = (await request.json()) as { customerId: string; skus: string[] };

  // the request does the minimum: validate, persist, enqueue, return
  const order = await createOrder(input);
  const job = await jobs.enqueue({
    type: "order.fulfil",
    orderId: order.id,
    idempotencyKey: "fulfil:" + order.id,
    maxAttempts: 5,
    runAt: Date.now(),
  });

  return NextResponse.json(
    { data: { orderId: order.id, jobId: job.id } },
    { status: 202, headers: { location: "/api/jobs/" + job.id } },
  );
}

// app/api/jobs/[id]/route.ts: the client polls this rather than waiting
export async function GET(_request: NextRequest, ctx: { params: Promise<{ id: string }> }) {
  const { id } = await ctx.params;
  const job = await jobs.get(id);
  if (!job) return NextResponse.json({ error: { code: "not_found" } }, { status: 404 });
  return NextResponse.json({ data: { id: job.id, status: job.status, attempts: job.attempts } });
}

// what the worker does that the handler cannot: retry, back off, and dead letter
export async function runJob(job: { orderId: string; attempts: number; maxAttempts: number }) {
  try {
    await fulfil(job.orderId);
    return "done";
  } catch (error) {
    if (job.attempts >= job.maxAttempts) {
      await deadLetters.add({ orderId: job.orderId, error: String(error) });
      return "dead_lettered";
    }
    return "retry";
  }
}

async function createOrder(input: { customerId: string; skus: string[] }) {
  return { id: "o-" + Math.random().toString(36).slice(2, 8), ...input };
}
async function fulfil(_orderId: string) {
  return true;
}

const jobs = {
  rows: new Map<string, { id: string; status: string; attempts: number }>(),
  async enqueue(job: { orderId: string }) {
    const id = "job-" + Math.random().toString(36).slice(2, 8);
    this.rows.set(id, { id, status: "queued", attempts: 0 });
    return { id, orderId: job.orderId };
  },
  async get(id: string) {
    return this.rows.get(id) ?? null;
  },
};

const deadLetters = { async add(_entry: { orderId: string; error: string }) { return true; } };""",
})

C.append({
 "name": "Database access and connection pooling",
 "lang": "ts",
 "body": "A route handler in a serverless deployment is one process among many short lived ones, and every one of them that opens a database connection adds to the same limit. The failure is not obvious: the database refuses new connections, the handler throws, and the error looks like an application bug rather than a capacity problem. Three things fix it. The client has to be created once per process and reused, which means a module level singleton stored on globalThis so a hot reload does not leak a new pool each time. The pool size per instance has to be small, often one, because the concurrency comes from the number of instances rather than from the pool. And the database has to sit behind a pooler that multiplexes many clients onto few connections, with a direct connection string reserved for migrations, since a transaction mode pooler and prepared statements do not always mix. Then the query side: a handler that issues five sequential queries for one response is a latency problem before it is a load problem, so batch where the database allows it and avoid the N+1 that comes from a loop with an await inside. The mistake people make is a new client inside the handler, which is the most common cause of connection exhaustion in a Next.js app that works perfectly in development.",
 "code": """// lib/db.ts
import { PrismaClient } from "@prisma/client";

const globalForDb = globalThis as unknown as { prisma?: PrismaClient };

export const db =
  globalForDb.prisma ??
  new PrismaClient({
    log: [{ emit: "event", level: "error" }],
  });

if (process.env.NODE_ENV !== "production") {
  globalForDb.prisma = db;         // survive hot reload without leaking a pool per edit
}

// .env.local: one connection per instance behind a pooler, and a direct URL for migrations
// DATABASE_URL="postgresql://app:pw@pooler:6432/shop?pgbouncer=true&connection_limit=1"
// DIRECT_URL="postgresql://app:pw@db:5432/shop"

// app/api/orders/route.ts
import { NextResponse } from "next/server";
import { db } from "@/lib/db";

export async function GET() {
  // one query with a relation, not a loop with an await inside it
  const orders = await db.order.findMany({
    take: 20,
    orderBy: { placedAt: "desc" },
    select: { id: true, totalCents: true, customer: { select: { email: true } } },
  });

  return NextResponse.json({ data: orders });
}

// the drain, so a graceful shutdown does not leave connections open
export async function shutdown() {
  await db.$disconnect();
}""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "Returning 200 with an error in the body",
  "wrong": "Every handler returns 200 and the body carries an ok flag, so a proxy, a monitor and the client's retry policy all treat a failure as a success.",
  "right": "The status code carries the outcome, the body carries the detail, and the error shape is the same for every failure in the API.",
  "why": "The status line is what everything between the client and the handler reads. A failure hidden in the body is invisible to all of it, and the retry that should have happened never does.",
 },
 {
  "title": "Trusting middleware to authorise an endpoint",
  "wrong": "The middleware matcher lists the paths that need a session, a new endpoint is added and not listed, and it is reachable without authentication.",
  "right": "Protect everything by default with an explicit allowlist of public paths, and put the real permission check in the handler next to the data it protects.",
  "why": "A matcher is a configuration string that fails open. The handler knows what the request does, and the data layer knows what it may read, so the decision belongs there.",
 },
])

PAGE["interview"].extend([
 {"q": "Why is CORS not a security control for your API?",
  "a": "Because the browser enforces it on the response, not the request. A cross site request still arrives and still runs, including its side effects; CORS only stops the calling script from reading the response. CSRF tokens, SameSite cookies and an origin check on state changing requests are the controls that actually protect a cookie authenticated endpoint."},
 {"q": "How do you make a POST endpoint safe to retry?",
  "a": "An idempotency key from the client, stored with the response and scoped to the caller, written in the same transaction as the effect. A replay with the same key returns the stored response, a reuse with a different body is rejected, and a request that arrives while the first is running gets a 409 rather than a duplicate execution."},
 {"q": "What can a route handler not do reliably after it returns?",
  "a": "Anything that outlives the response. The platform can freeze or kill the instance once the response is sent, so a fire and forget promise, a timer or a loop is a guess. Long work belongs in a queue with a worker, an idempotency key, a visibility timeout and a dead letter destination, and the client polls a job or receives a webhook."},
 {"q": "Why does a serverless app exhaust database connections?",
  "a": "Because each instance creates its own pool and the number of instances scales with traffic, so the total connection count is concurrency multiplied by pool size. The fixes are a client created once per process, a pool size of one, a pooler in front of the database, and a direct URL kept for migrations."},
 {"q": "Which status code for a resource that exists but belongs to another tenant?",
  "a": "404, because 403 confirms the resource exists and turns the endpoint into an enumeration oracle. 403 is for a caller who is allowed to know the resource exists but not to act on it, and 401 is only for a caller whose identity was not established at all."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "practical", "debugging", "fundamentals"])
