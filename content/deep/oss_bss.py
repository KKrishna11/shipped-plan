# -*- coding: utf-8 -*-
"""Deep page: OSS and BSS."""

from diagrams import chain, steps

PAGE = {
 "title": "OSS and BSS",
 "standfirst": "A telecom operator runs on two families of systems. BSS handles the customer and the money: products, orders, bills. OSS handles the network and the service: what equipment exists, what is provisioned, what is broken. The split is old, the boundary is genuinely blurry, and almost every large telco transformation is an argument about where it should sit.",
 "what": {
  "plain": "BSS is business support: the product catalogue, order capture, customer records, rating and billing, receivables and collections. OSS is operations support: network and service inventory, provisioning and activation, fault and performance management, and the assurance loop that turns alarms into tickets. Between them sits a flow that has to work: an order becomes a service, the service becomes a configuration on equipment, the equipment reports usage, and the usage becomes a bill. When people say OSS/BSS they usually mean that whole chain, not two boxes.",
  "picture": "A customer orders a business fibre line with a static IP and a guaranteed four-hour repair. The order is a BSS object with a price and a contract. Fulfilment needs OSS: is there fibre at that address, is there a port free, what configuration does the router need, who dispatches the engineer. Then billing needs to know the line is active and what it is rated at, and assurance needs to know that this line is under a four-hour SLA so its alarms jump the queue.",
  "aside": "The mental model: BSS is the customer's view of the business, OSS is the network's view of the business, and the integration between them is where the money is lost or made.",
 },
 "why": {
  "problem": "A telecom operator sells products that are delivered by physical and logical infrastructure it must also operate. Nothing about that is unusual until you try to keep the commercial view and the technical view consistent at millions of records, across vendors, over decades of accumulated systems. The failures are expensive and specific: a service billed but not working, a service working but not billed, a technician sent to an address with no port.",
  "before": "Historically these were separate departments with separate systems and a batch interface between them, and the reconciliation was a nightly job and a team of people. The shift to digital channels, virtualised networks and wholesale models made the lag expensive, because a customer expects activation in minutes and the batch runs at midnight.",
  "aside": "In an interview, the questions are about the chain and about reconciliation: what happens between an order and a bill, and how you would know if it broke. Anyone who can describe that flow with the systems named is credible in the domain.",
 },
 "concepts": [
  {"name": "OSS and BSS: the split that matters",
   "body": "The split is by concern, not by technology. BSS owns the commercial relationship: what was sold, to whom, at what price, and what they owe. OSS owns the operational reality: what exists, how it is configured, and whether it is working. The useful way to hold the boundary is to ask what a record means: an order line is commercial, a service instance is operational, and the mapping between them is the thing you maintain. Every large programme argues about where a new capability sits, and the argument is usually a sign that the mapping is unclear rather than that the split is wrong.",
   "code": r'''# the chain, named by the system that owns each step
# BSS:  product catalogue -> quote -> order -> customer -> bill -> payment
# OSS:  service inventory -> resource inventory -> provisioning -> activation
# interface: order line  <->  service instance  <->  resource configuration''',
   "lang": "text"},
  {"name": "The customer journey: order to bill to assure",
   "body": "The end to end flow is the domain. An order is captured and decomposed into order lines; each line maps to a service specification; fulfilment checks feasibility, allocates resources, configures them, and reports completion; billing is told the service is active with its characteristics; assurance monitors the service against its SLA. Each handoff is a place where a record can be lost, duplicated or left in an intermediate state forever, which is why order fallout and stuck orders are a permanent operational topic.",
   "code": r'''order line  ->  service order  ->  work order(s)  ->  resource allocation
            ->  activation      ->  service active ->  billing activation
            ->  assurance enrolment (SLA, monitoring)

# the states that hurt: "in progress" for days, "completed" with no activation,
# "active" in billing with no service instance in inventory''',
   "lang": "text"},
  {"name": "BSS: product catalogue, order management, billing",
   "body": "The product catalogue defines what can be sold: products, their prices, their eligibility rules and their technical specification. Order management captures and decomposes an order, tracks its state and manages fallout when a step fails. Billing turns active services and rated usage into invoices: recurring charges, one-off charges, discounts, taxes, and the dunning process that follows non-payment. These three are tightly coupled, and a catalogue that cannot express how a product is delivered is the most common reason a new product takes nine months to launch.",
   "code": r'''# a catalogue entry that carries both the commercial and the technical view
product: Business Fibre 500
  price:  £240/month, 24-month term
  eligibility: postcode in coverage map
  service spec: FIBRE-500          <- the link into OSS fulfilment
  resources required: 1 x OLT port, 1 x ONT, 1 x IP block''',
   "lang": "text"},
  {"name": "OSS: inventory, provisioning, assurance",
   "body": "Inventory is the map: what equipment exists, where, and what it is connected to, at both the logical level, circuits and services, and the physical level, ports and fibres. Provisioning turns a service order into configuration changes on that equipment, through vendor-specific adapters. Assurance collects alarms and performance data, correlates them against services and customers, and opens tickets where an SLA is at risk. The hard part is that inventory is only useful if it is true, and it is only true if every change goes through it rather than through an engineer's terminal.",
   "code": r'''# inventory that is worth having: the same object at three levels
service:  SVC-88421 (Business Fibre 500, customer C-5521)
logical:  circuit CH-9932 on VLAN 4021, static IP 203.0.113.8/32
physical: OLT-14 port 3/7 -> fibre F-88231 -> ONT serial 4471 at 12 Mill Lane

# every one of those links is an assertion that can be wrong, and stale inventory
# is worse than none because people trust it''',
   "lang": "text"},
  {"name": "TM Forum standards: eTOM, SID and Open APIs",
   "body": "TM Forum is the industry body that publishes the shared vocabulary and the interface standards telcos build to. eTOM is the process framework, a map of business processes from strategy to fulfilment to assurance to billing. SID is the information framework, a model of the entities those processes act on: customer, product, service, resource. The Open APIs are REST specifications for the interfaces between systems, which is what makes it possible to buy an order management system from one vendor and a billing system from another and still connect them. You do not have to adopt all of it, but knowing the vocabulary is what lets you read a vendor's answer.",
   "code": r'''# the four SID domains, in the order an order flows through them
Customer  ->  Product  ->  Service  ->  Resource
# eTOM process areas you will hear in every design meeting
#   Fulfilment, Assurance, Billing  (the FAB area)
# Open APIs: TMF620 Product Catalog, TMF622 Product Ordering, TMF640 Service Activation''',
   "lang": "text"},
  {"name": "Mediation and rating for usage-based services",
   "body": "Usage-based charging needs a pipeline before billing can do anything. Network elements emit records: call detail records, data session records, event records. Mediation collects them, normalises them into a common format, deduplicates, filters out the irrelevant and enriches them with the customer and service they belong to. Rating turns a normalised record into a price using the customer's tariff, which may include tiers, bundles, time-of-day rates and free allowances. Only then can billing aggregate and invoice. Each step has a failure mode that shows up as a disputed bill rather than an error message.",
   "code": r'''# the pipeline, with the failure each stage hides
# 1 collect     records from network elements        -> missing files, no alarm
# 2 normalise   one schema, timestamps in UTC         -> timezone skew
# 3 dedupe      by record id                          -> double billing on replay
# 4 enrich      attach customer, service, tariff      -> unattributed usage
# 5 rate        apply tariff, allowances, tiers       -> wrong tier at the boundary
# 6 aggregate   per billing period, per account       -> a period counted twice''',
   "lang": "text"},
  {"name": "Revenue assurance and reconciliation",
   "body": "Revenue assurance is the discipline of finding the gap between what the network delivered and what the business billed. The work is reconciliation: counts and values across systems, compared and explained. Orders in BSS with no active service in OSS. Active services in OSS that never reached billing. Usage records with no matching customer. Each of these has a rate, and the rate is the metric that matters, because a small leak multiplied by millions of events is a real number. The systems that do this are unglamorous and are the first thing an operator builds when the leak becomes visible in the accounts.",
   "code": r'''# the three reconciliations worth running daily
SELECT count(*) FROM bss.orders o
  LEFT JOIN oss.service_instances s ON s.order_id = o.id
 WHERE o.state = 'complete' AND s.id IS NULL;         -- sold, not delivered

SELECT count(*) FROM oss.service_instances s
  LEFT JOIN bss.billed_services b ON b.service_id = s.id
 WHERE s.state = 'active' AND b.id IS NULL;           -- delivered, not billed

SELECT count(*) FROM mediation.usage u
  LEFT JOIN bss.customers c ON c.id = u.customer_id
 WHERE c.id IS NULL;                                  -- usage, no customer''',
   "lang": "sql"},
  {"name": "Modernisation: from monolith to composable, and 5G",
   "body": "Most large operators are replacing a stack of customised monoliths with commercial or cloud-native components connected by standard APIs, and the reason is rarely fashion: the old stack cannot launch a product in weeks, cannot expose an API to a wholesale partner, and cannot be changed without a six-month release. The modernisation is a programme of decomposition along the OSS/BSS boundary, with the catalogue and the inventory as the hard parts, because they are where the data model of the whole business lives. 5G and network slicing add a requirement that the old model cannot express: a service whose network characteristics are ordered and must be guaranteed, not just configured.",
   "code": r'''# the order that matters in a modernisation: catalogue and inventory first
# 1 catalogue: can a new product be defined without code?
# 2 inventory: is there one authoritative record of what exists?
# 3 APIs: can a partner order without a project?
# 4 decomposition: move a domain out only when its data model is stable''',
   "lang": "text"},
 ],
 "worked": [
  {"title": "Trace an order that never became a service",
   "problem": "A customer ordered a business line three weeks ago, has been billed for two weeks, and has no service. Support can see the order as complete in the CRM and the invoice in billing, and nothing in between.",
   "steps": [
    {"text": "Start from the identifier the customer has and walk forward, rather than searching by name. An order id, a service id and a circuit id are three different keys, and the mapping is the thing that broke.",
     "code": r'''SELECT o.id, o.state, o.completed_at, s.id AS service_id, s.state
  FROM bss.orders o
  LEFT JOIN oss.service_instances s ON s.order_id = o.id
 WHERE o.id = 'ORD-77120';'''},
    {"text": "If the service instance exists but is stuck, read its provisioning history: which task is still open, and when was it last attempted.",
     "code": r'''SELECT task, state, attempts, last_error, updated_at
  FROM oss.provisioning_tasks WHERE service_id = 'SVC-88421' ORDER BY updated_at;'''},
    {"text": "If it does not exist at all, the order completion was recorded without a fulfilment request, so the gap is at the handoff, not in provisioning.",
     "code": r'''# order.state = complete, no service row -> the fulfilment request was never sent
# check the outbox/integration log for that order id'''.replace(" "," ")},
    {"text": "Fix the customer first, then the cause: raise the fulfilment request, and add the reconciliation query to the daily set so the next one is found in a day rather than three weeks.",
     "code": r'''# daily: orders complete > 1 day with no service instance -> alert'''.replace(" "," ")},
   ],
   "final": "The customer is activated the same day, and the class of failure now has a daily count and an owner instead of being discovered by a complaint."},
  {"title": "Explain a disputed bill from usage records",
   "problem": "A business customer disputes a data charge for a month in which they say they were within their allowance. The bill shows an overage of several hundred gigabytes.",
   "steps": [
    {"text": "Get the rated records for the account and the period, with the tariff applied to each, rather than the aggregated total. The dispute is about the rule, not the sum.",
     "code": r'''SELECT usage_date, volume_mb, tariff_applied, rated_amount
  FROM bss.rated_usage
 WHERE account_id = 'C-5521' AND period = '2026-11'
 ORDER BY usage_date;'''},
    {"text": "Compare the count of raw mediated records with the count of rated records for the same period. A difference means records were dropped or duplicated before rating.",
     "code": r'''SELECT (SELECT count(*) FROM mediation.usage WHERE account_id='C-5521' AND period='2026-11') AS raw,
       (SELECT count(*) FROM bss.rated_usage WHERE account_id='C-5521' AND period='2026-11') AS rated;'''},
    {"text": "Check the allowance reset boundary. The most common cause is a period boundary in a different timezone from the one the customer sees, so a day of heavy usage falls into the wrong month.",
     "code": r'''# rated period uses UTC month; customer sees local month
# 30 Nov 23:30 UTC = 1 Dec 05:00 local: usage counted in the wrong month'''.replace(" "," ")},
    {"text": "Fix the boundary and re-rate the affected period, then credit the account and record the root cause in the reconciliation set so it is checked monthly.",
     "code": r'''# re-rate: rerun rating for the affected period with the corrected boundary
# monthly check: rated volume vs mediated volume per account, tolerance 0.1%'''.replace(" "," ")},
   ],
   "final": "The bill is explained, the boundary bug is fixed for every customer rather than this one, and the reconciliation now catches the next occurrence before a customer does."},
  {"title": "Model a 5G slice as a product that can be ordered",
   "problem": "The business wants to sell a guaranteed-latency slice to an industrial customer. The catalogue can express bandwidth but not a latency guarantee, and fulfilment has no way to verify the guarantee after activation.",
   "steps": [
    {"text": "Extend the service specification with the characteristics that must be ordered and guaranteed, so the commercial object carries the technical promise.",
     "code": r'''service spec: SLICE-IND-LOWLAT
  characteristics: max_latency_ms=20, throughput_mbps=100, availability=99.9
  assurance: KPI thresholds -> SLA breach if max_latency_ms > 20 for 5 min'''.replace(" "," ")},
    {"text": "Make feasibility a real check in fulfilment: does the target site have the radio and transport capability for the guarantee, not just for the bandwidth.",
     "code": r'''feasibility(site, spec) -> {ok, reasons[]}
# checks: RAN capability, transport latency budget, slice capacity headroom'''.replace(" "," ")},
    {"text": "Configure the slice through the network controller API and record the resulting configuration identifiers in inventory, so the guarantee has an object to point at.",
     "code": r'''POST /network-slice/v1/slices
{"spec": {"latency_ms": 20, "throughput_mbps": 100}, "site": "SITE-441"}
-> {"slice_id": "SL-90210"}   # store in service inventory'''.replace(" "," ")},
    {"text": "Enrol the service in assurance with the ordered thresholds, so a breach is detected against the promise rather than against a generic alarm rule.",
     "code": r'''assurance.enrol(service_id="SVC-90210", kpis={"latency_ms": 20, "availability": 99.9})'''.replace(" "," ")},
   ],
   "final": "The slice is orderable, feasible, configured and monitored against what was sold, and the SLA has a measurement rather than a sentence in a contract."},
  {"title": "Reconcile a leak between OSS and billing",
   "problem": "Finance notices that revenue per active line is falling. Nothing has changed in pricing, so the suspicion is that some active services are not being billed.",
   "steps": [
    {"text": "Count the two populations: active service instances in OSS, and billed services in BSS for the same period.",
     "code": r'''SELECT count(*) FROM oss.service_instances WHERE state='active';
SELECT count(*) FROM bss.billed_services WHERE period='2026-11';'''},
    {"text": "Find the difference by joining on the service id, which is the only key both sides should share.",
     "code": r'''SELECT s.id, s.activated_at, s.product
  FROM oss.service_instances s
  LEFT JOIN bss.billed_services b ON b.service_id = s.id AND b.period='2026-11'
 WHERE s.state='active' AND b.service_id IS NULL;'''},
    {"text": "Group the result by activation date and product. A cluster at one date points at a batch that failed; a spread across products points at a catalogue mapping that was never configured for billing.",
     "code": r'''SELECT date_trunc('day', activated_at) d, product, count(*)
  FROM missing GROUP BY 1,2 ORDER BY 3 DESC LIMIT 10;'''},
    {"text": "Fix the cause, backfill the missing billing records with an explicit adjustment, and add the query to the daily reconciliation with a threshold on the count.",
     "code": r'''# daily: missing_billed_services > 0 for 2 consecutive days -> page the owner'''.replace(" "," ")},
   ],
   "final": "The leak is quantified by date and product, the missing revenue is recovered as a tracked adjustment, and the check runs daily so the next leak is a day old rather than a quarter."},
 ],
 "mistakes": [
  {"title": "Treating inventory as documentation",
   "wrong": "An inventory system that is updated after the fact, by hand, when someone remembers, while engineers configure equipment directly through a terminal.",
   "right": "Every change made through provisioning, so the inventory is a byproduct of doing the work rather than a record kept beside it.",
   "why": "Stale inventory is worse than none because people trust it: dispatch goes to a port that is already in use, and capacity planning is done on fiction. Catch it by sampling: pick twenty random records and compare them with the equipment's actual configuration. The disagreement rate is the health metric."},
  {"title": "A catalogue that cannot express delivery",
   "wrong": "Product entries with a name, a price and a billing code, and the technical delivery worked out by a team in a spreadsheet for each order.",
   "right": "Each product carrying its service specification and the resources it requires, so fulfilment can be driven from the order rather than from a conversation.",
   "why": "If the catalogue cannot say how a product is delivered, every new product is a project, and the lead time that the business is trying to cut is created by the catalogue itself. Catch it by timing how long it takes to add a variant with no code change: days means the model works, months means it does not."},
  {"title": "Batch integration between OSS and BSS",
   "wrong": "A nightly file exchange between order management and fulfilment, so an order placed at nine in the morning is provisioned after midnight.",
   "right": "Event-driven handoffs with an idempotent consumer, or at least near-real-time messaging, with the batch kept only for reconciliation and reporting.",
   "why": "The batch defines the customer's experience: same-day activation is impossible, and a failure means a full day of orders sit in an intermediate state. Catch it by measuring order-to-activation time as a distribution, not an average, and looking at the tail."},
  {"title": "Billing before assurance",
   "wrong": "Activating billing when the order is marked complete, before the service is verified as working, because the finance process needs the revenue to start.",
   "right": "Billing activation driven by a verified service instance, with an explicit exception path for billing in advance that is reconciled against activation.",
   "why": "Billing a service that does not work produces both a credit and a churn risk, and the dispute cost is higher than the day of revenue. Catch it by joining billed services against service state: any billed service with no active instance is the metric to drive to zero."},
  {"title": "Mediation without deduplication",
   "wrong": "A mediation pipeline that appends every record it receives, with a replay-safe collector that can re-send a file after a timeout.",
   "right": "Deduplication on a stable record id, idempotent loading, and a reconciliation count between collected and rated records per feed per hour.",
   "why": "Network elements retransmit, collectors retry, and a replayed file becomes a double charge on a customer's bill, which is a regulatory issue in most markets, not just a support ticket. Catch it by replaying one file in a test environment and asserting the rated total does not move."},
 ],
 "interview": [
  {"q": "What is the difference between OSS and BSS?",
   "a": "BSS is the commercial side: what was sold, to whom, at what price, and what they owe, so the product catalogue, order management, billing and receivables. OSS is the operational side: what exists in the network, how it is configured, and whether it is working, so service and resource inventory, provisioning, and assurance. The boundary is a concern boundary, not a technology one, and the interesting engineering is the mapping between an order line and a service instance."},
  {"q": "Walk me through what happens between an order and a bill.",
   "a": "The order is captured and decomposed into order lines, each mapped to a service specification. Fulfilment checks feasibility, allocates resources from inventory, configures them through provisioning adapters, and reports activation. Billing is told the service is active along with its characteristics and starts recurring charges, while mediation collects usage, rates it against the tariff, and adds it to the next invoice. Assurance enrols the service so its SLA is monitored. Each handoff is a place a record can be lost."},
  {"q": "What is SID and why does it matter?",
   "a": "SID is the TM Forum information framework: a model of the entities a telco operates on, in four domains, customer, product, service and resource, with the relationships between them. It matters because the mapping across those four domains is the spine of the whole stack, and a vendor that models them differently is a decade of integration pain. You do not have to implement it exactly, but a design that cannot say which domain an entity belongs to is a design that will not survive its third system."},
  {"q": "How would you find out why some active services are not being billed?",
   "a": "With a reconciliation query that joins active service instances to billed services for the period on the service id, then groups the missing ones by activation date and product. A cluster at one date points at a batch or an integration that failed; a spread across products points at a catalogue mapping that was never configured. Then the fix is both the backfill with tracked adjustments and a daily check with a threshold so the next one is a day old."},
  {"q": "Why does mediation need deduplication?",
   "a": "Because network elements retransmit and collectors retry, so the same record can arrive more than once, and an appended duplicate becomes a double charge on a customer's bill. Deduplication on a stable record id, idempotent loading, and a reconciliation count between collected and rated records per feed per hour are the three controls. In most markets an overcharge is a regulatory matter, not just a support ticket."},
  {"q": "What makes a product catalogue good?",
   "a": "That it can express how a product is delivered, not only what it costs. Each product carries its service specification and the resources it requires, its eligibility rules and its pricing, so fulfilment can be driven from the order. The test is lead time: adding a variant with no code change should take days. If it takes months, the catalogue is a price list rather than a model."},
  {"q": "How do you keep network inventory accurate?",
   "a": "By making it a byproduct of the work rather than a record kept beside it: every change goes through provisioning, which writes the inventory, and no change happens by terminal. Then measure disagreement by sampling against the equipment's real configuration, and treat the rate as a health metric. Stale inventory is worse than none because dispatch and capacity planning trust it."},
  {"q": "How does 5G change the OSS/BSS model?",
   "a": "It adds services whose network characteristics are ordered and guaranteed rather than merely configured: latency, throughput, availability, isolation. That means the catalogue must express guarantees, fulfilment must check feasibility against them, the network controller must be driven through an API, and assurance must monitor the ordered thresholds so a breach is measured against the promise. The old model could not represent a promise as a first-class attribute of a product."},
  {"q": "What is the biggest risk in an OSS/BSS transformation?",
   "a": "Decomposing before the data model is stable. The catalogue and the inventory are where the business's model lives, so moving a domain out before those are settled produces a set of services that disagree about what a customer, a product and a service are. The order that works is catalogue and inventory first, then standard APIs, then decomposition domain by domain, with reconciliation running throughout so the migration is measurable."},
  {"q": "How do you measure the health of the order-to-bill chain?",
   "a": "With distributions and reconciliations rather than averages: order-to-activation time as a distribution including the tail, the count of orders in an intermediate state for more than a day, the count of active services not billed, the count of billed services not active, and rated volume against mediated volume per feed. Each of those is a number that a specific failure moves, which is what makes it useful in an incident review."},
 ],
 "practice": [
  {"task": "Draw the order-to-bill chain for one product you know, naming the system that owns each step and the key that crosses each boundary.",
   "good": "Every handoff has a named key and a state that can be stuck. The drawing shows where a record could be lost, which is where the reconciliation queries go."},
  {"task": "Write the three reconciliation queries: sold but not delivered, delivered but not billed, usage with no customer. Run them against a sample dataset.",
   "good": "Each returns a count, and the counts are zero or explained. The queries run daily with a threshold that pages someone, so a leak is a day old rather than a quarter."},
  {"task": "Take one product in a catalogue and add a variant with no code change, then time it.",
   "good": "The variant is defined in the catalogue with its service specification and resources, and the time from request to orderable is measured in days. If it needs a developer, the catalogue cannot express delivery."},
 ],
 "next": [
  ["Dynamics 365", "#/skill/dynamics-365"],
  ["Event-Driven Architecture", "#/skill/event-driven-architecture"],
  ["Distributed Systems", "#/skill/distributed-systems"],
  ["High Availability", "#/skill/high-availability"],
 ],
}

