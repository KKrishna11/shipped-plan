# -*- coding: utf-8 -*-
"""Deep page: AWS Lambda."""

from diagrams import chain, steps

PAGE = {
 "title": "AWS Lambda",
 "standfirst": "Lambda runs a function when something happens, for as long as it takes and no longer, and bills you for the milliseconds. That is the whole offer, and the design work is in everything it implies: a cold start on the first request, no state between invocations, a timeout that kills work mid flight, and a bill that punishes the memory you forgot to tune. The queue is the part you still own, which is why the retry policy and the DLQ are the design.",
 "what": {
  "plain": "AWS Lambda runs your code in response to an event without a server you manage. You upload a function, choose a runtime and a memory size, and connect it to a trigger: an HTTP request through API Gateway or a function URL, a message on a queue, an object landing in a bucket, a schedule. AWS starts an execution environment, runs your handler with the event, and stops billing when it returns. Each environment can be reused, but you cannot rely on it, so the function has to be stateless and finish inside its timeout. The unit of deployment is a function, and the unit of failure is an invocation.",
  "picture": "Think of a taxi rank rather than a car you own. You do not pay while you wait, a car arrives when you call, and the ride ends when you arrive. But the car may be cold, the driver may need a minute to find the address, and if the trip is longer than the meter allows you are dropped at the side of the road. Lambda is that rank, and the timeout is the meter. The rank is cheap when it is quiet and expensive when it is busy.",
  "aside": "The three constraints worth memorising before any design: fifteen minutes is the maximum run, an invocation has a bounded payload, and two invocations may run in different environments with nothing shared between them. Design inside those three and the rest is ordinary code. The tell is a graph that is flat and high all day. A function is a contract with a trigger, and the trigger is where the retry policy lives.",
 },
 "why": {
  "problem": "Most code runs on a server that is busy for a fraction of the day and paid for all of it, with an operating system to patch and a capacity decision to get wrong in both directions. A queue of work that arrives in bursts makes that worse: either you provision for the peak and waste the rest, or you provision for the average and drop the peak. The duplicate was not a bug in the retry, it was a missing idempotency key at the effect. Functions as a service answer the idle cost and hand you a new set of constraints.",
  "before": "Before functions as a service, the answer was an autoscaling group of workers with a queue in front, which works well and needs someone to own the AMI, the scaling policy, the deploys and the idle capacity. Lambda moves all of that to the platform and keeps the queue, which is why the queue is still the part you design. What survives the move is the queue and the retry policy.",
  "aside": "The failure mode to name: using a function where a small always on service belongs. A high and steady request rate pays for cold starts and per request overhead that a container would not charge. Provisioned concurrency is a latency purchase, not a throughput one, and it is billed either way.",
 },
 "concepts": [
  {"name": "What Lambda is and what it changes",
   "body": "Lambda is a compute service with an event shaped interface: something invokes your function with a JSON payload, your handler returns or throws, and the platform records the result. What changes compared to a server is the unit of ownership. There is no host to patch, no port to listen on unless you choose a function URL, and no long lived process to keep warm on purpose. What does not change is everything about your code: it still has to be correct, it still has to be fast, and it still has to deal with the network failing. The three things that are genuinely new are the cold start, which is the cost of an environment that did not exist a moment ago, the concurrency model, which is many isolated environments rather than one process, and the timeout, which ends an invocation whether or not the work is done. The mental model that makes it click: a function is an event handler that happens to run on somebody else's computer, and the computer may not exist yet.",
   "code": r"""# the whole contract: an event in, a return or an exception out
def handler(event, context):
    order_id = event["detail"]["order_id"]
    result = process(order_id)
    return {"status": "ok", "order_id": order_id}

# what the platform gives you
# context.function_name, context.memory_limit_in_mb
# context.get_remaining_time_in_millis()
# an environment per concurrent invocation, reused if it can be
# a hard stop at the configured timeout""",
   "lang": "python"},
  {"name": "The handler, the event and the context",
   "body": "The event is whatever invoked you and its shape is defined by the source: an API Gateway proxy event carries headers, path and body as strings, an SQS record carries a body that is itself usually JSON, an S3 notification carries a bucket and a key. Most Lambda bugs at the start are a misread event shape, so log the event once and read the documentation for that source rather than guessing. The context object carries the function name, the memory limit, the request id and, most usefully, the remaining time, which is how a function stops starting work it cannot finish. The return value matters too: for a synchronous invocation it becomes the response, and for an event source mapping it is usually ignored, which is why partial batch failures need an explicit signal rather than a return value. Log the event once in development for every new trigger, because the shape is defined by the source and guessing it is the most common first hour.",
   "code": r"""def handler(event, context):
    # the request id is the correlation id for everything downstream
    rid = context.aws_request_id
    budget_ms = context.get_remaining_time_in_millis()

    # stop starting work you cannot finish
    if budget_ms < 2000:
        raise TimeoutError("not enough time left to call the payment provider")

    for record in event.get("Records", []):
        body = json.loads(record["body"])     # SQS body is a string, not an object
        process(body, request_id=rid)""",
   "lang": "python"},
  {"name": "Cold starts and what actually helps",
   "body": "A cold start is the time between an invocation arriving and your handler running when no warm environment is available: the platform has to find capacity, create the sandbox, download the code, start the runtime and run your initialisation. It is tens of milliseconds for a small Node or Python function and can be seconds for a JVM function with a large classpath, and it appears at the worst time, which is the first request after a quiet period or a scale out. What actually helps, in order: less code and fewer dependencies at init, lazy initialisation of clients you may not need, provisioned concurrency where a latency target demands it, and SnapStart for JVM functions. What does not help as much as people hope: a smaller memory setting, which usually slows the function down, and a scheduled ping, which keeps one environment warm while the other nine stay cold. The cheapest cold start is the one you do not pay for, and that is a package size decision more often than a configuration one.",
   "code": r"""# initialise outside the handler: the platform reuses the environment
client = boto3.client("dynamodb")          # module level, once per environment

def handler(event, context):
    # not here: a new client per invocation adds latency to every call
    return client.get_item(TableName="orders", Key={"pk": {"S": event["id"]}})

# provisioned concurrency: pay to have environments ready
aws lambda put-provisioned-concurrency-config \
  --function-name orders-api --qualifier live --provisioned-concurrent-executions 20

# and the measurement that tells you whether any of it mattered
# CloudWatch: Duration p99 with and without, and Init Duration for the cold ones""",
   "lang": "python"},
  {"name": "Concurrency: reserved, provisioned and throttling",
   "body": "Concurrency is the number of invocations running at once, and every invocation gets its own environment, which is why a function can scale in a way a single process cannot. The account has a default regional quota, and each function can be capped with reserved concurrency, which is both a ceiling for that function and a guarantee that the rest of the account cannot eat it. Provisioned concurrency is the opposite purchase: environments kept initialised so a request never pays the cold start. When the limit is reached, the behaviour depends on the source. Synchronous callers get a throttle error and it is the caller's problem; asynchronous invocations and queue sources retry, which is how a throttle becomes a backlog and then a longer backlog. The practical rule is that a function calling another function synchronously in a fan out pattern should be designed so the second one has reserved capacity, or the first one will throttle the second at the worst moment. Reserved concurrency is the setting that stops one function from starving the rest of the account, and it is worth setting before an incident rather than after.",
   "code": r"""# a ceiling that also guarantees capacity for this function
aws lambda put-function-concurrency --function-name orders-api --reserved-concurrent-executions 200

# provisioned concurrency on the alias that serves traffic
aws lambda put-provisioned-concurrency-config \
  --function-name orders-api --qualifier live --provisioned-concurrent-executions 50

# the signals
# Throttles > 0 on the function
# ConcurrentExecutions at the reserved limit
# for a queue source: ApproximateAgeOfOldestMessage climbing""",
   "lang": "bash"},
 ],
}

