# -*- coding: utf-8 -*-
"""Deep page: Grafana."""

from diagrams import chain, steps

PAGE = {
 "title": "Grafana",
 "standfirst": "Grafana does not store your data. It queries something that does, and draws the answer. That one sentence explains both why it is everywhere and why so many dashboards are useless: the tool will happily draw whatever you ask for, including a chart that answers no question at all.",
 "what": {
  "plain": "Grafana connects to data sources: Prometheus, Loki, Postgres, Elasticsearch, a cloud provider's metrics API. A dashboard is a grid of panels, and a panel is a query plus a visualization. Variables make a dashboard reusable across services and environments. Alert rules can be defined in Grafana and evaluated against the same data sources, and annotations mark deploys and incidents on the timeline. Everything you see is fetched at view time, which is why a slow query is a slow dashboard and why a dashboard can be correct and still unusable.",
  "picture": "An incident starts at 09:12. The on call engineer opens one dashboard and sees four things: the error ratio rising, the latency p99 rising with it, a deploy annotation at 09:10, and the version variable showing the new build. Thirty seconds later they have a hypothesis. That is the entire value of the tool, and it depends on someone having decided in advance which four panels belong on that dashboard, in that order, with the deploy annotations wired in.",
  "aside": "The mental model: a dashboard is an argument, and each panel is a premise. A dashboard with forty panels is a data dump. A dashboard with six that answer the question the viewer actually has is worth more than the whole metrics stack behind it.",
 },
 "why": {
  "problem": "Every company ends up with several places numbers live: a metrics system, a log store, a database, a cloud billing API. Asking a question across them used to mean three tools and a spreadsheet. Grafana's contribution is one place to point all of them at, with a shared notion of time range, variables and annotations, so a question can be answered without exporting anything. It also became the de facto dashboard standard, which means a new engineer has usually seen the interface before.",
  "before": "Before Grafana, each monitoring system had its own graphs, and a single incident meant three browser tabs with three different time ranges. The graph a vendor shipped was the graph you got, and the only way to change it was to change the vendor. Grafana separated the query from the drawing, which sounds small and changed the job: the person who knows the question can build the panel, and the metrics system stays a data source.",
  "aside": "In an interview, the questions are about dashboard design and about the query behind a panel. Nobody is impressed by a screenshot. The person who can explain why their dashboard has a deploy annotation and a service variable has run an incident from one.",
 },
 "concepts": [
  {"name": "What Grafana is: a query front end, and what that means",
   "body": "Grafana has no storage of its own for the data you look at, so every panel is a query that runs when someone opens the dashboard. Three consequences follow. The dashboard's speed is the data source's speed, so a panel over thirty days of raw series is slow no matter how good the machine running Grafana is. The numbers are only as trustworthy as the query, and a panel that aggregates wrongly is indistinguishable from one that aggregates correctly. And the tool will draw a chart of anything, including a comparison that means nothing, which is why design is a discipline and not a setting. What Grafana does own is the dashboard definitions, the variables, the annotations and the alert rules, which is why those are the things worth reviewing.",
   "code": r'''# a panel is a query plus a visualization, and both live in the dashboard JSON
{
  "type": "timeseries",
  "title": "checkout error ratio",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "targets": [{
    "expr": "sum(rate(http_requests_total{service=\"$service\", status=~\"5..\"}[5m])) / sum(rate(http_requests_total{service=\"$service\"}[5m]))",
    "legendFormat": "error ratio"
  }]
}''',
   "lang": "json"},
  {"name": "Data sources and the query editor: one panel, one query, one language",
   "body": "A data source is a connection plus credentials, and each one has its own query language: PromQL for Prometheus, LogQL for Loki, SQL for Postgres, a JSON query DSL for Elasticsearch. The panel editor is where those languages meet, and the practical rules are about consistency: one panel should answer one question, with one query, at one time range. A panel that unions three data sources into a single graph is usually a panel where the viewer cannot tell which line came from where. And a data source should be provisioned rather than clicked, so the dashboard is reproducible in another environment, which is the same argument as configuration as code.",
   "code": r'''# provisioning a data source, so it exists in every environment
apiVersion: 1
datasources:
  - name: prom-main
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    jsonData:
      timeInterval: 15s        # matches the scrape interval

  - name: loki
    type: loki
    url: http://loki:3100''',
   "lang": "yaml"},
  {"name": "Panels and a first dashboard: the parts that make a chart readable",
   "body": "A readable panel has four things: a title that states what it shows, a unit on the axis, a legend that says which line is which, and a threshold or a reference line so the viewer knows what good looks like. The defaults get three of those wrong. The title is the query, the unit is blank so a rate looks like a count, and the legend is the full label set so it reads like a machine wrote it. Fixing those is ten minutes of work per dashboard and it is the difference between a graph someone can read at 03:00 and a wall of lines. The time range matters too: a dashboard that defaults to six hours is useless for a weekly trend, and one that defaults to thirty days hides the incident.",
   "code": r'''{
  "type": "timeseries",
  "title": "checkout error ratio, last 6h",
  "fieldConfig": {
    "defaults": {
      "unit": "percentunit",
      "thresholds": {"mode": "absolute", "steps": [
        {"color": "green", "value": null},
        {"color": "red", "value": 0.02}
      ]}
    }
  },
  "options": {"legend": {"displayMode": "list", "placement": "bottom"}}
}''',
   "lang": "json"},
  {"name": "Dashboard design: RED and USE, and what a dashboard is for",
   "body": "Two frameworks cover most operational dashboards. RED is for services: rate of requests, errors, duration. USE is for resources: utilisation, saturation, errors. Pick one per dashboard and put the four or six panels that answer it at the top, in the order a person would look. The failures are well known and still everywhere: a dashboard that shows every metric the exporter produces, a graph with no unit, a single averaged latency line that hides the tail, and no annotation for deploys. The test that matters is whether someone can go from 'something is wrong' to 'it started at 09:10, right after that deploy' without leaving the page.",
   "code": r'''# the shape of an incident dashboard, top to bottom
# 1. the symptom: error ratio, with the objective as a threshold line
# 2. the latency: p50, p95, p99 on one panel, so the tail is visible
# 3. the traffic: request rate, because a drop in traffic looks like health
# 4. saturation: the queue depth or the connection pool the service waits on
# 5. the annotation layer: deploys and incidents on every panel's timeline

# and the anti-pattern, in one line:
# a dashboard whose first panel is CPU on every host in the fleet''',
   "lang": "bash"},
  {"name": "Variables and templating: one dashboard for forty services",
   "body": "A variable is a query whose result becomes a dropdown, and the value is substituted into every panel that uses it. That turns forty near identical dashboards into one, which matters more than it sounds: forty copies drift, and the one someone opens during an incident is the one that was never updated. A service variable sourced from a label query, an environment variable, and an interval variable are the three that earn their place. The traps are a variable with a query that returns ten thousand values, a dashboard that breaks when the variable is empty, and a variable that silently changes what a panel means because two panels interpret it differently.",
   "code": r'''# a service variable, sourced from the metric labels themselves
# so a new service appears in the dropdown without editing the dashboard
{
  "name": "service",
  "type": "query",
  "datasource": {"type": "prometheus", "uid": "prom-main"},
  "query": "label_values(http_requests_total, service)",
  "includeAll": true,
  "multi": true,
  "refresh": 2
}

# and the panels use it
sum(rate(http_requests_total{service=~"$service"}[5m]))''',
   "lang": "json"},
  {"name": "Alerting: Grafana as the rule engine, and its limits",
   "body": "Grafana can evaluate alert rules against any of its data sources, which is genuinely useful when the data is not in Prometheus: a SQL query that checks a business number, a Loki query that counts an error string. The rules support multiple queries, expressions between them, and a condition, so a ratio is possible without a metrics server. The limits are the ones that come from being a query front end: evaluation depends on the data source being reachable, the rule state lives in Grafana's own database, and the grouping and silencing are less mature than a dedicated alerting system. Most teams end up with alerts in the metrics system and Grafana for the dashboards, and Grafana alerting for the handful of checks that only exist in a database.",
   "code": r'''# an alert rule whose data only exists in a database
# query A: the count of failed payments in the last hour
SELECT count(*) AS failed FROM payments
WHERE status = 'failed' AND created_at > now() - interval '1 hour';

# condition: failed > 20 for 10 minutes
# notification: routed to the payments team's receiver
# the rule lives in Grafana because nothing else can query this table''',
   "lang": "sql"},
  {"name": "Logs, metrics and traces in one place: the correlation view",
   "body": "The most valuable thing a dashboard can do is let a person move between the three signals without losing the context. Grafana does this with a shared time range, a shared variable, and links between panels: click a spike on a metrics panel and open the logs for that service in that minute, then click a trace id in a log line and see the spans. The requirement is that the three data sources share identifiers, which means the service has to emit a trace id in its logs and the metrics have to carry the service label the logs use. When that is in place, an investigation is a few clicks. When it is not, it is a search across three tools with three time ranges, which is the situation the tool was supposed to end.",
   "code": r'''# a logs panel for the same service and time range as the metrics
{ "datasource": {"type": "loki", "uid": "loki"},
  "expr": "{service=\"$service\"} |= \"error\"" }

# the link that makes the jump: from a log line's trace id to the trace
# derived field on the Loki data source
#   matcher: trace_id=(\\w+)
#   url:     /explore?datasource=tempo&query=${__value.raw}''',
   "lang": "json"},
  {"name": "Dashboards as code: provisioning, git sync, and why hand-built dashboards rot",
   "body": "A dashboard built by clicking lives in Grafana's database, which means it exists in one environment, has no review, and cannot be recreated. Two approaches fix that. Provisioning reads dashboard JSON from files on disk, so the dashboard ships with the deployment. Git sync keeps dashboards in a repository and reconciles them, which is the newer and more comfortable version for teams that already review code. Either way the discipline is the same as infrastructure as code: the JSON is the source of truth, a change is a pull request, and a dashboard that is edited in the UI is either exported back or reverted. The alternative is a decade of dashboards that nobody can explain and nobody dares delete.",
   "code": r'''# provisioning from files: the dashboard is part of the deployment
apiVersion: 1
providers:
  - name: shipped
    folder: Platform
    type: file
    options:
      path: /etc/grafana/dashboards

# and the export that keeps the repository honest
# a dashboard edited in the UI is exported to JSON and committed, or reverted
# the JSON in git is the source of truth, not the copy in Grafana's database''',
   "lang": "yaml"},
 ],
 "worked": [
  {"title": "The dashboard nobody could read at 03:00",
   "problem": "A service dashboard has forty panels, built up over two years by whoever needed a graph. During an incident the on call engineer scrolls through it, cannot tell which lines are which, and ends up querying Prometheus directly instead.",
   "steps": [
    {"text": "Count the panels and check how many were opened in the last month, which turns a taste argument into data.",
     "code": r'''# 40 panels; usage analytics show 6 opened in the last 30 days
# and those 6 are the first four plus two latency panels''',
     "lang": "bash"},
    {"text": "Rewrite the top of the dashboard as the incident path, in the order a person looks.",
     "code": r'''# 1 error ratio (with the objective as a threshold line)
# 2 latency p50/p95/p99 on one panel
# 3 request rate (a traffic drop looks like health)
# 4 saturation: queue depth
# 5 annotations: deploys and incidents on every panel''',
     "lang": "bash"},
    {"text": "Fix the three defaults that make a panel unreadable: title, unit, legend.",
     "code": r'''"title": "checkout error ratio",
"fieldConfig": {"defaults": {"unit": "percentunit",
  "thresholds": {"mode": "absolute", "steps": [
    {"color": "green", "value": null}, {"color": "red", "value": 0.02}]}}},
"options": {"legend": {"displayMode": "list", "calcs": ["last", "max"]}}''',
     "lang": "json"},
    {"text": "Move the remaining thirty-four panels into a collapsed row called Archive, so they exist and are not in the way.",
     "code": r'''{"type": "row", "title": "Archive (rarely used)", "collapsed": true}''',
     "lang": "json"},
    {"text": "Ask the next person who runs an incident whether they left the page, which is the only review that counts.",
     "code": r'''# after: "I found it in the first two panels and the deploy annotation"
# that sentence is the requirement, and it is testable''',
     "lang": "bash"}],
   "final": "Six panels on the incident path, units and thresholds on every one, an annotation layer, and the rest collapsed rather than deleted."},
  {"title": "Forty copies of the same dashboard",
   "problem": "Each service has its own copy of the same dashboard. A fix to one panel is applied to four of them. During an incident the engineer opens the copy for the affected service and finds it is the one that still has the old query.",
   "steps": [
    {"text": "Diff two copies to see how much is genuinely different, which is usually one label.",
     "code": r'''diff <(jq -S . svc-a.json) <(jq -S . svc-b.json) | head -20
# the only real difference: service="svc-a" vs service="svc-b"''',
     "lang": "bash"},
    {"text": "Add a variable sourced from the metric labels, so the service is a dropdown rather than a copy.",
     "code": r'''{"name": "service", "type": "query",
 "datasource": {"type": "prometheus", "uid": "prom-main"},
 "query": "label_values(http_requests_total, service)",
 "includeAll": true, "multi": true, "refresh": 2}''',
     "lang": "json"},
    {"text": "Replace the hardcoded label in every panel with the variable, and check one panel per type.",
     "code": r'''sum(rate(http_requests_total{service=~"$service"}[5m]))
histogram_quantile(0.99, sum by (le, service) (rate(http_request_duration_seconds_bucket{service=~"$service"}[5m])))''',
     "lang": "promql"},
    {"text": "Delete the copies, and keep one link per service that pre-selects the variable.",
     "code": r'''# /d/checkout?var-service=svc-a   <- one URL per service, one dashboard
# and the forty copies removed, so there is nothing left to drift''',
     "lang": "bash"}],
   "final": "One dashboard with a service variable, forty copies deleted, and links that pre-select the service so nobody has to know the interface."},
  {"title": "The dashboard that took nine seconds to load",
   "problem": "A Grafana dashboard takes nine seconds to open and times out during incidents. The data source is healthy and the metrics server answers direct queries quickly.",
   "steps": [
    {"text": "Find the slow panels, from the query inspector rather than from guessing.",
     "code": r'''# panel query inspector: 6.8s for one panel, 0.2s for the rest
sum(rate(http_requests_total[30d])) by (service)   # 30 days of raw samples''',
     "lang": "promql"},
    {"text": "Fix the query rather than the dashboard: a recorded series, and a range that matches the question.",
     "code": r'''avg_over_time(service:http_requests:rate5m[30d])   # reads the recording rule
# and the panel's default range set to 24h, with the 30d view as an explicit choice''',
     "lang": "promql"},
    {"text": "Set the data source's time interval so Grafana does not ask for more resolution than exists.",
     "code": r'''datasources:
  - name: prom-main
    type: prometheus
    jsonData: { timeInterval: 15s }    # matches the scrape interval''',
     "lang": "yaml"},
    {"text": "Cap the damage: a lower max data points per panel, so a wide time range is aggregated rather than drawn point by point.",
     "code": r'''"maxDataPoints": 500
# a 30 day range on a 1000px panel does not need 40,000 points''',
     "lang": "json"},
    {"text": "Measure again on the metric that matters to the person waiting.",
     "code": r'''# dashboard load: 9.1s -> 0.8s
# p99 panel query: 6.8s -> 0.3s''',
     "lang": "bash"}],
   "final": "A thirty day raw range found in the query inspector, replaced by a recorded series and an honest default range, with a time interval and a point cap that stop the same problem returning."},
  {"title": "The alert that lived in Grafana and stopped firing",
   "problem": "A business check alerts when failed payments exceed twenty in an hour. It is defined in Grafana against a Postgres data source. One month the database credential expires, the rule stops evaluating, and nobody notices because the absence of an alert looks like health.",
   "steps": [
    {"text": "Check the rule's evaluation history, which is where a rule that is not evaluating shows up.",
     "code": r'''# Grafana alerting: the rule shows "no data" or "error" for 30 days
# the notification policy had no handler for either state''',
     "lang": "bash"},
    {"text": "Make no data and error into alerts rather than into silence.",
     "code": r'''# alert rule: condition failed_payments > 20
# no data state: Alerting     <- the setting that turns silence into a page
# error state:   Alerting''',
     "lang": "yaml"},
    {"text": "Add the check that catches a stale evaluation, which is a rule about the rule.",
     "code": r'''# alert when the rule has not produced a value in two evaluation intervals
time() - last_over_time(grafana_alerting_rule_evaluations_total[10m]) > 0
# or, simpler, a separate health check on the data source itself''',
     "lang": "promql"},
    {"text": "Move the alerts that a metrics system can evaluate into the metrics system, and keep Grafana for what only it can query.",
     "code": r'''# Prometheus: everything expressible in PromQL, with its own rule state
# Grafana: the business checks that live in a database, with no data = alerting''',
     "lang": "bash"}],
   "final": "An expired credential that had been failing silently, no data and error states turned into alerts, and a health check on the data source itself."},
 ],
 "mistakes": [
  {"title": "Shipping a panel with no unit and no threshold",
   "wrong": r'''{"title": "errors", "type": "timeseries"}''',
   "right": r'''{"title": "checkout error ratio", "fieldConfig": {"defaults": {"unit": "percentunit",
  "thresholds": {"mode": "absolute", "steps": [{"color": "green", "value": null},
                                               {"color": "red", "value": 0.02}]}}}}''',
   "why": "Without a unit, a rate of 0.02 per second and a count of 12 look the same, and the viewer has to guess. Without a threshold, nobody can tell whether the line is high, and every graph is a judgement call at 03:00. You find it as a dashboard where the first question in an incident is what the axis means. Set the unit, add the objective as a threshold, and give the panel a title that states the question it answers."},
  {"title": "Building dashboards by clicking and leaving them there",
   "wrong": r'''# a dashboard created in the UI, living only in Grafana's database''',
   "right": r'''# dashboard JSON in the repository, provisioned or git-synced''',
   "why": "A clicked dashboard exists in one environment, has no review, cannot be recreated, and is edited by anyone with access without a trace. Six months later nobody can say why a panel exists or whether it is still correct. You find it as a dashboard that differs between staging and production and nobody knows which is right. Keep the JSON in the repository, provision it, and treat a UI edit as an export and a pull request."},
  {"title": "Showing average latency",
   "wrong": r'''avg(http_request_duration_seconds_sum) / avg(http_request_duration_seconds_count)''',
   "right": r'''histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket[5m])))''',
   "why": "An average hides the tail, and the tail is what people experience: a service where one percent of requests take four seconds can have a perfectly healthy average. The dashboard looks fine while users complain, which is the worst possible state for a dashboard. You find it as an average latency panel next to a support queue. Show p50, p95 and p99 on one panel, so the shape is visible at a glance."},
  {"title": "A variable whose query returns everything",
   "wrong": r'''{"name": "instance", "query": "label_values(up, instance)"}''',
   "right": r'''{"name": "instance", "query": "label_values(up{service=\"$service\"}, instance)"}''',
   "why": "A variable sourced from every series in the system gives a dropdown with thousands of entries, makes the dashboard slow to load, and encourages someone to select all of them. You find it as a dashboard that takes seconds to open before any panel queries. Scope the variable query to the thing above it in the hierarchy, and set includeAll only where all is a meaningful answer."},
  {"title": "Alerting from Grafana on data the metrics system already has",
   "wrong": r'''# a Grafana alert rule evaluating a PromQL expression every minute''',
   "right": r'''# the rule lives in Prometheus, with the rest of the alerting
# Grafana draws the result and links to the rule''',
   "why": "Two alerting systems means two places to look, two sets of silences and two sets of routing, and the one in Grafana has less mature grouping and no shared state with the rules in the metrics system. You find it as an incident where someone silenced an alert in one system and it kept paging from the other. Keep alerts where the data and the rule state live, and use Grafana for the dashboards and for the checks only it can query."},
 ],
 "interview": [
  {"q": "What is Grafana and what does it not do?",
   "a": "It is a query front end and a drawing surface. It connects to data sources, runs queries at view time, and renders the result as panels, with variables, annotations and links that make a set of panels usable together. It does not store the metrics, it does not do the aggregation for you, and it cannot make a bad query fast. That is why a dashboard's correctness and speed are properties of the queries, and why reviewing a dashboard means reviewing its JSON and its queries rather than looking at a screenshot."},
  {"q": "How do you design a dashboard for an incident?",
   "a": "Around the question the person has, in the order they ask it. The symptom first, with the objective drawn as a threshold so the line has a meaning. Then latency as p50, p95 and p99 on one panel, because the average hides the tail. Then traffic, because a drop in requests looks like health on every other panel. Then saturation of whatever the service waits on. Then the annotation layer, so a deploy or an incident is visible on the same timeline. Six panels is usually enough, and anything else goes in a collapsed row rather than being deleted."},
  {"q": "One dashboard for forty services: how?",
   "a": "A variable sourced from the metric labels, so the service is a dropdown and the panels interpolate it. That replaces forty copies, and the copies are the problem: they drift, and the one someone opens during an incident is the one nobody updated. Variables for service, environment and interval cover almost everything. The trap is a variable query that returns every series in the system, which makes the dashboard slow and invites someone to select all of them, so scope each variable to the level above it."},
  {"q": "A dashboard takes nine seconds to load. Where do you look?",
   "a": "The query inspector, panel by panel, because one panel is almost always most of the time. The usual cause is a range that is far wider than the question, over raw series, such as a thirty day rate on a dashboard that mostly answers questions about the last six hours. The fixes are a recording rule in front of the heavy aggregation, a default range that matches the question, a data source time interval that matches the scrape interval, and a cap on data points per panel. Then measure the load time again, because that is the number the person waiting experiences."},
  {"q": "Should alerts live in Grafana or in the metrics system?",
   "a": "Where the data and the rule state live, which for Prometheus metrics means Prometheus. Two alerting systems means two places to silence, two routing configs, and a real risk that a silenced alert keeps paging from the other one. Grafana alerting earns its place for checks that only Grafana can query, such as a business number in a database. And whatever the system, the rule that matters is that no data and error states are treated as alerts rather than as silence, because an alert that stops evaluating looks exactly like health."},
  {"q": "How do you keep dashboards from rotting?",
   "a": "The same way as infrastructure: they live in a repository, they are provisioned or git-synced, and a change is a pull request. That gives review, a diff and a way to recreate a dashboard in another environment. The operational habits that follow are deleting panels nobody opens, keeping the incident path at the top, and refusing a dashboard whose first panel is CPU on every host. Without that discipline a Grafana instance accumulates a decade of dashboards that nobody can explain and nobody dares delete."},
  {"q": "How do you connect metrics, logs and traces in one view?",
   "a": "Shared identifiers and a shared time range. The service emits a trace id in its logs and a service label on its metrics, and Grafana uses those to link a panel to the logs for that service and minute, and a log line to the trace. The mechanics are derived fields and data links, but the requirement is upstream: if the three signals do not share an identifier, no dashboard can correlate them, and the investigation is a search across three tools with three time ranges."},
  {"q": "What is the difference between a variable and an annotation, and why do both matter?",
   "a": "A variable changes what a panel asks: which service, which environment, which interval. An annotation changes how the viewer reads the answer: a deploy at 09:10, an incident at 09:12. A dashboard with variables but no annotations shows a spike with no explanation, and the first question in an incident is always what changed. Deploy annotations are usually the cheapest single improvement to any dashboard, because they turn a graph into a story."},
  {"q": "How do you review a dashboard someone built?",
   "a": "By its JSON and its queries, not its screenshot. Does every panel have a title that states the question, a unit, and a threshold where a threshold makes sense. Is the aggregation the right one for the question, and is latency shown as a percentile rather than an average. Does the variable query stay bounded. Is there an annotation layer. Is the default time range the one the viewer needs. And is the whole thing in the repository, so the review is a diff rather than a conversation."},
  {"q": "Design the observability views for a checkout path across six services.",
   "a": "Three layers of dashboard, each with a job. An overview that shows the customer path end to end: success rate, latency percentiles and throughput, with the objective drawn on, and a service variable so a single failing service is one click away. A per service dashboard on the RED shape, with saturation and a link to its logs and traces for the current time range. And an infrastructure view for the shared dependencies, on USE. All three share the same variables and the same annotation source, so a deploy appears on every timeline. Alerts stay in the metrics system, the dashboards link to the rules, and every dashboard is provisioned from the repository so the one someone opens during an incident is the one that was reviewed."},
 ],
 "practice": [
  {"task": "Rebuild one bad dashboard as an incident dashboard.",
   "good": "Six panels on the symptom path with units, thresholds and a legend a human wrote. A deploy annotation layer. The old panels collapsed rather than deleted. And a note from someone who ran an incident from it saying they did not have to leave the page."},
  {"task": "Replace five copies of a dashboard with one and a variable.",
   "good": "A service variable sourced from the metric labels and scoped so the dropdown is short. Panels interpolating it, with one checked per panel type. The copies deleted and a pre-selecting link per service. And a diff showing the only real difference between the copies was one label value."},
  {"task": "Make a slow dashboard fast, and prove it with numbers.",
   "good": "The query inspector output identifying the slow panel, the range and matcher change, a recording rule if the aggregation is heavy, a data source time interval and a data point cap. Dashboard load time and p99 query time before and after, from the tool rather than from a stopwatch."},
 ],
 "next": [
  ["Grafana documentation: dashboards, panels and variables", "https://grafana.com/docs/grafana/latest/dashboards/"],
  ["Grafana documentation: provisioning dashboards and data sources", "https://grafana.com/docs/grafana/latest/administration/provisioning/"],
  ["Grafana documentation: alerting and notification policies", "https://grafana.com/docs/grafana/latest/alerting/"],
  ["Grafana documentation: data links and derived fields for correlation", "https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/"],
 ],
}
COMPANY = [{
 "title": "One dashboard per service, and the incident that took forty minutes to see",
 "context": "A payments company has 60 services, each with its own hand-built Grafana dashboard. A checkout outage takes forty minutes to diagnose because the on call engineer has to work out which of four dashboards is the relevant one, and two of them are out of date. The team's stated goal is a five minute time to detect and a fifteen minute time to diagnose.",
 "flow": [
  {"step": "Start with one overview dashboard for the customer path, with the objective drawn on it",
   "code": r'''sum(rate(http_requests_total{service=~"$service", status=~"5.."}[5m]))
  / sum(rate(http_requests_total{service=~"$service"}[5m]))
# threshold at 0.02, so the line has a meaning beyond its shape''',
   "lang": "promql"},
  {"step": "Replace the per service copies with one dashboard and a variable sourced from the labels",
   "code": r'''{"name": "service", "type": "query",
 "query": "label_values(http_requests_total, service)",
 "includeAll": true, "multi": true}''',
   "lang": "json"},
  {"step": "Add the deploy annotation source, so a spike has a cause next to it",
   "code": r'''# annotations: a Prometheus query over a deploy metric, or the CI webhook
# every panel on every dashboard shows the same deploy markers''',
   "lang": "yaml"},
  {"step": "Put the dashboards in the repository and provision them, so production and staging are the same JSON",
   "code": r'''providers:
  - name: shipped
    folder: Payments
    type: file
    options: { path: /etc/grafana/dashboards }''',
   "lang": "yaml"},
  {"step": "Measure time to detect and time to diagnose before and after, because those were the stated goals",
   "code": r'''# before: detect 9 min (alert), diagnose 31 min
# after:  detect 4 min, diagnose 9 min, with one page and no tab switching''',
   "lang": "bash"}],
 "failures": [
  {"what": "The on call engineer spent twenty minutes on a dashboard that was showing data from the wrong environment",
   "why": "Each service had a copy per environment, edited by hand, and the copy linked in the runbook pointed at staging. The panel titles did not name the environment and the data source was not in the panel header, so nothing on the screen said it was the wrong data.",
   "fix": "One dashboard with an environment variable that is visible in the title, one provisioned JSON per environment, and the runbook links regenerated from the variable rather than typed by hand."},
  {"what": "A latency spike was invisible because the only latency panel showed an average",
   "why": "The panel divided the histogram sum by the count, so a p99 of four seconds on one percent of requests moved the average by forty milliseconds. The dashboard was green throughout an incident where a fifth of checkouts took over two seconds.",
   "fix": "p50, p95 and p99 on one panel from the histogram buckets, with the objective drawn as a threshold, and a review rule that no latency panel ships without a percentile."},
 ],
 "question": "Which of these changes would you make first if you had one afternoon, and what would you measure to know it worked?",
}, {
 "title": "Dashboards as code for a platform team",
 "context": "A platform team supports nine product teams with shared dashboards. Dashboards are built in the UI, exported by hand when someone remembers, and the staging and production Grafana instances have diverged. A dashboard that was fixed during an incident is lost at the next rebuild of the instance.",
 "flow": [
  {"step": "Inventory what exists and who owns it, because half the work is deciding what to keep",
   "code": r'''# 210 dashboards, 40 opened in the last 90 days
# 12 owned by a team that has left the company''',
   "lang": "bash"},
  {"step": "Move the ones that matter into the repository as JSON, and provision them from the deployment",
   "code": r'''apiVersion: 1
providers:
  - name: platform
    folder: Platform
    type: file
    disableDeletion: true
    options: { path: /etc/grafana/dashboards }''',
   "lang": "yaml"},
  {"step": "Make the change path a pull request, with the JSON diff reviewed like any other change",
   "code": r'''# a panel change: one JSON diff, reviewed, deployed
# a UI edit: export, commit, or it is overwritten on the next deploy''',
   "lang": "bash"},
  {"step": "Keep the variables and the data source provisioning in the same repository, so an environment is reproducible",
   "code": r'''# datasources.yml, dashboards/*.json, and the alert rules
# one directory that recreates the observability views in a new instance''',
   "lang": "bash"},
  {"step": "Delete what nobody opens, on a schedule, with the list published first",
   "code": r'''# 158 dashboards removed after a two week notice
# the remaining 52 all have an owner and a repository path''',
   "lang": "bash"}],
 "failures": [
  {"what": "A dashboard fixed during an incident was gone after the instance was rebuilt from code",
   "why": "The fix was made in the UI because it was urgent, and the provisioning path overwrote the dashboard on the next deploy. The fix existed for two weeks and then vanished, and the incident recurred with the same confusion.",
   "fix": "The UI is now read only for provisioned dashboards, an urgent fix is an export and a commit, and the deploy fails if a provisioned dashboard file is missing from the repository."},
  {"what": "Two teams edited the same shared dashboard for different purposes and both were unhappy",
   "why": "One dashboard was serving as an incident view and a capacity planning view, so the incident team wanted the time range short and the planning team wanted it long, and each edit broke the other's use.",
   "fix": "Two dashboards from one set of recorded queries: an incident view defaulting to six hours and a capacity view defaulting to thirty days, sharing the same recording rules and the same variables."},
 ],
 "question": "How would you decide which dashboards are worth keeping when nobody can say who owns them?",
}]
PROJECTS = [
 {"title": "One incident dashboard, built to be read at 03:00",
  "brief": "Take a service and build the six panels a person needs during an incident, with units, thresholds and deploy annotations.",
  "time": "An evening.",
  "stack": "Grafana, Prometheus, a deploy metric or CI webhook for annotations.",
  "steps": [
   {"text": "Write the question the dashboard answers, in one sentence, before building anything.",
    "code": r'''# "is checkout failing for customers, since when, and what changed"
# every panel either answers part of that or belongs in an archive row''',
    "lang": "bash"},
   {"text": "Build the symptom panels first, with the objective as a threshold.",
    "code": r'''sum(rate(http_requests_total{service="checkout", status=~"5.."}[5m]))
  / sum(rate(http_requests_total{service="checkout"}[5m]))
# unit: percentunit, threshold 0.02 red''',
    "lang": "promql"},
   {"text": "Add the tail: three latency percentiles on one panel from the histogram.",
    "code": r'''histogram_quantile(0.5,  sum by (le) (rate(http_request_duration_seconds_bucket{service="checkout"}[5m])))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service="checkout"}[5m])))
histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{service="checkout"}[5m])))''',
    "lang": "promql"},
   {"text": "Add the annotation source, and check that a deploy shows up on every panel.",
    "code": r'''# annotation query over a deploy metric, or the CI webhook
# a spike with a marker next to it is the whole point''',
    "lang": "yaml"},
   {"text": "Have someone else run a real incident from it, which is the only acceptance test.",
    "code": r'''# they should reach a hypothesis without leaving the page
# if they leave it, the dashboard is not finished''',
    "lang": "bash"},
  ],
  "done": ["One sentence stating the question", "Symptom panels with thresholds", "Latency percentiles on one panel",
           "Deploy annotations on every panel", "A second person who ran an incident from it"],
  "learn": "That a dashboard is an argument with an order, and the annotation layer is what turns a graph into a cause."},
 {"title": "Forty dashboards into one, with variables",
  "brief": "Replace a set of per service dashboard copies with one dashboard driven by variables, and delete the copies.",
  "time": "A weekend.",
  "stack": "Grafana, Prometheus, the dashboard JSON.",
  "steps": [
   {"text": "Diff two copies to find what is actually different.",
    "code": r'''diff <(jq -S . svc-a.json) <(jq -S . svc-b.json) | head -20
# one label value, nothing else''',
    "lang": "bash"},
   {"text": "Add the service variable, scoped so the dropdown stays short.",
    "code": r'''{"name": "service", "type": "query",
 "query": "label_values(http_requests_total{env=\"$env\"}, service)"}''',
    "lang": "json"},
   {"text": "Interpolate the variable in every panel, and check one of each panel type.",
    "code": r'''sum by (service) (rate(http_requests_total{service=~"$service"}[5m]))''',
    "lang": "promql"},
   {"text": "Delete the copies, and publish a link per service that pre-selects the variable.",
    "code": r'''# /d/checkout?var-service=svc-a&var-env=production''',
    "lang": "bash"},
  ],
  "done": ["A diff proving the copies differed by one value", "One dashboard with scoped variables", "Panels interpolating the variable",
           "The copies deleted", "Pre-selecting links published to the teams"],
  "learn": "That the copies are the risk, not the duplication, because the one someone opens during an incident is the one nobody updated."},
 {"title": "Dashboards in git, provisioned from the repository",
  "brief": "Move a Grafana instance's dashboards into a repository, provision them, and make a UI edit impossible to keep.",
  "time": "A weekend.",
  "stack": "Grafana, provisioning, git, a CI pipeline.",
  "steps": [
   {"text": "Export the dashboards that are actually used, and list the rest for deletion.",
    "code": r'''# 210 dashboards, 40 opened in 90 days, 12 with no owner
# export the 40, notice the other 170, delete them after a notice''',
    "lang": "bash"},
   {"text": "Provision from files, with deletion disabled so a missing file is an error rather than a silent removal.",
    "code": r'''providers:
  - name: platform
    folder: Platform
    type: file
    disableDeletion: true
    options: { path: /etc/grafana/dashboards }''',
    "lang": "yaml"},
   {"text": "Make the JSON the source of truth, with a CI check that a provisioned file exists for every dashboard in the folder.",
    "code": r'''# deploy fails when a provisioned dashboard has no file in the repository
# and a UI edit is exported and committed, or overwritten on the next deploy''',
    "lang": "bash"},
   {"text": "Rebuild an instance from the repository once, which is the only proof the code is complete.",
    "code": r'''# fresh Grafana, same repository, same dashboards, same data sources
# if anything is missing, it was never in the repository''',
    "lang": "bash"},
  ],
  "done": ["An inventory with owners and usage", "Dashboards provisioned from files", "A CI check for missing files",
           "One instance rebuilt from the repository", "The unused dashboards deleted after a notice"],
  "learn": "That a dashboard in a database is a dashboard you cannot rebuild, and the rebuild test is what proves the repository is complete."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "practical",
 "practical", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What Grafana is: a query front end, and what that means": {
  "svg": chain([
   {"t": "Viewer", "s": "opens a dashboard at a time range", "f": "fails here: the default range is the wrong one for the question"},
   {"t": "Variables", "s": "service, environment, interval substituted into the queries", "f": "fails here: a variable with thousands of values makes every panel slow"},
   {"t": "Queries", "s": "one per panel, in the data source's own language", "f": "fails here: a thirty day raw range is the query, and the dashboard is slow because of it"},
   {"t": "Data source", "s": "Prometheus, Loki, a database, a cloud API", "f": "fails here: the source is unreachable and every panel shows an error nobody reads as an outage"},
   {"t": "Render", "s": "panels, thresholds, annotations on a shared timeline", "f": "fails here: no unit and no threshold, so the line has no meaning"},
   {"t": "Decide", "s": "the viewer forms a hypothesis and acts", "f": "fails here: no deploy annotation, so the spike has no visible cause"},
  ]),
  "caption": "What happens between a click and a decision, and where the chain usually breaks.",
  "steps": steps(
   ("Viewer", "arrives with one question and a time range, usually during an incident", "a dashboard at a URL with variables set", "a default range of thirty days hides the incident in a flat line, and a default of five minutes hides the trend that led to it"),
   ("Variables", "make one dashboard serve many services and environments", "values substituted into every query that references them", "a variable sourced from every series in the system produces a dropdown nobody can use and a dashboard that takes seconds to open"),
   ("Queries", "are what actually decides the dashboard's speed and its correctness", "a query per panel, run at view time", "a wide range over raw series makes the page slow and times out during the incident, which is when it matters most"),
   ("Data source", "answers the query, and Grafana has no copy of the data", "series, rows or log lines", "an unreachable or misconfigured data source shows errors on every panel, and a viewer who is used to noise reads it as a normal bad dashboard"),
   ("Render", "turns the result into something a person can read", "panels with units, thresholds, legends and annotations", "without a unit and a threshold, a rate and a count look identical and nobody can say whether the line is high"),
   ("Decide", "is the only outcome that matters, and it needs the cause next to the symptom", "a hypothesis, and an action", "without deploy annotations the viewer sees a spike with no explanation, and the first question of every incident takes another tool to answer"),
  ),
 },
 "Variables and templating: one dashboard for forty services": {
  "svg": chain([
   {"t": "Variable query", "s": "a label query whose result becomes a dropdown", "f": "fails here: the query returns every series, so the list is unusable"},
   {"t": "Selection", "s": "one service, several, or all", "f": "fails here: all is selected and a panel silently aggregates forty services into one line"},
   {"t": "Interpolation", "s": "the value substituted into each panel's query", "f": "fails here: two panels interpolate it differently and disagree"},
   {"t": "Refresh", "s": "the list updates as services are deployed", "f": "fails here: the list is stale, so a new service is missing during its first incident"},
   {"t": "Link", "s": "a URL that pre-selects the variable", "f": "fails here: a runbook link hardcodes a value and points at the wrong service"},
  ]),
  "caption": "How a variable replaces forty dashboards, and the five places it goes wrong.",
  "steps": steps(
   ("Variable query", "decides what a viewer can choose, so it is a design decision about the audience", "a label query over the metric the panels use", "a query over every series returns thousands of values, makes the dashboard slow to open, and invites a selection that means nothing"),
   ("Selection", "narrows every panel at once, which is the point", "a value, or several, or all", "with all selected, a panel that sums across services shows one line and the viewer cannot tell which service is failing"),
   ("Interpolation", "inserts the value into each query, so consistency across panels is an authoring discipline", "the same filter in every panel that uses the variable", "one panel using a regex match and another an exact match produce different numbers for the same dashboard, and the argument is about the tool"),
   ("Refresh", "keeps the list current as services are added and removed", "a dropdown that reflects the fleet", "a stale list means a newly deployed service cannot be selected, and the first incident on it is investigated on the wrong dashboard"),
   ("Link", "carries the selection in the URL, which is how runbooks and alerts point at the right view", "a URL with the variable pre-set", "a hardcoded link in a runbook points at the service it named when it was written, which during an incident is the wrong one"),
  ),
 },
}}

