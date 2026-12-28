# -*- coding: utf-8 -*-
"""Deep page: Caching."""

from diagrams import chain, steps

PAGE = {
 "title": "Caching",
 "standfirst": "A cache is a copy of data held somewhere faster, and every copy is a promise about how stale it is allowed to be. Most caching incidents are not capacity problems, they are promises nobody wrote down: a price that was five minutes old, a private page served to the wrong user, a cold start that took the database down. This page is about the contracts, not the libraries.",
 "what": {
  "plain": "A cache stores the result of expensive work so the next request does not repeat it. That is all it does, and it does it at four different layers: the browser, a CDN, the application, and the database's own buffers. What makes caching hard is not storing the value, it is deciding when the copy stops being true. Every cache therefore has a freshness contract, whether or not anyone wrote it down, and the incident happens when the contract the code implements is not the one the product promised.",
  "picture": "A product page renders a price from a cache with a five minute TTL. A promotion changes the price at 09:00. At 09:00 the cache still has the old value, and the invalidation was supposed to happen through a message that the pricing service publishes, but the consumer was deployed with a typo in the topic name three weeks earlier. Customers see the old price for five minutes, then the new one, and nobody notices until someone screenshots the difference and support has to honour it.",
  "aside": "The most useful question about any cache is not what the hit rate is but what happens when it is empty. A cache that fails open is a latency problem on a cold start; a cache that fails closed is an outage on a cold start. That one decision, made once per cache, predicts most of the incidents.",
 },
 "why": {
  "problem": "Some work is expensive and repeated: a database query that joins six tables, an API call that costs money per request, a rendered page that is identical for a million visitors. Doing it once and reusing the answer is the largest single performance win available in most systems, and it is often the difference between one database and twelve.",
  "before": "Before caches were a layer you added, the reuse happened inside the database, in its buffer pool and query cache, and that is still the first cache to check. The change came when the read path moved out of the database: pages served by a CDN, sessions in redis, responses memoised in the application, and each of those introduced a copy with its own lifetime and its own way of going wrong.",
  "aside": "Caching is also where correctness goes to die quietly. A missing cache is a slow page that someone reports; a wrong cache is a fast page that nobody reports until the wrong number has been in front of customers for a day. That asymmetry is why invalidation deserves more design attention than the cache itself.",
 },
 "concepts": [
  {"name": "A cache is a copy with a freshness contract",
   "body": "A cache is a second copy of data that lives somewhere faster than the original, and the only thing that makes it safe is a stated contract about how stale the copy may be. That contract has three parts: what the key is, how long the value may be served, and what happens when it is wrong. A price cache with a sixty second TTL is a business decision that a price can be sixty seconds out of date, and if nobody has agreed to that, the cache is a bug waiting for a support ticket. The second half of the contract is what the reader does on a miss, because a cache that returns an error when the origin is down is a cache that turned a slow dependency into an outage. Write the contract down next to the cache, in the same place the TTL is defined, because the number in the code is the only documentation anyone reads and it will be changed by someone who has not read the design.",
   "code": r'''# the contract next to the code: key, TTL, miss behaviour, and who agreed to the staleness
CACHE = {
    "product_price": {
        "key": "price:{sku}:{currency}",
        "ttl_seconds": 60,                    # agreed with finance: a minute of staleness is fine
        "on_miss": "read origin, set with TTL",
        "on_origin_error": "serve last known value if under 15 minutes old, else fail",
        "max_stale_seconds": 900,
    },
    "session": {
        "key": "sess:{session_id}",
        "ttl_seconds": 1800,                  # sliding: refreshed on each read
        "on_miss": "treat as signed out",
        "on_origin_error": "treat as signed out",
        "max_stale_seconds": 0,
    },
}

def describe(name: str) -> str:
    c = CACHE[name]
    return (f"{name}: key {c['key']}, ttl {c['ttl_seconds']}s, "
            f"stale up to {c['max_stale_seconds']}s, miss -> {c['on_miss']}")

print(describe("product_price"))''',
   "lang": "python"},
  {"name": "Cache-aside, read-through, write-through, write-behind",
   "body": "Four patterns, and the difference is who owns the cache. Cache-aside is the application's job: read the cache, on a miss read the origin, write the value back with a TTL, and the application controls every step, which is why it is the default for most systems and the easiest to reason about. Read-through moves the miss into the cache layer, which loads from the origin itself, so the application always sees a hit or a load rather than a miss it must handle. Write-through writes to the cache and the origin in the same operation, which keeps them close at the cost of write latency and a cache that holds data nobody reads. Write-behind writes to the cache and returns, flushing to the origin asynchronously, which is fast and the only pattern where a crash can lose a confirmed write, so it belongs to counters and telemetry rather than to orders. Pick per data type rather than per service, because the same system usually needs cache-aside for products and write-through for a config that must be consistent.",
   "code": r'''import json, time

class PriceCache:
    """Cache-aside: the application owns every step, including the failure."""
    def __init__(self, redis, origin, ttl=60):
        self.redis, self.origin, self.ttl = redis, origin, ttl

    def get(self, sku: str, currency: str) -> dict:
        key = f"price:{sku}:{currency}"
        raw = self.redis.get(key)
        if raw is not None:
            return json.loads(raw)                 # a hit, and nothing else happens
        value = self.origin.price(sku, currency)    # a miss: read the origin
        self.redis.set(key, json.dumps(value), ex=self.ttl)
        return value

    def set_price(self, sku: str, currency: str, value: dict) -> None:
        """Write-through: origin first, then the cache, so a crash leaves a stale entry not a wrong one."""
        self.origin.set_price(sku, currency, value)
        self.redis.set(f"price:{sku}:{currency}", json.dumps(value), ex=self.ttl)

    def delete(self, sku: str, currency: str) -> None:
        self.redis.delete(f"price:{sku}:{currency}")    # next read repopulates from the origin''',
   "lang": "python"},
  {"name": "Invalidation: TTL, version keys and events",
   "body": "There are only three ways to invalidate, and every real system uses at least two. A TTL expires the value on a clock, which is simple, needs no coordination and is the only mechanism that works when a writer cannot reach the cache. A version in the key makes the old entry unreachable rather than deleted: bump the version and every reader builds a new key, which is how you invalidate a whole collection at once without scanning it. An event deletes the entry when the data changes, which gives the freshest result and is the mechanism most likely to fail, because a missed event leaves a wrong value until the TTL saves you. That is why the TTL is not optional even when you publish events. Two classic bugs: deleting the cache before writing the origin, which lets a concurrent reader repopulate the old value, and deleting after, which is the right order but still races a reader that loaded the old value a moment earlier, which is why a short TTL underneath the event is the pragmatic answer.",
   "code": r'''import json
from datetime import datetime, timezone

def write_product(redis, db, product: dict) -> None:
    """Write the origin first, then invalidate. The TTL underneath covers the race."""
    db.upsert_product(product)

    # 1. the event path: delete the entry the readers are using
    redis.delete(f"product:{product['id']}")

    # 2. the version key: one bump invalidates every derived key for this product
    redis.incr(f"product:{product['id']}:version")

    # 3. the TTL is still set on every write, so a missed delete costs seconds not days
    redis.set(f"product:{product['id']}", json.dumps(product), ex=300)

def read_product(redis, db, product_id: str) -> dict:
    version = redis.get(f"product:{product_id}:version") or b"0"
    key = f"product:{product_id}:v{version.decode()}"      # old keys become unreachable
    raw = redis.get(key)
    if raw is not None:
        return json.loads(raw)
    product = db.get_product(product_id)
    redis.set(key, json.dumps(product), ex=300)
    return product''',
   "lang": "python"},
  {"name": "The three failure modes: stampede, penetration and avalanche",
   "body": "Three ways a cache makes an outage worse. A stampede happens when a popular key expires and a thousand concurrent requests all miss at once and hit the origin together, which is a load spike exactly when the origin is least able to take one; the fixes are a lock so one request rebuilds while the rest wait, or a probabilistic early refresh so the key is renewed before it expires. Penetration is a request for something that does not exist, which misses every time and is cached as nothing, so a scraper asking for a thousand fake ids sends a thousand queries to the origin; the fixes are caching the negative result briefly and validating the id shape before the lookup. An avalanche is many keys expiring at the same moment, usually because they were warmed at the same time with the same TTL, which turns into a wall of misses; the fix is jitter on the TTL, so expiry spreads over a window instead of a second.",
   "code": r'''import json, random, time

def get_with_protection(redis, origin, key: str, ttl=60, lock_ttl=5):
    raw = redis.get(key)
    if raw is not None:
        return json.loads(raw)

    # stampede: one request rebuilds, the rest wait briefly and read its result
    if redis.set(f"lock:{key}", "1", nx=True, ex=lock_ttl):
        try:
            value = origin(key)
            if value is None:
                # penetration: cache the absence, briefly, so a fake id cannot hammer the origin
                redis.set(key, json.dumps({"missing": True}), ex=10)
                return None
            # avalanche: jitter, so keys warmed together do not expire together
            redis.set(key, json.dumps(value), ex=ttl + random.randint(0, max(1, ttl // 10)))
            return value
        finally:
            redis.delete(f"lock:{key}")

    for _ in range(20):
        time.sleep(0.05)
        raw = redis.get(key)
        if raw is not None:
            parsed = json.loads(raw)
            return None if parsed.get("missing") else parsed
    return origin(key)          # the lock holder failed: fall back rather than fail''',
   "lang": "python"},
  {"name": "Consistency: where the cache lies to a user",
   "body": "A cache lies whenever the origin changed and the copy did not, and the interesting question is which user notices and what they do about it. Three shapes are worth naming. Read-after-write, where a user updates their address and sees the old one on the next page, is the most common and the most annoying, and the fix is to bypass the cache for the writer for a short window rather than to shorten every TTL. Cross-user staleness, where one user sees another's comment count a minute late, is usually acceptable and should be documented as such. And a lie that changes a decision, an available stock count or a price at checkout, is not acceptable at all, which means that value is read from the origin or from a cache with a very short TTL and a revalidation at the moment of commit. The discipline is to sort your cached values into those three buckets before choosing a TTL, because a single default TTL applied to all of them gets the answer wrong somewhere.",
   "code": r'''# one TTL per class of lie, decided by what the user does with the value
TTL = {
    "own_profile": 0,          # read-after-write: the writer reads the origin for 60s
    "stock_available": 5,      # a wrong answer sells something you do not have
    "price": 60,               # revalidated at checkout, so a minute is fine here
    "comment_count": 300,      # cosmetic: a user cannot act on it
    "category_tree": 3600,     # changes weekly, read constantly
}

def ttl_for(field: str, is_writer: bool) -> int:
    if is_writer and field in ("own_profile", "price"):
        return 0               # the writer bypasses the cache, everyone else reads the copy
    return TTL[field]

def read(redis, origin, user_id: str, field: str, is_writer: bool):
    key = f"{field}:{user_id}"
    if ttl_for(field, is_writer) == 0:
        return origin(field, user_id)          # bypass, do not shorten every TTL for one caller
    cached = redis.get(key)
    if cached is not None:
        return cached
    value = origin(field, user_id)
    redis.set(key, value, ex=ttl_for(field, is_writer))
    return value''',
   "lang": "python"},
  {"name": "Eviction, sizing and whether the cache is worth it",
   "body": "A cache has a fixed amount of memory, so something has to be evicted, and the policy decides what you lose. Least recently used is the sane default for a working set that is stable; least frequently used suits a long tail where the popular items are stable and the rest are noise; random is worse than both except when you have no idea. The number that matters is the hit rate, and it is driven by the shape of the access distribution rather than by the size in gigabytes: a working set that fits gives a high hit rate, and one that is twice the memory gives a hit rate that is barely better than nothing however much you add. So the sizing question is what share of reads hit, measured, and what the origin does with the misses. A cache is worth it when the origin is slow or expensive per call and the hit rate is high; it is not worth it when the origin is fast, because the cache adds a network hop, a serialisation cost and a whole class of bugs in exchange for a saving nobody can measure.",
   "code": r'''# the only two numbers that decide whether the cache pays: hit rate and origin cost per miss
def cache_economics(hits: int, misses: int, cache_ms: float, origin_ms: float,
                    cache_cost_per_1k: float = 0.0) -> dict:
    total = hits + misses
    hit_rate = hits / total if total else 0
    without = origin_ms
    with_cache = (hit_rate * cache_ms) + ((1 - hit_rate) * (cache_ms + origin_ms))
    return {
        "hit_rate": round(hit_rate, 3),
        "avg_ms_without": round(without, 2),
        "avg_ms_with": round(with_cache, 2),
        "saving_ms": round(without - with_cache, 2),
        "worth_it": (without - with_cache) > 5 and hit_rate > 0.7,
    }

print(cache_economics(hits=92_000, misses=8_000, cache_ms=0.6, origin_ms=24.0))
print(cache_economics(hits=31_000, misses=69_000, cache_ms=0.6, origin_ms=4.0))

# and the memory side: the working set, not the table, decides whether it fits
def working_set_bytes(keys: int, avg_value_bytes: int, overhead: float = 1.4) -> int:
    return int(keys * avg_value_bytes * overhead)

print("working set:", working_set_bytes(250_000, 900) // (1024 * 1024), "MB")''',
   "lang": "python"},
  {"name": "Where caches live, and which one is lying",
   "body": "A request usually passes several caches, and when the answer is wrong you need to know which one served it. The browser caches by response headers, a CDN caches by URL and the headers you allow it to key on, a reverse proxy caches again, the application has an in-process cache, and then there is Redis or Memcached in front of the database, which has its own buffer pool. Each layer has its own key and its own TTL, and the bug is almost always a layer whose key is coarser than the data: a CDN caching a personalised page because the cache key did not include the cookie, or a proxy caching a response that depends on an Authorization header it did not vary on. The debugging tool is a header or a field on every response that names the layer that answered, a cache hit flag from each hop, so a support question turns into one curl rather than an afternoon.",
   "code": r'''# every layer says whether it answered, so a wrong answer is one curl away from a diagnosis
from fastapi import FastAPI, Request, Response
import json

app = FastAPI()

@app.middleware("http")
async def tag_layers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Cache-Local"] = getattr(request.state, "local_cache", "miss")
    response.headers["X-Cache-Redis"] = getattr(request.state, "redis_cache", "miss")
    # only public data may be cached by a shared proxy, and the key must include what varies
    if request.url.path.startswith("/api/public/"):
        response.headers["Cache-Control"] = "public, max-age=60, s-maxage=300"
        response.headers["Vary"] = "Accept-Encoding"
    else:
        response.headers["Cache-Control"] = "private, no-store"
    return response

@app.get("/api/public/products/{sku}")
async def product(sku: str, request: Request):
    raw = redis.get(f"product:{sku}")
    if raw is not None:
        request.state.redis_cache = "hit"
        return json.loads(raw)
    request.state.redis_cache = "miss"
    value = db.get_product(sku)
    redis.set(f"product:{sku}", json.dumps(value), ex=300)
    return value''',
   "lang": "python"},
  {"name": "Warming, cold starts and failing open",
   "body": "A cache that starts empty is worse than no cache for the first minute, because every request misses and the origin takes the whole load at once. Warming is the answer: load the hot keys before traffic arrives, either by a job that runs on deploy or by replaying the last hour of access logs, which is the accurate version because it uses what was actually read. The other half is what happens when the cache is unreachable. Failing open means the request goes to the origin, which is correct for a cache that is an optimisation and an outage for a cache that is the only store of something, so the decision is per data type: a product price fails open, a session store cannot. That distinction is also the reason to keep session data in a store with persistence and replicas rather than in a cache you are willing to lose, because the two have different failure budgets.",
   "code": r'''import json

def warm(redis, origin, keys: list[str], ttl: int = 300) -> int:
    """Load the hot keys before the traffic arrives."""
    loaded = 0
    for key in keys:
        value = origin(key)
        if value is not None:
            redis.set(key, json.dumps(value), ex=ttl)
            loaded += 1
    return loaded

def read_fail_open(redis, origin, key: str):
    """A cache that is an optimisation: if it is down, serve from the origin."""
    try:
        raw = redis.get(key)
        if raw is not None:
            return json.loads(raw)
    except Exception as e:                       # connection refused, timeout, pool exhausted
        metrics.increment("cache.unavailable", tags={"key": key.split(":")[0]})
        return origin(key)                       # fail open, and the origin takes the load
    value = origin(key)
    try:
        redis.set(key, json.dumps(value), ex=300)
    except Exception:
        pass                                     # a failed write must not fail the read
    return value

def read_fail_closed(redis, key: str):
    """A session store: if it is down, the user is signed out rather than let in."""
    raw = redis.get(key)                         # no except: the caller turns this into a 503
    return json.loads(raw) if raw is not None else None''',
   "lang": "python"},
  {"name": "Local versus distributed cache",
   "body": "An in-process cache lives in the application's own memory and costs a dictionary lookup: no network, no serialisation, no timeout. It is the fastest cache there is and the hardest to invalidate, because every instance has its own copy, so a write on one instance leaves the other eleven serving the old value until their TTLs expire. That makes it right for data that changes rarely and is expensive to compute, a currency rate table, a feature flag set, a static reference list, and wrong for anything a user writes and immediately reads. A distributed cache sits beside the application, one copy for all instances, so invalidation is one delete and the consistency story is simple, at the cost of a network round trip of a millisecond or two and a new failure mode. The pattern that uses both is a two-level cache: a small local cache with a very short TTL in front of the shared one, so the hot key is served from memory and the staleness window is a second rather than a minute.",
   "code": r'''import json, time

class TwoLevel:
    """Local dict with a one second TTL in front of a shared Redis cache."""
    def __init__(self, redis, local_ttl=1.0, shared_ttl=60):
        self.redis, self.local_ttl, self.shared_ttl = redis, local_ttl, shared_ttl
        self.local = {}

    def get(self, key: str):
        hit = self.local.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]                      # memory, no network at all

        raw = self.redis.get(key)
        value = json.loads(raw) if raw is not None else None
        if value is not None:
            self.local[key] = (time.monotonic() + self.local_ttl, value)
        return value

    def set(self, key: str, value, ttl=None):
        self.redis.set(key, json.dumps(value), ex=ttl or self.shared_ttl)
        self.local[key] = (time.monotonic() + self.local_ttl, value)

    def invalidate(self, key: str):
        self.redis.delete(key)
        self.local.pop(key, None)              # this instance; others catch up within local_ttl''',
   "lang": "python"},
  {"name": "Serialisation cost",
   "body": "A cache hit is not free: the value has to be turned into bytes and back, and on a small object that encoding can cost more than the database query it avoided. JSON is the readable default and the slowest of the common choices, msgpack is compact and fast, and protobuf or a binary format wins when the payload is large or the volume is high. Three habits keep the cost visible. Measure the round trip, not just the query, because a hit that takes two milliseconds on a one millisecond query is a cache that made things worse. Cache the shape you serve rather than the row you store, so the serialisation is a single write and no mapping happens on every read. And keep values small, since a cached value that has grown to a megabyte is a network problem disguised as a cache. Compression is worth it above a threshold and harmful below it, which is another thing to measure rather than assume.",
   "code": r'''import json, time
import msgpack

def bench(codec_name: str, dumps, loads, value: dict, rounds: int = 20_000) -> dict:
    encoded = dumps(value)
    started = time.perf_counter()
    for _ in range(rounds):
        loads(dumps(value))
    elapsed = time.perf_counter() - started
    return {"codec": codec_name, "bytes": len(encoded),
            "us_per_roundtrip": round(elapsed / rounds * 1e6, 2)}

product = {"id": "sku_88", "name": "Cotton shirt", "price_minor": 129900,
           "currency": "INR", "stock": 14, "tags": ["cotton", "shirt", "summer"],
           "updated_at": "2026-12-28T10:00:00+05:30"}

rows = [bench("json", lambda v: json.dumps(v).encode(), json.loads, product),
        bench("msgpack", msgpack.packb, msgpack.unpackb, product)]
for r in rows:
    print(r)

# the comparison that decides it: a hit that costs more than the query it avoided
QUERY_MS = 0.9
for r in rows:
    print(r["codec"], "worth it" if r["us_per_roundtrip"] / 1000 < QUERY_MS else "not worth it")''',
   "lang": "python"},
  {"name": "Hot keys",
   "body": "A cache distributes keys, not load, and one key that receives a large share of requests is a single point of failure no matter how many nodes the cluster has: it lands on one shard, that shard saturates, and the other nine are idle. The symptom is a cluster whose overall CPU looks fine and whose latency spikes, plus one node with a saturated network interface. Three fixes, in order of effort. Cache the hot value in the application's local memory with a very short TTL, which removes the network hop for the hottest key entirely. Replicate the key by writing copies with a random suffix and reading a random one, which spreads the reads across shards and costs a little consistency on write. And for a genuinely global value, a leaderboard or a global counter, accept that it needs a different design, an aggregated counter that is flushed periodically rather than incremented per request.",
   "code": r'''import random

def set_hot(redis, key: str, value: str, copies: int = 10, ttl: int = 60) -> None:
    """Replicate the value under suffixes, so reads spread across shards."""
    pipe = redis.pipeline()
    for i in range(copies):
        pipe.set(f"{key}:{i}", value, ex=ttl)
    pipe.execute()

def get_hot(redis, key: str, copies: int = 10):
    """Read one random copy: the load is divided, and a stale copy is at most ttl old."""
    return redis.get(f"{key}:{random.randrange(copies)}")

def counter_increment(redis, name: str) -> None:
    """A global counter: shard the increments, sum on read, flush periodically."""
    redis.incr(f"counter:{name}:{random.randrange(16)}")

def counter_read(redis, name: str, shards: int = 16) -> int:
    keys = [f"counter:{name}:{i}" for i in range(shards)]
    values = redis.mget(keys)
    return sum(int(v or 0) for v in values)

def flush_counter(redis, db, name: str, shards: int = 16) -> int:
    """Move the sharded increments into the database once, then clear them."""
    total = counter_read(redis, name, shards)
    if total:
        db.execute("UPDATE counters SET value = value + %s WHERE name = %s", (total, name))
        redis.delete(*[f"counter:{name}:{i}" for i in range(shards)])
    return total''',
   "lang": "python"},
  {"name": "Cache poisoning and security",
   "body": "A cache is shared state that an attacker can sometimes write to, and the attacks are worth knowing by name. Cache poisoning is getting a harmful response cached under a URL other users will request, usually by sending a header the cache does not key on but the origin reflects, so the poisoned body is served to everyone. Web cache deception is the reverse: tricking a cache into storing a personalised page under a public URL, so the next visitor reads someone else's account page. On the data cache side the risks are different: a key built by string concatenation from user input lets a crafted value collide with another tenant's key, which is a data leak rather than a performance bug, and a cached object that holds a user id and is served without checking it is the same mistake in a different place. The controls are unglamorous: never cache responses to authenticated requests in a shared cache, always include the tenant or user in the key, normalise and validate the input that becomes part of a key, and set the cache key explicitly rather than letting a default include or exclude the wrong header.",
   "code": r'''import hashlib

def safe_key(*parts: str, tenant: str) -> str:
    """Keys built from input, with the tenant always inside and the parts escaped."""
    for p in parts:
        if any(ch in p for ch in (":", "{", "}", "\n", " ")):
            raise ValueError(f"unsafe key part: {p!r}")
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]
    return f"t:{tenant}:obj:{digest}"          # the tenant is in the key, so no cross-tenant hit

CACHE_RULES = [
    ("/api/public/",  "public, max-age=60, s-maxage=300"),   # shared caches may keep it
    ("/api/account/", "private, no-store"),                   # never in a shared cache
    ("/api/cart/",    "private, no-cache"),                   # revalidate every time
]

def cache_control(path: str) -> str:
    for prefix, header in CACHE_RULES:
        if path.startswith(prefix):
            return header
    return "private, no-store"                                # the safe default

# and the response side: a shared cache must not store anything with a session cookie
def may_store(path: str, has_auth_cookie: bool) -> bool:
    return cache_control(path).startswith("public") and not has_auth_cookie''',
   "lang": "python"},
  {"name": "Session and page caching",
   "body": "Session data and page output are the two caches with the sharpest failure modes. A session store is a cache in technology and a database in responsibility: losing it signs everyone out, so it needs persistence, replication and a plan for what happens when it is unavailable, which is usually a 503 rather than a silent new session. Keep it small, an id and a few flags, because a session that grows to hold a cart and a recommendation list becomes a serialisation cost on every request and a consistency problem of its own. Page caching is the other extreme: cache the rendered HTML for anonymous traffic and you remove the database from the request entirely, which is the biggest win available and the easiest way to serve one user's name to another. The rule is that a page cache key must include everything that changes the page, which for a logged-in user means not caching it in a shared layer at all, and the escape hatch is a fragment cache for the parts that are the same for everyone.",
   "code": r'''# session: small, persistent, and honest about being unavailable
import json, secrets

SESSION_TTL = 1800

def create_session(store, user_id: str) -> str:
    sid = secrets.token_urlsafe(32)
    store.set(f"sess:{sid}", json.dumps({"uid": user_id, "iat": int(time.time())}),
              ex=SESSION_TTL)                      # Redis with persistence and a replica
    return sid

def read_session(store, sid: str):
    raw = store.get(f"sess:{sid}")
    if raw is None:
        return None                                 # signed out, not an error
    store.expire(f"sess:{sid}", SESSION_TTL)        # sliding window on activity
    return json.loads(raw)

# page: cache the anonymous HTML, never the personalised page, and vary on what changes it
def page_cache_key(path: str, query: dict, lang: str, is_logged_in: bool) -> str | None:
    if is_logged_in:
        return None                                 # do not put a user's page in a shared cache
    q = "&".join(f"{k}={v}" for k, v in sorted(query.items()))
    return f"page:{lang}:{path}?{q}"

def render_cached(cache, key, render):
    if key is None:
        return render()
    html = cache.get(key)
    if html is None:
        html = render()
        cache.set(key, html, ex=120)
    return html''',
   "lang": "python"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Consistency: where the cache lies to a user",
   "body": "A cache breaks read-after-write in a way that is invisible in code review. A user saves a change, the write goes to the database, the cache is invalidated, and then a concurrent read that started before the invalidation writes the old value back. That is the classic race, and it is why delete-then-read is safer than write-then-update: a stale value written back by a racing reader is worse than a missing one. The other half is per-user consistency: a user who just edited something should see their edit, which usually means bypassing the shared cache for that user for a short window rather than trying to make the cache perfectly consistent for everyone.",
   "code": r"""# the race: read starts before the write, writes back after the invalidation
# T1 read db (old)  ...  T2 write db, delete cache  ...  T1 set cache (old)  -> stale until ttl

# the fix that works without locks: delete after the write, and use a version key
db.execute("UPDATE products SET price = %s WHERE id = %s", price, id)
redis.incr(f"ver:product:{id}")          # new key space, the old entry is unreachable

# and per-user freshness for the person who made the change
redis.setex(f"fresh:{user_id}", 5, "1")
read_from = primary if redis.exists(f"fresh:{user_id}") else cache""",
   "lang": "python"},
 {"name": "Eviction, sizing and whether the cache is worth it",
   "body": "A cache has a fixed size, so it must decide what to drop, and the policy matters only when the working set is larger than the cache. LRU is the right default for most read paths because recently used things are likely to be used again. LFU is better when popularity is stable and the tail is long, and it is worse when a burst of one-off requests would promote useless keys. The sizing question is arithmetic: a cache holding 20 percent of the working set with a 90 percent hit rate is doing most of the work, and doubling its size may buy two points. The number worth watching is not the hit rate alone but the cost of the misses, because a 95 percent hit rate on cheap queries can matter less than an 80 percent one on expensive ones.",
   "code": r"""# what the cache is actually saving, per key family
# hits    misses   hit%    avg_miss_cost   saved per hour
# 8.1M    0.9M     90%     42ms            94.5 hours of database time
# 0.4M    0.1M     80%     900ms           90 hours of API time

# eviction settings that matter
maxmemory-policy allkeys-lru
# and the alarm that catches a cache that is thrashing rather than caching
# evicted_keys_rate > 0 with hit_ratio falling = working set does not fit""",
   "lang": "bash"},
 {"name": "Where caches live, and which one is lying",
   "body": "A request can be answered from four caches before it reaches your code: the browser's HTTP cache, a CDN, a reverse proxy, and an application cache. Each has its own headers, its own lifetime and its own invalidation story, and the one that surprises people is the CDN, because a wrong cache-control header on a personalised page turns a per-user response into a public one. The discipline is to make the caching decision explicit per route: what may be cached, by whom, for how long, and whether it varies by user, by cookie or by region. Anything that varies per user should be private or not cached at all, and the header should say so rather than leaving it to a default.",
   "code": r"""# public, shared, safe to cache anywhere
Cache-Control: public, max-age=300, s-maxage=600, stale-while-revalidate=60

# per user: browser may keep it, shared caches must not
Cache-Control: private, max-age=60

# never cached, and say it loudly
Cache-Control: no-store

# vary matters: without it a CDN can serve one user's response to another
Vary: Accept-Encoding, X-Currency""",
   "lang": "bash"},
 {"name": "Warming, cold starts and failing open",
   "body": "An empty cache is a different system from a full one, and the difference is usually the entire capacity of the database. That is why a deploy that restarts every application instance at once, or a cache node replacement, can take down a service that was healthy a minute earlier: every request misses and the database receives the load the cache was absorbing. The fix is to warm before taking traffic, to keep the cache out of the deploy's blast radius, and to decide deliberately whether a cache failure means slower or down. Failing open, which is to say serving from the database, is usually right for read paths, provided the database can take it, and that proviso is a capacity question somebody has to answer with a number.",
   "code": r"""# warm the top keys before the instance receives traffic
top = db.query("SELECT id FROM products ORDER BY views_30d DESC LIMIT 5000")
for id in top: cache.set(key(id), load(id), ttl=300)
# and only then pass the readiness check

# fail open, with a circuit breaker so a dead cache does not add 5s of timeouts
if breaker.Allow() { if v, ok := cache.Get(key); ok { return v } }
return loadFromDatabase(key)   # slower, correct, available""",
   "lang": "python"},
])

