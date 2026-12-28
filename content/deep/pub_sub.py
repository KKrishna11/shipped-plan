# -*- coding: utf-8 -*-
"""Deep page: Pub/Sub."""

PAGE = {
 'title': 'Pub/Sub',
 'standfirst': 'Publish subscribe puts a broker between the thing that knows something happened and the things that care. The publisher stops needing to know who is listening, and the cost moves to the broker: delivery, ordering, duplicates and the slow consumer nobody noticed until the queue backed up.',
 'what': {
  'plain': 'A publisher sends a message to a topic. Any number of subscribers receive it, each with its own copy and its own pace. The broker holds the message until it is delivered or expires, and it is the only thing the publisher and the subscribers share. That is the whole idea: the publisher does not know the subscribers, and adding one does not change the publisher. The engineering is in what the broker guarantees, because it decides what the subscriber has to defend against: duplicates, out of order messages, redelivery after a failure, and a backlog that grows faster than it drains.',
  'picture': 'A checkout service publishes an order placed event. Six things happen as a result: an email, an invoice, a warehouse pick, a loyalty point, an analytics row, a fraud review. Without a broker the checkout calls six services, waits for the slowest, and fails when one is down. With one, checkout publishes and returns, and each consumer takes the event at its own pace. The first incident teaches the second lesson: the analytics consumer falls an hour behind and the topic retains three days, which is fine, and the warehouse consumer silently drops a message, which is not.',
  'aside': 'The mental model: a topic is a log with many independent readers, or a queue with one shared reader, and the difference between those two is the most consequential choice in the design. Almost every pub/sub incident is that choice made by accident.',
 },
 'why': {
  'problem': 'A service that has to notify six others becomes coupled to all six: it knows their addresses, it waits on their latency, and it fails when they fail. Adding the seventh means changing the publisher. Pub/sub inverts that: the publisher states a fact once, and anyone who cares subscribes. It also gives you a buffer, so a slow consumer stops being a slow request, and a replay path, so a consumer that was wrong can be fixed and re-run.',
  'before': 'Before brokers, the same job was a cron job reading a table for changes, or a service calling the others in sequence. The table polling version worked and had a lag nobody could state; the sequential version was simple and made every downstream service part of the checkout\'s availability. The broker made the fan-out explicit and gave the lag a number, which is the same improvement CQRS brings to a read model: naming the asynchrony makes it manageable.',
  'aside': 'In an interview, the questions are about guarantees and about the slow consumer. Anyone can draw a topic with three arrows. The person who can say what happens when a consumer dies mid-batch, or why a queue is not a topic, has run one in production.',
 },
 'concepts': [
  {
   'name': 'The publish subscribe model: a broker between producers and consumers',
   'body': 'A publisher writes to a topic and does not know or care who reads it. A subscriber registers an interest and receives messages at its own pace, with its own failure handling. The broker sits between them and is the only shared dependency, which is what makes the decoupling real: adding a consumer is not a change to the publisher, and a consumer being down is not a failed request. Three properties follow, and all three are why people adopt it. Decoupling, so the publisher names a fact rather than a list of recipients. Buffering, so a slow consumer stops being a slow request and becomes a growing backlog with a number attached. And replay, so a consumer that was wrong can be fixed and re-run over history. The price is that the publisher no longer knows whether anything happened, so observability moves to the consumers: lag, error rate and dead letters are the new success metric. The mistake it prevents is the checkout that calls six services in sequence and inherits the latency and availability of all six. The listing has a broker, a producer and two consumers at different speeds.',
   'code': 'from collections import defaultdict\n\n\nclass Broker:\n    """A log per topic: append-only, with an offset per consumer group."""\n\n    def __init__(self):\n        self.topics = defaultdict(list)          # topic -> [message]\n        self.offsets = defaultdict(int)          # (group, topic) -> next position\n\n    def publish(self, topic, message):\n        self.topics[topic].append(message)\n        return len(self.topics[topic]) - 1       # the offset the message landed at\n\n    def poll(self, topic, group):\n        position = self.offsets[(group, topic)]\n        batch = self.topics[topic][position:]\n        self.offsets[(group, topic)] = position + len(batch)\n        return batch\n\n    def lag(self, topic, group):\n        return len(self.topics[topic]) - self.offsets[(group, topic)]\n\n\nbroker = Broker()\nfor order in ("o_4471", "o_4472", "o_4473"):\n    broker.publish("orders", {"event": "order.placed", "order_id": order})\n\n# two consumers, each with its own position in the same log\nemail = broker.poll("orders", "email")\nwarehouse = broker.poll("orders", "warehouse")\nprint("email got:", [m["order_id"] for m in email])\nprint("warehouse got:", [m["order_id"] for m in warehouse])\n\n# the warehouse is slow: three more events arrive, and only one consumer has read them\nfor order in ("o_4474", "o_4475", "o_4476"):\n    broker.publish("orders", {"event": "order.placed", "order_id": order})\nbroker.poll("orders", "email")\nprint("lag: email", broker.lag("orders", "email"), "| warehouse", broker.lag("orders", "warehouse"))\n\n# replay: a new consumer group starts from the beginning of the retained log\nprint("analytics replays:", [m["order_id"] for m in broker.poll("orders", "analytics")])',
  },
  {
   'name': 'Topics, subscriptions and fan-out',
   'body': 'In a topic, every subscription gets every message: three consumers means three copies, each with its own position. In a queue, one message goes to one consumer, so three consumers share the work and each message is processed once. That single distinction decides most designs. A topic is right when several things must all happen, an email, an invoice, a warehouse pick, because dropping one is a bug. A queue is right when one thing must happen and you want to spread the load, image resizing or report generation, because doing it three times is waste and sometimes a duplicate charge. Many systems need both, and the usual shape is a topic for the fact and a queue behind each consumer\'s work: SNS to three SQS queues, or one Kafka topic with three consumer groups, where each group is a queue and the topic is the fan-out. Getting it wrong is silent: a queue used as a topic distributes the email event to the invoice consumer, and a topic used as a queue sends the email four times. The mistake it prevents is the missing email nobody noticed for a week. The listing runs both shapes on the same events.',
   'code': 'from collections import defaultdict\n\n\nclass Broker:\n    def __init__(self):\n        self.log = defaultdict(list)\n        self.group_offsets = defaultdict(int)\n        self.queue = []\n\n    def publish(self, topic, message):\n        self.log[topic].append(message)\n\n    def subscribe(self, topic, group):\n        """Topic semantics: every group gets every message."""\n        position = self.group_offsets[(topic, group)]\n        batch = self.log[topic][position:]\n        self.group_offsets[(topic, group)] = position + len(batch)\n        return batch\n\n    def enqueue(self, message):\n        self.queue.append(message)\n\n    def work(self, worker):\n        """Queue semantics: one message goes to one worker."""\n        if not self.queue:\n            return None\n        return f"{worker} took {self.queue.pop(0)}"\n\n\nbroker = Broker()\nfor order in ("o_1", "o_2", "o_3"):\n    broker.publish("orders", order)\n\n# fan-out: three subscriptions, three copies of the same three messages\nfor group in ("email", "invoice", "warehouse"):\n    print(group, broker.subscribe("orders", group))\n\n# competing consumers: three workers, nine jobs, each job handled once\nfor job in [f"job-{i}" for i in range(9)]:\n    broker.enqueue(job)\nhandled = [broker.work(worker) for worker in ("w1", "w2", "w3") * 3]\nprint("queue handled:", [item for item in handled if item])\nprint("left in the queue:", len(broker.queue))',
  },
  {
   'name': 'Pub/sub against a queue: the two questions that decide',
   'body': 'Two questions settle the choice before any technology is named. Does every consumer need every message, or does the work need spreading? And does a consumer need to look back, or only forward? A topic that retains history answers yes to looking back, which is what makes replay and a rebuilt consumer possible; a queue that deletes on acknowledgement does not. Everything else is detail. The answers map onto four shapes. Every consumer plus history is a partitioned log, Kafka or Kinesis. Every consumer without history is a fan-out topic with ephemeral subscriptions. One consumer plus history is a single-consumer log, useful for an audit trail. One consumer without history is a plain work queue, SQS or RabbitMQ. The failure is specific and quiet: a queue used as a topic silently distributes the email event to the invoice consumer, and a topic used as a queue processes every message four times. The mistake it prevents is choosing a broker by what the team already runs and discovering the mismatch at the first replay. The listing answers the two questions and prints the shape.',
   'code': 'def choose(every_consumer, needs_history):\n    """The decision, as code, so it can be reviewed instead of argued about."""\n    if every_consumer and needs_history:\n        return ("partitioned log", "Kafka, Kinesis, Pub/Sub with a retained subscription")\n    if every_consumer and not needs_history:\n        return ("fan-out topic", "SNS to many subscribers, ephemeral subscriptions")\n    if not every_consumer and needs_history:\n        return ("single-consumer log", "one consumer group over a retained topic, audit trail")\n    return ("work queue", "SQS, RabbitMQ, one message to one worker")\n\n\nCASES = [\n    ("checkout events for email, invoice, warehouse, with replay after a bug", True, True),\n    ("order events for three services that never need history", True, False),\n    ("an audit trail one service writes and one reads in order", False, True),\n    ("resize these 40,000 images once each", False, False),\n]\n\nfor description, every, history in CASES:\n    shape, tools = choose(every, history)\n    print(f"{shape:22s} {tools}\\n  for: {description}")\n\n# the symptom of choosing the wrong one, stated as a test\ndef symptom(every_consumer, needs_history, chosen):\n    shape, _ = choose(every_consumer, needs_history)\n    return "matches" if shape == chosen else f"wrong: {chosen} where {shape} was needed"\n\nprint(symptom(True, False, "work queue"))     # the email went to one service only\nprint(symptom(False, False, "work queue"))    # correct',
  },
  {
   'name': 'Delivery guarantees: at most once, at least once, effectively once',
   'body': 'A broker can promise to deliver at most once, at least once, or claim exactly once, and the three mean very different things for your code. At most once loses messages when something fails between the send and the receipt, and is only acceptable for data you can afford to miss, a metrics ping. At least once is what most brokers actually give: if the acknowledgement did not arrive, the message is delivered again, so duplicates are normal and the consumer must handle them. Exactly once is a claim about a specific combination of broker, consumer and sink, and it almost always means the consumer\'s write is idempotent or transactional rather than that duplicates never exist. The practical rule is to assume at least once and make every consumer idempotent, because that property is in your code and survives a broker change. Idempotence needs a uniqueness constraint, not a read before write: the read-then-insert version races under two consumers and both pass. The mistake it prevents is the consumer that checks for an existing row and then inserts, which passes every test with one consumer and duplicates under load. The listing shows the check that races and the claim that does not.',
   'code': 'import threading\nfrom collections import defaultdict\n\nprocessed = defaultdict(set)        # a stand-in for a unique constraint\neffects = []\nlock = threading.Lock()\n\n\ndef handle_check_then_insert(message):\n    """The version that races: two consumers both see nothing and both apply."""\n    if message["id"] in processed["check"]:\n        return "skipped"\n    effects.append(message["id"])\n    processed["check"].add(message["id"])\n    return "applied"\n\n\ndef handle_claim_first(message):\n    """The version that holds: the claim is the insert, and only one wins."""\n    with lock:\n        claimed = message["id"] not in processed["claim"]\n        if claimed:\n            processed["claim"].add(message["id"])\n            effects.append(message["id"])\n    return "applied" if claimed else "skipped"\n\n\nmessage = {"id": "evt-1", "type": "order.placed"}\n# the same message delivered twice, which is what at-least-once means\nprint("check then insert:", handle_check_then_insert(message), handle_check_then_insert(message))\nprint("claim first:", handle_claim_first(message), handle_claim_first(message))\n\n# the interleaving a broker can produce: two consumers read before either writes\neffects.clear()\nseen = set()\n\ndef read(message):\n    return message["id"] not in seen\n\ndef write(message):\n    effects.append(message["id"])\n    seen.add(message["id"])\n\nfirst_reads = read(message)\nsecond_reads = read(message)          # both consumers saw nothing, so both proceed\nif first_reads:\n    write(message)\nif second_reads:\n    write(message)\nprint("effects after that interleaving:", len(effects), "(1 is correct, 2 is the bug)")',
  },
  {
   'name': 'Ordering, duplicates and idempotent consumers',
   'body': 'A broker orders messages within a partition, not across a topic, so ordering is something you get by choosing a key. Every message for one order goes to one partition, which means one consumer processes them in order and no two consumers see the same order at once. That is the design: the key defines the order you need, and it also decides your parallelism, because one key is one consumer and that is the ceiling on throughput for that key. A hot key, one huge customer, is a throughput ceiling rather than a broker problem. Duplicates come from redelivery after a failed acknowledgement, and the defence is an idempotent consumer with a uniqueness constraint on the event id, in the same transaction as the effect. Reading first and then writing is the version that races, and it is the one people write because it looks obvious. Under at-least-once delivery the same event will arrive twice, so the constraint is not a nicety, it is the contract. The mistake it prevents is the double shipment and the duplicate ledger row that appear only when a consumer restarts mid-batch. The listing keys by order, then claims the event id in the same transaction as the write.',
   'code': '-- the key decides ordering and parallelism together, in the producer\n-- producer.send("orders", key="o_4471", value=event)   -> one partition per order\n\ncreate table processed_events (\n  event_id     text primary key,          -- the claim: a duplicate cannot insert\n  order_id     text not null,\n  processed_at timestamptz not null default now()\n);\n\ncreate table ledger (\n  id       bigint generated always as identity primary key,\n  order_id text not null,\n  cents    bigint not null,\n  event_id text not null references processed_events (event_id)\n);\n\n-- one transaction: claim the event, then apply the effect\nbegin;\nwith claim as (\n  insert into processed_events (event_id, order_id)\n  values (\'evt-1\', \'o_4471\')\n  on conflict (event_id) do nothing\n  returning event_id\n)\ninsert into ledger (order_id, cents, event_id)\nselect \'o_4471\', 4990, \'evt-1\'\nfrom claim;\ncommit;\n\n-- the redelivery: the claim returns nothing, so nothing is written\nbegin;\nwith claim as (\n  insert into processed_events (event_id, order_id)\n  values (\'evt-1\', \'o_4471\')\n  on conflict (event_id) do nothing\n  returning event_id\n)\ninsert into ledger (order_id, cents, event_id)\nselect \'o_4471\', 4990, \'evt-1\'\nfrom claim;\ncommit;\n\nselect count(*) as ledger_rows from ledger;      -- 1, not 2\nselect count(*) as claims from processed_events; -- 1',
   'lang': 'sql',
  },
  {
   'name': 'Failure modes: the slow consumer, the poison message, the broker',
   'body': 'Three failures account for most pub/sub incidents. The slow consumer: it falls behind, the backlog grows, and if retention is shorter than the backlog it starts losing messages, so the alert is lag measured against retention rather than against a fixed number. The poison message: one event the consumer can never process, retried forever, blocks its partition and stops everything behind it, which is why bounded retries and a dead letter are part of the design rather than an afterthought. The broker: the partition leader goes away, the producer cannot write, and the question is whether the producer blocks, buffers, or drops. Every producer needs an explicit answer to that, because the default is usually to buffer until memory runs out. Two more deserve a line each: a rebalance that pauses every consumer in a group for a few seconds, and a consumer that commits before it finishes the work, which turns a crash into a lost message rather than a redelivery. The mistake it prevents is the one malformed event that stops a whole key range for an afternoon. The listing simulates all three and shows what each one looks like from the outside.',
   'code': 'import time\nfrom collections import deque\n\n\nclass Consumer:\n    def __init__(self, name, handler, max_attempts=3):\n        self.name = name\n        self.handler = handler\n        self.max_attempts = max_attempts\n        self.dead = []\n        self.processed = 0\n        self.blocked_ms = 0\n\n    def consume(self, batch):\n        for message in batch:\n            for attempt in range(1, self.max_attempts + 1):\n                try:\n                    self.handler(message)\n                    self.processed += 1\n                    break\n                except ValueError as error:\n                    if attempt == self.max_attempts:\n                        self.dead.append({"message": message, "error": str(error)})\n                    else:\n                        time.sleep(0.001)         # bounded backoff, then out of the way\n            else:\n                self.blocked_ms += 1\n\ndef slow_handler(message):\n    time.sleep(0.002)\n    if message.get("malformed"):\n        raise ValueError("cannot parse payload")\n\nconsumer = Consumer("warehouse", slow_handler)\nbatch = [{"id": f"evt-{i}", "malformed": i == 3} for i in range(6)]\n\nstarted = time.perf_counter()\nconsumer.consume(batch)\nelapsed_ms = (time.perf_counter() - started) * 1000\n\nprint("processed", consumer.processed, "of", len(batch), "in", round(elapsed_ms), "ms")\nprint("dead letters:", [d["message"]["id"] for d in consumer.dead])\nprint("one poison message did not stop the batch:", consumer.processed == len(batch) - 1)\n\n# the slow consumer, from the broker\'s side: lag grows while retention is fixed\nlag = deque(maxlen=5)\nfor produced, consumed in ((100, 100), (200, 120), (300, 130), (400, 140), (500, 150)):\n    lag.append(produced - consumed)\nretention_events = 200\nprint("lag over five checks:", list(lag), "| retention:", retention_events)\nprint("will lose messages:", max(lag) > retention_events)',
  },
  {
   'name': 'Designing a broker: partitions, offsets and retention',
   'body': 'A log-based broker stores messages in partitions, gives each consumer group an offset per partition, and keeps messages for a retention period whether or not they were read. Those three properties produce the capabilities people want: replay, because the offset can be reset to any point still retained; independent consumers, because each group has its own offsets; and ordering, because within a partition the order is the append order. They also produce the constraints. Partition count fixes the maximum parallelism of a consumer group, so choose it for the peak you expect in a year, and adding partitions later changes the key-to-partition mapping. Retention is a budget, not a default: it must be longer than the worst outage you intend to recover from, or a consumer that is down for a day returns to a gap it cannot detect. Compaction, which keeps the last value per key instead of a window of time, is right for a table-like topic and wrong for an event stream. The mistake it prevents is a topic that cannot be consumed faster than its partitions, and a replay that finds the messages expired. The listing sizes partitions and retention against the requirement.',
   'code': 'from dataclasses import dataclass\n\n\n@dataclass(frozen=True)\nclass Topic:\n    name: str\n    partitions: int\n    retention_hours: int\n\n    def max_parallel_consumers(self):\n        return self.partitions\n\n    def worst_recoverable_outage_hours(self):\n        return self.retention_hours\n\n\ndef size(peak_messages_per_second, per_consumer_per_second, target_recovery_hours):\n    partitions = -(-peak_messages_per_second // per_consumer_per_second)   # ceiling division\n    return Topic("orders", partitions=partitions, retention_hours=target_recovery_hours * 3)\n\n\norders = size(peak_messages_per_second=6000, per_consumer_per_second=1500,\n              target_recovery_hours=8)\nprint(orders)\nprint("consumers at peak:", orders.max_parallel_consumers())\nprint("a consumer down for 6h is recoverable:", 6 <= orders.worst_recoverable_outage_hours())\n\n# key to partition: the key decides ordering, and the count decides the ceiling\ndef partition_for(key, partitions):\n    return hash(key) % partitions\n\nkeys = ["o_4471", "o_4472", "o_4473", "o_4474"]\nprint("mapping:", {key: partition_for(key, orders.partitions) for key in keys})\n\n# retention as a budget: the backlog in messages against what is retained\nretained_messages = orders.retention_hours * 3600 * 6000\nbacklog_after_a_day_down = 24 * 3600 * 4000\nprint("retained:", retained_messages, "| backlog after a day:", backlog_after_a_day_down)\nprint("a day-long outage stays inside retention:", backlog_after_a_day_down < retained_messages)',
  },
  {
   'name': 'When not to use pub/sub',
   'body': 'Pub/sub is wrong when the caller needs an answer, because a broker gives you a receipt rather than a result: a request that must return a value, a price, an availability check, belongs in a request with a timeout. It is wrong for a single consumer that needs strict ordering and no fan-out, where a database table with a status column and a worker polling it is simpler and easier to operate, and gives you the retry and inspection tooling for free. It is wrong as a job queue for work that must run once at a specific time, which is a scheduler. And it is wrong when nobody will own the consumers, because a topic with no alerting is a place where messages go to be lost politely. The honest trade is that pub/sub buys decoupling with operational surface: partitions, offsets, lag, dead letters, schema versions and a broker to run. If you do not need the decoupling, you have taken on the surface for nothing. The mistake it prevents is the two-service system with a Kafka cluster, a schema registry and a lag dashboard for one event a minute that a table and a cron would have handled. The listing scores a requirement against the alternatives.',
   'code': 'REQUIREMENTS = {\n    "needs_an_answer": True,\n    "consumers": 1,\n    "must_run_at_a_time": False,\n    "every_consumer_needs_every_message": False,\n    "has_an_owner_for_lag_and_dead_letters": True,\n}\n\n\ndef decide(r):\n    if r["needs_an_answer"]:\n        return "synchronous request with a timeout", "a broker returns a receipt, not a result"\n    if r["must_run_at_a_time"]:\n        return "scheduler", "pub/sub delivers when it can, not when you asked"\n    if r["consumers"] == 1 and not r["every_consumer_needs_every_message"]:\n        return "table with a status column and a worker", "one consumer, no fan-out, free retry tooling"\n    if not r["has_an_owner_for_lag_and_dead_letters"]:\n        return "do not add a broker yet", "no owner means messages are lost politely"\n    return "pub/sub", "fan-out with an owner for the operational surface"\n\n\nchoice, why = decide(REQUIREMENTS)\nprint(choice, "-", why)\n\nfor case in (\n    {"needs_an_answer": True, "consumers": 5, "must_run_at_a_time": False,\n     "every_consumer_needs_every_message": True, "has_an_owner_for_lag_and_dead_letters": True},\n    {"needs_an_answer": False, "consumers": 1, "must_run_at_a_time": False,\n     "every_consumer_needs_every_message": False, "has_an_owner_for_lag_and_dead_letters": True},\n    {"needs_an_answer": False, "consumers": 4, "must_run_at_a_time": False,\n     "every_consumer_needs_every_message": True, "has_an_owner_for_lag_and_dead_letters": False},\n):\n    print(decide(case)[0])',
  },
  {
   'name': 'Schemas and contracts: the message is an API',
   'body': 'A topic is an interface between teams, so its payload needs the same discipline as an HTTP endpoint: a schema, a version, and a rule for what a change is allowed to do. The compatible moves are additive, a new optional field, a new event type, a field that was always present but now has a meaning. The incompatible ones are removing a field, renaming one, changing a type, making an optional field required, and narrowing an enum, and each of them breaks a consumer that deployed last month and will not deploy again this quarter. Two practices keep it honest: a schema registry that rejects an incompatible change at publish time, where the fix is cheap, and an envelope on every message with the event id, type, version and timestamp, so a consumer can route, deduplicate and refuse a version it does not know. Never put a raw internal object in a message: the consumer now depends on your database shape. The mistake it prevents is the renamed field that reaches a consumer as null in production, discovered by the team that owns the downstream report a week later. The listing validates the envelope and refuses an incompatible change.',
   'code': 'import json\nfrom datetime import datetime, timezone\n\nREQUIRED = {"id", "type", "version", "occurred_at", "payload"}\nKNOWN_TYPES = {"order.placed", "order.paid", "order.refunded"}\n\n\ndef envelope(event_type, payload, version=1):\n    return {\n        "id": "evt-8841",\n        "type": event_type,\n        "version": version,\n        "occurred_at": datetime.now(timezone.utc).isoformat(),\n        "payload": payload,\n    }\n\n\ndef validate(message):\n    problems = []\n    missing = REQUIRED - message.keys()\n    if missing:\n        problems.append(f"missing {sorted(missing)}")\n    if message.get("type") not in KNOWN_TYPES:\n        problems.append(f"unknown type {message.get(\'type\')!r}")\n    if not isinstance(message.get("version"), int):\n        problems.append("version must be an integer")\n    return problems\n\n\ndef compatible(old_schema, new_schema):\n    """Additive only: no removed field, no type change, no new required field."""\n    changes = []\n    for field, kind in old_schema.items():\n        if field not in new_schema:\n            changes.append(f"removed {field}")\n        elif new_schema[field] != kind:\n            changes.append(f"changed type of {field}")\n    for field in new_schema.keys() - old_schema.keys():\n        changes.append(f"added optional {field}")     # allowed, but report it\n    return changes\n\n\ngood = envelope("order.placed", {"order_id": "o_4471", "cents": 4990})\nprint("valid:", validate(good) or "ok")\nprint("bad:", validate({"type": "order.lost", "payload": {}}))\nprint(json.dumps(good, sort_keys=True))\n\nOLD = {"order_id": "string", "cents": "integer"}\nNEW_OK = {"order_id": "string", "cents": "integer", "currency": "string"}\nNEW_BAD = {"order_id": "string", "cents": "string"}\nprint("compatible change:", compatible(OLD, NEW_OK))\nprint("breaking change:", compatible(OLD, NEW_BAD))',
  },
  {
   'name': 'Consumer lag: the one number that tells you the truth',
   'body': 'Lag is the distance between the last message produced and the last one a consumer group has committed, and it is the only metric that answers whether the system is keeping up. A rising lag means the consumer is slower than the producer, which is a capacity problem; a flat lag that is high means the consumer is keeping pace but is far behind, which is a replay or a stuck partition; a lag that oscillates with traffic is healthy. Measure it per partition, because an average hides the one partition that is stuck, and measure the rate of change as well as the level: lag growing at ten messages a second will hit retention in an hour, and that is the alert. Convert it to time, lag divided by the produce rate, because ten thousand messages is ten seconds at peak and four hours at midnight. And watch the commit itself: a consumer that processes but does not commit will look fine and lose everything on restart. The mistake it prevents is the dashboard that shows a healthy consumer while one partition is an hour behind and the others are caught up. The listing computes lag, its trend and the time to retention.',
   'code': 'from dataclasses import dataclass\n\n\n@dataclass\nclass Partition:\n    name: str\n    produced: int\n    committed: int\n    retention_messages: int\n\n    @property\n    def lag(self):\n        return self.produced - self.committed\n\n    def time_to_retention(self, produce_per_second, consume_per_second):\n        net = produce_per_second - consume_per_second\n        if net <= 0:\n            return None                       # catching up: retention is not at risk\n        return (self.retention_messages - self.lag) / net\n\n\npartitions = [\n    Partition("orders-0", produced=120_000, committed=118_000, retention_messages=500_000),\n    Partition("orders-1", produced=118_000, committed=90_000, retention_messages=500_000),\n    Partition("orders-2", produced=121_000, committed=120_800, retention_messages=500_000),\n]\n\nfor part in partitions:\n    seconds = part.time_to_retention(produce_per_second=400, consume_per_second=350)\n    print(f"{part.name} lag={part.lag:6d} "\n          f"time_to_retention={\'never\' if seconds is None else f\'{seconds / 60:.0f} min\'}")\n\nworst = max(partitions, key=lambda part: part.lag)\naverage = sum(part.lag for part in partitions) / len(partitions)\nprint("worst partition:", worst.name, "| average lag:", int(average))\n\n# the trend matters more than the level: a growing lag is the alert\nsamples = [9000, 14000, 21000, 30500]\ngrowth_per_interval = [b - a for a, b in zip(samples, samples[1:])]\nprint("lag samples:", samples, "| growth:", growth_per_interval)\nprint("growing:", all(g > 0 for g in growth_per_interval))',
  },
  {
   'name': 'Dead letters, retries and the poison message',
   'body': 'A consumer that retries forever on a message it cannot process stops its partition, and everything behind it waits: one malformed event becomes an outage of a whole key range. The pattern that works is a bounded retry with backoff, then a dead letter topic carrying the original message, the error and the attempt count, and the partition moves on. The dead letter needs an owner, an alert and a replay path, or it is a bin nobody reads and the data loss is silent. Distinguish the two kinds of failure first: a transient one, a timeout or a lock, deserves a retry; a permanent one, a schema violation or a missing row, fails identically every time and belongs in the dead letter at once. Retry in a separate topic with a delay rather than by sleeping in the consumer, because a sleeping consumer holds the partition for everyone. And make the handler idempotent, since a retry after a partial success is a duplicate. The mistake it prevents is the partition that stops at 3am on one bad event and the two hundred thousand messages behind it that nobody processes until the morning. The listing has the classification, the bounded retry and the dead letter with its metadata.',
   'code': 'import json\nimport time\nfrom dataclasses import dataclass, field\n\n\nclass TransientError(Exception):\n    """Retry: a timeout, a lock, a dependency that will come back."""\n\n\nclass PermanentError(Exception):\n    """Do not retry: the message will fail the same way forever."""\n\n\n@dataclass\nclass DeadLetter:\n    message: dict\n    error: str\n    attempts: int\n    at: float = field(default_factory=time.time)\n\n\ndef handle(message):\n    if message.get("payload") is None:\n        raise PermanentError("payload is required")\n    if message.get("flaky"):\n        raise TransientError("dependency timed out")\n    return f"processed {message[\'id\']}"\n\n\ndef consume(message, max_attempts=3):\n    for attempt in range(1, max_attempts + 1):\n        try:\n            return {"status": "done", "result": handle(message), "attempts": attempt}\n        except PermanentError as error:\n            # no point retrying: straight to the dead letter, and the partition moves on\n            return {"status": "dead", "letter": DeadLetter(message, str(error), attempt)}\n        except TransientError as error:\n            if attempt == max_attempts:\n                return {"status": "dead", "letter": DeadLetter(message, str(error), attempt)}\n            time.sleep(0.001 * 2 ** attempt)          # bounded backoff\n\nmessages = [\n    {"id": "evt-1", "payload": {"cents": 4990}},\n    {"id": "evt-2", "payload": None},\n    {"id": "evt-3", "payload": {"cents": 100}, "flaky": True},\n    {"id": "evt-4", "payload": {"cents": 200}},\n]\n\ndead = []\nfor message in messages:\n    result = consume(message)\n    if result["status"] == "dead":\n        dead.append(result["letter"])\n    print(message["id"], result["status"], result.get("attempts"))\n\nprint("dead letters:", [(d.message["id"], d.error, d.attempts) for d in dead])\nprint("partition kept moving:", len(dead) == 2)',
  },
 ],
 'worked': [
  {
   'title': 'The order that was charged twice',
   'problem': 'A checkout publishes an order placed event and a payment service charges the card. A broker redelivery after a consumer restart charges a customer twice. The support team finds out from the customer, and the finance reconciliation finds four more.',
   'steps': [
    {
     'text': 'Confirm the shape, which is a duplicate rather than a distinct order.',
     'code': 'select order_id, count(*) from payments group by 1 having count(*) > 1;\n-- 5 orders, each with two charges 90 seconds apart',
     'lang': 'sql',
    },
    {
     'text': 'Read the consumer, and find the read-before-write that races.',
     'code': 'if not payments.exists(order_id):      # two consumers both pass this\n    payments.charge(order_id)',
     'lang': 'python',
    },
    {
     'text': 'Make the effect idempotent with a uniqueness constraint, in the same transaction as the write.',
     'code': 'with db.transaction():\n    db.execute("insert into processed (key) values (?)", [msg.id])   # raises if seen\n    charge_card(order_id)\n# a redelivery hits the constraint, the transaction rolls back, nothing charged',
     'lang': 'python',
    },
    {
     'text': 'Set the producer\'s idempotency key, so the duplicate is detectable rather than merely tolerated.',
     'code': 'producer.send("orders", key=order.id,\n              headers={"idempotency_key": f"charge-{order.id}"}, value=payload)',
     'lang': 'python',
    },
    {
     'text': 'Refund the duplicates and check the mechanism is the only cause.',
     'code': '-- refund the 5 duplicate charges, then run a week with zero duplicates',
     'lang': 'sql',
    },
   ],
   'final': 'A uniqueness constraint inside the transaction, an idempotency key from the producer, and a refund for the five customers who found it first.',
  },
  {
   'title': 'The consumer that fell behind and started losing messages',
   'problem': 'An analytics consumer falls behind during a sale. The topic retains three days, the consumer\'s lag grows past that, and the oldest messages are deleted before it reads them. Nothing errors, and the numbers are simply missing for two hours.',
   'steps': [
    {
     'text': 'Measure lag in time rather than in messages, because retention is in time.',
     'code': '# lag 41,200,000 messages, throughput 900/s\n# 41.2M / 900 = 12.7 hours behind; retention is 3 days -> not yet losing\n# two days later: 60 hours behind -> losing',
     'lang': 'bash',
    },
    {
     'text': 'Alert on lag against retention, which is the only threshold that predicts loss.',
     'code': 'consumer_lag_seconds / retention_seconds > 0.8    # page before loss, not after',
     'lang': 'yaml',
    },
    {
     'text': 'Raise throughput first: the consumer was doing one message per transaction.',
     'code': '# before: 900 msg/s, one commit each\n# after:  batch of 500, one commit per batch -> 11,000 msg/s',
     'lang': 'python',
    },
    {
     'text': 'Scale the consumer group, which means the partitions must allow it.',
     'code': '# 12 partitions, 4 consumers -> 8 consumers is possible, 16 is not\n# adding consumers beyond the partition count does nothing',
     'lang': 'bash',
    },
    {
     'text': 'Accept the gap and backfill it, because a lag that exceeded retention is data loss, not a delay.',
     'code': '# replay from the source for the missing window, into the same table\n# then reconcile the count for the two hours against the source',
     'lang': 'bash',
    },
   ],
   'final': 'Lag measured in time against retention, a batched consumer eleven times faster, a consumer group scaled to the partition count, and an honest backfill for the window that was lost.',
  },
  {
   'title': 'The email that the invoice service sent',
   'problem': 'A team puts an SQS queue in front of four consumers so each gets the order event. In practice the invoice service sends the confirmation email, the warehouse writes the analytics row, and behaviour changes daily. Every consumer is correct in isolation.',
   'steps': [
    {
     'text': 'Recognise the symptom, which is the textbook one: a queue used where a topic was needed.',
     'code': '# SQS: one message, one consumer. four consumers share the work.\n# each message is delivered once, to whichever consumer polls first',
     'lang': 'bash',
    },
    {
     'text': 'Switch to a topic with one queue per consumer, so every consumer gets every message.',
     'code': 'aws sns create-topic --name orders\nfor q in email invoice warehouse analytics; do\n  aws sqs create-queue --queue-name "$q"\n  aws sns subscribe --topic-arn $TOPIC --protocol sqs --notification-endpoint "$q"\ndone',
     'lang': 'bash',
    },
    {
     'text': 'Give each queue its own retry policy and dead letter queue, because the consumers fail differently.',
     'code': '# email: 3 retries, DLQ after 5 minutes\n# warehouse: 10 retries, DLQ after an hour, it is a flaky API',
     'lang': 'yaml',
    },
    {
     'text': 'Add a schema to the message, so a consumer cannot be surprised by a field it did not expect.',
     'code': '{"type": "order.placed", "version": 1,\n "payload": {"order_id": "o_4471", "amount": 4500, "currency": "INR", "lines": []}}',
     'lang': 'json',
    },
    {
     'text': 'Verify by publishing one event and counting four deliveries, one per consumer.',
     'code': '# publish one test event, then check each queue\'s received count is 1',
     'lang': 'bash',
    },
   ],
   'final': 'A queue replaced with a topic and four subscriptions, per consumer retry policies, and a schema on the message so the contract is explicit.',
  },
  {
   'title': 'The hot key that capped throughput',
   'problem': 'A topic is partitioned by customer id for ordering. One enterprise customer accounts for 40 percent of traffic. That customer\'s partition is saturated, its consumer is permanently behind, and adding partitions does not help because the key always hashes to the same one.',
   'steps': [
    {
     'text': 'Confirm the distribution, which is a query over the keys rather than a guess.',
     'code': 'select key, count(*) c from orders_stream group by 1 order by c desc limit 3;\n-- acme-corp  4,100,000\n-- (next)        90,000',
     'lang': 'sql',
    },
    {
     'text': 'Decide what ordering that key actually needs, which is usually per entity rather than per customer.',
     'code': '# does acme-corp need global order, or order per order id?\n# per order id: key = order_id, and the hot customer spreads across partitions',
     'lang': 'bash',
    },
    {
     'text': 'If global order is genuinely required, split the key deliberately and merge downstream.',
     'code': 'key = f"{customer_id}:{order_id % 8}"     # 8 sub streams\n# and the consumer re-sequences per customer where it matters',
     'lang': 'python',
    },
    {
     'text': 'Re-measure the partition skew after the change.',
     'code': '# max partition share: 41% -> 6%\n# consumer lag p99: 40 min -> 30 s',
     'lang': 'bash',
    },
   ],
   'final': 'A hot key found in the key distribution, the ordering requirement narrowed to what it actually was, and partition skew down from 41 percent to 6.',
  },
 ],
 'mistakes': [
  {
   'title': 'Using a queue where a topic was needed',
   'wrong': '# one SQS queue, four consumers, each expecting every message',
   'right': '# one SNS topic, four queues, one subscription each',
   'why': 'A queue delivers each message to one consumer, so four consumers share the work rather than each receiving a copy, and which one gets a given message is whichever polls first. The result is behaviour that changes daily and is impossible to reproduce. You find it as an invoice service sending emails. Decide first whether every consumer needs every message, and choose topic or queue on that answer rather than on which service you already have.',
  },
  {
   'title': 'A consumer that checks before it writes',
   'wrong': 'if not exists(order_id): charge(order_id)',
   'right': 'with db.transaction():\n    insert into processed (key) values (?)   # unique constraint does the work\n    charge(order_id)',
   'why': 'Redelivery is normal in an at least once broker, and a read before write has a window where two consumers both see nothing and both charge. It passes every test with one consumer and fails the first time two run, which is when it scales. You find it as a duplicate charge or a duplicate email after a restart. Make the effect idempotent with a uniqueness constraint inside the same transaction as the effect, and never with a separate check.',
  },
  {
   'title': 'Alerting on lag in messages',
   'wrong': 'consumer_lag_messages > 10000',
   'right': 'consumer_lag_seconds / retention_seconds > 0.8',
   'why': 'Messages are not the unit that loses data, retention is. A lag of ten thousand messages is nothing at eleven thousand per second and is a day at a hundred per second, and the number that predicts loss is how far behind the consumer is in time compared with how long the broker keeps messages. You find it as a gap in the data with no alert having fired. Alert on the ratio of lag to retention, and keep the messages number as a diagnostic.',
  },
  {
   'title': 'No dead letter queue',
   'wrong': '# retry forever, because the message must be processed',
   'right': '# bounded retries, then a dead letter queue with the payload kept',
   'why': 'One message the consumer cannot parse blocks its partition and every message behind it, so a single bad payload stops a whole stream and the retry loop hides it as a slow consumer. You find it as a lag that grows while the consumer is busy and healthy. Bound the retries, route the message to a dead letter queue with its payload, alert on the queue depth, and replay after the fix.',
  },
  {
   'title': 'No schema on the message',
   'wrong': '{"order": 8821, "amt": 4500}',
   'right': '{"type": "order.placed", "version": 1, "payload": {"order_id": "o_4471", "amount": 4500, "currency": "INR"}}',
   'why': 'A topic with an unstructured payload is a public API with no contract, and a producer can change a field name without knowing who reads it, because it does not know who reads it. The break appears in a consumer that nobody remembered, days later. You find it as a consumer that starts receiving nulls after an unrelated release. Put a type and a version in every message, keep changes additive, and treat the schema as the contract it is.',
  },
  {
   'title': 'A consumer that reads, decides, then writes',
   'wrong': 'if not store.exists(key):\n    store.insert(key, value)      # two consumers both pass the check',
   'right': 'insert into processed (idempotency_key) values (%s) on conflict do nothing returning id;\n-- no row returned means another consumer already did it',
   'why': 'At-least-once delivery means the same message arrives twice, and a check followed by a write is a race with a gap between the two. The database\'s unique constraint is the only arbiter that holds under concurrency, so make the insert the claim and treat a conflict as already done.',
  },
  {
   'title': 'Alerting on lag in messages instead of time',
   'wrong': 'alert if lag > 10000',
   'right': 'alert if (lag / observed_throughput) > 300 seconds, per partition',
   'why': 'Ten thousand messages is ten seconds for one consumer and three hours for another, so a fixed threshold either pages you constantly or never fires. Convert lag to time to catch up using the observed rate, and evaluate it per partition, because the average hides the partition that is actually stuck.',
  },
  {
   'title': 'Retrying a poison message forever',
   'wrong': 'while True:\n    try:\n        handle(msg); break\n    except Exception:\n        continue',
   'right': 'retry with backoff up to a limit, then publish to the dead letter topic with the error and the attempt count',
   'why': 'A handler that never gives up blocks its partition, so one bad message stops every order behind it and the lag alert fires for a reason nobody can see. Bounded retries plus a dead letter keep the partition moving and turn the failure into something a person can inspect and replay.',
  },
 ],
 'interview': [
  {
   'q': 'What does pub/sub actually decouple?',
   'a': 'The publisher from the subscribers: it does not know how many there are, where they run, or what they do with the message. That is what lets a new consumer be added without touching the publisher, and what lets a slow consumer stop slowing the request that produced the event. What it does not decouple is the data contract. The message shape is an interface, and a producer that changes it breaks consumers it has never heard of, so the schema has to be versioned and treated as an API.',
  },
  {
   'q': 'Topic or queue: how do you decide?',
   'a': 'Two questions. Does every consumer need every message, or does the work need spreading across workers? And does a consumer need to look back, or only forward? Every consumer needs every message means a topic with a subscription each. Work needs spreading means a queue with competing consumers. Looking back means a log with retention and offsets, which is what makes replay and a rebuilt consumer possible. Most production systems use both: a topic for the fact, and a queue behind each consumer for its work.',
  },
  {
   'q': 'What delivery guarantee can you actually get, and what do you do about it?',
   'a': 'Assume at least once. At most once loses messages on failure, and exactly once is a claim about a specific broker, consumer and sink combination, usually implemented as an idempotent or transactional write rather than as the absence of duplicates. So the design assumption is duplicates are normal: every consumer has an idempotency key from the producer and a uniqueness constraint in the same transaction as its effect. That is a property of the code, and it works with any broker, which is why I prefer it to relying on a broker\'s exactly once mode.',
  },
  {
   'q': 'How do you get ordering?',
   'a': 'By choosing a key, because a broker orders within a partition and not across a topic. Every message for one entity goes to one partition, so one consumer processes them in order. That choice also sets the parallelism ceiling: one key means one partition and one consumer, and a hot key is a throughput cap that adding partitions does not fix. So the question is what the ordering requirement actually is, per customer or per order, and usually narrowing it to the entity that matters spreads the hot key across partitions without losing the order anyone needed.',
  },
  {
   'q': 'A consumer is falling behind. What do you do?',
   'a': 'First convert the lag to time and compare it with retention, because that ratio tells you whether you are slow or losing data. Then raise throughput: batch the consumer, commit once per batch rather than per message, and remove the per message round trips that dominate. Then scale the consumer group, which only works up to the partition count. If the lag already exceeded retention, the gap is data loss and needs a backfill from the source rather than a faster consumer. And the alert afterwards is on lag against retention, not on a message count.',
  },
  {
   'q': 'What is a poison message and how do you handle it?',
   'a': 'A message the consumer cannot process, which it will therefore retry forever, blocking its partition and everything behind it. The handler is bounded retries with a dead letter queue that keeps the payload, an alert on the dead letter depth, and a replay path after the fix. The reason it matters is that it presents as a slow consumer, so without a dead letter queue the diagnosis is a long detour. And the payload matters: a dead letter queue with only the message id is a message you cannot replay.',
  },
  {
   'q': 'How do you make a consumer replayable?',
   'a': 'By making it a function of the message and nothing else, with its effects idempotent, so reading the same messages again produces the same state. Then the mechanics are a stored offset per consumer group, retention long enough to cover the replay you might need, and a way to reset the offsets to a timestamp. The design constraint is that the consumer must not depend on wall clock time or on state that is not in the message, because a replay will not reproduce either.',
  },
  {
   'q': 'What happens when the broker is unavailable?',
   'a': 'Every producer blocks or buffers, and that is a decision to make in advance rather than during the outage. Fail fast means the producer returns an error and the user sees it, which is honest and keeps the system consistent. Spool to disk means the producer keeps accepting work and retries, which keeps the user happy and risks a long recovery and duplicate sends. Either is defensible, and the worst outcome is the default, which is usually a producer that blocks a request thread until a timeout nobody tuned.',
  },
  {
   'q': 'Would you use pub/sub for a request that needs an answer?',
   'a': 'No. A broker gives the publisher a receipt, not a result, so a caller that needs an answer either polls for one or gets a callback, and both are more complex than a request. Pub/sub earns its place when the publisher genuinely does not need to know the outcome: a notification, an analytics event, a downstream projection. When the caller needs the result, use a request, and reserve the broker for the side effects that can happen afterwards.',
  },
  {
   'q': 'Design the event backbone for an e-commerce platform.',
   'a': 'One topic per domain fact, keyed by the entity that needs ordering, with a schema and a version in every message. Checkout publishes order placed and returns; the consumers are a topic with a subscription per consumer for the fan-out facts, and each subscription has its own queue, retry policy and dead letter queue. Payment is the exception: it needs a result, so it is a synchronous call inside checkout, not a message. Every consumer is idempotent with an idempotency key and a uniqueness constraint, because delivery is at least once. Retention is long enough to rebuild a projection, which sets the disk bill, and the alert that matters is consumer lag as a fraction of retention. Then the operational pieces: a schema registry so a producer cannot ship an incompatible change, dead letter queues with payloads, and a documented replay procedure per consumer.',
  },
  {
   'q': 'Why does a topic need a schema?',
   'a': 'Because it is an interface between teams that deploy independently: without a schema, the first a consumer hears about a renamed field is a null in production. A schema with a version lets you make additive changes safely and rejects a breaking one at produce time, where the fix is cheap, and a registry enforces it for everyone rather than by convention.',
  },
  {
   'q': 'What is the difference between a dead letter queue and a retry topic?',
   'a': 'A retry topic is for transient failures and is meant to be consumed again after a delay; a dead letter queue is for messages that will never succeed as they are, and it exists to be inspected and replayed after a fix. Keep both, bound the retries, and give the dead letter queue an owner and an alert, or it becomes a silent bin nobody reads.',
  },
 ],
 'practice': [
  {
   'task': 'Build a topic with two independent consumers and prove each gets every message.',
   'good': 'One topic and two subscriptions, each with its own consumer and offset. A published test event counted once in each consumer\'s output. And the contrast recorded: the same setup with a queue delivers the message to one consumer only, which is the mistake this exercise exists to make visible.',
  },
  {
   'task': 'Make a consumer idempotent and prove it with a deliberate redelivery.',
   'good': 'An idempotency key set by the producer, and a uniqueness constraint inserted in the same transaction as the effect. A test that delivers the same message twice and asserts one effect, not two. And the failing version kept as a comment or a test, so the read-before-write race is documented rather than repeated.',
  },
  {
   'task': 'Instrument a consumer so a stall and a backlog are both visible.',
   'good': 'Consumer lag in seconds alongside retention, with an alert at 80 percent of retention. A throughput number, so a slow consumer is distinguishable from a burst. Dead letter queue depth with an alert. And a replay procedure that has been run once, with its duration recorded.',
  },
 ],
 'next': [
  [
   'Apache Kafka documentation: topics, partitions, consumer groups and offsets',
   'https://kafka.apache.org/documentation/#intro_concepts_and_terms',
  ],
  [
   'AWS: SNS topics, SQS queues and the fan-out pattern',
   'https://docs.aws.amazon.com/sns/latest/dg/welcome.html',
  ],
  [
   'Google Cloud Pub/Sub documentation: delivery guarantees and ordering',
   'https://cloud.google.com/pubsub/docs/overview',
  ],
  [
   'Confluent: designing events, schemas and compatibility',
   'https://developer.confluent.io/courses/event-design/intro/',
  ],
 ],
}

