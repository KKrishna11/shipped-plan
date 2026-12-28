# -*- coding: utf-8 -*-
"""Deep page: Amazon RDS."""

from diagrams import chain, steps

PAGE = {
 "title": "Amazon RDS",
 "standfirst": "RDS is a database you rent rather than run: AWS patches the operating system, takes the backups, keeps a standby in another zone and hands you an endpoint. Everything above that line, the schema, the indexes, the queries, the connections and the capacity, is still yours, and almost every RDS incident starts on your side of it. The service removes the operations, not the engineering.",
 "what": {
  "plain": "Amazon Relational Database Service runs a relational engine, MySQL, PostgreSQL, MariaDB, Oracle, SQL Server or Db2, on a machine AWS manages for you. You choose an instance class, a storage type and a size, and you get an endpoint to connect to. AWS handles the operating system, the engine version patching, the automated backups, the standby copy in a second availability zone, and the failover when that zone has a problem. You handle the database itself: tables, indexes, queries, users, permissions, connection pooling and the decision about how big the instance needs to be. That split is the whole product.",
  "picture": "Think of a managed flat. The building handles the roof, the plumbing and the fire alarm, and someone else fixes them at three in the morning. You still choose the furniture, and if you put a piano on the fourth floor the ceiling is your problem. RDS is that arrangement: the undifferentiated work is gone, the consequences of your schema and your query patterns are not.",
  "aside": "The line is worth memorising because it explains most surprises. If the database is slow, the answer is almost always a query, an index or a connection count, and none of those are things a managed service can fix for you.",
 },
 "why": {
  "problem": "Running a relational database yourself means owning backups that you have actually tested, replication you have actually failed over, patching windows nobody wants, and a standby that is not quietly broken. Those are the tasks that go wrong at the worst moment, and they are the same for every team, which is exactly the definition of work worth renting. The point of renting is to move that work to somebody whose job it is.",
  "before": "Before managed databases, the standard answer was a database installed on an EC2 instance: you got root, you tuned everything, and you also got the pager for every disk full, every failed replica and every minor version upgrade. The trade has not disappeared, it has moved: you give up superuser access and some engine extensions in exchange for the operational surface being somebody else's job. The bill is the visible part of that trade.",
  "aside": "The failure mode to name: assuming managed means tuned. A default parameter group, a small instance and an unbounded connection pool will produce the same outage they would on your own hardware, only with a support ticket attached.",
 },
 "concepts": [
  {"name": "What RDS manages, and what it leaves to you",
   "body": "The managed side is a list you can check: the operating system and its patches, the database engine's minor versions, the automated backup and its retention window, the standby copy in a second availability zone, the failover, the monitoring hooks into CloudWatch, and the hardware underneath. The unmanaged side is longer and it is where the work is: the schema and its migrations, the indexes, the queries, the connection pool, the size of the instance, the security groups and IAM, and the data model itself. Two consequences follow. First, you cannot log into the host, so any diagnosis has to come from the engine's own views, the performance insights and the logs, which is a different skill from reading a top output. Second, the managed features only cover failures of the infrastructure, not failures of the design, and a missing index on a table with ten million rows is a design failure. The practical habit is to write the split on a whiteboard before an incident, because the argument about whose problem a slow query is always happens at the worst time.",
   "code": r"""-- yours
CREATE TABLE orders (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  customer_id bigint NOT NULL,
  total_cents bigint NOT NULL,
  placed_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX idx_orders_customer_placed ON orders (customer_id, placed_at DESC);
ALTER SYSTEM SET max_connections = 400;

-- theirs
-- os patching, engine minor version, automated backups, standby in another AZ,
-- failover, hardware, CloudWatch metrics

-- what you cannot do
$ psql -h mydb.abc123.ap-south-1.rds.amazonaws.com -U app
-- no shell, no root, no pg_hba.conf, no extensions outside the allowed list""",
   "lang": "sql"},
  {"name": "Instances, storage and the parameter group",
   "body": "An instance class decides memory, CPU and the baseline network, and memory is the one that matters most because it sets the buffer pool and, on MySQL and PostgreSQL, the connection ceiling you can afford. Burstable classes are cheap and accumulate CPU credits, which is fine for a staging database and a trap for a production one that is idle until a batch job arrives. Storage is a separate decision with its own failure modes: gp3 is the general purpose default, io1 and io2 are for workloads with a real IOPS requirement, and autoscaling raises the size when you cross a threshold up to a maximum you set, which is a ceiling that will eventually be reached. The parameter group is where the engine configuration lives, and it has a property that catches people: some parameters apply on the fly and some need a reboot, so a change that looks applied can be waiting for the next maintenance window. Choose the class from the memory the working set needs, not from the vCPU count on a pricing page, and revisit it when the data grows.",
   "code": r"""# storage with autoscaling, and a ceiling you chose on purpose
AllocatedStorage: 100          # GiB
StorageType: gp3
Iops: 3000
MaxAllocatedStorage: 500       # autoscaling stops here

# parameter group: which changes need a reboot
# dynamic  -> applied immediately
# static   -> pending-reboot until the instance restarts
SHOW max_connections;          # 100 on a small instance, not a limit you want
SELECT name, apply_type FROM pg_settings WHERE name = 'shared_buffers';
# apply_type: postmaster  -> a reboot, not a reload""",
   "lang": "yaml"},
  {"name": "Multi-AZ, read replicas and failover",
   "body": "These are two different features that get confused because both create a second copy of the data. Multi-AZ is availability: a synchronous standby in another availability zone, receiving every write before it is acknowledged, invisible to your application because it has no endpoint of its own. When the primary fails, the DNS name moves and clients reconnect, which is a gap of roughly a minute rather than an instant. Read replicas are scale: asynchronous copies you can read from, up to fifteen on the common engines, each with its own endpoint and each lagging by however long the primary took to ship the change. A replica is not a backup and not a failover target in the automatic sense, though you can promote one by hand. The design consequence is simple: Multi-AZ does not make reads faster, and replicas do not make you available. The two features answer different questions, and a design that uses one as the other will be both expensive and fragile.",
   "code": r"""-- primary: one endpoint, writes and consistent reads
-- orders.cluster-abc123.ap-south-1.rds.amazonaws.com:5432

-- Multi-AZ: no separate endpoint. failover = DNS moves.
-- read replicas: their own endpoints, asynchronous
-- orders-replica-1.abc123.ap-south-1.rds.amazonaws.com:5432

-- the read that must not be stale goes to the primary
SELECT * FROM orders WHERE id = 'ord_7f3a' FOR UPDATE;

-- replica lag is a number you should alert on, not assume away
SELECT now() - pg_last_xact_replay_timestamp() AS replica_lag;""",
   "lang": "sql"},
  {"name": "Backups, snapshots and point in time recovery",
   "body": "RDS gives you two things and they behave differently. Automated backups keep a continuous record for a retention window you set, up to thirty five days, and let you restore to any second inside it, which is what you want after a bad migration rather than after a disk failure. Manual snapshots are copies that stay until you delete them, which is what you want for a release boundary or a compliance requirement. Both restore by creating a new instance: new endpoint, new instance identifier, and whatever parameter group and security group you point it at, which is the detail that turns a five minute recovery into a fifty minute one if nobody wrote the runbook. The backup is not a backup until you have restored it, so the test is a scheduled exercise, not a document, and the same is true of the retention window: a table dropped twelve days ago is only recoverable if the window is longer than twelve days. Restoring is the easy half; the recovery includes every endpoint, secret and parameter that pointed at the old instance.",
   "code": r"""# automated backups: continuous, restore to a second
aws rds describe-db-instances --db-instance-identifier orders \
  --query 'DBInstances[0].{Retention:BackupRetentionPeriod,Window:PreferredBackupWindow}'
# Retention: 7, Window: 18:00-18:30

# point in time restore: a NEW instance with a NEW endpoint
aws rds restore-db-instance-to-point-in-time \
  --source-db-instance-identifier orders \
  --target-db-instance-identifier orders-restored \
  --restore-time 2026-12-28T10:45:00Z \
  --db-instance-class db.r6g.large \
  --db-parameter-group-name orders-prod \
  --vpc-security-group-ids sg-0a1b2c

# then: point the app at the new endpoint, verify, rename, and only then delete""",
   "lang": "bash"},
 ],
}

