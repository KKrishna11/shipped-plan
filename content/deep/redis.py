# -*- coding: utf-8 -*-
"""Deep page: Redis."""

from diagrams import chain, steps

PAGE = {
 "title": "Redis",
 "standfirst": "Redis is a data structure server that keeps everything in memory and runs one command at a time. That single sentence explains the speed, the atomicity, and every incident you will have with it. This page is about the three jobs people give it, cache, coordination and queue, and which of them it can actually be trusted with.",
 "what": {
  "plain": "Redis is a server that holds data in RAM and answers commands over a socket using a text protocol called RESP. You talk to it with redis-cli, a client library, or any of a hundred drivers. It is not a table store and not a document store: it is a set of typed values, strings, hashes, lists, sets, sorted sets, plus streams, bitmaps and HyperLogLog, and each type has commands that run on the server. Commands execute one at a time on a single thread, so every individual command is atomic with respect to every other. That one decision gives you the good part, no locks and no races inside a command, and the bad part, one slow command blocks everyone and your data has to fit in memory.",
  "picture": "A mobile app's backend at 3,000 requests a second: sessions in Redis as a hash per user with a 30 minute TTL, a rate limiter as a counter per API key, a feed cache as a sorted set of post ids per user, and a job queue as a list four workers block on. At 2am p99 goes from 8ms to 400ms and clients start timing out. The cause is a support dashboard that ran KEYS session:* to count live sessions: 1.4 million keys, one command, 947ms on the single thread, and every other client queued behind it. Nothing was broken except the assumption that a command is cheap.",
  "aside": "The useful mental model is not 'a cache'. It is 'a server with one worker and a fixed amount of memory'. Every rule on this page follows from those two facts.",
 },
 "why": {
  "problem": "Almost every backend you join uses Redis for something: sessions, rate limits, queues, locks, leaderboards, cache. It is cheap to add and easy to misuse, and the misuse shows up as an incident rather than a failing test. You need to know which patterns stay correct under concurrency, what happens when memory fills, and what you lose when the process restarts or a replica takes over.",
  "before": "Before Redis the same jobs went to memcached (a plain key-value cache with no structures and no persistence), to database tables (a sessions table, a jobs table, both polled), or to the filesystem. Each worked, and each had a cost: memcached could not hold a counter or a queue, a sessions table put every page view through the primary database, and a jobs table needed polling or LISTEN/NOTIFY. Redis combined the speed of memcached with structures that make a counter, a queue, a set membership test and a leaderboard one command each, plus optional persistence so a restart is not automatically a cold cache.",
  "aside": "The vocabulary is also how interviewers check whether you have operated one. Why is it single threaded, what happens at maxmemory, and how do you make a lock safe are three questions that separate people who have run it from people who have imported a client.",
 },
 "concepts": [
  {"name": "One thread, one hash table: how commands run",
   "body": "The server reads a command, executes it, writes the reply, then reads the next. One thread runs that loop. Since Redis 6 there are IO threads for reading and writing sockets, but command execution is still serialised. The keyspace is a hash table from key to value, and each value carries an encoding: a small hash is a flat list of field and value pairs until it passes a threshold and becomes a real hash table, a set of small integers is a sorted array, a short string is stored inline in the object. Those encodings are why a key can cost tens of bytes instead of hundreds, and why the same logical data can cost four times more depending on how you store it. Atomicity comes free: INCR cannot interleave with another INCR because nothing else runs while it executes. The price is that every command has to be fast. The documentation gives a complexity for each one, O(1) and O(log N) are fine, and O(N) over a key with a million elements is a stall for every other client. KEYS, FLUSHALL, SMEMBERS on a huge set, and a Lua script with a loop are the usual suspects.",
   "code": r'''# how long a command actually takes, and which one is the problem
redis-cli --latency -h cache.internal
# min: 0, max: 1, avg: 0.31 (msec)

redis-cli INFO commandstats | head -4
# cmdstat_get:calls=18420331,usec=41219433,usec_per_call=2.24
# cmdstat_keys:calls=3,usec=2841002,usec_per_call=947000

redis-cli SLOWLOG GET 5
# 1) 1) (integer) 1841
#    2) (integer) 1766891000
#    3) (integer) 947033      <- microseconds, 947ms
#    4) 1) "KEYS"
#       2) "session:*"

# the safe replacement for a keyspace walk: a cursor, bounded work per call
redis-cli --scan --pattern 'session:*' --count 1000 | head
# and for a count, keep a counter instead of asking the keyspace
redis-cli INCR stats:sessions:created''',
   "lang": "bash"},
  {"name": "The five structures you actually use",
   "body": "A string holds bytes: a counter, a JSON blob, a flag, a serialised session. A hash holds fields under one key, so you can update one field of a profile without reading and rewriting the object, and a hundred user fields cost one key instead of a hundred. A list is a linked list of strings: good as a queue with LPUSH and BRPOP, bad for random access, and it has no membership test. A set is unordered unique strings, which makes it the right shape for membership, deduplication and intersections. A sorted set is the one that makes Redis worth running: unique members each with a score, kept in order, so a leaderboard, a sliding window, a timeline or a priority queue is one command instead of a sort in your application. Choose by the operation you need most, not by the shape of the data. If the question is 'is this id in the set', a set beats a JSON array. If it is 'top ten by score', a sorted set beats fetching and sorting. If it is 'the whole object, one field at a time', a hash beats five keys that can drift out of sync.",
   "code": r'''# a profile as a hash: one key, field level updates, one TTL
HSET user:42 name "Asha" plan pro credits 12
HGET user:42 plan            # pro
HINCRBY user:42 credits -1   # 11
HGETALL user:42
EXPIRE user:42 86400

# a queue as a list
LPUSH queue:emails '{"id":8812}'
RPOP queue:emails

# membership and dedupe as a set
SADD seen:2026-12-28 post:991
SISMEMBER seen:2026-12-28 post:991   # 1
SCARD seen:2026-12-28               # how many today

# order as a sorted set: score is the sort key
ZADD leaderboard 4200 asha 3900 ravi 5100 meera
ZINCRBY leaderboard 50 asha
ZREVRANGE leaderboard 0 2 WITHSCORES
# 1) "meera"  2) "5100"
# 3) "asha"   4) "4250"
# 5) "ravi"   6) "3900"

# memory cost of the same data, three ways
MEMORY USAGE user:42            # 112 bytes for the hash above
MEMORY USAGE leaderboard        # 152 bytes for three members''',
   "lang": "bash"},
  {"name": "TTLs, memory limits and eviction",
   "body": "Every key can carry an expiry, and expiry is what makes a cache a cache rather than a slow leak. SET with EX or PX, or EXPIRE afterwards; TTL reports the seconds left; a key without one lives until something deletes it. Expiry is lazy plus sampled: Redis checks a key when it is touched, and a background cycle samples keys that have TTLs and removes them, so memory comes back gradually instead of at the exact second. maxmemory is the ceiling. When it is reached the maxmemory-policy decides what happens: noeviction returns an error on writes and keeps serving reads, allkeys-lru and allkeys-lfu evict anything, volatile-lru, volatile-lfu and volatile-ttl evict only keys that have a TTL, allkeys-random is for access patterns that are genuinely uniform. Two numbers matter: used_memory against maxmemory, and evicted_keys. Eviction is silent and per instance, which is why a cache evicting is normal and a queue key evicted is data loss. Do not run a queue and a cache on one instance under a policy that evicts.",
   "code": r'''CONFIG SET maxmemory 4gb
CONFIG SET maxmemory-policy allkeys-lru
CONFIG GET maxmemory-policy
# 1) "maxmemory-policy"  2) "allkeys-lru"

SET session:abc "uid=42" EX 1800
TTL session:abc        # 1800
PERSIST session:abc    # drop the TTL on purpose

INFO memory | grep -E "used_memory_human|maxmemory_human|mem_fragmentation"
# used_memory_human:3.71G
# maxmemory_human:4.00G
# mem_fragmentation_ratio:1.08

INFO stats | grep -E "evicted_keys|keyspace_hits|keyspace_misses"
# evicted_keys:1204418
# keyspace_hits:91203344
# keyspace_misses:8812031      -> a 91 percent hit rate, worth knowing

# what happens with noeviction, on the write path only
SET cache:new "x"
# (error) OOM command not allowed when used memory > 'maxmemory'.''',
   "lang": "bash"},
  {"name": "Cache aside, and the three ways a cache fails",
   "body": "Cache aside is the default pattern: read the cache, on a miss read the database and write the value back with a TTL. It has three named failures. A stampede, also called a thundering herd, is many requests missing the same key at the same moment, all hitting the database, which is what happens right after a deploy or when a hot key expires: fix it with TTL jitter, a short lock so only one caller rebuilds, and serving stale while the refresh happens. Penetration is repeated misses for keys that do not exist, from a bad actor walking ids or from a bug: fix it with a short negative cache entry and validation before the cache. Avalanche is many keys expiring together, usually because they were all written at the same second, and jitter on the TTL is the fix. The write side is its own decision. Write through updates cache and database in the same request, two writes that can disagree. Write behind (or write back) writes the cache and flushes to the database later, which is fast and loses data on a crash. The safest default is to write the database and delete the cache, then let the next read rebuild, because two concurrent writers can update a cache in the wrong order and a stale value with a long TTL outlives the bug that wrote it.",
   "code": 'import json, random, sqlite3, redis\n\nr = redis.Redis(host="cache.internal", port=6379, decode_responses=True)\nconn = sqlite3.connect("shop.db")\n\ndef get_product(pid: int):\n    key = f"product:{pid}"\n    cached = r.get(key)\n    if cached is not None:\n        return None if cached == "null" else json.loads(cached)\n    row = conn.execute("select id, name, price from products where id = ?", (pid,)).fetchone()\n    if row is None:\n        r.set(key, "null", ex=30)             # negative cache, short TTL\n        return None\n    value = {"id": row[0], "name": row[1], "price": row[2]}\n    r.set(key, json.dumps(value), ex=600 + random.randint(0, 120))   # jitter\n    return value\n\ndef update_price(pid: int, price: str) -> None:\n    conn.execute("update products set price = ? where id = ?", (price, pid))\n    conn.commit()\n    r.delete(f"product:{pid}")               # delete, do not update\n\n# the stampede, reproduced: 400 requests, one expired hot key\n# cache aside with no lock: 400 database queries in 30ms\n# with a lock and a 5s stale window: 1 database query, 399 waited 6ms',
   "lang": "python"},
  {"name": "Atomic reads and writes: INCR, Lua and MULTI",
   "body": "One command is atomic, a sequence of them is not. GET then SET from two workers loses one of the writes, which is the classic lost update, and it is why a counter uses INCR or HINCRBY instead of read, add, write. When an operation needs more than one command and a decision between them, MULTI and EXEC queue commands and run them without interleaving, but the block cannot branch on a value it read inside itself, so a conditional update needs WATCH, which is optimistic and must be retried when the watched key changed, or a Lua script, which runs on the server in one round trip and can read, branch and write. Lua is the practical answer. EVAL sends the script body, EVALSHA sends its hash so you stop resending it, and the script must be short and deterministic because the whole server waits while it runs and because a script can be replayed on a replica. Never loop over a large collection inside a script, and never call a time or random function that changes the result.",
   "code": r'''-- cas.lua: compare and set in one round trip, no lost update
-- KEYS[1] the key, ARGV[1] expected value, ARGV[2] new value
local current = redis.call("GET", KEYS[1])
if current == ARGV[1] then
  redis.call("SET", KEYS[1], ARGV[2])
  return 1
end
return 0

EVAL "$(cat cas.lua)" 1 job:42:state queued running    -- 1
EVALSHA 8f1c2a9d 1 job:42:state queued running         -- 1, no body resent

-- the version that looks fine and loses a transition
GET job:42:state       -- queued
-- another worker runs these two lines right here
SET job:42:state running
-- one of the two transitions is gone, and nothing errored

-- MULTI cannot branch on what it reads, so it is a batch, not a transaction
MULTI
INCR counter:views
EXPIRE counter:views 3600
EXEC
-- 1) (integer) 88421
-- 2) (integer) 1

-- WATCH is the optimistic version: retry when someone else touched the key
WATCH stock:sku:99
val = GET stock:sku:99
MULTI
SET stock:sku:99 (val - 1)
EXEC        -- nil if another client changed it between WATCH and EXEC''',
   "lang": "bash"},
  {"name": "Locks and idempotency keys with SET NX",
   "body": "A lock is a key one client creates and the others fail to create. SET key token NX PX 30000 is the whole primitive: NX means only if it does not exist, PX gives it an expiry so a crashed holder does not block the key forever. Releasing has to be a compare and delete, read the value and delete only if it is still your token, and it must be one Lua script so the compare and the delete cannot interleave; deleting by key name alone lets a slow worker delete the next worker's lock. Be honest about what this is: a lock with an expiry, not a consensus protocol. If the work can outlive the TTL, two workers hold it at once, so either renew while working, and accept that a paused process cannot renew, or make the work idempotent and pass a fencing token that the resource checks before writing. For anything that spends money or writes a row, the unique index and the conditional update are the real guarantee, and the lock only stops you doing work you would have thrown away.",
   "code": r'''# acquire: atomic, and it expires on its own
SET lock:report:2026-12-28 8f2c1a NX PX 30000
# OK on the first caller, nil for everyone else

# release: compare the token, then delete, in one script
-- release.lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0

# the wrong release, and why it matters
DEL lock:report:2026-12-28
# worker A took 40s, its lock expired at 30s, worker B acquired it,
# then A finished and deleted B's lock. Two workers ran at once.

# an idempotency key is the same idea with a result attached
SET idem:charge:k1 "running" NX PX 86400000
# the winner does the charge, then stores the response
SET idem:charge:k1 '{"charge_id":"ch_8812","status":"captured"}' EX 86400''',
   "lang": "bash"},
  {"name": "Queues, Streams and the job you cannot lose",
   "body": "LPUSH plus BRPOP is the smallest queue in the world and it loses jobs. BRPOP removes the item, then the worker does the work, and if the worker dies in between, the item is gone and nothing recorded that it ever existed. In the list world the fix is a reliable queue: LMOVE takes the job off the queue and puts it on a processing list in one atomic step, and the worker removes it from that list only after the work is done, with a reaper that returns stale entries. Streams make this a feature instead of a convention: XADD appends, consumer groups track what was delivered and not acknowledged, XPENDING lists what is stuck, XAUTOCLAIM hands a stalled message to another consumer, and the stream keeps history you can replay from an id. Use Streams when a lost job is unacceptable, a list when the work is genuinely disposable such as cache warmup or log shipping, and pub/sub only when a message is worthless if nobody is listening, because pub/sub stores nothing at all.",
   "code": '# a list as a reliable queue: hand off atomically, remove only after success\nLPUSH queue:emails \'{"id":8812,"to":"a@b.com"}\'\nLMOVE queue:emails queue:emails:processing LEFT RIGHT\n# the worker sends the email here, and only then removes the job\nLREM queue:emails:processing 1 \'{"id":8812,"to":"a@b.com"}\'\n\n# the same job as a stream, with acknowledgements\nXADD jobs * type email id 8812\nXGROUP CREATE jobs workers $ MKSTREAM\nXREADGROUP GROUP workers w1 COUNT 10 BLOCK 5000 STREAMS jobs \'>\'\nXACK jobs workers 1766891000123-0\nXPENDING jobs workers - + 10          # delivered, never acknowledged\nXAUTOCLAIM jobs workers w2 60000 0-0  # another consumer takes it over\n\n# what a lost job looks like with plain BRPOP\nBRPOP queue:emails 5\n# (worker is killed here, the payload is gone, and the queue is empty)\nLLEN queue:emails        # 0, with one email never sent',
   "lang": "bash"},
  {"name": "Persistence, replicas and the writes you can lose",
   "body": "RDB writes a point in time snapshot, forked so the main thread keeps serving, on a schedule like 900 seconds or 1 change. AOF appends every write and replays it on start, with appendfsync everysec as the default, which means up to a second of writes can be lost in a crash, where always costs an fsync per write and drops you to hundreds of writes a second on a normal disk. Both can be on, and a restart loads the AOF because it is the more complete record. Replication is asynchronous by default: a replica acknowledges what it received, not what the primary committed, so a failover can lose the last writes, and a client reading a replica can see a value the primary has already changed. WAIT asks for N replicas to acknowledge a write, which narrows the window without closing it. Redis Cluster shards keys across masters by hash slot, 16,384 of them, and a multi key command only works when every key lands in the same slot, which is what hash tags are for. The decision this forces is the important one: if losing a second of writes is unacceptable, then the database is the record and Redis is the cache in front of it.",
   "code": r'''# redis.conf: the two persistence choices, and what each costs
appendonly yes
appendfsync everysec     # up to 1s of writes lost; about 1 fsync per second
# appendfsync always     # fsync per write, 200 to 800 writes/s on a normal disk
save 900 1               # RDB snapshot if one key changed in 900 seconds
save 300 10

INFO persistence | grep -E "rdb_last_bgsave_status|aof_last_write_status|aof_rewrite"
# rdb_last_bgsave_status:ok
# aof_last_write_status:ok
# aof_rewrite_in_progress:0

INFO replication
# role:master
# connected_slaves:2
# slave0:lag=1

WAIT 2 100    # ask 2 replicas to acknowledge, 100ms max, returns the count
# (integer) 2

# a failover that loses writes, in order
# 1. client writes SET balance:42 100 on the primary
# 2. primary acknowledges, the write is in its memory only
# 3. primary dies before the AOF buffer is fsynced
# 4. replica is promoted, balance:42 is still the old value''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The cache that took the database down at 09:00",
   "problem": "A product page caches 40,000 products with a 10 minute TTL. Every morning at 09:00 traffic triples, and this morning the database hit its connection limit and returned errors for four minutes. The cache was healthy: 94 percent hit rate, no evictions, no errors from Redis.",
   "steps": [
    {"text": "Confirm the shape before touching anything. A hit rate that is fine on average can hide a moment where every hot key expired at once, and that moment is in the misses, not the average.",
     "code": r'''redis-cli INFO stats | grep -E "keyspace_hits|keyspace_misses|expired_keys"
# keyspace_hits:91203344
# keyspace_misses:8812031
# expired_keys:40012          <- every key, at almost the same second

redis-cli --scan --pattern 'product:*' --count 500 | wc -l
# 40012, all written by one warmup job at 23:00, all with ex=600''',
     "lang": "bash"},
    {"text": "Read the database side at the same minute. The query count, not the cache, tells you whether this is a stampede.",
     "code": r'''# postgres, the same window
select date_trunc('minute', ts) as minute, count(*)
from pg_stat_statements join logs on true
where query like 'select id, name, price from products%'
group by 1 order by 1 desc limit 5;
# 09:00  38,412 queries
# 08:59     610 queries''',
     "lang": "sql"},
    {"text": "Reproduce it on purpose: expire one hot key and fire 400 requests at the same instant.",
     "code": r'''redis-cli DEL product:991
seq 400 | xargs -P 100 -I{} curl -s -o /dev/null localhost:8000/products/991
# before the fix: 400 database queries, p99 1.9s''',
     "lang": "bash"},
    {"text": "Fix it in three layers: jitter so keys stop expiring together, a single flight lock so one caller rebuilds, and a stale copy served while that happens.",
     "code": r'''import random, redis, time
r = redis.Redis(decode_responses=True)

def get_product(pid):
    key, stale = f"product:{pid}", f"product:{pid}:stale"
    hit = r.get(key)
    if hit:
        return json.loads(hit)
    if r.set(f"lock:{key}", "1", nx=True, px=5000):        # one rebuilder
        row = db.one("select id, name, price from products where id=%s", pid)
        ttl = 600 + random.randint(0, 120)                  # jitter
        r.set(key, json.dumps(row), ex=ttl)
        r.set(stale, json.dumps(row), ex=ttl + 3600)        # serve this on a miss
        r.delete(f"lock:{key}")
        return row
    old = r.get(stale)
    if old:
        return json.loads(old)                              # stale beats 500
    time.sleep(0.05)
    return get_product(pid)''',
     "lang": "python"},
    {"text": "Prove it with the same test, and add the metric that would have warned you.",
     "code": r'''redis-cli DEL product:991
seq 400 | xargs -P 100 -I{} curl -s -o /dev/null localhost:8000/products/991
# after: 1 database query, 399 served stale in 6ms, p99 12ms
# alert on: product cache misses per second > 200 for 30s
# alert on: database connections in use > 70 percent of max''',
     "lang": "bash"}],
   "final": "A stampede found in the expired_keys counter rather than the hit rate, fixed with jitter, one rebuilder and a stale fallback, and proved with the load that broke it."},
  {"title": "The counter that lost 4,000 likes",
   "problem": "A like button does GET, parse, add one, SET. Under normal load it is exact. After a launch, the analytics number is 4,000 lower than the count in the events table, and no request errored.",
   "steps": [
    {"text": "Write the race down as a test that fails, with real threads, because the single threaded version will never fail.",
     "code": r'''import threading, redis
r = redis.Redis(decode_responses=True)

def naive_like(post):
    n = int(r.get(f"likes:{post}") or 0)
    r.set(f"likes:{post}", n + 1)

r.set("likes:1", 0)
threads = [threading.Thread(target=naive_like, args=(1,)) for _ in range(500)]
[t.start() for t in threads]; [t.join() for t in threads]
print(r.get("likes:1"))   # 118, not 500''',
     "lang": "python"},
    {"text": "Replace the read, modify, write with the command that does it in one step.",
     "code": r'''r.incr("likes:1")          # 500 after the same test
r.hincrby("post:1", "likes", 1)''',
     "lang": "python"},
    {"text": "For the cases that need a decision, use a Lua script so the read and the write are one command.",
     "code": r'''-- like_once.lua: one like per user per post, and a count, atomically
-- KEYS[1] likes:<post>, KEYS[2] voters:<post>, ARGV[1] user id
if redis.call("SADD", KEYS[2], ARGV[1]) == 0 then
  return tonumber(redis.call("GET", KEYS[1]) or "0")   -- already liked
end
return redis.call("INCR", KEYS[1])

EVAL "$(cat like_once.lua)" 2 likes:1 voters:1 u:42
# 1, then 1 again for a repeat click, with no second increment''',
     "lang": "bash"},
    {"text": "Reconcile against the source of truth, and make that a scheduled job rather than a hope.",
     "code": r'''select count(*) from likes where post_id = 1;   -- 500
select count(distinct user_id) from likes where post_id = 1;  -- 500
# nightly: SET likes:1 <count from postgres>  when they differ by more than 0.1%''',
     "lang": "sql"},
    {"text": "Keep the test in the suite so the next refactor cannot bring the race back.",
     "code": r'''def test_counter_is_exact_under_concurrency():
    r.set("likes:9", 0)
    ts = [threading.Thread(target=lambda: r.incr("likes:9")) for _ in range(500)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert r.get("likes:9") == "500"''',
     "lang": "python"}],
   "final": "A lost update reproduced in a test, replaced by INCR and a Lua script where the decision needed one, and a nightly reconcile that would have caught it within a day."},
  {"title": "The lock that let two reports run at once",
   "problem": "A nightly report takes between 20 and 90 seconds depending on data volume. It is wrapped in SET NX PX 30000 so two cron pods cannot run it together. Twice last month it ran twice, and both runs wrote the same summary rows.",
   "steps": [
    {"text": "Read the lock, not the code. A 30 second TTL around work that takes up to 90 seconds is the bug, stated in the configuration.",
     "code": r'''SET lock:report:nightly 8f2c1a NX PX 30000    # 30 seconds
# the job runs 20 to 90 seconds
# at 30s the key expires while the first worker is still writing''',
     "lang": "bash"},
    {"text": "Confirm it from the evidence: two acquisitions in the same minute, one of them 30 seconds after the first.",
     "code": r'''# the application log, filtered to lock events
# 02:00:01 worker-1 acquired lock token=8f2c1a
# 02:00:31 worker-2 acquired lock token=c19b02   <- first lock expired
# 02:00:52 worker-1 finished, deleted key (worker-2's lock)
grep -c "acquired lock" /var/log/report.log   # 2''',
     "lang": "bash"},
    {"text": "Fix the release first, because deleting by key name lets a slow worker delete someone else's lock.",
     "code": r'''-- release.lua: only the owner deletes
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0''',
     "lang": "bash"},
    {"text": "Then remove the assumption that the TTL is longer than the work: renew while running, and make the write idempotent so a double run cannot duplicate rows.",
     "code": '# renewal thread: extend only while this worker still owns the token\n-- renew.lua\nif redis.call("GET", KEYS[1]) == ARGV[1] then\n  return redis.call("PEXPIRE", KEYS[1], 30000)\nend\nreturn 0\n\n# and the real guarantee, in the database\ninsert into report_runs (day, summary) values (\'2026-12-28\', \'daily summary body\')\non conflict (day) do update set summary = excluded.summary;\n-- a second run overwrites, it does not duplicate',
     "lang": "sql"},
    {"text": "Prove it by pausing the holder, which is the failure a TTL cannot prevent.",
     "code": r'''# kill -STOP the worker mid report, so it cannot renew
kill -STOP $(pgrep -f report-worker)
# the lock expires, worker-2 starts, and the database keeps one row per day
select day, count(*) from report_runs group by day having count(*) > 1;  -- 0 rows''',
     "lang": "bash"}],
   "final": "A TTL shorter than the work, found in a log line 30 seconds apart, fixed with a compare and delete, a renewal, and a unique key that makes a double run harmless."},
  {"title": "The queue that emptied itself during a deploy",
   "problem": "Emails are sent by four workers that BRPOP from a list. During a rolling deploy, 1,200 emails never arrived and there is no record of them: the queue is empty, the log shows no errors, and the send provider never saw them.",
   "steps": [
    {"text": "State the mechanism. BRPOP removes the job, so a worker killed between the pop and the send takes the job with it, and nothing is left to retry.",
     "code": r'''BRPOP queue:emails 5
# (worker gets SIGTERM here, before the provider call)
LLEN queue:emails      # 0
# no job record, no retry, no error: the job simply does not exist''',
     "lang": "bash"},
    {"text": "Move to an atomic handoff, so the job lives somewhere until it is done.",
     "code": "LMOVE queue:emails queue:emails:processing LEFT RIGHT\n# the worker sends here, then acknowledges\nLREM queue:emails:processing 1 '<payload>'\n\n# the reaper that returns jobs from dead workers\n# every minute: jobs older than 10 minutes go back to the head of the queue",
     "lang": "bash"},
    {"text": "Or use Streams, which track delivery and acknowledgement for you and keep the history.",
     "code": r'''XGROUP CREATE jobs workers $ MKSTREAM
XREADGROUP GROUP workers w1 COUNT 10 BLOCK 5000 STREAMS jobs '>'
XACK jobs workers 1766891000123-0
XPENDING jobs workers - + 10                 # what is stuck, and for how long
XAUTOCLAIM jobs workers w2 60000 0-0         # take it over after 60s idle''',
     "lang": "bash"},
    {"text": "Make the handler idempotent, because at least once delivery means duplicates are now normal rather than a bug.",
     "code": r'''def send_email(job):
    if not db.exec("insert into sent (job_id) values (%s) on conflict do nothing", job["id"]):
        return                      # already sent by someone else
    provider.send(job["to"], job["body"])''',
     "lang": "python"},
    {"text": "Test the kill, not the happy path: SIGKILL a worker mid batch and count.",
     "code": r'''seq 1 2000 | xargs -P 4 -I{} redis-cli XADD jobs '*' id {}
pkill -9 -f email-worker        # mid flight
redis-cli XPENDING jobs workers - + 1000 | wc -l    # the unacked ones
# restart the workers: every job is delivered exactly once at the provider
select count(*), count(distinct job_id) from sent;  # equal''',
     "lang": "bash"}],
   "final": "A queue whose loss window was one line of code, replaced by an atomic handoff and acknowledgements, with an idempotent handler so the retries are safe."},
 ],
 "mistakes": [
  {"title": "Running KEYS in production",
   "wrong": r'''redis-cli KEYS 'session:*' | wc -l        # in a cron, or a dashboard''',
   "right": r'''redis-cli --scan --pattern 'session:*' --count 1000 | wc -l
# and for a count you need often, keep a counter key instead of walking
redis-cli INCR stats:sessions:created''',
   "why": "KEYS walks the entire keyspace on the single command thread, so every other client waits for it. The cost grows with the database, which means it is instant in staging with 1,000 keys and a 947ms stall in production with 1.4 million. You find it in SLOWLOG, in INFO commandstats where usec_per_call is in the hundreds of thousands, and in a latency graph that spikes at the same second every night. SCAN is the replacement because it does bounded work per call and lets other commands run in between."},
  {"title": "No maxmemory and no TTL",
   "wrong": 'SET cache:product:991 \'{"name":"Kettle"}\'     # no EX, no ceiling on the instance',
   "right": 'CONFIG SET maxmemory 4gb\nCONFIG SET maxmemory-policy allkeys-lru\nSET cache:product:991 \'{"name":"Kettle"}\' EX 900',
   "why": "Without a policy Redis grows until the kernel or the container kills it, and a restart with no persistence gives you a cold cache plus every client hitting the database at once. Without a TTL a key that is never read again still occupies memory for the life of the instance. You find it as used_memory climbing in a straight line with no evicted_keys, then a restart, then a database spike. Set the ceiling, set the policy, put a TTL on every cache key, and alert when memory passes 80 percent of the limit."},
  {"title": "Read, modify, write for a counter",
   "wrong": r'''n = int(r.get("likes:1") or 0)
r.set("likes:1", n + 1)''',
   "right": r'''r.incr("likes:1")
r.hincrby("post:1", "likes", 1)''',
   "why": "Two clients read the same value, both add one, both write, and one increment disappears. It passes every single threaded test and only shows up under real concurrency, as a count lower than the events table with no errors anywhere. You find it by reconciling the counter against the source of truth, or by writing the 500 thread test that fails. INCR and HINCRBY are atomic because they are one command, and a Lua script covers the cases where you need a decision as well as an increment."},
  {"title": "One instance for cache and queue under an eviction policy",
   "wrong": r'''CONFIG SET maxmemory-policy allkeys-lru
LPUSH queue:emails '{"id":8812}'      # same instance as the product cache''',
   "right": r'''# cache instance: allkeys-lru, TTLs on every key
# queue instance: maxmemory-policy noeviction, and alerts on memory
# or one instance with volatile-lru, where only cache keys have TTLs''',
   "why": "Eviction picks the least recently used key across the whole keyspace, so a job that has been waiting twenty minutes is a perfect candidate to be dropped, and nothing records that it existed. You find it as evicted_keys rising on the instance that holds jobs, and as work that appears in the request log but never runs. Separate the instances, or at least make the queue keys the ones the policy cannot touch, and alert on evictions on any instance that is not purely a cache."},
  {"title": "Trusting a lock without a fencing token",
   "wrong": r'''SET lock:job NX PX 30000        # around work that can take two minutes''',
   "right": r'''# renew while working, and pass a monotonic token the resource checks
# update orders set status='paid', fence=41 where id=? and fence < 41''',
   "why": "The TTL expires mid work, a second worker acquires the lock, and both proceed, so the lock only ever reduced the chance of overlap rather than preventing it. A paused process cannot renew, which is why the fix is not a longer TTL. You find it as duplicate side effects with a clean lock log: two workers logging acquired within one TTL window. Assert on the effect, one row, one charge, one email, and let the database constraint be the thing that actually holds."},
 ],
 "interview": [
  {"q": "Why is Redis fast, and why does a single thread not make it slow?",
   "a": "Because everything is in memory and every command is a small amount of work on a data structure, so the network round trip and the command execution are measured in microseconds. A single thread removes locking, context switching and the cache invalidation that comes with shared mutable state, which is why the code is small and the latency is predictable. It does not slow down because the work per command is tiny and clients pipeline, so one thread handles hundreds of thousands of operations a second. It becomes slow the moment a command is not tiny, which is why O(N) commands and long Lua scripts are the real limit, not the thread count."},
  {"q": "What happens when Redis reaches maxmemory?",
   "a": "It depends on maxmemory-policy. noeviction rejects writes with an OOM error and keeps serving reads. allkeys-lru or allkeys-lfu evict any key to make room. volatile-lru, volatile-lfu and volatile-ttl only consider keys that have a TTL, and return an error when there is nothing evictable. allkeys-random evicts arbitrary keys, which is fine for uniform access and terrible for anything with a hot set. With no maxmemory at all, the process grows until the OS or the container limit kills it, which looks like a random restart rather than a memory error."},
  {"q": "Walk me through cache aside, and the failure modes.",
   "a": "Read the cache, on a miss read the database and write the value back with a TTL, and on a write update the database and delete the cache. The failures: a stampede when many callers miss the same key at once, fixed with TTL jitter and a single flight lock; penetration when callers ask for keys that do not exist, fixed with a short negative cache and validation; avalanche when many keys expire together, fixed with jitter. On the write side, updating the cache instead of deleting it lets two concurrent writers land in the wrong order, and a long TTL then keeps the wrong value."},
  {"q": "How do you stop a cache stampede?",
   "a": "Three layers, cheapest first. Jitter every TTL so keys do not expire in the same second. Take a short lock per key, SET NX PX a few seconds, so one caller rebuilds while the others wait briefly or read a stale copy. Keep a stale copy with a longer TTL and serve it when the lock is held, so a rebuild never becomes an outage. For known hot keys, refresh before expiry with a background job rather than waiting for a miss."},
  {"q": "How would you implement a distributed lock, and what are its limits?",
   "a": "SET key token NX PX ttl, where the token identifies this attempt. Release with a Lua script that compares the token and deletes only if it matches, so a worker whose lock expired cannot delete the next holder's lock. The limit is that the lock is advisory and time based: if the work outlives the TTL, two workers hold it, and a paused process cannot renew. So either keep the critical section shorter than the TTL, or make the work idempotent and pass a fencing token that the storage layer checks. For correctness, the unique constraint or conditional update is the guarantee and the lock is only an optimisation."},
  {"q": "INCR, MULTI/EXEC or Lua: when do you use each?",
   "a": "INCR and HINCRBY for a single counter or field, because one command is atomic. MULTI/EXEC when you want a batch of commands to run without interleaving and you do not need to branch on what you read, which makes it a batch rather than a transaction. WATCH plus MULTI when you need a conditional write and can retry on conflict. Lua when you need read, decide, write in one round trip, which is most rate limiters, compare and set operations, and 'like once' style rules. Keep the script short, because it blocks the server while it runs."},
  {"q": "Why does BRPOP lose jobs, and what do you use instead?",
   "a": "BRPOP removes the item from the list before your code runs, so a crash between the pop and the side effect leaves no trace of the job. The fix in lists is LMOVE to a processing list in the same atomic step, then LREM after success, plus a reaper that returns entries whose worker died. Streams do this natively: consumer groups track delivery, XACK marks completion, XPENDING shows what is stuck, and XAUTOCLAIM reassigns a stalled message. Either way the handler has to be idempotent, because at least once delivery means duplicates are normal."},
  {"q": "RDB or AOF, and what can you actually lose?",
   "a": "RDB is a snapshot every N seconds or M changes, so a crash loses everything since the last snapshot, which can be minutes. AOF logs every write and replays on start; with appendfsync everysec a crash loses up to about a second, and with always you lose nothing but pay an fsync per write. Running both is normal, and a restart loads the AOF because it is more complete. Neither changes the replication story: replicas are asynchronous, so a failover can also lose the last writes, and WAIT narrows that window without closing it."},
  {"q": "How would you model a rate limiter in Redis?",
   "a": "A fixed window is INCR on a key per key per window with EXPIRE on the first increment, which is two commands and slightly racy at the boundary. A sliding window keeps a sorted set of request timestamps, trims entries older than the window with ZREMRANGEBYSCORE, counts with ZCARD, and adds the new entry, all in one Lua script so the read and the write are atomic. A token bucket keeps a count and a last refill timestamp and refills lazily in the script. The script is what makes it correct under concurrency, and the key must include the window so expiry is natural."},
  {"q": "A Redis instance is slow. How do you find out why?",
   "a": "Start with SLOWLOG GET, which shows commands over a threshold with their duration. Then INFO commandstats for usec_per_call per command, which finds the command that is expensive rather than merely frequent, and INFO stats for evicted_keys, expired_keys and the hit rate. Check --latency and --latency-history for server side spikes, and --bigkeys on a replica to find the keys where an O(N) command is expensive. Then look outside Redis: network round trips from a client in another zone, a client doing one command per request instead of pipelining, or a fork from an RDB save on a large instance."},
 ],
 "practice": [
  {"task": "Reproduce a cache stampede on your own machine, measure the database queries per second, then fix it with TTL jitter, a single flight lock and a stale fallback.",
   "good": "A before and after number for database queries under the same 400 request burst, the lock key and its TTL in the code, and a note on what a caller sees while the rebuild runs. A good answer says what happens when the rebuilder crashes mid rebuild, which is why the stale copy and the lock TTL both matter."},
  {"task": "Write a rate limiter as a Lua script that allows exactly 10 requests per key per second, then prove it with 100 concurrent clients and a script that also runs the naive version.",
   "good": "Exactly 10 allowed on twenty consecutive runs, the naive version failing the same test, and the key design written down so expiry is natural. A good answer explains why the script is atomic when two commands are not, and what the limiter does at the second boundary."},
  {"task": "Kill a queue worker at the worst moment and prove no job is lost. Start with BRPOP, show the loss, then fix it with LMOVE or Streams and an idempotent handler.",
   "good": "A demonstration of the lost job with the payload gone, the same test passing after the change, and a count showing every job delivered exactly once at the receiving side. A good answer includes the reaper or XAUTOCLAIM interval and what happens to a job whose worker was paused rather than killed."},
 ],
 "next": [
  ("Redis documentation, the command reference", "https://redis.io/docs/latest/commands/"),
  ("Redis persistence, RDB and AOF explained", "https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/"),
  ("Diagnosing latency problems", "https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/"),
  ("Redis patterns, cache aside and locking", "https://redis.io/docs/latest/develop/use/patterns/"),
 ],
}
COMPANY = [{
 "title": "Sessions, limits and a queue on one Redis",
 "context": "A consumer app team of six runs a Node API on eight pods. Redis holds the session for each logged in user, the rate limit counter for each API key, the home feed cache, and the queue for push notifications. It is one managed instance with 6GB of memory, and for two years it was invisible: nobody had looked at it since the day it was provisioned. This is the layer a tutorial skips, the part where one instance quietly does four jobs with different correctness requirements, and the incident is not a bug in any of them.",
 "flow": [
  {"step": "Sessions: a hash per user, a TTL that matches the cookie, and a rule that nothing else evicts it",
   "code": r'''HSET sess:8f2c1a9d uid 42 role user
EXPIRE sess:8f2c1a9d 2592000        # 30 days, matching the cookie
# and the instance policy is volatile-lru, so a key with no TTL is never evicted
CONFIG GET maxmemory-policy
# 1) "maxmemory-policy"  2) "volatile-lru"'''},
  {"step": "Rate limits: one Lua script per key, so the count and the expiry cannot drift apart",
   "code": r'''-- limit.lua: KEYS[1] key, ARGV[1] limit, ARGV[2] window seconds
local n = redis.call("INCR", KEYS[1])
if n == 1 then redis.call("EXPIRE", KEYS[1], ARGV[2]) end
if n > tonumber(ARGV[1]) then return 0 end
return 1

EVAL "$(cat limit.lua)" 1 rl:key:abc 100 60
# 1 allowed, 0 rejected, and the TTL is set exactly once'''},
  {"step": "Feed cache: a sorted set per user with a capped size, so one heavy user cannot hold a million ids",
   "code": r'''ZADD feed:42 1766891000 post:991
ZREMRANGEBYRANK feed:42 0 -201      # keep the newest 200
EXPIRE feed:42 3600
ZCARD feed:42'''},
  {"step": "Queue: a stream on its own instance, because a push notification that is evicted is a notification nobody gets",
   "code": r'''# the queue instance has no eviction policy at all
CONFIG SET maxmemory-policy noeviction
XADD push * type android uid 42 title "Your order shipped"
XREADGROUP GROUP pushers p1 COUNT 50 BLOCK 5000 STREAMS push '>'
XACK push pushers 1766891000456-0'''},
  {"step": "Watch the four jobs separately, because one set of numbers for the instance hides which one is in trouble",
   "code": r'''INFO memory | grep used_memory_human          # 5.2G of 6G
INFO stats  | grep -E "evicted_keys|expired_keys"
# evicted_keys:90211        <- the cache, which is fine
DBSIZE
# (integer) 1402331
redis-cli --bigkeys          # run against the replica, never the primary'''},
  {"step": "Size the client, because eight pods with a 50 connection pool each is 400 connections to one server",
   "code": r'''# per pod: max 20 connections, and a timeout on every command
const client = createClient({ socket: { connectTimeout: 2000 },
  commandTimeout: 500 });
# 8 pods x 20 = 160, against maxclients 10000, with headroom for a rolling deploy'''},
 ],
 "failures": [
  {"what": "Every session logged out at once, at 03:00, with no deploy",
   "why": "The cache and the sessions shared one instance under allkeys-lru. A batch job warmed 800,000 product keys overnight, memory crossed maxmemory, and eviction chose the least recently used keys, which were the sessions of everyone who had gone to bed.",
   "fix": "volatile-lru on the shared instance and a TTL on every cache key, so only cache keys are eviction candidates, plus a separate instance for the queue with no eviction at all. The signal was evicted_keys climbing while memory sat at the limit, which nobody was watching."},
  {"what": "p99 latency went from 6ms to 300ms for two hours and no command looked slow",
   "why": "The pods had been scaled from four to twelve, so 600 connections were opening and closing against a server whose file descriptor limit and CPU were sized for 200. Connection churn cost more than the commands did, and the client retried on timeout, which added more connections.",
   "fix": "Cap the pool per pod so total connections stay under a number you chose, keep connections open rather than per request, and alert on connected_clients and rejected_connections rather than on latency alone."},
  {"what": "Push notifications stopped for forty minutes and the queue was empty when anyone looked",
   "why": "The queue lived on the cache instance. During a traffic spike the cache filled, eviction ran, and the pending push keys were valid candidates. There was no record of the dropped jobs because a list has no history and nothing acknowledged them.",
   "fix": "Move the queue to an instance with noeviction, switch from a list to a stream with a consumer group so unacknowledged messages are visible in XPENDING, and alert on queue depth falling to zero while the producer is still sending."}],
 "question": "You have one Redis instance doing four jobs. Which of them can you move, which can you merge, and which one would you refuse to put on a shared instance at all?",
},
 {
  "title": "A job platform on Redis Streams",
  "context": "A logistics company runs 40 background job types, from label generation to delivery webhooks, on a queue that started as LPUSH and BRPOP in one worker and grew to nine worker pools. The queue is Redis, because it was already there for sessions. There is no broker, no dead letter queue, and no dashboard: the queue depth is whatever someone types into redis-cli when a customer complains. This block is about the upgrade path, the failures it fixes, and the new ones it introduces.",
  "flow": [
   {"step": "One stream per job class, so a slow job type cannot starve a fast one, and a length cap that is a decision rather than an accident",
    "code": r'''XADD jobs:label * type label order 8812
 XADD jobs:webhook * type webhook delivery 5521
 XTRIM jobs:label MAXLEN ~ 100000      # approximate, so trimming is cheap
 # without a cap, a stuck consumer turns the stream into an OutOfMemoryError'''},
   {"step": "A consumer group per pool, with a stable consumer name per pod so a restart does not orphan its pending entries",
    "code": r'''XGROUP CREATE jobs:label labels $ MKSTREAM
 XREADGROUP GROUP labels worker-7f9d COUNT 20 BLOCK 5000 STREAMS jobs:label '>'
 # the consumer name must survive a restart, or XPENDING fills with dead consumers'''},
   {"step": "Acknowledge only after the side effect, and make the handler idempotent so a redelivery is harmless",
    "code": r'''-- handler, in order: do the work, then ack
 insert into labels (order_id) values (8812) on conflict do nothing;
 XACK jobs:label labels 1766891000123-0''',
    "lang": "sql"},
   {"step": "A reaper on its own schedule, which claims entries that have been idle too long and counts the attempts",
    "code": r'''XAUTOCLAIM jobs:label labels worker-reaper 300000 0-0 COUNT 100
 # 300000 ms idle, so a 4 minute job is not stolen mid flight
 HINCRBY job:8812 attempts 1        # and after 5, move it to jobs:dead'''},
   {"step": "Memory and durability decided per stream: noeviction on the queue instance, a replica, and an alert on the lag rather than on the depth",
    "code": r'''CONFIG SET maxmemory-policy noeviction
 XINFO GROUPS jobs:label
 # name labels  consumers 9  pending 412  last-delivered-id 1766891000999-0
 # lag is what tells you the queue is falling behind; depth only tells you it is big'''},
   {"step": "A dead letter stream and a small dashboard, because the failure that hurts is the one nobody counted",
    "code": r'''XADD jobs:dead * type label order 8812 reason "attempts>5"
 XLEN jobs:dead
 # alert: XLEN jobs:dead > 0 for 10 minutes, and lag > 5000 for 5 minutes'''},
  ],
  "failures": [
   {"what": "The pending entries list grew to 1.9 million and the queue slowed down without a single error",
    "why": "One handler threw before its XACK on a code path nobody tested, so every message it touched stayed pending forever. The stream kept delivering new messages, so throughput looked normal while XPENDING grew, and the consumer group's bookkeeping became the biggest object in the instance.",
    "fix": "Ack or explicitly move to the dead letter stream in a finally block, alert on the pending count and on the age of the oldest pending entry, and run XAUTOCLAIM on a schedule so a stuck entry is retried rather than forgotten."},
   {"what": "Nine thousand label jobs vanished in one night, with no error in any worker log",
    "why": "The stream was capped with XTRIM MAXLEN 10000 while a downstream printer was down for six hours. Producers kept adding, trimming kept removing the oldest entries, and the oldest entries were the unprocessed ones. The cap was chosen as a memory limit, not as a retention policy.",
    "fix": "Cap by bytes with a number derived from the worst acceptable backlog, alert when the stream is close to the cap, and never trim a stream whose entries have not been acknowledged. For jobs that must not be dropped, do not cap at all; scale the instance instead."},
   {"what": "A failover lost 40 seconds of jobs, and the producers had already returned 200 to their callers",
    "why": "The replica was asynchronous and the queue instance had AOF on with appendfsync everysec. The primary died with the AOF buffer unsynced, the replica was promoted, and the last writes were gone. The API had acknowledged the enqueue, so nothing retried.",
    "fix": "Treat the enqueue as a durable write: appendfsync always on the queue instance, WAIT for a replica acknowledgement before returning, or write the job row in Postgres first and let the stream be the delivery mechanism rather than the record."}],
  "question": "Your queue is a Redis stream with a length cap and an asynchronous replica. Which of those two settings can lose a job, and what would you change before the next peak?",
 },]