MORE = [
  {"name": "Timeouts, retries and idempotency",
   "body": "A timeout is a hard stop: the platform ends the invocation at the configured number of seconds, the caller sees an error, and any work in flight is gone. That makes the timeout a design parameter rather than a safety net, and it should be set from the work the function actually does, not left at the default. Retries depend on the source. A synchronous call is not retried by the platform, so the caller decides. An asynchronous invocation is retried twice with a delay, and a queue or stream source retries according to its own policy, which means the same event can arrive more than once. The only way that is safe is idempotency: the function records that it has handled an event id before doing the work, in the same place it writes the result, so a duplicate becomes a no-op rather than a second charge. Everything else about retries is a matter of taste; this is not. Idempotency is the price of at least once delivery, and it is cheaper to build on the first day than to retrofit after a double charge.",
   "code": r"""def handler(event, context):
    event_id = event["Records"][0]["messageId"]
    # conditional put: the second attempt fails and is treated as done
    try:
        table.put_item(
            Item={"pk": f"EVENT#{event_id}", "sk": "DONE", "at": now()},
            ConditionExpression="attribute_not_exists(pk)")
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return {"status": "already handled"}
    do_the_work(event)
    return {"status": "ok"}

# async invocations retry twice by default; a DLQ or a destination catches the rest
aws lambda put-function-event-invoke-config --function-name orders-worker \
  --maximum-retry-attempts 2 --destination-config \
  '{"OnFailure":{"Destination":"arn:aws:sqs:ap-south-1:123456789012:orders-dlq"}}'""",
   "lang": "python"},
  {"name": "Event sources and the event source mapping",
   "body": "Some triggers invoke the function directly and some go through an event source mapping, which is the piece that polls on your behalf. For SQS the mapping reads a batch of messages, invokes the function with them, and deletes them only when the invocation succeeds, so a failure returns the whole batch to the queue and a poison message can cycle forever without a redrive policy. For streams such as DynamoDB or Kinesis the mapping reads a shard in order and stops on failure to preserve ordering, which means one bad record blocks its shard until it is dealt with. Both can report partial batch failures, which is the setting that stops one bad message from redoing the whole batch, and both need the queue's visibility timeout to be longer than the function's timeout or the same message will be delivered again while the first attempt is still running. The mapping is where the retry policy actually lives, so read it before you debug a duplicate rather than after.",
   "code": r"""aws lambda create-event-source-mapping \
  --function-name orders-worker \
  --event-source-arn arn:aws:sqs:ap-south-1:123456789012:orders \
  --batch-size 10 --maximum-batching-window-in-seconds 5 \
  --function-response-types ReportBatchItemFailures

def handler(event, context):
    failures = []
    for record in event["Records"]:
        try:
            process(record)
        except Exception:
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}   # only the bad ones are retried

# SQS: set visibility timeout longer than the function timeout
# streams: one bad record blocks its shard, so handle it or send it aside""",
   "lang": "python"},
  {"name": "Packaging, layers and the deployment shape",
   "body": "A deployment package is your code plus its dependencies, zipped, with limits that shape how you build: the archive is small, the unzipped size larger, and a container image is the way past both when the dependencies are heavy. Layers exist to share dependencies between functions, and they are useful and overused: a layer is a versioned artifact with its own lifecycle, so a shared layer couples the functions that use it to its release schedule, which is the same trade as a shared library anywhere else. The parts that decide whether a deploy is safe are the alias and the version: publish an immutable version, point an alias at it, and move the alias for a deploy or a rollback, so the traffic shift is one operation rather than a code change. Environment variables and secrets come from configuration, and secrets come from a secrets service rather than a plain variable. A version and an alias turn a deploy into a traffic decision, which is the difference between a rollback and a rebuild.",
   "code": r"""# publish a version, move the alias, roll back by moving it back
aws lambda publish-version --function-name orders-api
aws lambda update-alias --function-name orders-api --name live \
  --function-version 42 --routing-config AdditionalVersionWeights={"41"=0.1}

# secrets at runtime, not in the environment
secret = json.loads(boto3.client("secretsmanager").get_secret_value(
    SecretId="prod/orders/db")["SecretString"])

# package: code plus dependencies, and the size limits are the design constraint
# zip 50 MB, unzipped 250 MB, container image 10 GB""",
   "lang": "bash"},
  {"name": "Cost: memory, duration and the free tier",
   "body": "The bill is requests plus gigabytes per second, so the two numbers you control are the memory setting and the duration. Memory sets both the price per millisecond and, indirectly, the speed, which produces a non obvious optimum: a function that runs twice as fast at twice the memory costs the same per invocation and finishes sooner, and sometimes a larger memory is cheaper because it finishes in less than half the time. The levers, in order of effect: fix the code that waits on the network without needing to, right size the memory by measuring duration at several settings, keep the initialisation cheap because it is billed, and avoid an architecture where one function calls three others synchronously and pays four times for one request. The free tier covers a generous number of requests and gigabyte seconds, which is why a small project can run for nothing and a busy one can surprise you in a single afternoon. The bill rewards the same things a good design rewards: less waiting, less work, fewer hops.",
   "code": r"""# cost = requests x price + (memory GB x duration seconds) x price
# 512 MB for 200 ms, one million invocations a month:
# 1,000,000 x 0.2s x 0.5 GB = 100,000 GB-seconds

# the experiment that finds the knee
for mb in (256, 512, 1024, 2048):
    run_benchmark(memory=mb)   # record duration p50 and p99 and cost per 1M

# the levers, in order
# 1. remove waits the request does not need
# 2. right size memory from measurements
# 3. keep init small, it is billed
# 4. do not chain four synchronous functions for one request""",
   "lang": "python"},
]

