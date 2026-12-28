# -*- coding: utf-8 -*-
"""Deep page: High availability."""

from diagrams import chain, steps

PAGE = {
 "title": "High Availability",
 "standfirst": "Availability is not a property you buy, it is a number you measure and a set of failures you have decided to survive. Most outages are not caused by the thing that broke, they are caused by the recovery: a health check that removed every instance, a failover that took forty minutes, a retry that turned a slow dependency into a dead one. This page is about the arithmetic and the mechanics.",
 "what": {
  "plain": "High availability means the service keeps answering while parts of it are broken. It is achieved with redundancy, which needs independence to be worth anything, and with failure detection, which needs to be right about what broken means. The number you are aiming for decides the design: three nines is 43 minutes of downtime a month, four nines is 4 minutes, and five nines means you cannot deploy by hand and cannot recover by hand either. Every nine costs money and adds a failure mode of its own.",
  "picture": "A service runs six instances behind a load balancer. A dependency gets slow, so a deep health check starts timing out, so the balancer removes all six at once, so the service is down even though every instance was alive and could have served a degraded response. The outage lasted nine minutes and the trigger was a health check doing exactly what it was configured to do. Nothing in the architecture diagram predicted it.",
  "aside": "The useful question is never how available is this, it is which failure are we paying to survive and which are we accepting. A team that has not written that down has an availability target it cannot meet and an incident review that argues about the wrong thing.",
 },
 "why": {
  "problem": "A service that is down costs money directly: a checkout that cannot take payments, a login that cannot authenticate, a queue that cannot drain. It also costs trust that is slower to recover than the system. For anything with a paying customer on the other end, a single instance with a restart policy is not a design, it is a hope.",
  "before": "Before cloud infrastructure, availability came from big machines and a standby, and failover was a person with a runbook. The change came when instances became cheap and replaceable: if a machine can be replaced in two minutes, redundancy is a scheduling decision rather than a purchase, and the interesting problems moved from hardware to detection and coordination.",
  "aside": "Availability and reliability are different words that get used interchangeably. Availability is whether the service answers; reliability is whether the answer is right. A service that returns a stale cached price for everyone is highly available and not reliable, and the incident review should say which one broke.",
 },
 "concepts": [
  {"name": "The arithmetic of nines and the error budget",
   "body": "Availability is uptime divided by total time, and the useful way to read it is as a budget you spend. Three nines allows 43 minutes of downtime a month, so a single 45 minute incident uses the whole month. Four nines allows about four minutes, which is shorter than most deploy rollbacks and shorter than most on-call acknowledgements, so four nines is mostly a statement about automation rather than about hardware. The budget is the part that changes behaviour: if a team knows it has 43 minutes and has spent 30, the next risky change waits. Without that, availability targets are a number in a slide and every deploy is judged by opinion.",
   "code": r"""# downtime allowed per period, at each level
# 99%      7.3 h/month    3.65 d/year
# 99.9%    43.8 min/month 8.77 h/year
# 99.95%   21.9 min/month 4.38 h/year
# 99.99%   4.4 min/month  52.6 min/year
# 99.999%  26 s/month     5.3 min/year

# measured availability, from real requests rather than from a status page
SELECT
  count(*) FILTER (WHERE ok)::numeric / count(*) AS availability,
  count(*) FILTER (WHERE NOT ok) * 60 / 43.8 AS percent_of_monthly_budget
FROM request_log
WHERE ts >= date_trunc('month', now());""",
   "lang": "sql"},
  {"name": "Redundancy is not independence",
   "body": "Two instances on the same host, in the same rack, in the same zone, behind the same load balancer, sharing the same database, are not redundant in any way that matters. They fail together, because the thing that fails is the shared part. Independence has to be argued per failure mode: a host failure is survived by another host, a zone failure needs another zone, a bad deploy needs a second version running, and a bad query needs a read replica that is not on the same primary. The exercise worth doing is listing what a service depends on and marking which of those dependencies is a single copy, because that list, not the instance count, is the real availability of the system.",
   "code": r"""# the shared-failure checklist for one service, answered in writing
# instances          6, across 3 zones          independent
# load balancer      1 per region               single copy at region scope
# database           primary + 2 replicas, 1 AZ  NOT independent, replicas share a zone
# cache              single node                single copy, and it fails closed
# DNS                provider, 60s TTL          independent, but recovery is slow
# deploy pipeline    one workflow              shared: a bad deploy hits every zone

# the query that finds shared dependencies nobody wrote down
SELECT dependency, count(DISTINCT zone) AS zones FROM service_deps GROUP BY 1 HAVING count(DISTINCT zone) = 1;""",
   "lang": "sql"},
  {"name": "Health checks that lie",
   "body": "A health check is a guess about whether an instance can serve, made by something that cannot see the request. Liveness answers whether the process should be restarted, readiness answers whether it should receive traffic, and they are not the same question. The classic outage is a readiness check that calls a dependency: the dependency slows down, every instance reports unready at once, the load balancer removes all of them, and a partial degradation becomes a total outage. The fix is to keep readiness shallow, check only what this instance owns, and treat a slow dependency as something to degrade around rather than a reason to leave the pool. Liveness should be even shallower, because a liveness check that fails on a dependency turns a restart into a crash loop.",
   "code": r"""# readiness: can this instance serve at all, without asking anyone else
GET /healthz/ready
200 {"ok": true, "checks": {"db_pool": "ok", "config_loaded": true}}
# do NOT include the payments dependency here

# liveness: should this process be restarted
GET /healthz/live
200 {"ok": true, "uptime_s": 84213}
# a liveness check that calls a dependency restarts the whole fleet during that dependency's outage

# the cascade, in the balancer's own log
# 09:41:02 payments latency p99 2,400ms
# 09:41:14 readiness failures 6/6     <- every instance, at once
# 09:41:14 healthy targets 0          <- total outage, caused by detection""",
   "lang": "bash"},
  {"name": "Failover: what moves and how long it takes",
   "body": "Failover is not a moment, it is a sequence: something notices, something decides, traffic is redirected, the new owner warms up, and the old owner stops accepting writes. Each step has a latency and each can be wrong. DNS failover is the slowest because resolvers cache, so a 60 second TTL still means minutes in practice. A load balancer failover is fast but only covers instances. A database failover is the one that hurts, because the new primary may be seconds behind and clients hold connections to the old one. The number that matters is not the failover time in the documentation but the time from the first failed request to the last one, measured in a drill.",
   "code": r"""# the sequence, with the latency each step actually costs
# 1. detection       30-90s    health checks with 3 failures at 10s intervals
# 2. decision        0-30s     automated, or a human on a runbook
# 3. redirect        instant   balancer target removed
# 4. warm up         10-120s   connection pools, JIT, caches
# 5. old owner stops writes     <- the step people forget

# measure it, do not assume it
# first failed request -> first successful request, per failover drill
SELECT drill, started_at, recovered_at, recovered_at - started_at AS outage FROM failover_drills;""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Quorum and split brain",
  "body": "Any system with more than one writer has to decide which writer is authoritative when they cannot see each other, and quorum is the usual answer: a write is accepted when a majority of nodes acknowledge it. Three nodes tolerate one failure, five tolerate two, and two tolerate none, because a majority of two is two, so losing either node stops all writes. The failure mode is split brain, where a partition leaves two groups each believing it is in charge, usually because a node was not actually dead and came back. Fencing is what prevents it: the old primary is told it is no longer primary, or loses its access to the shared resource, before the new one starts. Timeouts alone do not fence anything, they just make the mistake faster.",
  "code": r"""# quorum sizes and what they survive
# 3 nodes: majority 2, tolerates 1 failure, needs 2 to write
# 5 nodes: majority 3, tolerates 2 failures, needs 3 to write
# 2 nodes: majority 2, tolerates 0 failures  <- two is worse than one, for writes

# the etcd check that tells you whether the cluster can still write
etcdctl endpoint status --cluster -w table
# ENDPOINT          IS LEADER   RAFT TERM   RAFT INDEX
# 10.0.1.4:2379     true        41          998,211
# 10.0.2.7:2379     false       41          998,211   <- in sync
# 10.0.3.9:2379     false       39          997,804   <- behind, partition forming

# fencing: revoke before promoting, never promote on a timeout alone
# 1. old primary: STONITH or revoke its volume access
# 2. confirm the old primary cannot write
# 3. promote the replica""",
  "lang": "bash"},
 {"name": "Graceful degradation and load shedding",
  "body": "A service that is overloaded has three options: queue, degrade, or drop. Queuing feels safest and is the worst at high load, because latency grows without bound and every caller holds a thread waiting for an answer that will be too late to be useful. Degrading means answering with less: a cached price, a page without recommendations, a search without personalisation. Shedding means refusing work on purpose, early, with a fast error, so the work that is accepted can be served well. All three need a defined order of what to give up first, written before the incident, because deciding under load means deciding by accident. The rule that makes it work is a deadline that travels with the request, so a component can tell whether its answer is still worth computing.",
  "code": r"""# a priority order, written down before the incident
# 1. keep: login, checkout, payment callbacks
# 2. degrade: product page without recommendations, search without facets
# 3. shed: analytics beacons, image resizing, export jobs

# shed early, at the edge, with a fast and honest error
if inflight > 800 or p99 > 400*time.Millisecond:
    http.Error(w, "busy", http.StatusServiceUnavailable)
    w.Header().Set("Retry-After", "2")
    return

# and the deadline that travels, so a hop can stop working on an answer nobody will read
ctx, cancel := context.WithTimeout(r.Context(), 250*time.Millisecond)""",
  "lang": "go"},
 {"name": "Multi-zone and multi-region: what you actually get",
  "body": "Zones are the useful unit. They are separate power and network domains inside one region, with low enough latency between them that synchronous replication is practical, so a zone failure is survivable without changing the application. Regions are a different problem: latency between them makes synchronous writes expensive, so a multi-region active-active design becomes a data problem about which region owns a write, and conflicts are resolved by something you built. Multi-region active-passive is much simpler and gives you disaster recovery with a recovery time measured in minutes and a data loss window measured in seconds. Most teams that say multi-region want active-passive and should say so, because active-active is a consistency project wearing an availability label.",
  "code": r"""# what each topology actually buys, stated honestly
# single zone        survives instance and host failure. not a zone outage
# multi zone         survives a zone outage. RPO 0 with sync replication, RTO seconds to minutes
# multi region A/P   survives a region outage. RPO seconds (async), RTO minutes, needs a tested runbook
# multi region A/A   survives a region outage with no failover step, and costs you conflict resolution

# the measurement that decides whether your multi-zone claim is real
SELECT zone, count(*) FROM instances WHERE service = 'checkout' GROUP BY 1;
# zone-a 6   <- multi-zone in the diagram, single-zone in the deployment""",
  "lang": "sql"},
 {"name": "Proving it: game days and fault injection",
  "body": "An availability design that has never been exercised is a hypothesis. The way to turn it into a fact is to break the system on purpose, in a controlled way, and measure what the user sees. Start with the failures you claim to survive: kill an instance, then a zone, then the primary database, then the dependency you degrade around. Each drill needs a hypothesis written before it, a rollback that is known to work, and a measurement of user-visible impact rather than internal health. The most valuable drills are the boring ones, because they find the runbook that is out of date and the alarm that never fired, and those are the failures that turn a five minute incident into a fifty minute one.",
  "code": r"""# a drill, written down before it runs
# hypothesis: killing one availability zone keeps checkout p99 under 800ms
# blast radius: staging, or production at 10% of traffic
# rollback: restore the zone, confirm targets, stop
# measurement: user visible error rate and p99 during the drill, not pod restarts

# the injection, and the read that decides whether the hypothesis held
kubectl drain node-a-1 --ignore-daemonsets --delete-emptydir-data
SELECT
  percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms) AS p99,
  count(*) FILTER (WHERE status >= 500)::numeric / count(*) AS error_rate
FROM request_log WHERE ts > now() - interval '15 minutes';""",
  "lang": "sql"},
])

