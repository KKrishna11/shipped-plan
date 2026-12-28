# -*- coding: utf-8 -*-
"""Deep page: AWS Kinesis."""
from diagrams import chain, steps

PAGE = {
 'title': 'AWS Kinesis',
 'standfirst': 'A managed stream where a shard is a pipe with a fixed throughput, and the shard count is the parallelism you can never exceed.',
 'what': {
  'plain': 'Kinesis Data Streams is a managed append-only log for real-time data. Records are written with a partition key, hashed to a shard, and kept in order within that shard for a retention window. Consumers read shards, each shard supporting a fixed read throughput shared among them unless you pay for dedicated throughput. There is no delete: records expire, and replay means re-reading from an earlier position.',
  'picture': 'A team ships clickstream events to a Kinesis stream with a hundred thousand records a second and one partition key per session. It works, then one bot session produces two million events, every one hashing to the same shard, and the whole stream backs up while the other shards idle. Provisioned throughput was never the limit; the key was.',
  'aside': 'The mental model to keep: a shard is a pipe with a rate limit, and your partition key decides which pipe a record enters. Everything else, from ordering to consumer parallelism to cost, follows from those two facts.',
 },
 'why': {
  'problem': 'You have events arriving continuously from many sources and several things that want to read them: a real-time dashboard, a warehouse loader, an alerting job. A queue delivers each message to one consumer, so three consumers need three queues or a fan-out layer, and replaying yesterday to fix a bug means the data is already gone.',
  'before': 'Before managed streams, the options were a message broker you operated, or writing straight to a database and polling it. A broker gives you delivery but not replay for days; a database gives you storage but not ordered streaming reads at scale.',
  'aside': 'What you accept: a fixed shard throughput you must size, ordering only within a shard, and an operational burden that shifts from running brokers to watching iterator age and resharding.',
 },
 'concepts': [
  {'name': 'Streams, shards and the unit of parallelism',
   'body': 'A stream is a set of shards. Each shard has an ingest limit and a read limit, so the number of shards is both your write capacity and the maximum number of consumers that can read in parallel without contending. More shards cost more and raise parallelism; fewer shards are cheaper and cap you. Records are ordered within a shard and not across shards, so any ordering guarantee you need has to fit inside one partition key.',
   'lang': 'python',
   'code': """import boto3
kinesis = boto3.client("kinesis", region_name="ap-south-1")

# A shard is the unit: write capacity, read capacity, ordering, parallelism
resp = kinesis.describe_stream_summary(StreamName="clicks")
for s in resp["StreamDescriptionSummary"]["OpenShards"]:
    print(s["ShardId"], s["HashKeyRange"])

# Sizing from the write rate, not from the record count
# 1,000 records/s at 1 KB each = 1 MB/s = 1 shard of the 1 MB/s ingest limit"""},
  {'name': 'Partition keys and the hot shard',
   'body': 'The partition key is hashed to a 128-bit value and mapped to a shard by range. A key that appears in almost every record, like a constant or a small set of device ids, concentrates traffic on one shard, and that shard throttles while the rest sit idle. The fix is a key with high cardinality that still preserves the ordering you need: session id, order id, or a synthetic key with a random suffix when ordering does not matter. Watch per-shard write rates, because the aggregate number hides a hot shard completely.',
   'lang': 'python',
   'code': """# Bad: a constant key puts every record on one shard
kinesis.put_record(StreamName="clicks", PartitionKey="web", Data=payload)

# Good: high cardinality, and ordering per session is preserved
kinesis.put_record(StreamName="clicks", PartitionKey=session_id, Data=payload)

# When ordering does not matter, spread deliberately
import random
kinesis.put_record(StreamName="clicks", PartitionKey=f"{shard_hint}-{random.randint(0, 9)}", Data=payload)"""},
  {'name': 'Producers: PutRecord, PutRecords and the KPL',
   'body': 'PutRecord writes one record and returns the shard and sequence number. PutRecords writes up to five hundred in one call and returns a per-record result, where a partial failure is normal and must be retried individually. The Kinesis Producer Library batches, compresses and retries for you, at the cost of added latency and another component to run. Whichever you use, the producer must handle throttling with backoff and must not silently drop records on a partial failure. Throttling here is a per-shard condition, so a retry storm aimed at a hot shard makes it worse; jitter and a bounded budget are not optional.',
   'lang': 'python',
   'code': """# Batch writes: some records can fail while others succeed
resp = kinesis.put_records(StreamName="clicks", Records=[
    {"PartitionKey": k, "Data": v} for k, v in batch
])
failed = [r for r in resp["Records"] if "ErrorCode" in r]
for i, r in enumerate(resp["Records"]):
    if "ErrorCode" in r:
        retry_later(batch[i])   # ProvisionedThroughputExceededException is per record

# Never assume a 200 means every record landed"""},
  {'name': 'Consumers: shared throughput and enhanced fan-out',
   'body': 'By default all consumers of a shard share its read throughput, so a second consumer halves the first one speed. Enhanced fan-out gives each registered consumer its own dedicated throughput per shard, which is what you need when several services read the same stream at full speed. The cost is per consumer per shard, so it is a deliberate choice, not a default. With the shared model, adding a consumer is a capacity change, not a free addition.',
   'lang': 'python',
   'code': """# Shared throughput: two consumers split one shard read limit
shard_iterator = kinesis.get_shard_iterator(
    StreamName="clicks", ShardId=shard_id, ShardIteratorType="LATEST"
)["ShardIterator"]

resp = kinesis.get_records(ShardIterator=shard_iterator, Limit=1000)
for rec in resp["Records"]:
    handle(rec["PartitionKey"], rec["Data"])
shard_iterator = resp["NextShardIterator"]   # always advance, never reuse

# Enhanced fan-out: register a consumer, then subscribe over HTTP/2
kinesis.register_stream_consumer(StreamARN=arn, ConsumerName="alerts")"""},
  {'name': 'Checkpointing and at-least-once processing',
   'body': 'Kinesis does not track what a consumer has read. You track it: store a checkpoint, usually a sequence number, in DynamoDB or a database, and resume from there after a restart. Because a crash can happen after processing and before checkpointing, delivery is at least once, so the consumer must be idempotent or deduplicate on a record id. The KCL does the checkpointing for you with a lease table per shard, which is the part worth understanding before you use it: two workers must never own the same shard.',
   'lang': 'python',
   'code': """# At-least-once: process, then checkpoint. A crash between the two replays the record.
for rec in records:
    process_once(rec)                 # idempotent: keyed on rec["SequenceNumber"]
checkpoint_table.put_item(Item={"shard": shard_id, "seq": last_seq, "lease_until": ts + 30})

# Resume from the stored position instead of LATEST or TRIM_HORIZON
it = kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
    ShardIteratorType="AFTER_SEQUENCE_NUMBER", StartingSequenceNumber=last_seq)["ShardIterator"]"""},
  {'name': 'Retention, replay and the 24 hour default',
   'body': 'Records are retained for 24 hours by default, extendable to seven days and in some configurations longer, and then they are gone. That window is your replay budget: if a consumer has a bug, you have until the records expire to fix it and reprocess from an earlier iterator. A consumer that falls further behind than the retention window loses data permanently, which is why iterator age, not throughput, is the metric to alert on. Replay is also how you rebuild a derived table without re-ingesting from the source.',
   'lang': 'python',
   'code': """# Extend retention before you need it, not after
kinesis.increase_stream_retention_period(StreamName="clicks", RetentionPeriodHours=168)  # 7 days

# Replay from the beginning of the retention window
it = kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
    ShardIteratorType="TRIM_HORIZON")["ShardIterator"]

# Alert on this, per shard: milliseconds behind the tip of the stream
cw = boto3.client("cloudwatch")
cw.get_metric_statistics(Namespace="AWS/Kinesis", MetricName="GetRecords.IteratorAgeMilliseconds",
    Dimensions=[{"Name": "StreamName", "Value": "clicks"}], Period=60, Statistics=["Maximum"],
    StartTime=since, EndTime=now)"""},
  {'name': 'Firehose: buffering and delivery to S3',
   'body': 'Kinesis Data Firehose is the delivery service next to the stream: it buffers records by size or time, optionally transforms them with a Lambda, and writes them to S3, Redshift or OpenSearch. The buffer hints decide your latency and your file count: a small buffer means many small objects and slow downstream queries, a large buffer means fresher data waits. Firehose is not a stream you can replay from, so anything that needs ordered per-key processing or replay belongs in Data Streams.',
   'lang': 'python',
   'code': """firehose = boto3.client("firehose", region_name="ap-south-1")
firehose.create_delivery_stream(
    DeliveryStreamName="clicks-to-s3",
    DeliveryStreamType="KinesisStreamAsSource",
    KinesisStreamSourceConfiguration={"KinesisStreamARN": stream_arn, "RoleARN": role_arn},
    S3DestinationConfiguration={
        "RoleARN": role_arn, "BucketARN": bucket_arn, "Prefix": "clicks/dt=!{timestamp:yyyy-MM-dd}/",
        "BufferingHints": {"SizeInMBs": 128, "IntervalInSeconds": 300},   # latency vs file count
    })"""},
  {'name': 'Monitoring: iterator age and the shard-level view',
   'body': 'The metric that matters is GetRecords.IteratorAgeMilliseconds, per shard: how far behind the tip of the stream a consumer is. A rising age means the consumer cannot keep up, and if it crosses the retention window the data is lost. Write throttling shows as WriteProvisionedThroughputExceeded, which is either too few shards or a hot partition key. Read throttling shows as ReadProvisionedThroughputExceeded on the consumer side. Alert on the age and the throttles, and look at the per-shard breakdown, because stream-level averages hide both problems.',
   'lang': 'python',
   'code': """# The three alarms worth having
# 1. Iterator age rising: the consumer is falling behind the retention window
#    GetRecords.IteratorAgeMilliseconds, Maximum, per shard, threshold in minutes
# 2. Write throttling: hot shard or undersized stream
#    WriteProvisionedThroughputExceeded, Sum, per shard
# 3. Read throttling: too many consumers on shared throughput
#    ReadProvisionedThroughputExceeded, Sum, per shard
cw.put_metric_alarm(AlarmName="clicks-iterator-age", Namespace="AWS/Kinesis",
    MetricName="GetRecords.IteratorAgeMilliseconds", Statistic="Maximum", Period=60,
    EvaluationPeriods=5, Threshold=600000, ComparisonOperator="GreaterThanThreshold",
    Dimensions=[{"Name": "StreamName", "Value": "clicks"}], AlarmActions=[topic_arn])"""},
 ],
 'worked': [
  {'title': 'Sizing a stream from a write rate',
   'problem': 'A service produces 8,000 events a second, averaging 700 bytes, with peaks at three times the average. The team needs a shard count and a reason for it.',
   'steps': [
    {'text': 'Convert to the units a shard is measured in: records per second and megabytes per second.',
     'code': """8,000 rec/s * 0.7 KB = 5.6 MB/s at average
peak: 24,000 rec/s = 16.8 MB/s
-- one shard: 1 MB/s or 1,000 rec/s, whichever is hit first"""},
    {'text': 'Size for the peak, not the average, and note which limit binds first.',
     'code': """records: 24,000 / 1,000 = 24 shards
bytes:   16.8 / 1 = 17 shards
-- the record limit binds: 24 shards"""},
    {'text': 'Check the consumer side: shared read throughput limits how many consumers can keep up.',
     'code': """-- 2 MB/s read per shard shared among consumers
-- three consumers at full speed need enhanced fan-out or more shards"""},
    {'text': 'Watch the throttles after launch and reshard if the key distribution is uneven.',
     'code': """WriteProvisionedThroughputExceeded, per shard"""}],
   'final': 'Twenty-four shards, sized on the peak and on the record limit rather than the byte limit, with the consumer throughput checked before launch. The number has a reason, which is what makes it revisitable.'},
  {'title': 'A hot shard from a low-cardinality key',
   'problem': 'A stream of device telemetry is throttling on writes. The stream has thirty shards and the aggregate write rate is a third of capacity.',
   'steps': [
    {'text': 'Look at the per-shard write rate instead of the stream average.',
     'code': """# CloudWatch: IncomingRecords, per shard, one minute
-- shard-0007: 900 records/s, every other shard: 30"""},
    {'text': 'Find the key distribution: a small set of device models used as the partition key.',
     'code': """PartitionKey=device_model   -- six values, one of them most of the fleet"""},
    {'text': 'Change the key to something with cardinality, and keep ordering where it matters.',
     'code': """PartitionKey=f"{device_id}"   -- ordered per device, spread across shards"""},
    {'text': 'Confirm the spread before declaring victory.',
     'code': """-- IncomingRecords per shard: all shards within 20 percent of each other"""}],
   'final': 'The stream was never undersized; the key was. Per-shard metrics found it in one graph, and a key change fixed it without resharding.'},
  {'title': 'A consumer that fell behind retention',
   'problem': 'A warehouse loader stopped for two days over a weekend. On Monday the loader resumed and processed the last 24 hours; everything older had expired, and nobody noticed until a report was wrong.',
   'steps': [
    {'text': 'Confirm the gap from the retention window and the last checkpoint.',
     'code': """-- retention 24h, last checkpoint 61 hours ago
-- records between: gone"""},
    {'text': 'Extend retention and add an alarm on iterator age.',
     'code': """increase_stream_retention_period(RetentionPeriodHours=168)
-- alarm: IteratorAgeMilliseconds > 10 minutes for 5 minutes"""},
    {'text': 'Make the loader resumable and alerting on failure, rather than restartable by hand.',
     'code': """# checkpoint per shard, alert if no progress for N minutes"""},
    {'text': 'Backfill the gap from the source system, and record that it happened.',
     'code': """-- replay the source's own log for the missing window"""}],
   'final': 'Retention was raised before the next incident, iterator age became an alarm, and the loader reports progress instead of failing silently. The data for the weekend came from the source, because the stream could not give it back.'},
  {'title': 'Two consumers halving each other',
   'problem': 'A dashboard consumer was fast until an alerting consumer was added. Both now lag, and neither is doing more work than before.',
   'steps': [
    {'text': 'Recognise the shape: consumers sharing a shard read limit.',
     'code': """-- 2 MB/s per shard, shared: two consumers each get roughly half"""},
    {'text': 'Measure it rather than assume: iterator age for both consumers.',
     'code': """GetRecords.IteratorAgeMilliseconds per consumer, per shard"""},
    {'text': 'Give the alerting consumer its own throughput with enhanced fan-out.',
     'code': """register_stream_consumer(StreamARN=arn, ConsumerName="alerts")"""},
    {'text': 'Verify both consumers are back to their previous lag.',
     'code': """-- iterator age under a minute for both"""}],
   'final': 'Enhanced fan-out gave each consumer dedicated throughput, which is a cost decision made deliberately. Adding a consumer to a shared-throughput stream is a capacity change, and the lag graphs show it.'},
   {'title': 'Resharding a live stream without losing order',
   'problem': 'A stream sized at twenty shards has outgrown its write capacity and the keys are evenly spread. The team needs more shards, and a consumer that depends on per-key ordering cannot be restarted from scratch.',
   'steps': [
    {'text': 'Use shard splitting rather than recreating the stream, so records stay in place.',
     'code': """kinesis.split_shard(StreamName="clicks", ShardToSplit="shardId-000000000007",
    NewStartingHashKey="170141183460469231731687303715884105728")"""},
    {'text': 'Understand what the split does to the parent shard: it closes and its records age out.',
     'code': """-- parent shard: closed, readable until retention expires
-- children: new hash ranges, new sequence numbers"""},
    {'text': 'Drain the parent shards before the consumer stops reading them.',
     'code': """-- process parent to its end, then follow the children
-- the KCL does this for you; a hand-rolled consumer must too"""},
    {'text': 'Verify ordering held per key and that no shard is hot after the split.',
     'code': """-- IncomingRecords per shard; duplicate counts in the sink"""}],
   'final': 'Splitting keeps the data and the ordering, at the cost of a consumer that has to finish the parents before following the children. Resharding is a consumer problem disguised as a capacity change.'},
 ],
 'mistakes': [
  {'title': 'Using a constant partition key',
   'wrong': """kinesis.put_record(StreamName="clicks", PartitionKey="web", Data=payload)""",
   'right': """kinesis.put_record(StreamName="clicks", PartitionKey=session_id, Data=payload)""",
   'why': 'Every record hashes to the same shard, so one shard throttles while the rest idle and adding shards changes nothing. You catch it in the per-shard IncomingRecords metric: one shard at its limit, the others near zero.'},
  {'title': 'Treating PutRecords as all or nothing',
   'wrong': """kinesis.put_records(...); ack_all(batch)""",
   'right': """for i, r in enumerate(resp["Records"]):
    if "ErrorCode" in r: retry_later(batch[i])""",
   'why': 'A batch call returns a per-record result, and a throttled shard fails only its own records, so acknowledging the batch loses data that was never written. You catch it by counting ErrorCode entries and reconciling produced against consumed per hour.'},
  {'title': 'Checkpointing before processing',
   'wrong': """checkpoint(last_seq); process(rec)""",
   'right': """process(rec); checkpoint(last_seq)   # at least once, with an idempotent consumer""",
   'why': 'Checkpointing first makes the stream skip records on a crash, which is silent data loss; checkpointing after means at-least-once delivery, which the consumer must tolerate. You catch it by killing the consumer mid-batch in a test and checking the sink for the records it was processing.'},
  {'title': 'Alerting on throughput instead of iterator age',
   'wrong': """alarm on IncomingRecords when it drops""",
   'right': """alarm on GetRecords.IteratorAgeMilliseconds, per shard""",
   'why': 'A consumer can be reading at full speed and still falling behind, so throughput looks healthy while the lag grows toward the retention window. You catch it with iterator age, which is the only metric that says how close you are to losing data.'},
  {'title': 'Using Firehose where you needed a stream',
   'wrong': """Firehose as the only sink for events that must be reprocessed after a bug""",
   'right': """Data Streams for replay and ordered consumers, Firehose for delivery to storage""",
   'why': 'Firehose delivers and forgets, so a bug found a day later cannot be replayed from it, and its buffer window means the data is not there yet either. You catch it the first time you need to reprocess and discover there is nothing to reprocess from.'},
 ],
 'interview': [
  {'q': 'What is a shard, and why does it matter?',
   'a': 'A shard is the unit of capacity and of ordering: it has its own ingest and read limits, records within it are ordered, and a consumer reads it as a sequence. So the shard count is your write capacity, your maximum parallelism, and the boundary of any ordering guarantee. Everything about sizing and consumer design follows from that one object.'},
  {'q': 'How do you choose a partition key?',
   'a': 'High cardinality for even spread, and stable enough to preserve the ordering you actually need. Session id or device id usually does both. A constant or a small enum concentrates traffic on one shard, and a random key spreads perfectly but destroys ordering. If ordering does not matter, a random suffix is a legitimate way to break up a hot key.'},
  {'q': 'How would you size a stream?',
   'a': 'From the peak record rate and the peak byte rate, because a shard is limited by either 1,000 records or 1 MB per second, whichever is hit first. Then check the consumer side: shared read throughput per shard decides how many consumers can keep up, and if more than one needs full speed, enhanced fan-out is part of the sizing. Then verify with the per-shard throttle metrics after launch.'},
  {'q': 'Explain at-least-once processing and how you make it safe.',
   'a': 'The consumer processes a record and then checkpoints, so a crash between the two replays the record on restart. The consumer must therefore be idempotent: deduplicate on a record id or a sequence number, or make the write an upsert. Exactly-once delivery does not exist here; exactly-once effects do, when the sink can deduplicate.'},
  {'q': 'What happens when a consumer falls behind for longer than the retention window?',
   'a': 'The records expire and that data is gone from the stream, so the consumer cannot catch up: it resumes from the oldest available record and the gap is permanent. The prevention is retention long enough for your worst realistic outage, and an alarm on iterator age that fires long before the window is reached.'},
  {'q': 'How does Kinesis compare to a queue like SQS?',
   'a': 'A queue delivers each message to one consumer and deletes it on acknowledgement, which is what you want for work distribution. A stream keeps records for a retention window and lets several consumers read the same data at their own position, which is what you want for fan-out and replay. Many systems use both: a stream for the event log, a queue for the work that follows from it.'},
  {'q': 'How do you scale consumers beyond the shard count?',
   'a': 'You cannot, on a single stream: one shard supports one reader at a time in the shared model, so parallelism is capped by shards. Options are more shards, enhanced fan-out for dedicated per-consumer throughput, or a fan-out architecture where a consumer writes to a downstream stream with more shards. Adding instances beyond the shard count just leaves some idle.'},
  {'q': 'What is iterator age and why alert on it?',
   'a': 'It is how far behind the tip of the stream a consumer is reading, in milliseconds, measured per shard. It is the one metric that tells you how close you are to losing data, because once it exceeds the retention window the records are gone. Throughput and error rates can both look fine while the age climbs.'},
  {'q': 'When would you use Firehose instead of a consumer?',
   'a': 'When the job is delivery: land the data in S3 or Redshift, with optional transformation, and you do not need replay or per-key ordering. Firehose handles buffering, retries and file layout, which is real work you would otherwise write. If you need to reprocess a window after a bug, or process records in order per key, that is a stream consumer.'},
  {'q': 'How would you migrate from one partition key to another?',
   'a': 'Write to a new stream with the new key, dual write from the producer for a period, and point consumers at the new stream from the beginning of its retention. The old stream drains and expires. Doing it in place is not possible because the key is hashed at write time, so a key change is a new stream and a cutover.'},
 ],
 'practice': [
  {'task': 'Design the stream for a clickstream: 20,000 events a second, three consumers, replay needed for one day.',
   'good': 'Shards sized on the peak record rate with the record limit checked first, a session id partition key for spread and per-session ordering, retention raised beyond one day, enhanced fan-out if more than one consumer needs full speed, and alarms on iterator age and per-shard write throttles. The three consumers get named and their read pattern stated, because that decides fan-out.'},
  {'task': 'A consumer is losing records occasionally. Where do you look?',
   'good': 'First the checkpoint order: checkpointing before processing loses records on a crash. Then the batch handling on the producer side, because a partial PutRecords failure acknowledged as success looks identical from the consumer. Then the sink: an upsert that silently drops a conflicting write. Then iterator age against retention, to rule out expiry.'},
  {'task': 'You need to reprocess yesterday after a transform bug. What is the plan?',
   'good': 'Confirm retention covers yesterday, stop the consumer and record its checkpoint, start a second consumer from the earlier position writing to a separate destination, verify counts against the source, then swap the destination over. The consumer must be idempotent so a partial re-run does not double-write, and the plan should note the cost of reading a day of records twice.'},
 ],
 'next': [
  ['SQS', '/#/skill/sqs'],
  ['SNS', '/#/skill/sns'],
  ['Google Pub/Sub', '/#/skill/google-pubsub'],
  ['Kafka', '/#/skill/kafka'],
 ],
}