COMPANY = [
  {"title": "Why the OSS/BSS split persists",
   "context": "Telecom operators have been told for twenty years that the OSS/BSS split is obsolete and should be collapsed into one customer-centric stack. It persists because the two sides answer different questions with different change rates: pricing and packaging change monthly, the network changes on a hardware cycle measured in years.",
   "flow": [
    {"step": "Keep the commercial model and the technical model separate, because they are owned by different parts of the business and change on different clocks.",
     "code": r'''# BSS: product, price, discount, contract  (changes monthly)
# OSS: service spec, resource, configuration (changes with the network)'''},
    {"step": "Invest in the mapping rather than in merging: the order line to service instance to resource configuration chain is the asset.",
     "code": r'''order_line -> service_instance -> resource_configuration
# one key at each hop, and a reconciliation query at each hop'''},
    {"step": "Standardise the interfaces so components can be replaced one at a time, which is the only realistic form of modernisation at this scale.",
     "code": r'''TMF622 product ordering, TMF640 service activation, TMF620 catalogue'''},
   ],
   "failures": [
    {"what": "A programme merged the catalogue and the inventory into one model, and the resulting system could not express a network fact without a commercial concept attached to it.",
     "why": "The merge optimised for a clean diagram rather than for the two change rates and the two owners.",
     "fix": "Keep the split, formalise the mapping, and make the reconciliation between the two sides a daily, measured operation."},
    {"what": "An operator could not launch a new bundled product in under nine months because every bundle required a code change in billing.",
     "why": "The catalogue stored prices but not the rules and specifications that make a product deliverable, so each new combination became a development project.",
     "fix": "Model the product with its service specification, eligibility and pricing rules, and treat time-to-launch as the catalogue's acceptance test."},
   ],
   "question": "Where would you put a capability that is commercial in intent but technical in execution, and what does that choice cost later?"},
  {"title": "Revenue assurance in a prepaid market",
   "context": "A prepaid operator with high transaction volume discovers that revenue per active subscriber is drifting down while usage is flat. The commercial team blames pricing; finance suspects leakage in the usage pipeline.",
   "flow": [
    {"step": "Compare the two populations that should be equal: usage records mediated from the network and usage records rated and charged.",
     "code": r'''SELECT feed, count_mediated, count_rated, count_rated - count_mediated AS gap
  FROM reconciliation_hourly WHERE day = current_date ORDER BY abs(gap) DESC;'''},
    {"step": "Trace the gap to a stage: collection, normalisation, deduplication, enrichment or rating, by replaying one hour of a suspect feed through each stage.",
     "code": r'''# replay 1 hour: 1,204,881 collected -> 1,204,881 normalised
#                 -> 1,198,002 after dedupe (expected)
#                 -> 1,150,411 enriched   <-- 47,591 lost here'''.replace(" "," ")},
    {"step": "Fix the enrichment failure, which turns out to be records whose subscriber had moved to a new plan and no longer matched the tariff lookup.",
     "code": r'''# enrich: subscriber -> active plan at record time
# missing plan -> record dropped silently instead of queued for repair'''.replace(" "," ")},
    {"step": "Make unattributed records a queue with a count and an owner, rather than a silent drop, and put the hourly gap on a dashboard with a threshold.",
     "code": r'''# unattributed_queue: count, age, owner
# alert: gap > 0.1% of mediated volume for two consecutive hours'''.replace(" "," ")},
   ],
   "failures": [
    {"what": "The enrichment stage dropped records it could not match, and the only symptom was a slow decline in revenue per subscriber that took a quarter to notice.",
     "why": "A pipeline that drops unprocessable records looks healthy: it has no errors, no queue and no lag, and the loss is invisible in aggregate.",
     "fix": "A dead-letter queue with a count, an age and an owner, plus an hourly reconciliation between mediated and rated volume per feed."},
    {"what": "A replayed collection file after a timeout double-charged a segment of subscribers, and the correction required manual credits.",
     "why": "The loader appended records without a deduplication key, so a retry that was correct at the transport layer became a duplicate charge at the billing layer.",
     "fix": "A stable record id, an idempotent load, and a replay test in staging that asserts the rated total does not change."},
   ],
   "question": "Which failures in a usage pipeline are silent by construction, and what would you build so that each one has a number attached to it?"},
 ]

