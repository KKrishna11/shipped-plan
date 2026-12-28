# -*- coding: utf-8 -*-
"""Deep page: AWS CloudWatch."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS CloudWatch',
 'standfirst': 'Metrics, logs and alarms in one place, where the hard part is not collecting them but deciding what a number is allowed to mean.',
 'what': {
  'plain': 'CloudWatch is three products behind one name. Metrics are numeric time series with a namespace, a name, dimensions and a period: CPU utilisation per instance, latency per load balancer target group. Logs are text grouped into log groups and streams, queryable with a filter syntax and with Logs Insights. Alarms watch a metric or a metric math expression and change state, which can notify a person or scale a fleet. Everything is priced per metric, per gigabyte ingested and per alarm, which is why the bill is a design signal.',
  'picture': 'A team adds a CPU alarm at eighty percent to every instance. It fires every afternoon during the batch window, the on-call engineer acknowledges it without looking, and after three weeks the alarm is muted. Then a disk fills and the only signal was a metric nobody had alarmed on, because the team had learned that alarms mean nothing.',
  'aside': 'The habit that makes CloudWatch useful: write the alarm from the question you would ask during an incident, and delete the ones you would acknowledge without reading.',
 },
 'why': {
  'problem': 'You cannot fix what you cannot see, and the default view of a system is almost blind: default metrics are five minutes apart, they cover the instance and not the application, and they say nothing about whether a request succeeded. The work is choosing the few signals that mean the service is failing, getting them at a resolution that matters, and making the alarm specific enough that a person acts on it.',
  'before': 'Before managed monitoring, a team ran a server with a graphing tool, wrote checks by hand, and often learned about an outage from a customer. That produced monitoring that was thorough where it was easy and absent where it was hard, which is the same failure mode as today with more maintenance.',
  'aside': 'What you accept: metric design is a modelling exercise, alarms are a judgement about noise, and the cost model punishes cardinality. The reward is that an incident starts with a graph instead of a guess.',
 },
 'concepts': [
  {'name': 'Metrics, namespaces, dimensions and cardinality',
   'body': "A metric is a namespace, a name and a set of dimensions, and the dimensions are the identity: CPUUtilization with InstanceId i-123 is a different metric from the same name with another id. That has two consequences worth stating. You cannot filter or group across dimensions after the fact, because the combination is the metric, so the dimensions you publish are the questions you will be able to ask. And every unique combination is a separate metric that is billed and stored, which is why a dimension like user id or request id is a cardinality disaster: a million values is a million metrics, a bill nobody predicted and a console that cannot load. The rule is to publish dimensions that are few and bounded, environment, service, endpoint, status class, and to put the high-cardinality identifiers in logs or in a trace rather than in a metric.",
   'code': r'''import boto3
from datetime import datetime, timezone

cw = boto3.client("cloudwatch", region_name="ap-south-1")

def put(service: str, env: str, endpoint: str, status_class: str, latency_ms: float, count: int = 1):
    """Bounded dimensions only: a user id or a request id here would be a cardinality disaster."""
    cw.put_metric_data(
        Namespace="Acme/Api",
        MetricData=[{
            "MetricName": "Latency",
            "Dimensions": [
                {"Name": "Service", "Value": service},
                {"Name": "Environment", "Value": env},
                {"Name": "Endpoint", "Value": endpoint},       # a route pattern, not a path
                {"Name": "StatusClass", "Value": status_class},
            ],
            "Timestamp": datetime.now(timezone.utc),
            "Unit": "Milliseconds",
            "Value": latency_ms,
            "StatisticValues": None,
        }, {
            "MetricName": "Requests",
            "Dimensions": [{"Name": "Service", "Value": service},
                           {"Name": "Environment", "Value": env}],
            "Timestamp": datetime.now(timezone.utc),
            "Unit": "Count",
            "Value": count,
        }])

put("orders", "prod", "GET /v1/orders/{id}", "2xx", 42.5)''',
   'lang': 'python'},
  {'name': 'Periods, statistics and what a datapoint means',
   'body': "Every metric is aggregated over a period, and the statistic you ask for changes what the number means. Average hides the tail, Maximum shows one bad request, p99 is the one a user feels, and SampleCount tells you whether a datapoint exists because of one request or a thousand. Three rules follow. Ask for the statistic that matches the question, and never alarm on an average latency when the complaint is about slow requests, since a healthy average sits comfortably above a p99 that is timing out. Keep the period at or above the metric's resolution, because asking for one-minute data from a five-minute metric gives you interpolated points that look like data and are not. And remember that a datapoint is only published when something happens: a service with no traffic publishes nothing, which is why the alarm on absence is a different alarm from the one on errors.",
   'code': r'''import boto3
from datetime import datetime, timedelta, timezone

cw = boto3.client("cloudwatch", region_name="ap-south-1")

def latency_by_stat(endpoint: str, minutes: int = 60) -> dict:
    """Ask for the statistic that matches the complaint: the tail, not the average."""
    end = datetime.now(timezone.utc)
    resp = cw.get_metric_statistics(
        Namespace="Acme/Api", MetricName="Latency", Period=60,
        StartTime=end - timedelta(minutes=minutes), EndTime=end,
        Statistics=["Average", "Maximum", "SampleCount"],
        ExtendedStatistics=["p99"],                      # percentiles are an extended statistic
        Dimensions=[{"Name": "Endpoint", "Value": endpoint}])
    points = sorted(resp["Datapoints"], key=lambda p: p["Timestamp"])
    if not points:
        return {"datapoints": 0, "note": "no traffic, so no datapoints at all"}
    last = points[-1]
    return {"avg": round(last["Average"], 1),
            "p99": round(last["ExtendedStatistics"]["p99"], 1),
            "max": round(last["Maximum"], 1),
            "samples": last["SampleCount"]}

print(latency_by_stat("GET /v1/orders/{id}"))''',
   'lang': 'python'},
  {'name': 'Alarms: evaluation windows, missing data and misfires',
   'body': "An alarm compares a statistic over a period against a threshold for a number of consecutive periods, and the three settings that decide whether it is useful are the period, the evaluation count and the missing-data treatment. A one-minute period with one evaluation pages on a single bad minute, which is noise; a five-minute period with three evaluations takes fifteen minutes to fire, which is too slow for an outage and fine for a trend. Treat missing data as not breaching for a metric that only publishes on traffic, and as breaching for a heartbeat that should always publish, because those are opposite failures and the default gets one of them wrong. The alarm action should carry what the responder needs: which service, which environment, a runbook link and the dashboard. And the threshold belongs to a target rather than to a hunch, so when someone asks why 500 milliseconds the answer is a latency objective rather than a memory.",
   'code': r'''import boto3

cw = boto3.client("cloudwatch", region_name="ap-south-1")

def alarm(name: str, metric: str, threshold: float, period: int, evaluations: int,
          missing: str = "notBreaching", comparison: str = "GreaterThanThreshold"):
    cw.put_metric_alarm(
        AlarmName=name, Namespace="Acme/Api", MetricName=metric,
        Statistic="p99", Period=period, EvaluationPeriods=evaluations,
        Threshold=threshold, ComparisonOperator=comparison,
        TreatMissingData=missing,                    # heartbeat: breaching, traffic metric: notBreaching
        Dimensions=[{"Name": "Service", "Value": "orders"},
                    {"Name": "Environment", "Value": "prod"}],
        AlarmActions=[TOPIC_ARN], OKActions=[TOPIC_ARN],
        AlarmDescription=f"p99 {metric} above {threshold}ms for {evaluations}x{period}s "
                         f"runbook: https://runbooks.example.com/orders-latency")

alarm("orders-latency-p99", "Latency", threshold=500, period=300, evaluations=2)
alarm("orders-heartbeat-missing", "Heartbeat", threshold=1, period=60, evaluations=3,
      missing="breaching", comparison="LessThanThreshold")''',
   'lang': 'python'},
  {'name': 'Logs: groups, streams and metric filters',
   'body': "A log group is a collection with a retention policy, and inside it a stream is a sequence of events from one source, usually one container or one function instance. The structure that works is one group per application and environment, with the service name in the stream or in structured fields, because a group per container makes a query across a service impossible. Retention is the setting that costs money and is almost always left at never expire: set it explicitly, thirty days for application logs and longer only where a regulation requires it. Metric filters turn a pattern in the logs into a metric, which is how an error count becomes alarmable without a dashboard nobody watches, and the pattern has to match the structured field rather than a substring of the message, or it will count the word error inside a sentence about handling one. And the group needs a subscription or an export when the retention is shorter than the audit requirement.",
   'code': r'''import boto3

logs = boto3.client("logs", region_name="ap-south-1")

logs.create_log_group(logGroupName="/acme/orders/prod")
logs.put_retention_policy(logGroupName="/acme/orders/prod", retentionInDays=30)

# a metric filter on a structured field, not on a substring of the message
logs.put_metric_filter(
    logGroupName="/acme/orders/prod", filterName="errors",
    filterPattern='{ $.level = "error" }',          # JSON pattern: the field, not the text
    metricTransformations=[{
        "metricName": "ErrorCount", "metricNamespace": "Acme/Logs",
        "metricValue": "1", "defaultValue": 0, "unit": "Count"}])

# the same for a slow request, reading a numeric field out of the event
logs.put_metric_filter(
    logGroupName="/acme/orders/prod", filterName="slow",
    filterPattern='{ $.duration_ms > 2000 }',
    metricTransformations=[{"metricName": "SlowRequests", "metricNamespace": "Acme/Logs",
                            "metricValue": "1", "defaultValue": 0, "unit": "Count"}])''',
   'lang': 'python'},
  {'name': 'Logs Insights: querying instead of scrolling',
   'body': "Logs Insights queries a log group over a time range with a small pipeline language: fields, filter, parse, stats, sort, limit. It is the difference between an incident that takes ten minutes and one that takes an hour, because it answers questions like which endpoint is slow and which customer is affected in one query rather than in a scroll. Three habits make the queries worth keeping. Parse the structured fields rather than regexing the message, since a JSON log is already a set of fields. Aggregate with stats by the dimension you care about, because the top ten by count is usually the answer. And save the queries you use during an incident next to the runbook, since the query you wrote at 3am is the one you will want again. The limits to know: a query scans the selected groups over the range, so a broad range over a chatty group is slow and costs scan volume, and the results are capped, which is what the stats command is for.",
   'code': r'''# the queries worth keeping next to the runbook
QUERIES = {
    "top_errors": """
        fields @timestamp, level, message, endpoint
        | filter level = "error"
        | stats count() as n by endpoint, message
        | sort n desc
        | limit 10
    """,
    "slow_requests": """
        fields @timestamp, endpoint, duration_ms, request_id
        | filter duration_ms > 2000
        | stats avg(duration_ms) as avg_ms, max(duration_ms) as max_ms, count() as n by endpoint
        | sort n desc
    """,
    "one_request_trace": """
        fields @timestamp, level, message
        | filter request_id = "req_01J8X4"
        | sort @timestamp asc
    """,
}

import boto3, time

logs = boto3.client("logs", region_name="ap-south-1")

def run(query: str, hours: int = 1) -> list[list[str]]:
    end = int(time.time())
    started = logs.start_query(logGroupName="/acme/orders/prod", startTime=end - hours * 3600,
                               endTime=end, query=query)["queryId"]
    while True:
        result = logs.get_query_results(queryId=started)
        if result["status"] in ("Complete", "Failed", "Cancelled"):
            return [[cell["value"] for cell in row] for row in result["results"]]
        time.sleep(0.5)

print(run(QUERIES["top_errors"]))''',
   'lang': 'python'},
  {'name': 'Dashboards that answer a question',
   'body': "A dashboard is widgets over a time range, and the useful ones are organised around a question rather than around a service list: is the checkout healthy, what changed in the last hour, which dependency is slow. That means a row of golden signals at the top, traffic, errors, latency and saturation, then the dependencies, then the business metric that says whether any of it matters. Three rules keep a dashboard readable. One time range for every widget, so a spike in one graph lines up with the dip in another. Annotations for deploys, since the first question in every incident is what changed. And fewer widgets than you think, because a wall of forty graphs is a dashboard nobody reads during an incident, and the one graph that mattered is the one that got scrolled past. The dashboard is also a cost: every widget on every refresh is a GetMetricData call, so a five-second auto-refresh on a big dashboard is a line item.",
   'code': r'''import boto3, json

cw = boto3.client("cloudwatch", region_name="ap-south-1")

# four golden signals at the top, dependencies below, one time range for all of it
body = {
    "start": "-PT3H", "periodOverride": "inherit",
    "widgets": [
        {"type": "metric", "x": 0, "y": 0, "width": 12, "height": 6,
         "properties": {"title": "Traffic and errors", "region": "ap-south-1", "stat": "Sum",
                        "view": "timeSeries", "period": 60,
                        "metrics": [["Acme/Api", "Requests", "Service", "orders", "Environment", "prod"],
                                    ["Acme/Api", "Errors", "Service", "orders", "Environment", "prod"]]}},
        {"type": "metric", "x": 12, "y": 0, "width": 12, "height": 6,
         "properties": {"title": "Latency p99", "region": "ap-south-1", "stat": "p99",
                        "view": "timeSeries", "period": 60,
                        "metrics": [["Acme/Api", "Latency", "Service", "orders", "Environment", "prod"]]}},
        {"type": "text", "x": 0, "y": 6, "width": 24, "height": 2,
         "properties": {"markdown": "Runbook: https://runbooks.example.com/orders  "
                                    "Deploys are annotated by the pipeline."}},
    ],
}

cw.put_dashboard(DashboardName="orders-prod", DashboardBody=json.dumps(body))
print("dashboard written")''',
   'lang': 'python'},
  {'name': 'The agent, detailed monitoring and the gaps in default metrics',
   'body': "EC2 publishes basic metrics every five minutes, and detailed monitoring brings that to one minute at a cost per instance, which matters because an alarm cannot be faster than its data. The default set is also small: CPU, network, disk operations and status checks, and nothing about memory, disk space or the processes, because the hypervisor cannot see inside the guest. Those come from the CloudWatch agent, which is the piece people forget to install and then wonder why the memory alarm never fires. On a container platform the equivalent gap is per-container metrics, which need Container Insights rather than the host metrics. The honest position is that a metric you did not publish does not exist, so the first task on a new service is a list of the four or five signals that matter and a check that each one is actually arriving, not an assumption that the platform provides it.",
   'code': r'''# the agent config that fills the gap the hypervisor cannot see
{
  "agent": {"metrics_collection_interval": 60, "run_as_user": "cwagent"},
  "metrics": {
    "namespace": "Acme/EC2",
    "append_dimensions": {"InstanceId": "${aws:InstanceId}", "Environment": "prod"},
    "metrics_collected": {
      "mem": {"measurement": ["mem_used_percent", "mem_available"]},
      "disk": {"measurement": ["used_percent", "inodes_free"], "resources": ["/", "/var"]},
      "swap": {"measurement": ["swap_used_percent"]},
      "netstat": {"measurement": ["tcp_established", "tcp_time_wait"]}
    }
  }
}

# and the check that the metric is actually arriving, before the alarm is trusted
import boto3
from datetime import datetime, timedelta, timezone

cw = boto3.client("cloudwatch", region_name="ap-south-1")
resp = cw.list_metrics(Namespace="Acme/EC2", MetricName="mem_used_percent",
                       Dimensions=[{"Name": "Environment", "Value": "prod"}])
print(len(resp["Metrics"]), "instances reporting memory")
if not resp["Metrics"]:
    raise SystemExit("the agent is not publishing: the memory alarm would never fire")''',
   'lang': 'json'},
  {'name': 'Composite alarms, alarm fatigue and the bill',
   'body': "A composite alarm combines other alarms with AND, OR and NOT, and its job is to turn a hundred noisy signals into a few that a person can act on: page when the service is down and the database is not, page once for a region rather than once per instance. That is the cure for alarm fatigue, which is the real failure mode, because a team that receives forty pages a week stops reading them and the one that mattered arrives in the noise. The discipline is the same as for tests: every alarm has an owner, a runbook and a decision about whether it should page, ticket or do nothing, and an alarm that fires weekly without action is deleted or retuned. The bill has two halves, the alarms and the API calls behind the dashboards, and both are visible in the console per month. A useful quarterly review is the list of alarms that never changed state, since those are either broken or unnecessary.",
   'code': r'''import boto3

cw = boto3.client("cloudwatch", region_name="ap-south-1")

# page once for the service, not once per instance, and only when it is really down
cw.put_composite_alarm(
    AlarmName="orders-service-down",
    AlarmRule='(ALARM("orders-5xx-rate") OR ALARM("orders-latency-p99")) '
              'AND NOT ALARM("orders-deploying")',
    AlarmActions=[PAGE_TOPIC_ARN], OKActions=[PAGE_TOPIC_ARN],
    AlarmDescription="page only when the service is unhealthy and not mid-deploy")

# the quarterly review: alarms that never fired are broken or pointless
def quiet_alarms(days: int = 90) -> list[str]:
    out = []
    paginator = cw.get_paginator("describe_alarms")
    for page in paginator.paginate(AlarmTypes=["MetricAlarm", "CompositeAlarm"]):
        for a in page.get("MetricAlarms", []) + page.get("CompositeAlarms", []):
            if a["StateValue"] == "INSUFFICIENT_DATA":
                out.append(f"{a['AlarmName']}: never had enough data")
    return out

print(quiet_alarms())''',
   'lang': 'python'},
  {'name': 'Anomaly detection',
   'body': "An anomaly detection band is a model of what a metric normally does at this time of day and day of week, so the alarm fires on a departure from the pattern rather than on a fixed threshold. That is the right tool for a metric with a strong daily shape, request volume, signups, queue depth during business hours, where a static threshold is either too loose at peak or too tight at night. Two requirements decide whether it works. The model needs about two weeks of history before the band means anything, so a new metric has to run in shadow first, and a metric that has just changed its traffic pattern will alarm on the change, which is correct but needs the team to expect it. And the band has to be set as a number of standard deviations with a chosen width, which is a decision about sensitivity rather than a default: too tight and every lunchtime dip pages, too wide and a real outage hides inside it.",
   'code': r'''import boto3

cw = boto3.client("cloudwatch", region_name="ap-south-1")

# an alarm on the upper band only, with the width chosen rather than defaulted
cw.put_metric_alarm(
    AlarmName="orders-volume-anomaly",
    Metrics=[
        {"Id": "m1", "MetricStat": {"Metric": {"Namespace": "Acme/Api", "MetricName": "Requests",
                                               "Dimensions": [{"Name": "Service", "Value": "orders"}]},
                                    "Period": 300, "Stat": "Sum"}, "ReturnData": True},
        {"Id": "ad1", "Expression": "ANOMALY_DETECTION_BAND(m1, 3)", "Label": "expected band"},
    ],
    ComparisonOperator="GreaterThanUpperThreshold",
    ThresholdMetricId="ad1",                     # compare against the band, not a number
    EvaluationPeriods=3,
    TreatMissingData="notBreaching",
    AlarmActions=[TOPIC_ARN])

# the band is a model: two weeks of history, and a traffic change will look like an anomaly
print(cw.describe_alarms(AlarmNames=["orders-volume-anomaly"])["MetricAlarms"][0]["StateValue"])''',
   'lang': 'python'},
  {'name': 'Container and database insights',
   'body': "Container Insights collects per-pod and per-task metrics from ECS and EKS, which is the level a service owner actually needs: CPU and memory per task, restarts, the number of running tasks against the desired count, and the network in and out. Without it the only metrics are the cluster's, and a single hot pod is invisible inside a healthy average. Database Insights does the same for RDS, surfacing the engine's own view, the top SQL by load, wait events and the performance counters, so a slow query is visible without a shell on the instance. Both are paid features with a per-resource or per-metric cost, and both are worth it for the two questions they answer: which pod is restarting and which query is holding the lock. The judgement is to enable them where the workload is real and skip them on the sandbox, since they are the kind of thing that quietly doubles a monitoring bill across forty accounts.",
   'code': r'''# per-pod metrics that the cluster average hides, and the check that they are arriving
import boto3

cw = boto3.client("cloudwatch", region_name="ap-south-1")

def pods_restarting(cluster: str, service: str) -> list[dict]:
    resp = cw.list_metrics(Namespace="ContainerInsights", MetricName="pod_status_restarts_total",
                           Dimensions=[{"Name": "ClusterName", "Value": cluster},
                                       {"Name": "Namespace", "Value": "prod"}])
    out = []
    for m in resp["Metrics"]:
        dims = {d["Name"]: d["Value"] for d in m["Dimensions"]}
        if dims.get("Service") != service:
            continue
        stats = cw.get_metric_statistics(
            Namespace="ContainerInsights", MetricName="pod_status_restarts_total", Period=300,
            StartTime="-PT1H", EndTime="PT0H", Statistics=["Maximum"],
            Dimensions=m["Dimensions"])
        if stats["Datapoints"] and max(p["Maximum"] for p in stats["Datapoints"]) > 0:
            out.append({"pod": dims.get("PodName"), "restarts": True})
    return out

print(pods_restarting("prod-eks", "orders"))

# database insights: the top SQL by load, which is the answer to "which query is the problem"
# rds describe-db-instances --db-instance-identifier orders --query 'DBInstance.PerformanceInsightsEnabled' ''',
   'lang': 'python'},
  {'name': 'Embedded metric format',
   'body': "The embedded metric format is a JSON log event that carries its own metric definitions, so a Lambda or a container can publish custom metrics by writing a log line rather than by making an API call. That matters for two reasons. The API call is a request with a cost and a latency, and at high volume it becomes both a bill and a bottleneck, while a log line is what the application was already doing. And the metric and the log event that produced it stay together, so a spike in the metric is one click from the log lines behind it. The shape is a JSON object with a _aws block listing the metrics, their unit and their dimensions, and the values as top-level fields. Two rules: keep the dimension set bounded, since EMF makes it easy to publish a dimension per customer and pay for it, and set the log group retention, because the metrics are extracted on ingest and the raw events are only needed for a while.",
   'code': r'''import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def record(order_count: int, amount_minor: int, env: str = "prod") -> None:
    """One log line: CloudWatch extracts the metrics on ingest, no API call needed."""
    logger.info(json.dumps({
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [{
                "Namespace": "Acme/Orders",
                "Dimensions": [["Environment"]],          # bounded: one value per environment
                "Metrics": [
                    {"Name": "OrdersPlaced", "Unit": "Count"},
                    {"Name": "OrderValue", "Unit": "None"},
                ],
            }],
        },
        "Environment": env,
        "OrdersPlaced": order_count,
        "OrderValue": amount_minor,
        "order_id": "ord_01J8X4",                        # a field, not a dimension
    }))

import time
record(1, 129900)''',
   'lang': 'python'},
  {'name': 'Cross-account observability',
   'body': "Once a platform has more than a handful of accounts, the metrics, logs and traces are spread across all of them, and an incident that spans two services in two accounts becomes an exercise in logging into the console five times. CloudWatch cross-account observability fixes that with a monitoring account that receives from source accounts: the source creates a sink, the monitoring account creates a link to it, and the dashboards and alarms in the monitoring account can then query the other accounts' data as if it were local. The alternative, and the older pattern, is a role per source account that the monitoring account assumes, which works and is more work to maintain. Two design decisions come with it. Alarms live in the account that owns the service, so the paging and the runbook stay with the team, while the dashboards live centrally, because that is where the incident is seen. And the log retention and encryption policies stay per account, since the central account is a reader rather than an owner.",
   'code': r'''# source account: a sink that the monitoring account links to
import boto3

oam = boto3.client("oam", region_name="ap-south-1")

sink = oam.create_sink(Name="acme-central")["Arn"]
print("give this ARN to the monitoring account:", sink)

# monitoring account: a link per source account, for the data types you want
oam_mon = boto3.client("oam", region_name="ap-south-1")
oam_mon.create_link(
    LabelTemplate="$AccountName",
    ResourceTypes=["AWS::CloudWatch::Metric", "AWS::Logs::LogGroup",
                   "AWS::XRay::Trace", "AWS::ApplicationInsights::Application"],
    SinkIdentifier=SINK_ARN_FROM_SOURCE)

# the dashboard then queries the source account's data with the account id in the metric
cw = boto3.client("cloudwatch", region_name="ap-south-1")
cw.get_metric_data(MetricDataQueries=[{
    "Id": "orders", "AccountId": "444455556666",          # the source account, queried centrally
    "MetricStat": {"Metric": {"Namespace": "Acme/Api", "MetricName": "Errors"},
                   "Period": 60, "Stat": "Sum"}}],
    StartTime="-PT1H", EndTime="PT0H")''',
   'lang': 'python'},
  {'name': 'Tracing integration',
   'body': "CloudWatch holds X-Ray traces next to the metrics and the logs, which is what makes it possible to go from a latency spike on a graph to the one request that was slow and the three services it passed through. The trace is a set of segments with subsegments for each call, connected by a header that travels with the request, so the integration depends on propagation rather than on configuration: a service that drops the header breaks the trace at that hop. The service map is generated from the segments and shows the dependencies with latency and error rates on each edge. Two practical points. Sampling decides the cost, since tracing every request at volume is expensive, so the sampler keeps a percentage plus the errors and the slow ones. And the trace has to be reachable from the alarm, which means the alarm description or the runbook links to the trace query for the service, since an alarm that does not lead to a trace leaves the responder to reconstruct the query at 3am.",
   'code': r'''# the trace has to reach the alarm: a query the responder can click, not a reconstruction
import boto3
import json

cw = boto3.client("cloudwatch", region_name="ap-south-1")
xray = boto3.client("xray", region_name="ap-south-1")

TRACE_QUERY = (
    'service("orders") AND (error = true OR duration > 2) '
    'AND annotation.endpoint = "GET /v1/orders/{id}"'
)

def slow_traces(minutes: int = 30) -> list[dict]:
    resp = xray.get_trace_summaries(StartTime="-PT30M", EndTime="PT0H", FilterExpression=TRACE_QUERY)
    return [{"id": t["Id"], "duration": t["Duration"], "has_error": t.get("HasError", False)}
            for t in resp["TraceSummaries"]]

# and the alarm carries the query, so the responder lands on the traces rather than on a graph
cw.put_metric_alarm(
    AlarmName="orders-latency-p99", Namespace="Acme/Api", MetricName="Latency",
    Statistic="p99", Period=300, EvaluationPeriods=2, Threshold=500,
    ComparisonOperator="GreaterThanThreshold", AlarmActions=[TOPIC_ARN],
    AlarmDescription=f"p99 over 500ms. Traces: {TRACE_QUERY}")

print(slow_traces())''',
   'lang': 'python'},
  {'name': 'Service quotas and throttling',
   'body': "Every AWS service has quotas, and the ones that cause incidents are the throughput limits that a service hits under load rather than the hard limits in the documentation: API Gateway requests per second, Lambda concurrency, SQS in-flight messages, CloudWatch PutMetricData calls per second, DynamoDB partition throughput. The symptom is a spike in throttling metrics and a latency curve that climbs while the CPU looks idle, which is why the throttle metric belongs on every dashboard that also shows utilization. Two habits prevent the surprise. Ask for a quota increase before a launch rather than during it, since the approval is not instant, and put a Usage Plan or a Service Quotas alarm on the quotas that are close to the current traffic, because a quota is a number that does not change until someone asks. And when the throttle is on CloudWatch itself, which happens with a chatty custom metric, the fix is batching and the embedded metric format rather than more retries.",
   'code': r'''import boto3

sq = boto3.client("service-quotas", region_name="ap-south-1")
cw = boto3.client("cloudwatch", region_name="ap-south-1")

def headroom(service_code: str, quota_code: str) -> dict:
    q = sq.get_service_quota(ServiceCode=service_code, QuotaCode=quota_code)["Quota"]
    return {"name": q["QuotaName"], "value": q["Value"]}

def alarm_at_80_percent(service_code: str, quota_code: str) -> None:
    q = headroom(service_code, quota_code)
    cw.put_metric_alarm(
        AlarmName=f"quota-{quota_code}-80",
        Namespace="AWS/Usage", MetricName="ResourceCount",
        Dimensions=[{"Name": "Service", "Value": service_code},
                    {"Name": "Type", "Value": "Resource"},
                    {"Name": "Resource", "Value": quota_code},
                    {"Name": "Class", "Value": "None"}],
        Statistic="Maximum", Period=300, EvaluationPeriods=1,
        Threshold=q["value"] * 0.8, ComparisonOperator="GreaterThanThreshold",
        AlarmActions=[TOPIC_ARN],
        AlarmDescription=f"{q['name']} at 80 percent of {q['value']}")

print(headroom("lambda", "L-1216C47A"))          # concurrent executions
alarm_at_80_percent("lambda", "L-1216C47A")''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'The alarm that never fired',
   'problem': 'A checkout endpoint slows down for forty minutes. Error rate stays low, the CPU alarm does not fire, and the team finds out from a customer. The dashboard showed average latency rising slightly, which nobody had alarmed on.',
   'steps': [
    {'text': 'Look at the distribution, not the average.',
     'code': """fields duration_ms | stats pct(duration_ms,50) as p50, pct(duration_ms,99) as p99 by bin(1m)"""},
    {'text': 'The p99 goes from 300ms to 4s while the average moves from 180 to 240ms.',
     'code': """-- a slow dependency affecting a small share of requests"""},
    {'text': 'Add an alarm on p99, and one on the error rate, not on CPU.',
     'code': """put-metric-alarm --statistic p99 --threshold 800 --period 60 --evaluation-periods 3"""},
    {'text': 'Alert only when both are true, so a single slow request does not page.',
     'code': """ALARM(p99-high) AND ALARM(errors-high)"""}],
   'final': 'An alarm that describes the symptom users felt, and a composite that stops it paging for a single slow tail request. The CPU alarm stays, but nobody pretends it means the service is healthy.'},
  {'title': 'The metric that cost more than the service',
   'problem': 'A team adds a custom metric for request latency with the endpoint path as a dimension. The bill for CloudWatch triples in a month, and the graphs become unreadable because every path is its own line.',
   'steps': [
    {'text': 'Check the metric count and the dimensions in use.',
     'code': """aws cloudwatch list-metrics --namespace Orders --query 'Metrics[].Dimensions' | head"""},
    {'text': 'The path dimension has thousands of values, one per URL with an id in it.',
     'code': """-- /orders/8812, /orders/8813, ... each a separate metric"""},
    {'text': 'Replace it with a bounded dimension and put the detail in the logs.',
     'code': """-- dimensions: Endpoint=/orders/{id}, StatusClass=2xx, Environment=prod"""},
    {'text': 'Verify the metric count drops and the graph becomes readable.',
     'code': """list-metrics --namespace Orders | jq '.Metrics|length'"""}],
   'final': 'A metric whose cardinality is bounded by the design, and the per-request detail in Logs Insights where it belongs. The bill was a design review that arrived as an invoice.'},
  {'title': 'Missing data, and the alarm that stayed green',
   'problem': 'A service stops reporting metrics entirely because its IAM role lost permission to publish. Every alarm stays in the OK state, because the default treats missing data as not breaching. The outage is found when customers complain.',
   'steps': [
    {'text': 'Check whether the series has datapoints at all in the last hour.',
     'code': """get-metric-statistics --period 60 ... --query 'Datapoints|length'"""},
    {'text': 'An empty result with an OK alarm is the signature of missing data.',
     'code': """-- no datapoints, alarm state OK"""},
    {'text': 'Set treat-missing-data to breaching on the alarms that mean "the service is alive".',
     'code': """--treat-missing-data breaching"""},
    {'text': 'Add a heartbeat metric and alarm on its absence directly.',
     'code': """-- publish 1 every minute; alarm when Sum < 1 over 5 minutes"""}],
   'final': 'An alarm that fires when the signal disappears, which is the failure mode nobody designs for. The heartbeat is the cheapest version of this and works for anything that can publish one number.'},
  {'title': 'From scrolling logs to a query that answers',
   'problem': 'During an incident, three engineers search a log group by scrolling, each looking for something different. It takes twenty minutes to establish that the failures are all on one endpoint, and the answer was a single query away.',
   'steps': [
    {'text': 'Count errors by field rather than reading them.',
     'code': """fields @timestamp, level, path | filter level="error" | stats count() by path"""},
    {'text': 'The failures are concentrated on one path, which narrows the search.',
     'code': """-- /checkout: 1,204 errors, everything else under 10"""},
    {'text': 'Look at the slow ones on that path, with a percentile over time.',
     'code': """fields duration_ms | filter path="/checkout" | stats pct(duration_ms,99) by bin(5m)"""},
    {'text': 'Save the query on the dashboard so the next person starts where this ended.',
     'code': """-- a widget with the saved query, not a screenshot in a doc"""}],
   'final': 'A saved query that answers the first question in seconds, and a habit of asking for a count by field before reading individual lines.'},
 ],
 'mistakes': [
  {'title': 'High-cardinality dimensions',
   'wrong': """dimensions: RequestId, UserId, OrderId""",
   'right': """bounded dimensions such as Service, Endpoint, StatusClass, Environment""",
   'why': 'Every unique combination is a separate metric you pay for, and the graph becomes unreadable at the same moment the bill arrives. You catch it by listing the metrics in a namespace and counting distinct dimension values: a number in the thousands is a design bug, not a traffic pattern.'},
  {'title': 'Alarming on CPU because it is the default metric',
   'wrong': """an alarm on CPUUtilization above 80 percent as the service health check""",
   'right': """an alarm on the symptom users feel: error rate, latency percentile, queue depth""",
   'why': 'CPU high with a healthy service is normal, and a service can fail at twenty percent CPU because a dependency is slow. You catch it by asking, for each alarm, which user-visible symptom it predicts, and deleting the ones with no answer.'},
  {'title': 'Treating missing data as not breaching everywhere',
   'wrong': """--treat-missing-data notBreaching on every alarm""",
   'right': """breaching for liveness alarms, and an explicit heartbeat metric""",
   'why': 'A service that stops reporting looks healthy, which is the one failure mode an alarm should never miss. You catch it by testing: stop the metric producer in staging and confirm something pages.'},
  {'title': 'Log groups with no retention policy',
   'wrong': """a group created with the default, which never expires""",
   'right': """an explicit retention per group, set at creation""",
   'why': 'Retention defaults to forever, so the bill grows with traffic and nobody notices until the monthly review. You catch it by listing groups with no retention policy, which is a query, and by setting retention in the same change that creates the group.'},
  {'title': 'Alarms nobody reads',
   'wrong': """forty alarms, all paging the same channel, most acknowledged without a look""",
   'right': """a small set of actionable alarms, a composite for the page, and the rest on a dashboard""",
   'why': 'An alarm acknowledged without reading trains the whole team to ignore the channel, which is worse than no alarm because the real one is now invisible. You catch it by reviewing acknowledgements: an alarm acknowledged in under a minute every time is not being read.'},
 ],
 'interview': [
  {'q': 'What is a metric in CloudWatch, precisely?',
   'a': 'A time series identified by a namespace, a name, a set of dimensions and a period. The dimensions are part of the identity, so the same name with different dimension values is a different series and a different charge. Datapoints are aggregated over the period with statistics, which means a metric does not store every observation: it stores a statistic per period, and that is why asking for the wrong statistic gives you a misleading answer.'},
  {'q': 'Why percentile and not average for latency?',
   'a': 'An average hides the tail, and the tail is what users experience: a service where one percent of requests take four seconds has a fine average and a bad product. p99 or p95 shows the slow requests. The caveats are that percentiles cannot be averaged across periods, so you alarm on the percentile of the period, and that a percentile needs enough datapoints to be meaningful.'},
  {'q': 'How does an alarm decide to change state?',
   'a': 'It compares a statistic over a period with a threshold, for a number of periods, and requires a number of breaching datapoints within that window. Evaluation periods and datapoints to alarm set the sensitivity, and treat-missing-data decides what happens when there is no datapoint. So the useful alarm has four decisions: which statistic, which period, how many breaches, and what missing means.'},
  {'q': 'What would you alarm on for an HTTP service?',
   'a': 'The four signals users feel: request rate, error rate, latency at p99, and saturation of the bottleneck, which is usually queue depth or connection pool usage. Then one alarm on the absence of a heartbeat. Everything else goes on a dashboard. The test of each alarm is whether a person would do something different at three in the morning because it fired.'},
  {'q': 'How do you turn logs into an alarm?',
   'a': 'A metric filter on the log group that matches a pattern and emits a metric, then an alarm on that metric. The pattern is matched against the raw event, so structured logs with a level field are far easier to filter than prose. The cost is that the filter only sees new events, so a change to the log format silently breaks the metric unless the alarm also watches for missing data.'},
  {'q': 'Design monitoring for a system with a load balancer, an application fleet and a database.',
   'a': 'Per layer, the signal that layer owns: at the load balancer, target response time and 5xx rate; at the fleet, request rate per instance, error rate, p99, and task health or restart counts; at the database, connections, CPU, read and write latency, and replica lag. Plus a heartbeat per layer, and a composite alarm that pages only when a user-facing signal is bad and a layer agrees. Dashboards arranged so a single glance says which layer.'},
  {'q': 'What is the difference between basic and detailed monitoring, and what is missing either way?',
   'a': 'Basic EC2 metrics arrive every five minutes, detailed monitoring every minute at a per-instance cost. Both come from the hypervisor, so they cover CPU, network and disk IO but not memory, disk usage or anything inside the operating system. Those need the CloudWatch agent publishing custom metrics, which cost per metric. Knowing the boundary tells you which questions CloudWatch can answer for free.'},
  {'q': 'How do you stop alarm fatigue?',
   'a': 'Make alarms specific and few: each one predicts a user-visible symptom, has a documented first action, and a threshold that has been tested against real traffic. Use composite alarms so a page needs two signals, route informational alarms to a channel nobody is paged on, and review acknowledgements monthly. An alarm that is always acknowledged in seconds is either unnecessary or misconfigured.'},
  {'q': 'What drives the CloudWatch bill?',
   'a': 'Three things: custom metrics, which scale with cardinality and with the resolution you choose; log ingestion and retention, which scale with traffic and with how long you keep it; and alarms, which are individually cheap and expensive in hundreds. Dashboards are nearly free. So the cost review is a cardinality review, a retention review and an alarm inventory, and the first is where the surprises are.'},
  {'q': 'How would you debug an incident with CloudWatch, in order?',
   'a': 'Start at the user-facing signal to establish when it started and how bad it is: error rate and p99 on one dashboard with a shared time range. Then move down the dependency chain to the first layer where the numbers changed, which is usually the cause. Then query the logs on that layer, counting by field before reading individual events. Then check the change history: deploys, scaling events and configuration changes around the start time.'},
 ],
 'practice': [
  {'task': 'Design the alarms for a checkout service behind a load balancer, with one database.',
   'good': 'Alarms on p99 latency, error rate and request rate at the load balancer, and on the application for its own error metric and queue depth. One heartbeat alarm. A composite that pages only when latency and errors are both bad. Each alarm names its first action and its owner. Everything else, including CPU per instance, is on the dashboard and not in the pager.'},
  {'task': 'A custom metric is costing more than the service it monitors. Reduce it without losing the signal.',
   'good': 'List the metrics in the namespace and count distinct dimension values. Replace any unbounded dimension with a bounded one, such as a route template rather than a path with ids. Drop dimensions that nothing queries. Move per-request detail into structured logs and answer those questions with Logs Insights. Verify the metric count and the bill after a day.'},
  {'task': 'Write the three Logs Insights queries you would want during an incident.',
   'good': 'A count of errors by path or by error message, to find the shape; a percentile of duration over time for the affected path, to find when it started; and a filter on the request id of a known failing request, to follow it through the layers. All saved, all with a time range parameter, and all tested against real data before the incident.'},
 ],
 'next': [
  ['AWS IAM', '/#/skill/iam'],
  ['Amazon EC2', '/#/skill/ec2'],
  ['Fault tolerance', '/#/skill/fault-tolerance'],
  ['Linux', '/#/skill/linux'],
 ],
}

COMPANY = [
 {'title': 'The dashboard nobody opened',
  'context': 'A team builds a monitoring dashboard with sixty widgets, one per instance and per metric, because the platform team asked for coverage. During the first real incident, nobody opens it: the page takes twenty seconds to render, and finding the one line that mattered meant reading forty overlapping CPU graphs. The incident is diagnosed from application logs instead.',
  'flow': [
   {'step': 'Coverage was measured in widgets, not in questions answered.',
    'code': """-- 60 widgets, one per instance metric"""},
   {'step': 'Every widget had a different time range, so correlation was manual.',
    'code': """-- three ranges across the page"""},
   {'step': 'The replacement was one row per user-facing signal, dependencies below.',
    'code': """-- error rate, p99, request rate at the top"""},
   {'step': 'A single shared time range made the whole page readable in one glance.',
    'code': """-- dashboard-level time range, no per-widget overrides"""}],
  'failures': [
   {'what': 'The dashboard was organised by resource, not by question.',
    'why': 'Resource lists are easy to generate and impossible to read, so the dashboard looked complete and was useless under pressure.',
    'fix': 'Organise by the question asked during an incident, with the user-facing signal first and its dependencies below it.'},
   {'what': 'Nobody used it before the incident.',
    'why': 'A dashboard that has never been opened in anger accumulates broken widgets and irrelevant metrics without anyone noticing.',
    'fix': 'Open it in every game day, and delete any widget that nobody looked at in the last review.'},
   {'what': 'The time range was per widget.',
    'why': 'Correlation is the whole point of a dashboard, and different ranges make the reader do the alignment by hand.',
    'fix': 'One range for the page, and a linked range on any widget that needs to zoom.'}],
  'question': 'Which dashboard would you actually open at 3am, and does it fit on one screen?'},
 {'title': 'The alarm that trained the team to ignore alarms',
  'context': 'A service has thirty-seven alarms, most of them on CPU and memory per instance, all routed to one channel. About forty notifications arrive a day. Within a month the on-call rotation is acknowledging them in seconds without reading, and a real outage that night is acknowledged in the same way. The outage lasts ninety minutes.',
  'flow': [
   {'step': 'Alarms were added per resource as instances were created.',
    'code': """-- 37 alarms, 31 of them on CPU or memory"""},
   {'step': 'None of them described a user-visible symptom, so most were noise.',
    'code': """-- high CPU during the batch window, twice a day"""},
   {'step': 'The review replaced them with five symptom alarms and a composite.',
    'code': """-- p99, error rate, queue depth, heartbeat, database connections"""},
   {'step': 'Acknowledgement time became a metric the team watched.',
    'code': """-- median time to acknowledge, and how many were acked under 30s"""}],
  'failures': [
   {'what': 'Alarms were generated per resource rather than designed per symptom.',
    'why': 'Generating alarms is easy and reviewing them is not, so the count grew with the infrastructure and the signal was diluted.',
    'fix': 'A small set of alarms per service that each predict a symptom, with an owner, a threshold and a first action.'},
   {'what': 'Everything went to the paging channel.',
    'why': 'Routing is the cheapest thing to leave at the default, so informational alarms competed with real ones for attention.',
    'fix': 'Pages only for symptoms that need action now, and a separate channel for everything else that someone reads in the morning.'},
   {'what': 'Nobody measured whether the alarms were being read.',
    'why': 'Alarm fatigue is invisible in a dashboard and obvious in behaviour, and nothing captured the behaviour.',
    'fix': 'Track acknowledgement time and repeated acknowledgements, and treat a very fast acknowledgement as a signal that the alarm is noise.'}],
  'question': 'What did your team acknowledge without reading last week?'},
]

PROJECTS = [
 {'title': 'Alarms written from the incident question',
  'brief': 'Take a service with no alarms, list the questions you would ask during an incident, and write one alarm per question that a person would act on. Delete or demote everything else.',
  'time': 'An evening',
  'stack': 'CloudWatch metrics, alarms, SNS',
  'steps': [
   {'text': 'Write the questions first: is it down, is it slow, is it failing for everyone or some.',
    'code': """-- four questions, then one alarm each"""},
   {'text': 'Alarm on the statistic that answers the question, usually a percentile.',
    'code': """--statistic p99 --period 60 --evaluation-periods 3 --datapoints-to-alarm 2"""},
   {'text': 'Set missing data to breaching on the liveness alarms and add a heartbeat.',
    'code': """--treat-missing-data breaching"""},
   {'text': 'Test each alarm by breaking the thing it watches in staging.',
    'code': """-- stop the producer, add latency, return 500s"""}],
  'done': ['One alarm per question, each with a first action written down.', 'A heartbeat alarm that fires when the signal stops.', 'Each alarm triggered on purpose once.', 'A list of the alarms you deleted and why.'],
  'learn': 'An alarm is a question with a threshold, and starting from the question is what keeps the count small.'},
 {'title': 'A cardinality audit of custom metrics',
  'brief': 'Find the custom metrics that cost the most, identify the unbounded dimensions, and redesign them so the same questions can still be answered.',
  'time': 'A few hours',
  'stack': 'CloudWatch list-metrics, Cost Explorer, Logs Insights',
  'steps': [
   {'text': 'List every metric in the namespace and count distinct dimension values.',
    'code': """aws cloudwatch list-metrics --namespace Orders --query 'Metrics|length'"""},
   {'text': 'Find the dimension with thousands of values.',
    'code': """-- a path or id in a dimension is the usual culprit"""},
   {'text': 'Replace it with a bounded value, and move the detail to structured logs.',
    'code': """Endpoint=/orders/{id} instead of /orders/8812"""},
   {'text': 'Re-answer the original questions from Logs Insights and compare.',
    'code': """fields path | stats pct(duration_ms,99) by bin(5m)"""}],
  'done': ['A metric count before and after.', 'The dimension identified, not guessed.', 'The original questions still answerable.', 'A rule in the review checklist for new metrics.'],
  'learn': 'Cardinality is a design property, and the audit is cheap compared with the invoice it prevents.'},
 {'title': 'A saved query set for incidents',
  'brief': 'Write and save five Logs Insights queries that answer the first questions of an incident, and put the two most useful on the service dashboard.',
  'time': 'An evening',
  'stack': 'CloudWatch Logs Insights, dashboards',
  'steps': [
   {'text': 'Count errors by field to find the shape of the failure.',
    'code': """fields level, path | filter level="error" | stats count() by path"""},
   {'text': 'Percentile latency over time for the affected path.',
    'code': """stats pct(duration_ms,99) by bin(5m)"""},
   {'text': 'Follow one request id through the layers.',
    'code': """filter requestId = "abc-123" | sort @timestamp asc"""},
   {'text': 'Save them and put the two best on the dashboard as widgets.',
    'code': """-- a saved query, not a screenshot in a document"""}],
  'done': ['Five queries that run in seconds.', 'Each with a time range parameter.', 'The two most useful on the dashboard.', 'A note on what each one answers, for the next person.'],
  'learn': 'The value of a query is that it survives the incident, and saving it is the whole point.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "practical",
                   "system design", "practical", "practical", "practical", "debugging"]

DIAGRAMS = {"concept": {
  'Metrics, namespaces, dimensions and cardinality': {
   'svg': chain([
    {'t': 'An event happens', 's': 'a request, a job, an error', 'f': 'fails here: nothing publishes it'},
    {'t': 'A metric is named', 's': 'namespace, name, unit', 'f': 'fails here: no unit, so nobody knows the scale'},
    {'t': 'Dimensions identify', 's': 'the series it belongs to', 'f': 'fails here: an id in a dimension'},
    {'t': 'Periods aggregate', 's': 'one statistic per window', 'f': 'fails here: average where a percentile was needed'},
    {'t': 'You pay per series', 's': 'cardinality is the bill', 'f': 'fails here: thousands of series nobody queries'},
   ]),
   'caption': 'How a number becomes a metric, and the five places the design goes wrong.',
   'steps': steps(
    ('An event happens', 'a request, a failure, a job', 'something measurable', 'an event nobody publishes is invisible: instrumentation is part of the feature'),
    ('A metric is named', 'with a namespace, a name and a unit', 'an addressable series', 'a missing unit makes every later reading ambiguous: milliseconds or seconds'),
    ('Dimensions identify', 'the slice the series belongs to', 'a series per group', 'a request id or user id in a dimension explodes cardinality and the bill'),
    ('Periods aggregate', 'one statistic per window', 'a datapoint', 'an average hides the tail: latency needs a percentile'),
    ('You pay per series', 'so cardinality is a budget', 'a cost you control', 'thousands of series nobody queries is a design bug: bound the dimensions')),
  },
  'Alarms: evaluation windows, missing data and misfires': {
   'svg': chain([
    {'t': 'Pick a statistic', 's': 'one that means the symptom', 'f': 'fails here: CPU as a proxy for health'},
    {'t': 'Set the period', 's': 'how often it is judged', 'f': 'fails here: a minute, so it is noisy'},
    {'t': 'Choose breaches', 's': 'how many of how many', 'f': 'fails here: one of one, so a blip pages'},
    {'t': 'Decide missing', 's': 'breaching or not', 'f': 'fails here: notBreaching, so a dead service looks well'},
    {'t': 'Route the action', 's': 'page, ticket or nothing', 'f': 'fails here: everything pages the same channel'},
   ]),
   'caption': 'The five decisions inside one alarm, and the failure each one causes.',
   'steps': steps(
    ('Pick a statistic', 'the one that means the symptom', 'a threshold with meaning', 'CPU high is normal and CPU low can still be broken: alarm on the symptom'),
    ('Set the period', 'how often the alarm judges', 'a resolution', 'a one-minute period on a noisy metric produces pages nobody can act on'),
    ('Choose breaches', 'how many periods of how many', 'a sensitivity', 'one of one fires on a single slow request, and the team learns to ignore it'),
    ('Decide missing', 'what absence means', 'behaviour when the signal stops', 'notBreaching everywhere hides a service that stopped reporting: use breaching for liveness'),
    ('Route the action', 'page, ticket, or a dashboard only', 'a decision for a person', 'everything paging one channel destroys the channel: composite alarms and separate routes')),
  },
}}

VIDEOS = {
 'Metrics, namespaces, dimensions and cardinality': {'id': 'Yxl7e88cTAQ', 'title': 'Basics of Amazon CloudWatch and CloudWatch Metrics | AWS Tutorials for Beginners', 'channel': 'Tiny Technical Tutorials', 'length': '11:00', 'views': '102,025 views', 'why': 'Shows metrics, namespaces and dimensions in the console with real series, which is where the cardinality idea becomes concrete.'},
 'Periods, statistics and what a datapoint means': {'id': '8-KNqr60AyU', 'title': 'AWS - CloudWatch Metrics, Alarms, Pricing, Events, Detailed Monitoring', 'channel': 'knowledgeindia - LearnCloud', 'length': '30:03', 'views': '96,891 views', 'why': 'Long, and it covers periods, statistics, detailed monitoring and pricing in one pass, which is unusual. Percentiles are mentioned rather than demonstrated, so read the page text for those.'},
 'Alarms: evaluation windows, missing data and misfires': {'id': 'lHWrAAzoxJA', 'title': 'AWS Cloudwatch Alarm Setup Tutorial | Step by Step', 'channel': 'Be A Better Dev', 'length': '16:54', 'views': '120,120 views', 'why': 'Builds an alarm field by field and shows the state changes, including the parts of the form that decide sensitivity.'},
 'Logs: groups, streams and metric filters': {'id': 'ZR6Pr9Kvv3E', 'title': 'Mastering Cloud Watch: Creating Metric Filters for Log Groups', 'channel': 'Education Nest', 'length': '13:26', 'views': '10,745 views', 'why': 'The metric filter flow end to end, from a pattern to a metric you can alarm on. Retention is a separate click and is covered in the page text.'},
 'Logs Insights: querying instead of scrolling': {'id': 'dDib34ePlGU', 'title': 'The Only AWS CloudWatch Logs Guide You Need', 'channel': 'Alex Rusin', 'length': '8:18', 'views': '12,438 views', 'why': 'Covers the query language with real examples, including stats and filter, which is the part that replaces scrolling.'},
 'Dashboards that answer a question': {'id': '5QK3FB1EsV0', 'title': 'How To Create a CloudWatch Dashboard | Step by Step Walkthrough', 'channel': 'Be A Better Dev', 'length': '20:35', 'views': '75,209 views', 'why': 'Builds a dashboard from scratch, which is useful for the mechanics. The judgement about what belongs on it is the page text, not the video.'},
 'The agent, detailed monitoring and the gaps in default metrics': {'id': 'OphBekkv7Fo', 'title': 'Monitor Disk & Memory Utilisation of AWS EC2 Using CloudWatch Agent', 'channel': 'Tech With Yeshwanth', 'length': '25:17', 'views': '24,501 views', 'why': 'Installs the agent and gets memory and disk metrics out of an instance, which is the exact gap the default hypervisor metrics leave.'},
 'Composite alarms, alarm fatigue and the bill': {'id': 'oBexFXbW3a8', 'title': 'AWS Cloudwatch Composite Alarms Introduction (Part 1)', 'channel': 'Be A Better Dev', 'length': '9:16', 'views': '9,209 views', 'why': 'Explains composite alarm rules with AND and OR examples. Alarm fatigue and the cost model are judgement calls and live in the page text.'},
}
