# -*- coding: utf-8 -*-
"""Deep page: Honeycomb."""

from diagrams import chain, steps

PAGE = {
 "title": "Honeycomb",
 "standfirst": "Honeycomb is built on one opinion: store the whole event, with every field you might ever ask about, and work out the question later. No pre-aggregation, no metrics whitelist, no schema decision made before you understand the incident. Everything else in the product follows from that, including why cardinality is a feature and why sampling is the price.",
 "what": {
  "plain": "An event in Honeycomb is one wide row: a request, a span, or a job, with dozens or hundreds of fields attached. Events go into a dataset through an API key, are stored as columns, and are queried directly rather than read from a rollup. The query builder picks a visualization, filters with where clauses, groups by any field, and returns a chart or a heatmap over raw events. Traces are just events that carry a trace id and a parent id, so the waterfall is a query. SLOs are queries with a target, and BubbleUp is a comparison of one group of events against a baseline, ranked by which field differs most.",
  "picture": "An API is slow for one customer and fine for everyone else. There is no metric for that customer, and there never will be. An engineer filters the last hour to that customer's id, gets a p99 of four seconds against 180ms for everyone else, groups by endpoint and finds one route, then runs BubbleUp and sees that every slow event carries a particular feature flag. None of those fields was declared in advance, and the whole investigation takes four minutes on raw events.",
  "aside": "The trade is volume. Wide events cost more per request than a handful of metrics, and the answer is sampling rather than thinning the event, because a thin event cannot answer the question you did not think of. That is why sampling is not an optimisation on this page, it is part of the design.",
 },
 "why": {
  "problem": "Metrics answer questions you thought of when you instrumented. The expensive incidents are the ones where the answer is a dimension nobody thought to record, a customer id, a build hash, a feature flag, a region pair. Adding a dimension to a metrics system is a schema change and a backfill; with wide events it is a field that is already in the data, waiting to be grouped by.",
  "before": "Before this model, the choice was between logs, which have every field but no aggregation, and metrics, which aggregate but only on the dimensions you declared. Honeycomb's contribution was to make the log line a first class queryable row: store the fields, index them as columns, and let the aggregation be decided at query time rather than at write time.",
  "aside": "The trade is that you cannot store everything at full fidelity for every request at a large scale, so you sample. The discipline is choosing what to keep, which is why Refinery and dynamic sampling matter as much as the query builder.",
 },
 "concepts": [
  {"name": "A wide event, not a metric: the data model",
   "body": "One event is one unit of work: an HTTP request, a database call, a background job. It carries every field you attached to it, from the route and the status to the customer id, the feature flags, the build hash and the retry count. Events are stored as columns and queried directly, so a query groups by whatever field exists in the data rather than by whatever someone declared in advance. That is the whole architectural bet: the schema decision moves from write time to query time, which is the right direction when the question is unknown. The practical consequence is that a good event is wide and boring: many small scalar fields with consistent names, rather than a blob of JSON in one field. A nested object is queryable but awkward, and a field named after its source rather than its meaning is a field nobody finds during an incident.",
   "code": r"""# one event, as the API receives it: wide, flat, and named for meaning
curl -s -X POST https://api.honeycomb.io/1/batch/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '[
  {"data": {
    "service.name": "checkout",
    "name": "POST /orders/:id/charge",
    "duration_ms": 1842.7,
    "http.status_code": 502,
    "http.route": "/orders/:id/charge",
    "customer.id": "c-8891",
    "customer.tier": "enterprise",
    "feature.checkout_v2": true,
    "build.sha": "4f2c1ab",
    "region": "ap-south-1",
    "retry.count": 2,
    "trace.trace_id": "a1b2c3d4e5f60718",
    "trace.span_id": "9f2c1a8b4e5d",
    "error": true,
    "error.message": "upstream timeout"
  }}]'
# 202 Accepted

# what fields exist in the dataset, and how many distinct values each has
curl -s https://api.honeycomb.io/1/columns/checkout -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" \
  | jq '.[] | {key_name, type, hidden}' | head -20""",
   "lang": "bash"},
  {"name": "High cardinality is the feature, not the problem",
   "body": "A field with a million values is a problem in a metrics system, because each value would be a series. Here it is the point: grouping by customer id, trace id or build sha is how you find the one customer, the one deploy or the one trace that explains the incident. The cost model is different too, because you pay for event volume rather than for series count, so a wide event with a unique id in it does not multiply the bill the way a dimension does. The only real limits are the column count per event and the query cost of grouping by something with enormous cardinality, which shows up as a slow query rather than a bill. The discipline that remains is naming: a high cardinality field is useful only if it is consistent across services, so trace.trace_id means the same thing everywhere and a customer identifier is the same field name in every service.",
   "code": r"""# group by a field with a million values, which is the whole point
# VISUALIZE: COUNT   GROUP BY: customer.id   WHERE: error = true
curl -s -X POST https://api.honeycomb.io/1/query_result/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '{
  "calculations": [{"op": "COUNT"}],
  "breakdowns": ["customer.id"],
  "filters": [{"column": "error", "op": "=", "value": true}],
  "time_range": 3600,
  "orders": [{"column": "COUNT", "order": "descending"}],
  "limit": 10
}' | jq '.data.series[] | {customer: .key[0], errors: .events[].count}'
# c-8891: 412      <- one customer, 412 errors, everyone else single digits""",
   "lang": "bash"},
  {"name": "The query builder: visualize, where, group by",
   "body": "Every query in Honeycomb has the same four parts: a visualization and calculation, a set of where clauses, a set of group by fields, and a time range. The calculations worth knowing are COUNT, COUNT DISTINCT, SUM, AVG, P50, P95, P99, MAX and HEATMAP. The where clauses are ANDed by default and can be grouped for OR logic. Group by takes any field, and the limit is what stops a group by with ten thousand values from drawing ten thousand lines. A heatmap is the one visualization that shows the shape of a distribution over time, which is how you see a tail that an average hides. The query is also an API call, which matters because it means a dashboard, an SLO and an alert are all the same object with a different consumer, and a query you built in the UI can be exported and run in CI.",
   "code": r"""# VISUALIZE p99(duration_ms)  WHERE service.name = checkout  GROUP BY http.route
curl -s -X POST https://api.honeycomb.io/1/query_result/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '{
  "calculations": [{"op": "P99", "column": "duration_ms"}],
  "breakdowns": ["http.route"],
  "filters": [{"column": "service.name", "op": "=", "value": "checkout"}],
  "time_range": 3600
}' | jq '.data.series[] | {route: .key[0], p99: .events[0].P99}'
# /orders/:id/charge: 8420.1     <- the route that owns the tail
# /orders/:id: 186.2

# the same query as a heatmap: HEATMAP(duration_ms)
# and with a having clause, which filters the groups rather than the events
"havings": [{"column": "P99(duration_ms)", "op": ">", "value": 2000}]""",
   "lang": "bash"},
  {"name": "Traces and the waterfall, from symptom to span",
   "body": "A trace is not a separate store: it is the set of events that share a trace id, with a parent span id that gives the tree its shape. Open a trace and you get a waterfall, one bar per span, sorted by time, with the total duration at the top and the children indented underneath. The root span is the request as the user experienced it; the leaves are usually the database call or the outbound HTTP call that actually took the time. The two fields that make this work are the trace id and the parent span id, and they have to be propagated across every service boundary, which is what OpenTelemetry does for you. The failure that matters is a trace that stops at a boundary: a service without instrumentation, or a client that does not propagate the header, and the waterfall makes that visible immediately because the bar simply ends.",
   "code": r"""# the spans of one trace, ordered, with their parent, which is the waterfall
curl -s -X POST https://api.honeycomb.io/1/query_result/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '{
  "calculations": [{"op": "MAX", "column": "duration_ms"}],
  "breakdowns": ["trace.span_id", "trace.parent_id", "name"],
  "filters": [{"column": "trace.trace_id", "op": "=", "value": "a1b2c3d4e5f60718"}],
  "time_range": 86400
}' | jq -r '.data.series[] | [.key[2], .events[0].MAX] | @tsv' | sort -k2 -rn
# POST /orders/:id/charge        8420.1
#   POST payments.internal       8210.4
#     SELECT orders              8190.2     <- the leaf that owns the time""",
   "lang": "bash"},
  {"name": "BubbleUp: from a symptom to the field that explains it",
   "body": "BubbleUp compares a selected set of events against the rest of the same dataset over the same window, and ranks every field by how differently it behaves in the two sets. Select the slow requests, run BubbleUp, and it tells you which field values are over represented: this customer, this build, this region, this feature flag. It is the closest thing to a search for the unknown, and it is the reason the wide event model pays off, because the field it finds has to already exist in the data. The comparison is statistical rather than causal, so the output is a hypothesis: a field that is over represented is a lead, and the next step is a query that holds it constant. In practice the most useful runs are on a small, specific population, because a comparison over everything returns the biggest field differences in the dataset rather than the ones that explain your incident.",
   "code": r"""# the manual version of what BubbleUp automates: compare two populations field by field
# population A: the slow requests        population B: everything else, same window
curl -s -X POST https://api.honeycomb.io/1/query_result/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '{
  "calculations": [{"op": "COUNT"}],
  "breakdowns": ["feature.checkout_v2"],
  "filters": [
    {"column": "duration_ms", "op": ">", "value": 2000},
    {"column": "service.name", "op": "=", "value": "checkout"}
  ],
  "time_range": 3600
}' | jq '.data.series[] | {flag: .key[0], n: .events[0].COUNT}'
# true: 1,204     false: 41      <- the flag is over represented in the slow set

# then hold it constant and see whether the symptom follows it
# WHERE feature.checkout_v2 = true  GROUP BY http.route  VISUALIZE p99(duration_ms)""",
   "lang": "bash"},
  {"name": "SLOs, error budgets and burn rate alerts",
   "body": "An SLO in Honeycomb is a query plus a target: the proportion of good events that must stay above a number over a window. The good events are defined by a filter, so an SLO is really a decision about what counts as good, written down. The error budget is what remains, and burn rate is how fast you are spending it: a burn rate of 1 spends the whole budget over the SLO window exactly, a burn rate of 14.4 spends 2 percent of a 30 day budget in an hour. Burn rate alerts are the point, because they page on the rate at which you are failing the objective rather than on a threshold on a raw metric. The common pattern is multiwindow: a fast burn over one hour at a high multiplier pages, and a slow burn over six hours opens a ticket. The failure mode is an SLO that nobody agreed to, defined on a filter nobody understands, which produces an alert the team mutes rather than a conversation about reliability.",
   "code": r"""# the SLO query: good events over total events, as a proportion
# good = status < 500 and duration_ms < 500
curl -s -X POST https://api.honeycomb.io/1/query_result/checkout \
  -H "X-Honeycomb-Team: $HONEYCOMB_API_KEY" -H 'Content-Type: application/json' -d '{
  "calculations": [{"op": "COUNT"}],
  "filters": [{"column": "service.name", "op": "=", "value": "checkout"}],
  "time_range": 2592000
}' | jq '.data.series[0].events[0].COUNT'

# burn rate arithmetic, worth memorising
# 30 day window, 99.9 percent target -> 43.2 minutes of budget
# burn 1x   spends it in 30 days
# burn 14.4x spends 2 percent of the budget in 1 hour   -> page
# burn 6x   spends 5 percent in 6 hours                 -> page or ticket
# burn 1x   spends 10 percent in 3 days                 -> ticket""",
   "lang": "bash"},
  {"name": "Sampling and the ingest budget",
   "body": "Wide events at full fidelity are the ideal and they are also a bill. The answer is sampling, and the important distinction is where it happens. Head sampling decides at the SDK, before the trace exists, and it is cheap but blind: it keeps a random percentage and drops the rest, including the interesting requests. Tail sampling decides after the trace is complete, which means it can keep every error, every slow request and a percentage of everything else, and that is what Refinery does as a proxy in front of Honeycomb. Dynamic sampling goes further and keys the decision on a field, so you keep one in a hundred of the ordinary traffic and all of the traffic from your largest customers, without knowing in advance which is which. The rule that keeps this honest is that the sampling rate must be visible next to any number you read, because a count of sampled events is not a count of requests.",
   "code": r"""# Refinery in front of Honeycomb: keep errors and slow traces, sample the rest
# rules.yaml
Sampler:
  DynamicSampler:
    SampleRate: 10            # keep 1 in 10 of what reaches this rule
    ClearFrequency: 30s
    FieldList: ["customer.tier", "http.status_code"]
Rules:
  - Name: keep_errors
    SampleRate: 1             # keep everything
    Conditions: {field: error, operator: "=", value: true}
  - Name: keep_slow
    SampleRate: 1
    Conditions: {field: duration_ms, operator: ">", value: 2000}
  - Name: default
    SampleRate: 10

# and the SDK side, for the traffic you never want to lose
# OTEL_TRACES_SAMPLER=parentbased_traceidratio
# OTEL_TRACES_SAMPLER_ARG=0.1

# the number to put next to any count you read out loud
# "1,204 errors" is 1,204 sampled events at 1 in 10: about 12,000 errors""",
   "lang": "bash"},
  {"name": "Instrumentation: OpenTelemetry and what a good span carries",
   "body": "Honeycomb takes OpenTelemetry natively, so the instrumentation is the standard one: an SDK in the service or a collector in the cluster, exporting OTLP to the Honeycomb endpoint with a team and dataset header. The decisions that decide whether the data is useful are all about the span. A span name should be low cardinality and describe the operation, like POST /orders/:id/charge, not the URL with an id in it, because the name is what you group by. The attributes should be the fields you would ask a question about: the customer, the build, the feature flags, the retry count, the region. Span events and exceptions carry the error detail. And the trace context has to be propagated, or the waterfall ends at your first outbound call. The mistake that costs the most is instrumenting for the dashboard you already have rather than for the question you cannot answer yet, which is the whole reason to use this tool.",
   "code": r"""# the collector that ships to Honeycomb, with the two headers that route the data
exporters:
  otlp:
    endpoint: "api.honeycomb.io:443"
    headers:
      x-honeycomb-team: "${HONEYCOMB_API_KEY}"
      x-honeycomb-dataset: "checkout"
service:
  pipelines:
    traces: {receivers: [otlp], exporters: [otlp]}
    metrics: {receivers: [otlp], exporters: [otlp]}

# and a span that carries what an investigation needs
span.setAttribute("http.route", "/orders/:id/charge")     // low cardinality name
span.setAttribute("customer.id", customerId)              // the field you will group by
span.setAttribute("customer.tier", tier)
span.setAttribute("feature.checkout_v2", flags.checkoutV2)
span.setAttribute("build.sha", process.env.GIT_SHA)
span.setAttribute("retry.count", retries)
# and the name of the span, not the URL
tracer.startActiveSpan("POST /orders/:id/charge", (span) => { ... })""",
   "lang": "js"},
 ],
}

