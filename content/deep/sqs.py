# -*- coding: utf-8 -*-
"""Deep page: AWS SQS."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS SQS',
 'standfirst': 'A queue where the message stays until someone deletes it, and the visibility timeout is the only thing stopping two workers doing the same job.',
 'what': {
  'plain': 'Amazon Simple Queue Service is a managed queue: producers send messages, consumers receive them, and a message is hidden for a visibility timeout while it is being worked on. If the consumer deletes it, it is gone; if the consumer fails or the timeout expires, it becomes visible again. Standard queues are at-least-once and unordered; FIFO queues deliver in order within a message group and deduplicate. Retention defaults to four days and can be extended, so a consumer that is down leaves a backlog rather than losing work, and a consumer that is broken for longer than the window loses it.',
  'picture': 'A worker receives a message, starts a two minute job, and the queue visibility timeout is thirty seconds. The message reappears, a second worker picks it up, and both send the same email. Nothing is broken in the code: the timeout was shorter than the work, and the queue did exactly what it promises.',
  'aside': 'The whole design is two numbers: how long the work takes, and how long the message stays hidden. Everything else, from duplicate side effects to a queue that looks empty while work is stuck, follows from those two.',
 },
 'why': {
  'problem': 'Work arrives faster than it can be done, or in bursts, and doing it inline makes the request slow and fragile. You want to accept the work, acknowledge it, and process it at a rate you control, with the work surviving a crash and a deploy.',
  'before': 'Before a managed queue, the usual approach was a jobs table in the database polled by a cron worker, with a status column and a locking scheme. It works, and you end up maintaining the locking, the retries and the cleanup yourself, usually badly.',
  'aside': 'What you accept: at-least-once delivery on standard queues, no ordering unless you pay for FIFO, and a message size limit that pushes large payloads to S3 with a pointer.',
 },
 'concepts': [
  {'name': 'Queues, messages and the visibility timeout',
   'body': 'Receiving a message does not remove it: it hides it for the visibility timeout. That is the mechanism that makes a queue reliable, and the source of its duplicates. If the consumer deletes the message before the timeout expires, it is gone; if it takes longer, the message becomes visible again and another consumer can receive it. So the timeout has to be longer than the p99 processing time, and the consumer has to extend it for work that genuinely takes longer.',
   'lang': 'python',
   'code': """import boto3, json
sqs = boto3.client("sqs", region_name="ap-south-1")
url = "https://sqs.ap-south-1.amazonaws.com/123456789012/emails"

msg = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=1,
                          VisibilityTimeout=120, WaitTimeSeconds=20)["Messages"][0]

try:
    handle(json.loads(msg["Body"]))          # must finish inside 120 seconds
    sqs.delete_message(QueueUrl=url, ReceiptHandle=msg["ReceiptHandle"])