PAGE["worked"] = [
 {"title": "The deploy that emptied the cache and took the database down",
  "problem": "A routine deploy at 11:00 restarts all twelve API instances. Within forty seconds the database is at 100 percent CPU, p99 goes from 180ms to nine seconds, and the site is effectively down for eleven minutes. The code change in the deploy was a logging tweak.",
  "steps": [
   {"text": "Read the cache metrics across the deploy window, because the timing is the clue.",
    "code": r"""# 10:59  hit ratio 94%   db cpu 31%   p99 180ms
# 11:00  hit ratio 0%    db cpu 100%  p99 9,100ms   <- every instance restarted at once
# 11:11  hit ratio 91%   db cpu 44%   p99 210ms""",
    "lang": "bash"},
   {"text": "Find where the cache lived, because a cache inside the process dies with the process.",
    "code": r"""# the hot path used an in-process LRU with a 10 minute TTL
# 12 instances x cold start = 12 empty caches and every request a miss""",
    "lang": "bash"},
   {"text": "Check what the database can take with no cache, which is the number nobody had.",
    "code": r"""# 2,400 rps of uncached product reads against a primary sized for 700
# so the system had no cold-start capacity at all, by design""",
    "lang": "bash"},
   {"text": "Fix the blast radius: move the hot path to a shared cache and warm it before readiness passes.",
    "code": r"""# shared redis for product and category keys
# and a warm step before the instance reports ready
warm(keys=["cat:top", "product:top5000"])   # about 6 seconds
""",
    "lang": "python"},
   {"text": "Fix the deploy itself so the fleet does not go cold at once, and verify with a rolling restart.",
    "code": r"""# maxUnavailable: 1, maxSurge: 2, and a preStop that keeps the instance serving for 10s
kubectl rollout restart deploy/api
# during the rollout: hit ratio never below 88%, db cpu peak 52%, p99 peak 260ms""",
    "lang": "bash"}],
  "final": "An in-process cache meant every deploy started cold, and the database had never been sized for the uncached load. A shared cache, a warm step before readiness, and a rolling restart turned an eleven minute outage into a 30 percent latency blip."},
 {"title": "The price that was five minutes old for three weeks",
  "problem": "A promotion changes prices at 09:00. Customers see the old price until 09:05, which is the TTL, so nobody treats it as a bug. Then a support ticket shows the old price being served for three weeks on one category, and the cache TTL is still five minutes.",
  "steps": [
   {"text": "Read the invalidation path before the cache, because a TTL that is not working is usually a key that is not the key you think.",
    "code": r"""# pricing service publishes price-changed
# catalogue consumer deletes cache key f"product:{id}:price"
# but the writer used f"price:{id}" and the reader uses f"product:{id}:price"
# so the delete removed a key nobody read""",
    "lang": "python"},
   {"text": "Confirm with the keyspace, which is the only place that shows the truth.",
    "code": r"""redis-cli --scan --pattern 'product:*:price' | head -3
# product:p-8812:price
redis-cli --scan --pattern 'price:*' | head -3
# price:p-8812        <- written by the invalidator, read by nobody, ttl 300
""",
    "lang": "bash"},
   {"text": "Explain the three weeks, because a five minute TTL should have healed it.",
    "code": r"""# the reader used a version key: product:{id}:v{ver}
# the version was bumped only by the catalogue service, not by pricing
# so the stale entry stayed reachable under the same key for as long as the version did not change""",
    "lang": "bash"},
   {"text": "Make the key a function of the data, so a mismatch cannot be written by hand.",
    "code": r"""def price_key(product_id, updated_at):   # one function, used by reader and writer
    return f"product:{product_id}:price:v{int(updated_at.timestamp())}"

# and a single module owns it, imported by both services
from cache_keys import price_key""",
    "lang": "python"},
   {"text": "Add the check that would have caught it in minutes: compare what the cache serves against the source of truth on a sample.",
    "code": r"""# every 5 minutes, sample 200 cached prices and compare with the database
# alarm if more than 1% disagree, with the key and both values in the alert
mismatch_rate = sample_and_compare("product:*:price", 200)""",
    "lang": "python"}],
  "final": "The invalidator deleted one key shape while the reader used another, and a version that never changed kept the stale entry reachable. One key function shared by both sides plus a sampled comparison alarm closed it."},
 {"title": "The hot key that melted one node",
  "problem": "A flash sale starts at noon. The cache cluster is evenly loaded at 11:59 and one node is at 100 percent CPU by 12:00, while the others sit at 20. The database is fine. Requests for one product time out and the site shows errors for that product only.",
  "steps": [
   {"text": "Read the load per node, because a cluster that is evenly sized can still be unevenly loaded.",
    "code": r"""# redis node cpu: node-1 100%, node-2 21%, node-3 19%
# node-1 ops: 41,000/s for a single key family""",
    "lang": "bash"},
   {"text": "Find the key, which is the one product in the sale.",
    "code": r"""redis-cli --hotkeys
# product:p-8812:price   41,209 hits in 60s   <- one key, one node, because a key lives on one node""",
    "lang": "bash"},
   {"text": "Add a local copy in front, so the hottest keys are served without a network hop at all.",
    "code": r"""# 1 second in-process cache for the top keys, bounded to 1,000 entries
# a 1s staleness bound is acceptable for a price during a sale, and it removes 95% of the load
if v, ok := local.Get(key); ok { return v }
v, _ := redis.Get(key); local.Set(key, v, 1*time.Second)""",
    "lang": "go"},
   {"text": "Split the hot key, so a single key cannot be a single node's problem.",
    "code": r"""# read from one of 10 replicas of the same value, chosen per request
shard = rand.Intn(10)
v, _ := redis.Get(fmt.Sprintf("%s:r%d", key, shard))
# writes update all 10, which is fine because a price changes rarely""",
   "lang": "go"},
   {"text": "Verify with the same sale profile and read per-node load again.",
    "code": r"""# before: node-1 100%, p99 for that product 3,400ms, errors 4.1%
# after:  node-1 34%, p99 90ms, errors 0%, database cpu unchanged""",
   "lang": "bash"}],
  "final": "One key on one node cannot be scaled by adding nodes. A one second in-process copy in front of the shared cache, plus ten replicas of the hot key, took the node from 100 to 34 percent."},
 {"title": "The CDN that served one user's page to another",
  "problem": "A customer reports seeing another customer's name and order history on the account page. It happens once, cannot be reproduced, and the account page is behind a login. Two days later it happens again, to a different pair of customers.",
  "steps": [
   {"text": "Read the response headers the CDN saw, because a shared cache storing a private response is the only way this happens.",
    "code": r"""# GET /account  (authenticated)
# 200 OK
# Cache-Control: max-age=60          <- no private, so the CDN is allowed to store it
# X-Cache: HIT                       <- and it did""",
    "lang": "bash"},
   {"text": "Check how the cache key is built, because a response that varies by cookie needs to say so.",
    "code": r"""# the CDN key was path + host only, with no Vary and no cookie in the key
# so the first authenticated response was served to everyone for 60 seconds""",
    "lang": "bash"},
   {"text": "Fix the header at the origin, which is the only place that knows whether a response is per user.",
    "code": r"""# account routes
Cache-Control: private, no-store
# and a lint in the test suite: any authenticated route returning public or max-age fails the build""",
    "lang": "python"},
   {"text": "Add the header assertion to CI, because this class of bug comes back with the next new route.",
    "code": r"""def test_authenticated_routes_are_not_public():
    for route in authenticated_routes():
        r = client.get(route, headers=auth())
        assert "public" not in r.headers.get("cache-control", "")
        assert "no-store" in r.headers.get("cache-control", "")""",
    "lang": "python"},
   {"text": "Purge what is already cached and verify the header at the edge, not just at the origin.",
    "code": r"""# purge /account across the distribution, then check the edge
curl -sI https://www.example.com/account -H "Cookie: session=..." | grep -i cache
# cache-control: private, no-store
# x-cache: MISS""",
    "lang": "bash"}],
  "final": "An authenticated page was cached publicly because the header said max-age and nothing said private, and the CDN key ignored cookies. A no-store header, a purge and a CI assertion on authenticated routes fixed it and keeps it fixed."},
]