MORE = [
  {"name": "Connections, pooling and the proxy",
   "body": "A relational database gives each connection a process or a thread and a slice of memory, so the number of connections it can serve is a function of the instance size, not of your ambition. The default maximum on a small instance is around a hundred, and a serverless or containerised workload that opens a connection per invocation will reach that number during a traffic spike and then start refusing with a message that looks like an authentication failure. The fixes are in order of cost: a pool inside each application process with a bounded size, a pooler in front of the database, and RDS Proxy when the callers are short lived and numerous, because it multiplexes many client connections onto few database connections, handles IAM auth and Secrets Manager credentials, and shortens the reconnect after a failover by holding the client connections while the database moves. The one thing a pooler cannot fix is a long running transaction, because a connection held by a transaction is not available to multiplex. The number of connections is a design decision that shows up as an outage, so treat it like a schema change and review it.",
   "code": r"""# the failure: 400 lambdas, 400 connections, max_connections 100
# FATAL: remaining connection slots are reserved for non-replication superuser connections

# 1. bound the pool inside the app
pool = psycopg_pool.ConnectionPool(conninfo, min_size=2, max_size=10)

# 2. put a proxy in front for short lived callers
aws rds create-db-proxy \
  --db-proxy-name orders-proxy \
  --engine-family POSTGRESQL \
  --auth '[{"AuthScheme":"SECRETS","SecretArn":"arn:aws:secretsmanager:ap-south-1:123456789012:secret:orders-db-creds-AbCdEf"}]' \
  --role-arn arn:aws:iam::123456789012:role/rds-proxy \
  --vpc-subnet-ids subnet-1 subnet-2

# 3. and watch the number, not the symptom
SELECT count(*), state FROM pg_stat_activity GROUP BY state;""",
   "lang": "sql"},
  {"name": "Scaling reads and writes: replicas, sharding and where RDS stops",
   "body": "Reads and writes scale differently and the order of operations matters. First make the queries cheap, because an index costs nothing per month and an instance class costs a lot. Then add read replicas and route the reads that tolerate staleness to them, which buys headroom for the read heavy part of most workloads. Then raise the instance class, which is a reboot and a bill and buys both memory and connections. Writes are the hard part: a single primary takes all of them, and the next step is either a bigger instance or splitting the data, which is a decision about the schema rather than about RDS. Partitioning a large table inside one database is still RDS; sharding across several primaries is an application change with cross shard queries, distributed transactions and a rebalancing plan attached. The honest position is that most systems never need the last step, and the ones that do usually discover it by watching write latency on the primary stop responding to tuning. The cheapest scaling step is almost always an index, and the most expensive is a schema split done before it was needed.",
   "code": r"""-- step 1: the index that removes the scan
EXPLAIN ANALYZE SELECT * FROM orders WHERE customer_id = 'cus_9f2a' ORDER BY placed_at DESC LIMIT 20;
-- Seq Scan on orders  (rows=10000000) (actual time=4821.3..4821.3)

CREATE INDEX CONCURRENTLY idx_orders_customer_placed
  ON orders (customer_id, placed_at DESC);
-- Index Scan using idx_orders_customer_placed  (actual time=0.041..0.093)

-- step 2: replicas for reads that tolerate lag
-- step 3: instance class for memory and connections
-- step 4: split the data, which is an application change, not a knob""",
   "lang": "sql"},
  {"name": "Cost, and the levers that move it",
   "body": "The bill has five parts and they are not equally important: instance hours, storage GB months, provisioned IOPS if you chose io1 or io2, backup storage beyond the free allowance which is roughly the size of your provisioned storage, and data transfer out. Multi-AZ doubles the instance hours, which is the largest single line for most production databases and the one people forget when they compare a single instance to a competitor's price. The levers, in order of effect: right size the instance using the actual CPU and memory metrics rather than a guess, buy reserved instances for anything that will run for a year, set a retention window that matches your real recovery requirement instead of the maximum, delete snapshots that nobody will ever restore, and stop paying for a Multi-AZ standby on a development database that nobody would notice failing. The lever that is usually missing is the cheapest one: a query that scans a table every second costs more in instance size than any discount can recover. The bill is a design document: it says which decisions you made without measuring them.",
   "code": r"""# where the money actually goes
Instance hours        db.r6g.xlarge x 730h x 2 (Multi-AZ)   <- biggest line
Storage               gp3 500 GiB, provisioned, not used
Provisioned IOPS      only if io1/io2
Backup storage        beyond the allowance = provisioned storage size
Data transfer out     cross AZ and to the internet

# the levers
# 1. size from metrics, not from a guess
aws cloudwatch get-metric-statistics --namespace AWS/RDS \
  --metric-name CPUUtilization --dimensions Name=DBInstanceIdentifier,Value=orders \
  --period 3600 --statistics Average --start-time 2026-12-01T00:00:00Z --end-time 2026-12-28T00:00:00Z
# 2. reserved instances for anything that lives a year
# 3. retention window that matches the requirement
# 4. delete snapshots nobody will restore""",
   "lang": "bash"},
  {"name": "Aurora, and when to leave RDS",
   "body": "Aurora is a different storage engine behind a MySQL or PostgreSQL compatible interface: the data lives in a distributed volume replicated six ways across three availability zones, replicas read from the same volume instead of applying a log, and failover to a replica is faster because there is no log to catch up. It buys you more replicas, faster failover and storage that grows without you provisioning it, and it charges per I/O on top of the instance, which is a bill that behaves very differently from a gp3 volume. It also has a minimum cost that is higher than the smallest RDS instance, so a development database is usually cheaper on plain RDS. The decision rule that holds up: choose RDS when the workload is ordinary and the budget is small, choose Aurora when the read fan out or the failover time is the actual constraint, and do not migrate for the sake of it, because the compatible interface still hides differences in parameter groups, replication behaviour and query planning. The compatible interface hides real differences, so a migration deserves a benchmark on your own queries, not a feature comparison.",
   "code": r"""# the same application, two different bills
RDS PostgreSQL, db.r6g.large, Multi-AZ, gp3 100 GiB
  = instance hours x 2 + storage, predictable

Aurora PostgreSQL, db.r6g.large, 1 writer + 2 readers
  = instance hours x 3 + storage + I/Os read and written
  = cheaper for read heavy, more expensive for write heavy scans

# what changes in the code: mostly nothing
# what changes in operations: cluster endpoints, cluster parameter groups,
#   failover priority (tier 0 first), and a different backup model""",
   "lang": "bash"},
]

