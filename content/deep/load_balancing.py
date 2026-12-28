# -*- coding: utf-8 -*-
"""Deep page: Load balancing."""

from diagrams import chain, steps

PAGE = {
 "title": "Load Balancing",
 "standfirst": "A load balancer is the thing that decides which server gets your request, and that decision is where most of a system's unevenness is born. Round robin over instances that are not equal, sticky sessions that quietly disable scaling, a drain that does not wait, a hash ring that moves every key when one node is added. This page is about the choices and what each one costs.",
 "what": {
  "plain": "A load balancer sits between clients and a set of servers and picks one for each request. At layer four it forwards TCP connections without reading them, which is fast and blind. At layer seven it reads the request, which lets it route by path, terminate TLS, retry a failed request elsewhere, and hold a connection open to a client while talking HTTP/2 to the backend. Everything after that is policy: which server, based on what, and what happens when one is unhealthy or a deploy removes it.",
  "picture": "Four instances behind a balancer, one of them on a machine with a slower disk. Round robin sends exactly a quarter of the traffic to it, and every request that touches the database on that instance takes twice as long. The balancer is doing precisely what it was configured to do, and the p99 for the whole service is set by the slowest quarter. Least-connections would have noticed, because that instance accumulates in-flight requests.",
  "aside": "The balancer cannot see what it cannot measure. A routing policy is a guess about which server is least busy, and the only signals it has are the ones in front of it: connection counts, response times, or nothing at all. Choosing the policy is choosing which guess you are willing to live with.",
 },
 "why": {
  "problem": "One server has a ceiling, and past it every request waits. A balancer turns a set of servers into one address, so capacity grows by adding machines and a failed machine stops being an outage. It also becomes the place where a deploy can be gradual, where TLS can be terminated once, and where a canary can receive one percent of traffic.",
  "before": "Before load balancers, the answer was a DNS round robin or a bigger machine, and DNS round robin is still used at the largest scale, because it is the only thing that works across the whole internet. The change came when health checking and connection draining made it possible to remove a server without dropping the requests it was serving, which is what makes a fleet something you can change while it is live.",
  "aside": "Every managed load balancer is also a single point of failure until you check, and the check is not the vendor's status page. It is whether your own service survives the balancer being replaced, which is a question about DNS TTLs, connection reuse, and whether clients can find the new address without a restart.",
 },
 "concepts": [
  {"name": "Layer four and layer seven do different jobs",
   "body": "A layer four balancer forwards packets: it sees addresses and ports, picks a backend, and stays out of the way. It is very fast, it can handle any protocol, and it cannot retry a failed request because it never saw one. A layer seven balancer terminates the connection, reads the request, and makes a decision per request rather than per connection: route by path or header, retry a 503 on another instance, add a header, or split one percent of traffic to a canary. The cost is that it holds two connections instead of forwarding one, so it needs capacity and it becomes a place where request-level policy lives. Most public traffic goes through layer seven, most internal service-to-service traffic does not need to.",
   "code": r"""# layer 4: forward the connection, blind and fast
# client --TCP--> balancer --TCP--> backend-3     (one connection, one choice)

# layer 7: terminate, read, decide, and hold two connections
# client --HTTP--> balancer --HTTP--> backend-3
#                   |-- retry on 503 to backend-1
#                   |-- route /api/* to api, /* to web
#                   |-- 1% of traffic to canary by header

# nginx: the two in one config, which is why people confuse them
stream { server { listen 5432; proxy_pass postgres_pool; } }        # layer 4
http   { server { location /api/ { proxy_pass http://api_pool; } } } # layer 7""",
   "lang": "bash"},
  {"name": "Algorithms: round robin, least connections, power of two",
   "body": "Round robin assumes every request costs the same and every server is equal, which is true for static files and false for almost everything else. Least connections routes to the backend with the fewest in-flight requests, which adapts to slow servers automatically and is the right default for variable request cost. Power of two choices picks two backends at random and sends to the one with fewer connections, which gets most of the benefit of least connections without a global view, and is what large systems use because a shared counter at scale is its own bottleneck. Weighted variants exist for unequal hardware, and they are usually a sign that the fleet is heterogeneous and someone should either fix the hardware or stop pretending the balancer can hide it.",
   "code": r"""# round robin: fine for equal cost, wrong for mixed endpoints
upstream api { server 10.0.1.4; server 10.0.1.5; server 10.0.1.6; }

# least connections: adapts when request cost varies
upstream api { least_conn; server 10.0.1.4; server 10.0.1.5; server 10.0.1.6; }

# power of two choices: sample two, pick the less loaded
# backend = min(random_sample(2), key=inflight)   <- no global counter needed

# weights: honest about unequal capacity, and a smell worth investigating
upstream api { server 10.0.1.4 weight=3; server 10.0.1.5 weight=1; }""",
   "lang": "bash"},
  {"name": "Health checks and connection draining",
   "body": "A health check decides whether a backend receives new connections, and draining decides what happens to the ones it already has. Removing a backend from the pool without draining drops every in-flight request on it, which during a rolling deploy is a steady trickle of 502s that nobody can reproduce afterwards. Draining means marking the backend as not accepting new connections, waiting for in-flight requests to finish or for a timeout, and only then stopping the process. The order matters and so does the delay: a backend that stops accepting and then exits immediately has drained nothing at all, and a client that reuses connections will keep sending on the old one until it is closed.",
   "code": r"""# the sequence that does not drop requests
# 1. mark not ready            -> balancer stops sending new connections
# 2. keep serving              -> in-flight requests finish
# 3. wait longer than the keepalive timeout -> idle connections close naturally
# 4. stop the process

# kubernetes, expressed as the two knobs that do this
lifecycle:
  preStop:
    exec: { command: ["sh","-c","sleep 15"] }
terminationGracePeriodSeconds: 30

# and the balancer side, which has to stop routing before the sleep begins
# nginx: max_fails and fail_timeout are not draining, they are failure detection""",
   "lang": "yaml"},
  {"name": "Session affinity, and why it undoes scaling",
   "body": "Sticky sessions pin a client to one backend, usually by a cookie or by source IP. They are the fastest way to make a stateful application work behind a balancer, and they quietly undo most of the reasons to have one: traffic is no longer even, a backend restart logs out everyone pinned to it, and autoscaling cannot help because new capacity only serves new clients. Source-IP affinity is worse, because a corporate NAT puts thousands of users behind one address and sends all of them to one backend. The alternative is to move the state out, to a signed cookie or a shared store, so any backend can serve any request. If affinity is genuinely needed, pin by a stable key and accept that the fleet is now a set of shards rather than a pool.",
   "code": r"""# sticky by cookie: works, and pins a user to one backend for the cookie's life
upstream api { ip_hash; }            # or sticky cookie srv_id expires=1h;

# the symptom in the metrics: one backend hot, the rest cold, and a deploy that logs people out
# backend 10.0.1.4  71% of requests
# backend 10.0.1.5  11%
# backend 10.0.1.6   9%
# backend 10.0.1.7   9%

# the fix is not a better hash, it is moving the session out
Set-Cookie: session=...; HttpOnly; Secure; SameSite=Lax   # signed, stateless""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Consistent hashing, and what mod N costs",
   "body": "When the backend choice has to be stable, because the backend holds a cache, a session or a partition of data, the mapping from key to backend has to survive the fleet changing size. The naive version, hash the key modulo the number of backends, sends nearly every key to a different backend when one is added, which empties every cache at once. Consistent hashing places backends and keys on a ring, so adding a backend moves only the keys that belong to it, about one over N of them. Virtual nodes improve the balance, because a handful of ring positions per backend gives an even distribution without needing thousands of real nodes. The ring is a data structure, and it belongs in the client library, not in a config file that someone edits by hand.",
   "code": r"""# mod N: adding one backend remaps almost everything
# key k -> backend index (hash(k) % 4) -> becomes (hash(k) % 5)
# about 80% of keys move, so every cache entry is a miss at once

# consistent hashing: only the keys owned by the new node move
# ring positions from hash(backend) and hash(key), walk clockwise
import bisect
ring = sorted((hash(b) % 2**32, b) for b in backends)
i = bisect.bisect(ring, hash(key) % 2**32) % len(ring)
backend = ring[i][1]

# virtual nodes: 150 positions per backend evens out the distribution
# without them, three backends can own 20%, 30% and 50% of the ring""",
   "lang": "python"},
 {"name": "Global load balancing: DNS, anycast and latency routing",
   "body": "Across regions, the balancer is DNS. A resolver returns one of several addresses based on geography, latency measurements or health, and the client connects there. The property that makes this hard is caching: resolvers and clients hold the answer for the TTL, and some ignore it entirely, so a failover takes minutes no matter what the health check interval says. Anycast is the other mechanism, where one address is announced from many locations and the network routes each client to the nearest one, which fails over in seconds because routing changes rather than DNS. Most large systems use both: anycast for the front door and DNS for regional selection, with a TTL short enough to matter and long enough not to melt the resolver.",
   "code": r"""# latency based DNS: the answer depends on who is asking
# resolver in Mumbai -> ap-south-1 endpoint, ttl 30
# resolver in Dublin -> eu-west-1 endpoint, ttl 30

# the failover time is the TTL plus resolver behaviour, not the health check interval
dig +short api.example.com @8.8.8.8
# 203.0.113.10

# anycast: same address everywhere, routing decides which region answers
# and the check that matters is from outside, per region
for r in ap-south-1 eu-west-1 us-east-1; do
  curl -s -o /dev/null -w "$r %{time_total}\n" --resolve api.example.com:443:203.0.113.10 https://api.example.com/healthz
done""",
   "lang": "bash"},
 {"name": "Where the balancer lives: ingress, sidecar, mesh",
   "body": "Not every balancer is a box in front of the fleet. There is one at the edge, an ingress controller per cluster, a sidecar next to each pod, and a client-side balancer inside the application that chooses between instances from a service registry. Each moves the decision closer to the request and adds a hop or a library. Client-side balancing removes a network hop and gives the caller full control of retries, at the cost of every language needing the same logic. A mesh moves that logic into a sidecar so it is uniform, at the cost of two proxies per call and a control plane that is now part of your critical path. The rule that keeps this sane is that a request should cross as few balancers as possible, and each one it does cross should have a reason you can say out loud.",
   "code": r"""# edge (CDN, anycast) -> ingress (per cluster) -> service (kube-proxy or mesh) -> pod
# four decisions, four chances to retry, four places a request can be dropped

# client side balancing: the caller holds the instance list and picks
instances = registry.watch("payments")     # updated on change, not on a timer
target = pick_p2c(instances)               # two random, fewer in-flight
call(target, deadline=250*time.Millisecond)

# and the rule: if a hop has no policy of its own, remove it""",
   "lang": "python"},
])

