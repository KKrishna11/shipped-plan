# -*- coding: utf-8 -*-
"""Deep page: SignalFx."""

from diagrams import chain, steps

PAGE = {
 "title": "SignalFx",
 "standfirst": "SignalFx is a metrics pipeline with a query language and detectors on top, and it now ships as Splunk Observability Cloud. The product is the same idea it always was: dimensional time series in, streaming analytics over them, and a detector that fires when the shape of a number changes. Learn the pipeline and the series, and the screens stop being a mystery.",
 "what": {
  "plain": "SignalFx was built for metrics at high volume: instead of one series per host and metric, every measurement carries a set of dimensions, and the combination of metric name and dimension values is one metric time series. Agents and integrations send those in, a gateway buffers and forwards them, and the ingest service writes them into a metrics store built for aggregation. You query them in SignalFlow, a streaming language where a program is a pipeline of data sources, transformations and a publish, and detectors are SignalFlow programs with a threshold and a duration attached. The APM side adds traces and a service map, and the whole thing is now sold as Splunk Observability Cloud.",
  "picture": "A team migrates from a host based metrics tool. The first dashboard they build groups CPU by hostname and looks fine. The second groups it by container and the query times out, because every pod restart created a new series and there are 90,000 of them. Nothing is broken: the dimension set is the series, and a dimension that changes on every deploy turns one number into a new series per deploy. The fix is one line of ingest filtering, and the lesson is the whole product.",
  "aside": "The product changed names twice and the concepts did not change. If you learn SignalFlow and the series model, every screenshot in the current documentation still makes sense, and the vocabulary in an interview for a Splunk Observability role is the same as it was for SignalFx.",
 },
 "why": {
  "problem": "You have thousands of hosts and containers, and you need to answer questions like which ten services degraded in the last twenty minutes, across a dimension set that changes every time something deploys. Pulling metrics into a relational database and writing SQL does not survive the cardinality, and a per host tool cannot answer a question about a service. A dimensional store with a streaming query language answers both, which is why this shape of tool exists.",
  "before": "Before dimensional metrics, monitoring was a file per host and a graph per metric, and a service level question meant a spreadsheet of hostnames. The change was to make every measurement a row of dimensions, so a query can group by service or by deploy without anyone pre-declaring the grouping. SignalFx's contribution was that model plus a language for computing over it in a stream, rather than in a batch.",
  "aside": "The trade is cardinality: a flexible dimension set is also a way to explode your series count and your bill without noticing. That is why every serious deployment ends up with ingest rules, and why the last concept on this page is about what to drop.",
 },
 "concepts": [
  {"name": "A metrics pipeline with detectors on top",
   "body": "Data enters in one of three ways: an agent on the host, a Smart Agent or OpenTelemetry collector in a cluster, or an integration that pulls from a cloud provider. It is sent to a gateway endpoint, which authenticates with an access token, buffers, and forwards to ingest. Ingest validates the metric name and the dimension set, applies any metricization or filtering rules, and writes into the metrics store. On top of that store sit four things that are really the same query engine: charts, dashboards, detectors and the API. A detector is not a separate system: it is a SignalFlow program evaluated on a schedule, with a condition and a duration, and the alert it raises is routed to a team through a notification service. Understanding that one pipeline is what makes the product predictable, because every symptom is either data that never arrived, a series that is too wide, or a detector that is looking at the wrong shape. It also tells you where to debug: a metric that is missing in a chart is missing at ingest, and no amount of dashboard editing will bring it back.",
   "code": r"""# API_TOKEN: an org access token with API access, kept out of the repo
export API_TOKEN="$SPLUNK_API_TOKEN"

# what the agent is pointed at: realm and token decide where data lands
# /etc/splunk/otel/config.yaml (or the older signalfx-agent config)
exporters:
  signalfx:
    access_token: "${SPLUNK_ACCESS_TOKEN}"
    realm: "us1"                 # eu0, us1, us2: the realm is the region
    ingest_url: "https://ingest.us1.signalfx.com"

# is anything arriving, from the API rather than the UI
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/dimension?limit=5" | jq '.results[].value'
# the dimension values that have reported in the last window

# and the metric names this org has actually sent
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/metric?limit=20" | jq '.results[].name'
# cpu.utilization, memory.utilization, container_cpu_utilization, disk.utilization""",
   "lang": "bash"},
  {"name": "Dimensions and metric time series: the series is the cost",
   "body": "A metric name on its own is not a series. A series is a metric name plus one specific set of dimension values, and every new combination creates a new series. That is what makes the model powerful, because a query can group by any dimension without a schema change, and it is what makes it dangerous, because a dimension whose value changes often multiplies the series count. A pod name that includes a deployment hash, a container id, a request id or a full URL each create a new series per instance, and a dashboard grouped by that dimension draws thousands of lines and costs accordingly. The dimensions worth having are the ones you would filter or group by: service, environment, host, cluster, region, version, and a bounded status code. The ones to drop or hash are anything unique per request, per process or per deploy. The practical test before adding a dimension is to name the query that would use it, and if the answer is a single trace rather than a chart, it belongs in a span attribute where it costs nothing.",
   "code": r"""# the series count, which is the number that decides cost and query speed
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/datapoint?query=series_count&start=1h-ago" | jq

# which dimensions exist on a metric, and how many values each has
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/metrictimeseries?query=metric%3Dcpu.utilization" | jq '.count'

# the pattern that explodes: a dimension with an unbounded value set
# kubernetes_pod_name = checkout-7d9f4c8b6-2xk9p      <- new value every deploy
# container_id        = 9f2c1a8b4e5d6f70            <- new value every start

# and the ones worth keeping, because you would group by them
# service.name, deployment.environment, k8s.cluster.name, host.name, version""",
   "lang": "bash"},
  {"name": "Query performance: why a chart is slow",
   "body": "A slow chart in this product is almost never the network. It is the number of series the program touches multiplied by the number of points per series. Four things decide both, and each is a line in the program. The filter decides how many series match: no filter on a busy cluster means tens of thousands. The window decides how many points the engine has to read: seven days at ten second resolution is over sixty thousand points per series, and a screen cannot draw that. The aggregation decides whether the work happens in the store or in the browser, because a mean over five minutes reduces ten second data before it is returned. And the rollup decides how a counter is read: a cumulative counter queried without a rate rollup returns the total since the process started, which is both wrong on a chart and expensive to compute. The order to fix them is filter first, then window and resolution, then aggregation, because the first one changes the size of everything after it.",
   "code": r"""# slow: every series, full resolution, no reduction
data('container_cpu_utilization').publish()

# fast: one service, an explicit rollup, a mean over five minutes
data('container_cpu_utilization',
     filter=filter('service.name', 'checkout') and filter('deployment.environment', 'prod'),
     rollup='average')
  .mean(over='5m')
  .publish(label='cpu')

# a counter read as a rate, not as a running total
data('container_network_receive_bytes_total',
     filter=filter('service.name', 'checkout'),
     rollup='rate')
  .sum(over='1m')
  .publish(label='rx bytes/s')

# the same question over a long window: let the store aggregate first
data('container_cpu_utilization', filter=filter('service.name', 'checkout'))
  .max(over='1h')
  .publish(label='peak per hour, 30 days')
# 720 points per series instead of 2.6 million""",
   "lang": "js"},
  {"name": "Charts and dashboards: the query behind the picture",
   "body": "A chart is a SignalFlow program with a publish, and a dashboard is a grid of charts with shared filters. The two levers that decide whether a chart is useful are the resolution and the aggregation. A chart over seven days at ten second resolution asks for 60,480 points per series, most of which the screen cannot show, and it does that on every refresh. A chart with a wildcard dimension and no filter draws every series that matches, which on a busy cluster is a wall of lines nobody can read. The charts that survive are the ones with a time shift for comparison, a filter at the dashboard level rather than per chart, and a resolution that matches the window. A chart is also the fastest way to write a detector, because the program you got right on screen is the program you paste into the detector. The habit worth building is naming the chart after the question it answers rather than the metric it plots, because a dashboard of metric names is a dashboard nobody opens.",
   "code": r"""# a chart program: filter, aggregate, publish
data('cpu.utilization', filter=filter('service.name', 'checkout'))
  .mean(over='5m')
  .publish(label='cpu')

# with a time shift, so this hour is drawn against the same hour yesterday
data('cpu.utilization', filter=filter('service.name', 'checkout'))
  .mean(over='5m').publish(label='now')
data('cpu.utilization', filter=filter('service.name', 'checkout'))
  .time_shift('1d').mean(over='5m').publish(label='yesterday')

# the expensive version of the same chart: no filter, ten second resolution
data('cpu.utilization').publish()
# 90,000 series and 60,480 points each: the browser gives up before the query does

# and the dashboard filter, applied once instead of per chart
# filter('service.name', '$service') where $service is a dashboard variable""",
   "lang": "js"},
  {"name": "Detectors: static, sudden change, historical anomaly",
   "body": "A detector is a set of rules over a SignalFlow program. Each rule has a severity, a threshold, a duration, and a clear condition, and the detector decides which series the rule applies to. The three kinds worth knowing: static, where you name the number and the duration; sudden change, where the rule fires on the rate of change rather than the level, which catches a jump from a healthy baseline without knowing the baseline; and historical anomaly, where the platform learns the weekly shape of the series and fires when it departs from it. Every detector needs a clear condition, or it stays open after the problem is gone, and a duration that is long enough that a single scrape cannot open it. The failure mode is a detector on a wide series set, which opens one incident per pod and turns a small problem into a page storm. The other failure is a detector that measures the average, because an average hides the one pod that is on fire while it drags the rest down with it.",
   "code": r"""# the program a detector runs, with the condition attached
data('cpu.utilization', filter=filter('service.name', 'checkout'))
  .mean(over='5m')
  .publish(label='cpu')

# static: above 90 percent for 10 minutes, critical; clear below 80 for 10 minutes
# sudden change: rate of change above 5 percent per minute for 5 minutes
# historical anomaly: 3 sigma from the learned weekly shape, 15 minute duration

# the detector as code, which is how you review it
resource "signalfx_detector" "checkout_cpu" {
  name = "checkout cpu high"
  program_text = <<-EOF
    signal = data('cpu.utilization', filter=filter('service.name','checkout')).mean(over='5m')
    detect(when(signal > 90, lasting='10m')).publish('critical')
    detect(when(signal > 75, lasting='10m')).publish('warning')
  EOF
  rule {
    detect_label = "critical"
    severity     = "Critical"
    notifications = ["Team,Checkout"]
  }
}""",
   "lang": "bash"},
  {"name": "Alert routing: who hears about it, and when",
   "body": "A detector decides that something is wrong. Routing decides whether a person finds out. In this product a detector rule names a notification target, which is a team or a set of integrations: email, a webhook, PagerDuty, Splunk On-Call. Teams are the unit that matters, because a team is who gets paged, and a detector with no team is a chart with a red border. The routing decisions that keep a rotation sane are: one detector per symptom rather than per metric, severities that mean something (critical pages, warning does not), and a rule for who receives what so that a database detector does not wake the frontend team. The other half is silence: a maintenance window or a mute on a detector, with an end time, because a mute without one is the same as a deleted alert that nobody remembers deleting. The measure of the whole chain is the page-to-acknowledge time, and the number of alerts that nobody acted on, which is the number that predicts whether the next real one is ignored.",
   "code": r"""# the notification target is a team, and the detector names it
resource "signalfx_detector" "checkout_errors" {
  name = "checkout error rate"
  program_text = <<-EOF
    errors = data('service.request.duration.nanoseconds.count',
                  filter=filter('sf_service','checkout') and filter('sf_error','true')).sum()
    total  = data('service.request.duration.nanoseconds.count',
                  filter=filter('sf_service','checkout')).sum()
    rate = (errors / total).scale(100)
    detect(when(rate > 1, lasting='5m')).publish('critical')
  EOF
  rule {
    detect_label  = "critical"
    severity      = "Critical"
    notifications = ["Team,Checkout", "Slack,checkout-alerts"]
  }
}

# what a team actually has pointed at it, from the API
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/team" | jq '.results[] | {name, id}'

# and the mutes, which are the reason a page did not happen
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/detector?limit=100" \
  | jq '.results[] | select(.mute != null) | {name, muted: .mute}'
# any detector muted with no end date is an alert you have silently deleted""",
   "lang": "bash"},
  {"name": "The Terraform provider: dashboards and detectors as code",
   "body": "Every object you click together in the console has a Terraform resource, and the ones that matter are detectors, teams, dashboard groups, dashboards and muting rules. The reason to use the provider is not tidiness. It is that a detector changed by hand during an incident has no record of who changed it or why, and a dashboard that only exists in the console cannot be recreated when someone deletes it. With the provider, the program text, the thresholds and the notification targets live in a repository, so a change is a pull request with a diff and a review, and an accidental deletion is a revert. The workflow has three habits that keep it honest. Import the existing objects first, so the first apply does not duplicate everything you already have. Keep the token out of the state file by passing it as a variable from the environment. And plan before apply on every change, because the provider will tell you that a detector is going to be replaced when you expected it to be updated.",
   "code": r"""terraform {
  required_providers {
    signalfx = { source = "splunk-terraform/signalfx" }
  }
}

variable "sfx_token" { sensitive = true }

provider "signalfx" {
  auth_token = var.sfx_token        # TF_VAR_sfx_token, never in the repo
}

resource "signalfx_team" "checkout" {
  name        = "Checkout"
  description = "Owns checkout and payment"
  notifications_critical = ["Email,checkout-oncall@example.com"]
}

resource "signalfx_detector" "checkout_latency" {
  name      = "checkout latency p95"
  team      = signalfx_team.checkout.id
  program_text = <<-EOF
    signal = data('service.request.duration.nanoseconds.p95',
                  filter=filter('sf_service','checkout')).mean(over='5m')
    detect(when(signal > 800000000, lasting='10m')).publish('critical')
  EOF
  rule {
    detect_label  = "critical"
    severity      = "Critical"
    notifications = ["Team,Checkout"]
  }
}

# bring what already exists under management, before the first apply
# terraform import signalfx_detector.checkout_latency <detector-id>
# terraform plan     # expect no changes for an imported object
# terraform apply""",
   "lang": "bash"},
  {"name": "APM: traces, the service map and tag spotlight",
   "body": "The APM side of the product instruments services with the Splunk OpenTelemetry distribution, collects spans, and stitches them into traces with a service map on top. Splunk's differentiator is that it keeps full fidelity traces rather than sampling, which means a slow request you saw in an incident is still there when you look an hour later. The service map is built from the parent child relationships in those spans, so it shows which services call which, with latency and error rate on the edges. Tag Spotlight lets you ask which tag value correlates with errors, which is how you get from a broken endpoint to the customer tier or the region that is failing. The failure that matters is the same one as in any tracing system: a service without instrumentation breaks the trace at its boundary, and the first service in the path takes the blame for everything downstream. So the first question in any APM investigation is which services in the path have no spans at all, because that gap explains more slow requests than any single span does.",
   "code": r"""# what the APM side has for a service, from the API
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/apm/trace?limit=3&service=checkout" | jq '.traces[].duration'

# the metric that proves the map is complete: spans per service
data('service.request.duration.nanoseconds.count',
     filter=filter('sf_service', 'checkout')).sum().publish()

# the check that a service is instrumented at all, before you trust the map
data('service.request.duration.nanoseconds.count')
  .sum(over='1h')
  .publish()
# a service with no series here is missing from the trace, not healthy

# and the question Tag Spotlight answers: which tag value correlates with errors
# error rate by http.status_code, by customer.tier, by cloud.region""",
   "lang": "js"},
  {"name": "Profiler: from a slow span to the hot stack",
   "body": "A trace tells you which span was slow. A profiler tells you which line of code inside it was burning the CPU, and the two together are the difference between a guess and a fix. The mechanism is sampling: a profiler interrupts the process many times a second, records the stack of every thread, and aggregates the stacks into a flame graph where the width of a frame is the share of samples that were inside it. Sampling is why the overhead is small enough to leave on, and why a single sample means nothing while ten thousand are a measurement. Always-on profiling keeps that running continuously and joins the stacks to the spans in flight, so you can open a slow trace and read the frames that were on the CPU during it. Two things break it. Symbol files or debug information missing, which gives you addresses instead of function names, and a language runtime whose profiler is not supported, which gives you an empty profile rather than an error. The first question about a profile is always how many samples it contains.",
   "code": r"""# the mechanism an always-on profiler runs: sample the stacks, aggregate by frame
import collections, sys, threading, time, traceback

samples = collections.Counter()
stop = threading.Event()

def sample_stacks():
    me = threading.get_ident()
    while not stop.is_set():
        for ident, frame in sys._current_frames().items():
            if ident == me:              # never count the sampler itself
                continue
            # the leaf frame is where the CPU was when the sample was taken
            stack = traceback.extract_stack(frame)
            if len(stack) > 1:
                leaf = stack[-1]
                samples["%s:%d %s" % (leaf.filename.split("/")[-1], leaf.lineno, leaf.name)] += 1
        time.sleep(0.01)                 # 100 samples a second, negligible overhead

def burn():
    total = 0
    for i in range(3_000_000):
        total += i * i                   # the hot line you are looking for
    return total

t = threading.Thread(target=sample_stacks, daemon=True)
t.start()
burn()
stop.set(); t.join(timeout=1)

total_samples = sum(samples.values())
for where, n in samples.most_common(3):
    print("%5.1f%%  %s" % (100.0 * n / total_samples, where))
# the frame with the largest share is the one to look at, and the sample count
# is what makes the number a measurement rather than an anecdote""",
   "lang": "py"},
  {"name": "The collector: receivers, processors and exporters",
   "body": "The Smart Agent that SignalFx shipped is now the Splunk OpenTelemetry Collector, and the shape changed from configuration flags to a pipeline of three stages. Receivers produce metrics and traces: hostmetrics for CPU and disk, kubeletstats for containers, the prometheus receiver for anything that exposes an endpoint. Processors modify them in flight: batch to reduce requests, memory_limiter to stop the collector eating the node, filter to drop the series you do not want, and attributes to drop a dimension. Exporters send them out: signalfx for metrics, sapm or otlp for traces. The service section wires the three together into pipelines, and the agent runs as a daemon per host or a daemonset per cluster. The failure mode is a collector with no memory limiter and no filter: it forwards everything, including the dimensions nobody groups by, and the ingest bill reflects the default configuration rather than a decision. The second failure is a config that validates but never starts, because a processor is named in a pipeline and not defined, which the validate command catches in a second.",
   "code": r"""# the three stages, and the two processors that stop most problems
receivers:
  hostmetrics:
    collection_interval: 30s
    scrapers: {cpu: {}, memory: {}, disk: {}, filesystem: {}}
  kubeletstats:
    collection_interval: 30s
processors:
  memory_limiter: {check_interval: 1s, limit_mib: 400, spike_limit_mib: 100}
  filter:
    metrics:
      exclude:
        match_type: regexp
        metric_names: ["^container_.*_id$"]
  batch: {timeout: 10s}
exporters:
  signalfx:
    access_token: "${SPLUNK_ACCESS_TOKEN}"
    realm: "us1"
service:
  pipelines:
    metrics:
      receivers: [hostmetrics, kubeletstats]
      processors: [memory_limiter, filter, batch]
      exporters: [signalfx]

# validate before you deploy, which catches every typo
otelcol validate --config=/etc/splunk/otel/config.yaml""",
   "lang": "bash"},
  {"name": "Cost and cardinality: what to drop before you send it",
   "body": "You pay for what you send and how many series it becomes, and the two controls are volume and cardinality. Volume is the easy one: a collection interval of ten seconds instead of thirty triples the number of data points for the same information, and most dashboards do not need that resolution. Cardinality is the harder one: dropping a dimension with ten thousand values can cut the series count by an order of magnitude without losing a question anyone asks, because nobody groups by container id. Metricization rules go the other way and let you turn high volume logs or events into a small number of metrics, which is often cheaper than shipping every event. The discipline is to review the series count by metric once a month, look at the top ten metrics by series, and ask for each dimension whether anyone has ever filtered or grouped by it. The one thing not to do is delete a metric to save money: a metric that nobody charts this month is the one you will want during the incident next month, while a dimension nobody groups by is safe to drop today.",
   "code": r"""# the top metrics by series count, which is where the bill is
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/metrictimeseries?limit=100" \
  | jq '[.results[] | {metric: .metric, dims: (.dimensions | length)}] | group_by(.metric)
        | map({metric: .[0].metric, series: length}) | sort_by(-.series) | .[0:10]'

# the same information at a third of the volume
# collection_interval: 10s -> 30s, and the dashboard resolution stays at 1m

# a dimension nobody groups by, dropped at the collector
# processors: filter: metrics: exclude: match_type: strict
#   metric_names: ["container_cpu_utilization"]   # replaced by the pod level metric

# metricization: logs into a few metrics, instead of shipping every event
curl -s -X POST -H "X-SF-Token: $API_TOKEN" -H 'Content-Type: application/json' \
  "https://api.us1.signalfx.com/v2/metricization-rule" -d '{
  "name": "nginx status codes",
  "query": "source:nginx",
  "metricName": "nginx.requests",
  "dimensions": ["status", "upstream"],
  "aggregation": "count"
}'""",
   "lang": "bash"},
  {"name": "Retention: how long each signal lives, and what you keep yourself",
   "body": "Metrics, traces, logs and profiles have separate retention, set by the contract rather than by the detector, and the number differs per signal because the cost per point differs. The engineering consequence is the part that gets missed: retention is a deadline on every question you plan to ask. A year-over-year comparison, a capacity plan, or an audit of last quarter cannot be answered from a signal that keeps ninety days, and no query fixes that after the fact. So the design is to decide, per signal, what you need at full resolution for how long, what you need as a rollup forever, and what you will export and own. Rollups are cheap because they are small: an hourly mean for a year is 8,760 points per series, which is a file rather than a database. The other half is resolution: the store keeps recent data at full resolution and older data coarser, so a chart over last quarter is a different query from a chart over the last hour, and reading it as if it were the same is how a spike disappears.",
   "code": r"""# decide with numbers: points per series, at two resolutions, for a year
SERIES=2400            # the series count for one service, measured above
for RES in 10 60; do
  POINTS=$(( 365 * 24 * 60 / RES ))
  echo "resolution ${RES}s: $POINTS points/series, $(( POINTS * SERIES )) points total"
done
# 10s: 3,153,600 points/series and 7.5 billion points for one service
# 60s:   525,600 points/series and 1.2 billion: the rollup is the difference

# what you keep forever: a daily and an hourly rollup, exported as a file
curl -s -H "X-SF-Token: $API_TOKEN" \
  "https://api.us1.signalfx.com/v2/metrictimeseries?query=metric%3Dcpu.utilization" \
  | jq '.count'
# write the rollup to object storage you control, one row per hour per series

# and the query that matches the age of the data
data('cpu.utilization', filter=filter('service.name','checkout'))
  .mean(over='1h')
  .publish(label='hourly mean, 90 days')""",
   "lang": "bash"},
 ],
}

