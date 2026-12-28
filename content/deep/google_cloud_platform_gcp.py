# -*- coding: utf-8 -*-
"""Deep page: Google Cloud Platform (GCP)."""
from diagrams import chain, steps  # EXTRA-BLOCK

PAGE = {
 "title": "Google Cloud Platform (GCP)",
 "standfirst": "GCP is organised differently from AWS in three ways that decide everything else: projects are the unit of isolation and billing, the network is global while subnets are regional, and permissions are inherited down a tree instead of attached to objects one by one. Learn the tree and the rest of the console stops being confusing.",
 "what": {
 "plain": """Google Cloud is a set of services addressed through one API, organised into a hierarchy: an organisation (your company's domain) contains folders, folders contain projects, and projects contain resources. Every resource belongs to exactly one project, and every project is a billing and quota boundary. IAM policies attach at any level of the tree and are inherited downward, so a role granted on a folder applies to every project inside it. Networking is global: a VPC spans regions, and a subnet is the regional object inside it. That single decision, network global and compute regional, is why a load balancer can have one anycast IP in front of backends on three continents.""",
 "picture": """A team creates a project called analytics-prod, gives three engineers the Editor role because it was the fastest way to unblock them, and ships a service. Six months later a security review finds a public Cloud Storage bucket, two service account keys in a GitHub repository, and a Compute Engine instance with an external IP that anyone can scan. None of it was malicious: Editor can create public buckets, create keys and open firewall rules, and no policy at the organisation level was stopping any of it. The fix is not a lecture about least privilege, it is an org policy constraint and a role that cannot do those three things.""",
 "aside": """The mental model: in GCP, the resource hierarchy is the security model. Where a policy sits in the tree decides who it applies to, and a constraint set at the organisation outranks anything a project tries to do. If you cannot explain which node grants a permission, you do not know why someone has it.""",
 },
 "why": {
 "problem": """You want to run containers without managing nodes, query terabytes without a cluster, and give a data team its own sandbox without giving it your production database. GCP's answer is to make the project the unit of all three: a sandbox is a project, its billing is a project, its quota is a project, and deleting the project deletes everything in it. That is why teams that need many small isolated environments tend to like it.""",
 "before": """Before projects and folders, cloud accounts were flat: one account, one set of users, one bill, and isolation was a naming convention. Teams shared a network, a quota and a blast radius. GCP's hierarchy made isolation cheap enough to do per environment and per team, at the cost of a new question on every request: which project is this resource in, and what does the tree say about it.""",
 "aside": """The trade is that the hierarchy is strict. A resource cannot move between projects for most services, quotas are per project per region, and deleting a project is irreversible after thirty days. The discipline that follows: name projects for their owner and environment, and treat creating one as an architectural decision, not a click.""",
 },
 "concepts": [
 {"name": "Projects, folders and the resource hierarchy",
 "body": """An organisation node exists if your company owns a domain; folders group projects by team, environment or business unit; projects hold resources. IAM policies are inherited: a role granted on a folder is effective on every project below it, and a role granted on the organisation is effective everywhere. That inheritance is the whole point, and it is also the trap, because a policy three levels up is invisible when you are debugging a single project. Every request is evaluated against the effective policy, which is the union of allows from every ancestor, minus any deny policy. Two practical habits follow: always know the project id (not the display name) before you run a command, and use the policy troubleshooter or the effective-policy view rather than reading one project's IAM page and guessing.""",
 "code": r"""# which project am I actually pointed at, and as whom
gcloud config list
gcloud auth list --filter=status:ACTIVE --format="value(account)"

# the tree above this project, and the policies that reach it
gcloud projects describe analytics-prod --format="value(parent)"
gcloud resource-manager folders list --organization=123456789012
gcloud projects get-iam-policy analytics-prod --format=json | jq '.bindings[] | {role, members}'

# why does this principal have this permission? ask, do not guess
gcloud policy-troubleshoot iam //cloudresourcemanager.googleapis.com/projects/analytics-prod \
 --principal-email=dev@example.com --permission=storage.buckets.create

# create the next project the same way every time
gcloud projects create analytics-staging --folder=884422113355 --labels=env=staging,owner=data""",
 "lang": "bash"},
 {"name": "IAM: roles, service accounts and least privilege",
 "body": """A role is a bundle of permissions; a policy binds a role to a principal at a node in the tree. The four basic roles (Owner, Editor, Viewer) are convenience bundles that are far too wide for production: Editor can create public buckets, open firewall rules and make service account keys. Predefined roles are the ones to use, and custom roles exist for the gaps. A service account is a principal for a workload rather than a person, and the credential question is the one that matters: a downloaded JSON key is a permanent password in a file, while Workload Identity Federation lets a CI job or a Kubernetes pod assume the service account with a short-lived token and nothing to leak. Grant the service account the narrowest role on the narrowest resource, and prefer impersonation for humans who occasionally need to act as one.""",
 "code": r"""# a runtime identity that can read one bucket and write to one topic
gcloud iam service-accounts create orders-worker --display-name="orders worker"
gcloud storage buckets add-iam-policy-binding gs://orders-inbox \
 --member="serviceAccount:orders-worker@analytics-prod.iam.gserviceaccount.com" \
 --role="roles/storage.objectViewer"
gcloud pubsub topics add-iam-policy-binding orders-events \
 --member="serviceAccount:orders-worker@analytics-prod.iam.gserviceaccount.com" \
 --role="roles/pubsub.publisher"

# who can do what on this resource, in one readable list
gcloud projects get-iam-policy analytics-prod \
 --flatten="bindings[].members" \
 --format="table(bindings.role,bindings.members)"

# keys are the thing to avoid: list them, then delete what you find
gcloud iam service-accounts keys list \
 --iam-account=orders-worker@analytics-prod.iam.gserviceaccount.com

# the modern way: no key, a federated token from CI
gcloud iam workload-identity-pools create github --location=global
gcloud iam workload-identity-pools providers create-oidc github-provider \
 --location=global --workload-identity-pool=github \
 --issuer-uri="https://token.actions.githubusercontent.com" \
 --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository\"""",
 "lang": "bash"},
 {"name": "VPC: a global network with regional subnets",
 "body": """A VPC in GCP is a global object, and its subnets are regional. That is the opposite of AWS, and it changes what a network diagram looks like: one VPC can hold 10.0.1.0/24 in Mumbai and 10.0.2.0/24 in Frankfurt, and an instance in one region can reach an instance in the other over the same private network without peering. Firewall rules are attached to the network, not the subnet, and they select targets by network tag or service account, which is why a rule that says "allow 8080 from the load balancer" is written against the backend's service account rather than its IP. Private Google Access lets instances without external IPs reach Google APIs; Cloud NAT gives them outbound internet without inbound. Shared VPC lets one host project own the network while service projects attach their resources to it, which is how a platform team keeps control of the address space.""",
 "code": r"""# one global network, two regional subnets, no external IPs
gcloud compute networks create app-vpc --subnet-mode=custom
gcloud compute networks subnets create app-asia \
 --network=app-vpc --region=asia-south1 --range=10.10.1.0/24 \
 --enable-private-ip-google-access
gcloud compute networks subnets create app-europe \
 --network=app-vpc --region=europe-west1 --range=10.10.2.0/24

# firewall by service account, not by IP range
gcloud compute firewall-rules create allow-lb-to-app \
 --network=app-vpc --direction=INGRESS --action=ALLOW \
 --rules=tcp:8080 --source-ranges=130.211.0.0/22,35.191.0.0/16 \
 --target-service-accounts=orders-run@analytics-prod.iam.gserviceaccount.com

# outbound internet for private instances, inbound nothing
gcloud compute routers create app-router --network=app-vpc --region=asia-south1
gcloud compute routers nats create app-nat --router=app-router --region=asia-south1 \
 --auto-allocate-nat-external-ips --nat-all-subnet-ip-ranges

gcloud compute networks subnets describe app-asia --region=asia-south1 \
 --format="value(privateIpGoogleAccess,ipCidrRange)\"""",
 "lang": "bash"},
 {"name": "Compute: Compute Engine, GKE and Cloud Run",
 "body": """Three products cover almost every compute decision. Compute Engine is a VM: full control, full responsibility, and the right answer when you need a specific kernel, a licence or a stateful host. GKE is Kubernetes: a cluster you either manage (Standard) or hand to Google (Autopilot, which bills per pod and removes node management). Cloud Run is a container behind an HTTPS endpoint that scales to zero and bills per request-time; it is the default for stateless HTTP services and for anything that looks like a webhook or an API. Cloud Functions is Cloud Run underneath with a functions runtime. The decision is not about which is more modern: it is about state, control and traffic. Stateless and request-driven goes to Cloud Run; a stateful or long-running workload goes to GKE or a VM; anything that needs a daemon on a host goes to GKE.""",
 "code": r"""# the same container, three ways to run it
# 1. a VM, when you need the machine
gcloud compute instances create worker-1 --zone=asia-south1-a \
 --machine-type=e2-standard-2 --no-address \
 --service-account=orders-worker@analytics-prod.iam.gserviceaccount.com \
 --scopes=cloud-platform --image-family=debian-12 --image-project=debian-cloud

# 2. Cloud Run, when it is stateless HTTP
gcloud run deploy orders-api --source=. --region=asia-south1 \
 --allow-unauthenticated --concurrency=80 --min-instances=1 --max-instances=20 \
 --set-env-vars=DB_HOST=10.10.1.3,ENV=prod

# 3. GKE Autopilot, when you need pods, daemons or stateful sets
gcloud container clusters create-auto orders-cluster --region=asia-south1 --release-channel=regular

# what is running and what it costs to leave it running
gcloud compute instances list --format="table(name,zone,machineType,status)"
gcloud run services list --region=asia-south1""",
 "lang": "bash"},
 {"name": "Cloud Run: scale to zero and cold starts",
 "body": """Cloud Run runs a container, gives it an HTTPS URL, and starts instances only when requests arrive. Concurrency is the number of simultaneous requests one instance handles, and it defaults to 80, which is why a Cloud Run service often needs fewer instances than people expect. Two details change behaviour more than any flag. First, CPU is only allocated during request processing unless you set CPU always allocated: a background thread that writes to a queue after the response will be frozen, and a slow start will be slower. Second, scale to zero means the first request after a quiet period pays a cold start, so latency-sensitive services set a minimum instance count, which is the one thing that turns a serverless bill into a fixed one. Revisions are immutable, and traffic splitting between them is how you canary.""",
 "code": r"""gcloud run deploy orders-api --image=asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v42 \
 --region=asia-south1 --concurrency=80 --min-instances=1 --max-instances=50 \
 --cpu=1 --memory=512Mi --cpu-boost --timeout=30 \
 --set-env-vars=ENV=prod --set-secrets=DB_PASS=db-password:latest

# canary: 10 percent to the new revision, and watch the error rate before going further
gcloud run services update-traffic orders-api --region=asia-south1 \
 --to-revisions=orders-api-00041-abc=90,orders-api-00042-def=10

# what the cold start actually costs: request latency at p99 during a quiet hour
gcloud monitoring time-series list \
 --filter='metric.type="run.googleapis.com/request_latencies" AND resource.labels.service_name="orders-api"' \
 --format=json | jq '.[0].points[0:3]'""",
 "lang": "bash"},
 {"name": "Cloud Storage: buckets, classes and consistency",
 "body": """A bucket name is globally unique, and its location decides latency, price and, for some classes, durability. Objects are immutable: an update is a new version, which is why versioning and Object Lifecycle Management are the tools for retention rather than overwriting. Reads and writes are strongly consistent, including listing, so a file you just wrote is visible to everyone immediately, which removes a whole class of AWS-era bugs. Storage classes (Standard, Nearline, Coldline, Archive) trade retrieval cost and minimum storage duration for a lower per-GB price, and Autoclass moves objects between them automatically. Access is controlled by IAM, and uniform bucket-level access removes per-object ACLs, which is the setting that stops the classic public-object mistake. For private content served through a CDN, signed URLs replace public objects entirely.""",
 "code": r"""gcloud storage buckets create gs://orders-media-prod \
 --location=asia-south1 --default-storage-class=standard \
 --uniform-bucket-level-access --public-access-prevention

# retention and cost control in one policy
gcloud storage buckets update gs://orders-media-prod --lifecycle-file=lifecycle.json
cat lifecycle.json
# {"rule":[{"action":{"type":"SetStorageClass","storageClass":"NEARLINE"},
#   "condition":{"age":30}},{"action":{"type":"Delete"},"condition":{"age":365}}]}

# upload, then prove it is there and who can read it
gcloud storage cp ./hero.jpg gs://orders-media-prod/site/hero.jpg
gcloud storage ls -l gs://orders-media-prod/site/
gcloud storage buckets get-iam-policy gs://orders-media-prod

# a signed URL for one private object, valid for 15 minutes
gcloud storage sign-url gs://orders-media-prod/site/hero.jpg --duration=15m --private-key-file=key.json""",
 "lang": "bash"},
 {"name": "Pub/Sub: the queue you never size",
 "body": """Pub/Sub is a topic you publish to and subscriptions that receive. You do not size partitions or brokers: a topic accepts messages and each subscription gets its own copy, with its own backlog and its own consumer. Delivery is at-least-once, so every consumer must be idempotent, and the ack deadline is the contract: a message that is not acknowledged in time is redelivered, which is why a slow consumer produces duplicates rather than a stall. Dead-letter topics catch messages that fail repeatedly, ordering keys keep related messages in order for a subscription, and BigQuery and Cloud Storage subscriptions write straight to those services without a consumer at all. Retention defaults to seven days, which is the real limit on how long a consumer can be down before data is lost.""",
 "code": r"""gcloud pubsub topics create orders-events
gcloud pubsub subscriptions create orders-worker-sub --topic=orders-events \
 --ack-deadline=60 --message-retention-duration=7d \
 --dead-letter-topic=orders-dlq --max-delivery-attempts=5 \
 --enable-exactly-once-delivery

# publish one event and read it back
gcloud pubsub topics publish orders-events \
 --message='{"order_id":4471,"event":"paid"}' --ordering-key=4471

gcloud pubsub subscriptions pull orders-worker-sub --limit=1 --auto-ack \
 --format="value(message.data)"

# the numbers that matter: backlog, oldest unacked age, and redeliveries
gcloud monitoring time-series list \
 --filter='metric.type="pubsub.googleapis.com/subscription/num_undelivered_messages"' \
 --format="table(metric.labels.subscription,points[0].value.int64Value)\"""",
 "lang": "bash"},
 {"name": "BigQuery: storage, slots and the query bill",
 "body": """BigQuery separates storage from compute. Storage is columnar and cheap; compute is slots, and you either pay per byte scanned (on-demand) or buy a reservation of slots. That is why the cost question is always "how many bytes will this query read", and why a SELECT * on a large table is a financial decision. Partitioning by date and clustering by the columns you filter lets BigQuery skip data, and a query without a partition filter on a partitioned table reads the whole thing. Always dry-run a query before running it on a big table: the dry run returns the bytes it would scan, for free. Streaming inserts are for low latency, the Storage Write API is the modern path, and loading files from Cloud Storage is the cheapest way to get volume in.""",
 "code": r"""# what will this cost, before it runs
bq query --dry_run --use_legacy_sql=false '
 select date, sum(amount) as revenue
 from `analytics-prod.orders.fact_orders`
 where date between "2026-12-01" and "2026-12-28"
 group by date'

# a partitioned, clustered table: the two settings that decide the bill
bq mk --table --time_partitioning_field=date --time_partitioning_type=DAY \
 --clustering_fields=customer_id,channel analytics-prod:orders.fact_orders \
 date:DATE,customer_id:INT64,channel:STRING,amount:NUMERIC

# how much did the last day of queries actually scan?
bq query --use_legacy_sql=false '
 select job_id, total_bytes_processed/1e9 as gb, user_email
 from `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
 where creation_time > timestamp_sub(current_timestamp(), interval 1 day)
 order by total_bytes_processed desc limit 10'

# slots: who is competing, and is the reservation full
bq ls --reservation --location=asia-south1 --project_id=analytics-prod""",
 "lang": "bash"},
 {"name": "Logging, Monitoring and the SLO view",
 "body": """Cloud Logging collects logs into buckets with retention you set, and log sinks route them to BigQuery, Cloud Storage or Pub/Sub for the long term. Log-based metrics turn a log line into a counter you can alert on, which is the cheapest way to get a business metric into monitoring. Cloud Monitoring holds metrics, dashboards, uptime checks and alerting policies, and it is where an SLO lives: a service level objective on availability or latency, with a burn-rate alert that fires when you are spending the error budget too fast. The distinction worth internalising is between a symptom (users cannot check out) and a cause (CPU is high). Alert on symptoms with SLO burn, and use causes for dashboards, or the on-call rotation learns to ignore the pager.""",
 "code": r"""# keep 30 days of logs, and send everything to BigQuery for the long tail
gcloud logging buckets update _Default --location=global --retention-days=30
gcloud logging sinks create orders-to-bq \
 bigquery.googleapis.com/projects/analytics-prod/datasets/ops_logs \
 --log-filter='resource.type="cloud_run_revision" AND resource.labels.service_name="orders-api"'

# a log line becomes a metric you can alert on
gcloud logging metrics create checkout_failures \
 --description="5xx on checkout" \
 --log-filter='resource.type="cloud_run_revision" AND textPayload:"checkout failed"'

# an uptime check and an alerting policy on the symptom, not the cause
gcloud monitoring uptime create orders-api-uptime \
 --resource-labels=host=orders-api-abc123.a.run.app \
 --resource-type=uptime-url --protocol=https --path=/healthz --period=60

gcloud monitoring policies list --format="table(displayName,enabled,conditions[0].displayName)\"""",
 "lang": "bash"},
 {"name": "Org policy, quotas and why the console says no",
 "body": """Two different systems say no, and telling them apart saves hours. Org policy constraints are guardrails set at organisation or folder level: they can forbid public buckets, external IPs, service account keys or whole services, and they cannot be overridden by a project owner. Quotas are capacity limits, per project and per region: CPUs in asia-south1, load balancer backends, API requests per minute. A permission error means IAM; a constraint violation names the constraint; a quota error names the quota and the region. The reason this matters operationally is that a Terraform plan which works in one project fails in another with an error that looks like a bug, when the difference is a folder-level constraint or a regional quota nobody raised.""",
 "code": r"""# the guardrails that stop the three classic leaks
gcloud resource-manager org-policies enable-enforce storage.publicAccessPrevention \
 --organization=123456789012
gcloud resource-manager org-policies enable-enforce compute.vmExternalIpAccess \
 --organization=123456789012 --allow=none
gcloud resource-manager org-policies enable-enforce iam.disableServiceAccountKeyCreation \
 --organization=123456789012

# what constraints apply here, and which ones are inherited
gcloud resource-manager org-policies list --project=analytics-prod

# quotas: what is actually exhausted, in this region
gcloud compute regions describe asia-south1 \
 --format="table(quotas.metric,quotas.limit,quotas.usage)" | head -20

# and the API-level quota that bites during a launch
gcloud services quota list --service=run.googleapis.com --consumer=projects/analytics-prod""",
 "lang": "bash"},
 ],
 "worked": [
 {"title": "A Cloud Run service that scales to zero without a slow first request",
 "problem": """An internal API on Cloud Run is idle most of the day, which is why it is on Cloud Run, and every morning the first users see four to six seconds of latency. Nobody is sure whether that is the container start, the database connection, or the framework booting.""",
 "steps": [
 {"text": "Measure the cold start properly before changing anything: separate the platform's start latency from your application's boot time using the container's own timestamps.",
  "code": r"""gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.service_name="orders-api"' \
 --limit=50 --format="value(timestamp,textPayload)" | grep -i "started in\|listening"
# 2026-12-28T03:00:04Z  server listening on 8080 after 3120 ms""",
  "lang": "bash"},
 {"text": "Move the slow part out of the request path: open the database pool during startup, not on the first request, and set a minimum instance so the platform keeps one warm.",
  "code": r"""gcloud run deploy orders-api --image=asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v43 \
 --region=asia-south1 --min-instances=1 --concurrency=80 --cpu-boost \
 --set-env-vars=ENV=prod,POOL_MIN=2,POOL_MAX=8""",
  "lang": "bash"},
 {"text": "Check the concurrency setting against what the service actually does. A service that holds a database connection per request wants a lower concurrency than the default 80.",
  "code": r"""# concurrency x max-instances x pool size must fit the database
# 80 x 20 x 8 = 12,800 connections: far too many
gcloud run services update orders-api --region=asia-south1 --concurrency=20 --max-instances=20
# 20 x 20 x 8 = 3,200, still too many: pool of 2 and a proxy or Cloud SQL connector""",
  "lang": "bash"},
 {"text": "Verify with the metric a user experiences, at p99, over a morning, not with a single curl.",
  "code": r"""gcloud monitoring time-series list \
 --filter='metric.type="run.googleapis.com/request_latencies" AND resource.labels.service_name="orders-api"' \
 --interval-start-time=$(date -u -d '2 hours ago' +%Y-%m-%dT%H:%M:%SZ) \
 --format="table(points[0].value.distributionValue.mean,points[0].interval.endTime)\"""",
  "lang": "bash"},
 ],
 "final": """A measured cold-start number, a minimum instance sized to the traffic pattern, and a concurrency that matches the connection budget. Morning p99 drops from six seconds to under 400 ms, and the cost is one always-on instance."""},
 {"title": "A Pub/Sub consumer that loses nothing and duplicates nothing it cannot handle",
 "problem": """An order-events consumer writes rows to a database. During a deploy, messages are redelivered and orders are processed twice. During a slow database day, messages are redelivered because the ack deadline expires, and the same order is processed three times.""",
 "steps": [
 {"text": "Make the write idempotent first. Every other fix is a mitigation; an idempotent consumer is the actual answer.",
  "code": r"""create table processed_events (
  message_id text primary key,
  order_id   bigint not null,
  processed_at timestamptz not null default now()
);
insert into processed_events (message_id, order_id) values (:id, :order)
on conflict (message_id) do nothing;   -- 0 rows means already done""",
  "lang": "sql"},
 {"text": "Set the ack deadline above your p99 processing time, and extend it for the slow tail rather than hoping.",
  "code": r"""gcloud pubsub subscriptions update orders-worker-sub --ack-deadline=120
# in the client: extend when a message takes longer than half the deadline
# subscriber.modify_ack_deadline(ack_ids=[ack_id], ack_deadline_seconds=120)""",
  "lang": "bash"},
 {"text": "Add a dead-letter topic with a bounded number of attempts, so a poison message stops cycling and becomes visible.",
  "code": r"""gcloud pubsub subscriptions update orders-worker-sub \
 --dead-letter-topic=orders-dlq --max-delivery-attempts=5
gcloud pubsub subscriptions create orders-dlq-sub --topic=orders-dlq
# alarm on orders-dlq having any messages at all""",
  "lang": "bash"},
 {"text": "Use ordering keys for anything that must be processed in sequence per order, and accept that ordering is per key, not global.",
  "code": r"""gcloud pubsub topics publish orders-events \
 --message='{"order_id":4471,"event":"shipped"}' --ordering-key=4471
# enable message ordering on the subscription, and publish from one client per key""",
  "lang": "bash"},
 ],
 "final": """A consumer that can be killed at any point and restarted without duplicating work, a dead-letter queue with an alarm, and an ack deadline chosen from measured latency. The deploy that used to double-process 40 orders now double-processes none."""},
 {"title": "The BigQuery query that cost 400 dollars",
 "problem": """A dashboard query scanned 3 TB every time someone opened it, four times an hour. Nobody noticed until the monthly bill. The table was 40 GB of data and 3 TB of history, and the query had no partition filter.""",
 "steps": [
 {"text": "Find the query and its byte count from the jobs history rather than from memory.",
  "code": r"""bq query --use_legacy_sql=false '
 select job_id, user_email, total_bytes_processed/1e9 as gb, query
 from `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
 where creation_time > timestamp_sub(current_timestamp(), interval 7 day)
 order by total_bytes_processed desc limit 5'""",
  "lang": "bash"},
 {"text": "Dry-run the fixed query and compare the bytes, before deploying anything.",
  "code": r"""bq query --dry_run --use_legacy_sql=false '
 select date, sum(amount) from `analytics-prod.orders.fact_orders`
 where date = current_date("Asia/Kolkata") - 1 group by date'
# Query successfully validated. Estimating 180 MB of data will be processed.""",
  "lang": "bash"},
 {"text": "Make the table impossible to scan whole: partition on the date, cluster on the filter columns, and require a partition filter.",
  "code": r"""bq mk --table --time_partitioning_field=date \
 --require_partition_filter=true --clustering_fields=channel,customer_id \
 analytics-prod:orders.fact_orders_v2 date:DATE,channel:STRING,customer_id:INT64,amount:NUMERIC""",
  "lang": "bash"},
 {"text": "Put a materialised view in front of the dashboard so the repeated query is computed once, and cap the damage with a custom quota.",
  "code": r"""bq query --use_legacy_sql=false '
 create materialized view `analytics-prod.orders.mv_daily_revenue`
 partition by date cluster by channel as
 select date, channel, sum(amount) as revenue
 from `analytics-prod.orders.fact_orders_v2` group by date, channel'
bq update --max_bytes_billed=1099511627776 analytics-prod:orders.mv_daily_revenue""",
  "lang": "bash"},
 ],
 "final": """The same dashboard reading 180 MB instead of 3 TB, a table that refuses a query without a date filter, and a per-query byte cap so a mistake costs a gigabyte rather than a month's budget."""},
 {"title": "The permission denied that was actually an org policy",
 "problem": """A Terraform apply fails creating a bucket with a public read policy. The service account has Storage Admin on the project. The error says permission denied, and the team spends an afternoon re-granting roles that were never the problem.""",
 "steps": [
 {"text": "Read the error properly: a constraint violation names the constraint, a permission error names the permission. They are different systems.",
  "code": r"""# Error 412: storage.publicAccessPrevention violated for bucket orders-media-prod
# vs Error 403: caller does not have storage.buckets.create""",
  "lang": "bash"},
 {"text": "Ask the hierarchy what constraints apply to this project, including inherited ones.",
  "code": r"""gcloud resource-manager org-policies list --project=analytics-prod \
 --format="table(constraint,listPolicy.allValues,booleanPolicy.enforced)\"""",
  "lang": "bash"},
 {"text": "Change the design rather than the guardrail: private objects plus signed URLs, which is what the constraint was protecting you from.",
  "code": r"""gcloud storage buckets add-iam-policy-binding gs://orders-media-prod \
 --member="serviceAccount:cdn@analytics-prod.iam.gserviceaccount.com" \
 --role="roles/storage.objectViewer"
# serve through signed URLs or a load balancer with a backend bucket, never allUsers""",
  "lang": "bash"},
 {"text": "Prove the fix without weakening the policy, and write the constraint into the Terraform so the next person does not repeat the afternoon.",
  "code": r"""gcloud storage buckets describe gs://orders-media-prod \
 --format="value(iamConfiguration.publicAccessPrevention,iamConfiguration.uniformBucketLevelAccess.enabled)\"""",
  "lang": "bash"},
 ],
 "final": """A private bucket, a signed-URL path that works, and a note in the module that public access is blocked at the organisation level on purpose. The next apply takes two minutes instead of an afternoon."""},
 ],
 "mistakes": [
 {"title": "Granting Editor because it was faster",
 "wrong": r"""gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/editor\"""",
 "right": r"""gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/run.developer"
gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/logging.viewer"
# and for the one task that needs more, a time-bound grant on the resource
gcloud storage buckets add-iam-policy-binding gs://orders-media-prod \
 --member="user:dev@example.com" --role="roles/storage.objectAdmin\"""",
 "why": """Editor can create public buckets, open firewall rules and generate service account keys, so a compromised laptop becomes a compromised project. Predefined roles are narrow enough to be safe and still convenient; the extra two minutes per person is the cheapest security control in GCP."""},
 {"title": "Downloading a service account key for CI",
 "wrong": r"""gcloud iam service-accounts keys create key.json \
 --iam-account=deployer@analytics-prod.iam.gserviceaccount.com
# key.json committed to the repo, or pasted into a CI secret, valid forever""",
 "right": r"""gcloud iam workload-identity-pools create github --location=global
gcloud iam workload-identity-pools providers create-oidc gh \
 --location=global --workload-identity-pool=github \
 --issuer-uri="https://token.actions.githubusercontent.com" \
 --attribute-mapping="google.subject=assertion.sub"
# the workflow exchanges its OIDC token for a short-lived credential, nothing to leak""",
 "why": """A key is a password that never expires and is rarely rotated, and it is the most common cause of a cloud breach in small teams. Workload Identity Federation removes the secret entirely: the CI job proves who it is with a token GitHub signed, and Google issues credentials that expire in an hour."""},
 {"title": "Making a bucket public to serve a website",
 "wrong": r"""gsutil iam ch allUsers:objectViewer gs://orders-media-prod
# every object in the bucket is now readable by anyone who guesses the name""",
 "right": r"""gcloud storage buckets create gs://orders-media-prod --uniform-bucket-level-access \
 --public-access-prevention
gcloud storage sign-url gs://orders-media-prod/site/hero.jpg --duration=15m --private-key-file=key.json
# or a backend bucket behind the HTTPS load balancer with Cloud CDN""",
 "why": """allUsers is not a permission for a website, it is a permission for the internet, and it applies to every object including the ones you add later. Signed URLs and a CDN give the same result with a per-object, per-user expiry and a cache in front."""},
 {"title": "Assuming a bigger machine fixes a slow Cloud Run service",
 "wrong": r"""gcloud run services update orders-api --region=asia-south1 --cpu=4 --memory=2Gi
# same latency, four times the bill""",
 "right": r"""gcloud run services update orders-api --region=asia-south1 \
 --concurrency=20 --min-instances=1 --cpu-boost --cpu=1 --memory=512Mi
# then look at the actual p99 and the dependency latency, not the container size""",
 "why": """Cloud Run scales by instances and concurrency, and a request that waits on a database does not get faster with more CPU. The settings that change latency are concurrency, minimum instances and where the time actually goes. Adding CPU is the most expensive way to change nothing."""},
 {"title": "Deploying to the wrong project because the name looked right",
 "wrong": r"""gcloud run deploy orders-api --source=.
# deployed to whatever project the current config pointed at""",
 "right": r"""gcloud config set project analytics-prod
gcloud run deploy orders-api --source=. --region=asia-south1
# and in CI, an explicit --project on every command, never an inherited default
gcloud run deploy orders-api --source=. --project=analytics-prod --region=asia-south1""",
 "why": """Project ids are unique and display names are not, and a config left over from a debugging session points wherever the last person left it. In CI there is no config at all, so an omitted --project is either an error or a deployment to a default project nobody intended."""},
 ],
 "interview": [
 {"q": "Explain the GCP resource hierarchy and how an IAM policy at the folder level affects a project.",
 "a": """Organisation, folders, projects, resources. A policy bound at the folder grants its role to every principal listed, on every project and resource below it, and the effective permission set at a resource is the union of allows from every ancestor minus any deny policy. So a role granted on a folder cannot be removed by a project owner, only overridden by a deny, and that is exactly why folders are the right place for team-wide access and the wrong place for experiments."""},
 {"q": "When would you choose Cloud Run over GKE, and when is that the wrong call?",
 "a": """Cloud Run when the workload is stateless HTTP, traffic is bursty and you want scale to zero and no node management. It is the wrong call when you need a daemon on every node, a stateful workload, GPUs with specific drivers, custom networking or a long-lived background process, because Cloud Run freezes CPU outside request handling unless you pay for it always-on. GKE Autopilot is the middle ground: pods and controllers, without node pools to patch."""},
 {"q": "How does a global VPC change the way you design a multi-region service?",
 "a": """Subnets are regional but the network is global, so instances in Mumbai and Frankfurt share private address space and route to each other without peering or a VPN, and firewall rules are written once against the network. The design consequence is that you separate the network from the regions: one VPC, one address plan, subnets per region, and routing decisions made by the load balancer's anycast IP rather than by DNS tricks. The risk is that a single global VPC is a single blast radius for firewall mistakes."""},
 {"q": "A Cloud Run service is fast in testing and slow in production. What do you check?",
 "a": """Cold starts first: minimum instances, container image size, and whether the app opens connections at startup or per request. Then concurrency and the connection budget: 80 concurrent requests per instance against a database pool of 8 means queueing inside the instance. Then CPU allocation, because background work after the response is frozen. And finally the dependency: a service that waits on a slow API is slow regardless of its own configuration."""},
 {"q": "How do you make a Pub/Sub consumer exactly-once in practice?",
 "a": """You cannot make delivery exactly-once end to end, so you make the effect idempotent. Store a message id with a unique constraint and ignore the duplicate insert; make every downstream write keyed by a business id that can be applied twice. Pub/Sub offers exactly-once delivery for pull subscriptions within a region, which removes duplicates in the happy path, but a crash between processing and acking still needs idempotency, and a push subscription does not get the guarantee at all."""},
 {"q": "Walk me through why a BigQuery query costs what it costs, and how you would cut it by 90 percent.",
 "a": """On-demand pricing bills bytes scanned, and a columnar store only reads the columns you select, so SELECT * plus no partition filter is the expensive shape. Cut it by selecting only needed columns, filtering on the partition column so the engine skips partitions, clustering on the columns you filter by so it skips blocks inside a partition, and pre-aggregating into a materialised view for repeated dashboard queries. Then set a maximum bytes billed so a mistake fails instead of billing."""},
 {"q": "How do you give a data team their own environment without giving them production access?",
 "a": """A folder for the data team, a project per environment inside it, and roles granted on the folder for the team group rather than per person. Production data reaches them through a dataset they can read but not write, or through an export, never through a role on the production project. Org policy constraints on the folder stop public buckets and service account keys, and a budget alert on the project catches the runaway query before the invoice does."""},
 {"q": "Design the deployment for a service that must survive the loss of a region.",
 "a": """Cloud Run deployed to two or three regions behind a global external load balancer with one anycast IP, so the failure is absorbed by the load balancer rather than by DNS. The data layer decides the rest: Cloud SQL with a cross-region replica, or Spanner if you need synchronous consistency across regions, and a documented promotion with a measured RPO. Artifacts are in Artifact Registry replicated to both regions, and the deploy pipeline can build in either."""},
 {"q": "A teammate says they have permission but get a 403. How do you find out what is going on?",
 "a": """Use the policy troubleshooter with the exact permission and principal, which evaluates the effective policy including inherited grants and deny policies. Then check whether the API is enabled on the project, whether the resource is in a different project than they think, and whether an org policy constraint is the real blocker, since a constraint violation sometimes surfaces as a permission error in tooling. The order matters: permission, API enablement, constraint, quota."""},
 {"q": "How do you keep GCP spend predictable for a startup with bursty traffic?",
 "a": """Budgets and alerts per project, with the project as the cost boundary so a bill maps to an owner. Scale-to-zero services by default, with minimum instances only where latency demands it and a note saying why. Committed use discounts for the steady baseline, and BigQuery on-demand with per-query byte caps until the pattern is known, then a reservation if the usage is steady. And a monthly review of the top three cost lines, because a line item you cannot explain is the one that doubles."""},
 ],
 "practice": [
 {"task": "Build a project hierarchy: an organisation or a folder, two projects (staging and prod), and a group-based IAM grant at the folder that gives read access to both without granting anything in production.",
 "good": """You can show the policy at the folder, the effective policy in each project, and the one permission the group has that you deliberately excluded from prod. You can also explain why granting at the project level instead would have created drift the next time a project is added."""},
 {"task": "Deploy the same container to Cloud Run and to a Compute Engine VM, and measure the cold start and the monthly cost of each at zero traffic.",
 "good": """Cloud Run bills near zero and pays a cold start; the VM bills the same whether anyone calls it or not and has no cold start. You can state the traffic level at which the VM becomes cheaper, with the numbers you measured rather than a rule of thumb."""},
 {"task": "Build a Pub/Sub pipeline: publisher, consumer writing to BigQuery, dead-letter topic, and an alert when the backlog is over ten minutes old.",
 "good": """You can kill the consumer mid-batch and show no data loss, publish a poison message and show it landing in the dead-letter topic, and show the alert firing on backlog age rather than on message count."""},
 {"task": "Take a BigQuery table with 100 GB and cut a dashboard query from a full scan to under a gigabyte, with the dry-run numbers before and after.",
 "good": """You have a partitioned and clustered table, a materialised view for the dashboard, a maximum bytes billed on the query, and a before/after table of bytes scanned and elapsed time. You can explain which of the three changes did most of the work."""},
 ],
 "next": [
 ["Google Cloud architecture framework", "https://cloud.google.com/architecture/framework"],
 ["Resource hierarchy and IAM overview", "https://cloud.google.com/iam/docs/overview"],
 ["VPC network overview", "https://cloud.google.com/vpc/docs/vpc"],
 ["Cloud Run documentation", "https://cloud.google.com/run/docs"],
 ["BigQuery best practices for controlling costs", "https://cloud.google.com/bigquery/docs/best-practices-costs"],
 ["Pub/Sub documentation", "https://cloud.google.com/pubsub/docs"],
 ],
}


