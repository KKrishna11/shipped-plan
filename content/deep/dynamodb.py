# -*- coding: utf-8 -*-
"""Deep page: DynamoDB."""

from diagrams import chain, steps

PAGE = {
 "title": "DynamoDB",
 "standfirst": "DynamoDB is a key value store that promises single digit millisecond reads and writes at any size, and charges you for the promise in capacity units and in design constraints. You cannot ask it a question it was not designed to answer, so the access patterns come first and the table comes after. The table is the design, and the key is the design document.",
 "what": {
  "plain": "DynamoDB is a managed NoSQL database where every item lives in a table and is addressed by its primary key: a partition key on its own, or a partition key plus a sort key. There are no joins, no server to size and no schema beyond the key. You read with GetItem by key, or Query within one partition key and a range of sort keys; everything else is a Scan, which reads the table and pays for it. Capacity is bought as read and write units, either provisioned or on demand, and the design work is choosing keys that make your real queries cheap. Everything else is arithmetic and key design.",
  "picture": "Think of a wall of pigeonholes with a label on each. Finding a letter by its label is instant; finding every letter that mentions a word means opening all of them. DynamoDB is that wall, and the design decision is what you write on the labels, because a query can only start from a label and move along the shelf behind it.",
  "aside": "The sentence that saves the most time: in DynamoDB you design for access patterns, not for entities. If you start from a normalised model and then look for a way to query it, you will end up scanning.",
 },
 "why": {
  "problem": "A relational database gives you a flexible query language and a server that gets slower and more expensive as the data grows, with a ceiling you eventually hit. DynamoDB removes the server and the ceiling, and in exchange removes the flexibility: the queries are fixed by the keys at design time, and a new question can mean a new index or a redesign. The cost of that trade is paid in design time, up front, by someone who understands the queries.",
  "before": "Before DynamoDB, the usual answer to a growing write heavy workload was a bigger instance, then read replicas, then a sharding layer written by hand, with a rebalancing plan nobody had tested. The managed alternative trades the operational work for a design constraint that is easier to live with when the workload is known and hard to live with when it is not.",
  "aside": "The failure mode to name: modelling like a relational database and then scanning. It works in development with a thousand items and becomes a capacity bill and a timeout in production.",
 },
 "concepts": [
  {"name": "Tables, items and the access pattern first rule",
   "body": "An item is a bag of attributes with one primary key and a maximum size of 400 KB, and attributes can be added per item without a migration, which is the freedom that makes DynamoDB feel easy at the start. The rule that governs the whole design is that you list the access patterns before the table: what each screen and each job needs to read, which of those reads are by a known key, which need a range, and which need a filter. Each pattern becomes a Query with a key that serves it, and the patterns you cannot serve with a key become either a second index or a design change. Writing that list is the actual work, and it is the step that gets skipped by teams who then discover their reporting query is a Scan over everything. Writing that list takes an hour and saves a quarter, and it is the only artifact from the design that a reviewer can actually check.",
   "code": r"""# access patterns, written before the table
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
}""",
   "lang": "json"},
  {"name": "Partition keys, sort keys and item collections",
   "body": "The partition key is hashed to choose a physical partition, and that decision is permanent: an item cannot change its partition key without being written again and deleted. The sort key orders items inside the partition, which is what makes a range query cheap, and it is also what creates an item collection, the set of items sharing a partition key, which is the closest thing DynamoDB has to a join. That is why the key is usually overloaded: a prefix says what kind of thing it is, so ORDER#ord_7f3a and CUST#cus_9f2a can sit in the same table with different meanings, and a single Query can return an order and its lines because they share the order prefix. The constraint to remember is that a partition is a unit of both storage and throughput, and a partition key with few distinct values puts everything on one partition no matter how much capacity the table has. A sort key that starts with a timestamp is the cheapest way to get newest first, and it is also how you make a range query the only query a screen needs.",
   "code": r"""# composite key, overloaded with prefixes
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
# a Query on pk returns the order and its lines together""",
   "lang": "python"},
  {"name": "Indexes: GSI, LSI and what they cost",
   "body": "A secondary index is a second set of keys over the same items, and the two kinds differ in ways that matter. A global secondary index has its own partition and sort key, can be created after the table exists, and is always eventually consistent, so a read straight after a write can miss the change. A local secondary index keeps the table's partition key and uses a different sort key, can only be created with the table, and allows strongly consistent reads, at the cost of a 10 GB ceiling per partition key value. Both are paid for: a GSI has its own capacity, either provisioned separately or drawn from the table in on demand mode, and every write to the base table that touches indexed attributes is a write to the index too. That is why indexes are designed against the access pattern list rather than added on request, and why a projection of ALL on a large table doubles the storage. Treat each index as a product decision with a monthly cost attached, because that is what it is.",
   "code": r"""# GSI: its own keys, eventually consistent, created any time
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
GetItem(TableName="orders", Key={"pk": "ORDER#ord_7f3a", "sk": "META"})""",
   "lang": "yaml"},
  {"name": "Capacity: on-demand, provisioned and throttling",
   "body": "Capacity is measured in units, and the arithmetic is worth knowing because it explains the bill and the throttles. One read capacity unit is one strongly consistent read per second of an item up to 4 KB, so a 12 KB item costs three; one write capacity unit is one write per second of an item up to 1 KB, so a 3 KB item costs three. Provisioned mode buys a number of units and autoscaling adjusts them slowly, which is cheap and predictable for steady traffic. On demand mode charges per request and scales automatically, but a table new to a spike can still throttle: it adapts to roughly double its previous peak, so a launch that goes from zero to a thousand requests a second hits ProvisionedThroughputExceededException anyway. The response is a retry with exponential backoff and jitter, and a design that spreads the load rather than concentrating it. Buy capacity from the arithmetic and from the metrics, and let the client retry with backoff rather than the table absorb the peak.",
   "code": r"""# the arithmetic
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
    retries={"max_attempts": 10, "mode": "adaptive"}))""",
   "lang": "python"},
 ],
}

