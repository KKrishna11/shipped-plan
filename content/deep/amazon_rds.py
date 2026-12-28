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
  id bigint primary key,
  customer_id bigint not null,
  placed_at timestamptz not null,
  status text not null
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
  {"name": "The three doors: network, credentials, disk",
   "body": "Security on RDS is three separate things and an interview will ask about all three. The network door is the security group and the subnet: the instance lives in a private subnet, and only the application's security group may reach the database port, never a CIDR that includes the office. The credential door is the master user and whatever the application uses, which should be a short-lived token or a secret that is rotated, not a password in an environment file. The disk door is encryption at rest with a KMS key, plus TLS required in transit. Each one is checked by a different person, so write down which check proves each door is closed.",
   "code": r'''# the instance: private subnet group, one security group, encryption, IAM auth on
aws rds create-db-instance \
  --db-instance-identifier orders \
  --db-instance-class db.r6g.large \
  --engine postgres \
  --allocated-storage 100 \
  --storage-type gp3 \
  --db-subnet-group-name orders-private \
  --vpc-security-group-ids sg-0a1b2c3d \
  --storage-encrypted \
  --kms-key-id alias/rds-orders \
  --enable-iam-database-authentication \
  --manage-master-user-password \
  --backup-retention-period 14

# only the application security group may connect, and only on 5432
aws ec2 authorize-security-group-ingress --group-id sg-0a1b2c3d \
  --protocol tcp --port 5432 --source-group sg-0appsg

# require TLS for every session, so a misconfigured client fails loudly
ALTER SYSTEM SET rds.force_ssl = 1;
SELECT pg_reload_conf();

# prove it, do not assume it
SELECT s.client_addr, s.ssl FROM pg_stat_ssl s WHERE NOT s.ssl;   -- must return no rows''',
   "lang": "bash"},
  {"name": "The four numbers you watch, and where the query plan lives",
   "body": "CloudWatch gives you the infrastructure story and the engine gives you the query story, and an interview answer needs both. Watch CPU utilisation, database connections against the limit, read and write IOPS against the volume's baseline, and replica lag if you have replicas. Then use the engine's own views for the slow query: pg_stat_statements ordered by total time, pg_stat_activity for what is running now and what is waiting on a lock. Performance Insights answers the question CloudWatch cannot, which is which SQL was responsible for the load at that minute, so enable it before you need it rather than during the incident.",
   "code": r'''-- what is running, and what is waiting
SELECT pid, state, wait_event_type, wait_event,
       now() - query_start AS running_for, left(query, 80) AS query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY running_for DESC
LIMIT 10;

-- which statements cost the most in total, not per call
SELECT calls, round(total_exec_time) AS total_ms,
       round(mean_exec_time, 2) AS mean_ms, rows,
       left(query, 90) AS query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;

-- a lock queue, which looks like a slow database and is not
SELECT blocked.pid AS blocked_pid, blocking.pid AS blocking_pid,
       left(blocking.query, 60) AS blocking_query
FROM pg_stat_activity blocked
JOIN pg_stat_activity blocking ON blocking.pid = ANY(pg_blocking_pids(blocked.pid));''',
   "lang": "sql"},
  {"name": "Replica lag and read-your-writes",
   "body": "A read replica is asynchronous, so it is behind by however long the primary took to ship and replay the write. That is fine for a report and wrong for the page a customer sees one second after paying. Measure the lag rather than trusting a dashboard, and route by intent: reads that follow a write in the same request go to the primary, everything that tolerates staleness goes to a replica. When a feature needs the best of both, keep a session pin for a few seconds after a write, or return the written row in the response so the next read is not on the critical path.",
   "code": r'''LAG_SQL = "select now() - pg_last_xact_replay_timestamp() as replica_lag"

class Router:
    """After a write, send this session to the primary for a few seconds."""
    def __init__(self, primary, replicas, pin_seconds=5.0):
        self.primary, self.replicas, self.pin_seconds = primary, replicas, pin_seconds
        self.pinned_until = {}

    def wrote(self, session_id, now):
        self.pinned_until[session_id] = now + self.pin_seconds

    def reader(self, session_id, now):
        if now < self.pinned_until.get(session_id, 0):
            return self.primary
        return self.replicas

r = Router(primary="db-primary", replicas="db-replica-pool")
r.wrote("sess-7", now=100.0)
print(r.reader("sess-7", now=102.0))     # db-primary
print(r.reader("sess-7", now=106.0))     # db-replica-pool
print(LAG_SQL)                           # the query that measures the RPO, run on the replica''',
   "lang": "python"},
  {"name": "Maintenance windows, minor versions and major upgrades",
   "body": "RDS patches the engine for you, inside a window you choose, and the choice is a trade between surprise and staleness. Turn on auto minor version upgrade so security fixes land without a ticket, and set the window in your quietest hour, because a minor upgrade restarts the instance even in Multi-AZ. Major versions are a different job: they change behaviour, extensions and query plans, so treat them as a project with a rehearsal, a rollback plan and a test against a restored copy. Read the release notes for the version you are moving to before you schedule it, because the one removed function is always in your code.",
   "code": r'''# keep minor versions current, inside a window you chose
aws rds modify-db-instance \
  --db-instance-identifier orders \
  --auto-minor-version-upgrade \
  --preferred-maintenance-window "sun:18:30-sun:19:30" \
  --apply-immediately

# see what the engine will do next, before it does it
aws rds describe-pending-maintenance-actions \
  --resource-identifier arn:aws:rds:ap-south-1:123456789012:db:orders

# rehearse a major upgrade on a restored copy, never on the primary
aws rds restore-db-instance-to-point-in-time \
  --source-db-instance-identifier orders \
  --target-db-instance-identifier orders-rehearsal \
  --restore-time 2026-12-20T02:00:00Z
aws rds modify-db-instance \
  --db-instance-identifier orders-rehearsal \
  --engine-version 16.4 \
  --apply-immediately''',
   "lang": "bash"},
  {"name": "Zero-downtime schema changes",
   "body": "A migration is a lock, and a lock on a hot table is an outage. The pattern that works is expand and contract: add the new column or table with a nullable or defaulted shape that old code ignores, deploy code that writes both and reads the new one, backfill in batches, then drop the old shape in a later release. On MySQL use an online DDL clause or an external tool for a large table rather than a plain ALTER, and on Postgres set a short lock_timeout so a blocked migration fails instead of queuing every query behind it. Every migration should be runnable twice, because the deploy that runs it will be retried.",
   "code": r'''-- expand: safe to run while the old code is live
ALTER TABLE orders ADD COLUMN IF NOT EXISTS fulfilment_state text;

-- backfill in batches, with a pause, so the primary keeps up
DO $$
DECLARE batch int := 0;
BEGIN
  LOOP
    UPDATE orders SET fulfilment_state = status
    WHERE fulfilment_state IS NULL AND id IN (
      SELECT id FROM orders WHERE fulfilment_state IS NULL LIMIT 1000
    );
    GET DIAGNOSTICS batch = ROW_COUNT;
    EXIT WHEN batch = 0;
    PERFORM pg_sleep(0.05);
  END LOOP;
END $$;

-- a migration that would lock the table should fail fast, not queue the world
SET lock_timeout = '3s';
ALTER TABLE orders ALTER COLUMN fulfilment_state SET NOT NULL;

-- contract, one release later, after no code reads the old column
ALTER TABLE orders DROP COLUMN status;''',
   "lang": "sql"},
  {"name": "Cross-region: RPO, RTO and what promotion really costs",
   "body": "A cross-region read replica is a disaster recovery tool, and its value is bounded by its lag: your recovery point objective is roughly the replication lag at the moment of failure, not the backup window. Write the two numbers down before the incident: how much data you can lose, and how long you can be down. Promotion is a command, but recovery is a sequence: promote the replica, repoint the application's secret or endpoint, warm the caches, confirm writes, and only then reopen traffic. Rehearse the sequence on a schedule, because the runbook you have never run is a hypothesis.",
   "code": r'''# the replica that makes the RPO real
aws rds create-db-instance-read-replica \
  --db-instance-identifier orders-ap-southeast \
  --source-db-instance-identifier arn:aws:rds:ap-south-1:123456789012:db:orders \
  --db-instance-class db.r6g.large \
  --region ap-southeast-1

# lag is the RPO: measure it, do not infer it from a green dashboard
SELECT now() - pg_last_xact_replay_timestamp() AS replica_lag;

# recovery: promote, then repoint, then verify, then open traffic
aws rds promote-read-replica --db-instance-identifier orders-ap-southeast --region ap-southeast-1
# 1. update the endpoint the application reads from (secret or parameter, never code)
# 2. run one write and read it back from the new primary
# 3. warm the cache, then shift traffic
# 4. keep the old region's instance read-only until the postmortem closes''',
   "lang": "bash"},
  {"name": "Parameter groups: the few that matter, and which restart",
   "body": "A parameter group is where the database's behaviour is configured, and the interview trap is not knowing which changes need a restart. In Postgres, work_mem, statement_timeout, idle_in_transaction_session_timeout, log_min_duration_statement and pg_stat_statements settings can be changed and reloaded; max_connections and shared_buffers are postmaster settings, so they need a reboot. On a default parameter group the settings you most need, the slow query log and pg_stat_statements, are often off, which is why the first hour of an incident has no evidence. Change them on a custom group before you need them, and record the change with the reason.",
   "code": r'''# a custom group, so a change is reviewable and reversible
aws rds create-db-parameter-group \
  --db-parameter-group-name orders-pg16 \
  --db-parameter-group-family postgres16 \
  --description "orders: slow query log on, statement timeout set"

# dynamic: apply with a reload, no restart
aws rds modify-db-parameter-group --db-parameter-group-name orders-pg16 \
  --parameters "ParameterName=log_min_duration_statement,ParameterValue=500,ApplyMethod=immediate" \
               "ParameterName=statement_timeout,ParameterValue=15000,ApplyMethod=immediate" \
               "ParameterName=idle_in_transaction_session_timeout,ParameterValue=30000,ApplyMethod=immediate"

# static: these need a reboot, so schedule it
aws rds modify-db-parameter-group --db-parameter-group-name orders-pg16 \
  --parameters "ParameterName=max_connections,ParameterValue=400,ApplyMethod=pending-reboot"

# prove the setting is live rather than assumed
SHOW log_min_duration_statement;
SHOW statement_timeout;''',
   "lang": "bash"},
  {"name": "Blue/green and the upgrade you can reverse",
   "body": "For a major version or a big parameter change, RDS offers a blue/green deployment: it builds a green copy with the new engine or settings, replicates from blue, and switches the endpoints when you say so. The value is the rehearsal and the reversal, not the switch: you can test the green environment with real traffic shape before the cutover, and the old environment still exists if the switch is wrong. The guardrail is lag, because replication has to catch up before the switch is safe, and a write-heavy table may never let it. Check the replication lag, run the smoke test, switch, then watch errors for the length of a business cycle.",
   "code": r'''# build the green environment with the new engine version
aws rds create-blue-green-deployment \
  --blue-green-deployment-name orders-pg16-cutover \
  --source arn:aws:rds:ap-south-1:123456789012:db:orders \
  --target-engine-version 16.4 \
  --target-db-parameter-group-name orders-pg16

# wait for it, then check the one number that decides whether the switch is safe
aws rds describe-blue-green-deployments \
  --blue-green-deployment-identifier bg-0a1b2c3d

# switch over only when replication lag is near zero and the smoke test passes
aws rds switchover-blue-green-deployment \
  --blue-green-deployment-identifier bg-0a1b2c3d \
  --switchover-timeout 300 \
  --no-delete-source

# rollback path: switch back to blue, which still exists because of --no-delete-source''',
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
  --auth '[{"AuthScheme":"SECRETS","SecretArn":"arn:aws:secretsmanager:ap-south-1:123456789012:secret:orders-proxy"}]' \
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
        return conn.execute("select id, status from orders where id = %s", (order_id,)).fetchone()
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
EXPLAIN ANALYZE SELECT customer_id, count(*) FROM orders
  WHERE placed_at >= now() - interval '30 days' GROUP BY 1;   -- the reporting query plan"""},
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
    "code": r"""# after INSERT INTO orders (id, customer_id, placed_at, status) VALUES (%s, %s, now(), 'new')
# RETURNING id, the next read in the same request is:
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
  {"q": "What are the three security doors on an RDS instance, and how do you prove each is closed?",
   "a": "Network: a private subnet and a security group that only the application's group can reach on the database port. Credentials: a rotated secret or a short-lived IAM token rather than a password in a file. Disk: encryption at rest with a KMS key plus TLS required for every session, which you prove by querying the connections that are not encrypted."},
  {"q": "Which numbers do you put on a dashboard for RDS, and which tool answers which question?",
   "a": "CloudWatch for CPU, connections against the limit, IOPS against the volume baseline and replica lag; the engine for query-level facts through pg_stat_statements, pg_stat_activity and lock waits. Performance Insights answers which SQL caused the load at a given minute, which CloudWatch cannot."},
  {"q": "A customer reads an empty page right after paying. What went wrong and how do you fix it?",
   "a": "The read after the write went to an asynchronous replica that was behind. Measure the lag, route reads that follow a write to the primary (or pin the session for a few seconds), and keep replicas for reads that tolerate staleness."},
  {"q": "How do you run a schema change on a hot table without downtime?",
   "a": "Expand and contract: add the new shape so old code still works, deploy code that writes both and reads the new one, backfill in batches, then drop the old shape a release later. Set a short lock_timeout so a blocked migration fails instead of queuing every query, and make the migration safe to run twice."},
  {"q": "What is your RPO with a cross-region read replica?",
   "a": "Roughly the replication lag at the moment of failure, so measure the lag rather than the backup window. Recovery is promote, repoint the endpoint, verify a write, warm caches, then open traffic, and it is only real if you have rehearsed it."},
  {"q": "Which parameter changes need a reboot, and why does it matter?",
   "a": "In Postgres, max_connections and shared_buffers are postmaster settings and need a reboot; work_mem, statement_timeout and the slow query log apply on reload. It matters because teams schedule a change, assume it is live, and diagnose an incident against settings that never took effect."},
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
