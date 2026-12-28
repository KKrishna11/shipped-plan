# -*- coding: utf-8 -*-
"""Deep page: Python."""

PAGE = {
 'title': 'Python',
 'standfirst': 'Python is the language you will write your first real backend and your first real data job in. The syntax takes a day; the parts that take a year are mutability, the GIL, dependency pinning and knowing when not to write a loop.',
 'what': {
  'plain': 'Python is a dynamically typed, garbage-collected language with a small core and an enormous standard library. You write modules and functions, import what you need, and run it with an interpreter. Everything a backend or a data job needs is either in the standard library or one pip install away.',
  'picture': 'A nightly job reads a 400MB CSV of orders, cleans it, writes aggregates to Postgres and emails a summary. It runs in a virtual environment with pinned dependencies, parses the file lazily so memory stays flat, retries the database writes with backoff, and has three pytest cases that run on a fixture file in CI.',
  'aside': 'The gap between a Python script that works on your laptop and one that runs unattended every night is mostly dependency pinning, error handling and tests. That gap is what this page is about.',
 },
 'why': {
  'problem': 'Every serious interview for a backend or data role in India asks Python or expects it: the language of the coding round, of the data pipeline, and of most internal tooling. It is also the fastest path from an idea to a working thing, which is why it is the language students actually ship in.',
  'before': 'Before pip and virtual environments, Python deployment meant whatever happened to be installed on the server, and "works on my machine" was the normal state. Packaging and pinned environments turned Python into something you can operate, and that change is why a student can now deploy a real service.',
  'aside': 'Learn the language, then learn one framework well (FastAPI or Django) and one data library well (pandas). Breadth in Python libraries is worth less than depth in two.',
 },
 'concepts': [
  {'name': 'Types, mutability and the trap of shared defaults',
   'body': 'Everything in Python is an object, and variables are names bound to objects rather than boxes holding values. Assignment never copies; it binds another name to the same object. That matters because lists and dicts are mutable: two names can point at one list, and a change through either is visible through both. Tuples, strings and numbers are immutable, so they cannot surprise you this way.',
   'code': 'a = [1, 2, 3]\nb = a\nb.append(4)\nprint(a)              # [1, 2, 3, 4]  same object\n\nc = a.copy()          # shallow copy\nimport copy\ncc = copy.deepcopy(a)  # nested objects copied too\n\n# the classic: a default argument is evaluated once, at definition\ndef add(item, bucket=[]):      # WRONG: shared across calls\n    bucket.append(item)\n    return bucket\n\ndef add(item, bucket=None):    # right\n    bucket = [] if bucket is None else bucket\n    bucket.append(item)\n    return bucket'},
  {'name': 'Functions, arguments and unpacking',
   'body': 'Positional and keyword arguments, defaults, *args and **kwargs are the whole of Python\'s calling convention, and they show up in every library signature. Keyword-only arguments (after a bare `*`) make call sites readable and stop a caller passing a boolean in the wrong position. Functions are objects, so they can be passed, returned and stored, which is what decorators exploit.',
   'code': 'def fetch(url, *, timeout=5, retries=2):   # keyword-only after *\n    return {"url": url, "timeout": timeout, "retries": retries}\n\nprint(fetch("https://x", timeout=3))\n# fetch("https://x", 3)                 # TypeError: it was a mistake, and Python says so\n\ndef log_calls(fn):                      # a decorator is a function of a function\n    def inner(*args, **kwargs):\n        print("calling", fn.__name__)\n        return fn(*args, **kwargs)\n    return inner\n\n@log_calls\ndef add(a, b):\n    return a + b\n\nprint(add(2, 3))                        # calling add, then 5\n\nnums = [1, 2, 3]\nprint(*nums)                            # unpack into positional arguments\n\nconfig = {"timeout": 3}\nprint(fetch("https://x", **config))     # unpack into keyword arguments\n\ndef report(title, *rows, **meta):       # everything left over is collected\n    return title, rows, meta\n\nprint(report("sales", 10, 20, region="west"))'},
  {'name': 'Comprehensions, iterators and generators',
   'body': 'A comprehension builds a list, dict or set in one expression, and is usually faster and clearer than append in a loop. A generator yields values one at a time, so a 400MB file can be processed in constant memory. `yield` turns a function into a generator; `for` consumes anything iterable. Reach for a generator whenever the data does not need to exist all at once.',
   'code': 'squares = [x * x for x in range(10) if x % 2 == 0]\nby_id = {o["id"]: o for o in orders}\n\n# a generator: one line at a time, constant memory\ndef rows(path):\n    with open(path) as f:\n        for line in f:\n            yield line.rstrip("\\n").split(",")\n\nfor row in rows("orders.csv"):      # never loads the file\n    process(row)\n\n# and the trap: a generator is exhausted after one pass\nrows_gen = rows("orders.csv")\nsum(1 for _ in rows_gen)            # counts\nsum(1 for _ in rows_gen)            # 0, it is empty now'},
  {'name': 'Dicts, sets and the right data structure',
   'body': 'A dict is a hash map: lookup, insert and delete are constant time. A set is a dict without values, and it is the answer to "have I seen this" and "what is in both lists". The wrong choice is the most common performance bug in Python: `x in some_list` inside a loop is linear, so a loop over 100,000 items becomes 10 billion comparisons; the same check against a set is constant.',
   'code': 'seen = set()\nfor row in rows:\n    if row["email"] in seen:      # O(1)\n        continue\n    seen.add(row["email"])\n\ncounts = {}\nfor row in rows:\n    counts[row["city"]] = counts.get(row["city"], 0) + 1\n\nfrom collections import Counter, defaultdict\ncounts = Counter(r["city"] for r in rows)\ngrouped = defaultdict(list)\nfor r in rows:\n    grouped[r["customer_id"]].append(r)\n\n# and the version people forget: dicts keep insertion order\nfor k, v in counts.most_common(10):\n    print(k, v)'},
  {'name': 'Exceptions and context managers',
   'body': 'An exception is the normal way to signal failure in Python, and a bare `except:` that swallows everything is how failures become invisible. Catch what you can handle, let the rest propagate, and use `finally` or a `with` block for cleanup. A context manager is any object with `__enter__` and `__exit__`, which is why files, locks, database transactions and temporary directories all look the same.',
   'code': 'import json, time\n\ndef load_config(path):\n    try:\n        with open(path) as f:          # closed even if json fails\n            return json.load(f)\n    except FileNotFoundError:\n        return {}                      # expected, handled\n    except json.JSONDecodeError as e:\n        raise ValueError(f"bad config at {path}: {e}") from e   # add context\n\n# never this: it hides bugs and Ctrl-C\ntry:\n    do_work()\nexcept:              # noqa\n    pass\n\n# your own context manager\nfrom contextlib import contextmanager\n@contextmanager\ndef timer(label):\n    t = time.perf_counter()\n    yield\n    print(label, round(time.perf_counter() - t, 3), "s")'},
  {'name': 'Modules, virtual environments and pinned dependencies',
   'body': 'A module is a file, a package is a directory with `__init__.py`, and imports resolve from the environment. A virtual environment gives a project its own installed packages, so two projects can need different versions of the same library. Pin what you install: a requirements file with exact versions, or a lockfile from a tool, so the machine you deploy to installs what you tested.',
   'code': '# once per project\npython -m venv .venv\nsource .venv/bin/activate          # Windows: .venv\\Scripts\\activate\n\npip install fastapi==0.115.6 "uvicorn[standard]==0.34.0"\npip freeze > requirements.txt      # exact versions, committed\n\n# in CI and on the server\npip install -r requirements.txt\n\n# a package\n# app/__init__.py\n# app/routes.py  ->  from app.routes import router\n\n# and the import that bites: a local file named json.py shadows the stdlib'},
  {'name': 'Concurrency: threads, processes, asyncio and the GIL',
   'body': 'The GIL means one thread executes Python bytecode at a time, so threads do not speed up CPU work: they help when the time is spent waiting on I/O, because the GIL is released during a blocking call. Processes each have their own interpreter, so they use multiple cores. asyncio is one thread with cooperative waiting, which is excellent for thousands of network calls and useless for a CPU-bound function. Pick by what the time is spent on.',
   'code': 'import asyncio, concurrent.futures as cf\n\n# I/O-bound, many at once: asyncio\nasync def main(urls):\n    async with httpx.AsyncClient() as client:\n        return await asyncio.gather(*(client.get(u) for u in urls))\n\n# I/O-bound, blocking library: a thread pool\nwith cf.ThreadPoolExecutor(max_workers=16) as pool:\n    results = list(pool.map(download, urls))\n\n# CPU-bound: processes, one interpreter per core\nwith cf.ProcessPoolExecutor() as pool:\n    results = list(pool.map(hash_password, passwords))\n\n# and the rule: never call a blocking function inside async code\n# asyncio.to_thread exists for exactly that'},
  {'name': 'Tests, types and making a codebase readable',
   'body': 'pytest runs functions whose names start with `test_`, and fixtures give them data. That is enough to test a parser, a retry and an API. Type hints do not change runtime behaviour, but they let editors and CI catch the wrong argument before it ships, and they document a function signature better than a docstring. Neither is optional once more than one person touches the code.',
   'code': '# app/parse.py\ndef parse_amount(raw: str) -> float | None:\n    cleaned = raw.replace(",", "").replace("\\u20b9", "").strip()\n    if not cleaned:\n        return None\n    try:\n        return float(cleaned)\n    except ValueError as e:\n        raise ValueError(f"not an amount: {raw!r}") from e\n\n# tests/test_parse.py\nimport pytest\nfrom app.parse import parse_amount\n\n@pytest.mark.parametrize("raw,expected", [\n    ("1,200.50", 1200.50),\n    ("\\u20b9900", 900.0),\n    ("", None),\n])\ndef test_parse_amount(raw, expected):\n    assert parse_amount(raw) == expected\n\ndef test_parse_rejects_letters():\n    with pytest.raises(ValueError):\n        parse_amount("abc")'}],
 'worked': [
  {'title': 'A messy CSV, parsed once and correctly',
   'problem': 'A partner sends a 400MB CSV of orders. Amounts arrive as "1,200.50", "₹900" and "". Dates are in two formats. Reading it with pandas on a small laptop kills the process, and a naive float() throws on the first row.',
   'steps': [
    {'text': 'Stream the file and parse rows one at a time, so memory does not grow with the file.',
     'code': 'import csv\n\ndef rows(path):\n    with open(path, newline="", encoding="utf-8") as f:\n        yield from csv.DictReader(f)'},
    {'text': 'Write a parser for the amount that returns None for missing and raises on nonsense, and test it with parametrize before using it.',
     'code': 'import re\nfrom decimal import Decimal\n\ndef parse_amount(raw: str) -> Decimal | None:\n    s = re.sub(r"[₹,\\s]", "", raw or "")\n    if not s:\n        return None\n    try:\n        return Decimal(s)\n    except Exception as e:\n        raise ValueError(f"bad amount: {raw!r}") from e'},
    {'text': 'Parse dates with a list of formats, and count the failures instead of crashing the whole run.',
     'code': 'from datetime import datetime\nFORMATS = ("%d/%m/%Y", "%Y-%m-%d")\n\ndef parse_date(s):\n    for f in FORMATS:\n        try: return datetime.strptime(s, f).date()\n        except ValueError: pass\n    raise ValueError(f"bad date: {s!r}")'},
    {'text': 'Load in batches with executemany, so 400,000 rows do not become 400,000 round trips.',
     'code': 'batch = []\nfor row in rows(path):\n    batch.append(transform(row))\n    if len(batch) == 5000:\n        cur.executemany(INSERT_SQL, batch); conn.commit(); batch.clear()'},
    {'text': 'Report the counts: rows read, rows rejected, rows written, so a silent partial load is impossible.',
     'code': '# read 412,884  rejected 37  written 412,847  in 96s, peak RSS 120MB'}],
   'final': 'A loader with constant memory, a parser that fails loudly on real bad data, and a summary line that proves nothing was silently dropped.'},
  {'title': 'A retry with backoff that does not make things worse',
   'problem': 'A nightly job calls a flaky third-party API. A naive retry loop hammers it during an incident and turns a blip into an outage, and a bare except hides the one error that needed a human.',
   'steps': [
    {'text': 'Decide what is retryable: timeouts and 5xx are, a 400 is not, because the request itself is wrong.',
     'code': 'RETRYABLE = (httpx.TimeoutException, httpx.HTTPStatusError)\n\ndef should_retry(exc):\n    return isinstance(exc, httpx.TimeoutException) or \\\n           (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500)'},
    {'text': 'Add exponential backoff with jitter, so a hundred clients do not retry in lockstep.',
     'code': 'import random, time\n\ndef backoff(attempt, base=0.5, cap=30):\n    return min(cap, base * 2 ** attempt) * (0.5 + random.random())'},
    {'text': 'Write the retry as a decorator with a bounded attempt count, and log every attempt with the request id.',
     'code': 'def with_retry(fn, attempts=4):\n    def inner(*a, **kw):\n        for i in range(attempts):\n            try:\n                return fn(*a, **kw)\n            except Exception as e:\n                if not should_retry(e) or i == attempts - 1:\n                    raise\n                time.sleep(backoff(i))\n    return inner'},
    {'text': 'Test the retry with a fake that fails twice then succeeds, and one that always 400s and must not be retried.',
     'code': 'def test_retries_then_succeeds(): ...\ndef test_does_not_retry_400(): ...'}],
   'final': 'Retries that help during a blip, back off during an incident, and never retry a request that was wrong to begin with.'},
  {'title': 'A CLI you would actually hand to a teammate',
   'problem': 'A script takes five positional arguments, prints a wall of text, and crashes with a traceback when a path is wrong. Nobody else can use it.',
   'steps': [
    {'text': 'Use argparse so the arguments are named, documented and validated, with -h working for free.',
     'code': 'import argparse\np = argparse.ArgumentParser(description="Load partner orders into the warehouse")\np.add_argument("path", help="CSV file to load")\np.add_argument("--dry-run", action="store_true")\np.add_argument("--batch-size", type=int, default=5000)\nargs = p.parse_args()'},
    {'text': 'Print progress and a summary instead of a wall of text, and exit with a non-zero code on failure.',
     'code': 'import sys\nif not path.exists():\n    print(f"error: {path} does not exist", file=sys.stderr)\n    sys.exit(2)'},
    {'text': 'Make the exit code mean something to a scheduler: 0 success, 2 bad input, 1 partial failure.',
     'code': 'sys.exit(1) if rejected else sys.exit(0)'},
    {'text': 'Add a --dry-run that does everything except write, so the first run against production data is safe.',
     'code': 'if not args.dry_run:\n    cur.executemany(INSERT_SQL, batch); conn.commit()'}],
   'final': 'A tool with a help text, a dry run, honest exit codes and a summary line, which is the difference between a script and something a team uses.'},
  {'title': 'Finding the loop that made it slow',
   'problem': 'A report takes four minutes in Python and the code looks fine: a loop over orders, a lookup in a list of customers, and a lookup in a list of products.',
   'steps': [
    {'text': 'Measure before changing: time the three sections, not the whole function.',
     'code': 'from contextlib import contextmanager\n@contextmanager\ndef timer(label):\n    t = time.perf_counter(); yield; print(label, round(time.perf_counter()-t, 2))'},
    {'text': 'Find the quadratic lookups: `if order["cid"] in customer_list` is a linear scan inside a loop.',
     'code': 'with timer("lookups"):\n    for o in orders:\n        if o["cid"] in customer_ids_list:   # O(n) per row\n            ...'},
    {'text': 'Replace the lists with dicts keyed by id, so each lookup is constant time.',
     'code': 'customers = {c["id"]: c for c in customer_rows}\nfor o in orders:\n    c = customers.get(o["cid"])'},
    {'text': 'Re-measure the same sections and report the change.',
     'code': '# lookups 232s -> 0.4s; total 4m10s -> 11s'}],
   'final': 'A measured fix with the sections timed, and the rule learned: a membership test inside a loop is a data structure decision.'}],
 'mistakes': [
  {'title': 'A mutable default argument',
   'wrong': 'def add(item, bucket=[]):\n    bucket.append(item)\n    return bucket',
   'right': 'def add(item, bucket=None):\n    bucket = [] if bucket is None else bucket',
   'why': 'Default values are evaluated once, when the function is defined, so the same list is shared by every call. You find it as a function that returns more items each time, or a cache that leaks between requests, and it is invisible in a single-call test. Use None as the default and create the object inside the function, and treat any mutable default as a bug even when the test passes.'},
  {'title': 'A bare except that swallows everything',
   'wrong': 'try:\n    do_work()\nexcept:\n    pass',
   'right': 'except SpecificError as e:\n    log.warning("expected: %s", e)',
   'why': 'A bare except catches SystemExit and KeyboardInterrupt as well as your bug, so the process ignores Ctrl-C and the failure leaves no trace. You find it as a job that "succeeds" while doing nothing, or a service that will not stop. Catch the exceptions you can handle, log them with context, let everything else propagate, and use `raise ... from e` when you translate one error into another.'},
  {'title': 'Checking membership in a list inside a loop',
   'wrong': 'for row in rows:\n    if row["email"] in seen_emails_list:   # O(n) per row',
   'right': 'seen = set()  # then `in seen` is O(1)',
   'why': 'A list lookup scans until it finds a match, so a loop over n rows against a list of n items is quadratic. You find it as a script that takes minutes on data that "is not even that big", and the fix is always the same: a set or a dict. This is the most common performance bug in Python that is not caused by a library.'},
  {'title': 'Installing into the system interpreter',
   'wrong': 'pip install pandas            # into whatever python is on the machine',
   'right': 'python -m venv .venv && pip install -r requirements.txt',
   'why': 'Without a virtual environment, every project shares one set of packages, so upgrading one breaks another and the server has a different set from your laptop. You find it as "works locally, ImportError in CI", or two libraries that need incompatible versions of the same dependency. One environment per project, pinned in a requirements file, installed the same way everywhere.'},
  {'title': 'Blocking calls inside async code',
   'wrong': 'async def handler():\n    time.sleep(3)                 # blocks the whole event loop',
   'right': 'await asyncio.sleep(3)  # or await asyncio.to_thread(blocking_fn)',
   'why': 'asyncio runs on one thread, so a blocking call stops every other task for its duration: the same failure as a CPU-bound handler in Node. You find it as an async service that handles one request at a time under load. Use async libraries, and wrap a blocking one in `asyncio.to_thread` rather than pretending it is async.'}],
 'interview': [
  {'q': 'What is the difference between a list and a tuple, and when does it matter?',
   'a': 'A list is mutable and a tuple is not, which matters for two reasons: a tuple can be used as a dict key or in a set, and an immutable value cannot be changed by a function you passed it to. I use tuples for fixed records and lists for collections that grow.'},
  {'q': 'Explain the mutable default argument bug.',
   'a': 'Default values are created once at function definition, so a default list or dict is shared across calls and accumulates state. The fix is a None default with the object created inside. It is the most common Python interview question because it is invisible in a single call.'},
  {'q': 'How does Python manage memory?',
   'a': 'Reference counting frees an object when the last reference goes, with a cycle collector for reference loops. That is why `del` is rarely needed and why a global cache that never evicts is a leak: the reference never goes away.'},
  {'q': 'What is the GIL and what does it mean for concurrency?',
   'a': 'One thread executes Python bytecode at a time. Threads help I/O-bound work because the GIL is released during blocking calls; CPU-bound work needs processes. asyncio is a single thread with cooperative waiting, which is best for many concurrent network calls.'},
  {'q': 'When would you use a generator?',
   'a': 'Whenever the data does not need to exist all at once: reading a large file, streaming rows from a database, producing an infinite sequence. It keeps memory constant. The trap is that a generator is exhausted after one pass, so I return a list if the caller may iterate twice.'},
  {'q': 'How do you handle exceptions in a service?',
   'a': 'Catch what I can handle, log with context, and let the rest propagate to a top-level handler that returns a 500 and records the trace. I never use a bare except, and I chain exceptions with `raise ... from e` so the original cause survives.'},
  {'q': 'What does a virtual environment solve?',
   'a': 'Dependency isolation: each project gets its own installed versions, so upgrading one does not break another, and the server installs exactly what I tested. With pinned requirements, the environment is reproducible.'},
  {'q': 'How would you make a slow Python script faster?',
   'a': 'Measure first, section by section. Usually the fix is a data structure (a set instead of a list), then batching I/O instead of per-row calls, then a vectorised library like pandas or numpy for numeric work, and only then processes or C extensions. Guessing at the last step first is how people waste a week.'},
  {'q': 'How do you test a function that calls an external API?',
   'a': 'Inject the client and replace it in tests with a fake, or use a library like responses to stub the HTTP layer. The test asserts the behaviour I care about (retry on 5xx, no retry on 400) without a network call, so it runs in CI in milliseconds.'},
  {'q': 'Type hints: worth it?',
   'a': 'Yes, past a few hundred lines. They do not change runtime, but an editor catches wrong arguments before I run anything, mypy in CI catches the rest, and the signature documents the function. I add them at module boundaries first, which is where mistakes are expensive.'}],
 'practice': [
  {'task': 'Write a CSV loader that streams, parses messy amounts and dates, loads in batches, and prints a summary with rejected rows.',
   'good': 'Constant memory, a parser with tests, batched inserts, and a summary line with counts. A good answer shows the same code on a 10-row file and a 400MB one with the memory numbers.'},
  {'task': 'Implement a retry with exponential backoff and jitter, and test both the retry path and the no-retry-on-400 path.',
   'good': 'Bounded attempts, retryable versus non-retryable classified explicitly, jitter, and two tests. A good answer says what happens to a hundred clients retrying at once.'},
  {'task': 'Take a slow report script, time its sections, replace the quadratic lookups, and report the before and after.',
   'good': 'Section timings before and after, the data structure change named, and the final number. A good answer says what it would do next if it were still slow.'}],
 'next': [
  ('The Python tutorial (official)', 'https://docs.python.org/3/tutorial/'),
  ('Python, asyncio', 'https://docs.python.org/3/library/asyncio.html'),
  ('pytest documentation', 'https://docs.pytest.org/en/stable/'),
  ('Real Python, virtual environments', 'https://realpython.com/python-virtual-environments-a-primer/'),
 ],
}

