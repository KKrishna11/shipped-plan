# -*- coding: utf-8 -*-
"""Deep page: Query optimization."""
from diagrams import chain, steps

PAGE = {
 'title': 'Query optimization',
 'standfirst': 'Slow queries are not a mystery: there is a plan, a number of rows, and an index that either fits the question or does not.',
 'what': {
  'plain': 'Query optimization is the work of making a database answer a question with less work: reading fewer rows, touching fewer pages, holding locks for less time. It starts with the query plan, which tells you what the database actually did, and it ends with an index, a rewrite, or a change to how the application asks. Almost every slow query is one of four things: no index for the filter, an index that does not match the sort, a row estimate that is wrong, or too many round trips.',
  'picture': 'A dashboard gets slow. Someone adds an index on the column in the WHERE clause and it gets slower, because the filter matched a third of the table and the planner was right to scan. The real problem was the sort on another column and a loop in the application that ran the query once per row. Both are visible in the plan and in the query log; neither is visible in the code.',
  'aside': 'The discipline is measurement: a plan with actual row counts, a query count per request, and a baseline you can compare against. Without those three, tuning is guessing with extra steps.',
 },
 'why': {
  'problem': 'A query that takes 20ms on a developer laptop takes four seconds in production, and nobody can say why. The data is bigger, the plan is different, the statistics are stale, or the same query runs two hundred times per request. All four are normal, and all four are invisible unless you look at the plan and count the queries.',
  'before': 'The usual first response is to add an index on whatever column appears in the WHERE clause, or to increase the instance size. Both sometimes help and neither tells you what was wrong, so the next query has the same problem and the team learns nothing that transfers.',
  'aside': 'What this costs: time spent reading plans, and the discipline to measure before and after. What it buys: queries whose cost you can predict from the shape of the question.',
 },
 'concepts': [
  {'name': 'Read the plan, not the clock',
   'body': 'EXPLAIN shows the plan the planner chose; EXPLAIN ANALYZE runs it and shows what actually happened, including the real row counts and the time per node. The most useful column is the comparison between estimated and actual rows: an estimate of 10 against an actual 400,000 means the planner made every later decision on wrong information. Read plans inside out, from the deepest node, and look for the node with the biggest gap between its cost estimate and the work it did.',
   'lang': 'sql',
   'code': """EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT o.id, o.total_cents
FROM orders o
WHERE o.customer_id = 4471 AND o.placed_at >= now() - interval '30 days'
ORDER BY o.placed_at DESC
LIMIT 20;

-- What to look for, in this order:
--   rows=10 ... actual rows=412000     -> the estimate is wrong, everything after it is wrong
--   Seq Scan on orders                  -> no index fits the filter, or the filter is not selective
--   Sort (external merge, disk)         -> the sort did not fit in memory
--   Buffers: shared hit=1200 read=98000 -> most pages came from disk"""},
  {'name': 'Indexes: what a B-tree can and cannot do',
   'body': 'A B-tree index answers equality and range predicates on a prefix of its columns, and it can return rows already sorted by them. It cannot help a function of a column unless the index is on that expression, it cannot help a leading wildcard search, and it cannot help a filter that matches most of the table, because reading the index and then the rows costs more than one sequential scan. Those three limits explain most "I added an index and nothing happened" stories.',
   'lang': 'sql',
   'code': """-- Uses the index: equality on a prefix, then a range
CREATE INDEX orders_customer_placed_idx ON orders (customer_id, placed_at DESC);
SELECT * FROM orders WHERE customer_id = 4471 AND placed_at >= now() - interval '30 days';

-- Cannot use a plain index on email for this: the function changes the value
SELECT * FROM users WHERE lower(email) = 'a@example.com';
CREATE INDEX users_lower_email_idx ON users (lower(email));   -- this one it can use

-- Cannot use a B-tree for a leading wildcard, and cannot help a filter matching 40% of rows
SELECT * FROM products WHERE name LIKE '%widget%';"""},
  {'name': 'Composite indexes: column order is the whole design',
   'body': 'In a composite index the order of the columns decides which queries it serves. Put the equality columns first, then the range or sort column, because the index can only be used for a range on the first column that needs one, after that it is a scan inside the index. A query that filters on the second column alone cannot use it. This is why an index on (status, created_at) serves "status = x ordered by created_at" and does nothing for "ordered by created_at" alone.',
   'lang': 'sql',
   'code': """-- Equality first, then the sort: this index serves the list query
CREATE INDEX orders_status_placed_idx ON orders (status, placed_at DESC);

-- Served: filter on status, order by placed_at
SELECT id FROM orders WHERE status = 'open' ORDER BY placed_at DESC LIMIT 50;

-- Not served by that index as well: filter on placed_at alone
SELECT id FROM orders WHERE placed_at >= now() - interval '1 day';

-- A covering index answers from the index alone, no table access
CREATE INDEX orders_status_placed_cover_idx ON orders (status, placed_at DESC) INCLUDE (total_cents);"""},
  {'name': 'Selectivity, statistics and the estimate that lies',
   'body': 'The planner decides between an index scan and a sequential scan by estimating how many rows a predicate matches. Those estimates come from statistics: a sample of the table, a histogram of values, and a count of distinct values per column. Stale statistics after a bulk load are the classic cause of a plan that flips overnight. A column with a skewed distribution, where one value covers half the rows, needs a larger statistics target or the estimate for that value will be wrong forever.',
   'lang': 'sql',
   'code': """-- When were the statistics last collected, and how good are they?
SELECT relname, last_analyze, last_autoanalyze, n_live_tup FROM pg_stat_user_tables
WHERE relname = 'orders';

-- Look at the distribution: one value dominating is what breaks estimates
SELECT status, count(*) FROM orders GROUP BY status ORDER BY 2 DESC LIMIT 5;

-- Raise the target for a skewed column, then re-analyze
ALTER TABLE orders ALTER COLUMN status SET STATISTICS 1000;
ANALYZE orders;"""},
  {'name': 'N+1: the round-trip budget',
   'body': 'A query that takes 2ms is slow if it runs two hundred times per request, and the shape that does that is a loop: fetch a list, then for each row fetch its children. The database is not the problem; the number of round trips is. The fix is a single query with a join or an aggregate, or a second query that fetches all the children at once with an IN list. Whatever the fix, the metric that proves it is queries per request, which you have to instrument, because no individual query looks slow.',
   'lang': 'python',
   'code': """# 201 round trips, each fast, the request slow
orders = cur.execute("select id from orders where customer_id = %s limit 200", (cid,)).fetchall()
for o in orders:
    cur.execute("select sum(amount) from items where order_id = %s", (o["id"],))  # N+1

# One round trip that answers the same question
cur.execute(
    "select o.id, coalesce(sum(i.amount), 0) as total "
    "from orders o left join items i on i.order_id = o.id "
    "where o.customer_id = %s group by o.id "
    "order by o.placed_at desc limit 200",
    (cid,))"""},
  {'name': 'Pagination: offset, keyset and the deep page',
   'body': 'OFFSET makes the database produce and discard every row before the page, so page 5,000 costs as much as reading 250,000 rows. Keyset pagination asks for rows after a known position instead, which turns the query into a range on the index and makes depth cost the same as page one. It needs a stable total order, so a unique tiebreaker goes in the sort. Offset is fine for small bounded sets and for admin screens where someone occasionally jumps to the end; it is not fine for a public feed.',
   'lang': 'sql',
   'code': """-- Page 5000: the database reads 250,000 rows and throws them away
SELECT id, placed_at FROM orders ORDER BY placed_at DESC, id DESC LIMIT 50 OFFSET 249950;

-- Keyset: the same page from a cursor, a range read on the index
SELECT id, placed_at FROM orders
WHERE (placed_at, id) < ('2026-11-02 09:14:00+00', 'a3f1c2')
ORDER BY placed_at DESC, id DESC LIMIT 50;

-- The index the keyset query needs, in exactly that order
CREATE INDEX orders_placed_id_idx ON orders (placed_at DESC, id DESC);"""},
  {'name': 'Joins: nested loop, hash, merge, and when the plan flips',
   'body': 'A nested loop reads the outer rows and looks up matching rows in the inner table, which is fast when the outer side is small and the inner side is indexed. A hash join builds a table from one side and probes it with the other, which wins when both sides are large and there is no useful index. A merge join reads both sides in order. The planner picks one from its estimates, so a bad estimate flips a fast nested loop into a slow hash join, or the reverse. When a join is slow, look at which side the planner thought was small.',
   'lang': 'sql',
   'code': """EXPLAIN (ANALYZE, BUFFERS)
SELECT c.email, count(o.id)
FROM customers c JOIN orders o ON o.customer_id = c.id
WHERE c.region = 'EU'
GROUP BY c.email;

-- Nested Loop (rows=20) -> 20 index lookups on orders: fast, and correct
-- Hash Join (rows=200000) -> builds a hash of every order: the estimate was wrong
-- The fix is usually the estimate (statistics) or an index on orders(customer_id)"""},
  {'name': 'Locks, bloat and the cost of a long transaction',
   'body': 'A query holds locks for as long as it runs, and a transaction holds them until it commits, so a long transaction is a queue for everyone else. An idle transaction in a connection pool holds locks and blocks vacuum, which lets dead rows accumulate as bloat; the same bloat makes every scan read pages of dead tuples. The symptoms look like a slow query but the cause is a session that opened a transaction and went to lunch. Look for the oldest transaction, not the slowest query.',
   'lang': 'sql',
   'code': """-- The oldest transactions: an idle one in a transaction is the usual culprit
SELECT pid, state, now() - xact_start AS age, left(query, 60)
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY age DESC LIMIT 10;

-- Locks waiting, and what they are waiting on
SELECT blocked.pid AS blocked, blocking.pid AS blocking, left(blocked.query, 50)
FROM pg_stat_activity blocked
JOIN pg_stat_activity blocking ON blocking.pid = ANY(pg_blocking_pids(blocked.pid));

-- Dead rows waiting for vacuum: bloat that every scan pays for
SELECT relname, n_dead_tup, last_autovacuum FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;"""},
 ],
 'worked': [
  {'title': 'The query that got slower when the index was added',
   'problem': 'A list of open orders for a customer took 300ms. An index was added on status, and it took 900ms. Everyone agreed the database was broken.',
   'steps': [
    {'text': 'Read the plan before and after, with real row counts.',
     'code': """EXPLAIN (ANALYZE, BUFFERS) SELECT ... WHERE status = 'open' AND customer_id = 4471;"""},
    {'text': 'See what the new index did: it matched a third of the table, so the planner chose it and then read the rows anyway.',
     'code': """-- Index Scan using orders_status_idx (actual rows=412000)
-- Buffers: shared hit=1200 read=98000"""},
    {'text': 'Replace it with a composite index in the order the query needs.',
     'code': """CREATE INDEX CONCURRENTLY orders_customer_status_placed_idx
  ON orders (customer_id, status, placed_at DESC);"""},
    {'text': 'Confirm the plan changed and the buffers dropped.',
     'code': """-- Index Scan (actual rows=18), Buffers: hit=24"""}],
   'final': 'The index was not wrong, it was in the wrong place: an index on a low-selectivity column is a longer way to do a sequential scan. The composite index on the equality columns first cut the page from 900ms to 4ms.'},
  {'title': 'The plan that flipped after a bulk load',
   'problem': 'A nightly import loads two million rows. Every morning the reporting query is slow for an hour, then fine. No code changed and no index changed.',
   'steps': [
    {'text': 'Capture the plan during the slow hour and compare the estimates with the actual rows.',
     'code': """-- Hash Join (cost=... rows=1200) (actual rows=1800000)"""},
    {'text': 'Check when statistics were last collected on the table that was loaded.',
     'code': """SELECT relname, last_analyze, last_autoanalyze FROM pg_stat_user_tables WHERE relname = 'events';"""},
    {'text': 'Analyze after the load, and raise the statistics target on the skewed column.',
     'code': """ALTER TABLE events ALTER COLUMN source SET STATISTICS 1000; ANALYZE events;"""},
    {'text': 'Make it part of the load, not a thing someone remembers.',
     'code': """-- end of the import job: ANALYZE events;"""}],
   'final': 'The estimate was the bug: an autoanalyze that had not run yet made a hash join look cheap. Running analyze at the end of the load, and a higher statistics target on the skewed column, keeps the plan stable.'},
  {'title': 'The endpoint that ran two hundred queries',
   'problem': 'A customer detail endpoint took 2.5 seconds. Every query in the log was under 5ms, so the database looked healthy and the team looked at the network.',
   'steps': [
    {'text': 'Count the queries per request instead of timing them.',
     'code': """// request log: queries=201, total_db_ms=310"""},
    {'text': 'Find the loop and replace it with one join or one IN query.',
     'code': """select o.id, coalesce(sum(i.amount), 0) from orders o
left join items i on i.order_id = o.id where o.customer_id = %s group by o.id"""},
    {'text': 'Add the index the join needs on the child side.',
     'code': """CREATE INDEX CONCURRENTLY items_order_idx ON items (order_id);"""},
    {'text': 'Assert the query count in a test, so it cannot creep back.',
     'code': """expect(requestQueryCount()).toBeLessThan(5);"""}],
   'final': 'One query and one index took the endpoint to 40ms. The lesson that transferred: queries per request is a first-class metric, and no individual slow query will show you an N+1.'},
  {'title': 'The page that took forty seconds at depth',
   'problem': 'An activity feed was fast on page one and unusable past page 500. The database was reading hundreds of thousands of rows to return fifty.',
   'steps': [
    {'text': 'Confirm the shape: an OFFSET that grows with the page number.',
     'code': """SELECT ... ORDER BY created_at DESC LIMIT 50 OFFSET 24950;"""},
    {'text': 'Switch to a keyset cursor with a stable tiebreaker.',
     'code': """WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 50"""},
    {'text': 'Add the index that matches the sort exactly.',
     'code': """CREATE INDEX CONCURRENTLY feed_created_id_idx ON feed (created_at DESC, id DESC);"""},
    {'text': 'Measure page 1 and page 5,000 after the change.',
     'code': """-- offset: 1.2ms / 40s   keyset: 1.1ms / 1.3ms"""}],
   'final': 'Keyset pagination made depth cost the same as page one, because the query became a range read on an index instead of a scan with a discard. The cursor has to be opaque and total, which is why the id is in it.'},
 ],
 'mistakes': [
  {'title': 'Indexing a low-selectivity column',
   'wrong': """CREATE INDEX orders_status_idx ON orders (status);   -- 3 distinct values""",
   'right': """CREATE INDEX orders_customer_status_idx ON orders (customer_id, status);""",
   'why': 'When a value matches a large fraction of the table, reading the index and then the rows costs more than one sequential scan, so the planner either ignores the index or uses it badly. You catch it in the plan: a large actual row count on an Index Scan, and buffers far above what the page needs.'},
  {'title': 'Blaming the database for an N+1',
   'wrong': """for (const o of orders) { items.push(await db.query(itemsSql, [o.id])); }""",
   'right': """one query with a join, or one IN query for all the children""",
   'why': 'Two hundred fast queries are slow in aggregate and invisible in a slow query log, so the database looks fine while the endpoint takes seconds. You catch it by logging queries per request, which is the only metric that shows the shape.'},
  {'title': 'Paging with OFFSET at depth',
   'wrong': """... LIMIT 50 OFFSET 250000""",
   'right': """WHERE (created_at, id) < ($1, $2) LIMIT 50""",
   'why': 'The database produces every skipped row before it can return the page, so cost grows with depth and no index fixes it. You catch it by timing the same query at page 1 and page 5,000: a ratio that grows with the page number is the signature.'},
  {'title': 'Selecting columns nobody reads',
   'wrong': """SELECT * FROM orders JOIN customers ...   -- including the JSON payload""",
   'right': """SELECT o.id, o.total_cents, c.email ...""",
   'why': 'Wide rows move more bytes, defeat covering indexes, and can push a sort into a disk spill. You catch it in buffers and in payload size, and often in a sort that says external merge on a result set that looks small.'},
  {'title': 'Leaving a transaction open',
   'wrong': """BEGIN; ... then wait for a user, or a network call, before COMMIT""",
   'right': """commit before the slow work, or hold the transaction for database work only""",
   'why': 'An open transaction holds locks and blocks vacuum, so other sessions queue and dead rows accumulate into bloat that makes every scan slower. You catch it by looking at the oldest transaction in pg_stat_activity rather than the slowest query.'},
 ],
 'interview': [
  {'q': 'How do you start on a slow query?',
   'a': 'With EXPLAIN ANALYZE and BUFFERS, not with the code. The plan tells me which node did the work, whether the estimates were right, and whether the pages came from cache or disk. Then I compare estimated and actual rows: if those disagree, the planner made every later decision on wrong information, and the fix is statistics rather than an index.'},
  {'q': 'When does an index not help?',
   'a': 'When the filter matches a large fraction of the table, when the predicate is on a function or a leading wildcard that the index does not cover, when the query sorts by something other than the index order, and when the index is on the second column of a composite key without the first. In each case the database is making a reasonable choice, and the fix is a different index or a different query.'},
  {'q': 'Explain composite index column order.',
   'a': 'The index is sorted by the first column, then the second inside equal values of the first, and so on. So equality predicates go first, and the column you range or sort on comes after them, because the index can only scan a range on the last used column. A query that filters on the second column alone cannot use it, which is why the order is a design decision, not a detail.'},
  {'q': 'What makes a query plan change overnight with no code change?',
   'a': 'Statistics. A bulk load, a big delete or a skewed value that crosses a threshold changes the row estimates, and the planner picks a different join or scan. That is why the plan for a query can differ between environments and between hours of the day. The fix is to analyze after bulk changes, raise the statistics target on skewed columns, and keep a baseline plan to compare against.'},
  {'q': 'How would you find an N+1 problem?',
   'a': 'By counting queries per request in the application, not by looking at the database. A slow query log shows nothing because each query is fast. Once you know the count, the shape is almost always a loop over a list with a query inside, and the fix is a join, an aggregate or one IN query for the children.'},
  {'q': 'Why is keyset pagination faster than offset?',
   'a': 'Offset makes the database produce and discard every row before the page, so the cost is proportional to the offset. Keyset asks for rows after a known position, which the index can find directly, so the cost is the same at any depth. The price is that you cannot jump to an arbitrary page, which is fine for a feed and awkward for a numbered table.'},
  {'q': 'A join is slow. What do you look at first?',
   'a': 'Which join method the planner chose and which side it thought was small. A nested loop is right when the outer side is small and the inner side is indexed; a hash join is right when both sides are large. A slow join is usually a wrong estimate making the planner pick the wrong method, or a missing index on the inner side of a nested loop.'},
  {'q': 'What is the cost of a long transaction?',
   'a': 'Locks held for the whole duration, other sessions queueing behind them, and vacuum unable to clean up dead rows, which turns into bloat that every later scan reads. It also holds a connection, so a small pool is exhausted. The symptom looks like a slow query, and the diagnosis is to look at the oldest transaction rather than the slowest statement.'},
  {'q': 'How do you know a change actually helped?',
   'a': 'A baseline measured the same way before and after: the plan, the buffers, the rows, and the p95 at the API level under realistic data. The plan proves the mechanism and the percentile proves the effect. Without both, an improvement can be a different plan on a smaller dataset, which is how a fix that works in staging fails in production.'},
  {'q': 'When would you denormalise to make a query fast?',
   'a': 'When the join or aggregate is on the hot path and the data is read far more than written, and when the derived value can be maintained reliably: a counter with an atomic increment, a rollup table rebuilt on a schedule, or a materialised view refreshed on a trigger. The cost is a second source of truth, so it needs a reconciliation query and an owner.'},
 ],
 'practice': [
  {'task': 'A list endpoint takes 800ms at 2 million rows. Walk through what you measure and in what order.',
   'good': 'First the plan with actual rows and buffers, then the row counts the filter matches versus what the page returns, then the sort: if it says external merge, the row width or the limit is the problem. Then the index: does one match the filter and the sort in that order? Then the query count per request, in case it is an N+1 wearing a slow query costume. Each step rules something out, so the order matters more than the tools.'},
  {'task': 'Design the indexes for a table read by four different queries.',
   'good': 'Write the four queries, list the equality columns, the range columns and the sort for each, then look for the indexes that serve more than one: often one composite serves two queries when the leading columns agree. Accept that the fourth gets its own index or an accepted scan, and write down which. Then check the write cost, because every index is a write on insert.'},
  {'task': 'A nightly job makes the morning slow for an hour. Diagnose and fix it.',
   'good': 'Compare the plan in the slow hour with the plan later in the day, and check when analyze last ran on the loaded table. The fix is analyze at the end of the load, a higher statistics target on skewed columns, and a baseline plan captured in CI so a future flip is visible before users see it.'},
 ],
 'next': [
  ['PostgreSQL', '/#/skill/postgresql'],
  ['MySQL', '/#/skill/mysql'],
  ['Prisma', '/#/skill/prisma'],
  ['Drizzle ORM', '/#/skill/drizzle-orm'],
 ],
}