PAGE["concepts"].extend(MORE)

PAGE["worked"] = [
 {"title": "The function that processed the same order twice",
  "problem": "A worker charged customers twice for a small number of orders. The queue delivered an event, the function timed out after calling the payment provider, the platform retried, and the second attempt charged again. Three seconds of init is a package and dependency decision, not a platform one.",
  "steps": [
   {"text": "Confirm the mechanism in the logs by correlating the request ids and the message id.",
    "code": r"""# one messageId, two invocations, both reaching the provider
grep <messageId> /aws/lambda/orders-worker | jq '.message'"""},
   {"text": "Make the effect idempotent at the point of the write, not in a cache that may be cold.",
    "code": r"""table.put_item(
    Item={"pk": f"CHARGE#{order_id}", "sk": "DONE"},
    ConditionExpression="attribute_not_exists(pk)")
# the second attempt fails here, before the provider is called"""},
   {"text": "Set the timeout from the work, and check the remaining time before starting a call that cannot finish.",
    "code": r"""if context.get_remaining_time_in_millis() < 5000:
    raise TimeoutError("not enough time for the payment call")
# timeout configured at 10s, provider p99 at 2s"""},
   {"text": "Send poison messages aside so a failing event does not cycle forever.",
    "code": r"""# SQS redrive policy: maxReceiveCount 3 -> DLQ
# plus a destination on the async invocation for anything else"""},
  ],
  "final": "At least once delivery is the guarantee, so a duplicate is normal and the function has to make it harmless. The conditional write at the effect is the only place that works, because it is the same transaction as the result. The pattern is the same in every queue driven system: a durable record of what was done, written before the effect."},
 {"title": "The API that was slow for the first user every morning",
  "problem": "A checkout endpoint on Lambda took 4.2 seconds for the first request after a quiet period and 180 milliseconds after that. The p99 was fine and the complaints were all from early morning users. The ceiling was chosen, and the work was slow, and both had to change.",
  "steps": [
   {"text": "Separate init from duration in the logs, because only one of them is the cold start.",
    "code": r"""# REPORT RequestId: ... Init Duration: 3120.11 ms Duration: 190.44 ms"""},
   {"text": "Move what does not need to be in the handler out of it, and stop importing what you never use.",
    "code": r"""client = boto3.client("dynamodb")   # module level
# remove a heavy SDK import used by one rare branch; import it lazily"""},
   {"text": "Measure again, then buy provisioned concurrency only for the traffic that needs it, on an alias.",
    "code": r"""aws lambda put-provisioned-concurrency-config \
  --function-name checkout --qualifier live --provisioned-concurrent-executions 10"""},
   {"text": "Check the cost of the fix against the latency target, because provisioned concurrency is billed whether it runs or not.",
    "code": r"""# 10 environments x 730 hours: a fixed monthly line
# compare with the conversion lost per slow first request"""},
  ],
  "final": "The cold start was three seconds of initialisation and the fix was mostly deleting work from init. Provisioned concurrency is the last lever, not the first, and it is a fixed cost that only a latency target can justify. Measure first, buy capacity second, and keep the measurement so the next person can see why the fixed cost exists."},
 {"title": "The queue that grew all weekend",
  "problem": "A worker behind SQS fell behind on Saturday and the backlog was a hundred thousand messages by Monday. The function was fast, the concurrency was at its reserved limit of fifty, and nothing had alerted. A deploy without a version is a deploy with no history.",
  "steps": [
   {"text": "Read the two numbers together: concurrency at the ceiling and the age of the oldest message climbing.",
    "code": r"""# ConcurrentExecutions = 50 (the reserved limit)
# ApproximateAgeOfOldestMessage = 6 hours and rising"""},
   {"text": "Decide whether the limit or the work is wrong, because raising concurrency on slow work only moves the ceiling.",
    "code": r"""# Duration p50 1.2s, p99 9.8s on a 10s timeout -> the work is the problem
# 50 concurrent x 1/1.2s = ~41 messages a second; the queue arrived at 120/s"""},
   {"text": "Fix the slow path, then raise the reserved concurrency to the throughput the queue needs.",
    "code": r"""# batch the per message database call into one batch write
aws lambda put-function-concurrency --function-name orders-worker \
  --reserved-concurrent-executions 300"""},
   {"text": "Alert on the queue, not on the function, because the queue is what the user experiences.",
    "code": r"""# alarm: ApproximateAgeOfOldestMessage > 300 for 5 minutes
# alarm: ApproximateNumberOfMessagesVisible > 10000"""},
  ],
  "final": "Concurrency is throughput only when the function is fast, and a reserved limit is a ceiling you chose. The queue's age is the symptom that matters, and it belongs on a dashboard before a customer finds it. Throughput is concurrency multiplied by the inverse of duration, and only one of those is a setting."},
 {"title": "The function that could not be rolled back",
  "problem": "A deploy broke a handler in production and the rollback meant re-uploading the previous zip by hand, because the pipeline deployed to the function directly and there was no version to go back to.",
  "steps": [
   {"text": "Look at what the alias points at, which is the thing traffic follows.",
    "code": r"""aws lambda get-alias --function-name orders-api --name live
# FunctionVersion: 42   (a number, or $LATEST which is not a version)"""},
   {"text": "Publish immutable versions from the pipeline, and move the alias rather than overwriting the code.",
    "code": r"""VERSION=$(aws lambda publish-version --function-name orders-api \
  --query Version --output text)
aws lambda update-alias --function-name orders-api --name live --function-version $VERSION"""},
   {"text": "Roll back by moving the alias to the previous version, which is one call and no build.",
    "code": r"""aws lambda update-alias --function-name orders-api --name live --function-version 42"""},
   {"text": "Shift traffic gradually for the risky changes, so a bad version sees a fraction of the requests first.",
    "code": r"""aws lambda update-alias --function-name orders-api --name live \
  --function-version $VERSION \
  --routing-config AdditionalVersionWeights={"42"=0.1}"""},
  ],
  "final": "Deploying to a function without versions is deploying to a moving target: there is nothing to go back to and the code is whatever was uploaded last. A published version plus an alias makes deploy and rollback the same single operation. Versions and aliases are the smallest change that turns deployment into something you can undo."},
]

