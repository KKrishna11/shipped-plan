# -*- coding: utf-8 -*-
"""Deep page: Data Processing."""

from diagrams import chain, steps

PAGE = {
 "title": "Data Processing",
 "standfirst": "Data processing is the middle of the pipeline: the part that reads a lot of records, changes them, and writes fewer or different ones. Almost everything that goes wrong here is invisible in the code, because the code is correct. The problem is where the work happens, how many times it happens, and what it costs.",
 "what": {
  "plain": "Processing means taking data in one shape and producing it in another: filtering, joining, aggregating, deduplicating, enriching. On one machine that is a loop or a dataframe. Across a cluster it becomes a plan of stages separated by exchanges, and the interesting properties move from the code to the plan: how the data is partitioned, where it has to be shuffled, which tasks are doing the same amount of work, and how many files the output becomes. The engine, Spark or Flink or DuckDB, decides those things from what you wrote. Understanding the plan is the skill.",
  "picture": "A team has a Spark job that joins 400 million events to a 2 million row dimension and aggregates by day. It runs for four hours. Someone adds a filter that removes 90 percent of the events, and the job still takes four hours, because the filter is applied after the join. Then someone reads the plan, moves the filter before the join, and the job takes twenty minutes. The code that was slow and the code that was fast differ by one line, and the difference was never about the code.",
  "aside": "The mental model that makes this page useful: a distributed job is a plan of stages, and the expensive thing is always an exchange between stages. Find the exchanges, and you have found the cost.",
 },
 "why": {
  "problem": "Data outgrows a single machine, or the time available on one, and the work has to be spread. Spreading it introduces problems a loop never has: partitions that hold uneven amounts of data, joins that need both sides in the same place, tasks that fail and must be retried without duplicating output, and files that multiply until the metadata is the bottleneck. Those problems are not in the business logic. They are in how the engine executes it, which is why the same logic can be fast or slow and why profiling the plan matters more than rewriting the query.",
  "before": "Before distributed processing, the answer to a large job was a bigger machine and a nightly batch window, and MapReduce made the first version of the trade explicit: read, shuffle, write, repeat. Spark kept the shuffle and removed the disk between every step. The current situation is that a laptop can process a hundred million rows in seconds with a columnar engine, so the first question is no longer which cluster, it is whether a cluster is needed at all.",
  "aside": "In an interview, the question behind the question is always about the shuffle. If you can explain why a group by is expensive and a filter is not, you can answer most of the rest.",
 },
 "concepts": [
  {"name": "What processing actually costs: records, partitions, and the bill",
   "body": "The cost of a processing job is roughly bytes read times the number of times they are read, plus the data moved between machines, plus the fixed cost of starting tasks. That gives three levers that matter far more than code style: read less, by selecting columns and filtering early; move less, by avoiding unnecessary shuffles and broadcasts that do not fit; and start fewer tasks, by not creating thousands of tiny partitions. A job that reads a terabyte to produce a thousand rows is a design problem, not a tuning problem. Before touching a config, measure: how many bytes were read, how many were shuffled, how many tasks ran, and how long the longest task took relative to the median.",
   "code": r'''# read less: column pruning and an early filter change the bytes scanned
df = (spark.read.parquet("s3://lake/events/")
      .select("event_id", "user_id", "ts", "amount")      # 4 of 60 columns
      .where("ts >= '2026-12-01' and event_type = 'purchase'"))  # pushdown

# the numbers to look at before tuning anything
print(df.explain("cost"))       # bytes read, estimated rows
# in the Spark UI: shuffle read/write, task count, max vs median task duration

# a job reading 1 TB to produce 1,000 rows is a design problem''',
   "lang": "python"},
  {"name": "Batch, micro-batch and streaming: the same data, a different contract",
   "body": "Batch processes a bounded window and can be rerun for that window. Streaming processes an unbounded flow and must be correct without being able to look at the whole input. Micro-batch sits between: the engine runs small batches every few seconds and keeps the batch programming model, which is what Spark Structured Streaming does. The contract changes with the choice. Batch promises a result by a time, and a rerun is a normal operation. Streaming promises a result within a latency, and correctness depends on event time, watermarks, state and exactly once delivery to the sink. Choosing streaming for freshness nobody asked for is how a team ends up on call for a job that could have run at 02:00.",
   "code": r'''# batch: a bounded window, rerunnable, cheap
daily = spark.read.parquet("s3://lake/events/").where("ds = '2026-12-20'")

# micro-batch: the same model, a few seconds at a time
q = (spark.readStream.format("delta").table("events")
     .withWatermark("event_ts", "10 minutes")        # how late data may be
     .groupBy(window("event_ts", "5 minutes"), "event_type")
     .count()
     .writeStream.format("delta").option("checkpointLocation", "s3://cp/agg")
     .outputMode("append").start())

# the decision, in one line: p95 latency the consumer needs
# batch 5h behind at 07:00 | micro-batch 22 min | streaming 4 seconds, replay plan''',
   "lang": "python"},
  {"name": "Spark's runtime: driver, executors, partitions and lazy plans",
   "body": "The driver builds a plan and the executors run it. A dataframe is a description, not data: nothing happens until an action forces the plan to execute, which is why a transformation that looks free can be the expensive part and why a plan built up over fifty lines can be optimised as a whole. A partition is the unit of parallelism, and its size decides everything downstream: too few and the cluster idles, too many and the scheduling overhead dominates, one enormous partition and one task runs while the rest wait. The rule of thumb is partitions of a few hundred megabytes, and the practical skill is reading the plan and the task histogram instead of guessing at `repartition` numbers.",
   "code": r'''# lazy: nothing runs until an action
df = spark.read.parquet("s3://lake/events").filter("ds = '2026-12-20'")
df2 = df.withColumn("amount_usd", df.amount * 1.08)     # still nothing
print(df2.explain(True))        # the plan, before any work happens
df2.count()                     # now it runs

# partition sizing: target a few hundred MB per task
df.repartition(200)             # by count, a guess
df.repartition("user_id")       # by key, for a join or a dedupe
spark.conf.set("spark.sql.shuffle.partitions", 400)   # default 200 is often wrong''',
   "lang": "python"},
  {"name": "Shuffles: the operation that decides the bill",
   "body": "A shuffle moves rows between executors so that rows with the same key end up together. It is required by a group by, a join on a key, a distinct, a repartition and a window function, and it is the most expensive thing a job does: it writes to disk, crosses the network, and reads back. Two ways to avoid one: filter and aggregate before the join so there is less to move, and broadcast a small table so the join becomes a map side operation with no exchange at all. When a shuffle is unavoidable, the partition count and the key distribution decide whether it is slow or pathological. A join where both sides are large and the keys are skewed is the worst case, and it is common.",
   "code": r'''from pyspark.sql.functions import broadcast, col

# a broadcast join: the small side is shipped to every executor, no shuffle
big.join(broadcast(dim_small), "product_id")

# check whether the planner already did it, and why not
df.explain()      # look for BroadcastHashJoin vs SortMergeJoin

# a shuffle is fine if it is sized right: the number that matters is
# shuffle read bytes and the max/median task ratio, not the wall clock alone
spark.conf.set("spark.sql.autoBroadcastJoinThreshold", 64 * 1024 * 1024)''',
   "lang": "python"},
  {"name": "Skew: one task that never finishes",
   "body": "Skew is when one key holds a disproportionate share of the rows, so one partition and one task do most of the work while the rest of the cluster finishes and waits. The symptom is a job that takes four hours with a median task of two minutes and a maximum of three hours fifty. The cause is almost always a real distribution: one null key, one huge customer, one default value, one popular product. Three fixes, in order of preference. Remove the hot key from the join if the rows do not need it. Salt the key, adding a random suffix to spread one key over many partitions and replicating the other side to match. Or split the job: process the hot keys separately with a different strategy and union the results.",
   "code": r'''# diagnose: the task duration histogram in the Spark UI is the giveaway
# median 2 min, max 3h50 -> skew, not a slow cluster

# 1. null keys are the most common cause and the cheapest fix
df = df.where(col("user_id").isNotNull())

# 2. salting: spread the hot key over 10 partitions
salt = (rand() * 10).cast("int")
big = big.withColumn("salt", salt)
dim = dim.crossJoin(spark.range(10).withColumnRenamed("id", "salt"))
joined = big.join(dim, ["user_id", "salt"])

# 3. or handle the hot key on its own, with a broadcast, and union the rest
hot = big.where("user_id = 'the_one_huge_account'")
rest = big.where("user_id <> 'the_one_huge_account'")''',
   "lang": "python"},
  {"name": "File formats: Parquet, columnar layout and predicate pushdown",
   "body": "A columnar file stores each column together, so a query that needs four of sixty columns reads roughly four sixtieths of the bytes. That single property is why a modern engine can scan a terabyte in seconds, and why the format matters more than the query. Parquet adds per column statistics in the footer and row groups with min and max, which lets the reader skip a row group entirely when the filter cannot match, and dictionary encoding, which makes repeated strings cheap. The cost is that a row cannot be read without its column chunks, so a point lookup by id is worse than in a row store, and small files make all of it worse because each file has a footer and a metadata entry.",
   "code": r'''# write with a layout that supports the reads you actually do
(df.write.mode("overwrite").format("parquet")
   .partitionBy("ds")                      # a filter on ds skips whole directories
   .option("parquet.block.size", 128 * 1024 * 1024)
   .save("s3://lake/events/"))

-- pushdown, which is the whole point: the engine reads only what it must
select user_id, sum(amount) from events
where ds = '2026-12-20'          -- partition pruning, no file listing beyond it
  and event_type = 'purchase'    -- row group statistics skip most row groups
group by 1;

-- and the cost of the format: a lookup by a single id still reads a row group
select * from events where event_id = 'abc';''',
   "lang": "sql"},
  {"name": "Partitioning and the small files problem",
   "body": "Partitioning by a column the queries filter on turns a scan into a directory listing, which is the cheapest optimisation available. Partitioning by a high cardinality column does the opposite: it creates thousands of directories with tiny files, and the listing and the metadata become the job. The same happens to any dataset written by a streaming job with a short trigger, or by a batch job with too many output partitions. The symptoms are a job whose actual compute is minutes and whose overhead is hours, and a table where `select count(*)` takes longer than the aggregation. Compact periodically, and write with a target file size rather than a partition count.",
   "code": r'''-- too many partitions: one per hour per user, 400k directories
-- the fix is coarser partitions plus a compaction step
create table events_compact using delta partitioned by (ds) as
select * from events;          -- one directory per day

-- compaction, run on a schedule
optimize events_compact where ds >= current_date - 7;

-- target file size, not file count
(df.repartition(col("ds"))                 # one task per day partition
   .write.option("maxRecordsPerFile", 1000000)
   .partitionBy("ds").parquet("s3://lake/events/"));

-- the check: files per partition, and their size
-- select ds, count(*) files, avg(size)/1024/1024 mb from file_meta group by 1;''',
   "lang": "sql"},
  {"name": "Cost and scale: what a terabyte costs, and when not to distribute",
   "body": "A distributed job has a fixed cost: a cluster that takes minutes to start, a scheduler that runs hundreds of tasks, and a shuffle that writes to disk. Below a certain data size, that fixed cost dominates and a single machine wins, which is why DuckDB, Polars and a well used Postgres are the right answer for most jobs people reach for Spark for. The honest test is the size of the data after the filter and the projection: if it fits comfortably in memory on one machine, distribute nothing. Above that, the levers are the ones in this page: read fewer bytes, shuffle less, avoid skew, and stop writing tiny files. And measure cost per run, not just duration, because a faster job on a bigger cluster is often a more expensive one.",
   "code": r'''# the same aggregation, two ways, measured on 12 GB of parquet
import duckdb
duckdb.sql("select ds, sum(amount) from 'lake/events/*.parquet' group by 1")
# 38 seconds on a laptop, no cluster

# spark: 4 minutes of cluster time for the same query, including startup
spark.read.parquet("s3://lake/events/").groupBy("ds").sum("amount").count()

# the decision rule, written down so the next person does not re-litigate it:
# under ~50 GB after filtering -> single machine
# above that, or concurrent users -> distributed, and measure cost per run''',
   "lang": "python"},
        {'name': 'Idempotent writes: the only retry that is safe',
         'body': 'A job that fails at 80% will be retried, and a retry that appends duplicates the 80% that succeeded. Two shapes fix it. A merge keys on the business key and updates or inserts, so running it twice lands the same rows. A partition overwrite replaces only the partitions the run touched, which makes a backfill of one day safe and a full-table overwrite a mistake, because it deletes every other day the job did not produce. Both depend on the same precondition: the run is deterministic, so the same input produces the same rows. A job that reads `now()` or a random shard into its output cannot be replayed, and that is the first thing to remove when a pipeline starts producing doubles.',
         'code': '''from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("merge-orders").getOrCreate()

# only the partitions this run writes get replaced, not the whole table
spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")

incoming = spark.table("staging.orders_clean")
incoming.createOrReplaceTempView("incoming")

spark.sql(
    "MERGE INTO mart.orders AS t "
    "USING incoming AS s "
    "  ON t.order_id = s.order_id "
    "WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET * "
    "WHEN NOT MATCHED THEN INSERT *"
)

# without MERGE: overwrite the partitions in the frame, one directory at a time
(incoming.write
    .mode("overwrite")
    .partitionBy("event_date")
    .parquet("s3://lake/mart/orders"))''', 'lang': 'python'},
        {'name': 'Checkpoints, offsets, and what exactly-once actually covers',
         'body': 'A streaming query writes two things: its output, and a checkpoint that holds the input offsets it has consumed plus any state. On restart it reads the checkpoint and resumes from the committed offset, which is what makes the job recoverable. What it does not make it is exactly-once by itself. The common guarantee is at-least-once: a batch is reprocessed after a crash, so the sink sees the same rows twice unless the write is idempotent, or the sink is transactional and takes part in the commit. That is why the checkpoint location is per query and versioned with the code: changing the query in a way that invalidates the checkpoint means a new location and a planned backfill, not a deletion of the old one.',
         'code': '''from pyspark.sql import SparkSession, functions as F

spark = SparkSession.builder.appName("orders-by-minute").getOrCreate()

events = (spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", "broker:9092")
    .option("subscribe", "orders")
    .load())

counts = (events
    .select(F.from_json(F.col("value").cast("string"), "order_id STRING, ts TIMESTAMP").alias("e"))
    .select("e.order_id", "e.ts")
    .withWatermark("ts", "10 minutes")
    .groupBy(F.window("ts", "1 minute"))
    .count())

query = (counts.writeStream
    .format("parquet")
    .option("path", "s3://lake/mart/orders_by_minute")
    .option("checkpointLocation", "s3://lake/_ckpt/orders_by_minute_v3")
    .outputMode("append")
    .trigger(processingTime="1 minute")
    .start())

query.awaitTermination()

# the checkpoint holds: input offsets, the state store, and the commit log.
# reprocessing after a crash is why the sink has to be idempotent:
# a merge on (window_start, order_id) or a partition overwrite, not an append.''', 'lang': 'python'},
        {'name': 'Watermarks and late data: the window has to close eventually',
         'body': 'Event time is when the thing happened; processing time is when the job saw it. They differ whenever a producer is slow, a phone was offline, or a queue backed up, and a windowed aggregation has to decide how long to wait. A watermark is that decision: the engine tracks the maximum event time seen and treats anything older than the watermark as too late, dropping it or routing it aside. Without one, state for open windows grows forever, because the engine cannot know that no more rows for an hour are coming. With one, a window closes after the watermark passes its end plus the allowed lateness, and `append` output emits only closed windows while `update` emits every change. The number is a product decision: too short and late data disappears, too long and the state and the latency grow.',
         'code': '''from pyspark.sql import SparkSession, functions as F

spark = SparkSession.builder.appName("clicks").getOrCreate()

clicks = (spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", "broker:9092")
    .option("subscribe", "clicks")
    .load()
    .select(F.from_json(F.col("value").cast("string"), "user_id STRING, ts TIMESTAMP").alias("c"))
    .select("c.user_id", "c.ts"))

counts = (clicks
    .withWatermark("ts", "10 minutes")          # anything older is too late
    .groupBy(F.window("ts", "5 minutes"), "user_id")
    .count())

(counts.writeStream
    .format("parquet")
    .option("path", "s3://lake/mart/clicks_5m")
    .option("checkpointLocation", "s3://lake/_ckpt/clicks_5m")
    .outputMode("append")                        # only windows the watermark closed
    .start())

# the late rows are not lost silently if you keep them: a second query reads the
# same stream, filters the wrong side of the watermark and writes a late-arrivals
# table, so the size of the problem is a number rather than a suspicion.''', 'lang': 'python'},
        {'name': 'Dedupe and change data capture: keep the last version of each key',
         'body': 'Raw streams repeat, because producers retry and queues deliver twice. Deduplication is a window function over the key, ordered by the sequence or the update time, keeping the first row and dropping the rest; in a stream the same thing is done against state, bounded by a watermark, or the state grows without limit. Change data capture adds a third case: a row arrives as insert, update or delete, so the pipeline has to collapse the history to the current state per key and treat deletes as tombstones, which a merge applies as a delete rather than as a row with a null. Ordering is the part that goes wrong: two updates with the same timestamp need a tiebreaker, and the source sequence number is the only trustworthy one.',
         'code': '''from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

spark = SparkSession.builder.appName("cdc-collapse").getOrCreate()

raw = spark.table("staging.orders_cdc")     # order_id, op, updated_at, sequence, payload

# the last event per key wins: sequence breaks ties that updated_at cannot
latest = (raw
    .withColumn("rn", F.row_number().over(
        Window.partitionBy("order_id").orderBy(F.col("sequence").desc())))
    .filter(F.col("rn") == 1)
    .drop("rn"))

deletes = latest.filter(F.col("op") == "delete").select("order_id")
upserts = (latest
    .filter(F.col("op").isin("insert", "update"))
    .select("order_id", "updated_at", "payload"))

upserts.createOrReplaceTempView("upserts")
deletes.createOrReplaceTempView("deletes")

spark.sql(
    "MERGE INTO mart.orders AS t USING upserts AS s ON t.order_id = s.order_id "
    "WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *"
)

# a delete is a delete, not a row with nulls: the tombstone carries the key only
spark.sql("DELETE FROM mart.orders WHERE order_id IN (SELECT order_id FROM deletes)")''', 'lang': 'python'},
        {'name': 'Data quality gates: reject rows, count them, and fail loudly',
         'body': 'A processing job is the last place a bad row can be stopped before it reaches a report. The shape that works is one pass that evaluates every rule into a boolean, splits the frame into good and quarantined rows, writes both, and then decides whether to fail. Failing on any bad row makes the job brittle, because one null in a million is normal. Passing everything makes the number invisible. So the gate is a rate: a reject ratio under a threshold logs and continues, over the threshold raises and stops the downstream, and the quarantined rows keep the reason they were rejected so the fix is a query rather than an investigation. Schema enforcement belongs at the same boundary, before any transformation has a chance to coerce a string into a wrong number.',
         'code': '''from pyspark.sql import SparkSession, functions as F

spark = SparkSession.builder.appName("quality-gate").getOrCreate()
raw = spark.table("staging.orders_raw")

rules = {
    "order_id_present": F.col("order_id").isNotNull(),
    "amount_positive": F.col("amount") > 0,
    "currency_known": F.col("currency").isin("INR", "USD", "EUR"),
    "event_time_parsed": F.col("event_ts").isNotNull(),
}

valid = None
for cond in rules.values():
    valid = cond if valid is None else (valid & cond)

checked = raw.withColumn("_valid", valid)
good = checked.filter(F.col("_valid")).drop("_valid")
bad = (checked.filter(~F.col("_valid"))
       .withColumn("_rejected_at", F.current_timestamp())
       .withColumn("_reason", F.concat_ws(",", *[
           F.when(~cond, F.lit(name)) for name, cond in rules.items()])))

bad.write.mode("overwrite").parquet("s3://lake/quarantine/orders")
good.write.mode("overwrite").parquet("s3://lake/staging/orders_clean")

total, rejected = checked.count(), bad.count()
if total and rejected / total > 0.01:            # 1% is the gate, not a guess
    raise RuntimeError("reject rate %.2f%% above the 1%% gate" % (100.0 * rejected / total))''', 'lang': 'python'},
        {'name': 'UDFs: what the Python boundary costs, and the Arrow way out',
         'body': 'A native function runs inside the JVM, on the column, with no serialisation. A Python UDF runs once per row and every row crosses from the JVM to a Python worker and back, which is why the same expression can be ten times slower as a UDF and why the optimizer cannot see inside it. So the order of preference is native functions, then an Arrow-backed pandas UDF that works on a batch of rows through Arrow, then a plain UDF only when nothing else expresses the logic. The other cost is correctness: a UDF that returns None for a bad value turns a data error into a silent null, and a UDF that is not deterministic makes a retry produce different rows.',
         'code': '''import pandas as pd
from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import StringType

spark = SparkSession.builder.appName("normalise").getOrCreate()
df = spark.table("staging.addresses")

# 1. native: inside the JVM, visible to the optimizer, vectorised
native = df.withColumn("city", F.upper(F.trim(F.col("city"))))

# 2. plain Python UDF: one pickle per row across the JVM boundary
@F.udf(StringType())
def normalise_row(value):
    return value.strip().title() if value else None

slow = df.withColumn("city", normalise_row(F.col("city")))

# 3. Arrow-backed pandas UDF: the same work on a batch, no per-row pickle
@F.pandas_udf(StringType())
def normalise_batch(values: pd.Series) -> pd.Series:
    return values.str.strip().str.title()

fast = df.withColumn("city", normalise_batch(F.col("city")))

# spark.sql.execution.arrow.pyspark.enabled is on by default in current Spark;
# check the plan and the task time rather than assuming which one wins.''', 'lang': 'python'},
        {'name': 'Memory, spill and the settings that decide whether a job finishes',
         'body': 'An executor has one heap split between execution and storage, and when a task needs more than its share it spills to disk, which is slow but not fatal until the spill is the whole job. Three things cause it: partitions too large after a filter, a join with a table that is too big to broadcast but small enough to be skewed, and a cache that holds more than the heap. The settings that matter are the shuffle partition count, which is a fixed number by default regardless of data size, the broadcast threshold, and adaptive query execution, which coalesces small partitions after a stage and can split a skewed one. Reading the Spark UI for spill, GC time and task-size distribution is the diagnosis; guessing at executor memory is not.',
         'code': '''from pyspark.sql import SparkSession, functions as F

spark = (SparkSession.builder
    .config("spark.sql.adaptive.enabled", "true")
    .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
    .config("spark.sql.adaptive.skewJoin.enabled", "true")
    .config("spark.sql.autoBroadcastJoinThreshold", str(64 * 1024 * 1024))
    .config("spark.memory.fraction", "0.6")          # execution + storage share
    .getOrCreate())

df = spark.table("staging.events").filter(F.col("event_date") == "2026-03-01")

# the default shuffle partition count is fixed, not derived from the data:
# 200 partitions of 40 MB each is fine, 200 partitions of 4 GB each spill
sized = df.repartition(400, "customer_id")

sized.groupBy("customer_id").count().explain(mode="cost")

# before changing memory: read the stage in the UI for
#   spill (memory) / spill (disk), GC time, and the max vs median task size
# a 20x spread between median and max task is skew, not a memory problem''', 'lang': 'python'},
        {'name': 'Modelling the output: star schema, SCD2 and aggregates that answer the question',
         'body': 'Processing produces tables someone queries, so the shape of the output is part of the job. Facts are events with keys and measures, dimensions are the things you filter by, and a star schema keeps the joins one hop deep, which is what makes a warehouse query fast and a BI tool usable. Slowly changing dimensions are the case that trips people: when a customer changes tier, the fact rows written last month must still join to the tier they had then, which means a type 2 dimension with a validity range and a current flag, and a merge that closes the old row and inserts the new one rather than overwriting it. Aggregates are the other half: a daily rollup computed once is cheaper than the same group by run by twenty dashboards, provided the rollup is documented as the source.',
         'code': '''-- dim.customer: one row per version, plus one current row per customer
CREATE TABLE dim.customer (
  customer_key   BIGINT,
  customer_id    BIGINT,
  email          STRING,
  tier           STRING,
  valid_from     DATE,
  valid_to       DATE,
  is_current     BOOLEAN
);

-- close the version that changed, then insert the new one, in one transaction
UPDATE dim.customer
   SET valid_to = current_date(), is_current = false
 WHERE customer_id IN (SELECT customer_id FROM staging.customer_changes)
   AND is_current = true;

INSERT INTO dim.customer
SELECT monotonically_increasing_id(), customer_id, email, tier,
       current_date(), DATE '9999-12-31', true
  FROM staging.customer_changes;

-- facts join on the version that was current when the event happened
SELECT f.order_id, f.amount, d.tier
  FROM fact.orders f
  JOIN dim.customer d
    ON d.customer_id = f.customer_id
   AND f.order_ts::date BETWEEN d.valid_from AND d.valid_to;''', 'lang': 'sql'},
        {'name': 'Testing a transformation without a cluster',
         'body': 'A transformation is a function from frames to frames, which makes it testable like any function if the function takes the frame as an argument instead of reaching for a session-level table. Build the frame in the test from a list of rows, run the same function the job runs, and assert on the collected rows; a local Spark session does that in seconds. What to assert: the rows, the schema, and the count of rejected rows, because the failure that hurts is the one that silently drops data rather than the one that raises. Keep one golden file per interesting input for the wide transformations where a hand-written expectation is unreadable, and test the merge separately against a real table, since a fake proves the logic and not the SQL.',
         'code': '''# jobs/clean.py
from pyspark.sql import functions as F

def clean_orders(df):
    return (df
        .filter(F.col("amount") > 0)
        .filter(F.col("order_id").isNotNull())
        .withColumn("amount", F.round("amount", 2))
        .select("order_id", "customer_id", "amount", "event_date"))

# tests/test_clean.py
import pytest
from pyspark.sql import SparkSession
from jobs.clean import clean_orders

@pytest.fixture(scope="session")
def spark():
    return SparkSession.builder.master("local[2]").appName("tests").getOrCreate()

def test_drops_negative_and_null_keys(spark):
    raw = spark.createDataFrame(
        [(1, 10, 10.004), (2, 20, -5.0), (None, 30, 3.0)],
        "order_id long, customer_id long, amount double",
    )
    out = clean_orders(raw)
    assert [r.order_id for r in out.collect()] == [1]
    assert out.first().amount == 10.0
    assert out.schema["event_date"].dataType.typeName() == "date" ''', 'lang': 'python'},
 ],
 "worked": [
  {"title": "The four hour job that became twenty minutes",
   "problem": "A daily aggregation over 400 million events takes four hours on a twelve node cluster. It joins a 2 million row dimension and aggregates by day and product. The team has tried bigger clusters, more partitions and more memory, and the runtime has not moved.",
   "steps": [
    {"text": "Read the plan before changing any configuration, because the plan says where the time goes.",
     "code": r'''df.explain()
# == Physical Plan ==
# SortMergeJoin [product_id], [product_id]      <- a full shuffle of both sides
# +- Aggregate ... 400M rows                    <- aggregate after the join
# +- Filter (ds = 2026-12-20)                   <- filter applied last''',
     "lang": "python"},
    {"text": "Move the filter before the join, so the shuffle moves a tenth of the data.",
     "code": r'''events = (spark.read.parquet("s3://lake/events/")
          .where("ds = '2026-12-20' and event_type = 'purchase'"))   # 40M rows
df = events.join(dim_product, "product_id").groupBy("ds", "category").sum("amount")''',
     "lang": "python"},
    {"text": "Broadcast the dimension, which removes the shuffle on the small side entirely.",
     "code": r'''from pyspark.sql.functions import broadcast
df = events.join(broadcast(dim_product), "product_id")   # 2M rows, ~80 MB compressed
# the plan now shows BroadcastHashJoin: no exchange for the dimension''',
     "lang": "python"},
    {"text": "Pre-aggregate what can be aggregated before the join, so the join sees fewer rows.",
     "code": r'''pre = events.groupBy("product_id", "ds").sum("amount")   # 40M -> 180k rows
df = pre.join(broadcast(dim_product), "product_id").groupBy("ds", "category").sum("sum(amount)")''',
     "lang": "python"},
    {"text": "Check the output layout, because a job that writes 12,000 tiny files moves the cost to the next reader.",
     "code": '''from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("gold-agg").getOrCreate()
df = spark.table("gold.agg_events")

# one file per partition instead of 12,000 tiny ones
df.repartition("ds").write.mode("overwrite").partitionBy("ds").parquet("s3://gold/agg/")

# files per partition after the write: 24, average 180 MB
# before: 12,000 files, average 400 KB, and the next query spent 6 minutes listing''',
     "lang": "python"}],
   "final": "A filter and an aggregate moved before the join, a broadcast dimension, and an output written at a sane file size: four hours to twenty minutes, on the same cluster."},
  {"title": "The job where one task ran for three hours",
   "problem": "A deduplication job over 90 million rows runs in four hours. The cluster shows 200 tasks, most finishing in two minutes, and one that never seems to end. Adding nodes does not help, which is the clue.",
   "steps": [
    {"text": "Look at the task duration distribution rather than the average, because the average hides the shape.",
     "code": r'''# Spark UI, stage detail
# median task 1m58s, max task 3h51s, 199 of 200 tasks idle for most of it
# -> skew, not a slow cluster''',
     "lang": "bash"},
    {"text": "Find the key distribution, which is a group by and usually shows one absurd row.",
     "code": r'''df.groupBy("user_id").count().orderBy(col("count").desc()).show(5)
# +----------+---------+
# |   user_id|    count|
# +----------+---------+
# |      null| 38100000|      <- 42 percent of the rows
# |u_88213...|   410000|
# +----------+---------+''',
     "lang": "python"},
    {"text": "Handle the null key first, because it is 42 percent of the data and usually does not belong in the dedupe at all.",
     "code": r'''clean = df.where(col("user_id").isNotNull())
nulls = df.where(col("user_id").isNull())      # decide what these mean, separately''',
     "lang": "python"},
    {"text": "Salt the remaining hot keys, so one key is spread over several partitions.",
     "code": r'''from pyspark.sql.functions import rand, concat, lit
salted = clean.withColumn("salt", (rand() * 8).cast("int"))
dedup = (salted.withColumn("rn", row_number().over(
            Window.partitionBy("user_id", "salt").orderBy(col("ts").desc())))
         .where("rn = 1"))''',
     "lang": "python"},
    {"text": "Verify the result is the same as the unsalted version on a sample, because a salt that changes the answer is worse than a slow job.",
     "code": r'''sample = clean.where("user_id in ('u_88213', 'u_10001', 'u_40022')")
assert dedup.join(sample, "event_id").count() == dedup_plain(sample).count()''',
     "lang": "python"}],
   "final": "A null key holding 42 percent of the rows, removed and handled separately, and salt on the remaining hot keys: four hours to thirty-five minutes, same output."},
  {"title": "The streaming job that lost data on restart",
   "problem": "A streaming aggregation writes five minute windows to a table. After a deploy, the job restarts and the counts for the restart hour are wrong: some events counted twice, some missing. Nobody notices until a dashboard is questioned a week later.",
   "steps": [
    {"text": "Check the sink, because the delivery guarantee is decided by where the writes land, not by the engine.",
     "code": r'''# the sink was a plain parquet path with append mode
# on restart, the checkpoint says which offsets were consumed, but the
# write itself was not transactional, so a replayed batch duplicated rows''',
     "lang": "python"},
    {"text": "Move the sink to a transactional table format, so a batch either commits or does not.",
     "code": r'''q = (agg.writeStream.format("delta")
     .option("checkpointLocation", "s3://cp/agg-v2")
     .option("mergeSchema", "true")
     .outputMode("append").start())''',
     "lang": "python"},
    {"text": "Make the aggregation itself idempotent by window, so a replayed batch rewrites its own window instead of adding to it.",
     "code": r'''# a foreachBatch that merges on (window_start, window_end, event_type)
def upsert(batch_df, batch_id):
    batch_df.createOrReplaceTempView("b")
    spark.sql("""MERGE INTO gold.events_5m t USING b
      ON t.window_start = b.window_start AND t.event_type = b.event_type
      WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *""")
q = agg.writeStream.foreachBatch(upsert).option("checkpointLocation", "s3://cp/agg-v3").start()''',
     "lang": "python"},
    {"text": "Declare the lateness you accept, so the watermark is a decision rather than a default.",
     "code": r'''agg = (events.withWatermark("event_ts", "15 minutes")
       .groupBy(window("event_ts", "5 minutes"), "event_type").count())
# events later than 15 minutes are dropped from the window, and that is a
# documented decision: 0.3 percent of events, measured over a week''',
     "lang": "python"},
    {"text": "Test the restart on purpose, because a streaming job's failure mode is a restart.",
     "code": '''SELECT window_start, SUM(count) AS streamed
  FROM gold.events_5m
 WHERE window_start >= TIMESTAMP '2026-03-01 09:00:00'
 GROUP BY window_start
 ORDER BY window_start;

-- and the batch recomputation of the same hour from raw events
SELECT date_trunc('minute', ts) AS window_start, COUNT(*) AS batch
  FROM raw.events
 WHERE ts >= TIMESTAMP '2026-03-01 09:00:00'
   AND ts <  TIMESTAMP '2026-03-01 10:00:00'
 GROUP BY 1
 ORDER BY 1;''',
     "lang": "sql"}],
   "final": "A non transactional sink replaced with a transactional one, a merge on the window key, a declared lateness, and a restart test that compares against a batch recomputation."},
  {"title": "The small files problem that made a fast query slow",
   "problem": "A table that used to query in seconds now takes six minutes to count. The data has not grown much. The compute is not the problem: the job spends its time listing files.",
   "steps": [
    {"text": "Count the files, which is the first number to look at for any slow table.",
     "code": r'''select ds, count(*) files, sum(size)/1024/1024/1024 gb
from file_meta where table_name = 'events' group by 1 order by 1 desc limit 5;
-- 2026-12-20  41203  48.2     <- 41k files, 1.2 MB each''',
     "lang": "sql"},
    {"text": "Find what created them: a streaming write with a short trigger, or a job with too many output partitions.",
     "code": r'''# the writer: a 30 second trigger, one file per partition per batch
# 2880 batches a day x 14 partitions = 40k files a day''',
     "lang": "bash"},
    {"text": "Compact, then fix the writer so the problem does not come back.",
     "code": r'''-- one compaction pass, rewritten to a target size
create or replace table events_compact using delta partitioned by (ds) as
select * from events;

-- and the writer: fewer, larger files per batch
(df.repartition(4).write.option("maxRecordsPerFile", 2000000)
   .mode("append").partitionBy("ds").parquet(path))''',
     "lang": "sql"},
    {"text": "Put the file count on a monitor, because this is a problem that returns quietly.",
     "code": r'''select table_name, ds, count(*) files from file_meta
where ds > current_date - 7 group by 1,2 having count(*) > 500;''',
     "lang": "sql"}],
   "final": "41,000 files found and compacted to 240, the writer changed to produce larger files, and a monitor on file count per partition so it does not creep back."},
 ],
 "mistakes": [
  {"title": "Filtering after the join",
   "wrong": r'''df = events.join(dim, "product_id").where("ds = '2026-12-20'")''',
   "right": r'''df = events.where("ds = '2026-12-20'").join(dim, "product_id")''',
   "why": "A filter after a join means the shuffle moved every row before most of them were discarded, so the most expensive step runs at full size. The output is correct, which is why nobody looks. You find it in the plan: a Filter node above a Join or an Aggregate rather than below it. Push filters as early as the semantics allow, and check the plan after any change to a query's shape, because the optimiser is good but it is not clairvoyant about your intent."},
  {"title": "Repartitioning by guess",
   "wrong": r'''spark.conf.set("spark.sql.shuffle.partitions", 2000)   # "more parallelism"''',
   "right": r'''# size from the data: ~200 MB per task, then check the task histogram
n = max(1, int(df_size_bytes / (200 * 1024 * 1024)))
df.repartition(n)''',
   "why": "The partition count decides task size, and a guess produces either a few enormous tasks that spill or thousands of tiny ones that spend their time on scheduling. Both look like a slow cluster, so people add nodes. You find it as a task duration histogram with a huge spread, or as a stage where the scheduling time exceeds the compute time. Size partitions from the data, and look at the histogram after every change rather than at the wall clock alone."},
  {"title": "Joining on a nullable key without deciding what null means",
   "wrong": r'''df.join(dim, "user_id")          # 40 percent of rows have a null user_id''',
   "right": r'''df.where(col("user_id").isNotNull()).join(broadcast(dim), "user_id")''',
   "why": "Nulls all hash to the same partition, so every row with a null key lands on one task, and that task becomes the whole job. The join is correct, since null matches nothing, and the job still takes four hours. You find it as one task far longer than the median, and a group by on the key showing an absurd count for null. Decide what a null key means, filter it out of the join, and handle those rows separately if they matter."},
  {"title": "Writing thousands of tiny files",
   "wrong": r'''df.write.partitionBy("ds", "hour", "user_id").parquet(path)''',
   "right": r'''df.repartition("ds").write.partitionBy("ds") \
  .option("maxRecordsPerFile", 1000000).parquet(path)''',
   "why": "Every file costs a metadata entry, an open, and a footer read, so a table of 40,000 small files is slower to query than the same bytes in 200 files, and the cost lands on every future reader rather than on the writer. A high cardinality partition column is the usual cause. You find it as a count query that spends most of its time listing, or as a file count per partition in the tens of thousands. Partition on what you filter by, write to a target file size, and compact on a schedule."},
  {"title": "Choosing streaming for a freshness nobody needs",
   "wrong": r'''# a streaming job for a dashboard that is read once a morning''',
   "right": r'''# a batch job at 02:00, with a freshness check and a rerun path''',
   "why": "Streaming buys latency and charges for it in operational cost: state, checkpoints, exactly once semantics, replay, and a job that has to be watched. If the consumer reads the number at 07:00, that cost buys nothing, and the team pays it every night at 03:00 when the job falls over. You find it as a streaming pipeline whose output is queried once a day. Ask what the consumer does with the number and how fast it needs to act, then choose the cheapest shape that meets that."},
 ],
 "interview": [
  {"q": "Why is a group by expensive and a filter cheap?",
   "a": "A filter is a per row decision inside a partition: the engine reads the data, discards what does not match, and nothing moves between machines. A group by has to bring every row with the same key to the same place, which is a shuffle: write to disk, cross the network, read back, and the cost scales with the bytes moved rather than the rows kept. That is why the most valuable optimisation in a distributed job is usually moving a filter before a shuffle, and why a broadcast join, which avoids the shuffle entirely for the small side, can change a job by an order of magnitude."},
  {"q": "A job takes four hours. How do you find out where the time goes?",
   "a": "Start with the plan and the task histogram, not with the code. The plan shows the stages and the exchanges between them, so it names the shuffles. The histogram shows whether the time is spread evenly, in which case the work is genuinely large, or concentrated in one task, in which case it is skew. Then the bytes: how much was read, how much was shuffled, and whether the read matched the filter, which catches a filter applied too late. Only then do I change anything, because most tuning done before looking is a guess that makes the job slower and harder to explain."},
  {"q": "What is a shuffle and how do you avoid one?",
   "a": "A shuffle redistributes rows so that all rows with the same key are in the same partition, which is required by a group by, a join on a key, a distinct, a repartition or a window. It writes to disk and moves data across the network, so it dominates the cost. You avoid it by pre-aggregating before the join so there is less to move, by broadcasting the small side so the join becomes a map side operation, by filtering before rather than after, and by choosing a partitioning that already matches the join key when the data is written. When you cannot avoid it, you size it: the partition count and the key distribution decide whether it is fine or pathological."},
  {"q": "How do you handle a job where one key dominates?",
   "a": "Confirm it is skew first, from the task histogram and a group by on the key. Then decide what the hot key means: a null that should be filtered, a default value that is really missing data, or one genuinely large entity. Nulls are the most common and the cheapest fix. For a real hot key, salt it: add a random suffix so one key spreads over several partitions, and replicate the other side to match. Or split the job: process the hot keys with a different strategy and union the result. And verify the salted output against the unsalted version on a sample, because a fix that changes the answer is worse than a slow job."},
  {"q": "Why is Parquet faster than CSV for analytics?",
   "a": "Three reasons, all about reading less. It is columnar, so a query touching four of sixty columns reads roughly four sixtieths of the bytes. It stores statistics per row group, so a filter can skip a row group without decompressing it. And it encodes and compresses each column with a scheme suited to its type, so repeated strings become cheap dictionary references. The cost is that it is not a good format for a point lookup by id, and that small files lose most of the benefit because each file has a footer and a metadata entry. That is why the format and the file size are one decision, not two."},
  {"q": "When would you not use Spark?",
   "a": "When the data after filtering and projection fits on one machine, which is more often than people expect now that columnar engines exist. A laptop with DuckDB will beat a cluster on tens of gigabytes, because a cluster has a fixed cost: startup, scheduling, and a shuffle that writes to disk. I also avoid Spark when the work is a single complex query on a warehouse that already has the data, since the warehouse optimiser knows more about its own layout. The honest test is the size after the filter, plus how many people need to run it concurrently."},
  {"q": "How do you make a streaming job correct across restarts?",
   "a": "Three things together. A transactional sink, so a batch either commits or does not, which rules out plain parquet and points at Delta, Iceberg or a database. An idempotent write, so a replayed batch rewrites its own keys rather than adding to them, which usually means a merge on the window or event key in a foreachBatch. And a declared watermark, so late data has a defined fate rather than a default. Then the test: kill the job mid batch, restart, and compare the window totals against a batch recomputation of the same period from raw events."},
  {"q": "What is the small files problem and how do you fix it permanently?",
   "a": "Each file costs a metadata entry, an open and a footer read, so thousands of tiny files make every future query slower even though the bytes are the same. It comes from a high cardinality partition column, a streaming write with a short trigger, or a batch job with too many output partitions. The fix has two halves: compact what exists by rewriting to a target file size, and change the writer so it does not recreate the problem. Permanently means monitoring file count per partition, because this is a problem that comes back quietly the next time someone adds a partition column."},
  {"q": "How do you decide between batch, micro-batch and streaming for a requirement?",
   "a": "From what the consumer does with the result. If a person reads it in the morning, batch. If a system reacts within minutes, micro-batch. If a system reacts within seconds and the cost of being late is measured in money or safety, streaming, and then the operational cost is justified. The question I ask is what the consumer does differently if the number is five minutes old rather than five hours old. If the answer is nothing, streaming is a bill and an on call rotation for no benefit. And whichever I choose, I write the freshness promise down, because that is what the checks enforce."},
  {"q": "Design the processing layer for clickstream data that feeds both a real time fraud check and a daily report.",
   "a": "One ingestion path, two consumers. Land raw events in a transactional table from a streaming job, partitioned by day, with a watermark of a few minutes so late events have a defined fate. The fraud check reads the stream directly with a short window and low latency, because it cannot wait for a table. The daily report is a batch job over the landed table, which is cheap, rerunnable, and can be rebuilt for any past day. The two share the raw layer, so a discrepancy is a bug in one of the two computations rather than a difference in data. Then checks on both: freshness and volume per hour for the stream, count and control total per day for the batch, and a comparison between the two on yesterday's totals."},
        {'q': 'A job fails at 80% and the retry appends duplicates. What do you change?',
         'a': 'Make the write idempotent: a merge on the business key, or a partition overwrite that replaces only the partitions the run produces. Then make the run deterministic, because a merge cannot fix a job that invents a new timestamp or a random id on every attempt. The append itself is the bug, not the retry.'},
        {'q': 'What does a streaming checkpoint actually store, and does it give you exactly-once?',
         'a': 'The input offsets it has committed, the state store, and the commit log for the batches. On restart the query resumes from the committed offset, which gives recoverability. Exactly-once needs the sink to be idempotent or transactional as well; without that the guarantee is at-least-once and a crash reprocesses a batch.'},
        {'q': 'Why does a windowed aggregation need a watermark?',
         'a': "Because without one the engine cannot know that no more events for a window will arrive, so the window stays open and its state grows without limit. The watermark is the lateness bound: once the maximum event time passes a window's end plus the allowed lateness, the window closes and can be emitted or dropped."},
        {'q': 'Two updates for the same order arrive with the same timestamp. How do you decide which wins?',
         'a': 'With a tiebreaker from the source: a sequence number, a log offset or a version. Ordering by the timestamp alone is not deterministic, so two runs can produce different results and the retry stops being idempotent. The row_number over the key ordered by sequence descending is the shape.'},
        {'q': 'How do you stop a bad row from reaching a dashboard without making the job fail on every null?',
         'a': 'Evaluate the rules into a boolean, split good and quarantined rows, write both with the rejection reason, and gate on the reject rate rather than on any single row. A rate under the threshold logs and continues; over the threshold raises and stops the downstream. The quarantine table is what makes the problem fixable.'},
        {'q': 'A Python UDF makes the job four times slower. Why, and what replaces it?',
         'a': 'Each row is serialised across the JVM to a Python worker and back, and the optimizer cannot see through the function. Native column functions run in the JVM and are vectorised; a pandas UDF with Arrow moves data a batch at a time and is usually the fastest option when the logic genuinely needs Python.'},
        {'q': 'The job spills to disk for hours. What do you look at first?',
         'a': 'The stage in the Spark UI: spill memory and disk, GC time, and the spread between median and maximum task size. A wide spread is skew, not memory, and no amount of executor memory fixes it. If the partitions are simply too large after a filter, repartition or let adaptive execution coalesce them; if a broadcast is too big, raise the threshold deliberately rather than by accident.'},
        {'q': 'A customer changes tier. Why can the fact table not just join to the current customer row?',
         'a': "Because last quarter's orders would then be attributed to the new tier, so every historical report changes when a customer moves. A type 2 dimension keeps one row per version with a validity range, the fact joins on the version that was current at the event time, and the merge closes the old version instead of overwriting it."},
        {'q': 'How do you test a Spark transformation without a cluster?',
         'a': 'Write the transformation as a function that takes a frame and returns a frame, build the input from a list of rows in a local session, and assert on the collected rows, the schema and the rejected count. Keep a golden file for wide transformations and test the merge against a real table, because a fake proves the logic, not the SQL.'},
 ],
 "practice": [
  {"task": "Take a slow job and make it fast by changing the plan rather than the cluster: move a filter, broadcast a dimension, and prove the output is identical.",
   "good": "The plan before and after, showing the exchange that disappeared. A fingerprint of the output before and after (count and a checksum on the money column), identical. The runtime and bytes shuffled, recorded. And the cluster size, unchanged, because the point is that the win came from the plan."},
  {"task": "Diagnose and fix skew in a job, with the task histogram as the evidence.",
   "good": "The duration distribution showing a max far above the median, and a group by on the join key showing the hot value. The cause named, which is usually a null or one large entity. The fix, with the output verified against the unsalted version on a sample. And the new histogram, where the max is within a small multiple of the median."},
  {"task": "Fix a table that has grown to tens of thousands of small files, and stop it coming back.",
   "good": "The file count and average size per partition before and after compaction. A rewrite to a target file size, and a change to the writer so it produces larger files. The query time for a count and a typical aggregation, before and after. And a monitor on file count per partition, so the next regression is an alert rather than a complaint."},
 ],
 "next": [
  ["Spark SQL performance tuning: the guide to the plan and the joins", "https://spark.apache.org/docs/latest/sql-performance-tuning.html"],
  ["Structured Streaming programming guide: watermarks, state and output modes", "https://spark.apache.org/docs/latest/structured-streaming-programming-guide.html"],
  ["Apache Parquet format specification: row groups, column chunks and statistics", "https://parquet.apache.org/docs/file-format/"],
  ["DuckDB documentation: when one machine is enough", "https://duckdb.org/docs/stable/guides/performance/overview"],
 ],
}
COMPANY = [{
 "title": "A daily aggregation over 400 million events",
 "context": "An e-commerce analytics team computes revenue by category every night from a clickstream and an orders table. 400 million events a day, a 2 million row product dimension, and a 07:00 deadline for the trading dashboard. The job was written by an analyst and grew from one query into eleven, and the nightly window had gone from forty minutes to four hours.",
 "flow": [
  {"step": "Read the plan before changing anything, because the plan says which step is the exchange",
   "code": r'''df.explain()
# SortMergeJoin [product_id], [product_id]     <- full shuffle of both sides
# Aggregate after the join, Filter applied last''',
   "lang": "python"},
  {"step": "Filter and pre-aggregate before the join, so the shuffle moves a fraction of the rows",
   "code": r'''events = (spark.read.parquet("s3://lake/events/")
          .where("ds = '{{ ds }}' and event_type = 'purchase'")
          .select("product_id", "user_id", "amount"))
pre = events.groupBy("product_id").sum("amount")        # 40M -> 180k rows''',
   "lang": "python"},
  {"step": "Broadcast the dimension, which removes the shuffle on the small side entirely",
   "code": r'''from pyspark.sql.functions import broadcast
agg = pre.join(broadcast(dim_product), "product_id").groupBy("category").sum("sum(amount)")''',
   "lang": "python"},
  {"step": "Write at a sane file size, because the next reader pays for a job that writes 12,000 tiny files",
   "code": r'''agg.repartition(1).write.mode("overwrite").option("maxRecordsPerFile", 2000000) \
   .parquet("s3://gold/revenue_by_category/")''',
   "lang": "python"},
  {"step": "Check the output against the old job for a week before switching, because a faster wrong number is worse",
   "code": r'''select n.ds, n.revenue new_rev, o.revenue old_rev
from new.revenue_by_category n join old.revenue_by_category o using (ds, category)
where abs(n.revenue - o.revenue) > 0.005 * o.revenue;      -- expect zero rows''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "The rewritten job was four times faster and the number was 6 percent higher",
   "why": "The old job had been joining on product_id with a filter applied after the join, and the filter removed refund events. The rewrite applied the filter before the join, which was correct, and also removed the refund adjustment that the old job's late filter had been doing by accident. The faster job was right and the number changed, which is the harder problem.",
   "fix": "A week of parallel output comparison per category, and a written definition of the revenue measure with the refund treatment stated. The number was corrected upstream, and the difference was explained to the team before the switch rather than after."},
  {"what": "The dashboard was stale for two nights after the change because the job wrote files the reader could not list",
   "why": "The new writer produced 12,000 small files per night, and the reader's listing step went from seconds to minutes and then timed out. The job itself succeeded, so nothing alerted.",
   "fix": "A repartition and a target file size on the write, a compaction pass over the existing output, and a freshness check on the gold table that fails when it is older than its promise."},
 ],
 "question": "If a rewrite makes a job four times faster and changes the number, what has to be true before you ship it?",
}, {
 "title": "Streaming fraud signals next to a batch report",
 "context": "A payments company scores transactions for fraud in under a second, and produces a daily report on the same events. Two teams, two systems, and a recurring argument about whose number is right. The processing layer is rebuilt so both read the same raw events.",
 "flow": [
  {"step": "One ingestion path lands raw events in a transactional table, so both consumers start from the same record",
   "code": r'''q = (spark.readStream.format("kafka").option("subscribe", "txn")
     .option("kafka.bootstrap.servers", BROKERS).load()
     .selectExpr("CAST(value AS STRING) as json")
     .writeStream.format("delta").option("checkpointLocation", "s3://cp/raw-txn")
     .partitionBy("ds").start())''',
   "lang": "python"},
  {"step": "The real time consumer reads the stream directly with a short window, because it cannot wait for a table",
   "code": r'''signals = (txn.withWatermark("event_ts", "30 seconds")
           .groupBy(window("event_ts", "1 minute"), "card_id")
           .agg(count("*").alias("txns"), sum("amount").alias("amt")))
# scored against a threshold model, latency p95 under 800 ms''',
   "lang": "python"},
  {"step": "The daily report is a batch job over the landed table, cheap and rebuildable for any past day",
   "code": r'''create or replace table gold.daily_fraud as
select ds, count(*) txns, sum(amount) amount, sum(is_flagged) flagged
from silver.txn where ds = '{{ ds }}' group by 1;''',
   "lang": "sql"},
  {"step": "Compare the two on yesterday's totals, so a disagreement is a bug in one computation rather than a mystery",
   "code": r'''select s.total stream_total, b.total batch_total,
       abs(s.total - b.total) / b.total as gap
from (select sum(amount) total from gold.stream_hourly where ds = current_date - 1) s,
     (select sum(amount) total from gold.daily_fraud   where ds = current_date - 1) b;''',
   "lang": "sql"},
  {"step": "Check both consumers on their own promise: latency for the stream, freshness for the report",
   "code": r'''# stream: p95 end to end latency < 800ms, alert above
# batch: gold.daily_fraud complete by 04:00, alert if max(ds) < yesterday''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The stream and the report disagreed by 0.4 percent every day and both teams defended their number",
   "why": "The stream used a 30 second watermark, so events arriving later than that were dropped from the real time aggregation. The batch job had no such limit and included them. Neither was wrong: they were computing different things, and nobody had written down which one the daily total was supposed to be.",
   "fix": "The lateness policy was made explicit, the batch job became the definition of the daily total, and the stream's drop rate is now measured and reported (0.3 percent of events) so the gap is expected rather than argued about."},
  {"what": "A restart during a deploy duplicated an hour of flagged transactions",
   "why": "The sink was a plain parquet path with append mode, so the replayed batch after the restart wrote its rows again. The checkpoint prevented re-reading the source but could not make a non transactional write idempotent.",
   "fix": "The sink moved to a transactional table with a merge on the window and card key in a foreachBatch, and the restart was tested on purpose, comparing the window totals against a batch recomputation."},
 ],
 "question": "Which number would you make the definition of the daily total, and how would you keep the other one honest?",
}]
PROJECTS = [
 {"title": "Make a slow job fast without adding a node",
  "brief": "Take a job that is slower than it should be, find the cost in the plan, and fix it by changing what the engine does rather than by adding hardware.",
  "time": "An evening.",
  "stack": "Spark or another distributed engine, a sample dataset, the engine's UI.",
  "steps": [
   {"text": "Record the baseline: runtime, bytes read, bytes shuffled, task histogram.",
    "code": r'''# before: 3h52m, 2.1 TB read, 900 GB shuffled, max task 3h40m, median 2m''',
    "lang": "bash"},
   {"text": "Read the plan and name the exchange, which is the step where data moves between machines.",
    "code": r'''df.explain()
# SortMergeJoin -> the exchange that dominates this job''',
    "lang": "python"},
   {"text": "Move the filter and the aggregate before the join, and broadcast the small side.",
    "code": r'''pre = (events.where("ds = '2026-12-20'").groupBy("product_id").sum("amount"))
agg = pre.join(broadcast(dim_product), "product_id").groupBy("category").sum("sum(amount)")''',
    "lang": "python"},
   {"text": "Write the output at a target file size, so the next reader does not inherit a new problem.",
    "code": r'''agg.repartition(1).write.option("maxRecordsPerFile", 2000000).parquet("s3://gold/agg/")''',
    "lang": "python"},
   {"text": "Prove the output did not change, which is the part everyone skips.",
    "code": r'''select count(*), sum(amount) from old.agg;   -- 1,204,331   88,201,004.12
select count(*), sum(amount) from new.agg;   -- 1,204,331   88,201,004.12''',
    "lang": "sql"},
  ],
  "done": ["A baseline with bytes and task durations", "The exchange named from the plan", "A rewritten job with a broadcast join",
           "An output at a sane file size", "A before and after fingerprint proving the numbers match"],
  "learn": "That the biggest wins come from what the plan does, not from the cluster size, and that proving the output is unchanged is half the work."},
 {"title": "A skew hunt with evidence",
  "brief": "Find skew in a real job, prove it from the task histogram, fix it, and show the new distribution.",
  "time": "A weekend.",
  "stack": "Spark, a dataset with a realistic key distribution, the Spark UI.",
  "steps": [
   {"text": "Show the skew: max task duration against the median, in one stage.",
    "code": r'''# stage 4: median 1m58s, max 3h51s, 199 of 200 tasks finished in the first 4 minutes''',
    "lang": "bash"},
   {"text": "Find the hot key with a group by, and decide what it means.",
    "code": r'''df.groupBy("user_id").count().orderBy(col("count").desc()).show(3)
# null: 38,100,000 rows. this is missing data, not a real user''',
    "lang": "python"},
   {"text": "Handle the hot key: filter the null, salt what remains, and keep the semantics identical.",
    "code": r'''clean = df.where(col("user_id").isNotNull())
salted = clean.withColumn("salt", (rand() * 8).cast("int"))
dedup = (salted.withColumn("rn", row_number().over(
          Window.partitionBy("user_id", "salt").orderBy(col("ts").desc())))
         .where("rn = 1"))''',
    "lang": "python"},
   {"text": "Verify against the unsalted result on a sample, because a salt can change the answer.",
    "code": r'''assert same_result(dedup, dedup_plain, sample_keys=1000)''',
    "lang": "python"},
   {"text": "Show the new histogram, which is the proof the fix worked.",
    "code": r'''# after: median 1m40s, max 2m10s, total 35 minutes''',
    "lang": "bash"},
  ],
  "done": ["A skew diagnosis from the histogram", "The hot key identified with a group by", "A null handled separately",
           "A salted join with verified identical output", "Before and after histograms"],
  "learn": "That skew is a data problem, not a cluster problem, and that the median against the max is the number to look at."},
 {"title": "A table that reads fast again",
  "brief": "Take a table with tens of thousands of small files, make it fast, and put a monitor in place so it stays fast.",
  "time": "A weekend.",
  "stack": "Parquet or Delta on object storage, a query engine, a scheduler for compaction.",
  "steps": [
   {"text": "Measure the damage: file count, average file size, and the time for a count and a typical aggregation.",
    "code": r'''select ds, count(*) files, avg(size)/1024/1024 avg_mb from file_meta
where table_name='events' group by 1 order by 1 desc limit 5;
-- 41,203 files, 1.2 MB average, count takes 6m12s''',
    "lang": "sql"},
   {"text": "Compact to a target file size, partitioned by what queries filter on.",
    "code": r'''create or replace table events_compact using delta partitioned by (ds) as
select * from events;
-- 240 files, 200 MB average, count takes 4s''',
    "lang": "sql"},
   {"text": "Change the writer, so the same problem is not recreated tonight.",
    "code": r'''df.repartition(4).write.option("maxRecordsPerFile", 2000000) \
  .mode("append").partitionBy("ds").parquet(path)''',
    "lang": "python"},
   {"text": "Monitor file count per partition, which is the check that catches the regression.",
    "code": r'''select table_name, ds, count(*) files from file_meta
where ds > current_date - 7 group by 1,2 having count(*) > 500;''',
    "lang": "sql"},
  ],
  "done": ["Before and after file counts and query times", "A compaction that preserves the partition layout",
           "A writer that produces target-sized files", "A file count monitor with a threshold", "A note on why the partition column was chosen"],
  "learn": "That the cost of a bad writer is paid by every future reader, and that compaction without a writer change is a fix you get to repeat."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "fundamentals", "fundamentals", "debugging",
 "fundamentals", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What processing actually costs: records, partitions, and the bill": {
  "svg": chain([
   {"t": "Read", "s": "only the columns and partitions the query needs", "f": "fails here: select star over a partitioned table reads 60 columns to use 4"},
   {"t": "Filter", "s": "pushed down to the scan, before anything moves", "f": "fails here: the filter runs after the join, so the shuffle moves everything"},
   {"t": "Exchange", "s": "rows regrouped by key across the network", "f": "fails here: an avoidable shuffle on both sides of a join that could broadcast"},
   {"t": "Compute", "s": "the transformation inside each partition", "f": "fails here: one partition holds half the data and one task does the job"},
   {"t": "Write", "s": "files at a target size, partitioned for the next read", "f": "fails here: 40,000 tiny files, so the next query spends its time listing"},
   {"t": "Measure", "s": "bytes read, bytes shuffled, max against median task", "f": "fails here: tuning by wall clock, which hides both skew and overhead"},
  ]),
  "caption": "Six stages of a distributed job, and where the cost actually accumulates.",
  "steps": steps(
   ("Read", "touches only the bytes the query needs, which is the largest single lever in a columnar format", "the columns and partitions the plan requires", "a select star over a wide table reads sixty columns to use four, and no amount of cluster size makes that cheap"),
   ("Filter", "removes rows as early as the semantics allow, so everything downstream is smaller", "a predicate applied at the scan", "a filter written after the join is still a filter, and the shuffle that runs before it moves every row at full size"),
   ("Exchange", "regroups rows by key so an aggregation or a join can be correct", "shuffle write and read, measured in bytes", "a sort merge join between a large table and a small dimension shuffles both sides, when broadcasting the dimension would move nothing"),
   ("Compute", "does the actual transformation, one task per partition", "output partitions, sized in the hundreds of megabytes", "one partition holding half the rows makes one task run for hours while the rest of the cluster sits idle, which looks like a slow cluster"),
   ("Write", "produces files the next reader can use without paying an overhead per file", "files at a target size, partitioned on the filter column", "a job that writes forty thousand small files moves its cost onto every future query, and the author never sees it"),
   ("Measure", "turns tuning into evidence rather than opinion", "bytes read, bytes shuffled, and the max against median task duration", "tuning by wall clock alone hides both skew and scheduling overhead, so the fix is applied to the wrong stage"),
  ),
 },
 "Shuffles: the operation that decides the bill": {
  "svg": chain([
   {"t": "Partitioned input", "s": "rows already spread across executors", "f": "fails here: the partitioning does not match the key the join needs"},
   {"t": "Decide", "s": "broadcast the small side, or shuffle both", "f": "fails here: the planner broadcasts a table that does not fit and the executors spill"},
   {"t": "Write to disk", "s": "shuffle files, one per reducer per mapper", "f": "fails here: too many partitions, so the files are tiny and the overhead dominates"},
   {"t": "Transfer", "s": "each reducer pulls its keys over the network", "f": "fails here: one key pulls most of the data to one reducer"},
   {"t": "Aggregate", "s": "the group by or the join completes inside each partition", "f": "fails here: the aggregation was not partial, so more rows moved than needed"},
  ]),
  "caption": "The five steps of a shuffle, and the failure at each one.",
  "steps": steps(
   ("Partitioned input", "is the starting layout, which decides whether an exchange is needed at all", "rows spread across executors, in some number of partitions", "when the write layout does not match the join key, every job that reads the table pays for a repartition it could have avoided"),
   ("Decide", "chooses between a broadcast, which moves the small side everywhere, and a shuffle, which regroups both", "a join strategy in the physical plan", "a broadcast of a table larger than the executor memory spills or fails, and the threshold that allowed it was set by guess"),
   ("Write to disk", "persists each mapper's output so reducers can fetch it, which is why a shuffle is expensive", "shuffle files on local disk", "a shuffle with thousands of partitions writes thousands of tiny files per mapper, and the IO overhead exceeds the compute"),
   ("Transfer", "moves each key's rows to the reducer that owns it", "network bytes, visible as shuffle read in the UI", "a single hot key sends a disproportionate share to one reducer, which is the skew that makes one task outlast the job"),
   ("Aggregate", "completes the operation inside each partition, ideally on fewer rows than went in", "the joined or grouped output", "without a partial aggregation before the shuffle, all the raw rows move when a tenth of them would have been enough"),
  ),
 },
}}

