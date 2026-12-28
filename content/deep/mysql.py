# -*- coding: utf-8 -*-
"""Deep page: MySQL."""

from diagrams import chain, steps

PAGE = {
 'title': 'MySQL',
 'standfirst': 'MySQL runs a large share of the web, and almost every slow page you will meet on it is one of four things: a missing index, an index in the wrong order, a query that reads far more rows than it returns, or a schema change done at the wrong time. This page is about those four, plus the transactions and replication that decide whether your data survives a busy Tuesday.',
 'what': {
  'plain': 'MySQL is a relational database: tables with typed columns, SQL, indexes, transactions and a server that enforces the rules even when your application has a bug. Since 5.5 the default storage engine is InnoDB, which gives you row-level locking, transactions, foreign keys and crash recovery. Everything you learn about indexes and query plans transfers to other relational databases; the specific error messages, lock types and replication commands are MySQL\'s own.',
  'picture': 'An orders table with 4 million rows. The order history page takes 1.2 seconds because the index on customer_id exists but the query also sorts by created_at, so MySQL reads every order for that customer and sorts in memory. One composite index in the right order takes it to 8ms, and EXPLAIN shows the difference between Using filesort and an index that serves the sort.',
  'aside': 'The engine choice matters more than people expect: MyISAM has no transactions and no crash safety, so a table created by an old tutorial can silently lose data on a restart. If a table is not InnoDB, that is the first thing to fix, before any tuning. The check takes one query against information_schema and it is worth running on any database you inherit.',
 },
 'why': {
  'problem': 'Every product that stores money, orders or users eventually asks a question only the database can answer correctly: is this unique, did this transaction commit, what happens if two requests arrive at once. MySQL is also where the interview questions live, because EXPLAIN, indexes and isolation levels are the parts a framework hides from you until they break.',
  'before': 'Before MySQL, small teams wrote their own storage or paid for an expensive database, and consistency was a per-application promise. MySQL made a real relational database free and installable in one command, which is why so much of the web still runs on it, and why so much of it runs on a version nobody has patched. The practical consequence for you: most of the MySQL you meet at work is old, unglamorous and load bearing, so knowing how to read a plan and change an index safely matters more than knowing the newest feature.',
  'aside': 'MySQL and PostgreSQL are close enough that the concepts transfer and different enough that the details punish you: the default isolation level differs, the replication model differs, and MySQL\'s idea of a database is what Postgres calls a schema.',
 },
 'concepts': [
  {'name': 'Tables, primary keys and the InnoDB engine',
   'body': 'InnoDB stores a table as a clustered index on the primary key: the rows live inside the primary key B+tree, in key order. That has two consequences. Every secondary index stores the primary key as its pointer, so a long primary key makes every other index bigger. And an auto-increment integer primary key inserts at the end of the tree, while a random UUID primary key inserts all over it, which fragments pages and slows writes. Use BIGINT UNSIGNED AUTO_INCREMENT unless you have a real reason not to, use foreign keys to make the relationship a rule rather than a habit, and check that every table says ENGINE=InnoDB, because MyISAM has no transactions and no crash recovery. A second thing to check on an inherited schema is the primary key: a table with no primary key still gets a hidden clustered index from InnoDB, and you lose the ability to address a row precisely in a retry or a replication repair.',
   'code': '''CREATE TABLE orders (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  customer_id BIGINT UNSIGNED NOT NULL,
  status ENUM('pending','paid','shipped','cancelled') NOT NULL DEFAULT 'pending',
  total DECIMAL(12,2) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'INR',
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_customer_created (customer_id, created_at),
  CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id) REFERENCES customers(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- check the engine before you tune anything else
SELECT table_name, engine FROM information_schema.tables
WHERE table_schema = DATABASE() AND engine <> 'InnoDB';''',
   'lang': 'sql'},
  {'name': 'Indexes: B+tree, covering and the leftmost prefix',
   'body': 'An index is a B+tree keyed by the columns you name, in the order you name them. Three rules follow. A composite index on (a, b, c) can serve a query filtering on a, or a and b, or a, b and c, but not b alone: that is the leftmost prefix rule. A covering index holds every column the query needs, so MySQL answers from the index without touching the row, which EXPLAIN reports as Using index. And an index costs write time and disk, so an unused index is a tax you pay on every insert. For text, a prefix index on the first 20 characters is often enough and much smaller than indexing the whole column. The way to know whether an index is earning its keep is to look at what the server reports: an index on the columns your queries filter by is doing work, and one that never appears in any plan is a cost with no benefit.',
   'code': '''-- the query
SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid'
ORDER BY created_at DESC LIMIT 20;

-- the index that serves it: equality, then the sort
ALTER TABLE orders ADD INDEX idx_cust_status_created (customer_id, status, created_at);

-- covering: EXPLAIN says "Using index", no row lookups at all
EXPLAIN SELECT customer_id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid' ORDER BY created_at DESC LIMIT 20;

-- prefix index for a long text column
ALTER TABLE products ADD INDEX idx_name (name(20));
-- cannot be used for ORDER BY name, and cannot be covering''',
   'lang': 'sql'},
  {'name': 'EXPLAIN and the optimizer',
   'body': 'EXPLAIN shows the plan: which table is read first, which index, how many rows the optimizer estimates, and what extra work it does. Read the type column first: const and eq_ref are single row lookups, ref is an index lookup, range is an index range, index is a full index scan, and ALL is a full table scan. Then rows and filtered, which estimate how much work happens. Then Extra: Using filesort means the sort could not come from an index, Using temporary means a temporary table was built, and Using index means the query was covered. EXPLAIN ANALYZE (8.0.18 and later) actually runs the query and shows real times and row counts next to the estimates. The gap between the estimate and the actual is the most useful number in the output: a plan that expects 20 rows and reads 8,000 is built on statistics that no longer describe the data, and ANALYZE TABLE is often the whole fix.',
   'code': '''EXPLAIN ANALYZE
SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid'
ORDER BY created_at DESC LIMIT 20;

-- before: type=ref, rows=8421, Extra=Using where; Using filesort
--         actual: 8421 rows read, 1.2s
-- after:  type=ref, rows=20,   Extra=Using index
--         actual: 20 rows read, 8ms

-- the statistics the optimizer uses, and how to refresh them
ANALYZE TABLE orders;
SELECT * FROM mysql.innodb_table_stats WHERE table_name = 'orders';''',
   'lang': 'sql'},
  {'name': 'Joins, and the N+1 that hides in the ORM',
   'body': 'A join combines rows from two tables on a condition. INNER JOIN keeps matches, LEFT JOIN keeps every row on the left with NULLs where nothing matched. The optimizer decides the join order and can only use an index on the column it joins on, so a missing index on the foreign key turns a join into a scan per row. Most slow pages, though, are not slow joins: they are a hundred fast queries. An ORM loads a list of orders and then fetches the customer for each one, which is the N+1 problem, and the fix is a join, a prefetch, or a batched IN, decided in the data layer rather than in a loop in the view. A quick way to catch it in development is to count queries per request: a page that lists twenty rows should not be issuing twenty one statements, and the number is easy to log once.',
   'code': '''-- one query, with the index doing the join
SELECT o.id, o.total, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id = 42
ORDER BY o.created_at DESC
LIMIT 20;

-- N+1 in the application: one query for orders, then one per order
SELECT id, customer_id FROM orders WHERE customer_id = 42 LIMIT 20;   -- 20 more queries follow

-- the LEFT JOIN that silently changes the answer
SELECT c.id, count(o.id) AS orders
FROM customers c LEFT JOIN orders o ON o.customer_id = c.id
GROUP BY c.id;      -- count(o.id), not count(*), or every empty customer counts as 1

-- find the joins that scan: EXPLAIN the join, not just each table
EXPLAIN SELECT o.id FROM orders o JOIN customers c ON c.id = o.customer_id
WHERE o.customer_id = 42;''',
   'lang': 'sql'},
  {'name': 'Transactions, isolation levels and deadlocks',
   'body': 'InnoDB gives you transactions with four isolation levels, and the default is REPEATABLE READ, not READ COMMITTED. That matters because REPEATABLE READ uses gap locks for range queries, so a plain SELECT ... FOR UPDATE on a range can block inserts you did not intend to block. A deadlock happens when two transactions each hold a lock the other needs; MySQL detects it and rolls one back with error 1213, and the correct response is to retry the whole transaction, not the failed statement. Keep transactions short, touch rows in a consistent order, and never do network I/O inside one, because an open transaction holds locks and an old read view that blocks purge. The tell in production is a transaction that has been open for seconds while the application waits on something that is not the database',
   'code': '''-- reproduce a lost update in two sessions, then fix it with a lock
BEGIN;
SELECT balance FROM accounts WHERE id = 1 FOR UPDATE;   -- row lock, second session waits
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
COMMIT;

-- the deadlock: two sessions, opposite order
-- session A: UPDATE accounts SET ... WHERE id = 1;  then id = 2
-- session B: UPDATE accounts SET ... WHERE id = 2;  then id = 1
-- ERROR 1213 (40001): Deadlock found when trying to get lock; try restarting transaction
-- fix: always touch rows in id order, and retry the whole transaction on 1213

SELECT * FROM performance_schema.data_locks;   -- who holds what, right now
SHOW ENGINE INNODB STATUS\\G                        -- the last deadlock, in full''',
   'lang': 'sql'},
  {'name': 'Replication, read replicas and lag',
   'body': 'MySQL replication ships the binary log from a source to replicas, which replay it. By default it is asynchronous, so a replica is always slightly behind, and under a bulk job that lag can be minutes. That produces the bug where a user saves a change, the page reads from a replica, and the old value comes back. The fixes are to read your own writes from the primary, to use semi-synchronous replication where the source waits for at least one replica to acknowledge, or to use a session that waits for the replica to catch up. Watch Seconds_Behind_Source, but treat it as a rough number: it is measured against the last event the replica applied, not against now. A replica with no events to apply reports zero even when it is minutes behind in wall clock terms, which is why lag needs a second signal such as the timestamp of the newest row it can see.',
   'code': '''SHOW REPLICA STATUS\\G
-- Replica_IO_Running: Yes
-- Replica_SQL_Running: Yes
-- Seconds_Behind_Source: 0
-- Last_Error:

-- what the app needs: a primary for writes and read-your-writes, replicas for reports
-- primary:  db-primary.internal:3306
-- replica:  db-replica-1.internal:3306   (readPreference=replica for reporting only)

-- prove the lag, do not assume it
SELECT @@read_only;                      -- 1 on a replica
SHOW PROCESSLIST;                        -- the app's connection, and where it points''',
   'lang': 'sql'},
  {'name': 'Charsets, collations and the utf8mb4 default',
   'body': 'MySQL\'s utf8 was never real UTF-8: it is a three byte subset that cannot store emoji or many Indian scripts beyond the BMP, so a name with an emoji either errors or gets truncated depending on the strict mode. Use utf8mb4 for every table, column and connection, and set the connection charset explicitly, because a mismatch produces mojibake that looks like a frontend bug. Collation decides how strings compare and sort: utf8mb4_0900_ai_ci is case and accent insensitive, which means a unique index on email will reject User@x.com when user@x.com exists, and that is usually what you want. Joins between columns with different collations cannot use an index, which is a slow query with no obvious cause. The fix is to convert the column, not to add an index, because no index can bridge two collations.',
   'code': '''-- the right defaults, at every level
CREATE DATABASE app CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- the connection must match, or you get mojibake on write
-- jdbc:mysql://host:3306/app?useUnicode=true&characterEncoding=UTF-8&connectionCollation=utf8mb4_0900_ai_ci

-- find tables and columns that are still on the 3 byte charset
SELECT table_name, column_name, character_set_name, collation_name
FROM information_schema.columns
WHERE table_schema = DATABASE() AND character_set_name = 'utf8';

-- the join that cannot use an index because the collations differ
SELECT * FROM orders o JOIN customers c ON c.email = o.customer_email
WHERE c.email = 'a@example.com';   -- check SHOW FULL COLUMNS for both''',
   'lang': 'sql'},
  {'name': 'Schema changes without downtime',
   'body': 'An ALTER TABLE on a large table can lock it, copy it, or do neither, and which one happens depends on the operation and the algorithm. Adding an index with ALGORITHM=INPLACE, LOCK=NONE builds it while writes continue. Changing a column type, or adding a column with a default on older versions, rebuilds the whole table. The safe pattern for a big change is a tool that copies the table in the background and swaps it with a rename, such as gh-ost or pt-online-schema-change, plus the discipline of expand and contract: add the new column, backfill in batches, switch the code, then drop the old column weeks later. Always state the algorithm you expect, so MySQL fails loudly instead of quietly locking the table. On MySQL 8.0.12 and later, adding a nullable column is a metadata only operation, which is why modern advice differs from older blog posts: check the version before you believe either',
   'code': '''-- safe: builds the index without blocking writes, and fails if it cannot
ALTER TABLE orders ADD INDEX idx_status_created (status, created_at),
  ALGORITHM=INPLACE, LOCK=NONE;

-- unsafe on a large table: rebuilds it, and says so only in the output
ALTER TABLE orders MODIFY COLUMN notes VARCHAR(2000);

-- expand and contract, in three deploys
ALTER TABLE orders ADD COLUMN courier_id BIGINT UNSIGNED NULL;        -- 1. add, nullable
UPDATE orders SET courier_id = 7 WHERE id BETWEEN 1 AND 5000;          -- 2. backfill in batches
ALTER TABLE orders ADD CONSTRAINT fk_courier FOREIGN KEY (courier_id)  -- 3. enforce, then switch reads
  REFERENCES couriers(id), ALGORITHM=INPLACE, LOCK=NONE;

-- watch for the lock wait while any of this runs
SELECT * FROM sys.innodb_lock_waits\\G''',
   'lang': 'sql'},
 ],
  'worked': [
   {'title': 'The order history page that took 1.2 seconds',
    'problem': 'The page lists a customer\'s recent paid orders. There is an index on customer_id, and the team added it months ago when the page was slow the first time. At 4 million orders the page takes 1.2 seconds for a customer with a few thousand orders.',
    'steps': [
     {'text': 'Run EXPLAIN with the real query, not a simplified one, and read type, rows and Extra.',
      'code': '''EXPLAIN SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid'
ORDER BY created_at DESC LIMIT 20;

-- type=ref  key=idx_customer  rows=8421  Extra=Using where; Using filesort''',
      'lang': 'sql'},
     {'text': 'Name the two costs: 8,421 rows read for 20 returned, and a filesort because the index order does not match the sort.',
      'code': '''SHOW INDEX FROM orders;
-- idx_customer: customer_id only
-- the sort is on created_at, so MySQL sorts in memory after the lookup''',
      'lang': 'sql'},
     {'text': 'Add the composite index in the order the query needs, online, without blocking writes.',
      'code': '''ALTER TABLE orders ADD INDEX idx_cust_status_created (customer_id, status, created_at),
  ALGORITHM=INPLACE, LOCK=NONE;''',
      'lang': 'sql'},
     {'text': 'Re-run the same EXPLAIN ANALYZE and compare the real numbers, then drop the index the new one replaced.',
      'code': '''EXPLAIN ANALYZE SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid' ORDER BY created_at DESC LIMIT 20;
-- type=ref  rows=20  Extra=Using index
-- actual: 20 rows, 8ms (was 8421 rows, 1.2s)

ALTER TABLE orders DROP INDEX idx_customer, ALGORITHM=INPLACE, LOCK=NONE;''',
      'lang': 'sql'}],
    'final': 'An index that matches the filter and the sort, a query that never touches the row data, and the old index gone so writes stop paying for it.'},
   {'title': 'The deadlock that appeared at 9am every day',
    'problem': 'A batch job and the checkout flow update the same two rows in different orders. Every morning around 9am, a handful of checkouts fail with error 1213, and the retry logic retries the failed statement rather than the transaction, so the failure repeats.',
    'steps': [
     {'text': 'Read the last deadlock instead of guessing which statements were involved.',
      'code': '''SHOW ENGINE INNODB STATUS\\G
-- LATEST DETECTED DEADLOCK
-- (1) HOLDS lock on accounts id=1, WAITING for id=2
-- (2) HOLDS lock on accounts id=2, WAITING for id=1
-- WE ROLL BACK TRANSACTION (2)''',
      'lang': 'sql'},
     {'text': 'Fix the order of locking in the application, so every writer touches rows in the same sequence.',
      'code': '''// before: each request locks in the order the UI sent them
// after: sort the ids, then lock in ascending order
const ids = [...new Set(entries.map(e => e.accountId))].sort((a, b) => a - b);
for (const id of ids) {
  await conn.query("SELECT id FROM accounts WHERE id = ? FOR UPDATE", [id]);
}''',
      'lang': 'js'},
     {'text': 'Retry the whole transaction on 1213 and on lock wait timeout, with backoff and a cap.',
      'code': '''for (let attempt = 0; attempt < 3; attempt++) {
  try {
    await conn.beginTransaction();
    /* all the statements */
    await conn.commit();
    break;
  } catch (err) {
    await conn.rollback();
    const retryable = err.errno === 1213 || err.errno === 1205;
    if (!retryable || attempt === 2) throw err;
    await sleep(50 * 2 ** attempt + Math.random() * 50);
  }
}''',
      'lang': 'js'},
     {'text': 'Confirm it is gone by watching the counter rather than waiting for a support ticket.',
      'code': '''SHOW GLOBAL STATUS LIKE 'Innodb_deadlocks';   -- should stop climbing
SELECT * FROM sys.innodb_lock_waits;          -- should be empty during the batch''',
      'lang': 'sql'}],
    'final': 'A lock order that cannot deadlock, a retry that wraps the whole transaction, and a metric that proves it rather than a morning without complaints.'},
   {'title': 'The emoji that broke signup',
    'problem': 'A user signs up with an emoji in their display name. The API returns a 500 with "Incorrect string value: \\xF0\\x9F\\x98\\x80" and the row is not written. Three other users have the same problem, all with names in scripts outside the basic plane.',
    'steps': [
     {'text': 'Read the error as a charset problem, not a validation problem: the bytes are valid UTF-8 and the column is not.',
      'code': '''SHOW FULL COLUMNS FROM users LIKE 'display_name';
-- Field: display_name  Type: varchar(80)  Collation: utf8mb3_general_ci''',
      'lang': 'sql'},
     {'text': 'Convert the column and the table to utf8mb4, which is the only charset that holds four byte characters.',
      'code': '''ALTER TABLE users CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci,
  ALGORITHM=INPLACE, LOCK=NONE;''',
      'lang': 'sql'},
     {'text': 'Fix the connection, because a utf8mb4 column with a utf8mb3 connection still fails on write.',
      'code': '''-- application DSN
-- jdbc:mysql://host:3306/app?useUnicode=true&characterEncoding=UTF-8

-- and check what the server thinks the session is
SELECT @@character_set_client, @@character_set_connection, @@character_set_results;''',
      'lang': 'sql'},
     {'text': 'Add the check to CI so the next table cannot regress: fail the build on any non utf8mb4 column.',
      'code': '''SELECT table_name, column_name FROM information_schema.columns
WHERE table_schema = DATABASE()
  AND character_set_name IS NOT NULL
  AND character_set_name <> 'utf8mb4';
-- expected: 0 rows''',
      'lang': 'sql'}],
    'final': 'A schema and a connection that both hold four byte characters, and a CI check that stops the next table from being created the old way.'},
   {'title': 'The migration that locked the orders table at noon',
    'problem': 'A deploy adds a column to orders, which has 12 million rows. The ALTER copies the table and holds a metadata lock, so every read and write waits. The deploy takes nine minutes and the site is down for most of it.',
    'steps': [
     {'text': 'Reproduce on a copy and read what MySQL actually did, including the algorithm it chose.',
      'code': '''ALTER TABLE orders ADD COLUMN courier_id BIGINT UNSIGNED NULL;
-- Query OK, 12,043,881 rows affected (9 min 12.44 sec)
-- Records: 12043881  Duplicates: 0  Warnings: 0''',
      'lang': 'sql'},
     {'text': 'State the algorithm you expect on the next change, so it fails instead of locking.',
      'code': '''ALTER TABLE orders ADD COLUMN courier_id BIGINT UNSIGNED NULL,
  ALGORITHM=INSTANT;      -- metadata only on 8.0.12 and later
-- ERROR 1845: ALGORITHM=INSTANT is not supported for this alter''',
      'lang': 'sql'},
     {'text': 'For anything that cannot be instant, use an online schema change tool that copies in the background and swaps by rename.',
      'code': '''gh-ost --host=primary --database=app --table=orders \\
  --alter="ADD COLUMN courier_id BIGINT UNSIGNED NULL" \\
  --allow-on-master --max-load='Threads_running=40' \\
  --critical-load='Threads_running=80' --execute''',
      'lang': 'bash'},
     {'text': 'Watch the lock waits during the change, and keep the migration small enough to abort.',
      'code': '''SELECT * FROM sys.innodb_lock_waits\\G
SELECT event_name, count_star FROM performance_schema.events_waits_summary_global_by_event_name
WHERE event_name LIKE 'wait/lock/metadata%';''',
      'lang': 'sql'}],
    'final': 'A schema change that runs while traffic does, chosen deliberately between instant, in-place and a copy tool, with a load ceiling that pauses the copy instead of the site.'}],
  'mistakes': [
   {'title': 'An index on every column, and none of them used',
    'wrong': '''ALTER TABLE orders ADD INDEX (customer_id), ADD INDEX (status), ADD INDEX (created_at);''',
    'right': '''one composite index in query order: (customer_id, status, created_at)''',
    'why': 'MySQL uses one index per table access, so three single column indexes cannot be combined for a query that filters on all three, and each one costs write time and disk. You find it as a table where writes are slower than reads justify, and as EXPLAIN showing key=NULL while three indexes sit unused. Build indexes from the queries, in the order the query uses the columns, and drop the ones nothing uses.'},
   {'title': 'SELECT * in application code',
    'wrong': '''SELECT * FROM orders WHERE customer_id = 42;''',
    'right': '''SELECT id, status, total, created_at FROM orders WHERE customer_id = 42;''',
    'why': 'SELECT * transfers columns nobody reads, breaks when a large TEXT column is added, and makes a covering index impossible, so every row costs a lookup into the clustered index. You find it as a query that got slower after an unrelated migration, or as network traffic that tracks row count rather than payload. Name the columns, and check EXPLAIN for Using index once the projection matches an index.'},
   {'title': 'Doing the work in a loop instead of a join',
    'wrong': '''for (const o of orders) { o.customer = await db.query("SELECT * FROM customers WHERE id=?", [o.customer_id]); }''',
    'right': '''one join, or one batched WHERE id IN (...) for the whole page''',
    'why': 'This is N+1: a page that issues a hundred queries, each fast, so nothing looks slow in the slow query log and the page is still two seconds. You find it as latency that scales with the number of rows on the page, and as a query count per request that is far above the number of tables involved. Do the join in SQL, or batch the ids into one IN, and count queries per request in development.'},
   {'title': 'Long transactions that hold locks while the app thinks',
    'wrong': '''BEGIN; UPDATE accounts SET balance = balance - 100 WHERE id = 1; -- then a 3s call to a payment API''',
    'right': '''commit the state change first, then call out, then record the result''',
    'why': 'An open transaction holds row locks and an old read view, so other writers wait and purge cannot clean up, which shows up as lock wait timeouts far from the code that caused them. You find it as innodb_lock_waits rows, as Threads_running spikes, and as deadlocks that appear only under load. Keep the transaction to the statements that must be atomic and never do network I/O inside one.'},
   {'title': 'Adding a column with ALTER on a table that is serving traffic',
    'wrong': '''ALTER TABLE orders ADD COLUMN courier_id BIGINT;   -- at noon, on 12M rows''',
    'right': '''ALGORITHM=INSTANT where possible, gh-ost where not, and expand and contract for the rest''',
    'why': 'Some ALTERs rebuild the table and hold a metadata lock, so every query waits behind the change, and the bigger the table the longer the outage. You find it as a deploy window where latency goes to seconds and connections pile up, and as a migration that "worked in staging" on a table a thousandth the size. State the algorithm, test on a production sized copy, and use a background copy tool for anything that rewrites rows.'}],
  'interview': [
   {'q': 'What does an index cost, and how do you decide what to index?',
    'a': 'An index costs disk and write time, because every insert, update and delete maintains it, and it costs memory in the buffer pool. I index what the queries filter and sort by, in the order the query uses those columns, and I drop indexes nothing uses. The test is EXPLAIN on the real queries, not a feeling about which columns look important.'},
   {'q': 'What is the leftmost prefix rule?',
    'a': 'A composite index on (a, b, c) can be used for queries that filter on a, on a and b, or on a, b and c, but not on b alone or on b and c. The index is sorted by a first, so without a the tree cannot be seeked. It is why column order is the design decision, and why an index on (status, customer_id) cannot replace one on (customer_id, status) for a query that filters by customer.'},
   {'q': 'How do you read EXPLAIN?',
    'a': 'Type first: ALL is a full scan, index is a full index scan, range is an index range, ref is an index lookup, eq_ref and const are single row lookups. Then rows and filtered, which are estimates of how much work happens. Then Extra, where Using filesort and Using temporary mean work that an index could have avoided, and Using index means the query was covered. EXPLAIN ANALYZE gives actual times and row counts so I can compare estimate to reality.'},
   {'q': 'Why is a covering index faster?',
    'a': 'Because the query is answered from the index alone, with no lookup into the clustered index for each matching row. In InnoDB a secondary index stores the primary key, so a non covering lookup is a second B+tree descent per row. EXPLAIN reports it as Using index, and the win is largest when many rows match but few columns are needed.'},
   {'q': 'What is the default isolation level in MySQL, and what does it imply?',
    'a': 'REPEATABLE READ, which keeps a consistent snapshot for the whole transaction and uses gap locks for range predicates. The practical implications are that a SELECT ... FOR UPDATE on a range can block inserts into that range, and that two transactions locking rows in different orders can deadlock. I know it is different from Postgres, which defaults to READ COMMITTED, and I set the level deliberately per transaction when the behaviour matters.'},
   {'q': 'What is a deadlock and how do you handle one?',
    'a': 'Two transactions each hold a lock the other needs, so neither can proceed. InnoDB detects it immediately and rolls back one with error 1213, so the fix is not prevention alone: retry the whole transaction with backoff, because retrying the single statement re-enters the same deadlock. Then reduce the chance of it by touching rows in a consistent order and keeping transactions short.'},
   {'q': 'How do you make a transaction safe against a lost update?',
    'a': 'Either lock the row with SELECT ... FOR UPDATE before reading the value I am going to change, or write the change as a relative update that the database applies atomically, like SET balance = balance - 100, or use optimistic concurrency with a version column and check the affected row count. What does not work is reading the value in the application, computing a new one, and writing it back without a lock.'},
   {'q': 'How does replication work, and what goes wrong with read replicas?',
    'a': 'The source writes every change to the binary log, and replicas pull and replay it, asynchronously by default, so a replica is always a little behind. The bug that follows is read-after-write: a user saves something and the next read, routed to a replica, returns the old value. I route the reads that must be current to the primary, use replicas for reports and lists, and watch Seconds_Behind_Source rather than assuming it is zero.'},
   {'q': 'What is the difference between utf8 and utf8mb4, and why does it matter?',
    'a': 'MySQL\'s utf8 is a three byte subset that cannot store characters outside the basic plane, so emoji and some scripts fail or get truncated. utf8mb4 is real UTF-8. It matters because the failure appears as an insert error or mojibake long after the schema was created, and because columns with different collations cannot be joined on an index.'},
   {'q': 'How do you change the schema of a large table without downtime?',
    'a': 'Pick the cheapest mechanism that does the job: ALGORITHM=INSTANT for a column that needs no rewrite, INPLACE with LOCK=NONE for an index, and a background copy tool like gh-ost when the change rewrites rows. For a rename or a type change I use expand and contract: add the new column, backfill in batches, deploy code that writes both and reads the new one, then drop the old column in a later release. I state the algorithm so the statement fails rather than quietly locking the table.'}],
  'practice': [
   {'task': 'Take one slow query from a real application, run EXPLAIN, add or reorder an index, and show the plan before and after with the real row counts.',
    'good': 'The before plan quoted with type, rows and Extra, the index justified by the filter and sort order, and the after plan showing fewer rows and no filesort. A good answer says which index was dropped and why the new one replaces it.'},
   {'task': 'Reproduce a deadlock in two sessions and fix it twice: once by changing the lock order, once by retrying the transaction.',
    'good': 'The two-session transcript, the error 1213 output, and both fixes with their trade-offs. A good answer explains why retrying the failed statement instead of the transaction does not work.'},
   {'task': 'Write the migration that adds a NOT NULL column to a 5 million row table with traffic running, and prove it does not block writes.',
    'good': 'Expand and contract in separate deploys, batches with a pause, a stated algorithm, and a measurement of lock waits during the run. A good answer knows which ALTERs can be instant and which need a copy tool.'}],
  'next': [
   ('MySQL 8.4 reference manual', 'https://dev.mysql.com/doc/refman/8.4/en/'),
   ('MySQL, optimization and indexes', 'https://dev.mysql.com/doc/refman/8.4/en/optimization-indexes.html'),
   ('MySQL, InnoDB locking and transaction model', 'https://dev.mysql.com/doc/refman/8.4/en/innodb-locking.html'),
   ('Use the Index, Luke (indexing, engine agnostic)', 'https://use-the-index-luke.com/'),
   ('gh-ost, online schema migrations for MySQL', 'https://github.com/github/gh-ost'),
   ],
}

