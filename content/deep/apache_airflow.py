# -*- coding: utf-8 -*-
"""Deep page: Apache Airflow."""

from diagrams import chain, steps

PAGE = {
 "title": "Apache Airflow",
 "standfirst": "Airflow is a scheduler that runs Python functions on a timetable, in an order you declare, with retries and a UI that shows what happened. It is not a data processor: it starts the work, watches it, and records the outcome. Most Airflow problems come from forgetting that distinction and putting the processing inside the scheduler.",
 "what": {
  "plain": "A DAG is a Python file that describes tasks and their dependencies. Tasks are usually thin: an operator that runs a SQL statement, a Python function, a shell command, or an operator from a provider package that talks to a specific system. The scheduler reads the DAG files, decides which task instances are due for each schedule interval, and hands them to an executor, which runs them on workers. The metadata database records every run and every task state. The web server reads that database and draws the grid everyone stares at when a pipeline breaks.",
  "picture": "A nightly pipeline loads three source files, joins them, runs a dbt model and publishes a report. In Airflow that is five tasks in one DAG: three loads that can run in parallel, a transform that depends on all three, and a publish that depends on the transform. Each load retries twice on failure, the whole run emails on failure, and the grid shows yesterday's run in green with the one task that took forty minutes.",
  "aside": "The mental model: Airflow is a cron with dependencies, history and retries. The heavy lifting belongs in whatever the task calls, not in the task.",
 },
 "why": {
  "problem": "Before a scheduler, pipelines are a chain of cron jobs that call each other through timestamps and files, and when one step fails nobody knows until the report is missing. There is no retry, no history, no way to rerun yesterday, and no way to see that step three ran before step two finished. Airflow makes the dependency graph explicit, records the state of every task, and lets you rerun a failed day without guessing.",
  "before": "The alternatives were cron with shell scripts, which has no dependencies or history, and heavyweight workflow engines built for a specific platform. Airflow's contribution was to define pipelines as Python, which meant the pipeline could be generated, tested and versioned like code, and to keep the state of every run in a database so the UI could answer what happened and when.",
  "aside": "In an interview, the questions are about idempotency, backfills and what belongs inside a task. Those three separate people who have run a production pipeline from people who have read about DAGs.",
 },
 "concepts": [
  {"name": "DAGs, tasks and the scheduler",
   "body": "A DAG is a Python file that declares a schedule, a start date and a graph of tasks. The scheduler parses that file on a loop, works out which schedule intervals have elapsed, and creates a DAG run for each one with a task instance per task inside it. A task instance moves through states: none, scheduled, queued, running, success, failed, up_for_retry, skipped. Nothing about the DAG lives in the scheduler's memory. The graph, the runs, the states and the retry counts are all rows in the metadata database, which is why the database is the component that hurts first when an installation grows. The scheduler decides what is eligible and hands task instances to the executor, which is a separate process or set of processes that actually run them. That split explains most operational behaviour: a task can sit in queued for minutes with no worker free, and a DAG file with a slow import makes every DAG in the deployment slower to appear, because parsing happens before anything is scheduled.",
   "code": r'''from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator

def build_report(ds, **_):
    print(f"building the report for {ds}")

with DAG(
    dag_id="nightly_report",
    start_date=datetime(2026, 1, 1),
    schedule="0 2 * * *",              # 02:00 every day
    catchup=False,                     # do not create runs for all of 2026 on day one
    max_active_runs=1,                 # two runs of the same DAG would fight over the output
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["reporting"],
) as dag:
    build = PythonOperator(task_id="build", python_callable=build_report)
''',
   "lang": "python"},
  {"name": "Operators, hooks and providers",
   "body": "An operator is a task template: it knows how to do one kind of thing and takes arguments that describe which. A hook is the connection layer underneath it, holding the client, the credentials and the retry behaviour for one system. Providers are the separately versioned packages that ship operators and hooks for Postgres, S3, Snowflake, dbt, Kubernetes and everything else, which is why provider versions move independently of the Airflow version and why an upgrade is two decisions, not one. The judgement that matters is how much logic goes inside the operator. A PythonOperator that calls a function is fine. A PythonOperator containing four hundred lines of transformation is a pipeline nobody can test without a scheduler, whose failures show up as one red box with a stack trace. Keep the work in an importable module, test it with plain pytest, and let the operator be the two lines that pass it a date and a connection. Write a custom operator only when the same wrapper is repeated across DAGs.",
   "code": r'''from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.amazon.aws.operators.s3 import S3CreateObjectOperator
from airflow.providers.amazon.aws.hooks.s3 import S3Hook
from pipelines.transforms import build_report      # importable, testable with pytest
from datetime import datetime

def upload(ds, **_):
    body = build_report(ds).to_csv(index=False)
    S3Hook(aws_conn_id="aws_default").load_string(
        string_data=body, key=f"reports/{ds}.csv", bucket_name="acme-reports", replace=True)

with DAG(dag_id="report", start_date=datetime(2026, 1, 1), schedule="@daily",
         catchup=False) as dag:
    build = PythonOperator(task_id="build_and_upload", python_callable=upload,
                           op_kwargs={"ds": "{{ ds }}"})
    marker = S3CreateObjectOperator(task_id="marker", s3_bucket="acme-reports",
                                    s3_key="reports/{{ ds }}/_SUCCESS",
                                    data="ok", aws_conn_id="aws_default")
    build >> marker
''',
   "lang": "python"},
  {"name": "Task dependencies and the graph",
   "body": "Dependencies are declared with the bitshift operators or with set_upstream and set_downstream, and they decide what may run at once and what has to wait. The graph is also a diagnostic. A fan-out from one task to ten means ten tasks competing for executor slots at the same second, which is fine on a Kubernetes executor and a queue on a small Celery one. A long chain of short tasks spends more time in the scheduler than in the work, so three sequential steps in one task is often faster than three tasks. Task groups keep a wide graph readable without changing what runs. Two rules prevent most surprises. A join task does not run unless every upstream succeeded, so a join after an optional branch needs trigger_rule set explicitly. And dynamic task mapping exists for a list whose length is only known at run time, which is the right answer to a loop over files instead of a Python for-loop inside one task that hides its progress.",
   "code": r'''from airflow import DAG
from airflow.decorators import task
from airflow.operators.empty import EmptyOperator
from airflow.utils.task_group import TaskGroup
from airflow.utils.trigger_rule import TriggerRule
from datetime import datetime

with DAG(dag_id="ingest", start_date=datetime(2026, 1, 1), schedule="@daily") as dag:
    start = EmptyOperator(task_id="start")
    with TaskGroup("sources") as sources:              # three in parallel, one box in the UI
        a = EmptyOperator(task_id="crm")
        b = EmptyOperator(task_id="billing")
        c = EmptyOperator(task_id="events")

    @task
    def load(path: str) -> str:
        return path

    files = ["a.csv", "b.csv", "c.csv"]
    loaded = load.expand(path=files)                   # one task instance per file

    join = EmptyOperator(task_id="join",
                         trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS)
    start >> sources >> loaded >> join
''',
   "lang": "python"},
  {"name": "Idempotency and the execution date",
   "body": "Airflow gives every task a logical date and a data interval, exposed as templates like ds and data_interval_start, and the pipeline is supposed to be a function of them: the same interval run twice produces the same rows. That property is what makes a retry safe and a backfill possible. Pipelines that append to a table, that read the wall clock, or that write to a path without the date in it are not idempotent, and their first backfill doubles the data in a way nobody notices until a revenue number looks strange. The habit that fixes it is to write by partition and overwrite the partition you are processing, so a rerun replaces rather than adds. Never use now() where the interval belongs, and never derive the window from today's date, because a backfill of March would then read December. Late arriving data is the second half of the problem: if a record can show up three days late, a partition written on the day will always be short, so reprocess a trailing window on every run or keep a separate reconciliation job.",
   "code": r'''-- idempotent: the interval decides what is written, and the write replaces it
INSERT OVERWRITE TABLE daily_orders PARTITION (ds = '{{ ds }}')
SELECT * FROM raw_orders WHERE order_date = '{{ ds }}';

-- a trailing window, for sources that deliver late
INSERT OVERWRITE TABLE daily_orders PARTITION (ds = '{{ ds }}')
SELECT * FROM raw_orders
WHERE order_date BETWEEN DATE_SUB('{{ ds }}', INTERVAL 3 DAY) AND '{{ ds }}';
''',
   "lang": "sql"},
  {"name": "XComs and passing data between tasks",
   "body": "An XCom is how one task hands a small value to another. The value is serialised and stored in the metadata database under the DAG run, keyed by task and key, and the downstream task reads it back at run time. That design is convenient and easy to abuse: a dataframe pushed through an XCom is serialised into the database, which slows the scheduler for everyone and can exceed the column size limit and fail the task. The rule that holds up is that an XCom carries a reference, not data: a path, a table name, an id, a row count. If two tasks need to share something large, one writes it to object storage and the other reads it, and the XCom carries the location. XComs also disappear with the metadata database, so they are not a queue and not a cache. A custom XCom backend that writes to S3 and stores only the pointer is the standard fix when the values genuinely have to be objects.",
   "code": r'''from airflow import DAG
from airflow.decorators import task
from datetime import datetime

@task
def stage(ds: str) -> str:
    path = f"s3://acme-staging/{ds}/orders.parquet"
    export_to(path)                      # the big object lives in object storage
    return path                          # a small string, safe for an XCom

@task
def load(path: str) -> int:
    return import_parquet(path)          # returns a row count

with DAG(dag_id="orders", start_date=datetime(2026, 1, 1), schedule="@daily") as dag:
    staged = stage("{{ ds }}")           # the template is rendered before the task runs
    rows = load(staged)
''',
   "lang": "python"},
  {"name": "Retries, SLAs and alerting",
   "body": "Retries belong on the task, not around the DAG. A transient network error should retry in five minutes, a schema change should fail immediately, and a task that writes a file should not retry at all until it is idempotent, so the retry count and delay are per task and per kind of work. Exponential backoff with a ceiling stops a retry storm against a service that is already down. An SLA is a deadline that raises an event; Airflow's SLA callback is a notification, not a guarantee, so the task that breached it keeps running and the alert is the only thing that happened. Alerting is where teams underinvest. A pipeline that fails silently is worse than one that does not exist, so the failure callback should reach a channel a human actually reads, carrying the DAG id, task id, run id and a link to the log. The other half is the alert nobody writes: no alert at all when a daily DAG does not start, which is the failure mode a status dashboard cannot show you.",
   "code": r'''from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.providers.slack.notifications.slack import send_slack_notification

def alert(context):
    ti = context["task_instance"]
    post(f"FAILED {ti.dag_id}.{ti.task_id} run={ti.run_id} "
         f"try={ti.try_number} log={ti.log_url}")

with DAG(dag_id="nightly", start_date=datetime(2026, 1, 1), schedule="0 2 * * *",
         default_args={
             "retries": 2,
             "retry_delay": timedelta(minutes=5),
             "retry_exponential_backoff": True,
             "max_retry_delay": timedelta(minutes=30),
             "on_failure_callback": alert,
             "sla": timedelta(hours=3),          # an event, not a kill switch
         }) as dag:
    validate = PythonOperator(task_id="validate", python_callable=validate_rows)
    notify = PythonOperator(task_id="notify", python_callable=post_summary,
                            sla=timedelta(hours=1))
    validate >> notify
''',
   "lang": "python"},
  {"name": "Deploying: executors, workers and the metadata database",
   "body": "The executor decides where tasks run. LocalExecutor runs them in processes on the scheduler's machine and is fine for a small deployment. CeleryExecutor spreads them over workers with a broker in between, which adds a queue and a set of worker machines to operate. KubernetesExecutor starts a pod per task, giving isolation and per-task resources at the cost of pod startup on every task. CeleryKubernetesExecutor routes some tasks to each. All of them share the metadata database and the scheduler, and those are the two components that limit a growing installation. A Postgres instance sized for a demo will fall over at a few hundred DAGs, and the fixes are connection pooling, a bigger instance and fewer rows kept in the database, in that order. DAG files have to reach the workers, which in practice means a git-sync sidecar, a baked image or a shared volume. The rule that saves the most pain is to make the DAG file tiny and import everything else from a versioned package, so a deploy is one image tag rather than a copy of files nobody can diff.",
   "code": r'''# airflow.cfg (or env: AIRFLOW__CORE__EXECUTOR)
[core]
executor = CeleryExecutor
parallelism = 64                    # total task slots across the deployment
max_active_tasks_per_dag = 16

[celery]
worker_concurrency = 16
broker_url = redis://redis:6379/0
result_backend = db+postgresql://airflow@postgres/airflow

[database]
sql_alchemy_conn = postgresql+psycopg2://airflow@postgres/airflow
sql_alchemy_pool_size = 10          # per process, so multiply by processes before sizing

[scheduler]
parsing_processes = 4
min_file_process_cycle_interval = 30
''',
   "lang": "ini"},
  {"name": "Testing and backfills",
   "body": "Two habits make an Airflow deployment survivable. Test the pipeline logic outside Airflow by keeping it in plain functions and calling them with a fixed date, so a transform is covered by pytest and a failure points at a line rather than a task state. Then test the DAG file itself for the mistakes that only appear at parse time: unique dag ids, no cycles, every task reachable, catchup off unless it is wanted, and no database call at import. Airflow's DagBag loads every file and reports import errors, which makes a five-line test catch the class of failure that otherwise shows up as a DAG quietly missing from the UI. Backfills are the other half. Treat reprocessing as a first class operation: catchup, max_active_runs and clearing a range of task instances are how history gets rebuilt, and they only work on idempotent tasks. A pipeline that cannot be backfilled cannot recover from a bug in its own transform, which means the fix has to be a manual script nobody reviewed.",
   "code": r'''# tests/test_dags.py: fails the build on the mistakes that only show at parse time
from airflow.models import DagBag

def test_dags_import_cleanly():
    bag = DagBag(dag_folder="dags", include_examples=False)
    assert not bag.import_errors, bag.import_errors
    for dag_id, dag in bag.dags.items():
        assert dag.task_ids, f"{dag_id} has no tasks"

def test_transforms_are_pure():
    from pipelines.transforms import build_rows
    rows = build_rows("2026-03-01")          # no scheduler, no database
    assert [r["ds"] for r in rows] == ["2026-03-01"]

# backfill a range, one run at a time, then inspect
# airflow dags backfill -s 2026-03-01 -e 2026-03-07 nightly_report --max-active-runs 1
''',
   "lang": "python"},
  {"name": "The TaskFlow API",
   "body": "The TaskFlow API is the decorator form of a task: a Python function with @task becomes an operator, its arguments become templated inputs, and its return value becomes an XCom without any push and pull in your code. Dependencies come from passing one task's output into another, so the graph is implied by the function calls and reads like the data flow it is. The same decorator works for a whole DAG with @dag, which removes the with-block boilerplate and keeps the schedule next to the code it schedules. Two details matter in practice. Anything you return is serialised into the metadata database, so return a path, an id or a small dict, and use multiple_outputs when a function returns several named values rather than one tuple. And the function body must not depend on being called by Airflow: it receives only what is passed, so configuration comes in as an argument or from a connection, never from reading the DAG's own state.",
   "code": r'''from airflow.decorators import dag, task
from datetime import datetime

@dag(dag_id="orders_taskflow", start_date=datetime(2026, 1, 1), schedule="@daily",
     catchup=False, default_args={"retries": 1})
def orders():
    @task
    def extract(ds: str) -> str:
        path = f"s3://raw/{ds}/orders.json"
        return path

    @task
    def transform(path: str, ds: str) -> dict:
        rows = read_json(path)
        return {"ds": ds, "rows": len(rows), "path": f"s3://clean/{ds}/orders.parquet"}

    @task
    def load(summary: dict) -> None:
        print(f"loaded {summary['rows']} rows from {summary['path']}")

    load(transform(extract("{{ ds }}"), "{{ ds }}"))

orders()          # the decorator returns a factory; calling it registers the DAG
''',
   "lang": "python"},
  {"name": "Scheduler HA and performance",
   "body": "The scheduler is the single most important process to get right, because everything else waits on it. Airflow supports running more than one scheduler: they coordinate through row locks in the metadata database, so one is active and the others are hot standbys, and a restart is not an outage. Performance comes down to a few numbers. Parsing is the first: every DAG file is re-parsed on a cycle, so an import that opens a connection or reads a big file multiplies across every DAG in the deployment. Keep the parse fast, raise parsing_processes to use more cores, and raise min_file_process_cycle_interval if the files rarely change. The database is the second: the scheduler polls it constantly, so connection pooling, an index-friendly Postgres and a bounded number of retained task instances matter more than CPU. The third is the loop itself, tuned by max_tis_per_query and the scheduler's heartbeat, and the metric to watch is the scheduler heartbeat rather than the DAG success rate, because a struggling scheduler shows up as tasks sitting in scheduled long before anything fails.",
   "code": r'''# two schedulers, coordinated through the database: one active, one warm standby
airflow scheduler &
AIRFLOW__SCHEDULER__SCHEDULER_HEALTH_CHECK_THRESHOLD=30 airflow scheduler &

# the settings that decide whether the loop keeps up
[core]
parallelism = 64
max_active_tasks_per_dag = 16
max_active_runs_per_dag = 3
dagbag_import_timeout = 30          # a slow import must fail loudly, not stall the loop

[scheduler]
parsing_processes = 8
min_file_process_cycle_interval = 60
max_tis_per_query = 512
scheduler_heartbeat_sec = 5
scheduler_zombie_task_threshold = 300

[database]
sql_alchemy_pool_enabled = True
sql_alchemy_pool_size = 10
''',
   "lang": "ini"},
  {"name": "Dynamic DAGs",
   "body": "A dynamic DAG is one file that produces several DAGs, or one DAG whose tasks are only known at run time, and the two are different problems with different answers. Producing many DAGs from a config file is a loop at import time: read a YAML list of customers, build a DAG per entry, and put each one in globals() so the parser finds it. That is fine as long as the loop does no I/O beyond reading a file that ships with the code, because it runs on every parse. A database query inside that loop means the scheduler queries the database on every cycle for every DAG, which is the classic way to melt an Airflow install. The second problem, cardinality at run time, is dynamic task mapping: a task returns a list and expand turns it into one task instance per item, with the graph drawn after the list exists. Prefer mapping when the structure is the same and only the count differs, and a generated DAG when the schedules, owners or connections genuinely differ.",
   "code": r'''import yaml
from datetime import datetime
from airflow import DAG
from airflow.operators.bash import BashOperator

# config ships with the code; never query the database at parse time
CUSTOMERS = yaml.safe_load(open("/opt/airflow/dags/customers.yml"))

for cust in CUSTOMERS:
    dag_id = f"sync_{cust['slug']}"
    globals()[dag_id] = DAG(
        dag_id=dag_id,
        start_date=datetime(2026, 1, 1),
        schedule=cust.get("schedule", "@daily"),
        catchup=False,
        default_args={"owner": cust["team"]},
        tags=["sync", cust["slug"]],
    )
    with globals()[dag_id] as dag:
        BashOperator(task_id="sync",
                     bash_command=f"python -m sync.run --customer {cust['slug']}")
''',
   "lang": "python"},
  {"name": "Branching and conditional tasks",
   "body": "A branch picks which downstream tasks run, based on data rather than on the schedule. BranchPythonOperator, or @task.branch, returns the task id, or a list of ids, that should continue; every other downstream task is marked skipped, which is a normal state and not an error. The part people get wrong is the join. A task downstream of both branches will not run by default, because one of its upstreams was skipped, so it needs trigger_rule set to none_failed_min_one_success or one_success. The second mistake is branching on something that is not in the data: a branch that reads a config file at parse time is really two DAGs pretending to be one. ShortCircuitOperator is the cheaper tool when the answer is just run or stop, and a chain of branches that each pick the next branch is a state machine that belongs in a Python function, not in the graph. Keep branches shallow, name the conditions, and log which way it went, because a skipped branch is invisible in a green run.",
   "code": r'''from airflow import DAG
from airflow.decorators import task
from airflow.operators.empty import EmptyOperator
from airflow.utils.trigger_rule import TriggerRule
from datetime import datetime

with DAG(dag_id="pipeline", start_date=datetime(2026, 1, 1), schedule="@daily") as dag:
    @task.branch
    def choose(ds: str) -> str:
        rows = count_rows(ds)
        return "big_path" if rows > 1_000_000 else "small_path"

    big = EmptyOperator(task_id="big_path")
    small = EmptyOperator(task_id="small_path")
    join = EmptyOperator(task_id="join",
                         trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS)

    branch = choose("{{ ds }}")
    branch >> [big, small] >> join
''',
   "lang": "python"},
  {"name": "Sensors and deferrable operators",
   "body": "A sensor waits for something: a file, a partition, another DAG. The default poke mode holds a worker slot for the whole wait, so a sensor polling an hourly file on a small Celery deployment will starve every other task for that hour. mode=reschedule gives the slot back between pokes and is the right default for anything that might wait more than a minute. A deferrable operator goes further: it hands the wait to the triggerer process entirely, so no worker slot is held at all, and the task resumes when the trigger fires. That is the current answer for long waits, and it requires the triggerer component to be running, which is easy to forget until every deferred task sits in deferred forever. Timeouts matter as much as intervals: a sensor without a timeout is a task that can wait for a week and report nothing. Use soft_fail when a missing file should skip the run rather than page someone, and prefer an event or a dataset trigger over polling when the upstream system can tell you it is ready.",
   "code": r'''from datetime import datetime, timedelta
from airflow import DAG
from airflow.sensors.filesystem import FileSensor
from airflow.providers.amazon.aws.sensors.s3 import S3KeySensor

with DAG(dag_id="wait_for_partner", start_date=datetime(2026, 1, 1),
         schedule="@daily", catchup=False) as dag:
    # gives the worker slot back between checks
    local = FileSensor(task_id="local_file", filepath="/data/in/{{ ds }}.csv",
                       poke_interval=60, timeout=60 * 60 * 6, mode="reschedule",
                       soft_fail=True)          # skip the run instead of failing it

    # deferrable: the wait lives in the triggerer, no worker held
    s3 = S3KeySensor(task_id="s3_key", bucket_name="partner-drop",
                     bucket_key="in/{{ ds }}/orders.csv",
                     aws_conn_id="aws_default", deferrable=True,
                     timeout=60 * 60 * 12, poke_interval=300)

    local >> s3
''',
   "lang": "python"},
  {"name": "Datasets and data-aware scheduling",
   "body": "A dataset is a named reference to data, and a DAG can be scheduled by one: when a producing task finishes with the dataset in its outlets, Airflow triggers every DAG that lists it in its schedule. That removes the cron guesswork from a chain of pipelines, where the downstream DAG runs at 03:00 and hopes the upstream finished, and replaces it with an event. The identifier is just a URI string, so the same string in two places is the contract, and a typo means a DAG that never runs. Multiple datasets in a schedule means all of them have to update before the DAG runs, which is the correct semantics for a join and a surprise for anyone who assumed any. What the feature does not do is verify the data: it records that a task declared the dataset, not that the file exists or that the rows are good. Treat it as a trigger, keep the freshness check inside the consumer, and use one dataset per real artefact rather than one per table name you happen to use.",
   "code": r'''from datetime import datetime
from airflow import DAG
from airflow.datasets import Dataset
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

ORDERS = Dataset("s3://acme-clean/orders")
RATES = Dataset("s3://acme-clean/rates")

def check_freshness(**_):
    import boto3, datetime as dt
    head = boto3.client("s3").head_object(Bucket="acme-clean", Key="orders/part.parquet")
    age = dt.datetime.now(dt.timezone.utc) - head["LastModified"]
    assert age.total_seconds() < 6 * 3600, f"orders are {age} old"

produce = DAG(dag_id="clean_orders", start_date=datetime(2026, 1, 1), schedule="@daily",
              catchup=False)
with produce:
    BashOperator(task_id="clean", bash_command="python -m jobs.clean_orders",
                 outlets=[ORDERS])           # declaring the dataset is what triggers consumers

# runs only after both datasets have been updated
consume = DAG(dag_id="build_margin", start_date=datetime(2026, 1, 1),
              schedule=[ORDERS, RATES], catchup=False)
with consume:
    PythonOperator(task_id="check", python_callable=check_freshness)
''',
   "lang": "python"},
  {"name": "Secrets backends",
   "body": "Credentials do not belong in a DAG file, in a connection stored as plain text in the metadata database, or in an environment variable baked into an image. Airflow's secrets backends are the mechanism that keeps them out: a backend is a lookup Airflow consults when a task asks for a connection or a variable, so the DAG refers to a conn_id and the value comes from Vault, AWS Secrets Manager, GCP Secret Manager or SSM at run time. The backend is configured once, in the config or by environment variable, and a local backend stays available for development so an engineer's laptop still works with a file of fake credentials. Two things to watch. A connection is resolved when the task runs, so a rotated credential is picked up on the next task rather than the next deploy, which is the point. And a secret that a DAG reads with a Variable is fetched on every task, so a tight loop of small tasks against a slow secrets service is a latency problem, which is why connections are preferred over variables for anything used often.",
   "code": r'''# airflow.cfg: the DAG only ever names the conn_id
[secrets]
backend = airflow.providers.amazon.aws.secrets.secrets_manager.SecretsManagerBackend
backend_kwargs = {"connections_prefix": "airflow/connections",
                  "variables_prefix": "airflow/variables",
                  "region_name": "ap-south-1"}

# or, with no file edit at all
# export AIRFLOW__SECRETS__BACKEND=airflow.providers.hashicorp.secrets.vault.VaultBackend
# export AIRFLOW__SECRETS__BACKEND_KWARGS='{"connections_path":"connections","url":"http://vault:8200"}'

# the DAG stays clean, and the credential is never in the repo
from airflow.hooks.base import BaseHook

def run(**_):
    conn = BaseHook.get_connection("warehouse")     # resolved at task run time
    print(conn.host, conn.schema, "password from the secrets backend")
''',
   "lang": "python"},
  {"name": "KubernetesPodOperator",
   "body": "KubernetesPodOperator runs each task as its own pod in your cluster, which buys three things: dependencies that would conflict in the scheduler's environment, per-task CPU and memory, and isolation so a task that leaks memory cannot take the worker with it. It costs a container start on every task, which is seconds to a minute depending on image size and pull policy, so it is wrong for a chain of twenty tiny tasks. In practice it is the tool for the one heavy step in a pipeline: a Spark job, a training run, a job with a native library that will not install alongside everything else. Set resource requests, because a pod without them is scheduled on hope. Point the operator at an image tag, never latest, so a rerun of last month's interval runs last month's code. Keep the kubeconfig out of the DAG: the operator uses a connection, and in-cluster it uses the service account, which needs permission to create pods in the namespace.",
   "code": r'''from datetime import datetime
from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from kubernetes.client import models as k8s

with DAG(dag_id="train_model", start_date=datetime(2026, 1, 1),
         schedule="@weekly", catchup=False) as dag:
    train = KubernetesPodOperator(
        task_id="train",
        namespace="data-jobs",
        image="registry.acme.internal/trainer:2026.12.1",   # a tag, never latest
        cmds=["python", "-m", "trainer.run"],
        arguments=["--date", "{{ ds }}"],
        container_resources=k8s.V1ResourceRequirements(
            requests={"cpu": "2", "memory": "8Gi"},
            limits={"cpu": "4", "memory": "16Gi"}),
        env_vars={"RUN_DATE": "{{ ds }}"},
        env_from=[k8s.V1EnvFromSource(secret_ref=k8s.V1SecretEnvSource(name="trainer-creds"))],
        service_account_name="trainer",
        get_logs=True,
        on_finish_action="delete_pod",     # do not leave a hundred finished pods behind
        startup_timeout_seconds=600,
    )
''',
   "lang": "python"},
  {"name": "Monitoring and observability",
   "body": "Airflow tells you a task failed and tells you almost nothing about whether the pipeline is healthy. The missing half comes from metrics, and the essential set is small: scheduler heartbeat, DAG file parse time, tasks queued versus running, task duration by DAG, and the age of the most recent successful run per DAG. Send the statsd metrics to Prometheus and alert on them, because a dashboard nobody looks at is not monitoring. Three alerts catch most real incidents: a DAG that has not succeeded within its expected window, a queue depth that keeps growing, which means the executor has no capacity, and a scheduler heartbeat that stops, which means nothing is running at all. Logs belong in one place, aggregated from every worker, with the task instance in the message so a search finds the run rather than a hostname. And record lineage where you can, because the question after a bad number is always which upstream job produced it, and the answer is not in the Airflow UI.",
   "code": r'''# airflow.cfg: emit statsd, scrape it with the statsd exporter
[metrics]
statsd_on = True
statsd_host = statsd-exporter
statsd_port = 9125
statsd_prefix = airflow

# prometheus alert rules that catch the failures the UI hides
groups:
- name: airflow
  rules:
  - alert: DagNotSucceeded
    expr: time() - max by (dag_id) (airflow_dagrun_duration_success) > 60 * 60 * 26
    for: 30m
    labels: {severity: page}
    annotations: {summary: "{{ $labels.dag_id }} has not succeeded in 26h"}
  - alert: SchedulerHeartbeatStale
    expr: increase(airflow_scheduler_heartbeat[10m]) == 0
    for: 5m
    labels: {severity: page}
  - alert: QueueDepthGrowing
    expr: increase(airflow_executor_queued_tasks[30m]) > 100
    for: 15m
    labels: {severity: ticket}
''',
   "lang": "yaml"},
  {"name": "Zombie tasks and scheduler health",
   "body": "A zombie task is a task instance the scheduler believes is running while its process is gone: the worker was killed, the pod was evicted, the machine ran out of memory, or the process lost its database connection and never reported back. Every running task heartbeats, and a task that misses the threshold is marked as a zombie, failed, and made eligible for retry. That is recovery, not a root cause. A steady trickle of zombies means workers are dying, so the thing to look at is the worker's memory and the kernel log, not Airflow. A burst of zombies usually means the metadata database was unreachable, which took the scheduler and every heartbeat with it. The other scheduler-health signals are worth alerting on directly: a heartbeat metric that stops, a growing number of tasks in queued with no workers, and a parse time that keeps climbing, which is a DAG file doing network calls at import and slowing every schedule in the deployment.",
   "code": r'''# what the scheduler is actually doing right now
airflow jobs check --job-type SchedulerJob --limit 5
airflow tasks states-for-dag-run nightly_report manual__2026-12-27T02:00:00+00:00

# recovery after a burst: clear the affected instances so they run again
airflow tasks clear nightly_report -s 2026-12-27 -e 2026-12-27 -t load --only-failed -y

# a zombie is a symptom: read the worker, not the DAG
kubectl -n airflow logs deploy/airflow-worker --previous | tail -50
kubectl -n airflow describe pod -l dag_id=nightly_report | grep -A3 "Last State"
''',
   "lang": "bash"},
  {"name": "Upgrades and migrations",
   "body": "An Airflow upgrade is three upgrades wearing one coat: the core, the provider packages and the database schema, and they are pinned separately. The database step is the one that can lose data, so it is the one to rehearse: take a snapshot, run the migration against a copy of production's metadata database, and measure how long it takes, because the migration locks tables and the scheduler is writing to them the whole time. Provider packages move faster than core and break more often, so pin them and upgrade one at a time. DAG code needs an audit before the core moves, since a rename in an operator's arguments does not fail at import, it fails at run time inside the task that matters. Run the new version against a staging deployment that shares nothing with production but the DAG code, verify a full day of schedules, and keep the previous image tagged. The rollback plan is the snapshot plus the old image, and it only exists if both were prepared before the cutover.",
   "code": r'''# 1. pin everything, so an upgrade is a diff and not a surprise
pip install "apache-airflow==2.10.*" \
  "apache-airflow-providers-amazon==8.*" \
  "apache-airflow-providers-postgres==5.*" --constraint constraints.txt

# 2. rehearse the schema migration on a copy of the metadata database
pg_dump -Fc airflow_prod > airflow_prod_$(date +%F).dump
createdb airflow_rehearsal && pg_restore -d airflow_rehearsal airflow_prod_$(date +%F).dump
AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=postgresql://localhost/airflow_rehearsal \
  time airflow db migrate

# 3. after the real cutover, prove the scheduler and the DAGs came up
airflow db check
airflow dags list-import-errors
airflow jobs check --job-type SchedulerJob
''',
   "lang": "bash"},
  {"name": "DAG versioning",
   "body": "Airflow does not version DAG code. The scheduler parses whatever file is on disk, so a backfill of March run in December executes December's code against March's data, and the run looks exactly like a run that used the code of the day. That is fine for a transform that is stable and dangerous for one that changed its definition of a metric in June. There are four practical mitigations, and most teams need two of them. Pin the deployment: one image tag per release, with the DAG package inside it, so a rerun uses the code from the release you name. Stamp every task with the version, by putting the git sha into the DAG's default args and into a column of the output, so a number can be traced back to the code that made it. Keep a copy of the rendered DAG per release, which costs a file and answers the question what did this look like in June. And when the semantics change, publish a new dag_id rather than editing the old one, so the old history stays attributable.",
   "code": r'''import os, subprocess
from datetime import datetime
from airflow import DAG
from airflow.decorators import task

def code_version() -> str:
    return os.environ.get("GIT_SHA") or subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"], text=True).strip()

VERSION = code_version()

@task
def build(ds: str) -> None:
    rows = transform(ds, rules_version=VERSION)      # the rules travel with the data
    write(rows, ds, meta={"code_version": VERSION})

with DAG(dag_id="margin", start_date=datetime(2026, 1, 1), schedule="@daily",
         default_args={"env": {"CODE_VERSION": VERSION}},
         tags=["margin", VERSION]) as dag:
    build("{{ ds }}")
''',
   "lang": "python"},
 ],
 "worked": [
  {"title": "Turn a chain of cron scripts into a DAG",
   "problem": "A nightly pipeline is four shell scripts, each writing a file that the next one reads, started by four cron entries ten minutes apart. When the third script fails, the fourth runs anyway on stale input and the report is wrong rather than missing.",
   "steps": [
    {"text": "Write down the real graph before writing code: which steps produce what, and which genuinely depend on which.",
     "code": r'''# load_orders  load_returns
#          \    /
#         reconcile -> export -> publish'''},
    {"text": "Move the work into plain functions in a module, so each step is testable without the scheduler.",
     "code": r'''# pipelines/report.py
def load_orders(ds: str) -> str: ...
def reconcile(ds: str) -> str: ...
def export(ds: str) -> None: ...'''},
    {"text": "Wrap them in a DAG with the dependencies declared, so a failure stops the branch instead of feeding the next script.",
     "code": r'''with DAG("nightly", start_date=datetime(2026,1,1), schedule="0 2 * * *",
         catchup=False, default_args={"retries": 2}) as dag:
    orders = PythonOperator(task_id="load_orders", python_callable=load_orders, op_kwargs={"ds": "{{ ds }}"})
    returns = PythonOperator(task_id="load_returns", python_callable=load_returns, op_kwargs={"ds": "{{ ds }}"})
    rec = PythonOperator(task_id="reconcile", python_callable=reconcile, op_kwargs={"ds": "{{ ds }}"})
    [orders, returns] >> rec >> PythonOperator(task_id="export", python_callable=export, op_kwargs={"ds": "{{ ds }}"})'''},
    {"text": "Delete the cron entries in the same change, so there is one scheduler and one source of truth for the timetable.",
     "code": r'''# crontab -r on the box that ran the four scripts'''},
   ],
   "final": "One DAG, four tasks, parallel where the work is parallel, and a failed load stops the export. The cron entries are gone, so there is no second pipeline nobody is watching."},
  {"title": "Make a pipeline safe to backfill",
   "problem": "The pipeline appends to a daily table and uses the wall clock to pick its input. A three-day backfill after an outage triples the rows for those days and the numbers never reconcile again.",
   "steps": [
    {"text": "Replace the wall clock with the interval Airflow already provides, so the run is a function of its logical date.",
     "code": r'''WHERE order_date = '{{ ds }}'      -- not CURRENT_DATE'''},
    {"text": "Make the write replace the partition instead of appending to the table, so a rerun is the same as a first run.",
     "code": r'''INSERT OVERWRITE TABLE daily_orders PARTITION (ds = '{{ ds }}') SELECT ...'''},
    {"text": "Prove it by running the same interval twice in staging and comparing the row count and a checksum.",
     "code": r'''SELECT ds, count(*), sum(amount) FROM daily_orders WHERE ds = '2026-01-03' GROUP BY ds;
# run the task again, re-check: identical numbers or the task is not idempotent'''},
    {"text": "Backfill with one active run at a time so the interval order is preserved and the warehouse is not hit by seven parallel loads.",
     "code": r'''# airflow dags backfill -s 2026-01-01 -e 2026-01-07 nightly --reset-dagruns --max-active-runs 1'''},
   ],
   "final": "The backfill produces exactly the numbers the daily runs would have produced, and a rerun of any single day is safe. The pipeline can now recover from its own bugs."},
  {"title": "Stop the scheduler from choking on DAG parsing",
   "problem": "DAG parse time climbs until the scheduler lags by twenty minutes and the UI shows stale states. Someone added a DAG that queries an API at import time to build its task list.",
   "steps": [
    {"text": "Find the parse cost per file rather than guessing, since the scheduler logs how long each file took to parse.",
     "code": r'''grep -i "dag.*parse" /var/log/airflow/scheduler.log | sort -k5 -n | tail -5'''},
    {"text": "Remove every network call, database query and heavy import from module level. Anything that must be discovered at runtime becomes a task, or a mapped task that discovers its inputs inside the task.",
     "code": r'''# module level: only constants and DAG structure
# discovery happens in a task, then task mapping expands over the result
load.expand(path=files())'''},
    {"text": "Set the parse interval and the file processor settings to sane values, and check that the DAG files are small and few rather than one giant module.",
     "code": r'''# airflow.cfg
# [scheduler] min_file_process_interval = 30
# [scheduler] parsing_processes = 4'''},
    {"text": "Watch the metric that matters: scheduler heartbeat and queued task latency, not the wall clock of the UI.",
     "code": r'''# alert on: scheduler_heartbeat age > 30s, or queued tasks older than 10 minutes'''},
   ],
   "final": "Parse time drops back to seconds per file, the scheduler keeps up, and the discovery that used to happen at import now happens inside a task where a failure is visible as a task failure."},
  {"title": "Pass a large intermediate between two tasks",
   "problem": "A task pushes a 200 MB dataframe into an XCom. The metadata database grows by gigabytes a week and the scheduler slows down for everyone, not just that DAG.",
   "steps": [
    {"text": "Stop pushing the object. Write it to object storage under the run's interval and push the path, which is a short string.",
     "code": r'''@task
def extract(ds: str) -> str:
    path = f"s3://bucket/tmp/{ds}/extract.parquet"
    df.to_parquet(path); return path'''},
    {"text": "Read it in the next task from the path it receives, and delete it at the end of the run so storage does not accumulate.",
     "code": r'''@task
def transform(path: str, ds: str) -> None:
    df = pd.read_parquet(path); ...'''},
    {"text": "Check the XCom table for size, because the damage is visible there and it is how you convince a team this matters.",
     "code": r'''SELECT dag_id, count(*), sum(length(value)) FROM xcom GROUP BY dag_id ORDER BY 3 DESC LIMIT 10;'''},
    {"text": "Set a retention policy on the metadata database, so old XComs and task logs are purged rather than kept forever.",
     "code": r'''# airflow db clean --clean-before-timestamp 2025-12-01'''.replace(" "," ")},
   ],
   "final": "XComs are a few hundred bytes per run, the metadata database stops growing, and the intermediate data has a lifecycle you can see in object storage."},
 ],
 "mistakes": [
  {"title": "Putting the transformation in the DAG",
   "wrong": "A PythonOperator whose callable is two hundred lines of dataframe code defined inside the DAG file, with the connection string and the column list inline.",
   "right": "A thin task that calls a function from an importable module, with the logic tested by a unit test that never touches Airflow.",
   "why": "Logic in the DAG file can only be tested by running the scheduler, cannot be reused by another pipeline, and makes the parse slower for every DAG in the deployment. Catch it by trying to write a unit test for the transformation: if it needs Airflow to import, the logic is in the wrong place."},
  {"title": "Non-idempotent tasks",
   "wrong": "A task that appends rows, writes to a path without the interval in it, or reads the current time to decide what to process.",
   "right": "A task that reads the logical date it was given and overwrites the partition for that date, so a rerun and a backfill produce the same result.",
   "why": "Retries and backfills are the two operations Airflow exists to make safe, and both assume the task is a function of its interval. A non-idempotent task turns every retry into duplicated data. Catch it by running the same interval twice in staging and comparing a row count and a checksum."},
  {"title": "Large payloads in XComs",
   "wrong": "Pushing a dataframe, a file's contents or a long list of rows through an XCom because it is the shortest path between two tasks.",
   "right": "Push a reference: an object storage path, a table name, an id. Write the data where data lives and pass the pointer.",
   "why": "XComs are rows in the metadata database that every scheduler and UI query competes with, so a large payload slows the whole installation, not just one DAG. Catch it by querying the xcom table by size: a DAG at the top of that list is the one to fix."},
  {"title": "Retrying everything the same way",
   "wrong": "A global retries setting of five for every task, so a schema mismatch or a permission error retries five times over an hour before failing.",
   "right": "Retries per task, sized to the failure mode: transient network work retries with backoff, validation and permission tasks do not retry at all.",
   "why": "Retrying a deterministic failure delays the alert by the length of the retry window and multiplies load on the system that is already unhappy. Catch it by looking at the retry count per task in the grid: a task that retries and always fails the same way is telling you the retry is wrong."},
  {"title": "No alert on failure",
   "wrong": "A pipeline whose only signal is the grid, on the assumption that someone looks at it every morning.",
   "right": "An on-failure callback that posts the DAG, task and run id to a channel a human reads, plus an SLA callback for the run that is late rather than failed.",
   "why": "A silent failure is discovered by the person reading the report, which is the worst possible time to find out. Catch it with a deliberate failure in staging and a check that the message actually arrived where a human would see it."},
 ],
 "interview": [
  {"q": "What does Airflow actually do, and what does it not do?",
   "a": "It schedules tasks, tracks their state, enforces dependencies and retries, and records the history of every run. It does not process data: a task calls something that does, whether that is a SQL statement, a Spark job or a Python function. That distinction matters because putting the processing inside the scheduler turns Airflow into a compute platform it was never designed to be, and it makes the logic untestable."},
  {"q": "Explain the scheduler, the executor and the metadata database.",
   "a": "The scheduler parses DAG files on a loop, works out which runs and task instances are due, and puts them in a queue. The executor takes queued tasks and runs them: in processes locally, on Celery workers, or as Kubernetes pods. The metadata database stores DAG definitions, runs, task states and XComs, and every component reads and writes it. When a deployment gets slow, the database and the parse loop are the two places to look first."},
  {"q": "What is the logical date, and why does it matter?",
   "a": "It is the start of the interval a run represents, not the time the run started. It is what makes a pipeline reproducible: the same interval run today or next month should produce the same output. Everything time-dependent in a task should come from the interval, exposed as the ds template, rather than from the wall clock. Pipelines that read the current time cannot be backfilled correctly and cannot be retried safely."},
  {"q": "How do you make a task idempotent?",
   "a": "Write to a location determined by the interval and overwrite it rather than appending, and make the input selection depend on the interval too. In a warehouse that means partition overwrite for the date; in object storage a path containing the date, replaced on each run. Then prove it by running the same interval twice and comparing row counts and a checksum, because idempotency claimed is not idempotency demonstrated."},
  {"q": "When would you use XComs, and when not?",
   "a": "For small values: a path, a table name, a count, an id. Not for data. XComs live in the metadata database, so a dataframe pushed through one slows the scheduler and the UI for everyone. The pattern that scales is: the task writes data to storage and pushes the location, and the next task reads from the location it received."},
  {"q": "How do you handle a task that must run after a variable number of files appear?",
   "a": "With dynamic task mapping: one task discovers the list at run time and a mapped task expands into one instance per item, so each file has its own state, retry and log line. The alternative, looping inside one task, hides partial failures and makes a rerun redo everything. The discovery task itself is where the network call belongs, never at module import time."},
  {"q": "Why does DAG parse time matter, and what makes it slow?",
   "a": "Because the scheduler parses every DAG file on a loop, and parse time is subtracted from the time it has to schedule. Network calls, database queries and heavy imports at module level make parsing slow, and one bad DAG slows every other DAG in the deployment. The rule is that module level contains structure and constants only; discovery happens inside a task."},
  {"q": "How do you choose an executor?",
   "a": "By task profile and operational appetite. LocalExecutor for a single machine and modest concurrency. CeleryExecutor when you need many workers and already operate a broker. KubernetesExecutor when tasks need isolation or per-task resources and the pod startup latency is acceptable. All three share the metadata database, so the database's capacity and the scheduler's parse loop set the ceiling regardless of executor."},
  {"q": "How do you backfill safely?",
   "a": "Only if tasks are idempotent, and with the concurrency controlled: clear a range of runs with a limited number of active runs so you do not saturate the warehouse, and check the output for one interval before releasing the rest. Watch for pipelines that read the current time, append instead of replacing, or depend on a table that a later interval also writes, since those three break under a backfill."},
  {"q": "What would you monitor on an Airflow deployment?",
   "a": "Scheduler heartbeat age, the number and age of queued tasks, task duration against its historical baseline, DAG parse time, and the metadata database's size and connection count. Then the pipeline level: failures by DAG, runs that breach their SLA, and tasks that are retrying repeatedly. A dashboard of green boxes is not monitoring; the queue age and the heartbeat are what tell you the scheduler is falling behind before the pipeline misses its deadline."},
 ],
 "practice": [
  {"task": "Convert one cron-driven script into a DAG with the logic in an importable function, and write a unit test for the function that never imports Airflow.",
   "good": "The DAG file is under fifty lines, the transformation has tests, and deleting the cron entry leaves one scheduler. The test runs in milliseconds."},
  {"task": "Run the same DAG interval twice in a staging environment and compare a row count and a checksum for the output partition.",
   "good": "The numbers are identical after the second run. If they are not, the task appends or reads the wall clock, and the backfill would have doubled the data."},
  {"task": "Add an on-failure callback and a deliberate failing task, then confirm the alert arrives with the DAG, task and run id.",
   "good": "The message lands in a channel a human reads, names the run, and links to the task instance. A pipeline whose failure nobody sees is not monitored."},
 ],
 "next": [
  ["ETL", "#/skill/etl"],
  ["Data Pipelines", "#/skill/data-pipelines"],
  ["Data Processing", "#/skill/data-processing"],
  ["Automation Workflows", "#/skill/automation-workflows"],
 ],
}

