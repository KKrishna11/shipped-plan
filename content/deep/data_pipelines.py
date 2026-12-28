# -*- coding: utf-8 -*-
"""Deep page: Data Pipelines."""

from diagrams import chain, steps

PAGE = {
 "title": "Data Pipelines",
 "standfirst": "A data pipeline is a set of jobs that move data from where it is produced to where it is used, on a schedule, without a human in the middle. The interesting part is not the movement. It is what happens on the day a job runs twice, a source arrives late, a column changes type, or a job stops and nobody notices for six days.",
 "what": {
  "plain": "A pipeline has sources, stages and a destination. A stage reads something, changes it, and writes something else: extract from an API, land raw files, clean and conform, join, aggregate, load into a warehouse or a table another team reads. Between stages there is a contract, which is a schema plus a promise about freshness and completeness. Orchestration runs the stages in dependency order, retries the ones that fail, and records what happened. The engineering is in making every stage safe to run twice, cheap to re-run for one day, and loud when the data is wrong.",
  "picture": "An e-commerce analytics team has a nightly pipeline: orders and refunds from Postgres, page views from a clickstream bucket, ad spend from three APIs, all landing in a warehouse before 07:00. For eight months it worked. Then a marketing API started returning a 500 for one account at 02:00, the job retried three times, failed, and the alert went to a shared channel nobody read. The dashboard showed yesterday's number, formatted as today's, and the growth team spent a week acting on a stale picture. The pipeline never lied. It just stopped, quietly, in a place nobody was looking.",
  "aside": "The mental model that keeps you honest: a pipeline is a production system with a contract, and its failure mode is silence. Everything here is about making the silence impossible and the rerun boring.",
 },
 "why": {
  "problem": "Every company with more than one system has data that needs to move between them, and the movement has properties that a script does not: it runs on a schedule, it must be re-runnable for a past date, it feeds other people's decisions, and it breaks in ways that look like success. Doing it by hand is a person running a notebook, which works until that person is on leave and the numbers are due.",
  "before": "Before pipelines, the warehouse was loaded by a stored procedure at midnight, or an analyst exported a CSV, or a BI tool queried the production database directly and took it down at month end. Each of those is a pipeline with no owner, no retries, no tests and no record. The modern version separates the movement from the transformation, keeps the raw data, and treats each stage as a job with a contract, which is what makes it debuggable when the number is wrong.",
  "aside": "In an interview, the questions that separate people are about reruns, late data, and how you know the pipeline is healthy. Nobody is impressed by a DAG diagram. Everybody is impressed by an answer about idempotency.",
 },
 "concepts": [
  {"name": "Stages and contracts: the shape of a pipeline",
   "body": "A pipeline is a chain of stages, and each boundary between them is a contract: a schema, a grain (one row per order, per order line, per day), a freshness promise, and a completeness promise. Landing raw data unchanged in a bronze layer, conforming it in silver, and aggregating in gold is the same idea under different names: keep the original so you can rebuild, make the cleaned version the one everything else uses, and let the business-facing layer be derived. The grain is the part people get wrong. A table that is one row per order in one job and one row per order line in the next produces double counted revenue that looks plausible, and nothing errors. Write the grain and the schema down beside the job, and check both.",
   "code": r'''# a stage declares what it reads, what it writes, and the grain of both
# bronze: raw, one row per API response page, never edited
# silver: one row per order, deduplicated by order_id, latest version wins
# gold:   one row per day per country, the number the dashboard shows

-- silver
create table silver.orders as
select order_id, customer_id, status, amount, created_at, updated_at,
       row_number() over (partition by order_id order by updated_at desc) as rn
from bronze.orders_raw
qualify rn = 1;

-- the check that catches a grain mistake
select order_id, count(*) from silver.orders group by 1 having count(*) > 1;''',
   "lang": "sql"},
  {"name": "Batch, micro-batch or streaming: choosing on purpose",
   "body": "Batch runs on a schedule and processes a period: cheap, simple, easy to rerun, and hours behind. Streaming processes each event as it arrives: minutes or seconds behind, and it brings state, ordering, late data and a much harder rerun story. Micro-batch is the middle: every few minutes, which covers most product analytics. The decision is not fashion, it is the decision the business makes with the data. A daily settlement report needs batch. A fraud decision needs streaming. A dashboard that refreshes hourly is usually fine on a 15 minute micro-batch. Choosing streaming when batch would do buys you a stateful system with exactly-once semantics to maintain, for a latency nobody asked for, and choosing batch when the decision is per event means the decision happens too late to matter.",
   "code": r'''# batch: one file per day, one job, trivially rerunnable
spark-submit jobs/orders_daily.py --date 2026-12-27

# micro-batch: every 15 minutes, watermarked, idempotent per window
(spark.readStream
  .format("kafka").option("subscribe", "orders")
  .load()
  .withWatermark("event_time", "30 minutes")
  .writeStream.format("delta").option("checkpointLocation", "/chk/orders")
  .trigger(processingTime="15 minutes")
  .start("/warehouse/orders"))

# the latency each one actually delivers, measured rather than assumed
# batch daily at 02:00: 5 hours behind at 07:00
# micro-batch 15m: p95 22 minutes behind
# streaming: p95 4 seconds behind, and a rerun needs a replay plan''',
   "lang": "python"},
  {"name": "Orchestration: dependencies, retries and backfills",
   "body": "An orchestrator does three things: it runs tasks in dependency order, it retries the ones that fail, and it records what ran, when, with which parameters. Airflow, Dagster, Prefect and the rest differ in how they express dependencies and how they treat assets, not in that core. The design decisions that matter are about the unit of work. A task should be small enough to retry without redoing an hour of work, and idempotent enough that a retry is safe. A DAG should pass the logical date explicitly, so a backfill for last Tuesday runs the same code with a different parameter rather than a different script. And retries need to be bounded with backoff, because a task that retries a failing API every second for an hour is a denial of service you are paying for.",
   "code": r'''# Airflow: the date is a parameter, not a global, so a backfill is the same code
with DAG("orders", schedule="0 2 * * *", start_date=datetime(2026, 1, 1),
         catchup=True, max_active_runs=1, default_args={"retries": 3,
         "retry_delay": timedelta(minutes=5)}) as dag:
    extract = PythonOperator(task_id="extract", python_callable=extract,
                             op_kwargs={"ds": "{{ ds }}"})
    transform = PythonOperator(task_id="transform", python_callable=transform,
                               op_kwargs={"ds": "{{ ds }}"})
    check = PythonOperator(task_id="check", python_callable=check,
                           op_kwargs={"ds": "{{ ds }}"})
    extract >> transform >> check

# the backfill is a command, not a new script
# airflow dags backfill orders -s 2026-12-01 -e 2026-12-07

# Dagster expresses the same thing as assets with partitions
# @asset(partitions_def=DailyPartitionsDefinition(start_date="2026-01-01"))
# def orders(context): return load(context.partition_key)''',
   "lang": "python"},
  {"name": "Idempotency: the only way a rerun is safe",
   "body": "A job is idempotent when running it twice for the same period leaves the same result as running it once. That single property is what makes retries, backfills, re-runs after a bug fix, and a deploy at 01:59 all safe. There are three ways to get it. Overwrite the partition: write to a date partition and replace it entirely, so a second run replaces its own output. Merge on a key: upsert by primary key with a deterministic rule for which version wins. Or deduplicate downstream with a key and a window. What does not work is insert, which is what most first pipelines do, and what produces the double counted rows nobody notices until a revenue number is wrong. The test is not a code review, it is running the job twice and comparing the checksum.",
   "code": r'''# 1. partition overwrite: the simplest and the most common
df.write.mode("overwrite").insertInto("silver.orders")   # dynamic partition overwrite

# 2. merge on a key, with a deterministic winner
MERGE INTO silver.orders t USING staged s ON t.order_id = s.order_id
WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;

# 3. dedupe downstream, when you cannot control the write
select * from (
  select *, row_number() over (partition by event_id order by ingested_at desc) rn
  from raw.events) where rn = 1;

# the proof: run it twice, compare the fingerprint
-- run 1: select count(*), sum(hash(order_id)) from silver.orders;  1204413  ...
-- run 2: the same two numbers, or the job is not idempotent''',
   "lang": "sql"},
  {"name": "Incremental loads: watermarks, lookbacks and late data",
   "body": "A full load every night is simple and stops being possible at some size. The incremental version keeps a high watermark, the maximum updated_at or id it has seen, and asks for everything after it. Two things break it. Late arriving rows, which have an updated_at before the watermark and are therefore never picked up, so the watermark needs a lookback window and the write needs to be an upsert rather than an append. And clock and timezone differences between the source and the job, which silently shift the window by hours or a day. Change data capture is the alternative: read the database's log instead of polling the table, which catches every change including deletes, at the cost of a connector and an ordering problem you have to handle.",
   "code": r'''# the watermark, with a lookback so late rows are not lost
high = spark.table("meta.watermarks").where("table='orders'").first().high
window_start = high - timedelta(hours=6)          # lookback for late updates
rows = (spark.read.jdbc(url, "orders", predicates=[...])
        .where(f"updated_at >= '{window_start}' and updated_at < now()"))
upsert(rows, key="order_id")                       # merge, not append
spark.sql(f"update meta.watermarks set high='{max_updated}' where table='orders'")

# the check that late data is actually arriving
-- select max(updated_at) - max(ingested_at) from silver.orders;  -- a negative lag
-- select count(*) from silver.orders where updated_at < watermark_used;  -- should be 0

# CDC: read the log, not the table
# debezium -> kafka topic dbserver.public.orders -> merge by order_id, order by lsn''',
   "lang": "python"},
  {"name": "Data quality checks that fail the run",
   "body": "A check that logs a warning is a check nobody reads. The useful checks are the ones that stop the pipeline before a bad number reaches a dashboard: the row count is within a band of yesterday, the primary key is unique, a required column is not null, a foreign key resolves, a distribution has not shifted beyond a threshold, and the table is not older than its promise. Freshness and volume catch more real incidents than any statistical test, because most pipeline failures are not subtle: the source returned zero rows, or half of them, or the same rows again. Run the checks as a task with a real failure, put the threshold in code with a reason, and make the alert name the table and the number.",
   "code": r'''def check_orders(spark, ds):
    rows = spark.sql(f"select count(*) c from silver.orders where ds='{ds}'").first().c
    yday = spark.sql(f"select count(*) c from silver.orders where ds=date_sub('{ds}',1)").first().c
    assert 0.7 * yday <= rows <= 1.3 * yday, f"volume {rows} vs {yday} yesterday"
    dupes = spark.sql("select order_id from silver.orders group by 1 having count(*)>1").count()
    assert dupes == 0, f"{dupes} duplicate order_id"
    nulls = spark.sql("select count(*) c from silver.orders where customer_id is null").first().c
    assert nulls == 0, f"{nulls} null customer_id"

# a declarative version, if the stack has one (dbt, Great Expectations)
# - not_null: order_id
# - unique: order_id
# - accepted_values: {field: status, values: [created, paid, refunded]}
# - freshness: {loaded_at_field: ingested_at, warn_after: {hour: 6}}''',
   "lang": "python"},
  {"name": "Schema evolution: a contract with the people downstream",
   "body": "The moment another team reads your table, its schema is a contract, and the pipeline is the thing that breaks it. The safe changes are additive: a new nullable column, a wider type, a new partition. The breaking ones are a rename, a type change that loses precision, a grain change, a dropped column, and a changed meaning under the same name. Modern table formats make additive change easy with schema evolution on write, which is exactly the setting that lets a source add a column and the job keep running. That is a feature for the bronze layer and a risk for the gold layer, because a new column in a source can silently change a select star downstream. Declare the schema at the boundary, fail on an unexpected column where it matters, and version the dataset when the meaning changes.",
   "code": r'''# additive change, allowed and cheap
ALTER TABLE silver.orders ADD COLUMN discount_code string;

# evolution on write, so a new source column does not fail the job
df.write.option("mergeSchema", "true").mode("append").saveAsTable("bronze.orders_raw")

# the contract: an explicit schema at the gold boundary, and a failure on a surprise
EXPECTED = {"order_id", "ds", "country", "revenue"}
actual = set(spark.table("gold.daily_revenue").columns)
assert actual == EXPECTED, f"schema drift: {actual ^ EXPECTED}"

# a rename is a breaking change, so it gets a new name and a deprecation window
-- create view gold.daily_revenue_v2 as select order_id as order_key, ... from gold.daily_revenue;
-- keep v1 for two sprints, publish a note, then drop it''',
   "lang": "sql"},
  {"name": "Observability: freshness, volume, lineage and the silent stop",
   "body": "A pipeline that stops is not a pipeline that errors. Most of the incidents that matter are silent: the job ran and produced zero rows, or the source changed and the join now matches nothing, or the schedule stopped firing and the table has not been touched in six days. Three monitors catch almost all of it. Freshness, the age of the newest row against a promise, per table. Volume, the row count against the same weekday last week, with a band. And run status, the count of successful runs per day per pipeline, which catches the schedule that stopped firing rather than the job that failed. Lineage is what turns a red dashboard into a diagnosis: knowing which upstream table a number comes from is the difference between a ten minute fix and a day.",
   "code": r'''-- freshness: the newest row against the promise, per table
select table_name,
       max(ingested_at) as newest,
       now() - max(ingested_at) as age
from meta.table_landing
group by 1
having age > interval '6 hours';

-- volume: today against the same weekday last week
select ds, count(*) as rows,
       lag(count(*), 7) over (order by ds) as last_week
from silver.orders group by ds order by ds desc limit 3;

-- the alert that matters: a pipeline with no successful run today
select pipeline, max(run_date) as last_success
from meta.runs where status = 'success'
group by 1 having max(run_date) < current_date;

-- and the lineage question: which upstream feeds this number
-- dbt: dbt ls --select +gold.daily_revenue --resource-type model''',
   "lang": "sql"},
 ],
 "worked": [
  {"title": "The pipeline that ran twice and doubled the revenue",
   "problem": "A daily orders job appends to a table. One night the orchestrator retried after a timeout that had actually succeeded, so the job ran twice for the same day. Revenue on the dashboard doubled for that day, and the number was in a board deck before anyone noticed.",
   "steps": [
    {"text": "Confirm the duplication and its shape, which tells you whether it is a rerun or a join fan out.",
     "code": r'''select ds, count(*) as rows, count(distinct order_id) as orders
from silver.orders group by ds order by ds desc limit 3;
-- 2026-12-27  2,408,826  1,204,413     <- exactly double
-- 2026-12-26  1,201,004  1,201,004''',
     "lang": "sql"},
    {"text": "Read the job. An append with no key is the mechanism, and the retry is only the trigger.",
     "code": r'''# the job
df.write.mode("append").insertInto("silver.orders")
# a retry of a job that already succeeded appends the same rows again''',
     "lang": "python"},
    {"text": "Make the write idempotent by key, so a rerun converges instead of accumulating.",
     "code": r'''MERGE INTO silver.orders t USING staged s ON t.order_id = s.order_id
WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;

# and for a whole partition, overwrite is simpler than merge
df.write.mode("overwrite").option("partitionOverwriteMode", "dynamic") \
  .partitionBy("ds").saveAsTable("silver.orders")''',
     "lang": "python"},
    {"text": "Prove it with the run twice test, which is the only evidence that matters.",
     "code": r'''# run for ds=2026-12-27, fingerprint, run again, fingerprint
select count(*), sum(crc32(order_id)) from silver.orders where ds='2026-12-27';
-- 1,204,413  -1883442191
-- 1,204,413  -1883442191   <- identical after the second run''',
     "lang": "sql"},
    {"text": "Add the check that would have caught it in the pipeline, before a human did.",
     "code": r'''dupes = spark.sql("select order_id from silver.orders where ds='%s' "
                   "group by 1 having count(*)>1" % ds).count()
assert dupes == 0, f"{dupes} duplicate order_id in ds={ds}"''',
     "lang": "python"}],
   "final": "A duplicate found in a count against distinct count, an append replaced by a merge, and a fingerprint test that makes the next rerun provable rather than hopeful."},
  {"title": "The dashboard that was six days stale",
   "problem": "A growth team makes a decision from a dashboard showing revenue by channel. The numbers look plausible. Someone asks why Saturday looks the same as last Saturday, and it turns out the table has not been updated in six days: the schedule stopped firing after a deployment changed the cron, and nothing failed.",
   "steps": [
    {"text": "Establish the age of the data, which is a query, not an investigation.",
     "code": r'''select max(ds) as newest, current_date - max(ds) as days_old from gold.daily_revenue;
-- 2026-12-21   6''',
     "lang": "sql"},
    {"text": "Find out whether the job failed or never ran, because the fix is different.",
     "code": r'''select run_date, status, count(*) from meta.runs
where pipeline='daily_revenue' and run_date > current_date - 10 group by 1,2 order by 1;
-- 2026-12-21  success  1
-- (nothing after that: the schedule stopped, no failure to alert on)''',
     "lang": "sql"},
    {"text": "Add a freshness check that fails loudly, tied to the promise the dashboard makes.",
     "code": r'''# promise: gold.daily_revenue is never more than 26 hours old
age_hours = spark.sql("select (unix_timestamp() - unix_timestamp(max(ds))) / 3600 h "
                      "from gold.daily_revenue").first().h
assert age_hours < 26, f"gold.daily_revenue is {age_hours:.1f}h old"''',
     "lang": "python"},
    {"text": "Add the second monitor that catches the schedule rather than the job, because they are different failures.",
     "code": r'''select pipeline, max(run_date) as last_success from meta.runs
where status='success' group by 1 having max(run_date) < current_date - 1;
# this is the query that would have fired on day two''',
     "lang": "sql"},
    {"text": "Backfill the missing days with the same code and the same parameters, which is the test of whether the pipeline was built for it.",
     "code": r'''airflow dags backfill daily_revenue -s 2026-12-22 -e 2026-12-27
# six runs, each with its own logical date, each idempotent''',
     "lang": "bash"}],
   "final": "A silent stop found in a max(ds) query, two monitors that fail loudly instead of one, and a backfill that was a command rather than a rewrite."},
  {"title": "The backfill that took down the warehouse",
   "problem": "A bug in a revenue calculation is fixed. The team backfills 90 days to correct history. The backfill runs 90 jobs at once, the warehouse queue saturates, the 06:00 dashboards fail, and the backfill itself takes eleven hours because everything competes.",
   "steps": [
    {"text": "Measure what the backfill is asking for: 90 partitions times the per job cost, against the warehouse's concurrency.",
     "code": r'''# 90 partitions, each about 4 minutes of compute, warehouse allows 8 concurrent
# 90 / 8 * 4 = 45 minutes if run at a sensible concurrency
# the run used the default, which was unbounded''',
     "lang": "bash"},
    {"text": "Throttle the backfill and give it its own queue, so it cannot starve the scheduled work.",
     "code": r'''airflow dags backfill daily_revenue -s 2026-09-28 -e 2026-12-27 \
  --max-active-runs 3 --pool backfill_pool
# the pool is separate from the default pool the nightly jobs use''',
     "lang": "bash"},
    {"text": "Make each run cheap and idempotent, so a failure at partition 60 does not mean starting over.",
     "code": r'''# each run overwrites its own partition, so a retry costs one partition
df.write.mode("overwrite").option("partitionOverwriteMode", "dynamic") \
  .partitionBy("ds").saveAsTable("gold.daily_revenue")
# and the backfill can be resumed with -s 2026-11-20''',
     "lang": "python"},
    {"text": "Verify the correction, not just the completion, because a backfill that ran is not a backfill that fixed the number.",
     "code": r'''select ds, sum(revenue) from gold.daily_revenue
where ds between '2026-09-28' and '2026-12-27' group by 1 order by 1 desc limit 3;
-- compare against the finance ledger for the same days, within 0.5 percent''',
     "lang": "sql"}],
   "final": "A backfill that ran in 50 minutes instead of eleven hours, in its own pool, resumable by partition, with the corrected number checked against the ledger."},
  {"title": "The join that quietly dropped a third of the rows",
   "problem": "A pipeline joins orders to a country lookup to attribute revenue. A new market goes live with a country code the lookup does not have. The join is an inner join, so those orders disappear. Revenue drops 8 percent, the pipeline is green, and nobody notices for two weeks.",
   "steps": [
    {"text": "Compare row counts before and after the join, which is the check nobody writes until this happens.",
     "code": r'''before = spark.sql("select count(*) c from silver.orders where ds='2026-12-20'").first().c
after = spark.sql("select count(*) c from gold.orders_country where ds='2026-12-20'").first().c
print(before, after, after / before)
# 1,204,413  1,108,060  0.92''',
     "lang": "python"},
    {"text": "Find the unmatched keys, which is a left anti join and takes ten seconds.",
     "code": r'''select o.country_code, count(*) from silver.orders o
left anti join dim.country c on o.country_code = c.code
where o.ds='2026-12-20' group by 1;
-- AE  96,353     <- a market that went live three weeks ago''',
     "lang": "sql"},
    {"text": "Change the join to keep the rows and make the missing dimension visible, rather than silently dropping them.",
     "code": r'''select o.order_id, coalesce(c.region, 'unknown') as region, o.amount
from silver.orders o
left join dim.country c on o.country_code = c.code;''',
     "lang": "sql"},
    {"text": "Add the assertion that would have caught it on day one.",
     "code": r'''unmatched = spark.sql(f"select count(*) c from silver.orders o left anti join "
                      f"dim.country c on o.country_code=c.code where o.ds='{ds}'").first().c
assert unmatched < 0.01 * before, f"{unmatched} unmatched country codes on {ds}"''',
     "lang": "python"},
    {"text": "Fix the dimension at the source, and add the new market to the dimension test so the next one fails loudly.",
     "code": r'''insert into dim.country values ('AE', 'Middle East', 'AE');
-- and a test: every code in silver.orders exists in dim.country''',
     "lang": "sql"}],
   "final": "An 8 percent drop traced to an inner join and a missing dimension row, a left join that surfaces the gap, and an assertion that fails the run instead of the number."},
 ],
 "mistakes": [
  {"title": "Appending instead of upserting",
   "wrong": r'''df.write.mode("append").insertInto("silver.orders")''',
   "right": r'''MERGE INTO silver.orders t USING staged s ON t.order_id = s.order_id
WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *;''',
   "why": "An append makes the job non idempotent: every retry, every backfill and every deploy that overlaps a schedule adds another copy of the same rows. The dashboard doubles, or triples, and the number still looks plausible enough to ship. You find it as a row count that is a multiple of the distinct key count, or as revenue that jumps on the day a retry happened. Write by partition overwrite or merge on a key, and prove it by running the job twice and comparing a fingerprint."},
  {"title": "A watermark with no lookback",
   "wrong": r'''rows = read_orders(where=f"updated_at > '{high}'")''',
   "right": r'''rows = read_orders(where=f"updated_at > '{high - timedelta(hours=6)}'")
upsert(rows)          # merge, so the overlap is harmless''',
   "why": "Rows that arrive late, because a source system was down or a batch was replayed, carry an updated_at before the watermark and are never picked up. The table then silently misses them, and no error appears anywhere. You find it as a gap between the source count and the target count that grows over months. Use a lookback window sized to the worst lateness you have seen, write with an upsert so the overlap is harmless, and monitor the ingestion lag as a number."},
  {"title": "Checks that warn instead of failing",
   "wrong": r'''if dupes > 0:
    print(f"warning: {dupes} duplicates")''',
   "right": r'''if dupes > 0:
    raise ValueError(f"{dupes} duplicate order_id in ds={ds}")''',
   "why": "A warning in a log nobody reads is the same as no check at all, and it gives the false comfort of having checked. The pipeline continues, the bad number reaches the dashboard, and the check is discovered later in a log file as evidence that someone thought about it. You find it as a table with duplicates and a log line saying there were duplicates. Make the check a failure, route the alert to a person, and keep the threshold in code with the reason it was chosen."},
  {"title": "Select star across a layer boundary",
   "wrong": r'''create table gold.daily_revenue as select * from silver.orders_country;''',
   "right": r'''create table gold.daily_revenue as
select ds, country, sum(amount) as revenue from silver.orders_country group by 1, 2;''',
   "why": "A select star makes every column of the source part of the destination's schema, so a new column upstream silently appears downstream, and a renamed or retyped column silently breaks the contract with whoever reads the table. It also means the grain is whatever the source happened to be, which is how a table that should be one row per day ends up one row per order. You find it as a gold table whose columns nobody can explain. Name the columns, state the grain, and assert the schema at the boundary."},
  {"title": "Treating the schedule as the monitor",
   "wrong": r'''# the job is scheduled, so if it broke the scheduler would tell us''',
   "right": r'''assert age_hours < 26, "gold.daily_revenue is stale"
select pipeline, max(run_date) from meta.runs where status='success'
group by 1 having max(run_date) < current_date;''',
   "why": "A scheduler tells you when a task fails. It does not tell you when the schedule stops firing, when a deployment changes the cron, when a job succeeds with zero rows, or when the table is stale for a reason upstream of the job. Those are the failures that last for days, because nothing is red. You find them by someone noticing a number that has not moved. Monitor freshness and volume per table, and count successful runs per pipeline per day, which is the check that catches silence."},
 ],
 "interview": [
  {"q": "What makes a pipeline job idempotent, and why does it matter more than anything else in the design?",
   "a": "A job is idempotent when running it twice for the same period gives the same result as running it once. It matters because every operation you will ever want to do on a pipeline is a rerun: retrying after a failure, backfilling a month after a bug fix, reprocessing a day whose source was late, redeploying while a run is in flight. If the write is an append, each of those adds rows and the number drifts upward without anything failing. The ways to get it are overwrite the partition you are responsible for, merge on a primary key with a deterministic rule for which version wins, or deduplicate downstream with a key and a window. And the test is empirical: run the job twice for the same date and compare a fingerprint of the output, not the code."},
  {"q": "A daily job succeeded but the table has no rows for yesterday. How do you find out why?",
   "a": "First establish that it really is empty and not just filtered: count rows for the partition, and check the partition column's type and timezone, because a date cast against a UTC timestamp is the most common way a filter matches nothing. Then walk upstream: did the extract return zero rows, and is that because the source was empty, the credentials expired, or the query window was wrong. Then check whether the write path targeted the partition you are reading, which catches the classic off by one on the date parameter. The fastest instrument is the run's own metadata: rows read, rows written, and the parameters, logged per task. A pipeline that logs only success is the reason this question takes a day."},
  {"q": "How do you handle late arriving data?",
   "a": "Decide how late data can be before it is no longer accepted, and write that down, because it is a product decision as much as an engineering one. Then, in the pipeline, use a watermark with a lookback window sized to that lateness, and write with an upsert rather than an append so the overlap is harmless. For streaming, use event time windows with an allowed lateness, and emit updates to already closed windows if the sink can take them. Then monitor it: track the difference between event time and ingestion time, and alert when it exceeds the promise, because the day lateness changes is the day the lookback becomes too small and rows start vanishing silently."},
  {"q": "Batch or streaming for this problem?",
   "a": "Ask what the consumer does with the number and how fast that action needs to be. If a human looks at a dashboard in the morning, daily batch is cheaper, simpler and easier to reason about. If a system reacts, such as fraud scoring or a pricing change, streaming is required, and it comes with a different set of problems: ordering, exactly once delivery, state, replay, and a much higher operational cost. Micro-batch is the honest middle for most cases, because it reuses the batch programming model and gets latency down to minutes. What I avoid is choosing streaming for freshness the business never asked for, because you pay for it forever in on call load."},
  {"q": "How do you decide between a full refresh and an incremental load?",
   "a": "Start with a full refresh, because it is trivially correct and it gives you a reference to check the incremental version against. Move to incremental when the full load no longer fits the window or the warehouse bill, and do it with a watermark plus a lookback and an upsert, and keep the ability to force a full rebuild for one partition. The trap is incremental over a source with no reliable updated_at or monotonic id, because then you are guessing at what changed. In that case change data capture from the database log is the correct answer, or a full refresh of a bounded window."},
  {"q": "What checks would you put on a table before it feeds a dashboard?",
   "a": "Freshness, against the promise the dashboard makes, in hours. Volume, against the same weekday last week, with a band, because most failures are zero rows or a fraction of them. Uniqueness of the primary key, and non null on the columns the dashboard groups by. Referential integrity for every join, as an anti join count, because that is where rows silently disappear. A distribution check on the main measure, with a threshold that catches a currency change or a units change. And a row count comparison before and after the transformation, so a filter or a join that drops a third of the rows fails the run rather than the number."},
  {"q": "A source team adds a column and renames another. What happens in your pipeline and what should have happened?",
   "a": "If the job writes with schema evolution on and reads with select star, the new column appears downstream and the rename breaks the job with a missing column error, or worse, a null filled column that keeps running. What should have happened is that the boundary had a declared schema and the pipeline failed on an unexpected change, loudly, at the landing stage, before the change reached anything a consumer reads. Additive changes should be allowed at bronze, where you keep the raw data, and controlled at gold, where the schema is a contract. Renames need a deprecation window: add the new name, keep both, tell the consumers, then remove the old one."},
  {"q": "How do you know a pipeline is healthy without looking at it?",
   "a": "Three monitors per pipeline, all queryable. Freshness: the age of the newest row per table against the promise. Volume: today's row count against the same weekday last week, with a band that reflects real seasonality. Run status: the number of successful runs per day, which catches the schedule that stopped firing rather than the job that failed. Add lineage so an alert names the upstream table, and a run manifest so you can answer what code and what parameters produced this number. The design goal is that every question about the number is answered by a query rather than by a person remembering."},
  {"q": "A backfill for 90 days is needed. Walk me through it.",
   "a": "First check that the code can run for an arbitrary date, which means the date is a parameter rather than a global and the write is idempotent for that date. Then estimate the cost: partitions times per partition compute, against the warehouse concurrency, and pick a concurrency that leaves room for the scheduled work, in a separate pool or queue. Run it in ascending date order if the tables depend on each other, and make it resumable by partition so a failure at day 60 costs one partition. Then verify the correction against an independent source, because a backfill that completed is not a backfill that fixed the number. And tell the consumers before it lands, since the dashboard will move."},
  {"q": "Design the data platform for a company with twelve source systems and thirty analysts.",
   "a": "Land everything raw and immutable first, in a lake or a bronze layer, with one loader per source and its own watermark, so the raw record of what arrived is never edited and anything downstream can be rebuilt. Then conform into a silver layer with a stated grain per entity, deduplicated and typed, where the joins and the business keys live. Then a gold layer of aggregated tables, one per decision, with the grain and the freshness promise in the table's metadata. Orchestrate the layers with a scheduler that passes the logical date and records every run, transform with a tool that supports tests and lineage, and put the contracts between layers in code: schema, grain, freshness, volume band. Access control at the layer boundary, cost controls on the warehouse, and one person accountable for the freshness of each gold table."},
 ],
 "practice": [
  {"task": "Build an idempotent incremental pipeline over a public API: pick a source with a timestamp or a cursor, land raw responses, and write a table that a second run does not change.",
   "good": "A raw landing area that keeps every response with its fetch time and the request parameters, so you can prove what the source said. A watermark stored in a small metadata table, read at the start and updated in the same transaction as the data write. A write that is a merge on a natural key, or a partition overwrite for the day. And the evidence: a fingerprint query run twice for the same window returning identical numbers, plus a deliberate re-run of yesterday showing no change in row count."},
  {"task": "Take a pipeline with an append write and make it safe to rerun, then backfill a month and show the corrected numbers.",
   "good": "A duplicate count that quantifies the damage first, so you know what the backfill has to fix. An append replaced by a merge or a dynamic partition overwrite, with the key and the tie break rule stated. A backfill run in ascending date order with a bounded concurrency and a resumable start date. And a verification that compares the corrected daily totals against an independent source for three days, not just a completion message."},
  {"task": "Add monitoring to a pipeline so that a silent stop is caught within a day, and prove it by breaking it on purpose.",
   "good": "Three checks that fail loudly rather than log: freshness against a stated promise in hours, volume against the same weekday last week with a band, and a count of successful runs per pipeline per day. Each alert naming the table, the number and the threshold. And the proof: disable the schedule, or point the source at an empty response, and show the alert firing within the promised window rather than the next time a human looked."},
 ],
 "next": [
  ["Apache Airflow documentation: DAGs, backfills and the logical date", "https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html"],
  ["dbt documentation: models, tests, sources and freshness", "https://docs.getdbt.com/docs/build/data-tests"],
  ["Delta Lake: schema evolution, merge and time travel", "https://docs.delta.io/latest/delta-update.html"],
  ["Great Expectations: expectations, checkpoints and data docs", "https://docs.greatexpectations.io/docs/"],
 ],
}
COMPANY = [{
 "title": "Nightly analytics pipeline for an e-commerce team",
 "context": "A D2C brand with about 40,000 orders a month runs a nightly pipeline from Postgres and a clickstream bucket into a warehouse. Four people read the dashboard every morning, and the numbers feed a weekly trading meeting. The pipeline was built by an analyst in SQL and a cron job, and it worked until the order volume doubled and the job started finishing at 09:40 instead of 05:30.",
 "flow": [
  {"step": "Land the source unchanged first, with the fetch parameters recorded, so a rerun can be proven to have read the same window",
   "code": r'''# bronze: one row per source row per load, plus what the load asked for
df = extract_orders(since=watermark, until=now)
df = df.withColumn("_loaded_at", current_timestamp()) \
       .withColumn("_window", lit(f"{watermark}..{now}"))
df.write.mode("append").saveAsTable("bronze.orders")''',
   "lang": "python"},
  {"step": "Conform into one row per order in silver, deduplicated by the latest update, with the grain written beside the model",
   "code": r'''create or replace table silver.orders as
select * from (
  select *, row_number() over (partition by order_id order by updated_at desc) rn
  from bronze.orders) where rn = 1;
-- grain: one row per order_id. the dashboard joins on this and nothing else''',
   "lang": "sql"},
  {"step": "The nightly job takes the logical date as a parameter and overwrites its own partition, so a rerun for last Tuesday is the same code",
   "code": r'''ds = "{{ ds }}"          # from the orchestrator, never now()
spark.sql(f"delete from gold.daily_revenue where ds = '{ds}'")
gold_daily = spark.sql(f"""
  select '{ds}' as ds, country, sum(amount) as revenue, count(*) as orders
  from silver.orders where to_date(created_at) = '{ds}' group by 1, 2""")
gold_daily.write.mode("append").saveAsTable("gold.daily_revenue")''',
   "lang": "python"},
  {"step": "Quality gates run as a task that fails the run, before the gold table is published",
   "code": r'''rows = spark.table("gold.daily_revenue").where(f"ds='{ds}'").count()
assert rows > 0, f"no gold rows for {ds}"
unmatched = spark.sql(f"""select count(*) c from silver.orders o
  left anti join dim.country c on o.country_code=c.code
  where to_date(o.created_at)='{ds}'""").first().c
assert unmatched < 0.01 * spark.table("silver.orders").count(), f"{unmatched} unmatched"''',
   "lang": "python"},
  {"step": "The 04:00 job stopped fitting its window, so the transform moves to incremental with a two day lookback and the backfill becomes a command",
   "code": r'''# before: full rebuild of 400 days, 4h10m
# after: two day lookback, 12 minutes
for ds in last_n_days(2):
    rebuild_partition(ds)
# airflow dags backfill trading_revenue -s 2026-11-01 -e 2026-11-30 --max-active-runs 2''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The dashboard showed a 12 percent revenue jump that did not exist",
   "why": "The nightly job retried after a warehouse timeout that had actually committed, and because the write was an append, the day's rows landed twice. The pipeline was green, the retry was invisible, and the jump was plausible enough that it was in a trading meeting before anyone checked.",
   "fix": "The write became a delete and insert for the logical date, which makes the retry converge, and a uniqueness assertion on (ds, country) runs as a task before the gold table is published. A fingerprint query run twice for the same date is now part of the deploy checklist."},
  {"what": "Two days of orders were missing from the weekly number and no alert fired",
   "why": "The marketing API the job reads returned a 200 with an empty list for one account after a token expired in a way that still authenticated. The extract succeeded, the join produced rows for the other accounts, and the total was 6 percent low, which is inside the noise the team was used to.",
   "fix": "A per source row count check against the same weekday last week, failing the run rather than warning, and a freshness check per source table so an empty response shows up as a missing source rather than a slightly low total."},
 ],
 "question": "How would you decide whether to fix this with a better schedule or with an incremental design, and what would you measure first to make that call?",
}, {
 "title": "Postgres to warehouse change data capture for a payments company",
 "context": "A payments company needs its operational Postgres tables in a warehouse within minutes, for support tooling and for a risk model that scores transactions after the fact. The tables are updated constantly, deletes matter because a reversed transaction must disappear from the support view, and the schema changes about twice a month as the product ships.",
 "flow": [
  {"step": "Read the write ahead log rather than polling the tables, so deletes and intermediate updates are visible",
   "code": r'''# debezium on the postgres connector, one topic per table
{"connector.class": "io.debezium.connector.postgresql.PostgresConnector",
 "plugin.name": "pgoutput",
 "table.include.list": "public.transactions,public.refunds",
 "topic.prefix": "payments"}
# messages carry op: c/u/d, the before and after images, and the lsn''',
   "lang": "json"},
  {"step": "Merge on the primary key, ordered by log sequence number, so a replayed or out of order event cannot overwrite a newer state",
   "code": r'''MERGE INTO silver.transactions t
USING (select *, row_number() over (partition by transaction_id order by lsn desc) rn
       from staged_transactions) s
ON t.transaction_id = s.transaction_id AND s.rn = 1
WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE SET *
WHEN MATCHED AND s.op = 'd' THEN DELETE
WHEN NOT MATCHED AND s.op <> 'd' THEN INSERT *;''',
   "lang": "sql"},
  {"step": "Make deletes explicit, because a support view that still shows a reversed payment is a wrong answer with a person attached",
   "code": r'''-- soft delete keeps the audit trail and the support view filters on it
select transaction_id, status, is_deleted from silver.transactions where not is_deleted;
-- hard delete only where the source really removed the row, and never silently''',
   "lang": "sql"},
  {"step": "Treat a source schema change as an expected event: land it, evolve bronze, and fail the gold contract",
   "code": r'''df.write.option("mergeSchema", "true").mode("append").saveAsTable("bronze.transactions")
# and at the gold boundary, an explicit column list, so an added column cannot
# change a consumer's table without a decision
assert set(spark.table("gold.support_view").columns) == EXPECTED_GOLD''',
   "lang": "python"},
  {"step": "Measure the lag as a number and alert on it, because a connector that silently stops is the failure mode that matters",
   "code": r'''-- lag between the event time in the source and the landing time
select max(now() - event_ts) as lag, count(*) as pending
from bronze.transactions where ingested_at > now() - interval '15 minutes';
-- alert above 5 minutes; the connector heartbeat is the second check''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "A refunded transaction stayed visible in the support tool for three weeks",
   "why": "The pipeline was an append only copy of inserts and updates. Deletes in the source, which the application implemented as a status change plus a hard delete in one table, never reached the warehouse, so the support view kept a row that the source no longer had.",
   "fix": "Change data capture replaced the polling extract, so the delete arrived as an event with an op code, and the merge handles it explicitly. A daily reconciliation query compares source and warehouse row counts per table and fails when they diverge by more than a threshold."},
  {"what": "The risk model scored on stale data for a morning after a product release",
   "why": "A new column was added to the transactions table, the connector's schema history was not refreshed, and the decoder failed on the unknown column. The connector retried, the topic backed up, and the warehouse table looked fine because it was six hours behind and nobody was watching lag.",
   "fix": "A lag alert on the landing table with a five minute threshold, a connector heartbeat check, and a schema change procedure that restarts the connector with the new schema as part of the release rather than after it."},
 ],
 "question": "If you had to choose between exactly once delivery and simple at least once delivery with an idempotent merge, which would you pick here and why?",
}]
PROJECTS = [
 {"title": "An idempotent incremental loader for a public API",
  "brief": "Pick a public API with a timestamp or a cursor (a weather archive, a crypto price history, a job board), and build a loader that runs every fifteen minutes, never duplicates a row, and can be re-run for any past window.",
  "time": "A weekend, about six hours.",
  "stack": "Python, requests, DuckDB or Postgres, cron or a small scheduler, pytest.",
  "steps": [
   {"text": "Land the raw responses with the request parameters and the fetch time, so the raw record proves what the source said.",
    "code": r'''def land(session, since, until, out="raw"):
    r = session.get(URL, params={"from": since, "to": until}, timeout=30)
    r.raise_for_status()
    body = r.json()
    path = f"{out}/{since:%Y%m%dT%H%M}_{until:%Y%m%dT%H%M}.json"
    json.dump({"params": {"from": since, "to": until}, "body": body}, open(path, "w"))''',
    "lang": "python"},
   {"text": "Keep the watermark in a metadata table, read it at the start, and update it only after the data write commits.",
    "code": r'''high = db.execute("select high from meta.watermarks where name='prices'").fetchone()[0]
since = high - timedelta(hours=2)      # lookback for late rows
rows = fetch(since, datetime.utcnow())
upsert(rows)                            # merge on (symbol, ts)
db.execute("update meta.watermarks set high=? where name='prices'", [max_ts])''',
    "lang": "python"},
   {"text": "Write with a merge on the natural key, so a rerun of the same window changes nothing.",
    "code": r'''MERGE INTO prices t USING staged s ON t.symbol = s.symbol AND t.ts = s.ts
WHEN MATCHED THEN UPDATE SET price = s.price
WHEN NOT MATCHED THEN INSERT *;''',
    "lang": "sql"},
   {"text": "Add three checks that fail: no duplicate keys, no gap larger than the interval, and a row count within a band of the previous run.",
    "code": r'''def checks(db):
    dupes = db.execute("select count(*) from (select symbol, ts from prices "
                       "group by 1,2 having count(*)>1)").fetchone()[0]
    assert dupes == 0, dupes
    gaps = db.execute("select count(*) from (select ts, lag(ts) over "
                      "(partition by symbol order by ts) prev from prices) "
                      "where ts - prev > interval '20 minutes'").fetchone()[0]
    assert gaps == 0, gaps''',
    "lang": "python"},
   {"text": "Prove idempotency with a test that runs the loader twice and compares a fingerprint, which is the whole point of the project.",
    "code": r'''def fingerprint(db):
    return db.execute("select count(*), sum(hash(symbol || ts::text || price::text)) "
                      "from prices").fetchone()
before = fingerprint(db); run_loader(); run_loader()
assert fingerprint(db) == before''',
    "lang": "python"},
  ],
  "done": ["A loader that runs on a schedule", "A watermark table and a two hour lookback", "A merge on the natural key",
           "Three failing checks", "A run twice test in CI", "A short README with the grain and the freshness promise"],
  "learn": "That idempotency is a property of the write, not of the scheduler, and that the run twice test is the only thing that proves it."},
 {"title": "A backfill you can interrupt and resume",
  "brief": "Take a pipeline with 90 days of history and make a backfill that runs at a bounded concurrency, in date order, resumable from any point, and verifiable against an independent total.",
  "time": "Two evenings.",
  "stack": "Python, Airflow or a simple loop with a state table, Postgres or DuckDB, pytest.",
  "steps": [
   {"text": "Make the date a parameter everywhere, so one function serves the nightly run and the backfill.",
    "code": r'''def rebuild(ds: str):
    spark.sql(f"delete from gold.daily where ds = '{ds}'")
    spark.sql(f"insert into gold.daily select '{ds}', ... from silver where ds='{ds}'")''',
    "lang": "python"},
   {"text": "Record progress per partition in a state table, so a crash resumes rather than restarts.",
    "code": r'''CREATE TABLE meta.backfill (run_id text, ds date, status text, finished_at timestamp);
-- claim the next pending date, run it, mark it done, repeat''',
    "lang": "sql"},
   {"text": "Bound the concurrency and put the backfill in its own queue, so the nightly job still lands on time.",
    "code": r'''airflow dags backfill gold_daily -s 2026-09-28 -e 2026-12-27 \
  --max-active-runs 3 --pool backfill_pool''',
    "lang": "bash"},
   {"text": "Verify against an independent total, because a completed backfill is not a corrected number.",
    "code": r'''-- the ledger total for the same window, within 0.5 percent
select sum(revenue) from gold.daily where ds between '2026-09-28' and '2026-12-27';
select sum(amount) from finance.ledger where day between '2026-09-28' and '2026-12-27';''',
    "lang": "sql"},
   {"text": "Measure the run, so the next backfill has an estimate rather than a guess.",
    "code": r'''# 90 partitions, 3 concurrent, 4 min each -> 2h05m wall clock
# recorded in the run manifest, with the warehouse cost per partition''',
    "lang": "bash"},
  ],
  "done": ["A parameterised rebuild function", "A state table and a resume path", "A bounded concurrency run",
           "A ledger reconciliation query", "A timing and cost note for the next one"],
  "learn": "That the hard part of a backfill is not the compute, it is leaving room for the scheduled work and knowing when the number is actually fixed."},
 {"title": "A freshness and volume monitor for a small warehouse",
  "brief": "Build a monitor that watches every table in a warehouse, reports freshness and volume against a promise, and alerts on a silent stop. Prove it by breaking the pipeline on purpose.",
  "time": "A weekend.",
  "stack": "Python, DuckDB or Postgres, a scheduler, a Slack webhook or email.",
  "steps": [
   {"text": "Declare the promise per table in a config, so the monitor has something to compare against.",
    "code": r'''tables = {
  "gold.daily_revenue": {"ts": "ds", "max_age_hours": 26, "band": 0.3},
  "silver.orders":      {"ts": "updated_at", "max_age_hours": 2, "band": 0.3},
}''',
    "lang": "python"},
   {"text": "Query freshness and volume in one pass per table, and compare against the same weekday last week.",
    "code": r'''select max(ds) as newest,
       current_date - max(ds) as days_old,
       count(*) filter (where ds = current_date - 1) as yday,
       count(*) filter (where ds = current_date - 8) as last_week_same_day
from gold.daily_revenue;''',
    "lang": "sql"},
   {"text": "Add the check that catches a schedule that stopped firing, which is a different query from the freshness one.",
    "code": r'''select pipeline, max(run_date) as last_success from meta.runs
where status='success' group by 1 having max(run_date) < current_date - 1;''',
    "lang": "sql"},
   {"text": "Send one alert that names the table, the number and the threshold, and deduplicate so a broken table does not page every five minutes.",
    "code": r'''msg = f"{table}: freshness {age_h:.1f}h > {max_age_h}h (newest {newest})"
if not already_alerted(table, date.today()):
    notify(msg)''',
    "lang": "python"},
   {"text": "Break it on purpose and show the alert, which is the only evidence that the monitor works.",
    "code": r'''# disable the schedule for one day, or point the source at an empty fixture
# expected: a freshness alert within the promise window, not the next morning''',
    "lang": "bash"},
  ],
  "done": ["A config of promises per table", "A freshness query and a volume query", "A missed run check",
           "One deduplicated alert", "A screenshot of the alert firing on a deliberately broken pipeline"],
  "learn": "That silence is the failure mode worth engineering against, and that a monitor you have never seen fire is a monitor you do not know works."},
]
INTERVIEW_KINDS = [
 "fundamentals", "debugging", "practical", "system design", "practical",
 "debugging", "practical", "practical", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Stages and contracts: the shape of a pipeline": {
  "svg": chain([
   {"t": "Sources", "s": "an operational database, an API, a clickstream bucket", "f": "fails here: the source is polled with a timestamp column that the application updates in a different timezone"},
   {"t": "Land raw", "s": "the response kept unchanged, with its parameters and fetch time", "f": "fails here: the raw layer is overwritten, so nothing can be rebuilt after a transform bug"},
   {"t": "Conform", "s": "typed, deduplicated, one stated grain per entity", "f": "fails here: the grain changes between jobs and revenue is counted twice, plausibly"},
   {"t": "Aggregate", "s": "one table per decision, at the grain the decision uses", "f": "fails here: a select star makes every upstream column part of a consumer's contract"},
   {"t": "Publish", "s": "a table with a freshness promise attached to it", "f": "fails here: the promise exists in a wiki and nothing checks it"},
   {"t": "Monitor", "s": "freshness, volume and run status, per table and per pipeline", "f": "fails here: a schedule that stops firing produces no failure to alert on"},
  ]),
  "caption": "Six stages, and the failure at each boundary that a contract is supposed to prevent.",
  "steps": steps(
   ("Sources", "own the data and the change semantics, which is why the loader must match their clock and their delete behaviour", "a table, an endpoint or an object prefix, plus a way to see what changed", "a polling extract against an updated_at that is written in local time while the job compares in UTC loses or repeats hours of rows, and the count still looks plausible"),
   ("Land raw", "keeps an immutable record of what the source actually said, so any later layer can be rebuilt", "files or a bronze table with the request parameters and the fetch time", "an extract that writes over yesterday's file leaves no way to tell whether a wrong number came from the source or the transform"),
   ("Conform", "makes one clean version of each entity with a stated grain, and is where the business keys and joins live", "a silver table, one row per entity, deduplicated by the latest version", "a grain that is one row per order in one model and one row per line in the next doubles the revenue, and nothing errors because both are valid SQL"),
   ("Aggregate", "produces the number a specific decision needs, at the grain that decision uses", "a gold table with named columns and a defined grain", "a select star turns every upstream column into a contract the consumer never agreed to, so a rename upstream breaks a dashboard downstream"),
   ("Publish", "attaches a promise to the table: how fresh, how complete, what it contains", "a table plus metadata a consumer can read", "a freshness promise written in a wiki and checked by nobody is discovered to be false in a meeting, not in a monitor"),
   ("Monitor", "turns the promise into a query that fails, so a silent stop becomes an alert", "freshness, volume and run status per table, with thresholds in code", "monitoring only job failures misses the schedule that stopped firing and the job that succeeded with zero rows, which are the two outages that last days"),
  ),
 },
 "Idempotency: the only way a rerun is safe": {
  "svg": chain([
   {"t": "Same logical date", "s": "the run's date is a parameter, not now()", "f": "fails here: the job reads now() and a backfill silently writes today's rows"},
   {"t": "Read a window", "s": "watermark minus a lookback, so late rows are included", "f": "fails here: no lookback, so rows that arrived late are never read"},
   {"t": "Replace or merge", "s": "overwrite the partition, or merge on the key with a tie break", "f": "fails here: an append makes every retry and backfill add another copy"},
   {"t": "Commit the watermark", "s": "after the data write, in the same transaction", "f": "fails here: the watermark moves before the write, and a crash loses the window"},
   {"t": "Run twice", "s": "the same fingerprint, the same rows", "f": "fails here: no test, so the property is assumed rather than proven"},
  ]),
  "caption": "Five steps that make a rerun boring, and where each one fails.",
  "steps": steps(
   ("Same logical date", "makes the run addressable, so any past day can be rebuilt with the same code", "a date parameter passed from the orchestrator", "a job that reads now() inside the transform cannot be backfilled, and a rerun of yesterday quietly writes today"),
   ("Read a window", "bounds the work to the period being rebuilt, plus enough lookback to catch late arrivals", "a where clause on the event time, with an explicit lookback", "a window with no lookback silently misses rows whose updated_at is older than the watermark, and the gap grows over months"),
   ("Replace or merge", "makes the write converge, so a second run produces the same state rather than more of it", "a partition overwrite, or a merge on the natural key", "an append is the default in most tutorials and it is the single most common cause of doubled numbers in a warehouse"),
   ("Commit the watermark", "records how far the pipeline has read, only once the data is durable", "one row in a metadata table, updated in the same transaction", "a watermark advanced before the write means a crash loses a window permanently, and no retry will look for it again"),
   ("Run twice", "proves the property instead of assuming it, and catches the write path that only looks idempotent", "a fingerprint of row count and a hash, compared across two runs", "without the test, idempotency is a claim in a design document, and the first evidence otherwise is a wrong number in a meeting"),
  ),
 },
}}

