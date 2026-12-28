# -*- coding: utf-8 -*-
"""Deep page: Event-driven architecture."""

from diagrams import chain, steps

PAGE = {
 "title": "Event-Driven Architecture",
 "standfirst": "An event is a statement that something already happened. Building on that sentence changes how services talk, how they fail, and how you find out why. It also moves every hard problem from code into delivery: duplication, ordering, schema drift and the trace that stops at a queue. This page is about the mechanics, not the diagram.",
 "what": {
  "plain": "Event-driven architecture means services communicate by publishing facts about what happened, and other services react to those facts when they can. The publisher does not know who listens, the consumer does not block the producer, and the broker sits in between holding messages until they are read. What you get is decoupling in time: the checkout can finish while the email service is down. What you take on is that nothing is synchronous any more, so every guarantee you used to get from a function call, which is that it either returned or threw, has to be built deliberately or accepted as missing.",
  "picture": "An order is placed. The order service writes the order row and publishes order-created. Three consumers react: fulfilment picks stock, billing charges the card, search reindexes the order. Billing is deployed for ten minutes and its consumer is down, so the event sits in the topic and is delivered when it comes back. That is the win. The cost shows up on the day the order service crashes between the database commit and the publish, and the order exists with no event, so nothing downstream ever happens. Nobody notices until a customer calls.",
  "aside": "The single most useful sentence in this area is that an event is in the past tense. If your message says charge-card, it is a command with a different name, and the producer still owns the outcome. That distinction decides who is allowed to retry, who owns the failure, and whether the producer has to know about its consumers.",
 },
 "why": {
  "problem": "A checkout that calls four services in a row has the latency of all four added together and the availability of all four multiplied. If email is down, checkout fails, which is absurd, because email has nothing to do with taking money. Coupling in time is what event-driven design removes: the producer finishes its job and the consumers catch up on their own schedule.",
  "before": "Before brokers, the answer was a shared database and a batch job, and for a single team that still works. The change came when one action had to trigger work in systems that could not share a transaction: a warehouse, a search index, a billing provider, a data warehouse. Once those exist, a durable log between them is the only honest way to say what happened without making the caller wait for all of them.",
  "aside": "Events are also the only practical way to keep a read model in step with a write model when the two have different shapes. That is why so much of this overlaps with caching and with search: the projection is a cache that is maintained by a consumer instead of by a timeout.",
 },
 "concepts": [
  {"name": "An event is a fact, a command is a request",
   "body": "An event says what happened, in the past tense, with enough detail that a consumer can act without asking a follow-up question. A command says what should happen next, addressed to a specific handler. The difference is not style, it decides ownership. With an event, the producer has already committed its change and the outcome is its own; consumers may react in any way they like, including ignoring it. With a command, the sender is asking someone else to do something, and has to handle refusal, retry and failure. Most systems that claim to be event-driven are actually sending commands through a broker, which is why the producer ends up knowing every consumer and every consumer's retry policy. Write the event with the fields a consumer needs, name it after the fact, and let the consumer decide what to do about it.",
   "code": r"""// a command: addressed, imperative, the sender owns the outcome
{"type": "charge-card", "order": "o-1201", "amount": 4999, "card": "pm_8891"}

// an event: past tense, self-contained, the producer owns only the fact
{"type": "order-placed", "order_id": "o-1201", "customer_id": "c-8891",
 "amount": 4999, "currency": "INR", "placed_at": "2026-12-28T09:41:02Z",
 "items": [{"sku": "SKU-19", "qty": 2}], "schema_version": 3}

// the naming test in a review
// "order-placed" tells a consumer what is true now
// "process-order" hides a workflow behind a message, and the sender will regret it""",
   "lang": "javascript"},
  {"name": "Choreography and orchestration",
   "body": "Choreography means each service listens for events and decides for itself what to do, so the workflow exists only as an emergent pattern across consumers. It is simple to add a consumer and impossible to answer the question of what the system does for one order. Orchestration means a coordinator calls each step in order and owns the state of the workflow, which makes the flow readable in one place and makes the coordinator a service you now have to run, version and keep available. Most real systems are choreographed at the edges and orchestrated inside a business process: the order service reacts to order-placed, and a payment workflow coordinator drives the four steps that must happen in sequence with compensation. The rule of thumb is that a flow with three or more steps, any compensation, and a human asking where my order is, wants an orchestrator, because you will be asked that question.",
   "code": r"""# choreography: each service reacts, nobody owns the whole
# order-service   -> order-placed
# stock-service   listens, reserves, -> stock-reserved
# billing-service listens, charges,  -> payment-taken
# ship-service    listens for both,  -> shipment-created
# who decides what happens when stock-reserved never arrives? nobody, by design

# orchestration: one place holds the sequence and its state
saga = Saga("order-fulfilment", steps=[
    Step("reserve_stock",  reserve,  compensate=release),
    Step("charge_card",    charge,   compensate=refund),
    Step("create_shipment", ship,    compensate=cancel_shipment),
])
saga.start(order_id="o-1201")   # state persisted per step, resumable after a crash""",
   "lang": "python"},
  {"name": "The dual write problem and the outbox",
   "body": "The moment you write to a database and publish to a broker in the same handler, you have two systems that can disagree. Commit then publish, and a crash in between loses the event. Publish then commit, and a rollback leaves a consumer acting on something that never happened. There is no ordering of those two writes that is safe, because they are not in the same transaction. The outbox pattern fixes it by making the publish part of the same database write: insert the event into an outbox table in the transaction that changes the business data, and let a separate process read the outbox and publish. Now the database decides, once, whether both the order and the event exist. The relay is a small loop that can crash and restart without losing anything, because the row is either there or it is not.",
   "code": r"""-- one transaction, two writes, both or neither
BEGIN;
INSERT INTO orders (id, customer_id, total, status)
VALUES ('o-1201', 'c-8891', 4999, 'placed');

INSERT INTO outbox (id, topic, payload, created_at)
VALUES (gen_random_uuid(), 'order-placed',
        '{"order_id":"o-1201","amount":4999,"schema_version":3}', now());
COMMIT;

-- the relay: read unshipped rows, publish, mark. Safe to run twice.
SELECT id, topic, payload FROM outbox
WHERE published_at IS NULL ORDER BY created_at LIMIT 100 FOR UPDATE SKIP LOCKED;

UPDATE outbox SET published_at = now() WHERE id = ANY($1);

-- pruning keeps the table from becoming the largest thing in the database
DELETE FROM outbox WHERE published_at < now() - interval '7 days';""",
   "lang": "sql"},
  {"name": "At-least-once delivery and idempotency",
   "body": "Almost every broker you will use promises at-least-once, which means a message is never lost and sometimes delivered twice. Exactly-once is a property of a closed system you control end to end, and the moment a consumer calls an external payment provider, it is gone. So the consumer has to be idempotent: processing the same message twice must leave the same state as processing it once. The practical way is a deduplication key stored with the effect, in the same transaction, so the record of having done the work and the work itself commit together. The second delivery finds the key and returns the first result. Anything else, such as checking before doing, has a window where two consumers both check, both find nothing, and both charge the card.",
   "code": r"""-- the effect and the record of it commit together
BEGIN;
INSERT INTO processed_messages (consumer, message_id, processed_at)
VALUES ('billing', 'msg-8f21', now())
ON CONFLICT (consumer, message_id) DO NOTHING
RETURNING message_id;   -- no row returned means a duplicate

-- 0 rows: this message was already handled, commit nothing and ack
-- 1 row:  do the work in the same transaction
INSERT INTO charges (id, order_id, amount, idempotency_key)
VALUES ('ch-4471', 'o-1201', 4999, 'msg-8f21');
COMMIT;

-- and the external call carries the same key outward
POST /payments/charge
Idempotency-Key: msg-8f21""",
   "lang": "sql"},
 ],
}