PAGE["worked"] = [
 {"title": "The failover that took forty minutes",
  "problem": "The primary database is killed in a drill. The standby is promoted in eleven seconds, the dashboard goes green, and checkout keeps failing for forty minutes. Nobody can explain it, because every health check says the system is healthy.",
  "steps": [
   {"text": "Read the failures from the client's side, not the database's.",
    "code": r"""# checkout errors, by error string
# 09:41:02 dial tcp 10.0.1.4:5432: connect: connection refused   4,211
# 09:41:02 no such host: db-primary.internal                    3,880
# 09:52:41 (still failing)                                      1,102""",
    "lang": "bash"},
   {"text": "Find out what the clients were connecting to, because a promotion does not move a DNS name that is cached.",
    "code": r"""# the connection string uses a name, and the pool resolves it once at startup
DATABASE_URL=postgres://app@db-primary.internal:5432/checkout
# pool max_conn_lifetime 0, so connections are kept forever and never re-resolved""",
    "lang": "bash"},
   {"text": "Confirm the two mechanisms: a cached DNS answer and long-lived connections to a host that is gone.",
    "code": r"""# clients that restarted during the window recovered immediately
# clients that did not, held a dead IP until the pool was recycled
# TTL on the record was 300s, but the resolver cached it in process for the life of the app""",
    "lang": "bash"},
   {"text": "Fix it at the layer that owns the problem: a proxy that follows the primary, and pools that recycle.",
    "code": r"""# connect through a proxy or a service that resolves the primary per connection
DATABASE_URL=postgres://app@db-proxy.internal:5432/checkout
# and bound the lifetime so a stale connection cannot outlive a failover
max_conn_lifetime: 5m
max_conn_idle_time: 60s""",
    "lang": "bash"},
   {"text": "Re-run the drill and measure from the first failed request to the last.",
    "code": r"""SELECT drill, started_at, recovered_at, recovered_at - started_at AS outage
FROM failover_drills ORDER BY started_at DESC LIMIT 1;
-- before: 00:40:12   after: 00:00:38""",
    "lang": "sql"}],
  "final": "The database failed over in eleven seconds and the application took forty minutes, because connection pools held dead addresses and the resolver cached a name. Fixed with a proxy in front of the primary and a bounded connection lifetime, then proven by re-running the drill."},
 {"title": "The health check that took the fleet out",
  "problem": "A dependency gets slow for about ninety seconds. Instead of a slow page, every instance of the API is removed from the load balancer within thirty seconds and the site returns 503 for nine minutes, long after the dependency recovered.",
  "steps": [
   {"text": "Read the balancer's view over the incident window.",
    "code": r"""# healthy targets, per 10 seconds
# 09:41:00  6
# 09:41:10  6
# 09:41:20  2
# 09:41:30  0      <- every instance gone
# 09:50:30  6      <- back, nine minutes later""",
    "lang": "bash"},
   {"text": "Read the readiness check, which is where the cascade starts.",
    "code": r"""GET /healthz/ready
# calls payments, inventory and search, each with a 2s timeout
# if any of them fails: 503
# so a slow dependency makes every instance unready at the same moment""",
    "lang": "bash"},
   {"text": "Confirm that the instances were healthy the whole time, and only the check said otherwise.",
    "code": r"""# during the window, the API served fine when called directly
curl -s -o /dev/null -w '%{http_code}\n' http://10.0.2.11:8080/api/products
# 200      while the balancer considered it unready""",
    "lang": "bash"},
   {"text": "Make readiness shallow and move the dependency judgement into the request path as a degrade.",
    "code": r"""# readiness: this process only
GET /healthz/ready   -> 200 if the config is loaded and the DB pool is usable
# dependency trouble becomes a degraded response, not a removal from the pool
recs, err := recsClient.Get(ctx, id)   // on error, render without the block""",
    "lang": "go"},
   {"text": "Verify with the same slow dependency, injected, and watch the healthy target count.",
    "code": r"""# inject 2s latency on payments for 90 seconds
# healthy targets must stay at 6, and the page must render without the affected block
# user visible: error rate 0.0%, p99 320ms""",
    "lang": "bash"}],
  "final": "A readiness check that called three dependencies removed the whole fleet at once when one of them slowed down, turning a degradation into an outage. Readiness now checks only the instance, and dependency trouble is handled in the request path."},
 {"title": "The zone that was not independent",
  "problem": "The service runs in three zones, twelve instances, and the team claims zone-level availability. A zone is lost in a real incident and the service goes down completely, with every instance in the other two zones returning errors.",
  "steps": [
   {"text": "Read which instances failed, because if all three zones failed, the failure was not the zone.",
    "code": r"""# error rate by instance zone, during the outage
# zone-a  100%   (zone lost)
# zone-b  100%
# zone-c  100%""",
    "lang": "bash"},
   {"text": "Find the dependency that all of them share, which is the thing that actually failed.",
    "code": r"""# the cache cluster was in one zone, and every instance used the same endpoint
REDIS_URL=redis://cache-prod.internal:6379/0
# cache failures were configured to fail closed, so a cache miss became a 500""",
    "lang": "bash"},
   {"text": "Check the fail-closed decision, because it is what turned a cache outage into a service outage.",
    "code": r"""if err != nil {
    return nil, err        // cache down = request fails
}
# the database was healthy the whole time and could have served every request""",
    "lang": "go"},
   {"text": "Fix both halves: replicate the cache across zones, and make a cache failure a miss rather than an error.",
    "code": r"""# cache: one replica per zone, and a client that tries the local one first
REDIS_HOSTS=cache-a.internal,cache-b.internal,cache-c.internal

# and the code path that degrades instead of failing
if err != nil {
    metrics.CacheMiss.WithLabelValues("unavailable").Inc()
    return loadFromDatabase(ctx, key)   // slower, correct, available
}""",
    "lang": "go"},
   {"text": "Prove it by removing one zone entirely and reading the user-visible numbers.",
    "code": r"""# drain every instance in zone-a, and the cache replica in zone-a
# expected: error rate 0, p99 up by 15% while the cache warms, no 5xx
SELECT percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms),
       count(*) FILTER (WHERE status >= 500)::numeric / count(*) FROM request_log
WHERE ts > now() - interval '10 minutes';""",
    "lang": "sql"}],
  "final": "Three zones of application and one zone of cache, with the cache configured to fail closed. Replicated the cache, made an unavailable cache a miss instead of an error, and the zone drain now costs a latency blip instead of an outage."},
 {"title": "The promotion that created two primaries",
  "problem": "A network partition between two data centres lasts forty seconds. When it heals, two nodes both believe they are the primary and both accepted writes, and the reconciliation takes a day and a half.",
  "steps": [
   {"text": "Read the timeline from the nodes, not from the application.",
    "code": r"""# node-1 10:02:11 lost quorum, still accepted writes as primary (no fencing)
# node-2 10:02:41 elected itself primary, quorum of 2 of 3
# node-1 10:03:02 partition healed, still primary in its own view""",
    "lang": "bash"},
   {"text": "Confirm the mechanism: the old primary was never told it was no longer primary.",
    "code": r"""# failover was driven by a health check and a timeout
# nothing revoked node-1's ability to write, so it kept writing to its own disk""",
    "lang": "bash"},
   {"text": "Count the damage, which is the part that makes this expensive.",
    "code": r"""SELECT count(*) FROM orders WHERE created_at BETWEEN '10:02:11' AND '10:03:02';
-- 1,842 rows written on node-1, of which 611 have ids that also exist on node-2""",
    "lang": "sql"},
   {"text": "Add fencing, so the new primary cannot be promoted until the old one is unable to write.",
    "code": r"""# 1. revoke the old primary's access to the shared volume, or STONITH the node
# 2. wait for the revocation to be confirmed
# 3. only then promote the replica
# and make the promotion fail if step 1 cannot be confirmed""",
    "lang": "bash"},
   {"text": "Make the application refuse to write to a node that has lost quorum, so a split cannot silently accept traffic.",
    "code": r"""# a node that cannot reach a majority must stop accepting writes
if !cluster.HasQuorum() {
    http.Error(w, "read only: no quorum", http.StatusServiceUnavailable)
    return
}""",
    "lang": "go"}],
  "final": "A timeout-driven promotion with no fencing produced two primaries and 611 conflicting rows. Fencing was added before promotion, and nodes now refuse writes without quorum, so a partition costs availability instead of correctness."},
]

