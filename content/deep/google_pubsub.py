# -*- coding: utf-8 -*-
"""Deep page: Google Cloud Pub/Sub."""
from diagrams import chain, steps

PAGE = {
 'title': 'Google Pub/Sub',
 'standfirst': 'A message service where a topic is a fan-out point, a subscription is a queue with its own cursor, and the ack deadline is the whole contract.',
 'what': {
  'plain': 'Pub/Sub is a managed messaging service on Google Cloud. Publishers send messages to a topic; each subscription attached to that topic receives its own copy, so ten services can read the same event independently. A subscriber pulls messages or has them pushed to an endpoint, acknowledges them within a deadline, and unacknowledged messages are redelivered. Messages are retained for a window and can be replayed from a timestamp or a snapshot, which is the feature that makes a bad consumer deploy recoverable rather than permanent.',
  'picture': 'A team publishes order events to one topic and attaches a subscription per consumer: billing, email and analytics. It works until the email service is down for an hour, and its subscription piles up while billing stays current. That is the point of a subscription per consumer, and it is also why each one needs its own backlog alarm.',
  'aside': 'The thing that trips people up is that acking is not a delete: it advances a cursor per subscription, so the same message is still there for every other subscription and still replayable until retention expires.',
 },
 'why': {
  'problem': 'A service produces events that several other services need, at different rates, with different failure modes. Calling them directly couples the producer to every consumer, so one slow consumer slows the producer and one new consumer needs a code change. You want the producer to publish and forget, and each consumer to fail and recover on its own schedule.',
  'before': 'Before managed messaging, the usual approach was a direct HTTP call with retries, or a database table polled by workers. Direct calls turn a consumer outage into a producer outage; a polled table works but you end up maintaining locking, cleanup and ordering by hand.',
  'aside': 'What you accept: at-least-once delivery by default, ordering only when you ask for it, and a per-subscription backlog you must monitor because the publisher will never tell you a consumer is behind.',
 },
 'concepts': [
  {'name': 'Topics, subscriptions and the fan-out model',
   'body': 'A topic is a name publishers write to. A subscription is an independent cursor over that topic with its own retention, ack deadline, retry policy and dead letter topic. Messages are not stored per subscription in the sense of copies: the topic retains them and each subscription tracks how far it has acknowledged. So adding a consumer is adding a subscription, and it starts from the point you choose: the beginning of retention, or now. Deleting a subscription deletes the backlog with it, which is the one irreversible action in the whole model, so pause first when you are unsure. That choice is the difference between a replay and a fresh start.',
   'lang': 'python',
   'code': """from google.cloud import pubsub_v1

publisher = pubsub_v1.PublisherClient()
subscriber = pubsub_v1.SubscriberClient()
topic = publisher.topic_path("my-project", "orders")

# One subscription per consumer, each with its own cursor
subscriber.create_subscription(
    request={"name": subscriber.subscription_path("my-project", "orders-billing"),
             "topic": topic,
             "ack_deadline_seconds": 60,
             "retain_acked_messages": True})   # keep acked messages for replay

# A new consumer can start from the beginning of retention, or from now
# (no seek call = starts at the oldest retained message)"""},
  {'name': 'Delivery guarantees and the ack deadline',
   'body': 'A message is delivered, and if it is not acknowledged within the ack deadline it is delivered again. That is at-least-once: a crash after the work and before the ack produces a duplicate, not a loss. The deadline is per subscription and can be extended by the client while work continues, but a deadline that is too short turns slow work into duplicate work. The rule is to ack after the effect is durable, and to size the deadline to the slowest legitimate processing time, not the average.',
   'lang': 'python',
   'code': """def callback(message):
    try:
        handle_once(message.data)          # idempotent, keyed on message.message_id
        message.ack()                      # after the effect, never before
    except Exception:
        message.nack()                     # redeliver, with backoff from the retry policy

future = subscriber.subscribe(
    subscriber.subscription_path("my-project", "orders-billing"), callback)
future.result()

# The client extends the deadline automatically while the callback runs,
# but a callback that blocks forever still causes redelivery eventually."""},
  {'name': 'Ordering keys and per-key order',
   'body': 'Without an ordering key, messages can be delivered in any order, which is fine for independent events and wrong for a sequence of changes to one entity. Setting an ordering key on publish, and enabling ordered delivery on the subscription, guarantees order per key and not across keys. The catch is that a failed message with an ordering key blocks later messages for that key until it is acked or dropped, so a poison message becomes a stalled key unless the retry policy moves it to a dead letter topic.',
   'lang': 'python',
   'code': """# Publish with an ordering key: order is guaranteed per key, not globally
future = publisher.publish(
    topic, data=payload, ordering_key=f"order-{order_id}")

# The subscription must opt in to ordered delivery
subscriber.create_subscription(request={
    "name": subscriber.subscription_path("my-project", "orders-billing-ordered"),
    "topic": topic, "enable_message_ordering": True,
    "retry_policy": {"minimum_backoff": {"seconds": 10}, "maximum_backoff": {"seconds": 600}},
    "dead_letter_policy": {"dead_letter_topic": dlq, "max_delivery_attempts": 5},
})"""},
  {'name': 'Exactly-once delivery and idempotency',
   'body': 'Pub/Sub can provide exactly-once delivery within a subscription, which means the same message is not redelivered while the ack is valid, and duplicates are dropped on a best-effort basis. It does not make your handler exactly once: if the process crashes after the database commit and before the ack, the message can still be redelivered. So the durable answer is idempotency at the sink, keyed on message id, and exactly-once delivery is a reduction in duplicates rather than a replacement for it.',
   'lang': 'python',
   'code': """subscriber.create_subscription(request={
    "name": subscriber.subscription_path("my-project", "payments"),
    "topic": topic,
    "enable_exactly_once_delivery": True,
})

# The sink is still the guarantee: a unique key on message_id makes a
# duplicate a no-op instead of a second charge.
db.execute("insert into processed (message_id) values (%s) on conflict do nothing",
           (message.message_id,))"""},
  {'name': 'Dead letter topics and the retry policy',
   'body': 'A message that always fails will be redelivered forever unless something stops it. A dead letter topic catches messages after a maximum number of delivery attempts, so a poison message leaves the main subscription and lands somewhere you can inspect. The retry policy decides the backoff between attempts, which matters more than it looks: immediate retries hammer a downstream service that is already failing. Note that the dead letter topic needs its own subscription to be readable, and that the forward is a normal publish, so permissions must allow it.',
   'lang': 'python',
   'code': """dlq = publisher.topic_path("my-project", "orders-dead-letter")
subscriber.create_subscription(request={
    "name": subscriber.subscription_path("my-project", "orders-dead-letter-sub"),
    "topic": dlq,
})

subscriber.update_subscription(request={
    "subscription": {"name": subscriber.subscription_path("my-project", "orders-billing"),
                     "dead_letter_policy": {"dead_letter_topic": dlq, "max_delivery_attempts": 5}},
    "update_mask": {"paths": ["dead_letter_policy"]}})"""},
  {'name': 'Push versus pull subscriptions',
   'body': 'A pull subscription has the client fetch messages, which suits workers you control and lets you set flow control precisely. A push subscription has Pub/Sub deliver to an HTTPS endpoint, which suits Cloud Run and Cloud Functions where there is no long-lived process. Push needs a public endpoint, authentication, and an ack response that is fast: a slow endpoint gets messages redelivered while it is still working on the first copy. Choose push when the platform only gives you request handlers, and pull when you have a worker you can tune.',
   'lang': 'python',
   'code': """subscriber.create_subscription(request={
    "name": subscriber.subscription_path("my-project", "orders-push"),
    "topic": topic,
    "push_config": {
        "push_endpoint": "https://orders.example.com/pubsub",
        "oidc_token": {"service_account_email": "pubsub-push@my-project.iam.gserviceaccount.com"},
    },
    "ack_deadline_seconds": 30,
})
# The endpoint must return 2xx to ack; anything else is a redelivery,
# so the handler has to be fast and idempotent."""},
  {'name': 'Retention, replay and snapshots',
   'body': 'A subscription retains messages for a window, up to seven days by default limits, and acknowledges only advance its cursor. Seeking back to a timestamp replays everything after it, and a snapshot captures the cursor state at a moment so you can return to it later. That is how you reprocess after a bad deploy: seek back, process again with an idempotent sink, then seek forward. The limit is the retention window, so a bug found on the third day may be beyond what you can replay.',
   'lang': 'python',
   'code': """from datetime import datetime, timedelta, timezone
from google.protobuf.timestamp_pb2 import Timestamp

sub = subscriber.subscription_path("my-project", "orders-billing")

# Snapshot the cursor before a risky deploy
subscriber.create_snapshot(request={"name": subscriber.snapshot_path("my-project", "before-deploy"),
                                    "subscription": sub})

# Replay from a point in time after a bad consumer deploy
ts = Timestamp(); ts.FromDatetime(datetime.now(timezone.utc) - timedelta(hours=2))
subscriber.seek(request={"subscription": sub, "time": ts})"""},
  {'name': 'Flow control, backpressure and the metric to watch',
   'body': 'A pull client has flow control settings: how many messages it holds, and how many bytes. Without limits, a fast publisher and a slow handler fill memory with in-flight messages. With limits, the client stops pulling and the backlog grows in Pub/Sub instead, which is the correct place for it. The metric that tells you a consumer is behind is the oldest unacked message age on the subscription, and the one that tells you it is broken is the delivery attempt count rising without the backlog falling.',
   'lang': 'python',
   'code': """from google.cloud import pubsub_v1

flow = pubsub_v1.types.FlowControl(max_messages=100, max_bytes=10 * 1024 * 1024)
subscriber.subscribe(
    subscriber.subscription_path("my-project", "orders-billing"),
    callback,
    flow_control=flow,
)

# Alarms that matter, per subscription:
#   oldest_unacked_message_age  -> the consumer is falling behind
#   num_undelivered_messages    -> backlog size
#   ack_latency / delivery attempts -> work failing and being retried"""},
 ],
 'worked': [
  {'title': 'Fan-out to three consumers without coupling them',
   'problem': 'Order events need to reach billing, email and analytics. The producer currently calls each service over HTTP, so an email outage fails order creation.',
   'steps': [
    {'text': 'Publish once to a topic and give each consumer its own subscription.',
     'code': """publisher.publish(topic, data=payload, ordering_key=f"order-{id}")
# subscriptions: orders-billing, orders-email, orders-analytics"""},
    {'text': 'Choose the starting point for each subscription deliberately.',
     'code': """# new consumer: seek to the oldest retained message, or leave it at now"""},
    {'text': 'Give each subscription its own ack deadline, retry policy and dead letter topic.',
     'code': """ack_deadline_seconds=60; retry_policy backoff 10-600s; max_delivery_attempts=5"""},
    {'text': 'Alarm on the oldest unacked age per subscription, not on the topic.',
     'code': """subscription/oldest_unacked_message_age > 5 minutes"""}],
   'final': 'One publish, three independent cursors. The email outage becomes a growing backlog on one subscription instead of a failed order, and each consumer recovers at its own pace.'},
  {'title': 'A slow handler that duplicated every message',
   'problem': 'A handler took ninety seconds on some messages. The ack deadline was sixty seconds, so those messages were redelivered while the first copy was still running, and the downstream service saw each of them twice.',
   'steps': [
    {'text': 'Recognise the pattern: redelivery before the first attempt finished.',
     'code': """# ack deadline 60s, p99 handling 90s -> duplicates by construction"""},
    {'text': 'Make the work idempotent first, so duplicates are harmless while you fix the timing.',
     'code': """insert into processed (message_id) values (%s) on conflict do nothing"""},
    {'text': 'Then fix the timing: raise the deadline, or process asynchronously and ack fast.',
     'code': """ack_deadline_seconds=300   # or: enqueue and ack immediately"""},
    {'text': 'Measure the p99 handling time, not the average, before choosing the deadline.',
     'code': """-- p99 90s -> deadline 300s with client-side extension"""}],
   'final': 'Idempotency made the duplicates harmless and the deadline change stopped them. The deadline should be sized to the slowest legitimate case, which is what p99 tells you.'},
  {'title': 'Ordering a single entity without ordering everything',
   'problem': 'Two updates to the same order arrived out of order, and the second overwrote the first with older data. Ordering every message globally would cost throughput across all orders.',
   'steps': [
    {'text': 'Publish with an ordering key scoped to the entity.',
     'code': """publisher.publish(topic, data=payload, ordering_key=f"order-{order_id}")"""},
    {'text': 'Enable ordering on the subscription, not on the topic.',
     'code': """enable_message_ordering=True"""},
    {'text': 'Make a poison message leave the key rather than block it forever.',
     'code': """dead_letter_policy max_delivery_attempts=5"""},
    {'text': 'Prove it: publish two updates for one key out of order and assert the final state.',
     'code': """-- expected: update 2 wins because it was published second"""}],
   'final': 'Order per order id, throughput across orders, and a dead letter topic so a failing message does not stall one key indefinitely. That is the trade ordering keys exist to make.'},
  {'title': 'Replaying a day after a bad transform',
   'problem': 'A deploy shipped a transform that dropped a field. It ran for six hours before anyone noticed, and the downstream table is wrong for that window.',
   'steps': [
    {'text': 'Check the retention window before planning anything.',
     'code': """-- retention 7 days: the window is replayable"""},
    {'text': 'Fix the consumer, then seek the subscription back to the start of the bad window.',
     'code': """subscriber.seek(request={"subscription": sub, "time": start_of_window})"""},
    {'text': 'Let the sink deduplicate, since the good messages will be processed twice.',
     'code': """unique key on (message_id) or an upsert on the natural key"""},
    {'text': 'Verify counts and a sample of rows against the source before seeking forward.',
     'code': """-- rows in window, rows repaired, duplicates = 0"""}],
   'final': 'Replay is a seek plus an idempotent sink, and the retention window is the deadline for doing it. The snapshot taken before the deploy would have made the forward seek exact.'},
   {'title': 'Moving a consumer from pull to push without losing messages',
   'problem': 'A worker runs on Cloud Run, which only invokes on a request, so the pull consumer it was built as cannot run there. The move to push has to happen without dropping messages or double-processing.',
   'steps': [
    {'text': 'Create the push subscription alongside the pull one, not instead of it.',
     'code': """create_subscription(name="orders-push", topic=topic, push_config={...}, ack_deadline_seconds=30)"""},
    {'text': 'Keep the handler idempotent, because both subscriptions will see the same messages during the overlap.',
     'code': """insert into processed (message_id) values (%s) on conflict do nothing"""},
    {'text': 'Make the endpoint ack fast: validate, enqueue, return 204, and do the work in a worker.',
     'code': """return Response(status_code=204)   # after the enqueue commits"""},
    {'text': 'Cut the pull subscription over by pausing it, waiting for its backlog to drain, then deleting it.',
     'code': """subscriber.update_subscription(... state=PAUSED)   # then delete once empty"""}],
   'final': 'Two subscriptions during the move, an idempotent sink, and a fast endpoint. The pull subscription drains before it is removed, so nothing is lost in the switch and the duplicates are absorbed.'},
 ],
 'mistakes': [
  {'title': 'Acking before the work is durable',
   'wrong': """def callback(m):
    m.ack()
    handle(m.data)""",
   'right': """def callback(m):
    handle(m.data)   # durable effect
    m.ack()""",
   'why': 'An ack advances the cursor, so a crash after the ack loses the message for that subscription with no error anywhere. You catch it by killing the consumer mid-batch in a test and checking the sink for the messages it had acked.'},
  {'title': 'One subscription shared by two services',
   'wrong': """# two services pulling from the same subscription""",
   'right': """# one subscription per consumer""",
   'why': 'A subscription is a queue: two readers split the messages, so each service sees a random half of the events. You catch it when a service reports missing events that the other one processed, and the counts add up to the total.'},
  {'title': 'An ack deadline shorter than the work',
   'wrong': """ack_deadline_seconds=10   # handler takes 45s at p99""",
   'right': """ack_deadline_seconds=300, or ack fast and process asynchronously""",
   'why': 'The message is redelivered while the first attempt is still running, so slow messages are processed twice and the load doubles exactly when the system is struggling. You catch it as duplicate side effects that correlate with latency spikes.'},
  {'title': 'No dead letter topic',
   'wrong': """retry forever on a message that can never succeed""",
   'right': """dead_letter_policy with max_delivery_attempts, plus a subscription to read the DLQ""",
   'why': 'A poison message redelivers forever, consuming capacity and, with ordering keys, blocking every later message for that key. You catch it as a subscription whose undelivered count never falls while the ack rate stays flat.'},
  {'title': 'Alerting on the topic instead of the subscription',
   'wrong': """alarm on publish errors only""",
   'right': """alarm on oldest_unacked_message_age and num_undelivered_messages per subscription""",
   'why': 'Publishing keeps succeeding while a consumer is stuck, so the producer side looks healthy and the backlog grows silently until retention drops the data. You catch it with the per-subscription age metric, which is the only one that measures the consumer.'},
 ],
 'interview': [
  {'q': 'What is the difference between a topic and a subscription?',
   'a': 'A topic is where messages are published. A subscription is an independent cursor over that topic with its own ack deadline, retry policy, dead letter policy and retention. Every subscription gets every message, so fan-out is free and each consumer tracks its own progress. Adding a consumer means adding a subscription, not changing the producer.'},
  {'q': 'Explain at-least-once delivery and what it forces on your code.',
   'a': 'A message is redelivered if it is not acknowledged within the deadline, and a crash between doing the work and acking replays it. So handlers must be idempotent: deduplicate on the message id at the sink, or make the write an upsert. Exactly-once delivery reduces duplicates within a subscription but does not remove the need for that, because the crash window still exists.'},
  {'q': 'How does the ack deadline interact with slow work?',
   'a': 'It is the time you have to acknowledge before redelivery. Too short and slow messages are processed twice, which doubles load at the worst moment; too long and a genuinely dead consumer holds messages longer than it needs to. Size it to the p99 handling time, and if the work is long, ack quickly and process asynchronously.'},
  {'q': 'When would you use ordering keys, and what do they cost?',
   'a': 'When a sequence of changes to the same entity must be applied in order. Order is guaranteed per key, so throughput is preserved across keys. The cost is that a message that keeps failing blocks later messages for that key, so ordering keys need a dead letter policy and a retry policy, otherwise one poison message stalls one entity forever.'},
  {'q': 'Push or pull?',
   'a': 'Pull when you run the worker: it gives you flow control, batching and a long-lived process. Push when the platform only gives you request handlers, such as Cloud Run, where a public authenticated endpoint is the natural shape. Push has a stricter requirement: the handler must return 2xx quickly, because a slow endpoint gets concurrent redeliveries.'},
  {'q': 'How do you replay messages after a bad deploy?',
   'a': 'Fix the consumer, seek the subscription back to a timestamp before the bad window, let it reprocess with an idempotent sink, verify, then seek forward if you took a snapshot. The constraint is retention: if the window has expired, the messages are gone and you have to backfill from the source system instead.'},
  {'q': 'What happens to a message that always fails?',
   'a': 'Without a dead letter policy it is redelivered until retention expires, consuming capacity the whole time. With one, it moves to the dead letter topic after the configured attempts, and a subscription on that topic lets you inspect and reprocess it. The retry policy backoff matters too, so a failing downstream is not hammered.'},
  {'q': 'How do you monitor a Pub/Sub consumer?',
   'a': 'Per subscription: oldest unacked message age for lag, undelivered message count for backlog size, and ack latency or delivery attempts for failing work. Publishing metrics will not tell you a consumer is stuck, so the subscription-level metrics are the ones that page. Also alarm on the dead letter subscription, because a growing DLQ is a silent failure elsewhere.'},
  {'q': 'How would you design an event pipeline where one consumer needs every event and another needs a subset?',
   'a': 'One topic, two subscriptions, and a filter on the second: Pub/Sub supports subscription filters on attributes, so the subset consumer does not pay for or receive the rest. If the filter is on the payload rather than attributes, put the routing field in attributes at publish time, because filtering after delivery is just a wasted message.'},
  {'q': 'What would make you choose a queue like SQS or RabbitMQ over Pub/Sub?',
   'a': 'Running outside Google Cloud, needing a work queue with per-message visibility timeouts and priorities, or wanting to operate the broker yourself for cost or compliance reasons. Pub/Sub is strongest when you are on Google Cloud, need fan-out to many independent consumers, and want retention and replay without running anything.'},
 ],
 'practice': [
  {'task': 'Design the subscriptions for an order event consumed by billing, email and analytics, where email can be down for an hour.',
   'good': 'Three subscriptions, each with its own ack deadline and retry policy, a dead letter topic per consumer, and alarms on oldest unacked age per subscription. Email gets a longer retention and a bigger backlog tolerance; billing gets ordered delivery if it applies balance changes in sequence. The producer publishes once and knows nothing about any of it.'},
  {'task': 'A consumer is duplicating side effects during traffic spikes. Diagnose it.',
   'good': 'Compare the ack deadline with the p99 handling time: redelivery before completion is the usual cause. Then check whether the sink is idempotent, because that decides whether duplicates are harmless. Then check flow control, since an unbounded in-flight count turns a slow downstream into a memory problem and more redelivery.'},
  {'task': 'You need to reprocess six hours of events after a transform bug. Write the plan.',
   'good': 'Confirm retention covers the window, fix and deploy the consumer, take note of the current cursor, seek back to the start of the bad window, and let an idempotent sink absorb the overlap. Verify counts against the source, then seek forward to the recorded position. If retention does not cover it, the plan is a backfill from the source, not a replay.'},
 ],
 'next': [
  ['AWS Kinesis', '/#/skill/aws-kinesis'],
  ['SQS', '/#/skill/sqs'],
  ['SNS', '/#/skill/sns'],
  ['Kafka', '/#/skill/kafka'],
 ],
}