PAGE["concepts"].extend(MORE)

PAGE["worked"] = [
 {"title": "Too many connections at the traffic peak",
  "problem": "A serverless API on RDS PostgreSQL started returning authentication errors at peak, roughly 400 requests a second. The error was not authentication: the database was refusing new connections because the maximum was 100 and each function invocation opened its own.",
  "steps": [
   {"text": "Read the database's own view first, because the client error is a symptom and the count is the fact.",
    "code": r"""SELECT count(*) AS total,
       count(*) FILTER (WHERE state = 'idle') AS idle,
       count(*) FILTER (WHERE state = 'active') AS active
FROM pg_stat_activity;
-- total 100, idle 71, active 29
SHOW max_connections;   -- 100"""},
   {"text": "Confirm the pattern in the metrics: connections climbing with concurrency, CPU flat, latency rising only at the refusal point.",
    "code": r"""aws cloudwatch get-metric-statistics --namespace AWS/RDS \
  --metric-name DatabaseConnections --dimensions Name=DBInstanceIdentifier,Value=orders \
  --period 60 --statistics Maximum --start-time 2026-12-28T09:00:00Z --end-time 2026-12-28T11:00:00Z"""},
   {"text": "Bound the pool per process and put a proxy in front, so the number of database connections stops tracking the number of requests.",
    "code": r"""pool = psycopg_pool.ConnectionPool(conninfo, min_size=1, max_size=5)
# plus an RDS Proxy endpoint the functions connect to instead of the instance"""},
   {"text": "Move the app to the proxy endpoint and alert on the ratio, not on the error.",
    "code": r"""# app config: DATABASE_HOST = orders-proxy.proxy-abc123.ap-south-1.rds.amazonaws.com
# alarm: DatabaseConnections > 80 for 5 minutes"""},
  ],
  "final": "The instance was not too small, the callers were too many. A bounded pool plus a proxy turns hundreds of clients into a handful of connections, and the alarm on connection count catches the next version of the same mistake before users do. Write the number down: max_connections divided by the process count is the pool size, and everything else is a guess."},
 {"title": "A failover that took eleven minutes instead of one",
  "problem": "A Multi-AZ instance failed over during a zone disruption and the application was down for eleven minutes. AWS reported the failover completed in under two. The remaining nine were the application reconnecting.",
  "steps": [
   {"text": "Separate the two events in the logs: when the database became available, and when the application's first successful query landed.",
    "code": r"""# rds events
aws rds describe-events --source-identifier orders --source-type db-instance \
  --duration 60 --query 'Events[].[Date,Message]'
# 10:02:11  Multi-AZ instance failover started
# 10:02:49  Multi-AZ instance failover completed"""},
   {"text": "Look at the client side. The pool held connections to the old address, and its health check only ran every five minutes, so dead connections stayed in the pool.",
    "code": r"""pool = psycopg_pool.ConnectionPool(
    conninfo,
    max_size=10,
    check=psycopg_pool.ConnectionPool.check_connection,   # validate on checkout
    max_idle=60,                                          # recycle idle connections
    reconnect_timeout=30,
)"""},
   {"text": "Make the driver's DNS cache shorter than the failover window, and retry the first query with a bounded backoff.",
    "code": r"""# jvm: networkaddress.cache.ttl=5  (seconds, not the default forever)
# node: keep default dns lookup, do not cache the resolved IP yourself
for attempt in range(3):
    try:
        return query(sql, params)
    except OperationalError:
        time.sleep(0.2 * 2 ** attempt)"""},
   {"text": "Test it deliberately with a reboot with failover, and measure the gap end to end rather than trusting the console.",
    "code": r"""aws rds reboot-db-instance --db-instance-identifier orders --force-failover
# then: time from reboot to first successful application query"""},
  ],
  "final": "The database did its part in under a minute. The application took nine because it trusted a stale connection pool and a cached address. Failover readiness is a client side property, and the only way to know it is to force a failover on a Tuesday afternoon. The lesson generalises to every managed service: the infrastructure failover is fast, the client's recovery is the part you own."},
 {"title": "The migration that had to be undone at 10:45",
  "problem": "A migration dropped a column that a reporting job still used. The deploy was at 10:40 and the first failed report at 10:52. The fix was a point in time restore, but the restored instance came up with the wrong parameter group and no security group, so it was another forty minutes before anyone could connect.",
  "steps": [
   {"text": "Find the exact moment before the damage, which is the migration start, not the report failure.",
    "code": r"""# the migration ran at 10:40:12; restore to 10:40:00
aws rds restore-db-instance-to-point-in-time \
  --source-db-instance-identifier orders \
  --target-db-instance-identifier orders-restored \
  --restore-time 2026-12-28T10:40:00Z \
  --db-instance-class db.r6g.large"""},
   {"text": "Give the restored instance the parameter group and security group in the same call, because the defaults are not yours.",
    "code": r"""  --db-parameter-group-name orders-prod \
  --vpc-security-group-ids sg-0a1b2c \
  --db-subnet-group-name orders-private"""},
   {"text": "Verify the data before touching production traffic: the column exists, the row counts match, the reporting query runs.",
    "code": r"""SELECT count(*) FROM orders;                    -- matches the 10:40 snapshot
SELECT * FROM orders LIMIT 1;                   -- the dropped column is back
EXPLAIN ANALYZE SELECT customer_id, sum(total_cents)
  FROM orders GROUP BY customer_id;              -- the reporting query plan"""},
   {"text": "Write the runbook step that was missing, so the next restore is one command and not a search through the console.",
    "code": r"""# runbook: restore-orders.md
# 1. time = migration start minus one minute
# 2. same class, parameter group, subnet group, security group
# 3. verify row counts and the failing query
# 4. repoint the secret, redeploy, confirm, then delete the old instance"""},
  ],
  "final": "The restore was the easy part and took twelve minutes. The recovery took fifty because a restore creates a new instance with default settings and a new endpoint, and nobody had written down what to put back. The runbook is the artifact that turns a backup into a recovery. The runbook is worth more than the backup policy, because the policy is what you intended and the runbook is what you can do."},
 {"title": "The read your own write that came back empty",
  "problem": "A checkout flow wrote an order to the primary and immediately read it back through a read replica. Under load the replica lagged by up to two seconds and the customer saw an empty order page right after paying.",
  "steps": [
   {"text": "Reproduce with a deliberate lag rather than waiting for a busy day: write, then read from the replica immediately, in a loop.",
    "code": r"""SELECT now() - pg_last_xact_replay_timestamp() AS replica_lag;
-- 0.4s at idle, 1.9s under a write burst"""},
   {"text": "Find every read that follows a write in the same request, because those are the only ones that must be consistent.",
    "code": r"""# after INSERT INTO orders (customer_id, total_cents) VALUES (%s, %s) RETURNING id,
# the next read is the one that must hit the primary:
#   read_replica.get_order(order_id)   <- wrong
#   primary.get_order(order_id)        <- right"""},
   {"text": "Route by intent rather than by habit: a small primary client for read after write, replicas for everything that tolerates staleness.",
    "code": r"""def get_order(order_id, consistent=False):
    db = primary if consistent else replica_pool.pick()
    return db.query("SELECT * FROM orders WHERE id = %s", order_id)

order = get_order(oid, consistent=True)   # straight after the write"""},
   {"text": "Add the guard that catches the next one: a request scoped flag set by any write, read by the router.",
    "code": r"""# middleware: after any successful write, session["must_read_primary"] = True
# the read helper honours it for the rest of the request"""},
  ],
  "final": "Replicas are eventually consistent by construction, so a flow that reads its own write needs a route to the primary. Making that a request scoped flag rather than a judgement call at each call site is what stops the bug coming back with the next feature. Replicas are a scale tool with a consistency cost, and the cost is paid at the one place in the flow where it is most visible."},
]