PAGE["mistakes"] = [
 {"title": "Counting instances as redundancy",
  "wrong": "Six instances across three zones, and the availability review signs off on zone tolerance without listing the shared database, the single cache and the one load balancer.",
  "right": "Write down every dependency and mark which of them is a single copy at the scope you claim to survive, then say which ones you are accepting.",
  "why": "Redundancy only helps for the failure mode it is independent of, so three zones of application around one zone of cache is a single-zone system with a bigger bill. You catch it by listing dependencies with the zones they live in and finding the ones with a count of one."},
 {"title": "Putting dependencies in the readiness check",
  "wrong": "GET /healthz/ready calls payments, inventory and search, and returns 503 if any of them is slow.",
  "right": "Readiness checks only what this instance owns, and dependency trouble becomes a degraded response in the request path.",
  "why": "A slow dependency makes every instance unready at the same moment, so the balancer removes the whole fleet and a partial degradation becomes a total outage. You catch it by watching the healthy target count during a dependency slowdown: it should not move."},
 {"title": "Promoting on a timeout without fencing",
  "wrong": "If the primary does not answer in 30 seconds, promote the replica and let the old one sort itself out when it comes back.",
  "right": "Revoke the old primary's ability to write, confirm the revocation, then promote. A node without quorum refuses writes.",
  "why": "A network partition is not a dead node, and an unfenced promotion gives you two writers accepting conflicting data that someone has to reconcile by hand. You catch it by reading the node timeline after every failover drill and looking for two nodes that both believed they were primary."},
 {"title": "Treating failover as a moment",
  "wrong": "Failover is automated, so the runbook says the outage is eleven seconds, which is the time the database took to promote.",
  "right": "Measure from the first failed user request to the last one, including DNS, connection pools, warm up and the old owner stopping writes.",
  "why": "Every layer between the user and the promoted node adds time, and the layers that add the most are the ones nobody instruments, like a resolver cache or a pool that never reconnects. You catch it by running the drill and measuring the user-visible window rather than the control plane's."},
 {"title": "Queuing instead of shedding under load",
  "wrong": "When the queue backs up, increase the timeout and add workers, because dropping requests would be a bad experience.",
  "right": "Shed early with a fast, honest error and a Retry-After, and degrade optional parts of the response so the essential ones stay fast.",
  "why": "An unbounded queue converts a load problem into a latency problem, and latency that exceeds the caller's patience is a failure that also holds the caller's threads, which spreads the outage outward. You catch it by plotting queue depth and p99 together: depth rising with p99 is the signal that shedding should already have started."},
]

