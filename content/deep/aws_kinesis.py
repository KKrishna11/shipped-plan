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
   'body': "A stream is a set of shards, and the shard is the only unit that matters. Each shard accepts up to 1 MB or 1,000 records per second, and serves up to 2 MB per second of reads shared across every consumer reading it. Records are ordered inside a shard and not across shards, so any ordering guarantee you need has to fit within one partition key. The number of shards is therefore three things at once: your write capacity, your read capacity and your maximum consumer parallelism, since one shard can only be processed by one worker at a time in the shared model. Capacity comes in two modes. Provisioned mode has a fixed shard count you reshard by splitting or merging, which is a manual operation with a window where the parent shard stays open. On-demand mode scales with observed traffic and removes that operation, at a higher price per unit and with its own ramp limit, so a sudden tenfold spike still throttles briefly. Size from the write rate and the record size, then add shards for headroom rather than for the average.",
   'code': r'''import boto3

kinesis = boto3.client("kinesis", region_name="ap-south-1")

summary = kinesis.describe_stream_summary(StreamName="clicks")["StreamDescriptionSummary"]
print(summary["StreamModeDetails"]["StreamMode"], summary["OpenShardCount"])

# sizing from bytes and records per second, the two limits a shard enforces
RECORD_BYTES = 800
PER_SECOND = 4_000
shards_for_bytes = (RECORD_BYTES * PER_SECOND) / (1024 * 1024)     # 1 MB/s per shard
shards_for_records = PER_SECOND / 1_000                            # 1,000 records/s per shard
print("shards needed:", max(shards_for_bytes, shards_for_records))

# provisioned mode: change the count, then wait for the stream to become active
kinesis.update_shard_count(StreamName="clicks", TargetShardCount=8, ScalingType="UNIFORM_SCALING")
waiter = kinesis.get_waiter("stream_exists")
waiter.wait(StreamName="clicks")''',
   'lang': 'python'},
  {'name': 'Partition keys and the hot shard',
   'body': "The partition key is hashed with MD5 into a 128-bit value and mapped onto the shard whose hash key range contains it, so the key decides the shard for the life of the record. A key with low cardinality concentrates traffic: a constant key sends every record to one shard, which throttles at 1 MB per second while the other seven sit idle, and the stream-level metric looks healthy because it averages them. The fix depends on what you need to preserve. If ordering per session matters, use the session id: high cardinality and the ordering you actually want. If ordering does not matter, add a random suffix or use a synthetic key so the write spreads. If you must pin a record to a shard, the API takes an explicit hash key, which is a tool for special cases and a footgun for normal ones. Then watch the per-shard metrics, because the aggregate number cannot show you a hot shard, and the first symptom of one is throttling on writes that the overall throughput says should fit.",
   'code': r'''import json, random, uuid
import boto3

kinesis = boto3.client("kinesis", region_name="ap-south-1")

def put(record: dict, session_id: str, ordered: bool) -> None:
    if ordered:
        key = session_id                        # ordering per session, high cardinality
    else:
        key = f"{record['type']}-{random.randrange(16)}"   # spread when order is irrelevant
    kinesis.put_record(StreamName="clicks", PartitionKey=key,
                       Data=json.dumps(record).encode())

put({"type": "view", "sku": "A1"}, session_id=str(uuid.uuid4()), ordered=True)
put({"type": "ping"}, session_id="", ordered=False)

# the per-shard view that shows a hot shard the stream average hides
cw = boto3.client("cloudwatch", region_name="ap-south-1")
for shard in kinesis.describe_stream(StreamName="clicks")["StreamDescription"]["Shards"]:
    if shard["SequenceNumberRange"].get("EndingSequenceNumber"):
        continue                            # closed shards keep their metrics forever
    stats = cw.get_metric_statistics(
        Namespace="AWS/Kinesis", MetricName="IncomingBytes", Period=300,
        StartTime="2026-12-28T00:00:00Z", EndTime="2026-12-28T01:00:00Z",
        Statistics=["Average"], Dimensions=[{"Name": "ShardId", "Value": shard["ShardId"]},
                                            {"Name": "StreamName", "Value": "clicks"}])
    print(shard["ShardId"], shard["HashKeyRange"], stats["Datapoints"])''',
   'lang': 'python'},
  {'name': 'Producers: PutRecord, PutRecords and the KPL',
   'body': "PutRecord writes one record and returns the shard id and a sequence number, which is the only durable receipt you get. PutRecords writes up to five hundred records or five megabytes in one call and returns one result per record, and a partial failure is normal: some records succeed while others come back with a throughput error, so a producer that checks only the HTTP status has silently dropped data. Retry exactly the failed entries, with jitter and a bounded attempt count, and never re-send the whole batch, because the successful records would be written twice. The Kinesis Producer Library sits in front of this with aggregation, compression and retries, at the cost of a Java process and added latency before a record is visible. Lambda and the SDK's own retries cover the small cases. Whatever the producer, records are bytes and Kinesis does not deduplicate them, so a retry after a timeout can write the same record twice and the consumer has to cope.",
   'code': r'''import json, random, time
import boto3
from botocore.exceptions import ClientError

kinesis = boto3.client("kinesis", region_name="ap-south-1")

def put_batch(records: list[dict], attempts: int = 5) -> list[dict]:
    pending = records
    for i in range(attempts):
        resp = kinesis.put_records(StreamName="clicks", Records=[
            {"PartitionKey": r["key"], "Data": json.dumps(r["body"]).encode()} for r in pending])
        failed = [(pending[j], out["ErrorCode"])
                  for j, out in enumerate(resp["Records"]) if "ErrorCode" in out]
        if not failed:
            return []
        print(f"attempt {i + 1}: {len(failed)} of {len(pending)} failed, retrying")
        pending = [rec for rec, _ in failed]        # retry only the failures
        time.sleep(min(10, 2 ** i) * (0.5 + random.random()))
    return pending                                   # hand the rest to a dead letter path

left = put_batch([{"key": "s1", "body": {"type": "view"}} for _ in range(3)])
print("unwritten:", left)''',
   'lang': 'python'},
  {'name': 'Consumers: shared throughput and enhanced fan-out',
   'body': "By default every consumer of a shard shares its 2 MB per second read allowance and its five GetRecords calls per second, so a second consumer does not get a second budget, it halves the first one. That is fine for one application and painful the moment a second team wants the same stream, because the two now compete and both see lag. Enhanced fan-out gives each registered consumer its own 2 MB per second per shard, pushed over HTTP/2 rather than polled, which removes the contention and the polling latency at a cost per consumer per shard. Lambda's event source mapping is the cheapest consumer to operate: it polls for you, batches records, retries a batch on failure and can bisect a batch to isolate a poison record. Its knobs matter, though, since batch size, the parallelisation factor and the on-failure destination decide both throughput and how much work a single bad record can destroy. Understand which model you are on before you add the third consumer.",
   'code': r'''import boto3

kinesis = boto3.client("kinesis", region_name="ap-south-1")

# shared throughput: read in a loop, always advance the iterator
shard_id = kinesis.describe_stream(StreamName="clicks")["StreamDescription"]["Shards"][0]["ShardId"]
it = kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
                                ShardIteratorType="LATEST")["ShardIterator"]
while it:
    resp = kinesis.get_records(ShardIterator=it, Limit=1000)
    for rec in resp["Records"]:
        handle(rec["PartitionKey"], rec["Data"])
    it = resp["NextShardIterator"]          # None after retention expires the iterator
    if resp["MillisBehindLatest"] > 60_000:
        print("falling behind:", resp["MillisBehindLatest"])

# enhanced fan-out: register the consumer once, then subscribe per shard
consumer = kinesis.register_stream_consumer(StreamName="clicks",
                                            ConsumerName="search-indexer")["Consumer"]
print(consumer["ConsumerARN"], consumer["ConsumerStatus"])
# the consumer then reads with SubscribeToShard over HTTP/2, 2 MB/s per shard, per consumer''',
   'lang': 'python'},
  {'name': 'Checkpointing and at-least-once processing',
   'body': "Kinesis does not track what a consumer has read. There is no committed offset on the broker, only a sequence number on each record and an iterator you hold, so the consumer owns its position and its duplicates. The usual pattern is a checkpoint table, keyed by shard, holding the last sequence number processed, written after the work is done rather than before. Because a crash can happen between processing and checkpointing, delivery is at least once: the record is replayed and processed twice, so every write must be idempotent or deduplicated on a record identifier. Checkpoint every batch or every few seconds, not every record, because the write is the expensive part, and accept a window of duplicates in exchange. The Kinesis Client Library does this for you with a DynamoDB lease table, one lease per shard, and the property worth understanding is that a lease has an owner and an expiry: two workers must never hold the same shard, and a worker that dies must lose its lease before another takes over.",
   'code': r'''import boto3, time

kinesis = boto3.client("kinesis", region_name="ap-south-1")
ddb = boto3.resource("dynamodb", region_name="ap-south-1").Table("kinesis_checkpoints")

def checkpoint(shard_id: str, seq: str, owner: str) -> None:
    ddb.put_item(Item={"shard": shard_id, "seq": seq, "owner": owner,
                       "lease_until": int(time.time()) + 30})

def resume(shard_id: str):
    row = ddb.get_item(Key={"shard": shard_id}).get("Item")
    if row and row["lease_until"] > int(time.time()):
        return kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
            ShardIteratorType="AFTER_SEQUENCE_NUMBER", StartingSequenceNumber=row["seq"])["ShardIterator"]
    return kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
                                      ShardIteratorType="TRIM_HORIZON")["ShardIterator"]

def run(shard_id: str, owner: str) -> None:
    it = resume(shard_id)
    while it:
        resp = kinesis.get_records(ShardIterator=it, Limit=500)
        for rec in resp["Records"]:
            write_once(rec["SequenceNumber"], rec["Data"])   # idempotent: same seq, same row
        if resp["Records"]:
            checkpoint(shard_id, resp["Records"][-1]["SequenceNumber"], owner)
        it = resp["NextShardIterator"]''',
   'lang': 'python'},
  {'name': 'Retention, replay and the 24 hour default',
   'body': "Records live in the stream for 24 hours by default, and the retention period can be raised to a week or, on current limits, to a year, at a cost. That window is your replay budget and nothing else. If a consumer has a bug, you have until the records expire to fix it and reprocess from an earlier iterator, and a consumer that falls further behind than the window loses data permanently with no error at all: the iterator simply expires. That is why iterator age, not throughput, is the metric to alarm on. Replay is also how a derived table gets rebuilt, a search index gets reindexed, or a new consumer gets a backfill without asking the source system for anything. Two constraints to plan around. Replay costs read throughput that live consumers are also using, so a large backfill competes with production unless the stream has spare shards or fan-out consumers. And Firehose is not replayable, so a pipeline that needs reprocessing has to keep the stream in front of it.",
   'code': r'''import boto3
from datetime import datetime, timedelta

kinesis = boto3.client("kinesis", region_name="ap-south-1")

# raise retention before you need it, and never above what you are willing to pay for
kinesis.increase_stream_retention_period(StreamName="clicks", RetentionPeriodHours=168)  # 7 days

def replay(shard_id: str, since: datetime, stop_at: datetime):
    it = kinesis.get_shard_iterator(StreamName="clicks", ShardId=shard_id,
                                    ShardIteratorType="AT_TIMESTAMP",
                                    Timestamp=since)["ShardIterator"]
    seen = 0
    while it:
        resp = kinesis.get_records(ShardIterator=it, Limit=1000)
        for rec in resp["Records"]:
            if rec["ApproximateArrivalTimestamp"] > stop_at:
                print("reached the end of the replay window after", seen, "records")
                return seen
            handle(rec["Data"])
            seen += 1
        it = resp["NextShardIterator"]

replay("shardId-000000000000", datetime.utcnow() - timedelta(days=6), datetime.utcnow())''',
   'lang': 'python'},
  {'name': 'Firehose: buffering and delivery to S3',
   'body': "Firehose is the delivery service beside the stream: it takes records, buffers them by size or by time, optionally runs a Lambda transform or a format conversion, and writes them to S3, Redshift, OpenSearch or a third party. The buffer hints are the decision that shapes everything downstream. A small buffer flushes often, which gives you many small objects and a slow, expensive query layer. A large buffer gives fewer, larger objects and a delay before the data is queryable. Firehose also does the tedious parts well: dynamic partitioning into date or tenant prefixes, Parquet conversion so Athena reads a fraction of the bytes, and an error prefix where records that failed the transform are kept instead of dropped. The limits to design around are that it is at least once, so a destination can receive duplicates, and that it is not a stream you can replay, so anything needing ordered per-key processing or reprocessing belongs in Data Streams with Firehose as one consumer.",
   'code': r'''import boto3

firehose = boto3.client("firehose", region_name="ap-south-1")

firehose.create_delivery_stream(
    DeliveryStreamName="clicks-to-s3",
    DeliveryStreamType="KinesisStreamAsSource",
    KinesisStreamSourceConfiguration={"KinesisStreamARN": STREAM_ARN, "RoleARN": ROLE_ARN},
    ExtendedS3DestinationConfiguration={
        "RoleARN": ROLE_ARN,
        "BucketARN": BUCKET_ARN,
        # partitioned output: one prefix per hour, so a query scans one hour not one month
        "Prefix": "clicks/dt=!{timestamp:yyyy-MM-dd}/hour=!{timestamp:HH}/",
        "ErrorOutputPrefix": "errors/!{firehose:error-output-type}/",
        "BufferingHints": {"SizeInMBs": 128, "IntervalInSeconds": 300},
        "CompressionFormat": "UNCOMPRESSED",
        "DataFormatConversionConfiguration": {          # write Parquet, not JSON
            "Enabled": True,
            "OutputFormatConfiguration": {"Serializer": {"ParquetSerDe": {}}},
            "SchemaConfiguration": {"DatabaseName": "analytics", "TableName": "clicks",
                                    "RoleARN": ROLE_ARN, "Region": "ap-south-1"},
        },
    })''',
   'lang': 'python'},
  {'name': 'Monitoring: iterator age and the shard-level view',
   'body': "Three metrics cover almost every Kinesis incident. GetRecords.IteratorAgeMilliseconds, per shard, is how far behind the tip of the stream a consumer is: rising age means the consumer cannot keep up, and once it passes the retention period the data is gone. WriteProvisionedThroughputExceeded means either too few shards or one hot partition key, and the two look identical at the stream level, so the per-shard breakdown is what tells them apart. ReadProvisionedThroughputExceeded means too many consumers sharing a shard, which is the signal to move to enhanced fan-out. Beyond those, watch IncomingRecords and IncomingBytes for the capacity you actually need, and the consumer's own lag in records rather than milliseconds if the consumer is a Lambda, because the event source mapping exposes an age metric too. Alarm on the age with a threshold that leaves time to act, not at the retention boundary, and put the per-shard dimension into the dashboard rather than the alarm, since one hot shard will page you about the wrong thing.",
   'code': r'''# the three alarms worth having, plus the consumer-side age Lambda exposes
import boto3

cw = boto3.client("cloudwatch", region_name="ap-south-1")

def alarm(name: str, metric: str, stat: str, threshold: float, compare: str = "GreaterThanThreshold"):
    cw.put_metric_alarm(
        AlarmName=name, Namespace="AWS/Kinesis", MetricName=metric, Statistic=stat,
        Period=300, EvaluationPeriods=3, Threshold=threshold, ComparisonOperator=compare,
        Dimensions=[{"Name": "StreamName", "Value": "clicks"}],
        TreatMissingData="notBreaching")

alarm("clicks-iterator-age", "GetRecords.IteratorAgeMilliseconds", "Maximum", 900_000)
alarm("clicks-write-throttle", "WriteProvisionedThroughputExceeded", "Sum", 1)
alarm("clicks-read-throttle", "ReadProvisionedThroughputExceeded", "Sum", 1)

# per shard, for the dashboard: a hot shard hides behind the stream average
cw.get_metric_data(MetricDataQueries=[{
    "Id": "in", "MetricStat": {"Metric": {"Namespace": "AWS/Kinesis", "MetricName": "IncomingBytes",
     "Dimensions": [{"Name": "StreamName", "Value": "clicks"}]},
     "Period": 60, "Stat": "Sum"}, "ReturnData": True}],
    StartTime="2026-12-28T00:00:00Z", EndTime="2026-12-28T02:00:00Z")''',
   'lang': 'python'},
  {'name': 'Encryption',
   'body': "Kinesis encrypts server-side with a KMS key you choose, or with the AWS-managed key for the service if you do not, and traffic to it is over TLS. Server-side encryption covers the shard storage and the transport inside the service, which satisfies most compliance requirements without a line of code, but the key policy is the part people forget: the producer needs kms:GenerateDataKey and kms:Decrypt on the key, and every consumer needs kms:Decrypt, so a policy that grants the stream but not the key fails with an access error that names the wrong resource. A customer-managed key is worth the operational cost when you need to revoke access to historical data by disabling one key, when the audit needs key usage logged, or when the data crosses a regulatory boundary. What server-side encryption does not do is protect against a compromised consumer with read permission, so personal data that should not be readable in bulk is either not put in the stream or is encrypted client-side before it is written, with the key kept out of the consumer's reach.",
   'code': r'''import json
import boto3

kinesis = boto3.client("kinesis", region_name="ap-south-1")
kms = boto3.client("kms", region_name="ap-south-1")

# a customer managed key, with the grants producers and consumers actually need
key = kms.create_key(Description="kinesis clicks")["KeyMetadata"]["KeyId"]
kms.create_alias(AliasName="alias/kinesis-clicks", TargetKeyId=key)

for principal in (PRODUCER_ROLE_ARN, CONSUMER_ROLE_ARN):
    kms.put_key_policy(KeyId=key, PolicyName="default", Policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {"Sid": "Producer", "Effect": "Allow", "Principal": {"AWS": PRODUCER_ROLE_ARN},
             "Action": ["kms:GenerateDataKey", "kms:Decrypt"], "Resource": "*"},
            {"Sid": "Consumer", "Effect": "Allow", "Principal": {"AWS": CONSUMER_ROLE_ARN},
             "Action": ["kms:Decrypt"], "Resource": "*"},
        ]}))

kinesis.start_stream_encryption(StreamName="clicks", EncryptionType="KMS", KeyId=key)
print(kinesis.describe_stream_summary(StreamName="clicks")["StreamDescriptionSummary"]["EncryptionType"])''',
   'lang': 'python'},
  {'name': 'Schema and record format',
   'body': "A Kinesis record is a partition key, a sequence number, an approximate arrival timestamp and a blob of bytes up to one megabyte. There is no schema, no content type and no validation, which is freedom for the producer and a decade of pain for the consumers. Two decisions fix that. Pick an encoding that carries its own structure: JSON for readability and small volume, Avro or Protobuf for compactness and a contract, with compression applied per record because you pay for bytes on the wire and the consumer pays to decompress. And register the schema somewhere both sides can see, such as the Glue Schema Registry, with a compatibility rule that rejects an incompatible change at publish time rather than at 3am in a consumer. Whatever the format, add the fields the consumer will otherwise have to guess: an event id for deduplication, an event type, a schema version, and the timestamp of the event itself, distinct from the arrival time, because a replay delivers yesterday's events with today's arrival timestamps.",
   'code': r'''import json, uuid
from datetime import datetime, timezone
from io import BytesIO

import boto3
from fastavro import schemaless_writer, parse_schema

SCHEMA = parse_schema({
    "type": "record", "name": "OrderPlaced", "namespace": "acme.events",
    "fields": [{"name": "event_id", "type": "string"},
               {"name": "event_type", "type": "string"},
               {"name": "schema_version", "type": "int"},
               {"name": "occurred_at", "type": "string"},
               {"name": "order_id", "type": "string"},
               {"name": "total_minor", "type": "long"}]})

def encode(order: dict) -> bytes:
    buf = BytesIO()
    schemaless_writer(buf, SCHEMA, {
        "event_id": str(uuid.uuid4()),            # consumers dedupe on this
        "event_type": "order.placed",
        "schema_version": 3,
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "order_id": order["id"],
        "total_minor": order["total_minor"],
    })
    return buf.getvalue()

kinesis = boto3.client("kinesis", region_name="ap-south-1")
payload = encode({"id": "ord_01J8X4", "total_minor": 129900})
print(len(payload), "bytes, well under the 1 MiB per-record limit")
kinesis.put_record(StreamName="orders", PartitionKey="ord_01J8X4", Data=payload)''',
   'lang': 'python'},
  {'name': 'Managed Flink and analytics',
   'body': "Two services answer the question what do I do with the stream, and they sit at different levels of power. A Lambda consumer handles one record or one batch at a time with no state of its own, which is right for enrichment, validation and writing to a database, and wrong for anything that needs to remember the last ten minutes. Managed Service for Apache Flink, which is where Kinesis Data Analytics went, runs a Flink or SQL application with real state: windowed aggregations, joins between two streams, sessionisation, and checkpointing that gives exactly-once semantics into the sink when the sink supports it. Choose by the question being asked. How many orders in the last five minutes per city is a window, so it is Flink. Is this record valid and what should it look like in the warehouse is a per-record transform, so it is Lambda. Flink costs a running application with CPU and memory whether or not data is flowing, so a small stream with one aggregation does not justify it, and a Lambda doing windowed aggregation by reading a database on every record is the expensive way to discover the same thing.",
   'code': r'''# Flink SQL over a Kinesis stream: a tumbling window, watermarked, written back out
CREATE TABLE clicks (
  event_id STRING,
  sku STRING,
  occurred_at TIMESTAMP(3),
  WATERMARK FOR occurred_at AS occurred_at - INTERVAL '5' SECOND
) WITH (
  'connector' = 'kinesis',
  'stream' = 'clicks',
  'aws.region' = 'ap-south-1',
  'format' = 'json',
  'scan.stream.initpos' = 'LATEST'
);

CREATE TABLE sku_counts (
  window_start TIMESTAMP(3),
  window_end   TIMESTAMP(3),
  sku          STRING,
  views        BIGINT
) WITH (
  'connector' = 'kinesis',
  'stream' = 'sku-counts',
  'aws.region' = 'ap-south-1',
  'format' = 'json'
);

INSERT INTO sku_counts
SELECT window_start, window_end, sku, COUNT(*) AS views
FROM TABLE(TUMBLE(TABLE clicks, DESCRIPTOR(occurred_at), INTERVAL '1' MINUTE))
GROUP BY window_start, window_end, sku;''',
   'lang': 'sql'},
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