VIDEOS = {
 'Tables, primary keys and the InnoDB engine': {
  'id': 'YDP5Adlru6I', 'title': 'MYSQL - InnoDB Storage Engine architecture', 'channel': 'Infra Decoded',
  'length': '17:03', 'views': '12K',
  'why': 'Explains the clustered index and the buffer pool as the structure of the table rather than as features, which is the mental model the primary key decision depends on. Mid-sized channel, and it stays on architecture instead of touring commands.'},
 'Indexes: B+tree, covering and the leftmost prefix': {
  'id': '5aezDBaNfcc', 'title': 'Faster database indexes (straight from the docs)', 'channel': 'PlanetScale',
  'length': '13:28', 'views': '131K',
  'why': 'Built from the MySQL documentation by people who run MySQL at scale, and it covers composite order, covering indexes and the prefix rule with the docs quoted. The most useful 13 minutes on this list for real query tuning.'},
 'EXPLAIN and the optimizer': {
  'id': 'TukZd6LjeBc', 'title': 'Use MySQL EXPLAIN for Query Optimization', 'channel': 'Code with Lucian',
  'length': '17:18', 'views': '81K',
  'why': 'Reads real plans column by column, including the Extra values that mean a filesort or a temporary table, which is exactly the skill this concept needs. The most-watched English EXPLAIN walkthrough I found.'},
 'Joins, and the N+1 that hides in the ORM': {
  'id': 'lXQzD09BOH0', 'title': 'Joins in MySQL | Intermediate MySQL', 'channel': 'Alex The Analyst',
  'length': '17:10', 'views': '546K',
  'why': 'Builds each join type on the same two tables, so the difference in row counts is visible instead of described. It does not cover N+1, which is why this page spends a concept on the query count per request.'},
 'Transactions, isolation levels and deadlocks': {
  'id': '-gxyut1VLcs', 'title': 'Isolation Levels in Database Management Systems', 'channel': 'Edredo for Learners',
  'length': '10:20', 'views': '191K',
  'why': 'The clearest explanation of dirty read, non repeatable read and phantom read with the anomalies shown, which is the vocabulary interviewers use. It is engine agnostic, so read the MySQL locking page for gap locks and REPEATABLE READ specifics afterwards.'},
 'Replication, read replicas and lag': {
  'id': 'fsZA4K0E3kQ', 'title': 'Database Replication Explained (Replication Lag, Sync vs Async) | System Design with Microsoft SWE', 'channel': 'Mayank Joshi',
  'length': '19:55', 'views': '7K',
  'why': 'Focuses on lag and the read-your-writes problem rather than on setup commands, which is the part that causes incidents. A small channel, and the framing is exactly this concept.'},
 'Charsets, collations and the utf8mb4 default': {
  'id': 'nbK8dDMfhUQ', 'title': 'MySQL Tutorial 29 - Introduction to Character Sets and Collations', 'channel': 'Caleb Curry',
  'length': '6:21', 'views': '11K',
  'why': 'Six minutes on charset, collation and where each one is set, which is enough to stop the emoji bug and the collation mismatch join. Short and specific, and the only clear English video on the topic at this size.'},
 'Schema changes without downtime': {
  'id': 'PwRkV92DNsY', 'title': 'Zero Downtime Schema Changes in MySQL', 'channel': 'Percona',
  'length': '61:17', 'views': '6.9K',
  'why': 'From Percona, who run MySQL for a living: which ALTERs are instant, which rebuild, and what a copy tool does to your replication. It is an hour, so watch the algorithm comparison and skip the vendor material.'},
}