PROJECTS = [
 {"title": "A cache with a hit rate you can prove",
 "brief": "Put Redis in front of a real query on a real dataset, then measure it. Hit rate, p50 and p99 with and without the cache, database queries per second, and a stampede test that shows what happens when a hot key expires under load.",
 "time": "A weekend",
 "stack": "Redis 7, Postgres or SQLite, Python or Node, a load generator you write yourself",
 "steps": [
  {"text": "Seed 200,000 rows and pick one query that is slow enough to matter, with an EXPLAIN plan you can quote.",
   "code": r'''EXPLAIN ANALYZE select id, name, price from products
where category = 'shoes' order by price desc limit 20;
# Seq Scan on products  (cost=0.00..6120.00 rows=200000) (actual time=41.2ms)''',
   "lang": "sql"},
  {"text": "Wrap it in cache aside with a TTL and jitter, and log every hit, miss and rebuild as a counter.",
   "code": r'''def get_page(category, page):
    key = f"cat:{category}:p{page}"
    v = r.get(key)
    if v:
        r.incr("cache:hit"); return json.loads(v)
    r.incr("cache:miss")
    rows = db.all(SQL, category, page * 20)
    r.set(key, json.dumps(rows), ex=600 + random.randint(0, 120))
    return rows''',
   "lang": "python"},
  {"text": "Measure with and without the cache under the same load, and write the numbers into the README.",
   "code": r'''hey -n 20000 -c 50 'http://localhost:8000/products?cat=shoes'
# without cache: 240 req/s, p50 180ms, p99 640ms
# with cache:    3900 req/s, p50 4ms, p99 22ms
redis-cli INFO stats | grep -E "keyspace_hits|keyspace_misses"
# 94.1 percent hit rate''',
   "lang": "bash"},
  {"text": "Break it on purpose: expire the hottest key and fire 500 requests at once, then fix it with a lock and a stale copy.",
   "code": r'''redis-cli DEL cat:shoes:p0
seq 500 | xargs -P 100 -I{} curl -s -o /dev/null 'localhost:8000/products?cat=shoes'
# before the fix: 500 database queries, p99 2.1s
# after: 1 query, 499 served stale, p99 30ms''',
   "lang": "bash"}],
 "done": ["A hit rate, a p50 and a p99 with and without the cache, in the README",
          "A stampede test that fails without the lock and passes with it",
          "A TTL with jitter on every cache key, visible in redis-cli TTL",
          "A note on what happens when Redis itself is down, and what the API returns"],
 "learn": "A cache is a measured thing, not a SET call. The two numbers that matter are hit rate and what happens on a miss, and you cannot argue for either in an interview without having watched them."},
 {"title": "A rate limiter proved under concurrency",
 "brief": "A sliding window limiter as one Lua script, shared by 100 concurrent clients, with the naive version kept in the repo to show the test can fail. Then run it against a real endpoint and watch the 429s arrive on schedule.",
 "time": "A weekend",
 "stack": "Redis 7, Python or Node, a small HTTP server, a load generator",
 "steps": [
  {"text": "Write the naive version first: GET, compare, SET. It is wrong and you will show it.",
   "code": r'''def naive_allow(key, limit=10, window=1):
    n = int(r.get(key) or 0)
    if n >= limit: return False
    r.set(key, n + 1, ex=window)
    return True''',
   "lang": "python"},
  {"text": "Write the sliding window as a script over a sorted set, so the trim, the count and the add are one command.",
   "code": r'''-- slide.lua: KEYS[1] key, ARGV[1] now_ms, ARGV[2] window_ms, ARGV[3] limit
local now = tonumber(ARGV[1])
local win = tonumber(ARGV[2])
redis.call("ZREMRANGEBYSCORE", KEYS[1], 0, now - win)
if redis.call("ZCARD", KEYS[1]) >= tonumber(ARGV[3]) then return 0 end
redis.call("ZADD", KEYS[1], now, ARGV[1] .. ":" .. math.random())
redis.call("PEXPIRE", KEYS[1], win)
return 1''',
   "lang": "lua"},
  {"text": "Prove the bound with 100 threads started by a latch, twenty runs, and assert exactly ten allowed each time.",
   "code": r'''for run in range(20):
    r.delete("rl:test")
    allowed = run_concurrent(lambda: allow("rl:test"), n=100)
    assert allowed == 10, (run, allowed)''',
   "lang": "python"},
  {"text": "Run the same test against the naive version and keep both files, because a test that has never failed proves nothing.",
   "code": r'''python test_naive.py    # allowed 13 to 41, fails
python test_sliding.py  # allowed 10, passes 20/20''',
   "lang": "bash"}],
 "done": ["Exactly the configured number allowed, twenty runs in a row, under 100 concurrent clients",
          "The naive version failing the identical test in the same repo",
          "A 429 response with Retry-After, verified with curl",
          "A written answer to what happens when the window boundary is crossed"],
 "learn": "That atomicity is a property of the command, not of your code, and that a Lua script is the smallest thing that can read, decide and write without a race."},
 {"title": "A job queue that survives kill -9",
 "brief": "A stream based worker that sends emails through a fake provider, killed mid flight repeatedly, with a count at the end that proves every job was delivered exactly once and none twice.",
 "time": "Two weekends",
 "stack": "Redis Streams, Python or Node, a fake provider that can fail, docker for a real Redis",
 "steps": [
  {"text": "Start with the broken version and measure the loss, because the number is the argument.",
   "code": r'''# BRPOP: pop, then send, then crash
while True:
    _, payload = r.brpop("queue:emails")
    send(payload)          # SIGKILL here and the job is gone
# 2,000 jobs, kill at random: 63 never sent, 0 recorded as failed''',
   "lang": "python"},
  {"text": "Move to a stream with a consumer group, acknowledge only after the send, and let a second consumer claim stalled work.",
   "code": r'''r.xgroup_create("jobs", "workers", id="0", mkstream=True)
while True:
    msgs = r.xreadgroup("workers", consumer, {"jobs": ">"}, count=10, block=5000)
    for _id, fields in msgs[0][1]:
        send(fields); r.xack("jobs", "workers", _id)
# a reaper in another loop:
# r.xautoclaim("jobs", "workers", consumer, min_idle_time=60000, start_id="0-0")''',
   "lang": "python"},
  {"text": "Make the handler idempotent with a unique key, so at least once delivery cannot become two emails.",
   "code": r'''insert into sent (job_id) values (%s) on conflict (job_id) do nothing returning job_id
-- no row returned means someone already sent it: skip the provider call''',
   "lang": "sql"},
  {"text": "Kill it ten times in a row and reconcile at the end.",
   "code": r'''for i in $(seq 10); do
  seq 1 200 | xargs -I{} redis-cli XADD jobs '*' id {}
  timeout 3 python worker.py; pkill -9 -f worker.py
done
redis-cli XPENDING jobs workers - + 1000 | wc -l   # what is still stuck
psql -c "select count(*), count(distinct job_id) from sent;"  # equal''',
   "lang": "bash"}],
 "done": ["Zero lost jobs after ten kills, with the count to prove it",
          "No duplicate sends, because of the unique key rather than a hope",
          "XPENDING showing exactly the in flight messages, and XAUTOCLAIM recovering them",
          "A README line on the delivery guarantee: at least once, deduplicated downstream"],
 "learn": "Every queue is at least once, so the only real question is what your handler does on the second delivery. That sentence is most of what a senior interview about queues is testing."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "system design",
 "practical", "debugging", "system design", "system design", "debugging",
]

DIAGRAMS = {"concept": {
 "One thread, one hash table: how commands run": {
  "svg": chain([
   {"t": "Client connection", "s": "one socket per client, commands as arrays of bulk strings", "f": "fails here: a client that sends one command per round trip pays the network cost on every call"},
   {"t": "Input queue", "s": "parsed commands wait their turn in arrival order", "f": "fails here: one client pipelining 100,000 commands delays everyone behind it"},
   {"t": "The command thread", "s": "executes one command at a time, so each one is atomic", "f": "fails here: an O(N) command such as KEYS holds the thread for its whole duration"},
   {"t": "The keyspace", "s": "a hash table from key to a typed value with its own encoding", "f": "fails here: one huge hash or list makes every command on that key expensive"},
   {"t": "Reply buffer", "s": "results are written back, in order, per connection", "f": "fails here: a slow reader with a big reply grows the output buffer until the client is dropped"},
   {"t": "Expiry and eviction", "s": "background cycles sample keys with TTLs, and evict when memory is full", "f": "fails here: a key that is never touched and has no TTL is never freed"},
  ]),
  "caption": "One command at a time, and the six places where a command that is fine at 1,000 keys stops being fine at a million.",
  "steps": steps(
   ("Client connection", "holds the socket, the protocol state and the client's buffers, one per connection", "a command as an array of bulk strings, RESP encoded", "a client that opens a connection per request and closes it pays a TCP handshake and an auth round trip on every call, which at 3,000 requests a second is most of the latency"),
   ("Input queue", "buffers commands in the order they arrived, so replies stay ordered", "the next command, plus the client id that sent it", "a client that pipelines a million commands without reading replies fills the queue and the output buffer, and the server drops the connection rather than growing forever"),
   ("The command thread", "runs one command to completion, which is the source of both atomicity and head of line blocking", "a modified keyspace and a reply", "KEYS, FLUSHALL, SMEMBERS on a large set, or a Lua script with a loop, blocks every client for as long as it runs, and there is no statement timeout to stop it"),
   ("The keyspace", "maps each key to a value object, with an encoding chosen to save memory", "a value in the encoding that fits it, listpack, intset, skiplist or hash table", "one hash with two million fields becomes a real hash table and every HGET on it costs more than it did at a thousand fields, which is what --bigkeys exists to find"),
   ("Reply buffer", "collects the reply for the client and hands it to the socket", "bytes on the wire, in order", "a client that asks for 500,000 members and reads slowly makes the server hold the reply in memory, and the fix is smaller replies, not a bigger buffer"),
   ("Expiry and eviction", "samples keys with TTLs and removes them, and evicts according to maxmemory-policy when memory is full", "freed memory, and a counter in INFO", "a key with no TTL and no eviction policy lives forever, and the instance grows until the kernel kills it, which reads as a random restart rather than a memory error"),
  ),
 },
 "Cache aside, and the three ways a cache fails": {
  "svg": chain([
   {"t": "Request", "s": "a read for one key, on the hot path of every page", "f": "fails here: the key is missing because nothing ever wrote it"},
   {"t": "Cache lookup", "s": "GET returns the value, or nil on a miss", "f": "fails here: a 60 percent hit rate looks healthy and still sends 40 percent of traffic to the database"},
   {"t": "Single flight lock", "s": "one caller wins SET NX and rebuilds, the rest wait or read stale", "f": "fails here: no lock, so 400 concurrent misses become 400 queries"},
   {"t": "Database read", "s": "the query the cache exists to protect", "f": "fails here: the rebuild is slow, so the lock expires and a second builder starts"},
   {"t": "Write back with a TTL", "s": "the value goes in with an expiry and jitter", "f": "fails here: no jitter, so every key written together expires together"},
   {"t": "Write path", "s": "an update writes the database and deletes the cache", "f": "fails here: the cache is updated instead of deleted, and two writers land out of order"},
  ]),
  "caption": "The read path that protects a database, and the six points where it stops protecting anything.",
  "steps": steps(
   ("Request", "asks for one entity by id on the hot path, so every millisecond here multiplies by traffic", "the key, derived from the entity id and a version", "the key includes a field that changes, such as a timestamp, so the hit rate collapses and nobody notices because every request still succeeds"),
   ("Cache lookup", "returns the stored bytes or nil, in well under a millisecond", "a hit with the serialised value, or a miss", "a hit rate of 60 percent on the hottest keys is a database at 40 percent of full traffic, and the average hides which keys are missing"),
   ("Single flight lock", "lets one caller rebuild and makes the others wait briefly or take the stale copy", "a lock key with a token and a short TTL", "without it, a deploy or an expiry sends every concurrent request to the database at the same instant, which is the stampede that takes the primary down"),
   ("Database read", "produces the value the cache will hold, at the cost the cache exists to avoid", "rows, then a serialised value", "the rebuild takes longer than the lock TTL, so a second builder starts while the first is still working, and the slower one wins the write"),
   ("Write back with a TTL", "stores the value with an expiry so a stale entry cannot live forever", "a key with a TTL, ideally with jitter", "a fixed TTL written by a warmup job means all 40,000 keys expire in the same second, which is the avalanche, and jitter is the whole fix"),
   ("Write path", "keeps the cache consistent with the database by invalidating rather than updating", "a deleted key, and the next read rebuilds it", "updating the cache instead of deleting it lets two concurrent writers store the older value last, and the TTL then keeps it wrong for as long as the TTL is long"),
  ),
 },
}}

VIDEOS = {
 "One thread, one hash table: how commands run": {
  "id": "5TRFpFBccQM", "title": "System Design: Why is single-threaded Redis so fast?",
  "channel": "ByteByteGo", "length": "3:38", "views": "367,062",
  "why": "Three and a half minutes that answer the question this page opens with, in-memory storage, one thread, and cheap data structures, drawn rather than asserted. Short enough to watch before an interview and specific enough to repeat the argument afterwards.",
 },
 "The five structures you actually use": {
  "id": "jgpVdJB2sKQ", "title": "Redis Crash Course",
  "channel": "Web Dev Simplified", "length": "27:30", "views": "888,394",
  "why": "Works through strings, lists, sets, hashes and sorted sets with a client open on screen, which is the fastest way to see what each structure is for. The client code is Node, and the commands are the same in every language.",
 },
 "TTLs, memory limits and eviction": {
  "id": "W8IEzoxRMz4", "title": "What Happens When Redis Runs Out of Memory",
  "channel": "Redis", "length": "14:02", "views": "22,479",
  "why": "The Redis team's own talk on the failure this concept is about: what the server does at the limit, how eviction picks a victim, and what it looks like from the application. It is a conference recording, so the slides carry it, and it is the only one here from the people who wrote the eviction code.",
 },
 "Cache aside, and the three ways a cache fails": {
  "id": "wh98s0XhMmQ", "title": "Caching Pitfalls Every Developer Should Know",
  "channel": "ByteByteGo", "length": "6:40", "views": "182,229",
  "why": "Names the failures this concept spends its length on, stampede, penetration and avalanche, and shows the mitigation for each. Six minutes, so it is a map rather than a tutorial, which is the right shape before you write the code yourself.",
 },
 "Atomic reads and writes: INCR, Lua and MULTI": {
  "id": "xACWjRZzjiU", "title": "Redis Lua Scripting Explained: EVAL, KEYS, ARGV & EVALSHA",
  "channel": "Yatharth Verma", "length": "20:05", "views": "1,742",
  "why": "Covers EVAL, KEYS, ARGV and EVALSHA in the order you meet them, and says out loud that a script runs atomically on the single thread, which is the whole reason to use one. A small channel with under two thousand views, and still the only video that walks the client side of EVALSHA properly.",
 },
 "Locks and idempotency keys with SET NX": {
  "id": "v7x75aN9liM", "title": "Distributed Locks | System design basics",
  "channel": "Tech Dummies - Narendra Lakshmana Gowda", "length": "28:50", "views": "147,503",
  "why": "Explains the lock as a key with an expiry and then spends most of its length on the part most videos skip, what happens when the holder pauses and the TTL runs out. Long and whiteboard paced, and the failure analysis is why it is here.",
 },
 "Queues, Streams and the job you cannot lose": {
  "id": "rBlnHJZKD_M", "title": "Understanding Redis Streams",
  "channel": "Coding with Raphael De Lio", "length": "15:58", "views": "21,597",
  "why": "Builds a stream by hand and shows where a consumer group and an acknowledgement change the failure story, which is exactly the gap between a list and a stream. It uses a client library rather than raw redis-cli, so keep the command reference open beside it.",
 },
 "Persistence, replicas and the writes you can lose": {
  "id": "5SnkVoatBpA", "title": "Implementing AOF Persistence | Redis Internals",
  "channel": "Arpit Bhayani", "length": "21:04", "views": "4,498",
  "why": "Builds the append-only file from scratch, which is the only way appendfsync everysec stops being a line in a config file and becomes a number of writes you can lose. A build-along with modest views, and worth the twenty minutes if persistence is the part you keep guessing at.",
 },
}

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "Pipelining: one round trip instead of a thousand",
  "body": "Every command is a round trip. On a link with 0.9ms of latency, a thousand GETs cost 900ms of waiting in which the server does almost no work, and the application's latency graph blames Redis for a network cost it can avoid. A pipeline sends a batch of commands without waiting for each reply and then reads them in order, so the same thousand commands cost one round trip. It is not atomic: commands from other clients can run between yours, which is fine for a batch of independent reads and wrong for a read-modify-write. When the group needs to be atomic use MULTI/EXEC, and when the group needs a decision use a Lua script, which runs as one command.",
  "code": '# one thousand commands, one round trip each\nfor i in $(seq 1 1000); do redis-cli SET key:$i $i > /dev/null; done\n# about a second, because every iteration pays a connection and a round trip\n\n# the same work, sent as a stream and answered at the end\nfor i in $(seq 1 1000); do echo "SET key:$i $i"; done > /tmp/cmds.txt\nredis-cli --pipe < /tmp/cmds.txt\n# All data transferred, every reply read\n# errors: 0, replies: 1000\n\n# from an application the shape is the same: queue the commands, then read every reply\n# python: pipe = r.pipeline(transaction=False)\n#         pipe.get("a"); pipe.get("b"); pipe.incr("c"); a, b, c = pipe.execute()',
  "lang": "bash"},
 {"name": "Pub/Sub is not a queue",
  "body": "PUBLISH delivers a message to whoever is subscribed at that moment and then forgets it. There is no persistence, no acknowledgement and no replay, so a subscriber that reconnects has missed everything in between, and a slow subscriber loses messages rather than falling behind. That is exactly right for cache invalidation, a live dashboard, or fan-out to a few connected servers, and exactly wrong for a job you cannot lose. Streams are the queue: XADD appends to a log that stays, a consumer group tracks a position per consumer, XACK marks a message done, and a consumer that dies leaves its messages in the pending list for another worker to claim. The interview question is not which one is better, it is whether you knew which one you were using.",
  "code": r'''# fan-out to whoever is listening right now
SUBSCRIBE cache:invalidate
# in another client
PUBLISH cache:invalidate 'product:991'
# a subscriber that reconnects has missed it: nothing was stored

# a stream keeps the message and tracks who has read it
XADD jobs * type email id 8812
XGROUP CREATE jobs workers $ MKSTREAM
XREADGROUP GROUP workers w1 COUNT 10 BLOCK 5000 STREAMS jobs '>'
# after the work succeeds
XACK jobs workers 1766891000000-0
# a worker that dies leaves its message pending, and another can claim it
XPENDING jobs workers
XCLAIM jobs workers w2 60000 1766891000000-0''',
  "lang": "bash"},
 {"name": "Cluster: 16,384 slots and the keys that must stay together",
  "body": "One instance holds one keyspace in one machine's memory. Redis Cluster splits that keyspace into 16,384 hash slots, each key belongs to the slot CRC16(key) mod 16384, and each master owns a range of slots, so a key's home node is a pure function of its name. A client that asks the wrong node gets a MOVED redirect, which is why you want a cluster-aware client rather than one that treats it as a single host. A command that touches several keys only works when all of them are in one slot, which is what a hash tag is for: {user:42}:profile and {user:42}:sessions hash on user:42 and land together. Transactions and Lua cannot span slots, and resharding moves slots between nodes, so keys that must change together need that tag from the first day.",
  "code": r'''CLUSTER INFO | head -4
# cluster_state:ok
# cluster_slots_assigned:16384
# cluster_known_nodes:6

CLUSTER KEYSLOT user:42              # 12793
CLUSTER KEYSLOT '{user:42}:profile'  # same slot, because of the hash tag
CLUSTER KEYSLOT '{user:42}:sessions' # and the same slot again

# without the tag these are in different slots and the command fails
MGET user:42:profile user:42:sessions
# CROSSSLOT Keys in request don't hash to the same slot

MGET '{user:42}:profile' '{user:42}:sessions'
# works: one node owns both keys''',
  "lang": "bash"},
 {"name": "Hot keys: the shard that melts while the others idle",
  "body": "Keys are not evenly popular. One celebrity's profile, one flash-sale counter or one global config key can take most of the traffic, and because a cluster routes by key, adding shards does not help at all: the same key still lands on the same node. The fixes are local to the key. Cache the value inside the process for a second or two so most reads never reach Redis. Split a counter into N keys and sum them on read, which spreads the writes. Replicate a read-heavy value into every application instance instead of asking Redis for it. Find it before you guess: --hotkeys reports the keys sampled under an LFU policy, and command stats show the command that dominates, while an average latency across the cluster hides the one saturated shard.",
  "code": r'''# requires maxmemory-policy allkeys-lfu or volatile-lfu
redis-cli --hotkeys
# 1) "views:post:991"
#     freq: 41203

redis-cli INFO commandstats | sort -t= -k2 -r | head -4
# cmdstat_get:calls=18420331,usec=41219433,usec_per_call=2.24

# a counter split into shards, summed by the reader
for i in $(seq 0 15); do redis-cli INCR "views:{post:991}:$i" > /dev/null; done
redis-cli MGET "views:{post:991}:0" "views:{post:991}:1" "views:{post:991}:2"''',
  "lang": "bash"},
]

