# -*- coding: utf-8 -*-
"""Deep page: Fault tolerance."""

from diagrams import chain, steps

PAGE = {
 "title": "Fault Tolerance",
 "standfirst": "A fault is a part of the system stopping, and fault tolerance is the property that the system keeps its promise anyway. The work is not detecting failure, it is deciding in advance what each failure should cost: which requests wait, which get a degraded answer, and which are refused quickly so everything else stays fast. This page is the mechanisms and the arithmetic behind them.",
 "what": {
  "plain": "Fault tolerance is the set of mechanisms that keep a system inside its promise when a component misbehaves. It is built from four moves: stop waiting on something that is not going to answer, stop calling something that keeps failing, isolate the failure so it cannot consume shared capacity, and answer with something less than the truth when the truth is unavailable. Every one of those is a deliberate loss, which is why the first thing to write down is what the user should get instead.",
  "picture": "A recommendations service starts taking three seconds instead of forty milliseconds. The product page calls it with no timeout, so every request holds a thread for three seconds. Threads run out, the page stops answering, and a service that was slow takes down a page that was fine. Nothing in the page code changed, and the failure travelled through a shared thread pool rather than through the dependency.",
  "aside": "The question that decides most of this page is what the user should see when a dependency is unavailable. If the answer is a cached price, the design is a fallback. If the answer is an error, the design is a fast failure. Both are legitimate, and a system that has not answered that question per dependency has an answer by accident.",
 },
 "why": {
  "problem": "Every dependency fails eventually: a network drops, a database is slow, an external API returns 500s for an hour. Without mechanisms, the first slow dependency becomes a total outage, because the resource that runs out is shared: threads, connections, memory, or the caller's patience. Fault tolerance is what keeps one failure from becoming every failure.",
  "before": "Before distributed systems, fault tolerance was hardware: redundant power supplies, RAID, a standby machine. The change came when the dominant failure became software and networks, where a component can be up and still harmful, and where the failure spreads through retries and shared pools rather than through a single broken part.",
  "aside": "Fault tolerance is not the same as high availability. Availability is a number over time; fault tolerance is what happens in the seconds after a fault. A system can be highly available on average and still take eight minutes to recover from every fault, which is what users remember.",
 },
 "concepts": [
  {"name": "Failure modes, and which ones you can survive",
   "body": "Faults are not one thing. A crash is easy: the process is gone, connections are refused, and detection is fast. A hang is harder: the process is alive, accepts connections, and never answers, so every caller waits. Corruption is harder still, because the system answers and the answer is wrong. Overload is the one that catches teams out, because it is not a failure at all until the retries arrive. Each mode needs a different mechanism: a crash needs redundancy, a hang needs a timeout, corruption needs verification and reconciliation, and overload needs shedding and budgets. Writing down which modes each dependency can present is the first useful step.",
   "code": r"""# failure mode, the symptom, and the mechanism that handles it
# crash        connection refused        redundancy, health checks
# hang         accepted, never answers   timeout, deadline, breaker
# slow         answers late              timeout inside the caller's budget
# corruption   answers wrongly           checksums, reconciliation, sampling
# overload     500s and rising latency   shedding, retry budget, concurrency limit

# the one teams forget: a dependency that is up and answering slowly is not detected as down
# health check: 200 OK      timeout: none      user impact: total""",
   "lang": "bash"},
  {"name": "Timeouts that compose into a budget",
   "body": "A timeout is a local decision, and local decisions do not add up. If a request has 800 milliseconds to spend and calls four dependencies with 500 millisecond timeouts, the worst case is two seconds and the client gave up long ago. The fix is a deadline that travels: the caller sets the budget, every hop subtracts what it has spent, and a hop that cannot finish inside the remaining budget fails immediately instead of working on an answer nobody will read. That last part is the real win, because it stops wasted work from consuming capacity during an incident, which is how a slowdown becomes an outage.",
   "code": r"""# the budget, carried in the context and decremented at every hop
ctx, cancel := context.WithTimeout(ctx, 800*time.Millisecond)
defer cancel()

// inside the handler, before calling a dependency
if dl, ok := ctx.Deadline(); ok && time.Until(dl) < 120*time.Millisecond {
    return ErrTooLate    // do not start work that cannot finish
}

# and the same idea expressed in config, per hop, summing to less than the budget
# edge 800ms -> api 600ms -> pricing 200ms, inventory 200ms, recommendations 150ms""",
   "lang": "go"},
  {"name": "Retries, backoff, jitter and a retry budget",
   "body": "A retry is a bet that a failure was transient, and the bet is often right. The implementation is usually wrong in three ways: it retries things that are not idempotent, it retries without a bound, and it retries on a schedule that every client shares, so the retries arrive in synchronised waves. Exponential backoff with full jitter fixes the synchronisation, a bounded attempt count fixes the pile-up, and a retry budget fixes the case that matters most: when the dependency is broadly failing, every client independently deciding to retry multiplies the load exactly when it cannot be absorbed. A budget makes the decision global, by tracking the ratio of retries to original requests and refusing to retry past a threshold.",
   "code": r"""# full jitter: spread the retries instead of synchronising them
delay = random.uniform(0, min(cap, base * 2 ** attempt))

# a retry budget: stop retrying when the dependency is failing broadly
# retries / requests > 10% over 10s -> stop retrying, fail fast
if budget.exceeded(): return ErrRetryBudgetExhausted

# and never retry what is not safe to repeat
retryable = {503, 502, 504, ConnectionError}
not_retryable = {400, 401, 403, 409, 422}   # the server understood and refused""",
   "lang": "python"},
  {"name": "Circuit breakers and half-open probes",
   "body": "A circuit breaker stops calling a dependency that is failing, so the caller fails fast instead of holding threads for a timeout each time. It has three states: closed, which is normal; open, which refuses calls immediately; and half-open, which lets a small number of probes through to find out whether the dependency has recovered. The details that matter are the thresholds and the recovery policy. A breaker that opens on a single error flaps constantly, and a breaker that stays open for a fixed long interval keeps a healthy dependency out of use. The right shape is a rate over a window to open, a short wait, then a limited number of probes, and a requirement that several succeed before closing again.",
   "code": r"""# three states, and the numbers that decide each transition
closed:    error rate > 50% over 20 requests in 30s   -> open
open:      wait 30s                                   -> half-open
half-open: 5 consecutive successes                    -> closed
           any failure                                -> open, wait again

breaker := gobreaker.NewCircuitBreaker(gobreaker.Settings{
    Name: "recommendations",
    ReadyToTrip: func(c gobreaker.Counts) bool {
        return c.Requests >= 20 && float64(c.TotalFailures)/float64(c.Requests) > 0.5
    },
    Timeout: 30 * time.Second,
})""",
   "lang": "go"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Bulkheads and per-dependency isolation",
  "body": "A bulkhead gives each dependency its own pool of resources, so one slow dependency cannot consume the capacity the others need. Without it, every call draws from one shared pool, and a dependency that starts hanging holds every thread until the pool is empty, which takes down requests that never touch it. The same idea applies to connection pools, to worker pools, and to concurrency limits per dependency. The cost is idle capacity: a pool sized for the worst case of each dependency is larger than a shared pool, and that is the price of containment. The rule that makes it work is that the pool must be small enough to fail fast when full, not large enough to hide the problem.",
   "code": r"""# one pool per dependency, sized to the worst case it should absorb
recs    = newPool("recommendations", size=20,  timeout=150*time.Millisecond)
pricing = newPool("pricing",         size=60,  timeout=200*time.Millisecond)
inventory = newPool("inventory",     size=60,  timeout=200*time.Millisecond)

# a full pool rejects immediately, which is the point
if !pool.TryAcquire() { return ErrPoolFull }   # 503 in microseconds, not a 2s wait

# and the measurement that shows whether the pools are sized right
# pool_wait_seconds{p99} per dependency, and pool_rejected_total""",
   "lang": "go"},
 {"name": "Fallbacks, and when a fallback is lying",
   "body": "A fallback is an answer that is less than the truth but more useful than an error: a cached price, a default recommendation list, a static page, a queued write with a promise to process it later. The failure mode of a fallback is that it answers so plausibly that nobody notices the dependency is down, so the fallback hides an outage for a week and then a customer finds a stale price. Every fallback needs three things: it must be labelled in the response or the logs, it must be counted in a metric, and it must have a bound on how stale it can be. A fallback that serves a cached value from three days ago is not a fallback, it is a bug with good availability.",
   "code": r"""# a fallback that is honest: labelled, counted, bounded
recs, err := recsClient.Get(ctx, id)
if err != nil {
    metrics.Fallback.WithLabelValues("recommendations").Inc()
    recs = cachedRecs(id, maxAge=1*time.Hour)   // empty if older than the bound
    resp.Degraded = []string{"recommendations"}  // the client can see it
}

# and the alarm that turns a silent fallback into a known state
# fallback_rate > 1% for 10 minutes -> page, because a dependency is down""",
   "lang": "go"},
 {"name": "Failure detection and the false positive trade",
   "body": "Every detector is a guess, because a slow node and a dead node look the same from outside. Heartbeats with a fixed timeout guess quickly and wrongly; a phi accrual detector, which learns the normal interval between heartbeats and reports a suspicion level, guesses more slowly and more accurately. The consequence is a trade that cannot be avoided, only chosen: a detector that fires fast will sometimes remove a healthy node, and a detector that fires slowly will sometimes keep a dead one in rotation. The way to make either safe is to ensure a false positive costs availability rather than correctness, which is why fencing matters before a promotion and why a breaker should fail fast rather than fail wrong.",
   "code": r"""# fixed threshold: simple, and wrong at the edges
# 3 missed heartbeats at 1s -> dead    (a GC pause of 3s removes a healthy node)

# phi accrual: learn the interval, report suspicion
# phi = -log10(P(interval >= observed))
# phi > 8 -> suspect, phi > 12 -> dead, tuned per service

# and the safety rule that makes either detector acceptable
# a false positive must cost availability, never correctness:
# fence the old leader before promoting, and fail fast instead of guessing""",
   "lang": "bash"},
 {"name": "Injecting faults on purpose, continuously",
   "body": "A fault tolerance mechanism that has never fired is a hypothesis, and the ones that matter most are the ones nobody has watched in production. Fault injection turns them into facts: kill a dependency, add latency, drop a percentage of responses, and check that the breaker opens, the fallback serves, and the page still renders. The mature version is continuous, a small percentage of real traffic with injected faults, so the mechanisms are exercised constantly rather than during an annual drill. The precondition is that the blast radius is controlled and the rollback is one switch, because an experiment that can take down the system is not an experiment.",
   "code": r"""# toxiproxy: latency and failure injected at the network layer, per dependency
toxiproxy-cli toxic add -t latency -a latency=900 -n slow-recs recommendations
toxiproxy-cli toxic add -t timeout  -a timeout=5000 -n dead-recs recommendations

# and the read that decides whether the mechanism worked
# breaker_state{name="recommendations"} == 1 (open)
# fallback_rate{name="recommendations"} > 0
# page error rate == 0, page p99 < 400ms""",
   "lang": "bash"},
])

