# -*- coding: utf-8 -*-
"""Deep page: Scalability."""

from diagrams import chain, steps

PAGE = {
 "title": "Scalability",
 "standfirst": "Scaling is not adding servers, it is removing the thing that stops you from adding servers. Every system has one constraint at a time, and fixing it moves the constraint somewhere else: to the database, to the cache, to the network, or to the one table everybody writes to. This page is about finding that constraint and knowing what the next one will be.",
 "what": {
  "plain": "Scalability is how a system behaves when load grows. A system that scales serves twice the traffic at roughly twice the capacity for less than twice the cost, and it does that because the work is split across independent units. A system that does not scale hits a shared resource: one database, one lock, one file, one counter, one node that everyone talks to. The useful mental model is a chain of constraints, where you fix the current one and the next one becomes visible.",
  "picture": "An API runs on four instances and handles 900 requests a second. Traffic doubles, so the team adds four more instances, and throughput goes to 950. The instances were never the constraint: each request ran six queries against a database that was already at 90 percent CPU, so doubling the callers mostly added contention. The fix was a read replica for the product pages plus a cache for the three queries that ran on every request, which took the database from 90 percent to 40 and let the same eight instances serve 2,400 a second.",
  "aside": "Almost every scaling problem is a sharing problem. Two instances that need the same lock, the same counter, the same row, or the same sequence are not independent, and adding more of them adds contention rather than capacity. When a scaling change does not move the number, the answer is almost always a shared resource nobody listed.",
 },
 "why": {
  "problem": "Load grows in steps: a launch, a season, a customer that sends ten times the traffic of the last one. A system sized for the average either falls over at the peak or costs far too much the rest of the year. Scaling is how a service stays correct and fast as that number grows, without a rewrite at every step.",
  "before": "Before horizontal scaling was cheap, the answer was a bigger machine, and that answer is still correct surprisingly often: a single database on good hardware goes a long way, and a vertical step is one change instead of an architecture. The change came when the largest machine available was smaller than the load, and when instance replacement became fast enough that running twenty small units was cheaper than running one big one.",
  "aside": "Scaling and performance are different problems with the same symptoms. A slow query is a performance problem that more instances will not fix, and a system that gets slower as traffic grows is a scaling problem that a faster query will not fix either. Knowing which one you have decides whether the next week is spent on indexes or on sharding.",
 },
 "concepts": [
  {"name": "Vertical, horizontal, and what actually scales",
   "body": "Vertical scaling means a bigger machine: more cores, more memory, a faster disk. It is one change, it keeps the code the same, and it stops at the largest instance the provider sells or at the point where cost grows faster than capacity. Horizontal scaling means more machines, which only works when the work can be split without the units fighting each other. The test for whether a service can scale horizontally is whether two copies of it, given the same request, would both succeed without coordination. If they need a shared lock, a shared counter or a shared sequence, they are not independent, and adding copies adds contention. Most services are stateless at the edge and shared at the data layer, so horizontal scaling works until it reaches the database.",
   "code": r"""# what each approach buys, stated as a number rather than an opinion
# vertical:   8 -> 32 cores, one change, cost roughly linear, ceiling at the largest instance
# horizontal: 4 -> 16 instances, linear only if requests share nothing
# the test for independence, per request:
#   1. does it write to a shared row, counter or sequence?
#   2. does it need a lock that another instance also needs?
#   3. does it depend on an in-process cache that would be cold on a new instance?

# measured scaling efficiency: capacity added per instance added
# 4 -> 8 instances, throughput 900 -> 950 rps: efficiency 6%   <- shared bottleneck
# 4 -> 8 instances, throughput 900 -> 1,790 rps: efficiency 99% <- independent""",
   "lang": "bash"},
  {"name": "The bottleneck moves, so measure the next one",
   "body": "A system has one constraint at a time. When you remove it, throughput rises until the next constraint appears, and the shape of the curve tells you which one you are on. Saturation looks like a resource at 100 percent with queueing behind it: CPU, connections, disk IOPS, network, or a lock. Latency rising with throughput while utilisation is low means contention rather than capacity, which is usually a lock or a connection pool. The discipline is to measure utilisation of every shared resource at the same time, because the one at 100 percent is the answer and the others are decoration. Guessing at the constraint is how teams spend a quarter on a sharding project that was never the problem.",
   "code": r"""# the four numbers to read together, per instance and for the shared tier
# cpu_util        90%     <- the constraint
# db_connections  480/500 <- the next one, visible before it bites
# p99_latency     820ms
# queue_depth     0       <- no queueing yet, so still capacity bound

# and the query that finds the shared statement instead of guessing
SELECT queryid, calls, mean_exec_time, total_exec_time
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5;
# one statement at 41% of total execution time is the constraint, not the instance count""",
   "lang": "sql"},
  {"name": "Stateless services and where the state goes",
   "body": "A stateless service keeps nothing between requests that the next instance could not recreate, which is what lets a load balancer send any request anywhere and lets an instance die without a session lost. In practice state does not disappear, it moves: sessions go to a cookie or a shared store, uploads go to object storage, in-process caches become a shared cache or are accepted as per-instance, and background work goes to a queue. Each move has a cost, and the important one is the cache: an in-process cache is fast and per-instance, so a new instance starts cold and the fleet has as many different views of the data as it has instances. That is fine for a static lookup table and wrong for anything that must agree.",
   "code": r"""# the state inventory for one service, and where each item goes
# session        -> signed cookie or redis, never in memory
# uploads        -> object storage with a presigned URL, never local disk
# cache          -> shared for anything that must agree, in-process only for static data
# background job -> queue with a durable record, never a goroutine
# rate limit     -> shared counter, because per-instance limits multiply by instance count

# the check that catches the per-instance bug before production does
# send the same user's requests to different instances and compare the responses
for i in 1 2 3 4; do curl -s -H "X-Debug-Instance: $i" localhost:8080/cart | jq -S .; done""",
   "lang": "bash"},
  {"name": "Sharding and choosing a key",
   "body": "Sharding splits one logical dataset across independent nodes so that each one holds a share of the writes. It works when the key distributes load evenly and most queries touch one shard, and it hurts when the key is wrong: a celebrity user on one shard, a range key that puts all new rows on the last shard, or a query that has to visit every shard to answer. The choice is close to irreversible, because changing it means moving data while the system is live. The way to choose is to write down the top five queries and check each against the candidate key, then to check the distribution on real data rather than on intuition. A key that is perfectly even and forces every query to fan out is worse than a key that is slightly uneven and keeps queries local.",
   "code": r"""# test a candidate key against the real distribution before you commit
SELECT width_bucket(hashtext(customer_id), -2147483648, 2147483647, 8) AS shard,
       count(*), pg_size_pretty(sum(pg_column_size(t.*))) AS bytes
FROM orders t GROUP BY 1 ORDER BY 1;
# shard 0  4,120,884  ...
# shard 3    210,118  <- a hot tenant, and the reason to check before sharding

-- and the query that decides whether the key works: does it touch one shard?
SELECT * FROM orders WHERE customer_id = 'c-8891';       -- one shard, good
SELECT * FROM orders WHERE created_at > now() - interval '1 day';  -- every shard, fan out""",
   "lang": "sql"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Replication and the read path",
  "body": "Most systems read far more than they write, so the first scaling move is usually to send reads somewhere else: replicas for the database, followers for the search index, a cache in front. Replication scales reads and does nothing for writes, and it introduces the problem that a replica is behind. A user who writes and then immediately reads from a replica sees their own change missing, which is the single most common bug in a newly replicated system. The fix is to route a user's reads to the primary for a short window after their write, or to read from the primary for the specific endpoints where correctness matters, and to accept bounded staleness everywhere else with the bound written down.",
   "code": r"""# route by need, not by habit
# writes                 -> primary
# read-after-write pages -> primary for 5s after that user's last write
# everything else        -> replica, with a stated staleness bound

# measure the staleness instead of assuming it is small
SELECT now() - pg_last_xact_replay_timestamp() AS replica_lag FROM pg_stat_replication;

# and the application side: remember the write for this user, briefly
redis.setex(f"recent-write:{user_id}", 5, "1")
read_from = primary if redis.exists(f"recent-write:{user_id}") else replica""",
   "lang": "python"},
 {"name": "Queues, spiky load and back pressure",
   "body": "Load is rarely flat. A queue absorbs a spike by letting the work wait, which protects the database and the user's request, and it also hides the spike from you until the queue is hours deep. A queue is the right tool when the work can happen later and the wrong tool when the user is waiting for it, because then the queue is just latency with extra steps. The number that matters is not queue depth but the age of the oldest item, because depth tells you how much is waiting and age tells you whether it will be served before the customer gives up. Back pressure is what keeps a queue from growing forever: a producer that slows down when the consumer is behind, rather than one that keeps writing at full speed into a growing backlog.",
   "code": r"""# age, not depth, is the number that decides whether the queue is a problem
SELECT count(*) AS depth,
       max(now() - created_at) AS oldest_age,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY now() - created_at) AS p95_age
FROM jobs WHERE status = 'pending';

# back pressure: the producer checks the consumer before adding more
if oldest_age > 30 * time.Second {
    metrics.QueuePressure.Inc()
    return ErrBusy   // shed at the producer instead of growing the backlog
}""",
   "lang": "sql"},
 {"name": "Load testing and finding the knee",
   "body": "A load test is only useful if it measures the same thing the user experiences and models the same traffic the user generates. The common mistake is a closed loop test, where a fixed number of clients each wait for a response before sending the next request: as the server slows down, the clients slow down too, so the test reports a comfortable throughput at a load the server never actually received. An open loop test sends at a fixed rate regardless of the response, which is what real traffic does, and it shows the knee, the point where latency climbs while throughput stops rising. Finding the knee is the whole point, because everything past it is a queue that only grows.",
   "code": r"""# open loop: fixed arrival rate, independent of response time
hey -z 5m -q 200 -c 200 https://staging/api/products
# -q 200 means 200 requests per second per worker, sent whether or not the last one returned

# the curve you are looking for, per step of offered load
# offered 800 rps   achieved 800   p99 120ms
# offered 1,600 rps achieved 1,600 p99 210ms
# offered 2,400 rps achieved 2,380 p99 640ms   <- the knee
# offered 3,200 rps achieved 2,410 p99 4,100ms  <- past it, queue only grows""",
   "lang": "bash"},
])

