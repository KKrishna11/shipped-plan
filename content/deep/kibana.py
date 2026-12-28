# -*- coding: utf-8 -*-
"""Deep page: Kibana."""

from diagrams import chain, steps

PAGE = {
 "title": "Kibana",
 "standfirst": "Kibana is a browser in front of Elasticsearch. It stores no logs, indexes nothing and answers nothing on its own: every chart is a query, every dashboard is a set of queries, and every slow screen is a slow search. Learn that and the tool becomes predictable. Forget it and you will spend a week tuning a UI that was never the problem.",
 "what": {
  "plain": "Kibana is a web application, served by its own Node process, that talks to Elasticsearch over HTTP. You point it at a cluster, define data views over index patterns, and it builds queries from what you click: Discover runs a search, a Lens chart runs an aggregation, an alert rule runs a query on a schedule. Its own state, which is saved searches, dashboards, data views, alert rules and spaces, lives in Elasticsearch in a system index called .kibana. That means two things follow from the architecture: Kibana's version has to match the cluster's major version, and if the cluster is slow, Kibana is slow, because Kibana is waiting.",
  "picture": "An on-call engineer opens a dashboard during an incident and it takes 38 seconds to paint. The instinct is to give Kibana more memory. The actual query spans 412 shards across 90 daily indices, because nobody set up a lifecycle policy and every day's logs live forever in their own index. Narrowing the time range to fifteen minutes makes the same dashboard load in 1.2 seconds, which proves the point: the dashboard was fine, the cluster was asked to read 90 indices to draw a line chart.",
  "aside": "The most useful habit with Kibana is to look at the request it sends. Every panel has an inspect option that shows the Elasticsearch query, and reading that query tells you whether the problem is the panel, the mapping or the cluster. It is the same skill as reading a slow SQL query, in a different syntax.",
 },
 "why": {
  "problem": "You have logs, metrics or events in Elasticsearch and no way to look at them. curl works for one query and fails as a way to work: nobody on a team can share a curl, nobody can put it on a wall during an incident, and nobody can click through from a spike to the individual events behind it. Kibana exists to make the cluster readable by people who are not going to write JSON queries at 3am.",
  "before": "Before Kibana, the same job was grep across a fleet, or a home grown page with a text box, or a commercial log tool with a licence per gigabyte. Elasticsearch made the storage and search cheap and left the reading to whoever could write a query. Kibana turned that into data views, saved searches and dashboards that a team can share, which is the part that made the ELK stack spread.",
  "aside": "The trade is that a UI hides its cost. A dashboard with twelve panels is twelve queries every thirty seconds, and a data view over a wildcard is a query against every matching index. Kibana will happily let you build something that is expensive to run and impossible to read, and it will not tell you until the cluster is on fire.",
 },
 "concepts": [
  {"name": "Kibana is a view over Elasticsearch, nothing more",
   "body": "The Kibana process serves the web app and proxies queries to Elasticsearch using a service account or the logged in user's credentials. It holds no documents: if you delete the .kibana system index you lose your dashboards, not your logs, and if you delete the logs your dashboards survive and show nothing. Version compatibility is strict on the major version: a Kibana 8.x server will not talk to an Elasticsearch 7.x cluster, and the failure is a startup error rather than a broken chart. Every panel is a search or an aggregation, which is why the cluster's health is Kibana's health. The practical consequences are small and constant: data views are stored objects, so they are per Kibana instance or per space, not per cluster; an alert rule is a saved object that runs a query on a schedule from the Kibana process; and anything you can do in the UI you can do with a query against the cluster, which is how you debug it.",
   "code": r"""# Kibana's own health, and the cluster it is pointed at
curl -s localhost:5601/api/status | jq '{status: .status.overall.level, es: .status.overall.summary}'
# {"status":"available","es":"All services are available"}

# the settings that decide which cluster this Kibana talks to
grep -E "^(server\.|elasticsearch\.)" /etc/kibana/kibana.yml
# server.port: 5601
# server.host: "0.0.0.0"
# elasticsearch.hosts: ["https://es-01:9200"]

# saved objects live in the cluster, not in Kibana
curl -s "localhost:9200/_cat/indices/.kibana*?v"
# health status index            docs.count store.size
# green  open   .kibana_8.15.0_001     412      1.2mb

# and the query a panel actually sends, from the cluster's side
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [{"range": {"@timestamp": {"gte": "now-15m"}}}]}},
  "aggs": {"per_minute": {"date_histogram": {"field": "@timestamp", "fixed_interval": "1m"}}}
}' | jq '.took, .hits.total.value'""",
   "lang": "bash"},
  {"name": "Data views, and the mapping you cannot change later",
   "body": "A data view is a saved pattern that points at one or more indices, plus the field that holds the time. It is what the UI uses to know which fields exist and which one is time. The fields come from the index mapping, and the mapping is decided when the first document of an index is written: Elasticsearch guesses types from that first document, and changing a field from text to keyword afterwards is a reindex, not an edit. The distinction that matters daily is text versus keyword. A text field is analysed into tokens for full text search, so it cannot be aggregated or sorted, and filtering on it matches tokens rather than the whole value. A keyword field is the whole value, so terms aggregations, sorting and exact filters work. That is why the same field shows up twice in the field list, name and name.keyword, and why a dashboard grouped by a text field returns nothing useful. Runtime fields let you add a computed field without a reindex, which is the right tool for a one-off investigation and the wrong one for a field every dashboard needs.",
   "code": r"""# what the mapping actually says
curl -s "localhost:9200/logs-app-2026.12.28/_mapping" | jq '.properties | {service: .service, status: .status}'
# "service": {"properties": {"name": {"type":"text","fields":{"keyword":{"type":"keyword"}}}}},

# the two ways to filter, and which one is exact
# GET logs-app-*/_search  { "query": { "term": { "service.name": "checkout" } } }      <- analysed, unreliable
# GET logs-app-*/_search  { "query": { "term": { "service.name.keyword": "checkout" } } }  <- exact

# the aggregation that fails on a text field
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0, "aggs": {"by_service": {"terms": {"field": "service.name", "size": 10}}}
}' | jq '.error.type // "ok"'
# "illegal_argument_exception": Fielddata is disabled on text fields by default

# a runtime field for one investigation, no reindex
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "runtime_mappings": {"latency_ms": {"type": "double",
    "script": {"source": "emit(doc[\"duration_ns\"].value / 1000000.0)"}}},
  "size": 0, "aggs": {"p99": {"percentiles": {"field": "latency_ms", "percents": [99]}}}
}'

# and the fix when the mapping is genuinely wrong: reindex into a new index
curl -s -X POST "localhost:9200/_reindex" -H 'Content-Type: application/json' -d '{
  "source": {"index": "logs-app-2026.12.27"},
  "dest": {"index": "logs-app-2026.12.27-v2"}
}' | jq '.created, .failures | length'""",
   "lang": "bash"},
  {"name": "Discover and KQL: finding the one event that matters",
   "body": "Discover is a search box, a time range, a field list and a table. It is the screen you will spend most of your time in, and the skill is writing a query that narrows fast instead of scrolling. Kibana Query Language is a small language: field: value, quoted phrases for exact text, and, or, not, parentheses for grouping, wildcards with an asterisk, and comparison operators for numbers and dates. It searches the fields your data view knows about, so a query on a field that does not exist returns nothing and looks like an outage. Two habits make Discover usable. Add a time range first, because the default is last fifteen minutes and a query for yesterday returns nothing without anyone noticing. Then use the field list to build the query rather than typing field names, because a typo in a field name fails silently while a typo in a value usually does not. When you find the events, save the search: a saved search with the right columns is the artifact you hand to the next person on call.",
   "code": r"""# KQL, the shapes worth memorising
service.name: "checkout" and log.level: "error"
status >= 500 and not user.id: "anonymous"
message: *timeout*                      # wildcard inside a value
service.name: ("checkout" or "payments") and kubernetes.namespace: "prod"
@timestamp >= "2026-12-28T09:00:00.000Z" and @timestamp < "2026-12-28T10:00:00.000Z"

# the same thing as a query the cluster will accept, which is what the UI sends
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 20,
  "query": {"bool": {"filter": [
    {"range": {"@timestamp": {"gte": "now-15m"}}},
    {"term": {"service.name.keyword": "checkout"}},
    {"terms": {"log.level.keyword": ["error", "fatal"]}}
  ]}},
  "sort": [{"@timestamp": "desc"}],
  "_source": ["@timestamp", "message", "trace.id"]
}' | jq '.took, (.hits.hits[] | {t: ._source["@timestamp"], m: ._source.message})' | head -12

# a field that does not exist is not an error, it is zero results
curl -s "localhost:9200/logs-app-*/_search" -d '{"query":{"term":{"service.nam.keyword":"checkout"}}}' | jq '.hits.total.value'
# 0            <- the typo, and no warning""",
   "lang": "bash"},
  {"name": "Dashboards: from a chart to a screen someone reads",
   "body": "A visualization is a query plus a chart type. In Lens you pick a time field, a metric and a breakdown, and Kibana writes the aggregation for you: a date histogram for the x axis, a terms aggregation for the split, an average or a percentile for the value. The two things that decide whether a dashboard is useful are the aggregation interval and the number of panels. An interval that is too fine draws 2,000 points and costs a query per panel for detail nobody can see; an interval that is too coarse hides a five minute spike. Panels multiply: twelve panels on a thirty second refresh is 1,440 queries an hour against the same indices, and on a dashboard left open on a wall it never stops. The dashboards that survive an incident are the ones with a shared time range, a filter bar the team actually uses, and four panels that answer the four questions the on-call engineer has. Saved objects can be exported to a file, which is how a dashboard moves between clusters.",
   "code": r"""# what a Lens panel is, underneath: one date histogram and one terms agg
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [{"range": {"@timestamp": {"gte": "now-6h"}}}]}},
  "aggs": {
    "per_5m": {"date_histogram": {"field": "@timestamp", "fixed_interval": "5m"},
      "aggs": {"errors": {"filter": {"term": {"log.level.keyword": "error"}},
        "aggs": {"by_service": {"terms": {"field": "service.name.keyword", "size": 5}}}}}}
  }
}' | jq '.took, .aggregations.per_5m.buckets[0]'

# how expensive a dashboard is: one line per saved search it runs
curl -s "localhost:9200/_tasks?actions=*search*&detailed=true" | jq '.tasks | length'
curl -s "localhost:9200/_nodes/stats/indices/search" | jq '.nodes[].indices.search.query_total'

# moving a dashboard between clusters is an export, not a screenshot
curl -s -X POST "localhost:5601/api/saved_objects/_export" -H 'kbn-xsrf: true' \
  -H 'Content-Type: application/json' \
  -d '{"type":["dashboard","lens","search"],"includeReferencesDeep":true}' > dashboards.ndjson""",
   "lang": "bash"},
  {"name": "Spaces, roles, and the fields people should not see",
   "body": "A space is a partition of saved objects: dashboards, data views and alert rules in one space are invisible from another, and a user sees the spaces their role grants. That is how you give the payments team their own dashboards in the same cluster without them editing yours. Underneath, access is decided by Elasticsearch security roles, not by Kibana: a role grants cluster privileges, index privileges, and Kibana privileges per space, and the data view a user can create is limited by the indices their role can read. Field level security and document level security are where the interesting requirements land: a support role that can read logs but not the field holding a customer email, or a role that sees only its own tenant's documents. Those are index level features applied at query time, so they work in Kibana because Kibana queries as the user. The mistake that hurts is giving everyone a superuser role because roles are fiddly, which makes the spaces cosmetic.",
   "code": r"""# a role that reads logs in one space, and cannot see the email field
curl -s -X PUT "localhost:9200/_security/role/logs_reader" -H 'Content-Type: application/json' -d '{
  "cluster": ["monitor"],
  "indices": [{
    "names": ["logs-app-*"],
    "privileges": ["read", "view_index_metadata"],
    "field_security": {"grant": ["*"], "except": ["customer.email", "customer.phone"]}
  }],
  "applications": [{"application": "kibana-.kibana", "privileges": ["read"],
                    "resources": ["space:observability"]}]
}'

# document level security: a tenant sees only its own documents
curl -s -X PUT "localhost:9200/_security/role/tenant_a" -H 'Content-Type: application/json' -d '{
  "indices": [{"names": ["logs-app-*"], "privileges": ["read"],
               "query": "{\"term\": {\"tenant.keyword\": \"a\"}}"}]}'

# what the logged in user can actually do, from Kibana's own API
curl -s -u "$USER:$PASS" "localhost:5601/api/security/role" | jq '.data | length'
curl -s -u "$USER:$PASS" "localhost:9200/_security/_authenticate" | jq '{user: .username, roles: .roles}'

# the field is gone from the response, not hidden in the UI
curl -s -u tenant_a_user:pw "localhost:9200/logs-app-*/_search" -d '{"size":1}' | jq '.hits.hits[0]._source.customer'""",
   "lang": "bash"},
  {"name": "Alert rules: the one that pages someone",
   "body": "A Kibana alert rule is a saved object with a query, a schedule, a condition and one or more actions through a connector. The schedule is how often it checks, the condition is a threshold over the result, and the connector is Slack, email, PagerDuty, a webhook or a case. The failure mode is almost always the same: the rule is written as a per document condition, so one bad minute with 4,000 error logs fires 4,000 alerts, or the rule checks every minute with no throttle and pages the same person every minute until they mute it. Write rules on an aggregate: the count of errors in the last five minutes, compared with the same window a week ago, grouped by service. Then set the check interval to something a human can act on, and use the rule's own throttling so one ongoing problem is one notification, not a hundred. Kibana shows each rule's last run, its status and the number of alerts it produced, which is the audit trail when someone asks why nobody was paged.",
   "code": r"""# the query an alert rule should be built on: a count, not a document
curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [
    {"range": {"@timestamp": {"gte": "now-5m"}}},
    {"term": {"log.level.keyword": "error"}}
  ]}},
  "aggs": {"by_service": {"terms": {"field": "service.name.keyword", "size": 10}}}
}' | jq '.aggregations.by_service.buckets[] | {service: .key, errors: .doc_count}'
# {"service":"checkout","errors":412}
# {"service":"payments","errors":3}

# the rule, as the API sees it: schedule, threshold, throttle
curl -s -u "$USER:$PASS" "localhost:5601/api/alerting/rules/_find?per_page=20" \
  | jq '.data[] | {name, schedule: .schedule.interval, throttle: .throttle, enabled}'
# {"name":"checkout error rate","schedule":"1m","throttle":"10m","enabled":true}

# what actually fired, and when, which is the audit trail
curl -s -u "$USER:$PASS" "localhost:5601/api/alerting/alerts/_find?per_page=5" \
  | jq '.data[] | {rule: .kibana_alert.metadata.name, time: .kibana_alert.start, status: .status}'

# and the connector, because an alert with no working action is a dashboard
curl -s -u "$USER:$PASS" "localhost:5601/api/actions/connectors" | jq '.data[] | {name, type: .connector_type_id}'""",
   "lang": "bash"},
  {"name": "Kibana behind a proxy: base path, TLS, and single sign on",
   "body": "In production Kibana almost never faces the internet directly. It sits behind a load balancer or a reverse proxy that terminates TLS, and Kibana needs to know that: server.basePath tells it the URL prefix, and server.rewriteBasePath tells it whether the proxy strips that prefix or Kibana should. Get that pair wrong and the app loads with a blank page and 404s on every asset, which looks like a broken deployment and is a two line config error. Authentication is usually delegated: a SAML or OIDC realm in Elasticsearch, with Kibana set to use the same realm, so the user signs in once at the identity provider and Kibana queries as that user. That last part matters, because if Kibana instead queries as a single service account, every role and field level rule you configured is bypassed and everyone sees everything. Anonymous access exists for public dashboards and should be a deliberate decision with a role that can only read, not a default left on.",
   "code": r"""# kibana.yml, the three lines that decide whether the proxy works
server.host: "0.0.0.0"
server.basePath: "/kibana"
server.rewriteBasePath: true
server.publicBaseUrl: "https://observability.example.com/kibana"

# TLS terminated at the proxy, and Kibana still needs to trust the cluster's CA
elasticsearch.hosts: ["https://es-01:9200"]
elasticsearch.ssl.certificateAuthorities: ["/etc/kibana/ca.pem"]

# single sign on: the realm lives in Elasticsearch, Kibana follows it
curl -s -X PUT "localhost:9200/_security/role_mapping/saml_observability" -H 'Content-Type: application/json' -d '{
  "roles": ["logs_reader"], "enabled": true,
  "rules": {"field": {"realm.name": "saml1"}}
}'

# and the check that proves Kibana is not using one shared account
curl -s -u "$USER:$PASS" "localhost:9200/_security/_authenticate" | jq '.authentication_type, .username'
# "realm"  "asha@example.com"        <- good
# "api_key" "kibana_system"          <- every user is the same user

# anonymous access, if you must, scoped to one space and read only
xpack.security.authc.providers:
  anonymous.anonymous1:
    order: 0
    credentials: {username: "public_viewer", password: "${PUBLIC_VIEWER_PW}"}""",
   "lang": "bash"},
  {"name": "When Kibana is slow, the cluster is the problem",
   "body": "Kibana's latency is the cluster's latency plus a little. Before touching Kibana's memory, look at what the cluster is being asked to do. The usual causes, in order of frequency: a query across too many indices because there is no lifecycle policy, a query across too many shards because the index was created with five shards per day for a dataset of a few hundred megabytes, a time range wide enough that the date histogram has thousands of buckets, and a field that is not indexed as a keyword so every aggregation is a scan. The commands that answer it are the same ones you would use for any Elasticsearch problem: cluster health, cat indices sorted by size and doc count, cat shards, and the tasks API to see the long running search. Kibana adds one useful trick, the inspect panel on any visualization, which gives you the request and the response time so you know which panel to fix. Fixing the index layout fixes the dashboard, and adding memory to Kibana fixes nothing.",
   "code": r"""# is the cluster healthy, or just answering
curl -s "localhost:9200/_cluster/health?pretty" | jq '{status, number_of_nodes, active_shards, unassigned_shards}'
# {"status":"yellow","number_of_nodes":3,"active_shards":1284,"unassigned_shards":12}

# the indices a wildcard is really touching, and how big they are
curl -s "localhost:9200/_cat/indices/logs-app-*?v&s=index&h=index,docs.count,store.size,pri"
# logs-app-2026.09.01   412033   1.8gb   5
# logs-app-2026.12.28   391002   1.7gb   5      <- 90 indices like this, 450 primary shards

# the search that is taking 38 seconds, by task
curl -s "localhost:9200/_tasks?actions=*search*&detailed=true" \
  | jq '.tasks[] | {id, running_time: .running_time_in_nanos/1e9, desc: .description[0:120]}'

# the number that explains a slow dashboard: shards per query
curl -s "localhost:9200/logs-app-*/_search?ignore_unavailable=true" -d '{"size":0}' \
  | jq '{took, shards: ._shards.total, skipped: ._shards.skipped}'
# {"took":38211,"shards":450,"skipped":0}

# the fix is a lifecycle policy and one shard per index, not more Kibana memory
curl -s -X PUT "localhost:9200/_ilm/policy/logs-app" -H 'Content-Type: application/json' -d '{
  "policy": {"phases": {
    "hot":    {"actions": {"rollover": {"max_primary_shard_size": "30gb", "max_age": "1d"}}},
    "warm":   {"min_age": "2d",  "actions": {"forcemerge": {"max_num_segments": 1}}},
    "delete": {"min_age": "30d", "actions": {"delete": {}}}
  }}}'""",
   "lang": "bash"},
  {
           'name': "Field-level security",
           'body': r"""Field-level security is a property of the Elasticsearch role, not of Kibana: the role names the indices it applies to and lists the fields to grant or to except, and the cluster removes the excluded fields from what the user can read. Document-level security is the same idea one level down, expressed as a query attached to the role, so a role can see only the documents that match it. Both are applied when the query runs as the user, which is why they work in Kibana at all and why a Kibana that queries as a service account bypasses every one of them.

A worked case is a support role that needs the logs but must not see the customer's email address. The role grants read on logs-app-*, excludes customer.email and customer.phone, and attaches a query that limits documents to one tenant. The support dashboard then works, the columns are missing, and an aggregation on an excluded field fails rather than returning a count. That failure is the feature: it is the difference between hiding a column and actually withholding the value.

The mistake this prevents: hiding fields in the Kibana UI and calling it security. A dashboard that does not display a column still lets Discover, a saved search or the query bar read the value, because the restriction lives in the browser and not in the cluster. The role definition is the only place the restriction is real.""",
           'code': r"""PUT _security/role/support_agent
{
  "indices": [
    {
      "names": ["logs-app-*"],
      "privileges": ["read", "view_index_metadata"],
      "field_security": { "grant": ["*"], "except": ["customer.email", "customer.phone"] },
      "query": "{\"term\": {\"tenant.keyword\": \"t_9\"}}"
    }
  ],
  "kibana": [{ "base": ["all"], "spaces": ["support"] }]
}

# what the user sees: the fields are gone from the document, not hidden in the UI
GET logs-app-*/_search { "query": { "match_all": {} }, "size": 1 }
# _source: { "tenant": "t_9", "message": "upstream connect error or disconnect/reset before headers", "customer": { "id": "c-88" } }

# an aggregation on an excluded field fails instead of counting it
GET logs-app-*/_search { "aggs": { "by_email": { "terms": { "field": "customer.email" } } } }
# 400: Field [customer.email] is not available for aggregation""",
           'lang': "json",
  },
  {
           'name': "Cases",
           'body': r"""A case is a saved object that turns an alert into a piece of work with an owner: a title, a description, tags, a severity, comments, attachments and a status that moves through open, in progress and closed. It lives in a space, so the team that triages an alert can be the only team that sees the case. Alerts attach to a case from the alert detail screen or from the rule's action, and an attachment carries the alert's query and time range, which is the context a responder would otherwise have to reconstruct.

The useful configuration is small and worth doing on day one: a case template that pre-fills the fields your team actually fills in, custom fields for service and environment so cases can be filtered, and a connector that pushes a case to the external incident tool if one exists, rather than asking people to copy the description. A worked case: a rule for checkout 5xx above two percent opens a case automatically, with the alert attached and the service field set, an on-call engineer claims it, and the resolution comment links the deploy that fixed it.

The mistake this prevents: triage that lives in a chat thread. The alert fires, someone pastes a screenshot, the thread scrolls away, and the next occurrence starts from zero because nobody can find the earlier one. A case is searchable, has a status and keeps the alert's exact query, which is what makes the second occurrence cheaper than the first.""",
           'code': r"""# open a case from the API (the same object the alert action creates)
POST /api/cases
kbn-xsrf: true
{
  "title": "Checkout 5xx above 2%",
  "description": "checkout-5xx fired at 14:02 IST; 5xx at 3.4% for 10 minutes across two pods.",
  "tags": ["checkout", "sev2"],
  "owner": "observability",
  "settings": { "syncAlerts": true },
  "customFields": [{ "key": "service", "value": "checkout" },
                   { "key": "environment", "value": "prod" }]
}

# then: assign, comment, attach the alert, close with the fix
POST /api/cases/{case_id}/comments
{ "comment": "Root cause: connection pool exhausted after the 14:00 deploy. Rolled back.", "owner": "observability" }""",
           'lang': "json",
  },
  {
           'name': "Logs UI and streams",
           'body': r"""The Logs app in Observability is a different view of the same data as Discover, built for reading a stream rather than running a search. It shows a live tail of the newest documents, a rate chart above it, and a categories panel that groups messages by pattern so ten thousand identical errors collapse into one line with a count. The documents come from data streams whose names follow the logs-* convention, and the stream is the tail of whichever data streams your source configuration selected, which is the first thing to check when the screen is empty while the index clearly has documents.

A worked case: a checkout service writes ECS-shaped logs with service.name, log.level and a message. Filter to service.name: "checkout" and log.level: "error", and the rate chart shows the spike, the categories panel shows that 96 percent of the volume is one connection-pool message, and the tail gives you the exact stack trace without leaving the page. That sequence, filter, rate, category, tail, is the whole skill, and it is much faster than scrolling Discover when the volume is high.

The mistake this prevents: treating the stream as the only view. The stream is a tail with a short time range; the durable question ("what did this look like last Tuesday at 02:00") is still a Discover query against the same data streams, and the two views should be used together rather than one instead of the other.""",
           'code': r"""# Observability -> Logs -> Stream
# data streams the view is reading (Settings -> Indices / source configuration)
.ds-logs-app-prod-2026.12.28-000012
.ds-logs-checkout-prod-2026.12.28-000031

# the filter that turns a noisy stream into one service
service.name: "checkout" and log.level: "error"

# then read the panels in this order
1. rate chart     -> is this a spike or a plateau, and when did it start
2. categories     -> which single message is most of the volume
3. the tail       -> the stack trace and the request id for one occurrence

# and for the durable question, the same data streams in Discover
service.name: "checkout" and log.level: "error"
  and @timestamp >= '2026-12-22T02:00:00' and @timestamp <= '2026-12-22T03:00:00'""",
           'lang': "text",
  },
  {
           'name': "Anomaly detection UI",
           'body': r"""Anomaly detection in Kibana is a machine-learning job: it learns a baseline for a metric over time and scores each bucket by how far it departs from what the model expected. You create a job from the Machine Learning app by pointing it at an index or a saved search, choosing a detector such as count or a mean of a numeric field, a bucket span, and optionally a field to split by, so one job covers a metric per service rather than one job per service. The job needs history to learn from, so the first hours produce weak results and a job created during an incident is not an alerting tool for that incident.

Results appear as a swimlane in the Anomaly Explorer, one row per split value, and as a single metric chart with the model's bounds drawn over it. A worked case: a job on checkout 5xx count with a five minute bucket, split by service.name, which learns that a Saturday morning is quiet and flags a 3.4 percent error rate at 14:02 as anomalous even though the absolute number is below a static threshold. Alerting then uses a rule of the anomaly detection type with a severity threshold, rather than a fixed count.

Two constraints decide whether this is worth it. Machine learning is not part of the free tier, so the feature is a licensing decision; and every job consumes resources continuously, so a job nobody looks at is a cost with no reader. The mistake this prevents: replacing thresholds with anomalies everywhere. A static threshold is better for a number that must never cross a line, and anomaly detection is better for a number whose normal changes with the hour and the weekday.""",
           'code': r"""# what the wizard asks for, and what it leaves behind
job:        checkout-5xx-rate            bucket span: 5m
detector:   count, split by service.name  (or high_mean of latency_ms)
datafeed:   index logs-app-*, every 1m, query service.name: "checkout"
results:    swimlane in Anomaly Explorer, severity 0-100 per bucket
alert:      rule type "Anomaly detection", severity threshold, action = connector

# what the swimlane shows after a week of learning
14:00   severity 82   count 41   expected 8-14    <- 3.4% error rate, below the static 5% threshold
15:30   severity 6    count 11   expected 8-14

# a threshold and a model answer different questions:
#   static rule  -> "error rate above 5%"      (must never cross a line)
#   anomaly job  -> "unusual for this hour"    (normal moves with the weekday)""",
           'lang': "text",
  },
 ],
}