PAGE["worked"] = [
 {"title": "The slow dependency that took the page down",
  "problem": "The product page calls five services and normally answers in 200ms. One afternoon it answers in three seconds for every request, including requests that never touch the slow service. The slow service is a recommendations call that went from 40ms to 900ms.",
  "steps": [
   {"text": "Read latency per dependency and per endpoint, because a shared pool makes everything look slow.",
    "code": r"""# p99 by downstream call, one minute buckets
# recommendations  900ms
# pricing           35ms
# inventory         28ms
# page p99        3,100ms   <- and the page fails on calls that never touch recommendations""",
    "lang": "bash"},
   {"text": "Find the shared resource: one pool, one client, five dependencies.",
    "code": r"""client := &http.Client{Transport: &http.Transport{MaxConnsPerHost: 200}}
// recommendations holding 200 connections starves pricing and inventory""",
    "lang": "go"},
   {"text": "Give each dependency its own pool and its own deadline, so one cannot take the others' capacity.",
    "code": r"""recs    := newPool(20, 150*time.Millisecond)
pricing := newPool(60, 200*time.Millisecond)
inventory := newPool(60, 200*time.Millisecond)""",
    "lang": "go"},
   {"text": "Add a breaker and an honest fallback so the optional block disappears instead of holding the page.",
    "code": r"""if breaker.Allow() { recs, err = recsClient.Get(ctx, id) }
if err != nil { recs = nil; resp.Degraded = []string{"recommendations"} }""",
    "lang": "go"},
   {"text": "Verify by injecting the same 900ms and reading the page again.",
    "code": r"""# before: recommendations 900ms -> page p99 3,100ms, all blocks slow
# after:  recommendations 900ms -> page p99 320ms, block absent, breaker open
# and pricing and inventory stay at 30ms throughout""",
    "lang": "bash"}],
  "final": "A shared connection pool turned one slow dependency into a slow page. Per-dependency pools, deadlines and an honest fallback meant a slow recommendations service cost one block of the page instead of the page."},
 {"title": "The retry storm during a routine restart",
  "problem": "A database restart for patching lasts twenty seconds. The service that depends on it does not recover for eleven minutes, and the database is at 100 percent CPU for most of that time even though traffic is normal.",
  "steps": [
   {"text": "Read the request rate the database saw, not the rate the users generated.",
    "code": r"""# 09:41:00  900 rps from the service
# 09:41:20  database restarts
# 09:41:21  6,400 rps   <- every request retried 3 times, with no jitter""",
    "lang": "bash"},
   {"text": "Read the retry configuration, which is where the multiplication happens.",
    "code": r"""retries: 3
backoff: fixed 100ms        # no jitter, so retries arrive in waves
retry_on: [timeout, 500, 503, connection_error]""",
    "lang": "bash"},
   {"text": "Bound the retries with jitter and a budget, so a broad failure stops being multiplied.",
    "code": r"""retries: 2
backoff: exponential, full jitter, cap 400ms
retry_budget: stop when retries exceed 10% of requests over 10s""",
    "lang": "bash"},
   {"text": "Add a breaker in front, so the twenty seconds of downtime are fast failures rather than a queue.",
    "code": r"""breaker := gobreaker.NewCircuitBreaker(gobreaker.Settings{
    Name: "orders-db", Timeout: 10 * time.Second,
    ReadyToTrip: func(c gobreaker.Counts) bool { return c.ConsecutiveFailures > 10 },
})""",
    "lang": "go"},
   {"text": "Verify by restarting the database again under the same load.",
    "code": r"""# before: 20s outage -> 11 minutes of elevated load and 4.1% user errors
# after:  20s outage -> 20s of fast errors, recovery in 8s, user errors 0.6%""",
    "lang": "bash"}],
  "final": "Three fixed retries with no jitter turned a twenty second restart into eleven minutes of overload. Jitter, a retry budget and a breaker made the outage as long as the fault instead of thirty times longer."},
 {"title": "The fallback that hid an outage for nine days",
  "problem": "The pricing service is down for nine days. Nobody notices. On day ten, a customer is quoted a price that no longer exists, and the investigation finds that the product page served a cached fallback the whole time and never alerted.",
  "steps": [
   {"text": "Read the fallback path, which is where the outage became invisible.",
    "code": r"""price, err := pricing.Get(ctx, sku)
if err != nil { price = cache.Get("price:"+sku) }   // no metric, no age bound, no label""",
    "lang": "go"},
   {"text": "Check whether anything measured the fallback, because a silent fallback is an unmonitored outage.",
    "code": r"""# metrics: none. logs: none at warn level. the cache had a 30 day TTL.""",
    "lang": "bash"},
   {"text": "Bound the fallback and label it, so it can only be slightly wrong and visibly degraded.",
    "code": r"""price, ok := cache.Get("price:"+sku)
if !ok || cache.Age("price:"+sku) > 1*time.Hour {
    return ErrPriceUnavailable     // honest failure, not a nine day old price
}
metrics.Fallback.WithLabelValues("pricing").Inc()
resp.Degraded = []string{"price"}""",
    "lang": "go"},
   {"text": "Add the alarm that makes the fallback a known state rather than a hidden one.",
    "code": r"""# alarm: fallback_rate{service="pricing"} > 1% for 10 minutes -> page
# and a dashboard panel of fallback rate per dependency, next to error rate""",
    "lang": "bash"},
   {"text": "Verify by killing the pricing service and reading the alarm and the user-visible behaviour.",
    "code": r"""# pricing down for 10 minutes: alarm fires at minute 10
# page shows an honest 'price unavailable' for affected SKUs, other blocks unaffected
# no stale price served beyond the one hour bound""",
    "lang": "bash"}],
  "final": "A fallback with no metric, no label and no age bound turned a nine day outage into a silent one. A bounded fallback, a degraded flag and an alarm made the same outage visible in ten minutes."},
 {"title": "The breaker that kept a healthy dependency out of use",
  "problem": "A dependency has a bad ten minutes. When it recovers, the caller still refuses to use it for another forty minutes, so the fallback serves stale data long after the dependency is healthy.",
  "steps": [
   {"text": "Read the breaker's state transitions during and after the incident.",
    "code": r"""# 10:00 error rate 60% -> open
# 10:10 dependency healthy, but breaker stays open until 10:50
# one probe per 40 minutes, and a single failure re-opens it""",
    "lang": "bash"},
   {"text": "Read the settings, which are the cause.",
    "code": r"""Timeout: 40 * time.Minute      # open duration, far too long
MaxRequests: 1                 # half-open with one probe, so one unlucky call re-opens
Interval: 0                    # counts never reset""",
    "lang": "go"},
   {"text": "Set an open duration tied to the dependency's recovery behaviour, not to a round number.",
    "code": r"""Timeout: 10 * time.Second       # try again soon, the probe is cheap
MaxRequests: 5                  # half-open with several probes
Interval: 30 * time.Second      # reset counts in the closed state
ReadyToTrip: consecutive failures > 20   # not a rate over a tiny sample""",
    "lang": "go"},
   {"text": "Make the probe cheap and separate from real traffic, so recovery is detected without risk.",
    "code": r"""# a synthetic read against a known key, once every 5s while open
# and a metric: breaker_state per dependency, so the transition is visible""",
    "lang": "bash"},
   {"text": "Verify with the same incident: fail the dependency for ten minutes and measure recovery.",
    "code": r"""# before: dependency healthy at 10:10, caller recovered at 10:50
# after:  dependency healthy at 10:10, caller recovered at 10:10:12""",
    "lang": "bash"}],
  "final": "A forty minute open duration and a single half-open probe kept a healthy dependency out of use for forty minutes after it recovered. Shorter opens, several probes and a cheap synthetic check made recovery detection take seconds."},
]

