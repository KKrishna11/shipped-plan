# -*- coding: utf-8 -*-
"""Deep page: Routing."""

from diagrams import chain, steps

PAGE = {
 "title": "Routing",
 "standfirst": "Routing is how a packet that knows only its destination finds a path. Every hop makes the same decision from the same kind of table, and almost every network outage is a table that was right a minute ago. This page is the decision, the tables it comes from, and the failures that look like application bugs.",
 "what": {
  "plain": "A router holds a table of destinations, each with a next hop and a preference, and forwards each packet to the most specific entry that matches. That is longest prefix match: a route for 10.0.0.0/8 is a fallback, and 10.1.2.0/24 wins for anything inside it. The table is filled by connected routes, by static configuration, and by protocols that learn from neighbours. The same decision happens inside a cloud VPC, in a container network and on the internet, at very different scales.",
  "picture": "A private subnet can reach the database but not the internet. The instance has an address, the security group allows outbound, and the application still times out on an external API. The subnet's route table has no route to a NAT gateway, so packets for anything outside the VPC have nowhere to go, and the only evidence is a timeout that looks exactly like a firewall block.",
  "aside": "Routing problems present as three symptoms: nothing works from one subnet, one direction works and the other does not, or everything works until a path changes. Each points at a different table. The first is a missing route, the second is a stateful device or an asymmetric path, and the third is convergence.",
 },
 "why": {
  "problem": "A service works in staging and times out in production, or works from one environment and not another. The application metrics are clean, the process is listening, and the packets never arrive. Without the routing table in your head, this looks like an application bug and gets debugged as one for hours.",
  "before": "Before cloud networks, routing was a network team's job with a change process, and application engineers rarely saw a route table. The change came when VPCs and container networks made routing a configuration file in the same repository as the code, which means the application engineer is now the person who breaks it.",
  "aside": "The most useful habit is to trace one packet: source address, destination address, which table each hop consults, and which rule matched. Almost every routing incident resolves the moment someone writes those four things down for the failing flow.",
 },
 "concepts": [
  {"name": "The routing table and longest prefix match",
   "body": "A routing table is a list of destinations in CIDR form, each with a next hop, an interface and a metric. For each packet the router picks the entry with the longest prefix that matches the destination, because a more specific route is a more precise statement about where that address lives. Ties between routes with the same prefix are broken by metric or administrative distance, which is how a static route can override a learned one. The consequence that catches people is that adding a broader route never overrides a narrower one, so a stale /24 keeps winning over a new /16 no matter how many times you add it.",
   "code": r"""# reading a table, and which entry a packet to 10.1.2.7 uses
ip route show
# default via 203.0.113.1 dev eth0
# 10.0.0.0/8 via 10.0.1.1 dev eth1        <- matches, but not the longest
# 10.1.2.0/24 dev eth2                    <- wins: 24 bits beats 8

ip route get 10.1.2.7
# 10.1.2.7 dev eth2 src 10.1.2.10 uid 0   <- the answer, without guessing

# the same idea in a cloud route table
aws ec2 describe-route-tables --filters Name=vpc-id,Values=vpc-0a1b
# 10.0.0.0/16 local, 0.0.0.0/0 nat-0f2c""",
   "lang": "bash"},
  {"name": "Default routes, metrics and route selection",
   "body": "A default route is a /0, the least specific entry possible, and it is what makes a host able to reach anything it does not have a specific route for. Metrics decide between routes to the same destination: a lower metric wins, and the metric usually encodes link speed, hop count or an operator's preference. Administrative distance sits above that, deciding whether a static route beats a learned one, which is why a static route left in place after a migration can silently pin traffic to an old path. The failure mode is a table where everything looks correct in isolation and the wrong entry wins, which is why reading the effective route for a specific address beats reading the whole table.",
   "code": r"""# two routes to the same place, and the metric decides
ip route show 10.5.0.0/16
# 10.5.0.0/16 via 10.0.1.1 dev eth1 metric 100    <- used
# 10.5.0.0/16 via 10.0.2.1 dev eth2 metric 200

# the default route, and what happens without one
ip route show default
# default via 203.0.113.1 dev eth0 proto static
# no default -> packets to any external address fail with 'network is unreachable'""",
   "lang": "bash"},
  {"name": "How a packet travels: ARP, next hop and TTL",
   "body": "A host does not send a packet to the final destination; it sends it to the next hop's hardware address, which it finds with ARP on the local segment. That is why a routing problem inside a subnet looks like an ARP problem, and why a duplicate IP produces intermittent failures that move between hosts. Every packet also carries a TTL, decremented at each hop, which exists to stop loops from circulating forever; when it reaches zero the router sends back an ICMP time exceeded, and traceroute works by exploiting exactly that. A routing loop shows up as a TTL exhausted message and a path that repeats the same two hops.",
   "code": r"""# the next hop is resolved with ARP, not with routing
ip neigh show dev eth0
# 10.0.1.1 lladdr 02:42:0a:00:01:01 REACHABLE

# TTL, and how a loop reveals itself
traceroute -n 10.9.9.9
#  1  10.0.1.1
#  2  10.0.2.1
#  3  10.0.1.1     <- the same two hops repeating is a loop
# 30  10.0.2.1     <- and it ends at the TTL limit, not at the destination""",
   "lang": "bash"},
  {"name": "BGP: how networks exchange routes",
   "body": "The internet is held together by BGP, where each network announces the address ranges it can reach and each router picks a path based on policy rather than distance. That is the important difference from an interior protocol: BGP chooses on attributes an operator set, such as which provider to prefer, how many networks deep a path is, and which communities a route carries. The consequences are that a misconfiguration can announce a range you do not own and take traffic away from its real owner, and that convergence after a change is measured in seconds to minutes rather than milliseconds. Anycast and multi-homing both work by manipulating what BGP announces.",
   "code": r"""# what a BGP announcement is, in the shape you will see it
# prefix 203.0.113.0/24  next-hop 198.51.100.1  AS path 64500 64501
# longer AS path is usually less preferred, and local preference beats it

# the failure everyone remembers: an announcement for a prefix you do not own
# and the check that limits the damage, a prefix filter on both sides
ip prefix-list MY_ROUTES permit 203.0.113.0/24
neighbor 198.51.100.1 prefix-list MY_ROUTES out""",
   "lang": "bash"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Anycast, and routing as a defence",
   "body": "Anycast announces the same address from many locations, so the network delivers each client to the nearest one. There is no failover step: when a location withdraws its announcement, routing converges and traffic moves, which is measured in seconds rather than in DNS TTLs. That is why DNS resolvers and DDoS scrubbing networks use it. The cost is that a session is pinned to one location for its lifetime, so a mid-session withdrawal drops connections rather than moving them, and the address must be the same everywhere, which rules out anything that needs per-location state to be addressed directly.",
   "code": r"""# one address, announced from three places
# 203.0.113.10/32 announced from Mumbai, Dublin, Virginia
# a client in Pune reaches Mumbai because that is the shortest path the network chose

# and the withdrawal, which is the failover
# Mumbai stops announcing -> BGP converges -> the same client now reaches Dublin
# existing connections to Mumbai are dropped, not migrated""",
   "lang": "bash"},
 {"name": "Cloud routing: subnets, route tables and gateways",
   "body": "A cloud VPC is a router with a table per subnet, plus gateways that stand in for the functions a physical network would do. The local route makes every subnet reachable from every other, an internet gateway connects a public subnet, a NAT gateway gives a private subnet outbound access without inbound, and peering or transit gateways connect VPCs. The failures are almost always one of three: a private subnet with no NAT route, a security group that allows the traffic but a network ACL that does not, or two VPCs with overlapping address ranges that cannot be peered at all. Each of those produces a timeout rather than an error, which is why they are debugged as application problems.",
   "code": r"""# the four entries that decide whether a private subnet can reach the internet
# 10.0.0.0/16   local                 <- inside the VPC
# 0.0.0.0/0     nat-0f2c              <- outbound through NAT
# 10.1.0.0/16   pcx-0a91              <- another VPC, peered
# (nothing)                           <- and this is what breaks it

# the check that separates routing from firewalls
aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=subnet-0b3f
# and the one that shows the effective security rules
aws ec2 describe-network-acls --filters Name=association.subnet-id,Values=subnet-0b3f""",
   "lang": "bash"},
 {"name": "Overlay networks and encapsulation",
   "body": "An overlay network carries packets inside other packets, so two hosts can share a virtual address space that the physical network knows nothing about. VXLAN is the common example: it wraps an Ethernet frame in UDP, with a 24 bit identifier that lets millions of virtual networks share the same underlay. Kubernetes and most cloud container networks are overlays for exactly this reason, because pods need addresses that do not depend on which host they land on. The costs are a smaller effective MTU, since the outer headers consume bytes, and a debugging problem, because a capture on the physical interface shows encapsulated traffic that the tools you know do not decode by default.",
   "code": r"""# the same packet, before and after encapsulation
# inner: 10.244.1.7:51234 -> 10.244.2.9:8080
# outer: 172.16.4.11:4789 -> 172.16.7.22:4789   (UDP, VXLAN, vni 1024)

# which is why overlay MTUs are smaller than 1500, and why large requests hang
ip link show vxlan0 | grep mtu
# mtu 1450     <- 50 bytes consumed by the outer headers

# and the capture that shows the inner packet
tcpdump -i eth0 -nn udp port 4789 -X""",
   "lang": "bash"},
 {"name": "Routing failover and convergence",
   "body": "A route that points at something dead is worse than no route, because packets are delivered into a hole instead of failing at the sender. Failover is therefore about detecting the failure and withdrawing the route quickly, and the speed of that is convergence. Interior protocols converge in seconds; BGP can take a minute or more, which is why anycast plus BFD or a health-checked load balancer sits in front of anything that needs fast failover. The subtle failure is asymmetric routing: the request takes one path and the response takes another, so a stateful firewall sees half a conversation and drops it, and the symptom is a connection that establishes and then hangs.",
   "code": r"""# withdraw the route when the target stops answering
# a health check that withdraws the announcement, not one that only marks a host down
ip route replace 10.9.0.0/16 via 10.0.2.1 metric 100
# and BFD, which detects a dead neighbour in milliseconds instead of seconds
bfd echo-interval 300ms

# asymmetric routing, and the firewall that breaks it
# request  client -> fw-a -> server
# response server -> fw-b -> client    <- fw-b never saw the SYN, so it drops the reply""",
   "lang": "bash"},
])

