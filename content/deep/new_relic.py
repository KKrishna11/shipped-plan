# -*- coding: utf-8 -*-
"""Deep page: New Relic."""

from diagrams import chain, steps

PAGE = {
 "title": "New Relic",
 "standfirst": "New Relic is a database of events with a query language and a set of agents that fill it. Everything you see in the UI is an NRQL query, every alert is an NRQL condition, and every dollar on the bill is an attribute you chose to send. Learn the three and the tool stops being a dashboard you scroll and becomes a system you can ask questions of.",
 "what": {
  "plain": "An agent runs inside your application or on your host, collects transactions, spans, metrics and logs, and ships them to New Relic's collector, which writes them into a time series database. You query that database with NRQL, a SQL-shaped language over event types: Transaction, Span, Log, Metric and whatever custom events you send. Entities are the things you own, a service, a host, a database, and they are how the UI groups the data. Dashboards and alerts are both saved queries, one rendered and one evaluated on a schedule. There is no server for you to run and no index for you to tune, which is why the discipline is about what you send rather than how it is stored.",
  "picture": "A payments service starts paging at 3am. The dashboard says p99 latency is fine and the error rate is zero. Someone opens NRQL, groups by name and sees one endpoint at 12 seconds while the average is 180ms, because a single slow route is invisible in an average. The alert was on the average. The fix was a percentile condition, and the incident was ten minutes of work that had been invisible for a week.",
  "aside": "The habit that pays off is treating every screen as a query you could have written. The chart, the alert and the bill all come from the same place: which events you send, which attributes they carry, and which query you put on top. Get the attributes right and the rest is a line of NRQL.",
 },
 "why": {
  "problem": "You have services you cannot see into. A request enters an API, calls three others and a database, and when it is slow nobody can say which hop. Logs tell you what one process thought; they do not tell you that the payments service waited 900ms on a connection pool while the inventory service was fine. New Relic exists to answer that question across services and across time, with one place to look and one language to ask.",
  "before": "Before APM, the answer was logs, a metrics server and a lot of guesswork, stitched together with hostnames. Distributed tracing changed the shape of the problem: one trace id follows a request through every service, so latency stops being an average and becomes a set of spans with a slow one at the bottom. New Relic's contribution was to put traces, metrics and logs in one database with one query language over them.",
  "aside": "The trade is that you send your data to someone else's database and you pay by the volume and the shape of it. That makes attribute design an engineering decision with a bill attached, which is the part most teams learn after the first invoice rather than before.",
 },
 "concepts": [
  {"name": "Agents, the collector, and the event data underneath",
   "body": "An APM agent is a library inside your process. It instruments the framework, times each transaction, records errors, and creates spans for outbound calls, then ships the lot to the collector over HTTPS. An infrastructure agent is a separate process on the host that reads system metrics. The collector validates the account key and writes into the time series database, where everything is stored as an event with a type and a set of attributes. That uniformity is the important part: a Transaction, a Log line and a Metric are all just events you can query with the same language. The account is the boundary, and the region matters: an agent pointed at the US collector with an EU account key sends data that never appears, which is the single most common reason a new agent shows nothing. Entities are derived from the data: a service entity appears because a Transaction event with that app name arrived, not because you created it.",
   "code": r"""# what the agent is pointed at, and the two things that decide whether data lands
grep -E "license_key|host|app_name|distributed_tracing" /etc/newrelic-infra.yml newrelic.yml 2>/dev/null
# license_key: eu01x9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3 <- the prefix hints at the region
# host: collector.newrelic.com      <- US; the EU collector is collector.eu01.nr-data.net

# the account and the region, from the API rather than from memory
curl -s -H "Api-Key: $USER_KEY" https://api.newrelic.com/graphql \
  -d '{"query":"{ actor { account(id: $ACCOUNT) { name } } }"}' -H 'Content-Type: application/json' | jq

# is anything arriving at all, in the last 30 minutes
# SELECT count(*) FROM Transaction SINCE 30 minutes ago
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { account(id: '"$ACCOUNT"') { nrql(query: \"SELECT count(*) FROM Transaction SINCE 30 minutes ago\") { results } } } }"
}' | jq '.data.actor.account.nrql.results'
# [{"count": 184203}]        <- the agent is sending

# what entities exist, which is derived from that data and not created by hand
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { entitySearch(query: \"domain = APM AND name LIKE '\''payments'\''\") { results { entities { name guid } } } } }"
}' | jq '.data.actor.entitySearch.results.entities'""",
   "lang": "bash"},
  {"name": "NRQL: a query over event tables, not a log search",
   "body": "NRQL looks like SQL because the questions are the same shape: select an aggregate, from an event type, filtered by a where clause, over a time window, grouped by facets, in time buckets. The difference from a log search is that you are always aggregating over a window, and the window is part of the query, not a UI setting. SINCE and UNTIL are how you bound it, and a query without them defaults to something short enough to be misleading. The event types worth knowing are Transaction for requests, TransactionError for failures, Span for trace detail, Log for log lines and Metric for dimensional metrics. The functions that answer most real questions are count, percentage, percentile, average, uniqueCount and rate, and the clauses that change the shape are FACET, TIMESERIES, LIMIT and COMPARE WITH. A query that returns one number is a dashboard tile; a query with FACET and TIMESERIES is the chart that shows you when it started.",
   "code": r"""-- the shape of every question you will ask
SELECT percentile(duration, 99) AS p99, count(*) AS requests
FROM Transaction
WHERE appName = 'payments' AND name LIKE '%/charge%'
SINCE 1 hour ago
FACET name
TIMESERIES 5 minutes
LIMIT 10

-- errors as a percentage of traffic, which is the number that pages
SELECT percentage(count(*), WHERE error IS true) AS error_pct
FROM Transaction
WHERE appName = 'payments'
SINCE 30 minutes ago
TIMESERIES 1 minute

-- compare this hour with the same hour last week
SELECT average(duration) FROM Transaction SINCE 1 hour ago COMPARE WITH 1 week ago

-- logs and spans live in the same language
SELECT count(*) FROM Log WHERE level = 'ERROR' FACET service.name SINCE 15 minutes ago
SELECT count(*), average(duration) FROM Span WHERE trace.id = 'a1b2c3d4' 

-- what the collector is actually charging you for, by event type
SELECT count(*) FROM Transaction, Span, Log, Metric FACET eventType() SINCE 1 day ago""",
   "lang": "sql"},
  {"name": "APM: transactions, traces, and errors that never surface",
   "body": "A transaction is one request through one service: a name, a duration, a status, an error flag and a set of attributes. A trace is the same request across services, joined by a trace id and broken into spans, one per unit of work, with the parent child relationship recorded. That relationship is what turns a slow request into a specific slow hop. Distributed tracing has to be enabled on every agent in the path, or the trace stops at the boundary and the slow span appears to be the first service. Errors are recorded as TransactionError events with the error class, message and stack, and they are what the Errors Inbox groups and assigns. The thing that surprises people is what is not there: the agent samples traces, so a trace you saw in an incident may not exist afterwards, and an error caught and swallowed by the application never reaches the agent at all. Averages hide the tail, so the number to put on a dashboard is a percentile, not a mean.",
   "code": r"""-- the slow hop, from the trace rather than from the service
SELECT count(*), average(duration), max(duration)
FROM Span
WHERE trace.id = 'a1b2c3d4e5f6'
FACET name, `span.kind`
ORDER BY max(duration) DESC

-- which endpoint is slow, when the average looks fine
SELECT percentile(duration, 95) AS p95, percentile(duration, 99) AS p99, count(*)
FROM Transaction
WHERE appName = 'payments'
FACET name
SINCE 1 hour ago
ORDER BY p99 DESC
LIMIT 10

-- the errors, grouped by class and message, with the first and last seen
SELECT count(*), latest(message) AS last_message
FROM TransactionError
WHERE appName = 'payments'
SINCE 1 day ago
FACET error.class
LIMIT 20

-- the trace coverage question: how many requests actually have a trace
SELECT count(*) FROM Transaction WHERE appName = 'payments' SINCE 1 hour ago
SELECT uniqueCount(trace.id) FROM Span WHERE service.name = 'payments' SINCE 1 hour ago""",
   "lang": "sql"},
  {"name": "Infrastructure and integrations: what you turn on, and what it costs",
   "body": "The infrastructure agent reports host level events: SystemSample for CPU, memory and disk, ProcessSample for the top processes, StorageSample and NetworkSample for the rest. Cloud and platform integrations do the same job for services you do not run an agent on: an AWS integration polls CloudWatch and writes metrics, a Kubernetes integration reads the API and writes cluster and pod events. Each integration is a data source with a volume, and the volume is not obvious until it is on. A Kubernetes integration in a cluster that churns pods writes an event per pod per change, and a cloud integration polling fifty accounts every minute writes fifty times as many series as one. The discipline is the same as with any monitoring: turn on what answers a question you have, check the volume in the first day, and remember that an integration you enabled for an investigation will keep sending after the investigation ends.",
   "code": r"""-- what the host is doing, from the events the agent sends
SELECT average(cpuPercent), average(memoryUsedPercent)
FROM SystemSample
WHERE hostname = 'api-14'
SINCE 1 hour ago
TIMESERIES 5 minutes

-- the processes that are actually using the box
SELECT average(cpuPercent) FROM ProcessSample
WHERE hostname = 'api-14' FACET commandName SINCE 30 minutes ago LIMIT 10

-- kubernetes, if the integration is on: one event per pod change adds up
SELECT count(*) FROM K8sPodSample FACET namespaceName SINCE 1 day ago
SELECT uniqueCount(podName) FROM K8sPodSample SINCE 1 day ago

-- and the honest volume check, per event type, before you enable the next thing
SELECT count(*) AS events FROM SystemSample, ProcessSample, StorageSample, NetworkSample
SINCE 1 day ago FACET eventType()
# 4.1M SystemSample, 38M ProcessSample: the process table is the expensive one""",
   "lang": "sql"},
  {"name": "Alerts: NRQL conditions, policies, and the mute nobody remembers",
   "body": "An alert starts with an NRQL condition: a query, a threshold, and an evaluation window. Conditions live in policies, policies decide how incidents group, and workflows or destinations decide who hears about it. The condition has three decisions that matter. The aggregation window is how far back each evaluation looks, and it should be at least as long as the check interval or you will miss events between checks. The threshold type is static, a number you chose, or baseline, which compares against the same time on previous days and catches a service that is abnormal for itself. The evaluation setting decides whether one bad window opens an incident or several in a row must fail. The failure modes are familiar: an alert on an average that never crosses the threshold, an alert with no loss of signal condition so a dead agent is silence rather than an incident, and a mute someone applied during a maintenance window in March and nobody removed.",
   "code": r"""-- the condition query: a percentile over a window, per entity
SELECT percentile(duration, 99)
FROM Transaction
WHERE appName = 'payments'
FACET name

-- static threshold: p99 above 2 seconds for 5 minutes, critical
-- evaluation: 5 minute window, 1 minute slide, 3 of 5 windows to open

-- baseline: alert when this service is abnormal for itself
SELECT percentile(duration, 99) FROM Transaction FACET name
-- baseline direction upper, 3 sigma, 1 hour seasonality

-- the loss of signal condition, which is the one people forget
SELECT count(*) FROM Transaction WHERE appName = 'payments'
-- alert when no data for 10 minutes: a dead agent is an incident

-- what is actually configured, from the API rather than the UI
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { account(id: '"$ACCOUNT"') { alerts { policies { name incidentPreference conditions { name enabled } } } } } }"
}' | jq '.data.actor.account.alerts.policies[] | {name, conditions: [.conditions[] | select(.enabled==false)]}'

-- and the mutes, which are the reason an incident did not page
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { account(id: '"$ACCOUNT"') { alerts { mutingRules { name enabled } } } } }"
}' | jq '.data.actor.account.alerts.mutingRules'""",
   "lang": "sql"},
  {"name": "Dashboards and the cost of a query",
   "body": "A dashboard is a grid of widgets, and every widget is an NRQL query with its own time range. The time range is the lever: a widget over thirty days at one minute resolution asks the database for 43,200 points, most of which the screen cannot draw, and it does that every time the dashboard refreshes. The second lever is FACET cardinality: a facet on a field with ten thousand values produces ten thousand series, which is slow to render and expensive to compute. The third is the number of widgets, because a dashboard left open on a wall re-runs all of them on a timer. The dashboards that survive are built from a few queries with a filter variable at the top, a time range the viewer can change, and a resolution that matches the window. Variables and links turn a dashboard from a picture into a tool, and a saved dashboard exported as JSON can live in git like any other config.",
   "code": r"""-- a widget that is cheap: one facet, one resolution, a bounded window
SELECT average(duration) FROM Transaction
WHERE appName = 'payments'
FACET name
SINCE 1 hour ago
TIMESERIES 1 minute
LIMIT 5

-- the same question, expensive: 30 days at one minute is 43,200 points per series
SELECT average(duration) FROM Transaction FACET name SINCE 30 days ago TIMESERIES 1 minute

-- cardinality that kills a dashboard
SELECT uniqueCount(name) FROM Transaction SINCE 1 day ago
# 1,842 distinct transaction names: a facet on name draws 1,842 series

-- the filter variable pattern, so one dashboard serves every service
SELECT percentile(duration, 99) FROM Transaction
WHERE appName IN ({{app}}) SINCE 1 hour ago TIMESERIES 5 minutes

-- how expensive the dashboard actually is, per query, from the account's own audit
SELECT count(*), average(duration) FROM NrAuditEvent
WHERE actionIdentifier = 'dashboard.query' SINCE 1 day ago FACET dashboardName""",
   "lang": "sql"},
  {"name": "Retention, cardinality and the bill",
   "body": "New Relic bills on ingested data and on the retention you keep it for, and the two are separate decisions. Retention depends on your data tier, so the first thing to check is how long the account actually keeps events, because a query over a window longer than retention returns nothing and looks like an outage. Cardinality is the multiplier on cost: every unique combination of metric name and attribute values is a separate time series, so a metric tagged with a user id, a request id or a full URL with a query string produces a new series per user, per request or per URL. That is the classic bill incident, and it is invisible in the application code because it is one line that adds an attribute. The controls are to drop or hash the attribute at the agent, to aggregate before sending, and to use the cardinality controls the platform offers. Ingest volume is the other half: logs are usually the largest event type, and a debug log forwarded to New Relic is a cost that a log level would have avoided.",
   "code": r"""-- which attributes are exploding, by distinct value count
SELECT uniqueCount(user.id) AS users, uniqueCount(request.id) AS requests, count(*) AS events
FROM Transaction SINCE 1 day ago
# users 184,203, requests 4,102,331, events 4,102,331
# request.id has one value per event: it is pure cardinality, and it buys nothing

-- what the volume is, by event type and by app
SELECT count(*) FROM Transaction, Span, Log, Metric
SINCE 1 day ago FACET eventType(), appName LIMIT 20

-- the drop rule, at the agent, so the attribute never leaves the process
# newrelic.yml
#   attributes:
#     exclude: [request.id, user.email, http.url_details.queryString]

-- and the log level that halves the volume in one line
# logback.xml: <root level="INFO">  instead of DEBUG

-- retention is a tier, not a setting you guess: check it before querying 90 days
SELECT count(*) FROM Transaction SINCE 90 days ago
# 0 events, because this account retains 30: the query is fine and the window is empty""",
   "lang": "sql"},
  {"name": "When the agent is the problem: no data, wrong data, missing spans",
   "body": "Three symptoms, three different investigations. No data at all is a plumbing problem: the key, the region, the network path, the agent log. Check that the agent started and found its key, that the key belongs to the same region as the endpoint, that the host can reach the collector through whatever proxy the network requires, and that the app name in the config is the one you are searching for. Wrong data is usually a configuration problem: a transaction named after a URL with an id in it, an error counted twice, an attribute that never made it because the agent's attribute filter dropped it. Missing spans is a tracing problem: distributed tracing disabled on one service, an uninstrumented client, a header not propagated, or the sampler dropping the trace. The agent's own log is the first place to look in all three, and it is usually at debug level only when you turn it on, which is why the first step is to turn it on.",
   "code": r"""# the agent log, at debug, which is where every one of these answers lives
grep -iE "license|collector|error|warn" /var/log/newrelic/newrelic-infra.log | tail -20
# level=error msg="license key is invalid"                 <- the key
# level=error msg="Post https://collector.newrelic.com: dial tcp: i/o timeout"   <- the proxy

# the agent's view of its own config
newrelic-infra -show_config 2>/dev/null | head -20

# the app side: is the agent loaded, and does it have a key
java -javaagent:/opt/newrelic/newrelic.jar -jar app.jar
# NEW_RELIC_LICENSE_KEY set? NEW_RELIC_APP_NAME set? NEW_RELIC_HOST matches the account region?

# tracing: every service in the path must have it on, or the trace stops
# newrelic.yml
#   distributed_tracing:
#     enabled: true

-- and the check that proves the gap rather than guessing
SELECT count(*) FROM Span WHERE service.name = 'inventory' SINCE 1 hour ago
# 0 spans, while Transaction has 12,000: the service is not tracing

-- a transaction name that is really a URL, which makes every endpoint a new name
SELECT count(*) FROM Transaction FACET name SINCE 1 hour ago ORDER BY count(*) DESC LIMIT 5
# GET /orders/8f2c1a and GET /orders/9b3d4e become one transaction name, not one per request""",
   "lang": "sql"},
 ],
}