PAGE["worked"] = [
 {"title": "The balancer that sent a third of the traffic to one instance",
  "problem": "Four API instances behind a balancer with round robin. p99 for the service is 1.4 seconds while three instances report 180ms and one reports 1.3 seconds. That instance is not failing health checks and its CPU is at 40 percent.",
  "steps": [
   {"text": "Read latency per instance, because the service-level number hides a single bad backend.",
    "code": r"""# p99 by instance
# 10.0.1.4  180ms
# 10.0.1.5  176ms
# 10.0.1.6  1,310ms   <- one instance
# 10.0.1.7  182ms""",
    "lang": "bash"},
   {"text": "Find what that instance is waiting on, since its CPU says it is not working hard.",
    "code": r"""# per instance, time in the request path
# db queries 40ms, external calls 30ms, lock wait 1,200ms   <- one lock""",
    "lang": "bash"},
   {"text": "Read the balancer's policy, which is what turns one slow instance into a quarter of all requests.",
    "code": r"""upstream api { server 10.0.1.4; server 10.0.1.5; server 10.0.1.6; server 10.0.1.7; }
# round robin: exactly 25% of requests, whatever the cost of each""",
    "lang": "bash"},
   {"text": "Switch to a policy that reacts to the backend being slow, rather than one that counts requests.",
    "code": r"""upstream api { least_conn; server ...; }
# or power of two choices in the client, if the balancer is not the only hop""",
    "lang": "bash"},
   {"text": "Fix the actual cause and re-measure, because a policy that hides a bad instance is not a fix.",
    "code": r"""# the lock was a per-request SELECT ... FOR UPDATE on a shared settings row
# cached the settings row in process with a version key, and the lock disappeared
# after: p99 190ms on all four instances""",
    "lang": "bash"}],
  "final": "Round robin spread a lock contention problem evenly across a quarter of all requests. Least connections reduced the blast radius while the shared row was cached away, and the service-level p99 came down to the best instance rather than the worst."},
 {"title": "The rolling deploy that dropped one request in a hundred",
  "problem": "Every deploy produces a small number of 502s. The error rate is 0.4 percent for about ninety seconds, nobody can reproduce it in staging, and the team has started calling it normal.",
  "steps": [
   {"text": "Read when the 502s happen relative to the deploy, because the timing is the diagnosis.",
    "code": r"""# 14:02:11  deploy starts
# 14:02:12  502s begin, one every few seconds, all from the balancer
# 14:03:40  deploy ends, 502s stop
# every 502 corresponds to a pod that stopped accepting connections""",
    "lang": "bash"},
   {"text": "Read the shutdown sequence, because a process that exits immediately has drained nothing.",
    "code": r"""# SIGTERM -> server stops listening -> process exits
# requests already accepted are killed, and requests the balancer had just routed are refused""",
    "lang": "bash"},
   {"text": "Find the window between the balancer removing a backend and the backend stopping.",
    "code": r"""# the readiness probe interval was 10s, so the balancer could route for up to 10s
# after the pod had already been told to stop""",
    "lang": "bash"},
   {"text": "Drain properly: stop accepting, keep serving, then exit, with the balancer told first.",
    "code": r"""lifecycle:
  preStop: { exec: { command: ["sh","-c","sleep 15"] } }
terminationGracePeriodSeconds: 30
# and the app handles SIGTERM: stop accepting, finish in-flight, exit""",
    "lang": "yaml"},
   {"text": "Verify with a deploy under load and count the errors, not the restarts.",
    "code": r"""# before: 0.4% 5xx for 90s per deploy, about 180 failed requests
# after:  0.00% 5xx across three deploys, in-flight requests completed""",
    "lang": "bash"}],
  "final": "Pods were exiting before the balancer stopped routing to them. A preStop delay longer than the readiness interval, plus a real graceful shutdown in the app, took deploy errors from 0.4 percent to zero."},
 {"title": "The sticky sessions that made autoscaling useless",
  "problem": "Traffic doubles, the autoscaler adds six instances, and throughput does not move. One instance is at 90 percent CPU, the six new ones are at 15 percent, and the p99 is unchanged.",
  "steps": [
   {"text": "Read the request distribution across the fleet, which is the signature of affinity.",
    "code": r"""# requests per instance, one minute
# old-1 41,200   old-2 40,900   new-1 6,100   new-2 5,800   new-3 5,900 ...""",
    "lang": "bash"},
   {"text": "Confirm the mechanism: a cookie pinning each user to the instance that issued it.",
    "code": r"""# Set-Cookie: srv_id=old-1; path=/     (sticky, one hour)
# existing users never move, so new instances only see first-time visitors""",
    "lang": "bash"},
   {"text": "Check what the session actually holds, because that decides whether affinity is needed at all.",
    "code": r"""# session = {user_id, cart_id, csrf}  ->  about 400 bytes, all of it recreatable
# nothing in it needs to live on one instance""",
    "lang": "bash"},
   {"text": "Move the session to a signed cookie, and stop pinning.",
    "code": r"""# stateless session: the cookie carries the data, signed so it cannot be edited
Set-Cookie: sess=<signed payload>; HttpOnly; Secure; SameSite=Lax
upstream api { least_conn; }   # no ip_hash, no sticky""",
    "lang": "bash"},
   {"text": "Re-run the same scale event and read the distribution again.",
    "code": r"""# after: requests per instance within 4% of each other across all ten
# throughput at the same load: +78%, p99 210ms -> 180ms""",
    "lang": "bash"}],
  "final": "Sticky sessions pinned existing users to the original instances, so new capacity served only new visitors. Moving a 400 byte session into a signed cookie made the fleet a pool again, and the same autoscale event added 78 percent throughput."},
 {"title": "The hash ring that moved every key when a node was added",
  "problem": "A cache cluster of four nodes, sharded by key modulo four. One node is added during a traffic peak, and the database goes to 100 percent CPU for eight minutes while the caches refill.",
  "steps": [
   {"text": "Read the hit ratio across the change, because a cache that empties is a database problem.",
    "code": r"""# 12:00  hit ratio 93%
# 12:01  node 5 added, keys remapped with % 5
# 12:02  hit ratio 11%   db cpu 100%""",
    "lang": "bash"},
   {"text": "Compute how many keys the mapping moved, because mod N moves almost all of them.",
    "code": r"""# keys moving from %4 to %5: 1 - 4/5 = 80% of the keyspace
# so 80% of a warm cache became misses at the same moment""",
    "lang": "bash"},
   {"text": "Replace the mapping with a consistent hash ring, and give each node enough positions.",
    "code": r"""ring = sorted((hash(f"{node}#{i}") % 2**32, node) for node in nodes for i in range(150))
# adding a node moves about 1/N of the keys, and 150 virtual nodes keeps the split even""",
    "lang": "python"},
   {"text": "Add the operational guard: warm a new node before it takes a share of traffic.",
    "code": r"""# add the node at weight 0, replay the hot keys to it, then raise the weight
# and do it outside a peak, because 1/N of the keyspace is still a lot of misses""",
    "lang": "bash"},
   {"text": "Verify by adding and removing a node under load and watching the hit ratio.",
    "code": r"""# before: adding a node 93% -> 11% hit ratio, 8 minutes of database saturation
# after:  adding a node 93% -> 79%, recovered in 40 seconds""",
    "lang": "bash"}],
  "final": "Modulo N moved 80 percent of the keyspace when a fifth node joined. A consistent hash ring with virtual nodes moved about a fifth, and warming the new node first kept the database out of it."},
]