PROJECTS = [
  {"title": "Order-to-bill reconciliation set",
   "brief": "Build the three reconciliation queries plus a daily report, against a synthetic dataset that includes deliberate leaks.",
   "time": "Two days",
   "stack": "Postgres, Python, a generated dataset of orders, services and usage",
   "steps": [
    {"text": "Generate a dataset with the three failure classes planted: an order complete with no service, an active service with no billing record, usage with no customer.",
     "code": r'''# seed: 1,000 orders, 950 services, 40 of them missing a billing row'''},
    {"text": "Write each reconciliation as a query that returns the offending rows, not just a count, so the report is actionable.",
     "code": r'''SELECT s.id, s.activated_at FROM service_instances s
  LEFT JOIN billed_services b ON b.service_id = s.id AND b.period = :p
 WHERE s.state='active' AND b.service_id IS NULL;'''},
    {"text": "Wrap them in a daily job with thresholds and a report that names the owner of each failure class.",
     "code": r'''{"sold_not_delivered": 0, "delivered_not_billed": 0, "usage_no_customer": 0}'''.replace(" "," ")},
    {"text": "Prove the checks work by running against the seeded dataset and confirming they find exactly the planted rows.",
     "code": r'''assert report["delivered_not_billed"] == 40'''},
   ],
   "done": ["Three queries that return the offending rows, not just counts", "Each failure class has an owner and a daily threshold", "The seeded dataset proves the checks find exactly the planted rows"],
   "learn": "Revenue assurance starts as three joins and a schedule. The value is that each leak has a number and a name attached before anyone argues about the cause."},
  {"title": "A catalogue entry that drives fulfilment",
   "brief": "Model one product so that an order can be decomposed into a service specification and resource requirements without a developer.",
   "time": "One day",
   "stack": "A JSON or SQL model, a small decomposition function, tests",
   "steps": [
    {"text": "Define the product with its commercial attributes and its technical specification, including the resources it consumes.",
     "code": r'''{"sku": "FIBRE-500", "price": 240, "term": 24,
 "service_spec": "FIBRE-500",
 "resources": [{"type": "olt_port", "qty": 1}, {"type": "ip_block", "qty": 1}]}'''},
    {"text": "Write the decomposition as a pure function from order line to service order plus resource requests.",
     "code": r'''def decompose(line, catalogue):
    spec = catalogue.specification_for(line.offer_id, line.offer_version)
    resources = [catalogue.resource_for(component) for component in spec.components]
    return ServiceOrder(spec=spec, resources=resources)'''},
    {"text": "Add a variant with no code change and confirm the same function produces the right decomposition.",
     "code": r'''# FIBRE-1000: same shape, different spec and resources -> still no code change'''},
   ],
   "done": ["A product model that carries its service specification and resources", "A tested decomposition function from order line to service order", "A new variant added with no code change and the same function"],
   "learn": "If the catalogue cannot say how a product is delivered, every new variant is a project. Time to launch is the catalogue model's acceptance test."},
  {"title": "Inventory drift sampler",
   "brief": "Measure how wrong the inventory is by comparing a random sample against the equipment's actual configuration.",
   "time": "One day",
   "stack": "Python, a fake device API, the inventory database",
   "steps": [
    {"text": "Sample records at random, not the ones you suspect, because the point is a rate rather than a list.",
     "code": r'''sample = random.sample(inventory.all_ports(), 50)'''},
    {"text": "For each, read the device's real state and compare the fields that matter: port state, VLAN, assigned customer.",
     "code": r'''for p in sample: assert_match(p, device.get(p.device, p.port))'''},
    {"text": "Report the disagreement rate by device family, because drift usually clusters around one integration that nobody noticed is broken.",
     "code": r'''{"OLT-A": 0.02, "OLT-B": 0.34}   # one family is being configured by hand'''},
   ],
   "done": ["A disagreement rate per device family, measured weekly", "The worst family has a named integration and an owner", "The sample is random and reproducible from a seed"],
   "learn": "Inventory accuracy is a measurement, not a policy. Once the rate is visible by device family, the cause is usually one integration and it is fixable."},
 ]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "debugging", "practical", "system design", "system design", "debugging", "system design", "practical"]