VIDEOS = {
 'The publish subscribe model: a broker between producers and consumers': {
  'id': 'FMhbR_kQeHw',
  'title': 'What is the Publisher Subscriber Model?',
  'channel': 'Gaurav Sen',
  'length': '11:24',
  'views': '414,596',
  'why': 'The clearest explanation of the model itself: a broker between producers and consumers, and what that decoupling buys. Over four hundred thousand views, and it is the right first watch before any broker specific material.',
 },
 'Topics, subscriptions and fan-out': {
  'id': 'O1PgqUqZKTA',
  'title': 'Publish-Subscribe Architecture (Explained by Example)',
  'channel': 'Hussein Nasser',
  'length': '30:02',
  'views': '132,509',
  'why': 'Thirty minutes on fan-out with real broker behaviour, including the difference between a topic and a queue and why it matters. The most substantial treatment here of what a subscription actually is.',
 },
 'Pub/sub against a queue: the two questions that decide': {
  'id': 'XvnppkWqJbs',
  'title': 'Message Queues vs Pub/Sub | System Design',
  'channel': 'System Design School',
  'length': '8:40',
  'views': '30,082',
  'why': 'Eight minutes that put the two side by side with the decision criteria, which is exactly this concept. Short enough to watch before choosing, and it does not blur the two.',
 },
 'Delivery guarantees: at most once, at least once, effectively once': {
  'id': '1ISRd0bS714',
  'title': 'Message Queues in System Design Interviews w/ Meta Staff Engineer',
  'channel': 'Hello Interview',
  'length': '26:46',
  'views': '300,114',
  'why': 'A working engineer going through delivery semantics, idempotency and consumer groups in the context of a real design question. The most useful long treatment here of guarantees, and it is grounded in what actually breaks.',
 },
 'Ordering, duplicates and idempotent consumers': {
  'id': 'GQzXLhB7f2Q',
  'title': 'Message Queues For System Design: Queue vs Stream vs Event Bus',
  'channel': 'System Design Lab',
  'length': '34:10',
  'views': '2,259',
  'why': 'Goes through the three shapes and where ordering comes from in each, which is the part of this concept that decides the design. A small channel at two thousand views, and the queue versus stream versus bus distinction is the clearest here.',
 },
 'Failure modes: the slow consumer, the poison message, the broker': {
  'id': 'Vi2So7Bv2mY',
  'title': 'Publish-Subscribe Pattern Explained | One Service Down ≠ the Whole Store Down',
  'channel': 'Stories from Production',
  'length': '7:00',
  'views': '7,105',
  'why': 'Seven minutes framed around failure isolation, which is the honest reason to adopt pub/sub and the source of its own failure modes. A small channel, and the production framing is why it is here.',
 },
 'Designing a broker: partitions, offsets and retention': {
  'id': 'e2iK8pUP9Vs',
  'title': 'Distributed Message Broker Design Deep Dive with Google SWE! | Systems Design Interview',
  'channel': 'Jordan has no life',
  'length': '19:19',
  'views': '15,697',
  'why': 'Designs a broker from the inside: partitions, offsets, replication and retention, which is what makes the guarantees make sense. Nineteen minutes, and it is the most concrete explanation of the mechanics here.',
 },
 'When not to use pub/sub': {
  'id': 'DXTHb9TqJOs',
  'title': 'Publish-Subscribe Pattern vs Message Queues vs Request Response (Detailed Discussions with Examples)',
  'channel': 'Hussein Nasser',
  'length': '44:03',
  'views': '72,787',
  'why': 'Compares pub/sub with a request, which is the comparison that decides when a broker is the wrong tool. Forty four minutes, and the request response section is the part this concept needs.',
 },
}