PAGE["worked"] = [
 {"title": "The dashboard that never loads after a Kubernetes migration",
  "problem": "A team moves from virtual machines to Kubernetes. The CPU dashboard that opened in two seconds now spins for a minute and sometimes times out. Nothing about the query changed, and the cluster is not busy.",
  "steps": [
   {"text": "Measure the series count the chart is asking for, rather than the number of nodes.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN"   "https://api.us1.signalfx.com/v2/metrictimeseries?query=metric%3Dcontainer_cpu_utilization" | jq '.count'
# 92,418        <- 92,418 series for one metric""",
    "lang": "bash"},
   {"text": "Find the dimension responsible, which is usually a value that changes on every deploy or restart.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN"   "https://api.us1.signalfx.com/v2/dimension?query=container_cpu_utilization&limit=20"   | jq '.results[] | select(.key=="kubernetes_pod_name" or .key=="container_id") | {key, values: (.value|length)}'
# kubernetes_pod_name: 18,402 values
# container_id: 41,220 values""",
    "lang": "bash"},
   {"text": "Change the chart to group by the dimensions that answer the question, and filter to the service.",
    "code": r"""data('container_cpu_utilization',
     filter=filter('service.name', 'checkout') and filter('deployment.environment', 'prod'))
  .mean(over='5m')
  .publish(label='cpu')
# 40 series instead of 92,418""",
    "lang": "bash"},
   {"text": "Drop the dimensions nobody groups by at the collector, so the reduction is permanent rather than per chart.",
    "code": r"""processors:
  attributes:
    actions:
      - {key: container_id, action: delete}
      - {key: kubernetes_pod_name, action: delete}
# pod level detail is still available from kubeletstats metrics that carry it once""",
    "lang": "bash"},
   {"text": "Verify with the numbers that failed: series count, and the time to first paint of the same dashboard.",
    "code": r"""# before: 92,418 series, 61s to first paint, 2 timeouts in an hour
# after:     40 series, 1.4s to first paint, 0 timeouts""",
    "lang": "bash"}],
  "final": "A dashboard problem traced to a dimension that changed on every deploy, fixed in the query and then at the collector so the next dashboard inherits the fix."},
 {"title": "The detector that pages the whole team every deploy",
  "problem": "A CPU detector for the checkout service opens a critical incident on every deploy. It is accurate: during a rolling deploy the old and new pods both report, the average spikes, and the detector fires. The team has started ignoring it.",
  "steps": [
   {"text": "Read the detector program and see what it aggregates over.",
    "code": r"""signal = data('cpu.utilization', filter=filter('service.name','checkout')).mean(over='5m')
detect(when(signal > 90, lasting='10m')).publish('critical')
# mean across every pod, including the ones being replaced""",
    "lang": "bash"},
   {"text": "Confirm the correlation with deploys, which turns a theory into a number.",
    "code": r"""data('cpu.utilization', filter=filter('service.name','checkout')).mean(over='5m').publish()
# and the deploy events on the same chart, or the version dimension:
data('cpu.utilization', filter=filter('service.name','checkout'))
  .mean(over='5m').publish()
# a new version dimension value appears at each spike""",
    "lang": "bash"},
   {"text": "Make the detector measure what matters: the worst pod, not the average, with a duration longer than a rollout.",
    "code": r"""signal = data('cpu.utilization', filter=filter('service.name','checkout'))
  .max(over='10m')
detect(when(signal > 90, lasting='15m')).publish('critical')
detect(when(signal > 75, lasting='15m')).publish('warning')
# max instead of mean, and a duration longer than the deploy window""",
    "lang": "bash"},
   {"text": "Exclude the rollout itself, so a deploy is not an incident at all.",
    "code": r"""signal = data('cpu.utilization',
  filter=filter('service.name','checkout') and not filter('rollout','true'))
  .max(over='10m')""",
    "lang": "bash"},
   {"text": "Verify across two deploys and a real CPU incident, and check the clear condition closes the incident.",
    "code": r"""# two deploys: 0 incidents, where before there were 2
# a deliberate CPU burn: 1 incident, opened in 15 minutes, cleared 10 minutes after the burn stopped""",
    "lang": "bash"}],
  "final": "A detector that was technically correct and practically useless, changed from an average to a maximum with a duration longer than a rollout, and verified against both a deploy and a real incident."},
]