PAGE["worked"] = [
 {"title": "The service that reports nothing after a deploy",
  "problem": "A payments service was rebuilt and deployed with a new base image. The application works, the logs show requests, and New Relic has nothing for it: no transactions, no entity, no errors. The same code reported fine last week.",
  "steps": [
   {"text": "Confirm the gap at the data, not in the UI, so you know whether nothing arrived or the search is wrong.",
    "code": r"""SELECT count(*) FROM Transaction WHERE appName = 'payments' SINCE 30 minutes ago
# 0
SELECT count(*) FROM Transaction WHERE appName LIKE '%payment%' SINCE 30 minutes ago
# 0             <- nothing arrived under any nearby name""",
    "lang": "sql"},
   {"text": "Read the agent's log inside the container, which is where the reason is written.",
    "code": r"""kubectl logs deploy/payments --since=20m | grep -iE "newrelic|agent|license" | head
# [newrelic] INFO: New Relic agent version 8.12.0
# [newrelic] SEVERE: Unable to send data: license key not configured
# the image changed, and the env var was in the old Dockerfile""",
    "lang": "bash"},
   {"text": "Check the three settings that must agree: the key, the app name, and the region the account lives in.",
    "code": r"""kubectl exec deploy/payments -- env | grep -E "NEW_RELIC"
# (nothing)
# the manifest sets them from a secret, and the secret key name changed
kubectl get secret payments-nr -o jsonpath='{.data}' | jq 'keys'
# ["license_key"]        <- the app reads NEW_RELIC_LICENSE_KEY""",
    "lang": "bash"},
   {"text": "Fix the wiring, and add the region check because a US collector with an EU key looks identical to a missing key.",
    "code": r"""env:
  - name: NEW_RELIC_LICENSE_KEY
    valueFrom: {secretKeyRef: {name: payments-nr, key: license_key}}
  - name: NEW_RELIC_APP_NAME
    value: payments
  - name: NEW_RELIC_HOST
    value: collector.eu01.nr-data.net     # the EU account's collector""",
    "lang": "bash"},
   {"text": "Verify with the query that failed, and check the entity now exists rather than only the events.",
    "code": r"""SELECT count(*) FROM Transaction WHERE appName = 'payments' SINCE 10 minutes ago
# 4,812
# and the entity, which is derived from the data
# SELECT * FROM Transaction WHERE appName = 'payments' -> entity guid present""",
    "lang": "sql"},
   {"text": "Add the alert that would have caught it in five minutes: a loss of signal condition on the service.",
    "code": r"""SELECT count(*) FROM Transaction WHERE appName = 'payments'
-- alert when no data for 10 minutes, critical
-- and the same for each service in the fleet, generated from the service list""",
    "lang": "sql"}],
  "final": "A missing environment variable read from the agent's own log, a region mismatch ruled out explicitly, and a loss of signal alert so the next silent agent is an incident rather than a surprise."},
 {"title": "p99 is eight seconds and the average is 200ms",
  "problem": "Users report that checkout sometimes hangs. The service dashboard shows an average response time of 200ms, flat, and an error rate of zero. Nothing on the screen suggests a problem, and the report is dismissed twice before someone looks in NRQL.",
  "steps": [
   {"text": "Stop looking at the average and ask for the tail, grouped by the endpoint.",
    "code": r"""SELECT percentile(duration, 95) AS p95, percentile(duration, 99) AS p99, count(*) AS n
FROM Transaction
WHERE appName = 'checkout'
SINCE 1 hour ago
FACET name
ORDER BY p99 DESC
LIMIT 5
# name                  p95      p99      n
# WebTransaction/Action/charge   1.2   8.4   3,120
# the average is 200ms because 96 percent of requests are fast""",
    "lang": "sql"},
   {"text": "Find the slow hop from a real trace, not from another aggregate.",
    "code": r"""SELECT trace.id FROM Transaction
WHERE appName = 'checkout' AND name LIKE '%charge%' AND duration > 8
SINCE 1 hour ago LIMIT 1
# trace.id = a1b2c3d4e5f6

SELECT name, `span.kind`, duration, `db.system`
FROM Span
WHERE trace.id = 'a1b2c3d4e5f6'
ORDER BY duration DESC
# checkout/charge            server   8420
#   POST payments.internal    client   8210
#     db.query insert charge  client   8190     <- the hop""",
    "lang": "sql"},
   {"text": "Confirm the pattern across traces, because one slow trace is an anecdote.",
    "code": r"""SELECT count(*), percentile(duration, 99) AS p99
FROM Span
WHERE service.name = 'checkout' AND name = 'db.query insert charge'
SINCE 1 hour ago
TIMESERIES 5 minutes
# the p99 spikes every five minutes: a batch job holds the lock""",
    "lang": "sql"},
   {"text": "Fix the cause, then change the alert and the dashboard to the number that would have shown it.",
    "code": r"""-- alert: percentile(duration, 99) > 2000 for 5 minutes, per transaction name
-- dashboard: p50, p95 and p99 on the same chart, not the average
SELECT percentile(duration, 50), percentile(duration, 95), percentile(duration, 99)
FROM Transaction WHERE appName = 'checkout' FACET name SINCE 1 hour ago TIMESERIES 5 minutes""",
    "lang": "sql"},
   {"text": "Check whether the traces you rely on are sampled, so you know the trace view is a sample and not the population.",
    "code": r"""SELECT count(*) AS transactions FROM Transaction WHERE appName = 'checkout' SINCE 1 hour ago
SELECT uniqueCount(trace.id) AS traced FROM Span WHERE service.name = 'checkout' SINCE 1 hour ago
# 12,400 transactions, 1,240 traces: the sampler keeps one in ten
# aggregate in NRQL for the population, use a trace for the shape""",
    "lang": "sql"}],
  "final": "A latency problem found by asking for a percentile instead of an average, the slow hop identified from a trace, and the dashboard and alert changed to the number that shows it."},
]