COMPANY = [
 {'title': 'The index that made the dashboard slower',
  'context': 'A support dashboard listed open tickets for a customer and took 300ms, which was acceptable. Someone read that the status column was filtered and added an index on it. The next morning the page took 900ms and the team opened an incident against the database provider.',
  'flow': [
   {'step': 'The new index was on a column with four distinct values.',
    'code': """CREATE INDEX tickets_status_idx ON tickets (status);   -- 40 percent of rows are 'open'"""},
   {'step': 'The planner used it, then read the rows anyway, which is a longer path than a scan.',
    'code': """-- Index Scan using tickets_status_idx (actual rows=412000)
-- Buffers: shared read=98000"""},
   {'step': 'The query needed a composite index with the equality columns first.',
    'code': """CREATE INDEX CONCURRENTLY tickets_customer_status_created_idx
  ON tickets (customer_id, status, created_at DESC);"""},
   {'step': 'The plan and the buffers were compared before and after, and both recorded.',
    'code': """-- after: Index Scan (rows=18), Buffers: hit=24, 900ms -> 4ms"""}],
  'failures': [
   {'what': 'An index was added because a column appeared in a WHERE clause.',
    'why': 'Whether an index helps depends on how many rows it selects, not whether the column is filtered, and a low-selectivity index makes the database read the index and then most of the table.',
    'fix': 'Look at the plan and the row counts before adding an index, and put the selective equality column first in a composite.'},
   {'what': 'The incident was opened against the provider.',
    'why': 'The plan changed because of a change the team made, and without the before plan there was no way to see that, so the search went outward instead of inward.',
    'fix': 'Capture the plan before a change and after, in the same ticket, so a regression has a cause rather than a suspect.'},
   {'what': 'The old index was never dropped.',
    'why': 'An unused index still costs a write on every insert and update, so leaving it doubles the write cost for no read benefit.',
    'fix': 'Check index usage over a full week and drop the ones with no scans, in a migration, with the plan evidence attached.'}],
  'question': 'Which indexes in your database have never been used, and what do they cost you on every insert?'},
 {'title': 'The report that held a transaction for forty minutes',
  'context': 'A monthly finance report ran as one long transaction with a repeatable read isolation level. It took forty minutes, and during that window the orders table could not be vacuumed, checkout latency doubled, and the table grew by two gigabytes of dead rows that every later scan had to read.',
  'flow': [
   {'step': 'One transaction read the whole month, so vacuum could not clean up behind it.',
    'code': """BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT ... FROM orders WHERE placed_at >= date_trunc('month', now());"""},
   {'step': 'Checkout writes kept arriving, and dead tuples accumulated for the duration.',
    'code': """SELECT n_dead_tup, last_autovacuum FROM pg_stat_user_tables WHERE relname = 'orders';"""},
   {'step': 'The fix split the report into bounded chunks, each its own short transaction.',
    'code': """-- per day, committed: the snapshot is released every few seconds"""},
   {'step': 'The report was moved to a read replica, so the primary only served the writes.',
    'code': """-- reporting connection: read replica, no writes, no vacuum pressure"""}],
  'failures': [
   {'what': 'A long analytical read ran on the primary in one transaction.',
    'why': 'A transaction holds a snapshot that blocks vacuum, so the longer it runs the more dead rows pile up, and every other query pays for them.',
    'fix': 'Chunk the read into short transactions, or run it on a replica, so the primary can clean up.'},
   {'what': 'Nobody looked at the oldest transaction.',
    'why': 'The symptom was checkout latency, so the search started at checkout, and the cause was a session that had been open for forty minutes in a different workload.',
    'fix': 'Alert on transaction age, not only on query latency, because an old transaction is invisible in a slow query log.'},
   {'what': 'The report was scheduled at peak.',
    'why': 'A heavy read competes with the workload that makes money, and its cost is multiplied by contention rather than added.',
    'fix': 'Schedule heavy reads off peak, and cap their resources so a mistake degrades the report rather than the checkout.'}],
  'question': 'What is the age of the oldest transaction on your primary right now, and what is it holding?'},
]