PAGE["concepts"].extend([
 {"name": "Ordering, partitions and consumer groups",
  "body": "A topic is split into partitions, and order is only guaranteed within a partition, never across the topic. The producer chooses the partition, usually by hashing a key, so every event for one order goes to the same partition and arrives in order. Consumers in a group split the partitions between them, which is how you scale: more consumers up to the number of partitions, and no further. Two things break in practice. The first is a key that is not the thing you need ordered, for example hashing the event id, which spreads one order's events across partitions and lets an update land before the create. The second is a rebalance, when a consumer joins or dies and partitions move, because messages that were in flight are redelivered and the new owner may start from an older offset. Ordering plus redelivery is why idempotency is not optional: you get in-order duplicates, and the consumer has to absorb them.",
  "code": r"""# key choice decides ordering, so key by the entity, not the event
producer.send("order-events", key=order_id.encode(), value=payload)
# all events for o-1201 land in one partition, in append order

# a consumer group scales only to the partition count
kafka-topics --bootstrap-server broker:9092 --describe --topic order-events
# PartitionCount: 12    ConsumerCount: 12    <- a 13th consumer sits idle

# watch the lag per partition during a rebalance, because that is where duplicates come from
kafka-consumer-groups --bootstrap-server broker:9092 --describe --group billing
# order-events  3   41,208   40,900   308   billing-2    <- lag, then redelivery""",
  "lang": "bash"},
 {"name": "The event schema is the interface",
  "body": "Once an event leaves your service, its shape is a public interface with unknown consumers. You cannot see them, you cannot deploy them, and you cannot ask them to upgrade on your schedule. That makes every field a commitment: adding an optional field is safe, removing one is not, changing a type is a break, and renaming is a remove plus an add. The workable rule is that consumers must ignore fields they do not know and must not require fields that were not in the version they were written for, and that the producer keeps both names during a transition. A schema registry with a compatibility mode turns this from discipline into a build failure, which is the only kind of rule that survives a Friday afternoon.",
  "code": r"""# registry set to backward compatibility: a new schema must be readable by old consumers
curl -s -X PUT http://registry:8081/config/order-events \
  -H 'Content-Type: application/json' -d '{"compatibility":"BACKWARD"}'

# the safe change: add an optional field with a default
{"type": "record", "name": "OrderPlaced", "fields": [
  {"name": "order_id", "type": "string"},
  {"name": "amount", "type": "int"},
  {"name": "currency", "type": "string", "default": "INR"}   # new, optional
]}

# the unsafe change, now rejected at publish time instead of at 3am
# {"name": "amount", "type": "string"}    type change, breaks every consumer""",
  "lang": "bash"},
 {"name": "Event sourcing and CQRS",
  "body": "Event sourcing stores the sequence of events as the source of truth and derives current state by replaying them. CQRS splits the write model from the read model, so each can have the shape its job needs. They are separate ideas that are often used together, and both are heavy. Event sourcing gives you a complete audit trail, the ability to rebuild any projection, and answers to questions about the past that nobody thought to ask. It costs you every query you used to write against a table, because there is no table: reads go through projections you maintain, and a new question means a replay. CQRS alone is much cheaper and much more common, and it is what most people actually need: write the normalised row, publish an event, keep a denormalised read model current. Reach for event sourcing when the history is the business, such as a ledger or a workflow with legal states, not because the pattern sounds mature.",
  "code": r"""-- the event store: append only, one row per fact, never updated
CREATE TABLE events (
  stream_id text NOT NULL,        -- 'order-o-1201'
  version   int  NOT NULL,        -- 1, 2, 3 ... per stream
  type      text NOT NULL,
  payload   jsonb NOT NULL,
  PRIMARY KEY (stream_id, version));   -- the primary key is the concurrency control

-- optimistic concurrency: two writers, one wins
INSERT INTO events (stream_id, version, type, payload)
VALUES ('order-o-1201', 4, 'order-shipped', '{"carrier":"blue-dart"}');
-- duplicate key on (stream_id, version) means someone else already wrote 4

-- current state is a fold over the stream
SELECT type, payload FROM events WHERE stream_id = 'order-o-1201' ORDER BY version;

-- a projection is a cache with a checkpoint, rebuildable from zero
SELECT max(version) FROM projection_checkpoints WHERE name = 'order_summary';""",
  "lang": "sql"},
 {"name": "Debugging a flow with no stack trace",
  "body": "In a request-response system, a failure gives you a stack trace and a request id and you follow it. In an event-driven system the trace stops at the publish, and the work continues in another process minutes later, so the failure surfaces somewhere unrelated to its cause. What replaces the stack trace is a correlation id that is created at the start and carried in every event, plus a record of what each consumer did with each message. The practical minimum is three things you can query: the event with its id and timestamp, the consumer's processing record keyed by the same id, and the effect it wrote. When those three are in the same place, a question like why did this customer get two emails becomes a join instead of an afternoon.",
  "code": r"""// carry one id from the first event to the last effect
{"type": "order-placed", "order_id": "o-1201",
 "correlation_id": "corr-77a1", "causation_id": null}

{"type": "email-sent", "order_id": "o-1201",
 "correlation_id": "corr-77a1", "causation_id": "evt-8f21"}

// the consumer's record of what it did, queryable by the same id
SELECT consumer, message_id, status, attempts, last_error, processed_at
FROM processed_messages WHERE correlation_id = 'corr-77a1' ORDER BY processed_at;
// billing  msg-8f21  done   1  null                     09:41:04
// email    msg-8f22  failed 3  smtp 421 timeout          09:41:09

// and the counter that catches the flow dying quietly
// events published vs events consumed, per topic, alarm on a growing gap""",
  "lang": "javascript"},
])

