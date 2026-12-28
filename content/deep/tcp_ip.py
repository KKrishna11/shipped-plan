# -*- coding: utf-8 -*-
"""Deep page: TCP/IP."""

from diagrams import chain, steps

PAGE = {
 "title": "TCP/IP",
 "standfirst": "Every request you have ever served was a sequence of packets, and most of the strange latency in production is explained by what the network did with them. A handshake costs a round trip, a lost packet costs a retransmit and a halved window, a new connection costs three packets before anything useful happens. This page is the layer under your code, in the order that matters when something is slow.",
 "what": {
  "plain": "TCP/IP is the pair of protocols the internet runs on. IP moves individual packets between addresses, with no promise about order, delivery or duplication. TCP sits on top, numbers the bytes, acknowledges what arrived, retransmits what did not, and adjusts how much it sends based on what the network appears to be doing. Together they turn an unreliable packet service into a reliable byte stream, at the cost of round trips: some to establish the connection, some to recover loss, and some to discover how fast the path can go.",
  "picture": "A service answers in 8ms when the connection is warm and 96ms when it is cold. The endpoint code is identical. The difference is three round trips: DNS, then the TCP handshake, then TLS. On a 40ms path that is 120ms of setup before the first byte of the request, and a client that opens a new connection per request pays it every time. Connection reuse is usually the largest single latency win available, and it costs one configuration line.",
  "aside": "Most TCP problems present as application problems. A request that hangs for exactly 21 seconds is a retransmission timeout, not a slow query. A request that works small and fails large is an MTU problem, not a serialisation bug. Learning the handful of signatures in this page turns an afternoon of guessing into a one minute diagnosis.",
 },
 "why": {
  "problem": "A service is slow and the application metrics are clean: no slow queries, no garbage collection pauses, no saturated CPU. What is left is the network, and it does not appear in application dashboards at all. The latency is in a handshake, a retransmit, a full window, or a connection that is being closed and reopened for every request.",
  "before": "Before everything was HTTP over TCP, protocols were designed around the cost of a round trip: DNS over UDP, NTP over UDP, and request pipelining everywhere. The change came with TLS and HTTP/2, where one connection carries many requests and the setup cost is amortised, which is why connection reuse moved from an optimisation to a requirement.",
  "aside": "The useful number to know is the round trip time between two hosts, because almost everything in this page is a multiple of it. Once you know the RTT, a handshake is one or two, a retransmit is at least one, and a slow start to a new connection is several. Latency budgets are written in RTTs whether or not anyone says so.",
 },
 "concepts": [
  {"name": "Packets, segments and what each header carries",
   "body": "An IP packet carries addresses, a TTL that decrements at every hop, a protocol number and a header checksum. A TCP segment sits inside it and carries ports, a sequence number for the first byte in the segment, an acknowledgement for the next byte expected, flags, a window size and its own checksum. Two things about those numbers are worth holding on to. The sequence number counts bytes, not packets, which is why a 1,460-byte segment moves the number by 1,460 and why a retransmission can carry a different amount of data than the segment it replaces. And the window is the receiver's flow control limit, advertised in every acknowledgement, separate from the sender's congestion window, which is a guess about the network held in the kernel and never appears on the wire. Both limits apply at once and the smaller one wins, which is why a fast network with a slow reader is limited by the reader and a fast reader on a lossy path is limited by congestion control. The header also carries options, and those cost space: timestamps and window scaling occupy part of the 40-byte maximum, so a capture that shows 52-byte acknowledgements is normal rather than broken.",
   "code": r"""# what the headers actually hold, in the order you read them in a capture
# IP:   src 10.0.1.4  dst 10.0.2.7  ttl 63  proto 6 (tcp)  len 1500
# TCP:  sport 51234  dport 443  seq 1:1461  ack 1  win 64240  flags PSH,ACK

# the four numbers that explain most captures
# seq / ack     -> what has arrived, and what is missing
# win           -> the receiver's flow control limit
# cwnd          -> the sender's congestion window (not on the wire, in the kernel)
# ttl           -> hops taken, and a rough fingerprint of the path

ss -tin state established '( dport = :443 )'
# cubic wscale:7,7 rto:204 rtt:0.412/0.09 cwnd:10 bytes_sent:1841""",
   "lang": "bash"},
  {"name": "The handshake, and what it costs",
   "body": "TCP establishes a connection with three packets: the client sends SYN with its initial sequence number, the server replies SYN-ACK with its own, and the client sends ACK. That is one round trip before any data moves, and TLS adds more: TLS 1.3 costs one round trip, TLS 1.2 two, and a resumed session can cost none. On a 40ms path a cold HTTPS request spends about 120ms before the first byte of the response, which is more than most services allow for the whole request. The server side has its own queue: the SYN queue holds half-open connections, the accept queue holds established ones the application has not accepted yet, and both are bounded by the listen backlog, so a burst beyond it produces dropped SYNs and retries that look like packet loss. The fixes are reuse and fewer round trips: keep-alive with a pool, HTTP/2 or HTTP/3 so many requests share one connection, and session resumption so a new connection does not pay for a full handshake. The failure mode of reuse is a stale connection the peer has already closed, which shows up as one failed request followed by a success on retry, and is fixed by making the client's idle timeout shorter than the load balancer's.",
   "code": r"""# the cost of a cold connection, on a 40ms path
# DNS            1 RTT (if not cached)      40ms
# TCP handshake  1 RTT                      40ms
# TLS 1.3        1 RTT                      40ms
# request        1 RTT                      40ms
# total                                   160ms   for an 8ms handler

# reuse removes three of the four
keep_alive: true
max_idle_conns_per_host: 100
idle_conn_timeout: 90s
# and the stale connection problem, which is why idle timeouts must be shorter
# than the load balancer's, so the client closes first""",
   "lang": "bash"},
  {"name": "Congestion control, and why one loss is not one retry",
   "body": "TCP does not know how fast the path can go, so it starts conservatively and increases until something goes wrong. Slow start doubles the congestion window every round trip until it reaches the slow-start threshold, then congestion avoidance grows it by about one segment per round trip. A loss is treated as a signal that the path is congested: the window halves, the threshold drops, and recovery takes several round trips. That is why a small loss rate is so expensive on a high-latency path, and why a service with 1 percent loss and a 60ms round trip can be far slower than its bandwidth suggests. The algorithms differ in what they treat as the signal: CUBIC, the Linux default for years, reacts to loss, while BBR models the bottleneck bandwidth and the round-trip time and reacts to changes in those, which behaves much better on paths with bufferbloat or random loss. Two practical consequences. Retransmits are the number to read in a capture or in ss, not average latency, because latency hides the tail. And receive-buffer tuning does not fix loss; it only helps when the window is the limit, which you can tell because the connection is not retransmitting.",
   "code": r"""# the shape of it, in round trips
# rtt 1  cwnd 10   -> 14,600 bytes
# rtt 2  cwnd 20
# rtt 3  cwnd 40   (slow start, doubling)
# one loss -> cwnd halves, and recovery takes several round trips

ss -tin state established '( dport = :443 )' | head -3
# rtt:60.4/2.1  retrans:0/14  cwnd:38  ssthresh:64
# 14 retransmits is the number that matters, not the average latency""",
   "lang": "bash"},
  {"name": "TCP and UDP: what you actually give up",
   "body": "TCP gives order, reliability and flow control, and it pays for them with head-of-line blocking: if one segment is lost, everything after it waits in the receive buffer even if it has already arrived. UDP gives none of that, so the application decides what to do about loss, which is right for anything where a late packet is worse than a missing one, such as voice, video and games. QUIC, which HTTP/3 runs on, takes the middle path: reliability and ordering per stream over UDP, so one lost packet blocks one stream instead of all of them, plus encryption in the handshake and connection migration when the client's address changes. The practical rule is that TCP is right when every byte matters and order matters, and UDP is right when the application can do better than a generic retry. Two caveats: UDP does not mean unconstrained, since an application sending at a fixed rate into a congested path is a congestion problem regardless of protocol, and UDP is often blocked or throttled on corporate and mobile networks, which is why most things that could use it still fall back to TCP.",
   "code": r"""# head-of-line blocking, drawn
# tcp stream:  [1][2][X][4][5]   packet 3 lost -> 4 and 5 wait in the buffer
# quic stream: [1][2][X][4][5]   per stream, so other streams continue

# what each protocol actually promises
# TCP:  ordered, reliable, one stream, congestion controlled
# UDP:  none of that, and no handshake, so no setup cost
# QUIC: reliable per stream, encrypted by default, runs over UDP""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "TIME_WAIT, port exhaustion and connection reuse",
   "body": "When a connection closes, the side that closes first waits in TIME_WAIT for twice the maximum segment lifetime, usually 60 seconds, so late packets from the old connection cannot be mistaken for a new one. That is correct behaviour and it is also why a service that opens a new connection per request runs out of ephemeral ports: the client's local ports, about 28,000 by default, stay held for a minute after each close. The symptom is connect failures with cannot assign requested address, and it looks like a network outage rather than a design problem. The fix is to reuse connections. If a service genuinely cannot, the second-best is to make the server close first, so TIME_WAIT lands on the side with 65,535 ports per address and no shortage. Lowering tcp_fin_timeout or enabling tcp_tw_reuse looks like a fix and is a trade: reuse helps outbound connections to a server that is not yours, and it can let a delayed duplicate through in rare cases, so it is a deliberate choice rather than a default. The number to watch is the ratio of TIME_WAIT to established sockets, not the absolute count.",
   "code": r"""# the two numbers that predict this
ss -s | grep -E 'timewait|estab'
# TCP:   18421 (estab 2, timewait 18419)      <- the pool of ports is nearly gone

cat /proc/sys/net/ipv4/ip_local_port_range
# 32768 60999                                  <- about 28,000 client ports

# and the fix, in order of preference
# 1. reuse connections (keep-alive, a pool)
# 2. make the server close first, so TIME_WAIT is on the server
# 3. widen the port range, and add more source addresses""",
   "lang": "bash"},
 {"name": "MTU, fragmentation and the black hole",
   "body": "Every link has a maximum transmission unit, 1,500 bytes on Ethernet and often less on tunnels, and a packet larger than a link's MTU must be fragmented or refused. IPv4 lets a router fragment, and a middlebox that drops the ICMP message saying packet too big creates a black hole: small requests work and large ones hang. That is the classic signature, a health check that succeeds and an upload that times out, and it is why path MTU discovery exists and why firewalls that block all ICMP break it. Tunnels make it worse, because each encapsulation layer takes bytes from the budget: a VXLAN or GRE tunnel can leave an effective MTU of 1,400 or less, and a VPN client often 1,380. The fixes are to clamp the MSS at the edge so no packet exceeds the smallest MTU on the path, and to allow ICMP type 3 code 4 through. IPv6 removes router fragmentation entirely and requires every link to carry at least 1,280 bytes, so the same problem appears as a silently dropped packet with an ICMPv6 packet-too-big message that also must not be blocked.",
   "code": r"""# the signature: small works, large hangs, and only for some paths
curl -s -o /dev/null -w '%{time_total}\n' https://api/health        # 0.04
curl -s -o /dev/null -w '%{time_total}\n' -d @5mb.json https://api   # hangs

# probe the path MTU with a packet that must not be fragmented
ping -M do -s 1472 -c 2 10.0.2.7     # 1472 + 28 = 1500
# from 10.0.2.7: icmp_seq=1 Frag needed and DF set (mtu = 1400)   <- the answer

# the fixes
# clamp MSS at the edge: iptables -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
# and do not drop ICMP type 3 code 4""",
   "lang": "bash"},
 {"name": "NAT, and why the internet needed it",
   "body": "IPv4 ran out of addresses, so most of the internet sits behind network address translation, where many private addresses share one public address and the router rewrites ports to keep the mappings straight. That solved the address shortage and created three lasting problems. Inbound connections need an explicit mapping, which is why a service behind NAT needs a port forward or a relay. The router holds state for each mapping, and that state expires, which is why an idle connection can be dropped silently after five minutes on one network and thirty seconds on another. And the mapping is not stable, so anything that assumes the same source port for a long-lived session, such as some UDP protocols, needs its own keepalive or a traversal mechanism. The practical rules are to keep TCP keepalives shorter than the shortest timeout on the path, to treat an idle-timeout failure as normal and retryable, and to remember that carrier-grade NAT puts thousands of subscribers behind one address, which is why an IP address is not a user identifier.",
   "code": r"""# the mapping, and the state that expires
# inside:  10.0.1.20:51234  ->  outside: 203.0.113.7:41022  ->  server:443
# the router keeps that pair for a timeout, often 300s, sometimes 30s

# so keepalives must be shorter than the shortest timeout on the path
# and they must be at the TCP level, not an application ping
cat /proc/sys/net/ipv4/tcp_keepalive_time    # 7200 by default, far too long
# set it to 120s on anything behind a NAT you do not control""",
   "lang": "bash"},
 {"name": "Diagnosing with the tools you already have",
   "body": "Four tools cover almost everything, and the skill is knowing which number points at which fix. `ss -tin` shows the kernel's own view of each connection: round-trip time, retransmits, congestion window, and the receive buffer in use. `tcpdump` shows what is actually on the wire, which is the only way to tell a lost packet from a delayed one. `mtr` shows where on the path the latency or loss appears, hop by hop. And `curl -w` splits one request into phases, which tells you whether the time went to DNS, to the handshake, to the server, or to the transfer. The mapping is direct: retransmits and a shrinking congestion window mean loss, a full receive window means the application is not reading fast enough, a large number of TIME_WAIT means connection churn, and a large time-to-first-byte with a small connect time means a slow handler rather than a slow network. Change one thing at a time and re-measure, because TCP adapts to its conditions and two changes at once leave you unable to say which one worked.",
   "code": r"""# where the time goes in one request, split by phase
curl -s -o /dev/null -w 'dns %{time_namelookup} connect %{time_connect} tls %{time_appconnect} ttfb %{time_starttransfer} total %{time_total}\n' https://api/healthz
# dns 0.001 connect 0.041 tls 0.082 ttfb 0.090 total 0.091

# retransmits and window, per connection
ss -tin state established '( dport = :443 )'
# rtt:60.4 retrans:0/14 cwnd:38 rcv_space:14600

# loss and latency per hop
mtr -rwzc 100 10.0.2.7 | tail -8

# and the capture, when you need to see it
tcpdump -i any -nn 'host 10.0.2.7 and tcp[tcpflags] & (tcp-syn|tcp-rst|tcp-fin) != 0'""",
   "lang": "bash"},
])