PAGE["interview"] = [
 {"q": "What does three nines actually mean, and what does it cost?",
  "a": "99.9 percent is about 43 minutes of downtime a month. It is achievable with redundancy across zones, health checks and automated failover, and it does not require a second region. Four nines is about four minutes a month, which is shorter than most human response times, so it is mostly a statement about automation: automated detection, automated failover, and no manual deploys. Each nine adds cost and adds failure modes of its own, which is why the target should be chosen per service rather than for the platform."},
 {"q": "How do you decide between multi-zone and multi-region?",
  "a": "Zones share a region's low latency, so synchronous replication across zones is practical and a zone failure is survivable without changing the application. Regions are far enough apart that synchronous writes get expensive, so multi-region becomes a data ownership question. Multi-region active-passive gives disaster recovery with a recovery time in minutes and a small data loss window, and is what most teams actually need. Active-active removes the failover step and adds conflict resolution you have to build and test."},
 {"q": "Why is a readiness check that calls dependencies dangerous?",
  "a": "Because it makes every instance fail at the same time. A dependency slowdown makes all instances report unready, the balancer removes all of them, and a partial degradation becomes a total outage caused by the detection mechanism. Readiness should answer whether this instance can serve at all, using only local state. Dependency trouble belongs in the request path, as a timeout and a fallback, so one slow dependency costs one block of the page."},
 {"q": "What is split brain and how do you prevent it?",
  "a": "Split brain is two nodes both believing they are authoritative after a partition, both accepting writes that then conflict. Quorum reduces the window, because a minority cannot commit, but the dangerous case is an old primary that never learned it was replaced. Fencing prevents it: revoke the old primary's access to the shared resource, confirm it cannot write, then promote. A timeout alone is not fencing, it is a guess that the other side is dead."},
 {"q": "How would you design for graceful degradation in a checkout flow?",
  "a": "Write down the priority order before the incident: what must stay, what can be dropped, what can be stale. Then make the request carry a deadline, make optional blocks optional with their own timeout, and shed load at the edge with a fast error and a Retry-After when the system is past capacity. The test is that a dependency outage changes what the page contains, not whether it loads."},
 {"q": "What does an error budget change about how a team works?",
  "a": "It turns availability from an opinion into a constraint. If the budget is 43 minutes a month and 30 are gone, risky changes wait or ship behind a flag. It also makes the argument concrete: a feature that adds a shared dependency now has a cost in minutes, and the team can decide whether it is worth it. Without a budget, every incident review debates whether the outage mattered instead of what it spent."},
 {"q": "How do you test that a system is actually highly available?",
  "a": "By breaking it on purpose, with a hypothesis written before the drill and a rollback that is known to work. Kill an instance, then a zone, then the primary, then the dependency you claim to degrade around. Measure user-visible error rate and latency, not pod restarts. The most valuable findings are boring: a runbook with a stale IP, an alarm that never fired, a failover nobody had tried since the last migration."},
 {"q": "What is the difference between availability and reliability?",
  "a": "Availability is whether the service answers; reliability is whether the answer is right. A service returning a stale cached price to everyone is highly available and unreliable. Both matter, and they fail differently: availability failures are visible immediately, reliability failures are often found by a customer. The design response differs too, because reliability needs verification and reconciliation while availability needs redundancy and detection."},
 {"q": "When would you choose consistency over availability?",
  "a": "When a wrong answer is worse than no answer: money movements, inventory counts that decide whether you oversell, anything with a legal record. In those paths a write should fail rather than succeed twice, and a read should fail rather than return a stale balance. For a product page, the reverse holds: a slightly stale price beats an error page, so availability wins and the staleness gets a bound instead."},
 {"q": "What is the first thing you check when a service is down?",
  "a": "Whether it is one instance, one zone or all of them, because that tells you which failure class you are in. Then the dependency that every failing instance shares, which is usually the real cause. Then whether the recovery mechanism is making it worse, since health checks and retries cause a large share of total outages. The order matters: reading instance-level data first prevents the classic mistake of debugging the code when the balancer removed the fleet."},
]

