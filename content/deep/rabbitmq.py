# -*- coding: utf-8 -*-
"""Deep page: RabbitMQ."""
from diagrams import chain, steps

PAGE = {
 'title': 'RabbitMQ',
 'standfirst': 'A broker where the exchange decides who gets the message, and the acknowledgement decides whether it survives.',
 'what': {
  'plain': 'RabbitMQ is a message broker built around exchanges, queues and bindings. A producer publishes to an exchange with a routing key; bindings decide which queues receive a copy; consumers read from queues and acknowledge messages. Messages can be persistent, queues can be durable, and acknowledgements plus publisher confirms give you a delivery guarantee you configure rather than assume. It speaks AMQP, with clients in most languages, and it also supports MQTT and STOMP through plugins.',
  'picture': 'A team publishes order events to an exchange with two queues bound: one for billing and one for email. A third consumer is added by binding another queue, no producer change. Then a consumer crashes without acknowledging, the message returns to the queue, and a second consumer processes it: the redelivery is the design working, and the handler has to be idempotent for it to be harmless.',
  'aside': 'The two things to internalise: the exchange type decides routing, and the acknowledgement decides durability. Almost every RabbitMQ incident is one of those two being wrong.',
 },
 'why': {
  'problem': 'Work needs to be distributed across workers with routing rules that change, and a message must not vanish when a consumer dies mid-processing. You also want per-consumer queues with their own depth, so a slow consumer does not hold up a fast one.',
  'before': 'Before a broker, the usual answer was a database table polled by workers, or direct calls with retries. A table gives you storage and no routing; direct calls give you neither storage nor the ability to add a consumer without changing the producer.',
  'aside': 'What you accept: operating a broker (or paying for a managed one), a per-message overhead higher than a log-based system, and a delivery guarantee that is only as strong as the durable flags and confirms you actually set.',
 },
 'concepts': [],
 'worked': [
  {'title': 'Routing order events without touching the producer',
   'problem': 'Three consumers need order events: billing needs all of them, the EU service needs only EU orders, and an audit service needs everything. Adding a consumer currently means changing the publisher.',
   'steps': [
    {'text': 'Publish to a topic exchange with a hierarchical routing key.',
     'code': """basic_publish(exchange="orders", routing_key="order.placed.eu", body=body,
              properties=BasicProperties(delivery_mode=2, message_id=order_id))"""},
    {'text': 'Bind each queue with the pattern it needs.',
     'code': """order.*      -> billing
order.*.eu   -> eu-service
#            -> audit   (fanout, or a separate binding on order.#)"""},
    {'text': 'Add the next consumer by binding a queue, with no producer change.',
     'code': """queue_bind(queue="new-consumer", exchange="orders", routing_key="order.#")"""},
    {'text': 'Verify with a test publish per key and the ready counts per queue.',
     'code': """rabbitmqctl list_queues name messages_ready"""}],
   'final': 'The producer publishes once, the exchange routes, and adding a consumer is a binding. That indirection is the reason to use a topic exchange rather than publishing directly to queue names.'},
  {'title': 'A consumer that lost messages on restart',
   'problem': 'A worker was restarted during a deploy and messages vanished. The queue existed, the consumer had received them, and after the restart they were gone.',
   'steps': [
    {'text': 'Check the three durability flags.',
     'code': """# queue durable? message persistent? confirms on?
rabbitmqctl list_queues name durable messages"""},
    {'text': 'Find the gap: the queue was durable, the messages were not.',
     'code': """basic_publish(exchange="orders", routing_key="order.placed", body=body,
              properties=BasicProperties(delivery_mode=1))   # transient"""},
    {'text': 'Fix all three, and make the ack follow the work.',
     'code': """queue_declare(durable=True); BasicProperties(delivery_mode=2); confirm_delivery()"""},
    {'text': 'Test it: restart the broker with messages in the queue.',
     'code': """rabbitmqctl stop_app && rabbitmqctl start_app; list_queues messages"""}],
   'final': 'A durable queue with transient messages loses them on restart. The test that proves the fix is a broker restart with a message in flight, not a code review.'},
  {'title': 'Fair dispatch with a slow consumer',
   'problem': 'Two consumers processed the same queue. One was consistently slower, and it accumulated a thousand unacked messages while the fast one sat idle.',
   'steps': [
    {'text': 'Look at unacked per consumer, not just queue depth.',
     'code': """rabbitmqctl list_queues name messages_unacknowledged consumers"""},
    {'text': 'Set a prefetch so no consumer holds more than it can work.',
     'code': """basic_qos(prefetch_count=10)"""},
    {'text': 'Measure throughput again and watch the spread between consumers.',
     'code': """rabbitmqctl list_consumers"""},
    {'text': 'Consider a separate queue for the slow work instead of one queue for both.',
     'code': """rabbitmqctl list_queues name messages consumers"""}],
   'final': 'Prefetch is the fairness control. Without it the broker hands out as much as the consumer will take, so one slow consumer becomes a buffer for the whole queue.'},
  {'title': 'A retry ladder instead of an infinite loop',
   'problem': 'A consumer nacked a message with requeue and it came straight back, failed again, and spun at full speed. The queue was busy and the logs were useless.',
   'steps': [
    {'text': 'Stop requeueing failures into the same queue.',
     'code': """basic_nack(delivery_tag=tag, requeue=False)   # to the dead letter exchange"""},
    {'text': 'Add a delay queue with a TTL that dead letters back to the work queue.',
     'code': """x-message-ttl: 30000, x-dead-letter-routing-key: "orders.billing\""""},
    {'text': 'Add a final dead letter queue for messages that fail repeatedly.',
     'code': """x-dead-letter-exchange: "orders.dlx" on the retry queue"""},
    {'text': 'Alarm on the final queue being non-empty.',
     'code': """rabbitmqctl list_queues name messages | grep orders.failed"""}],
   'final': 'A requeue loop is a self-inflicted denial of service. A TTL delay queue plus a final dead letter queue turns a failure into a bounded retry with a visible end state.'},
   {'title': 'Migrating from mirrored queues to quorum queues without a rebuild',
   'problem': 'A cluster runs classic mirrored queues and suffers resynchronisation after every network blip. Quorum queues would fix it, but the queue names are in the application and a rename is a deploy.',
   'steps': [
    {'text': 'Create the quorum queue under a new name and bind it to the same exchange.',
     'code': """queue_declare(queue="payments.v2", durable=True, arguments={"x-queue-type": "quorum"})"""},
    {'text': 'Consume from both queues during the move, with an idempotent handler.',
     'code': """-- two consumers, one sink keyed on the message id"""},
    {'text': 'Stop publishing to the old queue by removing its binding, and let it drain.',
     'code': """queue_unbind(queue="payments", exchange="orders", routing_key="payment.*")"""},
    {'text': 'Cut the application over to the new name, then delete the old queue.',
     'code': """-- the drain is complete when messages_ready is 0 for five minutes"""}],
   'final': 'Two queues, one exchange, an idempotent consumer and a drain. Nothing is renamed in place, and the cutover is a config change once the old queue is empty.'},
 ],
 'mistakes': [
  {'title': 'Publishing to the default exchange in production',
   'wrong': """basic_publish(exchange="", routing_key="orders.billing", body=body)""",
   'right': """basic_publish(exchange="orders", routing_key="order.placed", body=body,
              properties=BasicProperties(delivery_mode=2))""",
   'why': 'The default exchange routes by queue name, so the producer is hard-wired to a queue and every consumer change becomes a producer change. You catch it in review: an empty exchange name in application code is the signature.'},
  {'title': 'Durable queue, transient messages',
   'wrong': """queue_declare(durable=True); BasicProperties(delivery_mode=1)""",
   'right': """queue_declare(durable=True); BasicProperties(delivery_mode=2); confirm_delivery()""",
   'why': 'Durability is three separate flags and all three are needed, so a restart discards the messages even though the queue comes back. You catch it by restarting the broker with a message in the queue and checking it is still there.'},
  {'title': 'No prefetch',
   'wrong': """basic_consume(queue="orders.billing", on_message_callback=handle)   # unbounded unacked messages per consumer""",
   'right': """basic_qos(prefetch_count=10)""",
   'why': 'The broker pushes as much as the consumer will buffer, so one slow consumer holds a thousand messages while others idle and memory grows with the backlog. You catch it by comparing unacked counts across consumers: they should be similar, not 1000 and 3.'},
  {'title': 'Nacking with requeue in a loop',
   'wrong': """basic_nack(delivery_tag=tag, requeue=True)   # forever""",
   'right': """requeue=False to a dead letter exchange, then a TTL retry queue""",
   'why': 'A message that always fails comes straight back and spins at full speed, consuming CPU and hiding the real error. You catch it as a queue with a high deliver rate and no progress, and logs repeating the same error.'},
  {'title': 'Treating a cluster as a load balancer',
   'wrong': """-- expecting one queue throughput to scale with cluster size""",
   'right': """quorum queues for availability, and a queue per consumer where throughput matters""",
   'why': 'A queue lives on one node, so its throughput is that node throughput and other nodes add availability, not capacity for that queue. You catch it as a cluster that is 80 percent idle while one node is saturated.'},
 ],
 'interview': [
  {'q': 'What is the difference between an exchange and a queue?',
   'a': 'An exchange receives publishes and decides which queues get a copy, based on the exchange type and the bindings. A queue stores messages until a consumer takes them. Publishing to a queue directly bypasses routing, which is why the producer should know the exchange and not the queue names.'},
  {'q': 'When would you use a topic exchange over a direct one?',
   'a': 'When routing needs to match a hierarchy or a pattern, like order.placed.eu matching order.*.eu. A direct exchange matches the key exactly, which is simpler and sufficient when there is a fixed set of event types. A fanout exchange when every bound queue should get everything regardless of key.'},
  {'q': 'What does the acknowledgement actually guarantee?',
   'a': 'That the message will not be redelivered. It says nothing about whether your side effect happened, so a crash between the work and the ack produces a duplicate on redelivery. Delivery is at-least-once, and the handler has to be idempotent for that to be safe.'},
  {'q': 'How do you make a message survive a broker restart?',
   'a': 'Three things together: a durable queue, a message published as persistent, and publisher confirms so the producer knows the broker accepted it. Any one missing and the guarantee is not there. The only convincing test is a broker restart with messages in the queue.'},
  {'q': 'What is prefetch and why does it matter?',
   'a': 'It is the number of unacknowledged messages a consumer may hold. Without a limit the broker hands out as much as the consumer will buffer, so one slow consumer accumulates the queue while others idle, and memory grows. With a small prefetch, work spreads evenly and memory is bounded.'},
  {'q': 'How do you build a retry with backoff in RabbitMQ?',
   'a': 'A chain of delay queues: the work queue dead letters failures to a queue with a TTL and a dead letter routing key back to the work queue, with increasing TTLs per attempt, and a final dead letter queue for messages that keep failing. It uses only broker features, so it works with any client.'},
  {'q': 'What is the difference between classic mirrored queues and quorum queues?',
   'a': 'Classic mirrored queues replicate a queue to other nodes, with known issues around resynchronisation and network partitions. Quorum queues use a Raft-based replicated log, which is why they are the recommendation for anything that must survive a node loss. They cost more disk and are the default for durable, replicated work.'},
  {'q': 'A publisher hangs. What is happening?',
   'a': 'Almost always a resource alarm: the broker is over its memory or disk watermark and is blocking publishers, or a queue is under flow control. The connection is fine, which is why it looks like a hang. The fix is to find the alarm and the queue behind it, and the design fix is a publish timeout and a bounded buffer so the application degrades instead of blocking.'},
  {'q': 'Which numbers do you watch on a queue?',
   'a': 'Ready, unacked, and the publish and deliver rates. Ready growing with a stable deliver rate means consumers are too slow; unacked growing means consumers are stuck or prefetch is too high; consumers present with a zero deliver rate means the consumer is blocked on something else. Totals hide all three, which is why rates matter.'},
  {'q': 'When would you choose Kafka or SQS over RabbitMQ?',
   'a': 'Kafka when you need a retained log with replay and consumers reading at their own offset. SQS when you want a managed queue with no broker to operate. RabbitMQ when you need flexible routing between exchanges and queues, per-message acknowledgement with priorities, and a mature AMQP ecosystem you operate yourself.'},
 ],
 'practice': [
  {'task': 'Design the topology for order events reaching billing, an EU-only service, an audit log and a retry path.',
   'good': 'A durable topic exchange, routing keys like order.placed.eu, a queue per consumer with the binding pattern it needs, a quorum queue for anything that must survive a node loss, a TTL retry queue that dead letters back to the work queue, and a final dead letter queue with an alarm. Prefetch set per consumer, and persistent messages with confirms on the publisher.'},
  {'task': 'A queue has 50,000 ready messages, 12 consumers and a deliver rate of zero. Diagnose it.',
   'good': 'Zero deliver rate with consumers attached means the consumers are blocked before acking: a downstream call hanging, a lock, or a full connection pool. Check unacked per consumer and the consumer logs before touching the broker. If unacked is at the prefetch limit for every consumer, they are all stuck on the same dependency.'},
  {'task': 'You need a message processed at most once, ever. What do you do?',
   'good': 'You cannot get that from the broker alone, so you make the effect idempotent and treat the guarantee as at-least-once with deduplication at the sink. A unique key on a business id, written in the same transaction as the effect, turns a redelivery into a no-op. Saying that plainly is the right answer; promising exactly-once delivery is not.'},
 ],
 'next': [
  ['SQS', '/#/skill/sqs'],
  ['Kafka', '/#/skill/kafka'],
  ['AWS SNS', '/#/skill/sns'],
  ['System design', '/#/skill/systemdesign'],
 ],
}