PAGE["worked"] = [
 {"title": "Discover shows nothing for an index that has data",
  "problem": "An engineer is told to look at the checkout logs. They open Discover, pick the logs data view, type service.name: checkout, and get zero results. curl against the cluster returns thousands of documents for the same time range.",
  "steps": [
   {"text": "Check the time range first, because the default is fifteen minutes and a typo in the date picker looks identical to an empty index.",
    "code": r"""# the query the UI would send for "last 15 minutes"
curl -s "localhost:9200/logs-app-*/_search" -d '{"size":0,
  "query":{"range":{"@timestamp":{"gte":"now-15m"}}}}' | jq '.hits.total.value'
# 0
curl -s "localhost:9200/logs-app-*/_search" -d '{"size":0,
  "query":{"range":{"@timestamp":{"gte":"now-2d"}}}}' | jq '.hits.total.value'
# 1842032        <- the data is there, the window was wrong""",
    "lang": "bash"},
   {"text": "Check the time field the data view is using, because a data view pointed at the wrong field returns nothing for every query.",
    "code": r"""curl -s -u "$USER:$PASS" "localhost:5601/api/data_views" \
  | jq '.data_view[] | {title, timeFieldName}'
# {"title":"logs-app-*","timeFieldName":"timestamp"}     <- the field is @timestamp
curl -s "localhost:9200/logs-app-*/_mapping" | jq '.properties.timestamp // "no such field"'
# no such field""",
    "lang": "bash"},
   {"text": "Fix the data view to the real field, and confirm the field list matches the mapping rather than a stale cache.",
    "code": r"""curl -s -X POST -u "$USER:$PASS" "localhost:5601/api/data_views/data_view/logs" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"data_view":{"title":"logs-app-*","timeFieldName":"@timestamp"}}' | jq '.data_view.timeFieldName'
# "@timestamp"

curl -s -u "$USER:$PASS" "localhost:5601/api/data_views/data_view/logs/fields" \
  | jq '[.fields[] | select(.name=="@timestamp" or .name=="service.name") | {name, type, aggregatable}]'
# [{"name":"@timestamp","type":"date","aggregatable":true},
#  {"name":"service.name","type":"string","aggregatable":false}]""",
    "lang": "bash"},
   {"text": "Write the query against the field that can be filtered exactly, which is the .keyword subfield.",
    "code": r"""curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 3,
  "query": {"bool": {"filter": [
    {"range": {"@timestamp": {"gte": "now-2h"}}},
    {"term": {"service.name.keyword": "checkout"}}
  ]}},
  "sort": [{"@timestamp": "desc"}]
}' | jq '.hits.total.value, (.hits.hits[]._source.message)' | head -4
# 1184""",
    "lang": "bash"},
   {"text": "Save the search with the columns that matter, so the next person starts from a working view instead of repeating this.",
    "code": r"""curl -s -X POST -u "$USER:$PASS" "localhost:5601/api/saved_objects/search/checkout-errors" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' -d '{
  "attributes": {"title":"checkout errors (2h)","columns":["@timestamp","log.level","message","trace.id"],
    "sort":[["@timestamp","desc"]],
    "kibanaSavedObjectMeta":{"searchSourceJSON":"{\"query\":{\"query\":\"service.name: \\\"checkout\\\"\",\"language\":\"kuery\"}}"}}
}' | jq '.id'""",
    "lang": "bash"}],
  "final": "A data view pointed at a field that does not exist, fixed at the data view rather than in the query, and a saved search that encodes the working answer."},
 {"title": "The dashboard that takes 38 seconds to paint",
  "problem": "An incident dashboard is unusable during the incident it exists for. Twelve panels, a six hour default range, and 38 seconds before anything renders. Someone proposes doubling Kibana's memory, and someone else proposes rebuilding the dashboard in another tool.",
  "steps": [
   {"text": "Measure the query, not the paint. The inspect panel gives the request, and the cluster gives the time.",
    "code": r"""curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [{"range": {"@timestamp": {"gte": "now-6h"}}}]}},
  "aggs": {"per_min": {"date_histogram": {"field": "@timestamp", "fixed_interval": "1m"}}}
}' | jq '{took, shards: ._shards.total, buckets: (.aggregations.per_min.buckets | length)}'
# {"took":3620,"shards":450,"buckets":360}      <- one panel, 3.6 seconds""",
    "lang": "bash"},
   {"text": "Multiply by the panels, which is why the number is 38 and not 3.6.",
    "code": r"""# 12 panels x 3.6s, serialised in the browser: 43s of cluster time for one screen
curl -s "localhost:9200/_nodes/stats/indices/search" | jq '.nodes[].indices.search.query_time_in_millis'""",
    "lang": "bash"},
   {"text": "Fix the index layout, which is the actual cause: 90 daily indices, five shards each, for data that would fit in three indices.",
    "code": r"""curl -s "localhost:9200/_cat/indices/logs-app-*?h=index,docs.count,store.size,pri&s=index" | head -3
# logs-app-2026.09.30   381204   1.6gb   5
curl -s "localhost:9200/_cat/indices/logs-app-*?h=pri" | awk '{s+=$1} END {print s" primary shards"}'
# 450 primary shards""",
    "lang": "bash"},
   {"text": "Roll over into larger indices with one primary shard, and merge the old ones, which is a lifecycle policy rather than a dashboard change.",
    "code": r"""curl -s -X PUT "localhost:9200/_ilm/policy/logs-app" -H 'Content-Type: application/json' -d '{
  "policy": {"phases": {
    "hot":    {"actions": {"rollover": {"max_primary_shard_size": "30gb", "max_age": "1d"}}},
    "warm":   {"min_age": "2d", "actions": {"forcemerge": {"max_num_segments": 1}}},
    "delete": {"min_age": "30d", "actions": {"delete": {}}}
  }}}'
# new writes go to logs-app-000042 with 1 shard; the old indices age out""",
    "lang": "bash"},
   {"text": "Fix the dashboard: a shared range of one hour, a filter bar for service, and four panels instead of twelve.",
    "code": r"""# after: 4 panels x 1 hour x ~5 shards
curl -s "localhost:9200/logs-app-*/_search" -d '{"size":0,
  "query":{"range":{"@timestamp":{"gte":"now-1h"}}}}' | jq '{took, shards: ._shards.total}'
# {"took":118,"shards":5}""",
    "lang": "bash"},
   {"text": "Verify on the screen that matters, during a real load, and keep the number as the budget for the next panel someone adds.",
    "code": r"""# before: 38.2s to first paint, 43s of cluster search time
# after:  1.4s to first paint, 0.6s of cluster search time
# budget written on the dashboard: no panel above 300ms at a one hour range""",
    "lang": "bash"}],
  "final": "A dashboard problem traced to 450 shards and a six hour range, fixed with a lifecycle policy and fewer panels, with the before and after measured in cluster time."},
]