DIAGRAMS = {"concept": {
 'EXPLAIN and the optimizer': {
  'svg': chain([
   {"t": "SQL text", "s": "the query the ORM generated", "f": "fails here: the ORM adds a sort and a wide projection nobody reads"},
   {"t": "Parser and optimizer", "s": "rewrites, then chooses a plan from statistics", "f": "fails here: stale statistics make a ref lookup look expensive, so it picks a scan"},
   {"t": "Index access", "s": "seeks the B+tree and reads a range of keys", "f": "fails here: rows=8421 for 20 returned, because the index order does not match the sort"},
   {"t": "Row lookup or filesort", "s": "fetches the row, then sorts if no index served the order", "f": "fails here: Using filesort and Using temporary appear in Extra and nobody reads Extra"},
   {"t": "Result and next step", "s": "20 rows, or a plan you fix by changing the index", "f": "fails here: the fix is guessed as more RAM instead of the composite index the plan asked for"},
  ]),
  'caption': "One query through the optimizer: where a plan turns 8ms into 1.2 seconds.",
  'steps': steps(
   ("SQL text", "is what the optimizer receives, including the ORDER BY and the projection the ORM added", "a statement plus the statistics on the tables", "the ORM selects every column and sorts on a field no index covers, so the plan starts with a handicap"),
   ("Parser and optimizer", "estimates the cost of each candidate plan from index statistics and chooses one", "a plan: access type, index, estimated rows", "statistics are stale after a bulk load, so an index that would help is judged too expensive and a full scan wins"),
   ("Index access", "walks the B+tree to the matching keys, in index order", "the matching keys, and the primary keys they point at", "the index leads with the filter but not the sort, so it reads every matching key to return twenty rows"),
   ("Row lookup or filesort", "either fetches each row by primary key, or sorts the matches in memory", "the rows, sorted, limited", "the sort cannot come from the index, so MySQL builds a filesort over thousands of rows and the Extra column says so"),
   ("Result and next step", "returns twenty rows, and the plan is the evidence for what to change", "the page, and the number to put in the pull request", "the team adds memory instead of the composite index, so the same query is slow again as the table grows"),
  ),
 },
 'Schema changes without downtime': {
  'svg': chain([
   {"t": "Deploy runs ALTER", "s": "one statement against a live table", "f": "fails here: the ALTER was never tested on a table the size of production"},
   {"t": "Algorithm choice", "s": "INSTANT, INPLACE or COPY, decided by the operation", "f": "fails here: the operation cannot be in place and the fallback is a full copy nobody noticed"},
   {"t": "Metadata lock", "s": "held for the change, blocking new queries behind it", "f": "fails here: a long running SELECT holds the lock and every query queues behind it"},
   {"t": "Table copy or index build", "s": "writes to a shadow table, or builds the index in the background", "f": "fails here: the copy saturates IO and replication lag climbs on the replicas"},
   {"t": "Swap and cleanup", "s": "atomic rename, then drop the old table", "f": "fails here: the swap leaves triggers or foreign keys behind and the next write fails"},
  ]),
  'caption': "What an ALTER actually does, and the five places it can take the site down.",
  'steps': steps(
   ("Deploy runs ALTER", "issues the schema change as part of a release, usually at the worst possible hour", "one DDL statement against a live table", "the statement was timed on a staging table with 10,000 rows, so nobody knows it takes nine minutes on 12 million"),
   ("Algorithm choice", "picks INSTANT for metadata only, INPLACE for an index build, COPY when rows must be rewritten", "the chosen algorithm, printed in the statement output", "the operation falls back to COPY, which rewrites the table and holds resources for its whole duration"),
   ("Metadata lock", "guards the table definition for the duration of the change", "exclusive access to the definition, then release", "a long running SELECT started before the ALTER holds the lock, so every query after it waits in a queue"),
   ("Table copy or index build", "does the expensive work, ideally in the background with a load ceiling", "a shadow table, or a new index that is invisible until it is ready", "the copy saturates disk IO and the replicas fall behind, so reads that were fine become stale"),
   ("Swap and cleanup", "renames the shadow table into place atomically, then drops the original", "the new table serving traffic", "triggers, foreign keys or grants left on the old table are lost in the swap, and the next write fails at 3am"),
  ),
 },
}, "company": {
 'A checkout on a primary with two read replicas': {
  'svg': chain([
   {"t": "Application", "s": "writes to the primary, reads lists from a replica", "f": "fails here: a read after a write goes to a replica and returns the old row"},
   {"t": "Primary (InnoDB)", "s": "commits the transaction, writes the binlog", "f": "fails here: a long transaction holds locks and every checkout waits"},
   {"t": "Binary log", "s": "ordered changes, the source of truth for replicas", "f": "fails here: a bulk job writes a million rows and the binlog grows past the disk"},
   {"t": "Replicas", "s": "replay the binlog, seconds behind", "f": "fails here: lag reaches minutes and dashboards show numbers from an hour ago"},
   {"t": "Reporting and cache", "s": "reads replicas and refreshes a cache", "f": "fails here: the cache is refreshed from a lagging replica and stores stale data"},
  ]),
  'caption': "The five hops a write takes through a replicated MySQL setup.",
  'steps': steps(
   ("Application", "decides which reads can tolerate a replica and which cannot", "an INSERT on the primary, a SELECT on a replica", "the page that shows the order the user just placed reads a replica and shows the previous state"),
   ("Primary", "runs the transaction, enforces the unique indexes, writes the binlog entry", "committed rows and a binlog position", "a transaction that calls a payment API stays open for three seconds, holding row locks that block other checkouts"),
   ("Binary log", "serialises every committed change for the replicas to replay", "ordered events at a known position", "a nightly backfill writes a million rows, the binlog grows, and the disk fills before the job ends"),
   ("Replicas", "apply the log in order and serve reads when asked", "replicated data plus a lag figure", "a long query on a replica blocks its replay thread, so lag grows from one slow SELECT nobody attributed"),
   ("Reporting and cache", "reads replicas for dashboards and fills caches", "charts, and cached values other code trusts", "the cache is refreshed from a replica that is five minutes behind, so a price change is invisible for another five"),
  ),
 },
}}

