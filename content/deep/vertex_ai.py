# -*- coding: utf-8 -*-
"""Deep page: Vertex AI."""

PAGE = {
 'title': 'Vertex AI',
 'standfirst': 'Vertex AI is Google Cloud\'s managed layer for models: training jobs, endpoints, batch scoring, pipelines and the Gemini models, all behind one project, one region and one IAM model. Learn the four objects and the console stops being a maze.',
 'what': {
  'plain': 'Vertex AI is a platform, not a model. It runs training jobs on Google\'s machines, hosts models behind endpoints that scale, scores large files in batch, chains steps into pipelines, and gives you the Gemini models through the same project and billing. Every part is addressed by a resource name inside a project and a region.',
  'picture': 'A team uploads a scikit-learn model, deploys it to an endpoint in asia-south1 with one replica and a canary split, sends 2 million historical rows through batch prediction instead of the endpoint, and schedules a pipeline that retrains weekly, evaluates on a held-out set, and only promotes when the metric holds.',
  'aside': 'Most Vertex bills that surprise people are not the model. They are an endpoint left running at a minimum of four replicas, or a loop of online predictions that should have been one batch job.',
 },
 'why': {
  'problem': 'The alternative is running your own serving stack: a container, a load balancer, autoscaling, logging, a scheduler for retraining, and an audit trail. That is weeks of work per model and a pager you own. Vertex trades that for a bill and a set of quotas you have to learn.',
  'before': 'Before managed platforms, a model went from a notebook to production through a hand-built pipeline of VMs, cron and a Flask app. Every model meant the same work again, and the retraining job lived on someone\'s laptop. Pipelines and endpoints made that repeatable, which is the actual product.',
  'aside': 'The lock-in argument is real but usually overstated: a model in a container and data in Cloud Storage move. What does not move is the pipeline wiring, which is why the pipeline is the part to keep thin.',
 },
 'concepts': [
  {'name': 'Four objects, one project, one region',
   'body': 'Almost everything you do on Vertex is one of four things: a training job, a model, an endpoint, or a pipeline run. All of them live inside a project and a region, and the region decides latency, data residency and which accelerators exist. Get the region wrong and everything after it is slow or illegal.',
   'code': 'from google.cloud import aiplatform\n\naiplatform.init(project="acme-ml-prod", location="asia-south1")\n\n# the four things you will actually create\n# 1. a training job   -> produces artifacts in Cloud Storage\n# 2. a model          -> a reference to those artifacts plus a container\n# 3. an endpoint       -> a URL that serves a deployed model, scaled\n# 4. a pipeline run    -> an ordered set of steps with artifacts and lineage\n\nprint(aiplatform.Model.list()[0].resource_name)   # projects/.../locations/.../models/...'},
  {'name': 'Auth: service accounts, ADC and IAM',
   'body': 'Vertex authenticates with Google Cloud IAM. On your laptop you use application default credentials from gcloud; on a service you attach a service account with the narrowest role that works. The two failures you will meet are a 403 from a missing role and a 403 from a project mismatch, and they look identical in the error message.',
   'code': '# local development: one command, no key files in the repo\ngcloud auth application-default login\n\n# in production: the service account the workload runs as\n# roles/aiplatform.user        -> call endpoints, run jobs\n# roles/aiplatform.admin       -> deploy, delete (not for app servers)\n# roles/storage.objectViewer   -> read the model artifacts\n\nfrom google.auth import default\ncreds, project = default()          # fails loudly if ADC is missing\nprint(project)                      # the project ADC resolves to, not what you assumed'},
  {'name': 'Model Garden and the Gemini models',
   'body': 'Model Garden is the catalogue: Google\'s own models, open models you can deploy on your own resources, and partner models. Gemini on Vertex is the same model family as the consumer API but billed, quota\'d and governed through your project, which is usually the reason a company picks this path.',
   'code': 'import vertexai\nfrom vertexai.generative_models import GenerativeModel\n\nvertexai.init(project="acme-ml-prod", location="asia-south1")\nmodel_name = "gemini-2.0-flash"          # check Model Garden for the current list\nmodel = GenerativeModel(model_name)\n\nresp = model.generate_content(\n    "Extract the order id and amount as JSON.",\n    generation_config={"temperature": 0, "response_mime_type": "application/json"},\n)\nprint(resp.text)'},
  {'name': 'Custom training jobs and what they cost',
   'body': 'A custom training job is your code in a container, run on a machine type you choose, with the output written to Cloud Storage. You pay for the machine while it runs, so a job that idles waiting for data costs the same as one that trains. Most teams start with a custom container because it makes the environment explicit.',
   'code': 'job = aiplatform.CustomContainerTrainingJob(\n    display_name="churn-train",\n    container_uri="asia-south1-docker.pkg.dev/acme-ml-prod/ml/train:1.4",\n    command=["python", "train.py"],\n)\n\njob.run(\n    args=["--data", "gs://acme-data/churn/2026-12/", "--out", "gs://acme-models/churn/"],\n    replica_count=1,\n    machine_type="n1-standard-8",\n    accelerator_type="NVIDIA_TESLA_T4",\n    accelerator_count=1,\n    base_output_dir="gs://acme-models/churn/run-2026-12-28/",\n)\n\n# cost = machine hours x rate. A T4 job that reads 40 GB from a bucket in\n# another region pays egress for every epoch: keep data and compute together.'},
  {'name': 'Endpoints: deploy, autoscale, split traffic',
   'body': 'An endpoint is a managed URL in front of one or more deployed models. It scales between a minimum and maximum number of replicas, and it can split traffic between model versions by percentage, which is how you do a canary without a second service. Minimum replicas is the setting that decides whether you pay while idle.',
   'code': 'model = aiplatform.Model.upload(\n    display_name="churn-v7",\n    artifact_uri="gs://acme-models/churn/run-2026-12-28/model",\n    serving_container_image_uri="asia-south1-docker.pkg.dev/acme-ml-prod/ml/serve:1.4",\n)\n\nendpoint = model.deploy(\n    machine_type="n1-standard-4",\n    min_replicas=1, max_replicas=6,\n    traffic_split={"0": 100},\n)\n\npred = endpoint.predict(instances=[{"tenure_months": 14, "plan": "annual", "tickets_90d": 3}])\nprint(pred.predictions)'},
  {'name': 'Batch prediction: the cheap path for bulk',
   'body': 'If you need a million predictions and nobody is waiting, batch prediction is the right tool: point it at a file in Cloud Storage, get a file back, pay for the job rather than for a running endpoint. Online endpoints are for interactive latency; using them for bulk is the most common way to waste money on this platform.',
   'code': 'batch = model.batch_predict(\n    job_display_name="churn-score-2026-12",\n    instances_format="jsonl",\n    predictions_format="jsonl",\n    gcs_source="gs://acme-data/churn/score-2026-12.jsonl",\n    gcs_destination_prefix="gs://acme-data/churn/preds/2026-12/",\n    machine_type="n1-standard-4",\n    starting_replica_count=2,\n    max_replica_count=10,\n)\nbatch.wait()\nprint(batch.output_info.gcs_output_directory)\n\n# 2M rows: hours of job time, then nothing. The endpoint equivalent\n# would keep replicas warm all day and still be slower.'},
  {'name': 'Pipelines: the steps, the artifacts and the lineage',
   'body': 'A Vertex Pipeline is a directed graph of containerised steps with typed inputs and outputs. Each run records which artifacts it produced and which it consumed, so "which data trained the model in production" is a query rather than an archaeology project. Schedule it, and retraining becomes a cron with an audit trail.',
   'code': 'from kfp import dsl, compiler\n\n@dsl.component(base_image="python:3.11", packages_to_install=["pandas", "scikit-learn"])\ndef train(data_uri: str, model_out: dsl.Output[dsl.Model]):\n    import pandas as pd, joblib\n    from sklearn.ensemble import GradientBoostingClassifier\n    df = pd.read_parquet(data_uri)\n    X, y = df.drop(columns=["label"]), df["label"]\n    clf = GradientBoostingClassifier(n_estimators=200, max_depth=3)\n    clf.fit(X, y)\n    joblib.dump(clf, model_out.path)\n\n@dsl.pipeline(name="churn-weekly")\ndef churn_pipeline(data_uri: str):\n    t = train(data_uri=data_uri)\n\ncompiler.Compiler().compile(churn_pipeline, "churn.json")\njob = aiplatform.PipelineJob(\n    display_name="churn-weekly-2026-12-28",\n    template_path="churn.json",\n    pipeline_root="gs://acme-models/pipelines/",\n    parameter_values={"data_uri": "gs://acme-data/churn/2026-12/features.parquet"},\n)\njob.run(sync=False)'},
  {'name': 'Evaluation before promotion, not after',
   'body': 'A model that trains is not a model that should serve. The gate belongs in the pipeline: evaluate on a held-out slice, compare against the model currently serving, and fail the run when the metric drops. For generative models, evaluate on your own cases with a rubric, because a benchmark score says nothing about your product.',
   'code': 'def promote_if_better(new_auc, prod_auc, new_p95_ms, budget_ms=120):\n    if new_auc < prod_auc - 0.002:\n        raise SystemExit(f"blocked: auc {new_auc:.4f} < prod {prod_auc:.4f}")\n    if new_p95_ms > budget_ms:\n        raise SystemExit(f"blocked: p95 {new_p95_ms}ms over budget")\n    return True\n\n# and deploy as a canary, not a switch:\n# traffic_split={"0": 90, "1": 10} -> watch error rate and latency for an hour'},
  {'name': 'Monitoring, quotas and the bill',
   'body': 'Three things keep a Vertex deployment honest: monitoring that tells you when input data drifts away from training, quotas that stop a runaway caller before the bill does, and a budget alert. Every project has per-region quotas for predictions and training, and hitting one looks like a service outage until you read the error.',
   'code': '# model monitoring: alert when the serving distribution moves\njob = aiplatform.ModelDeploymentMonitoringJob.create(\n    display_name="churn-monitor",\n    endpoint=endpoint.resource_name,\n    logging_sampling_strategy={"random_sample_config": {"sample_rate": 0.2}},\n    schedule_config={"monitor_interval": 3600},\n    alert_config={"default_alerting_config": {"alert_email_addresses": ["ml-oncall@acme.com"]}},\n)\n\n# and outside the platform: a budget with an alert at 50/80/100 percent,\n# plus a hard max_replicas on every endpoint you own'},
  {'name': 'The serving container contract',
   'body': """Every model behind an endpoint is a container, and Vertex gives that container a small, exact contract: listen on the port in AIP_HTTP_PORT, answer the route in AIP_HEALTH_ROUTE with a 200 once the model can serve, and answer the route in AIP_PREDICT_ROUTE with a body of {"instances": [...]} and a reply of {"predictions": [...]}. The artifacts arrive as the URI in AIP_STORAGE_URI, so the container downloads and loads from there at start instead of from a file baked into the image. The mistake people make is an image that works on a laptop because the model sits next to the code: on Vertex that path is empty, the load throws, the health check never passes, and the endpoint reports no healthy replicas while the container log sits unread. Test the image with the env vars set and nothing but the artifact URI to load from.""",
   'code': r'''# server.py: the whole contract. One port, two routes, one env var.
import os, tempfile
from fastapi import FastAPI, Request
from google.cloud import storage
import joblib

HEALTH = os.environ.get("AIP_HEALTH_ROUTE", "/healthz")
PREDICT = os.environ.get("AIP_PREDICT_ROUTE", "/predict")
PORT = int(os.environ.get("AIP_HTTP_PORT", "8080"))


def download(uri: str) -> str:
    bucket_name, _, prefix = uri.replace("gs://", "", 1).partition("/")
    local = tempfile.mkdtemp()
    for blob in storage.Client().list_blobs(bucket_name, prefix=prefix):
        rel = blob.name[len(prefix):].lstrip("/")
        if not rel:
            continue
        dest = os.path.join(local, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        blob.download_to_filename(dest)
    return local


MODEL = joblib.load(os.path.join(download(os.environ["AIP_STORAGE_URI"]), "model.joblib"))
app = FastAPI()


@app.get(HEALTH)
def health():
    return {"status": "ok"}          # 200 only because MODEL loaded above


@app.post(PREDICT)
async def predict(request: Request):
    instances = (await request.json())["instances"]
    return {"predictions": MODEL.predict(instances).tolist()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)'''},
  {'name': 'Prebuilt or custom container',
   'body': """Vertex ships prebuilt prediction containers for the common frameworks, so if your model is a saved scikit-learn, XGBoost, PyTorch or TensorFlow artifact you can skip the contract above entirely: the HTTP routes, the health check and the framework version are Google's. The condition is the artifact layout, because the container looks for a specific file name in the artifact directory, and a wrong name or a different framework version produces a container that starts, fails its health check and returns no error from your code, since the code is not yours. Take the custom container when preprocessing has to run with the model, when you need a library the prebuilt images do not carry, or when you need a pinned version they do not publish. Either way the artifact directory is the interface, so treat the file name and the framework version as part of the release.""",
   'code': r'''from google.cloud import aiplatform

aiplatform.init(project="acme-ml-prod", location="asia-south1")

# the image family and tag come from the Vertex prebuilt container docs for your
# framework version; the artifact directory must hold the file name it expects
model = aiplatform.Model.upload(
    display_name="churn-sklearn",
    artifact_uri="gs://acme-models/churn/run-2026-12-28/model",   # holds model.joblib
    serving_container_image_uri="us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-3:latest",
    serving_container_predict_route="/predict",
    serving_container_health_route="/healthz",
)
print(model.resource_name)

# if the endpoint comes up with no healthy replicas and the container log shows
# nothing from your code, the file name or the framework version is the suspect,
# not the request path: nothing of yours ran far enough to log anything.'''},
  {'name': 'Model versions and the rollback you can prove',
   'body': """A model on Vertex is a registry entry with versions, not a single object. Uploading again under the same parent model adds a version instead of replacing one, and an endpoint can hold several deployed versions at once with a traffic split between them. That is what makes a rollback a traffic change rather than a rebuild: the previous version stays deployed at zero percent until the new one has survived a full traffic cycle, and going back is one call with the old deployed model id. The mistake is deploying over the top and deleting the version you replaced, which leaves the only copy of the previous behaviour in a bucket that a later cleanup job will empty, at the moment you need it.""",
   'code': r'''from google.cloud import aiplatform

aiplatform.init(project="acme-ml-prod", location="asia-south1")
parent = aiplatform.Model(
    "projects/acme-ml-prod/locations/asia-south1/models/1234567890"
)

v8 = aiplatform.Model.upload(
    parent_model=parent.resource_name,        # same registry entry, new version
    display_name="churn-v8",
    artifact_uri="gs://acme-models/churn/run-2027-01-04/model",
    serving_container_image_uri="us-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-3:latest",
)
print(v8.versioned_resource_name)             # .../models/1234567890@2

v8.deploy(endpoint=endpoint, traffic_split={"0": 100, "1": 0})    # warm, no traffic
endpoint.deploy(v8, traffic_split={"0": 90, "1": 10})             # canary
endpoint.deploy(v8, traffic_split={"0": 0, "1": 100})             # promote
# rollback: the same call with the previous deployed model id, no rebuild'''},
  {'name': 'Features: one definition, two consumers',
   'body': """The quiet failure in a managed ML platform is training-serving skew: the training job computes a feature with pandas over a whole table, the serving path computes the same feature in a container for one row, and the two definitions drift until the offline metric means nothing. The fix is one definition with two consumers. Features are defined once as SQL over BigQuery, the training job reads them through a point-in-time join so each row only sees data that existed before its label, and the online path reads the same definition for the current value. Point-in-time correctness is the part that gets skipped, and skipping it is expensive: joining the latest value leaks the future into training, which inflates the offline score while production stays flat, and the gap is the leak rather than the model.""",
   'code': r'''from google.cloud import bigquery

QUERY = """
SELECT
  e.customer_id,
  e.event_ts,
  e.label,
  f.tenure_months,
  f.tickets_90d
FROM `acme_ml.events.churn_labels` AS e
LEFT JOIN `acme_ml.features.customer_daily` AS f
  ON f.customer_id = e.customer_id
 AND f.feature_date = (
      SELECT MAX(f2.feature_date)
      FROM `acme_ml.features.customer_daily` AS f2
      WHERE f2.customer_id = e.customer_id
        AND f2.feature_date <= DATE(e.event_ts)     -- never after the label
 )
WHERE e.event_ts BETWEEN @start AND @end
"""

job = bigquery.Client(project="acme-ml-prod").query(
    QUERY,
    job_config=bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("start", "TIMESTAMP", start),
        bigquery.ScalarQueryParameter("end", "TIMESTAMP", end),
    ]),
)
df = job.to_dataframe()
print(df.shape)'''},
  {'name': 'Grounding: retrieve first, then generate',
   'body': """A Gemini model on Vertex knows nothing about your documents, and asking it to answer from memory is how a support bot invents a refund policy. Grounding means the retrieval happens before the call: embed the question, fetch the few passages that could answer it, put them in the prompt, and require the answer to name the passage it used. Vertex offers managed versions of that pipeline, with Vertex AI Search and the RAG Engine in front of a vector index, and the interview point is the same either way: what retrieval returned decides what the answer can be, and an answer with no citation cannot be checked. The mistake is a prompt that says to use the context without saying what to do when the context does not hold the answer, which turns a missing document into a confident invention instead of a refusal.""",
   'code': r'''from vertexai.generative_models import GenerativeModel


def answer(question: str, passages: list[dict]) -> dict:
    context = "\n\n".join(
        f"[{i + 1}] {p['title']}\n{p['text']}" for i, p in enumerate(passages)
    )
    prompt = (
        "Answer only from the passages below. Cite the passage number after each "
        "claim, like [2]. If the passages do not contain the answer, reply exactly "
        "NOT_IN_CONTEXT.\n\n"
        f"Passages:\n{context}\n\nQuestion: {question}"
    )
    resp = GenerativeModel("gemini-2.0-flash").generate_content(
        prompt, generation_config={"temperature": 0}
    )
    text = resp.text.strip()
    return {
        "answer": None if text == "NOT_IN_CONTEXT" else text,
        "sources": [p["id"] for p in passages],
    }'''},
  {'name': 'Quotas, 429s and the retry you should not write',
   'body': """Every Vertex resource has a per-project, per-region quota: predictions per minute, training jobs running at once, batch jobs in flight. A 429 is RESOURCE_EXHAUSTED, which is not a network error, so retrying it in a tight loop makes the shortage worse and turns one slow caller into an outage for every other caller in the project. The shape that works is a bounded exponential backoff with jitter for the transient cases, a cap on concurrent requests per instance so the client stops before the quota does, and a queue in front of bulk work so a burst becomes a batch job rather than a burst of 429s. Then raise the quota with the peak number you actually saw, which is a request form, not a code change.""",
   'code': r'''import random, time
from google.api_core.exceptions import ResourceExhausted, ServiceUnavailable


def predict_with_backoff(endpoint, instances, tries=5):
    for attempt in range(tries):
        try:
            return endpoint.predict(instances=instances)
        except (ResourceExhausted, ServiceUnavailable):
            if attempt == tries - 1:
                raise
            ceiling = min(30.0, 0.5 * (2 ** attempt))
            time.sleep(ceiling * (0.5 + random.random()))     # jitter, or retries synchronise


# and in front of it: a semaphore sized to the quota, not to the CPU count
import asyncio
SEM = asyncio.Semaphore(20)


async def call(endpoint, instances):
    async with SEM:
        return await asyncio.to_thread(predict_with_backoff, endpoint, instances)'''},
  {'name': 'The cost of one prediction, on a whiteboard',
   'body': """Vertex has two cost shapes and an interview expects you to know which one applies. An endpoint is billed by the machine, per node hour, whether or not a request arrives, so cost per prediction is nodes times hours times the node hour rate, divided by the number of requests, and the lever that matters is requests per replica. Training and batch prediction are billed for the hours the job ran and then stop. That is why the same model is cheap as a nightly batch job and expensive as an always-on endpoint at low traffic: the fixed replica cost is divided by too few requests. Put the arithmetic on the table before anyone argues for a bigger model, because a model that doubles the machine type doubles every one of those numbers.""",
   'code': r'''import os

NODE_HOUR_RATE = float(os.environ["NODE_HOUR_RATE"])   # from the rate card, per node hour


def cost_per_1k(requests_per_month: int, nodes: int, hours_per_month: int) -> float:
    fixed = nodes * hours_per_month * NODE_HOUR_RATE
    return fixed / (requests_per_month / 1000)


# same model, same replicas, three traffic levels: the per-request cost moves
for rpm in (30_000, 300_000, 3_000_000):
    print(f"{rpm:>9} req/month -> {cost_per_1k(rpm, nodes=2, hours_per_month=730):.4f} per 1k")

# a batch job has no idle cost: it is billed for the hours it ran, then nothing,
# so compare it against the endpoint at the traffic you really serve.'''},
  {'name': 'Teardown: the bill you stop paying',
   'body': """Nothing on Vertex deletes itself. An endpoint you stopped using keeps its minimum replicas running, a superseded model version keeps its artifacts in a bucket with no lifecycle rule, a batch job leaves its output files, and every pipeline run keeps its intermediate artifacts. A teardown you can defend is a list in an order: undeploy the model from the endpoint, delete the endpoint, delete the model versions you will not roll back to, and let a bucket lifecycle rule expire artifacts and batch outputs after the retention the business asked for. The order matters, because deleting a model that is still deployed fails, and deleting an endpoint that still carries traffic is an outage rather than a saving.""",
   'code': r'''from google.cloud import aiplatform, storage

aiplatform.init(project="acme-ml-prod", location="asia-south1")

endpoint = aiplatform.Endpoint(
    "projects/acme-ml-prod/locations/asia-south1/endpoints/9876543210"
)
for deployed in endpoint.list_models():
    endpoint.undeploy(deployed_model_id=deployed.id)    # traffic first
endpoint.delete()

old = aiplatform.Model(
    "projects/acme-ml-prod/locations/asia-south1/models/1234567890@1"
)
old.delete()                                            # artifacts stay in the bucket

bucket = storage.Client().bucket("acme-models")
bucket.add_lifecycle_delete_rule(age=90)                # the step people forget
bucket.patch()'''}],
 'worked': [
  {'title': 'A canary deploy with a rollback you can prove',
   'problem': 'Version 7 of a churn model looks better offline. You need to put it in front of 10 percent of traffic, watch it, and be able to go back to 0 percent in one command without redeploying.',
   'steps': [
    {'text': 'Deploy the new version to the existing endpoint at zero traffic, so the artifact and the container are proven before any user sees them.',
     'code': 'model_v7 = aiplatform.Model.upload(display_name="churn-v7", artifact_uri=URI, serving_container_image_uri=IMG)\nmodel_v7.deploy(endpoint=endpoint, traffic_split={"0": 100, "1": 0}, min_replicas=1, max_replicas=4)'},
    {'text': 'Move 10 percent of traffic and watch the metrics that matter, not accuracy, which you cannot see yet.',
     'code': 'endpoint.deploy(model_v7, traffic_split={"0": 90, "1": 10})\n# watch: error rate, p95 latency, prediction distribution shift, request volume'}, 
    {'text': 'Check the new version against the old on the same requests by shadow-scoring a sample offline.',
     'code': '# score the last 5,000 requests through v7 offline and compare\n# label agreement 0.94, mean score shift +0.03 -> within tolerance'},
    {'text': 'Promote to 100 percent only when the numbers hold, and write the rollback command into the runbook.',
     'code': 'endpoint.deploy(model_v7, traffic_split={"0": 0, "1": 100})\n# rollback: endpoint.deploy(model_v6, traffic_split={"0": 100, "1": 0})'}],
   'final': 'A deploy you can watch and reverse in one call, with evidence that the new version behaves like the old one before it carries real traffic.'},
  {'title': 'Two million rows: batch instead of a loop',
   'problem': 'A data team scores every customer nightly. The first implementation looped over rows and called the online endpoint, which took nine hours and occasionally hit the prediction quota.',
   'steps': [
    {'text': 'Write the rows to Cloud Storage as JSON lines in the same shape the model expects, in the same region as the job.',
     'code': 'df.to_json("gs://acme-data/churn/score-2026-12.jsonl", orient="records", lines=True)'},
    {'text': 'Run one batch prediction job with autoscaling replicas, and wait rather than polling in a tight loop.',
     'code': 'batch = model.batch_predict(job_display_name="score-2026-12", instances_format="jsonl",\n    predictions_format="jsonl", gcs_source=SRC, gcs_destination_prefix=DST,\n    starting_replica_count=2, max_replica_count=10)\nbatch.wait()'},
    {'text': 'Compare the cost and the wall clock with the loop, in numbers you can show.',
     'code': '# loop: 9h 12m, quota errors 3, endpoint kept at 4 replicas all day\n# batch: 41 min, 0 errors, no endpoint needed for scoring'},
    {'text': 'Keep the endpoint for the interactive case only, and set its minimum replicas to what the product actually needs.',
     'code': 'endpoint.deploy(model, min_replicas=1, max_replicas=4)   # interactive traffic only'}],
   'final': 'A nightly scoring job that finishes in under an hour without touching the serving quota, and an endpoint sized for the traffic that really needs it.'},
  {'title': 'A weekly retrain with an eval gate',
   'problem': 'The model drifts, and someone retrains it by hand every few weeks. You want it weekly, automatic, and unable to ship a worse model.',
   'steps': [
    {'text': 'Write the pipeline as steps with typed artifacts: features, model, metrics, evaluation report.',
     'code': '# data -> features -> train -> evaluate -> conditional deploy'}, 
    {'text': 'Make evaluate a step that writes a metrics artifact and fails the run when the gate is not met.',
     'code': 'if new_auc < prod_auc - 0.002: raise SystemExit("gate failed")'},
    {'text': 'Schedule it weekly with a pipeline schedule, and keep the run history as the audit trail.',
     'code': 'aiplatform.PipelineJob.schedule(cron="0 2 * * 1", display_name="churn-weekly")'},
    {'text': 'Test the gate by feeding it a deliberately worse model, and confirm the deploy step is skipped.',
     'code': '# run with --simulate-regression: pipeline fails at evaluate, endpoint unchanged'}],
   'final': 'Retraining that runs without a person, refuses to promote a regression, and leaves a record of every run and its metrics.'},
 ],
 'mistakes': [
  {'title': 'Looping over an online endpoint for bulk scoring',
   'wrong': 'for row in df.itertuples():\n    endpoint.predict(instances=[row._asdict()])',
   'right': 'one batch prediction job over a file in Cloud Storage',
   'why': 'Every online call pays for a running endpoint, adds network latency and counts against a quota. A loop of a million calls is slower than a batch job, more expensive, and fails at the quota before it finishes. You find it as a nightly job that takes hours and a bill that has replicas running all day for work nobody is waiting on. Batch for bulk, online for interactive, and keep the two paths separate in code.'},
  {'title': 'Hardcoding project, region and a key file',
   'wrong': 'os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "sa-key.json"\nPROJECT = "acme-ml-prod"   # in a library, in a repo',
   'right': 'ADC locally, a service account on the workload, and project and region read from config',
   'why': 'A key file in a repository is a credential leak with a long tail, and a hardcoded project breaks the first time you run against staging. You find it as a 403 that says permission denied when the real problem is that the credentials belong to another project, or as a staging deploy that quietly wrote into production. Use ADC, attach a service account with a narrow role, and read project and region from environment config that differs per environment.'},
  {'title': 'An endpoint with no minimum or no maximum',
   'wrong': 'model.deploy(machine_type="n1-standard-4")   # defaults, forever',
   'right': 'min_replicas=1 for interactive traffic, max_replicas set from the traffic you can afford',
   'why': 'Minimum replicas is what you pay while idle; a forgotten minimum of four across three models is a bill that never stops. Maximum replicas is your protection against a runaway caller or a retry storm; without it, a client bug can scale you to the quota ceiling. You find it in the billing console a month later. Set both numbers deliberately, and put a budget alert under the project as a second net.'},
  {'title': 'Promoting a model because the training job succeeded',
   'wrong': 'job.run()\nmodel.deploy(endpoint=endpoint)   # no evaluation step',
   'right': 'evaluate on a held-out slice, compare to production, then canary 10 percent',
   'why': 'A successful training job means the code ran, not that the model is better. Without an eval gate you ship whatever the data produced that week, including a regression nobody notices until a business metric moves. You find it weeks later, in a chart. Put the comparison in the pipeline, fail the run when the metric drops, and deploy as a canary so a bad model costs 10 percent of traffic for an hour rather than all of it for a day.'},
 ],
 'interview': [
  {'q': 'What is Vertex AI, in one sentence?',
   'a': 'A managed platform for the model lifecycle on Google Cloud: training jobs, hosted endpoints, batch prediction, pipelines, model monitoring, and the Gemini models, all inside one project and region with IAM.'},
  {'q': 'When would you use Vertex instead of calling a model API directly?',
   'a': 'When I need the model inside my own project boundary: data residency, private networking, audit logs, IAM, quotas I control, and the ability to deploy my own models next to it. If I just need a chat completion and none of that matters, a direct API is simpler and cheaper to start.'},
  {'q': 'How does authentication work?',
   'a': 'Google Cloud IAM. Locally I use application default credentials from gcloud; on a workload I attach a service account with the narrowest role that works, typically aiplatform.user for calling endpoints and running jobs. I never put service account keys in a repository.'},
  {'q': 'Online endpoint versus batch prediction: how do you choose?',
   'a': 'By whether a person is waiting. Interactive requests go to an endpoint with a minimum replica and a latency budget. Anything that is a file and a deadline goes to batch prediction, which costs job time rather than always-on replicas and does not touch the online quota.'},
  {'q': 'What does a pipeline give you that a script does not?',
   'a': 'Typed steps, artifacts, lineage and a schedule. Every run records which data produced which model with which metrics, so "what trained the model in production" is a query. It also makes the eval gate part of the process rather than a convention.'},
  {'q': 'How do you stop an endpoint from costing too much?',
   'a': 'Set min_replicas to the smallest number that meets the latency target, cap max_replicas, put a budget alert on the project, and keep bulk work off the endpoint. Then review cost per thousand predictions monthly, because a model that got bigger silently multiplies the same traffic.'},
  {'q': 'What would you monitor in production?',
   'a': 'Request error rate and p95 latency first, then the input distribution against training, then prediction distribution. For a labelled problem, the metric on a delayed label sample. Model monitoring can alert on skew and drift, but the business metric is the one that decides whether to roll back.'},
  {'q': 'A training job fails with a permission error on Cloud Storage. What do you check?',
   'a': 'Which service account the job runs as, whether that account has object read on the bucket, and whether the bucket is in a different project. Then the region: a job in asia-south1 reading a bucket in us-central1 works but pays egress, which is a cost bug rather than an error.'},
  {'q': 'How do you roll out a new model version safely?',
   'a': 'Deploy it to the endpoint at zero traffic, canary 10 percent, watch error rate, latency and prediction drift against the current version, then promote to 100. Keep the rollback as a one-command traffic change, and make sure the previous version stays deployed until the new one has run for a full traffic cycle.'},
  {'q': 'How do you evaluate a generative model on Vertex?',
   'a': 'On my own cases with a rubric, not on a public benchmark. I keep a set of real inputs with expected properties, score outputs automatically where possible and with a human where not, and compare model versions on pass rate, latency and cost per request. Vertex has evaluation tooling, but the cases have to come from the product.'},
  {'q': 'What does a custom container have to implement to serve on an endpoint?',
   'a': 'It listens on the port in AIP_HTTP_PORT, answers the health route with a 200 once the model is loaded, and answers the predict route with instances in and predictions out. It loads its artifacts from AIP_STORAGE_URI at start, because nothing of the model is baked into the image.'},
  {'q': 'A prebuilt container endpoint comes up with no healthy replicas and no log lines from your code. What do you check?',
   'a': 'The artifact directory and the framework version. The container looks for a specific file name, so a renamed model file or a model saved by a different library version fails before any of your code runs. I would also check that the deploy actually pointed at the artifact directory and not at a parent folder.'},
  {'q': 'How do you roll a model version back in production?',
   'a': 'By traffic, not by rebuilding. The previous version stays deployed on the same endpoint at zero percent until the new one has run a full traffic cycle, and the rollback is one deploy call that moves the split back. I keep the old version deployed and its artifacts alive until the new version has been stable for a day.'},
  {'q': 'What is training-serving skew, and how do you prevent it?',
   'a': 'It is the same feature computed two different ways, once in the training job and once in the serving path, so the model sees values in production it was never trained on. I define the feature once as SQL over the warehouse, train through a point-in-time join so a row only sees data from before its label, and serve the same definition for the current value.'},
  {'q': 'How would you ground a Gemini answer in our own documents?',
   'a': 'Retrieve first: embed the question, fetch the few passages that could answer it, put them in the prompt, and require the answer to cite the passage and to say it does not know when the passages do not cover the question. Then evaluate on real questions, because the retrieval decides the ceiling and a fluent answer with no citation cannot be checked.'},
  {'q': 'We are getting 429s from an endpoint under load. What do you do?',
   'a': 'First confirm it is quota and not a client bug retrying in a loop. Then bound concurrency on the client, add exponential backoff with jitter for the transient cases, move bulk work to batch prediction, and raise the quota with the peak number I measured. Retrying harder is the one thing that makes it worse for every other caller.'},
  {'q': 'How do you work out the cost per prediction for an endpoint?',
   'a': 'Endpoints are billed per node hour whether or not traffic arrives, so cost per prediction is nodes times hours times the rate divided by requests. At low traffic the fixed replica cost dominates and a batch job is cheaper; at high traffic the endpoint wins on latency and the per-request cost falls. I would show the three traffic levels rather than one number.'},
  {'q': 'What does a clean teardown of a Vertex project include?',
   'a': 'Undeploy the model, delete the endpoint, delete the model versions I will not roll back to, and put a lifecycle rule on the bucket so artifacts and batch outputs expire on the retention the business asked for. In that order, because a deployed model cannot be deleted and an endpoint with traffic cannot be removed without an outage.'},
 ],
 'practice': [
  {'task': 'Upload a small model, deploy it to an endpoint in your region with a canary split, and roll back with one command while showing the traffic change.',
   'good': 'The endpoint shows both versions deployed, the split moves in two steps, and the rollback is a single deploy call. A good answer states the min and max replicas and why those numbers.'},
  {'task': 'Score a million rows twice: once through the endpoint in a loop and once with a batch job. Report wall clock, cost and quota errors for both.',
   'good': 'A table with real numbers from your project, the batch job finishing faster and cheaper, and the loop hitting quota or throttling. A good answer says what you would keep the endpoint for.'},
  {'task': 'Build a two-step pipeline (train, evaluate) with a gate that fails on a worse metric, schedule it, and prove the gate works with a deliberately bad run.',
   'good': 'A failed run visible in the console with the metric in the message, the endpoint untouched, and a successful run that promoted. A good answer shows the lineage view naming the data artifact.'},
 ],
 'next': [
  ('Vertex AI documentation', 'https://cloud.google.com/vertex-ai/docs'),
  ('Vertex AI Pipelines overview', 'https://cloud.google.com/vertex-ai/docs/pipelines/introduction'),
  ('Vertex AI Model Garden', 'https://cloud.google.com/model-garden'),
  ('Vertex AI quotas and limits', 'https://cloud.google.com/vertex-ai/docs/quotas'),
 ],
}

# What kind of question each interview item is, in order, so the page does not
# depend on the shared kinds file for its own questions.
KINDS = [
 'fundamentals', 'practical', 'fundamentals', 'practical', 'system design',
 'practical', 'system design', 'system design', 'debugging', 'practical',
 'practical', 'debugging', 'practical', 'fundamentals', 'system design',
 'debugging', 'practical', 'practical',
]
