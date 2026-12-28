# -*- coding: utf-8 -*-
"""Deep page: Cloud Run."""

PAGE = {
 'title': 'Cloud Run',
 'standfirst': 'Cloud Run turns a container into a URL that scales to zero and bills per request. Two knobs decide almost everything about it: concurrency and the minimum number of instances.',
 'what': {
  'plain': 'Cloud Run runs your container on Google\'s infrastructure, gives it an HTTPS URL, and adds instances when requests arrive and removes them when they stop. You bring a container that listens on a port; it brings scaling, TLS, revisions and a bill that follows traffic rather than a VM that runs all month.',
  'picture': 'A FastAPI service serving 40 requests a minute sits at zero instances overnight. The first request at 08:00 starts an instance in about a second; by 09:30 there are four, each handling up to 80 concurrent requests. A deploy creates a new revision, 10 percent of traffic goes to it, and rolling back is one traffic change.',
  'aside': 'The two numbers people get wrong are concurrency, which defaults to 80 and is wrong for anything CPU-bound, and minimum instances, which is the difference between a cheap service and a slow one at 9am.',
 },
 'why': {
  'problem': 'The alternative is a VM or a Kubernetes cluster that runs all month whether or not anyone calls it, plus the TLS, load balancing and deploy scripts around it. For a service with spiky or modest traffic, that is a fixed bill and a pager for infrastructure you did not want to own.',
  'before': 'Before scale-to-zero, the smallest unit of deployment was a machine, so a side project paid for idle capacity and a startup paid for a cluster to run three services. Per-request container hosting changed the economics of small services, which is why so many internal tools now exist at all.',
  'aside': 'Scale to zero is a cost feature, not a performance feature. The moment latency matters more than the bill, you buy minimum instances and the service behaves like a small always-on deployment.',
 },
 'concepts': [
  {'name': 'A container, a port, a URL',
   'body': "Cloud Run runs a container image and gives it a URL, and the contract is small: listen on the port in the PORT environment variable, start within the startup window, answer HTTP, and exit cleanly on SIGTERM. Everything else is your choice of language and framework. The service scales to zero when there is no traffic and up when there is, which is the reason to use it and the reason some workloads do not fit. Three practical details decide whether a first deploy works. The image must be linux/amd64, because a build on an ARM laptop produces an image that fails at start with an exec format error. The container must not need a writable filesystem beyond /tmp, which is in memory and counts against the memory limit. And the port must be the one the platform passes, not a hard-coded 8080, since a container that ignores PORT passes its health check locally and fails in the cloud.",
   'code': r'''# Dockerfile: small, amd64, listens on the port the platform provides
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PORT=8080
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT}"]

# main.py: read PORT, expose a health endpoint, and shut down cleanly
import signal
from fastapi import FastAPI

app = FastAPI()

@app.get("/healthz")
def healthz():
    return {"ok": True}

@app.post("/charge")
def charge(order_id: str, amount_minor: int):
    return {"order_id": order_id, "charged": amount_minor}

def _shutdown(*_):
    raise SystemExit(0)          # finish in-flight work before the instance goes away

signal.signal(signal.SIGTERM, _shutdown)

# deploy, then read the URL it prints
# gcloud run deploy orders --source . --region asia-south1 --no-allow-unauthenticated''',
   'lang': 'python'},
  {'name': 'Concurrency: the knob that decides the bill',
   'body': "One instance can handle several requests at once, and concurrency is how many, which makes it the most consequential setting on the service. Set it high and a small number of instances serve a large load, which is cheap, and one slow request blocks the others sharing the instance, which is slow. Set it to one and every request gets its own instance, which is what a CPU-heavy or memory-heavy service needs and what a stateless web handler does not. The right number comes from measuring: a request that spends most of its time waiting on a database can share an instance with dozens of others, and a request that renders an image should not share it at all. The second setting is the container's CPU limit, since concurrency above one on a single-core instance means the requests time-slice and the latency of the last one in the queue is what your users see. Two settings, one decision: how much of a request is CPU.",
   'code': r'''# the two settings that decide both the bill and the latency tail
# gcloud run deploy orders \
#   --concurrency 40 \            # requests in flight per instance
#   --cpu 2 --memory 1Gi \        # CPU is what concurrency shares
#   --min-instances 1 --max-instances 50

# the measurement that picks the number, from the service's own request metrics
import time
from google.cloud import monitoring_v3

client = monitoring_v3.MetricServiceClient()
now = time.time()
series = client.list_time_series(request={
    "name": "projects/acme-prod",
    "filter": ('metric.type="run.googleapis.com/request_latencies" '
               'resource.type="cloud_run_revision"'),
    "interval": {"start_time": {"seconds": int(now - 3600)}, "end_time": {"seconds": int(now)}},
    "view": monitoring_v3.ListTimeSeriesRequest.TimeSeriesView.FULL,
})
for s in series:
    means = [round(p.value.distribution_value.mean / 1000, 1) for p in s.points[:5]]
    print(s.resource.labels.get("revision_name"), means, "ms")''',
   'lang': 'python'},
  {'name': 'Cold starts and minimum instances',
   'body': "A request that arrives with no instance running pays for starting one: pulling the image layers, starting the runtime, importing your modules, opening connection pools. That is a few hundred milliseconds for a small Go binary and several seconds for a Python service with heavy imports, and it happens again every time the service scales to zero. Three levers reduce it. A minimum instance count keeps one warm, which removes the cold start at the cost of paying for an idle container, and is the right trade for a user-facing service with a latency target. A smaller image and fewer imports at module level cut the time itself, which is worth doing before paying for warmth. And startup CPU boost gives the instance more CPU during startup, which shortens the worst part. The wrong fix is a health check that reports ready before the app can serve, since that turns a cold start into an error rather than a delay.",
   'code': r'''# the levers, in the order that pays for itself
# gcloud run deploy orders \
#   --min-instances 1 \                    # one warm instance: no cold start on the first request
#   --cpu-boost \                          # extra CPU during startup only
#   --timeout 30 --concurrency 40

# the app side: do not import the world at module scope
_client = None

def bq():
    """Built on first use, so a cold start that serves /healthz does not pay for it."""
    global _client
    if _client is None:
        from google.cloud import bigquery
        _client = bigquery.Client()
    return _client

def handler(request):
    if request.path == "/healthz":
        return ("ok", 200)                 # answers before any dependency is loaded
    return (str(bq().query("SELECT 1").result()), 200)''',
   'lang': 'python'},
  {'name': 'Revisions: immutable deploys and traffic splits',
   'body': "Every deploy creates a revision with its own image and configuration, and a revision never changes, which makes a rollback a traffic decision rather than a rebuild. That is the property worth using: deploy the new revision with no traffic, send it one percent, watch the errors and the latency, then move the rest. A canary and a rollback are the same command with a different percentage, and the previous revision is still there because nothing was overwritten. Two habits make this safe. Tag the revision with the commit, so the console and the logs name the code rather than a timestamp. And keep the configuration in the deploy command or a service definition file, since a revision created by editing the console is a revision nobody can reproduce, which is exactly what happens during an incident.",
   'code': r'''# deploy without traffic, then shift it in steps, then roll back the same way
# gcloud run deploy orders --image asia-south1-docker.pkg.dev/acme/run/orders:${GIT_SHA} \
#   --region asia-south1 --no-traffic --tag canary

# 1 percent to the canary, the rest on the previous revision
# gcloud run services update-traffic orders --region asia-south1 \
#   --to-tags canary=1 --to-revisions orders-00041-abc=99

# all of it, once the error rate and the p99 look right
# gcloud run services update-traffic orders --region asia-south1 --to-latest

# and a rollback is the same command pointing at the previous revision
# gcloud run services update-traffic orders --region asia-south1 \
#   --to-revisions orders-00040-xyz=100

# the check before promoting: errors on the tagged revision only
# gcloud logging read 'resource.type="cloud_run_revision"
#   resource.labels.revision_name="orders-00041-abc" severity>=ERROR' \
#   --limit 20 --format='value(textPayload)'
print("deploy with --no-traffic, watch the tagged revision, then shift")''',
   'lang': 'python'},
  {'name': 'Auth: public, authenticated, and service to service',
   'body': "A Cloud Run service is either public or it requires an IAM identity, and the default for a new service should be the second. A public service is protected by nothing but obscurity and whatever the application checks, which is fine for a marketing endpoint and wrong for anything that touches data. An authenticated service takes a Google-signed identity token in the Authorization header, and the caller needs the run.invoker role on the service, which is how service to service works without a shared secret: the calling service runs as a service account, asks the metadata server for a token, and sends it. Inside the application, the user's identity is a separate question, and the answer is to verify the token the frontend sends against your own issuer rather than trusting a header the client sets. The mistake that shows up in audits is a service marked public for a quick demo and left that way, so the deploy command should carry the flag explicitly rather than relying on a default.",
   'code': r'''# the caller: a service account token from the metadata server, no shared secret
import google.auth.transport.requests
import google.oauth2.id_token
import requests

def call_service(url: str, payload: dict) -> dict:
    token = google.oauth2.id_token.fetch_id_token(google.auth.transport.requests.Request(), url)
    r = requests.post(url, json=payload, timeout=10,
                      headers={"Authorization": f"Bearer {token}"})
    r.raise_for_status()
    return r.json()

# the callee: check the token, and check it was minted for this service
from fastapi import FastAPI, Header, HTTPException
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

app = FastAPI()
SERVICE_URL = "https://orders-abc123-as.a.run.app"

@app.post("/internal/charge")
def internal_charge(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "missing token")
    try:
        claims = id_token.verify_oauth2_token(authorization[7:], google_requests.Request(),
                                              audience=SERVICE_URL)
    except ValueError:
        raise HTTPException(401, "invalid token")
    return {"caller": claims["email"]}''',
   'lang': 'python'},
  {'name': 'Jobs: work that is not a request',
   'body': "An HTTP request is for something a user is waiting on, and a report, a backfill or a nightly scrape is not that. Cloud Run jobs run a container to completion with no request, no port and no request timeout, which makes them the right shape for batch work: the same image, the same configuration, a task count and a parallelism setting, and an exit code that says whether it worked. The pattern that uses both is a service that enqueues and a job that drains, triggered by Cloud Scheduler or by a queue. Two details matter. A job is at least once if the trigger retries, so the work inside must be idempotent or keyed. And a job that runs longer than its task timeout is killed without a warning in the application log, so the timeout belongs in the job definition and the progress belongs in a table rather than in memory.",
   'code': r'''# a job that drains a queue of invoices, with idempotent work per item
import os, sys
from google.cloud import firestore

db = firestore.Client()

def main() -> int:
    task_index = int(os.environ.get("CLOUD_RUN_TASK_INDEX", "0"))
    task_count = int(os.environ.get("CLOUD_RUN_TASK_COUNT", "1"))
    processed = 0

    for doc in db.collection("pending_invoices").limit(200).stream():
        inv = doc.to_dict()
        if inv.get("invoice_no", 0) % task_count != task_index:
            continue                        # this task owns a slice, so tasks do not collide
        if inv.get("status") == "sent":
            continue                        # idempotent: a retried job does not resend
        send_invoice(inv)
        doc.reference.update({"status": "sent"})
        processed += 1

    print(f"task {task_index} processed {processed}")
    return 0

if __name__ == "__main__":
    sys.exit(main())

# gcloud run jobs deploy invoice-sender --image .../invoice-sender:${GIT_SHA} \
#   --region asia-south1 --tasks 4 --parallelism 4 --max-retries 2 --task-timeout 900''',
   'lang': 'python'},
  {'name': 'Limits that decide the product',
   'body': "Cloud Run has hard limits and they decide whether it is the right product rather than how to configure it. A request has a maximum duration, so a long poll, a websocket that lives for an hour or a streaming download of a huge file is the wrong shape, and the answer is a job or a different service. Request and response sizes are capped, which rules out a service that proxies large uploads unless it uses signed URLs to storage instead. The container filesystem is in memory, so writing a temporary file counts against the memory limit and a large intermediate file kills the instance. There is no local state that survives, so a session in memory is a session lost on the next request. And the instance count has a ceiling, which is a real ceiling on throughput. Each of these has a workaround, and the workaround is usually a different product: jobs for batch, storage for files, a managed database for state.",
   'code': r'''# what fits, and what the workaround looks like when it does not
FITS = {
    "http_api": "yes: stateless, fast, concurrency above one",
    "batch_report": "jobs, not services",
    "long_websocket": "no: a request has a maximum duration, use a stateful host",
    "large_upload": "signed URL to Cloud Storage, then a small callback",
    "session_in_memory": "no: use a shared store, instances are disposable",
}

# the signed URL pattern for a large upload, so the service never proxies the bytes
from datetime import timedelta
from google.cloud import storage

def upload_url(bucket_name: str, key: str) -> str:
    blob = storage.Client().bucket(bucket_name).blob(key)
    return blob.generate_signed_url(version="v4", expiration=timedelta(minutes=15),
                                    method="PUT", content_type="application/octet-stream")

# the callback that records it, which is the only request the service sees
def record_upload(request):
    payload = request.get_json()
    db.collection("uploads").document(payload["key"]).set({"status": "received"})
    return ("ok", 200)''',
   'lang': 'python'},
  {'name': 'Configuration, secrets and the bill',
   'body': "Configuration is environment variables and mounted secrets, and the rule is simple: a secret goes in Secret Manager and is referenced, never pasted into the service's environment in the console, because the console value is visible to anyone with the viewer role and it does not rotate. A secret mounted as a volume is read from the filesystem and refreshed, while one passed as an environment variable is fixed for the life of the instance, which is the difference between a rotation that works and one that needs a redeploy. The bill has three parts: CPU and memory allocated per instance while it handles a request, the same allocation for an idle instance if you keep a minimum, and the requests themselves. Two levers dominate: concurrency, because more requests per instance means fewer instances, and the CPU allocation, because a service that spends its time waiting does not need a full core. Watch the idle cost of a minimum instance count, since one warm instance is cheap and twenty is a line item.",
   'code': r'''# a secret as a mounted volume, so rotation does not need a redeploy
# gcloud run deploy orders --region asia-south1 \
#   --set-secrets=/secrets/db-password=db-password:latest \
#   --set-env-vars=DB_HOST=10.0.0.5,DB_NAME=orders \
#   --min-instances 1 --concurrency 40 --cpu 1 --memory 512Mi

import os

def db_password() -> str:
    path = "/secrets/db-password"
    if os.path.exists(path):
        return open(path).read().strip()      # mounted secret: refreshed by the platform
    return os.environ["DB_PASSWORD"]          # local development only

# the cost model, which is the argument for tuning concurrency rather than adding instances
def monthly_cost(requests_per_month: int, avg_ms: int, concurrency: int,
                 cpu_price_hour: float = 0.000024, mem_gib_hours: float = 0.0000025,
                 min_instances: int = 0, memory_gib: float = 0.5) -> dict:
    instance_seconds = requests_per_month * (avg_ms / 1000) / max(1, concurrency)
    active_hours = instance_seconds / 3600
    idle_hours = min_instances * 730
    cost = (active_hours + idle_hours) * (cpu_price_hour * 1000 + memory_gib * mem_gib_hours * 1000)
    return {"active_instance_hours": round(active_hours, 1),
            "idle_instance_hours": idle_hours, "cost": round(cost, 2)}

print(monthly_cost(10_000_000, 40, concurrency=40))
print(monthly_cost(10_000_000, 40, concurrency=1))''',
   'lang': 'python'},
  {'name': 'Custom domains and TLS',
   'body': "A Cloud Run service comes with a generated URL, and a real product needs its own hostname, which is a mapping rather than a setting on the service. You add the domain mapping, and the platform issues a managed certificate and asks you to point a DNS record at it, a CNAME for a subdomain or an A and AAAA pair for the apex. The certificate is provisioned only after the DNS record resolves, so the order matters: map first, then DNS, then wait, and a mapping that sits in certificate provisioning for an hour is almost always a DNS record pointing somewhere else. Behind a load balancer the story changes, because the balancer owns the certificate and the service is a backend, which is the right shape when you need a shared IP, a WAF or several services under one domain. Two operational notes: an apex domain needs the record the platform specifies rather than a CNAME, and a stale DNS record from a previous provider keeps the certificate pending indefinitely.",
   'code': r'''# map the domain, then point DNS at it, then wait for the managed certificate
# gcloud beta run domain-mappings create --service orders --domain api.example.com \
#   --region asia-south1

# what the mapping needs you to create, and whether the certificate is ready
# gcloud beta run domain-mappings describe --domain api.example.com --region asia-south1 \
#   --format='value(status.resourceRecords)'
# gcloud beta run domain-mappings describe --domain api.example.com --region asia-south1 \
#   --format='value(status.conditions)'

# the DNS record, in the zone that owns example.com
import subprocess

subprocess.run(["gcloud", "dns", "record-sets", "create", "api.example.com.",
                "--zone=example-zone", "--type=CNAME", "--ttl=300",
                "--rrdatas=ghs.googlehosted.com."], check=True)

# verify from outside: the chain, the hostname and the expiry
print(subprocess.run(["curl", "-sSI", "https://api.example.com/healthz"],
                     capture_output=True, text=True).stdout.splitlines()[:5])
print(subprocess.run(["openssl", "s_client", "-connect", "api.example.com:443",
                      "-servername", "api.example.com", "-brief"],
                     input="", capture_output=True, text=True).stderr)''',
   'lang': 'python'},
  {'name': 'VPC connector and egress',
   'body': "By default a Cloud Run service reaches the internet and nothing on your private network, which is correct for a public API and wrong the moment it needs a database with a private address. A Serverless VPC Access connector puts the service on a subnet, so it can reach a private IP; the newer direct VPC egress does the same without a connector and is the one to prefer on a new service. Then the egress setting decides the routing: all traffic through the VPC, only private ranges through it, or none. Private ranges only is usually what you want, since it sends database traffic over the private network and leaves public API calls on the direct path, which is cheaper and lower latency. Two details cost hours. The connector's subnet needs a range large enough for the instances, and a busy service exhausts a small one. And the firewall rules on the target network have to allow the connector's range, which is a rule nobody remembers creating.",
   'code': r'''# direct VPC egress: private ranges over the VPC, everything else direct
# gcloud run deploy orders --region asia-south1 \
#   --network=default --subnet=run-egress --vpc-egress=private-ranges-only

# the firewall rule that has to exist, and the one that is usually missing
import subprocess, socket

subprocess.run(["gcloud", "compute", "firewall-rules", "create", "allow-run-to-db",
                "--network=default", "--direction=INGRESS", "--action=ALLOW",
                "--rules=tcp:5432", "--source-ranges=10.8.0.0/28",
                "--target-tags=postgres"], check=True)

# and the test from inside the service, which is the only proof that matters
def can_reach(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

print(can_reach("10.0.0.5", 5432))       # the private database
print(can_reach("api.stripe.com", 443))  # the public internet, still reachable''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'Deploy with a canary and a rollback you have practised',
   'problem': 'You ship a new version of an API several times a week. You want every deploy to be reversible in under a minute, and you want to see a bad version on 10 percent of traffic before it reaches everyone.',
   'steps': [
    {'text': 'Build and push an immutable image with a real tag, not latest, so a revision always points at known bytes.',
     'code': 'gcloud builds submit --tag asia-south1-docker.pkg.dev/acme/api:1.8 .'},
    {'text': 'Deploy the revision with no traffic and a tag, then smoke test the tagged URL directly.',
     'code': 'gcloud run deploy api --image asia-south1-docker.pkg.dev/acme/api:1.8 --no-traffic --tag canary\ncurl https://canary---api-abc123-as.a.run.app/healthz'},
    {'text': 'Move 10 percent of traffic and watch error rate and p95 for an hour.',
     'code': 'gcloud run services update-traffic api --to-revisions canary=10,LATEST=90'},
    {'text': 'Promote, and write the rollback as the same command in reverse so it is one line under pressure.',
     'code': 'gcloud run services update-traffic api --to-revisions canary=100\ngcloud run services update-traffic api --to-revisions canary=0,LATEST=100   # rollback'},
    {'text': 'Practise the rollback on a deliberately broken revision and time it.',
     'code': '# 41 seconds from decision to all traffic on the previous revision'}],
   'final': 'Deploys you can watch and reverse, with a rollback that is a traffic command rather than a rebuild, and a number for how long it takes.'},
  {'title': 'Choosing between scale-to-zero and one warm instance',
   'problem': 'An internal dashboard API gets 30 requests a minute during office hours and none at night. Cold starts are about 1.4 seconds and users complain about the first click of the day.',
   'steps': [
    {'text': 'Measure the cold start and the p95 with min-instances 0, at the traffic the service actually gets.',
     'code': '# cold start 1.4s; warm p95 90ms; 30 req/min -> ~2 instances at peak'},
    {'text': 'Price the two options in instance-hours, not in feelings about latency.',
     'code': '# min-instances 0: ~1,600 instance-hours a month from traffic alone\n# min-instances 1: +730 instance-hours, about 45% more, and no cold start'},
    {'text': 'Try the cheap fixes before paying: a smaller image and lazy imports often cut a cold start in half.',
     'code': '# 1.4s -> 0.6s after moving pandas into the one endpoint that uses it'},
    {'text': 'Decide with the number in front of you, and schedule the floor if the service only matters in office hours.',
     'code': '# min-instances 1 during 08:00-20:00 via a scheduled update; 0 at night'}],
   'final': 'A decision with the extra cost and the latency saved written down, and a smaller image that made the cheaper option viable.'},
  {'title': 'Moving a long job off HTTP',
   'problem': 'A nightly report runs inside an HTTP handler and takes 25 minutes. It works most nights and fails with a 504 on the big nights, after the request timeout, with no way to know how far it got.',
   'steps': [
    {'text': 'Separate the trigger from the work: the request becomes a small call that starts a job.',
     'code': 'gcloud run jobs execute nightly-report --region asia-south1 --async'},
    {'text': 'Make the job idempotent and resumable, with the input range and the output prefix as arguments.',
     'code': 'python report.py --month 2026-12 --out gs://acme-reports/2026-12/   # safe to re-run'},
    {'text': 'Set tasks and parallelism for the part that can be split, and retries for the part that cannot.',
     'code': 'gcloud run jobs update nightly-report --tasks 8 --parallelism 4 --max-retries 2 --task-timeout 3600'},
    {'text': 'Schedule it and alert on the job execution status rather than on a log line.',
     'code': '# Cloud Scheduler -> jobs API; alert when execution status != succeeded'},
    {'text': 'Compare the runtime and the failure modes with the HTTP version.',
     'code': '# HTTP: 25 min, 504 on the 1st of the month, unknown progress\n# job: 9 min with 4 tasks, retried automatically, status visible'}],
   'final': 'A job with a status, a retry policy and a runtime short enough to finish, instead of a request that is not really a request.'},
 ],
 'mistakes': [
  {'title': 'Leaving concurrency at the default on a CPU-heavy service',
   'wrong': 'gcloud run deploy api --cpu 1        # concurrency defaults to 80',
   'right': 'gcloud run deploy api --cpu 2 --concurrency 8',
   'why': 'Concurrency 80 assumes each request mostly waits on something else. A handler that uses CPU for 100ms will have 80 requests fighting for one core, so tail latency climbs while the autoscaler sees busy instances and does nothing useful. You find it as p99 latency far above p50 with low CPU utilisation per instance, and as timeouts under modest load. Set concurrency from the CPU cost of one request, and raise it only for handlers that are waiting.'},
  {'title': 'Putting secrets in environment variables',
   'wrong': 'gcloud run deploy api --set-env-vars "STRIPE_KEY=sk_live_..."',
   'right': '--set-secrets "STRIPE_KEY=stripe-key:latest" with Secret Manager',
   'why': 'An environment variable is visible in the console, in the revision description, in any config dump and in crash reports. You find it in a screenshot of a deploy command in a support ticket, or when someone with read access to the project can see production credentials. Use Secret Manager, reference it with --set-secrets, and grant the runtime service account access to that secret only.'},
  {'title': 'Making an internal service public',
   'wrong': 'gcloud run deploy internal-api --allow-unauthenticated',
   'right': '--no-allow-unauthenticated plus roles/run.invoker for the calling service account',
   'why': 'A public Cloud Run URL is a public API, and "nobody knows the URL" is not a control. You find it when a scanner finds the endpoint, or when a cost alert fires because something is calling it in a loop. Internal services should require an identity, with the invoker role granted to the specific service accounts that call them, and the caller sending an ID token for the audience.'},
  {'title': 'Running a long job inside an HTTP request',
   'wrong': 'a request handler that takes 20 minutes and reports progress in logs',
   'right': 'a Cloud Run job, triggered by a small request or a scheduler',
   'why': 'Requests have a timeout, clients retry, and a retried request restarts the work from zero with no record of what completed. You find it as 504s on the biggest nights, duplicate rows in an output table, and no way to answer "did it finish". If the work has a start and an end and nobody is waiting, it is a job: it gets a status, retries with a policy, and a runtime measured in hours rather than seconds.'},
 ],
 'interview': [
  {'q': 'What is Cloud Run, in one sentence?',
   'a': 'A managed runtime for containers that gives each service an HTTPS URL and scales instances from zero to your maximum based on incoming requests, billing for the instance time the requests use.'},
  {'q': 'What does concurrency change?',
   'a': 'How many requests one instance handles at once. It trades memory and CPU per instance against the number of instances. High concurrency suits I/O-bound handlers; CPU-bound handlers need it low, or latency queues inside the instance while the autoscaler thinks everything is fine.'},
  {'q': 'How do you deal with cold starts?',
   'a': 'First shrink the image and defer heavy imports, which often halves the start time. Then use startup CPU boost. If the latency still matters, set minimum instances for the hours that matter, and accept the idle cost knowingly rather than by default.'},
  {'q': 'How does a rollback work?',
   'a': 'Revisions are immutable, so rolling back is a traffic change: send 100 percent to the previous revision. That is why I deploy with --no-traffic and a tag first, so the previous revision stays available and the rollback is one command rather than a rebuild.'},
  {'q': 'When is Cloud Run the wrong choice?',
   'a': 'When the workload needs a long-lived connection with local state, a GPU, a persistent disk, or a runtime longer than the request limits. Jobs cover the long-running batch case; GKE or a VM covers the stateful or GPU case.'},
  {'q': 'How do you secure an internal service?',
   'a': 'Disable unauthenticated access, grant roles/run.invoker to the specific service accounts that call it, and have callers mint a Google-signed ID token for the service URL as the audience. No shared API keys, and no public URL relied on for obscurity.'},
  {'q': 'Where do secrets go?',
   'a': 'Secret Manager, referenced with --set-secrets so the value is mounted at runtime rather than stored in the revision config. The runtime service account gets access to that one secret, and rotation is a new secret version rather than a redeploy of the image.'},
  {'q': 'How would you estimate the monthly bill?',
   'a': 'Instance-hours: requests per second times the average request duration divided by concurrency, plus minimum instances times the hours they run, priced per CPU and memory. Then I check the assumption that hurts most: if p95 duration is three times the mean, the bill follows p95, not the mean.'},
  {'q': 'A service is timing out under load but CPU shows 30 percent. What is happening?',
   'a': 'Either concurrency is too high for the CPU each request needs, so requests queue inside instances, or the bottleneck is downstream, like a database connection pool smaller than the concurrency times instances. I would look at per-instance latency and the pool size before adding instances.'},
  {'q': 'How do you run something every night on Cloud Run?',
   'a': 'A Cloud Run job with the work as its container command, scheduled by Cloud Scheduler calling the jobs API, with retries and a task timeout set. Alerts go on the execution status, not on a log line, so a silent failure is visible.'},
 ],
 'practice': [
  {'task': 'Deploy a small API to Cloud Run with a canary revision, move 10 percent of traffic, then roll back and time it.',
   'good': 'An immutable image tag, a revision deployed with no traffic and a tag, a smoke test against the tagged URL, and a rollback that is one traffic command. A good answer states the rollback time.'},
  {'task': 'Measure cold start and p95 at concurrency 80 and at concurrency 8 for a CPU-bound handler, then justify the setting you ship.',
   'good': 'Two sets of numbers on the same load, the queueing explained, and a chosen setting with the reasoning. A good answer also says what it would do for an I/O-bound handler.'},
  {'task': 'Move a long-running script from an HTTP handler to a Cloud Run job with tasks, retries and a schedule, and show the execution status.',
   'good': 'The job is idempotent, resumable by argument, scheduled by Cloud Scheduler, and its status is alertable. A good answer compares runtime and failure modes with the HTTP version.'},
 ],
 'next': [
  ('Cloud Run documentation', 'https://cloud.google.com/run/docs'),
  ('Cloud Run, configuring concurrency', 'https://cloud.google.com/run/docs/about-concurrency'),
  ('Cloud Run jobs', 'https://cloud.google.com/run/docs/create-jobs'),
  ('Cloud Run, service identity and authentication', 'https://cloud.google.com/run/docs/authenticating/service-to-service'),
 ],
}