PAGE["worked"] = [
 {"title": "The slow customer nobody has a metric for",
  "problem": "Support reports that one enterprise customer sees four second page loads. The service dashboard shows p99 at 180ms, flat. There is no metric for that customer and no plan to add one, because the request is a one off.",
  "steps": [
   {"text": "Filter to the customer and compare, which is the whole investigation in one query.",
    "code": r"""# VISUALIZE P99(duration_ms)  WHERE customer.id = c-8891  GROUP BY http.route
# /orders/:id/charge  8420.1
# /orders/:id          186.2
# everyone else, same window: /orders/:id/charge 240.1""",
    "lang": "bash"},
   {"text": "Check whether it is the customer or the route, by holding the route constant.",
    "code": r"""# WHERE http.route = /orders/:id/charge  GROUP BY customer.tier  VISUALIZE P99(duration_ms)
# enterprise 8412.4, standard 251.7, free 244.9""",
    "lang": "bash"},
   {"text": "Run BubbleUp on the slow population, which is how the unknown field surfaces.",
    "code": r"""# select duration_ms > 2000, run BubbleUp against the rest of the dataset
# feature.checkout_v2 = true  appears in 96 percent of the slow set, 4 percent of the baseline""",
    "lang": "bash"},
   {"text": "Confirm the flag is the cause rather than a coincidence of the same deploy.",
    "code": r"""# WHERE feature.checkout_v2 = true  GROUP BY http.route  VISUALIZE P99(duration_ms)
# /orders/:id/charge 8390.2, other routes unchanged: the flag is scoped to the slow path""",
    "lang": "bash"},
   {"text": "Fix it, then make the query permanent as an SLO on that route rather than a metric per customer.",
    "code": r"""# SLO: /orders/:id/charge, good = duration_ms < 500, target 99 percent over 30 days
# the customer is covered by the route SLO, and so is every future customer""",
    "lang": "bash"}],
  "final": "A customer specific problem answered from fields that already existed, a flag identified as the cause, and an SLO on the route so the next customer is covered without a new metric."},
 {"title": "The trace that ends at the queue",
  "problem": "A checkout request takes nine seconds. The trace shows the API spending 400ms and then nothing, and the worker that processes the order is invisible. The API gets blamed for a problem that is not in the API.",
  "steps": [
   {"text": "Open the trace and look at where the waterfall stops, which is the diagnostic itself.",
    "code": r"""# the trace for one slow request
# POST /orders 412ms
#   POST payments.internal 390ms
# the bar ends there: no child spans, and no worker spans in the same trace""",
    "lang": "bash"},
   {"text": "Check whether the worker emits events at all, before blaming propagation.",
    "code": r"""# VISUALIZE COUNT  WHERE service.name = worker  GROUP BY name
# order.process  12,410     <- the worker is instrumented""",
    "lang": "bash"},
   {"text": "Check whether the worker's events carry the trace id, which is the propagation question.",
    "code": r"""# VISUALIZE COUNT  WHERE service.name = worker AND trace.trace_id != "" 
# 0 of 12,410           <- the worker starts a new trace, so the two halves never join""",
    "lang": "bash"},
   {"text": "Fix the propagation: the message must carry the trace context, and the consumer must resume it.",
    "code": r"""// producer
const carrier = {};
propagation.inject(context.active(), carrier);
await queue.publish({ ...payload, traceparent: carrier.traceparent });

// consumer
const ctx = propagation.extract(context.active(), msg);
tracer.startActiveSpan("order.process", { root: false }, ctx, (span) => { ... });""",
    "lang": "js"},
   {"text": "Verify that the two halves are one trace, and that the slow span is where you thought.",
    "code": r"""# one trace id now spans API and worker
# POST /orders 412ms
#   POST payments.internal 390ms
# order.process (worker) 8,410ms
#   SELECT inventory 8,200ms""",
    "lang": "bash"}],
  "final": "A broken trace read as the diagnosis, propagation fixed at the queue, and the real slow span found in the worker where nobody had looked."},
]