PAGE["mistakes"] = [
 {"title": "Treating Multi-AZ as a read scaling strategy",
  "wrong": r"""# expect the standby to take read traffic
-- standby has no endpoint; the DNS name always points at the primary""",
  "right": r"""# Multi-AZ for availability, read replicas for reads
-- each replica has its own endpoint and its own lag""",
  "why": "Multi-AZ buys you a failover, not throughput: the standby is synchronous, invisible and idle for reads. A team that adds Multi-AZ to fix a slow dashboard pays double and gets the same latency, then concludes the database is the problem. Read replicas are the scaling feature, and they come with the consistency question that Multi-AZ does not."},
 {"title": "Never testing the restore",
  "wrong": r"""# retention 35 days, snapshots on, runbook says 'restore from snapshot'""",
  "right": r"""# quarterly: restore to a scratch instance, verify, time it, delete it""",
  "why": "A backup nobody has restored is a hope. The restore reveals the things documentation hides: the parameter group, the security group, the extension that is not available, the app that hard coded the old endpoint. The exercise costs an hour and a small instance, and it is the only evidence that recovery works."},
 {"title": "Leaving the connection count to chance",
  "wrong": r"""# every request opens a connection and closes it
conn = psycopg.connect(DSN)""",
  "right": r"""# a bounded pool per process, a proxy for many short lived callers
pool = psycopg_pool.ConnectionPool(DSN, min_size=2, max_size=10)""",
  "why": "Connections are a fixed resource tied to instance memory, and the failure arrives as an error that looks like something else. The count has to be bounded on purpose, with a number that comes from max_connections divided by the number of processes, and it has to be alerted on before it is reached."},
 {"title": "Deleting an instance with no final snapshot",
  "wrong": r"""aws rds delete-db-instance --db-instance-identifier orders --skip-final-snapshot""",
  "right": r"""aws rds delete-db-instance --db-instance-identifier orders \
  --final-db-snapshot-identifier orders-final-2026-12-28 \
  --deletion-protection""",
  "why": "A delete is the one operation with no undo and no point in time recovery behind it. Deletion protection plus a final snapshot makes the mistake reversible, and the cost is one setting that nobody notices until the day it saves the quarter."},
 {"title": "Letting the maintenance window decide your uptime",
  "wrong": r"""# auto minor version upgrade on, window at the default 03:00 local
# a surprise restart during a nightly batch""",
  "right": r"""# an explicit window you chose, tested upgrades, and a staging instance first""",
  "why": "Managed means AWS will patch, and the default schedule is not aligned to your traffic or your batch jobs. Choosing the window, testing the upgrade on a copy first, and knowing which parameters need the reboot turns an outage into planned work."},
]

PAGE["interview"] = [
 {"q": "What does RDS manage, and what does it not?",
  "a": "It manages the operating system, engine patching, backups and their retention, the Multi-AZ standby and failover, hardware and monitoring hooks. It does not manage the schema, indexes, queries, connection pooling, instance sizing or data model. Almost every performance incident is on the unmanaged side."},
 {"q": "Multi-AZ or read replicas?",
  "a": "They answer different questions. Multi-AZ is availability: a synchronous standby in another zone with automatic failover, no read endpoint. Read replicas are scale: asynchronous copies you can read from, with lag. Production usually needs Multi-AZ for the failover, and replicas only when reads are the bottleneck and the code tolerates staleness."},
 {"q": "What happens during a Multi-AZ failover, from the application's point of view?",
  "a": "The primary in one zone fails, the standby is promoted, and the DNS name moves to it. The database is unavailable for roughly a minute. The application sees connection resets, and then either reconnects or does not depending on how it caches DNS and how its pool validates connections, which is usually the longer part of the outage."},
 {"q": "How does point in time recovery work and what is the catch?",
  "a": "Automated backups keep a continuous record within the retention window, up to thirty five days, and you restore to any second inside it. The catch is that a restore creates a new instance with a new endpoint, and you must supply the parameter group, subnet group and security group, then repoint the application. That last part is what makes a restore a recovery."},
 {"q": "How do you handle connection limits?",
  "a": "Bound the pool per process to a number derived from max_connections divided by the number of processes, add a pooler for short lived callers, and use RDS Proxy when the callers are numerous and serverless. Alert on connection count as a ratio of the maximum rather than waiting for the refusal."},
 {"q": "Why is my replica returning stale data?",
  "a": "Because replication is asynchronous. The replica applies changes after the primary commits, so lag is a property of the design and a number you can read. Reads that follow a write in the same request must go to the primary, and that routing should be explicit rather than a judgement at each call site."},
 {"q": "How do you scale writes on RDS?",
  "a": "Make the queries cheap first, then raise the instance class, then split the data. Writes all land on one primary, so the only real horizontal step is partitioning across primaries, which is an application change with cross shard queries and rebalancing attached. Most systems never need it."},
 {"q": "What is the difference between a snapshot and an automated backup?",
  "a": "Automated backups are continuous within the retention window and support point in time restore; they expire. Snapshots are copies that persist until deleted and are the thing you keep for a release boundary or compliance. Both restore by creating a new instance."},
 {"q": "When would you choose Aurora over RDS?",
  "a": "When read fan out or failover time is the real constraint: Aurora has a distributed volume, replicas that read the same storage, faster failover and more replicas. It also bills per I/O and has a higher minimum, so a small or write heavy scanning workload is often cheaper on plain RDS."},
 {"q": "What is the first thing you check when RDS is slow?",
  "a": "The queries, not the instance. Performance Insights or pg_stat_statements for the top statements by total time, then the plan for the worst one, then whether an index would remove a scan. Only after that is a bigger instance the answer, and only with CPU and memory metrics showing saturation."},
]