PAGE["worked"].extend([
 {"title": "The alert that fires every night and never during the incident",
  "problem": "An error rate alert for the orders service pages almost every night around 02:00 and stays quiet during two real outages. The threshold is five percent and the condition query is one line. Nobody trusts it any more.",
  "steps": [
   {"text": "Read the condition as the platform evaluates it: query, window, threshold and how many windows must fail.",
    "code": r"""curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { account(id: '"$ACCOUNT"') { alerts { policies { name conditions { name nrql { query } } } } } } }"
}' | jq '.data.actor.account.alerts.policies[].conditions[] | select(.name|test("orders"))'
# query: SELECT percentage(count(*), WHERE error IS true) FROM Transaction WHERE appName = 'orders'
# no window, no facet, one evaluation window""",
    "lang": "sql"},
   {"text": "Reproduce the night time page in NRQL, which usually turns out to be a tiny denominator.",
    "code": r"""SELECT percentage(count(*), WHERE error IS true) AS pct, count(*) AS n
FROM Transaction WHERE appName = 'orders'
SINCE 3 days ago TIMESERIES 1 hour
# 02:00 -> pct 25, n 4
# 02:00 -> pct 33, n 3
# one failed health check out of four requests is 25 percent""",
    "lang": "sql"},
   {"text": "Reproduce the missed outage, which is usually a window shorter than the incident or an average that never crosses.",
    "code": r"""SELECT percentage(count(*), WHERE error IS true) AS pct, count(*) AS n
FROM Transaction WHERE appName = 'orders'
SINCE 1 day ago TIMESERIES 1 minute
# the outage: pct 4.6 for 40 minutes, below the 5 percent threshold
# and the 40 minute incident never had a single minute above it""",
    "lang": "sql"},
   {"text": "Rewrite the condition with a floor on volume, a facet, and a window that matches the check interval.",
    "code": r"""SELECT percentage(count(*), WHERE error IS true) AS error_pct, count(*) AS requests
FROM Transaction
WHERE appName = 'orders'
FACET name
-- condition: error_pct > 5 AND requests > 50, 10 minute window, 1 minute slide
-- 3 of 5 windows to open, critical; warning at 2 percent with the same floor""",
    "lang": "sql"},
   {"text": "Add the loss of signal condition and check the mute rules, because the two missed outages included one silent agent.",
    "code": r"""-- loss of signal: SELECT count(*) FROM Transaction WHERE appName = 'orders'
-- alert when no data for 10 minutes
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' -d '{
  "query":"{ actor { account(id: '"$ACCOUNT"') { alerts { mutingRules { name enabled } } } } }"
}' | jq '.data.actor.account.alerts.mutingRules'
# [{"name":"march maintenance","enabled":true}]   <- from March, still on""",
    "lang": "sql"},
   {"text": "Verify against both failures: the night time page should be gone, and a replay of the outage shape should open an incident.",
    "code": r"""-- night time: no incident for 7 days, because requests > 50 filtered the 4 request samples
-- outage shape: 4.6 percent over 40 minutes with 900 requests per minute opens once
-- and a silent agent now opens a loss of signal incident in 10 minutes""",
    "lang": "sql"}],
  "final": "A noisy alert explained by a tiny denominator, a missed outage explained by a threshold just above the truth, and a condition with a volume floor, a facet, a loss of signal and no forgotten mute."},
 {"title": "The bill tripled from one attribute",
  "problem": "Ingest cost triples in a month with no traffic growth. The application deploys were ordinary. Finance asks what changed, and the answer is somewhere in a data model nobody reviews.",
  "steps": [
   {"text": "Find the event type and the app that grew, before looking at any attribute.",
    "code": r"""SELECT count(*) FROM Transaction, Span, Log, Metric
SINCE 30 days ago FACET eventType(), appName TIMESERIES 1 day
# Span: 4.1M/day -> 41M/day starting on the 12th, one app""",
    "lang": "sql"},
   {"text": "Find the attribute responsible, by counting distinct values rather than events.",
    "code": r"""SELECT uniqueCount(`request.id`) AS request_ids, uniqueCount(`user.id`) AS users, count(*) AS spans
FROM Span WHERE appName = 'checkout' SINCE 1 day ago
# request_ids 38,204,991, users 184,203, spans 38,204,991
# request.id is unique per span: it is the cardinality, and it explains the growth""",
    "lang": "sql"},
   {"text": "Confirm with the deploy history that the attribute was added on the day the bill changed.",
    "code": r"""SELECT count(*) FROM Span WHERE appName = 'checkout' AND `request.id` IS NOT NULL
SINCE 30 days ago TIMESERIES 1 day
# first non-zero bucket: the 12th, the release that added the header to every span""",
    "lang": "sql"},
   {"text": "Drop it at the agent, which is the only place that reduces what is sent rather than what is stored.",
    "code": r"""# newrelic.yml, or NEW_RELIC_ATTRIBUTES_EXCLUDE
#   attributes:
#     exclude: [request.id, user.email, http.url_details.queryString]
# and for spans specifically, drop the attribute in the instrumentation
# OpenTelemetry: span.setAttribute("request.id", request_id) is the line to remove""",
    "lang": "bash"},
   {"text": "Check what else is high cardinality while you are in there, because these come in groups.",
    "code": r"""SELECT uniqueCount(`http.url`) AS urls, uniqueCount(`db.statement`) AS statements
FROM Span WHERE appName = 'checkout' SINCE 1 day ago
# urls 210,441, statements 8,102
# http.url with query strings: normalise to the route before it is sent""",
    "lang": "sql"},
   {"text": "Verify the volume change and put a guard in place: a weekly query on ingest by event type, and a dashboard nobody can ignore.",
    "code": r"""SELECT count(*) FROM Span WHERE appName = 'checkout' SINCE 1 day ago
# 38.2M -> 4.0M, and the p99 latency still answers the same question
-- standing guard: weekly ingest by event type, alert when a day is 2x the 7 day median""",
    "lang": "sql"}],
  "final": "A cost incident traced to one attribute on one event type, dropped at the agent, with the remaining high cardinality fields found in the same pass and a weekly guard on volume."},
])

PAGE["mistakes"] = [
 {"title": "Putting unique values in attributes",
  "wrong": r"""span.setAttribute("request.id", requestId);
span.setAttribute("user.email", user.email);
span.setAttribute("url", req.originalUrl);        // includes the query string""",
  "right": r"""span.setAttribute("route", req.route.path);       // /orders/:id
span.setAttribute("user.tier", user.tier);        // a bounded set
// ids stay in logs where they are searched, not in attributes where they multiply""",
  "why": "Every unique combination of attribute values is a separate time series or a separate dimension to store, so an attribute with a million values turns one metric into a million and the bill with it. It is invisible in the code because it is one line, and invisible in the UI until someone counts distinct values. You find it as ingest that grows without traffic, or as a query that times out on a facet. Keep attributes to bounded sets, put identifiers in logs, and check uniqueCount on any new attribute in its first day."},
 {"title": "Alerting on an average",
  "wrong": r"""SELECT average(duration) FROM Transaction WHERE appName = 'checkout'
-- threshold: 500ms""",
  "right": r"""SELECT percentile(duration, 99) FROM Transaction WHERE appName = 'checkout' FACET name
-- threshold: 2000ms, with a request count floor""",
  "why": "An average hides the tail: with 96 percent of requests fast, a route that takes eight seconds for the rest barely moves it, so the alert stays green through the outage users are reporting. Percentiles show the tail, and a facet shows which endpoint owns it. You find it as a service that is slow for users and flat on the dashboard. Alert on p95 or p99, always with a minimum volume so a handful of requests cannot produce a percentage."},
 {"title": "Assuming traces are the population",
  "wrong": r"""-- "the trace shows 800ms, so the request took 800ms"
-- and: "there are no traces, so there is no traffic""",
  "right": r"""SELECT count(*) AS tx, uniqueCount(trace.id) AS traces FROM Transaction SINCE 1 hour ago
-- 12,400 requests, 1,240 traces: one in ten is kept""",
  "why": "The agent samples traces, so the trace you open is one of a sample, and a rare slow path may not be in it at all. Counting traces and calling it traffic understates volume by the sampling rate, which makes capacity decisions wrong. You find it when a trace view disagrees with a dashboard. Use NRQL over Transaction and Span for the population and the percentiles, and use a trace to understand the shape of one request, not to count requests."},
 {"title": "No loss of signal condition",
  "wrong": r"""# a policy with latency and error conditions, and nothing else
# an agent that stops reporting produces silence, and silence is not an incident""",
  "right": r"""-- for every service, a condition on:
SELECT count(*) FROM Transaction WHERE appName = 'payments'
-- alert when no data for 10 minutes""",
  "why": "Every alert you have depends on data arriving. When the agent dies, the network path breaks, or the key is rotated, there is nothing to evaluate, and a policy without a loss of signal condition reports healthy because it has nothing to say. You find it after an outage where the dashboards were empty and nobody was paged. Add a no data condition per service, and make it a template so new services get one automatically."},
 {"title": "Muting an alert and forgetting it",
  "wrong": r"""# a mute applied for a maintenance window in March
# still enabled in December, and the service it covers has had two outages""",
  "right": r"""# mutes with an end time, and a weekly list of active mutes
curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' \
  -d '{"query":"{ actor { account(id: '"$ACCOUNT"') { alerts { mutingRules { name enabled } } } } }"}'""",
  "why": "A mute is a deliberate silence, and a silence with no end date is indistinguishable from a broken alert. Nobody remembers it in the incident, and the postmortem says the alert did not fire. You find it as an incident with a clean policy history. Always set an end time on a mute, review the active list weekly, and treat a mute older than its window as an incident of its own."},
]