COMPANY = [
 {'title': 'The stream that throttled at a third of capacity',
  'context': 'A device telemetry pipeline wrote a hundred thousand events a second into a thirty shard stream. Write throttling alarms fired every morning, and the on-call engineer kept increasing the shard count. It never helped for more than a day, because the traffic was not spread: one device model was the partition key, and it accounted for most of the fleet.',
  'flow': [
   {'step': 'The key was a small enum, so most records hashed to one shard.',
    'code': """PartitionKey=device_model   -- six values, one dominant"""},
   {'step': 'The aggregate write rate looked healthy while one shard sat at its limit.',
    'code': """-- IncomingRecords: shard-0007 at 900/s, every other shard at 30/s"""},
   {'step': 'The fix was a key with cardinality, chosen to keep per-device ordering.',
    'code': """PartitionKey=device_id"""},
   {'step': 'Per-shard alarms replaced the stream-level average.',
    'code': """WriteProvisionedThroughputExceeded, per shard, Sum over 5 minutes"""}],
  'failures': [
   {'what': 'Shards were added to fix throttling without looking at distribution.',
    'why': 'Throttling is either too little capacity or an uneven key, and adding shards only helps the first; with a hot key the extra shards stay empty.',
    'fix': 'Check the per-shard write rate first. If one shard dominates, the key is the problem and resharding is money spent on nothing.'},
   {'what': 'The alarm was on the stream-level metric.',
    'why': 'An average across thirty shards hides a single shard at its limit, so the dashboard looked fine while the pipeline dropped records.',
    'fix': 'Alert on the per-shard maximum for write and read throttles, and on iterator age, not on the stream aggregate.'},
   {'what': 'Nobody reconciled produced against consumed.',
    'why': 'A throttled write returns a per-record error that a batch call can swallow, so the loss is invisible until a report is short.',
    'fix': 'Count records produced and records consumed per hour, and alert on the gap rather than trusting the producer logs.'}],
  'question': 'Which of your partition keys could become a hot shard tomorrow, and would you see it?'},
 {'title': 'The weekend the loader stopped',
  'context': 'A warehouse loader read a clickstream stream and wrote hourly partitions. It failed on a Saturday, restarted on Monday, and resumed from the last checkpoint. Retention was the 24 hour default, so the 36 hours in between had expired. The first sign was a report that was 40 percent short, two days later.',
  'flow': [
   {'step': 'Retention was the default, and the outage was longer than it.',
    'code': """-- retention 24h, last checkpoint 61h ago: a permanent gap"""},
   {'step': 'Nothing alerted on iterator age, so the failure was silent.',
    'code': """GetRecords.IteratorAgeMilliseconds   -- no alarm configured"""},
   {'step': 'The fix raised retention and added the alarm that would have caught it.',
    'code': """increase_stream_retention_period(RetentionPeriodHours=168)"""},
   {'step': 'The gap was backfilled from the source system, which had its own log.',
    'code': """-- replay source log for the missing window, write the partitions again"""}],
  'failures': [
   {'what': 'Retention was left at the default for a system with a weekend.',
    'why': 'The retention window is the maximum outage the stream can absorb, so the default 24 hours is a decision that nobody made deliberately.',
    'fix': 'Set retention from the longest realistic outage, and review it when the on-call rotation changes.'},
   {'what': 'The consumer failure did not page anyone.',
    'why': 'A stopped consumer produces no errors, only a growing lag, so without an iterator age alarm the outage is invisible.',
    'fix': 'Alarm on iterator age per shard and on the time since the last successful checkpoint.'},
   {'what': 'The report was the detection mechanism.',
    'why': 'A missing day of events surfaces as a slightly wrong number, which is the most expensive kind of bug to find late.',
    'fix': 'Reconcile record counts between the stream and the sink on a schedule, so a gap is a number on a dashboard the next morning.'}],
  'question': 'How long an outage can your stream survive before data is gone for good?'},
]