PAGE["worked"].extend([
 {"title": "The alert that fired two hundred times in an hour",
  "problem": "A rule watches for errors in the checkout service and pages the on-call engineer. During a bad hour it fired 214 times, the engineer muted the channel, and the next real problem went unseen. The rule itself looks reasonable: level is error, service is checkout.",
  "steps": [
   {"text": "Read what the rule actually evaluates, because a per document rule evaluates every document that matches.",
    "code": r"""curl -s -u "$USER:$PASS" "localhost:5601/api/alerting/rule/$RULE_ID" \
  | jq '{name, interval: .schedule.interval, params: .params.searchConfiguration, throttle: .throttle}'
# {"name":"checkout errors","interval":"1m","throttle":null,
#  "params":{"query":{"query":"log.level: error and service.name: checkout","language":"kuery"}}}""",
    "lang": "bash"},
   {"text": "Confirm the volume that produced 214 alerts: a rule that fires per document fires once per document.",
    "code": r"""curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [
    {"range": {"@timestamp": {"gte": "now-1h"}}},
    {"term": {"log.level.keyword": "error"}},
    {"term": {"service.name.keyword": "checkout"}}
  ]}}}' | jq '.hits.total.value'
# 8214      <- and 214 notifications, because the rule groups some and repeats the rest""",
    "lang": "bash"},
   {"text": "Rewrite the condition as an aggregate over a window, which is the only shape that survives a real incident.",
    "code": r"""curl -s "localhost:9200/logs-app-*/_search" -H 'Content-Type: application/json' -d '{
  "size": 0,
  "query": {"bool": {"filter": [
    {"range": {"@timestamp": {"gte": "now-5m"}}},
    {"term": {"log.level.keyword": "error"}}
  ]}},
  "aggs": {"by_service": {"terms": {"field": "service.name.keyword", "size": 20}}}
}' | jq '.aggregations.by_service.buckets[] | select(.doc_count > 50) | {svc: .key, n: .doc_count}'
# {"svc":"checkout","n":912}
# one alert per service over threshold, not one per log line""",
    "lang": "bash"},
   {"text": "Set the schedule and the throttle to numbers a human can act on, and write down what each one means.",
    "code": r"""# check every 2 minutes: faster than anyone can act is noise
# throttle 30 minutes: one ongoing problem is one page, not thirty
curl -s -X PUT -u "$USER:$PASS" "localhost:5601/api/alerting/rule/$RULE_ID" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' -d '{
  "name":"checkout error rate > 50 in 5m",
  "schedule":{"interval":"2m"},
  "throttle":"30m",
  "params":{"aggType":"count","threshold":[50],"timeWindowSize":5,"timeWindowUnit":"m",
            "groupBy":"top","termField":"service.name.keyword","termSize":20,
            "searchConfiguration":{"query":{"query":"log.level: error","language":"kuery"}}}
}' | jq '.name, .throttle'""",
    "lang": "bash"},
   {"text": "Verify with the numbers that were failing: alerts per hour during the same incident shape, and a page that arrives once.",
    "code": r"""curl -s -u "$USER:$PASS" "localhost:5601/api/alerting/alerts/_find?per_page=100" \
  | jq '[.data[] | select(.kibana_alert.metadata.name | startswith("checkout"))] | length'
# before: 214 in one hour      after: 2, one at the start and one on recovery""",
    "lang": "bash"}],
  "final": "A per document rule rewritten as an aggregate with a window, a schedule and a throttle chosen for a human, and the alert count measured before and after."},
 {"title": "The field half the team should not see",
  "problem": "Support needs the checkout logs. The logs contain a customer email and a phone number in the message and in structured fields. The requirement is simple to say: support can read the logs, but not those two fields, and only for their own space's dashboards.",
  "steps": [
   {"text": "Find where the sensitive data actually lives, because a field level rule on the wrong field protects nothing.",
    "code": r"""curl -s "localhost:9200/logs-app-*/_mapping" | jq '.properties.customer'
# {"properties":{"email":{"type":"keyword"},"phone":{"type":"keyword"},"id":{"type":"keyword"}}}
# and the same values also appear inside message, which no field rule can redact""",
    "lang": "bash"},
   {"text": "Create a role with index level field security, scoped to the indices support needs.",
    "code": r"""curl -s -X PUT "localhost:9200/_security/role/support_logs" -H 'Content-Type: application/json' -d '{
  "cluster": ["monitor"],
  "indices": [{
    "names": ["logs-app-*"],
    "privileges": ["read", "view_index_metadata"],
    "field_security": {"grant": ["*"], "except": ["customer.email", "customer.phone"]}
  }],
  "applications": [{"application":"kibana-.kibana","privileges":["read"],
                    "resources":["space:support"]}]
}' | jq '.role.created'""",
    "lang": "bash"},
   {"text": "Prove the field is gone at the source, not hidden by the UI, by querying as a user with that role.",
    "code": r"""curl -s -u support_user:pw "localhost:9200/logs-app-*/_search" -d '{"size":1}' \
  | jq '.hits.hits[0]._source.customer'
# {"id":"c-8891"}                 <- email and phone absent from the response""",
    "lang": "bash"},
   {"text": "Deal with the copy inside the message field, which field security cannot touch: either drop it at ingest or do not give support that field.",
    "code": r"""# at ingest: a pipeline that rewrites the message before it is indexed
curl -s -X PUT "localhost:9200/_ingest/pipeline/redact" -H 'Content-Type: application/json' -d '{
  "processors": [{"gsub": {"field": "message",
    "pattern": "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+", "replacement": "<email>"}}]
}'
# or, simpler and safer: field_security except ["message"] and give support structured fields only""",
    "lang": "bash"},
   {"text": "Put the space in place so support's dashboards and data views are separate from the platform team's.",
    "code": r"""curl -s -X POST -u "$USER:$PASS" "localhost:5601/api/spaces/space" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"id":"support","name":"Support","disabledFeatures":["ml","dev_tools"]}' | jq '.id'
# support users see only this space; the platform space is invisible to them""",
    "lang": "bash"},
   {"text": "Verify the negative case, because a permission test that only checks what works is not a test.",
    "code": r"""curl -s -o /dev/null -w '%{http_code}\n' -u support_user:pw \
  "localhost:5601/s/platform/app/discover"
# 403            <- the other space is closed, not just hidden from the menu""",
    "lang": "bash"}],
  "final": "A role that removes two fields at the index level, a redaction for the copy inside the message, and a space that keeps support out of everyone else's dashboards, each checked from the user's side."},
])

