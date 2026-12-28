# -*- coding: utf-8 -*-
"""Deep page: Microservices."""

from diagrams import chain, steps

PAGE = {
 "title": "Microservices",
 "standfirst": "Microservices are not a technology, they are a decision about where the boundaries are and what you are willing to pay to keep them. Every service you split is a network call you now own, a database you can no longer join, and a failure mode you have to design for. This page is the bill and the patterns that come with it.",
 "what": {
  "plain": "A microservice architecture is a set of independently deployable services, each owning its own data, communicating over the network with HTTP or messages. The unit of deployment is small enough for one team to change without coordinating, and the boundary is chosen so that the things that change together live together. What you get is independent deploys, independent scaling and a failure that can be contained. What you take on is a network between every part, no shared transactions, and a distributed system that has to be observed and operated.",
  "picture": "A checkout flow calls inventory, pricing and payments. Payments starts timing out at 30 percent, so the checkout client retries three times, which triples the load on the already struggling service, which pushes it from slow to down. The timeout was 30 seconds, longer than the checkout request budget, so every retry stacked up behind a call that had already failed. The fix was three numbers and a circuit breaker, and the incident was entirely a design decision made months earlier.",
  "aside": "The most useful question in this whole area is not how to split a service but whether to. A modular monolith with clear internal boundaries gets most of the benefit and none of the network, and the team that cannot deploy a monolith in an afternoon will not deploy twelve services either.",
 },
 "why": {
  "problem": "One codebase, twenty engineers, and every deploy needs everyone to agree. A change to the search page blocks a change to billing because they ship together, and a memory leak in the recommendation job takes down checkout. Splitting the system so that each part can be changed, deployed and scaled on its own is the only way some teams have found to keep moving.",
  "before": "Before services, the answer was a monolith with modules and a release train, and for a small team that is still the right answer. The change came with continuous deployment and larger organisations: once a deploy is cheap, the bottleneck becomes coordination, and a boundary that matches a team's ownership is worth more than a boundary that matches a database table.",
  "aside": "The trade is that you move complexity from code into infrastructure. A function call becomes a network call with a timeout, a retry and a failure mode; a transaction becomes a saga; a stack trace becomes a trace id. None of that is free, and all of it is yours to operate.",
 },
 "concepts": [
  {"name": "A service boundary is a data boundary",
   "body": "A service owns its data. Not shares, not reads directly from someone else's tables: owns it, and exposes it through an interface. That is what makes independent deploys real, because a service can change its schema without asking anyone. It is also what costs you the join: a query that was one statement becomes two calls and a merge in memory, and a report that used to be SQL becomes an export pipeline. The boundary should follow the thing that changes together, which is usually a business capability rather than a technical layer. When two services need the same data, one of them owns it and the other asks or subscribes, and if they both write it, they are one service with a network in the middle.",
   "code": r"""-- the query you lose: one statement across three domains
SELECT o.id, c.name, p.total FROM orders o
  JOIN customers c ON c.id = o.customer_id
  JOIN payments p ON p.order_id = o.id;

-- what you have instead: three owners, three calls, one merge
GET /customers/c-8891            -> { name }
GET /orders?customer=c-8891      -> [ { id, total } ]
GET /payments?order=o-1201       -> { status }

-- and the read model that replaces the join, built from events
CREATE TABLE order_summary (
  order_id text PRIMARY KEY, customer_name text, total numeric, paid boolean);
-- kept current by a consumer, not by a join at read time

-- the rule that keeps the boundary honest
-- each table has exactly one service with write access
SELECT table_name, service FROM data_ownership WHERE can_write;""",
   "lang": "sql"},
  {"name": "What microservices cost, and when a monolith is right",
   "body": "The costs are concrete. Every call is a network hop with latency, a timeout, a retry policy and a failure mode. Every deploy is a version skew between services that talk to each other. Every incident is a trace across four processes instead of one stack trace. Every developer needs to run or reach the whole system locally. A modular monolith avoids all of it and keeps the boundaries inside one process, with a real transaction and a real stack trace. The honest test is organisational: if two teams genuinely need to deploy on different schedules, a boundary between them pays for itself. If one team owns everything, the boundary is a network you added for a diagram.",
   "code": r"""# the cost, as numbers you can measure before you split
# one in-process call:        ~2 microseconds
# one local HTTP call:        ~1-3 milliseconds
# one cross-AZ HTTP call:     ~5-15 milliseconds
# p99 across four services:   the sum of four p99s, which nobody budgets for

# the question to ask before a split, in a review
# 1. does a different team need to deploy this on its own schedule?
# 2. does it need to scale independently by more than 4x?
# 3. does it have a genuinely different availability requirement?
# three noes is a module, not a service""",
   "lang": "bash"},
  {"name": "Retries and the retry storm",
   "body": "A retry is a bet that the failure was transient. The bet is often right and the implementation is often wrong, because a retry multiplies load at exactly the moment the callee is least able to take it. Three clients each retrying three times turns one failing service into nine times the traffic, and if they all retry on the same schedule the load arrives in synchronised waves. The rules that keep retries safe are short: retry only idempotent operations, retry a bounded number of times, back off exponentially with jitter so clients do not synchronise, and put a budget on retries so a caller stops when the overall failure rate is high. The one that matters most is the budget, because without it every client independently decides to keep trying and the system has no way to shed load.",
   "code": r"""# retry with exponential backoff and jitter, bounded
retries = 3
for attempt in range(retries):
    try:
        return client.get(f"/inventory/{sku}", timeout=0.8)
    except (Timeout, ConnectionError):
        if attempt == retries - 1:
            raise
        sleep = min(2 ** attempt * 0.1, 1.0)
        time.sleep(sleep * random.uniform(0.5, 1.5))   # jitter: no synchronised waves

# the budget: stop retrying when the callee is broadly failing
# if error_rate(callee) > 20% over 30s: fail fast, do not retry
# 1 client x 3 retries = 3x load; 20 clients x 3 retries = 60x load on a dying service

# and the counter that proves it
# requests_total{service="inventory"} vs retries_total{caller="checkout"}""",
   "lang": "python"},
  {"name": "Timeouts, circuit breakers and bulkheads",
   "body": "A timeout is a promise that you will stop waiting, and it has to be shorter than the caller's own deadline or it is decoration. The pattern that works is a deadline that propagates: the edge sets a budget of 800ms, and each hop subtracts what it has used rather than starting a fresh timer. A circuit breaker sits in front of a dependency and stops calling it after a failure threshold, which turns a slow dependency into a fast failure and gives it room to recover. A bulkhead separates the resources for one dependency from the rest, so a pool of threads or connections exhausted by the slow dependency cannot take the whole service down with it. All three are the same idea: fail in a bounded way, early, so that the failure stays local.",
   "code": r"""# a timeout shorter than the caller's budget, and a breaker around it
breaker := gobreaker.NewCircuitBreaker(gobreaker.Settings{
    Name: "payments", Timeout: 30 * time.Second,
    ReadyToTrip: func(c gobreaker.Counts) bool { return c.ConsecutiveFailures > 5 },
})

ctx, cancel := context.WithTimeout(ctx, 600*time.Millisecond)  // the edge gave us 800
defer cancel()
resp, err := breaker.Execute(func() (interface{}, error) {
    return paymentsClient.Charge(ctx, req)
})
if err != nil {
    return fallbackCharge(ctx, req)      // a fast, degraded answer, not a hang
}

# the numbers that matter in the dashboard
# breaker state (closed / half-open / open) per dependency
# timeout rate per dependency, and the caller's own p99 against its budget""",
   "lang": "go"},
  {"name": "Sagas and compensating transactions",
   "body": "There is no transaction across services, so a business process that spans them is a sequence of local transactions with a compensating action for each step that must be undone. That is a saga: charge the card, reserve the stock, create the order, and if the order fails, release the stock and refund the card. The compensation is not a rollback: it is a new business action, visible in the ledger, and it can itself fail. Two shapes exist, orchestration where one service tells the others what to do and holds the state machine, and choreography where each service reacts to events. Orchestration is easier to reason about and to debug; choreography has fewer central points but the flow is spread across services and nobody can see it in one place. Either way the state machine has to be persisted, because a saga that only lives in memory dies with the process.",
   "code": r"""# the saga as a persisted state machine, not a function with try/catch
steps = [
  ("reserve_stock",  compensate="release_stock"),
  ("charge_card",    compensate="refund_card"),
  ("create_order",   compensate="cancel_order"),
]
# each step: write the intent, call the service, record the outcome
INSERT INTO saga_steps (saga_id, step, status, updated_at)
VALUES ($1, 'charge_card', 'started', now())
ON CONFLICT (saga_id, step) DO UPDATE SET status = 'started', updated_at = now();

# on failure, compensate in reverse order, and retry the compensation
# a compensation that fails is an incident with a customer attached: alert on it

-- the query that finds sagas stuck mid flight
SELECT saga_id, step, status, now() - updated_at AS age
FROM saga_steps WHERE status <> 'done' AND updated_at < now() - interval '10 minutes'
ORDER BY age DESC;""",
   "lang": "sql"},
  {"name": "Synchronous or asynchronous: choosing the call",
   "body": "A synchronous call is a request that needs an answer now: the user is waiting, or the next step cannot happen without the result. An asynchronous message is a fact that has happened, published for whoever cares. The choice decides your failure modes. Synchronous is simpler to reason about and gives immediate errors, but it couples availability: if the callee is down, the caller is degraded. Asynchronous decouples availability and absorbs spikes in a queue, but the answer arrives later or not at all, and the caller has to handle a state it cannot see. The rule of thumb that holds up: if the caller needs the value to continue, call it synchronously with a timeout; if the caller only needs to know it happened, publish an event. Getting this wrong in the direction of async means a UI with no feedback; in the direction of sync means a chain of services that all fail together.",
   "code": r"""# synchronous: the caller needs the answer to continue
POST /inventory/reserve  {"sku":"A-1","qty":2}   -> 200 {"reservation":"r-77"}
# a timeout here is a failure the user sees

# asynchronous: the caller needs to know it happened
PUBLISH order.created  {"order_id":"o-1201","customer":"c-8891"}
# the consumer reserves stock later, and a failure is retried, not shown

# the question that decides it, in a review
# "can this request return 202 and still be correct for the user?"
# yes -> publish, and give the UI a status to poll or subscribe to
# no  -> call it, with a deadline shorter than the user's patience""",
   "lang": "bash"},
  {"name": "Observability across services",
   "body": "In a monolith a stack trace tells you where the time went. Across services you need a trace id that follows the request, spans that record each hop, and logs that carry the same id so you can join them. The trace id has to be created at the edge, propagated on every call and every message, and logged with every line. The three things that break it are an uninstrumented client, a queue that does not carry the context, and a service that starts a new trace at its boundary. The payoff is that a slow request becomes a waterfall with one slow bar, and an error becomes a trace you can follow. Without it, a distributed system is a set of logs you correlate by timestamp, which is a guess dressed as an investigation.",
   "code": r"""# the header that makes it work, on every call
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

# logs that can be joined to the trace
{"ts":"2026-12-28T09:41:03Z","level":"error","service":"payments",
 "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736","span_id":"00f067aa0ba902b7",
 "msg":"upstream timeout","duration_ms":1842}

# the check that a new service is actually in the trace
# count spans by service for one trace id: every service in the path must appear
# a missing service is a broken trace, not a fast one""",
   "lang": "bash"},
  {"name": "Deploying independently without breaking contracts",
   "body": "Independent deploys only work if a contract survives one side changing. That means the interface is versioned, additive changes are preferred, and consumers are tolerant: a new optional field is safe, a removed field is a breaking change, and a change of meaning is the worst kind because nothing fails at deploy time. The practical rules are small. Add fields, do not remove them until consumers are gone; keep the version in the path or the header and run two versions during a migration; publish a schema for events and validate against it in CI; and test the contract from the consumer's side, not only the producer's. The failure this prevents is the one where a producer deploys a clean, correct change and every consumer breaks at once.",
   "code": r"""# additive change: safe
{"id":"o-1201","total":4999,"currency":"INR"}                    # before
{"id":"o-1201","total":4999,"currency":"INR","discount":200}     # after: consumers ignore it

# breaking change: a new version, both served during migration
GET /v1/orders/o-1201     # old shape, kept until consumers move
GET /v2/orders/o-1201     # new shape, new clients only

# contract tests in the producer's CI, run against the consumer's expectations
# and a schema registry for events, so a new field cannot change a type silently

# the metric that catches skew during a rollout
# error_rate by (producer_version, consumer_version)""",
   "lang": "bash"},
 ],
}