PAGE["mistakes"] = [
 {"title": "Instrumenting for the dashboard you already have",
  "wrong": r"""// only the fields the old dashboard grouped by
span.setAttribute("route", route);
span.setAttribute("status", status);""",
  "right": r"""span.setAttribute("http.route", route);
span.setAttribute("http.status_code", status);
span.setAttribute("customer.id", customerId);
span.setAttribute("customer.tier", tier);
span.setAttribute("build.sha", sha);
span.setAttribute("feature.checkout_v2", flag);
span.setAttribute("retry.count", retries);""",
  "why": "The value of a wide event is answering the question you did not anticipate. If the event only carries the fields an old dashboard needed, you have rebuilt a metrics system with extra steps and the next incident is still unanswerable. You find it during an incident, when the field you need is simply absent. Instrument for the questions your team argues about: who is affected, what changed, which path, which flag. Adding fields later is a redeploy, and the data before it is gone."},
 {"title": "High cardinality names instead of low cardinality names",
  "wrong": r"""span name: "GET /orders/8f2c1a9b"
span.setAttribute("url", req.originalUrl);   // includes the query string""",
  "right": r"""span name: "GET /orders/:id"
span.setAttribute("http.route", "/orders/:id");
span.setAttribute("http.query.count", Object.keys(req.query).length);""",
  "why": "The span name is what you group by to find the slow endpoint. A name with an id in it makes every request its own group, so the group by returns thousands of rows and the slow endpoint never aggregates. It also makes the waterfall unreadable, because each span has a different name. You find it as a group by with a limit that returns noise. Name the operation with the route pattern, and put the identifiers in attributes where they are queried rather than grouped."},
 {"title": "Reading a sampled count as a real count",
  "wrong": r""""we had 1,204 errors in that hour"
# when the sampler kept one in ten""",
  "right": r""""about 12,000 errors, sampled at 1 in 10"
# and put the sample rate on the chart, or query the rate alongside the count""",
  "why": "Sampling changes what a count means, and a number quoted without its rate is wrong by whatever the sampler did. That matters when the number goes into an incident review, a capacity decision or an SLO, because the target is a proportion of real requests and the data is a proportion of sampled ones. You find it when two dashboards disagree or when a count does not match the load balancer. Put the rate next to the number, or compute proportions rather than raw counts, which sampling preserves."},
 {"title": "An SLO nobody agreed to",
  "wrong": r"""# SLO on a query one engineer wrote, target picked to look achievable
# good = status < 500 and duration_ms < 800 and region = ap-south-1""",
  "right": r"""# SLO on the user facing route, target agreed with the product owner
# good = status < 500 and duration_ms < 500, all regions, 30 day window""",
  "why": "An SLO is a promise about reliability, so the target and the definition of good are decisions for the team that owns the product, not for whoever writes the query. An SLO with a filter nobody understands produces alerts nobody trusts, and the first response is a mute. You find it as a burn alert that gets silenced every week. Write the definition in the same sentence as the target, get it agreed, and keep it to one or two per service."},
 {"title": "No sampling, then a surprise bill",
  "wrong": r"""# every span at full fidelity from every service, no sampler
# the bill arrives before the sampling policy does""",
  "right": r"""# tail sampling: keep every error and every slow trace, sample the rest
# and one in ten of the ordinary traffic, keyed on customer tier""",
  "why": "Wide events are worth their cost only if the cost is managed deliberately, and the default is to send everything. Without sampling, a traffic spike or a debug deploy becomes a bill, and the response is a panic cut that removes the fields you need. You find it as ingest growing faster than traffic. Decide the policy before the bill: keep errors and slow traces at full rate, sample the ordinary traffic, and write the rate down next to any number you quote."},
]