COMPANY = [
 {'title': 'The durable queue that lost messages on deploy',
  'context': 'A billing service published invoice events to a RabbitMQ queue declared durable. During a rolling deploy the broker node hosting the queue restarted, and about two hundred invoices were never billed. The queue came back with its bindings intact and the messages were gone, which made the queue look correct in every screenshot.',
  'flow': [
   {'step': 'The queue was durable and the messages were published transient.',
    'code': """basic_publish(exchange="orders", routing_key="order.placed", body=body,
              properties=BasicProperties(delivery_mode=1))   # transient"""},
   {'step': 'The publisher had no confirms, so it never learned anything was lost.',
    'code': """# publish returned normally; the broker restart discarded the messages"""},
   {'step': 'The fix set all three flags and made the publish confirm.',
    'code': """queue_declare(durable=True); delivery_mode=2; confirm_delivery()"""},
   {'step': 'A restart test in staging became part of the release checklist.',
    'code': """rabbitmqctl stop_app; rabbitmqctl start_app; list_queues messages"""}],
  'failures': [
   {'what': 'Durability was assumed from one flag.',
    'why': 'A durable queue survives, and its messages only survive if they were published persistent and the publish was confirmed, so one flag gives the appearance of durability with none of the guarantee.',
    'fix': 'Set the queue durable, publish with delivery_mode 2, and turn on publisher confirms so the producer can retry a publish the broker did not accept.'},
   {'what': 'The publisher never knew a publish failed.',
    'why': 'Without confirms a publish is fire and forget, so a broker that discarded the message and a broker that stored it look identical to the application.',
    'fix': 'Confirms on, with a retry for the failures, and a metric for unconfirmed publishes.'},
   {'what': 'Nobody tested a broker restart.',
    'why': 'The configuration looked right in the management UI, and the only test that proves durability is the one nobody ran: restart the broker with messages in the queue.',
    'fix': 'A staging restart test in the release checklist, with a check that the message count is unchanged.'}],
  'question': 'If the broker restarted right now, which of your queues would come back empty?'},
 {'title': 'The publisher that hung at 9am',
  'context': 'A producer stopped making progress during the morning peak. No errors, no exceptions: the publish call simply never returned. The broker was healthy by every dashboard the team had, because the dashboard showed message rates and not resource alarms.',
  'flow': [
   {'step': 'The broker hit its memory watermark and blocked publishers.',
    'code': """rabbitmqctl status | grep -i alarm   # memory alarm active"""},
   {'step': 'The producer had no timeout, so its threads blocked forever.',
    'code': """ConnectionParameters("broker")   # no blocked_connection_timeout"""},
   {'step': 'The fix set a publish timeout and a bounded buffer, so the producer degraded.',
    'code': """blocked_connection_timeout=10, heartbeat=30, socket_timeout=10"""},
   {'step': 'An alarm on the broker resource state replaced the rates-only dashboard.',
    'code': """alert when memory or disk alarm is active"""}],
  'failures': [
   {'what': 'Flow control was mistaken for a hang.',
    'why': 'RabbitMQ blocks publishers when it is in a resource alarm, which is correct backpressure, and without a timeout the application sees a call that never returns instead of a failure it can handle.',
    'fix': 'A blocked connection timeout and a bounded in-process buffer, so the producer fails fast and the caller can decide.'},
   {'what': 'The dashboard watched the wrong thing.',
    'why': 'Message rates look normal while the broker is in an alarm, because the alarm is about memory or disk, not throughput.',
    'fix': 'Alarm on the resource alarms themselves, and on the number of blocked connections, alongside the queue rates.'},
   {'what': 'The queue had no limit.',
    'why': 'An unbounded queue grows until the broker hits its watermark, so the alarm is the symptom of a consumer that fell behind hours earlier.',
    'fix': 'A queue length limit with a dead letter overflow, so a consumer that stops shows up as dead-lettered messages rather than a broker-wide stall.'}],
  'question': 'If your broker blocked publishers right now, what would your application do?'},
]

