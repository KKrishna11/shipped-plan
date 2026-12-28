"""Deep page: Event Streaming."""
from diagrams import chain, steps

PAGE = {
  'title': 'Event Streaming',
  'standfirst': 'Event streaming is the practice of capturing events as durable streams, keeping them long enough to process or replay, and routing them to more than one consumer. Kafka makes the ideas concrete, but the hard parts are the same across products: partition order, consumer progress, time, schema change, replay, and proving that an external effect happened once.',
  'what': {
   'plain': 'An event is a record of something that happened, such as an order being accepted or a sensor reporting a temperature. Event streaming stores events in an ordered, durable log and lets independent consumers read at their own pace. A consumer can fall behind, restart, or be added later and still read from its saved position if retention has not removed the needed data. This differs from a one-time queue handoff where a message disappears as soon as one consumer acknowledges it. It also differs from a database table that exposes only its current rows unless history was deliberately retained. Kafka is a common event-streaming platform, while stream processors such as Apache Flink and Kafka Streams add stateful computation over the events. A durable log is useful for integration, analytics, monitoring, and rebuilding derived views, but it does not magically make downstream side effects exactly once.',
   'picture': 'A store records order-accepted events to a topic. A fraud service reads quickly, a fulfillment service reads with a short delay, and a warehouse job reads the same history for hourly metrics. If the warehouse job is redeployed, it resumes from its own checkpoint instead of asking the store to recreate events. A bad consumer can replay a bounded interval after a fix. Meanwhile, the fulfillment service still needs an idempotency key so a repeated order event does not reserve stock twice.',
   'aside': 'The stream is a history with a recovery window. Partitioning controls the order and parallelism you can actually use. The consumers, not the producer, own their progress and their recovery behavior.',
  },
  'why': {
   'problem': 'A service that calls every downstream system synchronously inherits their latency and their availability. If a dashboard, receipt email, search index, and fulfillment system all have to answer before a checkout can finish, one unrelated outage can stop the user. A stream lets the producer commit its own result and publish a fact for other services to consume independently. It also preserves a replayable record that can drive new consumers later. The trade is that failure is no longer visible as one call throwing an error. The producer may publish successfully while a consumer is unavailable, a consumer may process an event but crash before saving its offset, and a replay may repeat a charge or notification unless the effect is idempotent.',
   'before': "Teams first encounter event streams as a way to decouple systems that produce data at different rates. A batch export can be too slow for live detection, while a point-to-point API call forces the producer to know about every destination. A shared durable log provides a common history and independent consumer positions. Distributed logs, brokers, and stream processors have different control planes and guarantees, so the architectural idea should be kept separate from any vendor's product model. Build a small proof around the real event rate, ordering key, retention window, and recovery process before selecting a platform or promising a latency target.",
   'aside': 'A message bus is not a substitute for a business transaction. It lets another system learn about the result, it does not make the result and every reaction one atomic operation.',
  },
  'concepts': [
   {
    'name': 'An event log is durable history',
    'body': "A topic is divided into partitions, and each partition is an append-only sequence of records. A consumer reads by position, often called an offset, rather than asking the producer for each record. That means two consumers can read the same history independently, one can be minutes behind, and a new consumer can start from the earliest retained record. The word durable is not a promise that events remain forever. Retention policy can remove old segments after a time or size threshold, and compaction keeps the latest record for a key while removing older values for that key. Pick based on the job: audit history, event replay, and a changelog have different needs. A compacted topic is not a full immutable audit log. A retention period is also a recovery boundary. If the consumer is down longer than the available history, it cannot reconstruct its state from that topic alone. Keep the source of truth, event retention, and backup policy distinct. Kafka's introduction and design docs describe the topic log as a persisted event stream, but every deployment still needs explicit storage, replication, and recovery choices.\n\nWhen deciding whether a log is the right source for a workload, start with its lifecycle question. A command queue that deletes acknowledged messages, a retained topic that supports several readers, and a compacted changelog are different contracts even if all three are called a stream. Decide how long a consumer may be unavailable, whether an operator can reproduce a past projection, whether the payload contains data that must expire, and whether an independent consumer may access the history. Replication protects against certain broker failures but does not replace backups, deletion policy, disaster recovery, or a business archive. Retention planning should include peak event size, indexing or replication overhead, traffic spikes, and the duration of a reprocessing window, not only average daily volume. A consumer offset is progress metadata, not a record of which business effect was committed. Keep the offset, dedupe state, and derived output observable together so support can tell whether the stream is behind, the consumer is stuck, or the output is wrong.",
    'code': 'kafka-topics --bootstrap-server broker:9092 --describe --topic orders\n# Inspect partition count, leaders, and replicas before changing consumers\nkafka-consumer-groups --bootstrap-server broker:9092 --describe --group fulfillment\n# Check committed offsets and lag separately from topic retention',
    'lang': 'bash',
   },
   {
    'name': 'Partitions, keys, and ordering',
    'body': "A topic's partitions provide parallelism. Within one partition, records have an order, but a topic with several partitions has no single total order across all records. If the producer keys events by order ID, events for one order can be routed consistently to the same partition and remain ordered there. If it keys by event UUID, one order's events can be spread across partitions and arrive in a different order at a consumer. A key that is too concentrated can create a hot partition that no number of extra consumers will fix. A key that changes between two related events may break ordering. Partition count is also a design choice with operational consequences: it affects throughput, consumer group assignments, storage layout, and future parallelism. Adding partitions can change the partition chosen by a hash-based partitioner for some keys, so don't assume the old and new key mapping will remain stable. Test with realistic key distribution, not only a handful of local records. If the business needs a global order, a partitioned stream is not a magic shortcut. Define the specific entity whose order matters and serialize only that entity's events.\n\nA partition key should reflect the ordering boundary in the domain. For an order lifecycle, order_id is a reasonable candidate; for an account balance, account_id may be the required serialization boundary. A key that changes after a merge or migration can split the history, so document whether the identity is stable for the full event lifetime. Test with a skewed sample: one large customer or device may dominate traffic and turn a seemingly balanced key into a hotspot. Partition count is not a substitute for key design, and increasing it can cause assignment and hashing changes that affect how future records land. If a consumer needs to preserve a state transition sequence, include a sequence number or version in the event and reject stale updates instead of assuming arrival order across unrelated partitions. When global ordering appears necessary, ask whether the requirement can be narrowed to one entity or one bounded workflow. A global bottleneck is often the price of a real business constraint, not a broker setting waiting to be tuned.",
    'code': '# Choose a stable business key for the order\'s event sequence\nproducer.produce("orders", key=order_id, value=event_bytes)\n\n# One consumer group shares partitions, it does not create more partitions\nkafka-consumer-groups --bootstrap-server broker:9092 --describe --group billing\n# Compare consumers assigned, partition count, and lag before adding workers',
    'lang': 'bash',
   },
   {
    'name': 'Producer acknowledgments, retries, and duplicates',
    'body': 'The producer controls how it sends records and what acknowledgement it waits for. Batching and compression can improve throughput, while acknowledgement and retry settings influence what the producer learns after a failure. A timeout is ambiguous: the broker may have written the record and lost the response. Retrying can then create a duplicate. Kafka producer idempotence can prevent duplicate writes caused by retries within its supported producer semantics, but it does not make an external payment provider, database, or email service exactly once. A transactional producer can atomically write records across Kafka partitions and coordinate offsets for Kafka-to-Kafka processing, but the boundary stops at the external system. Document which delivery guarantee is required for each operation and how the consumer handles duplicates. Use a stable event ID, preserve it through retries, and make downstream writes idempotent where possible. Do not acknowledge a user-facing business action solely because the producer call returned if the business database and event publication can diverge. An outbox or equivalent atomic handoff may be needed to make that boundary reliable.\n\nA useful design review traces each failure point. The producer can fail before sending, the broker can store a record while its response is lost, a producer can restart with uncertain in-flight work, and the consumer can receive the same logical event more than once. Each point needs a distinct response. Stable event IDs help with duplicate detection, but a new event representing a legitimate correction must have a new identity and a link to the event it revises. If an API caller retries the whole business request, the application should use an idempotency key tied to that request, not generate a fresh event ID for each transport attempt. Producer logs should record the logical operation and outcome without placing credentials or whole sensitive payloads in logs. Test network timeout after acceptance and broker outage before acceptance as separate cases; a generic retry loop can hide either a data loss window or a duplicate effect.',
    'code': 'import hashlib\n\n\ndef event_id(topic, key, payload):\n    """Derived from the fact itself, so a retry of the same fact gets the same id."""\n    body = f"{topic}|{key}|{payload[\'type\']}|{payload[\'cents\']}"\n    return hashlib.sha256(body.encode()).hexdigest()[:16]\n\n\nclass Producer:\n    def __init__(self):\n        self.sent = []                 # what the broker actually stored\n        self.acks = []                 # what the client heard back\n        self.lose_next_ack = True      # the broker wrote it, the response was lost\n\n    def send(self, topic, key, payload):\n        self.sent.append((topic, key, payload))\n\n    def flush(self, timeout_seconds):\n        if self.lose_next_ack:\n            self.lose_next_ack = False\n            raise TimeoutError(f"no ack within {timeout_seconds}s")   # outcome is unknown\n        self.acks.append(len(self.sent))\n\n\ndef publish(producer, topic, key, payload):\n    """Retry with the same id, and let the consumer deduplicate on it."""\n    payload = {**payload, "event_id": event_id(topic, key, payload)}\n    for attempt in (1, 2, 3):\n        try:\n            producer.send(topic, key, payload)\n            producer.flush(timeout_seconds=5)\n            return {"status": "acked", "attempt": attempt, "event_id": payload["event_id"]}\n        except TimeoutError as error:\n            last = str(error)\n    return {"status": "unknown", "error": last, "event_id": payload["event_id"]}\n\n\nproducer = Producer()\noutcome = publish(producer, "orders", "o_4471", {"type": "order.accepted", "cents": 4990})\nprint(outcome)\nprint("broker stored", len(producer.sent), "copies with the same id:",\n      len({p["event_id"] for _, _, p in producer.sent}) == 1)\n\n# the consumer\'s side: one effect per event id, even when the id arrives twice\nseen = set()\neffects = []\nfor _, _, payload in producer.sent:\n    if payload["event_id"] not in seen:\n        seen.add(payload["event_id"])\n        effects.append(payload["event_id"])\nprint("effects applied:", len(effects), "| duplicates suppressed:", len(producer.sent) - len(effects))',
    'lang': 'python',
   },
   {
    'name': 'Consumer groups, offsets, and lag',
    'body': "A consumer group is a set of cooperating consumers that divide a topic's partitions. One partition is assigned to one group member at a time, so adding consumers beyond the available partition work can leave them idle. The group tracks committed offsets, which are positions from which it can resume. If a consumer commits before its business effect is durable, a crash can lose work. If it writes the effect and crashes before committing, the message can be delivered again. Many applications therefore choose at-least-once consumption and make the effect idempotent. Lag is the distance between the latest available record and a group's progress, but a lag count alone does not show the event age or whether a consumer is stuck on one hot partition. Watch lag by partition, age of oldest unprocessed event, rebalance frequency, processing errors, and downstream latency. A group rebalance can move partitions after membership changes, so processing that takes longer than a poll or session configuration requires careful client tuning. Use a stable group ID for a durable service; changing it may make the group read retained history again.\n\nOffset commit mode affects the recovery window. Automatic commits simplify examples but may commit while asynchronous processing is still in flight. Manual commit after a durable effect is easier to reason about, but can still produce a duplicate if the effect succeeds and the commit response is lost. Make the effect idempotent rather than trying to eliminate every duplicate. When a consumer processes multiple records concurrently, preserve completion order for a partition or commit only the highest contiguous offset whose earlier effects are all complete. A failed poison record should not stall a partition forever without visibility. Route a bounded number of failures to a dead-letter stream with original topic, partition, offset, schema version, and failure reason, then define who can re-drive it. A growing lag is not always a capacity problem: a downstream rate limit, lock contention, expensive parsing, or rebalance loop can be the real cause. Measure processing time per event and downstream wait time before adding consumer instances.",
    'code': '# Operational questions for each group\nkafka-consumer-groups --bootstrap-server broker:9092 --describe --group fulfillment\n# Is lag rising on every partition or only one?\n# Is the oldest event age outside the recovery target?\n# Does the deployed group id match the expected application identity?',
    'lang': 'bash',
   },
   {
    'name': 'Event time, processing time, and windows',
    'body': "An event's timestamp describes when the source says something happened. Processing time is when a processor handles it. In a busy system, a shipment scan may arrive late because a device was offline or a network buffered it. A window based on processing time groups what arrived during a wall-clock interval, while an event-time window groups records by their event timestamps. This difference changes results for daily revenue, sensor alerts, and session metrics. A watermark is a processor's estimate that events earlier than some time are unlikely to arrive, not proof that no late event exists. The application must decide whether to drop late records, update a prior result, send them to a correction path, or wait longer. Window size, allowed lateness, and state retention are linked: waiting longer can improve completeness but increases state and result latency. Use timezone-aware timestamps and define whether the business day is a local calendar day or a UTC interval. Test late, duplicate, out-of-order, and daylight-boundary records rather than measuring only on-time traffic.\n\nWindow semantics are part of the user-visible metric. A tumbling window assigns each event to one fixed bucket, a sliding window can include an event in several overlapping buckets, and a session window groups activity separated by an inactivity gap. These choices answer different questions, so name the metric in business language before choosing the operator. A payment timestamp, a device's local clock, and the broker's ingest time can all be plausible but not interchangeable. Validate clock drift, timezone, and timestamp provenance at ingestion; route implausible timestamps to a quality stream. A watermark balances waiting for late records against output freshness, and a downstream dashboard should state when a value is provisional. For a correction policy, preserve which prior aggregate changed and why, so a consumer can update a cached result or an auditor can reconstruct it. Avoid sleeping for a fixed duration as a substitute for explicit event-time logic; sleep-based tests do not represent out-of-order production traffic.",
    'code': 'from datetime import datetime, timedelta\n\n\ndef ts(value):\n    return datetime.fromisoformat(value)\n\n\nORIGIN = ts("2026-12-27T10:00:00")\nWINDOW = timedelta(minutes=1)\nALLOWED_LATENESS = timedelta(seconds=30)\n\n# a shipment scan from a device that was offline for eighty seconds\nRECORDS = [\n    {"device": "d1", "event_time": "2026-12-27T10:00:05", "received_at": "2026-12-27T10:00:06"},\n    {"device": "d1", "event_time": "2026-12-27T10:00:55", "received_at": "2026-12-27T10:00:56"},\n    {"device": "d1", "event_time": "2026-12-27T10:00:20", "received_at": "2026-12-27T10:01:40"},\n]\n\n\ndef aggregate(records, by):\n    counts = {}\n    for record in records:\n        start = ORIGIN + ((ts(record[by]) - ORIGIN) // WINDOW) * WINDOW\n        label = start.strftime("%H:%M")\n        counts[label] = counts.get(label, 0) + 1\n    return counts\n\n\nprint("grouped by processing time:", aggregate(RECORDS, "received_at"))\nprint("grouped by event time:     ", aggregate(RECORDS, "event_time"))\n\n# the watermark says which windows are closed, so a record below it is a correction\nlatest_event_time = max(ts(r["event_time"]) for r in RECORDS)\nwatermark = latest_event_time - ALLOWED_LATENESS\nclosed_at = ORIGIN + WINDOW\nlate = [r for r in RECORDS\n        if ts(r["event_time"]) < watermark and ts(r["received_at"]) > closed_at]\nprint("watermark:", watermark.time(), "| windows closed before:", closed_at.time())\nprint("records arriving after their window closed:", [r["event_time"] for r in late])\nprint("corrections to publish for the 10:00 window:", len(late))',
    'lang': 'python',
   },
   {
    'name': 'Stateful stream processing and joins',
    'body': "A stream processor can filter, map, aggregate, join, and keep state across records. Stateful work remembers values by key or window, so the application needs a checkpoint or changelog strategy to recover that state after failure. A join between two event streams usually needs matching keys and a time bound; a record from one side may wait for a related record from the other. If the streams are partitioned differently, repartitioning may be required, which adds network and storage cost. A stream-table join can use a current reference table, but a current lookup may not reproduce what was true when an older event happened. Decide whether the business calculation needs current state or historical state. Flink and Kafka Streams both expose stream processing concepts, but their APIs, runtime, checkpoint model, and operational responsibilities differ. Pick based on state size, processing semantics, scale, and team experience. Avoid calling a computation exactly-once without stating what state and output systems participate in that guarantee.\n\nState has a lifecycle and a size. A keyed aggregate can grow for every distinct user, order, or device, while window state may be bounded by a retention interval. Define when state expires and what the business will lose if it expires too early. A join can also retain unmatched records while it waits for the other stream. Bound that wait and monitor the number of pending keys. Checkpointing makes recovery possible only when the checkpoint and source positions are consistent and the output behavior is coordinated with the processor's guarantee. A database sink may still see a retry after recovery, so sink writes should be idempotent. During a schema or code change, test both restored state from the previous version and a rebuild from retained events. For a complex topology, separate stateless transformations from stateful ones and label the stores, joins, and repartition points. That makes capacity estimates and incident debugging much easier than a single large pipeline graph.",
    'code': 'from datetime import datetime, timedelta\n\n\ndef ts(value):\n    return datetime.fromisoformat(value)\n\n\nORDERS = [\n    {"order_id": "o_1", "at": "2026-12-27T10:00:00"},\n    {"order_id": "o_2", "at": "2026-12-27T10:00:30"},\n]\nSHIPMENTS = [\n    {"order_id": "o_1", "at": "2026-12-27T10:12:00"},     # inside the 30 minute bound\n    {"order_id": "o_2", "at": "2026-12-27T11:05:00"},     # too late: no match\n    {"order_id": "o_3", "at": "2026-12-27T10:05:00"},     # no order to join to\n]\n\nBOUND = timedelta(minutes=30)\n\n\ndef bounded_join(orders, shipments, bound=BOUND):\n    """State kept per key, and a record is only matched inside its window."""\n    by_order = {o["order_id"]: o for o in orders}\n    matched, unmatched_shipment = [], []\n    for shipment in shipments:\n        order = by_order.get(shipment["order_id"])\n        if order is None:\n            unmatched_shipment.append(shipment["order_id"])\n            continue\n        gap = ts(shipment["at"]) - ts(order["at"])\n        if gap <= bound:\n            matched.append((shipment["order_id"], str(gap)))\n        else:\n            unmatched_shipment.append(f"{shipment[\'order_id\']} (late by {gap})")\n    matched_orders = {m[0] for m in matched}\n    return matched, [o for o in by_order if o not in matched_orders], unmatched_shipment\n\n\nmatched, waiting, unmatched = bounded_join(ORDERS, SHIPMENTS)\nprint("joined:", matched)\nprint("orders still waiting for a shipment:", waiting)\nprint("shipments that never matched:", unmatched)\nprint("state to checkpoint: one entry per order, dropped when the bound passes")',
    'lang': 'python',
   },
   {
    'name': 'Schemas and event contracts',
    'body': "An event schema is an interface shared by producers, consumers, data jobs, and sometimes external partners. Adding an optional field with a safe default can be compatible; removing a field, changing its type, or changing its meaning can break old consumers even when the record still parses. A schema registry can validate compatibility during a producer change, but it does not decide whether a field's business meaning is stable. Keep an event name and schema version visible, document units, timestamp semantics, nullability, and identifier meaning, and use consumer-driven compatibility tests for critical integrations. Consumers should ignore fields they do not understand and handle fields that are absent in historical records. A replay may send old schema versions through current code, so test mixed versions. Data contracts also include privacy and retention expectations: sensitive payloads should not be placed on a widely readable topic just because a consumer may find them useful. Version the event's meaning, not only its JSON shape.\n\nA schema registry can reject a shape change, but it cannot protect against a semantic change where a field remains a string and starts meaning something else. Document whether an amount is before or after tax, whether a timestamp is UTC, and whether a missing field means unknown, not applicable, or zero. Avoid reusing a field for a new meaning to save a migration. For a breaking change, publish a new event version or a parallel event type, update consumers in a deliberate order, and monitor old-version traffic before retiring the previous shape. Sample retained messages from each version as fixtures in CI. A schema test should include nulls, old versions, and boundary values, not just a happy-path JSON object. If the stream crosses an organizational boundary, document who owns compatibility, data retention, and deprecation notices. The payload should carry stable identifiers and sufficient context, but not become a copy of the entire source database row by default.",
    'code': '# Compatibility checklist before adding a field\n# 1. Is it optional for historical records?\n# 2. Is its unit and timezone explicit?\n# 3. Can old consumers ignore it?\n# 4. Does the payload avoid secrets and unnecessary personal data?\n# 5. Does replay of a prior version still produce a valid result?',
    'lang': 'text',
   },
   {
    'name': 'Retention, replay, and operations',
    'body': 'Replay is one of the strongest reasons to use a durable stream, but replay is an operation with a defined scope, not a harmless button. Before resetting an offset, state which consumer group, partitions, time range, and side effects are affected. A replay can repeat emails, reserve inventory again, or overwrite a materialized view unless the consumer has a dedupe rule or a rebuild path. A new group starts with its own progress; an existing group can be reset and may process old records again. Retention and compaction policy decide what remains available. A dead-letter topic can isolate records a consumer cannot process, but it needs an owner, alert, retention, and safe re-drive procedure. Monitor broker storage, replication health, producer error rate, consumer lag age, rebalances, record rejects, and recovery time. Alert on conditions that have an operator action, such as lag exceeding a delivery objective or under-replicated partitions persisting. A green broker dashboard does not prove that a downstream business result is complete.\n\nA replay plan should include a target count and a stop condition. Pause if the event count differs from the expected range, lag on live traffic grows beyond its limit, the destination rejects writes, or the dedupe store is unavailable. Run historical processing with a separate group or isolated output when possible, and compare results before replacing a live projection. Retain a snapshot of the original offsets so recovery can return the consumer to its prior position if validation fails. Operational dashboards should distinguish broker health from application health: a broker can accept writes while every consumer is delayed. Alert on oldest-event age when it maps to a real service objective, and route dead-letter backlog to an owner. Review event payload changes for sensitive data, deletion requirements, and access scope; durable replay can increase the harm of overcollection. Keep a simple runbook that says how to inspect a record, stop a consumer safely, reset offsets, replay a bounded slice, and verify the business result.',
    'code': '# Before replay, write a bounded plan\n# group: billing-v2\n# topic and partitions: orders, partitions 0-2\n# offsets: 41000-42000, verified against retention\n# side effects: idempotent database upsert, no customer email\n# rollback: stop consumer and restore saved offsets if counts diverge',
    'lang': 'text',
   },
   {
    'name': 'Dead letter handling: the poison message and the partition behind it',
    'body': 'A consumer group has one offset per partition, and the offset only advances when the group commits. A record the handler can never process, a payload that fails deserialisation, an order id that no longer exists, a currency the pricing table has never seen, therefore does not fail once. It fails on every attempt, the commit never happens, and every record behind it in that partition waits. One malformed record becomes an outage of a whole key range, which is why the pattern is part of the design rather than an afterthought. The shape that works has four parts. Classify the error first: a transient one, a timeout, a deadlock, a 503, is retried with backoff; a permanent one fails identically every time and must not be retried at all. Bound the retries, three to five with exponential backoff, and put the delay in a retry topic rather than a sleep inside the consumer, because a sleeping consumer holds the partition and, past the poll interval, is removed from the group and triggers a rebalance. Then publish the record to a dead letter topic with the original payload, the original topic, partition and offset, the error and the attempt count, commit the offset, and let the partition move on. Finally, and this is the part that decides whether the pattern is real, give the dead letter an owner: an alert on its depth and its growth rate, a way to inspect and repair a record, and a replay path that pushes repaired records back through the same handler, idempotent on the record key. A dead letter topic with no alert is a bin where data goes to be lost politely, and a dead letter topic with no replay is an admission that those orders will never be fulfilled. The mistake it prevents is the partition that stops at 03:00 on one bad record and two hundred thousand records behind it that nobody processes until the morning.',
    'code': 'import time\n\n\nclass Transient(Exception):\n    """A dependency that will come back: retry."""\n\n\nclass Permanent(Exception):\n    """The record will fail the same way forever: dead letter it."""\n\n\ndef handle(record):\n    if record.get("payload") is None:\n        raise Permanent("payload is missing")\n    if record.get("currency") not in {"INR", "USD", "EUR"}:\n        raise Permanent(f"unknown currency {record.get(\'currency\')!r}")\n    if record.get("dependency_down"):\n        raise Transient("pricing service returned 503")\n    return {"order_id": record["key"], "handled": True}\n\n\ndef consume(records, max_attempts=3):\n    """The offset only advances past a record once it is handled or dead lettered."""\n    dead, retry, done, committed = [], [], [], 0\n    for record in records:\n        for attempt in range(1, max_attempts + 1):\n            try:\n                done.append(handle(record))\n                committed = record["offset"] + 1\n                break\n            except Permanent as error:\n                dead.append({**record, "error": str(error), "attempts": attempt})\n                committed = record["offset"] + 1     # commit: the partition keeps moving\n                break\n            except Transient as error:\n                if attempt == max_attempts:\n                    retry.append({**record, "error": str(error), "attempts": attempt})\n                    committed = record["offset"] + 1\n                    break\n                time.sleep(0.001 * 2 ** attempt)     # in production: a retry topic with a delay\n    return {"done": len(done), "dead": dead, "retry": retry, "committed": committed}\n\n\nbatch = [\n    {"key": "o_1", "offset": 100, "payload": {"cents": 4990}, "currency": "INR"},\n    {"key": "o_2", "offset": 101, "payload": None, "currency": "INR"},\n    {"key": "o_3", "offset": 102, "payload": {"cents": 2100}, "currency": "XYZ"},\n    {"key": "o_4", "offset": 103, "payload": {"cents": 700}, "currency": "INR",\n     "dependency_down": True},\n    {"key": "o_5", "offset": 104, "payload": {"cents": 1200}, "currency": "INR"},\n]\n\nresult = consume(batch)\nprint("handled", result["done"], "| dead lettered", len(result["dead"]),\n      "| retry topic", len(result["retry"]), "| committed offset", result["committed"])\nfor letter in result["dead"]:\n    print("  dead:", letter["key"], letter["offset"], letter["error"])\n\n# the alert that makes it real: depth and growth, not a number someone reads weekly\nDLQ_DEPTH = [0, 0, 2, 2, 9, 41]\ngrowth = [b - a for a, b in zip(DLQ_DEPTH, DLQ_DEPTH[1:])]\nprint("dlq depth", DLQ_DEPTH, "growth per minute", growth)\nprint("page someone:", growth[-1] > 10 or sum(growth[-2:]) > 20)',
    'lang': 'python',
   },
   {
    'name': 'Backpressure: what happens when the producer outruns the consumer',
    'body': 'A stream has three places to put pressure and only one of them is safe. The broker can hold it, which is what retention is for, and the failure mode is quiet: the lag grows until the oldest unread record expires and the consumer skips a window it never processed. The consumer can hold it in memory, which works until the process dies and the whole batch is reprocessed or, worse, until the fetch buffer fills the heap and the process is killed by the kernel rather than by an exception. Or the pressure can go back to the producer, which is the only place it can be reasoned about: block, buffer with a bound, or shed. Choosing between those three is the design decision, and the default in most client libraries is the second one, an unbounded buffer that looks fine in staging. The mechanics that keep a consumer honest are small and specific. Cap the records per poll so one batch fits in the time the group allows between polls, because exceeding the poll interval is what turns a slow consumer into a rebalance loop where no member ever finishes a batch. Cap in-flight requests so the fetch does not read faster than the handler can drain. Then treat throughput as arithmetic: with a handler latency of 40 ms and 8 concurrent workers, the ceiling is 200 records a second, and no amount of broker configuration changes it. Parallelism is bounded by partitions, so when the ceiling is still too low the answer is more partitions, a cheaper handler, or shedding load deliberately, sampling analytics events while keeping every payment event. The mistake it prevents is the consumer that keeps up all month and then loses four hours of events during a sale because lag crossed retention while the heap was full.',
    'code': 'import math\n\n\n# Little\'s law: what a consumer can drain, before any tuning\ndef ceiling(workers, handler_ms):\n    return math.floor(workers * (1000 / handler_ms))\n\n\nfor workers, handler_ms in ((8, 40), (8, 200), (16, 200)):\n    print(f"{workers:2d} workers at {handler_ms:3d} ms -> {ceiling(workers, handler_ms):4d} records/s")\n\nproduce_per_second = 320\ncapacity = ceiling(8, 40)\nprint("capacity", capacity, "| produce", produce_per_second, "| sustainable:", capacity >= produce_per_second)\n\n# lag against retention: the only number that turns pressure into data loss\nretention_per_partition, lag, growth_per_minute = 500_000, 480_000, 4_000\nprint("minutes until the oldest unread record expires:",\n      round((retention_per_partition - lag) / growth_per_minute, 1))\n\n\nclass BoundedConsumer:\n    """Fetch only what the handler can hold, and ask the broker for nothing while full."""\n\n    def __init__(self, per_poll=200, queue_limit=400):\n        self.per_poll, self.queue_limit = per_poll, queue_limit\n        self.queue, self.paused = 0, False\n\n    def poll(self):\n        if self.paused:\n            return 0\n        fetched = min(self.per_poll, self.queue_limit - self.queue)\n        self.queue += fetched\n        self.paused = self.queue >= self.queue_limit\n        return fetched\n\n    def drain(self, handled):\n        self.queue = max(0, self.queue - handled)\n        if self.queue < self.queue_limit // 2:\n            self.paused = False\n\n\nconsumer = BoundedConsumer()\nfor minute in range(8):\n    fetched = consumer.poll()\n    consumer.drain(handled=100)               # the handler drains half of what the fetch asks for\n    print(f"min {minute}: fetched {fetched:3d} queue {consumer.queue:3d} paused {consumer.paused}")\n\nprint("pressure is now visible in the fetch rate, not hidden in an unbounded buffer")',
    'lang': 'python',
   },
  ],
  'worked': [
   {
    'title': 'A growing consumer lag',
    'problem': 'A fulfillment team sees the oldest order event growing from seconds to forty minutes. The cluster is healthy, producer volume looks normal, and adding another consumer does not reduce the delay.',
    'steps': [
     {
      'text': 'Compare lag and event age by partition. A single hot key can keep one partition behind while others are caught up.',
      'code': 'kafka-consumer-groups --bootstrap-server broker:9092 --describe --group fulfillment\n# Check partition-level lag, current owner, and whether one partition dominates',
      'lang': 'bash',
     },
     {
      'text': 'Inspect the event key distribution and processing time. If one merchant or order key dominates, scale alone will not rebalance it.',
      'code': '# Count records by partition and key prefix for a bounded sample\n# Compare processing time per record, downstream calls, retries, and lock waits',
      'lang': 'text',
     },
     {
      'text': 'Test the smallest safe response. Remove a slow downstream call from the critical consumer path, add capacity only where partitions can be assigned, and use a pool or rate limit for the target system.',
      'code': '# Keep the business effect idempotent before increasing concurrency\n# Verify that each order remains ordered within its partition',
      'lang': 'text',
     },
    ],
    'final': 'The cause was a hot partition from an uneven key, compounded by a slow inventory API. The team split the workload by a stable business key only after defining how related events preserve order, and added a lag-age alert. The fix was verified by comparing per-partition age and fulfillment counts, not by the consumer process count.',
   },
   {
    'title': 'A duplicate charge after an uncertain publish',
    'problem': 'A checkout client timed out while publishing an order event. It retried with a fresh event ID. Both records reached a billing consumer, which posted two charges for the same logical order.',
    'steps': [
     {
      'text': 'Trace the correlation and event IDs through producer logs, topic records, and the charge table. Confirm whether the first response was lost after broker acceptance.',
      'code': "SELECT event_id, order_id, created_at FROM event_audit\nWHERE order_id = 'o-701' ORDER BY created_at;\nSELECT idempotency_key, amount FROM charges WHERE order_id = 'o-701';",
      'lang': 'sql',
     },
     {
      'text': "Add a stable operation key derived from the order's billing action and enforce a unique constraint where the charge is recorded. A pre-check alone is not safe against two simultaneous consumers.",
      'code': "INSERT INTO charges(order_id, operation_key, amount)\nVALUES ('o-701', 'charge:o-701:v1', 2400)\nON CONFLICT (operation_key) DO NOTHING;",
      'lang': 'sql',
     },
     {
      'text': "Test a timeout after acceptance, a duplicate event, and concurrent processing. Reconcile already duplicated charges through the payment system's supported correction path.",
      'code': '# Expected: two deliveries, one durable charge, one recorded duplicate\n# Keep the original correlation id for support follow-up',
      'lang': 'text',
     },
    ],
    'final': 'The consumer now treats repeated delivery as a normal condition. The outbox or producer retry reuses a stable event identity, and the billing store makes the operation key unique. Exactly-once behavior is described narrowly as one durable internal charge record, while the payment provider still requires its own idempotency key and reconciliation.',
   },
   {
    'title': "A late sensor event changes yesterday's average",
    'problem': 'A dashboard computes hourly temperatures from edge devices. A device reconnects after being offline and sends records from two hours earlier. The current processing-time aggregate puts them into the wrong hour.',
    'steps': [
     {
      'text': 'Keep source event time and ingestion time as separate fields. Recompute a sample using each timestamp to see how the current windowing rule classifies late data.',
      'code': '# event_time = timestamp measured by the sensor\n# received_at = ingestion timestamp assigned by the pipeline\n# Compare hourly bucket(event_time) with hourly bucket(received_at)',
      'lang': 'text',
     },
     {
      'text': 'Choose an event-time window and explicitly set the lateness policy. Decide whether an older result is updated, sent as a correction, or excluded after a completeness deadline.',
      'code': '# Example policy: accept late data for a bounded correction window\n# Emit correction_count and last_finalized_window metrics',
      'lang': 'text',
     },
     {
      'text': 'Replay the outage interval and compare corrected totals with a trusted raw sample. Test duplicates and a clock-skewed device before releasing the new pipeline.',
      'code': '# Re-run one partition into a temporary output; compare counts and extrema\n# Publish only after validation passes',
      'lang': 'text',
     },
    ],
    'final': 'The team documented event time, device clock tolerance, and how late records update prior results. The first display is now marked provisional until the correction window closes, and a separate metric shows late-event volume.',
   },
   {
    'title': 'A schema change breaks an old consumer',
    'problem': 'A producer renames a field from customer_id to account_id and changes the format from an integer to a string. New consumers work, but a warehouse job deployed one week earlier starts rejecting records.',
    'steps': [
     {
      'text': 'Reproduce with both the old and new event shapes, and identify which consumer version is still within the retention window.',
      'code': "# Read a representative old record and new record\n# Validate both against the consumer's current schema",
      'lang': 'text',
     },
     {
      'text': 'Restore the old field during a compatibility period, add the new field as an optional alias, and test consumers before removing the old field in a later version.',
      'code': '{"customer_id": 701, "account_id": "701", "schema_version": 4}',
      'lang': 'json',
     },
     {
      'text': 'Add a compatibility check to the producer build and a replay test that feeds a retained sample through the warehouse parser.',
      'code': '# Fail CI if required historical events no longer parse\n# Keep a named owner for each subscribed consumer',
      'lang': 'text',
     },
    ],
    'final': 'The schema change is now additive and versioned, and the removal is scheduled only after the consumer inventory shows that old readers have moved. The team added a contract test that checks both field shape and meaning.',
   },
  ],
  'mistakes': [
   {
    'title': 'Assuming a topic has one global order',
    'wrong': 'Treat every record in all partitions as one sequenced list',
    'right': 'Define the entity whose order matters and key its events consistently',
    'why': 'Ordering is per partition. A multi-partition topic has no total order across records.',
    'catch': 'Test two related events with the same business key and verify they are consumed in order after a rebalance.',
   },
   {
    'title': 'Committing an offset before the effect is durable',
    'wrong': 'Commit the consumer position, then write the charge',
    'right': 'Commit the business effect and dedupe record together, then commit progress',
    'why': 'A crash after the offset commit can skip an effect that never reached the database.',
    'catch': 'Kill the consumer between the offset commit and database write, then compare topic progress with the effect table.',
   },
   {
    'title': 'Calling broker idempotence exactly-once end to end',
    'wrong': 'Assume a producer setting prevents duplicate external charges',
    'right': 'Use stable event identity and idempotency at each side-effect boundary',
    'why': "Kafka's producer or transaction guarantees do not make a payment provider part of the same transaction.",
    'catch': 'Simulate a timeout after provider acceptance and confirm the retry reuses the same external idempotency key.',
   },
   {
    'title': 'Replaying old events without a bounded plan',
    'wrong': 'Reset the group to the beginning during business hours',
    'right': 'Name the group, partition range, offset window, effect behavior, and stop condition first',
    'why': 'Replay can repeat external effects or overload a downstream system.',
    'catch': 'Run the plan in a test group with side-effect counting and confirm the expected replay range.',
   },
   {
    'title': 'Using ingestion time as event time',
    'wrong': 'Bucket a late event only by the time it reached the broker',
    'right': 'Use source event time when the business metric is about when it happened',
    'why': 'Delayed data falls into a later window and distorts time-based metrics.',
    'catch': 'Replay a sample with event time two hours before receipt and compare both window assignments.',
   },
  ],
  'interview': [
   {
    'q': 'What is an event stream?',
    'a': 'A durable, ordered sequence of event records that producers append and independent consumers read at their own positions. The stream can be processed in real time or replayed while the required retention is available.',
   },
   {
    'q': 'What ordering does Kafka guarantee?',
    'a': 'Ordering is maintained within a partition, not across every partition in a topic. A stable key is used when related records must share a partition.',
   },
   {
    'q': 'How do consumer groups scale?',
    'a': 'Members of a group divide partitions. Parallel work is bounded by the partitions a group can own, and one partition is assigned to one member at a time.',
   },
   {
    'q': 'Why can a consumer process a record twice?',
    'a': 'It can write an effect and fail before committing its offset. On restart the broker can deliver the record again, so downstream effects need idempotency.',
   },
   {
    'q': 'Does producer idempotence make a payment exactly once?',
    'a': 'No. It covers broker-side producer retry semantics within its scope. The payment provider is a separate system and needs its own idempotency or reconciliation strategy.',
   },
   {
    'q': 'What is the difference between event time and processing time?',
    'a': 'Event time is when the source says the event happened; processing time is when the processor handles it. Late data makes the distinction important for windows and aggregates.',
   },
   {
    'q': 'What does a watermark mean?',
    'a': "It is a processor's estimate that earlier event-time records are unlikely to arrive. It is not proof that late events cannot occur, so the application still needs a late-data policy.",
   },
   {
    'q': 'When is compaction different from retention?',
    'a': 'Time or size retention removes older log segments. Compaction retains the latest value for a key while older keyed records may be removed, so it is not a full audit history.',
   },
   {
    'q': 'How should a consumer schema change be rolled out?',
    'a': 'Prefer additive optional fields, document meaning and units, run compatibility and replay tests, keep old fields through a transition, then remove only after dependent readers have moved.',
   },
   {
    'q': 'What would you monitor in a streaming system?',
    'a': 'Partition-level lag and event age, producer errors, consumer rebalances, processing failures, broker storage and replication health, and the downstream business outcome.',
   },
  ],
  'practice': [
   {
    'task': 'Build a small Kafka topic with three partitions and a consumer group. Produce a sequence of order events and show how key choice changes per-order ordering.',
    'good': 'The README explains that ordering is per partition, includes a same-key test, and observes the consumer group assignment and lag.',
   },
   {
    'task': 'Add an idempotent consumer effect for a payment or inventory reservation. Simulate a crash after the effect but before offset commit.',
    'good': "A repeated delivery produces one logical effect, the dedupe record shares a transaction with the effect, and the test does not claim the external provider is part of Kafka's transaction.",
   },
   {
    'task': 'Create an event-time window over a synthetic sensor stream and inject late, duplicated, and out-of-order records.',
    'good': 'The allowed lateness and correction behavior are written down, expected aggregates are checked, and metrics show late records and finalization.',
   },
  ],
  'next': [
   [
    'Apache Kafka: Introduction',
    'https://kafka.apache.org/intro/',
   ],
   [
    'Apache Kafka: Design',
    'https://kafka.apache.org/44/design/design/',
   ],
   [
    'Kafka Streams: Core Concepts',
    'https://kafka.apache.org/44/streams/core-concepts/',
   ],
   [
    'Apache Flink: Applications',
    'https://flink.apache.org/what-is-flink/flink-applications/',
   ],
   [
    'Apache Flink: Operations',
    'https://flink.apache.org/what-is-flink/flink-operations/',
   ],
  ],
 }