PAGE["interview"] = [
 {"q": "What is a wide event, and how is it different from a log line?",
  "a": "A wide event is one unit of work with every field you attached to it, stored as columns so it can be aggregated. A log line is text with some structure that you search. The difference is that a wide event is designed to be grouped and filtered across any field, so the question can be decided at query time rather than at write time. In practice it looks like a very structured log line with consistent field names and no blob of JSON in the middle."},
 {"q": "Why is high cardinality a feature here and a problem in metrics?",
  "a": "In a metrics system each unique combination of dimensions is a stored series, so a field with a million values multiplies the cost and the query time. Here events are stored whole and you pay for volume, so grouping by customer id or build sha costs a query rather than a series. That is what makes it possible to find the one customer or the one deploy without having declared the field as a metric in advance."},
 {"q": "Walk me through the query builder.",
  "a": "A visualization and calculation, a set of where clauses, a set of group by fields, and a time range. The calculation is an aggregate like COUNT, P99 or HEATMAP; the where clauses narrow the population; the group by decides the series; the limit stops a high cardinality group by from drawing thousands of lines. The same query is an API call, which is why a dashboard, an SLO and an alert are the same object with a different consumer."},
 {"q": "What does BubbleUp actually do?",
  "a": "It compares the events you selected against the rest of the dataset over the same window and ranks every field by how differently the two populations behave. It is a search for a field you did not think to look at, and it only works because the field is already in the data. The result is a hypothesis rather than a cause: the next step is a query that holds that field constant and checks whether the symptom follows it."},
 {"q": "How do you find the slow hop in a request?",
  "a": "Open the trace and read the waterfall: the root span is the user experience and the leaves are where the time goes, usually a database or an outbound call. If the waterfall stops at a service boundary, the problem is propagation rather than latency. The span name and the parent id are what make the tree, so the first check when a trace looks wrong is whether the trace id is present in every service's events."},
 {"q": "What is burn rate and why alert on it?",
  "a": "Burn rate is how fast you are spending the error budget: 1x spends the whole budget over the SLO window, 14.4x spends 2 percent of a 30 day budget in an hour. Alerting on burn rate pages you on the rate of failure against an agreed objective rather than on a raw metric crossing a number, and a multiwindow setup separates a fast burn that pages from a slow burn that opens a ticket. It only works if the SLO definition and target are agreed with the product owner."},
 {"q": "Head sampling or tail sampling?",
  "a": "Head sampling decides at the SDK before the trace exists: cheap, and blind, because it drops errors and slow requests at the same rate as everything else. Tail sampling decides after the trace is complete, so it can keep every error and every slow trace and sample only the ordinary traffic, which is what Refinery does. In practice you do both: a light head sample to cut volume early, and a tail sampler to make sure the interesting traces survive."},
 {"q": "A count on the dashboard disagrees with the load balancer. Why?",
  "a": "Sampling is the first suspect: a sampled count is not a real count, and the ratio is the sample rate. Then the time range and the clock skew between the sources, then whether some events were dropped by the SDK or the collector under backpressure. Proportions survive sampling and raw counts do not, which is why SLOs are defined as proportions."},
 {"q": "How would you instrument a new service so the next incident is answerable?",
  "a": "OpenTelemetry with OTLP to Honeycomb, span names from the route pattern rather than the URL, and attributes for the things people argue about: customer, tier, build, flags, retries, region, and the error detail on the span. Propagate context on every outbound call and every queue message. Then a light sample at the SDK and a tail sampler that keeps errors and slow traces. The test is whether you can answer a question about a specific customer without a redeploy."},
 {"q": "When is a metrics system the better choice?",
  "a": "When the questions are known and cheap, like CPU across a fleet, and the volume of requests makes full fidelity events expensive for no benefit. Metrics are also better for long retention at low cost, and for alerting on simple thresholds. The honest answer is that most teams run both: metrics for the shape of the system and wide events for the incidents where the shape does not explain anything."},
]