PROJECTS = [
 {'title': 'A routing topology that survives a new consumer',
  'brief': 'Build a topic exchange with three consumers bound by pattern, then add a fourth by binding only, and prove the producer did not change.',
  'time': 'An evening',
  'stack': 'RabbitMQ in Docker, pika, the management UI',
  'steps': [
   {'text': 'Declare a durable topic exchange and bind queues with patterns.',
    'code': """queue_bind(queue="eu-orders", exchange="orders", routing_key="order.*.eu")"""},
   {'text': 'Publish with hierarchical routing keys.',
    'code': """basic_publish(exchange="orders", routing_key="order.placed.eu", body=body,
              properties=BasicProperties(delivery_mode=2, message_id=order_id))"""},
   {'text': 'Add a consumer by binding a new queue to the same exchange.',
    'code': """queue_bind(queue="audit", exchange="orders", routing_key="#")"""},
   {'text': 'Verify with a publish per key and the ready counts per queue.',
    'code': """rabbitmqctl list_queues name messages_ready"""}],
  'done': ['Four queues receiving exactly the messages their pattern matches.', 'A producer unchanged when the fourth consumer was added.', 'A durable exchange and durable queues.', 'A note on which exchange type you chose and why.'],
  'learn': 'Routing belongs in bindings, and a producer that knows queue names has given that up.'},
 {'title': 'A retry ladder with a visible end',
  'brief': 'Build a work queue, a TTL delay queue that dead letters back, and a final dead letter queue, then force a failure and watch a message climb the ladder.',
  'time': 'A weekend',
  'stack': 'RabbitMQ, pika, the management UI',
  'steps': [
   {'text': 'Dead letter failures to a delay queue with a TTL.',
    'code': """basic_nack(delivery_tag=tag, requeue=False)   # to x-dead-letter-exchange"""},
   {'text': 'Let the TTL expire it back into the work queue.',
    'code': """x-message-ttl: 30000, x-dead-letter-routing-key: "orders.billing\""""},
   {'text': 'Add a final queue for messages that exceed the attempts.',
    'code': """x-dead-letter-exchange on the retry queue -> orders.failed"""},
   {'text': 'Alarm on the final queue and show a message arriving there.',
    'code': """rabbitmqctl list_queues name messages | grep orders.failed"""}],
  'done': ['A failure that retries with a delay rather than in a loop.', 'A final queue that receives the exhausted message.', 'An alarm that fires on that queue.', 'A note on how many attempts the ladder allows.'],
  'learn': 'A requeue loop is a denial of service; a TTL ladder is a retry policy with a visible end.'},
 {'title': 'Prove durability by restarting the broker',
  'brief': 'Publish persistent messages to a durable queue with confirms, restart the broker, and show the messages are still there. Then repeat with transient messages and show they are not.',
  'time': 'An evening',
  'stack': 'RabbitMQ, pika, rabbitmqctl',
  'steps': [
   {'text': 'Publish with delivery_mode 2 and confirms on.',
    'code': """confirm_delivery(); BasicProperties(delivery_mode=2)"""},
   {'text': 'Restart the broker with messages in the queue.',
    'code': """rabbitmqctl stop_app && rabbitmqctl start_app"""},
   {'text': 'Compare the message count before and after.',
    'code': """list_queues name messages   # unchanged"""},
   {'text': 'Repeat with delivery_mode 1 and watch the count go to zero.',
    'code': """-- the difference between the two runs is the guarantee"""}],
  'done': ['A restart with messages surviving.', 'A second restart with them lost, on purpose.', 'A written note on which queues use which setting.', 'A restart check in the release process.'],
  'learn': 'Durability is three flags and a restart test, and a screenshot of the management UI proves none of it.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical",
                   "system design", "system design", "practical", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Exchanges, queues and bindings': {
   'svg': chain([
    {'t': 'A producer publishes', 's': 'to an exchange, with a key', 'f': 'fails here: publishing to the default exchange ties the producer to a queue name'},
    {'t': 'The exchange routes', 's': 'by type and routing key', 'f': 'fails here: a pattern that matches nothing, silently'},
    {'t': 'Bindings decide', 's': 'which queues get a copy', 'f': 'fails here: a binding added by hand in production and nowhere in code'},
    {'t': 'Queues hold messages', 's': 'durable or not, with a limit', 'f': 'fails here: an unbounded queue that grows until the broker alarms'},
    {'t': 'Consumers read', 's': 'and acknowledge', 'f': 'fails here: a consumer that never acks, so messages stay unacked'},
   ]),
   'caption': 'From a publish to a consumer, and the five places routing goes wrong.',
   'steps': steps(
    ('A producer publishes', 'sends to an exchange with a routing key', 'a message the broker will route', 'the default exchange routes by queue name: the producer is then coupled to a queue and every consumer change touches it'),
    ('The exchange routes', 'matches the key against bindings by exchange type', 'zero or more queue copies', 'a pattern that matches nothing drops the message with no error: a test publish per key and the ready counts are the check'),
    ('Bindings decide', 'define which queues receive what', 'the topology', 'a binding made by hand in production and not in code disappears on rebuild: the topology belongs in the deploy'),
    ('Queues hold messages', 'store them until a consumer takes them', 'a backlog with a depth', 'an unbounded queue grows until the broker hits a resource alarm: a length limit with a dead letter overflow bounds it'),
    ('Consumers read', 'receive and acknowledge', 'progress and redelivery', 'a consumer that never acks leaves messages unacked forever: unacked per consumer is the metric that shows it')),
  },
  'Acknowledgements, redelivery and prefetch': {
   'svg': chain([
    {'t': 'A message is delivered', 's': 'to one consumer', 'f': 'fails here: auto-ack on, so the broker forgets it immediately'},
    {'t': 'The consumer works', 's': 'on the effect', 'f': 'fails here: work longer than the connection survives'},
    {'t': 'It acknowledges', 's': 'after the work', 'f': 'fails here: ack before the work, so a crash loses it'},
    {'t': 'Or the connection drops', 's': 'and the message is requeued', 'f': 'fails here: no idempotency, so the effect happens twice'},
    {'t': 'Prefetch bounds it', 's': 'how many are in flight', 'f': 'fails here: no prefetch, so one consumer buffers the queue'},
   ]),
   'caption': 'The acknowledgement contract, and the five ways it produces a loss or a duplicate.',
   'steps': steps(
    ('A message is delivered', 'goes to one consumer on a channel', 'a delivery tag', 'auto-ack tells the broker to forget the message on delivery: a consumer crash then loses it'),
    ('The consumer works', 'runs the effect', 'a durable change', 'work that outlives the connection means the message is requeued mid-flight: keep work bounded or split it'),
    ('It acknowledges', 'removes the message for good', 'no redelivery', 'acking before the work loses it on a crash: the ack is the commit point'),
    ('Or the connection drops', 'requeues unacked messages', 'a redelivery to another consumer', 'without idempotency the effect happens twice: a unique key at the sink makes it a no-op'),
    ('Prefetch bounds it', 'caps the unacked messages per consumer', 'fair dispatch and bounded memory', 'no prefetch lets one consumer buffer the whole queue while others idle: set it per consumer from its capacity')),
  },
}}

