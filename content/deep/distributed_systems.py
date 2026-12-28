# -*- coding: utf-8 -*-
"""Deep page: Distributed systems."""

from diagrams import chain, steps

PAGE = {
 "title": "Distributed Systems",
 "standfirst": "A distributed system is one where a machine you have never met can make yours stop working. Everything hard about it comes from three facts: the network drops messages, you cannot tell a slow machine from a dead one, and two machines cannot agree on what time it is. This page is the mechanics that follow, and the patterns that exist because of them.",
 "what": {
  "plain": "A distributed system is several computers cooperating over a network to look like one. The cooperation needs three things that a single machine gets for free: agreement on order, agreement on state, and a way to know whether the other party is alive. Each of those becomes a protocol with edge cases, because messages arrive late, arrive twice, or do not arrive, and because no node can see the whole system at once.",
  "picture": "A client sends a request, the server commits it, and the response is lost. The client retries. The server has no idea the retry is the same request, so it commits twice, and the customer is charged twice. Nothing failed in the sense of an exception: every component behaved correctly given what it could see. That is the shape of most distributed bugs, and it is why idempotency, not retries, is the first thing to get right.",
  "aside": "The single most useful habit here is to stop asking whether a node is up and start asking what a node can know. Every design decision in this area is a decision about what information a component is allowed to act on, and every outage is usually a component acting on information that was true a moment ago.",
 },
 "why": {
  "problem": "One machine has a ceiling on capacity, a ceiling on durability, and no answer at all when the datacentre loses power. Spreading work across machines is how systems get bigger and survive failures, and the moment there is more than one machine, every assumption a function call made becomes a protocol problem.",
  "before": "Before distributed systems were the default, correctness came from a transaction on one database and a queue for the slow parts. The change came with scale and with geography: data had to live in more than one place, services had to be owned by different teams, and the single database could no longer be the place where all the ordering happened.",
  "aside": "Distributed systems are also where the theory earns its keep. CAP, linearizability, quorums and logical clocks are not interview trivia; each one tells you which failures a design can survive and which it is quietly hoping will not happen.",
 },
 "concepts": [
  {"name": "The network drops, delays and duplicates",
   "body": "The classic list of false assumptions is worth memorising because every one of them shows up in production: the network is reliable, latency is zero, bandwidth is infinite, the topology does not change, there is one administrator, transport cost is zero, and the network is homogeneous. The practical consequence is that any message may be lost, delayed arbitrarily, or delivered twice, and any node may be slow rather than dead. A design that assumes otherwise works in staging, where the network is a loopback interface, and fails in production at the least convenient moment, which is usually during a partial outage when everything is retried.",
   "code": r"""# the assumptions, and what each one costs when it is false
# reliable delivery   -> a lost message is a lost write
# zero latency        -> a timeout is a guess, and the guess is wrong under load
# one administrator   -> two teams change two ends of the same protocol
# stable topology     -> a node you cached the address of is now a different node

# the measurement that keeps you honest: retransmits and duplicate deliveries
# tcp_retrans_segs, and at the application level, duplicate message ids seen
SELECT count(*) FILTER (WHERE seen_before) AS duplicates, count(*) AS total
FROM consumed_messages WHERE ts > now() - interval '1 hour';""",
   "lang": "sql"},
  {"name": "Partial failure and the timeout",
   "body": "On one machine, a function either returns or throws. Across a network there is a third outcome: nothing, for a while, and you cannot tell whether the work happened. That is partial failure, and the timeout is the only tool you have against it. A timeout is a guess: too short and you retry work that was about to succeed, too long and you hold resources waiting for an answer that will never come. The guess is also wrong in a specific direction under load, because a system that is struggling takes longer to respond, so timeouts fire exactly when retries are most damaging. The design answer is not a better timeout but a deadline that propagates, plus idempotency so a retry is safe.",
   "code": r"""# the three outcomes, and only two of them are observable
# 1. response            -> the work happened
# 2. error               -> maybe the work happened, maybe not
# 3. no response, timeout -> unknown, and this is the common case under load

# a deadline that travels with the request, so every hop knows the budget left
ctx, cancel := context.WithTimeout(parent, 250*time.Millisecond)
defer cancel()
resp, err := client.Do(req.WithContext(ctx))

# and the retry that is only safe because the write is idempotent
POST /charges   Idempotency-Key: corr-77a1-step-3""",
   "lang": "go"},
  {"name": "Clocks, ordering and causality",
   "body": "Two machines do not agree on the time. Their clocks drift, NTP corrects them backwards, and a timestamp from one node is not comparable to a timestamp from another except as an approximation. That breaks the obvious way to order events, which is to sort by time. What you can have instead is causality: if A happened before B, then A's logical clock is smaller. Lamport clocks give a number that respects causality without measuring time, and vector clocks give a partial order that can tell concurrent events apart from ordered ones. For most business systems the practical answer is simpler: do not order by wall clock across nodes, carry a sequence per entity, and use the database's own ordering where a single writer exists.",
   "code": r"""-- the bug: ordering two events from two nodes by wall clock
SELECT id, created_at FROM events WHERE order_id = 'o-1201' ORDER BY created_at;
-- 10:41:03.118  node-b   shipped
-- 10:41:03.104  node-a   cancelled   <- node-a's clock is 40ms behind, so this sorts wrong

-- the fix: order by a sequence that one writer assigns, per entity
SELECT id, seq FROM events WHERE order_id = 'o-1201' ORDER BY seq;
-- seq 1 cancelled, seq 2 shipped    <- and a single writer assigned them

-- and if you must compare across nodes, carry causality explicitly
-- vector: {a: 3, b: 1} happened before {a: 3, b: 2}""",
   "lang": "sql"},
  {"name": "Consensus and leader election",
   "body": "Consensus is getting a set of nodes to agree on one value even though some are unreachable. It is the foundation of leader election, distributed locks and replicated logs, and it is the one problem in this area with a genuinely surprising result: you cannot have a correct protocol that tolerates arbitrary failures and always responds, so every real system chooses to stop responding when it cannot reach a majority. Raft makes this concrete: a candidate asks for votes, needs a majority, and a leader that loses contact with the majority steps down. The practical rules are that a cluster needs an odd number of nodes, that a majority of three is two, and that a partition leaves the minority unable to write, which is the correct behaviour and still surprises people during an incident.",
   "code": r"""# Raft in four sentences
# 1. a follower that hears nothing becomes a candidate and asks for votes
# 2. it needs votes from a majority of the cluster to become leader
# 3. the leader replicates entries and commits when a majority has them
# 4. a leader that cannot reach a majority steps down, so no two leaders commit

# cluster sizes: the majority, and the failures tolerated
# 3 nodes: 2 to commit, 1 failure
# 5 nodes: 3 to commit, 2 failures
# 2 nodes: 2 to commit, 0 failures   <- a 2 node cluster is worse than one node for writes

etcdctl endpoint status --cluster -w table   # term and index tell you who is behind""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "CAP and PACELC, stated properly",
  "body": "CAP says that during a network partition a system can be consistent or available, not both, and it says nothing about the normal case, which is why it is so often misquoted as a menu. PACELC fixes that: if there is a partition, choose availability or consistency, else choose latency or consistency. The second half is the one that matters day to day, because most systems trade consistency for latency all the time without calling it that: a read replica is a latency choice, a cache is a latency choice, and a cross-region quorum write is a consistency choice that costs milliseconds. The useful version of the question is not which letter your database is, it is which specific read or write in your system can tolerate being stale, and for how long.",
   "code": r"""# PACELC, applied to one feature instead of to a database
# partition:      if the region link fails, do we refuse writes (C) or accept them (A)?
# else (normal):  do we pay 80ms for a quorum write (C) or read a replica 4ms away (L)?

# the answer per operation, not per system
# balance          -> CP: refuse the write rather than risk two balances
# product page     -> EL: a 200ms stale price is fine, a 300ms page is not
# order status     -> EC: read from the primary after the user's own write""",
   "lang": "bash"},
 {"name": "Replication, quorums and read your writes",
   "body": "Replication copies data so a failure costs availability rather than data. Synchronous replication waits for the copy, so a write is durable on both nodes and slower by a network round trip. Asynchronous replication acknowledges before the copy arrives, so it is fast and can lose the last few seconds of writes when the primary dies. Quorum systems split the difference: write to W nodes, read from R, and if W plus R is greater than N you are guaranteed to read a value at least as new as the last write. The guarantee is real but it is about a single key, and it does not give you read-your-writes per user, which is why an application still needs to route a user's read to the primary for a moment after their own write.",
   "code": r"""# N=3, W=2, R=2: W+R > N, so a read overlaps the last write
# N=3, W=1, R=1: fast, and a read can miss the newest value entirely

# per-request tuning, which most systems allow and few use
INSERT ... CONSISTENCY QUORUM;      -- W=2 of 3, about one extra round trip
SELECT ... CONSISTENCY ONE;         -- R=1, may be stale

# and read-your-writes is an application problem, not a quorum one
redis.setex(f"rw:{user_id}", 5, "1")   # send this user's reads to the primary briefly""",
   "lang": "sql"},
 {"name": "Idempotency, and why exactly-once is a myth",
   "body": "Exactly-once delivery is impossible in a system that can lose acknowledgements, because the receiver cannot distinguish a first delivery from a retry. What is achievable is exactly-once effect, which is a receiver that deduplicates on a key so that two deliveries produce one outcome. That is idempotency, and it is the only reliable answer to partial failure. The mechanism is always the same shape: an idempotency key chosen by the caller, a record of processed keys stored in the same transaction as the effect, and a stored response for the duplicate to return. Anything else, including checking before doing, has a window where two attempts both proceed.",
   "code": r"""BEGIN;
INSERT INTO idempotency (key, request_hash, response, created_at)
VALUES ('corr-77a1-step-3', 'sha256:...', NULL, now())
ON CONFLICT (key) DO NOTHING RETURNING key;

-- no row: this key was seen. Return the stored response, do nothing else.
-- one row: do the work, store the response, commit together.
UPDATE idempotency SET response = $1 WHERE key = 'corr-77a1-step-3';
COMMIT;""",
   "lang": "sql"},
 {"name": "Two-phase commit and its distributed alternative",
   "body": "Two-phase commit makes several databases agree on one transaction: a coordinator asks everyone to prepare, and if all say yes, tells everyone to commit. It is correct and it is fragile, because the coordinator is a single point of failure and a participant that has prepared holds locks until it hears the decision, which can be forever. That is why most systems at scale do not use it across services and use it inside one database. The alternative is to accept that a cross-service operation is a sequence of local transactions with compensations, which is a saga: each step commits locally and publishes, and a later failure triggers an undo for each completed step. It trades atomicity for availability and adds a new obligation, which is that every step must be idempotent and every compensation must be safe to run twice.",
   "code": r"""# 2PC: correct, and the coordinator's failure blocks everyone
# prepare -> all yes -> commit      a participant that prepared cannot proceed alone
# prepare -> one no -> abort        and the prepared ones release their locks

# saga: local transactions plus compensations, no global lock
reserve_stock(o-1201)     -> stock-reserved
charge_card(o-1201)       -> payment-taken
create_shipment(o-1201)   -> shipment-created
# if create_shipment fails: refund, then release, both idempotent, both retried""",
   "lang": "python"},
])