PAGE["practice"] = [
 {"task": "Send wide events from a small service, then answer a question about one specific customer without changing the code.",
   "good": "Events with customer, build, flag and route fields, a group by on customer id returning a real answer, and a note on which field you added and why. A good answer shows the query, not the screenshot."},
 {"task": "Take a slow request, open its trace, and either find the slow span or prove that propagation is broken.",
   "good": "A waterfall read in order, the parent child chain quoted, and the slow leaf named. A good answer checks whether the trace id exists in every service before concluding anything about latency."},
 {"task": "Write an SLO for one user facing route and a burn rate alert pair, then explain what each alert means in one sentence.",
   "good": "A definition of good that a product owner could agree to, a target with a window, a fast burn and a slow burn with their multipliers, and a sentence per alert describing the action. A good answer says how sampling affects the numbers."},
]

PAGE["next"] = [
 ("Honeycomb documentation", "https://docs.honeycomb.io/"),
 ("Honeycomb, OpenTelemetry setup", "https://docs.honeycomb.io/send-data/opentelemetry/"),
 ("Honeycomb, SLOs", "https://docs.honeycomb.io/working-with-your-data/slos/"),
 ("Refinery, the sampling proxy", "https://docs.honeycomb.io/manage-data-volume/refinery/"),
]

COMPANY = [
 {"title": "A team of five who moved from metrics to events",
  "context": "A five person product team runs eight services and about 900 requests a second at peak. They came from a metrics system where every new question needed a new instrumented metric and a deploy. They now send OpenTelemetry traces with wide attributes into Honeycomb, sample at the SDK, and run a tail sampler in the cluster. Their work is mostly deciding what a span should carry, and keeping the ingest bill flat while the number of services grows.",
  "flow": [
   {"step": "One OpenTelemetry collector per cluster, exporting OTLP to Honeycomb, with the dataset in a header rather than in the code.",
    "code": r"""exporters:
  otlp:
    endpoint: "api.honeycomb.io:443"
    headers:
      x-honeycomb-team: "${HONEYCOMB_API_KEY}"
      x-honeycomb-dataset: "prod-app\"""",
    "lang": "bash"},
   {"step": "A span attribute convention, written down, so a question about a customer can be asked of every service.",
    "code": r"""# required: service.name, http.route, customer.id, customer.tier, build.sha, region
# span names: the route pattern, never the URL
# forbidden: full URLs, request bodies, anything with a token in it""",
    "lang": "bash"},
   {"step": "Sampling is a policy, not a default: keep errors and slow traces, sample the ordinary traffic.",
    "code": r"""Rules:
  - Name: keep_errors
    SampleRate: 1
    Conditions: {field: error, operator: "=", value: true}
  - Name: keep_slow
    SampleRate: 1
    Conditions: {field: duration_ms, operator: ">", value: 2000}
  - Name: default
    SampleRate: 10""",
    "lang": "bash"},
   {"step": "Two SLOs per service, on the user facing routes, with a fast and a slow burn alert.",
    "code": r"""# good = status < 500 and duration_ms < 500
# target 99.5 percent over 30 days
# fast burn 14.4x over 1h pages, slow burn 6x over 6h opens a ticket""",
    "lang": "bash"},
   {"step": "A weekly review of what the data answered: which fields were used, which queries were run, what is missing.",
    "code": r"""# the question to ask each week: what did we try to answer and could not?
# the answer is almost always a field to add to the convention, not a new tool""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "An incident took three hours because the one field that would have explained it was not on the span",
    "why": "The service had been instrumented with the fields the old dashboard needed. When the problem turned out to be a specific upstream region, the region was on the load balancer's events and not on the application's spans, so nobody could group by it without a deploy.",
    "fix": "Region added to the required attribute list for every service, and a review question after each incident: what field would have made this ten minutes instead of three hours."},
   {"what": "Ingest tripled after a release and nobody could say which service",
    "why": "A team added span events for every retry and every cache miss, so the number of events per request went from one to six on the busiest path. The bill was the first signal because nobody was watching event counts by service.",
    "fix": "A weekly chart of event volume by service, a review step for anything that adds span events rather than attributes, and a tail sampler rule that keeps errors at full rate while sampling the retry noise."},
   {"what": "The SLO page showed 100 percent while users were complaining",
    "why": "The SLO was defined on the internal charge endpoint with a generous duration threshold, so a slow checkout that never reached the charge call counted as good. The user experience was failing and the objective was satisfied.",
    "fix": "SLOs moved to the user facing route with the threshold the product owner agreed, and the definition written in the same sentence as the target so it can be argued about in a review rather than discovered in an incident."},
  ],
  "question": "Which of those three would a written attribute convention have prevented, and which needs a change to how the team reviews incidents?",
 },
 {"title": "A platform team that runs telemetry for twelve product teams",
  "context": "Four platform engineers own the collector fleet for a marketplace with twelve product teams, sixty services and three environments. Each team gets its own API key and its own environment so the bill can be split, and every trace passes through Refinery for tail sampling before it leaves the cluster. Their work is mostly the shared contract: what a span carries, what a team is allowed to sample away, and who pays for the volume.",
  "flow": [
   {"step": "Refinery in front of every collector, with a sampler chain that keeps the traces worth keeping and samples the rest by trace id.",
    "code": r"""Sampler: rules_based
  RulesVersion: 2
  Rules:
    - Name: keep_errors
      SampleRate: 1
      Conditions: [{Fields: {error: true}}]
    - Name: keep_slow
      SampleRate: 1
      Conditions: [{Fields: {duration_ms: {gt: 2000}}}]
    - Name: by_trace
      Sampler: {Type: dynamic, SampleRate: 10, KeyFields: [trace.trace_id]}""",
    "lang": "yaml"},
   {"step": "The environment and the team come from the key at the collector, so no application decides which bucket its data lands in.",
    "code": r"""processors:
  attributes/team:
    actions:
      - {key: deployment.environment, value: "${TEAM_ENV}", action: upsert}
      - {key: team.name, value: "${TEAM_NAME}", action: upsert}""",
    "lang": "yaml"},
   {"step": "A volume budget per team, written in the same file as the attribute convention, reviewed monthly against what was actually sent.",
    "code": r"""team: checkout
budget_gb_per_day: 40
required: [service.name, http.route, team.name, deployment.environment, build.sha]
forbidden: [request.body, user.email, authorization]""",
    "lang": "bash"},
   {"step": "The tail sampling policy is written down as a decision, so a team asking for full fidelity has something to argue with.",
    "code": r"""kept at full rate: any trace with an error, any trace over 2s, any trace with a sampled-by attribute
sampled 1 in 10: everything else
revisit: after each incident, ask whether the sampler would have kept the trace that explained it""",
    "lang": "bash"},
   {"step": "A weekly review of the queries that came back empty, since an empty answer is a missing field far more often than a missing event.",
    "code": r"""# for each empty result: was the field absent, misspelled, or never on that service?
# the fix is a line in the required list, or a rename with a dual write period""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "A one hour error spike left almost no trace of itself in the data",
    "why": "The application sampled at 1 in 10 before the span ever reached the collector. Errors were dropped at the source, so no sampler downstream could recover them, and the incident review had counts from the error tracker and no traces to read.",
    "fix": "Application sampling removed for the paths that can fail, with the keep errors decision moved to Refinery where the whole trace is visible. The rule is now that anything a sampler can drop must be decided where the error flag exists."},
   {"what": "A waterfall for a slow request showed two spans and no obvious gap",
    "why": "One service had its environment set in code and the rest took it from the collector, so half the spans landed in a different environment. The trace id was the same and the join found only what shared the environment.",
    "fix": "The environment is set once, in the collector, from the team key, and the application sends no environment header at all. A CI check fails a service that sets the attribute itself."},
   {"what": "Every saved query for one team returned nothing after a release",
    "why": "The team renamed customer.id to cust_id in their instrumentation. Queries name fields, so the saved queries returned empty results rather than an error, and the team spent a morning believing the data had stopped arriving.",
    "fix": "Field names in the required list are versioned, a rename needs a dual write period of one release, and a nightly job runs each team's saved queries and alerts when one returns nothing."},
  ],
  "question": "Which of those three would a versioned attribute contract have prevented, and which one needs the sampling decision moved rather than the field fixed?",
 },
]