VIDEOS = {
 'Exchanges, queues and bindings': {
  'id': 'o8eU5WiO8fw',
  'title': 'RabbitMQ Explained - Exchanges', 'channel': 'CloudAMQP', 'length': '5:40', 'views': '123K',
  'why': 'The clearest short explanation of why a producer publishes to an exchange and not a queue, which is the mental model everything else depends on.'},
 'Exchange types: direct, topic, fanout, headers': {
  'id': 'J3pVu6S4Yo8',
  'title': 'RabbitMQ Architecture Explained: Producers, Consumers, Exchanges', 'channel': 'CodeOvation', 'length': '8:26', 'views': '1K',
  'why': 'Walks the architecture with the exchange types side by side, which is the comparison you need before choosing one. Small channel.'},
 'Acknowledgements, redelivery and prefetch': {
  'id': 'A-cfVIvCi0A',
  'title': '012 - RabbitMQ - Consumer Prefetch', 'channel': 'Ismail Anjrini', 'length': '10:23', 'views': '1.7K',
  'why': 'Prefetch explained with the effect on dispatch shown, which is the fairness control this concept is about. Part of a numbered series, so the ack basics are in earlier episodes.'},
 'Durability: queues, messages and publisher confirms': {
  'id': 'Y1pNIwxIQgs',
  'title': 'RabbitMQ Message Reliability Explained | ACK, NACK & Publisher Confirms', 'channel': 'CodeSnippet by Che', 'length': '21:57', 'views': '3.1K',
  'why': 'Covers the three durability flags and publisher confirms in one place, which is exactly the combination that decides whether a message survives a restart.'},
 'Dead lettering, TTL and retry queues': {
  'id': 'IyWr8klkss8',
  'title': 'Retry by RabbitMQ via TTL and Dead Letter Queue', 'channel': 'Suren Khorenyan', 'length': '46:26', 'views': '1K',
  'why': 'Builds the TTL delay queue ladder this concept describes, at length, with the dead letter arguments shown. Long and worth it for the retry design alone.'},
 'Clustering, quorum queues and high availability': {
  'id': 'mZ1uzu-l-ks',
  'title': 'RabbitMQ in Depth | Making 100% Reliable Systems | Acknowledge | Prefetch', 'channel': 'Priyanshu Gupta', 'length': '37:57', 'views': '5.9K',
  'why': 'A deep session on reliability across acks, prefetch and replicated queues, which is where quorum queues and their trade-offs come up.'},
 'Flow control, memory alarms and the publisher that must slow down': {
  'id': 'NQ3fZtyXji0',
  'title': 'RabbitMQ in 100 Seconds', 'channel': 'Fireship', 'length': '2:31', 'views': '820K',
  'why': 'Two minutes for the overall shape of the broker. It does not cover flow control, and I am saying that plainly: no good video on RabbitMQ resource alarms was found, so read the concept and use this as the refresher.'},
 'The management UI and the numbers that matter': {
  'id': 'rdsqV6CqbrU',
  'title': 'RabbitMQ Part 1 | CloudAMQP Setup | Create Exchange, Queue & Bindings', 'channel': 'FluxBytes', 'length': '23:49', 'views': '143',
  'why': 'A hands-on setup that shows the management UI while declaring exchanges and queues, which is where the ready and unacked numbers become familiar. Small channel.'},
}
C = []

C.append({
 "name": "Exchanges, queues and bindings",
 "lang": "python",
 "body": "A producer never publishes to a queue. It publishes to an exchange with a routing key, and the broker decides which queues get a copy by looking at the bindings between that exchange and those queues. That indirection is the whole design: the producer names an event, each consumer declares the queue it wants and binds it to the exchange, and neither side has to know the other's address. The default exchange, the one named with an empty string, is a shortcut that routes straight to the queue whose name equals the routing key, which is fine for one consumer and no fan out. Declare exchanges and queues as idempotent startup work, and keep the arguments identical everywhere: declaring the same name with different arguments closes the channel with a precondition failure, so a mismatch between two services looks like a mysterious shutdown rather than a clear error. A message that matches no binding is dropped silently unless you publish with the mandatory flag or attach an alternate exchange, which is why a typo in a routing key can look exactly like a dead consumer. The mistake people make is binding a queue to a fanout exchange once and then expecting the producer to be able to address one consumer out of the group.",
 "code": """# declare the same topology on both sides, then publish and consume
import json, pika

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()

ch.exchange_declare(exchange="orders", exchange_type="topic", durable=True)
ch.queue_declare(queue="billing.new-order", durable=True, arguments={"x-queue-type": "quorum"})
ch.queue_bind(queue="billing.new-order", exchange="orders", routing_key="order.created.#")

body = json.dumps({"order_id": "ord-1041", "amount": 4200, "currency": "INR"}).encode()
ch.basic_publish(
    exchange="orders",
    routing_key="order.created.eu",
    body=body,
    properties=pika.BasicProperties(delivery_mode=2, content_type="application/json",
                                    message_id="ord-1041", type="order.created"),
    mandatory=True,          # an unroutable message comes back instead of vanishing
)

def on_message(ch, method, props, body):
    order = json.loads(body)
    print("billing got", props.message_id, order["amount"])
    ch.basic_ack(method.delivery_tag)

ch.basic_consume(queue="billing.new-order", on_message_callback=on_message)
ch.start_consuming()""",
})