PAGE["mistakes"] = [
 {"title": "Treating the environment as state",
  "wrong": r"""cache = {}
def handler(event, context):
    cache[event["id"]] = True      # survives, sometimes, on some environments""",
  "right": r"""# externalise state to a store, keep the environment for clients only
table.put_item(Item={"pk": event["id"]})""",
  "why": "An environment may be reused, and you cannot know for how long or by which invocation. State in a module level variable works in testing, fails intermittently in production and is impossible to reproduce. Clients and connection pools at module level are the exception, because they are recreated safely. The environment is a cache, not a store, and treating it as a store is how a bug becomes unreproducible."},
 {"title": "Leaving the timeout at the default",
  "wrong": r"""# timeout 3 seconds, the function calls a provider whose p99 is 2.5 seconds""",
  "right": r"""# timeout from the work, with a budget check before the slow call""",
  "why": "A timeout that is too short kills work mid flight and turns a slow dependency into a duplicate charge after the retry. A timeout that is too long holds concurrency and hides the failure. Set it from the measured p99 with headroom, and check the remaining time before starting a call that cannot finish. Both directions of the mistake cost money, and the timeout is the one number that decides which one you get."},
 {"title": "Making the queue visibility timeout shorter than the function",
  "wrong": r"""# SQS visibility timeout 30s, function timeout 60s""",
  "right": r"""# visibility timeout longer than the function timeout, with a margin""",
  "why": "A message becomes visible again while the first invocation is still running, so a second worker picks it up and the work happens twice. It looks like random duplication and it is arithmetic: the queue has no idea the function is still going. It is the most common cause of mystery duplicates in a queue driven system, and it is pure arithmetic."},
 {"title": "Ignoring partial batch failures",
  "wrong": r"""# one bad message in a batch of ten fails all ten, forever""",
  "right": r"""return {"batchItemFailures": [{"itemIdentifier": r["messageId"]} for r in failed]}""",
  "why": "Without a partial failure response the whole batch is retried, so nine good messages are redone for every bad one, and a poison message can cycle indefinitely. The response type is one setting and one return shape. One setting and one return shape separate a healthy queue from a poison message loop."},
 {"title": "Choosing memory by the smallest number on the price list",
  "wrong": r"""# 128 MB because it is the cheapest per millisecond""",
  "right": r"""# measure duration at 512, 1024, 2048 and pick the cheapest per invocation""",
  "why": "Memory sets the CPU share as well as the price, so a smaller setting often runs long enough to cost more and to hit the timeout. The cheapest configuration is found by measurement, and it is rarely the minimum. The knee in the cost curve is measurable in an afternoon, and it is almost never the minimum."},
]

