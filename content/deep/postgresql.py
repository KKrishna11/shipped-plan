# -*- coding: utf-8 -*-
"""Deep page: PostgreSQL (the SQL page)."""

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
  {'name': 'Schema, types and constraints: the rules live in the database',
   'body': 'A table is a set of columns with types and constraints, and the constraints are the part people skip. NOT NULL, UNIQUE, FOREIGN KEY and CHECK are guarantees: they hold even when a second service, a migration script or a human with psql writes to the table. Use timestamptz, numeric for money, and text over varchar unless a length is a real business rule.',
   'code': 'CREATE TABLE orders (\n  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n  customer_id  bigint NOT NULL REFERENCES customers(id),\n  status       text NOT NULL CHECK (status IN (\'pending\', \'paid\', \'shipped\', \'cancelled\')),\n  total        numeric(12, 2) NOT NULL CHECK (total >= 0),\n  currency     char(3) NOT NULL DEFAULT \'INR\',\n  created_at   timestamptz NOT NULL DEFAULT now(),\n  paid_at      timestamptz\n);\n\n-- the constraint that stops the double charge\nCREATE UNIQUE INDEX orders_idem_key ON orders (idempotency_key) WHERE idempotency_key IS NOT NULL;'},
  {'name': 'SELECT and joins: say what you need, not how to get it',
   'body': 'A join combines rows from two tables on a condition. INNER JOIN keeps matches, LEFT JOIN keeps every row on the left with nulls where nothing matched. Aggregate with GROUP BY and filter groups with HAVING, not WHERE. A subquery in the select list runs per row; a join or a lateral is usually what you meant.',
   'code': '-- customers and their last paid order, including customers with none\nSELECT c.id, c.name, o.total, o.paid_at\nFROM customers c\nLEFT JOIN LATERAL (\n  SELECT total, paid_at FROM orders\n  WHERE customer_id = c.id AND status = \'paid\'\n  ORDER BY paid_at DESC LIMIT 1\n) o ON true;\n\n-- revenue per day, only days with more than ten orders\nSELECT date_trunc(\'day\', paid_at) AS day, count(*) AS orders, sum(total) AS revenue\nFROM orders\nWHERE status = \'paid\'\nGROUP BY 1\nHAVING count(*) > 10\nORDER BY 1 DESC;'},
  {'name': 'Indexes: a B-tree, an order, and a cost you pay on writes',
   'body': 'An index is a sorted structure that lets the planner find rows without reading the table. A B-tree index on one column helps equality and range filters on that column. A composite index on (a, b) helps queries that filter by a, or by a and b, but not by b alone: the order matters. Every index makes writes slower and takes space, so index what the queries need, not every column.',
   'code': '-- the query\nSELECT id, total FROM orders WHERE customer_id = 42 AND status = \'paid\' ORDER BY created_at DESC LIMIT 20;\n\n-- the index that serves it: equality columns first, then the sort\nCREATE INDEX orders_customer_status_created_idx\n  ON orders (customer_id, status, created_at DESC);\n\n-- partial index: only the rows this query can ever see\nCREATE INDEX orders_unpaid_idx ON orders (created_at) WHERE status = \'pending\';'},
  {'name': 'EXPLAIN ANALYZE: the plan is the diagnosis',
   'body': 'EXPLAIN shows the plan the planner chose; EXPLAIN ANALYZE runs the query and shows actual times and row counts. Read it inside out: the innermost node runs first. The two numbers that matter are the estimated rows versus the actual rows, because a large mismatch means stale statistics and a bad plan, and the node with the biggest actual time is where the work is.',
   'code': 'EXPLAIN (ANALYZE, BUFFERS)\nSELECT id FROM orders WHERE customer_id = 42 AND status = \'paid\';\n\n-- Seq Scan on orders  (cost=0.00..21450.00 rows=1 width=8)\n--                     (actual time=180.2..180.2 rows=8421 loops=1)\n--   Filter: ((customer_id = 42) AND (status = \'paid\'))\n--   Rows Removed by Filter: 991579\n-- Planning Time: 0.3 ms   Execution Time: 180.4 ms\n\n-- rows 1 vs actual 8421: the estimate is wrong and the plan is a scan\nANALYZE orders;                    -- refresh statistics first\n-- then add the index the predicate needs, and re-run'},
  {'name': 'Transactions and isolation: the lost update',
   'body': 'A transaction groups statements into all-or-nothing. PostgreSQL defaults to READ COMMITTED, which means each statement sees a snapshot from when it started: two concurrent transactions can both read a balance, both subtract, and one write is lost. The fixes are an explicit row lock (SELECT FOR UPDATE), a version column with a WHERE check, or a serializable transaction with retry.',
   'code': 'BEGIN;\n-- the wrong way: read, compute in the app, write\nSELECT balance FROM accounts WHERE id = 1;      -- 1000\nUPDATE accounts SET balance = 900 WHERE id = 1; -- another txn also wrote 900\nCOMMIT;\n\n-- the fix: lock the row for the duration\nBEGIN;\nSELECT balance FROM accounts WHERE id = 1 FOR UPDATE;\nUPDATE accounts SET balance = balance - 100 WHERE id = 1;\nCOMMIT;\n\n-- or optimistic, with a version column\nUPDATE accounts SET balance = 900, version = version + 1\nWHERE id = 1 AND version = 7;      -- 0 rows updated means someone beat you: retry'},
  {'name': 'Migrations and locks: change the schema while it is serving',
   'body': 'A migration is a schema change applied to a live database, and the danger is locks. Adding a column with a default rewrites the table on older versions; creating an index without CONCURRENTLY blocks writes; changing a column type rewrites everything. The safe pattern is expand and contract: add nullable, backfill in batches, then add the constraint.',
   'code': '-- safe: nullable column, no rewrite\nALTER TABLE orders ADD COLUMN courier_id bigint;\n\n-- safe: index without blocking writes (cannot run inside a transaction)\nCREATE INDEX CONCURRENTLY orders_courier_idx ON orders (courier_id);\n\n-- backfill in batches from the application, not one UPDATE of a million rows\nUPDATE orders SET courier_id = 7 WHERE id BETWEEN 1 AND 5000 AND courier_id IS NULL;\n\n-- only then enforce\nALTER TABLE orders ALTER COLUMN courier_id SET NOT NULL;'},
  {'name': 'Window functions: the report queries people write in code',
   'body': 'A window function computes across a set of rows related to the current row without collapsing them. `row_number` numbers rows, `lag` looks back, `sum(...) OVER (...)` gives a running total. They replace the loop-in-the-application that fetches everything and computes in JavaScript, and they are the difference between one query and a thousand.',
   'code': '-- each customer\'s orders ranked by value, plus a running total\nSELECT customer_id, id, total,\n       row_number() OVER (PARTITION BY customer_id ORDER BY total DESC) AS rank_in_customer,\n       sum(total) OVER (PARTITION BY customer_id ORDER BY created_at) AS running_total,\n       lag(total)  OVER (PARTITION BY customer_id ORDER BY created_at) AS previous_total\nFROM orders\nWHERE status = \'paid\';\n\n-- the top order per customer, without a self-join\nWITH ranked AS (\n  SELECT *, row_number() OVER (PARTITION BY customer_id ORDER BY total DESC) rn\n  FROM orders WHERE status = \'paid\'\n)\nSELECT * FROM ranked WHERE rn = 1;'},
  {'name': 'From the application: N+1, pooling and pagination',
   'body': 'Most slow pages are not slow SQL: they are a hundred fast queries. An ORM that loads a list and then fetches a relation per row is the N+1 problem, and the fix is a join, a prefetch or a batched IN. Connections are expensive, so use a pool sized to the database, not to your traffic, and paginate with keyset rather than OFFSET once the table is large.',
   'code': '-- N+1: one query for orders, then one per order for the customer\nSELECT * FROM orders WHERE customer_id = 42 LIMIT 20;   -- then 20 more queries\n\n-- one query instead\nSELECT o.*, c.name FROM orders o JOIN customers c ON c.id = o.customer_id\nWHERE o.customer_id = 42 ORDER BY o.created_at DESC LIMIT 20;\n\n-- keyset pagination: stable and fast at page 500\nSELECT id, created_at FROM orders\nWHERE customer_id = 42 AND (created_at, id) < ($1, $2)\nORDER BY created_at DESC, id DESC LIMIT 20;\n\n-- OFFSET 10000 still reads 10020 rows to throw 10000 away'}],
 'worked': [
  {'title': 'A 900ms page, diagnosed rather than guessed',
   'problem': 'The order history page takes 900ms for customers with a few hundred orders. The team has already added an index on customer_id and it did not help.',
   'steps': [
    {'text': 'Run the query with EXPLAIN ANALYZE, with the parameters the application actually uses.',
     'code': 'EXPLAIN (ANALYZE, BUFFERS) SELECT id, total, created_at FROM orders\nWHERE customer_id = 42 AND status = \'paid\' ORDER BY created_at DESC LIMIT 20;'},
    {'text': 'Read the plan: a sequential scan with a filter, 991,579 rows removed, estimated 1 row versus 8,421 actual.',
     'code': '-- Seq Scan  (actual time=180.2..180.2 rows=8421)\n-- Rows Removed by Filter: 991579'},
    {'text': 'Add the composite index in the order the query needs: equality columns first, then the sort column.',
     'code': 'CREATE INDEX CONCURRENTLY orders_customer_status_created_idx\n  ON orders (customer_id, status, created_at DESC);'},
    {'text': 'Re-run the same EXPLAIN: an index scan, 20 rows, no sort step.',
     'code': '-- Index Scan using orders_customer_status_created_idx (actual time=0.05..0.31 rows=20)\n-- Execution Time: 0.4 ms  (was 180 ms; page 900ms -> 40ms)'},
    {'text': 'Refresh statistics and check that the estimate matches reality, so the plan stays right as data grows.',
     'code': 'ANALYZE orders;   -- estimated rows now track actual'}],
   'final': 'A plan read rather than an index guessed, and the difference between estimated and actual rows used as the clue.'},
  {'title': 'The double charge, fixed at the database',
   'problem': 'Two requests for the same order arrive at once, both read the balance, both write, and the customer is charged once but the ledger shows two debits. It happens once in a few thousand orders and nobody can reproduce it.',
   'steps': [
    {'text': 'Reproduce it deliberately: two psql sessions, both begin, both read, both write.',
     'code': '-- session 1                     -- session 2\nBEGIN;                            BEGIN;\nSELECT balance ...;  -- 1000       SELECT balance ...;  -- 1000\nUPDATE ... SET balance = 900;      UPDATE ... SET balance = 900;\nCOMMIT;                            COMMIT;   -- one update lost'},
    {'text': 'Take an explicit row lock so the second transaction waits instead of reading stale data.',
     'code': 'SELECT balance FROM accounts WHERE id = 1 FOR UPDATE;'},
    {'text': 'Where a lock is too coarse, use optimistic concurrency with a version column and retry on zero rows updated.',
     'code': 'UPDATE accounts SET balance = balance - 100, version = version + 1\nWHERE id = 1 AND version = 7;   -- 0 rows -> retry the whole operation'},
    {'text': 'Add the idempotency constraint that makes the double request impossible in the first place.',
     'code': 'CREATE UNIQUE INDEX orders_idem_key ON orders (idempotency_key);'},
    {'text': 'Prove it: run the same two-session test and show the second waiting, then a single debit.',
     'code': '-- session 2 blocks until session 1 commits, then updates the new balance'}],
   'final': 'A race understood, two correct patterns for it, and a constraint that makes the duplicate request fail loudly instead of silently.'},
  {'title': 'A migration on a table that is being written to',
   'problem': 'Orders is the busiest table in the system. You need a courier_id column, an index on it, and it must be NOT NULL. A naive migration locks the table for four minutes during peak traffic.',
   'steps': [
    {'text': 'Add the column as nullable, which is a metadata change and does not rewrite the table.',
     'code': 'ALTER TABLE orders ADD COLUMN courier_id bigint;'},
    {'text': 'Create the index concurrently, outside a transaction, so writes continue.',
     'code': 'CREATE INDEX CONCURRENTLY orders_courier_idx ON orders (courier_id);'},
    {'text': 'Backfill in batches from a script, so no single statement holds locks for long.',
     'code': 'UPDATE orders SET courier_id = 7\nWHERE id BETWEEN 1 AND 5000 AND courier_id IS NULL;   -- repeat'},
    {'text': 'Add the NOT NULL constraint only after the backfill, with a validation step that does not block writes.',
     'code': 'ALTER TABLE orders ADD CONSTRAINT orders_courier_not_null CHECK (courier_id IS NOT NULL) NOT VALID;\nALTER TABLE orders VALIDATE CONSTRAINT orders_courier_not_null;'},
    {'text': 'Watch lock waits during the whole migration, and have the reverse migration written before you start.',
     'code': 'SELECT pid, wait_event_type, query FROM pg_stat_activity WHERE wait_event_type = \'Lock\';'}],
   'final': 'A schema change with no maintenance window, a reverse path, and evidence from pg_stat_activity that nothing waited on a lock.'},
  {'title': 'Pagination that does not get slower every page',
   'problem': 'An admin list uses LIMIT 20 OFFSET n. Page 1 takes 8ms, page 500 takes 2.4 seconds, and the count query takes longer than the list.',
   'steps': [
    {'text': 'Confirm the cause with EXPLAIN: the offset rows are read and discarded.',
     'code': 'EXPLAIN ANALYZE SELECT * FROM orders ORDER BY created_at DESC LIMIT 20 OFFSET 10000;\n-- rows=10020 actual, 10000 discarded'},
    {'text': 'Switch to keyset pagination: remember the last row and ask for rows after it.',
     'code': 'SELECT id, created_at FROM orders\nWHERE (created_at, id) < ($1, $2)\nORDER BY created_at DESC, id DESC LIMIT 20;'},
    {'text': 'Index the sort so the database can walk the index instead of sorting.',
     'code': 'CREATE INDEX CONCURRENTLY orders_created_id_idx ON orders (created_at DESC, id DESC);'},
    {'text': 'Drop the exact count from the UI, or compute it approximately, because COUNT(*) over a large filtered set is its own full scan.',
     'code': '-- instead of count(*): "showing 20 of about 1.2M" from pg_class.reltuples'},
    {'text': 'Measure every page depth with the new query.',
     'code': '-- page 1: 3ms, page 500: 4ms, page 50000: 4ms'}],
   'final': 'Pagination whose cost does not grow with depth, an index that supports it, and a count that no longer scans the table.'}],
 'mistakes': [
  {'title': 'SELECT * in application queries',
   'wrong': 'SELECT * FROM orders WHERE customer_id = 42;',
   'right': 'SELECT id, total, created_at FROM orders WHERE customer_id = 42;',
   'why': 'SELECT * reads columns you do not use, transfers them over the wire, and breaks silently when someone adds a large column or reorders the table. It also prevents index-only scans, where the database answers from the index without touching the table. You find it as a query that got slower after an unrelated migration. Name the columns in application queries, and treat SELECT * as a tool for the psql prompt.'},
  {'title': 'OFFSET pagination on a large table',
   'wrong': 'SELECT * FROM orders ORDER BY created_at DESC LIMIT 20 OFFSET 10000;',
   'right': 'WHERE (created_at, id) < ($1, $2) ORDER BY created_at DESC, id DESC LIMIT 20',
   'why': 'OFFSET means the database produces the skipped rows and throws them away, so cost grows with page depth and the last pages are the slowest. It is also unstable: a row inserted while a user pages shifts everything by one. You find it as a list that gets slower the deeper you scroll. Keyset pagination fixes both, at the cost of not being able to jump to an arbitrary page number.'},
  {'title': 'Leaving transactions open while the application thinks',
   'wrong': "BEGIN;\nSELECT * FROM orders WHERE id = 42 FOR UPDATE;\n-- then a 3 second call to the payment provider, holding the row lock\nUPDATE orders SET status = 'paid' WHERE id = 42;\nCOMMIT;",
   'right': "UPDATE orders SET status = 'paying'\nWHERE id = 42 AND status = 'pending'\nRETURNING id;\nCOMMIT;                                  -- lock released before the network call\n-- call the payment provider here\nUPDATE orders SET status = 'paid' WHERE id = 42;",
   'why': 'An open transaction holds locks and pins an old snapshot, which blocks vacuum and makes every other write to those rows wait. You find it as `idle in transaction` connections in pg_stat_activity and as lock waits that appear out of nowhere at peak. Keep the transaction to the statements that must be atomic, and never do network I/O inside one.'},
  {'title': 'Missing or misordered composite indexes',
   'wrong': 'CREATE INDEX ON orders (status, customer_id);   -- query filters customer_id first',
   'right': 'CREATE INDEX ON orders (customer_id, status, created_at DESC);',
   'why': 'A composite index can only be used from its leading column, so an index on (status, customer_id) cannot serve a query that filters by customer_id alone. You find it as an index that exists, is large, and never appears in any plan. Order the columns by how the queries filter: equality columns first, then the range or sort column, and check with EXPLAIN that the index is actually used.'},
  {'title': 'Money in floating point and timestamps without a timezone',
   'wrong': 'total double precision, created_at timestamp',
   'right': 'total numeric(12,2), created_at timestamptz',
   'why': 'A float cannot represent 0.10 exactly, so sums drift and a ledger stops reconciling after enough rows. A timestamp without a timezone silently means "whatever the server thought", so a deploy to another region shifts every stored time by hours. You find the first as a one-paisa discrepancy that grows, the second as reports that disagree between environments. Use numeric for money and timestamptz for every instant.'}],
 'interview': [
  {'q': 'What does an index do, and what does it cost?',
   'a': 'It is a sorted structure that lets the planner find rows without scanning the table, which turns a linear cost into a logarithmic one for equality and range filters. It costs space and makes every insert, update and delete slower, because the index must be maintained. So I index what the queries filter and sort by, and drop indexes nothing uses.'},
  {'q': 'How do you read EXPLAIN ANALYZE?',
   'a': 'Inside out: the innermost node runs first. I look for the node with the largest actual time, and for the gap between estimated and actual rows, because a big mismatch means stale statistics or a bad plan. BUFFERS tells me whether it is reading from cache or disk.'},
  {'q': 'What is a composite index and how do you order the columns?',
   'a': 'An index on several columns, usable from its leading column. Equality predicates first, then the column used for range or ordering. A query filtering on the second column alone cannot use it, which is why the order is the design decision, not an afterthought.'},
  {'q': 'What isolation level does PostgreSQL default to, and what can go wrong?',
   'a': 'READ COMMITTED, where each statement sees a snapshot as of its start. Two concurrent read-then-write transactions can lose an update. The fixes are SELECT FOR UPDATE to lock the row, optimistic concurrency with a version column, or SERIALIZABLE with retry on serialization failure.'},
  {'q': 'What is the difference between a unique constraint and a unique index?',
   'a': 'A unique constraint is the rule; the index is how it is enforced. In PostgreSQL a unique constraint creates a unique index, and a partial unique index can express rules a constraint cannot, like "unique per customer where status is active".'},
  {'q': 'How do you make a schema change on a busy table?',
   'a': 'Expand and contract: add nullable columns, create indexes CONCURRENTLY, backfill in batches, add constraints as NOT VALID then VALIDATE, and only then remove the old column. I check pg_stat_activity for lock waits during the migration and write the reverse migration first.'},
  {'q': 'What is the N+1 problem and how do you fix it?',
   'a': 'One query for a list and then one per row for a relation, so a page issues a hundred queries. The fix is a join, a prefetch or a batched IN, done in the data layer rather than in a loop. I look for it whenever a page is slow but every individual query is fast.'},
  {'q': 'Why is keyset pagination better than OFFSET?',
   'a': 'OFFSET reads and discards every skipped row, so cost grows with page depth, and it is unstable when rows are inserted mid-scroll. Keyset asks for rows after a known position, which is constant cost with the right index and stable across writes. The trade is no arbitrary page numbers.'},
  {'q': 'When would you use a window function instead of doing the work in code?',
   'a': 'Whenever I need a ranking, a running total or a previous value alongside the row: the database does it in one pass with an index, while the application fetches everything and loops. It also keeps the data where the filtering happens, so the result is consistent.'},
  {'q': 'How do you decide between PostgreSQL and a document store?',
   'a': 'By the shape of the queries and the need for consistency. If the data has relationships, needs transactions across entities, and the reports are aggregate queries, relational wins and JSONB covers the flexible parts. A document store wins when the unit of access is always one whole document and the schema genuinely varies per record.'}],
 'practice': [
  {'task': 'Take a slow query, read its plan, add the index the plan asks for, and show the before and after plans.',
   'good': 'The plan quoted with actual times, the estimated versus actual row counts, the index justified by the predicate, and the new plan showing an index scan. A good answer says what it tried that did not work.'},
  {'task': 'Reproduce a lost update in two psql sessions, then fix it with a row lock and with optimistic concurrency.',
   'good': 'The two-session transcript showing the lost write, then both fixes with their trade-offs. A good answer says when it would choose each and what it does on a version mismatch.'},
  {'task': 'Convert an OFFSET-paginated list to keyset pagination and measure the first, middle and last page.',
   'good': 'Constant time across page depths, the supporting index, and a note on what the UI loses. A good answer also replaces the exact count with something that does not scan the table.'}],
 'next': [
  ('PostgreSQL documentation, the tutorial', 'https://www.postgresql.org/docs/current/tutorial.html'),
  ('Use the Index, Luke (indexing explained)', 'https://use-the-index-luke.com/'),
  ('PostgreSQL, EXPLAIN', 'https://www.postgresql.org/docs/current/using-explain.html'),
  ('PostgreSQL, transaction isolation', 'https://www.postgresql.org/docs/current/transaction-iso.html'),
 ],
}

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "Primary keys: identity, UUID, and what the key is for",
  "body": "A primary key is the column that identifies a row, and it is also an index, so its size and its insert pattern are performance decisions. A surrogate key, an identity column or a sequence, is small and always increases, so new rows land at the right edge of the index and stay in cache. A natural key, an invoice number, a username, is meaningful but changes and is wider, which is why it usually gets a UNIQUE constraint beside a surrogate key rather than becoming one. A random UUID is unique without asking the database, which is what distributed writers want, but random values scatter inserts across the whole index. A time-ordered UUID gives you both.",
  "code": r'''CREATE TABLE customers (
  id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL
);

INSERT INTO customers (name) VALUES ('Asha');

-- surrogate key generated by the database, natural key kept as a constraint
CREATE TABLE invoices (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  number      text NOT NULL UNIQUE,
  customer_id bigint NOT NULL REFERENCES customers(id),
  issued_on   date NOT NULL
);

INSERT INTO invoices (number, customer_id, issued_on)
VALUES ('INV-1001', 1, '2026-12-28')
RETURNING id, number;

-- a UUID key: unique across services without a round trip to the database
CREATE TABLE events (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  kind       text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);'''},
 {"name": "NULL is not a value: three-valued logic",
  "body": "NULL means unknown, so every comparison with it returns unknown rather than true or false, and WHERE keeps only rows that are true. That is why email <> 'a@example.com' silently drops the rows where email is NULL, why NOT IN with a NULL anywhere in the list returns no rows at all, and why count(email) counts only non-null values while count(*) counts rows. Test with IS NULL and IS NOT NULL, compare with IS DISTINCT FROM when NULL should count as a value, and give a column NOT NULL when the business rule says it must always be there, because that is the cheapest bug you will ever prevent.",
  "code": r'''CREATE TABLE accounts (
  id         bigint PRIMARY KEY,
  email      text,
  deleted_at timestamptz
);

INSERT INTO accounts VALUES
  (1, 'a@example.com', NULL),
  (2, NULL, NULL),
  (3, 'b@example.com', now());

SELECT count(*) FROM accounts;                                 -- 3
SELECT count(*) FROM accounts WHERE email = 'a@example.com';   -- 1
SELECT count(*) FROM accounts WHERE email <> 'a@example.com';  -- 1, NULL row is unknown
SELECT count(*) FROM accounts WHERE email IS DISTINCT FROM 'a@example.com';  -- 2
SELECT count(email) FROM accounts;                             -- 2, count(col) skips NULL
SELECT coalesce(email, 'none') AS email FROM accounts ORDER BY id;'''},
 {"name": "Normalisation, and the denormalisation you choose on purpose",
  "body": "Normalisation is one fact in one place: a customer's city lives on the customer, not copied onto every order, so an update cannot leave two answers. Third normal form is the usual stopping point for application tables: every non-key column depends on the key, the whole key and nothing but the key. Denormalisation is a deliberate copy made for a read that is too hot or a join that is too wide, and it is only safe when something keeps the copy true, a trigger, a generated column, or a job with a reconciliation query. The interview version of this is not the definition of 3NF, it is when you would break it and what you would do to keep the copy honest.",
  "code": r'''-- one fact in one place
CREATE TABLE customers (
  id   bigint PRIMARY KEY,
  name text NOT NULL,
  city text NOT NULL
);

CREATE TABLE orders (
  id          bigint PRIMARY KEY,
  customer_id bigint NOT NULL REFERENCES customers(id),
  total       numeric(12,2) NOT NULL
);

INSERT INTO customers VALUES (1, 'Asha', 'Mumbai');
INSERT INTO orders (id, customer_id, total) VALUES (1, 1, 1000);

-- a copy you keep true in the database, because the read is hot
ALTER TABLE orders ADD COLUMN total_with_tax numeric(12,2);

CREATE FUNCTION set_total_with_tax() RETURNS trigger AS $$
BEGIN
  NEW.total_with_tax := NEW.total * 1.18;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER orders_total_with_tax
BEFORE INSERT OR UPDATE OF total ON orders
FOR EACH ROW EXECUTE FUNCTION set_total_with_tax();

SELECT id, total, total_with_tax FROM orders;'''},
 {"name": "INSERT ON CONFLICT: the upsert that is one statement",
  "body": "Read, decide, then insert or update is two statements with a race between them: two requests both find nothing and both insert. INSERT ON CONFLICT does the decision inside one statement, so the unique index arbitrates. DO UPDATE sees the existing row and the rejected row, the latter as EXCLUDED, which is how you add to a counter or replace fields; DO NOTHING makes a retry harmless. A conflict target is required for DO UPDATE so the database knows which index decides. Under REPEATABLE READ a concurrent upsert can still fail with a serialization error, so the caller retries the transaction, and under READ COMMITTED the statement is safe.",
  "code": r'''CREATE TABLE stock (
  sku        text PRIMARY KEY,
  qty        int NOT NULL,
  updated_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO stock (sku, qty) VALUES ('A-1', 10), ('B-2', 4);

-- add to the existing row atomically
INSERT INTO stock (sku, qty) VALUES ('A-1', 5)
ON CONFLICT (sku) DO UPDATE
SET qty = stock.qty + EXCLUDED.qty,
    updated_at = now()
RETURNING sku, qty;                      -- A-1, 15

-- insert only when absent: safe to retry
INSERT INTO stock (sku, qty) VALUES ('A-1', 5)
ON CONFLICT (sku) DO NOTHING;

SELECT sku, qty FROM stock ORDER BY sku;'''},
 {"name": "WITH: named steps and recursive queries",
  "body": "A CTE names a subquery so the main statement reads top to bottom, which is how you keep a five-step report legible. Since PostgreSQL 12 the planner inlines a plain CTE by default, so it is a readability tool rather than an optimisation fence; write MATERIALIZED when you want it evaluated once. WITH RECURSIVE is the part with real power: an anchor query, then a query that joins the CTE to itself, repeated until it returns no rows. That walks an org chart, a category tree or a bill of materials in one statement instead of a loop in the application. Always carry a depth column and a stopping condition, or a cycle in the data runs forever.",
  "code": r'''CREATE TABLE employees (
  id         bigint PRIMARY KEY,
  name       text NOT NULL,
  manager_id bigint REFERENCES employees(id)
);

INSERT INTO employees VALUES
  (1, 'Meera', NULL),
  (2, 'Ravi', 1),
  (3, 'Asha', 2),
  (4, 'Dev', 1);

-- a named step: direct reports per manager
WITH direct AS (
  SELECT manager_id, count(*) AS reports
  FROM employees
  WHERE manager_id IS NOT NULL
  GROUP BY manager_id
)
SELECT e.name, d.reports
FROM employees e
JOIN direct d ON d.manager_id = e.id
ORDER BY d.reports DESC, e.name;

-- recursion: everyone under Meera, at any depth
WITH RECURSIVE tree AS (
  SELECT id, name, manager_id, 1 AS depth
  FROM employees
  WHERE id = 1
  UNION ALL
  SELECT e.id, e.name, e.manager_id, t.depth + 1
  FROM employees e
  JOIN tree t ON e.manager_id = t.id
)
SELECT depth, name FROM tree ORDER BY depth, name;'''},
 {"name": "MVCC: an UPDATE writes a new row, and VACUUM cleans up",
  "body": "PostgreSQL keeps several versions of a row so a reader never waits for a writer and a writer never waits for a reader. An UPDATE marks the old version dead and writes a new one; a DELETE marks it dead. The dead versions stay on disk until VACUUM reclaims them, which is why a table with heavy updates grows even when the row count is flat, and why a long-running transaction or an idle one holds back the cleanup: vacuum cannot remove a version that some snapshot might still need. Autovacuum does this in the background, and on a high-churn table you lower its threshold so it runs more often than the default percentage allows.",
  "code": r'''CREATE TABLE counters (id int PRIMARY KEY, value int NOT NULL);
INSERT INTO counters VALUES (1, 0);

UPDATE counters SET value = value + 1 WHERE id = 1;

-- dead tuples and the last time autovacuum ran
SELECT relname, n_live_tup, n_dead_tup, last_autovacuum
FROM pg_stat_user_tables
WHERE relname = 'counters';

-- a table with heavy churn needs to be vacuumed sooner than 20 percent dead
ALTER TABLE counters SET (autovacuum_vacuum_scale_factor = 0.02);

VACUUM (ANALYZE, VERBOSE) counters;

-- an open transaction stops vacuum from removing anything it might still see
SELECT pid, state, xact_start, left(query, 60) AS query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY xact_start;'''},
 {"name": "Locks: rows, advisory locks and deadlocks",
  "body": "Every statement takes locks, and most of the time you never think about them. SELECT FOR UPDATE takes a row lock so a read-then-write cannot interleave, and it is held until the transaction ends. A deadlock happens when two transactions each hold a lock the other wants: PostgreSQL detects it after a second and kills one with error 40P01, so the application must retry. Keep transactions short, take locks in a consistent order, and set lock_timeout so a request fails fast instead of piling up. Advisory locks are the escape hatch for things that are not rows, a nightly job, a migration, a per-customer serialisation, and pg_blocking_pids tells you who is waiting on whom.",
  "code": r'''CREATE TABLE stock (sku text PRIMARY KEY, qty int NOT NULL);
INSERT INTO stock VALUES ('A-1', 10);

BEGIN;
SELECT qty FROM stock WHERE sku = 'A-1' FOR UPDATE;   -- held until COMMIT
UPDATE stock SET qty = qty - 1 WHERE sku = 'A-1';
COMMIT;

-- fail fast instead of queueing behind a lock
SET lock_timeout = '2s';
SET statement_timeout = '30s';

-- mutual exclusion on something that is not a row
SELECT pg_try_advisory_lock(4242);       -- true if this session got it
SELECT pg_advisory_unlock(4242);

-- who is waiting, and on whom
SELECT pid, state, wait_event_type, left(query, 60) AS query
FROM pg_stat_activity
WHERE state <> 'idle';
SELECT pg_blocking_pids(1234);'''},
 {"name": "Partitioning a table that only grows",
  "body": "A table that grows without bound eventually makes every index deep, every vacuum longer and every retention delete a bloat generator. Declarative partitioning splits it into child tables by range or list, and the planner reads only the partitions a query needs, which is why a filter on the partition key stays fast at any size. The other win is retention: dropping last year's partition is a metadata operation, while DELETE leaves dead tuples behind. The cost is that the partition key must be part of every unique constraint, cross-partition queries are slower, and too many partitions make planning slow, so partition by month or by tenant, not by day unless the volume demands it.",
  "code": r'''CREATE TABLE events (
  id         bigint GENERATED ALWAYS AS IDENTITY,
  created_at timestamptz NOT NULL,
  kind       text NOT NULL,
  PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

CREATE TABLE events_2026_12 PARTITION OF events
  FOR VALUES FROM ('2026-12-01') TO ('2027-01-01');

CREATE TABLE events_2027_01 PARTITION OF events
  FOR VALUES FROM ('2027-01-01') TO ('2027-02-01');

INSERT INTO events (created_at, kind)
VALUES ('2026-12-28T09:00:00+05:30', 'signup');

-- pruning: the plan reads only the December partition
EXPLAIN SELECT count(*) FROM events
WHERE created_at >= '2026-12-01' AND created_at < '2027-01-01';

-- retention is DDL, not a delete that leaves dead tuples behind
DROP TABLE events_2026_12;'''},
 {"name": "JSONB: when a column should be a document",
  "body": "JSONB stores a parsed document, so you can query into it, index it and change one key without rewriting the whole value. It is the right tool for attributes that differ per row, a webhook payload you must keep verbatim, or a shape that changes weekly. It is the wrong tool for anything you filter, join or aggregate on constantly, because those belong in columns with types and constraints, and a document cannot have a foreign key. Index the whole document with GIN when you search it in many ways, or one expression with a b-tree when you always filter the same key; GIN is larger and slower to write.",
  "code": r'''CREATE TABLE products (
  id    bigint PRIMARY KEY,
  name  text NOT NULL,
  attrs jsonb NOT NULL DEFAULT '{}'::jsonb
);

INSERT INTO products (id, name, attrs) VALUES
  (1, 'Kettle', '{"colour": "steel", "watts": 1500}'),
  (2, 'Toaster', '{"colour": "black", "slots": 2}');

SELECT name,
       attrs->>'colour' AS colour,
       (attrs->>'watts')::int AS watts
FROM products
WHERE attrs @> '{"colour": "steel"}';

-- the whole document: any key, any path
CREATE INDEX products_attrs_gin ON products USING GIN (attrs);

-- one key you always filter on: smaller and cheaper to maintain
CREATE INDEX products_colour ON products ((attrs->>'colour'));'''},
 {"name": "Replicas: read scaling and the lag you have to respect",
  "body": "A streaming replica applies the primary's write-ahead log, so it is a copy that is always a little behind. That gives you read capacity, a machine to fail over to, and a place to run reports without loading production. It also gives you a class of bug: read your own write from a replica and it is not there yet. The fixes are to read from the primary for a short window after a write, to route a request that must see its own writes to the primary, or to wait until the replica has replayed the LSN the write returned. Monitor lag in seconds, because lag in bytes hides how long a query will wait.",
  "code": r'''-- on the primary: what each replica has received and replayed
SELECT client_addr, state, sent_lsn, replay_lsn, write_lag, replay_lag
FROM pg_stat_replication;

-- on a replica: is this one, and how far behind
SELECT pg_is_in_recovery();                        -- true on a replica
SELECT now() - pg_last_xact_replay_timestamp() AS replay_lag;

-- read-your-writes: keep the write's LSN, then wait for the replica to reach it
SELECT pg_current_wal_lsn();                       -- run on the primary

-- and route the next read to the primary rather than the replica
SELECT pg_is_in_recovery();                        -- false on the primary''', "lang": "sql"},
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {"title": "NOT IN against a subquery that can return NULL",
  "wrong": "SELECT id FROM orders\nWHERE customer_id NOT IN (SELECT customer_id FROM blocked);",
  "right": "SELECT o.id FROM orders o\nWHERE NOT EXISTS (\n  SELECT 1 FROM blocked b WHERE b.customer_id = o.customer_id\n);",
  "why": "If one blocked row has a NULL customer_id, then customer_id NOT IN (1, 2, NULL) evaluates to unknown for every row, not true, and WHERE returns nothing. The query looks correct and silently returns an empty set, which is how a safety filter becomes an outage. NOT EXISTS has no such hole, and a NOT NULL constraint on the column removes it as well."},
 {"title": "A random UUID as the primary key of a high-insert table",
  "wrong": "CREATE TABLE events (\n  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),\n  payload jsonb NOT NULL\n);",
  "right": "CREATE TABLE events (\n  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,\n  public_id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,\n  payload jsonb NOT NULL\n);",
  "why": "Random keys insert at random positions in the primary key index, so every insert touches a cold page, splits it, and writes the WAL for it; the index also ends up larger because of the splits. A sequential key keeps inserts at the right edge, where the page is already in memory. When you need an unguessable public id, keep the sequential key for storage and put the UUID in a second indexed column."},
 {"title": "Reading your own write from a replica",
  "wrong": "await db.primary.insert(order);\nconst row = await db.replica.findOne({ id: order.id });   // sometimes null",
  "right": "await db.primary.insert(order);\nconst row = await db.primary.findOne({ id: order.id });   // read-your-writes",
  "why": "Replication is asynchronous, so the replica may not have applied the write when the next request reads it. The user sees their order vanish, then appear on refresh, and it looks like data loss. Route reads that must see their own writes to the primary, at least for a short window after the write, and monitor replay lag in seconds."},
])

