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
 'concepts': [],
 'worked': [
  {'title': 'The query that got slower when the index was added',
   'problem': 'A list of open orders for a customer took 300ms. An index was added on status, and it took 900ms. Everyone agreed the database was broken.',
   'steps': [
    {'text': 'Read the plan before and after, with real row counts.',
     'code': """EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total_cents, placed_at FROM orders
WHERE status = 'open' AND customer_id = 4471
ORDER BY placed_at DESC;"""},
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
     'code': """-- Hash Join  (cost=142000.00..318000.00 rows=1200 width=64)
--            (actual time=812.441..1904.226 rows=1800000 loops=1)"""},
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
     'code': """// request log: queries=201, total_db_ms=310, response_ms=2500"""},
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
     'code': """SELECT id, created_at, body FROM feed
ORDER BY created_at DESC, id DESC LIMIT 50 OFFSET 24950;"""},
    {'text': 'Switch to a keyset cursor with a stable tiebreaker.',
     'code': """WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 50"""},
    {'text': 'Add the index that matches the sort exactly.',
     'code': """CREATE INDEX CONCURRENTLY feed_created_id_idx ON feed (created_at DESC, id DESC);"""},
    {'text': 'Measure page 1 and page 5,000 after the change.',
     'code': """-- offset: 1.2ms on page 1, 40s on page 5000; keyset: 1.1ms and 1.3ms"""}],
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
   'wrong': """SELECT id FROM feed ORDER BY created_at DESC LIMIT 50 OFFSET 250000;""",
   'right': """WHERE (created_at, id) < ($1, $2) LIMIT 50""",
   'why': 'The database produces every skipped row before it can return the page, so cost grows with depth and no index fixes it. You catch it by timing the same query at page 1 and page 5,000: a ratio that grows with the page number is the signature.'},
  {'title': 'Selecting columns nobody reads',
   'wrong': """SELECT * FROM orders JOIN customers ON customers.id = orders.customer_id;   -- including the JSON payload""",
   'right': """SELECT o.id, o.total_cents, c.email
FROM orders o JOIN customers c ON c.id = o.customer_id;""",
   'why': 'Wide rows move more bytes, defeat covering indexes, and can push a sort into a disk spill. You catch it in buffers and in payload size, and often in a sort that says external merge on a result set that looks small.'},
  {'title': 'Leaving a transaction open',
   'wrong': """BEGIN;
SELECT balance_cents FROM wallets WHERE id = 7 FOR UPDATE;
-- then a call to the payment provider, which takes two seconds
COMMIT;""",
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
SELECT id, total_cents FROM orders WHERE placed_at >= date_trunc('month', now());"""},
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
    'code': """EXPLAIN (ANALYZE, BUFFERS)
SELECT id, total_cents FROM orders WHERE customer_id = 4471;"""},
   {'text': 'Identify the one node doing the work, and whether its estimate was right.',
    'code': """-- Seq Scan (actual rows=1800000) with a filter that keeps 12"""},
   {'text': 'Change one thing: an index, a rewrite, or statistics.',
    'code': """CREATE INDEX CONCURRENTLY orders_customer_placed_idx
  ON orders (customer_id, placed_at DESC);   -- one change, so the result is attributable"""},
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
C = []

C.append({
 "name": "Read the plan, not the clock",
 "lang": "sql",
 "body": "Timing a query tells you it is slow. The plan tells you why, and it is the only thing you can act on. EXPLAIN shows the chosen plan with cost estimates; EXPLAIN ANALYZE actually runs the statement and adds real times and row counts per node; BUFFERS adds how many pages came from the shared cache and how many from disk, which is the difference between a CPU problem and an IO problem. Read the plan inside out: the deepest node runs first, so start there and ask whether the estimated rows match the actual rows. A node whose estimate is off by a hundred times is why the planner chose the wrong join method, and the fix is statistics, not a rewrite. Look for the node that holds the most actual time, not the node that looks most expensive by cost. Seq Scan on a large table with a selective filter means a missing index. A Nested Loop with a huge actual row count means the planner expected few rows and got many. The mistake people make is adding an index to the query that takes longest on average instead of reading the plan for the query that reads the most pages.",
 "code": """-- the full picture: estimates, actuals, and where the pages came from
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT o.id, o.total, c.email
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.created_at >= now() - interval '7 days'
  AND o.status = 'paid'
ORDER BY o.created_at DESC
LIMIT 50;

-- how far off are the estimates? rows= is the estimate, actual rows= the truth
-- a factor above ten on a big node is the bug, and ANALYZE is often the fix
SELECT relname, n_live_tup, last_analyze, last_autoanalyze
FROM pg_stat_user_tables
WHERE relname IN ('orders', 'customers');""",
})

C.append({
 "name": "Indexes: what a B-tree can and cannot do",
 "lang": "sql",
 "body": "A B-tree answers equality, ranges and ordered reads on the leading column of the index. It answers equality on a prefix of a composite index, then a range on the next column, and it can return rows already sorted if the index order matches the ORDER BY, which removes a sort from the plan. It cannot help when the predicate hides the column inside a function, when the pattern starts with a wildcard, or when the comparison is on an expression you did not index. An index-only scan reads the index and skips the table, but only for pages marked all-visible in the visibility map, so a table that is rarely vacuumed never gets the full benefit. A partial index is smaller and faster when your query always filters on the same condition, and an expression index is the answer when the predicate is a function call you cannot change. Every index is also a cost on writes and on the planner's search space, so the goal is the smallest set of indexes that serves the queries you actually run. The mistake people make is adding an index for every slow query without checking whether an existing index would serve it if the predicate were written differently.",
 "code": """-- the shapes a B-tree serves, and the ones it does not
CREATE INDEX orders_customer_created_idx ON orders (customer_id, created_at DESC);

-- uses the index: equality on the leading column, then an ordered read
EXPLAIN SELECT id, total FROM orders
WHERE customer_id = 42 ORDER BY created_at DESC LIMIT 20;

-- cannot use it for the sort: the leading column is not constrained
EXPLAIN SELECT id, total FROM orders ORDER BY created_at DESC LIMIT 20;

-- cannot use it at all: the column is wrapped in a function
EXPLAIN SELECT id FROM orders WHERE date_trunc('day', created_at) = DATE '2026-03-01';

-- the fix for the function, an expression index on the exact expression
CREATE INDEX orders_created_day_idx ON orders (date_trunc('day', created_at));

-- a partial index, smaller and only for the rows the query wants
CREATE INDEX orders_unpaid_idx ON orders (created_at DESC) WHERE status = 'unpaid';

-- an index-only scan needs the visibility map, so VACUUM is part of the story
VACUUM (ANALYZE) orders;""",
})

C.append({
 "name": "Composite indexes: column order is the whole design",
 "lang": "sql",
 "body": "In a composite index the column order decides which queries it serves, and it is not symmetric. Equality columns first, then the column you range or sort on, then the columns you only need to read, which makes the index covering for that query. An index on (tenant_id, created_at) serves a query that filters on tenant_id and sorts or ranges on created_at. It does not serve a query that filters only on created_at, because the leading column is missing, which is the rule people forget when they add a second query to a busy table. An index on (tenant_id, created_at, id) can serve the same query and add the tiebreaker needed for stable keyset pagination. Direction matters for the sort: an index on (created_at DESC) serves ORDER BY created_at DESC, and a mixed index serves a mixed ORDER BY. Adding a column to an index is cheap to try and expensive to keep, because each extra column makes the index larger and each extra index makes every write slower. The mistake people make is creating a second index on (created_at, tenant_id) because the first one did not help a query that only filters on created_at, then paying for two indexes to serve what one partial index could.",
 "code": """-- one index, three queries, and the one it cannot serve
CREATE INDEX orders_tenant_created_idx ON orders (tenant_id, created_at DESC, id DESC);

-- equality then ordered read: served, and the sort disappears from the plan
EXPLAIN SELECT id, total FROM orders
WHERE tenant_id = 7 ORDER BY created_at DESC, id DESC LIMIT 50;

-- equality, a range, and the sort: served
EXPLAIN SELECT id FROM orders
WHERE tenant_id = 7 AND created_at >= now() - interval '30 days'
ORDER BY created_at DESC LIMIT 50;

-- leading column missing: this one cannot use the index
EXPLAIN SELECT id FROM orders
WHERE created_at >= now() - interval '30 days' ORDER BY created_at DESC LIMIT 50;

-- serve it with a small partial index rather than a second wide one
CREATE INDEX orders_recent_idx ON orders (created_at DESC)
WHERE created_at >= DATE '2026-01-01';

-- and drop the duplicate if it exists: same table, same column list
SELECT indrelid::regclass AS table_name, indexrelid::regclass AS index_name, indkey
FROM pg_index
WHERE indrelid = 'orders'::regclass;""",
})

C.append({
 "name": "Selectivity, statistics and the estimate that lies",
 "lang": "sql",
 "body": "The planner is an estimate machine, and it is only as good as the statistics on the table. ANALYZE samples rows and records the distribution, the number of distinct values and the correlation between physical order and value order. From that the planner guesses how many rows a filter will match, and the guess decides the join method, the join order and whether an index is worth it. When the guess is wrong the plan is wrong even though the query is fine. Watch for a column with a skew: a status column where ninety nine percent of rows are one value, or a tenant column where one tenant owns most of the table. A single statistic cannot describe a correlation between two columns, such as city and postal code, so raise the statistics target or create extended statistics with CREATE STATISTICS. Compare estimated rows with actual rows in EXPLAIN ANALYZE, and when they disagree, run ANALYZE and look again before rewriting anything. The mistake people make is rewriting a query that is already correct because the plan looks wrong, when the real problem is statistics that were never collected on a table that changes every minute.",
 "code": """-- find the columns whose estimates are likely to be bad
SELECT attname, n_distinct, correlation, most_common_vals
FROM pg_stats
WHERE schemaname = 'public' AND tablename = 'orders'
ORDER BY abs(correlation) DESC;

-- a skewed column: one value dominates, so a generic estimate is wrong for it
SELECT status, count(*) FROM orders GROUP BY status ORDER BY 2 DESC;

-- raise the target for a column with many distinct values
ALTER TABLE orders ALTER COLUMN customer_id SET STATISTICS 1000;
ANALYZE orders;

-- two columns that move together need extended statistics to be estimated together
CREATE STATISTICS orders_geo_stats (dependencies, ndistinct)
ON city, postal_code FROM orders;
ANALYZE orders;

-- then read the estimate against the truth on the node that worries you
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*) FROM orders WHERE city = 'Mumbai' AND postal_code = '400001';""",
})

C.append({
 "name": "N+1: the round-trip budget",
 "lang": "python",
 "body": "The classic slow endpoint is not one slow query, it is two hundred fast ones. You load a list of twenty orders, then for each order load its customer, and each of those is a round trip that costs a fraction of a millisecond on the server and a millisecond or more on the network, plus connection checkout and parse overhead. Twenty one round trips to render one page is the N+1 pattern, and it hides from every per-query metric because every individual query looks instant. The fix is to fetch the related rows in one query: join, or collect the ids and use a single IN with a batched key set, then assemble in memory. Frameworks call this eager loading, prefetching or a data loader, and the important detail is that batching has a size limit so a list of ten thousand ids does not become one enormous query. Watch for the second order N+1, a loop that issues one write per row inside a transaction, and for lazy loading that fires from a serializer you did not write. The mistake people make is optimising the single query inside the loop, which turns two hundred fast queries into two hundred slightly faster ones and leaves the round trip count untouched.",
 "code": """# 201 round trips versus 2: the fix is the count, not the speed of each query