PROJECTS = [
 {'title': 'Size and load a stream',
  'brief': 'Create a stream sized from a stated write rate, produce with a high-cardinality key and a batch API, consume with a checkpoint, and show the per-shard metrics under load.',
  'time': 'An evening',
  'stack': 'AWS Kinesis, boto3, CloudWatch',
  'steps': [
   {'text': 'Compute shards from the peak record and byte rate, and write the arithmetic down.',
    'code': """24,000 rec/s / 1,000 = 24 shards; 16.8 MB/s / 1 = 17 shards -> 24"""},
   {'text': 'Produce with PutRecords and handle per-record failures.',
    'code': """for i, r in enumerate(resp["Records"]):
    if "ErrorCode" in r: retry_later(batch[i])"""},
   {'text': 'Consume with a checkpoint written after processing.',
    'code': """process(rec); checkpoint(last_seq)"""},
   {'text': 'Show the per-shard metrics and the iterator age under load.',
    'code': """IncomingRecords per shard; GetRecords.IteratorAgeMilliseconds"""}],
  'done': ['A shard count with its arithmetic.', 'A producer that retries only the failed records.', 'A consumer that resumes from a checkpoint.', 'Per-shard metrics showing even distribution.'],
  'learn': 'A stream is sized with arithmetic and verified with per-shard metrics, not with a dashboard average.'},
 {'title': 'Break a hot key on purpose',
  'brief': 'Produce with a low-cardinality key, watch one shard throttle, then change the key and show the spread. Keep both metric screenshots as the evidence.',
  'time': 'An evening',
  'stack': 'AWS Kinesis, boto3, CloudWatch',
  'steps': [
   {'text': 'Produce with a constant key and watch the throttles.',
    'code': """PartitionKey="web"   -- every record on one shard"""},
   {'text': 'Capture the per-shard IncomingRecords graph.',
    'code': """-- one shard at the limit, the rest idle"""},
   {'text': 'Switch to a high-cardinality key and reproduce the load.',
    'code': """PartitionKey=session_id"""},
   {'text': 'Capture the same graph and compare the spread.',
    'code': """-- all shards within 20 percent"""}],
  'done': ['Two per-shard graphs that show the problem and the fix.', 'A note on what ordering guarantee the new key preserves.', 'A throttle count that goes to zero.', 'A sentence on when a random suffix is the right answer.'],
  'learn': 'Partition key distribution is visible in one metric, and it is the first thing to check before adding capacity.'},
 {'title': 'A consumer that survives a crash',
  'brief': 'Build a consumer with a checkpoint table, kill it mid-batch, restart it, and prove no record is lost and no effect is applied twice.',
  'time': 'A weekend',
  'stack': 'Kinesis, DynamoDB for checkpoints, a sink that can deduplicate',
  'steps': [
   {'text': 'Write the checkpoint only after the record is processed.',
    'code': """process(rec); checkpoint(shard, seq)"""},
   {'text': 'Make the sink idempotent on the sequence number.',
    'code': """put_item(Item={"id": rec["SequenceNumber"], ...})   # or an upsert"""},
   {'text': 'Kill the process mid-batch and restart it.',
    'code': """kill -9 <pid>   # then restart and let it resume"""},
   {'text': 'Compare produced, consumed and stored counts.',
    'code': """produced == stored, and duplicates == 0 in the sink"""}],
  'done': ['A restart that resumes from the checkpoint.', 'No missing records after a mid-batch kill.', 'An idempotent sink that shows no duplicates.', 'A note on why checkpointing first would have lost data.'],
  'learn': 'At-least-once is a property of the checkpoint order, and idempotency is what turns it into one effect per record.'},
]