PAGE["worked"] = [
 {"title": "The duplicate charge that every component handled correctly",
  "problem": "A customer is charged twice for one order. The client timed out, retried, and the payment service charged again. The client logs show one request, the service logs show two, and neither of them is wrong.",
  "steps": [
   {"text": "Read the client's view first, because the retry is where the story starts.",
    "code": r"""# 09:41:02 POST /charges  -> no response, timeout at 2,000ms
# 09:41:04 POST /charges  -> 201 created
# one user action, two requests, because a timeout is not an answer""",
    "lang": "bash"},
   {"text": "Read the service's view, which had no way to know the second request was the same one.",
    "code": r"""# 09:41:02 charge ch-4471 created, response sent, response lost on the way back
# 09:41:04 charge ch-4472 created   <- different request as far as the service knows""",
    "lang": "bash"},
   {"text": "Confirm there was no key, which is the actual defect.",
    "code": r"""POST /charges {"order":"o-1201","amount":4999}   # no idempotency key, no client id""",
    "lang": "bash"},
   {"text": "Add a key chosen by the caller, and store it with the effect in one transaction.",
    "code": r"""BEGIN;
INSERT INTO idempotency (key) VALUES ('o-1201-charge') ON CONFLICT DO NOTHING RETURNING key;
-- duplicate: return the stored charge id, do not charge again
INSERT INTO charges (id, order_id, amount, idempotency_key) VALUES (...);
COMMIT;""",
    "lang": "sql"},
   {"text": "Verify with the same fault: drop the response on the way back and count the charges.",
    "code": r"""# proxy rule: drop the first response after the server writes
# before: 2 charges per drop
# after:  1 charge, and the retry returns the original charge id with 200""",
    "lang": "bash"}],
  "final": "A lost response made a retry indistinguishable from a new request. An idempotency key stored with the effect made the second delivery a lookup, and the same fault now produces one charge."},
 {"title": "The ordering bug that only appeared across two nodes",
  "problem": "A support tool shows an order as shipped and then cancelled, when it was cancelled first and shipped never happened. The events are stored in two services, each with its own timestamp, and the timeline is assembled by sorting on time.",
  "steps": [
   {"text": "Read the raw events with their node and clock, because the assembled view is already wrong.",
    "code": r"""# node-a  cancelled  2026-12-14T10:41:03.104Z
# node-b  shipped    2026-12-14T10:41:03.118Z
# sorted by time: cancelled then shipped, so the tool shows a shipped order""",
    "lang": "bash"},
   {"text": "Check the clock offset between the nodes, which is the mechanism nobody instruments.",
    "code": r"""# node-a: offset from NTP -38ms, node-b: +14ms
# so the 14ms gap in timestamps is 52ms of clock difference and an unknown real order""",
    "lang": "bash"},
   {"text": "Stop ordering across nodes by wall clock, and carry a sequence from the writer that owns the entity.",
    "code": r"""-- one writer per order assigns seq, in the same transaction as the event
INSERT INTO events (order_id, seq, type) VALUES ('o-1201', nextval('order_seq'), 'cancelled');
SELECT type FROM events WHERE order_id='o-1201' ORDER BY seq;""",
    "lang": "sql"},
   {"text": "Fix the reader, which is where the bug is visible to a person.",
    "code": r"""# order by seq, never by created_at, and show the seq in the support tool
# so a wrong timeline becomes impossible to display rather than hard to notice""",
    "lang": "bash"},
   {"text": "Verify by replaying a day of events and comparing the two orderings.",
    "code": r"""# before: 41 orders out of 12,400 displayed out of order
# after:  0, and the seq is shown so a future bug is obvious""",
    "lang": "bash"}],
  "final": "Two clocks 52ms apart decided the order of two events, and the reader sorted by wall clock. A per-entity sequence assigned by the owning writer made the timeline correct, and the reader now orders by it."},
 {"title": "The cluster that could not elect a leader during a partition",
  "problem": "A three node etcd cluster loses one node to a network fault. The application cannot write for eleven minutes, and then recovers on its own. Nobody changed anything, and the cluster reports all three members healthy in the dashboard.",
  "steps": [
   {"text": "Read the cluster's own view, because healthy membership and a working quorum are different things.",
    "code": r"""etcdctl endpoint status --cluster -w table
# 10.0.1.4  leader    term 41
# 10.0.2.7  follower  term 41
# 10.0.3.9  follower  term 39   <- cannot reach the leader, and cannot win an election""",
    "lang": "bash"},
   {"text": "Confirm the mechanism: with three nodes and one unreachable, the other two still have a majority.",
    "code": r"""# quorum of 3 is 2, so two reachable nodes can elect and commit
# unless the partition split them 1 and 1, which is what happened here for 40 seconds""",
    "lang": "bash"},
   {"text": "Find why the write path stayed broken after the cluster recovered.",
    "code": r"""# the application held a long lived watch on a key and never re-established it
# so it kept waiting for a lease it had already lost""",
    "lang": "bash"},
   {"text": "Fix the client, which is where the eleven minutes actually came from.",
    "code": r"""# re-establish the watch on session expiry, with a bounded backoff and a metric
# and fail fast when the lease is lost rather than waiting on it""",
    "lang": "bash"},
   {"text": "Add the alarm that would have caught it in the first minute.",
    "code": r"""# alarm: no leader for 10s, or proposal failures > 0 for 30s
# not just member count, which stayed at three the whole time""",
    "lang": "bash"}],
  "final": "A 40 second partition cost a majority briefly, and the client's stale watch turned that into eleven minutes of failed writes. Re-establishing the watch on session expiry and alarming on leader presence rather than member count fixed both halves."},
 {"title": "The read replica that served yesterday's data",
  "problem": "A dashboard shows numbers that are hours old for some users and current for others. The replicas are healthy, replication lag is under a second on average, and the queries are identical.",
  "steps": [
   {"text": "Read the lag distribution, because an average hides the replica that is behind.",
    "code": r"""# per replica: p50 lag 40ms, p99 lag 9,400ms
# replica-3 is 40 minutes behind after a bulk load, and it takes 3% of reads""",
    "lang": "bash"},
   {"text": "Find what makes replica-3 different, which is usually a long query or a network path.",
    "code": r"""# replica-3 is in another zone with 40ms RTT, and a nightly backfill holds a long transaction
# single threaded replay on that replica cannot keep up with the write rate""",
    "lang": "bash"},
   {"text": "Check the routing, because a read that must be current is going to a replica at all.",
    "code": r"""# the dashboard's own numbers should come from the primary: they are the user's own writes
# everything else can be a replica with a stated bound""",
    "lang": "bash"},
   {"text": "Fix both: route the sensitive reads, and take the lagging replica out of rotation above a threshold.",
    "code": r"""# client side: skip replicas whose lag exceeds the product's staleness bound
healthy = [r for r in replicas if r.lag_ms < 2000]
# and alarm on lag p99, not on lag mean""",
    "lang": "python"},
   {"text": "Verify by comparing the dashboard against the primary for a sample of users.",
    "code": r"""# before: 3.1% of dashboards differed by more than 5 minutes
# after:  0.0%, and replica-3 leaves rotation during the nightly backfill""",
    "lang": "bash"}],
  "final": "One replica could not keep up during a backfill, and the average lag hid it. Routing the sensitive reads to the primary and taking replicas out of rotation above the staleness bound removed the difference."},
]