COMPANY = [
 {'title': 'Two services and one subscription',
  'context': 'A team added an analytics consumer to an existing order pipeline. Both services pulled from the same subscription, because it was the one that already existed. For a week the numbers looked plausible, then finance noticed that a third of the orders in the analytics table had no corresponding billing record, and the billing team noticed the reverse.',
  'flow': [
   {'step': 'Both consumers pulled from one subscription, so each message went to exactly one of them.',
    'code': """# billing and analytics subscribing to orders-billing"""},
   {'step': 'The counts per consumer added up to the total, which is the tell.',
    'code': """billing_processed + analytics_processed == published"""},
   {'step': 'The fix was one subscription per consumer, with its own cursor and retention.',
    'code': """create_subscription(name="orders-analytics", topic=topic)"""},
   {'step': 'A backlog alarm per subscription replaced the single topic-level dashboard.',
    'code': """oldest_unacked_message_age, per subscription"""}],
  'failures': [
   {'what': 'A subscription was treated as a shared read of a topic.',
    'why': 'A subscription is a queue: one message is delivered to one subscriber, so two services on one subscription split the stream instead of copying it.',
    'fix': 'One subscription per consumer. Fan-out is a property of the topic, not of the subscription.'},
   {'what': 'The gap was invisible for a week.',
    'why': 'Each consumer logged what it processed and nothing compared the two, so a 33 percent loss looked like normal variance in a dashboard nobody reconciled.',
    'fix': 'Reconcile published, processed and stored counts per consumer on a schedule, and alert on the gap.'},
   {'what': 'The new consumer was given the existing subscription because it was there.',
    'why': 'Reusing infrastructure is usually right and here it silently changed the delivery semantics of a production pipeline.',
    'fix': 'Make subscriptions part of the service definition, created by the service that consumes them, so a new consumer cannot attach to someone else queue.'}],
  'question': 'Does every consumer of your events have its own subscription, and would a missing 30 percent show up anywhere?'},
 {'title': 'The duplicate charges during a traffic spike',
  'context': 'A payment consumer acknowledged messages as soon as they arrived and processed them in the background. Under normal load it kept up. During a sale the queue depth grew, in-flight messages were redelivered after the ack deadline, and a few hundred payments were charged twice.',
  'flow': [
   {'step': 'The handler acked before the work was durable.',
    'code': """message.ack()      # cursor advances
charge_card(data)  # ...and this can fail or be redelivered"""},
   {'step': 'The background worker was slower than the ack deadline, so messages came back.',
    'code': """# ack deadline 30s, p99 charge time 45s under load"""},
   {'step': 'The fix acked after the effect, with a dedupe key at the sink.',
    'code': """insert into charges (message_id) values (%s) on conflict do nothing"""},
   {'step': 'The deadline was sized to the p99, and flow control capped in-flight work.',
    'code': """ack_deadline_seconds=300; FlowControl(max_messages=100)"""}],
  'failures': [
   {'what': 'The ack happened before the work.',
    'why': 'Acking advances the cursor, so a crash or a slow worker loses the message for that subscription while the payment may or may not have happened.',
    'fix': 'Ack after the effect is durable, and make the effect idempotent so a redelivery is a no-op.'},
   {'what': 'The ack deadline was shorter than the real processing time.',
    'why': 'Redelivery is time-based, so a slow handler gets the same message again while the first attempt is still running, and the load doubles exactly when the system is struggling.',
    'fix': 'Size the deadline to the p99, and cap in-flight messages with flow control so a slow downstream does not multiply the work.'},
   {'what': 'The sink had no dedupe key.',
    'why': 'At-least-once delivery is a guarantee about delivery, not about effects, so without a key on the message id every redelivery is a second charge.',
    'fix': 'A unique constraint on the message id at the sink, which makes the retry safe rather than lucky.'}],
  'question': 'If every message in your bus were delivered twice right now, what would break?'},
]