except Exception:
    pass   # no delete: the message returns after the timeout, on purpose"""},
  {'name': 'Standard versus FIFO queues',
   'body': 'A standard queue gives high throughput with at-least-once delivery and best-effort ordering, which in practice means duplicates and out-of-order messages are normal. A FIFO queue guarantees order within a message group and deduplicates on a message deduplication id, at a lower throughput and with the group id as the unit of ordering. Choosing FIFO for a queue that does not need order buys a throughput ceiling for a guarantee nobody uses; choosing standard for a sequence of state changes buys duplicates and reordering in production.',
   'lang': 'python',
   'code': """# Standard: at least once, best effort order
std = sqs.create_queue(QueueName="emails")["QueueUrl"]

# FIFO: order per message group, deduplication within five minutes
fifo = sqs.create_queue(QueueName="payments.fifo", Attributes={
    "FifoQueue": "true",
    "ContentBasedDeduplication": "true",     # or supply a deduplication id
    "DeduplicationScope": "messageGroup",
})["QueueUrl"]

sqs.send_message(QueueUrl=fifo, MessageBody=json.dumps(txn),
                 MessageGroupId=f"account-{account_id}")"""},
  {'name': 'Long polling and the cost of empty receives',
   'body': 'A short poll returns immediately even when the queue is empty, so a worker that loops on it makes thousands of empty receive calls a minute, each billed, each a wasted API call. Long polling waits up to twenty seconds for a message to arrive and returns as soon as one does, which cuts empty receives to almost nothing and reduces latency at the same time. There is no reason to short poll a queue you control, and every reason not to.',
   'lang': 'python',
   'code': """# Long polling: wait up to 20s, return as soon as a message arrives
resp = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10,
                           WaitTimeSeconds=20, AttributeNames=["All"])

# Short polling in a loop: empty responses, billed, and more latency
while True:
    r = sqs.receive_message(QueueUrl=url)   # returns immediately when empty
    if "Messages" not in r:
        continue"""},
  {'name': 'Duplicates, idempotency and the delete that failed',
   'body': 'The message is deleted after the work, so a crash between the work and the delete produces a duplicate on redelivery. A network error on the delete itself does the same. Standard queues also duplicate occasionally with no failure at all. The only robust answer is an idempotent handler keyed on a business id or the message id, so a duplicate is a no-op. Trying to prevent duplicates instead of absorbing them is a fight against the delivery model. The check has to be in the same transaction as the effect, or two workers can pass it at the same time and both do the work.',
   'lang': 'python',
   'code': """def handle_once(msg):
    body = json.loads(msg["Body"])
    key = body.get("idempotency_key") or msg["MessageId"]
    with db.transaction():
        inserted = db.execute(
            "insert into processed (key) values (%s) on conflict do nothing returning key", (key,))
        if not inserted:
            return                       # already done: absorb the duplicate
        do_the_work(body)"""},
  {'name': 'Dead letter queues and maxReceiveCount',
   'body': 'A message that always fails will be received forever, consuming capacity and burying the real error in retries. A redrive policy moves it to a dead letter queue after maxReceiveCount receives, which turns an infinite loop into an inspectable failure. The DLQ needs its own alarm, because a DLQ nobody watches is a graveyard. And it needs a redrive path back, otherwise the only recovery is a script nobody wrote.',
   'lang': 'python',
   'code': """dlq = sqs.create_queue(QueueName="emails-dlq")["QueueUrl"]
dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]

sqs.set_queue_attributes(QueueUrl=url, Attributes={"RedrivePolicy": json.dumps({
    "deadLetterTargetArn": dlq_arn, "maxReceiveCount": "5"})})

# SQS can redrive them back once the bug is fixed, without a custom script
sqs.start_message_move_task(SourceArn=dlq_arn, DestinationArn=queue_arn,
                            MaxNumberOfMessagesPerSecond=10)"""},
  {'name': 'Scaling consumers and the concurrency trap',
   'body': 'Consumers scale by polling more, which is usually a Lambda event source mapping with a batch size and a concurrency limit, or a fixed set of workers on EC2. The trap is unbounded concurrency: a queue with a hundred thousand messages can invoke a hundred thousand Lambdas, which then exhaust a database connection pool or a downstream API rate limit. The concurrency limit is not about the queue, it is about protecting whatever the queue feeds.',
   'lang': 'python',
   'code': """# Lambda event source mapping: batch size and concurrency are the two dials
lambda_client.create_event_source_mapping(
    EventSourceArn=queue_arn, FunctionName="send-email",
    BatchSize=10, MaximumBatchingWindowInSeconds=5,
    ScalingConfig={"MaximumConcurrency": 20},   # protect the downstream
    FunctionResponseTypes=["ReportBatchItemFailures"],   # partial batch retry
)

# A partial failure returns only the failed item ids, so the batch is not redone
def handler(event, context):
    failed = []
    for record in event["Records"]:
        try: handle(record)
        except Exception: failed.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failed}"""},
  {'name': 'Delays, timers and scheduled work',
   'body': 'A message can be delayed before it becomes visible, up to fifteen minutes per message or a default delay on the queue. That is how you schedule a retry later, or a reminder, without a scheduler. Anything longer needs EventBridge Scheduler or a scheduled Lambda, because the delay limit is a hard ceiling. The trap is using a delay as a rate limiter: a queue full of delayed messages is not a schedule, it is a backlog with a timing assumption baked in.',
   'lang': 'python',
   'code': """# A delayed message: invisible for 900 seconds, then delivered
sqs.send_message(QueueUrl=url, MessageBody=json.dumps(job), DelaySeconds=900)

# Longer schedules belong to EventBridge Scheduler, not to a queue delay
scheduler.create_schedule(Name="nightly-report", ScheduleExpression="cron(0 2 * * ? *)",
    FlexibleTimeWindow={"Mode": "OFF"}, Target={"Arn": function_arn, "RoleArn": role_arn})"""},
  {'name': 'Cost, batching and the metrics that matter',
   'body': 'SQS bills per request, and a request can carry ten messages, so batching is a direct cost saving and also a throughput saving. On the consumer side the metrics that matter are ApproximateNumberOfMessagesVisible (backlog), ApproximateAgeOfOldestMessage (lag, the one that predicts a bad day), and the DLQ depth. On the producer side, a queue that never drains is not a queue problem: the consumers are too slow, or they are failing and retrying.',
   'lang': 'python',
   'code': """# Ten messages per request: a tenth of the requests, a tenth of the cost
sqs.send_message_batch(QueueUrl=url, Entries=[
    {"Id": str(i), "MessageBody": json.dumps(m)} for i, m in enumerate(batch[:10])
])

# The metrics worth alarming on
#   ApproximateAgeOfOldestMessage  -> how far behind the consumer is
#   ApproximateNumberOfMessagesVisible -> backlog size
#   ApproximateNumberOfMessagesNotVisible -> in-flight, stuck if it stays high
#   DLQ depth > 0                  -> work is failing permanently"""},
 ],
 'worked': [
  {'title': 'A queue that sent every email twice',
   'problem': 'An email worker took about ninety seconds on some messages. The queue visibility timeout was sixty seconds. A few hundred recipients got the same email twice, and the duplicate rate rose with load.',
   'steps': [
    {'text': 'Measure the p99 handling time, not the average.',
     'code': """-- p50 2s, p99 95s: the timeout was sized from the average"""},
    {'text': 'Raise the visibility timeout above the p99, per receive.',
     'code': """receive_message(..., VisibilityTimeout=300)"""},
    {'text': 'Make the handler idempotent anyway, because duplicates are the model, not the bug.',
     'code': """insert into processed (key) values (%s) on conflict do nothing"""},
    {'text': 'Add a heartbeat for the genuinely long jobs.',
     'code': """change_message_visibility(ReceiptHandle=h, VisibilityTimeout=300)   # mid-job"""}],
   'final': 'The timeout now exceeds the slowest legitimate job, the handler absorbs duplicates, and the metric that would have shown it (ApproximateAgeOfOldestMessage rising with in-flight messages) is on the dashboard.'},
  {'title': 'A backlog that was really a downstream limit',
   'problem': 'A queue grew to two million messages overnight. Scaling the consumers from ten to two hundred made it worse: the database connection pool was exhausted and every consumer slowed down.',
   'steps': [
    {'text': 'Look at the consumer latency and the downstream, not only the backlog.',
     'code': """-- p99 consumer time rose from 40ms to 4s after scaling"""},
    {'text': 'Cap concurrency at what the downstream can serve.',
     'code': """ScalingConfig={"MaximumConcurrency": 20}"""},
    {'text': 'Batch so each request does more with one connection.',
     'code': """BatchSize=10, MaximumBatchingWindowInSeconds=5"""},
    {'text': 'Drain with the cap and watch the oldest message age come down.',
     'code': """ApproximateAgeOfOldestMessage trending down"""}],
   'final': 'The queue was never the bottleneck. Concurrency has to be sized against what the consumer talks to, and batching is how you get more work through a fixed number of connections.'},
  {'title': 'A poison message that blocked a FIFO queue',
   'problem': 'A payments FIFO queue stopped processing for one account. Every other account was fine, and the failing message was retried forever.',
   'steps': [
    {'text': 'Find the group that is stuck by comparing the group id of in-flight messages.',
     'code': """-- message group account-991 stuck at attempt 200"""},
    {'text': 'Add a redrive policy so the message leaves after a bounded number of attempts.',
     'code': """RedrivePolicy={"deadLetterTargetArn": dlq, "maxReceiveCount": "5"}"""},
    {'text': 'Fix the bug, then redrive the DLQ back to the queue.',
     'code': """start_message_move_task(SourceArn=dlq, DestinationArn=queue)"""},
    {'text': 'Alarm on the DLQ so the next poison message is a page, not a mystery.',
     'code': """ApproximateNumberOfMessagesVisible on the DLQ > 0"""}],
   'final': 'A FIFO queue turns a poison message into a stalled group, so the redrive policy is what bounds the damage. The DLQ and its alarm are what turn it into a task.'},
  {'title': 'Cutting queue cost by batching',
   'problem': 'A producer sent about forty million messages a month, one API call each. The bill was large and the producer was rate limited during peaks.',
   'steps': [
    {'text': 'Batch up to ten messages per request and handle partial failures.',
     'code': """resp = sqs.send_message_batch(QueueUrl=url, Entries=entries)
failed = resp.get("Failed", [])   # retry only these"""},
    {'text': 'Switch consumers to long polling so empty receives stop costing money.',
     'code': """WaitTimeSeconds=20"""},
    {'text': 'Delete in batches as well.',
     'code': """sqs.delete_message_batch(QueueUrl=url, Entries=[...])"""},
    {'text': 'Compare requests per month before and after, and the bill.',
     'code': """-- 40M requests -> ~4.1M requests"""}],
   'final': 'Batching cut requests by roughly ten times, and long polling removed the empty receives. Both changes are in the client, not in the queue.'},
   {'title': 'Moving a job from inline to a queue without losing the ones in flight',
   'problem': 'A report job ran inline in the HTTP request and timed out for large accounts. The team wants it on a queue, but the deploy will happen while requests are still arriving and the old path has to keep working until the new one is proven.',
   'steps': [
    {'text': 'Write the job to the queue and return a handle, behind a flag.',
     'code': """sqs.send_message(QueueUrl=url, MessageBody=json.dumps({"job": "report", "id": job_id}))
return {"status": "queued", "id": job_id}"""},
    {'text': 'Keep the inline path for the accounts the flag excludes, so both work during the transition.',
     'code': """if flags.enabled("report-queue", account_id): enqueue(); else: run_inline()"""},
    {'text': 'Give the consumer the same idempotency key as the inline path, so a retry of either is safe.',
     'code': """insert into report_jobs (id) values (%s) on conflict do nothing"""},
    {'text': 'Watch the queue age and the inline path error rate together, then remove the inline path.',
     'code': """-- age stays low, inline errors go to zero, flag to 100 percent"""}],
   'final': 'A flag, two working paths, and one idempotency key shared by both. The inline path is deleted only after the queue has carried real traffic, which is what makes the migration boring.'},
 ],
 'mistakes': [
  {'title': 'A visibility timeout shorter than the work',
   'wrong': """receive_message(..., VisibilityTimeout=30)   # handler takes 90s at p99""",
   'right': """VisibilityTimeout=300, and extend it mid-job for long work""",
   'why': 'The message becomes visible while the first attempt is still running, so a second consumer starts the same job. You catch it as duplicate side effects that correlate with latency, and as ApproximateNumberOfMessagesNotVisible staying high while the queue does not drain.'},
  {'title': 'Deleting the message before the work',
   'wrong': """sqs.delete_message(...); handle(body)""",
   'right': """handle(body); sqs.delete_message(...)""",
   'why': 'The delete is the acknowledgement, so deleting first means a crash loses the work with no error anywhere. You catch it by killing the consumer mid-batch in a test and checking the effect for the messages it had already deleted.'},
  {'title': 'Short polling in a loop',
   'wrong': """while True: sqs.receive_message(QueueUrl=url)""",
   'right': """receive_message(QueueUrl=url, WaitTimeSeconds=20)""",
   'why': 'Empty receives are billed and add latency, and a busy loop of them is the most common surprise on an SQS bill. You catch it in the request count per message processed, which should be close to one.'},
  {'title': 'No dead letter queue',
   'wrong': """a failing message retried forever""",
   'right': """RedrivePolicy with maxReceiveCount, a DLQ, an alarm, and a redrive path back""",
   'why': 'A poison message consumes capacity indefinitely and, on a FIFO queue, blocks its message group. You catch it as a queue that is not empty and not draining, with the same message id in flight for hours.'},
  {'title': 'Unbounded consumer concurrency',
   'wrong': """MaximumConcurrency unset on a queue with 500,000 messages""",
   'right': """MaximumConcurrency sized to what the database or API behind it can serve""",
   'why': 'Each message can start a consumer, so the queue scales into the downstream and exhausts connections or rate limits, which makes everything slower. You catch it as consumer latency rising the moment concurrency rises, with the backlog growing anyway.'},
 ],
 'interview': [
  {'q': 'What does receiving a message actually do?',
   'a': 'It makes the message invisible for the visibility timeout and hands you a receipt handle. The message is still in the queue. Deleting it with the receipt handle removes it; letting the timeout expire makes it visible again for another consumer. That is why the timeout and the processing time have to agree, and why duplicates are a normal outcome rather than a bug.'},
  {'q': 'Standard or FIFO?',
   'a': 'Standard for throughput and simplicity, accepting at-least-once delivery and no ordering. FIFO when a sequence of changes to the same entity must be applied in order, with a message group id as the unit of ordering and deduplication on a message id. FIFO has a lower throughput ceiling, so it is a decision per workload, not a default.'},
  {'q': 'Why long polling?',
   'a': 'A short poll returns immediately when the queue is empty, so a worker loop makes thousands of billed, useless requests a minute. Long polling waits up to twenty seconds and returns as soon as a message arrives, which cuts empty receives to near zero and reduces latency. There is no downside for a consumer you control.'},
  {'q': 'How do you handle duplicates?',
   'a': 'By assuming them. The handler writes an idempotency key, usually a business id or the message id, in the same transaction as the effect, so a redelivery is a no-op. Trying to prevent duplicates with a de-duplication cache in front of the queue does not survive a crash between the work and the delete.'},
  {'q': 'What is a dead letter queue for?',
   'a': 'It bounds failure. A redrive policy moves a message to the DLQ after maxReceiveCount receives, so a poison message stops consuming capacity and becomes inspectable. Without one, a failing message is retried forever and, on FIFO, blocks its group. The DLQ needs an alarm and a redrive path back once the bug is fixed.'},
  {'q': 'How do you scale consumers without breaking the database?',
   'a': 'Cap concurrency at what the downstream can serve and batch work so each consumer does more per connection. On Lambda that is MaximumConcurrency plus a batch size and window; on EC2 it is the number of worker processes and their pool size. The queue will happily scale into your database if you let it.'},
  {'q': 'How would you schedule a job for tomorrow?',
   'a': 'Not with a queue delay: the maximum is fifteen minutes per message. Use EventBridge Scheduler, or a scheduled Lambda, or a table of due jobs with a poller. A queue delay is for a short retry backoff, not for scheduling.'},
  {'q': 'What are the metrics you alarm on?',
   'a': 'ApproximateAgeOfOldestMessage for lag, ApproximateNumberOfMessagesVisible for backlog, ApproximateNumberOfMessagesNotVisible for work stuck in flight, and the DLQ depth for permanent failures. Age is the one that predicts a bad day, because a growing age with a stable visible count means consumers are receiving and failing rather than not receiving.'},
  {'q': 'How do you move a large payload through a queue?',
   'a': 'You do not: you put the payload in S3 and send a pointer. The message size limit is small enough that any real document will hit it, and the extended client library does exactly this with a claim-check pattern. The message then carries a reference, and the consumer fetches the object.'},
  {'q': 'What happens if a consumer deletes a message twice?',
   'a': 'Nothing: the second delete fails because the receipt handle is no longer valid, and that error is safe to ignore. The dangerous direction is the other one, deleting before the work completes, because the delete is the acknowledgement and there is no undo.'},
 ],
 'practice': [
  {'task': 'Design a queue for sending transactional email, where a duplicate email is annoying but a lost one is not acceptable.',
   'good': 'A standard queue with a visibility timeout above the p99 send time, long polling on the consumer, an idempotency key on the send so a duplicate is suppressed, a dead letter queue with maxReceiveCount of five and an alarm, and a partial batch response on Lambda so one bad address does not resend the whole batch. The age metric is the one that pages.'},
  {'task': 'A queue has a two million message backlog and the consumer is fast. What do you check?',
   'good': 'First whether consumers are receiving at all, then the in-flight count: a high NotVisible with a flat visible count means work is stuck or timing out. Then downstream latency, since consumers may be waiting on a database or API. Then concurrency and batch size. Scaling consumers before checking the downstream is how a backlog becomes an outage.'},
  {'task': 'You need per-account ordering for payments. Design it.',
   'good': 'A FIFO queue with the account id as the message group id, a deduplication id based on a transaction version, a redrive policy so a poison message does not block an account forever, and an alarm on the DLQ. Then check the throughput per group against the FIFO ceiling: one very hot account serialises itself, and that is a product constraint, not a bug.'},
 ],
 'next': [
  ['AWS SNS', '/#/skill/sns'],
  ['AWS Kinesis', '/#/skill/aws-kinesis'],
  ['RabbitMQ', '/#/skill/rabbitmq'],
  ['Google Pub/Sub', '/#/skill/google-pubsub'],
 ],
}