C.append({
 "name": "Exchange types: direct, topic, fanout, headers",
 "lang": "python",
 "body": "The exchange type is the routing rule. A direct exchange matches the routing key exactly, which is what you want when there is one obvious name per destination. A topic exchange splits the routing key and the binding pattern on dots and matches word by word: star stands for exactly one word and hash stands for zero or more words, so order.created.eu matches order.star.eu and order.hash, and order.hash also matches the bare key order. That last case is the one people get wrong, because hash can match nothing at all. A fanout exchange ignores the routing key and copies the message to every bound queue, which is the pattern for a broadcast to services that each need their own copy. A headers exchange routes on message headers with x-match set to all or any, useful when the routing decision is about several attributes and a key string would be a fake composite. Bindings are cheap and many to many: one queue can be bound to several exchanges and several patterns, so a single consumer can collect the same event under two names. The mistake people make is using a topic exchange with a pattern built from user input, then discovering that a stray hash in a routing key fans a message out to every queue in the cluster.",
 "code": """# topic matching, the part people get wrong: star is one word, hash is zero or more
def matches(pattern, key):
    p, k = pattern.split("."), key.split(".")

    def walk(i, j):
        if i == len(p):
            return j == len(k)
        if p[i] == "#":
            return walk(i + 1, j) or (j < len(k) and walk(i, j + 1))
        if j == len(k):
            return False
        return (p[i] == "*" or p[i] == k[j]) and walk(i + 1, j + 1)

    return walk(0, 0)

cases = [
    ("order.created.eu", "order.*.eu", True),
    ("order.created.eu", "order.*", False),
    ("order.created.eu", "order.#", True),
    ("order", "order.#", True),
    ("order.eu.west.created", "order.#", True),
    ("order.created.eu", "order.created", False),
    ("anything.here", "#", True),
]
for key, pattern, expected in cases:
    got = matches(pattern, key)
    print(("ok  " if got == expected else "WRONG "), pattern.ljust(18), key.ljust(24), got)""",
})

C.append({
 "name": "Acknowledgements, redelivery and prefetch",
 "lang": "python",
 "body": "A delivery is only removed from a queue when the consumer acknowledges it. Until then the broker keeps it in an unacked state and, if the channel or connection dies, puts it back at the head of the queue with the redelivered flag set. Ack after the side effect, never before: acknowledging first and writing to the database second turns a crash into silent data loss. Nack and reject have a requeue flag, and requeueing is how a transient failure retries, but a message that always fails and is always requeued becomes an infinite hot loop that pins a core and floods the log. Prefetch, set with basic_qos, caps how many unacked deliveries one consumer can hold, so a slow consumer stops pulling work instead of piling it up in memory. Prefetch one gives strict round robin fairness; a larger prefetch raises throughput when handling is fast and uniform; a prefetch of zero means unlimited and is almost always a bug. Redelivery counts are the signal that matters operationally, because a message redelivered dozens of times is either a poison message or a consumer that dies mid work. The mistake people make is setting prefetch high to make the consumer look fast while the real problem is one slow query per message.",
 "code": """# prefetch bounds work in flight; ack only after the side effect has landed
import json, pika

class Retryable(Exception):
    pass

def save_to_database(order):
    if order.get("amount") is None:
        raise ValueError("amount missing")
    return True

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()
ch.basic_qos(prefetch_count=10)          # at most ten unacked deliveries per consumer

for method, props, body in ch.consume("orders.billing", inactivity_timeout=1):
    if method is None:                   # nothing arrived this second, loop again
        continue
    try:
        save_to_database(json.loads(body))
        ch.basic_ack(method.delivery_tag)
    except (Retryable, pika.exceptions.AMQPConnectionError):
        ch.basic_nack(method.delivery_tag, requeue=True)     # transient, try again
    except Exception:
        ch.basic_reject(method.delivery_tag, requeue=False)  # bad payload, dead letter it
        print("rejected", props.message_id, "redelivered:", method.redelivered)""",
})

C.append({
 "name": "Durability: queues, messages and publisher confirms",
 "lang": "python",
 "body": "Durability is three separate promises and you need all three. A durable queue survives a broker restart, because its definition is written to disk. A persistent message, published with delivery mode two, survives if it was in a durable queue at the time. A publisher confirm tells the producer that the broker took responsibility for the message, which is the only way the producer knows a publish was not lost between the socket and the disk. Without confirms, basic_publish is fire and forget: the client library buffers the frame, the broker may never see it, and the producer has no way to tell. With confirms on, a publish either returns success or raises, so you can retry, and the cost is one round trip per batch of publishes rather than per message. Quorum queues are durable by definition and replicate the message to a majority before confirming, which is why they are the default choice for anything that must not be lost. Nothing here protects you from losing a message the broker accepted and a consumer then dropped after acknowledging it early, so the consumer side of the guarantee is ack placement. The mistake people make is marking a queue durable and then publishing with the default transient delivery mode, then wondering why the queue came back empty after a restart.",
 "code": """# durable exchange, durable queue, persistent message, and a confirm that proves it landed
import json, pika
from pika.exceptions import NackError, UnroutableError

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()
ch.confirm_delivery()                    # every publish now waits for a broker ack

ch.exchange_declare(exchange="orders", exchange_type="topic", durable=True)
ch.queue_declare(queue="orders.audit", durable=True, arguments={"x-queue-type": "quorum"})
ch.queue_bind(queue="orders.audit", exchange="orders", routing_key="order.#")

msg = json.dumps({"order_id": "ord-1042", "event": "created"}).encode()
props = pika.BasicProperties(delivery_mode=2, content_type="application/json", message_id="ord-1042")
try:
    ch.basic_publish(exchange="orders", routing_key="order.created", body=msg,
                     properties=props, mandatory=True)
    print("broker confirmed ord-1042")
except (NackError, UnroutableError) as exc:
    print("not accepted, retry or park it:", type(exc).__name__)
    raise
finally:
    conn.close()""",
})

C.append({
 "name": "Dead lettering, TTL and retry queues",
 "lang": "python",
 "body": "A dead letter exchange is where a message goes when it cannot stay where it is: it was rejected or nacked without requeue, it expired, or the queue hit its length limit. Set x-dead-letter-exchange on the queue, optionally with x-dead-letter-routing-key to change the key on the way out, and the broker republishes the message there with an x-death header recording the original queue, the reason and how many times. That header is the audit trail and the retry counter. TTL comes in two forms: x-message-ttl on the queue, which is uniform, and the expiration property on the message, which is per message and only evaluated when the message reaches the head of the queue, so a long backlog delays expiry. The standard retry pattern is a work queue with no TTL, a retry queue with a TTL and a dead letter exchange pointing back at the work exchange, and a parking queue at the end for messages that have failed too often. That gives you a delay without a scheduler, at the cost of one queue per delay length. Retry queues must not be quorum queues if you rely on per-message TTL, because quorum queues evaluate expiry differently and the delay becomes unreliable. The mistake people make is dead lettering to the same exchange that feeds the original queue, which makes a failing message loop forever with a growing x-death count and no human ever seeing it.",
 "code": """# work queue, delayed retry queue, parking queue: a retry ladder with no scheduler
import pika

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()

ch.exchange_declare(exchange="orders", exchange_type="direct", durable=True)
ch.exchange_declare(exchange="orders.retry", exchange_type="direct", durable=True)
ch.exchange_declare(exchange="orders.parking", exchange_type="direct", durable=True)

# the work queue: failures go to the retry exchange, not back to itself
ch.queue_declare(queue="orders.work", durable=True, arguments={
    "x-dead-letter-exchange": "orders.retry",
    "x-dead-letter-routing-key": "retry30",
})
ch.queue_bind(queue="orders.work", exchange="orders", routing_key="work")

# the retry queue: hold for 30 seconds, then dead letter back to the work exchange
ch.queue_declare(queue="orders.retry30", durable=True, arguments={
    "x-message-ttl": 30000,
    "x-dead-letter-exchange": "orders",
    "x-dead-letter-routing-key": "work",
    "x-max-length": 50000,
})
ch.queue_bind(queue="orders.retry30", exchange="orders.retry", routing_key="retry30")

# the parking queue: after three deaths, a human looks
ch.queue_declare(queue="orders.parking", durable=True)
ch.queue_bind(queue="orders.parking", exchange="orders.parking", routing_key="parked")

def on_message(ch, method, props, body):
    deaths = (props.headers or {}).get("x-death") or []
    count = sum(d.get("count", 0) for d in deaths)
    if count >= 3:
        ch.basic_publish(exchange="orders.parking", routing_key="parked", body=body,
                         properties=pika.BasicProperties(delivery_mode=2, headers=props.headers))
        ch.basic_ack(method.delivery_tag)
        print("parked after", count, "deaths")
        return
    ch.basic_nack(method.delivery_tag, requeue=False)   # dead letters into retry30

ch.basic_consume(queue="orders.work", on_message_callback=on_message)
ch.start_consuming()""",
})

