# -*- coding: utf-8 -*-
"""Deep page: Kafka."""
PAGE = {'title': 'Kafka',
 'standfirst': 'A log that many services can read at once, at their own pace. The mental model takes an hour; '
               'everything after that is operations.',
 'what': {'plain': 'Kafka is an ordered log on disk that many programs read independently: producers append to a '
                   'topic, the topic is split into partitions, and each consumer tracks its own position. Nothing is '
                   'deleted when it is read, only when it expires.',
          'picture': 'In an Indian e-commerce site every order event goes to an `orders` topic that billing, '
                     'warehouse, analytics and notifications each read at their own speed. A reader that was down '
                     'for two hours resumes where it stopped while the other three keep going.',
          'aside': 'A queue deletes a message once it is consumed; a log does not. That one difference is why four '
                   'services can read the same order and a queue cannot.'},
 'why': {'problem': 'Without a log, a service telling four others something has to call all four, handle four '
                    'failures and retry four ways. If analytics is down, either the order fails or the event is '
                    'lost.',
         'before': "LinkedIn's activity feed was a mesh of point-to-point pipes and lagging batch jobs until Jay "
                   "Kreps' team built Kafka in 2010 around the write-ahead log: make the log the integration point "
                   'and let consumers own their position. It has been open source since 2011 and is now the default '
                   'plumbing in most large Indian product companies.',
         'aside': "The name is a writer's name, not an acronym. Kreps picked it because it sounded like a system for "
                  'writing.'},
 'concepts': [{'name': 'Topics and partitions',
               'body': 'A topic is a named stream, and a partition is the unit everything else is counted in: order, '
                       'parallelism, retention, replication and consumer assignment. Each partition is an '
                       'append-only log with its own offsets, so ordering is guaranteed inside a partition and never '
                       'across the topic. The partition count sets the maximum consumer parallelism in a group, '
                       'because a partition is assigned to exactly one consumer. It also sets the ceiling on write '
                       'throughput, since a partition lives on one broker. Two consequences follow. A topic that '
                       'needs more consumers later needs more partitions, and adding them changes the key to '
                       'partition mapping, which breaks per-key ordering for existing keys. And a topic with far '
                       'more partitions than consumers pays for metadata, open file handles and longer rebalances, '
                       'so the number is a capacity decision made with the traffic in hand rather than a default.',
               'code': '# create with the numbers you decided, not the defaults\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --create \\\n'
                       '  --topic orders --partitions 12 --replication-factor 3 \\\n'
                       '  --config retention.ms=604800000\n'
                       '\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic orders\n'
                       '# Topic: orders  PartitionCount: 12  ReplicationFactor: 3\n'
                       '#   Partition: 0  Leader: 2  Replicas: 2,1,3  Isr: 2,1,3\n'
                       '\n'
                       '# 12 partitions = at most 12 consumers in one group, and 12 is the write ceiling\n'
                       '# a partition lives on one broker, so a hot partition is a hot broker',
               'lang': 'bash'},
              {'name': 'Keys decide the partition',
               'body': 'A message with a key is hashed to a partition, so every message with the same key lands in '
                       'the same partition and keeps its order. That is how per-order or per-user ordering works '
                       'without ordering the whole topic, and it is the reason a key choice is a data modelling '
                       'decision rather than a performance tweak. A key with a small set of values concentrates '
                       'traffic: five thousand orders across three customer tiers is three partitions doing all the '
                       'work, and the rest of the topic idles. A key with a huge set of values spreads evenly. A '
                       'message with no key is distributed round robin or by a sticky partitioner that batches, '
                       'which is fine when order does not matter. Changing the key, or the number of partitions, '
                       'changes the mapping, so a consumer that depended on order for a key must be prepared for a '
                       'message to arrive on a different partition after either change.',
               'code': 'from kafka import KafkaProducer\n'
                       'import json\n'
                       '\n'
                       'producer = KafkaProducer(\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    key_serializer=lambda k: k.encode("utf-8"),\n'
                       '    value_serializer=lambda v: json.dumps(v).encode("utf-8"),\n'
                       '    acks="all",\n'
                       ')\n'
                       '\n'
                       '# the order id is the key: every event for one order keeps its order\n'
                       'producer.send("orders", key="ord_42", value={"event": "created", "total": 1250})\n'
                       'producer.send("orders", key="ord_42", value={"event": "paid"})\n'
                       'producer.flush()\n'
                       '\n'
                       '# the partition is a function of the key, and stable while the count is stable\n'
                       'print(sorted(producer.partitions_for("orders")))   # [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]',
               'lang': 'python'},
              {'name': 'Consumer groups and offsets',
               'body': 'A consumer group is a set of processes sharing the work: each partition is assigned to '
                       "exactly one consumer in the group, and a consumer can hold several partitions. The group's "
                       'position is a committed offset per partition, stored in the internal __consumer_offsets '
                       'topic, which is what makes a restart resume rather than replay. A rebalance reassigns '
                       'partitions when a member joins, leaves or dies, and during the rebalance nobody consumes, '
                       'which is why a slow consumer that keeps timing out produces a group that never settles. Two '
                       'settings decide the behaviour after a crash: auto commit, which commits on a timer and can '
                       'therefore skip messages, and manual commit after processing, which is the only way to get '
                       'at-least-once on purpose. A new group with no committed offset starts where '
                       'auto.offset.reset says, and latest is a silent way to lose the backlog you expected to read.',
               'code': 'from kafka import KafkaConsumer\n'
                       'import json\n'
                       '\n'
                       'consumer = KafkaConsumer(\n'
                       '    "orders",\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    group_id="fulfilment",\n'
                       '    enable_auto_commit=False,                 # commit after the work, not on a timer\n'
                       '    auto_offset_reset="earliest",\n'
                       '    value_deserializer=lambda b: json.loads(b.decode("utf-8")),\n'
                       ')\n'
                       '\n'
                       'for record in consumer:\n'
                       '    handle(record.value)                      # do the work first\n'
                       '    consumer.commit()                         # then move the group position\n'
                       '    print(record.partition, record.offset)    # 3 18442',
               'lang': 'python'},
              {'name': 'Retention, not deletion',
               'body': 'Kafka keeps a message until the retention policy says otherwise, by time or by size, whether '
                       'or not anybody read it. That is the opposite of a queue, and it is what makes replay a '
                       'normal operation: a new consumer, or a rebuilt service, points at offset zero and '
                       'reconstructs state from history. The log can also be compacted, which keeps the last value '
                       'per key rather than every value in a window, and that is how a topic becomes a table: a '
                       'consumer that reads it from the beginning rebuilds the current state of every key. Retention '
                       'and compaction are set per topic, so a topic carrying events and a topic carrying state can '
                       'live in the same cluster with different rules. The practical consequence is that the '
                       'retention window is a recovery guarantee: a consumer broken for longer than retention cannot '
                       'catch up from the log and needs a snapshot instead.',
               'code': '# keep a week of events, or keep the latest value per key forever\n'
                       'kafka-configs.sh --bootstrap-server localhost:9092 --alter --entity-type topics \\\n'
                       '  --entity-name orders --add-config retention.ms=604800000\n'
                       '\n'
                       'kafka-configs.sh --bootstrap-server localhost:9092 --alter --entity-type topics \\\n'
                       '  --entity-name customer_state --add-config cleanup.policy=compact\n'
                       '\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic customer_state\n'
                       '# Configs: cleanup.policy=compact,segment.bytes=1073741824\n'
                       '\n'
                       '# a compacted topic read from the start gives you the current state, not history\n'
                       'kafka-console-consumer.sh --bootstrap-server localhost:9092 \\\n'
                       '  --topic customer_state --from-beginning --property print.key=true',
               'lang': 'bash'},
              {'name': 'Delivery guarantees',
               'body': 'Kafka gives at-least-once by default: a consumer that crashes after doing the work but '
                       'before committing sees the message again, so the work happens twice. Exactly-once exists, '
                       'and it costs a transactional producer, read-committed consumers and a specific setup that '
                       'only covers the Kafka side of the boundary. The practical answer for almost every system is '
                       'at-least-once plus an idempotent consumer: a unique key on the write, an upsert, or a dedupe '
                       'table keyed by the message id. That is a design decision made in the consumer, not a broker '
                       'setting, and it is the one that survives a retry storm, a rebalance and a replay of three '
                       'days of history. Producer side, acks=all with retries and the idempotent producer gets you '
                       'one copy in the log; consumer side, idempotency gets you one effect in the database.',
               'code': '# the effect is what must be idempotent, not the delivery\n'
                       'def handle(record):\n'
                       '    with db.transaction():\n'
                       '        db.execute(\n'
                       '            "INSERT INTO processed (message_id) VALUES (%s) ON CONFLICT DO NOTHING",\n'
                       '            (record.key.decode() + ":" + str(record.offset),),\n'
                       '        )\n'
                       '        if db.rowcount == 0:\n'
                       '            return                         # already applied: a replay or a retry\n'
                       '        apply(record.value)\n'
                       '\n'
                       '# the producer side: one copy in the log, even through retries\n'
                       'producer = KafkaProducer(\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    acks="all",\n'
                       '    enable_idempotence=True,               # dedupes producer retries\n'
                       '    retries=5,\n'
                       '    max_in_flight_requests_per_connection=5,\n'
                       ')',
               'lang': 'python'},
              {'name': 'Replication and the ISR',
               'body': 'Each partition has one leader and some followers, and every write goes to the leader and is '
                       'copied to the followers. The in-sync replica set is the followers that are caught up within '
                       'the lag threshold, and it is the set that matters: with acks=all a write is acknowledged '
                       'only when every in-sync replica has it, so the guarantee is about the ISR rather than about '
                       'all replicas. min.insync.replicas is the floor: if the ISR drops below it, the leader '
                       'refuses writes rather than accepting something it cannot keep, which is a deliberate choice '
                       'of availability over durability. That is why a three replica topic with '
                       'min.insync.replicas=2 survives one broker losing and stops accepting writes when two are '
                       'down, and why running with acks=1 and a comfortable feeling is a way to lose acknowledged '
                       'data on a failover.',
               'code': 'kafka-topics.sh --bootstrap-server localhost:9092 --create --topic payments \\\n'
                       '  --partitions 6 --replication-factor 3 --config min.insync.replicas=2\n'
                       '\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --describe --topic payments\n'
                       '# Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3     -> writes accepted\n'
                       '# Partition: 1  Leader: 2  Replicas: 2,3,4  Isr: 2,3       -> still 2 in sync\n'
                       '# Isr below 2 -> NotEnoughReplicas on the next write, on purpose\n'
                       '\n'
                       '# the producer setting that makes acks=all meaningful\n'
                       '# acks=all, retries>0, enable.idempotence=true',
               'lang': 'bash'},
              {'name': 'The controller and KRaft',
               'body': 'One broker (or a small quorum of them, in KRaft mode) acts as the controller: it decides '
                       'which replica leads each partition, notices a broker that stopped answering, and moves '
                       'leadership so the partition keeps serving. That cluster metadata used to live in ZooKeeper, '
                       'a second distributed system to run, secure and back up; in KRaft mode the metadata is a '
                       'Kafka log managed by the controller quorum, which removes the second system and speeds up '
                       'failover. Two operational facts follow. The controller quorum is the part that must not lose '
                       'members, so its nodes deserve the stable hardware. And a controller election is a pause in '
                       'metadata changes, not in data, which is why a broker bounce is usually invisible while a '
                       'controller problem is not.',
               'code': '# KRaft: the controller quorum is a set of nodes with a role, not a separate system\n'
                       '# process.roles=broker,controller\n'
                       '# node.id=1\n'
                       '# controller.quorum.voters=1@host1:9093,2@host2:9093,3@host3:9093\n'
                       '\n'
                       'kafka-metadata-quorum.sh --bootstrap-server localhost:9092 describe --status\n'
                       '# ClusterId: 5L6g3nShT-eMCtK--X86sw\n'
                       '# LeaderId: 2\n'
                       '# CurrentVoters: [1, 2, 3]\n'
                       '\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --describe --under-replicated-partitions\n'
                       '# empty output means every partition has its full ISR',
               'lang': 'bash'},
              {'name': 'Consumer lag is the metric',
               'body': 'Lag is the log end offset minus the committed offset: how far behind the group is on a '
                       'partition. It is the single number that says whether the pipeline is healthy, and the shape '
                       'matters more than the value. A flat lag that is high is fine, a sawtooth that returns to '
                       'zero is fine, and a line that climbs without returning is an outage in progress. Rising lag '
                       'has three usual causes: per-message work that got slower, a consumer that died and left its '
                       'partitions to the survivors, or a producer that started writing more. Alert on the rate of '
                       'change and on the age of the newest unprocessed message rather than on the raw count, '
                       'because a lag of ten thousand on a topic doing a million a minute is healthy and a lag of '
                       'ten on a topic doing one a minute is a problem.',
               'code': 'from kafka import KafkaAdminClient, KafkaConsumer, TopicPartition\n'
                       '\n'
                       'admin = KafkaAdminClient(bootstrap_servers="localhost:9092")\n'
                       'consumer = KafkaConsumer(bootstrap_servers="localhost:9092", group_id="fulfilment")\n'
                       '\n'
                       'total = 0\n'
                       'for tp in consumer.partitions_for_topic("orders"):\n'
                       '    part = TopicPartition("orders", tp)\n'
                       '    end = consumer.end_offsets([part])[part]\n'
                       '    committed = consumer.committed(part) or 0\n'
                       '    total += end - committed\n'
                       '    print(part.partition, "lag", end - committed)\n'
                       '\n'
                       'print("total lag", total)       # watch the trend, not the number',
               'lang': 'python'},
              {'name': 'The idempotent producer, and what retries really do',
               'body': 'A producer retries a failed send, and a retry after a network timeout can write the same '
                       'record twice, because the broker may have accepted the first attempt and lost the '
                       'acknowledgement. The idempotent producer fixes that with a producer id and a sequence number '
                       'per partition, so the broker drops a duplicate rather than appending it. It is on by default '
                       'in current clients and it requires acks=all, retries above zero and at most five in-flight '
                       'requests per connection, which is exactly why a hand rolled producer that sets acks=1 '
                       'quietly loses the guarantee. Two related settings matter. delivery.timeout.ms bounds the '
                       'total time a record may spend retrying, which is the number that decides whether a stuck '
                       'broker becomes backpressure or a pile of timeouts. And max.in.flight above five breaks '
                       'ordering under retries, which is the trade the default is protecting.',
               'code': 'producer = KafkaProducer(\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    acks="all",                            # required for idempotence\n'
                       '    enable_idempotence=True,               # producer id + sequence per partition\n'
                       '    retries=10,\n'
                       '    delivery_timeout_ms=120_000,           # total budget, retries included\n'
                       '    max_in_flight_requests_per_connection=5,   # keeps ordering with retries\n'
                       '    linger_ms=5,                           # small batching window\n'
                       ')\n'
                       '\n'
                       'future = producer.send("payments", key=b"ord_42", value=b\'{"amount":1250}\')\n'
                       'metadata = future.get(timeout=10)          # the ack, or the exception\n'
                       'print(metadata.partition, metadata.offset)\n'
                       '\n'
                       'producer.flush()\n'
                       'producer.close(timeout=10)',
               'lang': 'python'},
              {'name': 'Partition count, scaling and rebalancing',
               'body': 'Partition count is the decision you can only make upward: you can add partitions, and you '
                       'cannot remove them without recreating the topic. Adding them is not free, because the key to '
                       'partition mapping changes for some keys, so per-key ordering is broken from that moment for '
                       'those keys. The other cost is a rebalance: when a consumer joins or leaves, the group '
                       'reassigns partitions, and with the eager protocol every consumer stops consuming during the '
                       'reassignment. Cooperative rebalancing, which is the default in current clients, moves only '
                       'the partitions that need to move, which turns a global pause into a short one. The design '
                       'rule is to pick a partition count for the peak you expect in a year, keep the key space much '
                       'larger than the count, and treat a change in count as a migration with a new topic rather '
                       'than an operation on a live one.',
               'code': '# grow a topic, knowing the mapping changes for some keys\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --alter --topic orders --partitions 24\n'
                       '\n'
                       '# consumers cooperate instead of pausing everyone (client side)\n'
                       'consumer = KafkaConsumer(\n'
                       '    "orders",\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    group_id="fulfilment",\n'
                       '    partition_assignment_strategy=[\n'
                       '        # CooperativeStickyAssignor is the default in current clients\n'
                       '    ],\n'
                       '    session_timeout_ms=45_000,             # a slow consumer must not be evicted\n'
                       '    max_poll_interval_ms=300_000,          # work per batch, not per record\n'
                       ')\n'
                       '\n'
                       '# a rebalance is visible in the group description\n'
                       '# kafka-consumer-groups.sh --describe --group fulfilment --state',
               'lang': 'bash'},
              {'name': 'Unclean leader election, and why it stays off',
               'body': 'When every in-sync replica of a partition is gone, the cluster has two choices. It can wait '
                       'for one of them to come back, which keeps the data and stops the partition from serving, or '
                       'it can promote an out-of-sync replica, which restores availability and silently loses the '
                       'records the promoted replica never received. unclean.leader.election.enable is the setting, '
                       'and it is off by default because the default is a choice of consistency over availability. '
                       'Turning it on is defensible for a topic where the data is a cache or a heartbeat, and it is '
                       'indefensible for a ledger, because the loss is invisible: no error is returned to anyone, '
                       'the records are simply not there. The honest framing for an interview is that this is a '
                       'consistency versus availability decision per topic, made explicitly, and documented next to '
                       'the retention policy.',
               'code': '# the default, and the reason for it\n'
                       'kafka-configs.sh --bootstrap-server localhost:9092 --describe --entity-type brokers \\\n'
                       '  --entity-name 1 --all | grep unclean\n'
                       '# unclean.leader.election.enable=false\n'
                       '\n'
                       '# only for a topic whose data can be rebuilt, and only on purpose\n'
                       'kafka-configs.sh --bootstrap-server localhost:9092 --alter --entity-type topics \\\n'
                       '  --entity-name metrics_heartbeat \\\n'
                       '  --add-config unclean.leader.election.enable=true\n'
                       '\n'
                       '# a partition with no leader is unavailable by design\n'
                       'kafka-topics.sh --bootstrap-server localhost:9092 --describe --unavailable-partitions',
               'lang': 'bash'},
              {'name': 'Schemas and the registry: a contract between producers and consumers',
               'body': 'A topic is an interface with many implementations, so the message format is a contract, and '
                       "a contract that lives only in the producer code breaks a consumer in another team's "
                       'repository. A schema registry stores the schema per subject and enforces compatibility rules '
                       'on change: backward, which lets new consumers read old data, forward, which lets old '
                       'consumers read new data, and full, which requires both. The common shape is a JSON or Avro '
                       'or Protobuf payload with a schema id in the header, and the consumer resolves the id to a '
                       'schema and deserializes against it. Two rules keep this usable. Add fields with defaults and '
                       'never repurpose a field, because a field name is forever. And treat a compatibility failure '
                       'in CI as the point of the exercise, since it is the moment a breaking change is caught '
                       'before it reaches a consumer that would have crashed at 2am.',
               'code': 'from confluent_kafka.schema_registry import SchemaRegistryClient\n'
                       'from confluent_kafka.schema_registry.avro import AvroSerializer, AvroDeserializer\n'
                       '\n'
                       'registry = SchemaRegistryClient({"url": "http://localhost:8081"})\n'
                       '\n'
                       "schema_str = '''\n"
                       '{\n'
                       '  "type": "record",\n'
                       '  "name": "OrderPaid",\n'
                       '  "fields": [\n'
                       '    {"name": "order_id", "type": "string"},\n'
                       '    {"name": "amount", "type": "int"},\n'
                       '    {"name": "currency", "type": "string", "default": "INR"}\n'
                       '  ]\n'
                       '}\n'
                       "'''\n"
                       '\n'
                       'producer = KafkaProducer(\n'
                       '    bootstrap_servers="localhost:9092",\n'
                       '    value_serializer=AvroSerializer(registry, schema_str),\n'
                       ')\n'
                       'producer.send("payments", {"order_id": "ord_42", "amount": 1250})\n'
                       '\n'
                       '# a new field with a default is a backward compatible change;\n'
                       '# renaming amount, or changing its type, is not\n'
                       'print(registry.get_latest_version("payments-value").version)   # 3',
               'lang': 'python'},
              {'name': 'Message size limits and the claim check pattern',
               'body': 'A Kafka record has a size ceiling set by the broker and by the producer, and the practical '
                       'ceiling is much lower than the maximum because a large record costs page cache, replication '
                       'bandwidth and consumer memory. A megabyte message replicated three times is three megabytes '
                       'of network per record, and a batch of them is a latency spike for every other producer on '
                       'the broker. The pattern that scales is a claim check: write the payload to object storage, '
                       'put the key and the metadata in the record, and let the consumer fetch the bytes when it '
                       'needs them. That keeps the log small, the ordering guarantees intact and the replay cheap, '
                       'at the cost of one more system that must be consistent with the log. For the genuinely small '
                       'case, raising max.request.size is fine as long as the broker setting and the consumer fetch '
                       'size agree, because a producer that can write a record a consumer cannot fetch is a broken '
                       'pipeline.',
               'code': 'import boto3, json\n'
                       'from kafka import KafkaProducer\n'
                       '\n'
                       's3 = boto3.client("s3")\n'
                       'producer = KafkaProducer(bootstrap_servers="localhost:9092")\n'
                       '\n'
                       'def publish_report(report_id, payload_bytes):\n'
                       '    key = f"reports/{report_id}.json"\n'
                       '    s3.put_object(Bucket="app-artifacts", Key=key, Body=payload_bytes)\n'
                       '    producer.send("reports", key=report_id.encode(), value=json.dumps({\n'
                       '        "report_id": report_id,\n'
                       '        "bucket": "app-artifacts",\n'
                       '        "key": key,\n'
                       '        "bytes": len(payload_bytes),\n'
                       '    }).encode())\n'
                       '\n'
                       '# the record stays small; the consumer fetches the claim when it needs it\n'
                       'publish_report("r_9001", b"x" * 5_000_000)\n'
                       'producer.flush()',
               'lang': 'python'},
              {'name': 'Security: SASL, TLS and ACLs',
               'body': 'Three layers, and they answer different questions. TLS encrypts the connection, so a record '
                       'is not readable on the wire and a broker certificate proves which broker you reached. SASL '
                       'authenticates the client: SCRAM for a username and password, GSSAPI for Kerberos, '
                       'OAUTHBEARER for a token from an identity provider, and mTLS when the certificate is the '
                       'identity. ACLs authorise: a principal is allowed a specific operation on a specific '
                       'resource, such as read on a topic or write on a consumer group, and by default nothing is '
                       'allowed once authorizer.class.name is set. The failure mode is a client that connects, '
                       'authenticates and then times out on every operation, because authentication succeeded and '
                       'authorisation denied, and the error appears as a timeout rather than a permission error. '
                       'Test with a client that should be denied, and keep the deny in a test rather than in a '
                       'document.',
               'code': '# broker side: authentication and authorisation are separate switches\n'
                       '# listeners=SASL_SSL://:9093\n'
                       '# sasl.enabled.mechanisms=SCRAM-SHA-512\n'
                       '# ssl.keystore.location=/etc/kafka/server.keystore.jks\n'
                       '# authorizer.class.name=org.apache.kafka.metadata.authorizer.StandardAuthorizer\n'
                       '# allow.everyone.if.no.acl.found=false\n'
                       '\n'
                       '# grant one principal read on one topic and write on its group\n'
                       'kafka-acls.sh --bootstrap-server localhost:9092 --add \\\n'
                       '  --allow-principal User:fulfilment-svc \\\n'
                       '  --operation Read --topic orders\n'
                       '\n'
                       'kafka-acls.sh --bootstrap-server localhost:9092 --add \\\n'
                       '  --allow-principal User:fulfilment-svc \\\n'
                       '  --operation Read --group fulfilment\n'
                       '\n'
                       'kafka-acls.sh --bootstrap-server localhost:9092 --list\n'
                       '# Current ACLs for resource `ResourcePattern(resourceType=TOPIC, name=orders, patternType=LITERAL)`',
               'lang': 'bash'},
              {'name': 'Dead letter topics and retry topics',
               'body': 'A consumer that cannot process a record has three options, and the wrong one is to log the '
                       'error and commit, because that deletes the message and the failure with it. Retrying in '
                       'place blocks the partition, so a poison record stops everything behind it. The pattern that '
                       'works is a chain of retry topics: the main topic, a retry topic with a delay, a second retry '
                       'with a longer delay, and a dead letter topic where a record goes after the last attempt. '
                       'Each hop is a producer and consumer pair, so the retry delay is a scheduled message rather '
                       'than a sleep in the consumer, and the dead letter topic keeps the record with its headers, '
                       'the exception and the attempt count so somebody can replay it after the fix. The alerting is '
                       'on the dead letter topic depth, because a dead letter topic nobody watches is a quieter way '
                       'of losing data.',
               'code': 'import json, time\n'
                       'from kafka import KafkaProducer, KafkaConsumer\n'
                       '\n'
                       'producer = KafkaProducer(bootstrap_servers="localhost:9092")\n'
                       'CHAIN = ["orders", "orders.retry.1m", "orders.retry.10m", "orders.dlq"]\n'
                       '\n'
                       'def fail(record, error, attempts):\n'
                       '    nxt = CHAIN[min(attempts, len(CHAIN) - 1)]\n'
                       '    producer.send(nxt, key=record.key, value=record.value, headers=[\n'
                       '        ("attempts", str(attempts).encode()),\n'
                       '        ("error", type(error).__name__.encode()),\n'
                       '        ("origin", record.topic.encode()),\n'
                       '    ])\n'
                       '    producer.flush()\n'
                       '    print("moved to", nxt, "after", attempts, "attempts")\n'
                       '\n'
                       'consumer = KafkaConsumer("orders", bootstrap_servers="localhost:9092",\n'
                       '                         enable_auto_commit=False, group_id="fulfilment")\n'
                       'for record in consumer:\n'
                       '    attempts = 1\n'
                       '    try:\n'
                       '        handle(record.value)\n'
                       '    except Exception as e:                      # a poison record, not a bug in the loop\n'
                       '        fail(record, e, attempts)\n'
                       '    consumer.commit()\n'
                       '\n'
                       '# alert on the dead letter topic, or nobody will ever read it\n'
                       '# kafka-consumer-groups.sh --describe --group dlq-monitor',
               'lang': 'python'},
              {'name': 'Tiered storage and cross-cluster replication',
               'body': 'Two features that solve the same problem from different directions: keeping data without '
                       'keeping it expensive, and keeping a copy somewhere else. Tiered storage moves older log '
                       'segments to object storage while the log keeps its offsets, so retention can be weeks or '
                       'months without buying broker disks, and a consumer that reads history pays a fetch latency '
                       'rather than a disk cost. MirrorMaker replicates topics between clusters, which is how a '
                       'region gets a warm copy, how a migration runs with both clusters live, and how an on-prem '
                       'cluster feeds a cloud one. Two cautions. A replica is not a backup: a bad produce is '
                       'replicated too, so a schema mistake needs the same protection as in a single cluster. And a '
                       'mirrored topic keeps the source offsets in a way that matters for consumer migration, so the '
                       'cutover plan is part of the design rather than a detail discovered on the day.',
               'code': '# tiered storage: retention measured in weeks, segments in object storage\n'
                       '# remote.log.storage.system.enable=true\n'
                       '# '
                       'remote.log.storage.manager.class.name=org.apache.kafka.server.log.remote.storage.RemoteLogManager\n'
                       '# log.retention.hours=1440        (60 days)\n'
                       '\n'
                       'kafka-configs.sh --bootstrap-server localhost:9092 --alter --entity-type topics \\\n'
                       '  --entity-name orders --add-config remote.storage.enable=true\n'
                       '\n'
                       '# MirrorMaker 2: a copy in another cluster, with offsets translated\n'
                       '# clusters.properties\n'
                       '# source.bootstrap.servers=kafka-a:9092\n'
                       '# target.bootstrap.servers=kafka-b:9092\n'
                       '# a->b.enabled=true\n'
                       '# a->b.topics=orders,payments\n'
                       '\n'
                       'bin/connect-mirror-maker.sh mm2.properties',
               'lang': 'bash'}],
 'worked': [{'title': 'Publishing an order event that four services can trust',
             'problem': 'The order service must announce a new order without knowing who cares, and without losing '
                        'it if the database write succeeded but the network died before the publish.',
             'steps': [{'text': 'Write the event in the same database transaction as the order, into an outbox '
                                "table. That makes 'order exists' and 'event will exist' one atomic fact.",
                        'code': 'BEGIN;\n'
                                "INSERT INTO orders (id, total, status) VALUES (4471, 1299, 'created');\n"
                                'INSERT INTO outbox (id, topic, payload) VALUES\n'
                                '  (gen_random_uuid(), \'orders\', \'{"id":4471,"total":1299}\');\n'
                                'COMMIT;'},
                       {'text': 'A small relay reads unsent outbox rows, publishes them, and marks them sent. If it '
                                'crashes after publishing but before marking, the message goes twice, which is why '
                                'the consumer must be idempotent.',
                        'code': 'rows = db.query("SELECT * FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT '
                                '100")\n'
                                'for row in rows:\n'
                                '    producer.send(row.topic, key=str(row.payload_id), value=row.payload)\n'
                                '    db.execute("UPDATE outbox SET sent_at = now() WHERE id = %s", row.id)'},
                       {'text': 'On the consuming side, deduplicate on the event id before doing anything with side '
                                'effects.',
                        'code': 'def handle(msg):\n'
                                '    if db.exists("SELECT 1 FROM processed WHERE event_id = %s", msg.key):\n'
                                '        return\n'
                                '    with db.transaction():\n'
                                '        create_invoice(msg.value)\n'
                                '        db.execute("INSERT INTO processed (event_id) VALUES (%s)", msg.key)'},
                       {'text': 'Only commit the offset after the transaction commits. A crash between them means '
                                'redelivery, which the dedupe table absorbs.',
                        'code': 'for msg in consumer:\n    handle(msg)\n    consumer.commit()'}],
             'final': 'Outbox for the write, a relay for the publish, a dedupe table for the redelivery. That '
                      "combination is the standard answer to 'exactly once' in a system that cannot afford to lose "
                      'or duplicate an order.'},
            {'title': "Rebuilding a service's state from the log",
             'problem': "A pricing service's database was corrupted and the last backup is a day old. The events "
                        'still exist. Rebuild instead of restore.',
             'steps': [{'text': 'Give the new service its own consumer group so it does not disturb the live one, '
                                'and start from the beginning.',
                        'code': 'consumer = KafkaConsumer(\n'
                                '    bootstrap_servers=BOOTSTRAP,\n'
                                '    group_id="pricing-rebuild-2026-12-28",\n'
                                '    auto_offset_reset="earliest",\n'
                                '    enable_auto_commit=False)'},
                       {'text': 'Apply events into a fresh table, with a version column so replays of old events '
                                'cannot overwrite newer state.',
                        'code': 'def apply(event):\n'
                                '    db.execute("""\n'
                                '        INSERT INTO price (sku, price, version) VALUES (%s, %s, %s)\n'
                                '        ON CONFLICT (sku) DO UPDATE SET price = EXCLUDED.price, version = '
                                'EXCLUDED.version\n'
                                '        WHERE EXCLUDED.version > price.version\n'
                                '    """, event.sku, event.price, event.version)'},
                       {'text': 'Watch lag fall to zero, compare totals against the old service, then switch '
                                'traffic.',
                        'code': '# lag 0 means the rebuild has caught up\n'
                                'kafka-consumer-groups.sh --describe --group pricing-rebuild-2026-12-28'}],
             'final': 'The log made a disaster recoverable in an afternoon. That is the real argument for keeping '
                      'events longer than you think you need.'},
            {'title': 'Handling a consumer that cannot keep up',
             'problem': 'Billing lag climbs every evening. The consumer does one database call per message and the '
                        'database is the bottleneck.',
             'steps': [{'text': 'Measure first: lag, per-message time, and whether the partitions are evenly loaded. '
                                'An uneven partition count with a hot key looks like a slow consumer but is a key '
                                'problem.',
                        'code': '# is one partition doing all the work?\n'
                                'kafka-consumer-groups.sh --describe --group billing-service'},
                       {'text': 'Batch the database work. Read 500 messages, do one multi-row insert, commit once.',
                        'code': 'batch = consumer.poll(timeout_ms=500, max_records=500)\n'
                                'rows = [to_row(m) for m in batch.values()]\n'
                                'db.executemany("INSERT INTO invoices (id, total) VALUES (%s, %s)", rows)\n'
                                'consumer.commit()'},
                       {'text': 'If it is still behind, add partitions and consumers together. Partitions alone do '
                                'nothing without consumers to take them.',
                        'code': 'tools/kafka-topics.sh --alter --topic orders --partitions 6\n'
                                '# then scale the consumer deployment to 6 replicas'},
                       {'text': 'Move genuinely slow work off the hot path into a second topic and a second consumer '
                                'group, so the fast work is not held up by the slow.',
                        'code': 'for m in batch:\n'
                                '    if m.value["needs_pdf"]:\n'
                                '        producer.send("invoices-pdf", key=m.key, value=m.value)\n'
                                '    else:\n'
                                '        write_row(m)'}],
             'final': 'Batch, then scale, then split the path. In that order, because batching is a code change and '
                      'the other two are operational ones.'}],
 'mistakes': [{'title': 'One partition, so one consumer',
               'wrong': '--partitions 1 because the first version only needed one',
               'right': 'a partition count for the peak you expect, with a key space much larger',
               'why': 'Ordering is per partition and so is parallelism, so a single partition caps a group at one '
                      'consumer and one broker write. You find it as lag that no amount of extra consumers reduces. '
                      'Pick the count early, because adding partitions later breaks the key mapping for some keys.'},
              {'title': 'A key with five distinct values',
               'wrong': 'key = customer_tier, so 90 percent of the traffic hashes to one of two partitions',
               'right': 'a high cardinality key such as the order id, and accept cross-key ordering is not '
                        'guaranteed',
               'why': 'A hot partition is a hot broker and a consumer that does all the work while its peers idle. '
                      'You find it in per-partition lag, where one partition climbs and the rest are flat. Choose a '
                      'key whose values spread, and check the distribution before shipping.'},
              {'title': 'Auto commit with a slow consumer',
               'wrong': 'enable_auto_commit=True while the handler takes longer than the commit interval',
               'right': 'commit after the work, and make the effect idempotent',
               'why': 'The offset moves past records that are still being processed, so a crash loses them silently. '
                      'You find it as missing rows with no error anywhere. Commit after the effect, and put a unique '
                      'key on the write so a replay is harmless.'},
              {'title': 'Reading exactly-once as a broker setting',
               'wrong': 'enable exactly-once and stop worrying about duplicates',
               'right': 'at-least-once delivery plus an idempotent consumer',
               'why': 'Kafka transactions cover the Kafka boundary, not the database write or the email send, and a '
                      'rebalance or a replay still delivers twice. You find it as a duplicate charge. Make the '
                      'effect idempotent with a key on the write, which also survives a manual replay of history.'},
              {'title': 'acks=1 and a comfortable feeling',
               'wrong': 'acks=1 for throughput, on a topic carrying payments',
               'right': 'acks=all with min.insync.replicas=2 and the idempotent producer',
               'why': 'A failover can lose an acknowledged record, and nothing reports it. You find it in '
                      'reconciliation. The cost of acks=all is a few milliseconds, and the cost of losing a payment '
                      'is a support queue.'},
              {'title': 'Setting min.insync.replicas to the replication factor',
               'wrong': 'replication.factor=3 and min.insync.replicas=3',
               'right': 'min.insync.replicas=2, so one broker can be lost without stopping writes',
               'why': 'One broker down makes the ISR two, which is below the floor, so every write fails and the '
                      'outage becomes a full stop. You find it during maintenance. Leave room for one failure, and '
                      'alert on under-replicated partitions.'},
              {'title': 'Turning on unclean leader election for a ledger',
               'wrong': 'unclean.leader.election.enable=true on every topic to stop unavailability',
               'right': 'off by default, on only for topics whose data can be rebuilt',
               'why': 'Promoting an out-of-sync replica restores service and silently drops records that were '
                      'acknowledged. You find it as a gap nobody can explain. Make it a per-topic decision, written '
                      'down next to the retention policy.'},
              {'title': 'Changing the partition count on a live topic',
               'wrong': 'alter --partitions to fix a hot key while consumers are running',
               'right': 'a new topic with the right count, and a migration that moves consumers',
               'why': 'The key to partition mapping changes, so per-key ordering breaks for some keys and a stateful '
                      'consumer can see events out of order. You find it as a duplicated or reversed state '
                      'transition. Treat the count as fixed and migrate deliberately.'},
              {'title': 'A schema change with no registry',
               'wrong': 'add a field, rename a field, and hope every consumer tolerates it',
               'right': 'a registry with a compatibility rule, checked in CI before the deploy',
               'why': 'A consumer in another repository deserializes a payload it did not expect and crashes at 2am, '
                      "and the producer's tests never saw it. You find it in the consumer's logs. Add fields with "
                      'defaults, never repurpose a name, and let the registry reject the change.'},
              {'title': 'Sending the file through the topic',
               'wrong': 'a 40MB PDF in a record because the broker maximum allowed it',
               'right': 'the claim check pattern: the object in storage, the pointer in the record',
               'why': 'A large record costs page cache, replication bandwidth and consumer memory, and a batch of '
                      'them stalls every producer on the broker. You find it as a latency spike on unrelated topics. '
                      'Keep the log small and let the consumer fetch the bytes.'},
              {'title': 'Logging the poison record and committing',
               'wrong': 'except Exception: log.error(e); commit()',
               'right': 'a retry chain that ends in a dead letter topic with the error attached',
               'why': 'The commit deletes the message and the failure with it, and the data is gone with no queue to '
                      'replay. You find it when a customer asks about an order that never shipped. Route to a retry '
                      'topic, then a dead letter topic, and alert on its depth.'},
              {'title': 'Treating a mirrored cluster as a backup',
               'wrong': 'MirrorMaker is running, so we do not need a backup',
               'right': 'replication for availability, and a backup for a bad write or a schema mistake',
               'why': 'A bad produce is replicated faithfully, so the replica has the same corruption with a smaller '
                      'time window to notice it. You find it after a deploy that wrote wrong values to both '
                      'clusters. Keep a restore path that is independent of the replication.'}],
 'interview': [{'q': 'What is a partition, and what does it decide?',
                'a': 'An append-only log with its own offsets, and the unit of ordering, parallelism, retention and '
                     'replication. Order is guaranteed inside a partition and not across the topic. A partition is '
                     'assigned to one consumer in a group, so the count is the parallelism ceiling, and it lives on '
                     'one broker, so it is also the write ceiling.'},
               {'q': 'How does a key choose a partition, and why does the key matter?',
                'a': 'The key is hashed to a partition, so all records with the same key keep their order. That is '
                     'how per-order ordering works without ordering the whole topic. A low cardinality key '
                     "concentrates traffic on a few partitions, which shows up as one partition's lag climbing while "
                     'the others are flat. Changing the key or the partition count changes the mapping.'},
               {'q': 'What is a consumer group, and what happens during a rebalance?',
                'a': 'A set of consumers sharing the partitions, with each partition assigned to exactly one member. '
                     'A rebalance reassigns when a member joins or leaves, and with the eager protocol every '
                     'consumer stops consuming during it. Cooperative rebalancing moves only what needs to move, '
                     'which turns a global pause into a short one.'},
               {'q': 'What is the difference between retention and compaction?',
                'a': 'Retention keeps records for a time or size window and then deletes them, which makes replay '
                     'possible within the window. Compaction keeps the last value per key and removes older ones, '
                     'which turns a topic into a table a consumer can rebuild from. They are per topic, and a '
                     'compacted topic read from the start gives current state rather than history.'},
               {'q': 'At-least-once or exactly-once?',
                'a': 'At-least-once plus an idempotent consumer, almost always. Kafka transactions cover the Kafka '
                     'boundary, not the database write, and a replay or a rebalance still delivers twice. '
                     'Idempotency lives in the consumer as a unique key or an upsert, and it survives a retry storm '
                     'and a manual replay of three days of history.'},
               {'q': 'What does acks=all actually guarantee?',
                'a': 'That every in-sync replica has the record before the producer is told it succeeded. It is a '
                     'guarantee about the ISR, not about all replicas, which is why min.insync.replicas matters: '
                     'below that floor the leader refuses writes rather than accepting something it cannot keep. '
                     'With acks=1 an acknowledged record can be lost in a failover.'},
               {'q': 'Why is the idempotent producer not just a flag?',
                'a': 'It needs acks=all, retries above zero and at most five in-flight requests per connection, '
                     'because it dedupes with a producer id and a per-partition sequence. Set acks=1 and the '
                     'guarantee quietly disappears. It removes duplicates from producer retries, and does nothing '
                     'about consumer side duplicates.'},
               {'q': 'What is the ISR, and what happens when it shrinks?',
                'a': 'The set of replicas caught up with the leader within the lag threshold. When it shrinks below '
                     'min.insync.replicas the leader rejects writes with NotEnoughReplicas, which is a deliberate '
                     'choice of durability over availability. Under-replicated partitions are the metric to alert '
                     'on, before the writes start failing.'},
               {'q': 'What is unclean leader election?',
                'a': 'When all in-sync replicas are gone, promoting an out-of-sync replica restores availability and '
                     'silently loses the records it never received. It is off by default because the loss is '
                     'invisible. It is defensible per topic for data that can be rebuilt, and indefensible for a '
                     'ledger.'},
               {'q': 'How do you decide a partition count?',
                'a': 'From the peak consumer parallelism and write throughput you expect, with a key space much '
                     'larger than the count. You can add partitions and you cannot remove them, and adding them '
                     'breaks per-key ordering for some keys, so a change is a migration to a new topic rather than '
                     'an operation on a live one.'},
               {'q': 'How do you keep a message format from breaking a consumer?',
                'a': 'A schema registry with a compatibility rule enforced before the deploy: backward, forward or '
                     'full. Add fields with defaults, never rename or repurpose one, and treat a compatibility '
                     'failure in CI as the point of the exercise, because that is the moment a consumer in another '
                     'repository would otherwise crash.'},
               {'q': 'What do you do with a record that always fails?',
                'a': 'A chain of retry topics with increasing delays, ending in a dead letter topic that carries the '
                     'record, the headers, the error and the attempt count, so it can be replayed after the fix. '
                     'Committing on failure deletes the record and the evidence, and retrying in place blocks the '
                     'partition behind a poison message.'},
               {'q': 'How do you send a large payload?',
                'a': 'The claim check pattern: the bytes go to object storage, and the record carries the key and '
                     'the metadata. A large record costs page cache, replication bandwidth and consumer memory, and '
                     'a batch of them stalls unrelated producers. Raising the maximum is fine for a small overshoot '
                     'as long as broker and consumer limits agree.'},
               {'q': 'How do you secure a cluster?',
                'a': 'Three layers: TLS for the wire and broker identity, SASL or mTLS for the client identity, and '
                     'ACLs for what that principal may do on a topic or group. With an authorizer set and no ACL, '
                     'everything is denied, and the symptom is a timeout rather than a permission error, so I keep a '
                     'test that asserts a denied client is denied.'},
               {'q': 'What does tiered storage change?',
                'a': 'Older segments move to object storage while the log keeps its offsets, so retention can be '
                     'weeks without buying broker disks, at the cost of fetch latency for history. It makes replay '
                     'cheap and long, which changes the recovery story: a consumer broken for a week can still catch '
                     'up from the log.'},
               {'q': 'How do you monitor a Kafka pipeline?',
                'a': 'Consumer lag per partition, as a trend rather than a number, plus the age of the newest '
                     'unprocessed message. Then under-replicated partitions, the ISR size, produce and fetch error '
                     'rates, and disk on the brokers. A flat high lag is fine, a sawtooth is fine, and a line that '
                     'climbs without returning is the outage.'}],
 'practice': [{'task': 'Run Kafka locally with Docker, publish 1,000 order events keyed by order id, and read them '
                       'with two consumer groups. Show the lag for each.',
               'good': 'A compose file with a single broker in KRaft mode, a small producer script, two consumers in '
                       'different groups, and the `--describe` output showing both groups at zero lag with '
                       'independent offsets. A good answer also explains why both groups saw all 1,000 messages.'},
              {'task': 'Make a consumer idempotent, then prove it by replaying the same 100 messages twice and '
                       'showing the row count did not change.',
               'good': 'A dedupe table keyed by event id, or an upsert with a version column, plus a test that runs '
                       'the batch twice and asserts the same final state. A good answer explains which of the two it '
                       'chose and why.'},
              {'task': 'Write the alert and the runbook for consumer lag on one topic: what pages someone, and what '
                       'they check first.',
               'good': 'An alert on sustained lag, not a spike, with a threshold tied to acceptable delay. The '
                       'runbook checks partition balance, per-message time, downstream database health, and whether '
                       'a rebalance is looping, in that order.'}],
 'next': [('Kafka documentation', 'https://kafka.apache.org/documentation/'),
          ('Kafka, introduction', 'https://kafka.apache.org/intro'),
          ('Confluent, exactly-once semantics', 'https://docs.confluent.io/kafka/design/delivery-semantics.html'),
          ('Martin Kleppmann, logs (talk notes)',
           'https://engineering.linkedin.com/distributed-systems/log-what-every-software-engineer-should-know-about-real-time-datas-unifying')]}