PAGE["practice"] = [
 {"task": "Write the shared-failure list for one service you own: every dependency, the scope it is a single copy at, and whether you are accepting that. Then pick the one that would hurt most and either fix it or write down why it stays.",
  "good": "You can answer what failure the service survives and what it does not, in one page, without a diagram. At least one entry on the list is a dependency you had not thought of, usually DNS, the deploy pipeline or the cache."},
 {"task": "Run one failover drill with a hypothesis and measure the user-visible window from the first failed request to the last.",
  "good": "The measured window is longer than the control plane's promotion time, and you can name each layer that added time. You also found one thing in the runbook that was wrong, which is the normal result of a first drill."},
 {"task": "Break readiness on purpose: make a dependency slow for ninety seconds and watch the healthy target count and the error rate.",
  "good": "After the fix, the target count does not move and the page still loads with the affected block missing. You have the before and after numbers, and an alarm that fires on a target count drop rather than on a dependency's latency."},
]

PAGE["next"] = [
 ["Google SRE Book: embracing risk and error budgets", "https://sre.google/sre-book/embracing-risk/"],
 ["AWS Well-Architected: reliability pillar", "https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html"],
 ["etcd documentation: cluster membership and quorum", "https://etcd.io/docs/latest/op-guide/"],
 ["Kubernetes documentation: liveness, readiness and startup probes", "https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/"],
]

