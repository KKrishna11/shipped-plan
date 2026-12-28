from diagrams import chain, steps

PAGE = {
  'title': 'Workflow Automation',
  'standfirst': 'Workflow automation connects the tools a business already runs so work moves without a person copying data between tabs. Learn the mechanics, the failure modes, and the cost model that decides whether an automation is worth keeping.',
  'what': {
    'plain': 'Workflow automation means connecting applications so that an event in one triggers work in another, without a human in the middle. A platform such as Zapier, Make, n8n or Power Automate gives you a trigger (a new row, a webhook, a schedule), a set of actions (create a record, send a message, call an API), and some logic in between (filters, branches, loops, formatting). The platform holds the credentials, runs the steps, retries what fails and keeps a history. The same thing can be built in code, and often should be, but the platform is faster to change and visible to people who do not write code.',
    'picture': 'An order arrives in a store. A webhook fires to the automation platform, which looks up the customer, creates a fulfilment order at the warehouse, posts a message to the ops channel, and writes a row to a sheet for finance. Each step is a node with a credential and a payload. When the warehouse API returns a 503, the platform retries; when it returns a 422 because the address is invalid, it must not retry, and instead route to a human queue. That distinction, retry versus route, is most of the engineering in automation.',
    'aside': 'The hard part is never the first two nodes. It is what happens on the four hundredth run, when a duplicate webhook arrives at 2am and nobody is watching.',
  },
  'why': {
    'problem': 'Most operational work in a small company is copying data between systems: an order from the store into the warehouse, a form response into the CRM, a support ticket into a spreadsheet. It is slow, it is error-prone in exactly the cases that matter, and it does not scale past a certain volume. Automation removes the copying, which frees the people and, more importantly, makes the process consistent: the same order produces the same steps every time, which is what lets you measure and improve it.',
    'before': 'The category started with IFTTT in 2010, then Zapier in 2011, both built on the idea that any two web services could be joined by a trigger and an action. Make (formerly Integromat) added visual branching and iteration; n8n made the engine open source and self-hostable; Microsoft and Google bundled equivalents into their suites. Underneath, they all do the same thing: receive an event over HTTP, run a sequence of HTTP requests with stored credentials, and record what happened.',
    'aside': 'The economics are the trap. Per-task pricing means a badly designed loop can cost more than the employee it replaced, and the bill is invisible until the month it triples.',
  },
  'concepts': [
    {
      'name': 'Triggers, actions, and the shape of an automation',
      'body': 'A trigger is either an event pushed to you (a webhook, the good case) or a poll of someone else’s API on a schedule (the common case). An action is an API call with a payload. Between them sit filters, which stop the run early, and formatters, which turn one payload shape into another. The shape that survives is small and linear: one trigger, a handful of actions, and one error path. The shape that fails is a single workflow with fifteen nodes that does four unrelated jobs, because a failure in any node stops everything and nobody can say which job broke.',
      'code': r"""// n8n: the smallest useful shape
{
  "nodes": [
    { "name": "Order created", "type": "n8n-nodes-base.webhook",
      "parameters": { "path": "orders", "httpMethod": "POST" } },
    { "name": "Only paid orders", "type": "n8n-nodes-base.if",
      "parameters": { "conditions": { "string": [{ "value1": "={{$json.financial_status}}",
                                                   "value2": "paid" }] } } },
    { "name": "Create fulfilment", "type": "n8n-nodes-base.httpRequest",
      "parameters": { "method": "POST", "url": "https://3pl.example/api/orders" } }
  ]
}""",
      'lang': 'json',
    },
    {
      'name': 'Webhooks and polling: how triggers really fire',
      'body': 'A webhook is an HTTP request the source sends you when something happens: fast, cheap, and unreliable in a specific way, because nobody guarantees it arrives once, or in order, or at all. A poll asks the source every few minutes whether anything new exists: slower, costs a task per poll, and depends on the API having a reliable "since" cursor. Most platforms offer both and default to polling. Design for the webhook failure modes anyway: the same event may arrive twice, two events may arrive out of order, and a retry after a timeout may duplicate a successful call.',
      'code': r"""# webhook: the source calls you
POST /webhooks/orders
{ "id": "evt_8812", "type": "order.created", "data": { "id": 4471 } }

# polling: you ask, with a cursor
GET /orders?updated_since=2026-03-01T10:00:00Z&limit=100
# the cursor is the whole game: no cursor means duplicates or misses""",
      'lang': 'text',
    },
    {
      'name': 'Data mapping, expressions, and payload shape',
      'body': 'Mapping is where automations quietly break. The source sends a nested object; the destination wants flat fields with different names and types. Amounts arrive as strings, dates as local timestamps, booleans as "true" and 1. Write the mapping explicitly, with defaults for missing fields, and test it against a recorded real payload rather than the one in the documentation. Expressions are powerful and dangerous: a single unguarded path like data.customer.address.city throws when a customer has no address, and the whole run fails on a case that should have been routed to a human.',
      'code': r"""// fragile: one missing field kills the run
{ "city": "{{ $json.data.customer.address.city }}" }

// guarded, with a default and a type that matches the destination
{ "city":   "{{ $json.data?.customer?.address?.city ?? 'UNKNOWN' }}",
  "amount": "{{ Number($json.data.total_price) }}",
  "paid":   "{{ $json.data.financial_status === 'paid' }}",
  "at":     "{{ new Date($json.data.created_at).toISOString() }}" }""",
      'lang': 'js',
    },
    {
      'name': 'Idempotency, retries, and duplicate prevention',
      'body': 'Every automation that touches money, stock or messages must survive the same input twice. The mechanism is an idempotency key: a stable identifier for the event, stored before the side effect, checked on every attempt. Retries are only safe when the operation is idempotent or the key makes it so. The rule of thumb: retry on timeouts, connection errors, 429 and 5xx; do not retry on 400, 401, 403, 404 or 422, because the request is wrong and will stay wrong. A retry that succeeds on the second attempt is not a success story; it is a latent duplicate waiting for the day both attempts land.',
      'code': r"""// before the side effect, claim the event
INSERT INTO processed (event_id, seen_at)
VALUES ($1, now())
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;

// no row returned -> this event was already handled -> stop, do not send
if (rows.length === 0) return { skipped: 'duplicate' };

// only then call the side effect, with the same key downstream
await warehouse.createOrder(payload, { idempotencyKey: eventId });""",
      'lang': 'js',
    },
    {
      'name': 'Branching, loops, and sub workflows',
      'body': 'Branching is a filter with an else: route by order value, by region, by customer type. Loops are where cost and correctness both go wrong, because a loop over 400 line items is 400 API calls and 400 tasks, and a loop that calls the same endpoint in parallel will hit a rate limit. Cap the loop, batch where the API allows it, and move repeated logic into a sub-workflow that each caller invokes with parameters. A sub-workflow is also the unit of testing: it can be run on its own with a fixture, which a fifteen-node monster cannot.',
      'code': r"""// loop with a cap and a batch, not one call per item
const items = $json.line_items;
if (items.length > 100) throw new Error('order too large for this path: ' + items.length);

for (let i = 0; i < items.length; i += 20) {
  const batch = items.slice(i, i + 20);
  await $http.post('/stock/reserve', { lines: batch }, { timeout: 10000 });
}""",
      'lang': 'js',
    },
    {
      'name': 'Error handling: paths, dead letters, and alerts',
      'body': 'Three levels, and most automations have none of them. At the step: an error path that catches a failed node and routes it somewhere specific. At the workflow: a handler that records the failed payload, the node, the status code and the attempt count. At the account: an alert to a human channel when the failure rate crosses a threshold. The dead-letter store matters more than the alert, because the payload is what lets you replay after the fix. Without it, the only recovery is asking the customer to order again.',
      'code': r"""// error workflow: keep the payload, name the node, alert once
{
  "workflow": "{{ $execution.workflow.name }}",
  "node": "{{ $execution.lastNodeExecuted }}",
  "status": "{{ $json.error?.httpCode ?? 'unknown' }}",
  "attempt": "{{ $execution.retryOf ? 'retry' : 'first' }}",
  "payload": "{{ JSON.stringify($execution.data) }}",
  "at": "{{ new Date().toISOString() }}"
}
// written to a dead-letter table, then one message to #ops-alerts""",
      'lang': 'json',
    },
    {
      'name': 'Secrets, permissions, and least privilege',
      'body': 'An automation holds credentials for every system it touches, which makes it a target and an audit item. Store credentials in the platform’s credential store, never in a node’s parameters or a spreadsheet, and scope each one to the minimum: a token that can create fulfilment orders, not an admin key for the whole store. Rotate on a schedule and on any team change. In a shared account, use folders and per-workflow permissions so a contractor cannot read the payment credentials. Log who changed a workflow, because "the automation did it" is not an answer an auditor accepts.',
      'code': r"""# scoped token, not an admin key
scopes: write_fulfillments, read_orders
not:    admin, write_payments, read_customers

# credential lives in the platform store, referenced by name
{{ $credentials.warehouseApi }}      // never inline in the node""",
      'lang': 'text',
    },
    {
      'name': 'Observability and cost: run history and task budgets',
      'body': 'A workflow is production software, so it needs the three questions answered: did it run, did it succeed, and what did it cost. Run history gives the first two per execution; a dashboard over the history gives the rates. Cost is per task or per operation on most platforms, so the metric that matters is tasks per business event, not tasks per month. A workflow that polls every minute costs 43,200 tasks a month before it does anything useful. Review the top ten workflows by task count monthly; that list is almost always where the waste is.',
      'code': r"""metric                        target
runs_failed / runs_total       < 2%
tasks_per_business_event       <= 6
p95_run_duration               < 20s
dead_letter_age_max            < 24h   (nothing sits unclaimed)

// monthly review: top 10 workflows by task count, with the reason for each""",
      'lang': 'text',
    },
  ],
  'worked': [
    {
      'title': 'The same order fulfilled three times',
      'problem': 'A customer receives three identical shipments. The store sent the order webhook three times, because the platform retried after a slow response, and the automation created a fulfilment order on each attempt.',
      'steps': [
        {
          'text': 'Confirm the mechanism before changing anything: look at the run history and find three executions with the same order id, seconds apart, all successful.',
          'code': r"""exec 8811  order 4471  POST /fulfilments  201  10.2s  (timed out client-side)
exec 8812  order 4471  POST /fulfilments  201   0.4s  (retry)
exec 8813  order 4471  POST /fulfilments  201   0.3s  (retry)""",
          'lang': 'text',
        },
        {
          'text': 'Add the idempotency claim at the start of the workflow, keyed on the store’s event id, so a second attempt stops before the side effect.',
          'code': r"""const key = $json.id;                       // evt_8812, stable across retries
const claimed = await db.claim(key);        // INSERT ... ON CONFLICT DO NOTHING
if (!claimed) return [{ json: { skipped: 'duplicate', key } }];""",
          'lang': 'js',
        },
        {
          'text': 'Pass the same key downstream, so the warehouse also refuses a duplicate if the claim table is ever lost.',
          'code': r"""await $http.post('https://3pl.example/api/orders', body, {
  headers: { 'Idempotency-Key': key },
});""",
          'lang': 'js',
        },
        {
          'text': 'Make the failure visible: count duplicates in the dashboard, because a rising duplicate rate means an upstream retry problem worth fixing at the source.',
          'code': r"""duplicates_skipped_total   (counter, by workflow)
alert if duplicates > 20/hour for 10 minutes""",
          'lang': 'text',
        },
      ],
      'final': 'One fulfilment per order, a key that travels with the event, and a metric that shows when the source starts retrying badly.',
    },
    {
      'title': 'A workflow that costs more than the work it replaced',
      'problem': 'A 12-step workflow with a polling trigger runs every minute. The bill is 40 times the estimate, and nobody can say which step costs what.',
      'steps': [
        {
          'text': 'Count tasks per run and runs per day before optimising. A minute poll is 1,440 runs a day before any work happens.',
          'code': r"""runs/day          1,440
tasks/run         12 (one per node)
tasks/day         17,280   of which ~1,420 do real work""",
          'lang': 'text',
        },
        {
          'text': 'Replace the poll with a webhook. The source supports one; the platform defaulted to polling because it is easier to set up.',
          'code': r"""before: every 1 minute poll -> 1,440 runs
after:  webhook on new order -> ~180 runs/day""",
          'lang': 'text',
        },
        {
          'text': 'Collapse the nodes that exist only to reformat data. Four formatter nodes become one code step, which is one task instead of four.',
          'code': r"""before: 12 nodes  -> 12 tasks/run
after:  6 nodes   ->  6 tasks/run  (formatting done in one code node)""",
          'lang': 'text',
        },
        {
          'text': 'Put the cost on a dashboard and review the top ten workflows monthly, so the next regression is caught in a week rather than a quarter.',
          'code': r"""tasks_per_business_event: 72 -> 6
monthly_review: top 10 by task count, owner named per workflow""",
          'lang': 'text',
        },
      ],
      'final': 'A webhook instead of a poll, half the nodes, and a bill that tracks the business volume instead of the clock.',
    },
    {
      'title': 'An automation that fails silently for eleven days',
      'problem': 'Stock reservations stop being created. Nobody notices until customers complain, because the workflow shows a green run count: the runs succeeded, and the API returned 200 with an error body.',
      'steps': [
        {
          'text': 'Read a run payload, not the run status. The API returns 200 with {ok:false} for a validation error, and the workflow treats any 200 as success.',
          'code': r"""HTTP 200
{ "ok": false, "error": "warehouse_id missing for region APAC" }""",
          'lang': 'json',
        },
        {
          'text': 'Assert the body, not the status. A response is successful when the business field says so, and a workflow that does not check it is a workflow that reports its own failures as successes.',
          'code': r"""const res = await $http.post(url, body);
if (res.status >= 300 || res.body?.ok !== true) {
  throw new Error('reserve failed: ' + (res.body?.error ?? res.status));
}""",
          'lang': 'js',
        },
        {
          'text': 'Add a canary: a synthetic reservation once an hour through the same path, which fails loudly when the real path is broken.',
          'code': r"""cron: hourly
  POST /workflows/stock-reserve with a test SKU and a known warehouse
  assert ok === true, alert #ops if not""",
          'lang': 'text',
        },
        {
          'text': 'Fix the underlying cause too: the region was added to the store but not to the warehouse mapping, which is a configuration that should have been validated when it was created.',
          'code': r"""validation on region create: warehouse_id must resolve for every region
// the failure now happens at configuration time, in front of a person""",
          'lang': 'text',
        },
      ],
      'final': 'A workflow that fails when the business operation fails, an hourly canary, and a configuration check that prevents the cause.',
    },
    {
      'title': 'A single workflow that four teams depended on',
      'problem': 'One workflow handles order confirmation, invoice creation, review requests and a Slack digest. A change to the invoice step breaks the review emails, and nobody can test a change without risking all four.',
      'steps': [
        {
          'text': 'Split by outcome, not by system: four workflows, each with its own trigger, its own error path and its own owner.',
          'code': r"""orders/confirm-order      owner: ops
billing/create-invoice    owner: finance
reviews/request-review    owner: growth
digest/daily-slack        owner: ops""",
          'lang': 'text',
        },
        {
          'text': 'Extract the shared logic into a sub-workflow, so a change to formatting happens once and each caller still owns its own failure path.',
          'code': r"""sub: shared/normalise-order  (input: raw order, output: flat order)
called by: confirm-order, create-invoice, request-review""",
          'lang': 'text',
        },
        {
          'text': 'Give each workflow a fixture and a way to run it on demand with a recorded payload, which is the minimum that makes a change testable.',
          'code': r"""shared/fixtures/order-4471.json
run manually with the fixture before saving a change""",
          'lang': 'text',
        },
        {
          'text': 'Add the ownership line to the workflow description, because a workflow with no owner is a workflow nobody updates when the API changes.',
          'code': r"""description: creates the fulfilment order for paid orders
owner: ops@company  on-call: #ops-alerts  runbook: /docs/runbooks/orders""",
          'lang': 'text',
        },
      ],
      'final': 'Four workflows with four owners, one shared sub-workflow, and a change to any of them that can be tested in isolation.',
    },
  ],
  'mistakes': [
    {
      'title': 'Treating HTTP 200 as success',
      'wrong': r"""const res = await $http.post(url, body);
if (res.status === 200) return { ok: true };   // body may say otherwise""",
      'right': r"""const res = await $http.post(url, body);
if (res.status >= 300 || res.body?.ok !== true) throw new Error('failed: ' + res.body?.error);""",
      'why': 'Many APIs report validation failures inside a 200 response. A workflow that checks only the status code reports success for every business failure, and the green dashboard hides an outage for days.',
    },
    {
      'title': 'Retrying a request that will never succeed',
      'wrong': r"""retry: 5 attempts on any error""",
      'right': r"""retry: 3 attempts on 429, 5xx, timeout, connection error
route to human: 400, 401, 403, 404, 422""",
      'why': 'A 422 means the payload is wrong; retrying it five times produces five identical failures, five times the tasks and a delay before a human sees it. Retry only what can succeed on a second attempt.',
    },
    {
      'title': 'One workflow doing four jobs',
      'wrong': r"""workflow: everything-orders   (15 nodes, four unrelated outcomes)""",
      'right': r"""confirm-order | create-invoice | request-review | daily-digest""",
      'why': 'A single workflow means one failure path for four outcomes, one owner for four teams, and no way to test a change without risking all of them. Split by outcome and share logic through a sub-workflow.',
    },
    {
      'title': 'Credentials pasted into a node',
      'wrong': r"""headers: { Authorization: "Bearer sk_live_9f2..." }   // in the workflow JSON""",
      'right': r"""headers: { Authorization: "Bearer {{ $credentials.billingApi }}" }""",
      'why': 'A token in a node is copied into every export, every backup and every screen share, and it cannot be rotated without editing every workflow. Credentials belong in the platform store, scoped to the minimum permission.',
    },
    {
      'title': 'Polling every minute because it is the default',
      'wrong': r"""trigger: poll every 1 minute, 12 nodes per run""",
      'right': r"""trigger: webhook on order.created, 6 nodes per run""",
      'why': 'A minute poll is 43,200 runs a month before it finds anything, and each run costs tasks. The default exists because it is easy to configure, not because it is cheap.',
    },
  ],
  'interview': [
    {
      'q': 'When would you build an automation on a platform rather than in code?',
      'a': 'When the work is a sequence of API calls between tools I do not control, the logic changes often, and the people who own the process want to see and change it. A platform gives visibility, credentials management, retries and run history for very little setup. I would write code when the logic is complex, the volume is high enough that task pricing hurts, or the process needs tests and version control like any other service.',
    },
    {
      'q': 'What is the difference between a webhook and polling, and which do you prefer?',
      'a': 'A webhook is pushed by the source when something happens: fast and cheap, but delivered at least once, possibly out of order, and sometimes not at all. Polling asks the source on a schedule with a cursor: slower and it costs a task per poll, but you control the rate and the recovery. I prefer webhooks for latency and cost, and I design for duplicate delivery regardless.',
    },
    {
      'q': 'How do you make an automation safe to run twice?',
      'a': 'An idempotency key taken from the source event, claimed in a store before the side effect, with the claim inserted only once. If the claim fails, the run stops and records a duplicate. The same key travels to the downstream API so it can refuse a duplicate too. Then I test it by replaying the same payload three times and asserting one side effect.',
    },
    {
      'q': 'A workflow shows green runs but the data is not arriving. How do you investigate?',
      'a': 'I read a run payload rather than the run status, because most of these are 200 responses carrying a business error. Then I check the filter conditions, which is the other common cause: a filter that stopped matching after an upstream field changed. If both look right, I compare the last good run with the current one, which usually shows the payload shape that changed.',
    },
    {
      'q': 'How do you decide which errors to retry?',
      'a': 'Retry the ones that can succeed later: timeouts, connection resets, 429 with a backoff, 5xx. Do not retry the ones that describe a wrong request: 400, 401, 403, 404, 422. Those go straight to a human with the payload attached. The retry policy is part of the design, not a setting to leave at the default.',
    },
    {
      'q': 'How do you control cost on a task-priced platform?',
      'a': 'Measure tasks per business event rather than tasks per month, because the monthly number follows volume. Then attack the three usual sources: polling where a webhook exists, node count where several nodes only reformat data, and loops that make one call per item instead of batching. I review the top ten workflows by task count every month, and every workflow has a named owner.',
    },
    {
      'q': 'What does an error path need to contain to be useful?',
      'a': 'The payload that failed, the node and the status code, the attempt count, and a destination a human watches. The payload is the important part, because it is what makes a replay possible after the fix. An alert without the payload tells you something broke and gives you no way to repair it.',
    },
    {
      'q': 'How would you test an automation before it goes live?',
      'a': 'Record a real payload, keep it as a fixture, and run the workflow against a staging endpoint with that fixture. Assert the side effect and the payload the destination received. Then test the failure cases deliberately: a duplicate delivery, a 500, a 422, and a missing field. A workflow with no fixture cannot be tested, which is why I record the payload on the first live run.',
    },
    {
      'q': 'How do you handle credentials across a team of ten people?',
      'a': 'Credentials live in the platform store, scoped per integration to the minimum permission, and workflows reference them by name. Access is granted per folder or per workflow, so a contractor working on the review emails cannot read the payment token. Rotation is scheduled and happens on any team change, and the workflow description names the owner so rotation has an audience.',
    },
    {
      'q': 'When is an automation the wrong answer?',
      'a': 'When the process is not stable, because automating a process that changes monthly moves the maintenance cost without removing it. When the volume is tiny, because the monitoring costs more than the manual work. And when the decision needs judgement that nobody can write down, because then the automation either fails silently or routes everything to a human while claiming to save time.',
    },
  ],
  'practice': [
    {
      'task': 'Build a webhook receiver that is idempotent: it accepts an event, claims the id, performs one side effect, and refuses a replay.',
      'good': 'A replayed payload produces exactly one side effect, the duplicate is counted, and the claim is made before the side effect rather than after.',
    },
    {
      'task': 'Take an existing workflow and add the three levels of error handling: a step-level path, a dead-letter store with the payload, and one alert with a threshold.',
      'good': 'A failure can be replayed from the dead-letter store, the alert fires once per threshold crossing rather than per failure, and the payload includes the node and status.',
    },
    {
      'task': 'Measure the cost of one automation: tasks per run, runs per day, tasks per business event, and one change that reduces it.',
      'good': 'The numbers come from the platform’s own history, the change is specific (a webhook for a poll, batching a loop, collapsing formatter nodes), and the new figure is measured rather than estimated.',
    },
  ],
  'next': [
    ['n8n documentation', 'https://docs.n8n.io/'],
    ['Zapier help: webhooks and polling', 'https://help.zapier.com/hc/en-us/articles/8496293271053'],
    ['Make documentation', 'https://www.make.com/en/help'],
    ['Stripe: idempotent requests', 'https://docs.stripe.com/api/idempotent_requests'],
  ],
}