PAGE["worked"] = [
 {"title": "Eight instances and 6 percent more throughput",
  "problem": "The product API runs four instances and serves 900 requests a second at p99 180ms. Traffic doubles, the team doubles the instance count, and the service now serves 950 a second at p99 2.1 seconds. Every dashboard for the instances looks healthy.",
  "steps": [
   {"text": "Read the shared tier before adding anything, because the instances are not the only thing serving the request.",
    "code": r"""# during the incident
# api instances   8   cpu 35% each     <- not the constraint
# postgres        cpu 94%             <- the constraint
# db connections  480 / 500           <- and the next one
# p99             2,100ms""",
    "lang": "bash"},
   {"text": "Find the statements that own the time, not the queries that look expensive.",
    "code": r"""SELECT queryid, calls, mean_exec_time, total_exec_time,
       round(100 * total_exec_time / sum(total_exec_time) OVER (), 1) AS pct
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 4;
-- 1  SELECT ... FROM products WHERE category = $1   61.2%
-- 2  SELECT ... FROM products WHERE id = $1          22.4%
-- 3  INSERT INTO page_views ...                       9.1%""",
    "lang": "sql"},
   {"text": "Fix the read path before adding capacity, because the same queries are running on every request.",
    "code": r"""# a cache for the category listing, invalidated by a version key
key = f"cat:{category}:v{catalog_version}"
row = cache.get(key) or (cache.set(key, query(category), ttl=300) and row)

# and route the by-id reads to a replica
read_from = replica if endpoint == "product_by_id" else primary""",
    "lang": "python"},
   {"text": "Move the write that has no business being in the request path onto a queue.",
    "code": r"""# page_views was 9% of database time, for a counter nobody reads in real time
queue.push({"type": "page_view", "product": id, "at": now()})
# a consumer batches 500 at a time into the table""",
    "lang": "python"},
   {"text": "Re-run the load test and confirm the constraint moved rather than vanished.",
    "code": r"""# after: postgres cpu 38%, db connections 210, p99 190ms at 2,400 rps
# and the new number to watch: replica lag, now the next constraint
SELECT now() - pg_last_xact_replay_timestamp() AS lag FROM pg_stat_replication;""",
    "lang": "sql"}],
  "final": "The instances were never the constraint. Caching the two hot reads, sending by-id reads to a replica and moving a counter onto a queue took the database from 94 to 38 percent and let the same eight instances serve 2,400 requests a second, and the next constraint is replica lag."},
 {"title": "The autoscaler that watched the wrong signal",
  "problem": "A worker fleet scales on CPU. During a traffic spike the queue grows to four hours of work, the workers sit at 20 percent CPU, and the autoscaler does nothing because 20 percent is not busy.",
  "steps": [
   {"text": "Read the signal the autoscaler uses against the thing that is actually backing up.",
    "code": r"""# workers 4, cpu 20% each, queue depth 1.2M, oldest job 4h12m
# the workers are waiting on the database, not computing""",
    "lang": "bash"},
   {"text": "Find what the workers wait on, because that is the real capacity limit.",
    "code": r"""# per job: 40ms of CPU, 210ms of database wait, 1 external call at 150ms
# so one worker can do about 3.3 jobs a second, and CPU is 15% of the time""",
    "lang": "bash"},
   {"text": "Scale on the signal that reflects the backlog, with a guard so it cannot run away.",
    "code": r"""# scale on queue age, with a floor and a ceiling
desired = clamp(ceil(oldest_age_seconds / 60), min=4, max=60)
# and do not scale up on depth alone, because a poison message inflates depth forever""",
    "lang": "python"},
   {"text": "Raise the concurrency per worker, because the worker was idle waiting most of the time.",
    "code": r"""# 210ms of database wait per job means the worker can run several jobs at once
workers: 8            # per pod, up from 1
db_pool: 10           # per pod, sized to the database's connection budget, not to the workers""",
    "lang": "yaml"},
   {"text": "Verify with the same spike and watch the age, not the depth.",
    "code": r"""# before: 4 pods, age 4h12m and rising, cpu 20%
# after:  22 pods, age peaks at 3m20s, cpu 55%, db connections 88% of budget""",
    "lang": "bash"}],
  "final": "The autoscaler scaled on CPU while the workers were waiting on the database, so the queue grew for four hours with idle capacity. Scaling on queue age and raising per-worker concurrency fixed it, and the new limit is the database connection budget."},
 {"title": "The shard key that put half the traffic on one node",
  "problem": "A multi-tenant service shards by tenant id. After the split, one shard runs at 90 percent CPU and the others at 20, and the largest customer's latency is three times everyone else's.",
  "steps": [
   {"text": "Read the distribution on real data, which nobody did before the migration.",
    "code": r"""SELECT shard, count(*) AS tenants, sum(requests_30d) AS requests
FROM tenant_shards GROUP BY 1 ORDER BY requests DESC;
-- shard 3  4,102 tenants   71,400,000 requests   <- 46% of all traffic
-- shard 1  9,881 tenants    8,200,000 requests""",
    "lang": "sql"},
   {"text": "Find the tenants responsible, because a tenant id hash is even by count and not by load.",
    "code": r"""SELECT tenant_id, requests_30d FROM tenants ORDER BY requests_30d DESC LIMIT 3;
-- t-0088  38,200,000    <- one customer is a third of the platform
-- t-0041   6,900,000""",
    "lang": "sql"},
   {"text": "Check whether the queries are shard-local, because a fan-out query would have hidden the problem differently.",
    "code": r"""# 96% of queries filter by tenant_id, so shard-local: good
# 4% are admin reports that fan out to every shard: acceptable, they are off the user path""",
    "lang": "bash"},
   {"text": "Move the largest tenants to their own shards, which is a routing change rather than a re-shard.",
    "code": r"""# a routing table, so the biggest tenants do not depend on a hash
shard = routing.get(tenant_id) or hash_shard(tenant_id, n_shards)
# t-0088 -> shard 9 (dedicated), the rest keep the hash""",
    "lang": "python"},
   {"text": "Verify by replaying a day of traffic and reading the per-shard load.",
    "code": r"""# before: max shard 90% cpu, min 20%, p99 spread 3.1x
# after:  max shard 41% cpu, min 18%, p99 spread 1.2x""",
    "lang": "bash"}],
  "final": "A hash on tenant id distributes tenants evenly and traffic not at all, because one customer was a third of the platform. A routing table that gives the largest tenants dedicated shards flattened the load without moving everyone's data."},
 {"title": "The load test that measured itself",
  "problem": "A team load tests to 2,000 requests a second, sees p99 at 300ms and declares the system ready for a launch expected to bring 2,000 a second. On launch day the system falls over at 900 a second.",
  "steps": [
   {"text": "Read the test's client model, because that decides what the number means.",
    "code": r"""# 200 virtual users, each: send request, wait for response, send next
# that is a closed loop: the server's latency sets the arrival rate
# at 300ms p99 the test was actually offering about 660 rps per worker, not 2,000""",
    "lang": "bash"},
   {"text": "Re-run with an open loop at a fixed arrival rate and watch where throughput stops rising.",
    "code": r"""hey -z 10m -q 300 -c 300 https://staging/api/checkout
# offered 900 rps  -> achieved 900   p99 240ms
# offered 1,400 rps -> achieved 1,180 p99 1,900ms   <- the knee is at about 1,000""",
    "lang": "bash"},
   {"text": "Find the constraint at the knee, because the system now has one.",
    "code": r"""# at 1,000 rps: db cpu 71%, app cpu 40%, connection pool 100% busy, queue depth 400
# the pool of 20 connections per instance is the constraint, not the CPU""",
    "lang": "bash"},
   {"text": "Fix the constraint and re-measure the knee rather than the peak.",
    "code": r"""# pool 20 -> 50 per instance, with the database connection budget checked first
# 8 instances x 50 = 400 connections, and postgres max_connections is 500
# so also add pgbouncer, which is the change that actually makes the pool scale""",
    "lang": "bash"},
   {"text": "Write the number into the launch plan, with the shape of the curve next to it.",
    "code": r"""# sustainable: 1,900 rps at p99 400ms with the pool at 70%
# degraded:    2,400 rps, shedding 8% at the edge, p99 380ms for accepted work
# do not launch above 2,400 without a second change""",
    "lang": "bash"}],
  "final": "A closed loop test measured the server's own latency and reported a load it never sent. An open loop test found the knee at 1,000 requests a second, the connection pool was the constraint, and the launch was planned against a measured curve instead of a single number."},
]