MORE = [
  {"name": "Single table design",
   "body": "Single table design is the technique of putting several entity types in one table so that the items a screen needs come back in one Query instead of several round trips. It works because the key is overloaded: an order, its lines and the customer's index entry can all live under keys that sort together, so a page that used to need four calls needs one. The cost is that the table becomes an application specific artifact: the keys encode the queries, so a new screen can require a new item type or a new index, and the schema lives in the code rather than in a data dictionary. It is the right answer for a workload with known access patterns and high request volume, and the wrong answer for a small application with ad hoc queries, where separate tables and a GSI or two are easier to reason about and cost less to change. The technique is not about one table for its own sake; it is about one round trip per screen, which is what latency and cost both reward.",
   "code": r"""# one table, four item types, two access patterns served by one Query
pk                  sk                        type
CUST#cus_9f2a       PROFILE                   customer
CUST#cus_9f2a       ORDER#2026-12-28#ord_7f3a  order summary
ORDER#ord_7f3a      META                      order
ORDER#ord_7f3a      LINE#1                    order line
ORDER#ord_7f3a      LINE#2                    order line

# the order page: one Query on pk=ORDER#ord_7f3a returns META and both lines
# the customer page: one Query on pk=CUST#cus_9f2a returns the profile and summaries

# the trade: this table knows the screens. A new screen may mean a new index.""",
   "lang": "text"},
  {"name": "Transactions, conditional writes and consistency",
   "body": "A conditional write is the primitive everything else is built from: put or update an item only if a condition holds, and the call fails with ConditionalCheckFailedException when it does not. That is how a double booking is prevented without a lock, and how optimistic concurrency works, by carrying a version attribute and asserting the version you read. Transactions extend it to up to a hundred items across tables with all or nothing semantics, at twice the write cost, and they are for the small set of invariants that cannot be eventual: a balance and its ledger entry, an inventory decrement and an order line. What they are not is a substitute for a good key design, because a transaction that touches one hot item still contends on that item. On the read side the default is eventually consistent, and ConsistentRead=True doubles the read cost to give you the latest committed value from the leader partition. Conditional writes and transactions solve different problems, and reaching for the heavier one first is how a cheap design becomes an expensive one.",
   "code": r"""# conditional write: one seat, one buyer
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
])""",
   "lang": "python"},
  {"name": "Streams, TTL and event driven tables",
   "body": "A stream is an ordered log of item level changes with a twenty four hour retention, and it is the mechanism that lets other systems react without polling the table. Each record carries the keys and, depending on the view type, the old and new image, so a consumer can publish an event, update a search index or invalidate a cache; a Lambda trigger with an iterator is the common shape, and the ordering guarantee is per item, not across the table. TTL is a timestamp attribute that DynamoDB uses to delete expired items in the background, typically within a couple of days rather than at the exact second, and those deletions also appear in the stream, which is how you turn expiry into an event. The pair is what makes a DynamoDB table a source of truth for a wider system, and the discipline it needs is the same as any event feed: consumers must be idempotent, because a record can be delivered more than once. A stream plus a TTL turns a table into a component of a larger system, and the discipline it needs is the same as any event feed.",
   "code": r"""# TTL: epoch seconds in a number attribute, deletion is background and not exact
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
            publish(record["dynamodb"]["NewImage"])""",
   "lang": "python"},
  {"name": "Hot partitions and how to spot them",
   "body": "Throughput is shared per partition, so a table can have plenty of capacity and still throttle because every request lands on one partition. The usual causes are a low cardinality key, a key built from a date or a status so that today's data all lands together, a single item that everybody reads, and a write pattern that concentrates on one customer during a burst. Adaptive capacity moves some of that traffic, but it is mitigation rather than a fix. The signs are visible in CloudWatch: throttled requests with high consumed capacity, a partition level hot spot in the contributor insights view, and latency that rises while overall capacity looks fine. The fixes are design fixes: add a random suffix to spread a hot key, use a composite key that includes a high cardinality attribute, cache the celebrity item, or move the counter to a sharded counter with an aggregation on read. Hot partitions are a design bug that presents as a capacity bug, which is why the key deserves more review than the code around it.",
   "code": r"""# the bad key: every write for today lands on one partition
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
# Contributor Insights: top partition keys by consumed capacity""",
   "lang": "python"},
]

