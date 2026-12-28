# -*- coding: utf-8 -*-
"""Deep page: PL/SQL."""
from diagrams import chain, steps

PAGE = {
 'title': 'PL/SQL',
 'standfirst': 'PL/SQL is code that runs inside the Oracle database, next to the data. That is its whole advantage and its whole cost: no network between the logic and the rows, and no forgiveness for a loop that issues one statement per row.',
 'what': {
  'plain': 'PL/SQL is Oracle procedural language: blocks of code with variables, control flow, cursors and exception handling that execute inside the database server. You use it for stored procedures and functions, packages, triggers, scheduled jobs and the migration scripts that have to touch millions of rows. The SQL engine executes your queries and PL/SQL executes the logic around them, and every crossing between the two is a context switch you pay for.',
  'picture': 'A nightly cleanup updates 400,000 rows one at a time and takes five hours, holding undo and blocking a batch window. The same work as one UPDATE, or as a BULK COLLECT plus FORALL in batches of 5,000, finishes in minutes. The code looks almost identical. What changed is how many times it crossed into the SQL engine.',
  'aside': 'PL/SQL is the language of the system of record. Banking, insurance, telecom billing and every large ERP you will meet keeps its rules in packages, and the person who can read them is the person who gets called at 3am.',
 },
 'why': {
  'problem': 'Half the enterprise jobs advertised in India name Oracle, and the code you will be handed is PL/SQL: two thousand line packages with no tests, written by someone who left. You cannot debug a slow report, a wrong balance or a job that fails every third night without reading it. Learning it is also the fastest way to understand what a database can do that an ORM cannot.',
  'before': 'Before application servers, the database was the application: forms talked to stored procedures and the business rules lived in packages. Then logic moved out to Java and Python services, and the rules that stayed behind are the ones that must be transactional and close to the data: ledger postings, inventory allocation, billing runs.',
  'aside': 'The trade has not changed: put logic where the data is and it is fast and transactional, and put it there badly and you have an untestable monolith inside a system you can only reach through SQL*Plus.',
 },
 'concepts': [
  {'name': 'Blocks: where PL/SQL runs and what it costs',
   'body': 'Every PL/SQL unit is a block: DECLARE for variables, BEGIN for statements, EXCEPTION for handlers, END. An anonymous block is a one-off you paste into SQL*Plus or run in a script. A named block is a procedure, function, trigger or package, stored in the database and called by name. The engine runs your procedural code, and every SQL statement inside it is handed to the SQL engine, which is a context switch: cheap once, ruinous 400,000 times. Knowing which lines are procedural and which are SQL is the single most useful skill on this page.',
   'lang': 'sql',
   'code': """-- an anonymous block: run once, not stored
DECLARE
  v_total NUMBER := 0;
  v_status orders.status%TYPE;         -- anchored to the column type
BEGIN
  SELECT NVL(SUM(total), 0) INTO v_total FROM orders WHERE customer_id = 42;
  SELECT status INTO v_status FROM customers WHERE id = 42;
  DBMS_OUTPUT.PUT_LINE('total=' || v_total || ' status=' || v_status);
EXCEPTION
  WHEN NO_DATA_FOUND THEN
    DBMS_OUTPUT.PUT_LINE('customer 42 does not exist');
END;
/

-- the same logic as a stored procedure, which is what production uses
CREATE OR REPLACE PROCEDURE customer_summary(p_id IN NUMBER) IS
  v_total NUMBER;
BEGIN
  SELECT NVL(SUM(total), 0) INTO v_total FROM orders WHERE customer_id = p_id;
  DBMS_OUTPUT.PUT_LINE('total=' || v_total);
END;
/""",
  },
  {'name': 'Cursors and the slow-by-slow trap',
   'body': 'A cursor is a pointer to a result set. An implicit cursor is the one Oracle opens for every SELECT INTO and every DML statement. An explicit cursor you declare, open, fetch in a loop and close, and the FOR loop version does that for you. The trap is what people do inside the loop: another query, an update, a procedure call that queries. Each iteration is a context switch, so 400,000 rows means 400,000 crossings, and the job that looked fine on 10,000 rows runs all night on 400,000. The fix is not a faster loop, it is not looping: do the work in one SQL statement, or move rows in batches.',
   'lang': 'sql',
   'code': """-- the shape that runs all night: one statement per row
BEGIN
  FOR r IN (SELECT id, amount FROM invoices WHERE status = 'OPEN') LOOP
    UPDATE invoices SET status = 'SENT' WHERE id = r.id;       -- context switch
    INSERT INTO audit_log (invoice_id, action) VALUES (r.id, 'SENT');  -- another
  END LOOP;
  COMMIT;
END;
/

-- one statement instead of 400,000
UPDATE invoices SET status = 'SENT' WHERE status = 'OPEN';
INSERT INTO audit_log (invoice_id, action)
SELECT id, 'SENT' FROM invoices WHERE status = 'SENT' AND audit_log_has_none(id);

-- when you must loop, loop over batches, not rows (next concept)
-- and always close what you open: ORA-01000 maximum open cursors exceeded
-- is a cursor opened inside a loop and never closed""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'Bulk collect and FORALL: the only way to move many rows',
   'body': 'BULK COLLECT pulls a result set into a collection in one context switch instead of one per row, and FORALL sends a collection of DML back in one switch. Together they turn a loop of 400,000 statements into 80 batches of 5,000. The LIMIT matters: without it you pull the whole table into the session private memory area and the job dies with ORA-04030 out of process memory. FORALL SAVE EXCEPTIONS keeps going past bad rows and records them in SQL%BULK_EXCEPTIONS, which is how you load a file of 400,000 rows and report the eleven that were rejected instead of failing the run.',
   'lang': 'sql',
   'code': """DECLARE
  CURSOR c IS SELECT id, amount FROM invoices WHERE status = 'OPEN';
  TYPE t_rows IS TABLE OF c%ROWTYPE INDEX BY PLS_INTEGER;
  l_rows t_rows;
  l_failed NUMBER := 0;
BEGIN
  OPEN c;
  LOOP
    FETCH c BULK COLLECT INTO l_rows LIMIT 5000;     -- one switch per batch
    EXIT WHEN l_rows.COUNT = 0;

    BEGIN
      FORALL i IN 1 .. l_rows.COUNT SAVE EXCEPTIONS   -- one switch per batch
        UPDATE invoices SET status = 'SENT' WHERE id = l_rows(i).id;
    EXCEPTION
      WHEN OTHERS THEN
        l_failed := l_failed + SQL%BULK_EXCEPTIONS.COUNT;
        FOR j IN 1 .. SQL%BULK_EXCEPTIONS.COUNT LOOP
          DBMS_OUTPUT.PUT_LINE('row failed: ' || SQL%BULK_EXCEPTIONS(j).ERROR_INDEX);
        END LOOP;
    END;

    COMMIT;                                           -- batch commits, not one at the end
  END LOOP;
  CLOSE c;
  DBMS_OUTPUT.PUT_LINE('failed rows: ' || l_failed);
END;
/""",
  },
  {'name': 'Exceptions: catching them without hiding them',
   'body': 'PL/SQL has named exceptions you will meet constantly: NO_DATA_FOUND from a SELECT INTO that returned nothing, TOO_MANY_ROWS from one that returned two, DUP_VAL_ON_INDEX, ZERO_DIVIDE. You can declare your own with EXCEPTION and attach an Oracle error with PRAGMA EXCEPTION_INIT, and raise a business error with RAISE_APPLICATION_ERROR in the range -20000 to -20999. The sin is WHEN OTHERS THEN NULL: it turns a data problem into a silent wrong answer, and the report that is quietly missing rows for a year is almost always that line. A handler should log with the error stack, then either recover meaningfully or re-raise.',
   'lang': 'sql',
   'code': """CREATE OR REPLACE PROCEDURE post_invoice(p_id IN NUMBER) IS
  e_locked EXCEPTION;
  PRAGMA EXCEPTION_INIT(e_locked, -54);          -- ORA-00054 resource busy
  v_status invoices.status%TYPE;
BEGIN
  SELECT status INTO v_status FROM invoices WHERE id = p_id;   -- NO_DATA_FOUND if absent
  IF v_status = 'POSTED' THEN
    RAISE_APPLICATION_ERROR(-20001, 'invoice ' || p_id || ' is already posted');
  END IF;
  UPDATE invoices SET status = 'POSTED' WHERE id = p_id;
EXCEPTION
  WHEN NO_DATA_FOUND THEN
    RAISE_APPLICATION_ERROR(-20002, 'no such invoice: ' || p_id);
  WHEN e_locked THEN
    log_error('post_invoice', p_id, SQLERRM);    -- then let it fail the caller
    RAISE;
  WHEN OTHERS THEN
    log_error('post_invoice', p_id, DBMS_UTILITY.FORMAT_ERROR_STACK);
    RAISE;                                       -- never swallow
END;
/""",
  },
  {'name': 'Triggers: the feature that surprises everyone',
   'body': 'A trigger runs automatically on INSERT, UPDATE or DELETE, either once per statement or once per row, before or after. Row level triggers see :NEW and :OLD, which makes them the tool for audit columns and derived fields. They are also the reason an innocent UPDATE takes four seconds, because three triggers fire, one of them queries the table being updated and raises ORA-04091 (mutating table). A compound trigger solves that by collecting row ids in the row level part and doing the work once in the after statement part. Use triggers for auditing and for invariants the application cannot be trusted with, and not as a place to put business logic people need to read.',
   'lang': 'sql',
   'code': """-- the audit column pattern, which is what triggers are actually good for
CREATE OR REPLACE TRIGGER trg_orders_audit
BEFORE UPDATE ON orders FOR EACH ROW
BEGIN
  :NEW.updated_at := SYSTIMESTAMP;
  :NEW.updated_by := SYS_CONTEXT('USERENV', 'CLIENT_IDENTIFIER');
END;
/

-- the mutating table fix: compound trigger, collect then act once
CREATE OR REPLACE TRIGGER trg_orders_limit
FOR UPDATE OF amount ON orders COMPOUND TRIGGER
  TYPE t_ids IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
  g_ids t_ids;
  AFTER EACH ROW IS
  BEGIN
    g_ids(g_ids.COUNT + 1) := :NEW.customer_id;
  END AFTER EACH ROW;
  AFTER STATEMENT IS
    l_count NUMBER;
  BEGIN
    FOR i IN 1 .. g_ids.COUNT LOOP
      SELECT COUNT(*) INTO l_count FROM orders WHERE customer_id = g_ids(i);
      IF l_count > 500 THEN
        RAISE_APPLICATION_ERROR(-20003, 'too many open orders for ' || g_ids(i));
      END IF;
    END LOOP;
  END AFTER STATEMENT;
END;
/""",
  },
  {'name': 'Packages: how production PL/SQL is organised',
   'body': 'A package is a specification and a body: the spec is the public interface, the body holds the implementation and anything private. That is the only encapsulation PL/SQL has, and it is why every serious schema is organised as packages (orders_pkg, billing_pkg) rather than hundreds of loose procedures. Two things surprise people. Package state is per session: a variable in the body lives for the session, which makes it a cache and a bug in the same line. And when a dependency changes, the package is invalidated, so the next call recompiles it and can raise ORA-04068 existing state of packages has been discarded, which kills a long running session mid-batch.',
   'lang': 'sql',
   'code': """CREATE OR REPLACE PACKAGE orders_pkg AS
  -- public interface: everything a caller is allowed to use
  PROCEDURE post(p_id IN NUMBER);
  FUNCTION total_for(p_customer_id IN NUMBER) RETURN NUMBER;
  e_not_postable EXCEPTION;
END orders_pkg;
/

CREATE OR REPLACE PACKAGE BODY orders_pkg AS
  g_cache_total NUMBER;                       -- per session state: careful

  PROCEDURE post(p_id IN NUMBER) IS
  BEGIN
    UPDATE orders SET status = 'POSTED' WHERE id = p_id AND status = 'OPEN';
    IF SQL%ROWCOUNT = 0 THEN
      RAISE e_not_postable;                   -- nothing updated: wrong state
    END IF;
  END post;

  FUNCTION total_for(p_customer_id IN NUMBER) RETURN NUMBER IS
    v NUMBER;
  BEGIN
    SELECT NVL(SUM(total), 0) INTO v FROM orders WHERE customer_id = p_customer_id;
    RETURN v;
  END total_for;
END orders_pkg;
/

-- after a deploy, sessions holding old state fail on their next call:
-- ORA-04068: existing state of packages has been discarded""",
  },
]

PAGE['concepts'] += [
  {'name': 'Performance: context switches, binds and plans',
   'body': 'PL/SQL performance has three usual causes and one diagnostic. The causes: a loop issuing one statement per row, a query that cannot use an index because a bind or a column type forces implicit conversion, and a procedure that opens a cursor per call until the session hits ORA-01000. The diagnostic is the plan plus the time split: DBMS_XPLAN for the statement, DBMS_PROFILER or a trace with TKPROF for the PL/SQL, and DBMS_UTILITY.GET_TIME around sections to see which one dominates. If a NUMBER column is compared to a string literal, Oracle converts the column and the index is skipped, which is the most expensive one character bug in the language.',
   'lang': 'sql',
   'code': """-- the index killer: implicit conversion on the column side
SELECT * FROM orders WHERE order_no = 'A12345';   -- VARCHAR2 column: fine
SELECT * FROM orders WHERE customer_id = '42';    -- NUMBER column: converts every row

-- see the plan for the statement your procedure just ran
SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(NULL, NULL, 'ALLSTATS LAST'));

-- see where the time went inside the block
EXEC DBMS_HPROF.START_PROFILING('PLSQL_PROF', 'run1');
-- ... run the procedure ...
EXEC DBMS_HPROF.STOP_PROFILING;
SELECT * FROM TABLE(DBMSHP_RUNS);
SELECT * FROM TABLE(DBMSHP_FUNCTION_INFO);

-- binds, so the same cursor is reused and the plan is stable
EXECUTE IMMEDIATE 'UPDATE invoices SET status = :1 WHERE id = :2' USING 'SENT', 4471;""",
  },
  {'name': 'Transactions, autonomous logging and running it in production',
   'body': 'PL/SQL transactions are the database transactions: COMMIT, ROLLBACK and SAVEPOINT, with no autocommit unless the client sets it. DDL commits implicitly, so a CREATE inside your procedure ends the transaction you were carefully building. PRAGMA AUTONOMOUS_TRANSACTION opens a second, independent transaction that commits on its own, which is exactly right for an error log written by an exception handler and exactly wrong as a way to sneak a commit past your caller. Around all of it sits the operational layer: DBMS_SCHEDULER jobs instead of cron, a log table instead of DBMS_OUTPUT, definer rights decided deliberately, and every package deployed through a script that recompiles and records the version.',
   'lang': 'sql',
   'code': """CREATE OR REPLACE PROCEDURE log_error(p_where VARCHAR2, p_msg VARCHAR2) IS
  PRAGMA AUTONOMOUS_TRANSACTION;          -- survives the caller rollback
BEGIN
  INSERT INTO error_log (logged_at, where_, message)
  VALUES (SYSTIMESTAMP, p_where, SUBSTR(p_msg, 1, 4000));
  COMMIT;                                 -- mandatory: this transaction is yours
END;
/

BEGIN
  INSERT INTO orders (id, total) VALUES (1, 100);
  log_error('order_load', 'row 7 rejected');   -- committed even if the next line fails
  RAISE_APPLICATION_ERROR(-20010, 'abort');
EXCEPTION
  WHEN OTHERS THEN
    ROLLBACK;                             -- the order is gone, the log is not
    RAISE;
END;
/

-- scheduling, which is how these jobs actually run
BEGIN
  DBMS_SCHEDULER.CREATE_JOB(
    job_name        => 'NIGHTLY_BILLING',
    job_type        => 'STORED_PROCEDURE',
    job_action      => 'BILLING_PKG.RUN_ALL',
    start_date      => TRUNC(SYSDATE) + 1 + 2/24,
    repeat_interval => 'FREQ=DAILY;BYHOUR=2',
    enabled         => TRUE);
END;
/""",
  },
]

PAGE['worked'] = [
  {'title': 'The billing run that grew from 20 minutes to six hours',
   'problem': 'A nightly billing procedure looped over open invoices and updated each one. At 30,000 invoices it took 20 minutes. Two years later, at 400,000, it ran for six hours, overlapped the morning reports, and held undo long enough to fill the undo tablespace twice a month.',
   'steps': [
    {'text': 'Confirm the shape before changing anything: count the statements the loop issues, not the rows it processes.',
     'code': """SELECT COUNT(*) FROM invoices WHERE status = 'OPEN';   -- 412,884
-- the loop issues 2 statements per row: 825,768 context switches"""},
    {'text': 'Move the work into SQL, because a set based UPDATE is one statement and one plan.',
     'code': """UPDATE invoices SET status = 'SENT', sent_at = SYSTIMESTAMP
WHERE status = 'OPEN';                     -- one statement, one commit"""},
    {'text': 'For the part that genuinely needs procedural logic, batch it: fetch 5,000, act, commit, repeat.',
     'code': """FETCH c BULK COLLECT INTO l_rows LIMIT 5000;
EXIT WHEN l_rows.COUNT = 0;
FORALL i IN 1 .. l_rows.COUNT
  UPDATE invoices SET status = 'SENT' WHERE id = l_rows(i).id;
COMMIT;"""},
    {'text': 'Measure the new run and write the numbers into the job log, so the next regression is visible the next morning.',
     'code': """-- before: 412,884 rows, ~6h, 825,768 statements, undo peak 38GB
-- after:  83 batches, 4m10s, 84 statements, undo peak 900MB"""},
    {'text': 'Add the guard that keeps it honest: a row count check and an alert if the batch count changes by more than 20 percent.',
     'code': """IF l_batches > l_expected * 1.2 THEN
  log_error('billing', 'batch count ' || l_batches || ' above expected ' || l_expected);
END IF;"""}],
   'final': 'A set based update where SQL could do the work, batched bulk DML where it could not, and a log line per run that makes the next slowdown visible in the morning instead of in a complaint.'},
  {'title': 'The exception handler that hid a data problem for a year',
   'problem': 'A loader procedure ended with WHEN OTHERS THEN NULL. A partner changed a date format, so 4 percent of rows failed the insert. The job exited successfully every night for a year, the dashboard was quietly 4 percent short, and nobody noticed until a reconciliation.',
   'steps': [
    {'text': 'Find every silent handler in the schema, because the one you know about is never the only one.',
     'code': """SELECT owner, name, type, line
FROM   all_source
WHERE  UPPER(text) LIKE '%WHEN OTHERS THEN%NULL%'
ORDER  BY owner, name, line;"""},
    {'text': 'Replace the swallow with a counted rejection and a loud summary.',
     'code': """EXCEPTION
  WHEN OTHERS THEN
    l_rejected := l_rejected + 1;
    log_error('load_invoices', 'row ' || l_row || ': ' || SQLERRM);
    -- keep loading, but the run will end with a non zero status"""},
    {'text': 'Make the run fail visibly when anything was rejected, so the scheduler alerts instead of reporting success.',
     'code': """IF l_rejected > 0 THEN
  RAISE_APPLICATION_ERROR(-20020, l_rejected || ' rows rejected, see error_log');
END IF;"""},
    {'text': 'Add the check that would have caught the partner change in one night: assert the format before loading.',
     'code': """IF NOT REGEXP_LIKE(l_date_str, '^\\d{4}-\\d{2}-\\d{2}$') THEN
  RAISE_APPLICATION_ERROR(-20021, 'unexpected date format: ' || l_date_str);
END IF;"""},
    {'text': 'Backfill the damage and prove the count: compare the loader summary against the source file for the last thirty days.',
     'code': """-- source rows 412,884  loaded 396,368  missing 16,516 (4.0%)
-- after the fix and a replay: 412,884 loaded, 0 rejected"""}],
   'final': 'No handler in the schema swallows an error, rejections are counted and logged with the row, and the job now fails loudly the same night the input changes shape.'},
]

PAGE['worked'] += [
  {'title': 'The deploy that killed every long running session',
   'problem': 'A team deployed a package change at 11am. Every connection that had already called that package started failing on its next call with ORA-04068 existing state of packages has been discarded, including a batch that had been running for forty minutes. The retry logic saw a database error and gave up.',
   'steps': [
    {'text': 'Understand the mechanism: the package body changed, so the session state for that package is invalid and cannot be reused.',
     'code': """-- the error is per session, and it repeats on the next call too
ORA-04068: existing state of packages has been discarded
ORA-04061: existing state of package body "APP.ORDERS_PKG" has been invalidated"""},
    {'text': 'Stop keeping state in the package body: it is a cache with no eviction and no version.',
     'code': """-- before: g_cache_total NUMBER;  -- per session, stale after a deploy
-- after:  read it from the table, or key the cache by a version column"""},
    {'text': 'Make the caller resilient, because the error is expected during a deploy and is safe to retry once.',
     'code': """BEGIN
  orders_pkg.post(p_id);
EXCEPTION
  WHEN OTHERS THEN
    IF SQLCODE IN (-4068, -4061) THEN
      orders_pkg.post(p_id);        -- reinitialise and retry exactly once
    ELSE
      RAISE;
    END IF;
END;"""},
    {'text': 'Deploy in a window and drain long jobs first, so the retry is a safety net and not the plan.',
     'code': """-- check what is running before the deploy
SELECT sid, serial#, status, last_call_et, sql_id
FROM   v$session WHERE status = 'ACTIVE' AND username = 'APP' ORDER BY last_call_et DESC;"""},
    {'text': 'Add the deploy note to the release checklist and a monitor on ORA-04068 counts after each release.',
     'code': """SELECT COUNT(*) FROM error_log
WHERE  message LIKE 'ORA-04068%' AND logged_at > SYSTIMESTAMP - INTERVAL '1' HOUR;"""}],
   'final': 'No session state in packages, one deliberate retry for the two invalid state codes, deploys in a window with the long jobs drained first, and a post deploy check that the error count is zero.'},
  {'title': 'The report that stopped using its index',
   'problem': 'A report query took 40ms in test and 90 seconds in production. The plan showed a full table scan on a table with 12 million rows and an index on the column in the WHERE clause. The table had the index. The statistics were fresh. The query was the same text.',
   'steps': [
    {'text': 'Look at the plan and the predicate, not the schema.',
     'code': """SELECT * FROM TABLE(DBMS_XPLAN.DISPLAY_CURSOR(NULL, NULL, 'ALLSTATS LAST'));
-- |* 1 | TABLE ACCESS FULL | ORDERS | 12M rows |"""},
    {'text': 'Find the conversion: the column is NUMBER and the value arrives as a string, so Oracle converts the column and cannot use the index.',
     'code': """-- production: the bind is a string, because the caller passed a form value
SELECT * FROM orders WHERE customer_id = :1;    -- :1 is VARCHAR2 -> TO_NUMBER(customer_id)
SELECT * FROM v$sql WHERE sql_id = 'abc123';    -- check the bind types"""},
    {'text': 'Fix the type at the boundary, not with a hint. A TO_NUMBER on the literal keeps the index usable.',
     'code': """SELECT * FROM orders WHERE customer_id = TO_NUMBER(:1);
-- or convert once in PL/SQL before the statement
v_id NUMBER := TO_NUMBER(p_customer_id);"""},
    {'text': 'Re-read the plan and the elapsed time for the same bind.',
     'code': """-- before: TABLE ACCESS FULL, 12M rows, 90.4s
-- after:  INDEX RANGE SCAN, 14 rows, 0.04s"""},
    {'text': 'Add a test that runs the top ten reports against production-shaped data and fails if any plan is a full scan.',
     'code': """-- store the plans as a baseline; diff on every release
SELECT sql_id, plan_hash_value FROM v$sql WHERE sql_text LIKE '%FROM orders%';"""}],
   'final': 'A type fixed at the boundary, the plan checked before and after, and a plan baseline test that catches the next implicit conversion before a user does.'},
]

PAGE['mistakes'] = [
  {'title': 'Looping one row at a time over a large table',
   'wrong': 'FOR r IN (SELECT id FROM invoices WHERE status = \'OPEN\') LOOP\n  UPDATE invoices SET status = \'SENT\' WHERE id = r.id;\nEND LOOP;',
   'right': 'one set based UPDATE, or BULK COLLECT with FORALL in batches',
   'why': 'Every statement in the loop crosses from the PL/SQL engine to the SQL engine, so the cost is the number of rows times a context switch, and a job that took twenty minutes at 30,000 rows takes all night at 400,000. You find it in v$sql as one statement with an execution count in the hundreds of thousands, and in a run time that grows faster than the row count. Rewrite as one statement first, and only loop when the logic truly needs it, in batches of a few thousand with a commit per batch.'},
  {'title': 'Swallowing errors with WHEN OTHERS THEN NULL',
   'wrong': 'EXCEPTION\n  WHEN OTHERS THEN NULL;',
   'right': 'log the row and the error, count it, and fail the run when the count is above zero',
   'why': 'A silent handler turns a data problem into a quietly wrong answer, and the job exits successfully every night while the numbers drift. You find it by grepping all_source for WHEN OTHERS followed by NULL, and by a reconciliation that does not match the source. Log with DBMS_UTILITY.FORMAT_ERROR_STACK, keep loading if that is the right behaviour, and raise at the end so the scheduler sees a failure.'},
  {'title': 'Keeping business state in a package variable',
   'wrong': 'CREATE OR REPLACE PACKAGE BODY orders_pkg AS\n  g_cache NUMBER;   -- per session, never invalidated',
   'right': 'read from the table, or key the cache by a version you can check',
   'why': 'Package state lives for the session, so a long lived connection serves stale values and a deploy discards it, raising ORA-04068 in the middle of a batch. You find it as two sessions returning different answers for the same input, and as a spike of ORA-04068 right after each release. Keep packages stateless unless you can name the invalidation rule out loud.'},
  {'title': 'Comparing a NUMBER column to a string',
   'wrong': "SELECT * FROM orders WHERE customer_id = '42';",
   'right': 'pass a NUMBER, or convert the literal with TO_NUMBER so the column stays bare',
   'why': 'Oracle converts the column to a string for the comparison, so the index on that column cannot be used and the plan becomes a full scan on a table that may have millions of rows. You find it as a report that is fast in test and slow in production with the same query text, and in the plan as TABLE ACCESS FULL with a filter predicate showing the conversion. Fix the type at the boundary and keep the column out of a function in the predicate.'},
  {'title': 'Writing DDL inside a procedure that manages a transaction',
   'wrong': 'BEGIN\n  INSERT INTO t VALUES (1);\n  EXECUTE IMMEDIATE \'CREATE INDEX i ON t(x)\';\n  COMMIT;',
   'right': 'keep DDL in migration scripts, and keep transactions in the procedure',
   'why': 'DDL issues an implicit commit before and after it, so the transaction you were building ends in the middle of the procedure and a later rollback cannot undo the insert. You find it as a partial load that cannot be rolled back, and as a foreign key violation that appears only when the procedure fails halfway. Migrations belong in scripts with their own rollback, not inside the code path that moves data.'},
]

PAGE['interview'] = [
  {'q': 'What actually happens when a PL/SQL block runs a SQL statement?',
   'a': 'The PL/SQL engine executes the procedural code and hands each SQL statement to the SQL engine, which parses, plans and executes it. That handover is a context switch, so a loop of 400,000 statements pays 400,000 of them. It is the reason set based SQL and BULK COLLECT exist.'},
  {'q': 'When would you use a cursor, and when would you avoid one?',
   'a': 'An explicit cursor with a FOR loop is fine for small result sets and procedural work that genuinely needs row context. I avoid row level processing for anything that touches many rows: one statement, or BULK COLLECT with FORALL in batches. The deciding number is rows, not elegance.'},
  {'q': 'What does BULK COLLECT with LIMIT protect you from?',
   'a': 'Pulling an entire table into the session private memory area. Without a LIMIT the collection grows until the session hits ORA-04030 out of process memory. A LIMIT of a few thousand rows keeps memory flat and still cuts context switches by three orders of magnitude.'},
  {'q': 'Why is WHEN OTHERS THEN NULL dangerous, and what do you write instead?',
   'a': 'It converts a failure into a silent success, so a data problem becomes a wrong number nobody can trace. Instead I log the error stack with the row identity, count rejections, and raise at the end of the run so the scheduler reports a failure.'},
  {'q': 'What is a mutating table error and how do you fix it?',
   'a': 'ORA-04091 happens when a row level trigger queries or modifies the table that fired it, because the table is mid change and the result would be inconsistent. The fix is a compound trigger that collects the affected keys in the row level part and does the query once in the after statement part, or moving the rule out of the trigger entirely.'},
  {'q': 'What is an autonomous transaction for, and what is the trap?',
   'a': 'It opens an independent transaction that commits or rolls back on its own, which is right for error logging that must survive the caller rollback. The trap is using it to commit business data behind the caller back, which breaks the transaction boundary and makes rollback meaningless. It must also end with an explicit COMMIT or ROLLBACK, or the session holds a lock.'},
  {'q': 'A package change broke every session with ORA-04068. What happened?',
   'a': 'The package body was recompiled, so the state held by existing sessions is invalid and cannot be reused. The next call raises ORA-04068 and ORA-04061. The fix is to stop keeping state in package variables, retry once on those two codes, and deploy in a window with long jobs drained first.'},
  {'q': 'How do you find out why a procedure is slow?',
   'a': 'I split the time before I guess: DBMS_XPLAN for the statements it runs, a trace with TKPROF or DBMS_HPROF for the PL/SQL itself, and v$sql to see execution counts. A statement with an execution count in the hundreds of thousands is a loop that should be set based, and a full scan on an indexed column is usually a type conversion.'},
  {'q': 'How would you load a 400,000 row file with bad rows in it?',
   'a': 'External table or SQL*Loader into a staging table, then a validated merge into the target. In PL/SQL, BULK COLLECT in batches with FORALL SAVE EXCEPTIONS, so bad rows are collected in SQL%BULK_EXCEPTIONS and reported with their line numbers, and the run ends with a count instead of a stack trace.'},
  {'q': 'How do you deploy PL/SQL safely on a system that runs 24 hours a day?',
   'a': 'Packages deployed from scripts in version control, with the spec changed only when the interface changes, so dependent objects are not invalidated needlessly. Long jobs drained first, a retry path for invalid state codes, a compile step that fails the deploy if anything is INVALID, and a post deploy check that error counts are normal.'},
]

PAGE['practice'] = [
  {'task': 'Write a loader that reads 200,000 rows from a staging table into a target, rejects bad rows with their line numbers, commits in batches of 5,000, and exits non-zero if anything was rejected.',
   'good': 'A run that completes in seconds, a rejection report with counts and reasons, memory flat as the batch size changes, and a second run that is idempotent. A good answer explains why the commit is per batch and what happens to undo if it is per row.'},
  {'task': 'Take a row-by-row procedure and rewrite it twice: once as a single set based statement, once as BULK COLLECT with FORALL. Time all three.',
   'good': 'Three timings on the same data with identical output, the execution counts from v$sql for each, and a sentence on which version you would ship and why. A good answer mentions what breaks if the batch fails halfway.'},
  {'task': 'Break a table on purpose: add a trigger that queries its own table, then fix it with a compound trigger. Then add an autonomous logging procedure and prove the log survives a rollback.',
   'good': 'The ORA-04091 reproduced first, the compound trigger working, and a transcript where an insert is rolled back while the error_log row remains. A good answer explains why the log row commits and what would happen if it did not.'},
]

PAGE['next'] = [
  ('Oracle, PL/SQL language reference', 'https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/'),
  ('Oracle, PL/SQL packages and types reference', 'https://docs.oracle.com/en/database/oracle/oracle-database/19/arpls/'),
  ('Oracle, SQL tuning guide', 'https://docs.oracle.com/en/database/oracle/oracle-database/19/tgsql/'),
  ('Oracle Live SQL, run PL/SQL in the browser', 'https://livesql.oracle.com/'),
]

COMPANY = [
 {'title': 'The billing run that posted every invoice twice',
  'context': 'A monthly billing package failed at 80 percent with a unique constraint violation. The operator reran it, as the runbook said, and it completed. Finance found 3,200 invoices posted twice, because the first 80 percent had already been committed in batches before the failure, and the rerun did not check what existed.',
  'flow': [
   {'step': 'The procedure committed every 5,000 rows, which was the right call for undo, and had no way to tell what had already been done.',
    'code': """FORALL i IN 1 .. l_rows.COUNT
  INSERT INTO invoices (id, customer_id, amount, period)
  VALUES (l_rows(i).id, l_rows(i).customer_id, l_rows(i).amount, p_period);
COMMIT;                        -- progress is durable, and now the rerun must know it"""},
   {'step': 'The rerun reinserted everything, and the unique constraint only caught the rows it was defined on, which was the surrogate key.',
    'code': """-- the sequence gave new ids, so nothing conflicted
-- UNIQUE (id) was useless: the duplicate is (customer_id, period)"""},
   {'step': 'The fix was a natural key constraint plus an idempotent insert, so a rerun is safe by construction.',
    'code': """ALTER TABLE invoices ADD CONSTRAINT invoices_natural_uk UNIQUE (customer_id, period);

INSERT INTO invoices (id, customer_id, amount, period)
SELECT seq_invoices.NEXTVAL, r.customer_id, r.amount, p_period
FROM   staging_invoices r
WHERE  r.period = p_period
  AND  NOT EXISTS (SELECT 1 FROM invoices i
                   WHERE i.customer_id = r.customer_id AND i.period = r.period);"""},
   {'step': 'The runbook changed with the code: a rerun is now the documented recovery, and there is a reconciliation query that proves the count.',
    'code': """SELECT period, COUNT(*), COUNT(DISTINCT customer_id) FROM invoices
GROUP BY period ORDER BY period DESC FETCH FIRST 3 ROWS ONLY;"""}],
  'failures': [
   {'what': 'The unique constraint was on the generated id.',
    'why': 'A surrogate key is unique by construction, so it can never catch a duplicate business record, which is the only duplicate that matters.',
    'fix': 'Constrain the natural key: customer plus period, or order plus line. The generated id protects nothing that the business cares about.'},
   {'what': 'The runbook said rerun, and the code was not written for a rerun.',
    'why': 'Batch commits make partial progress permanent, so any recovery instruction that says start again assumes idempotency the code did not have.',
    'fix': 'Either make the load idempotent with a natural key and NOT EXISTS, or record a run id and delete that run before retrying. Write the recovery into the code, not only into the document.'},
   {'what': 'The failure was investigated as a code bug rather than a data one.',
    'why': 'The constraint violation was the system working: it found a real duplicate the business rules allowed. The team spent a day on the exception instead of on the rule that produced it.',
    'fix': 'Treat a constraint violation during a batch as a data question first: which rule should have prevented this row, and where is that rule enforced?'}],
  'question': 'If your nightly job failed at 80 percent right now, what would a rerun do?'},
 {'title': 'The report that pinned every CPU on the database',
  'context': 'A management report ran every morning at 8am and took 40 seconds. One Monday it took nine minutes, and by 8:15 the database was at 100 percent CPU with 300 sessions waiting. Nothing had been deployed. The report had been changed to add a filter, and the filter compared a number column to a string.',
  'flow': [
   {'step': 'The new filter made the index unusable, so the query became a full scan of a 40 million row table.',
    'code': """-- added that morning
WHERE customer_id = '&customer_id'          -- NUMBER column, string bind
-- predicate: TO_NUMBER("CUSTOMER_ID")=:1   -> index skipped"""},
   {'step': 'Thirty people ran it at once, because the report was scheduled for everyone at the same minute.',
    'code': """-- 30 concurrent full scans on 40M rows, each allocating a large hash area"""},
   {'step': 'The immediate fix was to stop the storm, then to fix the predicate.',
    'code': """-- kill the running report sessions, then
SELECT * FROM orders WHERE customer_id = TO_NUMBER(:customer_id);
-- and stagger the schedule
repeat_interval => 'FREQ=DAILY;BYHOUR=8;BYMINUTE=0,5,10,15,20,25'"""},
   {'step': 'The lasting fix was a plan check in the release process for the top twenty statements.',
    'code': """SELECT sql_id, plan_hash_value, executions, ROUND(elapsed_time/1e6,1) secs
FROM   v$sql WHERE parsing_schema_name = 'APP'
ORDER  BY elapsed_time DESC FETCH FIRST 20 ROWS ONLY;"""}],
  'failures': [
   {'what': 'The change was tested with a literal, not with the bind the application sends.',
    'why': 'A literal number is a NUMBER, and a bind from the UI arrives as a string, so the plan in test is not the plan in production even though the SQL text looks the same.',
    'fix': 'Test with the same bind types the application uses, and check the plan for the production bind, not for a hand typed value.'},
   {'what': 'The report was scheduled for every user at the same minute.',
    'why': 'A single slow query is a slow query; thirty copies of it at 8:00 is an outage, and the schedule was the amplifier.',
    'fix': 'Stagger scheduled reports, cap concurrency, and give heavy reports their own consumer group or a materialized view refreshed once.'},
   {'what': 'The first response was to add CPU to the database.',
    'why': 'The query was doing 40 million row scans by design; more CPU only let it do more of the wrong thing faster, and the bill doubled while the report stayed slow.',
    'fix': 'Read the plan before the metrics: a full scan where an index existed is a predicate problem, and capacity never fixes a predicate problem.'}],
  'question': 'Which scheduled jobs in your system start at the same minute, and what would thirty copies of the slowest one do?'},
]

PROJECTS = [
 {'title': 'A batched loader with a rejection report',
  'brief': 'Load 200,000 rows from a staging table into a target with BULK COLLECT and FORALL SAVE EXCEPTIONS, reject bad rows with their line numbers, commit every 5,000, and exit non-zero when anything was rejected.',
  'time': 'A weekend',
  'stack': 'Oracle Database (Live SQL or a local XE), SQL*Plus or SQLcl',
  'steps': [
   {'text': 'Build the staging table and load the file with an external table, so the parsing is the database job.',
    'code': """CREATE TABLE staging_invoices (line_no NUMBER, customer_id VARCHAR2(20), amount VARCHAR2(20), period VARCHAR2(7))
ORGANIZATION EXTERNAL (TYPE ORACLE_LOADER DEFAULT DIRECTORY data_dir ACCESS PARAMETERS (FIELDS TERMINATED BY ',') LOCATION ('invoices.csv'));"""},
   {'text': 'Validate in SQL first, and record the rejects in a table rather than an exception.',
    'code': """INSERT INTO load_rejects SELECT line_no, 'bad amount', amount FROM staging_invoices
WHERE NOT REGEXP_LIKE(amount, '^\\d+(\\.\\d{1,2})?$');"""},
   {'text': 'Load the good rows in batches with FORALL, and keep the counts.',
    'code': """FORALL i IN 1 .. l_rows.COUNT SAVE EXCEPTIONS
  INSERT INTO invoices (id, customer_id, amount, period) VALUES (...);"""},
   {'text': 'Print one summary line and exit with a status the scheduler can act on.',
    'code': """read 412884  loaded 396368  rejected 16516  in 41s"""}],
  'done': ['A run that finishes in under a minute on 400,000 rows with flat memory.', 'A rejects table with line numbers and reasons, queryable the next morning.', 'A non-zero exit when rejects are above zero, proved with a deliberately broken file.'],
  'learn': 'A loader is only trustworthy if it refuses bad input loudly and says exactly what it did.'},
 {'title': 'An audit trail that survives a rollback',
  'brief': 'Build an audit package that writes to a log table from inside triggers and procedures, keeps its rows when the business transaction rolls back, and proves it with a test.',
  'time': 'An evening',
  'stack': 'Oracle Database, PL/SQL',
  'steps': [
   {'text': 'Write the logging procedure with PRAGMA AUTONOMOUS_TRANSACTION and an explicit commit.',
    'code': """CREATE OR REPLACE PROCEDURE audit_log(p_what VARCHAR2, p_id NUMBER, p_msg VARCHAR2) IS
  PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN
  INSERT INTO audit_trail (logged_at, what, ref_id, message) VALUES (SYSTIMESTAMP, p_what, p_id, p_msg);
  COMMIT;
END;"""},
   {'text': 'Call it from a trigger, which is the hard case: the trigger cannot commit the caller transaction.',
    'code': """CREATE OR REPLACE TRIGGER trg_orders_audit AFTER UPDATE ON orders FOR EACH ROW
BEGIN audit_log('order_update', :NEW.id, 'status ' || :OLD.status || ' -> ' || :NEW.status); END;"""},
   {'text': 'Prove the behaviour: insert, log, raise, roll back, and check what survived.',
    'code': """BEGIN
  INSERT INTO orders (id, total) VALUES (999, 100);
  audit_log('order_insert', 999, 'test');
  ROLLBACK;
END;
-- SELECT * FROM audit_trail WHERE ref_id = 999;  -> one row, still there"""},
   {'text': 'Bound it: truncate or partition the audit table on a schedule so it does not become the biggest table in the schema.',
    'code': """-- monthly range partition on logged_at, drop partitions older than 12 months"""}],
  'done': ['A transcript showing the business row rolled back and the audit row committed.', 'A trigger that logs without a mutating table error.', 'A retention job that keeps the table bounded.'],
  'learn': 'An autonomous transaction is a tool with one good use, and the audit trail is it.'},
 {'title': 'A package with a spec, a body and tests',
  'brief': 'Take a set of loose procedures and turn them into a package with a public spec and private helpers, then cover it with utPLSQL tests that run in CI.',
  'time': 'A weekend',
  'stack': 'Oracle Database, utPLSQL, SQLcl',
  'steps': [
   {'text': 'Write the spec first: only what callers need, with anchored types and named exceptions.',
    'code': """CREATE OR REPLACE PACKAGE billing_pkg AS
  PROCEDURE run(p_period VARCHAR2);
  FUNCTION total_for(p_customer_id NUMBER) RETURN NUMBER;
  e_already_run EXCEPTION;
END billing_pkg;"""},
   {'text': 'Move the helpers into the body as private procedures, so they cannot be called from outside.',
    'code': """CREATE OR REPLACE PACKAGE BODY billing_pkg AS
  PROCEDURE assert_not_run(p_period VARCHAR2) IS ... END;   -- private"""},
   {'text': 'Write the tests against the spec only, with a fixture that rolls back.',
    'code': """BEGIN
  ut.expect(billing_pkg.total_for(42)).to_equal(0);
END;"""},
   {'text': 'Run the suite from the command line and fail the build on any failure.',
    'code': """sql -name dev @run_tests.sql
-- 12 tests, 12 successes, 0 failures"""}],
  'done': ['A package where no caller can reach a helper.', 'A test suite that runs from the command line and returns a non-zero status on failure.', 'A deploy script that compiles the package and fails if anything is INVALID.'],
  'learn': 'A package is the only unit of encapsulation PL/SQL gives you, and a spec is the only interface you can test against.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "debugging", "debugging",
                   "practical", "debugging", "debugging", "practical", "system design"]

VIDEOS = {
 'Blocks: where PL/SQL runs and what it costs': {
  'id': 'yy7iZkpsJBM',
  'title': 'PL/SQL Tutorial #2: Anonymous Block in PLSQL', 'channel': 'Tech Shooter', 'length': '14:53', 'views': '22K',
  'why': 'Walks the declare, begin, exception structure on screen with the compiler output visible, which is what a beginner needs before anything else on this page makes sense.'},
 'Cursors and the slow-by-slow trap': {
  'id': 'OuFJzs1hGxM',
  'title': 'CURSORS IN PL/SQL WITH EXAMPLES | PL/SQL TUTORIAL', 'channel': 'Crack Concepts', 'length': '5:07', 'views': '365K',
  'why': 'Five minutes on implicit versus explicit cursors with the loop written out, which is the shape you will meet in every legacy package. Watch it, then read the row-by-row cost on this page before you copy that loop.'},
 'Bulk collect and FORALL: the only way to move many rows': {
  'id': 'PM6fLDgSl7I',
  'title': 'Oracle PL SQL : Learn Bulk Collect and FOR ALL | Bulk Collect and LIMIT With Example', 'channel': 'Ready Cornor', 'length': '10:46', 'views': '10K',
  'why': 'A small channel, and one of the few videos that shows the LIMIT clause in use rather than only BULK COLLECT on its own, which is the part that keeps the session from running out of memory.'},
 'Exceptions: catching them without hiding them': {
  'id': 'euS7a7jpSQ8',
  'title': 'EXCEPTIONS IN PL SQL || MASTER IN PL SQL', 'channel': 'Crack Concepts', 'length': '4:51', 'views': '79,622',
  'why': 'Covers the named exceptions you will actually hit and the raise forms, in under five minutes. It does not argue against WHEN OTHERS THEN NULL, so read the mistakes section here for that.'},
 'Triggers: the feature that surprises everyone': {
  'id': 'R3fvX_xf5P4',
  'title': 'PL/SQL tutorial 14 : Introduction of PL/SQL Triggers in Oracle Database By Manish sharma', 'channel': 'Manish Sharma', 'length': '5:55', 'views': '385K',
  'why': 'The clearest short introduction to row level triggers with :NEW and :OLD, which is the 90 percent case. The mutating table problem is not covered, so take that from this page.'},
 'Packages: how production PL/SQL is organised': {
  'id': 'XXPFiw9R5AQ',
  'title': 'PLSQL Package with procedure and function - Practical Demo (Oracle)', 'channel': 'Dr. Parag Shukla', 'length': '4:23', 'views': '15K',
  'why': 'A four minute demo of writing a spec and a body in a live database, which is worth more than any diagram of the same thing. Short, and the only one found that does spec and body together.'},
 'Performance: context switches, binds and plans': {
  'id': 'pmN3iiJS6sQ',
  'title': '6 PLSQL Performance Tuning | Oracle FORALL | Oracle FORALL SAVE EXCEPTIONS | Part5', 'channel': 'Siva Academy', 'length': '17:40', 'views': '31,300',
  'why': 'Part of a tuning series that treats performance as a measurement problem, with FORALL SAVE EXCEPTIONS demonstrated. Watch this one and the bulk collect part before you touch a slow job.'},
 'Transactions, autonomous logging and running it in production': {
  'id': 'HYC4PvmmMzM',
  'title': 'What is pragma autonomous_transaction | Oracle PL/SQL Tutorial Videos | Mr.Vijay Kumar', 'channel': 'Naresh i Technologies', 'length': '14:43', 'views': '73K',
  'why': 'The mechanism explained with the transaction boundary drawn, including why the procedure must commit its own work. Long for the topic, and the only one found that treats it as a transaction question rather than a syntax trick.'},
}

DIAGRAMS = {"concept": {
  'Blocks: where PL/SQL runs and what it costs': {
    'svg': chain([
      {'t': 'Client calls the block', 's': 'one round trip from app to database', 'f': 'fails here: the app opens a connection per call, and the pool runs out first'},
      {'t': 'PL/SQL engine runs it', 's': 'variables, loops, IF, exceptions', 'f': 'fails here: a loop that computes for a minute holds a session and its locks'},
      {'t': 'Each SQL statement crosses', 's': 'a context switch to the SQL engine', 'f': 'fails here: 400,000 rows means 400,000 crossings, which is the slow-by-slow job'},
      {'t': 'SQL engine plans and runs', 's': 'one statement, one plan, one result', 'f': 'fails here: a type mismatch turns the index scan into a full scan'},
      {'t': 'Result back in PL/SQL', 's': 'the block continues or returns', 'f': 'fails here: a WHEN OTHERS THEN NULL swallows the error and the caller sees success'},
    ]),
    'caption': 'One PL/SQL block, and the five places it stops being fast or honest.',
    'steps': steps(
      ('Client calls the block', 'is the only network hop in the whole execution', 'a call with parameters, and a session', 'opening a connection per call exhausts the pool under load: pool the connections, and call the package once per batch rather than once per row'),
      ('PL/SQL engine runs it', 'executes the procedural part: variables, control flow, handlers', 'a stream of statements, some procedural and some SQL', 'long procedural work holds the session and any locks it took, so a report that computes in a loop blocks writers for its whole duration'),
      ('Each SQL statement crosses', 'hands the statement to the SQL engine', 'one context switch per statement', 'this is the cost that defines PL/SQL performance: a per-row loop pays it per row, and no amount of tuning inside the loop fixes that'),
      ('SQL engine plans and runs', 'parses, plans and executes the statement', 'rows or a count back to PL/SQL', 'a predicate that converts the column, or a bind with the wrong type, silently changes the plan, and the block gets blamed for the query'),
      ('Result back in PL/SQL', 'continues, returns, or raises', 'a value, or an exception to the caller', 'a handler that swallows the error returns success to a caller that cannot tell: log the error stack and re-raise unless recovery is real'),
    ),
  },
  'Bulk collect and FORALL: the only way to move many rows': {
    'svg': chain([
      {'t': 'Open the cursor', 's': 'one result set, not one row at a time', 'f': 'fails here: a cursor opened per call leaks until ORA-01000 maximum open cursors'},
      {'t': 'FETCH BULK COLLECT LIMIT', 's': '5,000 rows in one switch', 'f': 'fails here: no LIMIT pulls the whole table into memory and ORA-04030 kills the session'},
      {'t': 'Collection in memory', 's': 'an associative array or nested table', 'f': 'fails here: the collection keeps every row until the batch ends, so its size is your memory budget'},
      {'t': 'FORALL sends the DML', 's': 'one switch for the whole batch', 'f': 'fails here: one bad row aborts the batch, unless SAVE EXCEPTIONS is on'},
      {'t': 'Commit and next batch', 's': 'durable progress, bounded undo', 'f': 'fails here: a failure after the commit means the rerun must be idempotent'},
    ]),
    'caption': 'The bulk path, and the five ways a batch job still goes wrong.',
    'steps': steps(
      ('Open the cursor', 'defines the set you are about to move', 'an open cursor, and the snapshot it reads', 'a cursor opened inside a loop and never closed leaks until the session hits the open cursor limit: open once, close once, in the same block'),
      ('FETCH BULK COLLECT', 'moves a batch of rows in one context switch', 'a collection of up to LIMIT rows', 'without a LIMIT the collection grows to the size of the result set and the session runs out of private memory: pick a batch size you can justify'),
      ('Collection in memory', 'holds the batch while you work on it', 'rows available to procedural code', 'the batch size is a memory decision: 5,000 narrow rows is small, 5,000 rows with large LOBs is not, so measure rather than copy a number'),
      ('FORALL sends the DML', 'does the whole batch in one switch', 'row counts, and errors in SQL%BULK_EXCEPTIONS', 'a single constraint violation aborts the batch by default: add SAVE EXCEPTIONS when the input can contain bad rows, and report the indexes'),
      ('Commit and next batch', 'makes progress durable and keeps undo bounded', 'a committed batch, and a loop that continues', 'after a commit, a failure means the rerun starts from a half updated table: make the statement idempotent, or record a run id and clean up'),
    ),
  },
}}
