# -*- coding: utf-8 -*-
"""Deep page: Splunk."""

from diagrams import chain, steps

PAGE = {
 "title": "Splunk",
 "standfirst": "Splunk is a search engine for machine data with a licence priced by the gigabyte. That one fact explains most of the way you have to use it: what you index is a cost, what you extract at search time is a choice, and what you search over is a bill. This page is the pipeline from a log line to a chart, and the four places it goes wrong.",
 "what": {
  "plain": "A forwarder reads files on a server and sends events to an indexer. The indexer parses each event, extracts a timestamp, writes it into an index, and builds a small inverted index alongside the raw data. A search head takes your search string, sends it to the indexers, and merges the results. Search Processing Language is a pipeline: a base search that selects events, then commands separated by pipes that filter, transform and aggregate. The licence is measured in gigabytes per day of raw data ingested, which is why the architecture is really a set of decisions about what is worth indexing and what can be thrown away.",
  "picture": "A team ingests 400GB a day against a 200GB licence. Nobody knows where it goes, so someone points a search at all time and gets a licence violation, an email from finance, and a search that never returns. The actual answer is one chatty debug log line from a service that logs every request body, 260GB a day of it, indexed because it was in the same directory as the useful log. Turning that source off, or filtering it at the forwarder, costs one afternoon and buys back more than half the licence.",
  "aside": "Splunk rewards knowing where the data comes from before knowing how to search it. The most common wrong turn is to learn SPL first and only then discover that the field you need was never extracted, or that the event was never indexed because the sourcetype was guessed wrong at the forwarder.",
 },
 "why": {
  "problem": "You have hundreds of servers writing text files, and a question like which users hit the checkout error in the last hour. grep across a fleet does not answer it: the files rotate, the clocks disagree, and the answer has to be joined across services. Splunk indexes the raw text once and lets you ask the question in a language built for exactly this shape, which is why it survives in places where a metrics system does not fit.",
  "before": "Before Splunk, the same job was a shared NFS mount of logs and a lot of grep, or a home grown script that parsed one log format and broke on the next. Splunk's contribution was schema on the fly: index the raw event, extract fields when you search, so a new log format needs no schema change and no pipeline deploy before you can look at it.",
  "aside": "The trade is the licence and the skill. You pay per gigabyte, so the system rewards curation, and the search language rewards knowing the difference between a streaming command and a transforming one. Both are learnable, and both are what an interview asks about.",
 },
 "concepts": [
  {"name": "Forwarder, indexer, search head, and the licence in the middle",
   "body": "A Splunk deployment is three roles. The universal forwarder is a small agent on the host that tails files, tags them with a sourcetype and an index, and ships them over TLS. The indexer receives events, parses timestamps, writes raw data into buckets and builds a time series index so searches can skip whole time ranges. The search head parses your SPL, distributes the search to indexers, and merges the results. In a small deployment all three run on one host; in a real one they are separate and the search head is often a cluster. The licence counts the raw bytes ingested per day, regardless of how many copies or how much you search, so the decisions that matter are made before the event is indexed: is this source worth its volume, and can it be filtered or sampled at the forwarder. A deployment server hands out forwarder configuration at scale, which is how you avoid logging into 300 hosts. The licence is also why the first question in any Splunk cost conversation is a source-by-source volume report rather than a search optimisation.",
   "code": r"""# what this instance is, and what it is licensed for
splunk show splunkd-version
splunk show license
# Licensed Group: Enterprise
# Expiration: 2027-03-01
# max_violation: 0
# quota: 200 GB / 1 day, used: 412 GB    <- the number that starts the conversation

# daily volume by source, which is how you find the 260GB log line
index=_internal source=*license_usage.log type=Usage earliest=-7d
| stats sum(b) as bytes by s, st
| eval GB = round(bytes/1024/1024/1024, 2)
| sort - GB | head 20

# the same question split by index, which is the retention decision
index=_internal source=*license_usage.log type=Usage earliest=-7d
| stats sum(b) as bytes by idx
| eval GB_per_day = round(bytes/1024/1024/1024/7, 2)

# where the forwarder config comes from, at scale
/opt/splunkforwarder/etc/system/local/deploymentclient.conf
# [target-broker:deploymentServer]
# targetUri = deployment.example.com:8089""",
   "lang": "bash"},
  {"name": "Distributed search and the search head cluster",
   "body": "Once there is more than one indexer, a search head has to talk to all of them and merge the results, and that is distributed search: the search head holds the knowledge objects, the indexers hold the data, and the search is dispatched to each peer and reduced on the head. The peers are listed in server.conf under distributedSearch, and the head needs the same pass4SymmKey to be trusted. Two search heads are not a cluster, they are two copies of the truth: knowledge objects edited on one are invisible on the other. A search head cluster fixes that with three or more members, a captain that is elected, and a replication factor that keeps each search artefact on several members; the captain replicates changes and a deployer pushes apps to every member. The operational rules that follow: never edit configuration on a cluster member by hand, push it through the deployer; do not let a member sit on a different app version; and restart with the rolling restart command, which takes members out one at a time so searches keep running.",
   "code": r"""# server.conf on the search head: who to search
[distributedSearch]
servers = https://idx-01.example.com:8089,https://idx-02.example.com:8089
pass4SymmKey = $PASS4SYMMKEY

# server.conf on each search head cluster member
[shclustering]
disabled = 0
shcluster_label = shc-prod
replication_factor = 3
pass4SymmKey = $PASS4SYMMKEY

# the state of the cluster, from any member
splunk show shcluster-status
# Captain: shc-01 (dynamic_captain=1)
# Status: Up      Replication factor: 3    Members: 3

# which peers answered a search, and whether any were skipped
| rest /services/search/distributed/peers
| table title, status, disabled

# a rolling restart, one member at a time, with searches draining
splunk rolling-restart shcluster-members -searchhead https://shc-01.example.com:8089

# apps go to the deployer, never to a member directly
/opt/splunk/etc/shcluster/apps/    # on the deployer, then:
splunk apply shcluster-bundle -target https://shc-01.example.com:8089 -auth admin:changeme""",
   "lang": "bash"},
  {"name": "The forwarder, and the four lines that decide what you get",
   "body": "A universal forwarder is configured by inputs.conf, which says what to read, and outputs.conf, which says where to send it. The three settings that decide whether a search will ever work are the index, the sourcetype and the host. The index decides who can see the data and how long it is kept; the sourcetype decides which parsing rules apply; the host is usually set automatically from the machine name. Get the sourcetype wrong and every later field extraction fails, which looks like a broken search rather than a broken input. Forwarders can filter at the source with a nullQueue, which is how you drop the debug lines before they cost licence, and they can be configured centrally by a deployment server so 300 hosts get the same app. The forwarder does no parsing beyond line breaking and timestamp recognition, so anything expensive belongs on the indexer. The habit that saves the most time is checking with btool what the running process loaded, because inputs.conf exists in three directories and the one you edited is often not the one that wins.",
   "code": r"""# inputs.conf on the forwarder
[monitor:///var/log/app/api.log]
index = app
sourcetype = app:api
disabled = false

[monitor:///var/log/app/debug.log]
index = app
sourcetype = app:debug

# outputs.conf, the other half
[tcpout]
defaultGroup = primary
[tcpout:primary]
server = idx-01.example.com:9997,idx-02.example.com:9997
useACK = true

# drop the noisy source before it costs licence
# props.conf
[source::/var/log/app/debug.log]
TRANSFORMS-drop = nullQueue
# transforms.conf
[nullQueue]
REGEX = .
DEST_KEY = queue
FORMAT = nullQueue

# validate what the running process actually loaded, not what you think you edited
/opt/splunk/bin/splunk btool inputs list --debug | grep -A3 api.log""",
   "lang": "bash"},
  {"name": "SPL is a pipeline, and order is the whole cost",
   "body": "Every search starts with a base search that selects events, and every pipe after that narrows or transforms. The base search is the expensive part, because it touches the index, so the first rule is to make it as specific as possible: index, sourcetype, host, a keyword, and above all a time range. Commands after the first pipe stream or transform: where, eval, rex and fields stream, while stats, timechart and top are transforming commands that end the pipeline's streaming nature. A transforming command in the middle of a search forces everything before it to complete, which is why stats early is usually faster than stats late. A subsearch runs inside brackets and has its own limits, so a subsearch returning a million rows is a performance incident with a friendly syntax. The commands worth knowing first are stats, eval, rex, table, timechart, tstats and transaction, and of those, transaction is the one to use least, because it holds every event of a group in memory and quietly sorts them.",
   "code": r"""index=app sourcetype=app:api status>=500
| stats count by uri, status
| eval pct = round(count / 100, 1)
| sort - count
| head 10

# the same shape with time, which is what dashboards actually need
index=app sourcetype=app:api earliest=-1h
| timechart span=5m count by status

# a field that was not extracted at index time: extract it in the search
index=app sourcetype=app:api earliest=-15m
| rex field=_raw "duration_ms=(?<duration_ms>\d+)"
| stats avg(duration_ms) as avg_ms, p95(duration_ms) as p95_ms by uri

# the fast path: tstats reads the index instead of the raw events
| tstats count FROM datamodel=Web WHERE earliest=-24h BY Web.status
# far faster than a raw search on the same window, and it only knows accelerated fields

# and the shape that makes a search slow without looking slow
index=app [search index=app error | fields id]      # subsearch, capped at 10,000 rows by default
| stats count""",
   "lang": "bash"},
  {"name": "Fields: index time costs money, search time costs a click",
   "body": "Splunk extracts fields in two places. Index-time extraction writes the field into the index, which makes it fast and permanent and costs licence and disk, and cannot be changed without reindexing. Search-time extraction happens when the search runs, defined in props.conf and transforms.conf, and can be changed in a minute with a config reload. The default for almost everything should be search time. A props.conf stanza for a sourcetype sets the line breaking, the timestamp format, and the field extractions to apply; a transforms.conf stanza holds the regex and the format. The three settings that fix most broken inputs are TIME_PREFIX, TIME_FORMAT and SHOULD_LINEMERGE, because a stack trace split into twenty events or a timestamp parsed as today's date are both a parsing problem, not a search problem. Always validate with btool, because the file you edited is one of several that get merged and the last one wins. A field that exists only at search time also costs nothing to remove, which is what makes iterating on a regex a two-minute change rather than a reindex.",
   "code": r"""# props.conf, search-time extraction by sourcetype
[app:api]
SHOULD_LINEMERGE = false
LINE_BREAKER = ([\r\n]+)
TIME_PREFIX = ts=
TIME_FORMAT = %Y-%m-%dT%H:%M:%S.%3N%:z
REPORT-duration = duration_extract
REPORT-trace = trace_extract

# transforms.conf, the regex and the output names
[duration_extract]
REGEX = duration_ms=(?<duration_ms>\d+)
FORMAT = duration_ms::$1

[trace_extract]
REGEX = trace_id=(?<trace_id>[a-f0-9]{32})
FORMAT = trace_id::$1

# what is actually in effect for this sourcetype, merged across all apps
/opt/splunk/bin/splunk btool props list app:api --debug

# the check that catches a bad timestamp: is the event time the log time
index=app sourcetype=app:api earliest=-15m
| eval skew = _indextime - _time
| stats max(skew) as worst_skew_seconds
# worst_skew_seconds = 0 is healthy, 3600 means the timezone was parsed wrong""",
   "lang": "bash"},
  {"name": "Indexes, buckets and retention: where the data actually goes",
   "body": "An index is a directory of buckets, and a bucket is a time range of raw data plus its index files. A hot bucket is open for writing and searchable; it rolls to warm when it reaches a size or an age, and warm buckets get optimised and can be replicated. Cold buckets are still searchable but are usually on slower storage, and frozen is where data goes when retention expires, either archived or deleted. Retention is two settings: frozenTimePeriodInSecs, an age, and maxTotalDataSizeMB, a size, and whichever is reached first wins. The paths matter operationally: homePath holds hot and warm, coldPath holds cold, thawedPath is where you put a restored archive to search it. Indexing one giant index for everything makes retention a single blunt decision for all of it, which is why the standard design is one index per retention class, not per team. A retention change also needs a plan for the buckets already on disk: shortening an age deletes them at the next roll, and lengthening it cannot bring back what was already frozen.",
   "code": r"""# indexes.conf, the three settings that decide retention and location
[app]
homePath   = $SPLUNK_DB/app/db
coldPath   = $SPLUNK_DB/app/colddb
thawedPath = $SPLUNK_DB/app/thaweddb
frozenTimePeriodInSecs = 7776000      # 90 days
maxTotalDataSizeMB     = 500000       # 500 GB, whichever comes first
# and what happens at frozen: delete, or archive
# coldToFrozenDir = /archive/app

# what exists right now, per index
| dbinspect index=app
| stats sum(sizeOnDiskMB) as MB, count as buckets by bucketId
| eval GB = round(MB/1024, 1)

# the age of the oldest bucket, which is the retention actually in force
| dbinspect index=app
| stats min(endEpoch) as oldest, max(endEpoch) as newest
| eval oldest_days = round((now() - oldest)/86400, 1), newest_days = round((now() - newest)/86400, 1)

# and the health of the buckets themselves
| rest /services/data/indexes
| table title, currentDBSizeMB, maxTotalDataSizeMB, frozenTimePeriodInSecs""",
   "lang": "bash"},
  {"name": "Summary indexing: pay once, search the summary",
   "body": "Summary indexing runs a search on a schedule and writes its results into a separate index as ordinary events, so the expensive question is answered once per interval instead of once per dashboard load. A year of request counts by service per minute is 525,600 rows per service as raw events and 525,600 rows as a summary too, but the summary row is one small event instead of every matching raw event, which is where the licence and the search time go. Three things make it work. The summary search must be bounded to exactly the interval it runs on, or it double counts the boundary or misses a minute. The summary index needs its own retention, usually much longer than the raw index, because the point is to answer old questions cheaply. And the summary needs to be backfillable, because the day the schedule was broken is the day someone asks about. The modern alternative is tstats over an accelerated data model, which does the same job for fields the model covers, and the honest answer in an interview is that summary indexing is what you reach for when the question does not fit a data model.",
   "code": r"""# savedsearches.conf: run every 5 minutes, write the result to a summary index
[summary: request counts by service]
search = index=app sourcetype=app:api earliest=-5m@m latest=@m
  | stats count as requests, avg(duration_ms) as avg_ms by service
  | collect index=summary marker="search_name=request_counts_by_service"
cron_schedule = */5 * * * *
dispatch.earliest_time = -5m@m
dispatch.latest_time = @m
enableSched = 1

# or the built-in action, which does the same collect for you
# action.summary_index = 1
# action.summary_index._name = summary

# the summary is now cheap to search: one row per service per interval
index=summary marker="search_name=request_counts_by_service" earliest=-30d
| timechart span=1h sum(requests) as requests by service

# the check that the summary is complete: gaps mean the schedule skipped
index=summary marker="search_name=request_counts_by_service" earliest=-24h
| timechart span=5m count
| where count = 0
# a hole here is a missed run, and the number of holes is the backfill you owe""",
   "lang": "bash"},
  {"name": "Saved searches and alerts: the schedule is the design",
   "body": "A saved search is a search plus a schedule plus, optionally, an alert condition and an action. The schedule is a cron expression in the search head's timezone, and the search's own time range is relative to the run, so a search scheduled every five minutes with earliest=-5m looks at a different window each run and a search with earliest=-1h looks at an hour twelve times an hour. That mismatch is the most common reason an alert fires late, twice, or never. The alert condition is either a number of results or a custom condition, and throttling suppresses repeat notifications for a period so one ongoing problem is one page. Actions are email, webhook, script, or a lookup write. Permissions decide who can see and edit the saved search, and a search owned by a user who leaves the company stops running, which is why production alerts are owned by a role or a service account. The last thing to check is the scheduler's own log: a search whose previous run has not finished is skipped, not queued.",
   "code": r"""# savedsearches.conf
[checkout errors per service]
search = index=app sourcetype=app:api status>=500 earliest=-5m latest=now
  | stats count by service
  | where count > 25
cron_schedule = */5 * * * *
dispatch.earliest_time = -5m
dispatch.latest_time = now
enableSched = 1
counttype = number of events
relation = greater than
quantity = 0
alert.throttle = 30m
alert.digest_mode = 1
action.email.to = oncall@example.com
action.email.subject = checkout errors above threshold

# what actually ran, and when, from the search head's own log
index=_internal source=*scheduler.log* savedsearch_name="checkout errors per service"
| stats count by status
# status=completed 288, status=skipped 4    <- skipped means the previous run was still going

# and the ownership problem
| rest /services/saved/searches
| table title, eai:acl.owner, eai:acl.app, is_scheduled, disabled""",
   "lang": "bash"},
  {"name": "Dashboards: a base search, post-process, and the cost of a panel",
   "body": "A dashboard is a set of panels, and each panel is a search unless you share one. A base search runs once and its results are handed to post-process searches that filter and aggregate them, which is how a dashboard with twelve panels becomes one expensive search and twelve cheap ones. Without that, twelve panels means twelve searches over the same window, and the dashboard costs twelve times what it needs to. Tokens and inputs let a panel react to a dropdown without re-running the base search. Dashboard Studio is the current visual editor and Simple XML is the older declarative one; both end up as JSON or XML that can live in version control, which is the only way to review a dashboard change. The measure of a dashboard is the job inspector on its base search: if the base search scans more than the panels need, the panels are irrelevant. The other measure is how many people opened it last week, because a dashboard nobody opens is a search that runs on a schedule for no reason.",
   "code": r"""# a base search and two post-process panels, the shape that scales
<dashboard version="1.1">
  <search id="base">
    <query>index=app sourcetype=app:api earliest=-4h</query>
    <earliest>-4h</earliest>
  </search>
  <row>
    <panel>
      <chart><search base="base">
        <query>| timechart span=5m count by status</query>
      </search></chart>
    </panel>
    <panel>
      <chart><search base="base">
        <query>| stats avg(duration_ms) as avg_ms by service</query>
      </search></chart>
    </panel>
  </row>
</dashboard>

# how much the dashboard actually costs, from the search head
index=_internal source=*splunkd_access.log* uri=/services/search/jobs
| stats count by user, status
| sort - count

# the per job numbers: scan count and run time, which is what the job inspector shows
| rest /services/search/jobs
| table label, dispatchState, runDuration, scanCount, eventCount
| sort - scanCount | head 10""",
   "lang": "bash"},
  {"name": "Debugging a search that returns nothing or takes forever",
   "body": "Two failures, two different investigations. A search that returns nothing is usually a time range, a permissions problem, or a sourcetype that never made it in: check the time range first, then whether the index exists and has recent buckets, then whether the user's role can see the index, then the forwarder's own log. A search that takes forever is a scan problem: the job inspector shows scanCount, which is how many events were read, and if it is far larger than the result count the base search is too wide. The fixes are almost always the same three: add a time bound, add index and sourcetype to the base search, and move a transforming command earlier. The _internal index holds Splunk's own logs and is the first place to look when the platform, not the data, is the problem. And when a config change does not take effect, btool shows what the process loaded, which is usually not what you edited. The one thing not to do is widen the search to find out why it was empty, because that turns a permissions problem into a slow search and teaches nothing.",
   "code": r"""# nothing returned: is it time, permission, or no data at all
index=app | stats count                        # no time bound, is there anything?
| eventcount summarize=false index=app         # per index counts, cheap
| rest /services/data/indexes | table title    # does the index exist
| rest /services/authorization/roles | search title=$ROLE$   # can this role read it

# forever: what did it actually read
| rest /services/search/jobs
| table label, scanCount, eventCount, runDuration
| eval ratio = round(scanCount / max(eventCount, 1), 1)
| sort - ratio | head 10
# ratio of 40,000 means 40,000 events read for every one returned

# the platform's own logs, when the data is not the problem
index=_internal source=*splunkd.log* log_level=ERROR earliest=-1h
| stats count by component, message
| sort - count

# the config the process loaded, which is the answer to "I changed it and nothing happened"
/opt/splunk/bin/splunk btool props list app:api --debug | head -30
/opt/splunk/bin/splunk _internal call /services/data/indexes/_reload -auth admin:changeme""",
   "lang": "bash"},
 ],
}