PAGE["mistakes"] = [
 {"title": "Treating Kibana as the source of truth",
  "wrong": r"""# dashboards built against an index nobody owns
# saved searches as the only record of how a system is queried
# and no idea which indices the data views point at""",
  "right": r"""# the cluster is the source of truth, Kibana is a client
curl -s "localhost:9200/_cat/indices?v&s=index" | head
curl -s "localhost:9200/_data_stream" | jq '.data_streams[] | {name, indices: (.indices|length)}'
# and dashboards exported to ndjson in git, so they survive a lost .kibana index""",
  "why": "Kibana stores its objects in an Elasticsearch index, and that index can be deleted, restored to an older snapshot, or lost with a cluster. When that happens the logs are fine and the dashboards are gone, which is the opposite of what people expect. You find it the day someone rebuilds a cluster and asks where the dashboards went. Treat saved objects as code: export them, keep the export in git, and know the index patterns each one depends on."},
 {"title": "One shard per day, forever",
  "wrong": r"""# a new index every day, five shards each, no lifecycle policy
logs-app-2026.12.01 ... logs-app-2026.12.28
# 28 days x 5 shards = 140 shards for a chart that reads all of them""",
  "right": r"""curl -s -X PUT "localhost:9200/_ilm/policy/logs-app" -H 'Content-Type: application/json' -d '{
  "policy": {"phases": {
    "hot": {"actions": {"rollover": {"max_primary_shard_size": "30gb", "max_age": "1d"}}},
    "delete": {"min_age": "30d", "actions": {"delete": {}}}
  }}}'
# one shard per index, rolled on size, deleted on age""",
  "why": "Every query touches every matching shard, so shard count is the cost of a dashboard. Daily indices with default shard counts multiply that cost by the retention period, and the cluster keeps the overhead even when the data is small. You find it as dashboards that get slower every month with no change to the data volume. Use a data stream or a rollover alias with one shard, roll on size, and delete on age with a lifecycle policy."},
 {"title": "Aggregating on a text field",
  "wrong": r"""# group by the analysed field
{ "aggs": { "by_service": { "terms": { "field": "service.name" } } } }
# illegal_argument_exception: Fielddata is disabled on text fields by default""",
  "right": r"""{ "aggs": { "by_service": { "terms": { "field": "service.name.keyword" } } } }
# or fix the template so the field is a keyword from the start""",
  "why": "A text field is tokenised for search, so its terms are words, not values, and aggregating on it is either an error or a chart of split words. The .keyword subfield exists for exactly this, and a dashboard built on the wrong one either fails or shows nonsense that nobody questions. You find it as a terms panel with a hundred entries that are all fragments of the same value. Use .keyword for aggregations and exact filters, and set the index template so fields that will be grouped are keyword with a text subfield for search, not the other way round."},
 {"title": "Alerts on single documents with no throttle",
  "wrong": r"""# rule: level is error, no aggregation, no throttle, check every minute
# 8,000 matching documents in an hour -> 214 notifications""",
  "right": r"""# rule: count of errors in 5 minutes grouped by service, check every 2m, throttle 30m
# one page per service per incident, and a recovery notice""",
  "why": "An alert per document is an alert per log line during the one event it was built for, which is exactly when it must not be noisy. People mute the channel, and the next real problem is missed, so the rule has made the system less safe than no rule. You find it as a channel with 200 messages in an hour and a team that has stopped reading it. Aggregate over a window, group by the dimension you would act on, and throttle so an ongoing condition is one notification."},
 {"title": "Exposing Kibana with anonymous access and no TLS",
  "wrong": r"""server.host: "0.0.0.0"
# no TLS at the proxy, anonymous access on, and the default role is superuser""",
  "right": r"""# TLS at the proxy, SAML or OIDC in front, anonymous only for a public dashboard role
xpack.security.authc.providers:
  saml.saml1: {order: 0, realm: "saml1"}
  basic.basic1: {order: 1}
# and Kibana queries as the user, so roles actually apply""",
  "why": "Kibana on an open port with anonymous access is a read API over every log you have, including the ones with tokens and customer data in them, and scanners find exposed Kibana within hours. It also usually means Kibana queries as one service account, which silently disables every field and document level rule you configured. You find it in a security review, or from a bill for a cluster someone else is using. Put TLS in front, authenticate through the identity provider, keep anonymous access for a read-only public role only, and verify with the authenticate API that Kibana is acting as the user."},
]

