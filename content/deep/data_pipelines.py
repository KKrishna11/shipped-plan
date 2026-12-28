# -*- coding: utf-8 -*-
"""Deep page: Data Pipelines."""

from diagrams import chain, steps

PAGE = {
  'title': 'Data Pipelines',
  'standfirst': 'A data pipeline is a set of jobs that move data from where it is produced to where it is used, on a schedule, without a human in the middle. The interesting part is not the movement. It is what happens on the day a job runs twice, a source arrives late, a column changes type, or a job stops and nobody notices for six days.',
  'what': {
   'plain': 'A pipeline has sources, stages and a destination. A stage reads something, changes it, and writes something else: extract from an API, land raw files, clean and conform, join, aggregate, load into a warehouse or a table another team reads. Between stages there is a contract, which is a schema plus a promise about freshness and completeness. Orchestration runs the stages in dependency order, retries the ones that fail, and records what happened. The engineering is in making every stage safe to run twice, cheap to re-run for one day, and loud when the data is wrong.',
   'picture': "An e-commerce analytics team has a nightly pipeline: orders and refunds from Postgres, page views from a clickstream bucket, ad spend from three APIs, all landing in a warehouse before 07:00. For eight months it worked. Then a marketing API started returning a 500 for one account at 02:00, the job retried three times, failed, and the alert went to a shared channel nobody read. The dashboard showed yesterday's number, formatted as today's, and the growth team spent a week acting on a stale picture. The pipeline never lied. It just stopped, quietly, in a place nobody was looking.",
   'aside': 'The mental model that keeps you honest: a pipeline is a production system with a contract, and its failure mode is silence. Everything here is about making the silence impossible and the rerun boring.',
  },
  'why': {
   'problem': "Every company with more than one system has data that needs to move between them, and the movement has properties that a script does not: it runs on a schedule, it must be re-runnable for a past date, it feeds other people's decisions, and it breaks in ways that look like success. Doing it by hand is a person running a notebook, which works until that person is on leave and the numbers are due.",
   'before': 'Before pipelines, the warehouse was loaded by a stored procedure at midnight, or an analyst exported a CSV, or a BI tool queried the production database directly and took it down at month end. Each of those is a pipeline with no owner, no retries, no tests and no record. The modern version separates the movement from the transformation, keeps the raw data, and treats each stage as a job with a contract, which is what makes it debuggable when the number is wrong.',
   'aside': 'In an interview, the questions that separate people are about reruns, late data, and how you know the pipeline is healthy. Nobody is impressed by a DAG diagram. Everybody is impressed by an answer about idempotency.',
  },
  'concepts': [
   {
    'name': 'Stages and contracts: the shape of a pipeline',
    'body': 'A pipeline is a chain of stages, and every boundary between two stages is a contract with four parts: the schema, the grain, a freshness promise and a completeness promise. Landing raw data unchanged in a bronze layer, conforming it in silver and aggregating it in gold is the same idea under three names. Keep the original so a bug can be rebuilt from it, make the cleaned version the one everything else reads, and let the business-facing layer be derived and disposable. The grain is the part people get wrong. A table that is one row per order in one job and one row per order line in the next produces double counted revenue that looks plausible, joins cleanly, and never raises an error, because both tables are valid SQL. The same happens in reverse when a job aggregates to one row per day and the next stage still expects order level rows: the join fans out silently. Write the grain beside the job as a declared key, check uniqueness on it on every run, and put the check in the job rather than in a notebook. The mistake it prevents is the revenue number that doubles when the line items table starts arriving with two lines per order. The listing declares the contract for each layer and checks the grain of every row.',
    'code': 'from collections import Counter\n\n\nclass Contract:\n    """What a stage promises the next stage: columns, grain, freshness."""\n\n    def __init__(self, name, columns, grain, freshness_minutes):\n        self.name = name\n        self.columns = columns          # the schema the stage writes\n        self.grain = grain              # the columns that must be unique together\n        self.freshness_minutes = freshness_minutes\n\n    def check(self, rows):\n        problems = []\n        for row in rows:\n            missing = set(self.columns) - set(row)\n            if missing:\n                problems.append(f"row missing {sorted(missing)}")\n        keys = Counter(tuple(row[c] for c in self.grain) for row in rows)\n        for key, count in keys.items():\n            if count > 1:\n                problems.append(f"grain violated at {key}: {count} rows")\n        return problems\n\n\nBRONZE = Contract("bronze.orders_raw", columns={"page_id", "payload"},\n                  grain=("page_id",), freshness_minutes=60)\nSILVER = Contract("silver.orders", columns={"order_id", "customer_id", "cents"},\n                  grain=("order_id",), freshness_minutes=120)\nGOLD = Contract("gold.daily_revenue", columns={"ds", "country", "cents"},\n                grain=("ds", "country"), freshness_minutes=180)\n\n# the grain mistake: one order, two order lines, and the job writes both\nbronze_pages = [{"page_id": "p1", "payload": \'{"page": 1, "orders": 42}\'}, {"page_id": "p2", "payload": \'{"page": 1, "orders": 42}\'}]\nsilver_rows = [\n    {"order_id": "o_1", "customer_id": "c_9", "cents": 4990},\n    {"order_id": "o_1", "customer_id": "c_9", "cents": 1490},   # a second line, same order\n    {"order_id": "o_2", "customer_id": "c_4", "cents": 2100},\n]\ngold_rows = [\n    {"ds": "2026-12-27", "country": "IN", "cents": 8580},\n    {"ds": "2026-12-27", "country": "IN", "cents": 8580},      # a rerun appended it\n]\n\nfor contract, rows in ((BRONZE, bronze_pages), (SILVER, silver_rows), (GOLD, gold_rows)):\n    print(contract.name, contract.check(rows) or "contract holds")',
    'lang': 'python',
   },
   {
    'name': 'Batch, micro-batch or streaming: choosing on purpose',
    'body': 'Batch runs on a schedule and processes a period: cheap, simple, trivially re-runnable for one date, and hours behind. Streaming processes each event as it arrives: seconds behind, and it brings state, ordering, late data and a much harder rerun story. Micro-batch is the middle, every few minutes, which covers most product analytics. The decision is not fashion, it is the decision the business makes with the data. A daily settlement file needs batch, because the file itself is daily. A fraud check at checkout needs streaming, because a decision five minutes late is a decision after the card was charged. A dashboard that refreshes hourly is fine on a fifteen minute micro-batch. Two costs belong in the choice and are usually left out. Latency is not free: streaming buys you a stateful system with checkpoints, watermarks and a replay plan to maintain, for freshness nobody asked for. And freshness is not the same as correctness: a streaming pipeline that is ninety seconds behind but silently drops late events is worse than a batch job that is six hours behind and complete. Write the requirement as a number, the p95 age of the newest row when someone looks at it, and let that number pick the mode. The mistake it prevents is a Kafka cluster and a watermark policy for a report that is read once a day. The listing measures the age each mode delivers against a stated requirement.',
    'code': 'from statistics import quantiles\n\n\ndef age_at_read(arrival_minutes, read_at_minutes):\n    """How old is the newest row a reader sees, in minutes."""\n    visible = [a for a in arrival_minutes if a <= read_at_minutes]\n    return read_at_minutes - max(visible) if visible else None\n\n\nevents = list(range(0, 24 * 60, 7))            # one event every 7 minutes, for a day\nreaders = [7 * 60 + 4, 9 * 60 + 38, 18 * 60 + 52]   # when a human actually opens the dashboard\n\n\ndef batch_ages(events, readers, run_hour=2):\n    """Batch at 02:00: the newest row is yesterday\'s run until the next one."""\n    out = []\n    for read in readers:\n        runs = [h * 60 for h in range(0, 24, 24) if h * 60 <= read] or [0]\n        last_run = max(run for run in runs if run <= read)\n        visible = [e for e in events if e <= last_run]\n        out.append(read - max(visible))\n    return out\n\n\ndef micro_batch_ages(events, readers, every=15):\n    out = []\n    for read in readers:\n        windows = [w for w in range(0, read + 1, every)]\n        landed = [w + every for w in windows if w + every <= read]     # window closes, then writes\n        visible = [e for e in events if e <= max(landed)]\n        out.append(read - max(visible))\n    return out\n\n\nstreaming = [0, 0, 0]                            # processed on arrival, so age is the pipeline lag\nfor mode, ages in (("batch 02:00", batch_ages(events, readers)),\n                   ("micro-batch 15m", micro_batch_ages(events, readers)),\n                   ("streaming", streaming)):\n    print(f"{mode:16s} ages at read: {ages} minutes")\n\nrequirement = 60                                 # the dashboard promises under an hour\nprint("micro-batch meets it:", max(micro_batch_ages(events, readers)) <= requirement)\nprint("batch meets it:", max(batch_ages(events, readers)) <= requirement)\nprint("p95 age micro-batch:", round(quantiles(micro_batch_ages(events, readers), n=20)[-1]))',
    'lang': 'python',
   },
   {
    'name': 'Orchestration: dependencies, retries and backfills',
    'body': 'An orchestrator does three things: it runs tasks in dependency order, it retries the ones that fail, and it records what ran, when, with which parameters. Airflow, Dagster, Prefect and Argo differ in how they express dependencies and whether they model tasks or assets, not in that core. The design decisions that matter are about the unit of work. A task small enough to retry without redoing an hour is worth more than any scheduler feature. A DAG that takes the logical date as a parameter, rather than reading a global clock, makes a backfill the same code with a different argument instead of a second script that drifts from the first. Retries need a bound and a backoff, because a task retrying a failing API every second for an hour is a denial of service you are paying for, and because a permanent failure retried ten times delays every downstream task. Concurrency limits matter as much: a backfill that fans out over two years of daily runs at once will saturate the warehouse and slow the production schedule that shares it, which is why catchup and max_active_runs exist. The mistake it prevents is the backfill nobody can run because the job hardcodes yesterday. The listing runs a dependency graph with a bounded retry and a three day backfill.',
    'code': 'import time\nfrom collections import defaultdict\n\n\nclass Task:\n    def __init__(self, name, fn, needs=(), retries=2):\n        self.name, self.fn, self.needs, self.retries = name, fn, tuple(needs), retries\n\n\ndef run_graph(tasks, ds, log):\n    """Dependency order, bounded retry with backoff, and the date passed in."""\n    done = {}\n    pending = list(tasks)\n    while pending:\n        ready = [t for t in pending if all(n in done for n in t.needs)]\n        if not ready:\n            raise RuntimeError(f"cycle or missing dependency: {[t.name for t in pending]}")\n        for task in ready:\n            for attempt in range(1, task.retries + 2):\n                try:\n                    done[task.name] = task.fn(ds)\n                    log.append((ds, task.name, "ok", attempt))\n                    break\n                except Exception as error:                      # noqa: BLE001\n                    log.append((ds, task.name, f"fail: {error}", attempt))\n                    if attempt == task.retries + 1:\n                        raise\n                    time.sleep(0.001 * 2 ** attempt)            # 2ms, 4ms, 8ms\n            pending.remove(task)\n    return done\n\n\nattempts = defaultdict(int)\n\n\ndef extract(ds):\n    return {"ds": ds, "rows": 1200}\n\n\ndef transform(ds, **_):\n    attempts[ds] += 1\n    if ds == "2026-12-26" and attempts[ds] == 1:\n        raise TimeoutError("warehouse lock")        # transient: the retry succeeds\n    return {"ds": ds, "rows": 1200}\n\n\ndef check(ds, **_):\n    return {"ds": ds, "passed": True}\n\n\ntasks = [\n    Task("extract", extract),\n    Task("transform", transform, needs=("extract",)),\n    Task("check", check, needs=("transform",)),\n]\n\nlog = []\nfor ds in ("2026-12-25", "2026-12-26", "2026-12-27"):      # the backfill is a loop over dates\n    result = run_graph(tasks, ds, log)\n    print(ds, "finished:", result["check"])\n\nfor entry in log:\n    print("  ", entry)',
    'lang': 'python',
   },
   {
    'name': 'Idempotency: the only way a rerun is safe',
    'body': 'A job is idempotent when running it twice for the same period leaves the same result as running it once. That one property is what makes retries, backfills, a rerun after a bug fix, and a deploy at 01:59 all safe, which is why it is worth more than any orchestration feature. There are three ways to get it. Overwrite the partition: write into a date partition and replace it whole, so the second run replaces its own output and nothing accumulates. Merge on a key: upsert by primary key with a deterministic rule for which version wins, usually the greatest updated_at, with a tiebreak on ingestion time so two identical timestamps still resolve one way. Or deduplicate downstream: keep the append, and read through a window function that keeps one row per event id, which is the version you write when you do not control the write. What does not work is a plain insert, which is what most first pipelines do and what produces the double counted rows nobody notices until a revenue number is wrong. Two subtleties decide whether the property really holds. The write must be atomic per partition or the rerun can leave half the old data beside half the new, and a merge must be deterministic or two runs disagree about the winner. The proof is not a code review: run the job twice for one date and compare a fingerprint, a count and a checksum over the key, and fail the job when they differ. The mistake it prevents is the retried job that doubled the day. The listing runs an append and a merge over the same rows twice and compares fingerprints.',
    'code': 'import hashlib\n\n\ndef fingerprint(rows):\n    body = "".join(sorted(f"{r[\'order_id\']}:{r[\'cents\']}" for r in rows))\n    return hashlib.sha256(body.encode()).hexdigest()[:12]\n\n\ndef append(table, rows):\n    table.extend(rows)                              # the version that is not idempotent\n\n\ndef merge(table, rows):\n    by_key = {r["order_id"]: r for r in table}\n    for row in rows:\n        current = by_key.get(row["order_id"])\n        if current is None or row["updated_at"] > current["updated_at"]:\n            by_key[row["order_id"]] = row\n    table[:] = list(by_key.values())\n\n\nbatch = [\n    {"order_id": "o_1", "cents": 4990, "updated_at": "2026-12-27T10:00"},\n    {"order_id": "o_2", "cents": 2100, "updated_at": "2026-12-27T10:05"},\n]\n\nfor name, write in (("append", append), ("merge", merge)):\n    table = []\n    write(table, batch)\n    once = fingerprint(table)\n    write(table, batch)                              # the retry the orchestrator just did\n    twice = fingerprint(table)\n    print(f"{name:6s} rows={len(table):2d} once={once} twice={twice} "\n          f"idempotent={once == twice}")\n\n# the update case: a late change arrives after the first load\nmerge(table, [{"order_id": "o_1", "cents": 4500, "updated_at": "2026-12-27T12:00"}])\nprint("after the late update:", {r["order_id"]: r["cents"] for r in table})\n\n# the check to put in the job, not in a notebook\ndef assert_idempotent(write, rows, label):\n    table = []\n    write(table, rows)\n    first = (len(table), fingerprint(table))\n    write(table, rows)\n    second = (len(table), fingerprint(table))\n    assert first == second, f"{label} is not idempotent: {first} then {second}"\n    return first\n\n\nprint("proved:", assert_idempotent(merge, batch, "merge"))\ntry:\n    assert_idempotent(append, batch, "append")\nexcept AssertionError as error:\n    print("caught:", error)',
    'lang': 'python',
   },
   {
    'name': 'Incremental loads: watermarks, lookbacks and late data',
    'body': "A full load every night is simple and stops being possible at some size, so the job keeps a high watermark, the maximum updated_at it has seen, and asks for everything after it. Two things break that. Late arriving rows carry an updated_at before the watermark, so a strict incremental read never sees them again and the correction is lost; the fix is a lookback window subtracted from the watermark plus an upsert instead of an append, so a row that arrives late replaces the wrong value rather than being skipped. The upsert then needs a winner rule that survives a backdated timestamp, which is why the version column should be monotonic, a revision or a log sequence number, and updated_at is only the tiebreak. And time zones and clock skew between the source and the job shift the window by hours or by a day, which looks like data loss for the first few hours of every day; store the watermark with its zone and compare in UTC. Deletes are the third hole: a row that disappears from the source has no updated_at to read, so it stays in the warehouse forever, and the only honest fixes are a soft delete column, a periodic full reconciliation, or change data capture. CDC is the alternative design: read the database's write-ahead log instead of polling the table, which catches inserts, updates and deletes in order at the cost of a connector, an ordering problem and schema changes delivered as events. The mistake it prevents is the order whose refund was recorded an hour late and never reached the warehouse, so the dashboard kept reporting revenue that had been returned. The listing runs a strict watermark and a lookback watermark over the same late row.",
    'code': 'from datetime import datetime, timedelta\n\n\n# what the source held when the job ran at 09:30\nORIGINAL = [\n    {"order_id": "o_1", "cents": 4990, "updated_at": "2026-12-27T09:00", "rev": 1},\n    {"order_id": "o_2", "cents": 2100, "updated_at": "2026-12-27T09:30", "rev": 1},\n]\n\n# a refund written to the source at 09:50, stamped with the business date 09:20.\n# backdated, so the watermark never sees it and updated_at cannot rank it\nLATE = {"order_id": "o_2", "cents": 700, "updated_at": "2026-12-27T09:20", "rev": 2}\n\n\ndef incremental(source, watermark, lookback_minutes):\n    start = watermark - timedelta(minutes=lookback_minutes)\n    return [r for r in source if datetime.fromisoformat(r["updated_at"]) >= start]\n\n\ndef load(rows, table=None):\n    table = dict(table or {})\n    for row in rows:                              # upsert, ranked by the monotonic revision\n        current = table.get(row["order_id"])\n        if current is None or row["rev"] > current["rev"]:\n            table[row["order_id"]] = row\n    return table\n\n\ntable = load(ORIGINAL)\nwatermark = datetime.fromisoformat(max(r["updated_at"] for r in ORIGINAL))\nprint("after the 09:30 run:", {k: v["cents"] for k, v in table.items()},\n      "| watermark", watermark.time())\n\nSOURCE_NOW = ORIGINAL + [LATE]                     # the refund is visible at 09:50\nfor label, lookback in (("strict", 0), ("6h lookback", 360)):\n    caught = incremental(SOURCE_NOW, watermark, lookback)\n    merged = load(caught, table)\n    print(f"{label:12s} read {len(caught)} rows -> o_2 cents = {merged[\'o_2\'][\'cents\']}")\n\n# ranking by updated_at instead of rev loses the correction even when it is read\nby_timestamp = {r["order_id"]: r for r in sorted(SOURCE_NOW, key=lambda r: r["updated_at"])}\nprint("ranked by updated_at, o_2 keeps:", by_timestamp["o_2"]["cents"])\n\n# the watermark is stored with its zone, so a job in another zone compares in UTC\nprint("watermark stored as:", watermark.isoformat() + "+00:00")\n\n# the hole a watermark cannot close: a deleted row has no updated_at to read\nsource_after_delete = [r for r in ORIGINAL if r["order_id"] != "o_1"]\nprint("warehouse still holds:", sorted(load(source_after_delete, table)),\n      "| source now holds:", sorted(r["order_id"] for r in source_after_delete))',
    'lang': 'python',
   },
   {
    'name': 'Data quality checks that fail the run',
    'body': "A check that logs a warning is a check nobody reads, so the useful ones are the ones that stop the pipeline before a bad number reaches a dashboard. Five cover most real incidents. Freshness, the age of the newest row against the promise the table makes. Volume, today's row count against a band around the same weekday last week, which catches the source that returned zero rows and the one that returned everything twice. Uniqueness on the grain key, which catches the join fan out and the double load. Completeness on the columns the business actually uses, because a nullable column that is suddenly ninety percent null is a broken join upstream rather than a business change. And distribution drift, a mean or a share that moved beyond a threshold, which is the only one that catches a change of meaning under the same name. Freshness and volume catch more incidents than any statistical test, because most pipeline failures are not subtle. Two rules make the checks useful rather than decorative. The threshold lives in code with a comment saying why, so nobody widens it during an incident without leaving a trace. And the failure names the table, the check and the numbers, so the alert is a diagnosis rather than a page to a person who has to start looking. The mistake it prevents is the empty load that replaced a good partition, because an empty write is indistinguishable from a successful one unless something counts rows. The listing runs the five checks over a table with two planted faults.",
    'code': 'from datetime import datetime\nfrom statistics import mean\n\n\nclass CheckFailed(Exception):\n    pass\n\n\nYESTERDAY_SAME_WEEKDAY = 4                  # same weekday last week, same scale\nTODAY = [\n    {"order_id": "o_1", "cents": 4990, "country": "IN", "ingested_at": "2026-12-27T02:10"},\n    {"order_id": "o_1", "cents": 1490, "country": "IN", "ingested_at": "2026-12-27T02:10"},\n    {"order_id": "o_3", "cents": 2100, "country": None, "ingested_at": "2026-12-27T02:10"},\n]\n\n\ndef check_volume(rows, reference, band=0.5):\n    low, high = reference * (1 - band), reference * (1 + band)\n    if not low <= len(rows) <= high:\n        raise CheckFailed(f"volume {len(rows)} outside {low:.0f}-{high:.0f} (same weekday last week)")\n\n\ndef check_unique(rows, key="order_id"):\n    seen = set()\n    for row in rows:\n        if row[key] in seen:\n            raise CheckFailed(f"duplicate {key}={row[key]}")\n        seen.add(row[key])\n\n\ndef check_complete(rows, column, max_null_share=0.01):\n    nulls = sum(1 for r in rows if r.get(column) in (None, ""))\n    share = nulls / len(rows)\n    if share > max_null_share:\n        raise CheckFailed(f"{column} is {share:.0%} null, allowed {max_null_share:.0%}")\n\n\ndef check_drift(rows, column, reference_mean, max_shift=0.25):\n    current = mean(r[column] for r in rows)\n    shift = abs(current - reference_mean) / reference_mean\n    if shift > max_shift:\n        raise CheckFailed(f"{column} mean moved {shift:.0%} from {reference_mean}")\n\n\ndef check_freshness(rows, now, max_age_minutes=360):\n    newest = max(r["ingested_at"] for r in rows)\n    age = (now - __import__("datetime").datetime.fromisoformat(newest)).total_seconds() / 60\n    if age > max_age_minutes:\n        raise CheckFailed(f"newest row is {age:.0f} minutes old, promised {max_age_minutes}")\n\n\nCHECKS = [\n    ("volume", lambda: check_volume(TODAY, YESTERDAY_SAME_WEEKDAY)),\n    ("unique", lambda: check_unique(TODAY)),\n    ("complete", lambda: check_complete(TODAY, "country")),\n    ("drift", lambda: check_drift(TODAY, "cents", reference_mean=4200)),\n]\n\nfailed = []\nfor name, check in CHECKS:\n    try:\n        check()\n        print(f"{name:9s} pass")\n    except CheckFailed as error:\n        print(f"{name:9s} FAIL: {error}")\n        failed.append(name)\n\nprint("the run stops here:", bool(failed), failed)',
    'lang': 'python',
   },
   {
    'name': 'Schema evolution: a contract with the people downstream',
    'body': "The moment another team reads your table, its schema is a contract, and the pipeline is the thing that breaks it. The safe changes are additive: a new nullable column, a wider numeric type, a new partition value. The breaking ones are a rename, a type change that loses precision, a dropped column, a grain change, and a changed meaning under the same name, which is the worst of them because nothing errors at all. Modern table formats make additive change easy with schema evolution on write, and that setting is right for the bronze layer, where the job's job is to land what arrived. It is a risk at the gold layer, because a source that adds a column can silently change a select star and a downstream consumer that reads by position rather than by name. So declare the schema where it matters, fail on an unexpected column in the layer that other people read, and version the dataset when the meaning changes rather than when the columns do. Renames deserve their own habit: add the new column, write both for a deprecation window, publish the date the old one goes, then drop it. The mistake it prevents is the field renamed on a Tuesday that reaches a consumer as null and is discovered by the team that owns the downstream report a week later. The listing classifies a set of schema changes as compatible or breaking before they ship.",
    'code': 'def classify(old, new):\n    """old/new: {column: type}. Returns (compatible, [reasons])."""\n    reasons, compatible = [], True\n    for column, kind in old.items():\n        if column not in new:\n            reasons.append(f"removed {column}")\n            compatible = False\n        elif new[column] != kind:\n            reasons.append(f"type of {column}: {kind} -> {new[column]}")\n            compatible = False\n    for column in new.keys() - old.keys():\n        reasons.append(f"added {column} ({new[column]})")     # additive: report, do not block\n    return compatible, reasons\n\n\nBASE = {"order_id": "string", "cents": "int64", "ds": "date"}\nCHANGES = {\n    "add a nullable discount code": {**BASE, "discount_code": "string"},\n    "widen cents to decimal": {**BASE, "cents": "decimal(12,2)"},\n    "rename cents": {"order_id": "string", "amount_cents": "int64", "ds": "date"},\n    "drop ds": {"order_id": "string", "cents": "int64"},\n}\n\nfor label, candidate in CHANGES.items():\n    ok, reasons = classify(BASE, candidate)\n    print(f"{label:28s} {\'compatible\' if ok else \'BREAKING\':10s} {reasons}")\n\n# the guard at the boundary other teams read: a surprise column fails the run\nEXPECTED = {"order_id", "ds", "country", "cents"}\n\ndef guard(columns, expected=EXPECTED):\n    unexpected = set(columns) - expected\n    missing = expected - set(columns)\n    if unexpected or missing:\n        raise AssertionError(f"schema drift: unexpected {sorted(unexpected)}, missing {sorted(missing)}")\n    return "contract holds"\n\nprint(guard(["order_id", "ds", "country", "cents"]))\ntry:\n    print(guard(["order_id", "ds", "country", "cents", "discount_code"]))\nexcept AssertionError as error:\n    print("caught:", error)',
    'lang': 'python',
   },
   {
    'name': 'Observability: freshness, volume, lineage and the silent stop',
    'body': "A pipeline that stops is not a pipeline that errors, and most incidents that matter are silent. The job ran and wrote zero rows. The source changed and the join now matches nothing. The schedule stopped firing after a deploy changed the cron, and the table has not been touched in six days while every dashboard kept formatting the last good number as today's. Three monitors catch nearly all of it, and each is a query rather than a product. Freshness, the age of the newest row against the promise the table makes, per table rather than per pipeline. Volume, the row count against the same weekday last week, with a band wide enough to ignore a promotion. And run status, the count of successful runs per pipeline per day, which catches the schedule that stopped firing, the failure that never alerted, and the run that finished in two seconds because it processed nothing. Lineage is what turns a red number into a diagnosis: knowing which upstream table and which job produced a figure is the difference between a ten minute fix and a day of guessing, and it is worth emitting the edges from the job itself while the dependency is still in code. The mistake it prevents is the week the growth team acted on a stale picture that looked plausible. The listing runs the three monitors over a table that stopped updating.",
    'code': 'from datetime import datetime, timedelta\n\n\nNOW = datetime.fromisoformat("2026-12-27T09:00")\nPROMISE_MINUTES = 360\n\nTABLES = {\n    "gold.daily_revenue": [\n        {"ds": "2026-12-21", "ingested_at": "2026-12-21T02:14", "cents": 8_580_000},\n        {"ds": "2026-12-20", "ingested_at": "2026-12-20T02:09", "cents": 8_120_000},\n    ],\n    "silver.orders": [\n        {"ds": "2026-12-27", "ingested_at": "2026-12-27T02:10", "cents": 4_990},\n        {"ds": "2026-12-26", "ingested_at": "2026-12-26T02:11", "cents": 4_990},\n    ],\n}\n\nRUNS = {\n    "daily_revenue": [("2026-12-21", "success"), ("2026-12-20", "success")],\n    "orders": [("2026-12-27", "success"), ("2026-12-26", "success")],\n}\n\n\ndef freshness(table, rows):\n    newest = max(datetime.fromisoformat(r["ingested_at"]) for r in rows)\n    age = int((NOW - newest).total_seconds() // 60)\n    return age, age > PROMISE_MINUTES\n\n\ndef volume(rows):\n    by_day = {}\n    for row in rows:\n        by_day.setdefault(row["ds"], 0)\n        by_day[row["ds"]] += 1\n    days = sorted(by_day)\n    if len(days) < 2:\n        return days[-1], None, False\n    latest, previous = by_day[days[-1]], by_day[days[-2]]\n    inside = 0.7 * previous <= latest <= 1.3 * previous\n    return days[-1], previous, inside\n\n\ndef stopped(pipeline, runs, now=NOW):\n    last = max(date for date, status in runs if status == "success")\n    return last, (now.date() - datetime.fromisoformat(last).date()).days\n\n\nfor table, rows in TABLES.items():\n    age, stale = freshness(table, rows)\n    day, previous, inside = volume(rows)\n    print(f"{table:20s} newest {age:5d} min old  stale={stale}  "\n          f"volume {day}: {previous} -> latest within band={inside}")\n\nfor pipeline, runs in RUNS.items():\n    last, days = stopped(pipeline, runs)\n    print(f"{pipeline:15s} last success {last} ({days} days ago) silent={days > 1}")\n\n# lineage as edges the job emits, so the question has an answer without a meeting\nLINEAGE = {\n    "silver.orders": ["bronze.orders_raw"],\n    "gold.daily_revenue": ["silver.orders", "bronze.ad_spend"],\n}\n\n\ndef upstream(table, seen=None):\n    seen = seen or []\n    for parent in LINEAGE.get(table, []):\n        if parent not in seen:\n            seen.append(parent)\n            upstream(parent, seen)\n    return seen\n\n\nprint("gold.daily_revenue depends on:", upstream("gold.daily_revenue"))\nprint("a 6 day old table with no failed run is the incident nobody alerts on:",\n      stopped("daily_revenue", RUNS["daily_revenue"])[1] >= 6)',
    'lang': 'python',
   },
   {
    'name': 'Dead letter queues: where a bad record goes instead of stopping the run',
    'body': 'A pipeline fails at two levels and the fix is different for each. A job level failure, the database is down, the credentials expired, the disk is full, deserves a retry and then an alert, because nothing about the data is wrong. A row level failure, one order with a malformed date, one currency code nobody has seen, one product id that no longer exists, should not stop the other two million rows and should not be retried either, because it will fail identically every time. The pattern that handles the second is a quarantine: write the offending row, unchanged, to a dead letter table beside the reason and the batch id, count it, and continue. That converts a stopped pipeline into a partial load with a known number of exceptions, which is a much better state to be in at 03:00. Three things make the quarantine real rather than a bin. An alert on its depth, because a quarantine nobody looks at is data loss with extra steps. A replay path, a job that reads the dead letters after the parser is fixed and pushes them back through the same transform, idempotent on the row key. And a schema that keeps the original payload, so the row can be repaired without re-reading the source that has since moved on. The rule of thumb is to quarantine on data, alert on infrastructure, and never let a single row hold the partition. The mistake it prevents is the one bad date format that halted the nightly load for three days while everyone assumed the source was down. The listing routes four rows through a quarantine and replays it after the fix.',
    'code': 'from dataclasses import dataclass, field\nfrom datetime import datetime\n\n\n@dataclass\nclass DeadLetter:\n    batch_id: str\n    payload: dict\n    reason: str\n    attempts: int = 1\n    replayed: bool = False\n\n\n@dataclass\nclass Quarantine:\n    letters: list = field(default_factory=list)\n\n    def add(self, batch_id, payload, reason):\n        self.letters.append(DeadLetter(batch_id, payload, reason))\n\n    def depth(self):\n        return sum(1 for letter in self.letters if not letter.replayed)\n\n    def by_reason(self):\n        counts = {}\n        for letter in self.letters:\n            if not letter.replayed:\n                counts[letter.reason] = counts.get(letter.reason, 0) + 1\n        return counts\n\n\ndef parse_date(value):\n    """The parser the source changed under: it now emits ISO, not DD/MM/YYYY."""\n    try:\n        return datetime.strptime(value, "%Y-%m-%d").date().isoformat()\n    except (TypeError, ValueError):\n        raise ValueError(f"unparseable date {value!r}")\n\n\ndef transform(rows, quarantine, batch_id):\n    good, rejected = [], 0\n    for row in rows:\n        try:\n            good.append({**row, "ordered_on": parse_date(row["ordered_on"])})\n        except ValueError as error:\n            quarantine.add(batch_id, row, str(error))     # keep the row, keep going\n            rejected += 1\n    return good, rejected\n\n\nBATCH = [\n    {"order_id": "o_1", "ordered_on": "2026-12-26"},\n    {"order_id": "o_2", "ordered_on": "26/12/2026"},\n    {"order_id": "o_3", "ordered_on": None},\n    {"order_id": "o_4", "ordered_on": "2026-12-27"},\n]\n\nq = Quarantine()\ngood, rejected = transform(BATCH, q, batch_id="run-2026-12-27")\nprint(f"loaded {len(good)} rows, quarantined {rejected}, and the run finished")\nprint("depth:", q.depth(), "| by reason:", q.by_reason())\n\n\n# the fix lands, then the replay pushes the same rows through the same parser\ndef fix(payload):\n    value = payload["ordered_on"]\n    if isinstance(value, str) and "/" in value:\n        day, month, year = value.split("/")\n        return {**payload, "ordered_on": f"{year}-{month}-{day}"}\n    return payload\n\n\ndef replay(quarantine, fix):\n    fixed, still_bad = [], []\n    for letter in list(quarantine.letters):      # a snapshot: a replay must not grow the list\n        if letter.replayed:\n            continue\n        payload = fix(letter.payload)\n        try:\n            fixed.append({**payload, "ordered_on": parse_date(payload["ordered_on"])})\n            letter.replayed = True\n        except ValueError as error:\n            still_bad.append(str(error))\n    return fixed, still_bad\n\n\nreplayed, still_bad = replay(q, fix)\nprint("replayed:", replayed)\nprint("still failing after the fix:", still_bad)\nprint("still quarantined (the null date needs a human):", q.depth(), q.by_reason())',
    'lang': 'python',
   },
   {
    'name': 'Metadata and catalog: the pipeline that can explain itself',
    'body': 'Every pipeline produces two kinds of metadata and most teams keep only the first. Technical metadata is what the run needs: the schema, the partitions written, the row counts, the watermark, the run id and status, the commit that produced it. Business metadata is what a person needs: who owns the table, what one row means, which question it answers, the freshness it promises and who to ask when it is wrong. A catalog is the place both live together, and the value is not the search box. It is that the question a new analyst asks in week one, where does this revenue number come from, has an answer that is not a meeting. Lineage is the part that pays for itself: column level lineage from source to dashboard tells you what breaks when a source column changes, and it turns a red dashboard into a list of candidate causes. Emit the edges from the job rather than drawing them by hand, because a hand drawn diagram is wrong within a sprint. Two habits make the catalog survive. Declare the owner and the grain in the same file as the job, so the doc cannot drift from the code. And write the definition of a metric once, in the catalog, with the SQL it refers to, because two teams defining revenue differently is a data incident that looks like a bug in a pipeline. The mistake it prevents is the analyst who rebuilt a number from the raw tables because nobody could tell them the official one existed. The listing builds the graph and answers the two questions a catalog exists for.',
    'code': 'TABLES = {\n    "bronze.orders_raw": {"owner": "data-platform", "grain": "one row per API page",\n                          "upstream": [], "freshness_minutes": 60},\n    "silver.orders": {"owner": "data-platform", "grain": "one row per order",\n                      "upstream": ["bronze.orders_raw"], "freshness_minutes": 120},\n    "gold.daily_revenue": {"owner": "finance-analytics", "grain": "one row per day per country",\n                           "upstream": ["silver.orders", "bronze.ad_spend"],\n                           "freshness_minutes": 180},\n    "bronze.ad_spend": {"owner": "marketing-data", "grain": "one row per campaign per day",\n                        "upstream": [], "freshness_minutes": 720},\n}\n\nMETRICS = {\n    "revenue": {"table": "gold.daily_revenue", "owner": "finance-analytics",\n                "definition": "sum of captured cents on orders that reached paid, net of refunds"},\n}\n\n\ndef walk(table, seen=None):\n    seen = seen if seen is not None else []\n    for parent in TABLES.get(table, {}).get("upstream", []):\n        if parent not in seen:\n            seen.append(parent)\n            walk(parent, seen)\n    return seen\n\n\ndef downstream(table):\n    return [child for child, meta in TABLES.items() if table in meta["upstream"]]\n\n\nprint("upstream of gold.daily_revenue:", walk("gold.daily_revenue"))\nprint("a change to silver.orders breaks:", downstream("silver.orders"))\n\nfor name, table in TABLES.items():\n    print(f"{name:20s} owner={table[\'owner\']:18s} grain={table[\'grain\']}")\n\n# the metric definition is one row in the catalog, so nobody rebuilds it\ndef explain(metric):\n    meta = METRICS[metric]\n    table = TABLES[meta["table"]]\n    return {"definition": meta["definition"], "built_from": meta["table"],\n            "owner": meta["owner"], "promised_freshness": f"{table[\'freshness_minutes\']} min"}\n\n\nprint(explain("revenue"))\n\n# the check a catalog makes possible: every table other tables read has an owner\norphans = [name for name in TABLES if not TABLES[name]["owner"]]\nprint("tables with no owner:", orphans or "none")',
    'lang': 'python',
   },
   {
    'name': 'Security and PII: what a pipeline is allowed to carry',
    'body': 'A pipeline is where personal data spreads, because every stage copies and every copy needs the same protection. The discipline starts at ingest with three questions. Is this column personal data, and under which rule: an email and a phone number are identifiers, a card number is regulated, a free text field is where people put things nobody classified. Does the stage need it at all, because the cheapest protection is not carrying a column past the join that needed it, and a warehouse table with no email in it cannot leak one. And who is allowed to read the result, because row level and column level access are cheaper to enforce in the warehouse than in every dashboard. The mechanics that make it work: tokenise or hash identifiers at the bronze boundary when downstream only needs to join on them, mask the last digits rather than dropping the column when support needs to recognise a card, encrypt in transit and at rest, keep secrets in a secret manager rather than a job config, and keep PII out of logs, out of error messages and out of test fixtures, which is where it leaks most often because a stack trace feels internal. Deletion is the part pipelines get wrong: a request to delete a person must reach every layer including the raw one, and an append only raw layer cannot delete, so either the raw layer is keyed by a surrogate id with the mapping held separately, or retention is short enough to make the request finite. The mistake it prevents is the customer email that appeared in an exception message and was indexed by the log platform for a year. The listing classifies columns, masks them and traces a deletion through three layers.',
    'code': 'import hashlib\n\n\nCLASSIFICATION = {\n    "order_id": "public",\n    "email": "personal",\n    "phone": "personal",\n    "card_number": "regulated",\n    "notes": "unclassified",       # free text: treat as personal until proven otherwise\n}\n\nSALT = "per-tenant-salt-from-the-secret-manager"\n\n\ndef tokenise(value):\n    return hashlib.sha256((SALT + value).encode()).hexdigest()[:16]\n\n\ndef mask(value):\n    return "*" * (len(value) - 4) + value[-4:]\n\n\ndef redact(row, policy=None):\n    policy = policy or {"personal": tokenise, "regulated": mask, "unclassified": lambda v: "[redacted]"}\n    out = {}\n    for column, value in row.items():\n        kind = CLASSIFICATION.get(column, "unclassified")\n        out[column] = policy.get(kind, lambda v: v)(value) if value is not None else None\n    return out\n\n\nRAW = {"order_id": "o_1", "email": "asha@example.com", "phone": "+919900000001",\n       "card_number": "4111111111111111", "notes": "call after 6, gate code 4421"}\n\nprint("bronze:", redact(RAW))\n\n# silver keeps only what the join needs: the token, not the identifier\nSILVER_COLUMNS = ["order_id", "email_token"]\nbronze_row = redact(RAW)\nsilver_row = {"order_id": bronze_row["order_id"], "email_token": bronze_row["email"]}\nprint("silver:", {k: silver_row[k] for k in SILVER_COLUMNS})\n\n# deletion has to reach every layer, including the raw one\nLAYERS = {"bronze": [bronze_row], "silver": [silver_row],\n          "gold": [{"ds": "2026-12-27", "country": "IN", "cents": 4990}]}\n\n\ndef delete(layers, key, token):\n    remaining = {}\n    for name, rows in layers.items():\n        kept = [r for r in rows if r.get("email_token", r.get("email")) != token]\n        remaining[name] = len(kept)\n    return remaining\n\n\ntoken = tokenise(RAW["email"])\nprint("rows left after a deletion request:", delete(LAYERS, "email", token))\n\n# the leak that is easiest to miss: the exception message\n\ndef load(row):\n    if not row.get("order_id"):\n        raise ValueError(f"bad row for {row[\'email\']}")     # this lands in the log platform\n\n\ntry:\n    load({"email": "asha@example.com"})\nexcept ValueError as error:\n    print("log line that should never exist:", error)\n    print("log line to ship instead:", "bad row: missing order_id (customer token " + token + ")")',
    'lang': 'python',
   },
  ],
  'worked': [
   {
    'title': 'The pipeline that ran twice and doubled the revenue',
    'problem': 'A daily orders job appends to a table. One night the orchestrator retried after a timeout that had actually succeeded, so the job ran twice for the same day. Revenue on the dashboard doubled for that day, and the number was in a board deck before anyone noticed.',
    'steps': [
     {
      'text': 'Confirm the duplication and its shape, which tells you whether it is a rerun or a join fan out.',
      'code': 'select ds, count(*) as rows, count(distinct order_id) as orders\nfrom silver.orders group by ds order by ds desc limit 3;\n-- 2026-12-27  2,408,826  1,204,413     <- exactly double\n-- 2026-12-26  1,201,004  1,201,004',
      'lang': 'sql',
     },
     {
      'text': 'Read the job. An append with no key is the mechanism, and the retry is only the trigger.',
      'code': '# the job\ndf.write.mode("append").insertInto("silver.orders")\n# a retry of a job that already succeeded appends the same rows again',
      'lang': 'python',
     },
     {
      'text': 'Make the write idempotent by key, so a rerun converges instead of accumulating.',
      'code': 'MERGE INTO silver.orders t USING staged s ON t.order_id = s.order_id\nWHEN MATCHED AND s.updated_at > t.updated_at THEN UPDATE SET *\nWHEN NOT MATCHED THEN INSERT *;\n\n# and for a whole partition, overwrite is simpler than merge\ndf.write.mode("overwrite").option("partitionOverwriteMode", "dynamic") \\\n  .partitionBy("ds").saveAsTable("silver.orders")',
      'lang': 'python',
     },
     {
      'text': 'Prove it with the run twice test, which is the only evidence that matters.',
      'code': "# run for ds=2026-12-27, fingerprint, run again, fingerprint\nselect count(*), sum(crc32(order_id)) from silver.orders where ds='2026-12-27';\n-- 1,204,413  -1883442191\n-- 1,204,413  -1883442191   <- identical after the second run",
      'lang': 'sql',
     },
     {
      'text': 'Add the check that would have caught it in the pipeline, before a human did.',
      'code': 'dupes = spark.sql("select order_id from silver.orders where ds=\'%s\' "\n                   "group by 1 having count(*)>1" % ds).count()\nassert dupes == 0, f"{dupes} duplicate order_id in ds={ds}"',
      'lang': 'python',
     },
    ],
    'final': 'A duplicate found in a count against distinct count, an append replaced by a merge, and a fingerprint test that makes the next rerun provable rather than hopeful.',
   },
   {
    'title': 'The dashboard that was six days stale',
    'problem': 'A growth team makes a decision from a dashboard showing revenue by channel. The numbers look plausible. Someone asks why Saturday looks the same as last Saturday, and it turns out the table has not been updated in six days: the schedule stopped firing after a deployment changed the cron, and nothing failed.',
    'steps': [
     {
      'text': 'Establish the age of the data, which is a query, not an investigation.',
      'code': 'select max(ds) as newest, current_date - max(ds) as days_old from gold.daily_revenue;\n-- 2026-12-21   6',
      'lang': 'sql',
     },
     {
      'text': 'Find out whether the job failed or never ran, because the fix is different.',
      'code': "select run_date, status, count(*) from meta.runs\nwhere pipeline='daily_revenue' and run_date > current_date - 10 group by 1,2 order by 1;\n-- 2026-12-21  success  1\n-- (nothing after that: the schedule stopped, no failure to alert on)",
      'lang': 'sql',
     },
     {
      'text': 'Add a freshness check that fails loudly, tied to the promise the dashboard makes.',
      'code': '# promise: gold.daily_revenue is never more than 26 hours old\nage_hours = spark.sql("select (unix_timestamp() - unix_timestamp(max(ds))) / 3600 h "\n                      "from gold.daily_revenue").first().h\nassert age_hours < 26, f"gold.daily_revenue is {age_hours:.1f}h old"',
      'lang': 'python',
     },
     {
      'text': 'Add the second monitor that catches the schedule rather than the job, because they are different failures.',
      'code': "select pipeline, max(run_date) as last_success from meta.runs\nwhere status='success' group by 1 having max(run_date) < current_date - 1;\n# this is the query that would have fired on day two",
      'lang': 'sql',
     },
     {
      'text': 'Backfill the missing days with the same code and the same parameters, which is the test of whether the pipeline was built for it.',
      'code': 'airflow dags backfill daily_revenue -s 2026-12-22 -e 2026-12-27\n# six runs, each with its own logical date, each idempotent',
      'lang': 'bash',
     },
    ],
    'final': 'A silent stop found in a max(ds) query, two monitors that fail loudly instead of one, and a backfill that was a command rather than a rewrite.',
   },
   {
    'title': 'The backfill that took down the warehouse',
    'problem': 'A bug in a revenue calculation is fixed. The team backfills 90 days to correct history. The backfill runs 90 jobs at once, the warehouse queue saturates, the 06:00 dashboards fail, and the backfill itself takes eleven hours because everything competes.',
    'steps': [
     {
      'text': "Measure what the backfill is asking for: 90 partitions times the per job cost, against the warehouse's concurrency.",
      'code': '# 90 partitions, each about 4 minutes of compute, warehouse allows 8 concurrent\n# 90 / 8 * 4 = 45 minutes if run at a sensible concurrency\n# the run used the default, which was unbounded',
      'lang': 'bash',
     },
     {
      'text': 'Throttle the backfill and give it its own queue, so it cannot starve the scheduled work.',
      'code': 'airflow dags backfill daily_revenue -s 2026-09-28 -e 2026-12-27 \\\n  --max-active-runs 3 --pool backfill_pool\n# the pool is separate from the default pool the nightly jobs use',
      'lang': 'bash',
     },
     {
      'text': 'Make each run cheap and idempotent, so a failure at partition 60 does not mean starting over.',
      'code': '# each run overwrites its own partition, so a retry costs one partition\ndf.write.mode("overwrite").option("partitionOverwriteMode", "dynamic") \\\n  .partitionBy("ds").saveAsTable("gold.daily_revenue")\n# and the backfill can be resumed with -s 2026-11-20',
      'lang': 'python',
     },
     {
      'text': 'Verify the correction, not just the completion, because a backfill that ran is not a backfill that fixed the number.',
      'code': "select ds, sum(revenue) from gold.daily_revenue\nwhere ds between '2026-09-28' and '2026-12-27' group by 1 order by 1 desc limit 3;\n-- compare against the finance ledger for the same days, within 0.5 percent",
      'lang': 'sql',
     },
    ],
    'final': 'A backfill that ran in 50 minutes instead of eleven hours, in its own pool, resumable by partition, with the corrected number checked against the ledger.',
   },
   {
    'title': 'The join that quietly dropped a third of the rows',
    'problem': 'A pipeline joins orders to a country lookup to attribute revenue. A new market goes live with a country code the lookup does not have. The join is an inner join, so those orders disappear. Revenue drops 8 percent, the pipeline is green, and nobody notices for two weeks.',
    'steps': [
     {
      'text': 'Compare row counts before and after the join, which is the check nobody writes until this happens.',
      'code': 'before = spark.sql("select count(*) c from silver.orders where ds=\'2026-12-20\'").first().c\nafter = spark.sql("select count(*) c from gold.orders_country where ds=\'2026-12-20\'").first().c\nprint(before, after, after / before)\n# 1,204,413  1,108,060  0.92',
      'lang': 'python',
     },
     {
      'text': 'Find the unmatched keys, which is a left anti join and takes ten seconds.',
      'code': "select o.country_code, count(*) from silver.orders o\nleft anti join dim.country c on o.country_code = c.code\nwhere o.ds='2026-12-20' group by 1;\n-- AE  96,353     <- a market that went live three weeks ago",
      'lang': 'sql',
     },
     {
      'text': 'Change the join to keep the rows and make the missing dimension visible, rather than silently dropping them.',
      'code': "select o.order_id, coalesce(c.region, 'unknown') as region, o.amount\nfrom silver.orders o\nleft join dim.country c on o.country_code = c.code;",
      'lang': 'sql',
     },
     {
      'text': 'Add the assertion that would have caught it on day one.',
      'code': 'unmatched = spark.sql(f"select count(*) c from silver.orders o left anti join "\n                      f"dim.country c on o.country_code=c.code where o.ds=\'{ds}\'").first().c\nassert unmatched < 0.01 * before, f"{unmatched} unmatched country codes on {ds}"',
      'lang': 'python',
     },
     {
      'text': 'Fix the dimension at the source, and add the new market to the dimension test so the next one fails loudly.',
      'code': "insert into dim.country values ('AE', 'Middle East', 'AE');\n-- and a test: every code in silver.orders exists in dim.country",
      'lang': 'sql',
     },
    ],
    'final': 'An 8 percent drop traced to an inner join and a missing dimension row, a left join that surfaces the gap, and an assertion that fails the run instead of the number.',
   },
  ],
  'mistakes': [
   {
    'title': 'Appending instead of upserting',
    'wrong': 'df.write.mode("append").insertInto("silver.orders")',
    'right': 'MERGE INTO silver.orders t USING staged s ON t.order_id = s.order_id\nWHEN MATCHED THEN UPDATE SET * WHEN NOT MATCHED THEN INSERT *;',
    'why': 'An append makes the job non idempotent: every retry, every backfill and every deploy that overlaps a schedule adds another copy of the same rows. The dashboard doubles, or triples, and the number still looks plausible enough to ship. You find it as a row count that is a multiple of the distinct key count, or as revenue that jumps on the day a retry happened. Write by partition overwrite or merge on a key, and prove it by running the job twice and comparing a fingerprint.',
   },
   {
    'title': 'A watermark with no lookback',
    'wrong': 'rows = read_orders(where=f"updated_at > \'{high}\'")',
    'right': 'rows = read_orders(where=f"updated_at > \'{high - timedelta(hours=6)}\'")\nupsert(rows)          # merge, so the overlap is harmless',
    'why': 'Rows that arrive late, because a source system was down or a batch was replayed, carry an updated_at before the watermark and are never picked up. The table then silently misses them, and no error appears anywhere. You find it as a gap between the source count and the target count that grows over months. Use a lookback window sized to the worst lateness you have seen, write with an upsert so the overlap is harmless, and monitor the ingestion lag as a number.',
   },
   {
    'title': 'Checks that warn instead of failing',
    'wrong': 'if dupes > 0:\n    print(f"warning: {dupes} duplicates")',
    'right': 'if dupes > 0:\n    raise ValueError(f"{dupes} duplicate order_id in ds={ds}")',
    'why': 'A warning in a log nobody reads is the same as no check at all, and it gives the false comfort of having checked. The pipeline continues, the bad number reaches the dashboard, and the check is discovered later in a log file as evidence that someone thought about it. You find it as a table with duplicates and a log line saying there were duplicates. Make the check a failure, route the alert to a person, and keep the threshold in code with the reason it was chosen.',
   },
   {
    'title': 'Select star across a layer boundary',
    'wrong': 'create table gold.daily_revenue as select * from silver.orders_country;',
    'right': 'create table gold.daily_revenue as\nselect ds, country, sum(amount) as revenue from silver.orders_country group by 1, 2;',
    'why': "A select star makes every column of the source part of the destination's schema, so a new column upstream silently appears downstream, and a renamed or retyped column silently breaks the contract with whoever reads the table. It also means the grain is whatever the source happened to be, which is how a table that should be one row per day ends up one row per order. You find it as a gold table whose columns nobody can explain. Name the columns, state the grain, and assert the schema at the boundary.",
   },
   {
    'title': 'Treating the schedule as the monitor',
    'wrong': '# the job is scheduled, so if it broke the scheduler would tell us',
    'right': 'assert age_hours < 26, "gold.daily_revenue is stale"\nselect pipeline, max(run_date) from meta.runs where status=\'success\'\ngroup by 1 having max(run_date) < current_date;',
    'why': 'A scheduler tells you when a task fails. It does not tell you when the schedule stops firing, when a deployment changes the cron, when a job succeeds with zero rows, or when the table is stale for a reason upstream of the job. Those are the failures that last for days, because nothing is red. You find them by someone noticing a number that has not moved. Monitor freshness and volume per table, and count successful runs per pipeline per day, which is the check that catches silence.',
   },
  ],
  'interview': [
   {
    'q': 'What makes a pipeline job idempotent, and why does it matter more than anything else in the design?',
    'a': 'A job is idempotent when running it twice for the same period gives the same result as running it once. It matters because every operation you will ever want to do on a pipeline is a rerun: retrying after a failure, backfilling a month after a bug fix, reprocessing a day whose source was late, redeploying while a run is in flight. If the write is an append, each of those adds rows and the number drifts upward without anything failing. The ways to get it are overwrite the partition you are responsible for, merge on a primary key with a deterministic rule for which version wins, or deduplicate downstream with a key and a window. And the test is empirical: run the job twice for the same date and compare a fingerprint of the output, not the code.',
   },
   {
    'q': 'A daily job succeeded but the table has no rows for yesterday. How do you find out why?',
    'a': "First establish that it really is empty and not just filtered: count rows for the partition, and check the partition column's type and timezone, because a date cast against a UTC timestamp is the most common way a filter matches nothing. Then walk upstream: did the extract return zero rows, and is that because the source was empty, the credentials expired, or the query window was wrong. Then check whether the write path targeted the partition you are reading, which catches the classic off by one on the date parameter. The fastest instrument is the run's own metadata: rows read, rows written, and the parameters, logged per task. A pipeline that logs only success is the reason this question takes a day.",
   },
   {
    'q': 'How do you handle late arriving data?',
    'a': 'Decide how late data can be before it is no longer accepted, and write that down, because it is a product decision as much as an engineering one. Then, in the pipeline, use a watermark with a lookback window sized to that lateness, and write with an upsert rather than an append so the overlap is harmless. For streaming, use event time windows with an allowed lateness, and emit updates to already closed windows if the sink can take them. Then monitor it: track the difference between event time and ingestion time, and alert when it exceeds the promise, because the day lateness changes is the day the lookback becomes too small and rows start vanishing silently.',
   },
   {
    'q': 'Batch or streaming for this problem?',
    'a': 'Ask what the consumer does with the number and how fast that action needs to be. If a human looks at a dashboard in the morning, daily batch is cheaper, simpler and easier to reason about. If a system reacts, such as fraud scoring or a pricing change, streaming is required, and it comes with a different set of problems: ordering, exactly once delivery, state, replay, and a much higher operational cost. Micro-batch is the honest middle for most cases, because it reuses the batch programming model and gets latency down to minutes. What I avoid is choosing streaming for freshness the business never asked for, because you pay for it forever in on call load.',
   },
   {
    'q': 'How do you decide between a full refresh and an incremental load?',
    'a': 'Start with a full refresh, because it is trivially correct and it gives you a reference to check the incremental version against. Move to incremental when the full load no longer fits the window or the warehouse bill, and do it with a watermark plus a lookback and an upsert, and keep the ability to force a full rebuild for one partition. The trap is incremental over a source with no reliable updated_at or monotonic id, because then you are guessing at what changed. In that case change data capture from the database log is the correct answer, or a full refresh of a bounded window.',
   },
   {
    'q': 'What checks would you put on a table before it feeds a dashboard?',
    'a': 'Freshness, against the promise the dashboard makes, in hours. Volume, against the same weekday last week, with a band, because most failures are zero rows or a fraction of them. Uniqueness of the primary key, and non null on the columns the dashboard groups by. Referential integrity for every join, as an anti join count, because that is where rows silently disappear. A distribution check on the main measure, with a threshold that catches a currency change or a units change. And a row count comparison before and after the transformation, so a filter or a join that drops a third of the rows fails the run rather than the number.',
   },
   {
    'q': 'A source team adds a column and renames another. What happens in your pipeline and what should have happened?',
    'a': 'If the job writes with schema evolution on and reads with select star, the new column appears downstream and the rename breaks the job with a missing column error, or worse, a null filled column that keeps running. What should have happened is that the boundary had a declared schema and the pipeline failed on an unexpected change, loudly, at the landing stage, before the change reached anything a consumer reads. Additive changes should be allowed at bronze, where you keep the raw data, and controlled at gold, where the schema is a contract. Renames need a deprecation window: add the new name, keep both, tell the consumers, then remove the old one.',
   },
   {
    'q': 'How do you know a pipeline is healthy without looking at it?',
    'a': "Three monitors per pipeline, all queryable. Freshness: the age of the newest row per table against the promise. Volume: today's row count against the same weekday last week, with a band that reflects real seasonality. Run status: the number of successful runs per day, which catches the schedule that stopped firing rather than the job that failed. Add lineage so an alert names the upstream table, and a run manifest so you can answer what code and what parameters produced this number. The design goal is that every question about the number is answered by a query rather than by a person remembering.",
   },
   {
    'q': 'A backfill for 90 days is needed. Walk me through it.',
    'a': 'First check that the code can run for an arbitrary date, which means the date is a parameter rather than a global and the write is idempotent for that date. Then estimate the cost: partitions times per partition compute, against the warehouse concurrency, and pick a concurrency that leaves room for the scheduled work, in a separate pool or queue. Run it in ascending date order if the tables depend on each other, and make it resumable by partition so a failure at day 60 costs one partition. Then verify the correction against an independent source, because a backfill that completed is not a backfill that fixed the number. And tell the consumers before it lands, since the dashboard will move.',
   },
   {
    'q': 'Design the data platform for a company with twelve source systems and thirty analysts.',
    'a': "Land everything raw and immutable first, in a lake or a bronze layer, with one loader per source and its own watermark, so the raw record of what arrived is never edited and anything downstream can be rebuilt. Then conform into a silver layer with a stated grain per entity, deduplicated and typed, where the joins and the business keys live. Then a gold layer of aggregated tables, one per decision, with the grain and the freshness promise in the table's metadata. Orchestrate the layers with a scheduler that passes the logical date and records every run, transform with a tool that supports tests and lineage, and put the contracts between layers in code: schema, grain, freshness, volume band. Access control at the layer boundary, cost controls on the warehouse, and one person accountable for the freshness of each gold table.",
   },
  ],
  'practice': [
   {
    'task': 'Build an idempotent incremental pipeline over a public API: pick a source with a timestamp or a cursor, land raw responses, and write a table that a second run does not change.',
    'good': 'A raw landing area that keeps every response with its fetch time and the request parameters, so you can prove what the source said. A watermark stored in a small metadata table, read at the start and updated in the same transaction as the data write. A write that is a merge on a natural key, or a partition overwrite for the day. And the evidence: a fingerprint query run twice for the same window returning identical numbers, plus a deliberate re-run of yesterday showing no change in row count.',
   },
   {
    'task': 'Take a pipeline with an append write and make it safe to rerun, then backfill a month and show the corrected numbers.',
    'good': 'A duplicate count that quantifies the damage first, so you know what the backfill has to fix. An append replaced by a merge or a dynamic partition overwrite, with the key and the tie break rule stated. A backfill run in ascending date order with a bounded concurrency and a resumable start date. And a verification that compares the corrected daily totals against an independent source for three days, not just a completion message.',
   },
   {
    'task': 'Add monitoring to a pipeline so that a silent stop is caught within a day, and prove it by breaking it on purpose.',
    'good': 'Three checks that fail loudly rather than log: freshness against a stated promise in hours, volume against the same weekday last week with a band, and a count of successful runs per pipeline per day. Each alert naming the table, the number and the threshold. And the proof: disable the schedule, or point the source at an empty response, and show the alert firing within the promised window rather than the next time a human looked.',
   },
  ],
  'next': [
   [
    'Apache Airflow documentation: DAGs, backfills and the logical date',
    'https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html',
   ],
   [
    'dbt documentation: models, tests, sources and freshness',
    'https://docs.getdbt.com/docs/build/data-tests',
   ],
   [
    'Delta Lake: schema evolution, merge and time travel',
    'https://docs.delta.io/latest/delta-update.html',
   ],
   [
    'Great Expectations: expectations, checkpoints and data docs',
    'https://docs.greatexpectations.io/docs/',
   ],
  ],
 }


