from diagrams import chain, steps

PAGE = {
  'title': 'API Versioning',
  'standfirst': 'Every API changes and every client is somebody else\'s code. Versioning is how you keep changing without breaking the callers you cannot redeploy: what counts as a break, where the version lives, how to deprecate something people depend on, and how to prove a change is safe before it ships.',
  'what': {
    'plain': 'Versioning is a promise about compatibility. It says: code written against this contract will keep working, and when it will stop working you will be told early and precisely. That promise has two halves. The first is technical: what counts as a breaking change, where the version number lives in the request, and how the server keeps two shapes alive at once. The second is social: who is allowed to depend on what, how much notice they get before a removal, and who is accountable when a client breaks anyway. Most teams get the first half roughly right and the second half wrong, which is why "we versioned it" is often followed by a partner outage. A version is not a number you increment when you feel like it. It is a boundary you draw around a set of clients, with a date attached.',
    'picture': 'A payments API serves /v1/charges and /v2/charges from the same codebase. Version one returns amount as a decimal string; version two returns amount_cents as an integer plus a currency. A shared service layer produces the domain object, and two thin adapters shape it. The old version still works because thousands of merchant servers parse the string, and the new version exists because every new integration was getting the decimal wrong. A deprecation header on every v1 response names the removal date, and a dashboard shows which merchant still calls it.',
    'aside': 'Version the contract, not the deployment. Clients cannot see your release numbers, only the shape of the response.',
  },
  'why': {
    'problem': 'A team ships a small improvement: rename a field, make a parameter required, tighten a validation rule, change a sort order. Their own tests pass because their own client is updated in the same deploy. Then a partner integration fails, a mobile app crashes on parse, and the incident review discovers that six clients depended on behaviour nobody had written down. The API had no version boundary, so every change was simultaneously safe and breaking depending on who you asked.',
    'before': 'Early web APIs simply changed and told consumers to keep up, which worked while one team owned both sides. As soon as an API had external consumers, teams copied library versioning: a number in the URL, a new major version whenever the old one became awkward, and a changelog nobody read. That produced a different failure: five versions alive at once, each with its own bugs, because removal was politically expensive and technically tangled. The current practice is stricter about both ends. Additive change ships without a new version, breaking change gets a new one, and every version carries a dated deprecation and a measured migration.',
    'aside': 'The expensive part of versioning is not the second code path. It is the years you spend supporting the first one.',
  },
  'concepts': [
    {
      'name': 'What actually counts as a breaking change',
      'body': r"""A breaking change is any change that can make an existing, correct client fail or behave differently without being redeployed. Removing a field, renaming one, changing its type, changing the meaning of a value, making an optional request field required, adding a validation rule that rejects input the server previously accepted, changing default sort order, changing a status code for the same condition, tightening a rate limit below what clients were told, or changing how pagination cursors are interpreted. All of those break someone. Adding a new optional response field, adding a new endpoint, adding a new optional request parameter with a safe default, or adding a new enum value in a field clients treat as a string are usually safe, with the enum caveat that a client with a strict switch will crash on an unknown value. Write the classification down, put it in the pull request template, and automate the obvious cases with a schema diff. The subtle ones are semantic: a field that used to mean "amount in the merchant's currency" and now means "amount in the account's currency" has not changed type, and it will still corrupt every downstream report.""",
      'code': r"""BREAKING                              ADDITIVE
remove or rename a field              add an optional response field
change a field type                   add a new endpoint
add a required request field          add an optional request param
add validation that rejects input     add a new error type for new cases
change default sort or page size      raise a limit with notice
change the meaning of a value         add an enum value clients ignore""",
      'lang': 'text',
    },
    {
      'name': 'Path, query, and header versioning',
      'body': r"""There are three common places to put a version, and they fail in different ways. In the path (/v1/orders) it is visible, cacheable, easy to route, easy to log, and impossible to forget in a browser test. It also forces the version into every URL a client stores, so links and webhooks carry it forever. In a query parameter (?version=2) it is easy to add but easy to omit, and intermediaries cache on the full URL, which multiplies cache entries. In a header (Accept: application/vnd.example.v2+json, or an API-Version header) it keeps URLs stable and is closer to how content negotiation is supposed to work, but it is invisible in logs unless you record it, awkward to test by hand, and frequently stripped by proxies. Pick one and enforce it: a request with no version should either get a documented default or a 400, never a silent guess. Whatever you choose, record the resolved version on every request, in logs, traces, and error bodies, so an incident can be scoped to one version instead of the whole service.""",
      'code': r"""GET /v1/orders/9f2c                      # path version, visible everywhere
GET /orders/9f2c?version=2                # query version, easy to forget
GET /orders/9f2c
Accept: application/vnd.acme.v2+json      # media type version
API-Version: 2026-12-01                   # date-based version header""",
      'lang': 'http',
    },
    {
      'name': 'Media types and content negotiation',
      'body': r"""HTTP already has a mechanism for "give me this resource in that shape": the Accept header, answered with Content-Type. Media type versioning uses it properly, with a vendor type such as application/vnd.acme.v2+json, and a server that returns 406 Not Acceptable when it cannot satisfy the request. The advantage is that the URL identifies the resource and the header identifies the representation, which is conceptually clean and lets one endpoint serve several shapes. The costs are real: clients that set Accept poorly get 406s they do not understand, caches key on the header only if Vary: Accept is set, and a proxy that normalises headers can collapse two versions into one. If you go this route, always set Vary, always return a default for a missing or wildcard Accept, and keep the media type registry in the documentation so integrators can copy a working value. Many teams use a simple version header instead, because it keeps the benefit of stable URLs without pretending the whole content-type negotiation machinery is in play.""",
      'code': r"""GET /orders/9f2c
Accept: application/vnd.acme.v2+json

HTTP/1.1 200 OK
Content-Type: application/vnd.acme.v2+json
Vary: Accept

HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
{"type":".../problems/unsupported-media-type","detail":"Supported: v1, v2"}""",
      'lang': 'http',
    },
    {
      'name': 'Additive change and tolerant readers',
      'body': r"""The cheapest version is the one you never have to create. If clients ignore unknown fields and treat enums defensively, most changes can ship additively and no version boundary is needed. That is a client-side discipline you have to demand explicitly, because default behaviour varies: some JSON parsers reject unknown fields, some typed clients fail on an unexpected enum value, and some mobile code does a strict switch on a status string. Publish the rule in your integration guide: unknown fields must be ignored, enum values must be handled by a default branch, and clients must not depend on field order or on the presence of optional fields. On the server side, additive means genuinely additive: a new field that is always present with a real value, not a field that is sometimes null and sometimes missing depending on a feature flag. Prefer a single new field over repurposing an old one, and when you must change meaning, add a new field, keep the old one correct, and let the old one die on a schedule.""",
      'code': r"""// tolerant client: unknown fields ignored, unknown enum handled
type Order = { id: string; status: string; total_cents?: number };
const status = order.status;
const label = KNOWN[status] ?? "Processing";   // never throw on a new value""",
      'lang': 'js',
    },
    {
      'name': 'Deprecation, sunset, and migration windows',
      'body': r"""A deprecation is a communication process with dates, not an annotation. Start by measuring who uses the thing: per API key, per client version, per endpoint. Then announce the change with a date, the replacement, and a migration example, through the channel your consumers actually read, and repeat it. On the wire, mark responses with a Deprecation header and a Sunset header carrying the removal date, and link a human-readable notice; RFC 8594 defines Sunset, and the IETF has since standardised a Deprecation header field for exactly this. Give a window long enough for a mobile release cycle, usually three to six months for public APIs, and shorter for internal ones with a real owner. Send reminders at the halfway point and two weeks before the date, and contact the top consumers directly instead of hoping they read a changelog. On the removal date, remove it. A deprecation that never lands teaches every consumer that your dates are decorative.""",
      'code': r"""HTTP/1.1 200 OK
Deprecation: @1767225600
Sunset: Wed, 31 Mar 2027 23:59:59 GMT
Link: <https://api.example.com/notices/amount-field>; rel="deprecation"

# removal checklist
1. traffic for the old field < 0.1% for 14 days
2. top 10 consumers contacted and confirmed
3. changelog entry published, date announced twice
4. old field deleted, contract diff merged""",
      'lang': 'http',
    },
    {
      'name': 'Versioning inside the database and events',
      'body': r"""An API version is only the outside of the problem. Behind it, the database schema and the events you publish also change, and they break things in ways a version prefix cannot hide. The reliable pattern is expand and contract: add the new column or table, write both shapes for a period, migrate readers, then remove the old one. Never rename a column in place while two versions of the service are running, because a rolling deploy will have one process reading the name you just removed. For events, treat the payload as a public contract with the same rules: add fields, never repurpose them, keep consumers tolerant, and put a schema registry or a versioned topic in front so a consumer can detect an incompatible change instead of silently misreading it. Backfills are part of the same work: a new column is not usable until historical rows are populated, and that job needs a rate limit, a resume point, and a way to verify completeness before you switch reads over.""",
      'code': r"""-- expand
ALTER TABLE orders ADD COLUMN total_cents bigint;
UPDATE orders SET total_cents = round(total * 100) WHERE total_cents IS NULL;  -- batched
-- dual write, dual read behind a flag
-- contract
ALTER TABLE orders DROP COLUMN total;   -- only after readers moved""",
      'lang': 'sql',
    },
    {
      'name': 'Consumer-driven contract tests',
      'body': r"""A schema diff catches structural breaks; it cannot catch a consumer that depends on a field being present, a value being sorted a particular way, or an error being returned with a specific code. Consumer-driven contract testing flips the direction: each consumer declares the interactions it needs, the provider verifies those expectations against its real responses in CI, and a change that violates them fails before deploy. Pact is the most common implementation, with a broker storing each consumer's contract and a provider verification step that replays them. The discipline is what matters: contracts describe what the consumer uses, not the whole response, so a provider can still add fields freely. Keep the contracts small and specific, run verification on every provider build, and mark a contract as can-i-deploy only when the provider version has passed it. This is the mechanism that turns "we think nobody uses that field" into evidence.""",
      'code': r"""// consumer test
pact.addInteraction({
  uponReceiving: 'a single order',
  withRequest: { method: 'GET', path: '/v1/orders/9f2c' },
  willRespondWith: { status: 200, body: like({ id: '9f2c', status: 'paid' }) }
});

# provider verification in CI
pact-provider-verifier --provider-base-url=$URL --pact-broker-base-url=$BROKER""",
      'lang': 'js',
    },
    {
      'name': 'Rolling out a version across clients',
      'body': r"""Shipping a new version is a deployment problem as much as a design problem. Keep both versions behind one router, with a thin adapter per version over a shared domain layer, so business logic is written once and only the shape differs. Roll the new version out to internal clients first, then to a small cohort of external partners, watching error rate and latency per version. Feature-flag the cutover so you can route a single account back to the old shape while you investigate, and keep the old version's data path read-only when you start winding it down. Publish a per-version dashboard: requests, error rate, top consumers, and the percentage of traffic still on the deprecated shape. That dashboard is what makes the removal conversation factual. Without it, the discussion is about fear; with it, it is about a number and a date.""",
      'code': r"""router.use('/v1', v1Adapter(domain));
router.use('/v2', v2Adapter(domain));

# per-version telemetry
api.requests{version="v1",client="merchant_42"}  1.2k/min
api.old_field_reads{version="v1",field="total"}  0.03%""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'A field rename that took down two partner integrations',
      'problem': 'A team renames amount to amount_cents in the order response, updates their own client in the same deploy, and ships. Two partners start throwing parse errors within the hour.',
      'steps': [
        {
          'text': 'Classify the change honestly: a removed field with a different name and type is breaking, not a tidy-up.',
          'code': 'removed "amount" (string) + added "amount_cents" (int) -> BREAKING',
          'lang': 'text',
        },
        {
          'text': 'Roll forward additively: restore amount, keep it correct, and add amount_cents alongside it.',
          'code': '{"amount": "49.00", "amount_cents": 4900, "currency": "INR"}',
          'lang': 'json',
        },
        {
          'text': 'Add a schema diff to CI so the next rename fails the build, and instrument reads of the old field per API key.',
          'code': 'oasdiff breaking --base origin/main --revision HEAD   # exit 1',
          'lang': 'bash',
        },
        {
          'text': 'Deprecate amount with a date and a migration example, then remove it when the read count is near zero for two weeks.',
          'code': 'Sunset: Wed, 31 Mar 2027 23:59:59 GMT',
          'lang': 'http',
        },
      ],
      'final': 'Both partners keep working through the transition, the rename is documented with a date, and the next breaking change cannot reach main without a failing check.',
    },
    {
      'title': 'Two versions served from one codebase without forking it',
      'problem': 'The team needs a v2 that returns integers for money and a cursor instead of page numbers, but copying the service would mean two bug queues.',
      'steps': [
        {
          'text': 'Separate the domain from the wire: keep one order service returning a domain object, and put shaping in a version adapter.',
          'code': 'domain.getOrder(id) -> Order{ totalCents, cursor }\nv1Adapter -> { total: "49.00", page: 3 }\nv2Adapter -> { total_cents: 4900, next_cursor: "..." }',
          'lang': 'text',
        },
        {
          'text': 'Route by path and attach the resolved version to the request context so logs and errors carry it.',
          'code': 'GET /v1/orders/9f2c -> ctx.version = "v1"',
          'lang': 'text',
        },
        {
          'text': 'Write one contract test per version against the same domain fixtures, so both adapters are exercised on every build.',
          'code': 'for v in ("v1","v2"): assert shape(get(f"/{v}/orders/9f2c")) == expected[v]',
          'lang': 'python',
        },
        {
          'text': 'Add per-version error rate and traffic to the dashboard before the first partner is switched over.',
          'code': 'api.errors{version="v2"} / api.requests{version="v2"}',
          'lang': 'text',
        },
      ],
      'final': 'One business logic path, two thin shapes, and telemetry that tells you which version is failing instead of a single blended error rate.',
    },
    {
      'title': 'A deprecation that finally landed',
      'problem': 'A legacy field has been marked deprecated in the docs for two years and 30 percent of traffic still reads it, so nobody dares remove it.',
      'steps': [
        {
          'text': 'Measure instead of guessing: count reads of the field per API key over 30 days.',
          'code': 'sum by (api_key) (rate(field_reads_total{field="total"}[30d]))',
          'lang': 'text',
        },
        {
          'text': 'Contact the top ten consumers with a date, a replacement, and a code sample, and note who replied.',
          'code': 'merchant_42  41% of old-field reads  -> emailed, migration confirmed',
          'lang': 'text',
        },
        {
          'text': 'Emit Deprecation and Sunset headers on every response that still carries the field, and add a docs notice with the same date.',
          'code': 'Deprecation: @1767225600\nSunset: Wed, 31 Mar 2027 23:59:59 GMT',
          'lang': 'http',
        },
        {
          'text': 'Set a removal gate: below 0.1 percent for 14 days, then delete the field, merge the diff, and announce the removal.',
          'code': 'old_field_reads < 0.001 for 14d -> remove',
          'lang': 'text',
        },
      ],
      'final': 'A dated removal instead of an open-ended apology, with a measured gate that makes the decision defensible to the one partner who complains.',
    },
    {
      'title': 'An event payload change that corrupted a consumer report',
      'problem': 'A producer adds a field to an order event and reorders keys. One consumer, written with a strict schema, drops every event, so its nightly report silently reports zero orders.',
      'steps': [
        {
          'text': 'Reproduce the drop in staging with the consumer\'s real schema and confirm the failure is at parse time, not business logic.',
          'code': 'AvroTypeException: Unknown field: total_cents',
          'lang': 'text',
        },
        {
          'text': 'Make the consumer tolerant: read by field name, ignore unknown fields, and default missing optional ones.',
          'code': 'const { id, status, total_cents = null } = event;',
          'lang': 'js',
        },
        {
          'text': 'Put a schema registry in front of the topic and make the producer check compatibility before publishing.',
          'code': 'POST /compatibility/subjects/orders-value/versions/latest  -> is_compatible: false',
          'lang': 'http',
        },
        {
          'text': 'Add a consumer-side canary that fails loudly on a parse error instead of dropping the event, and alert on the count of dropped events.',
          'code': 'events_dropped_total > 0 for 5m -> page',
          'lang': 'text',
        },
      ],
      'final': 'The report recovers, the producer cannot publish an incompatible schema again, and a silent drop becomes a visible alert instead of a quiet zero.',
    },
  ],
  'mistakes': [
    {
      'title': 'Treating a rename as a refactor',
      'wrong': 'Rename amount to amount_cents in the response, update the internal client, and call it cleanup',
      'right': 'Add amount_cents beside amount, keep both correct, deprecate the old one with a date, then remove it',
      'why': 'Every external client is code you did not update. A rename is a removal plus an addition, which is the definition of breaking. Catch it with a schema diff in CI and by asking, for each removed field, which deployed client still reads it. If the answer is "I think none", the answer is a measurement, not a guess.',
    },
    {
      'title': 'A version number with no policy behind it',
      'wrong': 'Increment the path version for every change, including new optional fields',
      'right': 'Ship additive changes in the current version, reserve a new major version for breaking changes, and state the policy',
      'why': 'Version inflation multiplies the code paths and bug queues you maintain, and consumers stop trusting the number because v7 changed nothing they care about. Catch it by writing the classification into the pull request template and reviewing it: if the diff is additive, the version must not move.',
    },
    {
      'title': 'A deprecation with no date',
      'wrong': 'Mark a field deprecated in the docs and keep it forever because someone might use it',
      'right': 'Announce a date, emit Sunset headers, measure old-field traffic, contact top consumers, then remove on the date',
      'why': 'A deprecation without a date is a promise to maintain two shapes indefinitely, and it teaches consumers that your warnings are noise. Catch it by refusing to merge a deprecation without a date and an owner, and by putting the removal in the same tracker as any other deadline.',
    },
    {
      'title': 'Renaming a database column under a rolling deploy',
      'wrong': 'ALTER TABLE orders RENAME COLUMN total TO total_cents in a single migration, then deploy',
      'right': 'Add the new column, backfill in batches, dual write, move readers, then drop the old column in a later release',
      'why': 'During a rolling deploy, old and new processes run at once, and one of them is using the name you just removed. The same applies to events. Catch it with expand and contract as a written rule, and by running the migration against a copy of production while both app versions are up.',
    },
    {
      'title': 'Assuming a header version survives the network',
      'wrong': 'Version by a custom header and rely on every intermediary to forward it',
      'right': 'Either use a path version, or verify header forwarding end to end and set Vary where caches are involved',
      'why': 'Proxies, gateways, and CDN rules strip or normalise headers, so two clients can silently receive the same default version. Catch it by logging the resolved version on every request and asserting it in a test that goes through the real edge, not directly to the app.',
    },
  ],
  'interview': [
    {
      'q': 'What counts as a breaking change, and how do you decide?',
      'a': 'Anything that can make a correct existing client fail or behave differently without being redeployed: removed or renamed fields, type changes, new required request fields, new validation that rejects previously accepted input, changed sort order, changed meaning of a value, or a changed status code for the same condition. Adding an optional response field or a new endpoint is additive. The test is per deployed client, not per intention, and a schema diff plus a read-count measurement is how you check.',
    },
    {
      'q': 'Path versioning or header versioning: which would you choose and why?',
      'a': 'Path versioning for most public APIs, because it is visible in logs, URLs, and tests, and it cannot be stripped by a proxy. Header or media type versioning when URLs must stay stable across versions, which is more conceptually correct but needs Vary headers, careful logging, and a verified path through the edge. The mistake either way is not recording the resolved version per request.',
    },
    {
      'q': 'How do you avoid creating a new version for every change?',
      'a': 'Make clients tolerant and keep changes additive: new optional fields, new endpoints, new enum values handled by a default branch. Publish that rule in the integration guide and test it, because default JSON behaviour varies. Most changes then ship inside the current version, and a new version is reserved for genuine breaks, which keeps the number meaningful.',
    },
    {
      'q': 'Walk me through deprecating a field that half your traffic still uses.',
      'a': 'Measure reads per API key, contact the consumers behind the top share with a date and a migration example, emit Deprecation and Sunset headers on every response that carries the field, and set a removal gate such as under 0.1 percent for fourteen days. Send reminders at the halfway point and near the date, then remove it on the date and announce it. Without the measurement the conversation is about fear; with it, it is about a number.',
    },
    {
      'q': 'What is expand and contract, and why does a rolling deploy force it?',
      'a': 'Expand adds the new column or field and writes both shapes; contract removes the old one after every reader has moved. A rolling deploy runs old and new code at once, so a rename in place breaks whichever process is still on the old name. Backfill in batches, dual write, switch readers behind a flag, verify completeness, then drop the old shape in a later release.',
    },
    {
      'q': 'A partner says your API changed and broke them. How do you find out what happened?',
      'a': 'Ask for the request id and timestamp, then pull the resolved version, the deployed revision, and the response body from logs. Compare the response against the contract for that version, and check whether the client was on a deprecated field or an undocumented behaviour. Then check whether the change was additive in principle but breaking in practice, such as an enum value the client switched on.',
    },
    {
      'q': 'How do consumer-driven contract tests differ from a schema diff?',
      'a': 'A schema diff compares two versions of the provider contract and finds structural breaks. A contract test records what a specific consumer actually uses and verifies the provider against it, so it catches behavioural dependencies such as a required field, an ordering assumption, or a specific error code. They complement each other: the diff runs on every change, the contracts prove the consumers you know about still work.',
    },
    {
      'q': 'Design versioning for an API with 200 internal services and 30 external partners.',
      'a': 'Split the audiences. Internal services get consumer-driven contracts in CI, additive change by default, and short deprecation windows with a named owner per consumer. External partners get a versioned public surface, path versions, dated deprecations of three to six months, per-key traffic dashboards, and a published compatibility policy. Internally, most changes should never reach a version boundary because the contracts catch them first; externally, every breaking change gets a version and a date.',
    },
    {
      'q': 'How would you migrate 400 clients from v1 to v2 over six months?',
      'a': 'Serve both from one domain layer with thin adapters, publish a migration guide with before-and-after payloads, instrument per-client v1 usage, and move clients in cohorts with a support channel for each. Offer a compatibility shim where the change is mechanical, such as a header that maps old field names to new ones, and keep it temporary. Track the v1 share weekly against the deadline, and escalate to named contacts when a client stalls.',
    },
    {
      'q': 'When is it acceptable to break an API on purpose?',
      'a': 'When keeping the old shape is actively dangerous, such as a field that leaks data or a flow with a security flaw, or when the cost of dual support exceeds the harm of the break. Then do it deliberately: a short notice, a new version, direct contact with every consumer, a migration path, and an incident-style communication plan. The difference between a deliberate break and an accident is that everyone knows the date in advance.',
    },
  ],
  'practice': [
    {
      'task': 'Take an API you know and classify its last ten changes as breaking or additive, with the evidence for each.',
      'good': 'Each change names the deployed client affected, or the measurement that proves none, and at least one change is reclassified after checking how a typed client parses it.',
    },
    {
      'task': 'Add a deprecation pipeline to a small service: Sunset headers, a per-key read metric, a gate, and a removal date.',
      'good': 'The old field has a date, a metric that proves who still reads it, a gate expressed as a number, and a removal commit that only lands when the gate passes.',
    },
    {
      'task': 'Write one consumer-driven contract for an endpoint and verify it against the provider in CI.',
      'good': 'The contract describes only the fields the consumer uses, verification runs on the provider build, and a provider change that removes a used field fails the build.',
    },
  ],
  'next': [
    ['RFC 8594: The Sunset HTTP Header Field', 'https://www.rfc-editor.org/rfc/rfc8594.html'],
    ['Semantic Versioning 2.0.0', 'https://semver.org/'],
    ['Pact: consumer-driven contract testing', 'https://docs.pact.io/'],
    ['Google API Improvement Proposals: versioning', 'https://google.aip.dev/185'],
    ['Stripe API versioning', 'https://docs.stripe.com/api/versioning'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a banking API for fintech clients',
    'context': 'This is an illustrative pattern for a bank exposing account and payment APIs to fintech clients, not a report about a named institution. Clients integrate once and then cannot redeploy quickly because they are regulated and audited. Every response shape is part of a compliance review, so a breaking change is a legal event as well as a technical one.',
    'flow': [
      {
        'step': 'The client calls a versioned path and the gateway resolves the version, attaches it to the request context, and logs it with the request id.',
        'code': 'GET /v2/accounts/acc_88/transactions?limit=100\nctx.version = "v2"',
        'lang': 'http',
      },
      {
        'step': 'A version adapter shapes the shared domain object, so both versions use one authorisation and ledger path.',
        'code': 'v2Adapter(tx) -> { id, amount_cents, currency, booked_at }',
        'lang': 'text',
      },
      {
        'step': 'A schema diff runs in CI against the published contract, and a contract test per major client runs on every build.',
        'code': 'oasdiff breaking --base main --revision HEAD',
        'lang': 'bash',
      },
      {
        'step': 'A deprecation is announced with a Sunset date, a migration example, and a named contact per client, tracked in a shared register.',
        'code': 'Sunset: Wed, 31 Mar 2027 23:59:59 GMT',
        'lang': 'http',
      },
    ],
    'failures': [
      {
        'what': 'A client reconciles the wrong amounts after a release.',
        'why': 'A field changed meaning without changing name or type, so the client kept parsing it and silently received a different unit.',
        'fix': 'Never repurpose a field. Add a new one with an explicit unit in its name, keep the old one correct until the sunset date, and add a semantic-change review step alongside the schema diff.',
      },
      {
        'what': 'A client fails after a mandatory compliance change is rolled out.',
        'why': 'The new required request field was added to the existing version, so every client that did not send it started receiving 422s.',
        'fix': 'Ship a new version with the field required, keep the old version with a server-side default for a stated window, and contact each client with the exact payload change.',
      },
      {
        'what': 'Nobody can say which clients still use v1 when the removal date arrives.',
        'why': 'Version was resolved at the edge but never recorded per API key, so traffic could not be attributed to a consumer.',
        'fix': 'Log the resolved version with the client id on every request, publish a per-version, per-client dashboard, and gate removal on measured traffic rather than on an estimate.',
      },
    ],
    'question': 'Who signs off on a breaking change when a contract is also a compliance artifact, and what evidence do they need?',
  },
  {
    'title': 'Sector deployment pattern: a SaaS platform with public and internal APIs',
    'context': 'This is an illustrative pattern for a B2B SaaS product with a public API, an internal service mesh, and a JavaScript SDK, not a report about a named company. The public API needs dated deprecations; internal services need to move faster without coordinating releases. Treating both audiences the same produces either a frozen internal platform or a public API that breaks monthly.',
    'flow': [
      {
        'step': 'Internal services use consumer-driven contracts in CI, so a provider change that breaks a known consumer fails before merge.',
        'code': 'pact-broker can-i-deploy --pacticipant orders --version $SHA',
        'lang': 'bash',
      },
      {
        'step': 'The public API publishes a compatibility policy, a versioned path, and a changelog generated from the contract diff.',
        'code': 'v2: additive -> changelog entry\nv2: breaking -> new path /v3 + sunset date',
        'lang': 'text',
      },
      {
        'step': 'The SDK is generated from the contract and released with the version it targets, so SDK users are never on a shape the API does not serve.',
        'code': 'sdk@4 -> API v2   sdk@5 -> API v3',
        'lang': 'text',
      },
      {
        'step': 'A per-version dashboard shows requests, errors, and top consumers, and the deprecation register links each entry to its removal pull request.',
        'code': 'api.requests{version="v1"} 0.4% of total',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Internal teams stop shipping because every change needs a public version.',
        'why': 'One compatibility policy was applied to both audiences, so internal-only changes were treated as public breaks.',
        'fix': 'Separate the surfaces. Internal services use contracts and additive change with no version boundary; only the public API gets versions and dated sunsets.',
      },
      {
        'what': 'An SDK release calls endpoints that no longer exist.',
        'why': 'The SDK was hand-maintained and drifted from the contract, so its version and the API version were unrelated.',
        'fix': 'Generate the SDK from the contract, tag it with the API version it targets, and run the SDK test suite against a live staging API on every contract change.',
      },
      {
        'what': 'A deprecation lands but nobody notices until a customer escalates.',
        'why': 'The announcement lived in a developer changelog that the account teams never read.',
        'fix': 'Route deprecations through the channel customers actually receive, such as account emails and in-product notices, and give support a one-line summary and a date for each.',
      },
    ],
    'question': 'Which API surface is allowed to break on a short notice, and who is accountable when a customer finds out from an error instead of an email?',
  },
]

PROJECTS = [
  {
    'title': 'Two versions, one domain layer',
    'brief': 'Build a small orders API with v1 and v2 shapes over one domain service, and prove both stay correct as the domain changes.',
    'time': 'One weekend',
    'stack': 'Any web framework, PostgreSQL or SQLite, OpenAPI documents per version',
    'steps': [
      {
        'text': 'Write the domain object and one service method, then two adapters that shape the response.',
        'code': 'domain.getOrder(id) -> v1 { total: "49.00", page: 2 } | v2 { total_cents: 4900, next_cursor }',
        'lang': 'text',
      },
      {
        'text': 'Route by path and attach the version to the request context, logging it with a request id.',
        'code': 'GET /v2/orders/9f2c -> ctx.version="v2", ctx.request_id="req_8c1f"',
        'lang': 'http',
      },
      {
        'text': 'Add a contract test per version against the same fixtures, and run both in CI.',
        'code': 'for v in ("v1","v2"): assert shape(get(f"/{v}/orders/9f2c")) == expected[v]',
        'lang': 'python',
      },
      {
        'text': 'Add a field to the domain and prove it appears in v2 without changing v1 by a byte.',
        'code': 'git diff --stat v1_fixtures/   # empty',
        'lang': 'bash',
      },
    ],
    'done': [
      'Both versions pass their contract tests from one domain implementation.',
      'Adding a domain field changes only the version that opts in.',
      'Every log line carries the resolved version and a request id.',
      'An unknown path version returns 404 with a problem body, not a silent default.',
    ],
    'learn': 'Versioning is shaping, not forking. You will have a working example of two shapes over one business path and a test that proves the old shape did not move.',
  },
  {
    'title': 'A deprecation with a measured gate',
    'brief': 'Deprecate a field end to end: header, metric, contact list, gate, and a removal that only lands when the number allows it.',
    'time': 'A weekend',
    'stack': 'Any service, a metrics backend, a scheduled job for the gate',
    'steps': [
      {
        'text': 'Instrument reads of the field per API key and expose a dashboard share of total reads.',
        'code': 'field_reads_total{field="total",api_key="merchant_42"}',
        'lang': 'text',
      },
      {
        'text': 'Emit Deprecation and Sunset headers plus a docs notice with the same date and a migration example.',
        'code': 'Deprecation: @1767225600\nSunset: Wed, 31 Mar 2027 23:59:59 GMT',
        'lang': 'http',
      },
      {
        'text': 'Write the gate as code: below 0.1 percent for 14 days opens a pull request that removes the field.',
        'code': 'if share < 0.001 for 14d: open_pr("remove total")',
        'lang': 'python',
      },
      {
        'text': 'Contact the top consumers and record who confirmed, then re-run the gate after each migration.',
        'code': 'merchant_42: migrated 2027-01-14 | partner_7: no reply -> escalate',
        'lang': 'text',
      },
    ],
    'done': [
      'The field has a date, a header, and a dashboard showing who still reads it.',
      'The removal pull request is opened by a job, not by memory.',
      'Every top consumer has a recorded contact and migration status.',
      'After removal, an old client receives a documented error, not a silent null.',
    ],
    'learn': 'A deprecation is a process with a number attached. You will have the artefact that turns "we should remove this someday" into a dated change nobody can argue with.',
  },
  {
    'title': 'A contract gate with Pact',
    'brief': 'Add consumer-driven contract testing to a provider and a consumer, and make an incompatible provider change fail CI.',
    'time': 'Two weekends',
    'stack': 'Pact, a broker (or the local broker image), GitHub Actions',
    'steps': [
      {
        'text': 'Write the consumer contract for the fields it actually uses, not the whole response.',
        'code': 'willRespondWith: { status: 200, body: like({ id: "9f2c", status: "paid" }) }',
        'lang': 'js',
      },
      {
        'text': 'Publish the contract to the broker and verify the provider against it on every build.',
        'code': 'pact-provider-verifier --provider-base-url=$URL --pact-broker-base-url=$BROKER',
        'lang': 'bash',
      },
      {
        'text': 'Add a can-i-deploy gate before the provider deploy step.',
        'code': 'pact-broker can-i-deploy --pacticipant orders --version $SHA --to-environment production',
        'lang': 'bash',
      },
      {
        'text': 'Prove it: remove a used field in a branch and watch verification fail, then add it back and watch it pass.',
        'code': 'verification FAILED (1 interaction) -> restore field -> verification OK',
        'lang': 'text',
      },
    ],
    'done': [
      'The provider build fails when a field the consumer uses is removed.',
      'A new optional field added by the provider does not fail verification.',
      'The deploy is gated on can-i-deploy for the exact commit being shipped.',
      'The consumer contract names only what it uses, so the provider keeps room to add.',
    ],
    'learn': 'Contracts encode what consumers actually depend on, which a schema diff cannot see. You will be able to show a provider change being blocked by a real consumer expectation.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'fundamentals',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'What actually counts as a breaking change': {
      'svg': chain([
        {'t': 'Proposed change', 's': 'field, rule, order, or meaning', 'f': 'fails here: the change is described as a refactor'},
        {'t': 'Deployed clients', 's': 'apps, partners, scripts you cannot redeploy', 'f': 'fails here: nobody knows which clients exist'},
        {'t': 'Contract diff', 's': 'removed, retyped, newly required', 'f': 'fails here: the document was never kept in sync'},
        {'t': 'Semantic check', 's': 'same name, different meaning', 'f': 'fails here: units or defaults change silently'},
        {'t': 'Decision', 's': 'additive in place, or a new version', 'f': 'fails here: the version moves for an additive change'},
      ]),
      'caption': 'A change is breaking or additive only relative to the clients that already exist.',
      'steps': steps(*(
        ('Proposed change', 'names the exact field, rule, or behaviour being changed', 'a diff of the contract, not a description of intent', 'calling a removal a cleanup skips the only question that matters: who reads it'),
        ('Deployed clients', 'lists the code that already depends on the old shape, including partners and scripts', 'a set of clients with owners', 'an unknown consumer is the one that pages you at 2am, so the list must come from telemetry'),
        ('Contract diff', 'compares the new contract to the published one and flags structural breaks', 'removed, retyped, and newly required fields', 'a contract that drifted from the code produces a clean diff for a real break'),
        ('Semantic check', 'asks whether any value changed meaning while keeping its name and type', 'a note per changed field: unit, default, ordering', 'a unit change from rupees to paise corrupts reports without a single failing parse'),
        ('Decision', 'chooses additive change in place or a new version with a sunset date', 'the version and the date', 'bumping the version for an additive change multiplies maintenance for no benefit'),
      )),
    },
    'Versioning inside the database and events': {
      'svg': chain([
        {'t': 'New requirement', 's': 'a field the schema cannot express', 'f': 'fails here: it is modelled as a rename'},
        {'t': 'Expand', 's': 'add column or field, keep the old', 'f': 'fails here: the column is NOT NULL with no default'},
        {'t': 'Backfill', 's': 'batched update with a resume point', 'f': 'fails here: one big UPDATE locks the table'},
        {'t': 'Dual write and read', 's': 'both shapes correct behind a flag', 'f': 'fails here: only new writes fill the new column'},
        {'t': 'Contract', 's': 'drop the old shape in a later release', 'f': 'fails here: an old process still reads it'},
      ]),
      'caption': 'Expand and contract: how a schema change survives a rolling deploy.',
      'steps': steps(*(
        ('New requirement', 'identifies what the current schema cannot express', 'a new column, table, or event field', 'renaming in place looks smallest and breaks whichever process is still on the old name'),
        ('Expand', 'adds the new shape without touching the old one', 'a nullable column or an optional event field', 'a NOT NULL column with no default fails the migration on a table with rows'),
        ('Backfill', 'fills historical rows in batches with a checkpoint and a rate limit', 'rows updated so far, and a resume position', 'a single UPDATE over millions of rows locks the table and stalls writes'),
        ('Dual write and read', 'writes both shapes and moves readers over behind a flag', 'identical values in old and new shapes, verified by a comparison query', 'filling only new writes leaves old rows null and produces a partial feature'),
        ('Contract', 'removes the old shape once no process reads it', 'a migration that drops the column or field', 'an old process during a rolling deploy reads a column that no longer exists'),
      )),
    },
  },
}

VIDEOS = {
  'What actually counts as a breaking change': {
    'id': '2IxcjwBVouc',
    'title': 'Detect Backward Breaking API Changes Before They Break Your Consumers',
    'channel': 'Specmatic',
    'length': 'walkthrough',
    'views': '22',
    'why': 'Shows the automated diff approach in practice. Use it to see what a tool can catch, then write down the semantic cases a tool cannot.',
  },
  'Path, query, and header versioning': {
    'id': 'p306CaNU9CQ',
    'title': 'How API Versioning Prevents Breaks and Ensures Stability',
    'channel': 'Postman',
    'length': 'explainer',
    'views': '98',
    'why': 'A vendor-neutral overview of the placement options. It is short, so pair it with your own decision record explaining why you picked one.',
  },
  'Media types and content negotiation': {
    'id': 'xRyCykwqDEk',
    'title': 'Content Negotiation for REST APIs',
    'channel': 'Nordic APIs',
    'length': 'talk',
    'views': '1.3k',
    'why': 'Covers Accept, Content-Type, and Vary properly, which is exactly what media type versioning depends on. Watch it before promising header versioning to a partner.',
  },
  'Additive change and tolerant readers': {
    'id': 'jmoxGJ_sLgU',
    'title': "Roy Fielding Says: Don't Version APIs. Here's Why.",
    'channel': 'Milan Jovanović',
    'length': 'explainer',
    'views': '16k',
    'why': 'The argument for compatibility over version numbers, explained through Fielding\'s own position. Useful for understanding why tolerant clients are the cheaper strategy.',
  },
  'Deprecation, sunset, and migration windows': {
    'id': 'GkKhEdJMAwk',
    'title': 'On the Way to Perfection: How to Make API Changes Fast and Safely',
    'channel': 'Wix Engineering Tech Talks',
    'length': 'talk',
    'views': '18',
    'why': 'A team describing their real change process at scale, including how they decide what is safe. The deprecation discipline is the part worth copying.',
  },
  'Versioning inside the database and events': {
    'id': 'ONSCQWLD9d0',
    'title': 'Every engineer should know this.. (Expand-Contract Pattern)',
    'channel': 'Software Developer Diaries',
    'length': 'explainer',
    'views': '53k',
    'why': 'The clearest short explanation of expand and contract, which is the pattern that keeps a rolling deploy safe. Watch it before your next column rename.',
  },
  'Consumer-driven contract tests': {
    'id': 'j0xe2dfAI-I',
    'title': 'Consumer Driven Contract Testing with Pact - Theory',
    'channel': 'Kirill Ushakov - Web & Mobile Development',
    'length': 'theory',
    'views': '711',
    'why': 'Explains the model before the tooling, which is the right order. Follow it with a real contract on one endpoint rather than reading more theory.',
  },
  'Rolling out a version across clients': {
    'id': 'ZA-MzWpKvtQ',
    'title': 'API Versioning In Spring Framework 7 by Rossen Stoyanchev @ Spring I/O 2025',
    'channel': 'Spring I/O',
    'length': 'conference talk',
    'views': '9.2k',
    'why': 'A framework author on how version resolution actually works in a large stack, including the routing and mapping details teams get wrong. Useful even if you never write Java.',
  },
}

# the four standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': 'Semantic versioning for APIs',
  'body': "Semantic versioning is a promise about what a number means: major for a breaking change, minor for an additive one, patch for a fix that changes no interface. It is written for libraries, where a client installs an exact version, and an HTTP API is not quite that, because the client cannot reinstall the server. The useful reading for an API is that the major number is the only one that belongs in the URL or the media type, and minor and patch live in a changelog and a response header. A path of /v2/orders is honest. A path of /v2.3.1/orders is a version nobody can move off. The promise also has to be backed by a policy: what counts as breaking, how long a major version stays supported after the next one ships, and where the deprecation is announced. Without those, the number is decoration. Where an API does use full semver, it is usually in the SDK, where the client does control the installed version, and the two numbers should be linked by a documented compatibility table rather than by hope.",
  'code': r'''# the changelog is the contract; the tool bumps the number from the entries
# changelog/2.4.0.yml
release: 2.4.0
date: 2026-12-20
changes:
  - kind: added            # minor: new optional field, new endpoint
    summary: "orders.list returns a cursor field"
  - kind: fixed            # patch: behaviour unchanged for correct clients
    summary: "pagination no longer repeats the last row on an exact page boundary"
  - kind: breaking         # major: this entry must not appear in a minor or patch release
    summary: "none"

# CI gate: a breaking entry is only allowed in a major release
python - <<'PY'
import sys, yaml
rel = yaml.safe_load(open("changelog/2.4.0.yml"))
major = int(rel["release"].split(".")[0])
if any(c["kind"] == "breaking" for c in rel["changes"]) and rel["release"].split(".")[1:] != ["0", "0"]:
    sys.exit("breaking change outside a major release")
PY''',
  'lang': 'yaml'},
 {'name': 'GraphQL field deprecation',
  'body': "GraphQL has no URLs to version, so the discipline is additive evolution plus a deprecation directive. A field is marked @deprecated with a reason, which shows in introspection and in every generated client and IDE, and it keeps working until you remove it. That only works if you know who is still asking for it, and per-field usage is not in the server logs by default: it comes from a tracing layer that records the fields each operation selected, aggregated by client and version. The sequence is therefore measure, deprecate with a reason and a replacement, wait until the usage chart is zero for a full release cycle, then remove. Arguments and enum values deprecate the same way, and enum values need extra care because a client with an exhaustive switch breaks the day a new value appears, so clients should be told to handle unknown values. Run a schema diff in CI against the last published schema so a removal is caught in review rather than by a customer.",
  'code': r'''type Order {
  id: ID!
  total: Money!
  # deprecated with a reason and a replacement, still resolvable
  amount: Float! @deprecated(reason: "Use total, which carries the currency. Removed 2027-03.")
  totalMinor: Int! @deprecated(reason: "Use total.amountMinor.")
  total: Money!
}

# schema check in CI: removals and type changes fail the build
# graphql-inspector diff schema.graphql schema.next.graphql --rule dangerousBreaking
#   ✖ Field amount was removed from object type Order
#   ✔ Field totalMinor was deprecated

# and the usage you need before removing anything, from a tracing plugin
{
  "operation": "OrderQuery",
  "client": "web@4.2.0",
  "fields": ["Order.id", "Order.total", "Order.amount"]   # amount still in use by web 4.2.0
}''',
  'lang': 'text'},
 {'name': 'SDK versioning',
  'body': "An SDK is a second product with its own version, its own bugs and its own users, and it will outlive several versions of the API. The version has to be semver because a client pins it and installs it, and the promise has to hold: a minor release never breaks compilation, a major one may. Generated SDKs are the common case, and the trap is that a harmless-looking API change can produce a breaking generated change, because a field renamed in the spec becomes a renamed property in every language. Keep the generator's output committed so a diff is reviewable, and run the generator in CI so the SDK cannot drift from the spec. Publish a compatibility table that says which SDK versions speak to which API versions, and keep the previous major supported for a stated window after a new one ships. Two smaller rules: never bump a major for a change that is additive, because clients treat it as an emergency, and never ship a breaking change in a patch release, because that is the one version people upgrade without reading.",
  'code': r'''# the compatibility table is generated from the release manifest, not typed by hand
RELEASES = [
    {"sdk": "4.2.1", "api": ["2026-06-01", "2026-12-01"], "status": "current"},
    {"sdk": "4.0.0", "api": ["2026-06-01"], "status": "supported"},
    {"sdk": "3.9.0", "api": ["2025-12-01"], "status": "eol 2026-06-01"},
]

def check_pin(sdk_version: str, api_version: str) -> bool:
    for r in RELEASES:
        if r["sdk"] == sdk_version:
            if api_version not in r["api"]:
                raise SystemExit(f"sdk {sdk_version} does not support api {api_version}")
            if r["status"].startswith("eol"):
                print(f"warning: sdk {sdk_version} reaches end of life {r['status'][4:]}")
            return True
    raise SystemExit(f"unknown sdk version {sdk_version}")

# in the generated package, the API version is a constant the client sends
API_VERSION = "2026-12-01"          # generated from the spec, bumped by the release job
check_pin(SDK_VERSION, API_VERSION)''',
  'lang': 'python'},
 {'name': 'Numeric and date precision changes',
  'body': "The changes that break clients most quietly are the ones where the shape stays the same and the value does not. A total that was an integer number of rupees becomes a decimal, and every client that parsed it as an integer is now rounding. A timestamp in seconds becomes milliseconds, and a date that used to be 2026-12-28 turns into 2026. Money as a float becomes money as a string, and the client that added two floats now concatenates them. A local date becomes an offset timestamp, and every stored value shifts by a timezone. A 64-bit id passes through a JavaScript client, which holds it as a double and silently loses precision past two to the fifty-third, so the order id the client sends back is not the one it received. None of these are caught by a schema diff when the type is number before and after. The rules that prevent them: send money as an integer in minor units or as a string with a currency, send timestamps as ISO 8601 with an explicit offset, send ids as strings, and treat any change to precision or units as a breaking change that needs a new version.",
  'code': r'''# the shapes that survive a decade of clients
{
  "id": "ord_01J8X4",                                              # string, never a 64-bit int
  "total": {"amount": "129900", "currency": "INR", "minor_unit": 2}, # money, exact
  "placed_at": "2026-12-28T14:05:00+05:30",                         # ISO 8601 with offset
  "delivery_date": "2026-12-30",                                    # a date, no time
  "qty": 2
}

# and the check that catches a client breaking a big id in JavaScript
# node -e 'const id = "9007199254740993"; console.log(Number(id))'
# prints 9007199254740992: the id changed, and nothing in the response said so''',
  'lang': 'json'},
]
