# -*- coding: utf-8 -*-
"""Deep page: Pub/Sub."""

from diagrams import chain, steps

PAGE = {
 "title": "Pub/Sub",
 "standfirst": "Publish subscribe puts a broker between the thing that knows something happened and the things that care. The publisher stops needing to know who is listening, and the cost moves to the broker: delivery, ordering, duplicates and the slow consumer nobody noticed until the queue backed up.",
 "what": {
  "plain": "A publisher sends a message to a topic. Any number of subscribers receive it, each with its own copy and its own pace. The broker holds the message until it is delivered or expires, and it is the only thing the publisher and the subscribers share. That is the whole idea: the publisher does not know the subscribers, and adding one does not change the publisher. The engineering is in what the broker guarantees, because it decides what the subscriber has to defend against: duplicates, out of order messages, redelivery after a failure, and a backlog that grows faster than it drains.",
  "picture": "A checkout service publishes an order placed event. Six things happen as a result: an email, an invoice, a warehouse pick, a loyalty point, an analytics row, a fraud review. Without a broker the checkout calls six services, waits for the slowest, and fails when one is down. With one, checkout publishes and returns, and each consumer takes the event at its own pace. The first incident teaches the second lesson: the analytics consumer falls an hour behind and the topic retains three days, which is fine, and the warehouse consumer silently drops a message, which is not.",
  "aside": "The mental model: a topic is a log with many independent readers, or a queue with one shared reader, and the difference between those two is the most consequential choice in the design. Almost every pub/sub incident is that choice made by accident.",
 },
 "why": {
  "problem": "A service that has to notify six others becomes coupled to all six: it knows their addresses, it waits on their latency, and it fails when they fail. Adding the seventh means changing the publisher. Pub/sub inverts that: the publisher states a fact once, and anyone who cares subscribes. It also gives you a buffer, so a slow consumer stops being a slow request, and a replay path, so a consumer that was wrong can be fixed and re-run.",
  "before": "Before brokers, the same job was a cron job reading a table for changes, or a service calling the others in sequence. The table polling version worked and had a lag nobody could state; the sequential version was simple and made every downstream service part of the checkout's availability. The broker made the fan-out explicit and gave the lag a number, which is the same improvement CQRS brings to a read model: naming the asynchrony makes it manageable.",
  "aside": "In an interview, the questions are about guarantees and about the slow consumer. Anyone can draw a topic with three arrows. The person who can say what happens when a consumer dies mid-batch, or why a queue is not a topic, has run one in production.",
 },
 "concepts": [
  {"name": "The publish subscribe model: a broker between producers and consumers",
   "body": "A publisher writes to a topic and does not know or care who reads it. A subscriber registers an interest and receives messages, at its own pace, with its own failure handling. The broker sits between them and is the only shared dependency. Three properties follow from that arrangement, and all three are the reason people adopt it: decoupling, so adding a consumer is not a change to the publisher; buffering, so a slow consumer does not slow the producer; and replay, so a consumer can be rebuilt by reading history again. The price is that the publisher no longer knows whether anything happened as a result, so the system needs a way to observe the consumers rather than the calls.",
   "code": r'''# the publisher states a fact, once, and does not wait
producer.send("orders", key=order.id, value={
    "event": "order.placed", "order_id": order.id, "amount": order.total})

# a consumer subscribes, at its own pace, with its own failure handling
for msg in consumer.subscribe("orders", group="warehouse"):
    handle(msg)
    consumer.commit(msg)

# and the thing the publisher lost: visibility into the consumers
# consumer group lag, per partition, is the number to watch''',
   "lang": "python"},
  {"name": "Topics, subscriptions and fan-out",
   "body": "In a topic, every subscription gets every message: three consumers means three copies, each with its own position. In a queue, one message goes to one consumer, so three consumers share the work. That single distinction decides most designs. A topic is right when several things must all happen: email, invoice, warehouse. A queue is right when one thing must happen and you want to spread the load: image resizing, report generation. Many systems need both, and the usual shape is a topic for the fact and a queue behind each consumer's work, which is what a subscription with a work queue does in the cloud brokers.",
   "code": r'''# topic semantics: every subscriber gets every message
# orders -> email, invoice, warehouse, analytics   (four copies)

# queue semantics: one consumer group shares the work
# orders.warehouse -> 4 worker instances, each gets a share

# and the common shape: a topic for the fact, a queue for the work
# SNS topic -> three SQS queues (one per consumer), each with its own retry policy
aws sns subscribe --topic-arn $TOPIC --protocol sqs --notification-endpoint $WAREHOUSE_Q''',
   "lang": "bash"},
  {"name": "Pub/sub against a queue: the two questions that decide",
   "body": "Two questions settle the choice. Does every consumer need every message, or does the work need spreading? And does the consumer need to look back, or only forward? A topic that retains history answers yes to looking back, which is what makes replay and a rebuilt consumer possible; a queue that deletes on acknowledgement does not. Everything else is detail. The failure that follows from getting this wrong is specific: a queue used as a topic silently distributes the email event to the invoice consumer, and a topic used as a queue processes every message four times.",
   "code": r'''# question 1: does every consumer need every message?
#   yes -> topic (subscriptions, fan-out)
#   no  -> queue (competing consumers, one copy)
# question 2: does a consumer need history, or a replay?
#   yes -> a log with retention and offsets (Kafka, Kinesis)
#   no  -> a queue with acknowledgement and visibility timeout (SQS, RabbitMQ)

# the symptom of getting it wrong:
# "the invoice service sent the email"   -> a queue used as a topic
# "the email went out four times"        -> a topic used as a queue''',
   "lang": "bash"},
  {"name": "Delivery guarantees: at most once, at least once, effectively once",
   "body": "A broker can promise to deliver a message at most once, at least once, or claim exactly once. At most once loses messages when something fails, and is only acceptable for data you can afford to miss. At least once is what most brokers actually give: the message is delivered again if the acknowledgement did not arrive, so duplicates are normal and the consumer must handle them. Exactly once is a claim about a specific combination of broker, consumer and sink, and it usually means the consumer's write is idempotent or transactional, not that duplicates never exist. The practical rule: assume at least once, and make every consumer idempotent, which is a property of your code rather than of the broker.",
   "code": r'''# at least once, with an idempotent write: the combination that works
def handle(msg):
    key = msg.headers["idempotency_key"]           # the producer sets this
    if not seen.try_claim(key):                    # a unique constraint, not a read
        return                                     # already processed, skip
    with db.transaction():
        apply(msg)                                 # the effect
        seen.mark_done(key)                        # the same transaction

# the read-then-write version races and is the classic duplicate bug
# if not exists(key): insert(key, value)                  <- two consumers, both pass''',
   "lang": "python"},
  {"name": "Ordering, duplicates and idempotent consumers",
   "body": "A broker orders messages within a partition, not across a topic, so ordering is something you get by choosing a key. Every message for one order goes to one partition, which means one consumer processes them in order and no two consumers see the same order at once. That is the design: choose the key that defines the order you need, and accept that the key also decides your parallelism. A single key means a single consumer, which is the ceiling on throughput for that key, and it is why a hot key in a partitioned topic looks exactly like a skew problem in a batch job. Duplicates come from redelivery, and the defence is an idempotent consumer with a uniqueness constraint rather than a read before write.",
   "code": r'''# the key decides ordering and parallelism together
producer.send("orders", key="o_4471", value=event)   # per order ordering, parallel across orders
producer.send("orders", key=None, value=event)       # round robin: no ordering at all

# the ceiling: one key, one partition, one consumer
# a hot key (one huge customer) is a throughput ceiling, not a broker problem

# and the consumer's idempotency, with a constraint rather than a check
create table processed (idempotency_key text primary key, done_at timestamptz);''',
   "lang": "python"},
  {"name": "Failure modes: the slow consumer, the poison message, the broker",
   "body": "Three failures account for most pub/sub incidents. The slow consumer: it falls behind, the backlog grows, and if retention is shorter than the backlog it starts losing messages, so the alert is consumer lag against retention rather than against a fixed number. The poison message: one message the consumer cannot process, retried forever, blocking its partition, so the fix is a retry limit and a dead letter queue with the payload kept. The broker itself: less common and much worse, because every producer blocks or buffers, so the decision is whether producers fail fast or spool to disk, and either way it is a decision to make before it happens.",
   "code": r'''# lag against retention, which is the alert that matters
# 3 days retention, lag at 2.4 days -> 4 hours from data loss
consumer_lag_seconds / retention_seconds > 0.8

# the poison message: bounded retries, then a dead letter queue
max_attempts: 5
dead_letter_queue: orders.dlq        # with the payload, so it can be replayed

# the broker outage: decide now, not at 03:00
#   fail fast: producers return an error, the user sees it
#   spool:     producers write to disk and retry, the user does not''',
   "lang": "yaml"},
  {"name": "Designing a broker: partitions, offsets and retention",
   "body": "A log based broker stores messages in partitions, gives each consumer group an offset per partition, and keeps messages for a retention period regardless of whether they were read. Those three properties produce the useful capabilities: replay by resetting an offset, independent consumers at their own pace, and a rebuilt consumer that reads history. They also produce the design constraints. Partition count is fixed in most brokers and sets your maximum parallelism. Retention sets both your replay window and your disk bill. And the offset is the consumer's responsibility, which is why committing it at the right moment, after the effect rather than before, is the difference between a duplicate and a loss.",
   "code": r'''# the three properties, and what each one costs
# partitions: 24 -> max 24 consumers in a group; changing it later remaps keys
# offset:     per consumer group, per partition; commit after the effect
# retention:  7 days -> replay window is 7 days, disk is messages x 7 days

# replay: reset the group's offsets and read again
kafka-consumer-groups --bootstrap-server $B --group warehouse --reset-offsets \
  --to-datetime 2026-12-19T00:00:00Z --topic orders --execute''',
   "lang": "bash"},
  {"name": "When not to use pub/sub",
   "body": "Pub/sub is wrong when the caller needs an answer, because a broker gives you a receipt rather than a result, and a request that must return a value belongs in a request. It is wrong for a single consumer that needs strict ordering and no fan-out, where a database table and a worker are simpler and give you the state you can query. It is wrong when the volume is tiny and the operational cost of a broker is larger than the problem, which for a few hundred messages a day is often true. And it is wrong as a way to avoid designing an interface: a topic with an unstructured payload is an API with no contract, and it will break a consumer that nobody knew existed.",
   "code": r'''# the questions that rule it out
# does the caller need a result?        -> request, not a message
# one consumer, strict order, no fan-out? -> a table and a worker
# under a few hundred messages a day?   -> the broker costs more than it saves
# no schema for the payload?            -> you have an API without a contract

# the schema is the contract, and it needs versioning like any API
{"type": "order.placed", "version": 3, "payload": {"order_id": "o_4471"}}''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The order that was charged twice",
   "problem": "A checkout publishes an order placed event and a payment service charges the card. A broker redelivery after a consumer restart charges a customer twice. The support team finds out from the customer, and the finance reconciliation finds four more.",
   "steps": [
    {"text": "Confirm the shape, which is a duplicate rather than a distinct order.",
     "code": r'''select order_id, count(*) from payments group by 1 having count(*) > 1;
-- 5 orders, each with two charges 90 seconds apart''',
     "lang": "sql"},
    {"text": "Read the consumer, and find the read-before-write that races.",
     "code": r'''if not payments.exists(order_id):      # two consumers both pass this
    payments.charge(order_id)''',
     "lang": "python"},
    {"text": "Make the effect idempotent with a uniqueness constraint, in the same transaction as the write.",
     "code": r'''with db.transaction():
    db.execute("insert into processed (key) values (?)", [msg.id])   # raises if seen
    charge_card(order_id)
# a redelivery hits the constraint, the transaction rolls back, nothing charged''',
     "lang": "python"},
    {"text": "Set the producer's idempotency key, so the duplicate is detectable rather than merely tolerated.",
     "code": r'''producer.send("orders", key=order.id,
              headers={"idempotency_key": f"charge-{order.id}"}, value=payload)''',
     "lang": "python"},
    {"text": "Refund the duplicates and check the mechanism is the only cause.",
     "code": r'''-- refund the 5 duplicate charges, then run a week with zero duplicates''',
     "lang": "sql"}],
   "final": "A uniqueness constraint inside the transaction, an idempotency key from the producer, and a refund for the five customers who found it first."},
  {"title": "The consumer that fell behind and started losing messages",
   "problem": "An analytics consumer falls behind during a sale. The topic retains three days, the consumer's lag grows past that, and the oldest messages are deleted before it reads them. Nothing errors, and the numbers are simply missing for two hours.",
   "steps": [
    {"text": "Measure lag in time rather than in messages, because retention is in time.",
     "code": r'''# lag 41,200,000 messages, throughput 900/s
# 41.2M / 900 = 12.7 hours behind; retention is 3 days -> not yet losing
# two days later: 60 hours behind -> losing''',
     "lang": "bash"},
    {"text": "Alert on lag against retention, which is the only threshold that predicts loss.",
     "code": r'''consumer_lag_seconds / retention_seconds > 0.8    # page before loss, not after''',
     "lang": "yaml"},
    {"text": "Raise throughput first: the consumer was doing one message per transaction.",
     "code": r'''# before: 900 msg/s, one commit each
# after:  batch of 500, one commit per batch -> 11,000 msg/s''',
     "lang": "python"},
    {"text": "Scale the consumer group, which means the partitions must allow it.",
     "code": r'''# 12 partitions, 4 consumers -> 8 consumers is possible, 16 is not
# adding consumers beyond the partition count does nothing''',
     "lang": "bash"},
    {"text": "Accept the gap and backfill it, because a lag that exceeded retention is data loss, not a delay.",
     "code": r'''# replay from the source for the missing window, into the same table
# then reconcile the count for the two hours against the source''',
     "lang": "bash"}],
   "final": "Lag measured in time against retention, a batched consumer eleven times faster, a consumer group scaled to the partition count, and an honest backfill for the window that was lost."},
  {"title": "The email that the invoice service sent",
   "problem": "A team puts an SQS queue in front of four consumers so each gets the order event. In practice the invoice service sends the confirmation email, the warehouse writes the analytics row, and behaviour changes daily. Every consumer is correct in isolation.",
   "steps": [
    {"text": "Recognise the symptom, which is the textbook one: a queue used where a topic was needed.",
     "code": r'''# SQS: one message, one consumer. four consumers share the work.
# each message is delivered once, to whichever consumer polls first''',
     "lang": "bash"},
    {"text": "Switch to a topic with one queue per consumer, so every consumer gets every message.",
     "code": r'''aws sns create-topic --name orders
for q in email invoice warehouse analytics; do
  aws sqs create-queue --queue-name "$q"
  aws sns subscribe --topic-arn $TOPIC --protocol sqs --notification-endpoint "$q"
done''',
     "lang": "bash"},
    {"text": "Give each queue its own retry policy and dead letter queue, because the consumers fail differently.",
     "code": r'''# email: 3 retries, DLQ after 5 minutes
# warehouse: 10 retries, DLQ after an hour, it is a flaky API''',
     "lang": "yaml"},
    {"text": "Add a schema to the message, so a consumer cannot be surprised by a field it did not expect.",
     "code": r'''{"type": "order.placed", "version": 1,
 "payload": {"order_id": "o_4471", "amount": 4500, "currency": "INR", "lines": []}}''',
     "lang": "json"},
    {"text": "Verify by publishing one event and counting four deliveries, one per consumer.",
     "code": r'''# publish one test event, then check each queue's received count is 1''',
     "lang": "bash"}],
   "final": "A queue replaced with a topic and four subscriptions, per consumer retry policies, and a schema on the message so the contract is explicit."},
  {"title": "The hot key that capped throughput",
   "problem": "A topic is partitioned by customer id for ordering. One enterprise customer accounts for 40 percent of traffic. That customer's partition is saturated, its consumer is permanently behind, and adding partitions does not help because the key always hashes to the same one.",
   "steps": [
    {"text": "Confirm the distribution, which is a query over the keys rather than a guess.",
     "code": r'''select key, count(*) c from orders_stream group by 1 order by c desc limit 3;
-- acme-corp  4,100,000
-- (next)        90,000''',
     "lang": "sql"},
    {"text": "Decide what ordering that key actually needs, which is usually per entity rather than per customer.",
     "code": r'''# does acme-corp need global order, or order per order id?
# per order id: key = order_id, and the hot customer spreads across partitions''',
     "lang": "bash"},
    {"text": "If global order is genuinely required, split the key deliberately and merge downstream.",
     "code": r'''key = f"{customer_id}:{order_id % 8}"     # 8 sub streams
# and the consumer re-sequences per customer where it matters''',
     "lang": "python"},
    {"text": "Re-measure the partition skew after the change.",
     "code": r'''# max partition share: 41% -> 6%
# consumer lag p99: 40 min -> 30 s''',
     "lang": "bash"}],
   "final": "A hot key found in the key distribution, the ordering requirement narrowed to what it actually was, and partition skew down from 41 percent to 6."},
 ],
 "mistakes": [
  {"title": "Using a queue where a topic was needed",
   "wrong": r'''# one SQS queue, four consumers, each expecting every message''',
   "right": r'''# one SNS topic, four queues, one subscription each''',
   "why": "A queue delivers each message to one consumer, so four consumers share the work rather than each receiving a copy, and which one gets a given message is whichever polls first. The result is behaviour that changes daily and is impossible to reproduce. You find it as an invoice service sending emails. Decide first whether every consumer needs every message, and choose topic or queue on that answer rather than on which service you already have."},
  {"title": "A consumer that checks before it writes",
   "wrong": r'''if not exists(order_id): charge(order_id)''',
   "right": r'''with db.transaction():
    insert into processed (key) values (?)   # unique constraint does the work
    charge(order_id)''',
   "why": "Redelivery is normal in an at least once broker, and a read before write has a window where two consumers both see nothing and both charge. It passes every test with one consumer and fails the first time two run, which is when it scales. You find it as a duplicate charge or a duplicate email after a restart. Make the effect idempotent with a uniqueness constraint inside the same transaction as the effect, and never with a separate check."},
  {"title": "Alerting on lag in messages",
   "wrong": r'''consumer_lag_messages > 10000''',
   "right": r'''consumer_lag_seconds / retention_seconds > 0.8''',
   "why": "Messages are not the unit that loses data, retention is. A lag of ten thousand messages is nothing at eleven thousand per second and is a day at a hundred per second, and the number that predicts loss is how far behind the consumer is in time compared with how long the broker keeps messages. You find it as a gap in the data with no alert having fired. Alert on the ratio of lag to retention, and keep the messages number as a diagnostic."},
  {"title": "No dead letter queue",
   "wrong": r'''# retry forever, because the message must be processed''',
   "right": r'''# bounded retries, then a dead letter queue with the payload kept''',
   "why": "One message the consumer cannot parse blocks its partition and every message behind it, so a single bad payload stops a whole stream and the retry loop hides it as a slow consumer. You find it as a lag that grows while the consumer is busy and healthy. Bound the retries, route the message to a dead letter queue with its payload, alert on the queue depth, and replay after the fix."},
  {"title": "No schema on the message",
   "wrong": r'''{"order": 8821, "amt": 4500}''',
   "right": r'''{"type": "order.placed", "version": 1, "payload": {"order_id": "o_4471", "amount": 4500, "currency": "INR"}}''',
   "why": "A topic with an unstructured payload is a public API with no contract, and a producer can change a field name without knowing who reads it, because it does not know who reads it. The break appears in a consumer that nobody remembered, days later. You find it as a consumer that starts receiving nulls after an unrelated release. Put a type and a version in every message, keep changes additive, and treat the schema as the contract it is."},
 ],
 "interview": [
  {"q": "What does pub/sub actually decouple?",
   "a": "The publisher from the subscribers: it does not know how many there are, where they run, or what they do with the message. That is what lets a new consumer be added without touching the publisher, and what lets a slow consumer stop slowing the request that produced the event. What it does not decouple is the data contract. The message shape is an interface, and a producer that changes it breaks consumers it has never heard of, so the schema has to be versioned and treated as an API."},
  {"q": "Topic or queue: how do you decide?",
   "a": "Two questions. Does every consumer need every message, or does the work need spreading across workers? And does a consumer need to look back, or only forward? Every consumer needs every message means a topic with a subscription each. Work needs spreading means a queue with competing consumers. Looking back means a log with retention and offsets, which is what makes replay and a rebuilt consumer possible. Most production systems use both: a topic for the fact, and a queue behind each consumer for its work."},
  {"q": "What delivery guarantee can you actually get, and what do you do about it?",
   "a": "Assume at least once. At most once loses messages on failure, and exactly once is a claim about a specific broker, consumer and sink combination, usually implemented as an idempotent or transactional write rather than as the absence of duplicates. So the design assumption is duplicates are normal: every consumer has an idempotency key from the producer and a uniqueness constraint in the same transaction as its effect. That is a property of the code, and it works with any broker, which is why I prefer it to relying on a broker's exactly once mode."},
  {"q": "How do you get ordering?",
   "a": "By choosing a key, because a broker orders within a partition and not across a topic. Every message for one entity goes to one partition, so one consumer processes them in order. That choice also sets the parallelism ceiling: one key means one partition and one consumer, and a hot key is a throughput cap that adding partitions does not fix. So the question is what the ordering requirement actually is, per customer or per order, and usually narrowing it to the entity that matters spreads the hot key across partitions without losing the order anyone needed."},
  {"q": "A consumer is falling behind. What do you do?",
   "a": "First convert the lag to time and compare it with retention, because that ratio tells you whether you are slow or losing data. Then raise throughput: batch the consumer, commit once per batch rather than per message, and remove the per message round trips that dominate. Then scale the consumer group, which only works up to the partition count. If the lag already exceeded retention, the gap is data loss and needs a backfill from the source rather than a faster consumer. And the alert afterwards is on lag against retention, not on a message count."},
  {"q": "What is a poison message and how do you handle it?",
   "a": "A message the consumer cannot process, which it will therefore retry forever, blocking its partition and everything behind it. The handler is bounded retries with a dead letter queue that keeps the payload, an alert on the dead letter depth, and a replay path after the fix. The reason it matters is that it presents as a slow consumer, so without a dead letter queue the diagnosis is a long detour. And the payload matters: a dead letter queue with only the message id is a message you cannot replay."},
  {"q": "How do you make a consumer replayable?",
   "a": "By making it a function of the message and nothing else, with its effects idempotent, so reading the same messages again produces the same state. Then the mechanics are a stored offset per consumer group, retention long enough to cover the replay you might need, and a way to reset the offsets to a timestamp. The design constraint is that the consumer must not depend on wall clock time or on state that is not in the message, because a replay will not reproduce either."},
  {"q": "What happens when the broker is unavailable?",
   "a": "Every producer blocks or buffers, and that is a decision to make in advance rather than during the outage. Fail fast means the producer returns an error and the user sees it, which is honest and keeps the system consistent. Spool to disk means the producer keeps accepting work and retries, which keeps the user happy and risks a long recovery and duplicate sends. Either is defensible, and the worst outcome is the default, which is usually a producer that blocks a request thread until a timeout nobody tuned."},
  {"q": "Would you use pub/sub for a request that needs an answer?",
   "a": "No. A broker gives the publisher a receipt, not a result, so a caller that needs an answer either polls for one or gets a callback, and both are more complex than a request. Pub/sub earns its place when the publisher genuinely does not need to know the outcome: a notification, an analytics event, a downstream projection. When the caller needs the result, use a request, and reserve the broker for the side effects that can happen afterwards."},
  {"q": "Design the event backbone for an e-commerce platform.",
   "a": "One topic per domain fact, keyed by the entity that needs ordering, with a schema and a version in every message. Checkout publishes order placed and returns; the consumers are a topic with a subscription per consumer for the fan-out facts, and each subscription has its own queue, retry policy and dead letter queue. Payment is the exception: it needs a result, so it is a synchronous call inside checkout, not a message. Every consumer is idempotent with an idempotency key and a uniqueness constraint, because delivery is at least once. Retention is long enough to rebuild a projection, which sets the disk bill, and the alert that matters is consumer lag as a fraction of retention. Then the operational pieces: a schema registry so a producer cannot ship an incompatible change, dead letter queues with payloads, and a documented replay procedure per consumer."},
 ],
 "practice": [
  {"task": "Build a topic with two independent consumers and prove each gets every message.",
   "good": "One topic and two subscriptions, each with its own consumer and offset. A published test event counted once in each consumer's output. And the contrast recorded: the same setup with a queue delivers the message to one consumer only, which is the mistake this exercise exists to make visible."},
  {"task": "Make a consumer idempotent and prove it with a deliberate redelivery.",
   "good": "An idempotency key set by the producer, and a uniqueness constraint inserted in the same transaction as the effect. A test that delivers the same message twice and asserts one effect, not two. And the failing version kept as a comment or a test, so the read-before-write race is documented rather than repeated."},
  {"task": "Instrument a consumer so a stall and a backlog are both visible.",
   "good": "Consumer lag in seconds alongside retention, with an alert at 80 percent of retention. A throughput number, so a slow consumer is distinguishable from a burst. Dead letter queue depth with an alert. And a replay procedure that has been run once, with its duration recorded."},
 ],
 "next": [
  ["Apache Kafka documentation: topics, partitions, consumer groups and offsets", "https://kafka.apache.org/documentation/#intro_concepts_and_terms"],
  ["AWS: SNS topics, SQS queues and the fan-out pattern", "https://docs.aws.amazon.com/sns/latest/dg/welcome.html"],
  ["Google Cloud Pub/Sub documentation: delivery guarantees and ordering", "https://cloud.google.com/pubsub/docs/overview"],
  ["Confluent: designing events, schemas and compatibility", "https://developer.confluent.io/courses/event-design/intro/"],
 ],
}
COMPANY = [{
 "title": "An order placed event with six consumers",
 "context": "An e-commerce platform's checkout calls six services synchronously: email, invoice, warehouse, loyalty, analytics, fraud. Checkout latency is the sum of all six, a slow warehouse API makes checkout slow, and adding the seventh consumer means changing checkout. The team moves the side effects to a broker.",
 "flow": [
  {"step": "Publish one fact from checkout and return, keeping only the calls that need a result synchronous",
   "code": r'''# synchronous and stays that way: payment authorisation (checkout needs the answer)
# asynchronous: email, invoice, warehouse, loyalty, analytics, fraud review
producer.send("orders", key=order.id, headers={"idempotency_key": order.id},
              value={"type": "order.placed", "version": 1, "payload": order.as_dict()})''',
   "lang": "python"},
  {"step": "One topic, one subscription per consumer, so every consumer gets every order",
   "code": r'''# orders topic -> 6 subscriptions, each with its own consumer group and offset
# not one queue: that would deliver each order to exactly one consumer''',
   "lang": "bash"},
  {"step": "Give each consumer its own retry policy and dead letter queue, because they fail differently",
   "code": r'''# email: 3 attempts, DLQ after 5 min
# warehouse: 10 attempts, DLQ after 1 hour (a flaky third party API)
# analytics: 3 attempts, DLQ after 10 min''',
   "lang": "yaml"},
  {"step": "Make every consumer idempotent, because delivery is at least once",
   "code": r'''with db.transaction():
    db.execute("insert into processed (key) values (?)", [msg.idempotency_key])
    send_email(order)''',
   "lang": "python"},
  {"step": "Alert on lag against retention and on dead letter depth, which are the two ways this fails quietly",
   "code": r'''consumer_lag_seconds / retention_seconds > 0.8
dlq_depth > 0 for 15m''',
   "lang": "yaml"}],
 "failures": [
  {"what": "Checkout latency improved, and customers started receiving two confirmation emails",
   "why": "The email consumer restarted during a deploy, the broker redelivered the batch, and the consumer's handler was a plain send with no idempotency. The synchronous version had hidden this because a call could not be delivered twice.",
   "fix": "An idempotency key from checkout and a uniqueness constraint in the same transaction as the send. A deliberate redelivery test in CI, which now fails if the effect happens twice."},
  {"what": "The warehouse stopped receiving orders for two hours and nothing alerted",
   "why": "The consumer hit a message it could not parse, retried it forever, and blocked its partition. Lag grew, but the only alert was on the consumer process being down, and the process was up and busy.",
   "fix": "Bounded retries with a dead letter queue that keeps the payload, an alert on dead letter depth, and an alert on lag as a fraction of retention so a blocked partition is visible as a backlog rather than as a healthy process."},
 ],
 "question": "Which of these six consumers would you keep synchronous, and what makes that one different?",
}, {
 "title": "A telemetry pipeline that could not keep up",
 "context": "A device platform ingests 40,000 events a second from field devices into a log based broker. Three consumers read it: a real time dashboard, a billing aggregator, and a long term archive. During a firmware rollout the event rate triples, the dashboard consumer falls behind by two hours, and the archive consumer starts losing data because the lag exceeded retention.",
 "flow": [
  {"step": "Measure lag in time against retention per consumer, because the three consumers have different risks",
   "code": r'''# dashboard: lag 2h, retention 24h  -> slow but safe
# archive:   lag 26h, retention 24h -> losing data now
# billing:   lag 40m, retention 24h -> safe''',
   "lang": "bash"},
  {"step": "Protect the archive first, since it is the one losing data and everything else can be rebuilt from it",
   "code": r'''# raise retention to 72h as an emergency measure
# and scale the archive consumer group to the partition count''',
   "lang": "bash"},
  {"step": "Fix the throughput: batch the consumers and commit per batch rather than per message",
   "code": r'''# before: 1,200 events/s per consumer, one commit each
# after:  batch of 1,000, one commit per batch -> 18,000 events/s''',
   "lang": "python"},
  {"step": "Partition by device id so a firmware rollout's hot devices do not saturate one partition",
   "code": r'''# 48 partitions, keyed by device_id
# max partition share after rekeying: 3.1 percent''',
   "lang": "bash"},
  {"step": "Put the lag ratio on a dashboard per consumer, so the next rollout is visible before it loses data",
   "code": r'''# consumer_lag_seconds / retention_seconds, per consumer group, alerted at 0.8''',
   "lang": "yaml"}],
 "failures": [
  {"what": "The archive lost two hours of events during a firmware rollout and the billing total for that period was understated",
   "why": "The archive consumer's lag exceeded retention, so the broker deleted events before it read them. Nothing errored: the consumer was healthy, just behind, and the only alert was on process availability.",
   "fix": "Retention raised to 72 hours, consumers batched and scaled to the partition count, and the alert changed to lag as a fraction of retention, which would have fired six hours before the loss."},
  {"what": "The dashboard consumer was rebuilt from the archive and showed different totals from the live path",
   "why": "The two consumers applied different deduplication: the live one keyed on device and second, the rebuilt one on event id only, so a device that sent twice in one second was counted once live and twice in the rebuild.",
     "fix": "One deduplication rule defined in a shared library and used by both paths, and a nightly comparison between the live aggregate and the rebuilt one for the previous day."},
 ],
 "question": "If retention costs money and lag is the risk, how would you decide the retention for each topic?",
}]
PROJECTS = [
 {"title": "A topic with two consumers, and the queue that would have been wrong",
  "brief": "Build a topic with two independent consumers, then build the same thing with a queue and show what breaks.",
  "time": "An evening.",
  "stack": "Kafka, RabbitMQ, Redis pub/sub, or a cloud topic and queue.",
  "steps": [
   {"text": "Publish ten events to a topic with two subscriptions and count what each consumer received.",
    "code": r'''# topic: consumer A 10, consumer B 10
producer.send("events", key="k", value={"n": n})''',
    "lang": "python"},
   {"text": "Publish the same ten to one queue with two consumers and count again.",
    "code": r'''# queue: consumer A 6, consumer B 4  <- the work was shared, not copied''',
    "lang": "bash"},
   {"text": "Write down which of your real use cases needs which, with the reason.",
    "code": r'''# fan-out fact: needs a topic
# work spreading: needs a queue
# the mistake: a queue because it was the service you already had''',
    "lang": "bash"},
   {"text": "Add a schema and a version to the message, and a consumer that rejects an unknown version.",
    "code": r'''if msg["version"] > 1: raise UnsupportedVersion(msg["version"])''',
    "lang": "python"},
  ],
  "done": ["A topic with two consumers each receiving all ten events", "A queue with the same events split between consumers",
           "A written rule for which to use", "A versioned message with a rejected unknown version"],
  "learn": "That topic and queue are different delivery semantics, not different products, and the choice is about who needs a copy."},
 {"title": "An idempotent consumer with a redelivery test",
  "brief": "Make a consumer safe to deliver twice, and prove it with a test that does exactly that.",
  "time": "A weekend.",
  "stack": "A broker, a database with a unique constraint, a test harness.",
  "steps": [
   {"text": "Set an idempotency key on the producer, derived from the business operation.",
    "code": r'''producer.send("payments", key=str(order_id), value={"idempotency_key": f"charge-{order_id}"})''',
    "lang": "python"},
   {"text": "Claim the key inside the same transaction as the effect, with a constraint rather than a check.",
    "code": r'''with db.transaction():
    db.execute("insert into processed (key) values (?)", [key])   # unique
    charge(order_id)''',
    "lang": "python"},
   {"text": "Deliver the same message twice in a test and assert one effect.",
    "code": r'''publish(msg); publish(msg)
assert charges.count(order_id) == 1''',
    "lang": "python"},
   {"text": "Also test the concurrent case, because that is the one the read-before-write version passes.",
    "code": r'''# two consumers, same message, at the same time
# expect: one charge, one constraint violation, no error surfaced to the user''',
    "lang": "bash"},
  ],
  "done": ["A producer set idempotency key", "A transactional claim with a constraint", "A sequential redelivery test",
           "A concurrent redelivery test", "A note on why the read-before-write version fails"],
  "learn": "That idempotency is a database constraint and a transaction boundary, not a check in application code."},
 {"title": "Lag and dead letter monitoring for a consumer group",
  "brief": "Instrument a consumer so a backlog, a stall and a poison message are all visible before they cost data.",
  "time": "An evening.",
  "stack": "A broker with consumer groups, a metrics system, a dashboard.",
  "steps": [
   {"text": "Export lag in seconds and the topic's retention, and compute the ratio.",
    "code": r'''lag_ratio = consumer_lag_seconds / retention_seconds
# alert at 0.8, page at 0.9''',
    "lang": "python"},
   {"text": "Export throughput and the dead letter depth, so a stall and a flood are distinguishable.",
    "code": r'''consumer_messages_per_second
dlq_depth{queue="orders.dlq"}''',
    "lang": "python"},
   {"text": "Alert on the ratio and on dead letter depth, and test both by breaking the consumer on purpose.",
    "code": r'''# 1. pause the consumer -> lag ratio alert
# 2. send an unparseable message -> dlq depth alert, partition blocked''',
    "lang": "bash"},
   {"text": "Write the replay procedure and run it once, timed.",
    "code": r'''# reset offsets to a timestamp, replay, record the duration
# that duration is the recovery objective''',
    "lang": "bash"},
  ],
  "done": ["A lag ratio metric with an alert", "Throughput and dead letter depth", "Two deliberate failures with the alerts seen",
           "A replay procedure with a measured duration"],
  "learn": "That a consumer fails by falling behind rather than by erroring, so the alert has to be about the ratio of lag to retention."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "fundamentals", "practical",
 "practical", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "The publish subscribe model: a broker between producers and consumers": {
  "svg": chain([
   {"t": "Publisher", "s": "states a fact once and does not wait", "f": "fails here: the publisher also awaits a result, and the broker is a slow request"},
   {"t": "Topic", "s": "the fact, with a key that decides ordering", "f": "fails here: no key, so ordering is arbitrary and duplicates arrive in any order"},
   {"t": "Broker", "s": "stores and delivers, and is the only shared dependency", "f": "fails here: the broker is down and every producer blocks on a default timeout"},
   {"t": "Subscriptions", "s": "one per consumer, each with its own offset", "f": "fails here: one queue for four consumers, so each message reaches only one of them"},
   {"t": "Consumer", "s": "processes at its own pace, idempotently", "f": "fails here: a redelivery is processed twice and the effect happens twice"},
   {"t": "Observability", "s": "lag, throughput, dead letters, per consumer group", "f": "fails here: lag grows past retention and the broker deletes what was never read"},
  ]),
  "caption": "The path of one fact through a broker, and the six places it stops being reliable.",
  "steps": steps(
   ("Publisher", "writes a fact and returns, which is the decoupling the pattern exists for", "a message on a topic with a key and an idempotency header", "when the publisher also waits for a result, the broker is a slower and less reliable function call, and a request would have been the right shape"),
   ("Topic", "names the fact, and the key decides which partition it lands in", "a partitioned, retained log", "with no key the messages round robin, so two events for the same order can be processed in either order and the last one wins at random"),
   ("Broker", "holds messages until delivered or expired, and is the only shared dependency", "partitions, offsets and a retention policy", "an unavailable broker blocks every producer, and the default behaviour is a request thread waiting on a timeout nobody tuned"),
   ("Subscriptions", "give each consumer an independent copy and its own position", "one subscription and offset per consumer group", "a single queue shared by four consumers delivers each message to exactly one of them, and the resulting behaviour changes daily"),
   ("Consumer", "processes at its own pace, which is why a slow consumer no longer slows the producer", "effects applied to a database, with a committed offset", "an at least once broker redelivers after any failure, so a consumer without an idempotency key performs the effect twice"),
   ("Observability", "is what replaces the publisher's knowledge of whether anything happened", "lag in seconds against retention, throughput, dead letter depth", "lag that exceeds retention means the broker deleted messages that were never read, and the symptom is missing data with no error"),
  ),
 },
 "Delivery guarantees: at most once, at least once, effectively once": {
  "svg": chain([
   {"t": "Produce", "s": "the message is written to a partition", "f": "fails here: the write is acknowledged locally and lost on a broker failover"},
   {"t": "Deliver", "s": "the consumer receives the message", "f": "fails here: delivery happens and the acknowledgement is lost, so it is delivered again"},
   {"t": "Process", "s": "the effect is applied", "f": "fails here: the effect happens twice because nothing claimed the message"},
   {"t": "Claim", "s": "a uniqueness constraint records the message as done", "f": "fails here: the claim is in a separate transaction, so the effect and the claim can disagree"},
   {"t": "Commit", "s": "the offset advances, so the message is not redelivered", "f": "fails here: the offset commits before the effect, so a crash loses the message"},
   {"t": "Replay", "s": "the same messages read again after a fix", "f": "fails here: the consumer is not a function of the message, so a replay produces different state"},
  ]),
  "caption": "Where duplicates and losses actually come from, and the two places a consumer controls them.",
  "steps": steps(
   ("Produce", "writes the message durably before acknowledging the publisher", "a message in a partition, with a key", "an acknowledgement that does not mean durable lets a broker failover lose the message, and the publisher believes it was accepted"),
   ("Deliver", "hands the message to a consumer, which may or may not acknowledge it", "a delivery attempt with an offset", "the classic failure is a delivery whose acknowledgement is lost, which produces a redelivery of a message that was already processed"),
   ("Process", "applies the effect, and is the only place a duplicate becomes visible", "a row written, an email sent, a charge made", "with no claim, a redelivery applies the effect twice, and the second one is usually the one a customer notices"),
   ("Claim", "records the message as processed, in the same transaction as the effect", "a uniqueness constraint on an idempotency key", "a claim in a separate transaction leaves a window where the effect succeeded and the claim did not, so a retry repeats the effect"),
   ("Commit", "advances the offset so the message is not delivered again", "a committed offset per partition per group", "committing before the effect means a crash after the commit loses the message, which is the loss case that at least once is supposed to prevent"),
   ("Replay", "re-reads history to rebuild a consumer or fix a bug", "the same messages, processed again", "a consumer that reads the clock or external state is not replayable, and the rebuild produces a different answer from the original"),
  ),
 },
}}

