# -*- coding: utf-8 -*-
"""Deep page: AWS SNS."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS SNS',
 'standfirst': 'A topic that fans a message out to every subscriber, where the filter policy is what keeps you from waking up eleven services.',
 'what': {
  'plain': 'Amazon Simple Notification Service is a publish-subscribe service: you publish a message to a topic, and every subscription on that topic receives it. A subscription can be an SQS queue, a Lambda function, an HTTPS endpoint, an email address, an SMS number or a mobile push endpoint. Messages can carry attributes, and a subscription can have a filter policy that drops messages whose attributes do not match. It is a push service, not a queue: nothing is stored for a subscriber that is not there.',
  'picture': 'A team publishes order events to an SNS topic with six subscribers: billing, email, analytics, a mobile push, an SMS alert and a partner webhook. A refund event arrives and wakes all six, including the SMS alert that only cares about failures. The fix is a filter policy on the alert subscription, and the fix costs nothing at publish time.',
  'aside': 'The thing to internalise: SNS is fan-out, not a queue. If a subscriber is down, the message is retried and then dropped unless the subscriber is an SQS queue with its own retention, which is why fan-out to queues is the standard pattern.',
 },
 'why': {
  'problem': 'One event needs to reach several independent consumers, some of which are slow, some unreliable, and some outside your account. Calling them from the producer couples it to each one, and a single failing consumer makes the producer handle retries it should not know about.',
  'before': 'Before SNS, the usual approach was a table of subscribers in the database with a worker looping over them, or direct HTTP calls with a retry list. Both work until the subscriber list grows and one endpoint is slow, and then the producer is in the business of managing other teams failures.',
  'aside': 'What you accept: no storage for a subscriber that is not listening, delivery attempts that end in a dead letter rather than a queue, and a fan-out that costs nothing until you need ordering, which changes the topic type.',
 },
 'concepts': [
  {'name': 'Topics, subscriptions and the publish-subscribe model',
   'body': 'A topic is a named channel. A subscription is one endpoint bound to that topic with a protocol, an optional filter policy and a redrive policy for failures. Publishing returns a message id and the message goes to every subscription that matches. There is no cursor and no retention: a subscriber that is down for an hour does not receive the messages from that hour unless it is a queue holding them. That single fact decides most architectures built on SNS.',
   'lang': 'python',
   'code': """import boto3
sns = boto3.client("sns", region_name="ap-south-1")

topic = sns.create_topic(Name="orders")["TopicArn"]

# A subscription per endpoint, each with its own protocol and policy
sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=queue_arn,
              Attributes={"RawMessageDelivery": "true"})
sns.subscribe(TopicArn=topic, Protocol="lambda", Endpoint=function_arn)
sns.subscribe(TopicArn=topic, Protocol="https", Endpoint="https://partner.example.com/hook")"""},
  {'name': 'Message attributes and subscription filter policies',
   'body': 'A message attribute is a typed key-value pair sent alongside the body. A filter policy on a subscription is a JSON document over those attributes, and a message that does not match is not delivered to that subscription at all. That is the mechanism that stops every consumer being woken for every event, and it costs nothing on the publisher side. The catch: the filter only sees attributes, not the message body, so anything you want to route on has to be promoted to an attribute at publish time.',
   'lang': 'python',
   'code': """sns.publish(TopicArn=topic, Message=json.dumps(event),
    MessageAttributes={
        "event_type": {"DataType": "String", "StringValue": "order.failed"},
        "region":     {"DataType": "String", "StringValue": "ap-south-1"},
        "amount":     {"DataType": "Number", "StringValue": "1299"},
    })

# Only failures in this region reach the alert subscription
sns.set_subscription_attributes(SubscriptionArn=alert_sub_arn,
    AttributeName="FilterPolicy",
    AttributeValue=json.dumps({"event_type": ["order.failed"], "region": ["ap-south-1"]}))"""},
  {'name': 'Fan-out to SQS queues',
   'body': 'The standard pattern is a topic with one SQS queue per consumer, each with its own retention, dead letter queue and visibility timeout. A queue holds messages while the consumer is down, so the fan-out survives an outage, and the consumer controls its own pace. Raw message delivery avoids the SNS envelope so the queue receives the body as published, which matters when the consumer is not expecting the extra JSON layer. Without that setting, consumers must unwrap the message from an envelope.',
   'lang': 'python',
   'code': """# A queue per consumer, subscribed to the topic, with raw delivery
sns.subscribe(TopicArn=topic, Protocol="sqs", Endpoint=billing_queue_arn,
              Attributes={"RawMessageDelivery": "true",
                          "FilterPolicy": json.dumps({"event_type": ["order.placed"]})})