PAGE["worked"] = [
 {"title": "The retry that took the service down",
  "problem": "Payments starts timing out for about 30 percent of calls. Checkout retries three times on timeout. Within two minutes payments is at 100 percent failure and the whole site is down. Payments itself is only slightly degraded.",
  "steps": [
   {"text": "Read the load on the callee before the code, because a retry storm is visible as a request multiplier.",
    "code": r"""# requests to payments per second, and the calls checkout makes
# 09:41  payments 900 rps    checkout outbound 900 rps
# 09:42  payments 2,700 rps  checkout outbound 2,700 rps   <- 3x in one minute""",
    "lang": "bash"},
   {"text": "Find the timeout and the retry policy together, because a timeout longer than the caller's budget is the cause.",
    "code": r"""# checkout client
timeout: 30s
retries: 3
# the user's request budget is 800ms, so the first timeout already spent 37x the budget""",
    "lang": "bash"},
   {"text": "Fix the numbers: a timeout inside the budget, a bounded retry with jitter, and a retry budget.",
    "code": r"""timeout: 250ms
retries: 2
backoff: exponential with jitter, max 400ms
retry_budget: stop retrying when the callee error rate is above 20% over 30s""",
    "lang": "bash"},
   {"text": "Add the breaker so a failing dependency becomes a fast failure rather than a queue of waiters.",
    "code": r"""breaker := gobreaker.NewCircuitBreaker(gobreaker.Settings{
    Name: "payments", Timeout: 30 * time.Second,
    ReadyToTrip: func(c gobreaker.Counts) bool { return c.ConsecutiveFailures > 5 },
})""",
    "lang": "go"},
   {"text": "Verify under the same failure: inject 30 percent timeouts and watch the load on payments stay flat.",
    "code": r"""# before: 30% timeouts -> payments at 2,700 rps -> 100% failure in 2 minutes
# after:  30% timeouts -> payments at 900 rps -> 30% failure, site degraded but up""",
    "lang": "bash"}],
  "final": "A retry storm traced to a timeout longer than the request budget, fixed with four numbers and a breaker, and verified by injecting the same failure."},
 {"title": "The checkout that charged twice",
  "problem": "A customer is charged twice for one order. The saga that creates the order compensates by refunding when the order step fails, but the refund never happened, and the second charge came from a retry of the first step.",
  "steps": [
   {"text": "Read the saga's own record, which is the only place the sequence exists.",
    "code": r"""SELECT saga_id, step, status, updated_at FROM saga_steps
WHERE saga_id = 's-4471' ORDER BY updated_at;
# reserve_stock  done     09:41:02
# charge_card    started  09:41:03
# charge_card    started  09:41:04     <- the retry, with a new attempt id
# create_order   failed   09:41:05""",
    "lang": "bash"},
   {"text": "Find why the retry charged again: the charge call was not idempotent.",
    "code": r"""POST /payments/charge  {"order":"o-1201","amount":4999}   # no idempotency key
# the gateway saw two distinct requests and charged twice, correctly""",
    "lang": "bash"},
   {"text": "Make the step idempotent with a key the payment gateway understands, and store the key before the call.",
    "code": r"""INSERT INTO saga_steps (saga_id, step, status, idempotency_key)
VALUES ('s-4471','charge_card','started','s-4471-charge')
ON CONFLICT DO NOTHING;

POST /payments/charge
Idempotency-Key: s-4471-charge
{"order":"o-1201","amount":4999}""",
    "lang": "bash"},
   {"text": "Fix the compensation path, which failed silently because it was fire and forget.",
    "code": r"""# compensate in reverse, persist each attempt, and alert on a compensation that fails
UPDATE saga_steps SET status='compensating' WHERE saga_id='s-4471' AND step='charge_card';
# retry the refund with its own idempotency key: s-4471-refund""",
    "lang": "bash"},
   {"text": "Verify with a fault injection: fail create_order ten times and check the ledger has one charge and one refund.",
    "code": r"""SELECT count(*) FILTER (WHERE type='charge') AS charges,
       count(*) FILTER (WHERE type='refund') AS refunds
FROM ledger WHERE saga_id='s-4471';
# charges 1, refunds 1     <- ten failures, one charge, one refund""",
    "lang": "sql"}],
  "final": "A duplicate charge explained by a non-idempotent step, fixed with a key stored before the call, and a compensation path that is retried and alerted instead of hoped for."},
 {"title": "The deploy that broke a consumer nobody listed",
  "problem": "Orders ships a change that renames a field on the order-created event. The orders tests pass, the deploy is clean, and two days later the fulfilment queue is full of orders that were never picked. The consumer was never in the service catalogue.",
  "steps": [
   {"text": "Find who actually reads the topic, from the broker rather than from the docs.",
    "code": r"""# every consumer group with a committed offset on this topic
kafka-consumer-groups --bootstrap-server broker:9092 --list \
  | while read g; do kafka-consumer-groups --bootstrap-server broker:9092 \
      --describe --group "$g" | grep -q order-created && echo "$g"; done
# fulfilment-picker, billing-sync, search-indexer    <- the third one is not in the catalogue""",
    "lang": "bash"},
   {"text": "Read what the consumer does with a field it does not recognise, because most deserialisers drop it silently.",
    "code": r"""// search-indexer: struct tags make a missing field an empty string, not an error
type OrderCreated struct {
    OrderID  string `json:"order_id"`
    Customer string `json:"customer_ref"` // renamed upstream to customer_id
}
// no error, no log, an index of empty customer references""",
    "lang": "go"},
   {"text": "Stop the bleed first: replay is the recovery, so make sure the old events are still there.",
    "code": r"""# retention on the topic has to outlive the break, or replay is not a recovery plan
kafka-configs --bootstrap-server broker:9092 --describe --entity-type topics \
  --entity-name order-created
# retention.ms 604800000   seven days, and the break was found on day two""",
    "lang": "bash"},
   {"text": "Ship the compatible version: write both field names for one release, then remove the old one after the consumer moves.",
    "code": r"""type OrderCreated struct {
    OrderID    string `json:"order_id"`
    CustomerID string `json:"customer_id"`
    Customer   string `json:"customer_ref,omitempty"` // kept for one release
}
// and a schema check in CI that fails on a removed field, not only on a changed type""",
    "lang": "go"},
   {"text": "Prove it: replay a day of events into a staging consumer and count the records the old and new consumers read.",
    "code": r"""# both versions read the replayed topic, and the counts must match
# v1 consumer records=184,203  v2 consumer records=184,203  dropped=0""",
    "lang": "bash"}],
  "final": "An undocumented consumer found from the broker's own consumer groups, a silent field drop made loud by a compatibility check in CI, and a recovery that depended on retention being longer than the time it took to notice."},
 {"title": "One slow dependency held every request",
  "problem": "The product page calls five services and normally answers in 200ms. One afternoon it answers in 2.8 seconds for everything, including pages that do not use the slow service. The slow service is a recommendations call that has gone from 40ms to 900ms.",
  "steps": [
   {"text": "Read the latency by endpoint and by dependency, because one shared pool makes every caller look slow.",
    "code": r"""# p99 by downstream call, one minute buckets
# recommendations  900ms   <- the slow one
# pricing           35ms
# inventory         28ms
# page p99         2,800ms   <- and it fails on calls that never touch recommendations""",
    "lang": "bash"},
   {"text": "Find the shared resource: every dependency is drawing from the same fixed pool of workers.",
    "code": r"""# one HTTP client, one pool, five dependencies
client := &http.Client{Transport: &http.Transport{MaxConnsPerHost: 200}}
// recommendations holding 200 connections starves pricing and inventory""",
    "lang": "go"},
   {"text": "Give each dependency its own budget, so one cannot take the connections the others need.",
    "code": r"""recs := newClient(40, 300*time.Millisecond)   // small pool, short timeout
price := newClient(80, 150*time.Millisecond)
inv := newClient(80, 150*time.Millisecond)
// a slow recommendations call now degrades one block of the page, not the page""",
    "lang": "go"},
   {"text": "Make the page treat the optional block as optional, with a deadline of its own.",
    "code": r"""ctx, cancel := context.WithTimeout(r.Context(), 250*time.Millisecond)
defer cancel()
recs, err := recsClient.Get(ctx, id)   // on error: render the page without the block""",
    "lang": "go"},
   {"text": "Verify by injecting the same 900ms on recommendations and reading the page latency again.",
    "code": r"""# before: recommendations 900ms -> page p99 2,800ms, all blocks slow
# after:  recommendations 900ms -> page p99 320ms, recommendations block absent
# and pricing and inventory stay at their own 30ms""",
    "lang": "bash"}],
  "final": "A shared connection pool turned one slow dependency into a slow page, fixed with a pool, timeout and deadline per dependency, and the optional block allowed to disappear rather than hold the page."},
]