PAGE["mistakes"] = [
 {"title": "Round robin over backends that are not equal",
  "wrong": "Add four instances to the pool with round robin, and assume the load is now even because the request count is.",
  "right": "Use least connections or power of two choices when request cost varies, and treat a persistently hot instance as a bug to fix rather than a policy to tune.",
  "why": "Round robin equalises requests, not work, so one slow instance takes exactly a quarter of the traffic and sets the p99 for the whole service. You catch it by reading latency per instance instead of at the service level, where the average hides it."},
 {"title": "Removing a backend without draining it",
  "wrong": "Mark the pod not ready and let the process exit, and treat the small number of 502s during a deploy as normal.",
  "right": "Stop routing first, keep serving in-flight requests, wait longer than the keepalive timeout, then exit, with a preStop delay longer than the readiness interval.",
  "why": "Every deploy drops the requests that were in flight on the pods being replaced, which is a steady trickle of user-visible errors that no test reproduces. You catch it by counting 5xx during a deploy under load, not by counting restarts."},
 {"title": "Using sticky sessions to avoid moving state",
  "wrong": "Turn on cookie affinity so the application can keep the session in memory, and then wonder why autoscaling does not help.",
  "right": "Move the session to a signed cookie or a shared store so any instance can serve any request, and keep affinity only where a real constraint requires it.",
  "why": "Affinity pins users to instances, so new capacity serves only new clients and a restart logs out everyone on that instance. You catch it by reading the request distribution across the fleet: a new instance at 15 percent while the old ones are at 90 is the signature."},
 {"title": "Hashing with mod N for cache placement",
  "wrong": "Assign cache keys to nodes with hash(key) % node_count, because it is even and simple.",
  "right": "Use a consistent hash ring with virtual nodes, and warm a new node before giving it a full share of traffic.",
  "why": "Changing the node count remaps almost every key, so adding one node empties the whole cache and the database takes the load the cache was absorbing. You catch it by computing the moved fraction before the change, and by watching the hit ratio when the node joins."},
 {"title": "Assuming the load balancer is not a single point of failure",
  "wrong": "Add redundancy behind the balancer and consider the system highly available, without checking how clients find the balancer's address.",
  "right": "Check the path the client takes to the front door: DNS TTL, anycast, connection reuse, and whether a balancer replacement needs a client restart.",
  "why": "A balancer that is replaced takes the service down even when every backend is healthy, and the recovery time is set by DNS caching rather than by anything you can configure on the balancer. You catch it by failing the front door over in a drill and measuring from the client, not from the control plane."},
]