COMPANY = [
 {'title': 'A checkout on a primary with two read replicas',
  'context': 'A marketplace runs MySQL 8.0 on one primary and two replicas: about 900 orders an hour at peak, 40,000 product page reads a minute, and a reporting job that runs every fifteen minutes. The app is a monolith, the ORM is Prisma, and the incidents are a mix of one bad query, one long transaction and one replica that was quietly behind for an hour.',
  'flow': [
   {'step': 'Writes and read-your-writes go to the primary; lists, catalogue pages and reports go to a replica, and the split is explicit in the data layer.',
    'code': '''// db.ts: two pools, and the caller has to choose
export const primary = mysql.createPool({ host: "db-primary", connectionLimit: 20 });
export const replica = mysql.createPool({ host: "db-replica-1", connectionLimit: 20 });

// after a write, read from the primary
await primary.query("UPDATE orders SET status='paid' WHERE id=?", [id]);
const order = (await primary.query("SELECT * FROM orders WHERE id=?", [id]))[0];''',
    'lang': 'js'},
   {'step': 'The order insert and the inventory decrement share one short transaction, with the unique index doing the duplicate work.',
    'code': '''START TRANSACTION;
INSERT INTO orders (account_id, cart_id, status, total)
VALUES (?, ?, 'created', ?);
UPDATE inventory SET available = available - ?
WHERE sku = ? AND available >= ?;
COMMIT;
-- unique index on (account_id, cart_id) makes a retry a duplicate key error, not a second order''',
    'lang': 'sql'},
   {'step': 'Every list endpoint is backed by a composite index that matches its filter and sort, and the index list is reviewed with the query list.',
    'code': '''ALTER TABLE orders
  ADD INDEX idx_acct_status_created (account_id, status, created_at),
  ALGORITHM=INPLACE, LOCK=NONE;

EXPLAIN SELECT id, status, total, created_at FROM orders
WHERE account_id = ? AND status = 'paid' ORDER BY created_at DESC LIMIT 20;
-- type=ref, rows=20, Extra=Using index''',
    'lang': 'sql'},
   {'step': 'The reporting job reads a replica, and the app checks the lag before trusting a fresh number.',
    'code': '''SHOW REPLICA STATUS\\G   -- Seconds_Behind_Source: 3
-- if lag > 60s, the dashboard shows the last cached value with its timestamp
-- instead of a number that is quietly wrong''',
    'lang': 'sql'},
   {'step': 'Schema changes go out with an explicit algorithm, and anything that rewrites rows goes through a copy tool with a load ceiling.',
    'code': '''ALTER TABLE orders ADD INDEX idx_courier (courier_id), ALGORITHM=INPLACE, LOCK=NONE;
-- for a rewrite:
gh-ost --host=db-primary --database=shop --table=orders \\
  --alter="MODIFY notes VARCHAR(2000)" --max-load='Threads_running=40' --execute''',
    'lang': 'bash'}],
  'failures': [
   {'what': 'Customers seeing "pending" for an order they had just paid, for about forty minutes one evening',
    'why': 'The confirmation page read from a replica while a bulk price update held the replica\'s SQL thread behind, so lag grew to six minutes. The read-your-writes rule existed in a document nobody had applied to that page.',
    'fix': 'Route the confirmation and anything the user just changed to the primary, and alert when Seconds_Behind_Source passes 30 seconds rather than when a customer complains. The replica is still used for the catalogue, where six minutes does not matter.'},
   {'what': 'Checkout latency at 4 seconds, with the database CPU at 30 percent',
    'why': 'A transaction opened, updated the order row, then called the payment provider and waited three seconds before committing. Every other checkout touching that row waited behind the lock, and connection pool exhaustion did the rest.',
    'fix': 'Commit the order as created before calling the provider, then record the result in a second short transaction. Add a lock wait alert from sys.innodb_lock_waits, because CPU and query time both looked healthy while the queue grew.'},
   {'what': 'A deploy that took the site down for nine minutes while adding one column',
    'why': 'The ALTER on a 12 million row table was a COPY operation, and a long running analytics query held the metadata lock so every subsequent query queued behind the deploy.',
    'fix': 'State ALGORITHM=INSTANT or INPLACE and LOCK=NONE so the statement fails instead of locking, run the change through gh-ost when a rewrite is unavoidable, and kill long queries before a DDL window rather than during it.'}],
  'question': 'Which of these three would your monitoring have caught first, and which would a customer have reported?'},
 {'title': 'A reporting replica that fell an hour behind',
  'context': 'A subscription business runs nightly analytics on a MySQL replica: 60GB of data, a handful of aggregate queries over the orders and events tables, and a BI tool that non-technical staff use all day. The primary is healthy. The replica is the thing that keeps going wrong, because it is the only place where a badly written query meets a large table.',
  'flow': [
   {'step': 'The replica is dedicated: no application writes, one read-only user for BI, and a separate user for the nightly job with a resource group limit.',
    'code': '''CREATE USER 'bi'@'%' IDENTIFIED BY '...';
GRANT SELECT ON shop.* TO 'bi'@'%';
SET GLOBAL read_only = ON;

CREATE RESOURCE GROUP bi_group TYPE = USER VCPU = 2 THREAD_PRIORITY = 10;
ALTER USER 'bi'@'%' RESOURCE GROUP bi_group;''',
    'lang': 'sql'},
   {'step': 'The nightly job was rewritten to use covering indexes and to filter before aggregating, instead of aggregating the whole table.',
    'code': '''-- before: 14 minutes, and the replica stopped applying the binlog while it ran
SELECT DATE(created_at) d, COUNT(*) FROM orders GROUP BY d;

-- after: 40 seconds, answered from the index
ALTER TABLE orders ADD INDEX idx_created_status (created_at, status);
SELECT DATE(created_at) d, COUNT(*) FROM orders
WHERE created_at >= CURDATE() - INTERVAL 90 DAY
GROUP BY d;''',
    'lang': 'sql'},
   {'step': 'Long queries are killed by policy, not by hand, so a stray query cannot hold replication for an hour.',
    'code': '''SET GLOBAL max_execution_time = 30000;   -- 30s for SELECTs on this replica
-- and an alert on replication lag, not on query duration alone''',
    'lang': 'sql'},
   {'step': 'Lag is monitored as a first class signal, with the query that caused it recorded.',
    'code': '''SHOW REPLICA STATUS\\G
-- Seconds_Behind_Source: 3612
SELECT id, user, time, LEFT(info, 80) FROM information_schema.processlist
WHERE command = 'Query' AND time > 60 ORDER BY time DESC LIMIT 5;''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Dashboards showing yesterday\'s numbers all morning, twice in one week',
    'why': 'The nightly aggregation ran without a WHERE clause on a 200 million row table. On the replica, a long SELECT blocks the SQL thread from applying the binlog, so lag grew to an hour and every dashboard read stale data.',
    'fix': 'Bound the query with a date range, add the covering index it needs, and set max_execution_time so no single query can hold replication that long. Lag alerts now fire before a user notices.'},
   {'what': 'The replica disk filling overnight',
    'why': 'A backfill on the primary wrote 30GB of changes, the binlog retention was set to seven days, and the replica could not keep up, so the relay logs accumulated and filled the volume.',
    'fix': 'Cap binlog expiry in hours rather than days for a busy primary, monitor relay log size, and run large backfills in batches with a pause so replication can keep up.'},
   {'what': 'A BI user locking the replica with one query',
    'why': 'The tool let anyone run an arbitrary query with no timeout, so a self join without a WHERE clause ran for twenty minutes and stopped replication for the whole time it held its read view.',
    'fix': 'Put the BI user in a resource group with a CPU limit, set max_execution_time globally on the replica, and give the tool a query timeout. The replica exists to protect the primary, not to be sacrificed to it.'}],
  'question': 'If your reporting replica stopped applying changes for an hour, what would tell you, and what would your users see?'}]

PROJECTS = [
 {'title': 'A slow query, fixed with evidence',
  'brief': 'Take one real slow query, prove what is slow with EXPLAIN and EXPLAIN ANALYZE, change one thing, and show the before and after with numbers. Then explain why the fix works in terms of the B+tree, not in terms of "adding an index".',
  'time': '3 hours',
  'stack': 'MySQL 8 in Docker, the sample employees or sakila database, or your own app',
  'steps': [
   {'text': 'Load a dataset big enough to be honest, at least a few hundred thousand rows, and record the baseline with the real query.',
    'code': '''SELECT COUNT(*) FROM orders;   -- 1,284,003
EXPLAIN ANALYZE SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid' ORDER BY created_at DESC LIMIT 20;
-- actual time=1203.4..1203.5 rows=20 loops=1''',
    'lang': 'sql'},
   {'text': 'Change one thing: the composite index, in the order the query uses the columns.',
    'code': '''ALTER TABLE orders ADD INDEX idx_cust_status_created (customer_id, status, created_at),
  ALGORITHM=INPLACE, LOCK=NONE;''',
    'lang': 'sql'},
   {'text': 'Re-run the identical statement and diff the plan, including the Extra column and the actual rows read.',
    'code': '''EXPLAIN ANALYZE SELECT id, status, created_at FROM orders
WHERE customer_id = 42 AND status = 'paid' ORDER BY created_at DESC LIMIT 20;
-- actual time=0.06..0.08 rows=20 loops=1
-- Extra=Using index (was Using where; Using filesort)''',
    'lang': 'sql'},
   {'text': 'Write the one page explanation: why the sort disappeared, and what would have to change for the index to stop helping.',
    'code': '''# before: 8421 rows read, filesort over 8421, 1.2s
# after:  20 rows read, no sort, 8ms
# the index is (equality, equality, sort); a query without customer_id cannot use it''',
    'lang': 'bash'}],
  'done': ['A before and after plan quoted in full, with actual row counts',
           'One change, justified by the index order rather than by trial and error',
           'A written explanation of the leftmost prefix limit on the new index',
           'A note on the write cost of the index and which old index it replaced'],
  'learn': 'You will be able to read a plan and defend a change with numbers, which is the single most useful database skill in an interview.'},
 {'title': 'A deadlock you can reproduce and fix',
  'brief': 'Build a small table, write two scripts that update the same rows in opposite orders, and make them deadlock on demand. Then fix it twice: consistent lock ordering, and a transaction retry that survives error 1213.',
  'time': '3 hours',
  'stack': 'MySQL 8, two connections (two terminals or two pooled connections), Node or Python',
  'steps': [
   {'text': 'Create the table and the two transactions, each holding one row and waiting for the other.',
    'code': '''CREATE TABLE accounts (id INT PRIMARY KEY, balance DECIMAL(12,2)) ENGINE=InnoDB;
INSERT INTO accounts VALUES (1, 1000), (2, 1000);

-- session A
BEGIN; UPDATE accounts SET balance = balance - 10 WHERE id = 1;
-- session B
BEGIN; UPDATE accounts SET balance = balance - 10 WHERE id = 2;
-- session A
UPDATE accounts SET balance = balance - 10 WHERE id = 2;   -- waits
-- session B
UPDATE accounts SET balance = balance - 10 WHERE id = 1;   -- ERROR 1213''',
    'lang': 'sql'},
   {'text': 'Read the deadlock report so you can name the two transactions and their statements.',
    'code': '''SHOW ENGINE INNODB STATUS\\G
-- LATEST DETECTED DEADLOCK
-- TRANSACTION (1) HOLDS accounts id=1, WAITING for id=2
-- TRANSACTION (2) HOLDS accounts id=2, WAITING for id=1''',
    'lang': 'sql'},
   {'text': 'Fix it by sorting the ids before locking, so every transaction takes locks in the same order.',
    'code': '''const ids = accountIds.slice().sort((a, b) => a - b);
await conn.beginTransaction();
for (const id of ids) {
  await conn.query("SELECT id FROM accounts WHERE id = ? FOR UPDATE", [id]);
}
for (const id of ids) {
  await conn.query("UPDATE accounts SET balance = balance - ? WHERE id = ?", [10, id]);
}
await conn.commit();''',
    'lang': 'js'},
   {'text': 'Add the retry wrapper and prove it works by running the original, unsorted version under load.',
    'code': '''for (let i = 0; i < 5; i++) {
  try { await runTransaction(); break; }
  catch (e) {
    if (e.errno !== 1213 && e.errno !== 1205) throw e;
    await new Promise(r => setTimeout(r, 25 * 2 ** i));
  }
}
SHOW GLOBAL STATUS LIKE 'Innodb_deadlocks';''',
    'lang': 'sql'}],
  'done': ['A deadlock reproduced on demand, with the 1213 error captured',
           'The deadlock report read and explained in your own words',
           'A consistent lock order that makes the deadlock impossible',
           'A retry that wraps the whole transaction, proven under concurrent load'],
  'learn': 'You will know what a deadlock actually is, that InnoDB resolves it for you, and that the correct response is at the transaction boundary rather than the statement.'},
 {'title': 'A schema change on a live table',
  'brief': 'Take a table with a few million rows, put a load generator on it, and run three changes: an instant column add, an online index build, and a column type change through a copy tool. Measure what each one does to latency.',
  'time': '5 hours',
  'stack': 'MySQL 8, sysbench or a small load generator, gh-ost in Docker',
  'steps': [
   {'text': 'Seed a few million rows and start a write load, so every change has something to interfere with.',
    'code': '''INSERT INTO orders (customer_id, status, total, created_at)
SELECT FLOOR(RAND()*10000), ELT(1+FLOOR(RAND()*4),'pending','paid','shipped','cancelled'),
       ROUND(RAND()*5000,2), NOW() - INTERVAL FLOOR(RAND()*365) DAY
FROM information_schema.columns a, information_schema.columns b LIMIT 3000000;''',
    'lang': 'sql'},
   {'text': 'Add a nullable column with the instant algorithm and watch the response time stay flat.',
    'code': '''ALTER TABLE orders ADD COLUMN courier_id BIGINT UNSIGNED NULL, ALGORITHM=INSTANT;
-- Query OK, 0 rows affected (0.02 sec)   -- metadata only''',
    'lang': 'sql'},
   {'text': 'Build an index in place with LOCK=NONE and record the latency during the build.',
    'code': '''ALTER TABLE orders ADD INDEX idx_status_created (status, created_at),
  ALGORITHM=INPLACE, LOCK=NONE;
-- p99 during the build: 41ms (from 12ms); no errors''',
    'lang': 'sql'},
   {'text': 'Run the column type change through gh-ost with a load ceiling, and watch it throttle instead of blocking.',
    'code': '''gh-ost --host=127.0.0.1 --database=shop --table=orders \\
  --alter="MODIFY notes VARCHAR(2000)" \\
  --max-load='Threads_running=30' --critical-load='Threads_running=60' \\
  --chunk-size=1000 --execute''',
    'lang': 'bash'},
   {'text': 'Write down the numbers and the rule you will follow next time.',
    'code': '''# instant add column:   0.02s, no latency change
# inplace index build:  38s, p99 12ms -> 41ms
# copy tool:            14 min, p99 12ms -> 55ms, throttled twice
# rule: instant first, inplace second, copy tool only when rows change''',
    'lang': 'bash'}],
  'done': ['Three schema changes measured under load, with p99 before and during',
           'A gh-ost run that throttled on Threads_running instead of hurting the site',
           'A one line rule for which algorithm to reach for',
           'A rollback plan written before the change was run'],
  'learn': 'You will know what each ALTER does to a live table, which is the difference between a five second deploy and a maintenance window.'}]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "system design",
 "debugging", "debugging", "system design", "fundamentals", "practical"]
