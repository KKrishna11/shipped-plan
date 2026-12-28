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
   'body': 'A metric is identified by a namespace, a name, and a set of dimensions, and the dimensions are the identity: CPUUtilization for an instance with InstanceId i-123 is a different series from the same metric for another instance. That is powerful and it is also the cost model, because every unique combination of dimension values is a separate metric you pay for. Putting a request id or a user id in a dimension is the classic mistake: cardinality explodes, the bill follows, and the graphs become useless because every series has one point.',
   'lang': 'bash',
   'code': """# A custom metric with low cardinality dimensions
aws cloudwatch put-metric-data --namespace Orders --metric-name CheckoutLatency \\
  --dimensions Service=checkout,Region=ap-south-1 --unit Milliseconds --value 412

# The rule: dimensions describe a group, never an individual request
# good:  Service, Endpoint, StatusClass, Environment
# bad:   RequestId, UserId, OrderId"""},
  {'name': 'Periods, statistics and what a datapoint means',
   'body': 'Every metric is aggregated over a period: one minute, five minutes, an hour. The statistic you ask for changes the meaning completely, and the one that matters for latency is a percentile rather than an average, because an average hides the slow tail that users feel. CloudWatch computes p99 from the values it received in the period, and for high resolution metrics you can get one-second granularity at a higher price. An alarm on Average CPU and an alarm on Maximum CPU are different alarms about different things, and choosing the wrong statistic is a silent source of both false alarms and missed ones.',
   'lang': 'bash',
   'code': """aws cloudwatch get-metric-statistics --namespace AWS/ApplicationELB \\
  --metric-name TargetResponseTime --dimensions Name=LoadBalancer,Value=app/abc/123 \\
  --start-time 2026-12-28T10:00:00Z --end-time 2026-12-28T11:00:00Z \\
  --period 60 --statistics Average --extended-statistics p99

# p99 at 60s shows the tail; Average at 300s hides it"""},
  {'name': 'Alarms: evaluation windows, missing data and misfires',
   'body': 'An alarm compares a statistic over a period against a threshold, for a number of consecutive periods, and changes state when the comparison holds. The parameters that decide whether it is useful are the period, the evaluation count, and what to do with missing data: treating missing as breaching fires alarms when a service stops reporting, and treating it as not breaching hides a dead service. An alarm that needs one period at one minute is fast and noisy; one that needs five of five at five minutes is slow and quiet. Most alarm tuning is choosing where on that line the service belongs.',
   'lang': 'bash',
   'code': """aws cloudwatch put-metric-alarm --alarm-name checkout-p99-high \\
  --namespace Orders --metric-name CheckoutLatency --statistic p99 --period 60 \\
  --evaluation-periods 3 --datapoints-to-alarm 2 --threshold 800 \\
  --comparison-operator GreaterThanThreshold \\
  --treat-missing-data notBreaching \\
  --alarm-actions arn:aws:sns:ap-south-1:123456789012:oncall"""},
  {'name': 'Logs: groups, streams and metric filters',
   'body': 'A log group is a collection with a retention policy, and inside it a stream is a sequence of events from one source, usually one instance or one container. A metric filter turns a pattern in the logs into a metric, which is how an application error becomes something you can alarm on. The pattern is matched against the raw event text, so a structured log line with a level field is much easier to filter than prose. Retention is per group and defaults to never expire, which is the quiet reason a logs bill grows every month.',
   'lang': 'bash',
   'code': """aws logs put-metric-filter --log-group-name /app/checkout \\
  --filter-name errors --filter-pattern '{ $.level = "error" }' \\
  --metric-transformations metricName=CheckoutErrors,metricNamespace=Orders,metricValue=1

aws logs put-retention-policy --log-group-name /app/checkout --retention-in-days 30"""},
  {'name': 'Logs Insights: querying instead of scrolling',
   'body': 'Logs Insights queries a log group over a time range with a small pipeline language: fields, filter, stats, sort, limit. It is the tool for the question "what was different about the failing requests", which scrolling cannot answer. The two queries worth memorising are a count by field to find the shape of the errors, and a percentile over a field to find the slow ones. It scans data, so the time range is both a cost and a speed decision, and a query over thirty days of a busy group will be slow and expensive.',
   'lang': 'sql',
   'code': """fields @timestamp, level, path, duration_ms, status
| filter level = "error"
| stats count() as errors by path
| sort errors desc
| limit 20

fields @timestamp, duration_ms
| filter path = "/checkout"
| stats pct(duration_ms, 99) as p99, avg(duration_ms) as avg by bin(5m)"""},
  {'name': 'Dashboards that answer a question',
   'body': 'A dashboard is a set of widgets over a time range, and the useful ones are organised around a question rather than around a resource list: is the service healthy, and if not, which layer. That means one row per user-facing signal, with the dependency signals below it, and the same time range across every widget so correlation is possible. A wall of per-instance CPU graphs answers nothing, because nobody can read forty lines, and a dashboard nobody opens during an incident is decoration that costs maintenance.',
   'lang': 'bash',
   'code': """# One row: what users feel. Below it: what it depends on.
# request rate, error rate, p99 latency  (per service, not per instance)
# then: queue depth, database connections, downstream error rate

aws cloudwatch put-dashboard --dashboard-name checkout --dashboard-body '{
  "widgets": [
    {"type": "metric", "width": 8, "properties": {"metrics": [
      ["Orders", "CheckoutLatency", "Service", "checkout", {"stat": "p99"}]]}}
  ]}'"""},
  {'name': 'The agent, detailed monitoring and the gaps in default metrics',
   'body': 'EC2 publishes basic metrics every five minutes, and enabling detailed monitoring brings that to one minute at a cost per instance. Neither tells you about memory, disk usage or the processes inside, because the hypervisor cannot see them; that needs the CloudWatch agent on the instance, which publishes those as custom metrics you pay for. For containers, the useful signals are the ones the orchestrator exports: task health, restart counts, and the load balancer target response time. Knowing which numbers exist for free and which cost money is most of the design decision.',
   'lang': 'json',
   'code': """{
  "metrics": {
    "namespace": "CWAgent",
    "metrics_collected": {
      "mem": {"measurement": ["mem_used_percent"]},
      "disk": {"measurement": ["used_percent"], "resources": ["/"]}
    }
  }
}"""},
  {'name': 'Composite alarms, alarm fatigue and the bill',
   'body': 'A composite alarm is an alarm whose condition is other alarms combined with AND, OR and NOT, which is how you say "page only if the service is failing and the load balancer agrees" instead of paging on each symptom. Alarm fatigue is the real failure of monitoring: once people acknowledge without reading, the alarms have negative value because they train everyone to ignore the channel. The other quiet failure is cost, which comes from three places: custom metrics at high cardinality, log ingestion and retention, and alarms themselves, each of which is cheap alone and expensive in hundreds.',
   'lang': 'bash',
   'code': """aws cloudwatch put-composite-alarm --alarm-name checkout-unhealthy \\
  --alarm-rule 'ALARM(checkout-p99-high) AND ALARM(checkout-errors-high)' \\
  --alarm-actions arn:aws:sns:ap-south-1:123456789012:oncall

# The review question: which alarms did we acknowledge without reading last month?"""},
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