PAGE["mistakes"] = [
 {"title": "Calling a dependency with no timeout",
  "wrong": "The client uses the library default, which is no timeout, and a dependency that hangs holds a thread until the client gives up.",
  "right": "Every outbound call carries a deadline derived from the request's remaining budget, and a hop that cannot finish inside it fails immediately.",
  "why": "A hang is not detected by anything except a timeout, so a dependency that accepts connections and never answers consumes capacity until the caller runs out of threads. You catch it by plotting pool utilisation against dependency latency: utilisation at 100 percent with a dependency at 900ms is the signature."},
 {"title": "Retrying without a budget or jitter",
  "wrong": "Three retries with a fixed 100ms backoff on every error, because retrying is what reliable clients do.",
  "right": "Bounded attempts, exponential backoff with full jitter, and a retry budget that stops retrying when the dependency is failing broadly.",
  "why": "Every client retrying independently multiplies load at the moment the dependency can least take it, and a fixed backoff makes the retries arrive in synchronised waves. You catch it by comparing the request rate the dependency sees with the rate users generated, and by reading the retry ratio metric."},
 {"title": "One shared pool for every dependency",
  "wrong": "All outbound calls draw from one connection pool or one worker pool, because that is the default and it is simpler.",
  "right": "A pool per dependency, small enough to fail fast when full, with its own deadline, so one slow dependency cannot take the capacity the others need.",
  "why": "A shared pool means a slow dependency's queue becomes every dependency's queue, so requests that never touch it fail too. You catch it by reading per-dependency pool wait and rejection counts, and by noticing that the failing endpoints do not match the failing dependency."},
 {"title": "A fallback that hides the outage",
  "wrong": "On error, serve the cached value, with no metric, no label in the response and no bound on the age.",
  "right": "A bounded fallback that is labelled in the response, counted in a metric, and alarmed when the rate rises above a threshold.",
  "why": "A fallback that answers plausibly turns a dependency outage into a silent data problem, and the first person to notice is a customer with a stale price. You catch it by alarming on fallback rate per dependency and by bounding the age of anything a fallback may serve."},
 {"title": "A breaker configured to stay open",
  "wrong": "Open for forty minutes with a single half-open probe, so one unlucky call re-opens it and a healthy dependency stays out of use.",
  "right": "A short open duration, several probes in half-open, a reset interval, and a synthetic check that detects recovery without risking real traffic.",
  "why": "The recovery half of a breaker is used far less than the trip half, so it is usually the half nobody tested, and it keeps a healthy dependency out of use long after an incident ends. You catch it by reading breaker_state over time and comparing the dependency's recovery with the caller's."},
]