PAGE["mistakes"] = [
 {"title": "Retrying without idempotency",
  "wrong": "The client times out, so it retries, and the server treats the retry as a new request because nothing else was possible.",
  "right": "The caller supplies an idempotency key, and the receiver stores it with the effect in one transaction, returning the stored response for a duplicate.",
  "why": "A lost response is indistinguishable from a lost request, so a retry is always a possible duplicate, and the duplicate is the customer's problem before it is yours. You catch it by dropping responses on purpose in staging and counting the effects."},
 {"title": "Ordering events by wall clock across nodes",
  "wrong": "Sort the two services' events by created_at and treat the result as the timeline, because the timestamps look precise.",
  "right": "Order by a sequence assigned by the single writer that owns the entity, and use wall clock only for display.",
  "why": "Clocks drift and NTP corrects them backwards, so a 14ms gap between two nodes can be a 52ms clock difference and the order can be wrong. You catch it by storing both events' clocks and the node offset, then comparing the sorted view against a sequence."},
 {"title": "Treating a timeout as a failure",
  "wrong": "The call timed out, so the work did not happen, and the code proceeds as if it did not.",
  "right": "A timeout is an unknown outcome. Retry with the same key, or reconcile by reading the state before deciding.",
  "why": "The most common duplicate in production is work that succeeded while its acknowledgement was lost, and code that assumes otherwise either loses money or loses data. You catch it by making every timeout path either idempotent or reconciling."},
 {"title": "Using CAP as a product choice",
  "wrong": "We are a CP system, so we always choose consistency, and the latency consequences are somebody else's problem.",
  "right": "Decide per operation with PACELC: what happens during a partition, and what you pay in latency when there is not one.",
  "why": "CAP says nothing about the normal case, which is where almost all the engineering happens, so the label hides the trade you make on every read. You catch it by writing down, per endpoint, whether a stale answer is acceptable and for how long."},
 {"title": "Assuming a healthy cluster can make progress",
  "wrong": "All three members report healthy, so the cluster is fine, and the application's failed writes are blamed on the application.",
  "right": "Monitor for a leader and for successful proposals, not for member count, and make clients re-establish watches and leases on session loss.",
  "why": "A minority of nodes can be perfectly healthy and unable to commit anything, and a client holding a stale watch waits forever for a lease it has already lost. You catch it by alarming on leader presence and proposal failures, and by reading the term and index per member."},
]