COMPANY = [
 {"title": "A retail platform that lost a zone and found a cache",
  "context": "A retail platform running twelve API instances across three zones, with a single cache cluster in one zone and a Postgres primary with two replicas in another. The team claimed zone tolerance in every review. A zone outage took the whole platform down for twenty two minutes, and the post incident work was mostly about the cache and about what the dashboards had been saying.",
  "flow": [
   {"step": "List the dependencies with the scope each one is a single copy at, before changing anything.",
    "code": r"""# dependency        copies   zones   single copy at
# api               12       3       -
# load balancer     1        1       region
# cache             1        1       zone      <- the gap
# postgres primary  1        1       zone      <- failover, tested monthly
# dns               1        n/a     provider"""},
   {"step": "Replicate the cache per zone and make an unavailable cache a miss rather than an error.",
    "code": r"""# client tries the local replica, then a peer, then gives up and reads the database
if v, err := cache.Get(ctx, key); err == nil { return v }
metrics.CacheFallback.Inc()
return loadFromDatabase(ctx, key)"""},
   {"step": "Make readiness local, so a dependency slowdown cannot remove the fleet.",
    "code": r"""# /healthz/ready checks the config, the DB pool and the process only
# dependencies are handled per request with a timeout and a fallback"""},
   {"step": "Add the alarm that was missing: healthy target count per service, per zone.",
    "code": r"""# alarm: healthy_targets < 2 in any zone for 60s
# alarm: healthy_targets total == 0 for 10s (this one would have fired 40 seconds before the outage)"""},
   {"step": "Re-run the zone loss as a drill, and publish the user-visible numbers next to the claim.",
    "code": r"""# zone-a drained for 15 minutes at 10% of production traffic
# error rate 0.0%   p99 610ms -> 720ms   cache hit rate 91% -> 74% for 4 minutes"""},
  ],
  "failures": [
   {"what": "The cache was a single cluster in one zone, and the application was configured to fail closed on a cache error.",
    "why": "The zone loss removed the cache, every request took the error path, and the database that could have served the traffic was healthy the whole time.",
    "fix": "Replicated the cache per zone and changed the error path to a database read, so an unavailable cache costs latency instead of availability."},
   {"what": "The readiness check called three dependencies with a two second timeout.",
    "why": "During the recovery, one dependency was slow for ninety seconds and the balancer removed every instance in the two remaining zones, extending a twenty two minute outage by nine minutes.",
    "fix": "Readiness now checks local state only, and dependency trouble degrades the response instead of removing the instance."},
   {"what": "No alarm on the number of healthy targets, only on error rate.",
    "why": "Error rate fired at the moment users were already failing, which was two minutes after the first zone's instances disappeared, so the on-call engineer started from the wrong end.",
    "fix": "Added an alarm on healthy targets per service and per zone, which fires before the error rate does."},
  ],
  "question": "Why not go multi-region after this? Because the failure we could not survive was inside one region, and a second region would have cost three times as much while leaving the cache and the readiness check exactly as they were. Fix the shared copies first, then argue about regions."},
 {"title": "A payments team that measured its own failover",
  "context": "A payments service with a Postgres primary and a hot standby, a documented failover time of thirty seconds, and an annual drill that consisted of promoting the standby and confirming it was writable. Nobody had measured what a client saw. The first time they did, the answer was eleven minutes, and the fix was not in the database at all.",
  "flow": [
   {"step": "Write the drill down as a hypothesis with a measurement, before running it.",
    "code": r"""# hypothesis: a primary failure costs less than 60 seconds of failed payments
# measure: first 5xx from the client to the last 5xx, plus the count
# rollback: promote back, restore the original primary, confirm replication"""},
   {"step": "Run it and measure from the client side, not from the control plane.",
    "code": r"""SELECT min(ts) FILTER (WHERE status >= 500) AS first_error,
       max(ts) FILTER (WHERE status >= 500) AS last_error,
       count(*) FILTER (WHERE status >= 500) AS errors
FROM request_log WHERE ts > now() - interval '30 minutes';
-- first 10:02:14   last 10:13:41   errors 84,112"""},
   {"step": "Break the window down by layer, because the database was eleven seconds of it.",
    "code": r"""# 10:02:14  primary dies
# 10:02:25  standby promoted (11s)
# 10:02:25  clients still connected to the old IP (pool, no reconnect)
# 10:05:00  DNS TTL expires, some clients resolve the new address
# 10:13:41  last client restarted and recovered"""},
   {"step": "Fix the layers that added the minutes: a proxy that follows the primary, bounded connection lifetime, and a client that reconnects on failure.",
    "code": r"""DATABASE_URL=postgres://app@db-proxy.internal:5432/payments
max_conn_lifetime: 5m
max_conn_idle_time: 60s
# and the client retries a failed connection once, with the same idempotency key"""},
   {"step": "Re-run the drill quarterly and keep the numbers next to the claim.",
    "code": r"""# drill 1: 11m27s, 84,112 failed payments
# drill 2: 38s,   1,204 failed payments
# drill 3: 41s,   1,318 failed payments   <- stable, and now a number we can defend"""},
  ],
  "failures": [
   {"what": "The documented failover time measured the promotion, not the client.",
    "why": "The standby was promoted in eleven seconds, and clients spent another eleven minutes holding connections to an address that no longer existed, so the documented number was wrong by a factor of sixty.",
    "fix": "Measure from the first failed request to the last, in every drill, and put the client-side number in the runbook."},
   {"what": "Connection pools had no maximum lifetime, and the driver resolved the hostname once at startup.",
    "why": "Even after DNS updated, long-lived connections kept the dead address alive, so instances that had been running longest were the ones that stayed broken longest.",
    "fix": "Bounded the connection lifetime, put a proxy in front of the primary, and made the client retry a failed connection once."},
   {"what": "The drill promoted the standby and stopped there.",
    "why": "It never tested the client path, never ran real traffic against the new primary, and never checked that writes were going to the right node, so it proved a component worked rather than proving the service did.",
    "fix": "Drills now run with production-shaped traffic through the real client path, and the pass condition is a user-visible number, not a database status."},
  ],
  "question": "How do you keep the drill honest? By keeping the numbers from every run in one table and reading them in the review, including the ones that got worse. A drill that always passes is either a very good system or a drill that stopped testing anything."},
]

