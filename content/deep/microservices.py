# -*- coding: utf-8 -*-
"""Deep page: Microservices."""

from diagrams import chain, steps

PAGE = {
 "title": "Microservices",
 "standfirst": "Microservices is an organisational idea wearing an architecture costume. You split a system into services that deploy independently, and you pay for it in network calls, data consistency and operations. The trade is worth it at a certain size and ruinous below it.",
 "what": {
  "plain": "A microservice is a small application with its own deployment, its own data store and a clear responsibility, which other services reach over the network. Instead of one process with many modules, you run many processes that talk over HTTP, gRPC or a message broker. Each can be written in a different language, scaled separately and deployed without touching the others. In exchange, every call can fail or be slow, no single transaction spans two services, and you now operate a fleet of processes with versioning, discovery, monitoring and deployment pipelines for each. Most teams meet the definition long before they meet the costs, which is why the split so often arrives as a surprise: the first quarter feels like clean interfaces and the second feels like pager duty.",
  "picture": "A checkout request that used to be one function call is now six network calls. Under load one of them slows down, the caller retries, the retries multiply, and a service that was merely slow becomes the reason the whole site is down. Nobody designed that outcome; each retry looked reasonable on its own, and the system had no budget, no breaker and no timeout to stop the multiplication.",
  "aside": "The honest version: microservices solve a people problem, many teams shipping without stepping on each other. If you have one team, a modular monolith is almost always the better engineering choice. If you have many teams and a release queue that is longer than a sprint, services are worth the cost. If you have one team and a clear domain, they are an expensive way to feel modern.",
 },
 "why": {
  "problem": "A large system with one deployment has one queue. Every team waits for the same release, a change in one area risks everything else, and scaling means scaling the whole thing even when only one part is hot. Services break that coupling: each team owns a deployable, a data store and an on call rotation, and the blast radius of a bad change is one service. The queue is the symptom and the real cost is risk: every change, however small, rides in the same release as everyone else's changes, so the blast radius of a typo is the whole product.",
  "before": "Before services, the answer was a monolith with modules and a shared database, which works well until the team count passes the point where everyone needs to coordinate every release. The service split is a response to that coordination cost, which is why the pattern spread from organisations with hundreds of engineers and then got copied by teams of five. It works, and it keeps working until the coordination overhead of every release exceeds the overhead of the network, which is later than advocates claim and earlier than sceptics admit.",
  "aside": "The failure mode to name: a distributed monolith. All the network complexity of services, none of the independence, because everything still deploys together and shares a database. It is the most common outcome of an unplanned split, and the cheapest way to spot it is to ask how many services one release window contains.",
 },
 "concepts": [
  {"name": "What a service is, and the four costs you take on",
   "body": "A service is a deployable unit with a boundary: it owns its data, exposes an interface and can be replaced without its callers knowing. That is the definition worth holding on to, because it is about independence rather than size. Four costs come with it. The network replaces function calls, so every interaction can be slow, fail, or succeed without the caller learning that it did. Data stops being transactional across boundaries, so consistency becomes a design problem rather than a database feature. Operations multiply: more deployments, more logs, more dashboards, more on call. And versioning becomes continuous, because two services that talk to each other are almost never on the same version. A team that adopts services without budgeting for those four is adopting the parts they can see and discovering the parts they cannot. Practical test: if you cannot name what breaks when this service is down, you have not yet decided what it is for.",
   "code": r"""# the boundary in practice: a service owns its data and its schema
orders-service/
  api/            # the contract it publishes
  migrations/     # its own database schema
  src/            # its own code and deploy pipeline

# what the caller sees: an interface, not a table
GET  /orders/{id}
POST /orders
GET  /orders?customer_id=...

# what the caller must never see
# the orders database, its tables, or its migrations
# a join across two services' tables

# the four costs, written down before you split
# network failure, no cross service transaction, more operations, versioning""",
   "lang": "bash"},
  {"name": "Where to draw the boundary",
   "body": "The boundary should follow a business capability and a change cadence, not a technical layer. Orders, payments, inventory and notifications are capabilities; controllers, services and repositories are layers, and splitting by layer produces services that must change together for every feature, which is the distributed monolith. Two tests are worth applying to a candidate boundary. The data test: can this service own its tables outright, with nobody else reading them? If two services need the same table, the boundary is in the wrong place. The change test: do the things inside the boundary change together and for the same reasons, and does the interface change rarely? A boundary that needs a coordinated release every sprint is not a boundary. Write the interface down before the code, because the interface is the only part other teams are allowed to depend on, and it is the part that costs money to change later.",
   "code": r"""# good boundaries: capability, owned data, slow changing interface
orders        owns orders, order_lines
payments      owns payments, refunds
inventory     owns stock_levels, reservations
notifications owns templates, delivery_log

# bad boundaries: layers, shared data, chatty interfaces
order-controller-service   -> must change with every feature
database-service           -> a distributed database, not a service
utils-service              -> everything depends on it, so it deploys with everything

# the test before splitting
# 1. can it own its tables with no outside readers?
# 2. does its interface change less often than its internals?""",
   "lang": "bash"},
  {"name": "Communication: synchronous, asynchronous, and what a contract means",
   "body": "There are two shapes of call. Synchronous, over HTTP or gRPC, is easy to reason about: the caller waits and gets an answer or an error, which means the caller's availability now includes the callee's. Asynchronous, over a broker, decouples the two in time: the publisher writes a message and moves on, and the consumer processes it when it can, which means the system can absorb a spike and also means a failure arrives later and out of order. The choice is per interaction, not per system. Reads that a user is waiting for are usually synchronous; side effects that can happen after the response, an email, a stock update, an analytics event, are usually events. Either way the contract is the interface: the fields, their types, which are required, and what a client may rely on. Writing it down and versioning it is what makes independent deploys possible. A contract that lives only in a client library is not a contract, it is a shared release, and the first consumer on a different language will prove it.",
   "code": r"""# synchronous: the caller waits, and inherits the callee's availability
resp = requests.get(f'{ORDERS_URL}/orders/{oid}', timeout=2.0)
resp.raise_for_status()
order = resp.json()

# asynchronous: publish and move on
broker.publish('order.created', {
    'order_id': order['id'],
    'customer_id': order['customer_id'],
    'total': order['total'],
    'occurred_at': order['created_at'],
})

# the contract, versioned with the service that owns it
# OrderCreated v1: order_id, customer_id, total, occurred_at
# adding a field is compatible; renaming or removing one is not""",
   "lang": "py"},
  {"name": "Data: one owner per table, and consistency you design",
   "body": "The hardest part of services is data, because the database was doing something you now have to do yourself. Each service owns its tables and nobody else reads them, which means a report that used to be a join is now a call or a copy. Cross service consistency becomes a saga: a sequence of local transactions with compensating actions, where a failure halfway means undoing what was done rather than rolling back. The dual write problem is the other trap: writing to your database and publishing an event are two operations that can fail independently, so a crash between them leaves the two out of step. The outbox pattern fixes it by writing the event into the same transaction as the data and having a separate process publish from that table, which makes the write and the intent atomic. Everything the consumer does with an event has to be safe to do twice, because at least once delivery is the only promise a broker can honestly make.",
   "code": r"""# dual write: the two can disagree
db.execute('INSERT INTO orders ...')
broker.publish('order.created', {...})     # crash here: order exists, event lost

# outbox: one transaction, then publish from the table
with db.transaction():
    db.execute('INSERT INTO orders ...')
    db.execute('INSERT INTO outbox (topic, payload) VALUES (%s, %s)',
               ('order.created', json.dumps(payload)))

# a separate publisher drains the outbox and marks rows sent
for row in db.query('SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT 100'):
    broker.publish(row.topic, row.payload)
    db.execute('UPDATE outbox SET sent_at = now() WHERE id = %s', (row.id,))""",
   "lang": "py"},

  {"name": "Deployment, discovery and the gateway",
   "body": "Each service is built into an image and deployed on its own schedule, which is the whole point and also the whole burden. In a cluster, services find each other by name through the platform's DNS or a registry rather than by hard coded addresses, and a gateway or ingress sits at the edge to route external traffic, terminate TLS and apply rate limits. Two rules keep this manageable. Nothing calls a service by an address that has to be configured by hand, because the first scaling event breaks it. And the deploy pipeline is per service, with its own tests, its own migration step and its own rollback, because a pipeline that deploys everything at once reintroduces the coupling the split was meant to remove. A shared library of common code is fine until it forces a coordinated release, at which point it has become a distributed monolith with extra steps. Configuration belongs in the platform, not in the image, so the same artifact can run in staging and production without a rebuild.",
   "code": r"""# a service in a cluster: found by name, scaled on its own
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: orders
          image: registry/orders:1.42.0
          env:
            - name: PAYMENTS_URL
              value: http://payments.default.svc.cluster.local

# the edge: one gateway, many services behind it
# /orders/*    -> orders
# /payments/*  -> payments
# rate limits, TLS and auth applied here, once

# per service pipeline: build, test, migrate, deploy, roll back
# never a single pipeline that releases four services together""",
   "lang": "yaml"},
  {"name": "Observability: logs, metrics and one trace across services",
   "body": "In a monolith a stack trace tells you what happened. Across services it does not, because the work is spread over several processes and the failure may be three calls away. Three things make a distributed system debuggable. Structured logs with a correlation id that is generated at the edge and passed through every call, so one request can be reassembled from many services. Metrics per service for the four signals that matter: request rate, error rate, duration and saturation, which is what an alert should be built on. And distributed tracing, which records the span of each call with its parent, so a slow request shows the exact hop that took the time. Without the correlation id, the other two are much harder to use, which is why it belongs in the first version of the first service rather than in a later hardening sprint. Alert on symptoms users feel, not on every metric that moves, or the on call rotation learns to ignore the pager.",
   "code": r"""# the correlation id starts at the edge and travels with every call
request_id = request.headers.get('x-request-id') or str(uuid4())

log.info('order fetched', extra={
    'request_id': request_id, 'service': 'orders', 'order_id': oid,
})

resp = requests.get(f'{PAYMENTS_URL}/payments/{pid}',
                    headers={'x-request-id': request_id}, timeout=2.0)

# the four golden signals, per service
# rate, errors, duration, saturation
# alert on symptoms the user feels, not on every counter that moves

# a trace shows the hop that took the time
# checkout 820ms -> orders 40ms -> payments 760ms -> bank 740ms""",
   "lang": "py"},
  {"name": "Failure: timeouts, retries, circuit breakers and backpressure",
   "body": "In a distributed system something is always failing, and the design question is what happens next. A timeout is the first defence: without one, a slow dependency holds your threads until you run out of them. A retry helps with a transient failure and makes things worse when the dependency is overloaded, so retries need a limit, exponential backoff with jitter, and idempotency on the receiving end, or they turn a blip into an outage. A circuit breaker stops calling a dependency that is failing, which gives it room to recover and gives your users a fast error instead of a slow one. Bulkheads isolate resources so one slow dependency cannot consume every thread. And backpressure, refusing work when you are saturated, is kinder than accepting it and timing out later. The pattern behind all of them is the same: fail fast, fail small, and never amplify. Budget the retries across the whole call chain rather than per hop, or three services each retrying three times become twenty seven attempts at the bottom.",
   "code": r"""# a timeout, a bounded retry, and idempotency on the receiving side
for attempt in range(3):
    try:
        resp = requests.post(f'{PAYMENTS_URL}/charges', json=payload,
                             headers={'Idempotency-Key': key},
                             timeout=2.0)
        resp.raise_for_status()
        break
    except (requests.Timeout, requests.HTTPError) as exc:
        if attempt == 2:
            raise
        time.sleep((2 ** attempt) * 0.1 + random.uniform(0, 0.1))

# the breaker: stop calling a dependency that is down
# closed -> open after N failures -> half open after a cooldown
breaker.call(charge, payload)

# backpressure: refuse early rather than queue forever
if queue.depth() > MAX_DEPTH:
    return Response(status=429, headers={'Retry-After': '2'})""",
   "lang": "py"},
  {"name": "The migration path, and the honest alternative",
   "body": "Nobody sensible starts with fifteen services. The path that works is to keep the monolith and extract one capability at a time, starting with the one that has the clearest boundary and the most independent change cadence. That is the strangler fig: a facade routes some traffic to the new service and the rest to the old code, and the old code shrinks as capabilities move out. The prerequisite is a modular monolith, a single deployment with strict internal boundaries and no cross module table access, because a ball of mud cannot be split cleanly. And for many teams the honest answer is to stop there: one deployment, clear modules, a shared database with schemas per module, and a rule that modules talk through interfaces. That gives most of the design benefit of services with none of the operational cost, and it can be split later if the team count demands it. Decide the split by team count and release friction, not by ambition, and revisit the decision when either changes.",
   "code": r"""# the strangler fig: route by capability, move one at a time
def handle(path, request):
    if path.startswith('/orders'):
        return proxy('http://orders', request)      # extracted
    return monolith.handle(path, request)            # everything else

# the prerequisite: a modular monolith with enforced boundaries
# modules: orders, payments, inventory, notifications
# rules: no cross module table access, interfaces only, one deployment

# the honest default for a small team
# one deployable, clear modules, schemas per module, no service mesh
# split when the coordination cost of one release exceeds the cost of the network""",
   "lang": "py"},
 ],
 "worked": [
  {"title": "The retry storm that took the platform down",
   "problem": "A payments dependency slows down for ninety seconds. The whole site goes down for eleven minutes and the payment provider reports a traffic spike far above normal.",
   "steps": [
    {"text": "Look at the request volume, not the error rate. Each caller was retrying three times, and each of those calls fanned out to more callers, so a slow dependency received a multiple of normal traffic.",
     "code": r"""# what the graph showed
# provider latency: 120ms -> 4s
# our request rate to the provider: 1x -> 9x
# our error rate: near 100 percent"""},
    {"text": "Add a timeout so slow calls fail rather than holding threads, and bound the retries with backoff and jitter so callers do not synchronise.",
     "code": r"""for attempt in range(3):
    try:
        return call(timeout=1.5)
    except Timeout:
        if attempt == 2: raise
        time.sleep((2 ** attempt) * 0.2 + random.uniform(0, 0.2))"""},
    {"text": "Add a circuit breaker so a failing dependency is not called at all for a cooldown, and make the caller degrade rather than queue.",
     "code": r"""# open after 20 failures in 10s, half open after 30s
breaker = CircuitBreaker(fail_max=20, reset_timeout=30)
if breaker.is_open:
    return queued_for_retry(payload)     # a real alternative, not an error page"""},
    {"text": "Make the receiving side idempotent, so the retries that do get through cannot charge twice.",
     "code": r"""# client sends a key per logical charge; the server ignores a repeat
headers={'Idempotency-Key': f'order-{order_id}-charge'}"""},
   ],
   "final": "Unbounded retries turned a slow dependency into an outage. Timeouts, jittered backoff, a breaker and idempotency are the four pieces, and each one is cheap before the incident and expensive after it. The order matters too: a timeout without a breaker still lets every caller hammer the dependency, and a breaker without idempotency turns retries into duplicates."},
  {"title": "The order that existed but was never paid",
  "problem": "A customer is charged but the order stays in pending, or the order is created and the charge never happens. It happens rarely, always under load, and never reproduces locally.",
   "steps": [
    {"text": "Find the two writes. The handler wrote to its own database and then published an event, and a crash or a timeout between them left the two out of step in one direction or the other.",
     "code": r"""db.execute('INSERT INTO orders ...')
broker.publish('order.created', payload)    # not atomic with the insert"""},
    {"text": "Replace the dual write with an outbox: the event is written in the same transaction as the data, so either both exist or neither does.",
     "code": r"""with db.transaction():
    db.execute('INSERT INTO orders ...')
    db.execute('INSERT INTO outbox (topic, payload) VALUES (%s, %s)',
               ('order.created', json.dumps(payload)))"""},
    {"text": "Publish from the outbox in a separate process, with at least once delivery, and make the consumer idempotent because a duplicate is now expected.",
     "code": r"""# publisher: read unsent rows, publish, mark sent
# consumer: dedupe on event_id before applying the effect
if seen(event['id']):
    return
apply(event)"""},
    {"text": "Add a reconciliation check that compares orders without a payment after a delay, so a gap is detected rather than reported by a customer.",
     "code": r"""stale = db.query('''SELECT id FROM orders
                     WHERE status = 'pending' AND created_at < now() - interval '10 minutes' ''')
alert_if(stale)"""},
   ],
   "final": "Two writes that could fail independently, with no compensation. The outbox makes the write and the intent atomic, at least once delivery plus an idempotent consumer makes duplicates safe, and reconciliation catches what is left. Note the cost: reconciliation is not a failure of the design, it is part of it, and a system without one is relying on luck it cannot measure."},
  {"title": "The split that made checkout slower",
  "problem": "A checkout page that took 200 milliseconds now takes 1.4 seconds. The code is the same logic, distributed across four services, and each one looks fast in its own dashboard.",
   "steps": [
    {"text": "Count the calls on the critical path. The page made eighteen sequential calls, several of them to the same service for related data.",
     "code": r"""# the trace
# page -> orders (1) -> order_lines (1)
#      -> inventory (5, one per line item)
#      -> pricing (5, one per line item)
#      -> shipping (6, one per option)"""},
    {"text": "Replace the per item calls with batch endpoints, which is the network version of fixing an N plus one query.",
     "code": r"""# before: one call per line item
for line in lines: inventory.get(line.sku)

# after: one call for the set
inventory.get_many([line.sku for line in lines])"""},
    {"text": "Make independent calls concurrent rather than sequential, and put a budget on the whole page rather than a timeout on each call.",
     "code": r"""results = await asyncio.gather(
    inventory.get_many(skus),
    pricing.quote(skus, customer_id),
    shipping.options(address),
)
# total budget 400ms: fail the page fast rather than slowly"""},
    {"text": "Move what does not need to be in the response off the critical path, and cache what rarely changes.",
     "code": r"""# after the response: send the confirmation, update analytics, notify the warehouse
broker.publish('checkout.completed', payload)

# cache: pricing rules per customer tier, 5 minute TTL"""},
   ],
   "final": "Eighteen sequential calls replaced by three batched ones plus a cache and an event. The lesson is that the network turns an N plus one query into a latency problem, and the fix is the same shape as the database one. The same reasoning applies to the client: a page that fires four independent calls should wait on all four at once, not one after another, because the slowest call sets the budget either way."},
  {"title": "The release that needed four services at once",
  "problem": "Adding a field to an order requires deploying orders, payments, shipping and the front end together. A deploy window is booked, one service fails to deploy, and the site is half updated for twenty minutes.",
   "steps": [
    {"text": "Look at what actually changed. The field was added to a shared library used by four services, and each service read it positionally, so all four had to move together.",
     "code": r"""# the coupling: one shared model, four deployables
# every consumer had to be on the same version at the same moment"""},
    {"text": "Decouple the change into expand and contract: add the field in a backward compatible way, let consumers adopt it, then remove the old shape in a later release.",
     "code": r"""# release 1: producers send both fields, consumers ignore the new one
{'total': 1200, 'total_cents': 120000}

# release 2: consumers read total_cents when present
# release 3: producers stop sending total"""},
    {"text": "Make the consumers tolerant: ignore unknown fields, treat new fields as optional, and never break on an added enum value.",
     "code": r"""data = json.loads(body)
total = data.get('total_cents', int(data['total'] * 100))
status = data.get('status', 'unknown')      # an unknown value must not crash"""},
    {"text": "Prove it with a compatibility test in CI: the previous version of each contract must still validate against the new producer.",
     "code": r"""# contract tests: old consumer schema against new producer output
assert validate(old_consumer_schema, new_producer_output)"""},
   ],
   "final": "A shared model forced a lockstep release. Expand and contract, tolerant consumers and contract tests turn one coordinated deploy into three independent ones, which is the entire point of the split. The general shape is worth memorising, because every contract change in a distributed system is either an expand and contract or an incident waiting for a busy release window."},
 ],
 "mistakes": [
  {"title": "Splitting by technical layer",
   "wrong": r"""order-controller-service
order-service
order-repository-service
// every feature change touches all three, released together""",
   "right": r"""orders-service      # owns orders end to end: api, logic, data
payments-service    # owns payments end to end""",
   "why": "A boundary that follows layers produces services that must change together for every feature, which is a monolith with network calls between its layers. The split has to follow a business capability and a change cadence, so that a change lives in one service and its interface stays stable."},
  {"title": "Sharing a database between services",
   "wrong": r"""# two services, one schema
SELECT o.id, p.status FROM orders o JOIN payments p ON p.order_id = o.id""",
   "right": r"""# each service owns its tables; the join becomes a call or a copy
order = orders_api.get(oid)
payment = payments_api.for_order(oid)""",
   "why": "A shared table is a shared release: any schema change breaks the other service, and neither can be deployed or scaled independently. The join that used to be free becomes a call or a projected copy, which is the cost of the boundary, and if it is unacceptable then the boundary is wrong."},
  {"title": "Retrying without a limit, backoff or idempotency",
   "wrong": r"""for _ in range(5):
    try: return call()
    except Exception: continue""",
   "right": r"""for attempt in range(3):
    try: return call(timeout=1.5, idempotency_key=key)
    except Timeout:
        time.sleep((2 ** attempt) * 0.2 + random.uniform(0, 0.2))""",
   "why": "An unbounded retry against a struggling dependency multiplies traffic and turns a slow service into an outage, and without idempotency it also duplicates the effect. Timeouts, a small retry budget with jitter, a breaker and an idempotency key are the four pieces that keep a failure local."},
  {"title": "Deploying the fleet together",
   "wrong": r"""# one pipeline, four services, one release
deploy orders payments shipping notifications""",
   "right": r"""# per service pipeline, expand and contract for the contract change
deploy orders && deploy payments   # only what changed, independently""",
   "why": "A single pipeline for several services gives you the coordination cost of a monolith and the failure modes of a distributed system. Independent deploys are the point of the split, and they only work when contracts are backward compatible and consumers tolerate change."},
  {"title": "Shipping without a correlation id or a trace",
   "wrong": r"""log.error('payment failed')      # no request id, no order id, no trace""",
   "right": r"""log.error('payment failed', extra={'request_id': rid, 'order_id': oid})""",
   "why": "Without a correlation id, one user's request is scattered across several services' logs with nothing tying it together, and an incident becomes archaeology. The id is cheap to add in the first service and expensive to retrofit across fifteen."},
 ],
 "interview": [
  {"q": "What makes something a microservice, rather than just a small app?",
   "a": "Independent deployability and data ownership: it can be deployed without coordinating with other services, and it owns its data so nobody else reads its tables. Size is a consequence rather than the definition. If two services must be released together, or share a database, they are one service with network calls inside it."},
  {"q": "How do you decide where the boundaries go?",
   "a": "By business capability and change cadence. Orders, payments, inventory and notifications are capabilities; controllers and repositories are layers, and splitting by layer produces services that change together. The tests are whether the service can own its tables outright, and whether its interface changes less often than its internals."},
  {"q": "Synchronous or asynchronous communication?",
   "a": "Per interaction. Reads a user is waiting for are synchronous, and the caller inherits the callee's availability. Side effects that can happen after the response, an email, a stock update, an analytics event, are events: the publisher moves on, and the system absorbs spikes at the cost of later, possibly out of order, processing."},
  {"q": "How do you keep data consistent across services?",
   "a": "You design it rather than relying on a transaction. A saga is a sequence of local transactions with compensating actions for the steps already done. The dual write problem is handled with an outbox: write the event in the same transaction as the data, publish from that table separately, and make consumers idempotent because delivery is at least once."},
  {"q": "What is a distributed monolith and how do you recognise one?",
   "a": "A system split into services that still has to be deployed together, or that shares a database, or that has a shared library forcing coordinated releases. You recognise it by the release process: if a change to one feature requires four deploys in one window, the split bought nothing and added the network."},
  {"q": "What happens when a dependency slows down?",
   "a": "Without protection, your threads fill with waiting calls and your service fails too, which is a cascading failure. The defences are timeouts, bounded retries with backoff and jitter, a circuit breaker to stop calling a failing dependency, bulkheads to isolate resources, and backpressure to refuse work early rather than queue it."},
  {"q": "How do you debug a request that spans six services?",
   "a": "A correlation id generated at the edge and passed through every call, structured logs that carry it, and distributed tracing that records each span with its parent. The trace shows which hop took the time and the id pulls the logs for that request out of every service. Without the id, the other two are much harder to use."},
  {"q": "How do you change a contract without a coordinated release?",
   "a": "Expand and contract: add the new field in a backward compatible way, have consumers adopt it while tolerating the old shape, then remove the old field in a later release. Consumers ignore unknown fields and treat new fields as optional, and a contract test in CI checks the previous consumer schema against the new producer output."},
  {"q": "When would you tell a team not to use microservices?",
   "a": "When one team owns the system, the domain boundaries are still moving, or there is no platform capability to run and observe a fleet. A modular monolith gives most of the design benefit with none of the operational cost, and it can be split later when the coordination cost of a single release actually exceeds the cost of the network."},
  {"q": "What is the migration path from a monolith?",
   "a": "Keep the monolith, enforce module boundaries inside it, then extract one capability at a time behind a facade that routes some traffic to the new service, which is the strangler fig. Start with the capability that has the clearest boundary and the most independent change cadence, and accept that the monolith will keep the rest for a long time."},
 ],
 "practice": [
  {"task": "Take a small monolith with three modules and write down the boundaries you would extract first, with the data each would own and the interface it would publish. Do not write code yet.",
   "good": "Each proposed service owns its tables outright, its interface is small and stable, and you can name the change that would force a coordinated release if you got it wrong."},
  {"task": "Build two services that talk over HTTP with a timeout, a bounded retry with jitter, an idempotency key and a correlation id in the logs. Break one of them on purpose and observe what the other does.",
   "good": "The caller fails fast rather than hanging, a duplicate request does not duplicate the effect, and one grep on the correlation id pulls the whole request out of both services' logs."},
  {"task": "Implement the outbox pattern for one event: write the row in the same transaction as the data, publish from a separate loop, and make the consumer deduplicate on the event id.",
   "good": "Killing the process between the write and the publish loses nothing, a duplicate delivery changes nothing, and a reconciliation query finds any order that never got its event."},
 ],
 "next": [
  ["RAML", "raml"],
  ["API design", "api-design"],
  ["GraphQL", "graphql"],
 ],
}