PAGE["mistakes"] = [
 {"title": "Adding instances to a shared bottleneck",
  "wrong": "Throughput is flat, so double the instance count and watch it stay flat, then double it again.",
  "right": "Find the resource at 100 percent in the shared tier first, fix that, and add instances only when the instances are the constraint.",
  "why": "Instances that all contend for one database, lock or counter add contention rather than capacity, so the curve flattens and the bill rises. You catch it by reading utilisation of every shared resource at once: the one at 100 percent is the answer, and the instance CPU is usually decoration."},
 {"title": "Scaling on a signal that is not the backlog",
  "wrong": "Autoscale the workers on CPU, and watch the queue grow for four hours while the fleet sits at 20 percent.",
  "right": "Scale on the age of the oldest queued item, with a floor, a ceiling and a guard against a poison message inflating the depth.",
  "why": "Workers that are waiting on a database or an external call look idle, so CPU says there is spare capacity while the backlog grows without bound. You catch it by plotting queue age next to CPU during a spike: age rising while CPU is flat is the signature."},
 {"title": "Choosing a shard key on intuition",
  "wrong": "Shard by tenant id because it distributes tenants evenly, and discover one customer is 46 percent of the traffic.",
  "right": "Test the candidate key against the top five queries and against the real distribution of load, then allow a routing table for tenants that are too big for a hash.",
  "why": "A key that is even by row count can be wildly uneven by requests, and a re-shard means moving data while the system is live. You catch it before migrating by running the distribution query on production data, and after migrating by watching per-shard CPU spread."},
 {"title": "Load testing with a closed loop",
  "wrong": "200 virtual users that each wait for a response, reporting 2,000 requests a second and calling it capacity.",
  "right": "An open loop test that sends at a fixed rate regardless of response time, stepped up until throughput stops rising, so you find the knee.",
  "why": "In a closed loop the server's own latency sets the arrival rate, so a slowing server reduces the offered load and the test reports a comfortable number for traffic it never sent. You catch it by checking whether achieved throughput is derived from client wait time, and by watching the shape of the curve instead of its peak."},
 {"title": "Treating a queue as a solution for synchronous work",
  "wrong": "The user is waiting for a report, so put the generation on a queue to make the request faster, and return immediately.",
  "right": "Queue work that can happen later, and for work the user waits on, either make it fast or show an honest progress state with a completion path.",
  "why": "A queue does not remove latency, it moves it somewhere the user cannot see, and the request still has to wait for the result or the user gives up. You catch it by measuring end-to-end time from the user's click to the result appearing, not from the click to the enqueue."},
]