PAGE["mistakes"] = [
 {"title": "Caching without writing the freshness contract",
  "wrong": "Add a cache with a five minute TTL because five minutes sounds safe, and let each team decide what that means for their data.",
  "right": "Write the staleness bound per key family next to the cache, with the mechanism that enforces it and what happens on a miss.",
  "why": "A TTL is a promise about how wrong the data can be, and nobody agreed to it, so a price and a product description get the same five minutes and one of them is a support ticket. You catch it by measuring the age of the values you serve, per key family, rather than the hit ratio."},
 {"title": "Deleting a key that is not the key being read",
  "wrong": "The invalidator deletes product:8812:price while the reader uses product:8812:v3:price, and both look right in their own file.",
  "right": "One function builds the key, in one module, imported by the reader and the writer, so a mismatch is a type error rather than a support ticket.",
  "why": "Two teams writing key strings by hand is how a cache serves a value that expired three weeks ago while every dashboard says the TTL is five minutes. You catch it by scanning the keyspace for shapes nobody reads, and by sampling cached values against the source of truth."},
 {"title": "Caching a private response in a shared cache",
  "wrong": "An authenticated page returns Cache-Control: max-age=60 with no private and no no-store, and the CDN stores it.",
  "right": "Per-user responses are private or no-store, the cache key accounts for the cookie, and a test asserts the header on every authenticated route.",
  "why": "A shared cache storing a private response serves one customer's data to another, which is a security incident rather than a performance bug, and it is nearly impossible to reproduce after the entry expires. You catch it with a header assertion in CI, not with a bug report."},
 {"title": "Assuming a bigger cache is a better cache",
  "wrong": "The hit ratio is 88 percent, so double the memory and expect the load to halve.",
  "right": "Look at what the misses cost and what the working set actually is, because hit ratio without the cost of a miss says nothing about the load.",
  "why": "Memory buys hit ratio with diminishing returns, and a cache thrashing at its size limit evicts keys that are about to be used again, so the extra memory changes the eviction pattern rather than the hit count. You catch it by plotting hit ratio against size and watching evicted_keys, not by adding memory and hoping."},
 {"title": "Treating a cache as if it never fails",
  "wrong": "The read path calls the cache with no timeout and no fallback, so a cache node restart becomes a five second stall on every request.",
  "right": "A short timeout, a breaker, and an explicit decision about whether the cache fails open to the database or closed, with the database capacity to survive it.",
  "why": "A cache that fails closed turns a cache incident into a service outage, and a cache that fails open turns it into a database incident, so the decision has to be made with the database's headroom in mind. You catch it by killing a cache node in staging and reading the user-visible latency and error rate, not the cache's own metrics."},
]