PAGE["worked"].extend([
 {"title": "Metrics stopped arriving after a token rotation",
  "problem": "A platform team rotates an access token as part of a quarterly task. Two clusters stop reporting at the same time. The other four are fine, the dashboards for the two show flat lines, and nobody notices until an unrelated incident shows no data.",
  "steps": [
   {"text": "Check the collector's own log first, which names the rejection rather than describing it.",
    "code": r"""kubectl logs -n observability ds/splunk-otel-collector --tail=50 | grep -iE "401|403|token|export"
# error: failed to push metrics data: rpc error: code = PermissionDenied
# desc = "Access token is invalid or expired\"""",
    "lang": "bash"},
   {"text": "Compare the secret in the two failing clusters with a working one, without printing the value.",
    "code": r"""kubectl get secret splunk-otel -n observability -o jsonpath='{.data.splunk_access_token}' | wc -c
# 84 in the working clusters, 72 in the two failing ones: the old token length""",
    "lang": "bash"},
   {"text": "Fix the secret, and add the rollout that makes the change take effect, because a secret update does not restart the collector.",
    "code": r"""kubectl create secret generic splunk-otel -n observability \
  --from-literal=splunk_access_token="$NEW_TOKEN" --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart daemonset/splunk-otel-collector -n observability""",
    "lang": "bash"},
   {"text": "Verify with a query rather than a screen, so the check works for all six clusters at once.",
    "code": r"""data('cpu.utilization', filter=filter('k8s.cluster.name', 'prod-eu-1')).count().publish()
# and per cluster, a series that should be non zero for every one of the six""",
    "lang": "js"},
   {"text": "Add the alert that turns a silent cluster into an incident in ten minutes.",
    "code": r"""signal = data('cpu.utilization').count()
detect(when(signal == 0, lasting='10m')).publish('critical')
# no data from any cluster is a detector like any other, and it is the one people forget""",
    "lang": "js"}],
  "final": "A silent ingest failure read from the collector's own log, fixed with the secret and a rollout, and a no data detector so the next rotation is caught in minutes."},
 {"title": "The anomaly detector that fires every weekend",
  "problem": "A historical anomaly detector on request latency opens a critical incident every Saturday morning. Weekends are genuinely quieter, so latency moves, and the detector treats the movement as an anomaly. The team mutes it on Fridays, and then misses a real incident on a Saturday in March.",
  "steps": [
   {"text": "Look at the shape the detector learned, which is the only way to see why it is surprised.",
    "code": r"""data('service.request.duration.nanoseconds.mean',
     filter=filter('sf_service','checkout')).publish()
# the weekly shape is there, but the amplitude changes with traffic volume""",
    "lang": "js"},
   {"text": "Test the alternative: a condition on the level with a duration, which does not care about the weekly shape.",
    "code": r"""signal = data('service.request.duration.nanoseconds.mean',
  filter=filter('sf_service','checkout')).mean(over='15m')
detect(when(signal > 800000000, lasting='20m')).publish('critical')
# 800ms mean, twenty minutes, no learning involved""",
    "lang": "js"},
   {"text": "If the anomaly detector is worth keeping, give it a longer seasonality window and a higher sigma, and check it against the weekends it used to fire on.",
    "code": r"""# seasonality: 1 week instead of 1 day, so Saturday is compared with Saturday
# sensitivity: 4 sigma, duration 20 minutes, clear condition 20 minutes below""",
    "lang": "bash"},
   {"text": "Make the detector's condition volume aware, so a quiet weekend with three requests cannot open a critical.",
    "code": r"""requests = data('service.request.duration.nanoseconds.count',
  filter=filter('sf_service','checkout')).sum(over='5m')
detect(when(signal > 800000000 and requests > 100, lasting='20m')).publish('critical')""",
    "lang": "js"},
   {"text": "Verify over a month, and remove the Friday mute, which was the real reason the March incident was missed.",
    "code": r"""# four weekends: 0 incidents, where before there were 4
# one injected latency incident: opened in 20 minutes, cleared automatically
# mute list: empty, and a weekly review of any mute older than its window""",
    "lang": "bash"}],
  "final": "An anomaly detector that learned the wrong thing, replaced by a level and duration condition with a volume guard, and the Friday mute removed so the next Saturday incident is not silent."},
])