PAGE["interview"] = [
 {"q": "What is a cold start and why does it happen?",
  "a": "It is the time between an invocation arriving and the handler running when no warm environment exists: capacity allocation, sandbox creation, code download, runtime start and your initialisation. It happens on the first request after a quiet period and during a scale out, and its length is dominated by your package size and init work. That is the whole shape of it. That is the short version; the rest is measurement."},
 {"q": "How do you reduce cold starts?",
  "a": "Smaller packages, fewer dependencies, lazy initialisation of anything not needed on every call, and moving clients to module level so they are created once per environment. When a latency target demands more, provisioned concurrency keeps environments ready, and SnapStart helps JVM functions. A scheduled ping only warms one environment. Measure before you buy. That is the short version; the rest is measurement."},
 {"q": "Explain concurrency, reserved concurrency and provisioned concurrency.",
  "a": "Concurrency is how many invocations run at once, each in its own environment. Reserved concurrency caps a function and guarantees that capacity to it, away from the rest of the account. Provisioned concurrency keeps a number of environments initialised so requests do not pay a cold start, and it is billed whether it is used or not. The source decides. That is the short version; the rest is measurement."},
 {"q": "What happens when a function is throttled?",
  "a": "It depends on the source. A synchronous caller gets an error and decides. An asynchronous invocation is retried by the platform and then sent to a destination or DLQ. A queue or stream source keeps the messages and the backlog grows, which is why the age of the oldest message is the metric that matters. Durability is not a cache. That is the short version; the rest is measurement."},
 {"q": "How do you make a Lambda function idempotent?",
  "a": "Record the event id with a conditional write in the same store as the result, so a second attempt fails before doing the work. That is stronger than a cache because it is durable and transactional with the effect, and it is the only thing that makes at least once delivery safe. Set it from the work. That is the short version; the rest is measurement."},
 {"q": "What is the maximum runtime and why does it matter?",
  "a": "Fifteen minutes, and it matters because it turns long jobs into a different design: split the work, use a step function or a queue, or move it to a container or a batch job. A function that needs more than the limit is a signal that the unit of work is wrong. Fifteen minutes is a design constraint. That is the short version; the rest is measurement."},
 {"q": "Synchronous or asynchronous invocation?",
  "a": "Synchronous when a caller waits for the answer, such as an HTTP request, and the caller owns the retry and the error. Asynchronous when the work can happen later, where the platform queues the event and retries twice, and a destination catches failures. The choice decides who is responsible for a duplicate. The source owns the retry."},
 {"q": "How does the event source mapping differ from a direct trigger?",
  "a": "The mapping polls the source for you: it reads a batch, invokes the function and only commits when the invocation succeeds. That is why a failure returns the batch to the queue, why a stream shard stops on a bad record to preserve order, and why the visibility timeout and the batch size are part of the design. The mapping is the retry policy."},
 {"q": "How would you debug a function that times out intermittently?",
  "a": "Look at duration percentiles against the timeout, then at what happens near the end: a call without its own timeout, a retry loop, a cold start plus a slow dependency. Structured logs with the request id, and X-Ray or a trace, show which call consumed the budget. The fix is usually a client timeout plus a check on the remaining time. Look at the budget first."},
 {"q": "When would you not use Lambda?",
  "a": "For a high and steady request rate where a container is cheaper per request, for work longer than fifteen minutes, for anything needing a long lived connection or a local disk it can rely on, and for latency sensitive paths where a cold start is unacceptable and provisioned concurrency is too expensive. Steady load is a container."},
]