PROJECTS = [
 {"title": "A failure list and one real failover drill",
  "brief": "Take a service you can run, write down every dependency and the scope at which it is a single copy, then kill the primary and measure the user-visible outage from the first failed request to the last. The deliverable is a number and a list, not a diagram.",
  "time": "An evening",
  "stack": "Any service with a database, a load balancer, and a way to inject failure (docker, a local cluster, or a staging environment)",
  "steps": [
   {"text": "Write the dependency list with the failure each one is independent of.",
    "code": r"""# dependency, copies, zones, single copy at, accepted?
# api, 3, 3, -, -
# db primary, 1, 1, zone, no (failover tested monthly)
# cache, 1, 1, zone, yes, documented"""},
   {"text": "Write the hypothesis and the measurement before you break anything.",
    "code": r"""# hypothesis: killing the primary costs under 60s of failed requests
# measure: first 5xx to last 5xx, and the count
# rollback: restart the primary, confirm replication caught up"""},
   {"text": "Kill it and measure from the client, not the control plane.",
    "code": r"""SELECT min(ts) FILTER (WHERE status>=500), max(ts) FILTER (WHERE status>=500),
       count(*) FILTER (WHERE status>=500) FROM request_log WHERE ts > now() - interval '20 min';"""},
   {"text": "Fix the largest layer in the window, then run the same drill again.",
    "code": r"""# usually: connection pool lifetime, DNS caching, or a missing retry on connect"""},
  ],
  "done": ["A dependency list that names at least one shared copy you had not thought of",
           "A measured outage window before and after one fix",
           "A rollback you actually used, or confirmed you could use",
           "A note on what the dashboard showed while the service was failing"],
  "learn": "The gap between the control plane's failover time and the user's experience is where most of the outage lives, and you only find it by measuring the client."},
 {"title": "Readiness that survives a slow dependency",
  "brief": "Build a small service with a health check that calls a dependency, watch it remove the whole fleet when that dependency slows down, then fix it so a slow dependency costs a block of the page instead of the service.",
  "time": "An evening",
  "stack": "Any two small services, a load balancer or a proxy, and a way to add latency",
  "steps": [
   {"text": "Write the naive version and watch it fail.",
    "code": r"""GET /healthz/ready -> 503 if any of three dependencies errors or exceeds 2s
# add 2s latency to one dependency, and the balancer removes every instance"""},
   {"text": "Record the cascade, because the numbers are the argument.",
    "code": r"""# healthy targets 6 -> 0 in 30 seconds, error rate 0 -> 100%"""},
   {"text": "Make readiness local and move the dependency into the request path with a timeout and a fallback.",
    "code": r"""recs, err := recs.Get(ctx, id); if err != nil { renderWithoutBlock() }"""},
   {"text": "Repeat the injection and compare.",
    "code": r"""# healthy targets 6 -> 6, error rate 0%, p99 +90ms, one block missing"""},
  ],
  "done": ["The before and after numbers for healthy targets and error rate",
           "A readiness endpoint that touches no network",
           "A fallback path that is tested, not assumed",
           "An alarm on healthy target count, which fires before the error rate does"],
  "learn": "Detection is part of the system, and a health check that asks about someone else's dependency is a way to convert a degradation into an outage."},
 {"title": "Shedding load on purpose",
  "brief": "Put a service under more load than it can take, watch it collapse with an unbounded queue, then add a priority order, an edge shed and a travelling deadline until it degrades predictably instead.",
  "time": "An evening or two",
  "stack": "Any HTTP service, a load generator (hey, k6, ab), and a metric store",
  "steps": [
   {"text": "Establish the failure: ramp load past capacity with no limits and record latency and error rate.",
    "code": r"""# 0 -> 4,000 rps in 10 minutes, no timeout, unbounded queue
# p99 climbs to 30s, errors stay at 0, and every client thread is parked"""},
   {"text": "Write the priority order before adding the fix.",
    "code": r"""# keep: login, checkout, callbacks
# degrade: product page without recommendations
# shed: analytics, exports, image resizing"""},
   {"text": "Add an edge shed with a fast error and a Retry-After, plus a deadline that travels.",
    "code": r"""if inflight > 800 { w.Header().Set("Retry-After","2"); http.Error(w,"busy",503); return }
ctx, cancel := context.WithTimeout(r.Context(), 250*time.Millisecond)"""},
   {"text": "Re-run the same ramp and compare the shape of the curve.",
    "code": r"""# before: p99 30s, error rate 0, throughput flat at saturation
# after:  p99 380ms for accepted work, 12% shed with 503, throughput at capacity"""},
  ],
  "done": ["The same ramp run before and after, with both curves on one chart",
           "A shed decision that happens at the edge, in microseconds, not in the handler",
           "A degraded response that still returns 200 for the essential part",
           "A Retry-After that clients actually honour, verified with a client you control"],
  "learn": "Queuing under overload turns a capacity problem into a latency problem and spreads it to callers. Shedding early keeps the accepted work fast, which is what users experience as the service staying up."},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "debugging", "practical",
 "fundamentals", "practical", "system design", "debugging",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "Health checks that lie": {
  "svg": chain([
   {"t": "User request", "s": "arrives at the balancer with a budget", "f": "fails here: the balancer has no targets left because detection removed them all"},
   {"t": "Balancer", "s": "picks a target that reports ready", "f": "fails here: readiness is a fleet-wide signal, so the whole fleet leaves the pool together"},
   {"t": "Readiness check", "s": "asks this instance whether it can serve", "f": "fails here: it calls a dependency, so the dependency's latency becomes this instance's answer"},
   {"t": "Slow dependency", "s": "takes two seconds instead of forty milliseconds", "f": "fails here: it is the trigger, not the cause, and the outage outlives it by minutes"},
   {"t": "Removal from pool", "s": "the instance stops receiving traffic", "f": "fails here: with every instance removed, a degradation becomes a total outage"},
   {"t": "Recovery", "s": "instances return when the check passes again", "f": "fails here: the outage lasts as long as the check keeps failing, which is longer than the dependency's slowdown"},
  ]),
  "caption": "How a health check turns one slow dependency into a full outage, and where to break the chain.",
  "steps": steps(
   ("User request", "arrives at the edge with a deadline it can afford to wait", "a request and a budget of a few hundred milliseconds", "if there are no healthy targets left, the request is refused at the edge and the user sees an outage that the application never caused"),
   ("Balancer", "chooses a target from the pool of instances reporting ready", "the request, and a health state per target", "the pool is a shared view, so a signal that is wrong about all instances at once removes all of them at once"),
   ("Readiness check", "answers whether this instance can serve right now", "a 200 or a 503, plus the reason", "a check that calls a dependency reports on that dependency's health, so one slow service makes every instance look broken"),
   ("Slow dependency", "adds latency to calls it receives", "slow responses, and timeouts at the caller", "the slowdown is transient, but the removal it triggers is not, so the outage is defined by the check interval and not by the dependency"),
   ("Removal from pool", "takes the instance out of rotation", "no traffic to that instance until it reports ready", "when every instance is removed there is nowhere to send traffic, and a partial degradation becomes total, caused entirely by the detection mechanism"),
   ("Recovery", "returns instances as the check passes again", "a healthy target count that climbs back", "recovery time is set by the check interval and the number of consecutive successes required, which is why the site stayed down after the dependency was fine"),
  ),
 },
 "Failover: what moves and how long it takes": {
  "svg": chain([
   {"t": "Failure", "s": "the primary stops answering, and nobody knows yet", "f": "fails here: the first requests fail before anything has noticed"},
   {"t": "Detection", "s": "health checks fail three times in a row", "f": "fails here: too aggressive and a blip triggers a failover, too slow and users wait"},
   {"t": "Promotion", "s": "the standby becomes primary", "f": "fails here: promotion without fencing gives you two writers"},
   {"t": "Redirect", "s": "clients find the new primary", "f": "fails here: cached DNS and long lived connections keep pointing at the old address"},
   {"t": "Warm up", "s": "the new primary fills its caches and pools", "f": "fails here: cold caches turn a fast recovery into a slow ten minutes"},
   {"t": "Last client recovers", "s": "the outage actually ends here", "f": "fails here: this is the number nobody measures, and it is usually the largest"},
  ]),
  "caption": "Six steps between a dead primary and a working service, and the one that decides the real outage length.",
  "steps": steps(
   ("Failure", "stops the primary from answering at all", "nothing, which is the problem", "requests fail from this instant, and every second until detection completes is downtime that no failover mechanism can remove"),
   ("Detection", "decides that the primary is gone rather than slow", "failed health checks, counted over an interval", "too aggressive a threshold fails over on a latency blip and creates two primaries, too slow a threshold spends the whole error budget waiting"),
   ("Promotion", "makes the standby the new primary", "a new leader, and a point in the replication stream", "without fencing the old primary may still accept writes, and the conflict is discovered later by whoever reconciles the data"),
   ("Redirect", "points clients at the new primary", "a DNS change, a proxy update, or a new connection", "cached resolvers and pools that never recycle keep clients on the dead address, which is where minutes rather than seconds are lost"),
   ("Warm up", "fills the caches and connection pools the primary needs", "warm buffers, and a working set in memory", "a cold primary serves from disk with an empty cache, so the first minutes after failover are the slowest the service will ever be"),
   ("Last client recovers", "is the moment the user-visible outage ends", "the last failed request, and the first clean minute", "this is the number to put in the runbook, because the control plane's promotion time understates the outage by an order of magnitude"),
  ),
 },
}}