PAGE["interview"] = [
 {"q": "What does a New Relic agent actually send, and where does it go?",
  "a": "An APM agent instruments the process and sends transactions, errors, spans and custom events; an infrastructure agent sends host level samples. Both ship over HTTPS to the collector for the account's region, which validates the key and writes into the time series database as events with a type and attributes. Everything you query is one of those events, which is why the same language works over a transaction, a log line and a metric."},
 {"q": "Why is NRQL not just a log search?",
  "a": "Because every query is an aggregation over a time window, and the window is part of the query through SINCE and UNTIL rather than a UI setting. You select functions over an event type, group with FACET, bucket with TIMESERIES, and compare with a previous period. A log search returns lines; NRQL returns numbers, and the line level detail is what you look at after the number tells you where to look."},
 {"q": "How do you find which service is slow when the average looks fine?",
  "a": "Ask for a percentile instead of an average, faceted by transaction name, then take a slow trace id from that query and read its spans ordered by duration. The span tree shows which hop owns the time, whether it is a database call, an outbound HTTP call or the service itself. Then confirm the pattern is not one trace by aggregating the same span name over time."},
 {"q": "What is distributed tracing, and what breaks it?",
  "a": "It is one trace id propagated across service boundaries, with each service contributing spans that record parent and child relationships, so a request becomes a tree rather than a set of unrelated timings. It breaks when one service in the path has tracing disabled, when an uninstrumented client does not propagate the header, or when a proxy strips it. The symptom is a trace that stops at a boundary, which makes the first service look responsible for everything downstream."},
 {"q": "Static threshold or baseline alert condition?",
  "a": "Static when you know the number that matters, such as p99 above two seconds or error rate above one percent, because it encodes a product decision. Baseline when the service has a strong daily pattern and you care about abnormal for it, which catches a service that is always slow but suddenly slower. Baseline needs enough history to learn the pattern, so it is wrong for a new service, and a static threshold with a volume floor is the safer default."},
 {"q": "Why does a dashboard get slow, and what do you change first?",
  "a": "The time range and the resolution first, because thirty days at one minute asks for tens of thousands of points per series and the screen cannot draw them. Then the facet cardinality, because a facet over a field with thousands of values multiplies the work. Then the number of widgets, because each one is a query on every refresh. The fix is a bounded default range, a resolution that matches it, a filter variable instead of many dashboards, and fewer panels that answer real questions."},
 {"q": "What is cardinality and why does it cost money?",
  "a": "Cardinality is the number of distinct combinations of a metric name and its attribute values. Each combination is stored as its own series, so an attribute with a million values multiplies one metric into a million. It costs money because you pay for what you ingest and store, and it costs query time because a facet over that field has to compute across all of them. The controls are bounded attributes, dropping or hashing identifiers at the agent, and normalising URLs to routes."},
 {"q": "An agent reports nothing. How do you debug it?",
  "a": "Read the agent's own log at debug level first, because it names the problem: an invalid key, a connection timeout to the collector, a proxy that rejects the request. Then check the three settings that must agree, the license key, the app name and the region the account lives in, because a US collector with an EU key sends data into a void. Then confirm from the data side with a count query, and add a loss of signal condition so the next one pages instead of waiting to be noticed."},
 {"q": "How would you set up monitoring for a new service so that it is trustworthy in a month?",
  "a": "Instrument it with the agent and enable distributed tracing, name transactions by route rather than by URL, and keep attributes bounded. Then three conditions: p99 latency above a number that matters, error percentage above a threshold with a request count floor, and no data for ten minutes. One dashboard with a filter variable, four panels, and a default range of an hour. Then a review after a week of real traffic, because the thresholds you guessed are wrong until you have seen the distribution."},
 {"q": "When is New Relic the wrong tool?",
  "a": "When the only questions are cheap numeric ones over a few thousand series, where a metrics system is far cheaper. When the data cannot leave your network, which rules out any SaaS observability tool. And when the team will not maintain the instrumentation, because an agent nobody configures produces cardinality and a bill rather than answers. The honest answer names the cost model and asks what the questions are."},
]

PAGE["practice"] = [
 {"task": "Instrument a small service, then write five NRQL queries that answer: is it healthy, what is slow, what is failing, what changed, and what is it costing.",
   "good": "Five queries with a stated time window, at least one using a percentile and one using FACET, and a note on which dashboard tile each would become. A good answer includes a query that shows the event volume by type, because that is the cost question."},
 {"task": "Take a service whose average latency looks fine and find a real tail latency problem using only NRQL and a trace.",
   "good": "A percentile query that shows the tail, a trace id pulled from it, and the span that owns the time. A good answer says whether the trace is representative by comparing trace count against transaction count, and what the sampling rate is."},
 {"task": "Write an alert policy for one service: latency, errors and loss of signal, with thresholds you can defend and no mute that outlives its window.",
   "good": "Three conditions with windows that match their check intervals, a volume floor on the percentage condition, a no data condition, and the API output showing the policy as configured. A good answer explains what each threshold would have done during a specific past incident."},
]

PAGE["next"] = [
 ("New Relic documentation, NRQL reference", "https://docs.newrelic.com/docs/nrql/get-started/introduction-nrql-new-relics-query-language/"),
 ("New Relic, alert conditions", "https://docs.newrelic.com/docs/alerts-applied-intelligence/new-relic-alerts/alert-conditions/create-nrql-alert-conditions/"),
 ("New Relic, distributed tracing", "https://docs.newrelic.com/docs/distributed-tracing/concepts/introduction-distributed-tracing/"),
 ("NerdGraph API explorer", "https://api.newrelic.com/graphiql"),
]

COMPANY = [
 {"title": "A platform team instrumenting twelve services",
  "context": "Four platform engineers own observability for a product with twelve services on Kubernetes and about 3,000 requests a second at peak. They run New Relic agents in every service, an infrastructure and Kubernetes integration, and a policy per service generated from a template. Their work is mostly three things: making sure a new service is instrumented before it takes traffic, keeping the ingest bill flat as traffic grows, and keeping the alerts trustworthy enough that the rotation answers them.",
  "flow": [
   {"step": "Instrumentation is part of the service template, so a new service arrives with an agent, a name and distributed tracing already on.",
    "code": r"""env:
  - name: NEW_RELIC_LICENSE_KEY
    valueFrom: {secretKeyRef: {name: newrelic, key: license_key}}
  - name: NEW_RELIC_APP_NAME
    value: checkout
  - name: NEW_RELIC_DISTRIBUTED_TRACING_ENABLED
    value: "true"
  - name: NEW_RELIC_ATTRIBUTES_EXCLUDE
    value: "request.id,user.email,http.url_details.queryString\"""",
    "lang": "bash"},
   {"step": "Transaction names are the route, not the URL, so a facet by name is a facet by endpoint and cardinality stays bounded.",
    "code": r"""// name the transaction after the matched route
newrelic.setTransactionName("POST /orders/:id/charge");
// and the query that proves it stayed bounded
SELECT uniqueCount(name) FROM Transaction SINCE 1 day ago
# 186 names, not 210,441""",
    "lang": "sql"},
   {"step": "Every service gets the same three conditions from a template: p99 latency, error percentage with a volume floor, and loss of signal.",
    "code": r"""-- generated per service, not hand written
SELECT percentile(duration, 99) FROM Transaction WHERE appName = 'checkout' FACET name
SELECT percentage(count(*), WHERE error IS true), count(*) FROM Transaction WHERE appName = 'checkout'
SELECT count(*) FROM Transaction WHERE appName = 'checkout'    -- loss of signal, 10m""",
    "lang": "sql"},
   {"step": "Dashboards are one per team with a service filter variable, four panels, and an hour default, reviewed when a panel is added.",
    "code": r"""SELECT percentile(duration, 99) FROM Transaction
WHERE appName IN ({{app}}) SINCE 1 hour ago TIMESERIES 5 minutes
# the rule: a new panel comes with its query cost in the pull request""",
    "lang": "sql"},
   {"step": "Ingest is reviewed weekly by event type and by service, so the bill is a trend rather than a surprise.",
    "code": r"""SELECT count(*) FROM Transaction, Span, Log, Metric
SINCE 7 days ago FACET eventType(), appName TIMESERIES 1 day
# and the guard: a day at 2x the 7 day median opens an incident""",
    "lang": "sql"},
  ],
  "failures": [
   {"what": "A new service took traffic for two days with no telemetry at all",
    "why": "The service was deployed from a branch that predated the instrumentation in the template. The agent was never loaded, so there were no transactions, no entity, and no alert, and the gap was found by a customer report rather than by monitoring.",
    "fix": "A deployment check that queries the service's transaction count and fails the pipeline if the new version reports nothing in its first ten minutes, plus a loss of signal condition generated for every service from the same template."},
   {"what": "Ingest doubled in a month and the p99 answers did not get better",
    "why": "One team added a database statement as a span attribute on every query. The statements were unique per query with literals in them, so the attribute produced hundreds of thousands of values and the spans became the largest event type.",
    "fix": "Statements normalised to the operation and table before being recorded, an attribute allowlist in the agent config, and a weekly review of ingest by event type that would have caught it in the first week."},
   {"what": "The rotation stopped trusting the alerts after a week of night time pages",
    "why": "The error percentage conditions had no volume floor, so a service with four health checks a minute produced a five percent error rate from one failed probe, every night, on the maintenance job that ran at 02:00.",
    "fix": "A volume floor on every percentage condition, a maintenance job excluded by facet, and a review of pages per week as a metric the team watches."},
  ],
  "question": "Which of those three would a template have prevented, and which needs a check in the pipeline rather than a better template?",
 },
 {"title": "One backend engineer and a single service",
  "context": "A backend engineer at a fifteen person company owns one API: a few endpoints, a Postgres database, a queue worker. The company runs the New Relic free tier. There is no platform team and no observability budget, so every decision is about what is worth sending, and the tool has to answer questions during an incident without a second person to interpret it.",
  "flow": [
   {"step": "One agent on the API and one on the worker, both named explicitly, so the two processes do not merge into one entity.",
    "code": r"""# API
NEW_RELIC_APP_NAME=api
# worker
NEW_RELIC_APP_NAME=worker
# two names, two entities, two sets of transactions""",
    "lang": "bash"},
   {"step": "Distributed tracing on both, so a request that enqueues a job shows the worker as part of the same trace.",
    "code": r"""NEW_RELIC_DISTRIBUTED_TRACING_ENABLED=true
# and the queue client instrumented, or the trace stops at the enqueue""",
    "lang": "bash"},
   {"step": "Three alerts and nothing else: p99 on the slowest endpoint, error percentage with a floor, and no data.",
    "code": r"""SELECT percentile(duration, 99) FROM Transaction WHERE appName = 'api' FACET name
SELECT percentage(count(*), WHERE error IS true) FROM Transaction WHERE appName = 'api'
SELECT count(*) FROM Transaction WHERE appName IN ('api','worker')""",
    "lang": "sql"},
   {"step": "One dashboard with four panels and a filter, because a second dashboard nobody opens is a waste of attention.",
    "code": r"""-- p99 by endpoint, error percentage, throughput, and database time per endpoint
SELECT average(databaseDuration) FROM Transaction WHERE appName = 'api' FACET name SINCE 1 hour ago""",
    "lang": "sql"},
   {"step": "A monthly look at ingest by event type, because the free tier has a ceiling and the ceiling is the design constraint.",
    "code": r"""SELECT count(*) FROM Transaction, Span, Log, Metric SINCE 30 days ago FACET eventType()
# logs dominate: the debug level is the first thing to change""",
    "lang": "sql"},
  ],
  "failures": [
   {"what": "The worker crashed every night and nothing paged",
    "why": "The only alert was on the API's error rate. The worker's failures were recorded as errors on its own entity, which had no policy, and the queue backed up for six hours before anyone noticed the delay.",
    "fix": "A policy per entity, generated from a list rather than remembered, including a queue depth or job failure condition and a no data condition on the worker."},
   {"what": "The free tier ran out mid month and telemetry stopped",
    "why": "Debug logs were being forwarded to New Relic because the log appender was configured for local verbosity. Logs became 90 percent of the ingest, and the account hit its limit in the third week.",
    "fix": "Log level set per environment, log forwarding only for warn and above in production, and a monthly ingest check that takes two minutes."},
   {"what": "An incident took an hour longer because the trace stopped at the queue",
    "why": "The queue client was not instrumented, so the trace ended at the enqueue and the worker's processing appeared to be a separate, unrelated transaction. The slow part was the worker, and nobody could see the connection.",
    "fix": "The queue client instrumented so the trace context is propagated, and a check in staging that a request and its job share one trace id."},
  ],
  "question": "With one engineer and a free tier, which of those three would you fix first, and which would you accept as a known risk?",
 },
]

