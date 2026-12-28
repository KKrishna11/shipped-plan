# -*- coding: utf-8 -*-
"""Deep page: Apache Cassandra."""
from diagrams import chain, steps

PAGE = {
 'title': 'Apache Cassandra',
 'standfirst': 'A database you write to at any scale, and read from only if you asked the right question in advance.',
 'what': {
  'plain': 'Cassandra is a distributed wide-column store: rows spread across many machines by a partition key, replicated three times by default, with no primary server to fail. You write CQL, which looks like SQL but forbids joins and ad hoc queries. The table is designed around the query you need, not around the entities you have. Writes are cheap and always accepted by whichever node you talk to; reads are cheap only when they name a partition.',
  'picture': 'A team moves a sessions table from Postgres to Cassandra for scale. They keep the same schema, add an index on user_id so they can look sessions up that way, and launch. Writes get fast. Then the index makes every write touch every node, a single hot user takes one node to 100 percent CPU, and a delete leaves tombstones that make the read latency climb for weeks until a compaction finishes.',
  'aside': 'The mental shift is that Cassandra rewards knowing your queries up front. If you cannot name the exact WHERE clause before you design the table, you are not ready to model it.',
 },
 'why': {
  'problem': 'At some point a relational database on one machine stops keeping up with writes, and adding a bigger machine stops helping. You need writes to keep landing when a node dies, in a data centre, at 3am, without a failover step that takes a minute. That is the problem Cassandra was built for: no primary, no promotion, no downtime, linear write scaling as you add nodes.',
  'before': 'Before Cassandra, the usual answer was a primary with replicas and a failover mechanism, or sharding in the application. Both work until the shard map and the failover logic become the thing that breaks. Cassandra puts the sharding in the database as a consistent hash ring, so every node knows where a row belongs and any node can serve a request for it.',
  'aside': 'The price is real: no joins, no transactions across partitions, and a query planner that will refuse a query rather than scan. You trade flexibility at query time for predictability at write time.',
 },
 'concepts': [
  {'name': 'The data model: tables are queries',
   'body': "In Cassandra you design one table per query, and the table is the query written down: the partition key says how the rows are distributed, the clustering columns say how they are sorted inside a partition, and the primary key is both. That is the opposite of a relational model, where a table is a fact and the queries come later. It means the same fact is stored several times, once per way it is read, and the write path updates every copy. It also means a new query is a new table and often a backfill, which is why the questions worth asking before the first table are the ones you expect to answer in a year. The unit that matters for performance is the partition, not the row: a query reads a whole partition efficiently, a query that scans a table does not exist in the API for a reason. Design from the access patterns, name the table after the query, and accept that the schema will change when the product does.",
   'code': r'''-- three queries, three tables. The same fact, stored three ways.
CREATE TABLE orders_by_customer (
  customer_id  uuid,
  placed_at    timestamp,
  order_id     uuid,
  total_minor  bigint,
  PRIMARY KEY ((customer_id), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC);

CREATE TABLE orders_by_day (
  day         date,
  placed_at   timestamp,
  order_id    uuid,
  customer_id uuid,
  PRIMARY KEY ((day), placed_at, order_id)
) WITH CLUSTERING ORDER BY (placed_at DESC);

CREATE TABLE order_by_id (
  order_id     uuid PRIMARY KEY,
  customer_id  uuid,
  placed_at    timestamp,
  total_minor  bigint
);

-- each query is one partition: no scan, no filter, no ALLOW FILTERING
SELECT order_id, total_minor FROM orders_by_customer
WHERE customer_id = 5f1c2a44-0f0b-4a3a-9d3e-1b2c3d4e5f60
LIMIT 20;''',
   'lang': 'sql'},
  {'name': 'Partition keys: placement, and the hot key that hurts',
   'body': "The partition key is hashed to a token, and the token decides which nodes hold the row, which is why the key is a placement decision rather than a naming one. Every row in a partition lives on the same replicas, so the partition is the unit of distribution and the unit of a single read, which gives two limits: a partition should stay under a hundred megabytes and under a hundred thousand rows, and the keys should be numerous enough that the data spreads. A key with low cardinality concentrates everything on a few nodes, so a single node does the work of ten and the cluster looks idle while requests time out. Time is the usual culprit: a partition key of the day is fine at a thousand writes a day and a disaster at a million. The fix is a bucketed key, a synthetic column that combines the entity with a number, and a read that fans out over the buckets and merges.",
   'code': r'''-- a key with a bucket: writes spread over 16 partitions, reads merge them
CREATE TABLE events_by_user (
  user_id  uuid,
  bucket   tinyint,
  ts       timestamp,
  event_id uuid,
  payload  text,
  PRIMARY KEY ((user_id, bucket), ts, event_id)
);

-- writes choose a bucket, which spreads the load across the cluster
INSERT INTO events_by_user (user_id, bucket, ts, event_id, payload)
VALUES (5f1c2a44-0f0b-4a3a-9d3e-1b2c3d4e5f60, 7, toTimestamp(now()), uuid(), 'view');

-- and the reader fans out over the buckets and merges in the client
import uuid
from cassandra.cluster import Cluster

session = Cluster(["10.0.1.11"]).connect("analytics")
user = uuid.UUID("5f1c2a44-0f0b-4a3a-9d3e-1b2c3d4e5f60")
rows = []
for bucket in range(16):
    rows += list(session.execute(
        "SELECT ts, payload FROM events_by_user WHERE user_id=%s AND bucket=%s LIMIT 50",
        (user, bucket)))
rows.sort(key=lambda r: r.ts, reverse=True)
print(len(rows), "events, newest first")''',
   'lang': 'python'},
  {'name': 'Clustering columns: order, ranges and paging',
   'body': "Clustering columns are the sort key inside a partition, stored on disk in that order, so a range scan over them reads contiguous data and a filter on them is cheap. That makes them the tool for the query shapes you actually have: newest first, between two timestamps, the last twenty for one entity. The order is fixed at table creation and changing it means a new table, which is why the first clustering column should be the one every query filters or sorts by. Paging follows the same structure: a SELECT over a large partition returns pages, and the client's fetch size decides how many rows come back at once, so a loop over pages is normal and a query that tries to read a million rows in one call is a timeout. The one thing clustering columns cannot do is search inside a value, which is what secondary indexes and SAI are for, and both are a different design with a different cost.",
   'code': r'''-- clustering columns make the range query a contiguous read
CREATE TABLE readings_by_sensor (
  sensor_id   uuid,
  recorded_at timestamp,
  value       double,
  PRIMARY KEY ((sensor_id), recorded_at)
) WITH CLUSTERING ORDER BY (recorded_at DESC);

-- the last hour for one sensor: one partition, one contiguous slice
SELECT recorded_at, value FROM readings_by_sensor
WHERE sensor_id = 9a7f3c10-2b6e-4a51-8f2a-6c1d2e3f4a5b
  AND recorded_at >= '2026-12-28T09:00:00Z'
LIMIT 500;

-- paging through a large partition in the driver, not in one call
from cassandra.cluster import Cluster
session = Cluster(["10.0.1.11"]).connect("metrics")
session.default_fetch_size = 500                 # rows per page, not rows per query
stmt = session.prepare("SELECT recorded_at, value FROM readings_by_sensor WHERE sensor_id = ?")
seen = 0
for row in session.execute(stmt, (sensor_id,)):
    seen += 1
    if seen > 100_000:
        break
print(seen, "rows paged")''',
   'lang': 'python'},
  {'name': 'Consistency levels and quorum arithmetic',
   'body': "Every query names a consistency level: how many replicas must answer before the coordinator returns. ONE is fast and can return stale data, QUORUM needs a majority of the replicas, ALL needs every replica and fails if one is down. The arithmetic that matters is whether the read and write sets overlap: with a replication factor of three, a write at QUORUM and a read at QUORUM overlap in at least one node, so a read after a successful write sees it, which is the usual choice for anything a user just changed. Write at ONE and read at QUORUM does not overlap reliably, which is the configuration that produces read-your-writes bugs nobody can reproduce. The other half is failure behaviour: a QUORUM read with one replica down still works, an ALL read does not, and a consistency level chosen without thinking about which nodes can be lost is a consistency level chosen for the demo.",
   'code': r'''from cassandra import ConsistencyLevel
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement

cluster = Cluster(["10.0.1.11", "10.0.1.12", "10.0.1.13"])
session = cluster.connect("orders")

# a write and a read that are guaranteed to overlap at RF=3
write = SimpleStatement(
    "INSERT INTO orders_by_customer (customer_id, placed_at, order_id, total_minor) "
    "VALUES (%s, %s, %s, %s)",
    consistency_level=ConsistencyLevel.QUORUM)
session.execute(write, (customer_id, placed_at, order_id, 129900))

read = SimpleStatement(
    "SELECT order_id, total_minor FROM orders_by_customer WHERE customer_id = %s LIMIT 10",
    consistency_level=ConsistencyLevel.QUORUM)      # QUORUM + QUORUM > RF, so it sees the write
for row in session.execute(read, (customer_id,)):
    print(row.order_id, row.total_minor)

# a dashboard can afford ONE: stale is acceptable there and the latency is lower
report = SimpleStatement(
    "SELECT count(*) FROM orders_by_day WHERE day = %s",
    consistency_level=ConsistencyLevel.ONE)''',
   'lang': 'python'},
  {'name': 'Denormalisation, secondary indexes and SAI',
   'body': "Because one table serves one query, the same fact lives in several tables and the write path updates all of them, which is the price of fast reads. That price has to be paid in the application or in a batch job, and it has to be idempotent, because a partial write leaves two tables disagreeing and nothing in Cassandra will notice. Secondary indexes are the tempting shortcut and the usual mistake: a classic secondary index scans every node to answer a query, so its cost grows with the cluster rather than with the result, which makes it acceptable for a low-cardinality column on a small cluster and wrong for anything else. SAI, the newer index, is better behaved and still not a substitute for a table designed for the query. The rule that holds is to denormalise deliberately, write to every copy in one batch where possible, and keep a repair job that can rebuild a copy from the source of truth.",
   'code': r'''from cassandra.cluster import Cluster
from cassandra.query import BatchStatement, SimpleStatement
from cassandra import ConsistencyLevel

cluster = Cluster(["10.0.1.11"])
session = cluster.connect("orders")

def place_order(order):
    """Every copy written in one batch, so the tables cannot disagree for long."""
    batch = BatchStatement(consistency_level=ConsistencyLevel.QUORUM)
    batch.add(SimpleStatement(
        "INSERT INTO order_by_id (order_id, customer_id, placed_at, total_minor) VALUES (%s,%s,%s,%s)"),
        (order["id"], order["customer"], order["at"], order["total"]))
    batch.add(SimpleStatement(
        "INSERT INTO orders_by_customer (customer_id, placed_at, order_id, total_minor) VALUES (%s,%s,%s,%s)"),
        (order["customer"], order["at"], order["id"], order["total"]))
    batch.add(SimpleStatement(
        "INSERT INTO orders_by_day (day, placed_at, order_id, customer_id) VALUES (%s,%s,%s,%s)"),
        (order["at"].date(), order["at"], order["id"], order["customer"]))
    session.execute(batch)

# SAI when a lookup genuinely needs a different column, not a classic secondary index
session.execute("""
CREATE CUSTOM INDEX IF NOT EXISTS orders_by_email
ON customers (email) USING 'StorageAttachedIndex'
""")''',
   'lang': 'python'},
  {'name': 'The write path: commitlog, memtable, SSTables',
   'body': "A write goes to the commitlog on disk for durability, then into an in-memory memtable, and only later is flushed to an immutable SSTable on disk. That is why writes are fast and predictable: an append to a log and a memory write, with no read, no seek and no lock on a row someone else may hold. Reads have to look in the memtable and in every SSTable that might hold the key, which is why the read path needs the bloom filters and the key cache to stay fast, and why too many SSTables is a performance problem rather than a storage one. Compaction merges SSTables in the background, dropping overwritten values and expired tombstones, and it competes with reads and writes for disk, which is the tuning trade-off that matters: more compaction threads make reads faster and writes slower. The practical rule is to watch pending compactions, because a cluster with a growing backlog is a cluster whose reads are about to get slower.",
   'code': r'''# the write path in one picture, then the counters that show it working
# client -> coordinator -> commitlog (durable) -> memtable (memory) -> flush -> SSTable (immutable)

from cassandra.cluster import Cluster
cluster = Cluster(["10.0.1.11"])
session = cluster.connect()

# per-table write and read behaviour, from the table's own metrics
for row in session.execute("""
    SELECT table_name,
           writes, reads,
           sstable_count,            -- too many means compaction is behind
           compaction_bytes_written,
           bloom_filter_false_positives / GREATEST(bloom_filter_false_ratio, 0.000001) AS approx_checks
    FROM system_views.tables
    WHERE keyspace_name = 'orders'
"""):
    print(row.table_name, "writes", row.writes, "sstables", row.sstable_count)

# and the cluster-wide backlog that predicts a slow read path
for row in session.execute("SELECT * FROM system_views.compaction_history LIMIT 5"):
    print(row.id, row.bytes_in, row.bytes_out)''',
   'lang': 'python'},
  {'name': 'Tombstones: the delete that never ends',
   'body': "A delete does not remove bytes: it writes a tombstone, a marker saying everything older than this is gone, and the data stays on disk until compaction can safely drop both. Until then every read that touches the range has to skip the tombstone, and a partition with thousands of them makes a read that should take a millisecond take a second, which shows up as a warning in the log about tombstones scanned. The usual cause is a queue-shaped table: rows are written and deleted as work is processed, so the partition fills with tombstones and never compacts fast enough. The fixes are structural rather than tuning. Use a TTL instead of a delete when the data is temporary, so expiry is a single property rather than a marker per row. Delete whole partitions rather than individual rows where the model allows it. And keep partitions small, because compaction can drop a tombstone only once the whole partition is compacted, so a big partition holds its tombstones longer.",
   'code': r'''-- a work queue with a TTL: expiry instead of a tombstone per row
CREATE TABLE work_queue (
  shard      tinyint,
  task_id    timeuuid,
  payload    text,
  claimed_by text,
  PRIMARY KEY ((shard), task_id)
) WITH default_time_to_live = 86400          -- a day, then the row is gone without a delete

-- the pattern that fills a partition with tombstones: insert, delete, insert, delete
DELETE FROM work_queue WHERE shard = 3 AND task_id = 5a1b2c3d-0000-11ee-8000-000000000000;

-- and the check: a read that has to scan too many tombstones logs a warning
-- WARN Tombstones scanned: 100001, cells scanned: 120000, partition (shard=3)
SELECT * FROM work_queue WHERE shard = 3 LIMIT 100;

-- when a delete is genuinely needed, delete the partition, not the row
DELETE FROM work_queue WHERE shard = 3;''',
   'lang': 'sql'},
  {'name': 'Timeouts, retries and overload',
   'body': "Cassandra clients have a read timeout and a write timeout, and the coordinator has its own, so a slow request can time out at three different layers and each one means something different. A client read timeout usually means the coordinator is waiting on replicas; a write timeout means the write may have succeeded on some replicas and not others, which is why a blind retry of a write is how duplicates appear. The rule that keeps this survivable is to retry with backoff and jitter, and to make the write idempotent so a retry is harmless, which for Cassandra means writing the same primary key with the same values rather than appending. Overload has a signature worth recognising: latency rises, the coordinator's request queue fills, and retries multiply the load that caused the problem. The circuit breaker and the bounded retry budget are the answer, plus a driver-level token-aware policy so requests go to a replica that holds the data rather than to a random node.",
   'code': r'''import random, time
from cassandra import OperationTimedOut, WriteTimeout
from cassandra.cluster import Cluster
from cassandra.policies import (DCAwareRoundRobinPolicy, TokenAwarePolicy,
                                ExponentialReconnectionPolicy, RetryPolicy)

cluster = Cluster(
    ["10.0.1.11", "10.0.1.12"],
    load_balancing_policy=TokenAwarePolicy(DCAwareRoundRobinPolicy(local_dc="ap-south-1")),
    reconnection_policy=ExponentialReconnectionPolicy(1.0, 60.0),
    default_timeout=5.0,
)
session = cluster.connect("orders")

def write_idempotent(stmt, params, attempts=4):
    """The same primary key and the same values, so a retry cannot duplicate anything."""
    for i in range(attempts):
        try:
            return session.execute(stmt, params, timeout=5.0)
        except (OperationTimedOut, WriteTimeout) as e:
            if i == attempts - 1:
                raise
            time.sleep(min(8, 2 ** i) * (0.5 + random.random()))''',
   'lang': 'python'},
  {'name': 'Hinted handoff and read repair',
   'body': "Two mechanisms make Cassandra eventually consistent without a coordinator that tracks state. Hinted handoff covers a write that reaches a replica which is down: the coordinator stores a hint and replays it when the node returns, so a short outage costs nothing visible, and a long one, past the hint window, costs a repair. Read repair runs on the read path: when a read at a consistency level that contacts several replicas finds them disagreeing, it returns the newest value and writes it back to the ones that were stale, which fixes the row that was read and nothing else. Together they mean a cluster converges on the rows people touch, and the rows nobody touches stay divergent until a full repair runs, which is why anti-entropy repair is a scheduled operation rather than a nice-to-have. Watch hinted handoff as a leading indicator: a growing hint count means a node has been unreachable long enough that the window is at risk.",
   'code': r'''# what hinted handoff and repair are doing right now
from cassandra.cluster import Cluster
cluster = Cluster(["10.0.1.11"])
session = cluster.connect()

for row in session.execute("""
    SELECT address, endpoints_hinted, hints_in_progress, total_hints
    FROM system_views.hints
"""):
    print(row.address, "endpoints", row.endpoints_hinted,
          "in progress", row.hints_in_progress, "total", row.total_hints)

# anti-entropy repair is scheduled, not hoped for: per keyspace, in a window
# nodetool repair -pr --full orders          # -pr: one replica per range, not all of them
# nodetool repair_admin list                 # what is running and when it last completed
for row in session.execute("SELECT * FROM system_views.repair_history LIMIT 10"):
    print(row.keyspace_name, row.status, row.finished_at)''',
   'lang': 'python'},
  {'name': 'Capacity planning and monitoring',
   'body': "Capacity in Cassandra is decided by three numbers: data size per node, read and write throughput per node, and the headroom to survive losing one. Start from the data, since the rule of thumb is to keep a node under about a terabyte and a cluster sized so that losing a node leaves every remaining node within its limits. Compaction needs disk too, so plan for the compaction working space on top of the data, which is the number that surprises teams during a repair. Then throughput, where the metrics that matter are read and write latency at the percentile rather than the mean, the pending compaction tasks, the number of SSTables per read, and the tombstone counts. The other half is the operational calendar: repair, snapshot and cleanup, each of which competes with production traffic, so they belong in a schedule with a window rather than in someone's memory. A cluster that is at sixty percent disk and has a repair that has never completed is a cluster with a date on it.",
   'code': r'''# the four numbers that predict trouble, from the cluster itself
from cassandra.cluster import Cluster
cluster = Cluster(["10.0.1.11"])
session = cluster.connect()

# 1. disk headroom per node, including compaction working space
for row in session.execute("SELECT * FROM system_views.disk_usage"):
    used_pct = 100 * row.used_bytes / max(1, row.total_bytes)
    print(row.address, f"{used_pct:.1f}% used, {row.total_bytes / 1e12:.2f} TB total")

# 2. compaction backlog: a growing count is a read-latency problem in the making
for row in session.execute("SELECT * FROM system_views.compaction_history LIMIT 5"):
    print("compaction", row.id, row.bytes_in, "->", row.bytes_out)

# 3. latency at the tail, not the mean
for row in session.execute("""
    SELECT keyspace_name, table_name, p99_read_latency, p99_write_latency
    FROM system_views.tables WHERE keyspace_name = 'orders'
"""):
    print(row.table_name, "p99 read", row.p99_read_latency, "p99 write", row.p99_write_latency)

# 4. tombstones, which are the usual cause of a slow read nobody can explain
print(session.execute("SELECT * FROM system_views.sstable_tasks LIMIT 5").all())''',
   'lang': 'python'},
  {'name': 'Anti-patterns',
   'body': "The failure modes in Cassandra are well documented and all of them come from treating it like a relational database. A queue built from a table with a delete per processed row fills the partition with tombstones until reads time out. A monotonically increasing partition key, a timestamp or a sequence, puts every write on one node and leaves the rest idle. ALLOW FILTERING in production is a scan of the whole cluster disguised as a query, and it works in staging because staging has a thousand rows. A large partition from a low-cardinality key, a boolean or a status, means one partition holds most of the data and one node serves most of the reads. A batch used to group unrelated writes is slower than separate writes and buys nothing, since a batch is atomic only within a partition. And modelling before knowing the queries produces a schema that needs a new table for every screen, which is a data migration per feature.",
   'code': r'''-- each of these works on a small dataset and fails on a real one
-- 1. ALLOW FILTERING: a full scan of every node
SELECT * FROM orders_by_customer WHERE total_minor > 100000 ALLOW FILTERING;

-- 2. a low-cardinality partition key: one partition holds everything
CREATE TABLE events_by_status (
  status varchar,        -- 'new', 'done': two partitions for millions of rows
  ts     timestamp,
  PRIMARY KEY ((status), ts)
);

-- 3. a monotonic key: every write lands on the same node
CREATE TABLE events_by_time (
  created_at timestamp PRIMARY KEY,     -- increasing, so the token increases too
  payload    text
);

-- what to do instead: a bucketed, high-cardinality key, and one table per real query
CREATE TABLE events_by_tenant_day (
  tenant_id uuid,
  day       date,
  ts        timestamp,
  event_id  uuid,
  payload   text,
  PRIMARY KEY ((tenant_id, day), ts, event_id)
) WITH CLUSTERING ORDER BY (ts DESC);''',
   'lang': 'sql'},
 ],
 'worked': [
  {'title': 'Modelling a chat app from the queries',
   'problem': 'A chat app needs the last 50 messages in a conversation, newest first; a user inbox of the last 20 conversations; and message search by conversation and date. Cassandra has no joins, so the schema has to come out of those three questions.',
   'steps': [
    {'text': 'Write the queries first, as CQL you would like to be able to run.',
     'code': """SELECT * FROM messages_by_conversation WHERE conversation_id = ? LIMIT 50;
SELECT * FROM conversations_by_user WHERE user_id = ? LIMIT 20;
SELECT * FROM messages_by_conversation WHERE conversation_id = ? AND sent_at >= ?;"""},
    {'text': 'Turn each query into a table whose primary key matches its WHERE clause.',
     'code': """CREATE TABLE messages_by_conversation (
  conversation_id uuid, sent_at timestamp, message_id timeuuid,
  sender_id uuid, body text,
  PRIMARY KEY ((conversation_id), sent_at, message_id)
) WITH CLUSTERING ORDER BY (sent_at DESC, message_id DESC);

CREATE TABLE conversations_by_user (
  user_id uuid, last_at timestamp, conversation_id uuid, title text,
  PRIMARY KEY ((user_id), last_at, conversation_id)
) WITH CLUSTERING ORDER BY (last_at DESC);"""},
    {'text': 'Write both tables in one batch, so a new message updates the inbox ordering too.',
     'code': """BEGIN BATCH
  INSERT INTO messages_by_conversation (conversation_id, sent_at, message_id, sender_id, body)
    VALUES (?, ?, now(), ?, ?);
  INSERT INTO conversations_by_user (user_id, last_at, conversation_id, title)
    VALUES (?, ?, ?, ?);
APPLY BATCH;"""},
    {'text': 'Check partition sizes before shipping, because a busy group chat is one partition.',
     'code': """SELECT count(*) FROM messages_by_conversation WHERE conversation_id = ?;
-- 400k rows in one partition is already a problem; bucket by month if so."""}],
   'final': 'Three tables for three questions, and a write path that touches both on every message. The cost is visible up front: two writes per message, and a partition that needs bucketing for the busiest conversations.'},
  {'title': 'Adding a read path without rewriting the cluster',
   'problem': 'Marketing wants all orders for a customer in a date range, and the existing table is keyed by order id. A full scan is not allowed, and adding a secondary index on customer_id would fan out to every node.',
   'steps': [
    {'text': 'Do not add the index. Create a second table keyed by the new question.',
     'code': """CREATE TABLE orders_by_customer (
  customer_id uuid, ordered_at timestamp, order_id uuid, total decimal,
  PRIMARY KEY ((customer_id), ordered_at, order_id)
) WITH CLUSTERING ORDER BY (ordered_at DESC);"""},
    {'text': 'Backfill it by walking token ranges, so each node streams its own data instead of one node scanning everything.',
     'code': """SELECT order_id, customer_id, ordered_at, total FROM orders;   -- per token range
# a job that reads one range at a time, writes, then moves on"""},
    {'text': 'Dual write from the application, and make the new write idempotent so a retry is harmless.',
     'code': """BEGIN BATCH
  INSERT INTO orders (order_id, customer_id, ordered_at, total) VALUES (?, ?, ?, ?);
  INSERT INTO orders_by_customer (customer_id, ordered_at, order_id, total) VALUES (?, ?, ?, ?);
APPLY BATCH;"""},
    {'text': 'Verify the two tables agree for a sample, then keep a reconciliation job rather than assuming.',
     'code': """-- per customer, compare counts between the two tables
SELECT count(*) FROM orders_by_customer WHERE customer_id = ?;"""}],
   'final': 'A new table, a backfill that respects the ring, and dual writes. Nothing about the old table changed, which is the point: in Cassandra you add a read path by adding a table.'},
  {'title': 'Diagnosing a partition that got hot',
   'problem': 'One tenant sends 40 percent of the traffic. Latency for everyone degrades at peak, one node shows 100 percent CPU, and the other nodes look idle. Nothing in the application logs says why.',
   'steps': [
    {'text': 'Find the widest partitions, which are usually the hot ones.',
     'code': """SELECT partition_key, column_count FROM system_views.size_estimates_partitions
WHERE keyspace_name = 'app' ORDER BY column_count DESC LIMIT 10;"""},
    {'text': 'Look at the node level distribution before blaming the query.',
     'code': """nodetool tablestats app.events_by_user | egrep 'Partitions|Average'
nodetool tpstats | grep -i 'Read\\|Write'   # latency by stage on that node"""},
    {'text': 'Change the key so the hot tenant is spread: add a bucket derived from the row.',
     'code': """-- before: PRIMARY KEY ((tenant_id), ts)
-- after:  PRIMARY KEY ((tenant_id, bucket), ts), bucket = hour(ts) % 8
INSERT INTO events (tenant_id, bucket, ts, payload) VALUES (?, ?, ?, ?);"""},
    {'text': 'Read across the buckets and merge in the application, because the database will not.',
     'code': """rows = []
for b in range(8):
    rows += list(session.execute(sel, (tenant_id, b, since)))
rows.sort(key=lambda r: r.ts, reverse=True)"""}],
   'final': 'The hot partition is a schema problem, not a tuning problem. Salting the key spreads writes and moves the merge into your code, which is the trade Cassandra always asks for.'},
  {'title': 'Making deletes stop costing reads',
   'problem': 'An ingestion table is read by latest N, and every read is slower than last month. Disk usage grows even though rows are deleted daily. Reads time out at peak.',
   'steps': [
    {'text': 'Confirm the cause: tombstone counts per table and per SSTable.',
     'code': """nodetool tablestats app.ingest | grep -i tombstone
SELECT * FROM system_views.sstable_tasks WHERE keyspace_name = 'app';"""},
    {'text': 'Replace delete-on-read with a TTL, so expiry is one marker per SSTable at compaction.',
     'code': """INSERT INTO ingest (id, payload) VALUES (?, ?) USING TTL 604800;"""},
    {'text': 'Check gc_grace_seconds against how often repair actually runs, because a tombstone shorter than the repair interval resurrects data.',
     'code': """ALTER TABLE app.ingest WITH gc_grace_seconds = 864000;   -- 10 days"""},
    {'text': 'Watch the metric that told the story, so the next regression is visible before a customer sees it.',
     'code': """nodetool compactionstats
nodetool tablestats app.ingest | egrep 'SSTable count|Tombstone'"""}],
   'final': 'TTL instead of delete, a gc_grace that matches the repair schedule, and a dashboard that shows tombstones. Read latency recovers as compaction clears the old markers.'},
 ],
 'mistakes': [
  {'title': 'Keeping the relational schema',
   'wrong': """CREATE TABLE users (id uuid PRIMARY KEY, email text, country text);
CREATE INDEX ON users (email);   -- so we can look up by email""",
   'right': """CREATE TABLE users_by_id    (id uuid PRIMARY KEY, email text, country text);
CREATE TABLE users_by_email (email text PRIMARY KEY, id uuid, country text);""",
   'why': 'An index makes every node answer every lookup, so a query that was a point read becomes a fan-out, and it gets worse as the cluster grows. You catch it in production by watching per-node read latency on a table you thought was point-read only: all nodes slow at once, none of them hot.'},
  {'title': 'Unbounded partitions',
   'wrong': """PRIMARY KEY ((user_id), event_time)   -- one user, five years of events""",
   'right': """PRIMARY KEY ((user_id, month), event_time)   -- bucket the stream""",
   'why': 'A partition is read and repaired as a unit, so one that grows without limit eventually cannot be read inside a timeout, and repair on it takes days. You catch it with a size_estimates_partitions query on a schedule, and with read latency that grows for your heaviest users only.'},
  {'title': 'Writing at ONE and calling it durable',
   'wrong': """w.consistency_level = ConsistencyLevel.ONE   # fast, and can vanish""",
   'right': """w.consistency_level = ConsistencyLevel.LOCAL_QUORUM""",
   'why': 'ONE means one replica acknowledged; if that node dies before the write propagates, the row is gone even though the client got success. You catch it by rehearsing a node kill during a write load and counting rows afterwards, which is the only test that proves the setting.'},
  {'title': 'Retrying a timed-out write without idempotency',
   'wrong': """while True:
    try: session.execute(insert_counter, (k,))
    except OperationTimedOut: continue""",
   'right': """session.execute(upsert_by_primary_key, (k, v, ts))   # same key, same ts""",
   'why': 'A timeout does not mean the write failed; it means you stopped waiting, so a retry can apply the change twice. Counters make this visible as inflated totals that never come back down, which you catch by reconciling a counter against its event log.'},
  {'title': 'Deleting rows in a queue table',
   'wrong': """SELECT * FROM jobs WHERE state = 'ready' LIMIT 10;   -- then DELETE each""",
   'right': """-- read by partition, expire with TTL, and never scan for work
INSERT INTO jobs (shard, id, payload) VALUES (?, ?, ?) USING TTL 3600;""",
   'why': 'Deletes leave tombstones that every later read has to scan, so the table gets slower the longer it runs and compaction never catches up. You catch it when read latency rises while write volume is flat, and tablestats shows tombstones climbing.'},
 ],
 'interview': [
  {'q': 'Why can Cassandra not do joins?',
   'a': 'A join needs data from two partitions that may be on different nodes, so the coordinator would have to fetch both and merge, with no index to help and no bound on how much it pulls. Instead of doing that badly, Cassandra refuses and expects you to write the denormalised table that answers the query directly. When you hear "no joins", the follow-up is "so what did you denormalise, and how do you keep the copies in step".'},
  {'q': 'Explain the read and write path.',
   'a': 'A write goes to the commitlog for durability, then the memtable in memory, then a flush to an immutable SSTable, with the timestamp deciding conflicts later. A read checks the memtable and the SSTables, merges versions of each cell by timestamp, filters anything covered by a tombstone, and uses the partition index to avoid touching every SSTable. The reason reads are harder than writes is that a write is an append and a read is a merge.'},
  {'q': 'What consistency level would you use for a payment record, and why?',
   'a': 'LOCAL_QUORUM for the write, so a majority of replicas in the local data centre hold it, and LOCAL_QUORUM for the read, so the read set overlaps the write set and cannot miss an acknowledged write. QUORUM across data centres adds cross-region latency to every request for a guarantee LOCAL_QUORUM already gives locally. The honest caveat: quorum gives you overlap, not transactions, so two concurrent writers still resolve last-write-wins.'},
  {'q': 'A partition is hot. What do you do?',
   'a': 'First confirm it is the partition and not the node: size_estimates_partitions for the widest partitions, and tablestats for per-node load. Then change the key so the hot tenant is split, usually by adding a time bucket or a small salt to the partition key, and merge the buckets on read. The alternative is a cache in front of the hot reads, which buys time but leaves the write path hot.'},
  {'q': 'Design the schema for a time-series metric store in Cassandra.',
   'a': 'Partition by metric plus a time bucket, cluster by timestamp descending, so a query for this metric in this hour is one partition and a sequential range. Bucket size comes from the write rate: a bucket holding a few hundred thousand rows is fine, one holding tens of millions is not. Add a rollup table per aggregation you actually query, because you cannot aggregate on the fly across partitions. Retention is a TTL on the raw table, not a delete job.'},
  {'q': 'What happens when a node goes down mid-write?',
   'a': 'If the write reached the node and it dies, the commitlog on that node replays when it comes back. If the write was acknowledged by other replicas at a consistency level that did not include the dead node, the returning node is behind and needs hinted handoff for the recent window, then repair for anything older than the hint window. The point to make: availability is kept by accepting writes elsewhere and correctness is restored asynchronously, so the consistency level decides how stale a returning node can be.'},
  {'q': 'How do you page through a large result set without hurting the cluster?',
   'a': 'Use the driver paging with a fixed page size, and query inside one partition where possible, because a page that spans partitions makes the coordinator do a round trip per partition. Never use OFFSET, and never a large LIMIT with no key restriction. If the result genuinely spans partitions, that is a sign the query needs a table designed for it, not a bigger page size.'},
  {'q': 'What is gc_grace_seconds and what breaks if you lower it?',
   'a': 'It is how long a tombstone is kept before compaction may drop it, on the assumption that every replica has seen the delete by then. Lower it below the repair interval and a replica that missed the delete can resurrect the row when its older data is merged back. The safe move is to keep it above the repair period, or run repair more often, not to lower the number to make reads faster.'},
  {'q': 'How would you migrate a table to a new partition key with no downtime?',
   'a': 'Create the new table, backfill by walking token ranges so each node streams its own data, then dual write from the application with idempotent writes, then verify counts per key on a sample, then move reads over behind a flag, then stop writing the old table. The sequence is safe because nothing rewrites in place, and the slow part is the backfill, which is where you should expect to spend the time.'},
  {'q': 'When would you not use Cassandra?',
   'a': 'When the access patterns are not known yet, when you need joins or multi-row transactions, when the data fits comfortably on one machine with a replica, or when the team cannot run repair and watch compaction. Cassandra is a commitment to operating a cluster: the failure modes are background processes, not query errors, so a small team without the monitoring will hear about problems from users.'},
 ],
 'practice': [
  {'task': 'Model a URL shortener: redirect by code, and a per-user list of their links, newest first.',
   'good': 'Two tables: links_by_code keyed on the code alone for the redirect, and links_by_user keyed on user with a clustering column on created_at descending. The redirect is a single partition point read at ONE or LOCAL_ONE, because a stale redirect by a millisecond is fine; the user listing is LOCAL_QUORUM. You notice the code is the hot key for a viral link, and that a cache in front of the redirect is the right answer rather than a schema change.'},
  {'task': 'A table of 2 billion rows has a TTL of 30 days and reads are timing out. Walk through the diagnosis.',
   'good': 'Start with tablestats for tombstone counts and SSTable counts, and compactionstats to see whether compaction is behind. Check whether the reads are inside one partition or scanning, then whether TTL expiry is producing a tombstone storm at a predictable time each day. The fixes in order of preference: change the read to name a partition and a range, spread expiry across hours, and only then add nodes.'},
  {'task': 'Write the client configuration you would ship for a service that writes sessions and reads them on every request.',
   'good': 'A named execution profile with LOCAL_QUORUM, a short request timeout, a retry policy with a small budget and jitter, exponential reconnection, and per-query overrides where a read can tolerate staleness. Plus a metric for write errors and for p99 read latency, because the timeout is the only thing standing between a slow node and a retry storm.'},
 ],
 'next': [
  ['DynamoDB', '/#/skill/dynamodb'],
  ['MongoDB', '/#/skill/mongodb'],
  ['Redis', '/#/skill/redis'],
  ['System design', '/#/skill/systemdesign'],
 ],
}

