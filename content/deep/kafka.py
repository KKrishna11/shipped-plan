# -*- coding: utf-8 -*-
PAGE = {
"title": "Kafka",
"standfirst": "A log that many services can read at once, at their own pace. The mental model takes an hour; everything after that is operations.",
"what": {
  "plain": "Kafka is an ordered log on disk that many programs read independently: producers append to a topic, the topic is split into partitions, and each consumer tracks its own position. Nothing is deleted when it is read, only when it expires.",
  "picture": "In an Indian e-commerce site every order event goes to an `orders` topic that billing, warehouse, analytics and notifications each read at their own speed. A reader that was down for two hours resumes where it stopped while the other three keep going.",
  "aside": "A queue deletes a message once it is consumed; a log does not. That one difference is why four services can read the same order and a queue cannot."
},
"why": {
  "problem": "Without a log, a service telling four others something has to call all four, handle four failures and retry four ways. If analytics is down, either the order fails or the event is lost.",
  "before": "LinkedIn's activity feed was a mesh of point-to-point pipes and lagging batch jobs until Jay Kreps' team built Kafka in 2010 around the write-ahead log: make the log the integration point and let consumers own their position. It has been open source since 2011 and is now the default plumbing in most large Indian product companies.",
  "aside": "The name is a writer's name, not an acronym. Kreps picked it because it sounded like a system for writing."
},
"concepts": [
  {"name": "Topics and partitions",
   "body": "A topic is a named stream. It is split into partitions, and each partition is an append-only file with its own order. Ordering is guaranteed inside a partition, never across the topic. The number of partitions is the unit of parallelism: one consumer in a group reads one partition at a time.",
   "code": "# create a topic with three partitions\ntools/kafka-topics.sh --bootstrap-server localhost:9092 \\\n  --create --topic orders --partitions 3 --replication-factor 1\n\n# three consumers in one group => each takes one partition\n# a fourth consumer sits idle until a partition frees up"},
  {"name": "Keys decide the partition",
   "body": "If a message has a key, Kafka hashes it to a partition, so all messages with the same key land in the same partition and stay in order. That is how you get per-user or per-order ordering without ordering the whole world.",
   "code": "# key by order id: every event for order 4471 is ordered\nproducer.send(\"orders\", key=b\"4471\", value=b'{\"status\":\"paid\"}')\n\n# no key: messages are spread round-robin and lose relative order"},
  {"name": "Consumer groups and offsets",
   "body": "A consumer group is a set of processes sharing the work. Each partition is assigned to exactly one consumer in the group. The group's position in each partition is a committed offset, stored in an internal topic, which is why a restart resumes rather than replays.",
   "code": "# see where each group is\ntools/kafka-consumer-groups.sh --bootstrap-server localhost:9092 \\\n  --describe --group billing-service\n\n# trimmed to the columns that matter here:\n# partition  offset  end    lag\n# 0          10422   10480  58\n# 1          10480   10480  0"},
  {"name": "Retention, not deletion",
   "body": "Messages stay until the retention window ends, by time or by size, regardless of who read them. Replay is therefore a normal operation: point a new consumer at offset zero and it rebuilds from history.",
   "code": "# keep a week, or 50GB, whichever comes first\nretention.ms=604800000\nretention.bytes=53687091200\n\n# a new service can rebuild its whole state from history\nconsumer.subscribe([\"orders\"])\nconsumer.seek_to_beginning()"},
  {"name": "Delivery guarantees",
   "body": "Kafka gives at-least-once by default: a consumer that crashes before committing will see the message again. Exactly-once exists but costs a transaction and a specific setup. The practical answer is at-least-once plus an idempotent consumer, which is a design decision in your code, not a setting.",
   "code": "# producer: wait for all replicas before acknowledging\nacks=all\nenable.idempotence=true\n\n# consumer: commit only after the work is done\nmsg = consumer.poll(1.0)\nhandle(msg)                 # write to the database, keyed by msg id\nconsumer.commit()           # now it is safe to move on"},
  {"name": "Replication and the ISR",
   "body": "Each partition has one leader and some followers. Writes go to the leader and are copied. The in-sync replica set is the followers that are caught up. With `acks=all` a write is only acknowledged when every in-sync replica has it, which is what stops data loss when a broker dies.",
   "code": "replication.factor=3\nmin.insync.replicas=2\nacks=all\n# now one broker can die without losing an acknowledged write"},
  {"name": "The controller and KRaft",
   "body": "One broker is the controller: it decides which replica leads each partition, notices a broker that stopped answering, and moves leadership so the partition keeps serving. That cluster state used to live in ZooKeeper, a second system to run, secure and upgrade separately. KRaft puts it inside Kafka as a metadata log: a small quorum of controllers elects a leader through Raft, every change is appended and agreed before it counts, and brokers follow the same log. Kafka 4.0 ships with no ZooKeeper at all. In practice you run three controllers, or combined broker-and-controller nodes in development, and one compacted __cluster_metadata topic holds the truth about every partition.",
   "code": "# kraft: this node is a controller, voting with two others\nprocess.roles=controller\nnode.id=1\ncontroller.quorum.voters=1@k1:9093,2@k2:9093,3@k3:9093\nlisteners=CONTROLLER://:9093\n\n# format the metadata log once per cluster, then start every node with that id\nkafka-storage.sh format -t $CLUSTER_ID -c controller.properties\n\n# the metadata is a real topic: read the log it produces\nkafka-dump-log.sh --cluster-metadata-decoder \\\n  --files data/__cluster_metadata-0/00000000000000000000.log | head"},
  {"name": "Consumer lag is the metric",
   "body": "Lag is log-end-offset minus committed-offset: how far behind the consumer is. It is the single number that tells you whether the system is healthy. Rising lag means consumers cannot keep up, and the cause is almost always per-message work that should be batched or moved off the hot path.",
   "code": "# alert on sustained lag, not on a spike\nkafka_consumergroup_lag{group=\"billing-service\"} > 10000\n  for: 10m"}
],
"worked": [
  {"title": "Publishing an order event that four services can trust",
   "problem": "The order service must announce a new order without knowing who cares, and without losing it if the database write succeeded but the network died before the publish.",
   "steps": [
     {"text": "Write the event in the same database transaction as the order, into an outbox table. That makes 'order exists' and 'event will exist' one atomic fact.",
      "code": "BEGIN;\nINSERT INTO orders (id, total, status) VALUES (4471, 1299, 'created');\nINSERT INTO outbox (id, topic, payload) VALUES\n  (gen_random_uuid(), 'orders', '{\"id\":4471,\"total\":1299}');\nCOMMIT;"},
     {"text": "A small relay reads unsent outbox rows, publishes them, and marks them sent. If it crashes after publishing but before marking, the message goes twice, which is why the consumer must be idempotent.",
      "code": "rows = db.query(\"SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT 100\")\nfor row in rows:\n    producer.send(row.topic, key=str(row.payload_id), value=row.payload)\n    db.execute(\"UPDATE outbox SET sent_at = now() WHERE id = %s\", row.id)"},
     {"text": "On the consuming side, deduplicate on the event id before doing anything with side effects.",
      "code": "def handle(msg):\n    if db.exists(\"SELECT 1 FROM processed WHERE event_id = %s\", msg.key):\n        return\n    with db.transaction():\n        create_invoice(msg.value)\n        db.execute(\"INSERT INTO processed (event_id) VALUES (%s)\", msg.key)"},
     {"text": "Only commit the offset after the transaction commits. A crash between them means redelivery, which the dedupe table absorbs.",
      "code": "for msg in consumer:\n    handle(msg)\n    consumer.commit()"}
   ],
   "final": "Outbox for the write, a relay for the publish, a dedupe table for the redelivery. That combination is the standard answer to 'exactly once' in a system that cannot afford to lose or duplicate an order."},
  {"title": "Rebuilding a service's state from the log",
   "problem": "A pricing service's database was corrupted and the last backup is a day old. The events still exist. Rebuild instead of restore.",
   "steps": [
     {"text": "Give the new service its own consumer group so it does not disturb the live one, and start from the beginning.",
      "code": "consumer = KafkaConsumer(\n    bootstrap_servers=BOOTSTRAP,\n    group_id=\"pricing-rebuild-2026-12-28\",\n    auto_offset_reset=\"earliest\",\n    enable_auto_commit=False)"},
     {"text": "Apply events into a fresh table, with a version column so replays of old events cannot overwrite newer state.",
      "code": "def apply(event):\n    db.execute(\"\"\"\n        INSERT INTO price (sku, price, version) VALUES (%s, %s, %s)\n        ON CONFLICT (sku) DO UPDATE SET price = EXCLUDED.price, version = EXCLUDED.version\n        WHERE EXCLUDED.version > price.version\n    \"\"\", event.sku, event.price, event.version)"},
     {"text": "Watch lag fall to zero, compare totals against the old service, then switch traffic.",
      "code": "# lag 0 means the rebuild has caught up\nkafka-consumer-groups.sh --describe --group pricing-rebuild-2026-12-28"}
   ],
   "final": "The log made a disaster recoverable in an afternoon. That is the real argument for keeping events longer than you think you need."},
  {"title": "Handling a consumer that cannot keep up",
   "problem": "Billing lag climbs every evening. The consumer does one database call per message and the database is the bottleneck.",
   "steps": [
     {"text": "Measure first: lag, per-message time, and whether the partitions are evenly loaded. An uneven partition count with a hot key looks like a slow consumer but is a key problem.",
      "code": "# is one partition doing all the work?\nkafka-consumer-groups.sh --describe --group billing-service"},
     {"text": "Batch the database work. Read 500 messages, do one multi-row insert, commit once.",
      "code": "batch = consumer.poll(timeout_ms=500, max_records=500)\nrows = [to_row(m) for m in batch.values()]\ndb.executemany(\"INSERT INTO invoices ...\", rows)\nconsumer.commit()"},
     {"text": "If it is still behind, add partitions and consumers together. Partitions alone do nothing without consumers to take them.",
      "code": "tools/kafka-topics.sh --alter --topic orders --partitions 6\n# then scale the consumer deployment to 6 replicas"},
     {"text": "Move genuinely slow work off the hot path into a second topic and a second consumer group, so the fast work is not held up by the slow.",
      "code": "for m in batch:\n    if m.value[\"needs_pdf\"]:\n        producer.send(\"invoices-pdf\", key=m.key, value=m.value)\n    else:\n        write_row(m)"}
   ],
   "final": "Batch, then scale, then split the path. In that order, because batching is a code change and the other two are operational ones."}
],
"mistakes": [
  {"title": "Assuming order across partitions",
   "wrong": "producer.send(\"orders\", value=event)      # no key, round-robin",
   "right": "producer.send(\"orders\", key=str(order_id), value=event)",
   "why": "Order is guaranteed per partition only. Without a key, two events for the same order can land in different partitions and be consumed in either order. Choose the key that must stay ordered, and accept that everything else is unordered. You find it when a customer sees \"shipped\" before \"paid\". Read the topic with `kafka-console-consumer.sh --property print.key=true` and compare offsets per key: if two events for one order sit on different partitions, ordering was never there."},
  {"title": "Committing before the work is done",
   "wrong": "for msg in consumer:\n    consumer.commit()\n    handle(msg)          # a crash here loses the message",
   "right": "for msg in consumer:\n    handle(msg)\n    consumer.commit()",
   "why": "The committed offset is a promise that everything before it is done. Committing first turns at-least-once into at-most-once, which means silent data loss on any crash. You find it as a gap between rows written and offsets advanced, with no errors logged. Alert on the difference between the group's committed offset and your own count of processed records, not on lag alone."},
  {"title": "One hot key",
   "wrong": "key = \"all-orders\"        # every message to one partition",
   "right": "key = str(order_id)      # spread, still ordered per order",
   "why": "A single key sends every message to one partition, so one consumer does all the work while the others idle. High-cardinality keys keep the ordering you need without the bottleneck. You find it in `--describe`: one partition carrying all the lag while the others sit at zero. If the key is a tenant or a country, that key is your bottleneck."},
  {"title": "Treating Kafka as a database",
   "wrong": "consumer.seek_to_beginning()   # on every request, to 'look up' a value",
   "right": "keep a materialised view in a database, built from the log",
   "why": "Scanning a topic to answer a query is slow, unbounded and expensive. The log is the source of truth; the queryable copy belongs in a database or an index built from it. You find it as a consumer group whose lag never falls, because it re-reads history to answer questions instead of reading a table."}
],
"interview": [
  {"q": "Why is Kafka called a log rather than a queue?",
   "a": "Because messages are not removed when read. Each consumer group tracks its own offset into a retained, ordered file. A queue hands each message to one consumer and forgets it; a log lets many readers read the same message at their own pace, and lets a new reader start from history."},
  {"q": "How does Kafka guarantee ordering?",
   "a": "Only within a partition. Messages with the same key go to the same partition, so per-entity ordering is achievable by choosing the key well. Across partitions there is no order, and any design that needs global order needs a single partition, which caps throughput."},
  {"q": "What is a consumer group and what happens when a consumer joins?",
   "a": "A set of consumers that share partitions, with each partition assigned to exactly one member. When a member joins or leaves, the group rebalances: partitions are reassigned, and during the rebalance consumption pauses briefly. That pause is why long processing per message causes rebalance storms."},
  {"q": "At-least-once versus exactly-once: what do you actually build?",
   "a": "At-least-once with an idempotent consumer. Kafka's exactly-once needs transactional producers and consumers in the same cluster, which is worth it in narrow cases. In practice you deduplicate on an event id in a table, or make the write naturally idempotent with an upsert keyed by the event."},
  {"q": "What does acks=all change?",
   "a": "The producer waits until all in-sync replicas have written the message before acknowledging. Combined with `min.insync.replicas=2`, one broker can fail without losing acknowledged writes. The cost is latency and less tolerance for slow replicas."},
  {"q": "How do you handle a message that always fails?",
   "a": "Retry a bounded number of times with backoff, then route it to a dead-letter topic with the error and the original payload. Alert on dead-letter volume, because a dead-letter topic nobody watches is a silent data loss."},
  {"q": "What is consumer lag and what causes it to grow?",
   "a": "Log-end-offset minus committed offset. It grows when the consumer cannot process as fast as producers write: slow per-message work, a hot partition, too few consumers for the partition count, or a downstream database that is the real bottleneck."},
  {"q": "How do partitions relate to throughput and to consumers?",
   "a": "Partitions are the parallelism unit. Each partition is consumed by one member of a group, so ten partitions support at most ten active consumers in that group. More partitions also mean more open files and longer rebalances, so the number is a design decision, not a knob to max out."},
  {"q": "How would you replay a topic safely in production?",
   "a": "Use a new consumer group rather than resetting the live one, write into a fresh table or a versioned one so old events cannot overwrite new state, watch the lag come down, compare against the live system, then switch. Never reset a live group's offsets to zero during business hours."},
  {"q": "When would you not use Kafka?",
   "a": "When you need request-response, when the volume is tiny and a database table with a poller is simpler, when you need per-message delayed delivery (a queue with delay support fits better), or when the team cannot operate a cluster and a managed queue would do the job."}
],
"practice": [
  {"task": "Run Kafka locally with Docker, publish 1,000 order events keyed by order id, and read them with two consumer groups. Show the lag for each.",
   "good": "A compose file with a single broker in KRaft mode, a small producer script, two consumers in different groups, and the `--describe` output showing both groups at zero lag with independent offsets. A good answer also explains why both groups saw all 1,000 messages."},
  {"task": "Make a consumer idempotent, then prove it by replaying the same 100 messages twice and showing the row count did not change.",
   "good": "A dedupe table keyed by event id, or an upsert with a version column, plus a test that runs the batch twice and asserts the same final state. A good answer explains which of the two it chose and why."},
  {"task": "Write the alert and the runbook for consumer lag on one topic: what pages someone, and what they check first.",
   "good": "An alert on sustained lag, not a spike, with a threshold tied to acceptable delay. The runbook checks partition balance, per-message time, downstream database health, and whether a rebalance is looping, in that order."}
],
"next": [
  ("Kafka documentation", "https://kafka.apache.org/documentation/"),
  ("Kafka, introduction", "https://kafka.apache.org/intro"),
  ("Confluent, exactly-once semantics", "https://docs.confluent.io/kafka/design/delivery-semantics.html"),
  ("Martin Kleppmann, logs (talk notes)", "https://engineering.linkedin.com/distributed-systems/log-what-every-software-engineer-should-know-about-real-time-datas-unifying")
]
}