PAGE["interview"] = [
 {"q": "What is the freshness contract for a cache, and why does it matter?",
  "a": "It is three things written down per key family: where the copy lives, how stale it is allowed to be, and what happens on a miss. It matters because a TTL is a product promise disguised as a configuration value. A price can tolerate ten seconds, a description can tolerate minutes, and a balance should not be cached at all, and the mechanism follows from that: a TTL for time-based data, a version key for event-based data, nothing for data where a wrong answer is worse than a slow one."},
 {"q": "Compare cache-aside, read-through, write-through and write-behind.",
  "a": "Cache-aside keeps the logic in the caller, survives a cache outage because the database is still the source of truth, and duplicates the logic everywhere. Read-through moves that into the cache client. Write-through writes both synchronously, keeping the cache warm at the cost of the cache's latency on every write and a cache outage blocking writes. Write-behind acknowledges the write before it reaches the database, which is fast and can lose an acknowledged write. The choice is where you want the failure to land."},
 {"q": "How do you invalidate a cache correctly?",
  "a": "Use a version key plus a TTL. The version key makes a change create a new key, so old entries become unreachable and expire on their own, and nothing has to be deleted under load. The TTL is the backstop for a missed event or a bug in the invalidation path, so the worst case is bounded staleness rather than a wrong value for a day. Pure event-driven deletion is faster and more fragile, and pure TTL guarantees only that the staleness is bounded."},
 {"q": "What is a cache stampede and how do you prevent it?",
  "a": "One popular key expires, thousands of requests miss at the same moment, and they all rebuild the same value against the database. Prevent it with single flight, so one request rebuilds while the others wait briefly or get the stale value, and with stale-while-revalidate, which serves the old value while a background refresh happens. Jittered TTLs prevent the related avalanche, where many keys written together expire together."},
 {"q": "How do you decide whether a cache should fail open or closed?",
  "a": "By asking what the database can take. Failing open means serving from the source of truth, which is correct and slower, and is right for read paths only if the database has the headroom for the uncached load. Failing closed means returning an error, which is right when the database genuinely cannot absorb the traffic, and it must come with a fast error rather than a timeout. Either way, the cache call needs a short timeout and a breaker, because a hung cache is worse than a missing one."},
 {"q": "How would you cache a page that is personalised?",
  "a": "By separating the personalised part from the shared part. Cache the shared shell publicly at the CDN, and render the per-user fragment from an endpoint that is private or no-store. If the whole page must be per user, it is not a candidate for a shared cache at all. The failure to avoid is a public header on a per-user response, because a CDN will store it and serve it to someone else, which is a security incident."},
 {"q": "What does a 95 percent hit ratio tell you?",
  "a": "Almost nothing on its own. It says 5 percent of requests go to the source, and what matters is the cost of those misses and the shape of the traffic. A 95 percent hit rate on a 2ms query saves little, and an 80 percent hit rate on a 900ms external API saves a lot. The numbers to read together are hit ratio, cost per miss, and the age of the values served."},
 {"q": "How do you size a cache?",
  "a": "From the working set and the cost curve, not from a guess. Measure the hit ratio as the size grows and find where it flattens, because the first chunk of memory buys most of the benefit. Then watch evicted_keys and the hit ratio together: eviction with a falling hit ratio means the working set does not fit and the cache is thrashing rather than caching. Size for the knee, and keep the source of truth able to survive a cold start."},
 {"q": "What is cache penetration and how do you handle it?",
  "a": "Requests for keys that do not exist, so every request misses and reaches the database. It happens with a scraper walking ids, or an endpoint that accepts arbitrary input. Handle it by caching the absence for a short time, by validating ids before the lookup so an impossible key never reaches the cache, and by rate limiting the endpoint. Without that, a bad actor gets a free way to turn your cache into a database amplifier."},
 {"q": "How do you test that a caching change is safe?",
  "a": "By testing the states nobody designs for: an empty cache, a cache node down, and a stale entry. Load test the cold start and compare it with the database's capacity, kill a cache node in staging and read user-visible latency, and assert the headers on authenticated routes. Then run a sampled comparison between cached values and the source of truth, which catches the invalidation bugs that no unit test will."},
]