VIDEOS = {
 "What processing actually costs: records, partitions, and the bill": {
  "id": "z4Owc8RRApg", "title": "Apache Spark Was Hard Until I Learned These 30 Concepts!",
  "channel": "Afaque Ahmad", "length": "42:20", "views": "241,648",
  "why": "Thirty concepts in one pass, from partitions to joins to memory, which is the map of the territory this page covers. Long, and the pacing is a list rather than a narrative, so it works best as a second watch after you have hit one of these problems yourself.",
 },
 "Batch, micro-batch and streaming: the same data, a different contract": {
  "id": "1xgBQTF24mU", "title": "Stream vs Batch processing explained with examples",
  "channel": "Andreas Kretz", "length": "9:02", "views": "106,447",
  "why": "Nine minutes on the trade with concrete examples, from someone who has run both in production. The clearest short treatment of the decision this concept is about, and it does not pretend streaming is free.",
 },
 "Spark's runtime: driver, executors, partitions and lazy plans": {
  "id": "iXVIPQEGZ9Y", "title": "Apache Spark Architecture - EXPLAINED!",
  "channel": "Databricks For Professionals", "length": "1:15:10", "views": "201,360",
  "why": "The most thorough explanation of the driver, executor and partition model that I found, which is what makes the lazy plan and the task histogram readable. Over an hour, so use the sections rather than watching it whole.",
 },
 "Shuffles: the operation that decides the bill": {
  "id": "ffHboqNoW_A", "title": "Spark Basics | Shuffling",
  "channel": "Palantir Developers", "length": "5:46", "views": "24,211",
  "why": "Five minutes on what a shuffle is and why it is the expensive step, with the partition to partition picture. Short, plain, and exactly the mental model this concept needs before the tuning advice makes sense.",
 },
 "Skew: one task that never finishes": {
  "id": "9Ss-_y7njKE", "title": "Why Data Skew Will Ruin Your Spark Performance",
  "channel": "Afaque Ahmad", "length": "12:36", "views": "39,077",
  "why": "Takes skew from the symptom in the UI to the fix, including salting, which is the technique this concept leans on. The most direct treatment of the problem I found in a short video.",
 },
 "File formats: Parquet, columnar layout and predicate pushdown": {
  "id": "5NA57Pfpdr4", "title": "Parquet File Format - Explained to a 5 Year Old!",
  "channel": "Data Mozart", "length": "11:28", "views": "155,012",
  "why": "Explains the columnar layout, row groups and why the format makes scans cheap, without assuming you have read the specification. The most watched Parquet explainer here by a wide margin, and it earns it.",
 },
 "Partitioning and the small files problem": {
  "id": "fZndmQasykk", "title": "How Partitioning Works In Apache Spark?",
  "channel": "Afaque Ahmad", "length": "22:17", "views": "33,106",
  "why": "Goes through partitioning with the file layout on screen, which is the part that connects a partition count to the small files problem. Warehouse specific, and the mechanics transfer.",
 },
 "Cost and scale: what a terabyte costs, and when not to distribute": {
  "id": "lCqgsA3-HHw", "title": "How Spark Process 1 TB Data ? Complete Tutorial",
  "channel": "Deep Dives on Apache Spark", "length": "23:16", "views": "31,020",
  "why": "Walks a terabyte scale job end to end with the numbers, which is the closest thing here to the cost conversation this concept is about. A small channel, and the value is seeing the real numbers rather than a benchmark.",
 },
}