PAGE["interview"] = [
 {"q": "Why is a timeout harder than an error?",
  "a": "An error tells you the work did not happen, or at least that the receiver rejected it. A timeout tells you nothing: the request may have been lost on the way, the work may have completed with the response lost on the way back, or the receiver may still be working. That is partial failure, and the only safe responses are a retry with an idempotency key or a reconciliation that reads the state before acting."},
 {"q": "What does CAP actually say, and what does it leave out?",
  "a": "That during a network partition a system can be consistent or available, not both, and that partitions are unavoidable in a real network. What it leaves out is the normal case, which PACELC adds: when there is no partition, you still choose between latency and consistency on every operation. The useful engineering version is per endpoint, not per database: which reads may be stale, and by how much."},
 {"q": "How do you order events from different machines?",
  "a": "Not by wall clock. Clocks drift and get corrected backwards, so timestamps from different nodes are approximations. What you can have is causality, through logical clocks, or a total order for one entity through a sequence assigned by the single writer that owns it. In practice most business systems use the second: one writer per entity, a monotonic sequence, and the sequence is what readers sort by."},
 {"q": "What is quorum, and what does W plus R greater than N guarantee?",
  "a": "A write is acknowledged by W of N replicas and a read consults R. If W plus R is greater than N, the read set overlaps the write set, so a read sees the latest acknowledged write. It guarantees that for a single key, and it does not give read-your-writes for a user, because the read may be served before the user's own write has been replicated everywhere. That last part is an application concern, usually handled by routing the user's reads to the primary briefly."},
 {"q": "Why is exactly-once delivery impossible, and what do you build instead?",
  "a": "Because a sender that does not receive an acknowledgement cannot know whether the message arrived, so it must retry, and the receiver cannot distinguish the retry from a new message without a key. What you build is exactly-once effect: the receiver deduplicates on a caller-supplied key, storing the key and the effect in one transaction, and returns the stored response on a duplicate."},
 {"q": "What does consensus give you, and what does it cost?",
  "a": "Agreement on a single value or an ordered log, which is the foundation of leader election, distributed locks and replicated configuration. It costs availability during a partition, because a majority is required to make progress, and it costs a round trip per decision. That is why consensus is used for small, critical state, such as cluster membership or locks, and not for the main data path of a high volume service."},
 {"q": "Why is two-phase commit avoided across services?",
  "a": "Because the coordinator is a single point of failure and prepared participants hold locks until they hear a decision, which can be indefinitely. A coordinator crash can leave a service unable to proceed for as long as the outage lasts, which turns a small failure into a large one. Inside one database it is fine, because the coordinator is the database. Across services, most systems use local transactions with compensations and accept the extra work of making each step idempotent."},
 {"q": "How do you detect a failed node without false positives?",
  "a": "You cannot do it perfectly, because a slow node and a dead node look the same from outside. So you tune the trade: a shorter timeout fails over faster and fails over wrongly more often, and a longer one is safer and slower. The way to make the trade safe is to ensure that a false positive costs availability rather than correctness, which means fencing the old leader before promoting a new one."},
 {"q": "What is the difference between a saga and a distributed transaction?",
  "a": "A distributed transaction is atomic: it commits everywhere or nowhere, with isolation along the way, and it needs a coordinator. A saga is a sequence of local transactions, each committed immediately, with a compensating action for each step if a later step fails. A saga gives up isolation and atomicity, so intermediate states are visible and compensations must be idempotent, in exchange for availability and no global locks."},
 {"q": "What would you check first in a distributed system that is behaving oddly?",
  "a": "Whether the problem is uniform or partial, because partial is the signature of a distributed fault: one replica, one zone, one clock, one connection pool. Then the clocks and the lag, since ordering and staleness bugs look like application logic bugs. Then the retry and timeout configuration on both ends, because a mismatch there turns a small slowdown into a duplicate or an outage."},
]