DIAGRAMS = {
 'concept': {
  'The publish subscribe model: a broker between producers and consumers': {
   'svg': '<svg viewBox="0 0 360 552" role="img" aria-label="Publisher"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Publisher</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">states a fact once and does not wait</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the publisher also awaits a result, and the</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">broker is a slow request</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Topic</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the fact, with a key that decides ordering</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: no key, so ordering is arbitrary and</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">duplicates arrive in any order</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Broker</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">stores and delivers, and is the only shared</text><text x="16" y="247" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">dependency</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the broker is down and every producer blocks</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">on a default timeout</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Subscriptions</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">one per consumer, each with its own offset</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: one queue for four consumers, so each</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">message reaches only one of them</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Consumer</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">processes at its own pace, idempotently</text><line x1="24" y1="450" x2="24" y2="466" stroke="#17130F" stroke-width="1.2"/><path d="M24 467 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="462" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: a redelivery is processed twice and the</text><text x="36" y="473" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">effect happens twice</text><rect x="6" y="494" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="516" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Observability</text><text x="16" y="530" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">lag, throughput, dead letters, per consumer group</text></svg>',
   'caption': 'The path of one fact through a broker, and the six places it stops being reliable.',
   'steps': [
    {
     'box': 'Publisher',
     'does': 'writes a fact and returns, which is the decoupling the pattern exists for',
     'sends': 'a message on a topic with a key and an idempotency header',
     'breaks': 'when the publisher also waits for a result, the broker is a slower and less reliable function call, and a request would have been the right shape',
    },
    {
     'box': 'Topic',
     'does': 'names the fact, and the key decides which partition it lands in',
     'sends': 'a partitioned, retained log',
     'breaks': 'with no key the messages round robin, so two events for the same order can be processed in either order and the last one wins at random',
    },
    {
     'box': 'Broker',
     'does': 'holds messages until delivered or expired, and is the only shared dependency',
     'sends': 'partitions, offsets and a retention policy',
     'breaks': 'an unavailable broker blocks every producer, and the default behaviour is a request thread waiting on a timeout nobody tuned',
    },
    {
     'box': 'Subscriptions',
     'does': 'give each consumer an independent copy and its own position',
     'sends': 'one subscription and offset per consumer group',
     'breaks': 'a single queue shared by four consumers delivers each message to exactly one of them, and the resulting behaviour changes daily',
    },
    {
     'box': 'Consumer',
     'does': 'processes at its own pace, which is why a slow consumer no longer slows the producer',
     'sends': 'effects applied to a database, with a committed offset',
     'breaks': 'an at least once broker redelivers after any failure, so a consumer without an idempotency key performs the effect twice',
    },
    {
     'box': 'Observability',
     'does': 'is what replaces the publisher\'s knowledge of whether anything happened',
     'sends': 'lag in seconds against retention, throughput, dead letter depth',
     'breaks': 'lag that exceeds retention means the broker deleted messages that were never read, and the symptom is missing data with no error',
    },
   ],
  },
  'Delivery guarantees: at most once, at least once, effectively once': {
   'svg': '<svg viewBox="0 0 360 552" role="img" aria-label="Produce"><rect x="6" y="4" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="26" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Produce</text><text x="16" y="40" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the message is written to a partition</text><line x1="24" y1="58" x2="24" y2="74" stroke="#17130F" stroke-width="1.2"/><path d="M24 75 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="70" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the write is acknowledged locally and lost</text><text x="36" y="81" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">on a broker failover</text><rect x="6" y="102" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="124" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Deliver</text><text x="16" y="138" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the consumer receives the message</text><line x1="24" y1="156" x2="24" y2="172" stroke="#17130F" stroke-width="1.2"/><path d="M24 173 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="168" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: delivery happens and the acknowledgement is</text><text x="36" y="179" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">lost, so it is delivered again</text><rect x="6" y="200" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="222" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Process</text><text x="16" y="236" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the effect is applied</text><line x1="24" y1="254" x2="24" y2="270" stroke="#17130F" stroke-width="1.2"/><path d="M24 271 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="266" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the effect happens twice because nothing</text><text x="36" y="277" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">claimed the message</text><rect x="6" y="298" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="320" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Claim</text><text x="16" y="334" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">a uniqueness constraint records the message as done</text><line x1="24" y1="352" x2="24" y2="368" stroke="#17130F" stroke-width="1.2"/><path d="M24 369 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="364" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the claim is in a separate transaction, so</text><text x="36" y="375" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">the effect and the claim can disagree</text><rect x="6" y="396" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="418" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Commit</text><text x="16" y="432" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the offset advances, so the message is not</text><text x="16" y="443" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">redelivered</text><line x1="24" y1="450" x2="24" y2="466" stroke="#17130F" stroke-width="1.2"/><path d="M24 467 l-4 -7 h8 z" fill="#17130F"/><text x="36" y="462" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">fails here: the offset commits before the effect, so a</text><text x="36" y="473" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#9A3B22">crash loses the message</text><rect x="6" y="494" width="348" height="54" rx="3" fill="#FBF7EE" stroke="#2B241D" stroke-width="1"/><text x="16" y="516" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="12" font-weight="600" fill="#17130F">Replay</text><text x="16" y="530" font-family:\'IBM Plex Mono\',ui-monospace,monospace font-size="9.5" fill="#5C5147">the same messages read again after a fix</text></svg>',
   'caption': 'Where duplicates and losses actually come from, and the two places a consumer controls them.',
   'steps': [
    {
     'box': 'Produce',
     'does': 'writes the message durably before acknowledging the publisher',
     'sends': 'a message in a partition, with a key',
     'breaks': 'an acknowledgement that does not mean durable lets a broker failover lose the message, and the publisher believes it was accepted',
    },
    {
     'box': 'Deliver',
     'does': 'hands the message to a consumer, which may or may not acknowledge it',
     'sends': 'a delivery attempt with an offset',
     'breaks': 'the classic failure is a delivery whose acknowledgement is lost, which produces a redelivery of a message that was already processed',
    },
    {
     'box': 'Process',
     'does': 'applies the effect, and is the only place a duplicate becomes visible',
     'sends': 'a row written, an email sent, a charge made',
     'breaks': 'with no claim, a redelivery applies the effect twice, and the second one is usually the one a customer notices',
    },
    {
     'box': 'Claim',
     'does': 'records the message as processed, in the same transaction as the effect',
     'sends': 'a uniqueness constraint on an idempotency key',
     'breaks': 'a claim in a separate transaction leaves a window where the effect succeeded and the claim did not, so a retry repeats the effect',
    },
    {
     'box': 'Commit',
     'does': 'advances the offset so the message is not delivered again',
     'sends': 'a committed offset per partition per group',
     'breaks': 'committing before the effect means a crash after the commit loses the message, which is the loss case that at least once is supposed to prevent',
    },
    {
     'box': 'Replay',
     'does': 're-reads history to rebuild a consumer or fix a bug',
     'sends': 'the same messages, processed again',
     'breaks': 'a consumer that reads the clock or external state is not replayable, and the rebuild produces a different answer from the original',
    },
   ],
  },
 },
}