DIAGRAMS = {"concept": {
  "The customer journey: order to bill to assure": {
   "svg": chain([
    {"t": "Order", "s": "Order lines in BSS with a price and a term", "f": "A line the catalogue cannot decompose"},
    {"t": "Service order", "s": "A service specification and its resources", "f": "No mapping from line to specification"},
    {"t": "Fulfilment", "s": "Feasibility, allocation, provisioning", "f": "Allocated against stale inventory"},
    {"t": "Activation", "s": "The service works and is recorded", "f": "Marked active with no verified service instance"},
    {"t": "Billing", "s": "Recurring and rated usage on the invoice", "f": "Billing starts before activation is verified"},
   ]),
   "caption": "One chain from a commercial order to a working, billed service. Every hop has a key, and every hop is somewhere a record gets stuck.",
   "steps": steps(
    ("Capture the order", "The customer buys a product with a specification", "An order line", "The product has no service specification to decompose"),
    ("Decompose", "The line becomes a service order with resources", "A service order", "The mapping exists only in a team's spreadsheet"),
    ("Fulfil", "Feasibility, allocation and configuration", "A configured service", "Resources allocated from inventory that is out of date"),
    ("Activate", "The service is verified and recorded", "An active service instance", "Activation is assumed from a completed work order"),
    ("Bill", "Recurring charge plus rated usage", "An invoice line", "Billing starts before the service is proven to work"),
   )},
  "Mediation and rating for usage-based services": {
   "svg": chain([
    {"t": "Collect", "s": "Records from network elements", "f": "A missing file with no alarm"},
    {"t": "Normalise", "s": "One schema, UTC timestamps", "f": "Timezone skew moves usage into the wrong day"},
    {"t": "Dedupe", "s": "One record per stable id", "f": "A replay becomes a double charge"},
    {"t": "Enrich and rate", "s": "Customer, plan, tariff, allowances", "f": "Unmatched records dropped silently"},
    {"t": "Aggregate", "s": "Per account, per billing period", "f": "A period counted twice at the boundary"},
   ]),
   "caption": "Usage becomes money in five stages, and every stage fails quietly. The controls are deduplication, a dead-letter queue, and a reconciliation count.",
   "steps": steps(
    ("Collect", "Files or streams arrive from the network", "Raw records", "A missing feed looks like low usage rather than a fault"),
    ("Normalise", "One schema, one timezone", "Uniform records", "Local timestamps put a day of usage in the wrong month"),
    ("Deduplicate", "One record per stable id", "A deduplicated set", "A retry or replay charges twice"),
    ("Enrich and rate", "Attach customer and tariff, apply allowances", "Rated records", "Unmatched records are dropped instead of queued"),
    ("Aggregate", "Sum per account and period", "An invoice line", "A boundary counted in two periods"),
   )},
  },
}

VIDEOS = {
 "OSS and BSS: the split that matters": {"id": "TF6j8KcIpvw", "title": "What is an OSS BSS in telco (Part5) - What's the Difference Between an OSS and a BSS?", "channel": "Passionate About OSS", "length": "2:15", "views": "8,227", "why": "Two minutes on exactly the split this page is about, from a channel that does nothing but OSS and BSS. The most efficient thing to watch first."},
 "The customer journey: order to bill to assure": {"id": "u8aPVe5RDDY", "title": "Beginners: Introduction to OSS & BSS in Mobile Networks", "channel": "3G4G", "length": "7:54", "views": "6,004", "why": "Walks the order-to-bill chain in a mobile network with the systems named, which is the mental model everything else hangs on."},
 "BSS: product catalogue, order management, billing": {"id": "9zRkOrZwxgM", "title": "Telecom Knowledge | Telecom Domain | Telecommunication Domain Knowledge | Telecom Domain Basics", "channel": "Software and Testing Training", "length": "6:15", "views": "38,618", "why": "A domain vocabulary tour aimed at people joining a telecom project, which is a fair description of what the first month feels like."},
 "OSS: inventory, provisioning, assurance": {"id": "lJLqKSf6FpQ", "title": "Closing the loop with OSS and BSS", "channel": "TelecomTV", "length": "6:28", "views": "144", "why": "Frames assurance as a loop back into fulfilment, which is the part of OSS that is hardest to see from a feature list. Very small view count."},
 "TM Forum standards: eTOM, SID and Open APIs": {"id": "_D5YmRX1ssc", "title": "Explainer animation for IT | OSS and BSS categories for Suntech", "channel": "ExplainVisually", "length": "4:11", "views": "200", "why": "An animated taxonomy of the OSS and BSS categories, which is close to how the standards split the domain. Small channel and small numbers, so use it for the map, not the detail."},
 "Mediation and rating for usage-based services": {"id": "jr3qWdNaKjw", "title": "Diameter English Session 9 | Telecom Product and services, Charges, Event, CDR", "channel": "GyaanKaRass", "length": "15:55", "views": "4,917", "why": "Gets into charging events and CDRs from the network side, which is where the usage that mediation collects actually comes from. Small channel."},
 "Revenue assurance and reconciliation": {"id": "x-6g8UqVQhE", "title": "Revenue Assurance and Fraud Management in Telecom", "channel": "Zoe Talent Solutions Learning", "length": "1:25", "views": "1,557", "why": "A short definition of revenue assurance and fraud management as a discipline, useful as a starting frame. Very short, so pair it with the reconciliation queries on this page."},
 "Modernisation: from monolith to composable, and 5G": {"id": "-wlBflJuniM", "title": "Amdocs 5G Value Plane's Role in 5G Monetization", "channel": "Six Five Media", "length": "4:02", "views": "9,215", "why": "A vendor perspective on why 5G monetisation needs a different BSS model, which is the commercial argument behind most modernisation programmes."},
}
C = []

C.append({
 "name": "OSS and BSS: the split that matters",
 "lang": "text",
 "body": "The split is not organisational, it is about what the system is a record of. BSS is everything that touches the customer and the money: the product catalogue, the order, the bill, the payment, the care interaction, the balance. OSS is everything that touches the network and the service: what is deployed where, what is provisioned, whether it is working, and what to do when it is not. The two meet at the service order, which is the point where a commercial decision becomes a set of technical actions, and that seam is where most telecom projects fail, because the catalogue says a product exists in commercial terms and the inventory has to translate it into ports, circuits, VLANs and credentials. The useful mental model is that BSS answers what did the customer buy and what do they owe, OSS answers what is actually delivering it. Neither owns the truth about the other, so the integration is a contract with an identifier that both sides agree on, and the reconciliation between them is a permanent job rather than a migration task. The mistake people make is letting the billing system hold the only copy of what the customer has, so the network inventory drifts and the first symptom is a customer being billed for a service nobody provisioned.",
 "code": """customer
  |
  |  BSS                                   OSS
  |  product catalogue  ---------------->  service catalogue
  |  product order      -- service order ->  service order management
  |  customer account                       inventory (logical + physical)
  |  bill / invoice      <- usage/events --  mediation, assurance
  |  care, ticketing    <- alarms --------  fault management
  |
  +-- the identifier both sides agree on: service id, not product id

# the seam, in one line: a product order becomes a service order
product_order(PRD-1041) -> service_order(SRV-7781) -> inventory(resource ids)""",
})