PAGE["concepts"].extend(MORE)

PAGE["worked"] = [
 {"title": "The reporting screen that scanned the table every minute",
  "problem": "An operations dashboard refreshed every minute and took nine seconds. It needed the count of unpaid orders, and the code did a Scan with a filter on status. The table had forty million items, so each refresh read all of them and the capacity bill arrived before the complaint did.",
  "steps": [
   {"text": "Confirm it is a Scan rather than a Query, because the fix depends on which one it is.",
    "code": r"""resp = client.scan(TableName="orders",
    FilterExpression="#s = :unpaid",
    ExpressionAttributeNames={"#s": "status"},
    ExpressionAttributeValues={":unpaid": "unpaid"})
# ScannedCount 40000000, Count 1200
# a filter runs after the read, so you pay for everything it discards"""},
   {"text": "Add a sparse GSI keyed on status, so only the items you care about are in the index at all.",
    "code": r"""# item gets gsi1pk only while it is unpaid
{"pk": "ORDER#ord_7f3a", "sk": "META", "status": "unpaid",
 "gsi1pk": "STATUS#unpaid", "gsi1sk": "2026-12-28T10:41:00Z"}

# the write that changes status removes gsi1pk, so the index stays small
UpdateExpression="SET #s = :paid REMOVE gsi1pk, gsi1sk\""""},
   {"text": "Replace the Scan with a Query on the index, paginated, and cache the count for the refresh interval.",
    "code": r"""def unpaid_count():
    total, kwargs = 0, {"TableName": "orders", "IndexName": "gsi1",
        "KeyConditionExpression": "gsi1pk = :s",
        "Select": "COUNT",
        "ExpressionAttributeValues": {":s": "STATUS#unpaid"}}
    while True:
        r = client.query(**kwargs)
        total += r["Count"]
        if "LastEvaluatedKey" not in r:
            return total
        kwargs["ExclusiveStartKey"] = r["LastEvaluatedKey"]"""},
   {"text": "Move the number that has to be exact and instant to an aggregate written on the transition, so the dashboard reads one item.",
    "code": r"""# on status change: ADD to a counter item
UpdateExpression="ADD unpaid_count :one"   # and :minus_one on the other side
# dashboard: GetItem(pk=METRIC#unpaid) -> one read, single digit ms"""},
  ],
  "final": "The filter did not make the read cheaper, it only made the result smaller. A sparse index turns a full scan into a key lookup, and an aggregate on write turns a count into a single GetItem. The lesson is that in DynamoDB the cost of a query is decided by the key, not by the filter. Cost follows the key, and the key is a design decision you can still change in a review."},
 {"title": "The seat that sold twice",
  "problem": "A ticketing flow read a seat, checked that it was free, and wrote the buyer. Under a queue of waiting buyers two requests read the same free seat and both wrote, so the seat sold twice. Nothing in the code was wrong in a single user test.",
  "steps": [
   {"text": "Reproduce it with concurrency, because a read then write is only wrong when two of them overlap.",
    "code": r"""# two threads, same seat, no condition
get_item(pk="SHOW#s1", sk="SEAT#A12")   # both see holder absent
put_item(holder=user_a)                 # both succeed
put_item(holder=user_b)                 # last write wins"""},
   {"text": "Make the write conditional on the state you read, so the second one fails instead of overwriting.",
    "code": r"""client.put_item(TableName="seats",
    Item={"pk": "SHOW#s1", "sk": "SEAT#A12", "holder": user_a},
    ConditionExpression="attribute_not_exists(holder)")"""},
   {"text": "Handle the failure as a normal outcome, not an exception to log: the buyer gets a different seat or a clear message.",
    "code": r"""try:
    reserve(seat, user_a)
except client.exceptions.ConditionalCheckFailedException:
    return offer_alternative(seat)"""},
   {"text": "Add the invariant test that would have caught it: N concurrent reservations for one seat, exactly one success.",
    "code": r"""with ThreadPoolExecutor(max_workers=20) as pool:
    results = list(pool.map(lambda u: reserve("SEAT#A12", u), users))
assert sum(r == "reserved" for r in results) == 1"""},
  ],
  "final": "A read followed by a write is a race with a window as wide as the network. The conditional write closes the window on the server, and the test with twenty concurrent buyers is what proves it stays closed. Optimistic locking is the same idea with a version number when the condition is the whole item. The test with concurrency is the artifact that keeps the invariant true after the next refactor."},
 {"title": "Midnight, and every write went to one partition",
  "problem": "An events table keyed by date started throttling every night at midnight. Provisioned capacity was at twenty percent. The key was the date, so the first minutes of each day put every write on one partition while the rest of the table sat idle.",
  "steps": [
   {"text": "Read the throttles against consumed capacity, which is the signature of a hot partition rather than a capacity shortfall.",
    "code": r"""# CloudWatch, 23:58 to 00:10
# ThrottledRequests: spiking
# ConsumedWriteCapacityUnits: about 20% of provisioned
# -> the table has capacity, one partition does not"""},
   {"text": "Look at the key. Every item for a day shares one hash, so the partition is the day.",
    "code": r"""pk = "DATE#2026-12-29"   # one value for the whole day"""},
   {"text": "Add a bucket to the key so writes spread, and accept that reads now fan out and merge.",
    "code": r"""pk = f"DATE#2026-12-29#{random.randrange(0, 20)}"

def count_for_day(day):
    total = 0
    for b in range(20):
        r = client.query(TableName="events",
            KeyConditionExpression="pk = :pk",
            Select="COUNT",
            ExpressionAttributeValues={":pk": f"DATE#{day}#{b}"})
        total += r["Count"]
    return total"""},
   {"text": "Keep the aggregation cheap by writing the day total to a separate counter item, so dashboards read one key instead of twenty.",
    "code": r"""client.update_item(TableName="events",
    Key={"pk": f"DAYTOTAL#{day}", "sk": "COUNT"},
    UpdateExpression="ADD #c :one",
    ExpressionAttributeValues={":one": 1})
# one hot item is fine at low write rates; shard it too if it becomes the hot spot"""},
  ],
  "final": "Provisioned capacity is a table level number and throttling is decided per partition, so a table can be throttled and underused at the same time. The fix is in the key: spread the writes with a bucket, and pay for it with a fan out on the read that you make cheap with an aggregate. A capacity graph that does not match the throttles is telling you about partitions, not about capacity."},
 {"title": "The read after the write that came back empty",
  "problem": "A profile update wrote to the table and immediately read it back through a global secondary index. The page showed the old value for about a second. The GSI was eventually consistent, and the test that caught it was a user noticing, not a suite.",
  "steps": [
   {"text": "Identify which read went to the index, because a GSI can never be read strongly consistently.",
    "code": r"""# write
put_item(pk="USER#u1", sk="PROFILE", name="new name", gsi1pk="EMAIL#a@b.c")
# read straight after, through the index
query(IndexName="gsi1", KeyConditionExpression="gsi1pk = :e", ...)"""},
   {"text": "Send the read that must be fresh to the base table by key, where it is strongly consistent if you ask.",
    "code": r"""get_item(TableName="users", Key={"pk": "USER#u1", "sk": "PROFILE"},
         ConsistentRead=True)"""},
   {"text": "If the read genuinely needs the index, make the write return what the client needs, so the immediate read is not necessary.",
    "code": r"""client.update_item(..., ReturnValues="ALL_NEW")
# the response carries the new item; the page renders from it"""},
   {"text": "Document the consistency of every index next to the access pattern, so the next person does not learn it from a bug report.",
    "code": r"""# access patterns
# 2. profile by user id     -> GetItem, base table, ConsistentRead=True
# 3. profile by email       -> GSI1, EVENTUALLY CONSISTENT (no read after write)"""},
  ],
  "final": "A GSI is a copy that catches up, and asking it for a read after a write is asking a copy to be the original. Reads that follow a write go to the base table by key, or the write returns the new state so no read is needed. The cheapest consistency fix is to need one fewer read."},
]