C.append({
 "name": "Clustering, quorum queues and high availability",
 "lang": "python",
 "body": "A cluster shares exchange and queue definitions across nodes and lets clients reconnect to another node, but it does not by itself replicate a queue's contents. That is what quorum queues do: a queue whose messages are replicated to a majority of nodes by a Raft log, so a node loss does not lose the message and a leader change is a short pause rather than an outage. Quorum queues are always durable, cannot be exclusive or auto delete, and are the recommended type for anything that must survive. Classic mirrored queues, the older replication mechanism, are deprecated and should not be chosen for new work. Declare every queue as a quorum queue explicitly with x-queue-type, because the default type on a cluster is a per vhost policy decision you do not want to guess at. Publish and consume through a load balancer or a node list with reconnect and heartbeat enabled, and accept that a leader change can make a publish fail once: retry with the same message id and let the consumer deduplicate. Network partitions are the hard part, so prefer a pause on partition over automatic healing unless you can reason about split brain. The mistake people make is building a three node cluster, declaring plain classic queues, and calling it highly available when every queue still lives on exactly one node.",
 "code": """# declare quorum queues on purpose, and reconnect instead of restarting the process
import json, time, pika

PARAMS = pika.ConnectionParameters(
    host="rabbit.internal",
    port=5672,
    heartbeat=30,
    blocked_connection_timeout=30,
    connection_attempts=5,
    retry_delay=2,
)

def connect():
    while True:
        try:
            return pika.BlockingConnection(PARAMS)
        except pika.exceptions.AMQPConnectionError:
            print("cluster unreachable, retrying in 5s")
            time.sleep(5)

conn = connect()
ch = conn.channel()
ch.queue_declare(queue="orders.work", durable=True, arguments={
    "x-queue-type": "quorum",        # replicated by Raft, always durable
    "x-quorum-initial-group-size": 3,
})

def publish_with_retry(ch, body, message_id, attempts=5):
    props = pika.BasicProperties(delivery_mode=2, message_id=message_id)
    for attempt in range(1, attempts + 1):
        try:
            ch.basic_publish(exchange="orders", routing_key="work", body=body, properties=props)
            return True
        except (pika.exceptions.AMQPConnectionError, pika.exceptions.ChannelWrongStateError):
            print("leader change on attempt", attempt, "reconnecting")
            time.sleep(1)
    return False

print(publish_with_retry(ch, json.dumps({"order_id": "ord-1043"}).encode(), "ord-1043"))
conn.close()""",
})

C.append({
 "name": "Flow control, memory alarms and the publisher that must slow down",
 "lang": "python",
 "body": "RabbitMQ protects itself rather than dying. When memory crosses the high watermark, by default 40 percent of RAM, or free disk falls under the disk free limit, the broker raises an alarm and stops reading from publishing connections. Clients see the connection blocked, publishing stops, and heartbeats keep the connection alive so the producer does not think it is dead. That back pressure is the point: the alternative is an out of memory kill that loses everything in flight. Your producer has to cope, which means a publish timeout, a bounded retry, and a decision about what to do when the broker is blocked for minutes, usually spool to local disk or fail the request quickly rather than holding a thread. Setting a blocked_connection_timeout on the connection turns a blocked connection into an exception you can handle instead of a hang. Credit based flow control between nodes handles the internal case where one node cannot keep up with another, and it shows up as a publisher that suddenly writes slowly with no error at all. The numbers to watch are memory used against the watermark, disk free against the limit, and the publish rate against the deliver rate, because a growing gap is the queue telling you consumers are losing. The mistake people make is raising the watermark every time the alarm fires, which buys an hour and then loses the node.",
 "code": """# a producer that survives a blocked broker instead of hanging on it
import json, time, pika

class Blocked(Exception):
    pass

def make_connection():
    return pika.BlockingConnection(pika.ConnectionParameters(
        host="rabbit.internal",
        heartbeat=30,
        blocked_connection_timeout=30,   # a blocked connection raises instead of hanging
    ))

def publish(ch, payload, message_id, deadline_seconds=10):
    props = pika.BasicProperties(delivery_mode=2, message_id=message_id)
    deadline = time.time() + deadline_seconds
    while time.time() < deadline:
        try:
            ch.basic_publish(exchange="orders", routing_key="work", body=payload, properties=props)
            return "published"
        except (pika.exceptions.ConnectionBlockedTimeout,
                pika.exceptions.StreamLostError):
            time.sleep(0.5)               # broker is under an alarm, wait it out briefly
    return "spooled to local disk, alert raised"

conn = make_connection()
ch = conn.channel()
print(publish(ch, json.dumps({"order_id": "ord-1044"}).encode(), "ord-1044"))
conn.close()""",
})

C.append({
 "name": "The management UI and the numbers that matter",
 "lang": "bash",
 "body": "The management UI answers one question faster than any dashboard: is the backlog growing because nobody is consuming, or because consumers are consuming and failing? Read ready, unacked and total together. Ready climbing with consumers attached and a healthy deliver rate means the consumers are too slow. Ready climbing with zero consumers means the binding broke or the consumer crashed and nobody noticed. Unacked stuck near the prefetch count means every handler is blocked on something downstream. Message age, the age of the oldest ready message, is the number to alert on, because depth alone cannot tell a queue that drains every minute from one that has been stuck since Tuesday. Redeliveries climbing means poison messages or handlers dying mid work. Consumer utilisation under one with a backlog means consumers are idle waiting on the broker and you need more of them or a higher prefetch. The UI is a debugging tool, not a monitoring system: scrape the same numbers from the HTTP API or the Prometheus plugin, and keep an eye on the node level alarms for memory and disk. The mistake people make is looking only at queue depth, seeing it flat, and missing that every message is being redelivered and dropped.",
 "code": """# the numbers, from the CLI and from the HTTP API, in a shape you can alert on
rabbitmqctl list_queues name type messages messages_ready messages_unacknowledged consumers

# message age and redeliveries per queue, the two that catch a stuck consumer
rabbitmqctl list_queues name messages consumers \\
  arguments.x-queue-type --formatter json

# the HTTP API, the same numbers with rates attached
curl -s -u "$RABBIT_USER:$RABBIT_PASS" \\
  "http://rabbit.internal:15672/api/queues/%2F/orders.work" \\
  | jq '{ready: .messages_ready, unacked: .messages_unacknowledged,
         consumers: .consumers, age_seconds: (.head_message_timestamp | .),
         deliver_rate: .message_stats.deliver_get_details.rate,
         redelivered: .message_stats.redeliver_details.rate}'

# node level alarms, the reason publishing suddenly stops
curl -s -u "$RABBIT_USER:$RABBIT_PASS" \\
  "http://rabbit.internal:15672/api/nodes" \\
  | jq '.[] | {name, mem_alarm: .mem_alarm, disk_alarm: .disk_free_alarm,
               mem_used: .mem_used, disk_free: .disk_free}'""",
})