# EXTRA-BLOCK: page-owned extras, read by scripts/build_pages.py
VIDEOS = {
 "Projects, folders and the resource hierarchy": {
  "id": "x2z11Z-HsXU",
  "title": "How to Create Organization, Folders, and Projects in Google Cloud | GCP Resource Hierarchy",
  "channel": "TechTrapture",
  "length": "20:45",
  "views": "55K",
  "why": "The clearest walkthrough of organisation, folders and projects, done in the console so you see where a policy actually lands. The first ten minutes answer the question this page opens with."
 },
 "IAM: roles, service accounts and least privilege": {
  "id": "xXk1YlkKW_k",
  "title": "What are Service Accounts?",
  "channel": "Google Cloud Tech",
  "length": "5:29",
  "views": "136K",
  "why": "Google's own five minutes on what a service account is and why it is a principal, not a password. Short enough to watch twice, and it is the vocabulary every other GCP doc assumes."
 },
 "VPC: a global network with regional subnets": {
  "id": "XLaFU1t9pM8",
  "title": "EP 11. GCP Networking | What is Google Cloud VPC | Google Cloud Networking Explained",
  "channel": "Tech Tutorials with Piyush",
  "length": "22:47",
  "views": "62K",
  "why": "A full walkthrough of a custom-mode VPC with regional subnets and firewall rules, built rather than described. The subnet and firewall sections are the ones to keep."
 },
 "Compute: Compute Engine, GKE and Cloud Run": {
  "id": "x12EOsVt2oU",
  "title": "Moving from GKE to Cloud Run",
  "channel": "Google Cloud Tech",
  "length": "4:09",
  "views": "4.6K",
  "why": "Google's own framing of when a workload moves from a cluster to Cloud Run, with the trade-offs named. Useful precisely because it argues for the smaller platform instead of the bigger one."
 },
 "Cloud Run: scale to zero and cold starts": {
  "id": "sqUuofLBfFw",
  "title": "Deploy Python Applications - Google Cloud Run with Docker",
  "channel": "NeuralNine",
  "length": "17:54",
  "views": "57K",
  "why": "Deploys a real Python service with Docker and shows the settings that change behaviour: concurrency, memory and the cold start. The most practical Cloud Run walkthrough of the eight."
 },
 "Cloud Storage: buckets, classes and consistency": {
  "id": "8DMOJ6Lgm7s",
  "title": "Bucket options in Cloud Storage",
  "channel": "Google Cloud Tech",
  "length": "3:27",
  "views": "38K",
  "why": "Three minutes from Google on bucket location, class and the settings that decide cost. Watch it before you create the bucket you will keep for years."
 },
 "Pub/Sub: the queue you never size": {
  "id": "jYIgcdIW1yk",
  "title": "Google Cloud PubSub beginners hands on Lab",
  "channel": "SkillCurb",
  "length": "7:47",
  "views": "25K",
  "why": "A hands-on lab: create a topic, a subscription, publish and pull, and watch the backlog move. The ack behaviour is easier to understand when you see it once."
 },
 "BigQuery: storage, slots and the query bill": {
  "id": "MH5M2Crn6Ag",
  "title": "Google BigQuery Tutorial",
  "channel": "MeasureSchool",
  "length": "15:01",
  "views": "412K",
  "why": "Fifteen minutes that cover loading data, querying and the cost model, from a channel that explains the why. The partitioning section is what stops the surprise invoice."
 }
}
COMPANY = [
 {
  "title": "A logistics startup's delivery tracking pipeline",
  "context": "A same-day delivery startup with 400 riders in three cities. Every rider app sends a location ping every ten seconds, and every order emits status events: picked up, in transit, delivered, failed. Operations needs a live board, the customer needs a tracking page, and finance needs a per-order cost at the end of the month. The whole pipeline is four GCP services and one Cloud Run service.",
  "flow": [
   {
    "step": "Rider apps publish to a Pub/Sub topic with the order id as the ordering key, so two events for one order never arrive out of order.",
    "code": "gcloud pubsub topics create rider-events\ngcloud pubsub topics create order-status\ngcloud pubsub subscriptions create order-status-live --topic=order-status \\\n --ack-deadline=30 --message-retention-duration=7d \\\n --dead-letter-topic=order-dlq --max-delivery-attempts=5 --enable-message-ordering",
    "lang": "bash"
   },
   {
    "step": "A Cloud Run service consumes the stream, writes the current state to a database and appends the history to BigQuery. It is idempotent by message id, so a redelivery is free.",
    "code": "@app.post(\"/consume\")\ndef consume(req):\n    msg = json.loads(base64.b64decode(req.json[\"message\"][\"data\"]))\n    with db.transaction():\n        done = db.execute(\n            \"insert into processed_events (message_id, order_id) values (%s,%s) \"\n            \"on conflict (message_id) do nothing returning message_id\",\n            (req.json[\"message\"][\"messageId\"], msg[\"order_id\"])).fetchone()\n        if not done:\n            return \"\", 204                      # already handled\n        db.execute(\"update orders set status=%s, updated_at=now() where id=%s\",\n                   (msg[\"status\"], msg[\"order_id\"]))\n    bq.insert(\"analytics-prod.orders.events\", [msg])\n    return \"\", 204",
    "lang": "py"
   },
   {
    "step": "BigQuery gets the history with a subscription that writes straight to the table, so the long-term record does not depend on the consumer being up.",
    "code": "gcloud pubsub subscriptions create order-status-bq --topic=order-status \\\n --bigquery-table=projects/analytics-prod/datasets/orders/tables/events \\\n --use-topic-schema --write-metadata",
    "lang": "bash"
   },
   {
    "step": "The live board reads the current state from the database, and the tracking page reads a cache in front of it. Neither one queries BigQuery, because a dashboard query on a live table is how you pay for the same bytes twice.",
    "code": "gcloud run deploy tracking-api --source=./api --region=asia-south1 \\\n --concurrency=80 --min-instances=2 --max-instances=40 --allow-unauthenticated \\\n --set-env-vars=REDIS_HOST=10.10.1.9,ENV=prod",
    "lang": "bash"
   },
   {
    "step": "Alarm on the backlog's age, not its size, because 10,000 messages that arrived a second ago is healthy and 50 that arrived an hour ago is an outage.",
    "code": "gcloud monitoring policies create --policy-from-file=backlog-age.json\n# condition: pubsub.googleapis.com/subscription/oldest_unacked_message_age > 300s for 2 minutes",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "The tracking page shows riders in the wrong city, and some orders jump backwards from delivered to in transit.",
    "why": "Ordering was enabled on the topic but not on the subscription, and two consumer instances processed the same order's events concurrently. Later events were applied first, so the status regressed.",
    "fix": "Message ordering enabled on the subscription as well as the topic, and the consumer keyed by order id so one order is handled by one instance. The database write also became conditional on the event timestamp, so an out-of-order event cannot move a status backwards."
   },
   {
    "what": "A deploy of the consumer causes a burst of duplicate cost entries in finance's per-order report.",
    "why": "The old revision was still receiving messages while the new one started, and both wrote to BigQuery. The BigQuery subscription also wrote the same events, so the table had two copies with different insert times.",
    "fix": "Idempotency on message id at the database, a dedupe view in BigQuery on (message_id) with the latest write winning, and one writer per sink: the consumer owns the state table, the BigQuery subscription owns the history table."
   },
   {
    "what": "The month-end finance query scans 4 TB and takes forty minutes.",
    "why": "The events table was never partitioned. Every finance query filtered by month and scanned the full history, and the table had grown to 900 GB of raw events.",
    "fix": "Partitioned by event date, clustered by city and status, with a required partition filter, plus a daily materialised view of per-order cost that finance queries instead of the raw table."
   }
  ],
  "question": "Ops wants the live board to be accurate to the second. Tracking wants it to be cheap. What do you put in front of the database, and what do you tell each team about the staleness they are accepting?"
 },
 {
  "title": "A retail media company's analytics platform",
  "context": "A retail media business runs campaigns for 200 brands across three marketplaces. Every impression and click lands in BigQuery, dashboards are shared with clients, and the bill is the largest line in the company's cloud spend. There are four analysts, one data engineer, and a hard requirement that a client never sees another client's numbers.",
  "flow": [
   {
    "step": "Land raw events in Cloud Storage, not straight into BigQuery, so a bad deploy can be replayed without asking partners to resend.",
    "code": "gcloud storage buckets create gs://media-raw-events --location=asia-south1 \\\n --uniform-bucket-level-access --public-access-prevention\ngcloud storage buckets update gs://media-raw-events --lifecycle-file=lifecycle.json\n# raw events: keep 90 days hot, then Nearline for a year",
    "lang": "bash"
   },
   {
    "step": "Load into a partitioned, clustered fact table with a required partition filter, so no query can scan the full history by accident.",
    "code": "bq load --source_format=NEWLINE_DELIMITED_JSON \\\n --time_partitioning_field=event_date --require_partition_filter=true \\\n --clustering_fields=client_id,campaign_id \\\n analytics-prod:media.fact_events gs://media-raw-events/2026/12/28/*.json",
    "lang": "bash"
   },
   {
    "step": "Isolate clients with authorised views, not with a WHERE clause every analyst must remember.",
    "code": "bq mk --view \\\n 'select * from `analytics-prod.media.fact_events` where client_id = \"brand-4471\"' \\\n analytics-prod:media.v_brand_4471\nbq add-iam-policy-binding --member=\"group:brand-4471@example.com\" \\\n --role=\"roles/bigquery.dataViewer\" analytics-prod:media.v_brand_4471",
    "lang": "bash"
   },
   {
    "step": "Cap the damage per analyst and per dashboard with byte limits, and watch the jobs history weekly rather than the invoice monthly.",
    "code": "bq query --use_legacy_sql=false --maximum_bytes_billed=10737418240 '\n select campaign_id, sum(clicks) from `analytics-prod.media.fact_events`\n where event_date = current_date(\"Asia/Kolkata\") - 1 group by 1'\n\nbq query --use_legacy_sql=false '\n select user_email, sum(total_bytes_processed)/1e12 as tb, count(*) jobs\n from `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT\n where creation_time > timestamp_sub(current_timestamp(), interval 7 day)\n group by 1 order by tb desc'",
    "lang": "bash"
   },
   {
    "step": "Put the numbers clients look at into materialised views refreshed on a schedule, so the dashboard is a small scan rather than an analytical query per page load.",
    "code": "bq query --use_legacy_sql=false '\n create materialized view `analytics-prod.media.mv_campaign_daily`\n partition by event_date cluster by client_id as\n select event_date, client_id, campaign_id, sum(impressions) imp, sum(clicks) clk\n from `analytics-prod.media.fact_events` group by 1,2,3'",
    "lang": "bash"
   }
  ],
  "failures": [
   {
    "what": "One client's dashboard shows another client's campaign names.",
    "why": "The dashboard connected with a service account that had dataViewer on the dataset, and the row-level filter lived in the BI tool. A copied dashboard dropped the filter and the underlying permission was wide enough to return everything.",
    "fix": "Authorised views per client, so the permission boundary is BigQuery rather than the BI tool's query builder. The service account behind the dashboard can read only the views it needs, and a client filter that is missing returns an error instead of someone else's data."
   },
   {
    "what": "The BigQuery bill triples in a week and nobody changed a dashboard.",
    "why": "An analyst wrote a query that joined the raw events table to itself without a partition filter, and ran it on a schedule every ten minutes. On-demand pricing billed bytes scanned, and the schedule turned one expensive query into 4,000 of them.",
    "fix": "Required partition filters on the fact table, maximum bytes billed on the analyst's project, and a look at the jobs history sorted by total bytes rather than by count. The scheduled query was rewritten against the materialised view and cost fell by 96 percent."
   },
   {
    "what": "A campaign report is wrong by 8 percent and nobody can reproduce the client's number.",
    "why": "Two ingestion paths wrote to the same table: a streaming insert for live data and a nightly batch load. The batch overwrote rows the streaming path had already counted, and there was no dedupe key.",
    "fix": "One writer per table, a dedupe view keyed by event id with the latest ingest time winning, and a reconciliation query that compares the raw file count in Cloud Storage against the row count in BigQuery every morning."
   }
  ],
  "question": "A client asks for a dashboard that updates every minute. What do you build, what does it cost, and what do you refuse to promise?"
 }
]
PROJECTS = [
 {
  "title": "A Cloud Run service with a budget, an SLO and a cold start you measured",
  "brief": "Deploy a small API to Cloud Run, put it behind a load balancer with a custom domain, and make it survive a traffic spike without a connection storm. Measure the cold start, set a minimum instance, and add an alert on the latency a user actually feels.",
  "time": "An evening",
  "stack": "Cloud Run, Artifact Registry, Cloud SQL or an external Postgres, Cloud Monitoring, a budget alert",
  "steps": [
   {
    "text": "Build and push an image, then deploy with the settings that decide behaviour: concurrency, minimum instances and a CPU boost for start-up.",
    "code": "gcloud artifacts repositories create apps --repository-format=docker --location=asia-south1\ndocker build -t asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v1 .\ndocker push asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v1\ngcloud run deploy orders-api --image=asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v1 \\\n --region=asia-south1 --concurrency=40 --min-instances=1 --max-instances=20 --cpu-boost",
    "lang": "bash"
   },
   {
    "text": "Give the service its own identity with only the permissions it needs, and no key anywhere.",
    "code": "gcloud run services update orders-api --region=asia-south1 \\\n --service-account=orders-api@analytics-prod.iam.gserviceaccount.com\ngcloud projects add-iam-policy-binding analytics-prod \\\n --member=\"serviceAccount:orders-api@analytics-prod.iam.gserviceaccount.com\" \\\n --role=\"roles/cloudsql.client\\\"",
    "lang": "bash"
   },
   {
    "text": "Measure the cold start from the logs, then set the minimum instance from the traffic pattern rather than from a guess.",
    "code": "gcloud logging read 'resource.labels.service_name=\"orders-api\" AND textPayload:\"listening\"' \\\n --limit=20 --format=\"value(timestamp,textPayload)\\\"",
    "lang": "bash"
   },
   {
    "text": "Add an uptime check, a latency alert at the p99 threshold a user would notice, and a budget alert that fires before the invoice.",
    "code": "gcloud billing budgets create --billing-account=0X0X0X-0X0X0X-0X0X0X \\\n --display-name=\"analytics-prod monthly\" --budget-amount=200USD \\\n --threshold-rule=percent=0.5 --threshold-rule=percent=0.9",
    "lang": "bash"
   }
  ],
  "done": [
   "A service that answers in under 500 ms at p99 with one minimum instance and scales to twenty under load",
   "No service account key anywhere, and the runtime identity can reach exactly one database and one bucket",
   "A cold-start number you measured, and an uptime check plus a latency alert in OK state"
  ],
  "learn": "How Cloud Run's billing and scaling actually interact: what you pay for when idle, what a cold start costs in latency, and why concurrency is the setting that decides how many instances you need."
 },
 {
  "title": "A Pub/Sub pipeline into BigQuery with a dead-letter queue",
  "brief": "Build the pipeline that every event-driven GCP service needs: publisher, consumer, dead-letter topic, BigQuery sink, and alerts on backlog age and dead-letter depth. Then prove it survives a consumer crash and a poison message.",
  "time": "A weekend",
  "stack": "Pub/Sub, Cloud Run or a small VM consumer, BigQuery, Cloud Monitoring, a Python publisher",
  "steps": [
   {
    "text": "Create the topic, the subscription with a bounded delivery attempt count, and the dead-letter topic before writing any consumer code.",
    "code": "gcloud pubsub topics create orders-events\ngcloud pubsub topics create orders-dlq\ngcloud pubsub subscriptions create orders-worker-sub --topic=orders-events \\\n --ack-deadline=60 --dead-letter-topic=orders-dlq --max-delivery-attempts=5 \\\n --message-retention-duration=7d",
    "lang": "bash"
   },
   {
    "text": "Write the consumer so that processing is idempotent and the ack happens only after the write commits.",
    "code": "def handle(message):\n    event = json.loads(message.data)\n    with db.transaction():\n        inserted = db.execute(\n            \"insert into processed_events (message_id) values (%s) \"\n            \"on conflict do nothing returning message_id\", (message.message_id,)).fetchone()\n        if inserted:\n            db.execute(\"insert into orders (id, status) values (%s,%s) \"\n                       \"on conflict (id) do update set status = excluded.status\",\n                       (event[\"order_id\"], event[\"status\"]))\n    message.ack()          # after the commit, never before",
    "lang": "py"
   },
   {
    "text": "Add the BigQuery sink as a second subscription, so the history is written whether or not your consumer is healthy.",
    "code": "gcloud pubsub subscriptions create orders-bq --topic=orders-events \\\n --bigquery-table=projects/analytics-prod/datasets/orders/tables/events --write-metadata",
    "lang": "bash"
   },
   {
    "text": "Break it on purpose: kill the consumer mid-batch, publish a malformed message, and check the backlog and dead-letter metrics.",
    "code": "gcloud pubsub topics publish orders-events --message='not json'\ngcloud pubsub subscriptions pull orders-dlq-sub --limit=5 --auto-ack\ngcloud monitoring time-series list \\\n --filter='metric.type=\"pubsub.googleapis.com/subscription/num_undelivered_messages\"' \\\n --format=\"table(metric.labels.subscription,points[0].value.int64Value)\\\"",
    "lang": "bash"
   }
  ],
  "done": [
   "No data loss when the consumer is killed mid-batch, proven by row counts before and after",
   "A poison message that lands in the dead-letter topic instead of cycling forever",
   "Alerts on oldest unacked age and on dead-letter depth, both tested by triggering them"
  ],
  "learn": "What at-least-once actually means in practice, and why idempotency plus a bounded retry is the only combination that survives real operations. You also learn to alert on age rather than count."
 },
 {
  "title": "A project hierarchy with guardrails that stop the three classic leaks",
  "brief": "Create a folder with two projects, then make it impossible to create a public bucket, attach an external IP to a VM, or create a service account key, without asking anyone. Prove the guardrails work by trying to break them.",
  "time": "An afternoon",
  "stack": "Resource Manager, Org Policy, IAM, gcloud, a couple of intentionally bad Terraform plans",
  "steps": [
   {
    "text": "Set the constraints at the folder, not the project, so a new project inherits them automatically.",
    "code": "gcloud resource-manager org-policies enable-enforce storage.publicAccessPrevention \\\n --folder=884422113355\ngcloud resource-manager org-policies enable-enforce compute.vmExternalIpAccess \\\n --folder=884422113355 --allow=none\ngcloud resource-manager org-policies enable-enforce iam.disableServiceAccountKeyCreation \\\n --folder=884422113355",
    "lang": "bash"
   },
   {
    "text": "Grant team access with groups at the folder and narrow roles, then verify the effective policy from inside a project.",
    "code": "gcloud projects add-iam-policy-binding analytics-staging \\\n --member=\"group:data@example.com\" --role=\"roles/bigquery.dataViewer\"\ngcloud policy-troubleshoot iam //cloudresourcemanager.googleapis.com/projects/analytics-staging \\\n --principal-email=analyst@example.com --permission=storage.buckets.create",
    "lang": "bash"
   },
   {
    "text": "Try each forbidden action and capture the exact error, because that error is what the next engineer will search for.",
    "code": "gcloud storage buckets add-iam-policy-binding gs://test-public \\\n --member=allUsers --role=roles/storage.objectViewer\n# ERROR: Policy update failed: public access prevention is enforced\n\ngcloud iam service-accounts keys create k.json --iam-account=ci@analytics-prod.iam.gserviceaccount.com\n# ERROR: Key creation is disabled by the organization policy constraint",
    "lang": "bash"
   },
   {
    "text": "Write the exception path down: who can request a constraint override, on which folder, and how it is reviewed.",
    "code": "# exceptions live on a dedicated folder, granted per project, reviewed monthly\ngcloud resource-manager org-policies disable-enforce compute.vmExternalIpAccess \\\n --project=analytics-bastion",
    "lang": "bash"
   }
  ],
  "done": [
   "Three constraints enforced at the folder, with the exact error message recorded for each",
   "A group-based grant that gives the same access to a new project with no extra work",
   "A written exception process with one project that has an override and a reason"
  ],
  "learn": "That guardrails are a folder-level decision, not a per-project review, and that an error message is documentation. You also learn to design for the constraint rather than around it: signed URLs instead of public objects."
 }
]
INTERVIEW_KINDS = [
 "fundamentals",
 "fundamentals",
 "practical",
 "system design",
 "practical",
 "practical",
 "debugging",
 "system design",
 "debugging",
 "fundamentals"
]
DIAGRAMS = {
 "concept": {
  "Pub/Sub: the queue you never size": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Publisher\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Publisher</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">rider app, checkout, cron: publishes and forgets</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a publish that is retried after a timeout</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">writes the same event twice</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Topic</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">one copy per subscription, no sizing</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a topic with no subscription silently drops</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">everything</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Subscription</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">own backlog, own ack deadline, own consumer</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: an ack deadline shorter than processing</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">redelivers the same message forever</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Consumer</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">idempotent write, then ack</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: a crash between the write and the ack</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">produces a duplicate the code must tolerate</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Dead-letter topic</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">catches what fails five times</text></svg>",
   "caption": "Five boxes, and the four places an at-least-once pipeline loses or duplicates data.",
   "steps": [
    {
     "box": "Publisher",
     "does": "sends one message and does not wait for a consumer to exist",
     "sends": "a message with attributes, a payload and optionally an ordering key",
     "breaks": "a publish retried after a client timeout creates a duplicate; the publisher's message id is what makes the consumer's dedupe possible"
    },
    {
     "box": "Topic",
     "does": "fans a message out to every subscription attached to it",
     "sends": "a copy per subscription",
     "breaks": "a topic with no subscription accepts and discards messages: the publish succeeds and the data is gone, which is the quietest failure in the system"
    },
    {
     "box": "Subscription",
     "does": "holds a backlog for up to the retention period and tracks the ack deadline per message",
     "sends": "messages, redelivered when the deadline passes",
     "breaks": "retention of seven days is the real outage budget: a consumer down for eight days loses data no matter what the dashboard says"
    },
    {
     "box": "Consumer",
     "does": "processes and acknowledges, ideally idempotently",
     "sends": "an ack, or nothing if it fails",
     "breaks": "processing before acking is correct and still duplicates: the crash window between commit and ack is why every consumer needs an idempotency key"
    },
    {
     "box": "Dead-letter topic",
     "does": "receives messages that exceed the delivery attempt limit",
     "sends": "the failed messages, with their delivery attempt count",
     "breaks": "an unwatched dead-letter topic turns a bug into silent data loss: alert on any message arriving there at all"
    }
   ]
  }
 },
 "company": {
  "A logistics startup's delivery tracking pipeline": {
   "svg": "<svg viewBox=\"0 0 360 454\" role=\"img\" aria-label=\"Rider app\"><rect x=\"6\" y=\"4\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"26\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Rider app</text><text x=\"16\" y=\"40\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">one ping every 10 seconds per rider</text><line x1=\"24\" y1=\"58\" x2=\"24\" y2=\"74\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 75 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"70\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: offline riders buffer pings and replay them</text><text x=\"36\" y=\"81\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">hours late, out of order</text><rect x=\"6\" y=\"102\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"124\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Pub/Sub topic</text><text x=\"16\" y=\"138\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">ordering key = order id</text><line x1=\"24\" y1=\"156\" x2=\"24\" y2=\"172\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 173 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"168\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: ordering enabled on the topic but not the</text><text x=\"36\" y=\"179\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">subscription gives no ordering at all</text><rect x=\"6\" y=\"200\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"222\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Cloud Run consumer</text><text x=\"16\" y=\"236\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">idempotent write to state, append to history</text><line x1=\"24\" y1=\"254\" x2=\"24\" y2=\"270\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 271 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"266\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: two revisions running during a deploy both</text><text x=\"36\" y=\"277\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">consume the same messages</text><rect x=\"6\" y=\"298\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"320\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">BigQuery</text><text x=\"16\" y=\"334\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">partitioned by event date, clustered by city</text><line x1=\"24\" y1=\"352\" x2=\"24\" y2=\"368\" stroke=\"#17130F\" stroke-width=\"1.2\"/><path d=\"M24 369 l-4 -7 h8 z\" fill=\"#17130F\"/><text x=\"36\" y=\"364\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">fails here: no partition filter means the finance query</text><text x=\"36\" y=\"375\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#9A3B22\">scans the full history</text><rect x=\"6\" y=\"396\" width=\"348\" height=\"54\" rx=\"3\" fill=\"#FBF7EE\" stroke=\"#2B241D\" stroke-width=\"1\"/><text x=\"16\" y=\"418\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"12\" font-weight=\"600\" fill=\"#17130F\">Live board</text><text x=\"16\" y=\"432\" font-family:'IBM Plex Mono',ui-monospace,monospace font-size=\"9.5\" fill=\"#5C5147\">reads current state from the database and a cache</text></svg>",
   "caption": "A tracking pipeline in four services, and where each hop can lose, duplicate or reorder an event.",
   "steps": [
    {
     "box": "Rider app",
     "does": "publishes location and status events, buffering when offline",
     "sends": "events with an order id and a client timestamp",
     "breaks": "a phone that reconnects after an hour replays an hour of pings: the consumer must accept late events and order them by timestamp, not arrival"
    },
    {
     "box": "Pub/Sub topic",
     "does": "fans the stream out to the consumer and to BigQuery independently",
     "sends": "one copy per subscription, ordered per key if configured",
     "breaks": "ordering is per key and per subscription: the topic setting alone does nothing, and two consumers on one subscription still race"
    },
    {
     "box": "Cloud Run consumer",
     "does": "writes current state and appends history, idempotently",
     "sends": "a 204 ack after the transaction commits",
     "breaks": "a deploy with two revisions live is two consumers: idempotency on message id is what keeps the state correct during a rollout"
    },
    {
     "box": "BigQuery",
     "does": "keeps the long-term record and answers finance's questions",
     "sends": "partitioned, clustered rows with an ingest timestamp",
     "breaks": "a required partition filter is the difference between a 180 MB query and a 4 TB one, and finance will not know which they wrote"
    },
    {
     "box": "Live board",
     "does": "shows operations what is happening now",
     "sends": "rows from a cache in front of the state table",
     "breaks": "querying BigQuery for live state doubles the cost and the latency: the board belongs on the operational database"
    }
   ]
  }
 }
}
