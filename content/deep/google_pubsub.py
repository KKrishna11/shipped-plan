# -*- coding: utf-8 -*-
"""Deep page: Google Pub/Sub."""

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
     {
      'name': 'Topics, subscriptions and the fan-out model',
      'body': "A topic is a named stream and a subscription is a consumer's own view of it, with its own backlog, its own ack state and its own retention. That split is the whole model: publishing once and attaching three subscriptions gives three independent consumers, one of which can be down for an hour without affecting the others. The thing people get wrong is expecting a subscription to be a queue shared by workers: it is not, it is a stream that every subscriber of that subscription competes over, and adding workers to one subscription adds competing consumers rather than fan-out. Two consequences follow. The number of subscriptions is a design decision, not an implementation detail, because each one stores its own copy of the undelivered backlog and bills for it. And a subscription created after a message was published does not see that message, because there is nothing to replay from unless retention was configured and the seek is explicit.",
      'code': '''from google.cloud import pubsub_v1

publisher = pubsub_v1.PublisherClient()
subscriber = pubsub_v1.SubscriberClient()

topic = publisher.topic_path("shop-prod", "orders")

# one subscription per consumer, each with its own backlog and ack state
billing_sub = subscriber.subscription_path("shop-prod", "orders-billing")
search_sub = subscriber.subscription_path("shop-prod", "orders-search-index")
audit_sub = subscriber.subscription_path("shop-prod", "orders-audit")

subscriber.create_subscription(request={"name": billing_sub, "topic": topic, "ack_deadline_seconds": 60})
subscriber.create_subscription(request={"name": search_sub, "topic": topic, "ack_deadline_seconds": 30})
subscriber.create_subscription(request={"name": audit_sub, "topic": topic, "ack_deadline_seconds": 600})

future = publisher.publish(topic, b'{"order_id": 4471}', event_type="order.placed")
print("published", future.result())

# three subscriptions means three independent consumers. it also means three copies
# of the undelivered backlog, which is what the bill is made of.
#
# workers on ONE subscription are competing consumers, not fan-out:
#   orders-billing with 10 pods = each message goes to one of the 10.''',
      'lang': 'python',
     },
     {
      'name': 'Delivery guarantees and the ack deadline',
      'body': 'Pub/Sub delivers at least once, which means a message can arrive twice and the consumer has to be able to tell. The mechanism behind the second delivery is the ack deadline: a message is leased to a subscriber for a window, and if it is not acknowledged in that window the service assumes the subscriber died and redelivers it. So the deadline is not a timeout on your processing, it is a promise about how long you will hold the message, and the two have to agree. Too short and a slow handler gets its message redelivered while it is still working, which produces duplicate side effects and a growing backlog of the same message. Too long and a crashed consumer leaves the message invisible for minutes. The client library extends the lease in the background while the callback runs, but that only helps if the process is alive; the honest design assumes duplicates and makes the effect idempotent rather than trying to make delivery exactly once.',
      'code': '''import time
from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()

def already_charged(idem_key):
    return False

def charge(order_id):
    return {"order_id": order_id, "ok": True}

def record_charge(idem_key):
    return None

subscription = subscriber.subscription_path("shop-prod", "orders-billing")

def handle(message: pubsub_v1.types.PubsubMessage) -> None:
    order_id = message.attributes.get("order_id") or message.data.decode()
    # the effect must be safe to repeat: the delivery guarantee is at-least-once
    charge_once(order_id, idem_key="order.charged:%s" % order_id)
    message.ack()

def charge_once(order_id: str, idem_key: str) -> None:
    if already_charged(idem_key):
        return
    charge(order_id)
    record_charge(idem_key)

# the deadline is how long you promise to hold the message, not how long you hope
# the work takes: set it above the p99 handler time, and let the client extend it
# while the callback is running.
flow = pubsub_v1.types.FlowControl(max_messages=100, max_bytes=10 * 1024 * 1024)
future = subscriber.subscribe(subscription, callback=handle, flow_control=flow)

try:
    future.result(timeout=3600)
except KeyboardInterrupt:
    future.cancel()''',
      'lang': 'python',
     },
     {
      'name': 'Ordering keys and per-key order',
      'body': 'Pub/Sub orders messages only when you ask it to: a message published with an ordering key is delivered in publish order to each subscription that enabled ordering, and messages with different keys have no relationship at all. That is the right granularity for most systems, because ordering everything is a bottleneck and ordering nothing is a correctness bug. The rules that matter. Ordering is per key, so pick the entity, usually the order id or the customer id, and never the tenant, since one hot tenant then serialises the whole stream. Publishing with an ordering key requires the publisher to be configured for it, and a failed publish pauses that key until it resumes, which is the behaviour you want but is surprising the first time. And a subscription must have ordering enabled at creation: it cannot be turned on later, so the decision is made when the subscription is created, which is usually before anyone reads the docs.',
      'code': '''from google.cloud import pubsub_v1

publisher = pubsub_v1.PublisherClient(
    publisher_options=pubsub_v1.types.PublisherOptions(enable_message_ordering=True)
)
subscriber = pubsub_v1.SubscriberClient()
topic = publisher.topic_path("shop-prod", "orders")

# ordering is a property of the subscription, set when it is created
subscriber.create_subscription(request={
    "name": subscriber.subscription_path("shop-prod", "orders-billing"),
    "topic": topic,
    "enable_message_ordering": True,
})

# same key: delivered in this order. different keys: no relationship.
for event in ("placed", "paid", "shipped"):
    publisher.publish(
        topic,
        ('{"order_id": 4471, "event": "%s"}' % event).encode(),
        ordering_key="order-4471",          # the entity, not the tenant
    )

# a failed publish pauses that ordering key until the publisher resumes it,
# which protects the order and is the surprise in every first incident:
#   publisher.resume_publish(topic, "order-4471")''',
      'lang': 'python',
     },
     {
      'name': 'Exactly-once delivery and idempotency',
      'body': 'Pub/Sub can offer exactly-once delivery within a subscription, and it is worth being precise about what that covers: the service will not redeliver a message that a subscriber acknowledged inside the same region and the same subscription, when the subscription was created with that setting and the client acknowledges with the right call. What it does not cover is the effect. A crash between the effect and the ack still produces a duplicate, a publish retry can still produce two messages, and a consumer that writes to a database outside the transaction has no protection at all. So the design still needs an idempotency key: a business key carried in the message attributes, a unique constraint or a conditional write in the store, and a replay that returns the recorded result. The pattern that combines them is the inbox: record the message id and the effect in one transaction, so the ack and the effect cannot disagree.',
      'code': '''-- the inbox: the message id and the effect commit together
CREATE TABLE processed_messages (
  message_id TEXT PRIMARY KEY,
  processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

BEGIN;
INSERT INTO processed_messages (message_id) VALUES ('1234567890')
ON CONFLICT (message_id) DO NOTHING;

-- only apply the effect if the insert actually happened
WITH inserted AS (
  SELECT message_id FROM processed_messages WHERE message_id = '1234567890'
)
UPDATE orders SET status = 'paid'
 WHERE id = 4471
   AND EXISTS (SELECT 1 FROM inserted)
   AND status <> 'paid';
COMMIT;

-- then ack. exactly-once delivery narrows the window; the inbox closes it.
-- a crash between COMMIT and ack means a redelivery, which the insert absorbs.''',
      'lang': 'sql',
     },
     {
      'name': 'Dead letter topics and the retry policy',
      'body': 'A message that always fails will be redelivered forever unless something counts the attempts, and that something is a dead letter topic. The mechanics: the subscription declares a dead letter topic and a maximum delivery attempt count, and after that many failures the message is forwarded there instead of being redelivered. Two settings decide whether it helps or hides the problem. The retry policy decides the backoff between attempts: an immediate retry of a permanently broken message burns the attempt budget in seconds and lands in the dead letter before the transient outage is over, while a long backoff gives a dependency time to recover. And the dead letter subscription needs its own consumer and its own alert, because a dead letter topic nobody reads is a queue where failures go to be forgotten. The distinction to keep straight: a retry is for something that might work later, a dead letter is for something a human has to look at.',
      'code': '''from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()
project = "shop-prod"
topic = "projects/%s/topics/orders" % project
dlq = "projects/%s/topics/orders-dlq" % project

subscriber.create_subscription(request={
    "name": "projects/%s/subscriptions/orders-billing" % project,
    "topic": topic,
    "ack_deadline_seconds": 60,
    "dead_letter_policy": {
        "dead_letter_topic": dlq,
        "max_delivery_attempts": 5,          # after this, forward instead of retry
    },
    "retry_policy": {
        "minimum_backoff": {"seconds": 10},  # do not burn the budget in 5 seconds
        "maximum_backoff": {"seconds": 600},
    },
})

# the dead letter needs a consumer and an alert, or failures go somewhere to be forgotten
#   subscription: orders-dlq-sub -> a service that records the message and pages a human
#   metric: subscription/dead_letter_message_count > 0 for 5m -> alert''',
      'lang': 'python',
     },
     {
      'name': 'Push versus pull subscriptions',
      'body': 'A pull subscription has the client ask for messages, which is what the client library does under the hood, and it needs the consumer to be reachable only outbound: it works behind a NAT, in a private subnet, on a laptop. A push subscription has Pub/Sub call an HTTPS endpoint with each message, which suits Cloud Run, Cloud Functions and App Engine, and requires the endpoint to be public with authentication, to respond quickly, and to acknowledge by returning a 2xx. The trade is control against simplicity. Pull gives you flow control, batching, long-running handlers and the ability to stop consuming; push gives you autoscaling for free, because the platform scales on the request rate, and it takes away the ability to apply backpressure, because the endpoint has to answer within the push deadline whether or not it can cope. A push endpoint that does slow work inside the request is the classic mistake: it should write and return, and let the platform acknowledge.',
      'code': '''# push: the endpoint acknowledges by returning 2xx, and the deadline is the contract
from fastapi import FastAPI, Request, Response, HTTPException

app = FastAPI()

def is_duplicate(message_id):
    return False

def enqueue_for_worker(message_id, data):
    return None

async def do_heavy_work():
    return None


@app.post("/pubsub/orders")
async def receive(request: Request):
    envelope = await request.json()                 # {"message": {"messageId": "123", "data": "eyJvcmRlcl9pZCI6IDQ0NzF9"}, "subscription": "projects/shop-prod/subscriptions/orders"}
    message = envelope["message"]
    message_id = message["messageId"]
    data = message.get("data", "")

    if is_duplicate(message_id):                    # push is at-least-once too
        return Response(status_code=200)

    enqueue_for_worker(message_id, data)            # write and return, do not process here
    return Response(status_code=200)

@app.post("/pubsub/orders-broken")
async def slow(request: Request):
    await do_heavy_work()                           # may exceed the push deadline
    raise HTTPException(status_code=500)            # a non-2xx means retry, which is the point

# the choice, in one line each:
#   pull: you control flow control, batching and shutdown; the consumer needs egress only
#   push: the platform scales you on request rate; the endpoint must be fast and public''',
      'lang': 'python',
     },
     {
      'name': 'Retention, replay and snapshots',
      'body': 'A subscription keeps undelivered messages for its retention window, and once a message is acknowledged it is gone unless the subscription has retention for acknowledged messages turned on. That distinction is what makes replay possible: `seek` to a timestamp or a snapshot rewinds the subscription to that point, and every message after it is delivered again. It is the feature that turns a bad deploy into a twenty-minute recovery rather than a data repair, but only if it was configured before the incident, because retention cannot be extended retroactively. Two habits. Keep a snapshot before a risky deploy, since a snapshot is a named point a seek can return to without guessing a timestamp. And make every consumer idempotent anyway, because a replay is a deliberate redelivery of everything, including the messages that already worked, and a consumer that is not idempotent turns a replay into a duplicate storm.',
      'code': '''from datetime import datetime, timedelta, timezone
from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()
sub = subscriber.subscription_path("shop-prod", "orders-billing")

# retention is set at creation: 7 days of unacked, and keep acked messages too
subscriber.create_subscription(request={
    "name": sub,
    "topic": "projects/shop-prod/topics/orders",
    "message_retention_duration": {"seconds": 7 * 24 * 3600},
    "retain_acked_messages": True,          # without this, a replay has nothing to replay
})

# before a risky deploy: name the point you may want to come back to
snapshot = subscriber.create_snapshot(request={
    "name": "projects/shop-prod/snapshots/pre-deploy-8f2c1a9",
    "subscription": sub,
})

# and the recovery, which needs idempotent consumers because it redelivers everything
subscriber.seek(request={"subscription": sub, "time": datetime.now(timezone.utc) - timedelta(minutes=30)})

# a timestamp seek is a guess; a snapshot seek is a decision. take the snapshot.''',
      'lang': 'python',
     },
     {
      'name': 'Flow control, backpressure and the metric to watch',
      'body': "The subscriber client will pull as much as it can unless you tell it not to, and a consumer that pulls faster than it can process accumulates messages in memory until the process dies. Flow control is the limit: a maximum number of outstanding messages, a maximum number of bytes, and a callback concurrency setting that decides how many run at once. Setting them from the handler's real throughput rather than from a guess is the difference between a stable consumer and one that restarts under load. The metric that tells you it is wrong is the oldest unacked message age, not the backlog size: a backlog of a million messages that drains in a minute is fine, and a backlog of a hundred that has not moved for an hour is an outage. Watch the age, alert on the age, and use the backlog size only to decide how much capacity to add.",
      'code': '''from google.cloud import pubsub_v1
from concurrent.futures import ThreadPoolExecutor

subscriber = pubsub_v1.SubscriberClient()

def process(data):
    return None

sub = subscriber.subscription_path("shop-prod", "orders-billing")

# pull only what the handler can finish: outstanding messages, bytes, and concurrency
flow = pubsub_v1.types.FlowControl(
    max_messages=200,                       # in flight, across all callbacks
    max_bytes=50 * 1024 * 1024,
    max_lease_duration=600,
)

def handle(message):
    process(message.data)
    message.ack()

with ThreadPoolExecutor(max_workers=20) as pool:
    future = subscriber.subscribe(sub, callback=handle, flow_control=flow, executor=pool)
    try:
        future.result()
    except KeyboardInterrupt:
        future.cancel()

# the metric that matters is age, not depth:
#   subscription/oldest_unacked_message_age   -> alert when > 300s
#   subscription/num_undelivered_messages     -> capacity planning only
# a million-message backlog that drains in a minute is healthy; a hundred that has
# not moved for an hour is an outage.''',
      'lang': 'python',
     },
     {
      'name': 'Message filtering: one topic, many subscriptions',
      'body': "A subscription can carry a filter, and only the messages that match it are delivered, which is how one topic feeds several consumers without each of them receiving everything. The filter is an attribute expression: a message is delivered when its attributes satisfy it, so the publisher has to put the discriminating value in an attribute rather than inside the payload, because the filter never looks at the body. That is the design consequence worth remembering: attributes are the routing layer, the body is the data. Two limits shape the choice. A filter is evaluated per message per subscription, so a topic with twenty subscriptions and twenty filters is still twenty deliveries' worth of matching work, and it does not reduce the cost of publishing. And a subscription without a filter receives everything, which is what you want for the audit consumer and not for the one that only cares about refunds.",
      'code': '''from google.cloud import pubsub_v1

publisher = pubsub_v1.PublisherClient()
subscriber = pubsub_v1.SubscriberClient()
topic = publisher.topic_path("shop-prod", "orders")

# the filter reads ATTRIBUTES, so the routing value has to be an attribute
subscriber.create_subscription(request={
    "name": subscriber.subscription_path("shop-prod", "orders-refunds"),
    "topic": topic,
    "filter": 'attributes.event_type = "order.refunded" AND attributes.region = "IN"',
})

# publish with the attributes the filters need
publisher.publish(
    topic,
    b'{"order_id": 4471, "amount": 1299}',
    event_type="order.refunded",        # matched by the filter above
    region="IN",
)

publisher.publish(
    topic,
    b'{"order_id": 4472, "amount": 499}',
    event_type="order.placed",          # not delivered to orders-refunds
    region="IN",
)

# no filter means everything: that is the audit consumer, not the refund one.
# and a filter cannot see the body, so a value only in the payload is unroutable.''',
      'lang': 'python',
     },
     {
      'name': 'Schema support: a contract the topic enforces',
      'body': 'A topic can be attached to a schema, and Pub/Sub will then reject a message that does not conform, which moves a class of producer bug from the consumer to the publish call. The schema is Avro or Protobuf, registered once and referenced by the topic, and the encoding is either JSON validated against it or binary in the declared format. The value is the contract: a consumer knows the shape without a conversation, a bad deploy fails at publish rather than at 3am in a consumer, and a schema registry gives you a place to record the version. The cost is real too: schema evolution has rules, adding a required field breaks existing producers, and a team that changes the payload weekly will find the schema a brake rather than a help. The honest position is that a schema is worth it when several teams produce or consume the same topic, and overhead when one producer and one consumer ship together.',
      'code': r'''# schema + topic, provisioned together, so the contract is in the topic
# gcloud pubsub schemas create order-events \
#   --type=avro --definition-file=schema/order-events.avsc
#
# schema/order-events.avsc
{
  "type": "record",
  "name": "OrderEvent",
  "fields": [
    {"name": "order_id", "type": "string"},
    {"name": "event_type", "type": "string"},
    {"name": "amount_minor", "type": "long"},
    {"name": "occurred_at", "type": "string"}
  ]
}

# gcloud pubsub topics create orders \
#   --schema=order-events --message-encoding=json
#
# now a message that does not conform is rejected at publish, not at the consumer:
#   publisher.publish(topic, b'{"order_id": "4471"}')   -> InvalidArgument
#
# evolution rules that matter: add an optional field with a default, never rename,
# never change a type. a required field added to an Avro record breaks old producers.''',
      'lang': 'yaml',
     },
     {
      'name': 'BigQuery and Cloud Storage subscriptions',
      'body': "Two subscription types write somewhere instead of calling a consumer: a BigQuery subscription appends each message to a table, and a Cloud Storage subscription writes each message as an object. They exist for the case where the consumer would be a trivial write, and they remove a service, a deployment and a set of credentials from the path. What they do not do is transform: a BigQuery subscription needs the message to already be the row shape, or to be JSON that maps to the table's columns, and a Storage subscription writes the bytes as they are. The trade is the same one as any managed sink. You get delivery, retries and dead lettering handled, and you give up the ability to decide what happens on a failure, because there is no handler to put a decision in. For an audit trail or a raw archive, that is exactly right; for anything that needs to call an API, it is not a consumer.",
      'code': '''from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()
topic = "projects/shop-prod/topics/orders"

# BigQuery subscription: the message is the row, so the shape has to match the table
subscriber.create_subscription(request={
    "name": "projects/shop-prod/subscriptions/orders-to-bq",
    "topic": topic,
    "bigquery_config": {
        "table": "shop-prod.analytics.orders_raw",
        "use_topic_schema": True,               # the topic schema is the table contract
        "write_metadata": True,                 # publish time and message id as columns
        "drop_unknown_fields": False,           # fail loudly rather than lose a column
    },
})

# Cloud Storage subscription: each message becomes an object, bytes untouched
subscriber.create_subscription(request={
    "name": "projects/shop-prod/subscriptions/orders-to-gcs",
    "topic": topic,
    "cloud_storage_config": {
        "bucket": "shop-prod-order-archive",
        "filename_prefix": "orders/",
        "filename_datetime_format": "YYYY-MM-DD/hh_mm_ss",
        "max_duration": {"seconds": 300},       # batch small objects into fewer, larger ones
    },
})

# no handler means no decision on failure: right for an archive, wrong for anything
# that has to call an API or transform the payload.''',
      'lang': 'python',
     },
     {
      'name': 'Competing consumers versus fan-out',
      'body': "The same word, two different topologies, and picking the wrong one is a common design mistake. Competing consumers means several workers on one subscription: each message goes to exactly one of them, which is how you scale throughput and how you get horizontal scaling for free. Fan-out means several subscriptions on one topic: each message goes to every subscription, which is how you give independent consumers their own pace, their own retry behaviour and their own backlog. They compose, which is the point: a topic with three subscriptions, each with ten workers, gives three independent streams that each scale horizontally. What does not compose is expecting one subscription to serve two purposes, because the moment a second consumer attaches to it, the two of them steal each other's messages. The rule: a subscription is a consumer, not a queue; if two teams need the same event, they need two subscriptions.",
      'code': '''# the two topologies, and the combination that is usually right
#
# competing consumers: one subscription, many workers
#   orders-billing  <- worker-1, worker-2, worker-3      (each message to one worker)
#   scale: add workers, throughput goes up, order is not preserved per key
#
# fan-out: one topic, many subscriptions
#   orders -> orders-billing     (payments team)
#          -> orders-search      (search team)
#          -> orders-audit       (compliance, different retention)
#
# the mistake: two teams attach to orders-billing to "share" the stream.
#   now payments and search steal each other's messages, and neither can scale
#   independently, because adding workers for one takes messages from the other.

from google.cloud import pubsub_v1

subscriber = pubsub_v1.SubscriberClient()
topic = "projects/shop-prod/topics/orders"

for name, ack_deadline in (("orders-billing", 60), ("orders-search", 30), ("orders-audit", 600)):
    subscriber.create_subscription(request={
        "name": "projects/shop-prod/subscriptions/%s" % name,
        "topic": topic,
        "ack_deadline_seconds": ack_deadline,   # each consumer sets its own
    })

# then each team scales its own subscription with its own worker count.''',
      'lang': 'python',
     },
     {
      'name': 'Message size limits and the claim-check pattern',
      'body': "Pub/Sub has a maximum message size, and the useful design question is not the exact number but what to do when a payload approaches it. The answer is the claim check: put the payload in object storage, publish a small message that names the object and carries the metadata a consumer needs to decide what to do, and let the consumer fetch the body when it is ready to process it. That pattern buys more than size. The message becomes cheap to retry, because a retry moves a reference rather than a megabyte. The payload gets its own lifecycle, so an archive policy can delete the body after the retention window while the event record stays. And the message stays readable in a log or a console, which is worth a lot during an incident. What it costs is a second store, a second set of permissions, and a rule about when the object can be deleted, which has to be after every subscription's retention has passed.",
      'code': '''import json
from google.cloud import pubsub_v1, storage

publisher = pubsub_v1.PublisherClient()
bucket = storage.Client().bucket("shop-prod-event-payloads")
topic = publisher.topic_path("shop-prod", "orders")

def publish_order(order: dict) -> str:
    payload = json.dumps(order).encode()
    if len(payload) < 64 * 1024:                  # small enough: send it inline
        future = publisher.publish(topic, payload, event_type="order.placed")
        return future.result()

    blob = bucket.blob("orders/%s.json" % order["id"])
    blob.upload_from_string(payload, content_type="application/json")

    # the message carries the reference and the metadata a consumer needs to decide
    future = publisher.publish(
        topic,
        json.dumps({"order_id": order["id"], "lines": len(order["lines"])}).encode(),
        event_type="order.placed",
        payload_ref="gs://shop-prod-event-payloads/orders/%s.json" % order["id"],
        payload_bytes=str(len(payload)),
    )
    return future.result()

# the object outlives every subscription's retention, and no longer:
#   delete after max(message_retention_duration) across all subscriptions
# a retry now moves a reference, not a megabyte.''',
      'lang': 'python',
     },
     {
      'name': 'Cost: what you are actually billed for',
      'body': 'Pub/Sub bills on data volume and on subscriptions, and the shape of the bill follows the topology rather than the traffic. The line items that matter: the volume published, the volume delivered per subscription, the storage of the unacknowledged backlog, and the egress when a subscriber is in another region. The multiplier nobody predicts is the number of subscriptions, because each one is a separate delivery of the same bytes: a topic with six subscriptions pays for six deliveries of every message, and a topic with an audit subscription that keeps seven days of acknowledged messages pays for that storage continuously. Three levers. Fewer subscriptions, by filtering at the subscription rather than sending everything everywhere. Smaller messages, which is the claim check again. And regional placement, so the subscriber is in the same region as the topic unless there is a reason. A cost review of a Pub/Sub bill is mostly a review of the subscription list.',
      'code': '''# a rough bill, from the topology rather than from the traffic
TOPIC_GB_PER_MONTH = 500          # published volume
SUBSCRIPTIONS = 6                 # each one is a separate delivery of the same bytes
PRICE_PUBLISH_GB = 0.04           # per GB published
PRICE_DELIVER_GB = 0.04           # per GB delivered, per subscription
BACKLOG_GB = 120                  # unacked, plus retained acked if enabled

publish_cost = TOPIC_GB_PER_MONTH * PRICE_PUBLISH_GB
deliver_cost = TOPIC_GB_PER_MONTH * SUBSCRIPTIONS * PRICE_DELIVER_GB
storage_cost = BACKLOG_GB * 0.27 / 30 * 30      # per GB-month, roughly

print("publish  %.2f" % publish_cost)
print("deliver  %.2f  (%d subscriptions)" % (deliver_cost, SUBSCRIPTIONS))
print("storage  %.2f" % storage_cost)
print("total    %.2f" % (publish_cost + deliver_cost + storage_cost))

# the lever that moves it most is the subscription count, not the publish volume:
# halving the subscriptions halves the delivery line, and filtering at the
# subscription is how you halve them without losing a consumer.''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'Fan-out to three consumers without coupling them',
      'problem': 'Order events need to reach billing, email and analytics. The producer currently calls each service over HTTP, so an email outage fails order creation.',
      'steps': [
       {
        'text': 'Publish once to a topic and give each consumer its own subscription.',
        'code': '''publisher.publish(topic, data=payload, ordering_key=f"order-{id}")
# subscriptions: orders-billing, orders-email, orders-analytics''',
       },
       {
        'text': 'Choose the starting point for each subscription deliberately.',
        'code': '# new consumer: seek to the oldest retained message, or leave it at now',
       },
       {
        'text': 'Give each subscription its own ack deadline, retry policy and dead letter topic.',
        'code': 'ack_deadline_seconds=60; retry_policy backoff 10-600s; max_delivery_attempts=5',
       },
       {
        'text': 'Alarm on the oldest unacked age per subscription, not on the topic.',
        'code': 'subscription/oldest_unacked_message_age > 5 minutes',
       },
      ],
      'final': 'One publish, three independent cursors. The email outage becomes a growing backlog on one subscription instead of a failed order, and each consumer recovers at its own pace.',
     },
     {
      'title': 'A slow handler that duplicated every message',
      'problem': 'A handler took ninety seconds on some messages. The ack deadline was sixty seconds, so those messages were redelivered while the first copy was still running, and the downstream service saw each of them twice.',
      'steps': [
       {
        'text': 'Recognise the pattern: redelivery before the first attempt finished.',
        'code': '# ack deadline 60s, p99 handling 90s -> duplicates by construction',
       },
       {
        'text': 'Make the work idempotent first, so duplicates are harmless while you fix the timing.',
        'code': 'insert into processed (message_id) values (%s) on conflict do nothing',
       },
       {
        'text': 'Then fix the timing: raise the deadline, or process asynchronously and ack fast.',
        'code': 'ack_deadline_seconds=300   # or: enqueue and ack immediately',
       },
       {
        'text': 'Measure the p99 handling time, not the average, before choosing the deadline.',
        'code': '-- p99 90s -> deadline 300s with client-side extension',
       },
      ],
      'final': 'Idempotency made the duplicates harmless and the deadline change stopped them. The deadline should be sized to the slowest legitimate case, which is what p99 tells you.',
     },
     {
      'title': 'Ordering a single entity without ordering everything',
      'problem': 'Two updates to the same order arrived out of order, and the second overwrote the first with older data. Ordering every message globally would cost throughput across all orders.',
      'steps': [
       {
        'text': 'Publish with an ordering key scoped to the entity.',
        'code': 'publisher.publish(topic, data=payload, ordering_key=f"order-{order_id}")',
       },
       {
        'text': 'Enable ordering on the subscription, not on the topic.',
        'code': 'enable_message_ordering=True',
       },
       {
        'text': 'Make a poison message leave the key rather than block it forever.',
        'code': 'dead_letter_policy max_delivery_attempts=5',
       },
       {
        'text': 'Prove it: publish two updates for one key out of order and assert the final state.',
        'code': '-- expected: update 2 wins because it was published second',
       },
      ],
      'final': 'Order per order id, throughput across orders, and a dead letter topic so a failing message does not stall one key indefinitely. That is the trade ordering keys exist to make.',
     },
     {
      'title': 'Replaying a day after a bad transform',
      'problem': 'A deploy shipped a transform that dropped a field. It ran for six hours before anyone noticed, and the downstream table is wrong for that window.',
      'steps': [
       {
        'text': 'Check the retention window before planning anything.',
        'code': '-- retention 7 days: the window is replayable',
       },
       {
        'text': 'Fix the consumer, then seek the subscription back to the start of the bad window.',
        'code': 'subscriber.seek(request={"subscription": sub, "time": start_of_window})',
       },
       {
        'text': 'Let the sink deduplicate, since the good messages will be processed twice.',
        'code': 'unique key on (message_id) or an upsert on the natural key',
       },
       {
        'text': 'Verify counts and a sample of rows against the source before seeking forward.',
        'code': '-- rows in window, rows repaired, duplicates = 0',
       },
      ],
      'final': 'Replay is a seek plus an idempotent sink, and the retention window is the deadline for doing it. The snapshot taken before the deploy would have made the forward seek exact.',
     },
     {
      'title': 'Moving a consumer from pull to push without losing messages',
      'problem': 'A worker runs on Cloud Run, which only invokes on a request, so the pull consumer it was built as cannot run there. The move to push has to happen without dropping messages or double-processing.',
      'steps': [
       {
        'text': 'Create the push subscription alongside the pull one, not instead of it.',
        'code': 'create_subscription(name="orders-push", topic=topic, push_config={...}, ack_deadline_seconds=30)',
       },
       {
        'text': 'Keep the handler idempotent, because both subscriptions will see the same messages during the overlap.',
        'code': 'insert into processed (message_id) values (%s) on conflict do nothing',
       },
       {
        'text': 'Make the endpoint ack fast: validate, enqueue, return 204, and do the work in a worker.',
        'code': 'return Response(status_code=204)   # after the enqueue commits',
       },
       {
        'text': 'Cut the pull subscription over by pausing it, waiting for its backlog to drain, then deleting it.',
        'code': 'subscriber.update_subscription(... state=PAUSED)   # then delete once empty',
       },
      ],
      'final': 'Two subscriptions during the move, an idempotent sink, and a fast endpoint. The pull subscription drains before it is removed, so nothing is lost in the switch and the duplicates are absorbed.',
     },
    ],
    'mistakes': [
     {
      'title': 'Acking before the work is durable',
      'wrong': '''def callback(m):
    m.ack()
    handle(m.data)''',
      'right': '''def callback(m):
    handle(m.data)   # durable effect
    m.ack()''',
      'why': 'An ack advances the cursor, so a crash after the ack loses the message for that subscription with no error anywhere. You catch it by killing the consumer mid-batch in a test and checking the sink for the messages it had acked.',
     },
     {
      'title': 'One subscription shared by two services',
      'wrong': '# two services pulling from the same subscription',
      'right': '# one subscription per consumer',
      'why': 'A subscription is a queue: two readers split the messages, so each service sees a random half of the events. You catch it when a service reports missing events that the other one processed, and the counts add up to the total.',
     },
     {
      'title': 'An ack deadline shorter than the work',
      'wrong': 'ack_deadline_seconds=10   # handler takes 45s at p99',
      'right': 'ack_deadline_seconds=300, or ack fast and process asynchronously',
      'why': 'The message is redelivered while the first attempt is still running, so slow messages are processed twice and the load doubles exactly when the system is struggling. You catch it as duplicate side effects that correlate with latency spikes.',
     },
     {
      'title': 'No dead letter topic',
      'wrong': 'retry forever on a message that can never succeed',
      'right': 'dead_letter_policy with max_delivery_attempts, plus a subscription to read the DLQ',
      'why': 'A poison message redelivers forever, consuming capacity and, with ordering keys, blocking every later message for that key. You catch it as a subscription whose undelivered count never falls while the ack rate stays flat.',
     },
     {
      'title': 'Alerting on the topic instead of the subscription',
      'wrong': 'alarm on publish errors only',
      'right': 'alarm on oldest_unacked_message_age and num_undelivered_messages per subscription',
      'why': 'Publishing keeps succeeding while a consumer is stuck, so the producer side looks healthy and the backlog grows silently until retention drops the data. You catch it with the per-subscription age metric, which is the only one that measures the consumer.',
     },
    ],
    'interview': [
     {
      'q': 'What is the difference between a topic and a subscription?',
      'a': "A topic is the stream you publish to; a subscription is one consumer's view of it, with its own backlog, ack state and retention. Publishing once and attaching three subscriptions gives three independent consumers, each of which can be down without affecting the others, and each of which stores its own copy of the undelivered backlog.",
     },
     {
      'q': 'Pub/Sub delivers a message twice. What do you do?',
      'a': 'Nothing about the service: at-least-once is the guarantee. I make the effect idempotent on a business key, or record the message id and the effect in the same transaction as an inbox. The ack deadline is the mechanism behind the duplicate, so I also set it above the p99 handler time rather than below it.',
     },
     {
      'q': 'How do you get ordering, and what does it cost?',
      'a': 'Publish with an ordering key and create the subscription with ordering enabled, since it cannot be turned on later. Ordering is per key, so I pick the entity, an order id or a customer id, never the tenant, because a hot tenant would serialise the whole stream. A failed publish pauses that key until it is resumed, which is correct and surprising.',
     },
     {
      'q': 'What does exactly-once delivery in Pub/Sub actually guarantee?',
      'a': 'That the service will not redeliver a message acknowledged in the same region and subscription, when the subscription was created with the setting. It does not cover the effect: a crash between the effect and the ack still duplicates, and a publish retry still produces two messages. So the idempotency key is still the design.',
     },
     {
      'q': 'How do you stop a poison message from being redelivered forever?',
      'a': 'A dead letter topic with a maximum delivery attempt count, plus a retry policy with a real backoff so a transient outage does not burn the budget in seconds. And a consumer and an alert on the dead letter subscription, because a dead letter nobody reads is where failures go to be forgotten.',
     },
     {
      'q': 'Push or pull, and how do you decide?',
      'a': 'Pull when the consumer needs control: flow control, batching, long-running handlers, or a private network with outbound access only. Push when the consumer is a managed HTTP runtime and you want the platform to scale on request rate. The push endpoint has to answer within the deadline and acknowledge with a 2xx, so it should enqueue and return rather than do the work.',
     },
     {
      'q': 'How do you replay a day of messages after a bad deploy?',
      'a': 'With retention and a seek: the subscription needs retention for acknowledged messages enabled before the incident, and a snapshot taken before the deploy gives a named point to return to rather than a guessed timestamp. Then the consumers have to be idempotent, because a replay redelivers everything that already worked.',
     },
     {
      'q': 'Which metric tells you a consumer is falling behind?',
      'a': 'Oldest unacked message age, not backlog size. A million-message backlog that drains in a minute is healthy, and a hundred messages that have not moved in an hour is an outage. Backlog size is for capacity planning; age is for paging.',
     },
     {
      'q': 'How does message filtering change your schema?',
      'a': 'It forces the routing value into the attributes, because a filter never reads the body. So attributes become the routing layer and the body is the data, which is a design decision made at publish time. And a filter does not reduce publishing cost: every subscription still evaluates every message.',
     },
     {
      'q': 'When is a topic schema worth the overhead?',
      'a': 'When several teams produce or consume the same topic, because the contract is enforced at publish and a bad deploy fails immediately instead of at 3am in a consumer. With one producer and one consumer shipping together it is a brake, especially if the payload changes weekly, since schema evolution has rules that a moving target ignores.',
     },
     {
      'q': 'When would you use a BigQuery subscription instead of a consumer service?',
      'a': 'When the consumer would be a trivial write, such as an audit trail or a raw archive. You get delivery, retries and dead lettering handled, and you give up the ability to transform or to decide what happens on failure, because there is no handler to put a decision in.',
     },
     {
      'q': 'One subscription with ten workers, or ten subscriptions?',
      'a': 'It depends on whether you want throughput or fan-out. Ten workers on one subscription are competing consumers: each message goes to one worker, which scales throughput. Ten subscriptions give ten independent consumers, each with its own pace and backlog. They compose: three subscriptions each with ten workers is three independent streams that each scale.',
     },
     {
      'q': 'A message is 20 MB. What do you do?',
      'a': 'The claim check: put the payload in object storage, publish a small message with the reference and the metadata a consumer needs to decide what to do. A retry then moves a reference rather than a megabyte, the payload gets its own lifecycle, and the message stays readable in a log. The cost is a second store and a rule about when the object can be deleted.',
     },
     {
      'q': 'What makes a Pub/Sub bill grow without traffic growth?',
      'a': 'Subscriptions. Every subscription is a separate delivery of the same bytes, and an audit subscription that retains acknowledged messages pays for storage continuously. The levers are fewer subscriptions with filters, smaller messages through a claim check, and keeping the subscriber in the same region as the topic.',
     },
    ],
    'practice': [
     {
      'task': 'Design the subscriptions for an order event consumed by billing, email and analytics, where email can be down for an hour.',
      'good': 'Three subscriptions, each with its own ack deadline and retry policy, a dead letter topic per consumer, and alarms on oldest unacked age per subscription. Email gets a longer retention and a bigger backlog tolerance; billing gets ordered delivery if it applies balance changes in sequence. The producer publishes once and knows nothing about any of it.',
     },
     {
      'task': 'A consumer is duplicating side effects during traffic spikes. Diagnose it.',
      'good': 'Compare the ack deadline with the p99 handling time: redelivery before completion is the usual cause. Then check whether the sink is idempotent, because that decides whether duplicates are harmless. Then check flow control, since an unbounded in-flight count turns a slow downstream into a memory problem and more redelivery.',
     },
     {
      'task': 'You need to reprocess six hours of events after a transform bug. Write the plan.',
      'good': 'Confirm retention covers the window, fix and deploy the consumer, take note of the current cursor, seek back to the start of the bad window, and let an idempotent sink absorb the overlap. Verify counts against the source, then seek forward to the recorded position. If retention does not cover it, the plan is a backfill from the source, not a replay.',
     },
    ],
    'next': [
     [
      'AWS Kinesis',
      '/#/skill/aws-kinesis',
     ],
     [
      'SQS',
      '/#/skill/sqs',
     ],
     [
      'SNS',
      '/#/skill/sns',
     ],
     [
      'Kafka',
      '/#/skill/kafka',
     ],
    ],
}