PAGE["worked"] = [
 {"title": "The forwarder says it is running and the index has nothing",
  "problem": "A new application server was added to the fleet and its logs never appear in Splunk. The forwarder service is up, the deployment server shows the app applied, and a search for the host returns nothing at all.",
  "steps": [
   {"text": "Confirm the events are arriving at the indexer at all, before blaming the search. The licence log counts every byte received.",
    "code": r"""index=_internal source=*license_usage.log type=Usage
| stats sum(b) as bytes by h, s, st
| eval MB = round(bytes/1024/1024, 2)
| search h=app-14
# no rows          <- the indexer never received anything from this host""",
    "lang": "bash"},
   {"text": "Read the forwarder's own log on the host, which is where a permission or a path problem shows up.",
    "code": r"""tail -50 /opt/splunkforwarder/var/log/splunk/splunkd.log | grep -Ei "error|warn|tail"
# 12-28 09:41:03 WARN  TailReader - Could not read file /var/log/app/api.log:
#   Permission denied
ls -l /var/log/app/api.log
# -rw-r----- 1 app app 412M Dec 28 09:40 api.log
id splunkfwd
# uid=998(splunkfwd) gid=998(splunkfwd)      <- not in the app group""",
    "lang": "bash"},
   {"text": "Fix the permission in the way that survives a rebuild, which is a group and a package rule, not a chmod on one file.",
    "code": r"""usermod -aG app splunkfwd
chmod 0640 /var/log/app/api.log
# and in the image or the config management, so the next host is right first time""",
    "lang": "bash"},
   {"text": "Verify the path, the sourcetype and the index on the forwarder, because all three have to agree with what the search assumes.",
    "code": r"""/opt/splunkforwarder/bin/splunk btool inputs list --debug | grep -A4 "api.log"
# [monitor:///var/log/app/api.log]
# index = app
# sourcetype = app:api
# disabled = 0""",
    "lang": "bash"},
   {"text": "Search with the narrowest possible query and check the timestamp is being parsed, not defaulting to the index time.",
    "code": r"""index=app host=app-14 earliest=-10m
| eval skew = _indextime - _time
| stats count, max(skew) as worst_skew
# count 4,812, worst_skew 0        <- events, and the log time is being read""",
    "lang": "bash"},
   {"text": "Add the check that would have caught it in a minute: a search that compares hosts reporting against hosts in the deployment server's client list.",
    "code": r"""| rest /services/deployment/server/clients
| stats count by hostname
| join type=left hostname [ search index=app earliest=-1h | stats count by host ]
| where isnull(count)
# any row here is a forwarder that is configured but silent""",
    "lang": "bash"}],
  "final": "A silent forwarder diagnosed from its own log rather than from the search bar, a permission fixed at the package level, and a check that compares what should be reporting with what is."},
 {"title": "The dashboard that takes four minutes",
  "problem": "An operations dashboard with ten panels takes about four minutes to load during an incident, which is exactly when it is needed. Each panel is its own search over the last four hours. Nobody wants to rebuild it, and adding search head capacity has not helped.",
  "steps": [
   {"text": "Find the cost per panel from the search head, not from the browser.",
    "code": r"""| rest /services/search/jobs
| search label=*ops*
| table label, runDuration, scanCount, eventCount
| sort - scanCount
# ops/errors_by_service      38.2s   412,000,000   ...
# ops/latency_by_uri         41.7s   412,000,000   ...
# ten panels, each scanning the same 412M events""",
    "lang": "bash"},
   {"text": "Confirm the panels are re-running the same base search, which is the structural cause.",
    "code": r"""grep -c "<search" dashboard.xml
# 10            <- ten searches, no base search
grep -c 'base="' dashboard.xml
# 0""",
    "lang": "bash"},
   {"text": "Rewrite it as one base search with post-process panels, so the expensive part runs once.",
    "code": r"""<search id="base">
  <query>index=app sourcetype=app:api earliest=-4h</query>
  <earliest>-4h</earliest>
</search>
<panel><chart><search base="base">
  <query>| timechart span=5m count by status</query>
</search></chart></panel>
<panel><chart><search base="base">
  <query>| stats avg(duration_ms) as avg_ms by service</query>
</search></chart></panel>""",
    "lang": "bash"},
   {"text": "Narrow the base search itself, because four hours of raw API events is more than ten panels need.",
    "code": r"""# before: index=app sourcetype=app:api earliest=-4h      412M events scanned
# after:  index=app sourcetype=app:api status>=400 earliest=-1h    9.4M events
# the panels that need all statuses get their own smaller base search""",
    "lang": "bash"},
   {"text": "Measure the result with the same command that found the problem, and set a budget for the next panel someone adds.",
    "code": r"""| rest /services/search/jobs | search label=*ops*
| table label, runDuration, scanCount
# before: 10 jobs, 4m 02s total, 4.1B events scanned
# after:  3 jobs, 11.4s total, 28M events scanned

# budget written on the dashboard: base search under 5s, each panel under 500ms""",
    "lang": "bash"}],
  "final": "Ten searches collapsed into one base search with post-process panels, the base narrowed to what the panels need, and the improvement measured in scanned events rather than in how it feels."},
]