PAGE["practice"] = [
 {"task": "Create a small RDS instance with a parameter group you control, a bounded retention window and Multi-AZ, then force a failover and measure the gap from your application's point of view.",
  "good": "The failover completes in about a minute, your client reconnects within a bounded time, and you can name the setting that decided how long the gap was. If you cannot state the number from memory afterwards, the exercise taught you nothing. That gap between what the console reports and what the client experiences is the whole subject of this page."},
 {"task": "Take a point in time restore of a database after a deliberate mistake, and write the runbook that the restore needed.",
  "good": "The restored instance comes up with the right parameter group, subnet group and security group, the verification queries pass, and the runbook is the file you actually used. That gap between what the console reports and what the client experiences is the whole subject of this page."},
 {"task": "Load test a small instance with an unbounded pool, watch connections hit the ceiling, then fix it with a pool and a proxy and compare.",
  "good": "The refusal disappears, the connection count stays flat as concurrency rises, and you can state the arithmetic between max_connections and pool size."},
]

PAGE["next"] = [
 ["DynamoDB", "dynamodb"],
 ["EC2", "ec2"],
 ["S3", "s3"],
]

COMPANY = [
 {"title": "A marketplace's order database",
  "context": "A marketplace runs its order and payment records on RDS PostgreSQL, one primary and two read replicas, with a Multi-AZ standby for the primary and a reporting job that reads from a replica.",
  "flow": [
   "The application writes to the primary through a bounded pool",
   "Checkout reads back its own write from the primary, everything else from replicas",
   "A nightly reporting job runs against a replica and is allowed to lag",
   "Failover moves the primary, and the pool reconnects through a proxy"],
  "failures": [
   {"what": "Checkout showed an empty order page right after payment.",
    "why": "The read after the write went to a replica that was lagging by almost two seconds under the payment burst.",
    "fix": "Read after write routes to the primary through a request scoped flag, replicas serve everything else."},
   {"what": "Peak traffic produced authentication errors from the database.",
    "why": "Four hundred concurrent requests each opened a connection against a maximum of one hundred.",
    "fix": "A bounded pool per process plus RDS Proxy, and an alarm on connection count at eighty percent of the maximum."},
   {"what": "A failover took eleven minutes of downtime.",
    "why": "The client pool held dead connections and the DNS cache never expired, so the application kept dialling the old address.",
    "fix": "Connection validation on checkout, a short DNS cache, bounded retries, and a forced failover in the quarterly test."},
  ],
  "question": "Which of these reads would a customer notice being two seconds stale, and which would nobody notice at all?"},
 {"title": "A payments platform's recovery drill",
  "context": "A payments company runs Aurora PostgreSQL with a writer and two readers, and has a regulatory requirement to demonstrate recovery from a bad deploy within an hour.",
  "flow": [
   "Every schema change is applied by a migration job that records its start time",
   "Automated backups keep a thirty five day window with point in time recovery",
   "The drill restores to the minute before a simulated bad migration",
   "The restored cluster is verified and then deleted, and the timings are recorded"],
  "failures": [
   {"what": "The first drill took ninety minutes and failed the requirement.",
    "why": "The restore used default parameter and security settings, so the application could not connect to the new cluster.",
    "fix": "The restore command now carries the cluster parameter group, subnet group and security group, and the runbook is versioned with the schema."},
   {"what": "A restore was attempted to a time before the retention window and was not possible.",
    "why": "The incident was noticed thirteen days late and the window had been shortened to seven to save on backup storage.",
    "fix": "The retention window is now set from the recovery requirement, and the cost saving was taken from unused snapshots instead."},
   {"what": "Readers served stale balances during a write burst.",
    "why": "The balance read after a transfer went to a reader, and Aurora replication lag is small but not zero.",
    "fix": "Balance reads after a write go to the writer endpoint, and lag is alerted on rather than assumed."},
  ],
  "question": "What would this drill prove if it were run once a year instead of once a quarter?"},
]