PAGE["interview"] = [
 {"q": "What is Kibana, and what does it store?",
  "a": "Kibana is a web application served by its own Node process that queries Elasticsearch and renders the results. It stores no logs and indexes nothing. Its own objects, data views, saved searches, dashboards, alert rules and spaces, are stored in Elasticsearch in the .kibana system index. That is why a Kibana version has to match the cluster major version, why deleting the system index loses your dashboards but not your data, and why a slow cluster makes Kibana slow."},
 {"q": "What is a data view, and what is the time field for?",
  "a": "A data view is a saved pattern that names one or more indices, plus the field that holds the timestamp. The UI uses the pattern to know which indices to query and the mapping to know which fields exist, and the time field to apply the time range picker and build the histogram. A data view pointed at a field that does not exist returns no results for every query, which looks like an empty index and is a one field fix."},
 {"q": "Why can I filter on some fields but not aggregate on them?",
  "a": "Because of the mapping. A text field is analysed into tokens so full text search works, and it cannot be used for sorting or terms aggregations without fielddata, which is disabled by default. A keyword field holds the whole value and is what aggregations and exact filters need. That is why most string fields appear twice, as name and name.keyword. Change the index template so fields you group by are keyword, and use the subfield in the query."},
 {"q": "How would you find one specific error across a day of logs?",
  "a": "Set the time range first, then write a KQL query that filters on the structured fields before the message: service name, level, and a trace or request id if you have one, then a wildcard on the message. Use the field list rather than typing field names, because a misspelled field returns zero results with no error. Once the events are on screen, save the search with the columns that matter so the next person starts from a working view."},
 {"q": "How do spaces and roles differ?",
  "a": "A space is a partition of saved objects inside Kibana: dashboards, data views and rules in one space are not visible from another. A role is an Elasticsearch security concept that grants cluster, index and Kibana privileges, including which spaces a user can see. Spaces organise, roles authorise. Field level and document level security are index level features applied when the query runs, so they only protect anything if Kibana is querying as the user rather than as one shared service account."},
 {"q": "A dashboard is slow. How do you find out why?",
  "a": "Read the query, not the paint. The inspect panel on a panel gives the request, and the cluster gives the timing: took, shard count, and the aggregation size. Then look at the index layout with cat indices and cat shards, because a wildcard over ninety daily indices with five shards each is 450 shards for one line chart. The usual fixes are a narrower default time range, fewer panels, a coarser interval, and a lifecycle policy that keeps the shard count flat."},
 {"q": "How do you alert on logs without drowning the team?",
  "a": "Alert on an aggregate over a window, grouped by the dimension you would act on, with a schedule and a throttle a human can act on. A rule that fires per matching document fires once per log line during the incident it exists for. Set the check interval to minutes, throttle repeats for half an hour, and include a recovery notification so the channel has an end. Then measure it: count the notifications per incident and treat a spike as a bug in the rule."},
 {"q": "Why would Kibana show an empty dashboard when the cluster has data?",
  "a": "Four usual causes: the time range is narrower than the data, the data view points at an index pattern that does not match, the data view's time field does not exist in the mapping, or the user's role cannot read the indices so the query returns nothing without an error. Check the time range, then the data view, then query the cluster directly with the same filter, and finally authenticate as the user to see what their role can read."},
 {"q": "How would you let one team see logs without seeing customer data?",
  "a": "A role with index privileges on the log indices and field level security that excludes the sensitive fields, plus Kibana privileges limited to their space. Then check the copy of that data inside the message field, which field security cannot redact, and either drop it at ingest with a pipeline or exclude the message field. Verify from the user's side: the field absent from the response, and the other space returning 403 rather than just being hidden in the menu."},
 {"q": "Kibana or Grafana, and when does the choice matter?",
  "a": "Kibana is built around Elasticsearch: Discover, KQL, the field list, alerting on log queries. Grafana is built around metrics and many data sources, with a strong time series experience and dashboards that mix Prometheus, Postgres and Elasticsearch. If the data is logs in Elasticsearch and the job is search and investigation, Kibana is the shorter path. If the job is metrics and the sources are mixed, Grafana is. The choice matters most at the point where you would otherwise maintain two dashboards for one incident."},
]