PAGE["worked"].extend([
 {"title": "The alert that fires twice, late, or not at all",
  "problem": "An alert for payment failures is unreliable. Some nights it fires twice for one incident, some nights it fires forty minutes late, and twice it did not fire at all. The search itself returns the right rows when run by hand.",
  "steps": [
   {"text": "Read the schedule and the search's own time range together, because the mismatch between them is the usual cause.",
    "code": r"""grep -A8 "payment failures" savedsearches.conf
# cron_schedule = */5 * * * *
# dispatch.earliest_time = -1h
# dispatch.latest_time = now
# five minute schedule over a one hour window: each incident is seen twelve times""",
    "lang": "bash"},
   {"text": "Check the scheduler log for skipped runs, which is what makes an alert late or absent.",
    "code": r"""index=_internal source=*scheduler.log* savedsearch_name="payment failures"
| stats count by status
# completed 281, skipped 7
# skipped means the previous run had not finished when the next was due""",
    "lang": "bash"},
   {"text": "Fix the window to match the schedule, and make the search cheap enough to finish inside it.",
    "code": r"""cron_schedule = */5 * * * *
dispatch.earliest_time = -5m
dispatch.latest_time = now
# and narrow the base search: index=payments sourcetype=payments:gateway earliest=-5m
# 1.2s instead of 38s, so a five minute schedule has no reason to skip""",
    "lang": "bash"},
   {"text": "Add throttling and a digest, so one ongoing problem is one notification rather than twelve.",
    "code": r"""alert.throttle = 30m
alert.digest_mode = 1
alert.suppress = 1
alert.suppress.period = 30m
# and an owner that is a role, not a person who might leave""",
    "lang": "bash"},
   {"text": "Verify with a controlled test: inject the matching events and count the notifications and the run history.",
    "code": r"""# inject three matching events, wait two schedule windows
index=_internal source=*scheduler.log* savedsearch_name="payment failures"
| stats count by status
# completed 4, skipped 0
# notifications: 1, because the throttle held the rest""",
    "lang": "bash"},
   {"text": "Add the alert that catches the opposite failure, because a silent scheduler is worse than a noisy one.",
    "code": r"""index=_internal source=*scheduler.log* status=skipped earliest=-1h
| stats count by savedsearch_name
| where count > 2
# alert on this search: an alert that keeps skipping is an alert that will miss""",
    "lang": "bash"}],
  "final": "A schedule and a window that agree, a search fast enough to finish inside its interval, throttling that turns twelve notifications into one, and a monitor on the scheduler itself."},
 {"title": "The fields broke when the log format changed",
  "problem": "A service changed its log line from a pipe separated format to JSON. Searches that used to work now return events with no fields, dashboards are empty, and the team that owns the service says the logs look fine when they tail them.",
  "steps": [
   {"text": "Look at what Splunk actually stored, not at the file on disk, because line breaking happens before you see it.",
    "code": r"""index=app sourcetype=app:api host=app-14 earliest=-10m
| head 2
# 2026-12-28T09:41:03Z {"level":"error","uri":"/checkout","status":500}
# 2026-12-28T09:41:04Z {"level":"info","uri":"/cart","status":200}""",
    "lang": "bash"},
   {"text": "Check the extraction that was written for the old format, which is now matching nothing.",
    "code": r"""index=_internal source=*splunkd.log* component=LineBreakingProcessor earliest=-1h
| stats count by message
# and the props stanza that no longer applies
/opt/splunk/bin/splunk btool props list app:api --debug | grep -E "REPORT|LINE_BREAKER|TIME_" """,
    "lang": "bash"},
   {"text": "Replace the regex extraction with the JSON-aware path, which is a sourcetype setting rather than forty regexes.",
    "code": r"""# props.conf
[app:api]
SHOULD_LINEMERGE = false
LINE_BREAKER = ([\r\n]+)
TIME_PREFIX = ^
TIME_FORMAT = %Y-%m-%dT%H:%M:%SZ
KV_MODE = json
# or, for nested JSON, INDEXED_EXTRACTIONS = json at the forwarder (index time, costs more)""",
    "lang": "bash"},
   {"text": "Reload and verify against events from both formats, because the old ones are still in the index and will be searched.",
    "code": r"""/opt/splunk/bin/splunk _internal call /services/data/props/_reload -auth admin:changeme
index=app sourcetype=app:api earliest=-1h
| stats count by status, level
| sort - count
# status=500 1,204    <- the JSON events now have fields
# status=null 8,412   <- the pipe format events, still there, still unparsed""",
    "lang": "bash"},
   {"text": "Decide what to do about the old format honestly: search-time extraction for both, or a new sourcetype per format.",
    "code": r"""# cleaner: one sourcetype per format, so each has one set of rules
# app:api:pipe  (old, frozen soon)      app:api:json  (new)
# and the dashboards search sourcetype=app:api:* """,
    "lang": "bash"},
   {"text": "Add the test that would have caught it before the dashboards broke: a search that asserts the fields exist.",
    "code": r"""index=app sourcetype=app:api:json earliest=-15m
| stats count, count(status) as with_status
| eval pct = round(with_status / count * 100, 1)
| where pct < 95
# any result here is a parsing regression, and it can run as an alert""",
    "lang": "bash"}],
  "final": "A format change read from the indexed events rather than the file, a JSON-aware configuration instead of more regex, and a field coverage check that turns the next change into an alert."},
])