INTERVIEW_KINDS = ["fundamentals", "system design", "system design", "practical", "system design",
                   "practical", "system design", "practical", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Streams, shards and the unit of parallelism': {
   'svg': chain([
    {'t': 'A producer writes', 's': 'a record with a partition key', 'f': 'fails here: the key is an enum, so every record lands on one shard'},
    {'t': 'The key is hashed', 's': 'to a shard by hash range', 'f': 'fails here: a hot key throttles one shard while the rest idle'},
    {'t': 'The shard holds order', 's': 'records in sequence, per shard', 'f': 'fails here: ordering assumed across shards, which never existed'},
    {'t': 'Consumers read shards', 's': 'shared or dedicated throughput', 'f': 'fails here: a second consumer halves the first one speed'},
    {'t': 'Retention expires it', 's': '24 hours by default', 'f': 'fails here: a consumer behind retention loses data permanently'},
   ]),
   'caption': 'One record through a stream, and the five decisions that set its limits.',
   'steps': steps(
    ('A producer writes', 'sends a record with a partition key and data', 'a record to place', 'an enum or constant key concentrates traffic: per-shard metrics are how you see it'),
    ('The key is hashed', 'maps to a shard by hash range', 'a shard, and a sequence number', 'a hot key throttles one shard while others idle: adding shards does not fix a key'),
    ('The shard holds order', 'keeps records in sequence within itself', 'ordered reads per shard', 'ordering across shards does not exist: anything needing global order needs one key or a different design'),
    ('Consumers read shards', 'share or reserve the read throughput', 'records, and a next iterator', 'a second consumer on shared throughput halves the first: enhanced fan-out is the deliberate fix'),
    ('Retention expires it', 'drops records after the window', 'space reclaimed, data gone', 'a consumer behind the window loses data for good: iterator age is the alarm that prevents it')),
  },
  'Checkpointing and at-least-once processing': {
   'svg': chain([
    {'t': 'A consumer reads a batch', 's': 'from a stored position', 'f': 'fails here: resuming from LATEST skips everything during downtime'},
    {'t': 'It processes records', 's': 'writing to a sink', 'f': 'fails here: a non-idempotent sink duplicates on replay'},
    {'t': 'It checkpoints', 's': 'a sequence number, after processing', 'f': 'fails here: checkpointing first loses records on a crash'},
    {'t': 'A crash happens', 's': 'between process and checkpoint', 'f': 'fails here: the same record is delivered twice'},
    {'t': 'It resumes', 's': 'after the last checkpoint', 'f': 'fails here: no alarm on lag, so the gap is found by a report'},
   ]),
   'caption': 'The checkpoint contract, and the five places it loses or duplicates data.',
   'steps': steps(
    ('A consumer reads a batch', 'starts from a stored sequence number', 'records to process', 'starting from LATEST after an outage silently skips the gap: resume from a checkpoint, never from the tip'),
    ('It processes records', 'writes the effect to a sink', 'an applied effect', 'a sink that cannot deduplicate duplicates on replay: key the write on the sequence number'),
    ('It checkpoints', 'records the position after the work', 'a resumable position', 'checkpointing before processing loses records on a crash: the order of these two steps is the whole guarantee'),
    ('A crash happens', 'interrupts between the two steps', 'a replay on restart', 'the same record is delivered twice, by design: idempotency is what makes that harmless'),
    ('It resumes', 'continues from the last checkpoint', 'processing without a gap', 'no alarm on lag means a stalled consumer is found by a wrong report: iterator age and last-checkpoint time are the alarms')),
  },
}}