PROJECTS = [
 {"title": "A question you could not answer yesterday",
  "brief": "Instrument a small service with wide events, then answer a question about one specific customer, build or flag without changing the code between the question and the answer.",
  "time": "An evening",
  "stack": "OpenTelemetry SDK or the Honeycomb API directly, Honeycomb free tier",
  "steps": [
   {"text": "Send events with more fields than you think you need, and keep the names consistent.",
    "code": r"""{"service.name":"checkout","http.route":"/orders/:id/charge","duration_ms":1842.7,
     "customer.id":"c-8891","customer.tier":"enterprise","build.sha":"4f2c1ab",
     "feature.checkout_v2":true,"region":"ap-south-1","retry.count":2}"""},
   {"text": "Answer the customer question with a group by, then answer a build question with a different group by, without touching the code.",
    "code": r"""# VISUALIZE P99(duration_ms) WHERE customer.id = c-8891 GROUP BY http.route
# VISUALIZE P99(duration_ms) GROUP BY build.sha
# the second question did not exist when the event was designed"""},
   {"text": "Break a trace across two services and confirm the waterfall joins them.",
    "code": r"""# propagate traceparent through the call, then: GROUP BY trace.span_id, trace.parent_id
# WHERE trace.trace_id = <id>"""},
   {"text": "Run BubbleUp on a slow population and write down what it found.",
    "code": r"""# select duration_ms > 2000, BubbleUp, note the top three fields by difference"""},
   {"text": "Write the attribute convention you wish you had started with, from what you actually used.",
    "code": r"""# required: service.name, http.route, customer.id, build.sha, region
# forbidden: full URLs, request bodies, anything with a token"""}],
  "done": ["Two different questions answered from the same events, with no code change between them.",
           "A trace that joins two services, shown as one waterfall.",
           "A BubbleUp result recorded with the field it surfaced and whether it held up.",
           "An attribute convention written from the fields you actually used."],
  "learn": "That the value of a wide event is the question you did not anticipate, and that consistency of field names is what makes it answerable across services."},
 {"title": "An SLO with a burn rate alert you would actually keep",
  "brief": "Define an SLO for one user facing route, agree the definition and target in one sentence, and add a fast and a slow burn alert. Then break the service and watch which one fires.",
  "time": "A weekend",
  "stack": "Honeycomb SLOs and triggers, a service you can break on purpose",
  "steps": [
   {"text": "Write the definition and the target as one sentence, and check that it is about the user.",
    "code": r"""# "99.5 percent of POST /orders/:id/charge requests in 30 days
#  return under 500ms without a 5xx\""""},
   {"text": "Build the underlying query and confirm it returns the proportion, not a count.",
    "code": r"""# good = status < 500 and duration_ms < 500
# proportion = good / total, computed over the SLO window"""},
   {"text": "Add the two burn alerts with their multipliers written down.",
    "code": r"""# fast burn: 14.4x over 1 hour  -> page
# slow burn: 6x over 6 hours    -> ticket"""},
   {"text": "Break the service for ten minutes and watch the fast burn fire, then recover and watch it clear.",
    "code": r"""# 10 minutes of 20 percent errors at 900 req/s: fast burn fires within the hour window
# recovery: the alert clears, and the slow burn never fires"""},
   {"text": "Write down what each alert means and who does what, in the same place as the SLO.",
    "code": r"""# page: error budget is going fast, someone looks now
# ticket: we are drifting, plan the fix this week"""}],
  "done": ["A definition and a target in one sentence that a product owner could agree to.",
           "A query that returns a proportion and survives sampling.",
           "Two burn alerts with multipliers and an action for each.",
           "A test that shows the fast burn firing and clearing on a real fault."],
  "learn": "That an SLO is a written agreement rather than a query, and that burn rate is what turns it into an alert a team keeps."},
 {"title": "Sampling that keeps the interesting traces",
  "brief": "Put a tail sampler in front of Honeycomb, keep every error and every slow trace, sample the ordinary traffic, and prove that a slow request is still there an hour later.",
  "time": "A weekend",
  "stack": "Refinery in Docker or Kubernetes, an instrumented service, Honeycomb",
  "steps": [
   {"text": "Send everything first, and record the volume and the cost, so the change has a baseline.",
    "code": r"""# events per hour by service, and the ingest number from the plan page"""},
   {"text": "Add a tail sampler with three rules: errors, slow, and a default sample rate.",
    "code": r"""Rules:
  - {Name: keep_errors, SampleRate: 1, Conditions: {field: error, operator: "=", value: true}}
  - {Name: keep_slow, SampleRate: 1, Conditions: {field: duration_ms, operator: ">", value: 2000}}
  - {Name: default, SampleRate: 10}"""},
   {"text": "Generate a slow request and an error, and confirm both survive while ordinary traffic is sampled.",
    "code": r"""# errors: count unchanged, because the rule keeps all of them
# ordinary: count drops by about 10x
# slow: the trace is still there when queried an hour later"""},
   {"text": "Add dynamic sampling keyed on a field, so the largest customers keep more of their traffic.",
    "code": r"""Sampler:
  DynamicSampler: {SampleRate: 10, FieldList: ["customer.tier"], ClearFrequency: 30s}"""},
   {"text": "Write the sample rate next to the numbers, so no count is quoted without it.",
    "code": r"""# on the dashboard: "counts sampled at 1 in 10; errors kept at 1 in 1\""""}],
  "done": ["A tail sampler with error and slow trace rules, verified by generating both.",
           "Volume down by roughly the sample rate while errors stay complete.",
           "Dynamic sampling keyed on a field that matters to the business.",
           "The sample rate written next to any number the team quotes."],
  "learn": "That sampling is a design decision about which traces are worth keeping, and that a count without its rate is a wrong number."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "A wide event, not a metric: the data model": {
  "svg": chain([
   {"t": "Service", "s": "emits one event per unit of work with every field attached", "f": "fails here: a field named after its source rather than its meaning is one nobody finds"},
   {"t": "SDK or collector", "s": "samples, batches and exports over OTLP", "f": "fails here: a head sampler drops the errors it cannot know about yet"},
   {"t": "Ingest", "s": "authenticates the team key and writes the event into a dataset", "f": "fails here: the wrong dataset header sends the data somewhere nobody queries"},
   {"t": "Column store", "s": "keeps each field as a column, queryable without a rollup", "f": "fails here: a nested blob is stored but awkward to group by"},
   {"t": "Query builder", "s": "visualize, where, group by, over a time range", "f": "fails here: a group by on a high cardinality name returns noise instead of an endpoint"},
   {"t": "Chart, SLO or alert", "s": "the same query with a different consumer", "f": "fails here: a sampled count quoted as a real count"},
  ]),
  "caption": "One event from a service to a chart, and the six places the answer gets lost.",
  "steps": steps(
   ("Service", "creates one wide event per request or span, with the fields an investigation would need", "a structured event with dozens of scalar fields", "a field named for where it came from rather than what it means is a field nobody thinks to group by during an incident"),
   ("SDK or collector", "samples, batches and exports the events over OTLP to Honeycomb", "batches of events with the team and dataset headers", "a head sampler at the SDK drops errors and slow requests at the same rate as ordinary traffic, because it decides before the outcome is known"),
   ("Ingest", "authenticates the team key and routes the event to a dataset", "accepted events in one dataset", "a dataset header pointing at the wrong name means the data is stored and never queried, which looks identical to data that never arrived"),
   ("Column store", "stores every field as a column so a query can aggregate on any of them", "queryable columns, and a bill measured in events", "a JSON blob in one field is stored but cannot be grouped by, so the model's advantage is lost without a schema change"),
   ("Query builder", "applies a calculation, filters, group by fields and a time range", "a chart, a heatmap, or a table of groups", "grouping by a span name with an id in it returns thousands of groups, and the slow endpoint never aggregates into a single row"),
   ("Chart, SLO or alert", "consumes the same query in three different ways", "a rendered chart, an objective, or a trigger", "a count from sampled data quoted without its rate is wrong by the sample rate, and it is the number that ends up in the incident review"),
  ),
 },
 "Sampling and the ingest budget": {
  "svg": chain([
   {"t": "Service SDK", "s": "creates spans and applies a head sample rate", "f": "fails here: a head sample rate that is too aggressive drops the errors before they exist"},
   {"t": "Queue or collector", "s": "buffers the traffic and forwards it to the sampler", "f": "fails here: backpressure drops events silently when the sampler is slow"},
   {"t": "Tail sampler", "s": "sees whole traces and decides per trace, not per event", "f": "fails here: rules ordered wrong mean the default rule keeps the wrong traces"},
   {"t": "Dynamic sampler", "s": "keys the decision on a field, so important traffic keeps more", "f": "fails here: a field with too many values makes the sampler's decision table useless"},
   {"t": "Honeycomb ingest", "s": "stores what survives, at the rate the sampler decided", "f": "fails here: the stored data no longer counts requests, only sampled ones"},
   {"t": "The chart", "s": "shows a count or a proportion", "f": "fails here: a proportion survives sampling and a raw count does not"},
  ]),
  "caption": "Where a trace is sampled, and what each decision costs you later.",
  "steps": steps(
   ("Service SDK", "creates spans and can drop a fixed proportion before anything leaves the process", "a fraction of the traffic, decided blind", "a ten percent head sample discards ninety percent of the errors too, which is the one population you always want"),
   ("Queue or collector", "buffers events between the service and the sampler", "a steady stream into the sampler", "when the sampler cannot keep up the buffer fills and events are dropped without a rule, so the loss is not a rate you chose"),
   ("Tail sampler", "waits for the whole trace and applies rules to it", "kept or dropped traces, with a reason", "rules are evaluated in order, so a default rule placed first keeps a random sample of everything and the error rule never sees the interesting traces"),
   ("Dynamic sampler", "keys the keep decision on a field value, so one population can be kept more heavily", "a per key rate that adapts over time", "a key field with hundreds of thousands of values makes the sampler's per key bookkeeping meaningless, and the effective rate becomes unpredictable"),
   ("Honeycomb ingest", "stores exactly what survived, and bills for it", "a dataset that is a sample, not a census", "every count in the dataset is a count of sampled events, so the number on the chart is not the number of requests unless the rate is known"),
   ("The chart", "renders a count or a proportion over a window", "a number somebody will quote", "proportions and percentiles survive sampling; absolute counts do not, so an SLO should be a proportion and a quoted count needs its rate"),
  ),
 },
}}