PAGE["practice"] = [
 {"task": "Stand up a single node Elasticsearch and Kibana, index a day of sample logs, and build a data view, a saved search and a four panel dashboard from scratch.",
   "good": "A dashboard that loads in under two seconds at a one hour range, a saved search with useful columns, and a note on which fields are keyword and why. A good answer includes the query each panel sends, read from the inspect panel."},
 {"task": "Take a slow dashboard and make it fast without adding memory, using shard count, time range and aggregation interval as your only levers.",
   "good": "Before and after numbers for took and shard count, the lifecycle policy that keeps the shard count flat, and a panel budget written down. A good answer shows which of the three levers did most of the work and why."},
 {"task": "Write an alert rule for a real symptom, then prove it does not spam: replay an hour of bad logs and count the notifications.",
   "good": "One notification per service per incident, a recovery notice, and the count from the alerts API as evidence. A good answer also shows the noisy version and its count, so the improvement is a number rather than an opinion."},
]

PAGE["next"] = [
 ("Kibana documentation", "https://www.elastic.co/guide/en/kibana/current/index.html"),
 ("Kibana Query Language", "https://www.elastic.co/guide/en/kibana/current/kuery-query.html"),
 ("Elasticsearch mapping and field types", "https://www.elastic.co/guide/en/elasticsearch/reference/current/mapping.html"),
 ("Index lifecycle management", "https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html"),
]