PROJECTS = [
 {'title': 'Take one slow query to a plan you can defend',
  'brief': 'Find a slow query in a real or seeded database, capture the plan with actual rows and buffers, change one thing, and prove the change with the same measurements plus p95 at the endpoint.',
  'time': 'An evening',
  'stack': 'Postgres, EXPLAIN ANALYZE, a seeded dataset of a few million rows',
  'steps': [
   {'text': 'Capture the baseline: plan, buffers, rows, and the endpoint p95.',
    'code': """EXPLAIN (ANALYZE, BUFFERS) SELECT ...;"""},
   {'text': 'Identify the one node doing the work, and whether its estimate was right.',
    'code': """-- Seq Scan (actual rows=1800000) with a filter that keeps 12"""},
   {'text': 'Change one thing: an index, a rewrite, or statistics.',
    'code': """CREATE INDEX CONCURRENTLY ...;   -- one change, so the result is attributable"""},
   {'text': 'Re-measure the same way and record both.',
    'code': """-- before: Seq Scan, 1,900ms, buffers read=98000
-- after:  Index Scan, 9ms, buffers hit=24"""}],
  'done': ['A baseline and an after, measured identically.', 'One change, so the cause is not ambiguous.', 'The estimate gap explained, not just the timing.', 'An endpoint p95 to show the user-visible effect.'],
  'learn': 'Optimization is an experiment with one variable, and the plan is the evidence that the mechanism is what you think.'},
 {'title': 'Kill an N+1 with a query counter',
  'brief': 'Instrument queries per request, find an endpoint with a loop, replace it with one query, and add a test that fails if the count creeps back.',
  'time': 'An evening',
  'stack': 'Any ORM or driver, a test runner, a seeded database',
  'steps': [
   {'text': 'Log queries per request and the total database time.',
    'code': """{ path: "/customers/4471", queries: 201, db_ms: 310 }"""},
   {'text': 'Find the loop and write the single query that replaces it.',
    'code': """select o.id, coalesce(sum(i.amount), 0) from orders o
left join items i on i.order_id = o.id where o.customer_id = %s group by o.id"""},
   {'text': 'Add the index the new join needs.',
    'code': """CREATE INDEX CONCURRENTLY items_order_idx ON items (order_id);"""},
   {'text': 'Assert the count in a test.',
    'code': """expect(queries).toBeLessThan(5);"""}],
  'done': ['A query count before and after.', 'One query instead of a loop, with the index it needs.', 'A test that fails if the count grows.', 'A note on which other endpoints have the same shape.'],
  'learn': 'The N+1 is invisible in a slow query log, so the counter is the instrument that finds it.'},
 {'title': 'Rewrite pagination and measure the depth',
  'brief': 'Build a feed with offset pagination, measure page 1 and page 5,000, switch to a keyset cursor, and measure again. Keep the numbers.',
  'time': 'A weekend',
  'stack': 'Postgres, a seeded table of a few million rows, any HTTP client',
  'steps': [
   {'text': 'Seed the data and time offset pagination at both depths.',
    'code': """LIMIT 50 OFFSET 0;   LIMIT 50 OFFSET 249950;"""},
   {'text': 'Add the index the keyset query needs, in the sort order.',
    'code': """CREATE INDEX CONCURRENTLY feed_created_id_idx ON feed (created_at DESC, id DESC);"""},
   {'text': 'Implement the cursor with an opaque encoded position.',
    'code': """WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 50"""},
   {'text': 'Measure both depths again and keep the comparison.',
    'code': """-- offset: 1.2ms / 40s    keyset: 1.1ms / 1.3ms"""}],
  'done': ['Four timings: two depths, two approaches.', 'A cursor that cannot be forged into an arbitrary offset.', 'An index that the plan shows is used.', 'A note on what the UI loses when numbered pages go away.'],
  'learn': 'Keyset pagination turns depth into a range read, and the four numbers are the argument for changing the API.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "practical",
                   "system design", "system design", "practical", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Read the plan, not the clock': {
   'svg': chain([
    {'t': 'A query is slow', 's': 'in production, not locally', 'f': 'fails here: tuning starts from the code instead of from the plan'},
    {'t': 'EXPLAIN ANALYZE', 's': 'real rows, real time, buffers', 'f': 'fails here: reading costs instead of actuals, so nothing is proven'},
    {'t': 'Compare estimates', 's': 'planned rows against actual', 'f': 'fails here: a wrong estimate makes every later decision wrong'},
    {'t': 'Find the heavy node', 's': 'the scan, the sort, the join', 'f': 'fails here: optimising a node that takes 2 percent of the time'},
    {'t': 'Change one thing', 's': 'then measure the same way', 'f': 'fails here: three changes at once, so nobody learns which worked'},
   ]),
   'caption': 'How a slow query becomes a fix, and the five places the investigation goes wrong.',
   'steps': steps(
    ('A query is slow', 'shows up as a p95 problem, not as an error', 'a query to investigate', 'tuning from the code without a plan means guessing: the plan is the only record of what the database did'),
    ('EXPLAIN ANALYZE', 'runs the query and reports real rows and buffers', 'a plan with actuals', 'reading only the cost estimate proves nothing: ANALYZE is what turns the plan into evidence'),
    ('Compare estimates', 'shows whether the planner had good information', 'a gap, or agreement', 'a wrong estimate makes every later choice wrong: fix statistics before adding indexes'),
    ('Find the heavy node', 'locates where the time and the buffers went', 'one node to change', 'optimising a cheap node feels productive and changes nothing: the percentages tell you which one matters'),
    ('Change one thing', 'makes the result attributable', 'a before and an after', 'three changes at once leave you unable to say which helped: one variable per experiment')),
  },
  'Pagination: offset, keyset and the deep page': {
   'svg': chain([
    {'t': 'A feed is requested', 's': 'page one, then page five hundred', 'f': 'fails here: the same query serves both, so depth is invisible'},
    {'t': 'OFFSET is applied', 's': 'the database skips N rows', 'f': 'fails here: it produces and discards every skipped row'},
    {'t': 'Cost grows with depth', 's': 'page 5,000 reads 250,000 rows', 'f': 'fails here: an index cannot fix a scan-and-discard'},
    {'t': 'A cursor replaces it', 's': 'rows after a known position', 'f': 'fails here: the sort has no unique tiebreaker, so rows repeat'},
    {'t': 'Depth costs the same', 's': 'a range read on the index', 'f': 'fails here: numbered pages in the UI no longer work'},
   ]),
   'caption': 'Why the deep page is slow, and what changes when you switch to a cursor.',
   'steps': steps(
    ('A feed is requested', 'asks for page one today and page five hundred later', 'a query that must serve both', 'one query serving both hides the depth cost: measure the deep page before you ship the feed'),
    ('OFFSET is applied', 'skips rows by producing them first', 'N discarded rows', 'the discard is the cost, not the return: the plan shows the rows produced before the limit applies'),
    ('Cost grows with depth', 'makes page 5,000 read a quarter of a million rows', 'a slower response per page', 'an index cannot fix a scan-and-discard: the fix is a different query, not a bigger machine'),
    ('A cursor replaces it', 'asks for rows after a known position', 'a range read on the index', 'without a unique tiebreaker, rows repeat or vanish between pages: the cursor needs a total order'),
    ('Depth costs the same', 'makes any page a bounded read', 'a stable latency at any depth', 'the UI loses numbered pages, and the API needs an opaque cursor: decide that before the front end is built')),
  },
}}