PROJECTS = [
 {"title": "Instrument a service and answer five questions",
  "brief": "Add the agent to a small API, enable distributed tracing, and write five NRQL queries that answer: is it healthy, what is slow, what is failing, what changed since last week, and what is it costing.",
  "time": "An evening",
  "stack": "A small API in any language with an official agent, New Relic free tier, NRQL",
  "steps": [
   {"text": "Install the agent, name the app, and confirm data arrives with one count query before touching anything else.",
    "code": r"""SELECT count(*) FROM Transaction WHERE appName = 'demo-api' SINCE 30 minutes ago"""},
   {"text": "Name transactions by route, not by URL, and check the distinct count stays small.",
    "code": r"""SELECT uniqueCount(name) FROM Transaction WHERE appName = 'demo-api' SINCE 1 hour ago
# 12 names, not 4,000"""},
   {"text": "Write the five queries with explicit windows, one of them using a percentile and one using a facet.",
    "code": r"""SELECT percentile(duration,99) FROM Transaction WHERE appName='demo-api' FACET name SINCE 1 hour ago
SELECT percentage(count(*), WHERE error IS true), count(*) FROM Transaction WHERE appName='demo-api' SINCE 1 hour ago
SELECT average(duration) FROM Transaction WHERE appName='demo-api' SINCE 1 hour ago COMPARE WITH 1 week ago
SELECT count(*) FROM Transaction, Span, Log, Metric FACET eventType() SINCE 1 day ago"""},
   {"text": "Enable distributed tracing, add a second service or a fake downstream, and prove one trace spans both.",
    "code": r"""SELECT count(*), average(duration) FROM Span WHERE trace.id = 'paste-a-trace-id' FACET name, `span.kind`"""},
   {"text": "Measure the ingest for a day and write down which event type dominates.",
    "code": r"""SELECT count(*) FROM Transaction, Span, Log, Metric SINCE 1 day ago FACET eventType()
# spans dominate: check the attributes before the bill does"""}],
  "done": ["Five queries that each answer a stated question, with explicit windows.",
           "A trace that spans two services, shown span by span.",
           "A distinct name count that stayed bounded after naming by route.",
           "A written note on which event type dominates ingest and why."],
  "learn": "That the answers are queries you write rather than screens you find, and that attribute and name design decides both the bill and whether a facet is readable."},
 {"title": "A dashboard and an alert policy from one template",
  "brief": "Write a dashboard with a service filter variable and four panels, then a policy with latency, errors and loss of signal, and apply both to two services from one template so the second one is free.",
  "time": "A weekend",
  "stack": "New Relic dashboards and alerts, the NerdGraph API, two small services or one service and a worker",
  "steps": [
   {"text": "Build the dashboard with a filter variable, so one dashboard serves every service.",
    "code": r"""SELECT percentile(duration,99) FROM Transaction WHERE appName IN ({{app}}) SINCE 1 hour ago TIMESERIES 5 minutes"""},
   {"text": "Keep it to four panels, each with a bounded default range, and write the cost of each query down.",
    "code": r"""-- p99 by endpoint, error percentage, throughput, database time
-- each one under a minute default range, 5 minute resolution"""},
   {"text": "Write the policy with three conditions, and make the percentage condition require a minimum volume.",
    "code": r"""SELECT percentage(count(*), WHERE error IS true) FROM Transaction WHERE appName = '{{app}}'
-- error_pct > 1 AND requests > 50
SELECT count(*) FROM Transaction WHERE appName = '{{app}}'   -- no data 10m"""},
   {"text": "Apply both to a second service by changing one variable, and verify with the API rather than the UI.",
    "code": r"""curl -s -X POST https://api.newrelic.com/graphql -H "Api-Key: $USER_KEY" -H 'Content-Type: application/json' \
  -d '{"query":"{ actor { account(id: '"$ACCOUNT"') { alerts { policies { name conditions { name } } } } } }"}' | jq"""},
   {"text": "Test the alerts by making the service slow and stopping the agent, and confirm both incidents open.",
    "code": r"""# 1. inject 2s of latency: latency incident opens within the window
# 2. stop the agent: loss of signal incident opens after 10 minutes"""}],
  "done": ["One dashboard serving two services through a filter variable.",
           "Three conditions per service, with a volume floor and a loss of signal.",
           "Both services configured from one template, verified through the API.",
           "Both alerts tested by causing the condition, not by waiting for one."],
  "learn": "That alerts and dashboards are configuration you can generate and test, and that a percentage without a volume floor is a future night time page."},
 {"title": "Find the cardinality in your own data",
  "brief": "Take an instrumented service, find the attributes with the highest distinct value counts, and reduce ingest by at least half without losing an answer you needed.",
  "time": "An evening",
  "stack": "New Relic, NRQL, an agent config you can change",
  "steps": [
   {"text": "Find which event type dominates, and which app, before touching attributes.",
    "code": r"""SELECT count(*) FROM Transaction, Span, Log, Metric SINCE 1 day ago FACET eventType(), appName"""},
   {"text": "Count distinct values per candidate attribute, which is the measure of cardinality.",
    "code": r"""SELECT uniqueCount(`request.id`), uniqueCount(`user.id`), uniqueCount(`http.url`)
FROM Span WHERE appName = 'demo-api' SINCE 1 day ago"""},
   {"text": "Drop the identifier attributes at the agent and normalise the URL to a route.",
    "code": r"""# NEW_RELIC_ATTRIBUTES_EXCLUDE=request.id,user.email
# and in code: span.setAttribute("route", req.route.path) instead of the full url"""},
   {"text": "Measure again after a day, and check that the query you rely on still answers.",
    "code": r"""SELECT count(*) FROM Span WHERE appName = 'demo-api' SINCE 1 day ago
# 38.2M -> 4.0M
SELECT percentile(duration,99) FROM Transaction WHERE appName='demo-api' FACET name SINCE 1 hour ago"""},
   {"text": "Write the guard: a weekly query on ingest by event type with a threshold, and a note on which attribute was the cause.",
    "code": r"""-- alert: a day at 2x the 7 day median ingest for any app
SELECT count(*) FROM Span SINCE 7 days ago FACET appName TIMESERIES 1 day"""}],
  "done": ["Ingest halved, measured before and after with the same query.",
           "The attributes responsible named, with their distinct value counts.",
           "The query you rely on still answering the same question after the change.",
           "A weekly guard so the next attribute is visible in days rather than in an invoice."],
  "learn": "That cost is an attribute design decision, and that the fastest way to halve a bill is to stop sending the one field that has a value per request."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Agents, the collector, and the event data underneath": {
  "svg": chain([
   {"t": "Application process", "s": "the agent library instruments the framework and the calls it makes", "f": "fails here: the agent is not loaded, so nothing is ever produced"},
   {"t": "Agent buffer", "s": "events are batched in memory and sent over HTTPS", "f": "fails here: the buffer fills and drops payloads when the collector is unreachable"},
   {"t": "Collector", "s": "validates the account key and the region, then writes", "f": "fails here: a key from the other region is accepted for transport and lands nowhere you can query"},
   {"t": "Time series database", "s": "stores events with a type and attributes, indexed for aggregation", "f": "fails here: high cardinality attributes multiply the stored series and the cost"},
   {"t": "Entity model", "s": "derives services, hosts and dependencies from the data that arrived", "f": "fails here: an entity exists only because events arrived, so a silent service has no entity to look at"},
   {"t": "NRQL and the UI", "s": "every screen and alert is a query over those events", "f": "fails here: a query without a time window defaults to a range that hides the incident"},
  ]),
  "caption": "From a request inside your process to a chart, and the six places telemetry disappears.",
  "steps": steps(
   ("Application process", "runs the agent library, which instruments the framework, times transactions and records errors and spans", "events in memory: Transaction, Span, TransactionError", "an agent that is not attached produces nothing at all, and the application looks healthy because there is no data to contradict it"),
   ("Agent buffer", "batches events and sends them over HTTPS to the collector for its region", "compressed payloads on a schedule", "when the network blocks the collector, the buffer fills and drops the oldest payloads, so the gap is invisible until someone notices a flat chart"),
   ("Collector", "authenticates the account key, checks the region, and writes into the database", "accepted events, or an error the agent logs", "a US collector with an EU account key accepts the traffic and stores it where your account never looks, which is the classic silent failure"),
   ("Time series database", "stores each event with its type and attributes, indexed for aggregation over time", "queryable events, and a bill measured by volume", "an attribute with a unique value per request multiplies the stored series, so one line of instrumentation becomes the largest line on the invoice"),
   ("Entity model", "derives a service or host entity from the events that arrived, and links them into a dependency map", "an entity, its golden metrics and its relationships", "a service that stops reporting does not show as broken: it shows as absent, and absence is only visible if something watches for it"),
   ("NRQL and the UI", "serves every chart, dashboard and alert from a query over those events", "a number, a series, or an incident", "a query without SINCE uses a default window, and an average instead of a percentile hides the tail that users are reporting"),
  ),
 },
 "Alerts: NRQL conditions, policies, and the mute nobody remembers": {
  "svg": chain([
   {"t": "NRQL condition", "s": "a query, an aggregation window, and a threshold", "f": "fails here: an average threshold that the incident never crosses"},
   {"t": "Evaluation", "s": "the window is evaluated on a schedule, N of M windows must fail", "f": "fails here: a window shorter than the check interval misses events between runs"},
   {"t": "Policy", "s": "groups conditions and decides how incidents are created", "f": "fails here: one policy for everything, so unrelated conditions collapse into one incident"},
   {"t": "Mute rules", "s": "suppress notifications for a period", "f": "fails here: a mute from a maintenance window in March is still on in December"},
   {"t": "Workflow and destination", "s": "decides who is notified and through which channel", "f": "fails here: a destination that was never tested delivers nothing, and the incident exists only in the UI"},
   {"t": "The person on call", "s": "gets a page, or gets nothing", "f": "fails here: no loss of signal condition, so a dead agent is silence rather than an incident"},
  ]),
  "caption": "The path from a query to a phone, and the six ways an alert ends up silent.",
  "steps": steps(
   ("NRQL condition", "defines the query, the threshold and whether it is static or baseline", "a condition the platform evaluates on a schedule", "a threshold on an average is satisfied by 96 percent of fast requests, so a slow tail never opens an incident"),
   ("Evaluation", "slides a window over the data and decides whether the condition is breached", "a breach, or a pass, per evaluation", "a one minute aggregation window checked every five minutes reads a fifth of the data and misses short incidents entirely"),
   ("Policy", "groups conditions and sets the incident preference for how breaches become incidents", "an incident, or an addition to an existing one", "every condition in one policy with a per condition preference means a database blip and a dead service become one incident nobody can read"),
   ("Mute rules", "suppress notifications for a scope and a period", "silence, which looks exactly like a healthy system", "a mute applied for a maintenance window and never ended is the most common reason an alert did not fire during an outage"),
   ("Workflow and destination", "routes the incident to email, Slack, PagerDuty or a webhook", "a notification, and a delivery record", "an untested destination with a stale token fails silently, and the incident never leaves the platform"),
   ("The person on call", "triages the page, or does not get one", "an action, and a postmortem if it was missed", "without a loss of signal condition, a service whose agent died produces no breach at all, so the healthiest looking service can be the one that is not reporting"),
  ),
 },
}}