PAGE["worked"] = [
 {"title": "The order that existed with no event",
  "problem": "A customer is charged, the warehouse never picks the order, and the order page says placed. It happened to eleven orders in one afternoon, all placed in the same two minute window, and nothing in the logs is an error.",
  "steps": [
   {"text": "Start from the customer's order and find the event that should have followed it.",
    "code": r"""SELECT order_id, created_at FROM orders WHERE created_at BETWEEN
  '2026-12-14T14:02:00Z' AND '2026-12-14T14:04:00Z';
-- 11 rows

SELECT count(*) FROM events WHERE type = 'order-placed'
  AND created_at BETWEEN '2026-12-14T14:02:00Z' AND '2026-12-14T14:04:00Z';
-- 0 rows   <- the orders exist, the events do not""",
    "lang": "sql"},
   {"text": "Read the handler, and find the two writes that were never in one transaction.",
    "code": r"""db.commit(order)                 # the row lands
producer.send("order-placed", …) # then the process is killed, or the broker is slow
# a restart, a deploy or an OOM between those two lines loses the event for good""",
    "lang": "python"},
   {"text": "Check whether the gap is visible from outside, because a lost event should have been a monitor.",
    "code": r"""# orders created vs order-placed published, per minute
# 14:02  orders 6  events 6
# 14:03  orders 5  events 0    <- the deploy window, and no alarm on the difference""",
    "lang": "bash"},
   {"text": "Move the publish into the transaction as an outbox row, and make the relay the only publisher.",
    "code": r"""BEGIN;
INSERT INTO orders (id, customer_id, total, status) VALUES ('o-1201','c-8891',4999,'placed');
INSERT INTO outbox (id, topic, payload) VALUES (gen_random_uuid(), 'order-placed', $1);
COMMIT;
-- the crash window is gone: the database commits both or neither""",
    "lang": "sql"},
   {"text": "Repair the eleven orders from the source of truth, and add the alarm that would have caught it.",
    "code": r"""-- replay from the business table, once, keyed so a second run is a no-op
INSERT INTO outbox (id, topic, payload)
SELECT gen_random_uuid(), 'order-placed', to_jsonb(o)
FROM orders o LEFT JOIN events e ON e.order_id = o.id AND e.type = 'order-placed'
WHERE e.id IS NULL AND o.created_at > now() - interval '30 days';

-- alarm: orders created without a matching event, sustained for 5 minutes""",
    "lang": "sql"}],
  "final": "A publish that was not part of the commit lost eleven events, repaired by replaying from the business table and prevented by moving the publish into an outbox row in the same transaction."},
 {"title": "The customer charged twice for one order",
  "problem": "One order, two charges, twenty minutes apart. The billing consumer logged the same message id twice, and the second charge came right after a deploy that rolled two consumer pods.",
  "steps": [
   {"text": "Read the consumer's log around the deploy, not the payment provider's dashboard.",
    "code": r"""# billing consumer, one message id, two attempts
09:41:04 INFO  processing msg-8f21 order=o-1201
09:41:04 INFO  charged o-1201 amount=4999
09:52:11 INFO  processing msg-8f21 order=o-1201   <- rebalance, offset rolled back
09:52:12 INFO  charged o-1201 amount=4999""",
    "lang": "bash"},
   {"text": "Confirm the mechanism: the consumer committed its offset after processing, and the pod died before the commit.",
    "code": r"""# enable.auto.commit=false, commit after handle()
for msg in consumer:
    handle(msg)          # charges the card
    consumer.commit()    # <- killed here during the rollout
# the next owner of the partition starts at the last committed offset, which is one behind""",
    "lang": "python"},
   {"text": "Look for the guard that should have been there, and see that the check-then-act version has a window.",
    "code": r"""if not already_charged(order_id):   # two consumers both read false
    charge(order_id)                  # both charge
# a check outside the transaction is not a deduplication, it is a race""",
    "lang": "python"},
   {"text": "Make the effect and the record of the message commit together, and pass the same key outward.",
    "code": r"""BEGIN;
INSERT INTO processed_messages (consumer, message_id, correlation_id)
VALUES ('billing','msg-8f21','corr-77a1') ON CONFLICT DO NOTHING RETURNING message_id;
-- no row: duplicate, ack and move on
INSERT INTO charges (id, order_id, amount, idempotency_key)
VALUES ('ch-4471','o-1201',4999,'msg-8f21');
COMMIT;
POST /payments/charge   Idempotency-Key: msg-8f21""",
    "lang": "sql"},
   {"text": "Verify by forcing a rebalance mid-processing and counting charges.",
    "code": r"""# kill the consumer after handle() and before commit(), ten times
SELECT order_id, count(*) FROM charges WHERE order_id='o-1201' GROUP BY 1;
-- before: 2 after one rebalance
-- after:  1 after ten forced rebalances""",
    "lang": "sql"}],
  "final": "A rebalance redelivered a message the consumer had already acted on, fixed by committing the effect and the message id in one transaction and carrying the same key to the payment provider."},
 {"title": "The search index that showed yesterday's price",
  "problem": "Product prices in search are wrong for a few minutes at a time, always for the products that were edited most recently. The index is built from product-updated events, and the consumer is not obviously broken.",
  "steps": [
   {"text": "Read the events for one affected product, in the order the consumer saw them.",
    "code": r"""SELECT partition, offset, type, payload->>'price', created_at
FROM events WHERE stream_id = 'product-p-8812' ORDER BY created_at;
-- 3  918    product-updated  price 499   10:41:02
-- 7  1204   product-updated  price 549   10:41:03   <- different partition
-- 3  919    product-updated  price 499   10:41:05   <- older value, applied last""",
    "lang": "sql"},
   {"text": "Find the key, because ordering is decided by it and not by the topic.",
    "code": r"""producer.send("product-events", key=str(uuid.uuid4()), value=payload)
# a random key spreads one product's updates across partitions, so no order survives""",
    "lang": "python"},
   {"text": "Confirm the consumer applies last-write-wins with no version check.",
    "code": r"""def handle(e):
    index.upsert(id=e["product_id"], doc=e["payload"])   # whatever arrives last wins
# with no version or timestamp check, arrival order becomes the truth""",
    "lang": "python"},
   {"text": "Key by the entity so one product's events land in one partition, and add a version guard for the messages already out of order.",
    "code": r"""producer.send("product-events", key=payload["product_id"].encode(), value=payload)

# and the consumer refuses to go backwards, for events already in flight
def handle(e):
    current = index.get(e["product_id"]) or {"version": 0}
    if e["version"] <= current["version"]:
        return                      # stale, drop it, it is already superseded
    index.upsert(e["product_id"], e["payload"])""",
    "lang": "python"},
   {"text": "Verify with a burst of edits on one product and read the index back.",
    "code": r"""# 20 rapid price edits, then read the index for that product
# before: index price matched the last edit in 14 of 20 runs
# after:  matched in 20 of 20, and no partition shows a lag gap""",
    "lang": "bash"}],
  "final": "Random keys spread one product's updates across partitions so arrival order was not edit order, fixed by keying on the product and adding a version guard for the messages already in flight."},
 {"title": "The one message that stopped a partition",
  "problem": "Fulfilment stops for about a third of all orders. The consumer is running, the lag is growing, and the logs show the same exception every ten seconds for the same order.",
  "steps": [
   {"text": "Read the error and the offset, because a poison message blocks everything behind it in its partition.",
    "code": r"""ERROR handle msg-4c19 order=o-1188
java.lang.NullPointerException: address.lines is null
# same message id, same offset, retried forever
# lag on partition 4: 41,208 and climbing""",
    "lang": "bash"},
   {"text": "See how the retry policy turns one bad message into a stalled partition.",
    "code": r"""# infinite retry with a seek back to the failed offset
catch (Exception e) { consumer.seek(tp, msg.offset()); sleep(10_000); }
# one message, one partition, and every order behind it waits forever""",
    "lang": "java"},
   {"text": "Bound the attempts and park the message, so the partition keeps moving.",
    "code": r"""if (attempts(msg) >= 5) {
  producer.send("order-events.DLQ", msg.key(), msg.value(),
      headers("error", e.toString(), "attempts", "5", "consumer", "fulfilment"));
  consumer.commitSync();          // skip it, deliberately, and record that you did
  return;
}""",
    "lang": "java"},
   {"text": "Fix the data and the code separately, because a DLQ is a holding area and not a fix.",
    "code": r"""-- what the message actually contained
SELECT payload FROM dlq WHERE message_id = 'msg-4c19';
-- {"order_id":"o-1188","address":{"lines":null}}   <- upstream wrote null, not []

-- and the guard that makes the consumer survive it
String[] lines = address.getLines() == null ? new String[0] : address.getLines();""",
    "lang": "sql"},
   {"text": "Replay the parked messages after the fix, and alarm on DLQ depth so the next one is noticed in minutes.",
    "code": r"""# replay with the same consumer, one at a time, watching for the same error
kafka-consumer-groups --bootstrap-server broker:9092 --describe --group fulfilment
# order-events  4  lag 0        <- the partition is moving again
# alarm: dlq depth > 0 for 5 minutes, and lag > 5,000 for 10 minutes""",
    "lang": "bash"}],
  "final": "An infinite retry on one malformed message held a whole partition, fixed with a bounded attempt count and a dead letter topic, then repaired by fixing the null and replaying the parked messages."},
]