COMPANY = [
 {'title': 'The migration that kept the relational schema',
  'context': 'A team moved a sessions and users database from a single Postgres instance to a nine node Cassandra cluster because writes were the bottleneck. They kept the schema: a users table keyed by id, with secondary indexes on email and country, because the application already looked users up those ways. Write throughput doubled in the first week and then went backwards.',
  'flow': [
   {'step': 'The indexes made every write touch every node, so adding nodes made each write more expensive.',
    'code': """CREATE INDEX ON users (email);
CREATE INDEX ON users (country);   -- each one fans out to all nine nodes"""},
   {'step': 'Read latency rose with cluster size, which is the signature of a fan-out query.',
    'code': """-- coordinator asks every node for its local index entries
SELECT * FROM users WHERE country = 'IN';"""},
   {'step': 'The fix was to delete the indexes and add tables keyed by the question being asked.',
    'code': """CREATE TABLE users_by_email (email text PRIMARY KEY, id uuid, country text);
CREATE TABLE users_by_country (country text, id uuid, email text,
  PRIMARY KEY ((country), id));"""},
   {'step': 'Dual writes kept the copies in step, and a nightly job counted rows per key.',
    'code': """SELECT count(*) FROM users_by_country WHERE country = 'IN';
SELECT count(*) FROM users_by_email WHERE country = 'IN' ALLOW FILTERING;  -- sample only"""}],
  'failures': [
   {'what': 'The schema was migrated as it was, indexes included.',
    'why': 'A secondary index in Cassandra is a local structure on every node, so a lookup becomes a fan-out whose cost grows with the cluster. What was a cheap index scan in Postgres is the most expensive query shape here.',
    'fix': 'Delete the indexes. For every query the application makes, create a table whose partition key is that query, and accept the extra write.'},
   {'what': 'The team sized the cluster before modelling the queries.',
    'why': 'Node count follows from partition sizes and read patterns, not from the old database write rate, so the first sizing was a guess dressed as a plan.',
    'fix': 'Model the tables, estimate partition growth per day, and pick the node count from the widest partition and the compaction budget.'},
   {'what': 'Nobody watched compaction.',
    'why': 'Writes kept being accepted while compaction fell behind, so the cluster looked healthy until reads slowed and disks filled, which is the usual shape of a Cassandra incident.',
    'fix': 'Alert on compaction pending tasks, dropped mutations and SSTable counts per table, not only on latency.'}],
  'question': 'If you moved this workload to Cassandra tomorrow, which of your current queries would become a fan-out?'},
 {'title': 'The queue table that ate the read latency',
  'context': 'A job runner used Cassandra as a queue: workers selected the oldest ready row, processed it, and deleted it. Throughput was fine for months. Then p99 read latency tripled, disks filled with data that had been deleted, and adding nodes made no difference because the problem was inside every partition.',
  'flow': [
   {'step': 'Every processed job wrote a tombstone, and every read had to scan past them.',
    'code': """SELECT * FROM jobs WHERE state = 'ready' LIMIT 10;   -- scans tombstones
DELETE FROM jobs WHERE state = 'ready' AND id = ?;"""},
   {'step': 'The tombstones could not be dropped until gc_grace_seconds passed and repair had run.',
    'code': """-- 10 days of tombstones, and repair had never been scheduled"""},
   {'step': 'The fix moved expiry into the data: a TTL and a partition per shard, no deletes at all.',
    'code': """INSERT INTO jobs (shard, id, payload) VALUES (?, ?, ?) USING TTL 3600;"""},
   {'step': 'Reads became one partition per shard, and the metric that mattered became tombstones per table.',
    'code': """nodetool tablestats app.jobs | grep -i tombstone"""}],
  'failures': [
   {'what': 'A queue was built on a table that required scanning for work.',
    'why': 'Cassandra has no skip-scan or work-stealing read; a query that filters on a non-key column either needs an index that fans out or a full scan, and both get worse with data.',
    'fix': 'Partition the work: a known set of shards as partition keys, one read per shard, and TTL for cleanup instead of deletes.'},
   {'what': 'Deletes were treated as free.',
    'why': 'A delete writes a marker that every later read must scan, and the marker lives until compaction and repair agree, so deletes accumulate a read cost that arrives weeks later.',
    'fix': 'Use TTL for anything with a natural lifetime, and keep deletes for corrections rather than for the normal path.'},
   {'what': 'Repair was never scheduled.',
    'why': 'Without repair, replicas drift, tombstones cannot be safely dropped, and the cluster quietly accumulates work that only shows up as latency.',
    'fix': 'Run repair on a schedule that finishes inside gc_grace_seconds, and alert when the last successful repair is older than that.'}],
  'question': 'Which of your tables delete rows as part of normal operation, and what does that cost a read six weeks later?'},
]