PAGE["worked"] = [
 {"title": "The private subnet that could not reach anything",
  "problem": "A new service is deployed into a private subnet. It can reach the database in the same VPC. Every call to an external API times out after thirty seconds. The security group allows all outbound traffic, and the application logs show the request starting and never completing.",
  "steps": [
   {"text": "Test from the instance, not from your laptop, because the subnet is the suspect.",
    "code": r"""curl -m 5 -s -o /dev/null -w '%{http_code} %{time_total}\n' https://api.example.com
# 000 5.001     <- no connection, and no error from the application""",
    "lang": "bash"},
   {"text": "Read the effective route for the destination, which is the table that matters.",
    "code": r"""ip route get 203.0.113.50
# RTNETLINK answers: Network is unreachable""",
    "lang": "bash"},
   {"text": "Confirm the subnet has no route to a NAT gateway, which is the mechanism.",
    "code": r"""aws ec2 describe-route-tables --filters Name=association.subnet-id,Values=subnet-0b3f
# routes: 10.0.0.0/16 local     <- and nothing else""",
    "lang": "bash"},
   {"text": "Add the route to a NAT gateway that is in a public subnet, and confirm the gateway's own routing.",
    "code": r"""# 0.0.0.0/0 -> nat-0f2c, and nat-0f2c sits in a public subnet with an internet gateway route""",
    "lang": "bash"},
   {"text": "Verify from the instance with the same command.",
    "code": r"""# before: 000 after 5.001s, network unreachable
# after:  200 in 0.086s, and the NAT gateway's bytes-out metric moves""",
    "lang": "bash"}],
  "final": "A private subnet with only the local route had no path to the internet, and the security group was irrelevant because the packet never left the subnet. A NAT gateway route fixed it, and the metric that would have caught it is the gateway's own traffic counters."},
 {"title": "The stale route that pinned traffic to a dead datacentre",
  "problem": "A migration moves a service from one datacentre to another. Everything works for three weeks. Then the old datacentre loses power and half the traffic to the service fails, even though the service is healthy in the new location.",
  "steps": [
   {"text": "Find which path the failing traffic actually takes, rather than which path it should.",
    "code": r"""ip route get 10.20.4.11
# 10.20.4.11 via 10.0.9.1 dev eth1   <- the old datacentre's router""",
    "lang": "bash"},
   {"text": "Read the table for a more specific route that beats the new one.",
    "code": r"""ip route show | grep 10.20
# 10.20.4.0/24 via 10.0.9.1 metric 50     <- a leftover /24 from the migration
# 10.20.0.0/16 via 10.0.5.1 metric 10     <- the new route, less specific, so it loses""",
    "lang": "bash"},
   {"text": "Confirm the history, because a route like this is always somebody's good idea at the time.",
    "code": r"""git log -S'10.20.4.0/24' -- network/routes.yaml
# added during the migration 'temporarily', with no removal ticket""",
    "lang": "bash"},
   {"text": "Remove the specific route, and add the check that stops the next one surviving.",
    "code": r"""ip route del 10.20.4.0/24 via 10.0.9.1
# and a CI check: no route may reference a datacentre not in the active list""",
    "lang": "bash"},
   {"text": "Verify from the affected clients and confirm the path.",
    "code": r"""# before: 50% of clients failing, path via 10.0.9.1
# after:  0% failing, path via 10.0.5.1, and the old datacentre removed from the config""",
    "lang": "bash"}],
  "final": "A temporary /24 route from the migration outlived the migration and beat the new /16 by longest prefix match. Removing it restored the intended path, and a CI check now fails any route that references a retired site."},
 {"title": "The VPN that broke because two networks used the same addresses",
  "problem": "A company connects its office network to a cloud VPC with a VPN. The tunnel is up, the configuration matches on both sides, and some hosts are reachable while others are not. The ones that fail are always the same hosts.",
  "steps": [
   {"text": "Compare the address ranges on both sides, because overlap is the failure that looks partial.",
    "code": r"""# office: 10.20.0.0/16     vpc: 10.20.8.0/24
# the VPN can only route what it can distinguish, and these overlap""",
    "lang": "bash"},
   {"text": "Confirm which hosts fail, because they are the ones inside the overlap.",
    "code": r"""# office hosts 10.20.8.x are unreachable from the VPC, and vice versa
# everything else works, which is why the tunnel looks healthy""",
    "lang": "bash"},
   {"text": "Check the tunnel's route table, which will show the overlap resolved in one direction.",
    "code": r"""# the VPN advertised 10.20.0.0/16 and the VPC's own 10.20.8.0/24 won by longest match
# so packets for 10.20.8.10 stayed inside the VPC""",
    "lang": "bash"},
   {"text": "Renumber the smaller side, because the overlap cannot be routed around.",
    "code": r"""# move the VPC to 10.60.0.0/16, update the peering and the security rules
# and keep the old range reserved so it cannot be reused by accident""",
    "lang": "bash"},
   {"text": "Verify both directions and add the check that prevents a repeat.",
    "code": r"""# before: 41 hosts unreachable each way
# after:  0, and a CI check that no two networks in the inventory overlap""",
    "lang": "bash"}],
  "final": "Overlapping address ranges cannot be routed, so the tunnel worked for everything outside the overlap and failed inside it. Renumbering the VPC fixed it, and an overlap check in the inventory prevents the next one."},
 {"title": "The loop that showed up as high latency",
  "problem": "Calls between two services became slow for about 30 seconds at a time, then recovered. Latency graphs show spikes with no errors, and the network team reports no packet loss and no link saturation.",
  "steps": [
   {"text": "Trace the path, because a repeating hop is the signature of a loop.",
    "code": r"""traceroute -n 10.9.9.9
# 1 10.0.1.1  2 10.0.2.1  3 10.0.1.1  4 10.0.2.1 ...
# 30 10.0.2.1     <- ends at the TTL limit""",
    "lang": "bash"},
   {"text": "Find the two routes that point at each other.",
    "code": r"""# 10.9.0.0/16 via 10.0.1.1 on router A
# 10.9.0.0/16 via 10.0.2.1 on router B     <- and B's next hop is A""",
    "lang": "bash"},
   {"text": "Explain the thirty second recovery, because a static loop does not heal.",
    "code": r"""# the route was learned, and the protocol withdrew it after hold-down
# so the loop existed for the duration of the hold-down timer, then disappeared""",
    "lang": "bash"},
   {"text": "Break the loop at the source: fix the advertisement and shorten the hold-down.",
    "code": r"""# correct the advertisement on B so it does not point back at A
# and reduce the hold-down so a bad route cannot persist for 30s""",
    "lang": "bash"},
   {"text": "Verify with the same trace and a latency check.",
    "code": r"""# before: path repeating two hops, p99 spikes to 30s every few minutes
# after:  path is three distinct hops, p99 flat at 12ms for 24 hours""",
    "lang": "bash"}],
  "final": "Two routers pointed at each other for the same prefix, and packets circulated until the TTL expired. Fixing the advertisement and shortening the hold-down removed both the loop and the thirty second windows it lived for."},
]