COMPANY = [
 {'title': 'The queue that emailed everyone twice',
  'context': 'A notifications service sent transactional email from an SQS worker. The visibility timeout was the default thirty seconds and the queue had been created by a template nobody read. A slow email provider made some sends take ninety seconds, the messages reappeared, and a second worker sent them again. Support got the first complaints from customers who received the same password reset twice.',
  'flow': [
   {'step': 'The visibility timeout was shorter than the slow path.',
    'code': """-- default 30s, p99 send 90s when the provider is slow"""},
   {'step': 'The message became visible while the first send was still running.',
    'code': """-- two workers, same message, same recipient"""},
   {'step': 'The fix raised the timeout above the p99 and made the send idempotent.',
    'code': """VisibilityTimeout=300; insert into sent (key) values (%s) on conflict do nothing"""},
   {'step': 'An alarm on duplicate suppressions made the pattern visible without a customer complaint.',
    'code': """metric: sends_suppressed_total > 0"""}],
  'failures': [
   {'what': 'The timeout was left at a default nobody chose.',
    'why': 'The visibility timeout is the contract between the queue and the consumer, and a default is a guess about your processing time that is wrong for every workload that is not trivial.',
    'fix': 'Set it per queue from the measured p99, and extend it mid-job for genuinely long work.'},
   {'what': 'The handler was not idempotent.',
    'why': 'At-least-once delivery means a duplicate is always possible, so a handler that sends unconditionally will send twice eventually, and the trigger is a slow provider rather than a bug in the code.',
    'fix': 'Key the effect on a business id and write it in the same transaction as the effect, so a duplicate is suppressed rather than prevented.'},
   {'what': 'Nobody could see duplicates happening.',
    'why': 'Both sends succeeded, so there was no error, no retry metric and no log line that looked wrong.',
    'fix': 'Count suppressions and duplicates explicitly, and alarm if the rate rises, because the absence of errors is not the absence of duplicates.'}],
  'question': 'What is the p99 processing time of your slowest queue, and does the visibility timeout exceed it?'},
 {'title': 'The backlog that was really a connection limit',
  'context': 'A queue grew to two million messages after a marketing send. The team scaled the consumer from ten instances to two hundred. Latency got worse, the backlog grew faster, and the database hit its connection limit. The queue was working perfectly; the consumers were now a denial of service against their own database.',
  'flow': [
   {'step': 'Consumers scaled into the downstream rather than to its capacity.',
    'code': """-- 200 instances x 5 connections = 1000 connections"""},
   {'step': 'Every consumer slowed down, so each message took longer and the backlog grew.',
    'code': """-- p99 consumer time 40ms -> 4s"""},
   {'step': 'The fix capped concurrency and batched work per connection.',
    'code': """MaximumConcurrency=20; BatchSize=10"""},
   {'step': 'The backlog drained at a predictable rate, visible in the age metric.',
    'code': """ApproximateAgeOfOldestMessage trending down"""}],
  'failures': [
   {'what': 'Concurrency was treated as a queue setting.',
    'why': 'Consumer concurrency is a load on everything the consumer touches, so the right value comes from the database or API behind it, not from how many messages are waiting.',
    'fix': 'Set a concurrency cap from the downstream capacity, and batch so each unit of concurrency does more work.'},
   {'what': 'The first response to a backlog was to add consumers.',
    'why': 'Adding consumers helps only when the consumer is the bottleneck; when the downstream is, more consumers add contention and make the queue drain slower.',
    'fix': 'Check consumer latency and downstream saturation before scaling, and watch whether latency rises with concurrency.'},
   {'what': 'There was no cap on in-flight work.',
    'why': 'An uncapped queue will start as many consumers as it has messages, which is unbounded by design and is exactly the wrong shape for a shared database.',
    'fix': 'A concurrency limit on the event source mapping, and a load test that shows where the downstream saturates.'}],
  'question': 'If your queue doubled its consumers right now, what would break first?'},
]