C.append({
 "name": "The customer journey: order to bill to assure",
 "lang": "text",
 "body": "The end to end flow is the thing to be able to draw on a whiteboard, because every integration in a telecom runs along it. A customer orders a product, the order is decomposed into the services that make it up, each service is decomposed into the resources that deliver it, the resources are provisioned, the service is activated, usage starts flowing into mediation, the bill is produced, and assurance watches the service for as long as it exists. Each step has its own system, its own identifier and its own failure mode, and the customer experiences the sum: an order that completed commercially but whose provisioning failed is a customer who is billed for nothing, and a provisioning that succeeded while the order stayed open is a customer who calls twice. That is why the flow needs a state model that spans the systems rather than a status field per system, and why every transition emits an event with the identifier that ties the steps together. The flow also has a fallback path at each step, because the real world has partial success: a service that is provisioned but not tested, a bill that is produced but held, an alarm that is raised on a service that was cancelled yesterday. The mistake people make is optimising one step, usually the order capture screen, without measuring the end to end time from order to first bill, which is the number the customer and the regulator both care about.",
 "code": """# the flow, with the state that has to be visible across systems
1  order captured          CRM            order id
2  order decomposed        SOM            service order ids, one per service
3  service decomposed      inventory      resource ids: port, circuit, vlan, cpe
4  resources reserved      inventory      reservation with an expiry
5  provisioning dispatched activation     work order or API call
6  service activated       activation     tested, then committed
7  usage flowing           mediation      CDR or event stream
8  rated and billed        billing        invoice line per service
9  assured                 assurance      SLA, alarms, tickets
10 terminated              all            service closed, resources released

# the two numbers that matter more than any step's duration
order_to_activate_days = activated_at - order_created_at
order_to_first_bill_days = first_invoice_at - order_created_at

# and the failure that has no owner until it is measured
SELECT count(*) FROM services s
WHERE s.status = 'active'
  AND NOT EXISTS (SELECT 1 FROM invoices i WHERE i.service_id = s.service_id);""",
})

C.append({
 "name": "BSS: product catalogue, order management, billing",
 "lang": "text",
 "body": "Three systems, three different ideas of what a product is. The catalogue holds the commercial definition: the product, its versions, its prices, its eligibility rules, its charges, its discounts, and the relationship between a bundle and its components. The order management system holds the intent: what the customer asked for, in what configuration, with which promotions, and where it is in the fulfilment process. The billing system holds the money: the recurring and one off charges that become invoice lines, the balances, the tax treatment and the payment. The catalogue is versioned and time bound, because a price that changed in April must still produce the March bill correctly, so a product version is a row with an effective date rather than an edit. The order references the catalogue version it was priced against, which is how a quote stays valid while the catalogue moves. Billing is the system that gets audited, so every invoice line has to be traceable to a charge, a price, a quantity and a period, and the sum of the lines has to equal the invoice total to the paisa. The mistake people make is treating the catalogue as configuration in the application, so a pricing change is a deploy and the history of what a customer was charged for is a database backup rather than a query.",
 "code": """-- the catalogue is versioned and time bound; the order pins the version it priced
CREATE TABLE product_offer (
  offer_id      VARCHAR(32) PRIMARY KEY,
  name          VARCHAR(128) NOT NULL,
  version       INT NOT NULL,
  valid_from    DATE NOT NULL,
  valid_to      DATE NULL,
  UNIQUE KEY uq_offer_version (offer_id, version, valid_from)
);

CREATE TABLE product_charge (
  offer_id      VARCHAR(32) NOT NULL,
  version       INT NOT NULL,
  charge_type   VARCHAR(16) NOT NULL,     -- recurring | one_off | usage
  amount_cents  BIGINT NOT NULL,
  currency      CHAR(3) NOT NULL,
  period_months INT NULL,
  tax_code      VARCHAR(16) NOT NULL,
  PRIMARY KEY (offer_id, version, charge_type)
);

CREATE TABLE customer_order (
  order_id      VARCHAR(32) PRIMARY KEY,
  customer_id   VARCHAR(32) NOT NULL,
  offer_id      VARCHAR(32) NOT NULL,
  offer_version INT NOT NULL,             -- the price the customer agreed to
  ordered_at    TIMESTAMP NOT NULL,
  status        VARCHAR(24) NOT NULL,
  quote_total_cents BIGINT NOT NULL
);

-- every invoice line traces back to a charge and a period
CREATE TABLE invoice_line (
  invoice_id    VARCHAR(32) NOT NULL,
  line_no       INT NOT NULL,
  service_id    VARCHAR(32) NOT NULL,
  charge_type   VARCHAR(16) NOT NULL,
  amount_cents  BIGINT NOT NULL,
  tax_cents     BIGINT NOT NULL,
  period_start  DATE NOT NULL,
  period_end    DATE NOT NULL,
  PRIMARY KEY (invoice_id, line_no)
);

-- the check that has to pass before an invoice is released
SELECT i.invoice_id,
       i.total_cents,
       SUM(l.amount_cents + l.tax_cents) AS line_sum
FROM invoices i JOIN invoice_line l ON l.invoice_id = i.invoice_id
GROUP BY i.invoice_id, i.total_cents
HAVING i.total_cents <> SUM(l.amount_cents + l.tax_cents);""",
})

C.append({
 "name": "OSS: inventory, provisioning, assurance",
 "lang": "text",
 "body": "Inventory is the model of what exists and how it is connected, and it is the hardest data in the business because it describes a physical world that changes without telling the database. It has two layers that must stay in sync: the logical layer, which is the service as the customer bought it, and the physical layer, which is the port, the fibre, the rack, the card, the VLAN and the CPE that deliver it. Provisioning is the act of turning a service order into changes on that equipment, either through an API on a modern device or through a work order for a technician, and the difference between those two paths is most of the operational cost. Assurance is the loop that closes: alarms and performance data come in from the network, are correlated to services rather than to devices, and produce tickets and SLA reports. The correlation is the valuable part, because a single fibre cut raises a thousand device alarms and one customer facing incident. Then the reconciliation that keeps inventory honest, discovering what is actually configured on the devices and comparing it with what the inventory says, because a provisioning that half succeeded leaves both wrong. The mistake people make is treating inventory as a diagram rather than a database with a schema, so nobody can answer the question that matters during an incident: which customers are affected by this card.",
 "code": """-- logical and physical, joined by the service that the customer sees
CREATE TABLE service (
  service_id    VARCHAR(32) PRIMARY KEY,
  customer_id   VARCHAR(32) NOT NULL,
  offer_id      VARCHAR(32) NOT NULL,
  status        VARCHAR(24) NOT NULL,        -- reserved | provisioning | active | ceased
  activated_at  TIMESTAMP NULL
);

CREATE TABLE service_resource (
  service_id    VARCHAR(32) NOT NULL,
  resource_type VARCHAR(16) NOT NULL,        -- port | circuit | vlan | cpe | ip
  resource_id   VARCHAR(64) NOT NULL,
  role          VARCHAR(16) NOT NULL,        -- primary | backup | access
  PRIMARY KEY (service_id, resource_type, resource_id)
);

CREATE TABLE network_element (
  element_id    VARCHAR(64) PRIMARY KEY,
  kind          VARCHAR(32) NOT NULL,
  site_id       VARCHAR(32) NOT NULL,
  management_ip VARCHAR(45) NULL,
  vendor        VARCHAR(32) NOT NULL,
  model         VARCHAR(64) NOT NULL
);

-- the question during an incident: which customers does this card affect
SELECT DISTINCT s.service_id, s.customer_id
FROM service_resource sr
JOIN service s ON s.service_id = sr.service_id
WHERE sr.resource_id = :card_id AND s.status = 'active';

-- reconciliation: what the device says against what the inventory believes
SELECT sr.service_id, sr.resource_id
FROM service_resource sr
LEFT JOIN device_config dc
  ON dc.resource_id = sr.resource_id AND dc.collected_at > NOW() - INTERVAL 1 DAY
WHERE sr.resource_type = 'vlan' AND dc.resource_id IS NULL;   -- in inventory, not on the box""",
})

C.append({
 "name": "TM Forum standards: eTOM, SID and Open APIs",
 "lang": "text",
 "body": "The TM Forum frameworks exist because every telecom builds the same systems and the vocabulary differs enough to make integration a translation project. eTOM is the process map: the business processes from strategy to fulfilment, assurance and billing, and the value is that two teams can point at the same box in the same diagram instead of arguing about scope. SID is the information model: the entities and their relationships, customer, product, service, resource, and the distinction between the product a customer buys and the service that delivers it, which is the distinction that keeps the catalogue and the inventory from merging into one confused table. The Open APIs are the practical part: REST specifications with a shared shape for product ordering, customer management, service inventory, trouble ticketing and billing, and a conformance programme so a vendor's implementation can be tested. Using them is not a guarantee of a good design, but it is a large shortcut on the interfaces you would otherwise invent, and it makes replacing a vendor a project rather than a rewrite. The trap is treating the standard as the domain model of your business, since the SID is a reference model to map to rather than a schema to implement literally. The mistake people make is adopting the API names without the semantics, so the product order endpoint exists but the decomposition into services happens in a spreadsheet.",
 "code": """# the standard's own vocabulary, which is what the integration actually shares
TMF620  Product Catalog Management     offers, prices, eligibility
TMF622  Product Ordering              the customer's intent, decomposed
TMF637  Product Inventory             what the customer has
TMF638  Service Inventory             the services delivering it
TMF639  Resource Inventory            the equipment and ports
TMF629  Customer Management           the party
TMF666  Account Management            the billing account
TMF678  Customer Bill Management      invoices and line items
TMF621  Trouble Ticket                faults and their lifecycle
TMF641  Service Ordering              the seam into OSS

# SID's distinction, which is the one that keeps systems separate
Customer --buys--> Product (commercial, priced)
Product --implemented_by--> Service (technical, assured)
Service --delivered_by--> Resource (physical or logical)

# a product order, decomposed, in the shape the API expects
{
  "productOrderItem": [
    {
      "id": "1",
      "action": "add",
      "product": { "productOffering": { "id": "OFR-1041", "version": 3 } },
      "productOrderItemRelationship": [
        { "id": "2", "relationshipType": "bundles" }
      ]
    }
  ]
}""",
})