PAGE["mistakes"] = [
 {"title": "Assuming a firewall when the packet never arrives",
  "wrong": "The call times out, so open the security group wider, and it still times out.",
  "right": "Read the effective route for the destination first, because a missing route fails before any firewall is consulted.",
  "why": "A private subnet with no route to a gateway produces a timeout that is indistinguishable from a block, and widening rules changes nothing. You catch it with ip route get for the exact destination, which either names a next hop or says the network is unreachable."},
 {"title": "Adding a broader route to override a specific one",
  "wrong": "Traffic is going to the wrong place, so add a /16 that covers everything, and the /24 keeps winning.",
  "right": "Find the most specific matching route and remove or correct it, because longest prefix match means a broader route can never override it.",
  "why": "A leftover route from a migration is more specific than the new one and silently pins traffic to a dead path. You catch it with ip route get on a failing address, which prints the route that actually wins rather than the one you expect."},
 {"title": "Debugging routing from an application dashboard",
  "wrong": "Latency and error rate are the only signals, so a routing change looks like a code regression and gets bisected through deploys.",
  "right": "Trace the path and read the tables: ip route get, traceroute, and the gateway's own metrics, which show traffic that never reached the application.",
  "why": "Packets that are dropped or looped never appear in application metrics, so the application looks innocent and the deploy history looks guilty. You catch it by checking whether the destination's gateway counters move at all when the request is made."},
 {"title": "Overlapping address ranges between networks",
  "wrong": "Connect two networks with a VPN or peering without comparing their CIDRs, because the tunnel comes up and most traffic works.",
  "right": "Keep an address inventory and check for overlap before connecting, because overlapping ranges cannot be routed and must be renumbered.",
  "why": "The tunnel works for everything outside the overlap, so the failure looks partial and random rather than structural. You catch it by comparing the ranges first, and by noticing that the unreachable hosts are exactly the ones inside the intersection."},
 {"title": "Assuming a route withdrawal is instant",
  "wrong": "Point a route at a standby and expect traffic to move in milliseconds, because the configuration change was instant.",
  "right": "Measure convergence: use a health check that withdraws the announcement, and BFD or anycast where seconds matter.",
  "why": "BGP convergence takes seconds to minutes, and during that window some traffic goes to a dead path, which looks like an intermittent outage with no pattern. You catch it by timing a drill from the failure to the last failed request, not from the configuration change to the next config push."},
]

