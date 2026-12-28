from diagrams import chain, steps

PAGE = {
  'title': 'API Design',
  'standfirst': 'An API is a promise you make to code you do not control. Learn how to shape resources, choose methods that survive retries, return errors a client can act on, page through data without losing rows, and make writes safe to repeat.',
  'what': {
    'plain': 'An API is the contract between your server and every program that calls it: a mobile app you cannot force to update, a partner integration, a cron job, a dashboard. Designing one means deciding what the nouns are, which operations exist on them, what a successful response contains, what a failure looks like, how a caller pages through a large list, and what happens when the same request arrives twice. The protocol is usually HTTP and JSON, but the protocol is not the design. The design is the set of decisions a client can rely on: field names, status codes, ordering, limits, and the promise that adding a field will not break anybody. Every one of those decisions is cheap to make now and expensive to change later, because the moment a client ships, your freedom to change the shape of the response is gone.',
    'picture': 'A delivery app opens and calls GET /v1/orders?status=active&limit=20. The server returns twenty orders and a next_cursor. The user taps one, so the app calls GET /v1/orders/9f2c. They change the delivery address, so the app sends PATCH /v1/orders/9f2c with only the address field. The request times out, the app retries it, and nothing breaks twice because the server treats PATCH on that field as idempotent. A payment fails, so the app sends POST /v1/orders/9f2c/payments with an Idempotency-Key header, and the retry returns the original result instead of charging again.',
    'aside': 'Write the client first in your head. If you would not want to code against your own endpoint on a bad network, the design is not finished.',
  },
  'why': {
    'problem': 'Two teams share one database through an API: the team that owns the data and every team that consumes it. Without an explicit contract, each consumer guesses at field names, paging rules, and error shapes. Guesses harden into code. Then the server team wants to rename a field, add a required parameter, or change what a status code means, and discovers that six clients depend on the accident they were about to fix.',
    'before': 'Before resource-oriented HTTP APIs, teams used RPC endpoints such as getOrderById, createOrderForUser, and updateOrderAddress. Each call was a function, so each caller needed the function signature, and there was no shared vocabulary for caching, retries, or partial failure. SOAP added a full envelope and a WSDL contract, which solved discovery but made simple reads heavy. REST-style design won because HTTP already had the semantics teams needed: safe reads, idempotent writes, cacheable responses, and status codes that intermediaries understand. The cost is that you must actually use those semantics correctly instead of tunnelling everything through POST.',
    'aside': 'The protocol does not enforce your design. A POST-only API with 200 responses for errors is still RPC with extra steps.',
  },
  'concepts': [
    {
      'name': 'A resource, not an action',
      'body': r"""Name the things your system has, then hang operations off the standard methods. A customer, an order, an invoice line, a shipment. Resources are nouns, plural, and stable: /v1/orders, not /v1/getOrders. An identifier belongs in the path (/v1/orders/9f2c), a filter belongs in the query (?status=active), and a relationship is a sub-resource only when it has its own identity or its own permissions (/v1/orders/9f2c/lines). Verbs in URLs look harmless until you need a second verb, then a third, and each one becomes a bespoke contract with its own error format. If an operation genuinely is not CRUD, model it as a resource that records the action: a refund is POST /v1/payments/abc/refunds, which creates a refund record you can read back, rather than POST /v1/payments/abc/doRefund, which returns nothing you can inspect later. Path segments should be lowercase, hyphenated, and never contain a verb, a file extension, or an identifier format the client has to parse. The version prefix belongs in one place so a later version is a mechanical change rather than an archaeology project.""",
      'code': r"""GET    /v1/customers/42
GET    /v1/customers/42/orders?status=active
POST   /v1/customers/42/orders
GET    /v1/orders/9f2c
PATCH  /v1/orders/9f2c
POST   /v1/payments/abc/refunds      # creates a refund record
DELETE /v1/orders/9f2c/lines/3       # remove one line""",
      'lang': 'http',
    },
    {
      'name': 'Methods, safety, and idempotency',
      'body': r"""HTTP gives you a vocabulary, and clients, proxies, and retry libraries already rely on it. GET reads and must have no side effects; a GET that marks a notification as read will be called twice by a browser prefetch and once by a link scanner. PUT replaces a whole representation at a known URL, so sending it twice leaves the same state. DELETE removes a resource and is also idempotent: the second call may return 404, but the system state is unchanged. POST creates something new or triggers a process, and repeating it creates a second thing, which is why POST is the method that needs an idempotency key. PATCH applies a partial change; define whether it is a merge or a JSON Patch document, and make sure the same patch applied twice gives the same result. Safety and idempotency are properties of the server's behaviour, not of the method name. A PUT handler that appends to a list is not idempotent no matter what the method says. Write the property down next to each route, then test it by sending the same request twice and comparing the stored state. A useful habit is to keep one table in the repository listing every route, its method, whether it is safe, whether it is idempotent, and how a duplicate is detected. The table is short, it forces the argument into the open during review, and it is the document you hand a new engineer when they ask why the delete endpoint returns 204 the first time and 404 the second. If a route's row has a question mark in it, the route is not finished.""",
      'code': r"""GET    /v1/orders/9f2c            safe, cacheable
PUT    /v1/orders/9f2c/address    replace, idempotent
PATCH  /v1/orders/9f2c            merge named fields only
DELETE /v1/orders/9f2c            idempotent, 404 on repeat is fine
POST   /v1/orders                 creates a new order each call
POST   /v1/orders + Idempotency-Key: 4f1c...   safe to retry""",
      'lang': 'http',
    },
    {
      'name': 'Status codes and problem details',
      'body': r"""A status code is the one part of your response every client, proxy, and monitoring tool reads without parsing your body. Use the class correctly: 2xx succeeded, 4xx the caller must change something, 5xx you broke. Be precise where it changes behaviour. 400 means the request was malformed; 422 means it was well formed but failed validation, which is what a client should show next to a field. 401 means no valid credentials; 403 means the caller is authenticated but not allowed. 404 hides existence; 409 is a conflict such as a duplicate key or a version mismatch. 429 must come with Retry-After. 500 is a bug; 503 is temporary unavailability with a retry hint. Never return 200 with {"error": "..."} because every retry, cache, and alert rule will treat that failure as success. Put the machine-readable part in the body using Problem Details for HTTP APIs (RFC 9457): a type URI, a short title, the status, a human detail, and an errors array for field-level messages. Keep the same shape for every error in the API, include a request id, and never leak stack traces or internal hostnames.""",
      'code': r"""HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Order could not be placed",
  "status": 422,
  "detail": "2 fields failed validation",
  "request_id": "req_8c1f",
  "errors": [
    {"field": "items[0].quantity", "code": "min_value", "detail": "must be at least 1"}
  ]
}""",
      'lang': 'json',
    },
    {
      'name': 'Pagination: offset, cursor, and stable order',
      'body': r"""Any endpoint that can return more than a screenful needs paging, and the choice of paging strategy is a contract. Offset paging (?limit=20&offset=40) is easy to explain and easy to implement with SQL LIMIT and OFFSET, but it drifts: insert a row at the top while a client is scrolling and every later page repeats one record; delete one and a record is skipped. Deep offsets also get slow because the database still walks the rows it discards. Cursor paging returns an opaque token that encodes the last row seen, usually a sort key plus a tiebreaker, and the next query asks for rows after that position. It stays correct while data changes, and it is fast at any depth because the index can seek. The cost is that you cannot jump to page 7, so a UI that needs page numbers should say so up front. Cap the page size, default it low, publish the maximum, and make the ordering deterministic by always adding a unique tiebreaker such as id to a created_at sort. Encode the cursor so clients cannot forge it into a SQL injection, and reject a cursor that belongs to a different filter.""",
      'code': r"""GET /v1/orders?limit=20&cursor=eyJ0IjoiMjAyNi0xMi0wMVQxMDoxNSIsImlkIjoiOWYyYyJ9

SELECT id, created_at, total_cents
FROM orders
WHERE (created_at, id) < ($1, $2)      -- keyset, not OFFSET
ORDER BY created_at DESC, id DESC
LIMIT 21;                               -- fetch one extra to know if more exist""",
      'lang': 'sql',
    },
    {
      'name': 'Collections: filtering, sorting, and field selection',
      'body': r"""Filters are where an API quietly becomes a query language. Start with a small allowlist of parameters that map to indexed columns, and reject anything else with a 400 instead of ignoring it, because a silently ignored filter looks like a bug in the client. Name parameters after the field they filter (status, created_after, customer_id) rather than inventing a mini syntax. For sorting, accept one documented field and a direction, and always append a unique tiebreaker so paging stays stable. When a caller needs fewer fields, support a sparse fieldset parameter such as ?fields=id,status,total so mobile clients stop downloading payloads they discard; when a caller needs related data, decide between embedding it by default, requiring an explicit expand parameter, or making the caller fetch the related collection. Every option you add multiplies the number of query shapes you must index and test. Track which parameters are actually used, and delete the ones nobody calls rather than keeping them as permanent surface area.""",
      'code': r"""GET /v1/orders?status=active&created_after=2026-12-01&sort=-created_at&fields=id,status,total_cents&limit=50

# rejected, not silently ignored
GET /v1/orders?stauts=active
HTTP/1.1 400 Bad Request
{"type":".../problems/unknown-parameter","detail":"stauts is not a supported parameter"}""",
      'lang': 'http',
    },
    {
      'name': 'Idempotency keys for writes',
      'body': r"""Networks fail in the middle. A client sends a payment, the response is lost, and the client cannot tell whether the money moved. Without help it either gives up, leaving an order in limbo, or retries, charging twice. The fix is a client-generated idempotency key: a unique value per logical attempt, sent in a header, that the server stores alongside the result. On the first request the server processes the write, saves the key with the response status and body, and returns it. On a repeat with the same key it returns the stored response without redoing the work. If the same key arrives with a different request body, return 409 or 422, because that is a client bug, not a retry. Store the key with the endpoint, the caller, a hash of the body, the response, and a timestamp, and expire it after a window you document, usually a day. Scope keys per account so one tenant cannot collide with another. Make the whole thing atomic: insert the key row in the same transaction as the write, or use a unique constraint that fails the second attempt before it charges anyone. A key that is checked after the charge is decoration.""",
      'code': r"""POST /v1/payments
Idempotency-Key: 4f1c8b2e-7a55-4b0e-9d3f-2f0c1a6d9e11
Content-Type: application/json

{"order_id": "9f2c", "amount_cents": 4900, "currency": "INR"}

-- first call: insert key and payment in one transaction
INSERT INTO idempotency (key, account_id, endpoint, body_hash, status, response, created_at)
VALUES ($1, $2, 'POST /v1/payments', $3, 'in_progress', NULL, now())
ON CONFLICT (account_id, key) DO NOTHING
RETURNING id;   -- no row means a duplicate: return the stored response""",
      'lang': 'sql',
    },
    {
      'name': 'Rate limits, quotas, and retries',
      'body': r"""Limits protect you from a runaway client, a scraper, and your own retry storm. Decide what you are limiting: requests per second per token (rate), a monthly allowance (quota), or concurrent jobs. Implement it with a token bucket so bursts are allowed up to a ceiling and the long-run rate is enforced, and keep the counter in a shared store such as Redis when more than one server can serve the request. Tell the caller what happened: 429 with Retry-After, plus RateLimit-Limit, RateLimit-Remaining, and RateLimit-Reset headers so a well-behaved client can slow down before it is rejected. Publish the limits and the scope, because a limit of 100 per minute per API key is useless information if the client assumes it is per user. On the client side, retry only what is safe: a GET, or a POST that carries an idempotency key. Use exponential backoff with jitter, cap the attempts, and respect Retry-After instead of inventing your own schedule. Count retries in your metrics separately from first attempts, or a retry storm will look like organic growth until the database falls over.""",
      'code': r"""HTTP/1.1 429 Too Many Requests
Retry-After: 12
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 12

# client backoff: wait, then retry the same idempotency key
delay = min(cap, base * 2 ** attempt) * random.uniform(0.5, 1.0)""",
      'lang': 'python',
    },
    {
      'name': 'Contract first, then code',
      'body': r"""Write the contract before the handler. An OpenAPI document, checked into the repository, describes every path, parameter, request body, response, and error. From it you generate server stubs, client SDKs, and documentation, and you diff it on every pull request so a breaking change is visible before it ships. Design-first does not mean ceremony; it means the shape of the response is reviewed by the people who will consume it while changing it is still free. Keep one document per service, validate it in CI with a linter, and add contract tests that call the real server and assert the response matches the schema. When the document and the code disagree, the document is the bug report. Treat the document as a versioned artifact: a field removed is a breaking change, a field added is usually not, and a new required request field always is. If you cannot describe the endpoint in the document, the endpoint is not ready. The payoff is concrete: new clients generate instead of hand-writing HTTP calls, and an accidental rename fails a test instead of a partner's integration. The discipline also changes how you argue. A review comment that says "this field name is confusing" is an opinion; a schema diff that says "this removal breaks two deployed clients" is a fact, and it settles the discussion in one line. Keep the document next to the code it describes, generate what you can, and treat every difference between the two as a defect with an owner.""",
      'code': r"""openapi: 3.1.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: { type: string }
      responses:
        '200':
          description: The order
          content:
            application/json:
              schema: { $ref: '#/components/schemas/Order' }
        '404':
          $ref: '#/components/responses/NotFound'""",
      'lang': 'yaml',
    },
  ],
  'worked': [
    {
      'title': 'A checkout that charged the same card twice',
      'problem': 'The mobile app times out after three seconds, retries the payment call, and a customer is charged twice. Support finds two payment rows with the same order id.',
      'steps': [
        {
          'text': 'Reproduce it: send the same POST twice with the same body and no key, and confirm two payment rows appear. That proves the endpoint is not retry-safe.',
          'code': 'POST /v1/payments  -> 201, payment p1\nPOST /v1/payments  -> 201, payment p2   # the bug',
          'lang': 'http',
        },
        {
          'text': 'Add a client-generated idempotency key and a unique constraint scoped to the account, so the second insert cannot succeed.',
          'code': 'ALTER TABLE payments ADD CONSTRAINT payments_idem UNIQUE (account_id, idempotency_key);',
          'lang': 'sql',
        },
        {
          'text': 'Wrap the key claim and the charge in one transaction, and return the stored response when the key already exists.',
          'code': r"""with tx:
    claim = tx.insert_idempotency(account_id, key, hash(body))
    if not claim:                     # duplicate
        return stored_response(account_id, key)
    payment = gateway.charge(body)    # inside the same transaction
    tx.save_response(account_id, key, 201, payment)""",
          'lang': 'python',
        },
        {
          'text': 'Add a test that fires five concurrent requests with one key and asserts exactly one charge, then a test that reuses the key with a different amount and expects 422.',
          'code': 'assert payments.count(order_id="9f2c") == 1\nassert post(same_key, different_body).status == 422',
          'lang': 'python',
        },
      ],
      'final': 'One charge per logical attempt, a replay that returns the original response, and a loud 422 when a client reuses a key with different data. The failure is now visible in a test instead of in a refund queue.',
    },
    {
      'title': 'A list that repeated rows while the user scrolled',
      'problem': 'A support console pages through tickets with offset=0,20,40. New tickets arrive while an agent scrolls, so some tickets appear twice and others never appear at all.',
      'steps': [
        {
          'text': 'Prove the drift with two queries around an insert, and count how many ids overlap between page one and page two.',
          'code': r"""SELECT id FROM tickets ORDER BY created_at DESC LIMIT 20 OFFSET 0;   -- 20 ids
INSERT INTO tickets ...;
SELECT id FROM tickets ORDER BY created_at DESC LIMIT 20 OFFSET 20;  -- one id repeats""",
          'lang': 'sql',
        },
        {
          'text': 'Switch to keyset paging: order by a unique pair and ask for rows strictly after the last one seen.',
          'code': r"""SELECT id, created_at FROM tickets
WHERE (created_at, id) < ($1, $2)
ORDER BY created_at DESC, id DESC
LIMIT 21;""",
          'lang': 'sql',
        },
        {
          'text': 'Return an opaque cursor that encodes the pair, plus has_more, and keep the page size server-capped.',
          'code': '{"items": [...20...], "next_cursor": "eyJ0IjoiMjAyNi0xMi0wMVQxMDoxNSIsImlkIjoiOWYyYyJ9", "has_more": true}',
          'lang': 'json',
        },
        {
          'text': 'Re-run the same interleaved insert test and assert zero duplicates and zero skipped ids, then load-test the last page to confirm it is as fast as the first.',
          'code': 'assert len(set(all_ids)) == len(all_ids)   # no repeats across pages',
          'lang': 'python',
        },
      ],
      'final': 'A stable list under concurrent writes, deep pages that stay fast because the index seeks instead of counting, and a client that only ever passes back the token it was given.',
    },
    {
      'title': 'An error body no client could act on',
      'problem': 'Every endpoint invents its own error JSON. One returns {"msg": "bad request"}, another returns a bare string, a third returns 200 with {"success": false}. The mobile team cannot show a useful message.',
      'steps': [
        {
          'text': 'Inventory every error shape the API can emit, with its status code, and mark the ones that differ.',
          'code': 'grep -r "success.*false" src/ | wc -l   -> 34 call sites',
          'lang': 'bash',
        },
        {
          'text': 'Adopt one media type and one shape: application/problem+json with type, title, status, detail, and an errors array for field messages.',
          'code': 'Content-Type: application/problem+json',
          'lang': 'http',
        },
        {
          'text': 'Map domain failures onto precise codes: validation to 422, duplicate to 409, missing credentials to 401, forbidden to 403, rate limit to 429 with Retry-After.',
          'code': 'ValidationError -> 422 | DuplicateOrder -> 409 | NotYours -> 403',
          'lang': 'text',
        },
        {
          'text': 'Add a test per endpoint that asserts the media type, the required fields, and that no stack trace or internal host appears in the body.',
          'code': 'assert resp.headers["content-type"] == "application/problem+json"\nassert "at com.example" not in resp.text',
          'lang': 'python',
        },
      ],
      'final': 'One error format across the API, a status code that tells the client whether to retry, fix the request, or ask for permission, and a request id in every body so support can find the matching log line.',
    },
    {
      'title': 'A server change that broke an app nobody could update',
      'problem': 'The backend renames total to total_cents and makes currency required in a response. Two shipped Android versions read total and crash on parse. The team cannot force an update.',
      'steps': [
        {
          'text': 'Classify the change against the deployed clients: a removed field and a changed type are breaking; a new optional field is not.',
          'code': 'removed field -> breaking\nnew optional field -> additive\nnew required request field -> breaking',
          'lang': 'text',
        },
        {
          'text': 'Ship additive only: keep total, add total_cents and currency alongside it, and document the deprecation window for total.',
          'code': '{"total": 4900, "total_cents": 4900, "currency": "INR"}',
          'lang': 'json',
        },
        {
          'text': 'Add a schema diff to CI so the next breaking change fails the build instead of the app, and add a header that tells you which client versions still read the old field.',
          'code': 'oasdiff breaking --base main --revision HEAD   # exit 1 on a break',
          'lang': 'bash',
        },
        {
          'text': 'Remove the old field only after the old-client traffic drops below an agreed threshold, and announce the date through the documented deprecation channel.',
          'code': 'old_field_reads < 0.5% for 14 days -> safe to remove',
          'lang': 'text',
        },
      ],
      'final': 'A change that ships without breaking installed apps, a build that refuses a breaking diff, and a removal driven by measured client traffic instead of a guess about who updated.',
    },
  ],
  'mistakes': [
    {
      'title': 'Verbs in the URL',
      'wrong': 'POST /api/getOrder, POST /api/updateOrderStatus, POST /api/deleteOrderLine',
      'right': 'GET /v1/orders/9f2c, PATCH /v1/orders/9f2c, DELETE /v1/orders/9f2c/lines/3',
      'why': 'Every verb becomes a new endpoint with its own parameters, its own error format, and its own caching rules, and none of them benefit from what HTTP already gives you. You catch it in review by asking "what noun is this acting on?" If the answer needs a verb, model the action as a resource that records it, such as a refund or a cancellation, so the result is readable afterwards.',
    },
    {
      'title': 'A 200 that means failure',
      'wrong': 'HTTP/1.1 200 OK  {"success": false, "error": "card declined"}',
      'right': 'HTTP/1.1 402 Payment Required  application/problem+json with type, detail, and request_id',
      'why': 'Retry libraries, caches, dashboards, and alerting all read the status line, not your body. A 200 failure is invisible to every one of them and shows up as a success rate of 100 percent while users fail. Catch it by asserting the status code in tests and by counting 4xx and 5xx separately in your metrics; a client bug that produces thousands of 422s should look like an incident, not like traffic.',
    },
    {
      'title': 'An unbounded list',
      'wrong': 'GET /v1/events returns every row, and the response grows until it times out',
      'right': 'GET /v1/events?limit=50 returns at most 50 plus next_cursor, and rejects limit over 200',
      'why': 'The first customer has a thousand rows and everything looks fine; the tenth has two million and the endpoint takes forty seconds and allocates a gigabyte. Catch it by putting a hard cap in the handler, not only in the documentation, and by testing with a dataset larger than memory-per-request. A missing limit parameter should default to a small page, never to everything.',
    },
    {
      'title': 'Trusting values the client sends',
      'wrong': 'POST /v1/orders {"item_id": 12, "price_cents": 100} and the server stores 100',
      'right': 'The server looks up the price by item_id, ignores any price in the body, and recomputes the total',
      'why': 'Anything in a request body is attacker-controlled, including fields your own app always sends correctly. The same rule applies to user ids, roles, tenant ids, and totals. Catch it by grepping handlers for request-body values used in a write without a lookup, and by a test that posts a tampered price and expects the server price. Authorization is a server decision, never a field.',
    },
    {
      'title': 'Internal identifiers and messages in public responses',
      'wrong': '{"error": "duplicate key value violates unique constraint users_email_key", "trace": "at db.js:88"}',
      'right': '{"type": "https://api.example.com/problems/duplicate-email", "detail": "That email is already registered", "request_id": "req_8c1f"}',
      'why': 'Database messages leak schema, library versions, and sometimes data, and they are useless to a client that needs to know what to do next. Catch it by returning only mapped domain errors from handlers, logging the raw error with the request id, and asserting in tests that no response contains a stack frame or a table name.',
    },
  ],
  'interview': [
    {
      'q': 'How do you decide what a resource is in an API you are designing?',
      'a': 'Look for the nouns the business already names and that need their own identity, permissions, or lifecycle: customers, orders, invoices, shipments. A resource deserves its own URL when you would want to link to it, fetch it alone, or grant access to it alone. Attributes live inside it; groupings become collections or sub-resources. Verbs are operations on resources, and when an operation is not CRUD you model it as a record of the action so the outcome can be read back.',
    },
    {
      'q': 'Which methods are safe and which are idempotent, and why does the difference matter?',
      'a': 'GET, HEAD, and OPTIONS are safe: they must not change state. GET, PUT, DELETE, and HEAD are idempotent: repeating them leaves the same state, even if the status code differs. POST is neither, so a retried POST can create duplicates. The difference matters because browsers prefetch, proxies retry, and client libraries retry automatically; a handler that violates the property breaks under those behaviours. Idempotency is a server guarantee you should test by sending the same request twice.',
    },
    {
      'q': 'When would you return 400 instead of 422, and 401 instead of 403?',
      'a': '400 means the request itself is malformed or unparseable, such as invalid JSON or a missing required parameter. 422 means it parsed but failed domain validation, which is what a form should display next to a field. 401 means credentials are missing or invalid, so the client should authenticate; 403 means the caller is authenticated but not permitted, so retrying with the same credentials will not help. Mixing them makes clients do the wrong thing, like refreshing a token that was never the problem.',
    },
    {
      'q': 'How does cursor pagination stay correct while rows are inserted?',
      'a': 'The cursor encodes the position of the last row in a deterministic order, usually a sort key plus a unique tiebreaker such as id, and the next query asks for rows strictly after that position. Inserts at the top no longer shift the window, so nothing is repeated or skipped, and the index can seek instead of counting rows, so deep pages stay fast. The trade-off is no random access to page numbers, so the UI must be built for next and previous rather than a page picker.',
    },
    {
      'q': 'What exactly makes an idempotency key implementation correct?',
      'a': 'The key is generated by the client per logical attempt, scoped to the account and endpoint, and claimed atomically with the write so a concurrent duplicate cannot both proceed. The stored record holds the response status and body, and a repeat returns that stored response instead of redoing the work. Reusing a key with a different body must fail loudly, and the record expires after a documented window. If the key is checked after the charge, it prevents nothing.',
    },
    {
      'q': 'A client retries aggressively and your database is overloaded. What do you change?',
      'a': 'First make retries visible: count first attempts and retries separately, per endpoint and per client. Then enforce limits with a token bucket in a shared store, return 429 with Retry-After and rate-limit headers, and require idempotency keys on the writes that hurt. On the client side, exponential backoff with jitter and a capped attempt count. The goal is that a struggling dependency causes fewer calls, not more, which is the opposite of what an uncoordinated retry loop does.',
    },
    {
      'q': 'What belongs in an error response?',
      'a': 'A status code that classifies the outcome, a stable machine-readable type, a short human title, a detail that tells the caller what to do, and field-level errors when validation failed. Add a request id so support can join the client report to a log line. Leave out stack traces, SQL, internal hostnames, and anything about another tenant. The same shape for every error, in one media type, so clients write one handler instead of ten.',
    },
    {
      'q': 'Design the read path for a partner feed that serves 50 million rows with filters and sorting.',
      'a': 'One collection endpoint with an allowlisted filter set mapped to indexed columns, a documented sort field with a unique tiebreaker, cursor paging with a server-capped page size, and sparse fieldsets so partners can trim payloads. Reads hit a read replica or a cache keyed by the normalized query, with a short TTL for list pages. Sorting on an unindexed column is refused rather than served slowly. If partners need bulk history, add a separate export job with its own contract instead of letting them page through 50 million rows on the interactive endpoint.',
    },
    {
      'q': 'How do you introduce a breaking change to an API with clients you cannot redeploy?',
      'a': 'You avoid it: ship the new shape additively, keep the old field populated, measure how much traffic still reads the old one, and remove it only after that traffic drops below an agreed threshold and the deprecation window has passed. If a genuine break is unavoidable, publish a new major version alongside the old one, keep both served from the same code path where possible, and give a dated sunset. A schema diff in CI is what stops a break from shipping by accident.',
    },
    {
      'q': 'What would you put in front of an API to keep a bad release from reaching clients?',
      'a': 'A contract check in CI that fails on a breaking diff, schema validation of responses in a staging smoke test, and a canary that sends a small share of traffic to the new version while watching 5xx rate and latency. Around it: per-client rate limits so one consumer cannot exhaust capacity, request ids on every response, and dashboards split by endpoint and status class. The point is to catch the change at the smallest blast radius, not to discover it in a partner ticket.',
    },
  ],
  'practice': [
    {
      'task': 'Design and build a read-only catalog API: list with cursor paging, filters, sparse fields, one detail endpoint, and RFC 9457 errors.',
      'good': 'Every endpoint has a documented contract, list responses are capped and cursored, unknown filters return 400 instead of being ignored, and an error test asserts the media type and required fields.',
    },
    {
      'task': 'Add an idempotent POST to that service, then write the failure test: five concurrent requests with one key produce one record.',
      'good': 'The key is claimed in the same transaction as the write, a replay returns the stored response, and a key reused with a different body returns 409 or 422 with a clear problem body.',
    },
    {
      'task': 'Take one endpoint and write its OpenAPI document first, generate a client from it, and add a CI check that fails on a breaking diff.',
      'good': 'The generated client calls the real server in a test, the schema diff runs on every pull request, and the reviewer can see which fields are additive and which would break a deployed client.',
    },
  ],
  'next': [
    ['RFC 9457: Problem Details for HTTP APIs', 'https://www.rfc-editor.org/rfc/rfc9457.html'],
    ['Google API Improvement Proposals: pagination', 'https://google.aip.dev/158'],
    ['Stripe: idempotent requests', 'https://docs.stripe.com/api/idempotent_requests'],
    ['OpenAPI Specification 3.1', 'https://spec.openapis.org/oas/v3.1.0.html'],
    ['OWASP API Security Top 10', 'https://owasp.org/API-Security/editions/2023/en/0x11-t10/'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a payments platform for small merchants',
    'context': 'This is an illustrative pattern for a platform that lets small shops take card and UPI payments through an API, not a report about a named company. Merchants integrate with a mobile app and a server SDK, and many of them run old app versions for months. Money moves on every call, so retries, duplicates, and silent failures are the design centre rather than an afterthought.',
    'flow': [
      {
        'step': 'A merchant server creates a payment intent with a client-generated idempotency key and an amount computed on its own side.',
        'code': 'POST /v1/payment_intents\nIdempotency-Key: 4f1c8b2e-7a55-4b0e-9d3f\n{"order_id":"9f2c","amount_cents":4900,"currency":"INR"}',
        'lang': 'http',
      },
      {
        'step': 'The platform validates the request against the merchant account, claims the key atomically, and writes the intent in state requires_confirmation.',
        'code': 'INSERT INTO intents (...) ON CONFLICT (account_id, idem_key) DO NOTHING RETURNING id;',
        'lang': 'sql',
      },
      {
        'step': 'The card network or UPI rail authorises, and the platform records the authorisation reference separately from the intent state.',
        'code': 'requires_confirmation -> processing -> succeeded | requires_payment_method',
        'lang': 'text',
      },
      {
        'step': 'A signed webhook tells the merchant the final state, retried with backoff until acknowledged, and readable later through GET /v1/events/{id}.',
        'code': 'POST merchant_url  {"type":"payment_intent.succeeded","id":"evt_77","data":{...}}',
        'lang': 'http',
      },
    ],
    'failures': [
      {
        'what': 'A merchant is charged twice for one order after a timeout.',
        'why': 'The payment call is retried without an idempotency key, so the server has no way to recognise the second attempt as the same logical request.',
        'fix': 'Require an Idempotency-Key on every write, claim it in the same transaction as the intent, store the response, and return the stored response on replay. Reject the same key with a different body.',
      },
      {
        'what': 'A webhook is delivered four times and the merchant ships four parcels.',
        'why': 'The receiver treats each delivery as new because the event id is not used as a deduplication key, and the sender retries on any non-2xx including a slow 200.',
        'fix': 'Give every event a stable id, have the receiver store processed ids before acting, and acknowledge fast by queueing the work. Publish the retry schedule so integrators can plan for it.',
      },
      {
        'what': 'A partner app crashes on a response after a small server release.',
        'why': 'A field was renamed and a new one made required in the response, which is a breaking change for clients that cannot be redeployed.',
        'fix': 'Ship additively with both fields, run a schema diff in CI that fails on removed or retyped fields, and remove the old field only after measured traffic stops reading it.',
      },
    ],
    'question': 'Which side owns the retry decision when money is involved, and what evidence proves a retry cannot charge twice?',
  },
  {
    'title': 'Sector deployment pattern: a shipment tracking API for retail partners',
    'context': 'This is an illustrative pattern for a logistics provider exposing tracking data to retail partners, not a report about a named carrier. Partners poll and webhook-receive millions of status events a day, and their own dashboards page through shipments by status and date. The API is read-heavy, so limits, paging, and caching decide whether it survives.',
    'flow': [
      {
        'step': 'A partner lists shipments with an allowlisted filter set, a bounded page size, and a cursor.',
        'code': 'GET /v1/shipments?status=in_transit&updated_after=2026-12-01T00:00:00Z&limit=100',
        'lang': 'http',
      },
      {
        'step': 'The service serves the page from a read replica, ordered by (updated_at, id) so the cursor is stable while statuses change.',
        'code': 'WHERE (updated_at, id) > ($1, $2) ORDER BY updated_at, id LIMIT 101',
        'lang': 'sql',
      },
      {
        'step': 'Status changes are published as events with a monotonic sequence per shipment, so a partner can detect a gap or an out-of-order delivery.',
        'code': '{"shipment_id":"sh_88","seq":14,"status":"out_for_delivery","at":"2026-12-28T09:12:00Z"}',
        'lang': 'json',
      },
      {
        'step': 'Per-partner rate limits and quotas are enforced at the edge, with headers that let the partner slow down before it is blocked.',
        'code': 'RateLimit-Limit: 600\nRateLimit-Remaining: 12\nRetry-After: 8',
        'lang': 'http',
      },
    ],
    'failures': [
      {
        'what': 'A partner dashboard shows the same shipment three times in a scroll.',
        'why': 'The list uses OFFSET paging while statuses change, so rows shift between page requests and the window overlaps.',
        'fix': 'Move to keyset paging on a unique ordered pair, return a cursor plus has_more, and cap the page size on the server rather than trusting the client limit.',
      },
      {
        'what': 'One partner consumes the whole API budget at peak and other partners see 429s.',
        'why': 'Limits are global per service rather than per partner and per endpoint, so a single polling loop can exhaust shared capacity.',
        'fix': 'Scope rate limits to the API key and endpoint class, publish the numbers, return 429 with Retry-After and remaining headers, and give bulk history its own slower export path.',
      },
      {
        'what': 'A status event arrives before the one that logically precedes it, and the partner shows the parcel going backwards.',
        'why': 'Events are delivered concurrently with no ordering field, so the receiver applies them in arrival order.',
        'fix': 'Add a per-shipment sequence number, have consumers ignore a sequence lower than the last applied one, and document the ordering guarantee instead of leaving it implicit.',
      },
    ],
    'question': 'Who is allowed to poll this feed, at what rate, and what happens to a partner that ignores a 429?',
  },
]

PROJECTS = [
  {
    'title': 'A catalog API with cursor paging and clean errors',
    'brief': 'Build a read-only catalog service with one collection endpoint, one detail endpoint, cursor paging, allowlisted filters, sparse fields, and one error format.',
    'time': 'One weekend',
    'stack': 'Node.js or FastAPI, PostgreSQL or SQLite, OpenAPI document, pytest or vitest',
    'steps': [
      {
        'text': 'Write the OpenAPI document first for both endpoints, including the error response schema.',
        'code': 'paths: /v1/items, /v1/items/{itemId}   schemas: Item, Problem, Page',
        'lang': 'yaml',
      },
      {
        'text': 'Implement keyset paging with a unique tiebreaker and a server-side cap on limit.',
        'code': 'WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 51',
        'lang': 'sql',
      },
      {
        'text': 'Reject unknown filters and unsupported sort fields with 400, and return problem+json for every error.',
        'code': 'Content-Type: application/problem+json',
        'lang': 'http',
      },
      {
        'text': 'Test with 10,000 seeded rows: page through everything while inserting, and assert no duplicates or gaps.',
        'code': 'assert len(ids) == len(set(ids)) == 10000',
        'lang': 'python',
      },
    ],
    'done': [
      'Paging stays correct while rows are inserted during the walk.',
      'An unknown filter returns 400 with a problem body naming the parameter.',
      'limit=1000 is clamped or rejected, and the documented maximum matches the code.',
      'A generated client from the OpenAPI document calls both endpoints successfully.',
    ],
    'learn': 'Cursor paging, filter allowlists, and one error contract are the parts of an API that clients feel first. You will have a concrete answer to "why not offset?" and a test that proves it.',
  },
  {
    'title': 'An idempotent payment endpoint with replay tests',
    'brief': 'Add a POST that creates a charge, make it safe to retry with an idempotency key, and prove it under concurrency.',
    'time': 'Two weekends',
    'stack': 'Any web framework, PostgreSQL, a fake payment gateway you can count calls on',
    'steps': [
      {
        'text': 'Create the idempotency table with a unique constraint on (account_id, key) and a body hash.',
        'code': 'UNIQUE (account_id, key)   body_hash text   status int   response jsonb',
        'lang': 'sql',
      },
      {
        'text': 'Claim the key and write the charge in one transaction, returning the stored response on a duplicate.',
        'code': 'INSERT ... ON CONFLICT DO NOTHING RETURNING id',
        'lang': 'sql',
      },
      {
        'text': 'Return 422 when the same key arrives with a different body, and 409 when the first attempt is still in progress.',
        'code': '{"type":".../problems/key-reuse","status":422}',
        'lang': 'json',
      },
      {
        'text': 'Fire 20 concurrent requests with one key against a gateway stub that counts calls.',
        'code': 'assert gateway.calls == 1 and len({r.body["id"] for r in responses}) == 1',
        'lang': 'python',
      },
    ],
    'done': [
      'Twenty concurrent retries produce exactly one gateway call and one charge row.',
      'A replay returns the original status and body, byte for byte.',
      'Reusing a key with a changed amount fails with a clear 422.',
      'Keys expire after the documented window and the job that cleans them is scheduled.',
    ],
    'learn': 'Idempotency is a storage and transaction problem, not a header check. You will be able to explain exactly where the duplicate is stopped and show the test that proves it.',
  },
  {
    'title': 'A contract gate for a live service',
    'brief': 'Take an existing API, put its contract under version control, and make a breaking change fail CI before it reaches a client.',
    'time': 'A weekend',
    'stack': 'OpenAPI document, a linter, a schema diff tool, GitHub Actions',
    'steps': [
      {
        'text': 'Capture the current contract from the code or write it by hand, then check it in beside the service.',
        'code': 'openapi.yaml   lint: spectral   diff: oasdiff breaking',
        'lang': 'yaml',
      },
      {
        'text': 'Add a CI job that lints the document and fails the build on a breaking diff against main.',
        'code': 'oasdiff breaking --base origin/main --revision HEAD',
        'lang': 'bash',
      },
      {
        'text': 'Generate a client from the document and use it in an integration test against the running service.',
        'code': 'npx openapi-typescript openapi.yaml -o src/api.d.ts',
        'lang': 'bash',
      },
      {
        'text': 'Prove the gate works: open a pull request that removes a field and watch CI fail, then ship it additively instead.',
        'code': 'removed field -> job fails -> add field instead -> job passes',
        'lang': 'text',
      },
    ],
    'done': [
      'A pull request that removes or retypes a field fails CI with a readable message.',
      'The generated client compiles and passes one end-to-end test.',
      'The document is the only place response shapes are described.',
      'A deprecation note in the document names the removal date and the replacement field.',
    ],
    'learn': 'A contract is only real when a machine checks it. You will have a working example of a breaking change being caught before a client sees it.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'A resource, not an action': {
      'svg': chain([
        {'t': 'Client intent', 's': 'fetch, create, change, remove', 'f': 'fails here: the client models a verb, so it needs a new endpoint per action'},
        {'t': 'Resource path', 's': '/v1/orders/9f2c, plural nouns', 'f': 'fails here: an identifier format leaks into the path and clients start parsing it'},
        {'t': 'Method and filter', 's': 'GET, PATCH, DELETE plus query filters', 'f': 'fails here: a write hides inside GET and prefetchers trigger it'},
        {'t': 'Representation', 's': 'JSON fields the client can rely on', 'f': 'fails here: a field is renamed and installed clients break'},
        {'t': 'Outcome', 's': 'status code plus problem body', 'f': 'fails here: 200 with an error field makes failures look like success'},
      ]),
      'caption': 'How one client intent becomes a resource, a method, a representation, and an outcome.',
      'steps': steps(*(
        ('Client intent', 'the caller wants to read, create, change, or remove something', 'a noun and an identifier, never a verb', 'modelling the verb first produces /getOrder, /createOrder, /cancelOrder and three different error formats'),
        ('Resource path', 'names the collection or the single item, with the version prefix in one place', 'a stable path the client can store and link to', 'a path that embeds an internal database id or a slug that can change turns every link into a support ticket'),
        ('Method and filter', 'picks the HTTP method and any allowlisted query parameters', 'the method semantics and the filter values', 'a GET that mutates state fires twice from a browser prefetch and once from a link scanner'),
        ('Representation', 'returns the fields a client needs, named once and kept stable', 'JSON that the client maps to a model', 'renaming or retyping a field is a breaking change for every client that cannot be redeployed'),
        ('Outcome', 'sets the status code and, on failure, a problem body the client can act on', 'a code plus a machine-readable error type', 'returning 200 with an error field hides failures from retries, caches, and alerting'),
      )),
    },
    'Idempotency keys for writes': {
      'svg': chain([
        {'t': 'Client retry loop', 's': 'same key, same body, new attempt', 'f': 'fails here: a new key per attempt defeats the whole mechanism'},
        {'t': 'Edge and gateway', 's': 'forwards the key, applies rate limits', 'f': 'fails here: a proxy strips the header'},
        {'t': 'Key claim', 's': 'unique insert per account and endpoint', 'f': 'fails here: the claim happens after the charge'},
        {'t': 'The write itself', 's': 'charge, order, or message, once', 'f': 'fails here: a partial write leaves a key with no result'},
        {'t': 'Stored response', 's': 'status and body saved with the key', 'f': 'fails here: a replay returns a different body than the first call'},
      ]),
      'caption': 'Where a duplicate request is stopped, and what has to be stored for a replay to be safe.',
      'steps': steps(*(
        ('Client retry loop', 'decides to try again after a timeout, and reuses the key it generated for that logical attempt', 'the same key, the same body, and an attempt counter', 'generating a new key on each retry turns one intended charge into two real ones'),
        ('Edge and gateway', 'passes the header through and applies per-account limits so retries cannot become a flood', 'the request with its key intact', 'a proxy or framework that drops unknown headers makes every retry look new'),
        ('Key claim', 'inserts the key with a unique constraint scoped to the account and endpoint', 'a claim result: new or duplicate', 'checking for the key with a read and then writing is a race; two concurrent requests both see nothing'),
        ('The write itself', 'performs the charge or insert exactly once, inside the same transaction as the claim', 'the resulting record id and status', 'a write committed without its key, or a key committed without its write, leaves a state nobody can reconcile'),
        ('Stored response', 'returns the saved status and body on a replay, and rejects the same key with a different body', 'the original response, byte for byte', 'replaying a freshly computed response can show a different amount or timestamp than the caller originally saw'),
      )),
    },
  },
}

