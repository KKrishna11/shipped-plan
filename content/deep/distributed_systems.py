# -*- coding: utf-8 -*-
"""Deep page: Distributed systems."""

PAGE = {
    'title': 'Distributed Systems',
    'standfirst': 'A distributed system is one where a machine you have never met can make yours stop working. Everything hard about it comes from three facts: the network drops messages, you cannot tell a slow machine from a dead one, and two machines cannot agree on what time it is. This page is the mechanics that follow, and the patterns that exist because of them.',
    'what': {
     'plain': 'A distributed system is several computers cooperating over a network to look like one. The cooperation needs three things that a single machine gets for free: agreement on order, agreement on state, and a way to know whether the other party is alive. Each of those becomes a protocol with edge cases, because messages arrive late, arrive twice, or do not arrive, and because no node can see the whole system at once.',
     'picture': 'A client sends a request, the server commits it, and the response is lost. The client retries. The server has no idea the retry is the same request, so it commits twice, and the customer is charged twice. Nothing failed in the sense of an exception: every component behaved correctly given what it could see. That is the shape of most distributed bugs, and it is why idempotency, not retries, is the first thing to get right.',
     'aside': 'The single most useful habit here is to stop asking whether a node is up and start asking what a node can know. Every design decision in this area is a decision about what information a component is allowed to act on, and every outage is usually a component acting on information that was true a moment ago.',
    },
    'why': {
     'problem': 'One machine has a ceiling on capacity, a ceiling on durability, and no answer at all when the datacentre loses power. Spreading work across machines is how systems get bigger and survive failures, and the moment there is more than one machine, every assumption a function call made becomes a protocol problem.',
     'before': 'Before distributed systems were the default, correctness came from a transaction on one database and a queue for the slow parts. The change came with scale and with geography: data had to live in more than one place, services had to be owned by different teams, and the single database could no longer be the place where all the ordering happened.',
     'aside': 'Distributed systems are also where the theory earns its keep. CAP, linearizability, quorums and logical clocks are not interview trivia; each one tells you which failures a design can survive and which it is quietly hoping will not happen.',
    },
    'concepts': [
     {
      'name': 'The network drops, delays and duplicates',
      'body': 'A network is not a wire with a known latency; it is a queue you do not control, and three failures follow from that. A message can be lost, so every protocol that needs an answer has a timeout and a retry. A message can be delayed by seconds or minutes, so a reply that arrives late is indistinguishable from a reply that arrived now, which is why a request id and a deadline travel with the call. A message can be duplicated, so a retry may deliver the same request twice and the receiver must be able to tell. The worked case that catches everyone: a client sends a charge, the server processes it, the reply is lost, the client times out and retries, and the customer is charged twice. Nothing in that sequence is a bug in either process. The fix is not a better network, it is a design where the retry is harmless: an idempotency key the server records, a deadline the server honours, and a client that treats "I do not know" as a state rather than as failure. Every other section on this page is a consequence of this one.',
      'code': r'''import socket, time, uuid

def call_with_deadline(host, port, payload, deadline_s=2.0, attempts=3):
    request_id = str(uuid.uuid4())          # the same id on every retry
    end = time.monotonic() + deadline_s
    for attempt in range(1, attempts + 1):
        remaining = end - time.monotonic()
        if remaining <= 0:
            break
        with socket.create_connection((host, port), timeout=remaining) as sock:
            sock.sendall((request_id + "\n" + payload).encode())
            try:
                reply = sock.recv(4096).decode().strip()
                return {"ok": True, "request_id": request_id, "reply": reply, "attempts": attempt}
            except socket.timeout:
                continue                    # the reply may still arrive later: same id, so a retry is safe
    return {"ok": False, "request_id": request_id, "state": "unknown"}

# "unknown" is a real outcome: the server may have applied the request.
# the caller resolves it by asking with the same request_id, not by sending a new one.''',
      'lang': 'python',
     },
     {
      'name': 'Partial failure and the timeout',
      'body': 'In a single process, an operation either returns or the process dies; in a distributed system, part of it can fail while the rest keeps serving, and the caller cannot see which part. That is why the timeout is the most important number in the design: it is the only thing that turns "waiting forever" into a decision. A timeout has to be a budget rather than a constant. The caller\'s deadline is passed down, each hop subtracts what it has already spent, and the innermost call gets what is left, or the outer deadline is already blown and the work should not start. Without that, a 3-second client timeout can sit behind a 30-second database timeout, and the client has given up while the server is still holding a transaction. And a timeout is not proof of failure: the work may have happened. That is why a timed-out write is followed by a status check or an idempotent retry, never by a fresh attempt at the same effect.',
      'code': '''class Db:
    def query(self, sql, *args, timeout_ms=None):
        return [{"id": args[0], "sku": "A1"}]

class Inventory:
    def check(self, sku, timeout_ms=None):
        return {"sku": sku, "available": 3}

db = Db()
inventory = Inventory()

import time

class Deadline:
    def __init__(self, budget_ms):
        self.expires = time.monotonic() + budget_ms / 1000.0

    def remaining_ms(self):
        return max(0, int((self.expires - time.monotonic()) * 1000))

def handler(deadline: Deadline):
    # the client gave us 800ms; keep 150ms to serialise the response and return it
    budget = deadline.remaining_ms() - 150
    if budget <= 0:
        return {"status": 504, "error": "deadline_exceeded"}

    # every downstream call gets the remaining budget, not its own default
    rows = db.query("select * from orders where id = $1", 1, timeout_ms=min(budget, 300))
    enriched = inventory.check(rows[0]["sku"], timeout_ms=deadline.remaining_ms() - 50)
    return {"status": 200, "order": rows[0], "stock": enriched}

# a timeout means "unknown", not "failed":
#   retry only with the same idempotency key, or check the state first''',
      'lang': 'python',
     },
     {
      'name': 'Clocks, ordering and causality',
      'body': 'Every machine has its own clock and they disagree, so a timestamp is not an ordering. Two writes a millisecond apart on different hosts can carry timestamps that say the opposite, and a last-write-wins rule will then delete the newer value. Physical clocks drift, NTP steps them backwards, and a container\'s clock can be wrong by seconds without anyone noticing. Three tools cover the cases. A monotonic clock for measuring durations inside one process, because the wall clock can jump. A logical clock for causality: a Lamport counter or a version vector tells you whether one event could have caused another, which is a weaker and more useful question than "which is later". And a database sequence or a single writer for the ordering you actually depend on, because the only reliable total order is the one a single component assigns. The practical rule: never order two writes from different machines by their wall-clock timestamps, and never use a timestamp as an idempotency key.',
      'code': '''import itertools

class LamportClock:
    def __init__(self):
        self.value = 0

    def tick(self):
        self.value += 1
        return self.value

    def observe(self, received):
        self.value = max(self.value, received) + 1
        return self.value

class VersionVector:
    def __init__(self, node):
        self.node = node
        self.seen = {}

    def bump(self):
        self.seen[self.node] = self.seen.get(self.node, 0) + 1
        return dict(self.seen)

    @staticmethod
    def compare(a, b):
        keys = set(a) | set(b)
        le = all(a.get(k, 0) <= b.get(k, 0) for k in keys)
        ge = all(a.get(k, 0) >= b.get(k, 0) for k in keys)
        if le and ge:
            return "equal"
        if le:
            return "a_happened_before_b"
        if ge:
            return "b_happened_before_a"
        return "concurrent"                  # the case a wall clock hides

a = VersionVector("node-a"); a.bump()
b = VersionVector("node-b"); b.bump()
print(VersionVector.compare(a.seen, b.seen))     # concurrent: needs a merge rule''',
      'lang': 'python',
     },
     {
      'name': 'Consensus and leader election',
      'body': 'Consensus is getting a group of machines to agree on one value despite some of them failing, and it is the primitive under leader election, distributed locks, configuration and any replicated log. Raft and Paxos both work the same way in outline: a proposal needs a majority, a majority of nodes remember it before it counts, and a leader is the node that can get a majority to accept its proposals. Two properties follow, and they are what interviews probe. Progress needs a majority, so a five-node cluster survives two failures and a three-node cluster survives one; two nodes cannot survive the loss of either, because there is no majority left. And a partition leaves the minority unable to make progress rather than making conflicting progress, which is what stops two leaders from both accepting writes. The part people miss is the cost: every write waits for a round trip to a majority, so consensus is for small, critical state, not for the bulk data path.',
      'code': '''QUORUM = 3          # a majority of five nodes

class RaftNode:
    def __init__(self, node_id, peers):
        self.id = node_id
        self.peers = peers
        self.term = 0
        self.voted_for = None
        self.log = []

    def request_vote(self, candidate_id, candidate_term):
        if candidate_term < self.term:
            return {"granted": False, "term": self.term}
        if candidate_term > self.term:
            self.term = candidate_term
            self.voted_for = None
        if self.voted_for in (None, candidate_id):
            self.voted_for = candidate_id
            return {"granted": True, "term": self.term}
        return {"granted": False, "term": self.term}

    def append(self, entry):
        self.log.append(entry)                 # the leader replicates, then commits
        return {"index": len(self.log) - 1, "term": self.term}

# a write is committed when a majority has it: with five nodes, three acks.
# with a partition of two and three, only the three can elect and commit.
# the two keep serving reads if you allow stale reads, and never accept writes.''',
      'lang': 'python',
     },
     {
      'name': 'CAP and PACELC, stated properly',
      'body': 'CAP says that during a network partition you can have consistency or availability, not both, and it says nothing about the other 99.9 percent of the time, which is why PACELC exists: if there is a Partition, choose Availability or Consistency; Else, choose Latency or Consistency. The useful reading is that consistency costs latency even when nothing is broken, because a consistent read has to consult a quorum rather than one replica. So the design question is not "is this CP or AP" but "which reads and writes in this system can tolerate a stale answer, and what does a stale answer cost". A product page can serve a five-second-old price; a balance before a transfer cannot. Systems end up mixed: quorum reads for the ledger, single-replica reads for the catalog, and a per-operation choice rather than one global label. And a partition does not have to be a network split: a slow replica that misses its deadline is a partition from the client\'s point of view.',
      'code': '''# the same store, three read paths, chosen per operation rather than per system
POLICY = {
    "ledger.balance":     {"read": "quorum",  "write": "quorum",  "why": "a stale balance authorises a double spend"},
    "catalog.product":    {"read": "local",   "write": "quorum",  "why": "five seconds of stale price is acceptable"},
    "cart.contents":      {"read": "local",   "write": "local",   "why": "conflicts merge, availability wins"},
    "session.revocation": {"read": "quorum",  "write": "quorum",  "why": "a revoked token must not keep working"},
}

def read(store, key, policy=POLICY):
    rule = policy[key.split(":")[0]]["read"]
    if rule == "quorum":
        values = store.read_replicas(key, n=3)
        return store.newest_by_version(values)      # consistent, costs a round trip
    return store.read_local(key)                    # fast, may be stale

# PACELC: even with no partition, the quorum read above is slower than the local one.
# that latency is the price of consistency, paid on every request, not just during failures.''',
      'lang': 'python',
     },
     {
      'name': 'Replication, quorums and read your writes',
      'body': "Replication keeps copies so a failure is survivable and reads can scale, and the quorum arithmetic is the part worth knowing: with three replicas, a write acknowledged by two and a read served by two will overlap in at least one node, so the read sees the write. In general, write plus read must exceed the replica count, which is why two plus two of three works and one plus one does not. That gives consistency at the cost of latency on both paths. The user-facing problem that quorums do not solve is read your writes: a user updates a profile, the next request is routed to a replica that has not caught up, and their change appears to have vanished. The fixes are sticky routing for a session, reading from the leader for a short window after a write, or passing the write's version and having the replica wait until it has applied it. All three are cheap; the failure they prevent is one of the most common bug reports in any product with replicas.",
      'code': '''class QuorumStore:
    def __init__(self, replicas, n=3):
        self.replicas = replicas
        self.n = n

    def write(self, key, value, version):
        acks = [r.put(key, value, version) for r in self.replicas[: self.n]]
        if sum(1 for a in acks if a) < (self.n // 2 + 1):
            raise IOError("write quorum not reached")
        return version

    def read(self, key, min_version=None):
        results = [r.get(key) for r in self.replicas[: self.n]]
        if min_version is not None:
            # read-your-writes: a replica that has not caught up cannot answer
            results = [r for r in results if r and r["version"] >= min_version]
        if len(results) < (self.n // 2 + 1):
            raise IOError("read quorum not reached")
        return max(results, key=lambda r: r["version"])

# W + R > N: 2 + 2 > 3, so the sets overlap and a read sees the latest write.
# the session keeps the version it just wrote and passes it as min_version.''',
      'lang': 'python',
     },
     {
      'name': 'Idempotency, and why exactly-once is a myth',
      'body': 'Exactly-once delivery is not achievable over a network that can lose an acknowledgement, because the sender can never distinguish a lost message from a lost reply. What is achievable is at-least-once delivery with an idempotent effect, and that combination is what people mean when they say exactly-once. The mechanics are always the same: the client generates a key per intent, the server records the key with the result under a unique constraint, and a replay returns the recorded result instead of repeating the effect. The key has to be generated before the first attempt and reused on every retry, which is why a key derived from the request body beats one generated inside the retry loop. For a consumer, the same idea appears as deduplication on the message id, stored in the same transaction as the effect, or as an upsert keyed on the business key. The test of a design is simple: send the same request twice and check that the world changed once.',
      'code': '''import sqlite3, uuid

db = sqlite3.connect(":memory:")
db.execute("create table charges (key text primary key, amount int, result text)")
db.execute("create table balance (id int primary key, amount int)")
db.execute("insert into balance values (1, 1000)")

def charge(idem_key, amount):
    try:
        with db:                                  # one transaction: key and effect together
            db.execute("insert into charges (key, amount, result) values (?, ?, 'ok')", (idem_key, amount))
            db.execute("update balance set amount = amount - ? where id = 1", (amount,))
        return {"status": "charged", "key": idem_key}
    except sqlite3.IntegrityError:
        row = db.execute("select result from charges where key = ?", (idem_key,)).fetchone()
        return {"status": "replayed", "key": idem_key, "result": row[0]}

key = str(uuid.uuid4())          # generated once, outside the retry loop
print(charge(key, 100))          # charged
print(charge(key, 100))          # replayed, balance unchanged
print(db.execute("select amount from balance").fetchone())   # (900,)''',
      'lang': 'python',
     },
     {
      'name': 'Two-phase commit and its distributed alternative',
      'body': 'Two-phase commit gives an atomic write across several databases: a coordinator asks every participant to prepare, they lock the rows and answer, and if all say yes the coordinator says commit and they do. It is correct and it is fragile, for one reason: the coordinator is a single point of failure between the two phases, and while it is down the participants hold locks and wait. That is why it is confined to short transactions inside one trust domain, and why microservices avoid it across service boundaries. The alternative is a saga: a sequence of local transactions, each with a compensating action, coordinated by an orchestrator or by events. It gives up atomicity for availability and eventual consistency, and it moves the hard part into the compensations, which are business operations rather than rollbacks: a refund is not an undo of a charge, and some steps cannot be compensated at all, which is why the ordering of steps matters.',
      'code': '''class Saga:
    def __init__(self):
        self.steps = []          # (name, do, undo)

    def add(self, name, do, undo):
        self.steps.append((name, do, undo))

    def run(self, ctx):
        done = []
        for name, do, undo in self.steps:
            try:
                ctx = do(ctx)
                done.append((name, undo))
            except Exception as exc:
                for done_name, done_undo in reversed(done):
                    done_undo(ctx)          # compensate in reverse order
                return {"status": "compensated", "failed_at": name, "error": str(exc), "ctx": ctx}
        return {"status": "completed", "ctx": ctx}

def reserve_stock(ctx):
    return {**ctx, "reservation": "r-1"}

def release_stock(ctx):
    ctx["reservation"] = None

def take_payment(ctx):
    if ctx.get("card_declined"):
        raise RuntimeError("card declined")
    return {**ctx, "payment": "p-1"}

def refund_payment(ctx):
    ctx["payment"] = "refunded"         # a business operation, not an undo

saga = Saga()
saga.add("reserve", reserve_stock, release_stock)
saga.add("pay", take_payment, refund_payment)
print(saga.run({"order_id": 4471, "card_declined": True}))''',
      'lang': 'python',
     },
     {
      'name': 'Backoff and jitter: the retry that does not cause the outage',
      'body': 'A retry is the right answer to a transient failure and the wrong answer to an overloaded service, and the difference is timing. Retry immediately and every client retries at once, which is how a small blip becomes a thundering herd: the service comes back, receives the same load it just failed under, and falls over again. So the delay grows exponentially, and it carries jitter, because without jitter every client that failed in the same second retries in the same second. Full jitter, a random delay between zero and the exponential ceiling, spreads the load best; equal jitter keeps half the ceiling and randomises the rest. Three additions make it safe: a cap on attempts, a cap on the delay so a client does not sleep for an hour, and a retry budget, so retries are a fraction of traffic rather than an amplifier of it. And retry only what is safe to retry: a timeout on a write is unknown, not failed.',
      'code': '''import random, time

def backoff_delays(attempts, base=0.1, cap=8.0, mode="full"):
    for attempt in range(attempts):
        ceiling = min(cap, base * (2 ** attempt))
        if mode == "full":
            yield random.uniform(0, ceiling)          # best spread under a herd
        else:
            half = ceiling / 2
            yield half + random.uniform(0, half)      # equal jitter: never tiny
    return

def call_with_retry(fn, attempts=5, budget=10.0, retryable=(TimeoutError, ConnectionError)):
    spent = 0.0
    for delay in backoff_delays(attempts):
        try:
            return fn()
        except retryable as exc:
            if spent + delay > budget:
                raise
            time.sleep(delay)
            spent += delay
    raise RuntimeError("retries exhausted")

print([round(d, 3) for d in backoff_delays(5)])
# a retry budget is the second half: if retries exceed 10% of requests, stop retrying
# and fail fast, because the service is overloaded rather than briefly unlucky.''',
      'lang': 'python',
     },
     {
      'name': 'Consistency models, from linearizable to eventual',
      'body': 'A consistency model is a promise about what a read may return, and naming the promise is how a distributed design gets reviewed. Linearizable is the strongest: every operation appears to take effect at a single instant, in real-time order, which is what a single-node database gives you and what a quorum read approximates. Sequential consistency keeps one global order but not real time. Causal consistency keeps the order of related events, so a reply never appears before the message it answers, which is what most collaboration software needs. Read-your-writes is a session guarantee rather than a global one. Eventual consistency promises only that replicas converge if writes stop, which is a real promise and a weak one. The interview move is to map each operation to the weakest model that is still correct: a catalog read is eventually consistent, a cart is causally consistent, a balance is linearizable, and a session token is read-your-writes. Anything stronger than that is latency you pay for nothing.',
      'code': '''MODELS = {
    "linearizable":     "one instant, real-time order: quorum or single leader",
    "sequential":       "one global order, not necessarily real time",
    "causal":           "related events keep their order; concurrent ones may differ",
    "read_your_writes": "a session sees its own writes, others may lag",
    "eventual":         "replicas converge once writes stop",
}

def weakest_model_for(operation):
    if operation in ("transfer", "debit", "token_revoke"):
        return "linearizable"
    if operation in ("reply_to_message", "order_status"):
        return "causal"
    if operation in ("profile_update", "settings"):
        return "read_your_writes"
    if operation in ("catalog_price", "recommendation", "view_count"):
        return "eventual"
    return "causal"

for op in ("transfer", "reply_to_message", "catalog_price", "profile_update"):
    print("%-18s %s" % (op, weakest_model_for(op)))

# the review question: for each operation, what does a stale read cost?
# if the answer is "a number that is five seconds old", eventual is fine.
# if the answer is "money moves twice", it is linearizable or nothing.''',
      'lang': 'python',
     },
     {
      'name': 'Split brain and fencing',
      'body': 'Split brain is two nodes both believing they are the leader, usually after a partition heals or a pause makes a node miss its lease renewal. Consensus prevents it for the leader election itself, because only the majority side can elect, but it does not prevent the old leader from acting on a request it accepted before it learned it was deposed. That is the gap fencing closes. Every leader takes a monotonically increasing token when it is elected, and every write it sends carries that token; the storage or the downstream service rejects any write with a token lower than the highest it has seen. The stale leader keeps talking, and its writes are refused. The same mechanism is a lease: a lock with an expiry is only safe if the resource it protects checks the token, because a paused process can wake up believing it still holds a lock that expired minutes ago. Locks without fencing are the classic production incident.',
      'code': '''class Storage:
    def __init__(self):
        self.highest_token = 0
        self.writes = []

    def write(self, token, key, value):
        if token < self.highest_token:
            return {"accepted": False, "reason": "stale leader", "highest": self.highest_token}
        self.highest_token = token
        self.writes.append((token, key, value))
        return {"accepted": True, "token": token}

class Leader:
    def __init__(self, storage, token):
        self.storage = storage
        self.token = token

    def put(self, key, value):
        return self.storage.write(self.token, key, value)

store = Storage()
old = Leader(store, token=7)
new = Leader(store, token=8)

print(new.put("order:4471", "paid"))       # accepted, highest becomes 8
print(old.put("order:4471", "refunded"))   # rejected: the old leader is fenced off

# a lease without this check is not a lock: a paused process can wake up after the
# lease expired and still believe it is the owner. the token is what the resource trusts.''',
      'lang': 'python',
     },
     {
      'name': 'Backpressure and overload',
      'body': 'Every service has a capacity, and a system without backpressure keeps accepting work past it, so latency rises, queues grow, and the failure arrives as a timeout rather than a refusal. Three mechanisms, in order of preference. Refuse early: a bounded queue and an admission check that returns 429 or 503 with a retry hint while the service can still answer quickly, which is kinder than accepting and timing out. Slow the producer: a pull-based consumer that fetches only when it has capacity, which is why queues with consumer-driven flow control survive spikes that push-based fan-out does not. And shed load by priority: drop the recommendation call to protect the checkout, rather than degrading both. What does not work is unbounded queues, because a queue does not remove work, it moves the failure to the point where the work is stale. The metric that tells you it is happening is queue depth and time-in-queue, not error rate: a saturated system often shows a perfect error rate right up until it collapses.',
      'code': '''import time

class TokenBucket:
    def __init__(self, rate_per_s, burst):
        self.rate = rate_per_s
        self.burst = burst
        self.tokens = float(burst)
        self.updated = time.monotonic()

    def allow(self, cost=1.0):
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.updated) * self.rate)
        self.updated = now
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False

bucket = TokenBucket(rate_per_s=50, burst=100)

def admit(request):
    cost = 5.0 if request["path"].startswith("/search") else 1.0     # expensive routes cost more
    if not bucket.allow(cost):
        return {"status": 429, "headers": {"retry-after": "1"}}      # refuse while still fast
    return {"status": 200}

print(admit({"path": "/search"}))
print(admit({"path": "/health"}))

# the queue version: bounded, and the producer blocks or drops rather than growing
#   if queue.qsize() > 1000: return {"status": 503, "error": "overloaded"}''',
      'lang': 'python',
     },
     {
      'name': 'Consistent hashing',
      'body': 'Modulo hashing spreads keys over nodes and then fails at the thing that matters: add one node to ten and almost every key moves, which invalidates every cache entry and rebalances every partition at once. Consistent hashing fixes that by placing nodes and keys on a ring and assigning each key to the next node clockwise, so adding a node moves only the keys between it and its predecessor, about one over n of the data. The refinement that makes it practical is virtual nodes: each physical node appears many times on the ring, which evens out the distribution and lets a bigger machine take a bigger share. The cost is memory for the ring and a lookup per request, and the failure mode is a hot key that lands on one node regardless of the hashing. That is why real systems combine it with a bounded load: a node that is over its share passes work on, or the key space is split by range rather than by hash.',
      'code': '''import bisect, hashlib

class Ring:
    def __init__(self, nodes, vnodes=100):
        self.ring = []
        self.owner = {}
        for node in nodes:
            for i in range(vnodes):
                point = self._hash("%s#%d" % (node, i))
                self.ring.append(point)
                self.owner[point] = node
        self.ring.sort()

    @staticmethod
    def _hash(key):
        return int(hashlib.md5(key.encode()).hexdigest()[:8], 16)

    def node_for(self, key):
        point = self._hash(key)
        idx = bisect.bisect(self.ring, point) % len(self.ring)
        return self.owner[self.ring[idx]]

before = Ring(["cache-a", "cache-b", "cache-c"])
after = Ring(["cache-a", "cache-b", "cache-c", "cache-d"])

keys = ["user:%d" % i for i in range(10_000)]
moved = sum(1 for k in keys if before.node_for(k) != after.node_for(k))
print("moved %.1f%% of keys when adding a node" % (100.0 * moved / len(keys)))
# ~25% with four nodes and virtual nodes; modulo hashing would move ~75%''',
      'lang': 'python',
     },
     {
      'name': 'Rebalancing and hotspots',
      'body': "Data and traffic are never evenly distributed, and the distribution changes: one customer grows, one video goes viral, one partition key turns out to hold every null. A hotspot is a partition that receives a disproportionate share, and the symptom is one node at full CPU while the rest idle, or one consumer lagging while its peers are caught up. Three responses, in order. Split the hot key: if the key is a customer, add a shard suffix and fan the read out, which turns one hot partition into n warm ones at the cost of a scatter-gather. Move the partition: a rebalancing policy that reacts to measured load rather than to a hash, which is what Kafka's partition reassignment and most managed stores do. And isolate it: give the heavy tenant its own partition or its own deployment, which is often cheaper than making the shared path handle the outlier. What you should not do is rehash everything on every change, because a rebalance that moves all the data is an outage with extra steps.",
      'code': '''def shard_for(customer_id, suffixes=8):
    # a hot customer is spread over n partitions instead of landing on one
    return "orders-%d" % (hash(customer_id) % suffixes)

def read_customer_orders(customer_id, shards, suffixes=8):
    results = []
    for s in range(suffixes):
        results.extend(shards["orders-%d" % s].query(customer_id))
    return sorted(results, key=lambda r: r["created_at"], reverse=True)

# detecting the hotspot before a customer complains: per-partition rate, not the average
def hotspots(partition_rates, factor=3.0):
    mean = sum(partition_rates.values()) / len(partition_rates)
    return {p: r for p, r in partition_rates.items() if r > factor * mean}

print(hotspots({"p0": 120, "p1": 90, "p2": 1400, "p3": 80}))   # {'p2': 1400}

# the alternative to splitting the key is moving the partition: a rebalance that
# copies one partition to a quieter node, driven by measured load, not by the hash.''',
      'lang': 'python',
     },
     {
      'name': 'Failure detection and gossip',
      'body': 'You cannot detect a failure; you can only fail to receive an answer in time, and the two are different. A node that is slow is indistinguishable from a node that is down until it answers, which is why failure detectors are tuned rather than correct: a short timeout marks healthy-but-slow nodes as dead and triggers unnecessary failovers, a long one leaves traffic going to a dead node. The usual compromise is an adaptive detector that tracks the distribution of heartbeat arrivals and reports a suspicion level rather than a binary state, so a node that is usually fast is suspected quickly and a node that is usually slow is given more room. At cluster scale, heartbeats to every node do not scale, so membership spreads by gossip: each node periodically exchanges what it knows with a few peers, and suspicion propagates in logarithmic rounds. The design rule that follows: any action taken on a suspicion must be safe if the suspicion is wrong, which is what fencing and quorums are for.',
      'code': '''import statistics, time

class PhiAccrualDetector:
    # suspicion grows with the gap since the last heartbeat, relative to the usual gap

    def __init__(self, window=100):
        self.intervals = []
        self.last = None

    def heartbeat(self):
        now = time.monotonic()
        if self.last is not None:
            self.intervals.append(now - self.last)
            if len(self.intervals) > 100:
                self.intervals.pop(0)
        self.last = now

    def suspicion(self):
        if self.last is None or len(self.intervals) < 10:
            return 0.0
        mean = statistics.fmean(self.intervals)
        sd = statistics.pstdev(self.intervals) or 0.001
        elapsed = time.monotonic() - self.last
        return (elapsed - mean) / sd        # a z-score, not a boolean

d = PhiAccrualDetector()
for _ in range(12):
    d.heartbeat()
print("suspicion %.2f" % d.suspicion())     # ~0 while heartbeats arrive on time

# threshold at 8: suspicion above it is worth investigating, not proof of death.
# anything you do on suspicion (failover, reassignment) must be safe if it is wrong.''',
      'lang': 'python',
     },
     {
      'name': 'Circuit breakers and bulkheads',
      'body': 'A slow dependency is worse than a dead one, because a dead dependency fails fast while a slow one holds your threads and connections until your own service stops answering. Two patterns contain that. A circuit breaker wraps the call: after a threshold of failures it opens and returns an error immediately, then lets a few probes through after a cooldown and closes again if they succeed, so the dependency gets room to recover and your latency stops climbing. A bulkhead separates the resources per dependency, so a pool of ten connections for the recommendations service cannot consume the pool the checkout path needs; without it, one bad dependency starves everything that shares the pool. The numbers matter less than the shape: the breaker has to be per dependency and per instance, the fallback has to be a real answer rather than an exception, and the state has to be visible, because an open breaker is a fact about the dependency that belongs on a dashboard, not a line in a log.',
      'code': '''import time

class CircuitBreaker:
    def __init__(self, failure_threshold=5, cooldown_s=30):
        self.failures = 0
        self.threshold = failure_threshold
        self.cooldown = cooldown_s
        self.opened_at = None

    def state(self):
        if self.opened_at is None:
            return "closed"
        return "open" if time.monotonic() - self.opened_at < self.cooldown else "half_open"

    def call(self, fn, fallback):
        state = self.state()
        if state == "open":
            return fallback()                      # fail fast, do not queue
        try:
            result = fn()
            self.failures = 0
            self.opened_at = None
            return result
        except Exception:
            self.failures += 1
            if self.failures >= self.threshold:
                self.opened_at = time.monotonic()  # one probe after the cooldown
            return fallback()

breaker = CircuitBreaker()
print(breaker.call(lambda: {"stock": 3}, lambda: {"stock": None}))
print(breaker.state())

# a bulkhead is the other half: separate pools per dependency
POOLS = {"checkout": 20, "recommendations": 4}
# one saturated recommendations pool cannot take a checkout connection,
# which is the failure that turns one slow dependency into a total outage.''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'The duplicate charge that every component handled correctly',
      'problem': 'A customer is charged twice for one order. The client timed out, retried, and the payment service charged again. The client logs show one request, the service logs show two, and neither of them is wrong.',
      'steps': [
       {
        'text': "Read the client's view first, because the retry is where the story starts.",
        'code': '''# 09:41:02 POST /charges  -> no response, timeout at 2,000ms
# 09:41:04 POST /charges  -> 201 created
# one user action, two requests, because a timeout is not an answer''',
        'lang': 'bash',
       },
       {
        'text': "Read the service's view, which had no way to know the second request was the same one.",
        'code': '''# 09:41:02 charge ch-4471 created, response sent, response lost on the way back
# 09:41:04 charge ch-4472 created   <- different request as far as the service knows''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm there was no key, which is the actual defect.',
        'code': 'POST /charges {"order":"o-1201","amount":4999}   # no idempotency key, no client id',
        'lang': 'bash',
       },
       {
        'text': 'Add a key chosen by the caller, and store it with the effect in one transaction.',
        'code': '''BEGIN;
INSERT INTO idempotency (key) VALUES ('o-1201-charge') ON CONFLICT DO NOTHING RETURNING key;
-- duplicate: return the stored charge id, do not charge again
INSERT INTO charges (id, order_id, amount, idempotency_key) VALUES (...);
COMMIT;''',
        'lang': 'sql',
       },
       {
        'text': 'Verify with the same fault: drop the response on the way back and count the charges.',
        'code': '''# proxy rule: drop the first response after the server writes
# before: 2 charges per drop
# after:  1 charge, and the retry returns the original charge id with 200''',
        'lang': 'bash',
       },
      ],
      'final': 'A lost response made a retry indistinguishable from a new request. An idempotency key stored with the effect made the second delivery a lookup, and the same fault now produces one charge.',
     },
     {
      'title': 'The ordering bug that only appeared across two nodes',
      'problem': 'A support tool shows an order as shipped and then cancelled, when it was cancelled first and shipped never happened. The events are stored in two services, each with its own timestamp, and the timeline is assembled by sorting on time.',
      'steps': [
       {
        'text': 'Read the raw events with their node and clock, because the assembled view is already wrong.',
        'code': '''# node-a  cancelled  2026-12-14T10:41:03.104Z
# node-b  shipped    2026-12-14T10:41:03.118Z
# sorted by time: cancelled then shipped, so the tool shows a shipped order''',
        'lang': 'bash',
       },
       {
        'text': 'Check the clock offset between the nodes, which is the mechanism nobody instruments.',
        'code': '''# node-a: offset from NTP -38ms, node-b: +14ms
# so the 14ms gap in timestamps is 52ms of clock difference and an unknown real order''',
        'lang': 'bash',
       },
       {
        'text': 'Stop ordering across nodes by wall clock, and carry a sequence from the writer that owns the entity.',
        'code': '''-- one writer per order assigns seq, in the same transaction as the event
INSERT INTO events (order_id, seq, type) VALUES ('o-1201', nextval('order_seq'), 'cancelled');
SELECT type FROM events WHERE order_id='o-1201' ORDER BY seq;''',
        'lang': 'sql',
       },
       {
        'text': 'Fix the reader, which is where the bug is visible to a person.',
        'code': '''# order by seq, never by created_at, and show the seq in the support tool
# so a wrong timeline becomes impossible to display rather than hard to notice''',
        'lang': 'bash',
       },
       {
        'text': 'Verify by replaying a day of events and comparing the two orderings.',
        'code': '''# before: 41 orders out of 12,400 displayed out of order
# after:  0, and the seq is shown so a future bug is obvious''',
        'lang': 'bash',
       },
      ],
      'final': 'Two clocks 52ms apart decided the order of two events, and the reader sorted by wall clock. A per-entity sequence assigned by the owning writer made the timeline correct, and the reader now orders by it.',
     },
     {
      'title': 'The cluster that could not elect a leader during a partition',
      'problem': 'A three node etcd cluster loses one node to a network fault. The application cannot write for eleven minutes, and then recovers on its own. Nobody changed anything, and the cluster reports all three members healthy in the dashboard.',
      'steps': [
       {
        'text': "Read the cluster's own view, because healthy membership and a working quorum are different things.",
        'code': '''etcdctl endpoint status --cluster -w table
# 10.0.1.4  leader    term 41
# 10.0.2.7  follower  term 41
# 10.0.3.9  follower  term 39   <- cannot reach the leader, and cannot win an election''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm the mechanism: with three nodes and one unreachable, the other two still have a majority.',
        'code': '''# quorum of 3 is 2, so two reachable nodes can elect and commit
# unless the partition split them 1 and 1, which is what happened here for 40 seconds''',
        'lang': 'bash',
       },
       {
        'text': 'Find why the write path stayed broken after the cluster recovered.',
        'code': '''# the application held a long lived watch on a key and never re-established it
# so it kept waiting for a lease it had already lost''',
        'lang': 'bash',
       },
       {
        'text': 'Fix the client, which is where the eleven minutes actually came from.',
        'code': '''# re-establish the watch on session expiry, with a bounded backoff and a metric
# and fail fast when the lease is lost rather than waiting on it''',
        'lang': 'bash',
       },
       {
        'text': 'Add the alarm that would have caught it in the first minute.',
        'code': '''# alarm: no leader for 10s, or proposal failures > 0 for 30s
# not just member count, which stayed at three the whole time''',
        'lang': 'bash',
       },
      ],
      'final': "A 40 second partition cost a majority briefly, and the client's stale watch turned that into eleven minutes of failed writes. Re-establishing the watch on session expiry and alarming on leader presence rather than member count fixed both halves.",
     },
     {
      'title': "The read replica that served yesterday's data",
      'problem': 'A dashboard shows numbers that are hours old for some users and current for others. The replicas are healthy, replication lag is under a second on average, and the queries are identical.',
      'steps': [
       {
        'text': 'Read the lag distribution, because an average hides the replica that is behind.',
        'code': '''# per replica: p50 lag 40ms, p99 lag 9,400ms
# replica-3 is 40 minutes behind after a bulk load, and it takes 3% of reads''',
        'lang': 'bash',
       },
       {
        'text': 'Find what makes replica-3 different, which is usually a long query or a network path.',
        'code': '''# replica-3 is in another zone with 40ms RTT, and a nightly backfill holds a long transaction
# single threaded replay on that replica cannot keep up with the write rate''',
        'lang': 'bash',
       },
       {
        'text': 'Check the routing, because a read that must be current is going to a replica at all.',
        'code': '''# the dashboard's own numbers should come from the primary: they are the user's own writes
# everything else can be a replica with a stated bound''',
        'lang': 'bash',
       },
       {
        'text': 'Fix both: route the sensitive reads, and take the lagging replica out of rotation above a threshold.',
        'code': '''# client side: skip replicas whose lag exceeds the product's staleness bound
healthy = [r for r in replicas if r.lag_ms < 2000]
# and alarm on lag p99, not on lag mean''',
        'lang': 'python',
       },
       {
        'text': 'Verify by comparing the dashboard against the primary for a sample of users.',
        'code': '''# before: 3.1% of dashboards differed by more than 5 minutes
# after:  0.0%, and replica-3 leaves rotation during the nightly backfill''',
        'lang': 'bash',
       },
      ],
      'final': 'One replica could not keep up during a backfill, and the average lag hid it. Routing the sensitive reads to the primary and taking replicas out of rotation above the staleness bound removed the difference.',
     },
    ],
    'mistakes': [
     {
      'title': 'Retrying without idempotency',
      'wrong': 'The client times out, so it retries, and the server treats the retry as a new request because nothing else was possible.',
      'right': 'The caller supplies an idempotency key, and the receiver stores it with the effect in one transaction, returning the stored response for a duplicate.',
      'why': "A lost response is indistinguishable from a lost request, so a retry is always a possible duplicate, and the duplicate is the customer's problem before it is yours. You catch it by dropping responses on purpose in staging and counting the effects.",
     },
     {
      'title': 'Ordering events by wall clock across nodes',
      'wrong': "Sort the two services' events by created_at and treat the result as the timeline, because the timestamps look precise.",
      'right': 'Order by a sequence assigned by the single writer that owns the entity, and use wall clock only for display.',
      'why': "Clocks drift and NTP corrects them backwards, so a 14ms gap between two nodes can be a 52ms clock difference and the order can be wrong. You catch it by storing both events' clocks and the node offset, then comparing the sorted view against a sequence.",
     },
     {
      'title': 'Treating a timeout as a failure',
      'wrong': 'The call timed out, so the work did not happen, and the code proceeds as if it did not.',
      'right': 'A timeout is an unknown outcome. Retry with the same key, or reconcile by reading the state before deciding.',
      'why': 'The most common duplicate in production is work that succeeded while its acknowledgement was lost, and code that assumes otherwise either loses money or loses data. You catch it by making every timeout path either idempotent or reconciling.',
     },
     {
      'title': 'Using CAP as a product choice',
      'wrong': "We are a CP system, so we always choose consistency, and the latency consequences are somebody else's problem.",
      'right': 'Decide per operation with PACELC: what happens during a partition, and what you pay in latency when there is not one.',
      'why': 'CAP says nothing about the normal case, which is where almost all the engineering happens, so the label hides the trade you make on every read. You catch it by writing down, per endpoint, whether a stale answer is acceptable and for how long.',
     },
     {
      'title': 'Assuming a healthy cluster can make progress',
      'wrong': "All three members report healthy, so the cluster is fine, and the application's failed writes are blamed on the application.",
      'right': 'Monitor for a leader and for successful proposals, not for member count, and make clients re-establish watches and leases on session loss.',
      'why': 'A minority of nodes can be perfectly healthy and unable to commit anything, and a client holding a stale watch waits forever for a lease it has already lost. You catch it by alarming on leader presence and proposal failures, and by reading the term and index per member.',
     },
    ],
    'interview': [
     {
      'q': 'What are the three failures a network gives you, and what does each force you to design?',
      'a': 'Loss, delay and duplication. Loss forces timeouts and retries; delay forces deadlines that travel with the request, because a late reply is indistinguishable from a current one; duplication forces idempotency, because a retry may deliver the same request twice. None of them is a bug in either process, so the design has to make the retry harmless rather than assume the network behaves.',
     },
     {
      'q': 'A client times out on a write. What does it know, and what should it do next?',
      'a': 'It knows nothing: the write may have been applied. So it retries with the same idempotency key, or it queries the state with the request id. Sending a fresh attempt at the same effect is how a timeout becomes a double charge.',
     },
     {
      'q': 'Why is a timeout budget better than a per-call timeout?',
      'a': 'Because per-call timeouts compose badly: a 3-second client deadline behind a 30-second database timeout means the client has given up while the server still holds a transaction. A budget is passed down, each hop subtracts what it spent, and the innermost call gets what is left or refuses to start.',
     },
     {
      'q': 'Can you order two writes from different machines by their timestamps?',
      'a': 'No. Clocks drift and step, so timestamps from different hosts do not establish order. Use a logical clock or version vector for causality, a monotonic clock for durations, and a single writer or a sequence for the total order you actually depend on.',
     },
     {
      'q': 'What does consensus actually give you, and what does it cost?',
      'a': 'Agreement on one value despite some nodes failing: a majority accepts it, a majority remembers it, and the leader is the node that can get a majority. It costs a round trip to a majority per write and progress requires a majority, which is why it is for small critical state, not the bulk data path.',
     },
     {
      'q': 'Explain CAP in a way that is actually useful.',
      'a': 'During a partition you choose consistency or availability, and PACELC adds the rest: even with no partition you choose latency or consistency, because a consistent read consults a quorum. So the design question is per operation: what does a stale answer cost? A catalog price can be five seconds old; a balance before a transfer cannot.',
     },
     {
      'q': 'With three replicas, why does write-two read-two give a consistent read?',
      'a': 'Because the write set and the read set must overlap: two plus two is greater than three, so at least one node in the read has the write. One plus one does not overlap, which is why a single-replica read can miss a just-acknowledged write.',
     },
     {
      'q': 'A user updates their profile and does not see the change. What is happening and how do you fix it?',
      'a': 'Read-your-writes violated by replication lag: the next request hit a replica that had not caught up. Fix it with sticky routing for the session, a read from the leader for a short window after a write, or by passing the written version and having the replica wait until it has applied it.',
     },
     {
      'q': 'Why is exactly-once delivery impossible, and what do people mean by it?',
      'a': 'Because the sender cannot distinguish a lost message from a lost acknowledgement, so it must retry. What is achievable is at-least-once delivery with an idempotent effect, and that combination is what is usually meant. The test is to send the same request twice and check the world changed once.',
     },
     {
      'q': 'When would you use two-phase commit and when a saga?',
      'a': 'Two-phase commit inside one trust domain for a short transaction, accepting that the coordinator is a single point of failure that holds locks while it is down. Across services, a saga: local transactions with compensating actions, eventual consistency, and the hard work in compensations that are business operations rather than rollbacks.',
     },
     {
      'q': 'Why does a retry without jitter make an outage worse?',
      'a': 'Because every client that failed in the same second retries in the same second, so the recovering service receives the load it just failed under. Exponential backoff with jitter spreads the retries, and a retry budget stops retries from becoming an amplifier when the service is overloaded rather than briefly unlucky.',
     },
     {
      'q': 'How do you choose a consistency model for an operation?',
      'a': "By asking what a stale read costs. Money moving twice needs linearizable; a reply appearing before the message it answers needs causal; a user's own settings need read-your-writes; a view count needs eventual. Naming the weakest model that is still correct is the review question, because anything stronger is latency paid for nothing.",
     },
     {
      'q': 'Two nodes both think they are the leader. How do you stop the stale one from writing?',
      'a': 'Fencing. Each leader takes a monotonic token at election and sends it with every write; the resource rejects any token lower than the highest it has seen. That is also why a lease without a token check is not a lock: a paused process can wake up after its lease expired and still believe it owns the resource.',
     },
     {
      'q': 'How does a system tell the difference between slow and overloaded?',
      'a': 'Queue depth and time in queue, not error rate. A saturated system often reports a perfect error rate until it collapses. The response is backpressure: a bounded queue, admission control that refuses early with a retry hint, consumer-driven flow control, and load shedding by priority.',
     },
     {
      'q': 'Why does consistent hashing beat modulo hashing?',
      'a': 'Adding one node to ten with modulo moves almost every key, which invalidates every cache entry at once. On a ring with virtual nodes, adding a node moves only the keys between it and its predecessor, roughly one over n, and the virtual nodes even out the distribution so a bigger machine can take a bigger share.',
     },
     {
      'q': 'One partition is at full CPU and the rest are idle. What do you do?',
      'a': 'Find whether the key is hot or the partition is unlucky. If one key dominates, split it with a shard suffix and fan the read out, or isolate the heavy tenant onto its own partition. Then make rebalancing react to measured load rather than to a hash, and watch per-partition rate so the hotspot is visible before a customer reports it.',
     },
     {
      'q': 'Why is a failure detector a tuning problem rather than a correctness one?',
      'a': 'Because you cannot tell a slow node from a dead one; you only know you have not received an answer. A short timeout fails over on healthy-but-slow nodes, a long one sends traffic to dead ones. So use a suspicion level from observed heartbeat intervals, and make anything you do on suspicion safe if the suspicion is wrong: fencing, quorums, and idempotent retries.',
     },
     {
      'q': 'What does a circuit breaker protect, and what does a bulkhead add?',
      'a': 'The breaker stops calling a failing dependency, so latency stops climbing and the dependency gets room to recover. The bulkhead separates the resources per dependency, so a saturated recommendations pool cannot take the connections the checkout path needs. Without the bulkhead, one slow dependency starves everything that shares the pool.',
     },
    ],
    'practice': [
     {
      'task': 'Take one write path and make it idempotent: a caller-supplied key, a record of keys stored with the effect, and a stored response returned on a duplicate. Then drop the response on purpose and count the effects.',
      'good': 'One effect after a dropped response and a retry, and the retry returns the original result rather than an error. You can also explain why checking before the effect would have failed under two concurrent attempts.',
     },
     {
      'task': 'Instrument clock offsets between two nodes and compare an event timeline sorted by wall clock against one sorted by a per-entity sequence.',
      'good': 'You can name the offset between the nodes and find at least one pair of events whose order differs between the two sortings. The reader now sorts by sequence, and the sequence is visible in the output.',
     },
     {
      'task': 'Write the PACELC answer per endpoint for one service: what happens during a partition, and what you pay in latency when there is none.',
      'good': 'Every endpoint has an answer, and at least one of them is a deliberate trade you had not written down before, usually a read replica. You can say which stale answers are acceptable and for how long, and the monitoring checks that bound.',
     },
    ],
    'next': [
     [
      'Designing Data-Intensive Applications: replication and partitioning chapters',
      'https://dataintensive.net/',
     ],
     [
      'Raft: the understandable consensus algorithm, original paper',
      'https://raft.github.io/raft.pdf',
     ],
     [
      'Jepsen: consistency analysis of real distributed databases',
      'https://jepsen.io/analyses',
     ],
     [
      'AWS: timeouts, retries and backoff with jitter',
      'https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/',
     ],
    ],
}