DIAGRAMS = {"concept": {
    "Partitions, keys, and ordering": {
        "svg": chain([
            {"t": "Event source", "s": "business event with stable entity key", "f": "event UUID changes the key and breaks entity order"},
            {"t": "Partition choice", "s": "key maps records to one partition", "f": "hot key concentrates work on one partition"},
            {"t": "Append order", "s": "partition log sequences records", "f": "no global order exists across partitions"},
            {"t": "Consumer assignment", "s": "group member owns partition", "f": "too few partitions limit parallel consumers"},
            {"t": "Business effect", "s": "consumer preserves sequence and dedupes", "f": "retry duplicates effect or reorders state"}
        ]),
        "caption": "A stable key makes per-entity ordering possible, while partitions cap a group's parallelism.",
        "steps": steps(
            ("Event source", "emits an event with the business entity that needs ordering", "order_id or another stable key", "the key is a random event ID"),
            ("Partition choice", "maps the same key consistently into one partition", "consistent per-entity route", "a hot key makes one partition lag"),
            ("Append order", "keeps the order within that one partition", "one partition sequence", "records in different partitions are compared as if globally ordered"),
            ("Consumer assignment", "assigns each partition to one group member at a time", "scaling bounded by partitions", "more consumers are added when no partition is available"),
            ("Business effect", "handles redelivery idempotently and preserves state transitions", "one logical effect per event", "offset commits and side effects can diverge")
        )
    },
    "Event time, processing time, and windows": {
        "svg": chain([
            {"t": "Source event", "s": "contains event timestamp", "f": "device clock is missing or skewed"},
            {"t": "Arrival", "s": "broker records ingestion time", "f": "late event is mistaken for a new event"},
            {"t": "Window", "s": "assign using chosen time semantics", "f": "processing-time bucket changes the business date"},
            {"t": "Watermark", "s": "estimate when a window is complete", "f": "late data arrives after closure"},
            {"t": "Correction policy", "s": "update, route, or reject late records", "f": "dashboard silently changes without trace"}
        ]),
        "caption": "Streaming windows need an explicit choice about timestamps, lateness, and whether old results can change.",
        "steps": steps(
            ("Source event", "carries the timestamp that represents when the business event occurred", "timezone-aware event_time", "timestamp semantics and source clock are unclear"),
            ("Arrival", "records when the event entered the pipeline for latency analysis", "received_at separate from event_time", "arrival time is used as the business timestamp"),
            ("Window", "groups data using the chosen time model", "a reproducible interval", "late events are bucketed into the wrong interval"),
            ("Watermark", "signals a processor's expectation about earlier events", "configured completeness threshold", "treated as proof that no event can arrive late"),
            ("Correction policy", "defines how a late record changes or revises output", "auditable correction or explicit exclusion", "old results change with no correction record")
        )
    }
}}