COMPANY = [
  {"title": "Why pipelines moved from cron to a scheduler",
   "context": "Data teams ran nightly jobs from cron with shell scripts that passed files between each other. The scripts worked, and the failure mode was always the same: one step failed, the next ran on stale input, and the wrong number appeared in a report with nothing to indicate it was wrong.",
   "flow": [
    {"step": "Make the dependency explicit rather than implied by a sleep or a file check, so a failure stops the branch instead of feeding it.",
     "code": r'''reconcile.set_upstream([load_orders, load_returns])
export.set_upstream(reconcile)'''},
    {"step": "Record the state of every task so the question what happened last night has an answer that is not a grep through logs.",
     "code": r'''# every task instance: scheduled -> queued -> running -> success | failed | up_for_retry'''},
    {"step": "Make reruns ordinary: a retry for a transient failure, a backfill for a bug in the transform, both safe because the task depends on its interval.",
     "code": r'''WHERE order_date = '{{ ds }}'   -- the interval decides the input, not the clock'''},
   ],
   "failures": [
    {"what": "Pipelines were migrated to DAGs with the transformation copied into the DAG file, so the logic could not be tested and every change required a deploy and a scheduler restart.",
     "why": "The migration preserved the shell script's shape, which was a single blob of commands, instead of separating orchestration from computation.",
     "fix": "Move the work into importable functions and keep the DAG as structure: tasks, dependencies, retries and schedules."},
    {"what": "A backfill after a week-long outage doubled the rows for every affected day and the numbers never reconciled.",
     "why": "The tasks appended to the target table and read the current date, so a rerun was not the same operation as a first run.",
     "fix": "Partition overwrite keyed on the logical date, plus a two-run check in staging before any backfill."},
   ],
   "question": "What has to be true about a task before a backfill is safe, and how would you prove it rather than assume it?"},
  {"title": "Keeping a shared Airflow deployment healthy",
   "context": "A platform team runs one Airflow installation for thirty data teams. The scheduler falls behind every few weeks, and each time the cause is a different DAG that somebody added without knowing the parse rules.",
   "flow": [
    {"step": "Set the rules as defaults rather than advice: parse time budget per file, no network at import, retries per task, and a mandatory failure callback.",
     "code": r'''default_args = {"retries": 2, "on_failure_callback": alert}'''.replace(" "," ")},
    {"step": "Measure the shared resources and publish them: parse time per file, scheduler heartbeat, queue age, metadata database size.",
     "code": r'''# per-file parse time from the scheduler log, top ten by duration'''},
    {"step": "Give teams a template DAG that is already thin, tested and alerting, so the easy path is the correct one.",
     "code": r'''# template: importable callables, {{ ds }} everywhere, one callback, retries per task'''},
   ],
   "failures": [
    {"what": "One team's DAG queried an API at import time to build its task list, which pushed scheduler lag to twenty minutes for every team.",
     "why": "The parse loop runs every DAG file, so a slow module is a shared cost that the author never sees locally.",
     "fix": "Discovery inside a task, dynamic task mapping for the result, and a CI check that imports the DAG with network access blocked and fails on a slow parse."},
    {"what": "A team pushed a large dataframe through an XCom and the metadata database grew by gigabytes, slowing the UI for everyone.",
     "why": "XComs are the path of least resistance between two tasks, and nothing in the default setup warns about payload size.",
     "fix": "A documented pattern of path-in-XCom, data-in-storage, plus a periodic query on the xcom table by size to catch the next one early."},
   ],
   "question": "Which costs in a shared scheduler are per-team and which are shared, and how do you make the shared ones visible to the teams that create them?"},
 ]