PAGE["interview"] = [
 {"q": "What is longest prefix match and why does it matter?",
  "a": "A router picks the most specific route that matches the destination, so 10.1.2.0/24 beats 10.0.0.0/8 for an address inside it. It matters because a broader route can never override a narrower one, so a stale specific route keeps winning no matter how many correct broader routes you add. That is why the diagnostic is ip route get for the exact destination rather than reading the whole table."},
 {"q": "How do you find out why a packet is not arriving?",
  "a": "In order: read the effective route on the sender for that destination, check the next hop is reachable with ARP or a ping, trace the path to see where it stops, and read the counters on the gateway in between. That order matters because a missing route fails before any firewall, and a firewall rule that looks wrong is often irrelevant because the packet never got there."},
 {"q": "What is the difference between a default route and a specific route?",
  "a": "A default route is 0.0.0.0/0, the least specific entry, which catches everything without a better match. A specific route is a longer prefix for a known destination. The default is what lets a host reach anything it does not know about, and its absence is why a private subnet with only a local route cannot reach the internet at all."},
 {"q": "How does BGP differ from an interior routing protocol?",
  "a": "BGP chooses paths by policy rather than by distance: attributes an operator sets, such as local preference, AS path length and communities, decide which announcement wins. Interior protocols optimise for a metric like cost. That is why a misconfiguration in BGP can announce a prefix you do not own, and why convergence is measured in seconds to minutes rather than milliseconds."},
 {"q": "How does anycast give you failover without DNS?",
  "a": "By announcing the same address from several locations, so the network delivers each client to the nearest one. When a location withdraws its announcement, routing converges and new connections go elsewhere, which takes seconds instead of a DNS TTL. The limitation is that existing connections to the withdrawn location are dropped rather than moved, so sessions do not survive a withdrawal."},
 {"q": "Why does a private subnet need a NAT gateway?",
  "a": "Because it has no public address, so it cannot send traffic to the internet directly and cannot receive a reply if it did. A NAT gateway sits in a public subnet, translates the source address, and keeps the mapping, so outbound connections work while inbound connections remain impossible. Without a route to it, packets for external addresses have no next hop and fail before any firewall rule matters."},
 {"q": "What is an overlay network and what does it cost?",
  "a": "A network built by encapsulating packets inside other packets, so hosts can share a virtual address space independent of the physical topology. VXLAN wraps frames in UDP with a 24 bit network identifier. It costs MTU, because the outer headers consume bytes and large packets can hang, and it costs debuggability, because a capture on the physical interface shows encapsulated traffic."},
 {"q": "What is asymmetric routing and why does it break things?",
  "a": "When the request and the response take different paths, usually because of multiple links or policy routing. It breaks any stateful device in the path: a firewall that did not see the SYN drops the response as invalid, and the connection establishes and then hangs. The fix is to make the path symmetric, or to place the stateful device where it sees both directions."},
 {"q": "How do you plan for route convergence during a failure?",
  "a": "By measuring it, then choosing a mechanism that meets the requirement. Interior protocols converge in seconds, BGP in tens of seconds to minutes, and anycast withdrawal plus a health check is faster than DNS. If the requirement is sub-second, the answer is usually a load balancer with health checks in front, rather than a routing protocol, because the routing layer cannot promise that."},
 {"q": "What would you check first when one subnet cannot reach another?",
  "a": "Whether the route exists in both directions, because routing is directional and a return path missing is the most common cause. Then whether the ranges overlap, which makes the route ambiguous, then the network ACL and security group, which are evaluated after routing. A timeout with a correct route in both directions points at the stateful device, not at the table."},
]