PAGE["mistakes"] = [
 {"title": "Extracting everything at index time",
  "wrong": r"""# props.conf on the indexer
[app:api]
INDEXED_EXTRACTIONS = json
# every field written into the index, forever, for every event""",
  "right": r"""# props.conf, search time
[app:api]
KV_MODE = json
# fields resolved when the search runs, changeable in a minute""",
  "why": "Index-time extraction costs licence, disk and CPU, and it freezes your decisions: changing a field means reindexing, and a field you stop needing still occupies the index. It is worth it only for fields used by almost every search on a very high volume source. You find it as a licence that grows faster than the log volume, and as a reindex nobody wants to schedule. Default to search-time extraction, use index-time only where the volume and the query pattern justify it, and measure the licence effect of the change before you commit to it."},
 {"title": "Searching with no time bound",
  "wrong": r"""index=app status=500
| stats count
# no earliest, so the search head asks for all time""",
  "right": r"""index=app status=500 earliest=-1h latest=now
| stats count""",
  "why": "Splunk searches buckets by time, so a time bound is what lets it skip almost everything. Without one, the search reads every bucket that matches, which on a 90 day retention and a busy index is minutes of scanning for an answer that a one hour window would give in a second. You find it as searches that time out, and as a search head that is busy for no visible reason. Always set a time range in the search itself, not only in the UI, because a saved search without one inherits the UI default and behaves differently when run from a schedule."},
 {"title": "Using transaction for what stats can do",
  "wrong": r"""index=app sourcetype=app:api
| transaction session_id maxspan=30m
| stats avg(duration) by session_id""",
  "right": r"""index=app sourcetype=app:api
| stats range(_time) as duration, count by session_id""",
  "why": "transaction groups events by scanning a window and holding them in memory, which is expensive and gets slower with the number of concurrent groups, while stats groups by a field in one pass. On a busy index transaction is the difference between a two second search and a memory warning. You find it as a search that works in a small time range and dies in a large one. Use stats with earliest and latest, or min and max on time, for anything that is really a group-by, and keep transaction for the cases that genuinely need multi-value grouping across different sourcetypes."},
 {"title": "Editing conf files by hand on a cluster",
  "wrong": r"""vi /opt/splunk/etc/system/local/props.conf
# on one indexer, at 2am, during an incident""",
  "right": r"""# an app, deployed through the cluster manager or the deployment server
/opt/splunk/etc/apps/company_parsing/local/props.conf
# version controlled, reviewed, and pushed to every node""",
  "why": "A hand edit on one node makes the cluster inconsistent: the same search returns different fields depending on which indexer answered, and the next rolling restart silently reverts your change. You find it as a bug that appears on one replica, or as a fix that disappears after a maintenance window. Put configuration in an app, keep the app in version control, deploy it through the cluster manager, and use btool to confirm what the process actually loaded."},
 {"title": "Alerts with no throttle and no owner",
  "wrong": r"""# saved search owned by a user, no throttle, window wider than the schedule
cron_schedule = */5 * * * *
dispatch.earliest_time = -1h
alert.throttle = 0""",
  "right": r"""cron_schedule = */5 * * * *
dispatch.earliest_time = -5m
alert.throttle = 30m
alert.digest_mode = 1
# owned by a role, and reviewed with the rest of the code""",
  "why": "A window wider than the schedule re-notifies the same events, no throttle turns one incident into twelve messages, and a personal owner means the alert stops when that person changes team. You find it as a channel people have muted, or as silence after a departure. Match the window to the schedule, throttle repeats, own alerts by a role, and watch the scheduler log for skipped runs, because a skipped run is an alert that will miss."},
]