VIDEOS = {
 "The arithmetic of nines and the error budget": {
  "id": "LkuunG_GBfs", "title": "Error Budgets Explained: Balancing Reliability and Feature Velocity",
  "channel": "Harness", "length": "4:04", "views": "1.8K",
  "why": "Four minutes on what an error budget is for, which is the part most explanations skip: it is a way to decide when to slow down, not a percentage on a dashboard. Small channel at 1.8K views, and still the clearest short version here."},
 "Redundancy is not independence": {
  "id": "USCCqS9MbHs", "title": "High Availability | Eliminate Single Points of Failure | System Design Concepts for Beginners",
  "channel": "Shiran Afergan", "length": "10:59", "views": "17.5K",
  "why": "Eleven minutes on finding single points of failure, which is the exercise this concept is really about. It walks through the dependencies people forget, including the load balancer and the database, rather than just adding instances."},
 "Health checks that lie": {
  "id": "rRaUdTQAeZY", "title": "What is readiness and liveness probe in Kubernetes? Just in 6 minutes",
  "channel": "SKSecOps", "length": "5:45", "views": "5.7K",
  "why": "A short, concrete explanation of the difference between liveness and readiness, which is the distinction that prevents the fleet-wide removal this concept describes. Watch it for the semantics, then read this page for what to put inside each check."},
 "Failover: what moves and how long it takes": {
  "id": "EZb0jMhP5as", "title": "Connection Pooling Explained for System Design Interviews",
  "channel": "System Design Lab", "length": "18:28", "views": "53K",
  "why": "Not a failover video, and it is here for the mechanism that decides most failover times: connection pools that hold a dead address and never re-resolve. Eighteen minutes on pooling, which is where the minutes are lost."},
 "Quorum and split brain": {
  "id": "g6oa7ggiWrs", "title": "Split-Brain Resolution in Distributed Systems: Fencing & Quorum Explained",
  "channel": "CodeLucky", "length": "5:12", "views": "650",
  "why": "Five minutes that actually cover fencing, which is the part most split brain explanations leave out. Small channel at 650 views, so treat it as a clear summary rather than a reference."},
 "Graceful degradation and load shedding": {
  "id": "mrICvj3eMsM", "title": "Ep. 28: Load Shedding Explained in About 22 Minutes",
  "channel": "Systemic Stack English", "length": "21:07", "views": "249",
  "why": "Twenty minutes on load shedding as a deliberate decision rather than a side effect of a timeout, including how to choose what to drop. Very small channel at 249 views, and the only one here that treats shedding as a design choice."},
 "Multi-zone and multi-region: what you actually get": {
  "id": "Pr5B2lQnOGs", "title": "Active-Active vs Active-Passive Load Balancer | High Availability in System Design",
  "channel": "Backend With Sushil", "length": "13:11", "views": "841",
  "why": "Thirteen minutes on the active-active versus active-passive decision, which is the same argument as multi-region done properly, at the load balancer level where you can see the failure modes. Small channel at 841 views."},
 "Proving it: game days and fault injection": {
  "id": "1M3m4EwtXb4", "title": "GameDays: Practice Thoughtful Chaos Engineering - Ho Ming Li - GOTO 2018",
  "channel": "GOTO Conferences", "length": "44:40", "views": "1.8K",
  "why": "Forty four minutes on running game days as a practice rather than a stunt: the hypothesis, the blast radius, the rollback, and what teams learn from the drills that go wrong. The best long watch here by a wide margin."},
}
