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
     "code": r'''def decompose(line, catalogue): return ServiceOrder(spec=..., resources=[...])'''},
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