PAGE["mistakes"] = [
 {"title": "Treating a dimension like a label",
  "wrong": r"""# every pod, container and request gets its own dimension value
container_id = "9f2c1a8b..."
kubernetes_pod_name = "checkout-7d9f4c8b6-2xk9p"
request_id = "8f2c1a9b-4e5d\"""",
  "right": r"""# bounded dimensions only: the things you would filter or group by
service.name, deployment.environment, k8s.cluster.name, version, status_code""",
  "why": "In this model the dimension set is the series, so an unbounded dimension multiplies the series count by the number of values and every one of them is stored, indexed and billed. It looks harmless in the agent config and it shows up as a chart that will not load. You find it as a series count in the tens of thousands for one metric. Keep dimensions bounded, drop the identifiers at the collector, and put unique ids in traces or logs where they are searched rather than multiplied."},
 {"title": "A detector on the average of everything",
  "wrong": r"""signal = data('cpu.utilization', filter=filter('service.name','checkout')).mean(over='5m')
detect(when(signal > 90, lasting='10m')).publish('critical')""",
  "right": r"""signal = data('cpu.utilization', filter=filter('service.name','checkout')).max(over='10m')
detect(when(signal > 90, lasting='15m')).publish('critical')""",
  "why": "An average across every pod hides the one pod that is pinned, and it moves during every rolling deploy because old and new pods report at once. The detector is then wrong in both directions: it misses a real problem on one replica and fires on every deploy. You find it as a detector that pages during releases and stays quiet during incidents. Use max or a percentile over the entities that matter, and set the duration longer than a rollout."},
 {"title": "No detector for no data",
  "wrong": r"""# latency, error rate and saturation detectors, and nothing else
# a token rotation or a dead collector produces silence, and silence passes every one""",
  "right": r"""signal = data('cpu.utilization', filter=filter('k8s.cluster.name','prod-eu-1')).count()
detect(when(signal == 0, lasting='10m')).publish('critical')""",
  "why": "Every detector you own depends on data arriving. When it stops, there is nothing to evaluate, so the platform has nothing to say and the dashboard shows a flat line that looks like calm. You find it during an incident where the data was missing rather than wrong. Add a no data detector per cluster and per critical service, and treat the absence of telemetry as an outage."},
 {"title": "Muting without an end date",
  "wrong": r"""# a detector muted for a maintenance window, never unmuted
# the team believes it is covered by an alert that is silent""",
  "right": r"""# mutes with an end time, and a weekly list of active mutes in the team channel
curl -s -H "X-SF-Token: $API_TOKEN" "https://api.us1.signalfx.com/v2/detector?limit=100" \
  | jq '.results[] | select(.mute == true) | {name, id}'""",
  "why": "A mute is a deliberate silence, and a silence with no end is indistinguishable from a deleted alert. Nobody remembers it during the incident, and the postmortem records that the alert did not fire. You find it as an outage with a clean detector history. Always set an end time, review the muted list weekly, and make an expired mute an action item rather than a note."},
 {"title": "Sending everything because the default sends everything",
  "wrong": r"""# a collector with no filter, a ten second interval, and every default metric
# ingest cost is whatever the defaults happened to be""",
  "right": r"""receivers:
  hostmetrics: {collection_interval: 30s}
processors:
  filter:
    metrics: {exclude: {match_type: regexp, metric_names: ["^container_.*_id$"]}}
  memory_limiter: {check_interval: 1s, limit_mib: 400}""",
  "why": "The default configuration is designed to work, not to be cheap: it collects at a fine interval and forwards every metric the receiver produces. Nobody chose that, and the bill reflects it. You find it when a cluster's ingest is ten times another cluster with the same workload. Set the interval from the resolution your dashboards actually use, drop the metrics nobody queries, and review the top metrics by series count once a month."},
]