VIDEOS = {
 "The publish subscribe model: a broker between producers and consumers": {
  "id": "FMhbR_kQeHw", "title": "What is the Publisher Subscriber Model?",
  "channel": "Gaurav Sen", "length": "11:24", "views": "414,596",
  "why": "The clearest explanation of the model itself: a broker between producers and consumers, and what that decoupling buys. Over four hundred thousand views, and it is the right first watch before any broker specific material.",
 },
 "Topics, subscriptions and fan-out": {
  "id": "O1PgqUqZKTA", "title": "Publish-Subscribe Architecture (Explained by Example)",
  "channel": "Hussein Nasser", "length": "30:02", "views": "132,509",
  "why": "Thirty minutes on fan-out with real broker behaviour, including the difference between a topic and a queue and why it matters. The most substantial treatment here of what a subscription actually is.",
 },
 "Pub/sub against a queue: the two questions that decide": {
  "id": "XvnppkWqJbs", "title": "Message Queues vs Pub/Sub | System Design",
  "channel": "System Design School", "length": "8:40", "views": "30,082",
  "why": "Eight minutes that put the two side by side with the decision criteria, which is exactly this concept. Short enough to watch before choosing, and it does not blur the two.",
 },
 "Delivery guarantees: at most once, at least once, effectively once": {
  "id": "1ISRd0bS714", "title": "Message Queues in System Design Interviews w/ Meta Staff Engineer",
  "channel": "Hello Interview", "length": "26:46", "views": "300,114",
  "why": "A working engineer going through delivery semantics, idempotency and consumer groups in the context of a real design question. The most useful long treatment here of guarantees, and it is grounded in what actually breaks.",
 },
 "Ordering, duplicates and idempotent consumers": {
  "id": "GQzXLhB7f2Q", "title": "Message Queues For System Design: Queue vs Stream vs Event Bus",
  "channel": "System Design Lab", "length": "34:10", "views": "2,259",
  "why": "Goes through the three shapes and where ordering comes from in each, which is the part of this concept that decides the design. A small channel at two thousand views, and the queue versus stream versus bus distinction is the clearest here.",
 },
 "Failure modes: the slow consumer, the poison message, the broker": {
  "id": "Vi2So7Bv2mY", "title": "Publish-Subscribe Pattern Explained | One Service Down ≠ the Whole Store Down",
  "channel": "Stories from Production", "length": "7:00", "views": "7,105",
  "why": "Seven minutes framed around failure isolation, which is the honest reason to adopt pub/sub and the source of its own failure modes. A small channel, and the production framing is why it is here.",
 },
 "Designing a broker: partitions, offsets and retention": {
  "id": "e2iK8pUP9Vs", "title": "Distributed Message Broker Design Deep Dive with Google SWE! | Systems Design Interview",
  "channel": "Jordan has no life", "length": "19:19", "views": "15,697",
  "why": "Designs a broker from the inside: partitions, offsets, replication and retention, which is what makes the guarantees make sense. Nineteen minutes, and it is the most concrete explanation of the mechanics here.",
 },
 "When not to use pub/sub": {
  "id": "DXTHb9TqJOs", "title": "Publish-Subscribe Pattern vs Message Queues vs Request Response (Detailed Discussions with Examples)",
  "channel": "Hussein Nasser", "length": "44:03", "views": "72,787",
  "why": "Compares pub/sub with a request, which is the comparison that decides when a broker is the wrong tool. Forty four minutes, and the request response section is the part this concept needs.",
 },
}