VIDEOS = {
 'Read the plan, not the clock': {
  'id': 'P7EUFtjeAmI',
  'title': 'Postgres Explain Explained - How Databases Prepare Optimal Query Plans', 'channel': 'Hussein Nasser', 'length': '10:17', 'views': '35K',
  'why': 'Explains what the planner does and how to read the output, which is the skill this whole page depends on. Ten minutes, and it makes the rest of the plans readable.'},
 'Indexes: what a B-tree can and cannot do': {
  'id': 'BIlFTFrEFOI',
  'title': 'SQL indexing best practices | How to make your database FASTER!', 'channel': 'CockroachDB', 'length': '4:08', 'views': '344K',
  'why': 'Four minutes on what an index can and cannot answer, including the low-selectivity case that makes an index slower than a scan. Short enough to watch twice.'},
 'Composite indexes: column order is the whole design': {
  'id': 'OiDL_Fvi5Nc',
  'title': 'Understanding Composite Index in MySQL - Optimizing Multi-Column Queries', 'channel': 'Distributed Systems', 'length': '1:29', 'views': '1.8K',
  'why': 'A minute and a half that shows the leftmost-prefix rule with an example, which is the part people get wrong when they add a composite index. Small channel.'},
 'Selectivity, statistics and the estimate that lies': {
  'id': 'sJN5UwC60bM',
  'title': 'Optimize Your SQL Queries | Postgres Edition', 'channel': 'Irtiza Hafiz', 'length': '22:52', 'views': '27K',
  'why': 'Works through slow queries and the statistics behind the estimates, which is the connection most tutorials skip between a plan and the fix.'},
 'N+1: the round-trip budget': {
  'id': 'a3dTy8RO5Ho',
  'title': 'Django Query Optimization / select_related & prefetch_related', 'channel': 'BugBytes', 'length': '30:32', 'views': '34K',
  'why': 'A framework-specific treatment of a general problem, and it is the clearest demonstration found of how an N+1 appears and how a query count exposes it. The pattern transfers to any ORM.'},
 'Pagination: offset, keyset and the deep page': {
  'id': 'zwDIN04lIpc',
  'title': 'Pagination in MySQL - offset vs. cursor', 'channel': 'PlanetScale', 'length': '13:20', 'views': '85K',
  'why': 'Compares the two approaches with real timings at depth, which is the argument you need when someone asks why numbered pages have to go.'},
 'Joins: nested loop, hash, merge, and when the plan flips': {
  'id': 'pFSmxnh-K0Y',
  'title': 'Postgres Pulse: Using EXPLAIN ANALYZE for Planning and Optimizing Queries', 'channel': 'EDB', 'length': '31:45', 'views': '2.8K',
  'why': 'A session on reading plans for joins and sorts, from the company behind Postgres, with the join methods covered in context rather than in isolation.'},
 'Locks, bloat and the cost of a long transaction': {
  'id': 'uu0lSHxvlLo',
  'title': 'Laurenz Albe: The anatomy of PostgreSQL row locks', 'channel': 'PostgreSQL Europe', 'length': '44:04', 'views': '42',
  'why': 'A conference talk, 42 views and two weeks old, and it is the most precise explanation of what a lock actually blocks. Long and specialised, which is what this topic needs.'},
}