COMPANY = [
 {
  'title': 'An order placed event with six consumers',
  'context': 'An e-commerce platform\'s checkout calls six services synchronously: email, invoice, warehouse, loyalty, analytics, fraud. Checkout latency is the sum of all six, a slow warehouse API makes checkout slow, and adding the seventh consumer means changing checkout. The team moves the side effects to a broker.',
  'flow': [
   {
    'step': 'Publish one fact from checkout and return, keeping only the calls that need a result synchronous',
    'code': '# synchronous and stays that way: payment authorisation (checkout needs the answer)\n# asynchronous: email, invoice, warehouse, loyalty, analytics, fraud review\nproducer.send("orders", key=order.id, headers={"idempotency_key": order.id},\n              value={"type": "order.placed", "version": 1, "payload": order.as_dict()})',
    'lang': 'python',
   },
   {
    'step': 'One topic, one subscription per consumer, so every consumer gets every order',
    'code': '# orders topic -> 6 subscriptions, each with its own consumer group and offset\n# not one queue: that would deliver each order to exactly one consumer',
    'lang': 'bash',
   },
   {
    'step': 'Give each consumer its own retry policy and dead letter queue, because they fail differently',
    'code': '# email: 3 attempts, DLQ after 5 min\n# warehouse: 10 attempts, DLQ after 1 hour (a flaky third party API)\n# analytics: 3 attempts, DLQ after 10 min',
    'lang': 'yaml',
   },
   {
    'step': 'Make every consumer idempotent, because delivery is at least once',
    'code': 'with db.transaction():\n    db.execute("insert into processed (key) values (?)", [msg.idempotency_key])\n    send_email(order)',
    'lang': 'python',
   },
   {
    'step': 'Alert on lag against retention and on dead letter depth, which are the two ways this fails quietly',
    'code': 'consumer_lag_seconds / retention_seconds > 0.8\ndlq_depth > 0 for 15m',
    'lang': 'yaml',
   },
  ],
  'failures': [
   {
    'what': 'Checkout latency improved, and customers started receiving two confirmation emails',
    'why': 'The email consumer restarted during a deploy, the broker redelivered the batch, and the consumer\'s handler was a plain send with no idempotency. The synchronous version had hidden this because a call could not be delivered twice.',
    'fix': 'An idempotency key from checkout and a uniqueness constraint in the same transaction as the send. A deliberate redelivery test in CI, which now fails if the effect happens twice.',
   },
   {
    'what': 'The warehouse stopped receiving orders for two hours and nothing alerted',
    'why': 'The consumer hit a message it could not parse, retried it forever, and blocked its partition. Lag grew, but the only alert was on the consumer process being down, and the process was up and busy.',
    'fix': 'Bounded retries with a dead letter queue that keeps the payload, an alert on dead letter depth, and an alert on lag as a fraction of retention so a blocked partition is visible as a backlog rather than as a healthy process.',
   },
  ],
  'question': 'Which of these six consumers would you keep synchronous, and what makes that one different?',
 },
 {
  'title': 'A telemetry pipeline that could not keep up',
  'context': 'A device platform ingests 40,000 events a second from field devices into a log based broker. Three consumers read it: a real time dashboard, a billing aggregator, and a long term archive. During a firmware rollout the event rate triples, the dashboard consumer falls behind by two hours, and the archive consumer starts losing data because the lag exceeded retention.',
  'flow': [
   {
    'step': 'Measure lag in time against retention per consumer, because the three consumers have different risks',
    'code': '# dashboard: lag 2h, retention 24h  -> slow but safe\n# archive:   lag 26h, retention 24h -> losing data now\n# billing:   lag 40m, retention 24h -> safe',
    'lang': 'bash',
   },
   {
    'step': 'Protect the archive first, since it is the one losing data and everything else can be rebuilt from it',
    'code': '# raise retention to 72h as an emergency measure\n# and scale the archive consumer group to the partition count',
    'lang': 'bash',
   },
   {
    'step': 'Fix the throughput: batch the consumers and commit per batch rather than per message',
    'code': '# before: 1,200 events/s per consumer, one commit each\n# after:  batch of 1,000, one commit per batch -> 18,000 events/s',
    'lang': 'python',
   },
   {
    'step': 'Partition by device id so a firmware rollout\'s hot devices do not saturate one partition',
    'code': '# 48 partitions, keyed by device_id\n# max partition share after rekeying: 3.1 percent',
    'lang': 'bash',
   },
   {
    'step': 'Put the lag ratio on a dashboard per consumer, so the next rollout is visible before it loses data',
    'code': '# consumer_lag_seconds / retention_seconds, per consumer group, alerted at 0.8',
    'lang': 'yaml',
   },
  ],
  'failures': [
   {
    'what': 'The archive lost two hours of events during a firmware rollout and the billing total for that period was understated',
    'why': 'The archive consumer\'s lag exceeded retention, so the broker deleted events before it read them. Nothing errored: the consumer was healthy, just behind, and the only alert was on process availability.',
    'fix': 'Retention raised to 72 hours, consumers batched and scaled to the partition count, and the alert changed to lag as a fraction of retention, which would have fired six hours before the loss.',
   },
   {
    'what': 'The dashboard consumer was rebuilt from the archive and showed different totals from the live path',
    'why': 'The two consumers applied different deduplication: the live one keyed on device and second, the rebuilt one on event id only, so a device that sent twice in one second was counted once live and twice in the rebuild.',
    'fix': 'One deduplication rule defined in a shared library and used by both paths, and a nightly comparison between the live aggregate and the rebuilt one for the previous day.',
   },
  ],
  'question': 'If retention costs money and lag is the risk, how would you decide the retention for each topic?',
 },
]