PAGE["worked"] = [
 {"title": "The 40ms that appeared in every request",
  "problem": "An internal service is called by another service and answers in 8ms in isolation. In production the caller measures 96ms for the same call, consistently, with no errors. Both services are in the same region.",
  "steps": [
   {"text": "Split the caller's latency into phases, because 96ms is suspiciously close to a multiple of a round trip.",
    "code": r"""curl -s -o /dev/null -w 'connect %{time_connect} ttfb %{time_starttransfer} total %{time_total}\n' http://svc/health
# connect 0.041 ttfb 0.049 total 0.049   <- 40ms is the connect""",
    "lang": "bash"},
   {"text": "Check whether the caller reuses connections, because a new connection pays the handshake every time.",
    "code": r"""# the caller used a fresh http.Client per request, so no connection was reused
# 40ms handshake + 8ms handler + 48ms of scheduler and queueing on the way back""",
    "lang": "bash"},
   {"text": "Confirm with the socket state on the caller, which shows connections being created and closed constantly.",
    "code": r"""ss -s | grep TCP
# TCP: 412 (estab 6, timewait 380)   <- churn, not load""",
    "lang": "bash"},
   {"text": "Reuse one client, and set the idle timeout shorter than anything in the path that might close it.",
    "code": r"""client := &http.Client{Transport: &http.Transport{
    MaxIdleConnsPerHost: 100, IdleConnTimeout: 60 * time.Second,
}}
// and a retry on a stale connection, because the first request after an idle period can fail""",
    "lang": "go"},
   {"text": "Re-measure the same call.",
    "code": r"""# before: connect 41ms, total 96ms, timewait 380
# after:  connect 0ms (reused), total 9ms, timewait 4""",
    "lang": "bash"}],
  "final": "A new HTTP client per request meant a TCP handshake on every call, which was 40ms of a 96ms latency on a same-region path. Reusing connections took the call to 9ms and removed the socket churn."},
 {"title": "The service that could not open any more connections",
  "problem": "At peak, one service starts failing to reach its database with cannot assign requested address. It recovers when traffic drops. The database is healthy, the network is fine, and the failure looks like a resource exhaustion somewhere nobody is measuring.",
  "steps": [
   {"text": "Read the socket summary, which is where ephemeral port exhaustion shows up first.",
    "code": r"""ss -s | grep TCP
# TCP: 28,914 (estab 41, timewait 28,860)""",
    "lang": "bash"},
   {"text": "Confirm the mechanism: every query opened a new connection and the client closed first.",
    "code": r"""# db.query() created a connection per call, then closed it
# each closed connection held a local port for 60s in TIME_WAIT
# 28,000 ports / 60s = 470 connections per second, which the service exceeded at peak""",
    "lang": "bash"},
   {"text": "Fix the real cause: a connection pool, sized to the database's budget rather than to the request rate.",
    "code": r"""pool, _ := pgxpool.New(ctx, "postgres://app@db.internal:5432/app?pool_max_conns=40")
# 8 instances x 40 = 320 connections, inside the database's 500 limit""",
    "lang": "go"},
   {"text": "Reduce the port pressure that remains, by letting the server close first.",
    "code": r"""# server side: close after the response rather than waiting for the client
# so TIME_WAIT lands on the server, which has one port range for all clients""",
    "lang": "bash"},
   {"text": "Verify at the same peak load.",
    "code": r"""# before: timewait 28,860, connect failures 340/min at peak
# after:  timewait 120, connect failures 0, p99 query latency 14ms""",
    "lang": "bash"}],
  "final": "A connection per query meant thousands of local ports held in TIME_WAIT, and at peak the service ran out of them. A bounded pool sized to the database's connection budget removed both the churn and the failures."},
 {"title": "The upload that only failed on the VPN",
  "problem": "A file upload endpoint works from the office and times out for every user on the VPN. Small files work everywhere. The application logs show the request arriving and never completing, with no error.",
  "steps": [
   {"text": "Split by size, because small working and large hanging is the MTU signature.",
    "code": r"""# 2KB upload: 200 in 40ms from both networks
# 4MB upload: 200 from the office, timeout at 30s from the VPN""",
    "lang": "bash"},
   {"text": "Probe the path MTU from the affected network, with fragmentation disabled.",
    "code": r"""ping -M do -s 1472 -c 2 api.internal
# From 10.0.2.7 icmp_seq=1 Frag needed and DF set (mtu = 1400)""",
    "lang": "bash"},
   {"text": "Confirm the black hole: the ICMP message is being dropped, so path MTU discovery never learns.",
    "code": r"""# the VPN tunnel has a 1400 byte MTU, and the firewall drops ICMP type 3 code 4
# so the sender keeps sending 1500 byte packets that are silently discarded""",
    "lang": "bash"},
   {"text": "Clamp the MSS at the edge, and stop dropping the ICMP messages that make discovery work.",
    "code": r"""iptables -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu
# and allow ICMP type 3 code 4 in the firewall policy""",
    "lang": "bash"},
   {"text": "Verify from the affected network with the same file.",
    "code": r"""# before: 4MB upload timeout at 30s from the VPN
# after:  4MB upload 200 in 1.8s, and path MTU discovery reports 1400 cleanly""",
    "lang": "bash"}],
  "final": "A 1400 byte tunnel MTU plus a firewall dropping the ICMP that reports it created a black hole for large packets. Clamping MSS at the edge and allowing the ICMP message fixed uploads for every VPN user."},
 {"title": "The packet loss that was not packet loss",
  "problem": "A service reports 3 percent packet loss to its database and p99 latency of 400ms. The network team sees no loss on the link, the switch reports clean counters, and the application team is told the problem is not the network.",
  "steps": [
   {"text": "Read retransmits and the congestion window, because the application's loss number is usually retransmits.",
    "code": r"""ss -tin state established '( dport = :5432 )' | head -4
# rtt:0.4/0.1 retrans:14/1820 cwnd:10 ssthresh:12
# 1,820 retransmits, cwnd collapsed to 10 segments""",
    "lang": "bash"},
   {"text": "Check the receive window, because a full window looks like loss to the sender.",
    "code": r"""# rcv_space:14600, and the receiver's window kept hitting zero
# the receiver was not reading fast enough, so the sender stalled and then retransmitted""",
    "lang": "bash"},
   {"text": "Find what the receiver was doing, which is where the real cause is.",
    "code": r"""# the client read rows one at a time with a 2ms round trip per row
# 900 rows per query meant 1.8s of read time with the socket buffer full""",
    "lang": "bash"},
   {"text": "Fix the reader, not the network: batch the rows and stop holding the socket idle.",
    "code": r"""# before: for row in cur: process(row)          with a per-row round trip
# after:  cur.fetchall() in batches of 500, then process""",
    "lang": "python"},
   {"text": "Verify with the same query and the same link.",
    "code": r"""# before: retrans 1,820/min, cwnd 10, p99 400ms
# after:  retrans 2/min, cwnd 64, p99 18ms""",
    "lang": "bash"}],
  "final": "The receiver was reading a row at a time, so its socket buffer stayed full and the sender stalled and retransmitted. Batching the reads removed the apparent packet loss without touching the network."},
]