PAGE["mistakes"] = [
 {"title": "Publishing inside the business handler",
  "wrong": "db.commit(order); producer.send('order-placed', order)",
  "right": "Write an outbox row in the same transaction and let a relay publish it, so the database decides once whether the event exists.",
  "why": "Two systems cannot commit together, so a crash between the two lines loses the event and a rollback after the publish invents one. You catch it by comparing rows written against events published, per minute, and alarming on a gap that does not close."},
 {"title": "Calling a command an event",
  "wrong": "{'type': 'send-welcome-email', 'user_id': 'u-991'}", 
  "right": "{'type': 'user-registered', 'user_id': 'u-991', 'email': '...', 'registered_at': '...'}, with the email service deciding that a welcome email is the right reaction.",
  "why": "A command-shaped message makes the producer responsible for a consumer's behaviour, so every new reaction means changing the producer, and a consumer failure becomes the producer's incident. You catch it by reading the message names in a review: anything imperative is a command wearing an event's clothes."},
 {"title": "Trusting the broker for exactly-once",
  "wrong": "The consumer charges the card, then commits the offset, and the team assumes a message is processed once because the broker says so.",
  "right": "Assume at-least-once everywhere and make each consumer idempotent, with the message id stored in the same transaction as the effect.",
  "why": "A rebalance, a restart or a network partition redelivers messages that were already handled, and a check-then-act guard has a window where two consumers both proceed. You catch it by killing a consumer between the effect and the commit in staging and counting the effects."},
 {"title": "Keying events by their own id",
  "wrong": "producer.send('product-events', key=str(uuid.uuid4()), value=payload)",
  "right": "Key by the entity the events are about, so every change to one product lands in one partition and arrives in edit order.",
  "why": "Order is per partition, so a random key lets a later edit be applied before an earlier one and the read model ends up with a value that was never current. You catch it by reading one entity's events in the order the consumer applied them and looking for a version going backwards."},
 {"title": "Retrying a poison message forever",
  "wrong": "catch (Exception e) { consumer.seek(tp, msg.offset()); sleep(10_000); }",
  "right": "Bound the attempts, park the message in a dead letter topic with its error, commit past it, and alarm on the depth of that topic.",
  "why": "One malformed message stops its partition, so every healthy order behind it waits, and the failure looks like a throughput problem rather than a data problem. You catch it by watching per-partition lag: one partition climbing while the others are flat is a blocked message, not load."},
]