C.append({
 "name": "Mediation and rating for usage-based services",
 "lang": "sql",
 "body": "Usage is where telecom billing gets hard, because the bill depends on data that arrives late, in volume and in the provider's own format. Mediation is the pipeline that normalises it: collect the records from the network elements, parse and validate them, deduplicate, enrich with the customer and the service, and hand them to rating, which turns a quantity into money using the tariff that was in force when the usage happened. The three details that decide whether the bill is right are the timestamp, since rating must use the tariff effective at the usage time rather than at the processing time; the duplicate, since the same record can arrive twice from a retry and billing it twice is a customer complaint; and the late record, since a record that arrives after the bill is closed needs a specific treatment rather than being silently dropped. Volume decides the architecture: mediation is a batch or streaming pipeline with a defined lag, and the lag is a number the business has to accept, because a real time balance and a monthly bill have different tolerance. Then the rounding, which has to be specified and tested, since a fraction of a paisa per record across millions of records is a reconciliation break. The mistake people make is rating at the moment of ingestion, so a tariff change in the middle of a period is applied to the whole period rather than to the part after the change.",
 "code": """-- raw usage, then rated usage, then the aggregate the bill reads
CREATE TABLE usage_raw (
  record_id     VARCHAR(64) PRIMARY KEY,       -- the provider's id, for deduplication
  service_id    VARCHAR(32) NOT NULL,
  usage_type    VARCHAR(16) NOT NULL,          -- data | voice | sms
  quantity      BIGINT NOT NULL,               -- bytes, seconds or count
  started_at    TIMESTAMP NOT NULL,
  ingested_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  source        VARCHAR(32) NOT NULL
);

CREATE TABLE tariff (
  tariff_id     VARCHAR(32) NOT NULL,
  usage_type    VARCHAR(16) NOT NULL,
  unit_price_micros BIGINT NOT NULL,           -- price per unit, in millionths
  valid_from    TIMESTAMP NOT NULL,
  valid_to      TIMESTAMP NULL,
  PRIMARY KEY (tariff_id, usage_type, valid_from)
);

-- rating: the tariff in force at the usage time, not at the ingestion time
INSERT INTO usage_rated (record_id, service_id, usage_type, quantity, amount_micros, tariff_id)
SELECT r.record_id, r.service_id, r.usage_type, r.quantity,
       ROUND(r.quantity * t.unit_price_micros) AS amount_micros,
       t.tariff_id
FROM usage_raw r
JOIN service s ON s.service_id = r.service_id
JOIN tariff t ON t.usage_type = r.usage_type
  AND r.started_at >= t.valid_from
  AND (t.valid_to IS NULL OR r.started_at < t.valid_to)
WHERE NOT EXISTS (SELECT 1 FROM usage_rated u WHERE u.record_id = r.record_id)
  AND r.started_at >= :period_start AND r.started_at < :period_end;

-- late records: usage that arrived after the bill for its period was closed
SELECT COUNT(*) AS late_records, SUM(quantity) AS late_quantity
FROM usage_raw r
WHERE r.started_at < :period_end
  AND r.ingested_at > :bill_closed_at
  AND NOT EXISTS (SELECT 1 FROM usage_rated u WHERE u.record_id = r.record_id);

-- the bill reads the aggregate, and the total has to reconcile to the lines
SELECT service_id, usage_type, SUM(quantity) AS quantity,
       ROUND(SUM(amount_micros) / 10000) AS amount_cents
FROM usage_rated
WHERE started_at >= :period_start AND started_at < :period_end
GROUP BY service_id, usage_type;""",
})

C.append({
 "name": "Revenue assurance and reconciliation",
 "lang": "sql",
 "body": "Revenue assurance is the discipline of proving that everything delivered was billed, everything billed was collected, and the numbers in the ledger match the numbers in the network. The leaks are systematic rather than dramatic: a service that was activated but whose order never reached billing, a tariff that was applied to the wrong period, a discount that stayed active after it expired, a usage record dropped by mediation, a payment applied to the wrong account. Each one is small and each one repeats every month, which is why the control is a reconciliation with a known expected value rather than a report someone reads. The design is a set of independent reconciliations, each comparing two sources that should agree, with a tolerance and an owner: provisioned services against billed services, rated usage against mediated usage, invoice totals against invoice lines, payments against bank settlement, and the general ledger against the billing system. Then the trend, because a break that appears in one period is an incident and a break that grows every period is a process. Report the value at risk rather than the count, since a thousand breaks of a rupee each and one break of a million are different problems. The mistake people make is reconciling totals only, which net out when one service is billed twice and another is missed.",
 "code": """-- the four reconciliations that catch almost everything, each with a tolerance
-- 1. provisioned but not billed: the leak that grows with every activation
SELECT s.service_id, s.customer_id, s.activated_at
FROM service s
LEFT JOIN invoice_line l ON l.service_id = s.service_id
WHERE s.status = 'active'
  AND s.activated_at < :period_end
  AND l.service_id IS NULL;

-- 2. billed but not provisioned: the fastest way to lose a customer
SELECT l.service_id, SUM(l.amount_cents) AS billed_cents
FROM invoice_line l
LEFT JOIN service s ON s.service_id = l.service_id
WHERE l.period_start = :period_start AND s.service_id IS NULL
GROUP BY l.service_id;

-- 3. mediated usage that never got rated
SELECT COUNT(*) AS unrated, SUM(quantity) AS quantity
FROM usage_raw r
LEFT JOIN usage_rated u ON u.record_id = r.record_id
WHERE r.started_at >= :period_start AND r.started_at < :period_end
  AND u.record_id IS NULL;

-- 4. discounts that outlived their end date
SELECT d.service_id, d.discount_id, d.ends_on, SUM(l.amount_cents) AS leaked_cents
FROM discount d
JOIN invoice_line l ON l.service_id = d.service_id AND l.charge_type = 'discount'
WHERE d.ends_on < :period_start AND l.period_start >= d.ends_on
GROUP BY d.service_id, d.discount_id, d.ends_on;

-- the report finance reads: value at risk, by control and by owner
SELECT control, owner, breaks, value_cents,
       ROUND(100.0 * breaks / NULLIF(total_rows, 0), 3) AS break_pct
FROM revenue_assurance_run
WHERE run_on = :run_on
ORDER BY value_cents DESC;""",
})

C.append({
 "name": "Modernisation: from monolith to composable",
 "lang": "text",
 "body": "The old stack is usually a single vendor suite that does everything adequately and nothing well, with the catalogue, the order, the inventory and the billing welded together by a data model nobody fully understands. The modernisation that works is not a rewrite, it is a decomposition along the seams that already exist: the catalogue, the order orchestration, the inventory and the billing each become a service with a published API, and the old suite keeps running behind one or more of them until the traffic has moved. The order of the moves matters. Start with the catalogue, because it is read heavy, changes often and is the thing the business wants to change without a release. Then the order orchestration, which is where the integration complexity lives and where a clean API pays back fastest. Leave the billing for last, because it is the system with the audit trail and the regulator's attention, and migrating it is a project with a parallel run and a reconciliation rather than a cutover. Throughout, the identifiers are the hard part: a customer, a service and an account each exist in both worlds, so the mapping table is the asset that makes the migration reversible. The mistake people make is starting with billing because it is the most painful, which puts the audit trail in flux while everything else is also changing.",
 "code": """# the order that keeps the risk contained, and the asset that makes it reversible
phase 1  catalogue extracted      read API in front of the old suite, writes still there
phase 2  order orchestration      new service owns the order, calls the old suite for fulfilment
phase 3  inventory               new model, reconciled daily against the devices and the old suite
phase 4  billing                 parallel run: old and new invoice, compared line by line
phase 5  decommission            old suite read only, then off

# the identifier map, which is the thing that makes a rollback possible
CREATE TABLE id_map (
  entity_type  VARCHAR(16) NOT NULL,     -- customer | service | account
  legacy_id    VARCHAR(64) NOT NULL,
  new_id       VARCHAR(64) NOT NULL,
  created_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (entity_type, legacy_id),
  UNIQUE KEY uq_new (entity_type, new_id)
);

# the parallel run that decides whether billing can move
SELECT COUNT(*) AS compared,
       SUM(CASE WHEN ABS(old_total_cents - new_total_cents) > 0 THEN 1 ELSE 0 END) AS mismatches,
       SUM(ABS(old_total_cents - new_total_cents)) AS value_at_risk_cents
FROM invoice_compare
WHERE period_start = :period_start;

# the exit criteria, written before the project starts
# mismatches = 0 for two consecutive billing periods
# every service in the new inventory reconciles to a device
# rollback tested: flip the read path back to the old suite in under 15 minutes""",
})