PAGE["interview"] = [
 {"q": "Walk me through what happens to a log line from a server to a chart.",
  "a": "The universal forwarder tails the file, tags the event with host, source, sourcetype and index, and sends it over TLS to an indexer. The indexer applies the parsing rules for that sourcetype, extracts the timestamp, writes the raw event into a hot bucket and builds the index files. A search head receives your SPL, distributes the search to the indexers, they return partial results, and the search head merges and transforms them. The chart is the last command in the pipeline, not a separate system."},
 {"q": "What decides which index an event goes to, and why does it matter?",
  "a": "The forwarder sets it in inputs.conf, or the indexer can route by source or sourcetype. It matters for three reasons: retention and size are configured per index, access is granted per index through roles, and searches that name an index skip everything else. That is why the usual design is one index per retention class rather than one per team, and why a search without an index reads more than it needs."},
 {"q": "Index-time versus search-time field extraction?",
  "a": "Index-time extraction writes the field into the index: fast at search, expensive in licence and disk, and frozen until a reindex. Search-time extraction, defined in props.conf and transforms.conf, runs when the search runs: free to change, no licence cost, slightly more CPU per search. Default to search time and use index time only for fields used by nearly every search on a very high volume source."},
 {"q": "Why is a search with no time range slow?",
  "a": "Because Splunk prunes buckets by time. With a bound it can skip whole buckets without reading them; without one it has to consider every bucket that matches the index and search terms. On a large retention that is the difference between reading a few buckets and reading thousands. Set the range in the search, not only in the UI, because scheduled searches inherit different defaults."},
 {"q": "What is the difference between stats and transaction, and when would you use transaction?",
  "a": "stats groups events by a field in a single pass and is the right tool for counts, averages, ranges and distinct values. transaction groups events into a single event by matching fields over a time window, holding state in memory, and it gets expensive with many concurrent groups. Use stats whenever the question is a group-by, and reserve transaction for cases that genuinely need multi-value grouping across different sourcetypes or ordered event assembly."},
 {"q": "How does a base search with post-process panels work, and why does it matter?",
  "a": "The base search runs once and its results are cached for the dashboard's panels, and each panel runs a post-process search that filters and aggregates those results. Without it, twelve panels are twelve searches over the same window, so the dashboard costs twelve times the scanning. It matters because dashboard cost is almost always the base search repeated, and because it is the difference between a dashboard that opens in a second and one that takes minutes."},
 {"q": "An alert fired twice for one incident. What do you check?",
  "a": "The schedule against the search's time window first, because a five minute schedule with a one hour window sees the same events twelve times. Then the throttle, which should suppress repeats for a period. Then whether the alert condition is a per result condition or a count. And then the scheduler log, because a run that was skipped or that overlapped explains both duplicates and gaps."},
 {"q": "A search returns nothing. How do you work out why?",
  "a": "Time range, then data, then permission. Run the same search with a wide range to see if anything exists, check the index has recent buckets, check the role can read the index, and check the forwarder's own log for a permission or path error. If the data is there and the fields are missing, it is a parsing problem and btool shows what the process loaded. Nothing is almost always one of those four, and they are four different fixes."},
 {"q": "How would you design ingestion for a fleet of 300 servers on a fixed licence?",
  "a": "A deployment server hands out apps so every forwarder gets the same inputs and outputs, and each source is assigned an index by retention class and a sourcetype by format. Volume is measured per source before it is enabled, noisy sources are filtered or sampled at the forwarder with a nullQueue, and anything that is only needed for debugging is not indexed at all. Licence usage is monitored per host and per sourcetype so the next 200GB surprise is visible in a dashboard rather than in an email from finance."},
 {"q": "When would you not use Splunk?",
  "a": "When the question is purely numeric over time, because a metrics system is far cheaper per series than indexing text. When the volume is enormous and the questions are simple counts, where sampling or a column store wins. And when the team is small and cannot maintain the forwarder fleet, the parsing apps and the licence, because Splunk rewards curation and punishes neglect. The honest answer names the cost per gigabyte and asks what the questions actually are."},
]