import sqlite3

db = sqlite3.connect(":memory:")
db.executescript(
    "CREATE TABLE customers (id INTEGER PRIMARY KEY, email TEXT);"
    "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, total INTEGER);"
)
db.executemany("INSERT INTO customers VALUES (?, ?)",
               [(i, "user%d@example.com" % i) for i in range(1, 201)])
db.executemany("INSERT INTO orders VALUES (?, ?, ?)",
               [(i, (i % 200) + 1, 100 + i) for i in range(1, 201)])

def n_plus_one():
    cur = db.cursor()
    cur.execute("SELECT id, customer_id, total FROM orders")
    rows = cur.fetchall()
    out = []
    for order_id, customer_id, total in rows:          # one round trip per row
        cur.execute("SELECT email FROM customers WHERE id = ?", (customer_id,))
        out.append((order_id, cur.fetchone()[0], total))
    return out, 1 + len(rows)

def batched():
    cur = db.cursor()
    cur.execute("SELECT id, customer_id, total FROM orders")
    rows = cur.fetchall()
    ids = {r[1] for r in rows}
    emails = dict(cur.execute(                       # one round trip for all of them
        "SELECT id, email FROM customers WHERE id IN (%s)" % ",".join("?" * len(ids)),
        tuple(ids)).fetchall())
    return [(r[0], emails[r[1]], r[2]) for r in rows], 2