PAGE["practice"] = [
 {"task": "Take one write path and make it idempotent: a caller-supplied key, a record of keys stored with the effect, and a stored response returned on a duplicate. Then drop the response on purpose and count the effects.",
  "good": "One effect after a dropped response and a retry, and the retry returns the original result rather than an error. You can also explain why checking before the effect would have failed under two concurrent attempts."},
 {"task": "Instrument clock offsets between two nodes and compare an event timeline sorted by wall clock against one sorted by a per-entity sequence.",
  "good": "You can name the offset between the nodes and find at least one pair of events whose order differs between the two sortings. The reader now sorts by sequence, and the sequence is visible in the output."},
 {"task": "Write the PACELC answer per endpoint for one service: what happens during a partition, and what you pay in latency when there is none.",
  "good": "Every endpoint has an answer, and at least one of them is a deliberate trade you had not written down before, usually a read replica. You can say which stale answers are acceptable and for how long, and the monitoring checks that bound."},
]

PAGE["next"] = [
 ["Designing Data-Intensive Applications: replication and partitioning chapters", "https://dataintensive.net/"],
 ["Raft: the understandable consensus algorithm, original paper", "https://raft.github.io/raft.pdf"],
 ["Jepsen: consistency analysis of real distributed databases", "https://jepsen.io/analyses"],
 ["AWS: timeouts, retries and backoff with jitter", "https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/"],
]