PAGE["mistakes"] = [
 {"title": "A new connection per request",
  "wrong": "Create a client, or a database connection, inside the handler, because it is simpler and the code reads cleanly.",
  "right": "One long-lived client per dependency with a pool, sized to the dependency's budget, and an idle timeout shorter than anything in the path that might close it.",
  "why": "Every request pays a handshake and, over TLS, another round trip, which on a 40ms path is most of the latency budget. You catch it by splitting latency into phases with curl: a large connect time and a small ttfb is the signature."},
 {"title": "Reading the application's loss number as packet loss",
  "wrong": "The client reports 3 percent loss, so escalate to the network team and wait for a link to be replaced.",
  "right": "Read retransmits, the congestion window and the receive window together, because a full receiver buffer looks identical to loss from the sender's side.",
  "why": "A slow reader keeps the window at zero, the sender stalls and retransmits, and the counters look like a bad path when the problem is a query fetching rows one at a time. You catch it by reading rcv_space and the window alongside retransmits."},
 {"title": "Ignoring MTU until large requests hang",
  "wrong": "Assume the path is 1500 bytes everywhere, and treat a request that hangs only for large bodies as an application bug.",
  "right": "Clamp MSS at the edge, allow the ICMP messages that report a smaller MTU, and test with a packet that must not be fragmented.",
  "why": "A tunnel or VPN with a smaller MTU plus a firewall dropping ICMP creates a black hole where small requests work and large ones never complete. You catch it with ping -M do, which returns the real MTU of the path."},
 {"title": "Long-lived connections with no keepalive",
  "wrong": "Open a connection and leave it idle for minutes, assuming the network will keep it alive.",
  "right": "A TCP keepalive shorter than the shortest NAT or load balancer idle timeout on the path, plus a retry for the first request after an idle period.",
  "why": "A NAT mapping or a load balancer expires an idle connection without telling either end, so the next write goes into a connection that is already dead. You catch it by noticing that the first request after an idle period fails once and succeeds on retry, and by checking keepalive time against the timeouts in the path."},
 {"title": "Debugging TCP problems from application metrics",
  "wrong": "Look at request latency, database timings and CPU, and conclude the network is fine because nothing there is red.",
  "right": "Read the socket: ss for retransmits and windows, mtr for the path, tcpdump when you need to see the packets, and curl's phase timings for one request.",
  "why": "Handshakes, retransmits, zero windows and port exhaustion are invisible to application dashboards, so the metrics are clean while the user waits. You catch it by splitting one request into dns, connect, tls and ttfb before forming any theory."},
]