VIDEOS = {
 "Agents, the collector, and the event data underneath": {
  "id": "-rzGZRgliSs", "title": "New Relic Fundamentals Platform Training Part - 1",
  "channel": "DevOps Tutorials", "length": "2:59:07", "views": "94K",
  "why": "Three hours, and the first part covers the account, the agent and where the data lands, which is the mental model everything else hangs off. Long, and the 94K views are because nothing else covers the platform end to end.",
 },
 "NRQL: a query over event tables, not a log search": {
  "id": "59oJ3L0vQTM", "title": "Exploring Your Data Using NRQL",
  "channel": "New Relic", "length": "56:08", "views": "11K",
  "why": "An hour from the vendor on the query language itself, with the event types and the clauses demonstrated in the query editor. Small at 11K views and the most complete walkthrough of NRQL on the platform's own channel.",
 },
 "APM: transactions, traces, and errors that never surface": {
  "id": "6zRkpPTVjwc", "title": "Solve Errors Proactively with Errors Inbox",
  "channel": "New Relic", "length": "3:05", "views": "11K",
  "why": "Three minutes on grouping, triage and assigning errors, which is the workflow behind the error numbers rather than the numbers themselves. Short, and it is the vendor's own demo of the screen you use during an incident.",
 },
 "Infrastructure and integrations: what you turn on, and what it costs": {
  "id": "OVJt-h2uHYU", "title": "New Relic Full Stack Monitoring Setup in Kubernetes | Step-by-Step",
  "channel": "Bhoopesh Sharma", "length": "15:11", "views": "3.5K",
  "why": "Fifteen minutes installing the Kubernetes integration and the agents together, which is the point where volume decisions get made. A small channel at 3.5K views, and it shows the setup rather than only the result.",
 },
 "Alerts: NRQL conditions, policies, and the mute nobody remembers": {
  "id": "ViBvw6xfGzc", "title": "Creating your first Alerts conditions",
  "channel": "New Relic", "length": "3:00", "views": "18K",
  "why": "Three minutes creating a condition and a policy, which is the smallest useful loop and the one people skip. It does not cover muting or loss of signal, so read the conditions on this page for the parts that decide whether an alert is silent.",
 },
 "Dashboards and the cost of a query": {
  "id": "ONmECsT6aec", "title": "New Relic Fundamentals: A Guide to Dashboards",
  "channel": "RootPerformance", "length": "1:55", "views": "10.6K",
  "why": "Under two minutes on what a widget is and how the time range and variables change it, which is the whole design problem in one short demo. Small channel, and the pacing is why it works as an orientation.",
 },
 "Retention, cardinality and the bill": {
  "id": "_4bSZnIsw6Y", "title": "How to Fix High-Cardinality Costs with New Relic Cardinality Control",
  "channel": "New Relic", "length": "2:38", "views": "473",
  "why": "Two and a half minutes from the vendor on exactly the failure that triples a bill, with the control that stops it. Very small at 473 views, and it is the only video here that addresses cost directly.",
 },
 "When the agent is the problem: no data, wrong data, missing spans": {
  "id": "D2HOkAh3ohw", "title": "Troubleshooting with New Relic infrastructure monitoring",
  "channel": "New Relic", "length": "5:38", "views": "3.6K",
  "why": "Five minutes on reading the host and process data when something is not reporting, which is the same investigation as a missing agent. Small at 3.6K views, and it is the vendor walking through the actual triage.",
 },
}
C = []

C.append({
 "name": "Service maps",
 "lang": "sql",
 "body": "A service map is a picture of which service calls which, with throughput, error rate and latency on every edge, and it is built from the traces your agents send rather than from configuration you write. That is the important part: the map is only as complete as your instrumentation, so an edge appears when a caller and a callee both report a span with the same trace and a parent child relationship, and it disappears when the hop is not instrumented. Databases, caches and external HTTP calls show up as external segments on the calling service, message queues show up only if the producer and consumer both propagate the trace context, and a hop through an uninstrumented proxy will look like a direct call with all the latency attributed to the caller. Read the map for three things: an edge with a red error rate, an edge with latency much higher than the service's own reported duration, and a service with traffic but no downstream, which usually means the instrumentation is missing rather than the dependency being gone. The map is also how you find the dependency nobody documented, because it is drawn from observed traffic rather than from an architecture diagram that was last updated two years ago. The mistake people make is treating a gap in the map as proof that a dependency does not exist, and then hunting for a latency source in the wrong service.",
 "code": """-- the edges behind the map, from the spans rather than the drawing
SELECT count(*) AS calls,
       average(duration) AS avg_s,
       percentile(duration, 95) AS p95_s
FROM Span
WHERE span.kind = 'client'
FACET appName, peer.hostname
SINCE 1 hour ago LIMIT 20

-- a service with traffic but nothing downstream: instrumentation gap, not a real leaf
SELECT count(*) FROM Span
WHERE span.kind = 'client'
FACET appName
SINCE 1 hour ago

-- the caller's reported time against the callee's, which is how you spot an uninstrumented hop
SELECT average(duration) AS caller_ms
FROM Span WHERE span.kind = 'client' AND appName = 'checkout'
SINCE 30 minutes ago
SELECT average(duration) AS callee_ms
FROM Transaction WHERE appName = 'payments'
SINCE 30 minutes ago""",
})

C.append({
 "name": "Logs in context",
 "lang": "sql",
 "body": "Logs are cheap to collect and useless in bulk, so the value is in the join: a log line that carries the trace id lets you go from a slow transaction to the exact lines it wrote, and a log line with no correlation id is a line you will read by scrolling. New Relic links the two through the agent, which injects trace and span ids into your logging context and forwards the logs, so a log entry in the Log table carries trace.id and span.id alongside message and level. Turn it on deliberately: forwarding every log at debug level from every service is the fastest way to blow up both the bill and the query latency, so set the level per environment, sample the noisy services, and keep the correlation fields. Then use the ids in both directions, which is the part that makes it worth the work: from a slow trace, pull its logs, and from an error log, pull the transaction it happened inside. Attributes you add yourself are what make the logs queryable, so put service, environment, tenant and request id in the structured fields rather than in the message string, because parsing a message at query time is slow and brittle. The mistake people make is shipping logs with the trace id inside the human readable message, which looks correlated in the UI and cannot be filtered on.",
 "code": """-- from a slow transaction to the lines it wrote
SELECT message, level, timestamp
FROM Log
WHERE trace.id = 'a1b2c3d4e5f60718'
SINCE 2 hours ago
ORDER BY timestamp ASC

-- from an error log back to the transaction it happened inside
SELECT transactionName, duration, error.message
FROM Transaction
WHERE trace.id IN (
  SELECT uniques(trace.id, 50) FROM Log
  WHERE level = 'ERROR' AND service.name = 'checkout' SINCE 30 minutes ago
)
SINCE 30 minutes ago

-- the attributes worth having on every line, in structured fields rather than the message
SELECT count(*) FROM Log
WHERE service.name = 'checkout'
FACET environment, tenant.id
SINCE 1 hour ago

-- the volume check before you turn the level up in production
SELECT count(*) FROM Log
FACET service.name, level
SINCE 1 day ago LIMIT 20""",
})

