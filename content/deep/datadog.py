# -*- coding: utf-8 -*-
"""Deep page: Datadog."""

PAGE = {
    'title': 'Datadog',
    'standfirst': 'Datadog is an agent on your hosts, a set of products on top of the data it collects, and a bill that grows with the number of things you decide to send. Most of the engineering judgement is about that third part: what is worth paying to keep, and what is noise you will be charged for forever.',
    'what': {
     'plain': 'The Datadog agent runs on a host or as a DaemonSet, collects system metrics, and forwards logs and traces from the applications it is configured for. Everything lands in a hosted platform where metrics, logs, traces and real user data share a tagging scheme, so a service tag scopes a dashboard, a monitor and a trace search the same way. Monitors evaluate queries and route notifications. Dashboards are saved queries. The products are separate SKUs, which is why the design question is not only what to collect but what to keep at full resolution.',
     'picture': 'An incident starts on one endpoint. The on call engineer filters by service and version, sees the error rate rise on a dashboard, opens a trace from the slowest span, reads the log line attached to that span, and finds a null value from an upstream call. No SSH, no grep across hosts, no guessing which of forty servers it happened on. That path works because someone put the same tags on metrics, logs and traces, which is the single most valuable decision in a Datadog setup and the one most often left to default.',
     'aside': 'The mental model: Datadog is a tagging system with products on top. Tags are how you find things, how you scope alerts, and how the bill is calculated. Get the tag schema right and everything else is configuration. Get it wrong and you have expensive data you cannot slice.',
    },
    'why': {
     'problem': "A team running a hosted platform has hosts, containers, a managed database, a CDN, and a browser client, and the numbers about all of them live in different places with different retention and different query languages. Answering one question used to mean correlating by hand. Datadog's proposition is one agent, one tag scheme, and one place to ask, with the correlation between a metric, a log line and a trace built in. It is bought rather than built because that correlation is a lot of work and nobody wants to own it.",
     'before': 'Before hosted observability, the same job was a metrics server someone maintained, a log cluster someone else maintained, and a trace system nobody had got round to. Each was individually reasonable and collectively unusable during an incident, because the identifiers did not match and the time ranges did not line up. The hosted version removes the maintenance and charges for the data, which moves the engineering problem from operating the systems to deciding what is worth sending.',
     'aside': 'In an interview, the questions are about cost and about tag design. Anyone can install the agent. The person who can explain why a request id tag is expensive, or how they cut a bill by forty percent without losing signal, has actually run it.',
    },
    'concepts': [
     {
      'name': 'What Datadog is: an agent, a platform, and a bill',
      'body': 'Datadog is three things that fail in different ways. An agent runs on every host and container, collects metrics, tails logs and receives traces, and is the piece that is actually yours to operate. A platform of hosted services sits behind it: metrics, APM, logs, RUM, synthetics, security, each with its own ingestion path and its own price. And a bill that grows with three multipliers, hosts, custom metrics and log volume, which is why a tagging mistake can cost more than a feature. The consequence is that every question about Datadog is really two questions: what is the agent sending, and what is the platform charging for it. A metric you cannot tag is a metric you cannot filter, and an untagged custom metric with a request id in a tag is the single most expensive line item most teams create by accident. Start with the agent configuration and the tag schema, because everything downstream inherits both.',
      'code': '''# datadog.yaml: the agent is the only part you run, so it is the part to review
apiVersion: v1
kind: ConfigMap
metadata:
  name: datadog-agent
data:
  datadog.yaml: |
    site: datadoghq.eu
    tags:
      - env:production
      - team:platform
    logs_enabled: true
    apm_config:
      enabled: true
      max_traces_per_second: 50        # a cap, not a hope
    dogstatsd_port: 8125
    container_collect_all: true
    process_config:
      process_collection:
        enabled: true

# what the agent is actually sending, and under which tags
#   datadog-agent status
#   datadog-agent configcheck
#   datadog-agent tagger-list''',
      'lang': 'yaml',
     },
     {
      'name': 'The agent and host metrics: what you get before writing code',
      'body': "Before a line of instrumentation, the agent gives you system metrics and, with the right integrations, the runtime metrics of everything it can see: CPU, memory, disk, network, container restarts, the Postgres connections, the JVM heap, the nginx upstream latency. That baseline answers a large share of production questions, and the reason teams miss it is that they go straight to custom metrics and then discover the host was out of disk. Two details decide whether the baseline is usable. The agent's own tags become the dimensions everything is filtered by, so `env`, `service` and `team` have to be applied consistently at the agent, the integration and the application, or the data cannot be joined. And the collection interval and history: a metric is aggregated at the agent, so a spike shorter than the interval is averaged away, which is why the same incident can look calm in Datadog and obvious in a local log. Check what the agent reports before adding a single custom metric.",
      'code': '''# a Postgres integration check, with the tags that make the data findable later
init_config:

instances:
  - host: localhost
    port: 5432
    username: datadog
    dbname: app
    tags:
      - env:production
      - service:checkout-db
      - team:payments

# what the agent turns that into, before any application code exists:
#   postgresql.connections{env:production,service:checkout-db}
#   postgresql.max_connections{env:production,service:checkout-db}
#   postgresql.percent_usage_connections{env:production,service:checkout-db}
#   postgresql.replication_delay{env:production,service:checkout-db}
#
# and the host baseline it always reports:
#   system.cpu.user, system.mem.used, system.disk.in_use, system.load.1
#
# the collection interval is what smooths a spike away: a 20-second CPU burst is
# invisible in a 60-second aggregate, which is why the incident can look calm here.''',
      'lang': 'yaml',
     },
     {
      'name': 'Monitors and alerts: the configuration is the product',
      'body': "A Datadog monitor is a query, a threshold, an evaluation window and a notification, and the last two decide whether anyone trusts it. The evaluation window is the anti-flap: a monitor that fires on a single 10-second spike is a monitor someone mutes within a week, so a metric monitor averages or sums over a window and requires the condition to hold. The notification is the routing: `{{#is_alert}}`, the priority, the tags that decide which team gets it, and a runbook link, because an alert without a next step is a page that ends in a search. Two more settings matter in practice. `require_full_window` and `no_data_timeframe` decide what happens when the data stops, which is often the incident. And the monitor's tags should mirror the service tags, so a monitor can be muted by service during a deploy rather than one by one. The test of a monitor is not that it fires; it is that the person who receives it knows what to do and that nothing else is firing at the same time.",
      'code': r'''{
  "name": "[checkout] error rate above 2% for 10m",
  "type": "metric alert",
  "query": "sum(last_10m):sum:http.requests{service:checkout,env:production,status:5xx}.as_count() / sum:http.requests{service:checkout,env:production}.as_count() > 0.02",
  "message": "Checkout is failing more than 2% of requests.\n\nRunbook: https://runbooks.example.com/checkout-errors\nDashboard: https://app.datadoghq.eu/dashboard/abc-checkout\n@slack-checkout-alerts @pagerduty-checkout",
  "tags": ["service:checkout", "env:production", "team:payments"],
  "options": {
    "thresholds": {"critical": 0.02, "warning": 0.01},
    "notify_no_data": true,
    "no_data_timeframe": 10,
    "renotify_interval": 30,
    "evaluation_delay": 60,
    "include_tags": true
  },
  "priority": 1
}

# notify_no_data with a 10 minute window is the setting people forget: an exporter
# that dies stops reporting, and a monitor that only fires on a value stays green.''',
      'lang': 'json',
     },
     {
      'name': 'APM: traces, spans, and sampling decisions',
      'body': 'APM turns a request into a trace: a tree of spans, each with a service, a resource, a duration and a status, and the trace view is the fastest way to answer "where did the time go". The decisions that matter are made before you look at a single trace. What is a span: an HTTP handler, a database call, a cache call, an outbound request, and the useful granularity is the one that maps to something you would optimise. What is sampled: head-based sampling decides at the start of the trace, which is cheap and gives you a consistent picture but drops the rare slow trace; tail-based keeps the interesting ones and costs more to run. And what is tagged: `service`, `resource`, `env`, `version`, because without `version` you cannot answer "did the deploy cause this", which is the first question every time. The default agent sampling of a few traces per second per service is fine for a demo and useless for a p99 investigation, so the sampling policy is a deliberate setting, not a default.',
      'code': '''# the SDK configuration that decides what a trace is worth
import os

os.environ["DD_SERVICE"] = "checkout"
os.environ["DD_ENV"] = "production"
os.environ["DD_VERSION"] = os.environ.get("GIT_SHA", "dev")
os.environ["DD_TRACE_SAMPLE_RATE"] = "0.1"          # head-based: 10% of traces
os.environ["DD_TRACE_ANALYTICS_ENABLED"] = "false"  # per-span, not globally

from ddtrace import tracer, patch_all
patch_all()

def reserve(order_id):
    return {"order_id": order_id, "reserved": True}                                          # psycopg, redis, requests, flask

with tracer.trace("checkout.reserve_stock", service="checkout") as span:
    span.set_tag("order.id", 4471)
    span.set_tag("warehouse", "wh-2")
    stock = reserve(4471)                            # the span shows its duration

# and the trace-level view: version is what makes "did the deploy do it" answerable
#   service:checkout env:production version:8f2c1a9
#
# the agent's default of a few traces per second per service is a demo setting:
# raise it for the services you page on, and keep the rest sampled low.''',
      'lang': 'python',
     },
     {
      'name': 'Logs: collection, parsing and the cost of everything',
      'body': 'Logs are the most expensive signal per gigabyte and the easiest to send by accident, so the pipeline is a design decision. Collection happens at the agent, from files or from the container runtime, filtered by a rule that names the sources you actually want. Parsing turns a line into attributes, which is what makes it searchable: an unparsed log is a string you can grep, a parsed log is data you can facet, group and alert on. The cost levers are all before the platform: exclude health checks and debug lines at the agent, sample the high-volume info logs, keep the expensive attributes out of the index and in a lower-tier archive, and set retention per index rather than globally. The mistake that shows up on the invoice is a debug log line that prints a full request body, sent from every pod, indexed for thirty days. The other is the reverse: an error log nobody can find because it was never tagged with the service, so the first thing to fix is the tag, not the search.',
      'code': r'''# the agent's log pipeline: collect only what you will use, then parse it
logs:
  - type: file
    path: /var/log/app/*.log
    service: checkout
    source: python
    tags: [env:production, team:payments]
    log_processing_rules:
      - type: exclude_at_match
        name: drop_health_checks
        pattern: '"GET /healthz HTTP/1.1" 200'
      - type: exclude_at_match
        name: drop_debug
        pattern: 'level=debug'

  - type: docker
    source: nginx
    service: edge
    processing_rules:
      - type: mask_sequences
        name: hide_tokens
        replace_placeholder: "[redacted]"
        pattern: 'Authorization: Bearer \S+'

# then a pipeline in the platform turns the line into attributes, which is what
# makes it facetable: a grok parser for timestamp, level, request_id, and the rest
# left as a searchable message rather than as an indexed field.''',
      'lang': 'yaml',
     },
     {
      'name': 'Dashboards and the metric namespace: tags instead of labels',
      'body': "Datadog's metric model is a name plus a set of tags, and the tag is the dimension: `service:checkout`, `env:production`, `pod:checkout-7f9c`. That is different from Prometheus labels in one important way, which is that cardinality is billed and controlled at ingestion rather than at query time. So the design rule is: tags describe the thing that owns the metric, not the request that produced it. A tag with a user id, a request id, a session or a full URL path turns one metric into a million, and the bill follows. What to do instead: keep high-cardinality values in traces or logs, where the cost model expects them, and keep metric tags to a bounded set you can enumerate: service, env, version, region, endpoint route template, status class. On the dashboard side, the same tags become template variables, so one dashboard serves every service, and the panels filter by tag rather than by a hand-built query per service.",
      'code': '''# the metric, tagged the way the platform can afford
from datadog import statsd

def record_request(route, status, seconds, service="checkout", env="production"):
    tags = [
        "service:%s" % service,
        "env:%s" % env,
        "route:%s" % route,          # a route template: /orders/{id}, never /orders/4471
        "status_class:%dxx" % (status // 100),
    ]
    statsd.increment("http.requests", tags=tags)
    statsd.histogram("http.request.duration", seconds, tags=tags)

# the same data as a dashboard variable and a panel query
#   $service = tag_values(service)      # bounded: a dozen values
#   sum:http.requests{service:$service, env:$env, status_class:5xx}.as_count()
#   sum:http.requests{service:$service, env:$env}.as_count()
#
# what not to do, and what it costs:
#   tags=["request_id:%s" % req.id]     # one series per request, billed per series''',
      'lang': 'python',
     },
     {
      'name': 'RUM, synthetics and the rest of the platform',
      'body': 'Beyond the server, the platform has three products that answer questions the agent cannot. Real user monitoring instruments the browser or the app: page load, route changes, fetch timings, JavaScript errors, tied to the same `service` and `env` tags as the back end, which is what lets you go from a slow API trace to the screen that felt slow. Synthetics runs your own scripted journeys from locations you choose, which is the only signal that catches a DNS or TLS problem that looks healthy from inside the VPC, and it doubles as an uptime check with an assertion rather than a ping. And the long tail, profiling, database monitoring, security, network monitoring, each of which is a separate product with a separate price. The discipline is the same for all of them: turn one on because it answers a question you already have, tag it consistently with the rest, and put its data on the same dashboard as the symptom, or it becomes another pane nobody opens.',
      'code': '''// RUM in the browser, with the tags that join it to the back end
import { datadogRum } from "@datadog/browser-rum";

datadogRum.init({
  applicationId: "8f2c1a9e-0000-0000-0000-000000000000",
  clientToken: "pub0000000000000000000000000000",
  site: "datadoghq.eu",
  service: "checkout-web",
  env: "production",
  version: "8f2c1a9",
  sessionSampleRate: 20,          // percent of sessions
  sessionReplaySampleRate: 5,     // replay is the expensive part
  trackResources: true,
  trackUserInteractions: true,
});

// a synthetic that asserts, not just that the host answers
//   type: browser
//   request:
//     method: GET
//     url: https://shop.example.com/checkout
//   assertions:
//     - type: javascript
//       operator: contains
//       target: document.body.innerText
//       value: "Place order"
//   locations: ["eu-west-1", "ap-south-1"]
//   tick_every: 300''',
      'lang': 'js',
     },
     {
      'name': 'Cost control: custom metrics, cardinality and the invoice',
      'body': "Datadog bills on hosts, custom metrics and log volume, and the three have different failure modes. Hosts are mostly a matter of not monitoring what nobody looks at. Log volume is controlled at the agent, by exclusion rules and by sending verbose logs to an archive rather than an index. Custom metrics are the dangerous one, because the unit is the series, and a series is a metric name times the distinct combination of its tag values. One tag with an unbounded value multiplies a metric by the number of values it takes, and nothing warns you until the invoice. The controls that work: a naming and tag schema reviewed like an API, a check in CI that fails when a new tag key is introduced without being in the allow-list, `datadog-agent status` reviewed for metric counts, and the platform's own metric-volume page read monthly by the person who owns the bill. Also: metrics without limits and aggregation settings exist, but they are a cleanup, not a substitute for not sending the cardinality.",
      'code': '''# CI check: a new tag key on a custom metric has to be deliberate
ALLOWED_TAG_KEYS = {
    "service", "env", "version", "region", "route", "status_class", "team",
}

def check_tags(tags):
    problems = []
    for tag in tags:
        key = tag.split(":", 1)[0]
        if key not in ALLOWED_TAG_KEYS:
            problems.append("unexpected tag key: %s" % key)
    return problems

def emit(statsd, name, value, tags):
    problems = check_tags(tags)
    if problems:
        raise ValueError("refusing to emit %s: %s" % (name, ", ".join(problems)))
    statsd.gauge(name, value, tags=tags)

# the three levers, in order of effect:
#   1. do not emit a metric whose tags are unbounded (request id, user id, raw path)
#   2. exclude health checks and debug logs at the agent, not in the platform
#   3. set retention per index, and archive rather than index the long tail
#
# and read the metric volume page monthly: datadog-agent status shows the series
# count per metric before the invoice does.''',
      'lang': 'python',
     },
     {
      'name': 'Anomaly, outlier and forecast monitors',
      'body': "A threshold monitor needs a number you can write down, which fails for anything with a daily or weekly shape: traffic at 3am is not traffic at 3pm, and a static threshold either pages every night or misses the real drop. Datadog's answer is three monitor types that learn the shape. An anomaly monitor fits a seasonal model to the metric's history and alerts when the current value falls outside the expected band, with a direction and a deviation width you choose. An outlier monitor compares each group, such as each pod or each region, against its peers at the same moment, which is how you catch one bad instance among twenty healthy ones. A forecast monitor projects the series forward and alerts when it will cross a threshold before it does, which is for capacity rather than for incidents. All three are harder to trust than a threshold: they need enough history, they need to be tuned against a known incident, and a wide band is a monitor that never fires. Use them where the shape is real, and keep a plain threshold for the things that genuinely have a fixed limit.",
      'code': r'''{
  "name": "[checkout] request volume anomaly",
  "type": "query alert",
  "query": "avg(last_4h):anomalies(sum:http.requests{service:checkout}.as_count(), 'basic', 3, direction='below', alert_window='last_15m', interval=60, count=3, seasonality='daily') >= 1",
  "message": "Checkout traffic is below the expected band. Check the load balancer and DNS first.",
  "tags": ["service:checkout", "env:production"],
  "options": {
    "thresholds": {"critical": 1},
    "threshold_windows": {"trigger_window": "last_15m", "recovery_window": "last_15m"},
    "notify_no_data": true,
    "no_data_timeframe": 15
  }
}

# direction='below' with a daily seasonality is the useful shape for a drop:
# the same query with direction='above' fires on a traffic spike, which is usually
# a marketing event rather than an incident.
# outlier: "avg(last_5m):outliers(avg:system.cpu.user{service:checkout} by {pod}, 'dbscan', 3, 1) > 0"
# forecast: "max(next_1w):forecast(sum:disk.used{service:db}, 'linear', 1) > 900000000000\"''',
      'lang': 'json',
     },
     {
      'name': 'Composite monitors and alert fatigue',
      'body': 'One alert per condition is how a single outage becomes forty pages, and the fix is a composite: a monitor of monitors, where the alert fires only when several conditions are true at once. The pattern that pays for itself is the dependency guard, where a service alert only fires if its dependency is not already down, so the team that owns the database is paged once rather than every team above it. The other pattern is severity: one composite for a page and one for a ticket, from the same underlying monitors, with the difference being the window and the combination. Three rules keep composites usable. Keep the tree shallow, because a composite of composites is a debugging exercise during an incident. Name it after the symptom rather than the query, because it is what a human reads at 3am. And test it, by forcing one of the underlying monitors into alert and confirming the composite fires, because a composite with a wrong boolean is a silent hole in the coverage.',
      'code': '''{
  "name": "[checkout] failing while its dependencies are healthy",
  "type": "composite",
  "query": "60123456 && !60123457 && !60123458",
  "message": "Checkout is failing and neither the database nor the payment provider is alerting, so this is ours. Runbook: https://runbooks.example.com/checkout-errors",
  "tags": ["service:checkout", "env:production"],
  "options": {"notify_no_data": false}
}

# 60123456 = checkout error rate above 2%
# 60123457 = payments provider error rate above 5%   (the dependency)
# 60123458 = primary database unavailable            (the dependency)
#
# the effect: during a database outage, one page goes to the database team instead
# of one page to every team whose service sits above it.
#
# keep the tree one level deep, name it after the symptom, and test it by forcing
# an underlying monitor into alert - a composite with a wrong boolean is a silent gap.''',
      'lang': 'json',
     },
     {
      'name': 'Downtime and on-call routing',
      'body': "Alert routing has three layers in Datadog and they solve different problems. The monitor's message decides who is notified, through an `@handle` for a Slack channel, a PagerDuty service or a team. Downtimes suppress notifications for a scope and a window, which is the right tool for a planned deploy or a known maintenance, and the wrong tool for silencing a noisy monitor you should fix. And on-call schedules, if you use Datadog's own, decide who is actually paged, with escalation steps and a fallback. Two habits prevent most of the pain. Mute by tag rather than by monitor, so a deploy can silence everything for one service for ten minutes with one call, and schedule the downtime as part of the deploy rather than remembering it. And review the monitors that fired and were acknowledged without action, because those are the ones to delete or to make composite; an on-call rotation that learns to ignore its pager is worse than no pager.",
      'code': r'''# a downtime around a deploy, scheduled by the pipeline rather than remembered
curl -s -X POST "https://api.datadoghq.eu/api/v1/downtime" \
  -H "DD-API-KEY: $DD_API_KEY" -H "DD-APPLICATION-KEY: $DD_APP_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "scope": ["service:checkout", "env:production"],
    "message": "deploy 8f2c1a9",
    "monitor_tags": ["service:checkout"],
    "start": '"$(date +%s)"',
    "end": '"$(( $(date +%s) + 900 ))"'
  }'

# and the routing itself lives in the monitor message, not in a separate config:
#   @slack-checkout-alerts     a channel, for visibility
#   @pagerduty-checkout        the on-call service, for the page
#   @team-checkout             a Datadog team, for ownership and routing
#
# scope + monitor_tags means one call silences every monitor for that service:
# muting monitor by monitor is how a deploy becomes a list someone forgets.''',
      'lang': 'bash',
     },
     {
      'name': 'Distributed tracing propagation: the header that makes a trace one trace',
      'body': "A trace is only a trace if every service in the path agrees to carry the context, and that agreement is a header. Datadog's own format is `x-datadog-trace-id`, `x-datadog-parent-id` and `x-datadog-sampling-priority`, and the platform also accepts W3C `traceparent` and B3, which matters the moment a proxy, a gateway or a third-party service sits in the path. Two failures produce a broken trace. The context is not propagated: a service creates a new trace id on an outbound call because the HTTP client was not instrumented, so the trace ends at the boundary and the downstream appears as a separate, unrelated trace. Or the context is propagated but not adopted: the service receives the header and starts a new root anyway, which looks identical from the outside. The check is mechanical: send one request, then search for the trace id in the trace view and confirm the expected number of services. If it stops at a hop, that hop is missing the instrumentation or the header allow-list.",
      'code': '''# the propagation styles the SDK accepts, and the header that has to survive the proxy
import os

os.environ["DD_TRACE_PROPAGATION_STYLE_EXTRACT"] = "datadog,tracecontext,b3multi"
os.environ["DD_TRACE_PROPAGATION_STYLE_INJECT"] = "datadog,tracecontext"

from ddtrace import tracer, patch_all
patch_all()          # requests, httpx, grpcio, kafka: each injects on the outbound call

# what travels on an outbound request:
#   x-datadog-trace-id: 1234567890123456789
#   x-datadog-parent-id: 9876543210987654321
#   x-datadog-sampling-priority: 1
#   traceparent: 00-<32 hex trace id>-<16 hex span id>-01

# a proxy or gateway that drops unknown headers breaks the trace at that hop:
#   nginx: proxy_pass_request_headers on;   (and no allow-list that omits them)
#   envoy: the header allow-list must include x-datadog-* and traceparent
#
# and the check that proves it: one request, then search the trace id and count the
# services in the flame graph. a missing hop is a missing instrumentation, not a bug.''',
      'lang': 'python',
     },
     {
      'name': 'The service map, and what it tells you that a dashboard cannot',
      'body': 'The service map is built from traces, so it shows what actually called what, with request rate, error rate and latency on each edge, rather than what the architecture diagram claims. That is its value: the diagram is a plan, the map is the traffic, and the difference is usually a dependency nobody documented, a service calling a database directly that was supposed to go through an API, or an old version still receiving traffic. Two readings pay off. Upstream and downstream of a red node, because the node that turns red first is the cause and the ones above it are the symptom, which is the fastest way to avoid paging the wrong team. And the edge that appears only at certain times, such as a batch job that calls a service every hour, which is the sort of thing a static diagram never shows. The map is only as complete as the instrumentation, so a service with no APM is a gap in the map, and a gap looks like isolation rather than like missing data.',
      'code': r'''# the map is derived from spans: a service with no instrumentation is a hole in it
# so the first check is coverage, not the graph
curl -s "https://api.datadoghq.eu/api/v1/services" \
  -H "DD-API-KEY: $DD_API_KEY" -H "DD-APPLICATION-KEY: $DD_APP_KEY" | jq '.data[].attributes'

# and the query that finds traffic the diagram does not show: an edge with a caller
# that has no matching service definition
#   service_map: env:production
#   then filter the edge by peer.service:* where service:* is null

# reading it during an incident, in this order:
#   1. find the first node that went red, not the loudest one
#   2. follow the edge upstream: the callers are symptoms, the callee is the cause
#   3. check the edges that only appear at certain hours: batch jobs, cron, backfills
#
# a service missing from the map is not isolated; it is uninstrumented, and that
# looks exactly the same until you check the coverage.''',
      'lang': 'bash',
     },
     {
      'name': 'Security monitoring and CSPM: the same tags, a different consumer',
      'body': "Datadog's security products reuse the telemetry you already send, which is the reason they are worth considering and the reason they surprise people. Cloud security posture management reads your cloud account configuration and checks it against rules: a bucket that is public, a security group open to the world, a role with an inline wildcard policy. Cloud workload security watches runtime behaviour: a process spawned in a container that should not spawn processes, a shell opened in a web pod, a package that suddenly makes an outbound connection. Application security sits in the request path and looks for attack patterns. The practical points are the same as for the rest of the platform. The findings are only useful if they route to an owner, which means the same `service` and `team` tags have to be on the cloud resources as on the metrics. The signal-to-noise ratio depends on suppressing the rules that do not apply to you, which is configuration work, not a product feature. And the compliance frameworks are a mapping over findings, not a substitute for an audit.",
      'code': '''# a CSPM rule that is worth keeping on, and the suppression that makes it usable
# rule: S3 bucket allows public read
# finding: aws.s3.bucket.public_read on arn:aws:s3:::example-assets
#
# the resource needs the same tags as everything else, or nobody owns the finding:
#   tags:
#     service: assets
#     env: production
#     team: platform
#
# suppression for the one bucket that is a public CDN origin, with a reason and an
# expiry, rather than turning the rule off for the whole account:
#   rule_id: s3-bucket-public-read
#   resource: arn:aws:s3:::example-assets
#   reason: "public CDN origin, fronted by CloudFront with an OAC"
#   expires: 2027-03-01
#
# runtime workload security is the other half: a shell in a web container is a
# finding even when the request that caused it looks legitimate.
#   signal: process_exec { service:checkout } where process.name in ("sh", "bash", "curl")''',
      'lang': 'yaml',
     },
     {
      'name': 'Terraform provider and IaC: monitors as code, or they rot',
      'body': 'A monitor created in the UI has no review, no history and no owner, and it drifts the first time someone edits it during an incident. The Terraform provider makes monitors, dashboards, downtimes, SLOs and synthetics resources: a plan shows what would change, a pull request shows who changed the threshold and why, and a revert is a commit rather than a memory. Three practices make it work rather than become a second source of drift. Import the existing resources first, so the state matches reality and the next plan is not a wall of surprises. Keep the notification targets in variables per environment, so the same monitor definition pages the right team in staging and production. And review the plan for deletions specifically, because a monitor removed by a refactor is an alert nobody notices is gone until the incident it would have caught. The exception is the throwaway monitor someone makes to debug at 3am, and that is fine as long as it is deleted or imported afterwards.',
      'code': '''resource "datadog_monitor" "checkout_error_rate" {
  name    = "[checkout] error rate above 2% for 10m"
  type    = "metric alert"
  message = <<-EOT
    Checkout is failing more than 2% of requests.
    Runbook: https://runbooks.example.com/checkout-errors
    ${var.alert_channel}
  EOT

  query = "sum(last_10m):sum:http.requests{service:checkout,env:${var.env},status:5xx}.as_count() / sum:http.requests{service:checkout,env:${var.env}}.as_count() > 0.02"

  monitor_thresholds {
    critical = 0.02
    warning  = 0.01
  }

  notify_no_data    = true
  no_data_timeframe = 10
  renotify_interval = 30
  evaluation_delay  = 60

  tags = ["service:checkout", "env:${var.env}", "team:payments"]
}

variable "alert_channel" {
  type = string
}

variable "env" {
  type = string
}

# import what already exists before the first plan, or the plan is a surprise:
#   terraform import datadog_monitor.checkout_error_rate 60123456''',
      'lang': 'hcl',
     },
    ],
    'worked': [
     {
      'title': 'The bill that doubled with no change in traffic',
      'problem': "A company's Datadog bill goes from 9,000 to 17,500 dollars a month. Traffic is flat, hosts are flat, and nobody has enabled a new product. Finance asks for an explanation by Friday.",
      'steps': [
       {
        'text': 'Break the invoice down by meter, because the total tells you nothing actionable.',
        'code': '''# invoice lines: infra hosts flat, log ingestion +8%, custom metrics +340%
# so the growth is cardinality, not volume''',
        'lang': 'bash',
       },
       {
        'text': 'Find the metrics with the most distinct tag combinations.',
        'code': '''# Metrics summary, sorted by distinct tag combinations
# checkout.request.duration   41,000 combinations   (was 40)
# orders.placed                9,200 combinations''',
        'lang': 'bash',
       },
       {
        'text': 'Look at the tag set on the offender, where one new tag is almost always the cause.',
        'code': '''# the tag set includes: customer_id, session_id, cart_id
# a deploy added customer_id to the metric three weeks ago
# 12,000 customers x 3 channels x 4 regions = 144,000 combinations''',
        'lang': 'bash',
       },
       {
        'text': 'Remove the identifier from the metric, and put the per customer question where it belongs.',
        'code': '''# the metric keeps bounded tags only
statsd.histogram("checkout.request.duration", ms,
                 tags=["env:production", "service:checkout", "channel:web"])

# the per customer question is a log or a trace attribute, not a metric tag
# a metric answers "how are requests doing", not "how is customer 88213 doing"''',
        'lang': 'python',
       },
       {
        'text': 'Put a cardinality check in the monthly routine, so the next one is caught by a report rather than an invoice.',
        'code': '''# monthly: top 10 metrics by distinct tag combinations
# alert when a metric crosses 5,000 combinations without a change request''',
        'lang': 'bash',
       },
      ],
      'final': 'The growth traced to one identifier tag on a custom metric, removed, and a monthly cardinality review that makes the next one visible before finance sees it.',
     },
     {
      'title': 'The monitor that paged forty times for one incident',
      'problem': 'A database has a slow hour. The on call engineer receives forty pages in ten minutes, one per service that depends on it, and spends the first twenty minutes dismissing notifications instead of investigating.',
      'steps': [
       {
        'text': 'Count what fired and group by service, which shows one cause with many symptoms.',
        'code': '''# 40 alerts in 10 minutes: 38 were latency monitors on services
# 2 were the database's own monitors''',
        'lang': 'bash',
       },
       {
        'text': 'Group the notification by the thing that is broken rather than by the service that noticed.',
        'code': '''# monitor message with grouping, so one alert covers the affected services
{{#is_alert}}
Latency above threshold for {{service.name}} in {{env.name}}.
Impacted: {{group.name}}
{{/is_alert}}''',
        'lang': 'bash',
       },
       {
        'text': 'Add a composite monitor, so a service alert that coincides with a dependency alert does not page separately.',
        'code': '''resource "datadog_monitor" "checkout_latency_own" {
  name  = "Checkout latency high (not explained by the database)"
  type  = "composite"
  query = "a && !b"
  # a: checkout latency high   b: database latency high
}''',
        'lang': 'hcl',
       },
       {
        'text': 'Route by severity, so a page reaches a person and an informational alert reaches a channel.',
        'code': '''# @pagerduty for severity:page monitors
# @slack-... for anything that can wait for the morning
# and a maintenance window for the dependency while it is being fixed''',
        'lang': 'bash',
       },
       {
        'text': 'Check the next incident, because the number that matters is pages per incident, not monitors configured.',
        'code': '''# before: 40 pages for one database incident
# after: 1 page, 4 informational notifications in the channel''',
        'lang': 'bash',
       },
      ],
      'final': 'A dependency alert distinguished from its symptoms by a composite monitor, notification grouping, and routing that separates a page from a channel message.',
     },
     {
      'title': 'The slow request that was never traced',
      'problem': 'A customer reports a checkout that took eleven seconds. The team searches APM for the request and cannot find it, because the trace was not sampled. The support ticket has a timestamp and nothing else.',
      'steps': [
       {
        'text': 'Confirm the sampling rate, which explains why most traces are absent.',
        'code': '''# DD_TRACE_SAMPLE_RATE=0.01
# at 1 percent, an eleven second request is almost certainly not in the sample''',
        'lang': 'bash',
       },
       {
        'text': 'Keep all errors and all slow traces with retention filters, which is what the controls exist for.',
        'code': '''# retention filter: keep 100 percent of traces with
#   status:error            and     duration > 2000ms
# plus a 10 percent sample of the rest, for the general picture''',
        'lang': 'bash',
       },
       {
        'text': 'Make the request findable from the other signals, since the trace may still not exist for a past request.',
        'code': '''# the log line for the same request carries the trace id
{"ts":"...","level":"warn","service":"checkout","trace_id":"4bf92f35","msg":"slow charge"}
# and the support ticket's timestamp narrows the log search to one minute''',
        'lang': 'bash',
       },
       {
        'text': 'Put the identifiers in the ticket workflow, so support can hand over something searchable.',
        'code': '''# ticket template asks for: timestamp with timezone, customer id, endpoint
# support tooling links to the log search for that minute and service''',
        'lang': 'bash',
       },
       {
        'text': 'Measure the coverage after the change, which is the number that says whether the next report is diagnosable.',
        'code': '''# traces kept: 100% of errors, 100% of >2s, 10% of the rest
# coverage of reported slow requests: 100% (they are all over 2s)''',
        'lang': 'bash',
       },
      ],
      'final': 'A one percent head sample replaced with retention filters that keep every error and every slow trace, and a support template that hands over something searchable.',
     },
     {
      'title': 'The log line with a card number in it',
      'problem': 'A security review finds full card numbers in application logs, which are being forwarded to a third party observability platform. The finding is serious, and the fix has to be retroactive as well as forward looking.',
      'steps': [
       {
        'text': 'Find the source, which is usually one logger writing a request body.',
        'code': '''# logs where a card-like pattern appears
service:checkout "card_number"     # 1.2M lines in 30 days''',
        'lang': 'bash',
       },
       {
        'text': 'Stop the ingestion first, because every minute adds more of the same data to a third party.',
        'code': """# agent side: exclude the field before it leaves the host
logs:
  - type: file
    path: /var/log/checkout/*.log
    processing_rules:
      - type: exclude_at_match
        name: card_numbers
        pattern: '"card_number":"[0-9]{12,19}"' """,
        'lang': 'yaml',
       },
       {
        'text': 'Fix the logger, so the value never reaches a log file in the first place.',
        'code': '''# redact at the source, with a test that asserts it
SAFE_FIELDS = {"card_last4", "amount", "currency"}
def safe(payload): return {k: v for k, v in payload.items() if k in SAFE_FIELDS}''',
        'lang': 'python',
       },
       {
        'text': 'Purge and confirm, because a forward looking fix does not remove what is already indexed.',
        'code': '''# request deletion of the affected index range from the vendor
# then verify with the same search that returned 1.2M lines: 0 results''',
        'lang': 'bash',
       },
       {
        'text': 'Add the check that catches the next one, in the pipeline rather than in a review.',
        'code': '''# a log monitor on a pattern for card-like numbers, alerting to security
# so a new logger shipping one is an alert within minutes''',
        'lang': 'bash',
       },
      ],
      'final': 'Ingestion stopped at the agent, the logger redacted at the source, the indexed data purged and verified, and a pattern monitor that catches the next one in minutes.',
     },
    ],
    'mistakes': [
     {
      'title': 'Putting an identifier in a custom metric tag',
      'wrong': 'statsd.increment("orders.placed", tags=["customer_id:" + cid])',
      'right': 'statsd.increment("orders.placed", tags=["env:prod", "channel:web"])',
      'why': 'Custom metrics are billed by distinct metric and tag combinations, so an identifier tag multiplies the cost by the number of values and grows forever. It is also useless as a metric: a query that groups by customer is a query about one customer, which belongs in a log or a trace. You find it as a custom metrics line on the invoice that grew without a traffic change. Keep metric tags bounded, and put identifiers where the storage is built for them.',
     },
     {
      'title': 'Creating monitors in the UI and never reviewing them',
      'wrong': '# a monitor created during an incident, with a threshold nobody remembers setting',
      'right': '# monitors as code, reviewed, with a runbook in the message',
      'why': 'Monitors are cheap to create, so they accumulate: overlapping thresholds, duplicate coverage, and alerts nobody can explain. The one that fires at 03:00 has no runbook and no owner, and the team learns to ignore the channel. You find it as a firing count that dwarfs the number of incidents. Keep monitors in code with an owner, a runbook link and a message that says what to do, and delete the ones that have never been acted on.',
     },
     {
      'title': 'Sending every log line because storage is cheap',
      'wrong': '# the agent forwards every file it finds, including health checks and debug',
      'right': '# exclusion filters for health checks and debug, and indexing only what is queried',
      'why': 'Log ingestion is billed per gigabyte and indexing is billed again, so the noisiest source is usually the largest line on the invoice: health check logs, debug lines in a hot loop, a request body logged in full. The data is also unusable, because searching it costs the same as storing it. You find it as a log volume chart dominated by one service. Exclude what nobody will query, structure what you keep, and index the fields you actually filter on.',
     },
     {
      'title': 'Turning on APM at full sampling and never touching retention',
      'wrong': '# 100 percent of spans kept, no retention filters',
      'right': '# head sample at 10 percent, retention filters keeping all errors and slow traces',
      'why': 'Spans are the largest data volume in most accounts, and a hundred percent of them is a bill that grows with traffic for data almost nobody reads. But sampling everything at one percent loses exactly the traces people ask about, which are the errors and the slow ones. You find it as either a bill line or a support ticket you cannot answer. Sample the baseline low and keep the interesting traces at full fidelity.',
     },
     {
      'title': 'Configuring the platform by clicking',
      'wrong': '# dashboards, monitors and pipelines built in the UI, in one account',
      'right': '# monitors and dashboards in terraform, pipelines in code, reviewed',
      'why': 'Anything configured by clicking exists in one account with no review and no way to recreate it, so a second environment is a copy that drifts and an accidental deletion is unrecoverable. The same argument as infrastructure as code, and the same failure: the configuration that pages someone at 03:00 has no history. You find it as a monitor nobody can explain and a rebuild that takes a week. Keep monitors and dashboards in terraform or the API, reviewed like code.',
     },
    ],
    'interview': [
     {
      'q': 'What are the three parts of Datadog, and which one do you operate?',
      'a': 'The agent on each host or container, the hosted platform of services, and the bill. You operate the agent, and it decides what the platform receives and how it is tagged, which is why a tagging mistake is a cost and a query problem rather than a cosmetic one.',
     },
     {
      'q': 'What do you get before writing any instrumentation?',
      'a': 'Host metrics from the agent, plus whatever the integrations collect: Postgres connections, JVM heap, nginx upstream latency, container restarts. That baseline answers most production questions. The catch is the collection interval, which averages away a short spike, so the same incident can look calm here and obvious in a local log.',
     },
     {
      'q': 'A monitor fires every night at 3am and nobody acts. What do you change?',
      'a': 'Either the monitor or the rotation. If the condition is real but harmless, it should not page: make it a ticket, widen the window, or make it composite with a condition that means someone is affected. If it fires and is acknowledged without action, it is training the rotation to ignore the pager, which is worse than deleting it.',
     },
     {
      'q': 'How do you stop one outage from producing forty pages?',
      'a': 'Composites. A service monitor fires only when its dependency is not already alerting, so the database team is paged once instead of every team above it. Keep the tree one level deep, name it after the symptom, and test it by forcing an underlying monitor into alert.',
     },
     {
      'q': 'How do you decide what a span is?',
      'a': 'A span is a unit you would optimise: an HTTP handler, a database call, a cache call, an outbound request. Anything finer is noise, anything coarser hides where the time went. And every span carries service, resource, env and version, because version is what answers "did the deploy cause this".',
     },
     {
      'q': 'Head-based or tail-based sampling?',
      'a': 'Head-based is cheap and gives a consistent picture but drops the rare slow trace, because the decision is made before the request finishes. Tail-based keeps the interesting traces, including the errors and the slow ones, and costs more to run because the decision happens after all the spans are in.',
     },
     {
      'q': 'A trace stops at one service. What is wrong?',
      'a': 'Either the outbound client was not instrumented, so a new trace id was created, or the header was dropped by a proxy or a header allow-list, or the service received the context and started a new root anyway. The check is one request, then search the trace id and count the services in the flame graph.',
     },
     {
      'q': 'How do you keep logs from becoming the biggest line on the invoice?',
      'a': 'Filter at the agent: exclude health checks and debug lines, mask tokens, and send verbose logs to an archive rather than an index. Then set retention per index rather than globally. The classic mistake is a debug line that prints a request body from every pod and is indexed for thirty days.',
     },
     {
      'q': 'Why is a request id in a metric tag a bug?',
      'a': 'Because the billing unit is the series, which is the metric name times the distinct combination of tag values. A request id makes one series per request, and the invoice follows. High-cardinality values belong in traces and logs, where the cost model expects them; metric tags should be a bounded set you can enumerate.',
     },
     {
      'q': 'When would you use an anomaly monitor instead of a threshold?',
      'a': 'When the metric has a real daily or weekly shape, such as traffic or signups, so a static threshold either pages every night or misses the drop. Direction matters: below for a traffic drop, above for errors. It needs enough history and a band tuned against a known incident, and a threshold stays the right answer for anything with a genuine fixed limit.',
     },
     {
      'q': 'What does an outlier monitor add over a group-by threshold?',
      'a': 'It compares each group against its peers at the same moment, so one bad pod among twenty healthy ones shows up even though the aggregate looks fine. A threshold on the group-by average hides exactly that case.',
     },
     {
      'q': 'How do you silence alerts during a deploy without muting them forever?',
      'a': 'A downtime scoped by tag rather than by monitor, created by the pipeline for the deploy window, so one call covers every monitor for that service and the end time is automatic. Muting monitor by monitor is how a deploy becomes a list someone forgets to reverse.',
     },
     {
      'q': 'What does the service map give you that a dashboard cannot?',
      'a': 'What actually called what, from the traces, with rate, errors and latency per edge. So it shows the undocumented dependency, the service calling a database directly, and the old version still taking traffic. Read it upstream and downstream: the first node that goes red is the cause, the ones above it are symptoms.',
     },
     {
      'q': 'What is the difference between CSPM and workload security?',
      'a': 'CSPM reads your cloud configuration and checks it against rules, such as a public bucket or a security group open to the world, so it finds misconfiguration before it is exploited. Workload security watches runtime behaviour, such as a shell spawned in a web container, so it finds the exploitation. Both are only useful if the finding routes to an owner, which means the same tags on the cloud resources.',
     },
     {
      'q': 'Why put monitors in Terraform?',
      'a': 'So a threshold change is reviewable and revertible, and so a monitor deleted by a refactor is visible in the plan. Import the existing ones first, keep notification targets in per-environment variables, and read the plan for deletions specifically, because a missing alert is invisible until the incident it would have caught.',
     },
    ],
    'practice': [
     {
      'task': "Design and apply a tag schema across one service's metrics, logs and traces.",
      'good': 'A written list of tags with bounded values and the question each one answers. The same tags on the agent config, the log lines and the span attributes. A dashboard and a monitor scoped by them. And the evidence: one query that works identically against all three signals because the tags match.',
     },
     {
      'task': 'Cut a Datadog bill by a quarter without losing a signal anyone uses.',
      'good': 'A breakdown by meter, the specific cause per meter, and the fix per cause: a high cardinality tag dropped, a noisy log source excluded, a trace sample lowered with retention filters keeping errors and slow traces. The list of what was queried before the change, and a check that every query still works after it.',
     },
     {
      'task': 'Move a set of monitors into code and delete the ones that never fired usefully.',
      'good': 'Monitors defined in terraform with a name, an owner tag, a runbook link and a severity. The firing history for each, with the ones that were never acted on deleted rather than ported. And a pipeline that applies the changes on merge, so a monitor edited in the UI is reverted.',
     },
    ],
    'next': [
     [
      'Datadog documentation: the agent and its configuration',
      'https://docs.datadoghq.com/agent/configuration/agent-configuration-files/',
     ],
     [
      'Datadog documentation: tagging best practices',
      'https://docs.datadoghq.com/getting_started/tagging/',
     ],
     [
      'Datadog documentation: monitors, composite monitors and notification routing',
      'https://docs.datadoghq.com/monitors/types/',
     ],
     [
      'Datadog documentation: custom metrics and cardinality',
      'https://docs.datadoghq.com/account_management/billing/custom_metrics/',
     ],
    ],
}