PAGE["practice"] = [
 {"task": "Stand up a single instance Splunk, ingest a real log file with a custom sourcetype, and get three fields out of it at search time with a props.conf stanza.",
   "good": "A sourcetype with correct line breaking and timestamp parsing, three named fields visible in the field sidebar, and a btool output showing which file the settings came from. A good answer also shows the skew check proving the event time is the log time, not the index time."},
 {"task": "Take a dashboard with many panels over the same data and cut its cost, measured in scanned events, by at least 80 percent.",
   "good": "A base search with post-process panels, a narrower base, and the before and after scanCount from the search jobs endpoint. A good answer states the budget the dashboard now has to stay inside, and shows which change did most of the work."},
 {"task": "Write an alert that does not spam, and prove it by injecting the matching events twice.",
   "good": "One notification per incident, a throttle and digest configured, a role as the owner, and the scheduler log showing no skipped runs. A good answer also includes the monitor on skipped runs, because that is the failure that hides the next incident."},
]

PAGE["next"] = [
 ("Splunk documentation, search reference", "https://docs.splunk.com/Documentation/Splunk/latest/SearchReference"),
 ("Splunk, configure forwarders", "https://docs.splunk.com/Documentation/Forwarder/latest/Forwarder/Abouttheuniversalforwarder"),
 ("Splunk, props.conf and transforms.conf", "https://docs.splunk.com/Documentation/Splunk/latest/Admin/Propsconf"),
 ("Splunk, indexes and buckets", "https://docs.splunk.com/Documentation/Splunk/latest/Indexer/HowSplunkstoresindexes"),
]

COMPANY = [
 {"title": "A security operations team on a fixed licence",
  "context": "A SOC of nine analysts runs Splunk for security monitoring: about 150GB a day from endpoints, firewalls, identity and cloud audit logs, against a 175GB licence. The team owns the parsing, the searches, the alerts and the licence conversation. Every incident in this block is one of the four things that actually break here: a source that silently stopped, a search that got slower as data grew, an alert that was noise, or a licence that ran out mid month.",
  "flow": [
   {"step": "Every source is onboarded through an app with inputs, sourcetype and a documented field list, deployed by the deployment server rather than by hand.",
    "code": r"""# app: ta_endpoint
# local/inputs.conf
[monitor:///var/log/edr/events.json]
index = security
sourcetype = edr:event
# local/props.conf
[edr:event]
SHOULD_LINEMERGE = false
KV_MODE = json
TIME_PREFIX = "timestamp":" """,
    "lang": "bash"},
   {"step": "Volume is tracked per source, because the licence is the constraint that decides what can be onboarded at all.",
    "code": r"""index=_internal source=*license_usage.log type=Usage earliest=-7d
| timechart span=1d sum(b) as bytes by st
| eval GB = round(bytes/1024/1024/1024, 1)
# and an alert when the 7 day average is above 80 percent of quota""",
    "lang": "bash"},
   {"step": "Detection searches are written as scheduled searches with a window that matches the schedule, a throttle and a named owner role.",
    "code": r"""[brute force then success]
search = index=identity action=failure earliest=-10m
  | stats count by user, src_ip
  | where count > 10
  | join type=inner user [ search index=identity action=success earliest=-10m | fields user ]
cron_schedule = */10 * * * *
dispatch.earliest_time = -10m
alert.throttle = 1h""",
    "lang": "bash"},
   {"step": "Dashboards are built on a base search with post-process panels, and their cost is reviewed when the source volume doubles.",
    "code": r"""# one base search per dashboard, not one per panel
# review trigger: when scanCount for the dashboard's base search exceeds 5x the prior month""",
    "lang": "bash"},
   {"step": "The platform is monitored with its own data: skipped searches, forwarders that stopped, and parsing failures.",
    "code": r"""index=_internal source=*scheduler.log* status=skipped earliest=-1h
| stats count by savedsearch_name | where count > 2
index=_internal source=*splunkd.log* log_level=ERROR earliest=-1h
| stats count by component, message | sort - count | head 10""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "A firewall stopped sending logs for six days and nobody noticed",
    "why": "The source was onboarded once and never checked. The firewall's log export was disabled during a vendor maintenance window, and because no detection depended on that specific sourcetype visibly, the gap only appeared in a compliance report.",
    "fix": "A per sourcetype freshness check: compare the newest event per sourcetype against its expected interval, and alert when the gap exceeds twice that. A missing log is an incident in a SOC, and the only way to see it is to look for absence."},
   {"what": "The main dashboard went from 8 seconds to 90 as the endpoint data grew",
    "why": "The base search had no sourcetype filter and a 24 hour window, so it scanned every security source for every panel. As endpoint volume doubled, the same search read twice as many events, and the dashboard crossed the threshold where analysts stopped using it.",
    "fix": "Base searches narrowed by sourcetype and a one hour default window, panels moved to post-process, and a monthly review of scanCount per dashboard so growth is visible before it is a complaint."},
   {"what": "An analyst muted the detection channel during a real intrusion",
    "why": "A brute force detection fired per source IP with no throttle and a one hour window on a ten minute schedule. During a password spray it produced 180 notifications in an hour, and the channel was muted ten minutes before a genuine lateral movement alert.",
    "fix": "The detection rewritten to aggregate by user, throttled to one notification per hour, with a digest, and a monitor on notification volume per detection so a noisy rule is caught by a number rather than by an exhausted analyst."},
  ],
  "question": "Of those three, which would a freshness check have caught before a customer did, and which needs a decision about the licence rather than a better search?",
 },
 {"title": "A platform team ingesting everything",
  "context": "A platform team of three runs Splunk for the whole engineering organisation: application logs, Kubernetes events, load balancer logs and database audit logs, about 90GB a day on a 100GB licence. They inherited it. Nobody documented which sources exist, and the team's work is mostly reactive: a licence warning, a search that got slow, or an index that filled the disk.",
  "flow": [
   {"step": "Inventory first: every index, its size, its retention and its growth, because the licence conversation needs numbers.",
    "code": r"""| rest /services/data/indexes
| table title, currentDBSizeMB, maxTotalDataSizeMB, frozenTimePeriodInSecs
| eval used_pct = round(currentDBSizeMB / maxTotalDataSizeMB * 100, 1)
| sort - used_pct""",
    "lang": "bash"},
   {"step": "Then per source volume over a week, which is the only view that finds the one source eating half the licence.",
    "code": r"""index=_internal source=*license_usage.log type=Usage earliest=-7d
| stats sum(b) as bytes by s, st
| eval GB = round(bytes/1024/1024/1024, 1)
| sort - GB | head 15""",
    "lang": "bash"},
   {"step": "Drop or sample the sources that are not worth their volume, at the forwarder, with the change reviewed like code.",
    "code": r"""# props.conf
[source::/var/log/nginx/healthcheck.log]
TRANSFORMS-drop = nullQueue
# and for the ones that must stay: a sampling rule, or a longer interval""",
    "lang": "bash"},
   {"step": "Set retention per index by class, so a 90 day requirement for audit logs does not force 90 days of debug logs.",
    "code": r"""# audit: 365 days, app: 30 days, debug: 7 days
[audit]
frozenTimePeriodInSecs = 31536000
[app]
frozenTimePeriodInSecs = 2592000
[debug]
frozenTimePeriodInSecs = 604800""",
    "lang": "bash"},
   {"step": "Give the organisation self service with guard rails: roles per team, indexes per retention class, and a search head that is monitored.",
    "code": r"""| rest /services/authorization/roles
| table title, srchIndexesAllowed, srchIndexesDefault
| rest /services/search/jobs
| stats avg(runDuration) as avg_s, max(runDuration) as max_s by user
| sort - max_s | head 10""",
    "lang": "bash"},
  ],
  "failures": [
   {"what": "The licence ran out on day 22 of the month and search was degraded for everyone",
    "why": "A new Kubernetes cluster started shipping container logs at 40GB a day, added with a broad monitor stanza on the node's log directory. Nobody measured it before enabling it, and the licence window closed in a week.",
    "fix": "A rule that a new source is enabled on one host for a day and measured before it is deployed to the fleet, plus a licence alert at 70 percent of the 7 day average so there is time to act."},
   {"what": "An index filled its disk and stopped accepting writes",
    "why": "maxTotalDataSizeMB was set on two indexes and left at default on the rest, and the audit index grew past the volume's free space. Retention was by age only, so nothing was deleted when the disk filled.",
    "fix": "Both retention settings on every index, a disk usage alert at 80 percent, and a review of index sizes as part of capacity planning rather than after an outage."},
   {"what": "A team's searches started timing out and they blamed the platform",
    "why": "Their dashboards each ran eight full day searches with no base search, and one of them used transaction over a high volume sourcetype. The search head was at its concurrency limit, so everyone's searches queued behind theirs.",
    "fix": "A dashboard review with the job inspector, base searches and post-process, transaction replaced with stats, and a per user concurrency alert so one team's dashboards cannot starve the rest."},
  ],
  "question": "Which of those three is a licence decision, which is a capacity decision, and which is a code review decision?",
 },
]