VIDEOS = {
 "A wide event, not a metric: the data model": {
  "id": "Rw9mzUDTc3w", "title": "The Unreasonable Effectiveness of a Single Wide Event",
  "channel": "Honeycomb", "length": "29:07", "views": "701",
  "why": "Twenty nine minutes on why one wide event answers questions a metric cannot, which is the whole thesis of the tool. Very small at 701 views, and it is the clearest statement of the data model from the people who built it.",
 },
 "High cardinality is the feature, not the problem": {
  "id": "819qvyIJZGQ", "title": "Structured Events Are The Basis of Observability",
  "channel": "Honeycomb", "length": "56:43", "views": "622",
  "why": "An hour that argues the case for structured events over metrics, with cardinality as the payoff rather than the cost. Small channel at 622 views, and it is the long form version of the idea.",
 },
 "The query builder: visualize, where, group by": {
  "id": "ysAbfAwqMm4", "title": "Honeycomb Product Demo",
  "channel": "Honeycomb", "length": "5:46", "views": "7,416",
  "why": "Six minutes in the product building queries with the group by and the time range, which is the fastest way to see that every screen is one query shape. The most viewed video here at 7.4K, and it is a demo rather than a tutorial.",
 },
 "Traces and the waterfall, from symptom to span": {
  "id": "6L3LEhTJvO8", "title": "Distributed Tracing in Honeycomb",
  "channel": "Honeycomb", "length": "4:40", "views": "1,614",
  "why": "It shows a trace as a waterfall with the parent child chain, which is the mental model that makes a slow request readable. Small at 1.6K views, and it is five years old without the concept having changed.",
 },
 "BubbleUp: from a symptom to the field that explains it": {
  "id": "Bj5hJuc-xqM", "title": "Heatmaps + BubbleUp: How They Work",
  "channel": "Honeycomb", "length": "2:41", "views": "1,421",
  "why": "Two and a half minutes on the one feature that searches for a field you did not think of, with the heatmap that shows the population it runs on. Small channel at 1.4K views, and it is the only video dedicated to BubbleUp.",
 },
 "SLOs, error budgets and burn rate alerts": {
  "id": "Yy3xruHn2G0", "title": "SLOs, Error Budgets & Burn Rate Alerts Explained | Observability from Scratch, Lesson 6",
  "channel": "Phani Thaticharla", "length": "9:56", "views": "305",
  "why": "Ten minutes on SLIs, targets, budgets and burn rate multipliers with the arithmetic worked through, which is the part people get wrong. Not Honeycomb specific and a very small channel at 305 views, so pair it with the SLO docs for how the tool stores it.",
 },
 "Sampling and the ingest budget": {
  "id": "EuajdkPV-Yo", "title": "Successful Sampling With Refinery",
  "channel": "Honeycomb", "length": "34:16", "views": "863",
  "why": "Thirty four minutes on tail sampling with the rules and the trade offs, which is the only way wide events stay affordable at volume. Small at 863 views, and it is the vendor explaining its own sampler in detail.",
 },
 "Instrumentation: OpenTelemetry and what a good span carries": {
  "id": "8QBIH9GwQSY", "title": "OpenTelemetry + AI: The Ultimate Workflow (Honeycomb Canvas Demo)",
  "channel": "AI with Lena Hall", "length": "12:11", "views": "97,738",
  "why": "Twelve minutes instrumenting with OpenTelemetry and reading the result in Honeycomb, which is the setup path this page describes. The biggest video here at 97.7K, and the AI framing is mostly the wrapper around a real instrumentation walkthrough.",
 },
}