PAGE["interview"] = [
 {"q": "What is the difference between an event and a command?",
  "a": "An event states a fact that already happened and is owned by the producer, so consumers may react however they like, including ignoring it. A command asks a specific handler to do something, and the sender owns the outcome, including refusal and retry. The practical consequence is coupling: an event lets you add consumers without touching the producer, while a command means every new behaviour changes the sender."},
 {"q": "Why can you not just write to the database and publish in the same handler?",
  "a": "Because they are two systems with no shared transaction. Commit then publish loses the event if the process dies in between; publish then commit can emit an event for a change that rolls back. The outbox pattern makes the publish a row in the same transaction, and a relay publishes from the outbox, so the database decides once whether both exist. The relay can crash and restart safely because the row is either there or it is not."},
 {"q": "What does at-least-once actually mean for a consumer?",
  "a": "The message is never lost and may be delivered more than once, especially during rebalances and restarts. So the consumer must be idempotent: processing the same message twice leaves the same state. The reliable way is to record the message id in the same transaction as the effect, so the second delivery finds the record and does nothing. Checking whether the work was done before doing it is not enough, because two consumers can both check and both proceed."},
 {"q": "How do you get ordering in Kafka, and what breaks it?",
  "a": "Order is guaranteed within a partition only, so you key events by the entity that needs ordering, which pins them to one partition. It breaks when the key is not the entity, when the partition count changes and the key to partition mapping shifts, and during a rebalance when messages are redelivered from an older offset. That last one is why ordering and idempotency are always discussed together."},
 {"q": "When would you choose orchestration over choreography?",
  "a": "When the flow has several steps, needs compensation, or someone will ask where a specific order is. An orchestrator holds the state of the workflow in one place, which makes it debuggable, resumable and visible. Choreography is cheaper to extend and has no central point of failure, but the workflow exists only as an emergent pattern, so nobody can answer that question without reading five services. Many systems use choreography between domains and orchestration inside a business process."},
 {"q": "How do you evolve an event schema without breaking consumers?",
  "a": "Treat the event as a public interface. Add optional fields with defaults, never remove a field or change its type, and rename by writing both names for one release. Enforce it with a schema registry in a backward compatible mode so an incompatible publish fails in CI rather than in a consumer at night. Consumers must also ignore fields they do not know, which is the other half of the contract and the half teams forget."},
 {"q": "What is the difference between event sourcing and CQRS?",
  "a": "Event sourcing makes the sequence of events the source of truth, with current state derived by replay. CQRS separates the write model from the read model so each can be shaped for its job. They are independent: you can have CQRS with a normal table and an event-fed projection, which is common, and event sourcing without CQRS, which is rare. Event sourcing is worth its cost when history is the business, such as a ledger, and expensive when you only wanted a read model."},
 {"q": "How do you debug a flow that spans five services and a broker?",
  "a": "With a correlation id created at the first event and carried in every subsequent message, plus a queryable record of what each consumer did with each message: id, status, attempts, last error. Then a question about a specific order is a join across the event log, the consumer records and the effects, instead of an afternoon of log grepping. The second half is a monitor on the gap between events published and events consumed, because a flow that stops silently is the expensive failure."},
 {"q": "What happens when a consumer cannot process a message?",
  "a": "It must not block the partition forever. Retry a bounded number of times with backoff, then park the message in a dead letter topic with the error and the attempt count, commit past it, and alarm on the depth of that topic. The DLQ is a holding area, not a fix: you then correct the data or the code and replay. Without a bound, one malformed message stops every healthy event behind it and the symptom looks like a throughput problem."},
 {"q": "How do you decide whether a flow should be synchronous or event-driven?",
  "a": "By asking whether the caller needs the answer to continue. If the user is waiting for the result, a call with a deadline is simpler and gives you an error you can show. If the work can happen later, or has several independent consumers, or must survive a consumer being down, an event is better. The failure mode of getting it wrong is a checkout that fails because email is down, or a user staring at a spinner while a report is generated asynchronously."},
]

PAGE["practice"] = [
 {"task": "Take one handler in a service you can read and write down every side effect it has after the database commit. Then move the non-database ones into an outbox table in the same transaction, and run a relay that publishes them.",
  "good": "You can kill the process at any point during the handler and the event still arrives exactly once, because the row and the business change commit together. You can also show the outbox being pruned and the relay being restarted mid-batch without a duplicate."},
 {"task": "Break a consumer on purpose: kill it between the effect and the offset commit, three times, and count the effects.",
  "good": "After adding a deduplication record in the same transaction as the effect, the count stays at one. You can explain why a check before the effect would not have held, and you have the test in the suite rather than in your memory."},
 {"task": "Write down the correlation id path for one business flow end to end, from the first event to the last effect, and then answer a real question with it: why did this customer get two emails?",
  "good": "The answer is one query across the event log and the consumer records, not a log search. You also have an alarm on the gap between published and consumed events, and you know what a growing gap looks like before it becomes a support ticket."},
]

PAGE["next"] = [
 ["Kafka documentation: design and delivery semantics", "https://kafka.apache.org/documentation/#design"],
 ["Enterprise Integration Patterns: messaging channels and routing", "https://www.enterpriseintegrationpatterns.com/patterns/messaging/"],
 ["Transactional outbox, explained with the dual write problem", "https://microservices.io/patterns/data/transactional-outbox.html"],
 ["CloudEvents: a common envelope for events", "https://cloudevents.io/"],
]