PAGE["mistakes"] = [
 {"title": "Scanning because the query language is missing",
  "wrong": r"""resp = client.scan(TableName="orders", FilterExpression="#s = :unpaid", ...)""",
  "right": r"""# a sparse index on exactly the items the screen needs
resp = client.query(TableName="orders", IndexName="gsi1",
    KeyConditionExpression="gsi1pk = :s", ...)""",
  "why": "A filter is applied after the read, so a Scan with a filter costs the same as a Scan and returns less. In development the table is small and the difference is invisible; in production it is the whole bill. If a screen needs a question answered by a filter, the answer is an index whose key is that filter."},
 {"title": "Choosing a key with too few distinct values",
  "wrong": r"""pk = "DATE#2026-12-28"      # one partition per day
pk = "STATUS#unpaid"        # a handful of partitions for the whole table""",
  "right": r"""pk = f"DATE#2026-12-28#{bucket}"   # spread, then fan out on read
pk = f"STATUS#unpaid#{customer_id}"  # high cardinality inside the partition""",
  "why": "Throughput is shared per partition, so a low cardinality key concentrates every request on one of them while the rest of the table idles. Provisioned capacity is a table level number, which is why the throttling looks inexplicable until you look at the key."},
 {"title": "Reading a GSI immediately after a write",
  "wrong": r"""put_item(...); query(IndexName="gsi1", ...)   # stale, sometimes""",
  "right": r"""put_item(..., ReturnValues="ALL_NEW")          # render from the response
# or get_item(..., ConsistentRead=True) on the base table""",
  "why": "A global secondary index is eventually consistent by design, and there is no strongly consistent read for it. The bug is intermittent, which makes it expensive: it appears under load, disappears in a test, and gets blamed on caching."},
 {"title": "Treating a transaction as a lock",
  "wrong": r"""transact_write_items([...])   # on one hot item, at peak, expecting it to serialise""",
  "right": r"""# conditional write on the item, plus a retry with backoff and a queue""",
  "why": "A transaction gives all or nothing across items, at twice the write cost, and it still contends on the items it touches. Using it to serialise access to one popular item turns a throughput problem into a latency and cost problem. Conditional writes plus retries are the cheaper primitive."},
 {"title": "Forgetting that item size is charged in blocks",
  "wrong": r"""# 3 KB item, 100 writes a second, provisioned 100 WCU""",
  "right": r"""# 3 KB item = 3 WCU per write, so 300 WCU for 100 writes a second""",
  "why": "Capacity is bought in 1 KB write blocks and 4 KB read blocks, rounded up, so a large item costs several units and a large item read strongly costs double. The arithmetic is simple and it is the difference between a table that throttles at a third of the expected traffic and one that does not."},
]