PAGE["interview"] = [
 {"q": "What is the difference between a fault and a failure?",
  "a": "A fault is a component misbehaving: a crashed process, a slow disk, a dropped packet. A failure is the system no longer meeting its promise to the user. Fault tolerance is the set of mechanisms that stop a fault becoming a failure, which is why the design question is not how to prevent faults but what each fault should cost the user."},
 {"q": "Why is a hang worse than a crash?",
  "a": "A crash is visible and cheap: connections are refused, detection is immediate, and a retry or a failover fixes it. A hang looks healthy from outside, so the caller waits, and the resource that runs out is the caller's threads or connections. That is how one hung dependency takes down a service that was otherwise fine, and it is why timeouts are the first mechanism to add."},
 {"q": "How do timeouts compose across several hops?",
  "a": "They do not, unless you make them. A deadline travels with the request, each hop subtracts what it has spent, and a hop that cannot finish inside the remaining budget fails immediately instead of starting work nobody will read. Without that, four hops with 500ms timeouts give a two second worst case behind an 800ms budget, and the wasted work is what turns a slowdown into an outage."},
 {"q": "What does a retry budget do that a retry limit does not?",
  "a": "A retry limit is per request, so every client independently decides to retry, and the total retry volume scales with the number of clients. A budget is global: it tracks the ratio of retries to original requests and stops retrying when that ratio is high, which is exactly the situation where retries make things worse. The limit bounds one caller; the budget protects the dependency."},
 {"q": "Explain the three states of a circuit breaker.",
  "a": "Closed is normal, with calls passing and failures counted. Open refuses calls immediately, so the caller fails fast instead of waiting on a timeout, and it lasts for a configured interval. Half-open lets a small number of probes through: if they succeed the breaker closes, and if any fails it reopens. The configuration that matters is the trip condition, the open duration, and how many successes it takes to close again."},
 {"q": "What is a bulkhead and what does it cost?",
  "a": "A bulkhead gives each dependency its own pool of threads or connections so one failing dependency cannot consume the capacity the others need. The cost is idle capacity, because pools sized for each dependency's worst case are larger in total than one shared pool. The rule is that a pool should be small enough to reject quickly when full, because a large pool turns a failure into a queue."},
 {"q": "When is a fallback the wrong answer?",
  "a": "When a wrong answer is worse than no answer, which is true for balances, prices at checkout, and anything that commits money. A fallback is right for content that can be slightly stale and clearly marked as degraded. The test is what the user would do differently if they knew the answer was stale: if they would act on it and be harmed, the honest error is better."},
 {"q": "How do you detect a failed node without false positives?",
  "a": "You cannot eliminate them, because a slow node and a dead node are indistinguishable from outside. So you choose the trade: a fixed threshold fails fast and removes healthy nodes during GC pauses, and a phi accrual detector learns the normal heartbeat interval and reports suspicion instead of a binary. Either way, the safety rule is that a false positive must cost availability, not correctness, which is why fencing comes before promotion."},
 {"q": "What would you do first to make a service survive a dependency outage?",
  "a": "Decide what the user should get for each dependency: a cached value, a degraded block, or an honest error. Then put a deadline on the call inside the request budget, isolate it in its own pool, add a breaker so the failure is fast, and make the fallback labelled, counted and bounded. That order matters, because a fallback without isolation still exhausts the caller's capacity."},
 {"q": "How do you know the mechanisms actually work?",
  "a": "By injecting the fault and watching the mechanism, not the metric it produces. Kill the dependency, add latency, drop responses, and check that the breaker opens, the pool rejects rather than queues, the fallback serves within its bound, and the page still renders. A mechanism that has never fired in production is a hypothesis, and the ones that matter most are usually the ones nobody has watched."},
]