PAGE["interview"] = [
 {"q": "What is a metric time series in this model?",
  "a": "It is a metric name plus one specific set of dimension values. The metric name alone is not a series: cpu.utilization with service=checkout, host=api-14 and env=prod is one series, and the same metric on another host is another. That is why queries can group by any dimension without a schema, and why an unbounded dimension multiplies both cost and query time."},
 {"q": "Walk me through the path a metric takes from a host to a detector.",
  "a": "An agent or collector reads it on the host or in the cluster, adds dimensions and a timestamp, and sends it to the gateway endpoint with an access token for a specific realm. Ingest validates it, applies any filtering or metricization rules, and writes it into the metrics store. A chart, a dashboard and a detector are all queries over that store, and a detector is a SignalFlow program evaluated on a schedule with a condition and a duration."},
 {"q": "What is SignalFlow and how is it different from a query language?",
  "a": "It is a streaming language: a program is a pipeline of data sources, transformations and a publish, and it can compute over the stream rather than only over a stored table. That is why the same program serves a chart and a detector: the chart publishes to a graph, the detector publishes to a rule with a threshold and a duration. The transformations you use most are mean, max, sum, percentile, rate, scale, time_shift and the filter expressions."},
 {"q": "Which detector type would you use for a latency regression?",
  "a": "A static condition on a percentile or a mean with a duration, because the number that matters is a product decision. Sudden change if the baseline is unknown and the problem is a jump. Historical anomaly when the service has a strong weekly shape and you care about abnormal for it, with a seasonality window that matches the cycle. In all three cases add a volume guard so a quiet period cannot produce a critical."},
 {"q": "Why does a detector fire on every deploy, and how do you stop it?",
  "a": "Because it aggregates across all pods and the old and new replicas report at the same time, so an average or a sum moves. The fix is to measure the worst entity rather than the aggregate, set the duration longer than a rollout, and exclude the rollout from the series with a dimension if the platform tags it. Then verify over two deploys and one real incident, because a detector that is quiet is not the same as a detector that is right."},
 {"q": "How do you keep cardinality under control?",
  "a": "Keep dimensions bounded and drop identifiers at the collector: container id, pod name with a hash, request id and full URL are the usual offenders. Review the series count by metric monthly and ask of each dimension whether anyone has ever filtered or grouped by it. Set the collection interval from the resolution the dashboards use rather than the default, and use metricization when the underlying data is high volume events rather than metrics."},
 {"q": "What does APM add that metrics alone do not?",
  "a": "The shape of a single request: a trace with spans, the parent child relationships, and the service map built from them. Metrics tell you a service is slow; a trace tells you which hop inside it and which downstream call. Splunk's version keeps full fidelity traces rather than sampling, which matters because the slow request you saw during an incident is still there when you investigate later."},
 {"q": "A dashboard times out. Where do you look first?",
  "a": "The series count the chart is asking for, then the resolution and the window. A chart with no filter over a metric with tens of thousands of series, at ten second resolution over seven days, is asking for millions of points. The fixes are a filter, a bounded group by, a coarser resolution, and dropping the offending dimension at the collector so every chart inherits the improvement."},
 {"q": "How would you instrument a new service so the team can trust the data in a month?",
  "a": "Send metrics through the collector with bounded dimensions and a thirty second interval, instrument the service with the OpenTelemetry distribution so traces and the service map work, and add three detectors: latency on a percentile, error rate with a volume guard, and no data. One dashboard with a filter variable and four charts. Then review the thresholds after a week, because the numbers you guessed before seeing the distribution are usually wrong."},
 {"q": "SignalFx or Prometheus, and when does the choice matter?",
  "a": "Prometheus is free, pull based, and excellent inside one cluster, with PromQL and an ecosystem of exporters; its long term storage and global querying need work. SignalFx, now Splunk Observability Cloud, is a hosted dimensional store with a streaming language, detectors and APM in one place, priced by volume and cardinality. The choice matters at scale and at the boundary between teams: one hosted store with one query language is easier to operate, and a local Prometheus is cheaper when the questions are cluster local."},
]