# The queue needs a policy that lets the topic write to it, or nothing arrives
sqs.set_queue_attributes(QueueUrl=billing_queue_url, Attributes={"Policy": json.dumps({
    "Version": "2012-10-17",
    "Statement": [{"Effect": "Allow", "Principal": {"Service": "sns.amazonaws.com"},
                   "Action": "sqs:SendMessage", "Resource": billing_queue_arn,
                   "Condition": {"ArnEquals": {"aws:SourceArn": topic}}}]})})"""},
  {'name': 'Delivery retries and endpoint failures',
   'body': 'Delivery to HTTPS, Lambda and email is retried on a schedule that AWS controls, with backoff over hours for some protocols. For a queue, delivery is a single write and the queue own retention does the rest. The important asymmetry: a failing HTTP endpoint is retried for a long time and then dropped, so a partner webhook that is down for a day loses events, while a queue-based subscriber loses nothing. That is the argument for putting a queue in front of anything that matters.',
   'lang': 'python',
   'code': """# Retries are managed by SNS: they are not a setting you tune per message.
# What you control is where a failed delivery ends up, and whether the
# subscriber is a queue that can absorb an outage.
sns.set_subscription_attributes(SubscriptionArn=http_sub_arn,
    AttributeName="DeliveryPolicy",
    AttributeValue=json.dumps({
        "healthyRetryPolicy": {"numRetries": 10, "minDelayTarget": 20,
                               "maxDelayTarget": 600, "backoffFunction": "exponential"},
        "throttlePolicy": {"maxReceivesPerSecond": 5}}))"""},
  {'name': 'Dead letter queues for subscriptions',
   'body': 'A subscription can have a redrive policy that sends messages it could not deliver to an SQS dead letter queue. That is the only way to find out what was lost: without it, a failed delivery is a metric that goes up and a message that is gone. The dead letter queue needs its own alarm, because a DLQ that fills quietly is the same as no DLQ. Note that the redrive policy is on the subscription, so each subscriber gets its own failure bin rather than one shared one.',
   'lang': 'python',
   'code': """dlq_arn = sqs.create_queue(QueueName="orders-subscription-dlq")["QueueAttributes"]["QueueArn"]
sqs.set_queue_attributes(QueueUrl=dlq_url, Attributes={"Policy": json.dumps({...})})

sns.set_subscription_attributes(SubscriptionArn=http_sub_arn,
    AttributeName="RedrivePolicy",
    AttributeValue=json.dumps({"deadLetterTargetArn": dlq_arn}))

# An alarm on ApproximateNumberOfMessagesVisible > 0 is the point of having it
cloudwatch.put_metric_alarm(AlarmName="sns-dlq-not-empty", Namespace="AWS/SQS",
    MetricName="ApproximateNumberOfMessagesVisible", Dimensions=[{"Name": "QueueName", "Value": "orders-subscription-dlq"}],
    Statistic="Maximum", Period=300, EvaluationPeriods=1, Threshold=0,
    ComparisonOperator="GreaterThanThreshold", AlarmActions=[topic_arn])"""},
  {'name': 'Protocols: HTTPS, email, SMS and mobile push',
   'body': 'The same topic can deliver to wildly different endpoints. HTTPS needs a confirmed subscription and a fast 2xx; email is useful for alerts and useless for a pipeline; SMS is per message and per country, with costs and rules that surprise people; mobile push goes through platform endpoints that expire when an app is reinstalled. Each protocol has its own failure mode, so a topic that mixes them needs the filter policies to keep the noisy ones quiet and the retry behaviour understood per protocol.',
   'lang': 'python',
   'code': """# An HTTPS subscription has to be confirmed before it receives anything
sub = sns.subscribe(TopicArn=topic, Protocol="https", Endpoint="https://ops.example.com/hook",
                    ReturnSubscriptionArn=True)
# Pending confirmation: the endpoint receives a SubscriptionConfirmation it must GET.
sns.get_subscription_attributes(SubscriptionArn=sub["SubscriptionArn"])["Attributes"]["PendingConfirmation"]

# SMS is per phone number, with a per-country cost and a spend limit per account
sns.subscribe(TopicArn=topic, Protocol="sms", Endpoint="+9199XXXXXX10",
              Attributes={"FilterPolicy": json.dumps({"severity": ["critical"]})})"""},
  {'name': 'FIFO topics and ordering',
   'body': 'Standard topics deliver at least once and in no particular order. A FIFO topic delivers in order within a message group and deduplicates on a message deduplication id, at a lower throughput than a standard topic. Ordering is per message group id, so a group id per entity is how you get per-order order without serialising the whole stream. FIFO topics can only fan out to FIFO queues, which means every subscriber inherits the same ordering and throughput constraints.',
   'lang': 'python',
   'code': """fifo = sns.create_topic(Name="orders.fifo", Attributes={"FifoTopic": "true",
    "ContentBasedDeduplication": "true"})["TopicArn"]

