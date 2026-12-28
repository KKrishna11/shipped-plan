# -*- coding: utf-8 -*-
"""Deep page: ETL."""

from diagrams import chain, steps

PAGE = {
 "title": "ETL",
 "standfirst": "Extract, transform, load is three words for one promise: the data in the warehouse will match the systems it came from, by a time you can name. The letters have not changed in thirty years. What changed is where the T happens, and every argument about modern data stacks is really an argument about that.",
 "what": {
  "plain": "ETL is a pipeline in three stages. Extract reads from sources: database tables, APIs, files, event streams. Transform cleans and conforms: types, keys, currency, deduplication, business rules, joins to reference data. Load writes the result to a target: a warehouse table, a dimension, a fact. The variant called ELT does the transform after loading, inside the warehouse, using its compute. Both are the same promise with different failure modes. ETL keeps bad data out of the warehouse and makes the transform a separate system to operate. ELT keeps the raw data and makes the transform a query, which is cheaper to change and easier to audit.",
  "picture": "An insurer runs a nightly ETL job that loads claims from three policy administration systems into a warehouse. The transform runs on a dedicated server, in a tool nobody under thirty has used, and takes four hours. One of the sources adds a column, the transform's mapping does not know it, and the job drops the column silently. Six weeks later an actuary asks why a claim category is always null. The data was never wrong in a way that failed. It was wrong in a way that fit.",
  "aside": "The mental model that makes the rest of this page simple: ETL is a contract with a schedule, and every stage has two jobs, move the data and prove it arrived. The proof is the part that gets skipped.",
 },
 "why": {
  "problem": "Companies do not have one system. They have a policy administration system, a billing system, a CRM, three spreadsheets finance maintains, and an acquisition's database. Decisions need all of it in one place, joined on keys that do not match, at a grain that nobody agrees on. ETL exists because that joining has to happen somewhere, on a schedule, repeatably, and it has to be defensible when a number is questioned.",
  "before": "Before ETL, the warehouse was loaded by hand: an export, a script, a person who knew which order to run things in. Reporting took a week and nobody could rebuild last quarter. The first ETL tools moved that into a server with a scheduler and a mapping interface, which made it repeatable and made it a black box at the same time. The modern argument is about which half of that trade to keep.",
  "aside": "In an interview, the questions that matter are about the load: how you make it idempotent, how you handle a delete, how you know the row count is right. Anyone can describe extract and transform. The load is where the interview is won.",
 },
 "concepts": [
  {"name": "ETL and ELT: the T moved, the contract did not",
   "body": "ETL transforms before loading, on separate hardware, so the warehouse only ever receives conformed data. ELT loads raw first and transforms inside the warehouse with SQL, so the raw record is kept and the transform is a query you can change and rerun. The trade is not about modernity. ETL gives you a smaller warehouse and a stricter gate, at the cost of a second system to operate and a transform that is hard to inspect. ELT gives you cheap iteration and a rebuildable history, at the cost of warehouse compute and the discipline of keeping raw and modelled layers apart. Most teams that say ELT still have a transformation step that must not run on raw data, so the honest description is a hybrid with the boundary drawn somewhere specific.",
   "code": r'''-- ETL: the transform happens before the load, in the tool
-- source -> mapping (rename, cast, lookup) -> target table
insert into dw.claim
select c.claim_id, cast(c.amount as decimal(12,2)), p.region
from staging.claim c join staging.policy p on c.policy_id = p.policy_id;

-- ELT: raw lands first, the transform is a query with a known input
create or replace table silver.claim as
select claim_id, cast(amount as decimal(12,2)) as amount, policy_id
from bronze.claim_raw
qualify row_number() over (partition by claim_id order by ingested_at desc) = 1;

-- the boundary is the decision. write down which one you chose and why.''',
   "lang": "sql"},
  {"name": "Extract: full, incremental and change data capture",
   "body": "A full extract reads everything, every time. It is correct, simple and stops being possible at some size. An incremental extract reads what changed, using an updated_at column, a monotonically increasing id, or a watermark the job maintains. It is cheap and it silently misses rows whose changes carry an old timestamp, so it needs a lookback window and an upsert rather than an append. Change data capture reads the database's log, which sees every change including deletes and the intermediate states that a timestamp column overwrites. It is the only extract that catches deletes reliably, and it costs a connector, a topic, and an ordering problem you now own. Choose per source, and write down which one and why, because the answer changes when the source team changes their schema.",
   "code": r'''# incremental extract with a watermark and a lookback
high = meta.watermark("claims")            # max(updated_at) from the last run
since = high - timedelta(hours=6)          # late updates are not lost
rows = pg_read("claims", where=f"updated_at >= '{since}'")
upsert(rows, key="claim_id")               # merge, never append

# the check that the extract caught up
select max(updated_at) as newest, now() - max(updated_at) as lag from bronze.claims;

# CDC, for the source that deletes
# postgres logical replication -> kafka topic -> merge ordered by lsn
-- the delete arrives as an event, and the target has to handle it explicitly''',
   "lang": "python"},
  {"name": "Transform: the staging area, the grain and the business rules",
   "body": "The transform is where the business rules live, which is why it is the part that gets argued about and the part that nobody documents. Three things make it reviewable. A staging area where each source lands in its own shape, unchanged, so a rule can be traced to an input. A stated grain per target table, because a transform that changes the grain halfway through produces double counted numbers that look plausible. And business rules as named, tested expressions rather than inline case statements, so the definition of an active policy exists once and can be pointed at in a meeting. The failure mode is a transform that is correct on the day it is written and wrong a year later, because a rule changed in a meeting and the code did not.",
   "code": r'''-- staging keeps the source shape; the model states the grain and the rules
with staged as (
  select * from bronze.claim_raw
  where ingested_at > current_date - 3
),
deduped as (
  select *, row_number() over (partition by claim_id order by ingested_at desc) rn
  from staged
),
policies as (
  select policy_id, status, start_date, end_date,
         (status = 'A' and (end_date is null or end_date > current_date)) as is_active
  from silver.policy
)
select d.claim_id, d.policy_id, d.amount, p.is_active
from deduped d left join policies p using (policy_id)
where d.rn = 1;        -- grain: one row per claim_id''',
   "lang": "sql"},
  {"name": "Load: inserts, upserts and slowly changing dimensions",
   "body": "The load is where correctness is decided, and it is the stage people think about least. An insert makes the job non idempotent: every retry and every rerun adds rows. An upsert on the natural key converges, and needs a rule for which version wins, usually the latest updated_at with a tie break on ingestion order. A slowly changing dimension is the same problem with history: type 1 overwrites the attribute, type 2 closes the old row and inserts a new one with validity dates, type 3 keeps a previous value in a column. The choice is a business question, because it decides whether a report for last month uses last month's region or today's. Whatever you choose, the load must handle the delete, or the warehouse keeps a row the source removed.",
   "code": r'''-- type 1: the attribute is overwritten, no history
update dim.customer set region = s.region from staged s
where dim.customer.customer_id = s.customer_id;

-- type 2: close the old row, insert the new one, keep the dates
update dim.customer d set valid_to = s.valid_from, is_current = false
from staged s
where d.customer_id = s.customer_id and d.is_current
  and (d.region, d.segment) is distinct from (s.region, s.segment);

insert into dim.customer (customer_id, region, segment, valid_from, valid_to, is_current)
select s.customer_id, s.region, s.segment, s.valid_from, null, true
from staged s left join dim.customer d
  on d.customer_id = s.customer_id and d.is_current
where d.customer_id is null
   or (d.region, d.segment) is distinct from (s.region, s.segment);''',
   "lang": "sql"},
  {"name": "Testing and reconciliation: how you know the load was right",
   "body": "Every ETL conversation that ends badly ends with the same sentence: it ran, so we thought it worked. Four checks turn a run into evidence. Row count reconciliation between source and target, with a tolerance and a reason for it. Control totals: a sum of a money column on both sides, which catches rows that arrived with the wrong value rather than not at all. Key checks: uniqueness on the target grain, and an anti join for foreign keys that do not resolve. And a freshness check against the promise. Those four catch the overwhelming majority of real failures, and they are cheap because they are queries. What they do not catch is a business rule that is wrong in the same way on both sides, which is why the rules also need tests with hand-checked expected values.",
   "code": r'''def reconcile(src, tgt, ds):
    s = src.sql(f"select count(*) c, sum(amount) a from claims where ds='{ds}'").first()
    t = tgt.sql(f"select count(*) c, sum(amount) a from dw.claim where ds='{ds}'").first()
    assert s.c == t.c, f"row count {s.c} vs {t.c}"
    assert abs(s.a - t.a) < 0.005 * max(s.a, 1), f"control total {s.a} vs {t.a}"

# the four checks, as one nightly job
-- 1. count: source vs target, same period
-- 2. control total: sum(amount) both sides, tolerance in the currency
-- 3. keys: no duplicate claim_id, no policy_id missing from dim.policy
-- 4. freshness: max(loaded_at) within the promised window''',
   "lang": "python"},
  {"name": "Orchestration: schedules, dependencies and reruns",
   "body": "An ETL job is rarely one job. It is a graph, and the graph has to run in order, retry what failed, and be re-runnable for a past date. The schedule is the least interesting part of that. The parts that decide whether you sleep are the logical date, which must be a parameter rather than the current time, the concurrency limit, so a backfill cannot starve the nightly run, and the retry policy, which must be bounded and idempotent because a retry that is not safe is worse than a failure. Modern orchestrators express all three; cron does not, which is why the job that started as a shell script becomes a scheduler migration.",
   "code": r'''# the same job, scheduled with a logical date and a bounded retry
with DAG("claims_etl", schedule="0 1 * * *", start_date=datetime(2026, 1, 1),
         catchup=True, max_active_runs=2,
         default_args={"retries": 2, "retry_delay": timedelta(minutes=10)}) as dag:
    e = PythonOperator(task_id="extract", python_callable=extract,
                       op_kwargs={"ds": "{{ ds }}"})
    t = PythonOperator(task_id="transform", python_callable=transform,
                       op_kwargs={"ds": "{{ ds }}"})
    l = PythonOperator(task_id="load", python_callable=load,
                       op_kwargs={"ds": "{{ ds }}"})
    c = PythonOperator(task_id="reconcile", python_callable=reconcile,
                       op_kwargs={"ds": "{{ ds }}"})
    e >> t >> l >> c

# a backfill for a month is a command, and each date runs the same code
# airflow dags backfill claims_etl -s 2026-11-01 -e 2026-11-30 --max-active-runs 2''',
   "lang": "python"},
  {"name": "The tools: Informatica, Matillion, Glue, dbt and what they assume",
   "body": "The tools differ in where they put the transform and what they assume about the warehouse. Informatica PowerCenter is the classic enterprise ETL: mappings, sessions, workflows, a server that runs the transform before the load, and a metadata layer that is the real product. Matillion and similar warehouse-native tools assume the warehouse does the work: jobs of components that compile to SQL, orchestration inside the same tool. AWS Glue assumes you are in AWS and gives you crawlers, a catalogue and Spark jobs, which is convenient until the job is small and Spark is the wrong size for it. dbt assumes the load already happened: it is the T in ELT, models and tests in SQL, with the orchestration left to something else. Picking one is picking which assumption you can live with.",
   "code": r'''-- dbt: the T of ELT, as a model with tests beside it
-- models/silver/claim.sql
select claim_id, policy_id, amount, loaded_at
from {{ ref('claim_raw') }}
qualify row_number() over (partition by claim_id order by loaded_at desc) = 1

-- models/silver/schema.yml
-- models:
--   - name: claim
--     columns:
--       - name: claim_id
--         tests: [unique, not_null]
--       - name: policy_id
--         tests:
--           - relationships: {to: ref('policy'), field: policy_id}

-- the other tools, in one line each:
-- Informatica: a server transforms, then loads. metadata is the product.
-- Matillion:  components that compile to warehouse SQL, orchestration included.
-- Glue:       catalogue plus Spark jobs, inside AWS.''',
   "lang": "sql"},
  {"name": "What ETL looks like in a real project, and when it is the wrong shape",
   "body": "A real project starts with one source, one target table, and a question a person needs answered on Monday. It becomes twelve sources and forty tables because each answer raised another question, and the thing that decides whether it survives is not the tool. It is whether the grain is written down, whether the load is idempotent, whether the checks fail, and whether a person other than the author can add the thirteenth source without breaking the first twelve. ETL is the wrong shape when the need is a single query on a system of record, when the data is small enough for a spreadsheet or a local database, or when the latency required is seconds and the batch job is being bent into a streaming system one retry at a time.",
   "code": r'''# the shape that survives, in four lines of metadata per table
# grain:      one row per claim_id, latest version wins
# freshness:  loaded by 04:00 for the previous day
# source:     pas.claim (incremental, updated_at, 6h lookback)
# checks:     count, control total, claim_id unique, policy_id resolves

-- the question to ask before adding the thirteenth source
select table_name, grain, freshness_promise, owner from meta.tables
where owner is null;      -- every table needs a person, not a team''',
   "lang": "sql"},
 ],
 "worked": [
  {"title": "The load where every count matched and the money was wrong",
   "problem": "A nightly load of invoice lines from a billing system into the warehouse reconciles perfectly on row count. Finance says the total is 4 percent off. The job is green, and has been for months.",
   "steps": [
    {"text": "Add the control total, which is the check that a count cannot make.",
     "code": r'''select count(*) c, sum(amount) a from billing.invoice_line where ds='2026-12-20';
-- 184,203   9,412,880.55
select count(*) c, sum(amount) a from dw.invoice_line where ds='2026-12-20';
-- 184,203   9,037,565.31     <- same rows, different money''',
     "lang": "sql"},
    {"text": "Find the rows that differ, by joining on the key and comparing the value.",
     "code": r'''select s.invoice_line_id, s.amount src, t.amount tgt
from billing.invoice_line s join dw.invoice_line t using (invoice_line_id)
where s.ds='2026-12-20' and abs(s.amount - t.amount) > 0.01 limit 5;
-- 991,204   118.40   127.87     <- ratio 1.08''',
     "lang": "sql"},
    {"text": "Look for the unit change, which is what a constant ratio means.",
     "code": r'''select currency, count(*), sum(amount) from billing.invoice_line
where ds='2026-12-20' group by 1;
-- EUR  4,102  481,204.00
-- the transform casts amount to decimal and never converts the currency''',
     "lang": "sql"},
    {"text": "Convert in the transform, with the rate stored as data rather than a constant in code.",
     "code": r'''select l.invoice_line_id,
       l.amount * coalesce(r.rate_to_usd, 1) as amount_usd,
       l.currency, r.rate_date
from staging.invoice_line l
left join ref.fx_rate r on r.currency = l.currency and r.rate_date = l.ds;''',
     "lang": "sql"},
    {"text": "Make the reconciliation a gate, so the next unit change fails the load instead of the meeting.",
     "code": r'''# control total with a tolerance, per currency, before the load commits
for cur in ("USD", "EUR", "GBP"):
    s, t = totals("staging.invoice_line", "dw.invoice_line", ds, cur)
    assert abs(s - t) < 0.005 * s, f"{cur}: {s} vs {t}"''',
     "lang": "python"}],
   "final": "A constant ratio found in a value comparison, a currency conversion added with rates as data, and a per-currency control total that stops the load."},
  {"title": "The policies that stayed active after they were cancelled",
   "problem": "A dashboard shows 3,000 policies active that the policy administration system has cancelled. The load runs nightly and reports success. Nobody notices until a renewal campaign contacts people who left.",
   "steps": [
    {"text": "Compare counts between source and warehouse on the active set, not the whole table.",
     "code": r'''select count(*) from pas.policy where status = 'A';           -- 142,004
select count(*) from dw.policy where status = 'A';           -- 145,006''',
     "lang": "sql"},
    {"text": "Check whether the source ever deletes, which decides whether a timestamp extract can be correct at all.",
     "code": r'''-- the source hard deletes cancelled policies after 30 days
select count(*) from pas.policy_audit where action = 'DELETE' and ts > current_date - 30;
-- 3,102''',
     "lang": "sql"},
    {"text": "Move that source to change data capture, so the delete arrives as an event instead of being invisible.",
     "code": r'''# debezium on postgres, one topic for pas.policy, op codes c/u/d
# the merge handles d explicitly, which a timestamp extract cannot
MERGE INTO dw.policy t USING staged s ON t.policy_id = s.policy_id
WHEN MATCHED AND s.op = 'd' THEN DELETE
WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE SET *
WHEN NOT MATCHED AND s.op <> 'd' THEN INSERT *;''',
     "lang": "sql"},
    {"text": "Add the reconciliation that would have caught it: source and warehouse counts per status, nightly.",
     "code": r'''select s.status, s.c, t.c from
  (select status, count(*) c from pas.policy group by 1) s
  full outer join (select status, count(*) c from dw.policy group by 1) t
  using (status)
where s.c is distinct from t.c;''',
     "lang": "sql"}],
   "final": "A 3,000 row divergence traced to deletes that a timestamp extract cannot see, a CDC feed that carries them, and a per-status reconciliation that fails when they diverge again."},
  {"title": "The night the load ran twice and the fact table doubled",
   "problem": "A deployment restarted the ETL job at 01:20, ten minutes after it had already finished. The fact table has two copies of every row for that day. The dashboard doubles, and a daily active users number is in a board deck before anyone checks.",
   "steps": [
    {"text": "Prove the duplication, and its shape, before changing anything.",
     "code": r'''select ds, count(*) rows, count(distinct invoice_line_id) keys
from dw.invoice_line group by 1 order by 1 desc limit 3;
-- 2026-12-20  368,406  184,203     <- exactly double''',
     "lang": "sql"},
    {"text": "Read the load. An insert with no key is the mechanism; the restart is only the trigger.",
     "code": r'''# the load
df.write.mode("append").insertInto("dw.invoice_line")''',
     "lang": "python"},
    {"text": "Make the load an upsert on the natural key, so a rerun converges.",
     "code": r'''MERGE INTO dw.invoice_line t USING staged s
ON t.invoice_line_id = s.invoice_line_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;''',
     "lang": "sql"},
    {"text": "Delete the duplicated rows for the affected day and rebuild that partition from the source.",
     "code": r'''delete from dw.invoice_line where ds = '2026-12-20';
-- then rerun the job for ds=2026-12-20, which is now safe to do''',
     "lang": "sql"},
    {"text": "Add the uniqueness assertion and the fingerprint test, so the next restart is boring.",
     "code": r'''select count(*) from (select invoice_line_id from dw.invoice_line
where ds='2026-12-20' group by 1 having count(*)>1);      -- must be 0
# and in CI: load the same fixture twice, compare count and sum''',
     "lang": "sql"}],
   "final": "A doubled fact table traced to an append, an upsert that makes the rerun safe, a partition rebuilt, and a uniqueness check that runs before the load commits."},
  {"title": "The ETL job that got slower after it moved to the warehouse",
   "problem": "A four hour ETL job on a dedicated server is rewritten as ELT inside the warehouse. It now takes six hours and the warehouse bill triples, because every step materialises a full table and the transform re-reads it.",
   "steps": [
    {"text": "Measure per step, because the total hides which statement is expensive.",
     "code": r'''-- warehouse query history, by statement, for the ETL window
select query_text, total_elapsed_time/1000 as seconds, rows_produced
from query_history where start_time > current_date - 1
order by seconds desc limit 10;''',
     "lang": "sql"},
    {"text": "Find the step that reads the whole table to change one column, which is the usual cost in a naive ELT rewrite.",
     "code": r'''-- six statements each scanning 400M rows to add one derived column
create or replace table step3 as select *, amount*1.08 as amount_gross from step2;''',
     "lang": "sql"},
    {"text": "Collapse the steps into one statement, so the warehouse optimises the whole transform instead of six materialisations.",
     "code": r'''create or replace table dw.invoice_line as
with staged as (select * from bronze.invoice_line where ds = '{{ ds }}'),
     fx as (select currency, rate_to_usd from ref.fx_rate where rate_date = '{{ ds }}')
select s.invoice_line_id, s.invoice_id, s.amount * coalesce(f.rate_to_usd, 1) as amount_usd,
       s.amount, s.currency, current_timestamp() as loaded_at
from staged s left join fx f using (currency)
qualify row_number() over (partition by s.invoice_line_id order by s.updated_at desc) = 1;''',
     "lang": "sql"},
    {"text": "Make it incremental on the day partition, so a normal night transforms one day instead of the history.",
     "code": r'''-- delete and insert the partition, or merge on the key with a ds filter
delete from dw.invoice_line where ds = '{{ ds }}';
insert into dw.invoice_line select ... where ds = '{{ ds }}';''',
     "lang": "sql"},
    {"text": "Check the bill against the runtime, because a faster job that runs on a bigger warehouse is not a saving.",
     "code": r'''# before: 6h on a medium warehouse, 4 statements per run
# after:  40 min on a small warehouse, 1 statement per run
# credits per run: 18 -> 2.4, recorded beside the job's schedule''',
     "lang": "bash"}],
   "final": "Six full table scans collapsed into one statement, an incremental partition load, and a credit comparison that shows the rewrite actually saved money."},
 ],
 "mistakes": [
  {"title": "Appending to a fact table",
   "wrong": r'''insert into dw.invoice_line select * from staging.invoice_line;''',
   "right": r'''MERGE INTO dw.invoice_line t USING staging.invoice_line s
ON t.invoice_line_id = s.invoice_line_id
WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *;''',
   "why": "An append is what every tutorial shows and it makes the job non idempotent, so a retry, a restart after a deploy, or a backfill adds a second copy of the same rows. The dashboard doubles and the number is plausible enough to reach a meeting. You find it as a row count that is an exact multiple of the distinct key count. Load with a merge on the natural key, or delete and insert the partition, and prove it by running the same load twice and comparing a fingerprint."},
  {"title": "Joining a dimension that has more than one row per key",
   "wrong": r'''select c.*, p.region from claims c join policy p on c.policy_id = p.policy_id;''',
   "right": r'''-- dedupe the dimension to its grain first, then assert the join did not fan out
with p as (select * from policy qualify row_number()
           over (partition by policy_id order by updated_at desc) = 1)
select c.*, p.region from claims c left join p using (policy_id);''',
   "why": "A dimension with two rows for one key turns a join into a multiplication, and the output is a valid table with plausible values that is 8 percent too large. Nothing errors, because a fan out is a correct SQL result of a wrong assumption. You find it as a total that disagrees with a system of record, or as a row count higher than the fact table's. Dedupe to the declared grain before the join, and check the row count on both sides."},
  {"title": "Assuming the source never deletes",
   "wrong": r'''# incremental extract on updated_at, and the target only ever inserts or updates''',
   "right": r'''# CDC from the log, with an explicit delete in the merge
WHEN MATCHED AND s.op = 'd' THEN DELETE''',
   "why": "A timestamp extract cannot see a delete: the row is gone, so there is no updated_at to read. The warehouse keeps it forever, and a cancelled policy or a refunded payment stays visible in a report that people act on. You find it as a source and target count that diverge on a status, growing slowly. Use CDC where deletes matter, or a periodic full reconcile that removes keys the source no longer has."},
  {"title": "Reconciling on row count alone",
   "wrong": r'''assert src_count == tgt_count, "load failed"''',
   "right": r'''assert src_count == tgt_count
assert abs(src_sum - tgt_sum) < 0.005 * src_sum    # control total
assert dupes == 0 and orphans == 0''',
   "why": "A count proves the rows arrived, not that they arrived with the right values. A currency that was not converted, a cast that truncated a decimal, a mapping that picked the wrong column: all of those pass a count check and fail a total. You find it as a count that reconciles and a number that finance disputes. Reconcile on count, on a control total for each money column, on key uniqueness, and on foreign keys that resolve."},
  {"title": "Letting the job read the current time instead of its logical date",
   "wrong": r'''where updated_at >= current_date - 1''',
   "right": r'''where updated_at >= '{{ ds }}'::date - 1 and updated_at < '{{ ds }}'::date''',
   "why": "A job that filters on the current date cannot be rerun for a past day, and a backfill writes today's data into every partition it touches. It also produces a moving target: the same run at 01:00 and at 03:00 loads different rows, so a failure is not reproducible. You find it as a backfill that changes the wrong days, or as a partition whose contents differ from a rebuild. Take the date as a parameter, use it in every filter, and make the job's output a function of that parameter alone."},
 ],
 "interview": [
  {"q": "ETL or ELT? How do you decide?",
   "a": "It depends on where the transform is cheapest to own. ETL keeps the warehouse clean and puts the transform in a separate system, which suits regulated data, tight warehouse capacity, or a team that already operates that tool. ELT keeps the raw record and makes the transform a query inside the warehouse, which suits iteration, auditability and a team that writes SQL. The decision is not about modernity, and most real stacks are hybrids: raw lands as is, a silver layer conforms it, and the business rules live in the last step. What I avoid is a transform that runs on raw data with no stated grain, because that is how you get a number nobody can rebuild."},
  {"q": "How do you extract from a source that updates rows in place?",
   "a": "If the source has a reliable updated_at, an incremental extract with a watermark and a lookback window, written as an upsert rather than an append. The lookback covers late updates and clock differences; the upsert makes the overlap harmless. If the source deletes rows, a timestamp extract cannot see that, so I move that source to change data capture from the log, or add a periodic full reconcile that removes keys the source no longer has. Either way I monitor the lag between the source's newest change and what has landed, because a source that stops changing looks identical to a pipeline that stopped working."},
  {"q": "Walk me through loading a dimension that changes over time.",
   "a": "First decide what the business needs: type 1 overwrite if history does not matter, type 2 with validity dates if a report for last month must use last month's attributes, type 3 only if there is exactly one previous value worth keeping. Then implement it as two statements: close the current row when an attribute changed, and insert a new current row for changed and new keys. The traps are the key that changes (which breaks a type 2 unless you have a surrogate), the attribute that changes back and forth in one day, and the delete, which needs its own handling. And I test it by reloading the same day twice and checking the row count does not grow."},
  {"q": "The row count reconciles and finance says the total is wrong. What do you do?",
   "a": "Add the control total, which is the check that was missing: sum the money columns on both sides for the same period and compare within a tolerance. A constant ratio between them is a unit or currency problem, a small consistent gap is a rounding or cast problem, and a large one is a mapping that picked the wrong column. Then find the differing rows by joining on the key and comparing values, which turns the aggregate gap into a handful of examples. And then make that control total a gate in the pipeline, because a reconciliation that runs in a notebook is a one-time discovery, not a control."},
  {"q": "How do you make an ETL job re-runnable for a past date?",
   "a": "The date has to be a parameter that every filter uses, never the current time. Then the load has to be idempotent for that date: a merge on the key, or a delete and insert of the partition. Then the job has to be resumable, so a failure at step four does not redo step one, which means the state is recorded per step and per date. With those three, a backfill is a command with a start and end date rather than a project. Without them, a backfill is a careful manual process that someone does at the weekend, which is the same as not having one."},
  {"q": "A source team tells you they are adding two columns and dropping one. What happens in your pipeline?",
   "a": "If the pipeline selects named columns, the added ones are ignored and the dropped one fails the job with a clear error, which is the good outcome. If it selects star, the added columns appear downstream and the dropped one breaks something later, or worse, gets filled with nulls and keeps running. So I keep explicit column lists at the boundary that matters, allow additive change in the raw layer where schema evolution is cheap, and treat a rename as a breaking change with a deprecation window. And I ask the source team for the change before it ships, because a five minute conversation beats a weekend."},
  {"q": "How would you monitor an ETL pipeline in production?",
   "a": "Four things, all as queries. Freshness of each target table against its promise. Row count against the same weekday last week, with a band, which catches empty and partial loads. Reconciliation against the source on count and a control total, which catches wrong values. And a count of successful runs per job per day, which catches the schedule that stopped firing. On top of those, the run manifest: which code version, which parameters, what rows read and written. That last one is what turns an incident into a diagnosis rather than an investigation."},
  {"q": "What is the difference between ETL and a data pipeline, in your usage?",
   "a": "ETL is a shape: three named stages with the transform before the load. A pipeline is the general case: any graph of jobs that moves data, including streaming, including reverse ETL back into operational systems, including the ELT variant. In practice I use ETL when I mean the classic batch load into a warehouse, and pipeline when I mean the whole thing including orchestration, checks and the raw layer. The interview risk is using the words as if they were different technologies, when the difference is where the transform runs."},
  {"q": "You inherit an ETL job that takes six hours and nobody knows why. Where do you start?",
   "a": "With the per step timings, because the total is not actionable. In a warehouse that is query history; in a dedicated tool it is the session log. That usually names one statement that scans a full table to change one column, or a step that rebuilds history nightly. Then I look at the transform: six materialisations that could be one statement, a join to a dimension with the wrong grain, a full refresh where a partition would do. I fix the biggest one, measure, and repeat, keeping a record of the duration so the next person does not have to rediscover it."},
  {"q": "Design the ETL for claims data from three policy administration systems into one warehouse.",
   "a": "Land each source separately and unchanged, with its own extract method: CDC where deletes matter, incremental with a lookback where they do not. Conform into one claim table with a stated grain of one row per claim, with source system recorded as a column, and a policy dimension deduplicated to one row per policy with type 2 history if the business needs it. Then the facts: claims, claim lines, payments, each at its own grain. Checks per stage: count and control total against each source, uniqueness on the key, foreign keys resolving to the dimension, freshness. Orchestration that passes the date, retries with backoff, and a backfill that is a command. And a data catalogue entry per table naming the owner, the grain and the freshness promise."},
 ],
 "practice": [
  {"task": "Build a full ETL load from a source database into a warehouse table, then make it incremental and prove both versions agree.",
   "good": "A staging layer that keeps the source shape, a modelled table with the grain written down, and a load that is a merge rather than an insert. A control total and a count reconciliation between source and target. And the proof: the incremental version and a full rebuild produce identical counts and sums for the same day."},
  {"task": "Add reconciliation and a failing check to a load that currently only reports success.",
   "good": "Four checks: row count, control total for each money column, uniqueness on the target grain, and foreign keys that resolve, plus freshness. Each one wired to fail the job rather than log a warning. And a demonstration: break the source on purpose, by nulling a column or duplicating a row, and show the job stopping with a message that names the table and the number."},
  {"task": "Take a job that reads the current date and make it a backfillable, idempotent load for a month of history.",
   "good": "The date as a parameter used in every filter, a load that overwrites or merges its own partition, and progress recorded per date so a failure resumes rather than restarts. A backfill of one month run at a bounded concurrency, with the durations recorded, and a check that rerunning one day changes nothing."},
 ],
 "next": [
  ["dbt documentation: models, tests, sources and incremental models", "https://docs.getdbt.com/docs/build/incremental-models"],
  ["Debezium documentation: change data capture from databases", "https://debezium.io/documentation/"],
  ["Apache Airflow documentation: DAGs, retries and backfills", "https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html"],
  ["Kimball dimensional modeling: the grain, facts and slowly changing dimensions", "https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/"],
 ],
}
COMPANY = [{
 "title": "Nightly claims load from three policy administration systems",
 "context": "An insurer with three policy administration systems after an acquisition needs one claims table for actuarial reporting. About 400,000 claims a month, three sources with different schemas, different keys and different delete behaviour. The load runs nightly and the report is due at 07:00.",
 "flow": [
  {"step": "Extract per source with the method that source's behaviour requires, and record which method and why",
   "code": r'''# source A: incremental with a 6 hour lookback (no deletes, reliable updated_at)
# source B: CDC from the log (hard deletes cancelled policies after 30 days)
# source C: full extract of a 2M row table (small enough, and no reliable timestamp)
rows = extract(src="A", where=f"updated_at >= '{high - timedelta(hours=6)}'")
upsert(rows, key="claim_id")''',
   "lang": "python"},
  {"step": "Stage each source unchanged, then conform into one claim table with a stated grain and the source recorded",
   "code": r'''create or replace table silver.claim as
select claim_id, policy_id, 'A' as source_system, amount, currency,
       cast(amount * coalesce(fx.rate_to_usd, 1) as decimal(14,2)) as amount_usd,
       incident_date, reported_at, updated_at
from staging.claim_a
union all
select claim_id, policy_id, 'B', amount, currency, amount, incident_date, reported_at, updated_at
from staging.claim_b;
-- grain: one row per (claim_id, source_system)''',
   "lang": "sql"},
  {"step": "Deduplicate to the reporting grain and assert it, because the three sources share claim ids across the acquisition",
   "code": r'''create or replace table silver.claim_deduped as
select * from silver.claim
qualify row_number() over (partition by claim_id order by updated_at desc) = 1;

select count(*) from (select claim_id from silver.claim_deduped
group by 1 having count(*)>1);      -- must be 0''',
   "lang": "sql"},
  {"step": "Reconcile each source against the warehouse on count and control total, before the load commits",
   "code": r'''for src in ("A", "B", "C"):
    s = q(f"select count(*) c, sum(amount) a from {src}.claim where ds='{ds}'")
    t = q(f"select count(*) c, sum(amount) a from dw.claim where ds='{ds}' and source_system='{src}'")
    assert s.c == t.c, f"{src} count {s.c} vs {t.c}"
    assert abs(s.a - t.a) < 0.005 * s.a, f"{src} total {s.a} vs {t.a}"''',
   "lang": "python"},
  {"step": "Publish the freshness promise and the check that enforces it, so a silent stop is caught the same morning",
   "code": r'''-- promised: dw.claim is complete for the previous day by 04:00
select case when max(loaded_at) < current_date - interval '4 hours'
            then 'STALE' else 'ok' end as status
from dw.claim where ds = current_date - 1;''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "The claims total was 4 percent low for a month and every count reconciled",
   "why": "One source's amounts were in euros and the load cast them into a decimal column with no conversion, so the rows arrived with plausible values in the wrong unit. A count check passes that, and the report was 4 percent off in a direction nobody had a reason to question.",
   "fix": "A control total per source and per currency, compared before the load commits, plus a currency conversion driven by a rate table rather than a constant. The check now fails the load and names the currency that disagrees."},
  {"what": "Cancelled policies stayed active in the warehouse for six weeks",
   "why": "One source hard deletes cancelled policies after thirty days. The extract was incremental on updated_at, which cannot see a delete, so the warehouse kept rows the source no longer had, and a renewal campaign contacted people who had left.",
   "fix": "Change data capture for that source, with an explicit delete in the merge, plus a nightly reconciliation of source and warehouse counts per status that fails when they diverge."},
 ],
 "question": "Which of the three sources would you convert to CDC first, and what would you measure to justify it?",
}, {
 "title": "Replacing a dedicated ETL server with warehouse ELT",
 "context": "A retailer's ETL runs on a dedicated server in a tool the team inherited. Four hours a night, 60 mappings, one person who understands it. The warehouse contract is up for renewal and the question is whether the transform should move inside it.",
 "flow": [
  {"step": "Inventory the mappings and classify them: pure SQL, business rules, and the ones nobody can explain",
   "code": r'''# 60 mappings
# 38 are select, join, cast: portable to SQL directly
# 15 carry a business rule (active customer, margin definition)
#  7 nobody can explain, and two of those are still in use''',
   "lang": "bash"},
  {"step": "Land raw first, so the new transform has an unchanged input to compare against the old output",
   "code": r'''# bronze: every source table, as extracted, with the load time
df.write.mode("append").saveAsTable("bronze.sales_order")
# the comparison is old output vs new output on the same day, row by row''',
   "lang": "python"},
  {"step": "Port the portable mappings as SQL models with the grain stated, and collapse chains of steps into single statements",
   "code": r'''create or replace table silver.sales_order as
with s as (select * from bronze.sales_order where ds = '{{ ds }}')
select order_id, customer_id, cast(amount as decimal(12,2)) as amount,
       to_date(order_ts) as order_date
from s
qualify row_number() over (partition by order_id order by ingested_at desc) = 1;''',
   "lang": "sql"},
  {"step": "Run both pipelines in parallel for a month and diff the outputs daily, which is the only honest migration test",
   "code": r'''-- daily diff: count and control total per table, old vs new
select 'sales_order' t, (select count(*) from old.sales_order where ds='{{ ds }}') old_c,
       (select count(*) from silver.sales_order where ds='{{ ds }}') new_c,
       (select sum(amount) from old.sales_order where ds='{{ ds }}') old_s,
       (select sum(amount) from silver.sales_order where ds='{{ ds }}') new_s;''',
   "lang": "sql"},
  {"step": "Retire the old tool only when the diffs are clean and the seven unexplained mappings have been explained or dropped",
   "code": r'''# cutover checklist
# 30 days of matching diffs on every table in use
# the 7 unexplained mappings: 5 rewritten with a stated rule, 2 confirmed unused
# the one person who understood the old tool has reviewed the new models''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The new pipeline was faster and the warehouse bill went up by more than the old tool's licence",
   "why": "The port kept the old shape: one statement per step, each materialising a full table, so the warehouse scanned the same 400M row table six times a night. The runtime fell from four hours to ninety minutes and the compute cost rose because the warehouse was doing work the old server had done on hardware already paid for.",
   "fix": "Chains collapsed into single statements so the warehouse optimises the whole transform, incremental partitions instead of full rebuilds, and a per-run credit measurement kept beside the runtime. The bill fell to about a third of the old tool's licence."},
  {"what": "Two reports changed numbers after the migration and nobody could say which was right",
   "why": "The old tool had two mappings that both wrote to the same target table, and the last one to run won. The new pipeline wrote only one of them, so the number changed. It was never documented because nobody knew there were two.",
   "fix": "A parallel run with a daily diff per table, which surfaced the discrepancy on day two, and a written rule per target table naming the single model that owns it."},
 ],
 "question": "What would you insist on seeing before switching off the old tool, and who has to sign off?",
}]
PROJECTS = [
 {"title": "A full load made incremental, with proof the numbers did not move",
  "brief": "Take a nightly full load of a mid sized table, make it incremental with a watermark and a lookback, and show that the two versions agree for a week of data.",
  "time": "An evening.",
  "stack": "Python, any database, a scheduler, pytest.",
  "steps": [
   {"text": "Record the baseline first: counts and control totals per day from the full load.",
    "code": r'''select ds, count(*) c, sum(amount) a from dw.orders group by 1 order by 1 desc limit 7;''',
    "lang": "sql"},
   {"text": "Build the incremental extract with a watermark and a lookback, and store the watermark in a table rather than a file.",
    "code": r'''high = meta.get("orders")
since = high - timedelta(hours=6)
rows = read("orders", where=f"updated_at >= '{since}'")
merge(rows, key="order_id")
meta.set("orders", max(r.updated_at for r in rows))''',
    "lang": "python"},
   {"text": "Make the write a merge on the natural key, so a rerun of the same window changes nothing.",
    "code": r'''MERGE INTO dw.orders t USING staged s ON t.order_id = s.order_id
WHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;''',
    "lang": "sql"},
   {"text": "Diff a week: run the incremental version for seven days and compare against the full load's numbers.",
    "code": r'''select i.ds, i.c inc_c, f.c full_c, i.a inc_a, f.a full_a
from inc.orders i join full.orders f using (ds)
where i.c <> f.c or abs(i.a - f.a) > 0.01;      -- expect zero rows''',
    "lang": "sql"},
   {"text": "Record the runtime and rows processed per night, before and after.",
    "code": r'''# before: 38 min, 12M rows per night
# after:  2 min, 90k rows per night, same output''',
    "lang": "bash"},
  ],
  "done": ["A baseline of counts and totals per day", "A watermark table with a lookback", "A merge on the natural key",
           "A seven day diff that returns no rows", "Before and after runtime recorded"],
  "learn": "That incremental loads are a correctness change before they are a performance one, and the only proof is a diff against the full load."},
 {"title": "A reconciliation gate for a load that only reports success",
  "brief": "Add the four checks that turn a successful run into evidence, and demonstrate each one failing on purpose.",
  "time": "A weekend.",
  "stack": "Python or SQL, the job's scheduler, a way to notify a person.",
  "steps": [
   {"text": "Write the count and control total reconciliation between source and target for the same period.",
    "code": r'''def totals(con, table, ds):
    return con.execute(f"select count(*), coalesce(sum(amount),0) from {table} where ds='{ds}'").fetchone()''',
    "lang": "python"},
   {"text": "Add key checks: uniqueness on the target grain, and foreign keys that resolve.",
    "code": r'''select count(*) from (select claim_id from dw.claim group by 1 having count(*)>1);
select count(*) from dw.claim c left join dim.policy p using (policy_id) where p.policy_id is null;''',
    "lang": "sql"},
   {"text": "Add a freshness check against the promise, and wire all four to fail the job.",
    "code": r'''assert age_hours < 26, f"stale: {age_hours:.1f}h"
raise SystemExit(1) if any_failed else None   # the scheduler sees a failure''',
    "lang": "python"},
   {"text": "Break each check on purpose and keep the evidence: the alert, the failing run, the message.",
    "code": r'''# duplicate a row -> uniqueness fails
# null a column    -> not null fails
# skip a day       -> freshness fails
# change a value   -> control total fails''',
    "lang": "bash"},
  ],
  "done": ["Four checks implemented", "Each one failing the job rather than warning", "Four deliberate failures with the messages captured",
           "One notification path that reaches a person"],
  "learn": "That a check you have never seen fail is a check you do not know works, and that the control total is the one that catches wrong values."},
 {"title": "A slowly changing dimension with history you can query",
  "brief": "Build a type 2 dimension for customers, load it nightly from a source that overwrites rows, and answer a question that needs history.",
  "time": "A weekend.",
  "stack": "SQL, a warehouse or Postgres, a scheduler.",
  "steps": [
   {"text": "Define the grain and the tracked attributes, because not every column deserves history.",
    "code": r'''-- grain: one row per (customer_id, valid_from)
-- tracked: region, segment, plan     not tracked: email, last_login''',
    "lang": "bash"},
   {"text": "Close the current row when a tracked attribute changes, and insert the new version.",
    "code": r'''update dim.customer d set valid_to = s.valid_from, is_current = false
from staged s
where d.customer_id = s.customer_id and d.is_current
  and (d.region, d.segment, d.plan) is distinct from (s.region, s.segment, s.plan);''',
    "lang": "sql"},
   {"text": "Insert the new current rows for changed and new keys, using a left join so a new key is not missed.",
    "code": r'''insert into dim.customer (customer_id, region, segment, plan, valid_from, valid_to, is_current)
select s.customer_id, s.region, s.segment, s.plan, s.valid_from, null, true
from staged s left join dim.customer d on d.customer_id = s.customer_id and d.is_current
where d.customer_id is null
   or (d.region, d.segment, d.plan) is distinct from (s.region, s.segment, s.plan);''',
    "lang": "sql"},
   {"text": "Prove it with the question history exists for: revenue by the region the customer was in at the time.",
    "code": r'''select o.order_date, d.region, sum(o.amount) revenue
from fct_order o
join dim.customer d on d.customer_id = o.customer_id
  and o.order_date between d.valid_from and coalesce(d.valid_to, '9999-12-31')
group by 1, 2 order by 1 desc;''',
    "lang": "sql"},
   {"text": "Reload the same day twice and check the row count does not grow, which is the idempotency test for a type 2.",
    "code": r'''select count(*) from dim.customer;   -- before and after the second load: identical''',
    "lang": "sql"},
  ],
  "done": ["A grain and a tracked attribute list", "A close statement and an insert statement", "A history query that uses valid_from and valid_to",
           "A reload test showing no growth", "One row per customer with is_current true"],
  "learn": "That type 2 history is a business decision about which questions must be answerable, and that the reload test is what stops it growing a row per night."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "debugging",
 "practical", "practical", "fundamentals", "debugging", "system design",
]

DIAGRAMS = {"concept": {
 "ETL and ELT: the T moved, the contract did not": {
  "svg": chain([
   {"t": "Sources", "s": "a policy admin system, an API, a finance file", "f": "fails here: the source deletes rows and the extract cannot see it"},
   {"t": "Extract", "s": "full, incremental with a lookback, or CDC from the log", "f": "fails here: a watermark with no lookback loses every late update"},
   {"t": "Stage", "s": "each source landed in its own shape, unchanged", "f": "fails here: staging is overwritten, so a rule cannot be traced to an input"},
   {"t": "Transform", "s": "types, keys, currency, business rules, at a stated grain", "f": "fails here: the grain changes mid transform and revenue doubles"},
   {"t": "Load", "s": "merge on the key, or overwrite the partition", "f": "fails here: an insert makes every retry add a second copy"},
   {"t": "Reconcile", "s": "count and control total against the source, failing the run", "f": "fails here: a count check passes rows that arrived with the wrong value"},
  ]),
  "caption": "The six stages, and the failure each one is supposed to prevent.",
  "steps": steps(
   ("Sources", "own the data and its delete behaviour, which decides what extract is even possible", "tables, endpoints, files, and a known change semantic", "a source that hard deletes after thirty days cannot be extracted by updated_at, so the warehouse keeps rows the source removed and a campaign contacts people who left"),
   ("Extract", "moves the changed rows, with a window wide enough to catch late arrivals", "rows plus the parameters of the window that fetched them", "a watermark with no lookback misses every row whose updated_at is older than the last run, and the gap grows quietly over months"),
   ("Stage", "keeps the source shape so a business rule can be traced back to an input", "one staging table per source, unchanged, with the load time", "staging that is overwritten nightly leaves no way to tell whether a wrong number came from the source or the transform"),
   ("Transform", "applies the rules and produces a stated grain the target depends on", "a modelled table with named columns and one grain", "a grain that shifts from one row per claim to one row per claim line doubles the total, and both queries are valid SQL"),
   ("Load", "writes so that a rerun converges instead of accumulating", "a merge on the natural key, or a delete and insert of the partition", "an insert makes the job non idempotent, so a restart after a deploy doubles the fact table and the dashboard doubles with it"),
   ("Reconcile", "turns a completed run into evidence that the data is right", "count and control total per source, compared before the load commits", "reconciling on count alone passes a currency that was never converted, which is exactly the failure finance finds"),
  ),
 },
 "Load: inserts, upserts and slowly changing dimensions": {
  "svg": chain([
   {"t": "Staged rows", "s": "what the extract brought, keyed and typed", "f": "fails here: duplicate keys inside one batch, so the merge has no single winner"},
   {"t": "Pick the winner", "s": "latest updated_at, tie broken by ingestion order", "f": "fails here: no tie break, so the result depends on file order"},
   {"t": "Match the target", "s": "the natural key, or a surrogate for a type 2", "f": "fails here: a key that changes upstream creates a new dimension row every time"},
   {"t": "Update or insert", "s": "overwrite the attribute, or close the old row and open a new one", "f": "fails here: a type 1 overwrite where the business needed history"},
   {"t": "Handle the delete", "s": "an explicit delete, from CDC or a reconcile", "f": "fails here: no delete path, so cancelled records stay visible forever"},
   {"t": "Verify", "s": "reload the same batch and check the row count does not move", "f": "fails here: no reload test, so growth is discovered as a wrong number"},
  ]),
  "caption": "Six steps of a load, and the six ways it goes wrong quietly.",
  "steps": steps(
   ("Staged rows", "carry what the extract brought, with the key and the ingestion time intact", "a staging table with the natural key and updated_at", "two rows for one key in a single batch mean the merge has no deterministic winner, and the target depends on arrival order"),
   ("Pick the winner", "reduces the batch to one row per key with a rule that is written down", "one row per key, latest by updated_at, tie broken by ingested_at", "without a tie break the same input produces different output on different days, which makes a bug impossible to reproduce"),
   ("Match the target", "finds the existing row the new one should replace", "a join on the natural key, or on the surrogate for a type 2", "a natural key that changes upstream, such as an email used as a customer id, creates a new dimension row every time it is edited"),
   ("Update or insert", "applies the change and preserves history only where history is required", "an update for type 1, a close and an insert for type 2", "overwriting an attribute that the business reports historically changes last month's numbers retroactively, and nobody can explain the revision"),
   ("Handle the delete", "removes or closes rows the source no longer has", "an explicit delete from a CDC event, or a reconcile that finds missing keys", "with no delete path, a cancelled policy stays active in the warehouse and a renewal campaign acts on it"),
   ("Verify", "proves the load is idempotent rather than assuming it", "the same row count and checksum after a second run of the same batch", "without the reload test, a type 2 grows a row per night and the duplication is found as a revenue number that drifts upward"),
  ),
 },
}}

VIDEOS = {
 "ETL and ELT: the T moved, the contract did not": {
  "id": "_Nk0v9qUWk4", "title": "ETL vs ELT | Modern Data Architectures",
  "channel": "Kahan Data Solutions", "length": "4:42", "views": "90,637",
  "why": "Four minutes that put the two architectures side by side with where the compute happens, which is the whole argument. Short enough to watch twice, and the clearest short treatment of the trade I found.",
 },
 "Extract: full, incremental and change data capture": {
  "id": "K83NPFfWPBw", "title": "Change Data Capture (CDC) Explained for Beginners",
  "channel": "KodeKloud", "length": "9:54", "views": "94,343",
  "why": "Explains CDC from the log with the problem it solves, which is the part of extract that a timestamp column cannot do: deletes. The most watched CDC explainer here, and it stays at the concept level rather than a specific connector.",
 },
 "Transform: the staging area, the grain and the business rules": {
  "id": "Vht4hoRHEek", "title": "Learn ETL Pipelines in Databricks in Under 1 Hour | Data Engineering in Databricks",
  "channel": "Alex The Analyst", "length": "1:04:56", "views": "106,240",
  "why": "A full ETL build in one sitting with the transformation as the middle of it, which is what this concept is about. Warehouse specific, so treat the mechanics as an example and the staging and grain decisions as the transferable part.",
 },
 "Load: inserts, upserts and slowly changing dimensions": {
  "id": "GhBlup-8JbE", "title": "61. Databricks | Pyspark | Delta Lake : Slowly Changing Dimension (SCD Type2)",
  "channel": "Raja's Data Engineering", "length": "20:03", "views": "79,768",
  "why": "Type 2 built with a merge, showing the close and insert pattern with the validity dates, which is the load decision this concept is about. One video in a long numbered series, and it stands alone well enough.",
 },
 "Testing and reconciliation: how you know the load was right": {
  "id": "ZYa9aaFAOi8", "title": "ETL Testing 5 hours complete training | ETL Testing interview preparation | What is ETL testing",
  "channel": "NIC IT ACADEMY", "length": "5:00:24", "views": "360,425",
  "why": "Five hours on ETL testing, which is the most complete treatment of reconciliation and test design I found, including the control totals this concept leans on. Far too long to watch whole: use it as a reference for the reconciliation and data comparison sections.",
 },
 "Orchestration: schedules, dependencies and reruns": {
  "id": "3NgSj7dlt1g", "title": "Build an Automated ETL Pipeline on AWS (S3, Lambda, Glue, EventBridge, SNS) | Beginner Cloud Project",
  "channel": "Md Musfikur Rahman and Hidayah", "length": "1:14:03", "views": "44,613",
  "why": "An end to end build where the automation and the notification are part of the project rather than an afterthought, which is the orchestration this concept describes. Cloud specific, so the pieces are AWS services and the lesson is the shape.",
 },
 "The tools: Informatica, Matillion, Glue, dbt and what they assume": {
  "id": "kByB1T9c2rA", "title": "Informatica ETL Tool | Informatica Training | Intellipaat",
  "channel": "Intellipaat", "length": "3:15:38", "views": "172,301",
  "why": "The only substantial look here at the classic enterprise ETL tool: mappings, sessions and workflows, which is the mental model behind a lot of job descriptions. Three hours, so use it to understand the vocabulary rather than to learn the product.",
 },
 "What ETL looks like in a real project, and when it is the wrong shape": {
  "id": "C9sS1GdVEPU", "title": "What Is ETL and ELT? (What It Looks Like in Real Projects)",
  "channel": "Data with Baraa", "length": "5:43", "views": "56,371",
  "why": "Five minutes on what the terms mean in projects rather than in diagrams, which is the right frame for deciding whether a batch load is the wrong shape for a problem. Short, and the practical framing is why it is the last watch rather than the first.",
 },
}