PAGE["interview"] = [
 {"q": "What does the TCP handshake actually cost?",
  "a": "One round trip before any data can be sent, because the client sends SYN, the server replies SYN-ACK and the client acknowledges. With TLS on top it is more: one more round trip for TLS 1.3, two for TLS 1.2. On a 40ms path a cold HTTPS request spends about 120ms before the first byte of the request, which is why connection reuse is the largest single latency win in most systems."},
 {"q": "Why is one lost packet so expensive?",
  "a": "Because TCP treats loss as a signal that the path is congested. It halves the congestion window and retransmits, so one loss costs a round trip plus a large reduction in throughput, and recovery takes several round trips. That is why a small loss rate on a high latency path hurts far more than the percentage suggests, and why retransmit counts matter more than average latency."},
 {"q": "What is the difference between flow control and congestion control?",
  "a": "Flow control is the receiver telling the sender how much buffer it has, through the window field, so a slow reader does not get overwhelmed. Congestion control is the sender guessing what the network can carry, by growing a window and reacting to loss or delay. Both limits apply at once and the smaller one wins, which is why a full receive window and a congested path can look identical from the sender's counters."},
 {"q": "When would you use UDP?",
  "a": "When a late packet is worse than a missing one, and the application can do better than a generic retry: voice, video, games, and telemetry where the newest value matters more than a complete history. UDP has no handshake and no head-of-line blocking, so the application decides about ordering and retransmission. QUIC is the interesting middle: reliability and ordering per stream over UDP, so one loss blocks one stream rather than everything."},
 {"q": "What is TIME_WAIT and why does it matter in production?",
  "a": "The side that closes a connection first holds it for twice the maximum segment lifetime, usually 60 seconds, so late packets cannot be mistaken for a new connection. That consumes a local port, and a service opening many short-lived connections can exhaust the roughly 28,000 ephemeral ports, producing cannot assign requested address under peak load. The fix is connection reuse, or making the server close first so the state lands on its side."},
 {"q": "What is an MTU black hole?",
  "a": "A path where some link has a smaller MTU than the sender assumes, and the ICMP message reporting it is dropped by a firewall, so the sender keeps sending packets that are silently discarded. The signature is small requests succeeding and large ones hanging, often only for users on a VPN or a specific route. The fix is clamping MSS at the edge and allowing the ICMP messages that make path MTU discovery work."},
 {"q": "How do you find out where the time goes in a slow request?",
  "a": "Split it into phases with curl's timing output: DNS, connect, TLS and time to first byte. A large connect is a handshake or a new connection, a large TLS is a cold session, a large ttfb with a fast connect is the server, and a large total with a small ttfb is the response body or the client reading it slowly. That split usually decides which team owns the problem before anyone argues."},
 {"q": "What does a full receive window tell you?",
  "a": "That the receiver is not reading fast enough, so its buffer stays full and it advertises a zero window, which stalls the sender. From the sender's counters it looks like loss and congestion, so the wrong team gets the ticket. The cause is usually in the application: reading a row at a time, doing slow work between reads, or a thread that is starved of CPU."},
 {"q": "Why do connections behind a NAT fail after being idle?",
  "a": "Because the NAT device holds the mapping as state and expires it after a timeout, often 300 seconds but sometimes 30, without telling either end. The next write goes into a connection that no longer exists, so it fails or hangs until the retransmit timeout. Keepalives shorter than the shortest timeout on the path prevent it, and a retry on the first request after idle hides the rest."},
 {"q": "How would you debug packet loss between two services?",
  "a": "First separate loss from slow reading, by reading retransmits, the congestion window and the receive window together on the sender. Then look at the path with mtr to see whether loss appears at a specific hop or only at the destination. Then capture with tcpdump on both ends, because loss seen on one side and not the other is usually a dropped packet in between or a receiver that is not reading."},
]