PAGE["practice"] = [
 {"task": "Build a queue driven worker with a conditional write for idempotency, a partial batch failure response and a DLQ.",
  "good": "A duplicated message changes nothing, one bad message does not replay the batch, and a poison message ends up in the DLQ instead of cycling. That one sentence decides most architecture arguments about serverless before anyone draws a diagram. Write the before and after numbers down so the next person inherits evidence."},
 {"task": "Measure one function at four memory settings and plot duration against cost per million invocations.",
  "good": "You can name the knee in the curve and explain why the cheapest per millisecond is not the cheapest per invocation. The bill is the honest feedback loop: it charges for waiting, so it rewards removing the waiting. Write the before and after numbers down so the next person inherits evidence."},
 {"task": "Deploy with a published version and an alias, shift ten percent of traffic to a new version, then roll back with one call.",
  "good": "The rollback is an alias update rather than a build, and the traffic shift is visible in the logs before it is full. A function that needs a shared mutable cache is asking for a different service, and it is cheaper to admit that early. Write the before and after numbers down so the next person inherits evidence."},
]

PAGE["next"] = [
 ["S3", "s3"],
 ["Microservices", "microservices"],
 ["EC2", "ec2"],
]

COMPANY = [
 {"title": "A retail platform's order pipeline",
  "context": "A retailer processes order events with Lambda workers behind SQS, an API on API Gateway for checkout, and a scheduled function for reconciliation, at a few hundred orders a minute at peak.",
  "flow": [
   "Checkout calls a synchronous function through API Gateway",
   "The order event goes to SQS, and a worker function consumes it in batches",
   "Each worker records the event id before the effect, so a retry is a no-op",
   "Failures land in a DLQ, and a scheduled function reconciles orders without a payment"],
  "failures": [
   {"what": "A handful of customers were charged twice.",
    "why": "The worker timed out after calling the payment provider, the platform retried, and nothing deduplicated the charge.",
    "fix": "A conditional write on the charge key before the provider call, and the timeout set from the provider's measured p99."},
   {"what": "The queue backlog reached a hundred thousand over a weekend.",
    "why": "Reserved concurrency was fifty, the worker took 1.2 seconds per message, and nothing alerted on the queue.",
    "fix": "The per message database call became a batch write, reserved concurrency went to three hundred, and the alarm moved to the age of the oldest message."},
   {"what": "Checkout took four seconds for the first customer every morning.",
    "why": "Three seconds of initialisation in a large package, paid on the first cold start of the day.",
    "fix": "Dependencies trimmed and clients moved to module level, then provisioned concurrency on the live alias for the small fixed cost."},
  ],
  "question": "Which of these functions would be cheaper and simpler as a small always on container?"},
 {"title": "A media company's upload pipeline",
  "context": "A media company transcodes uploaded video with Lambda triggered by S3 events, with a container image function for the encoder and a queue to absorb the bursts.",
  "flow": [
   "The browser uploads directly to S3 with a presigned URL",
   "An S3 notification places a job on SQS",
   "A container image function transcodes and writes renditions to a versioned prefix",
   "A reconciliation function finds uploads with no rendition and retries them"],
  "failures": [
   {"what": "Some uploads were never transcoded.",
    "why": "The S3 notification was configured on the wrong prefix, and nothing compared uploads against renditions.",
    "fix": "A scheduled reconciliation function, and an alarm on the count of uploads without a rendition."},
   {"what": "A poison file cycled through the queue for a day.",
    "why": "The event source mapping retried the batch indefinitely, and the visibility timeout was shorter than the function's runtime.",
    "fix": "A redrive policy with a maximum receive count, partial batch failures, and a visibility timeout longer than the timeout."},
   {"what": "Transcode cost doubled after a code change.",
    "why": "A new dependency added four seconds of initialisation to a function invoked thousands of times a day.",
    "fix": "The dependency was moved out of the hot path, and the init duration went back on the dashboard next to the cost."},
  ],
  "question": "What would tell you that an upload was accepted and never processed?"},
]

