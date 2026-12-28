# -*- coding: utf-8 -*-
"""Deep page: Datadog."""

from diagrams import chain, steps

PAGE = {
 "title": "Datadog",
 "standfirst": "Datadog is an agent on your hosts, a set of products on top of the data it collects, and a bill that grows with the number of things you decide to send. Most of the engineering judgement is about that third part: what is worth paying to keep, and what is noise you will be charged for forever.",
 "what": {
  "plain": "The Datadog agent runs on a host or as a DaemonSet, collects system metrics, and forwards logs and traces from the applications it is configured for. Everything lands in a hosted platform where metrics, logs, traces and real user data share a tagging scheme, so a service tag scopes a dashboard, a monitor and a trace search the same way. Monitors evaluate queries and route notifications. Dashboards are saved queries. The products are separate SKUs, which is why the design question is not only what to collect but what to keep at full resolution.",
  "picture": "An incident starts on one endpoint. The on call engineer filters by service and version, sees the error rate rise on a dashboard, opens a trace from the slowest span, reads the log line attached to that span, and finds a null value from an upstream call. No SSH, no grep across hosts, no guessing which of forty servers it happened on. That path works because someone put the same tags on metrics, logs and traces, which is the single most valuable decision in a Datadog setup and the one most often left to default.",
  "aside": "The mental model: Datadog is a tagging system with products on top. Tags are how you find things, how you scope alerts, and how the bill is calculated. Get the tag schema right and everything else is configuration. Get it wrong and you have expensive data you cannot slice.",
 },
 "why": {
  "problem": "A team running a hosted platform has hosts, containers, a managed database, a CDN, and a browser client, and the numbers about all of them live in different places with different retention and different query languages. Answering one question used to mean correlating by hand. Datadog's proposition is one agent, one tag scheme, and one place to ask, with the correlation between a metric, a log line and a trace built in. It is bought rather than built because that correlation is a lot of work and nobody wants to own it.",
  "before": "Before hosted observability, the same job was a metrics server someone maintained, a log cluster someone else maintained, and a trace system nobody had got round to. Each was individually reasonable and collectively unusable during an incident, because the identifiers did not match and the time ranges did not line up. The hosted version removes the maintenance and charges for the data, which moves the engineering problem from operating the systems to deciding what is worth sending.",
  "aside": "In an interview, the questions are about cost and about tag design. Anyone can install the agent. The person who can explain why a request id tag is expensive, or how they cut a bill by forty percent without losing signal, has actually run it.",
 },
 "concepts": [
  {"name": "What Datadog is: an agent, a platform, and a bill",
   "body": "The agent is the part that runs in your infrastructure: it collects system metrics every fifteen seconds, can tail logs, and can receive traces and custom metrics from your application. The platform is the part that stores, indexes and correlates what the agent sends, and it is sold as separate products with separate meters: infrastructure hosts, custom metrics, log ingestion, log indexing, trace spans, real user sessions. That structure explains the behaviour that surprises people. Turning on a feature in the agent is free; sending more data is not. And the number that moves the invoice is usually not volume in gigabytes, it is cardinality: how many distinct combinations of tags you created.",
   "code": r'''# datadog.yaml: the agent's own configuration
api_key: ${DD_API_KEY}
site: datadoghq.com
logs_enabled: true
apm_config:
  enabled: true
  env: production

# and the part that decides the bill: what gets sent, and with how many tags
# every distinct tag combination on a custom metric is a billed custom metric''',
   "lang": "yaml"},
  {"name": "The agent and host metrics: what you get before writing code",
   "body": "Installing the agent gives you the host metrics for free in engineering terms: CPU, memory, disk, network, load, plus process and container metrics if the checks are enabled. That covers the saturation questions and almost none of the business questions. The agent's integration list is the next layer: Postgres, Redis, Kafka, nginx and hundreds more, each with a check that reads the thing's own statistics and reports them with consistent names. The decision is which integrations to enable per host, because an enabled integration with a bad tag set is how a bill doubles without a change in traffic.",
   "code": r'''# an integration check, with the tags that make the data findable later
init_config:

instances:
  - host: localhost
    port: 5432
    username: datadog
    tags:
      - env:production
      - service:checkout-db
      - team:payments

# the tags above are the difference between a metric you can scope
# and a metric you can only look at in aggregate''',
   "lang": "yaml"},
  {"name": "Monitors and alerts: the configuration is the product",
   "body": "A monitor is a query, an evaluation window, a threshold and a notification target, and the useful ones are the ones written as code and reviewed. A metric monitor evaluates a query over a window; a log monitor counts or measures matching logs; an APM monitor watches error rates or latency for a service. The design rules are the same as any alerting system and matter more here because monitors are cheap to create and therefore accumulate: alert on the symptom a user experiences, use a window long enough to survive a blip, set the notification to include the runbook and the query, and delete a monitor that has never been acted on. A hundred monitors nobody trusts is a worse outcome than ten that page.",
   "code": r'''resource "datadog_monitor" "checkout_errors" {
  name    = "Checkout error ratio high"
  type    = "metric alert"
  query   = "sum(last_10m):sum:trace.http.request.errors{service:checkout,env:production}.as_count() / sum:trace.http.request.hits{service:checkout,env:production}.as_count() > 0.02"
  message = <<EOT
Error ratio above 2% for 10 minutes.
Runbook: https://wiki.example.com/runbooks/checkout
@slack-payments-oncall
EOT
  tags    = ["service:checkout", "team:payments"]
}''',
   "lang": "hcl"},
  {"name": "APM: traces, spans, and sampling decisions",
   "body": "APM instruments a request as a trace: a tree of spans, one per operation, with timing and metadata. The value is that a slow request becomes a picture of where the time went rather than a number, and the cost is that traces are the largest data volume in most accounts, so every APM setup makes a sampling decision. Head based sampling decides at the start of a trace and keeps a fixed percentage, which is cheap and can miss the rare slow request. Retention filters and ingestion controls decide what is kept after that. The practical configuration is a modest head sample for the general picture plus keeping all errors and all slow traces, which is what the platform's controls exist for.",
   "code": r'''# a span, with the tags that make a trace findable
from ddtrace import tracer

with tracer.trace("checkout.charge", service="checkout", resource="POST /charge") as span:
    span.set_tag("customer.tier", tier)        # bounded values only
    span.set_tag("payment.method", method)
    result = charge(card)

# the sampling decision, made in the agent config
# apm_config:
#   env: production
#   # and in the app: DD_TRACE_SAMPLE_RATE=0.1
#   # plus retention filters that keep all errors and all slow traces''',
   "lang": "python"},
  {"name": "Logs: collection, parsing and the cost of everything",
   "body": "The agent can tail files and containers and forward the lines, and the platform parses them into attributes so they can be searched and used in monitors. The bill has two meters that surprise people: ingestion, which is what arrives, and indexing, which is what is searchable at full fidelity. Everything ingested is billed, so the first decision is what not to send, and the second is what to index versus what to keep in a cheaper archive for compliance. Structured logs help more than any parser: a JSON line with a service, a level and a trace id is searchable immediately, while a free text line needs a parsing rule that will be wrong for the first three formats. And a log line containing a request body containing a card number is a compliance incident, which is why the exclusion filters are a security control and not a cost control.",
   "code": r'''# a structured log line, which needs no parsing rule
{"ts":"2026-12-20T09:12:04Z","level":"error","service":"checkout",
 "trace_id":"4bf92f3577b34da6","msg":"charge declined","code":"insufficient_funds"}

# the agent's log collection, with a tag that makes it scopeable
logs:
  - type: file
    path: /var/log/checkout/*.log
    service: checkout
    source: python
    tags: [env:production, team:payments]

# and the exclusion that keeps a bill and a compliance officer calm
# (configured in the platform, not the agent)
# exclude: @http.url_details.path:/health   and   *card_number*''',
   "lang": "yaml"},
  {"name": "Dashboards and the metric namespace: tags instead of labels",
   "body": "Datadog has no label per series in the Prometheus sense; it has tags, and a metric is queried by aggregating across tags. That changes the design conversation. A metric with a bounded tag set is cheap and flexible, and a tag whose values are unbounded is both expensive and slow, exactly as with labels, except that the bill arrives as a line item called custom metrics. The tag schema is the thing to get right early: env, service, version, team, region, and nothing that identifies a user or a request. Dashboards then become saved queries over that schema, which is why a dashboard built on a good tag set survives a rewrite of the underlying metrics and one built on metric names does not.",
   "code": r'''# a dashboard query: aggregate, then filter by tags
avg:system.cpu.user{env:production,service:checkout} by {host}
sum:checkout.orders{env:production} by {channel}.as_count()

# the tag schema, decided once and written down
# env, service, version, team, region   <- bounded, useful, cheap
# user_id, request_id, card_last4       <- never on a metric

# and the check on what you created
# Metrics summary, grouped by metric name: distinct tag combinations per metric''',
   "lang": "yaml"},
  {"name": "RUM, synthetics and the rest of the platform",
   "body": "The platform keeps expanding, and the parts that matter are the ones that close a loop metrics cannot. Real user monitoring reports what the browser actually experienced: load time, errors, and the API calls behind a slow page, tagged so a frontend problem can be traced to the service that caused it. Synthetic tests run a scripted journey from locations you choose, which catches the case where every service is healthy and the login page is broken. Both are billed separately and both produce data with a different cardinality profile, so they are enabled deliberately. The rest of the catalogue, from cloud security to cost management, follows the same pattern: useful if you have the problem, expensive if you turn it on to see what it does.",
   "code": r'''# a synthetic test as code: a browser journey, from three locations
resource "datadog_synthetics_test" "checkout_journey" {
  name      = "checkout journey"
  type      = "browser"
  locations = ["aws:ap-south-1", "aws:eu-west-1", "aws:us-east-1"]
  status    = "live"
  message   = "Checkout journey failed from multiple locations. @slack-payments-oncall"
  browser_step {
    name = "add to cart and pay"
    type = "assertElementContent"
    params { element = "body"; value = "Order confirmed" }
  }
}''',
   "lang": "hcl"},
  {"name": "Cost control: custom metrics, cardinality and the invoice",
   "body": "Three meters dominate most bills, and each has a different fix. Custom metrics are billed by the number of distinct metric and tag combinations, so the fix is fewer tags and fewer metrics, not less traffic. Logs are billed on ingestion and on indexing, so the fix is exclusion filters and a cheaper archive tier. APM is billed on indexed spans, so the fix is sampling and retention filters. None of those fixes loses signal if they are done with a question in mind: you keep every error and every slow trace, and drop the successful request that tells you nothing. The process that works is monthly: look at the top metrics by cardinality, the top log sources by volume, and delete what nobody queried.",
   "code": r'''# the three queries that find the bill
# 1. custom metrics by cardinality: the metric with 40k tag combinations
#    Metrics summary, sort by distinct combinations
# 2. log volume by service: the service logging every request body
#    Logs, group by service, sum of bytes
# 3. indexed spans by service and resource
#    APM, retention filters, spans indexed per service

# the fix, in order of impact
# drop a high cardinality tag      -> often 30-50 percent of custom metrics
# exclude health check logs        -> often the largest single log source
# sample successful traces at 10%  -> keeps the picture, drops the volume''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The bill that doubled with no change in traffic",
   "problem": "A company's Datadog bill goes from 9,000 to 17,500 dollars a month. Traffic is flat, hosts are flat, and nobody has enabled a new product. Finance asks for an explanation by Friday.",
   "steps": [
    {"text": "Break the invoice down by meter, because the total tells you nothing actionable.",
     "code": r'''# invoice lines: infra hosts flat, log ingestion +8%, custom metrics +340%
# so the growth is cardinality, not volume''',
     "lang": "bash"},
    {"text": "Find the metrics with the most distinct tag combinations.",
     "code": r'''# Metrics summary, sorted by distinct tag combinations
# checkout.request.duration   41,000 combinations   (was 40)
# orders.placed                9,200 combinations''',
     "lang": "bash"},
    {"text": "Look at the tag set on the offender, where one new tag is almost always the cause.",
     "code": r'''# the tag set includes: customer_id, session_id, cart_id
# a deploy added customer_id to the metric three weeks ago
# 12,000 customers x 3 channels x 4 regions = 144,000 combinations''',
     "lang": "bash"},
    {"text": "Remove the identifier from the metric, and put the per customer question where it belongs.",
     "code": r'''# the metric keeps bounded tags only
statsd.histogram("checkout.request.duration", ms,
                 tags=["env:production", "service:checkout", "channel:web"])

# the per customer question is a log or a trace attribute, not a metric tag
# a metric answers "how are requests doing", not "how is customer 88213 doing"''',
     "lang": "python"},
    {"text": "Put a cardinality check in the monthly routine, so the next one is caught by a report rather than an invoice.",
     "code": r'''# monthly: top 10 metrics by distinct tag combinations
# alert when a metric crosses 5,000 combinations without a change request''',
     "lang": "bash"}],
   "final": "The growth traced to one identifier tag on a custom metric, removed, and a monthly cardinality review that makes the next one visible before finance sees it."},
  {"title": "The monitor that paged forty times for one incident",
   "problem": "A database has a slow hour. The on call engineer receives forty pages in ten minutes, one per service that depends on it, and spends the first twenty minutes dismissing notifications instead of investigating.",
   "steps": [
    {"text": "Count what fired and group by service, which shows one cause with many symptoms.",
     "code": r'''# 40 alerts in 10 minutes: 38 were latency monitors on services
# 2 were the database's own monitors''',
     "lang": "bash"},
    {"text": "Group the notification by the thing that is broken rather than by the service that noticed.",
     "code": r'''# monitor message with grouping, so one alert covers the affected services
{{#is_alert}}
Latency above threshold for {{service.name}} in {{env.name}}.
Impacted: {{group.name}}
{{/is_alert}}''',
     "lang": "bash"},
    {"text": "Add a composite monitor, so a service alert that coincides with a dependency alert does not page separately.",
     "code": r'''resource "datadog_monitor" "checkout_latency_own" {
  name  = "Checkout latency high (not explained by the database)"
  type  = "composite"
  query = "a && !b"
  # a: checkout latency high   b: database latency high
}''',
     "lang": "hcl"},
    {"text": "Route by severity, so a page reaches a person and an informational alert reaches a channel.",
     "code": r'''# @pagerduty for severity:page monitors
# @slack-... for anything that can wait for the morning
# and a maintenance window for the dependency while it is being fixed''',
     "lang": "bash"},
    {"text": "Check the next incident, because the number that matters is pages per incident, not monitors configured.",
     "code": r'''# before: 40 pages for one database incident
# after: 1 page, 4 informational notifications in the channel''',
     "lang": "bash"}],
   "final": "A dependency alert distinguished from its symptoms by a composite monitor, notification grouping, and routing that separates a page from a channel message."},
  {"title": "The slow request that was never traced",
   "problem": "A customer reports a checkout that took eleven seconds. The team searches APM for the request and cannot find it, because the trace was not sampled. The support ticket has a timestamp and nothing else.",
   "steps": [
    {"text": "Confirm the sampling rate, which explains why most traces are absent.",
     "code": r'''# DD_TRACE_SAMPLE_RATE=0.01
# at 1 percent, an eleven second request is almost certainly not in the sample''',
     "lang": "bash"},
    {"text": "Keep all errors and all slow traces with retention filters, which is what the controls exist for.",
     "code": r'''# retention filter: keep 100 percent of traces with
#   status:error            and     duration > 2000ms
# plus a 10 percent sample of the rest, for the general picture''',
     "lang": "bash"},
    {"text": "Make the request findable from the other signals, since the trace may still not exist for a past request.",
     "code": r'''# the log line for the same request carries the trace id
{"ts":"...","level":"warn","service":"checkout","trace_id":"4bf92f35","msg":"slow charge"}
# and the support ticket's timestamp narrows the log search to one minute''',
     "lang": "bash"},
    {"text": "Put the identifiers in the ticket workflow, so support can hand over something searchable.",
     "code": r'''# ticket template asks for: timestamp with timezone, customer id, endpoint
# support tooling links to the log search for that minute and service''',
     "lang": "bash"},
    {"text": "Measure the coverage after the change, which is the number that says whether the next report is diagnosable.",
     "code": r'''# traces kept: 100% of errors, 100% of >2s, 10% of the rest
# coverage of reported slow requests: 100% (they are all over 2s)''',
     "lang": "bash"}],
   "final": "A one percent head sample replaced with retention filters that keep every error and every slow trace, and a support template that hands over something searchable."},
  {"title": "The log line with a card number in it",
   "problem": "A security review finds full card numbers in application logs, which are being forwarded to a third party observability platform. The finding is serious, and the fix has to be retroactive as well as forward looking.",
   "steps": [
    {"text": "Find the source, which is usually one logger writing a request body.",
     "code": r'''# logs where a card-like pattern appears
service:checkout "card_number"     # 1.2M lines in 30 days''',
     "lang": "bash"},
    {"text": "Stop the ingestion first, because every minute adds more of the same data to a third party.",
     "code": r'''# agent side: exclude the field before it leaves the host
logs:
  - type: file
    path: /var/log/checkout/*.log
    processing_rules:
      - type: exclude_at_match
        name: card_numbers
        pattern: '"card_number":"[0-9]{12,19}"' ''',
     "lang": "yaml"},
    {"text": "Fix the logger, so the value never reaches a log file in the first place.",
     "code": r'''# redact at the source, with a test that asserts it
SAFE_FIELDS = {"card_last4", "amount", "currency"}
def safe(payload): return {k: v for k, v in payload.items() if k in SAFE_FIELDS}''',
     "lang": "python"},
    {"text": "Purge and confirm, because a forward looking fix does not remove what is already indexed.",
     "code": r'''# request deletion of the affected index range from the vendor
# then verify with the same search that returned 1.2M lines: 0 results''',
     "lang": "bash"},
    {"text": "Add the check that catches the next one, in the pipeline rather than in a review.",
     "code": r'''# a log monitor on a pattern for card-like numbers, alerting to security
# so a new logger shipping one is an alert within minutes''',
     "lang": "bash"}],
   "final": "Ingestion stopped at the agent, the logger redacted at the source, the indexed data purged and verified, and a pattern monitor that catches the next one in minutes."},
 ],
 "mistakes": [
  {"title": "Putting an identifier in a custom metric tag",
   "wrong": r'''statsd.increment("orders.placed", tags=["customer_id:" + cid])''',
   "right": r'''statsd.increment("orders.placed", tags=["env:prod", "channel:web"])''',
   "why": "Custom metrics are billed by distinct metric and tag combinations, so an identifier tag multiplies the cost by the number of values and grows forever. It is also useless as a metric: a query that groups by customer is a query about one customer, which belongs in a log or a trace. You find it as a custom metrics line on the invoice that grew without a traffic change. Keep metric tags bounded, and put identifiers where the storage is built for them."},
  {"title": "Creating monitors in the UI and never reviewing them",
   "wrong": r'''# a monitor created during an incident, with a threshold nobody remembers setting''',
   "right": r'''# monitors as code, reviewed, with a runbook in the message''',
   "why": "Monitors are cheap to create, so they accumulate: overlapping thresholds, duplicate coverage, and alerts nobody can explain. The one that fires at 03:00 has no runbook and no owner, and the team learns to ignore the channel. You find it as a firing count that dwarfs the number of incidents. Keep monitors in code with an owner, a runbook link and a message that says what to do, and delete the ones that have never been acted on."},
  {"title": "Sending every log line because storage is cheap",
   "wrong": r'''# the agent forwards every file it finds, including health checks and debug''',
   "right": r'''# exclusion filters for health checks and debug, and indexing only what is queried''',
   "why": "Log ingestion is billed per gigabyte and indexing is billed again, so the noisiest source is usually the largest line on the invoice: health check logs, debug lines in a hot loop, a request body logged in full. The data is also unusable, because searching it costs the same as storing it. You find it as a log volume chart dominated by one service. Exclude what nobody will query, structure what you keep, and index the fields you actually filter on."},
  {"title": "Turning on APM at full sampling and never touching retention",
   "wrong": r'''# 100 percent of spans kept, no retention filters''',
   "right": r'''# head sample at 10 percent, retention filters keeping all errors and slow traces''',
   "why": "Spans are the largest data volume in most accounts, and a hundred percent of them is a bill that grows with traffic for data almost nobody reads. But sampling everything at one percent loses exactly the traces people ask about, which are the errors and the slow ones. You find it as either a bill line or a support ticket you cannot answer. Sample the baseline low and keep the interesting traces at full fidelity."},
  {"title": "Configuring the platform by clicking",
   "wrong": r'''# dashboards, monitors and pipelines built in the UI, in one account''',
   "right": r'''# monitors and dashboards in terraform, pipelines in code, reviewed''',
   "why": "Anything configured by clicking exists in one account with no review and no way to recreate it, so a second environment is a copy that drifts and an accidental deletion is unrecoverable. The same argument as infrastructure as code, and the same failure: the configuration that pages someone at 03:00 has no history. You find it as a monitor nobody can explain and a rebuild that takes a week. Keep monitors and dashboards in terraform or the API, reviewed like code."},
 ],
 "interview": [
  {"q": "What does the Datadog agent do, and what does it not do?",
   "a": "It collects system metrics on an interval, runs integration checks against things like Postgres or Redis, and can tail logs and receive traces and custom metrics from the application. It does the collection and a first pass of processing, and it does not do the correlation: that happens in the platform, and it depends entirely on the tags the agent attaches. So the agent's configuration is where a setup is either findable or not, which is why the tags matter more than the list of enabled integrations."},
  {"q": "How would you design the tag schema?",
   "a": "Around the questions the dashboards and monitors will ask, with every value bounded. env, service, version, team and region cover most of it, and they are the dimensions a query groups by and a monitor scopes with. Nothing that identifies a user, a request or a session goes on a metric, because each distinct combination is billed and unbounded values grow forever. The test is whether a tag would ever appear in a group by. If it would not, it is probably a field for a log or a trace, not a tag on a metric."},
  {"q": "A bill has doubled and traffic is flat. How do you find the cause?",
   "a": "Break the invoice down by meter first, because the answer is in which meter moved. If it is custom metrics, the cause is cardinality: I look at the metrics with the most distinct tag combinations and find the tag that was added. If it is logs, it is ingestion and the cause is a noisy source, usually health checks or a request body. If it is APM, it is indexed spans and the cause is sampling that was never tuned. Then the fix is specific to the meter, and the follow up is a monthly review of the top metrics by cardinality and the top log sources by volume."},
  {"q": "How do you decide what to sample in APM?",
   "a": "Two decisions, not one. The head sample decides what is collected at all, and it should be low, because the volume is the cost. Then retention decides what is kept from that, and it should keep everything that a person will ask about: every error and every slow trace. With that split, a reported slow request is always available, and the successful request that took eighty milliseconds is not stored for a month. The mistake is treating sampling as one percentage, which either costs too much or loses the traces that matter."},
  {"q": "How do you write a monitor people do not mute?",
   "a": "As a symptom with a window long enough to survive a blip, a message that says what to do, a runbook link, and a routing rule that only pages for the things that need a person now. Then the harder part: keeping the set small. Monitors are cheap to create, so they accumulate, and a hundred monitors nobody trusts is worse than ten that page. I review the firing history and delete anything that fired and was not acted on, because an ignored alert teaches the team to ignore the channel."},
  {"q": "How do you handle logs that contain sensitive data?",
   "a": "Stop it at the source first, because a log line is a copy of production data that leaves your infrastructure and lands in a third party. That means redacting in the logger, with a test that asserts the redaction, and an exclusion at the agent so a regression does not leave the host. Then the retroactive part: purge what is indexed and verify with the same search that found it. And a pattern monitor so the next logger that ships a card number is an alert within minutes rather than a finding in a review."},
  {"q": "What is the difference between a metric, a log and a trace in this platform, in terms of what each answers?",
   "a": "Metrics answer whether something is wrong and since when, in aggregate, cheaply. Logs answer what exactly happened in one place, at a cost that scales with volume. Traces answer where the time went across services for one request. The design consequence is that you do not put identifiers on metrics, you do not try to aggregate logs for a dashboard, and you do not expect traces to give you a trend. The value of the platform is that the three share tags, so a metric spike leads to a log search and a trace without changing tools."},
  {"q": "How do you keep observability configuration reviewable?",
   "a": "The same way as infrastructure: monitors, dashboards and log pipelines live in code, in a repository, and a change is a pull request with a diff. The platform has an API and a terraform provider for most of it, which makes this practical rather than theoretical. The alternative is what most accounts look like after two years: a hundred monitors nobody can explain, dashboards that exist in one environment, and a rebuild that takes a week. Reviewed configuration also means the alert that pages at 03:00 has an author and a reason."},
  {"q": "What would make you choose a hosted platform over self hosted Prometheus and Grafana?",
   "a": "When the correlation between metrics, logs and traces is worth more than the bill, and when nobody wants to own three systems. Hosted wins on time to a working setup, on the integrations, and on the fact that the identifiers and the retention are managed for you. Self hosted wins on cost at scale, on data residency, and on control over cardinality and retention. The honest comparison is the maintenance and the monthly bill against the engineering time to build and run the equivalent, and that answer changes as the estate grows."},
  {"q": "Design observability for a checkout path across six services, on a fixed budget.",
   "a": "One tag schema across everything: env, service, version, team. Host metrics and integrations from the agent, which are cheap. APM with a ten percent head sample and retention filters keeping all errors and all slow traces. Logs structured as JSON with a trace id, excluding health checks, and indexed only for the fields the team filters on. Monitors as code, one page per customer facing symptom, everything else a channel notification. One dashboard for the checkout path, one per service, both built on the same tags. And a monthly review of custom metric cardinality, log volume by service and indexed spans, because on a fixed budget the discipline is what keeps the signal."},
 ],
 "practice": [
  {"task": "Design and apply a tag schema across one service's metrics, logs and traces.",
   "good": "A written list of tags with bounded values and the question each one answers. The same tags on the agent config, the log lines and the span attributes. A dashboard and a monitor scoped by them. And the evidence: one query that works identically against all three signals because the tags match."},
  {"task": "Cut a Datadog bill by a quarter without losing a signal anyone uses.",
   "good": "A breakdown by meter, the specific cause per meter, and the fix per cause: a high cardinality tag dropped, a noisy log source excluded, a trace sample lowered with retention filters keeping errors and slow traces. The list of what was queried before the change, and a check that every query still works after it."},
  {"task": "Move a set of monitors into code and delete the ones that never fired usefully.",
   "good": "Monitors defined in terraform with a name, an owner tag, a runbook link and a severity. The firing history for each, with the ones that were never acted on deleted rather than ported. And a pipeline that applies the changes on merge, so a monitor edited in the UI is reverted."},
 ],
 "next": [
  ["Datadog documentation: the agent and its configuration", "https://docs.datadoghq.com/agent/configuration/agent-configuration-files/"],
  ["Datadog documentation: tagging best practices", "https://docs.datadoghq.com/getting_started/tagging/"],
  ["Datadog documentation: monitors, composite monitors and notification routing", "https://docs.datadoghq.com/monitors/types/"],
  ["Datadog documentation: custom metrics and cardinality", "https://docs.datadoghq.com/account_management/billing/custom_metrics/"],
 ],
}
COMPANY = [{
 "title": "A platform team with a bill that grew faster than the estate",
 "context": "A company with 300 hosts and 80 services runs Datadog across infrastructure, logs, APM and synthetics. The annual bill grew 40 percent a year for two years while traffic grew 15 percent. Finance asked for a 25 percent cut without losing the ability to diagnose an incident, and the platform team owns the answer.",
 "flow": [
  {"step": "Break the bill down by meter and by team, because the fix is per meter and the owner is per team",
   "code": r'''# custom metrics 46% | log ingestion 24% | APM spans 21% | hosts 9%
# 60% of custom metrics came from 4 services, all on one team''',
     "lang": "bash"},
  {"step": "Find the cardinality in custom metrics, which is almost always a tag with unbounded values",
   "code": r'''# top metrics by distinct tag combinations
# http.client.duration  38,000  tags include url with query strings
# orders.placed          9,400  tags include customer_id''',
     "lang": "bash"},
  {"step": "Normalise the url tag and drop the identifiers, which is a change in the client library, not a bill negotiation",
   "code": r'''# before: tags=["url:" + full_url]
# after:  tags=["route:/orders/:id", "status_class:2xx"]
# identifiers move to logs and trace attributes, where they belong''',
     "lang": "python"},
  {"step": "Cut log ingestion where nobody queries, and keep what an incident needs",
   "code": r'''# excluded: health checks, debug level, static asset requests
# kept and indexed: errors, warnings, and request logs for checkout
# archived: everything else, for compliance, at the cheaper tier''',
     "lang": "bash"},
  {"step": "Keep every error and slow trace, sample the rest, and check that a reported slow request is still findable",
     "code": r'''# head sample 10 percent
# retention filter: 100 percent of error traces and 100 percent over 2s
# verification: a support ticket's timestamp finds its trace''',
     "lang": "bash"}],
 "failures": [
  {"what": "The first cost cut removed the traces the on call team needed, and mean time to diagnose doubled",
   "why": "Sampling was lowered to one percent across the board, which is a defensible number in a slide and a bad one in an incident: a reported slow request is a single trace, and at one percent it is almost certainly not there. The team lost the ability to answer the question they actually ask.",
   "fix": "The head sample stayed low and retention filters were added for all errors and all traces over two seconds, which restored coverage of every diagnosable request while keeping the volume down."},
  {"what": "The bill came back within a quarter because a new service shipped the same identifier tag",
   "why": "The fix was a code change in four services and nothing else. There was no check on the schema, so the next service copied the pattern from the repository it was built from, and the cardinality returned.",
   "fix": "A shared client library that only allows the agreed tag set, a monthly cardinality report reviewed by the platform team, and an alert when a metric crosses five thousand tag combinations."},
 ],
 "question": "If you had to cut another 25 percent next year, where would you take it from, and what would you refuse to cut?",
}, {
 "title": "An incident review that could not find the request",
 "context": "A support team reports that some customers see a failed checkout. There is no stack trace, no error log, and the error rate dashboard shows nothing unusual because the failures are one in ten thousand. The company has metrics, logs and traces, and none of them can answer the question.",
 "flow": [
  {"step": "Start from the only identifier the support ticket has: a timestamp and a customer",
   "code": r'''# logs for the checkout service, one minute window, customer id
service:checkout @customer.id:88213 2026-12-20T09:11:00Z TO 09:13:00Z''',
     "lang": "bash"},
  {"step": "Find the log line, then its trace id, which is the join between the signals",
   "code": r'''{"ts":"2026-12-20T09:12:04Z","level":"error","service":"checkout",
 "trace_id":"4bf92f3577b34da6","msg":"payment authorisation failed","code":"gateway_timeout"}''',
     "lang": "bash"},
  {"step": "Open the trace, which shows the span that took the time and the upstream that timed out",
   "code": r'''# trace 4bf92f35: checkout.charge 30,001ms
#   -> payment-gateway POST /authorise 30,000ms  (timeout)
#   -> retry disabled by circuit breaker state: half-open''',
     "lang": "bash"},
  {"step": "Turn the finding into a monitor, because a one in ten thousand failure is invisible to an error ratio",
   "code": r'''# a log monitor on the specific error code, which is a count rather than a ratio
logs("service:checkout @code:gateway_timeout").index("*").rollup("count").last("15m") > 5''',
     "lang": "bash"},
  {"step": "Make the next ticket diagnosable in seconds, by putting the identifiers in the ticket and the links in the tooling",
     "code": r'''# support template: timestamp with timezone, customer id, endpoint
# support tooling generates the log search link for that minute and service''',
     "lang": "bash"}],
 "failures": [
  {"what": "The error rate dashboard was flat throughout a two week period of customer failures",
   "why": "The failures were one in ten thousand requests, which is invisible on a ratio chart and below every threshold anyone had set. The signal existed as a specific error code in the logs, and nobody had a monitor on a count of that code.",
   "fix": "A log monitor on the count of that error code, which fires at five in fifteen minutes, and a review of the error codes in the service that have no monitor attached to them."},
  {"what": "The trace for the reported request did not exist when the review started",
   "why": "Sampling was at one percent with no retention filter, so a single failed request was very unlikely to have been kept, and the review was reconstructing from logs and guesswork.",
   "fix": "Retention filters keeping all error traces at full fidelity, which made the next report a search rather than an investigation."},
 ],
 "question": "How would you find the failures that are too rare to show on a ratio but common enough to lose customers?",
}]
PROJECTS = [
 {"title": "A tag schema applied across three signals",
  "brief": "Define a bounded tag set and apply it to one service's metrics, logs and traces, then prove a query works the same way on all three.",
  "time": "An evening.",
  "stack": "Datadog agent, the tracing and statsd libraries, a small service.",
  "steps": [
   {"text": "Write the schema with the question each tag answers, and the values it may take.",
    "code": r'''# env: production|staging        service: <name>
# version: git sha (short)       team: <owner>
# route: /orders/:id (normalised, never a raw url)''',
    "lang": "bash"},
   {"text": "Apply it at the agent, in the log lines, and on the spans.",
    "code": r'''statsd.increment("orders.placed", tags=["env:prod", "service:checkout", "route:/orders/:id"])
logger.info("order placed", extra={"service": "checkout", "trace_id": span.trace_id})
span.set_tag("route", "/orders/:id")''',
    "lang": "python"},
   {"text": "Check the cardinality of the result, because a schema is only good if it stays bounded.",
    "code": r'''# Metrics summary: orders.placed -> 24 distinct combinations
# and no tag whose value count grows with traffic''',
    "lang": "bash"},
   {"text": "Prove the join: from a metric spike to the logs to the trace, all with the same tags.",
    "code": r'''# service:checkout env:prod   works on a dashboard, a log search and a trace search''',
    "lang": "bash"},
  ],
  "done": ["A written schema with bounded values", "The tags applied on all three signals", "A cardinality check on the result",
           "One query that works across the three", "A note of the tags deliberately not allowed"],
  "learn": "That the tag schema is the architecture, and everything else in the platform is a view over it."},
 {"title": "Cut a bill by a quarter with the queries to prove nothing was lost",
  "brief": "Find the three meters that dominate a bill, fix each, and prove that every dashboard and monitor still works.",
  "time": "A weekend.",
  "stack": "Datadog, the metrics summary, terraform for the monitors.",
  "steps": [
   {"text": "Record the baseline: bill by meter, top metrics by cardinality, top log sources by volume.",
    "code": r'''# custom metrics 46%, logs 24%, APM 21%, hosts 9%
# top metric: http.client.duration, 38,000 combinations''',
    "lang": "bash"},
   {"text": "Fix cardinality first, because it is the largest meter and the change is usually one tag.",
    "code": r'''# url -> route:/orders/:id, and customer_id removed
# 38,000 combinations -> 400''',
    "lang": "python"},
   {"text": "Exclude the log sources nobody queries, and index only what monitors and dashboards filter on.",
    "code": r'''# excluded: /health, debug level, static assets
# verified: every log monitor still matches''',
    "lang": "bash"},
   {"text": "Tune APM sampling with retention filters, and verify a reported slow request is findable.",
    "code": r'''# 10% head sample, 100% of errors and >2s kept
# verification: a support ticket timestamp finds its trace''',
    "lang": "bash"},
   {"text": "Compare the bill after a full month, and list every query that changed behaviour.",
    "code": r'''# bill: -31% on custom metrics, -22% on logs, -18% on APM
# changed queries: 2 dashboards that grouped by url, rewritten to group by route''',
    "lang": "bash"},
  ],
  "done": ["A baseline by meter", "A cardinality fix with the numbers before and after", "Log exclusions with every monitor re-checked",
           "APM sampling with a findability test", "A month-later bill comparison and a list of changed queries"],
  "learn": "That cost work is query work, and the only safe cut is one where you can show every existing query still returns what it did."},
 {"title": "Monitors in code, and the ones that should not exist",
  "brief": "Move a set of monitors into terraform, give each an owner and a runbook, and delete the ones that never earned their place.",
  "time": "A weekend.",
  "stack": "Datadog, terraform with the datadog provider, the monitor firing history.",
  "steps": [
   {"text": "Export the existing monitors and pull their firing history.",
    "code": r'''# 92 monitors; 31 fired in 90 days; 14 of those were acted on''',
    "lang": "bash"},
   {"text": "Write the ones worth keeping as code, with an owner tag, a runbook and a severity.",
    "code": r'''resource "datadog_monitor" "checkout_errors" {
  name    = "Checkout error ratio high"
  type    = "metric alert"
  query   = "sum(last_10m):sum:trace.http.request.errors{service:checkout}.as_count() / sum(last_10m):sum:trace.http.request.hits{service:checkout}.as_count() > 0.02"
  message = "Runbook: https://wiki.example.com/runbooks/checkout @slack-payments-oncall"
  tags    = ["service:checkout", "team:payments", "severity:page"]
}''',
    "lang": "hcl"},
   {"text": "Delete the ones that fired and were ignored, and the ones that never fired and would not have helped.",
    "code": r'''# 92 -> 34 monitors
# deleted: 41 never fired, 17 fired and were never acted on''',
    "lang": "bash"},
   {"text": "Apply on merge, and revert a UI edit, so the code is the only source of truth.",
    "code": r'''# pipeline: terraform apply on merge to main
# a monitor created in the UI is deleted by the next apply, which is the point''',
    "lang": "bash"},
  ],
  "done": ["An export with firing history", "The keepers as code with owners and runbooks", "A documented deletion list",
           "Apply on merge", "A month later: pages per incident, before and after"],
  "learn": "That the number of monitors is not a measure of coverage, and deleting the ignored ones is what makes the rest trusted."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "practical", "practical", "debugging", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What Datadog is: an agent, a platform, and a bill": {
  "svg": chain([
   {"t": "Agent", "s": "one process per host or pod, collecting on an interval", "f": "fails here: enabled integrations with a bad tag set multiply what you are billed for"},
   {"t": "Tags", "s": "env, service, version attached to every metric, log and span", "f": "fails here: an identifier tag makes the data unqueryable and the bill unbounded"},
   {"t": "Ingest", "s": "metrics, logs and spans arrive and are metered", "f": "fails here: every log line is billed on arrival, including the ones nobody will read"},
   {"t": "Index", "s": "what is kept searchable at full fidelity", "f": "fails here: indexing everything makes a search cost the same as the storage"},
   {"t": "Query", "s": "dashboards and monitors aggregate across tags", "f": "fails here: a query grouped by an unbounded tag is slow and expensive"},
   {"t": "Notify", "s": "monitors route to a person or a channel", "f": "fails here: no grouping, so one cause pages forty times"},
  ]),
  "caption": "From the agent to a person, with the cost decision sitting at every step.",
  "steps": steps(
   ("Agent", "collects and forwards, and its configuration decides both the signal and the volume", "system metrics, integration checks, logs, spans", "enabling every integration on every host sends data nobody queries, and the invoice reflects it before anyone notices"),
   ("Tags", "make the data findable and are the unit the bill is calculated on", "bounded key and value pairs on every signal", "a customer id or a raw url as a tag multiplies the distinct combinations without limit, and the cost grows with traffic forever"),
   ("Ingest", "is the first meter: everything that arrives is billed, whether or not it is ever read", "gigabytes of logs, spans and custom metrics", "a health check log line every second from three hundred hosts is a large line item and zero information"),
   ("Index", "is the second meter: what stays searchable at full fidelity", "indexed logs and retained spans", "indexing everything means paying twice for the data nobody filters on, when excluding it at ingest would have been free"),
   ("Query", "is where the tag schema pays off or does not", "dashboards and monitor evaluations", "a group by on a tag with thousands of values is slow for the viewer and expensive to evaluate on every monitor run"),
   ("Notify", "turns a condition into a page, and the routing is what makes it usable", "a notification with context and a runbook", "without grouping and severity routing, one database incident produces a page per dependent service and the rotation stops responding"),
  ),
 },
 "APM: traces, spans, and sampling decisions": {
  "svg": chain([
   {"t": "Instrument", "s": "a span per operation, with bounded tags", "f": "fails here: a span tag carrying a request body, or an identifier, inflates everything downstream"},
   {"t": "Trace", "s": "spans assembled into one tree by trace id", "f": "fails here: context lost across an async boundary, so the trace is a set of orphans"},
   {"t": "Head sample", "s": "a percentage decided at the start of the trace", "f": "fails here: one percent everywhere, so a reported slow request was never collected"},
   {"t": "Retain", "s": "filters that keep all errors and all slow traces", "f": "fails here: no retention filter, so the sample is the only copy and it is gone"},
   {"t": "Search", "s": "find the trace from a service, a version or a trace id", "f": "fails here: the trace id is not in the logs, so a support ticket cannot reach the trace"},
   {"t": "Diagnose", "s": "read the spans to see where the time went", "f": "fails here: a missing span for the downstream call hides the actual cause"},
  ]),
  "caption": "How a trace is collected, kept and found, and where a sampling decision costs an incident.",
  "steps": steps(
   ("Instrument", "creates a span per operation with the tags that will be searched later", "spans with timing, status and bounded attributes", "a span carrying a full request body sends production data to a third party and inflates the volume of the largest meter in the account"),
   ("Trace", "assembles the spans into one tree by propagating a trace id across services", "one trace per request, with the parent child structure intact", "a context that is lost at a queue or a thread pool produces orphan spans, and the trace shows a fragment of the request with no explanation"),
   ("Head sample", "decides what is collected at all, and is the cheapest lever on the bill", "a percentage of traces, decided at the start", "a flat one percent loses almost every individual request, so a customer's slow checkout has no trace and the report is unanswerable"),
   ("Retain", "keeps the traces a person will ask about after the head sample has discarded most", "retention filters over errors and duration", "without a retention filter the head sample is the only copy, and the interesting traces are exactly the ones it dropped"),
   ("Search", "is how a support ticket becomes a trace, and it needs the trace id in the logs", "a trace found by id, by service, or by version", "a trace id that never reaches the log line means the only entry point is a dashboard, which a support engineer does not have"),
   ("Diagnose", "reads the spans to find where the time went, which is the whole point", "a waterfall with the slow span identified", "a missing span for the downstream call turns a five minute diagnosis into an afternoon of adding instrumentation"),
  ),
 },
}}