# The samples used producer, consumer, db and seen without defining them. These three
# carry a small stand-in for the broker client so the shape runs and stays readable.
_CODE = {}

_CODE[0] = '''class Producer:
    def __init__(self):
        self.log = []

    def send(self, topic, key=None, value=None):
        self.log.append({"topic": topic, "key": key, "value": value})
        return len(self.log) - 1


class Consumer:
    def __init__(self, broker, group):
        self.broker, self.group, self.offset = broker, group, 0

    def subscribe(self, topic):
        while self.offset < len(self.broker.log):
            yield self.offset, self.broker.log[self.offset]
            self.offset += 1

    def commit(self, offset):
        return offset + 1

    def lag(self):
        return len(self.broker.log) - self.offset


producer, broker = Producer(), None
order = type("Order", (), {"id": "o_4471", "total": 1299})()

# the publisher states a fact, once, and does not wait
producer.send("orders", key=order.id,
              value={"event": "order.placed", "order_id": order.id, "amount": order.total})

# a consumer subscribes, at its own pace, with its own failure handling
consumer = Consumer(producer, group="warehouse")
for offset, msg in consumer.subscribe("orders"):
    consumer.commit(offset)

print("messages", len(producer.log), "lag", consumer.lag())'''

_CODE[3] = '''class Seen:
    def __init__(self):
        self.keys = set()

    def try_claim(self, key):
        if key in self.keys:
            return False
        self.keys.add(key)
        return True


seen = Seen()
applied = []

def apply(msg):
    applied.append(msg["value"]["order_id"])

# at least once delivery, with an idempotent write: the combination that works
def handle(msg):
    key = msg["headers"]["idempotency_key"]        # the producer sets this
    if not seen.try_claim(key):                    # a unique constraint, not a read
        return "duplicate"
    apply(msg)                                     # the effect, then the claim committed
    return "applied"

msg = {"headers": {"idempotency_key": "charge-o_4471"}, "value": {"order_id": "o_4471"}}
print(handle(msg), handle(msg), "effects applied:", len(applied))'''