C.append({
 "name": "Synthetics",
 "lang": "bash",
 "body": "Synthetic monitoring is the only check that runs when nobody is using your product, which makes it the thing that catches a broken deploy at three in the morning before a customer does. There are three kinds. A ping monitor just checks that a host answers. A simple or multi step API monitor sends requests and asserts on status, body content and response time, which is how you cover a login endpoint or a checkout API without a browser. A scripted browser monitor drives a real browser through a journey, which is the only way to catch a front end regression, and the most expensive and fragile of the three because a selector change breaks it. Run them from public locations for a view of what customers see, and from private locations, a container you host, for internal endpoints and for a service that is not reachable from the internet. Assert on the things that mean the product works, not on 200 responses alone, and make the monitor fail loudly in the alert policy rather than quietly in a dashboard. The mistake people make is writing a scripted browser monitor for a journey with a hundred steps and no stable selectors, so it fails on a Tuesday because a button moved and the team learns to ignore the alert.",
 "code": """# an API monitor that asserts the product works, not just that the server answers
curl -sS -X POST "https://synthetics-api.newrelic.com/synthetics/api/v3/monitors" \\
  -H "Api-Key: $NR_USER_KEY" -H 'Content-Type: application/json' -d '
{
  "name": "checkout api smoke",
  "type": "SCRIPT_API",
  "frequency": 5,
  "locations": ["AP_SOUTH_1", "US_EAST_1"],
  "status": "ENABLED",
  "script": "var assert = require(\\"assert\\");\\nvar opts = { url: \\"https://api.example.com/health\\" };\\n$http.get(opts, function (err, response, body) {\\n  assert.ok(!err, \\"request failed\\");\\n  assert.equal(response.statusCode, 200, \\"status\\");\\n  var payload = JSON.parse(body);\\n  assert.equal(payload.db, \\"ok\\", \\"database\\");\\n  assert.ok(payload.pending_jobs < 1000, \\"queue backed up\\");\\n});"
}'

# the results, in NRQL, including the ones that only fail from one location
SELECT percentage(count(*), WHERE result = 'FAILED') AS failure_rate
FROM SyntheticCheck
FACET monitorName, location
SINCE 1 hour ago

SELECT average(duration) AS avg_ms, percentile(duration, 95) AS p95_ms
FROM SyntheticCheck
WHERE monitorName = 'checkout api smoke'
SINCE 1 day ago TIMESERIES""",
})

C.append({
 "name": "Profiling",
 "lang": "bash",
 "body": "Tracing tells you which transaction was slow and which span held the time. A profiler tells you which function inside that span was burning CPU, which is a different question and the one you need when the span is your own code. New Relic's continuous profiler samples the stack of a running process at a fixed interval and aggregates the samples into a flame graph, so you get a distribution of where the CPU actually went rather than the timing of one call path. Use it for the two shapes that tracing cannot resolve: a transaction that is slow because of code you own, and a service whose CPU is high with no single slow transaction, which is usually a hot loop, a serialisation cost or garbage collection. Read the flame graph from the widest frame down, not from the top: the widest frame is where the time went, and the leaf at the bottom is only interesting if it is somewhere you can change. Compare two time windows, before and after a deploy, rather than looking at one, because the absolute profile of a healthy service is not a useful baseline. The mistake people make is reading the top of the stack as the culprit, when the frame that owns the time is usually a caller three levels up.",
 "code": """# profiling is on by default in the APM agent; confirm it and check the process
newrelic-admin run-program python app.py
grep -i "profiler" /var/log/newrelic/newrelic-python-agent.log | tail -5

# which transactions own the CPU, before you open the flame graph
SELECT sum(duration) AS cpu_seconds, count(*) AS calls
FROM Transaction
WHERE appName = 'checkout'
FACET name
SINCE 1 hour ago LIMIT 10

# compare this window with the same window yesterday, so a deploy shows up as a delta
SELECT average(duration) AS avg_s
FROM Transaction
WHERE appName = 'checkout' AND name = 'WebTransaction/Action/checkout'
SINCE 1 hour ago COMPARE WITH 1 day ago TIMESERIES

# high CPU with no slow transaction: look for the hot path, not a single call
SELECT average(cpuUtilization) AS cpu
FROM SystemSample
WHERE entityName = 'checkout-host-1'
SINCE 1 hour ago TIMESERIES""",
})

C.append({
 "name": "Change tracking and deploy markers",
 "lang": "bash",
 "body": "Every incident starts with a question about what changed, and a deploy marker answers it before anyone opens a terminal. New Relic draws change events, deploys, config changes and feature flag flips on the same timeline as your charts, so the correlation is visible instead of remembered. Send a marker from the pipeline at the moment of deploy, with the version, the commit and the person, and send markers for the other changes that cause incidents: a database migration, a load balancer change, a feature flag turned on for ten percent. Then use them in the alert: a policy that fires within minutes of a deploy is usually a deploy problem, and the first response should be to look at the marker rather than the metrics. The marker is only useful if it is automatic, because the deploy that breaks production is exactly the one where someone forgot to annotate the chart by hand. Wire it as the last step of the pipeline after the health check, so a failed deploy still leaves a marker showing what was attempted. The mistake people make is tracking deploys in a spreadsheet and correlating by memory, which works until there are three deploys an hour and nobody can say which one landed before the latency graph turned.",
 "code": """# a deploy marker from the pipeline, at the moment of the deploy
curl -sS -X POST "https://api.newrelic.com/graphql" \\
  -H "Api-Key: $NR_USER_KEY" -H 'Content-Type: application/json' -d '
{
  "query": "mutation($accountId: Int!, $change: ChangeTrackingCreateEventInput!) { changeTrackingCreateEvent(accountId: $accountId, changeTrackingEvent: $change) { changeTrackingEvent { changeTrackingId } } }",
  "variables": {
    "accountId": 1234567,
    "change": {
      "entitySearchQuery": "name = \\"checkout\\" AND domain = 'APM'",
      "changeType": "DEPLOYMENT",
      "category": "Deployment",
      "shortDescription": "checkout 4.18.2 to production",
      "description": "commit 8f21c4d, deploy by pipeline, health check passed",
      "groupId": "8f21c4d",
      "user": "deploy-bot",
      "timestamp": 1772350000000
    }
  }
}' | jq '.data.changeTrackingCreateEvent.changeTrackingEvent.changeTrackingId'

# what changed in the window around the incident
SELECT * FROM ChangeTrackingEvent
WHERE entity.guid = 'YOUR_ENTITY_GUID'
SINCE 3 hours ago

# the alert that should point at a marker instead of at the metrics
SELECT average(duration) AS p50, percentile(duration, 95) AS p95
FROM Transaction
WHERE appName = 'checkout'
SINCE 2 hours ago TIMESERIES""",
})

C.append({
 "name": "Security monitoring",
 "lang": "sql",
 "body": "Security monitoring in an observability platform is about joining the two datasets you already have: the vulnerabilities the scanners and agents find, and the traffic the services actually serve. New Relic ingests findings from its own agents, from cloud posture scanning and from third party scanners into a vulnerability inbox, where each finding is tied to the entity it affects, so the useful question is not how many critical vulnerabilities exist but which of them sit on a service that receives production traffic and has no compensating control. Pair that with audit logs: who changed the alert policy, who deleted the dashboard, who rotated the key, because an incident review that cannot answer those questions is guessing. Then keep the security signals in the same alerting path as the availability signals, so a spike in authorization failures or in a WAF block rate pages someone, rather than sitting in a report nobody opens on a Friday. Treat the vulnerability count as a trend and the exposure as the risk: the same finding on an internal batch job and on the public checkout API are not the same priority. The mistake people make is treating the platform as a scanner, buying a compliance number, and never connecting the findings to the entities that serve traffic.",
 "code": """-- findings that matter: open, critical, and on an entity with real traffic
SELECT count(*) FROM Vulnerability
WHERE severity IN ('CRITICAL', 'HIGH') AND status = 'OPEN'
FACET entity.name, entity.type
SINCE 1 day ago

-- the exposure question: does the affected entity serve production traffic
SELECT latest(vulnerability.title) AS finding,
       latest(vulnerability.cvssScore) AS cvss,
       latest(entity.name) AS service
FROM Vulnerability
WHERE status = 'OPEN' AND severity = 'CRITICAL'
FACET vulnerability.id
SINCE 1 day ago LIMIT 20

-- authorization failures and WAF blocks, in the same alerting path as availability
SELECT count(*) FROM TransactionError
WHERE error.class LIKE '%Authorization%'
SINCE 1 hour ago TIMESERIES

-- who changed the configuration, for the incident review
SELECT actor.email, action, targetId, timestamp
FROM NrAuditEvent
WHERE action LIKE '%ALERT%' OR action LIKE '%DASHBOARD%'
SINCE 7 days ago LIMIT 50""",
})