VIDEOS = {
  'A resource, not an action': {
    'id': 'SBeG6cl8BlA',
    'title': 'REST API Series | Tutorial 6: How to design URI/URL?',
    'channel': 'JR ACADEMY',
    'length': 'tutorial',
    'views': '17.8k',
    'why': 'A short, concrete walk through naming URLs for collections, items, and relationships. Use it to fix the habit of putting verbs in paths, then check your own routes against it.',
  },
  'Methods, safety, and idempotency': {
    'id': 'GiTz6Haph7s',
    'title': 'Every HTTP Method Explained: GET, POST, PUT, PATCH & More',
    'channel': 'WhiteboardDoodles',
    'length': 'explainer',
    'views': '1.6k',
    'why': 'A whiteboard tour of each method and where it is meant to be used. Watch it for the vocabulary, then read RFC 9110 for the normative rules on safety and idempotency.',
  },
  'Status codes and problem details': {
    'id': 'CKKNdtfQfBg',
    'title': 'API Error Design Explained | How to Handle Errors the Right Way',
    'channel': 'Industry Ready Coder',
    'length': 'walkthrough',
    'views': '119',
    'why': 'A practical look at error shapes and status choices. Pair it with RFC 9457, which defines the problem details fields this page uses.',
  },
  'Pagination: offset, cursor, and stable order': {
    'id': 'mvlzhBgGS4s',
    'title': 'API Pagination - Offset and Cursor Pagination Explained',
    'channel': 'Caleb Curry',
    'length': 'tutorial',
    'views': '33.3k',
    'why': 'The clearest short comparison of offset and cursor paging with code. It shows the drift problem concretely, which is the part most tutorials skip.',
  },
  'Collections: filtering, sorting, and field selection': {
    'id': 'KxxjJdeggSs',
    'title': 'The SQL for the Web, an overview of OData Query options',
    'channel': 'Tek Na Msangi',
    'length': 'overview',
    'views': '46',
    'why': 'A tour of a mature query-option vocabulary: filter, orderby, select, and expand. Useful as a reference for what a collection API can expose, and for why most teams keep it smaller.',
  },
  'Idempotency keys for writes': {
    'id': '5yRmSR1bPWY',
    'title': 'Idempotency in Depth: Retries Without Double Charges',
    'channel': 'Prateek Goel | GrowAsEngineers',
    'length': 'deep dive',
    'views': '71',
    'why': 'A system-design treatment of retries, keys, and duplicate suppression. Watch it before designing the storage for your own key table.',
  },
  'Rate limits, quotas, and retries': {
    'id': 'ZrPbP3aeZdk',
    'title': 'Rate Limiter System Design: Token Bucket vs Leaky Bucket vs Sliding Window',
    'channel': 'Eric Roby',
    'length': 'walkthrough',
    'views': '1.2k',
    'why': 'Explains the algorithms behind a limit, which matters when you have to choose one and defend it. The client-side backoff half is on you.',
  },
  'Contract first, then code': {
    'id': '5j_dzGCxtoM',
    'title': 'API Design-First Workflow - January 2021',
    'channel': 'Stoplight',
    'length': 'talk',
    'views': '5.5k',
    'why': 'A walkthrough of design-first from the tool vendor that popularised the workflow. Watch it for the review step, then keep the document in your own repository.',
  },
}