PAGE["mistakes"] = [
 {"title": "Splitting services before the data boundary exists",
  "wrong": r"""# three services, one shared database, everyone writes to orders
order-service, payment-service, report-service -> all connect to the same orders table""",
  "right": r"""# one owner per table, everyone else calls or subscribes
order-service owns orders; payment-service owns payments; report reads a projection""",
  "why": "A shared database makes every schema change a cross team negotiation, so you have all the coupling of a monolith with all the network of services. It also means a bad query from one service can take down the database for all of them. You find it as migrations that need three teams in a room. Give each table exactly one writer, expose the data through an interface, and build a read model for the joins you lose."},
 {"title": "Retrying without a budget",
  "wrong": r"""retries = 5
while True:
    try: return call()
    except: continue""",
  "right": r"""retries = 2, exponential backoff with jitter,
and a budget: stop when the callee's error rate is above 20%""",
  "why": "Every client retrying independently multiplies load on the one service that is already struggling, and the multiplication is invisible in each client's own code. The failure is a small degradation turning into an outage in two minutes. You find it as request rate to the callee spiking while user traffic is flat. Bound the retries, add jitter so clients do not synchronise, and stop retrying when the callee is broadly failing."},
 {"title": "A timeout longer than the caller's budget",
  "wrong": r"""timeout: 30s
# inside a request the user will abandon after 2 seconds""",
  "right": r"""deadline propagated from the edge: 800ms total, 250ms per hop
each service subtracts what it has used instead of starting a new timer""",
  "why": "A timeout longer than the deadline above it means the caller waits for a result nobody will use, and the work continues after the user has gone. Under load those waiters become the outage, because they hold threads and connections for nothing. You find it as a service that is busy with work whose results are never read. Propagate the deadline and make each hop's timeout a fraction of what remains."},
 {"title": "A saga that only lives in memory",
  "wrong": r"""def checkout():
    stock = reserve()
    charge = pay()
    try:
        create_order()
    except:
        refund(charge); release(stock)      # lost if the process dies""",
  "right": r"""# persist each step and its outcome; a crash leaves a saga to resume
INSERT INTO saga_steps (saga_id, step, status) VALUES (...);
# a reconciler picks up sagas stuck in started""",
  "why": "A process that dies mid-saga leaves a charged card and no order, and nothing knows it happened. The compensation has to be driven by persisted state, not by the control flow of a function that no longer exists. You find it as a customer complaint about a charge with no order. Persist the state machine, make every step idempotent, and run a reconciler over sagas that have been in flight too long."},
 {"title": "Breaking a contract with a clean deploy",
  "wrong": r"""# v1 returned {"total": 4999}
# the new deploy returns {"total": {"amount": 4999, "currency": "INR"}}""",
  "right": r"""# add a field, keep the old one, run both versions during a migration
{"total": 4999, "total_detail": {"amount": 4999, "currency": "INR"}}""",
  "why": "The producer's tests pass, the deploy is green, and every consumer breaks at once because a field changed type. It is the most expensive kind of change because nothing fails until someone reads the field. You find it as a fleet wide 500 with one common dependency. Treat the interface as public: additive changes only, a new version for anything else, contract tests in the producer's CI, and a schema registry for events."},
]