COMPANY = [
  {
    'title': 'A D2C brand wiring store, warehouse and WhatsApp',
    'context': 'A direct-to-consumer skincare brand runs a Shopify store, a third-party warehouse, a WhatsApp support desk and a finance sheet. Two operations staff copy data between them. Volume is 300 orders a day with a spike to 2,000 on launch days. The automation layer is n8n, self-hosted, with about 30 workflows, and it is the only thing standing between a launch and a queue of unfulfilled orders.',
    'flow': [
      {
        'step': 'The store pushes a webhook on order creation. The receiver claims the event id before anything else, so a retried delivery on a slow response cannot create two fulfilment orders.',
        'code': r"""INSERT INTO processed (event_id, at) VALUES ($1, now())
ON CONFLICT (event_id) DO NOTHING RETURNING event_id;
-- no row: stop, count a duplicate, exit""",
        'lang': 'sql',
      },
      {
        'step': 'A filter drops unpaid and test orders, and a small code node flattens the payload into the shape the warehouse expects: line items, address fields, and a stable order reference.',
        'code': r"""if ($json.financial_status !== 'paid' || $json.test) return [];
return [{ json: {
  ref: $json.name, total: Number($json.total_price),
  city: $json.shipping_address?.city ?? 'UNKNOWN',
  lines: $json.line_items.map(l => ({ sku: l.sku, qty: l.quantity })),
}}];""",
        'lang': 'js',
      },
      {
        'step': 'The warehouse call is idempotent by order reference, retries on 429 and 5xx only, and writes the response to a dead-letter table on any other error.',
        'code': r"""POST https://3pl.example/api/orders
Idempotency-Key: {{ $json.ref }}
retry: 3x on 429, 5xx, timeout
on 4xx: dead_letter(node='warehouse', payload, status)""",
        'lang': 'text',
      },
      {
        'step': 'The ops channel gets one message per order with the reference and the warehouse status, and the finance sheet gets a row only when the fulfilment is confirmed, not when the order arrives.',
        'code': r"""#ops-orders: "4471 confirmed · 3 items · BLR"
sheet: append on fulfilment.confirmed (not on order.created)""",
        'lang': 'text',
      },
      {
        'step': 'A launch-day guard: the workflow checks a feature flag for bulk mode, which raises the loop cap and switches the ops message to a digest, because 2,000 messages in an hour is its own outage.',
        'code': r"""if (flags.bulkMode) { cap = 500; digest = true; } else { cap = 100; digest = false; }""",
        'lang': 'js',
      },
    ],
    'failures': [
      {
        'what': 'Three identical shipments for one order on a launch day',
        'why': 'The store retried the webhook when the receiver took longer than its timeout, and the workflow had no claim step, so each delivery created a fulfilment order.',
        'fix': 'Claim the event id before the side effect and pass the same key to the warehouse; count duplicates so an upstream retry problem is visible.',
      },
      {
        'what': 'Stock reservations missing for a week of APAC orders',
        'why': 'The warehouse API returned 200 with a business error for a missing warehouse mapping, and the workflow treated 200 as success.',
        'fix': 'Assert the response body, add an hourly canary through the same path, and validate the region-to-warehouse mapping when a region is created.',
      },
      {
        'what': 'A support agent messaged 400 customers twice',
        'why': 'A loop over line items was placed before the dedupe step, so a retry re-sent every message in the batch.',
        'fix': 'Move the claim to the top of the workflow, key the message on order reference, and cap the loop with a batch size the messaging API allows.',
      },
    ],
    'question': 'When a launch spike breaks the automation, who decides whether to pause the workflow or let a backlog build, and how does the customer find out?',
  },
  {
    'title': 'A B2B SaaS company routing leads and onboarding accounts',
    'context': 'A B2B software company runs forms, a CRM, a billing system and a shared inbox. Marketing wants every qualified lead routed to a rep within five minutes, and every closed deal to create a workspace, an invoice and a kickoff task. The automation platform is Make, run by one operations engineer, with the finance team owning the billing workflows.',
    'flow': [
      {
        'step': 'The form posts a webhook with a lead id. The workflow claims it, normalises the payload, and enriches with company data from a single API call with a two second timeout, because enrichment must never hold up routing.',
        'code': r"""const lead = $json;
const company = await $http.get(`/enrich?domain=${lead.email.split('@')[1]}`, { timeout: 2000 })
  .catch(() => ({ body: {} }));   // enrichment failure is not a routing failure""",
        'lang': 'js',
      },
      {
        'step': 'Routing is a decision table, not a chain of filters: region, company size and plan interest map to a rep, with an explicit otherwise row to the shared queue.',
        'code': r"""APAC  + enterprise -> rep A
APAC  + smb        -> queue APAC
EMEA  + any        -> rep B
otherwise          -> queue inbound   (never a rejection)""",
        'lang': 'text',
      },
      {
        'step': 'The CRM create is idempotent on the lead id, and a failed CRM write goes to a dead-letter queue with the payload, because a lost lead is revenue and a duplicate is a rep calling twice.',
        'code': r"""POST /crm/leads  Idempotency-Key: {{ lead.id }}
on 5xx: retry 3x with backoff, then dead_letter('crm', payload)""",
        'lang': 'text',
      },
      {
        'step': 'Deal closed triggers a sub-workflow that creates the workspace, raises the invoice and posts the kickoff task. The finance team owns the invoice branch and can change it without touching routing.',
        'code': r"""sub: onboarding/create-workspace   owner: ops
sub: onboarding/raise-invoice      owner: finance
sub: onboarding/kickoff-task       owner: cs""",
        'lang': 'text',
      },
      {
        'step': 'One dashboard for the whole chain: leads in, routed, failed, dead letters older than a day, and tasks per lead. The weekly review reads the dead letters first.',
        'code': r"""leads_in 412 | routed 407 | dead_letter 5 | oldest 6h | tasks/lead 4.1""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A lead routed to a rep who had left the company',
        'why': 'The routing table held rep ids, and the id stayed valid after the person left, so the lead sat in a queue nobody opened.',
        'fix': 'Route to a queue and let the CRM assign by territory, or validate the rep id against the CRM on a schedule and fail the routing when it is inactive.',
      },
      {
        'what': 'The enrichment API slowed every routing run to eight seconds',
        'why': 'The enrichment call had no timeout, so a slow vendor held the workflow open and the five-minute routing promise became twenty.',
        'fix': 'A two second timeout with a fallback payload, and routing that never depends on enrichment succeeding.',
      },
      {
        'what': 'Invoices raised twice for one deal',
        'why': 'The deal-closed webhook was delivered twice, and the invoice sub-workflow had no key of its own because the parent workflow had already claimed the event.',
        'fix': 'Each sub-workflow claims its own key derived from the deal id and the action, so a replayed parent cannot duplicate an invoice.',
      },
    ],
    'question': 'Who owns the routing table when a rep leaves: the operations engineer who built it, or the sales manager who knows the territory?',
  },
]

PROJECTS = [
  {
    'title': 'An idempotent webhook receiver with a dead-letter store',
    'brief': 'Build a small service that accepts webhooks, claims event ids, performs one side effect, and keeps every failure with its payload so it can be replayed.',
    'time': 'One evening',
    'stack': 'Node 20, Express, SQLite or Postgres, one HTTP client',
    'steps': [
      {
        'text': 'Create the claim table with a unique key on the event id, and make the claim the first statement in the handler.',
        'code': r"""CREATE TABLE processed (event_id text primary key, at timestamptz default now());
CREATE TABLE dead_letter (id serial, event_id text, node text, status int, payload jsonb, at timestamptz default now());""",
        'lang': 'sql',
      },
      {
        'text': 'Claim, act, record: three steps, in that order, with the side effect idempotent by the same key.',
        'code': r"""const claimed = await db.query(
  'INSERT INTO processed (event_id) VALUES ($1) ON CONFLICT DO NOTHING RETURNING event_id', [id]);
if (claimed.rowCount === 0) return res.json({ skipped: 'duplicate' });
try { await sideEffect(payload, id); }
catch (e) { await deadLetter(id, 'side-effect', e.status, payload); }""",
        'lang': 'js',
      },
      {
        'text': 'Classify errors: retry the ones that can succeed later, dead-letter the ones that describe a wrong request.',
        'code': r"""const retryable = (s) => s === 429 || s >= 500;
const permanent = (s) => s === 400 || s === 401 || s === 403 || s === 404 || s === 422;""",
        'lang': 'js',
      },
      {
        'text': 'Write a replay command that reads a dead letter and re-runs the side effect with the same key, and test it by forcing a failure.',
        'code': r"""node replay.js --id 12
# claims the key again, performs the side effect, marks the dead letter resolved""",
        'lang': 'bash',
      },
    ],
    'done': [
      'A replayed payload produces exactly one side effect',
      'Every failure lands in the dead-letter table with the payload and the status',
      'Retryable and permanent errors are handled differently',
      'A replay command recovers a failed event without asking the customer to act',
    ],
    'learn': 'Idempotency keys, the claim-before-effect ordering, error classification, and building recovery into the design.',
  },
  {
    'title': 'An order-to-warehouse automation with real error paths',
    'brief': 'Build the full path from an order webhook to a warehouse API, with a filter, a mapping step, retries, a dead-letter store and one alert.',
    'time': 'One weekend',
    'stack': 'n8n or a small Node service, a mock warehouse API, a webhook sender for testing',
    'steps': [
      {
        'text': 'Build the mock warehouse first, with endpoints that return 201, 422 and 503 on demand, so the error paths can be tested rather than imagined.',
        'code': r"""POST /api/orders     201 created
POST /api/orders     422 invalid address (when city missing)
POST /api/orders     503 on the third call with a given sku""",
        'lang': 'text',
      },
      {
        'text': 'Map the payload explicitly with defaults, so a missing city routes to a human instead of failing the run.',
        'code': r"""city: $json.shipping_address?.city ?? 'UNKNOWN'
if (city === 'UNKNOWN') route('address-review', payload);""",
        'lang': 'js',
      },
      {
        'text': 'Retry 429 and 5xx with backoff, dead-letter 422 with the payload, and alert once per threshold crossing.',
        'code': r"""retry: 3, backoff 2s/8s/30s, on [429, 500, 502, 503, 504]
dead_letter: on [400, 422]
alert: > 5 dead letters in 15 minutes -> #ops-alerts""",
        'lang': 'text',
      },
      {
        'text': 'Send the same webhook three times and prove one order; then send a bad payload and prove the dead letter has everything needed to replay.',
        'code': r"""for i in 1 2 3; do curl -s -X POST localhost:3000/webhooks/orders -d @order.json; done
# expect: 1 fulfilment, 2 skipped duplicates""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Three deliveries of one event create exactly one order',
      'A 422 lands in the dead letter with the payload and does not retry',
      'A 503 retries with backoff and succeeds on the retry',
      'The alert fires once per threshold, not once per failure',
    ],
    'learn': 'The three levels of error handling, retry classification, and testing failure paths against a mock that can actually fail.',
  },
  {
    'title': 'A cost and run-history dashboard for an automation account',
    'brief': 'Turn the platform’s execution history into a dashboard that answers: did it run, did it succeed, and what did it cost per business event.',
    'time': 'A few hours',
    'stack': 'The platform’s API, a SQLite table, a small HTML page',
    'steps': [
      {
        'text': 'Pull executions on a schedule and store one row per run: workflow, status, duration, node count, started at.',
        'code': r"""GET /api/v1/executions?limit=250&includeData=false
-> { id, workflowId, status, startedAt, stoppedAt, nodesRun }""",
        'lang': 'text',
      },
      {
        'text': 'Compute the four metrics that matter, per workflow, over the last seven days.',
        'code': r"""failure_rate      = failed / total
tasks_per_run     = sum(nodesRun) / runs
p95_duration      = percentile(duration, 0.95)
tasks_per_event   = tasks_per_run / business_events (manual input per workflow)""",
        'lang': 'sql',
      },
      {
        'text': 'Render the top ten workflows by task count with their owners, because the list is the review agenda.',
        'code': r"""workflow            owner     runs   tasks   fail%
orders/confirm      ops       1,204  6,020   0.4
billing/invoice     finance     388  3,104   1.1""",
        'lang': 'text',
      },
      {
        'text': 'Add one alert for the metric that matters most: dead letters older than a day, which is the signal that nobody is watching.',
        'code': r"""alert: max(age(dead_letter)) > 24h -> page the owner""",
        'lang': 'text',
      },
    ],
    'done': [
      'The dashboard answers the three questions per workflow',
      'Tasks per business event is visible, not just tasks per month',
      'The top ten by task count is the monthly review agenda',
      'An alert fires when a dead letter is older than a day',
    ],
    'learn': 'Turning platform history into a decision, the metrics that expose waste, and the one alert that keeps a shared account honest.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'practical', 'practical', 'debugging', 'practical',
  'debugging', 'system design', 'practical', 'system design', 'system design',
]

DIAGRAMS = {
  'concept': {
    'Webhooks and polling: how triggers really fire': {
      'svg': chain([
        {'t': 'Source event', 's': 'an order is created', 'f': 'an event the source never emits'},
        {'t': 'Delivery', 's': 'webhook POST, or your poll with a cursor', 'f': 'at-least-once: the same event twice'},
        {'t': 'Your receiver', 's': 'accepts fast, queues the work', 'f': 'slow handler triggers source retries'},
        {'t': 'Claim', 's': 'event id stored once', 'f': 'claim after the side effect duplicates it'},
        {'t': 'Side effect', 's': 'one order, one message, one row', 'f': 'non-idempotent API call on a retry'},
        {'t': 'Record', 's': 'run history, duplicate count', 'f': 'silent skips nobody can see'},
      ]),
      'caption': 'A trigger is a delivery mechanism with failure modes, not a reliable notification.',
      'steps': steps(
        ('Source event', 'Something happens in a system you do not control.',
         'A payload describing the event, with an id.',
         'Polling for something the source does not expose as a change (an edit, a deletion) silently misses it.'),
        ('Delivery', 'Carries the event to you.',
         'An HTTP request, or a page of results from a cursor.',
         'Delivery is at-least-once. Order is not guaranteed, and a slow response invites a retry.'),
        ('Your receiver', 'Accepts the event and returns quickly.',
         'A 200 within the source’s timeout, and the work queued.',
         'A handler that does the work inline takes longer than the timeout, so the source retries and the work starts twice.'),
        ('Claim', 'Records that this event is being handled.',
         'A unique row keyed on the event id.',
         'Claiming after the side effect gives no protection at all: both attempts have already acted.'),
        ('Side effect', 'Changes the world: an order, a message, a payment.',
         'One change per event, whatever the number of attempts.',
         'A non-idempotent downstream call turns a harmless retry into a duplicate shipment.'),
        ('Record', 'Makes the behaviour visible.',
         'Run history, duplicate count, dead letters.',
         'Skipped duplicates that nobody counts hide an upstream retry problem that will get worse.'),
      ),
    },
    'Idempotency, retries, and duplicate prevention': {
      'svg': chain([
        {'t': 'Event arrives', 's': 'with a stable id', 'f': 'no stable id: derive one from content, carefully'},
        {'t': 'Claim', 's': 'insert once, on conflict do nothing', 'f': 'a claim that is not atomic under concurrency'},
        {'t': 'Decide', 's': 'new, duplicate, or retry', 'f': 'a duplicate treated as a new event'},
        {'t': 'Side effect', 's': 'same key sent downstream', 'f': 'downstream cannot refuse a duplicate'},
        {'t': 'Outcome', 's': 'done, retryable, permanent', 'f': 'everything retried, or nothing retried'},
        {'t': 'Visibility', 's': 'counts per outcome', 'f': 'no counter, no idea how often it happens'},
      ]),
      'caption': 'The claim before the effect, and the four outcomes every automation has to name.',
      'steps': steps(
        ('Event arrives', 'Brings an identifier that survives retries.',
         'An event id, or a deterministic key from the content.',
         'A random id generated on arrival makes every retry look like a new event.'),
        ('Claim', 'Makes exactly one attempt the owner of the event.',
         'A row inserted once, or nothing on conflict.',
         'A read-then-write claim races under concurrency and lets two attempts through.'),
        ('Decide', 'Classifies this attempt.',
         'Proceed, skip as duplicate, or retry later.',
         'Treating a duplicate as new is the whole bug this page is about.'),
        ('Side effect', 'Changes the world once.',
         'One order, one message, one charge.',
         'If the downstream API cannot refuse a duplicate, the claim is the only protection and it must be durable.'),
        ('Outcome', 'Routes the result.',
         'Success, retry with backoff, or dead letter for a human.',
         'Retrying a 422 produces five identical failures and a delayed human; not retrying a 503 loses the event.'),
        ('Visibility', 'Counts each outcome.',
         'Duplicates, retries, dead letters, per workflow.',
         'Without counters, the duplicate rate is invisible until a customer complains.'),
      ),
    },
    'Error handling: paths, dead letters, and alerts': {
      'svg': chain([
        {'t': 'Node fails', 's': 'timeout, 5xx, 422, missing field', 'f': 'a 200 with a business error is not seen as failure'},
        {'t': 'Classify', 's': 'retryable or permanent', 'f': 'one policy for both kinds of error'},
        {'t': 'Step path', 's': 'route to a handler node', 'f': 'no path, so the run just stops'},
        {'t': 'Dead letter', 's': 'payload, node, status, attempt', 'f': 'an alert with no payload cannot be replayed'},
        {'t': 'Alert', 's': 'threshold, one owner', 'f': 'one alert per failure trains people to ignore it'},
        {'t': 'Replay', 's': 're-run after the fix', 'f': 'no replay means asking the customer to redo it'},
      ]),
      'caption': 'Failure handling is a path, not a setting. The payload is the part that makes recovery possible.',
      'steps': steps(
        ('Node fails', 'Produces an error the workflow can see.',
         'An exception, a status code, or a body that says the operation failed.',
         'An API that returns 200 with {ok:false} produces no error at all unless the body is asserted.'),
        ('Classify', 'Decides whether a second attempt can help.',
         'Retryable, permanent, or unknown.',
         'A single retry policy for every error either storms a broken endpoint or drops recoverable events.'),
        ('Step path', 'Catches the failure at the node that caused it.',
         'Control passes to a handler with the context intact.',
         'Without a path, the run stops and every later node is skipped, including the notification.'),
        ('Dead letter', 'Stores what failed so it can be repaired.',
         'Payload, node name, status, attempt count, timestamp.',
         'An alert without the payload tells a human that something broke and gives them nothing to fix.'),
        ('Alert', 'Tells the right person, once.',
         'One message per threshold crossing, to an owner.',
         'An alert per failure is noise, and noise is why real outages go unnoticed for a day.'),
        ('Replay', 'Recovers the event after the fix.',
         'The same side effect, with the same idempotency key.',
         'Without replay, the only recovery is manual, and the manual recovery is the process you replaced.'),
      ),
    },
  },
}

VIDEOS = {
  'Triggers, actions, and the shape of an automation': {
    'id': 'lD8Llq2heis', 'title': 'Learn Zapier in 7 minutes: Business & Personal Automation Tutorial',
    'channel': 'ItsKeaton', 'length': '7:04', 'views': '214,707',
    'why': 'A fast, concrete build of a trigger and a few actions, which is the right first hour with any automation platform.',
  },
  'Webhooks and polling: how triggers really fire': {
    'id': 'x_jjhcDrISk', 'title': 'Top 3 Things You Should Know About Webhooks!',
    'channel': 'ByteByteGo', 'length': '3:55', 'views': '185,631',
    'why': 'Explains delivery, retries and idempotency in four minutes, which is the failure model this page builds on.',
  },
  'Data mapping, expressions, and payload shape': {
    'id': 'KmCvIWxsY2s', 'title': 'Make.com Data Mapping Explained – Variables, Data Types & Automation Logic',
    'channel': 'Succeed With TheCapGuy', 'length': '15:40', 'views': '264',
    'why': 'Goes through mapping with types and defaults, the part of automation that breaks most often in production.',
  },
  'Idempotency, retries, and duplicate prevention': {
    'id': 'IQn-k3XJxck', 'title': 'Why Retrying a Payment Can Charge You Twice | Idempotency Explained',
    'channel': 'ScaleDojo', 'length': '10:06', 'views': '99',
    'why': 'The clearest short explanation of idempotency keys with a payment example, which is where the stakes are highest.',
  },
  'Branching, loops, and sub workflows': {
    'id': 'xr05Ie_Hkyg', 'title': 'n8n Advanced Course (4/8) - Subworkflows',
    'channel': 'n8n', 'length': '7:34', 'views': '59,135',
    'why': 'Shows how to break a large workflow into callable pieces, which is what makes an automation testable and ownable.',
  },
  'Error handling: paths, dead letters, and alerts': {
    'id': 'XEUVl3bbMhI', 'title': 'n8n Beginner Course (7/9) - Error handling',
    'channel': 'n8n', 'length': '15:23', 'views': '110,729',
    'why': 'Walks error workflows and per-node error paths in the tool, which is exactly the three-level model here.',
  },
  'Secrets, permissions, and least privilege': {
    'id': 'tNvpP-M3i4A', 'title': 'Service Accounts, API Keys and Machine Identities, Explained in Plain English',
    'channel': 'Identity in Plain English', 'length': '9:53', 'views': '1,804',
    'why': 'Explains what an automation’s credential actually is and why scoping it matters, without assuming a security background.',
  },
  'Observability and cost: run history and task budgets': {
    'id': 'xOi8K_-GLRM', 'title': 'n8n Now Speaks OpenTelemetry: Production Tracing for Workflows',
    'channel': 'n8n', 'length': '4:04', 'views': '4,792',
    'why': 'Shows workflow runs traced like any production service, which is the step beyond a run-history list.',
  },
}