COMPANY = [
 {"title": "A marketplace that moved order fulfilment onto a broker",
  "context": "A marketplace with a Rails monolith, 40 engineers, and fulfilment, billing and search all called synchronously from the order controller. The order endpoint had the latency of the slowest of the three and failed whenever search was reindexing. The team moved fulfilment and search onto a broker over two quarters, kept billing synchronous because the user waits for the payment result, and wrote down the delivery guarantees for each topic before the first one shipped.",
  "flow": [
   {"step": "Write the event in the same transaction as the order, so a crash cannot separate them.",
    "code": r"""ActiveRecord::Base.transaction do
  order = Order.create!(params)
  Outbox.create!(topic: "order-placed", payload: OrderPlacedV2.new(order).to_h)
end"""},
   {"step": "Publish from the outbox with a relay, not from the controller.",
    "code": r"""Outbox.where(published_at: nil).limit(500).each do |row|
  producer.publish(row.topic, key: row.payload[:order_id], value: row.payload.to_json)
  row.update!(published_at: Time.now)
end"""},
   {"step": "Make each consumer idempotent on the message id, because the broker is at-least-once.",
    "code": r"""ProcessedMessage.transaction do
  next if ProcessedMessage.exists?(consumer: "search", message_id: msg.id)
  SearchIndex.upsert(msg.payload)
  ProcessedMessage.create!(consumer: "search", message_id: msg.id)
end"""},
   {"step": "Bound retries and park poison messages so one bad order cannot stop a partition.",
    "code": r"""# consumer config
max_attempts: 5
on_failure: publish to "order-placed.dlq" with error and attempt count, then commit"""},
   {"step": "Alarm on the gap between published and consumed, per topic, before the support tickets.",
    "code": r"""# orders created vs order-placed consumed, per minute
# alarm when the gap grows for 10 minutes, or when dlq depth is above 0 for 5"""},
  ],
  "failures": [
   {"what": "The first version published from an after_commit callback instead of an outbox row.",
    "why": "A deploy during a traffic spike killed workers between the commit and the publish, and eleven orders existed with no event, so fulfilment never picked them.",
    "fix": "Move the publish into an outbox row written in the same transaction, and add a reconciliation job that compares orders against events and reports a gap."},
   {"what": "The search consumer applied events in arrival order with no version check.",
    "why": "The producer keyed by event id, so one product's updates landed in different partitions and an older price sometimes overwrote a newer one.",
    "fix": "Key by product id and add a version guard in the consumer, so a stale event is dropped rather than applied."},
   {"what": "Retries were unbounded and the consumer seeked back to the failed offset.",
    "why": "One malformed address field stopped a partition for six hours while the other partitions looked healthy, so the dashboard showed a partial outage as a throughput dip.",
    "fix": "Bound the attempts, park the message in a dead letter topic, and alarm on per-partition lag so a blocked partition is visible on its own."},
  ],
  "question": "Which calls did you keep synchronous, and how did you decide? Anything the user is waiting for, which is the payment result, stayed a call with a deadline. Everything the user does not see became an event, because a reindex or a warehouse pick should never be able to fail a checkout."},
 {"title": "A payments team that chose an orchestrator over choreography",
  "context": "A payments platform with four steps that must happen in order: reserve the amount, run the fraud check, capture, and issue a receipt. It started choreographed, with each service listening for the previous event, and the team could not answer where a specific payment was stuck. They moved the sequence into a coordinator that persists each step and can be resumed, while the services kept publishing events for anything that is genuinely a fact.",
  "flow": [
   {"step": "Write the workflow down as steps with a compensation for each one.",
    "code": r"""steps = [
  Step("reserve",  reserve,  compensate: release),
  Step("fraud",    check,    compensate: :noop),
  Step("capture",  capture,  compensate: refund),
  Step("receipt",  receipt,  compensate: :noop),
]"""},
   {"step": "Persist the state of each step before and after the call, so a crash resumes instead of restarting.",
    "code": r"""UPDATE workflow_steps SET status = 'started', attempt = attempt + 1
WHERE workflow_id = $1 AND step = 'capture';
-- after the call, status = 'done' or 'failed', in the same transaction as the effect"""},
   {"step": "Compensate in reverse when a later step fails, and record the compensation itself.",
    "code": r"""# capture failed after reserve succeeded
release(reservation_id)   # idempotent, keyed by reservation id
UPDATE workflow_steps SET status = 'compensated' WHERE step = 'reserve';"""},
   {"step": "Expose the workflow state, because the first question in every incident is where is this payment.",
    "code": r"""GET /payments/p-4471/workflow
{"workflow_id":"wf-4471","current":"capture","steps":[
  {"step":"reserve","status":"done","at":"09:41:02"},
  {"step":"fraud","status":"done","at":"09:41:03"},
  {"step":"capture","status":"failed","attempts":3,"error":"issuer timeout"}]}"""},
   {"step": "Alert on workflows that are older than the expected duration, not on error counts alone.",
    "code": r"""SELECT count(*) FROM workflows
WHERE status = 'running' AND started_at < now() - interval '5 minutes';
-- stuck workflows are the failure mode of an orchestrator, so they get their own alarm"""},
  ],
  "failures": [
   {"what": "The choreographed version had no owner of the sequence.",
    "why": "When the fraud event never arrived, nothing retried and nothing compensated, and support could only see that a payment was pending. Answering where is this payment meant reading four services' logs.",
    "fix": "Introduce a coordinator that owns the sequence and exposes its state per payment, while services keep publishing facts for other consumers."},
   {"what": "The coordinator retried a capture without an idempotency key.",
    "why": "A timeout on the issuer call was retried and the card was captured twice, because the second call looked like a new request to the provider.",
    "fix": "Key every step's external call by workflow id and step name, so a retry is the same request as far as the provider is concerned."},
   {"what": "The coordinator held workflow state only in memory between steps.",
    "why": "A restart during a rolling deploy lost the sequence mid-flight and the payment stayed reserved but never captured, with nothing to resume from.",
    "fix": "Persist each step's state before and after the call, and resume from the last recorded step on startup."},
  ],
  "question": "Why not keep choreography and add a status service? Because the status would have been a second copy of the truth with no authority over it. The sequence needed an owner that could retry and compensate, and that owner is the orchestrator."},
]