COMPANY = [
 {"title": "A payments platform that made every write retryable",
  "context": "A payments platform calling three external providers, each with its own timeout behaviour, and a client that retried on any error. Duplicate charges appeared in a long tail, roughly a dozen a week, always during provider slowdowns. The fix was not a better timeout: it was a key that made a retry the same request, applied to every write in the system over one quarter.",
  "flow": [
   {"step": "Measure the duplicates before changing anything, by key and by provider.",
    "code": r"""SELECT provider, count(*) AS dup_charges FROM (
  SELECT provider, order_id FROM charges GROUP BY 1,2 HAVING count(*) > 1) d GROUP BY 1;
-- provider-a 61, provider-b 8, provider-c 3   (last 90 days)"""},
   {"step": "Read the client's retry policy, which is where the duplicate is born.",
    "code": r"""# retries on any error, including timeouts, with no key
retry(3, on: [Timeout, ConnectionError, ServerError]) { post("/charge", body) }"""},
   {"step": "Give every write a key derived from the business action, not from the attempt.",
    "code": r"""key = f"{order_id}:charge"          # stable across retries, unique per action
post("/charge", body, headers={"Idempotency-Key": key})"""},
   {"step": "Store the key with the effect in one transaction, and return the stored result on a duplicate.",
    "code": r"""BEGIN;
INSERT INTO idempotency (key, response) VALUES ($1, NULL) ON CONFLICT DO NOTHING RETURNING key;
-- duplicate: SELECT response and return it; no second call to the provider
INSERT INTO charges (...) VALUES (...);
COMMIT;"""},
   {"step": "Verify with fault injection: drop responses and slow the provider, then count.",
    "code": r"""# 1 in 20 responses dropped, provider latency +800ms, 10,000 orders
# before: 47 duplicates. after: 0, and 100% of retries returned the original charge id"""},
  ],
  "failures": [
   {"what": "The client retried on timeout without any key, treating a timeout as a failure.",
    "why": "A provider that succeeded but whose response was lost received a second, distinct charge request, and it behaved correctly by charging again.",
    "fix": "Every write carries an idempotency key derived from the business action, and the receiver stores it with the effect."},
   {"what": "Two services generated the key from a random UUID per attempt.",
    "why": "The key changed on every retry, so the deduplication table saw a new key each time and provided no protection at all while looking implemented.",
    "fix": "Keys are derived from the action, and a test asserts that two attempts of the same action produce the same key."},
   {"what": "The reconciliation job compared provider records to internal records by timestamp.",
    "why": "Clocks differed by up to 400ms between the platform and the provider, so the comparison produced false duplicates and hid real ones.",
    "fix": "Reconciliation matches on the idempotency key, which both sides store, rather than on time."},
  ],
  "question": "Why not just stop retrying? Because a timeout is the most common outcome during a provider slowdown, and not retrying turns a transient blip into a failed payment. The retry is correct; the missing key was the bug."},
 {"title": "A scheduling product that lost an hour of bookings",
  "context": "A scheduling product running three etcd nodes for locks and configuration, and a booking service that took a distributed lock per slot. A network fault split the cluster for forty seconds, the lock service could not commit, and the booking service queued writes instead of failing them. When the partition healed, the queue drained and double booked eleven slots.",
  "flow": [
   {"step": "Read the cluster timeline, with term and index per member.",
    "code": r"""# 10:02:11 node-1 loses contact with node-2 and node-3
# 10:02:11 node-1 cannot commit (minority of 1), node-2 and node-3 keep a majority of 2
# 10:02:51 partition heals, node-1 rejoins at an older index"""},
   {"step": "Read the client's behaviour, which is where the double booking came from.",
    "code": r"""# on lock acquisition failure the client queued the request and retried for 60s
# so eleven bookings were attempted against locks that were never held"""},
   {"step": "Fix the client: a lock that cannot be acquired is a refusal, not a delay.",
    "code": r"""# fail fast with a retryable error, and let the user see it
if !lock.TryAcquire(ctx, 200*time.Millisecond) { return ErrSlotBusy }"""},
   {"step": "Make the booking itself safe without a lock, because locks are an optimisation and not a correctness guarantee.",
    "code": r"""-- a unique constraint on the slot, which is the real guarantee
INSERT INTO bookings (slot_id, user_id) VALUES ($1,$2)
ON CONFLICT (slot_id) DO NOTHING RETURNING id;   -- no row means taken"""},
   {"step": "Verify with a partition drill and a concurrent booking burst.",
    "code": r"""# partition the etcd cluster for 40s during a burst of 500 bookings on 50 slots
# before: 11 double bookings. after: 0, and 38 users saw a clean 'slot taken' error"""},
  ],
  "failures": [
   {"what": "The booking service queued writes when the lock service could not commit.",
    "why": "A queued write is a decision to proceed without the lock, so when the partition healed the queue drained and two users were granted the same slot.",
    "fix": "A lock that cannot be acquired now returns a retryable error to the user, and the database constraint enforces uniqueness regardless."},
   {"what": "The uniqueness of a booking lived only in the lock protocol.",
    "why": "The lock is a coordination mechanism with a failure window, and the data model had no constraint, so any lock failure became a data corruption.",
    "fix": "A unique index on the slot is the guarantee, and the lock is now only an optimisation that reduces contention."},
   {"what": "The dashboard showed three healthy members throughout.",
    "why": "Member count stayed at three while one member was in a minority and the cluster could not make progress, so the outage looked like an application problem.",
    "fix": "Alarms on leader presence and proposal failure rate, plus a panel for raft term and index per member."},
  ],
  "question": "Why keep the lock at all if the database enforces uniqueness? Because contention on a hot slot is expensive, and the lock keeps most requests out of the database. The difference is that the lock is now allowed to fail without corrupting anything."},
]