PAGE["practice"] = [
 {"task": "Split one slow request into phases with curl, then fix the largest phase and measure again. Keep the before and after numbers.",
  "good": "You can name the largest phase and the fix that addressed it, and the after numbers show that phase gone rather than reduced. If the largest phase was connect, you now reuse connections; if it was ttfb, you found a server-side cause."},
 {"task": "Watch the socket state on a busy client for five minutes: retransmits, congestion window, receive window and TIME_WAIT count.",
  "good": "You can say whether the client is limited by loss, by the receiver, or by connection churn, and each of those points at a different fix. You also know the round trip time to the dependency, which is the unit every other number is measured in."},
 {"task": "Probe the path MTU from two networks, one of them a VPN, and then clamp MSS at the edge and confirm a large upload works from both.",
  "good": "You have the real MTU of each path, a large upload that fails before the change and succeeds after it, and an ICMP policy that allows the message path MTU discovery depends on."},
]

PAGE["next"] = [
 ["RFC 9293: TCP specification", "https://www.rfc-editor.org/rfc/rfc9293.html"],
 ["Beej's Guide to Network Programming", "https://beej.us/guide/bgnet/"],
 ["Cloudflare: what is the TCP three-way handshake", "https://www.cloudflare.com/learning/ddos/glossary/tcp-ip/"],
 ["QUIC RFC 9000: streams, loss recovery and why it runs on UDP", "https://www.rfc-editor.org/rfc/rfc9000.html"],
]

COMPANY = [
 {"title": "A checkout service that lost 90ms to a handshake",
  "context": "A checkout service calling a tax calculation service in the same region. The tax service answered in 6ms when measured directly and 96ms from the checkout service. Two teams spent a week on the tax service's code before anyone split the caller's latency into phases, which took one command and pointed at the connection.",
  "flow": [
   {"step": "Split the caller's latency into phases before reading any application metric.",
    "code": r"""curl -s -o /dev/null -w 'connect %{time_connect} tls %{time_appconnect} ttfb %{time_starttransfer} total %{time_total}\n' https://tax.internal/quote
# connect 0.041 tls 0.082 ttfb 0.090 total 0.096"""},
   {"step": "Find out why a connection was being created at all, since both services are long lived.",
    "code": r"""# the client was constructed inside the request handler
# and configured with DisableKeepAlives, from an old fix for a stale connection bug"""},
   {"step": "Reuse one client, with an idle timeout shorter than the balancer's.",
    "code": r"""client := &http.Client{Transport: &http.Transport{
    MaxIdleConnsPerHost: 64, IdleConnTimeout: 45 * time.Second,
}}   // balancer idle timeout is 60s, so the client closes first"""},
   {"step": "Add a retry for the first request after an idle period, which is the cost of reuse.",
    "code": r"""# retry once on a connection reset, only for idempotent requests, only on the first attempt"""},
   {"step": "Re-measure from the caller, at the same load.",
    "code": r"""# before: connect 41ms, total 96ms, sockets created 1,400/min
# after:  connect 0ms, total 9ms, sockets created 12/min"""},
  ],
  "failures": [
   {"what": "The HTTP client was created per request with keepalives disabled.",
    "why": "Every call paid a TCP handshake and a TLS handshake, which was 90ms of a 96ms call on a 40ms path, and the tax service's code was investigated for a week.",
    "fix": "One long-lived client per dependency with a pool, and a retry for the stale connection case that keepalives had originally been disabled to avoid."},
   {"what": "The idle timeout was longer than the balancer's.",
    "why": "The balancer closed idle connections at 60 seconds and the client kept them for 90, so the first request after a quiet period used a connection that was already gone.",
    "fix": "The client's idle timeout is now shorter than the balancer's, so the client closes first and the stale case becomes rare rather than routine."},
   {"what": "Nobody had measured the round trip time between the two services.",
    "why": "The 40ms RTT was the whole explanation, and without it 96ms looked like a slow service rather than four round trips of setup.",
    "fix": "RTT to each dependency is now on the service dashboard, next to latency, because every other number is a multiple of it."},
  ],
  "question": "Why not just move the services closer? Because 40ms was already reasonable for the region pair, and the problem was four round trips per request rather than one. Reuse took it to one, and moving regions would have taken it to a quarter of one at a much higher cost."},
 {"title": "An API that ran out of ports every evening",
  "context": "A public API behind a load balancer, calling an internal search service. Every evening at peak, roughly 2 percent of search calls failed with cannot assign requested address, and recovered when traffic dropped. The search service and the network were both healthy, and the failure was on the caller's side of a socket.",
  "flow": [
   {"step": "Read the socket summary during the failure, not after it.",
    "code": r"""ss -s | grep TCP
# TCP: 28,914 (estab 41, timewait 28,860)     <- the port range is gone"""},
   {"step": "Confirm where the churn comes from, by counting connections created per minute.",
    "code": r"""# the search client opened a connection per query and closed it after the response
# 500 queries/s x 60s = 30,000 ports per minute, against a range of about 28,000"""},
   {"step": "Put a bounded pool in front, sized to the search service's capacity rather than to request rate.",
    "code": r"""# 40 connections per instance, 20 instances = 800, inside the search service's limit
pool := newPool("search", 40)"""},
   {"step": "Reduce the remaining TIME_WAIT by making the server close first.",
    "code": r"""# search service sets Connection: close on the response for short queries
# so the TIME_WAIT state lands on the server, which has one range for all callers"""},
   {"step": "Verify at the same evening peak.",
    "code": r"""# before: timewait 28,860, connect failures 2.1% of search calls
# after:  timewait 190, connect failures 0.00%, p99 search latency 11ms"""},
  ],
  "failures": [
   {"what": "The search client opened a new connection for every query.",
    "why": "Each closed connection held a local port for 60 seconds, so at 500 queries a second the service needed more ports than the kernel had, and the failures arrived exactly at peak.",
    "fix": "A bounded connection pool per instance, sized to the search service's connection budget rather than to the request rate."},
   {"what": "The alert was on search latency, which stayed fine.",
    "why": "Failed connections never reached the search service, so its metrics were healthy while the caller was failing 2 percent of requests, and the incident was invisible on the dependency's dashboard.",
    "fix": "Alerts on caller-side connect failures and TIME_WAIT count, which are the numbers that move before the dependency notices anything."},
   {"what": "An earlier attempt widened the ephemeral port range.",
    "why": "It bought about 40 percent more ports and a week of peace, which hid the real problem of a connection per query rather than fixing it.",
    "fix": "The pool is the fix; the widened range stayed, and the port count is now a monitored number rather than an emergency lever."},
  ],
  "question": "Why not make every client close first? Because the client is the side with thousands of ports and the server has one range, so putting TIME_WAIT on the server is the wrong direction. The rule is that the side with more ports closes first, and that is almost always the client."},
]