PROJECTS = [
 {"title": "Onboard one log source properly",
  "brief": "Take a real application log file, give it a sourcetype, get five fields out at search time, and prove the timestamps are parsed correctly. Then measure the licence cost of the source for a day.",
  "time": "An evening",
  "stack": "Splunk Free or a trial instance, a log file with a known format, btool",
  "steps": [
   {"text": "Write the inputs stanza and confirm the forwarder or monitor input is actually reading the file.",
    "code": r"""[monitor:///var/log/app/orders.log]
index = app
sourcetype = app:orders"""},
   {"text": "Set line breaking and the timestamp format in props.conf, because both are wrong by default for most custom formats.",
    "code": r"""[app:orders]
SHOULD_LINEMERGE = false
TIME_PREFIX = ts=
TIME_FORMAT = %Y-%m-%dT%H:%M:%S.%3N%:z"""},
   {"text": "Add the field extractions in transforms.conf and reference them from props.conf.",
    "code": r"""# props: REPORT-order = order_fields
# transforms:
[order_fields]
REGEX = order_id=(?<order_id>[A-Z0-9]{8}) amount=(?<amount>[\d.]+)
FORMAT = order_id::$1 amount::$2"""},
   {"text": "Validate with btool, then search for the fields, then check the skew.",
    "code": r"""splunk btool props list app:orders --debug
index=app sourcetype=app:orders earliest=-1h | stats count, count(order_id) as with_id
index=app sourcetype=app:orders earliest=-1h | eval skew=_indextime-_time | stats max(skew)"""},
   {"text": "Measure the volume for a day, which is the number the licence conversation needs.",
    "code": r"""index=_internal source=*license_usage.log type=Usage st=app:orders earliest=-24h
| stats sum(b) as bytes | eval GB=round(bytes/1024/1024/1024,2)"""}],
  "done": ["Five named fields visible in search, from a documented sourcetype.",
           "Timestamp skew of zero, proving the event time is the log time.",
           "The source's daily volume in gigabytes, measured rather than estimated.",
           "A btool output showing which file each setting came from."],
  "learn": "That onboarding is a parsing job before it is a search job, and that the licence number is something you can measure for one source before committing to a fleet."},
 {"title": "A dashboard with a cost budget",
  "brief": "Build a dashboard on a base search with post-process panels, measure scanned events per panel, and keep the whole thing under a budget you set in advance.",
  "time": "A weekend",
  "stack": "Splunk, sample data, the search jobs REST endpoint",
  "steps": [
   {"text": "Write the base search with the narrowest filter the panels can share, including a time range.",
    "code": r"""<search id="base"><query>index=app sourcetype=app:api earliest=-1h</query></search>"""},
   {"text": "Add four panels as post-process searches, and nothing that re-runs the base.",
    "code": r"""<search base="base"><query>| timechart span=5m count by status</query></search>"""},
   {"text": "Measure each job's scanCount and runDuration from the REST endpoint.",
    "code": r"""| rest /services/search/jobs | search label=*budget*
| table label, scanCount, runDuration | sort - scanCount"""},
   {"text": "Break the budget deliberately with a wide window, then fix it, so the levers are demonstrated.",
    "code": r"""# 24h window, no sourcetype: 4.1B events scanned, 38s
# 1h window, sourcetype filter: 28M events scanned, 1.1s"""},
   {"text": "Write the budget into the dashboard's README, with the command that checks it.",
    "code": r"""# budget: base search under 5s, 50M events scanned; each panel under 500ms
# check: the rest /services/search/jobs query above, run after any change"""}],
  "done": ["One base search and four post-process panels, verified in the XML.",
           "Scanned events measured before and after, with the improvement as a number.",
           "A written budget and the query that checks it.",
           "A note on which change (window, sourcetype, base search) did most of the work."],
  "learn": "That dashboard cost is a property of the base search, and that the job inspector turns an argument about speed into a number."},
 {"title": "An alert that survives a noisy night",
  "brief": "Write a detection with a schedule, a matching window, a throttle and an owner role. Then inject the matching events and prove it notifies once, not forty times.",
  "time": "An evening",
  "stack": "Splunk, savedsearches.conf, the scheduler log",
  "steps": [
   {"text": "Write the search first and run it by hand over the window it will use when scheduled.",
    "code": r"""index=payments sourcetype=payments:gateway status=failed earliest=-5m
| stats count by merchant | where count > 20"""},
   {"text": "Set the schedule, the window, the condition, the throttle and the owner.",
    "code": r"""cron_schedule = */5 * * * *
dispatch.earliest_time = -5m
alert.throttle = 30m
alert.digest_mode = 1"""},
   {"text": "Inject matching events twice within the throttle window and count the notifications.",
    "code": r"""# two bursts, ten minutes apart
# expected: one notification, because the throttle holds the second"""},
   {"text": "Check the scheduler log for skipped runs, which is the failure that hides everything else.",
    "code": r"""index=_internal source=*scheduler.log* savedsearch_name="payment failures"
| stats count by status"""},
   {"text": "Add the monitor on skipped runs and on notification volume, and commit the stanza to the app in git.",
    "code": r"""# alert 1: skipped runs > 2 in an hour
# alert 2: notifications per detection per hour > 5"""}],
  "done": ["One notification per incident, proven by injection rather than by waiting.",
           "A window that matches the schedule, and no skipped runs in the log.",
           "An owner that is a role, not a person.",
           "The stanza in version control with the rest of the app."],
  "learn": "That an alert is a scheduled search with three numbers that must agree, and that its reliability is measurable before the incident that needs it."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "practical",
 "practical", "debugging", "debugging", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Forwarder, indexer, search head, and the licence in the middle": {
  "svg": chain([
   {"t": "Log file on the host", "s": "text written by the application, rotating on its own schedule", "f": "fails here: the forwarder cannot read it, so nothing downstream ever exists"},
   {"t": "Universal forwarder", "s": "tails the file, tags host, source, sourcetype and index", "f": "fails here: a guessed sourcetype means every later extraction is wrong"},
   {"t": "Indexer parsing", "s": "breaks lines, extracts the timestamp, applies index-time rules", "f": "fails here: a wrong TIME_FORMAT dates the event today, and the search window misses it"},
   {"t": "Buckets and the index", "s": "raw data plus index files, hot then warm then cold", "f": "fails here: retention deletes before the compliance window, or the disk fills first"},
   {"t": "Search head", "s": "parses the SPL, distributes the search, merges results", "f": "fails here: a search with no time bound or no index scans every bucket it can"},
   {"t": "The chart", "s": "the last transforming command, rendered", "f": "fails here: the panel is correct and the base search behind it is repeated per panel"},
  ]),
  "caption": "A log line's whole journey, and the six points where a working system quietly stops working.",
  "steps": steps(
   ("Log file on the host", "is written by the application and rotated by logrotate or by the app itself", "text lines on disk, with the app's own timestamp format", "a file permission change after a package upgrade stops the forwarder reading it, and the only trace is a warn line on that host"),
   ("Universal forwarder", "tails the file and attaches host, source, sourcetype and index to every event", "events over TLS to one or more indexers", "a sourcetype that does not match the app's real format means every field extraction downstream silently returns nothing"),
   ("Indexer parsing", "applies line breaking and timestamp rules from props.conf for that sourcetype", "parsed events with _time set from the log, not from arrival", "a wrong TIME_FORMAT sets the event time to now, so a search over the incident window does not find it and the data looks lost"),
   ("Buckets and the index", "writes raw data and index files into hot buckets, rolls them to warm and cold, deletes at retention", "searchable data with a known age and size", "retention by age alone on a volume sized by disk fills the disk, and writes stop before anything is deleted"),
   ("Search head", "parses the search, sends it to the indexers, merges and transforms the results", "a job with a scan count and a run duration", "a search with no time bound or no index asks every indexer for everything, which is how one dashboard takes four minutes"),
   ("The chart", "is the final transforming command rendered by the dashboard", "a panel, and a job in the search head's history", "twelve panels with no base search is twelve scans of the same window, and the cost is invisible until the search head is saturated"),
  ),
 },
 "SPL is a pipeline, and order is the whole cost": {
  "svg": chain([
   {"t": "Base search", "s": "index, sourcetype, keywords and a time range", "f": "fails here: no time bound or no index, so it reads everything"},
   {"t": "Streaming filters", "s": "where, search and fields narrow as events stream past", "f": "fails here: a filter on a field that was never extracted removes everything"},
   {"t": "Transforming command", "s": "stats, timechart or top groups the results", "f": "fails here: placed late, it forces everything before it to complete first"},
   {"t": "eval and rex", "s": "compute fields or extract them on the fly", "f": "fails here: a regex over every event is a CPU cost per search, not per index"},
   {"t": "Subsearch", "s": "runs inside brackets, capped by default", "f": "fails here: a million row subsearch is truncated, so the answer is silently partial"},
   {"t": "Results", "s": "the rows the search head returns", "f": "fails here: the numbers are right and nobody set a limit, so the dashboard renders 50,000 rows"},
  ]),
  "caption": "The pipeline from a search string to a table, and what each stage costs when it is in the wrong place.",
  "steps": steps(
   ("Base search", "selects events from the index with the narrowest terms available: index, sourcetype, host, keyword, time", "a set of events the indexers must read", "a base search without a time range asks for every bucket, and one without an index asks every index, which is the difference between seconds and minutes"),
   ("Streaming filters", "apply where and search to each event as it passes, without holding state", "a smaller stream of events", "a filter on a field that was never extracted matches nothing, so the search returns empty and looks like an outage rather than a parsing gap"),
   ("Transforming command", "groups events by fields and produces a table, which ends the streaming phase", "a result table, not a stream", "stats placed after an expensive eval pays the eval on every event, while stats first pays it only on the aggregated rows"),
   ("eval and rex", "compute or extract fields per event at search time", "new fields available to later commands", "a rex over millions of events is CPU spent on every run of the search, which is why a field used by many searches belongs in props.conf"),
   ("Subsearch", "runs a separate search and feeds its results into the outer one as a filter", "a set of values injected into the outer search", "the default limits cap rows and time, so a subsearch that exceeds them truncates silently and the outer search returns a partial answer that looks complete"),
   ("Results", "are returned to the search head, merged and rendered", "rows, and a job with a scan count", "no head or a limit set too high renders tens of thousands of rows, which costs the browser and hides the shape of the data"),
  ),
 },
}}