COMPANY = [{
 "title": "Nightly analytics pipeline for an e-commerce team",
 "context": "A D2C brand with about 40,000 orders a month runs a nightly pipeline from Postgres and a clickstream bucket into a warehouse. Four people read the dashboard every morning, and the numbers feed a weekly trading meeting. The pipeline was built by an analyst in SQL and a cron job, and it worked until the order volume doubled and the job started finishing at 09:40 instead of 05:30.",
 "flow": [
  {"step": "Land the source unchanged first, with the fetch parameters recorded, so a rerun can be proven to have read the same window",
   "code": r'''# bronze: one row per source row per load, plus what the load asked for
df = extract_orders(since=watermark, until=now)
df = df.withColumn("_loaded_at", current_timestamp()) \
       .withColumn("_window", lit(f"{watermark}..{now}"))
df.write.mode("append").saveAsTable("bronze.orders")''',
   "lang": "python"},
  {"step": "Conform into one row per order in silver, deduplicated by the latest update, with the grain written beside the model",
   "code": r'''create or replace table silver.orders as
select * from (
  select *, row_number() over (partition by order_id order by updated_at desc) rn
  from bronze.orders) where rn = 1;
-- grain: one row per order_id. the dashboard joins on this and nothing else''',
   "lang": "sql"},
  {"step": "The nightly job takes the logical date as a parameter and overwrites its own partition, so a rerun for last Tuesday is the same code",
   "code": r'''ds = "{{ ds }}"          # from the orchestrator, never now()
spark.sql(f"delete from gold.daily_revenue where ds = '{ds}'")
gold_daily = spark.sql(f"""
  select '{ds}' as ds, country, sum(amount) as revenue, count(*) as orders
  from silver.orders where to_date(created_at) = '{ds}' group by 1, 2""")
gold_daily.write.mode("append").saveAsTable("gold.daily_revenue")''',
   "lang": "python"},
  {"step": "Quality gates run as a task that fails the run, before the gold table is published",
   "code": r'''rows = spark.table("gold.daily_revenue").where(f"ds='{ds}'").count()
assert rows > 0, f"no gold rows for {ds}"
unmatched = spark.sql(f"""select count(*) c from silver.orders o
  left anti join dim.country c on o.country_code=c.code
  where to_date(o.created_at)='{ds}'""").first().c
assert unmatched < 0.01 * spark.table("silver.orders").count(), f"{unmatched} unmatched"''',
   "lang": "python"},
  {"step": "The 04:00 job stopped fitting its window, so the transform moves to incremental with a two day lookback and the backfill becomes a command",
   "code": r'''# before: full rebuild of 400 days, 4h10m
# after: two day lookback, 12 minutes
for ds in last_n_days(2):
    rebuild_partition(ds)
# airflow dags backfill trading_revenue -s 2026-11-01 -e 2026-11-30 --max-active-runs 2''',
   "lang": "bash"},
 ],
 "failures": [
  {"what": "The dashboard showed a 12 percent revenue jump that did not exist",
   "why": "The nightly job retried after a warehouse timeout that had actually committed, and because the write was an append, the day's rows landed twice. The pipeline was green, the retry was invisible, and the jump was plausible enough that it was in a trading meeting before anyone checked.",
   "fix": "The write became a delete and insert for the logical date, which makes the retry converge, and a uniqueness assertion on (ds, country) runs as a task before the gold table is published. A fingerprint query run twice for the same date is now part of the deploy checklist."},
  {"what": "Two days of orders were missing from the weekly number and no alert fired",
   "why": "The marketing API the job reads returned a 200 with an empty list for one account after a token expired in a way that still authenticated. The extract succeeded, the join produced rows for the other accounts, and the total was 6 percent low, which is inside the noise the team was used to.",
   "fix": "A per source row count check against the same weekday last week, failing the run rather than warning, and a freshness check per source table so an empty response shows up as a missing source rather than a slightly low total."},
 ],
 "question": "How would you decide whether to fix this with a better schedule or with an incremental design, and what would you measure first to make that call?",
}, {
 "title": "Postgres to warehouse change data capture for a payments company",
 "context": "A payments company needs its operational Postgres tables in a warehouse within minutes, for support tooling and for a risk model that scores transactions after the fact. The tables are updated constantly, deletes matter because a reversed transaction must disappear from the support view, and the schema changes about twice a month as the product ships.",
 "flow": [
  {"step": "Read the write ahead log rather than polling the tables, so deletes and intermediate updates are visible",
   "code": r'''# debezium on the postgres connector, one topic per table
{"connector.class": "io.debezium.connector.postgresql.PostgresConnector",
 "plugin.name": "pgoutput",
 "table.include.list": "public.transactions,public.refunds",
 "topic.prefix": "payments"}
# messages carry op: c/u/d, the before and after images, and the lsn''',
   "lang": "json"},
  {"step": "Merge on the primary key, ordered by log sequence number, so a replayed or out of order event cannot overwrite a newer state",
   "code": r'''MERGE INTO silver.transactions t
USING (select *, row_number() over (partition by transaction_id order by lsn desc) rn
       from staged_transactions) s
ON t.transaction_id = s.transaction_id AND s.rn = 1
WHEN MATCHED AND s.lsn > t.lsn THEN UPDATE SET *
WHEN MATCHED AND s.op = 'd' THEN DELETE
WHEN NOT MATCHED AND s.op <> 'd' THEN INSERT *;''',
   "lang": "sql"},
  {"step": "Make deletes explicit, because a support view that still shows a reversed payment is a wrong answer with a person attached",
   "code": r'''-- soft delete keeps the audit trail and the support view filters on it
select transaction_id, status, is_deleted from silver.transactions where not is_deleted;
-- hard delete only where the source really removed the row, and never silently''',
   "lang": "sql"},
  {"step": "Treat a source schema change as an expected event: land it, evolve bronze, and fail the gold contract",
   "code": r'''df.write.option("mergeSchema", "true").mode("append").saveAsTable("bronze.transactions")
# and at the gold boundary, an explicit column list, so an added column cannot
# change a consumer's table without a decision
assert set(spark.table("gold.support_view").columns) == EXPECTED_GOLD''',
   "lang": "python"},
  {"step": "Measure the lag as a number and alert on it, because a connector that silently stops is the failure mode that matters",
   "code": r'''-- lag between the event time in the source and the landing time
select max(now() - event_ts) as lag, count(*) as pending
from bronze.transactions where ingested_at > now() - interval '15 minutes';
-- alert above 5 minutes; the connector heartbeat is the second check''',
   "lang": "sql"},
 ],
 "failures": [
  {"what": "A refunded transaction stayed visible in the support tool for three weeks",
   "why": "The pipeline was an append only copy of inserts and updates. Deletes in the source, which the application implemented as a status change plus a hard delete in one table, never reached the warehouse, so the support view kept a row that the source no longer had.",
   "fix": "Change data capture replaced the polling extract, so the delete arrived as an event with an op code, and the merge handles it explicitly. A daily reconciliation query compares source and warehouse row counts per table and fails when they diverge by more than a threshold."},
  {"what": "The risk model scored on stale data for a morning after a product release",
   "why": "A new column was added to the transactions table, the connector's schema history was not refreshed, and the decoder failed on the unknown column. The connector retried, the topic backed up, and the warehouse table looked fine because it was six hours behind and nobody was watching lag.",
   "fix": "A lag alert on the landing table with a five minute threshold, a connector heartbeat check, and a schema change procedure that restarts the connector with the new schema as part of the release rather than after it."},
 ],
 "question": "If you had to choose between exactly once delivery and simple at least once delivery with an idempotent merge, which would you pick here and why?",
}]
PROJECTS = [
 {"title": "An idempotent incremental loader for a public API",
  "brief": "Pick a public API with a timestamp or a cursor (a weather archive, a crypto price history, a job board), and build a loader that runs every fifteen minutes, never duplicates a row, and can be re-run for any past window.",
  "time": "A weekend, about six hours.",
  "stack": "Python, requests, DuckDB or Postgres, cron or a small scheduler, pytest.",
  "steps": [
   {"text": "Land the raw responses with the request parameters and the fetch time, so the raw record proves what the source said.",
    "code": r'''def land(session, since, until, out="raw"):
    r = session.get(URL, params={"from": since, "to": until}, timeout=30)
    r.raise_for_status()
    body = r.json()
    path = f"{out}/{since:%Y%m%dT%H%M}_{until:%Y%m%dT%H%M}.json"
    json.dump({"params": {"from": since, "to": until}, "body": body}, open(path, "w"))''',
    "lang": "python"},
   {"text": "Keep the watermark in a metadata table, read it at the start, and update it only after the data write commits.",
    "code": r'''high = db.execute("select high from meta.watermarks where name='prices'").fetchone()[0]
since = high - timedelta(hours=2)      # lookback for late rows
rows = fetch(since, datetime.utcnow())
upsert(rows)                            # merge on (symbol, ts)
db.execute("update meta.watermarks set high=? where name='prices'", [max_ts])''',
    "lang": "python"},
   {"text": "Write with a merge on the natural key, so a rerun of the same window changes nothing.",
    "code": r'''MERGE INTO prices t USING staged s ON t.symbol = s.symbol AND t.ts = s.ts
WHEN MATCHED THEN UPDATE SET price = s.price
WHEN NOT MATCHED THEN INSERT *;''',
    "lang": "sql"},
   {"text": "Add three checks that fail: no duplicate keys, no gap larger than the interval, and a row count within a band of the previous run.",
    "code": r'''def checks(db):
    dupes = db.execute("select count(*) from (select symbol, ts from prices "
                       "group by 1,2 having count(*)>1)").fetchone()[0]
    assert dupes == 0, dupes
    gaps = db.execute("select count(*) from (select ts, lag(ts) over "
                      "(partition by symbol order by ts) prev from prices) "
                      "where ts - prev > interval '20 minutes'").fetchone()[0]
    assert gaps == 0, gaps''',
    "lang": "python"},
   {"text": "Prove idempotency with a test that runs the loader twice and compares a fingerprint, which is the whole point of the project.",
    "code": r'''def fingerprint(db):
    return db.execute("select count(*), sum(hash(symbol || ts::text || price::text)) "
                      "from prices").fetchone()
before = fingerprint(db); run_loader(); run_loader()
assert fingerprint(db) == before''',
    "lang": "python"},
  ],
  "done": ["A loader that runs on a schedule", "A watermark table and a two hour lookback", "A merge on the natural key",
           "Three failing checks", "A run twice test in CI", "A short README with the grain and the freshness promise"],
  "learn": "That idempotency is a property of the write, not of the scheduler, and that the run twice test is the only thing that proves it."},
 {"title": "A backfill you can interrupt and resume",
  "brief": "Take a pipeline with 90 days of history and make a backfill that runs at a bounded concurrency, in date order, resumable from any point, and verifiable against an independent total.",
  "time": "Two evenings.",
  "stack": "Python, Airflow or a simple loop with a state table, Postgres or DuckDB, pytest.",
  "steps": [
   {"text": "Make the date a parameter everywhere, so one function serves the nightly run and the backfill.",
    "code": r'''def rebuild(ds: str):
    spark.sql(f"delete from gold.daily where ds = '{ds}'")
    spark.sql(f"insert into gold.daily select '{ds}', ... from silver where ds='{ds}'")''',
    "lang": "python"},
   {"text": "Record progress per partition in a state table, so a crash resumes rather than restarts.",
    "code": r'''CREATE TABLE meta.backfill (run_id text, ds date, status text, finished_at timestamp);
-- claim the next pending date, run it, mark it done, repeat''',
    "lang": "sql"},
   {"text": "Bound the concurrency and put the backfill in its own queue, so the nightly job still lands on time.",
    "code": r'''airflow dags backfill gold_daily -s 2026-09-28 -e 2026-12-27 \
  --max-active-runs 3 --pool backfill_pool''',
    "lang": "bash"},
   {"text": "Verify against an independent total, because a completed backfill is not a corrected number.",
    "code": r'''-- the ledger total for the same window, within 0.5 percent
select sum(revenue) from gold.daily where ds between '2026-09-28' and '2026-12-27';
select sum(amount) from finance.ledger where day between '2026-09-28' and '2026-12-27';''',
    "lang": "sql"},
   {"text": "Measure the run, so the next backfill has an estimate rather than a guess.",
    "code": r'''# 90 partitions, 3 concurrent, 4 min each -> 2h05m wall clock
# recorded in the run manifest, with the warehouse cost per partition''',
    "lang": "bash"},
  ],
  "done": ["A parameterised rebuild function", "A state table and a resume path", "A bounded concurrency run",
           "A ledger reconciliation query", "A timing and cost note for the next one"],
  "learn": "That the hard part of a backfill is not the compute, it is leaving room for the scheduled work and knowing when the number is actually fixed."},
 {"title": "A freshness and volume monitor for a small warehouse",
  "brief": "Build a monitor that watches every table in a warehouse, reports freshness and volume against a promise, and alerts on a silent stop. Prove it by breaking the pipeline on purpose.",
  "time": "A weekend.",
  "stack": "Python, DuckDB or Postgres, a scheduler, a Slack webhook or email.",
  "steps": [
   {"text": "Declare the promise per table in a config, so the monitor has something to compare against.",
    "code": r'''tables = {
  "gold.daily_revenue": {"ts": "ds", "max_age_hours": 26, "band": 0.3},
  "silver.orders":      {"ts": "updated_at", "max_age_hours": 2, "band": 0.3},
}''',
    "lang": "python"},
   {"text": "Query freshness and volume in one pass per table, and compare against the same weekday last week.",
    "code": r'''select max(ds) as newest,
       current_date - max(ds) as days_old,
       count(*) filter (where ds = current_date - 1) as yday,
       count(*) filter (where ds = current_date - 8) as last_week_same_day
from gold.daily_revenue;''',
    "lang": "sql"},
   {"text": "Add the check that catches a schedule that stopped firing, which is a different query from the freshness one.",
    "code": r'''select pipeline, max(run_date) as last_success from meta.runs
where status='success' group by 1 having max(run_date) < current_date - 1;''',
    "lang": "sql"},
   {"text": "Send one alert that names the table, the number and the threshold, and deduplicate so a broken table does not page every five minutes.",
    "code": r'''msg = f"{table}: freshness {age_h:.1f}h > {max_age_h}h (newest {newest})"
if not already_alerted(table, date.today()):
    notify(msg)''',
    "lang": "python"},
   {"text": "Break it on purpose and show the alert, which is the only evidence that the monitor works.",
    "code": r'''# disable the schedule for one day, or point the source at an empty fixture
# expected: a freshness alert within the promise window, not the next morning''',
    "lang": "bash"},
  ],
  "done": ["A config of promises per table", "A freshness query and a volume query", "A missed run check",
           "One deduplicated alert", "A screenshot of the alert firing on a deliberately broken pipeline"],
  "learn": "That silence is the failure mode worth engineering against, and that a monitor you have never seen fire is a monitor you do not know works."},
]
INTERVIEW_KINDS = [
 "fundamentals", "debugging", "practical", "system design", "practical",
 "debugging", "practical", "practical", "system design", "system design",
]