PAGE["practice"] = [
 {"task": "Trace one failing flow end to end: the effective route on the sender, the next hop's reachability, the path, and the counters on the gateway. Write down which rule matched at each hop.",
  "good": "You can name the exact table entry that decided the flow and where it stopped, without guessing at firewalls. If the answer was a missing route, you also know which route to add and which gateway it should point at."},
 {"task": "Build a routing table with a deliberate stale specific route and a correct broader one, then find which wins and why.",
  "good": "ip route get shows the specific route winning, you can explain longest prefix match from that output, and removing the stale entry restores the intended path. You also know why adding another broader route would not have helped."},
 {"task": "Time a route failover: withdraw a route and measure from the failure to the last failed request.",
  "good": "You have a number in seconds, not an assumption, and you know whether it came from the protocol's convergence or from a hold-down timer. If the number is too slow for the requirement, you can say which mechanism would be faster and what it costs."},
]

PAGE["next"] = [
 ["Kubernetes: cluster networking and the pod network model", "https://kubernetes.io/docs/concepts/cluster-administration/networking/"],
 ["AWS: VPC route tables and gateway types", "https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html"],
 ["Cloudflare: what is anycast networking", "https://www.cloudflare.com/learning/cdn/glossary/anycast-network/"],
 ["RFC 4271: BGP version 4 specification", "https://www.rfc-editor.org/rfc/rfc4271.html"],
]

