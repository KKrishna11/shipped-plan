# -*- coding: utf-8 -*-
"""Deep page: Amazon RDS."""
from diagrams import chain, steps  # EXTRA-BLOCK

PAGE = {
 "title": "Amazon RDS",
 "standfirst": "RDS is a database with an operator attached: AWS runs the host, the patching, the backups and the failover, and you keep the schema, the queries, the connections and the bill. Almost every RDS incident is one of those four, and none of them are on the host.",
 "what": {
 "plain": """RDS runs a database engine (PostgreSQL, MySQL, MariaDB, SQL Server, Oracle) on a machine you never log into. You choose an instance class, a storage type and size, an engine version and a parameter group; AWS gives you an endpoint, a hostname that resolves to whichever machine is currently primary. Everything you would do on a self-managed database still applies inside it: schemas, indexes, transactions, vacuum, locks. What changes is who owns the host: patching the OS, replacing failed hardware, taking the nightly backup, shipping the write-ahead log to S3, and promoting a standby when the primary dies are AWS operations with an API and a price, not your 2am page.""",
 "picture": """A three-tier app: two application servers behind a load balancer, one db.r6g.xlarge PostgreSQL instance in Multi-AZ, an admin dashboard that runs heavy reports, and a nightly batch job. On a normal Tuesday the dashboard's report holds a five-minute transaction open, the batch job starts, and the primary's CPU sits at 96 percent while checkout p99 goes from 90 ms to four seconds. Nobody changed the application. The database was doing exactly what it was asked to do, and the shape of the load, not the code, is what took the site down. The fix is a read replica and a statement timeout, both of which are RDS settings plus one line of application code.""",
 "aside": """The mental model that pays: RDS is a database plus an operator, and the operator only does what you configure. A backup window you never set, a retention period you left at the default, a parameter group you never touched, a replica you never created: all of those are decisions you made by not making them, and each one has an incident attached.""",
 },
 "why": {
 "problem": """Running your own database means owning the parts that are boring until they are catastrophic: backups that restore, a standby that actually promotes, minor version security patches, disk that does not fill at 3am, and a machine replacement when the host dies. Doing that well is a specialism. RDS turns each of those into a checkbox with a price, which is why a two-person startup and a bank both run production databases on it.""",
 "before": """Before managed databases, a team bought a server, installed the engine, wrote a cron job with pg_dump, and hoped. Failover was a documented procedure with a human in it. The dump restored to the last night, so the worst case was up to 24 hours of data. A disk filled and the database stopped accepting writes. The change RDS made was not the database: it was that backups, failover, patching and storage growth became API calls with an owner and an SLA.""",
 "aside": """The trade is that you lose the host and inherit the configuration surface. You cannot ssh in to raise a kernel limit or install an extension from source, and you cannot fix a bad parameter by editing a file. That is a real loss, and it is why teams with unusual workloads still run databases on EC2. For everyone else, the operator is worth the constraints.""",
 },
 "concepts": [
 {"name": "A managed database is a database plus an operator",
 "body": """An RDS instance is an engine process on a host you cannot reach, with an endpoint in front of it. The endpoint is a DNS name that points at the current primary; you never connect to an IP, because the IP changes during failover. The instance has an identifier, an engine and version, a class, a storage configuration, a subnet group that decides which VPC subnets it can live in, a security group that decides who may reach port 5432, a parameter group that decides the engine's settings, and a set of maintenance and backup windows. All of that is describable with one API call, which is the honest way to see what you actually have. Read the instance description before you debug anything: half of "why is it slow" is answered by the class, the storage type and the parameter group that are already there.""",
 "code": r"""aws sts get-caller-identity
# {"UserId": "AROA...:deploy", "Account": "111122223333", "Arn": "arn:aws:sts::111122223333:assumed-role/deploy/ci"}

# everything that defines this instance, in one call
aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].[DBInstanceClass,Engine,EngineVersion,MultiAZ,AvailabilityZone,AllocatedStorage,StorageType,BackupRetentionPeriod,PreferredBackupWindow,PreferredMaintenanceWindow,PubliclyAccessible,StorageEncrypted]' \
 --output table

# what the engine version can become, before you plan an upgrade
aws rds describe-db-engine-versions --engine postgres --engine-version 15.7 \
 --query 'DBEngineVersions[0].ValidUpgradeTarget[].[EngineVersion,IsMajorVersionUpgrade]' --output table

# is the endpoint actually the primary, and which host is behind it?
dig +short orders.abc123.ap-south-1.rds.amazonaws.com
psql "host=orders.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app sslmode=verify-full" \
 -c "select version(), pg_is_in_recovery();\"""",
 "lang": "bash"},
 {"name": "Instances, storage and the two ways to scale",
 "body": """You scale an RDS instance in exactly two directions: a bigger machine, or more machines. The class (db.t4g.medium, db.r6g.xlarge, db.m8g.4xlarge) sets CPU and memory, and memory matters more than CPU because the buffer pool or shared_buffers decides how much of your working set stays in RAM. Storage is separate: gp3 gives a baseline of 3000 IOPS and 125 MB/s at any size and scales up to 16000 IOPS and 1000 MB/s for a price; io2 gives guaranteed IOPS with a durability guarantee; gp2 gives 3 IOPS per GB with burst credits, which is why a small gp2 volume looks fast in staging and stalls in production once the credits are gone. Storage can grow automatically up to a maximum you set, and it only ever grows: there is no shrink, so a typo in max-allocated-storage is permanent. Class changes and storage changes both take time, and a class change needs a reboot, which is a failover if you are Multi-AZ.""",
 "code": r"""# a class change is a reboot: do it in the window, or accept the failover
aws rds modify-db-instance --db-instance-identifier orders \
 --db-instance-class db.r6g.xlarge --apply-immediately

# grow storage with a ceiling, so a runaway table does not stop writes at 3am
aws rds modify-db-instance --db-instance-identifier orders \
 --allocated-storage 500 --max-allocated-storage 2000 \
 --storage-type gp3 --iops 12000 --storage-throughput 500 \
 --apply-immediately

aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].[AllocatedStorage,MaxAllocatedStorage,StorageType,Iops,StorageThroughput,StorageEncrypted]'

# the two numbers that decide whether storage is your bottleneck
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ReadIOPS \
 --dimensions Name=DBInstanceIdentifier,Value=orders \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z \
 --period 300 --statistics Average Maximum

aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name DiskQueueDepth \
 --dimensions Name=DBInstanceIdentifier,Value=orders \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z \
 --period 300 --statistics Maximum""",
 "lang": "bash"},
 {"name": "Multi-AZ is a standby, not a second server",
 "body": """Multi-AZ keeps a second copy of the database in a different availability zone, updated synchronously: a commit returns only after the standby has the same write-ahead log. It is not readable, it does not share load, and it does not exist to make queries faster. What it buys is that when the primary's host, network or storage fails, AWS flips the endpoint's DNS record to the standby and the database is back with the same data and roughly a 60 to 120 second outage. Your application sees connections dropped and the hostname resolve somewhere new, so a client that caches DNS forever, or a pool that holds dead connections, will stay broken after the database has recovered. Backups are taken from the standby, which is why a heavy snapshot does not slow your writes. Multi-AZ doubles the instance cost and is the cheapest high availability you will ever buy, but it is not a backup: a delete is replicated to the standby in milliseconds.""",
 "code": r"""aws rds modify-db-instance --db-instance-identifier orders --multi-az --apply-immediately
aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].AvailabilityZone'          # the primary's zone

# rehearse the failover in a quiet window: this is the only way to know the app survives
aws rds reboot-db-instance --db-instance-identifier orders --force-failover

# what actually happened, and how long it took
aws rds describe-events --source-type db-instance --source-identifier orders --duration 60 \
 --query 'Events[].[Date,Message]' --output table
# 2026-12-28T02:14:09Z  Multi-AZ instance failover started.
# 2026-12-28T02:15:31Z  DB instance restarted

# and the number your app must be able to survive: how long a TCP connect hangs
time psql "host=orders.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "select 1;\"""",
 "lang": "bash"},
 {"name": "Read replicas and the lag you have to design for",
 "body": """A read replica is an asynchronously copied instance you can query. It is created from a snapshot, then kept current by shipping the write-ahead log, so it is always some milliseconds to some seconds behind. That lag is the whole design problem: a read replica is fine for a dashboard, a search page and an export, and wrong for the read that immediately follows a write, because the user will see their own change missing. Route by intent, not by convenience: reads that must see the write go to the primary, reads that tolerate a second of staleness go to the replica, and the application should know which is which. Replicas can chain (a replica of a replica), can be promoted to a standalone instance in a region far away, and can be cross-region, which is a disaster recovery plan with a lag measured in seconds. Watch ReplicaLag, and treat a growing lag as an incident, not a metric.""",
 "code": r"""aws rds create-db-instance-read-replica --db-instance-identifier orders-ro \
 --source-db-instance-identifier orders --db-instance-class db.r6g.large \
 --availability-zone ap-south-1b --no-auto-minor-version-upgrade

aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ReplicaLag \
 --dimensions Name=DBInstanceIdentifier,Value=orders-ro \
 --start-time 2026-12-27T00:00:00Z --end-time 2026-12-28T00:00:00Z \
 --period 60 --statistics Maximum

# on the replica itself: how far behind am I, in seconds and in bytes
psql "host=orders-ro.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "
 select now() - pg_last_xact_replay_timestamp() as replay_lag,
 pg_is_in_recovery() as is_replica;\"""",
 "lang": "bash"},
 {"name": "Backups, snapshots and point-in-time recovery",
 "body": """Two different things share the word backup. Automated backups are the daily snapshot plus continuous log shipping that let you restore to any second inside your retention window; set the retention to 0 and both disappear, which is the most expensive single default in RDS. Manual snapshots are named copies you keep until you delete them, and they are what you take before a migration. A restore never overwrites the instance: it creates a new one from a snapshot or a point in time, and you then point the application at it. That detail is why a restore is a rehearsed procedure and not a button: the new instance needs a subnet group, a security group, a parameter group, and a DNS change or a connection-string deploy. Deletion protection and a final snapshot on delete are the two settings that turn a mistake into an inconvenience.""",
 "code": r"""# 14 days of point-in-time recovery, in a window you chose
aws rds modify-db-instance --db-instance-identifier orders \
 --backup-retention-period 14 --preferred-backup-window "18:30-19:00" \
 --deletion-protection --copy-tags-to-snapshot --apply-immediately

# the named snapshot you take before a risky migration
aws rds create-db-snapshot --db-instance-identifier orders \
 --db-snapshot-identifier orders-pre-migration-20261228

# restore to the second before the bad delete, into a new instance
aws rds restore-db-instance-to-point-in-time \
 --source-db-instance-identifier orders \
 --target-db-instance-identifier orders-restore-0612 \
 --restore-time 2026-12-28T02:14:00Z \
 --db-instance-class db.r6g.large --db-subnet-group-name app-db \
 --vpc-security-group-ids sg-0a1b2c3d4e5f60718 --no-multi-az

# prove the restore is the data you wanted, before anyone re-points traffic
psql "host=orders-restore-0612.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "
 select count(*) from orders where created_at > '2026-12-27';
 select max(id) from orders;\"""",
 "lang": "bash"},
 {"name": "Parameter groups and the engine you actually run",
 "body": """A parameter group is the engine's configuration file, managed through the API. The default group is read-only and shared by every instance of that engine family, so the moment two workloads need different settings you need your own group. Two things bite here. First, some parameters are static: changing them writes PendingModifiedValues and does nothing until you reboot, and people tune max_connections, shared_preload_libraries or work_mem, see no change, and conclude the parameter is ignored. Second, the settings that matter for incidents are rarely the ones people tune. statement_timeout and idle_in_transaction_session_timeout stop one bad query from holding a lock for an hour; log_min_duration_statement tells you which query it was; rds.force_ssl makes a plaintext connection fail loudly; max_connections is a ceiling you size against memory, not a target. Option groups are the separate mechanism for engine features that are not parameters, such as SQL Server native backup or MySQL plugins.""",
 "code": r"""aws rds create-db-parameter-group --db-parameter-group-name app-pg16 \
 --db-parameter-group-family postgres16 --description "orders app, tuned"

aws rds modify-db-parameter-group --db-parameter-group-name app-pg16 --parameters \
 "ParameterName=statement_timeout,ParameterValue=15000,ApplyMethod=immediate" \
 "ParameterName=idle_in_transaction_session_timeout,ParameterValue=60000,ApplyMethod=immediate" \
 "ParameterName=log_min_duration_statement,ParameterValue=500,ApplyMethod=immediate" \
 "ParameterName=max_connections,ParameterValue=400,ApplyMethod=pending-reboot" \
 "ParameterName=shared_preload_libraries,ParameterValue=pg_stat_statements,ApplyMethod=pending-reboot"

# what is set, what is waiting for a reboot, and where it came from
aws rds describe-db-parameters --db-parameter-group-name app-pg16 --source user \
 --query 'Parameters[].[ParameterName,ParameterValue,ApplyMethod]' --output table

aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].PendingModifiedValues'""",
 "lang": "bash"},
 {"name": "Connections, pooling and RDS Proxy",
 "body": """Every PostgreSQL connection is a forked backend process with its own memory, so connections are expensive and max_connections is a memory budget, not a licence to open more. The failure mode is always the same shape: an application tier scales out, each process or Lambda invocation opens its own pool, the total crosses max_connections, and new connections are refused with "remaining connection slots are reserved" while the database looks idle. The fix is a pooler that keeps a small number of real connections and multiplexes many clients onto them. RDS Proxy is the managed version: it sits between your app and the database, holds a warm pool, queues when the database is saturated, and can take IAM authentication off your application's hands. The self-managed version is PgBouncer in transaction mode, which is cheaper and has sharper edges: session-level features such as advisory locks, prepared statements on old drivers and SET commands do not survive between transactions.""",
 "code": r"""aws rds create-db-proxy --db-proxy-name orders-proxy \
 --engine-family POSTGRESQL \
 --auth '[{"AuthScheme":"SECRETS","SecretArn":"arn:aws:secretsmanager:ap-south-1:111122223333:secret:rds/orders","IAMAuth":"REQUIRED","ClientPasswordAuthType":"POSTGRES_SCRAM_SHA_256"}]' \
 --role-arn arn:aws:iam::111122223333:role/rds-proxy \
 --vpc-subnet-ids subnet-0a1b2c3d subnet-0e4f5a6b \
 --require-tls --idle-client-timeout 1800

# the pool math, written down before the deploy
# 6 app servers x (pool_max 20) = 120   -> fine against max_connections 400
# 200 Lambda concurrent executions x 1 = 200  -> plus 120 = 320, one bad deploy from the ceiling
# with the proxy: 200 clients share ~40 database connections, queued in the proxy

# what the database actually sees, and where it is stuck
psql "host=orders.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "
 select state, count(*) from pg_stat_activity group by 1 order by 2 desc;
 select count(*) from pg_stat_activity where wait_event_type = 'Lock';\"""",
 "lang": "bash"},
 {"name": "Network, IAM authentication and encryption",
 "body": """An RDS instance lives in a subnet group, which is a list of subnets in your VPC, and it is reachable only from what its security group allows. Publicly accessible is a flag that gives the instance a public IP; turning it off and allowing only the application's security group is the single highest-value security change on most accounts, and it costs nothing. Encryption at rest is set at creation from a KMS key and cannot be turned on later for an existing instance: you encrypt by restoring a snapshot into a new encrypted instance, which is a migration, so decide at creation. In transit, force TLS and verify the certificate rather than accepting any certificate, or the encryption protects you from nobody. IAM database authentication replaces a stored password with a 15-minute token generated from the instance's IAM role, which removes the credential from your config and from your environment variables; it is not a replacement for authorisation inside the database, which is still grants on tables.""",
 "code": r"""# no public IP, and only the app's security group may connect
aws rds modify-db-instance --db-instance-identifier orders \
 --no-publicly-accessible --apply-immediately
aws ec2 authorize-security-group-ingress --group-id sg-0db1 \
 --protocol tcp --port 5432 --source-group sg-0app

# is it encrypted, with which key, and is TLS enforced?
aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].[StorageEncrypted,KmsKeyId,CACertificateIdentifier]'
aws rds describe-db-parameters --db-parameter-group-name app-pg16 \
 --query "Parameters[?ParameterName=='rds.force_ssl']"

# IAM auth: a 15 minute token instead of a password in the environment
python3 - <<'PY'
import boto3
token = boto3.client("rds").generate_db_auth_token(
    DBHostname="orders.abc123.ap-south-1.rds.amazonaws.com",
    Port=5432, DBUsername="app_iam", Region="ap-south-1")
print(token[:24] + "...")   # psycopg2.connect(password=token, sslmode="verify-full")
PY""",
 "lang": "bash"},
 {"name": "Maintenance windows, upgrades and blue/green",
 "body": """Every instance has a weekly maintenance window, and AWS will use it: minor version patches, OS patches and certificate rotations land there, and if you set auto-minor-version-upgrade to off they wait for you instead. A major version upgrade is a different animal. It rewrites the data directory, takes from twenty minutes to a few hours depending on size, cannot be rolled back once it starts, and will break an application that depended on a removed feature. The safe shape is: test on a restored copy, then either a blue/green deployment (RDS builds a green copy with the new version, replicates, and switches the endpoint over in under a minute, with a guardrail window to roll back) or a planned window with the old instance kept as a snapshot. Pending changes are easy to forget: a parameter that needs a reboot, or a class change applied in the next window, can turn a quiet Sunday into an outage nobody attributes to the change.""",
 "code": r"""# what is queued, and when the window is
aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].[PreferredMaintenanceWindow,PendingModifiedValues,AutoMinorVersionUpgrade]'

# rehearse a major upgrade on a restored copy, not on production
aws rds restore-db-instance-from-db-snapshot \
 --db-instance-identifier orders-upgrade-test \
 --db-snapshot-identifier orders-pre-migration-20261228 \
 --db-instance-class db.r6g.large --db-subnet-group-name app-db --no-multi-az
aws rds modify-db-instance --db-instance-identifier orders-upgrade-test \
 --engine-version 16.4 --allow-major-version-upgrade --apply-immediately

# the production path: blue/green, with a switchover you can time
aws rds create-blue-green-deployment --blue-green-deployment-name orders-bg \
 --source arn:aws:rds:ap-south-1:111122223333:db:orders \
 --target-engine-version 16.4 --target-db-instance-class db.r6g.xlarge
aws rds switchover-blue-green-deployment \
 --blue-green-deployment-identifier orders-bg --switchover-timeout 300""",
 "lang": "bash"},
 {"name": "The bill: what idles and what grows",
 "body": """RDS bills for the instance hour, the storage GB-month, provisioned IOPS and throughput, backup storage beyond the size of your data, snapshots you keep, and every replica. Three behaviours surprise people. A stopped instance still bills storage and snapshots, and AWS restarts it automatically after seven days. Multi-AZ doubles the instance line, and each read replica is another instance line, so "just add a replica" is a permanent monthly cost. And provisioned IOPS is priced per IOPS-month: 12000 io2 IOPS on one volume can cost more than the instance itself. The one lever that reliably works is right-sizing with data: look at the maximum CPU and the freeable memory over four weeks, not the average, then drop a class and watch. Reserved instances and savings plans take 30 to 60 percent off a database you know will run for a year, which is most production databases.""",
 "code": r"""# what RDS cost this month, before you guess
aws ce get-cost-and-usage --time-period Start=2026-12-01,End=2026-12-28 \
 --granularity MONTHLY --metrics UnblendedCost \
 --filter '{"Dimensions":{"Key":"SERVICE","Values":["Amazon Relational Database Service"]}}'

# every instance, replica and their storage, in one list
aws rds describe-db-instances \
 --query 'DBInstances[].[DBInstanceIdentifier,DBInstanceClass,MultiAZ,AllocatedStorage,StorageType,Iops,ReadReplicaSourceDBInstanceIdentifier]' \
 --output table

# the four-week peaks that decide a right-size, not the averages
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name CPUUtilization \
 --dimensions Name=DBInstanceIdentifier,Value=orders \
 --start-time 2026-12-01T00:00:00Z --end-time 2026-12-28T00:00:00Z \
 --period 3600 --statistics Maximum

# snapshots you forgot about are pure cost: list them, then delete the ones you do not need
aws rds describe-db-snapshots --snapshot-type manual \
 --query 'DBSnapshots[].[DBSnapshotIdentifier,SnapshotCreateTime,AllocatedStorage]' --output table""",
 "lang": "bash"},
 ],
 "worked": [
 {"title": "A connection storm after a deploy",
 "problem": """A checkout API moves to Lambda and the database starts returning a connection-slot error at peak, while CPU sits at 30 percent. Nothing is slow; the database is simply full of connections, most of them idle.""",
 "steps": [
 {"text": "Count first. Look at connections by state and by application, not at the total, because idle connections from a leaked pool look identical to busy ones in a graph.",
  "code": r"""psql "host=orders.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "
 select application_name, state, count(*)
 from pg_stat_activity
 where backend_type = 'client backend'
 group by 1,2 order by 3 desc;
 select count(*) as used, current_setting('max_connections')::int as ceiling from pg_stat_activity;\"""",
  "lang": "sql"},
 {"text": "Put a proxy in front so the client count stops being the database count, and give the proxy a queue instead of letting the database refuse.",
  "code": r"""aws rds create-db-proxy --db-proxy-name orders-proxy --engine-family POSTGRESQL \
 --auth '[{"AuthScheme":"SECRETS","SecretArn":"arn:aws:secretsmanager:ap-south-1:111122223333:secret:rds/orders","IAMAuth":"DISABLED"}]' \
 --role-arn arn:aws:iam::111122223333:role/rds-proxy \
 --vpc-subnet-ids subnet-0a1b2c3d subnet-0e4f5a6b --require-tls
aws rds register-db-proxy-targets --db-proxy-name orders-proxy \
 --target-group-name default --db-instance-identifiers orders""",
  "lang": "bash"},
 {"text": "Bound the damage one bad client can do, so a leaked pool or a stuck transaction cannot consume the whole budget.",
  "code": r"""aws rds modify-db-parameter-group --db-parameter-group-name app-pg16 --parameters \
 "ParameterName=idle_in_transaction_session_timeout,ParameterValue=60000,ApplyMethod=immediate" \
 "ParameterName=statement_timeout,ParameterValue=15000,ApplyMethod=immediate"

# and in the app: a pool that gives up rather than queues forever
# pool = psycopg2.pool.ThreadedConnectionPool(minconn=2, maxconn=8,
#     dsn=..., options="-c statement_timeout=15000")""",
  "lang": "bash"},
 {"text": "Prove it under the load that broke it, and watch the database's own view rather than the proxy's dashboard.",
  "code": r"""aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name DatabaseConnections \
 --dimensions Name=DBInstanceIdentifier,Value=orders \
 --start-time 2026-12-28T00:00:00Z --end-time 2026-12-28T01:00:00Z \
 --period 60 --statistics Maximum
# before: 512 (ceiling), after: 40 with 180 clients attached to the proxy""",
  "lang": "bash"},
 ],
 "final": """A pool ceiling that is a number you chose, a proxy that queues instead of refusing, and a statement timeout so a single query cannot hold a connection for an hour. The database stops being the thing that fails first."""},
 {"title": "A failover that took four minutes instead of ninety seconds",
 "problem": """Multi-AZ is on, the host dies at 02:14, and the site is down for four minutes. The database itself was back in about 80 seconds. The other two and a half minutes were the application's fault.""",
 "steps": [
 {"text": "Read the event log to separate database time from application time. If the instance restarted at 02:15:31, everything after that is your reconnect logic.",
  "code": r"""aws rds describe-events --source-type db-instance --source-identifier orders --duration 60 \
 --query 'Events[].[Date,Message]' --output table""",
  "lang": "bash"},
 {"text": "Check how long the application cached DNS. A JVM with a five-minute DNS cache, or a Go client that resolved once at startup, keeps dialling the old IP.",
  "code": r"""# the JVM default is forever unless you say otherwise
java -Dsun.net.inetaddr.ttl=5 -Dsun.net.inetaddr.negative.ttl=0 -jar app.jar
# in Go, use a dialer with a resolver, not a cached net.Conn to one IP""",
  "lang": "bash"},
 {"text": "Make the pool test connections before handing them out, so dead sockets are discarded instead of surfacing as errors on a user's request.",
  "code": r"""pool = psycopg2.pool.ThreadedConnectionPool(
    minconn=2, maxconn=20, dsn=DSN,
    options="-c statement_timeout=15000 -c tcp_keepalives_idle=30")
# on OperationalError, close and replace the connection, then retry once with jitter""",
  "lang": "py"},
 {"text": "Rehearse it on purpose, in daylight, and time the user-visible gap rather than the database's.",
  "code": r"""aws rds reboot-db-instance --db-instance-identifier orders --force-failover
# while a loop watches what a user would see
for i in $(seq 1 40); do
 date +%H:%M:%S; curl -s -o /dev/null -w "%{http_code}\n" https://shop.example.com/api/health; sleep 3
done""",
  "lang": "bash"},
 ],
 "final": """A five-second DNS TTL in the client, a pool that validates connections, and a retry with jitter. The same failover now costs 90 seconds of database time and about three failed requests, and the runbook says so."""},
 {"title": "Restoring to the second before a bad delete",
 "problem": """A migration script ran DELETE without a WHERE clause at 02:14 on a table with 400,000 rows. The nightly snapshot is from 18:30. Point-in-time recovery is the only thing that saves the day, and it has never been tested.""",
 "steps": [
 {"text": "Stop writing to the table if you can, and write down the target time. Every minute after the delete adds rows you will have to reconcile by hand.",
  "code": r"""psql "$PRIMARY" -c "revoke insert, update, delete on orders from app;"
# 02:14:00Z is the target: the last second before the script ran""",
  "lang": "sql"},
 {"text": "Restore into a new instance. Do not touch the primary: a restore is additive, and you want the old data available while you decide.",
  "code": r"""aws rds restore-db-instance-to-point-in-time \
 --source-db-instance-identifier orders \
 --target-db-instance-identifier orders-restore-0214 \
 --restore-time 2026-12-28T02:14:00Z \
 --db-instance-class db.r6g.large --db-subnet-group-name app-db \
 --vpc-security-group-ids sg-0a1b2c3d4e5f60718 --no-multi-az""",
  "lang": "bash"},
 {"text": "Verify by counting, not by looking. Compare the restored row count against the count you recorded before the incident, and spot-check the newest rows.",
  "code": r"""psql "host=orders-restore-0214.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app" -c "
 select count(*) as restored from orders;
 select max(created_at) as newest from orders;"

psql "$PRIMARY" -c "select count(*) as surviving from orders;"   # the number you must beat""",
  "lang": "sql"},
 {"text": "Copy the missing rows back rather than re-pointing the whole application, unless the loss is total. A targeted copy keeps the last two hours of legitimate writes.",
  "code": r"""psql "$PRIMARY" -c "
 insert into orders select * from dblink(
   'host=orders-restore-0214.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app',
   'select * from orders where created_at < ''2026-12-28T02:14:00Z''')
 as t(id bigint, customer_id bigint, total numeric, created_at timestamptz)
 where not exists (select 1 from orders o where o.id = t.id);"

psql "$PRIMARY" -c "grant insert, update, delete on orders to app;"   # writes back on""",
  "lang": "sql"},
 ],
 "final": """The table back to its 02:14 state, the two hours of legitimate writes after it preserved, and a measured restore time to put in the runbook. The next restore takes twenty minutes because someone wrote down what worked."""},
 {"title": "Moving reporting off the primary without showing stale orders",
 "problem": """The admin dashboard runs seven aggregate queries that take 20 to 90 seconds each. Checkout p99 doubles whenever someone opens it. A read replica fixes the load and introduces a new bug: the dashboard shows an order as unpaid for two seconds after the payment webhook writes it.""",
 "steps": [
 {"text": "Create the replica and measure the lag before routing anything to it. A replica that is 30 seconds behind is not a drop-in replacement.",
  "code": r"""aws rds create-db-instance-read-replica --db-instance-identifier orders-ro \
 --source-db-instance-identifier orders --db-instance-class db.r6g.large
aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name ReplicaLag \
 --dimensions Name=DBInstanceIdentifier,Value=orders-ro \
 --start-time 2026-12-28T00:00:00Z --end-time 2026-12-28T06:00:00Z \
 --period 60 --statistics Maximum""",
  "lang": "bash"},
 {"text": "Split by intent in one place, not scattered through the code: a read that must see a write takes the primary, everything else takes the replica.",
  "code": r"""READS_PRIMARY = {"order_after_payment", "customer_balance"}

def conn(purpose: str):
    dsn = DSN_PRIMARY if purpose in READS_PRIMARY else DSN_REPLICA
    return pool(purpose).getconn(dsn)

# the dashboard's aggregates: replica
rows = q(conn("dashboard"), "select date_trunc('day', created_at) d, sum(total) from orders group by 1")

# the order page right after checkout: primary, for a few seconds
rows = q(conn("order_after_payment"), "select * from orders where id = %s", [order_id])""",
  "lang": "py"},
 {"text": "Make staleness visible instead of silent: report the replica's lag next to the number it produced, so a support agent knows what they are looking at.",
  "code": r"""psql "$REPLICA" -c "select extract(epoch from now() - pg_last_xact_replay_timestamp()) as lag_s;"
# render as: "as of 2 seconds ago" next to the dashboard total""",
  "lang": "sql"},
 {"text": "Bound the cost of a runaway report so one query cannot eat the replica either.",
  "code": r"""aws rds modify-db-parameter-group --db-parameter-group-name app-ro-pg16 --parameters \
 "ParameterName=statement_timeout,ParameterValue=120000,ApplyMethod=immediate" \
 "ParameterName=work_mem,ParameterValue=32768,ApplyMethod=immediate"
aws rds modify-db-instance --db-instance-identifier orders-ro \
 --db-parameter-group-name app-ro-pg16 --apply-immediately""",
  "lang": "bash"},
 ],
 "final": """Checkout p99 back to 90 ms, dashboards that load in four seconds instead of two minutes, and a labelled staleness number so nobody chases a phantom unpaid order again."""},
 ],
 "mistakes": [
 {"title": "Connecting as the master user",
 "wrong": r"""# in the app config, because it worked in staging
DATABASE_URL=postgres://orders_admin:SuperSecret123@orders.abc123.ap-south-1.rds.amazonaws.com/orders""",
 "right": r"""-- one role per purpose, created once by the master user
create role app login password :'app_pw' ;
grant connect on database orders to app;
grant select, insert, update, delete on all tables in schema public to app;
alter default privileges in schema public grant select, insert, update, delete on tables to app;
-- and a separate read-only role for the dashboard
create role reports login password :'reports_pw';
grant connect on database orders to reports;
grant select on all tables in schema public to reports;""",
 "why": """The master user can drop the database, create roles and read every schema, so a leaked connection string becomes a total loss instead of a contained one. It also hides permission bugs until production, because the master user never gets a permission error. Use it to create roles, then never again."""},
 {"title": "Sizing the pool per process without doing the arithmetic",
 "wrong": r"""# every worker opens 20 connections, 40 workers, one database
pool = create_pool(max=20)""",
 "right": r"""# connections = processes x pool_max, checked against the ceiling before deploy
# 40 workers x 4 = 160, under max_connections 400, with room for migrations and psql
pool = create_pool(min=1, max=4, options="-c statement_timeout=15000")
# and a proxy in front if the client count is elastic (Lambda, autoscaling pods)""",
 "why": """max_connections is memory, not a queue: each PostgreSQL backend reserves work_mem and bookkeeping, and going past the ceiling returns an error instead of waiting. Autoscaling multiplies the pool size silently, so the number that was safe at 6 servers is not safe at 60. Do the multiplication in the pull request."""},
 {"title": "Treating Multi-AZ as a backup",
 "wrong": r"""aws rds modify-db-instance --db-instance-identifier orders --multi-az --apply-immediately
# "we're covered" -- and backup retention is left at the default 7 days, untested""",
 "right": r"""aws rds modify-db-instance --db-instance-identifier orders \
 --multi-az --backup-retention-period 14 --preferred-backup-window "18:30-19:00" \
 --deletion-protection --apply-immediately
# and a quarterly drill: restore to a point in time, count rows, delete the copy
aws rds restore-db-instance-to-point-in-time --source-db-instance-identifier orders \
 --target-db-instance-identifier orders-restore-drill --restore-time 2026-12-01T10:00:00Z \
 --db-instance-class db.r6g.large --db-subnet-group-name app-db --no-multi-az""",
 "why": """A standby receives every write, including the delete. Multi-AZ protects against hardware, not against a person, a migration script or a bug. The only protection against those is point-in-time recovery you have actually restored from, with the row counts to prove it."""},
 {"title": "Leaving a static parameter as a pending change",
 "wrong": r"""aws rds modify-db-parameter-group --db-parameter-group-name app-pg16 --parameters \
 "ParameterName=shared_preload_libraries,ParameterValue=pg_stat_statements,ApplyMethod=pending-reboot"
# nobody reboots; pg_stat_statements is still missing three weeks later""",
 "right": r"""aws rds describe-db-instances --db-instance-identifier orders \
 --query 'DBInstances[0].PendingModifiedValues'
# { "DBParameterGroupStatus": [...], "PendingCloudwatchLogsExports": {...} }
aws rds reboot-db-instance --db-instance-identifier orders   # in the maintenance window
psql "$PRIMARY" -c "select count(*) from pg_stat_statements;"   # prove it took""",
 "why": """Static parameters are read at startup, so the API accepts the change and does nothing. The instance reports PendingModifiedValues, which nobody reads. Every change to a static parameter needs a reboot in the same change ticket, and a query afterwards that proves the setting is live."""},
 {"title": "Making the database publicly accessible to save a VPN",
 "wrong": r"""aws rds modify-db-instance --db-instance-identifier orders --publicly-accessible \
 --apply-immediately
# security group opens 5432 to 0.0.0.0/0 "temporarily", for a year""",
 "right": r"""aws rds modify-db-instance --db-instance-identifier orders --no-publicly-accessible --apply-immediately
# engineers reach it through a bastion in the VPC, or SSM port forwarding with no open port
aws ssm start-session --target i-0abc123def456 \
 --document-name AWS-StartPortForwardingSessionToRemoteHost \
 --parameters '{"host":["orders.abc123.ap-south-1.rds.amazonaws.com"],"portNumber":["5432"],"localPortNumber":["15432"]}'""",
 "why": """A public database endpoint is reachable by every scanner on the internet, and PostgreSQL's authentication is the only thing left. Port forwarding through a bastion or SSM gives the same convenience with no listening port, and it leaves an audit trail of who connected."""},
 ],
 "interview": [
 {"q": "What does RDS manage for you, and what does it explicitly not manage?",
 "a": """It manages the host and the engine's operational surface: OS patching, hardware replacement, storage replication inside a Multi-AZ pair, automated backups and the log shipping behind point-in-time recovery, and the failover when the primary fails. It does not manage your schema, your indexes, your query plans, your connection count, your parameter tuning, your data model or your cost. The useful test is to ask what happens when a query is slow: RDS will show you the metric, and nothing about the metric will fix it."""},
 {"q": "Walk me through what happens to an application during a Multi-AZ failover.",
 "a": """The primary stops answering, AWS detects it, promotes the standby, and updates the endpoint's DNS record to the new host. Connections on the old host are gone, so in-flight transactions fail and clients get a connection error. The hostname resolves to the new primary within the DNS TTL, which is why clients must not cache DNS forever. Recovery is 60 to 120 seconds of unavailability; the application survives it if it retries with jitter, validates pooled connections and does not pin an IP. If the app takes four minutes, the extra time is the client's, not the database's."""},
 {"q": "When would you use a read replica instead of a bigger instance?",
 "a": """When the load is read-heavy and the reads tolerate staleness: dashboards, exports, search, reporting. A replica adds capacity for reads only and does not help write throughput or lock contention, so a write-bound database gets a bigger instance or a different schema. It also adds an operational object: lag to monitor, a failover candidate to reason about, and a bill. The decision rule is to look at the read/write ratio and at whether the slow queries are reads; if both hold, a replica is the cheap fix."""},
 {"q": "A developer says the parameter change did not work. What do you check?",
 "a": """First whether it is a static parameter, which shows up in PendingModifiedValues and needs a reboot. Second whether the instance is actually attached to that parameter group rather than the default. Third whether the change was applied to the right group, because a cluster parameter group and an instance parameter group are different objects on Aurora. Then confirm from inside the engine with SHOW or current_setting, not from the console, because the console reflects the configuration and the session reflects reality."""},
 {"q": "How do you size max_connections and when do you need a pooler?",
 "a": """Size it against memory: each PostgreSQL backend costs a few megabytes of baseline plus work_mem when it sorts or hashes, so the ceiling is roughly what the instance can hold while leaving the buffer pool intact, commonly a few hundred on a large instance. Then compare it to processes times pool size. You need a pooler as soon as the client count is elastic or larger than the ceiling, which covers Lambda, autoscaling containers and any app with more than a handful of processes. The pooler is not an optimisation; it is what makes the client count independent of the database count."""},
 {"q": "You have to run a major version upgrade on a 2 TB production database. What is the plan?",
 "a": """Restore a copy and run the upgrade there first, with the application's real query workload, and time it. Fix what breaks: removed features, extension versions, collation changes, query plans that regress. Then either a blue/green deployment, which builds a green copy and switches the endpoint in under a minute with a rollback window, or a planned window with a snapshot and the old instance kept. Communicate a window based on the measured time plus margin, and keep the old instance until the new one has served a full business cycle."""},
 {"q": "Design the database layer for a service that must survive the loss of an availability zone and a region.",
 "a": """Inside a region: Multi-AZ for automatic failover, with the application retrying and a pooler in front. Across regions: a cross-region read replica for a warm standby, with a documented promotion procedure, a measured lag, and a DNS or connection-string switch that is tested. The honest statement of the RPO is the replica lag at the moment of failure, usually seconds; the RTO is the promotion plus the application re-point, usually tens of minutes. Anything stronger needs synchronous cross-region writes, which costs latency on every commit."""},
 {"q": "A query that ran in 40 ms now takes 4 seconds, and nothing was deployed. How do you find out why?",
 "a": """Look at pg_stat_statements for the query's plan change and at pg_stat_activity for what is holding locks. The usual suspects are a statistics change causing a bad plan, a table that grew past a threshold, a long transaction blocking vacuum, or a missing index on a new code path. Check when it started against the maintenance window and the parameter history, then EXPLAIN ANALYZE the query on a restored copy rather than on production. If the plan flipped, the fix is usually an index or a statistics target, not a bigger instance."""},
 {"q": "What is the difference between automated backups, a manual snapshot and a read replica?",
 "a": """Automated backups are retention-window snapshots plus continuous log shipping, which together give point-in-time recovery to any second inside the window; they disappear when retention is zero. A manual snapshot is a named copy kept until deleted, and it is what you take before a risky change. A read replica is a live, queryable, asynchronously updated copy, useful for read scale and for cross-region disaster recovery but not a backup, because a bad write is replicated. Only the first two let you go back in time."""},
 {"q": "How do you keep the RDS bill from surprising you?",
 "a": """Tag every instance and snapshot with an owner and a service, then look at cost by tag monthly rather than at the total. Right-size from four-week maximums of CPU and freeable memory, not averages, and drop a class to confirm. Watch the three multipliers: Multi-AZ, each replica, and provisioned IOPS. Set retention on automated backups and delete manual snapshots on a schedule. And commit with reserved instances for anything that will run a year, which is most production databases."""},
 ],
 "practice": [
 {"task": "Provision a Multi-AZ PostgreSQL instance with a custom parameter group, a 14-day backup window and alarms on CPU, connections and free storage. Then delete it and check what is left behind.",
 "good": """You can show the describe-db-instances output with MultiAZ true, the parameter group attached, the retention at 14, and three alarms in ALARM/OK state. After deletion you can name the final snapshot, the retained automated backups and the parameter group, and say which of them cost money. The point is that teardown is a skill: most surprise bills are things that outlived the instance."""},
 {"task": "Break the connection limit on purpose. Point a script at a test instance with 500 concurrent clients, capture the exact error, then fix it with a pooler and show the same test passing.",
 "good": """You can quote the server's error string, show the DatabaseConnections metric flat at the ceiling, and then show it at a fraction of the ceiling with the same 500 clients attached to a proxy. You can explain the pool arithmetic in one sentence and say what breaks in transaction mode: session state, advisory locks, prepared statements on older drivers."""},
 {"task": "Run a restore drill: delete 1,000 rows from a test table, restore to the minute before the delete, and write the runbook from what you actually did.",
 "good": """The runbook has the target time, the restore command with the subnet group and security group, the verification query with expected counts, and a measured elapsed time. It names the step people forget: the restored instance is not reachable until its security group allows the app, and the app is not using it until the connection string changes."""},
 {"task": "Take one slow report off the primary. Create a replica, route the report to it, and add a staleness indicator so a support agent can see the data's age.",
 "good": """The report's runtime and the primary's CPU before and after are both measured, ReplicaLag has an alarm, and the page shows "as of N seconds ago". You can explain why the read-after-write path stayed on the primary, and what would have happened if it had not."""},
 ],
 "next": [
 ["Amazon RDS User Guide", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Welcome.html"],
 ["Best practices for Amazon RDS", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_BestPractices.html"],
 ["Working with backups and point-in-time recovery", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.html"],
 ["Using Amazon RDS Proxy", "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-proxy.html"],
 ["PostgreSQL: routine vacuuming and concurrency", "https://www.postgresql.org/docs/current/routine-vacuuming.html"],
 ["AWS database blog: sizing and migration posts", "https://aws.amazon.com/blogs/database/"],
 ],
}


# EXTRA-BLOCK: page-owned extras, read by scripts/build_pages.py
VIDEOS = {
 "A managed database is a database plus an operator": {
  "id": "vp_uulb5phM",
  "title": "Basics of Amazon/AWS’s Relational Database Service (RDS) with Microsoft SQL Server and SSMS",
  "channel": "Tiny Technical Tutorials",
  "length": "12:50",
  "views": "102K",
  "why": "Walks the console pieces in the order that matters: class, storage, endpoint, security group. The fastest way to see what you are actually buying before you tune anything."
 },
 "Instances, storage and the two ways to scale": {
  "id": "acXAA2BvIuo",
  "title": "Selecting RDS  storage class SSD General or Provisoned IOPS | AWS RDS price calculate and compare",
  "channel": "FANATICUS",
  "length": "13:01",
  "views": "935",
  "why": "The only video that puts gp2, gp3 and provisioned IOPS side by side on baseline, burst credits and price. Watch it before you pick a storage type you cannot change back."
 },
 "Multi-AZ is a standby, not a second server": {
  "id": "Mu7fgHOzOn0",
  "title": "AWS RDS Multi AZ Failover",
  "channel": "AWS with Chetan",
  "length": "18:05",
  "views": "31K",
  "why": "A real failover, not a slide: the endpoint flips and the client sees it. The last two minutes are the part to watch twice."
 },
 "Read replicas and the lag you have to design for": {
  "id": "pelbKSbL7AU",
  "title": "Complete Guide To Amazon RDS, Scaling With Read Replicas and EF Core",
  "channel": "Milan Jovanović",
  "length": "21:04",
  "views": "41K",
  "why": "Explains replicas from the application's side: what to route, what lag does to a user, and how the connection string changes. More useful than a console tour."
 },
 "Backups, snapshots and point-in-time recovery": {
  "id": "vJQ5Q3LOQOw",
  "title": "How do I restore data from an Amazon RDS database snapshot?",
  "channel": "Amazon Web Services",
  "length": "5:37",
  "views": "35K",
  "why": "Six minutes from the team that runs the service, on the exact restore steps and the two mistakes: wrong subnet group, and no security group on the new instance."
 },
 "Parameter groups and the engine you actually run": {
  "id": "Zq1L4i-1llE",
  "title": "Day 234 AWS RDS || DB Parameter Group & Option Group || AWS Tutorial",
  "channel": "CloudFolks HUB English ",
  "length": "9:39",
  "views": "856",
  "why": "Covers both parameter and option groups, and the distinction people miss, plus the reboot that static parameters need. Dated, and the mechanics have not changed."
 },
 "Connections, pooling and RDS Proxy": {
  "id": "ULRnn6tIYu8",
  "title": "Introduction to RDS Proxy",
  "channel": "Amazon Web Services",
  "length": "12:14",
  "views": "83K",
  "why": "The official walkthrough of what the proxy holds, how it authenticates and where it sits in the VPC. Watch the connection-pooling section twice."
 },
 "Network, IAM authentication and encryption": {
  "id": "9HymjHb_3Wk",
  "title": "What Is AWS IAM Database Authentication",
  "channel": "Cloud Explainers",
  "length": "7:01",
  "views": "604",
  "why": "Short, and it shows the token being generated and used. The clearest explanation of why the password disappears from your config."
 }
}
COMPANY = [
 {
  "title": "A D2C haircare brand's flash sale",
  "context": "A haircare brand Krishna would recognise: Shopify storefront, a custom checkout, and an orders database on RDS PostgreSQL behind two app servers. A campaign goes out at 8pm and traffic goes from 200 orders an hour to 9,000. The database is not the bottleneck at first, and then it is the only thing anyone can talk about.",
  "flow": [
   {
    "step": "Before the sale, raise the ceiling deliberately: a bigger class for the night, a storage autoscaling cap, and a parameter group with a statement timeout so one bad query cannot hold a connection through the peak.",
    "code": "aws rds modify-db-instance --db-instance-identifier orders \\\n --db-instance-class db.r6g.2xlarge --max-allocated-storage 2000 --apply-immediately\naws rds modify-db-parameter-group --db-parameter-group-name app-pg16 --parameters \\\n \"ParameterName=statement_timeout,ParameterValue=8000,ApplyMethod=immediate\\\"",
    "lang": "bash"
   },
   {
    "step": "Put the proxy in the path so app servers and Lambda invocations stop being database connections. The proxy queues when the database is busy instead of the database refusing.",
    "code": "aws rds register-db-proxy-targets --db-proxy-name orders-proxy \\\n --target-group-name default --db-instance-identifiers orders\n# app DATABASE_URL now points at orders-proxy.proxy-abc123.ap-south-1.rds.amazonaws.com",
    "lang": "bash"
   },
   {
    "step": "Move every non-checkout read off the primary: product pages, the order-status endpoint for anonymous visitors, the admin dashboard. Only the write path and read-after-write stay on the primary.",
    "code": "# read path split in one module, not scattered\ndef db(purpose):\n    return REPLICA if purpose in {\"catalog\", \"admin\", \"status_page\"} else PRIMARY\n\norders = db(\"checkout\")     # writes and read-after-write\ncatalog = db(\"catalog\")     # stale by a second, fine for a product page",
    "lang": "py"
   },
   {
    "step": "Alarm on the numbers that predict the failure, not on CPU alone: DatabaseConnections as a percentage of max_connections, ReplicaLag in seconds, DiskQueueDepth, and checkout error rate from the app.",
    "code": "aws cloudwatch put-metric-alarm --alarm-name orders-connections-80pct \\\n --namespace AWS/RDS --metric-name DatabaseConnections \\\n --dimensions Name=DBInstanceIdentifier,Value=orders \\\n --statistic Maximum --period 60 --evaluation-periods 3 \\\n --threshold 320 --comparison-operator GreaterThanThreshold \\\n --alarm-actions arn:aws:sns:ap-south-1:111122223333:oncall",
    "lang": "bash"
   },
   {
    "step": "Take a manual snapshot at 7:55pm. During a sale, the only thing worse than a slow database is one you have to reason about without a known-good copy.",
    "code": "aws rds create-db-snapshot --db-instance-identifier orders \\\n --db-snapshot-identifier orders-pre-flashsale-20261228\naws rds describe-db-snapshots --db-snapshot-identifier orders-pre-flashsale-20261228 \\\n --query 'DBSnapshots[0].[Status,SnapshotCreateTime]'",
    "lang": "bash"
   },
   {
    "step": "After the sale, put the instance back and write down what the peak actually looked like, so the next campaign is sized from data instead of nerve.",
    "code": "aws cloudwatch get-metric-statistics --namespace AWS/RDS --metric-name CPUUtilization \\\n --dimensions Name=DBInstanceIdentifier,Value=orders \\\n --start-time 2026-12-28T14:00:00Z --end-time 2026-12-28T17:00:00Z \\\n --period 60 --statistics Maximum\naws rds modify-db-instance --db-instance-identifier orders \\\n --db-instance-class db.r6g.xlarge --apply-immediately",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "Checkout starts returning 500s at 8:12pm, and the database CPU is only at 40 percent.",
    "why": "The app tier autoscaled from 4 to 30 instances, and each instance opened a pool of 20 connections. 600 connections against a ceiling of 400: PostgreSQL refused new ones while sitting half idle, and the error surfaced as a generic 500 in the app because the driver's exception was not mapped.",
    "fix": "A proxy in front so client count is decoupled from database count, a pool size that is a number someone chose, and a connection error mapped to a 503 with a retry hint rather than a 500. Then the arithmetic written into the runbook: instances x pool size must stay under the ceiling even at maximum autoscale."
   },
   {
    "what": "Customers see their order as unpaid for two seconds after paying, and some pay twice.",
    "why": "The order-status endpoint was moved to the replica to take load off the primary. The payment webhook writes to the primary, the customer's browser polls the replica, and the replica is behind. The double payment is a second click on a button that still said Pay.",
    "fix": "Read-after-write goes to the primary for a short window after a payment, keyed by order id, and the UI shows \"confirming\" rather than \"unpaid\" until the primary has the write. The replica keeps serving the catalog and the admin dashboard, where a second of staleness is invisible."
   },
   {
    "what": "The 9pm snapshot runs and checkout latency doubles for eleven minutes.",
    "why": "Automated backups are taken from the standby when Multi-AZ is on, but the manual snapshot taken at 9pm was against the primary, and the volume snapshot pushed the storage layer past its throughput budget on a night when every write was contended.",
    "fix": "Take manual snapshots before the peak, not during it, and check that the instance is Multi-AZ so automated backups come off the standby. If a mid-peak copy is genuinely required, copy the snapshot to another region afterwards rather than taking a second one under load."
   }
  ],
  "question": "If the sale is tomorrow and you can change exactly one thing tonight, do you add a read replica or put a proxy in front of the database? What in the last hour's metrics decides it?"
 },
 {
  "title": "A lending app's repayment ledger",
  "context": "A fintech with 400,000 active loans runs its repayment schedule on RDS PostgreSQL. Money moves in a nightly batch: interest accrual, EMI splits, penalty calculation, then a reconciliation file to the payment partner. The database is small, 300 GB, and every write has to be explainable to an auditor two years later.",
  "flow": [
   {
    "step": "Keep the batch out of the interactive path. Repayments and accruals run on a separate instance fed by a replica, so a slow batch cannot slow a customer's payment page.",
    "code": "aws rds create-db-instance-read-replica --db-instance-identifier ledger-batch \\\n --source-db-instance-identifier ledger --db-instance-class db.r6g.large \\\n --db-parameter-group-name batch-pg16 --no-multi-az",
    "lang": "bash"
   },
   {
    "step": "Make every batch run idempotent and resumable, because a failover in the middle of the batch is a when, not an if. A run id in the ledger is what makes a retry safe.",
    "code": "create table batch_runs (\n  run_id uuid primary key,\n  started_at timestamptz not null default now(),\n  finished_at timestamptz,\n  through_loan_id bigint\n);\n-- the batch writes its high-water mark after each page of 5,000 loans\nupdate batch_runs set through_loan_id = :last where run_id = :run;",
    "lang": "sql"
   },
   {
    "step": "Prove the arithmetic inside the database transaction, so a partial write cannot leave a loan half-accrued.",
    "code": "begin;\ninsert into ledger_entries (loan_id, kind, amount, run_id)\nselect id, 'interest', round(outstanding * rate / 365, 2), :run\nfrom loans where id > :last and id <= :next and status = 'active';\nupdate loans set outstanding = outstanding + (\n  select coalesce(sum(amount),0) from ledger_entries\n  where loan_id = loans.id and kind = 'interest' and run_id = :run)\nwhere id > :last and id <= :next;\ncommit;",
    "lang": "sql"
   },
   {
    "step": "Take a snapshot before every schema migration and rehearse the migration on a restored copy, because the audit trail means you cannot lose a day to a failed ALTER.",
    "code": "aws rds create-db-snapshot --db-instance-identifier ledger \\\n --db-snapshot-identifier ledger-pre-migrate-20261228\naws rds restore-db-instance-from-db-snapshot --db-instance-identifier ledger-migrate-test \\\n --db-snapshot-identifier ledger-pre-migrate-20261228 \\\n --db-instance-class db.r6g.large --db-subnet-group-name ledger-db --no-multi-az",
    "lang": "bash"
   },
   {
    "step": "Keep the retention long and the deletion protection on. Financial records outlive the instance, so the restore window is a compliance control, not a convenience.",
    "code": "aws rds modify-db-instance --db-instance-identifier ledger \\\n --backup-retention-period 35 --deletion-protection --copy-tags-to-snapshot \\\n --preferred-backup-window \"19:00-20:00\" --apply-immediately",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "The nightly batch takes six hours instead of forty minutes, and the reconciliation file is late.",
    "why": "A new index made the accrual query's plan flip to a sequential scan on a 40-million-row ledger table, and the batch reads from a replica whose IOPS budget was sized for interactive traffic. Nothing failed; everything got slower at once.",
    "fix": "Run the batch queries through EXPLAIN on a restored copy before shipping an index, and give the batch instance its own storage configuration with provisioned IOPS. Alarm on batch duration, not just on errors, because a slow batch is invisible in every error dashboard."
   },
   {
    "what": "A failover happens mid-batch and 9,000 loans are accrued twice.",
    "why": "The batch was not idempotent: it retried from the start after the connection error, and the accrual insert had no uniqueness constraint tying it to the run.",
    "fix": "A run id on every ledger entry with a unique constraint on (loan_id, kind, run_id), a high-water mark committed with each page, and a retry that resumes from the mark. The duplicate insert then fails loudly instead of silently doubling a customer's interest."
   },
   {
    "what": "The auditor asks for the state of a loan on a date eight months ago and nobody can produce it.",
    "why": "Retention was left at the default 7 days, and the ledger table only stores current balances. The data existed at the time and was deleted by the retention policy.",
    "fix": "Retention set to the compliance window, monthly manual snapshots archived to a separate account, and an append-only history table for balances so the current-state table is not the only record. The restore drill is quarterly, and it answers this exact question."
   }
  ],
  "question": "Your batch must finish inside a four-hour window and survive a failover at any point in it. What does the schema need that a bigger instance cannot give you?"
 }
]
PROJECTS = [
 {
  "title": "A production-shaped RDS you can tear down in one command",
  "brief": "Build the database you would actually run: Multi-AZ PostgreSQL, a private subnet group, a custom parameter group with a statement timeout, 14-day backups, deletion protection, and three alarms. Then tear it down and list what is left behind and what it costs.",
  "time": "An evening",
  "stack": "AWS CLI or Terraform, a VPC with two private subnets, PostgreSQL 16, CloudWatch alarms to an SNS topic",
  "steps": [
   {
    "text": "Create the parameter group first, with the three settings that prevent most incidents, and note which one needs a reboot.",
    "code": "aws rds create-db-parameter-group --db-parameter-group-name app-pg16 \\\n --db-parameter-group-family postgres16 --description \"orders app\"\naws rds modify-db-parameter-group --db-parameter-group-name app-pg16 --parameters \\\n \"ParameterName=statement_timeout,ParameterValue=15000,ApplyMethod=immediate\" \\\n \"ParameterName=idle_in_transaction_session_timeout,ParameterValue=60000,ApplyMethod=immediate\" \\\n \"ParameterName=log_min_duration_statement,ParameterValue=500,ApplyMethod=immediate\\\"",
    "lang": "bash"
   },
   {
    "text": "Create the instance with everything explicit: no public access, encryption on, Multi-AZ, backups, deletion protection. Nothing left at a default you did not choose.",
    "code": "aws rds create-db-instance --db-instance-identifier app-prod \\\n --engine postgres --engine-version 16.4 --db-instance-class db.r6g.large \\\n --allocated-storage 100 --max-allocated-storage 500 --storage-type gp3 \\\n --multi-az --backup-retention-period 14 --preferred-backup-window \"18:30-19:00\" \\\n --db-parameter-group-name app-pg16 --db-subnet-group-name app-db \\\n --vpc-security-group-ids sg-0app --no-publicly-accessible --storage-encrypted \\\n --deletion-protection --copy-tags-to-snapshot \\\n --tags Key=service,Value=orders Key=owner,Value=platform",
    "lang": "bash"
   },
   {
    "text": "Add the alarms that would have caught the three classic failures: connections near the ceiling, storage filling, replica lag if you add one.",
    "code": "for m in \"DatabaseConnections:320\" \"FreeStorageSpace:20000000000\" \"CPUUtilization:85\"; do\n name=${m%%:*}; thr=${m##*:}\n aws cloudwatch put-metric-alarm --alarm-name \"app-prod-$name\" \\\n  --namespace AWS/RDS --metric-name \"$name\" \\\n  --dimensions Name=DBInstanceIdentifier,Value=app-prod \\\n  --statistic Maximum --period 300 --evaluation-periods 2 \\\n  --threshold \"$thr\" --comparison-operator GreaterThanThreshold \\\n  --alarm-actions arn:aws:sns:ap-south-1:111122223333:oncall\ndone",
    "lang": "bash"
   },
   {
    "text": "Tear it down in the right order, and account for every object that survives. This is the step that teaches you what a database costs when it is off.",
    "code": "aws rds modify-db-instance --db-instance-identifier app-prod --no-deletion-protection --apply-immediately\naws rds delete-db-instance --db-instance-identifier app-prod --final-db-snapshot-identifier app-prod-final\naws rds describe-db-snapshots --snapshot-type manual --query 'DBSnapshots[].[DBSnapshotIdentifier,AllocatedStorage]'\naws rds describe-db-parameter-groups --query 'DBParameterGroups[].[DBParameterGroupName]'",
    "lang": "bash"
   }
  ],
  "done": [
   "describe-db-instances shows MultiAZ true, StorageEncrypted true, PubliclyAccessible false, BackupRetentionPeriod 14",
   "Three alarms exist in OK state and you can say what each one means for a user",
   "After teardown, you can list the final snapshot, the retained automated backups and the parameter group, and price each one"
  ],
  "learn": "What a managed database actually consists of, and why the settings you did not choose are the ones that page you. You also learn that teardown is a skill: a database deleted correctly still leaves a snapshot billing quietly."
 },
 {
  "title": "A connection pool that survives a deploy and a failover",
  "brief": "Run an app with 20 processes, a pool of 5 connections each, and a database ceiling of 60. Then deploy twice and fail the database over once, and prove that neither event leaves the site down longer than a retry window.",
  "time": "A weekend",
  "stack": "Python or Node, PgBouncer or RDS Proxy, psql, a load generator (k6, vegeta or ab), a staging RDS instance",
  "steps": [
   {
    "text": "Reproduce the failure first: run the app with no pooler and enough processes to cross the ceiling, and capture the exact error a user would see.",
    "code": "for i in $(seq 1 30); do python app.py & done\n# FATAL: remaining connection slots are reserved for non-replication superuser connections\npsql \"$PRIMARY\" -c \"select count(*) from pg_stat_activity;\\\"",
    "lang": "bash"
   },
   {
    "text": "Put the pooler in and set the pool size from arithmetic you can defend, not from a default.",
    "code": "# pgbouncer.ini\n[databases]\norders = host=app-prod.abc123.ap-south-1.rds.amazonaws.com dbname=orders\n[pgbouncer]\npool_mode = transaction\nmax_client_conn = 1000\ndefault_pool_size = 20\nserver_idle_timeout = 60",
    "lang": "bash"
   },
   {
    "text": "Make the app survive a failover: validate connections on checkout, retry once with jitter, and never cache DNS for longer than the failover takes.",
    "code": "def get_conn(retries=2):\n    for attempt in range(retries):\n        try:\n            c = pool.getconn()\n            c.cursor().execute(\"select 1\")\n            return c\n        except psycopg2.OperationalError:\n            time.sleep(0.2 * (2 ** attempt) + random.random() * 0.1)\n    raise",
    "lang": "py"
   },
   {
    "text": "Run the drill: load, then a forced failover, then a deploy, and record the user-visible error rate and recovery time for each.",
    "code": "aws rds reboot-db-instance --db-instance-identifier app-prod --force-failover\nk6 run --vus 50 --duration 5m load.js | tee failover-run.txt\n# record: error rate peak, seconds until 200s resume, and the same for a rolling deploy",
    "lang": "bash"
   }
  ],
  "done": [
   "A written pool budget: processes x pool size x headroom, under max_connections, checked in CI",
   "A failover that costs a handful of failed requests instead of minutes of downtime",
   "A load-test report with the before and after numbers for both the deploy and the failover"
  ],
  "learn": "That connection count is a budget you allocate, not a resource you consume. You also learn what a pooler cannot fix: a transaction that holds a lock for a minute will still take the site down, just with fewer connections."
 },
 {
  "title": "A restore drill with a measured RTO",
  "brief": "Write the runbook you will actually follow at 3am: restore production to a point in time, verify the data, and record how long each step took. Then do it again a week later and see whether the second run is faster.",
  "time": "An afternoon, plus twenty minutes a quarter",
  "stack": "AWS CLI, psql, a small script in bash or Python, a test database with realistic size",
  "steps": [
   {
    "text": "Make a known change you can find again: insert a marker row, wait a minute, then delete a range of rows to simulate the incident.",
    "code": "psql \"$PRIMARY\" -c \"insert into orders (customer_id,total) values (1, 499.00) returning id;\"\nsleep 60\npsql \"$PRIMARY\" -c \"delete from orders where created_at < now() - interval '1 day' and id % 7 = 0;\"\ndate -u +\"%Y-%m-%dT%H:%M:%SZ\"   # write this down: it is your target restore time",
    "lang": "sql"
   },
   {
    "text": "Restore to the second before the delete, with the network and security settings the application will need, and time the whole thing.",
    "code": "time aws rds restore-db-instance-to-point-in-time \\\n --source-db-instance-identifier app-prod \\\n --target-db-instance-identifier app-prod-drill \\\n --restore-time 2026-12-28T02:14:00Z \\\n --db-instance-class db.r6g.large --db-subnet-group-name app-db \\\n --vpc-security-group-ids sg-0app --no-multi-az\naws rds wait db-instance-available --db-instance-identifier app-prod-drill",
    "lang": "bash"
   },
   {
    "text": "Verify with counts and with the marker row, and fail the drill if either is wrong. A restore you did not verify is a hope.",
    "code": "psql \"host=app-prod-drill.abc123.ap-south-1.rds.amazonaws.com dbname=orders user=app\" -c \"\n select count(*) from orders;\n select count(*) from orders where total = 499.00;\n select max(created_at) from orders;\\\"",
    "lang": "sql"
   },
   {
    "text": "Write the runbook from what you did, including the two steps everyone forgets, and put the measured time at the top.",
    "code": "# RUNBOOK: orders PITR\n# measured: 14m20s from decision to verified restore (2026-12-28)\n# 1. freeze writes if possible   2. note target time (UTC)\n# 3. restore to new instance     4. wait db-instance-available\n# 5. verify counts               6. re-point connection string\n# forgot last time: security group on the new instance; subnet group without a route",
    "lang": "bash"
   }
  ],
  "done": [
   "A runbook with commands, expected outputs and a measured elapsed time",
   "A verified restore whose row counts match what you recorded before the drill",
   "A quarterly calendar entry, because the drill is worthless if it happens once"
  ],
  "learn": "What point-in-time recovery really costs in time and attention, and why the verification step is the one that turns a restore into a recovery. You also learn the order of operations nobody documents: network, then data, then traffic."
 }
]
INTERVIEW_KINDS = [
 "fundamentals",
 "fundamentals",
 "fundamentals",
 "practical",
 "debugging",
 "practical",
 "debugging",
 "system design",
 "system design",
 "practical"
]
DIAGRAMS = {
 "concept": {
  "Multi-AZ is a standby, not a second server": {
   "svg": "<svg viewBox=\"0 0 360 552\" role=\"img\" aria-label=\"Application\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Application</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">connects to one hostname, never an IP</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the client caches DNS forever and dials a</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">host that no longer exists</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">RDS endpoint (CNAME)</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">resolves to whichever host is primary</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a client that resolved once at startup keeps</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">the old address</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Primary, AZ a</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">serves reads and writes, ships WAL synchronously</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the host dies, the AZ loses power, or</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">storage stops answering</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Synchronous copy, AZ b</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">has every committed write before the commit returns</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: it is never readable, so a report sent here</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails with read-only errors</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Failover</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">promotes the standby and repoints the endpoint</text><line x1=\"24\" y1=\"450\" x2=\"24\" y2=\"466\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 467 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"462\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: 60 to 120 seconds of refused connections and</text><text x=\"36\" y=\"473\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">dropped transactions</text><rect x=\"6\" y=\"494\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"516\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Reconnect</text><text x=\"16\" y=\"530\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">pools validate, retry with jitter, traffic resumes</text></svg>",
   "caption": "What Multi-AZ actually moves, and the four places the application, not the database, is what breaks.",
   "steps": [
    {
     "box": "Application",
     "does": "holds a connection string with a hostname and a pool of open connections",
     "sends": "a TCP connection to whichever IP the hostname resolves to",
     "breaks": "a client library that caches DNS for the process lifetime turns a 90 second failover into an outage that lasts until a restart"
    },
    {
     "box": "Endpoint",
     "does": "is a DNS record with a 5 second TTL, owned by AWS, pointing at the current primary",
     "sends": "a resolution to the primary's private IP",
     "breaks": "a resolver with a long negative cache keeps returning NXDOMAIN or the old IP, and the app reports a database that is up as down"
    },
    {
     "box": "Primary",
     "does": "serves reads and writes and ships the write-ahead log to the standby before a commit is acknowledged",
     "sends": "committed WAL, synchronously",
     "breaks": "a commit that never returns because the standby is unreachable: Multi-AZ trades write availability for consistency, and a network partition between zones becomes write latency"
    },
    {
     "box": "Standby",
     "does": "keeps a byte-identical copy and takes the automated backups",
     "sends": "nothing to the application, ever",
     "breaks": "someone points a reporting tool at it and gets read-only errors; it is not capacity"
    },
    {
     "box": "Failover",
     "does": "detects, promotes, repoints DNS and restarts the instance",
     "sends": "a new primary behind the same hostname",
     "breaks": "a large instance takes longer to promote, and an in-flight transaction on the old primary is lost: the RPO is zero for committed writes, not for uncommitted ones"
    },
    {
     "box": "Reconnect",
     "does": "is the application's job, and the part that decides how long users see errors",
     "sends": "healthy pooled connections and a retry",
     "breaks": "pools holding dead sockets, no retry, or a retry without jitter: the database recovers in 80 seconds and the site takes four minutes"
    }
   ]
  }
 },
 "company": {
  "A D2C haircare brand's flash sale": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Storefront and checkout\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Storefront and checkout</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">200 orders an hour, 30 instances at peak</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: autoscaling multiplies the pool and the</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">database refuses connections</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">RDS Proxy</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">queues clients, holds a warm pool of real</text><text x=\"16\" y=\"149\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">connections</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: the queue grows and latency rises, which is</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">better than an error but still a queue</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Primary, Multi-AZ</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">takes every write: orders, payments, stock</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a long report or a batch job holds locks and</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">checkout waits behind it</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Read replica</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">serves catalog, status page and admin</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: lag makes a just-paid order look unpaid, and</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">a customer pays twice</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Point-in-time backups</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">14 days of recovery, taken from the standby</text></svg>",
   "caption": "A sale night on RDS: where the load lands, and the two failures that are the application's fault.",
   "steps": [
    {
     "box": "Storefront and checkout",
     "does": "runs on an autoscaling app tier, each instance with its own pool",
     "sends": "SQL over a pooled connection to the proxy",
     "breaks": "at 30 instances x 20 connections the ceiling is crossed and PostgreSQL refuses new clients while sitting at 40 percent CPU"
    },
    {
     "box": "RDS Proxy",
     "does": "decouples client count from database count and queues when the database is saturated",
     "sends": "a much smaller number of multiplexed database connections",
     "breaks": "the proxy is not magic: when the database is genuinely busy the queue grows, and a client timeout shorter than the queue wait turns a slow checkout into a failed one"
    },
    {
     "box": "Primary",
     "does": "owns the writes and the read-after-write path",
     "sends": "committed transactions, WAL to the standby",
     "breaks": "a dashboard query or a stock update batch holds a lock and every checkout queues behind it, which is why statement_timeout is the cheapest insurance in the stack"
    },
    {
     "box": "Read replica",
     "does": "absorbs catalog, status and admin reads",
     "sends": "eventually consistent rows, seconds behind",
     "breaks": "the order status page shows unpaid right after payment: route read-after-write to the primary and label the rest with its staleness"
    },
    {
     "box": "Backups",
     "does": "give 14 days of point-in-time recovery from the standby",
     "sends": "restorable snapshots plus continuous logs",
     "breaks": "a retention of 0 or a snapshot taken under load: one deletes your safety net, the other slows the peak you were protecting"
    }
   ]
  }
 }
}