PAGE["practice"] = [
 {"task": "Take one endpoint with three dependencies and give each one a deadline that sums to less than the request budget, then break one and confirm the others stay fast.",
  "good": "You can show the deadline arithmetic per hop and a measured p99 for each block with one dependency at 900ms. The endpoint still returns 200, and the slow dependency's block is missing rather than holding the page."},
 {"task": "Put a retry budget in front of one dependency, then fail it for twenty seconds under load and compare the request rate it sees with the rate users generated.",
  "good": "The multiplier is bounded, the recovery is measured in seconds rather than minutes, and you can point at the retry ratio metric crossing its threshold and stopping the retries."},
 {"task": "Configure a breaker with a short open duration and several half-open probes, then fail a dependency for ten minutes and measure how long after recovery the caller starts using it again.",
  "good": "Recovery detection is seconds, not tens of minutes, and you have a graph of breaker state against dependency health showing the two lines meeting. You also found what happens when a single probe fails and the breaker reopens."},
]

PAGE["next"] = [
 ["Google SRE Book: handling overload and client-side throttling", "https://sre.google/sre-book/handling-overload/"],
 ["AWS builders library: timeouts, retries and backoff with jitter", "https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/"],
 ["Microsoft: circuit breaker pattern", "https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker"],
 ["Toxiproxy: inject latency and failures into a test environment", "https://github.com/Shopify/toxiproxy"],
]