PAGE["interview"] = [
 {"q": "What is the difference between a layer four and a layer seven load balancer?",
  "a": "Layer four forwards TCP connections and never reads the request, so it is fast, protocol agnostic, and cannot retry or route by path. Layer seven terminates the connection, reads the request, and can route by path or header, retry on another backend, and split traffic for a canary. The cost is that it holds two connections and becomes a place where request policy lives. Public traffic usually wants layer seven, internal service traffic often does not need it."},
 {"q": "Which balancing algorithm would you choose and why?",
  "a": "Least connections when request cost varies, because it reacts to a backend being slow instead of counting requests. Power of two choices when there are many clients and a global counter would be its own bottleneck, because sampling two and picking the less loaded gets most of the benefit. Round robin only when requests really are uniform, such as static files. Weights are for genuinely unequal hardware and are usually a sign that the fleet should be made uniform."},
 {"q": "How do you remove a backend without dropping requests?",
  "a": "Stop routing to it first, then keep serving what it already has, then exit. In practice that means a preStop delay longer than the readiness probe interval, a graceful shutdown handler that stops accepting new connections and finishes in-flight requests, and a grace period longer than both. Without draining, every deploy produces a trickle of 502s that is easy to normalise and hard to reproduce."},
 {"q": "What is consistent hashing and what problem does it solve?",
  "a": "It maps keys and nodes onto a ring so that adding or removing a node only moves the keys that node owns, about one over N of them, instead of remapping almost everything as modulo arithmetic does. It matters when the backend choice has to be stable because the backend holds state, like a cache or a partition. Virtual nodes, many ring positions per node, even out the distribution."},
 {"q": "Why are sticky sessions a problem?",
  "a": "They pin a user to one backend, so traffic stops being even, a restart logs out everyone pinned there, and new instances only serve new clients, which makes autoscaling ineffective. Source-IP affinity is worse because a corporate NAT puts thousands of users behind one address. The fix is moving the session out to a signed cookie or a shared store so any instance can serve any request."},
 {"q": "How does load balancing work across regions?",
  "a": "Through DNS and anycast. DNS returns a regional address based on latency or health, and the failover time is the TTL plus however badly resolvers respect it, which is often minutes. Anycast announces one address from many locations and lets routing pick the nearest, which fails over in seconds because routing changes rather than DNS. Large systems use both, with a short but not reckless TTL."},
 {"q": "Where should the load balancer sit in a request path?",
  "a": "As few places as possible. Typically an edge layer for TLS and anycast, an ingress per cluster, and then either a service proxy or client-side balancing inside the application. Each additional balancer is another place a request can be dropped, retried or delayed, so each hop should have a policy you can justify. A hop with no policy of its own is a candidate for removal."},
 {"q": "What happens to in-flight requests when a balancer fails over?",
  "a": "At layer four, connections are dropped and the client has to retry, which is why idempotent retries matter. At layer seven, the balancer can retry a request on another backend if it has not sent the response yet, but it cannot retry a request whose response has started streaming. The honest design assumes some requests fail during any failover and makes the client retry safe."},
 {"q": "How do you know a load balancer is distributing traffic evenly?",
  "a": "By measuring per backend, not at the service level: requests, in-flight count, latency, and error rate per instance. An even request count with an uneven latency distribution means the algorithm is equalising the wrong thing. A new instance receiving far less traffic than the others means affinity. Service-level averages hide all three."},
 {"q": "What is the difference between a health check and a circuit breaker here?",
  "a": "A health check is the balancer asking whether a backend should receive new traffic, and it acts on the pool. A circuit breaker lives in the client and stops calling a dependency that is failing, which protects the caller's threads. Both are about avoiding a failing endpoint, but the health check removes a backend from everyone's view while the breaker protects one caller's capacity, and they fail in different ways when the check itself is wrong."},
]