COMPANY = [
 {"title": "A retail platform splitting its checkout",
  "context": "A retailer with one Rails application and forty engineers wants checkout to ship independently, because every checkout change currently waits for a weekly release of everything else.",
  "flow": [
   "Checkout is extracted behind a facade while the rest of the monolith stays",
   "The new service owns orders and order lines, and publishes order events",
   "Payments stay in the monolith until the boundary proves stable",
   "The facade routes checkout traffic to the new service and everything else to the monolith"],
  "failures": [
   {"what": "Checkout latency doubled after the extraction.",
    "why": "The new service made one call per line item to inventory and one per option to shipping, all sequential.",
    "fix": "Added batch endpoints, ran the independent calls concurrently, and put a budget on the whole page rather than a timeout on each call."},
   {"what": "Some orders were created without a corresponding payment record.",
    "why": "The service wrote the order and then published an event, and a crash between the two lost the event with no compensation.",
    "fix": "Moved to an outbox written in the same transaction, published from a separate loop, and added a reconciliation query for orders without a payment after ten minutes."},
   {"what": "A single release window was still needed for checkout and the monolith.",
    "why": "Both read the same orders table, so a schema change in one broke the other.",
    "fix": "Gave the service its own schema and replaced the shared reads with a published API and a projected copy, which removed the coordinated deploy."},
  ],
  "question": "What is still shared between the service and the monolith, and what would it take to remove it?"},
 {"title": "A fintech's payments platform",
  "context": "A payments company runs about twenty services on Kubernetes, with a team per capability, and processes a few thousand transactions a second at peak.",
  "flow": [
   "An API gateway terminates TLS, authenticates and routes to the owning service",
   "Services publish domain events through a broker and consume them asynchronously",
   "Each service owns its database and applies its own migrations during deploy",
   "Dashboards and traces are per service, with one correlation id across the request"],
  "failures": [
   {"what": "A provider slowdown caused a platform wide outage within two minutes.",
    "why": "Every caller retried three times with no backoff, so the provider received nine times normal traffic and every thread pool filled.",
    "fix": "Added timeouts, jittered backoff, a circuit breaker per provider, and bulkheads so one provider could not consume the whole thread pool."},
   {"what": "Two services disagreed about a transaction's status for several hours.",
    "why": "One wrote to its database and published an event separately, and a timeout between the two left the event unpublished.",
    "fix": "Outbox pattern on the producer, idempotent consumer keyed on the event id, and a reconciliation job that compared status across services hourly."},
   {"what": "Incident response took hours because nobody could assemble one request's history.",
    "why": "Logs had no correlation id and tracing covered only three of the twenty services.",
    "fix": "Generated the id at the gateway, propagated it in every client, and required tracing instrumentation as part of the service template so new services could not ship without it."},
  ],
  "question": "Which of these services could be deleted tomorrow, and which would take the platform with them?"},
]