# the five standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': 'Backward compatibility and additive change',
  'body': "A change is backward compatible when every correct client that works today keeps working without being redeployed, and that definition is stricter than most teams assume. Adding an optional request field is safe. Adding a required one is not. Adding a field to a response is safe for a client that ignores unknown fields and breaking for one that validates strictly, which is why tolerant readers are part of the contract rather than a client's private choice. Changing a type is breaking even when the values look the same, so a number that becomes a string breaks every parser. Adding a value to an enum is breaking for any client with an exhaustive switch, so either declare enums open in the contract or version the change. The silent one is a semantic change: the field is still called total, it is now net of tax, no schema diff catches it, and every consumer is quietly wrong. The practical control is a schema diff in CI that classifies each change as compatible or breaking, plus a rule that semantics never change under the same name.",
  'code': r'''# contract check in CI: classify the diff instead of hoping
from openapi_diff import compare

old = load_spec("openapi.v1.yaml")
new = load_spec("openapi.v2.yaml")
report = compare(old, new)

BREAKING_KINDS = {"request-property-required-added", "response-property-removed",
                  "property-type-changed", "enum-value-removed", "path-removed"}

breaking = [c for c in report.changes if c.kind in BREAKING_KINDS]
for c in report.changes:
    print(("BREAKING " if c.kind in BREAKING_KINDS else "ok       "), c.kind, c.path)

if breaking:
    raise SystemExit(f"{len(breaking)} breaking change(s): ship a new version or revert")''',
  'lang': 'python'},
 {'name': 'Webhooks and outbound event notifications',
  'body': "A webhook is your API in reverse: you call the customer's server, so every failure mode you handle for inbound requests becomes a failure mode you own. Sign the payload with an HMAC over the raw body plus a timestamp, and send the signature in a header, so the receiver can prove the request came from you and reject a replay outside a short window. Deliver at least once and say so: include an event id the receiver dedupes on, because a retry after a timeout will arrive twice and a payment confirmation applied twice is a real bug. Do not promise ordering, because retries and parallel delivery reorder events, so put a sequence number or a version on the payload and let the receiver decide. Answer fast and do the work after: a receiver that processes for ten seconds before responding will time out, so the contract should be a 2xx within a second and a queue behind it. Then build the operational half, a retry schedule with backoff, a dead letter list, a replay endpoint, and a way to rotate the signing secret without breaking every subscriber at once.",
  'code': r'''import hashlib, hmac, json, time, uuid
import requests

SECRET = b"whsec_from_your_config"

def sign(body: bytes, ts: int) -> str:
    return hmac.new(SECRET, f"{ts}.".encode() + body, hashlib.sha256).hexdigest()

def deliver(url: str, event: dict, attempt: int = 1) -> bool:
    event = {**event, "id": event.get("id") or str(uuid.uuid4()), "attempt": attempt}
    body = json.dumps(event, separators=(",", ":")).encode()
    ts = int(time.time())
    r = requests.post(url, data=body, timeout=5, headers={
        "Content-Type": "application/json",
        "X-Event-Id": event["id"],              # the receiver dedupes on this
        "X-Timestamp": str(ts),
        "X-Signature": f"t={ts},v1={sign(body, ts)}",
    })
    if r.status_code >= 300:
        if attempt < 6:
            time.sleep(min(3600, 2 ** attempt))
            return deliver(url, event, attempt + 1)
        dead_letter(event)                      # replayable from the console
        return False
    return True

# the receiving side: verify over the raw body, then dedupe on the event id
def verify(raw: bytes, header: str, tolerance: int = 300) -> bool:
    parts = dict(p.split("=", 1) for p in header.split(","))
    ts = int(parts["t"])
    if abs(time.time() - ts) > tolerance:
        return False
    return hmac.compare_digest(sign(raw, ts), parts["v1"])''',
  'lang': 'python'},
 {'name': 'Bulk and batch endpoints',
  'body': "A client that needs twenty orders today will call your endpoint twenty times, and twenty round trips cost more than the payloads. A bulk endpoint collapses that into one request with two possible shapes. The synchronous shape takes a list of items, applies them, and returns one result per item, which suits tens to a few hundred small writes. The asynchronous shape takes a batch, answers 202 with a job id and a Location header, and lets the client poll or receive a webhook when the job finishes, which is the only sane option for thousands of rows or a job that takes minutes. Either way, cap the size explicitly, because an uncapped list is an accidental denial of service, and enforce the cap with a 413 rather than a timeout. A batch is not a transaction: give each item its own idempotency key, validate the whole request before executing any of it so a malformed item at position forty does not leave the first thirty-nine applied, and document that the response order matches the request order so a client can zip them together.",
  'code': r'''from fastapi import FastAPI
from pydantic import BaseModel, conlist

app = FastAPI()

class Item(BaseModel):
    sku: str
    qty: int
    idempotency_key: str

class BulkIn(BaseModel):
    items: conlist(Item, min_length=1, max_length=500)   # a cap, enforced by validation

@app.post("/v1/orders/bulk")
def bulk(body: BulkIn):
    results = []
    for i, item in enumerate(body.items):
        try:
            order = place_order(item.sku, item.qty, key=item.idempotency_key)
            results.append({"index": i, "status": 201, "order_id": order["id"]})
        except ValueError as e:                    # a per-item failure, not a request failure
            results.append({"index": i, "status": 422, "error": str(e)})
    failed = [r for r in results if r["status"] >= 400]
    return {"results": results,                    # same order as the request
            "applied": len(results) - len(failed),
            "failed": len(failed)}''',
  'lang': 'python'},
 {'name': 'Deprecation and sunset process',
  'body': "A deprecation is a communication process with dates, not an annotation in a document. It starts with measurement: who calls the endpoint, per API key, per client version and per endpoint, because an endpoint with three callers is a conversation and one with three hundred is a campaign. Then announce, with a date for the last supported day and a date the endpoint stops answering, in the changelog, in the docs, in the response headers and in a message to every registered owner. The headers are the cheap part and worth doing properly: Deprecation on every response from the old version, and Sunset with the date it will disappear. Then give the callers a path, which means a migration guide with a mapping from old field to new field, and dual-run where the old version is served by an adapter over the new implementation so you fix a bug once. Brownouts, where the old endpoint returns 410 for an hour on a published schedule, are the most effective reminder there is. Finish by returning 410 with a link to the replacement, not a 404 that looks like a typo.",
  'code': r'''# every response from a deprecated route carries the dates
from datetime import datetime, timezone
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

SUNSET = datetime(2027, 6, 30, tzinfo=timezone.utc)

class DeprecationHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/v1/"):
            response.headers["Deprecation"] = 'version="v1"; sunset="2027-06-30"'
            response.headers["Sunset"] = SUNSET.strftime("%a, %d %b %Y %H:%M:%S GMT")
            response.headers["Link"] = '<https://docs.example.com/v2/migrate>; rel="deprecation"'
        return response

# after the sunset date the old path answers honestly instead of 404ing
def gone(request):
    return JSONResponse(status_code=410, content={
        "error": "version_retired", "message": "v1 was retired on 2027-06-30",
        "migration": "https://docs.example.com/v2/migrate"})''',
  'lang': 'python'},
 {'name': 'Partial failure in bulk operations',
  'body': "A bulk endpoint that returns 200 or 500 has thrown away the information the client needs. The useful contract reports per item: the index, the identifier the client sent, a status, and an error code when it failed, so a caller can retry exactly the failures instead of the whole batch. Three decisions go with that. Validate the request as a whole before executing any of it, so a bad item at position forty does not leave thirty-nine orders created; then execute with best effort and report the results. Decide the HTTP status deliberately: 200 with a per-item report is easiest for clients, 207 Multi-Status exists for this case, and a 400 is right only when the batch itself is malformed. And make each item idempotent on its own key, because the retry of a partially applied batch will resend the items that already succeeded. For anything with side effects outside the database, a payment, an email, a shipment, record the compensation for each applied item so a failed batch can be undone rather than argued about.",
  'code': r'''from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI()

@app.post("/v1/invoices/bulk", status_code=207)          # Multi-Status: some items may fail
def bulk(invoices: list[dict]):
    for inv in invoices:                                  # phase 1: validate all of it
        if not inv.get("customer_id") or inv.get("amount", 0) <= 0:
            return JSONResponse(status_code=400, content={
                "error": "invalid_batch",
                "detail": f"bad invoice {inv.get('ref')}: customer_id and a positive amount are required"})

    results, applied = [], []
    for inv in invoices:                                  # phase 2: best effort, reported per item
        try:
            row = create_invoice(inv)                     # keyed on inv["ref"], so a retry is safe
            applied.append(row["id"])
            results.append({"ref": inv["ref"], "status": 201, "id": row["id"]})
        except Exception as e:
            results.append({"ref": inv["ref"], "status": 422, "error": str(e)})

    return {"results": results,
            "applied": applied,
            "retry": [r["ref"] for r in results if r["status"] >= 400]}''',
  'lang': 'python'},
]
