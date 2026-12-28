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
   "body": "Every cached value has three properties whether or not anyone wrote them down: where the copy lives, how long it is allowed to be wrong, and what happens when it is missing. Writing those three down per cache is the whole discipline. A price can tolerate seconds, a product description can tolerate minutes, a balance cannot tolerate any staleness at all and probably should not be cached. The contract decides the mechanism: a TTL for things that are roughly time-based, a version key for things that change on an event, and no cache at all for things where a wrong answer is worse than a slow one.",
   "code": r"""# the contract, written next to the cache, per key family
# key                 ttl     invalidation        on miss
# product:description 300s    version bump        read db, 1 query
# product:price       10s     price-changed event read db, 1 query
# account:balance     none    never cached        always read db
# search:facets       60s     catalogue event     rebuild, 40ms

# and the metric that proves the contract is being kept
# cache_age_seconds{p99}   <- how old is the value we are serving
# cache_hit_ratio          <- is it worth keeping at all""",
   "lang": "bash"},
  {"name": "Cache-aside, read-through, write-through, write-behind",
   "body": "Cache-aside is the default: the application checks the cache, reads the database on a miss, and writes the value back. It is simple, it survives a cache outage because the database is still the source of truth, and it puts the logic in every caller. Read-through moves that logic into the cache client. Write-through writes to the cache and the database together, which keeps the cache warm but makes every write pay the cache's latency. Write-behind writes to the cache and flushes to the database later, which is fast and risks losing acknowledged writes. The choice is really about where you want the failure: cache-aside fails to the database, write-behind fails to data loss.",
   "code": r"""# cache-aside, with the miss path explicit
def get_product(id):
    key = f"product:{id}:v{version(id)}"
    if (v := cache.get(key)) is not None:
        return v
    v = db.query_one("SELECT ... FROM products WHERE id = %s", id)
    cache.set(key, v, ttl=300)
    return v

# write-through: the write pays for the cache, so a cache outage blocks writes
db.execute("UPDATE products SET price = %s WHERE id = %s", price, id)
cache.set(f"product:{id}:price", price, ttl=10)

# write-behind: fast, and an acknowledged write can be lost with the cache node
cache.set(f"product:{id}:price", price)   # flushed to the db by a background worker""",
   "lang": "python"},
  {"name": "Invalidation: TTL, version keys and events",
   "body": "There are three ways a cached copy stops being served: it expires, its key changes, or something deletes it. TTL is the simplest and the only one that works when the writer does not know about the cache, but it guarantees only that staleness is bounded, not that it is small. A version key makes the key itself change when the data changes, which means old entries become unreachable and expire on their own, and it never deletes anything under load. Event-driven deletion is the fastest and the most fragile, because it depends on a message that can be missed, and a missed invalidation leaves a wrong value until the TTL catches it. The robust combination is a version key plus a TTL as a backstop, so a missed event costs a bounded staleness rather than a day.",
   "code": r"""# version key: the cache key carries the version, so a change makes a new key
version = redis.get(f"ver:catalog") or "0"
key = f"product:{id}:v{version}"
# a write bumps the version once, and every product key becomes stale at once
redis.incr("ver:catalog")

# event driven deletion, with the TTL still present as a backstop
def on_price_changed(event):
    cache.delete(f"product:{event['id']}:price")
# if this consumer is down, the price is wrong for at most 10 seconds, not forever""",
   "lang": "python"},
  {"name": "The three failure modes: stampede, penetration and avalanche",
   "body": "A stampede is one popular key expiring and thousands of requests missing at once, all of them rebuilding the same value. Penetration is requests for keys that do not exist, which miss the cache every time and go to the database, usually because someone is walking ids or an attacker found the endpoint. An avalanche is many keys expiring at the same moment, typically because they were all written with the same TTL at the same time after a deploy or a cache flush. Each has a different fix: single flight and stale-while-revalidate for the stampede, negative caching and validation for penetration, and jittered TTLs for the avalanche.",
   "code": r"""# stampede: one rebuild per key, others wait briefly or serve stale
val, ok := cache.Get(key)
if !ok {
    val, _ = singleflight.Do(key, func() (any, error) { return rebuild(key) })
}

# penetration: cache the absence too, briefly, so a bad id is not a free database hit
if row == nil { cache.Set(key, MISSING, 30*time.Second) }

# avalanche: jitter every TTL, so keys written together do not expire together
ttl := base + time.Duration(rand.Int63n(int64(base/10)))""",
   "lang": "go"},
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