PAGE["worked"].extend([
 {"title": "The SLO that says 100 percent while users complain",
  "problem": "The checkout SLO has been at 100 percent for a month. Support has a queue of slow checkout complaints. Nobody can explain the gap, and the SLO is close to being deleted as useless.",
  "steps": [
   {"text": "Read the definition before the number, because an SLO is only as good as its definition of good.",
    "code": r"""# good = service.name = checkout AND name = POST /internal/charge
#        AND http.status_code < 500 AND duration_ms < 800""",
    "lang": "bash"},
   {"text": "Check whether the user's request passes through that span at all.",
    "code": r"""# VISUALIZE P99(duration_ms) WHERE http.route = /checkout GROUP BY name
# POST /checkout          1840.2     <- the user's request
# POST /internal/charge    240.1     <- the span the SLO measures""",
    "lang": "bash"},
   {"text": "Measure what the user actually experienced, which is the request, not the internal call.",
    "code": r"""# good = http.route = /checkout AND status < 500 AND duration_ms < 500
# the same month: 97.1 percent, not 100""",
    "lang": "bash"},
   {"text": "Rewrite the SLO on the user facing route, and write the definition next to the target so it can be argued about.",
    "code": r"""# "99.5 percent of POST /checkout requests in 30 days
#  return in under 500ms without a 5xx\""""},
   {"text": "Add the burn alerts and check they fire on the traffic that was previously invisible.",
    "code": r"""# fast burn 14.4x over 1h: fired twice in the first week, both real
# slow burn 6x over 6h: opened once, for a slow drift in the payment client""",
    "lang": "bash"}],
  "final": "An SLO that measured an internal call while users waited on the route above it, rewritten on the user facing route with the definition written down."},
 {"title": "Ingest tripled in one release and nobody knew which service",
  "problem": "The monthly ingest number jumps by a factor of three after a normal release train. Traffic is flat. The bill is the first signal, and by then a month of data has been paid for.",
  "steps": [
   {"text": "Find the service, not the cause, first: event volume by service over the last 30 days.",
    "code": r"""# VISUALIZE COUNT GROUP BY service.name, over 30 days, daily
# checkout: 12M/day -> 38M/day on the 12th, every other service flat""",
    "lang": "bash"},
   {"text": "Find the span that grew, within that service.",
    "code": r"""# VISUALIZE COUNT WHERE service.name = checkout GROUP BY name
# GET /cart          2.1M -> 2.1M
# POST /orders       1.4M -> 1.4M
# span events: retry.attempt  0 -> 24M     <- events, not spans""",
    "lang": "bash"},
   {"text": "Confirm the cause in the release that landed on that day.",
    "code": r"""# the diff: span.addEvent("retry.attempt", {attempt}) inside the retry loop
# every retry produced an event, and the payment client retries on every timeout""",
    "lang": "bash"},
   {"text": "Fix it at the source, and add the tail sampler rule that would have contained it.",
    "code": r"""// one attribute on the span instead of an event per attempt
span.setAttribute("retry.count", attempts);
// and a sampler rule so retry noise cannot dominate again
# - Name: sample_retries  SampleRate: 20  Conditions: {field: retry.count, operator: ">", value: 0}""",
    "lang": "js"},
   {"text": "Put the guard in place: a weekly volume chart by service with a threshold, so the next one is days not a month.",
    "code": r"""# alert: any service whose daily event count is 1.5x its 7 day median
# and a review step for anything that adds span events rather than attributes""",
    "lang": "bash"}],
  "final": "A cost incident traced to span events on a retry loop, fixed with an attribute and a sampler rule, and a weekly volume check so the next one is caught in days."},
])
