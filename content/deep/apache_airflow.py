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
   "body": "A DAG has a schedule, a start date and a set of tasks. The scheduler parses the file, computes the schedule intervals since the start date, and creates a DAG run per interval with task instances inside it. Each task instance moves through states: scheduled, queued, running, success or failed. The scheduler is a loop, not a daemon that remembers: everything it knows lives in the metadata database, which is why the database is the piece that hurts first when the deployment grows.",
   "code": r'''from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

with DAG(dag_id="nightly_report", start_date=datetime(2026, 1, 1),
         schedule="0 2 * * *", catchup=False, max_active_runs=1,
         default_args={"retries": 2, "retry_delay": 300}) as dag:
    load = PythonOperator(task_id="load", python_callable=load_files)
    build = PythonOperator(task_id="build", python_callable=build_report)''',
   "lang": "python"},
  {"name": "Operators, hooks and providers",
   "body": "An operator is a task template; a hook is the connection layer it uses. Providers are the packages that ship operators and hooks for a system: Postgres, S3, Snowflake, dbt, Kubernetes. The important judgement is how much logic goes in the operator. A PythonOperator that calls a function which does the work is fine. A PythonOperator that contains four hundred lines of transformation is a pipeline whose logic cannot be tested without the scheduler, and whose failures are invisible in the grid.",
   "code": r'''# thin task: the work is in a testable function, imported
from pipelines.transforms import build_report

build = PythonOperator(task_id="build", python_callable=build_report,
                       op_kwargs={"ds": "{{ ds }}"})

# provider operator: the integration is the provider's job
from airflow.providers.snowflake.operators.snowflake import SnowflakeOperator
run_model = SnowflakeOperator(task_id="run_model", snowflake_conn_id="snowflake",
                              sql="call transform_daily('{{ ds }}')")''',
   "lang": "python"},
  {"name": "Task dependencies and the graph",
   "body": "Dependencies are declared with the bitshift operators or with set_upstream and set_downstream, and they define what may run in parallel and what must wait. The graph is also a diagnostic tool: a fan-out from one task to ten means ten parallel tasks competing for worker slots, and a long chain means latency that a single wide task would avoid. Task groups keep a large graph readable, and dynamic task mapping lets one task expand into many at runtime, which is the right way to process a variable list of files instead of looping inside one task.",
   "code": r'''load_a >> build
load_b >> build
load_c >> build
build >> publish

# or, for a variable list of files discovered at runtime
@task
def files(): return list_files("s3://bucket/in/{{ ds }}/")

@task
def load(path): ...

load.expand(path=files())    # one task instance per file''',
   "lang": "python"},
  {"name": "Idempotency and the execution date",
   "body": "Airflow hands every task a logical date, exposed as the ds template and the data interval, and the pipeline is supposed to be a function of it: running the same interval twice produces the same result. That is what makes a backfill possible and what makes a retry safe. Pipelines that append to a table, that read the current time instead of the interval, or that write to a path without the date in it are not idempotent, and their first backfill doubles the data. Write by partition, overwrite the partition you are processing, and never use now() where the interval belongs.",
   "code": r'''# idempotent: the interval decides what is written, and the write replaces it
INSERT OVERWRITE TABLE daily_orders PARTITION (ds = '{{ ds }}')
SELECT * FROM raw_orders WHERE order_date = '{{ ds }}';

# not idempotent: appends, and reads the wall clock
INSERT INTO daily_orders SELECT * FROM raw_orders WHERE order_date = CURRENT_DATE;''',
   "lang": "sql"},
  {"name": "XComs and passing data between tasks",
   "body": "XComs are how a task hands a small value to another task, stored in the metadata database under the run's key. They are convenient and easy to abuse: a dataframe pushed through an XCom is serialised into the metadata database, which slows the scheduler and bloats storage. The rule that holds up is that XComs carry references, not data: a path, a table name, an id, a count. If two tasks need to share a large object, one writes it to object storage and the other reads it, and the XCom carries the location.",
   "code": r'''@task
def stage(ds: str) -> str:
    path = f"s3://bucket/staging/{ds}/orders.parquet"
    export(path)
    return path                       # small string, safe for an XCom

@task
def load(path: str) -> None:          # receives the XCom value
    import_parquet(path)

load(stage("{{ ds }}"))''',
   "lang": "python"},
  {"name": "Retries, SLAs and alerting",
   "body": "Retries belong on the task, not around the DAG: a transient network error should retry in five minutes, while a schema error should fail immediately, so the retry count and delay are per task and per kind of work. An SLA is a deadline, and Airflow's SLA callbacks are notification hooks rather than a guarantee, so a task that breaches its SLA keeps running. Alerting is the part teams underinvest in: a pipeline that fails silently is worse than one that does not exist, so failure callbacks should reach a channel a human reads, with the DAG, the task and the run id.",
   "code": r'''default_args = {
    "retries": 2, "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True, "max_retry_delay": timedelta(minutes=30),
    "on_failure_callback": alert,       # posts dag, task and run id
}
# a task that must not retry: wrong data is not a transient error
validate = PythonOperator(task_id="validate", python_callable=validate_schema, retries=0)''',
   "lang": "python"},
  {"name": "Deploying: executors, workers and the metadata database",
   "body": "The executor decides where tasks run. LocalExecutor runs them in processes on one machine and is fine for a small deployment. CeleryExecutor spreads them over workers with a broker between them, which adds a queue to operate. KubernetesExecutor starts a pod per task, which gives isolation and per-task resources at the cost of pod startup latency. All of them share the metadata database, which is the component that most often limits a growing installation, and the scheduler, which must parse every DAG file on a loop and will choke on a DAG that makes a network call at import time.",
   "code": r'''# never do work at import time: the scheduler parses this file every few seconds
# bad
rows = db.query("select * from config")          # blocks parsing

# good: the query happens inside a task, at run time
@task
def read_config(): return db.query("select * from config")''',
   "lang": "python"},
  {"name": "Testing and backfills",
   "body": "Two habits make an Airflow deployment survivable. Test the pipeline logic outside Airflow by keeping it in plain functions and calling them with a fixed date, so a transform can be tested in a unit test without a scheduler. And treat backfills as a first class operation: catchup, max_active_runs and the ability to clear a range of task instances are how you reprocess history, and they only work if the tasks are idempotent. A pipeline that cannot be backfilled is a pipeline that cannot recover from a bug in its own transform.",
   "code": r'''# the logic is a function; the DAG is a thin wrapper
def transform(rows, ds): ...
def test_transform_rejects_future_dates():
    assert transform(fixture(), "2026-01-01") == expected

# backfill: re-run a range, one run at a time
# airflow dags backfill -s 2026-01-01 -e 2026-01-07 nightly_report --reset-dagruns''',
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