# the standard interview concept set, filled in beyond the eight above
MORE = [
 {"name": "Classes, dunder methods and dataclasses",
  "body": "A class is a namespace of attributes plus a recipe for instances. Calling the class runs __new__ to make the object and __init__ to fill it. The dunder methods are the language's hooks: __repr__ for debugging, __eq__ for comparison, __hash__ so instances can go in a set, __add__ for +, __enter__ and __exit__ for with. Define __eq__ and you lose the inherited __hash__, so a mutable object should not be hashable at all. A dataclass writes __init__, __repr__ and __eq__ from the field list, which removes the boilerplate that hides real bugs; frozen=True makes instances immutable and hashable.",
  "code": r'''from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str = "INR"

    def __add__(self, other):
        if self.currency != other.currency:
            raise ValueError("currency mismatch")
        return Money(self.amount + other.amount, self.currency)

    def __str__(self):
        return f"{self.amount:.2f} {self.currency}"

print(Money(Decimal("10.50")) + Money(Decimal("2.25")))   # 12.75 INR

# the same thing by hand, to see what the decorator generates
class Point:
    __slots__ = ("x", "y")

    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __repr__(self):
        return f"Point({self.x!r}, {self.y!r})"

    def __eq__(self, other):
        if not isinstance(other, Point):
            return NotImplemented
        return (self.x, self.y) == (other.x, other.y)

    def __hash__(self):
        return hash((self.x, self.y))

print(Point(1, 2) == Point(1, 2))    # True
print({Point(1, 2): "origin-ish"}[Point(1, 2)])'''},
 {"name": "Decorators: a function that wraps a function",
  "body": "A decorator is a callable that takes a function and returns something callable in its place. The @ syntax is just rebinding the name, so @timed above def f means f = timed(f). The wrapper closes over the original function, which is why it can call it, time it, retry it or log its arguments. Always copy the metadata with functools.wraps, or the wrapped function loses its name, docstring and signature, and every traceback and framework that inspects it sees wrapper. A decorator with arguments is one more layer: retry(times=3) returns the decorator. Order matters: the one closest to def runs first.",
  "code": r'''import functools, time

def timed(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            print(f"{fn.__name__} took {time.perf_counter() - start:.4f}s")
    return wrapper

def retry(times=3, delay=0.2):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except ConnectionError:
                    if attempt == times:
                        raise
                    time.sleep(delay * attempt)
        return wrapper
    return decorate

@timed
@retry(times=2)
def fetch(url):
    return url

print(fetch("https://example.com"))'''},
 {"name": "Scope, closures and late binding",
  "body": "Names resolve in four places: the local function, the enclosing functions, the module globals, then the builtins. Assignment makes a name local for the whole function, which is why reading a global and then assigning to it raises UnboundLocalError unless you declare global. nonlocal rebinds a name in an enclosing function, which is how a closure keeps state between calls. The trap is late binding: a closure looks names up when it runs, not when it is created, so a lambda built in a loop sees the final value of the loop variable.",
  "code": r'''count = 0

def bump():
    global count          # without this line, `count += 1` raises UnboundLocalError
    count += 1

def make_counter():
    n = 0
    def next_value():
        nonlocal n        # rebinds the enclosing n, not a new local
        n += 1
        return n
    return next_value

c = make_counter()
print(c(), c())           # 1 2

# late binding: every lambda reads i when it is called
bad = [lambda: i for i in range(3)]
print([f() for f in bad])          # [2, 2, 2]

good = [lambda i=i: i for i in range(3)]
print([f() for f in good])         # [0, 1, 2]'''},
 {"name": "The iteration protocol: iterables, iterators, generators",
  "body": "A for loop calls iter() on the object, then next() until StopIteration. An iterable has __iter__; an iterator also has __next__ and returns itself from __iter__. A generator is a function with yield, and calling it returns an iterator without running the body: each next() runs to the next yield and pauses there. That is why a generator can stream a file bigger than memory, and why it can only be consumed once. itertools is the toolbox built on the same protocol: islice for a bounded window, chain, groupby, count. Anything you can loop over, a file, a query cursor, a socket, composes with it.",
  "code": r'''class Countdown:
    def __init__(self, start):
        self.start = start

    def __iter__(self):
        return self

    def __next__(self):
        if self.start <= 0:
            raise StopIteration
        self.start -= 1
        return self.start + 1

print(list(Countdown(3)))          # [3, 2, 1]

def countdown(n):
    while n > 0:
        yield n
        n -= 1

g = countdown(3)
print(next(g), next(g))            # 3 2
print(list(g))                     # [1]  the rest of the same generator

import itertools
print(list(itertools.islice(countdown(1_000_000), 3)))   # [3, 2, 1]'''},
 {"name": "Memory: reference counting, the collector and is versus ==",
  "body": "CPython frees an object when its reference count reaches zero, and a generational garbage collector sweeps the cycles counting cannot free, a list that contains itself, two objects pointing at each other. That is why del rarely matters and why a cache holding objects keeps them alive. Every instance of a plain class carries a __dict__ of its attributes, which is convenient and expensive; __slots__ replaces it with fixed fields and cuts memory per object, at the cost of no dynamic attributes. `is` compares identity, `==` compares value. Use `is` for None and sentinels, `==` for everything else: CPython caches small integers and interns some strings, so `is` sometimes appears to work on values and then stops.",
  "code": r'''import sys

a = [1, 2, 3]
b = a
print(a is b)              # True, one object with two names
print(a == [1, 2, 3])      # True, equal values, different objects
print(sys.getrefcount(a))  # 3: a, b and the argument to getrefcount

x = int("257")
y = int("257")
print(x is y)              # False: two objects
print(x == y)              # True

def f(value=None):
    return value is None   # the correct test for None

class Row:
    __slots__ = ("id", "name")
    def __init__(self, id, name):
        self.id = id
        self.name = name

print(sys.getsizeof(Row(1, "asha")))   # smaller than an instance with __dict__'''},
 {"name": "Sorting: keys, stability and the two-key trick",
  "body": "sorted() and list.sort() take a key function and sort on its result, which is why you pass key=len or key=lambda r: r['total'] and never a comparison function. The sort is stable: equal keys keep their input order, so sorting by one key then another gives a two-level order. For a descending primary key with an ascending secondary one, negate the number in the tuple. sorted returns a new list, sort mutates in place and returns None, and sorting None values or mixed types raises TypeError. For anything expensive, precompute the key once with key= rather than inside a comparison.",
  "code": r'''rows = [
    {"name": "asha", "total": 900, "paid": True},
    {"name": "ravi", "total": 1200, "paid": False},
    {"name": "meera", "total": 1200, "paid": True},
]

print([r["name"] for r in sorted(rows, key=lambda r: r["total"], reverse=True)])
# ['ravi', 'meera', 'asha']  the tie keeps input order: the sort is stable

# total descending, paid first inside a tie
print([r["name"] for r in sorted(rows, key=lambda r: (-r["total"], not r["paid"]))])
# ['meera', 'ravi', 'asha']

names = ["Asha", "ravi", "Meera"]
print(sorted(names, key=str.lower))     # ['Asha', 'Meera', 'ravi']'''},
 {"name": "async and await: tasks, gather and cancellation",
  "body": "An async function returns a coroutine; nothing runs until something awaits it. The event loop runs one coroutine at a time and switches only at an await, which is why a blocking call inside async code stops everything. await runs a coroutine to completion; asyncio.create_task schedules it to run concurrently and gives you a handle; asyncio.gather waits for several and can return exceptions instead of raising the first. wait_for and asyncio.timeout put a limit on how long you will wait, and cancelling a task raises CancelledError inside it, which the coroutine must let propagate after cleaning up.",
  "code": r'''import asyncio
import httpx

async def fetch(client, url):
    r = await client.get(url, timeout=5)
    return url, r.status_code

async def main(urls):
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *(fetch(client, u) for u in urls),
            return_exceptions=True,
        )
    for item in results:
        if isinstance(item, Exception):
            print("failed:", type(item).__name__)
        else:
            print(item)

async def with_deadline(client, url):
    try:
        return await asyncio.wait_for(fetch(client, url), timeout=2)
    except asyncio.TimeoutError:
        return url, None

asyncio.run(main(["https://example.com", "https://example.org"]))'''},
 {"name": "Profiling before optimising",
  "body": "Guesswork about Python performance is usually wrong, because the time is in the C code you did not write, in a query, or in an allocation inside a loop. timeit measures one expression honestly, with repetitions and a warm interpreter; cProfile records every call with its own overhead and tells you which function dominates cumulative time. Read cumtime for the path and tottime for the function itself. Then fix the shape: a set instead of a list for membership, a generator instead of a list, one query instead of a thousand, a compiled library for the numeric loop. Re-measure after each change, because the next bottleneck is somewhere else.",
  "code": r'''import cProfile, pstats, timeit, random

rows = [{"name": "asha", "total": random.randint(0, 500)} for _ in range(100_000)]

def slow():
    return [r for r in rows if r["total"] > 100 and r["name"].startswith("a")]

cProfile.run("slow()", "prof.out")
pstats.Stats("prof.out").sort_stats("cumtime").print_stats(5)

print(timeit.timeit(slow, number=100))    # seconds for 100 runs

# the same work with one pass and no repeated attribute lookups
def faster():
    out = []
    for r in rows:
        if r["total"] > 100 and r["name"].startswith("a"):
            out.append(r)
    return out

print(timeit.timeit(faster, number=100))'''},
 {"name": "Timezones and JSON: the data that breaks at the edges",
  "body": "A naive datetime has no timezone and means whatever the reader assumes, so store UTC and convert for display. An aware datetime carries an offset; isoformat writes it, and fromisoformat reads it back. JSON has no date type and no decimal type: a datetime becomes a string by convention and money becomes a string or an integer of minor units, never a float. Pick one encoding for the API and keep it, or one service writes +05:30 and another writes a bare local time and nobody can tell which is which. For payloads, a custom default function or pydantic keeps the conversion in one place.",
  "code": r'''from datetime import datetime, timezone, timedelta
from decimal import Decimal
import json

IST = timezone(timedelta(hours=5, minutes=30))

aware = datetime(2026, 12, 28, 9, 0, tzinfo=IST)
print(aware.isoformat())                           # 2026-12-28T09:00:00+05:30
print(aware.astimezone(timezone.utc).isoformat())  # 2026-12-28T03:30:00+00:00
print(datetime.fromisoformat("2026-12-28T09:00:00+05:30") == aware)   # True

def default(o):
    if isinstance(o, Decimal):
        return str(o)
    if isinstance(o, datetime):
        return o.isoformat()
    raise TypeError(f"not serialisable: {type(o).__name__}")

print(json.dumps({"total": Decimal("1200.50"), "paid_at": aware}, default=default))
# {"total": "1200.50", "paid_at": "2026-12-28T09:00:00+05:30"}'''},
 {"name": "Threads that share state: locks and queues",
  "body": "A thread is a real OS thread, and the GIL makes each bytecode switch safe but not each statement: x += 1 is read, add, write, and the switch can land in the middle, so two threads lose an update. A Lock around the read-modify-write fixes it, and the lock must cover the whole operation, not part of it. The better design avoids shared state: put work on a queue.Queue and let workers take items, which gives you handover, backpressure and no lock of your own. A daemon thread dies with the process, so anything that must finish belongs in a thread you join or in a process you wait for.",
  "code": r'''import threading, queue

counter = 0
lock = threading.Lock()

def bump(n):
    global counter
    for _ in range(n):
        with lock:
            counter += 1

threads = [threading.Thread(target=bump, args=(10_000,)) for _ in range(4)]
for t in threads:
    t.start()
for t in threads:
    t.join()
print(counter)                     # 40000

jobs = queue.Queue()
for i in range(100):
    jobs.put(i)

def worker():
    while True:
        item = jobs.get()
        try:
            item * 2
        finally:
            jobs.task_done()

w = threading.Thread(target=worker, daemon=True)
w.start()
jobs.join()
print(jobs.unfinished_tasks)       # 0'''},
]

