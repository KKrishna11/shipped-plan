# -*- coding: utf-8 -*-
"""Deep page: High availability."""

PAGE = {
    'title': 'High Availability',
    'standfirst': 'Availability is not a property you buy, it is a number you measure and a set of failures you have decided to survive. Most outages are not caused by the thing that broke, they are caused by the recovery: a health check that removed every instance, a failover that took forty minutes, a retry that turned a slow dependency into a dead one. This page is about the arithmetic and the mechanics.',
    'what': {
     'plain': 'High availability means the service keeps answering while parts of it are broken. It is achieved with redundancy, which needs independence to be worth anything, and with failure detection, which needs to be right about what broken means. The number you are aiming for decides the design: three nines is 43 minutes of downtime a month, four nines is 4 minutes, and five nines means you cannot deploy by hand and cannot recover by hand either. Every nine costs money and adds a failure mode of its own.',
     'picture': 'A service runs six instances behind a load balancer. A dependency gets slow, so a deep health check starts timing out, so the balancer removes all six at once, so the service is down even though every instance was alive and could have served a degraded response. The outage lasted nine minutes and the trigger was a health check doing exactly what it was configured to do. Nothing in the architecture diagram predicted it.',
     'aside': 'The useful question is never how available is this, it is which failure are we paying to survive and which are we accepting. A team that has not written that down has an availability target it cannot meet and an incident review that argues about the wrong thing.',
    },
    'why': {
     'problem': 'A service that is down costs money directly: a checkout that cannot take payments, a login that cannot authenticate, a queue that cannot drain. It also costs trust that is slower to recover than the system. For anything with a paying customer on the other end, a single instance with a restart policy is not a design, it is a hope.',
     'before': 'Before cloud infrastructure, availability came from big machines and a standby, and failover was a person with a runbook. The change came when instances became cheap and replaceable: if a machine can be replaced in two minutes, redundancy is a scheduling decision rather than a purchase, and the interesting problems moved from hardware to detection and coordination.',
     'aside': 'Availability and reliability are different words that get used interchangeably. Availability is whether the service answers; reliability is whether the answer is right. A service that returns a stale cached price for everyone is highly available and not reliable, and the incident review should say which one broke.',
    },
    'concepts': [
     {
      'name': 'The arithmetic of nines and the error budget',
      'body': 'Availability is a ratio with a window attached: successful requests over total requests, measured over a month or a quarter, and the nines only mean something once the window is stated. Three nines is 43 minutes of downtime a month; four is 4 minutes 22; five is 26 seconds. The number is not a target to admire, it is a budget to spend, which is the whole point of an error budget: if the SLO is 99.9 percent, then 0.1 percent of the window is yours to spend on deploys, experiments and the risk that comes with them. Spend it deliberately and the team can move fast without an argument; spend it by accident and the argument happens after the incident. Two things follow. The measurement has to be at the user boundary, because a service that is up but returning errors is not available, and a health check is not a user. And the budget has to be visible, because a number nobody looks at cannot govern anything.',
      'code': '''-- the SLO, computed from real requests rather than from uptime pings
WITH window AS (
  SELECT TIMESTAMP '2026-02-01 00:00:00' AS start_ts,
         TIMESTAMP '2026-03-01 00:00:00' AS end_ts,
         0.999 AS target                    -- three nines: 43m of budget a month
)
SELECT COUNT(*) FILTER (WHERE status < 500)::numeric / COUNT(*) AS sli,
       w.target,
       (1 - w.target) * COUNT(*) AS error_budget_requests,
       COUNT(*) FILTER (WHERE status >= 500) AS burned,
       ROUND(100 * COUNT(*) FILTER (WHERE status >= 500)
             / NULLIF((1 - w.target) * COUNT(*), 0), 1) AS budget_used_pct
  FROM requests, window w
 WHERE ts >= w.start_ts AND ts < w.end_ts
 GROUP BY w.target;

-- 0.1% of a million requests is 1,000 failures. the budget is spent, not saved:
-- deploys, experiments and risky changes come out of it, which is why the number
-- belongs on a dashboard next to the deploy markers.''',
      'lang': 'sql',
     },
     {
      'name': 'Redundancy is not independence',
      'body': 'Two servers are redundant; they are only highly available if they fail independently. The classic failure is two replicas behind one load balancer, both in the same rack, on the same power feed, with the same configuration deployed from the same pipeline at the same second: one switch, one deploy or one bad config takes both down. Independence is a property of the whole chain, and the chain includes things people forget: the DNS provider, the certificate authority, the shared database, the single NAT gateway, the config service, and the deploy pipeline itself. The test is to ask, for each component, what else fails when it fails, and to keep asking until the answers stop being interesting. Where true independence is expensive, the honest answer is a documented single point of failure with a recovery plan, rather than a diagram that claims redundancy the system does not have.',
      'code': '''-- find the shared parents: things every instance depends on, in one place
WITH deps AS (
  SELECT instance_id, 'zone' AS kind, zone AS ref FROM instances
  UNION ALL SELECT instance_id, 'rack', rack FROM instances
  UNION ALL SELECT instance_id, 'nat_gateway', nat_gateway_id FROM instances
  UNION ALL SELECT instance_id, 'config_version', config_version FROM instances
)
SELECT kind, ref, COUNT(*) AS instances_dependent
  FROM deps
 GROUP BY kind, ref
HAVING COUNT(*) > 1
 ORDER BY instances_dependent DESC;

-- one nat_gateway with 24 instances behind it is a single point of failure that
-- the redundancy diagram does not show. the query is the diagram that matters.

-- and the same idea for the deploy pipeline: if both replicas take the config from
-- one rollout at one second, the deploy is a correlated failure, not a rolling one.''',
      'lang': 'sql',
     },
     {
      'name': 'Health checks that lie',
      'body': 'A health check answers the question you asked it, which is usually "is this process running", not "can this process serve traffic". The gap between those two is where outages live: a process that is up but has lost its database connection passes a TCP check, a process that is up but has a full connection pool passes a shallow check, and a process that is up but is serving stale data from a broken cache passes both. The fix is two endpoints with different jobs. Liveness answers whether the process should be restarted, and must not depend on anything external, because a database outage should not restart every pod. Readiness answers whether this instance should receive traffic, and must check the dependencies it needs to serve, cheaply and with a timeout. Two more details: the check must fail fast and start failing before shutdown, so the load balancer drains rather than drops; and a check that runs a real query on every poll is a load source, so cache the result for a few seconds.',
      'code': '''#!/bin/sh
# readiness: can this instance serve traffic right now, cheaply
set -eu

fail() { echo "not ready: $1"; exit 1; }

# the database has to answer inside the timeout, or we are not ready
pg_isready -h "$DB_HOST" -p 5432 -t 2 >/dev/null 2>&1 || fail "database"

# the process must have finished its startup work
[ -f /tmp/app-ready ] || fail "startup incomplete"

# a drain file is written on SIGTERM, before the server stops accepting
[ -f /tmp/app-draining ] && fail "draining"

echo "ready"
exit 0

# and liveness is deliberately stupid: the process exists and the event loop turns
#   curl -fsS --max-time 1 http://127.0.0.1:8080/healthz || exit 1
# a liveness probe that checks the database restarts every pod during a database
# incident, which turns a degraded service into a dead one.''',
      'lang': 'bash',
     },
     {
      'name': 'Failover: what moves and how long it takes',
      'body': 'Failover is three questions and most plans answer only the first. What moves: the traffic, the writable database role, a DNS record, a leader lease. How it is detected: a health check, a consensus round, a human. And how long it takes end to end, which is detection plus decision plus the actual switch plus the time for clients to notice. That last part is where the estimate goes wrong: a DNS failover with a 60-second TTL and resolvers that ignore it can take minutes, while a load balancer draining a dead target takes seconds. Two rules make a plan honest. Prefer the mechanism with the shortest and most predictable time, which usually means a proxy or a service discovery layer rather than DNS. And rehearse it, because a failover that has never run is a design, not a capability, and the first real run is during the incident.',
      'code': '''#!/bin/sh
# a rehearsed failover: detect, promote, redirect, verify, record the time
set -eu
start=$(date +%s)

# 1. detect: the primary has been unreachable for three consecutive checks
for i in 1 2 3; do
  pg_isready -h "$PRIMARY" -t 2 || true
  sleep 2
done

# 2. promote: the replica with the highest replay LSN takes over
psql -h "$REPLICA" -c "SELECT pg_promote();" >/dev/null

# 3. redirect: the writer endpoint, not a hostname baked into the app
psql -h "$PROXY" -c "UPDATE routing SET primary = '$REPLICA' WHERE role = 'primary';" >/dev/null

# 4. verify: a write and a read through the proxy, which is what the app does
psql -h "$PROXY" -c "INSERT INTO failover_probe (at) VALUES (now());" >/dev/null
psql -h "$PROXY" -c "SELECT count(*) FROM failover_probe;" >/dev/null

# 5. record it: the number that matters is time from detection to first good write
echo "failover completed in $(( $(date +%s) - start ))s" | tee -a /var/log/failover.log''',
      'lang': 'bash',
     },
     {
      'name': 'Quorum and split brain',
      'body': 'A quorum is the rule that stops two halves of a cluster from both believing they are in charge: a decision needs a majority, so only one side of a partition can make one. The arithmetic is the whole design. Five nodes tolerate two failures and need three to decide; three nodes tolerate one and need two; two nodes tolerate none, because losing either leaves one node and one is not a majority of two. That is why even numbers are a bad idea for a voting cluster: they add a machine without adding a failure they can survive. Split brain is what happens without the rule, or with it plus a stale leader that has not noticed it was deposed, and the fix for the second case is fencing: every leader carries a monotonic token and the resource rejects a lower one. A lease is only a lock if the thing it protects checks the token, because a paused process can wake up after its lease expired and still believe it owns the resource.',
      'code': '''#!/bin/sh
# the quorum arithmetic, and why an even cluster is a mistake
set -eu

for n in 1 2 3 4 5 6 7; do
  quorum=$(( n / 2 + 1 ))
  tolerated=$(( n - quorum ))
  echo "nodes=$n quorum=$quorum survives=$tolerated failures"
done

# nodes=1 quorum=1 survives=0
# nodes=2 quorum=2 survives=0   <- no better than one node
# nodes=3 quorum=2 survives=1
# nodes=4 quorum=3 survives=1   <- the same as three, for more money
# nodes=5 quorum=3 survives=2

# and the fencing token that makes a deposed leader harmless
psql -h "$STORE" -c "
  UPDATE leases
     SET holder = 'node-2', token = token + 1
   WHERE resource = 'orders-primary' AND token = $CURRENT_TOKEN;"

# a write from the old leader carries its old token and is refused:
#   UPDATE orders SET status = 'paid'
#    WHERE id = 4471
#      AND $LEADER_TOKEN >= (SELECT token FROM leases WHERE resource = 'orders-primary');''',
      'lang': 'bash',
     },
     {
      'name': 'Graceful degradation and load shedding',
      'body': 'A highly available system is not one that never fails; it is one that fails in a chosen order. Degradation is deciding, in advance, which features are optional: recommendations, personalised ranking, a live inventory count, the avatar service. When capacity is short, those go first and the checkout path keeps its resources. Load shedding is the mechanism: a bounded queue, an admission check that returns 429 with a retry hint, a per-route cost so an expensive search cannot consume the budget a payment needs, and a timeout budget passed down so no request outlives its usefulness. Two properties make it work in an incident. The decision must be automatic, because the person who would decide is asleep. And the degraded state must be visible, both to the user, who should see a simpler page rather than an error, and to the operator, who should see a metric that says shedding is active rather than inferring it from latency.',
      'code': '''package main

import (
	"errors"
	"sync/atomic"
)

var ErrShed = errors.New("shed: over capacity")

// one budget per route class, so search cannot starve payments
type Limiter struct {
	capacity int64
	inFlight int64
}

func (l *Limiter) Acquire() error {
	if atomic.AddInt64(&l.inFlight, 1) > l.capacity {
		atomic.AddInt64(&l.inFlight, -1)
		return ErrShed
	}
	return nil
}

func (l *Limiter) Release() { atomic.AddInt64(&l.inFlight, -1) }

var (
	payments = &Limiter{capacity: 50}
	search   = &Limiter{capacity: 10}   // sheds first, and that is the design
)

func handleSearch(fn func() error) error {
	if err := search.Acquire(); err != nil {
		return err // the caller renders the simpler page, not an error
	}
	defer search.Release()
	return fn()
}

// the metric that makes shedding visible, rather than something you infer from latency:
//   shed_total{route="search"} rising while latency stays flat is the system working.''',
      'lang': 'go',
     },
     {
      'name': 'Multi-zone and multi-region: what you actually get',
      'body': 'Multi-zone and multi-region are different products and the price difference is an order of magnitude. Multi-zone puts replicas in separate data centres inside one region: it survives the loss of a building, a power feed or a network segment, the latency between zones is a millisecond or two, and the database can stay synchronous, so you keep strong consistency and a small failover window. Multi-region puts replicas hundreds of milliseconds apart: it survives the loss of a region, but synchronous replication across that distance makes every write slow, so the design becomes asynchronous replication, conflict handling, and a decision about what a user sees when the regions disagree. Most systems need multi-zone and call it high availability, and multi-region only when a regulator, a latency requirement or a real regional outage history demands it. The question to ask before paying for multi-region: what is the cost of the region being down for an hour, against the cost of running two of everything and the complexity of the data model that follows.',
      'code': '''-- what you actually get, in numbers, per topology
WITH topologies AS (
  SELECT 'single-zone'    AS topology, 0 AS zones, 0.0 AS write_latency_ms, false AS sync_replication
  UNION ALL SELECT 'multi-zone',    3, 2.0,   true
  UNION ALL SELECT 'multi-region',  6, 90.0,  false
)
SELECT topology, zones, write_latency_ms, sync_replication,
       CASE topology
         WHEN 'single-zone'   THEN 'survives a process, not a building'
         WHEN 'multi-zone'    THEN 'survives a zone; strong consistency stays possible'
         WHEN 'multi-region'  THEN 'survives a region; needs async replication and conflict rules'
       END AS what_it_buys
  FROM topologies;

-- the decision is a comparison, not a preference:
--   cost of one hour of regional downtime * expected hours per year
--     vs the extra infrastructure and the engineering cost of eventual consistency
-- most services need the middle row and buy the last one.''',
      'lang': 'sql',
     },
     {
      'name': 'Proving it: game days and fault injection',
      'body': 'An availability design that has never been tested is a hypothesis. A game day is the test: pick a failure, inject it in a controlled window, watch what the system and the humans do, and write down the difference between the plan and the behaviour. The failures worth injecting, in order: kill an instance of the service, kill a dependency, add latency to a dependency, exhaust a connection pool, expire a certificate in staging, and lose a zone if the budget allows. The rules that make it useful rather than destructive: inject in production if you can, because staging never has the real traffic shape, but start small and always have a kill switch; announce it to the on-call so the exercise measures the system rather than the surprise; and record the timeline, including how long it took a human to notice, which is usually the longest part. The output is a list of fixes, not a report: the alert that did not fire, the runbook step that was wrong, the dashboard panel that was missing.',
      'code': r'''#!/bin/sh
# a game day: one failure, one window, a kill switch, and a timeline
set -eu
DURATION=${DURATION:-300}

echo "$(date -Is) injecting: kill one checkout instance" >> /var/log/gameday.log
trap 'echo "$(date -Is) aborting" >> /var/log/gameday.log; kubectl rollout undo deploy/checkout' INT TERM

kubectl delete pod -l app=checkout --field-selector=status.phase=Running --grace-period=0 --force

# what to watch while it is broken, in this order
watch -n 5 'kubectl get pods -l app=checkout; \
            curl -s -o /dev/null -w "checkout %{http_code} %{time_total}s\n" https://shop.example.com/checkout'

sleep "$DURATION"
echo "$(date -Is) done; expected: no user-visible errors, one alert, no page" >> /var/log/gameday.log

# the findings that matter, written down afterwards:
#   - time to detection (was there an alert, or did a human notice?)
#   - time to mitigation (did the runbook help, or was it wrong?)
#   - what the dashboard did not show
# each becomes a ticket, or the game day was theatre.''',
      'lang': 'bash',
     },
     {
      'name': 'Single points of failure: finding them before they find you',
      'body': 'A single point of failure is anything whose loss takes the service down, and the ones that hurt are rarely the servers. The list to walk, in the order teams usually forget: the database primary, the connection pooler, the cache, the DNS provider, the certificate and its renewal job, the message broker, the identity provider, the config service, the deploy pipeline, the one NAT gateway, the one availability zone that everything happens to be in, and the person who is the only one who knows how to run the restore. Two methods find them without a diagram. Trace every request path and mark each hop that has no alternative, which is a whiteboard exercise that takes an hour and finds most of them. And read the incident history for the last year: every incident that took the whole service down was, by definition, a single point of failure that had not been found yet. The output is a list with a decision per item, which is either redundancy, a documented recovery time, or an accepted risk with a name next to it.',
      'code': '''-- the dependencies each service has, and whether any of them is unique to it
WITH deps AS (
  SELECT s.name AS service, d.kind, d.ref
    FROM services s
    JOIN service_dependencies d ON d.service_id = s.id
)
SELECT kind, ref,
       COUNT(DISTINCT service) AS services_affected,
       STRING_AGG(DISTINCT service, ', ' ORDER BY service) AS who
  FROM deps
 GROUP BY kind, ref
 ORDER BY services_affected DESC;

-- every row with services_affected > 1 is a shared failure domain:
--   dns        route53-zone-1        14 services
--   database   orders-primary         9 services
--   nat        nat-1                  24 services
--   identity   idp.example.com        31 services
--
-- the decision per row: make it redundant, or write down its recovery time and
-- accept it. a row with no decision is the incident you have not had yet.''',
      'lang': 'sql',
     },
     {
      'name': 'Replication lag: the invisible half of a failover',
      'body': "A replica is always behind, by however long it takes a write to travel and be applied, and that number is not a constant: it is milliseconds when idle and minutes when a bulk job is running, a replica is rebuilding, or the network between zones is degraded. Three things follow. A read from a replica can return data that is older than what the user just wrote, which is the read-your-writes problem and needs a session fix rather than a hope. A failover to a lagging replica loses the writes it had not applied, which is why the failover procedure has to check the replay position before promoting, and why an asynchronous replica is not a backup. And the lag has to be a metric with an alert, because the failure mode is silent: the replica is up, healthy, and useless. The measure is the gap between the primary's write position and the replica's replay position, in seconds of apply time rather than in bytes, because seconds is what a user experiences.",
      'code': '''-- lag as the user experiences it: seconds of apply time, per replica
SELECT client_addr,
       state,
       pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn) AS bytes_behind,
       EXTRACT(EPOCH FROM (now() - reply_time))           AS seconds_since_reply,
       replay_lag
  FROM pg_stat_replication
 ORDER BY seconds_since_reply DESC NULLS LAST;

-- the guard before promoting a replica in a failover: how much would we lose?
--   if bytes_behind > 0, those writes exist only on the dead primary.
--   that number belongs in the failover log, next to the time it took.

-- and the read-your-writes fix at the application layer:
--   after a write, route this session's reads to the primary for N seconds,
--   or pass the write's LSN and have the replica wait until it has replayed it.''',
      'lang': 'sql',
     },
     {
      'name': 'Circuit breaking: the dependency that takes you with it',
      'body': "A slow dependency is worse than a dead one, because a dead one fails fast while a slow one holds your threads until your own service stops answering. A circuit breaker contains that: after a threshold of failures it opens and returns an error immediately, then lets a few probes through after a cooldown and closes if they succeed. The details that make it work rather than become another outage. It has to be per dependency and per instance, because one shared breaker turns a single slow dependency into a global stop. The fallback has to be a real answer, a cached value or a simpler page, not an exception with a nicer message. And the state has to be a metric, because an open breaker is a fact about a dependency that belongs on a dashboard. A bulkhead is the other half: separate pools or semaphores per dependency, so the slow one cannot consume the connections the checkout path needs. Together they turn one dependency's bad day into a degraded feature rather than a dead service.",
      'code': '''package main

import (
	"errors"
	"sync"
	"time"
)

type Breaker struct {
	mu        sync.Mutex
	failures  int
	threshold int
	cooldown  time.Duration
	openedAt  time.Time
}

var ErrOpen = errors.New("circuit open")

func (b *Breaker) state() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	if b.openedAt.IsZero() {
		return "closed"
	}
	if time.Since(b.openedAt) < b.cooldown {
		return "open"
	}
	return "half_open" // one probe allowed through
}

func (b *Breaker) Call(fn func() (string, error), fallback func() string) (string, error) {
	if b.state() == "open" {
		return fallback(), ErrOpen // fail fast: do not hold a thread
	}
	out, err := fn()
	b.mu.Lock()
	defer b.mu.Unlock()
	if err != nil {
		b.failures++
		if b.failures >= b.threshold {
			b.openedAt = time.Now()
		}
		return fallback(), err
	}
	b.failures = 0
	b.openedAt = time.Time{}
	return out, nil
}

// one breaker per dependency, and a semaphore per dependency as the bulkhead,
// so a slow recommendation service cannot take the connections checkout needs.''',
      'lang': 'go',
     },
     {
      'name': 'Capacity headroom: the number that decides whether a zone loss is survivable',
      'body': 'High availability has a capacity requirement that is easy to miss: if the system runs at 90 percent utilisation and a zone disappears, the remaining zones cannot absorb the load, and the failover succeeds at the infrastructure level while the service falls over at the traffic level. The number to design for is headroom: capacity that is deliberately idle, sized to the largest failure you intend to survive. Lose one of three zones and the remaining two need to carry 150 percent of their normal load, so the steady state has to sit at about two thirds of the total. The same arithmetic applies to a rolling deploy, a batch job that shares the cluster, and a traffic spike on a sale day. Three practices keep it honest: measure saturation rather than average utilisation, because the queue is what hurts and the average hides it; load test at the headroom number rather than at the current peak, so the claim is tested; and make the headroom explicit in the capacity plan, because an unused 30 percent looks like waste to anyone who has not read the failure model.',
      'code': '''#!/bin/sh
# can the remaining zones carry the load if one is lost?
set -eu

total_rps=12000          # current peak, all zones
zones=3
per_zone_capacity=7000   # measured, not assumed

surviving=$(( zones - 1 ))
needed_per_zone=$(( total_rps / surviving ))
headroom_pct=$(( 100 * (per_zone_capacity - needed_per_zone) / per_zone_capacity ))

echo "if one of $zones zones is lost:"
echo "  $needed_per_zone rps per surviving zone"
echo "  $per_zone_capacity rps capacity each"
echo "  $headroom_pct% headroom left"

if [ "$needed_per_zone" -gt "$per_zone_capacity" ]; then
  echo "FAIL: a single zone loss saturates the rest. add capacity or shed load by design."
  exit 1
fi

# the same arithmetic for a rolling deploy, where a third of the fleet is out,
# and for the batch job that shares the cluster on the first of the month.
# load test at needed_per_zone, not at total_rps: the claim is about the failure case.''',
      'lang': 'bash',
     },
     {
      'name': 'Monitoring and alerting for availability',
      'body': 'Availability is monitored from the outside in, and the order matters. First a synthetic check that performs the user\'s journey from a location you do not control, because it catches DNS, TLS and routing problems that every internal health check passes. Then the SLO burn rate, computed from real requests, because that is the number that decides whether the month is going badly. Then the saturation signals, queue depth and latency at the dependency, which are the leading indicators that let you act before the burn. Alerts follow the same order: page on the burn rate and on the synthetic failing, ticket on saturation trends, and never page on a single host metric. Two properties decide whether anyone trusts it: every alert has a runbook and an owner, and the alert fires on a symptom the user would recognise rather than on a cause that might be harmless. A page that says "CPU high" is a page that teaches the rotation to ignore pages.',
      'code': r'''#!/bin/sh
# the three checks that cover availability, in the order they should alert
set -eu

# 1. the user journey, from outside the network
status=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 https://shop.example.com/checkout)
echo "synthetic_checkout_http{code=\"$status\"} 1"

# 2. the SLO burn rate over the last hour, from real requests
burn=$(curl -s "http://prometheus:9090/api/v1/query" \
  --data-urlencode 'query=sum(rate(http_requests_total{service="checkout",status=~"5.."}[1h])) / sum(rate(http_requests_total{service="checkout"}[1h])) / (1 - 0.999)' \
  | sed -n 's/.*"value":\[[^]]*,"\([0-9.]*\)".*/\1/p')
echo "checkout_slo_burn_rate $burn"

# 3. saturation at the dependency, the leading indicator
curl -s "http://prometheus:9090/api/v1/query" \
  --data-urlencode 'query=max by (instance) (pg_stat_activity_count{datname="app"}) / max by (instance) (pg_settings_max_connections)' \
  | sed -n 's/.*"value":\[[^]]*,"\([0-9.]*\)".*/\1/p' | while read -r r; do
      echo "db_connection_utilisation $r"
    done

# page on: synthetic failing for 2 minutes, burn rate > 14.4 (1 hour at 2% of budget)
# ticket on: connection utilisation trending up over a week
# never page on: a single host's CPU, which is a cause that is often harmless''',
      'lang': 'bash',
     },
     {
      'name': 'Postmortems: the only mechanism that compounds',
      'body': 'An incident is paid for once in downtime and again in the learning that never happens, and the postmortem is what converts the second payment into something. The document that works is short and blameless: what the user experienced, the timeline with timestamps, the contributing factors rather than a single root cause, what made it worse, what made it better, and the actions with an owner and a date. Two properties decide whether it changes anything. The actions are specific and small enough to finish, because "improve monitoring" is a wish and "add a no-data alert to the checkout error monitor by Friday, owned by Priya" is a change. And the review looks for the systemic cause rather than the person, because an engineer who fears the postmortem hides the next incident, and the value of the document is entirely in what people are willing to write in it. The measure of the programme is not the number of postmortems, it is the number of repeat incidents.',
      'code': '''# postmortem.md: short, blameless, and with actions that have owners and dates
# Incident: checkout 5xx spike, 2026-03-01 14:02-14:31 UTC
#
# Impact: 18 minutes of 40-60% error rate on /checkout, ~9,400 failed requests,
#         1.2% of the monthly error budget.
#
# Timeline (UTC):
#   14:02  deploy 8f2c1a9 rolls out; connection pool size unchanged
#   14:04  p99 latency crosses 1s; no alert (the latency monitor warns at 2s)
#   14:07  first 5xx; error-rate monitor enters pending
#   14:17  monitor fires; on-call acknowledges
#   14:24  rollback starts
#   14:31  error rate back to baseline
#
# Contributing factors (not one root cause):
#   - the new query holds a connection for the whole request
#   - the pool was sized for the old query duration
#   - the latency warning fired at 2s, which was above the point of no return
#   - the rollback needed a manual step that only one person knew
#
# Actions:
#   [ ] size the pool from measured query duration, not from a default  (owner: Priya, 2026-03-08)
#   [ ] latency warning at 800ms, not 2s                                (owner: Sam, 2026-03-05)
#   [ ] make the rollback one command, documented in the runbook        (owner: Priya, 2026-03-12)
#   [ ] game day: kill one instance during a deploy                     (owner: Sam, 2026-03-20)''',
      'lang': 'bash',
     },
    ],
    'worked': [
     {
      'title': 'The failover that took forty minutes',
      'problem': 'The primary database is killed in a drill. The standby is promoted in eleven seconds, the dashboard goes green, and checkout keeps failing for forty minutes. Nobody can explain it, because every health check says the system is healthy.',
      'steps': [
       {
        'text': "Read the failures from the client's side, not the database's.",
        'code': '''# checkout errors, by error string
# 09:41:02 dial tcp 10.0.1.4:5432: connect: connection refused   4,211
# 09:41:02 no such host: db-primary.internal                    3,880
# 09:52:41 (still failing)                                      1,102''',
        'lang': 'bash',
       },
       {
        'text': 'Find out what the clients were connecting to, because a promotion does not move a DNS name that is cached.',
        'code': '''# the connection string uses a name, and the pool resolves it once at startup
DATABASE_URL=postgres://app@db-primary.internal:5432/checkout
# pool max_conn_lifetime 0, so connections are kept forever and never re-resolved''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm the two mechanisms: a cached DNS answer and long-lived connections to a host that is gone.',
        'code': '''# clients that restarted during the window recovered immediately
# clients that did not, held a dead IP until the pool was recycled
# TTL on the record was 300s, but the resolver cached it in process for the life of the app''',
        'lang': 'bash',
       },
       {
        'text': 'Fix it at the layer that owns the problem: a proxy that follows the primary, and pools that recycle.',
        'code': '''# connect through a proxy or a service that resolves the primary per connection
DATABASE_URL=postgres://app@db-proxy.internal:5432/checkout
# and bound the lifetime so a stale connection cannot outlive a failover
max_conn_lifetime: 5m
max_conn_idle_time: 60s''',
        'lang': 'bash',
       },
       {
        'text': 'Re-run the drill and measure from the first failed request to the last.',
        'code': '''SELECT drill, started_at, recovered_at, recovered_at - started_at AS outage
FROM failover_drills ORDER BY started_at DESC LIMIT 1;
-- before: 00:40:12   after: 00:00:38''',
        'lang': 'sql',
       },
      ],
      'final': 'The database failed over in eleven seconds and the application took forty minutes, because connection pools held dead addresses and the resolver cached a name. Fixed with a proxy in front of the primary and a bounded connection lifetime, then proven by re-running the drill.',
     },
     {
      'title': 'The health check that took the fleet out',
      'problem': 'A dependency gets slow for about ninety seconds. Instead of a slow page, every instance of the API is removed from the load balancer within thirty seconds and the site returns 503 for nine minutes, long after the dependency recovered.',
      'steps': [
       {
        'text': "Read the balancer's view over the incident window.",
        'code': '''# healthy targets, per 10 seconds
# 09:41:00  6
# 09:41:10  6
# 09:41:20  2
# 09:41:30  0      <- every instance gone
# 09:50:30  6      <- back, nine minutes later''',
        'lang': 'bash',
       },
       {
        'text': 'Read the readiness check, which is where the cascade starts.',
        'code': '''GET /healthz/ready
# calls payments, inventory and search, each with a 2s timeout
# if any of them fails: 503
# so a slow dependency makes every instance unready at the same moment''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm that the instances were healthy the whole time, and only the check said otherwise.',
        'code': r'''# during the window, the API served fine when called directly
curl -s -o /dev/null -w '%{http_code}\n' http://10.0.2.11:8080/api/products
# 200      while the balancer considered it unready''',
        'lang': 'bash',
       },
       {
        'text': 'Make readiness shallow and move the dependency judgement into the request path as a degrade.',
        'code': '''# readiness: this process only
GET /healthz/ready   -> 200 if the config is loaded and the DB pool is usable
# dependency trouble becomes a degraded response, not a removal from the pool
recs, err := recsClient.Get(ctx, id)   // on error, render without the block''',
        'lang': 'go',
       },
       {
        'text': 'Verify with the same slow dependency, injected, and watch the healthy target count.',
        'code': '''# inject 2s latency on payments for 90 seconds
# healthy targets must stay at 6, and the page must render without the affected block
# user visible: error rate 0.0%, p99 320ms''',
        'lang': 'bash',
       },
      ],
      'final': 'A readiness check that called three dependencies removed the whole fleet at once when one of them slowed down, turning a degradation into an outage. Readiness now checks only the instance, and dependency trouble is handled in the request path.',
     },
     {
      'title': 'The zone that was not independent',
      'problem': 'The service runs in three zones, twelve instances, and the team claims zone-level availability. A zone is lost in a real incident and the service goes down completely, with every instance in the other two zones returning errors.',
      'steps': [
       {
        'text': 'Read which instances failed, because if all three zones failed, the failure was not the zone.',
        'code': '''# error rate by instance zone, during the outage
# zone-a  100%   (zone lost)
# zone-b  100%
# zone-c  100%''',
        'lang': 'bash',
       },
       {
        'text': 'Find the dependency that all of them share, which is the thing that actually failed.',
        'code': '''# the cache cluster was in one zone, and every instance used the same endpoint
REDIS_URL=redis://cache-prod.internal:6379/0
# cache failures were configured to fail closed, so a cache miss became a 500''',
        'lang': 'bash',
       },
       {
        'text': 'Check the fail-closed decision, because it is what turned a cache outage into a service outage.',
        'code': '''if err != nil {
    return nil, err        // cache down = request fails
}
# the database was healthy the whole time and could have served every request''',
        'lang': 'go',
       },
       {
        'text': 'Fix both halves: replicate the cache across zones, and make a cache failure a miss rather than an error.',
        'code': '''# cache: one replica per zone, and a client that tries the local one first
REDIS_HOSTS=cache-a.internal,cache-b.internal,cache-c.internal

# and the code path that degrades instead of failing
if err != nil {
    metrics.CacheMiss.WithLabelValues("unavailable").Inc()
    return loadFromDatabase(ctx, key)   // slower, correct, available
}''',
        'lang': 'go',
       },
       {
        'text': 'Prove it by removing one zone entirely and reading the user-visible numbers.',
        'code': '''# drain every instance in zone-a, and the cache replica in zone-a
# expected: error rate 0, p99 up by 15% while the cache warms, no 5xx
SELECT percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms),
       count(*) FILTER (WHERE status >= 500)::numeric / count(*) FROM request_log
WHERE ts > now() - interval '10 minutes';''',
        'lang': 'sql',
       },
      ],
      'final': 'Three zones of application and one zone of cache, with the cache configured to fail closed. Replicated the cache, made an unavailable cache a miss instead of an error, and the zone drain now costs a latency blip instead of an outage.',
     },
     {
      'title': 'The promotion that created two primaries',
      'problem': 'A network partition between two data centres lasts forty seconds. When it heals, two nodes both believe they are the primary and both accepted writes, and the reconciliation takes a day and a half.',
      'steps': [
       {
        'text': 'Read the timeline from the nodes, not from the application.',
        'code': '''# node-1 10:02:11 lost quorum, still accepted writes as primary (no fencing)
# node-2 10:02:41 elected itself primary, quorum of 2 of 3
# node-1 10:03:02 partition healed, still primary in its own view''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm the mechanism: the old primary was never told it was no longer primary.',
        'code': '''# failover was driven by a health check and a timeout
# nothing revoked node-1's ability to write, so it kept writing to its own disk''',
        'lang': 'bash',
       },
       {
        'text': 'Count the damage, which is the part that makes this expensive.',
        'code': '''SELECT count(*) FROM orders WHERE created_at BETWEEN '10:02:11' AND '10:03:02';
-- 1,842 rows written on node-1, of which 611 have ids that also exist on node-2''',
        'lang': 'sql',
       },
       {
        'text': 'Add fencing, so the new primary cannot be promoted until the old one is unable to write.',
        'code': '''# 1. revoke the old primary's access to the shared volume, or STONITH the node
# 2. wait for the revocation to be confirmed
# 3. only then promote the replica
# and make the promotion fail if step 1 cannot be confirmed''',
        'lang': 'bash',
       },
       {
        'text': 'Make the application refuse to write to a node that has lost quorum, so a split cannot silently accept traffic.',
        'code': '''# a node that cannot reach a majority must stop accepting writes
if !cluster.HasQuorum() {
    http.Error(w, "read only: no quorum", http.StatusServiceUnavailable)
    return
}''',
        'lang': 'go',
       },
      ],
      'final': 'A timeout-driven promotion with no fencing produced two primaries and 611 conflicting rows. Fencing was added before promotion, and nodes now refuse writes without quorum, so a partition costs availability instead of correctness.',
     },
    ],
    'mistakes': [
     {
      'title': 'Counting instances as redundancy',
      'wrong': 'Six instances across three zones, and the availability review signs off on zone tolerance without listing the shared database, the single cache and the one load balancer.',
      'right': 'Write down every dependency and mark which of them is a single copy at the scope you claim to survive, then say which ones you are accepting.',
      'why': 'Redundancy only helps for the failure mode it is independent of, so three zones of application around one zone of cache is a single-zone system with a bigger bill. You catch it by listing dependencies with the zones they live in and finding the ones with a count of one.',
     },
     {
      'title': 'Putting dependencies in the readiness check',
      'wrong': 'GET /healthz/ready calls payments, inventory and search, and returns 503 if any of them is slow.',
      'right': 'Readiness checks only what this instance owns, and dependency trouble becomes a degraded response in the request path.',
      'why': 'A slow dependency makes every instance unready at the same moment, so the balancer removes the whole fleet and a partial degradation becomes a total outage. You catch it by watching the healthy target count during a dependency slowdown: it should not move.',
     },
     {
      'title': 'Promoting on a timeout without fencing',
      'wrong': 'If the primary does not answer in 30 seconds, promote the replica and let the old one sort itself out when it comes back.',
      'right': "Revoke the old primary's ability to write, confirm the revocation, then promote. A node without quorum refuses writes.",
      'why': 'A network partition is not a dead node, and an unfenced promotion gives you two writers accepting conflicting data that someone has to reconcile by hand. You catch it by reading the node timeline after every failover drill and looking for two nodes that both believed they were primary.',
     },
     {
      'title': 'Treating failover as a moment',
      'wrong': 'Failover is automated, so the runbook says the outage is eleven seconds, which is the time the database took to promote.',
      'right': 'Measure from the first failed user request to the last one, including DNS, connection pools, warm up and the old owner stopping writes.',
      'why': "Every layer between the user and the promoted node adds time, and the layers that add the most are the ones nobody instruments, like a resolver cache or a pool that never reconnects. You catch it by running the drill and measuring the user-visible window rather than the control plane's.",
     },
     {
      'title': 'Queuing instead of shedding under load',
      'wrong': 'When the queue backs up, increase the timeout and add workers, because dropping requests would be a bad experience.',
      'right': 'Shed early with a fast, honest error and a Retry-After, and degrade optional parts of the response so the essential ones stay fast.',
      'why': "An unbounded queue converts a load problem into a latency problem, and latency that exceeds the caller's patience is a failure that also holds the caller's threads, which spreads the outage outward. You catch it by plotting queue depth and p99 together: depth rising with p99 is the signal that shedding should already have started.",
     },
    ],
    'interview': [
     {
      'q': 'What does three nines mean, and what do you do with the remaining 0.1%?',
      'a': '43 minutes of unavailability in a month, measured at the user boundary rather than by a health check. The 0.1% is an error budget: it is spent on deploys, experiments and risky changes, and the point of making it visible is that the team can move fast until it is gone and then slow down, without an argument after the fact.',
     },
     {
      'q': 'Two replicas in one zone: is that high availability?',
      'a': 'It is redundancy, not availability, because they do not fail independently. One switch, one power feed, one bad config or one deploy takes both. Independence is a property of the whole chain, including the DNS provider, the NAT gateway, the certificate renewal and the deploy pipeline, and the way to find the gaps is to trace each request path and mark the hops with no alternative.',
     },
     {
      'q': 'What is the difference between liveness and readiness, and what happens if you get it wrong?',
      'a': 'Liveness asks whether the process should be restarted and must not depend on anything external. Readiness asks whether this instance should receive traffic and should check the dependencies it needs, cheaply. A liveness probe that checks the database restarts every pod during a database incident, which turns a degraded service into a dead one.',
     },
     {
      'q': 'How long does a failover take, and how do you know?',
      'a': 'Detection plus decision plus the switch plus the time for clients to notice. The last part is where estimates go wrong: DNS with a 60-second TTL and resolvers that ignore it can take minutes, while a load balancer draining a dead target takes seconds. You know because you have rehearsed it and recorded the time, not because the design says so.',
     },
     {
      'q': 'Why is a two-node cluster a bad idea for a voting quorum?',
      'a': 'Because a majority of two is two, so losing either node leaves no quorum and the cluster cannot decide. It tolerates zero failures, the same as one node, for twice the cost. Five nodes tolerate two failures, which is why odd numbers are the norm and four is the same as three for more money.',
     },
     {
      'q': 'What is fencing and why is a lease without it not a lock?',
      'a': "Fencing is a monotonic token attached to each leadership term, and the protected resource rejects any write with a token lower than the highest it has seen. A lease without it is unsafe because a paused process can wake up after its lease expired, still believe it owns the resource, and write. The token is what the resource trusts, not the process's belief.",
     },
     {
      'q': 'A dependency is slow rather than down. What protects you?',
      'a': 'A circuit breaker per dependency and per instance, so the failures stop being attempted and the latency stops climbing, with a fallback that returns a real answer such as a cached value. A bulkhead is the other half: separate pools per dependency, so the slow one cannot consume the connections the checkout path needs.',
     },
     {
      'q': 'How much headroom does a three-zone deployment need?',
      'a': 'Enough that the surviving two zones can carry the whole load, so each has to run at about two thirds of its capacity in the steady state. That is 50% headroom per zone, and it applies to a rolling deploy and to a shared batch job too. Measure saturation, not average utilisation, and load test at the headroom number so the claim is tested rather than assumed.',
     },
     {
      'q': 'What does multi-region actually buy over multi-zone, and what does it cost?',
      'a': 'It survives the loss of a whole region, which multi-zone does not. It costs 90 milliseconds of write latency if you want synchronous replication, or eventual consistency, conflict handling and a decision about what a user sees when the regions disagree. Most services need multi-zone and buy multi-region only when a regulator or a real regional outage demands it.',
     },
     {
      'q': 'What should page someone at 3am?',
      'a': "A failing synthetic journey or an SLO burn rate that says the month is going badly, both of which are symptoms a user would recognise. Not a single host's CPU, which is a cause that is often harmless. Every page carries a runbook and an owner, and an alert that fires without action is training the rotation to ignore the pager.",
     },
     {
      'q': 'What is replication lag and why is it the invisible half of a failover?',
      'a': 'The delay between a write on the primary and its replay on a replica, which is milliseconds when idle and minutes during a bulk job or a rebuild. It makes a replica read stale, which is the read-your-writes problem, and it means a failover to a lagging replica loses the writes it had not applied. So the lag is a metric with an alert, and the promotion procedure checks the replay position.',
     },
     {
      'q': 'What makes a postmortem useful?',
      'a': 'Contributing factors rather than one root cause, a timeline with timestamps, and actions that are small, owned and dated. Blamelessness is not politeness, it is the mechanism: an engineer who fears the document hides the next incident, and the value is entirely in what people are willing to write. The measure is repeat incidents, not the number of documents.',
     },
     {
      'q': 'How do you prove a high-availability design works?',
      'a': 'A game day: inject one failure in a controlled window, watch the system and the humans, and record the timeline including time to detection and time to mitigation. Kill an instance, add latency to a dependency, exhaust a connection pool. The output is a list of fixes, usually an alert that did not fire and a runbook step that was wrong.',
     },
     {
      'q': 'How do you decide which features to shed under load?',
      'a': 'In advance, by deciding what is optional: recommendations, personalisation, a live inventory count. Then enforce it with a per-route budget so an expensive search cannot consume what a payment needs, and return a simpler page rather than an error. The shedding has to be automatic and visible as a metric, because the person who would decide is asleep.',
     },
    ],
    'practice': [
     {
      'task': 'Write the shared-failure list for one service you own: every dependency, the scope it is a single copy at, and whether you are accepting that. Then pick the one that would hurt most and either fix it or write down why it stays.',
      'good': 'You can answer what failure the service survives and what it does not, in one page, without a diagram. At least one entry on the list is a dependency you had not thought of, usually DNS, the deploy pipeline or the cache.',
     },
     {
      'task': 'Run one failover drill with a hypothesis and measure the user-visible window from the first failed request to the last.',
      'good': "The measured window is longer than the control plane's promotion time, and you can name each layer that added time. You also found one thing in the runbook that was wrong, which is the normal result of a first drill.",
     },
     {
      'task': 'Break readiness on purpose: make a dependency slow for ninety seconds and watch the healthy target count and the error rate.',
      'good': "After the fix, the target count does not move and the page still loads with the affected block missing. You have the before and after numbers, and an alarm that fires on a target count drop rather than on a dependency's latency.",
     },
    ],
    'next': [
     [
      'Google SRE Book: embracing risk and error budgets',
      'https://sre.google/sre-book/embracing-risk/',
     ],
     [
      'AWS Well-Architected: reliability pillar',
      'https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html',
     ],
     [
      'etcd documentation: cluster membership and quorum',
      'https://etcd.io/docs/latest/op-guide/',
     ],
     [
      'Kubernetes documentation: liveness, readiness and startup probes',
      'https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/',
     ],
    ],
}