COMPANY = [
 {"title": "A travel platform that stopped one dependency taking the page",
  "context": "A travel search page calling seven services, all through one shared HTTP client with no per-call timeout. A hotel availability provider began returning responses in three seconds instead of eighty milliseconds, and the page went from 300ms to unusable for everyone, including users searching flights only. The work after the incident was less about the provider and more about the fact that nothing isolated it.",
  "flow": [
   {"step": "Read latency per dependency and per endpoint, because the failing endpoints do not match the failing dependency.",
    "code": r"""# p99 by dependency: availability 3,100ms, others 40-90ms
# p99 by endpoint: /search/flights 2,900ms (does not call availability)"""},
   {"step": "Find the shared resource, which is the thing that connects the two.",
    "code": r"""# one http.Client, MaxConnsPerHost 100, no timeout
# availability holding 100 connections starves every other call"""},
   {"step": "Give each dependency a pool, a deadline inside the request budget, and a breaker.",
    "code": r"""availability := newPool(15, 200*time.Millisecond)
flights      := newPool(50, 250*time.Millisecond)
// and a breaker per dependency, opening on 50% errors over 20 requests"""},
   {"step": "Decide what the page shows when availability is unavailable, and label it.",
    "code": r"""if err != nil { hotels = cachedHotels(maxAge=30*time.Minute); resp.Degraded = append(resp.Degraded,"hotels") }"""},
   {"step": "Inject the same latency and confirm the rest of the page is unaffected.",
    "code": r"""# availability at 3s: page p99 340ms, hotels block shows cached results labelled degraded
# flights p99 unchanged at 210ms, breaker open after 20 requests, fallback rate 100%"""},
  ],
  "failures": [
   {"what": "Every dependency shared one HTTP client with no per-call timeout.",
    "why": "A provider that answered in three seconds held connections that other calls needed, so endpoints that never touched it became slow, and the incident looked like a general slowdown.",
    "fix": "Per-dependency pools with explicit sizes and deadlines, and a breaker per dependency so a failing provider stops receiving calls."},
   {"what": "The availability call had no deadline at all.",
    "why": "The provider's own timeout was longer than the page's budget, so every slow response was work nobody would ever read, and the request was abandoned with the connection still open.",
    "fix": "A 200ms deadline derived from the remaining request budget, and a check that refuses to start a call that cannot finish inside it."},
   {"what": "The page returned an error when hotels were unavailable, rather than the flights it could answer.",
    "why": "There was no fallback and no degraded path, so one optional block took the whole response down, which turned a partial degradation into a visible failure.",
    "fix": "A bounded cached fallback per block, labelled in the response, counted in a metric and alarmed above 1%."},
  ],
  "question": "How did you decide which blocks could degrade? By asking, per block, whether the user could complete their task without it. Flights could, hotels could with a caveat, and payment could not, which is why payment kept a hard dependency and an honest error."},
 {"title": "A payments API that survived its provider's worst hour",
  "context": "A payments API calling a card processor that had a partial outage for fifty minutes, returning 500s for one card network and succeeding for others. The API had retries with no budget, no breaker, and no per-network isolation, so a partial outage at the provider became a total outage for the merchant.",
  "flow": [
   {"step": "Read the error rate by card network at the provider, which is the fact that makes it partial.",
    "code": r"""# visa 2% errors, mastercard 94% errors, amex 1% errors
# the API treated all of them as one dependency and failed all of them"""},
   {"step": "Split the call path per network, so a failure in one does not consume the capacity of the others.",
    "code": r"""mc := newPool("processor-mc", 30, 900*time.Millisecond)
visa := newPool("processor-visa", 30, 900*time.Millisecond)"""},
   {"step": "Replace fixed retries with a bounded attempt count, jitter and a budget per network.",
    "code": r"""retries: 2, backoff: exponential full jitter cap 500ms
budget: stop when retries > 10% of requests over 10s, per network"""},
   {"step": "Add a breaker per network, so a failing network fails fast and the others keep working.",
    "code": r"""# breaker opens per network on 50% errors over 20 requests, 10s open, 5 probes"""},
   {"step": "Verify by simulating a partial outage: 95% errors on one network only.",
    "code": r"""# before: merchant error rate 96%, all networks failing
# after:  merchant error rate 31% (the mastercard share), visa and amex unaffected
# and the fallback path offered an alternate network where the card allowed it"""},
  ],
  "failures": [
   {"what": "All card networks went through one client with one breaker and one retry policy.",
    "why": "A partial outage at the provider looked total to the merchant, because the failing network's timeouts and retries consumed the shared capacity and tripped the single breaker.",
    "fix": "Per-network pools, breakers and retry budgets, so the blast radius matched the provider's actual failure."},
   {"what": "Retries were unbounded in practice because the client retried on every 500.",
    "why": "During the outage the provider received roughly four times the original request volume on the failing network, which extended the outage by its own load.",
    "fix": "Two attempts with full jitter and a budget that stops retrying when the network is broadly failing."},
   {"what": "The merchant-facing error said only that payment failed.",
    "why": "Support could not tell a card decline from a provider outage, so merchants retried manually and created duplicate authorisations.",
    "fix": "Errors now carry a class, and the outage class returns a retryable code with guidance, while declines stay final."},
  ],
  "question": "Why not fail over to a second processor entirely? Because card network routing and pricing make a second processor a contract and compliance project, not a config change. Isolating the failing network and being honest about the rest was the change that was available in the hour."},
]