PROJECTS = [
 {
  'title': 'A topic with two consumers, and the queue that would have been wrong',
  'brief': 'Build a topic with two independent consumers, then build the same thing with a queue and show what breaks.',
  'time': 'An evening.',
  'stack': 'Kafka, RabbitMQ, Redis pub/sub, or a cloud topic and queue.',
  'steps': [
   {
    'text': 'Publish ten events to a topic with two subscriptions and count what each consumer received.',
    'code': '# topic: consumer A 10, consumer B 10\nproducer.send("events", key="k", value={"n": n})',
    'lang': 'python',
   },
   {
    'text': 'Publish the same ten to one queue with two consumers and count again.',
    'code': '# queue: consumer A 6, consumer B 4  <- the work was shared, not copied',
    'lang': 'bash',
   },
   {
    'text': 'Write down which of your real use cases needs which, with the reason.',
    'code': '# fan-out fact: needs a topic\n# work spreading: needs a queue\n# the mistake: a queue because it was the service you already had',
    'lang': 'bash',
   },
   {
    'text': 'Add a schema and a version to the message, and a consumer that rejects an unknown version.',
    'code': 'if msg["version"] > 1: raise UnsupportedVersion(msg["version"])',
    'lang': 'python',
   },
  ],
  'done': [
   'A topic with two consumers each receiving all ten events',
   'A queue with the same events split between consumers',
   'A written rule for which to use',
   'A versioned message with a rejected unknown version',
  ],
  'learn': 'That topic and queue are different delivery semantics, not different products, and the choice is about who needs a copy.',
 },
 {
  'title': 'An idempotent consumer with a redelivery test',
  'brief': 'Make a consumer safe to deliver twice, and prove it with a test that does exactly that.',
  'time': 'A weekend.',
  'stack': 'A broker, a database with a unique constraint, a test harness.',
  'steps': [
   {
    'text': 'Set an idempotency key on the producer, derived from the business operation.',
    'code': 'producer.send("payments", key=str(order_id), value={"idempotency_key": f"charge-{order_id}"})',
    'lang': 'python',
   },
   {
    'text': 'Claim the key inside the same transaction as the effect, with a constraint rather than a check.',
    'code': 'with db.transaction():\n    db.execute("insert into processed (key) values (?)", [key])   # unique\n    charge(order_id)',
    'lang': 'python',
   },
   {
    'text': 'Deliver the same message twice in a test and assert one effect.',
    'code': 'publish(msg); publish(msg)\nassert charges.count(order_id) == 1',
    'lang': 'python',
   },
   {
    'text': 'Also test the concurrent case, because that is the one the read-before-write version passes.',
    'code': '# two consumers, same message, at the same time\n# expect: one charge, one constraint violation, no error surfaced to the user',
    'lang': 'bash',
   },
  ],
  'done': [
   'A producer set idempotency key',
   'A transactional claim with a constraint',
   'A sequential redelivery test',
   'A concurrent redelivery test',
   'A note on why the read-before-write version fails',
  ],
  'learn': 'That idempotency is a database constraint and a transaction boundary, not a check in application code.',
 },
 {
  'title': 'Lag and dead letter monitoring for a consumer group',
  'brief': 'Instrument a consumer so a backlog, a stall and a poison message are all visible before they cost data.',
  'time': 'An evening.',
  'stack': 'A broker with consumer groups, a metrics system, a dashboard.',
  'steps': [
   {
    'text': 'Export lag in seconds and the topic\'s retention, and compute the ratio.',
    'code': 'lag_ratio = consumer_lag_seconds / retention_seconds\n# alert at 0.8, page at 0.9',
    'lang': 'python',
   },
   {
    'text': 'Export throughput and the dead letter depth, so a stall and a flood are distinguishable.',
    'code': 'consumer_messages_per_second\ndlq_depth{queue="orders.dlq"}',
    'lang': 'python',
   },
   {
    'text': 'Alert on the ratio and on dead letter depth, and test both by breaking the consumer on purpose.',
    'code': '# 1. pause the consumer -> lag ratio alert\n# 2. send an unparseable message -> dlq depth alert, partition blocked',
    'lang': 'bash',
   },
   {
    'text': 'Write the replay procedure and run it once, timed.',
    'code': '# reset offsets to a timestamp, replay, record the duration\n# that duration is the recovery objective',
    'lang': 'bash',
   },
  ],
  'done': [
   'A lag ratio metric with an alert',
   'Throughput and dead letter depth',
   'Two deliberate failures with the alerts seen',
   'A replay procedure with a measured duration',
  ],
  'learn': 'That a consumer fails by falling behind rather than by erroring, so the alert has to be about the ratio of lag to retention.',
 },
]

INTERVIEW_KINDS = [
 'fundamentals',
 'practical',
 'practical',
 'fundamentals',
 'practical',
 'practical',
 'debugging',
 'practical',
 'practical',
 'system design',
]