PROJECTS = [
 {"title": "An outbox and relay for one service",
  "brief": "Take a service that writes a row and then publishes an event, and make the publish survive a crash at any point. You are building the smallest version of the pattern that real systems use, and proving it with a kill test rather than an argument.",
  "time": "An evening",
  "stack": "Postgres, Python or Go, any broker (Kafka, RabbitMQ, or Redis Streams if that is what you have)",
  "steps": [
   {"text": "Create the outbox table and write the event inside the same transaction as the business change.",
    "code": r"""CREATE TABLE outbox (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  topic text NOT NULL, payload jsonb NOT NULL,
  created_at timestamptz DEFAULT now(), published_at timestamptz);"""},
   {"text": "Write a relay that claims a batch, publishes it, and marks it, and that can run twice safely.",
    "code": r"""rows = SELECT ... WHERE published_at IS NULL ORDER BY created_at
       LIMIT 100 FOR UPDATE SKIP LOCKED
for r in rows: producer.publish(r.topic, r.payload)
UPDATE outbox SET published_at = now() WHERE id = ANY(ids)"""},
   {"text": "Kill the process between the commit and the publish, and between the publish and the mark.",
    "code": r"""# kill -9 at each point, then restart the relay
# the event must arrive once, and the row must end up marked"""},
   {"text": "Add pruning and a lag metric, because an outbox nobody prunes becomes the biggest table you own.",
    "code": r"""DELETE FROM outbox WHERE published_at < now() - interval '7 days';
-- metric: count(*) WHERE published_at IS NULL, and max(now() - created_at)"""},
  ],
  "done": ["A kill test that shows no lost and no duplicated event at any of the three kill points",
           "A relay that is safe to run as two processes at once, thanks to SKIP LOCKED",
           "A lag metric and an alarm on unpublished rows older than a minute",
           "A note on what happens to the outbox when a consumer is down for an hour"],
  "learn": "The gap between two writes is the whole problem, and closing it is a database decision rather than a broker feature. You also learn why the relay is the part that has to be boring."},
 {"title": "A consumer that survives redelivery and a poison message",
  "brief": "Build one consumer with the three properties that matter: idempotent on the message id, bounded retries, and a dead letter topic with a replay path. Then break it on purpose until those properties hold.",
  "time": "An evening or two",
  "stack": "Kafka or RabbitMQ, any language with a client, a database for the deduplication record",
  "steps": [
   {"text": "Consume a topic and record the message id in the same transaction as the effect.",
    "code": r"""INSERT INTO processed (consumer, message_id) VALUES ('c1', $1)
ON CONFLICT DO NOTHING RETURNING message_id;
-- no row returned means duplicate: commit and skip"""},
   {"text": "Add bounded retries with backoff, and park the message when the bound is reached.",
    "code": r"""attempts = header("attempts", 0) + 1
if attempts > 5: publish("topic.dlq", msg, headers={"error": e, "attempts": attempts})
                commit(); continue"""},
   {"text": "Force a rebalance mid-processing and confirm the effect count does not move.",
    "code": r"""# scale the consumer group from 2 to 4 pods while it is processing
# SELECT count(*) FROM effects WHERE key = 'k-1';   must stay 1"""},
   {"text": "Feed it a malformed message and confirm the partition keeps moving.",
    "code": r"""# publish one message with a null required field
# watch the lag: it must return to zero, and the dlq must have exactly one message"""},
   {"text": "Write the replay path: read the DLQ, fix the data, republish to the original topic.",
    "code": r"""for m in dlq.read(): fixed = repair(m.payload); producer.publish("topic", fixed)"""},
  ],
  "done": ["An effect count that stays at one through a rebalance and a restart",
           "A DLQ with exactly the poison message, carrying its error and attempt count",
           "A replay command that is safe to run twice",
           "An alarm on DLQ depth and on per-partition lag"],
  "learn": "Idempotency is a storage decision, not a code style, and a dead letter topic is a queue with an owner and a replay path rather than a place messages go to be forgotten."},
 {"title": "Trace one event through four services",
  "brief": "Take a flow with a producer and three consumers and make it answerable: for one business id, show every event, every consumer that saw it, what it did, and how long it took. This is the project that turns an event-driven system from a rumour into something you can debug.",
  "time": "A weekend",
  "stack": "Any broker, three small services, OpenTelemetry or a correlation id you pass yourself",
  "steps": [
   {"text": "Create a correlation id at the first event and carry it in every message and every log line.",
    "code": r"""{"type": "order-placed", "order_id": "o-1201", "correlation_id": "corr-77a1"}"""},
   {"text": "Record what each consumer did with each message, keyed by the same id.",
    "code": r"""CREATE TABLE processed (consumer text, message_id text, correlation_id text,
  status text, attempts int, last_error text, processed_at timestamptz);"""},
   {"text": "Build one query that reconstructs the flow, and one page that renders it.",
    "code": r"""SELECT correlation_id, consumer, message_id, status, attempts, processed_at
FROM processed WHERE correlation_id = 'corr-77a1' ORDER BY processed_at;"""},
   {"text": "Add the gap metric: events published minus events consumed, per topic, over time.",
    "code": r"""# alarm when the gap grows for 10 minutes, per topic, not only in total"""},
   {"text": "Answer three real questions with it: why two emails, where a payment stopped, and which consumer is slow.",
    "code": r"""# two emails: two message ids for one correlation id, same consumer
# stuck payment: no processed row for the capture consumer
# slow consumer: p95 processed_at - event created_at, by consumer"""},
  ],
  "done": ["One query that shows the whole flow for a business id",
           "A page or a CLI that renders it without touching a log file",
           "A published-versus-consumed gap metric with an alarm",
           "Three questions answered from the data instead of from grep"],
  "learn": "A correlation id and a processing record replace the stack trace you gave up, and the gap metric is what catches a flow that stopped quietly rather than loudly."},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical", "debugging", "system design",
 "fundamentals", "practical",
]