PAGE["interview"] = [
 {"q": "What is the primary key and why does it matter so much?",
  "a": "It is a partition key alone, or a partition key plus a sort key. The partition key is hashed to pick a partition, which fixes where the item lives and how throughput is spread, and the sort key orders items inside it. Every cheap read starts from that key, so the key decides which questions the table can answer."},
 {"q": "Query versus Scan?",
  "a": "A Query starts from one partition key and optionally a range of sort keys, so it reads only what it needs. A Scan reads the table, page by page, and a filter is applied after the read, so you pay for everything it discards. A Scan belongs in a batch job or a migration, never in a request path."},
 {"q": "GSI or LSI?",
  "a": "A GSI has its own partition and sort key, can be added later, and is eventually consistent only. An LSI keeps the table's partition key with a different sort key, allows strongly consistent reads, and must be created with the table, with a 10 GB limit per partition key value. Most designs use GSIs, because the ability to add one later matters more than consistency."},
 {"q": "How do you calculate read and write capacity?",
  "a": "One write unit is one write per second of an item up to 1 KB, so a 3 KB item costs three. One read unit is one strongly consistent read per second of an item up to 4 KB, doubled for eventually consistent reads. Multiply by the request rate, round item sizes up to the block, and remember that indexes consume capacity too."},
 {"q": "Why is my table throttling when capacity looks fine?",
  "a": "Because capacity is shared per partition, and a low cardinality or badly shaped key concentrates traffic on one of them. Check throttled requests against consumed capacity: if consumed is well below provisioned and throttling is high, it is a hot partition, and the fix is the key, not more capacity."},
 {"q": "How do you prevent a double write in DynamoDB?",
  "a": "A conditional write: put or update with a ConditionExpression such as attribute_not_exists on the key or version = the version you read. It fails atomically on the server, and the failure is a normal outcome your code handles. Transactions extend the same idea across up to a hundred items at twice the write cost."},
 {"q": "What is single table design and when is it wrong?",
  "a": "Putting several entity types in one table with overloaded keys so one Query returns everything a screen needs. It is right for known access patterns and high volume. It is wrong when the patterns are still changing or the queries are ad hoc, because the keys encode the screens and a new question can force a new index or a redesign."},
 {"q": "How do you react to a change in the table?",
  "a": "A stream: an ordered log of item changes with twenty four hour retention, consumed by a Lambda or a Kinesis style reader, with at least once delivery and ordering per item. It is how you publish events, update a search index or invalidate a cache without polling the table."},
 {"q": "What does TTL actually guarantee?",
  "a": "That the item will be deleted some time after the timestamp, typically within a couple of days, and that the deletion appears in the stream. It does not guarantee deletion at the second, so a read can still return an expired item and any logic that must not see it has to check the attribute itself."},
 {"q": "When would you not use DynamoDB?",
  "a": "When the queries are unknown or ad hoc, when you need joins and ad hoc aggregation, when the data fits comfortably in a relational database that the team already runs, or when you need multi item transactions at high volume. A relational database with indexes is cheaper to change, and DynamoDB's advantage only pays off when the access patterns are known and the scale is real."},
]

