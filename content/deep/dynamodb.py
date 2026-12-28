# -*- coding: utf-8 -*-
"""Deep page: DynamoDB."""

PAGE = {
    'title': 'DynamoDB',
    'standfirst': 'DynamoDB is a key value store that promises single digit millisecond reads and writes at any size, and charges you for the promise in capacity units and in design constraints. You cannot ask it a question it was not designed to answer, so the access patterns come first and the table comes after. The table is the design, and the key is the design document.',
    'what': {
     'plain': 'DynamoDB is a managed NoSQL database where every item lives in a table and is addressed by its primary key: a partition key on its own, or a partition key plus a sort key. There are no joins, no server to size and no schema beyond the key. You read with GetItem by key, or Query within one partition key and a range of sort keys; everything else is a Scan, which reads the table and pays for it. Capacity is bought as read and write units, either provisioned or on demand, and the design work is choosing keys that make your real queries cheap. Everything else is arithmetic and key design.',
     'picture': 'Think of a wall of pigeonholes with a label on each. Finding a letter by its label is instant; finding every letter that mentions a word means opening all of them. DynamoDB is that wall, and the design decision is what you write on the labels, because a query can only start from a label and move along the shelf behind it.',
     'aside': 'The sentence that saves the most time: in DynamoDB you design for access patterns, not for entities. If you start from a normalised model and then look for a way to query it, you will end up scanning.',
    },
    'why': {
     'problem': 'A relational database gives you a flexible query language and a server that gets slower and more expensive as the data grows, with a ceiling you eventually hit. DynamoDB removes the server and the ceiling, and in exchange removes the flexibility: the queries are fixed by the keys at design time, and a new question can mean a new index or a redesign. The cost of that trade is paid in design time, up front, by someone who understands the queries.',
     'before': 'Before DynamoDB, the usual answer to a growing write heavy workload was a bigger instance, then read replicas, then a sharding layer written by hand, with a rebalancing plan nobody had tested. The managed alternative trades the operational work for a design constraint that is easier to live with when the workload is known and hard to live with when it is not.',
     'aside': 'The failure mode to name: modelling like a relational database and then scanning. It works in development with a thousand items and becomes a capacity bill and a timeout in production.',
    },
    'concepts': [
     {
      'name': 'Tables, items and the access pattern first rule',
      'body': 'An item is a bag of attributes with one primary key and a maximum size of 400 KB, and attributes can be added per item without a migration, which is the freedom that makes DynamoDB feel easy at the start. The rule that governs the whole design is that you list the access patterns before the table: what each screen and each job needs to read, which of those reads are by a known key, which need a range, and which need a filter. Each pattern becomes a Query with a key that serves it, and the patterns you cannot serve with a key become either a second index or a design change. Writing that list is the actual work, and it is the step that gets skipped by teams who then discover their reporting query is a Scan over everything. Writing that list takes an hour and saves a quarter, and it is the only artifact from the design that a reviewer can actually check.',
      'code': '''# access patterns, written before the table
# 1. order by id                        -> GetItem(pk=ORDER#id)
# 2. orders for a customer, newest first -> Query(pk=CUST#id, sk begins_with ORDER#)
# 3. order lines for an order            -> Query(pk=ORDER#id, sk begins_with LINE#)
# 4. unpaid orders, ops queue            -> GSI1(pk=STATUS#unpaid, sk=placed_at)
# 5. daily totals                        -> not DynamoDB: aggregate on write, or a warehouse

# an item: 400 KB maximum, attributes are free form
{
  "pk": "ORDER#ord_7f3a",
  "sk": "LINE#1",
  "qty": 2,
  "sku": "SKU-19",
  "price_minor": 49900,
  "currency": "INR"
}''',
      'lang': 'json',
     },
     {
      'name': 'Partition keys, sort keys and item collections',
      'body': 'The partition key is hashed to choose a physical partition, and that decision is permanent: an item cannot change its partition key without being written again and deleted. The sort key orders items inside the partition, which is what makes a range query cheap, and it is also what creates an item collection, the set of items sharing a partition key, which is the closest thing DynamoDB has to a join. That is why the key is usually overloaded: a prefix says what kind of thing it is, so ORDER#ord_7f3a and CUST#cus_9f2a can sit in the same table with different meanings, and a single Query can return an order and its lines because they share the order prefix. The constraint to remember is that a partition is a unit of both storage and throughput, and a partition key with few distinct values puts everything on one partition no matter how much capacity the table has. A sort key that starts with a timestamp is the cheapest way to get newest first, and it is also how you make a range query the only query a screen needs.',
      'code': '''# composite key, overloaded with prefixes
pk = "CUST#cus_9f2a"      # partition key: who owns this
sk = "ORDER#2026-12-28#ord_7f3a"   # sort key: ordered by date, then id

# query one customer's orders, newest first, one partition
Query(
    KeyConditionExpression="pk = :pk AND begins_with(sk, :prefix)",
    ExpressionAttributeValues={":pk": "CUST#cus_9f2a", ":prefix": "ORDER#"},
    ScanIndexForward=False,
    Limit=20,
)

# the item collection: everything under one order
# pk=ORDER#ord_7f3a  sk=LINE#1 ... LINE#9
# a Query on pk returns the order and its lines together''',
      'lang': 'python',
     },
     {
      'name': 'Indexes: GSI, LSI and what they cost',
      'body': "A secondary index is a second set of keys over the same items, and the two kinds differ in ways that matter. A global secondary index has its own partition and sort key, can be created after the table exists, and is always eventually consistent, so a read straight after a write can miss the change. A local secondary index keeps the table's partition key and uses a different sort key, can only be created with the table, and allows strongly consistent reads, at the cost of a 10 GB ceiling per partition key value. Both are paid for: a GSI has its own capacity, either provisioned separately or drawn from the table in on demand mode, and every write to the base table that touches indexed attributes is a write to the index too. That is why indexes are designed against the access pattern list rather than added on request, and why a projection of ALL on a large table doubles the storage. Treat each index as a product decision with a monthly cost attached, because that is what it is.",
      'code': '''# GSI: its own keys, eventually consistent, created any time
GSI1:
  PartitionKey: status          # e.g. "unpaid"
  SortKey: placed_at
  Projection: INCLUDE [total, customer_id]   # not ALL, unless you need it

# LSI: same partition key, different sort key, table creation only
LSI1:
  PartitionKey: pk              # must equal the table's partition key
  SortKey: total
  Projection: KEYS_ONLY
# ceiling: 10 GB of items per partition key value across the collection

# the read that must be fresh goes to the base table, not the GSI
GetItem(TableName="orders", Key={"pk": "ORDER#ord_7f3a", "sk": "META"})''',
      'lang': 'yaml',
     },
     {
      'name': 'Capacity: on-demand, provisioned and throttling',
      'body': 'Capacity is measured in units, and the arithmetic is worth knowing because it explains the bill and the throttles. One read capacity unit is one strongly consistent read per second of an item up to 4 KB, so a 12 KB item costs three; one write capacity unit is one write per second of an item up to 1 KB, so a 3 KB item costs three. Provisioned mode buys a number of units and autoscaling adjusts them slowly, which is cheap and predictable for steady traffic. On demand mode charges per request and scales automatically, but a table new to a spike can still throttle: it adapts to roughly double its previous peak, so a launch that goes from zero to a thousand requests a second hits ProvisionedThroughputExceededException anyway. The response is a retry with exponential backoff and jitter, and a design that spreads the load rather than concentrating it. Buy capacity from the arithmetic and from the metrics, and let the client retry with backoff rather than the table absorb the peak.',
      'code': '''# the arithmetic
# 1 RCU  = 1 strongly consistent read/s of <= 4 KB  (2 eventually consistent reads)
# 1 WCU  = 1 write/s of <= 1 KB
# a 12 KB item read strongly, 100 times a second = 12 x 100 = 1200 RCU

# provisioned with autoscaling: cheap, slow to react
BillingMode: PROVISIONED
ProvisionedThroughput: { ReadCapacityUnits: 100, WriteCapacityUnits: 50 }

# on demand: per request, adapts, but not instantly for a new peak
BillingMode: PAY_PER_REQUEST

# the client side that turns a throttle into a delay, not an error
from botocore.config import Config
client = boto3.client("dynamodb", config=Config(
    retries={"max_attempts": 10, "mode": "adaptive"}))''',
      'lang': 'python',
     },
     {
      'name': 'Single table design',
      'body': "Single table design is the technique of putting several entity types in one table so that the items a screen needs come back in one Query instead of several round trips. It works because the key is overloaded: an order, its lines and the customer's index entry can all live under keys that sort together, so a page that used to need four calls needs one. The cost is that the table becomes an application specific artifact: the keys encode the queries, so a new screen can require a new item type or a new index, and the schema lives in the code rather than in a data dictionary. It is the right answer for a workload with known access patterns and high request volume, and the wrong answer for a small application with ad hoc queries, where separate tables and a GSI or two are easier to reason about and cost less to change. The technique is not about one table for its own sake; it is about one round trip per screen, which is what latency and cost both reward.",
      'code': '''# one table, four item types, two access patterns served by one Query
pk                  sk                        type
CUST#cus_9f2a       PROFILE                   customer
CUST#cus_9f2a       ORDER#2026-12-28#ord_7f3a  order summary
ORDER#ord_7f3a      META                      order
ORDER#ord_7f3a      LINE#1                    order line
ORDER#ord_7f3a      LINE#2                    order line

# the order page: one Query on pk=ORDER#ord_7f3a returns META and both lines
# the customer page: one Query on pk=CUST#cus_9f2a returns the profile and summaries

# the trade: this table knows the screens. A new screen may mean a new index.''',
      'lang': 'text',
     },
     {
      'name': 'Transactions, conditional writes and consistency',
      'body': 'A conditional write is the primitive everything else is built from: put or update an item only if a condition holds, and the call fails with ConditionalCheckFailedException when it does not. That is how a double booking is prevented without a lock, and how optimistic concurrency works, by carrying a version attribute and asserting the version you read. Transactions extend it to up to a hundred items across tables with all or nothing semantics, at twice the write cost, and they are for the small set of invariants that cannot be eventual: a balance and its ledger entry, an inventory decrement and an order line. What they are not is a substitute for a good key design, because a transaction that touches one hot item still contends on that item. On the read side the default is eventually consistent, and ConsistentRead=True doubles the read cost to give you the latest committed value from the leader partition. Conditional writes and transactions solve different problems, and reaching for the heavier one first is how a cheap design becomes an expensive one.',
      'code': '''# conditional write: one seat, one buyer
client.put_item(
    TableName="seats",
    Item={"pk": "SHOW#s1", "sk": "SEAT#A12", "holder": user_id},
    ConditionExpression="attribute_not_exists(holder)",
)
# ConditionalCheckFailedException -> somebody else has it

# optimistic locking on an update
client.update_item(
    TableName="orders",
    Key={"pk": "ORDER#ord_7f3a", "sk": "META"},
    UpdateExpression="SET #s = :new, version = version + :one",
    ConditionExpression="version = :seen",
    ExpressionAttributeValues={":new": "shipped", ":one": 1, ":seen": 3},
)

# transaction: decrement stock and create the order line together
client.transact_write_items(TransactItems=[
    {"Update": {"TableName": "stock", "Key": {...},
                "UpdateExpression": "SET qty = qty - :one",
                "ConditionExpression": "qty >= :one"}},
    {"Put": {"TableName": "orders", "Item": {...},
             "ConditionExpression": "attribute_not_exists(pk)"}},
])''',
      'lang': 'python',
     },
     {
      'name': 'Streams, TTL and event driven tables',
      'body': 'A stream is an ordered log of item level changes with a twenty four hour retention, and it is the mechanism that lets other systems react without polling the table. Each record carries the keys and, depending on the view type, the old and new image, so a consumer can publish an event, update a search index or invalidate a cache; a Lambda trigger with an iterator is the common shape, and the ordering guarantee is per item, not across the table. TTL is a timestamp attribute that DynamoDB uses to delete expired items in the background, typically within a couple of days rather than at the exact second, and those deletions also appear in the stream, which is how you turn expiry into an event. The pair is what makes a DynamoDB table a source of truth for a wider system, and the discipline it needs is the same as any event feed: consumers must be idempotent, because a record can be delivered more than once. A stream plus a TTL turns a table into a component of a larger system, and the discipline it needs is the same as any event feed.',
      'code': '''# TTL: epoch seconds in a number attribute, deletion is background and not exact
client.update_item(
    TableName="sessions",
    Key={"pk": "SESSION#abc", "sk": "META"},
    UpdateExpression="SET expires_at = :t",
    ExpressionAttributeValues={":t": int(time.time()) + 3600},
)
# table setting: TimeToLiveSpecification -> AttributeName=expires_at, Enabled=True

# stream view type decides what the consumer sees
StreamSpecification: { StreamEnabled: True, StreamViewType: NEW_AND_OLD_IMAGES }

# consumer: ordered per item, at least once, so deduplicate on eventID
def handler(event, context):
    for record in event["Records"]:
        if seen(record["eventID"]):
            continue
        if record["eventName"] in ("INSERT", "MODIFY"):
            publish(record["dynamodb"]["NewImage"])''',
      'lang': 'python',
     },
     {
      'name': 'Hot partitions and how to spot them',
      'body': "Throughput is shared per partition, so a table can have plenty of capacity and still throttle because every request lands on one partition. The usual causes are a low cardinality key, a key built from a date or a status so that today's data all lands together, a single item that everybody reads, and a write pattern that concentrates on one customer during a burst. Adaptive capacity moves some of that traffic, but it is mitigation rather than a fix. The signs are visible in CloudWatch: throttled requests with high consumed capacity, a partition level hot spot in the contributor insights view, and latency that rises while overall capacity looks fine. The fixes are design fixes: add a random suffix to spread a hot key, use a composite key that includes a high cardinality attribute, cache the celebrity item, or move the counter to a sharded counter with an aggregation on read. Hot partitions are a design bug that presents as a capacity bug, which is why the key deserves more review than the code around it.",
      'code': '''# the bad key: every write for today lands on one partition
pk = "DATE#2026-12-28"

# spread it: a bucket suffix, read the buckets and merge
pk = f"DATE#2026-12-28#{random.randrange(0, 10)}"
# read: 10 Queries, then sum. Cheap, because each is a key lookup.

# a sharded counter for the one item everybody writes
client.update_item(TableName="counters",
    Key={"pk": f"VIEWS#page-1#{random.randrange(0, 20)}", "sk": "COUNT"},
    UpdateExpression="ADD #c :one",
    ExpressionAttributeValues={":one": 1})

# and the signal, in CloudWatch
# ThrottledRequests > 0 with ConsumedWriteCapacityUnits below the table's limit
# Contributor Insights: top partition keys by consumed capacity''',
      'lang': 'python',
     },
     {
      'name': 'Pagination with LastEvaluatedKey',
      'body': 'A DynamoDB query or scan never returns everything: it reads up to 1 MB of items and stops, returning a `LastEvaluatedKey` when there is more. That key is not an offset, it is the position of the last item read, which is why it is the only correct way to page: an offset would have to skip items it had already read, and the service has no such concept. Three consequences. A page can be smaller than your `Limit` even when more items exist, because the 1 MB cap is on the bytes read, not the items returned, so `Limit` is a ceiling and not a promise. A filtered query can return zero items with a non-empty `LastEvaluatedKey`, because the filter runs after the read, so a client that stops on an empty page loses data. And the loop must pass the key back verbatim in `ExclusiveStartKey` until it comes back absent, which is the only reliable termination condition. The mistake is paginating with a scan and a `Limit`, which is both expensive and wrong for anything user-facing.',
      'code': '''import boto3

def all_items_for_customer(table_name, customer_id):
    table = boto3.resource("dynamodb").Table(table_name)
    items, pages, scanned = [], 0, 0
    kwargs = {
        "KeyConditionExpression": "pk = :pk",
        "ExpressionAttributeValues": {":pk": f"CUSTOMER#{customer_id}"},
    }

    while True:
        resp = table.query(**kwargs)
        pages += 1
        scanned += resp.get("ScannedCount", 0)
        items.extend(resp.get("Items", []))

        # the only reliable termination: the key is absent when the read is done
        last = resp.get("LastEvaluatedKey")
        if not last:
            break
        kwargs["ExclusiveStartKey"] = last

        # a page can be empty and still have more: the 1 MB cap is on bytes read,
        # so stopping on an empty page loses items
    return items, pages, scanned

# what the response tells you:
#   Count              items returned after the filter
#   ScannedCount       items read before the filter, which is what you pay for
#   LastEvaluatedKey   present means more, absent means done
#
# the mistakes: paginating a scan with Limit and treating an empty page as the
# end, and building an offset out of the key instead of passing it back as is.''',
      'lang': 'python',
     },
     {
      'name': 'Backups and point-in-time recovery',
      'body': "DynamoDB gives you two different recovery tools and they answer different questions. Point-in-time recovery keeps a continuous backup for 35 days and lets you restore to any second in that window, which is what you use after a bad deploy deleted rows an hour ago. On-demand backups are snapshots you name and keep until you delete them, which is what you use for a retention requirement or before a risky migration. Both restore into a new table, never in place, which is the important operational fact: recovery means repointing the application at a new table name, so the recovery plan is a config change and a redeploy rather than a button. Restores are also not instant for a large table, and the restored table comes back with its data but not its auto scaling, its streams, its TTL settings or its indexes' capacity, so the runbook has to include those. The mistake is enabling PITR and assuming it covers a schema change, which it does not: a restore reverts data, not code.",
      'code': '''import boto3

ddb = boto3.client("dynamodb")

# continuous backup: restore to any second in the last 35 days
ddb.update_continuous_backups(
    TableName="orders",
    PointInTimeRecoverySpecification={"PointInTimeRecoveryEnabled": True},
)

# restore into a NEW table, never in place. the application has to be pointed at it.
ddb.restore_table_to_point_in_time(
    TargetTableName="orders-restored-20260112",
    SourceTableName="orders",
    RestoreDateTime="2026-01-12T09:30:00Z",     # the second before the bad deploy
    UseLatestRestorableTime=False,
    BillingModeOverride="PAY_PER_REQUEST",      # capacity settings are not restored
)

# a named snapshot you keep for a retention requirement or before a migration
ddb.create_backup(TableName="orders", BackupName="orders-pre-migration-20260112")

# what a restore does NOT bring back, and the runbook has to re-apply:
#   auto scaling policies, stream settings, TTL configuration, tags
# and it does not revert code: a schema change that wrote bad rows is reverted
# only if you also redeploy the old code against the restored table.''',
      'lang': 'python',
     },
     {
      'name': 'Global tables and multi-region',
      'body': "A global table replicates a table across regions with last-writer-wins conflict resolution per item, so a write in Mumbai appears in Frankfurt within about a second and both regions can accept writes. What that gives you is a local read and a local write in each region, which removes a transatlantic round trip from every request and keeps the service writable when one region is lost. What it costs is subtlety. There is no cross-region transaction, so a conditional write that succeeds in one region can be overwritten by a concurrent write in another, and the winner is decided by the timestamp attached at write time, not by the order a user experienced. Read-your-writes holds in the region that took the write, and only eventually elsewhere, which is why a redirect to a different region can show a user their own update missing. And every write is paid for twice, once in each region's capacity, plus the replication traffic. The mistake is adding global tables to fix latency without checking that the access pattern tolerates last-writer-wins.",
      'code': '''import boto3

client = boto3.client("dynamodb", region_name="ap-south-1")

# add a replica region: the table must already exist with streams enabled
client.update_table(
    TableName="orders",
    ReplicaUpdates=[{"Create": {"RegionName": "eu-central-1"}}],
)

# a write in the local region is replicated asynchronously to the other
client.put_item(
    TableName="orders",
    Item={"pk": {"S": "ORDER#8812"}, "status": {"S": "paid"}},
)

# the conflict rule to design around: last writer wins, per item, by write time
#   - no cross-region transaction, so a conditional write is only conditional
#     within its own region
#   - read-your-writes holds locally, and only eventually in the other region
#   - every write costs capacity in both regions plus replication traffic
#
# the pattern that keeps this safe: partition the keys so a given item has one
# owning region (a home region in the key), and treat the other region's copy
# as a read replica rather than an equal writer.''',
      'lang': 'python',
     },
     {
      'name': 'Encryption',
      'body': 'Every DynamoDB table is encrypted at rest by default, with an AWS-owned key you neither see nor manage, so the baseline question is not whether but which key. An AWS-managed key per account and service gives you a separate key, an audit trail in CloudTrail of its use, and the ability to disable it, which is what most compliance reviews actually ask for. A customer-managed key in KMS adds a key policy you control, a rotation schedule, the ability to revoke access by disabling the key, and cross-account access rules, at the cost of a KMS request per table operation and the operational risk that a disabled key makes the table unreadable. In transit the SDK uses TLS, and the traffic you have to think about is the replication between regions for a global table, which is encrypted like any other AWS traffic. Encryption does not cover the things people assume it covers: it does not hide item sizes, keys or access patterns from someone with read permission, and it does not stop an application from writing a PAN into a column that should not hold one.',
      'code': '''import boto3

ddb = boto3.client("dynamodb")

# default: an AWS-owned key, no configuration, no audit trail of your own
ddb.create_table(
    TableName="sessions",
    KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
    AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
    BillingMode="PAY_PER_REQUEST",
)

# a customer-managed key: you control the policy, rotation and revocation
ddb.create_table(
    TableName="payments",
    KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
    AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
    BillingMode="PAY_PER_REQUEST",
    SSESpecification={
        "Enabled": True,
        "SSEType": "KMS",
        "KMSMasterKeyId": "arn:aws:kms:ap-south-1:111122223333:key/abcd-1234",
    },
)

# what each choice buys:
#   AWS-owned key    encrypted, no key to manage, no CloudTrail key events
#   AWS-managed key  a per-service key, key use visible in CloudTrail, disable-able
#   customer key     your key policy, rotation, revocation, cross-account rules,
#                    and a KMS call per operation plus the risk of disabling it
#
# what encryption does not do: hide keys, item sizes or access patterns from a
# principal with read permission, or stop an application writing a PAN it
# should never have received.''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'The reporting screen that scanned the table every minute',
      'problem': 'An operations dashboard refreshed every minute and took nine seconds. It needed the count of unpaid orders, and the code did a Scan with a filter on status. The table had forty million items, so each refresh read all of them and the capacity bill arrived before the complaint did.',
      'steps': [
       {
        'text': 'Confirm it is a Scan rather than a Query, because the fix depends on which one it is.',
        'code': '''resp = client.scan(TableName="orders",
    FilterExpression="#s = :unpaid",
    ExpressionAttributeNames={"#s": "status"},
    ExpressionAttributeValues={":unpaid": "unpaid"})
# ScannedCount 40000000, Count 1200
# a filter runs after the read, so you pay for everything it discards''',
       },
       {
        'text': 'Add a sparse GSI keyed on status, so only the items you care about are in the index at all.',
        'code': r'''# item gets gsi1pk only while it is unpaid
{"pk": "ORDER#ord_7f3a", "sk": "META", "status": "unpaid",
 "gsi1pk": "STATUS#unpaid", "gsi1sk": "2026-12-28T10:41:00Z"}

# the write that changes status removes gsi1pk, so the index stays small
UpdateExpression="SET #s = :paid REMOVE gsi1pk, gsi1sk\"''',
       },
       {
        'text': 'Replace the Scan with a Query on the index, paginated, and cache the count for the refresh interval.',
        'code': '''def unpaid_count():
    total, kwargs = 0, {"TableName": "orders", "IndexName": "gsi1",
        "KeyConditionExpression": "gsi1pk = :s",
        "Select": "COUNT",
        "ExpressionAttributeValues": {":s": "STATUS#unpaid"}}
    while True:
        r = client.query(**kwargs)
        total += r["Count"]
        if "LastEvaluatedKey" not in r:
            return total
        kwargs["ExclusiveStartKey"] = r["LastEvaluatedKey"]''',
       },
       {
        'text': 'Move the number that has to be exact and instant to an aggregate written on the transition, so the dashboard reads one item.',
        'code': '''# on status change: ADD to a counter item
UpdateExpression="ADD unpaid_count :one"   # and :minus_one on the other side
# dashboard: GetItem(pk=METRIC#unpaid) -> one read, single digit ms''',
       },
      ],
      'final': 'The filter did not make the read cheaper, it only made the result smaller. A sparse index turns a full scan into a key lookup, and an aggregate on write turns a count into a single GetItem. The lesson is that in DynamoDB the cost of a query is decided by the key, not by the filter. Cost follows the key, and the key is a design decision you can still change in a review.',
     },
     {
      'title': 'The seat that sold twice',
      'problem': 'A ticketing flow read a seat, checked that it was free, and wrote the buyer. Under a queue of waiting buyers two requests read the same free seat and both wrote, so the seat sold twice. Nothing in the code was wrong in a single user test.',
      'steps': [
       {
        'text': 'Reproduce it with concurrency, because a read then write is only wrong when two of them overlap.',
        'code': '''# two threads, same seat, no condition
get_item(pk="SHOW#s1", sk="SEAT#A12")   # both see holder absent
put_item(holder=user_a)                 # both succeed
put_item(holder=user_b)                 # last write wins''',
       },
       {
        'text': 'Make the write conditional on the state you read, so the second one fails instead of overwriting.',
        'code': '''client.put_item(TableName="seats",
    Item={"pk": "SHOW#s1", "sk": "SEAT#A12", "holder": user_a},
    ConditionExpression="attribute_not_exists(holder)")''',
       },
       {
        'text': 'Handle the failure as a normal outcome, not an exception to log: the buyer gets a different seat or a clear message.',
        'code': '''try:
    reserve(seat, user_a)
except client.exceptions.ConditionalCheckFailedException:
    return offer_alternative(seat)''',
       },
       {
        'text': 'Add the invariant test that would have caught it: N concurrent reservations for one seat, exactly one success.',
        'code': '''with ThreadPoolExecutor(max_workers=20) as pool:
    results = list(pool.map(lambda u: reserve("SEAT#A12", u), users))
assert sum(r == "reserved" for r in results) == 1''',
       },
      ],
      'final': 'A read followed by a write is a race with a window as wide as the network. The conditional write closes the window on the server, and the test with twenty concurrent buyers is what proves it stays closed. Optimistic locking is the same idea with a version number when the condition is the whole item. The test with concurrency is the artifact that keeps the invariant true after the next refactor.',
     },
     {
      'title': 'Midnight, and every write went to one partition',
      'problem': 'An events table keyed by date started throttling every night at midnight. Provisioned capacity was at twenty percent. The key was the date, so the first minutes of each day put every write on one partition while the rest of the table sat idle.',
      'steps': [
       {
        'text': 'Read the throttles against consumed capacity, which is the signature of a hot partition rather than a capacity shortfall.',
        'code': '''# CloudWatch, 23:58 to 00:10
# ThrottledRequests: spiking
# ConsumedWriteCapacityUnits: about 20% of provisioned
# -> the table has capacity, one partition does not''',
       },
       {
        'text': 'Look at the key. Every item for a day shares one hash, so the partition is the day.',
        'code': 'pk = "DATE#2026-12-29"   # one value for the whole day',
       },
       {
        'text': 'Add a bucket to the key so writes spread, and accept that reads now fan out and merge.',
        'code': '''pk = f"DATE#2026-12-29#{random.randrange(0, 20)}"

def count_for_day(day):
    total = 0
    for b in range(20):
        r = client.query(TableName="events",
            KeyConditionExpression="pk = :pk",
            Select="COUNT",
            ExpressionAttributeValues={":pk": f"DATE#{day}#{b}"})
        total += r["Count"]
    return total''',
       },
       {
        'text': 'Keep the aggregation cheap by writing the day total to a separate counter item, so dashboards read one key instead of twenty.',
        'code': '''client.update_item(TableName="events",
    Key={"pk": f"DAYTOTAL#{day}", "sk": "COUNT"},
    UpdateExpression="ADD #c :one",
    ExpressionAttributeValues={":one": 1})
# one hot item is fine at low write rates; shard it too if it becomes the hot spot''',
       },
      ],
      'final': 'Provisioned capacity is a table level number and throttling is decided per partition, so a table can be throttled and underused at the same time. The fix is in the key: spread the writes with a bucket, and pay for it with a fan out on the read that you make cheap with an aggregate. A capacity graph that does not match the throttles is telling you about partitions, not about capacity.',
     },
     {
      'title': 'The read after the write that came back empty',
      'problem': 'A profile update wrote to the table and immediately read it back through a global secondary index. The page showed the old value for about a second. The GSI was eventually consistent, and the test that caught it was a user noticing, not a suite.',
      'steps': [
       {
        'text': 'Identify which read went to the index, because a GSI can never be read strongly consistently.',
        'code': '''# write
put_item(pk="USER#u1", sk="PROFILE", name="new name", gsi1pk="EMAIL#a@b.c")
# read straight after, through the index
query(IndexName="gsi1", KeyConditionExpression="gsi1pk = :e", ...)''',
       },
       {
        'text': 'Send the read that must be fresh to the base table by key, where it is strongly consistent if you ask.',
        'code': '''get_item(TableName="users", Key={"pk": "USER#u1", "sk": "PROFILE"},
         ConsistentRead=True)''',
       },
       {
        'text': 'If the read genuinely needs the index, make the write return what the client needs, so the immediate read is not necessary.',
        'code': '''client.update_item(..., ReturnValues="ALL_NEW")
# the response carries the new item; the page renders from it''',
       },
       {
        'text': 'Document the consistency of every index next to the access pattern, so the next person does not learn it from a bug report.',
        'code': '''# access patterns
# 2. profile by user id     -> GetItem, base table, ConsistentRead=True
# 3. profile by email       -> GSI1, EVENTUALLY CONSISTENT (no read after write)''',
       },
      ],
      'final': 'A GSI is a copy that catches up, and asking it for a read after a write is asking a copy to be the original. Reads that follow a write go to the base table by key, or the write returns the new state so no read is needed. The cheapest consistency fix is to need one fewer read.',
     },
    ],
    'mistakes': [
     {
      'title': 'Scanning because the query language is missing',
      'wrong': 'resp = client.scan(TableName="orders", FilterExpression="#s = :unpaid", ...)',
      'right': '''# a sparse index on exactly the items the screen needs
resp = client.query(TableName="orders", IndexName="gsi1",
    KeyConditionExpression="gsi1pk = :s", ...)''',
      'why': 'A filter is applied after the read, so a Scan with a filter costs the same as a Scan and returns less. In development the table is small and the difference is invisible; in production it is the whole bill. If a screen needs a question answered by a filter, the answer is an index whose key is that filter.',
     },
     {
      'title': 'Choosing a key with too few distinct values',
      'wrong': '''pk = "DATE#2026-12-28"      # one partition per day
pk = "STATUS#unpaid"        # a handful of partitions for the whole table''',
      'right': '''pk = f"DATE#2026-12-28#{bucket}"   # spread, then fan out on read
pk = f"STATUS#unpaid#{customer_id}"  # high cardinality inside the partition''',
      'why': 'Throughput is shared per partition, so a low cardinality key concentrates every request on one of them while the rest of the table idles. Provisioned capacity is a table level number, which is why the throttling looks inexplicable until you look at the key.',
     },
     {
      'title': 'Reading a GSI immediately after a write',
      'wrong': 'put_item(...); query(IndexName="gsi1", ...)   # stale, sometimes',
      'right': '''put_item(..., ReturnValues="ALL_NEW")          # render from the response
# or get_item(..., ConsistentRead=True) on the base table''',
      'why': 'A global secondary index is eventually consistent by design, and there is no strongly consistent read for it. The bug is intermittent, which makes it expensive: it appears under load, disappears in a test, and gets blamed on caching.',
     },
     {
      'title': 'Treating a transaction as a lock',
      'wrong': 'transact_write_items([...])   # on one hot item, at peak, expecting it to serialise',
      'right': '# conditional write on the item, plus a retry with backoff and a queue',
      'why': 'A transaction gives all or nothing across items, at twice the write cost, and it still contends on the items it touches. Using it to serialise access to one popular item turns a throughput problem into a latency and cost problem. Conditional writes plus retries are the cheaper primitive.',
     },
     {
      'title': 'Forgetting that item size is charged in blocks',
      'wrong': '# 3 KB item, 100 writes a second, provisioned 100 WCU',
      'right': '# 3 KB item = 3 WCU per write, so 300 WCU for 100 writes a second',
      'why': 'Capacity is bought in 1 KB write blocks and 4 KB read blocks, rounded up, so a large item costs several units and a large item read strongly costs double. The arithmetic is simple and it is the difference between a table that throttles at a third of the expected traffic and one that does not.',
     },
    ],
    'interview': [
     {
      'q': 'What is the primary key and why does it matter so much?',
      'a': 'It is a partition key alone, or a partition key plus a sort key. The partition key is hashed to pick a partition, which fixes where the item lives and how throughput is spread, and the sort key orders items inside it. Every cheap read starts from that key, so the key decides which questions the table can answer.',
     },
     {
      'q': 'Query versus Scan?',
      'a': 'A Query starts from one partition key and optionally a range of sort keys, so it reads only what it needs. A Scan reads the table, page by page, and a filter is applied after the read, so you pay for everything it discards. A Scan belongs in a batch job or a migration, never in a request path.',
     },
     {
      'q': 'GSI or LSI?',
      'a': "A GSI has its own partition and sort key, can be added later, and is eventually consistent only. An LSI keeps the table's partition key with a different sort key, allows strongly consistent reads, and must be created with the table, with a 10 GB limit per partition key value. Most designs use GSIs, because the ability to add one later matters more than consistency.",
     },
     {
      'q': 'How do you calculate read and write capacity?',
      'a': 'One write unit is one write per second of an item up to 1 KB, so a 3 KB item costs three. One read unit is one strongly consistent read per second of an item up to 4 KB, doubled for eventually consistent reads. Multiply by the request rate, round item sizes up to the block, and remember that indexes consume capacity too.',
     },
     {
      'q': 'Why is my table throttling when capacity looks fine?',
      'a': 'Because capacity is shared per partition, and a low cardinality or badly shaped key concentrates traffic on one of them. Check throttled requests against consumed capacity: if consumed is well below provisioned and throttling is high, it is a hot partition, and the fix is the key, not more capacity.',
     },
     {
      'q': 'How do you prevent a double write in DynamoDB?',
      'a': 'A conditional write: put or update with a ConditionExpression such as attribute_not_exists on the key or version = the version you read. It fails atomically on the server, and the failure is a normal outcome your code handles. Transactions extend the same idea across up to a hundred items at twice the write cost.',
     },
     {
      'q': 'What is single table design and when is it wrong?',
      'a': 'Putting several entity types in one table with overloaded keys so one Query returns everything a screen needs. It is right for known access patterns and high volume. It is wrong when the patterns are still changing or the queries are ad hoc, because the keys encode the screens and a new question can force a new index or a redesign.',
     },
     {
      'q': 'How do you react to a change in the table?',
      'a': 'A stream: an ordered log of item changes with twenty four hour retention, consumed by a Lambda or a Kinesis style reader, with at least once delivery and ordering per item. It is how you publish events, update a search index or invalidate a cache without polling the table.',
     },
     {
      'q': 'What does TTL actually guarantee?',
      'a': 'That the item will be deleted some time after the timestamp, typically within a couple of days, and that the deletion appears in the stream. It does not guarantee deletion at the second, so a read can still return an expired item and any logic that must not see it has to check the attribute itself.',
     },
     {
      'q': 'When would you not use DynamoDB?',
      'a': "When the queries are unknown or ad hoc, when you need joins and ad hoc aggregation, when the data fits comfortably in a relational database that the team already runs, or when you need multi item transactions at high volume. A relational database with indexes is cheaper to change, and DynamoDB's advantage only pays off when the access patterns are known and the scale is real.",
     },
     {
      'q': 'How does DynamoDB pagination actually work, and what is the trap?',
      'a': 'A query or scan reads up to 1 MB and returns a LastEvaluatedKey when there is more; you pass it back as ExclusiveStartKey until it comes back absent. The trap is treating Limit as a page size and an empty page as the end, because the filter runs after the read, so an empty page can still have more behind it.',
     },
     {
      'q': 'Point-in-time recovery or an on-demand backup?',
      'a': 'PITR for the last 35 days at second granularity, which is what you use after a bad deploy deleted rows; on-demand backups for a named snapshot you keep for retention or take before a migration. Both restore into a new table, so recovery is a config change and a redeploy, and neither restores auto scaling, streams or TTL settings.',
     },
     {
      'q': 'What do global tables cost you beyond money?',
      'a': 'No cross-region transactions and last-writer-wins per item, so a conditional write is only conditional in its own region and read-your-writes holds locally but only eventually elsewhere. Every write is paid in both regions plus replication traffic. The safe pattern is to give each key a home region rather than letting both regions write as equals.',
     },
     {
      'q': 'Is a DynamoDB table encrypted by default, and what does the key choice change?',
      'a': 'Yes, with an AWS-owned key. An AWS-managed key gives a per-service key with CloudTrail visibility of key use and the ability to disable it; a customer-managed key adds your policy, rotation, revocation and cross-account rules at the cost of a KMS call per operation and the risk of disabling it. None of it hides keys, sizes or access patterns from a principal that can read.',
     },
    ],
    'practice': [
     {
      'task': 'Write the access pattern list for a small product, then design one table and at most two indexes that serve all of them.',
      'good': 'Every pattern maps to a GetItem or a Query on a named key, and you can say which ones would need a new index if they changed.',
     },
     {
      'task': 'Build a seat booking flow with a conditional write and prove it with twenty concurrent attempts for one seat.',
      'good': 'Exactly one reservation succeeds, the rest get a handled failure, and the test runs in CI rather than in your head.',
     },
     {
      'task': 'Key an events table badly, generate load at midnight, watch the throttle, then fix it with buckets and compare the graphs.',
      'good': 'The throttling disappears while provisioned capacity stays the same, and you can explain the fix in terms of partitions rather than capacity.',
     },
    ],
    'next': [
     [
      'Cassandra',
      'cassandra',
     ],
     [
      'Amazon RDS',
      'amazon-rds',
     ],
     [
      'EC2',
      'ec2',
     ],
    ],
}