sns.publish(TopicArn=fifo, Message=json.dumps(event),
    MessageGroupId=f"order-{order_id}",          # order within this group only
    MessageDeduplicationId=f"{order_id}-{version}")   # a repeat is dropped"""},
  {'name': 'Limits, cost, and when EventBridge is the better fit',
   'body': 'SNS is priced per request and per delivery, with a free tier, and the limits that matter in practice are the message size and the number of subscriptions per topic. It is the cheapest way to fan out to many endpoints. EventBridge is the better fit when you need content-based routing rules on the body, schema discovery, archive and replay, or routing across many event types with a bus; it costs more per event and removes a lot of filter-policy plumbing in exchange.',
   'lang': 'python',
   'code': """# SNS: fan-out, attributes, filter policies, very cheap per delivery
# EventBridge: rules on the whole event body, archive and replay, a bus of many types

# The decision in one line: if the routing decision needs the message body,
# EventBridge expresses it; if attributes are enough, SNS is cheaper and simpler.
events = boto3.client("events")
events.put_rule(Name="only-failed-orders", EventBusName="default",
    EventPattern=json.dumps({"detail-type": ["order"], "detail": {"status": ["failed"]}}))"""},
 ],
 'worked': [
  {'title': 'Fan-out to four consumers, only two of which care',
   'problem': 'An order topic has four subscribers: billing, analytics, an SMS alert for failures and a partner webhook. The SMS alert fires on every event, and the partner only wants large orders.',
   'steps': [
    {'text': 'Promote the routing fields to message attributes at publish time.',
     'code': """MessageAttributes={"event_type": {...}, "amount": {"DataType": "Number", "StringValue": "1299"}}"""},
    {'text': 'Give each subscription a filter policy instead of filtering in code.',
     'code': """{"event_type": ["order.failed"]}   # SMS
{"amount": [{"numeric": [">=", 1000]}]}   # partner"""},
    {'text': 'Put a queue in front of each consumer that must not lose messages.',
     'code': """sns.subscribe(Protocol="sqs", Endpoint=q_arn, Attributes={"RawMessageDelivery": "true"})"""},
    {'text': 'Verify with a test publish per event type, and count deliveries per subscription.',
     'code': """NumberOfMessagesPublished vs NumberOfNotificationsDelivered per subscription"""}],
   'final': 'One publish, four subscriptions, two filters, two queues. The alert subscriber sees only failures and the partner only large orders, and neither had to change the producer.'},
  {'title': 'An HTTPS subscriber that silently lost a day of events',
   'problem': 'A partner endpoint returned 500 for a day during their migration. SNS retried on its schedule, gave up, and the partner asked why the events stopped. There was no dead letter queue on that subscription.',
   'steps': [
    {'text': 'Confirm the shape: retries ended and the messages were dropped.',
     'code': """NumberOfNotificationsFailed per subscription"""},
    {'text': 'Add a dead letter queue and a redrive policy to the subscription.',
     'code': """RedrivePolicy={"deadLetterTargetArn": dlq_arn}"""},
    {'text': 'Alarm on the DLQ being non-empty, not on the failure count alone.',
     'code': """ApproximateNumberOfMessagesVisible > 0 for 5 minutes"""},
    {'text': 'For the partner, replace the direct HTTPS subscription with a queue and a forwarder you control.',
     'code': """topic -> SQS -> forwarder -> partner   # retries and retention on your side"""}],
   'final': 'The DLQ turned a silent loss into a visible one, and the queue in front of the partner turned their outage into a backlog instead of a gap.'},
  {'title': 'Ordering per order id without a FIFO bottleneck',
   'problem': 'Two updates to the same order arrived out of order and the second overwrote the first. A FIFO topic for everything would serialise all orders through one lane.',
   'steps': [
    {'text': 'Use a FIFO topic and put the entity in the message group id.',
     'code': """MessageGroupId=f"order-{order_id}\""""},
    {'text': 'Deduplicate on a business version, not a random id.',
     'code': """MessageDeduplicationId=f"{order_id}-{version}\""""},
    {'text': 'Remember that subscribers must be FIFO queues too.',
     'code': """subscribe(Protocol="sqs", Endpoint=fifo_queue_arn)"""},
    {'text': 'Measure throughput per group, because one hot entity serialises itself.',
     'code': """-- a single order at 300 messages/s hits the per-group ceiling"""}],
   'final': 'Ordering scoped to the entity, deduplication on a version, and the throughput cost visible per group. A FIFO topic is a decision about one entity, not about the whole system.'},
  {'title': 'Moving from direct calls to fan-out',
   'problem': 'A checkout service calls billing, email and analytics over HTTP. An email outage fails checkout, and adding a fourth consumer means a code change and a deploy.',
   'steps': [
    {'text': 'Introduce a topic and publish once, after the order is committed.',
     'code': """sns.publish(TopicArn=topic, Message=..., MessageAttributes=...)"""},
    {'text': 'Give each consumer a queue and a subscription, so an outage becomes a backlog.',
     'code': """topic -> billing queue, email queue, analytics queue"""},
    {'text': 'Keep the producer honest: publish after commit, and make the publish failure visible.',
     'code': """-- outbox row written in the same transaction, published by a relay"""},
    {'text': 'Retire the direct calls one at a time, watching the queue depth as you go.',
     'code': """ApproximateNumberOfMessagesVisible per queue"""}],
   'final': 'Fan-out moved the consumer failures out of the checkout path, and the outbox pattern kept the publish from becoming the new single point of failure.'},
 ],
 'mistakes': [
  {'title': 'Using SNS where a queue was needed',
   'wrong': """sns.subscribe(Protocol="https", Endpoint=worker_url)   # worker can be down""",
   'right': """topic -> SQS -> worker   # the queue holds messages during an outage""",
   'why': 'SNS does not store for a subscriber that is not there: it retries and then drops. You catch it as a subscriber that misses a window after a deploy, with a failure metric that looks like a blip rather than a data loss.'},
  {'title': 'Filtering in the consumer instead of the subscription',
   'wrong': """every consumer receives every event and discards most of them""",
   'right': """FilterPolicy on the subscription, attributes on the publish""",
   'why': 'Delivering messages a consumer will throw away costs invocations, wakes services for nothing, and hides which consumer actually cares about what. You catch it by looking at delivered counts per subscription: they are identical, which they should not be.'},
  {'title': 'Forgetting the queue policy',
   'wrong': """sns.subscribe(Protocol="sqs", Endpoint=queue_arn)   # and nothing arrives""",
   'right': """queue policy allowing sns.amazonaws.com with aws:SourceArn = topic""",
   'why': 'The subscription exists and delivery silently fails the authorization check, so the topic looks healthy and the queue stays empty. You catch it with a test publish and an empty queue, which is why the queue policy belongs in the same change as the subscription.'},
  {'title': 'No dead letter queue on the subscription',
   'wrong': """deliveries fail, retries end, messages are gone""",
   'right': """RedrivePolicy with a DLQ, and an alarm when the DLQ is not empty""",
   'why': 'The only record of a failed delivery is a metric, so a day of lost events looks like a chart that went up. You catch it the day someone asks why their data stopped, which is too late to recover it.'},
  {'title': 'Choosing FIFO for the whole system to fix one ordering bug',
   'wrong': """one FIFO topic for all events because one entity needed order""",
   'right': """ordering scoped to the entity, or a standard topic with idempotent consumers""",
   'why': 'A FIFO topic has lower throughput, forces FIFO queues on every subscriber, and serialises per message group, so one hot entity limits itself. You catch it as a throughput ceiling you cannot raise without re-architecting the fan-out.'},
 ],
 'interview': [
  {'q': 'What is the difference between SNS and SQS?',
   'a': 'SNS is push fan-out with no storage: a message goes to every matching subscription, and a subscriber that is down misses it after the retries end. SQS is a queue with storage: one consumer takes a message, it is retained until it is deleted or expires, and a consumer that is down leaves a backlog. The standard architecture uses both: a topic fans out to one queue per consumer.'},
  {'q': 'How does a subscription filter policy work?',
   'a': 'It is a JSON document matched against the message attributes, and a message that does not match is not delivered to that subscription at all. So the routing happens before delivery, at no cost to the publisher. The constraint is that it sees attributes only, not the body, so anything you want to route on must be published as an attribute.'},
  {'q': 'Why put a queue between a topic and a consumer?',
   'a': 'Because SNS does not store messages for a subscriber that is not listening. A queue holds them, gives you retention you control, a dead letter queue, a visibility timeout and a natural place to scale consumers. It also decouples the consumer rate from the delivery rate, which is what makes an outage a backlog instead of a gap.'},
  {'q': 'What happens to a message that cannot be delivered?',
   'a': 'SNS retries on its schedule, which for HTTPS and Lambda is over hours with backoff, and then gives up. If the subscription has a redrive policy, the message goes to the dead letter queue; if it does not, it is gone and only a failure metric remains. That is why the DLQ and an alarm on it are part of the design, not an optional extra.'},
  {'q': 'How would you get ordering with SNS?',
   'a': 'A FIFO topic with a message group id per entity, a deduplication id based on a business version, and FIFO queues as the subscribers. Order is per message group, so different orders proceed in parallel while each order is serialised. The cost is throughput per group and the constraint that every subscriber must be FIFO too.'},
  {'q': 'When would you use EventBridge instead?',
   'a': 'When the routing decision needs the message body rather than attributes, when you need archive and replay, when you are routing many event types between many producers and consumers, or when you need schema discovery. SNS is cheaper and simpler for straight fan-out with attribute filters; EventBridge is the better fit for an event bus with rules.'},
  {'q': 'How do you test that a fan-out works before production?',
   'a': 'Publish a sample of each event type and check the delivered count per subscription, not just that the topic accepted it. That catches the two silent failures: a queue policy that denies the topic, and a filter policy that excludes everything. Both look like a healthy topic and an empty queue.'},
  {'q': 'What are the limits that matter in practice?',
   'a': 'Message size, subscriptions per topic, and the throughput of a FIFO topic per message group. Message size is the one that bites in pipelines: a large payload has to go to S3 with a pointer in the message, which is a design decision rather than an error you fix later.'},
  {'q': 'How do you handle a partner whose endpoint is unreliable?',
   'a': 'Do not subscribe them directly. Fan out to a queue you own, and forward from a worker with retries, backoff and a dead letter queue, so their outage becomes your backlog. If they must be direct, add a redrive policy so their failures land somewhere you can see and resend.'},
  {'q': 'What does publishing after a database commit require?',
   'a': 'A transactional outbox: write the event row in the same transaction as the business change, and publish from a relay that reads the outbox. Publishing inline after the commit can fail and lose the event, and publishing before the commit can announce a change that then rolls back. The outbox is the only way to get both.'},
 ],
 'practice': [
  {'task': 'Design the fan-out for order events reaching billing, analytics, an ops alert and a partner.',
   'good': 'One topic, a queue per consumer that must not lose events, filter policies so the ops alert only sees failures and the partner only sees large orders, raw message delivery on the queues, a dead letter queue and alarm per subscription, and the routing fields published as attributes. The producer publishes once and knows nothing about any of it.'},
  {'task': 'A consumer reports missing events. Walk through the diagnosis.',
   'good': 'Check the delivered count for that subscription first: zero means the subscription or the queue policy is wrong, a low count means the filter policy is excluding messages. Then check the DLQ for that subscription, then the consumer own logs for messages it received and failed on. That order separates delivery from consumption before touching any code.'},
  {'task': 'You need per-order ordering but 2,000 events a second overall. What do you choose?',
   'good': 'A FIFO topic with message group id per order, sized against the per-group throughput ceiling, and FIFO queues as subscribers. If the hot orders exceed the per-group limit, the answer is not a bigger FIFO topic but splitting the hot entity or accepting standard delivery with an idempotent, version-aware consumer.'},
 ],
 'next': [
  ['SQS', '/#/skill/sqs'],
  ['AWS Kinesis', '/#/skill/aws-kinesis'],
  ['Google Pub/Sub', '/#/skill/google-pubsub'],
  ['Kafka', '/#/skill/kafka'],
 ],
}