MORE2 = [
 {"name": "Key design: names, cardinality and TTL discipline",
  "body": "The keyspace is the schema, and the name is the only documentation it has. A key like app:prod:user:42 makes the owner and the environment obvious, gives you a prefix to scan by job type, and stops a staging client from writing into production. Cardinality is the cost: one hash per user is one key with one expiry, while one key per field is fifty keys with fifty expiries that drift apart and fifty round trips. Every key that is not permanent needs a TTL set at write time, not by a cleanup job that runs later. And decide which prefixes may be evicted: a cache prefix under an eviction policy is normal, a queue or a lock under the same policy is data loss waiting for a busy afternoon.",
  "code": r'''# a hash per entity: one key, one TTL, field-level updates
HSET app:prod:user:42 name "Asha" plan pro credits 12
EXPIRE app:prod:user:42 86400

# not this: separate keys that expire at different times and drift apart
SET app:prod:user:42:name "Asha"
SET app:prod:user:42:plan pro

# find the keys of one job type without KEYS
redis-cli --scan --pattern 'app:prod:cache:*' --count 1000 | head

# the rule that keeps a queue alive: only cache keys may be evicted
CONFIG SET maxmemory-policy volatile-lru
# and every key that must survive carries no TTL at all''',
  "lang": "bash"},
 {"name": "The client is part of the system: pools, timeouts, retries",
  "body": "A Redis client holds a connection pool, and every command borrows a connection. If the pool is smaller than your concurrency, requests queue inside your application and the latency graph blames Redis for a wait that happened before any command was sent. Set a connect timeout and a command timeout, so a stalled instance fails a request quickly instead of holding a worker until a deploy. Decide about retries per command rather than globally, because a retried INCR increments twice while a retried GET is harmless. Reconnect with backoff instead of a tight loop that turns a blip into a storm. And give Redis a failure mode that suits its job: for a cache, treating an error as a miss is usually better than returning a 500 to a user who could have been served by the database.",
  "code": r'''import json, sqlite3, redis

conn = sqlite3.connect("shop.db")

def load_product(pid):
    row = conn.execute("select id, name from products where id = ?", (pid,)).fetchone()
    return None if row is None else {"id": row[0], "name": row[1]}

pool = redis.ConnectionPool(
    host="cache.internal", port=6379, db=0,
    max_connections=50,          # sized to workers, not to traffic
    socket_connect_timeout=0.2,
    socket_timeout=0.5,          # a slow command fails instead of hanging
    decode_responses=True,
)
r = redis.Redis(connection_pool=pool)

def cached_product(pid):
    try:
        raw = r.get(f"product:{pid}")
    except redis.RedisError:
        return load_product(pid)             # a cache that is down is a miss
    if raw is None:
        value = load_product(pid)
        r.set(f"product:{pid}", json.dumps(value), ex=600)
        return value
    return json.loads(raw)''',
  "lang": "python"},
 {"name": "Redis or memcached: what you are actually choosing",
  "body": "Memcached is a plain key-value cache: strings only, no persistence, no replication, no scripting, multi-threaded, and it does that one job well. Redis is a data structure server: strings, hashes, lists, sets, sorted sets and streams, with scripts, persistence, replication, cluster and pub/sub, running one thread per shard. Choose memcached when you need a simple blob cache that scales out horizontally and nothing else. Choose Redis when you need a counter, a lock, a queue, a leaderboard, a session store or a rate limiter, or when one dependency is worth more than the last few percent of throughput. The trap in the interview is claiming Redis is always faster: for a pure multiget of small blobs a multi-threaded memcached can match a single-threaded shard, and the honest reason to pick Redis is the structures and the operational surface, not raw speed.",
  "code": r'''# the same cache value, two servers
# memcached: set and get on strings, and nothing else
printf 'set product:991 0 600 27\r\n{"id":991,"name":"Kettle"}\r\nget product:991\r\n' | nc cache 11211

# redis: the same value, plus a counter, a lock and a queue in one place
redis-cli SET product:991 '{"id":991,"name":"Kettle"}' EX 600
redis-cli INCR product:991:views
redis-cli SET lock:report worker-1 NX PX 30000
redis-cli LPUSH queue:emails '{"id":8812}' ''',
  "lang": "bash"},
]