PAGE["interview"] = [
 {"q": "How do you decide where a service boundary goes?",
  "a": "Around a business capability that changes together and can own its data, not around a technical layer. The test is organisational and data driven: can one team deploy it without coordinating, and does it own the tables nobody else writes? If two services write the same table they are one service with a network in the middle. If the boundary is a layer, like a service per tier, you have taken a monolith and added latency."},
 {"q": "What do you lose when you split a monolith?",
  "a": "Transactions, joins, and stack traces. A local transaction becomes a saga with compensations, a join becomes two calls and a merge or a read model built from events, and a stack trace becomes a trace id you have to propagate. You also take on network latency and partial failure, and every developer needs a way to run the system locally. Those are the costs to weigh against independent deploys and independent scaling."},
 {"q": "Why is a retry dangerous, and how do you make one safe?",
  "a": "Because it multiplies load exactly when the callee is failing, and clients that retry independently multiply together. Make it safe by retrying only idempotent operations, bounding the attempts, backing off exponentially with jitter so clients do not synchronise, and adding a budget that stops retrying when the callee's error rate is high. Without the budget, every client decides on its own to keep trying and nothing sheds load."},
 {"q": "What is the difference between a timeout, a circuit breaker and a bulkhead?",
  "a": "A timeout bounds how long you wait for one call. A circuit breaker stops calling a dependency after repeated failures, turning a slow dependency into a fast failure and giving it room to recover. A bulkhead isolates the resources for one dependency so it cannot exhaust the pool that other calls need. All three keep a failure local instead of letting it spread through the caller."},
 {"q": "How do you handle a transaction across two services?",
  "a": "You do not have one. You run a saga: a sequence of local transactions with a compensating action for each step that must be undone, with the state machine persisted so a crash can resume it. The compensation is a new business action rather than a rollback, and it can fail, so it needs retries and an alert. Orchestration keeps the flow in one place and is easier to debug; choreography spreads it across events and is harder to see."},
 {"q": "Synchronous or asynchronous call?",
  "a": "If the caller needs the value to continue or the user is waiting, call it synchronously with a deadline inside the caller's budget. If the caller only needs to know something happened, publish an event and let consumers react, with a status the user can follow. Synchronous couples availability; asynchronous couples you to eventual consistency and to handling a state you cannot see."},
 {"q": "How do you debug a request across five services?",
  "a": "With a trace id created at the edge, propagated on every call and every message, and logged with every line. The trace shows each span with its parent, so the slow hop is a bar in a waterfall rather than a guess, and the logs can be joined to it. The failure to look for first is a trace that stops at a boundary, which means an uninstrumented client or a queue that did not carry the context."},
 {"q": "How do you deploy one service without breaking its consumers?",
  "a": "Treat the interface as public. Add fields rather than changing them, keep the old field until consumers are gone, use a version for anything that cannot be additive, publish a schema for events and validate it in CI, and run contract tests from the consumer's side. During a migration, run both versions and watch the error rate by producer and consumer version, because that is where skew shows up."},
 {"q": "When would you not use microservices?",
  "a": "When one team owns the system, when the deploy is not the bottleneck, and when the data is deeply relational in a way that would become a dozen chatty calls. A modular monolith with enforced module boundaries gets most of the design benefit with a real transaction and a real stack trace. The honest answer is that the boundary should follow the organisation, and a small organisation does not need many of them."},
 {"q": "Design a checkout flow across four services.",
  "a": "The edge sets a deadline and creates a trace id. Pricing and inventory are called synchronously because the answer is needed, each with a timeout inside the budget and a breaker. The charge is a saga step with an idempotency key stored before the call. The order is created in the owning service and published as an event, with an outbox so the write and the publish cannot diverge. Every step persists its state, so a crash resumes rather than loses, and a reconciler alerts on sagas stuck in flight."},
]