PAGE["interview"] = [
 {"q": "How do you decide whether to scale up or scale out?",
  "a": "Scale up when the code cannot be split cleanly, the shared state is the point, or the load is modest and a bigger instance is one change: a database is often the right thing to grow vertically. Scale out when the work is independent per request, because that is what makes more copies useful. The practical sequence is to find the constraint first, then pick the cheapest change that removes it, which is often a query fix or a cache rather than either kind of scaling."},
 {"q": "How do you find the actual bottleneck?",
  "a": "By measuring utilisation of every shared resource at the same moment: CPU, memory, connections, IOPS, network, lock waits, queue depth, and the latency of each dependency. The resource at 100 percent with queueing behind it is the constraint. If latency rises while utilisation stays low, it is contention rather than capacity, usually a lock or a pool, and adding hardware will not help."},
 {"q": "What makes a service stateless, and where does the state go?",
  "a": "A stateless service holds nothing between requests that another instance could not recreate. Sessions go to a signed cookie or a shared store, uploads to object storage, in-process caches become shared caches or are accepted as per-instance, and background work goes to a queue. The subtle one is the per-instance cache: it is fast, it starts cold on a new instance, and it means the fleet has as many views of the data as it has instances."},
 {"q": "How do you choose a shard key?",
  "a": "By testing candidates against the real query patterns and the real data. The key should distribute load evenly, not just row count, and most queries should touch one shard so they stay local. Then check the distribution on production data, because one large tenant can be half the traffic in a hash that looks perfectly even. Changing a key later means moving data while live, so the decision deserves a query, not a preference."},
 {"q": "What breaks first when you add read replicas?",
  "a": "Read-after-write consistency. A user writes and immediately reads from a replica that has not caught up, so their change appears missing, and the bug looks random because it depends on replication lag. The fix is to route a user's reads to the primary for a short window after their write, or to keep the few endpoints where correctness matters on the primary, and to write down a staleness bound for everything else."},
 {"q": "How do you load test properly?",
  "a": "With an open loop: send at a fixed rate regardless of how fast the server responds, step the rate up, and find the knee where latency climbs while throughput stops rising. Model the traffic mix, not just one endpoint, and measure what the user experiences, including the share of requests that fail. A closed loop test reports the server's own latency back to you and is the most common reason a system passes a test and fails a launch."},
 {"q": "What does a queue buy you and what does it cost?",
  "a": "It decouples arrival rate from processing rate, so a spike is absorbed and the user's request is not blocked by work that can happen later. It costs you visibility, because the backlog can grow for hours before anyone notices, and it costs you ordering and duplication guarantees you now have to build. The number to watch is the age of the oldest item, not the depth, because age tells you whether work will be done before the customer gives up."},
 {"q": "How do you know a scaling change actually worked?",
  "a": "By measuring throughput and latency at a fixed offered load before and after, and by checking which resource is now the constraint. A change that improves the number but leaves the same resource at 100 percent has moved the symptom, not the limit. The honest test is the same load test as before, with the same traffic mix, showing a higher knee and a different resource at the top of the utilisation list."},
 {"q": "What is the difference between a performance problem and a scaling problem?",
  "a": "A performance problem is slow at any load: a missing index, an N+1 query, a synchronous call to something slow. A scaling problem appears as load grows: contention, connection exhaustion, a shared lock, a queue that only grows. They look the same from the user's side and need opposite fixes, so the first question is whether the slowness is present at low traffic."},
 {"q": "When would you refuse to scale a system and rewrite it instead?",
  "a": "When the constraint is structural: every request writes to one row, the schema cannot answer the main query without a join across everything, or the deployment cannot run two versions at once. Those are not fixed by more instances, and each workaround adds a failure mode. The signal is a series of scaling changes that each bought a month and made the next one harder, which is the point where the architecture is the problem."},
]