COMPANY = [
 {"title": "A platform team that made routing part of the repository",
  "context": "A platform team running a VPC per environment, three peered networks and a VPN to two offices, with all routing in the console. A migration left a specific route behind, and three weeks later a datacentre outage sent half the traffic to a dead path. The work after that incident was to put route tables in version control with a check for overlap and for references to retired sites.",
  "flow": [
   {"step": "Find the route that wins, not the route that should, for a failing address.",
    "code": r"""ip route get 10.20.4.11
# 10.20.4.11 via 10.0.9.1 dev eth1     <- the retired datacentre"""},
   {"step": "Put the tables in the repository, one file per environment, generated into the cloud.",
    "code": r"""# network/prod/routes.yaml
# - dest: 10.20.0.0/16  target: tgw-0a91
# - dest: 0.0.0.0/0     target: nat-0f2c"""},
   {"step": "Add the two checks that would have caught this specific incident.",
    "code": r"""# 1. no route may reference a site not in sites.yaml (which lists active datacentres)
# 2. no two networks in the inventory may overlap"""},
   {"step": "Make a route change a reviewed diff, with the effective route printed for a sample of destinations.",
    "code": r"""# CI step: for each service in the inventory, print ip route get <its peer>
# and fail if the chosen next hop differs from the declared intent"""},
   {"step": "Verify by re-running the datacentre failure as a drill.",
    "code": r"""# before: 50% of traffic failing for 22 minutes
# after:  0% failing, convergence 40s, and the drill is now quarterly"""},
  ],
  "failures": [
   {"what": "A temporary /24 route added during a migration was never removed.",
    "why": "It was more specific than the new /16, so longest prefix match sent half the traffic to a datacentre that was about to be retired, and the failure only appeared when that site lost power.",
    "fix": "Route tables are now in version control, and a check fails any route that references a site not listed as active."},
   {"what": "Two networks had overlapping address ranges, discovered only when a VPN was connected.",
    "why": "Overlapping ranges cannot be routed, so the tunnel worked for everything outside the overlap and failed for the hosts inside it, which looked like a partial and random problem.",
    "fix": "An address inventory with an overlap check in CI, and a reserved range policy so retired ranges are never reused."},
   {"what": "Nobody had measured how long a route withdrawal took.",
    "why": "The runbook assumed failover was instant, so the on-call engineer waited for a recovery that took forty seconds and escalated during it.",
    "fix": "The drill now records the time from the failure to the last failed request, and the runbook states it."},
  ],
  "question": "Why not move everything to a transit gateway and forget the tables? Because the gateway solves connectivity, not intent, and a stale specific route beats a correct broad one in any topology. The tables are the intent, so they belong in review."},
 {"title": "A SaaS product that moved its front door to anycast",
  "context": "A SaaS product serving customers in four regions from one region, with a DNS-based failover that took eight minutes to take effect. Customers in Asia had 240ms latency and a failover that depended on resolver behaviour. The team moved the front door to anycast with health-checked withdrawal, which changed both the latency and the failure mode.",
  "flow": [
   {"step": "Measure what DNS failover actually costs, because the TTL is not the whole story.",
    "code": r"""# dig TTL 30s, but 6 of 20 public resolvers held the answer past 300s
# measured failover: 8m12s from region loss to last failed request"""},
   {"step": "Announce one address from four locations, with health checks that withdraw on failure.",
    "code": r"""# 203.0.113.10/32 from Mumbai, Dublin, Virginia, Sydney
# withdrawal when the local health check fails for 3 consecutive probes"""},
   {"step": "Accept the limitation that connections do not survive a withdrawal, and design for it.",
    "code": r"""# clients retry idempotent requests on connection reset, and the session cookie is signed
# so a retry landing in another region works without a shared session store"""},
   {"step": "Measure the new failover, from the client, during a real withdrawal drill.",
    "code": r"""# from region loss to last failed request: 14s, and p99 latency for Asia 240ms -> 38ms"""},
   {"step": "Keep DNS as the layer that picks the address, and anycast as the layer that survives a loss.",
    "code": r"""# DNS TTL is now 300s, because failover no longer depends on it"""},
  ],
  "failures": [
   {"what": "Failover depended on DNS TTLs that public resolvers did not honour.",
    "why": "The documented failover was 30 seconds and the measured one was over eight minutes, so every incident had a long tail of clients hitting a dead region.",
    "fix": "Anycast with health-checked withdrawal, so failover is a routing change rather than a DNS change, and the TTL stopped being load-bearing."},
   {"what": "Sessions were stored in the region that issued them.",
    "why": "A withdrawal moved new connections to another region, where the session did not exist, so users were logged out during every failover.",
    "fix": "Signed session cookies with no server-side state, and a shared store only for the data that must be consistent across regions."},
   {"what": "The health check tested the process, not the path.",
    "why": "A region with a broken upstream still answered its own health check, so it kept receiving traffic and returning errors instead of withdrawing.",
    "fix": "The withdrawal condition now includes a synthetic transaction through the region's own dependencies."},
  ],
  "question": "Why keep DNS at all? Because anycast needs an address to announce, and DNS is still how a customer finds it and how a region is added without changing client configuration. The difference is that DNS now selects the address and anycast survives the loss of a location."},
]