PAGE["practice"] = [
 {"task": "Take a service behind a balancer and measure per backend: requests, in-flight, latency and errors. Find out whether the traffic is actually even and whether the slowest backend is setting your p99.",
  "good": "You can name the policy in use, show per-instance numbers next to the service-level ones, and say whether the spread is the algorithm, the hardware, or affinity. If one instance is slow, you found a bug the average was hiding."},
 {"task": "Deploy under load with requests flowing and count user-visible errors, then fix the shutdown sequence until the count is zero.",
  "good": "A before and after number for 5xx during a deploy, a preStop delay longer than the readiness interval, and a SIGTERM handler that finishes in-flight work. The proof is three clean deploys, not one."},
 {"task": "Replace a modulo-based cache placement with a consistent hash ring, then add and remove a node under load and watch the hit ratio.",
  "good": "You can state the fraction of keys that move for a node join before you run it, and the measured hit ratio drop matches it. Adding a node no longer empties the cache, and you have a warm step for new nodes."},
]

PAGE["next"] = [
 ["nginx: upstream module and load balancing methods", "https://nginx.org/en/docs/http/ngx_http_upstream_module.html"],
 ["Envoy: load balancing and outlier detection", "https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancing"],
 ["Kubernetes: service and endpoint readiness semantics", "https://kubernetes.io/docs/concepts/services-networking/service/"],
 ["AWS: elastic load balancing target groups and deregistration delay", "https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html"],
]

PAGE["concepts"].append(
 {"name": "Timeouts, retries and the balancer's own limits",
  "body": "A balancer has three numbers that decide most of its behaviour under stress: the connect timeout, the read timeout, and how many requests it will retry. A read timeout longer than the client's patience means the balancer holds a request the user has abandoned, and a retry policy with no bound turns one failing backend into a multiplied load on the rest. The balancer also has limits of its own: connection count, request rate per backend, and a queue for when every backend is busy. Those limits are usually defaults, they are usually too generous, and when they are reached the balancer starts returning 502 or 503 from a component nobody was watching. The safe shape is a connect timeout in single digit milliseconds inside the network, a read timeout inside the caller's budget, retries bounded and only for idempotent requests, and a limit that fails fast instead of queueing.",
  "code": r"""# nginx: the three numbers that decide behaviour under stress
proxy_connect_timeout 2s;     # inside the network this should be milliseconds
proxy_read_timeout 5s;        # must be inside the client's budget, not above it
proxy_next_upstream error timeout http_502;
proxy_next_upstream_tries 2;  # bounded, and only for idempotent requests

# and the limit that fails fast rather than queueing
limit_conn per_backend 200;
limit_req zone=api burst=50 nodelay;""",
  "lang": "bash"})