PAGE["practice"] = [
 {"task": "Take a service you can load test, find its knee with an open loop test, then identify the resource at 100 percent at that knee and fix only that.",
  "good": "You have a curve with a before and after knee, and a different resource at the top of the utilisation list afterwards. You can say what the next constraint will be without running another test, because it was already visible at 70 percent."},
 {"task": "Write the state inventory for one service: every piece of state it holds, where it lives, and what happens to it when an instance dies mid-request.",
  "good": "Every item has an owner outside the instance, except the ones you deliberately accepted as per-instance, and you can name what breaks if a second instance answers the next request from the same user."},
 {"task": "Test a shard key on production-shaped data before committing to it: distribution of rows, distribution of requests, and which of your top five queries stay on one shard.",
  "good": "You found at least one tenant or key that is far larger than the average, and you have a routing plan for it. You also know which queries will fan out, and you decided whether that is acceptable off the user path."},
]

PAGE["next"] = [
 ["PostgreSQL: routine vacuuming and query planning statistics", "https://www.postgresql.org/docs/current/routine-vacuuming.html"],
 ["pgbouncer: pooling modes and why they matter at scale", "https://www.pgbouncer.org/features.html"],
 ["Google SRE Workbook: load balancing and capacity planning", "https://sre.google/workbook/table-of-contents/"],
 ["The Tail at Scale: why p99 matters more than the average", "https://research.google/pubs/the-tail-at-scale/"],
]

PAGE["concepts"].append(
 {"name": "Caching on the read path, and the stampede",
  "body": "A cache is the cheapest way to scale reads, and it moves the problem rather than removing it. Three things go wrong. The cache is cold and every request misses at once, so the database takes the full load just when the cache was supposed to protect it. A popular key expires and thousands of requests for it miss simultaneously, which is the stampede. And the cache serves data that is stale by an amount nobody wrote down, so a product page shows a price that changed ten minutes ago. The fixes are ordinary: warm the cache before taking traffic, coalesce misses so one request rebuilds the key while the others wait briefly or serve stale, and give every cached item a stated staleness bound with an invalidation path that does not depend on a timeout alone.",
  "code": r"""# coalesce misses: one rebuild per key, everyone else waits briefly
val, err := cache.Get(ctx, key)
if err == cache.Miss {
    val, err = singleflight.Do(key, func() (any, error) {
        v := loadFromDB(key)
        cache.Set(ctx, key, v, 5*time.Minute)
        return v, nil
    })
}
# and serve stale rather than stampede when the rebuild is slow
# stale-while-revalidate: return the old value, refresh in the background""",
  "lang": "go"})