PROJECTS = [
 {"title": "Two services with a guarded call",
  "brief": "Two small services over HTTP with a timeout, bounded retries with jitter, an idempotency key and a correlation id, then break one and watch the other.",
  "time": "",
  "stack": "HTTP clients, timeouts, retries, idempotency, logging",
  "steps": ["Build the two services and a client with a timeout",
            "Add bounded retries with exponential backoff and jitter",
            "Send an idempotency key and deduplicate on the server",
            "Propagate a correlation id and grep it across both logs"],
  "done": ["The caller fails fast when the dependency hangs",
           "A duplicate request does not duplicate the effect",
           "One request is reassemblable from both services' logs"],
  "learn": ""},
 {"title": "An outbox and an idempotent consumer",
  "brief": "Publish one event reliably: write it in the same transaction as the data, publish from a separate loop, and deduplicate on the consumer.",
  "time": "",
  "stack": "transactions, outbox table, at least once delivery",
  "steps": ["Write the domain row and the outbox row in one transaction",
            "Drain the outbox in a separate process and mark rows sent",
            "Consume with deduplication on the event id",
            "Add a reconciliation query for missing effects"],
  "done": ["Killing the process between write and publish loses nothing",
           "A duplicate delivery changes nothing",
           "Reconciliation finds any gap"],
  "learn": ""},
 {"title": "A trace across three services",
  "brief": "Add a correlation id and spans to three services, then find which hop is slow in a request that touches all three.",
  "time": "",
  "stack": "correlation ids, structured logs, tracing",
  "steps": ["Generate the id at the entry point and pass it in every call",
            "Log it with each structured log line",
            "Record a span per call with the parent id",
            "Read one trace and name the slow hop"],
  "done": ["A single request is traceable end to end",
           "The slow hop is visible without guessing",
           "The id appears in every service's logs for that request"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "fundamentals", "system design", "debugging",
 "debugging", "debugging", "practical", "system design", "practical",
]

DIAGRAMS = {
 "concept": {
  "Communication: synchronous, asynchronous, and what a contract means": {
   "svg": chain([
    {"t": "Client", "s": "waits for an answer", "f": "no timeout, threads fill"},
    {"t": "Service A", "s": "its own availability", "f": "calls B synchronously in the request"},
    {"t": "Service B", "s": "slower under load", "f": "retries multiply the traffic"},
    {"t": "Broker", "s": "events for side effects", "f": "side effects put on the critical path"},
   ]),
   "caption": "The call path is the availability path: whoever you call synchronously, you inherit.",
   "steps": steps(
    ("Call", "the client waits", "a request with a timeout", "no timeout, everything hangs"),
    ("Propagate", "A calls B in the request", "an answer or an error", "chain of synchronous hops"),
    ("Retry", "bounded, with jitter", "a second attempt", "unbounded retries amplify load"),
    ("Decouple", "side effects to events", "a response without the email", "email sent before the response"),
   ),
  },
  "Failure: timeouts, retries, circuit breakers and backpressure": {
   "svg": chain([
    {"t": "Slow dependency", "s": "latency rises", "f": "no timeout, threads block"},
    {"t": "Retries", "s": "more traffic", "f": "no backoff, synchronised retries"},
    {"t": "Breaker", "s": "stops calling", "f": "keeps calling, gives no recovery time"},
    {"t": "Callers", "s": "fast error or degrade", "f": "queue grows until everything fails"},
   ]),
   "caption": "A failure becomes an outage when the system amplifies it instead of absorbing it.",
   "steps": steps(
    ("Detect", "latency or errors", "a slow call", "waiting forever"),
    ("Bound", "timeout and retry budget", "one more attempt", "unbounded retries"),
    ("Isolate", "breaker and bulkhead", "a fast failure", "shared pool exhausted"),
    ("Degrade", "queue or refuse", "a user visible fallback", "silent collapse"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What a service is, and the four costs you take on": {
  "id": "rv4LlmLmVWk",
  "title": "Microservices explained - the What, Why and How?",
  "channel": "TechWorld with Nana",
  "length": "18:30",
  "views": "1.2M",
  "why": "The clearest long form explanation of what a service actually is and what you take on by splitting, including the operational side. Four years old and still the best single introduction in the pool.",
 },
 "Where to draw the boundary": {
  "id": "lTAcCNbJ7KE",
  "title": "What Are Microservices Really All About? (And When Not To Use It)",
  "channel": "ByteByteGo",
  "length": "4:45",
  "views": "969.8K",
  "why": "Five minutes that cover the boundary question and, unusually, the case against splitting. Worth watching before any design discussion, because it names the trade rather than selling the pattern.",
 },
 "Communication: synchronous, asynchronous, and what a contract means": {
  "id": "NdeTGlZ__Do",
  "title": "Monolithic vs Microservice Architecture: Which To Use and When?",
  "channel": "Alex Hyett",
  "length": "10:42",
  "views": "210.2K",
  "why": "Frames the decision as a trade with real criteria rather than a fashion, which is the right way to think about the communication cost. It is not a tutorial on messaging, so pair it with the code here.",
 },
 "Data: one owner per table, and consistency you design": {
  "id": "CdBtNQZH8a4",
  "title": "What are Microservices?",
  "channel": "IBM Technology",
  "length": "6:38",
  "views": "302.3K",
  "why": "A vendor explainer that is unusually clear on independent data and deployment, which is the part that makes consistency a design problem. Honest gap: no video in this pool covers sagas or the outbox pattern properly.",
 },
 "Deployment, discovery and the gateway": {
  "id": "lL_j7ilk7rc",
  "title": "Microservices Explained in 5 Minutes",
  "channel": "5 Minutes Tech",
  "length": "5:16",
  "views": "1.1M",
  "why": "The fastest way to see the shape of a deployed system: services, a gateway, discovery, and a broker. Shallow by design, and useful as a diagram you can hold in your head.",
 },
 "Observability: logs, metrics and one trace across services": {
  "id": "6-Wu178sOEE",
  "title": "Microservices vs Monolithic Architecture",
  "channel": "Drawing Boxes",
  "length": "4:08",
  "views": "53.8K",
  "why": "Honest gap: nothing in this pool covers distributed tracing properly. This four minute comparison is here because it names the operational cost that observability exists to pay for, which is the reason to instrument at all.",
 },
 "Failure: timeouts, retries, circuit breakers and backpressure": {
  "id": "3WqDbU_Xnu4",
  "title": "What are Microservices?",
  "channel": "Telusko",
  "length": "9:06",
  "views": "339.7K",
  "why": "Covers the failure isolation idea at the level of a conversation, which is enough to see why a timeout and a breaker matter. It does not go into implementation, so the patterns here come from practice rather than the video.",
 },
 "The migration path, and the honest alternative": {
  "id": "7IFJb-uLEaI",
  "title": "What are MicroServices? When & Why is it used? | Monolithic vs Microservices Architecture",
  "channel": "Apna College",
  "length": "9:14",
  "views": "831K",
  "why": "Explains the monolith to services transition with the reasoning intact, which is the part most videos skip. It is aimed at students, so the depth is conceptual rather than operational.",
 },
}