PAGE["interview"].extend([
 {"q": "What is the difference between a primary key and a unique constraint?",
  "a": "A primary key is the row's identity: one per table, NOT NULL, and it is the default target of foreign keys. A unique constraint is just a rule that no two rows share a value, and it allows NULLs, more than one of them, because NULLs are not equal to each other. In PostgreSQL both are implemented with a unique index, so both make writes a little slower."},
 {"q": "Why does WHERE email <> 'a@example.com' not return the rows with a NULL email?",
  "a": "Because NULL means unknown, and any comparison with it is unknown, not true. WHERE keeps only rows where the condition is true, so those rows are dropped. Use IS DISTINCT FROM when NULL should be treated as a value that differs, or make the column NOT NULL so the question does not arise."},
 {"q": "What is MVCC and why does VACUUM matter?",
  "a": "PostgreSQL keeps multiple row versions so readers never block writers and writers never block readers. An UPDATE writes a new version and marks the old one dead; VACUUM reclaims the dead ones. Without it the table and its indexes grow, scans read more pages, and the planner's estimates drift. A long-running or idle transaction holds the cleanup back, which is why idle in transaction is a production alarm."},
 {"q": "How do you do an upsert?",
  "a": "INSERT with ON CONFLICT on the unique index, DO UPDATE to merge using EXCLUDED for the rejected row, or DO NOTHING for an idempotent insert. It is one statement, so two concurrent requests cannot both insert. Under REPEATABLE READ a concurrent conflict can raise a serialization failure, so retry the transaction on 40001."},
 {"q": "When would you store JSONB instead of columns?",
  "a": "For attributes that genuinely differ per row, a third-party payload you must keep verbatim, or a shape that changes often. Not for anything you filter, join or aggregate on constantly, because it has no types, no foreign keys and weaker statistics. Index a GIN on the document when you query it many ways, or a b-tree on one expression when you always filter the same key."},
 {"q": "How do you handle read replicas without showing users stale data?",
  "a": "Send reads that must see their own writes to the primary, at least briefly after the write, and send analytics and list pages to replicas. If the write returns an LSN, the replica can be waited on until it has replayed it. Monitor replay lag in seconds, because a replica that is minutes behind turns a cache-like read into a correctness bug."},
 {"q": "What causes a deadlock, and what do you do about it?",
  "a": "Two transactions each hold a lock the other needs, usually because they touch the same rows in opposite order. PostgreSQL detects it and aborts one with 40P01, so the application must retry. Prevent it by taking locks in a consistent order, keeping transactions short, and setting lock_timeout so a request fails fast instead of waiting."},
 {"q": "When would you partition a table?",
  "a": "When it is large enough that index depth, vacuum time or retention deletes hurt, and when queries always filter on one key such as a date or a tenant. Range partitioning by month gives pruning and lets you drop old data with DDL instead of DELETE. The cost is that the partition key must be in every unique constraint, and too many partitions slow planning down."},
])
