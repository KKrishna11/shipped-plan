# -*- coding: utf-8 -*-
"""Deep page: Google Cloud Platform."""

PAGE = {
    'title': 'Google Cloud Platform (GCP)',
    'standfirst': 'GCP is organised differently from AWS in three ways that decide everything else: projects are the unit of isolation and billing, the network is global while subnets are regional, and permissions are inherited down a tree instead of attached to objects one by one. Learn the tree and the rest of the console stops being confusing.',
    'what': {
     'plain': "Google Cloud is a set of services addressed through one API, organised into a hierarchy: an organisation (your company's domain) contains folders, folders contain projects, and projects contain resources. Every resource belongs to exactly one project, and every project is a billing and quota boundary. IAM policies attach at any level of the tree and are inherited downward, so a role granted on a folder applies to every project inside it. Networking is global: a VPC spans regions, and a subnet is the regional object inside it. That single decision, network global and compute regional, is why a load balancer can have one anycast IP in front of backends on three continents.",
     'picture': 'A team creates a project called analytics-prod, gives three engineers the Editor role because it was the fastest way to unblock them, and ships a service. Six months later a security review finds a public Cloud Storage bucket, two service account keys in a GitHub repository, and a Compute Engine instance with an external IP that anyone can scan. None of it was malicious: Editor can create public buckets, create keys and open firewall rules, and no policy at the organisation level was stopping any of it. The fix is not a lecture about least privilege, it is an org policy constraint and a role that cannot do those three things.',
     'aside': 'The mental model: in GCP, the resource hierarchy is the security model. Where a policy sits in the tree decides who it applies to, and a constraint set at the organisation outranks anything a project tries to do. If you cannot explain which node grants a permission, you do not know why someone has it.',
    },
    'why': {
     'problem': "You want to run containers without managing nodes, query terabytes without a cluster, and give a data team its own sandbox without giving it your production database. GCP's answer is to make the project the unit of all three: a sandbox is a project, its billing is a project, its quota is a project, and deleting the project deletes everything in it. That is why teams that need many small isolated environments tend to like it.",
     'before': "Before projects and folders, cloud accounts were flat: one account, one set of users, one bill, and isolation was a naming convention. Teams shared a network, a quota and a blast radius. GCP's hierarchy made isolation cheap enough to do per environment and per team, at the cost of a new question on every request: which project is this resource in, and what does the tree say about it.",
     'aside': 'The trade is that the hierarchy is strict. A resource cannot move between projects for most services, quotas are per project per region, and deleting a project is irreversible after thirty days. The discipline that follows: name projects for their owner and environment, and treat creating one as an architectural decision, not a click.',
    },
    'concepts': [
     {
      'name': 'Projects, folders and the resource hierarchy',
      'body': "An organisation node exists if your company owns a domain; folders group projects by team, environment or business unit; projects hold resources. IAM policies are inherited: a role granted on a folder is effective on every project below it, and a role granted on the organisation is effective everywhere. That inheritance is the whole point, and it is also the trap, because a policy three levels up is invisible when you are debugging a single project. Every request is evaluated against the effective policy, which is the union of allows from every ancestor, minus any deny policy. Two practical habits follow: always know the project id (not the display name) before you run a command, and use the policy troubleshooter or the effective-policy view rather than reading one project's IAM page and guessing.",
      'code': r'''# which project am I actually pointed at, and as whom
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
gcloud projects create analytics-staging --folder=884422113355 --labels=env=staging,owner=data''',
      'lang': 'bash',
     },
     {
      'name': 'IAM: roles, service accounts and least privilege',
      'body': 'A role is a bundle of permissions; a policy binds a role to a principal at a node in the tree. The four basic roles (Owner, Editor, Viewer) are convenience bundles that are far too wide for production: Editor can create public buckets, open firewall rules and make service account keys. Predefined roles are the ones to use, and custom roles exist for the gaps. A service account is a principal for a workload rather than a person, and the credential question is the one that matters: a downloaded JSON key is a permanent password in a file, while Workload Identity Federation lets a CI job or a Kubernetes pod assume the service account with a short-lived token and nothing to leak. Grant the service account the narrowest role on the narrowest resource, and prefer impersonation for humans who occasionally need to act as one.',
      'code': r'''# a runtime identity that can read one bucket and write to one topic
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
 --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository\"''',
      'lang': 'bash',
     },
     {
      'name': 'VPC: a global network with regional subnets',
      'body': 'A VPC in GCP is a global object, and its subnets are regional. That is the opposite of AWS, and it changes what a network diagram looks like: one VPC can hold 10.0.1.0/24 in Mumbai and 10.0.2.0/24 in Frankfurt, and an instance in one region can reach an instance in the other over the same private network without peering. Firewall rules are attached to the network, not the subnet, and they select targets by network tag or service account, which is why a rule that says "allow 8080 from the load balancer" is written against the backend\'s service account rather than its IP. Private Google Access lets instances without external IPs reach Google APIs; Cloud NAT gives them outbound internet without inbound. Shared VPC lets one host project own the network while service projects attach their resources to it, which is how a platform team keeps control of the address space.',
      'code': r'''# one global network, two regional subnets, no external IPs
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
 --format="value(privateIpGoogleAccess,ipCidrRange)\"''',
      'lang': 'bash',
     },
     {
      'name': 'Compute: Compute Engine, GKE and Cloud Run',
      'body': 'Three products cover almost every compute decision. Compute Engine is a VM: full control, full responsibility, and the right answer when you need a specific kernel, a licence or a stateful host. GKE is Kubernetes: a cluster you either manage (Standard) or hand to Google (Autopilot, which bills per pod and removes node management). Cloud Run is a container behind an HTTPS endpoint that scales to zero and bills per request-time; it is the default for stateless HTTP services and for anything that looks like a webhook or an API. Cloud Functions is Cloud Run underneath with a functions runtime. The decision is not about which is more modern: it is about state, control and traffic. Stateless and request-driven goes to Cloud Run; a stateful or long-running workload goes to GKE or a VM; anything that needs a daemon on a host goes to GKE.',
      'code': r'''# the same container, three ways to run it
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
gcloud run services list --region=asia-south1''',
      'lang': 'bash',
     },
     {
      'name': 'Cloud Run: scale to zero and cold starts',
      'body': 'Cloud Run runs a container, gives it an HTTPS URL, and starts instances only when requests arrive. Concurrency is the number of simultaneous requests one instance handles, and it defaults to 80, which is why a Cloud Run service often needs fewer instances than people expect. Two details change behaviour more than any flag. First, CPU is only allocated during request processing unless you set CPU always allocated: a background thread that writes to a queue after the response will be frozen, and a slow start will be slower. Second, scale to zero means the first request after a quiet period pays a cold start, so latency-sensitive services set a minimum instance count, which is the one thing that turns a serverless bill into a fixed one. Revisions are immutable, and traffic splitting between them is how you canary.',
      'code': r"""gcloud run deploy orders-api --image=asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v42 \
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
      'lang': 'bash',
     },
     {
      'name': 'Cloud Storage: buckets, classes and consistency',
      'body': 'A bucket name is globally unique, and its location decides latency, price and, for some classes, durability. Objects are immutable: an update is a new version, which is why versioning and Object Lifecycle Management are the tools for retention rather than overwriting. Reads and writes are strongly consistent, including listing, so a file you just wrote is visible to everyone immediately, which removes a whole class of AWS-era bugs. Storage classes (Standard, Nearline, Coldline, Archive) trade retrieval cost and minimum storage duration for a lower per-GB price, and Autoclass moves objects between them automatically. Access is controlled by IAM, and uniform bucket-level access removes per-object ACLs, which is the setting that stops the classic public-object mistake. For private content served through a CDN, signed URLs replace public objects entirely.',
      'code': r'''gcloud storage buckets create gs://orders-media-prod \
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
gcloud storage sign-url gs://orders-media-prod/site/hero.jpg --duration=15m --private-key-file=key.json''',
      'lang': 'bash',
     },
     {
      'name': 'Pub/Sub: the queue you never size',
      'body': 'Pub/Sub is a topic you publish to and subscriptions that receive. You do not size partitions or brokers: a topic accepts messages and each subscription gets its own copy, with its own backlog and its own consumer. Delivery is at-least-once, so every consumer must be idempotent, and the ack deadline is the contract: a message that is not acknowledged in time is redelivered, which is why a slow consumer produces duplicates rather than a stall. Dead-letter topics catch messages that fail repeatedly, ordering keys keep related messages in order for a subscription, and BigQuery and Cloud Storage subscriptions write straight to those services without a consumer at all. Retention defaults to seven days, which is the real limit on how long a consumer can be down before data is lost.',
      'code': r'''gcloud pubsub topics create orders-events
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
 --format="table(metric.labels.subscription,points[0].value.int64Value)\"''',
      'lang': 'bash',
     },
     {
      'name': 'BigQuery: storage, slots and the query bill',
      'body': 'BigQuery separates storage from compute. Storage is columnar and cheap; compute is slots, and you either pay per byte scanned (on-demand) or buy a reservation of slots. That is why the cost question is always "how many bytes will this query read", and why a SELECT * on a large table is a financial decision. Partitioning by date and clustering by the columns you filter lets BigQuery skip data, and a query without a partition filter on a partitioned table reads the whole thing. Always dry-run a query before running it on a big table: the dry run returns the bytes it would scan, for free. Streaming inserts are for low latency, the Storage Write API is the modern path, and loading files from Cloud Storage is the cheapest way to get volume in.',
      'code': r'''# what will this cost, before it runs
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
bq ls --reservation --location=asia-south1 --project_id=analytics-prod''',
      'lang': 'bash',
     },
     {
      'name': 'Logging, Monitoring and the SLO view',
      'body': 'Cloud Logging collects logs into buckets with retention you set, and log sinks route them to BigQuery, Cloud Storage or Pub/Sub for the long term. Log-based metrics turn a log line into a counter you can alert on, which is the cheapest way to get a business metric into monitoring. Cloud Monitoring holds metrics, dashboards, uptime checks and alerting policies, and it is where an SLO lives: a service level objective on availability or latency, with a burn-rate alert that fires when you are spending the error budget too fast. The distinction worth internalising is between a symptom (users cannot check out) and a cause (CPU is high). Alert on symptoms with SLO burn, and use causes for dashboards, or the on-call rotation learns to ignore the pager.',
      'code': r'''# keep 30 days of logs, and send everything to BigQuery for the long tail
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

gcloud monitoring policies list --format="table(displayName,enabled,conditions[0].displayName)\"''',
      'lang': 'bash',
     },
     {
      'name': 'Org policy, quotas and why the console says no',
      'body': 'Two different systems say no, and telling them apart saves hours. Org policy constraints are guardrails set at organisation or folder level: they can forbid public buckets, external IPs, service account keys or whole services, and they cannot be overridden by a project owner. Quotas are capacity limits, per project and per region: CPUs in asia-south1, load balancer backends, API requests per minute. A permission error means IAM; a constraint violation names the constraint; a quota error names the quota and the region. The reason this matters operationally is that a Terraform plan which works in one project fails in another with an error that looks like a bug, when the difference is a folder-level constraint or a regional quota nobody raised.',
      'code': r'''# the guardrails that stop the three classic leaks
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
gcloud services quota list --service=run.googleapis.com --consumer=projects/analytics-prod''',
      'lang': 'bash',
     },
     {
      'name': 'The database decision: Cloud SQL, Spanner, Firestore, Bigtable',
      'body': 'Four managed stores, and the choice is decided by the shape of the query rather than by preference. Cloud SQL is Postgres or MySQL with a regional failover replica: one writer, vertical scaling, familiar SQL, and the right default for an application that already has a schema and joins. Spanner is globally consistent, horizontally scalable SQL with a cost that follows provisioned capacity, and it earns its place when a single region cannot hold the write volume or when a global read-your-writes guarantee is a product requirement. Firestore is a document store with realtime listeners and offline sync, which is a mobile and web client database rather than a server one. Bigtable is a wide-column store for very high write throughput and range scans over one key, which is telemetry, time series and event history, not an application database. The expensive mistake is choosing Spanner for an application that would have been fine on Cloud SQL, or Bigtable for something that needs a join.',
      'code': r'''# the decision, as the four questions that actually separate them
# 1. do you need joins and a schema you already have?
gcloud sql instances create orders-pg \
  --database-version=POSTGRES_16 --tier=db-custom-4-15360 \
  --region=asia-south1 --availability-type=REGIONAL \
  --backup --backup-start-time=02:00

# 2. do you need globally consistent writes above one region's capacity?
gcloud spanner instances create orders-global \
  --config=nam-eur-asia1 --nodes=3 --description="orders, global"

# 3. is the data a document tree that a client syncs offline?
gcloud firestore databases create --location=asia-south1 --type=firestore-native

# 4. is it append-heavy with range scans over one key (telemetry, events)?
gcloud bigtable instances create events \
  --cluster=events-1 --cluster-zone=asia-south1-a \
  --cluster-num-nodes=3 --instance-type=PRODUCTION

# the mistake that costs most: Spanner for a workload Cloud SQL would have served,
# or Bigtable for data that needs a join.''',
      'lang': 'bash',
     },
     {
      'name': 'Dataflow: batch and streaming with the same code',
      'body': 'Dataflow runs Apache Beam pipelines, and the reason to know it rather than only BigQuery is that it is the same code for a batch job and a streaming job: you write a pipeline over a bounded or unbounded source, and the runner decides how to execute it. The properties that matter in practice. It autoscales workers on a streaming job, which is why a pipeline that reads Pub/Sub can absorb a spike without a capacity plan. It gives exactly-once semantics into BigQuery through its sink, which is the guarantee people actually want when the alternative is deduplicating by hand. And it handles windowing, watermarks and late data as first-class, which is the part that is hard to write yourself. What it costs is a programming model to learn, a job that has its own lifecycle and its own monitoring, and the temptation to put business logic in a pipeline that nobody can test. Keep the transforms in plain functions and the pipeline as the wiring.',
      'code': '''import apache_beam as beam
from apache_beam.options.pipeline_options import PipelineOptions

class ParseOrder(beam.DoFn):
    def process(self, element):
        import json
        row = json.loads(element.decode("utf-8"))
        yield {"order_id": row["order_id"], "amount": row["amount"], "event_ts": row["event_ts"]}

def run() -> None:
    options = PipelineOptions(
        runner="DataflowRunner",
        project="shop-prod",
        region="asia-south1",
        temp_location="gs://shop-prod-dataflow/tmp",
        streaming=True,
    )
    with beam.Pipeline(options=options) as p:
        (p
         | "read" >> beam.io.ReadFromPubSub(topic="projects/shop-prod/topics/orders")
         | "parse" >> beam.ParDo(ParseOrder())
         | "window" >> beam.WindowInto(beam.window.FixedWindows(60))
         | "to bq" >> beam.io.WriteToBigQuery(
               "shop-prod:analytics.orders",
               write_disposition=beam.io.BigQueryDisposition.WRITE_APPEND,
               create_disposition=beam.io.BigQueryDisposition.CREATE_NEVER))

if __name__ == "__main__":
    run()

# the same pipeline with a bounded source is a batch job: only the source changes.
# keep the transforms as plain functions so they can be unit tested without a runner.''',
      'lang': 'python',
     },
     {
      'name': 'Cloud Build and Artifact Registry: the pipeline and the artifact store',
      'body': "Cloud Build runs the steps and Artifact Registry holds what they produce, and keeping the two roles separate is what makes a deploy repeatable. Cloud Build takes a YAML or JSON config, runs each step in a container, and can be triggered by a push, a tag or a schedule; its service account is the identity the build runs as, which is the thing to review, because a build that can write to production is a build that can deploy anything. Artifact Registry stores container images and language packages with a region and a repository per environment, and it is what the runtime pulls from. Two practices. Tag images with the commit, never with `latest`, because a rollback needs an immutable reference and `latest` is a moving one. And keep the build's identity narrow: push to the registry and nothing else, with the deploy done by a separate step with a separate account.",
      'code': r'''# cloudbuild.yaml: build, push, deploy, each with the identity it needs
steps:
  - id: build
    name: gcr.io/cloud-builders/docker
    args: ["build", "-t", "asia-south1-docker.pkg.dev/$PROJECT_ID/app/orders:$SHORT_SHA", "."]

  - id: push
    name: gcr.io/cloud-builders/docker
    args: ["push", "asia-south1-docker.pkg.dev/$PROJECT_ID/app/orders:$SHORT_SHA"]

  - id: deploy
    name: gcr.io/google.com/cloudsdktool/cloud-sdk
    entrypoint: gcloud
    args:
      - run
      - deploy
      - orders
      - --image=asia-south1-docker.pkg.dev/$PROJECT_ID/app/orders:$SHORT_SHA
      - --region=asia-south1
      - --no-allow-unauthenticated

images:
  - asia-south1-docker.pkg.dev/$PROJECT_ID/app/orders:$SHORT_SHA

options:
  logging: CLOUD_LOGGING_ONLY

# the tag is the commit, never latest: a rollback needs an immutable reference.
# and the build service account should be able to push, not to deploy:
#   gcloud projects add-iam-policy-binding shop-prod \
#     --member=serviceAccount:build@shop-prod.iam.gserviceaccount.com \
#     --role=roles/artifactregistry.writer''',
      'lang': 'yaml',
     },
     {
      'name': 'Secrets, keys and identity-aware access',
      'body': 'Three services cover the security layer that every application ends up needing. Secret Manager holds credentials and version them, so a rotation is a new version and the running service reads the latest; the alternative, a value in an environment variable baked into an image, is a secret in a registry. Cloud KMS holds keys and performs the encrypt and decrypt, so the plaintext never lives in the application, and a key ring per environment is the minimum. Identity-Aware Proxy puts an authenticated gate in front of an internal app, so a service that should only be reachable by employees does not need a VPN. The common thread is that the identity does the authorising: a service account with a narrow role, a workload identity binding for GKE, and no long-lived JSON keys anywhere. The check worth running on any GCP project is the list of service account keys, because a key file is a credential that outlives the person who downloaded it.',
      'code': r'''# a secret with versions, read by the runtime rather than baked into an image
gcloud secrets create payments-api-key --replication-policy=automatic
printf '%s' "$PAYMENTS_KEY" | gcloud secrets versions add payments-api-key --data-file=-

# the service account can read the secret and nothing else
gcloud secrets add-iam-policy-binding payments-api-key \
  --member=serviceAccount:orders@shop-prod.iam.gserviceaccount.com \
  --role=roles/secretmanager.secretAccessor

# a key ring per environment, and the application never sees the key material
gcloud kms keyrings create shop-prod --location=asia-south1
gcloud kms keys create orders-pii --keyring=shop-prod --location=asia-south1 --purpose=encryption

# an internal app behind an identity gate instead of a VPN
gcloud compute backend-services update admin-ui --global --iap=enabled

# and the audit that matters: service account keys are credentials that outlive people
gcloud iam service-accounts keys list \
  --iam-account=orders@shop-prod.iam.gserviceaccount.com \
  --managed-by=user''',
      'lang': 'bash',
     },
     {
      'name': 'Hybrid connectivity: Interconnect, VPN and the shared VPC',
      'body': "A workload that has to reach an on-premise database needs a network path, and GCP offers three with very different properties. A Cloud VPN is an IPsec tunnel over the internet: cheap, quick to set up, and its throughput and latency are whatever the internet gives you, which is fine for a control-plane link and wrong for a bulk data path. Dedicated Interconnect is a physical connection at a colocation facility: predictable latency, high throughput, and a lead time measured in weeks or months. Partner Interconnect is the middle: a provider gives you the connection, so you avoid the colocation but keep a predictable path. On top of the path, a Shared VPC lets several projects use one host project's network, which is how an organisation gets centralised routing and firewall rules without every team building its own VPC. The decision is a bandwidth and latency question first, and a procurement question second, so it is worth sizing the traffic before ordering a circuit.",
      'code': r'''# the cheap path first: a VPN for a control-plane link, sized honestly
gcloud compute vpn-gateways create onprem-gw \
  --network=shared-vpc --region=asia-south1
gcloud compute vpn-tunnels create to-onprem \
  --peer-address=203.0.113.10 --shared-secret="$PSK" \
  --vpn-gateway=onprem-gw --region=asia-south1 \
  --router=shared-router --ike-version=2

# the predictable path: a partner interconnect, when the traffic justifies it
gcloud compute interconnects attachments partner create onprem-attach \
  --region=asia-south1 --router=shared-router \
  --edge-availability-domain=availability-domain-1

# and the shared VPC that lets teams use the host project's network and firewalls
gcloud compute shared-vpc associated-projects add orders-prod \
  --host-project=net-host-prod

# the sizing question, before ordering a circuit:
#   peak replication rate (MB/s) * 8 = Mbit/s, then double it for headroom.
# a VPN that carries 40 Mbit/s of replication is a latency incident waiting to happen.''',
      'lang': 'bash',
     },
     {
      'name': 'Multi-region and disaster recovery: what the bill buys',
      'body': 'GCP makes multi-region look like a checkbox, and the cost of that checkbox is the interesting part. Three levels are worth naming. A regional deployment survives a zone failure and nothing more. A multi-region deployment with a global load balancer and replicated data survives a region failure, at the cost of cross-region replication traffic and a data model that has to accept asynchronous copies or a globally consistent store like Spanner. And a warm standby in a second region is the middle: infrastructure running at low capacity, data replicated, and a runbook that promotes it, which is cheaper than active-active and slower to recover. The questions that decide it: what is the recovery time objective, what is the recovery point objective, and what does an hour of that region being down cost. Anything that has never been failed over is a design rather than a capability, so the DR plan includes a scheduled test that actually promotes the standby.',
      'code': r'''# the three levels, with the trade written next to each
# 1. regional: survives a zone. RTO minutes, RPO zero with a regional database.
gcloud sql instances create orders-pg \
  --region=asia-south1 --availability-type=REGIONAL

# 2. warm standby: a second region at low capacity, data replicated, promote by runbook
gcloud sql instances create orders-pg-dr \
  --region=asia-south2 --availability-type=ZONAL \
  --master-instance-name=orders-pg          # a cross-region replica, promoted on failover

# 3. active-active: a global load balancer, replicated data, conflict rules
gcloud compute backend-services create orders-backend \
  --global --load-balancing-scheme=EXTERNAL_MANAGED

# the numbers to write down before choosing:
#   RTO  = how long until traffic is served elsewhere (test it, do not estimate)
#   RPO  = how much data can be lost (this is the replication lag, measured)
#   cost = 2x infrastructure + cross-region egress, against one hour of regional outage
#
# and a DR plan that has never been executed is a document, not a capability.''',
      'lang': 'bash',
     },
    ],
    'worked': [
     {
      'title': 'A Cloud Run service that scales to zero without a slow first request',
      'problem': 'An internal API on Cloud Run is idle most of the day, which is why it is on Cloud Run, and every morning the first users see four to six seconds of latency. Nobody is sure whether that is the container start, the database connection, or the framework booting.',
      'steps': [
       {
        'text': "Measure the cold start properly before changing anything: separate the platform's start latency from your application's boot time using the container's own timestamps.",
        'code': r'''gcloud logging read 'resource.type="cloud_run_revision" AND resource.labels.service_name="orders-api"' \
 --limit=50 --format="value(timestamp,textPayload)" | grep -i "started in\|listening"
# 2026-12-28T03:00:04Z  server listening on 8080 after 3120 ms''',
        'lang': 'bash',
       },
       {
        'text': 'Move the slow part out of the request path: open the database pool during startup, not on the first request, and set a minimum instance so the platform keeps one warm.',
        'code': r'''gcloud run deploy orders-api --image=asia-south1-docker.pkg.dev/analytics-prod/apps/orders-api:v43 \
 --region=asia-south1 --min-instances=1 --concurrency=80 --cpu-boost \
 --set-env-vars=ENV=prod,POOL_MIN=2,POOL_MAX=8''',
        'lang': 'bash',
       },
       {
        'text': 'Check the concurrency setting against what the service actually does. A service that holds a database connection per request wants a lower concurrency than the default 80.',
        'code': '''# concurrency x max-instances x pool size must fit the database
# 80 x 20 x 8 = 12,800 connections: far too many
gcloud run services update orders-api --region=asia-south1 --concurrency=20 --max-instances=20
# 20 x 20 x 8 = 3,200, still too many: pool of 2 and a proxy or Cloud SQL connector''',
        'lang': 'bash',
       },
       {
        'text': 'Verify with the metric a user experiences, at p99, over a morning, not with a single curl.',
        'code': r'''gcloud monitoring time-series list \
 --filter='metric.type="run.googleapis.com/request_latencies" AND resource.labels.service_name="orders-api"' \
 --interval-start-time=$(date -u -d '2 hours ago' +%Y-%m-%dT%H:%M:%SZ) \
 --format="table(points[0].value.distributionValue.mean,points[0].interval.endTime)\"''',
        'lang': 'bash',
       },
      ],
      'final': 'A measured cold-start number, a minimum instance sized to the traffic pattern, and a concurrency that matches the connection budget. Morning p99 drops from six seconds to under 400 ms, and the cost is one always-on instance.',
     },
     {
      'title': 'A Pub/Sub consumer that loses nothing and duplicates nothing it cannot handle',
      'problem': 'An order-events consumer writes rows to a database. During a deploy, messages are redelivered and orders are processed twice. During a slow database day, messages are redelivered because the ack deadline expires, and the same order is processed three times.',
      'steps': [
       {
        'text': 'Make the write idempotent first. Every other fix is a mitigation; an idempotent consumer is the actual answer.',
        'code': '''create table processed_events (
  message_id text primary key,
  order_id   bigint not null,
  processed_at timestamptz not null default now()
);
insert into processed_events (message_id, order_id) values (:id, :order)
on conflict (message_id) do nothing;   -- 0 rows means already done''',
        'lang': 'sql',
       },
       {
        'text': 'Set the ack deadline above your p99 processing time, and extend it for the slow tail rather than hoping.',
        'code': '''gcloud pubsub subscriptions update orders-worker-sub --ack-deadline=120
# in the client: extend when a message takes longer than half the deadline
# subscriber.modify_ack_deadline(ack_ids=[ack_id], ack_deadline_seconds=120)''',
        'lang': 'bash',
       },
       {
        'text': 'Add a dead-letter topic with a bounded number of attempts, so a poison message stops cycling and becomes visible.',
        'code': r'''gcloud pubsub subscriptions update orders-worker-sub \
 --dead-letter-topic=orders-dlq --max-delivery-attempts=5
gcloud pubsub subscriptions create orders-dlq-sub --topic=orders-dlq
# alarm on orders-dlq having any messages at all''',
        'lang': 'bash',
       },
       {
        'text': 'Use ordering keys for anything that must be processed in sequence per order, and accept that ordering is per key, not global.',
        'code': r'''gcloud pubsub topics publish orders-events \
 --message='{"order_id":4471,"event":"shipped"}' --ordering-key=4471
# enable message ordering on the subscription, and publish from one client per key''',
        'lang': 'bash',
       },
      ],
      'final': 'A consumer that can be killed at any point and restarted without duplicating work, a dead-letter queue with an alarm, and an ack deadline chosen from measured latency. The deploy that used to double-process 40 orders now double-processes none.',
     },
     {
      'title': 'The BigQuery query that cost 400 dollars',
      'problem': 'A dashboard query scanned 3 TB every time someone opened it, four times an hour. Nobody noticed until the monthly bill. The table was 40 GB of data and 3 TB of history, and the query had no partition filter.',
      'steps': [
       {
        'text': 'Find the query and its byte count from the jobs history rather than from memory.',
        'code': """bq query --use_legacy_sql=false '
 select job_id, user_email, total_bytes_processed/1e9 as gb, query
 from `region-asia-south1`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
 where creation_time > timestamp_sub(current_timestamp(), interval 7 day)
 order by total_bytes_processed desc limit 5'""",
        'lang': 'bash',
       },
       {
        'text': 'Dry-run the fixed query and compare the bytes, before deploying anything.',
        'code': '''bq query --dry_run --use_legacy_sql=false '
 select date, sum(amount) from `analytics-prod.orders.fact_orders`
 where date = current_date("Asia/Kolkata") - 1 group by date'
# Query successfully validated. Estimating 180 MB of data will be processed.''',
        'lang': 'bash',
       },
       {
        'text': 'Make the table impossible to scan whole: partition on the date, cluster on the filter columns, and require a partition filter.',
        'code': r'''bq mk --table --time_partitioning_field=date \
 --require_partition_filter=true --clustering_fields=channel,customer_id \
 analytics-prod:orders.fact_orders_v2 date:DATE,channel:STRING,customer_id:INT64,amount:NUMERIC''',
        'lang': 'bash',
       },
       {
        'text': 'Put a materialised view in front of the dashboard so the repeated query is computed once, and cap the damage with a custom quota.',
        'code': '''bq query --use_legacy_sql=false '
 create materialized view `analytics-prod.orders.mv_daily_revenue`
 partition by date cluster by channel as
 select date, channel, sum(amount) as revenue
 from `analytics-prod.orders.fact_orders_v2` group by date, channel'
bq update --max_bytes_billed=1099511627776 analytics-prod:orders.mv_daily_revenue''',
        'lang': 'bash',
       },
      ],
      'final': "The same dashboard reading 180 MB instead of 3 TB, a table that refuses a query without a date filter, and a per-query byte cap so a mistake costs a gigabyte rather than a month's budget.",
     },
     {
      'title': 'The permission denied that was actually an org policy',
      'problem': 'A Terraform apply fails creating a bucket with a public read policy. The service account has Storage Admin on the project. The error says permission denied, and the team spends an afternoon re-granting roles that were never the problem.',
      'steps': [
       {
        'text': 'Read the error properly: a constraint violation names the constraint, a permission error names the permission. They are different systems.',
        'code': '''# Error 412: storage.publicAccessPrevention violated for bucket orders-media-prod
# vs Error 403: caller does not have storage.buckets.create''',
        'lang': 'bash',
       },
       {
        'text': 'Ask the hierarchy what constraints apply to this project, including inherited ones.',
        'code': r'''gcloud resource-manager org-policies list --project=analytics-prod \
 --format="table(constraint,listPolicy.allValues,booleanPolicy.enforced)\"''',
        'lang': 'bash',
       },
       {
        'text': 'Change the design rather than the guardrail: private objects plus signed URLs, which is what the constraint was protecting you from.',
        'code': r'''gcloud storage buckets add-iam-policy-binding gs://orders-media-prod \
 --member="serviceAccount:cdn@analytics-prod.iam.gserviceaccount.com" \
 --role="roles/storage.objectViewer"
# serve through signed URLs or a load balancer with a backend bucket, never allUsers''',
        'lang': 'bash',
       },
       {
        'text': 'Prove the fix without weakening the policy, and write the constraint into the Terraform so the next person does not repeat the afternoon.',
        'code': r'''gcloud storage buckets describe gs://orders-media-prod \
 --format="value(iamConfiguration.publicAccessPrevention,iamConfiguration.uniformBucketLevelAccess.enabled)\"''',
        'lang': 'bash',
       },
      ],
      'final': 'A private bucket, a signed-URL path that works, and a note in the module that public access is blocked at the organisation level on purpose. The next apply takes two minutes instead of an afternoon.',
     },
    ],
    'mistakes': [
     {
      'title': 'Granting Editor because it was faster',
      'wrong': r'''gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/editor\"''',
      'right': r'''gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/run.developer"
gcloud projects add-iam-policy-binding analytics-prod \
 --member="user:dev@example.com" --role="roles/logging.viewer"
# and for the one task that needs more, a time-bound grant on the resource
gcloud storage buckets add-iam-policy-binding gs://orders-media-prod \
 --member="user:dev@example.com" --role="roles/storage.objectAdmin\"''',
      'why': 'Editor can create public buckets, open firewall rules and generate service account keys, so a compromised laptop becomes a compromised project. Predefined roles are narrow enough to be safe and still convenient; the extra two minutes per person is the cheapest security control in GCP.',
     },
     {
      'title': 'Downloading a service account key for CI',
      'wrong': r'''gcloud iam service-accounts keys create key.json \
 --iam-account=deployer@analytics-prod.iam.gserviceaccount.com
# key.json committed to the repo, or pasted into a CI secret, valid forever''',
      'right': r'''gcloud iam workload-identity-pools create github --location=global
gcloud iam workload-identity-pools providers create-oidc gh \
 --location=global --workload-identity-pool=github \
 --issuer-uri="https://token.actions.githubusercontent.com" \
 --attribute-mapping="google.subject=assertion.sub"
# the workflow exchanges its OIDC token for a short-lived credential, nothing to leak''',
      'why': 'A key is a password that never expires and is rarely rotated, and it is the most common cause of a cloud breach in small teams. Workload Identity Federation removes the secret entirely: the CI job proves who it is with a token GitHub signed, and Google issues credentials that expire in an hour.',
     },
     {
      'title': 'Making a bucket public to serve a website',
      'wrong': '''gsutil iam ch allUsers:objectViewer gs://orders-media-prod
# every object in the bucket is now readable by anyone who guesses the name''',
      'right': r'''gcloud storage buckets create gs://orders-media-prod --uniform-bucket-level-access \
 --public-access-prevention
gcloud storage sign-url gs://orders-media-prod/site/hero.jpg --duration=15m --private-key-file=key.json
# or a backend bucket behind the HTTPS load balancer with Cloud CDN''',
      'why': 'allUsers is not a permission for a website, it is a permission for the internet, and it applies to every object including the ones you add later. Signed URLs and a CDN give the same result with a per-object, per-user expiry and a cache in front.',
     },
     {
      'title': 'Assuming a bigger machine fixes a slow Cloud Run service',
      'wrong': '''gcloud run services update orders-api --region=asia-south1 --cpu=4 --memory=2Gi
# same latency, four times the bill''',
      'right': r'''gcloud run services update orders-api --region=asia-south1 \
 --concurrency=20 --min-instances=1 --cpu-boost --cpu=1 --memory=512Mi
# then look at the actual p99 and the dependency latency, not the container size''',
      'why': 'Cloud Run scales by instances and concurrency, and a request that waits on a database does not get faster with more CPU. The settings that change latency are concurrency, minimum instances and where the time actually goes. Adding CPU is the most expensive way to change nothing.',
     },
     {
      'title': 'Deploying to the wrong project because the name looked right',
      'wrong': '''gcloud run deploy orders-api --source=.
# deployed to whatever project the current config pointed at''',
      'right': '''gcloud config set project analytics-prod
gcloud run deploy orders-api --source=. --region=asia-south1
# and in CI, an explicit --project on every command, never an inherited default
gcloud run deploy orders-api --source=. --project=analytics-prod --region=asia-south1''',
      'why': 'Project ids are unique and display names are not, and a config left over from a debugging session points wherever the last person left it. In CI there is no config at all, so an omitted --project is either an error or a deployment to a default project nobody intended.',
     },
    ],
    'interview': [
     {
      'q': 'Explain the GCP resource hierarchy and how an IAM policy at the folder level affects a project.',
      'a': 'Organisation, folders, projects, resources. A policy bound at the folder grants its role to every principal listed, on every project and resource below it, and the effective permission set at a resource is the union of allows from every ancestor minus any deny policy. So a role granted on a folder cannot be removed by a project owner, only overridden by a deny, and that is exactly why folders are the right place for team-wide access and the wrong place for experiments.',
     },
     {
      'q': 'When would you choose Cloud Run over GKE, and when is that the wrong call?',
      'a': 'Cloud Run when the workload is stateless HTTP, traffic is bursty and you want scale to zero and no node management. It is the wrong call when you need a daemon on every node, a stateful workload, GPUs with specific drivers, custom networking or a long-lived background process, because Cloud Run freezes CPU outside request handling unless you pay for it always-on. GKE Autopilot is the middle ground: pods and controllers, without node pools to patch.',
     },
     {
      'q': 'How does a global VPC change the way you design a multi-region service?',
      'a': "Subnets are regional but the network is global, so instances in Mumbai and Frankfurt share private address space and route to each other without peering or a VPN, and firewall rules are written once against the network. The design consequence is that you separate the network from the regions: one VPC, one address plan, subnets per region, and routing decisions made by the load balancer's anycast IP rather than by DNS tricks. The risk is that a single global VPC is a single blast radius for firewall mistakes.",
     },
     {
      'q': 'A Cloud Run service is fast in testing and slow in production. What do you check?',
      'a': 'Cold starts first: minimum instances, container image size, and whether the app opens connections at startup or per request. Then concurrency and the connection budget: 80 concurrent requests per instance against a database pool of 8 means queueing inside the instance. Then CPU allocation, because background work after the response is frozen. And finally the dependency: a service that waits on a slow API is slow regardless of its own configuration.',
     },
     {
      'q': 'How do you make a Pub/Sub consumer exactly-once in practice?',
      'a': 'You cannot make delivery exactly-once end to end, so you make the effect idempotent. Store a message id with a unique constraint and ignore the duplicate insert; make every downstream write keyed by a business id that can be applied twice. Pub/Sub offers exactly-once delivery for pull subscriptions within a region, which removes duplicates in the happy path, but a crash between processing and acking still needs idempotency, and a push subscription does not get the guarantee at all.',
     },
     {
      'q': 'Walk me through why a BigQuery query costs what it costs, and how you would cut it by 90 percent.',
      'a': 'On-demand pricing bills bytes scanned, and a columnar store only reads the columns you select, so SELECT * plus no partition filter is the expensive shape. Cut it by selecting only needed columns, filtering on the partition column so the engine skips partitions, clustering on the columns you filter by so it skips blocks inside a partition, and pre-aggregating into a materialised view for repeated dashboard queries. Then set a maximum bytes billed so a mistake fails instead of billing.',
     },
     {
      'q': 'How do you give a data team their own environment without giving them production access?',
      'a': 'A folder for the data team, a project per environment inside it, and roles granted on the folder for the team group rather than per person. Production data reaches them through a dataset they can read but not write, or through an export, never through a role on the production project. Org policy constraints on the folder stop public buckets and service account keys, and a budget alert on the project catches the runaway query before the invoice does.',
     },
     {
      'q': 'Design the deployment for a service that must survive the loss of a region.',
      'a': 'Cloud Run deployed to two or three regions behind a global external load balancer with one anycast IP, so the failure is absorbed by the load balancer rather than by DNS. The data layer decides the rest: Cloud SQL with a cross-region replica, or Spanner if you need synchronous consistency across regions, and a documented promotion with a measured RPO. Artifacts are in Artifact Registry replicated to both regions, and the deploy pipeline can build in either.',
     },
     {
      'q': 'A teammate says they have permission but get a 403. How do you find out what is going on?',
      'a': 'Use the policy troubleshooter with the exact permission and principal, which evaluates the effective policy including inherited grants and deny policies. Then check whether the API is enabled on the project, whether the resource is in a different project than they think, and whether an org policy constraint is the real blocker, since a constraint violation sometimes surfaces as a permission error in tooling. The order matters: permission, API enablement, constraint, quota.',
     },
     {
      'q': 'How do you keep GCP spend predictable for a startup with bursty traffic?',
      'a': 'Budgets and alerts per project, with the project as the cost boundary so a bill maps to an owner. Scale-to-zero services by default, with minimum instances only where latency demands it and a note saying why. Committed use discounts for the steady baseline, and BigQuery on-demand with per-query byte caps until the pattern is known, then a reservation if the usage is steady. And a monthly review of the top three cost lines, because a line item you cannot explain is the one that doubles.',
     },
     {
      'q': 'Cloud SQL, Spanner, Firestore or Bigtable: how do you choose?',
      'a': 'By the query shape. Cloud SQL for an existing schema with joins and one writer, and it is the default. Spanner when one region cannot hold the writes or you need a globally consistent read-your-writes guarantee. Firestore when the data is a document tree a client syncs, which makes it a client database. Bigtable for append-heavy data with range scans over one key, such as telemetry. Choosing Spanner for a workload Cloud SQL could serve is the expensive mistake.',
     },
     {
      'q': 'Why use Dataflow rather than a scheduled query in BigQuery?',
      'a': 'Because the same pipeline code runs as a batch job and as a streaming job, and the streaming path gets autoscaling, windowing with watermarks, and exactly-once writes into BigQuery. A scheduled query cannot do late data or a continuous stream. The cost is a programming model to learn and a job with its own lifecycle, so the transforms stay plain functions and the pipeline stays wiring.',
     },
     {
      'q': 'What belongs in Cloud Build and what belongs in Artifact Registry?',
      'a': "Cloud Build runs the steps; Artifact Registry holds the immutable output. Keeping them separate is what makes a rollback possible: the image is tagged with the commit, so the previous tag is a real reference. The build's service account should be able to push and nothing else, with a separate identity for the deploy step.",
     },
     {
      'q': 'How do you keep secrets out of an image?',
      'a': 'Secret Manager with versions, read by the runtime through a service account that has only secretAccessor on that one secret, so a rotation is a new version rather than a rebuild. Cloud KMS for anything the application has to encrypt itself. And no long-lived JSON keys: workload identity for GKE, and an audit of user-managed keys, because a key file outlives the person who downloaded it.',
     },
     {
      'q': 'VPN, Dedicated Interconnect or Partner Interconnect?',
      'a': 'It is a bandwidth and latency question. A VPN is cheap and quick and gives you internet-grade throughput, which suits a control-plane link. Dedicated Interconnect is a physical circuit with predictable latency and a lead time in weeks. Partner Interconnect is the middle. Size the traffic first, then order: a VPN carrying bulk replication is a latency incident waiting to happen.',
     },
     {
      'q': 'What does multi-region actually buy, and what does it cost?',
      'a': 'It survives the loss of a region, which a regional deployment does not. It costs cross-region replication traffic and either asynchronous copies with conflict rules or a globally consistent store. A warm standby is the middle: lower steady-state cost, slower recovery. The decision is RTO, RPO and the cost of an hour of regional downtime, and the plan is only real if it has been failed over in a test.',
     },
    ],
    'practice': [
     {
      'task': 'Build a project hierarchy: an organisation or a folder, two projects (staging and prod), and a group-based IAM grant at the folder that gives read access to both without granting anything in production.',
      'good': 'You can show the policy at the folder, the effective policy in each project, and the one permission the group has that you deliberately excluded from prod. You can also explain why granting at the project level instead would have created drift the next time a project is added.',
     },
     {
      'task': 'Deploy the same container to Cloud Run and to a Compute Engine VM, and measure the cold start and the monthly cost of each at zero traffic.',
      'good': 'Cloud Run bills near zero and pays a cold start; the VM bills the same whether anyone calls it or not and has no cold start. You can state the traffic level at which the VM becomes cheaper, with the numbers you measured rather than a rule of thumb.',
     },
     {
      'task': 'Build a Pub/Sub pipeline: publisher, consumer writing to BigQuery, dead-letter topic, and an alert when the backlog is over ten minutes old.',
      'good': 'You can kill the consumer mid-batch and show no data loss, publish a poison message and show it landing in the dead-letter topic, and show the alert firing on backlog age rather than on message count.',
     },
     {
      'task': 'Take a BigQuery table with 100 GB and cut a dashboard query from a full scan to under a gigabyte, with the dry-run numbers before and after.',
      'good': 'You have a partitioned and clustered table, a materialised view for the dashboard, a maximum bytes billed on the query, and a before/after table of bytes scanned and elapsed time. You can explain which of the three changes did most of the work.',
     },
    ],
    'next': [
     [
      'Google Cloud architecture framework',
      'https://cloud.google.com/architecture/framework',
     ],
     [
      'Resource hierarchy and IAM overview',
      'https://cloud.google.com/iam/docs/overview',
     ],
     [
      'VPC network overview',
      'https://cloud.google.com/vpc/docs/vpc',
     ],
     [
      'Cloud Run documentation',
      'https://cloud.google.com/run/docs',
     ],
     [
      'BigQuery best practices for controlling costs',
      'https://cloud.google.com/bigquery/docs/best-practices-costs',
     ],
     [
      'Pub/Sub documentation',
      'https://cloud.google.com/pubsub/docs',
     ],
    ],
}