for name, fn in (("n+1", n_plus_one), ("batched", batched)):
    rows, round_trips = fn()
    print(name, len(rows), "rows in", round_trips, "round trips,",
          round_trips, "ms of network at 1ms each")""",
})

C.append({
 "name": "Pagination: offset, keyset and the deep page",
 "lang": "sql",
 "body": "OFFSET is a promise to count and throw away. Page one is fast; page five thousand makes the database read and discard a quarter of a million rows before returning twenty, and the cost grows with the page number while the response size stays the same. Keyset pagination, also called seek, replaces the offset with a predicate on the last row you saw: order by the same columns the index provides, then ask for rows strictly after the last key. The database seeks straight to that position and reads exactly the page. It needs a stable, unique tiebreaker, usually the id, or rows with identical timestamps get skipped or repeated, and the predicate has to be written as a row comparison so the composite index can serve it. The trade off is that you cannot jump to page ninety, only to the next or previous page, which is fine for infinite scroll and feeds and wrong for a report with page numbers. Total count is its own cost, so offer an approximate count or drop it. The mistake people make is adding keyset pagination without a unique tiebreaker on a column with ties, then shipping a feed that silently drops rows.",
 "code": """-- page one: cheap
SELECT id, created_at, total FROM orders
ORDER BY created_at DESC, id DESC LIMIT 20;

-- page 5000: the database reads 100,000 rows and throws them away
SELECT id, created_at, total FROM orders
ORDER BY created_at DESC, id DESC LIMIT 20 OFFSET 100000;

-- keyset: seek to the last key you saw, read exactly 20
SELECT id, created_at, total FROM orders
WHERE (created_at, id) < (TIMESTAMPTZ '2026-03-01 09:14:22+05:30', 841233)
ORDER BY created_at DESC, id DESC LIMIT 20;