PAGE["practice"] = [
 {"task": "Send metrics from a container into Observability Cloud, then write a chart and a detector from the same SignalFlow program.",
   "good": "A collector config with a memory limiter and a filter, a chart program with a filter and a resolution you can defend, and a detector using the same program with a duration and a clear condition. A good answer names the series count the chart draws and why it is that number."},
 {"task": "Find the dimension that is exploding the series count in your own data, and cut the count by at least 80 percent without losing a question you ask.",
   "good": "The top metrics by series count before and after, the dimension responsible with its distinct value count, and the query you rely on still returning the same shape. A good answer shows the change at the collector, not only in the chart, so the next dashboard inherits it."},
 {"task": "Write a detector that survives a deploy and a quiet weekend, and prove both with the numbers.",
   "good": "A condition on the worst entity rather than the aggregate, a duration longer than a rollout, a volume guard, and a clear condition. A good answer reports two deploys with no incident, one injected fault with exactly one incident, and the mute list empty."},
]

PAGE["next"] = [
 ("Splunk Observability Cloud documentation", "https://docs.splunk.com/observability"),
 ("SignalFlow and analytics reference", "https://dev.splunk.com/observability/docs/signalflow"),
 ("Splunk OTel Collector configuration", "https://docs.splunk.com/observability/gdi/opentelemetry/"),
 ("Observability Cloud API reference", "https://dev.splunk.com/observability/reference"),
]

