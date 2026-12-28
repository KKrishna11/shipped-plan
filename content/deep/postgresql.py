# -*- coding: utf-8 -*-
"""Deep page: PostgreSQL."""

PAGE = {
 'title': 'PostgreSQL',
 'standfirst': 'SQL is the part of the stack that outlives the framework. PostgreSQL is where you learn it properly: real types, real constraints, real transactions, and a query planner that tells you exactly why a query is slow.',
 'what': {
  'plain': 'PostgreSQL is a relational database. You describe tables with types and constraints, write queries in SQL, and the planner chooses how to answer them using statistics and indexes. Transactions give you all-or-nothing changes, and the server enforces the rules even when the application has a bug.',
  'picture': 'An orders table with a million rows. A page that lists a customer\'s recent orders takes 900ms because there is no index on the pair of columns the query filters by. Adding one composite index in the right order takes it to 12ms, and EXPLAIN ANALYZE shows the plan changing from a sequential scan to an index scan.',
  'aside': 'The database is the only part of your stack that will still be there in ten years. Frameworks change, ORMs get replaced, the schema and the SQL stay, which is why this page teaches the SQL rather than an ORM.',
 },
 'why': {
  'problem': 'Every backend bug that costs money is a data bug: a double charge, a lost update, a report that double counts, a page that takes nine seconds. None of those are fixed in application code alone, because the application cannot enforce what the database does not guarantee.',
  'before': 'Before relational databases, each application managed its own files and its own consistency, and two programs writing the same record produced corruption nobody could trace. The relational model put the rules in one place with transactions, and fifty years later that is still the reason to use one.',
  'aside': 'PostgreSQL specifically: it is the default choice for a new product because it is free, it does JSON, full-text search, window functions and extensions, and it does not punish you for starting small.',
 },
 'concepts': [
  {
   'name': 'Schema, types and constraints: the rules live in the database',
   'body': 'A table is a set of columns with types and constraints, and the constraints are the part people skip. NOT NULL, UNIQUE, FOREIGN KEY, CHECK and EXCLUDE are guarantees: they hold when a second service writes, when a migration script runs, and when a person with psql fixes something at midnight. An application check holds only for the code path that remembered to call it. Choose types that cannot hold the wrong thing: timestamptz for an instant, numeric for money, an enum or a check for a status, text over varchar unless a length is a real business rule, because a length limit is a constraint that is hard to change later. Name the constraints, so a violation reports orders_total_positive rather than orders_check1. Add NOT NULL at creation where the rule is true, since adding it later means a scan and a backfill. The mistake it prevents is the negative total, the orphaned order and the duplicate email that the application promised to prevent and did not, found three months later in a report. The listing shows a schema that refuses three bad writes and says which rule refused each one.',
   'code': 'create table customers (\n  id         bigint generated always as identity primary key,\n  email      text not null,\n  created_at timestamptz not null default now(),\n  constraint customers_email_unique unique (email)\n);\n\ncreate table orders (\n  id          bigint generated always as identity primary key,\n  customer_id bigint not null references customers (id) on delete restrict,\n  status      text not null default \'pending\',\n  total_cents bigint not null,\n  placed_at   timestamptz not null default now(),\n  constraint orders_status_known check (status in (\'pending\', \'paid\', \'shipped\', \'refunded\')),\n  constraint orders_total_positive check (total_cents > 0)\n);\n\ninsert into customers (email) values (\'asha@example.com\');\n\n-- each of these is refused by the database, not by the application\ndo $$\nbegin\n  insert into orders (customer_id, total_cents) values (999, 100);\nexception when foreign_key_violation then\n  raise notice \'refused: customer 999 does not exist\';\nend $$;\n\ndo $$\nbegin\n  insert into orders (customer_id, total_cents) values (1, -50);\nexception when check_violation then\n  raise notice \'refused: total must be positive\';\nend $$;\n\ndo $$\nbegin\n  insert into orders (customer_id, status, total_cents) values (1, \'lost\', 100);\nexception when check_violation then\n  raise notice \'refused: status is not one of the four\';\nend $$;\n\ndo $$\nbegin\n  insert into customers (email) values (\'asha@example.com\');\nexception when unique_violation then\n  raise notice \'refused: that email already exists\';\nend $$;\n\ninsert into orders (customer_id, total_cents) values (1, 4990);\nselect id, status, total_cents, placed_at is not null as has_time from orders;',
  },
  {
   'name': 'SELECT and joins: say what you need, not how to get it',
   'body': 'A join combines rows from two tables on a condition. INNER JOIN keeps only the matches, LEFT JOIN keeps every row on the left and fills nulls where nothing matched, and the difference shows up as the customer with no orders that disappears from a report. Aggregate with GROUP BY and filter the groups with HAVING, not WHERE: WHERE runs before grouping and cannot see a count. A subquery in the select list runs once per output row, which is fine for one row and a hundred queries for a hundred, so a join or a lateral is usually what you meant. LATERAL is the one to reach for when the second table\'s query depends on the first row, such as the latest order per customer, because it is still one statement and the planner can use an index per row. The mistake it prevents is the report that silently omits customers with no orders, and the page that issues one query per row because the subquery looked simpler than a join. The listing has the inner and left comparison, a HAVING filter and a lateral for the latest order.',
   'code': 'create table customers (id int primary key, name text not null);\ncreate table orders (\n  id bigint generated always as identity primary key,\n  customer_id int not null references customers (id),\n  total_cents bigint not null,\n  placed_at timestamptz not null\n);\n\ninsert into customers values (1, \'asha\'), (2, \'ravi\'), (3, \'meera\');\ninsert into orders (customer_id, total_cents, placed_at) values\n  (1, 4990, \'2026-12-01T10:00:00+05:30\'),\n  (1, 12900, \'2026-12-20T10:00:00+05:30\'),\n  (2, 7500, \'2026-12-10T10:00:00+05:30\');\n\n-- inner join: meera has no orders and disappears\nselect c.name, count(o.id) as orders\nfrom customers c\njoin orders o on o.customer_id = c.id\ngroup by c.name\norder by c.name;\n\n-- left join keeps her, and coalesce turns the null into a readable zero\nselect c.name, count(o.id) as orders, coalesce(sum(o.total_cents), 0) as cents\nfrom customers c\nleft join orders o on o.customer_id = c.id\ngroup by c.name\norder by c.name;\n\n-- having filters groups; where cannot see an aggregate\nselect c.name, sum(o.total_cents) as cents\nfrom customers c\njoin orders o on o.customer_id = c.id\ngroup by c.name\nhaving sum(o.total_cents) > 5000\norder by cents desc;\n\n-- lateral: the latest order per customer, one statement, index per row\nselect c.name, latest.total_cents, latest.placed_at\nfrom customers c\nleft join lateral (\n  select total_cents, placed_at\n  from orders o\n  where o.customer_id = c.id\n  order by placed_at desc\n  limit 1\n) latest on true\norder by c.name;',
  },
  {
   'name': 'Indexes: a B-tree, an order, and a cost you pay on writes',
   'body': 'An index is a sorted structure that lets the planner find rows without reading the whole table. A B-tree index on one column helps equality and range filters on that column. A composite index on (a, b) helps queries that filter by a, or by a and b, but not by b alone, because the entries are sorted by a first: the order of the columns is the whole design. An index also makes every insert, update and delete slower and takes space, so index what the queries need rather than every column, and drop the ones nothing uses. A partial index, with a WHERE clause, is smaller and faster when the query always filters on the same condition, such as the unpaid orders that are one percent of the table. A covering index with INCLUDE lets an index-only scan answer the query without visiting the table, which matters on a hot read path. The mistake it prevents is the index on (status, created_at) that a query filtering only by created_at cannot use, and the six indexes that make a bulk load take four times as long. The listing creates the composite and partial indexes and shows the plans that use them.',
   'code': 'create table orders (\n  id bigint generated always as identity primary key,\n  customer_id int not null,\n  status text not null,\n  total_cents bigint not null,\n  created_at timestamptz not null\n);\n\ninsert into orders (customer_id, status, total_cents, created_at)\nselect (i % 500) + 1,\n       case when i % 50 = 0 then \'pending\' else \'paid\' end,\n       1000 + (i % 9000),\n       timestamptz \'2026-01-01\' + (i || \' minutes\')::interval\nfrom generate_series(1, 100000) as i;\n\nanalyze orders;\n\n-- composite: usable for customer_id, or customer_id plus created_at, not created_at alone\ncreate index orders_customer_created_idx on orders (customer_id, created_at desc);\n\n-- partial: only the rows the unpaid-orders query ever looks at\ncreate index orders_pending_idx on orders (created_at) where status = \'pending\';\n\n-- covering: the read path never touches the heap\ncreate index orders_covering_idx on orders (customer_id) include (total_cents);\n\nexplain (analyze, costs off, timing off, summary off)\nselect id, total_cents from orders where customer_id = 42 order by created_at desc limit 5;\n\nexplain (analyze, costs off, timing off, summary off)\nselect count(*) from orders where status = \'pending\' and created_at > \'2026-02-01\';\n\nselect indexrelname, pg_size_pretty(pg_relation_size(indexrelid)) as size\nfrom pg_stat_user_indexes\nwhere relname = \'orders\'\norder by pg_relation_size(indexrelid) desc;',
  },
  {
   'name': 'EXPLAIN ANALYZE: the plan is the diagnosis',
   'body': 'EXPLAIN shows the plan the planner chose and its estimate; EXPLAIN ANALYZE runs the query and adds what actually happened. Read it inside out: the innermost node runs first, and its cost feeds the node above. Two things are worth looking at before anything else. The estimated rows against the actual rows, because a large mismatch means stale statistics, a correlated column the planner assumes independent, or an expression it cannot estimate, and a bad estimate is what produces a bad plan. And the node with the biggest actual time, which is where the work is, not necessarily the node that looks expensive. A sequential scan on a small table is correct, and an index scan that reads the whole table through the index is slower than the scan it replaced; the plan is not a score, it is a description. Run ANALYZE when the data changes shape, and keep the plan for the query that got slow in the incident notes. The mistake it prevents is rewriting a query that was fine while the real cost sat in a nested loop over a table the planner thought had ten rows. The listing compares the estimate with the truth.',
   'code': 'create table events (\n  id bigint generated always as identity primary key,\n  tenant_id int not null,\n  kind text not null,\n  payload jsonb not null,\n  created_at timestamptz not null\n);\n\n-- a skewed distribution: one tenant owns almost everything\ninsert into events (tenant_id, kind, payload, created_at)\nselect case when g % 1000 = 0 then 2 else 1 end,\n       case when g % 7 = 0 then \'signup\' else \'view\' end,\n       jsonb_build_object(\'i\', g),\n       timestamptz \'2026-01-01\' + (g || \' seconds\')::interval\nfrom generate_series(1, 200000) as g;\n\n-- statistics before the first plan, or the estimate is a guess\nanalyze events;\n\n-- one node per plan: a parallel scan reports rows per worker, which hides a small actual count\nset max_parallel_workers_per_gather = 0;\n\nexplain (analyze, timing off, summary off)\nselect count(*) from events where tenant_id = 2 and kind = \'signup\';\n\n-- a filter the planner cannot estimate from a plain column statistic\nexplain (analyze, timing off, summary off)\nselect count(*) from events where payload ->> \'i\' = \'777\';\n\nselect relname, n_live_tup, last_analyze, last_autoanalyze\nfrom pg_stat_user_tables where relname = \'events\';\n\n-- the fix for an expression filter: statistics for the expression itself\ncreate statistics events_payload_i on (payload ->> \'i\') from events;\nanalyze events;\n\nexplain (analyze, timing off, summary off)\nselect count(*) from events where payload ->> \'i\' = \'777\';',
  },
  {
   'name': 'Transactions and isolation: the lost update',
   'body': 'A transaction groups statements into all-or-nothing, and PostgreSQL defaults to READ COMMITTED, where each statement sees a snapshot taken when that statement started. Two concurrent transactions can therefore both read the same balance, both subtract, and one write disappears, because neither saw the other\'s change. Three fixes exist and each has a cost. An explicit row lock, SELECT FOR UPDATE, makes the second transaction wait and then read the new value, which serialises the two requests on that row. A version column with a WHERE check makes the second update affect zero rows, which the application must notice and turn into a retry or a conflict response; this is optimistic and cheap when conflicts are rare. A SERIALIZABLE transaction lets the database detect the dangerous interleaving and abort one with a serialization failure, which also means the application must retry. Whichever you choose, the retry loop is part of the design, because a conflict that surfaces as a 500 is a lost order. The mistake it prevents is the double-spent balance and the stock count that goes negative under load. The listing shows the optimistic check returning zero rows.',
   'code': 'create table accounts (\n  id      int primary key,\n  balance bigint not null,\n  version int not null default 0,\n  constraint balance_never_negative check (balance >= 0)\n);\n\ninsert into accounts (id, balance) values (1, 10000);\n\n-- transaction A reads the row and holds the value\nbegin;\nselect balance, version from accounts where id = 1;      -- 10000, version 0\n\n-- transaction B, simulated here, commits a withdrawal first\nupdate accounts set balance = balance - 4000, version = version + 1 where id = 1;\n\n-- A\'s write must refuse to apply on top of the stale version\nupdate accounts\nset balance = balance - 3000, version = version + 1\nwhere id = 1 and version = 0;                             -- UPDATE 0\ncommit;\n\nselect balance, version from accounts where id = 1;       -- 6000, version 1\n\n-- the pessimistic version: lock the row, then act on what you read\nbegin;\nselect balance from accounts where id = 1 for update;     -- the second session waits here\nupdate accounts set balance = balance - 1000 where id = 1;\ncommit;\n\n-- and the constraint is the last line of defence, not the first\ndo $$\nbegin\n  update accounts set balance = -1 where id = 1;\nexception when check_violation then\n  raise notice \'refused: the balance would go negative\';\nend $$;\n\nselect id, balance, version from accounts;',
  },
  {
   'name': 'Migrations and locks: change the schema while it is serving',
   'body': 'A migration is a schema change applied to a database that is already serving traffic, and the danger is not the change, it is the lock it takes and how long it holds it. Most ALTER TABLE statements take an ACCESS EXCLUSIVE lock, which blocks reads as well as writes for the duration; adding a column with a volatile default rewrote the whole table before PostgreSQL 11, and changing a column type still does. The safe pattern is expand and contract. Add the new column as nullable, which is a metadata-only change; backfill it in batches so no single transaction holds locks for minutes; add the constraint as NOT VALID, which checks only new rows, then VALIDATE it separately without blocking writes; build the index with CREATE INDEX CONCURRENTLY, which does not block and cannot run inside a transaction; and only then set NOT NULL, in a version that can prove it from a validated check. Set lock_timeout so a migration that cannot get its lock fails fast instead of queueing every query behind it. The mistake it prevents is the deploy that takes a lock and turns a one-second migration into a two-minute outage. The listing runs the whole sequence.',
   'code': 'set lock_timeout = \'2s\';          -- fail fast rather than queue every query behind the lock\n\ncreate table couriers (id bigint primary key, name text not null);\ninsert into couriers values (1, \'blue-dart\'), (2, \'delhivery\');\n\ncreate table orders (id bigint generated always as identity primary key, total_cents bigint not null);\ninsert into orders (total_cents) select 1000 + g from generate_series(1, 20000) as g;\n\n-- 1. expand: a nullable column is metadata only, no rewrite\nalter table orders add column courier_id bigint;\n\n-- 2. backfill in batches, so no statement holds a long transaction\nupdate orders set courier_id = (id % 2) + 1 where courier_id is null and id <= 10000;\nupdate orders set courier_id = (id % 2) + 1 where courier_id is null;\n\n-- 3. an index that does not block writes, and cannot run inside a transaction block\ncreate index concurrently orders_courier_idx on orders (courier_id);\n\n-- 4. the constraint checks new rows only, then validation scans without blocking writes\nalter table orders\n  add constraint orders_courier_fk foreign key (courier_id) references couriers (id) not valid;\nalter table orders validate constraint orders_courier_fk;\n\n-- 5. contract: now the column can be required, and the old path can be dropped\nalter table orders alter column courier_id set not null;\n\nselect count(*) as rows, count(courier_id) as with_courier from orders;\nselect conname, convalidated from pg_constraint where conrelid = \'orders\'::regclass order by conname;\nselect indexname from pg_indexes where tablename = \'orders\' order by indexname;',
  },
  {
   'name': 'Window functions: the report queries people write in code',
   'body': 'A window function computes across a set of rows related to the current row without collapsing them, which is exactly what a GROUP BY cannot do: you keep every row and add a column computed over a partition of them. row_number numbers the rows in a partition, rank and dense_rank handle ties differently, lag and lead look at neighbouring rows, and sum(...) OVER (PARTITION BY ... ORDER BY ...) gives a running total. The PARTITION BY defines the group, the ORDER BY defines the sequence within it, and the frame clause decides which rows the aggregate sees, with the default being everything from the start of the partition up to the current row, which is why a running total works without saying so. The classic use is top-N per group, where row_number in a subquery and a filter on it replaces a loop in the application. They are also the difference between one query and a thousand. The mistake it prevents is fetching 50,000 rows into the application to compute a rank or a running total in JavaScript, which is slow, uses memory, and gets the tie handling wrong. The listing has the ranking, the running total and the top two per category.',
   'code': 'create table sales (\n  id bigint generated always as identity primary key,\n  region text not null,\n  sold_on date not null,\n  cents bigint not null\n);\n\ninsert into sales (region, sold_on, cents) values\n  (\'west\', \'2026-12-01\', 1200), (\'west\', \'2026-12-02\', 800), (\'west\', \'2026-12-03\', 800),\n  (\'east\', \'2026-12-01\', 5000), (\'east\', \'2026-12-02\', 1500),\n  (\'north\', \'2026-12-01\', 300);\n\nselect region, sold_on, cents,\n       row_number() over (partition by region order by sold_on) as seq,\n       sum(cents) over (partition by region order by sold_on\n                        rows between unbounded preceding and current row) as running_cents,\n       lag(cents) over (partition by region order by sold_on) as previous_cents,\n       rank() over (partition by region order by cents desc) as cents_rank\nfrom sales\norder by region, sold_on;\n\n-- top two sales per region: a subquery, then a filter on the window result\nselect region, sold_on, cents\nfrom (\n  select region, sold_on, cents,\n         row_number() over (partition by region order by cents desc, sold_on) as rn\n  from sales\n) ranked\nwhere rn <= 2\norder by region, cents desc;\n\n-- share of the region total, without a second pass over the table\nselect region, sold_on, cents,\n       round(100.0 * cents / sum(cents) over (partition by region), 1) as pct_of_region\nfrom sales\norder by region, sold_on;',
  },
  {
   'name': 'From the application: N+1, pooling and pagination',
   'body': 'Most slow pages are not slow SQL, they are a hundred fast queries. An ORM that loads a list and then fetches a relation per row is the N+1 problem: one query for the page and one per item, each a network round trip, and the database is idle between them. The fix is a join, a prefetch, or a batched IN over the ids you already have, and the symptom is a page that is fast with ten rows and slow with a hundred. Connections are expensive on both sides: a PostgreSQL backend is a process with its own memory, so the pool is sized to the database\'s capacity, not to your traffic, and a pool of a hundred against a database that handles twenty is a way to make an outage. Pagination is the third: OFFSET 10000 makes the database read 10020 rows and throw 10000 away, while keyset pagination, WHERE (created_at, id) < (last_created_at, last_id) ORDER BY created_at DESC, id DESC LIMIT 20, starts at the right place and costs the same at page one and page nine hundred. The mistake it prevents is the list page that degrades with size and the pool that saturates the database under a spike. The listing shows the two pagination plans side by side.',
   'code': 'create table orders (\n  id bigint generated always as identity primary key,\n  customer_id int not null,\n  total_cents bigint not null,\n  created_at timestamptz not null\n);\n\ninsert into orders (customer_id, total_cents, created_at)\nselect (g % 2000) + 1, 1000 + (g % 5000), timestamptz \'2026-01-01\' + (g || \' minutes\')::interval\nfrom generate_series(1, 200000) as g;\n\ncreate index orders_created_id_idx on orders (created_at desc, id desc);\nanalyze orders;\n\n-- the N+1 shape: one query per customer, which the application loops over\nselect id, total_cents from orders where customer_id = 42 order by created_at desc limit 5;\n\n-- the same page in one statement\nselect c.customer_id, o.id, o.total_cents\nfrom (select 42 as customer_id union all select 43 union all select 44) c\njoin lateral (\n  select id, total_cents from orders o\n  where o.customer_id = c.customer_id\n  order by created_at desc limit 5\n) o on true;\n\n-- offset: reads and discards everything before the page\nexplain (analyze, timing off, summary off)\nselect id from orders order by created_at desc, id desc offset 100000 limit 20;\n\n-- keyset: starts at the last row of the previous page, so the cost is flat\nexplain (analyze, timing off, summary off)\nselect id from orders\nwhere (created_at, id) < (timestamptz \'2026-05-10 12:00:00+05:30\', 5000)\norder by created_at desc, id desc\nlimit 20;',
  },
  {
   'name': 'Primary keys: identity, UUID, and what the key is for',
   'body': 'A primary key identifies a row, and it is also an index, so its size and its insert pattern are performance decisions before they are anything else. A surrogate key, an identity column backed by a sequence, is eight bytes and always increasing, so new rows land at the right edge of the index, in the same few pages that stay in cache, and the index stays compact. A natural key, an invoice number or a username, is meaningful but wider, and it changes when the business changes, which is why it usually gets a UNIQUE constraint beside a surrogate key rather than becoming one. A random UUIDv4 is unique without asking the database, which is what distributed writers want, but random values scatter inserts across the whole index: every insert touches a different leaf page, the index grows, and the write amplification shows up on a busy table. A time-ordered UUID, the v7 layout, gives you both, unique without coordination and roughly sequential. The mistake it prevents is the table keyed by a random UUID where the index is twice the size and the insert rate is a third of what the disk can do, which nobody notices until the table is large. The listing measures the index size and the key width.',
   'code': 'create table orders_seq (\n  id bigint generated always as identity primary key,\n  total_cents bigint not null\n);\n\ncreate table orders_uuid (\n  id uuid primary key default gen_random_uuid(),\n  total_cents bigint not null\n);\n\ninsert into orders_seq (total_cents)\nselect 1000 + (g % 5000) from generate_series(1, 100000) as g;\n\ninsert into orders_uuid (total_cents)\nselect 1000 + (g % 5000) from generate_series(1, 100000) as g;\n\nselect \'orders_seq\' as table_name,\n       pg_size_pretty(pg_relation_size(\'orders_seq_pkey\')) as pk_index,\n       pg_size_pretty(pg_relation_size(\'orders_seq\')) as heap\nunion all\nselect \'orders_uuid\',\n       pg_size_pretty(pg_relation_size(\'orders_uuid_pkey\')),\n       pg_size_pretty(pg_relation_size(\'orders_uuid\'));\n\n-- a natural key beside the surrogate, not instead of it\ncreate table invoices (\n  id bigint generated always as identity primary key,\n  invoice_no text not null,\n  constraint invoices_no_unique unique (invoice_no)\n);\n\ninsert into invoices (invoice_no) values (\'INV-2026-0001\'), (\'INV-2026-0002\');\nselect id, invoice_no from invoices order by id;\n\n-- what the key is for: a stable reference another table can point at forever\ncreate table invoice_lines (\n  id bigint generated always as identity primary key,\n  invoice_id bigint not null references invoices (id) on delete cascade,\n  cents bigint not null\n);\ninsert into invoice_lines (invoice_id, cents) values (1, 4990), (1, 1290);\nselect i.invoice_no, sum(l.cents) as total\nfrom invoices i join invoice_lines l on l.invoice_id = i.id\ngroup by i.invoice_no;',
  },
  {
   'name': 'NULL is not a value: three-valued logic',
   'body': 'NULL means unknown, so every comparison with it returns unknown rather than true or false, and WHERE keeps only the rows where the condition is true. That single rule explains the three bugs people hit. email <> \'a@example.com\' silently drops the rows where email is NULL, because unknown is not true. NOT IN with a NULL anywhere in the list returns no rows at all, because every comparison becomes unknown, which is why NOT EXISTS is the safer shape for a subquery. And count(email) counts only non-null values while count(*) counts rows, so the two disagree exactly where the data is incomplete. Test with IS NULL and IS NOT NULL, use IS DISTINCT FROM when NULL should be treated as a value that differs from everything, and use coalesce for a display default rather than for a filter. Give a column NOT NULL when the business rule says it must always be present: that is the cheapest bug you will ever prevent, and the constraint documents the rule. The mistake it prevents is the reconciliation report that quietly skips every row with a missing field, which is the set of rows you most wanted to see. The listing runs each trap and then the correct version.',
   'code': 'create table accounts (\n  id int primary key,\n  email text,\n  owner text\n);\n\ninsert into accounts (id, email, owner) values\n  (1, \'asha@example.com\', \'asha\'),\n  (2, NULL, \'ravi\'),\n  (3, \'meera@example.com\', \'meera\');\n\n-- the comparison silently drops the null row\nselect count(*) as rows_kept from accounts where email <> \'asha@example.com\';\n\n-- the correct question, asked explicitly\nselect count(*) as rows_kept\nfrom accounts\nwhere email is distinct from \'asha@example.com\';\n\n-- not in with a null in the list returns nothing at all\nselect count(*) as from_not_in\nfrom accounts\nwhere id not in (select id from accounts where owner = \'meera\' or email is null);\n\n-- not exists asks the same question and survives the null\nselect count(*) as from_not_exists\nfrom accounts a\nwhere not exists (\n  select 1 from accounts b where b.id = a.id and (b.owner = \'meera\' or b.email is null)\n);\n\n-- count of a column against count of rows\nselect count(*) as rows, count(email) as with_email, count(*) - count(email) as missing from accounts;\n\n-- coalesce is for display, not for hiding a missing value in a filter\nselect id, coalesce(email, \'(none)\') as shown, email is null as missing from accounts order by id;\n\n-- unknown in a check constraint passes: the row is allowed because the result is not false\nalter table accounts add constraint owner_not_blank check (owner <> \'\');\ninsert into accounts (id, email, owner) values (4, \'x@example.com\', null);\nselect id, owner, owner is null as owner_unknown from accounts where id = 4;',
  },
  {
   'name': 'Normalisation, and the denormalisation you choose on purpose',
   'body': 'Normalisation is one fact in one place: a customer\'s city lives on the customer, not copied onto every order, so an update cannot leave two answers. Third normal form, the usual stopping point for application tables, means every non-key column depends on the key, the whole key and nothing but the key: no repeating group, no partial dependency, no fact that belongs to another entity. Denormalisation is a deliberate copy made for a read that is too hot or a join that is too wide, and it is only safe when something keeps the copy true. Three mechanisms do that: a generated column, computed by the database on write and impossible to forget; a trigger, for a value that depends on another table; and a job with a reconciliation query, for a copy that is allowed to lag. The interview question is never the definition of 3NF, it is when you would break it and what you would do to keep the copy honest. The mistake it prevents is the orders table with a customer_city that is right for new rows and wrong for the last three years of them, discovered by a finance report. The listing has both: the normalised pair, then a copy with a trigger and a query that proves it agrees.',
   'code': 'create table customers (id int primary key, name text not null, city text not null);\ncreate table orders (\n  id bigint generated always as identity primary key,\n  customer_id int not null references customers (id),\n  cents bigint not null,\n  tax_cents bigint generated always as (round(cents * 0.18)) stored   -- derived, always right\n);\n\ninsert into customers values (1, \'asha\', \'Pune\'), (2, \'ravi\', \'Mumbai\');\ninsert into orders (customer_id, cents) values (1, 1000), (1, 2500), (2, 800);\n\n-- normalised: the city is read from the customer, one fact in one place\nselect o.id, c.city, o.cents, o.tax_cents\nfrom orders o join customers c on c.id = o.customer_id\norder by o.id;\n\n-- denormalised on purpose: a copy kept true by a trigger, for a report that cannot join\nalter table orders add column customer_city text;\n\ncreate function copy_city() returns trigger language plpgsql as $$\nbegin\n  select city into new.customer_city from customers where id = new.customer_id;\n  return new;\nend $$;\n\ncreate trigger orders_copy_city\n  before insert or update of customer_id on orders\n  for each row execute function copy_city();\n\nupdate orders set customer_id = customer_id;      -- fires the trigger for the existing rows\nselect id, customer_city, cents from orders order by id;\n\n-- the copy has to follow the source, or it is a second answer\nupdate customers set city = \'Pimpri\' where id = 1;\nselect id, customer_city from orders where customer_id = 1 order by id;   -- still Pune\n\n-- so the trigger also belongs on the source, and the reconciliation query proves it\ncreate function sync_city() returns trigger language plpgsql as $$\nbegin\n  update orders set customer_city = new.city where customer_id = new.id;\n  return new;\nend $$;\n\ncreate trigger customers_sync_city\n  after update of city on customers\n  for each row execute function sync_city();\n\nupdate customers set city = \'Pune\' where id = 1;\nselect count(*) as rows_disagreeing\nfrom orders o join customers c on c.id = o.customer_id\nwhere o.customer_city is distinct from c.city;',
  },
  {
   'name': 'INSERT ON CONFLICT: the upsert that is one statement',
   'body': 'Read, decide, then insert or update is two statements with a race between them: two requests both find nothing and both insert, and the unique index turns one of them into an error the application did not expect. INSERT ... ON CONFLICT does the decision inside one statement, so the unique index arbitrates and the loser takes the update branch instead of failing. DO UPDATE sees the existing row and the rejected row, the latter as EXCLUDED, which is how you add to a counter, take the maximum, or replace only the fields that arrived. DO NOTHING makes a retry harmless, which is what an idempotent consumer wants. A conflict target is required for DO UPDATE, so the database knows which index decides: a unique index on (sku) or on a partial predicate. Under READ COMMITTED the statement is safe; under REPEATABLE READ a concurrent upsert can still raise a serialization failure, so the caller retries the transaction. The mistake it prevents is the duplicate row the application swore it had prevented, and the inventory count that resets to a stale value because the update overwrote it. The listing has the counter, the retry-safe insert and the partial index.',
   'code': 'create table stock (\n  sku text primary key,\n  qty int not null default 0,\n  updated_at timestamptz not null default now()\n);\n\n-- add to a counter: the row and the increment happen in one statement\ninsert into stock (sku, qty) values (\'tea\', 5)\non conflict (sku) do update\nset qty = stock.qty + excluded.qty, updated_at = now();\n\ninsert into stock (sku, qty) values (\'tea\', 7)\non conflict (sku) do update\nset qty = stock.qty + excluded.qty, updated_at = now();\n\nselect sku, qty from stock;\n\n-- retry-safe: the second delivery of the same event changes nothing and raises nothing\ninsert into stock (sku, qty) values (\'mug\', 3) on conflict (sku) do nothing;\ninsert into stock (sku, qty) values (\'mug\', 3) on conflict (sku) do nothing;\nselect sku, qty from stock order by sku;\n\n-- a conflict target can be a partial unique index, so only one active job per queue\ncreate table jobs (id bigint generated always as identity primary key, queue text not null,\n                   state text not null default \'running\');\ncreate unique index jobs_one_running on jobs (queue) where state = \'running\';\n\ninsert into jobs (queue) values (\'email\') on conflict (queue) where state = \'running\' do nothing;\ninsert into jobs (queue) values (\'email\') on conflict (queue) where state = \'running\' do nothing;\nselect queue, count(*) as running from jobs group by queue;\n\n-- the returning clause tells the caller which branch ran\ninsert into stock (sku, qty) values (\'pot\', 1)\non conflict (sku) do update set qty = stock.qty + excluded.qty\nreturning sku, qty, (xmax = 0) as inserted;',
  },
  {
   'name': 'WITH: named steps and recursive queries',
   'body': 'A common table expression names a subquery, so a five-step report reads top to bottom instead of inside out, and a step that is used twice is written once. Since PostgreSQL 12 the planner inlines a plain CTE by default, so it is a readability tool rather than the optimisation fence it used to be; write MATERIALIZED when you want it evaluated once, which is right when the CTE is expensive and referenced many times, and wrong when it would force a scan the planner could have avoided. WITH RECURSIVE is the part with real power: an anchor query produces the first rows, then a query that joins the CTE to itself produces the next, repeated until it returns nothing. That walks an org chart, a category tree, a bill of materials or a graph in one statement instead of a loop in the application, which is one round trip instead of one per level. Always carry a depth column and a stopping condition, because a cycle in the data makes the recursion run until the database runs out of memory. The mistake it prevents is the org chart built with twenty queries, one per level, and the cycle that hangs the reporting job. The listing has both a legible report and a recursive walk with a cycle guard.',
   'code': 'create table employees (\n  id int primary key,\n  name text not null,\n  manager_id int references employees (id)\n);\n\ninsert into employees values\n  (1, \'asha\', null), (2, \'ravi\', 1), (3, \'meera\', 1),\n  (4, \'dev\', 2), (5, \'nisha\', 2), (6, \'omar\', 4);\n\n-- named steps: each one is readable on its own\nwith direct_reports as (\n  select manager_id, count(*) as reports from employees where manager_id is not null group by manager_id\n), managers as (\n  select id, name from employees where id in (select manager_id from direct_reports)\n)\nselect m.name, d.reports\nfrom managers m join direct_reports d on d.manager_id = m.id\norder by d.reports desc, m.name;\n\n-- recursive: the whole tree under asha, with a depth and the path that produced it\nwith recursive walk as (\n  select id, name, manager_id, 0 as depth, array[id] as visited\n  from employees where id = 1\n  union all\n  select e.id, e.name, e.manager_id, w.depth + 1, w.visited || e.id\n  from employees e join walk w on e.manager_id = w.id\n  where not (e.id = any (w.visited))          -- the cycle guard: a node appears once per path\n)\nselect depth, repeat(\'  \', depth) || name as org, visited\nfrom walk\norder by visited;',
  },
  {
   'name': 'MVCC: an UPDATE writes a new row, and VACUUM cleans up',
   'body': 'PostgreSQL keeps several versions of a row so a reader never waits for a writer and a writer never waits for a reader: that is multiversion concurrency control, and it is why SELECT does not block an UPDATE. An UPDATE marks the old version dead and writes a new one; a DELETE only marks it dead. Every row carries xmin, the transaction that created it, and xmax, the one that deleted or superseded it, and a snapshot decides which versions it may see. Dead versions stay on disk until VACUUM reclaims them, so a table with heavy updates grows even when the row count is flat, and every index keeps entries pointing at versions nobody can see. A long-running transaction, or an idle one left open, holds the cleanup back, because vacuum cannot remove a version a snapshot might still need; that is the most common cause of bloat. Autovacuum does the work in the background, and on a high-churn table you lower its threshold so it runs more often than the default fraction allows. The mistake it prevents is a 40GB table holding 2GB of data, and the wraparound warning that arrives after a year of ignoring it. The listing shows the versions, the dead tuples and what vacuum does to them.',
   'code': 'create table counters (id int primary key, value int not null);\ninsert into counters select g, 0 from generate_series(1, 5000) as g;\n\n-- xmin is the transaction that created this version; xmax is the one that ended it\nselect id, value, xmin, xmax from counters where id = 1;\n\nupdate counters set value = value + 1;             -- 5000 new versions, 5000 dead ones\n\n-- the collector is asynchronous, so this number lags the truth by a second or two\nselect n_live_tup, n_dead_tup from pg_stat_user_tables where relname = \'counters\';\n\nvacuum counters;\n\n-- the visible version is the newest one, and the old ones are reclaimable after vacuum\nselect id, value, xmin, xmax from counters where id = 1;\n\n-- vacuum marks pages reusable; it does not shrink the file. only VACUUM FULL does that.\nselect pg_size_pretty(pg_relation_size(\'counters\')) as heap_after_vacuum;',
  },
  {
   'name': 'Locks: rows, advisory locks and deadlocks',
   'body': 'Every statement takes locks and most of the time you never think about them. A plain SELECT takes no lock that blocks a writer, thanks to MVCC. SELECT FOR UPDATE takes a row lock so a read-then-write cannot interleave, and it is held until the transaction ends, which is why the transaction must be short. A deadlock happens when two transactions each hold a lock the other wants: PostgreSQL detects it after about a second and kills one with error 40P01, so the application must retry, because the deadlock is not a bug in the database but a pattern in the code. Three habits prevent most of them: keep transactions short, take locks in a consistent order, and set lock_timeout so a request fails fast instead of queueing behind a lock forever. Advisory locks are the escape hatch for things that are not rows, a nightly job, a migration, a per-customer serialisation, and pg_blocking_pids tells you who is waiting on whom when something is stuck. The mistake it prevents is the two updates that deadlock every night at the same time, and the migration that waits for a lock while every query queues behind it. The listing takes a row lock, an advisory lock, and reads the lock table.',
   'code': 'create table accounts (id int primary key, balance bigint not null);\ninsert into accounts values (1, 10000), (2, 5000);\n\n-- a row lock, held until the transaction ends, so the second session waits here\nbegin;\nselect balance from accounts where id = 1 for update;\nupdate accounts set balance = balance - 100 where id = 1;\nselect pid, locktype, relation::regclass, mode, granted\nfrom pg_locks where relation = \'accounts\'::regclass and locktype = \'relation\';\ncommit;\n\n-- fail fast rather than queue behind a lock\nset lock_timeout = \'100ms\';\ndo $$\nbegin\n  perform pg_advisory_lock(42);\n  raise notice \'advisory lock taken\';\n  perform pg_advisory_unlock(42);\nexception when others then\n  raise notice \'could not take the lock: %\', sqlerrm;\nend $$;\n\n-- advisory locks serialise things that are not rows: one nightly job at a time\nselect pg_try_advisory_lock(9001) as got_the_job;\nselect pg_try_advisory_lock(9001) as second_attempt;   -- false in another session\nselect pg_advisory_unlock(9001);\n\n-- who is waiting on whom, which is the first query to run when something is stuck\nselect pid, state, wait_event_type, wait_event, left(query, 40) as query\nfrom pg_stat_activity\nwhere datname = current_database() and state <> \'idle\'\norder by query_start;\n\nselect pg_blocking_pids(pg_backend_pid()) as blockers_of_this_session;',
  },
  {
   'name': 'Partitioning a table that only grows',
   'body': 'A table that grows without bound eventually makes every index deep, every vacuum longer, and every retention delete a bloat generator: DELETE marks rows dead and leaves the space behind. Declarative partitioning splits the table into child tables by range or by list, and the planner reads only the partitions a query needs, which is why a filter on the partition key stays fast at any size. The other win is retention: detaching and dropping last year\'s partition is a metadata operation that takes milliseconds, while deleting the same rows takes hours and leaves dead tuples behind. The costs are real. The partition key must be part of every unique constraint, so a primary key becomes (id, created_at) rather than id. A query without the partition key reads every partition. And too many partitions make planning slower, so partition by month or by tenant, not by day, unless the volume genuinely demands it. The mistake it prevents is the events table that is 900GB with a two-hour retention job that never keeps up, and the delete that blocks replication for a day. The listing has the range partitions, the pruning plan and the retention drop.',
   'code': 'create table events (\n  id bigint generated always as identity,\n  created_at timestamptz not null,\n  tenant_id int not null,\n  payload jsonb not null,\n  primary key (id, created_at)                 -- the partition key must be in the key\n) partition by range (created_at);\n\ncreate table events_2026_10 partition of events\n  for values from (\'2026-10-01\') to (\'2026-11-01\');\ncreate table events_2026_11 partition of events\n  for values from (\'2026-11-01\') to (\'2026-12-01\');\ncreate table events_2026_12 partition of events\n  for values from (\'2026-12-01\') to (\'2027-01-01\');\n\ninsert into events (created_at, tenant_id, payload)\nselect timestamptz \'2026-10-01\' + (g || \' hours\')::interval, (g % 50) + 1, jsonb_build_object(\'g\', g)\nfrom generate_series(1, 2000) as g;\n\n-- the planner reads one partition, not three\nexplain (analyze, timing off, summary off)\nselect count(*) from events where created_at >= \'2026-11-05\' and created_at < \'2026-11-06\';\n\n-- a query without the partition key has to read all of them\nexplain (analyze, timing off, summary off)\nselect count(*) from events where tenant_id = 7;\n\nselect tableoid::regclass as partition, count(*) as rows\nfrom events group by 1 order by 1;\n\n-- retention: dropping a partition is metadata, not a row-by-row delete\nalter table events detach partition events_2026_10;\ndrop table events_2026_10;\n\nselect count(*) as remaining from events;',
  },
  {
   'name': 'JSONB: when a column should be a document',
   'body': 'JSONB stores a parsed document, so you can query into it, index it and change one key without rewriting the whole value, and it keeps the keys in a normalised order with duplicates removed. It is the right tool for attributes that differ per row, a webhook payload you must keep verbatim for a dispute, or a shape that changes weekly while the product is still being discovered. It is the wrong tool for anything you filter, join or aggregate on constantly, because those belong in columns with types and constraints: a document cannot have a foreign key, a check on a nested field is awkward, and every read pays for parsing. The operators you will use are -> for a jsonb value and ->> for text, #> and #>> for a path, @> for containment, and jsonb_set for a targeted update. Index the whole document with GIN when you search it in many ways, or one expression with a b-tree when you always filter the same key; GIN is larger and slower to write, so it is not the default choice. The mistake it prevents is a jsonb column used as a schema-free dumping ground that becomes the only place a business rule lives, unenforced and unindexed. The listing has the operators, both index types and a targeted update.',
   'code': 'create table products (\n  id bigint generated always as identity primary key,\n  sku text not null,\n  attrs jsonb not null,\n  created_at timestamptz not null default now()\n);\n\ninsert into products (sku, attrs) values\n  (\'tea\',  \'{"colour": "green", "size": "250g", "tags": ["drink", "hot"]}\'),\n  (\'mug\',  \'{"colour": "white", "size": "350ml", "tags": ["kitchen"]}\'),\n  (\'pot\',  \'{"colour": "black", "size": "1l", "tags": ["kitchen", "hot"]}\');\n\n-- ->> returns text, -> returns jsonb, #>> walks a path\nselect sku, attrs ->> \'colour\' as colour, attrs -> \'tags\' as tags, attrs #>> \'{tags,0}\' as first_tag\nfrom products order by sku;\n\n-- containment: does the document contain this fragment\nselect sku from products where attrs @> \'{"colour": "black"}\' order by sku;\n\n-- a key that only some rows have\nselect sku, attrs ->> \'size\' as size from products where attrs ? \'size\' order by sku;\n\n-- one index for many shapes, one expression index for a single hot filter\ncreate index products_attrs_gin on products using gin (attrs);\ncreate index products_colour_btree on products ((attrs ->> \'colour\'));\n\nexplain (analyze, timing off, summary off)\nselect sku from products where attrs @> \'{"tags": ["kitchen"]}\';\n\nexplain (analyze, timing off, summary off)\nselect sku from products where attrs ->> \'colour\' = \'green\';\n\n-- change one key without rewriting the rest of the document\nupdate products\nset attrs = jsonb_set(attrs, \'{size}\', \'"500g"\')\nwhere sku = \'tea\';\n\nselect sku, attrs ->> \'size\' as size, attrs -> \'tags\' as tags from products where sku = \'tea\';',
  },
  {
   'name': 'Replicas: read scaling and the lag you have to respect',
   'body': 'A streaming replica applies the primary\'s write-ahead log, so it is a copy that is always a little behind. That gives you read capacity, a machine to fail over to, and a place to run reports without loading production. It also creates a class of bug: read your own write from a replica and it is not there yet, so a form submits, the redirect renders from a replica, and the user sees the old value. The fixes are to read from the primary for a short window after a write, to route any request that must see its own writes to the primary, or to wait until the replica has replayed the LSN the write returned, which is exact and needs the write to return its LSN. Monitor lag in seconds, not bytes, because bytes hide how long a query will wait; a replica that is 40MB behind is healthy on a quiet primary and an hour behind on a busy one. A replica is also not a backup: a bad DELETE replicates in milliseconds, so point-in-time recovery with archived WAL is a separate thing. The mistake it prevents is the phantom read-your-writes bug that only appears under load, and the failover to a replica that was never monitored for lag. The listing has the lag query and the routing decision.',
   'code': '-- run on the primary: who is connected, and how far behind\nselect client_addr, state, sync_state,\n       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)) as behind,\n       replay_lag\nfrom pg_stat_replication;\n\n-- true on a standby, false on a primary: the same query works on both\nselect pg_is_in_recovery() as is_standby,\n       pg_current_wal_lsn() as current_lsn,\n       case when pg_is_in_recovery() then pg_last_wal_replay_lsn() end as replayed_lsn;\n\n-- lag in seconds, which is the number an alert should use\nselect client_addr,\n       extract(epoch from replay_lag)::int as replay_lag_seconds\nfrom pg_stat_replication;\n\n-- read-your-writes: a write records its LSN, and the read waits for a replica to catch up\ncreate table write_receipts (\n  id bigint generated always as identity primary key,\n  lsn pg_lsn not null,\n  written_at timestamptz not null default now()\n);\n\ninsert into write_receipts (lsn) values (pg_current_wal_lsn());\nselect id, lsn, written_at from write_receipts order by id desc limit 1;\n\n-- the routing rule, expressed as a query so it is testable\nselect case\n         when not pg_is_in_recovery() then \'primary\'\n         when pg_last_wal_replay_lsn() >= (select lsn from write_receipts order by id desc limit 1)\n           then \'replica is caught up, safe to read\'\n         else \'replica is behind: read from the primary\'\n       end as routing;',
  },
 ],
 'worked': [
  {
   'title': 'A 900ms page, diagnosed rather than guessed',
   'problem': 'The order history page takes 900ms for customers with a few hundred orders. The team has already added an index on customer_id and it did not help.',
   'steps': [
    {
     'text': 'Run the query with EXPLAIN ANALYZE, with the parameters the application actually uses.',
     'code': 'EXPLAIN (ANALYZE, BUFFERS) SELECT id, total, created_at FROM orders\nWHERE customer_id = 42 AND status = \'paid\' ORDER BY created_at DESC LIMIT 20;',
    },
    {
     'text': 'Read the plan: a sequential scan with a filter, 991,579 rows removed, estimated 1 row versus 8,421 actual.',
     'code': '-- Seq Scan  (actual time=180.2..180.2 rows=8421)\n-- Rows Removed by Filter: 991579',
    },
    {
     'text': 'Add the composite index in the order the query needs: equality columns first, then the sort column.',
     'code': 'CREATE INDEX CONCURRENTLY orders_customer_status_created_idx\n  ON orders (customer_id, status, created_at DESC);',
    },
    {
     'text': 'Re-run the same EXPLAIN: an index scan, 20 rows, no sort step.',
     'code': '-- Index Scan using orders_customer_status_created_idx (actual time=0.05..0.31 rows=20)\n-- Execution Time: 0.4 ms  (was 180 ms; page 900ms -> 40ms)',
    },
    {
     'text': 'Refresh statistics and check that the estimate matches reality, so the plan stays right as data grows.',
     'code': 'ANALYZE orders;   -- estimated rows now track actual',
    },
   ],
   'final': 'A plan read rather than an index guessed, and the difference between estimated and actual rows used as the clue.',
  },
  {
   'title': 'The double charge, fixed at the database',
   'problem': 'Two requests for the same order arrive at once, both read the balance, both write, and the customer is charged once but the ledger shows two debits. It happens once in a few thousand orders and nobody can reproduce it.',
   'steps': [
    {
     'text': 'Reproduce it deliberately: two psql sessions, both begin, both read, both write.',
     'code': '-- session 1                     -- session 2\nBEGIN;                            BEGIN;\nSELECT balance ...;  -- 1000       SELECT balance ...;  -- 1000\nUPDATE ... SET balance = 900;      UPDATE ... SET balance = 900;\nCOMMIT;                            COMMIT;   -- one update lost',
    },
    {
     'text': 'Take an explicit row lock so the second transaction waits instead of reading stale data.',
     'code': 'SELECT balance FROM accounts WHERE id = 1 FOR UPDATE;',
    },
    {
     'text': 'Where a lock is too coarse, use optimistic concurrency with a version column and retry on zero rows updated.',
     'code': 'UPDATE accounts SET balance = balance - 100, version = version + 1\nWHERE id = 1 AND version = 7;   -- 0 rows -> retry the whole operation',
    },
    {
     'text': 'Add the idempotency constraint that makes the double request impossible in the first place.',
     'code': 'CREATE UNIQUE INDEX orders_idem_key ON orders (idempotency_key);',
    },
    {
     'text': 'Prove it: run the same two-session test and show the second waiting, then a single debit.',
     'code': '-- session 2 blocks until session 1 commits, then updates the new balance',
    },
   ],
   'final': 'A race understood, two correct patterns for it, and a constraint that makes the duplicate request fail loudly instead of silently.',
  },
  {
   'title': 'A migration on a table that is being written to',
   'problem': 'Orders is the busiest table in the system. You need a courier_id column, an index on it, and it must be NOT NULL. A naive migration locks the table for four minutes during peak traffic.',
   'steps': [
    {
     'text': 'Add the column as nullable, which is a metadata change and does not rewrite the table.',
     'code': 'ALTER TABLE orders ADD COLUMN courier_id bigint;',
    },
    {
     'text': 'Create the index concurrently, outside a transaction, so writes continue.',
     'code': 'CREATE INDEX CONCURRENTLY orders_courier_idx ON orders (courier_id);',
    },
    {
     'text': 'Backfill in batches from a script, so no single statement holds locks for long.',
     'code': 'UPDATE orders SET courier_id = 7\nWHERE id BETWEEN 1 AND 5000 AND courier_id IS NULL;   -- repeat',
    },
    {
     'text': 'Add the NOT NULL constraint only after the backfill, with a validation step that does not block writes.',
     'code': 'ALTER TABLE orders ADD CONSTRAINT orders_courier_not_null CHECK (courier_id IS NOT NULL) NOT VALID;\nALTER TABLE orders VALIDATE CONSTRAINT orders_courier_not_null;',
    },
    {
     'text': 'Watch lock waits during the whole migration, and have the reverse migration written before you start.',
     'code': 'SELECT pid, wait_event_type, query FROM pg_stat_activity WHERE wait_event_type = \'Lock\';',
    },
   ],
   'final': 'A schema change with no maintenance window, a reverse path, and evidence from pg_stat_activity that nothing waited on a lock.',
  },
  {
   'title': 'Pagination that does not get slower every page',
   'problem': 'An admin list uses LIMIT 20 OFFSET n. Page 1 takes 8ms, page 500 takes 2.4 seconds, and the count query takes longer than the list.',
   'steps': [
    {
     'text': 'Confirm the cause with EXPLAIN: the offset rows are read and discarded.',
     'code': 'EXPLAIN ANALYZE SELECT * FROM orders ORDER BY created_at DESC LIMIT 20 OFFSET 10000;\n-- rows=10020 actual, 10000 discarded',
    },
    {
     'text': 'Switch to keyset pagination: remember the last row and ask for rows after it.',
     'code': 'SELECT id, created_at FROM orders\nWHERE (created_at, id) < ($1, $2)\nORDER BY created_at DESC, id DESC LIMIT 20;',
    },
    {
     'text': 'Index the sort so the database can walk the index instead of sorting.',
     'code': 'CREATE INDEX CONCURRENTLY orders_created_id_idx ON orders (created_at DESC, id DESC);',
    },
    {
     'text': 'Drop the exact count from the UI, or compute it approximately, because COUNT(*) over a large filtered set is its own full scan.',
     'code': '-- instead of count(*): "showing 20 of about 1.2M" from pg_class.reltuples',
    },
    {
     'text': 'Measure every page depth with the new query.',
     'code': '-- page 1: 3ms, page 500: 4ms, page 50000: 4ms',
    },
   ],
   'final': 'Pagination whose cost does not grow with depth, an index that supports it, and a count that no longer scans the table.',
  },
 ],
 'mistakes': [
  {
   'title': 'SELECT * in application queries',
   'wrong': 'SELECT * FROM orders WHERE customer_id = 42;',
   'right': 'SELECT id, total, created_at FROM orders WHERE customer_id = 42;',
   'why': 'SELECT * reads columns you do not use, transfers them over the wire, and breaks silently when someone adds a large column or reorders the table. It also prevents index-only scans, where the database answers from the index without touching the table. You find it as a query that got slower after an unrelated migration. Name the columns in application queries, and treat SELECT * as a tool for the psql prompt.',
  },
  {
   'title': 'OFFSET pagination on a large table',
   'wrong': 'SELECT * FROM orders ORDER BY created_at DESC LIMIT 20 OFFSET 10000;',
   'right': 'WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 20',
   'why': 'OFFSET means the database produces the skipped rows and throws them away, so cost grows with page depth and the last pages are the slowest. It is also unstable: a row inserted while a user pages shifts everything by one. You find it as a list that gets slower the deeper you scroll. Keyset pagination fixes both, at the cost of not being able to jump to an arbitrary page number.',
  },
  {
   'title': 'Leaving transactions open while the application thinks',
   'wrong': 'BEGIN;\nSELECT * FROM orders WHERE id = 42 FOR UPDATE;\n-- then a 3 second call to the payment provider, holding the row lock\nUPDATE orders SET status = \'paid\' WHERE id = 42;\nCOMMIT;',
   'right': 'UPDATE orders SET status = \'paying\'\nWHERE id = 42 AND status = \'pending\'\nRETURNING id;\nCOMMIT;                                  -- lock released before the network call\n-- call the payment provider here\nUPDATE orders SET status = \'paid\' WHERE id = 42;',
   'why': 'An open transaction holds locks and pins an old snapshot, which blocks vacuum and makes every other write to those rows wait. You find it as `idle in transaction` connections in pg_stat_activity and as lock waits that appear out of nowhere at peak. Keep the transaction to the statements that must be atomic, and never do network I/O inside one.',
  },
  {
   'title': 'Missing or misordered composite indexes',
   'wrong': 'CREATE INDEX ON orders (status, customer_id);   -- query filters customer_id first',
   'right': 'CREATE INDEX ON orders (customer_id, status, created_at DESC);',
   'why': 'A composite index can only be used from its leading column, so an index on (status, customer_id) cannot serve a query that filters by customer_id alone. You find it as an index that exists, is large, and never appears in any plan. Order the columns by how the queries filter: equality columns first, then the range or sort column, and check with EXPLAIN that the index is actually used.',
  },
  {
   'title': 'Money in floating point and timestamps without a timezone',
   'wrong': 'total double precision, created_at timestamp',
   'right': 'total numeric(12,2), created_at timestamptz',
   'why': 'A float cannot represent 0.10 exactly, so sums drift and a ledger stops reconciling after enough rows. A timestamp without a timezone silently means "whatever the server thought", so a deploy to another region shifts every stored time by hours. You find the first as a one-paisa discrepancy that grows, the second as reports that disagree between environments. Use numeric for money and timestamptz for every instant.',
  },
  {
   'title': 'NOT IN against a subquery that can return NULL',
   'wrong': 'SELECT id FROM orders\nWHERE customer_id NOT IN (SELECT customer_id FROM blocked);',
   'right': 'SELECT o.id FROM orders o\nWHERE NOT EXISTS (\n  SELECT 1 FROM blocked b WHERE b.customer_id = o.customer_id\n);',
   'why': 'If one blocked row has a NULL customer_id, then customer_id NOT IN (1, 2, NULL) evaluates to unknown for every row, not true, and WHERE returns nothing. The query looks correct and silently returns an empty set, which is how a safety filter becomes an outage. NOT EXISTS has no such hole, and a NOT NULL constraint on the column removes it as well.',
  },
  {
   'title': 'A random UUID as the primary key of a high-insert table',
   'wrong': 'CREATE TABLE events (\n  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),\n  payload jsonb NOT NULL\n);',
   'right': 'CREATE TABLE events (\n  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n  public_id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,\n  payload jsonb NOT NULL\n);',
   'why': 'Random keys insert at random positions in the primary key index, so every insert touches a cold page, splits it, and writes the WAL for it; the index also ends up larger because of the splits. A sequential key keeps inserts at the right edge, where the page is already in memory. When you need an unguessable public id, keep the sequential key for storage and put the UUID in a second indexed column.',
  },
  {
   'title': 'Reading your own write from a replica',
   'wrong': 'await db.primary.insert(order);\nconst row = await db.replica.findOne({ id: order.id });   // sometimes null',
   'right': 'await db.primary.insert(order);\nconst row = await db.primary.findOne({ id: order.id });   // read-your-writes',
   'why': 'Replication is asynchronous, so the replica may not have applied the write when the next request reads it. The user sees their order vanish, then appear on refresh, and it looks like data loss. Route reads that must see their own writes to the primary, at least for a short window after the write, and monitor replay lag in seconds.',
  },
 ],
 'interview': [
  {
   'q': 'What does an index do, and what does it cost?',
   'a': 'It is a sorted structure that lets the planner find rows without scanning the table, which turns a linear cost into a logarithmic one for equality and range filters. It costs space and makes every insert, update and delete slower, because the index must be maintained. So I index what the queries filter and sort by, and drop indexes nothing uses.',
  },
  {
   'q': 'How do you read EXPLAIN ANALYZE?',
   'a': 'Inside out: the innermost node runs first. I look for the node with the largest actual time, and for the gap between estimated and actual rows, because a big mismatch means stale statistics or a bad plan. BUFFERS tells me whether it is reading from cache or disk.',
  },
  {
   'q': 'What is a composite index and how do you order the columns?',
   'a': 'An index on several columns, usable from its leading column. Equality predicates first, then the column used for range or ordering. A query filtering on the second column alone cannot use it, which is why the order is the design decision, not an afterthought.',
  },
  {
   'q': 'What isolation level does PostgreSQL default to, and what can go wrong?',
   'a': 'READ COMMITTED, where each statement sees a snapshot as of its start. Two concurrent read-then-write transactions can lose an update. The fixes are SELECT FOR UPDATE to lock the row, optimistic concurrency with a version column, or SERIALIZABLE with retry on serialization failure.',
  },
  {
   'q': 'What is the difference between a unique constraint and a unique index?',
   'a': 'A unique constraint is the rule; the index is how it is enforced. In PostgreSQL a unique constraint creates a unique index, and a partial unique index can express rules a constraint cannot, like "unique per customer where status is active".',
  },
  {
   'q': 'How do you make a schema change on a busy table?',
   'a': 'Expand and contract: add nullable columns, create indexes CONCURRENTLY, backfill in batches, add constraints as NOT VALID then VALIDATE, and only then remove the old column. I check pg_stat_activity for lock waits during the migration and write the reverse migration first.',
  },
  {
   'q': 'What is the N+1 problem and how do you fix it?',
   'a': 'One query for a list and then one per row for a relation, so a page issues a hundred queries. The fix is a join, a prefetch or a batched IN, done in the data layer rather than in a loop. I look for it whenever a page is slow but every individual query is fast.',
  },
  {
   'q': 'Why is keyset pagination better than OFFSET?',
   'a': 'OFFSET reads and discards every skipped row, so cost grows with page depth, and it is unstable when rows are inserted mid-scroll. Keyset asks for rows after a known position, which is constant cost with the right index and stable across writes. The trade is no arbitrary page numbers.',
  },
  {
   'q': 'When would you use a window function instead of doing the work in code?',
   'a': 'Whenever I need a ranking, a running total or a previous value alongside the row: the database does it in one pass with an index, while the application fetches everything and loops. It also keeps the data where the filtering happens, so the result is consistent.',
  },
  {
   'q': 'How do you decide between PostgreSQL and a document store?',
   'a': 'By the shape of the queries and the need for consistency. If the data has relationships, needs transactions across entities, and the reports are aggregate queries, relational wins and JSONB covers the flexible parts. A document store wins when the unit of access is always one whole document and the schema genuinely varies per record.',
  },
  {
   'q': 'What is the difference between a primary key and a unique constraint?',
   'a': 'A primary key is the row\'s identity: one per table, NOT NULL, and it is the default target of foreign keys. A unique constraint is just a rule that no two rows share a value, and it allows NULLs, more than one of them, because NULLs are not equal to each other. In PostgreSQL both are implemented with a unique index, so both make writes a little slower.',
  },
  {
   'q': 'Why does WHERE email <> \'a@example.com\' not return the rows with a NULL email?',
   'a': 'Because NULL means unknown, and any comparison with it is unknown, not true. WHERE keeps only rows where the condition is true, so those rows are dropped. Use IS DISTINCT FROM when NULL should be treated as a value that differs, or make the column NOT NULL so the question does not arise.',
  },
  {
   'q': 'What is MVCC and why does VACUUM matter?',
   'a': 'PostgreSQL keeps multiple row versions so readers never block writers and writers never block readers. An UPDATE writes a new version and marks the old one dead; VACUUM reclaims the dead ones. Without it the table and its indexes grow, scans read more pages, and the planner\'s estimates drift. A long-running or idle transaction holds the cleanup back, which is why idle in transaction is a production alarm.',
  },
  {
   'q': 'How do you do an upsert?',
   'a': 'INSERT with ON CONFLICT on the unique index, DO UPDATE to merge using EXCLUDED for the rejected row, or DO NOTHING for an idempotent insert. It is one statement, so two concurrent requests cannot both insert. Under REPEATABLE READ a concurrent conflict can raise a serialization failure, so retry the transaction on 40001.',
  },
  {
   'q': 'When would you store JSONB instead of columns?',
   'a': 'For attributes that genuinely differ per row, a third-party payload you must keep verbatim, or a shape that changes often. Not for anything you filter, join or aggregate on constantly, because it has no types, no foreign keys and weaker statistics. Index a GIN on the document when you query it many ways, or a b-tree on one expression when you always filter the same key.',
  },
  {
   'q': 'How do you handle read replicas without showing users stale data?',
   'a': 'Send reads that must see their own writes to the primary, at least briefly after the write, and send analytics and list pages to replicas. If the write returns an LSN, the replica can be waited on until it has replayed it. Monitor replay lag in seconds, because a replica that is minutes behind turns a cache-like read into a correctness bug.',
  },
  {
   'q': 'What causes a deadlock, and what do you do about it?',
   'a': 'Two transactions each hold a lock the other needs, usually because they touch the same rows in opposite order. PostgreSQL detects it and aborts one with 40P01, so the application must retry. Prevent it by taking locks in a consistent order, keeping transactions short, and setting lock_timeout so a request fails fast instead of waiting.',
  },
  {
   'q': 'When would you partition a table?',
   'a': 'When it is large enough that index depth, vacuum time or retention deletes hurt, and when queries always filter on one key such as a date or a tenant. Range partitioning by month gives pruning and lets you drop old data with DDL instead of DELETE. The cost is that the partition key must be in every unique constraint, and too many partitions slow planning down.',
  },
 ],
 'practice': [
  {
   'task': 'Take a slow query, read its plan, add the index the plan asks for, and show the before and after plans.',
   'good': 'The plan quoted with actual times, the estimated versus actual row counts, the index justified by the predicate, and the new plan showing an index scan. A good answer says what it tried that did not work.',
  },
  {
   'task': 'Reproduce a lost update in two psql sessions, then fix it with a row lock and with optimistic concurrency.',
   'good': 'The two-session transcript showing the lost write, then both fixes with their trade-offs. A good answer says when it would choose each and what it does on a version mismatch.',
  },
  {
   'task': 'Convert an OFFSET-paginated list to keyset pagination and measure the first, middle and last page.',
   'good': 'Constant time across page depths, the supporting index, and a note on what the UI loses. A good answer also replaces the exact count with something that does not scan the table.',
  },
 ],
 'next': [
  ('PostgreSQL documentation, the tutorial', 'https://www.postgresql.org/docs/current/tutorial.html'),
  ('Use the Index, Luke (indexing explained)', 'https://use-the-index-luke.com/'),
  ('PostgreSQL, EXPLAIN', 'https://www.postgresql.org/docs/current/using-explain.html'),
  ('PostgreSQL, transaction isolation', 'https://www.postgresql.org/docs/current/transaction-iso.html'),
 ],
}