-- the index that makes the seek free, tiebreaker included
CREATE INDEX orders_keyset_idx ON orders (created_at DESC, id DESC);

-- going backwards is the same trick with the comparison reversed
SELECT id, created_at, total FROM orders
WHERE (created_at, id) > (TIMESTAMPTZ '2026-03-01 09:14:22+05:30', 841233)
ORDER BY created_at ASC, id ASC LIMIT 20;""",
})

C.append({
 "name": "Joins: nested loop, hash, merge, and when the plan flips",
 "lang": "sql",
 "body": "The planner picks one of three join strategies and the choice follows the row counts. A nested loop reads the outer side and probes the inner side once per row, which is excellent when the outer side is small and the inner side has an index on the join key, and terrible when the outer side is a million rows. A hash join builds a hash table from the smaller side and streams the other through it, which is the workhorse for two large unsorted inputs and spills to disk when the hash table does not fit in work_mem, which shows up as batches in the plan. A merge join sorts both sides, or uses indexes that already provide the order, then walks them in step, which wins when the inputs are large and already sorted. The plan flips when the estimate flips: the same query joins with a nested loop for one tenant and a hash join for the whole table. If you see a nested loop with a huge actual row count on the inner side, the estimate was wrong and statistics are the first place to look, not the query. The mistake people make is forcing a join method with enable_hashjoin because one query was slow, then leaving that setting on for every query in the session.",
 "code": """-- nested loop: small outer side, indexed inner side
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, c.email
FROM orders o JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = 7 AND o.created_at >= now() - interval '1 day';

-- hash join: both sides large, and batches above one means work_mem was too small
SET work_mem = '64MB';
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.region, count(*), sum(o.total)
FROM orders o JOIN customers c ON c.id = o.customer_id
GROUP BY c.region;

-- merge join: both sides already sorted by the join key
EXPLAIN (ANALYZE, BUFFERS)
SELECT o.id, i.sku
FROM orders o JOIN order_items i ON i.order_id = o.id
ORDER BY o.id;

-- the estimate that flips the plan: compare rows= with actual rows=
SELECT relname, n_live_tup, last_analyze FROM pg_stat_user_tables
WHERE relname IN ('orders', 'customers', 'order_items');

-- if a plan is bad, fix the estimate or the index before reaching for these
SHOW enable_hashjoin;
SHOW enable_nestloop;""",
})

C.append({
 "name": "Locks, bloat and the cost of a long transaction",
 "lang": "sql",
 "body": "A long transaction is a correctness problem before it is a performance problem. Every other transaction that touches the same rows waits, and a session sitting idle in transaction holds its locks while doing nothing at all, which is how one forgotten BEGIN takes down a checkout path. Longer than that, an open transaction pins the oldest snapshot, so vacuum cannot remove dead rows younger than it, and the table grows in a way no amount of vacuum afterwards fully undoes. Autovacuum keeps up on a healthy database; a single long running report or an idle in transaction session stops it, and bloat follows. Set statement_timeout and lock_timeout on application roles so a stuck query fails instead of accumulating, and set idle_in_transaction_session_timeout so a forgotten transaction dies. Take the ACCESS EXCLUSIVE lock that an ALTER TABLE needs with a short lock_timeout and retry, rather than queueing behind every other query on the table. Watch pg_stat_activity for state, wait events and the age of the oldest transaction. The mistake people make is adding indexes to fix slow reads on a table that is slow because autovacuum has not been able to run for a week.",
 "code": """-- who is holding what, and for how long
SELECT pid, state, wait_event_type, wait_event,
       now() - xact_start AS xact_age, now() - state_change AS idle_age,
       left(query, 60) AS query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 10;

-- the blockers, with the lock each one waits on
SELECT blocked.pid AS blocked_pid, blocking.pid AS blocking_pid,
       blocked.wait_event_type, left(blocked.query, 50) AS blocked_query
FROM pg_stat_activity blocked
JOIN pg_locks bl ON bl.pid = blocked.pid AND NOT bl.granted
JOIN pg_locks kl ON kl.locktype = bl.locktype
  AND kl.database IS NOT DISTINCT FROM bl.database
  AND kl.relation IS NOT DISTINCT FROM bl.relation
  AND kl.granted
JOIN pg_stat_activity blocking ON blocking.pid = kl.pid
WHERE blocked.pid <> blocking.pid;

-- protections that belong on the application role
ALTER ROLE app SET statement_timeout = '5s';
ALTER ROLE app SET lock_timeout = '2s';
ALTER ROLE app SET idle_in_transaction_session_timeout = '30s';

-- a migration that will not queue behind a long read, and retries instead
SET lock_timeout = '2s';
ALTER TABLE orders ADD COLUMN channel text;
RESET lock_timeout;

