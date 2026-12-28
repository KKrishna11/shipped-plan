# -*- coding: utf-8 -*-
"""Deep page: ETL."""

PAGE = {
    'title': 'ETL',
    'standfirst': 'Extract, transform, load is three words for one promise: the data in the warehouse will match the systems it came from, by a time you can name. The letters have not changed in thirty years. What changed is where the T happens, and every argument about modern data stacks is really an argument about that.',
    'what': {
     'plain': 'ETL is a pipeline in three stages. Extract reads from sources: database tables, APIs, files, event streams. Transform cleans and conforms: types, keys, currency, deduplication, business rules, joins to reference data. Load writes the result to a target: a warehouse table, a dimension, a fact. The variant called ELT does the transform after loading, inside the warehouse, using its compute. Both are the same promise with different failure modes. ETL keeps bad data out of the warehouse and makes the transform a separate system to operate. ELT keeps the raw data and makes the transform a query, which is cheaper to change and easier to audit.',
     'picture': "An insurer runs a nightly ETL job that loads claims from three policy administration systems into a warehouse. The transform runs on a dedicated server, in a tool nobody under thirty has used, and takes four hours. One of the sources adds a column, the transform's mapping does not know it, and the job drops the column silently. Six weeks later an actuary asks why a claim category is always null. The data was never wrong in a way that failed. It was wrong in a way that fit.",
     'aside': 'The mental model that makes the rest of this page simple: ETL is a contract with a schedule, and every stage has two jobs, move the data and prove it arrived. The proof is the part that gets skipped.',
    },
    'why': {
     'problem': "Companies do not have one system. They have a policy administration system, a billing system, a CRM, three spreadsheets finance maintains, and an acquisition's database. Decisions need all of it in one place, joined on keys that do not match, at a grain that nobody agrees on. ETL exists because that joining has to happen somewhere, on a schedule, repeatably, and it has to be defensible when a number is questioned.",
     'before': 'Before ETL, the warehouse was loaded by hand: an export, a script, a person who knew which order to run things in. Reporting took a week and nobody could rebuild last quarter. The first ETL tools moved that into a server with a scheduler and a mapping interface, which made it repeatable and made it a black box at the same time. The modern argument is about which half of that trade to keep.',
     'aside': 'In an interview, the questions that matter are about the load: how you make it idempotent, how you handle a delete, how you know the row count is right. Anyone can describe extract and transform. The load is where the interview is won.',
    },
    'concepts': [
     {
      'name': 'ETL and ELT: the T moved, the contract did not',
      'body': 'ETL transforms before loading, on separate hardware, so the warehouse only ever receives conformed data. ELT loads raw first and transforms inside the warehouse with SQL, so the raw record is kept and the transform is a query you can change and rerun. The trade is not about modernity. ETL gives you a smaller warehouse and a stricter gate, at the cost of a second system to operate and a transform that is hard to inspect. ELT gives you cheap iteration and a rebuildable history, at the cost of warehouse compute and the discipline of keeping raw and modelled layers apart. Most teams that say ELT still have a transformation step that must not run on raw data, so the honest description is a hybrid with the boundary drawn somewhere specific. The boundary is worth naming out loud: what is immutable, what is derived, and what a rebuild costs.',
      'code': '''-- three layers, and the boundary between them is the whole design
--
-- raw      exactly what the source sent, append only, never edited
-- staging  one row per source row, typed and deduplicated, still no business rules
-- mart     the grain a report needs, with the business rules applied

create schema if not exists raw;
create schema if not exists staging;
create schema if not exists mart;

-- raw: immutable. a rerun appends, it does not overwrite.
create table raw.orders_landing (
  ingested_at   timestamptz not null default now(),
  source_file   text        not null,
  payload       jsonb       not null
);

-- staging: typed, one row per order, latest version wins. no business rules yet.
create view staging.orders as
select distinct on (payload ->> 'order_id')
       payload ->> 'order_id'          as order_id,
       (payload ->> 'updated_at')::timestamptz as updated_at,
       (payload ->> 'total_cents')::bigint     as total_cents,
       payload ->> 'status'            as status
from raw.orders_landing
order by payload ->> 'order_id', (payload ->> 'updated_at')::timestamptz desc,
         ingested_at desc;

-- mart: the rules live here, and a rebuild is just a rerun of this select
create view mart.orders as
select order_id,
       updated_at,
       total_cents,
       status,
       status in ('shipped', 'delivered') as is_fulfilled
from staging.orders;

-- the ELT property: delete and recreate the mart from raw, and the result is
-- the same. if it is not, something in the transform is not a function of raw.''',
      'lang': 'sql',
     },
     {
      'name': 'Extract: full, incremental and change data capture',
      'body': "A full extract reads everything, every time. It is correct, simple and stops being possible at some size. An incremental extract reads what changed, using an updated_at column, a monotonically increasing id, or a watermark the job maintains. It is cheap and it silently misses rows whose changes carry an old timestamp, so it needs a lookback window and an upsert rather than an append. Change data capture reads the database's log, which sees every change including deletes and the intermediate states that a timestamp column overwrites. It is the only extract that catches deletes reliably, and it costs a connector, a topic, and an ordering problem you now own. Choose per source, and write down which one and why, because the answer changes when the source team changes their schema. The lookback window is the parameter that matters: too small and a slow transaction is missed forever, too large and the extract rereads a week every night.",
      'code': '''# an incremental extract with a lookback window and an upsert, runnable on sqlite
import sqlite3

def extract_incremental(src, dst, lookback_days=3):
    # the watermark is stored, not recomputed from the data, so a run that
    # fails does not move it
    row = dst.execute("select last_watermark from etl_state where name = 'orders'").fetchone()
    watermark = row[0] if row else "1970-01-01 00:00:00"

    # the lookback is what catches a transaction that committed late with an
    # older updated_at than the watermark
    rows = src.execute(
        "select id, total_cents, updated_at, deleted_at from orders "
        "where updated_at >= datetime(?, ?) ",
        (watermark, f"-{lookback_days} days"),
    ).fetchall()

    for order_id, total_cents, updated_at, deleted_at in rows:
        if deleted_at is not None:
            # a timestamp column cannot express a delete, so the source has to
            # expose one; if it does not, this extract cannot see deletes at all
            dst.execute("delete from stg_orders where id = ?", (order_id,))
            continue
        dst.execute(
            "insert into stg_orders (id, total_cents, updated_at) values (?, ?, ?) "
            "on conflict (id) do update set total_cents = excluded.total_cents, "
            "updated_at = excluded.updated_at "
            "where excluded.updated_at >= stg_orders.updated_at",
            (order_id, total_cents, updated_at),
        )

    newest = dst.execute("select max(updated_at) from stg_orders").fetchone()[0] or watermark
    dst.execute(
        "insert into etl_state (name, last_watermark) values ('orders', ?) "
        "on conflict (name) do update set last_watermark = excluded.last_watermark",
        (newest,),
    )
    dst.commit()
    return len(rows)

# the properties to test: run it twice, the second run writes nothing new;
# backdate a row's updated_at, and the lookback still picks it up.''',
      'lang': 'python',
     },
     {
      'name': 'Transform: the staging area, the grain and the business rules',
      'body': 'The transform is where the business rules live, which is why it is the part that gets argued about and the part that nobody documents. Three things make it reviewable. A staging area where each source lands in its own shape, unchanged, so a rule can be traced to an input. A stated grain per target table, because a transform that changes the grain halfway through produces double counted numbers that look plausible. And business rules as named, tested expressions rather than inline case statements, so the definition of an active policy exists once and can be pointed at in a meeting. The failure mode is a transform that is correct on the day it is written and wrong a year later, because a rule changed in a meeting and the code did not. Write the grain as a comment above the model and enforce it with a uniqueness test on the key, because a grain nobody asserts is a grain that quietly changes.',
      'code': '''-- the grain is stated, the rules are named, and a join cannot multiply rows
--
-- grain: one row per claim per policy version, at the claim's last update
create view staging.claims as
select claim_id,
       policy_id,
       max(updated_at) as updated_at
from raw.claims_landing
group by claim_id, policy_id;

create view mart.claim_facts as
with latest as (
  select c.claim_id, c.policy_id, c.updated_at,
         (l.payload ->> 'status')      as status,
         (l.payload ->> 'incurred_cents')::bigint as incurred_cents,
         (l.payload ->> 'closed_at')   as closed_at
  from staging.claims c
  join raw.claims_landing l
    on l.payload ->> 'claim_id' = c.claim_id
   and (l.payload ->> 'updated_at')::timestamptz = c.updated_at
),
rules as (
  select claim_id, policy_id, updated_at, status, incurred_cents,
         -- the business rule, named and used once
         (status in ('open', 'pending') and closed_at is null) as is_active,
         (status = 'denied')                                   as is_denied,
         incurred_cents >= 1000000                             as is_large_loss
  from latest
)
select * from rules;

-- the uniqueness assertion: if this returns rows, the grain is broken and
-- every sum downstream is inflated
select claim_id, policy_id, count(*) as rows_per_key
from mart.claim_facts
group by claim_id, policy_id
having count(*) > 1;''',
      'lang': 'sql',
     },
     {
      'name': 'Load: inserts, upserts and slowly changing dimensions',
      'body': "The load is where correctness is decided, and it is the stage people think about least. An insert makes the job non idempotent: every retry and every rerun adds rows. An upsert on the natural key converges, and needs a rule for which version wins, usually the latest updated_at with a tie break on ingestion order. A slowly changing dimension is the same problem with history: type 1 overwrites the attribute, type 2 closes the old row and inserts a new one with validity dates, type 3 keeps a previous value in a column. The choice is a business question, because it decides whether a report for last month uses last month's region or today's. Whatever you choose, the load must handle the delete, or the warehouse keeps a row the source removed. Type 2 is the default for anything a historical report groups by, and type 1 for a value that is only ever a correction.",
      'code': '''-- type 2 dimension: close the changed row, insert the new version, in one
-- transaction, so a report for any past date can find the version in force
begin;

-- 1. close the current version of every customer whose attributes changed
update dim_customer d
   set valid_to = now(), is_current = false
from staging.customer s
where s.customer_id = d.customer_id
  and d.is_current
  and (s.region is distinct from d.region or s.segment is distinct from d.segment);

-- 2. insert the new version for those customers, and for new customers
insert into dim_customer (customer_id, region, segment, valid_from, valid_to, is_current)
select s.customer_id, s.region, s.segment, now(), 'infinity', true
from staging.customer s
left join dim_customer d
       on d.customer_id = s.customer_id and d.is_current
where d.customer_id is null
   or s.region is distinct from d.region
   or s.segment is distinct from d.segment;

commit;

-- the facts join on the version that was in force at the event time, not the
-- version that is current today
select f.order_id, f.ordered_at, c.region
from fact_orders f
join dim_customer c
  on c.customer_id = f.customer_id
 and f.ordered_at >= c.valid_from
 and f.ordered_at <  c.valid_to;

-- a soft delete in the source becomes a closed version here, not a missing row:
-- the report for last month still needs to find it.''',
      'lang': 'sql',
     },
     {
      'name': 'Testing and reconciliation: how you know the load was right',
      'body': 'Every ETL conversation that ends badly ends with the same sentence: it ran, so we thought it worked. Four checks turn a run into evidence. Row count reconciliation between source and target, with a tolerance and a reason for it. Control totals: a sum of a money column on both sides, which catches rows that arrived with the wrong value rather than not at all. Key checks: uniqueness on the target grain, and an anti join for foreign keys that do not resolve. And a freshness check against the promise. Those four catch the overwhelming majority of real failures, and they are cheap because they are queries. What they do not catch is a business rule that is wrong in the same way on both sides, which is why the rules also need tests with hand-checked expected values. Run the checks as part of the job and fail it, because a check whose result nobody reads is documentation.',
      'code': '''# the four checks, run against the target after every load
def reconcile(src, dst, run_date):
    failures = []

    # 1. row count, with a tolerance and a stated reason for it
    s = src.execute("select count(*) from orders where date(updated_at) <= ?", (run_date,)).fetchone()[0]
    t = dst.execute("select count(*) from stg_orders where date(updated_at) <= ?", (run_date,)).fetchone()[0]
    if abs(s - t) > max(5, s * 0.001):
        failures.append(f"row count: source {s}, target {t}")

    # 2. control total: catches rows that arrived with the wrong value
    s_sum = src.execute("select coalesce(sum(total_cents), 0) from orders where date(updated_at) <= ?", (run_date,)).fetchone()[0]
    t_sum = dst.execute("select coalesce(sum(total_cents), 0) from stg_orders where date(updated_at) <= ?", (run_date,)).fetchone()[0]
    if s_sum != t_sum:
        failures.append(f"control total: source {s_sum}, target {t_sum}")

    # 3. key checks: uniqueness on the grain, and orphans
    dupes = dst.execute(
        "select id, count(*) c from stg_orders group by id having c > 1"
    ).fetchall()
    if dupes:
        failures.append(f"duplicate keys: {dupes[:5]}")
    orphans = dst.execute(
        "select count(*) from fact_orders f "
        "left join stg_orders o on o.id = f.order_id where o.id is null"
    ).fetchone()[0]
    if orphans:
        failures.append(f"orphan facts: {orphans}")

    # 4. freshness against the promise the pipeline makes
    latest = dst.execute("select max(updated_at) from stg_orders").fetchone()[0]
    if not latest or latest < run_date:
        failures.append(f"stale: latest row is {latest}, run date is {run_date}")

    return failures

# the job fails on a non-empty list. what these checks cannot catch is a rule
# that is wrong on both sides, so the rules also get tests with hand-checked
# expected values from a spreadsheet someone signed off.''',
      'lang': 'python',
     },
     {
      'name': 'Orchestration: schedules, dependencies and reruns',
      'body': 'An ETL job is rarely one job. It is a graph, and the graph has to run in order, retry what failed, and be re-runnable for a past date. The schedule is the least interesting part of that. The parts that decide whether you sleep are the logical date, which must be a parameter rather than the current time, the concurrency limit, so a backfill cannot starve the nightly run, and the retry policy, which must be bounded and idempotent because a retry that is not safe is worse than a failure. Modern orchestrators express all three; cron does not, which is why the job that started as a shell script becomes a scheduler migration. The other requirement is a record of what ran: a run table with a status per logical date turns "did it run" into a query, and makes a rerun a decision rather than a guess.',
      'code': '''# the shape an orchestrator gives you, written out so the contract is visible
import datetime as dt

RUNS = {}   # in an orchestrator this is the scheduler's own run table

# the steps are plain functions that take the logical date; stubbed here so the
# control flow is the point
def extract(logical_date):
    return 0

def transform(logical_date):
    return None

def load(logical_date):
    return 1000

def reconcile(logical_date):
    return []

def run(logical_date, force=False):
    key = logical_date.isoformat()
    state = RUNS.get(key, {"status": "pending"})

    # a rerun is a decision, not an accident
    if state["status"] == "success" and not force:
        return f"{key}: already succeeded, use force to rerun"
    if state["status"] == "running":
        return f"{key}: already running, refusing to start a second copy"

    RUNS[key] = {"status": "running", "attempts": state.get("attempts", 0) + 1}
    try:
        # every step takes the logical date, never today()
        extract(logical_date)
        transform(logical_date)
        loaded = load(logical_date)
        failures = reconcile(logical_date)
        if failures:
            raise RuntimeError("; ".join(failures))
        RUNS[key] = {"status": "success", "rows": loaded, "attempts": RUNS[key]["attempts"]}
    except Exception as exc:
        RUNS[key] = {"status": "failed", "error": str(exc), "attempts": RUNS[key]["attempts"]}
        raise
    return RUNS[key]

# a backfill is the same function over a range, with the concurrency capped so
# the nightly run still gets its slot
def backfill(start, end, max_parallel=2):
    day = start
    while day <= end:
        try:
            run(day, force=False)
        except Exception as exc:
            print(f"{day}: {exc}")     # keep going, the run table records it
        day += dt.timedelta(days=1)

# the three properties: idempotent steps, a logical date parameter, and a run
# table that says what happened per date. cron gives you none of them.''',
      'lang': 'python',
     },
     {
      'name': 'The tools: Informatica, Matillion, Glue, dbt and what they assume',
      'body': 'The tools differ in where they put the transform and what they assume about the warehouse. Informatica PowerCenter is the classic enterprise ETL: mappings, sessions, workflows, a server that runs the transform before the load, and a metadata layer that is the real product. Matillion and similar warehouse-native tools assume the warehouse does the work: jobs of components that compile to SQL, orchestration inside the same tool. AWS Glue assumes you are in AWS and gives you crawlers, a catalogue and Spark jobs, which is convenient until the job is small and Spark is the wrong size for it. dbt assumes the load already happened: it is the T in ELT, models and tests in SQL, with the orchestration left to something else. Picking one is picking which assumption you can live with. The honest test is where your data and your team already are: a Spark job over 20 MB is a cost with no benefit, and a hand-rolled cron plus SQL is a maintenance bill you will pay in a year.',
      'code': '''-- dbt's assumption, made visible: the load already happened, this is the T.
-- models/staging/stg_orders.sql
{{ config(materialized='view') }}

with source as (
    select * from {{ source('raw', 'orders_landing') }}
),

deduped as (
    select distinct on (payload ->> 'order_id')
           payload ->> 'order_id'                     as order_id,
           (payload ->> 'updated_at')::timestamptz    as updated_at,
           (payload ->> 'total_cents')::bigint        as total_cents
    from source
    order by payload ->> 'order_id', (payload ->> 'updated_at')::timestamptz desc
)

select * from deduped

-- models/staging/schema.yml: the tests are part of the model, not an afterthought
--
-- version: 2
-- models:
--   - name: stg_orders
--     columns:
--       - name: order_id
--         tests: [unique, not_null]
--       - name: total_cents
--         tests:
--           - not_null
--           - dbt_utils.expression_is_true:
--               expression: ">= 0"
--
-- what dbt does not give you: the extract, the load, or a scheduler. it assumes
-- something else put the raw data there and something else runs the models.''',
      'lang': 'sql',
     },
     {
      'name': 'What ETL looks like in a real project, and when it is the wrong shape',
      'body': 'A real project starts with one source, one target table, and a question a person needs answered on Monday. It becomes twelve sources and forty tables because each answer raised another question, and the thing that decides whether it survives is not the tool. It is whether the grain is written down, whether the load is idempotent, whether the checks fail, and whether a person other than the author can add the thirteenth source without breaking the first twelve. ETL is the wrong shape when the need is a single query on a system of record, when the data is small enough for a spreadsheet or a local database, or when the latency required is seconds and the batch job is being bent into a streaming system one retry at a time. The signal that you have crossed into needing one is that two people are reconciling the same numbers by hand in different spreadsheets.',
      'code': '''-- the "one query on the system of record" that did not need a pipeline
select p.plan_name,
       count(*)                     as active_policies,
       sum(p.premium_cents) / 100.0 as premium
from policy p
where p.status = 'active'
group by p.plan_name
order by premium desc;

-- that query is the correct answer to Monday's question. the pipeline becomes
-- the right answer when the question turns into:
--   the same numbers, every morning, without a person running them
--   joined to claims data from a system this database cannot reach
--   with a history so last quarter can be compared to this one
--
-- the checks that decide whether the pipeline survives its second year:
select 'grain written down' as check_name,
       count(*) filter (where pk_columns is null) as failing_objects
from information_schema.tables
where table_schema = 'mart'
union all
select 'idempotent load', count(*)
from etl_run
where logical_date = current_date and attempts > 1 and status = 'success'
union all
select 'checks that fail', count(*)
from etl_check_result
where run_date = current_date and passed = false;''',
      'lang': 'sql',
     },
     {
      'name': 'Late-arriving and out-of-order data',
      'body': "Real sources deliver late and out of order: a store that was offline for a day uploads yesterday's sales today, a partner sends a correction with an older timestamp, a CDC stream replays a partition. A pipeline that assumes arrival order produces reports that are wrong for a window and then silently right, which is worse than consistently wrong because nobody notices the fix. The defence has a shape: partition the fact table by event date rather than load date, so a late row lands in the partition it belongs to; reprocess a closed window rather than only today, which is the lookback again; and make the aggregation a full recompute of the affected window instead of an increment, because an increment cannot subtract the row that arrived late. Then declare the watermark: how late a row can be before it is quarantined rather than absorbed, so a two-year-old correction does not silently rewrite a closed quarter.",
      'code': '''-- a late row lands in its own event date, and the window is recomputed rather
-- than incremented, because an increment cannot subtract what arrived late
create table fact_sales (
  sale_id      text        not null,
  event_date   date        not null,      -- the day it happened, not the day it loaded
  store_id     text        not null,
  amount_cents bigint      not null,
  ingested_at  timestamptz not null default now(),
  primary key (sale_id, event_date)       -- partition key is the event date
) partition by range (event_date);

-- the daily aggregate is a full recompute of the affected window, so a late
-- row for the 3rd corrects the 3rd when it arrives on the 5th
insert into agg_daily_sales (event_date, store_id, amount_cents, recomputed_at)
select event_date, store_id, sum(amount_cents), now()
from fact_sales
where event_date between date '2026-01-01' and date '2026-01-07'   -- the window
group by event_date, store_id
on conflict (event_date, store_id) do update
   set amount_cents = excluded.amount_cents,
       recomputed_at = excluded.recomputed_at;

-- the watermark: how late is too late. a row older than the closed period is
-- quarantined rather than absorbed, so a closed quarter cannot change silently
insert into quarantine_sales (sale_id, event_date, reason, payload)
select s.sale_id, s.event_date, 'beyond_watermark', to_jsonb(s)
from staging.sales s
where s.event_date < current_date - interval '90 days';

-- and the report has to say which period is still open, so a reader knows that
-- last week's number can still move and last quarter's cannot.''',
      'lang': 'sql',
     },
     {
      'name': 'Error handling and quarantine',
      'body': 'The default error handling in a batch job is to fail the run, which is right for a schema change and wrong for one malformed row among a million. The pattern that works is a quarantine: a bad row is written to a separate table with its raw payload, the reason, and the run it came from, and the run continues. That keeps the pipeline moving while preserving the evidence, and it turns a mystery into a queue someone can work. The rules that make it safe: quarantine on validation failures only, and still fail the run on structural problems such as a missing table or a changed type, because continuing there produces a load of nulls. Cap the quarantine rate, so a run that quarantines 40 percent of its rows fails instead of succeeding with a number nobody should trust. And drain the queue, because a quarantine table nobody reads is a silent data loss with extra steps.',
      'code': '''# quarantine the row, fail the run, and cap the rate so a bad day is visible
class QuarantineFull(RuntimeError):
    pass

def load_rows(rows, dst, max_rate=0.05):
    good, bad = 0, 0

    for row in rows:
        try:
            if row.get("order_id") is None:
                raise ValueError("missing order_id")
            total = int(row["total_cents"])
            if total < 0:
                raise ValueError(f"negative total: {total}")
            dst.execute(
                "insert into stg_orders (id, total_cents, updated_at) values (?, ?, ?) "
                "on conflict (id) do update set total_cents = excluded.total_cents",
                (row["order_id"], total, row["updated_at"]),
            )
            good += 1
        except (KeyError, TypeError, ValueError) as exc:
            bad += 1
            dst.execute(
                "insert into quarantine_orders (payload, reason, quarantined_at) "
                "values (?, ?, datetime('now'))",
                (repr(row), str(exc)),
            )

    total = good + bad
    if total and bad / total > max_rate:
        # a structural problem, not a bad row: fail so someone looks
        raise QuarantineFull(f"{bad}/{total} rows quarantined, over the {max_rate:.0%} cap")
    dst.commit()
    return {"loaded": good, "quarantined": bad}

# what this deliberately does not do: swallow a missing column. a schema change
# fails every row, so the rate cap trips and the run fails with a reason that
# names the column, instead of loading a million nulls successfully.''',
      'lang': 'python',
     },
     {
      'name': 'Security and PII',
      'body': 'A warehouse accumulates the most sensitive data an organisation has, and it does so quietly: a column added for a support use case, a raw payload kept because it was easier, a test extract copied from production. The controls that matter are boring. Keep the raw layer access-restricted, because it is the layer with everything in it, and give analysts the mart where fields have already been dropped, hashed or masked. Classify columns as they land, so a new column with an email in it is a decision rather than a surprise, and apply masking at the view layer rather than in every query. Hash identifiers with a salt that is not in the warehouse, so a hash cannot be reversed by hashing a guessed email. And keep the retention rule real: a raw payload table with three years of form data is a liability with a query interface, and deleting from a partitioned table by date is the only way that stays cheap.',
      'code': r'''-- masking at the view layer, so an analyst never sees the raw column
create table raw.customers_landing (
  ingested_at timestamptz not null default now(),
  payload     jsonb       not null
);

-- the mart view is the only thing analysts can read
-- (digest() comes from the pgcrypto extension)
create view mart.customers as
select payload ->> 'customer_id'                                as customer_id,
       lower(payload ->> 'email')                               as email,       -- key
       regexp_replace(payload ->> 'email', '^.*@', '')          as email_domain,
       regexp_replace(payload ->> 'phone', '^(\+91)?[0-9]{2}', '+91XXXXXXXX')
                                                                as phone_masked,
       encode(digest(payload ->> 'pan', 'sha256'), 'hex')       as pan_hash,
       payload ->> 'city'                                       as city,
       (payload ->> 'created_at')::timestamptz                  as created_at
from raw.customers_landing;

-- access is granted on the view, never on raw
revoke all on raw.customers_landing from role_analyst;
grant select on mart.customers to role_analyst;

-- retention: delete by partition, which is the only cheap delete at scale
create table raw.events_landing (
  ingested_at timestamptz not null default now(),
  payload     jsonb       not null
) partition by range (ingested_at);

drop table if exists raw.events_landing_2025_01;   -- the whole month, in one go

-- the two mistakes worth naming: a hash with no salt, which is reversible by
-- hashing a guessed email, and a raw table kept "just in case", which is the
-- liability with a query interface.''',
      'lang': 'sql',
     },
     {
      'name': 'Monitoring and SLAs',
      'body': "A pipeline's promise is a time and a shape: the numbers for yesterday are in the table by 06:00, complete, and within a known range. Monitoring is what turns that promise into something you can be held to, and it has three layers. Freshness: when did data last arrive, and is that later than the promise. Volume: rows per period against the same period last week, because a 40 percent drop is a broken extract and a 400 percent rise is a duplicated join. And schema: the columns and types you depend on still exist, checked at the start of the run rather than discovered halfway. Alert on the promise rather than on the process, so a run that is slow but finishes before 06:00 is not a page, and a run that succeeds but loads zero rows is. Put the SLA in the table too: a row per run with the promised time and the actual time is what makes the monthly review a query instead of an argument.",
      'code': '''-- the run log is the SLA: promised time, actual time, and whether it held
create table etl_run (
  pipeline       text        not null,
  logical_date   date        not null,
  promised_at    timestamptz not null,
  started_at     timestamptz,
  finished_at    timestamptz,
  status         text        not null,      -- running, success, failed
  rows_loaded    bigint,
  primary key (pipeline, logical_date)
);

-- 1. freshness: is the promise already broken, or about to be
select pipeline, logical_date, promised_at, finished_at,
       finished_at - promised_at as lateness,
       case
         when status = 'success' and finished_at <= promised_at then 'met'
         when status = 'success'                          then 'late'
         when now() > promised_at                         then 'breached'
         else 'in flight'
       end as sla
from etl_run
where logical_date >= current_date - 7
order by logical_date desc;

-- 2. volume: today against the same weekday last week, which catches both a
-- broken extract and a duplicated join
with daily as (
  select event_date, count(*) as rows
  from fact_sales
  where event_date >= current_date - 14
  group by event_date
)
select d.event_date, d.rows, p.rows as same_day_last_week,
       round(100.0 * (d.rows - p.rows) / nullif(p.rows, 0), 1) as pct_change
from daily d
join daily p on p.event_date = d.event_date - 7
where abs(100.0 * (d.rows - p.rows) / nullif(p.rows, 0)) > 30;

-- 3. schema: fail at the start of the run, not halfway through
select column_name, data_type
from information_schema.columns
where table_schema = 'staging' and table_name = 'orders'
order by ordinal_position;

-- alert on the promise, not the process: a slow run that still lands before
-- 06:00 is not a page, and a successful run that loaded zero rows is.''',
      'lang': 'sql',
     },
    ],
    'worked': [
     {
      'title': 'The load where every count matched and the money was wrong',
      'problem': 'A nightly load of invoice lines from a billing system into the warehouse reconciles perfectly on row count. Finance says the total is 4 percent off. The job is green, and has been for months.',
      'steps': [
       {
        'text': 'Add the control total, which is the check that a count cannot make.',
        'code': '''select count(*) c, sum(amount) a from billing.invoice_line where ds='2026-12-20';
-- 184,203   9,412,880.55
select count(*) c, sum(amount) a from dw.invoice_line where ds='2026-12-20';
-- 184,203   9,037,565.31     <- same rows, different money''',
        'lang': 'sql',
       },
       {
        'text': 'Find the rows that differ, by joining on the key and comparing the value.',
        'code': '''select s.invoice_line_id, s.amount src, t.amount tgt
from billing.invoice_line s join dw.invoice_line t using (invoice_line_id)
where s.ds='2026-12-20' and abs(s.amount - t.amount) > 0.01 limit 5;
-- 991,204   118.40   127.87     <- ratio 1.08''',
        'lang': 'sql',
       },
       {
        'text': 'Look for the unit change, which is what a constant ratio means.',
        'code': '''select currency, count(*), sum(amount) from billing.invoice_line
where ds='2026-12-20' group by 1;
-- EUR  4,102  481,204.00
-- the transform casts amount to decimal and never converts the currency''',
        'lang': 'sql',
       },
       {
        'text': 'Convert in the transform, with the rate stored as data rather than a constant in code.',
        'code': '''select l.invoice_line_id,
       l.amount * coalesce(r.rate_to_usd, 1) as amount_usd,
       l.currency, r.rate_date
from staging.invoice_line l
left join ref.fx_rate r on r.currency = l.currency and r.rate_date = l.ds;''',
        'lang': 'sql',
       },
       {
        'text': 'Make the reconciliation a gate, so the next unit change fails the load instead of the meeting.',
        'code': '''# control total with a tolerance, per currency, before the load commits
for cur in ("USD", "EUR", "GBP"):
    s, t = totals("staging.invoice_line", "dw.invoice_line", ds, cur)
    assert abs(s - t) < 0.005 * s, f"{cur}: {s} vs {t}"''',
        'lang': 'python',
       },
      ],
      'final': 'A constant ratio found in a value comparison, a currency conversion added with rates as data, and a per-currency control total that stops the load.',
     },
     {
      'title': 'The policies that stayed active after they were cancelled',
      'problem': 'A dashboard shows 3,000 policies active that the policy administration system has cancelled. The load runs nightly and reports success. Nobody notices until a renewal campaign contacts people who left.',
      'steps': [
       {
        'text': 'Compare counts between source and warehouse on the active set, not the whole table.',
        'code': '''select count(*) from pas.policy where status = 'A';           -- 142,004
select count(*) from dw.policy where status = 'A';           -- 145,006''',
        'lang': 'sql',
       },
       {
        'text': 'Check whether the source ever deletes, which decides whether a timestamp extract can be correct at all.',
        'code': '''-- the source hard deletes cancelled policies after 30 days
select count(*) from pas.policy_audit where action = 'DELETE' and ts > current_date - 30;
-- 3,102''',
        'lang': 'sql',
       },
       {
        'text': 'Move that source to change data capture, so the delete arrives as an event instead of being invisible.',
        'code': '''# debezium on postgres, one topic for pas.policy, op codes c/u/d
# the merge handles d explicitly, which a timestamp extract cannot
MERGE INTO dw.policy t USING staged s ON t.policy_id = s.policy_id
WHEN MATCHED AND s.op = 'd' THEN DELETE
WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE SET *
WHEN NOT MATCHED AND s.op <> 'd' THEN INSERT *;''',
        'lang': 'sql',
       },
       {
        'text': 'Add the reconciliation that would have caught it: source and warehouse counts per status, nightly.',
        'code': '''select s.status, s.c, t.c from
  (select status, count(*) c from pas.policy group by 1) s
  full outer join (select status, count(*) c from dw.policy group by 1) t
  using (status)
where s.c is distinct from t.c;''',
        'lang': 'sql',
       },
      ],
      'final': 'A 3,000 row divergence traced to deletes that a timestamp extract cannot see, a CDC feed that carries them, and a per-status reconciliation that fails when they diverge again.',
     },
     {
      'title': 'The night the load ran twice and the fact table doubled',
      'problem': 'A deployment restarted the ETL job at 01:20, ten minutes after it had already finished. The fact table has two copies of every row for that day. The dashboard doubles, and a daily active users number is in a board deck before anyone checks.',
      'steps': [
       {
        'text': 'Prove the duplication, and its shape, before changing anything.',
        'code': '''select ds, count(*) rows, count(distinct invoice_line_id) keys
from dw.invoice_line group by 1 order by 1 desc limit 3;
-- 2026-12-20  368,406  184,203     <- exactly double''',
        'lang': 'sql',
       },
       {
        'text': 'Read the load. An insert with no key is the mechanism; the restart is only the trigger.',
        'code': '''# the load
df.write.mode("append").insertInto("dw.invoice_line")''',
        'lang': 'python',
       },
       {
        'text': 'Make the load an upsert on the natural key, so a rerun converges.',
        'code': '''MERGE INTO dw.invoice_line t USING staged s
ON t.invoice_line_id = s.invoice_line_id
WHEN MATCHED THEN UPDATE SET *
WHEN NOT MATCHED THEN INSERT *;''',
        'lang': 'sql',
       },
       {
        'text': 'Delete the duplicated rows for the affected day and rebuild that partition from the source.',
        'code': '''delete from dw.invoice_line where ds = '2026-12-20';
-- then rerun the job for ds=2026-12-20, which is now safe to do''',
        'lang': 'sql',
       },
       {
        'text': 'Add the uniqueness assertion and the fingerprint test, so the next restart is boring.',
        'code': '''select count(*) from (select invoice_line_id from dw.invoice_line
where ds='2026-12-20' group by 1 having count(*)>1);      -- must be 0
# and in CI: load the same fixture twice, compare count and sum''',
        'lang': 'sql',
       },
      ],
      'final': 'A doubled fact table traced to an append, an upsert that makes the rerun safe, a partition rebuilt, and a uniqueness check that runs before the load commits.',
     },
     {
      'title': 'The ETL job that got slower after it moved to the warehouse',
      'problem': 'A four hour ETL job on a dedicated server is rewritten as ELT inside the warehouse. It now takes six hours and the warehouse bill triples, because every step materialises a full table and the transform re-reads it.',
      'steps': [
       {
        'text': 'Measure per step, because the total hides which statement is expensive.',
        'code': '''-- warehouse query history, by statement, for the ETL window
select query_text, total_elapsed_time/1000 as seconds, rows_produced
from query_history where start_time > current_date - 1
order by seconds desc limit 10;''',
        'lang': 'sql',
       },
       {
        'text': 'Find the step that reads the whole table to change one column, which is the usual cost in a naive ELT rewrite.',
        'code': '''-- six statements each scanning 400M rows to add one derived column
create or replace table step3 as select *, amount*1.08 as amount_gross from step2;''',
        'lang': 'sql',
       },
       {
        'text': 'Collapse the steps into one statement, so the warehouse optimises the whole transform instead of six materialisations.',
        'code': '''create or replace table dw.invoice_line as
with staged as (select * from bronze.invoice_line where ds = '{{ ds }}'),
     fx as (select currency, rate_to_usd from ref.fx_rate where rate_date = '{{ ds }}')
select s.invoice_line_id, s.invoice_id, s.amount * coalesce(f.rate_to_usd, 1) as amount_usd,
       s.amount, s.currency, current_timestamp() as loaded_at
from staged s left join fx f using (currency)
qualify row_number() over (partition by s.invoice_line_id order by s.updated_at desc) = 1;''',
        'lang': 'sql',
       },
       {
        'text': 'Make it incremental on the day partition, so a normal night transforms one day instead of the history.',
        'code': '''-- delete and insert the partition, or merge on the key with a ds filter
delete from dw.invoice_line where ds = '{{ ds }}';
insert into dw.invoice_line select ... where ds = '{{ ds }}';''',
        'lang': 'sql',
       },
       {
        'text': 'Check the bill against the runtime, because a faster job that runs on a bigger warehouse is not a saving.',
        'code': '''# before: 6h on a medium warehouse, 4 statements per run
# after:  40 min on a small warehouse, 1 statement per run
# credits per run: 18 -> 2.4, recorded beside the job's schedule''',
        'lang': 'bash',
       },
      ],
      'final': 'Six full table scans collapsed into one statement, an incremental partition load, and a credit comparison that shows the rewrite actually saved money.',
     },
    ],
    'mistakes': [
     {
      'title': 'Appending to a fact table',
      'wrong': 'insert into dw.invoice_line select * from staging.invoice_line;',
      'right': '''MERGE INTO dw.invoice_line t USING staging.invoice_line s
ON t.invoice_line_id = s.invoice_line_id
WHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *;''',
      'why': 'An append is what every tutorial shows and it makes the job non idempotent, so a retry, a restart after a deploy, or a backfill adds a second copy of the same rows. The dashboard doubles and the number is plausible enough to reach a meeting. You find it as a row count that is an exact multiple of the distinct key count. Load with a merge on the natural key, or delete and insert the partition, and prove it by running the same load twice and comparing a fingerprint.',
     },
     {
      'title': 'Joining a dimension that has more than one row per key',
      'wrong': 'select c.*, p.region from claims c join policy p on c.policy_id = p.policy_id;',
      'right': '''-- dedupe the dimension to its grain first, then assert the join did not fan out
with p as (select * from policy qualify row_number()
           over (partition by policy_id order by updated_at desc) = 1)
select c.*, p.region from claims c left join p using (policy_id);''',
      'why': "A dimension with two rows for one key turns a join into a multiplication, and the output is a valid table with plausible values that is 8 percent too large. Nothing errors, because a fan out is a correct SQL result of a wrong assumption. You find it as a total that disagrees with a system of record, or as a row count higher than the fact table's. Dedupe to the declared grain before the join, and check the row count on both sides.",
     },
     {
      'title': 'Assuming the source never deletes',
      'wrong': '# incremental extract on updated_at, and the target only ever inserts or updates',
      'right': '''# CDC from the log, with an explicit delete in the merge
WHEN MATCHED AND s.op = 'd' THEN DELETE''',
      'why': 'A timestamp extract cannot see a delete: the row is gone, so there is no updated_at to read. The warehouse keeps it forever, and a cancelled policy or a refunded payment stays visible in a report that people act on. You find it as a source and target count that diverge on a status, growing slowly. Use CDC where deletes matter, or a periodic full reconcile that removes keys the source no longer has.',
     },
     {
      'title': 'Reconciling on row count alone',
      'wrong': 'assert src_count == tgt_count, "load failed"',
      'right': '''assert src_count == tgt_count
assert abs(src_sum - tgt_sum) < 0.005 * src_sum    # control total
assert dupes == 0 and orphans == 0''',
      'why': 'A count proves the rows arrived, not that they arrived with the right values. A currency that was not converted, a cast that truncated a decimal, a mapping that picked the wrong column: all of those pass a count check and fail a total. You find it as a count that reconciles and a number that finance disputes. Reconcile on count, on a control total for each money column, on key uniqueness, and on foreign keys that resolve.',
     },
     {
      'title': 'Letting the job read the current time instead of its logical date',
      'wrong': 'where updated_at >= current_date - 1',
      'right': "where updated_at >= '{{ ds }}'::date - 1 and updated_at < '{{ ds }}'::date",
      'why': "A job that filters on the current date cannot be rerun for a past day, and a backfill writes today's data into every partition it touches. It also produces a moving target: the same run at 01:00 and at 03:00 loads different rows, so a failure is not reproducible. You find it as a backfill that changes the wrong days, or as a partition whose contents differ from a rebuild. Take the date as a parameter, use it in every filter, and make the job's output a function of that parameter alone.",
     },
    ],
    'interview': [
     {
      'q': 'ETL or ELT? How do you decide?',
      'a': 'It depends on where the transform is cheapest to own. ETL keeps the warehouse clean and puts the transform in a separate system, which suits regulated data, tight warehouse capacity, or a team that already operates that tool. ELT keeps the raw record and makes the transform a query inside the warehouse, which suits iteration, auditability and a team that writes SQL. The decision is not about modernity, and most real stacks are hybrids: raw lands as is, a silver layer conforms it, and the business rules live in the last step. What I avoid is a transform that runs on raw data with no stated grain, because that is how you get a number nobody can rebuild.',
     },
     {
      'q': 'How do you extract from a source that updates rows in place?',
      'a': "If the source has a reliable updated_at, an incremental extract with a watermark and a lookback window, written as an upsert rather than an append. The lookback covers late updates and clock differences; the upsert makes the overlap harmless. If the source deletes rows, a timestamp extract cannot see that, so I move that source to change data capture from the log, or add a periodic full reconcile that removes keys the source no longer has. Either way I monitor the lag between the source's newest change and what has landed, because a source that stops changing looks identical to a pipeline that stopped working.",
     },
     {
      'q': 'Walk me through loading a dimension that changes over time.',
      'a': "First decide what the business needs: type 1 overwrite if history does not matter, type 2 with validity dates if a report for last month must use last month's attributes, type 3 only if there is exactly one previous value worth keeping. Then implement it as two statements: close the current row when an attribute changed, and insert a new current row for changed and new keys. The traps are the key that changes (which breaks a type 2 unless you have a surrogate), the attribute that changes back and forth in one day, and the delete, which needs its own handling. And I test it by reloading the same day twice and checking the row count does not grow.",
     },
     {
      'q': 'The row count reconciles and finance says the total is wrong. What do you do?',
      'a': 'Add the control total, which is the check that was missing: sum the money columns on both sides for the same period and compare within a tolerance. A constant ratio between them is a unit or currency problem, a small consistent gap is a rounding or cast problem, and a large one is a mapping that picked the wrong column. Then find the differing rows by joining on the key and comparing values, which turns the aggregate gap into a handful of examples. And then make that control total a gate in the pipeline, because a reconciliation that runs in a notebook is a one-time discovery, not a control.',
     },
     {
      'q': 'How do you make an ETL job re-runnable for a past date?',
      'a': 'The date has to be a parameter that every filter uses, never the current time. Then the load has to be idempotent for that date: a merge on the key, or a delete and insert of the partition. Then the job has to be resumable, so a failure at step four does not redo step one, which means the state is recorded per step and per date. With those three, a backfill is a command with a start and end date rather than a project. Without them, a backfill is a careful manual process that someone does at the weekend, which is the same as not having one.',
     },
     {
      'q': 'A source team tells you they are adding two columns and dropping one. What happens in your pipeline?',
      'a': 'If the pipeline selects named columns, the added ones are ignored and the dropped one fails the job with a clear error, which is the good outcome. If it selects star, the added columns appear downstream and the dropped one breaks something later, or worse, gets filled with nulls and keeps running. So I keep explicit column lists at the boundary that matters, allow additive change in the raw layer where schema evolution is cheap, and treat a rename as a breaking change with a deprecation window. And I ask the source team for the change before it ships, because a five minute conversation beats a weekend.',
     },
     {
      'q': 'How would you monitor an ETL pipeline in production?',
      'a': 'Four things, all as queries. Freshness of each target table against its promise. Row count against the same weekday last week, with a band, which catches empty and partial loads. Reconciliation against the source on count and a control total, which catches wrong values. And a count of successful runs per job per day, which catches the schedule that stopped firing. On top of those, the run manifest: which code version, which parameters, what rows read and written. That last one is what turns an incident into a diagnosis rather than an investigation.',
     },
     {
      'q': 'What is the difference between ETL and a data pipeline, in your usage?',
      'a': 'ETL is a shape: three named stages with the transform before the load. A pipeline is the general case: any graph of jobs that moves data, including streaming, including reverse ETL back into operational systems, including the ELT variant. In practice I use ETL when I mean the classic batch load into a warehouse, and pipeline when I mean the whole thing including orchestration, checks and the raw layer. The interview risk is using the words as if they were different technologies, when the difference is where the transform runs.',
     },
     {
      'q': 'You inherit an ETL job that takes six hours and nobody knows why. Where do you start?',
      'a': 'With the per step timings, because the total is not actionable. In a warehouse that is query history; in a dedicated tool it is the session log. That usually names one statement that scans a full table to change one column, or a step that rebuilds history nightly. Then I look at the transform: six materialisations that could be one statement, a join to a dimension with the wrong grain, a full refresh where a partition would do. I fix the biggest one, measure, and repeat, keeping a record of the duration so the next person does not have to rediscover it.',
     },
     {
      'q': 'Design the ETL for claims data from three policy administration systems into one warehouse.',
      'a': 'Land each source separately and unchanged, with its own extract method: CDC where deletes matter, incremental with a lookback where they do not. Conform into one claim table with a stated grain of one row per claim, with source system recorded as a column, and a policy dimension deduplicated to one row per policy with type 2 history if the business needs it. Then the facts: claims, claim lines, payments, each at its own grain. Checks per stage: count and control total against each source, uniqueness on the key, foreign keys resolving to the dimension, freshness. Orchestration that passes the date, retries with backoff, and a backfill that is a command. And a data catalogue entry per table naming the owner, the grain and the freshness promise.',
     },
     {
      'q': 'How do you handle a row that arrives two days late for a closed day?',
      'a': 'Land it in the partition for its event date rather than the load date, and recompute the affected window instead of incrementing, because an increment cannot subtract what arrived late. Then apply the watermark: a row older than the closed period is quarantined rather than absorbed, so a closed quarter cannot change silently, and the report says which periods are still open.',
     },
     {
      'q': 'One row in a million is malformed. Should the job fail?',
      'a': 'Quarantine it: write the raw payload, the reason and the run to a quarantine table and continue. Fail the run on structural problems like a missing table or a changed type, and cap the quarantine rate so a run that quarantines 40 percent of its rows fails instead of succeeding with a number nobody should trust. Then actually drain the queue.',
     },
     {
      'q': "How do you keep PII out of analysts' hands in a warehouse?",
      'a': 'Restrict the raw layer, which is where everything lands, and expose a mart view with fields dropped, hashed or masked, granting access only on the view. Classify columns as they land, salt the hashes so a guessed email cannot be reversed, and delete by partition for retention rather than row by row.',
     },
     {
      'q': 'What do you monitor on a nightly pipeline?',
      'a': 'Three layers: freshness against the promised time, volume against the same weekday last week, and schema at the start of the run. Alert on the promise rather than the process, so a slow run that lands on time is not a page and a successful run that loaded zero rows is. Keep a run log with promised and actual times so the review is a query.',
     },
    ],
    'practice': [
     {
      'task': 'Build a full ETL load from a source database into a warehouse table, then make it incremental and prove both versions agree.',
      'good': 'A staging layer that keeps the source shape, a modelled table with the grain written down, and a load that is a merge rather than an insert. A control total and a count reconciliation between source and target. And the proof: the incremental version and a full rebuild produce identical counts and sums for the same day.',
     },
     {
      'task': 'Add reconciliation and a failing check to a load that currently only reports success.',
      'good': 'Four checks: row count, control total for each money column, uniqueness on the target grain, and foreign keys that resolve, plus freshness. Each one wired to fail the job rather than log a warning. And a demonstration: break the source on purpose, by nulling a column or duplicating a row, and show the job stopping with a message that names the table and the number.',
     },
     {
      'task': 'Take a job that reads the current date and make it a backfillable, idempotent load for a month of history.',
      'good': 'The date as a parameter used in every filter, a load that overwrites or merges its own partition, and progress recorded per date so a failure resumes rather than restarts. A backfill of one month run at a bounded concurrency, with the durations recorded, and a check that rerunning one day changes nothing.',
     },
    ],
    'next': [
     [
      'dbt documentation: models, tests, sources and incremental models',
      'https://docs.getdbt.com/docs/build/incremental-models',
     ],
     [
      'Debezium documentation: change data capture from databases',
      'https://debezium.io/documentation/',
     ],
     [
      'Apache Airflow documentation: DAGs, retries and backfills',
      'https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html',
     ],
     [
      'Kimball dimensional modeling: the grain, facts and slowly changing dimensions',
      'https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/dimensional-modeling-techniques/',
     ],
    ],
}