COMPANY = [
 {"title": "A subscription service that stopped dropping requests on deploy",
  "context": "A subscription service with twelve API pods behind a layer seven balancer, deploying several times a day. Every deploy produced a small number of 502s, which the team had learned to ignore as deploy noise, until a payment provider started retrying failed webhooks and customers were charged twice. The investigation started as a request-draining bug and ended as a change to the deploy process.",
  "flow": [
   {"step": "Count user-visible errors during a deploy, per minute, rather than counting restarts.",
    "code": r"""# 5xx from the balancer, per 10s, across one deploy
# 14:02:10  0
# 14:02:20  14
# 14:02:30  22
# 14:02:40  19   <- a steady trickle for the whole rollout"""},
   {"step": "Read the pod shutdown path and the readiness interval together.",
    "code": r"""# readiness probe: periodSeconds 10, failureThreshold 1
# pod receives SIGTERM and exits immediately
# so up to 10 seconds of traffic is routed to a pod that has already stopped"""},
   {"step": "Make shutdown graceful in the application, and give the balancer time to notice.",
    "code": r"""preStop: { exec: { command: ["sh","-c","sleep 15"] } }
terminationGracePeriodSeconds: 40
# app: on SIGTERM stop accepting, finish in-flight, close idle keepalives, exit"""},
   {"step": "Add the guard that makes a regression visible: an error budget on deploys.",
    "code": r"""# alarm: any 5xx attributed to a deploy window above 0.01% of requests
# and a dashboard panel that shows deploy markers on the error rate"""},
   {"step": "Verify with three deploys under production-shaped load.",
    "code": r"""# before: 0.4% 5xx for 90s per deploy, about 180 failed requests, some non-idempotent
# after:  0.00% 5xx across three deploys, in-flight requests completed, no retries"""},
  ],
  "failures": [
   {"what": "Pods exited immediately on SIGTERM while the balancer was still routing to them.",
    "why": "Every deploy dropped the requests in flight on the pods being replaced, which produced the 502s the team called deploy noise, and the payment webhooks among them were retried by the provider.",
    "fix": "A preStop delay longer than the readiness interval, a graceful shutdown handler, and a grace period longer than both."},
   {"what": "The readiness probe was shallow but its interval was ten seconds.",
    "why": "The balancer could keep routing for ten seconds after the pod was told to stop, so draining had to be longer than the probe interval, not longer than the process shutdown.",
    "fix": "Reduced the probe interval, added the preStop delay, and documented the relationship between the two so the next change does not break it."},
   {"what": "Webhook endpoints were not idempotent, so a retry after a dropped request charged twice.",
    "why": "The provider retried on a 502, which was the correct behaviour, and the endpoint created a new charge because it had no key.",
    "fix": "Webhook handlers now deduplicate on the provider's event id in the same transaction as the effect."},
  ],
  "question": "Why not just deploy less often? Because the deploy was not the problem, the shutdown sequence was, and it would have affected any restart including an autoscaler removing a pod at peak. Fixing the sequence is what made deploying safe."},
 {"title": "A search service that replaced its hash and kept its cache",
  "context": "A search service with a four node cache in front of Postgres, keys assigned with modulo arithmetic, and a plan to add capacity before a seasonal peak. The first attempt to add a fifth node took the database to 100 percent CPU for eight minutes, so the team stopped, and the next attempt was a consistent hash ring with a warm step and a canary.",
  "flow": [
   {"step": "Compute the cost of the change before making it, because modulo arithmetic moves almost everything.",
    "code": r"""# keys moving from %4 to %5: 1 - 4/5 = 80%
# at 93% hit ratio, 80% of the warm set becomes misses at once"""},
   {"step": "Replace the mapping with a consistent hash ring and virtual nodes.",
    "code": r"""ring = sorted((crc32(f"{node}#{i}"), node) for node in nodes for i in range(150))
node = ring[bisect.bisect(ring, (crc32(key),)) % len(ring)][1]"""},
   {"step": "Add the new node with no traffic, replay the hot keys to it, then give it a share.",
    "code": r"""# warm: the top 20,000 keys by request count, about 4 seconds
# then weight 0 -> 1 in two steps, watching the hit ratio at each"""},
   {"step": "Do it outside a peak, with a rollback that is one weight change.",
    "code": r"""# rollback: set the new node's weight to 0, which moves its keys back to the ring"""},
   {"step": "Verify by measuring the hit ratio through a node add and a node remove.",
    "code": r"""# before: 93% -> 11%, database saturated for 8 minutes
# after:  93% -> 79%, recovered in 40 seconds, no database saturation"""},
  ],
  "failures": [
   {"what": "The first capacity add used the existing modulo mapping.",
    "why": "Adding a node remapped 80 percent of the keyspace, so the cache emptied in seconds and the database took a load it had never been sized for.",
    "fix": "Consistent hashing with 150 virtual nodes per node, so a join moves about a fifth of the keys instead of four fifths."},
   {"what": "The new node joined with a full share of traffic and an empty cache.",
    "why": "The keys it owned were misses until it filled, so the first minutes after the change were the worst the database had seen, even with the ring.",
    "fix": "The node is added at zero weight, warmed with the top keys, then raised in two steps while the hit ratio is watched."},
   {"what": "The change was made during a peak because it looked like a one line config edit.",
    "why": "The blast radius was a fifth of the cache and there was no rollback planned, so a reversible change became an incident because of when it ran.",
    "fix": "Cache topology changes are now scheduled outside peaks with a written rollback, which for a ring is a single weight change."},
  ],
  "question": "How do you decide when to add a cache node? On hit ratio and eviction, not on memory percentage. A node is added when evictions are rising and the hit ratio is falling at the same time, which means the working set no longer fits, and it is done before the peak rather than during it."},
]