VIDEOS = {
 "Stages and contracts: the shape of a pipeline": {
  "id": "OLXkGB7krGo", "title": "Code along - build an ELT Pipeline in 1 Hour (dbt, Snowflake, Airflow)",
  "channel": "jayzern", "length": "36:34", "views": "486,447",
  "why": "A full ELT build with the three tools this page keeps naming, in one sitting, so the stages and the contracts between them are visible as code rather than as a diagram. The most watched video on this list for a reason: it is the shape of the job end to end.",
 },
 "Batch, micro-batch or streaming: choosing on purpose": {
  "id": "eOhAzjf__iQ", "title": "Designing ETL Pipelines with Structured Streaming and Delta Lake - How to Architect Things Right",
  "channel": "Databricks", "length": "38:27", "views": "34,320",
  "why": "The vendor's own walk through streaming ingestion into Delta, which is the most concrete treatment here of what changes when you leave batch: checkpoints, exactly once writes, and the cost of the guarantee.",
 },
 "Orchestration: dependencies, retries and backfills": {
  "id": "72bu7fBWX7o", "title": "Airflow Vs. Dagster: The Full Breakdown!",
  "channel": "The Data and AI Guy", "length": "14:51", "views": "14,636",
  "why": "A comparison that gets past the feature table to the difference that matters for this concept: tasks versus assets, and what each makes easy when a run has to be retried or backfilled. Short enough to watch before you pick one.",
 },
 "Idempotency: the only way a rerun is safe": {
  "id": "xTvfcb7PZFg", "title": "Idempotency - The #1 Concept Every Data Engineer Needs to Know | Essentials of D.E | Video #1",
  "channel": "Manjinder Brar", "length": "14:24", "views": "3,833",
  "why": "The only video here that is about idempotency on its own rather than as a side effect of a tool, with the rerun scenarios worked through. A small channel with under four thousand views, and the clearest short treatment of the property this page is built around.",
 },
 "Incremental loads: watermarks, lookbacks and late data": {
  "id": "emQM9gYh0Io", "title": "Data Modeling - Slowly Changing Dimensions and Idempotency - Day 2 Lecture - DataExpert.io Boot Camp",
  "channel": "DataExpert", "length": "40:26", "views": "58,907",
  "why": "A boot camp lecture that treats slowly changing dimensions and idempotency together, which is the right pairing: the SCD question is exactly what happens when a row you already loaded changes after you loaded it. Long, and the modelling section is the part to keep.",
 },
 "Data quality checks that fail the run": {
  "id": "9iN6iw7Lamo", "title": "Building a robust data pipeline with dbt, Airflow, and Great Expectations",
  "channel": "dbt Labs", "length": "20:30", "views": "38,927",
  "why": "A pipeline built with the checks wired in as tasks rather than added afterwards, which is the point of this concept: a check that does not fail the run is decoration. Shows dbt tests and Great Expectations in the same DAG.",
 },
 "Schema evolution: a contract with the people downstream": {
  "id": "NOYL0yRoUeo", "title": "67. Databricks | Pypark | Delta: Schema Evolution - MergeSchema",
  "channel": "Raja's Data Engineering", "length": "7:53", "views": "29,340",
  "why": "A short demo of mergeSchema on Delta, which is the mechanism behind the additive change this concept allows at the raw layer. Shows what the setting actually does to the table, which is more useful than the documentation sentence about it.",
 },
 "Observability: freshness, volume, lineage and the silent stop": {
  "id": "opR44Tu9p1I", "title": "Design Patterns for Data Pipelines - Lisa Dusseault (PyBay 2023)",
  "channel": "SF Python", "length": "41:29", "views": "6,177",
  "why": "A conference talk about the failure modes of pipelines and the patterns that absorb them, from someone who has run them at scale. The closest thing here to the silent stop this concept is about. A small channel, and a talk rather than a tutorial, so it rewards a notebook more than a follow along.",
 },
}
