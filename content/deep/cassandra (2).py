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
   'body': 'In Cassandra you design one table per query. A table is a partition key, then clustering columns that sort rows inside the partition, then regular columns. There is no join, so anything you would have joined is written twice, in two tables, kept in step by your application. That sounds wrong coming from a relational background and it is the whole design: a read either lands on one partition and is fast, or it scans and is not allowed.',
   'lang': 'sql',
   'code': """-- One table per access pattern. This one answers:
--   "the last 50 events for this user, newest first"
CREATE TABLE events_by_user (
  user_id    uuid,
  event_time timestamp,
  event_id   uuid,
  kind       text,
  payload    text,
  PRIMARY KEY ((user_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- A different question needs a different table, not a different query.
CREATE TABLE events_by_kind (
  kind       text,
  event_time timestamp,
  user_id    uuid,
  event_id   uuid,
  PRIMARY KEY ((kind), event_time, user_id, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);"""},
  {'name': 'Partition keys: placement, and the hot key that hurts',
   'body': 'The partition key is hashed to a token, and the token decides which nodes hold the row. Every row in a partition lives on the same replicas, in the same SSTables, and is read by one node. That makes a partition a unit of locality and a unit of failure: a partition with ten million rows is slow to read and slow to repair, and a key that every request uses sends all traffic to three nodes while the rest of the cluster idles. Bucketing is the usual fix: put a time bucket in the key so one logical stream becomes many partitions.',
   'lang': 'sql',
   'code': """-- Bad: one key for everything. Every write lands on three nodes.
CREATE TABLE metrics (metric text, ts timestamp, value double,
  PRIMARY KEY ((metric), ts));

-- Better: bucket by day, so a partition is bounded and writes spread.
CREATE TABLE metrics (metric text, day date, ts timestamp, value double,
  PRIMARY KEY ((metric, day), ts));

-- Watch partition size, not table size. This is the number that matters:
SELECT table_name, partition_key, count(*) AS rows, max(column_count) AS widest
FROM system_views.size_estimates_partitions
WHERE keyspace_name = 'app' LIMIT 20;"""},
  {'name': 'Clustering columns: order, ranges and paging',
   'body': 'Clustering columns are the sort key inside a partition. They are stored on disk in that order, so a range scan over them is a sequential read and a LIMIT is a stop, not a filter. The order of clustering columns defines what ranges you can ask for: with PRIMARY KEY ((user), year, month, day) you can query a year, a year and a month, or all three, but you cannot query by day alone. Paging is per partition, and a page that crosses partitions costs a coordinator round trip for each one.',
   'lang': 'python',
   'code': """from cassandra.cluster import Cluster

cluster = Cluster(['10.0.1.11', '10.0.1.12'])
session = cluster.connect('app')

CQL = (
    "SELECT event_time, kind, payload FROM events_by_user "
    "WHERE user_id = ? AND event_time >= ? AND event_time < ? LIMIT ?"
)
stmt = session.prepare(CQL)
# A range on a clustering column: sequential read inside one partition.
rows = session.execute(stmt, (user_id, day_start, day_end, 200))
for r in rows:
    print(r.event_time, r.kind)

# Paging: fetch 100 rows at a time without holding the whole result in memory.
stmt.page_size = 100
for page in session.execute(stmt, (user_id, day_start, day_end, 5000)):
    pass"""},
  {'name': 'Consistency levels and quorum arithmetic',
   'body': 'Every query names a consistency level: how many replicas must answer before the coordinator returns. ONE is fast and may return stale data. QUORUM needs a majority of replicas. The rule that matters is that reads and writes together must overlap: with replication factor 3, write at QUORUM and read at QUORUM, and the read set always intersects the write set, so you cannot read a value older than an acknowledged write. Write ONE and read ONE and nothing is guaranteed. LOCAL_QUORUM keeps the arithmetic inside one data centre, which is what you want for multi-region.',
   'lang': 'python',
   'code': """from cassandra import ConsistencyLevel
from cassandra.query import SimpleStatement

# RF=3: QUORUM is 2. Write QUORUM + read QUORUM overlaps, so no stale read
# of an acknowledged write. Read ONE could hit the one replica that missed it.
w = SimpleStatement("INSERT INTO users (id, email) VALUES (%s, %s)")
w.consistency_level = ConsistencyLevel.QUORUM
session.execute(w, (user_id, email))

r = SimpleStatement("SELECT email FROM users WHERE id = %s")
r.consistency_level = ConsistencyLevel.QUORUM
print(session.execute(r, (user_id,)).one().email)

# Multi-DC: keep quorum inside the local DC, not across the ocean.
r.consistency_level = ConsistencyLevel.LOCAL_QUORUM"""},
  {'name': 'Denormalisation, secondary indexes and SAI',
   'body': 'Because a table serves one query, the same fact lives in several tables and your write path updates all of them. Keeping that in step is your job: a logged batch for a small number of partitions, or an outbox if the tables can be written at different times. Secondary indexes are the tempting shortcut and they are local to each node, so a query on an indexed column fans out to every node and gets slower as the cluster grows. Storage-attached indexes, added in 5.0, are much better than the old ones for low-cardinality columns and range queries, but they are still not a substitute for a table designed for the query.',
   'lang': 'sql',
   'code': """-- Denormalised by design: two tables, one write path.
BEGIN BATCH
  INSERT INTO users_by_id (id, email, name) VALUES (?, ?, ?);
  INSERT INTO users_by_email (email, id, name) VALUES (?, ?, ?);
APPLY BATCH;   -- atomic within a partition, not across the cluster

-- An index on a low-cardinality column: every node must be asked.
CREATE INDEX ON users_by_id (country);   -- avoid at scale

-- 5.0 and later: a storage-attached index, cheaper and supports ranges.
CREATE INDEX users_by_country ON users_by_id (country)
  USING 'sai';"""},
  {'name': 'The write path: commitlog, memtable, SSTables',
   'body': 'A write goes to the commitlog on disk for durability, then into an in-memory memtable, and only later is flushed to an immutable SSTable. That is why writes are fast and why they never fail on a read-modify-write conflict: an insert and an update are both just a new version of a cell with a timestamp, appended. Conflicts are resolved last-write-wins by that timestamp at read time. The cost moves to the background: memtables flush, SSTables accumulate, compaction merges them. A cluster that is fine on writes can still fall over when compaction cannot keep up.',
   'lang': 'bash',
   'code': """# What the write path looks like from the outside
nodetool tablestats app.events_by_user | egrep 'SSTable count|Memtable|Compacted'
nodetool compactionstats            # is compaction keeping up?
nodetool tpstats | egrep 'Mutation|Compaction'   # dropped mutations = overload

# Flush a memtable to disk by hand (a restart does this anyway)
nodetool flush app events_by_user

# The commitlog is the durability guarantee; losing it loses unflushed writes
grep -E 'commitlog|CommitLog' /etc/cassandra/cassandra.yaml | head"""},
  {'name': 'Tombstones: the delete that never ends',
   'body': 'A delete does not remove bytes. It writes a tombstone: a marker that says everything older than this is gone. Reads must scan tombstones and skip what they cover, so a partition full of them gets slower with every delete, and gc_grace_seconds is how long the tombstone stays before repair is trusted to have propagated it. Deleting a row and re-inserting the same key creates a tombstone plus a new version, and a queue-shaped table where you delete the head after reading it will eventually read slower and slower. Set a TTL instead, and the row expires without your application writing a tombstone per row.',
   'lang': 'sql',
   'code': """-- A delete writes a tombstone, not a hole.
DELETE FROM events_by_user WHERE user_id = ? AND event_time = ?;

-- A TTL lets the row expire on its own, and the marker is written once
-- per SSTable at compaction rather than once per row by your app.
INSERT INTO sessions (id, data) VALUES (?, ?) USING TTL 86400;

-- See the damage: high tombstone counts mean reads scan dead rows.
SELECT * FROM system_views.sstable_tasks LIMIT 10;
nodetool tablestats app.events_by_user | grep -i tombstone"""},
  {'name': 'Timeouts, retries and overload',
   'body': 'Cassandra clients have a read timeout and a write timeout, and the coordinator has its own. When a node is slow, the coordinator times out, the client retries, and the retry arrives at a cluster that is already behind, which is how a small slowdown becomes an outage. Retries need a budget, backoff and jitter, and writes need to be idempotent so a retry that actually succeeded does not create a second row. The driver also tracks which nodes are down and avoids them, but it will still send a request to a node that is up and overloaded, so the timeout is your only defence.',
   'lang': 'python',
   'code': """from cassandra.cluster import Cluster, ExecutionProfile, EXEC_PROFILE_DEFAULT
from cassandra.policies import ExponentialReconnectionPolicy, RoundRobinPolicy

profile = ExecutionProfile(
    load_balancing_policy=RoundRobinPolicy(),
    request_timeout=5.0,             # fail fast, do not pile up
    consistency_level=ConsistencyLevel.LOCAL_QUORUM,
)
cluster = Cluster(['10.0.1.11', '10.0.1.12'],
                  execution_profiles={EXEC_PROFILE_DEFAULT: profile},
                  reconnection_policy=ExponentialReconnectionPolicy(1.0, 60.0))
session = cluster.connect('app')

# A retry must be safe: same primary key, same timestamp, so it overwrites
# rather than duplicating. Never retry a counter update blindly.
try:
    session.execute(stmt, params)
except Exception as e:
    # count it, back off, and give the caller a decision, not a loop
    metrics.increment('cassandra.write_error')
    raise"""},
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