VIDEOS = {
 "What Grafana is: a query front end, and what that means": {
  "id": "w-c3KYKQQfs", "title": "Grafana Tutorial For Beginners | Continuous Monitoring With Grafana | DevOps Training",
  "channel": "edureka!", "length": "1:02:00", "views": "390,682",
  "why": "An hour that covers the model: data sources, queries, panels and what Grafana does and does not do. The most watched Grafana video here, and it starts from the right place, which is that the data lives somewhere else.",
 },
 "Data sources and the query editor: one panel, one query, one language": {
  "id": "CjABEnRg9NI", "title": "Grafana Course for Beginners | Learn Grafana | Grafana Tutorials",
  "channel": "Vikas Jha", "length": "3:57:48", "views": "205,080",
  "why": "Four hours that go through data sources and the query editor in detail, which is where most Grafana problems actually live. Use it as a reference for the data source you are connecting rather than watching it whole.",
 },
 "Panels and a first dashboard: the parts that make a chart readable": {
  "id": "kQQF9QzSSS4", "title": "How to Setup a Grafana Dashboard Step-by-Step | Grafana Tutorial for Beginners",
  "channel": "SkillsBuild Security", "length": "16:01", "views": "263,359",
  "why": "Builds a dashboard panel by panel with the settings on screen, including units and thresholds, which are the two things that make a chart readable. Sixteen minutes, and it is the most efficient introduction to the panel editor here.",
 },
 "Dashboard design: RED and USE, and what a dashboard is for": {
  "id": "8bVj5NuLhlA", "title": "Grafana Dashboards: RED & USE Methods for Production",
  "channel": "Gheware DevOps AI", "length": "7:59", "views": "716",
  "why": "The only video here that treats dashboard design as a discipline with named frameworks, which is exactly what this concept is about. Under a thousand views, so it is effectively unpublished, and the RED and USE framing is worth the eight minutes.",
 },
 "Variables and templating: one dashboard for forty services": {
  "id": "8r9_ioxnUQU", "title": "Grafana Dynamic Dashboards",
  "channel": "Pavan Elthepu", "length": "6:56", "views": "16,263",
  "why": "Seven minutes on variables and templating, showing a dashboard that adapts to the selection rather than being copied per service. Short, and it covers the mechanism this concept depends on.",
 },
 "Alerting: Grafana as the rule engine, and its limits": {
  "id": "FCP0zJw2Czk", "title": "Alerts using Prometheus & Grafana",
  "channel": "Deekshith SN", "length": "41:04", "views": "7,365",
  "why": "Shows alerting from both sides, which is the comparison this concept needs: rules in the metrics system versus rules in Grafana. Forty minutes, and the honest treatment of where each belongs is the reason it is here.",
 },
 "Logs, metrics and traces in one place: the correlation view": {
  "id": "1q3YzX2DDM4", "title": "Exploring logs, metrics, and traces with Grafana | Grafana for Beginners Ep. 7",
  "channel": "Grafana", "length": "12:57", "views": "69,998",
  "why": "The vendor showing the three signals in one view with the jumps between them, which is the correlation story this concept describes. Part of a beginner series, and it stands alone.",
 },
 "Dashboards as code: provisioning, git sync, and why hand-built dashboards rot": {
  "id": "xEi-UKYCIYI", "title": "Grafana dashboards as code demo",
  "channel": "Sebastian Thomas", "length": "5:46", "views": "3,057",
  "why": "A short demo of a dashboard defined as code and deployed, which is the practice this concept argues for. Small channel at three thousand views, and it is the most concrete version of the idea I found.",
 },
}