PAGE["practice"] = [
 {"task": "Write the access pattern list for a small product, then design one table and at most two indexes that serve all of them.",
  "good": "Every pattern maps to a GetItem or a Query on a named key, and you can say which ones would need a new index if they changed."},
 {"task": "Build a seat booking flow with a conditional write and prove it with twenty concurrent attempts for one seat.",
  "good": "Exactly one reservation succeeds, the rest get a handled failure, and the test runs in CI rather than in your head."},
 {"task": "Key an events table badly, generate load at midnight, watch the throttle, then fix it with buckets and compare the graphs.",
  "good": "The throttling disappears while provisioned capacity stays the same, and you can explain the fix in terms of partitions rather than capacity."},
]

PAGE["next"] = [
 ["Cassandra", "cassandra"],
 ["Amazon RDS", "amazon-rds"],
 ["EC2", "ec2"],
]

COMPANY = [
 {"title": "A marketplace's order and inventory tables",
  "context": "A marketplace moves its order writes from a relational database to DynamoDB because the write volume during flash sales exceeds what a single primary can take, and keeps the relational database for reporting.",
  "flow": [
   "The access pattern list is written from the four screens that read orders",
   "One table holds orders, order lines and the customer index entries under overloaded keys",
   "A sparse index serves the operations queue for unpaid orders",
   "Inventory decrements move to a conditional write, and reporting reads a stream into the warehouse"],
  "failures": [
   {"what": "The first table throttled during a flash sale with capacity at twenty percent.",
    "why": "Every write for the sale carried the same partition key, so one partition absorbed the whole spike.",
    "fix": "The key gained a bucket suffix and the read fans out over the buckets and merges."},
   {"what": "An operations screen showed an order as unpaid minutes after it was paid.",
    "why": "The screen read through a global secondary index immediately after the update, and the index is eventually consistent.",
    "fix": "The status read goes to the base table by key, and the index serves only the list views where a second of lag does not matter."},
   {"what": "The reporting job became the largest line on the bill.",
    "why": "It scanned the table every fifteen minutes because the report needed a count by status.",
    "fix": "A stream feeds the warehouse, and the dashboard reads the aggregate from there instead of scanning the table."},
  ],
  "question": "Which of these screens would a customer notice being a second stale, and which would only an operator notice?"},
 {"title": "A logistics platform's tracking table",
  "context": "A logistics company stores shipment events for millions of parcels in DynamoDB, with an API that returns the last twenty events for a tracking number and a fleet of consumers that react to status changes.",
  "flow": [
   "Each parcel is a partition, keyed by tracking number, with events as sort keyed items",
   "The tracking page is one Query for the last twenty events in reverse order",
   "A stream publishes status changes to a queue for the notification service",
   "A TTL removes events older than ninety days, and its deletions appear in the stream too"],
  "failures": [
   {"what": "A single viral parcel produced a hot partition and throttled its own reads.",
    "why": "Every user tracking the same parcel read the same partition, and it became the busiest key in the table.",
    "fix": "The tracking response is cached for thirty seconds in front of the table, which turned a fan out into one read."},
   {"what": "The notification service sent duplicate messages for one status change.",
    "why": "The stream delivers at least once, and the consumer treated every record as new.",
    "fix": "The consumer deduplicates on the event id and the notification carries an idempotency key."},
   {"what": "A consumer fell hours behind and the stream expired its records.",
    "why": "The stream retains twenty four hours, and the consumer was down over a weekend.",
    "fix": "A reconciliation job compares the table against the consumer's state and repairs the gap, and the consumer now alerts on iterator age."},
  ],
  "question": "What happens to a consumer that is down for longer than the stream retains?"},
]

