# -*- coding: utf-8 -*-
"""Deep page: BigQuery."""

PAGE = {
 'title': 'BigQuery',
 'standfirst': 'BigQuery bills by the bytes a query reads, not by the time it takes. Partitioning, clustering and the columns you select are therefore the whole of the engineering, and the rest is knowing which of its five loading paths you are on.',
 'what': {
  'plain': 'BigQuery is a columnar warehouse you query with SQL and never index. Storage is cheap and separate from compute, so a query pays for the columns it touches, and a table organised by date and by a common filter can cost a thousandth of one that is not.',
  'picture': 'An events table of 4 TB partitioned by day. A dashboard that asks for yesterday with a filter on the partition reads 90 GB; the same SQL without the date filter reads all 4 TB. Nothing about the query changed except which files the engine had to open.',
  'aside': 'Almost every surprise BigQuery bill is one of three things: a SELECT * on a wide table, a missing partition filter, or a scheduled query that refreshes a full table every hour.',
 },
 'why': {
  'problem': 'The alternative is a database you operate: indexes to maintain, a cluster to size, a vacuum job, and a capacity plan. BigQuery removes all of that and moves the engineering into the schema and the query, which is a different skill but a much smaller operational surface.',
  'before': 'Before columnar warehouses, analytics ran on row stores with indexes, and a scan of a big table was slow because it read rows it did not need. Columnar storage plus separated compute made the scan cheap per column, which is why "just query the raw events" became normal.',
  'aside': 'The mental model that keeps you out of trouble: every query is a file scan with a price. Partitioning and clustering are how you choose which files it opens.',
 },
 'concepts': [
  {'name': 'Columnar storage: you pay for the columns you touch',
   'body': "BigQuery stores each column in its own compressed blocks, so a query that selects three columns out of two hundred reads three columns worth of data, not two hundred. On-demand pricing bills bytes scanned, which means the column list is the cost model: SELECT * on a wide table reads everything and costs everything, while the same query naming three columns reads a few percent of it. Two consequences follow. A wide table is not automatically a problem, because a query that reads four columns from it is cheap, and the anti-pattern is the tool that selects everything, which is usually a BI connector or an exploratory notebook rather than a dashboard. And compression means the number in the interface is smaller than the raw data, so the same row count in two tables can cost different amounts to scan. The habit worth forming is to look at the job's total_bytes_processed after a query you intend to run on a schedule, because that number times the frequency is the bill.",
   'code': r'''-- 200 columns and 4 TB in the table, but this reads a few GB
SELECT user_id, event_name, ts
FROM `acme.analytics.events`
WHERE ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY);

-- the same table, and this reads all of it
SELECT * FROM `acme.analytics.events`
WHERE ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY);

-- what did the last day of queries actually scan, by query
SELECT job_id, user_email, ROUND(total_bytes_processed / POW(10, 9), 1) AS gb,
       SUBSTR(query, 1, 80) AS q
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
ORDER BY total_bytes_processed DESC
LIMIT 20;''',
   'lang': 'sql'},
  {'name': 'Partitions and clustering: choosing which files to open',
   'body': "A partitioned table keeps rows in separate storage blocks by a date, timestamp or integer range, so a filter on that column skips every block it does not need. Clustering sorts the data inside each partition by up to four columns, so a filter on those reads fewer blocks within the partition it opened. Partitioning cuts by orders of magnitude and clustering cuts further, and they compose: partition by day, cluster by customer, and a query for one customer on one day reads a fraction of a day. Two limits shape the design. There is a cap on the number of partitions per table, so partitioning by a high-cardinality column such as user id is wrong, and the right move is to partition by date and cluster by the user. And pruning only happens when the filter is on the partitioning column in a form the planner recognises, so a function wrapped around the column silently scans everything and the bill is the first you hear of it.",
   'code': r'''CREATE TABLE `acme.analytics.events`
PARTITION BY DATE(ts)
CLUSTER BY user_id, event_name
OPTIONS (require_partition_filter = TRUE)     -- a query with no date filter fails, it does not bill
AS SELECT * FROM `acme.analytics.events_raw`;

-- pruned: one day, and inside it only the blocks for one user
SELECT event_name, COUNT(*) AS n
FROM `acme.analytics.events`
WHERE DATE(ts) = '2026-12-27' AND user_id = 'u_88'
GROUP BY event_name;

-- not pruned: the function on the partition column defeats the filter
SELECT COUNT(*) FROM `acme.analytics.events`
WHERE DATE(TIMESTAMP_ADD(ts, INTERVAL 1 DAY)) = '2026-12-27';''',
   'lang': 'sql'},
  {'name': 'Bytes billed: dry runs, caps and the query that costs a month',
   'body': "On-demand pricing bills the bytes a query scans, with a minimum per query and a monthly free tier, so one careless query against a large table can cost more than a month of dashboards. Three habits prevent it. A dry run estimates the bytes without running the query, which is cheap enough to do in a code review. A maximum bytes billed makes the query fail instead of billing, which is the setting every scheduled query and every user-facing tool should carry. And a custom quota caps what a project or a user can spend in a day, which is the control that survives a mistake nobody reviewed. The number to watch is not the monthly total but the cost of the queries that run most often, since a dashboard refreshed every minute against an unpartitioned table is a bigger problem than one expensive backfill. Set the cap low enough to hurt, because a query that fails at 50 GB is a conversation and a query that succeeds at 5 TB is an invoice.",
   'code': r'''# see the cost without running it
bq query --dry_run --use_legacy_sql=false \
  'SELECT COUNT(*) FROM `acme.analytics.events`'

# refuse to run if it would read more than 50 GB
bq query --use_legacy_sql=false --maximum_bytes_billed=50000000000 \
  'SELECT COUNT(*) FROM `acme.analytics.events`'

# the same cap on a scheduled query: a property of the job, not a hope
bq query --use_legacy_sql=false --maximum_bytes_billed=20000000000 \
  --schedule='every 1 hours' --target_dataset=analytics \
  'SELECT DATE(ts) AS d, COUNT(*) AS n FROM `acme.analytics.events`
   WHERE DATE(ts) = CURRENT_DATE() GROUP BY 1' ''',
   'lang': 'bash'},
  {'name': 'Loading: batch load, streaming, and what each costs',
   'body': "There are several ways in and they are not interchangeable. A batch load from Cloud Storage is the cheapest per byte, runs as a job, is idempotent by job id, and is the right path for historical data and for anything that can wait minutes. Streaming inserts through the legacy API bill per row, land in a streaming buffer that DML cannot touch for a while, and give you low latency at a real price. The Storage Write API is the current streaming path: gRPC, exactly-once semantics with offsets, and a cost model that rewards batching. A fourth option that people forget is a scheduled query reading an external table, which turns a load into a query, cheap for a few small files and slow for many. Whatever the path, land raw data in a table you never mutate, then transform into the table the dashboards read, so a bad transform is a rerun rather than a reingest.",
   'code': r'''# bulk: one job, cheap, and idempotent by job id
bq load --source_format=NEWLINE_DELIMITED_JSON \
  --ignore_unknown_values=false --max_bad_records=0 \
  acme:analytics.events_raw 'gs://acme-landing/events/2026-12-27/*.json' \
  ts:TIMESTAMP,user_id:STRING,event_name:STRING,props:JSON

# streaming with the Storage Write API: batched, exactly once with offsets
from google.cloud import bigquery_storage_v1

client = bigquery_storage_v1.BigQueryWriteClient()
stream = client.create_write_stream(
    parent="projects/acme/datasets/analytics/tables/events/_streams/_default")
with client.append_rows(stream.name) as append:
    append.send(request={"write_stream": stream.name,
                         "proto_rows": {"writer_schema": schema, "rows": rows}})
client.finalize_write_stream(name=stream.name)
client.batch_commit_write_streams(parent=stream.name)''',
   'lang': 'python'},
  {'name': 'Nested and repeated data instead of joins',
   'body': "BigQuery prefers wide, denormalised rows with STRUCT and ARRAY columns over joins between normalised tables. One row per order with an array of line items reads less than joining orders to items, because the data is stored together and the join is the thing that costs a shuffle. It also says what the query means: a line item belongs to an order, and the schema expresses that. The cost is on the write side. Updating one element of a nested array means rewriting the row, and DML on nested data is clumsier than on flat tables, which is why the pattern suits events, documents and snapshots more than operational records that change. The operation that makes it usable is UNNEST, which turns an array into rows in the same query without a join, and the one to be careful with is a correlated subquery over an array inside a large scan, which is where a comfortable nested schema becomes an expensive one.",
   'code': r'''CREATE TABLE `acme.analytics.orders` (
  order_id STRING,
  placed_at TIMESTAMP,
  customer STRUCT<id STRING, city STRING>,
  items ARRAY<STRUCT<sku STRING, qty INT64, price NUMERIC>>
);

-- one row per item, without a join
SELECT o.order_id, item.sku, item.qty * item.price AS line_total
FROM `acme.analytics.orders` o, UNNEST(o.items) AS item
WHERE DATE(o.placed_at) = '2026-12-27';

-- aggregate over the array without exploding the row count
SELECT order_id,
       ARRAY_LENGTH(items) AS lines,
       (SELECT SUM(i.qty * i.price) FROM UNNEST(items) AS i) AS order_total
FROM `acme.analytics.orders`
WHERE DATE(placed_at) = '2026-12-27';''',
   'lang': 'sql'},
  {'name': 'Slots, editions and concurrency',
   'body': "On-demand queries share a pool of compute and are billed by bytes scanned, which means a query can queue when the pool is busy but you never pay for idle. Capacity-based pricing buys slots, the unit of compute, and bills by time, so a heavy steady workload is cheaper on slots and a spiky one is usually cheaper on demand. The symptom that tells you which regime you are in is queueing: on demand, a query waits because the shared pool is saturated; on capacity, it waits because your reservation is fully used, and the fix is more slots or better queries rather than a bigger budget. Inside a reservation, workload management splits slots between teams so one team's backfill cannot starve the dashboards. The practical judgement is to start on demand, measure total_slot_ms per query and per user, and move to a reservation only when the pattern is steady enough that idle capacity is cheaper than the variability.",
   'code': r'''-- what is running, what is waiting, and how much compute it takes
SELECT job_id, user_email, job_type,
       ROUND(total_bytes_billed / POW(10, 9), 1) AS gb_billed,
       ROUND(total_slot_ms / 1000, 1)            AS slot_seconds,
       TIMESTAMP_DIFF(end_time, start_time, SECOND) AS secs
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
ORDER BY total_slot_ms DESC
LIMIT 20;

-- who is using the reservation, by project, in the last day
SELECT project_id, ROUND(SUM(period_slot_ms) / 3600000, 1) AS slot_hours
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_TIMELINE_BY_ORGANIZATION
WHERE period_start > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)
GROUP BY project_id
ORDER BY slot_hours DESC;''',
   'lang': 'sql'},
  {'name': 'Scheduled queries, materialised views and incremental tables',
   'body': "A dashboard that recomputes a year of history every hour is the most common way to waste money in BigQuery, and three patterns replace it. A materialised view stores the result of an aggregate and refreshes only the partitions that changed, so a query reads the small result rather than the large table. A scheduled query that writes one partition per run turns a full rebuild into an append of today, which is cheap and easy to reason about. A MERGE updates only the rows that changed, which is the right tool when the source is mutable rather than append-only. The pattern to avoid is the incremental table that recomputes a rolling window on every run without a partition filter, because it looks incremental and scans like a full rebuild. Whichever you choose, put the destination behind a view so the dashboard does not need to know which pattern you picked.",
   'code': r'''-- one partition per run, not a full rebuild
CREATE OR REPLACE TABLE `acme.analytics.daily_revenue`
PARTITION BY event_date
AS SELECT DATE(ts) AS event_date, SUM(amount) AS revenue
FROM `acme.analytics.events`
WHERE DATE(ts) = @run_date
GROUP BY 1;

-- a materialised view for the aggregate dashboards ask for repeatedly
CREATE MATERIALIZED VIEW `acme.analytics.mv_revenue_by_hour`
PARTITION BY hour
CLUSTER BY country
AS SELECT TIMESTAMP_TRUNC(ts, HOUR) AS hour, country, SUM(amount) AS revenue
FROM `acme.analytics.events`
GROUP BY 1, 2;

-- MERGE for a source that changes rows rather than appending them
MERGE `acme.analytics.orders` T
USING `acme.staging.orders_delta` S
ON T.order_id = S.order_id
WHEN MATCHED AND S.updated_at > T.updated_at THEN UPDATE SET
  status = S.status, total = S.total, updated_at = S.updated_at
WHEN NOT MATCHED THEN INSERT (order_id, status, total, updated_at)
  VALUES (S.order_id, S.status, S.total, S.updated_at);''',
   'lang': 'sql'},
  {'name': 'Cost control you can actually operate',
   'body': "Cost control is four habits, and none of them needs a platform team. Look at INFORMATION_SCHEMA weekly for the top queries by bytes and by slot time, because the distribution is always a long tail with two or three queries that matter. Put a maximum bytes billed on everything automated, so a mistake fails loudly and cheaply instead of succeeding expensively. Set custom quotas per user or per project so one dashboard cannot consume the budget, which is the control that holds when nobody is reviewing. And expire old partitions instead of keeping raw events forever, with a table expiration on the landing tables and a scheduled delete on the derived ones. Two additions worth the effort: label tables and jobs by owner and purpose so the cost report has names in it, and review the dashboards themselves, since a dashboard nobody opens still refreshes on schedule and turning it off is the cheapest optimisation available.",
   'code': r'''-- who spent what, by day and by user
SELECT DATE(creation_time) AS d, user_email,
       ROUND(SUM(total_bytes_billed) / POW(10, 12), 2) AS tib_billed,
       COUNT(*) AS queries
FROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY 1, 2
ORDER BY tib_billed DESC
LIMIT 30;

-- landing tables that clean themselves up
ALTER TABLE `acme.analytics.events_raw`
SET OPTIONS (expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 30 DAY));

-- and the labels that make the report readable
ALTER TABLE `acme.analytics.daily_revenue`
SET OPTIONS (labels = [("owner", "data-platform"), ("purpose", "finance-dashboard")]);''',
   'lang': 'sql'},
  {'name': 'DML limits and mutations',
   'body': "BigQuery is a columnar warehouse, not a row store, so INSERT, UPDATE, DELETE and MERGE exist but are not the way to run a workload. Every mutation rewrites the blocks it touches, and the service caps the number of DML statements per table per day, which is generous for an operational dimension table and easy to exhaust for a pipeline that updates a row per event. The patterns that work are the ones that batch: one MERGE per run instead of one UPDATE per record, a partition overwrite instead of a delete and reinsert, and a staging table that is joined once. Streaming inserts are the specific trap, because rows in the streaming buffer cannot be modified by DML for a period after they arrive, so an update against a just-streamed row silently affects nothing. If the workload genuinely needs row-level updates at high frequency, that is an operational database's job, and the right answer is to change the design rather than to push BigQuery harder.",
   'code': r'''-- one MERGE per run: batch the changes, do not update row by row
MERGE `acme.analytics.customers` T
USING (
  SELECT customer_id, ANY_VALUE(email) AS email, MAX(updated_at) AS updated_at
  FROM `acme.staging.customers_delta`
  WHERE DATE(ingested_at) = CURRENT_DATE()
  GROUP BY customer_id
) S
ON T.customer_id = S.customer_id
WHEN MATCHED AND S.updated_at > T.updated_at THEN
  UPDATE SET email = S.email, updated_at = S.updated_at
WHEN NOT MATCHED THEN
  INSERT (customer_id, email, updated_at) VALUES (S.customer_id, S.email, S.updated_at);

-- instead of DELETE then INSERT, rebuild the table with the partition replaced
CREATE OR REPLACE TABLE `acme.analytics.events`
PARTITION BY DATE(ts)
AS SELECT * FROM `acme.analytics.events` WHERE DATE(ts) <> '2026-12-27'
UNION ALL
SELECT * FROM `acme.staging.events_fixed_20261227`;''',
   'lang': 'sql'},
  {'name': 'External and federated tables',
   'body': "An external table reads data where it already lives, in Cloud Storage, without loading it into BigQuery. That is the right tool for data you query once, for a large archive you keep for compliance, and for a landing zone where you want to inspect files before loading them. It is the wrong tool for a table a dashboard queries all day, because every query reads the files, there is no clustering benefit, no pruning beyond the file layout, and no DML. Federated queries go further and let BigQuery read another system through a connection: Cloud SQL, Spanner or a spreadsheet. They are excellent for joining a small operational table to a large analytical one, and they are not a substitute for replication, since every query pays the latency of the remote system and the remote system pays the load. The judgement is the same in both cases: external for occasional and large, loaded for frequent and small, and a materialised copy when the answer is needed every five minutes.",
   'code': r'''-- external table over files, with a schema and hive-style partitioning
CREATE EXTERNAL TABLE `acme.analytics.events_ext`
WITH PARTITION COLUMNS (dt DATE)
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://acme-landing/events/*'],
  hive_partition_uri_prefix = 'gs://acme-landing/events/',
  require_hive_partition_filter = TRUE
);

SELECT COUNT(*) FROM `acme.analytics.events_ext` WHERE dt = '2026-12-27';

-- federated: a small operational table joined to a large analytical one
SELECT e.user_id, c.plan, COUNT(*) AS events
FROM `acme.analytics.events` e
JOIN EXTERNAL_QUERY('projects/acme/locations/asia-south1/connections/orders-pg',
                    'SELECT id AS user_id, plan FROM customers') AS c
  ON c.user_id = e.user_id
WHERE DATE(e.ts) = '2026-12-27'
GROUP BY 1, 2;''',
   'lang': 'sql'},
  {'name': 'BI Engine',
   'body': "BI Engine is an in-memory layer that answers dashboard queries without scanning the table. You reserve memory in a region, and BigQuery serves eligible queries from it, which turns a four second chart into a few hundred milliseconds and removes the bytes those queries would have billed. It is designed for the pattern BI tools produce: many small aggregations over the same recent data, filtered by date and one dimension. It is not a general cache. Queries that scan a large table, use unsupported functions or read outside the cached columns fall back to the normal path and are as slow as before. The practical setup is a reservation sized to the hot tables, a dashboard whose queries are simple enough to be eligible, and a look at the BI Engine metrics to see the hit rate, because a reservation with a low hit rate is a monthly cost with no benefit.",
   'code': r'''# reserve memory for the dashboard region, and check what it is doing
bq --project_id=acme mk --reservation --location=asia-south1 \
   --edition=STANDARD --bi_reservation_size=10G bi-dashboards

bq --project_id=acme show --reservation --location=asia-south1 bi-dashboards

# the query that benefits: small, recent, filtered, aggregated
SELECT DATE(ts) AS d, country, COUNT(*) AS sessions
FROM `acme.analytics.events`
WHERE DATE(ts) BETWEEN DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY) AND CURRENT_DATE()
GROUP BY 1, 2
ORDER BY 1 DESC;

# and the one that does not: a window over all history
SELECT user_id, ts, ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY ts) AS n
FROM `acme.analytics.events`;''',
   'lang': 'bash'},
  {'name': 'IAM, row-level and column-level security',
   'body': "BigQuery access is granted at four levels: the project, the dataset, the table or view, and the row or column inside it. Dataset-level roles are the workhorse, and the rule that keeps them sane is one dataset per audience, so analysts get read access to a curated dataset rather than to everything with a filter applied later. Row-level security uses a row access policy, a filter expression attached to the table, so a user sees the rows the policy allows and no query can widen it. Column-level security uses policy tags from the data catalogue: tag a column as containing personal data, grant a role on the tag, and a user without it gets an access denied error rather than a redacted value. Two practical notes. Authorised views are the older mechanism and still the right one when the filter is a business rule rather than a row predicate. And every one of these controls is bypassed by a service account with a broad viewer role on the project, so an audit starts with the service accounts.",
   'code': r'''-- row-level: a user sees only their region's rows, whatever they query
CREATE ROW ACCESS POLICY apac_only
ON `acme.analytics.orders`
GRANT TO ("group:apac-analysts@acme.com")
FILTER USING (region = 'APAC');

-- column-level: tag the personal column, then grant the tag rather than the table
ALTER TABLE `acme.analytics.customers`
ALTER COLUMN email
SET OPTIONS (policy_tags = ["projects/acme/locations/asia-south1/taxonomies/1/policyTags/9"]);

GRANT `roles/datacatalog.categoryFineGrainedReader`
ON TABLE `acme.analytics.customers` TO "group:pii-readers@acme.com";

-- an authorised view for a business rule, instead of a row policy
CREATE VIEW `acme.analytics.orders_active` AS
SELECT order_id, customer_id, total, placed_at
FROM `acme.analytics.orders`
WHERE status <> 'test';''',
   'lang': 'sql'},
  {'name': 'Datasets and data governance',
   'body': "A dataset holds tables, and it is also the unit that carries location, access and defaults. Location is fixed at creation and cannot be changed, so a dataset in one region cannot be joined to one in another without a copy, which is the decision that costs the most to reverse. Access is granted per dataset, which is why the layout of datasets is the access model. A default table expiration on a landing dataset is the cheapest retention policy there is. Governance is the layer above: labels for owner and purpose, policy tags for personal data, descriptions on tables and columns so a person can find the right field, and lineage so a change can be traced to the dashboards it breaks. None of it is enforced by BigQuery, which is why it decays, and the version that survives is a review that checks every new table for a description, an owner label and an expiration.",
   'code': r'''CREATE SCHEMA `acme.analytics`
OPTIONS (
  location = 'asia-south1',
  default_table_expiration_days = 90,           -- landing data cleans itself up
  labels = [("owner", "data-platform"), ("pii", "true")]
);

CREATE TABLE `acme.analytics.customers` (
  customer_id STRING OPTIONS (description = "Stable id from the orders service"),
  email STRING OPTIONS (description = "Personal data, policy tag applied"),
  plan STRING OPTIONS (description = "free, pro, team")
)
OPTIONS (
  description = "One row per customer, rebuilt nightly from the orders service",
  labels = [("owner", "growth"), ("pii", "true")]
);

-- the check that keeps governance from decaying: tables with no owner label
SELECT table_schema, table_name, table_type
FROM `acme.analytics`.INFORMATION_SCHEMA.TABLES
WHERE NOT EXISTS (SELECT 1 FROM UNNEST(option_value) WHERE option_name = 'labels');''',
   'lang': 'sql'},
  {'name': 'Storage pricing tiers',
   'body': "Storage is billed by the bytes a table occupies, split into active and long-term. A table or partition that has not been modified for ninety consecutive days moves to long-term storage, which costs a fraction of the active rate, and the transition is automatic, so a table nobody touches becomes cheaper without anyone doing anything. Two details decide what you actually pay. Physical bytes are the compressed size on disk and are the billing basis, while logical bytes are the uncompressed size and are what the interface shows for a table, so the two differ by the compression ratio. And mutations reset the clock: a single DML statement on an old table makes it active again, which is why a streaming pipeline that updates one row a day keeps a large table at the active rate forever. The practical rule is to expire what you do not need, keep immutable raw events in a table separate from anything mutated, and check the physical number before quoting a storage cost.",
   'code': r'''-- what you store, in physical and logical bytes, and which tier it is in
SELECT table_schema, table_name,
       ROUND(active_logical_bytes / POW(10, 9), 2)      AS active_gb,
       ROUND(long_term_logical_bytes / POW(10, 9), 2)   AS long_term_gb,
       ROUND(active_physical_bytes / POW(10, 9), 2)     AS active_physical_gb,
       ROUND(long_term_physical_bytes / POW(10, 9), 2)  AS long_term_physical_gb
FROM `acme.analytics`.INFORMATION_SCHEMA.TABLE_STORAGE
ORDER BY active_physical_bytes DESC
LIMIT 20;

-- the table that will never age out, because something writes to it daily
SELECT table_name, MAX(last_modified_time) AS last_write
FROM `acme.analytics`.INFORMATION_SCHEMA.TABLE_STORAGE_BY_PROJECT
GROUP BY 1
ORDER BY last_write DESC
LIMIT 10;''',
   'lang': 'sql'},
  {'name': 'Time travel and fail-safe',
   'body': "Time travel lets you query a table as it was at any point in the last seven days, which turns the two most common incidents, a bad load and an accidental delete, into a query rather than a restore. The syntax is a system time clause on the table, and it works for reads and for rebuilding: select the good rows from an hour ago and write them back. Fail-safe is the layer underneath, another seven days of storage that is not queryable but can be recovered by support, and it exists for the case where the time travel window has also passed. Both windows are fixed and neither is a backup: a dataset deleted on purpose is a support ticket, and an object dropped from an external source is gone. Table snapshots and clones are the other half of the answer, a snapshot being a cheap immutable copy that does not expire on the seven day clock, which is what a nightly before-and-after point should be.",
   'code': r'''-- what the table looked like an hour ago
SELECT COUNT(*) AS rows_before_bad_load
FROM `acme.analytics.events`
FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR);

-- rebuild from the good state, keeping everything written since
CREATE OR REPLACE TABLE `acme.analytics.events`
AS
SELECT * FROM `acme.analytics.events`
FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 HOUR)
UNION ALL
SELECT * FROM `acme.staging.events_good_since`;

-- a snapshot before a risky migration: it does not sit on the seven day clock
CREATE SNAPSHOT TABLE `acme.analytics.events_pre_migration`
CLONE `acme.analytics.events`;''',
   'lang': 'sql'},
  {'name': 'Window functions and QUALIFY',
   'body': "Window functions compute across a set of rows related to the current one without collapsing them, which is how you do running totals, ranks, previous values and moving averages in one pass. The partition defines the group, the order defines the sequence inside it, and the frame defines which rows the function sees. The clause that makes them pleasant in BigQuery is QUALIFY, which filters on the result of a window function in the same query, so the top row per group is one query rather than a subquery wrapped in a select. Two habits keep the results right. Name the frame when the default is not what you mean, because a window with an order and no frame defaults to a running total, which is the most common silent error in window SQL. And filter with QUALIFY rather than a WHERE on the window alias, since WHERE runs before the window exists.",
   'code': r'''-- the latest order per customer, one query, no subquery
SELECT customer_id, order_id, placed_at, total
FROM `acme.analytics.orders`
QUALIFY ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY placed_at DESC) = 1;

-- running total with the frame written out, so it is not a guess
SELECT order_id, placed_at, total,
       SUM(total) OVER (PARTITION BY customer_id ORDER BY placed_at
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total,
       LAG(total) OVER (PARTITION BY customer_id ORDER BY placed_at) AS previous_total,
       AVG(total) OVER (PARTITION BY customer_id ORDER BY placed_at
                        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS avg_7
FROM `acme.analytics.orders`
WHERE DATE(placed_at) >= '2026-12-01'
QUALIFY running_total > 5000;''',
   'lang': 'sql'},
  {'name': 'UDFs and scripting',
   'body': "A user-defined function extends SQL with logic you cannot express in a select, and it comes in two flavours. A SQL UDF is an expression with a name, inlined by the optimiser, so it costs nothing extra and is the right choice for a calculation used in five queries. A JavaScript UDF runs an engine per row, cannot be inlined, and is the escape hatch for a parse or a regex that SQL cannot do, at a cost that shows up quickly on a large table. Temporary functions live for one query, persistent ones live in a dataset and are shared like a table. Scripting is the other half: DECLARE, SET, IF, LOOP and EXCEPTION turn a script into a small program, which is how a scheduled query does a multi-step load without an orchestrator. Use it for orchestrating a handful of statements, not for row-by-row logic, because a loop over rows is a cursor and BigQuery is the wrong place for one.",
   'code': r'''-- a temporary SQL UDF: inlined, free, and readable at the call site
CREATE TEMP FUNCTION gross_minor(net_minor INT64, rate FLOAT64) AS (
  CAST(ROUND(net_minor * (1 + rate)) AS INT64)
);

SELECT order_id, gross_minor(total_minor, 0.18) AS gross
FROM `acme.analytics.orders`
LIMIT 5;

-- a persistent JavaScript UDF for the parse SQL cannot do
CREATE OR REPLACE FUNCTION `acme.analytics.parse_utm`(url STRING)
RETURNS STRUCT<source STRING, medium STRING, campaign STRING>
LANGUAGE js AS r"""
  const u = new URL(url);
  return { source: u.searchParams.get('utm_source'),
           medium: u.searchParams.get('utm_medium'),
           campaign: u.searchParams.get('utm_campaign') };
""";

-- a script: declare, loop, and a statement per day instead of one giant query
DECLARE d DATE DEFAULT DATE '2026-12-01';
WHILE d <= CURRENT_DATE() DO
  INSERT INTO `acme.analytics.daily_revenue` (event_date, revenue)
  SELECT d, SUM(amount) FROM `acme.analytics.events` WHERE DATE(ts) = d;
  SET d = DATE_ADD(d, INTERVAL 1 DAY);
END WHILE;''',
   'lang': 'sql'},
 ],
 'worked': [
  {'title': 'A dashboard query from 4 TB to 90 GB',
   'problem': 'A revenue dashboard takes 40 seconds and, according to the billing report, costs more than the rest of the project combined. The SQL looks reasonable.',
   'steps': [
    {'text': 'Read the job history for that query and find the bytes billed and the columns it touched.',
     'code': 'SELECT job_id, total_bytes_billed, query\nFROM `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT\nWHERE creation_time > TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)\nORDER BY total_bytes_billed DESC LIMIT 5;'},
    {'text': 'Find the two causes: a SELECT * inside a subquery, and a date filter applied to a derived column that cannot prune partitions.',
     'code': '-- before\nWHERE DATE(TIMESTAMP_SECONDS(created_at)) = CURRENT_DATE() - 1   -- no pruning'},
    {'text': 'Make the table partitioned by day and clustered by the columns the dashboard filters on, then rewrite the predicate to compare the partition column directly.',
     'code': 'CREATE TABLE `acme.analytics.events`\nPARTITION BY DATE(ts) CLUSTER BY customer_id, event_name\nAS SELECT * FROM `acme.analytics.events_raw`;\n\nWHERE ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 DAY)'},
    {'text': 'Select only the columns used, dry run it, and compare the bytes with the old query.',
     'code': '-- before 4.1 TB, after 92 GB; 40s -> 2.1s'},
    {'text': 'Put a maximum bytes billed on the scheduled query so a future edit cannot repeat it.',
     'code': '--maximum_bytes_billed=200000000000'}],
   'final': 'The same dashboard, forty times cheaper and twenty times faster, with a cap that makes the next regression fail loudly instead of appearing on an invoice.'},
  {'title': 'A daily load that does not duplicate',
   'problem': 'A partner drops a JSON file each night. The first pipeline streamed rows as they were parsed, so a retried job wrote the same events twice and the daily revenue number drifted.',
   'steps': [
    {'text': 'Stop streaming and load the file as one batch job, which is cheaper and idempotent per job.',
     'code': 'bq load --source_format=NEWLINE_DELIMITED_JSON \\\n  acme.analytics.events_raw gs://acme-landing/events/2026-12-27/*.json \\\n  ts:TIMESTAMP,event_id:STRING,user_id:STRING,event_name:STRING,amount:NUMERIC'},
    {'text': 'Deduplicate on a natural key rather than trusting the loader, because a partner can resend a file.',
     'code': 'SELECT event_id, ANY_VALUE(t) AS row\nFROM `acme.analytics.events_raw`\nGROUP BY event_id'},
    {'text': 'Land into a staging table, then MERGE into the clean table so a re-run corrects rather than appends.',
     'code': 'MERGE `acme.analytics.events` T USING staging S\nON T.event_id = S.event_id\nWHEN NOT MATCHED THEN INSERT ROW;'},
    {'text': 'Make the job safe to re-run and prove it: run the same day twice and check the row count and the revenue.',
     'code': '-- run 1: 1,204,881 rows, revenue 18,442,109.20\n-- run 2: same numbers, not doubled'},
    {'text': 'Add a daily reconciliation query that compares the partner file count with the loaded count, so a missing file is visible.',
     'code': 'SELECT DATE(ts) d, COUNT(DISTINCT event_id) FROM `acme.analytics.events` GROUP BY 1 ORDER BY 1 DESC LIMIT 7'}],
   'final': 'A load you can re-run without fear, with a dedupe key, a MERGE, and a reconciliation number that would show a missing file the same day.'},
  {'title': 'An incremental aggregate instead of a nightly full rebuild',
   'problem': 'A nightly scheduled query rebuilds a year of daily revenue from raw events. It takes 25 minutes, costs more every month as history grows, and fails when the raw table is briefly unavailable.',
   'steps': [
    {'text': 'Make the output table partitioned by date, so each run writes one partition.',
     'code': 'CREATE OR REPLACE TABLE `acme.analytics.daily_revenue`\nPARTITION BY event_date AS SELECT DATE(ts) event_date, SUM(amount) revenue FROM ... GROUP BY 1'},
    {'text': 'Change the scheduled query to compute only the partition it is responsible for.',
     'code': 'WHERE DATE(ts) = @run_date   -- one day, not a year'},
    {'text': 'Handle late-arriving events with a lookback window rather than a full rebuild.',
     'code': 'WHERE DATE(ts) BETWEEN DATE_SUB(@run_date, INTERVAL 2 DAY) AND @run_date\n-- and DELETE those partitions before inserting, so the re-run is clean'},
    {'text': 'Compare runtime, bytes and cost for the two approaches over a week.',
     'code': '# full rebuild: 25 min, 3.8 TB a night\n# incremental: 40 s, 24 GB a night, plus a 3-day lookback'},
    {'text': 'Keep the full rebuild as a monthly reconciliation, so a bug in the incremental path is caught rather than compounding.',
     'code': '# monthly job compares incremental output to a full recompute'}],
   'final': 'A nightly job that costs a fraction of the old one, handles late data deliberately, and has a monthly check that would catch drift.'},
 ],
 'mistakes': [
  {'title': 'Querying a partitioned table without a partition filter',
   'wrong': 'SELECT COUNT(*) FROM `acme.analytics.events` WHERE event_name = "purchase";',
   'right': 'WHERE DATE(ts) BETWEEN "2026-12-01" AND "2026-12-27" AND event_name = "purchase"',
   'why': 'A filter that does not touch the partition column cannot prune anything, so the query scans every partition ever written. You find it as a query that was fast in January and takes a minute in December, and as bytes billed that grow every month without anyone changing the SQL. Write the partition predicate first, keep it on the raw column rather than a function of it, and consider requiring partition filters on the table so a missing one fails instead of billing.'},
  {'title': 'Streaming rows that should have been a load job',
   'wrong': 'insert_rows_json(table, rows)      # for a 2 GB nightly file',
   'right': 'bq load with a JSON or Parquet file, then MERGE',
   'why': 'Streaming is priced per row, deduplicates only best effort within a short window, and puts rows in a buffer that blocks some operations. You find it as a bill that is far higher than the data volume suggests, and as duplicates after a retried job. Bulk data belongs in a load job, which is cheap, idempotent per job id and immediately queryable; streaming is for latency-sensitive events you cannot batch.'},
  {'title': 'SELECT * inside a view that everyone uses',
   'wrong': 'CREATE VIEW v_events AS SELECT * FROM `acme.analytics.events`;',
   'right': 'a view that names the columns it exposes, over a partitioned and clustered table',
   'why': 'A view with SELECT * freezes no columns and reads all of them, so every consumer of that view pays for two hundred columns to use three. You find it when the billing report attributes the whole project to one view nobody thinks of as a query. Name the columns in views, and keep the wide raw table behind a partitioned, clustered table that consumers do not query directly.'},
  {'title': 'Joining two huge tables on unclustered keys',
   'wrong': 'SELECT ... FROM events e JOIN users u ON e.user_id = u.user_id   -- 4 TB each',
   'right': 'cluster both on the join key, or pre-aggregate one side before the join',
   'why': 'A join shuffles both sides, and without clustering on the join key the shuffle is the cost. You find it as a query that spills, queues and takes minutes on data that is not that large. Cluster the tables on the columns used to join and filter, filter both sides before the join, and if one side is much smaller, aggregate it first so the join moves less data.'},
 ],
 'interview': [
  {'q': 'Why is SELECT * expensive in BigQuery?',
   'a': 'Storage is columnar and billing is by bytes read, so selecting every column reads every column. On a wide table that is the difference between gigabytes and terabytes. I name columns explicitly, including inside views, and dry run anything unfamiliar.'},
  {'q': 'What is the difference between partitioning and clustering?',
   'a': 'Partitioning splits a table into separate blocks by a date or timestamp column, so a filter on that column skips whole blocks and the cost drops by orders of magnitude. Clustering sorts rows inside each partition by up to four columns, so filters on those read less within a block. Partitioning is the big lever; clustering refines it.'},
  {'q': 'How do you stop a query from costing too much?',
   'a': 'A dry run first, a maximum bytes billed on anything automated, and custom quotas per project or user so one dashboard cannot spend the budget. Then the weekly habit of reading INFORMATION_SCHEMA for the top queries by bytes and fixing the worst one.'},
  {'q': 'When would you use slots instead of on-demand pricing?',
   'a': 'When the workload is heavy and steady, because slots are billed by time and on-demand by bytes. Spiky or unpredictable workloads are usually cheaper on demand. The symptom that pushes you to slots is queries queueing rather than failing, which is slot contention.'},
  {'q': 'How do you load data cheaply?',
   'a': 'A batch load job from Cloud Storage, preferably Parquet or Avro for size and schema, and then a MERGE to deduplicate. Streaming is for latency, not for volume, and it bills per row with only best-effort deduplication.'},
  {'q': 'What happens to streamed rows immediately after insert?',
   'a': 'They sit in a streaming buffer, are queryable, but are not available for export or some partition operations until the buffer flushes. That is one of the reasons I avoid streaming for anything that is really a batch load.'},
  {'q': 'How would you design a table for events queried by user and by day?',
   'a': 'Partition by DATE(ts) and cluster by user_id and event_name, keep the row denormalised with STRUCT and ARRAY for the payload, and avoid a join to a users table by carrying the few user attributes the queries need. If user attributes change, keep a slowly changing dimension and join only where history matters.'},
  {'q': 'How do you handle late-arriving data in a daily aggregate?',
   'a': 'A lookback window: recompute the last two or three partitions on each run, deleting and reinserting them so the run is idempotent, and keep a monthly full rebuild as a reconciliation that would catch drift in the incremental path.'},
  {'q': 'A scheduled query got slower every month. What is your first check?',
   'a': 'Whether it scans the whole table or one partition. Growth over time with unchanged SQL is almost always a missing or non-prunable partition filter, or a full rebuild where an incremental write would do. The job history gives bytes billed per run, which shows it in one query.'},
  {'q': 'How do you keep storage costs down?',
   'a': 'Partition expiration on raw event tables, long-term storage for anything that is only read occasionally, and not keeping derived tables that can be rebuilt from raw data. Storage is cheap per terabyte but a raw events table with no expiry grows forever.'},
 ],
 'practice': [
  {'task': 'Take a query over a large table and reduce its bytes billed by at least an order of magnitude, showing the dry run before and after.',
   'good': 'A partition filter on the raw column, only the needed columns selected, and a clustering choice justified by the filters. A good answer shows the bytes billed for both versions and explains which change did the most work.'},
  {'task': 'Build a daily load pipeline that is safe to re-run twice on the same file, with a dedupe key and a MERGE.',
   'good': 'A load job rather than streaming, a natural key, a MERGE into the clean table, and a re-run that produces identical row counts. A good answer includes the reconciliation query that would catch a missing file.'},
  {'task': 'Convert a nightly full-rebuild aggregate into an incremental one with a lookback window, and prove the output matches.',
   'good': 'Partitioned output, one partition per run, delete-and-insert for the lookback, and a comparison against a full rebuild for one month. A good answer states the bytes and runtime saved.'},
 ],
 'next': [
  ('BigQuery documentation', 'https://cloud.google.com/bigquery/docs'),
  ('BigQuery, partitioning and clustering', 'https://cloud.google.com/bigquery/docs/partitioned-tables'),
  ('BigQuery, query plan and dry runs', 'https://cloud.google.com/bigquery/docs/running-queries'),
  ('BigQuery, cost controls', 'https://cloud.google.com/bigquery/docs/best-practices-costs'),
 ],
}