C.append({
 "name": "Poison messages",
 "lang": "python",
 "body": "A poison message is one that can never be handled: a payload the schema rejects, a reference to a row that no longer exists, a bug that throws on that shape every time. Without a limit, a requeue loop turns one bad message into a consumer that does nothing else, and the queue looks busy while throughput is zero. There are two workable defences. Cap retries with the x-death count from dead lettering: when a message has died three times, publish it to a parking queue and alert, so a human can look and replay it after the fix. Or count attempts in a header on each retry and dead letter on the last one. Either way the consumer must distinguish retryable from permanent failures, because a database timeout should retry and a malformed body should not. The parking queue is the important half: a message that vanishes is worse than one that waits, and the alert on parking queue depth is how you learn a consumer has a bug before the customer does. Never requeue forever, and never silently drop on failure. The mistake people make is catching every exception and requeueing, which converts one bad message into a cluster wide incident as the loop spins on every consumer at once.",
 "code": """# retry with a ceiling, then park the message where a human will see it
import json, pika

MAX_ATTEMPTS = 3

def parse(body):
    order = json.loads(body)
    if "order_id" not in order:
        raise ValueError("order_id missing")
    return order

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()

def on_message(ch, method, props, body):
    headers = dict(props.headers or {})
    attempts = int(headers.get("x-attempts", 0))
    try:
        order = parse(body)
        print("handled", order["order_id"])
        ch.basic_ack(method.delivery_tag)
        return
    except ValueError as exc:
        reason = str(exc)
    attempts += 1
    if attempts < MAX_ATTEMPTS:
        headers["x-attempts"] = attempts
        headers["x-last-error"] = reason
        ch.basic_publish(exchange="orders.retry", routing_key="retry30", body=body,
                         properties=pika.BasicProperties(delivery_mode=2, headers=headers))
        print("retry", attempts, "for", props.message_id, "reason:", reason)
    else:
        headers["x-last-error"] = reason
        ch.basic_publish(exchange="orders.parking", routing_key="parked", body=body,
                         properties=pika.BasicProperties(delivery_mode=2, headers=headers))
        print("parked", props.message_id, "after", attempts, "attempts")
    ch.basic_ack(method.delivery_tag)     # the retry copy is published, so this one is done

ch.basic_qos(prefetch_count=20)
ch.basic_consume(queue="orders.work", on_message_callback=on_message)
ch.start_consuming()""",
})

C.append({
 "name": "Priority queues",
 "lang": "python",
 "body": "A priority queue lets a message jump ahead of the backlog. Declare the queue with x-max-priority set to a small number, typically five or ten, then publish with the priority property and the broker serves the highest priority available first. The number of levels is capped by the declaration and each level costs memory and CPU, so ten is plenty and two hundred and fifty five is a mistake. The critical detail is that priority only matters when there is a backlog: if consumers are idle, a message is delivered the moment it arrives regardless of priority, so priorities do nothing on a queue that keeps up. A low priority message that sits behind a stream of high priority ones can starve indefinitely, so give it an age based escape or move bulk work to its own queue. Classic queues support priorities directly; quorum queues gained priority support only in recent releases, so check your version before designing around it, and prefer two separate queues with different consumer counts when the distinction is coarse. The mistake people make is setting a priority on the message without declaring x-max-priority on the queue, which silently ignores it and leaves everyone convinced priorities are broken.",
 "code": """# priorities only bite when there is a backlog, and the queue must declare the levels
import json, pika

conn = pika.BlockingConnection(pika.ConnectionParameters("rabbit.internal", heartbeat=30))
ch = conn.channel()

ch.queue_declare(queue="orders.work", durable=True, arguments={
    "x-queue-type": "classic",
    "x-max-priority": 10,            # a small number of levels, fixed at declaration
})

def publish(ch, order_id, priority):
    ch.basic_publish(
        exchange="orders",
        routing_key="work",
        body=json.dumps({"order_id": order_id}).encode(),
        properties=pika.BasicProperties(delivery_mode=2, priority=priority, message_id=order_id),
    )

publish(ch, "ord-bulk-1", 1)        # backfill work
publish(ch, "ord-bulk-2", 1)
publish(ch, "ord-vip-1", 9)         # jumps ahead of the two above, if they are still queued

def on_message(ch, method, props, body):
    order = json.loads(body)
    print("served", order["order_id"], "priority", props.priority)
    ch.basic_ack(method.delivery_tag)

ch.basic_qos(prefetch_count=1)
ch.basic_consume(queue="orders.work", on_message_callback=on_message)
ch.start_consuming()""",
})

C.append({
 "name": "Streams and shovels",
 "lang": "bash",
 "body": "A stream is a different queue type with a different promise: it is an append only log that keeps messages after they are consumed, so several independent consumers can read the same data and a new consumer can start from the beginning. Consumers track an offset instead of removing messages, with x-stream-offset set to first, last, next or a timestamp, and retention is by size or age rather than by acknowledgement. That makes streams the right tool for an event log several services replay, and the wrong tool for a work queue where each message must be handled once by one worker. Super streams split a large stream into partitions by a hash of the routing key, which gives ordering per key and parallelism across keys. A shovel is a separate mechanism: a plugin that consumes from a source and republishes to a destination, on the same broker or a different one, which is how you migrate a queue between clusters, bridge two regions, or feed a queue from a broker you do not control. Shovels are configured as runtime parameters, so they survive restarts without a client process. The mistake people make is reaching for a stream to replace a work queue and then discovering that nothing stops two consumers from handling the same message.",
 "code": """# a stream that several services replay, and a shovel that bridges two brokers
rabbitmq-plugins enable rabbitmq_stream rabbitmq_shovel rabbitmq_shovel_management

# a stream: keep a week of events, let each consumer pick its own offset
rabbitmqadmin declare queue name=events.log durable=true \\
  arguments='{"x-queue-type":"stream","x-max-age":"7D","x-stream-max-segment-size-bytes":104857600}'

# consumer A reads history from the beginning, consumer B only new events
rabbitmqadmin get queue=events.log ackmode=reject_requeue_true count=10 \\
  arguments='{"x-stream-offset":"first"}'
rabbitmqadmin get queue=events.log ackmode=reject_requeue_true count=10 \\
  arguments='{"x-stream-offset":"next"}'

# a shovel: orders from the old cluster into the new one, running inside the broker
rabbitmqctl set_parameter shovel orders-bridge '{
  "src-uri": "amqp://svc-shovel:$SHOVEL_PASS@old-rabbit.internal",
  "src-queue": "orders.work",
  "dest-uri": "amqp://svc-shovel:$SHOVEL_PASS@new-rabbit.internal",
  "dest-queue": "orders.work",
  "src-delete-after": "never",
  "ack-mode": "on-confirm",
  "prefetch-count": 100
}'

rabbitmqctl list_parameters -p / | grep shovel
rabbitmqctl eval 'rabbit_shovel_status:status().'""",
})