PROJECTS = [
 {"title": "An access pattern first table",
  "brief": "Design one table and at most two indexes from a written list of access patterns, with the key schema justified line by line.",
  "time": "",
  "stack": "DynamoDB, key design, sparse indexes",
  "steps": ["List every read and write the screens and jobs need",
            "Choose an overloaded partition key and sort key per pattern",
            "Add a sparse index only where a key cannot serve the pattern",
            "Test each pattern with a Query and prove no Scan is needed"],
  "done": ["Every screen is one Query or one GetItem",
           "No request path contains a Scan",
           "The index count and its cost are explained"],
  "learn": ""},
 {"title": "A booking flow with no double write",
  "brief": "Build a reservation path with a conditional write, a handled failure and a concurrency test that proves only one buyer wins.",
  "time": "",
  "stack": "conditional writes, retries, concurrency tests",
  "steps": ["Write with attribute_not_exists on the held key",
            "Handle ConditionalCheckFailedException as a normal outcome",
            "Add a version attribute for updates that must not clobber",
            "Run twenty concurrent attempts for one seat in CI"],
  "done": ["Exactly one reservation succeeds per item",
           "The failure path is tested, not just the happy path",
           "Retries do not create duplicates"],
  "learn": ""},
 {"title": "A hot partition you can see",
  "brief": "Load test a badly keyed table, watch the throttle at low capacity utilisation, then fix the key and compare.",
  "time": "",
  "stack": "CloudWatch, contributor insights, bucket keys",
  "steps": ["Key the table by date and drive writes through one day",
            "Watch throttled requests against consumed capacity",
            "Add a bucket suffix and fan out the read",
            "Add an aggregate item so the dashboard reads one key"],
  "done": ["Throttling stops without adding capacity",
           "The read path is a fixed number of key lookups",
           "You can explain the graph in terms of partitions"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "fundamentals", "practical", "debugging",
 "debugging", "system design", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "Partition keys, sort keys and item collections": {
   "svg": chain([
    {"t": "Partition key", "s": "hashed to a partition", "f": "low cardinality key"},
    {"t": "Sort key", "s": "orders inside it", "f": "no timestamp in the key"},
    {"t": "Query", "s": "one key, a range", "f": "a filter used as a key"},
    {"t": "Item collection", "s": "shared partition key", "f": "collection too large for an LSI"},
   ]),
   "caption": "The key decides where the item lives and which questions the table can answer cheaply.",
   "steps": steps(
    ("Hash", "the partition key", "one partition", "every write on one partition"),
    ("Order", "the sort key", "a range query", "a scan disguised as a query"),
    ("Read", "by key", "items in order", "a filter over a scan"),
    ("Group", "the collection", "parent and children together", "a collection that outgrows the index limit"),
   ),
  },
  "Capacity: on-demand, provisioned and throttling": {
   "svg": chain([
    {"t": "Request", "s": "costs units", "f": "size rounded down"},
    {"t": "Table capacity", "s": "provisioned or on demand", "f": "bought from a guess"},
    {"t": "Partition", "s": "a share of it", "f": "one key takes it all"},
    {"t": "Client", "s": "backoff and retry", "f": "retries without jitter"},
   ]),
   "caption": "Capacity is bought per table and spent per partition, which is why a table can throttle while it looks half empty.",
   "steps": steps(
    ("Measure", "the item", "units per request", "a size assumed to be 1 KB"),
    ("Buy", "the table", "provisioned or on demand", "capacity from a guess"),
    ("Spread", "the partitions", "load across keys", "one hot key"),
    ("Absorb", "the client", "bounded retries with jitter", "a retry storm"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "Tables, items and the access pattern first rule": {
  "id": "Mw8wCj0gkRc",
  "title": "Tables, Items, and Attributes - Amazon DynamoDB Core Concepts",
  "channel": "Amazon Web Services",
  "length": "6:27",
  "views": "58,885",
  "why": "The official explanation of the data model in six minutes, which is the right length for it. Watch it before the key design videos, because the vocabulary it fixes is used everywhere else.",
 },
 "Partition keys, sort keys and item collections": {
  "id": "XvD2FrS5yYM",
  "title": "AWS DynamoDB Schema Design | How to choose the right key",
  "channel": "Be A Better Dev",
  "length": "12:14",
  "views": "249,559",
  "why": "The best explanation in the pool of how a key choice decides which queries are possible, with the failure cases shown as bad keys rather than described. Dated in the console, unchanged in substance.",
 },
 "Indexes: GSI, LSI and what they cost": {
  "id": "ihMOlb8EZKE",
  "title": "What is a DynamoDB GSI (Global Secondary Index) ?",
  "channel": "Be A Better Dev",
  "length": "10:18",
  "views": "145,569",
  "why": "A clear walk through what a GSI is, how it is populated and what it costs, which is the part most tutorials skip. Pair it with the LSI difference, which this page covers rather than the video.",
 },
 "Capacity: on-demand, provisioned and throttling": {
  "id": "NU74jNiMPsE",
  "title": "DynamoDB Provisioned vs OnDemand Capacity?",
  "channel": "Be A Better Dev",
  "length": "5:51",
  "views": "18,955",
  "why": "Five minutes that make the two billing modes concrete, including the cost shape of each. Short enough to watch twice, which is worth doing before you pick a mode for a production table.",
 },
 "Single table design": {
  "id": "BnDKD_Zv0og",
  "title": "Single-Table Design with DynamoDB - Alex DeBrie, AWS Data Hero",
  "channel": "AWS Portsmouth User Group",
  "length": "69:31",
  "views": "77,162",
  "why": "The talk that made the technique mainstream, with the reasoning and the trade offs rather than only the pattern. Long, and the first thirty minutes carry most of the value for a design decision.",
 },
 "Transactions, conditional writes and consistency": {
  "id": "Mm1XmTc63hg",
  "title": "What is a DynamoDB Transaction?",
  "channel": "Be A Better Dev",
  "length": "9:55",
  "views": "14,674",
  "why": "Explains what a transaction guarantees, what it costs and where it stops, which is exactly the boundary that gets missed. It does not cover conditional writes in depth, so read the code on this page alongside it.",
 },
 "Streams, TTL and event driven tables": {
  "id": "Yqnci1XEKkM",
  "title": "Use DynamoDB Streams To Publish Events When Data Changes",
  "channel": "James Eastham",
  "length": "9:46",
  "views": "1,441",
  "why": "A working example of a stream driving an event, including the consumer side that most explanations leave out. Small channel, and the clearest ten minutes in the pool on this topic.",
 },
 "Hot partitions and how to spot them": {
  "id": "XMEkNZby95M",
  "title": "Common Single-Table design modeling mistakes with DynamoDB",
  "channel": "Tyler Walch",
  "length": "65:29",
  "views": "15,926",
  "why": "An hour of modelling mistakes from someone who has reviewed a lot of tables, with hot keys and oversized collections among them. Honest gap: it is a mistakes talk rather than a diagnostic tutorial, so the CloudWatch signals here come from practice.",
 },
}