COMPANY = [
 {"title": "A ticketing platform that found its real limit on launch day",
  "context": "A ticketing platform with four API instances, one Postgres primary, and a load test that passed at 3,000 requests a second. A tour went on sale, traffic arrived at 2,800 a second, and the system held for ninety seconds before latency went to eleven seconds and the queue for checkout backed up past the point where anyone could buy a ticket. The post incident work was about the two resources nobody had measured together.",
  "flow": [
   {"step": "Read what the system did during the first ninety seconds, at one second resolution.",
    "code": r"""# second  offered  achieved  p99     db cpu  pool busy  lock waits
# 1       2,800    2,790     240ms   62%     71%        0
# 45      2,800    2,780     410ms   88%     98%        120
# 90      2,800    1,900     11,000ms 99%    100%       4,180"""},
   {"step": "Find the statement that owns the lock waits, because a wait is contention rather than capacity.",
    "code": r"""SELECT queryid, calls, mean_exec_time FROM pg_stat_statements
ORDER BY total_exec_time DESC LIMIT 3;
-- UPDATE inventory SET held = held + 1 WHERE event_id = $1   82% of time
-- every checkout on the same event serialises on one row"""},
   {"step": "Replace the single-row counter with a reservation the database can do concurrently.",
    "code": r"""-- before: one row per event, updated by every checkout
UPDATE inventory SET held = held + 1 WHERE event_id = 'e-991';

-- after: a row per seat, claimed with a conditional update that either wins or does not
UPDATE seats SET status = 'held', held_until = now() + interval '8 minutes'
WHERE event_id = 'e-991' AND seat_no = ANY($1) AND status = 'free'
RETURNING seat_no;"""},
   {"step": "Add the cache for the read path, which is where most of the traffic actually was.",
    "code": r"""# event pages and seat maps are 78% of requests and change only when a seat changes
key = f"seatmap:{event_id}:v{version}"
# invalidated by a version bump on any seat change, not by a timeout alone"""},
   {"step": "Re-run the launch profile and write the limit into the runbook.",
    "code": r"""# after: 2,800 rps held for 20 minutes, p99 320ms, db cpu 44%, lock waits 0
# new limit: the write path to a single event is about 900 checkouts a second
# so the runbook says: queue at the edge above 900 per event, do not raise the pool"""},
  ],
  "failures": [
   {"what": "The load test ran against a catalogue of 200 events with even traffic across all of them.",
    "why": "The real launch sent 80 percent of traffic to one event, so every checkout serialised on one inventory row, and the test never reproduced the contention it was supposed to find.",
    "fix": "Load tests now include a hot-key scenario, and the runbook states a per-event limit as well as a platform limit."},
   {"what": "The connection pool was sized to the instance count, not to the database.",
    "why": "Four instances with a pool of 100 each meant 400 connections, and past 300 the primary spent more time managing connections than executing queries, which made the lock waits worse.",
    "fix": "Put pgbouncer in front of the primary, sized the pool to the database's connection budget, and added a pool saturation metric with an alarm."},
   {"what": "Nothing measured the age of the checkout queue, only its depth.",
    "why": "Depth looked survivable for a minute while the age of the oldest item was already past the point where a buyer would keep waiting, so the team scaled capacity that was not the constraint.",
    "fix": "Queue age is now the primary signal for the checkout path, with an alarm at 20 seconds and an automatic shed at the edge above it."},
  ],
  "question": "Why not shard the database after this? Because the constraint was one hot row, not the size of the dataset, and sharding would have moved the same contention into a routing layer. Fix the shape of the write first, then measure whether size is a problem at all."},
 {"title": "A media site that scaled reads and broke the product page",
  "context": "A media site serving 40 million page views a month on a single Postgres primary, with reads at 95 percent of the load. The team added three read replicas and moved all reads to them, which took the primary from 85 percent to 30 percent and made the product pages cheaper to serve. Two weeks later, editors reported that publishing an article did not show up on the site.",
  "flow": [
   {"step": "Read the lag at the moment of a complaint, not on average.",
    "code": r"""SELECT now() - pg_last_xact_replay_timestamp() AS lag FROM pg_stat_replication;
-- typical 40ms, and 6-9 seconds during a bulk publish of 200 articles"""},
   {"step": "Find which reads must see the write, which is a much smaller set than the team assumed.",
    "code": r"""# must be primary: the editor's own view after publishing, the publish confirmation page
# can be replica: article pages for readers, sitemaps, feeds, search
# so the rule is per endpoint, not per user"""},
   {"step": "Route the editor's reads to the primary for a short window after their write.",
    "code": r"""redis.setex(f"rw:{user_id}", 10, "1")
read_from = primary if redis.exists(f"rw:{user_id}") else replica"""},
   {"step": "Make the publish wait for replay before it reports success, which removes the guess.",
    "code": r"""-- capture the LSN at write time and wait for replicas to reach it
SELECT pg_current_wal_lsn();
SELECT pg_last_wal_replay_lsn() >= $1;   -- poll until true, with a 2s timeout"""},
   {"step": "Verify by publishing 200 articles and reading the site as both an editor and a reader.",
    "code": r"""# editor view: correct immediately, 200 of 200
# reader view: correct within 1.4s p99, which is inside the stated bound"""},
  ],
  "failures": [
   {"what": "All reads moved to replicas, including the editor's view right after publishing.",
    "why": "Replication lag was 40ms on average and 6 to 9 seconds during a bulk publish, so the person who had just published saw the old version and reported it as data loss.",
    "fix": "Route an editor's reads to the primary for ten seconds after their write, and make the publish wait for replay before confirming."},
   {"what": "The cache in front of article pages was invalidated only by a 300 second TTL.",
    "why": "A correction to a published article took up to five minutes to appear, which is invisible until the correction is a legal one, and then it is a serious problem.",
    "fix": "Invalidate on write by version key, keep the TTL as a backstop, and add a purge that editors can trigger."},
   {"what": "Replica lag was not monitored, only replica health.",
    "why": "The replicas were up the whole time, so every dashboard was green while the data they served was nine seconds old during the busiest publishing window.",
    "fix": "Alarm on replay lag in seconds, with a threshold tied to the staleness bound the product promises."},
  ],
  "question": "How do you decide the staleness bound? By writing down what the product promises per surface: article pages can be a minute old, a price cannot, and an editor's own view must be current. The bound is a product decision, and the monitoring then enforces it."},
]