PROJECTS = [
 {"title": "Trace one failing flow through the tables",
  "brief": "Take a flow that fails across a network boundary and trace it hop by hop: the effective route on the sender, the next hop's reachability, the path, and the counters on the gateway. Write down which entry matched at each hop.",
  "time": "An afternoon",
  "stack": "ip route, arp or ip neigh, traceroute or mtr, and access to the gateway's metrics",
  "steps": [
   {"text": "Read the effective route for the exact destination, not the whole table.",
    "code": r"""ip route get 10.20.4.11"""},
   {"text": "Check the next hop is reachable at layer two.",
    "code": r"""ip neigh show dev eth1 | grep 10.0.9.1"""},
   {"text": "Trace the path and look for a repeat or a stop.",
    "code": r"""mtr -rwzc 20 10.20.4.11"""},
   {"text": "Read the gateway's counters for the flow, which shows traffic that never reached the application.",
    "code": r"""# bytes out on the NAT gateway, and the security group's rejected packet count"""},
  ],
  "done": ["The winning route named, with the prefix that made it win",
           "The hop where the packet stops, or proof that it arrives",
           "A written table of what each hop consulted and matched",
           "The fix, and the metric that would have shown it in a minute"],
  "learn": "Routing is directional and specific, so the answer is almost always the exact entry that matched rather than the table as a whole."},
 {"title": "Break a route on purpose",
  "brief": "In a lab, add a specific route that points at a dead next hop, confirm it beats the correct broader route, and then remove it and watch the path return.",
  "time": "An evening",
  "stack": "Linux network namespaces or two containers, and iproute2",
  "steps": [
   {"text": "Build two paths to the same destination, one broad and correct, one specific and dead.",
    "code": r"""ip route add 10.9.0.0/16 via 10.0.1.1
ip route add 10.9.4.0/24 via 10.0.9.9"""},
   {"text": "Prove which one wins, and why.",
    "code": r"""ip route get 10.9.4.7     # via 10.0.9.9, the /24"""},
   {"text": "Watch the failure, and confirm the broader route is irrelevant.",
    "code": r"""ping -c 3 10.9.4.7       # 100% loss, even though the /16 is correct"""},
   {"text": "Remove the specific route and confirm the path.",
    "code": r"""ip route del 10.9.4.0/24; ip route get 10.9.4.7   # via 10.0.1.1"""},
  ],
  "done": ["A reproducible failure caused only by a more specific route",
           "The output of ip route get before and after, showing which entry wins",
           "An explanation of why adding another broader route would not have helped",
           "A check you could add to CI to catch a stale specific route"],
  "learn": "Longest prefix match makes specificity a form of priority, and a leftover specific route is a decision nobody remembers making."},
 {"title": "Measure convergence, then choose a mechanism",
  "brief": "Take a route that fails over, drill the failure, and measure from the failure to the last failed request. Then compare it with a health-checked load balancer in front and with anycast withdrawal, if you can build them.",
  "time": "A weekend",
  "stack": "Two backends, a router you control, and a load balancer you can health check",
  "steps": [
   {"text": "Drill the route failover and time it from the client.",
    "code": r"""# from the failure to the last failed request, in seconds"""},
   {"text": "Do the same with a health-checked balancer in front.",
    "code": r"""# and note the failure mode: refused connections rather than timeouts"""},
   {"text": "Compare the numbers against what the product promises.",
    "code": r"""# routing 40s, balancer 3s, DNS 8m: only one of these is a plan"""},
   {"text": "Write the choice down with the number next to it.",
    "code": r"""# 'failover must be under 5s, so the front door is a health-checked balancer'"""},
  ],
  "done": ["A measured failover time for at least two mechanisms",
           "The failure mode each one produces, timeouts versus refusals",
           "A written choice tied to a requirement rather than to a preference",
           "A drill that can be repeated, so the number stays true"],
  "learn": "Every layer has a convergence time, and the right question is which layer can meet the requirement rather than which one is more modern."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "The routing table and longest prefix match": {
  "svg": chain([
   {"t": "Packet", "s": "arrives with only a destination address", "f": "fails here: the source address decides nothing about the forward path"},
   {"t": "Table lookup", "s": "every entry is compared against the destination", "f": "fails here: a missing table means no route at all, and the packet is dropped at the sender"},
   {"t": "Longest prefix", "s": "the most specific matching entry wins", "f": "fails here: a stale /24 beats a correct /16 forever"},
   {"t": "Metric", "s": "breaks ties between equal prefixes", "f": "fails here: two routes with the same prefix and no metric is a coin flip"},
   {"t": "Next hop", "s": "the packet is sent to a neighbour, not the destination", "f": "fails here: an unreachable next hop needs ARP, and ARP failure looks like routing failure"},
   {"t": "Forwarded", "s": "the packet leaves toward the next router", "f": "fails here: the return path may not exist, and routing is directional"},
  ]),
  "caption": "One forwarding decision, and the five ways it goes wrong.",
  "steps": steps(
   ("Packet", "carries a destination and nothing about the path", "an IP header with source, destination and TTL", "the router has no knowledge of the flow, only of the destination, so two flows to the same address always take the same path unless policy says otherwise"),
   ("Table lookup", "compares the destination against every entry", "the destination address, and the table's prefixes", "a subnet with only a local route has no entry for anything external, so the packet is dropped at the sender with network unreachable before any firewall is consulted"),
   ("Longest prefix", "selects the most specific match", "the winning prefix, and its next hop", "a leftover /24 from a migration beats a correct /16 permanently, which is why adding a broader route never fixes a specific one"),
   ("Metric", "breaks ties between routes to the same prefix", "a cost, and an administrative distance", "two equal prefixes with no metric is a coin flip, and a static route with a low distance can pin traffic to a path an operator forgot about"),
   ("Next hop", "sends the packet to a neighbour's hardware address", "an ARP resolution, then a frame", "if the next hop does not answer ARP the packet never leaves, and the symptom looks like routing while the cause is layer two"),
   ("Forwarded", "moves the packet one hop closer", "the same packet with the TTL decremented", "the return path is a separate decision, so a correct forward route with no reverse route produces a connection that establishes and then hangs"),
  ),
 },
 "How a packet travels: ARP, next hop and TTL": {
  "svg": chain([
   {"t": "Application", "s": "writes to a socket with a destination address", "f": "fails here: a name that does not resolve never becomes an address"},
   {"t": "Route lookup", "s": "the kernel picks a next hop and an interface", "f": "fails here: no route means the write fails immediately with network unreachable"},
   {"t": "ARP", "s": "the next hop's hardware address is resolved", "f": "fails here: a duplicate IP makes ARP answers alternate between hosts"},
   {"t": "Frame sent", "s": "the packet leaves on the local segment", "f": "fails here: a switch with a stale table floods and the frame may never arrive"},
   {"t": "Hops", "s": "each router decrements the TTL and forwards", "f": "fails here: a loop repeats two hops until the TTL reaches zero"},
   {"t": "Destination", "s": "the packet arrives and the reply takes its own path", "f": "fails here: an asymmetric return path is dropped by a stateful device"},
  ]),
  "caption": "From a socket write to a reply, and where each layer can lose the packet.",
  "steps": steps(
   ("Application", "writes bytes to a socket", "a destination address, and a payload", "a hostname that fails to resolve never reaches the network layer at all, which is why DNS failures look like connection failures in application logs"),
   ("Route lookup", "chooses an interface and a next hop", "the winning route, and the source address", "with no matching route the kernel returns an error immediately, so this failure is fast and explicit rather than a timeout"),
   ("ARP", "resolves the next hop's hardware address on the segment", "an ARP request, and a reply with a MAC address", "a duplicate IP address makes two hosts answer, so traffic alternates and failures move between machines with no pattern"),
   ("Frame sent", "delivers the packet to the next hop", "an Ethernet frame, and a switch decision", "a switch with an incomplete forwarding table floods the frame, and a host that is not listening drops it silently"),
   ("Hops", "forwards the packet toward the destination", "the packet, with the TTL reduced by one at each hop", "a loop between two routers repeats until the TTL expires, which is why traceroute shows the same two hops over and over"),
   ("Destination", "receives the packet and replies", "a response, which takes its own routing decision", "the return path is chosen independently, so a stateful firewall that did not see the request drops the reply and the connection hangs after establishing"),
  ),
 },
}}