VIDEOS = {
 "What Datadog is: an agent, a platform, and a bill": {
  "id": "Js06FTU3nXo", "title": "Datadog 101 Course | Datadog Tutorial for Beginners | SRE | DevOps",
  "channel": "Thetips4you", "length": "27:13", "views": "108,379",
  "why": "An orientation that covers the agent and the products in the order you meet them, which is the right shape for understanding what you are buying. The most watched Datadog video here, and it does not assume the platform.",
 },
 "The agent and host metrics: what you get before writing code": {
  "id": "1hp5ZH4dby8", "title": "Datadog Fundamental | Datadog Beginners Tutorial | Debug.School",
  "channel": "MLOps School", "length": "1:41:44", "views": "73,516",
  "why": "Goes deeper on the agent and the integrations than the short introductions, including the configuration, which is where the tag schema is actually applied. Long, so use it for the agent and integration sections.",
 },
 "Monitors and alerts: the configuration is the product": {
  "id": "poDrBTCe44g", "title": "Datadog Complete Tutorial || Datadog Full Course In 3 Hours.",
  "channel": "Rudragouda SM", "length": "3:09:04", "views": "44,855",
  "why": "Three hours that cover monitors, dashboards and the event stream, which is the operational half of the platform. The monitor section is the reason it is here, and the rest is context you can skim.",
 },
 "APM: traces, spans, and sampling decisions": {
  "id": "MLrhnRoqPcQ", "title": "A02 - Datadog APM Explained: Traces, Spans, and Metrics",
  "channel": "Digitam", "length": "14:19", "views": "17,941",
  "why": "Fourteen minutes on the trace and span model specifically, which is the concept that makes the sampling decision make sense. Short, focused, and part of a numbered series.",
 },
 "Logs: collection, parsing and the cost of everything": {
  "id": "xkQDUKEQisE", "title": "Datadog Tutorial for Beginners - Full Course 2026",
  "channel": "Thetips4you", "length": "33:20", "views": "13,050",
  "why": "A full course that includes log collection and pipelines, which is the part of the platform that most affects the bill. Half an hour, and it shows the configuration rather than describing the features.",
 },
 "Dashboards and the metric namespace: tags instead of labels": {
  "id": "x2tr41DII30", "title": "Learn Datadog in Just 1 Hour 2025",
  "channel": "TheDevOpsSchool", "length": "59:10", "views": "14,748",
  "why": "An hour that builds dashboards and queries with the tag scoping on screen, which is the practical version of the tag model this concept describes. A small channel, and the pacing suits following along.",
 },
 "RUM, synthetics and the rest of the platform": {
  "id": "8BaZiM8RsOs", "title": "Datadog Explained | Monitoring, Logs & APM for DevOps & Cloud (Beginner to Pro)",
  "channel": "PathNex - Shaping Careers", "length": "2:11:04", "views": "3,330",
  "why": "Two hours that range across the products, which is the right frame for a concept about the rest of the platform. Three thousand views, so effectively unpublished, and the breadth is why it is here.",
 },
 "Cost control: custom metrics, cardinality and the invoice": {
  "id": "mauNkO7mtyc", "title": "How To Govern Custom Metrics Volumes In Datadog [2026 Guide]",
  "channel": "AJ Tech Tutorials", "length": "2:41", "views": "57",
  "why": "Two and a half minutes on the exact control this concept is about: governing custom metric volume before it becomes an invoice. Fifty seven views, so it is effectively private, and it is the only video I found that treats cardinality as the subject.",
 },
}
