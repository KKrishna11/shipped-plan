# -*- coding: utf-8 -*-
"""Deep page: Grafana."""

PAGE = {
    'title': 'Grafana',
    'standfirst': 'Grafana does not store your data. It queries something that does, and draws the answer. That one sentence explains both why it is everywhere and why so many dashboards are useless: the tool will happily draw whatever you ask for, including a chart that answers no question at all.',
    'what': {
     'plain': "Grafana connects to data sources: Prometheus, Loki, Postgres, Elasticsearch, a cloud provider's metrics API. A dashboard is a grid of panels, and a panel is a query plus a visualization. Variables make a dashboard reusable across services and environments. Alert rules can be defined in Grafana and evaluated against the same data sources, and annotations mark deploys and incidents on the timeline. Everything you see is fetched at view time, which is why a slow query is a slow dashboard and why a dashboard can be correct and still unusable.",
     'picture': 'An incident starts at 09:12. The on call engineer opens one dashboard and sees four things: the error ratio rising, the latency p99 rising with it, a deploy annotation at 09:10, and the version variable showing the new build. Thirty seconds later they have a hypothesis. That is the entire value of the tool, and it depends on someone having decided in advance which four panels belong on that dashboard, in that order, with the deploy annotations wired in.',
     'aside': 'The mental model: a dashboard is an argument, and each panel is a premise. A dashboard with forty panels is a data dump. A dashboard with six that answer the question the viewer actually has is worth more than the whole metrics stack behind it.',
    },
    'why': {
     'problem': "Every company ends up with several places numbers live: a metrics system, a log store, a database, a cloud billing API. Asking a question across them used to mean three tools and a spreadsheet. Grafana's contribution is one place to point all of them at, with a shared notion of time range, variables and annotations, so a question can be answered without exporting anything. It also became the de facto dashboard standard, which means a new engineer has usually seen the interface before.",
     'before': 'Before Grafana, each monitoring system had its own graphs, and a single incident meant three browser tabs with three different time ranges. The graph a vendor shipped was the graph you got, and the only way to change it was to change the vendor. Grafana separated the query from the drawing, which sounds small and changed the job: the person who knows the question can build the panel, and the metrics system stays a data source.',
     'aside': 'In an interview, the questions are about dashboard design and about the query behind a panel. Nobody is impressed by a screenshot. The person who can explain why their dashboard has a deploy annotation and a service variable has run an incident from one.',
    },
    'concepts': [
     {
      'name': 'What Grafana is: a query front end, and what that means',
      'body': 'Grafana stores almost nothing. A panel is a query plus a visualisation, and the data lives in whatever it points at: Prometheus, Loki, Postgres, a cloud monitoring API. When a dashboard loads, Grafana sends the queries, waits, and draws what comes back. Three consequences follow, and they explain most of the arguments about it. Query cost is yours, because every viewer of every panel triggers a query, so a dashboard open on a wall monitor is a permanent load on the data source. Nothing is precomputed, so a slow query is slow for every viewer, and the fix is usually a recording rule in the metrics system rather than a Grafana setting. And the dashboard is a document, not a program: the JSON holds panels, queries and layout, which is why it can be versioned, provisioned and reviewed like code. What Grafana adds on top is the join across sources, the templating, the alerting engine and the sharing, and that is genuinely a lot. But when a panel is wrong, the first question is always which query it ran.',
      'code': r"""# a panel is a query plus a visualisation, and both live in the dashboard JSON
{
  "type": "timeseries",
  "title": "checkout error ratio",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "targets": [{
    "expr": "sum(rate(http_requests_total{service=\"$service\", status=~\"5..\"}[5m])) / sum(rate(http_requests_total{service=\"$service\"}[5m]))",
    "legendFormat": "error ratio"
  }]
}

# the same panel, as Grafana actually runs it: one HTTP query to the data source,
# with the variable substituted at render time.
# curl -s 'http://prometheus:9090/api/v1/query' \
#   --data-urlencode 'query=sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m])) / sum(rate(http_requests_total{service="checkout"}[5m]))'""",
      'lang': 'json',
     },
     {
      'name': 'Data sources and the query editor: one panel, one query, one language',
      'body': "A data source is a named connection plus a query language, and the uid in the panel is what binds them. Two settings decide how it behaves in practice. Access mode decides whether the browser talks to the data source directly or Grafana proxies the request, and proxying is what keeps credentials on the server and makes the data source reachable from inside your network. Rate limits and timeouts on the data source decide what happens when ten people open a heavy dashboard at once: without them, the dashboard becomes the outage. A panel can hold several queries, which is how you compare two metrics or join across two sources, and each query is billed separately against the data source. The editor's job is to show you the language the source actually speaks, so the useful skill is not Grafana's UI but PromQL, LogQL or SQL. When a panel shows something strange, copy the query into the source's own UI and run it there: if it disagrees, the panel is transforming or time-shifting what you think you are looking at.",
      'code': '''# provisioning/datasources/prom.yaml: one file per source, in git
apiVersion: 1

datasources:
  - name: prom-main
    uid: prom-main                 # the uid the panels and alerts refer to
    type: prometheus
    access: proxy                  # Grafana calls Prometheus, not the browser
    url: http://prometheus.monitoring.svc:9090
    isDefault: true
    jsonData:
      httpMethod: POST             # long queries belong in a body, not a URL
      timeInterval: 30s            # the scrape interval, used by $__rate_interval
      timeout: 30
    secureJsonData: {}             # tokens and passwords go here, never in jsonData

  - name: loki-main
    uid: loki-main
    type: loki
    access: proxy
    url: http://loki.monitoring.svc:3100''',
      'lang': 'yaml',
     },
     {
      'name': 'Panels and a first dashboard: the parts that make a chart readable',
      'body': 'A chart is read in about two seconds or not at all, and four settings decide which. Units, because a raw number on an axis is a puzzle and a percentage or a duration is an answer. A time range that matches the question, because a default of last six hours hides a weekly pattern and a default of thirty days hides an incident. Thresholds and colour that mean something, so red is a state rather than decoration. And a legend that names the series rather than repeating the query. The panel type follows the question: a time series for a rate over time, a stat or gauge for the one number someone checks, a table for the list they will act on, a heatmap for a distribution. The failure mode is a dashboard that answers no question: forty panels, all of them green, none of them telling you whether the service is healthy. Start from the decision the viewer has to make in the first ten seconds, and delete every panel that does not serve it.',
      'code': r'''{
  "type": "timeseries",
  "title": "checkout latency (p50 / p95 / p99)",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "fieldConfig": {
    "defaults": {
      "unit": "s",                                  // seconds, not milliseconds of mystery
      "custom": {"lineWidth": 1, "fillOpacity": 0},
      "thresholds": {"mode": "absolute", "steps": [
        {"color": "green", "value": null},
        {"color": "orange", "value": 0.5},
        {"color": "red", "value": 1.0}
      ]}
    },
    "overrides": []
  },
  "options": {
    "legend": {"displayMode": "table", "placement": "right", "calcs": ["last", "max"]},
    "tooltip": {"mode": "multi"}
  },
  "targets": [
    {"expr": "histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"$service\"}[$__rate_interval])))", "legendFormat": "p50"},
    {"expr": "histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"$service\"}[$__rate_interval])))", "legendFormat": "p95"},
    {"expr": "histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"$service\"}[$__rate_interval])))", "legendFormat": "p99"}
  ]
}''',
      'lang': 'json',
     },
     {
      'name': 'Dashboard design: RED and USE, and what a dashboard is for',
      'body': 'A dashboard exists to answer a question under time pressure, and the frameworks are just a way to make sure the questions are covered. RED for request-driven services: rate, errors, duration, per endpoint, which is what tells you whether users are affected. USE for resources: utilisation, saturation, errors, per resource, which is what tells you why. The layout that works follows the debugging path rather than the alphabet: the top row answers "is it broken" with one number each for traffic, errors and latency; the second row breaks it down by service or endpoint; the third row is the dependency and resource view that explains the cause. Every panel should link somewhere: to the logs filtered to the same window, to the trace, to the runbook. A dashboard that only shows numbers makes the viewer reconstruct the context at 3am. And an SLO panel belongs at the top, because "99.2% of requests in the last 30 days" is the number that decides whether anyone is on call about it.',
      'code': '''# the top row of an on-call dashboard, as PromQL, one query per panel
# 1. is traffic normal?
sum(rate(http_requests_total{service="$service"}[5m]))

# 2. are users seeing errors?
sum(rate(http_requests_total{service="$service", status=~"5.."}[5m]))
  /
sum(rate(http_requests_total{service="$service"}[5m]))

# 3. how slow is it at the tail?
histogram_quantile(0.99,
  sum by (le) (rate(http_request_duration_seconds_bucket{service="$service"}[5m])))

# 4. the number that decides whether it matters: the SLO burn rate
#    (error rate over the window) / (1 - SLO)
(
  sum(rate(http_requests_total{service="$service", status=~"5.."}[1h]))
    / sum(rate(http_requests_total{service="$service"}[1h]))
) / (1 - 0.999)

# 5. saturation, the reason behind the symptom
max by (instance) (rate(node_cpu_seconds_total{mode!="idle"}[5m]))''',
      'lang': 'bash',
     },
     {
      'name': 'Variables and templating: one dashboard for forty services',
      'body': "A dashboard variable is a query whose result becomes a dropdown, and it is the difference between one dashboard and forty copies. The mechanics that matter: a query variable runs a query against a data source, which means it costs a query on every load unless it is set to refresh only on dashboard load; multi-value turns the value into a list that the panel query has to handle with a regex match or an `in` clause; and a chained variable filters its options by the previous one, which is how you get environment then service then instance without three dashboards. Two traps. `$__all` in a multi-value variable expands to every option, which on a large label is a query that returns everything and a legend nobody can read. And a variable that changes the number of series changes the panel's cost, so a dashboard that is fine with one service can time out when someone selects all forty. Name variables for the thing they filter, and set a sensible default that is cheap.",
      'code': r'''# a chained set of variables, then a panel that uses all three
{
  "templating": {"list": [
    {"name": "env", "type": "query", "datasource": {"type": "prometheus", "uid": "prom-main"},
     "query": "label_values(up, env)", "refresh": 1, "includeAll": false},

    {"name": "service", "type": "query", "datasource": {"type": "prometheus", "uid": "prom-main"},
     "query": "label_values(up{env=\"$env\"}, service)", "refresh": 1, "includeAll": true, "multi": true},

    {"name": "instance", "type": "query", "datasource": {"type": "prometheus", "uid": "prom-main"},
     "query": "label_values(up{env=\"$env\", service=~\"$service\"}, instance)", "refresh": 2}
  ]},
  "panels": [{
    "type": "timeseries",
    "title": "requests per second",
    "targets": [{
      "expr": "sum by (service) (rate(http_requests_total{env=\"$env\", service=~\"$service\", instance=~\"$instance\"}[5m]))",
      "legendFormat": "{{service}}"
    }]
  }]
}

# refresh: 1 = on dashboard load, 2 = on time range change. a query variable with
# refresh 0 never updates, which is the setting that makes a dropdown lie for a day.''',
      'lang': 'json',
     },
     {
      'name': 'Alerting: Grafana as the rule engine, and its limits',
      'body': "Grafana's alerting evaluates a query on a schedule, compares it to a condition, and notifies a contact point through a notification policy. The parts that decide whether it is usable: the evaluation interval and the pending period, because a rule that fires on a single bad scrape is a rule everyone mutes; the grouping, because one broken dependency should be one notification rather than two hundred; and the silence, which is the feature that keeps people from muting the whole channel. The limit is architectural: Grafana evaluates the rule from its own process, against the data source, so if Grafana is down, nothing alerts, and the query cost lands on the data source every interval. That is why teams split: recording and alerting rules in Prometheus for the metrics that must fire during a Grafana outage, Grafana alerts for the cross-source and multi-condition cases it is uniquely good at. Either way, the alert should point at a runbook, and the runbook should be reachable from the notification.",
      'code': '''# a Grafana alert rule, provisioned, with a pending period and a real query
apiVersion: 1
groups:
  - orgId: 1
    name: checkout
    folder: SLOs
    interval: 1m
    rules:
      - uid: checkout-error-ratio
        title: Checkout error ratio above 2% for 10m
        condition: C
        for: 10m                         # pending period: a single bad scrape cannot fire it
        data:
          - refId: A
            relativeTimeRange: {from: 900, to: 0}
            datasourceUid: prom-main
            model:
              expr: |
                sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
                  / sum(rate(http_requests_total{service="checkout"}[5m]))
          - refId: C
            datasourceUid: __expr__
            model: {type: threshold, expression: A, conditions: [{evaluator: {params: [0.02], type: gt}}]}
        labels: {severity: page, service: checkout}
        annotations:
          summary: Checkout is failing more than 2% of requests
          runbook_url: https://runbooks.example.com/checkout-errors''',
      'lang': 'yaml',
     },
     {
      'name': 'Logs, metrics and traces in one place: the correlation view',
      'body': "The value of one tool for three signals is the jump between them, and the jump only works if the data carries the keys. Three links do most of the work. A metric panel to logs: a derived field or a data link that turns the panel's time range and labels into a Loki query, so the logs for that spike are one click away. A log line to a trace: a trace id in the log line, extracted by a regex, linked to the tracing data source, so the request that failed is visible rather than inferred. A trace to its spans: the trace view in Grafana queries the tracing back end by id and shows the waterfall, including the span that took the time. All three depend on instrumentation that puts the same identifiers in the metrics, the logs and the traces: a service label, an environment, a trace id. If those are inconsistent, Grafana shows three panes of unrelated data and the correlation is a manual search, which is the state most teams are in and the reason they think the feature does not work.",
      'code': r'''# a Loki query that becomes a data link from a panel: the same window, the same labels
{service="checkout", env="$env"} |= "error" | json | line_format "{{.msg}}"

# a derived field on the Loki data source turns a trace id in the log into a link
{
  "datasourceUid": "loki-main",
  "matcherRegex": "trace_id=(\\w+)",
  "url": "${__value.raw}",
  "urlDisplayLabel": "Open trace",
  "datasourceUid_target": "tempo-main"     # the tracing data source to open
}

# and the metrics side: an exemplar carries the trace id with the sample
# promql: histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))
# with exemplars enabled on the panel, a spike point becomes a click-through to its trace''',
      'lang': 'bash',
     },
     {
      'name': 'Dashboards as code: provisioning, git sync, and why hand-built dashboards rot',
      'body': "A dashboard built in the UI is a JSON document in Grafana's database with no review, no history and no owner, and it drifts the moment two people edit it. Provisioning fixes that: dashboards, data sources and alert rules load from files at startup, so the file is the source of truth and the UI edit is either forbidden or discarded. Three levels of rigour are worth knowing. File provisioning with a folder per team, mounted from a config map, which is the cheapest thing that works. A JSON dashboard checked into git and deployed by CI, which gives review and rollback. Terraform or the Grafana API, which also manages folders, permissions and alert rules as resources, and is what you want when there are fifty dashboards and four teams. Whichever you pick, the same rules apply: one dashboard per file, the data source referenced by uid rather than name, and a CI check that the JSON parses and the queries reference a data source that exists, because a dashboard that fails to load is an outage in the tool you use to see outages.",
      'code': '''# grafana.ini / deployment env: load everything from disk, and stop UI edits drifting
# [paths]
#   provisioning = /etc/grafana/provisioning
#
# provisioning/dashboards/default.yaml
apiVersion: 1
providers:
  - name: platform
    orgId: 1
    folder: Platform
    type: file
    disableDeletion: true          # a deleted file must not delete the dashboard silently
    allowUiUpdates: false          # the file is the source of truth
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards

# then the dashboard itself is one JSON file per dashboard, in git:
#   dashboards/checkout-latency.json
# and CI can check it before merge:
#   jq -e '.panels | length > 0' dashboards/*.json
#   jq -r '.panels[].datasource.uid' dashboards/*.json | sort -u   # must exist''',
      'lang': 'yaml',
     },
     {
      'name': 'Transformations: joining and reshaping after the query',
      'body': "A transformation is a step applied to query results inside Grafana, after the data source has answered and before the panel draws. That placement explains both its power and its cost. It is how you join two data sources in one panel, reduce a time series to a single number, rename fields, merge series that differ only by label, or calculate a new column from two others. It is also client-side work: the browser receives every row and processes it, so a transformation over a query that returns a hundred thousand rows is a slow panel on the viewer's laptop, and the fix is a query that returns fewer rows. The common shapes are merge (stack results and join on a field), reduce (series to a value, with the reducer you choose), organize fields (rename, hide, reorder, change units), and calculate (arithmetic across fields). Two habits: name the transformation step so the next person can read the chain, and check the table view rather than the graph, because a wrong join looks like a plausible chart.",
      'code': '''{
  "type": "table",
  "title": "orders by region with conversion rate",
  "transformations": [
    {"id": "merge", "options": {}},                     // join the two queries on region
    {"id": "organize", "options": {
      "excludeByName": {"Time": true},
      "renameByName": {"Value #A": "orders", "Value #B": "sessions"}
    }},
    {"id": "calculateField", "options": {
      "alias": "conversion",
      "mode": "binary",
      "binary": {"left": "orders", "operator": "/", "right": "sessions"},
      "replaceFields": false
    }},
    {"id": "sortBy", "options": {"sort": [{"field": "conversion", "desc": true}]}}
  ],
  "targets": [
    {"refId": "A", "expr": "sum by (region) (orders_total)"},
    {"refId": "B", "expr": "sum by (region) (sessions_total)"}
  ]
}

# transformations run in the browser on the returned rows: keep the queries narrow,
# and read the table view when a join looks wrong, because a chart hides a bad merge.''',
      'lang': 'json',
     },
     {
      'name': 'Repeating panels and rows: one definition, many instances',
      'body': 'A repeating panel takes a variable and renders one copy per selected value, which is how you get a panel per service or per instance from one definition. Repeating rows do the same at the row level, so a whole block of panels repeats together, which is usually what you want for a per-service breakdown. The mechanics: the panel or row has a repeat variable, the variable must be multi-value, and each copy receives the single value as its variable. Two costs follow and both bite. Every copy is a query, so a variable with forty options is forty queries per refresh, on the data source and on the browser, which is how a dashboard becomes the load. And the layout is fixed: copies flow in a grid, so a repeat over a label with an unstable set of values produces a dashboard that looks different every hour. Repeat for a small, stable set, such as environments or a handful of critical services, and use a single panel with the variable as a label filter when the set is large or changes.',
      'code': r'''{
  "type": "row",
  "title": "service: $service",
  "repeat": "service",              // one row per selected value of a multi-value variable
  "collapsed": false,
  "panels": [
    {"type": "timeseries", "title": "$service rps",
     "targets": [{"expr": "sum(rate(http_requests_total{service=\"$service\"}[5m]))"}]},
    {"type": "timeseries", "title": "$service errors",
     "targets": [{"expr": "sum(rate(http_requests_total{service=\"$service\", status=~\"5..\"}[5m]))"}]}
  ]
}

# cost: panels x repeats x viewers x refresh. a repeat over 40 services is 80 queries
# per refresh, per viewer. for a set that large, use one panel with
# legendFormat "{{service}}" and the variable as a filter, not a repeat.''',
      'lang': 'json',
     },
     {
      'name': 'No-data and error states: the panel that shows nothing is lying',
      'body': 'Three different things look like an empty chart and mean three different things: the query returned no series, the query returned zeros, and the query failed. A dashboard that renders all three as a blank panel is a dashboard that hides its own outage, which is the failure people discover during an incident. The settings that separate them: a panel\'s no-value setting, so a missing series reads as "no data" rather than as a zero line at the bottom of the graph; an explicit error state, because a 4xx from the data source is not the same as an empty result; and an annotation or a panel that shows the last successful query time, so a stale dashboard is visible as stale. On the alerting side the same distinction is a setting: an alert rule\'s no-data state can be Ok, NoData or Alerting, and the default is the one that quietly stops firing when the exporter dies. Choose it deliberately: a rule about a service that must always report should treat no data as a failure.',
      'code': r'''{
  "type": "stat",
  "title": "checkout p99",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "fieldConfig": {"defaults": {
    "unit": "s",
    "noValue": "no data",                 // not 0, not an empty box
    "color": {"mode": "thresholds"},
    "thresholds": {"mode": "absolute", "steps": [
      {"color": "green", "value": null}, {"color": "red", "value": 1.0}]}
  }},
  "targets": [{
    "expr": "histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"checkout\"}[5m])))"
  }]
}

# the alert side: no data is a decision, not a default
#   noDataState: Alerting    -> the exporter died, and that is the incident
#   noDataState: OK          -> the query is allowed to return nothing
#   execErrState: Alerting   -> the query broke; someone should know''',
      'lang': 'json',
     },
     {
      'name': 'Unified alerting versus Prometheus alert rules',
      'body': "There are two alert engines in a Grafana stack and they are not the same thing. Prometheus evaluates its own rules against its own data, holds the state in its own process, and fires to Alertmanager; Grafana can display those alerts, but it is not what evaluates them. Grafana's unified alerting evaluates rules itself, against any configured data source, with its own state in Grafana's database, its own contact points and its own silences. The trade is real. Prometheus rules keep working when Grafana is down, are versioned with the metrics config, and cost nothing extra in query load, but they can only see Prometheus data. Grafana rules can combine a Prometheus metric with a SQL row and a Loki count, and they get the nicer routing UI, but they stop when Grafana stops and every evaluation is a query against the source. Most teams end up with both: infrastructure alerts in Prometheus, because they must fire during a tooling outage, and business or cross-source alerts in Grafana, where the multi-source query is the whole point.",
      'code': '''# Prometheus: the rule lives with the metrics, and fires even if Grafana is down
groups:
  - name: checkout.rules
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
            / sum(rate(http_requests_total{service="checkout"}[5m])) > 0.02
        for: 10m
        labels: {severity: page}
        annotations:
          summary: Checkout error ratio above 2% for 10 minutes

# Grafana unified alerting: the same idea, but it can join a metric to a SQL row
#   data:  A = prometheus error ratio, B = postgres open_incidents, C = math A > 0.02 && B == 0
#   state lives in Grafana's database, evaluation stops if Grafana stops
#
# rule of thumb: if the alert must fire while Grafana is unavailable, it belongs in
# Prometheus. if it needs two sources, it belongs in Grafana.''',
      'lang': 'yaml',
     },
     {
      'name': 'Exemplars: the click from a spike to the request that caused it',
      'body': 'An exemplar is a sample with an extra label attached, and in practice that label is a trace id: the histogram bucket that recorded a slow request carries the id of that request. Grafana draws them as small markers on a time series, and clicking one opens the trace in the tracing data source, which is the shortest path from "p99 spiked at 14:03" to "this query was slow". Two conditions make it work. The metrics system has to store exemplars, which for Prometheus means the scrape and the storage have to support them and the client library has to attach them; a histogram without exemplars shows nothing to click. And the panel has to have exemplars enabled and a tracing data source configured, otherwise the marker is decoration. The cost is small, one exemplar per bucket per scrape at most, but it is not free, so enable it on the histograms that matter rather than on every metric. The payoff is the incident conversation: instead of "find me a slow request around then", it is one click.',
      'code': r'''# the panel: exemplars on, and a tracing data source to open them in
{
  "type": "timeseries",
  "title": "checkout latency with exemplars",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "options": {"legend": {"displayMode": "list"}},
  "fieldConfig": {"defaults": {"unit": "s", "custom": {"lineWidth": 1}}},
  "targets": [{
    "expr": "histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service=\"checkout\"}[5m])))",
    "exemplar": true,
    "legendFormat": "p99"
  }]
}

# the app side: attach the trace id when the observation is recorded
#   histogram = prometheus_client.Histogram("http_request_duration_seconds", "latency", ["service"])
#   histogram.labels(**labels).observe(duration)   # with exemplars enabled on the client
#
# Prometheus has to be started with exemplar storage enabled, otherwise the marker
# never reaches Grafana and the panel looks exactly the same.''',
      'lang': 'json',
     },
     {
      'name': 'SSO and authentication: who can see which dashboard',
      'body': "Grafana's auth has three layers and confusing them is how a dashboard leaks. Authentication is who you are: OAuth or SAML through the company identity provider, with the generic OAuth config or a provider-specific one, and role mapping that turns an IdP group into a Grafana role. Authorisation is what you can see: organisations, folders and permissions, where a team gets edit on its own folder and view on the shared one. And machine access is how automation talks to it: a service account token for provisioning and API calls, scoped to a role, never a personal API key, because a personal key dies with the person and has their permissions. The two settings people regret: anonymous access, which is the right answer for a wallboard on a trusted network and the wrong one anywhere else, and a default role of Editor, which lets every viewer change the dashboards. Set the default to Viewer, map groups deliberately, and keep one admin account with a break-glass password.",
      'code': r'''# grafana.ini: SSO, group mapping, and a default that cannot edit
[auth.generic_oauth]
enabled = true
name = Company SSO
client_id = grafana
scopes = openid profile email groups
auth_url = https://idp.example.com/oauth2/authorize
token_url = https://idp.example.com/oauth2/token
role_attribute_path = contains(groups[*], 'platform-oncall') && 'Admin' || 'Viewer'
allow_sign_up = true

[users]
default_role = Viewer            # a new user can read, not edit
auto_assign_org_role = Viewer
allow_anonymous = false          # true only for a wallboard on a trusted network

[auth.anonymous]
enabled = false
org_role = Viewer

# machine access: a service account with a role, not a personal API key
#   curl -X POST -H "Authorization: Bearer $GRAFANA_SA_TOKEN" \
#     https://grafana.example.com/api/dashboards/db -d @dashboard.json''',
      'lang': 'bash',
     },
     {
      'name': 'Snapshots and sharing: the dashboard that leaves the building',
      'body': 'There are three ways to share a Grafana view and they leak different things. A snapshot is a rendered copy: the data is captured into the snapshot, so it is immutable and viewable without the data source, which is why it is the right artefact to attach to an incident review. The catch is that the snapshot contains the data, so a snapshot of a customer-facing dashboard can contain customer data, and a local snapshot is a file you control while a Grafana-hosted one is a link. A public dashboard shares a live dashboard, with the queries running on each view, which is fine for a marketing status page and wrong for anything with a secret in a label. And a panel export or an image is the lowest-risk option for a chat message, because it is a picture rather than a query. The rule that keeps this simple: share snapshots for history, public dashboards only for data you would publish, and never a link to a dashboard that requires login and then paste its JSON into a ticket.',
      'code': r'''# a snapshot: the data is captured, so the link keeps working after the incident
curl -s -X POST -H "Authorization: Bearer $GRAFANA_SA_TOKEN" \
  -H "Content-Type: application/json" \
  https://grafana.example.com/api/snapshots \
  -d '{
    "dashboard": '"$(cat dashboards/checkout-latency.json)"',
    "name": "checkout latency 2026-03-01 14:00-14:30",
    "expires": 604800
  }'
# -> {"url": "https://grafana.example.com/dashboard/snapshot/abc123", "deleteUrl": "https://grafana.example.com/api/snapshots-delete/abc123"}

# public dashboard: a live view, queries run per visitor, data is not captured
#   enabled per dashboard, and the query results are what anyone with the link sees.
#   enable it only when the data is publishable: no customer ids in labels, no PII.

# an image is the safest thing to paste into a ticket
#   curl -H "Authorization: Bearer $GRAFANA_SA_TOKEN" \
#     'https://grafana.example.com/render/d/checkout/checkout-latency?width=1200&from=now-1h' \
#     -o checkout.png''',
      'lang': 'bash',
     },
     {
      'name': 'Query cost and performance: the dashboard is a query amplifier',
      'body': "The load a dashboard puts on a data source is panels times queries per panel times viewers times refresh rate, and it is easy to build a dashboard that is a denial of service against your own metrics system. Four levers, in order of effect. The time range and the step: a thirty-day range at a fifteen-second step asks for a hundred thousand points per series, so set a minimum step or use the interval variable rather than a fixed one. The refresh interval: auto-refresh every five seconds on a wall monitor is 17,000 queries a day per panel, and most of them answer a question nobody is asking. Recording rules: precompute the expensive aggregation in the metrics system, and let the dashboard query the result, which also makes the panel fast for every viewer. And caching at the data source or in Grafana, which helps repeated identical queries and not much else. The measurement is the data source's own query log, not the panel's render time, because the panel can be fast while the query is expensive.",
      'code': r'''# a panel that is cheap by construction
{
  "type": "timeseries",
  "title": "orders per minute (from a recording rule)",
  "interval": "1m",                        // one point per minute, whatever the range
  "maxDataPoints": 800,                    // the panel's own cap on points
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "targets": [{"expr": "job:orders_per_minute:rate5m{service=\"$service\"}", "legendFormat": "orders/min"}]
}

# the recording rule that makes it cheap for every viewer, evaluated once
# groups:
#   - name: orders.recording
#     interval: 1m
#     rules:
#       - record: job:orders_per_minute:rate5m
#         expr: sum by (service) (rate(orders_total[5m])) * 60

# cost arithmetic to do before publishing a dashboard:
#   panels * queries_per_panel * viewers * (3600 / refresh_seconds) queries per hour
#   a 20-panel dashboard at 5s refresh, open on one wall monitor:
#     20 * 1 * 1 * 720 = 14,400 queries per hour, for a screen nobody is reading''',
      'lang': 'json',
     },
    ],
    'worked': [
     {
      'title': 'The dashboard nobody could read at 03:00',
      'problem': 'A service dashboard has forty panels, built up over two years by whoever needed a graph. During an incident the on call engineer scrolls through it, cannot tell which lines are which, and ends up querying Prometheus directly instead.',
      'steps': [
       {
        'text': 'Count the panels and check how many were opened in the last month, which turns a taste argument into data.',
        'code': '''# 40 panels; usage analytics show 6 opened in the last 30 days
# and those 6 are the first four plus two latency panels''',
        'lang': 'bash',
       },
       {
        'text': 'Rewrite the top of the dashboard as the incident path, in the order a person looks.',
        'code': '''# 1 error ratio (with the objective as a threshold line)
# 2 latency p50/p95/p99 on one panel
# 3 request rate (a traffic drop looks like health)
# 4 saturation: queue depth
# 5 annotations: deploys and incidents on every panel''',
        'lang': 'bash',
       },
       {
        'text': 'Fix the three defaults that make a panel unreadable: title, unit, legend.',
        'code': '''"title": "checkout error ratio",
"fieldConfig": {"defaults": {"unit": "percentunit",
  "thresholds": {"mode": "absolute", "steps": [
    {"color": "green", "value": null}, {"color": "red", "value": 0.02}]}}},
"options": {"legend": {"displayMode": "list", "calcs": ["last", "max"]}}''',
        'lang': 'json',
       },
       {
        'text': 'Move the remaining thirty-four panels into a collapsed row called Archive, so they exist and are not in the way.',
        'code': '{"type": "row", "title": "Archive (rarely used)", "collapsed": true}',
        'lang': 'json',
       },
       {
        'text': 'Ask the next person who runs an incident whether they left the page, which is the only review that counts.',
        'code': '''# after: "I found it in the first two panels and the deploy annotation"
# that sentence is the requirement, and it is testable''',
        'lang': 'bash',
       },
      ],
      'final': 'Six panels on the incident path, units and thresholds on every one, an annotation layer, and the rest collapsed rather than deleted.',
     },
     {
      'title': 'Forty copies of the same dashboard',
      'problem': 'Each service has its own copy of the same dashboard. A fix to one panel is applied to four of them. During an incident the engineer opens the copy for the affected service and finds it is the one that still has the old query.',
      'steps': [
       {
        'text': 'Diff two copies to see how much is genuinely different, which is usually one label.',
        'code': '''diff <(jq -S . svc-a.json) <(jq -S . svc-b.json) | head -20
# the only real difference: service="svc-a" vs service="svc-b"''',
        'lang': 'bash',
       },
       {
        'text': 'Add a variable sourced from the metric labels, so the service is a dropdown rather than a copy.',
        'code': '''{"name": "service", "type": "query",
 "datasource": {"type": "prometheus", "uid": "prom-main"},
 "query": "label_values(http_requests_total, service)",
 "includeAll": true, "multi": true, "refresh": 2}''',
        'lang': 'json',
       },
       {
        'text': 'Replace the hardcoded label in every panel with the variable, and check one panel per type.',
        'code': '''sum(rate(http_requests_total{service=~"$service"}[5m]))
histogram_quantile(0.99, sum by (le, service) (rate(http_request_duration_seconds_bucket{service=~"$service"}[5m])))''',
        'lang': 'promql',
       },
       {
        'text': 'Delete the copies, and keep one link per service that pre-selects the variable.',
        'code': '''# /d/checkout?var-service=svc-a   <- one URL per service, one dashboard
# and the forty copies removed, so there is nothing left to drift''',
        'lang': 'bash',
       },
      ],
      'final': 'One dashboard with a service variable, forty copies deleted, and links that pre-select the service so nobody has to know the interface.',
     },
     {
      'title': 'The dashboard that took nine seconds to load',
      'problem': 'A Grafana dashboard takes nine seconds to open and times out during incidents. The data source is healthy and the metrics server answers direct queries quickly.',
      'steps': [
       {
        'text': 'Find the slow panels, from the query inspector rather than from guessing.',
        'code': '''# panel query inspector: 6.8s for one panel, 0.2s for the rest
sum(rate(http_requests_total[30d])) by (service)   # 30 days of raw samples''',
        'lang': 'promql',
       },
       {
        'text': 'Fix the query rather than the dashboard: a recorded series, and a range that matches the question.',
        'code': '''avg_over_time(service:http_requests:rate5m[30d])   # reads the recording rule
# and the panel's default range set to 24h, with the 30d view as an explicit choice''',
        'lang': 'promql',
       },
       {
        'text': "Set the data source's time interval so Grafana does not ask for more resolution than exists.",
        'code': '''datasources:
  - name: prom-main
    type: prometheus
    jsonData: { timeInterval: 15s }    # matches the scrape interval''',
        'lang': 'yaml',
       },
       {
        'text': 'Cap the damage: a lower max data points per panel, so a wide time range is aggregated rather than drawn point by point.',
        'code': '''"maxDataPoints": 500
# a 30 day range on a 1000px panel does not need 40,000 points''',
        'lang': 'json',
       },
       {
        'text': 'Measure again on the metric that matters to the person waiting.',
        'code': '''# dashboard load: 9.1s -> 0.8s
# p99 panel query: 6.8s -> 0.3s''',
        'lang': 'bash',
       },
      ],
      'final': 'A thirty day raw range found in the query inspector, replaced by a recorded series and an honest default range, with a time interval and a point cap that stop the same problem returning.',
     },
     {
      'title': 'The alert that lived in Grafana and stopped firing',
      'problem': 'A business check alerts when failed payments exceed twenty in an hour. It is defined in Grafana against a Postgres data source. One month the database credential expires, the rule stops evaluating, and nobody notices because the absence of an alert looks like health.',
      'steps': [
       {
        'text': "Check the rule's evaluation history, which is where a rule that is not evaluating shows up.",
        'code': '''# Grafana alerting: the rule shows "no data" or "error" for 30 days
# the notification policy had no handler for either state''',
        'lang': 'bash',
       },
       {
        'text': 'Make no data and error into alerts rather than into silence.',
        'code': '''# alert rule: condition failed_payments > 20
# no data state: Alerting     <- the setting that turns silence into a page
# error state:   Alerting''',
        'lang': 'yaml',
       },
       {
        'text': 'Add the check that catches a stale evaluation, which is a rule about the rule.',
        'code': '''# alert when the rule has not produced a value in two evaluation intervals
time() - last_over_time(grafana_alerting_rule_evaluations_total[10m]) > 0
# or, simpler, a separate health check on the data source itself''',
        'lang': 'promql',
       },
       {
        'text': 'Move the alerts that a metrics system can evaluate into the metrics system, and keep Grafana for what only it can query.',
        'code': '''# Prometheus: everything expressible in PromQL, with its own rule state
# Grafana: the business checks that live in a database, with no data = alerting''',
        'lang': 'bash',
       },
      ],
      'final': 'An expired credential that had been failing silently, no data and error states turned into alerts, and a health check on the data source itself.',
     },
    ],
    'mistakes': [
     {
      'title': 'Shipping a panel with no unit and no threshold',
      'wrong': '{"title": "errors", "type": "timeseries"}',
      'right': '''{"title": "checkout error ratio", "fieldConfig": {"defaults": {"unit": "percentunit",
  "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": null},
                                               {"color": "red", "value": 0.02}]}}}}''',
      'why': 'Without a unit, a rate of 0.02 per second and a count of 12 look the same, and the viewer has to guess. Without a threshold, nobody can tell whether the line is high, and every graph is a judgement call at 03:00. You find it as a dashboard where the first question in an incident is what the axis means. Set the unit, add the objective as a threshold, and give the panel a title that states the question it answers.',
     },
     {
      'title': 'Building dashboards by clicking and leaving them there',
      'wrong': "# a dashboard created in the UI, living only in Grafana's database",
      'right': '# dashboard JSON in the repository, provisioned or git-synced',
      'why': 'A clicked dashboard exists in one environment, has no review, cannot be recreated, and is edited by anyone with access without a trace. Six months later nobody can say why a panel exists or whether it is still correct. You find it as a dashboard that differs between staging and production and nobody knows which is right. Keep the JSON in the repository, provision it, and treat a UI edit as an export and a pull request.',
     },
     {
      'title': 'Showing average latency',
      'wrong': 'avg(http_request_duration_seconds_sum) / avg(http_request_duration_seconds_count)',
      'right': 'histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))',
      'why': 'An average hides the tail, and the tail is what people experience: a service where one percent of requests take four seconds can have a perfectly healthy average. The dashboard looks fine while users complain, which is the worst possible state for a dashboard. You find it as an average latency panel next to a support queue. Show p50, p95 and p99 on one panel, so the shape is visible at a glance.',
     },
     {
      'title': 'A variable whose query returns everything',
      'wrong': '{"name": "instance", "query": "label_values(up, instance)"}',
      'right': '{"name": "instance", "query": "label_values(up{service=\\"$service\\"}, instance)"}',
      'why': 'A variable sourced from every series in the system gives a dropdown with thousands of entries, makes the dashboard slow to load, and encourages someone to select all of them. You find it as a dashboard that takes seconds to open before any panel queries. Scope the variable query to the thing above it in the hierarchy, and set includeAll only where all is a meaningful answer.',
     },
     {
      'title': 'Alerting from Grafana on data the metrics system already has',
      'wrong': '# a Grafana alert rule evaluating a PromQL expression every minute',
      'right': '''# the rule lives in Prometheus, with the rest of the alerting
# Grafana draws the result and links to the rule''',
      'why': 'Two alerting systems means two places to look, two sets of silences and two sets of routing, and the one in Grafana has less mature grouping and no shared state with the rules in the metrics system. You find it as an incident where someone silenced an alert in one system and it kept paging from the other. Keep alerts where the data and the rule state live, and use Grafana for the dashboards and for the checks only it can query.',
     },
    ],
    'interview': [
     {
      'q': 'What does Grafana actually store, and what follows from that?',
      'a': 'Almost nothing: dashboards, alert rules, users and settings. The data stays in the data source and is queried at render time, so every viewer of every panel costs a query, nothing is precomputed, and a slow query is slow for everyone. That is why expensive dashboards are fixed with recording rules or narrower queries rather than with a Grafana setting.',
     },
     {
      'q': 'A panel shows a number you do not believe. What do you do first?',
      'a': "Copy its query into the data source's own UI and run it there. If the answers differ, the panel is transforming, joining or time-shifting something. If they match, the query is wrong, not the panel, and the next step is the query, not the dashboard.",
     },
     {
      'q': 'How do you decide what goes on the top row of an on-call dashboard?',
      'a': 'The four questions asked under pressure: is traffic normal, are users seeing errors, how slow is the tail, and how much error budget is burning. RED for the service, then a second row breaking it down by endpoint, then the dependency and saturation view that explains the cause. Every panel links to logs, traces or a runbook.',
     },
     {
      'q': 'What is a dashboard variable actually doing, and what does it cost?',
      'a': 'It runs a query and turns the result into a dropdown, so it costs a query on load unless it only refreshes on dashboard load. Multi-value variables change the number of series a panel returns, so a dashboard that is fine with one service can time out when someone selects all forty. Chained variables filter the next query by the previous value.',
     },
     {
      'q': 'Grafana alerts versus Prometheus alert rules: how do you choose?',
      'a': "If the alert must fire while Grafana is unavailable, it belongs in Prometheus, and it also costs no extra query load. If it needs to combine sources, such as a metric with a SQL count, Grafana's unified alerting is the only option and the cost is a query per evaluation plus dependence on Grafana being up. Most stacks have both.",
     },
     {
      'q': 'Why does a single bad scrape not page anyone, and what setting makes that true?',
      'a': 'The pending period, `for`, in the rule: the condition has to hold for a duration before the alert fires, so one noisy sample does not. Then grouping, so one broken dependency produces one notification rather than two hundred, and a silence for the planned work rather than muting the channel.',
     },
     {
      'q': 'A dashboard is slow and the data source is at its limit. Where do you look?',
      'a': 'At the query count: panels times queries times viewers times refresh rate. Then at the time range and step, because a thirty-day range at a fifteen-second step asks for a hundred thousand points per series. The fixes are a coarser step or the interval variable, a longer refresh, and recording rules that precompute the aggregation once for every viewer.',
     },
     {
      'q': 'What does a transformation do, and why can it be the wrong tool?',
      'a': 'It reshapes query results inside Grafana, after the data source answers: join, reduce, rename, calculate. It runs in the browser on the returned rows, so it is the wrong tool when the query returns a hundred thousand rows, because the cost lands on the viewer. Transform for joining across sources and for presentation, not for filtering data that the query should have filtered.',
     },
     {
      'q': 'When would you repeat a row instead of using a variable in one panel?',
      'a': 'When the set of values is small and stable, such as three environments, and each copy needs its own panel title and layout. For a large or unstable set, a repeat is a query per value per refresh and a layout that changes shape, so one panel with the variable as a label filter is better.',
     },
     {
      'q': 'Why is a blank panel dangerous?',
      'a': 'Because three different states look identical: no series, zeros, and a failed query. Without a no-value setting, an error state and a last-successful-query indicator, a broken data source looks like a quiet one. On the alert side the same choice is explicit: what the rule does on no data and on execution error.',
     },
     {
      'q': 'What is an exemplar, and what has to be true for it to be useful?',
      'a': 'A sample with a trace id attached, drawn as a marker on the time series so a spike can be clicked through to the trace that caused it. It needs the metrics system to store exemplars, the client library to attach them, and the panel to have exemplars enabled with a tracing data source configured. Otherwise the marker is decoration.',
     },
     {
      'q': 'How do you stop a Grafana instance from leaking dashboards to the wrong people?',
      'a': 'Authentication through the identity provider with group-to-role mapping, authorisation by folder and team, a default role of Viewer rather than Editor, anonymous access off except for a wallboard on a trusted network, and service accounts with a role for automation rather than personal API keys.',
     },
     {
      'q': 'Someone pastes a snapshot link into a public ticket. What is the risk?',
      'a': 'A snapshot contains the captured data, so the risk is whatever was in the panels: customer ids in labels, an email address in a log panel. A public dashboard is worse because it runs live queries for anyone with the link. For a ticket, an image is the safest artefact, then a snapshot with the data checked, and never a public dashboard over anything with PII.',
     },
     {
      'q': 'How do you keep dashboards from rotting?',
      'a': 'Provision them from files so the file is the source of truth, keep one JSON per dashboard in git with the data source referenced by uid, and check in CI that the JSON parses and the uids exist. Above about fifty dashboards, manage folders, permissions and alert rules with Terraform as well, so the whole thing is reviewable.',
     },
     {
      'q': 'What is the difference between a Grafana row repeat and a variable in a query?',
      'a': "A repeat produces one panel or row per selected value, so each copy queries separately and the layout grows. A variable in a query filters one panel's series, so the cost stays flat. Repeats are for a handful of stable values that each deserve their own panels; the variable is for everything else.",
     },
     {
      'q': 'How do you know a dashboard is actually being used?',
      'a': "Grafana's own usage analytics: dashboard views, and query counts per data source. A dashboard with high query volume and no views is a wall monitor nobody reads or an auto-refresh left on. That number is also the argument for retiring a dashboard rather than maintaining it.",
     },
    ],
    'practice': [
     {
      'task': 'Rebuild one bad dashboard as an incident dashboard.',
      'good': 'Six panels on the symptom path with units, thresholds and a legend a human wrote. A deploy annotation layer. The old panels collapsed rather than deleted. And a note from someone who ran an incident from it saying they did not have to leave the page.',
     },
     {
      'task': 'Replace five copies of a dashboard with one and a variable.',
      'good': 'A service variable sourced from the metric labels and scoped so the dropdown is short. Panels interpolating it, with one checked per panel type. The copies deleted and a pre-selecting link per service. And a diff showing the only real difference between the copies was one label value.',
     },
     {
      'task': 'Make a slow dashboard fast, and prove it with numbers.',
      'good': 'The query inspector output identifying the slow panel, the range and matcher change, a recording rule if the aggregation is heavy, a data source time interval and a data point cap. Dashboard load time and p99 query time before and after, from the tool rather than from a stopwatch.',
     },
    ],
    'next': [
     [
      'Grafana documentation: dashboards, panels and variables',
      'https://grafana.com/docs/grafana/latest/dashboards/',
     ],
     [
      'Grafana documentation: provisioning dashboards and data sources',
      'https://grafana.com/docs/grafana/latest/administration/provisioning/',
     ],
     [
      'Grafana documentation: alerting and notification policies',
      'https://grafana.com/docs/grafana/latest/alerting/',
     ],
     [
      'Grafana documentation: data links and derived fields for correlation',
      'https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/',
     ],
    ],
}