PROJECTS = [
 {'title': 'Fan-out with three independent consumers',
  'brief': 'Publish one event type to a topic with three subscriptions, give each its own deadline, retry policy and dead letter topic, and break one consumer to show the others are unaffected.',
  'time': 'An evening',
  'stack': 'Google Cloud Pub/Sub, Python client, three small workers',
  'steps': [
   {'text': 'Create the topic and one subscription per consumer.',
    'code': """create_subscription(name="orders-billing", topic=topic, ack_deadline_seconds=60)"""},
   {'text': 'Add a dead letter topic and a retry policy to each.',
    'code': """dead_letter_policy={"dead_letter_topic": dlq, "max_delivery_attempts": 5}"""},
   {'text': 'Stop one consumer and publish for ten minutes.',
    'code': """-- email backlog grows; billing and analytics stay current"""},
   {'text': 'Restart it and show it catches up without affecting the others.',
    'code': """oldest_unacked_message_age back to normal"""}],
  'done': ['Three subscriptions with independent policies.', 'A stopped consumer that does not affect the others.', 'A dead letter topic that receives a poison message.', 'Per-subscription backlog metrics.'],
  'learn': 'Fan-out is a topic property, and independence is a subscription property. Both are needed for a consumer outage to be a backlog rather than an incident.'},
 {'title': 'An idempotent consumer you can replay',
  'brief': 'Build a consumer with a dedupe table on message id, replay two hours with a seek, and prove the sink ends with the same rows as a single clean pass.',
  'time': 'A weekend',
  'stack': 'Pub/Sub, Postgres, Python',
  'steps': [
   {'text': 'Write the effect and the dedupe key in one transaction.',
    'code': """insert into processed (message_id) values (%s) on conflict do nothing;"""},
   {'text': 'Ack only after the transaction commits.',
    'code': """message.ack()"""},
   {'text': 'Seek back two hours and let it reprocess.',
    'code': """subscriber.seek(request={"subscription": sub, "time": ts})"""},
   {'text': 'Compare row counts and duplicate counts with a clean pass.',
    'code': """-- same rows, zero duplicates"""}],
  'done': ['A replay that leaves the sink identical.', 'A dedupe table that proves duplicates were seen and ignored.', 'A snapshot taken before the replay.', 'A note on the retention window that bounds this.'],
  'learn': 'Replay is only safe with an idempotent sink, and the dedupe key is what makes the second pass a no-op.'},
 {'title': 'Ordering keys with a poison message',
  'brief': 'Publish updates for several order ids with ordering keys, make one message fail permanently, and show the dead letter policy frees the key without stalling the others.',
  'time': 'A weekend',
  'stack': 'Pub/Sub, Python, a failing handler behind a flag',
  'steps': [
   {'text': 'Publish with ordering keys and enable ordering on the subscription.',
    'code': """ordering_key=f"order-{id}"; enable_message_ordering=True"""},
   {'text': 'Make one key fail every time.',
    'code': """if order_id == "order-42": raise RuntimeError("poison")"""},
   {'text': 'Watch the other keys keep flowing while 42 retries.',
    'code': """-- 41, 43, 44 process; 42 retries with backoff"""},
   {'text': 'Let the dead letter policy move it and show 42 resume after the fix.',
    'code': """max_delivery_attempts=5 -> DLQ -> reprocess"""}],
  'done': ['Order preserved per key under concurrent publishers.', 'One key stalled by a poison message, and the others unaffected.', 'A dead letter topic that received it.', 'A note on the retry backoff used.'],
  'learn': 'Ordering keys give per-entity order at the cost of per-entity head-of-line blocking, and the dead letter policy is what bounds that cost.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "practical",
                   "system design", "practical", "practical", "system design", "system design"]

DIAGRAMS = {"concept": {
  'Topics, subscriptions and the fan-out model': {
   'svg': chain([
    {'t': 'A producer publishes', 's': 'one message to a topic', 'f': 'fails here: the producer knows its consumers, so a new one needs a code change'},
    {'t': 'The topic retains it', 's': 'for the retention window', 'f': 'fails here: retention shorter than the worst outage'},
    {'t': 'Each subscription copies', 's': 'its own cursor, its own policy', 'f': 'fails here: two services share one subscription and split the stream'},
    {'t': 'Consumers pull or push', 's': 'and ack within the deadline', 'f': 'fails here: an ack before the work loses the message'},
    {'t': 'Backlog is per subscription', 's': 'and nobody else sees it', 'f': 'fails here: no per-subscription alarm, so a stuck consumer is invisible'},
   ]),
   'caption': 'One publish, three consumers, and the five places fan-out goes wrong.',
   'steps': steps(
    ('A producer publishes', 'sends one message to a topic and forgets it', 'a message with attributes', 'a producer that knows its consumers is a direct call with extra steps: adding a consumer should not touch it'),
    ('The topic retains it', 'holds the message for the retention window', 'a replayable history', 'retention shorter than your worst outage means a bug found late cannot be replayed: set it deliberately'),
    ('Each subscription copies', 'gives every consumer its own cursor', 'independent progress per consumer', 'two services on one subscription split the messages: the counts per consumer add up to the total'),
    ('Consumers pull or push', 'process and acknowledge', 'an advanced cursor', 'an ack before the work is durable loses the message with no error: ack after the effect'),
    ('Backlog is per subscription', 'grows when a consumer falls behind', 'a number only that consumer cares about', 'no per-subscription alarm means a stuck consumer is invisible until retention drops the data')),
  },
  'Delivery guarantees and the ack deadline': {
   'svg': chain([
    {'t': 'A message is delivered', 's': 'to one subscriber', 'f': 'fails here: assumed exactly once, so no dedupe at the sink'},
    {'t': 'The handler works', 's': 'on the effect', 'f': 'fails here: work slower than the deadline, so it is redelivered'},
    {'t': 'It acknowledges', 's': 'within the deadline', 'f': 'fails here: an ack before the commit loses the message'},
    {'t': 'No ack in time', 's': 'means redelivery', 'f': 'fails here: a duplicate effect the sink cannot absorb'},
    {'t': 'The cursor advances', 's': 'per subscription', 'f': 'fails here: a lost message is silent, with no error to alert on'},
   ]),
   'caption': 'The delivery contract, and the five ways a message is lost or duplicated.',
   'steps': steps(
    ('A message is delivered', 'goes to one subscriber of one subscription', 'a message and a deadline', 'assuming exactly once skips the dedupe: at-least-once is the default and the honest assumption'),
    ('The handler works', 'does the effect, which takes time', 'a durable change', 'work slower than the deadline means redelivery while the first attempt runs: size the deadline to the p99'),
    ('It acknowledges', 'advances the cursor for that subscription', 'a message that will not be redelivered', 'an ack before the commit loses it: the ack is the commit point, so it comes after'),
    ('No ack in time', 'redelivers the message', 'a second attempt', 'a duplicate effect the sink cannot absorb: a unique key on the message id makes it a no-op'),
    ('The cursor advances', 'moves independently per subscription', 'progress that no other consumer sees', 'a lost message produces no error: reconciliation counts and dead letter monitoring are the detection')),
  },
}}

VIDEOS = {
 'Topics, subscriptions and the fan-out model': {
  'id': '5NjH6ikuoLo',
  'title': 'Cloud Pub/Sub Overview', 'channel': 'Google Cloud', 'length': '6:28', 'views': '13K',
  'why': 'The official overview of topics, subscriptions and the publish-subscribe model, which is the vocabulary everything else in this page builds on.'},
 'Delivery guarantees and the ack deadline': {
  'id': 'aHc-DOP43a8',
  'title': 'Pub/Sub Best Practices: Subscribing', 'channel': 'Google Cloud Tech', 'length': '3:52', 'views': '7.4K',
  'why': 'Four minutes from the Pub/Sub team on subscribing well: acking, deadlines and flow control. Short and directly about the contract this concept describes.'},
 'Ordering keys and per-key order': {
  'id': 'VoGbvS0LN5I',
  'title': 'Google Cloud PubSub Explained Message Flow from Publish to Delivery', 'channel': 'DataEngineers Academy', 'length': '3:38', 'views': '37',
  'why': 'A 37 view video, and it walks the message flow from publish to delivery, which is the context you need to understand what an ordering key scopes. No good dedicated ordering-key video was found.'},
 'Exactly-once delivery and idempotency': {
  'id': 'V0QXkCosBaI',
  'title': 'Pub/Sub Webinar - Why Retry Queues And Dead Letter Queues Mean More', 'channel': 'Compoze Labs', 'length': '4:16', 'views': '1K',
  'why': 'Talks about retries and duplicates in practice, which is the problem exactly-once delivery claims to reduce and idempotency actually solves. Small channel.'},
 'Dead letter topics and the retry policy': {
  'id': '9J06-jfVr-k',
  'title': 'What is a Dead Letter Queue (DLQ) in Google Cloud Pub/Sub?', 'channel': 'The Pipeline Engineer', 'length': '2:07', 'views': '299',
  'why': 'Two minutes on what a dead letter topic does and when a message goes there, which is the whole mechanism. Small channel.'},
 'Push versus pull subscriptions': {
  'id': 'rILOidZvmX0',
  'title': 'Integrating PubSub Push with Cloud Run', 'channel': 'PracticalGCP', 'length': '3:17', 'views': '1.1K',
  'why': 'Shows the push shape end to end against Cloud Run, including the authenticated endpoint, which is where the ack-fast requirement becomes concrete.'},
 'Retention, replay and snapshots': {
  'id': 'jLI-84UjZLE',
  'title': 'Cloud Pub/Sub in a minute', 'channel': 'Google Cloud Tech', 'length': '1:46', 'views': '144K',
  'why': 'A one minute overview that states the retention and replay model in the fewest words possible. Use it as a refresher before the replay concept, not as a tutorial.'},
 'Flow control, backpressure and the metric to watch': {
  'id': '4rPzFb05PaI',
  'title': 'Cloud Run PubSub Consumer via Pull Subscription', 'channel': 'PracticalGCP', 'length': '33:35', 'views': '9K',
  'why': 'A long build of a pull consumer, which is where flow control and in-flight limits actually get configured. Long, and it shows the settings in place rather than describing them.'},
}