DIAGRAMS = {"concept": {
 "Stages and contracts: the shape of a pipeline": {
  "svg": chain([
   {"t": "Sources", "s": "an operational database, an API, a clickstream bucket", "f": "fails here: the source is polled with a timestamp column that the application updates in a different timezone"},
   {"t": "Land raw", "s": "the response kept unchanged, with its parameters and fetch time", "f": "fails here: the raw layer is overwritten, so nothing can be rebuilt after a transform bug"},
   {"t": "Conform", "s": "typed, deduplicated, one stated grain per entity", "f": "fails here: the grain changes between jobs and revenue is counted twice, plausibly"},
   {"t": "Aggregate", "s": "one table per decision, at the grain the decision uses", "f": "fails here: a select star makes every upstream column part of a consumer's contract"},
   {"t": "Publish", "s": "a table with a freshness promise attached to it", "f": "fails here: the promise exists in a wiki and nothing checks it"},
   {"t": "Monitor", "s": "freshness, volume and run status, per table and per pipeline", "f": "fails here: a schedule that stops firing produces no failure to alert on"},
  ]),
  "caption": "Six stages, and the failure at each boundary that a contract is supposed to prevent.",
  "steps": steps(
   ("Sources", "own the data and the change semantics, which is why the loader must match their clock and their delete behaviour", "a table, an endpoint or an object prefix, plus a way to see what changed", "a polling extract against an updated_at that is written in local time while the job compares in UTC loses or repeats hours of rows, and the count still looks plausible"),
   ("Land raw", "keeps an immutable record of what the source actually said, so any later layer can be rebuilt", "files or a bronze table with the request parameters and the fetch time", "an extract that writes over yesterday's file leaves no way to tell whether a wrong number came from the source or the transform"),
   ("Conform", "makes one clean version of each entity with a stated grain, and is where the business keys and joins live", "a silver table, one row per entity, deduplicated by the latest version", "a grain that is one row per order in one model and one row per line in the next doubles the revenue, and nothing errors because both are valid SQL"),
   ("Aggregate", "produces the number a specific decision needs, at the grain that decision uses", "a gold table with named columns and a defined grain", "a select star turns every upstream column into a contract the consumer never agreed to, so a rename upstream breaks a dashboard downstream"),
   ("Publish", "attaches a promise to the table: how fresh, how complete, what it contains", "a table plus metadata a consumer can read", "a freshness promise written in a wiki and checked by nobody is discovered to be false in a meeting, not in a monitor"),
   ("Monitor", "turns the promise into a query that fails, so a silent stop becomes an alert", "freshness, volume and run status per table, with thresholds in code", "monitoring only job failures misses the schedule that stopped firing and the job that succeeded with zero rows, which are the two outages that last days"),
  ),
 },
 "Idempotency: the only way a rerun is safe": {
  "svg": chain([
   {"t": "Same logical date", "s": "the run's date is a parameter, not now()", "f": "fails here: the job reads now() and a backfill silently writes today's rows"},
   {"t": "Read a window", "s": "watermark minus a lookback, so late rows are included", "f": "fails here: no lookback, so rows that arrived late are never read"},
   {"t": "Replace or merge", "s": "overwrite the partition, or merge on the key with a tie break", "f": "fails here: an append makes every retry and backfill add another copy"},
   {"t": "Commit the watermark", "s": "after the data write, in the same transaction", "f": "fails here: the watermark moves before the write, and a crash loses the window"},
   {"t": "Run twice", "s": "the same fingerprint, the same rows", "f": "fails here: no test, so the property is assumed rather than proven"},
  ]),
  "caption": "Five steps that make a rerun boring, and where each one fails.",
  "steps": steps(
   ("Same logical date", "makes the run addressable, so any past day can be rebuilt with the same code", "a date parameter passed from the orchestrator", "a job that reads now() inside the transform cannot be backfilled, and a rerun of yesterday quietly writes today"),
   ("Read a window", "bounds the work to the period being rebuilt, plus enough lookback to catch late arrivals", "a where clause on the event time, with an explicit lookback", "a window with no lookback silently misses rows whose updated_at is older than the watermark, and the gap grows over months"),
   ("Replace or merge", "makes the write converge, so a second run produces the same state rather than more of it", "a partition overwrite, or a merge on the natural key", "an append is the default in most tutorials and it is the single most common cause of doubled numbers in a warehouse"),
   ("Commit the watermark", "records how far the pipeline has read, only once the data is durable", "one row in a metadata table, updated in the same transaction", "a watermark advanced before the write means a crash loses a window permanently, and no retry will look for it again"),
   ("Run twice", "proves the property instead of assuming it, and catches the write path that only looks idempotent", "a fingerprint of row count and a hash, compared across two runs", "without the test, idempotency is a claim in a design document, and the first evidence otherwise is a wrong number in a meeting"),
  ),
 },
}}