PROJECTS = [
 {"title": "A database you can fail over",
  "brief": "Stand up an RDS instance with Multi-AZ, a parameter group you own and a bounded pool, then force a failover and measure the outage from the client.",
  "time": "",
  "stack": "RDS, Multi-AZ, connection pooling, CloudWatch",
  "steps": ["Create the instance with your own parameter group and a retention window",
            "Bound the pool and add connection validation on checkout",
            "Force a failover and time the gap from the application",
            "Alarm on connections, replica lag and CPU"],
  "done": ["Failover costs about a minute of writes",
           "The client reconnects without a restart",
           "The alarm fires before users notice"],
  "learn": ""},
 {"title": "A restore runbook that works",
  "brief": "Break something on purpose, restore to a point in time, and write the runbook the restore actually needed.",
  "time": "",
  "stack": "automated backups, point in time restore, migrations",
  "steps": ["Record the migration start time before running it",
            "Restore to one minute before that time",
            "Supply parameter group, subnet group and security group",
            "Verify row counts and the failing query, then repoint"],
  "done": ["A restore is one command plus a verification step",
           "The new instance is reachable by the application",
           "The runbook was used, not written from memory"],
  "learn": ""},
 {"title": "A read path that knows its consistency",
  "brief": "Split reads between replicas and the primary by intent, with a request scoped flag for read after write.",
  "time": "",
  "stack": "replicas, routing, lag metrics",
  "steps": ["Add a replica and point the tolerant reads at it",
            "Set a flag after any write in the request",
            "Route flagged reads to the primary",
            "Alert on replica lag and on the flag being ignored"],
  "done": ["Read after write is never stale",
           "Replica traffic is most of the read volume",
           "Lag is visible before it becomes a bug report"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "practical", "debugging",
 "debugging", "system design", "fundamentals", "system design", "debugging",
]

DIAGRAMS = {
 "concept": {
  "Multi-AZ, read replicas and failover": {
   "svg": chain([
    {"t": "Application", "s": "one endpoint", "f": "caches the resolved IP forever"},
    {"t": "Primary", "s": "all writes", "f": "single writer saturated"},
    {"t": "Standby", "s": "synchronous, no reads", "f": "expected to take read traffic"},
    {"t": "Replicas", "s": "asynchronous reads", "f": "lag treated as zero"},
   ]),
   "caption": "One writer, a synchronous standby for availability and asynchronous replicas for reads, each with a different promise.",
   "steps": steps(
    ("Connect", "the client", "one endpoint", "a cached IP from before the failover"),
    ("Write", "the primary", "a committed row", "the writer overloaded"),
    ("Protect", "the standby", "a failover in about a minute", "reads sent to a standby with no endpoint"),
    ("Scale", "the replicas", "read capacity with lag", "a stale read after a write"),
   ),
  },
  "Backups, snapshots and point in time recovery": {
   "svg": chain([
    {"t": "Continuous backup", "s": "every change", "f": "retention too short"},
    {"t": "Restore point", "s": "the second before", "f": "the wrong moment chosen"},
    {"t": "New instance", "s": "new endpoint", "f": "app still points at the old one"},
    {"t": "Verify", "s": "counts and queries", "f": "traffic switched before a check"},
   ]),
   "caption": "A restore is a new database, not a rewind of the old one, and the recovery includes everything that points at it.",
   "steps": steps(
    ("Record", "the change", "a migration start time", "no timestamp to restore to"),
    ("Restore", "to a second", "a new instance", "defaults instead of your settings"),
    ("Check", "the data", "row counts and the failing query", "traffic moved first"),
    ("Cut over", "the application", "a new endpoint", "old endpoint still in config"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What RDS manages, and what it leaves to you": {
  "id": "tLp8pPNdDXQ",
  "title": "What is Amazon RDS and How It Works",
  "channel": "CBT Nuggets",
  "length": "12:55",
  "views": "40,058",
  "why": "Twelve minutes that draw the line clearly: what the service takes over and what stays with you. Older, and the console screenshots have moved on, but the explanation of the split has not.",
 },
 "Instances, storage and the parameter group": {
  "id": "2kMGY-SZMGA",
  "title": "Day 8 - Amazon RDS Tutorial [Complete Hands ON!]",
  "channel": "Cloud Champ",
  "length": "11:17",
  "views": "20,191",
  "why": "A hands on creation walkthrough with the instance class, storage and parameter options on screen, which is the fastest way to see how many decisions a create actually asks for. Pairs well with reading the parameter group docs afterwards.",
 },
 "Multi-AZ, read replicas and failover": {
  "id": "fW_prKJR79Y",
  "title": "Multi-AZ vs Read Replicas | Amazon RDS Tutorial for Beginners (2025)",
  "channel": "BeSA Cloud Academy",
  "length": "7:26",
  "views": "10,884",
  "why": "The clearest of the pool on the distinction that trips people up, with the failure cases named rather than implied. Watch this before any design conversation about availability.",
 },
 "Backups, snapshots and point in time recovery": {
  "id": "vJQ5Q3LOQOw",
  "title": "How do I restore data from an Amazon RDS database snapshot?",
  "channel": "Amazon Web Services",
  "length": "5:36",
  "views": "34,709",
  "why": "AWS showing its own restore flow, including the new instance and the settings it asks for. Short, official, and it makes the new endpoint consequence obvious rather than theoretical.",
 },
 "Connections, pooling and the proxy": {
  "id": "ULRnn6tIYu8",
  "title": "Introduction to RDS Proxy",
  "channel": "Amazon Web Services",
  "length": "12:14",
  "views": "82,595",
  "why": "The official introduction, and still the best explanation of what the proxy multiplexes, how it handles credentials and why failover is faster behind it. Dated in the console but accurate on the mechanism.",
 },
 "Scaling reads and writes: replicas, sharding and where RDS stops": {
  "id": "_MROZtLtCcA",
  "title": "Introduction to Amazon RDS Multi-AZ deployments",
  "channel": "Amazon Web Services",
  "length": "1:20",
  "views": "10,743",
  "why": "Honest gap: the pool has nothing good on scaling past replicas. This eighty second official clip is here for the deployment diagram it shows in passing, and the sharding reasoning on this page comes from practice rather than from a video.",
 },
 "Cost, and the levers that move it": {
  "id": "2Hbt5tgC1WA",
  "title": "5 PRO TIPS to SAVE MONEY on AWS RDS (CostOptimization)",
  "channel": "David Burgos",
  "length": "4:50",
  "views": "51",
  "why": "Five specific levers in five minutes: reserved capacity, storage, snapshots, Multi-AZ on non production and right sizing. Tiny channel and a small audience, but it names the same levers the bill shows.",
 },
 "Aurora, and when to leave RDS": {
  "id": "yHCwjAbwS6M",
  "title": "AWS MySQL Aurora Vs RDS - What one should I chose?",
  "channel": "Johnny Chivers",
  "length": "7:01",
  "views": "28,861",
  "why": "A practical comparison from someone who has migrated both ways, including the cost shape rather than only the feature list. The most useful seven minutes in the pool on when Aurora is the wrong answer.",
 },
}
C = []

C.append({
 "name": "Performance Insights and the slow query log",
 "lang": "python",
 "body": "Two different instruments, and they answer different questions. Performance Insights samples the active sessions and shows database load split by wait event, so you can see whether the time went to CPU, to disk reads, to locks or to waiting on the client. It shows you what the database was doing even when no individual statement was slow, which is how you catch a fleet of two millisecond queries saturating a box. The slow query log records individual statements that crossed log_min_duration_statement, which is the right tool for the tail: the one query that takes nine seconds and runs twice a day. Neither gives you totals, so enable pg_stat_statements and sort by total execution time. That sort is the one that finds the real cost, because a cheap query called a million times owns the total while the slow log points you at something that costs nothing overall. Send the logs to CloudWatch with a retention period rather than keeping them forever, and alert on database load and on replica lag, not on CPU alone, since a box waiting on IO can sit at thirty percent CPU while every request queues. The mistake people make is tuning the single slowest query and calling the incident closed while the actual total time sits in a query called from a loop.",
 "code": """# the slow log tells you about the tail; totals tell you about the cost
import re
from collections import defaultdict

LOG = '''2026-03-01 09:00:01 UTC:LOG:  duration: 2100.442 ms  statement: SELECT * FROM orders WHERE id = 841233
2026-03-01 09:00:02 UTC:LOG:  duration: 2.100 ms  statement: SELECT * FROM order_items WHERE order_id = 841233
2026-03-01 09:00:03 UTC:LOG:  duration: 1.900 ms  statement: SELECT * FROM order_items WHERE order_id = 841234
2026-03-01 09:00:04 UTC:LOG:  duration: 2.300 ms  statement: SELECT * FROM order_items WHERE order_id = 841235
2026-03-01 09:00:05 UTC:LOG:  duration: 900.000 ms  statement: SELECT count(*) FROM orders WHERE created_at::date = '2026-03-01'
'''

line = re.compile(r"duration: ([0-9.]+) ms  statement: (.+)")
stats = defaultdict(lambda: {"calls": 0, "total": 0.0})

def normalize(sql):
    # collapse the parts that vary so the same query shape groups together
    return re.sub(r"= [0-9]+", "= ?", re.sub(r"'[^']*'", "?", sql)).strip()

for entry in LOG.strip().splitlines():
    m = line.search(entry)
    if not m:
        continue
    ms, sql = float(m.group(1)), normalize(m.group(2))
    stats[sql]["calls"] += 1
    stats[sql]["total"] += ms

print("%-72s %6s %10s %10s" % ("query", "calls", "total_ms", "mean_ms"))
for sql, s in sorted(stats.items(), key=lambda kv: -kv[1]["total"])[:3]:
    print("%-72s %6d %10.1f %10.1f" % (sql[:72], s["calls"], s["total"], s["total"] / s["calls"]))""",
})

C.append({
 "name": "Vertical versus horizontal scaling",
 "lang": "bash",
 "body": "Vertical scaling means a bigger instance: more vCPU, more memory, more IOPS, one endpoint, and no application change at all. It is almost always the first move, because it is a console change, and it is usually the right one up to a point, because a database that fits its working set in memory is dramatically faster than one that does not. The costs are a maintenance window or a failover while the instance class changes, a hard ceiling at the largest class, and a price curve that is not linear, so the last doubling costs far more than the first. Horizontal scaling splits into two very different things. Read replicas add read capacity, but replication is asynchronous, so every query that cannot tolerate stale data still has to go to the primary, and the app has to be told which endpoint to use. Sharding adds write capacity, and it is a data model change with application routing, cross shard queries and rebalancing to go with it. The order of operations that avoids pain is: fix the index, fix the query, pool the connections, cache what is hot, archive what is cold, then scale up, then scale reads out, and only then shard. The mistake people make is sharding for a write problem that turned out to be an unindexed update touching the whole table.",
 "code": """# vertical: one instance class change, one short failover
aws rds modify-db-instance \\
  --db-instance-identifier orders \\
  --db-instance-class db.r6g.4xlarge \\
  --apply-immediately

# horizontal for reads: an asynchronous replica with its own endpoint
aws rds create-db-instance \\
  --db-instance-identifier orders-replica-1 \\
  --source-db-instance-identifier orders \\
  --db-instance-class db.r6g.2xlarge \\
  --availability-zone ap-south-1b \\
  --no-publicly-accessible

# how far behind is the replica, and is that acceptable for the read you route there
aws cloudwatch get-metric-statistics \\
  --namespace AWS/RDS --metric-name ReplicaLag \\
  --dimensions Name=DBInstanceIdentifier,Value=orders-replica-1 \\
  --start-time "$(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%SZ)" \\
  --end-time "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \\
  --period 60 --statistics Maximum

# the headroom check before buying a bigger box
aws cloudwatch get-metric-statistics \\
  --namespace AWS/RDS --metric-name CPUUtilization \\
  --dimensions Name=DBInstanceIdentifier,Value=orders \\
  --start-time "$(date -u -d '24 hours ago' +%Y-%m-%dT%H:%M:%SZ)" \\
  --end-time "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \\
  --period 300 --statistics Average Maximum""",
})

C.append({
 "name": "Sharding and partitioning",
 "lang": "python",
 "body": "Partitioning and sharding are not the same thing and interviewers use them to check whether you know it. Partitioning splits one table into physical children inside one database, which buys pruning, cheap retention and smaller indexes, and buys no write capacity at all, because every partition still lives on the same primary. Sharding splits rows across independent databases, each with its own primary, which does add write capacity and adds a list of problems: the shard key has to spread load, routing has to happen in the application or a router service, a query without the key becomes a scatter gather across every shard, a transaction that touches two shards needs two phase commit or a saga, and a hot tenant still lands on one shard no matter how many you add. Pick the shard key from the dominant access pattern, usually tenant or customer, keep it immutable, and accept that cross tenant reporting moves to a warehouse. Rebalancing has to be planned before the first hot shard, because moving rows later means dual writes or downtime. The mistake people make is sharding on an auto increment id, which spreads inserts but makes every read that is not by id a scatter gather, and leaves the newest rows all on one shard.",
 "code": """# a shard router: the key decides the shard, and a query without the key fans out
import hashlib

SHARDS = ["orders-0", "orders-1", "orders-2", "orders-3"]

def shard_for(tenant_id):
    digest = hashlib.sha256(str(tenant_id).encode()).digest()
    return SHARDS[digest[0] % len(SHARDS)]

def get_order(tenant_id, order_id):
    # one shard: the tenant is in the key, so this is a single lookup
    return (shard_for(tenant_id), "SELECT * FROM orders WHERE id = %s", (order_id,))

def count_all_orders():
    # no tenant in the query: this is a scatter gather, one query per shard plus a merge
    return [(s, "SELECT count(*) FROM orders", ()) for s in SHARDS]

# where the tenants actually land, and the whale that makes one shard hot
tenants = list(range(1, 21)) + [7] * 40          # tenant 7 is ten times the others
load = {s: 0 for s in SHARDS}
for t in tenants:
    load[shard_for(t)] += 1
print("rows per shard:", load)
print("hottest shard carries", max(load.values()), "of", len(tenants), "tenants")
print("single lookup:", get_order(7, 841233))
print("scatter gather shards:", [s for s, _sql, _args in count_all_orders()])""",
})

C.append({
 "name": "Aurora versus RDS: the decision",
 "lang": "bash",
 "body": "RDS runs a database on an instance with EBS storage behind it. Aurora keeps the same engines but replaces the storage layer with a distributed volume that replicates across three availability zones, and that single change drives everything else. Replicas read the same storage pages instead of replaying a log, so replica lag is a fraction of what an RDS read replica shows, and adding a replica does not copy the data again. Storage grows on its own, so you stop provisioning IOPS and capacity, and failover is handled by the cluster endpoint, which means the application must use the writer endpoint for writes and the reader endpoint for reads rather than a single address. What you pay for that is a higher price per hour, a smaller set of instance classes, engine versions that trail the community release, and a few extension and feature gaps that matter to some workloads. RDS is the better answer for a small database where cost dominates, for a workload pinned to a specific engine version or extension, and for teams who want the most predictable bill. Aurora is the better answer for spiky read heavy traffic, for fast failover with many replicas, and for storage that grows faster than you want to plan for. The mistake people make is migrating to Aurora for the failover story and then pointing the whole application at the writer endpoint, which throws away the reader capacity they are paying for.",
 "code": """# what each one gives you, in the shape the API returns
aws rds describe-db-instances --db-instance-identifier orders \\
  --query 'DBInstances[0].{class:DBInstanceClass, multiAZ:MultiAZ, storage:AllocatedStorage,
                           endpoint:Endpoint.Address, replicas:ReadReplicaDBInstanceIdentifiers}'

aws rds describe-db-clusters --db-cluster-identifier orders-aurora \\
  --query 'DBClusters[0].{engine:Engine, version:EngineVersion, members:DBClusterMembers,
                          writer:Endpoint, reader:ReaderEndpoint, storage:AllocatedStorage}'

# the application needs both endpoints, not one
export WRITER="orders-aurora.cluster-abc123.ap-south-1.rds.amazonaws.com"
export READER="orders-aurora.cluster-ro-abc123.ap-south-1.rds.amazonaws.com"

# replica lag on the engine you chose, measured rather than assumed
psql "host=$WRITER dbname=orders user=app" -c \\
  "SELECT client_addr, state, sent_lsn, replay_lsn,
          pg_wal_lsn_diff(sent_lsn, replay_lsn) AS lag_bytes
   FROM pg_stat_replication;" """,
})

C.append({
 "name": "Serverless v2",
 "lang": "bash",
 "body": "Aurora Serverless v2 sizes itself in Aurora Capacity Units, and you set a floor and a ceiling instead of an instance class. Capacity moves in small steps as load changes, which suits a workload with long quiet periods and sharp bursts: a staging environment, an internal tool, an application whose traffic is concentrated in one window. Two numbers decide the experience. The ceiling caps what a burst can reach, so a query that needs more memory than the top ACU will still spill and slow down. The floor decides how fast a burst is served, because scaling is quick but not instant, and a cold low floor means the first seconds of a burst run on too little capacity. A floor of half an ACU is cheap and fine for idle development, and wrong for anything with a latency budget. It is not a way to make an idle database free: the floor is billed continuously, and while newer engine versions can scale to zero after a long idle period, that behaviour depends on the version and the configuration, so do not design a cost model around it without checking the current documentation. The mistake people make is setting the ceiling low to control cost and then debugging slow queries that are actually starved for memory.",
 "code": """# a v2 cluster: the floor is your latency insurance, the ceiling is your blast radius
aws rds create-db-cluster \\
  --db-cluster-identifier orders-aurora \\
  --engine aurora-postgresql \\
  --engine-version 16.4 \\
  --master-username app_admin \\
  --manage-master-user-password \\
  --serverless-v2-scaling-configuration MinCapacity=2,MaxCapacity=32 \\
  --enable-cloudwatch-logs-exports postgresql

aws rds create-db-instance \\
  --db-instance-identifier orders-aurora-1 \\
  --db-cluster-identifier orders-aurora \\
  --db-instance-class db.serverless \\
  --engine aurora-postgresql

# change the envelope without recreating anything
aws rds modify-db-cluster \\
  --db-cluster-identifier orders-aurora \\
  --serverless-v2-scaling-configuration MinCapacity=4,MaxCapacity=64 \\
  --apply-immediately

# did the envelope actually fit the workload, or was it pinned at the ceiling
aws cloudwatch get-metric-statistics \\
  --namespace AWS/RDS --metric-name ACUUtilization \\
  --dimensions Name=DBClusterIdentifier,Value=orders-aurora \\
  --start-time "$(date -u -d '24 hours ago' +%Y-%m-%dT%H:%M:%SZ)" \\
  --end-time "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \\
  --period 300 --statistics Maximum Average""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "Tuning the slowest query and missing the total",
  "wrong": "The slow query log shows one statement at two seconds, so that statement gets an index and the incident is closed, while a two millisecond query called a million times still owns most of the load.",
  "right": "Sort pg_stat_statements by total execution time, then use Performance Insights to see which wait event the load actually sits on.",
  "why": "Cost is calls multiplied by time. The slow log is a tail detector, not a cost model, and the query that hurts is usually the one that looks cheap.",
 },
 {
  "title": "Sharding to fix a write problem that is not one",
  "wrong": "Writes are slow, so the team shards the orders table across four databases, then finds the same slow writes on every shard.",
  "right": "Check the index, the lock and the transaction length first. Shard only when one primary has genuinely run out of write capacity after the cheaper fixes.",
  "why": "An unindexed update or a long transaction follows you to every shard, and now you have four databases and a router to debug as well.",
 },
 {
  "title": "Pointing the whole app at the Aurora writer endpoint",
  "wrong": "The cluster is migrated for the failover and the read scaling, and every service keeps its single connection string pointing at the writer endpoint.",
  "right": "Writes and read-your-writes go to the writer endpoint, everything tolerant of a few milliseconds of lag goes to the reader endpoint, and the app is explicit about which is which.",
  "why": "The reader endpoint is where the replica capacity lives. Using one address for everything means paying for replicas that serve no traffic.",
 },
])

PAGE["interview"].extend([
 {"q": "Performance Insights shows high load but no query in the slow log. How is that possible?",
  "a": "Because load is sessions multiplied by time, and a fleet of fast queries can saturate a box without any single one crossing the slow log threshold. Performance Insights samples active sessions and splits them by wait event, so you see whether the time is CPU, IO, locks or client wait, then pg_stat_statements sorted by total time tells you which statement shape is responsible."},
 {"q": "When do you scale up and when do you scale out?",
  "a": "Scale up while the working set still fits in memory and the biggest class is still affordable, because it is a single change with no application work. Scale out reads with replicas when reads dominate and the queries can tolerate replication lag. Shard only when a single primary cannot take the write rate after indexes, pooling and archiving have been fixed, because sharding is a data model change."},
 {"q": "What is the difference between partitioning and sharding?",
  "a": "Partitioning splits one table into children inside one database, which helps pruning, retention and index size but adds no write capacity. Sharding puts rows on separate databases with separate primaries, which does add write capacity and brings routing, scatter gather queries, cross shard transactions, rebalancing and per shard operations with it."},
 {"q": "Give me the case for RDS over Aurora, and the case against.",
  "a": "For: lower hourly price, the widest set of instance classes and engine versions, extensions the community has, and a bill that is easy to predict. Against: slower failover, asynchronous replicas that copy the data and lag, and storage and IOPS you have to size yourself. Aurora wins on fast failover, many replicas with minimal lag and storage that grows itself, at a higher price and with some engine and extension lag."},
 {"q": "How do you size an Aurora Serverless v2 floor?",
  "a": "From the latency budget, not the bill. The floor is what a burst runs on before scaling catches up, so it has to cover the smallest load you must serve without spilling, and the ceiling has to cover the peak or the burst gets capped. Then watch ACUUtilization: if it sits at the ceiling, the ceiling is the bottleneck, and if it never leaves the floor, you are paying for headroom you are not using."},
])

INTERVIEW_KINDS.extend(["debugging", "system design", "fundamentals", "practical", "practical"])