PROJECTS = [
  {"title": "A backfillable daily pipeline",
   "brief": "Build a DAG that loads a daily file, transforms it and publishes a result, with every task idempotent and a proven backfill.",
   "time": "Two days",
   "stack": "Airflow, a local Postgres or a warehouse, Python",
   "steps": [
    {"text": "Write the work as functions that take a date, in a module the DAG imports.",
     "code": r'''def load(ds: str) -> str: ...
def transform(ds: str) -> None: ...'''},
    {"text": "Declare the DAG with the interval template passed into every task, retries on the load only, and catchup off until you have tested.",
     "code": r'''op_kwargs={"ds": "{{ ds }}"}'''},
    {"text": "Write to a partition keyed on the date, overwriting rather than appending.",
     "code": r'''INSERT OVERWRITE ... PARTITION (ds = '{{ ds }}')'''},
    {"text": "Run one interval twice and diff the output, then run a three-day backfill with one active run.",
     "code": r'''# airflow dags backfill -s ... -e ... --max-active-runs 1'''},
   ],
   "done": ["A rerun of one interval produces identical output", "A three-day backfill completes without duplicates", "The failure callback fires on a deliberately broken task"],
   "learn": "Idempotency is what makes every other Airflow feature usable. Retries and backfills are the same operation, and both assume the interval decides the work."},
  {"title": "A parse-time budget in CI",
   "brief": "Add a check that fails a pull request when a DAG takes too long to import or tries to reach the network at module level.",
   "time": "Half a day",
   "stack": "Airflow, pytest, network isolation in CI",
   "steps": [
    {"text": "Import every DAG file in a test with network calls blocked, and assert the import succeeds.",
     "code": r'''with block_network():
    for f in dag_files(): importlib.import_module(module_name(f))'''},
    {"text": "Time the import of each file and fail above a budget, so a slow parse is caught by the author rather than by the platform team.",
     "code": r'''assert elapsed < 2.0, f"{f} took {elapsed:.1f}s to parse"'''},
    {"text": "Run it on every pull request alongside the unit tests, so the shared cost is visible before merge.",
     "code": r'''pytest tests/test_dags_parse.py -q'''},
   ],
   "done": ["A DAG that queries an API at import fails the build", "A DAG over the parse budget fails with its duration", "The check runs in under a minute on the full DAG directory"],
   "learn": "Shared resources need guardrails at the point of change. A two-second parse budget in CI prevents the incident that takes twenty minutes off everyone's scheduler."},
  {"title": "Rerun-on-failure operations runbook",
   "brief": "Make the recovery path for a failed pipeline a documented, tested sequence rather than an improvisation at 3am.",
   "time": "One day",
   "stack": "Airflow, your alerting channel, a wiki page",
   "steps": [
    {"text": "Write down the decision tree: transient failure means clear the task, data bug means fix and clear the run, bad input means stop and escalate.",
     "code": r'''# transient: clear task instance, keep the run
# logic bug: fix, deploy, clear the run and its downstream
# bad source data: pause the DAG, escalate, do not backfill until the source is fixed'''},
    {"text": "Automate the first branch so the common case is one command with the run id from the alert.",
     "code": r'''# airflow tasks clear nightly_report -t load --start-date ... --end-date ... --only-failed'''},
    {"text": "Rehearse it in staging with a broken task, and time how long recovery takes.",
     "code": r'''# target: under five minutes from alert to a cleared, running task'''},
   ],
   "done": ["The alert message contains the commands needed to recover", "A rehearsal in staging recovers in under five minutes", "The runbook distinguishes transient failures from data bugs"],
   "learn": "Recovery is part of the pipeline. A runbook that has been rehearsed is the difference between a five-minute fix and an hour of guessing at 3am."},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical", "practical", "debugging", "system design", "system design", "debugging"]

DIAGRAMS = {"concept": {
  "DAGs, tasks and the scheduler": {
   "svg": chain([
    {"t": "DAG file", "s": "Python that describes tasks and edges", "f": "A network call at import, so parsing is slow for everyone"},
    {"t": "Scheduler", "s": "Parses files, computes due intervals", "f": "Lagging heartbeat, so runs start late and states look stale"},
    {"t": "Queue", "s": "Task instances waiting for a slot", "f": "Queue age grows and nobody alerts on it"},
    {"t": "Executor and workers", "s": "Local processes, Celery workers or pods", "f": "A task that needs more memory than the worker has"},
    {"t": "Metadata database", "s": "Runs, states, XComs, history", "f": "Grows without a retention policy and slows every component"},
   ]),
   "caption": "The scheduler decides, the executor runs, and the database remembers. Every performance problem in an installation lives in one of those three.",
   "steps": steps(
    ("Describe the pipeline", "A DAG file with tasks and edges", "A DAG definition", "Work at module level makes parsing slow for the whole deployment"),
    ("Compute what is due", "The scheduler maps intervals to runs", "Task instances", "The scheduler falls behind and every run starts late"),
    ("Queue the work", "Task instances wait for a worker slot", "A queue of work", "Queue age grows silently until deadlines are missed"),
    ("Run it", "The executor starts the task", "A running task with logs", "A task sized for a laptop runs on a small worker and dies"),
    ("Record it", "State and XComs are written to the database", "History in the grid", "No retention, so the database becomes the bottleneck"),
   )},
  "Idempotency and the execution date": {
   "svg": chain([
    {"t": "Interval", "s": "The logical date the run represents", "f": "Reading the wall clock instead"},
    {"t": "Input selection", "s": "Rows or files for that date only", "f": "A query with no date filter, so every run sees everything"},
    {"t": "Write", "s": "Partition overwrite for that date", "f": "An append, so a rerun doubles the data"},
    {"t": "Rerun", "s": "Same interval, same result", "f": "A retry that adds a second copy"},
    {"t": "Backfill", "s": "A range of intervals, one at a time", "f": "A backfill that cannot reconcile after it finishes"},
   ]),
   "caption": "A task is a function of its interval. Everything else in Airflow, retries, backfills, reruns, depends on that being true.",
   "steps": steps(
    ("Receive the interval", "The task is given its logical date", "A template value", "The task ignores it and reads now()"),
    ("Select input", "Only the data for that date", "A bounded input set", "An unfiltered query pulls the whole table every run"),
    ("Write by partition", "The output for that date is replaced", "One partition per date", "An append makes each run additive"),
    ("Retry safely", "A retry repeats the same operation", "The same partition", "The retry doubles the rows"),
    ("Backfill", "A range of intervals, throttled", "Reconciled history", "A backfill that leaves numbers nobody can explain"),
   )},
  },
}

VIDEOS = {
 "DAGs, tasks and the scheduler": {"id": "P6gsMOoXFLU", "title": "What is Apache Airflow?", "channel": "codebasics", "length": "8:41", "views": "144,214", "why": "The clearest short explanation of what Airflow is and is not, with the scheduler and DAG concepts introduced in the order that makes them stick."},
 "Operators, hooks and providers": {"id": "KlbkRTur3_o", "title": "Mastering Airflow: Understanding DAGs, Task Instances, and Operators", "channel": "TG117 English", "length": "3:04", "views": "1,432", "why": "Three minutes on the difference between a DAG, a task instance and an operator, which is the vocabulary confusion that trips people up first. Small channel."},
 "Task dependencies and the graph": {"id": "BD9nL0cDy_o", "title": "Building Apache Airflow Workflows| Lecture 3 | Apache Airflow Tutorial", "channel": "AmpCode", "length": "32:55", "views": "843", "why": "Builds a multi-task DAG on screen, including dependencies and fan-out. Small channel, but it is one of the few that shows the graph growing rather than describing it."},
 "Idempotency and the execution date": {"id": "01Uh3ERY7UI", "title": "Introduction to Apache Airflow in 2026 | Apache Airflow Tutorial", "channel": "Orchestra", "length": "7:44", "views": "674", "why": "Covers the execution date and the data interval, which is the concept that makes backfills safe. Small channel and modest numbers, so pair it with the docs."},
 "XComs and passing data between tasks": {"id": "i41vh_K6Wew", "title": "Writing Modular ETL Code using Apache Airflow | XCOMs | Data Engineering | ETL", "channel": "Rajesh Jakhotia", "length": "12:28", "views": "1,991", "why": "Shows XComs in a modular ETL layout, including what should and should not go through one. Small channel, and the most concrete treatment of XComs I found."},
 "Retries, SLAs and alerting": {"id": "LiN4009TFs0", "title": "An Introduction to Apache Airflow | DataHour by Kapil Madan", "channel": "Analytics Vidhya", "length": "55:11", "views": "285", "why": "A long session that gets into retries and operational concerns rather than stopping at hello world. Very small numbers, so treat it as a deep reference."},
 "Deploying: executors, workers and the metadata database": {"id": "cy2mcGPQPdU", "title": "Deep Dive into Airflow Components | DataHour by Hardik Goel", "channel": "Analytics Vidhya", "length": "51:39", "views": "239", "why": "The components talk: scheduler, executor, workers and the metadata database, which is exactly the model you need to reason about a slow installation. Small channel."},
 "Testing and backfills": {"id": "GIztRAHc3as", "title": "Introduction to Apache Airflow [Webinar]", "channel": "Astronomer", "length": "53:25", "views": "10,159", "why": "From the company behind the managed Airflow service, and it covers running and rerunning pipelines rather than only authoring them."},
}