VIDEOS = {
 "The routing table and longest prefix match": {
  "id": "zKz8de2-nMA", "title": "Concepts of Using the Longest Match in the Routing Table",
  "channel": "Jennifer Breeding", "length": "3:31", "views": "17.7K",
  "why": "Three and a half minutes on why the most specific route wins and what that does to a table with overlapping entries. Short, and it is the exact rule that makes a stale /24 beat a correct /16."},
 "Default routes, metrics and route selection": {
  "id": "iK3y-5UhJrU", "title": "Amazon VPC Explained for Beginners: Subnets, Route Tables, NAT, Security Groups and NACLs",
  "channel": "Trustscrin CloudLab", "length": "12:21", "views": "2.9K",
  "why": "Twelve minutes showing a route table with a local entry and a default route, which is where most people meet route selection for the first time. Small channel at 2.9K views, and the clearest walkthrough of the pieces together."},
 "How a packet travels: ARP, next hop and TTL": {
  "id": "01ajHxPLxAw", "title": "Network Address Translation - Computerphile",
  "channel": "Computerphile", "length": "10:50", "views": "177.6K",
  "why": "Ten minutes on what happens to a packet's addresses as it crosses a boundary, which is the part of the journey people picture least clearly. It is about translation rather than ARP or TTL, so this page carries those two."},
 "BGP: how networks exchange routes": {
  "id": "wxL5q9Nut74", "title": "BGP Explained | Why BGP Exists and How It Works",
  "channel": "CBT Nuggets", "length": "12:48", "views": "10.6K",
  "why": "Thirteen minutes on why the internet needs a policy-based protocol and what an announcement actually is. It is the clearest short explanation of why BGP chooses differently from an interior protocol."},
 "Anycast, and routing as a defence": {
  "id": "ACKUOvzxFkI", "title": "Unicast vs Anycast Explained for Beginners",
  "channel": "Bit Byte Talks", "length": "10:56", "views": "619",
  "why": "Eleven minutes comparing the addressing modes, which is the concept anycast depends on. Small channel at 619 views, and the comparison is the useful part rather than a deep dive."},
 "Cloud routing: subnets, route tables and gateways": {
  "id": "LJNNMTicv1c", "title": "Amazon Virtual Private Cloud (VPC) Routing Deep Dive",
  "channel": "Digital Cloud Training", "length": "10:31", "views": "45.2K",
  "why": "Ten minutes on route tables, gateways and why a private subnet needs one to reach anything, which is the failure this page opens with. It is specific to one cloud, and the mechanics are the same everywhere."},
 "Overlay networks and encapsulation": {
  "id": "Jqm_4TMmQz8", "title": "Introduction to Cloud Overlay Networks - VXLAN",
  "channel": "David Mahler", "length": "15:14", "views": "171.5K",
  "why": "Fifteen minutes on why overlays exist and how VXLAN encapsulates a frame, including the MTU cost that breaks large requests. The clearest explanation here of what is actually inside the outer packet."},
 "Routing failover and convergence": {
  "id": "PyHAW7ZRjpw", "title": "What is BGP? A Simple Explanation Every Network Engineer Should Know",
  "channel": "The Art of Network Engineering", "length": "1:11:01", "views": "8.1K",
  "why": "Seventy minutes, and the part that matters here is how long a withdrawn announcement takes to stop being used. Long, so treat it as the reference for convergence rather than a first watch."},
}
