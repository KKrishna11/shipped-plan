# -*- coding: utf-8 -*-
"""Deep page: Prometheus."""

from diagrams import chain, steps

PAGE = {
 "title": "Prometheus",
 "standfirst": "Prometheus asks every service for its numbers on a schedule and stores the answers as time series. It is not a logging system and it is not a general database. It is a system for one question, asked continuously: is this thing behaving the way it should, right now, compared to before?",
 "what": {
  "plain": "Prometheus is a server that scrapes HTTP endpoints on a schedule, stores what it gets as time series, evaluates rules against them, and answers queries in PromQL. A time series is a metric name plus a set of labels plus a stream of values with timestamps. Applications and exporters expose those numbers on a /metrics endpoint. Alerting rules turn queries into alerts, which go to Alertmanager, which decides who to tell and how often. Grafana usually draws the graphs, and Prometheus answers the queries behind them.",
  "picture": "A checkout service starts returning errors for two percent of requests. The dashboard shows the rate climbing, an alert fires on the error ratio rather than on a single request, and the graph shows it began when a deploy finished. Nobody logged into a server. That sequence, from symptom to signal to cause, is what the whole system exists for, and every one of those steps is a query someone had to write down before the incident.",
  "aside": "The mental model: Prometheus is a metrics system, which means it is built for aggregates over time, not for individual events. The moment you want to know about one request, or one customer, you are in the wrong system and you will pay for it in cardinality.",
 },
 "why": {
  "problem": "A running system produces more numbers than a person can watch, and the numbers that matter are rarely the ones a single server knows about: request rate, error ratio, latency at the 99th percentile, queue depth, how full the disk will be in six hours. Those are aggregates over time and across instances, and they need a place to live that can answer 'now compared to an hour ago' cheaply. Prometheus exists because a general purpose database is the wrong shape for that, and because pull based scraping with a simple text format is something any service can expose in ten lines.",
  "before": "Before metrics systems, monitoring was a check that a host answered ping, plus a graph of CPU drawn by a tool that stored one number per host per five minutes. It could tell you a machine was up and roughly how busy it was. It could not tell you that the error ratio for one endpoint had tripled, because it had no notion of a label, and it could not alert on a rate, because it had no query language. The change was treating measurements as labelled series with a query language over them.",
  "aside": "In an interview, the questions that matter are about cardinality and about alert design. Anyone can install Prometheus. The person who can explain why a user id must never be a label, or why you alert on the symptom rather than the cause, has actually run it.",
 },
 "concepts": [
  {"name": "The pull model: what Prometheus scrapes, and why it is not an agent",
   "body": "Prometheus is configured with targets, and it fetches /metrics from each one every fifteen seconds by default. The service does not push; it exposes, and Prometheus decides who to ask and how often. That inversion has consequences worth knowing. A target that is down is a scrape failure, which is itself a signal, so you find out about a dead instance without it having to tell you. Service discovery replaces a list of hosts, so targets come from Kubernetes, Consul or a cloud API. And short lived jobs, which cannot be scraped because they are gone before the next interval, are the case the pull model does not cover: they push to a Pushgateway, which is a workaround with sharp edges rather than a feature.",
   "code": r'''# prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: node
    static_configs:
      - targets: ['node1:9100', 'node2:9100']

  - job_name: checkout
    kubernetes_sd_configs:
      - role: pod
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: "true"

# the signal that comes free: a target that stops answering
# up{job="checkout"} == 0''',
   "lang": "yaml"},
  {"name": "The data model: a metric name, a set of labels, and the cardinality bill",
   "body": "Every series is identified by a metric name and a set of label pairs, and every distinct combination is a separate series with its own storage and its own memory cost. That is the whole model, and it is where the bills come from. A label with ten values multiplies the series count by ten; a label with a user id multiplies it by the number of users, which is how a cluster falls over on a Tuesday. The rule that keeps a Prometheus healthy: labels describe dimensions you would aggregate by, such as service, instance, status code and method, and never identifiers or free text. And keep the metric name for what is measured, with the unit in the name, because `request_duration_seconds` answers a question that `request_duration` does not.",
   "code": r'''# good: four labels, a bounded number of series
http_requests_total{service="checkout", method="POST", status="500", instance="10.0.1.7:8080"}

# the same metric, ruined by one label
http_requests_total{user_id="88213"}          # one series per user, so one per user in the world
# 40k users x 4 methods x 6 statuses = ~1M series for one metric

# measure the damage, which is a query about the series themselves
prometheus_tsdb_head_series                      # current series in memory
count by (__name__)({__name__=~".+"})            # series per metric name''',
   "lang": "promql"},
  {"name": "PromQL: rate, increase and the counters that reset",
   "body": "PromQL is a query language over series, and the four functions that do most of the work are rate, increase, sum and histogram_quantile. A counter only goes up, so the useful question is not its value but its rate, and rate() needs at least two samples inside the window to answer. That is why `rate(x[1m])` with a fifteen second scrape interval returns almost nothing useful and `rate(x[5m])` does. A process restart resets the counter to zero, and rate handles that correctly by treating a decrease as a reset, which is one of the few places the implementation detail matters to the answer. Percentiles come from histograms, and a histogram is a set of bucket counters, so the accuracy of a p99 is the accuracy of the buckets you chose.",
   "code": r'''# requests per second over five minutes, per service
sum by (service) (rate(http_requests_total[5m]))

# error ratio, which is the number worth alerting on
sum(rate(http_requests_total{status=~"5.."}[5m]))
  / sum(rate(http_requests_total[5m]))

# p99 latency from a histogram: the buckets decide the accuracy
histogram_quantile(0.99,
  sum by (le, service) (rate(http_request_duration_seconds_bucket[5m])))

# a counter that resets: rate() handles it, a raw subtraction does not
# increase(x[1h]) counts the increase across the window, resets included''',
   "lang": "promql"},
  {"name": "Alerting rules and Alertmanager: symptoms, not causes",
   "body": "A rule is a PromQL expression with a duration and a severity: if the expression is true for that long, an alert fires. The design question is what to alert on, and the answer that survives contact with a real on call rotation is symptoms: the error ratio is high, the latency is above the objective, the queue is not draining. Alerts on causes, such as CPU above eighty percent, fire constantly and are usually not the thing that is actually broken. Alertmanager then handles routing, grouping and silencing, which is what stops one broken dependency from producing forty pages. The two failure modes are an alert that never fires because the threshold was set from a graph of normal traffic, and an alert that fires constantly so the team learns to ignore it.",
   "code": r'''# rules.yml
groups:
  - name: checkout
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            / sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 10m
        labels: { severity: page }
        annotations:
          summary: "checkout error ratio {{ $value | humanizePercentage }} over 2%"

      - alert: TargetDown
        expr: up{job="checkout"} == 0
        for: 5m
        labels: { severity: ticket }''',
   "lang": "yaml"},
  {"name": "Exporters and instrumentation: getting numbers out of things",
   "body": "An exporter is a small process that reads something that does not speak Prometheus and exposes it on /metrics: node_exporter for a Linux host, postgres_exporter for a database, blackbox_exporter for a probe from outside. Instrumentation is the other direction: your own service counts and measures what it does, and exposes the result. The difference matters because an exporter can only report what the thing underneath already knows, and most applications know almost nothing. A service that exposes only the metrics a framework gives it has request counts and nothing about its own domain: orders placed, payments declined, queue lag. Those are the numbers the business asks about at 03:00, and they have to be added deliberately, with a name, a type and a bounded set of labels.",
   "code": r'''# an exporter for a host: nothing to change on the host
# node_exporter --web.listen-address=:9100
node_filesystem_avail_bytes{mountpoint="/"} / node_filesystem_size_bytes{mountpoint="/"}

# instrumentation in the service, with the label set decided up front
from prometheus_client import Counter, Histogram, start_http_server

orders = Counter("orders_placed_total", "orders placed", ["channel"])
pay_decline = Counter("payment_declines_total", "declined payments", ["reason"])
latency = Histogram("checkout_duration_seconds", "checkout latency",
                    buckets=[.05, .1, .25, .5, 1, 2.5, 5])

@latency.time()
def checkout(channel):
    orders.labels(channel=channel).inc()
    time.sleep(0.02)''',
   "lang": "python"},
  {"name": "Recording rules and query cost: the queries that take down Prometheus",
   "body": "A query that is fine once is not fine on a dashboard that forty people refresh every thirty seconds, and a query over a month of raw series can be expensive enough to make Prometheus unresponsive for everyone. Recording rules exist for this: a rule evaluates an expression on a schedule and stores the result as a new series, so a heavy aggregation becomes a cheap lookup. The cost model is worth knowing because it decides the design: the number of series scanned is the dominant term, so a query that touches every series for a month is the one that hurts, and a query with a matcher that narrows to one service is cheap. Where the long term picture is needed, the answer is usually remote write to a store built for it rather than keeping a year of raw samples in Prometheus.",
   "code": r'''# recording rule: pay the cost once, on a schedule, not per dashboard refresh
groups:
  - name: recording
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))
      - record: job:request_duration_seconds:p99_5m
        expr: histogram_quantile(0.99,
                sum by (job, le) (rate(http_request_duration_seconds_bucket[5m])))

# the query that hurts: every series, a month of raw samples
# sum(rate(http_requests_total[30d]))          <- do not do this on a dashboard

# what to look at when Prometheus is slow
prometheus_engine_query_duration_seconds
prometheus_tsdb_head_series''',
   "lang": "yaml"},
  {"name": "Storage and retention: what a time series database keeps",
   "body": "Prometheus stores samples in blocks on local disk, with a default retention of fifteen days, and its storage engine is designed for append and range scans rather than for updates. That design is why it is fast for its workload and why it is not a long term archive: a year of retention on a busy cluster is a disk problem, and losing the local volume loses the history. The pattern that works is a short local retention for queries and alerts, plus remote write to a longer term store that keeps the same series, which is where the dashboards that look back a year read from. Retention is also a cost decision: samples per second times retention is the disk, and the number of series is what decides whether the process fits in memory at all.",
   "code": r'''# local retention, deliberately short
prometheus \
  --storage.tsdb.retention.time=15d \
  --storage.tsdb.retention.size=50GB \
  --config.file=/etc/prometheus/prometheus.yml

# and a long term store for the year of history
remote_write:
  - url: https://metrics.example.com/api/v1/write
    queue_config: { max_samples_per_send: 5000 }

# the capacity arithmetic that decides the disk
# 400k series x 1 sample / 15s x 15 days = ~34 billion samples
# which is why cardinality is the first thing to fix, not the retention''',
   "lang": "yaml"},
  {"name": "Prometheus with Grafana, and where metrics stop being enough",
   "body": "Prometheus answers queries and Grafana draws them, which is a good split: the metrics system owns the data and the alerting rules, the dashboard tool owns the presentation and the audience. The limit of the whole arrangement is that metrics are aggregates by design, so they can tell you the error ratio doubled but not which request failed or what the stack trace said. That is the moment to reach for logs and traces, and the mature setup correlates the three rather than replacing one with another: an exemplar on a latency histogram points at a trace, a trace id in a log line points at a request, and a dashboard links the three. Prometheus stays the system that says something is wrong, which is the job it is good at.",
   "code": r'''# Grafana: one panel, one query, no data source in the dashboard's logic
sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
  / sum by (service) (rate(http_requests_total[5m]))

# the correlation that saves the incident: exemplars link a bucket to a trace
# histogram buckets carry trace ids, and Grafana renders them on the panel

# the division of labour, written down
# metrics: is something wrong, and since when      -> Prometheus
# logs:    what exactly happened in this request   -> Loki or a log store
# traces:  where the time went across services     -> Tempo, Jaeger''',
   "lang": "promql"},
 ],
 "worked": [
  {"title": "The Prometheus that ran out of memory on a Tuesday",
   "problem": "A Prometheus server with 16 GB of RAM was stable for a year. One Tuesday it starts restarting every twenty minutes, and the graphs have gaps. Nothing changed in the monitoring configuration, and the services are fine.",
   "steps": [
    {"text": "Look at the series count first, because memory in Prometheus is mostly series.",
     "code": r'''prometheus_tsdb_head_series
# 1,840,000  (it was 210,000 last month)''',
     "lang": "promql"},
    {"text": "Find the metric that grew, which is a query about the series rather than the data.",
     "code": r'''topk(5, count by (__name__)({__name__=~".+"}))
# http_requests_total           1,510,000
# http_request_duration_seconds_bucket   290,000''',
     "lang": "promql"},
    {"text": "Look at the label set on the offender, where one new label is almost always the cause.",
     "code": r'''count by (__name__, user_id) ({__name__="http_requests_total"}) > 0
# a user_id label was added by an instrumentation change two weeks ago
# 38,000 users x 4 methods x 10 statuses = 1.5M series for one metric''',
     "lang": "promql"},
    {"text": "Drop the label at scrape time, so the fix does not depend on a deploy of the service.",
     "code": r'''scrape_configs:
  - job_name: checkout
    metric_relabel_configs:
      - action: labeldrop
        regex: user_id
      - action: drop
        source_labels: [__name__]
        regex: 'debug_.*' ''',
     "lang": "yaml"},
    {"text": "Put a series budget on the cluster, so the next explosion is caught by a rule rather than by an outage.",
     "code": r'''- alert: PrometheusSeriesGrowing
  expr: prometheus_tsdb_head_series > 800000
  for: 30m
  labels: { severity: ticket }
  annotations:
    summary: "{{ $value }} series, budget is 800k"''',
     "lang": "yaml"}],
   "final": "A user_id label found by counting series per metric, dropped at scrape time with a relabel rule, and a series budget alert that makes the next explosion visible before it is an outage."},
  {"title": "The alert that fired every night at 02:00 and nobody read",
   "problem": "A team has forty alerts. Twenty-nine fire most nights, mostly CPU and disk warnings on batch hosts. The channel is muted, and a real outage is discovered by a customer. The on call rotation is exhausted and asking for the alerts to be deleted.",
   "steps": [
    {"text": "Count what actually fires, which turns an opinion into a list.",
     "code": r'''# from Alertmanager's API, the last 30 days
curl -s localhost:9093/api/v2/alerts | jq -r '.[].labels.alertname' | sort | uniq -c | sort -rn | head
# 412 HostHighCpu
# 388 DiskWillFillIn4Hours
#   3 CheckoutErrorRatioHigh''',
     "lang": "bash"},
    {"text": "Delete the alerts that describe a cause rather than a symptom, and keep the ones a person can act on.",
     "code": r'''# removed: HostHighCpu, DiskWillFillIn4Hours on batch hosts
# kept: CheckoutErrorRatioHigh, QueueNotDraining, TargetDown for customer paths''',
     "lang": "yaml"},
    {"text": "Write the alerts that describe what a customer experiences, with a threshold tied to the objective.",
     "code": r'''- alert: CheckoutErrorRatioHigh
  expr: |
    sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
      / sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
  for: 10m
  labels: { severity: page }

- alert: CheckoutLatencyBurn
  expr: |
    histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service="checkout"}[5m]))) > 1.5
  for: 10m
  labels: { severity: page }''',
     "lang": "yaml"},
    {"text": "Route by severity, so a page reaches a person and a ticket reaches a queue.",
     "code": r'''route:
  receiver: tickets
  routes:
    - matchers: [severity="page"]
      receiver: pager
      group_wait: 30s
      repeat_interval: 4h
inhibit_rules:
  - source_matchers: [alertname="TargetDown"]
    target_matchers: [severity="page"]''',
     "lang": "yaml"},
    {"text": "Check the result after a month, and be willing to delete an alert that has not fired and would not have helped.",
     "code": r'''# 3 alerts firing per week, all acted on
# one alert deleted because it fired once and the fix was unrelated''',
     "lang": "bash"}],
   "final": "A firing count that turned opinion into evidence, cause-based alerts deleted, symptom alerts tied to the objective, and routing that separates a page from a ticket."},
  {"title": "The dashboard query that took Prometheus down",
   "problem": "A new executive dashboard shows a thirty day trend for every service. It is opened by forty people each morning, and Prometheus becomes unresponsive at 09:00. The graphs the on call team needs during an incident stop loading.",
   "steps": [
    {"text": "Find the query, from the slow query log rather than from guessing.",
     "code": r'''# the query that hurts
sum(rate(http_requests_total[30d])) by (service)
# it scans every series for 30 days of raw samples, on every refresh''',
     "lang": "promql"},
    {"text": "Replace the raw range with a recording rule that is evaluated once on a schedule.",
     "code": r'''- record: service:http_requests:rate5m
  expr: sum by (service) (rate(http_requests_total[5m]))
  interval: 30s''',
     "lang": "yaml"},
    {"text": "Point the dashboard at the recorded series, which is a cheap lookup.",
     "code": r'''# the executive trend, now over a recorded series
avg_over_time(service:http_requests:rate5m[30d])''',
     "lang": "promql"},
    {"text": "Set a query timeout and a concurrency limit, so one dashboard cannot starve the incident graphs.",
     "code": r'''prometheus \
  --query.timeout=30s \
  --query.max-concurrency=12''',
     "lang": "bash"},
    {"text": "Check the effect on the metric that measures it, not on the wall clock.",
     "code": r'''prometheus_engine_query_duration_seconds{quantile="0.99"}
# 09:00 p99: 41s before, 0.4s after''',
     "lang": "promql"}],
   "final": "A thirty day raw range found in the query log, replaced by a recording rule and a cheap lookup, with query limits so a dashboard cannot take the incident graphs with it."},
  {"title": "The counter that looked flat after every deploy",
   "problem": "A service exposes a request counter. After every deploy the rate graph drops to zero for a few minutes, and an alert fires that says traffic has stopped. Traffic never stopped.",
   "steps": [
    {"text": "Look at the raw series, which shows the counter resetting to zero on restart.",
     "code": r'''http_requests_total{instance="10.0.1.7:8080"}
# 2026-12-20T10:00  1,204,331
# 2026-12-20T10:05  0          <- the deploy
# 2026-12-20T10:10  412''',
     "lang": "promql"},
    {"text": "Use rate rather than a subtraction, because rate treats a decrease as a reset.",
     "code": r'''# wrong: a raw difference goes negative, and the graph clips it to zero
# http_requests_total - http_requests_total offset 5m

# right: rate handles the reset and the counter type
sum(rate(http_requests_total[5m]))''',
     "lang": "promql"},
    {"text": "Check the window against the scrape interval, because a window with too few samples produces gaps.",
     "code": r'''# scrape interval 15s, so a 1m window has 4 samples: noisy but usable
# a 30s window has 2 samples: rate is defined, but the graph is spiky
# rule of thumb: a window of at least 4x the scrape interval''',
     "lang": "promql"},
    {"text": "Fix the alert so it measures traffic rather than the absence of a series.",
     "code": r'''- alert: TrafficStopped
  expr: sum(rate(http_requests_total[5m])) == 0
  for: 10m          # a deploy that resets counters does not last ten minutes''',
     "lang": "yaml"},
    {"text": "Make the counter's lifecycle explicit in the service, so restarts are visible as a separate signal.",
     "code": r'''# a counter that survives restarts is not a counter
# expose process_start_time_seconds and alert on the restart itself
changes(process_start_time_seconds[1h]) > 0''',
     "lang": "promql"}],
   "final": "A counter reset found in the raw series, rate used instead of a subtraction, a window sized to the scrape interval, and an alert that no longer mistakes a deploy for an outage."},
 ],
 "mistakes": [
  {"title": "Putting an identifier in a label",
   "wrong": r'''http_requests_total{user_id="88213", request_id="a1b2c3"}''',
   "right": r'''http_requests_total{service="checkout", method="POST", status="500"}''',
   "why": "Every distinct label combination is a separate time series with its own memory and storage, so a label with an unbounded set of values multiplies the series count by the number of values. A user id label on one metric can add a million series, and Prometheus will use all the memory it has and then restart. You find it as a series count that grew without a change in traffic, and as a process that dies every twenty minutes. Keep labels to bounded dimensions you would aggregate by, and put identifiers in logs and traces where they belong."},
  {"title": "Alerting on a cause instead of a symptom",
   "wrong": r'''- alert: HighCpu
  expr: node_cpu_usage > 0.8''',
   "right": r'''- alert: CheckoutErrorRatioHigh
  expr: sum(rate(http_requests_total{status=~"5.."}[5m])) / sum(rate(http_requests_total[5m])) > 0.02''',
   "why": "CPU above eighty percent is often normal, and an outage can happen at forty percent, so a cause-based alert both fires when nothing is wrong and stays quiet when something is. The result is a channel everyone mutes, which is worse than having no alert at all. You find it as an alert that fires nightly and an incident nobody was paged for. Alert on what a customer experiences, tie the threshold to an objective, and keep cause-based graphs on a dashboard rather than in a pager."},
  {"title": "Using a rate window shorter than the scrape interval",
   "wrong": r'''rate(http_requests_total[30s])       # with a 15s scrape, that is two points''',
   "right": r'''rate(http_requests_total[5m])        # 20 points, stable and still responsive''',
   "why": "rate needs at least two samples in the window, and with only two the result is extremely sensitive to jitter in when the scrape landed, so the graph looks like noise and the alert flaps. You find it as a graph with spikes that do not correspond to anything real. Use a window of at least four scrape intervals, and keep the window consistent across a dashboard so two panels do not disagree about the same number."},
  {"title": "Keeping a year of raw samples in Prometheus",
   "wrong": r'''--storage.tsdb.retention.time=365d''',
   "right": r'''--storage.tsdb.retention.time=15d
remote_write: [{ url: https://metrics.example.com/api/v1/write }]''',
   "why": "Prometheus is built for recent data: its queries, its compaction and its memory model all assume a short retention, and a year of raw samples on a busy cluster is a disk and memory problem that gets worse as it fills. You find it as a volume that grows until the process cannot open its own blocks. Keep local retention short for alerts and recent queries, and write the long term history to a store built for it."},
  {"title": "Comparing counters instead of rates",
   "wrong": r'''http_requests_total - http_requests_total offset 1h''',
   "right": r'''increase(http_requests_total[1h])''',
   "why": "A counter resets when a process restarts, so a subtraction across a restart is negative and a graph clips it to zero, which looks exactly like a service that stopped receiving traffic. increase and rate handle resets by treating a decrease as a restart, which is why they exist. You find it as a flat graph after every deploy. Use the functions for the metric type, and check the metric type in the exporter before writing the query."},
 ],
 "interview": [
  {"q": "Why does Prometheus pull instead of receiving pushes?",
   "a": "Because pulling makes the target's liveness part of the measurement. If a scrape fails, the up metric goes to zero and you know the instance is gone without it having to report its own death. It also puts the schedule and the target list under one control plane, so service discovery decides what is monitored rather than every service deciding for itself. The cost is that short lived jobs cannot be scraped, since they are gone before the next interval, which is what the Pushgateway exists for, and it is a workaround rather than a feature."},
  {"q": "What is cardinality and why does it decide whether Prometheus survives?",
   "a": "Cardinality is the number of distinct series, which is the product of the distinct values of every label on a metric. Each series costs memory in the head block and space on disk, so an unbounded label multiplies the whole thing. A user id on a request metric turns four series per instance into forty thousand, and a cluster that was comfortable at 200,000 series is out of memory at two million. So labels stay bounded: service, method, status, instance. Identifiers go in logs and traces, where a high cardinality field is normal and the storage is built for it."},
  {"q": "How do you write an alert that people do not mute?",
   "a": "Alert on a symptom a customer would notice, with a threshold tied to an objective, and a duration long enough that a blip does not page anyone. Error ratio over the objective, latency burning the budget, a queue that is not draining. Then route by severity so only the things that need a human at 03:00 reach a pager, and everything else becomes a ticket. And review the firing history, because an alert that fires nightly and is never acted on is teaching the team to ignore the channel, which is worse than no alert."},
  {"q": "A query on a dashboard makes Prometheus slow for everyone. What do you do?",
   "a": "Find it in the query log rather than guessing, then look at the range and the matcher: a thirty day rate over every series is the usual culprit, because the cost scales with series times samples scanned. The fix is a recording rule that evaluates the expression once on a schedule, and a dashboard that reads the recorded series. Then the guardrails: a query timeout and a concurrency limit, so one expensive dashboard cannot starve the queries the on call engineer needs during an incident."},
  {"q": "What is the difference between a counter, a gauge and a histogram, and why does it matter for queries?",
   "a": "A counter only goes up and resets on restart, so the useful query is rate or increase, and a raw difference is wrong across a restart. A gauge goes up and down, so it is queried directly or averaged. A histogram is a set of bucket counters plus a sum and a count, so percentiles come from histogram_quantile over the buckets, and the accuracy of the p99 is the accuracy of the bucket boundaries you chose. Using the wrong function for the type is the most common query bug, and it produces a graph that looks plausible and is meaningless."},
  {"q": "How do you monitor something that does not expose Prometheus metrics?",
   "a": "With an exporter, which is a small process that reads whatever the thing does expose and translates it: node_exporter for a host, postgres_exporter for a database, blackbox_exporter for probing from outside. That covers infrastructure. It does not cover the domain: an exporter can only report what the system underneath knows, and most applications know nothing about orders placed or payments declined. Those have to be instrumented in the service, with the label set decided in advance, because adding a label later is a cardinality decision and not a code change."},
  {"q": "How much history do you keep in Prometheus and where does the rest go?",
   "a": "Fifteen days locally is a sensible default: enough for the alerts, the incident review and the week over week comparison, and short enough that the disk and the memory are predictable. Anything longer goes to a remote write target built for long retention, and the dashboards that look back a year read from there. The arithmetic that decides it is series times sample rate times retention, and the first thing to fix when that number is too big is the cardinality, not the retention."},
  {"q": "How do you decide what to instrument in a service?",
   "a": "From the questions someone will ask at 03:00 and the ones the business asks on Monday. The four that are almost always right: request rate, error rate, latency as a histogram, and saturation of whatever the service waits on. Then the domain counters that represent work done, because those are what correlate an outage with a business impact. The label set is the design decision, and it is made once: bounded dimensions, no identifiers, and the unit in the metric name."},
  {"q": "What would make you reach for logs or traces instead of metrics?",
   "a": "When the question is about one request rather than a population. Metrics can tell you the error ratio doubled and when it started; they cannot tell you which request failed or where the time went across five services. So the division is: metrics say something is wrong, traces say where, logs say what. The mature setup correlates them rather than replacing one, with exemplars on histograms pointing at traces and trace ids in log lines, so an investigation is a click rather than a search."},
  {"q": "Design monitoring for a checkout path across six services.",
   "a": "Instrument each service with the same four signals and the same label names, so a query works across all of them: service, method, status, version. Expose histograms with buckets chosen around the objective, not the defaults, because the p99 is only as good as the buckets. Write symptom alerts on the customer facing path: error ratio above the objective for ten minutes, latency burning the budget, and a drop in successful checkouts, which catches the case where the service is up and doing nothing. Put a recording rule in front of every dashboard query that aggregates across services. Then correlate: exemplars to traces for the failing request, and a dashboard that links the three. And a series budget alert, because the first thing that breaks a metrics system is its own cardinality."},
 ],
 "practice": [
  {"task": "Instrument a small service and write the four signals.",
   "good": "A counter for requests with bounded labels, a histogram for latency with buckets around the objective, a gauge for whatever the service waits on, and a domain counter for work done. An endpoint that exposes them. And the proof: a query for each signal returning something meaningful, plus a note of the series count the service adds."},
  {"task": "Write two alerts for one service, one that pages and one that does not.",
   "good": "A symptom alert with a threshold tied to an objective, a duration that survives a blip, and a runbook link in the annotation. A cause or capacity alert routed to a ticket queue. And the evidence that they work: a deliberate failure that fires the page, and a normal busy period that does not."},
  {"task": "Take a slow dashboard query and make it cheap without changing what it shows.",
   "good": "The query before and after, with the range and matcher change named. A recording rule with its evaluation interval, and a dashboard reading the recorded series. The p99 query duration from Prometheus itself before and after, and a query timeout and concurrency limit configured."},
 ],
 "next": [
  ["Prometheus documentation: configuration, scraping and relabelling", "https://prometheus.io/docs/prometheus/latest/configuration/configuration/"],
  ["Prometheus documentation: querying basics and PromQL functions", "https://prometheus.io/docs/prometheus/latest/querying/basics/"],
  ["Prometheus documentation: alerting rules and Alertmanager", "https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/"],
  ["Prometheus documentation: storage, retention and remote write", "https://prometheus.io/docs/prometheus/latest/storage/"],
 ],
}
COMPANY = [{
 "title": "A Kubernetes platform with 400 services and one Prometheus",
 "context": "A platform team runs 400 services on Kubernetes across three clusters. Prometheus is deployed with the default chart, scraping everything, and it has become the least reliable system in the estate: restarts weekly, dashboards that time out, and an on call rotation that has started ignoring alerts. The team's objective is a four hour mean time to detect.",
 "flow": [
  {"step": "Measure the series count per cluster before changing anything, because that number explains every symptom",
   "code": r'''prometheus_tsdb_head_series
# cluster-a: 2,910,000   cluster-b: 1,200,000   cluster-c: 640,000''',
     "lang": "promql"},
  {"step": "Find the metrics that dominate, and the labels that multiply them",
   "code": r'''topk(10, count by (__name__)({__name__=~".+"}))
# http_request_duration_seconds_bucket  1,120,000   <- path label with 4k values
# container_network_receive_bytes_total   480,000''',
     "lang": "promql"},
  {"step": "Drop and rewrite labels at scrape time, so a 400 service cluster costs what 400 services should",
     "code": r'''metric_relabel_configs:
  - action: labeldrop
    regex: 'pod_template_hash|controller_revision_hash'
  - action: replace
    source_labels: [path]
    regex: '/orders/[0-9]+'
    target_label: path
    replacement: '/orders/:id''',
     "lang": "yaml"},
  {"step": "Replace the alert set with symptom alerts on the customer paths, and route the rest to tickets",
     "code": r'''- alert: CheckoutErrorRatioHigh
  expr: |
    sum by (service) (rate(http_requests_total{status=~"5.."}[5m]))
      / sum(rate(http_requests_total[5m])) > 0.02
  for: 10m
  labels: { severity: page }''',
     "lang": "yaml"},
  {"step": "Put recording rules in front of every cross service dashboard, and a series budget alert on the cluster",
     "code": r'''- record: service:request_duration_seconds:p99_5m
  expr: histogram_quantile(0.99, sum by (service, le) (rate(http_request_duration_seconds_bucket[5m])))
- alert: SeriesBudgetExceeded
  expr: prometheus_tsdb_head_series > 900000
  for: 30m''',
     "lang": "yaml"}],
 "failures": [
  {"what": "Prometheus restarted every week and the graphs had gaps during exactly the incidents people needed them for",
   "why": "Series count had grown to 2.9 million, driven by a path label on a latency histogram with four thousand distinct values and by pod template hashes that changed on every deploy. Memory ran out, the process was killed, and it came back with an empty head block.",
   "fix": "Relabelling dropped the hashes and normalised the path label to a bounded set, which took the cluster from 2.9 million series to 480,000. The series budget alert fires at 900,000, so the next growth is a ticket rather than an outage."},
  {"what": "The team stopped reading alerts, and a checkout outage ran for ninety minutes before a customer reported it",
   "why": "Thirty-two of forty alerts fired nightly and were cause-based: CPU, memory, disk on batch hosts. The channel was muted, and the two alerts that mattered were in the same channel.",
   "fix": "Cause-based alerts became tickets on a dashboard, and the customer path got three symptom alerts with a page route. Firing volume dropped from about eight hundred a month to under twenty, and the on call rotation started trusting it."},
 ],
 "question": "What series budget would you set for a cluster, and how would you enforce it before the next team adds a label?",
}, {
 "title": "A migration off a hosted metrics vendor",
 "context": "A company with 200 services moves its metrics from a hosted vendor to self hosted Prometheus plus a long term store, to cut a bill that has grown with custom metrics. The dashboards are in Grafana already, so the queries are portable. The risk is that the vendor was doing things nobody configured, such as retention and cardinality limits.",
 "flow": [
  {"step": "Inventory what the vendor was actually collecting, because a migration is a chance to drop what nobody queried",
   "code": r'''# for each metric: is it on a dashboard, an alert, or nothing?
# 1,840 metrics collected, 610 queried in the last 90 days''',
     "lang": "bash"},
  {"step": "Set a series budget per team before the migration, so the new system does not inherit the old growth curve",
   "code": r'''# budget: 200k series per team, 1.2M total
# enforced by a recording rule that counts series by namespace''',
     "lang": "promql"},
  {"step": "Run both systems in parallel for two weeks and compare the numbers, because a metric that disagrees is a metric nobody will trust",
   "code": r'''# same query, both systems, for a week
sum by (service) (rate(http_requests_total[5m]))
# a difference means a different scrape interval, a different label, or a
# different aggregation window: find it before the cutover, not after''',
     "lang": "promql"},
  {"step": "Keep local retention short and write the long history to the store, which is the pattern the vendor was hiding",
   "code": r'''--storage.tsdb.retention.time=15d
remote_write:
  - url: https://metrics.internal/api/v1/write
    queue_config: { max_samples_per_send: 5000, max_shards: 10 }''',
     "lang": "yaml"},
  {"step": "Cut over one team at a time, and keep the old dashboards read only until the new ones have survived an incident",
   "code": r'''# team by team: dashboards repointed, alerts moved, old source removed
# a dashboard is only migrated when an incident has been run from it''',
     "lang": "bash"}],
 "failures": [
  {"what": "The new system cost more than the vendor within a month",
   "why": "The migration kept every metric the vendor had been collecting, including the ones nobody queried, and the new cluster was sized for the same series count with none of the vendor's cardinality limits. The bill moved from a licence to compute and storage without anything being removed.",
   "fix": "A metric inventory cut 1,840 metrics to 610 that were actually on a dashboard or an alert, a series budget per team, and relabelling to drop the high cardinality labels the vendor had been silently aggregating away."},
  {"what": "Two dashboards showed different error ratios for the same service after the cutover",
   "why": "The vendor had been scraping at thirty seconds and the new Prometheus at fifteen, and one dashboard used a one minute rate window. With four samples instead of two the rate was smoother, and the alert threshold tuned against the old jitter fired differently.",
   "fix": "A parallel run with the same query on both systems for two weeks, scrape intervals aligned to the old value during the migration, and rate windows of at least four intervals, with the alert thresholds retuned against the parallel data rather than the vendor's graph."},
 ],
 "question": "What would you keep from a vendor after a migration like this, and what would you insist on dropping?",
}]
PROJECTS = [
 {"title": "Instrument a service with the four signals",
  "brief": "Take a small service and expose request rate, error rate, latency and saturation, with a bounded label set you decided before writing code.",
  "time": "An evening.",
  "stack": "Prometheus, prometheus_client or the language equivalent, a scrape config.",
  "steps": [
   {"text": "Decide the label set first, and write down what each label is allowed to contain.",
    "code": r'''# labels: service, method, status_class   (all bounded)
# not allowed: user_id, request_id, raw path''',
    "lang": "bash"},
   {"text": "Instrument the handler with a counter and a histogram whose buckets sit around the objective.",
    "code": r'''REQ = Counter("http_requests_total", "requests", ["service", "method", "status_class"])
LAT = Histogram("http_request_duration_seconds", "latency", ["service"],
                buckets=[.05, .1, .25, .5, 1, 2.5, 5])
start_http_server(9090)''',
    "lang": "python"},
   {"text": "Add the saturation signal for whatever the service waits on, which is the one people forget.",
    "code": r'''INFLIGHT = Gauge("http_inflight_requests", "in flight", ["service"])
QUEUE = Gauge("job_queue_depth", "queued jobs", ["queue"])''',
    "lang": "python"},
   {"text": "Query each signal and confirm the numbers mean what you think.",
    "code": r'''sum by (service) (rate(http_requests_total[5m]))
sum(rate(http_requests_total{status_class="5xx"}[5m])) / sum(rate(http_requests_total[5m]))
histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))''',
    "lang": "promql"},
  ],
  "done": ["A written label contract", "Four signals exposed", "A histogram with buckets around the objective",
           "A scrape target that is up", "The series count the service adds"],
  "learn": "That the label set is the design decision, and that adding one later is a cardinality change rather than a code change."},
 {"title": "Alerts that page for a symptom and nothing else",
  "brief": "Write three alerts for one service: a page on the error ratio, a page on latency burning budget, and a ticket for capacity.",
  "time": "A weekend.",
  "stack": "Prometheus rules, Alertmanager, a notification receiver you can test against.",
  "steps": [
   {"text": "Write the error ratio alert against the objective rather than against a guess.",
    "code": r'''- alert: ErrorRatioHigh
  expr: |
    sum(rate(http_requests_total{status_class="5xx"}[5m]))
      / sum(rate(http_requests_total[5m])) > 0.02
  for: 10m
  labels: { severity: page }''',
    "lang": "yaml"},
   {"text": "Write the latency alert from the histogram, with the threshold from the objective.",
    "code": r'''- alert: LatencyBurn
  expr: histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[5m]))) > 1.5
  for: 10m
  labels: { severity: page }''',
    "lang": "yaml"},
   {"text": "Route by severity, with grouping so one broken dependency is one page.",
    "code": r'''route:
  receiver: tickets
  routes:
    - matchers: [severity="page"]
      receiver: pager
      group_by: [alertname, service]
      repeat_interval: 4h''',
    "lang": "yaml"},
   {"text": "Prove both directions: a deliberate failure pages, and a normal busy hour does not.",
    "code": r'''# inject 5 percent 500s for 15 minutes -> the page fires
# replay a normal peak -> no alert, and the graph shows it''',
    "lang": "bash"},
  ],
  "done": ["Two page alerts and one ticket alert", "Thresholds tied to an objective", "Routing with grouping and repeat interval",
           "A deliberate failure that fires", "A busy period that stays quiet"],
  "learn": "That an alert is a claim about what matters, and the test of it is whether a person acts when it fires."},
 {"title": "Cut a Prometheus cluster's series count in half",
  "brief": "Find where the series go, drop or normalise the labels that do not earn their place, and show the series count and the query latency after.",
  "time": "A weekend.",
  "stack": "Prometheus, a test cluster with real-ish traffic, relabelling.",
  "steps": [
   {"text": "Measure the baseline: series count, memory, and the p99 query duration.",
    "code": r'''prometheus_tsdb_head_series
prometheus_engine_query_duration_seconds{quantile="0.99"}''',
    "lang": "promql"},
   {"text": "Find the top metrics by series, and the label values that multiply them.",
    "code": r'''topk(10, count by (__name__)({__name__=~".+"}))
count by (path) ({__name__="http_request_duration_seconds_bucket"})''',
    "lang": "promql"},
   {"text": "Normalise and drop at scrape time, keeping the labels a query actually groups by.",
    "code": r'''metric_relabel_configs:
  - action: replace
    source_labels: [path]
    regex: '/orders/[0-9]+'
    target_label: path
    replacement: '/orders/:id'
  - action: labeldrop
    regex: 'pod_template_hash''',
    "lang": "yaml"},
   {"text": "Re-measure, and add the budget alert so the number cannot creep back.",
    "code": r'''prometheus_tsdb_head_series       # 2,910,000 -> 480,000
prometheus_engine_query_duration_seconds{quantile="0.99"}   # 41s -> 0.4s''',
    "lang": "promql"},
  ],
  "done": ["A baseline of series, memory and query latency", "The top metrics by series identified", "Labels normalised or dropped",
           "A re-measured series count and query latency", "A series budget alert"],
  "learn": "That cardinality is a data modelling decision made by whoever writes the instrumentation, and the metrics system only pays for it."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "practical", "debugging", "practical", "debugging", "system design",
]

DIAGRAMS = {"concept": {
 "The pull model: what Prometheus scrapes, and why it is not an agent": {
  "svg": chain([
   {"t": "Service discovery", "s": "the target list, from Kubernetes, Consul or a file", "f": "fails here: a target that left the discovery source is still scraped, or worse, a new one never is"},
   {"t": "Scrape", "s": "an HTTP GET to /metrics every interval", "f": "fails here: a timeout that is longer than the interval makes every scrape overlap the last"},
   {"t": "Relabel", "s": "rewrite or drop labels before the sample is stored", "f": "fails here: a high cardinality label is stored, and the memory is spent before anyone notices"},
   {"t": "Store", "s": "append to the head block, then to disk", "f": "fails here: too many series and the process is killed with an empty head block on restart"},
   {"t": "Rules", "s": "recording and alerting expressions evaluated on an interval", "f": "fails here: an expensive expression on a short interval is a self inflicted load test"},
   {"t": "Alertmanager", "s": "groups, routes and silences the alerts", "f": "fails here: no grouping, so one broken dependency sends forty pages"},
  ]),
  "caption": "One scrape cycle, and the failure at each step that shows up as an outage of the monitoring itself.",
  "steps": steps(
   ("Service discovery", "decides which targets exist, so monitoring follows the fleet instead of a list", "a target list refreshed from the platform", "a static list of hosts is wrong within a week, and the instances that are missing are exactly the new ones nobody has looked at yet"),
   ("Scrape", "collects the numbers on a fixed interval, which also makes the target's liveness a measurement", "a sample per series, and an up metric per target", "a scrape timeout longer than the interval means every scrape overlaps the next, and the load grows until the server cannot keep up"),
   ("Relabel", "is the last chance to drop or normalise a label before it costs memory", "a bounded label set on every series", "a path or user id label gets stored, and the series count multiplies silently until the process runs out of memory"),
   ("Store", "appends samples to the head block, which is memory, then compacts to disk", "series in the head block and blocks on disk", "a restart after an out of memory kill starts with an empty head block, so the graphs have a gap exactly during the incident"),
   ("Rules", "evaluate recording and alerting expressions on a schedule", "recorded series and firing alerts", "a heavy expression with a short evaluation interval is a load test the team wrote for itself, and it competes with the queries people need"),
   ("Alertmanager", "decides who hears about an alert, how often, and when to stay quiet", "grouped notifications routed by severity", "without grouping, one broken database produces an alert per service and the pager becomes noise nobody reads"),
  ),
 },
 "Alerting rules and Alertmanager: symptoms, not causes": {
  "svg": chain([
   {"t": "Symptom", "s": "what a customer would notice: errors, latency, no traffic", "f": "fails here: alerting on CPU, which is high in normal operation and low during some outages"},
   {"t": "Expression", "s": "a ratio or a rate over a window, not a raw value", "f": "fails here: a threshold set from a graph of normal traffic instead of from the objective"},
   {"t": "Duration", "s": "for: long enough that a blip does not page", "f": "fails here: no duration, so a single scrape flap pages someone at 03:00"},
   {"t": "Severity", "s": "page for a person now, ticket for the next working day", "f": "fails here: everything is a page, so the rotation stops responding"},
   {"t": "Grouping", "s": "Alertmanager combines related alerts into one notification", "f": "fails here: no group_by, so one dependency outage sends forty pages"},
   {"t": "Review", "s": "the firing history, which is how a bad alert is found", "f": "fails here: nobody looks, so an alert that fires nightly stays for a year"},
  ]),
  "caption": "From a symptom to a notification a person acts on, and the six ways that chain breaks.",
  "steps": steps(
   ("Symptom", "is the thing worth waking someone for, and it is always something the customer experiences", "a statement about errors, latency or throughput on a path that matters", "an alert on CPU is high in normal operation and can be low during an outage, so it both cries wolf and misses the real event"),
   ("Expression", "turns the symptom into a ratio or a rate with a threshold that comes from an objective", "a PromQL expression and a number", "a threshold picked from a graph of last week's traffic fires on a busy day and stays quiet on a quiet one, and neither is the question"),
   ("Duration", "requires the condition to hold long enough that a single bad scrape is not an incident", "a for clause in the rule", "without a duration, one scrape that timed out pages someone, and after three of those the alert is muted"),
   ("Severity", "separates the things that need a person now from the things that can wait for a working day", "a label the routing uses", "when everything pages, nothing does, because the rotation learns that most pages are noise and stops looking"),
   ("Grouping", "collapses related alerts so one cause is one notification", "a grouped notification with the affected services", "without grouping, one database failure produces an alert for every service that uses it, and the person on call cannot see the cause through the symptoms"),
   ("Review", "uses the firing history to find the alerts that should not exist", "a count of fires, and whether each was acted on", "an alert that fires nightly and is never acted on is training the team to ignore the channel, and it costs more than having no alert"),
  ),
 },
}}

VIDEOS = {
 "The pull model: what Prometheus scrapes, and why it is not an agent": {
  "id": "h4Sl21AKiDg", "title": "How Prometheus Monitoring works | Prometheus Architecture explained",
  "channel": "TechWorld with Nana", "length": "21:30", "views": "1,288,108",
  "why": "The clearest explanation of the pull model and the components around it, with the architecture drawn rather than assumed. Over a million views, and it is the right first watch because everything else on this page builds on the scrape loop.",
 },
 "The data model: a metric name, a set of labels, and the cardinality bill": {
  "id": "FLT0d8fyhK4", "title": "PromQL (Prometheus Query Language)",
  "channel": "Pavan Elthepu", "length": "19:00", "views": "29,774",
  "why": "Starts from selectors and label matchers, which is where the data model becomes concrete: a series is a name plus labels, and the query language is how you address them. The clearest short treatment of the model I found.",
 },
 "PromQL: rate, increase and the counters that reset": {
  "id": "RC1ivt-ZN_U", "title": "PromQL Tutorial: A COMPLETE Guide to Prometheus Queries",
  "channel": "Rayan Slim", "length": "43:11", "views": "35,737",
  "why": "A complete pass over the functions that matter, including rate, increase and the aggregation operators, with the reasoning behind the range selector. Long enough to follow the counter reset behaviour rather than just see it.",
 },
 "Alerting rules and Alertmanager: symptoms, not causes": {
  "id": "h78tYrW8IJU", "title": "Prometheus Alertmanager",
  "channel": "Pavan Elthepu", "length": "13:55", "views": "21,441",
  "why": "Covers the rules file and Alertmanager's routing and grouping, which is the half of alerting that decides whether anyone reads the alerts. Short, and it shows the config rather than describing it.",
 },
 "Exporters and instrumentation: getting numbers out of things": {
  "id": "7gW5pSM6dlU", "title": "Prometheus Tutorial | Monitoring with Prometheus And Grafana | Prometheus Grafana Tutorial",
  "channel": "edureka!", "length": "1:09:31", "views": "170,175",
  "why": "A full setup with node_exporter and the scrape config, which is how most teams meet exporters in practice. An hour, so use the exporter section and skip the Grafana tour if you already have dashboards.",
 },
 "Recording rules and query cost: the queries that take down Prometheus": {
  "id": "zZcxdWJ_tRc", "title": "Prometheus FULL Course: Docker/K8s, PromQL, Grafana & MORE!",
  "channel": "Rayan Slim", "length": "3:58:51", "views": "42,274",
  "why": "Four hours that go from deployment to recording rules and query tuning, which is the only place here where cost and rules are treated as operational subjects. Treat it as a reference for the recording rule and performance sections.",
 },
 "Storage and retention: what a time series database keeps": {
  "id": "i-_n7ee_u2E", "title": "Full 2-Hour DevOps Masterclass (Prometheus + Grafana + Slack) Monitoring & Alerting",
  "channel": "LearnwithDevOpsEngineer", "length": "1:56:01", "views": "34,655",
  "why": "A two hour build of a real monitoring stack including retention and alert routing to Slack, which is the operational side this concept is about. Long, and the pacing is a working session rather than a lesson.",
 },
 "Prometheus with Grafana, and where metrics stop being enough": {
  "id": "vf5MJLoXUG0", "title": "Grafana Tutorial for Beginners | What is Grafana | Prometheus and Grafana Monitoring (2026)",
  "channel": "Tech With Diego", "length": "6:01", "views": "105,487",
  "why": "Six minutes on connecting the two and what each one is for, which is exactly the division of labour this concept describes. Short enough to watch before wiring a dashboard to a data source.",
 },
}
BODIES = {
 0: "Prometheus pulls: it asks every target for its metrics on an interval, and that direction is the design rather than an implementation detail. The target exposes an HTTP endpoint with the current numbers, Prometheus scrapes it, and the series it stores are stamped with the target's labels and the scrape time. Pull means a target that is down is a fact you can see, because the scrape fails and up goes to zero, which a push based system has to infer from silence. It also means the target has to be reachable, which is why a short lived job pushes to a pushgateway and the gateway is scraped instead. Discovery is the other half: a static list works for ten targets, and for anything larger the targets come from service discovery, Kubernetes, a cloud API or a file, and relabelling decides which of them survive and what labels they carry. The scrape interval is a resolution decision, since a spike shorter than the interval is invisible and a shorter interval costs storage and load on both sides. The mistake people make is treating Prometheus as a log or an event store: it samples state on a schedule, so counting events with a gauge loses whatever happened between two scrapes.",
 1: "A series is a metric name plus a set of labels plus a timestamp and a value, and the set of label values is what costs you. Every distinct combination is a separate series with its own storage, its own index entry and its own memory in the head block, so a label with an unbounded set of values multiplies the whole metric. That is why a user id, a request id, an email or a full URL path must never be a label: one label with a million values turns one metric into a million series, and the process runs out of memory before the disk fills. The labels that belong are the ones you would group or filter by in a query, and the number of combinations should be something you can write down. Cardinality is measurable, with the status page, with a count of series per metric, and with the scrape size, and it should be reviewed like a budget rather than discovered during an incident. Histograms are the other multiplier, since each bucket is a series, so the number of buckets is a cost decision as much as an accuracy one. The mistake people make is adding a label because it might be useful one day, which is exactly how a metric that was cheap in staging takes down production monitoring.",
 2: "PromQL is built around the counter, and a counter only ever goes up until the process restarts and it resets to zero. That is why you almost never query a counter directly: rate takes the increase over a window and divides by the window, and it handles the reset by treating a drop as a restart. The window has to be at least four scrape intervals or the result is noisy, and it should be a round multiple so the samples line up. rate is per second, increase is the total over the window, and irate uses only the last two samples, which is a spike detector and not a smooth rate. Gauges are the opposite: they go up and down, so you average or take a max over time rather than rate them, and a gauge that is a sum across instances has to be summed before it is averaged or the result is meaningless. Aggregations need the without or by clause to decide which labels survive, and forgetting it produces one series per pod when you wanted one number for the service. The mistake people make is alerting on a raw counter or on a rate over a window shorter than the scrape interval, which produces alerts that fire on noise and miss real incidents.",
 3: "An alert should describe something a user would notice, and the cause should be found in the dashboard afterwards. That means alerting on symptoms: error rate above a threshold for a sustained period, latency above the objective, saturation that will breach a limit soon. It means not alerting on causes like one pod restarting or a single failed request, which produce noise nobody acts on and train the team to ignore the pager. Every alert needs three things: a query that is meaningful when the series is missing, a for duration long enough to avoid a flap, and an annotation that says what to do, with a link to the runbook and the dashboard. Severity decides routing, and only the top severity should page a human at night. The other half is the Alertmanager: grouping so one outage is one notification rather than fifty, inhibition so a dead node does not also page for every pod on it, and silences with an owner and an expiry for planned work. The mistake people make is writing an alert per metric, so a single database problem pages ten times with ten different names and the responder spends the first five minutes closing notifications.",
 4: "Instrumentation is the part you control, and the two shapes are a client library inside your code and an exporter beside something you cannot change. A client library gives you counters, gauges and histograms with the labels you chose, which is the only way to get business metrics such as orders placed by channel. An exporter is a separate process that queries a system, a database, a queue or a hardware sensor, and translates its state into metrics on a scrape endpoint; the official and community exporters cover most infrastructure. Then there are the patterns that make the numbers usable: instrument at the boundary, so one counter covers every request rather than one per handler; keep label values from user input out of the metric; use a histogram for latency so you can compute a quantile later rather than a precomputed average; and expose a build info gauge so a deploy is visible as a label change. For a batch job, push to a pushgateway with a job label and delete the group when the job ends, because a stale gauge that never updates is worse than no metric. The mistake people make is instrumenting everything the library offers by default, which produces thousands of series nobody queries and hides the handful that matter.",
 5: "A recording rule precomputes an expensive query on a schedule and stores the result as a new series, so dashboards and alerts read the cheap series instead of recomputing a rate over millions of raw samples. That is the first lever on query cost, and the second is the query itself: an aggregation over a long range with a high cardinality label is expensive, and the same query with a recording rule behind it is a lookup. The third lever is how much raw data exists, which comes back to cardinality and retention. The queries that take a Prometheus down are usually not the dashboards but the alert evaluation, a rule that runs every minute over a thirty day range across every series, or an ad hoc query someone left open in a browser tab that refreshes. Look at the rule evaluation duration and the number of series each rule reads, keep the recording rules that are actually used, and delete the ones nobody queries. The mistake people make is adding a recording rule for every dashboard panel, which multiplies storage and evaluation cost to save a query that was cheap enough already.",
 6: "Prometheus stores its own samples locally, in blocks on disk, and the design assumes that data is recent and disposable: you keep enough to answer questions about the last days or weeks, and long term storage is somebody else's job. Retention is by time or by size, whichever comes first, and the size limit is what protects the disk from a cardinality accident. The head block holds recent samples in memory, which is why memory grows with active series rather than with retention, and why a cardinality spike kills the process before the disk fills. Remote write ships samples to a long term store, and it is a second system to operate, so it is worth it when you need months of history or a query across clusters. Compaction merges blocks and drops deleted series, and deleting a series is a tombstone until compaction runs, so the space comes back late. Backups are a snapshot of the directory, and they are rarely the thing you need, because the questions you ask of old metrics are usually answered by the aggregate, not the raw sample. The mistake people make is setting a retention long enough to fill the disk and calling it history, when the same disk space in a proper long term store would hold far more and survive the loss of the instance.",
 7: "Grafana reads PromQL, so the dashboard is only as good as the queries behind it, and the failure mode is a panel that looks fine because it silently returns no data. Set the dashboard to show an explicit no data state, put the query in the panel description, and use template variables for the labels you filter on so one dashboard serves every service. Then decide what belongs in metrics at all: metrics answer how much and how fast over time, they do not tell you which request failed or what the error said, so a trace and a log are the next click rather than a bigger metric. Exemplars are the bridge, a sample that carries a trace id so a slow histogram bucket can jump to the trace that produced it. Alert on the objective, dashboards for the diagnosis, and a runbook for the action. The mistake people make is building a wall of panels nobody reads, when the useful dashboard is one screen that answers whether the service is healthy and where to look next.",
}

for index, body in BODIES.items():
    PAGE["concepts"][index]["body"] = body

C = []

C.append({
 "name": "Naming conventions and units",
 "lang": "promql",
 "body": "A metric name is an API that every dashboard and alert depends on, so it is worth a convention rather than a vote. The shape that has become standard is a namespace, a subsystem and a name, with the unit as a suffix and the base unit always the same: seconds not milliseconds, bytes not kilobytes. A counter ends in _total, because that tells the reader it only goes up and it needs rate. A gauge carries its unit directly, such as queue_depth or memory_bytes, and a histogram gets _bucket, _sum and _count automatically. The other rule is that a label value never becomes part of the name: http_requests_200_total is a metric per status code, which is exactly what a status label is for, and it makes every query a regex over names. Keep the set of names small and stable, because renaming one breaks every alert that mentions it, and the cost of a rename is a migration across dashboards, rules and runbooks. The mistake people make is encoding the environment, the region or the status in the name, which multiplies the metric list and leaves the label that should have carried it empty.",
 "code": """# the shape: namespace_subsystem_name_unit, base units, _total for counters
http_requests_total{job="checkout", route="/orders", method="POST", status="200"}
http_request_duration_seconds_bucket{job="checkout", route="/orders", le="0.25"}
queue_depth{queue="orders.work"}
process_resident_memory_bytes{job="checkout"}

# wrong: the value is in the name, so every query becomes a regex
# http_requests_200_total
# http_requests_500_total

# wrong: milliseconds in one metric, seconds in another
# http_request_duration_ms

# a query that works because the labels carry the dimensions
sum by (status) (rate(http_requests_total{job="checkout"}[5m]))

# and the alert that reads the same shape
sum(rate(http_requests_total{job="checkout", status=~"5.."}[5m]))
  /
sum(rate(http_requests_total{job="checkout"}[5m])) > 0.02""",
})

C.append({
 "name": "Silences and inhibition",
 "lang": "yaml",
 "body": "Two mechanisms stop an alert from notifying, and they solve different problems. A silence is manual and time bounded: it matches a set of labels, it has a creator and a comment, and it expires, which makes it the right tool for planned work such as a migration or a known broken dependency. A silence with no expiry and no owner is how a real alert gets forgotten for a quarter, so make the expiry mandatory in your process and review the list weekly. Inhibition is automatic and rule based: when one alert is firing, another one that is a consequence of it is suppressed. The canonical case is a node that is down, which should suppress every pod alert on that node, because otherwise one hardware failure produces thirty notifications that all say the same thing. Inhibition rules match a source and a target by label, so they depend on the labels being consistent across the alerts, which is the part that breaks silently. Grouping is the third lever: it decides how many alerts arrive in one notification, by alertname, by service or by cluster. The mistake people make is silencing a symptom during an incident and then forgetting to remove the silence, so the alert that would have caught the next problem never fires.",
 "code": """# inhibition: a dead node suppresses the alerts that are its consequences
inhibit_rules:
  - source_matchers:
      - alertname = "NodeDown"
    target_matchers:
      - severity =~ "warning|critical"
    equal: ["cluster", "instance"]

  - source_matchers:
      - alertname = "DatabaseUnreachable"
    target_matchers:
      - alertname =~ "CheckoutErrorRateHigh|CheckoutLatencyHigh"
    equal: ["service"]

# grouping: one notification per service per cluster, not one per alert
route:
  receiver: pager
  group_by: ["alertname", "service", "cluster"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers: ['severity="critical"']
      receiver: pager
      repeat_interval: 1h
    - matchers: ['severity="warning"']
      receiver: chat
      repeat_interval: 12h

# a silence with an owner and an expiry, created for a planned migration
# amtool silence add --alertmanager.url=http://alertmanager:9093 \\
#   --author="deploy-bot" --duration=2h \\
#   --comment="schema migration 2026-03-01" \\
#   service="checkout" alertname="CheckoutErrorRateHigh"

# list the silences that are still active, and the ones that never expire
# amtool silence query --alertmanager.url=http://alertmanager:9093""",
})

C.append({
 "name": "Staleness and absent()",
 "lang": "promql",
 "body": "When a target stops being scraped, Prometheus does not keep the last value forever and it does not delete the series immediately: it writes a staleness marker, and queries treat the series as absent from that point. That behaviour is the reason a graph that used to show a line simply stops rather than flatlining at the last value, and it is why an alert written against a metric that disappeared will not fire at all, because there is nothing to evaluate. The tool for that case is absent, which returns a value when the expression has no series, and absent_over_time, which does the same over a range. The other case is a target that is still up but whose metric stopped being produced, which needs a different check: up tells you the scrape succeeded, and a comparison against a recording rule or an absent_over_time over the expected series tells you the metric went missing. Watch out for staleness interacting with aggregation, since a sum over series that half disappeared can drop to a lower number that looks like a real change in traffic. The mistake people make is alerting on a rate of a metric that vanishes when the process dies, which is exactly the moment the alert should fire and exactly when it cannot.",
 "code": """# the target is down: up is 0, and that is a series you can alert on
up{job="checkout"} == 0

# the metric is missing entirely, so this expression has no series and fires
absent(up{job="checkout"})

# it used to exist and stopped: absent_over_time over a window
absent_over_time(http_requests_total{job="checkout"}[10m])

# a target that is up but stopped exporting the metric you care about
up{job="checkout"} == 1
  unless on (instance)
  count by (instance) (http_requests_total{job="checkout"}) > 0

# staleness in aggregation: series disappearing lowers a sum without any real change
sum(rate(http_requests_total[5m]))

# so alert on the absence separately from the level
- alert: CheckoutMetricsMissing
  expr: absent(up{job="checkout"}) or up{job="checkout"} == 0
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "checkout is not being scraped"
    runbook: "https://runbooks.example.com/checkout-missing"
""",
})

C.append({
 "name": "Federation",
 "lang": "yaml",
 "body": "Federation is one Prometheus scraping selected series from another Prometheus, through the /federate endpoint with a match parameter, and it exists for a specific problem: many small Prometheus servers close to their targets, and one central server that holds the aggregate view. The hierarchy is deliberate. Each team or cluster runs its own server with a short retention, and the central server federates only the series it needs, which should be the recording rules and the aggregated metrics rather than the raw high cardinality ones. Federating raw series defeats the purpose, because the central server then carries the same cardinality and the same load as all the others combined. Labels have to survive the trip, which means the source must add an identifier such as cluster or region, since the central server cannot tell two identical series apart. Federation is not high availability: an HA pair scrapes the same targets and deduplicates at query time, which is a different mechanism, and neither of them is long term storage. The mistake people make is federating everything to get a single pane of glass, which rebuilds the monolith they were avoiding and turns the central server into the next outage.",
 "code": """# the central server federates selected series, not raw metrics
scrape_configs:
  - job_name: federate-checkout
    scrape_interval: 30s
    metrics_path: /federate
    honor_labels: true
    params:
      match[]:
        - '{__name__=~"job:http_requests:rate5m"}'
        - '{__name__=~"job:http_request_duration_seconds:p95"}'
        - 'up{job="checkout"}'
    static_configs:
      - targets:
          - prometheus-checkout-1.cluster-a:9090
          - prometheus-checkout-1.cluster-b:9090

# the source has to label its own series, or the centre cannot tell them apart
global:
  external_labels:
    cluster: cluster-a
    region: ap-south-1

# what the centre stores: the recording rules, which are already aggregated
groups:
  - name: federated
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job, cluster) (rate(http_requests_total[5m]))
      - record: job:http_request_duration_seconds:p95
        expr: histogram_quantile(0.95, sum by (le, job, cluster) (rate(http_request_duration_seconds_bucket[5m])))

# federate is a query, so it costs the source the same as any expensive query
# curl -s 'http://prometheus-checkout-1:9090/federate?match[]=job:http_requests:rate5m' | head""",
})

C.append({
 "name": "Targets up and down",
 "lang": "promql",
 "body": "The up metric is generated by Prometheus itself for every target it scrapes, and it is the first thing to look at when a graph is empty. A value of one means the last scrape succeeded, zero means it failed, and the series disappearing entirely means the target is no longer in the configuration or was dropped by relabelling, which is a different problem from being down. The companion metrics are the ones that explain a zero: scrape_duration_seconds for how long the scrape took, scrape_samples_scraped for whether it returned anything, and the scrape error in the targets page for the reason. Discovery adds its own states, since a target can be discovered and then dropped by relabelling, and the dropped list is where a misconfigured relabel rule hides. Alerting on up is fine, but alert on it per job with a for duration so a single blip does not page, and add the absent case so a target removed from the configuration is caught too. Then keep an eye on the count, because a job whose target count halves overnight is usually a discovery problem rather than a scaling decision. The mistake people make is debugging an empty dashboard by looking at the application, when the scrape has been failing for a day and up has been zero the whole time.",
 "code": """# is it down, or was it removed from the configuration
up{job="checkout"} == 0

# the scrape is succeeding but returning nothing useful
scrape_samples_scraped{job="checkout"} == 0

# the scrape is slow, which is the warning before it starts timing out
scrape_duration_seconds{job="checkout"} > 0.8 * 10

# the target count changed: a discovery or relabel problem, not a scaling decision
count(up{job="checkout"}) 
  < 0.5 * count(up{job="checkout"} offset 1d)

# the alert, with a duration so one failed scrape is not an incident
- alert: TargetDown
  expr: up{job=~"checkout|payments"} == 0
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "{{ $labels.instance }} in {{ $labels.job }} is not being scraped"
    runbook: "https://runbooks.example.com/target-down"

# and the targets page, which has the reason the scrape failed
# curl -s http://prometheus:9090/api/v1/targets | jq '.data.activeTargets[] | {scrapeUrl, health, lastError}'""",
})

C.append({
 "name": "Security and TLS",
 "lang": "yaml",
 "body": "A default Prometheus installation has no authentication at all, which is fine on a private network and a data leak the moment it is exposed, because the metrics endpoint describes your infrastructure in detail: hostnames, versions, queue names, error rates, sometimes request paths. The minimum is to keep the port private, put a reverse proxy with authentication in front of it if a human needs the UI, and use TLS for every scrape that crosses a network you do not own. Scraping a target that requires credentials means the scrape config carries basic auth, a bearer token or a client certificate, and those values come from a file or a secret store rather than being pasted into the configuration. The web server itself is configured through a web.config.file, which turns on TLS and can require a client certificate, and the same file controls the API endpoints if you need to restrict them. Remote write needs its own credentials, and Alertmanager needs the same treatment, because an open Alertmanager lets anyone silence anything. Then the boring parts that matter: do not put secrets in label values, since labels are stored in plain text and are readable in the UI, and keep the metrics endpoint off the public internet entirely. The mistake people make is exposing the whole Prometheus UI to the internet because the graph is convenient, which publishes the shape of the system to anyone who asks.",
 "code": """# scrape targets that need credentials, and TLS everywhere it crosses a network
scrape_configs:
  - job_name: checkout
    scheme: https
    tls_config:
      ca_file: /etc/prometheus/ca.pem
      cert_file: /etc/prometheus/client.pem
      key_file: /etc/prometheus/client-key.pem
      server_name: checkout.internal
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/checkout-token
    static_configs:
      - targets: ["checkout.internal:9100"]

  - job_name: legacy-exporter
    basic_auth:
      username: prometheus
      password_file: /etc/prometheus/legacy-password
    static_configs:
      - targets: ["legacy.internal:9104"]

# the Prometheus server itself: TLS, and a client certificate if you can require one
# prometheus --web.config.file=/etc/prometheus/web.yml
tls_server_config:
  cert_file: /etc/prometheus/server.pem
  key_file: /etc/prometheus/server-key.pem
  client_auth_type: RequireAndVerifyClientCert
  client_ca_file: /etc/prometheus/ca.pem

basic_auth_users:
  ops: $2y$12$Q2F0YWxvZ05vdGVzSGFzaGVkUGFzc3dvcmRIZXJl

# remote write carries its own credentials
remote_write:
  - url: https://metrics.example.com/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/remote-write-token

# and never a secret in a label: labels are stored and shown in the UI
# http_requests_total{api_key="sk-live-abc123"}   <- do not""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Alerting on a metric that disappears",
  "wrong": "The alert is a rate over a metric the application exports, so when the process dies the series stops and the alert has nothing to evaluate, which is exactly when it was needed.",
  "right": "Alert on up and on absent for the target, and use absent_over_time for a metric that should always exist, so a missing series is itself the condition.",
  "why": "Prometheus writes a staleness marker when a target stops being scraped, so the series is absent rather than zero. An expression over absent series returns nothing, and an alert over nothing does not fire.",
 },
 {
  "title": "Federating everything to get one dashboard",
  "wrong": "Every Prometheus federates all of its raw series to a central server so there is a single place to look, and the central server inherits the total cardinality of the fleet.",
  "right": "Federate the recording rules and the aggregates the centre actually needs, with a cluster label on the source, and leave the raw series where they were produced.",
  "why": "Federation is a pull of selected series, so federating raw metrics rebuilds the monolith and makes the central server the next bottleneck and the next outage.",
 },
])

PAGE["interview"].extend([
 {"q": "Why does an alert on a rate not fire when the service dies?",
  "a": "Because the series stops existing. Prometheus writes a staleness marker when a target is no longer scraped, so the expression has nothing to evaluate and produces no result rather than zero. Alert on up for the target and on absent for the metric, and use absent_over_time when a series should always exist."},
 {"q": "What is the difference between a silence and an inhibition?",
  "a": "A silence is manual, label matched, and time bounded, with a creator and a comment, so it fits planned work. Inhibition is automatic and rule based, suppressing alerts that are consequences of another alert, such as every pod alert on a node that is down. Silences need an owner and an expiry or they hide the next incident."},
 {"q": "When would you use federation?",
  "a": "When many small Prometheus servers sit close to their targets and one central server needs the aggregate view. The central server federates selected series, normally recording rules and aggregates, with a cluster label added at the source. It is not high availability and it is not long term storage."},
 {"q": "How do you tell a target that is down from one that was removed?",
  "a": "up is zero when the scrape fails, and the series is absent entirely when the target is no longer in the configuration or was dropped by relabelling. The targets API and page give the scrape error and the dropped target list, which is where a misconfigured relabel rule shows up."},
 {"q": "What is the minimum security for a Prometheus deployment?",
  "a": "Keep the port off the public internet, put authenticated TLS in front of the UI, use TLS and credentials on every scrape that crosses an untrusted network, configure the server through a web config file with TLS and optionally client certificates, protect remote write and Alertmanager the same way, and never put a secret in a label because labels are stored and displayed."},
])

INTERVIEW_KINDS.extend(["debugging", "practical", "system design", "debugging", "practical"])