C.append({
 "name": "CPQ and catalogue-driven fulfilment",
 "lang": "sql",
 "body": "Configure, price, quote is the part of BSS that decides what a customer can buy, in what combination, at what price, and it is the system where a flexible product becomes a supportable order. Configuration is the rules: which components can combine, which are mutually exclusive, which require another, and which are only available in a region or to a segment. Pricing is the calculation: the base charge, the recurring charge, the one off, the discount, the proration for a mid period start, and the tax, all with a defined order of operations so the answer is reproducible. Quoting is the artefact: a time bounded offer with the exact configuration and price, which the order then references rather than recomputing, so a price change between quote and order does not change what the customer agreed to. The fulfilment half is the consequence: every configurable option has to map to something the OSS can actually deliver, and an option with no mapping is a product that can be sold and not provisioned. That is why the catalogue needs a service specification behind each product offering, and why the mapping is tested at the point the product is published rather than when a customer orders it. The mistake people make is building the configuration rules in the order capture UI, so the API, the partner channel and the call centre each enforce a different subset of them.",
 "code": """-- rules, price, quote: the three tables that make a configurable product safe to sell
CREATE TABLE config_rule (
  rule_id       VARCHAR(32) PRIMARY KEY,
  offer_id      VARCHAR(32) NOT NULL,
  rule_type     VARCHAR(24) NOT NULL,     -- requires | excludes | max_count | segment_only
  subject_code  VARCHAR(64) NOT NULL,
  target_code   VARCHAR(64) NULL,
  limit_value   INT NULL,
  effective_from DATE NOT NULL
);

CREATE TABLE price_component (
  offer_id      VARCHAR(32) NOT NULL,
  component_code VARCHAR(64) NOT NULL,
  charge_type   VARCHAR(16) NOT NULL,
  amount_cents  BIGINT NOT NULL,
  proration     VARCHAR(16) NOT NULL,     -- none | daily | monthly
  tax_code      VARCHAR(16) NOT NULL,
  PRIMARY KEY (offer_id, component_code)
);

CREATE TABLE quote (
  quote_id      VARCHAR(32) PRIMARY KEY,
  customer_id   VARCHAR(32) NOT NULL,
  offer_id      VARCHAR(32) NOT NULL,
  offer_version INT NOT NULL,
  configuration JSON NOT NULL,
  total_cents   BIGINT NOT NULL,
  valid_until   TIMESTAMP NOT NULL,       -- the price is held until this moment
  status        VARCHAR(16) NOT NULL
);

-- proration for a mid period start, specified rather than improvised
SELECT q.quote_id,
       SUM(CASE WHEN p.proration = 'daily'
                THEN ROUND(p.amount_cents * (:days_remaining / :days_in_period))
                ELSE p.amount_cents END) AS first_period_cents
FROM quote q
JOIN price_component p ON p.offer_id = q.offer_id
WHERE q.quote_id = :quote_id
GROUP BY q.quote_id;

-- the check that stops a product being sold before it can be provisioned
SELECT o.offer_id
FROM product_offer o
LEFT JOIN service_specification ss ON ss.offer_id = o.offer_id
WHERE o.status = 'published' AND ss.offer_id IS NULL;""",
})

C.append({
 "name": "Interconnect and settlement",
 "lang": "sql",
 "body": "Interconnect is the part of telecom where the counterparty is another operator, and settlement is the money that moves between them. Every call or message that crosses a network boundary is chargeable to somebody, and the records that prove it are exchanged in a standard format, validated, disputed and netted. The flow is: each side records the traffic it handed over, the records are exchanged and matched, the differences are disputed with evidence, the agreed volume is rated at the interconnect tariff, and the net balance is settled. The hard parts are all about disagreement. The two sides count the same traffic with different clocks, different rounding and different definitions of a billable event, so a tolerance is part of the contract rather than a sign of sloppiness. Records arrive in a fixed width format with a specification that changes, and a parser that silently misreads a field produces a settlement that is wrong by a percentage nobody notices until the audit. Disputes need the raw records retained for the period the contract allows, which is often years. Then the netting: a monthly settlement is a net position, not a payment per record, and the reconciliation has to show how the net was reached. The mistake people make is treating interconnect as an accounting problem, when the failures are data problems, and the fix is validating the files against the specification before they reach the rating engine.",
 "code": """-- records in, matched, disputed, rated, netted
CREATE TABLE interconnect_cdr (
  record_id     VARCHAR(64) PRIMARY KEY,
  direction     VARCHAR(8) NOT NULL,          -- inbound | outbound
  partner_id    VARCHAR(32) NOT NULL,
  a_number      VARCHAR(32) NOT NULL,
  b_number      VARCHAR(32) NOT NULL,
  started_at    TIMESTAMP NOT NULL,
  duration_sec  INT NOT NULL,
  source_file   VARCHAR(128) NOT NULL,
  ingested_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE interconnect_tariff (
  partner_id    VARCHAR(32) NOT NULL,
  destination   VARCHAR(16) NOT NULL,         -- zone or prefix group
  rate_micros_per_min BIGINT NOT NULL,
  valid_from    DATE NOT NULL,
  valid_to      DATE NULL,
  PRIMARY KEY (partner_id, destination, valid_from)
);

CREATE TABLE interconnect_dispute (
  dispute_id    VARCHAR(32) PRIMARY KEY,
  partner_id    VARCHAR(32) NOT NULL,
  period_start  DATE NOT NULL,
  record_count  INT NOT NULL,
  value_cents   BIGINT NOT NULL,
  status        VARCHAR(16) NOT NULL,         -- open | accepted | rejected
  evidence_path VARCHAR(256) NOT NULL
);

-- matching: what we recorded against what the partner says, within tolerance
SELECT w.destination,
       COUNT(*) AS our_records,
       SUM(w.duration_sec) AS our_seconds,
       SUM(p.duration_sec) AS partner_seconds,
       SUM(w.duration_sec) - SUM(p.duration_sec) AS delta_seconds
FROM interconnect_cdr w
LEFT JOIN partner_cdr p
  ON p.partner_id = w.partner_id AND p.record_id = w.record_id
WHERE w.direction = 'outbound' AND w.partner_id = :partner
  AND w.started_at >= :period_start AND w.started_at < :period_end
GROUP BY w.destination
HAVING ABS(SUM(w.duration_sec) - SUM(p.duration_sec)) > :tolerance_seconds;

-- the net settlement, from the agreed records only
SELECT SUM(ROUND(c.duration_sec / 60.0 * t.rate_micros_per_min) / 10000) AS net_cents
FROM interconnect_cdr c
JOIN interconnect_tariff t
  ON t.partner_id = c.partner_id
 AND t.destination = :destination
 AND DATE(c.started_at) >= t.valid_from
 AND (t.valid_to IS NULL OR DATE(c.started_at) < t.valid_to)
WHERE c.partner_id = :partner AND c.direction = 'outbound'
  AND c.started_at >= :period_start AND c.started_at < :period_end;""",
})

C.append({
 "name": "Data migration and cutover",
 "lang": "sql",
 "body": "A BSS or OSS migration is a data project with a deadline, and the deadline is a billing period or a contract date rather than a sprint. The plan that works has four parts. A mapping from the old model to the new one, written down and reviewed, with a decision for every field that has no home and every field that has two candidates. A migration that is repeatable, so it can run against a fresh copy of production as many times as needed, which means idempotent loads keyed on the legacy identifier and a full reload rather than an incremental patch. A reconciliation after each run, comparing counts, sums and a sample of records between the old and the new system, with a tolerance agreed before the run rather than after. And a cutover plan with a freeze window, a rollback that is a decision made in advance, and the parallel run that proves the new system produces the same bill before it produces the real one. The detail that decides success is the identifier: every migrated entity keeps its legacy id in a mapping table, so support can find a customer by the number they quote and a rollback does not orphan the data. The mistake people make is migrating the data and then discovering that the invoices, the open orders and the in-flight provisioning are not part of the model, so the first bill after cutover is missing everything that was mid-flight.",
 "code": """-- a repeatable migration: keyed on the legacy id, reloadable, reconciled
CREATE TABLE migration_run (
  run_id        BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT,
  source        VARCHAR(32) NOT NULL,
  started_at    TIMESTAMP NOT NULL,
  finished_at   TIMESTAMP NULL,
  status        VARCHAR(16) NOT NULL
);

CREATE TABLE customer_migrated (
  legacy_id     VARCHAR(64) PRIMARY KEY,
  new_id        VARCHAR(64) NOT NULL UNIQUE,
  run_id        BIGINT UNSIGNED NOT NULL,
  migrated_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- idempotent load: rerun the whole thing, do not patch it
INSERT INTO customer (id, email, name, created_at)
SELECT UUID(), LOWER(TRIM(l.email)), l.name, l.created_at
FROM legacy_customer l
WHERE NOT EXISTS (SELECT 1 FROM customer_migrated m WHERE m.legacy_id = l.id);

INSERT INTO customer_migrated (legacy_id, new_id, run_id)
SELECT l.id, c.id, :run_id
FROM legacy_customer l
JOIN customer c ON c.email = LOWER(TRIM(l.email))
WHERE NOT EXISTS (SELECT 1 FROM customer_migrated m WHERE m.legacy_id = l.id);

-- reconciliation: counts, sums and the things that are mid-flight
SELECT 'customers' AS entity,
       (SELECT COUNT(*) FROM legacy_customer) AS legacy,
       (SELECT COUNT(*) FROM customer_migrated) AS migrated,
       (SELECT COUNT(*) FROM legacy_customer l
        WHERE NOT EXISTS (SELECT 1 FROM customer_migrated m WHERE m.legacy_id = l.id)) AS missing
UNION ALL
SELECT 'open_orders',
       (SELECT COUNT(*) FROM legacy_order WHERE status NOT IN ('complete', 'cancelled')),
       (SELECT COUNT(*) FROM customer_order WHERE status NOT IN ('complete', 'cancelled')),
       (SELECT COUNT(*) FROM legacy_order o
        WHERE o.status NOT IN ('complete', 'cancelled')
          AND NOT EXISTS (SELECT 1 FROM customer_order n WHERE n.legacy_id = o.id))
UNION ALL
SELECT 'recurring_charges',
       (SELECT COUNT(*) FROM legacy_charge WHERE charge_type = 'recurring'),
       (SELECT COUNT(*) FROM invoice_line WHERE charge_type = 'recurring'),
       (SELECT COUNT(*) FROM legacy_charge l
        WHERE l.charge_type = 'recurring'
          AND NOT EXISTS (SELECT 1 FROM invoice_line n WHERE n.legacy_id = l.id));""",
})