COMPANY = [
 {'title': 'The alert that fired for every event',
  'context': 'A payments team published every event to one SNS topic with six subscribers. An on-call phone was subscribed to an SMS alert subscription, intended for failures. Within a day the phone received four hundred messages, the on-call engineer muted the topic, and the next real failure was missed entirely.',
  'flow': [
   {'step': 'Every subscriber received every event, because no subscription had a filter.',
    'code': """-- six subscriptions, zero filter policies"""},
   {'step': 'The SMS subscription received order.placed, order.refunded and order.failed alike.',
    'code': """sns.subscribe(Protocol="sms", Endpoint=phone)"""},
   {'step': 'The fix was a filter policy on the alert subscription, and attributes on the publish.',
    'code': """FilterPolicy={"event_type": ["order.failed"], "severity": ["critical"]}"""},
   {'step': 'The team added a delivered-count dashboard per subscription to prove the filters worked.',
    'code': """NumberOfNotificationsDelivered, per subscription"""}],
  'failures': [
   {'what': 'Routing was left to the consumer.',
    'why': 'A consumer that receives everything and discards most of it costs money, wakes a service for nothing, and makes an alert channel unusable.',
    'fix': 'Filter policies on the subscription, with the routing fields published as message attributes.'},
   {'what': 'The SMS channel was treated like any other subscriber.',
    'why': 'SMS is per message and per country, with a real cost and a human on the other end, so a noisy SMS subscription is both expensive and ignored.',
    'fix': 'Filter it to the smallest set that matters, and put a spend limit on the account as a second line of defence.'},
   {'what': 'Muting the topic was the only mitigation.',
    'why': 'Without filters the only way to stop the noise was to stop all alerts, which traded a nuisance for a blind spot.',
    'fix': 'Make the alert subscription precise enough that muting is never the answer, and alarm on the alert pipeline itself so silence is visible.'}],
  'question': 'Which of your subscriptions receives messages it will throw away?'},
 {'title': 'The partner webhook that lost a day',
  'context': 'A partner subscribed to an order topic over HTTPS. They migrated their endpoint on a Thursday and returned 503 for about twenty hours. SNS retried on its schedule and gave up. On Friday they asked why the events stopped, and there was nothing to resend.',
  'flow': [
   {'step': 'The subscription was direct HTTPS with no redrive policy.',
    'code': """sns.subscribe(Protocol="https", Endpoint=partner_url)"""},
   {'step': 'Retries ended and the messages were dropped, leaving only a failure metric.',
    'code': """NumberOfNotificationsFailed > 0, with nothing behind it"""},
   {'step': 'The fix was a queue in front of the partner and a forwarder the team controls.',
    'code': """topic -> SQS -> forwarder -> partner   # retention and retries on our side"""},
   {'step': 'A dead letter queue and an alarm caught the next partner outage as a backlog.',
    'code': """ApproximateNumberOfMessagesVisible on the forwarder queue"""}],
  'failures': [
   {'what': 'A critical integration was a direct push with no storage.',
    'why': 'SNS retries and then drops, so a subscriber outage longer than the retry window is permanent data loss with no recovery path.',
    'fix': 'Put a queue in front of anything that matters and forward from a worker, so the outage becomes a backlog you can drain.'},
   {'what': 'No dead letter queue on the subscription.',
    'why': 'A failed delivery leaves only a counter, so the loss is invisible until the consumer notices a gap, which is after the messages are gone.',
    'fix': 'A redrive policy on every subscription and an alarm when the DLQ is not empty.'},
   {'what': 'The partner migration had no notification path.',
    'why': 'The integration had no agreed signal for "we are down", so the first report came from the partner a day later.',
    'fix': 'Monitor delivery success per subscription and tell the partner when their endpoint is failing, before they ask.'}],
  'question': 'For each subscription that matters, what happens to a message while the endpoint is down?'},
]