PAGE["concepts"].extend(MORE)

PAGE["mistakes"].extend([
 {"title": "Removing from a list while iterating it",
  "wrong": "for row in rows:\n    if row[\"skip\"]:\n        rows.remove(row)",
  "right": "rows = [r for r in rows if not r[\"skip\"]]",
  "why": "The for loop walks an index while the remove shifts every later element down, so the item after a removed one is skipped and some are never visited. The same bug appears as a dict changed size during iteration error. Build a new list with a comprehension, or iterate over a copy when you must mutate the original."},
 {"title": "A closure in a loop that captures the last value",
  "wrong": "handlers = [lambda: print(i) for i in range(3)]\nfor h in handlers:\n    h()            # prints 2, 2, 2",
  "right": "handlers = [lambda i=i: print(i) for i in range(3)]\nfor h in handlers:\n    h()            # prints 0, 1, 2",
  "why": "A closure captures the variable, not its value at definition time, so every lambda reads i when it is called, after the loop has finished. Bind the current value as a default argument, or use functools.partial, which does the same thing explicitly. This is the classic bug behind every button in a loop that acts on the last row."},
 {"title": "Comparing values with is",
  "wrong": "if status is \"paid\":\n    ship()",
  "right": "if status == \"paid\":\n    ship()",
  "why": "`is` asks whether two names point at the same object, which is not the question for a string, a number or a status that came from a database. It appears to work because CPython caches small integers and interns some literals, and it fails as soon as the value is built at runtime. Use `==` for values and `is` only for None, True, False and your own sentinels."},
])