C.append({
 "name": "Security: vhosts, users, TLS",
 "lang": "bash",
 "body": "A vhost is a namespace: exchanges, queues and bindings with the same name in two vhosts are different objects, and permissions are granted per vhost. That is the isolation boundary, so give each environment and each tenant group its own vhost rather than trying to separate them with naming conventions. A user gets three permissions per vhost, configure, write and read, each a regular expression matched against the resource name: write is publishing, read is consuming, configure is declaring or deleting. Grant a service user the narrowest regex that covers its own queues, not the catch all dot star that every tutorial shows. The guest account exists for local development and is restricted to localhost by default, which is a safety net, not a plan: delete it or leave it alone and never ship it. Use TLS on port 5671 with peer verification and a real certificate chain, and use client certificates when you want mutual authentication instead of a password in an environment variable. Tags decide what a user can do in the management UI, so a monitoring user gets the monitoring tag and nothing else. The mistake people make is one shared user with full permissions across every vhost, which means a leak in a test service is a full production compromise and no audit trail tells you which service did it.",
 "code": """# one vhost per environment, one user per service, narrow regexes, TLS on 5671
rabbitmqctl add_vhost orders-prod
rabbitmqctl add_vhost orders-staging

rabbitmqctl add_user svc-billing "$(openssl rand -base64 32)"
rabbitmqctl add_user svc-monitor "$(openssl rand -base64 32)"

# configure, write, read: regexes over resource names, not the catch all
rabbitmqctl set_permissions -p orders-prod svc-billing \\
  '^billing\\..*' '^billing\\..*|^orders$' '^billing\\..*'
rabbitmqctl set_permissions -p orders-prod svc-monitor '^$' '^$' '^$'
rabbitmqctl set_user_tags svc-monitor monitoring

# the guest account is localhost only; do not build on it
rabbitmqctl delete_user guest

# TLS: server certificate plus peer verification, and optionally client certs
cat > /etc/rabbitmq/rabbitmq.conf <<'CONF'
listeners.ssl.default = 5671
ssl_options.cacertfile = /etc/rabbitmq/certs/ca.pem
ssl_options.certfile   = /etc/rabbitmq/certs/server.pem
ssl_options.keyfile    = /etc/rabbitmq/certs/server-key.pem
ssl_options.verify     = verify_peer
ssl_options.fail_if_no_peer_cert = false
auth_mechanisms.1 = EXTERNAL
auth_mechanisms.2 = PLAIN
CONF

rabbitmqctl list_permissions -p orders-prod
rabbitmqctl status | grep -A3 listeners""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "One shared user with full permissions on every vhost",
  "wrong": "Every service authenticates as the same administrator user with configure, write and read set to the catch all regex on the default vhost, and the password sits in a shared config file.",
  "right": "One vhost per environment, one user per service, permissions scoped to that service's own queue and exchange names, and TLS with peer verification in front of it.",
  "why": "A shared user means a leak anywhere is a compromise everywhere, and no log line tells you which service published the bad message. The vhost boundary is the only isolation RabbitMQ gives you.",
 },
 {
  "title": "Requeueing every failure forever",
  "wrong": "The handler catches every exception and calls basic_nack with requeue true, so a malformed message spins between the broker and the consumer thousands of times a second.",
  "right": "Separate retryable from permanent failures, cap attempts with the x-death count or an attempts header, and dead letter to a parking queue that alerts on depth.",
  "why": "One poison message consumes every consumer's capacity and looks like high throughput in the metrics, because deliveries and redeliveries are both climbing.",
 },
 {
  "title": "A durable queue with transient messages",
  "wrong": "The queue is declared durable, the exchange is durable, and basic_publish is called with no properties, so every message is delivery mode one and disappears on restart.",
  "right": "Durable queue, persistent messages with delivery mode two, quorum queues for anything critical, and publisher confirms so the producer knows the broker took it.",
  "why": "Durability is three separate promises. Any one of them missing means the queue survives the restart and the messages do not.",
 },
])

PAGE["interview"].extend([
 {"q": "A queue has a growing backlog but consumers are attached. How do you find the cause?",
  "a": "Compare ready and unacked against the deliver rate. If ready grows while the deliver rate is flat and unacked sits at the prefetch count, the handlers are blocked downstream, so look at the database or the API they call. If the deliver rate is high but messages keep coming back, look at the redelivery rate for poison messages. Consumer utilisation tells you whether the consumers are actually busy or idle waiting on the broker."},
 {"q": "How do you make a queue survive the loss of a node?",
  "a": "Use a quorum queue, declared with x-queue-type quorum, which replicates through a Raft log to a majority of nodes and only confirms a publish once a majority has it. Classic queues, mirrored or not, do not give you that in current versions. Clients also need a node list or a load balancer with reconnection and heartbeats, because a leader change can fail a publish once."},
 {"q": "Why does a poison message take down a consumer fleet?",
  "a": "Because requeue puts the message back at the head of the queue and the broker redelivers it immediately to whichever consumer is free, so one bad payload can occupy every consumer at once while delivery counts look healthy. The fix is a retry ceiling with a parking queue and an alert, plus separating permanent from transient failures so only real retries retry."},
 {"q": "When would you use a stream instead of a queue?",
  "a": "When several independent consumers need the same events, or a new consumer needs to replay history, because a stream keeps messages after delivery and each consumer tracks its own offset. A queue deletes on acknowledgement and is built for work that one worker handles once. Streams also give ordering per key through super stream partitions, which a queue only approximates."},
 {"q": "How do you set up a retry delay in RabbitMQ without an external scheduler?",
  "a": "A retry queue with a message TTL and a dead letter exchange pointing back at the work exchange. The message waits out the TTL, expires, and is republished to the work queue, which gives you a fixed delay per queue. The x-death header carries the attempt count so the handler can park the message after a ceiling. Per-message TTL is only evaluated at the head of the queue, so use one retry queue per delay length."},
 {"q": "What does prefetch actually control, and what goes wrong at each extreme?",
  "a": "It caps unacked deliveries per consumer. Prefetch one gives fair round robin and low memory but can leave a consumer idle between fast messages. A very high prefetch keeps every consumer busy but piles messages into memory and makes one slow consumer hold a large slice of the queue. Zero means unlimited, which lets a single consumer grab the whole queue and makes failure recovery slow."},
 {"q": "How do you migrate a queue from one cluster to another with no downtime?",
  "a": "Run a shovel from the old queue to the new one, configured as a runtime parameter with ack-mode on-confirm so a message is only removed from the source after the destination confirms it. Point new producers at the new cluster, let the shovel drain the old queue, then remove it. Consume from both during the overlap, or drain the old queue into the new one before moving consumers."},
 {"q": "Why is one shared administrator user a bad idea, and what do you replace it with?",
  "a": "It makes every service a full compromise of every vhost and leaves you with no way to attribute an action. Replace it with a vhost per environment, a user per service, permissions scoped to that service's own names with explicit regexes, tags limited to what the user needs, TLS with peer verification, and client certificates where you want mutual auth without a shared password."},
])

INTERVIEW_KINDS.extend(["debugging", "system design", "debugging", "practical", "practical", "practical", "system design", "fundamentals"])

PAGE["concepts"][7]["code"] = PAGE["concepts"][7]["code"].replace(
    "age_seconds: (.head_message_timestamp | .),", "oldest_message: .head_message_timestamp,")