PROJECTS = [
 {'title': 'Fan-out with filters you can prove',
  'brief': 'Build a topic with four subscriptions, two of them filtered, and prove with delivered counts that each receives only what it should. Include one queue-based subscriber.',
  'time': 'An evening',
  'stack': 'AWS SNS, SQS, CloudWatch, boto3',
  'steps': [
   {'text': 'Publish with the routing fields as message attributes.',
    'code': """MessageAttributes={"event_type": {...}, "amount": {"DataType": "Number", ...}}"""},
   {'text': 'Add filter policies to the subscriptions that should not see everything.',
    'code': """{"event_type": ["order.failed"]}"""},
   {'text': 'Put a queue in front of the subscriber that must not lose messages.',
    'code': """subscribe(Protocol="sqs", Endpoint=q_arn, Attributes={"RawMessageDelivery": "true"})"""},
   {'text': 'Publish one message per event type and read the delivered counts.',
    'code': """NumberOfNotificationsDelivered per subscription: 1, 1, 3, 0"""}],
  'done': ['Four subscriptions with the expected delivered counts.', 'A queue subscriber that survives a stopped consumer.', 'A dead letter queue on every subscription.', 'An alarm on each DLQ.'],
  'learn': 'A filter policy is only as good as the attributes you publish, and the delivered count is how you prove it works.'},
 {'title': 'A partner integration that survives their outage',
  'brief': 'Replace a direct HTTPS subscription with a queue and a forwarder, take the endpoint down for an hour, and show every message delivered after it comes back.',
  'time': 'A weekend',
  'stack': 'SNS, SQS, a small forwarder, a fake partner endpoint',
  'steps': [
   {'text': 'Subscribe a queue to the topic, with raw delivery.',
    'code': """subscribe(Protocol="sqs", Endpoint=q_arn, Attributes={"RawMessageDelivery": "true"})"""},
   {'text': 'Write a forwarder that reads the queue, posts to the partner and deletes on success.',
    'code': """receive -> post -> delete; on failure, let the visibility timeout return it"""},
   {'text': 'Take the partner endpoint down for an hour and publish throughout.',
    'code': """-- queue depth grows; nothing is lost"""},
   {'text': 'Bring it back and verify the delivered count matches what was published.',
    'code': """published == delivered, duplicates == 0"""}],
  'done': ['An outage that produced a backlog, not a gap.', 'A forwarder that retries with backoff.', 'A dead letter queue for messages that keep failing.', 'Counts that reconcile after recovery.'],
  'learn': 'Owning the queue in front of a partner turns their outage into your backlog, which is the difference between a delay and a loss.'},
 {'title': 'Ordering per entity on a FIFO topic',
  'brief': 'Publish updates for several order ids with message group ids, add deduplication on a version, and show order preserved per id while different ids proceed in parallel.',
  'time': 'A weekend',
  'stack': 'SNS FIFO topic, SQS FIFO queue, boto3',
  'steps': [
   {'text': 'Create a FIFO topic and a FIFO queue, and subscribe one to the other.',
    'code': """create_topic(Name="orders.fifo", Attributes={"FifoTopic": "true"})"""},
   {'text': 'Publish with a group id per entity and a deduplication id per version.',
    'code': """MessageGroupId=f"order-{id}", MessageDeduplicationId=f"{id}-{version}\""""},
   {'text': 'Send a duplicate version and confirm it is dropped.',
    'code': """-- delivered count unchanged"""},
   {'text': 'Send interleaved updates for two ids and confirm both orders hold.',
    'code': """-- each id processed in version order, in parallel across ids"""}],
  'done': ['Per-entity ordering with parallelism across entities.', 'A duplicate dropped by the deduplication id.', 'A note on the per-group throughput ceiling.', 'A test that fails if a consumer processes a version twice.'],
  'learn': 'FIFO on SNS is a per-message-group guarantee, and the group id is the design decision.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "system design", "practical", "practical",
                   "practical", "system design", "system design", "practical", "practical"]

DIAGRAMS = {"concept": {
  'Topics, subscriptions and the publish-subscribe model': {
   'svg': chain([
    {'t': 'A producer publishes', 's': 'one message with attributes', 'f': 'fails here: routing fields left in the body, so no filter can use them'},
    {'t': 'The topic fans out', 's': 'to every matching subscription', 'f': 'fails here: a subscriber with no filter receives everything'},
    {'t': 'Filters decide', 's': 'on attributes only', 'f': 'fails here: a filter that matches nothing, silently'},
    {'t': 'Each endpoint is called', 's': 'queue, lambda, https, sms', 'f': 'fails here: an endpoint that is down and has no queue behind it'},
    {'t': 'Failures go somewhere', 's': 'a DLQ, or nowhere', 'f': 'fails here: no redrive policy, so a lost message is only a counter'},
   ]),
   'caption': 'One publish through SNS, and the five places a message stops being useful.',
   'steps': steps(
    ('A producer publishes', 'sends a message with attributes', 'a message id, and a fan-out', 'routing fields left in the body cannot be filtered on: promote them to attributes at publish time'),
    ('The topic fans out', 'delivers to every subscription that matches', 'one delivery per subscriber', 'a subscription without a filter receives everything: delivered counts that are identical across subscribers show it'),
    ('Filters decide', 'matches attributes against a JSON policy', 'a subset of subscribers', 'a policy that matches nothing fails silently: a test publish and a zero delivered count is the only way to see it'),
    ('Each endpoint is called', 'invokes the protocol for that subscription', 'an HTTP call, a queue write, an SMS', 'an endpoint that is down with no queue behind it loses the message: queue what matters'),
    ('Failures go somewhere', 'retries, then a DLQ or nothing', 'a recoverable message or a gap', 'no redrive policy means the loss is a counter: a DLQ and an alarm make it a task')),
  },
  'Fan-out to SQS queues': {
   'svg': chain([
    {'t': 'The topic publishes', 's': 'to a queue per consumer', 'f': 'fails here: one shared queue, so consumers split the stream'},
    {'t': 'The queue policy allows', 's': 'sns.amazonaws.com from this topic', 'f': 'fails here: no policy, so delivery fails the authorization check'},
    {'t': 'The message waits', 's': 'for retention, while the consumer is down', 'f': 'fails here: retention shorter than the outage'},
    {'t': 'The consumer reads', 's': 'with a visibility timeout', 'f': 'fails here: a timeout shorter than the work, so duplicates'},
    {'t': 'Failures go to a DLQ', 's': 'after maxReceiveCount', 'f': 'fails here: no DLQ, so a poison message cycles forever'},
   ]),
   'caption': 'The standard fan-out pattern, and the five settings that make it safe.',
   'steps': steps(
    ('The topic publishes', 'writes one message to each subscribed queue', 'a copy per queue', 'one shared queue means consumers split the stream: one queue per consumer is the pattern'),
    ('The queue policy allows', 'grants sns.amazonaws.com send rights scoped to the topic', 'a delivery the queue accepts', 'without the policy the subscription exists and delivery is denied: a test publish and an empty queue is the symptom'),
    ('The message waits', 'is retained while the consumer is down', 'a backlog instead of a gap', 'retention shorter than the outage loses the backlog: size it to the longest plausible outage'),
    ('The consumer reads', 'takes a message and hides it for the visibility timeout', 'in-flight work', 'a timeout shorter than the work means the message returns while it is still processing: duplicates'),
    ('Failures go to a DLQ', 'after the receive count is exceeded', 'an inspectable failure', 'no DLQ means a poison message cycles forever and consumes capacity: set maxReceiveCount and alarm on the DLQ')),
  },
}}

VIDEOS = {
 'Topics, subscriptions and the publish-subscribe model': {
  'id': 'CEj0yyubNgQ',
  'title': 'Back to Basics: Building Fan-Out Serverless Architectures Using SNS and SQS', 'channel': 'Amazon Web Services', 'length': '5:17', 'views': '9.7K',
  'why': 'The official explanation of the topic-to-queue pattern, which is the model this page is built on. Five minutes, and it shows the architecture rather than only the console.'},
 'Message attributes and subscription filter policies': {
  'id': 'ezrHUimmkzo',
  'title': 'Creating an AWS SNS Subscription Filter Policy (9/13)', 'channel': 'Be A Better Dev', 'length': '5:28', 'views': '29K',
  'why': 'A focused walkthrough of building a filter policy against attributes, which is the single most useful thing to get right on an SNS topic.'},
 'Fan-out to SQS queues': {
  'id': 'JulorHU8n3c',
  'title': 'How SNS SQS Fanout pattern works', 'channel': 'Coders Arch', 'length': '9:16', 'views': '584',
  'why': 'A small channel, and it draws the fan-out pattern with the queue policy and the subscription together, which is where the silent failures live.'},
 'Delivery retries and endpoint failures': {
  'id': '6OB6XF9MDbU',
  'title': 'What is the AWS SNS Delivery Retry? (5/13)', 'channel': 'Be A Better Dev', 'length': '6:56', 'views': '29K',
  'why': 'Explains the retry behaviour and the delivery policy settings, which is exactly the part that decides whether a failed delivery is recoverable.'},
 'Dead letter queues for subscriptions': {
  'id': 'zeJ6BllaH0w',
  'title': 'Creating an AWS SNS Subscription DLQ (10/13)', 'channel': 'Be A Better Dev', 'length': '3:20', 'views': '22K',
  'why': 'Three minutes on the redrive policy on a subscription, which is the only mechanism that keeps a failed delivery from disappearing.'},
 'Protocols: HTTPS, email, SMS and mobile push': {
  'id': '26EMYN04pnc',
  'title': 'AWS SNS Tutorial for Beginners: Topics, Email Subscriptions, Python', 'channel': 'Laxmi Kant | KGP Talks', 'length': '12:08', 'views': '240',
  'why': 'A small channel, and it walks an email subscription end to end including the confirmation step, which is the part that catches people with HTTPS subscriptions too.'},
 'FIFO topics and ordering': {
  'id': 'uTp5EMm_hfE',
  'title': 'AWS SNS Explained in 5 Minutes (Topics, Subscriptions & Fan-Out)', 'channel': 'TrustFrame', 'length': '3:51', 'views': '16',
  'why': 'A 16 view video that covers the fan-out model clearly. No good video on FIFO topics was found, so read the ordering concept first and use this for the standard-topic contrast.'},
 'Limits, cost, and when EventBridge is the better fit': {
  'id': '7cgcjpr7ICI',
  'title': 'SNS Fan-Out, Filter Policies & EventBridge Routing Explained', 'channel': 'DevOps Simplified', 'length': '10:02', 'views': '11',
  'why': 'An 11 view video published a month ago, and it is the only one found that puts SNS filter policies next to EventBridge rules, which is the decision this concept is about.'},
}