PAGE["concepts"].extend(MORE + MORE2)

PAGE["mistakes"].extend([
 {"title": "Pipelining a read-modify-write",
  "wrong": "pipe = r.pipeline(transaction=False)\nvalue = pipe.get(\"counter\").execute()[0]   # read\npipe.set(\"counter\", int(value) + 1).execute()   # another client can land between",
  "right": "r.incr(\"counter\")                     # one atomic command\n# or a script when the decision is more than an increment\nr.eval(\"local v = tonumber(redis.call('GET', KEYS[1]) or '0')\nif v < tonumber(ARGV[1]) then return redis.call('INCR', KEYS[1]) end\nreturn v\", 1, \"counter\", \"10\")",
  "why": "A pipeline batches commands to save round trips; it does not make them atomic, so other clients' commands run between your GET and your SET and an update is lost. Use the single atomic command when one exists, MULTI/EXEC when the group is a fixed sequence, and a Lua script when the next command depends on a value you just read."},
 {"title": "Assuming a multi-key command works in a cluster",
  "wrong": "MGET user:42:profile user:42:sessions\n# CROSSSLOT Keys in request don't hash to the same slot",
  "right": "MGET '{user:42}:profile' '{user:42}:sessions'\n# the hash tag puts both keys in one slot",
  "why": "A cluster routes by the key's hash slot, so a command that touches several keys only runs on one node if they all hash to the same slot. Two keys that look related by name are in different slots unless a hash tag says otherwise. Design the tag in from the start, because adding it later means migrating keys, and a transaction or script can never span slots."},
 {"title": "Using pub/sub for work that must happen",
  "wrong": "SUBSCRIBE jobs\n# publisher\nPUBLISH jobs '{\"type\":\"email\",\"id\":8812}'",
  "right": "XADD jobs * type email id 8812\nXGROUP CREATE jobs workers $ MKSTREAM\n# a worker reads, does the work, then acknowledges",
  "why": "Pub/sub has no storage and no acknowledgement: a worker that is restarting, or simply slow, never sees the message and nobody knows it was lost. Use pub/sub when losing a message is fine, cache invalidation or a live ticker, and Streams when the work must survive a deploy, a crash or a backlog."},
])