VIDEOS = {
 "Stages and contracts: the shape of a pipeline": {
  "id": "OLXkGB7krGo", "title": "Code along - build an ELT Pipeline in 1 Hour (dbt, Snowflake, Airflow)",
  "channel": "jayzern", "length": "36:34", "views": "486,447",
  "why": "A full ELT build with the three tools this page keeps naming, in one sitting, so the stages and the contracts between them are visible as code rather than as a diagram. The most watched video on this list for a reason: it is the shape of the job end to end.",
 },
 "Batch, micro-batch or streaming: choosing on purpose": {
  "id": "eOhAzjf__iQ", "title": "Designing ETL Pipelines with Structured Streaming and Delta Lake - How to Architect Things Right",
  "channel": "Databricks", "length": "38:27", "views": "34,320",
  "why": "The vendor's own walk through streaming ingestion into Delta, which is the most concrete treatment here of what changes when you leave batch: checkpoints, exactly once writes, and the cost of the guarantee.",
 },
 "Orchestration: dependencies, retries and backfills": {
  "id": "72bu7fBWX7o", "title": "Airflow Vs. Dagster: The Full Breakdown!",
  "channel": "The Data and AI Guy", "length": "14:51", "views": "14,636",
  "why": "A comparison that gets past the feature table to the difference that matters for this concept: tasks versus assets, and what each makes easy when a run has to be retried or backfilled. Short enough to watch before you pick one.",
 },
 "Idempotency: the only way a rerun is safe": {
  "id": "xTvfcb7PZFg", "title": "Idempotency - The #1 Concept Every Data Engineer Needs to Know | Essentials of D.E | Video #1",
  "channel": "Manjinder Brar", "length": "14:24", "views": "3,833",
  "why": "The only video here that is about idempotency on its own rather than as a side effect of a tool, with the rerun scenarios worked through. A small channel with under four thousand views, and the clearest short treatment of the property this page is built around.",
 },
 "Incremental loads: watermarks, lookbacks and late data": {
  "id": "emQM9gYh0Io", "title": "Data Modeling - Slowly Changing Dimensions and Idempotency - Day 2 Lecture - DataExpert.io Boot Camp",
  "channel": "DataExpert", "length": "40:26", "views": "58,907",
  "why": "A boot camp lecture that treats slowly changing dimensions and idempotency together, which is the right pairing: the SCD question is exactly what happens when a row you already loaded changes after you loaded it. Long, and the modelling section is the part to keep.",
 },
 "Data quality checks that fail the run": {
  "id": "9iN6iw7Lamo", "title": "Building a robust data pipeline with dbt, Airflow, and Great Expectations",
  "channel": "dbt Labs", "length": "20:30", "views": "38,927",
  "why": "A pipeline built with the checks wired in as tasks rather than added afterwards, which is the point of this concept: a check that does not fail the run is decoration. Shows dbt tests and Great Expectations in the same DAG.",
 },
 "Schema evolution: a contract with the people downstream": {
  "id": "NOYL0yRoUeo", "title": "67. Databricks | Pypark | Delta: Schema Evolution - MergeSchema",
  "channel": "Raja's Data Engineering", "length": "7:53", "views": "29,340",
  "why": "A short demo of mergeSchema on Delta, which is the mechanism behind the additive change this concept allows at the raw layer. Shows what the setting actually does to the table, which is more useful than the documentation sentence about it.",
 },
 "Observability: freshness, volume, lineage and the silent stop": {
  "id": "opR44Tu9p1I", "title": "Design Patterns for Data Pipelines - Lisa Dusseault (PyBay 2023)",
  "channel": "SF Python", "length": "41:29", "views": "6,177",
  "why": "A conference talk about the failure modes of pipelines and the patterns that absorb them, from someone who has run them at scale. The closest thing here to the silent stop this concept is about. A small channel, and a talk rather than a tutorial, so it rewards a notebook more than a follow along.",
 },
}