COMPANY = [
 {"title": "An observability team consolidating on Observability Cloud",
  "context": "Three platform engineers run metrics, tracing and alerting for a product with forty services on two Kubernetes clusters in two regions, about 400GB of telemetry a day. They migrated from a per team mix of Prometheus and a hosted APM to Splunk Observability Cloud, which means they own the collectors, the dimension conventions, the detectors and the bill. Their work is mostly conventions: which dimensions exist, which detectors are trustworthy, and what gets dropped before it is sent.",
  "flow": [
   {"step": "One collector distribution per cluster, deployed as a daemonset, with a memory limiter and a filter so the default is not the cost.",
    "code": r"""processors:
  memory_limiter: {check_interval: 1s, limit_mib: 400, spike_limit_mib: 100}
  filter:
    metrics: {exclude: {match_type: regexp, metric_names: ["^container_.*_id$"]}}
exporters:
  signalfx: {access_token: "${SPLUNK_ACCESS_TOKEN}", realm: "us1"}""",
    "lang": "bash"},
   {"step": "A dimension convention, written down: what every series carries and what it may never carry.",
    "code": r"""# required: service.name, deployment.environment, k8s.cluster.name, region, version
# forbidden: container_id, pod_name_with_hash, request_id, user.email, full_url
# enforced by an attributes processor in the collector, reviewed in the pull request""",
    "lang": "bash"},
   {"step": "Detectors are code, in Terraform, so a threshold change is a review rather than a click.",
    "code": r"""resource "signalfx_detector" "checkout_latency" {
  name = "checkout p99 latency"
  program_text = <<-EOF
    signal = data('service.request.duration.nanoseconds.p99',
                  filter=filter('sf_service','checkout')).mean(over='5m')
    detect(when(signal > 2000000000, lasting='10m')).publish('critical')
  EOF
  rule { detect_label = "critical"  severity = "Critical"  notifications = ["Team,Checkout"] }
}""",
    "lang": "bash"},
   {"step": "One dashboard per service from a template, with a filter variable and four charts, reviewed for series count when it changes.",
    "code": r"""data('service.request.duration.nanoseconds.p99',
     filter=filter('sf_service','$service')).publish(label='p99')
# the rule: no chart may draw more than 50 series, checked in the template""",
    "lang": "js"},
   {"step": "A monthly review of series count and ingest by cluster, with the top ten metrics by series as the agenda.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN" "https://api.us1.signalfx.com/v2/metrictimeseries?limit=100" \
  | jq '[.results[] | .metric] | group_by(.) | map({metric: .[0], series: length}) | sort_by(-.series) | .[0:10]'""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "Every dashboard in the company timed out for a day after a Kubernetes upgrade",
    "why": "The new kubelet version exposed a container id dimension on every container metric, and the collector forwarded it. Series count for container metrics went from 4,000 to 210,000, and every chart that grouped by anything touched all of them.",
    "fix": "The attributes processor now deletes container id and pod name with a hash before export, the dimension convention is enforced in the collector rather than in a document, and a weekly series count check catches the next one in days."},
   {"what": "A critical detector stayed open for three weeks and the team stopped reading its channel",
    "why": "The detector had no clear condition, so once it opened nothing closed it. The incident stayed open through two real incidents and one recovery, and the channel became noise that people scrolled past.",
    "fix": "Every detector in the Terraform module now requires a clear condition, and an open incident older than its expected duration is itself an alert."},
   {"what": "Ingest doubled in a quarter with no traffic growth",
    "why": "Two teams added high cardinality dimensions in their own instrumentation, one a user id and one a full URL. Neither was visible in the collector config because both came from the application, and the bill was the first signal.",
    "fix": "A series count by metric reviewed monthly, an allowlist for dimensions on the ingest side rather than only in the collector, and a rule that a new dimension on a high volume metric needs a line in the convention file."},
  ],
  "question": "Which of those three would a collector side filter have prevented, and which needs a control on the application side instead?",
 },
 {"title": "A retailer's SRE team through a Black Friday peak",
  "context": "Six SREs run observability for a retailer: about three hundred services, two clusters, and a checkout path that carries most of the year's revenue in ten days. Detectors live in Terraform, the checkout journey has synthetic checks in three regions, and a series budget is agreed with finance before November. Their work during the peak is capacity and silence: which metrics survive, which detectors are muted, and how they prove a mute did not hide a real failure.",
  "flow": [
   {"step": "A dimension freeze from the first of November, with the series budget per service written down and enforced by the collector.",
    "code": r"""# freeze: no new dimension on a high volume metric after 1 November
# budget: checkout 1,800 series, catalogue 900, search 1,200
# the collector drops anything outside the allowlist, so the freeze is not a promise""",
    "lang": "bash"},
   {"step": "Every detector has a duration tied to the error budget and a clear condition, and both are in the Terraform review.",
    "code": r"""detect(when(signal > 2000000000, lasting='2m')).publish('critical')
detect(when(signal > 2000000000, lasting='10m')).publish('warning')
# critical pages, warning opens a ticket, both close when the signal returns""",
    "lang": "js"},
   {"step": "A canary detector per service, on a signal that must always return data, so a detector matching nothing is itself an alert.",
    "code": r"""signal = data('service.request.count', filter=filter('sf_service','checkout')).sum(over='5m')
detect(when(signal == 0, lasting='10m')).publish('canary')
# a detector with no data is not a quiet detector, it is a broken one""",
    "lang": "js"},
   {"step": "Mutes only through a change with an owner and an end time, and the synthetic checks stay unmuted whatever else is muted.",
    "code": r"""mute: checkout latency warning, owner payments-oncall, ends 2026-11-29T06:00Z
not muted: synthetic checkout in three regions, error rate on the charge route""",
    "lang": "bash"},
   {"step": "A load test at twice the expected peak, run with the same dimensions, so the series count and the chart cost are measured before the day.",
    "code": r"""# measure: series per metric under load, slowest dashboard query, detector evaluation lag
# if a dashboard takes more than 5s under load, it is not a war room dashboard""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "A six minute checkout outage produced no page",
    "why": "The detector required the condition to hold for ten minutes. That duration was chosen when traffic was low and a blip was noise. On the sale day six minutes of failed charges was thousands of orders, and the signal recovered before the detector ever opened.",
    "fix": "Duration is now chosen from the error budget, not from habit: a fast detector that pages at two minutes and a slow one that opens a ticket at ten. Both are in the same Terraform module so they cannot drift apart."},
   {"what": "A detector stopped matching after a service split and nobody noticed for a week",
    "why": "The program filtered on a service name that was renamed when one service became two. A detector with no matching series does not fire and does not error, so the team read its silence as health.",
    "fix": "A canary detector on the same service must always return data, and a dimension rename changes the Terraform in the same pull request that renames it."},
   {"what": "The war room dashboards timed out during the first hour of the sale",
    "why": "A route dimension added for the sale multiplied the series behind every chart, and each chart grouped by route. The charts drew thousands of lines and the API timed out before any of them rendered.",
    "fix": "A series budget per dashboard enforced in the template, route reduced to a template in the charts and kept on the metric only for drill down, and the load test now runs the dashboards, not just the traffic."},
  ],
  "question": "Which of those three would a canary on every detector have caught before the sale, and which one needed a different rule for choosing the threshold?",
 },
]

PROJECTS = [
 {"title": "A chart and a detector from one program",
  "brief": "Send metrics from a container into Observability Cloud, write a SignalFlow program that answers a real question, and use the same program for a chart and a detector with a duration and a clear condition.",
  "time": "An evening",
  "stack": "Splunk OTel Collector in Docker or Kubernetes, Observability Cloud trial, SignalFlow",
  "steps": [
   {"text": "Run the collector with a token and a realm, and confirm data arrives with a dimension query.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN" "https://api.us1.signalfx.com/v2/dimension?limit=5" | jq '.results[].value'"""},
   {"text": "Write the program with a filter and an aggregation, and note the series count it draws.",
    "code": r"""data('container_cpu_utilization', filter=filter('service.name','demo'))
  .mean(over='5m').publish(label='cpu')
# 6 series, not 6,000"""},
   {"text": "Reuse the program in a detector with a duration, a severity and a clear condition.",
    "code": r"""signal = data('container_cpu_utilization', filter=filter('service.name','demo')).max(over='10m')
detect(when(signal > 80, lasting='10m')).publish('critical')
# clear: below 65 for 10 minutes"""},
   {"text": "Break it on purpose: run a CPU burn and confirm one incident opens and then clears.",
    "code": r"""# one incident, opened after 10 minutes, cleared 10 minutes after the burn stops"""},
   {"text": "Write the series count before and after a filter change, so the cost lever is demonstrated.",
    "code": r"""# before: 6,142 series on container metrics
# after:    182 series with container_id dropped at the collector"""}],
  "done": ["A chart and a detector built from the same program, with the program in a file.",
           "A clear condition that closes the incident without a human.",
           "The series count before and after dropping one dimension.",
           "A note on which dimension was the explosion and why nobody grouped by it."],
  "learn": "That a chart and a detector are the same query with different outputs, and that the series count is a property of the dimensions rather than of the metric."},
 {"title": "Cut the series count by 80 percent",
  "brief": "Take a running collector, find the top metrics by series count, and drop the dimensions nobody groups by. Keep a query you rely on answering the same question, and show the numbers.",
  "time": "A weekend",
  "stack": "Splunk OTel Collector, Observability Cloud API, a dashboard you already have",
  "steps": [
   {"text": "Measure the top metrics by series count, which is the bill and the query time in one number.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN" "https://api.us1.signalfx.com/v2/metrictimeseries?limit=200" \
  | jq '[.results[] | .metric] | group_by(.) | map({metric: .[0], series: length}) | sort_by(-.series) | .[0:5]'"""},
   {"text": "For each top metric, list the dimensions and count their values, and mark the unbounded ones.",
    "code": r"""# container_id 41,220 values, kubernetes_pod_name 18,402, service.name 40
# only one of those three is something you group by"""},
   {"text": "Drop them in the collector, restart, and wait for the series to age out.",
    "code": r"""processors:
  attributes:
    actions: [{key: container_id, action: delete}, {key: kubernetes_pod_name, action: delete}]"""},
   {"text": "Check the same dashboard still answers, and record the series count and load time.",
    "code": r"""# before: 92,418 series, 61s to first paint
# after:    40 series, 1.4s to first paint"""},
   {"text": "Write the guard: a monthly series count review and a rule that a new dimension needs a reason.",
    "code": r"""# alert when series count for any metric grows more than 50 percent week over week"""}],
  "done": ["Series count down by at least 80 percent, measured with the same query.",
           "The query you rely on still answering the same question.",
           "The change made at the collector, so new charts inherit it.",
           "A written rule about new dimensions, and a check that watches for growth."],
  "learn": "That cost and query speed are the same lever in a dimensional store, and that the lever is pulled at the agent rather than in the dashboard."},
 {"title": "Detectors that survive a deploy and a quiet night",
  "brief": "Write three detectors for one service: latency, error rate and no data. Then prove they behave across two deploys, one injected fault and one quiet period, with no mutes left behind.",
  "time": "A weekend",
  "stack": "Observability Cloud, Terraform or the API, a small service you can break on purpose",
  "steps": [
   {"text": "Write the latency detector on the worst entity, not the average, with a duration longer than a rollout.",
    "code": r"""signal = data('service.request.duration.nanoseconds.p99',
  filter=filter('sf_service','demo')).max(over='10m')
detect(when(signal > 1500000000, lasting='15m')).publish('critical')"""},
   {"text": "Write the error rate with a volume guard, so three requests cannot be a critical.",
    "code": r"""errors = data('service.request.duration.nanoseconds.count',
  filter=filter('sf_service','demo') and filter('sf_error','true')).sum(over='5m')
total = data('service.request.duration.nanoseconds.count', filter=filter('sf_service','demo')).sum(over='5m')
detect(when((errors/total).scale(100) > 1 and total > 50, lasting='10m')).publish('critical')"""},
   {"text": "Write the no data detector, which is the one every team forgets.",
    "code": r"""signal = data('service.request.duration.nanoseconds.count', filter=filter('sf_service','demo')).count()
detect(when(signal == 0, lasting='10m')).publish('critical')"""},
   {"text": "Run the four tests: two deploys, one injected fault, one quiet period, one stopped collector.",
    "code": r"""# deploys: 0 incidents
# injected latency: 1 incident, cleared automatically
# quiet period: 0 incidents, because of the volume guard
# collector stopped: 1 no data incident in 10 minutes"""},
   {"text": "Check the mute list is empty and the detectors are in code, so the next change is reviewed.",
    "code": r"""curl -s -H "X-SF-Token: $API_TOKEN" "https://api.us1.signalfx.com/v2/detector?limit=100" \
  | jq '[.results[] | select(.mute == true)] | length'
# 0"""}],
  "done": ["Three detectors, each tested against the case that would make it wrong.",
           "Zero incidents from deploys, exactly one from a real fault.",
           "A no data detector that fires when the collector stops.",
           "An empty mute list, and the detectors in version control."],
  "learn": "That a detector is only trustworthy once it has been tested against its own failure modes, and that the no data case is the one that hides everything else."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "A metrics pipeline with detectors on top": {
  "svg": chain([
   {"t": "Host or cluster", "s": "a collector reads metrics and traces, and adds dimensions", "f": "fails here: the collector is running with the wrong realm, so everything is sent to a region the org does not read"},
   {"t": "Gateway endpoint", "s": "authenticates the access token and buffers", "f": "fails here: a rotated token returns 401 and the collector drops payloads while the dashboards go flat"},
   {"t": "Ingest", "s": "validates the name and dimensions, applies filter and metricization rules", "f": "fails here: an unbounded dimension multiplies the series count before anything can be queried"},
   {"t": "Metrics store", "s": "stores each series against its dimension set, for aggregation", "f": "fails here: retention and series count decide both the bill and how fast a query returns"},
   {"t": "SignalFlow", "s": "the query engine behind charts, dashboards and detectors", "f": "fails here: a chart with no filter and a fine resolution asks for millions of points"},
   {"t": "Detector and team", "s": "a program with a condition and a duration, routed to a team", "f": "fails here: no clear condition, or a mute with no end date, so the incident never closes or never pages"},
  ]),
  "caption": "Six hops from a host to a page, and the failure each one produces.",
  "steps": steps(
   ("Host or cluster", "runs a collector that reads metrics and traces and attaches dimensions", "measurements with a timestamp and a dimension set", "a collector pointed at the wrong realm accepts the config and sends to a region your org never reads, which looks exactly like an agent that is not running"),
   ("Gateway endpoint", "authenticates the access token and buffers bursts before ingest", "authenticated payloads, or a rejection", "a rotated token returns 401 and the collector drops data after its buffer fills, so the first sign is a flat dashboard rather than an error anyone reads"),
   ("Ingest", "validates metric names and dimensions, applies filter and metricization rules, and writes", "series in the store, and a count that becomes the bill", "one unbounded dimension turns thousands of series into hundreds of thousands, and every chart that touches that metric pays for it"),
   ("Metrics store", "keeps each series with its dimension set, indexed for aggregation over time", "queryable series with retention attached", "retention is a tier rather than a setting, so a query over a longer window returns nothing and looks like an outage"),
   ("SignalFlow", "runs the program behind every chart and detector as a stream of transformations", "a published stream: a graph, or a rule evaluation", "a program with no filter and a ten second resolution over seven days asks for millions of points, and the browser gives up before the store does"),
   ("Detector and team", "evaluates the program on a schedule, opens an incident when the condition holds, and routes it", "an incident, a notification, and a record", "with no clear condition the incident never closes, and with an open ended mute it never opens, and both look like a quiet system"),
  ),
 },
 "Detectors: static, sudden change, historical anomaly": {
  "svg": chain([
   {"t": "Program", "s": "a SignalFlow pipeline that produces the signal", "f": "fails here: the signal is an average across entities, so one bad replica is invisible"},
   {"t": "Condition", "s": "a threshold, a severity and a duration", "f": "fails here: a duration shorter than a scrape interval opens on a single sample"},
   {"t": "Evaluation", "s": "the program is evaluated on a schedule against the series it matches", "f": "fails here: a wide series set opens one incident per pod"},
   {"t": "Incident", "s": "an open event with a severity, routed to a team", "f": "fails here: the incident has no owner because the rule names no team"},
   {"t": "Clear condition", "s": "closes the incident when the signal recovers", "f": "fails here: no clear condition, so the incident stays open and the channel becomes noise"},
   {"t": "The rotation", "s": "acts on what reaches them, and stops reading what does not", "f": "fails here: a mute with no end date means the next real incident is silent"},
  ]),
  "caption": "A detector's whole life, and the six points where it stops being useful.",
  "steps": steps(
   ("Program", "computes the signal with the transformations you chose: mean, max, percentile, rate, or a ratio", "a stream of values per series", "an average across every pod hides the pinned replica, so the detector is green while one instance is on fire"),
   ("Condition", "applies a threshold, a severity and a duration to the stream", "a breach, once the duration is satisfied", "a duration shorter than the collection interval opens on a single noisy sample, which is how a detector earns a reputation for lying"),
   ("Evaluation", "runs on a schedule against every series the program matches", "one evaluation per series, per interval", "a program with no filter over thousands of series opens thousands of incidents for one problem, and the page storm is worse than the outage"),
   ("Incident", "is created with a severity and routed through a notification target", "a message to a team, a Slack channel, or an on-call tool", "a rule that names no team produces an incident nobody is told about, and the detector looks like it works in the UI"),
   ("Clear condition", "closes the incident when the signal recovers, so the state matches reality", "a closed incident, and a history that can be trusted", "without one, the incident stays open after the fix, and the next real problem is indistinguishable from the stale one"),
   ("The rotation", "triages what reaches them and stops reading what does not", "an action, or a mute", "a mute with no end date is a deleted alert nobody remembers deleting, and it is the most common reason a page did not happen"),
  ),
 },
}}

VIDEOS = {
 "A metrics pipeline with detectors on top": {
  "id": "ren4ohWzfck", "title": "Splunk Observability Cloud 101 | Beginner's Guide to Real-Time Monitoring & Observability",
  "channel": "Somerford Associates", "length": "22:25", "views": "7.5K",
  "why": "Twenty two minutes that walks the product as it is now: metrics, APM, detectors and the UI, which is the vocabulary a SignalFx page needs today. A small channel at 7.5K views, and the most complete current walkthrough.",
 },
 "Dimensions and metric time series: the series is the cost": {
  "id": "E0BaBbLeJjo", "title": "SignalFx Metrics - SignalFx.com",
  "channel": "SignalFx", "length": "3:19", "views": "2.3K",
  "why": "Three minutes from the company itself explaining dimensions and why a metric alone is not a series. It is eight years old and the model has not changed, which is exactly why it is still the clearest statement of it.",
 },
 "Charts and dashboards: the query behind the picture": {
  "id": "ik6hBFd7Pg4", "title": "Create real-time charts and dashboards with no context switching",
  "channel": "Splunk", "length": "2:35", "views": "3.5K",
  "why": "Two and a half minutes building a chart from a SignalFlow program, which shows that the picture is a query. Small at 3.5K views, and short enough to watch before you open the product.",
 },
 "Detectors: static, sudden change, historical anomaly": {
  "id": "2Gvw_DACcWc", "title": "Setup Detectors and Alerts for Actionable Insights",
  "channel": "Splunk", "length": "2:05", "views": "4.1K",
  "why": "Two minutes creating a detector with a condition, a severity and a notification, which is the whole loop. It does not cover clear conditions or anomaly detectors, so read the detector section on this page for the parts that decide whether an alert is trustworthy.",
 },
 "APM: traces, the service map and tag spotlight": {
  "id": "0vkrd9Mio9k", "title": "Code Deploy Confidently with NoSample Full Fidelity Distributed Tracing in Splunk APM",
  "channel": "Splunk", "length": "2:29", "views": "38.9K",
  "why": "It states the full fidelity tracing claim with a demo, which is the difference from a sampled tracer and the reason a trace is still there an hour later. The most viewed video here at 38.9K, and it is the vendor explaining its own differentiator.",
 },
 "The collector: receivers, processors and exporters": {
  "id": "Q40kemUcVKc", "title": "An Overview of the OpenTelemetry Collector's Configuration File",
  "channel": "Splunk", "length": "16:52", "views": "4.6K",
  "why": "Seventeen minutes on the three stages and how they wire together, which is the file every deployment lives or dies by. Small at 4.6K views, and it covers processors well enough to explain where you drop a dimension.",
 },
 "Alert routing: who hears about it, and when": {
  "id": "_s2qVS2jT9k", "title": "Splunk On-Call Integration with Splunk ITSI",
  "channel": "Splunk How-To", "length": "4:49", "views": "1.4K",
  "why": "Four minutes on routing incidents into Splunk On-Call with the team mapping, which is the part that decides whether a page reaches a person. It is framed around ITSI rather than Observability Cloud, and the routing model it shows is the same. Small channel at 1.4K views.",
 },
 "Cost and cardinality: what to drop before you send it": {
  "id": "m4NzHGVcORE", "title": "Create metricization rules for your data",
  "channel": "Splunk", "length": "0:27", "views": "283",
  "why": "Twenty seven seconds showing the rule that turns high volume events into a small number of metrics, which is the cheapest way to cut ingest. Very small at 283 views, and it is the only video here that touches the cost lever at all.",
 },
}