PROJECTS = [
 {"title": "Measure per-backend, then fix the distribution",
  "brief": "Take a service behind a balancer and instrument per backend: requests, in-flight, latency and errors. Find out whether the policy in use equalises the thing that matters, then change one thing and re-measure.",
  "time": "An evening",
  "stack": "Any balancer (nginx, HAProxy, a cloud load balancer), a load generator, and per-instance metrics",
  "steps": [
   {"text": "Record the baseline per backend under a realistic load, not a single endpoint.",
    "code": r"""# instance, rps, inflight, p99, errors
# 10.0.1.4  800  12  180ms  0.0%"""},
   {"text": "Read the configured policy and compute what it should produce.",
    "code": r"""# round robin: equal rps whatever the cost
# least_conn: equal inflight, unequal rps if costs differ"""},
   {"text": "Change the policy or fix the unequal backend, then repeat the same load.",
    "code": r"""# one change, same test, so the difference is attributable"""},
   {"text": "Write down which policy you keep and why, with the numbers next to it.",
    "code": r"""# least_conn: p99 190ms across all instances, spread 6%
# round robin: p99 1,400ms, spread 7x"""},
  ],
  "done": ["Per-backend numbers before and after, with the policy named",
           "An explanation of the spread that is not 'the balancer is weird'",
           "A decision recorded, so the next person does not switch policies on a hunch",
           "An alarm on per-backend latency spread rather than only on service p99"],
  "learn": "A balancer equalises what you tell it to equalise, and service-level averages hide the instance that sets your tail."},
 {"title": "Make a deploy drop zero requests",
  "brief": "Deploy under production-shaped load, count the user-visible errors, and fix the shutdown sequence until three consecutive deploys produce none.",
  "time": "An evening",
  "stack": "Kubernetes or any orchestrator, a load generator, and a balancer with health checks",
  "steps": [
   {"text": "Measure the baseline: 5xx during a deploy, and which component returned them.",
    "code": r"""# 0.4% 5xx for 90s, all from the balancer, each matching a pod stopping"""},
   {"text": "Read the shutdown path and the readiness interval together.",
    "code": r"""# SIGTERM -> immediate exit, readiness interval 10s, so up to 10s of misrouted traffic"""},
   {"text": "Add a preStop delay, a graceful shutdown handler and a longer grace period.",
    "code": r"""preStop sleep 15, terminationGracePeriodSeconds 40, stop accepting then finish"""},
   {"text": "Repeat the deploy three times and count errors, not restarts.",
    "code": r"""# three deploys, 0 5xx, in-flight requests completed"""},
  ],
  "done": ["A measured before and after for deploy errors",
           "A preStop delay that is explicitly longer than the readiness interval, with the reason written down",
           "An application handler that finishes in-flight requests on SIGTERM",
           "A dashboard that puts deploy markers on the error rate, so a regression is visible"],
  "learn": "Draining is a sequence with a correct order, and the small number of errors everyone normalises is usually a real bug with a real user on the other end."},
 {"title": "Replace modulo sharding with a ring",
  "brief": "Take a cache or a partition map that uses hash modulo N, replace it with a consistent hash ring with virtual nodes, and prove that adding a node moves only its share.",
  "time": "An evening",
  "stack": "Any language, any cache or key-value store, and a dataset large enough to measure a hit ratio",
  "steps": [
   {"text": "Compute the fraction of keys that move for a node join, before and after.",
    "code": r"""# mod N: 1 - N/(N+1)     consistent: about 1/(N+1)"""},
   {"text": "Implement the ring with enough virtual nodes to balance it.",
    "code": r"""# 150 positions per node, and measure the actual split, not the theoretical one"""},
   {"text": "Add a node at zero weight, warm it, then raise its weight in steps.",
    "code": r"""# warm the top keys by request count, then 0 -> 0.5 -> 1"""},
   {"text": "Measure the hit ratio through the join and through a removal.",
    "code": r"""# join: 93% -> 79%, recovered in 40s
# removal: 93% -> 82%, no database saturation"""},
  ],
  "done": ["A predicted moved fraction and a measured one that agree",
           "A ring balance within a few percent across nodes",
           "A warm step and a two step weight change for a new node",
           "A rollback that is one weight change, tested"],
  "learn": "The cost of a topology change is a property of the mapping, not of the cache, and choosing the mapping is what makes capacity changes boring."},
]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "practical", "debugging",
 "fundamentals", "practical", "system design", "debugging",
 "fundamentals", "system design",
]

DIAGRAMS = {"concept": {
 "Health checks and connection draining": {
  "svg": chain([
   {"t": "Deploy starts", "s": "a new version is ready to replace the old", "f": "fails here: replacing all at once means every backend drains at the same time"},
   {"t": "Mark not ready", "s": "the balancer stops sending new connections", "f": "fails here: the pod exits before the balancer notices, so the window is empty"},
   {"t": "In-flight requests", "s": "finish on the backend that already has them", "f": "fails here: a process that exits immediately kills them and the user sees a 502"},
   {"t": "Keepalive connections", "s": "stay open after the last request", "f": "fails here: a client reuses a connection to a backend that is gone"},
   {"t": "Grace period", "s": "bounds how long shutdown may take", "f": "fails here: shorter than the drain, so the kernel kills the process mid-request"},
   {"t": "Backend gone", "s": "the pod is removed with nothing in flight", "f": "fails here: a readiness interval longer than the drain reintroduces the drop"},
  ]),
  "caption": "The order that removes a backend without dropping a request, and the step that usually gets skipped.",
  "steps": steps(
   ("Deploy starts", "replaces backends one at a time", "a new version, and a rolling sequence", "replacing the whole fleet at once means every backend drains simultaneously, which is the same as taking the service down for a few seconds"),
   ("Mark not ready", "removes the backend from the pool for new connections", "a failed readiness probe, and a balancer update", "the pod must stay alive after this signal, because the balancer needs time to stop routing before the process may exit"),
   ("In-flight requests", "complete on the backend that accepted them", "the remaining responses, and their connections", "a process that exits on SIGTERM kills them, and the client sees a 502 for a request it had every reason to expect to succeed"),
   ("Keepalive connections", "are reused by clients after the last response", "an idle connection that the client believes is still valid", "a closed backend turns a reused connection into a failure, so shutdown waits longer than the keepalive timeout rather than closing immediately"),
   ("Grace period", "is the kernel's deadline for the process to exit", "a signal, and then a kill", "if the grace period is shorter than the drain, the kernel kills the process mid-request and the drain was decorative"),
   ("Backend gone", "leaves the fleet with nothing in flight on it", "one fewer backend, and no errors", "if the readiness interval is longer than the drain, traffic is still being routed when the pod goes, which is the bug this whole sequence exists to prevent"),
  ),
 },
 "Algorithms: round robin, least connections, power of two": {
  "svg": chain([
   {"t": "Client request", "s": "arrives at the balancer with no knowledge of the backends", "f": "fails here: the balancer's information is only what it has observed"},
   {"t": "Round robin", "s": "takes the next backend in a fixed order", "f": "fails here: a slow backend gets exactly its share and sets the p99"},
   {"t": "Least connections", "s": "counts in-flight requests per backend", "f": "fails here: the count is a proxy for load, and a slow backend can look idle between requests"},
   {"t": "Power of two", "s": "samples two backends and takes the less loaded", "f": "fails here: with a tiny fleet the sample is most of the fleet and the advantage disappears"},
   {"t": "Weights", "s": "bias the choice toward bigger machines", "f": "fails here: weights are a permanent excuse for a heterogeneous fleet nobody fixes"},
   {"t": "The backend", "s": "serves the request with whatever capacity it has", "f": "fails here: the algorithm chose it, so the latency is a policy outcome"},
  ]),
  "caption": "Four policies and the assumption each one makes about the request and the backend.",
  "steps": steps(
   ("Client request", "arrives without any information about which backend is free", "a request, and no load signal of its own", "the balancer can only route on what it has measured, so a policy is a bet on which measurement predicts the cost of the next request"),
   ("Round robin", "sends requests to backends in a fixed rotation", "the request, and an equal share of the total", "it equalises request count, not work, so a backend that is twice as slow receives the same number and the service p99 becomes the worst instance's"),
   ("Least connections", "routes to the backend with the fewest in-flight requests", "the request, plus the balancer's count per backend", "in-flight count is a proxy for load, and a backend stuck on a lock shows one request in flight while holding it for a second"),
   ("Power of two", "samples two backends at random and takes the less loaded", "the request, and two counts instead of a global view", "on a small fleet the sample is most of the fleet, so the benefit shrinks, and on a large fleet it is the only approach that avoids a global counter"),
   ("Weights", "bias traffic toward backends with more capacity", "the request, and a static multiplier per backend", "weights are correct for genuinely unequal hardware and become a permanent excuse for a fleet nobody standardises, which hides the real difference"),
   ("The backend", "serves the request with the capacity it actually has", "the response, and the latency that becomes the user's", "whatever the algorithm chose is what the user waits for, so an uneven policy is a user-visible decision made in a config file"),
  ),
 },
}}