PROJECTS = [
 {'title': 'A queue with a timeout that matches the work',
  'brief': 'Measure the p99 handling time, set the visibility timeout above it, make the handler idempotent, and prove with a forced failure that no work is lost and no effect happens twice.',
  'time': 'An evening',
  'stack': 'AWS SQS, a worker, Postgres or SQLite for the idempotency key',
  'steps': [
   {'text': 'Measure the handler and record the p99, not the average.',
    'code': """-- p50 1.2s, p99 34s -> timeout 120s"""},
   {'text': 'Set the timeout on the receive and make the handler idempotent.',
    'code': """receive_message(..., VisibilityTimeout=120)
insert into processed (key) values (%s) on conflict do nothing"""},
   {'text': 'Kill the worker mid-job and restart it.',
    'code': """kill -9 <pid>   # the message returns after the timeout"""},
   {'text': 'Check the effect for exactly one application per message.',
    'code': """select count(*) from processed where key = %s   -- 1"""}],
  'done': ['A timeout derived from a measurement.', 'A handler that survives a mid-job kill.', 'No lost messages after the restart.', 'No duplicate effects in the sink.'],
  'learn': 'The timeout is a number you derive, and idempotency is what makes the redelivery harmless.'},
 {'title': 'A dead letter queue with a way back',
  'brief': 'Add a redrive policy, force a poison message, alarm on the DLQ, then redrive it back after fixing the bug and show it processes.',
  'time': 'An evening',
  'stack': 'AWS SQS, CloudWatch, boto3',
  'steps': [
   {'text': 'Create the DLQ and attach a redrive policy with maxReceiveCount.',
    'code': """RedrivePolicy={"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "5"}"""},
   {'text': 'Send a message that always fails and watch it land in the DLQ.',
    'code': """-- ApproximateNumberOfMessagesVisible on the DLQ: 1"""},
   {'text': 'Alarm on the DLQ depth.',
    'code': """> 0 for 5 minutes -> page"""},
   {'text': 'Fix the handler and redrive the messages back.',
    'code': """start_message_move_task(SourceArn=dlq, DestinationArn=queue)"""}],
  'done': ['A poison message that stops consuming capacity.', 'An alarm that fires when the DLQ is not empty.', 'A redrive that returns messages to the main queue.', 'A note on how many attempts you allow and why.'],
  'learn': 'A dead letter queue without an alarm and a redrive path is a graveyard, not a recovery mechanism.'},
 {'title': 'Batching for cost and throughput',
  'brief': 'Take a producer sending one message per call and move it to batches of ten with partial-failure retries, then compare request counts and the bill.',
  'time': 'An evening',
  'stack': 'AWS SQS, boto3, CloudWatch',
  'steps': [
   {'text': 'Batch sends and retry only the failed entries.',
    'code': """resp = sqs.send_message_batch(QueueUrl=url, Entries=entries); retry(resp.get("Failed", []))"""},
   {'text': 'Switch consumers to long polling.',
    'code': """WaitTimeSeconds=20"""},
   {'text': 'Batch deletes as well.',
    'code': """delete_message_batch(...)"""},
   {'text': 'Compare requests per thousand messages before and after.',
    'code': """-- ~1000 -> ~101"""}],
  'done': ['A request count per thousand messages under 110.', 'Partial failures retried individually.', 'Long polling on every consumer.', 'A note on the message size limit that forces large payloads to S3.'],
  'learn': 'Queue cost is request count, so batching and long polling are the two changes that matter most.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical",
                   "system design", "system design", "practical", "system design", "practical"]

DIAGRAMS = {"concept": {
  'Queues, messages and the visibility timeout': {
   'svg': chain([
    {'t': 'A producer sends', 's': 'a message to the queue', 'f': 'fails here: a payload over the size limit, so it needs a pointer to S3'},
    {'t': 'A consumer receives', 's': 'and the message is hidden', 'f': 'fails here: a timeout shorter than the work'},
    {'t': 'It does the work', 's': 'inside the timeout window', 'f': 'fails here: work slower than the timeout, so a duplicate starts'},
    {'t': 'It deletes the message', 's': 'with the receipt handle', 'f': 'fails here: delete before the work, so a crash loses it'},
    {'t': 'Or the timeout expires', 's': 'and it becomes visible again', 'f': 'fails here: no idempotency, so the effect happens twice'},
   ]),
   'caption': 'The life of a message, and the five places the timeout contract breaks.',
   'steps': steps(
    ('A producer sends', 'puts the message in the queue with a delay of zero', 'a message id', 'a large payload hits the size limit: store the body in S3 and send a pointer'),
    ('A consumer receives', 'hides it for the visibility timeout', 'a receipt handle and the body', 'a timeout shorter than the work is the classic bug: measure the p99 before choosing it'),
    ('It does the work', 'runs inside the hidden window', 'a durable effect', 'work that outlives the timeout means a second consumer starts: extend the visibility for long jobs'),
    ('It deletes the message', 'removes it using the receipt handle', 'a message that will not return', 'deleting before the work loses it silently: the delete is the acknowledgement'),
    ('Or the timeout expires', 'makes the message visible again', 'a redelivery', 'without idempotency the effect happens twice: the key at the sink is what makes redelivery harmless')),
  },
  'Dead letter queues and maxReceiveCount': {
   'svg': chain([
    {'t': 'A message fails', 's': 'the handler throws', 'f': 'fails here: the failure is swallowed, so the message looks processed'},
    {'t': 'It returns', 's': 'after the visibility timeout', 'f': 'fails here: no attempt count, so the loop is invisible'},
    {'t': 'Attempts accumulate', 's': 'up to maxReceiveCount', 'f': 'fails here: FIFO group blocked for every later message'},
    {'t': 'It moves to the DLQ', 's': 'and leaves the main queue', 'f': 'fails here: a DLQ with no alarm, so nobody notices'},
    {'t': 'It is redriven', 's': 'after the fix', 'f': 'fails here: no way back, so the only recovery is a script nobody wrote'},
   ]),
   'caption': 'A poison message, and the five steps that turn it from a mystery into a task.',
   'steps': steps(
    ('A message fails', 'throws in the handler', 'a message that will be retried', 'a swallowed exception marks it processed: the failure has to reach the queue'),
    ('It returns', 'becomes visible again after the timeout', 'another attempt', 'without an attempt count the loop is invisible: maxReceiveCount is what bounds it'),
    ('Attempts accumulate', 'each one consuming capacity', 'a count approaching the limit', 'on FIFO a stuck message blocks its whole group: that is why the limit matters more there'),
    ('It moves to the DLQ', 'leaves the main queue after the limit', 'an inspectable failure', 'a DLQ without an alarm is a graveyard: alarm on depth, not on a weekly review'),
    ('It is redriven', 'goes back once the bug is fixed', 'a reprocessed message', 'no redrive path means recovery is a hand-written script: start_message_move_task is the supported way back')),
  },
}}

VIDEOS = {
 'Queues, messages and the visibility timeout': {
  'id': 'O7aRf4Yk-Ag',
  'title': 'AWS SQS Visibility Timeout vs Delay Queue | Key Differences Explained', 'channel': 'CloudWolf AWS', 'length': '5:21', 'views': '1.5K',
  'why': 'Separates the two timers people confuse: the visibility timeout and the delivery delay. Getting that distinction straight is most of understanding this queue.'},
 'Standard versus FIFO queues': {
  'id': 'cl_5dGGeTmY',
  'title': 'AWS SQS FIFO Queues Overview and Demonstration', 'channel': 'Be A Better Dev', 'length': '28:15', 'views': '21K',
  'why': 'A long demonstration of FIFO queues with message groups and deduplication, which is the part that decides whether FIFO is worth the throughput ceiling.'},
 'Long polling and the cost of empty receives': {
  'id': 'Q67P87lN5Rc',
  'title': 'AWS SQS Tutorial for Beginners: Queues, Visibility Timeout, Python', 'channel': 'Laxmi Kant | KGP Talks', 'length': '10:17', 'views': '305',
  'why': 'A small channel, and it writes a real consumer in Python with long polling, which is where the empty-receive cost becomes obvious.'},
 'Duplicates, idempotency and the delete that failed': {
  'id': '0xO1xzmAESE',
  'title': 'AWS SQS + Lambda Failures, Retries & Visibility Timeout', 'channel': 'Dev By Shashank', 'length': '11:10', 'views': '690',
  'why': 'Shows a failing consumer being retried and the duplicate that follows, which is the exact behaviour this concept asks you to design around. Small channel.'},
 'Dead letter queues and maxReceiveCount': {
  'id': 'f2HG8_0eE80',
  'title': 'AWS SQS Dead Letter Queues Explained | MaxReceiveCount & Problems', 'channel': 'CloudWolf AWS', 'length': '4:05', 'views': '2.4K',
  'why': 'Four minutes on the redrive policy and what maxReceiveCount actually counts, including the mistakes people make when setting it.'},
 'Scaling consumers and the concurrency trap': {
  'id': 'kNtOhcpju6g',
  'title': '65. Solving SQS and Lambda concurrency problems', 'channel': 'AWS Bites', 'length': '16:11', 'views': '3.7K',
  'why': 'Directly about the failure this concept describes: a queue scaling Lambda into a downstream that cannot take it, and the concurrency controls that fix it.'},
 'Delays, timers and scheduled work': {
  'id': 'xyHLX1dUwuA',
  'title': 'AWS SQS + Lambda Setup Tutorial - Step by Step', 'channel': 'Be A Better Dev', 'length': '12:02', 'views': '85K',
  'why': 'A setup walkthrough rather than a video about delays, and the honest reason it is here: it shows the consumer wiring where a delay or a timer would be configured, and nothing better on scheduling was found.'},
 'Cost, batching and the metrics that matter': {
  'id': 'L9uUsu-ThLs',
  'title': 'Mastering AWS SQS + Lambda Batch Processing', 'channel': 'Mario Bittencourt', 'length': '5:02', 'views': '141',
  'why': 'Batch size, batch windows and partial failures in five minutes, which is exactly the cost and throughput lever this concept is about. Small channel.'},
}