-- dead rows waiting for vacuum, per table
SELECT relname, n_dead_tup, n_live_tup, last_autovacuum
FROM pg_stat_user_tables ORDER BY n_dead_tup DESC LIMIT 10;""",
})

C.append({
 "name": "Implicit casts killing indexes",
 "lang": "sql",
 "body": "An index is on an expression, and the planner only uses it when the predicate compares that exact expression. Wrap the column in a cast and the predicate is on a different expression, so the index is unusable and the plan becomes a sequential scan that nobody can explain, because the query looks like it filters on an indexed column. The most common shape is a cast on the column for a date: casting a timestamp to a date to match a day throws away the index on the timestamp, and the half open range on the raw column does the same job with the index intact. The second shape is a type mismatch, where one side of the comparison or the join is a different type and the server has to cast one of them; if it casts the indexed column, the index is gone, and the fix is to make the types agree in the schema rather than in the query. The third shape is a function that looks harmless, such as lower on an email or trunc on a timestamp. Every one of these has the same two fixes: write the predicate against the bare column, or create an index on the exact expression you are comparing. The mistake people make is adding an index on the column and leaving the cast in place, which the planner ignores for the same reason as before.",
 "code": """-- the index that exists, and the predicate that cannot use it
CREATE INDEX orders_created_idx ON orders (created_at);

-- bad: the cast is on the column, so this is a scan over the whole table
EXPLAIN SELECT id FROM orders WHERE created_at::date = DATE '2026-03-01';

-- good: the same day, written as a range on the bare column
EXPLAIN SELECT id FROM orders
WHERE created_at >= DATE '2026-03-01' AND created_at < DATE '2026-03-02';

-- bad: a function on the indexed column
EXPLAIN SELECT id FROM orders WHERE upper(channel) = 'MOBILE';

-- good: index the exact expression, then the same predicate uses it
CREATE INDEX orders_channel_upper_idx ON orders (upper(channel));

-- a join across mismatched types casts one side and loses its index
-- orders.customer_id is bigint, legacy_orders.customer_ref is text
EXPLAIN SELECT o.id FROM orders o
JOIN legacy_orders l ON o.customer_id = l.customer_ref;

-- the durable fix is in the schema, not the query
ALTER TABLE legacy_orders
  ADD COLUMN customer_id bigint GENERATED ALWAYS AS (customer_ref::bigint) STORED;
CREATE INDEX legacy_orders_customer_idx ON legacy_orders (customer_id);
ANALYZE legacy_orders;""",
})

C.append({
 "name": "Query rewriting: SELECT star, EXISTS, and functions on columns",
 "lang": "sql",
 "body": "Most slow queries are not slow because the database is weak, they are written in a shape the planner cannot help with. SELECT star forces every column through the network and through TOAST, and it blocks an index-only scan because the index does not contain the columns you asked for. NOT IN against a subquery that can return a NULL returns no rows at all, because the comparison becomes unknown, and that is a correctness bug that looks like a performance problem when you debug it at midnight; NOT EXISTS has no such trap. A correlated subquery in the select list runs once per outer row, which is the N+1 pattern wearing a SQL costume, and a lateral join or a group by does the same work in one pass. OR across two different columns usually cannot use one index, so two index scans with UNION ALL and a deduplicating step beats it. A function on a column in a WHERE clause is the cast problem again, and the fix is a range or an expression index. The mistake people make is rewriting a query to be cleverer while leaving SELECT star in place, then wondering why the index-only scan never appears in the plan.",
 "code": """-- SELECT star blocks the index-only scan; name the columns
EXPLAIN SELECT * FROM orders WHERE tenant_id = 7 AND status = 'paid';
EXPLAIN SELECT id, total FROM orders WHERE tenant_id = 7 AND status = 'paid';

-- NOT IN with a NULL returns nothing; NOT EXISTS is the safe shape
SELECT count(*) FROM orders o
WHERE o.customer_id NOT IN (SELECT customer_id FROM blocked_customers);

SELECT count(*) FROM orders o
WHERE NOT EXISTS (SELECT 1 FROM blocked_customers b WHERE b.customer_id = o.customer_id);

-- a correlated subquery per row becomes one pass
EXPLAIN SELECT o.id,
       (SELECT max(i.created_at) FROM order_items i WHERE i.order_id = o.id) AS last_item
FROM orders o WHERE o.tenant_id = 7;

EXPLAIN SELECT o.id, x.last_item
FROM orders o
LEFT JOIN LATERAL (
  SELECT max(i.created_at) AS last_item FROM order_items i WHERE i.order_id = o.id
) x ON TRUE
WHERE o.tenant_id = 7;

-- OR across two indexed columns: two index scans beat one sequential scan
EXPLAIN SELECT id FROM orders WHERE customer_id = 42 OR sales_rep_id = 9;

