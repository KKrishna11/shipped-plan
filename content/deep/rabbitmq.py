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
 'concepts': [
  {'name': 'Exchanges, queues and bindings',
   'body': 'A producer never publishes to a queue: it publishes to an exchange with a routing key, and bindings decide which queues get a copy. That indirection is the point, because it lets routing change without touching the producer. A queue holds messages until a consumer takes them, and it has its own depth, consumers and policies. The default exchange routes by queue name, which is convenient for a demo and a trap in production because it bypasses the routing model entirely.',
   'lang': 'python',
   'code': """import pika
conn = pika.BlockingConnection(pika.ConnectionParameters("localhost"))
ch = conn.channel()

ch.exchange_declare(exchange="orders", exchange_type="topic", durable=True)
ch.queue_declare(queue="orders.billing", durable=True)
ch.queue_bind(queue="orders.billing", exchange="orders", routing_key="order.*")

ch.basic_publish(exchange="orders", routing_key="order.placed",
                 body=payload,
                 properties=pika.BasicProperties(delivery_mode=2))   # persistent"""},
  {'name': 'Exchange types: direct, topic, fanout, headers',
   'body': 'A direct exchange matches the routing key exactly, which is the right choice for a fixed set of event types. A topic exchange matches a pattern with dot-separated words and wildcards, which is how you route by hierarchy like order.placed.eu. A fanout exchange ignores the key and copies to every bound queue, which is the cheapest way to broadcast. A headers exchange matches on message headers, rarely needed and slower. Choosing topic when direct would do adds nothing but a pattern to debug. Whatever the type, the topology is code: exchanges, queues and bindings belong in a declaration step in the deploy, because a binding clicked into production by hand disappears the next time the environment is rebuilt.',
   'lang': 'python',
   'code': """ch.exchange_declare(exchange="events", exchange_type="topic", durable=True)
ch.queue_declare(queue="eu-orders", durable=True)
ch.queue_bind(queue="eu-orders", exchange="events", routing_key="order.*.eu")

# order.placed.eu   -> matches
# order.placed.us   -> does not
# order.refunded.eu -> matches

# A fanout exchange: every bound queue gets a copy, routing key ignored
ch.exchange_declare(exchange="broadcast", exchange_type="fanout", durable=True)"""},
  {'name': 'Acknowledgements, redelivery and prefetch',
   'body': 'A consumer acknowledges a message after processing it. Without an ack, the message stays unacked; if the consumer connection drops, it is requeued. That gives at-least-once delivery, so a crash between the work and the ack produces a duplicate. Prefetch (basic_qos) caps how many unacked messages a consumer holds, which is the fairness control: with prefetch 1, work spreads evenly; with no limit, one consumer can take a thousand messages and process them slowly while others idle.',
   'lang': 'python',
   'code': """ch.basic_qos(prefetch_count=10)   # fair dispatch and bounded memory

def on_message(ch, method, properties, body):
    try:
        handle_once(body)         # idempotent: redelivery is normal
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception:
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)   # to the DLX

ch.basic_consume(queue="orders.billing", on_message_callback=on_message)
ch.start_consuming()"""},
  {'name': 'Durability: queues, messages and publisher confirms',
   'body': 'Three separate things must be true for a message to survive a broker restart: the queue is durable, the message is published as persistent, and the publish was confirmed. A durable queue with a transient message loses the message; a persistent message to a non-durable queue loses the queue. Publisher confirms are how the producer learns that the broker took responsibility, and without them a publish is fire and forget, which is fine for metrics and wrong for orders.',
   'lang': 'python',
   'code': """ch.queue_declare(queue="orders.billing", durable=True)   # 1. durable queue
ch.confirm_delivery()                                     # 3. confirms on

ch.basic_publish(exchange="orders", routing_key="order.placed", body=payload,
                 properties=pika.BasicProperties(delivery_mode=2))   # 2. persistent
# With confirm_delivery, a publish that the broker did not accept raises,
# so the producer can retry instead of assuming success."""},
  {'name': 'Dead lettering, TTL and retry queues',
   'body': 'A queue can be configured with a dead letter exchange: a message that is rejected without requeue, or that expires, or that exceeds the queue length limit, is republished there. That is how you build a retry ladder: a work queue, a delay queue with a TTL that dead letters back to the work queue, and a final dead letter queue for messages that keep failing. Without it, a nacked message either loops forever or disappears, and neither is a policy you chose.',
   'lang': 'python',
   'code': """# A delay queue: messages expire after 30s and dead letter back to the work queue
ch.queue_declare(queue="orders.retry.30s", durable=True, arguments={
    "x-message-ttl": 30000,
    "x-dead-letter-exchange": "",
    "x-dead-letter-routing-key": "orders.billing",
})

# The work queue sends failures to the retry queue instead of requeueing
ch.queue_declare(queue="orders.billing", durable=True, arguments={
    "x-dead-letter-exchange": "orders.dlx",
    "x-dead-letter-routing-key": "orders.retry.30s",
})"""},
  {'name': 'Clustering, quorum queues and high availability',
   'body': 'A RabbitMQ cluster shares exchanges and bindings, not queues: a classic mirrored queue replicates a queue to other nodes, and quorum queues use a Raft-based replicated log instead. Quorum queues are the default recommendation for anything that must survive a node loss, at the cost of more disk and a leader per queue. A cluster is not a load balancer either: a queue lives on one node, so its throughput is that node throughput, and the clients should connect to the node hosting the queue or let the library find it.',
   'lang': 'python',
   'code': """# A quorum queue: replicated, survives a node loss, more disk
ch.queue_declare(queue="payments", durable=True, arguments={
    "x-queue-type": "quorum",
})

# What the cluster looks like from the outside
# rabbitmqctl cluster_status
# rabbitmqctl list_queues name type messages consumers
# rabbitmqctl list_queues name slave_pids synchronised_slave_pids   # classic mirrors"""},
  {'name': 'Flow control, memory alarms and the publisher that must slow down',
   'body': 'RabbitMQ pushes back when it is in trouble: a memory or disk alarm blocks publishers, and a queue that cannot keep up slows its consumers through credit-based flow control. That is correct behaviour and it looks like a hang from the application side, because publishes stop returning. The producer needs a timeout and a bounded buffer, and someone needs an alarm on the alarm: a broker in flow control with no dashboard is a mystery outage. A queue length limit with a dead letter overflow is the other half, because an unbounded queue is what reaches the watermark in the first place.',
   'lang': 'python',
   'code': """# Producer side: never publish without a timeout and a bound
params = pika.ConnectionParameters("broker", blocked_connection_timeout=10,
                                   heartbeat=30, socket_timeout=10)
# A publish that blocks means the broker is in a memory or disk alarm.
# rabbitmqctl status | grep -i alarm
# rabbitmqctl list_queues name messages_ready messages_unacknowledged"""},
  {'name': 'The management UI and the numbers that matter',
   'body': 'The management plugin gives you queues, connections, channels and rates, and four numbers tell most of the story: ready (waiting), unacked (in flight), incoming and deliver rates. Ready growing with a stable deliver rate means consumers cannot keep up. Unacked growing means consumers are stuck or prefetch is too high. A queue with consumers and no deliver rate means a consumer is blocked on something else. Message rates matter more than totals, because a total hides whether the queue is draining.',
   'lang': 'bash',
   'code': """# The four numbers, per queue
rabbitmqctl list_queues name messages_ready messages_unacknowledged consumers

# Rates come from the management API
curl -s -u guest:guest http://localhost:15672/api/queues/%2F/orders.billing \\
  | jq '{ready: .messages_ready, unacked: .messages_unacknowledged,
         in: .message_stats.publish_details.rate, out: .message_stats.deliver_get_details.rate}'"""},
 ],
 'worked': [
  {'title': 'Routing order events without touching the producer',
   'problem': 'Three consumers need order events: billing needs all of them, the EU service needs only EU orders, and an audit service needs everything. Adding a consumer currently means changing the publisher.',
   'steps': [
    {'text': 'Publish to a topic exchange with a hierarchical routing key.',
     'code': """basic_publish(exchange="orders", routing_key="order.placed.eu", ...)"""},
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
     'code': """basic_publish(..., properties=BasicProperties(delivery_mode=1))   # transient"""},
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
     'code': """-- unacked per consumer: 10 / 10 instead of 1000 / 3"""},
    {'text': 'Consider a separate queue for the slow work instead of one queue for both.',
     'code': """-- different queues, different consumers, different prefetch"""}],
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
   'wrong': """basic_publish(exchange="", routing_key="orders.billing", ...)""",
   'right': """basic_publish(exchange="orders", routing_key="order.placed", ...)""",
   'why': 'The default exchange routes by queue name, so the producer is hard-wired to a queue and every consumer change becomes a producer change. You catch it in review: an empty exchange name in application code is the signature.'},
  {'title': 'Durable queue, transient messages',
   'wrong': """queue_declare(durable=True); BasicProperties(delivery_mode=1)""",
   'right': """queue_declare(durable=True); BasicProperties(delivery_mode=2); confirm_delivery()""",
   'why': 'Durability is three separate flags and all three are needed, so a restart discards the messages even though the queue comes back. You catch it by restarting the broker with a message in the queue and checking it is still there.'},
  {'title': 'No prefetch',
   'wrong': """basic_consume(...)   # unbounded unacked messages per consumer""",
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
    'code': """basic_publish(..., properties=BasicProperties(delivery_mode=1))   # transient"""},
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
    'code': """basic_publish(exchange="orders", routing_key="order.placed.eu", ...)"""},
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