VIDEOS = {
 "Layer four and layer seven do different jobs": {
  "id": "aKMLgFVxZYk", "title": "Load balancing in Layer 4 vs Layer 7 with HAPROXY Examples",
  "channel": "Hussein Nasser", "length": "37:32", "views": "187K",
  "why": "Thirty seven minutes with HAProxy running, showing what each layer can and cannot see. The examples make the difference concrete: one forwards connections, the other reads requests and can act on them."},
 "Algorithms: round robin, least connections, power of two": {
  "id": "WnzgKwrrY0g", "title": "Load Balancing Algorithms Explained: Round Robin, Least Connections, Weighted",
  "channel": "CodeLucky", "length": "5:10", "views": "790",
  "why": "Five minutes that cover the three algorithms most systems actually use, with the assumption each one makes. Small channel at 790 views, and the shortest accurate comparison here."},
 "Health checks and connection draining": {
  "id": "1fN2UDbtGDQ", "title": "Load Balancer Explained",
  "channel": "PowerCert Animated Videos", "length": "9:12", "views": "61K",
  "why": "Nine minutes of animation on what a balancer does with an unhealthy backend, which is the mechanism this concept turns on. It stops short of draining, so read this page for the shutdown sequence."},
 "Session affinity, and why it undoes scaling": {
  "id": "WmzB4MJcCiU", "title": "Load Balancers Explained: Algorithms, L4 vs L7, Failover",
  "channel": "System Design Lab", "length": "47:01", "views": "12.7K",
  "why": "An hour on load balancing end to end, useful for seeing how stateful routing interacts with the rest of the design. No video here is specifically about sticky sessions, so this is the context rather than the answer, and the rules on this page are the answer."},
 "Consistent hashing, and what mod N costs": {
  "id": "UF9Iqmg94tk", "title": "Consistent Hashing | Algorithms You Should Know #1",
  "channel": "ByteByteGo", "length": "8:04", "views": "445K",
  "why": "Eight minutes that show the ring and why adding a node moves a fraction of the keys instead of most of them. The clearest visual explanation of the structure this concept asks you to implement."},
 "Global load balancing: DNS, anycast and latency routing": {
  "id": "3CasUjN07j4", "title": "Anycast DNS (What Is Anycast DNS and How Does It Work)",
  "channel": "Go Cloud Architects", "length": "6:35", "views": "11.5K",
  "why": "Six minutes on how one address can be announced from many places and how the network picks the nearest, which is the mechanism behind fast regional failover. It covers anycast rather than DNS latency routing, so read this page for the TTL half."},
 "Where the balancer lives: ingress, sidecar, mesh": {
  "id": "O_DfHBPYLTA", "title": "Layer 4 vs Layer 7 Load Balancer | Stop Guessing in Interviews",
  "channel": "IT k Funde", "length": "12:35", "views": "18.9K",
  "why": "Twelve minutes on choosing between the two balancer types, which is the decision underneath where a balancer sits in a request path. It does not cover ingress controllers or service meshes, so it is the first hop of the question rather than the whole answer."},
 "Timeouts, retries and the balancer's own limits": {
  "id": "ke8_Y8jVX6w", "title": "Load Balancers (L4 vs L7) - System Design Deep Dive",
  "channel": "Proto.Engineer", "length": "4:03", "views": "447",
  "why": "Four minutes on what the balancer holds while a request is in flight, which is the reason its timeouts and limits matter as much as its algorithm. Small channel at 447 views, and the shortest explanation of the connection model."},
}