_CODE[4] = '''producer.send("orders", key="o_4471", value=event)    # per order ordering, parallel across orders
producer.send("orders", key=None, value=event)        # round robin: no ordering at all

# the ceiling: one key, one partition, one consumer
# a hot key (one huge customer) is a throughput ceiling, not a broker problem

# and the consumer's idempotency, with a constraint rather than a check
create table processed (idempotency_key text primary key, done_at timestamptz);'''

for _i, _code in _CODE.items():
    PAGE["concepts"][_i]["code"] = _code

_TAIL = {
 0: " A topic is a fact that already happened, so its name is past tense and its payload is complete enough that a consumer needs nothing else from you.",
 1: " A subscription is the unit of delivery: each one has its own offset, its own consumer group and its own lag, which is why fan-out is free and a slow consumer is not everyone's problem.",
 2: " The queue is the right shape when the work must happen exactly once by someone; the topic is right when several teams must each react in their own way.",
 3: " Effectively once is a property of the consumer, not of the broker: the broker gives you at-least-once and your unique constraint turns the duplicate into a no-op.",
 4: " Choose the key from the question the consumer asks, not from the table it writes: per-order ordering is a key on the order id, and a global order is a single partition with the throughput that implies.",
 5: " Every one of those failures has a counter: consumer lag, redelivery count, dead letter depth and under-replicated partitions are the four to put on a dashboard.",
 6: " Retention is a product decision disguised as a broker setting: how far back a new consumer can start is the number that decides whether a replay is possible at all.",
 7: " The honest test is whether the producer can be down without the consumer knowing, and whether a new consumer can be added without the producer changing.",
}
for _i, _s in _TAIL.items():
    PAGE["concepts"][_i]["body"] = PAGE["concepts"][_i]["body"] + _s

