# -*- coding: utf-8 -*-
"""Deep page: Event-driven architecture."""

PAGE = {
    'title': 'Event-Driven Architecture',
    'standfirst': 'An event is a statement that something already happened. Building on that sentence changes how services talk, how they fail, and how you find out why. It also moves every hard problem from code into delivery: duplication, ordering, schema drift and the trace that stops at a queue. This page is about the mechanics, not the diagram.',
    'what': {
     'plain': 'Event-driven architecture means services communicate by publishing facts about what happened, and other services react to those facts when they can. The publisher does not know who listens, the consumer does not block the producer, and the broker sits in between holding messages until they are read. What you get is decoupling in time: the checkout can finish while the email service is down. What you take on is that nothing is synchronous any more, so every guarantee you used to get from a function call, which is that it either returned or threw, has to be built deliberately or accepted as missing.',
     'picture': 'An order is placed. The order service writes the order row and publishes order-created. Three consumers react: fulfilment picks stock, billing charges the card, search reindexes the order. Billing is deployed for ten minutes and its consumer is down, so the event sits in the topic and is delivered when it comes back. That is the win. The cost shows up on the day the order service crashes between the database commit and the publish, and the order exists with no event, so nothing downstream ever happens. Nobody notices until a customer calls.',
     'aside': 'The single most useful sentence in this area is that an event is in the past tense. If your message says charge-card, it is a command with a different name, and the producer still owns the outcome. That distinction decides who is allowed to retry, who owns the failure, and whether the producer has to know about its consumers.',
    },
    'why': {
     'problem': 'A checkout that calls four services in a row has the latency of all four added together and the availability of all four multiplied. If email is down, checkout fails, which is absurd, because email has nothing to do with taking money. Coupling in time is what event-driven design removes: the producer finishes its job and the consumers catch up on their own schedule.',
     'before': 'Before brokers, the answer was a shared database and a batch job, and for a single team that still works. The change came when one action had to trigger work in systems that could not share a transaction: a warehouse, a search index, a billing provider, a data warehouse. Once those exist, a durable log between them is the only honest way to say what happened without making the caller wait for all of them.',
     'aside': 'Events are also the only practical way to keep a read model in step with a write model when the two have different shapes. That is why so much of this overlaps with caching and with search: the projection is a cache that is maintained by a consumer instead of by a timeout.',
    },
    'concepts': [
     {
      'name': 'An event is a fact, a command is a request',
      'body': "An event says what happened, in the past tense, with enough detail that a consumer can act without asking a follow-up question. A command says what should happen next, addressed to a specific handler. The difference is not style, it decides ownership. With an event, the producer has already committed its change and the outcome is its own; consumers may react in any way they like, including ignoring it. With a command, the sender is asking someone else to do something, and has to handle refusal, retry and failure. Most systems that claim to be event-driven are actually sending commands through a broker, which is why the producer ends up knowing every consumer and every consumer's retry policy. Write the event with the fields a consumer needs, name it after the fact, and let the consumer decide what to do about it.",
      'code': '''// a command: addressed, imperative, the sender owns the outcome
{"type": "charge-card", "order": "o-1201", "amount": 4999, "card": "pm_8891"}

// an event: past tense, self-contained, the producer owns only the fact
{"type": "order-placed", "order_id": "o-1201", "customer_id": "c-8891",
 "amount": 4999, "currency": "INR", "placed_at": "2026-12-28T09:41:02Z",
 "items": [{"sku": "SKU-19", "qty": 2}], "schema_version": 3}

// the naming test in a review
// "order-placed" tells a consumer what is true now
// "process-order" hides a workflow behind a message, and the sender will regret it''',
      'lang': 'javascript',
     },
     {
      'name': 'Choreography and orchestration',
      'body': 'Choreography means each service listens for events and decides for itself what to do, so the workflow exists only as an emergent pattern across consumers. It is simple to add a consumer and impossible to answer the question of what the system does for one order. Orchestration means a coordinator calls each step in order and owns the state of the workflow, which makes the flow readable in one place and makes the coordinator a service you now have to run, version and keep available. Most real systems are choreographed at the edges and orchestrated inside a business process: the order service reacts to order-placed, and a payment workflow coordinator drives the four steps that must happen in sequence with compensation. The rule of thumb is that a flow with three or more steps, any compensation, and a human asking where my order is, wants an orchestrator, because you will be asked that question.',
      'code': '''# choreography: each service reacts, nobody owns the whole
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
saga.start(order_id="o-1201")   # state persisted per step, resumable after a crash''',
      'lang': 'python',
     },
     {
      'name': 'The dual write problem and the outbox',
      'body': 'The moment you write to a database and publish to a broker in the same handler, you have two systems that can disagree. Commit then publish, and a crash in between loses the event. Publish then commit, and a rollback leaves a consumer acting on something that never happened. There is no ordering of those two writes that is safe, because they are not in the same transaction. The outbox pattern fixes it by making the publish part of the same database write: insert the event into an outbox table in the transaction that changes the business data, and let a separate process read the outbox and publish. Now the database decides, once, whether both the order and the event exist. The relay is a small loop that can crash and restart without losing anything, because the row is either there or it is not.',
      'code': '''-- one transaction, two writes, both or neither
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
DELETE FROM outbox WHERE published_at < now() - interval '7 days';''',
      'lang': 'sql',
     },
     {
      'name': 'At-least-once delivery and idempotency',
      'body': 'Almost every broker you will use promises at-least-once, which means a message is never lost and sometimes delivered twice. Exactly-once is a property of a closed system you control end to end, and the moment a consumer calls an external payment provider, it is gone. So the consumer has to be idempotent: processing the same message twice must leave the same state as processing it once. The practical way is a deduplication key stored with the effect, in the same transaction, so the record of having done the work and the work itself commit together. The second delivery finds the key and returns the first result. Anything else, such as checking before doing, has a window where two consumers both check, both find nothing, and both charge the card.',
      'code': '''-- the effect and the record of it commit together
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
Idempotency-Key: msg-8f21''',
      'lang': 'sql',
     },
     {
      'name': 'Ordering, partitions and consumer groups',
      'body': "A topic is split into partitions, and order is only guaranteed within a partition, never across the topic. The producer chooses the partition, usually by hashing a key, so every event for one order goes to the same partition and arrives in order. Consumers in a group split the partitions between them, which is how you scale: more consumers up to the number of partitions, and no further. Two things break in practice. The first is a key that is not the thing you need ordered, for example hashing the event id, which spreads one order's events across partitions and lets an update land before the create. The second is a rebalance, when a consumer joins or dies and partitions move, because messages that were in flight are redelivered and the new owner may start from an older offset. Ordering plus redelivery is why idempotency is not optional: you get in-order duplicates, and the consumer has to absorb them.",
      'code': '''# key choice decides ordering, so key by the entity, not the event
producer.send("order-events", key=order_id.encode(), value=payload)
# all events for o-1201 land in one partition, in append order

# a consumer group scales only to the partition count
kafka-topics --bootstrap-server broker:9092 --describe --topic order-events
# PartitionCount: 12    ConsumerCount: 12    <- a 13th consumer sits idle

# watch the lag per partition during a rebalance, because that is where duplicates come from
kafka-consumer-groups --bootstrap-server broker:9092 --describe --group billing
# order-events  3   41,208   40,900   308   billing-2    <- lag, then redelivery''',
      'lang': 'bash',
     },
     {
      'name': 'The event schema is the interface',
      'body': 'Once an event leaves your service, its shape is a public interface with unknown consumers. You cannot see them, you cannot deploy them, and you cannot ask them to upgrade on your schedule. That makes every field a commitment: adding an optional field is safe, removing one is not, changing a type is a break, and renaming is a remove plus an add. The workable rule is that consumers must ignore fields they do not know and must not require fields that were not in the version they were written for, and that the producer keeps both names during a transition. A schema registry with a compatibility mode turns this from discipline into a build failure, which is the only kind of rule that survives a Friday afternoon.',
      'code': r'''# registry set to backward compatibility: a new schema must be readable by old consumers
curl -s -X PUT http://registry:8081/config/order-events \
  -H 'Content-Type: application/json' -d '{"compatibility":"BACKWARD"}'

# the safe change: add an optional field with a default
{"type": "record", "name": "OrderPlaced", "fields": [
  {"name": "order_id", "type": "string"},
  {"name": "amount", "type": "int"},
  {"name": "currency", "type": "string", "default": "INR"}   # new, optional
]}

# the unsafe change, now rejected at publish time instead of at 3am
# {"name": "amount", "type": "string"}    type change, breaks every consumer''',
      'lang': 'bash',
     },
     {
      'name': 'Event sourcing and CQRS',
      'body': 'Event sourcing stores the sequence of events as the source of truth and derives current state by replaying them. CQRS splits the write model from the read model, so each can have the shape its job needs. They are separate ideas that are often used together, and both are heavy. Event sourcing gives you a complete audit trail, the ability to rebuild any projection, and answers to questions about the past that nobody thought to ask. It costs you every query you used to write against a table, because there is no table: reads go through projections you maintain, and a new question means a replay. CQRS alone is much cheaper and much more common, and it is what most people actually need: write the normalised row, publish an event, keep a denormalised read model current. Reach for event sourcing when the history is the business, such as a ledger or a workflow with legal states, not because the pattern sounds mature.',
      'code': '''-- the event store: append only, one row per fact, never updated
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
SELECT max(version) FROM projection_checkpoints WHERE name = 'order_summary';''',
      'lang': 'sql',
     },
     {
      'name': 'Debugging a flow with no stack trace',
      'body': "In a request-response system, a failure gives you a stack trace and a request id and you follow it. In an event-driven system the trace stops at the publish, and the work continues in another process minutes later, so the failure surfaces somewhere unrelated to its cause. What replaces the stack trace is a correlation id that is created at the start and carried in every event, plus a record of what each consumer did with each message. The practical minimum is three things you can query: the event with its id and timestamp, the consumer's processing record keyed by the same id, and the effect it wrote. When those three are in the same place, a question like why did this customer get two emails becomes a join instead of an afternoon.",
      'code': '''// carry one id from the first event to the last effect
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
// events published vs events consumed, per topic, alarm on a growing gap''',
      'lang': 'javascript',
     },
     {
      'name': 'Dead letter queues and poison messages',
      'body': 'A message that always fails is worse than a message that fails once, because a consumer that retries it forever blocks the partition behind it and the queue depth grows with work nobody can do. The dead letter queue is the escape: after a bounded number of attempts a message is moved to a separate queue or topic with its failure reason and its original headers, the consumer moves on, and the poison stops being a stall and becomes a queue somebody works. The design details decide whether it helps. The attempt count has to be bounded and the delay between attempts has to grow, or a transient failure gets dead-lettered on the first blip. The move has to be atomic with the offset commit, or a crash between them either loses the message or re-delivers it. The DLQ needs a consumer itself, because an unread dead letter queue is a silent data loss with extra steps, and it needs the original payload plus the error, so a replay is possible after the fix. Worked example: a schema change makes one field null, every message with that field fails, and within a minute a retry-forever consumer has a million-message backlog; with five attempts then a DLQ, the backlog stays at zero and one queue holds the failures with the same error repeated, which is the signal that it is a code bug and not a data one.',
      'code': '''import json
import time

MAX_ATTEMPTS = 5

def consume(message, handler, publish):
    headers = message.headers or {}
    attempt = int(headers.get("x-attempt", 0)) + 1
    try:
        handler(json.loads(message.body))
    except Exception as exc:
        if attempt >= MAX_ATTEMPTS:
            # park it with the reason and the original payload, so a replay is
            # possible after the fix. this is not a drop, it is a queue.
            publish("orders.dlq", body=message.body, headers={
                **headers,
                "x-attempt": str(attempt),
                "x-error": f"{type(exc).__name__}: {exc}",
                "x-original-topic": message.topic,
                "x-failed-at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
            return "dead_lettered"
        # bounded, with growing delay: a blip must not be dead-lettered
        publish(message.topic, body=message.body, headers={
            **headers, "x-attempt": str(attempt),
        }, delay_seconds=min(60, 2 ** attempt))
        return "retry"
    return "ok"

# what makes a DLQ useful rather than a bin:
#   bounded attempts, growing delay, and the error stored with the payload
#   a consumer for the DLQ, with an alert on its depth
#   a replay path that re-publishes to the original topic after the fix
# the mistake: retrying forever, which turns one poison message into a stalled
# partition and a backlog that grows while nobody is looking.''',
      'lang': 'python',
     },
     {
      'name': 'Eventual consistency and UX',
      'body': "An event-driven system is eventually consistent by construction: the write returns before the read model has caught up, so a user who acts and then looks can see their own change missing. That is not a bug to be fixed with a stronger database, it is a property to be designed around, and the design has three moves. Show the user's own write immediately from the response, so the UI does not depend on the projection at all: the POST returns the created object and the client renders that until the read model catches up. Read your writes deliberately for the screens that matter, by routing that user's reads to the source of truth for a short window after a write, which is a small exception rather than a global one. And when neither is possible, make the wait visible: a pending state that resolves, rather than a spinner that implies the system is broken. Worked example: a transfer that returns 202 and a transaction id, with the balance read from the ledger for that user for ten seconds after the write, shows the new balance immediately and still lets the reporting read model lag by a minute. The mistake is a UI that reads only the projection and then blames the message broker, or worse, a global read-from-primary that throws away the scalability the events were introduced for.",
      'code': '''// the three moves, in the order to try them
async function transfer(fromId, toId, amount) {
  const res = await fetch('/transfers', {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'idempotency-key': crypto.randomUUID() },
    body: JSON.stringify({ fromId, toId, amount }),
  });
  const transfer = await res.json();          // 202: accepted, not projected yet

  // 1. render the user's own write from the response, not from the projection
  showPendingTransfer(transfer);

  // 2. for this user, read from the source of truth for a short window
  const until = Date.now() + 10_000;
  await pollUntil(async () => {
    const balance = await fetch(`/accounts/${fromId}/balance?read=primary`);
    const b = await balance.json();
    if (b.projectedAt >= transfer.acceptedAt) {
      renderBalance(b);                       // the projection has caught up
      return true;
    }
    // 3. while waiting, say what is happening rather than spinning
    renderPending(transfer.id, b.projectedAt);
    return Date.now() > until;
  }, 500);
}

// the mistake: a screen that reads only the read model, shows the old balance,
// and is blamed on the broker. and its overcorrection: a global read-from-primary
// that removes the reason the events existed.''',
      'lang': 'javascript',
     },
     {
      'name': 'CDC and change capture: events without changing the producer',
      'body': "Change data capture reads a database's write-ahead log and turns each committed change into an event, so a system that cannot be modified to publish events still produces them. That is its whole value: the legacy admin tool that writes orders directly keeps working, and downstream consumers get order events anyway, because the log sees every committed change rather than only the ones a developer remembered to publish. The mechanics to know: the log position is the offset, so a consumer restart resumes exactly where it was; the event is the row image (before, after, or both) rather than a business fact, so a consumer has to interpret it; and deletes appear as deletes, which a timestamp-polling approach cannot see at all. The costs are real: the connector is a new piece of infrastructure with its own lag, the row image leaks the schema, so a column rename becomes a consumer break, and a bulk migration produces a flood of changes that downstream must survive. Worked example: a nightly batch job that updates a million rows emits a million change events in ten minutes, which is exactly the load a consumer sized for steady traffic cannot absorb; the fix is a filter on the connector or a downstream that can batch. The mistake is treating CDC as an event stream of business facts rather than of row images, which is how a consumer ends up depending on a column that a DBA later renames.",
      'code': '''-- a Debezium-style change event as it arrives, and how a consumer should read it
--
-- the envelope: op, before, after, source (with the log position)
-- {"op": "u",
--  "before": {"id": 8812, "status": "pending", "total_cents": 129900},
--  "after":  {"id": 8812, "status": "paid",    "total_cents": 129900},
--  "source": {"table": "orders", "lsn": 23488112, "ts_ms": 1767225600000}}

-- the consumer turns a row image into the business fact it cares about, and
-- keeps the log position so a restart resumes rather than replays
with change as (
  select payload ->> 'op'                       as op,
         (payload -> 'after'  ->> 'id')::bigint  as order_id,
         payload -> 'after'  ->> 'status'        as status,
         (payload -> 'after'  ->> 'total_cents')::bigint as total_cents,
         (payload -> 'source' ->> 'lsn')::bigint as lsn
  from cdc_events
  where topic = 'dbserver1.public.orders'
),
facts as (
  select order_id, status, total_cents, lsn,
         case op when 'c' then 'created' when 'u' then 'updated'
                  when 'd' then 'deleted' end as change_type
  from change
  where op in ('c', 'u', 'd')
)
select * from facts order by lsn;

-- what CDC gives you that polling cannot: deletes, and every intermediate state
-- what it costs: a connector to run, a row image that leaks the schema (a column
-- rename breaks consumers), and a bulk migration that floods the stream
-- the mistake: treating the row image as a business fact''',
      'lang': 'sql',
     },
    ],
    'worked': [
     {
      'title': 'The order that existed with no event',
      'problem': 'A customer is charged, the warehouse never picks the order, and the order page says placed. It happened to eleven orders in one afternoon, all placed in the same two minute window, and nothing in the logs is an error.',
      'steps': [
       {
        'text': "Start from the customer's order and find the event that should have followed it.",
        'code': '''SELECT order_id, created_at FROM orders WHERE created_at BETWEEN
  '2026-12-14T14:02:00Z' AND '2026-12-14T14:04:00Z';
-- 11 rows

SELECT count(*) FROM events WHERE type = 'order-placed'
  AND created_at BETWEEN '2026-12-14T14:02:00Z' AND '2026-12-14T14:04:00Z';
-- 0 rows   <- the orders exist, the events do not''',
        'lang': 'sql',
       },
       {
        'text': 'Read the handler, and find the two writes that were never in one transaction.',
        'code': '''db.commit(order)                 # the row lands
producer.send("order-placed", …) # then the process is killed, or the broker is slow
# a restart, a deploy or an OOM between those two lines loses the event for good''',
        'lang': 'python',
       },
       {
        'text': 'Check whether the gap is visible from outside, because a lost event should have been a monitor.',
        'code': '''# orders created vs order-placed published, per minute
# 14:02  orders 6  events 6
# 14:03  orders 5  events 0    <- the deploy window, and no alarm on the difference''',
        'lang': 'bash',
       },
       {
        'text': 'Move the publish into the transaction as an outbox row, and make the relay the only publisher.',
        'code': '''BEGIN;
INSERT INTO orders (id, customer_id, total, status) VALUES ('o-1201','c-8891',4999,'placed');
INSERT INTO outbox (id, topic, payload) VALUES (gen_random_uuid(), 'order-placed', $1);
COMMIT;
-- the crash window is gone: the database commits both or neither''',
        'lang': 'sql',
       },
       {
        'text': 'Repair the eleven orders from the source of truth, and add the alarm that would have caught it.',
        'code': '''-- replay from the business table, once, keyed so a second run is a no-op
INSERT INTO outbox (id, topic, payload)
SELECT gen_random_uuid(), 'order-placed', to_jsonb(o)
FROM orders o LEFT JOIN events e ON e.order_id = o.id AND e.type = 'order-placed'
WHERE e.id IS NULL AND o.created_at > now() - interval '30 days';

-- alarm: orders created without a matching event, sustained for 5 minutes''',
        'lang': 'sql',
       },
      ],
      'final': 'A publish that was not part of the commit lost eleven events, repaired by replaying from the business table and prevented by moving the publish into an outbox row in the same transaction.',
     },
     {
      'title': 'The customer charged twice for one order',
      'problem': 'One order, two charges, twenty minutes apart. The billing consumer logged the same message id twice, and the second charge came right after a deploy that rolled two consumer pods.',
      'steps': [
       {
        'text': "Read the consumer's log around the deploy, not the payment provider's dashboard.",
        'code': '''# billing consumer, one message id, two attempts
09:41:04 INFO  processing msg-8f21 order=o-1201
09:41:04 INFO  charged o-1201 amount=4999
09:52:11 INFO  processing msg-8f21 order=o-1201   <- rebalance, offset rolled back
09:52:12 INFO  charged o-1201 amount=4999''',
        'lang': 'bash',
       },
       {
        'text': 'Confirm the mechanism: the consumer committed its offset after processing, and the pod died before the commit.',
        'code': '''# enable.auto.commit=false, commit after handle()
for msg in consumer:
    handle(msg)          # charges the card
    consumer.commit()    # <- killed here during the rollout
# the next owner of the partition starts at the last committed offset, which is one behind''',
        'lang': 'python',
       },
       {
        'text': 'Look for the guard that should have been there, and see that the check-then-act version has a window.',
        'code': '''if not already_charged(order_id):   # two consumers both read false
    charge(order_id)                  # both charge
# a check outside the transaction is not a deduplication, it is a race''',
        'lang': 'python',
       },
       {
        'text': 'Make the effect and the record of the message commit together, and pass the same key outward.',
        'code': '''BEGIN;
INSERT INTO processed_messages (consumer, message_id, correlation_id)
VALUES ('billing','msg-8f21','corr-77a1') ON CONFLICT DO NOTHING RETURNING message_id;
-- no row: duplicate, ack and move on
INSERT INTO charges (id, order_id, amount, idempotency_key)
VALUES ('ch-4471','o-1201',4999,'msg-8f21');
COMMIT;
POST /payments/charge   Idempotency-Key: msg-8f21''',
        'lang': 'sql',
       },
       {
        'text': 'Verify by forcing a rebalance mid-processing and counting charges.',
        'code': '''# kill the consumer after handle() and before commit(), ten times
SELECT order_id, count(*) FROM charges WHERE order_id='o-1201' GROUP BY 1;
-- before: 2 after one rebalance
-- after:  1 after ten forced rebalances''',
        'lang': 'sql',
       },
      ],
      'final': 'A rebalance redelivered a message the consumer had already acted on, fixed by committing the effect and the message id in one transaction and carrying the same key to the payment provider.',
     },
     {
      'title': "The search index that showed yesterday's price",
      'problem': 'Product prices in search are wrong for a few minutes at a time, always for the products that were edited most recently. The index is built from product-updated events, and the consumer is not obviously broken.',
      'steps': [
       {
        'text': 'Read the events for one affected product, in the order the consumer saw them.',
        'code': '''SELECT partition, offset, type, payload->>'price', created_at
FROM events WHERE stream_id = 'product-p-8812' ORDER BY created_at;
-- 3  918    product-updated  price 499   10:41:02
-- 7  1204   product-updated  price 549   10:41:03   <- different partition
-- 3  919    product-updated  price 499   10:41:05   <- older value, applied last''',
        'lang': 'sql',
       },
       {
        'text': 'Find the key, because ordering is decided by it and not by the topic.',
        'code': '''producer.send("product-events", key=str(uuid.uuid4()), value=payload)
# a random key spreads one product's updates across partitions, so no order survives''',
        'lang': 'python',
       },
       {
        'text': 'Confirm the consumer applies last-write-wins with no version check.',
        'code': '''def handle(e):
    index.upsert(id=e["product_id"], doc=e["payload"])   # whatever arrives last wins
# with no version or timestamp check, arrival order becomes the truth''',
        'lang': 'python',
       },
       {
        'text': "Key by the entity so one product's events land in one partition, and add a version guard for the messages already out of order.",
        'code': '''producer.send("product-events", key=payload["product_id"].encode(), value=payload)

# and the consumer refuses to go backwards, for events already in flight
def handle(e):
    current = index.get(e["product_id"]) or {"version": 0}
    if e["version"] <= current["version"]:
        return                      # stale, drop it, it is already superseded
    index.upsert(e["product_id"], e["payload"])''',
        'lang': 'python',
       },
       {
        'text': 'Verify with a burst of edits on one product and read the index back.',
        'code': '''# 20 rapid price edits, then read the index for that product
# before: index price matched the last edit in 14 of 20 runs
# after:  matched in 20 of 20, and no partition shows a lag gap''',
        'lang': 'bash',
       },
      ],
      'final': "Random keys spread one product's updates across partitions so arrival order was not edit order, fixed by keying on the product and adding a version guard for the messages already in flight.",
     },
     {
      'title': 'The one message that stopped a partition',
      'problem': 'Fulfilment stops for about a third of all orders. The consumer is running, the lag is growing, and the logs show the same exception every ten seconds for the same order.',
      'steps': [
       {
        'text': 'Read the error and the offset, because a poison message blocks everything behind it in its partition.',
        'code': '''ERROR handle msg-4c19 order=o-1188
java.lang.NullPointerException: address.lines is null
# same message id, same offset, retried forever
# lag on partition 4: 41,208 and climbing''',
        'lang': 'bash',
       },
       {
        'text': 'See how the retry policy turns one bad message into a stalled partition.',
        'code': '''# infinite retry with a seek back to the failed offset
catch (Exception e) { consumer.seek(tp, msg.offset()); sleep(10_000); }
# one message, one partition, and every order behind it waits forever''',
        'lang': 'java',
       },
       {
        'text': 'Bound the attempts and park the message, so the partition keeps moving.',
        'code': '''if (attempts(msg) >= 5) {
  producer.send("order-events.DLQ", msg.key(), msg.value(),
      headers("error", e.toString(), "attempts", "5", "consumer", "fulfilment"));
  consumer.commitSync();          // skip it, deliberately, and record that you did
  return;
}''',
        'lang': 'java',
       },
       {
        'text': 'Fix the data and the code separately, because a DLQ is a holding area and not a fix.',
        'code': '''-- what the message actually contained
SELECT payload FROM dlq WHERE message_id = 'msg-4c19';
-- {"order_id":"o-1188","address":{"lines":null}}   <- upstream wrote null, not []

-- and the guard that makes the consumer survive it
String[] lines = address.getLines() == null ? new String[0] : address.getLines();''',
        'lang': 'sql',
       },
       {
        'text': 'Replay the parked messages after the fix, and alarm on DLQ depth so the next one is noticed in minutes.',
        'code': '''# replay with the same consumer, one at a time, watching for the same error
kafka-consumer-groups --bootstrap-server broker:9092 --describe --group fulfilment
# order-events  4  lag 0        <- the partition is moving again
# alarm: dlq depth > 0 for 5 minutes, and lag > 5,000 for 10 minutes''',
        'lang': 'bash',
       },
      ],
      'final': 'An infinite retry on one malformed message held a whole partition, fixed with a bounded attempt count and a dead letter topic, then repaired by fixing the null and replaying the parked messages.',
     },
    ],
    'mistakes': [
     {
      'title': 'Publishing inside the business handler',
      'wrong': "db.commit(order); producer.send('order-placed', order)",
      'right': 'Write an outbox row in the same transaction and let a relay publish it, so the database decides once whether the event exists.',
      'why': 'Two systems cannot commit together, so a crash between the two lines loses the event and a rollback after the publish invents one. You catch it by comparing rows written against events published, per minute, and alarming on a gap that does not close.',
     },
     {
      'title': 'Calling a command an event',
      'wrong': "{'type': 'send-welcome-email', 'user_id': 'u-991'}",
      'right': "{'type': 'user-registered', 'user_id': 'u-991', 'email': '...', 'registered_at': '...'}, with the email service deciding that a welcome email is the right reaction.",
      'why': "A command-shaped message makes the producer responsible for a consumer's behaviour, so every new reaction means changing the producer, and a consumer failure becomes the producer's incident. You catch it by reading the message names in a review: anything imperative is a command wearing an event's clothes.",
     },
     {
      'title': 'Trusting the broker for exactly-once',
      'wrong': 'The consumer charges the card, then commits the offset, and the team assumes a message is processed once because the broker says so.',
      'right': 'Assume at-least-once everywhere and make each consumer idempotent, with the message id stored in the same transaction as the effect.',
      'why': 'A rebalance, a restart or a network partition redelivers messages that were already handled, and a check-then-act guard has a window where two consumers both proceed. You catch it by killing a consumer between the effect and the commit in staging and counting the effects.',
     },
     {
      'title': 'Keying events by their own id',
      'wrong': "producer.send('product-events', key=str(uuid.uuid4()), value=payload)",
      'right': 'Key by the entity the events are about, so every change to one product lands in one partition and arrives in edit order.',
      'why': "Order is per partition, so a random key lets a later edit be applied before an earlier one and the read model ends up with a value that was never current. You catch it by reading one entity's events in the order the consumer applied them and looking for a version going backwards.",
     },
     {
      'title': 'Retrying a poison message forever',
      'wrong': 'catch (Exception e) { consumer.seek(tp, msg.offset()); sleep(10_000); }',
      'right': 'Bound the attempts, park the message in a dead letter topic with its error, commit past it, and alarm on the depth of that topic.',
      'why': 'One malformed message stops its partition, so every healthy order behind it waits, and the failure looks like a throughput problem rather than a data problem. You catch it by watching per-partition lag: one partition climbing while the others are flat is a blocked message, not load.',
     },
    ],
    'interview': [
     {
      'q': 'What is the difference between an event and a command?',
      'a': 'An event states a fact that already happened and is owned by the producer, so consumers may react however they like, including ignoring it. A command asks a specific handler to do something, and the sender owns the outcome, including refusal and retry. The practical consequence is coupling: an event lets you add consumers without touching the producer, while a command means every new behaviour changes the sender.',
     },
     {
      'q': 'Why can you not just write to the database and publish in the same handler?',
      'a': 'Because they are two systems with no shared transaction. Commit then publish loses the event if the process dies in between; publish then commit can emit an event for a change that rolls back. The outbox pattern makes the publish a row in the same transaction, and a relay publishes from the outbox, so the database decides once whether both exist. The relay can crash and restart safely because the row is either there or it is not.',
     },
     {
      'q': 'What does at-least-once actually mean for a consumer?',
      'a': 'The message is never lost and may be delivered more than once, especially during rebalances and restarts. So the consumer must be idempotent: processing the same message twice leaves the same state. The reliable way is to record the message id in the same transaction as the effect, so the second delivery finds the record and does nothing. Checking whether the work was done before doing it is not enough, because two consumers can both check and both proceed.',
     },
     {
      'q': 'How do you get ordering in Kafka, and what breaks it?',
      'a': 'Order is guaranteed within a partition only, so you key events by the entity that needs ordering, which pins them to one partition. It breaks when the key is not the entity, when the partition count changes and the key to partition mapping shifts, and during a rebalance when messages are redelivered from an older offset. That last one is why ordering and idempotency are always discussed together.',
     },
     {
      'q': 'When would you choose orchestration over choreography?',
      'a': 'When the flow has several steps, needs compensation, or someone will ask where a specific order is. An orchestrator holds the state of the workflow in one place, which makes it debuggable, resumable and visible. Choreography is cheaper to extend and has no central point of failure, but the workflow exists only as an emergent pattern, so nobody can answer that question without reading five services. Many systems use choreography between domains and orchestration inside a business process.',
     },
     {
      'q': 'How do you evolve an event schema without breaking consumers?',
      'a': 'Treat the event as a public interface. Add optional fields with defaults, never remove a field or change its type, and rename by writing both names for one release. Enforce it with a schema registry in a backward compatible mode so an incompatible publish fails in CI rather than in a consumer at night. Consumers must also ignore fields they do not know, which is the other half of the contract and the half teams forget.',
     },
     {
      'q': 'What is the difference between event sourcing and CQRS?',
      'a': 'Event sourcing makes the sequence of events the source of truth, with current state derived by replay. CQRS separates the write model from the read model so each can be shaped for its job. They are independent: you can have CQRS with a normal table and an event-fed projection, which is common, and event sourcing without CQRS, which is rare. Event sourcing is worth its cost when history is the business, such as a ledger, and expensive when you only wanted a read model.',
     },
     {
      'q': 'How do you debug a flow that spans five services and a broker?',
      'a': 'With a correlation id created at the first event and carried in every subsequent message, plus a queryable record of what each consumer did with each message: id, status, attempts, last error. Then a question about a specific order is a join across the event log, the consumer records and the effects, instead of an afternoon of log grepping. The second half is a monitor on the gap between events published and events consumed, because a flow that stops silently is the expensive failure.',
     },
     {
      'q': 'What happens when a consumer cannot process a message?',
      'a': 'It must not block the partition forever. Retry a bounded number of times with backoff, then park the message in a dead letter topic with the error and the attempt count, commit past it, and alarm on the depth of that topic. The DLQ is a holding area, not a fix: you then correct the data or the code and replay. Without a bound, one malformed message stops every healthy event behind it and the symptom looks like a throughput problem.',
     },
     {
      'q': 'How do you decide whether a flow should be synchronous or event-driven?',
      'a': 'By asking whether the caller needs the answer to continue. If the user is waiting for the result, a call with a deadline is simpler and gives you an error you can show. If the work can happen later, or has several independent consumers, or must survive a consumer being down, an event is better. The failure mode of getting it wrong is a checkout that fails because email is down, or a user staring at a spinner while a report is generated asynchronously.',
     },
     {
      'q': 'How do you stop one poison message from stalling a partition?',
      'a': 'Bound the attempts with a growing delay, then move it to a dead letter queue with its payload, headers and the error, and commit the offset atomically with that move. The DLQ needs its own consumer and an alert on its depth, plus a replay path back to the original topic after the fix. Retrying forever is the failure mode.',
     },
     {
      'q': 'A user saves a change and does not see it. How do you fix that without abandoning events?',
      'a': "Render the user's own write from the response so the screen does not depend on the projection, read that user's data from the source of truth for a short window after a write, and show a pending state that resolves when neither works. A global read-from-primary throws away the reason the events exist.",
     },
     {
      'q': 'What does CDC give you that timestamp polling cannot, and what does it cost?',
      'a': 'It sees every committed change from the write-ahead log, including deletes and intermediate states, without modifying the producer. It costs a connector with its own lag, a row image that leaks the schema so a column rename breaks consumers, and a flood of events during a bulk migration.',
     },
    ],
    'practice': [
     {
      'task': 'Take one handler in a service you can read and write down every side effect it has after the database commit. Then move the non-database ones into an outbox table in the same transaction, and run a relay that publishes them.',
      'good': 'You can kill the process at any point during the handler and the event still arrives exactly once, because the row and the business change commit together. You can also show the outbox being pruned and the relay being restarted mid-batch without a duplicate.',
     },
     {
      'task': 'Break a consumer on purpose: kill it between the effect and the offset commit, three times, and count the effects.',
      'good': 'After adding a deduplication record in the same transaction as the effect, the count stays at one. You can explain why a check before the effect would not have held, and you have the test in the suite rather than in your memory.',
     },
     {
      'task': 'Write down the correlation id path for one business flow end to end, from the first event to the last effect, and then answer a real question with it: why did this customer get two emails?',
      'good': 'The answer is one query across the event log and the consumer records, not a log search. You also have an alarm on the gap between published and consumed events, and you know what a growing gap looks like before it becomes a support ticket.',
     },
    ],
    'next': [
     [
      'Kafka documentation: design and delivery semantics',
      'https://kafka.apache.org/documentation/#design',
     ],
     [
      'Enterprise Integration Patterns: messaging channels and routing',
      'https://www.enterpriseintegrationpatterns.com/patterns/messaging/',
     ],
     [
      'Transactional outbox, explained with the dual write problem',
      'https://microservices.io/patterns/data/transactional-outbox.html',
     ],
     [
      'CloudEvents: a common envelope for events',
      'https://cloudevents.io/',
     ],
    ],
}