EXPLAIN SELECT id FROM orders WHERE customer_id = 42
UNION
SELECT id FROM orders WHERE sales_rep_id = 9;""",
})

C.append({
 "name": "Partitioning and pruning",
 "lang": "sql",
 "body": "Partitioning splits one logical table into physical children, usually by range on a date or by hash on a tenant, so that a query touching one month reads one child and maintenance can drop a whole month at once. The win depends entirely on pruning: the planner must be able to prove that a partition cannot match, which it does from a predicate on the partition key written against the bare column. Wrap that key in a function or a cast and every partition is scanned, which is slower than the unpartitioned table was. Pruning also happens at execution time for a parameterised query, but a generic cached plan can lose it, so check the plan with the real parameter values rather than trusting the theory. Keep the partition count in the hundreds, not the tens of thousands, because planning time grows with every child and each one carries its own indexes. Dropping an old partition is instant and frees the space, where deleting the same rows would bloat the table and take hours. The mistake people make is partitioning a table for write performance and then querying it without the partition key in the predicate, which pays the planning cost and gets none of the pruning.",
 "code": """-- a table partitioned by month, with one child per month
CREATE TABLE events (
  id bigint GENERATED ALWAYS AS IDENTITY,
  tenant_id int NOT NULL,
  created_at timestamptz NOT NULL,
  payload jsonb,
  PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2026_02 PARTITION OF events
  FOR VALUES FROM ('2026-02-01') TO ('2026-03-01');
CREATE TABLE events_2026_03 PARTITION OF events
  FOR VALUES FROM ('2026-03-01') TO ('2026-04-01');
CREATE TABLE events_default PARTITION OF events DEFAULT;

-- pruned: one child in the plan
EXPLAIN SELECT count(*) FROM events
WHERE created_at >= DATE '2026-03-10' AND created_at < DATE '2026-03-11';

-- not pruned: the cast hides the partition key, so every child is scanned
EXPLAIN SELECT count(*) FROM events WHERE created_at::date = DATE '2026-03-10';

-- not pruned: the partition key is missing from the predicate
EXPLAIN SELECT count(*) FROM events WHERE tenant_id = 7;

-- retention is a drop, not a delete
DROP TABLE events_2026_02;

-- how many children am I actually carrying
SELECT parent.relname AS parent, count(*) AS partitions
FROM pg_inherits
JOIN pg_class parent ON parent.oid = pg_inherits.inhparent
GROUP BY parent.relname;""",
})

C.append({
 "name": "Parallel query",
 "lang": "sql",
 "body": "Postgres can split one query across worker processes, and it does so only when the planner thinks the gain beats the setup cost. A Gather node in the plan is the sign: everything below it ran in parallel workers, everything above it ran in the leader. The thresholds are size based, so a small table never goes parallel no matter what you set, and a query returning ten rows rarely benefits because the setup and the tuple transfer cost more than the scan saved. Parallelism pays on large sequential scans, big aggregations and hash joins, and it hurts on a busy server, because each worker is a process with its own memory and the work is charged against max_worker_processes and the connection budget. A function marked parallel unsafe, a query inside a transaction that has taken a lock, or a cursor can all suppress it. Raising max_parallel_workers_per_gather is not a fix for a missing index, and on a box with a hundred connections it is how you exhaust memory. The mistake people make is turning the worker count up globally to speed up one report, then watching the whole instance get slower under normal traffic.",
 "code": """-- a plan that goes parallel: Gather, then workers below it
SET max_parallel_workers_per_gather = 4;
SET min_parallel_table_scan_size = '8MB';
EXPLAIN (ANALYZE, BUFFERS)
SELECT count(*), sum(total) FROM orders WHERE created_at >= DATE '2025-01-01';

-- the same query on a small table stays serial: the setup cost is not worth it
EXPLAIN (ANALYZE, BUFFERS) SELECT count(*) FROM customers;

-- workers are processes, so the budget is shared with connections
SHOW max_worker_processes;
SHOW max_parallel_workers;
SHOW max_parallel_workers_per_gather;

-- who is running in parallel right now
SELECT pid, backend_type, query, left(query, 50) AS short_query
FROM pg_stat_activity
WHERE backend_type LIKE 'parallel%';

-- the honest fix for a selective query is an index, not more workers
EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM orders WHERE id = 841233;""",
})

C.append({
 "name": "Unused and duplicate indexes",
 "lang": "sql",
 "body": "Every index you create has to be maintained on every write, planned around on every query, and backed up with the table, so an index nobody uses is pure cost. Postgres counts scans per index in pg_stat_user_indexes, and an idx_scan of zero across a full business cycle is the signal to look closer, not the signal to drop: a unique index enforcing a constraint, an index that serves a monthly report, and an index that only a foreign key check uses all sit at zero and all matter. Duplicates are easier to judge: two indexes on the same table with the same column list in the same order are one index and one mistake, usually made by two people adding the same fix in different sprints. A prefix duplicate counts too, where one index is a leading subset of another and adds nothing. The safe process is to stop counting, wait a full cycle including month end, then drop with DROP INDEX CONCURRENTLY so no write is blocked, and keep the definition in a migration file so the drop is reversible. The mistake people make is dropping every index with zero scans on a fresh statistics window, which on a database that restarted last Tuesday means dropping almost everything.",
 "code": """-- indexes nobody reads, biggest first
SELECT s.relname AS table_name, s.indexrelname AS index_name, s.idx_scan,
       pg_size_pretty(pg_relation_size(s.indexrelid)) AS size
FROM pg_stat_user_indexes s
WHERE s.idx_scan = 0
ORDER BY pg_relation_size(s.indexrelid) DESC;

-- how long have these numbers been collecting? a restart resets them
SELECT stats_reset FROM pg_stat_database WHERE datname = current_database();

-- exact duplicates: same table, same column list
SELECT indrelid::regclass AS table_name,
       array_agg(indexrelid::regclass) AS duplicate_indexes,
       count(*) AS copies
FROM pg_index
GROUP BY indrelid, indkey
HAVING count(*) > 1;

-- is this index doing something other than serving queries?
SELECT c.relname AS index_name, i.indisunique, i.indisprimary, c.relkind
FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
WHERE i.indrelid = 'orders'::regclass;

-- drop without blocking writes, then keep the definition in a migration
DROP INDEX CONCURRENTLY IF EXISTS orders_created_old_idx;""",
})

C.append({
 "name": "Write amplification from indexes",
 "lang": "sql",
 "body": "A read optimisation is a write cost. Every insert touches every index on the table, every update touches the index on each column it changed, and a delete marks entries in all of them. Ten indexes on a hot table means ten B-trees to keep in order, ten places to generate write ahead log, and ten chances for a page split. Postgres has one escape hatch: a HOT update, where the new row version fits on the same page and no indexed column changed, so the indexes are not touched at all. That is why fillfactor matters on tables with frequent updates, because leaving free space on each page is what makes HOT possible. The measurement is direct: compare n_tup_upd with n_tup_hot_upd in pg_stat_user_tables, and compare the total index size with the table size. A table with indexes larger than the table itself is a table being indexed for queries it does not run. Consolidating three single column indexes into one composite, or replacing a wide index with a partial one, usually cuts write cost and read cost together. The mistake people make is adding an index for every slow read in an ingest path and then finding the ingest rate halved with no query faster to show for it.",
 "code": """-- how much of the write traffic is actually avoiding the indexes
SELECT relname, n_tup_ins, n_tup_upd, n_tup_hot_upd,
       round(100.0 * n_tup_hot_upd / GREATEST(n_tup_upd, 1), 1) AS hot_pct
FROM pg_stat_user_tables
WHERE relname = 'orders';

-- table size against total index size: bigger indexes than table is a smell
SELECT pg_size_pretty(pg_relation_size('orders')) AS table_size,
       pg_size_pretty(pg_indexes_size('orders')) AS indexes_size;

-- per index, so you can see which one is the fat one
SELECT indexrelname, pg_size_pretty(pg_relation_size(indexrelid)) AS size, idx_scan
FROM pg_stat_user_indexes WHERE relname = 'orders'
ORDER BY pg_relation_size(indexrelid) DESC;

-- leave room on the page so updates can stay hot
ALTER TABLE orders SET (fillfactor = 80);
VACUUM FULL orders;   -- rewrites the table, take a maintenance window

-- three single column indexes that one composite replaces
-- orders(tenant_id), orders(status), orders(created_at) become:
CREATE INDEX orders_tenant_status_created_idx
  ON orders (tenant_id, status, created_at DESC);
DROP INDEX CONCURRENTLY orders_tenant_idx;
DROP INDEX CONCURRENTLY orders_status_idx;""",
})

C.append({
 "name": "Testing at production scale",
 "lang": "sql",
 "body": "A query that takes two milliseconds on a thousand rows tells you nothing about the same query on fifty million. Plans change with row counts, with distribution, and with how much of the table is in cache, so a test database that fits in memory is a test of a different problem. The workable approach is a copy: restore an anonymised snapshot of production into a staging database with the same schema, the same indexes, the same settings and the same statistics, then run EXPLAIN ANALYZE there with real parameter values rather than placeholders. If a copy is impossible, generate data at the right order of magnitude with generate_series, ANALYZE it, and accept that the distribution will be more uniform than reality, which is exactly the thing that hides skew problems. Test the queries the application actually issues, which means the ORM's SQL, not the SQL you would have written. Then test concurrency: one query alone is a plan problem, fifty at once is an IO, lock and connection problem. The mistake people make is tuning on a dataset small enough to sit in shared buffers, then shipping a plan that was only ever valid in memory.",
 "code": """-- a copy you can trust: same schema, same settings, same statistics
-- on the staging host, restored from a production dump
SELECT pg_size_pretty(pg_database_size(current_database())) AS db_size;
SHOW shared_buffers;
SHOW work_mem;
SHOW effective_cache_size;

-- generate data at the right order of magnitude when there is no copy
INSERT INTO orders (customer_id, tenant_id, status, total, created_at)
SELECT (random() * 99999)::int + 1,
       (random() * 999)::int + 1,
       (ARRAY['paid', 'unpaid', 'refunded'])[1 + floor(random() * 3)::int],
       (random() * 50000)::int,
       now() - (random() * 365 || ' days')::interval
FROM generate_series(1, 5000000);
ANALYZE orders;

-- run the query the application issues, with real values, and read every node
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT id, total FROM orders
WHERE tenant_id = 7 AND status = 'paid' AND created_at >= now() - interval '30 days'
ORDER BY created_at DESC LIMIT 50;

-- the plan under concurrency, from a second session while this one runs
SELECT pid, state, wait_event_type, wait_event, now() - query_start AS running
FROM pg_stat_activity WHERE datname = current_database()
ORDER BY query_start;""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "Adding an index instead of reading the plan",
  "wrong": "A query is slow, so an index is added on the column in the WHERE clause, and when nothing improves another index is added on the next column.",
  "right": "Run EXPLAIN ANALYZE first, find the node holding the time, and check whether the predicate is even able to use an index before creating one.",
  "why": "A predicate with a cast or a function on the column cannot use an index on the column, so the index is pure write cost. The plan shows that in one line.",
 },
 {
  "title": "Deep pagination with OFFSET",
  "wrong": "The feed pages with LIMIT 20 OFFSET 100000, and it gets slower every week while the response stays the same size.",
  "right": "Keyset pagination on an indexed, unique sort key, seeking past the last row seen instead of counting and discarding rows.",
  "why": "OFFSET makes the database produce and discard every row before the page, so cost grows with page number. A seek reads exactly one page.",
 },
 {
  "title": "Tuning on a test database that fits in memory",
  "wrong": "The query is fast on a local copy with ten thousand rows, so the index is considered unnecessary and the plan is signed off.",
  "right": "Test against a production sized copy with production statistics, and check the plan under concurrency as well as in isolation.",
  "why": "Plans depend on row counts and distribution. A small dataset produces a plan that will never be chosen once the table is large, and every estimate in it is wrong.",
 },
 {
  "title": "Dropping every index with zero scans",
  "wrong": "A query returns a dozen indexes with idx_scan zero, and they are all dropped in one migration because they are clearly unused.",
  "right": "Check the statistics reset time first, wait a full business cycle including month end, exclude unique and constraint indexes, and drop concurrently one at a time.",
  "why": "Counters reset on restart, and an index that enforces a constraint or serves a monthly report sits at zero scans while still being load bearing.",
 },
])