PAGE["concepts"] += [
 {"name": "Schemas and contracts: the message is an API",
  "body": "A topic is an interface between teams, so its payload needs the same discipline as an HTTP endpoint: a schema, a version, and a rule for what a change is allowed to do. The compatible moves are additive, a new optional field, a new event type, a field that was always there becoming documented; removing a field, renaming one or changing a type is a breaking change that needs a new version or a new topic. A schema registry enforces that at produce time, which turns a runtime surprise in a consumer into a rejected message at the producer, where the fix is cheap. Without one, the schema lives in a wiki and the first you hear of a change is a null pointer in a service you have never opened.",
  "code": r'''import json

SCHEMAS = {
    "v1": {"order_id": str, "amount": int, "currency": str},
    "v2": {"order_id": str, "amount": int, "currency": str,
           "coupon": (str, type(None))},        # additive, optional
}

def validate(event, version="v1"):
    schema = SCHEMAS[version]
    missing = [k for k, t in schema.items() if k not in event]
    wrong = [k for k, t in schema.items() if k in event and not isinstance(event[k], t)]
    return {"ok": not missing and not wrong, "missing": missing, "wrong_type": wrong}

good = {"order_id": "o_4471", "amount": 1299, "currency": "INR"}
bad = {"order_id": "o_4471", "amount": "1299"}
print(validate(good))
print(validate(bad))
print(json.dumps(good))''',
  "lang": "python"},
 {"name": "Consumer lag: the one number that tells you the truth",
  "body": "Lag is the distance between the last message produced and the last one a consumer group has committed, and it is the only metric that answers whether the system is keeping up. A rising lag means the consumer is slower than the producer, which is a capacity problem, a slow dependency inside the handler, or a poison message blocking a partition. Alert on the rate of change and on time-to-catch-up rather than on an absolute number, because a nightly batch that is a million messages behind every night is healthy and a payment consumer a thousand behind is not. Measure it per partition, since an average across a topic hides the one partition whose key is a hot customer.",
  "code": r'''def lag_per_partition(produced_offsets, committed_offsets):
    return {p: produced_offsets[p] - committed_offsets.get(p, 0)
            for p in produced_offsets}

produced = {"orders-0": 1_200_000, "orders-1": 1_180_000, "orders-2": 980_000}
committed = {"orders-0": 1_199_500, "orders-1": 900_000}
lag = lag_per_partition(produced, committed)
print(lag)
print("worst partition", max(lag, key=lag.get), "behind by", max(lag.values()))

rate_per_second = 400
print("seconds to catch up on orders-1", round(lag["orders-1"] / rate_per_second))''',
  "lang": "python"},
 {"name": "Dead letters, retries and the poison message",
  "body": "A consumer that retries forever on a message it cannot process stops its partition, and everything behind it waits: one malformed event becomes an outage of a whole key range. The pattern that works is a bounded retry with backoff, then a dead letter topic carrying the original message, the error and the attempt count, so the partition moves on and the failure is inspectable. A dead letter queue is not a bin, it is a queue with an owner: alert on its depth, replay it after the fix, and keep messages long enough to do that. And separate the two kinds of failure: a transient one, a timeout or a locked row, deserves a retry; a permanent one, a schema mismatch or a deleted entity, deserves the dead letter immediately.",
  "code": r'''class Handler:
    def __init__(self):
        self.dead = []
        self.attempts = {}

    def handle(self, msg, max_attempts=3):
        key = msg["id"]
        self.attempts[key] = self.attempts.get(key, 0) + 1
        if msg.get("amount") is None:                  # permanent failure
            if self.attempts[key] >= max_attempts:
                self.dead.append({"msg": msg, "error": "amount missing",
                                  "attempts": self.attempts[key]})
                return "dead-lettered"
            return "retry"
        return "ok"

h = Handler()
for msg in ({"id": "m1", "amount": 100}, {"id": "m2"}, {"id": "m2"}, {"id": "m2"}):
    print(msg["id"], h.handle(msg))
print("dead letters", len(h.dead), h.dead[0]["error"])''',
  "lang": "python"},
]