PROJECTS = [
 {"title": "Measure one request in phases and fix the largest",
  "brief": "Take a slow endpoint and split its latency into DNS, connect, TLS, time to first byte and body. Fix the largest phase and keep the before and after numbers, because the phase names the owner.",
  "time": "An afternoon",
  "stack": "curl, a service you can change, and the ability to restart it",
  "steps": [
   {"text": "Capture the phase breakdown on a cold connection and a warm one.",
    "code": r"""curl -s -o /dev/null -w 'dns %{time_namelookup} connect %{time_connect} tls %{time_appconnect} ttfb %{time_starttransfer} total %{time_total}\n' https://api/thing"""},
   {"text": "Name the largest phase and the mechanism behind it.",
    "code": r"""# connect large  -> handshake, no reuse
# tls large      -> cold session, no resumption
# ttfb large     -> server work
# total >> ttfb  -> response body, or a slow reader"""},
   {"text": "Fix that one thing and re-measure both cases.",
    "code": r"""# reuse, session resumption, a query change, or a streaming response"""},
   {"text": "Write the number down next to the endpoint, so a regression is visible.",
    "code": r"""# p50 cold 160ms, p50 warm 9ms, and an alarm if warm p99 exceeds 40ms"""},
  ],
  "done": ["A phase breakdown for a cold and a warm request",
           "The largest phase named, with the mechanism behind it",
           "A before and after for the same measurement",
           "The number written into the service's own documentation or dashboard"],
  "learn": "A latency number without phases is a rumour, and the phase decides which team owns the problem before anyone argues about it."},
 {"title": "Exhaust the ports on purpose",
  "brief": "Build a small client that opens a connection per request against a local server, drive it until the kernel refuses, and then fix it with a pool and measure the difference.",
  "time": "An evening",
  "stack": "A local HTTP server, a loop, and ss",
  "steps": [
   {"text": "Drive connections at a rate that exceeds the port range divided by the TIME_WAIT duration.",
    "code": r"""# 28,000 ports / 60s = about 470 per second to exhaust it"""},
   {"text": "Watch the failure appear, and read it exactly.",
    "code": r"""ss -s | grep TCP
# connect: cannot assign requested address"""},
   {"text": "Add a pool and repeat the same rate.",
    "code": r"""# connections created per minute drops from thousands to tens"""},
   {"text": "Change which side closes first and watch where TIME_WAIT lands.",
    "code": r"""ss -s | grep TCP   # before: client timewait high; after: server timewait high"""},
  ],
  "done": ["A reproducible cannot assign requested address, with the port arithmetic that predicts it",
           "A pool that removes the failure at the same request rate",
           "A demonstration of TIME_WAIT moving to the server when the server closes first",
           "A note on which side should close first for your traffic shape"],
  "learn": "Ephemeral ports are a finite resource with a one minute hold, and connection churn is the thing that spends them."},
 {"title": "Find a path MTU problem and prove the fix",
  "brief": "Create a path with a smaller MTU, block the ICMP message that reports it, and reproduce the small works, large hangs failure. Then clamp MSS and allow the ICMP and show the large request working.",
  "time": "An evening",
  "stack": "Two containers or hosts, iptables, and ping with fragmentation disabled",
  "steps": [
   {"text": "Build the path: a tunnel or interface with a 1400 byte MTU, and a rule dropping ICMP type 3 code 4.",
    "code": r"""ip link set dev tun0 mtu 1400
iptables -A FORWARD -p icmp --icmp-type fragmentation-needed -j DROP"""},
   {"text": "Reproduce: small request succeeds, large request hangs.",
    "code": r"""curl https://target/health          # 40ms
curl -d @4mb.bin https://target/up  # hangs"""},
   {"text": "Probe the real MTU and confirm the black hole.",
    "code": r"""ping -M do -s 1472 -c 2 target    # Frag needed and DF set (mtu = 1400)"""},
   {"text": "Clamp MSS at the edge and allow the ICMP, then repeat.",
    "code": r"""iptables -t mangle -A FORWARD -p tcp --tcp-flags SYN,RST SYN -j TCPMSS --clamp-mss-to-pmtu"""},
  ],
  "done": ["A reproduced black hole with the exact signature",
           "The real path MTU measured rather than assumed",
           "A clamp and an ICMP policy that fix it, verified with the same large request",
           "A note on why dropping ICMP breaks path MTU discovery in ways that look like application bugs"],
  "learn": "An MTU black hole is silent by construction, and the only reliable diagnosis is a packet that must not be fragmented."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "fundamentals",
 "system design", "debugging", "practical", "fundamentals",
 "debugging", "practical",
]

DIAGRAMS = {"concept": {
 "The handshake, and what it costs": {
  "svg": chain([
   {"t": "DNS", "s": "the name becomes an address", "f": "fails here: a cold resolver adds a full round trip before anything starts"},
   {"t": "SYN", "s": "the client proposes a sequence number", "f": "fails here: a dropped SYN costs a whole retransmission timeout, often 1s or 3s"},
   {"t": "SYN-ACK", "s": "the server agrees and proposes its own", "f": "fails here: a full accept queue drops it silently and the client retries"},
   {"t": "ACK", "s": "the connection exists, nothing sent yet", "f": "fails here: this is one round trip spent before the first byte"},
   {"t": "TLS", "s": "keys are agreed and certificates checked", "f": "fails here: a full handshake adds one or two more round trips"},
   {"t": "Request", "s": "the first useful byte travels", "f": "fails here: the client pays all of the above again for the next request if it does not reuse"},
  ]),
  "caption": "What happens before your handler runs, in round trips.",
  "steps": steps(
   ("DNS", "turns a hostname into an address", "a query, and an answer with a TTL", "a cold resolver costs a round trip before the connection starts, and a short TTL means paying it repeatedly"),
   ("SYN", "proposes an initial sequence number", "a small packet with the SYN flag", "a lost SYN is retried after a full timeout, which is why a 1 second stall on connect is usually a dropped handshake rather than a slow server"),
   ("SYN-ACK", "acknowledges and proposes the server's sequence number", "a packet with SYN and ACK", "if the accept queue is full the kernel drops it and the client retries, which presents as intermittent connect latency under load"),
   ("ACK", "completes the handshake", "the final packet, with no payload", "one full round trip has now been spent and no application data has moved, which is the cost reuse amortises"),
   ("TLS", "negotiates keys and verifies the certificate", "a ClientHello, a ServerHello, and a certificate", "TLS 1.3 costs one round trip and TLS 1.2 costs two, so the protocol version is a latency decision as well as a security one"),
   ("Request", "carries the first useful byte", "the HTTP request, and then the response", "without reuse every request pays the whole sequence again, and on a 40ms path that is most of a typical latency budget"),
  ),
 },
 "TIME_WAIT, port exhaustion and connection reuse": {
  "svg": chain([
   {"t": "Request arrives", "s": "the client needs a connection to a dependency", "f": "fails here: a client per request means a connection per request"},
   {"t": "New connection", "s": "a fresh socket and a local port", "f": "fails here: each one costs a handshake and a port"},
   {"t": "Response", "s": "the data comes back", "f": "fails here: the work is done and the connection is about to be thrown away"},
   {"t": "Close", "s": "one side closes first", "f": "fails here: the closer holds the port for 60 seconds"},
   {"t": "TIME_WAIT", "s": "the port is unavailable", "f": "fails here: thousands of these consume the whole ephemeral range"},
   {"t": "Exhaustion", "s": "no ports left to allocate", "f": "fails here: connect fails with cannot assign requested address, at peak"},
  ]),
  "caption": "How connection churn becomes a port shortage, and where reuse breaks the chain.",
  "steps": steps(
   ("Request arrives", "needs a socket to reach the dependency", "a request, and an intent to connect", "a client constructed inside the handler turns a per-request decision into a per-request connection, which is the root of everything below"),
   ("New connection", "allocates a local port and performs a handshake", "a SYN, and a port from the ephemeral range", "each connection costs a round trip and one of roughly 28,000 ports, and the port is not returned when the connection closes"),
   ("Response", "returns the data the caller needed", "the payload, and an acknowledgement", "the useful work is over in milliseconds and the connection is discarded, so the expensive part was the setup rather than the work"),
   ("Close", "ends the connection", "a FIN, and an acknowledgement", "the side that closes first is the one that pays, which is why making the server close moves the cost to the side with one port range"),
   ("TIME_WAIT", "holds the port for twice the maximum segment lifetime", "no traffic, just a state that prevents reuse", "about 60 seconds of hold per connection, so a few hundred connections a second consumes the entire range"),
   ("Exhaustion", "leaves the client unable to connect at all", "cannot assign requested address", "the failure appears exactly at peak, looks like a network outage, and is fixed by reuse rather than by adding capacity"),
  ),
 },
}}

VIDEOS = {
 "Packets, segments and what each header carries": {
  "id": "wMc0H22nyA4", "title": "TCP And The Three-Way Handshake Explained Follow-Along Lab",
  "channel": "howtonetwork", "length": "11:48", "views": "32.6K",
  "why": "Twelve minutes with a capture open, walking the headers field by field: sequence numbers, acknowledgement, flags and window. The fastest way to stop reading about segments and start recognising them."},
 "The handshake, and what it costs": {
  "id": "xMtP5ZB3wSk", "title": "TCP - Three-way handshake in details",
  "channel": "Sunny Classroom", "length": "4:17", "views": "274.8K",
  "why": "Four minutes on exactly which packet carries what in the handshake, which is the round trip this page tells you to stop paying per request. Short and precise."},
 "Congestion control, and why one loss is not one retry": {
  "id": "rib_ujnMqcs", "title": "TCP Congestion Control - Internet Transport Layer",
  "channel": "Epic Networks Lab", "length": "12:06", "views": "27.9K",
  "why": "Twelve minutes on slow start, congestion avoidance and what a loss does to the window, which is the mechanism behind a small loss rate causing a large latency problem. It follows the Kurose and Ross treatment, so the terminology matches what you will read elsewhere."},
 "TCP and UDP: what you actually give up": {
  "id": "uwoD5YsGACg", "title": "TCP vs UDP Comparison",
  "channel": "PowerCert Animated Videos", "length": "4:37", "views": "2.1M",
  "why": "Four animated minutes on what each protocol guarantees and what it costs, including the head-of-line blocking that makes UDP the right choice for anything where a late packet is worse than a missing one. The clearest short version anywhere."},
 "TIME_WAIT, port exhaustion and connection reuse": {
  "id": "jE_FcgpQ7Co", "title": "TCP vs UDP - Explaining Facts and Debunking Myths - TCP Masterclass",
  "channel": "Practical Networking", "length": "20:24", "views": "158K",
  "why": "Twenty minutes on the parts of TCP that surprise people in production, from the connection state machine to why a socket lingers after it closes. It is a broader masterclass than this one concept, and it is where the state machine finally makes sense."},
 "MTU, fragmentation and the black hole": {
  "id": "xv2m5PnX8rw", "title": "TCP Congestion Control - Computer Networks For Developers 10",
  "channel": "JayPMedia", "length": "3:35", "views": "8.7K",
  "why": "Three and a half minutes on how packet size and the congestion window interact. No video here covers MTU black holes specifically, so this is background and the diagnosis on this page is the reference."},
 "NAT, and why the internet needed it": {
  "id": "FTUV0t6JaDA", "title": "NAT Explained - Network Address Translation",
  "channel": "PowerCert Animated Videos", "length": "4:26", "views": "2.1M",
  "why": "Four minutes on why translation exists and how the mapping works, which explains both the address shortage and the expired-mapping failure this page describes. Clear enough to watch once and remember."},
 "Diagnosing with the tools you already have": {
  "id": "KTvuyN1QGqs", "title": "packet capture tutorial using tcpdump",
  "channel": "BlueMonkey 4n6", "length": "16:53", "views": "33.8K",
  "why": "Seventeen minutes of actually running tcpdump: filters, reading flags, and finding the packet you care about in a noisy capture. It is the practical half of this page's last concept."},
}

PAGE["concepts"].extend([
 {"name": "Layers and encapsulation: what each layer adds",
  "body": "The four-layer model is a way of saying which problem each piece solves. The link layer moves a frame between two machines on the same network, with a hardware address. The internet layer moves a packet between any two addresses, with routing and a TTL, and knows nothing about connections. The transport layer adds ports and, for TCP, ordering, reliability and flow control, so two processes can have a conversation. The application layer is your protocol. Encapsulation means each layer wraps the one above: your HTTP bytes become a TCP segment, which becomes an IP packet, which becomes an Ethernet frame, and each layer adds its own header and its own checksum. The model is useful because it tells you where to look: a wrong port is a transport problem, an unreachable address is a routing problem, and a corrupted frame is a link problem. It leaks in one direction that matters operationally: middleboxes, firewalls, NATs and load balancers inspect and rewrite layers they are not supposed to understand, which is how a proxy breaks an upgrade header and how a firewall that drops ICMP breaks path MTU discovery three layers up.",
  "code": r"""import socket

# the sizes that follow from encapsulation, for a 1,500 byte Ethernet MTU
MTU = 1500
IP_HEADER, TCP_HEADER = 20, 20
mss = MTU - IP_HEADER - TCP_HEADER
print(mss)                                   # 1460 bytes of payload per segment
print(MTU - 20 - 8)                          # 1472 for UDP: 8 byte header, no options

# so a 1 MB response is about 719 segments, and a tunnel that takes 100 bytes
# off the MTU raises that to 771: fewer bytes per packet, same bytes on the wire""",
  "lang": "python"},
 {"name": "IP addressing and CIDR",
  "body": "An IPv4 address is 32 bits and a prefix length says how many of them identify the network. `10.0.1.0/24` means the first 24 bits are the network and the last 8 are hosts, so 256 addresses, of which the first is the network address and the last is the broadcast on a traditional subnet, leaving 254 usable. The arithmetic that matters in practice is sizing: a `/24` gives 254 hosts, a `/22` gives 1,022, and a `/28` gives 14, which is why a small VPC or a Kubernetes node pool runs out of addresses faster than anyone expects. Three ranges are private and never routed on the internet: 10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16, and the most common operational mistake is to pick a range that overlaps something you will later need to connect to, which makes the peering impossible without renumbering. Allocate by purpose with room to grow, keep a register of which range belongs to which environment, and remember that a subnet's usable size is set by the provider or the cloud, not by the RFC: some reserve five addresses per subnet rather than two.",
  "code": r"""import ipaddress

net = ipaddress.ip_network("10.0.1.0/24")
print(net.num_addresses, net.network_address, net.broadcast_address)   # 256 10.0.1.0 10.0.1.255
print(len(list(net.hosts())))                                          # 254 usable

for prefix in (22, 24, 28):
    n = ipaddress.ip_network(f"10.0.0.0/{prefix}")
    print(f"/{prefix}", n.num_addresses, "addresses,", len(list(n.hosts())), "hosts")
# /22 1024 addresses, 1022 hosts
# /24 256 addresses, 254 hosts
# /28 16 addresses, 14 hosts

# the overlap check that belongs in a review
used = [ipaddress.ip_network(x) for x in ("10.0.0.0/16", "10.1.0.0/16")]
candidate = ipaddress.ip_network("10.1.4.0/24")
print(any(candidate.overlaps(u) for u in used))    # True: this range is already taken""",
  "lang": "python"},
 {"name": "SO_REUSEADDR, SO_REUSEPORT and the options that matter",
  "body": "A handful of socket options explain most of the surprises in a server. `SO_REUSEADDR` lets a process bind a port that is still in TIME_WAIT from a previous run, which is why a restart does not fail with address already in use; it does not let two live listeners share the port. `SO_REUSEPORT` does, and it is how several worker processes accept on the same port with the kernel distributing connections, which spreads load without a master process. `TCP_NODELAY` disables Nagle's algorithm, which batches small writes and can add up to 40ms of delay to an interactive request that writes headers and body separately; it is the right default for request-response protocols and the wrong one for bulk transfer. `SO_KEEPALIVE` enables TCP keepalive probes, whose default idle time is two hours, which is far too long to keep a NAT mapping alive, so set the idle time as well as the flag. `SO_RCVBUF` and `SO_SNDBUF` set buffer sizes, and setting them badly can disable the kernel's autotuning, which is usually better than your guess. `SO_LINGER` changes close behaviour and can turn a clean close into a reset, which is occasionally what you want and usually a mistake.",
  "code": r"""import socket

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # restart over TIME_WAIT
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # no Nagle delay on small writes
s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 120)    # Linux: seconds idle
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 30)    # then every 30s
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)       # give up after 3
s.bind(("0.0.0.0", 0))            # 0 asks the kernel for a free port
s.listen(512)                                              # the accept queue depth

print(s.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY))   # 1
print(s.getsockname())                                        # ('0.0.0.0', 41234), for example
s.close()

# SO_REUSEPORT is what several worker processes set so the kernel spreads accepts
# SO_LINGER with a zero timeout sends a reset instead of a graceful close: use sparingly""",
  "lang": "python"},
 {"name": "IPv6: what changes when the addresses are 128 bits",
  "body": "IPv6 is not IPv4 with longer addresses, and the differences that bite are operational. There is no NAT in the protocol, so every device can have a globally routable address and the firewall, not the router, is what decides who can reach it; a host that is firewalled correctly is as private as one behind NAT, and a host that is not is exposed. Addresses are written in eight groups of four hex digits with `::` collapsing one run of zeros, and the ranges worth recognising are 2000::/3 for global, fe80::/10 for link-local, and fc00::/7 for private use. Hosts usually configure themselves with SLAAC from router advertisements, so there is no DHCP server to blame when an address is missing, and ICMPv6 is not optional: neighbour discovery and path MTU discovery both depend on it, so a firewall that drops all ICMPv6 breaks the network in ways that look random. Every link must carry 1,280 bytes, so the MTU floor is higher and fragmentation is the sender's job. And a server should listen on `::` with dual-stack enabled rather than on `0.0.0.0`, or IPv6 clients fall back to IPv4 after a failed attempt, which adds a round trip to every request from those clients.",
  "code": r"""import ipaddress, socket

print(ipaddress.ip_address("2001:db8::1").exploded)
# 2001:0db8:0000:0000:0000:0000:0000:0001

for net in ("2000::/3", "fe80::/10", "fc00::/7", "::1/128"):
    print(net, ipaddress.ip_network(net).num_addresses)
# 2000::/3  global unicast
# fe80::/10 link-local, one per interface, never routed
# fc00::/7  unique local, the private range

# dual stack: bind one socket on ::, and the kernel accepts both families
s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)   # accept IPv4 too
s.bind(("::", 0))
s.listen(128)
print(s.getsockname())                                     # ('::', 41235, 0, 0)
s.close()

# and the MTU floor: 1280 bytes on every IPv6 link, so MSS is 1280 - 40 - 20 = 1220""",
  "lang": "python"}
])