C.append({
 "name": "Regulatory compliance",
 "lang": "text",
 "body": "A telecom is a regulated business, and the systems have to produce evidence on demand, which makes compliance a data requirement rather than a policy document. The obligations cluster into a few shapes. Identity: know your customer means the identity verification, the documents and the retention period, with an auditable trail of what was checked and when. Data protection: the lawful basis for processing, the retention schedule per data category, the ability to delete or export a customer's data, and the record of who accessed it. Lawful interception: the capability to provide call records and, in many jurisdictions, content, to an authorised body, under a warrant, with an audit trail that proves it was lawful and who used it. Billing and tax: the invoice format the regulator requires, the tax treatment per jurisdiction, and the retention of the records for the statutory period. Number portability and emergency services: the obligation to route correctly and to keep the number data current. The engineering consequence is that retention is per data category and enforced by the system rather than by a backup expiring, and that every access to sensitive data is logged with a reason. The mistake people make is treating retention as a backup policy, so the data that should have been deleted at eighteen months is still in an archive that nobody can query but that is still a liability.",
 "code": """# the obligations, and the system artefact that proves each one
# KYC             identity verified, documents, method, timestamp, auditor
# data protection lawful basis per purpose, retention per category, export and erasure
# lawful intercept warrant reference, scope, who executed it, audit trail
# billing / tax   invoice format, tax per jurisdiction, retention period
# portability     number data current, routing correct, emergency services

-- retention per category, enforced by the system rather than by a backup expiring
CREATE TABLE retention_policy (
  data_category  VARCHAR(32) PRIMARY KEY,
  retain_months  INT NOT NULL,
  legal_basis    VARCHAR(64) NOT NULL,
  delete_method  VARCHAR(32) NOT NULL       -- hard_delete | anonymise
);

-- every access to sensitive data carries a reason and an actor
CREATE TABLE access_audit (
  accessed_at   TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  actor_id      VARCHAR(64) NOT NULL,
  actor_role    VARCHAR(32) NOT NULL,
  subject_id    VARCHAR(64) NOT NULL,
  data_category VARCHAR(32) NOT NULL,
  reason_code   VARCHAR(32) NOT NULL,
  record_count  INT NOT NULL
);

-- the erasure request, which has to reach every store rather than the primary table
SELECT 'billing'   AS store, COUNT(*) FROM invoice_line  WHERE customer_id = :customer
UNION ALL SELECT 'usage',      COUNT(*) FROM usage_raw     WHERE service_id IN (SELECT service_id FROM service WHERE customer_id = :customer)
UNION ALL SELECT 'cdr',        COUNT(*) FROM interconnect_cdr WHERE a_number = :msisdn OR b_number = :msisdn
UNION ALL SELECT 'audit',      COUNT(*) FROM access_audit  WHERE subject_id = :customer;

-- and the lawful intercept record, which is the one an auditor asks for first
SELECT warrant_reference, scope, executed_by, executed_at, records_provided
FROM lawful_intercept_log
WHERE executed_at >= :period_start AND executed_at < :period_end;""",
})

C.append({
 "name": "Churn and analytics",
 "lang": "sql",
 "body": "Telecom analytics is mostly about churn, and churn is a data problem before it is a model: the label is a customer who left, the features are the behaviour before they left, and the trap is that most of the data is only available for customers who stayed. Start from the definition, because churn means different things to different teams: a voluntary cancellation, a port out to another operator, a non payment that becomes a disconnect, a downgrade that halves revenue. Pick one, define the observation window and the outcome window, and keep them fixed so a model in March is comparable to one in June. Then the features that actually predict: a drop in usage, a support ticket spike, a failed payment, a contract end date approaching, a competitor offer in the area, and the tenure. The output has to be actionable, so a churn score becomes a segment with an offer rather than a number in a dashboard, and the offer's success is measured against a control group, because the customers most likely to churn are also the ones most likely to accept a discount they did not need. Then the reporting the business runs on: revenue by segment, ARPU, net adds, and the reconciliation of all of it to the billing system, since an analytics number that disagrees with finance is a number nobody uses. The mistake people make is training on customers who are still active and calling that a churn model, which learns what a retained customer looks like rather than what a leaving one does.",
 "code": """-- the label, the window, and the features, defined once and reused
CREATE TABLE churn_label (
  customer_id   VARCHAR(32) NOT NULL,
  observation_start DATE NOT NULL,
  observation_end   DATE NOT NULL,
  churned       BOOLEAN NOT NULL,          -- voluntary cancel, port out or disconnect
  churn_type    VARCHAR(24) NOT NULL,
  PRIMARY KEY (customer_id, observation_start)
);

-- features as of the observation window, not as of today
SELECT c.customer_id,
       c.tenure_months,
       c.contract_end_date,
       u.usage_gb_30d,
       u.usage_gb_90d,
       COALESCE(u.usage_gb_30d / NULLIF(u.usage_gb_90d / 3.0, 0), 1) AS usage_trend,
       COALESCE(t.tickets_30d, 0) AS tickets_30d,
       COALESCE(p.failed_payments_90d, 0) AS failed_payments_90d,
       CASE WHEN c.contract_end_date BETWEEN :observation_end AND :observation_end + INTERVAL 60 DAY
            THEN 1 ELSE 0 END AS contract_ending_soon,
       l.churned
FROM customer_snapshot c
LEFT JOIN usage_rollup u ON u.customer_id = c.customer_id AND u.as_of = :observation_end
LEFT JOIN ticket_rollup t ON t.customer_id = c.customer_id AND t.as_of = :observation_end
LEFT JOIN payment_rollup p ON p.customer_id = c.customer_id AND p.as_of = :observation_end
LEFT JOIN churn_label l
  ON l.customer_id = c.customer_id AND l.observation_start = :observation_start;

-- the campaign result that needs a control group to mean anything
SELECT arm,
       COUNT(*) AS customers,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 2) AS churn_pct
FROM retention_campaign
WHERE started_at >= :period_start
GROUP BY arm;                                  -- treated | control

-- and the number finance will check against the billing system
SELECT DATE_FORMAT(period_start, '%Y-%m') AS month,
       SUM(amount_cents) / 100.0 AS revenue,
       COUNT(DISTINCT service_id) AS services
FROM invoice_line
WHERE period_start >= :year_start
GROUP BY month ORDER BY month;""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "Billing a service that was never provisioned",
  "wrong": "The commercial order completes and billing starts on the activation date in the order, while the provisioning failed silently, so the customer is charged for a service that does not work.",
  "right": "Billing starts on an activation event from the OSS, with a reconciliation that compares provisioned services against billed services every period.",
  "why": "The order system knows intent and the network knows reality. Without an event that proves activation, the gap between them is a customer complaint and a refund.",
 },
 {
  "title": "Rating usage at ingestion time",
  "wrong": "Each usage record is priced the moment it arrives, so a tariff change mid period is applied to the whole period and the bill does not match the published price list.",
  "right": "Rate against the tariff in force at the usage timestamp, in a batch, with the tariff version recorded on every rated record.",
  "why": "The price that applies is the one in force when the usage happened. Rating at ingestion makes the answer depend on processing order rather than on the effective date.",
 },
])

PAGE["interview"].extend([
 {"q": "What is the difference between OSS and BSS, and where do they meet?",
  "a": "BSS covers the customer and the money: catalogue, order, billing, care. OSS covers the network and the service: inventory, provisioning, assurance. They meet at the service order, where a commercial product becomes a set of technical actions, and the identifier both sides agree on is the service id rather than the product id."},
 {"q": "Why is the product versus service distinction so important in telecom?",
  "a": "Because a product is what the customer buys and is priced, and a service is what delivers it and is assured. Collapsing them merges the catalogue with the inventory, so a pricing change becomes a network change and an outage has no commercial owner. SID draws the line and the Open APIs follow it."},
 {"q": "How do you reconcile a telecom billing system?",
  "a": "With independent reconciliations that each compare two sources that should agree: provisioned against billed services, rated against mediated usage, invoice totals against lines, payments against settlement, ledger against billing. Each has a tolerance, an owner and a value at risk, because a count of breaks hides the one that matters."},
 {"q": "What makes a usage based bill wrong even when the rating logic is correct?",
  "a": "The timestamp, the duplicate and the late record. Rating must use the tariff in force at the usage time, duplicates from provider retries must be deduplicated on the provider record id, and a record arriving after the period closes needs a defined treatment rather than being dropped. Rounding is the fourth, because a fraction of a unit across millions of records is a reconciliation break."},
 {"q": "What would you migrate first in a legacy BSS modernisation, and why?",
  "a": "The catalogue, because it is read heavy, changes often and the business wants to change it without a release. Then order orchestration, where the integration complexity is. Billing last, because it holds the audit trail and needs a parallel run with a line by line comparison before it can be trusted."},
])

INTERVIEW_KINDS.extend(["fundamentals", "fundamentals", "practical", "practical", "system design"])