PROJECTS = [
 {"title": "Put a deadline and a budget on one call path",
  "brief": "Take an endpoint with several dependencies, give each a deadline that sums to less than the request budget, and add a check that refuses to start work which cannot finish. Then break one dependency and measure what the user sees.",
  "time": "An evening",
  "stack": "Any HTTP service, a load generator, and toxiproxy or a similar fault injector",
  "steps": [
   {"text": "Write the budget arithmetic per hop before changing code.",
    "code": r"""# edge 800ms -> api 600ms -> pricing 200ms, inventory 200ms, recs 150ms"""},
   {"text": "Propagate the deadline and refuse work that cannot finish.",
    "code": r"""if time.Until(dl) < 120*time.Millisecond { return ErrTooLate }"""},
   {"text": "Inject 900ms on one dependency and read every block separately.",
    "code": r"""# the slow block must be missing or degraded, the others unchanged"""},
   {"text": "Compare the wasted work before and after.",
    "code": r"""# spans started after the deadline: before 1,840/min, after 0"""},
  ],
  "done": ["A written budget per hop that sums to less than the request budget",
           "A measured p99 per block with one dependency at 900ms",
           "Zero work started after the deadline, shown by spans or logs",
           "An honest degraded response rather than a timeout for the user"],
  "learn": "A deadline is only useful if it propagates, and the biggest win is the work you stop doing rather than the request you stop waiting for."},
 {"title": "Build a breaker and watch it recover",
  "brief": "Add a circuit breaker to one dependency, fail it for ten minutes, and record every state transition and the time from dependency recovery to the caller using it again.",
  "time": "An evening",
  "stack": "Any breaker library or a small hand-written one, a fault injector, and a metrics store",
  "steps": [
   {"text": "Configure trip conditions on a rate over a window, not on a single error.",
    "code": r"""open when error rate > 50% over 20 requests in 30s"""},
   {"text": "Configure recovery: short open duration, several half-open probes, a reset interval.",
    "code": r"""open 10s, 5 probes, reset counts every 30s"""},
   {"text": "Fail the dependency and record the transitions with timestamps.",
    "code": r"""# closed 10:00:00 -> open 10:00:14 -> half-open 10:00:24 -> closed 10:00:26"""},
   {"text": "Compare recovery time against the dependency actually being healthy.",
    "code": r"""# dependency healthy at 10:10:00, caller recovered at 10:10:12"""},
  ],
  "done": ["A graph of breaker state against dependency health, with the two lines meeting",
           "A measured recovery lag of seconds rather than minutes",
           "A test for the case where a single half-open probe fails",
           "An alarm on breaker state so an open breaker is a known state, not a silent one"],
  "learn": "The recovery half of a breaker is the half nobody tests, and it is the half that keeps a healthy dependency out of use."},
 {"title": "Isolate a dependency with a bulkhead",
  "brief": "Take a service where all outbound calls share one pool, give each dependency its own pool sized to fail fast, and measure the blast radius of one slow dependency before and after.",
  "time": "An evening",
  "stack": "Any service with outbound calls, a load generator, and a way to add latency",
  "steps": [
   {"text": "Measure the shared-pool blast radius: add latency to one dependency and read every endpoint.",
    "code": r"""# p99 for endpoints that never call it rises from 200ms to 2,900ms"""},
   {"text": "Split the pools per dependency with explicit sizes.",
    "code": r"""recs 20, pricing 60, inventory 60, each with its own deadline"""},
   {"text": "Make a full pool reject immediately rather than queue.",
    "code": r"""if !pool.TryAcquire() { return ErrPoolFull }   # 503 in microseconds"""},
   {"text": "Repeat the same latency injection and compare.",
    "code": r"""# the affected block degrades, everything else stays within 10% of baseline"""},
  ],
  "done": ["A measured blast radius before and after, per endpoint",
           "Pool sizes written down with the worst case each is meant to absorb",
           "A rejection path that returns fast and is counted",
           "An alarm on pool rejection and pool wait, not only on dependency latency"],
  "learn": "A shared pool makes one dependency's queue everybody's queue, and isolation is a sizing decision rather than a library."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "Circuit breakers and half-open probes": {
  "svg": chain([
   {"t": "Caller", "s": "wants a result from a dependency", "f": "fails here: with no breaker every call waits out the full timeout"},
   {"t": "Closed", "s": "calls pass, failures are counted", "f": "fails here: a trip condition on a single error opens the breaker on noise"},
   {"t": "Open", "s": "calls are refused immediately", "f": "fails here: a long open duration keeps a healthy dependency out of use"},
   {"t": "Half-open", "s": "a few probes test whether it recovered", "f": "fails here: one probe means one unlucky call re-opens it"},
   {"t": "Dependency", "s": "recovers, or keeps failing", "f": "fails here: nothing measures recovery except the probe"},
   {"t": "Back to closed", "s": "normal traffic resumes", "f": "fails here: without a reset interval, old counts re-trip it immediately"},
  ]),
  "caption": "The three states, and the configuration mistake that lives in each one.",
  "steps": steps(
   ("Caller", "needs a result and has a budget to spend", "a request, and a deadline", "without a breaker every call waits out its timeout, so a failing dependency converts the caller's threads into waiters until the pool is empty"),
   ("Closed", "passes calls through and counts failures", "requests, and a rolling count of outcomes", "a trip condition based on one error or a tiny sample opens on noise, which makes the breaker itself a source of instability"),
   ("Open", "refuses calls without touching the dependency", "an immediate error, in microseconds", "the open duration is a guess about recovery time, and a long one keeps a healthy dependency out of use long after the incident ended"),
   ("Half-open", "lets a small number of probes through", "a few requests, whose outcomes decide the next state", "a single probe means one unlucky call re-opens the breaker, so recovery is detected slowly and by chance rather than by design"),
   ("Dependency", "either recovered or still failing", "responses, or timeouts, depending on its state", "nothing observes its recovery except the probes, so a breaker with no probes is a breaker that stays open until a human intervenes"),
   ("Back to closed", "returns the dependency to normal use", "normal traffic, and a fresh count", "without a reset interval the old failure counts are still there, so the breaker re-trips on the first new error and never settles"),
  ),
 },
 "Timeouts that compose into a budget": {
  "svg": chain([
   {"t": "User request", "s": "has 800ms before the user gives up", "f": "fails here: nobody writes the budget down, so every hop invents its own"},
   {"t": "Edge", "s": "sets the deadline and passes it down", "f": "fails here: a deadline that is not propagated is a local guess"},
   {"t": "API hop", "s": "spends 100ms, has 700 left", "f": "fails here: it calls three dependencies in sequence with 500ms each"},
   {"t": "Dependency calls", "s": "run in parallel with 200ms deadlines", "f": "fails here: a call with a longer timeout than the budget does work nobody reads"},
   {"t": "Late hop", "s": "sees 120ms left and refuses to start", "f": "fails here: without the check it starts work that will be abandoned"},
   {"t": "Response", "s": "arrives inside the budget, or fails fast", "f": "fails here: the worst case is the sum of the timeouts, not the budget"},
  ]),
  "caption": "How a budget stays a budget across four hops, and where the arithmetic usually breaks.",
  "steps": steps(
   ("User request", "carries the only budget that matters, the user's patience", "a request, and an implicit deadline", "if nobody writes the budget down, each hop picks a timeout that feels safe and the total exceeds what the user will wait"),
   ("Edge", "sets a deadline and propagates it", "a deadline in the request context", "a deadline that stays at the edge is a local guess, and every hop below it behaves as if it has unlimited time"),
   ("API hop", "does its own work and calls dependencies within what remains", "the remaining budget, after its own processing", "calling dependencies in sequence with per-call timeouts that exceed the remaining budget makes the worst case the sum, not the budget"),
   ("Dependency calls", "run with deadlines derived from what is left", "parallel calls, each with a share of the remaining time", "a call whose timeout is longer than the budget keeps working after the user has gone, holding connections that the next request needs"),
   ("Late hop", "checks the remaining time before starting work", "a refusal, in microseconds", "without the check the hop starts a query or an external call that nobody will read, which is the wasted load that turns a slowdown into an outage"),
   ("Response", "returns inside the budget or fails fast", "a response, or an honest error", "when the arithmetic is wrong the visible behaviour is a timeout at the edge and full load on every dependency, which looks like a capacity problem and is a budget problem"),
  ),
 },
}}