PROJECTS = [
 {"title": "An idempotent queue worker",
  "brief": "Consume a queue with a Lambda function that survives duplicates, reports partial batch failures and sends poison messages to a DLQ.",
  "time": "",
  "stack": "Lambda, SQS, conditional writes, DLQ",
  "steps": ["Create the queue, the DLQ and the redrive policy",
            "Write the event id with a conditional put before the effect",
            "Return batch item failures for only the bad records",
            "Set the visibility timeout longer than the function timeout"],
  "done": ["A duplicate message changes nothing",
           "One bad message does not replay the batch",
           "A poison message ends up in the DLQ"],
  "learn": ""},
 {"title": "A cold start you measured",
  "brief": "Take a function with a slow first invocation, separate init from duration, and fix it in order of cost.",
  "time": "",
  "stack": "CloudWatch, package size, provisioned concurrency",
  "steps": ["Read Init Duration from the logs",
            "Trim dependencies and move clients to module level",
            "Re-measure, then decide whether provisioned concurrency is justified",
            "Compare the fixed cost with the latency it buys"],
  "done": ["Init duration is a number you can quote",
           "The first request after a quiet period is inside the target",
           "The fix has a cost you can defend"],
  "learn": ""},
 {"title": "A deploy with a rollback",
  "brief": "Publish versions, deploy through an alias, shift traffic gradually and roll back with one call.",
  "time": "",
  "stack": "Lambda versions, aliases, weighted routing",
  "steps": ["Publish a version from the pipeline",
            "Point an alias at it",
            "Shift ten percent of traffic to a new version",
            "Roll back by moving the alias"],
  "done": ["Rollback is one API call",
           "A bad version sees a fraction of traffic first",
           "The pipeline never deploys to the function directly"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "practical",
 "fundamentals", "system design", "practical", "debugging", "system design",
]

DIAGRAMS = {
 "concept": {
  "Cold starts and what actually helps": {
   "svg": chain([
    {"t": "Invocation", "s": "no warm environment", "f": "a ping to stay warm"},
    {"t": "Sandbox", "s": "created, code fetched", "f": "a huge package"},
    {"t": "Init", "s": "your module level code", "f": "work that belongs in the handler"},
    {"t": "Handler", "s": "the request", "f": "a latency target with no budget"},
   ]),
   "caption": "The cold start is paid before your handler runs, so the fix is in the package and the init code.",
   "steps": steps(
    ("Arrive", "the request", "an invocation", "no capacity for a burst"),
    ("Create", "the environment", "a sandbox", "a package too large to fetch quickly"),
    ("Initialise", "module level code", "clients ready", "heavy work at import"),
    ("Run", "the handler", "the response", "a latency target missed on the first call"),
   ),
  },
  "Event sources and the event source mapping": {
   "svg": chain([
    {"t": "Source", "s": "a queue or a stream", "f": "no redrive policy"},
    {"t": "Mapping", "s": "polls a batch", "f": "visibility timeout too short"},
    {"t": "Function", "s": "processes the batch", "f": "one bad record fails all"},
    {"t": "Commit", "s": "deletes what succeeded", "f": "partial failures ignored"},
   ]),
   "caption": "The mapping is the retry policy, so the queue and the function have to agree on time and on failure.",
   "steps": steps(
    ("Queue", "the source", "messages waiting", "no DLQ for poison"),
    ("Poll", "the mapping", "a batch of records", "a batch larger than the timeout allows"),
    ("Process", "the function", "results per record", "the whole batch retried"),
    ("Commit", "the mapping", "only the good ones removed", "a bad record cycling forever"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What Lambda is and what it changes": {
  "id": "eOBq__h4OJ4",
  "title": "Introduction to AWS Lambda - Serverless Compute on Amazon Web Services",
  "channel": "Amazon Web Services",
  "length": "3:01",
  "views": "766,086",
  "why": "Three minutes from AWS on the idea itself, from before the console became what it is now. Useful for the mental model, not for the current interface.",
 },
 "The handler, the event and the context": {
  "id": "e1tkFsFOBHA",
  "title": "Create Your First AWS Lambda Function",
  "channel": "Tiny Technical Tutorials",
  "length": "15:56",
  "views": "144,132",
  "why": "A current walkthrough that shows the handler signature, the test event and the logs, which is exactly the first hour of confusion this concept covers. Recent enough that the console matches.",
 },
 "Cold starts and what actually helps": {
  "id": "BhQh9QZdiKQ",
  "title": "AWS Lambda Function Execution and Cold Start",
  "channel": "Be A Better Dev",
  "length": "13:16",
  "views": "27,177",
  "why": "Explains the execution environment lifecycle and where the cold start is actually spent, which is the part that decides whether provisioned concurrency is worth its price.",
 },
 "Concurrency: reserved, provisioned and throttling": {
  "id": "5XRBZNPy6Ng",
  "title": "AWS Lambda concurrency controls and quotas",
  "channel": "Serverless Land",
  "length": "2:26",
  "views": "6,595",
  "why": "Two and a half minutes from the serverless team that names each control and what it is for. The shortest useful thing in the pool on the distinction that people get wrong.",
 },
 "Timeouts, retries and idempotency": {
  "id": "12HgU5fuw5A",
  "title": "AWS Lambda Limits Explained (Timeout, Memory, Concurrency)",
  "channel": "Tech with Lian",
  "length": "5:02",
  "views": "734",
  "why": "A small channel, and the clearest short list of the hard limits that shape a design. Honest gap: nothing in the pool covers idempotency properly, so that part here comes from practice.",
 },
 "Event sources and the event source mapping": {
  "id": "RBsn88Lc6bY",
  "title": "AWS Lambda Event Source Mapping Explained | Kinesis, SQS, DynamoDB & Kafka",
  "channel": "CloudWolf AWS",
  "length": "3:20",
  "views": "907",
  "why": "Three minutes that make the mapping concrete across four sources, which is the abstraction most people skip. New and accurate on the current console.",
 },
 "Packaging, layers and the deployment shape": {
  "id": "XFGSuj83wdc",
  "title": "AWS Lambda | Function URL | Environment Vars | Lambda Layers",
  "channel": "Rahul Wagh",
  "length": "44:30",
  "views": "159,268",
  "why": "Long, hands on, and it covers the packaging decisions in the console: layers, environment variables and a function URL. Watch the layers section if nothing else.",
 },
 "Cost: memory, duration and the free tier": {
  "id": "seaBeltaKhw",
  "title": "AWS Lambda Tutorial",
  "channel": "Stephane Maarek",
  "length": "9:21",
  "views": "312,839",
  "why": "A clear introduction that includes the pricing model, which most tutorials skip. Honest gap: it does not cover the memory versus duration trade off, so the experiment on this page is the better teacher for that.",
 },
}