PAGE["interview"].extend([
 {"q": "What does a decorator do, and how do you write one that takes arguments?",
  "a": "It takes a function and returns a replacement, so @timed above def f rebinds f to timed(f). The wrapper closes over the original and calls it, adding timing, retries or logging. With arguments you add a layer: retry(times=3) returns the decorator that is then applied. Copy the metadata with functools.wraps so the name, docstring and signature survive."},
 {"q": "What is the difference between is and ==?",
  "a": "`is` compares identity, whether both names point at the same object; `==` calls __eq__ and compares value. Use `is` for None and sentinels and `==` for everything else. Small integers and some strings are cached, so `is` can look correct for values until one is built at runtime, which is why it is a bug and not a style choice."},
 {"q": "What happens when you call a class?",
  "a": "The metaclass __call__ runs __new__ to create the instance, then __init__ on that instance if it is an instance of the class, then returns it. __new__ is for immutable types and singletons, __init__ for filling attributes. Overriding __eq__ without __hash__ makes instances unhashable, which is deliberate: equal mutable objects cannot have a stable hash."},
 {"q": "How does a for loop work on a custom object?",
  "a": "It calls iter() on the object, which calls __iter__, then next() until StopIteration. An iterable returns a fresh iterator; an iterator returns itself and holds the position. A generator is the short way to write one: yield pauses the frame, and the state stays until the next call."},
 {"q": "Why does a lambda in a loop capture the last value?",
  "a": "Closures capture the variable, not the value, and they look it up when called. By then the loop has finished and the variable holds its final value. Bind the value with a default argument, lambda i=i: i, or use functools.partial."},
 {"q": "How do you run twenty HTTP calls concurrently in Python?",
  "a": "If the client is async, asyncio.gather over the coroutines, with return_exceptions=True so one failure does not cancel the rest, and wait_for or asyncio.timeout around each. If it is a blocking client, a ThreadPoolExecutor with about as many workers as you need concurrency: threads are fine because the time is spent waiting, and the GIL is released during the call."},
 {"q": "A script takes four minutes. How do you find out why?",
  "a": "Measure, do not guess: timeit for a suspicious expression, cProfile plus pstats sorted by cumulative time for the whole run, and the database log for query time. Then fix the shape of the hot path, a set for membership, a generator for a big file, one query instead of a query per row, and measure again."},
 {"q": "How do you store and transmit timestamps?",
  "a": "Store UTC in a timestamptz column or an aware datetime, convert to the user's timezone only for display, and transmit ISO 8601 with an offset. Never store a naive local time, because two services in different regions will disagree about what it means. In JSON a datetime is a string by convention, and money is a string or integer minor units, never a float."},
 {"q": "Why does x += 1 lose updates across threads?",
  "a": "It is three operations: read x, add one, write x. The GIL can switch between them, so two threads read the same value and both write the same result, and one increment disappears. A Lock around the whole read-modify-write fixes it. Sharing a queue and letting one worker own the value avoids the problem instead of guarding it."},
])