COMPANY = [
 {"title": "An observability stack two people maintain",
  "context": "A platform team of two runs Elasticsearch and Kibana for nine product teams: about 400GB of logs a day in, a three node cluster, and a Kibana behind an identity provider. Everyone with a laptop can read the logs. The team's job is to keep the cluster green, the dashboards fast and the on-call rotation quiet, and almost every incident is a question about shards, retention or a rule somebody wrote at midnight.",
  "flow": [
   {"step": "Ingest goes through data streams with a lifecycle policy, so the index layout is decided once and shard count stays flat as volume grows.",
    "code": r"""curl -s -X PUT "localhost:9200/_ilm/policy/logs-30d" -H 'Content-Type: application/json' -d '{
  "policy": {"phases": {
    "hot":    {"actions": {"rollover": {"max_primary_shard_size": "40gb", "max_age": "1d"}}},
    "warm":   {"min_age": "3d", "actions": {"forcemerge": {"max_num_segments": 1}, "shrink": {"number_of_shards": 1}}},
    "delete": {"min_age": "30d", "actions": {"delete": {}}}
  }}}'
# index template with number_of_shards 1, and a data stream per team""",
    "lang": "bash"},
   {"step": "Kibana sits behind the identity provider, queries as the user, and each team gets a space and a role rather than a shared superuser login.",
    "code": r"""xpack.security.authc.providers:
  saml.saml1: {order: 0, realm: "saml1"}
  basic.basic1: {order: 1}
server.basePath: "/kibana"
server.rewriteBasePath: true

# and the check that proves it is per user
curl -s -u "$USER:$PASS" "localhost:9200/_security/_authenticate" | jq '.authentication_type'
# realm""",
    "lang": "bash"},
   {"step": "Every dashboard has an owner, a default time range of one hour, and a panel budget that is checked when it is reviewed.",
    "code": r"""# review checklist, enforced in the pull request that adds the dashboard
# - default time range <= 1h
# - no panel above 300ms at that range
# - filters for service and environment on the dashboard, not inside each panel
# - exported ndjson committed with the change""",
    "lang": "bash"},
   {"step": "Alert rules live in code with their thresholds, and are applied through the API rather than clicked in the UI, so they are reviewable.",
    "code": r"""# rules.ndjson in git, applied by a job
curl -s -X POST -u "$USER:$PASS" "localhost:5601/api/saved_objects/_import?overwrite=true" \
  -H 'kbn-xsrf: true' --form file=@rules.ndjson | jq '.success, .errors'""",
    "lang": "bash"},
   {"step": "Capacity is reviewed monthly on the numbers: shard count, heap pressure, index size and the top ten slowest queries.",
    "code": r"""curl -s "localhost:9200/_cat/shards?v&s=store:desc" | head -5
curl -s "localhost:9200/_nodes/stats/jvm" | jq '.nodes[].jvm.mem.heap_used_percent'
curl -s "localhost:9200/_cat/indices?v&s=store.size:desc&h=index,store.size,docs.count" | head -5""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "Every dashboard in the company took 20 seconds or more for three days",
    "why": "A team changed their ingestion to write one index per hour instead of rolling on size, which took the cluster from about 200 shards to 2,400 in a day. Every wildcard query then touched a thousand shards, and Kibana looked broken while the cluster was only slow.",
    "fix": "The index template moved into the shared repository with a review step, a check that refuses an index template with more than one shard for this data, and an alert on shard count per data stream."},
   {"what": "The on-call engineer muted the alerts channel during a real outage",
    "why": "A new rule for payment errors fired per document with no throttle. During a bad ten minutes it produced 340 notifications, and the engineer muted the channel to work, which hid the database failover alert that came five minutes later.",
    "fix": "Rules rewritten as aggregates over a window with a throttle and a recovery notice, an alert on notification volume per rule, and a rule in the review checklist that a rule with no throttle is not merged."},
   {"what": "A support user could see customer email addresses in the logs",
    "why": "Field level security was configured on the structured field, but the same address was also written into the free text message field, which the role allowed. Nobody had checked the response from the user's side, only the field list in the UI.",
    "fix": "A redaction processor at ingest for the message field, the message field excluded for support, and a test that queries as a support user and asserts the pattern is absent."},
  ],
  "question": "Which of those three would a code review have prevented, and which needs a monitor on the monitoring system itself?",
 },
 {"title": "One engineer and a single node cluster",
  "context": "A startup of eleven people runs one Elasticsearch node and Kibana on a single VM, ingesting about 8GB of logs a day from four services. There is no cluster to speak of: one node, one replica setting of zero, and a Kibana that anyone in the company can open. It is the right size for the company, and the failure modes are the ones a single node actually has.",
  "flow": [
   {"step": "One node means replicas cannot be allocated, so the index settings say so explicitly instead of leaving the cluster yellow forever.",
    "code": r"""curl -s -X PUT "localhost:9200/_index_template/logs" -H 'Content-Type: application/json' -d '{
  "index_patterns": ["logs-*"],
  "template": {"settings": {"number_of_shards": 1, "number_of_replicas": 0,
    "index.lifecycle.name": "logs-14d"}}}'
# yellow with unassigned replicas is a warning nobody can act on: set 0 and be honest""",
    "lang": "bash"},
   {"step": "Retention is 14 days and enforced by a policy, because the disk is 200GB and the alternative is a full disk at 3am.",
    "code": r"""curl -s -X PUT "localhost:9200/_ilm/policy/logs-14d" -H 'Content-Type: application/json' -d '{
  "policy": {"phases": {"hot": {"actions": {"rollover": {"max_primary_shard_size": "20gb"}}},
                        "delete": {"min_age": "14d", "actions": {"delete": {}}}}}}'
curl -s "localhost:9200/_cat/allocation?v"     # disk headroom, weekly""",
    "lang": "bash"},
   {"step": "Kibana is bound to localhost and reached through a reverse proxy with basic auth, because the alternative is an open port.",
    "code": r"""server.host: "127.0.0.1"
server.basePath: "/kibana"
# proxy: TLS, one shared login per team, and no anonymous access""",
    "lang": "bash"},
   {"step": "Three saved searches and one dashboard, exported to git weekly, because a lost .kibana index would otherwise mean rebuilding by memory.",
    "code": r"""curl -s -X POST "localhost:5601/api/saved_objects/_export" -H 'kbn-xsrf: true' \
  -H 'Content-Type: application/json' -d '{"type":["dashboard","search","index-pattern"],"includeReferencesDeep":true}' \
  > kibana-$(date +%F).ndjson""",
    "lang": "bash"},
   {"step": "One alert rule that matters: errors above a threshold in the last five minutes, to a webhook that reaches a phone.",
    "code": r"""# rule: count of level:error in 5m > 25, check every 2m, throttle 30m, webhook connector
# and a second rule for "no logs from service X in 10 minutes", which catches a silent outage""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "The disk filled and Elasticsearch went read-only",
    "why": "Retention was set on the data view but not on the indices, so nothing was ever deleted. The index template had no lifecycle policy, and the first sign was writes failing at 2am.",
    "fix": "A lifecycle policy on the template, a weekly check of cat allocation for disk headroom, and an alert at 80 percent disk rather than at read-only."},
   {"what": "A dashboard showed no data for a week and nobody noticed",
    "why": "One service changed its log field from service to service_name, so the data view's field no longer existed and every panel returned zero. Zero is a valid answer, so nothing errored.",
    "fix": "A rule that alerts when a service produces no logs for ten minutes, and a check in the deploy pipeline that the log fields a dashboard depends on still exist."},
   {"what": "Someone deleted a saved object and the only copy of the dashboard was gone",
    "why": "Saved objects lived only in the .kibana index on one node with no snapshot. There was no export in git, and the person who built the dashboard had left.",
    "fix": "A weekly export committed to a repository, and snapshots of the cluster to object storage, restored once to prove they work."},
  ],
  "question": "With one node and one engineer, which of these three would you fix first, and what would you accept as a known risk?",
 },
]

PROJECTS = [
 {"title": "A dashboard with a query budget",
  "brief": "Build a four panel dashboard over sample logs, then measure every panel's query time and shard count, and keep the whole screen under two seconds at a one hour range. The numbers are the deliverable, not the screenshot.",
  "time": "A weekend",
  "stack": "Docker Compose with Elasticsearch and Kibana, a generated log file, curl and jq",
  "steps": [
   {"text": "Index a day of sample logs into a data stream with one shard, so the shard count is a choice rather than an accident.",
    "code": r"""curl -s -X PUT "localhost:9200/_ilm/policy/demo" -H 'Content-Type: application/json' -d '{
  "policy":{"phases":{"hot":{"actions":{"rollover":{"max_primary_shard_size":"5gb"}}}}}}'
# then bulk index, 10,000 lines at a time"""},
   {"text": "Create the data view and note which fields are keyword, because every panel depends on it.",
    "code": r"""curl -s "localhost:9200/logs-demo/_mapping" | jq '.properties | to_entries[] | {f: .key, t: .value.type}'"""},
   {"text": "Build four panels: error rate over time, top services by errors, p95 latency, and a table of the last ten errors.",
    "code": r"""# each panel is one aggregation; write the query next to the panel in the README"""},
   {"text": "Measure each panel with the same request the UI sends, and write the numbers down.",
    "code": r"""curl -s "localhost:9200/logs-demo/_search" -H 'Content-Type: application/json' -d '{
  "size":0,"query":{"range":{"@timestamp":{"gte":"now-1h"}}},
  "aggs":{"per_min":{"date_histogram":{"field":"@timestamp","fixed_interval":"1m"}}}}' | jq '{took, shards: ._shards.total}'"""},
   {"text": "Break the budget on purpose, then fix it with the three levers: time range, interval, shard count.",
    "code": r"""# 6h range at 10s interval: 2,160 buckets, 1.4s
# 1h range at 1m interval:    60 buckets, 0.09s
# the same panel, the same data, fifteen times faster"""}],
  "done": ["Four panels, each under 300ms at a one hour range, measured not assumed.",
           "The query for each panel written down next to it.",
           "A shard count that stays flat as data is added, with the policy that keeps it that way.",
           "One panel deliberately made slow and then fixed, with the before and after numbers."],
  "learn": "That a dashboard is a set of queries with a cost, and that the cost is decided by the index layout and the aggregation interval rather than by the chart type."},
 {"title": "An alert rule that survives an incident",
  "brief": "Write a rule for a real symptom, replay an hour of bad logs, and prove it produces one notification per incident rather than one per document. Then write the noisy version and count it, so the difference is a number.",
  "time": "An evening",
  "stack": "Kibana alerting with a webhook connector, a script that replays logs, curl",
  "steps": [
   {"text": "Write the naive rule first: a per document condition with no throttle, and count what it does.",
    "code": r"""# rule: log.level: error, check every 1m, no aggregation, no throttle
# replay one hour of a bad deploy: 6,400 matching documents"""},
   {"text": "Rewrite it as a count over a five minute window, grouped by service, with a threshold you can defend.",
    "code": r"""curl -s "localhost:9200/logs-demo/_search" -H 'Content-Type: application/json' -d '{
  "size":0,"query":{"bool":{"filter":[{"range":{"@timestamp":{"gte":"now-5m"}}},
  {"term":{"log.level.keyword":"error"}}]}},
  "aggs":{"by_service":{"terms":{"field":"service.keyword"}}}}' | jq '.aggregations.by_service.buckets'"""},
   {"text": "Set the schedule and the throttle, and add a recovery notification so the channel has an end.",
    "code": r"""# check every 2m, throttle 30m, notify on active and on recovered"""},
   {"text": "Replay the same hour and count the notifications from both versions.",
    "code": r"""curl -s -u "$USER:$PASS" "localhost:5601/api/alerting/alerts/_find?per_page=200" \
  | jq '[.data[]] | length'
# naive: 214      aggregate: 2"""},
   {"text": "Add the alert that catches the opposite failure: a service that stops logging entirely.",
    "code": r"""# rule: count of documents from service X in 10m == 0 -> notify
# this is the one that catches a silent outage, and it cannot be written per document"""}],
  "done": ["One notification per service per incident, with a recovery notice.",
           "The naive version's count recorded next to the fixed version's count.",
           "A rule for silence as well as for noise.",
           "The rule exported to ndjson and committed, so it is reviewable and reproducible."],
  "learn": "That alert quality is a measurable property, and that the aggregate plus throttle shape is what makes a rule safe to leave on."},
 {"title": "Two spaces, two roles, one cluster",
  "brief": "Give a support team read access to logs without two sensitive fields, in their own space, and prove it from their side: the field absent from the response, and the other space returning 403 rather than merely being hidden.",
  "time": "An evening",
  "stack": "Elasticsearch security, Kibana spaces, curl",
  "steps": [
   {"text": "Create the space first, so the saved objects have somewhere to live.",
    "code": r"""curl -s -X POST -u "$USER:$PASS" "localhost:5601/api/spaces/space" \
  -H 'kbn-xsrf: true' -H 'Content-Type: application/json' \
  -d '{"id":"support","name":"Support"}' | jq '.id'"""},
   {"text": "Create the role with index privileges, field level security and Kibana privileges for that space only.",
    "code": r"""curl -s -X PUT "localhost:9200/_security/role/support_logs" -H 'Content-Type: application/json' -d '{
  "indices":[{"names":["logs-*"],"privileges":["read"],
              "field_security":{"grant":["*"],"except":["customer.email","customer.phone"]}}],
  "applications":[{"application":"kibana-.kibana","privileges":["read"],"resources":["space:support"]}]}'"""},
   {"text": "Create a user in that role and query as them, checking the field is absent rather than blank.",
    "code": r"""curl -s -u support_user:pw "localhost:9200/logs-*/_search" -d '{"size":1}' | jq '.hits.hits[0]._source.customer'"""},
   {"text": "Check the other space returns 403, which is the difference between authorisation and a hidden menu item.",
    "code": r"""curl -s -o /dev/null -w '%{http_code}\n' -u support_user:pw "localhost:5601/s/platform/app/discover"""},
   {"text": "Write the check into a script that runs in CI, so the next role change is tested rather than assumed.",
    "code": r"""# assert: field absent, other space 403, own space 200
# three curls, three exit codes, one job"""}],
  "done": ["The sensitive fields absent from the response for the support user.",
           "The platform space returning 403, not 404 and not a hidden menu.",
           "A script that proves both in CI.",
           "A note on what field level security cannot redact, and where that data is instead."],
  "learn": "That Kibana permissions are Elasticsearch permissions plus spaces, and that a permission test must check what fails, not only what works."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "debugging", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Kibana is a view over Elasticsearch, nothing more": {
  "svg": chain([
   {"t": "Browser", "s": "the Kibana app, asking for a page or a chart", "f": "fails here: a blank page and 404s on assets because the base path does not match the proxy"},
   {"t": "Kibana server", "s": "serves the app and turns clicks into queries", "f": "fails here: the wrong major version against the cluster, so it refuses to start"},
   {"t": "Saved objects", "s": "data views, dashboards, rules, read from the .kibana index", "f": "fails here: a lost .kibana index means the dashboards are gone while the logs are fine"},
   {"t": "Elasticsearch query", "s": "the search or aggregation the panel sends", "f": "fails here: a query on a field that does not exist returns zero results with no error"},
   {"t": "Shards", "s": "the indices the pattern matches, searched in parallel", "f": "fails here: 450 shards for one chart, and the dashboard takes 38 seconds"},
   {"t": "Response", "s": "hits and buckets, rendered as a table or a chart", "f": "fails here: the aggregation is right and the panel is unreadable, which is a design failure not a data one"},
  ]),
  "caption": "A click in Kibana, all the way to a shard and back, and what each hop costs when it is wrong.",
  "steps": steps(
   ("Browser", "renders the Kibana app and sends its requests to the same origin it was served from", "an HTTPS request for a page, then JSON for each panel", "a mismatch between server.basePath and the proxy prefix loads the HTML and 404s every asset, which reads as a broken deploy and is a two line config"),
   ("Kibana server", "serves the app, holds the session, and proxies queries to the cluster as the authenticated user", "a search request to Elasticsearch, signed with the user's credentials", "a Kibana major version different from the cluster's stops at startup, and a shared service account silently disables every per user role"),
   ("Saved objects", "reads data views, saved searches, dashboards and alert rules from the .kibana system index", "the definition of the panel, including its query and its field names", "the system index can be restored to an older snapshot or lost with the cluster, and the logs survive while the dashboards do not"),
   ("Elasticsearch query", "translates the panel into a search with filters, aggregations and a time range", "a JSON query body with a size and an aggregation tree", "a field name that does not exist is not an error: the query succeeds and returns zero, which is indistinguishable from an outage"),
   ("Shards", "runs the query against every matching shard, in parallel, on the data nodes", "partial results merged by the coordinating node", "shard count is the multiplier on every query, so ninety daily indices with five shards each make one line chart cost 450 searches"),
   ("Response", "merges the shards, applies the aggregation, and returns hits and buckets", "a JSON body the browser draws", "a terms aggregation on a text field either errors or returns split words, and a chart of nonsense is worse than an error"),
  ),
 },
 "Alert rules: the one that pages someone": {
  "svg": chain([
   {"t": "Schedule", "s": "the rule's interval, run by Kibana's task manager", "f": "fails here: a one minute interval on a slow query overlaps itself and the rule runs behind forever"},
   {"t": "Query", "s": "the search the rule runs over a time window", "f": "fails here: a per document query returns thousands of matches, one per log line"},
   {"t": "Condition", "s": "the threshold and grouping applied to the result", "f": "fails here: no grouping, so one incident becomes one alert per service per minute"},
   {"t": "Throttle", "s": "suppresses repeats for a period after a notification", "f": "fails here: no throttle, so the same ongoing problem pages every check"},
   {"t": "Connector", "s": "Slack, email, PagerDuty or a webhook", "f": "fails here: the connector is broken or unauthenticated and the alert exists only in Kibana"},
   {"t": "The person on call", "s": "decides whether to act, and mutes the channel if the rule is noise", "f": "fails here: a muted channel hides the next, different alert"},
  ]),
  "caption": "Six steps between a log line and a phone, and where an alert stops being useful.",
  "steps": steps(
   ("Schedule", "runs the rule's query on a fixed interval through Kibana's task manager", "a search request every interval, whether or not anything changed", "an interval shorter than the query takes stacks executions and delays every later check, so the rule reports on an older window than you think"),
   ("Query", "selects the documents or the aggregation the rule evaluates, over a stated time window", "a result set, or a bucket count", "a per document query during an incident returns thousands of matches, and a rule that fires per match is a rule that fires thousands of times"),
   ("Condition", "applies a threshold to the result, optionally grouped by a field", "an alert instance per group that crossed the threshold", "without grouping, a single database blip produces one alert per service per check, which reads as a system wide outage when it is one shared dependency"),
   ("Throttle", "suppresses repeat notifications for an alert instance for a period", "one notification per instance per period, plus a recovery notice", "with no throttle, the same ongoing condition pages every check until someone mutes the channel, which is the failure that hides the next incident"),
   ("Connector", "delivers the notification through Slack, email, PagerDuty or a webhook", "a message, and a record of whether it was delivered", "an expired webhook or a rotated token means the rule fires and nobody hears it, and Kibana's rule status is the only place that shows it"),
   ("The person on call", "triages, acts, and decides whether the rule is trustworthy", "an action, or a mute", "a noisy rule trains people to ignore the channel, so the cost of a bad rule is not the noise, it is the alert that arrives after it"),
  ),
 },
}}

