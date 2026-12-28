# -*- coding: utf-8 -*-
"""Deep page: Fault tolerance."""

PAGE = {
    'title': 'Fault Tolerance',
    'standfirst': 'A fault is a part of the system stopping, and fault tolerance is the property that the system keeps its promise anyway. The work is not detecting failure, it is deciding in advance what each failure should cost: which requests wait, which get a degraded answer, and which are refused quickly so everything else stays fast. This page is the mechanisms and the arithmetic behind them.',
    'what': {
     'plain': 'Fault tolerance is the set of mechanisms that keep a system inside its promise when a component misbehaves. It is built from four moves: stop waiting on something that is not going to answer, stop calling something that keeps failing, isolate the failure so it cannot consume shared capacity, and answer with something less than the truth when the truth is unavailable. Every one of those is a deliberate loss, which is why the first thing to write down is what the user should get instead.',
     'picture': 'A recommendations service starts taking three seconds instead of forty milliseconds. The product page calls it with no timeout, so every request holds a thread for three seconds. Threads run out, the page stops answering, and a service that was slow takes down a page that was fine. Nothing in the page code changed, and the failure travelled through a shared thread pool rather than through the dependency.',
     'aside': 'The question that decides most of this page is what the user should see when a dependency is unavailable. If the answer is a cached price, the design is a fallback. If the answer is an error, the design is a fast failure. Both are legitimate, and a system that has not answered that question per dependency has an answer by accident.',
    },
    'why': {
     'problem': "Every dependency fails eventually: a network drops, a database is slow, an external API returns 500s for an hour. Without mechanisms, the first slow dependency becomes a total outage, because the resource that runs out is shared: threads, connections, memory, or the caller's patience. Fault tolerance is what keeps one failure from becoming every failure.",
     'before': 'Before distributed systems, fault tolerance was hardware: redundant power supplies, RAID, a standby machine. The change came when the dominant failure became software and networks, where a component can be up and still harmful, and where the failure spreads through retries and shared pools rather than through a single broken part.',
     'aside': 'Fault tolerance is not the same as high availability. Availability is a number over time; fault tolerance is what happens in the seconds after a fault. A system can be highly available on average and still take eight minutes to recover from every fault, which is what users remember.',
    },
    'concepts': [
     {
      'name': 'Failure modes, and which ones you can survive',
      'body': 'Faults are not one thing. A crash is easy: the process is gone, connections are refused, and detection is fast. A hang is harder: the process is alive, accepts connections, and never answers, so every caller waits. Corruption is harder still, because the system answers and the answer is wrong. Overload is the one that catches teams out, because it is not a failure at all until the retries arrive. Each mode needs a different mechanism: a crash needs redundancy, a hang needs a timeout, corruption needs verification and reconciliation, and overload needs shedding and budgets. Worked example: a database that accepts connections but answers in 30 seconds presents as a hang, so a retry with no timeout triples the queue, which turns it into overload, which the retries make permanent; the same fault with a 200 ms deadline and a bounded retry fails fast and recovers when the database does. Writing down which modes each dependency can present is the first useful step, because it decides which mechanism you need where. The mistake is building one mechanism, usually retries, and treating it as fault tolerance for every mode.',
      'code': '''# failure mode, the symptom, and the mechanism that handles it
# crash        connection refused        redundancy, health checks
# hang         accepted, never answers   timeout, deadline, breaker
# slow         answers late              timeout inside the caller's budget
# corruption   answers wrongly           checksums, reconciliation, sampling
# overload     500s and rising latency   shedding, retry budget, concurrency limit

# the one teams forget: a dependency that is up and answering slowly is not detected as down
# health check: 200 OK      timeout: none      user impact: total''',
      'lang': 'bash',
     },
     {
      'name': 'Timeouts that compose into a budget',
      'body': 'A timeout is a local decision, and local decisions do not add up. If a request has 800 milliseconds to spend and calls four dependencies with 500 millisecond timeouts, the worst case is two seconds and the client gave up long ago. The fix is a deadline that travels: the caller sets the budget, every hop subtracts what it has spent, and a hop that cannot finish inside the remaining budget fails immediately instead of working on an answer nobody will read. Worked example: a gateway with an 800 ms budget calls a service that has already spent 600 ms; the service passes 200 ms on to its own dependency, which refuses the call rather than starting a 500 ms query, and the client gets a fast failure it can act on instead of a timeout it cannot. That last part is the real win, because it stops wasted work from consuming capacity during an incident, which is how a slowdown becomes an outage. The mistake is a fixed timeout at every hop with no deadline propagation, which is the configuration that guarantees the deepest dependency is still working after everyone has given up.',
      'code': '''# the budget, carried in the context and decremented at every hop
ctx, cancel := context.WithTimeout(ctx, 800*time.Millisecond)
defer cancel()

// inside the handler, before calling a dependency
if dl, ok := ctx.Deadline(); ok && time.Until(dl) < 120*time.Millisecond {
    return ErrTooLate    // do not start work that cannot finish
}

# and the same idea expressed in config, per hop, summing to less than the budget
# edge 800ms -> api 600ms -> pricing 200ms, inventory 200ms, recommendations 150ms''',
      'lang': 'go',
     },
     {
      'name': 'Retries, backoff, jitter and a retry budget',
      'body': 'A retry is a bet that a failure was transient, and the bet is often right. The implementation is usually wrong in three ways: it retries things that are not idempotent, it retries without a bound, and it retries on a schedule that every client shares, so the retries arrive in synchronised waves. Exponential backoff with full jitter fixes the synchronisation, a bounded attempt count fixes the pile-up, and a retry budget fixes the case that matters most: when the dependency is broadly failing, every client independently deciding to retry multiplies the load exactly when it cannot be absorbed. Worked example: a dependency at 50 percent error with three retries per request and no jitter turns a manageable failure into a 3.5 times load spike delivered in synchronised bursts; the same client with full jitter and a 10 percent retry budget sends 1.1 times the load spread evenly, and the dependency recovers on its own. A budget makes the decision global, by tracking the ratio of retries to original requests and refusing to retry past a threshold. The mistakes are retrying a POST without an idempotency key, and retrying a 400, which will fail identically every time.',
      'code': '''# full jitter: spread the retries instead of synchronising them
delay = random.uniform(0, min(cap, base * 2 ** attempt))

# a retry budget: stop retrying when the dependency is failing broadly
# retries / requests > 10% over 10s -> stop retrying, fail fast
if budget.exceeded(): return ErrRetryBudgetExhausted

# and never retry what is not safe to repeat
retryable = {503, 502, 504, ConnectionError}
not_retryable = {400, 401, 403, 409, 422}   # the server understood and refused''',
      'lang': 'python',
     },
     {
      'name': 'Circuit breakers and half-open probes',
      'body': 'A circuit breaker stops calling a dependency that is failing, so the caller fails fast instead of holding threads for a timeout each time. It has three states: closed, which is normal; open, which refuses calls immediately; and half-open, which lets a small number of probes through to find out whether the dependency has recovered. The details that matter are the thresholds and the recovery policy. A breaker that opens on a single error flaps constantly, and a breaker that stays open for a fixed long interval keeps a healthy dependency out of use. Worked example: a breaker that opens when the error rate over the last 20 requests passes 50 percent, stays open for five seconds, then allows three probes and closes only if all three succeed, converts a ten second dependency outage into ten seconds of fast failures plus five of probing, instead of ten seconds of held connections that then cause a queue. The right shape is a rate over a window to open, a short wait, then a limited number of probes, and a requirement that several succeed before closing again. The mistake is counting every error, including the 404s that mean the dependency is working perfectly.',
      'code': '''# three states, and the numbers that decide each transition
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
})''',
      'lang': 'go',
     },
     {
      'name': 'Bulkheads and per-dependency isolation',
      'body': 'A bulkhead gives each dependency its own pool of resources, so one slow dependency cannot consume the capacity the others need. Without it, every call draws from one shared pool, and a dependency that starts hanging holds every thread until the pool is empty, which takes down requests that never touch it. The same idea applies to connection pools, to worker pools, and to concurrency limits per dependency. Worked example: a service with 200 shared workers where the recommendation call starts taking 30 seconds fills all 200 in under a minute, and the checkout endpoint, which does not call recommendations at all, stops serving; with a 40-worker pool for recommendations and a queue that rejects past 100, checkout keeps working and recommendations degrade on their own. The cost is idle capacity: a pool sized for the worst case of each dependency is larger than a shared pool, and that is the price of containment. The rule that makes it work is that the pool must be small enough to fail fast when full, not large enough to hide the problem. The mistake is a bulkhead with an unbounded queue, which just moves the wait.',
      'code': '''# one pool per dependency, sized to the worst case it should absorb
recs    = newPool("recommendations", size=20,  timeout=150*time.Millisecond)
pricing = newPool("pricing",         size=60,  timeout=200*time.Millisecond)
inventory = newPool("inventory",     size=60,  timeout=200*time.Millisecond)

# a full pool rejects immediately, which is the point
if !pool.TryAcquire() { return ErrPoolFull }   # 503 in microseconds, not a 2s wait

# and the measurement that shows whether the pools are sized right
# pool_wait_seconds{p99} per dependency, and pool_rejected_total''',
      'lang': 'go',
     },
     {
      'name': 'Fallbacks, and when a fallback is lying',
      'body': 'A fallback is an answer that is less than the truth but more useful than an error: a cached price, a default recommendation list, a static page, a queued write with a promise to process it later. The failure mode of a fallback is that it answers so plausibly that nobody notices the dependency is down, so the fallback hides an outage for a week and then a customer finds a stale price. Worked example: a product page that falls back to a cached price keeps rendering during an outage, which is good, and serves a price from six days ago during a sale, which is a refund and a complaint; the same fallback with a `stale: true` field and a 15 minute bound is a degradation a client can display honestly. Every fallback needs three things: it must be labelled in the response or the logs, it must be counted in a metric, and it must have a bound on how stale it can be. A fallback that serves a cached value from three days ago is not a fallback, it is a bug with good availability. The mistake is a fallback for a write path that reports success, which turns a failed order into a silent one.',
      'code': '''# a fallback that is honest: labelled, counted, bounded
recs, err := recsClient.Get(ctx, id)
if err != nil {
    metrics.Fallback.WithLabelValues("recommendations").Inc()
    recs = cachedRecs(id, maxAge=1*time.Hour)   // empty if older than the bound
    resp.Degraded = []string{"recommendations"}  // the client can see it
}

# and the alarm that turns a silent fallback into a known state
# fallback_rate > 1% for 10 minutes -> page, because a dependency is down''',
      'lang': 'go',
     },
     {
      'name': 'Failure detection and the false positive trade',
      'body': 'Every detector is a guess, because a slow node and a dead node look the same from outside. Heartbeats with a fixed timeout guess quickly and wrongly; a phi accrual detector, which learns the normal interval between heartbeats and reports a suspicion level, guesses more slowly and more accurately. The consequence is a trade that cannot be avoided, only chosen: a detector that fires fast will sometimes remove a healthy node, and a detector that fires slowly will sometimes keep a dead one in rotation. Worked example: a two second heartbeat timeout on a cluster with a 900 ms p99 pause from a garbage collection cycle removes a healthy node roughly every time the collector runs long, and each removal costs a rebalance; a phi accrual detector on the same cluster treats a 900 ms gap as unremarkable and only reports suspicion after several seconds, at the cost of a slower detection when a node really dies. The way to make either safe is to ensure a false positive costs availability rather than correctness, which is why fencing matters before a promotion and why a breaker should fail fast rather than fail wrong. The mistake is tuning the timeout until the alerts stop, which tunes it until real failures are invisible.',
      'code': '''# fixed threshold: simple, and wrong at the edges
# 3 missed heartbeats at 1s -> dead    (a GC pause of 3s removes a healthy node)

# phi accrual: learn the interval, report suspicion
# phi = -log10(P(interval >= observed))
# phi > 8 -> suspect, phi > 12 -> dead, tuned per service

# and the safety rule that makes either detector acceptable
# a false positive must cost availability, never correctness:
# fence the old leader before promoting, and fail fast instead of guessing''',
      'lang': 'bash',
     },
     {
      'name': 'Injecting faults on purpose, continuously',
      'body': 'A fault tolerance mechanism that has never fired is a hypothesis, and the ones that matter most are the ones nobody has watched in production. Fault injection turns them into facts: kill a dependency, add latency, drop a percentage of responses, and check that the breaker opens, the fallback serves, and the page still renders. The mature version is continuous, a small percentage of real traffic with injected faults, so the mechanisms are exercised constantly rather than during an annual drill. Worked example: injecting 500 ms of latency into 1 percent of requests to one dependency in production proves in a week what a staging drill proves once, and it catches the case nobody wrote a test for, such as a fallback that was removed in a refactor and never noticed because the dependency never failed. The precondition is that the blast radius is controlled and the rollback is one switch, because an experiment that can take down the system is not an experiment. The mistake is injecting only total failure, which exercises the breaker and never the interesting cases: slow, partial and corrupt.',
      'code': '''# toxiproxy: latency and failure injected at the network layer, per dependency
toxiproxy-cli toxic add -t latency -a latency=900 -n slow-recs recommendations
toxiproxy-cli toxic add -t timeout  -a timeout=5000 -n dead-recs recommendations

# and the read that decides whether the mechanism worked
# breaker_state{name="recommendations"} == 1 (open)
# fallback_rate{name="recommendations"} > 0
# page error rate == 0, page p99 < 400ms''',
      'lang': 'bash',
     },
     {
      'name': 'Graceful shutdown: draining before you exit',
      'body': 'A deploy, a scale-in and a crash all end a process, and only two of them can be graceful. Graceful shutdown is the sequence that turns a kill into a drain: stop accepting new work, tell the load balancer you are going away, finish what is in flight, then exit. The order matters more than the mechanism. The readiness probe has to fail first, so the proxy stops sending requests before the process stops accepting them; if the process stops accepting first, every request routed to it in that window is a 502. Then in-flight requests get a grace period longer than the slowest request, which means the period is derived from a measured p99 and not from a default of 30 seconds. Then the resources close in the reverse of the order they opened: stop the consumer, flush the batch, commit, close the pool. Worked example: a pod that receives SIGTERM and exits immediately turns a rolling deploy into a burst of 502s that lasts exactly as long as the deploy, and the same pod with a readiness flip, a 60 second grace period and a consumer that finishes its batch produces no errors at all. The mistake is a shutdown handler that closes the database pool before the in-flight requests have finished using it, which is a graceful shutdown that fails the requests it was trying to save.',
      'code': '''package main

import (
    "context"
    "log"
    "net/http"
    "os"
    "os/signal"
    "syscall"
    "time"
)

func main() {
    srv := &http.Server{Addr: ":8080", Handler: routes()}
    ready := make(chan struct{})
    go func() { close(ready) }()          // flip readiness before serving

    idle := make(chan struct{})
    go func() {
        if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
            log.Fatal(err)
        }
        close(idle)
    }()

    stop := make(chan os.Signal, 1)
    signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
    <-stop

    // 1. readiness has already failed (or is flipped here by the health handler)
    // 2. give the proxy time to notice before accepting stops mattering
    time.Sleep(5 * time.Second)

    // 3. drain in-flight requests, with a period derived from the measured p99
    ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
    defer cancel()
    if err := srv.Shutdown(ctx); err != nil {
        log.Println("forced close:", err)
    }

    // 4. close resources in the reverse order they were opened
    consumer.Stop()          // stop taking new work
    batch.Flush(ctx)         // finish what is buffered
    db.Close()               // last
    <-idle
}

// the mistake: db.Close() before srv.Shutdown() returns, which fails exactly
// the requests the drain was meant to save.''',
      'lang': 'go',
     },
     {
      'name': 'Backpressure: making the sender slow down',
      'body': "Backpressure is the mechanism that tells a producer to slow down when a consumer cannot keep up, and its absence is why so many systems fail at exactly the load where they should degrade. The alternatives are worse: an unbounded queue converts a slow consumer into unbounded memory and then a crash, and dropping silently converts overload into missing data nobody can account for. The shapes that work are a bounded queue with a blocking put or an explicit rejection, a concurrency limit that refuses rather than queues, and a protocol-level signal such as HTTP 429 with `Retry-After` or TCP's own window. Worked example: an ingest service with a 10,000-message in-memory buffer looks fine at 500 messages a second and dies at 2,000, because the buffer fills in five seconds and then the process is out of memory; the same service with a bounded channel of 100 and a non-blocking send that returns 429 to the producer keeps memory flat and pushes the decision to the client, which can retry with backoff. The rule to state out loud: every queue needs a maximum and a defined behaviour when it is full, and both need to be visible in a metric. The mistake is a queue with no maximum, which is a memory leak with a schedule.",
      'code': '''package main

import (
    "errors"
    "net/http"
    "time"
)

var errFull = errors.New("queue full")

type Ingestor struct {
    work chan []byte            // bounded: the buffer is the backpressure
}

func NewIngestor(depth int, workers int) *Ingestor {
    in := &Ingestor{work: make(chan []byte, depth)}
    for i := 0; i < workers; i++ {
        go func() {
            for batch := range in {
                process(batch)  // slow, and that is the point
            }
        }()
    }
    return in
}

// non-blocking send: the caller is told to slow down rather than queued forever
func (in *Ingestor) Handle(w http.ResponseWriter, r *http.Request) {
    body := readAll(r)
    select {
    case in.work <- body:
        w.WriteHeader(http.StatusAccepted)
    default:
        w.Header().Set("Retry-After", "1")
        http.Error(w, "busy", http.StatusTooManyRequests)  // 429, not a hang
    }
}

func process(b []byte) { time.Sleep(10 * time.Millisecond) }

// the three shapes, and what each does under overload:
//   unbounded queue   memory grows until the process dies
//   blocking put      latency grows without limit and the client times out
//   bounded + reject  memory flat, the client is told to back off, and the
//                     queue depth is a metric you can alert on
//
// the mistake: a queue with no maximum, which is a memory leak with a schedule.''',
      'lang': 'go',
     },
     {
      'name': 'Postmortems and learning: the mechanism that changes the system',
      'body': 'A postmortem is the only part of incident response that changes future behaviour, and it works or fails on one decision: whether it blames a person or a condition. The blameless version starts from the assumption that everyone acted reasonably given what they could see, and it looks for the conditions that made the mistake possible, which is where the fix is. A useful postmortem has five parts: a timeline with timestamps and who knew what when, the impact in user terms with a number, the contributing factors (plural, because there is never one), the detection gap, and the actions with owners and dates. Worked example: an outage caused by a hand-run SQL delete becomes three actions, only one of which is a rule; the useful two are a permission change that removes the ability to run that statement in production and a soft-delete default, because the person who ran it will not be the last. The mistakes are a postmortem that ends at the human error, which is where the analysis should begin, and actions without dates, which is how a document becomes a wish. The measure of the process is not documents written but repeat incidents, and the review of that number is the loop closing.',
      'code': '''# a postmortem template that produces actions rather than prose
#
#   title, date, severity, and the customer-visible impact in one sentence
#   timeline: every timestamp, who acted, what they saw at that moment
#   impact: how many users, for how long, what it cost, measured not estimated
#   contributing factors: at least three, and none of them a person's name
#   detection: what alerted, what did not, and how the gap closes
#   response: what slowed the fix, including the tooling
#   actions: owner, date, and whether it prevents or only detects
#
# the check that keeps it honest, run monthly:
select a.owner,
       count(*) filter (where a.due_on < current_date and a.done_at is null) as overdue,
       count(*) filter (where a.kind = 'prevent')                            as prevents,
       count(*) filter (where a.kind = 'detect')                             as detects
from postmortem_action a
group by a.owner
order by overdue desc;

-- and the number that says whether the process works at all
select date_trunc('month', occurred_at) as month,
       count(*) as incidents,
       count(*) filter (where repeat_of is not null) as repeats
from incident
group by 1 order by 1 desc;

-- the mistakes: an action with no owner or no date, a postmortem whose root
-- cause is "human error" (which is where the analysis starts, not where it
-- ends), and a monthly repeat count nobody looks at.''',
      'lang': 'sql',
     },
    ],
    'worked': [
     {
      'title': 'The slow dependency that took the page down',
      'problem': 'The product page calls five services and normally answers in 200ms. One afternoon it answers in three seconds for every request, including requests that never touch the slow service. The slow service is a recommendations call that went from 40ms to 900ms.',
      'steps': [
       {
        'text': 'Read latency per dependency and per endpoint, because a shared pool makes everything look slow.',
        'code': '''# p99 by downstream call, one minute buckets
# recommendations  900ms
# pricing           35ms
# inventory         28ms
# page p99        3,100ms   <- and the page fails on calls that never touch recommendations''',
        'lang': 'bash',
       },
       {
        'text': 'Find the shared resource: one pool, one client, five dependencies.',
        'code': '''client := &http.Client{Transport: &http.Transport{MaxConnsPerHost: 200}}
// recommendations holding 200 connections starves pricing and inventory''',
        'lang': 'go',
       },
       {
        'text': "Give each dependency its own pool and its own deadline, so one cannot take the others' capacity.",
        'code': '''recs    := newPool(20, 150*time.Millisecond)
pricing := newPool(60, 200*time.Millisecond)
inventory := newPool(60, 200*time.Millisecond)''',
        'lang': 'go',
       },
       {
        'text': 'Add a breaker and an honest fallback so the optional block disappears instead of holding the page.',
        'code': '''if breaker.Allow() { recs, err = recsClient.Get(ctx, id) }
if err != nil { recs = nil; resp.Degraded = []string{"recommendations"} }''',
        'lang': 'go',
       },
       {
        'text': 'Verify by injecting the same 900ms and reading the page again.',
        'code': '''# before: recommendations 900ms -> page p99 3,100ms, all blocks slow
# after:  recommendations 900ms -> page p99 320ms, block absent, breaker open
# and pricing and inventory stay at 30ms throughout''',
        'lang': 'bash',
       },
      ],
      'final': 'A shared connection pool turned one slow dependency into a slow page. Per-dependency pools, deadlines and an honest fallback meant a slow recommendations service cost one block of the page instead of the page.',
     },
     {
      'title': 'The retry storm during a routine restart',
      'problem': 'A database restart for patching lasts twenty seconds. The service that depends on it does not recover for eleven minutes, and the database is at 100 percent CPU for most of that time even though traffic is normal.',
      'steps': [
       {
        'text': 'Read the request rate the database saw, not the rate the users generated.',
        'code': '''# 09:41:00  900 rps from the service
# 09:41:20  database restarts
# 09:41:21  6,400 rps   <- every request retried 3 times, with no jitter''',
        'lang': 'bash',
       },
       {
        'text': 'Read the retry configuration, which is where the multiplication happens.',
        'code': '''retries: 3
backoff: fixed 100ms        # no jitter, so retries arrive in waves
retry_on: [timeout, 500, 503, connection_error]''',
        'lang': 'bash',
       },
       {
        'text': 'Bound the retries with jitter and a budget, so a broad failure stops being multiplied.',
        'code': '''retries: 2
backoff: exponential, full jitter, cap 400ms
retry_budget: stop when retries exceed 10% of requests over 10s''',
        'lang': 'bash',
       },
       {
        'text': 'Add a breaker in front, so the twenty seconds of downtime are fast failures rather than a queue.',
        'code': '''breaker := gobreaker.NewCircuitBreaker(gobreaker.Settings{
    Name: "orders-db", Timeout: 10 * time.Second,
    ReadyToTrip: func(c gobreaker.Counts) bool { return c.ConsecutiveFailures > 10 },
})''',
        'lang': 'go',
       },
       {
        'text': 'Verify by restarting the database again under the same load.',
        'code': '''# before: 20s outage -> 11 minutes of elevated load and 4.1% user errors
# after:  20s outage -> 20s of fast errors, recovery in 8s, user errors 0.6%''',
        'lang': 'bash',
       },
      ],
      'final': 'Three fixed retries with no jitter turned a twenty second restart into eleven minutes of overload. Jitter, a retry budget and a breaker made the outage as long as the fault instead of thirty times longer.',
     },
     {
      'title': 'The fallback that hid an outage for nine days',
      'problem': 'The pricing service is down for nine days. Nobody notices. On day ten, a customer is quoted a price that no longer exists, and the investigation finds that the product page served a cached fallback the whole time and never alerted.',
      'steps': [
       {
        'text': 'Read the fallback path, which is where the outage became invisible.',
        'code': '''price, err := pricing.Get(ctx, sku)
if err != nil { price = cache.Get("price:"+sku) }   // no metric, no age bound, no label''',
        'lang': 'go',
       },
       {
        'text': 'Check whether anything measured the fallback, because a silent fallback is an unmonitored outage.',
        'code': '# metrics: none. logs: none at warn level. the cache had a 30 day TTL.',
        'lang': 'bash',
       },
       {
        'text': 'Bound the fallback and label it, so it can only be slightly wrong and visibly degraded.',
        'code': '''price, ok := cache.Get("price:"+sku)
if !ok || cache.Age("price:"+sku) > 1*time.Hour {
    return ErrPriceUnavailable     // honest failure, not a nine day old price
}
metrics.Fallback.WithLabelValues("pricing").Inc()
resp.Degraded = []string{"price"}''',
        'lang': 'go',
       },
       {
        'text': 'Add the alarm that makes the fallback a known state rather than a hidden one.',
        'code': '''# alarm: fallback_rate{service="pricing"} > 1% for 10 minutes -> page
# and a dashboard panel of fallback rate per dependency, next to error rate''',
        'lang': 'bash',
       },
       {
        'text': 'Verify by killing the pricing service and reading the alarm and the user-visible behaviour.',
        'code': '''# pricing down for 10 minutes: alarm fires at minute 10
# page shows an honest 'price unavailable' for affected SKUs, other blocks unaffected
# no stale price served beyond the one hour bound''',
        'lang': 'bash',
       },
      ],
      'final': 'A fallback with no metric, no label and no age bound turned a nine day outage into a silent one. A bounded fallback, a degraded flag and an alarm made the same outage visible in ten minutes.',
     },
     {
      'title': 'The breaker that kept a healthy dependency out of use',
      'problem': 'A dependency has a bad ten minutes. When it recovers, the caller still refuses to use it for another forty minutes, so the fallback serves stale data long after the dependency is healthy.',
      'steps': [
       {
        'text': "Read the breaker's state transitions during and after the incident.",
        'code': '''# 10:00 error rate 60% -> open
# 10:10 dependency healthy, but breaker stays open until 10:50
# one probe per 40 minutes, and a single failure re-opens it''',
        'lang': 'bash',
       },
       {
        'text': 'Read the settings, which are the cause.',
        'code': '''Timeout: 40 * time.Minute      # open duration, far too long
MaxRequests: 1                 # half-open with one probe, so one unlucky call re-opens
Interval: 0                    # counts never reset''',
        'lang': 'go',
       },
       {
        'text': "Set an open duration tied to the dependency's recovery behaviour, not to a round number.",
        'code': '''Timeout: 10 * time.Second       # try again soon, the probe is cheap
MaxRequests: 5                  # half-open with several probes
Interval: 30 * time.Second      # reset counts in the closed state
ReadyToTrip: consecutive failures > 20   # not a rate over a tiny sample''',
        'lang': 'go',
       },
       {
        'text': 'Make the probe cheap and separate from real traffic, so recovery is detected without risk.',
        'code': '''# a synthetic read against a known key, once every 5s while open
# and a metric: breaker_state per dependency, so the transition is visible''',
        'lang': 'bash',
       },
       {
        'text': 'Verify with the same incident: fail the dependency for ten minutes and measure recovery.',
        'code': '''# before: dependency healthy at 10:10, caller recovered at 10:50
# after:  dependency healthy at 10:10, caller recovered at 10:10:12''',
        'lang': 'bash',
       },
      ],
      'final': 'A forty minute open duration and a single half-open probe kept a healthy dependency out of use for forty minutes after it recovered. Shorter opens, several probes and a cheap synthetic check made recovery detection take seconds.',
     },
    ],
    'mistakes': [
     {
      'title': 'Calling a dependency with no timeout',
      'wrong': 'The client uses the library default, which is no timeout, and a dependency that hangs holds a thread until the client gives up.',
      'right': "Every outbound call carries a deadline derived from the request's remaining budget, and a hop that cannot finish inside it fails immediately.",
      'why': 'A hang is not detected by anything except a timeout, so a dependency that accepts connections and never answers consumes capacity until the caller runs out of threads. You catch it by plotting pool utilisation against dependency latency: utilisation at 100 percent with a dependency at 900ms is the signature.',
     },
     {
      'title': 'Retrying without a budget or jitter',
      'wrong': 'Three retries with a fixed 100ms backoff on every error, because retrying is what reliable clients do.',
      'right': 'Bounded attempts, exponential backoff with full jitter, and a retry budget that stops retrying when the dependency is failing broadly.',
      'why': 'Every client retrying independently multiplies load at the moment the dependency can least take it, and a fixed backoff makes the retries arrive in synchronised waves. You catch it by comparing the request rate the dependency sees with the rate users generated, and by reading the retry ratio metric.',
     },
     {
      'title': 'One shared pool for every dependency',
      'wrong': 'All outbound calls draw from one connection pool or one worker pool, because that is the default and it is simpler.',
      'right': 'A pool per dependency, small enough to fail fast when full, with its own deadline, so one slow dependency cannot take the capacity the others need.',
      'why': "A shared pool means a slow dependency's queue becomes every dependency's queue, so requests that never touch it fail too. You catch it by reading per-dependency pool wait and rejection counts, and by noticing that the failing endpoints do not match the failing dependency.",
     },
     {
      'title': 'A fallback that hides the outage',
      'wrong': 'On error, serve the cached value, with no metric, no label in the response and no bound on the age.',
      'right': 'A bounded fallback that is labelled in the response, counted in a metric, and alarmed when the rate rises above a threshold.',
      'why': 'A fallback that answers plausibly turns a dependency outage into a silent data problem, and the first person to notice is a customer with a stale price. You catch it by alarming on fallback rate per dependency and by bounding the age of anything a fallback may serve.',
     },
     {
      'title': 'A breaker configured to stay open',
      'wrong': 'Open for forty minutes with a single half-open probe, so one unlucky call re-opens it and a healthy dependency stays out of use.',
      'right': 'A short open duration, several probes in half-open, a reset interval, and a synthetic check that detects recovery without risking real traffic.',
      'why': "The recovery half of a breaker is used far less than the trip half, so it is usually the half nobody tested, and it keeps a healthy dependency out of use long after an incident ends. You catch it by reading breaker_state over time and comparing the dependency's recovery with the caller's.",
     },
    ],
    'interview': [
     {
      'q': 'What is the difference between a fault and a failure?',
      'a': 'A fault is a component misbehaving: a crashed process, a slow disk, a dropped packet. A failure is the system no longer meeting its promise to the user. Fault tolerance is the set of mechanisms that stop a fault becoming a failure, which is why the design question is not how to prevent faults but what each fault should cost the user.',
     },
     {
      'q': 'Why is a hang worse than a crash?',
      'a': "A crash is visible and cheap: connections are refused, detection is immediate, and a retry or a failover fixes it. A hang looks healthy from outside, so the caller waits, and the resource that runs out is the caller's threads or connections. That is how one hung dependency takes down a service that was otherwise fine, and it is why timeouts are the first mechanism to add.",
     },
     {
      'q': 'How do timeouts compose across several hops?',
      'a': 'They do not, unless you make them. A deadline travels with the request, each hop subtracts what it has spent, and a hop that cannot finish inside the remaining budget fails immediately instead of starting work nobody will read. Without that, four hops with 500ms timeouts give a two second worst case behind an 800ms budget, and the wasted work is what turns a slowdown into an outage.',
     },
     {
      'q': 'What does a retry budget do that a retry limit does not?',
      'a': 'A retry limit is per request, so every client independently decides to retry, and the total retry volume scales with the number of clients. A budget is global: it tracks the ratio of retries to original requests and stops retrying when that ratio is high, which is exactly the situation where retries make things worse. The limit bounds one caller; the budget protects the dependency.',
     },
     {
      'q': 'Explain the three states of a circuit breaker.',
      'a': 'Closed is normal, with calls passing and failures counted. Open refuses calls immediately, so the caller fails fast instead of waiting on a timeout, and it lasts for a configured interval. Half-open lets a small number of probes through: if they succeed the breaker closes, and if any fails it reopens. The configuration that matters is the trip condition, the open duration, and how many successes it takes to close again.',
     },
     {
      'q': 'What is a bulkhead and what does it cost?',
      'a': "A bulkhead gives each dependency its own pool of threads or connections so one failing dependency cannot consume the capacity the others need. The cost is idle capacity, because pools sized for each dependency's worst case are larger in total than one shared pool. The rule is that a pool should be small enough to reject quickly when full, because a large pool turns a failure into a queue.",
     },
     {
      'q': 'When is a fallback the wrong answer?',
      'a': 'When a wrong answer is worse than no answer, which is true for balances, prices at checkout, and anything that commits money. A fallback is right for content that can be slightly stale and clearly marked as degraded. The test is what the user would do differently if they knew the answer was stale: if they would act on it and be harmed, the honest error is better.',
     },
     {
      'q': 'How do you detect a failed node without false positives?',
      'a': 'You cannot eliminate them, because a slow node and a dead node are indistinguishable from outside. So you choose the trade: a fixed threshold fails fast and removes healthy nodes during GC pauses, and a phi accrual detector learns the normal heartbeat interval and reports suspicion instead of a binary. Either way, the safety rule is that a false positive must cost availability, not correctness, which is why fencing comes before promotion.',
     },
     {
      'q': 'What would you do first to make a service survive a dependency outage?',
      'a': "Decide what the user should get for each dependency: a cached value, a degraded block, or an honest error. Then put a deadline on the call inside the request budget, isolate it in its own pool, add a breaker so the failure is fast, and make the fallback labelled, counted and bounded. That order matters, because a fallback without isolation still exhausts the caller's capacity.",
     },
     {
      'q': 'How do you know the mechanisms actually work?',
      'a': 'By injecting the fault and watching the mechanism, not the metric it produces. Kill the dependency, add latency, drop responses, and check that the breaker opens, the pool rejects rather than queues, the fallback serves within its bound, and the page still renders. A mechanism that has never fired in production is a hypothesis, and the ones that matter most are usually the ones nobody has watched.',
     },
     {
      'q': 'What is the difference between a graceful shutdown and a fast one?',
      'a': 'A graceful shutdown fails readiness first so the proxy stops routing, waits for in-flight requests with a grace period derived from the measured p99, then closes resources in the reverse order they opened. A fast shutdown skips that and produces 502s for the length of the deploy, or fails the requests it was trying to save by closing the database pool too early.',
     },
     {
      'q': 'What happens without backpressure?',
      'a': 'An unbounded queue converts a slow consumer into unbounded memory and then a crash, and a silent drop converts overload into missing data. The shapes that work are a bounded queue with a blocking put or an explicit 429, a concurrency limit that refuses rather than queues, and a defined behaviour when the queue is full, visible as a metric.',
     },
     {
      'q': 'What makes a postmortem useful rather than ceremonial?',
      'a': "Blameless contributing factors rather than a person's name, impact in user terms with a number, the detection gap, and actions with an owner and a date, split into prevent and detect. The measure is repeat incidents, not documents written.",
     },
    ],
    'practice': [
     {
      'task': 'Take one endpoint with three dependencies and give each one a deadline that sums to less than the request budget, then break one and confirm the others stay fast.',
      'good': "You can show the deadline arithmetic per hop and a measured p99 for each block with one dependency at 900ms. The endpoint still returns 200, and the slow dependency's block is missing rather than holding the page.",
     },
     {
      'task': 'Put a retry budget in front of one dependency, then fail it for twenty seconds under load and compare the request rate it sees with the rate users generated.',
      'good': 'The multiplier is bounded, the recovery is measured in seconds rather than minutes, and you can point at the retry ratio metric crossing its threshold and stopping the retries.',
     },
     {
      'task': 'Configure a breaker with a short open duration and several half-open probes, then fail a dependency for ten minutes and measure how long after recovery the caller starts using it again.',
      'good': 'Recovery detection is seconds, not tens of minutes, and you have a graph of breaker state against dependency health showing the two lines meeting. You also found what happens when a single probe fails and the breaker reopens.',
     },
    ],
    'next': [
     [
      'Google SRE Book: handling overload and client-side throttling',
      'https://sre.google/sre-book/handling-overload/',
     ],
     [
      'AWS builders library: timeouts, retries and backoff with jitter',
      'https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/',
     ],
     [
      'Microsoft: circuit breaker pattern',
      'https://learn.microsoft.com/en-us/azure/architecture/patterns/circuit-breaker',
     ],
     [
      'Toxiproxy: inject latency and failures into a test environment',
      'https://github.com/Shopify/toxiproxy',
     ],
    ],
}