DIAGRAMS = {"concept": {
 "The dual write problem and the outbox": {
  "svg": chain([
   {"t": "Business handler", "s": "one request, one decision about an order", "f": "fails here: it writes to two systems and owns neither of them together"},
   {"t": "Database commit", "s": "the order row becomes true", "f": "fails here: the process dies right after this commit and the event was never sent"},
   {"t": "Publish", "s": "a separate call to the broker, outside the transaction", "f": "fails here: a slow or unavailable broker turns a committed order into an order nobody hears about"},
   {"t": "Outbox row", "s": "the event, written in the same transaction as the order", "f": "fails here: the outbox grows without pruning and becomes the largest table in the database"},
   {"t": "Relay", "s": "claims unpublished rows, publishes, marks them done", "f": "fails here: it publishes twice after a crash before the mark, which is why consumers must be idempotent"},
   {"t": "Consumer", "s": "reads the event and acts, once per message id", "f": "fails here: without a deduplication record, a redelivery is a second effect"},
  ]),
  "caption": "Where the event is lost in the naive version, and the two writes that replace it.",
  "steps": steps(
   ("Business handler", "receives one request and decides what is true", "the order fields and the intent to publish", "the handler writes to the database and the broker, and nothing makes those two agree, so every failure mode between them is yours"),
   ("Database commit", "makes the order row visible to everyone", "a durable row, with a transaction id", "a crash immediately after this commit leaves an order that exists and an event that never will, and no error anywhere"),
   ("Publish", "sends the event to a broker that may be slow, down or unreachable", "a message with a key and a payload", "if the broker is unavailable the handler has already committed, so the only options are to fail a committed request or to lose the event"),
   ("Outbox row", "writes the event into the same database, in the same transaction", "a row in the outbox table, committed with the order", "the outbox is now a queue inside your database, so it needs pruning, an index on unpublished rows, and a size you watch"),
   ("Relay", "reads unpublished rows, publishes them, and marks them", "the event, and then a published_at timestamp", "a crash between the publish and the mark publishes again after restart, which is acceptable only because consumers deduplicate"),
   ("Consumer", "acts on the event once per message id, in its own time", "the effect, and a record of the message id", "a redelivery without a deduplication record is a second charge or a second email, and the broker will redeliver during any rebalance"),
  ),
 },
 "Choreography and orchestration": {
  "svg": chain([
   {"t": "Order placed", "s": "the event that starts everything", "f": "fails here: two events are published for one order and two workflows start"},
   {"t": "Choreography", "s": "each service listens and decides for itself", "f": "fails here: nobody owns the sequence, so a missing step is invisible"},
   {"t": "Orchestrator", "s": "holds the steps and the state of one workflow", "f": "fails here: it becomes a service you must run, version and keep available"},
   {"t": "Step call", "s": "one step, keyed so a retry is the same request", "f": "fails here: a retry without a key captures the card twice"},
   {"t": "Compensation", "s": "reverse the steps that already succeeded", "f": "fails here: a compensation that is not retried leaves money reserved forever"},
   {"t": "State and alerting", "s": "where is this payment, answerable in one query", "f": "fails here: stuck workflows with no alarm are the orchestrator's own failure mode"},
  ]),
  "caption": "Two ways to run the same four steps, and what each one makes hard.",
  "steps": steps(
   ("Order placed", "publishes the fact that the flow begins", "order id, correlation id, amount", "without a key and an idempotent start, a redelivery starts a second workflow for the same order"),
   ("Choreography", "lets each service react to the previous event on its own", "an event per completed step", "no single place knows the sequence, so a step that never fires looks like silence rather than failure, and support cannot answer where the order is"),
   ("Orchestrator", "owns the sequence and persists the state of each step", "a workflow id and the current step", "the coordinator is now on the critical path of every order, so its availability and its deploys become the system's availability"),
   ("Step call", "performs one external action with a key derived from the workflow", "the call, carrying the same idempotency key on every attempt", "a timeout retried without a key is a second capture, and the provider is behaving correctly when it does it"),
   ("Compensation", "undoes the steps that already succeeded, in reverse order", "a release or a refund, keyed by the step", "a compensation that fails silently leaves an amount reserved against a customer with no order, and nothing retries it"),
   ("State and alerting", "answers where is this workflow, and alarms on stuck ones", "a queryable state per workflow, plus an age", "without an age alarm, workflows accumulate in running forever, and the first person to notice is the customer"),
  ),
 },
}}

VIDEOS = {
 "An event is a fact, a command is a request": {
  "id": "gOuAqRaDdHA", "title": "Event-Driven Architecture: Explained in 7 Minutes!",
  "channel": "Alex Hyett", "length": "7:17", "views": "299K",
  "why": "The clearest short definition of the difference between telling the system something happened and telling it to do something, which is the distinction the rest of this page depends on. Seven minutes, no filler, and the largest audience of anything here for a reason."},
 "Choreography and orchestration": {
  "id": "HiwOx-W1TIA", "title": "Designing Workflows in Microservices - Orchestration vs Choreography",
  "channel": "Arpit Bhayani", "length": "17:26", "views": "60K",
  "why": "Seventeen minutes on the actual trade: what each style costs you when a step fails, and why the answer depends on who has to answer where is this order. He draws the failure paths rather than the happy path, which is the part that matters."},
 "The dual write problem and the outbox": {
  "id": "5YLpjPmsPCA", "title": "What is the Transactional Outbox Pattern? | Designing Event-Driven Microservices",
  "channel": "Confluent, an IBM Company", "length": "5:30", "views": "74K",
  "why": "Five minutes from the people who build Kafka, on exactly the gap this concept is about: why a database commit and a publish cannot be one write, and what the outbox row changes. Short enough to watch before you implement it."},
 "At-least-once delivery and idempotency": {
  "id": "A_mstzRGfIE", "title": "Event-Driven Architectures Done Right, Apache Kafka - Tim Berglund - Devoxx Poland 2021",
  "channel": "Devoxx Poland", "length": "50:53", "views": "223K",
  "why": "Fifty minutes on what delivery guarantees actually mean in a Kafka system, including the parts vendors leave out: redelivery during rebalances, consumer offsets, and why exactly-once stops at your process boundary. The best long watch here."},
 "Ordering, partitions and consumer groups": {
  "id": "W25_BbZCZD0", "title": "Event-Driven Architecture Full Course: Beginner to Advanced",
  "channel": "System Design Lab", "length": "1:52:56", "views": "38K",
  "why": "A full course rather than a single explanation, useful as a reference for the partition and consumer group mechanics that decide ordering. Nearly two hours, so watch the Kafka sections for this concept and keep the rest for later."},
 "The event schema is the interface": {
  "id": "Fb_0UOD2X2I", "title": "Event Driven Architecture EXPLAINED in 15 Minutes",
  "channel": "Modern Software Engineering", "length": "14:55", "views": "54K",
  "why": "Fifteen minutes on how the pieces fit together, which is the context you need before a schema argument makes sense. It does not cover schema registries; use it for the shape of the system, then the rules on this page for the contract."},
 "Event sourcing and CQRS": {
  "id": "8JKjvY4etTY", "title": "Event Sourcing - Greg Young - GOTO 2014",
  "channel": "GOTO Conferences", "length": "54:24", "views": "103K",
  "why": "The talk that made event sourcing a mainstream idea, from the person who named it. Fifty four minutes, opinionated and concrete about what it costs, including his own warning that most teams asking for it do not want it."},
 "Debugging a flow with no stack trace": {
  "id": "ub7Sp6vC_j8", "title": "Event-Driven Architecture Explained End-to-End | System Design with Microsoft SWE",
  "channel": "Mayank Joshi", "length": "28:21", "views": "8.9K",
  "why": "Walks one request across several services end to end, which is the mental model you need before you can follow a single event through a system. Small channel at 8.9K views, and the least polished of the eight, so treat it as a walkthrough rather than a reference."},
}