PROJECTS = [
 {"title": "Find the knee of a service you own",
  "brief": "Load test one service with an open loop, step the rate up until throughput stops rising, and identify the resource that is saturated at the knee. Then remove that one constraint and measure the new knee.",
  "time": "An evening",
  "stack": "Any HTTP service, hey or k6, a metric store, and access to the database's statistics",
  "steps": [
   {"text": "Write the traffic mix down, because one endpoint at full rate is not your traffic.",
    "code": r"""# 70% product page, 20% search, 8% cart, 2% checkout"""},
   {"text": "Step the offered rate up with an open loop and record achieved rate and p99 at each step.",
    "code": r"""hey -z 3m -q 200 -c 200 https://staging/api/products
# 400 / 800 / 1,200 / 1,600 / 2,000 rps, five minutes at each"""},
   {"text": "At the knee, read every shared resource at once.",
    "code": r"""# cpu, memory, connections, pool busy, lock waits, queue depth, dependency latency"""},
   {"text": "Fix only the saturated resource, then repeat the same steps.",
    "code": r"""# one change, same test, so the difference is attributable"""},
  ],
  "done": ["A curve with offered versus achieved rate and p99 at each step",
           "The resource at 100 percent at the knee, named",
           "A second curve after one fix, with the new knee and the new constraint",
           "A written limit for the service and what it would take to raise it"],
  "learn": "Capacity is a curve with a knee, not a number, and the constraint after the fix is already visible in the metrics before you touch anything."},
 {"title": "Make a service stateless and prove it",
  "brief": "Take a service that keeps something in memory and move each piece of state to an owner outside the instance, then prove it by killing instances mid-request and sending one user's requests to different instances.",
  "time": "An evening or two",
  "stack": "Any web service, a shared store (redis or a database), object storage, and a load balancer",
  "steps": [
   {"text": "Write the state inventory before changing anything.",
    "code": r"""# session, uploads, cache, rate limit, background jobs, anything in a global variable"""},
   {"text": "Move sessions to a signed cookie or a shared store, and uploads to object storage.",
    "code": r"""# and remove the local disk path entirely, so it cannot come back"""},
   {"text": "Send one user's requests to different instances and compare the responses.",
    "code": r"""for i in 1 2 3 4; do curl -s -H "X-Debug-Instance: $i" .../cart | jq -S .; done"""},
   {"text": "Kill an instance mid-request and confirm the user sees no error.",
    "code": r"""# kubectl delete pod during a steady request stream, then count 5xx"""},
  ],
  "done": ["Every piece of state has an owner outside the instance, or is documented as deliberately per-instance",
           "Identical responses from different instances for the same user",
           "No user-visible errors when an instance is killed mid-request",
           "A note on what a cold instance costs, which is the per-instance cache you kept"],
  "learn": "Statelessness is a property you can test, not a claim in a design doc, and the in-process cache is the part that quietly breaks it."},
 {"title": "Choose a shard key with data",
  "brief": "Take a dataset with a realistic shape and test three candidate shard keys against the distribution of rows, the distribution of requests, and your top five queries. Pick one, and write down what it costs.",
  "time": "An evening",
  "stack": "Postgres with production-shaped data, or a copy of the real schema with generated load",
  "steps": [
   {"text": "Write the top five queries down before choosing, because they decide more than the data does.",
    "code": r"""# 1. orders by customer  2. order by id  3. orders by date range  4. admin report  5. recent by tenant"""},
   {"text": "Test each candidate key for row distribution and request distribution.",
    "code": r"""SELECT width_bucket(hashtext(customer_id), -2147483648, 2147483647, 8) AS shard, count(*)
FROM orders GROUP BY 1 ORDER BY 1;"""},
   {"text": "Check each query against the chosen key and mark which ones fan out.",
    "code": r"""# customer_id: 4 of 5 stay local, the date range fans out
# order_id: every query except by-id fans out"""},
   {"text": "Write the plan for the hot tenant and for the query that fans out.",
    "code": r"""# hot tenant -> routing table, dedicated shard
# fan-out query -> a projection table maintained by a consumer"""},
  ],
  "done": ["Three candidate keys tested against real distributions, not intuition",
           "The chosen key, with the queries it makes expensive named",
           "A routing plan for any tenant or key that is far above average",
           "A written answer to what a re-shard would cost, so the decision is informed"],
  "learn": "A shard key is a decision about queries as much as about data, and the distribution that matters is requests, not rows."},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "practical", "debugging",
 "system design", "practical", "fundamentals", "debugging",
 "system design", "practical",
]