VIDEOS = {
 "Forwarder, indexer, search head, and the licence in the middle": {
  "id": "RZ5_bdCqj2Y", "title": "Splunk Architecture | Splunk Components | Splunk Training for Beginners & Experienced | Splunk",
  "channel": "SIEM XPERT", "length": "28:12", "views": "41K",
  "why": "Twenty eight minutes that walks the forwarder, indexer and search head roles with the data path drawn, which is the map you need before any licence conversation. Small channel at 41K, and it covers the distributed case rather than a single instance.",
 },
 "The forwarder, and the four lines that decide what you get": {
  "id": "8TNfJWKqEDs", "title": "Inputs.Conf & Outputs.Conf | Log monitoring with Splunk | Splunk Configuration",
  "channel": "Thetips4you", "length": "7:17", "views": "18K",
  "why": "Seven minutes on the two files that decide whether anything arrives at all, with the stanzas written out. It is seven years old and the file formats it shows are unchanged, which is why it is still the clearest on this pair.",
 },
 "SPL is a pipeline, and order is the whole cost": {
  "id": "GWl-TuAAF-k", "title": "Basic Searching in Splunk Enterprise",
  "channel": "Splunk How-To", "length": "8:05", "views": "206K",
  "why": "The vendor's own walkthrough of the search bar, the time range picker and the first pipes, which is the order you actually learn this in. 206K views, and it is short enough to watch before you open the app.",
 },
 "Fields: index time costs money, search time costs a click": {
  "id": "MIr4vxqoqY4", "title": "Splunk Configuration files : Fundamentals about props.conf and transforms.conf",
  "channel": "Splunk & Machine Learning", "length": "19:56", "views": "44K",
  "why": "Twenty minutes on the two configuration files that do all the parsing, with the regex and the FORMAT line explained rather than copied. It is old and still accurate, and the channel is small.",
 },
 "Indexes, buckets and retention: where the data actually goes": {
  "id": "z_1JP4GFIGk", "title": "Splunk Indexes Explained | Indexes.conf | Splunk Buckets | Hot, warm, cold, frozen, thawed",
  "channel": "Thetips4you", "length": "37:38", "views": "15K",
  "why": "It walks hot, warm, cold and frozen with the actual directory paths, which is what makes retention understandable rather than a config file. Small channel at 15K views and the only one here that shows the bucket lifecycle on disk.",
 },
 "Saved searches and alerts: the schedule is the design": {
  "id": "8jvEmAmQNug", "title": "Creating Alerts in Splunk Enterprise",
  "channel": "Splunk How-To", "length": "9:00", "views": "97K",
  "why": "Nine minutes from the vendor that creates a scheduled search, sets a condition and adds an action, which is the whole loop. It stops before throttling, so read the stanza on this page for the part that stops the noise.",
 },
 "Dashboards: a base search, post-process, and the cost of a panel": {
  "id": "hI8MBXR6UQ0", "title": "Splunk Dashboard Studio Demo",
  "channel": "Splunk", "length": "8:36", "views": "64K",
  "why": "The vendor's own tour of Dashboard Studio, including data sources and the difference between a base and a chained search. It is a demo rather than a tutorial, and it is the fastest way to see the modern editor.",
 },
 "Debugging a search that returns nothing or takes forever": {
  "id": "aSDZ_znuzvM", "title": "Minimize Inefficient Searches in Splunk",
  "channel": "Splunk How-To", "length": "7:37", "views": "13K",
  "why": "Seven minutes on the specific habits that make a search scan too much, from the vendor's own support engineers. Small at 13K views, and it names the same levers the job inspector exposes.",
 },
}