PAGE["interview"].extend([
 {"q": "How do you find out why a query is slow?",
  "a": "EXPLAIN ANALYZE with BUFFERS, then read the plan from the deepest node outwards. Find the node with the most actual time, compare its estimated rows with its actual rows, and look at whether reads are cache hits or disk. A bad estimate explains most bad plans, and the fix is usually statistics or an index rather than a rewrite."},
 {"q": "Why does a cast in the WHERE clause make an index unusable?",
  "a": "Because the index is on the column and the predicate is on a different expression, the cast result. The planner can only use the index when the comparison is against the indexed expression itself, so it falls back to a scan. The fixes are to write the predicate against the bare column, usually as a half open range, or to create an expression index on exactly the expression used."},
 {"q": "What is the difference between NOT IN and NOT EXISTS?",
  "a": "NOT IN returns no rows at all if the subquery produces a single NULL, because every comparison becomes unknown. NOT EXISTS is a row by row existence check with no such trap and is usually as fast or faster. In an interview, this is the answer that shows you have actually been bitten by it."},
 {"q": "How does keyset pagination work and what does it cost you?",
  "a": "You order by an indexed unique key and ask for rows strictly after the last key you saw, using a row comparison so a composite index can serve it. The database seeks to that position and reads one page, so cost does not grow with depth. You lose random access to an arbitrary page number, and you need a unique tiebreaker or rows with equal timestamps get skipped or repeated."},
 {"q": "When would you partition a table, and when is it a mistake?",
  "a": "Partition when you need cheap retention, meaning drop a month instead of deleting rows, or when one table is far larger than memory and most queries filter on the partition key. It is a mistake when queries do not include the partition key, because every child gets scanned and planning time grows with the child count, which makes it slower than the unpartitioned table."},
 {"q": "How does an index make writes slower, and how do you measure it?",
  "a": "Every insert and every update of an indexed column writes an entry in each index, plus write ahead log for it, and can split pages. Measure with n_tup_upd against n_tup_hot_upd for HOT ratio, and compare pg_indexes_size with the table size. Fewer, wider indexes and a lower fillfactor on update heavy tables usually recover the write rate."},
 {"q": "What do you check before dropping an index that shows zero scans?",
  "a": "When the statistics were last reset, whether a full business cycle including month end has passed, whether it is unique or backs a constraint, and whether it serves a rare report or a foreign key check. Then drop it with DROP INDEX CONCURRENTLY so no write blocks, and keep the definition in a migration so it can be restored."},
 {"q": "Why can a plan that is fine in staging be wrong in production?",
  "a": "Because estimates come from statistics and distribution. Different row counts, different skew, different cache warmth and different concurrency all change the chosen plan. A staging copy with the same schema but a tenth of the rows will pick a nested loop where production needs a hash join, and the plan you approved never runs."},
])

INTERVIEW_KINDS.extend(["practical", "fundamentals", "debugging", "practical", "system design", "practical", "practical", "debugging"])