VIDEOS = {
 "Kibana is a view over Elasticsearch, nothing more": {
  "id": "gS_nHTWZEJ8", "title": "Beginner's Crash Course to Elastic Stack - Part 1: Intro to Elasticsearch and Kibana",
  "channel": "Official Elastic Community", "length": "56:42", "views": "682K",
  "why": "An hour from the vendor that sets up the cluster and then opens Kibana against it, which is the right order to understand the split. It is long, and the 682K views are because it is the canonical starting point.",
 },
 "Data views, and the mapping you cannot change later": {
  "id": "nME4ZjfjwiA", "title": "How to use Elastic Search Reindex API from Kibana Tutorial | Change Mapping of Index",
  "channel": "Soumil Shah", "length": "5:29", "views": "20K",
  "why": "Five minutes on the one thing you cannot do in place: change a field's type. It shows the reindex that actually fixes it, which is the lesson behind every mapping mistake. Small channel at 20K views.",
 },
 "Discover and KQL: finding the one event that matters": {
  "id": "wfqItAlUy8g", "title": "Understanding the Kibana Query Language (KQL)",
  "channel": "Coding Explained", "length": "9:04", "views": "28K",
  "why": "Nine minutes on the syntax alone, with the field list and the query bar side by side, which is what you need to stop scrolling and start filtering. Small channel, and the most focused KQL explanation here.",
 },
 "Dashboards: from a chart to a screen someone reads": {
  "id": "DzGwmr8nKPg", "title": "Creating your first visualization with Kibana Lens",
  "channel": "Elastic", "length": "3:05", "views": "133K",
  "why": "Three minutes from the vendor that shows a Lens panel from an empty canvas to a chart, which is the fastest way to see that a panel is a metric plus a bucket. Short on purpose, and it leaves the aggregation detail to the docs.",
 },
 "Spaces, roles, and the fields people should not see": {
  "id": "mLRnNk1ZpTQ", "title": "Managing Kibana Users, Roles & Permissions - Daily Elastic Byte S02E12",
  "channel": "Official Elastic Community", "length": "9:36", "views": "7.5K",
  "why": "It creates a role, assigns it to a user and shows what that user can and cannot see, which is the half of permissions people skip. Small at 7.5K views, and it is from the vendor's own series.",
 },
 "Alert rules: the one that pages someone": {
  "id": "Qvzmb_0aOnc", "title": "How to set up Kibana Alerting System",
  "channel": "Excellence Justice", "length": "8:54", "views": "38K",
  "why": "Eight minutes that creates a rule and a connector end to end, including the check interval and the action, which is the part that decides whether anyone hears it. It does not cover throttling, so read the rule settings after watching it.",
 },
 "Kibana behind a proxy: base path, TLS, and single sign on": {
  "id": "jU8ub4ciymI", "title": "Set Up Okta SAML Login to Kibana | Elastic Cloud | Support Troubleshooting",
  "channel": "Official Elastic Community", "length": "42:56", "views": "1.7K",
  "why": "A full SAML setup against a real identity provider, including the failures and how they are diagnosed. A small channel and a narrow title, and the only video here that shows the SSO path end to end.",
 },
 "When Kibana is slow, the cluster is the problem": {
  "id": "TsDS-PtP2AE", "title": "Elasticsearch 8.x - Index Lifecycle Management - Shard Allocation - Part 1",
  "channel": "Evermight Systems", "length": "37:15", "views": "2.6K",
  "why": "It shows rollover, shard sizing and allocation on a live cluster, which is the fix for the shard explosion behind most slow dashboards. A small channel at 2.6K views, and the only one here that demonstrates shard sizing rather than describing it.",
 },
}