PAGE["interview"].extend([
 {"q": "Why is pipelining faster, and what does it not give you?",
  "a": "It removes the round-trip wait per command: the client writes a batch and reads the replies in order, so a thousand commands cost one network delay instead of a thousand. It does not make the batch atomic, so other clients can interleave; for atomicity use MULTI/EXEC or a Lua script."},
 {"q": "Pub/Sub or Streams for a job queue?",
  "a": "Streams. Pub/sub delivers only to current subscribers and stores nothing, so a restarting worker silently misses work. A stream persists the entries, a consumer group tracks each consumer's position, XACK marks completion, and the pending list lets another worker claim a message from a dead consumer."},
 {"q": "How does a Redis cluster decide which node holds a key?",
  "a": "CRC16 of the key modulo 16384 gives the hash slot, and each master owns a range of slots. A client asking the wrong node gets a MOVED redirect. Multi-key commands and transactions only work when every key is in one slot, which is what a hash tag like {user:42} enforces."},
 {"q": "One key is taking most of the traffic. What do you do?",
  "a": "Find it with --hotkeys or command stats rather than guessing, then spread it: cache the value in the process for a short time, split a counter into N sharded keys and sum on read, or push a read-heavy value to every application instance. Adding cluster nodes does not help, because the key still routes to one node."},
 {"q": "What should happen to a cache read when Redis is down?",
  "a": "For a cache, treat the error as a miss and serve from the source of truth, with a timeout short enough that the fallback is not slower than the outage. That is only safe if the database can take the load, so the fallback needs its own protection, a circuit breaker or a rate limit. For a lock or a queue, failing closed is the correct choice instead, because a wrong answer is worse than no answer."},
 {"q": "Redis or memcached?",
  "a": "Memcached for a simple string cache that scales out across cores and needs nothing else. Redis when you need structures, a counter, a lock, a queue, a leaderboard or a session store, or persistence and replication. Pick Redis for the data structures and the operational surface, not for a claim that it is always faster."},
])