C.append({
 "name": "Infrastructure as code with Terraform",
 "lang": "bash",
 "body": "Alerts, dashboards and monitors configured by hand in a UI drift the moment two people touch them, and they cannot be reviewed, reverted or recreated in a new account. Terraform fixes that with the New Relic provider, and the useful split is: policies, conditions, mute rules, synthetics monitors and dashboards go in code, while the queries you are still exploring stay in the UI until they are worth keeping. The provider needs an account id and a user key with the right scope, both from the environment rather than the repository. Then the resources you will actually use: an alert policy, one NRQL condition per signal, a mute rule for the maintenance window, a synthetics monitor per critical journey, and dashboards as JSON so the diff is readable. Import the existing objects rather than recreating them, so the first apply does not delete production alerting. Keep the state in a remote backend with locking, because two engineers applying alert changes at once is how a mute rule disappears. Then review the plan like code, since a changed threshold in a diff is exactly the kind of change that should get a second pair of eyes. The mistake people make is importing half the account and leaving the other half managed by hand, so the next apply silently removes the conditions nobody imported.",
 "code": """# alerting and monitors as code, applied by the pipeline like everything else
terraform {
  required_providers {
    newrelic = { source = "newrelic/newrelic", version = "~> 3.0" }
  }
  backend "s3" {
    bucket = "acme-tf-state"
    key    = "newrelic/checkout.tfstate"
    region = "ap-south-1"
  }
}

provider "newrelic" {}

variable "account_id" { type = number }
variable "user_key"   { type = string, sensitive = true }

resource "newrelic_alert_policy" "checkout" {
  name                = "checkout availability"
  incident_preference = "PER_CONDITION"
}

resource "newrelic_nrql_alert_condition" "p95_latency" {
  policy_id                    = newrelic_alert_policy.checkout.id
  name                         = "checkout p95 latency"
  type                         = "static"
  nrql {
    query = "SELECT percentile(duration, 95) FROM Transaction WHERE appName = 'checkout'"
  }
  critical {
    operator              = "above"
    threshold             = 0.8
    threshold_duration    = 300
    threshold_occurrences = "ALL"
  }
  aggregation_window = 60
  aggregation_method = "event_flow"
  aggregation_delay  = 120
}

resource "newrelic_alert_muting_rule" "deploy_window" {
  name       = "deploy window"
  enabled    = true
  policy_id  = newrelic_alert_policy.checkout.id
  schedule {
    time_zone = "Asia/Kolkata"
    start_time = "2026-03-01T02:00:00"
    end_time   = "2026-03-01T03:00:00"
  }
}

resource "newrelic_synthetics_monitor" "checkout_api" {
  name             = "checkout api smoke"
  type             = "SIMPLE"
  frequency        = 5
  status           = "ENABLED"
  locations_public = ["AP_SOUTH_1", "US_EAST_1"]
  uri              = "https://api.example.com/health"
  validation_string = "ok"
}

# import what already exists before the first apply, or it will be recreated
terraform import newrelic_alert_policy.checkout 1234567:987654
terraform plan -out tfplan && terraform apply tfplan""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Reading a service map as an inventory",
  "wrong": "A dependency is missing from the map, so the team concludes the service does not call it and looks for the latency somewhere else.",
  "right": "Treat a missing edge as a missing span first. Check whether the hop is instrumented, whether trace context is propagated across the queue or proxy, and only then believe the map.",
  "why": "The map is drawn from observed spans. Every uninstrumented hop is an edge that does not exist, and the latency of that hop gets attributed to the caller.",
 },
 {
  "title": "Forwarding every log at debug level",
  "wrong": "Logs in context is switched on for all services with the agent default level left at debug, and the bill and the query times both triple.",
  "right": "Set the level per environment, sample the noisy services, and keep the correlation attributes (trace.id, service, environment, tenant) on every line that survives.",
  "why": "The value of logs is the join, not the volume. Correlation ids are cheap and the volume is what costs money and query time.",
 },
])

PAGE["interview"].extend([
 {"q": "How is a service map built, and when would you not trust it?",
  "a": "From spans: an edge appears when a client span in one service and a server span in another share a trace and a parent child link. It is untrustworthy wherever instrumentation is missing, which is usually message queues, uninstrumented proxies and calls to dependencies whose agents are not installed. A service with traffic and no downstream edges is the signal to check instrumentation before believing it is a leaf."},
 {"q": "What do you get from synthetics that APM does not give you?",
  "a": "An outside view with no users involved. APM tells you what happened during real traffic, so it sees nothing when traffic stops, and it cannot see a broken front end or a DNS or certificate problem that stops requests before they arrive. Synthetics also run from multiple locations, so a regional or CDN problem shows up as one location failing."},
 {"q": "Tracing says a span is slow but not which function. What next?",
  "a": "A continuous profiler on that service, which samples stacks and aggregates them into a flame graph. Read from the widest frame down, compare the window before and after the deploy, and look for CPU rather than wall clock, since a profiled function that is fast but called in a loop shows up as a wide frame rather than a long one."},
 {"q": "How do you make deploy correlation automatic?",
  "a": "A change tracking event posted from the pipeline as its last step, with the version, commit and actor, plus markers for migrations and feature flag changes. Then the chart and the alert show what changed in the window without anyone remembering, and the first thing an on call engineer checks is the marker rather than the metrics."},
 {"q": "What belongs in Terraform and what does not?",
  "a": "Policies, conditions, mute rules, synthetics monitors and dashboards belong in code, because they need review, history and reproduction in a new account. Exploratory queries stay in the UI until they are worth keeping. Import existing objects before the first apply and keep the state remote with locking, or the next apply deletes whatever was managed by hand."},
])

INTERVIEW_KINDS.extend(["practical", "fundamentals", "debugging", "practical", "practical"])

PAGE["concepts"][10]["code"] = '''# an API monitor that asserts the product works, not just that the server answers
curl -sS -X POST "https://synthetics-api.newrelic.com/synthetics/api/v3/monitors" \\
  -H "Api-Key: $NR_USER_KEY" -H 'Content-Type: application/json' -d '
{
  "name": "checkout api smoke",
  "type": "SCRIPT_API",
  "frequency": 5,
  "locations": ["AP_SOUTH_1", "US_EAST_1"],
  "status": "ENABLED",
  "script": "var assert = require(\\"assert\\");\\nvar opts = { url: \\"https://api.example.com/health\\" };\\n$http.get(opts, function (err, response, body) {\\n  assert.ok(!err, \\"request failed\\");\\n  assert.equal(response.statusCode, 200, \\"status\\");\\n  var payload = JSON.parse(body);\\n  assert.equal(payload.db, \\"ok\\", \\"database\\");\\n  assert.ok(payload.pending_jobs < 1000, \\"queue backed up\\");\\n});"
}'

# the results, including the failures that only happen from one location
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT percentage(count(*), WHERE result = "FAILED") AS failure_rate FROM SyntheticCheck FACET monitorName, location SINCE 1 hour ago'

newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT average(duration) AS avg_ms, percentile(duration, 95) AS p95_ms FROM SyntheticCheck WHERE monitorName = "checkout api smoke" SINCE 1 day ago TIMESERIES'
'''

PAGE["concepts"][11]["code"] = '''# profiling is on by default in the APM agent; confirm it and check the process
newrelic-admin run-program python app.py
grep -i "profiler" /var/log/newrelic/newrelic-python-agent.log | tail -5

# which transactions own the CPU, before you open the flame graph
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT sum(duration) AS cpu_seconds, count(*) AS calls FROM Transaction WHERE appName = "checkout" FACET name SINCE 1 hour ago LIMIT 10'

# compare this window with the same window yesterday, so a deploy shows up as a delta
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT average(duration) AS avg_s FROM Transaction WHERE appName = "checkout" AND name = "WebTransaction/Action/checkout" SINCE 1 hour ago COMPARE WITH 1 day ago TIMESERIES'

# high CPU with no slow transaction: look for the hot path, not a single call
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT average(cpuUtilization) AS cpu FROM SystemSample WHERE entityName = "checkout-host-1" SINCE 1 hour ago TIMESERIES'
'''

PAGE["concepts"][12]["code"] = '''# a deploy marker from the pipeline, at the moment of the deploy
curl -sS -X POST "https://api.newrelic.com/graphql" \\
  -H "Api-Key: $NR_USER_KEY" -H 'Content-Type: application/json' -d '
{
  "query": "mutation($accountId: Int!, $change: ChangeTrackingCreateEventInput!) { changeTrackingCreateEvent(accountId: $accountId, changeTrackingEvent: $change) { changeTrackingEvent { changeTrackingId } } }",
  "variables": {
    "accountId": 1234567,
    "change": {
      "entitySearchQuery": "name = \\"checkout\\" AND domain = '"'"'APM'"'"'",
      "changeType": "DEPLOYMENT",
      "category": "Deployment",
      "shortDescription": "checkout 4.18.2 to production",
      "description": "commit 8f21c4d, deploy by pipeline, health check passed",
      "groupId": "8f21c4d",
      "user": "deploy-bot",
      "timestamp": 1772350000000
    }
  }
}' | jq '.data.changeTrackingCreateEvent.changeTrackingEvent.changeTrackingId'

# what changed in the window around the incident
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT * FROM ChangeTrackingEvent WHERE entity.guid = "YOUR_ENTITY_GUID" SINCE 3 hours ago'

# the alert that should point at a marker instead of at the metrics
newrelic nrql query --accountId "$NR_ACCOUNT_ID" \\
  --query 'SELECT average(duration) AS p50, percentile(duration, 95) AS p95 FROM Transaction WHERE appName = "checkout" SINCE 2 hours ago TIMESERIES'
'''

PAGE["concepts"][14]["lang"] = "hcl"
PAGE["concepts"][14]["code"] = '''terraform {
  required_providers {
    newrelic = {
      source  = "newrelic/newrelic"
      version = "~> 3.0"
    }
  }
  backend "s3" {
    bucket = "acme-tf-state"
    key    = "newrelic/checkout.tfstate"
    region = "ap-south-1"
  }
}

provider "newrelic" {}

variable "account_id" {
  type = number
}

variable "user_key" {
  type      = string
  sensitive = true
}

resource "newrelic_alert_policy" "checkout" {
  name                = "checkout availability"
  incident_preference = "PER_CONDITION"
}

resource "newrelic_nrql_alert_condition" "p95_latency" {
  policy_id = newrelic_alert_policy.checkout.id
  name      = "checkout p95 latency"
  type      = "static"
  nrql {
    query = "SELECT percentile(duration, 95) FROM Transaction WHERE appName = 'checkout'"
  }
  critical {
    operator              = "above"
    threshold             = 0.8
    threshold_duration    = 300
    threshold_occurrences = "ALL"
  }
  aggregation_window = 60
  aggregation_method = "event_flow"
  aggregation_delay  = 120
}

resource "newrelic_alert_muting_rule" "deploy_window" {
  name      = "deploy window"
  enabled   = true
  policy_id = newrelic_alert_policy.checkout.id
  schedule {
    time_zone  = "Asia/Kolkata"
    start_time = "2026-03-01T02:00:00"
    end_time   = "2026-03-01T03:00:00"
  }
}

resource "newrelic_synthetics_monitor" "checkout_api" {
  name              = "checkout api smoke"
  type              = "SIMPLE"
  frequency         = 5
  status            = "ENABLED"
  locations_public  = ["AP_SOUTH_1", "US_EAST_1"]
  uri               = "https://api.example.com/health"
  validation_string = "ok"
}

# then, from the pipeline:
# terraform import newrelic_alert_policy.checkout 1234567:987654
# terraform plan -out tfplan && terraform apply tfplan
'''