PAGE["mistakes"] += [
 {"title": "A consumer that reads, decides, then writes",
  "wrong": "if not store.exists(key):\n    store.insert(key, value)      # two consumers both pass the check",
  "right": "insert into processed (idempotency_key) values (%s) on conflict do nothing returning id;\n-- no row returned means another consumer already did it",
  "why": "At-least-once delivery means the same message arrives twice, and a check followed by a write is a race with a gap between the two. The database's unique constraint is the only arbiter that holds under concurrency, so make the insert the claim and treat a conflict as already done."},
 {"title": "Alerting on lag in messages instead of time",
  "wrong": "alert if lag > 10000",
  "right": "alert if (lag / observed_throughput) > 300 seconds, per partition",
  "why": "Ten thousand messages is ten seconds for one consumer and three hours for another, so a fixed threshold either pages you constantly or never fires. Convert lag to time to catch up using the observed rate, and evaluate it per partition, because the average hides the partition that is actually stuck."},
 {"title": "Retrying a poison message forever",
  "wrong": "while True:\n    try:\n        handle(msg); break\n    except Exception:\n        continue",
  "right": "retry with backoff up to a limit, then publish to the dead letter topic with the error and the attempt count",
  "why": "A handler that never gives up blocks its partition, so one bad message stops every order behind it and the lag alert fires for a reason nobody can see. Bounded retries plus a dead letter keep the partition moving and turn the failure into something a person can inspect and replay."},
]

PAGE["interview"] += [
 {"q": "Why does a topic need a schema?",
  "a": "Because it is an interface between teams that deploy independently: without a schema, the first a consumer hears about a renamed field is a null in production. A schema with a version lets you make additive changes safely and rejects a breaking one at produce time, where the fix is cheap, and a registry enforces it for everyone rather than by convention."},
 {"q": "What is the difference between a dead letter queue and a retry topic?",
  "a": "A retry topic is for transient failures and is meant to be consumed again after a delay; a dead letter queue is for messages that will never succeed as they are, and it exists to be inspected and replayed after a fix. Keep both, bound the retries, and give the dead letter queue an owner and an alert, or it becomes a silent bin nobody reads."},
]

PAGE["concepts"][4]["code"] = '''-- one key, one partition, one consumer: ordering is per key, and a hot key is a ceiling
create table processed (
  idempotency_key text primary key,
  done_at         timestamptz not null default now()
);

-- the claim is the insert: no row returned means another consumer already did it
insert into processed (idempotency_key) values ('charge-o_4471')
on conflict (idempotency_key) do nothing
returning idempotency_key;

select count(*) from processed;'''
PAGE["concepts"][4]["lang"] = "sql"