PAGE["practice"] = [
 {"task": "Take a monolith with two modules and split one of them into a service, keeping the data boundary honest.",
   "good": "One table with one writer, an interface for the data the other side needs, and a note on the join you lost and how you replaced it. A good answer says what got harder, not only what got better."},
 {"task": "Add a timeout, a bounded retry with jitter and a circuit breaker to one outbound call, then inject failures and measure the load on the callee.",
   "good": "Callee request rate flat under injected failures, a fast fallback instead of a hang, and the breaker state visible in a metric. A good answer shows the before numbers, where the retry multiplied load."},
 {"task": "Implement a two step saga with a compensating action, kill the process between the steps, and prove the reconciler finishes it.",
   "good": "Persisted step state, an idempotency key stored before each call, a reconciler that resumes a stuck saga, and a ledger that ends with exactly one charge and one compensation."},
]

PAGE["next"] = [
 ("microservices.io, pattern catalogue", "https://microservices.io/patterns/index.html"),
 ("Google SRE book, handling overload", "https://sre.google/sre-book/handling-overload/"),
 ("AWS, saga pattern", "https://docs.aws.amazon.com/prescriptive-guidance/latest/modernization-data-persistence/saga-pattern.html"),
 ("OpenTelemetry, context propagation", "https://opentelemetry.io/docs/concepts/context-propagation/"),
]