PROJECTS = [
 {'title': 'Model and load a metrics schema',
  'brief': 'Design a table for per-service metrics with a partition per service and hour, load a million rows, and measure read latency for a point query, a range query and an accidental scan.',
  'time': 'An evening',
  'stack': 'Docker, a single Cassandra node, Python driver, cassandra-stress',
  'steps': [
   {'text': 'Write the table from the query, with the time bucket in the key.',
    'code': """CREATE TABLE metrics (service text, hour timestamp, ts timestamp, value double,
  PRIMARY KEY ((service, hour), ts));"""},
   {'text': 'Load a million rows and watch the write path work.',
    'code': """cassandra-stress write n=1000000 -schema 'replication(factor=1)' -rate threads=8"""},
   {'text': 'Time the three reads and record the numbers.',
    'code': """# point read: one partition, one row
# range read: one partition, 3600 rows
# scan: no partition key -> rejected, or ALLOW FILTERING and slow"""},
   {'text': 'Break it deliberately: drop the hour from the key and re-run the range read.',
    'code': """SELECT * FROM metrics WHERE service = ? AND ts >= ?;   -- now a huge partition"""}],
  'done': ['Three measured latencies, written down.', 'A rejected query showing what Cassandra refuses to do.', 'A partition size estimate per day for a realistic write rate.', 'One sentence on where the bucket boundary should sit.'],
  'learn': 'The key decides the cost, and you can watch the cost change when you change the key.'},
 {'title': 'A three node cluster you can kill',
  'brief': 'Run three nodes with replication factor 3, write at LOCAL_QUORUM, kill a node mid-write, and show what is readable and what is not. Then run repair and show the node catch up.',
  'time': 'A weekend',
  'stack': 'Docker Compose, Cassandra 5.x, cqlsh, nodetool',
  'steps': [
   {'text': 'Bring up three nodes with a shared seed list and a keyspace at RF 3.',
    'code': """CREATE KEYSPACE app WITH replication = {'class':'SimpleStrategy','replication_factor':3};"""},
   {'text': 'Write continuously at LOCAL_QUORUM while killing one node.',
    'code': """docker stop cassandra-2
# writes continue; ONE would have lost rows held only by that node"""},
   {'text': 'Read at ONE and at QUORUM and compare what you get back.',
    'code': """CONSISTENCY ONE;    SELECT * FROM app.users WHERE id = ...;
CONSISTENCY QUORUM; SELECT * FROM app.users WHERE id = ...;"""},
   {'text': 'Restart the node, run repair, and check that counts match.',
    'code': """docker start cassandra-2
nodetool repair -pr app
nodetool status"""}],
  'done': ['Writes that survived a node kill at QUORUM.', 'A visible difference between ONE and QUORUM reads while a node is down.', 'A repair run that completes, with status showing all nodes up.', 'A note on what hinted handoff covered and what repair had to fix.'],
  'learn': 'Consistency level is a durability decision you make per query, and the only way to trust it is to kill a node.'},
 {'title': 'Change a partition key with no downtime',
  'brief': 'Take a table with an unbounded partition, create the bucketed replacement, backfill by token range, dual write, verify, then switch reads and stop writing the old table.',
  'time': 'A weekend',
  'stack': 'Python driver, a local three node cluster, a script for token ranges',
  'steps': [
   {'text': 'Create the new table and keep the old one serving traffic.',
    'code': """CREATE TABLE events_v2 (tenant uuid, month text, ts timestamp, payload text,
  PRIMARY KEY ((tenant, month), ts));"""},
   {'text': 'Backfill one token range at a time, so no single node does all the work.',
    'code': """token = -2**63
while True:
    rows = session.execute(
        "SELECT * FROM events WHERE token(tenant) > %s LIMIT 5000", (token,))
    if not rows:
        break"""},
   {'text': 'Dual write, then compare counts per tenant between the two tables.',
    'code': """SELECT count(*) FROM events WHERE tenant = ?;
SELECT count(*) FROM events_v2 WHERE tenant = ? AND month = ?;"""},
   {'text': 'Switch reads behind a flag, keep the old table for a week, then drop it.',
    'code': """ALTER TABLE events_v2 WITH comment = 'live';   -- then retire events"""}],
  'done': ['A backfill that finishes without a full scan on one node.', 'Matching counts for a sample of tenants.', 'Reads served from the new table with the old one still present.', 'A written note on when the old table can be dropped.'],
  'learn': 'In Cassandra a schema change is a data copy, and doing it in steps is what keeps it safe.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "system design", "system design", "system design",
                   "practical", "practical", "practical", "system design", "practical"]

DIAGRAMS = {"concept": {
  'The data model: tables are queries': {
    'svg': chain([
      {'t': 'Name the query', 's': 'the exact WHERE and ORDER BY', 'f': 'fails here: a table designed from entities has no key for the query you actually run'},
      {'t': 'Choose the partition key', 's': 'what one read must fetch together', 'f': 'fails here: a key with one value for everything sends all traffic to three nodes'},
      {'t': 'Add clustering columns', 's': 'the sort order inside a partition', 'f': 'fails here: the wrong order makes a range query impossible without a scan'},
      {'t': 'Write the row', 's': 'commitlog, memtable, then SSTable', 'f': 'fails here: the same fact must now be written to every table that serves a query'},
      {'t': 'Read one partition', 's': 'sequential, bounded, fast', 'f': 'fails here: a read that cannot name a partition is refused, and that is the design working'},
    ]),
    'caption': 'How a query becomes a table, and the five places the model goes wrong.',
    'steps': steps(
      ('Name the query', 'fixes the WHERE clause and the sort order before any DDL', 'a shape the table must serve', 'designing from entities leaves a query with no key: it shows up as a rejected query in review, or as ALLOW FILTERING in production'),
      ('Choose the partition key', 'decides which nodes hold the row and what one read fetches', 'a token, and three replicas', 'a key with one value for everything concentrates traffic on three nodes: you catch it as one node at 100 percent CPU while the rest idle'),
      ('Add clustering columns', 'sets the on-disk order inside the partition', 'sorted rows, and the ranges you may ask for', 'the wrong order makes the range you need impossible without a scan: the query planner tells you, if you test the query before shipping'),
      ('Write the row', 'appends to the commitlog and the memtable', 'durable bytes, and a timestamp', 'every table that serves a query needs the write too: a missed copy shows up as a table that disagrees with its siblings, found by reconciliation'),
      ('Read one partition', 'merges versions and stops at the LIMIT', 'rows, newest first if you asked', 'a read that cannot name a partition is refused by design: ALLOW FILTERING is the escape hatch that turns a fast query into a scan')),
  },
  'Tombstones: the delete that never ends': {
    'svg': chain([
      {'t': 'Application deletes', 's': 'a row, or a whole partition', 'f': 'fails here: deleting in a loop is a design smell in Cassandra'},
      {'t': 'A tombstone is written', 's': 'a marker with a timestamp', 'f': 'fails here: nothing is freed, so disk usage keeps rising after a delete'},
      {'t': 'Reads scan and skip', 's': 'past every marker they meet', 'f': 'fails here: a partition of tombstones makes each read slower than the last'},
      {'t': 'Compaction merges', 's': 'dropping covered data', 'f': 'fails here: compaction falls behind, and pending tasks climb unnoticed'},
      {'t': 'gc_grace passes', 's': 'and repair has run', 'f': 'fails here: a tombstone dropped before repair lets an old replica resurrect the row'},
    ]),
    'caption': 'The life of a delete, and why the cost arrives weeks later.',
    'steps': steps(
      ('Application deletes', 'writes a marker instead of removing bytes', 'a tombstone with a timestamp', 'deleting in a loop as the normal path means the table accumulates markers forever: the tell is a table where disk grows while row counts fall'),
      ('A tombstone is written', 'covers every older version of the cell', 'a durable marker in the commitlog', 'nothing is reclaimed at delete time, so capacity planning based on live row counts is wrong by the size of the deleted data'),
      ('Reads scan and skip', 'must look at markers before answering', 'rows, after skipping dead ones', 'a partition with many tombstones makes each read slower: p99 climbs with a flat write rate, which is the signature'),
      ('Compaction merges', 'rewrites SSTables and drops covered data', 'fewer, larger SSTables', 'compaction behind schedule means pending tasks grow: alert on compactionstats, not on latency alone'),
      ('gc_grace passes', 'the marker may finally be dropped', 'space returned, reads faster', 'dropping before repair lets a stale replica bring the row back: keep gc_grace above the repair interval, or repair more often')),
  },
}}

VIDEOS = {
 'The data model: tables are queries': {
  'id': '8AoWhAhfuY',
  'title': '03 | Intro to Cassandra - Tables, Partitions, and Examples', 'channel': 'DataStax Developers', 'length': '14:13', 'views': '37K',
  'why': 'The official intro, and it builds a table from a query out loud, which is the one habit this page is trying to teach. Five years old, and the model it describes has not changed.'},
 'Partition keys: placement, and the hot key that hurts': {
  'id': 'S9rmf4X7E_E',
  'title': 'Partitioning Key vs Clustering Keys in Cassandra | Cassandra Fundamentals | Irtiza Hafiz', 'channel': 'Irtiza Hafiz', 'length': '24:02', 'views': '19K',
  'why': 'The clearest explanation found of what a partition key does to placement and why the choice of key decides how fast a read is. Long, and worth it before you design a table.'},
 'Clustering columns: order, ranges and paging': {
  'id': 'OCakxrzwuU4',
  'title': 'DS201.04 Clustering Columns | Foundations of Apache Cassandra', 'channel': 'DataStax Developers', 'length': '9:23', 'views': '9.7K',
  'why': 'Part of the official foundations course: how clustering columns are stored in order and which ranges that order lets you query. Watch it right before writing a compound primary key.'},
 'Consistency levels and quorum arithmetic': {
  'id': 'hKLKpqY9UrY',
  'title': 'DataStax Cassandra Tutorials - Understanding data consistency in Cassandra', 'channel': 'DataStax', 'length': '8:00', 'views': '28K',
  'why': 'Quorum arithmetic drawn out: what ONE, QUORUM and ALL mean for replicas and why read and write sets must overlap. Old, and the arithmetic has not changed.'},
 'Denormalisation, secondary indexes and SAI': {
  'id': 'PcH9b0janp0',
  'title': 'DS220.08 Denormalization | Data Modeling with Apache Cassandra', 'channel': 'DataStax Developers', 'length': '5:11', 'views': '4.5K',
  'why': 'Five minutes on why the same fact is stored in more than one table and how the write path keeps them in step. For the index half of this concept, the two minute Dear DataStax episode on secondary indexes is the honest companion.'},
 'The write path: commitlog, memtable, SSTables': {
  'id': 'lGE_v5Rn4Ps',
  'title': 'Apache Cassandra - Tutorial 17 - Cassandra Write Path', 'channel': 'jumpstartCS', 'length': '7:24', 'views': '19K',
  'why': 'Follows one write from the coordinator through the commitlog and memtable to an SSTable, which is the sequence that explains why writes are cheap and reads are not.'},
 'Tombstones: the delete that never ends': {
  'id': 'pher-9jqqC4',
  'title': 'Tombstone Compactions in Cassandra (James Witschey & Philip Thompson, DataStax)', 'channel': 'DataStax', 'length': '30:15', 'views': '4.8K',
  'why': 'A conference talk on exactly this failure: how tombstones pile up, what compaction does with them, and the knobs that make it worse. Long, and the best treatment found.'},
 'Timeouts, retries and overload': {
  'id': 'Nrft0YIoSzo',
  'title': 'Tuning Java Driver for Apache Cassandra by Nenad Bozic', 'channel': 'Big Things Conference', 'length': '33:27', 'views': '745',
  'why': 'A conference talk, 745 views, and the closest thing found to the client side of this concept: timeouts, retry policies and what a driver does to a cluster that is already struggling.'},
}