VIDEOS = {
 'Streams, shards and the unit of parallelism': {
  'id': 'hLLgkTUmwOU',
  'title': 'Amazon Kinesis Data Streams Fundamentals', 'channel': 'Amazon Web Services', 'length': '10:00', 'views': '112K',
  'why': 'The official fundamentals: shards, sequence numbers and what the service guarantees, from the team that builds it. Start here for the vocabulary the rest of the page uses.'},
 'Partition keys and the hot shard': {
  'id': 'pPnadQAL_k8',
  'title': 'AWS Kinesis Data Streams Explained | Shards, Partition Keys & On-Demand', 'channel': 'CloudWolf AWS', 'length': '5:47', 'views': '5.1K',
  'why': 'Explains how the partition key maps to a shard and what on-demand mode changes, which is the fastest way to see why a low-cardinality key throttles.'},
 'Producers: PutRecord, PutRecords and the KPL': {
  'id': 'TYKOHj8owIs',
  'title': 'Kinesis Explained | Data Streams, Firehose & Analytics (Full Guide)', 'channel': 'CloudWolf AWS', 'length': '15:00', 'views': '2.2K',
  'why': 'A full walkthrough of the family of services, useful for where writes enter and which service to use. Producer-level detail is thin, so pair it with the API docs for the batch and retry behaviour.'},
 'Consumers: shared throughput and enhanced fan-out': {
  'id': 'opY-56_9AOg',
  'title': 'Data Consumer Options for Amazon Kinesis Data Streams', 'channel': 'Amazon Web Services', 'length': '2:49', 'views': '5.1K',
  'why': 'Three minutes from AWS on the consumer options, including shared throughput versus enhanced fan-out, which is the decision that decides how many readers you can run.'},
 'Checkpointing and at-least-once processing': {
  'id': 'qrdDB96OktE',
  'title': 'Using AWS Lambda With Amazon Kinesis - Shared Throughput Consumer', 'channel': 'Nir Feigelshtein', 'length': '7:32', 'views': '2K',
  'why': 'Shows a real consumer reading a stream and the failure behaviour when it does not keep up, which is where at-least-once delivery becomes visible.'},
 'Retention, replay and the 24 hour default': {
  'id': '6w_g8Eo3bz8',
  'title': 'Kinesis Data Streams vs Firehose vs MSK: Shards & Partition Keys', 'channel': 'DevOps Simplified', 'length': '11:01', 'views': '23',
  'why': 'A 23 view video published a month ago, and it is the only one found that compares retention and replay across the three services. Watch it for that comparison, with the docs open.'},
 'Firehose: buffering and delivery to S3': {
  'id': 'UMKnCEgE--k',
  'title': 'AWS Kinesis Firehose to S3 Tutorial | Step by Step Setup Guide', 'channel': 'Be A Better Dev', 'length': '8:51', 'views': '40K',
  'why': 'A step by step Firehose to S3 setup, including the buffer hints that decide your latency and your file count. The most practical Firehose video found.'},
 'Monitoring: iterator age and the shard-level view': {
  'id': 'Yxl7e88cTAQ',
  'title': 'Basics of Amazon CloudWatch and CloudWatch Metrics', 'channel': 'Tiny Technical Tutorials', 'length': '11:00', 'views': '102K',
  'why': 'CloudWatch rather than Kinesis specifically: it covers the metric and alarm mechanics you need to build the iterator age alarm this concept insists on. Read the Kinesis metric names from the docs alongside it.'},
}