COMPANY = [
 {"title": "A team of nine splitting a checkout monolith",
  "context": "Nine engineers own a checkout flow that has grown inside one Rails application: orders, payments, inventory and pricing, one database, one deploy every Tuesday. Deploys now need three approvals and a two hour window, and the payments integration is rewritten every quarter. They split payments and inventory into services first, because those are the two that change on their own schedule and the two that page most often.",
  "flow": [
   {"step": "Start with the data boundary, not the code: name the tables each new service will own and freeze writes from everywhere else.",
    "code": r"""# payments: payments, refunds, payment_events        (owner: payment-service)
# inventory: stock_levels, reservations              (owner: inventory-service)
# orders: orders, order_lines                        (owner: order-service, unchanged)
# and a rule in CI: no service connects to another service's database""",
    "lang": "bash"},
   {"step": "Every call gets a deadline from the edge, a timeout per hop, and a breaker in front of it.",
    "code": r"""ctx, cancel := context.WithTimeout(ctx, 250*time.Millisecond)
resp, err := breaker.Execute(func() (interface{}, error) { return inv.Reserve(ctx, req) })""",
    "lang": "go"},
   {"step": "The charge becomes a saga step with an idempotency key stored before the call, and the compensation is a refund with its own key.",
    "code": r"""INSERT INTO saga_steps (saga_id, step, status, idempotency_key)
VALUES ('s-4471','charge_card','started','s-4471-charge') ON CONFLICT DO NOTHING;
POST /payments/charge  Idempotency-Key: s-4471-charge""",
    "lang": "bash"},
   {"step": "The order write and the event publish go through an outbox, so a crash cannot leave one without the other.",
    "code": r"""BEGIN;
INSERT INTO orders (...) VALUES (...);
INSERT INTO outbox (type, payload) VALUES ('order.created', $1);
COMMIT;
# a relay reads the outbox and publishes, at least once, with the event id as the dedupe key""",
    "lang": "sql"},
   {"step": "Trace ids from the edge, one dashboard per service, and one page per dependency failure mode rather than per service.",
    "code": r"""traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
# dashboards: p99 by route, breaker state per dependency, saga age, outbox lag""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "Payments went to 100 percent failure for four minutes during a routine inventory deploy",
    "why": "Checkout called inventory with a 30 second timeout and three retries inside an 800ms user budget. When inventory returned slowly during the deploy, every checkout thread waited on it, the pool filled, and payments calls queued behind inventory calls in the same pool.",
    "fix": "Deadlines propagated from the edge, a 250ms per hop timeout, two retries with jitter and a budget, a breaker in front of inventory, and a separate connection pool per dependency so one slow service cannot starve another."},
   {"what": "A customer was charged twice and no order existed",
    "why": "The saga ran in memory inside the request. The process restarted mid-saga after the charge, so the compensation never ran and nothing recorded that a charge had happened.",
    "fix": "Saga state persisted per step with an idempotency key written before the external call, a reconciler over sagas stuck for more than ten minutes, and an alert on any compensation that fails."},
   {"what": "A clean deploy of pricing broke the order page for every user",
    "why": "Pricing changed a field from a number to an object. Its own tests passed and its consumers were not in its CI, so the change reached production and every order page rendered an error.",
    "fix": "Additive changes only, contract tests in the producer's pipeline that run the consumer's expectations, and a two version window for anything that cannot be additive, with error rate tracked by producer and consumer version."},
  ],
  "question": "Which of those three would a data boundary rule have caught at review time, and which needs a test in the producer's pipeline instead?",
 },
 {"title": "Two people who kept the monolith",
  "context": "Two engineers run a booking product: one Rails application, one Postgres, about 120 requests a second at peak. They read about microservices, tried a proof of concept with three services, and went back. The decision was not a failure of nerve: with two people, the network was more work than the boundaries were worth. Their work is keeping the modular structure honest so the option stays open.",
  "flow": [
   {"step": "Modules with explicit interfaces inside one process, and a rule that a module talks to another through its public interface only.",
    "code": r"""app/domains/booking/       # public: Booking.create, Booking.cancel
app/domains/payments/      # public: Payments.charge, Payments.refund
# no cross domain ActiveRecord calls; a linter enforces the boundary""",
    "lang": "bash"},
   {"step": "One database, but each table has a single owning module, which is the boundary that would survive a split later.",
    "code": r"""# a check in CI: every table is touched by exactly one domain directory
grep -rl "FROM payments" app/domains | sort -u   # must be payments only""",
    "lang": "bash"},
   {"step": "The expensive operations are already asynchronous, so the later split is a move rather than a rewrite.",
    "code": r"""# a jobs table and a worker, with an idempotency key per job
INSERT INTO jobs (id, type, payload, idempotency_key) VALUES (...);
# the same shape a queue consumer would have, without the broker""",
    "lang": "sql"},
   {"step": "Observability is already per domain: request timing and error rate tagged by domain, so a future service has a dashboard from day one.",
    "code": r"""# metrics: request_duration{domain="booking"}, errors_total{domain="payments"}""",
    "lang": "bash"},
   {"step": "The deploy stays one artefact, but it is fast and boring, because that was the actual problem to solve.",
    "code": r"""# deploy: 4 minutes, no window, on every merge to main
# the metric that matters: deploys per week, not services per diagram""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "The three service proof of concept was abandoned after six weeks",
    "why": "Each service needed its own deploy pipeline, its own logging, its own local setup and its own alerting. With two engineers, the operational surface tripled while the deploy problem it was meant to solve was already fixed by making the monolith deploy fast.",
    "fix": "The modules were kept with enforced boundaries and per domain metrics, so a future split is a move of a directory and its tables rather than a rewrite of the domain logic."},
   {"what": "A cross domain query crept back in and coupled two modules",
    "why": "A report joined booking and payments tables directly. It was faster to write and it worked, and it made the payments schema change a two module change for the next year.",
    "fix": "The report moved to a read model built from the same events the modules already published, and a CI check now fails on a cross domain table reference."},
   {"what": "A slow payments call blocked the booking request",
    "why": "The call was synchronous inside the request, with no timeout, so a slow payment gateway held web workers until the queue was full.",
    "fix": "The call moved to a job with an idempotency key and a status the user can follow, which is the same shape a service boundary would have required anyway."},
  ],
  "question": "With two engineers and a working monolith, what would have to change before splitting a service was worth the operational cost?",
 },
]

PROJECTS = [
 {"title": "Split one module into a service, honestly",
  "brief": "Take a monolith with a clear module, move it into its own service with its own tables, and keep a list of everything that got harder. The list is the deliverable as much as the service.",
  "time": "Two weekends",
  "stack": "Any monolith, one new service, a database per service, OpenTelemetry",
  "steps": [
   {"text": "Name the tables the service will own and stop every other writer before writing any service code.",
    "code": r"""# inventory owns stock_levels and reservations
# freeze writes from the monolith with a view or a revoked grant, and log attempts"""},
   {"text": "Expose the operations the monolith needs, with deadlines in the signature.",
    "code": r"""Reserve(ctx context.Context, sku string, qty int) (Reservation, error)
# the caller's deadline is passed in, not invented inside"""},
   {"text": "Add the timeout, the retry with jitter and the breaker on the monolith side before you turn the call on.",
    "code": r"""ctx, cancel := context.WithTimeout(ctx, 250*time.Millisecond)
resp, err := breaker.Execute(func() (interface{}, error) { return inv.Reserve(ctx, sku, qty) })"""},
   {"text": "Replace the join you lost with a read model built from events, not with a call per row.",
    "code": r"""CREATE TABLE stock_summary (sku text PRIMARY KEY, available int);
-- kept current by a consumer of stock.changed events"""},
   {"text": "Write the list: what got slower, what got harder to debug, what needs a runbook now.",
    "code": r"""# example: order page p99 +12ms, two dashboards instead of one,
# one new failure mode (inventory down -> degraded reservation), one runbook"""}],
  "done": ["One table set with a single writer, verified by a check in CI.",
           "A deadline propagated from the edge through the new call.",
           "The lost join replaced by a read model, with its lag measured.",
           "A written list of what got worse, with numbers where possible."],
  "learn": "That a split is a data and operations change more than a code change, and that the honest cost list is what makes the next decision better."},
 {"title": "Survive a 30 percent dependency failure",
  "brief": "Take a service that calls a dependency, inject 30 percent timeouts and 5 second latency, and get it to stay up with a bounded failure instead of collapsing.",
  "time": "A weekend",
  "stack": "Two small services, toxiproxy or a fault injecting proxy, a load generator, Go or Node",
  "steps": [
   {"text": "Measure the baseline and the collapse first, so the fix has a control.",
    "code": r"""# baseline: p99 210ms, 0 errors
# with 30% timeouts and no timeout configured: pool exhausted in 90s, 100% errors"""},
   {"text": "Add a timeout inside the request budget and a bounded retry with jitter.",
    "code": r"""timeout 250ms, retries 2, backoff 100ms * 2^n with jitter"""},
   {"text": "Add a breaker and a fallback that returns a degraded but correct answer.",
    "code": r"""breaker: 5 consecutive failures -> open for 30s -> half-open trial
fallback: cached price with a staleness flag, not an error page"""},
   {"text": "Separate the connection pool for that dependency, so it cannot starve the rest.",
    "code": r"""pool_dependency_max: 20   # of 100 total connections
pool_other_max: 40"""},
   {"text": "Re-run the injection and read the numbers that matter: callee load, error rate, p99, breaker state.",
    "code": r"""# after: callee load flat at 1.3x baseline (not 3x), 30% of requests degraded,
# p99 420ms, 0 pool exhaustion events, breaker open 4 times"""}],
  "done": ["The service stays up under the same injection, with a bounded degraded response.",
           "Callee load stays near baseline instead of multiplying by the retry count.",
           "Breaker state and fallback rate visible as metrics.",
           "The before numbers recorded, so the improvement is a measurement."],
  "learn": "That resilience is four specific numbers and a fallback, and that the callee's load is the number that proves a retry policy is safe."},
 {"title": "A saga that survives a kill",
  "brief": "Implement a two or three step saga with compensations, persist every step, and kill the process between steps. A reconciler must finish the job and the ledger must end balanced.",
  "time": "A weekend",
  "stack": "Any language, Postgres, two fake services you can fail on demand",
  "steps": [
   {"text": "Persist the saga and each step with an idempotency key before the external call.",
    "code": r"""INSERT INTO saga_steps (saga_id, step, status, idempotency_key)
VALUES ('s-1','charge','started','s-1-charge') ON CONFLICT DO NOTHING;"""},
   {"text": "Make every step idempotent on the receiving side, and prove it by calling twice.",
    "code": r"""# the fake payment service returns the same charge for the same key"""},
   {"text": "Kill the process after the charge and before the order, then run the reconciler.",
    "code": r"""kill -9 <pid>
# reconciler: SELECT * FROM saga_steps WHERE status <> 'done' AND updated_at < now() - interval '1 minute'"""},
   {"text": "Check the ledger: exactly one charge and, if the saga failed, exactly one refund.",
    "code": r"""SELECT type, count(*) FROM ledger WHERE saga_id='s-1' GROUP BY type;
# charge 1, refund 1"""},
   {"text": "Add the alert on a compensation that fails, because that is a customer with money missing.",
    "code": r"""# alert: saga_compensation_failed > 0 for 5 minutes"""}],
  "done": ["A killed process leaves a saga that the reconciler finishes.",
           "Every step is idempotent, proven by calling it twice.",
           "The ledger balances after a forced failure.",
           "An alert exists for a failed compensation, with a runbook next to it."],
  "learn": "That a distributed transaction is a persisted state machine with idempotent steps, and that the reconciler is the part that makes it survivable."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "A service boundary is a data boundary": {
  "svg": chain([
   {"t": "Client request", "s": "one call at the edge, with a deadline and a trace id", "f": "fails here: the deadline is longer than the user's patience, so work continues after they leave"},
   {"t": "Order service", "s": "owns orders, and asks for what it does not own", "f": "fails here: it reads another service's table directly, and the boundary is gone"},
   {"t": "Customer service", "s": "owns customers and answers one question", "f": "fails here: the call has no timeout, so a slow answer holds the request open"},
   {"t": "Payment service", "s": "owns payments, idempotent on a key", "f": "fails here: a retry without a key charges twice"},
   {"t": "Read model", "s": "a projection built from events, replacing the join", "f": "fails here: the projection lags and the page shows stale totals"},
   {"t": "Response", "s": "merged at the edge from three owners", "f": "fails here: one owner is down and the page fails instead of degrading"},
  ]),
  "caption": "One request across three owners, and the six places the boundary costs you.",
  "steps": steps(
   ("Client request", "arrives at the edge with a budget and a trace id that every hop will carry", "a deadline and a traceparent header", "a deadline longer than the user's patience means work continues after the tab closes, and the waiters become the outage under load"),
   ("Order service", "owns the orders tables and asks other services for anything else", "a call to the owner, not a query against its tables", "a direct read of another service's table looks efficient and removes the boundary, because a schema change now breaks a service that does not own it"),
   ("Customer service", "answers one question about one customer, quickly or not at all", "the name and tier for the order page", "without a timeout inside the caller's budget, one slow answer holds a request thread, and a pool of held threads is how a small slowdown becomes an outage"),
   ("Payment service", "owns charges and refunds and is idempotent on a key the caller supplies", "a charge id, the same one for the same key", "a retry without an idempotency key is a second charge, and the customer sees it before anyone in engineering does"),
   ("Read model", "holds the joined shape the page needs, kept current from events", "a row the page can read in one query", "the projection lags behind the source, so the page shows a total that is seconds or minutes old and nobody wrote down that it would"),
   ("Response", "is merged at the edge from the answers of three owners", "one response to the user", "if a dependency is down and there is no fallback, the page fails completely, when it could have shown the order with a stale price"),
  ),
 },
 "Retries and the retry storm": {
  "svg": chain([
   {"t": "Caller", "s": "one outbound call with a deadline", "f": "fails here: the timeout is longer than the caller's own budget"},
   {"t": "First attempt", "s": "times out, and the caller decides to retry", "f": "fails here: retrying a non idempotent call duplicates the effect"},
   {"t": "Retry policy", "s": "count, backoff and jitter", "f": "fails here: three fixed retries with no jitter arrive in synchronised waves"},
   {"t": "Callee under load", "s": "already degraded, now receiving a multiple of the traffic", "f": "fails here: the retries turn a slow service into a dead one"},
   {"t": "Budget", "s": "stops retrying when the callee is broadly failing", "f": "fails here: no budget, so every client keeps trying and nothing sheds load"},
   {"t": "Fallback", "s": "a degraded answer, fast, instead of a hang", "f": "fails here: no fallback, so the caller's threads stay parked until the pool is empty"},
  ]),
  "caption": "What a retry actually does to the service you are trying to help.",
  "steps": steps(
   ("Caller", "makes one outbound call with a deadline taken from its own budget", "a request with a timeout", "a 30 second timeout inside an 800ms request spends the user's whole patience on the first attempt and still fails"),
   ("First attempt", "fails, usually on a timeout or a connection error", "an error the caller classifies as transient or not", "retrying a non idempotent operation charges twice or creates two orders, and the second one is a real business event"),
   ("Retry policy", "decides how many times and how long to wait between attempts", "more requests, spread over time", "three retries with a fixed one second delay from every client produce synchronised waves that hit the callee together"),
   ("Callee under load", "receives the multiplied traffic at the moment it is least able to serve it", "more concurrent requests than before the failure", "the retries are the reason a 30 percent failure becomes a 100 percent outage, and the client code looks correct in isolation"),
   ("Budget", "tracks the callee's error rate and stops retrying when it is broadly failing", "fewer requests, and a faster failure for the user", "without a budget each client independently decides to keep trying, and the system as a whole has no way to shed load"),
   ("Fallback", "returns a degraded but correct answer when the dependency is unavailable", "a response instead of a hang", "with no fallback the caller's threads wait, the pool empties, and unrelated requests fail because of a dependency they do not use"),
  ),
 },
}}

VIDEOS = {
 "A service boundary is a data boundary": {
  "id": "la2q1vFA5q0", "title": "Database per Service Pattern in Microservices",
  "channel": "Arpit Bhayani", "length": "20:09", "views": "26K",
  "why": "Twenty minutes on why the data boundary is the real boundary, including the joins you lose and what replaces them. Small channel at 26K views, and it is the clearest argument for the rule this page opens with.",
 },
 "What microservices cost, and when a monolith is right": {
  "id": "sLD1gJ-m-B8", "title": "Everything about Microservices Explained in One Video",
  "channel": "The Architecture Layer", "length": "13:42", "views": "27K",
  "why": "Thirteen minutes on the whole trade: what a split buys, what it costs, and why a modular monolith is often the right answer for a small team. Recent and small at 27K views, and it is the only one here that argues the case against splitting.",
 },
 "Retries and the retry storm": {
  "id": "ZjsWAbPMF0o", "title": "Retry Pattern in Microservices Explained | Spring Retry",
  "channel": "CodeSnippet by Chetan", "length": "20:15", "views": "11K",
  "why": "Twenty minutes implementing the retry pattern with backoff, which is where the parameters that cause a storm get chosen. It does not cover retry budgets, so read the section on this page for the part that stops the storm.",
 },
 "Timeouts, circuit breakers and bulkheads": {
  "id": "rvKKj7JU92g", "title": "Circuit Breaker Pattern Explained: Timeouts, Retries and Fallbacks",
  "channel": "System Design Lab", "length": "36:21", "views": "25K",
  "why": "Thirty six minutes covering the three failure handling patterns together, with the state machine of a breaker drawn out. The longest and most complete of the options, and the only one that puts the timeout and the breaker in the same explanation.",
 },
 "Sagas and compensating transactions": {
  "id": "_UdAj1qbzs4", "title": "How to Implement the Saga Pattern in .NET",
  "channel": "Milan Jovanović", "length": "15:26", "views": "22K",
  "why": "Fifteen minutes building a saga with compensations in code, which makes the difference from a rollback concrete. It is .NET specific and the pattern is not, which its why-line should make clear to a reader.",
 },
 "Synchronous or asynchronous: choosing the call": {
  "id": "KnoTjDjIsAI", "title": "Understanding event driven architecture",
  "channel": "Google Cloud Tech", "length": "4:17", "views": "9.3K",
  "why": "Four minutes on what changes when a call becomes an event, which is the decision this concept is about. Short and from a vendor, and it states the coupling trade off in one diagram.",
 },
 "Observability across services": {
  "id": "XYvQHjWJJTE", "title": "Distributed Tracing in Microservices | System Design",
  "channel": "ByteMonk", "length": "7:01", "views": "60K",
  "why": "Seven minutes on trace ids, spans and propagation, which is the mechanism behind every cross service investigation. 60K views and the most direct explanation of why the id has to travel with the request.",
 },
 "Deploying independently without breaking contracts": {
  "id": "a4KIBU9UgZ4", "title": "API Versioning Explained - Stop Breaking Your Clients",
  "channel": "LearnThatStack", "length": "6:43", "views": "13K",
  "why": "Seven minutes on additive versus breaking changes and when a version is the honest answer, which is the rule this concept is built on. Small channel at 13K views, and it is recent.",
 },
}