DIAGRAMS = {"concept": {
 "The bottleneck moves, so measure the next one": {
  "svg": chain([
   {"t": "Traffic grows", "s": "more requests arrive than the system was sized for", "f": "fails here: the symptom is latency, which points at the wrong layer"},
   {"t": "Instance CPU", "s": "the obvious resource, and usually not the constraint", "f": "fails here: teams add instances here and the curve stays flat"},
   {"t": "Connection pool", "s": "a fixed number of database connections per instance", "f": "fails here: the pool saturates while CPU sits at 40 percent"},
   {"t": "Database", "s": "one primary serving every read and write", "f": "fails here: it reaches 90 percent and becomes the constraint for everything"},
   {"t": "One hot row", "s": "a counter or a lock that every write touches", "f": "fails here: lock waits grow while the database looks busy but not saturated"},
   {"t": "The next constraint", "s": "replica lag, or the queue, or the connection budget", "f": "fails here: nobody looked, so the next incident starts from zero"},
  ]),
  "caption": "The chain a scaling problem travels down, and the resource that is usually the real constraint.",
  "steps": steps(
   ("Traffic grows", "increases the number of requests the system must serve", "more concurrent requests, and a longer tail", "the first symptom is latency, which looks like a performance problem and sends the team to the wrong layer"),
   ("Instance CPU", "is the resource everyone watches and scales on", "utilization per instance, which stays moderate", "CPU is often not the constraint, so adding instances adds contention instead of capacity and the throughput curve flattens"),
   ("Connection pool", "limits how many database calls can be in flight per instance", "a bounded number of connections, each holding a query", "the pool saturates before CPU does, so requests queue inside the application and latency climbs with no saturated resource on the host"),
   ("Database", "serves every read and write for every instance", "queries, and the time each one takes", "the primary becomes the shared constraint for the whole fleet, and past 80 percent its own scheduling adds latency to every query"),
   ("One hot row", "is the single record every write has to touch", "row locks, and the waiters behind them", "lock waits turn capacity into queueing, and the database looks busy without being saturated, which is the signature of contention rather than load"),
   ("The next constraint", "is already visible at 70 percent before anyone fixes the current one", "a metric nobody is alerting on yet", "if nobody reads it, the next incident starts from zero and the same investigation runs again with a different resource"),
  ),
 },
 "Load testing and finding the knee": {
  "svg": chain([
   {"t": "Test design", "s": "traffic mix, arrival model, data shape", "f": "fails here: a closed loop measures the server's own latency and reports a load it never sent"},
   {"t": "Offered load", "s": "requests per second sent regardless of response", "f": "fails here: a fixed client count makes the offered rate depend on the server"},
   {"t": "The knee", "s": "the point where latency climbs and throughput stops rising", "f": "fails here: a single number for capacity hides the curve and the cliff after it"},
   {"t": "Saturation", "s": "the resource at 100 percent at the knee", "f": "fails here: guessing the constraint sends the fix to the wrong tier"},
   {"t": "Fix and re-measure", "s": "one change, then the same test", "f": "fails here: several changes at once make the result unattributable"},
   {"t": "Written limit", "s": "what the service holds, and what raising it needs", "f": "fails here: no limit means the launch plan is a hope"},
  ]),
  "caption": "From a test that means something to a number the launch can be planned against.",
  "steps": steps(
   ("Test design", "decides what the numbers will mean before any request is sent", "a traffic mix, a data shape, and an arrival model", "a test that uses one endpoint with uniform data will pass and the launch will fail on the one hot key it never exercised"),
   ("Offered load", "is the rate the test sends, independent of how fast the server answers", "requests at a fixed rate, with a client pool large enough to sustain it", "in a closed loop the arrival rate is set by the server's latency, so a slowing server receives less traffic and the test reports a comfortable result"),
   ("The knee", "is where throughput stops rising while latency climbs", "achieved rate and p99 at each step of offered load", "a single capacity number hides the cliff: the difference between 2,380 and 2,410 requests a second was 640ms of latency becoming four seconds"),
   ("Saturation", "names the resource that is at its limit at the knee", "utilization of CPU, pool, connections, locks and dependencies at that moment", "if you do not read them at the knee, the fix goes to whichever tier the last incident was about"),
   ("Fix and re-measure", "changes one thing and repeats the identical test", "the same steps, the same data, the same duration", "several changes at once means you cannot say which one moved the knee, and the next regression has no baseline"),
   ("Written limit", "states what the service holds and what raising it would take", "a rate, a latency, and a named next constraint", "without it the launch plan is an opinion, and the on-call engineer discovers the limit at the moment the traffic arrives"),
  ),
 },
}}

VIDEOS = {
 "Vertical, horizontal, and what actually scales": {
  "id": "dvRFHG2-uYs", "title": "Vertical Vs Horizontal Scaling: Key Differences You Should Know",
  "channel": "ByteByteGo", "length": "4:34", "views": "108.5K",
  "why": "Four minutes on the trade between a bigger machine and more machines, including the ceiling and the cost curve of each. The shortest version here that still says when the vertical option is the right one."},
 "The bottleneck moves, so measure the next one": {
  "id": "IW7I_vWV93A", "title": "How to analyze load testing results with k6 (k6 Office Hours #47)",
  "channel": "k6", "length": "1:01:57", "views": "12.9K",
  "why": "An hour on reading load test results properly: which metrics explain a plateau, and how to tell contention from capacity. Long, and the closest thing here to the skill of finding the next constraint."},
 "Stateless services and where the state goes": {
  "id": "nFPzI_Qg3FU", "title": "Stateful vs Stateless Applications (Explained by Example)",
  "channel": "Hussein Nasser", "length": "14:44", "views": "208K",
  "why": "Fifteen minutes with working examples of what actually breaks when a request lands on a different instance, which is the concrete version of the statelessness argument. Large channel and the clearest of the options."},
 "Sharding and choosing a key": {
  "id": "L521gizea4s", "title": "Sharding in System Design Interviews w/ Meta Staff Engineer",
  "channel": "Hello Interview", "length": "30:34", "views": "220K",
  "why": "Half an hour on shard keys and the queries they make expensive, from someone who has run this at scale. It covers the fan-out problem and the hot key directly, which is where most shard choices fail."},
 "Replication and the read path": {
  "id": "fsZA4K0E3kQ", "title": "Database Replication Explained (Replication Lag, Sync vs Async)",
  "channel": "Mayank Joshi", "length": "19:55", "views": "7K",
  "why": "Twenty minutes on replication with lag treated as a first class problem rather than a footnote, including what a stale read looks like to a user. Modest channel at 7K views, and the most complete explanation here."},
 "Queues, spiky load and back pressure": {
  "id": "3DTSIlj72Qs", "title": "Backpressure in Software Development simply explained",
  "channel": "Software Developer Diaries", "length": "8:36", "views": "11.4K",
  "why": "Eight minutes on why a fast producer against a slow consumer ends in a growing backlog, and what back pressure changes about it. Short, concrete, and it names the failure the queue hides."},
 "Load testing and finding the knee": {
  "id": "ghuo8m7AXEM", "title": "How to do Performance Testing with k6",
  "channel": "Alex Hyett", "length": "9:55", "views": "175K",
  "why": "Ten minutes on building a load test that sends at a controlled rate, which is the difference between measuring the server and measuring your own client. Watch it, then read this page for why the closed loop version lies."},
 "Caching on the read path, and the stampede": {
  "id": "8ZGk93yzCfA", "title": "Cache Stampede: The 'Thundering Herd' Problem (and How to Protect Your Database!)",
  "channel": "Software Interviews Prep", "length": "10:57", "views": "1.4K",
  "why": "Eleven minutes on the specific failure this concept describes: one expired key, thousands of simultaneous misses, and a database that was fine a second earlier. Small channel at 1.4K views, and the clearest explanation of the mechanism."},
}