VIDEOS = {
    "An event log is durable history": {"id": "S2CY2iRyELM", "title": "Kafka Basics: What Does Kafka Do? | Confluent Explained", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "An introductory Kafka explanation. The current search result showed the title and a broker/topic/partition overview; use the docs for retention specifics."},
    "Partitions, keys, and ordering": {"id": "MdnzQ7NkHu0", "title": "Apache Kafka Tutorial for Beginners | Kafka Architecture Explained | Hands-On with Node.js", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "An architecture and consumer-group walkthrough. Pair it with current Kafka docs for exact partition and client behavior."},
    "Producer acknowledgments, retries, and duplicates": {"id": "ZJJHm_bd9Zo", "title": "Apache Kafka Crash Course | What is Kafka?", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A broad Kafka course with producer/consumer and architecture chapters. It is older, so verify producer options against current docs."},
    "Consumer groups, offsets, and lag": {"id": "mHaVGVLyfB4", "title": "Consumers | Apache Kafka 101 (2025 Edition)", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "The search result transcript focuses on consumers and reading topic records. Use current docs for offset configuration and rebalances."},
    "Event time, processing time, and windows": {"id": "NUnsHFn52sE", "title": "A Visual Introduction to Apache Kafka: Paul Brebner, Technology Evangelist, Instaclustr", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A visual Kafka introduction useful for grounding the stream model. It is not a detailed guide to event-time windows."},
    "Stateful stream processing and joins": {"id": "MsnHKOyTN_0", "title": "Apache Kafka Tutorial 2025 - Master Streaming & Messaging in 4+ Hours", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A long-form Kafka course whose result discusses partitions and consumer groups. Use Kafka Streams and Flink docs for state and join semantics."},
    "Schemas and event contracts": {"id": "QkdkLdMBuL0", "title": "Kafka Tutorial for Beginners | Everything you need to get started", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A beginner tutorial that covers Kafka basics. It is not a dedicated schema-governance lesson, so use the official docs for event contracts."},
    "Retention, replay, and operations": {"id": "udnX21__SuU", "title": "Kafka Tutorial - Core Concepts", "channel": "Not shown in search result", "length": "Not shown in search result", "views": "Not shown in search result", "why": "A core-concepts walkthrough for orientation. Use Kafka's current operation and consumer-group documentation for replay and monitoring details."}
}

COMPANY = [
    {"title": "Order fulfillment stream in a retail operations sector", "context": "Sector architecture example, not a named-company deployment. A retailer emits order and inventory events to several consumers. Checkout needs to complete without waiting for the warehouse dashboard, but fulfillment must keep the order's state transitions in order and avoid duplicate reservations.", "flow": [
        {"step": "1. Persist the order and an outbox event in one database transaction.", "code": "INSERT order; INSERT outbox(order.accepted); COMMIT"},
        {"step": "2. Relay the outbox record with a stable event ID and order_id key.", "code": "publish(topic=orders, key=order_id, event_id=outbox_id)"},
        {"step": "3. Let fulfillment and analytics maintain separate offsets and lag objectives.", "code": "fulfillment_group != analytics_group"},
        {"step": "4. Reconcile inventory by event ID and alert on oldest event age.", "code": "unique(operation_key); metric(oldest_unprocessed_age)"}
    ], "failures": [
        {"what": "A publish acknowledgement is lost after the broker accepted the record.", "why": "The relay can retry and produce a duplicate.", "fix": "Keep a stable event ID and make the consumer's reservation idempotent."},
        {"what": "A hot merchant key holds one partition behind.", "why": "Adding consumers cannot divide work inside a single partition.", "fix": "Measure key distribution and redesign the ordering key only after checking which order sequence must be preserved."},
        {"what": "A consumer commits an offset before inventory is durable.", "why": "A crash can advance progress without the business effect.", "fix": "Write the idempotency record and inventory update transactionally, then commit progress."}
    ], "question": "How would you replay a corrected order interval without reserving inventory twice or blocking current fulfillment?"},
    {"title": "Sensor alert stream in a logistics sector", "context": "Sector example, not a named-company deployment. Fleet devices send temperature observations. The dashboard calculates hourly conditions, but devices can be offline and send buffered measurements later. The operational goal is timely alerts with visible corrections, not a false claim that every hourly value is final immediately.", "flow": [
        {"step": "1. Validate source identity and preserve event_time separately from received_at.", "code": "validate(device_id, event_time, reading); add(received_at)"},
        {"step": "2. Partition by device or vehicle when its local sequence matters.", "code": "key = device_id"},
        {"step": "3. Aggregate using event-time windows with a documented lateness period.", "code": "window(event_time, 1h); late_policy=correct"},
        {"step": "4. Emit correction events and track late-arrival volume.", "code": "publish(hourly_reading_corrected, prior_version)"}
    ], "failures": [
        {"what": "The device timestamp is malformed or far outside clock tolerance.", "why": "The record can corrupt a prior window or create a misleading alert.", "fix": "Quarantine it with source metadata and require a bounded correction path."},
        {"what": "Late readings silently change a dashboard total.", "why": "A user cannot tell whether an earlier value was provisional or corrected.", "fix": "Expose finalization state and correction history alongside the metric."},
        {"what": "The stream processor restarts without its keyed state.", "why": "Aggregates may resume from offsets that no longer match the state snapshot.", "fix": "Test checkpoint recovery and verify the processor's state and output together."}
    ], "question": "How do event time, watermarks, late data, and a correction trail fit together for an operational metric?"}
]

PROJECTS = [
    {"title": "Order event log with an idempotent consumer", "brief": "Build a small producer, a Kafka topic with keyed order events, and a consumer that updates an inventory projection once even when a record is delivered more than once.", "time": "One focused weekend", "stack": "Apache Kafka, Python or Java client, SQLite/Postgres for the consumer effect", "steps": [
        {"text": "Define an event schema with event_id, order_id, event_time, type, and version. Document which fields may be optional.", "code": "event = {\"event_id\": \"evt-1\", \"order_id\": \"o-1\", \"type\": \"order.accepted\", \"schema_version\": 1}"},
        {"text": "Send events with order_id as the key and show that related updates share a partition.", "code": "producer.send(\"orders\", key=order_id, value=encode(event))"},
        {"text": "Persist the consumer effect and dedupe key together, then simulate a crash before offset commit.", "code": "unique(event_id); apply_inventory(); commit_offset_after_transaction()"},
        {"text": "Add a replay script with a dry run, bounded offset range, expected counts, and a stop condition.", "code": "# Verify a duplicate event changes no inventory a second time"}
    ], "done": ["Event schema and ordering key are documented.", "Consumer group and partition assignment are visible.", "A repeated event produces one logical inventory update.", "Replay is bounded and produces a count report.", "README lists run, reset, and recovery steps."], "learn": "This project shows why a durable log still needs business-level idempotency and a deliberate replay process."},
    {"title": "Late-event stream window", "brief": "Process a synthetic sensor stream with event-time windows and make late data visible as a correction rather than silently moving it to the arrival hour.", "time": "One weekend", "stack": "Apache Flink or Kafka Streams, Python test generator, a small dashboard or CSV output", "steps": [
        {"text": "Generate ordered, late, duplicate, and clock-skewed events with expected hourly results.", "code": "# Keep event_time and received_at in separate columns"},
        {"text": "Implement an event-time window and document watermark and allowed-lateness choices.", "code": "# Choose a bounded correction period and expose window finalization"},
        {"text": "Checkpoint state and restart the processor mid-stream.", "code": "# Compare result after recovery with a clean replay"},
        {"text": "Publish late-event and correction metrics with a small operational note.", "code": "# Monitor late arrivals, oldest event age, and checkpoint status"}
    ], "done": ["Expected results exist for on-time and late samples.", "Watermark and late-data policy are written down.", "Restart recovery matches a clean replay.", "Corrections are distinguishable from first results.", "The dashboard shows freshness and provisional state."], "learn": "This project connects event time to user-visible correctness and operational recovery."},
    {"title": "Schema compatibility and safe replay", "brief": "Version a small event schema, add a field without breaking old readers, and replay retained records through two consumer versions.", "time": "A few focused sessions", "stack": "Kafka, JSON Schema or Avro registry, producer and consumer tests", "steps": [
        {"text": "Write version one and a consumer fixture for an old record.", "code": "# Save an immutable v1 sample in the test corpus"},
        {"text": "Add an optional field with a default and run compatibility checks.", "code": "# Old and new sample both parse through expected consumer version"},
        {"text": "Run a bounded replay through the new consumer and compare business results.", "code": "# Report parse failures, counts, and changed derived values"},
        {"text": "Document an additive migration and delayed field removal plan.", "code": "# Identify subscribed consumers and a date to check readiness"}
    ], "done": ["Schema meaning, units, and optionality are documented.", "A compatibility test runs in CI.", "Old retained records parse in the new reader.", "A sample replay makes no duplicate side effects.", "Consumer inventory has named owners."], "learn": "This project makes schema evolution a tested rollout rather than an informal producer change."}
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "practical", "practical", "practical", "system design", "system design", "debugging", "debugging"]