PROJECTS = [
 {"title": "Make a write path idempotent and prove it",
  "brief": "Add an idempotency key to one write path, store it with the effect, and then break the network on purpose to show that a retry cannot duplicate the effect.",
  "time": "An evening",
  "stack": "Any service with a database, and a proxy you can use to drop responses",
  "steps": [
   {"text": "Derive the key from the business action, not from the attempt.",
    "code": r"""key = f"{order_id}:charge"     # same on every retry of the same action"""},
   {"text": "Store the key and the effect in one transaction, with the response for duplicates.",
    "code": r"""INSERT INTO idempotency (key) VALUES ($1) ON CONFLICT DO NOTHING RETURNING key;"""},
   {"text": "Drop the first response after the write and confirm the client retries.",
    "code": r"""# proxy rule: drop the response of the first POST /charges per key"""},
   {"text": "Count the effects and check the retry's response.",
    "code": r"""SELECT count(*) FROM charges WHERE order_id='o-1201';   -- must be 1"""},
  ],
  "done": ["One effect after a dropped response and a retry",
           "The retry returning the original result rather than an error",
           "A test in the suite that does the drop, not a manual experiment",
           "A note on what happens if the process dies between the effect and the commit"],
  "learn": "Exactly-once effect is a storage decision made by the receiver, and it is the only thing that makes a retry safe against partial failure."},
 {"title": "Find a clock bug with two nodes",
  "brief": "Run two instances of a small service, have each record events with a wall clock, offset one clock, and show that a timeline sorted by time is wrong while a sequence from one writer is right.",
  "time": "An evening",
  "stack": "Two processes, a shared database, and permission to change the clock or simulate drift",
  "steps": [
   {"text": "Write events from both nodes for the same entity, with wall clock and node id.",
    "code": r"""INSERT INTO events (entity, node, created_at) VALUES ('o-1201','node-b', now());"""},
   {"text": "Offset one node's clock by 50ms and repeat.",
    "code": r"""# date -s or a container clock adjustment, or store a synthetic offset column"""},
   {"text": "Sort by created_at and by a per-entity sequence, and compare.",
    "code": r"""SELECT type FROM events WHERE entity='o-1201' ORDER BY created_at;
SELECT type FROM events WHERE entity='o-1201' ORDER BY seq;"""},
   {"text": "Fix the reader to order by sequence and show it in the output.",
    "code": r"""# the support view shows seq, so a wrong order is visible rather than plausible"""},
  ],
  "done": ["A concrete pair of events whose order differs between the two sortings",
           "The measured offset between the nodes",
           "A reader that orders by sequence and displays it",
           "A written rule for the team about which clock is authoritative for what"],
  "learn": "Wall clocks are for display, and the order of events has to come from something that one writer controls."},
 {"title": "Break a cluster and read what the client does",
  "brief": "Take a three node cluster with a leader, partition it, and record what the client does at each moment: fail fast, queue, or wait forever. Then fix the client until a partition costs a fast, honest error.",
  "time": "A weekend",
  "stack": "etcd or any Raft-based store, a client, and network control (iptables, toxiproxy, or a container network)",
  "steps": [
   {"text": "Record the cluster state through a partition: term, index, leader.",
    "code": r"""etcdctl endpoint status --cluster -w table   # once a second through the fault"""},
   {"text": "Record the client: request rate, error rate, and latency.",
    "code": r"""# the failure you are looking for: requests that neither succeed nor fail"""},
   {"text": "Fix the client to fail fast and to re-establish watches on session loss.",
    "code": r"""if !lock.TryAcquire(ctx, 200*time.Millisecond) { return ErrBusy }"""},
   {"text": "Re-run the same partition and compare.",
    "code": r"""# before: 40s partition, 11 minutes of failed writes
# after:  40s partition, 40s of fast errors, immediate recovery"""},
  ],
  "done": ["A timeline of cluster state and client behaviour during the same fault",
           "A client that fails fast rather than queueing during a partition",
           "Watches and leases re-established on session loss, with a metric",
           "An alarm on leader presence and proposal failures, not on member count"],
  "learn": "A partition is a correctness event for the cluster and a user experience event for the client, and most of the outage time lives in the client."},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "debugging", "practical",
 "fundamentals", "system design", "practical", "debugging",
 "fundamentals", "system design",
]