PAGE["practice"] = [
 {"task": "Write the freshness contract for every cache in one service: key family, TTL, invalidation mechanism, and what happens on a miss. Then check each one against what the product actually promises.",
  "good": "At least one entry turns out to have no invalidation beyond a TTL, and at least one turns out to be a key shape nobody writes. You can say, per key family, how stale the value can be and which mechanism enforces it."},
 {"task": "Take a cached read path and break the cache three ways: empty it, kill a node, and serve a stale entry on purpose. Measure what the user sees in each case.",
  "good": "You have numbers for the cold start against the database's capacity, a decision about fail open versus fail closed written down, and a timeout and breaker on the cache call. The cold start number is the one that decides whether a deploy can restart the fleet."},
 {"task": "Add a sampled comparison between cached values and the source of truth for one key family, and let it run for a week.",
  "good": "It finds at least one mismatch you did not know about, and the alarm names the key and both values. After the fix, the mismatch rate stays at zero and you have a permanent guard against the next invalidation bug."},
]

PAGE["next"] = [
 ["Redis: key eviction and memory policies", "https://redis.io/docs/latest/develop/reference/eviction/"],
 ["MDN: HTTP caching and the Cache-Control header", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching"],
 ["Cloudflare: what is cache invalidation", "https://www.cloudflare.com/learning/cdn/what-is-caching/"],
 ["Amazon: caching best practices and the thundering herd", "https://aws.amazon.com/caching/best-practices/"],
]

COMPANY = [
 {"title": "A marketplace that cached its way out of a database upgrade",
  "context": "A marketplace with one Postgres primary at 85 percent CPU, a product catalogue that changed hourly, and a two week window before the next traffic peak. A new primary was six weeks out, so the team cached instead: category listings, product pages, and the price fragments, each with a different freshness contract and a different invalidation path. The primary went to 30 percent, the peak passed without an incident, and the two caches that caused the most trouble were the two nobody had written a contract for.",
  "flow": [
   {"step": "Measure what the database is actually doing, per statement, before caching anything.",
    "code": r"""SELECT queryid, calls, mean_exec_time,
       round(100 * total_exec_time / sum(total_exec_time) OVER (), 1) AS pct
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5;
-- category listing 58%, product by id 24%, search 9%"""},
   {"step": "Write the freshness contract per key family, with the product owner in the room.",
    "code": r"""# category listing  ttl 300s  invalidated by catalogue version bump
# product by id     ttl 600s  invalidated by product-changed event, version key
# price             ttl 10s   invalidated by price-changed event, never cached for logged-out cart"""},
   {"step": "Make one key function per family and share it between the reader and the invalidator.",
    "code": r"""def product_key(id, version): return f"product:{id}:v{version}"
def price_key(id, updated_at): return f"price:{id}:v{int(updated_at.timestamp())}"
# both services import from cache_keys, so a mismatch cannot be typed by hand"""},
   {"step": "Add single flight and jitter, because the first version produced a stampede on every category expiry.",
    "code": r"""# before: 2,400 requests rebuilding the same category listing within 200ms
# after: singleflight per key, and ttl = base + rand(0..base/10)"""},
   {"step": "Add the cold start plan, because a cache that is empty is a different system.",
    "code": r"""# warm the 5,000 most viewed products before readiness passes (about 6 seconds)
# rolling deploy with maxUnavailable 1, and a preStop that keeps serving for 10 seconds"""},
  ],
  "failures": [
   {"what": "The price cache was written with a key built in the reader and deleted with a key built in the invalidator.",
    "why": "The delete removed a key nobody read, so a stale price stayed reachable until the product version changed, which was sometimes three weeks.",
    "fix": "One key function per family, imported by both sides, plus a sampled comparison between cached values and the database with an alarm above a 1 percent mismatch."},
   {"what": "The first deploy after the cache shipped restarted all twelve instances at once.",
    "why": "Category listings were cached in process, so the fleet went cold together and the database took the full uncached load, which it had never been sized for.",
    "fix": "Moved the hot path to a shared cache, added a warm step before readiness, and switched to a rolling deploy with a preStop delay."},
   {"what": "A category listing with 40,000 requests a minute expired on a fixed TTL with no single flight.",
    "why": "Every instance missed at the same moment and rebuilt the same listing, so the database saw a burst larger than the traffic the cache was absorbing.",
    "fix": "Single flight per key, stale-while-revalidate so the old listing is served during the rebuild, and jittered TTLs so families of keys do not expire together."},
  ],
  "question": "Why not cache everything and skip the database upgrade entirely? Because two of the read paths have no safe staleness bound, and because a cache does not remove the need for a database that can survive a cold start. Caching bought two weeks and a lower bill; the primary was still replaced."},
 {"title": "A SaaS product that served one tenant's data to another",
  "context": "A multi-tenant SaaS product with a CDN in front of its API, a shared redis for session and permission lookups, and per-tenant dashboards that were expensive to render. The team added edge caching to cut render time, and three days later a customer reported seeing another customer's project list. The incident was not a cache bug in the usual sense: every component did exactly what it was told.",
  "flow": [
   {"step": "Read the response headers and the cache key the edge actually used.",
    "code": r"""# GET /api/projects  (Authorization: Bearer ...)
# 200, Cache-Control: max-age=30
# edge key: host + path only, with no tenant and no Vary
# so the first tenant's list was served to every tenant for 30 seconds"""},
   {"step": "Find every route that returns per-tenant data and check its headers, because this is never one route.",
    "code": r"""# 14 routes returned per-tenant data, 9 of them with a public max-age
# the ones behind the dashboard were the dangerous ones"""},
   {"step": "Fix the origin: per-tenant responses are private, and the shared ones say what they vary on.",
    "code": r"""# per tenant
Cache-Control: private, no-store
# shared, tenant-independent
Cache-Control: public, max-age=300
Vary: Accept-Encoding, X-Tenant-Region"""},
   {"step": "Add the test that makes the rule enforceable, since the next route will be written by someone who was not in this incident.",
    "code": r"""def test_tenant_routes_are_private():
    for route in tenant_routes():
        r = client.get(route, headers=auth(tenant="t-1"))
        cc = r.headers.get("cache-control", "")
        assert "no-store" in cc or "private" in cc, route"""},
   {"step": "Purge the edge and verify from outside, as a second tenant.",
    "code": r"""# purge all, then request as t-1 and t-2 and compare bodies and headers
# x-cache: MISS for both, cache-control: private, no-store, bodies differ"""},
  ],
  "failures": [
   {"what": "The edge cache key was host plus path, with no tenant and no Vary header.",
    "why": "Every authenticated response was stored under a key that ignored who asked for it, so the first response of the window was served to everyone in it.",
    "fix": "Tenant routes return no-store, shared routes declare Vary, and the cache key now includes the tenant header for the routes that need it."},
   {"what": "The permission lookup was cached in redis under a key that did not include the tenant.",
    "why": "A user who moved between two organisations saw the permissions of whichever tenant had populated the key last, which was a second cross-tenant bug found during the same review.",
    "fix": "Keys are built by one function that requires a tenant argument, and a test asserts that no permission key can be built without one."},
   {"what": "There was no test that a per-tenant route was not publicly cacheable.",
    "why": "The rule existed in a wiki page, and nine routes already broke it before the incident, so the bug was one deploy away for months.",
    "fix": "A CI test fails the build if a tenant-scoped route returns a public or max-age header without private or no-store."},
  ],
  "question": "How do you decide what is cacheable at the edge? By asking whether the response would be identical for every user, and if the answer needs a condition, it is not cacheable at the edge. Personalised, authenticated and tenant-scoped responses are private by default, and the shared ones declare what they vary on."},
]

PROJECTS = [
 {"title": "Write the freshness contract for a real service",
  "brief": "Take a service with at least one cache and write down, per key family, where the copy lives, how stale it may be, how it is invalidated and what happens on a miss. Then check each entry against what the product actually promises.",
  "time": "An afternoon",
  "stack": "Any service with a cache, its metrics, and access to the product owner",
  "steps": [
   {"text": "Inventory every cache, including the ones nobody calls caches: HTTP headers, in-process maps, the ORM's identity map.",
    "code": r"""# key family, location, ttl, invalidation, on miss, agreed staleness"""},
   {"text": "Measure the age of what you serve, not just the hit ratio.",
    "code": r"""# cache_age_seconds{p50,p99} per key family, from a timestamp stored with the value"""},
   {"text": "Fix the two worst mismatches between the contract and the product promise.",
    "code": r"""# usually: a price on a long ttl, or a per-user value on a shared cache"""},
   {"text": "Add the alarm that catches a contract being broken later.",
    "code": r"""# age p99 above the agreed bound, or mismatch rate above 1% on a sample"""},
  ],
  "done": ["One page listing every cache, its contract, and who agreed to the staleness",
           "Measured age per key family, not just hit ratio",
           "At least one wrong TTL or key shape found and fixed",
           "An alarm on served age or sampled mismatch, so the contract is enforced rather than documented"],
  "learn": "Most caching incidents are contract violations rather than capacity problems, and writing the contract down is what makes them visible before a customer finds them."},
 {"title": "Break a cache four ways and measure what the user sees",
  "brief": "Take one cached read path and put it through an empty cache, a dead cache node, a stampede on one key, and a stale entry. Record user-visible latency and error rate for each, then fix the two that are unacceptable.",
  "time": "An evening",
  "stack": "Any service with a cache, a load generator, and a way to flush or kill the cache",
  "steps": [
   {"text": "Establish the baseline with a warm cache and a fixed load.",
    "code": r"""# 800 rps, p99 120ms, db cpu 25%"""},
   {"text": "Flush the cache under load and watch the database.",
    "code": r"""# hit ratio 0%, db cpu 100%, p99 4,800ms   <- the cold start number"""},
   {"text": "Kill the cache node and read the application's behaviour.",
    "code": r"""# with a 5s timeout and no breaker: p99 5,200ms and errors climb
# with a 50ms timeout and a breaker: p99 260ms, errors 0, database absorbs it"""},
   {"text": "Expire one hot key on purpose and count the rebuilds.",
    "code": r"""# before single flight: 2,400 rebuilds in 200ms
# after: 1 rebuild, others served stale for 300ms"""},
  ],
  "done": ["Four measured scenarios with user-visible numbers",
           "A written decision on fail open versus fail closed, with the database headroom behind it",
           "A cold start plan: warm before ready, and a rolling deploy",
           "Single flight and stale-while-revalidate on the hot keys"],
  "learn": "An empty cache is a different system, and the four failure modes have different fixes, so measuring them separately is the only way to know which one you have."},
 {"title": "Build a key module and a mismatch alarm",
  "brief": "Replace hand-written cache keys in one service with a single key module, then add a sampler that compares cached values with the source of truth and alerts on disagreement.",
  "time": "An evening",
  "stack": "Any language, any cache, and read access to the source of truth",
  "steps": [
   {"text": "Find every key string in the codebase and group them by family.",
    "code": r"""rg -n 'f"product:|"product:' --type py | wc -l    # 41 occurrences, 6 shapes"""},
   {"text": "Write one function per family, with the version as a required argument.",
    "code": r"""def price_key(id: str, updated_at: datetime) -> str:
    return f"price:{id}:v{int(updated_at.timestamp())}\""""},
   {"text": "Replace the call sites and make the old shape unrepresentable.",
    "code": r"""# a lint rule or a type that only the module can build"""},
   {"text": "Add the sampler and the alarm.",
    "code": r"""# every 5 minutes: 200 random keys, compare with the db, alarm above 1% mismatch"""},
  ],
  "done": ["One key function per family, imported everywhere",
           "No hand-built key strings left in the service",
           "A sampler running against the real keyspace with an alarm",
           "A runbook entry for what a mismatch means and who owns the invalidation"],
  "learn": "A cache bug is usually a naming bug, and one module plus one sampler removes the class of failure rather than the instance."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "system design", "practical", "debugging",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "The three failure modes: stampede, penetration and avalanche": {
  "svg": chain([
   {"t": "Requests arrive", "s": "for a key that should be cached", "f": "fails here: the key is not cached for a reason nobody checked"},
   {"t": "Cache lookup", "s": "returns a value, or a miss", "f": "fails here: a miss on a hot key is thousands of misses at the same moment"},
   {"t": "Rebuild", "s": "one query or call per miss, all identical", "f": "fails here: without single flight every request rebuilds the same value"},
   {"t": "Database", "s": "takes the load the cache was absorbing", "f": "fails here: it was sized for the cached steady state, not for a cold start"},
   {"t": "Missing keys", "s": "requests for ids that do not exist", "f": "fails here: they miss forever and make the database an amplifier"},
   {"t": "Expiry alignment", "s": "many keys written together expire together", "f": "fails here: a fixed TTL without jitter synchronises the whole working set"},
  ]),
  "caption": "Three ways a cache stops protecting the thing it was added to protect.",
  "steps": steps(
   ("Requests arrive", "ask for values the cache is supposed to hold", "a key, and a request that will miss if the key is absent", "a key that was never cached, or was cached under a different shape, misses every time and nobody notices because the hit ratio is an average"),
   ("Cache lookup", "answers with a value or a miss", "a value, or the absence of one", "a single hot key expiring produces thousands of simultaneous misses, and the cache looks healthy at 94 percent while one key is at zero"),
   ("Rebuild", "repeats the expensive work for each miss", "the same query, or the same external call, sent many times", "without single flight, every waiting request rebuilds the same value, so one expiry becomes a burst larger than the traffic the cache was carrying"),
   ("Database", "serves the misses that reach it", "queries, and the connections they hold", "it was sized for the cached steady state, so a cold start or a stampede saturates it and the latency of everything else rises with it"),
   ("Missing keys", "request ids that do not exist, by accident or on purpose", "requests that can never be cached, by definition", "a scraper walking ids turns the cache into a database amplifier, which is why absent keys are cached briefly and ids are validated before the lookup"),
   ("Expiry alignment", "expires keys that were written at the same time", "a synchronised wave of misses", "a fixed TTL with no jitter makes the whole working set expire together, which is the avalanche, and it is entirely avoidable with a random offset"),
  ),
 },
 "Warming, cold starts and failing open": {
  "svg": chain([
   {"t": "Deploy starts", "s": "instances restart, caches are empty", "f": "fails here: a fleet restart empties every in-process cache at once"},
   {"t": "Readiness", "s": "decides whether the instance takes traffic", "f": "fails here: it passes before the cache is warm, so cold instances serve"},
   {"t": "First requests", "s": "all miss, all reach the database", "f": "fails here: the database sees the full uncached load it was never sized for"},
   {"t": "Cache timeout", "s": "how long a cache call is allowed to take", "f": "fails here: a five second timeout on a dead cache parks every request thread"},
   {"t": "Fail open or closed", "s": "the decision made once, per cache", "f": "fails here: failing closed turns a cache incident into an outage"},
   {"t": "Steady state", "s": "hit ratio back to normal", "f": "fails here: the recovery takes longer than the deploy, so the next one starts cold again"},
  ]),
  "caption": "What a cold cache does to a system, and the two decisions that decide whether it is an incident.",
  "steps": steps(
   ("Deploy starts", "restarts the instances that hold the cache", "new processes, and empty in-memory state", "an in-process cache dies with the process, so a rolling restart is fine and a fleet restart is a cold start for every request at once"),
   ("Readiness", "is the gate between a cold instance and live traffic", "a ready signal, and then requests", "if readiness passes before the cache is warm, the database receives the uncached load, and that is a capacity question with a number attached"),
   ("First requests", "miss the cache and go to the source of truth", "the same expensive queries the cache existed to avoid", "the database was sized for the cached steady state, so the first minute after a cold start is the highest load it will ever see"),
   ("Cache timeout", "bounds how long a request waits on the cache", "a deadline, and a fallback path", "a long timeout on a dead cache parks request threads, and parked threads exhaust the pool, which turns a cache incident into a service outage"),
   ("Fail open or closed", "decides whether a missing cache is slower or fatal", "either a database read or an error to the user", "failing closed is only defensible when the database genuinely cannot absorb the load, and then it needs a fast error rather than a timeout"),
   ("Steady state", "returns when the working set is warm again", "a normal hit ratio, and normal database load", "if the warm up is slower than the deploy cadence, the system never reaches steady state between deploys and the database carries the difference"),
  ),
 },
}}

VIDEOS = {
 "A cache is a copy with a freshness contract": {
  "id": "zgMYBhenPOI", "title": "Caching Was HARD Until I Learned These 17 Concepts",
  "channel": "System Design School", "length": "10:55", "views": "37K",
  "why": "Eleven minutes that name the decisions rather than the tools: what to cache, for how long, and what happens when the answer is wrong. The fastest way to see that the contract, not the library, is the thing you are designing."},
 "Cache-aside, read-through, write-through, write-behind": {
  "id": "nOFyeXFhpLk", "title": "Redis Caching Strategies Explained: Cache Aside vs Write-Through Patterns",
  "channel": "The Techzeen", "length": "7:41", "views": "302",
  "why": "Seven minutes comparing the two patterns this concept turns on, with the write path shown rather than described. Very small channel at 302 views, and the only one here that puts cache-aside and write-through side by side."},
 "Invalidation: TTL, version keys and events": {
  "id": "OYZCcVbKCKE", "title": "Cache invalidation isn't a hard problem",
  "channel": "CodeOpinion", "length": "7:37", "views": "23.5K",
  "why": "An argument rather than a tutorial: that invalidation is hard because the cache is being asked to answer a question the model cannot, and what changes when you design the write path for it. Seven minutes, and it will make you rewrite a key scheme."},
 "The three failure modes: stampede, penetration and avalanche": {
  "id": "PiUu7DyBtWc", "title": "Cache in System Design - Complete Guide | Redis, LRU, Consistency, Stampede, Hot Key",
  "channel": "Mohit Chhabra", "length": "2:04:22", "views": "15.7K",
  "why": "Two hours that cover the failure modes as named problems, including the hot key case that a hit ratio will never show you. Long, so watch the stampede and hot key sections for this concept and keep the rest as reference."},
 "Consistency: where the cache lies to a user": {
  "id": "1NngTUYPdpI", "title": "Caching in System Design Interviews w/ Meta Staff Engineer",
  "channel": "Hello Interview", "length": "30:13", "views": "299.6K",
  "why": "Half an hour on the consistency questions that decide a design: what a stale read costs, who is allowed to see one, and how the write path has to change to make invalidation correct. The best explanation here of the race this concept describes."},
 "Eviction, sizing and whether the cache is worth it": {
  "id": "72eZWhx4mDs", "title": "Redis Cache Eviction Explained | How TTL, LRU & LFU Actually Work",
  "channel": "Java Techie", "length": "14:51", "views": "7.4K",
  "why": "Fifteen minutes on what actually happens when the cache is full, which is the part that decides whether more memory helps. It shows the policies behaving rather than defining them, and the eviction counter is the metric this concept tells you to watch."},
 "Where caches live, and which one is lying": {
  "id": "Cy2ZJOBgk84", "title": "Deep Dive into HTTP Caching: cache-control, no-cache, no-store, max-age, ETag",
  "channel": "Software Developer Diaries", "length": "21:27", "views": "54.6K",
  "why": "Twenty one minutes on the headers that decide what a CDN and a browser are allowed to do with a response, which is where the cross-user caching bug in this page comes from. The clearest treatment of private versus public that I found."},
 "Warming, cold starts and failing open": {
  "id": "ETvLl-8bPbo", "title": "Caching For System Design: Redis, CDN, Cache Patterns Explained",
  "channel": "System Design Lab", "length": "1:05:11", "views": "8.5K",
  "why": "An hour covering the layers end to end, useful for seeing where a cache sits in a request and what a cold one costs. It does not focus on cold starts or failure behaviour, so treat it as the map and this page as the rules."},
}