VIDEOS = {
 "Failure modes, and which ones you can survive": {
  "id": "2nn3Th2dKKY", "title": "Learn Everything About Timeouts, Retry Budgets & Idempotency",
  "channel": "Think in Models", "length": "23:43", "views": "4K",
  "why": "Twenty three minutes on the toolkit that handles each failure mode: what a timeout is for, what a budget stops, and why a retry needs idempotency. It covers the mechanisms rather than the failure taxonomy, so read this page for which mode needs which."},
 "Timeouts that compose into a budget": {
  "id": "rvKKj7JU92g", "title": "Circuit Breaker Pattern Explained: Timeouts, Retries and Fallbacks",
  "channel": "System Design Lab", "length": "36:21", "views": "24.7K",
  "why": "Thirty six minutes that treat the timeout as one part of a system rather than a config value, which is the point of a budget. It goes through the three mechanisms together, so you can see how they combine."},
 "Retries, backoff, jitter and a retry budget": {
  "id": "igUE4q93DtY", "title": "Exponential Backoff and Jitter, Explained (AWS Retries)",
  "channel": "Manoj Fernando", "length": "6:57", "views": "773",
  "why": "Seven minutes on why jitter exists and what it does to synchronised retry waves, which is the failure this concept describes. Small channel at 773 views, and the explanation is direct."},
 "Circuit breakers and half-open probes": {
  "id": "ADHcBxEXvFA", "title": "Circuit Breaker Pattern - Fault Tolerant Microservices",
  "channel": "Defog Tech", "length": "12:19", "views": "202.7K",
  "why": "Twelve minutes with the three states drawn and the transition conditions named, which is what you need before choosing thresholds. The clearest of the breaker videos here and the largest audience."},
 "Bulkheads and per-dependency isolation": {
  "id": "R2FT5edyKOg", "title": "Bulkhead Pattern - Fault Tolerant Microservices",
  "channel": "Defog Tech", "length": "8:42", "views": "61K",
  "why": "Eight minutes on isolating a dependency so its failure cannot consume shared capacity, from the same channel as the breaker video. It shows the pool-per-dependency idea with the failure it prevents."},
 "Fallbacks, and when a fallback is lying": {
  "id": "Z3r5A27IEsk", "title": "Circuit Breaker Pattern in Microservices | Resilience4j Circuit Breaker Explained",
  "channel": "CodeSnippet by Chetan", "length": "24:38", "views": "19.8K",
  "why": "Twenty four minutes with Resilience4j running, which is where a fallback is actually wired up in a Java service. It is breaker-first, so the rules about labelling and bounding a fallback come from this page rather than from the video."},
 "Failure detection and the false positive trade": {
  "id": "8tQHP5JNf3k", "title": "Circuit Breaker Pattern Explained | System Design, Microservices & Real-Life Example",
  "channel": "Mohit Chhabra", "length": "1:10:58", "views": "728",
  "why": "Seventy minutes on detection and the decisions that follow it, which is the closest thing here to the false positive trade. Very small channel at 728 views, so treat it as a long walkthrough rather than a reference."},
 "Injecting faults on purpose, continuously": {
  "id": "NxQrTGGO-Tc", "title": "Chaos Engineering Explained: How to Build Failure-Resilient Systems",
  "channel": "Harness", "length": "9:46", "views": "2.5K",
  "why": "Ten minutes on injecting failure deliberately so the mechanisms are exercised before an incident does it for you. Small channel at 2.5K views, and a clear statement of why a mechanism that has never fired is a hypothesis."},
}