DIAGRAMS = {"concept": {
 "Partial failure and the timeout": {
  "svg": chain([
   {"t": "Client sends", "s": "one request, with a deadline it can afford", "f": "fails here: no deadline means the client waits for as long as the server takes"},
   {"t": "Network", "s": "delivers the request, or drops it, or delays it", "f": "fails here: a dropped request looks exactly like a slow server"},
   {"t": "Server commits", "s": "does the work and writes the effect", "f": "fails here: the work is done and nobody will ever know"},
   {"t": "Response", "s": "travels back to the client", "f": "fails here: the response is lost and the client has no idea the work succeeded"},
   {"t": "Timeout fires", "s": "the client gives up waiting", "f": "fails here: the client treats an unknown outcome as a failure"},
   {"t": "Retry", "s": "sends the same intent again", "f": "fails here: without an idempotency key the effect happens twice"},
  ]),
  "caption": "Six places a request can fail, and the one where the duplicate is created.",
  "steps": steps(
   ("Client sends", "issues a request with a deadline it can afford to wait", "a request, and a budget in milliseconds", "without a deadline the client waits as long as the server takes, which during an incident is forever and holds a thread the whole time"),
   ("Network", "carries the request to the server, or does not", "packets, which may be dropped, delayed or duplicated", "a dropped request and a slow server are indistinguishable from the client, so the timeout cannot tell you which one you have"),
   ("Server commits", "does the work and writes the effect", "a durable change, and a response to send", "the work can complete while the acknowledgement is lost, which is the case every duplicate charge comes from"),
   ("Response", "travels back with the result", "a status code and a body, or nothing", "a lost response leaves the client in the unknown state, and there is no protocol that removes this possibility entirely"),
   ("Timeout fires", "ends the client's wait", "an error the client raises locally, not from the server", "the client now has to decide what a timeout means, and treating it as a failure is the decision that creates duplicates"),
   ("Retry", "sends the same intent again", "a second request carrying the same idempotency key", "without a key the receiver sees a new request and does the work again, which is why the key belongs to the action and not to the attempt"),
  ),
 },
 "Consensus and leader election": {
  "svg": chain([
   {"t": "Cluster", "s": "three or five nodes holding the same log", "f": "fails here: an even number of nodes adds a failure mode without adding tolerance"},
   {"t": "Election", "s": "a candidate asks for votes and needs a majority", "f": "fails here: two candidates split the vote and the cluster waits for a new term"},
   {"t": "Leader", "s": "accepts writes and replicates them", "f": "fails here: a leader that cannot reach a majority keeps accepting writes it cannot commit"},
   {"t": "Replication", "s": "a majority acknowledges the entry", "f": "fails here: an entry committed on a minority can be lost when the majority moves on"},
   {"t": "Partition", "s": "splits the cluster into a majority and a minority", "f": "fails here: the minority keeps answering reads and looks healthy"},
   {"t": "Heal", "s": "the minority rejoins and adopts the majority's log", "f": "fails here: uncommitted writes on the old leader are discarded, which is correct and surprising"},
  ]),
  "caption": "How a cluster agrees on a leader, and what a partition does to the side that loses.",
  "steps": steps(
   ("Cluster", "holds replicated state and needs one writer at a time", "a log, and a membership list", "an even sized cluster cannot break ties, so it tolerates fewer failures than the odd number below it while costing the same"),
   ("Election", "turns a candidate into a leader with a majority of votes", "vote requests, and a term number that orders elections", "two candidates in the same term split the vote, and the cluster waits for a randomised timeout, which is a real delay during an incident"),
   ("Leader", "accepts writes and orders them in the log", "entries, and a heartbeat to followers", "a leader cut off from the majority may keep accepting writes for a moment, and those writes cannot commit, so the client must see them fail"),
   ("Replication", "commits an entry once a majority has it", "the entry, and an index that says where each follower is", "an entry acknowledged by a minority can be discarded when a new leader is elected, so an acknowledgement from a minority is not durability"),
   ("Partition", "splits the cluster into a side with a majority and a side without", "heartbeats that stop arriving", "the minority keeps serving reads and reporting healthy members, which is why a member count dashboard shows green during an outage"),
   ("Heal", "brings the minority back and makes it adopt the majority's log", "the majority log, which overwrites the minority's uncommitted entries", "writes the old leader accepted and reported as success disappear, which is correct behaviour and needs to be understood before an incident"),
  ),
 },
}}

VIDEOS = {
 "The network drops, delays and duplicates": {
  "id": "ajjOEltiZm4", "title": "Distributed Systems | Distributed Computing Explained",
  "channel": "The TechCave", "length": "15:18", "views": "222.7K",
  "why": "Fifteen minutes on what changes when work leaves one machine: the network between the parts, and the failure modes that come with it. The clearest plain language introduction here."},
 "Partial failure and the timeout": {
  "id": "twJbNWJLEMg", "title": "Give Me 40 Minutes, I'll Make Distributed Systems Click Forever",
  "channel": "Zachary Huang", "length": "40:17", "views": "31.5K",
  "why": "Forty minutes that build the failure model from the ground up, including why a timeout leaves you not knowing what happened. Long, and worth it once: this is the mental model the rest of the page assumes."},
 "Clocks, ordering and causality": {
  "id": "x-D8iFU1d-o", "title": "Distributed Systems 4.1: Logical time",
  "channel": "Martin Kleppmann", "length": "24:01", "views": "124K",
  "why": "A university lecture from the author of Designing Data-Intensive Applications, on why physical clocks cannot order events and what logical time does instead. The best treatment of this anywhere free."},
 "Consensus and leader election": {
  "id": "IujMVjKvWP4", "title": "Understand RAFT without breaking your brain",
  "channel": "ankush", "length": "8:50", "views": "80K",
  "why": "Eight minutes on Raft: terms, votes, and why a leader that cannot reach a majority must step down. It gets to the intuition quickly, which is what you need before reading the paper."},
 "CAP and PACELC, stated properly": {
  "id": "VdrEq0cODu4", "title": "CAP Theorem in System Design Interviews",
  "channel": "Hello Interview", "length": "13:56", "views": "281.9K",
  "why": "Fourteen minutes that treat CAP as a statement about partitions rather than a menu, which is the correction this concept is about. It stops at CAP, so read this page for the PACELC half."},
 "Replication, quorums and read your writes": {
  "id": "uNxl3BFcKSA", "title": "Distributed Systems 5.2: Quorums",
  "channel": "Martin Kleppmann", "length": "9:36", "views": "54.1K",
  "why": "Ten minutes on why W plus R greater than N gives you an overlap, and what it does not give you. It is the precise version of the quorum arithmetic this concept asks you to use per request."},
 "Idempotency, and why exactly-once is a myth": {
  "id": "LI5Yrbo8q-I", "title": "Idempotency Explained in 5 Minutes",
  "channel": "Escoding", "length": "7:44", "views": "2.5K",
  "why": "Eight minutes on what idempotency means for a write and how a key makes a retry safe, which is the fix for the duplicate charge on this page. Small channel at 2.5K views, and short enough to watch before implementing it."},
 "Two-phase commit and its distributed alternative": {
  "id": "DOFflggE_0Q", "title": "Distributed Transactions Explained",
  "channel": "Hello Interview", "length": "14:46", "views": "338.5K",
  "why": "Fifteen minutes that put two-phase commit and sagas next to each other and say why most systems choose the second, which is exactly the comparison this concept makes. The largest audience of anything here for good reason."},
}
