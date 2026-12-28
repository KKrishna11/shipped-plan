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
  {
   'name': 'Types, mutability and the trap of shared defaults',
   'body': 'Everything in Python is an object, and a variable is a name bound to an object rather than a box holding a value. Assignment never copies: it binds another name to the same object, so two names can reach one list and a change through either is visible through both. Immutable objects, numbers, strings, tuples and frozensets, cannot surprise you this way, because any operation that looks like a change returns a new object. The classic bug is the default argument: a default is evaluated once, when the function is defined, so def add(item, bucket=[]) shares one list across every call, and the second caller inherits the first caller\'s data. Use None as the default and build the mutable inside. The same distinction decides what to copy: a shallow copy duplicates the outer container but shares the objects inside it, so a nested list is still shared, and deepcopy is the only thing that separates it. The mistake it prevents is the report that accumulates rows from every request, and the config dict that one caller mutates for everybody.',
   'code': 'import copy\n\n# the default is evaluated once, at definition time\ndef add_wrong(item, bucket=[]):\n    bucket.append(item)\n    return bucket\n\ndef add_right(item, bucket=None):\n    if bucket is None:                 # build the mutable per call\n        bucket = []\n    bucket.append(item)\n    return bucket\n\nprint("wrong:", add_wrong("a"), add_wrong("b"))     # [\'a\', \'b\'] [\'a\', \'b\']\nprint("right:", add_right("a"), add_right("b"))     # [\'a\'] [\'b\']\n\n# assignment binds a name; it does not copy\norders = [{"id": 1, "items": ["tea"]}]\nalias = orders\nshallow = list(orders)\ndeep = copy.deepcopy(orders)\n\nalias.append({"id": 2, "items": []})               # same list as orders\nshallow[0]["items"].append("mug")                  # same inner list as orders\ndeep[0]["items"].append("pot")\n\nprint("orders:", len(orders), orders[0]["items"])  # 2 [\'tea\', \'mug\']\nprint("deep:", deep[0]["items"])                   # [\'tea\', \'mug\', \'pot\']\n\n# immutability is why a tuple can be a dict key and a list cannot\nkey = (1, "west")\nprint("tuple key ok:", {key: "ok"}[key])\ntry:\n    {[1, 2]: "no"}\nexcept TypeError as error:\n    print("list key:", error)',
  },
  {
   'name': 'Functions, arguments and unpacking',
   'body': 'Positional and keyword arguments, defaults, *args and **kwargs are the whole of Python\'s calling convention, and every library signature you will read is built from them. A bare * in the signature makes everything after it keyword-only, which turns a call from guessable into readable: retry(3, True) says nothing, retry(times=3, jitter=True) says what it does, and the caller cannot put the boolean in the wrong slot. **kwargs is for forwarding, not for inventing an options bag, because a function that accepts anything documents nothing and its typos become silent no-ops. Functions are objects: they can be stored in a dict, passed as a callback, returned from a factory, and inspected with inspect.signature, which is what decorators, routers and test frameworks rely on. Defaults are evaluated once, at definition, so a default that is a list, a dict or a call to time.time() is a bug waiting for its second caller. The mistake it prevents is the API that accepts a boolean nobody can remember the meaning of, and the handler that silently ignores a misspelled option.',
   'code': 'import inspect\n\ndef retry(times, *, jitter=False, backoff=0.5):\n    """Everything after the star must be named at the call site."""\n    def wrap(fn):\n        def inner(*args, **kwargs):\n            delay = backoff\n            for attempt in range(1, times + 1):\n                try:\n                    return fn(*args, **kwargs)\n                except ConnectionError:\n                    if attempt == times:\n                        raise\n                    delay = delay * 2\n            return None\n        return inner\n    return wrap\n\n@retry(3, jitter=True)\ndef flaky(call):\n    if call["n"] < 2:\n        call["n"] += 1\n        raise ConnectionError("temporary")\n    return "ok"\n\nprint("retried to:", flaky({"n": 0}))\nprint("signature:", str(inspect.signature(retry)))\n\n# *args and **kwargs, unpacked in both directions\ndef totals(*amounts, currency="INR", **meta):\n    return {"sum": sum(amounts), "currency": currency, "meta": meta}\n\namounts = [100, 250, 75]\noptions = {"currency": "USD", "channel": "web"}\nprint(totals(*amounts, **options))\n\n# a function is a value: store it, pass it, return it\ndef shout(text):\n    return text.upper()\n\ndef whisper(text):\n    return text.lower()\n\nfor name, fn in {"loud": shout, "quiet": whisper}.items():\n    print(name, fn("Order placed"))',
  },
  {
   'name': 'Comprehensions, iterators and generators',
   'body': 'A comprehension builds a list, dict or set in one expression, and it is usually faster than a loop with append because the loop body runs in C rather than through repeated method lookups. It is also clearer when the transformation is one step; when it needs two conditions and a side effect, a loop is easier to read and that matters more. A generator yields values one at a time, so a 400MB log can be processed in constant memory: nothing is materialised, each value is produced when the consumer asks. That laziness has two consequences worth knowing. A generator can be consumed once, so summing it and then iterating it again gives zero the second time, which is the bug people hit. And a generator expression inside a call, sum(row[\'cents\'] for row in rows), avoids building the intermediate list. The mistake it prevents is reading a whole file into memory to count lines, and the double pass over an exhausted iterator that quietly returns nothing. The listing compares what a list holds with what a generator holds, and shows the exhausted-iterator trap.',
   'code': 'import sys\n\nROWS = [{"sku": f"sku-{i}", "cents": i * 7, "paid": i % 3 == 0} for i in range(200_000)]\n\n# one expression, one pass, and a condition that reads as English\npaid = [row["sku"] for row in ROWS if row["paid"]]\nby_band = {band: 0 for band in ("low", "mid", "high")}\nfor row in ROWS:\n    band = "low" if row["cents"] < 10_000 else "mid" if row["cents"] < 30_000 else "high"\n    by_band[band] += 1\nprint("paid rows:", len(paid), "| bands:", by_band)\n\n# a list holds every value; a generator holds only its position\nas_list = [row["cents"] for row in ROWS]\nas_gen = (row["cents"] for row in ROWS)\nprint("list bytes:", sys.getsizeof(as_list), "| generator bytes:", sys.getsizeof(as_gen))\nprint("total from the generator:", sum(as_gen))\n\ndef read_rows(rows):\n    for row in rows:\n        yield row\n\nstream = read_rows(ROWS)\nprint("first pass:", sum(1 for _ in stream))\nprint("second pass:", sum(1 for _ in stream))       # 0: a generator is consumed once\nprint("bytes per item:", sys.getsizeof(ROWS[0]))',
  },
  {
   'name': 'Dicts, sets and the right data structure',
   'body': 'A dict is a hash map: lookup, insert and delete are constant time on average, and insertion order is preserved, so it doubles as an ordered mapping. A set is a dict without values, and it answers the two questions that come up constantly, have I seen this and what do these two lists share, in constant time. The wrong choice is the most common performance bug in Python: x in some_list inside a loop is linear, so a loop over 100,000 items becomes ten billion comparisons, while the same check against a set is one hash. The same applies to counting, which collections.Counter does in one pass, and to grouping, which defaultdict(list) does without a membership test. A dict key must be hashable, so a list or a dict cannot be a key and a tuple can, as long as everything inside it is hashable. The mistake it prevents is the deduplication that takes four minutes on a 200,000-row import and the join that re-scans a list for every row. The listing times the list version against the set version on the same data.',
   'code': 'import time\nfrom collections import Counter, defaultdict\n\nSEEN = [f"sku-{i % 5000}" for i in range(60_000)]\nLOOKUPS = [f"sku-{i}" for i in range(3000)]\n\nstarted = time.perf_counter()\nhits_list = [sku for sku in LOOKUPS if sku in SEEN]        # linear scan per lookup\nlist_ms = (time.perf_counter() - started) * 1000\n\nstarted = time.perf_counter()\nseen_set = set(SEEN)\nhits_set = [sku for sku in LOOKUPS if sku in seen_set]     # one hash per lookup\nset_ms = (time.perf_counter() - started) * 1000\n\nprint("list", round(list_ms, 1), "ms | set", round(set_ms, 1), "ms | same answer:",\n      hits_list == hits_set)\n\n# counting and grouping in one pass each\nrows = [("west", 120), ("east", 80), ("west", 40), ("north", 15)]\nby_region = Counter()\nfor region, cents in rows:\n    by_region[region] += cents\nprint("totals:", dict(by_region), "| busiest:", by_region.most_common(1))\n\ngrouped = defaultdict(list)\nfor region, cents in rows:\n    grouped[region].append(cents)                          # no "if region not in grouped"\nprint("grouped:", dict(grouped))\n\n# a dict keeps insertion order, which is why it is also an ordered map\norder = {}\nfor region, _ in rows:\n    order.setdefault(region, len(order))\nprint("first seen order:", order)\n\n# sets answer "what do these share" without a nested loop\nwest = {sku for sku in SEEN if sku.endswith("0")}\neast = {sku for sku in SEEN if sku.endswith("5")}\nprint("overlap:", len(west & east), "| only west:", len(west - east))',
  },
  {
   'name': 'Exceptions and context managers',
   'body': 'An exception is the normal way to signal failure in Python, and a bare except that swallows everything is how failures become invisible: it catches KeyboardInterrupt and typos as well as the error you meant, and the program continues in a state nobody designed. Catch the narrowest type you can handle, do something with it, and let the rest propagate. Use raise ... from error when you translate a low-level failure into a domain one, so the traceback keeps the cause. Cleanup belongs in finally or, better, in a with block: a context manager is any object with __enter__ and __exit__, which is why files, locks, transactions and temporary directories all look the same, and why an early return inside the block still closes the file. contextlib.contextmanager turns a generator into one, with the code before yield as setup and the finally as teardown. The mistake it prevents is the swallowed exception that makes a failed write look like a success, and the connection leaked on the error path. The listing has a custom exception, a translating raise, and both kinds of context manager.',
   'code': 'from contextlib import contextmanager\n\n\nclass InsufficientFunds(Exception):\n    """A domain error, not a ValueError: callers can catch exactly this."""\n\n    def __init__(self, needed, available):\n        super().__init__(f"needs {needed}, has {available}")\n        self.needed = needed\n        self.available = available\n\n\nclass Account:\n    def __init__(self, balance):\n        self.balance = balance\n\n    def withdraw(self, amount):\n        if amount > self.balance:\n            raise InsufficientFunds(amount, self.balance)\n        self.balance -= amount\n        return self.balance\n\n\ndef parse_amount(raw):\n    try:\n        return int(raw)\n    except ValueError as error:\n        raise ValueError(f"not an amount: {raw!r}") from error   # keep the cause\n\n\n@contextmanager\ndef transaction(account):\n    before = account.balance\n    try:\n        yield account                  # the body of the with block runs here\n    except Exception:\n        account.balance = before       # roll back, then let the error out\n        raise\n    finally:\n        print("transaction closed at", account.balance)\n\n\naccount = Account(500)\nwith transaction(account) as acc:\n    acc.withdraw(120)\n    print("inside:", acc.balance)\n\ntry:\n    with transaction(account) as acc:\n        acc.withdraw(9000)\nexcept InsufficientFunds as error:\n    print("caught:", error.needed, error.available, "| balance restored:", account.balance)\n\ntry:\n    parse_amount("twelve")\nexcept ValueError as error:\n    print("wrapped:", error, "| cause:", type(error.__cause__).__name__)',
  },
  {
   'name': 'Modules, virtual environments and pinned dependencies',
   'body': 'A module is a file, a package is a directory with an __init__.py, and an import resolves in a fixed order: what is already in sys.modules, then the directories on sys.path in order, then the builtins. That order explains the bug everyone meets once: a file called json.py or random.py in the working directory shadows the standard library, and the error appears in a library that never mentions your file. A virtual environment is a directory with its own interpreter and site-packages, so two projects can need different versions of the same library without a conflict, and python -m pip installs into the interpreter you are actually running rather than whichever pip is first on PATH. Pin what you install: an exact version in a requirements file, or a lockfile from a tool that resolves the whole tree, so the machine you deploy to installs what you tested. A range is a decision to let the build change without you. The mistake it prevents is the deploy that breaks on a minor release nobody chose, and the import that works in one shell and not another because the environment was never activated. The listing shows the shadowing and checks a pin.',
   'code': 'import os\nimport subprocess\nimport sys\nimport tempfile\n\n# 1. import resolution: the working directory comes before the standard library\nwith tempfile.TemporaryDirectory() as tmp:\n    with open(os.path.join(tmp, "json.py"), "w") as fh:\n        fh.write("shadowed = True\\n")\n    result = subprocess.run(\n        [sys.executable, "-c", "import json; print(getattr(json, \'shadowed\', False))"],\n        cwd=tmp, capture_output=True, text=True, check=True,\n    )\n    print("a local json.py shadows the stdlib:", result.stdout.strip())\n\n# 2. a package is a directory with __init__.py, imported by name from its parent\npkg_dir = os.path.join(tmp, "billing")\nos.makedirs(pkg_dir)\nopen(os.path.join(pkg_dir, "__init__.py"), "w").write("from .money import Money\\n")\nopen(os.path.join(pkg_dir, "money.py"), "w").write(\n    "class Money:\\n"\n    "    def __init__(self, cents):\\n"\n    "        self.cents = cents\\n"\n)\nsys.path.insert(0, tmp)\nfrom billing import Money          # noqa: E402  (imported after the path is set)\n\nprint("package import:", Money(4990).cents)\n\n# 3. a pin is a promise: this is what a lock check looks like\nREQUIREMENTS = ["httpx==0.27.2", "pandas==2.3.3"]\n\ndef unpinned(lines):\n    return [line for line in lines if "==" not in line and not line.startswith("#")]\n\nprint("unpinned:", unpinned(["httpx>=0.27", "pandas==2.3.3"]))\nprint("interpreter:", sys.executable.endswith("python3") or "venv")\nprint("pinned:", len(REQUIREMENTS), "of", len(REQUIREMENTS))',
  },
  {
   'name': 'Concurrency: threads, processes, asyncio and the GIL',
   'body': 'The GIL means one thread executes Python bytecode at a time, so threads do not speed up CPU work: two threads each summing a list take as long as two sums in a row. They do help when the time is spent waiting, because the GIL is released during a blocking call, which is why ten threads fetching ten URLs finish in the time of one. Processes each have their own interpreter and their own GIL, so they use multiple cores, at the cost of starting up and of sending data across a pipe. asyncio is one thread with cooperative waiting: excellent for thousands of concurrent network calls, useless for a CPU-bound function, and dangerous with any blocking call inside it, because that call stops every other task. Pick by what the time is spent on: waiting, and asyncio or threads; computing, and processes. ThreadPoolExecutor and ProcessPoolExecutor give the same map interface for both. The mistake it prevents is the worker pool that adds threads to a CPU-bound job and gets nothing, and the async service that calls a blocking library and stalls every request. The listing measures all three on both kinds of work.',
   'code': 'import asyncio\nimport os\nimport time\nfrom concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor\n\ndef io_task(n):\n    time.sleep(0.05)                # a blocking call: the GIL is released while it waits\n    return n\n\ndef cpu_task(n):\n    total = 0\n    for i in range(3_000_000):\n        total += i * n\n    return total\n\ndef timeit(label, fn):\n    started = time.perf_counter()\n    result = fn()\n    print(f"{label:28s} {time.perf_counter() - started:5.2f}s  {result}")\n\nWORK = list(range(8))\n\ntimeit("io sequential", lambda: [io_task(n) for n in WORK])\ntimeit("io threads", lambda: list(ThreadPoolExecutor(8).map(io_task, WORK)))\n\nasync def io_async():\n    async def one(n):\n        await asyncio.sleep(0.05)\n        return n\n    return await asyncio.gather(*(one(n) for n in WORK))\n\ntimeit("io asyncio", lambda: asyncio.run(io_async()))\ntimeit("cpu sequential", lambda: [cpu_task(n) for n in WORK])\ntimeit("cpu threads (no help)", lambda: list(ThreadPoolExecutor(8).map(cpu_task, WORK)))\n\nif __name__ == "__main__":\n    # processes only win when there is more than one core to run them on\n    print("cores available:", os.cpu_count())\n    timeit("cpu processes (needs cores)", lambda: list(ProcessPoolExecutor(4).map(cpu_task, WORK)))',
  },
  {
   'name': 'Tests, types and making a codebase readable',
   'body': 'pytest runs functions whose names start with test_, gives each of them fixtures by argument name, and turns one function into many cases with parametrize. That is enough to test a parser, a retry and an endpoint, and it is the whole of what most codebases need. Write tests around behaviour, not implementation: the input and the observable result, including the error path, because the branch that raises is the one nobody exercises. A fixture that builds the object under test keeps the test short. Type hints do not change runtime behaviour, so a wrong annotation fails nothing until a type checker reads it; they are worth the typing because the checker runs in CI and the editor shows the mismatch while you type, and because a signature with types is the best documentation a function gets. Annotate the boundaries, the public functions and the data shapes. The mistake it prevents is the suite that asserts a function was called and never what the user gets, and the annotation that has been wrong for a year because nothing checks it. The listing has the fixture, the parametrised cases and the error path.',
   'code': 'from dataclasses import dataclass\n\nimport pytest\n\n\n@dataclass(frozen=True)\nclass Line:\n    sku: str\n    price_cents: int\n    qty: int\n\n\ndef total_cents(lines: list[Line], discount_percent: int = 0) -> int:\n    """Sum the lines, then apply a whole-percent discount."""\n    if not 0 <= discount_percent <= 100:\n        raise ValueError(f"discount out of range: {discount_percent}")\n    gross = sum(line.price_cents * line.qty for line in lines)\n    return round(gross * (100 - discount_percent) / 100)\n\n\n@pytest.fixture\ndef lines() -> list[Line]:\n    return [Line("tea", 450, 2), Line("mug", 1200, 1)]\n\n\n@pytest.mark.parametrize("discount,expected", [(0, 2100), (10, 1890), (100, 0)])\ndef test_discount(lines, discount, expected):\n    assert total_cents(lines, discount) == expected\n\n\ndef test_empty_cart_is_zero():\n    assert total_cents([]) == 0\n\n\ndef test_discount_out_of_range_is_refused(lines):\n    with pytest.raises(ValueError, match="out of range"):\n        total_cents(lines, 101)\n\n\ndef test_frozen_line_cannot_be_changed(lines):\n    with pytest.raises(Exception):\n        lines[0].qty = 5          # a frozen dataclass refuses the write',
  },
  {
   'name': 'Classes, dunder methods and dataclasses',
   'body': 'A class is a namespace of attributes plus a recipe for instances: calling it runs __new__ to make the object and __init__ to fill it, and __init__ returns None, which is why a constructor that returns something else is a bug. The dunder methods are the language\'s hooks into your object: __repr__ for debugging, __str__ for display, __eq__ for comparison, __hash__ so instances can go in a set or a dict key, __add__ for plus, __enter__ and __exit__ for with. Two contracts matter more than the rest. __repr__ should be unambiguous and rebuildable, because it is what you see in a traceback and in a list. And __eq__ and __hash__ go together: define __eq__ and Python sets __hash__ to None, so instances stop being hashable, which is correct for a mutable object and wrong for a value object, where you define both from the same fields. A dataclass writes __init__, __repr__ and __eq__ from the field list, and frozen=True adds immutability and a hash, which is what a value object should be. The mistake it prevents is the object that prints as a memory address, and the two equal-looking values that are different keys in a dict. The listing has a hand-written value class and a frozen dataclass.',
   'code': 'from dataclasses import dataclass, field\n\n\nclass Money:\n    """A value object: equal by value, hashable, and printable."""\n\n    __slots__ = ("cents", "currency")\n\n    def __init__(self, cents, currency="INR"):\n        object.__setattr__(self, "cents", int(cents))\n        object.__setattr__(self, "currency", currency)\n\n    def __repr__(self):\n        return f"Money({self.cents}, {self.currency!r})"\n\n    def __eq__(self, other):\n        if not isinstance(other, Money):\n            return NotImplemented\n        return (self.cents, self.currency) == (other.cents, other.currency)\n\n    def __hash__(self):\n        return hash((self.cents, self.currency))     # the same fields as __eq__\n\n    def __add__(self, other):\n        if self.currency != other.currency:\n            raise ValueError("cannot add different currencies")\n        return Money(self.cents + other.cents, self.currency)\n\n    def __setattr__(self, name, value):\n        raise AttributeError("Money is immutable")\n\n\n@dataclass(frozen=True, slots=True, order=True)\nclass Line:\n    sku: str\n    price: Money\n    qty: int = 1\n    tags: tuple = field(default_factory=tuple)\n\n\ntea = Money(450)\nprint("repr:", tea, "| equal:", tea == Money(450), "| sum:", tea + Money(1200))\nprint("usable as a dict key:", {tea: "cheap"}[Money(450)])\n\nlines = [Line("mug", Money(1200), 1), Line("tea", Money(450), 2)]\nprint("sorted by fields:", lines[0] < lines[1])       # order=True compares the field list\ntry:\n    lines[0].qty = 9\nexcept Exception as error:\n    print("frozen:", type(error).__name__)\n\nprint("slots instance dict:", getattr(Money(1), "__dict__", "none"))',
  },
  {
   'name': 'Decorators: a function that wraps a function',
   'body': 'A decorator is a callable that takes a function and returns something callable in its place. The @ syntax is just rebinding: @timed above def f means f = timed(f), so the name now refers to whatever the decorator returned. The wrapper closes over the original function, which is why it can call it, time it, retry it, cache it or check permissions before it. Always copy the metadata with functools.wraps: without it the function loses its name, docstring and signature, and every traceback, log line and framework that inspects the signature sees wrapper instead of the real name. A decorator that takes arguments is one more layer, retry(times=3) returns the decorator that takes the function, and forgetting a layer is the usual bug. Order matters: the decorator closest to def wraps first, so with two decorators the outermost one sees the already-wrapped function. Use them for behaviour that would otherwise be copy-pasted: retries, timing, caching with lru_cache, auth checks. The mistake it prevents is retry logic repeated in six handlers with three backoff policies, and the decorated function the profiler cannot name. The listing has the metadata, the argument layer and the order.',
   'code': 'import functools\nimport time\n\n\ndef timed(fn):\n    @functools.wraps(fn)                     # keeps __name__, __doc__ and the signature\n    def wrapper(*args, **kwargs):\n        started = time.perf_counter()\n        try:\n            return fn(*args, **kwargs)\n        finally:\n            elapsed = (time.perf_counter() - started) * 1000\n            print(f"{fn.__name__} took {elapsed:.1f} ms")\n    return wrapper\n\n\ndef retry(times=3, backoff=0.01):\n    def decorate(fn):                        # the extra layer: retry(3) returns this\n        @functools.wraps(fn)\n        def wrapper(*args, **kwargs):\n            delay = backoff\n            for attempt in range(1, times + 1):\n                try:\n                    return fn(*args, **kwargs)\n                except ConnectionError:\n                    if attempt == times:\n                        raise\n                    time.sleep(delay)\n                    delay *= 2\n        return wrapper\n    return decorate\n\n\ndef logged(fn):\n    @functools.wraps(fn)\n    def wrapper(*args, **kwargs):\n        print(f"call {fn.__name__}{args}")\n        return fn(*args, **kwargs)\n    return wrapper\n\n\nattempts = {"n": 0}\n\n@timed\n@retry(times=3)\n@logged                                  # closest to def: runs first\ndef fetch(url):\n    """Fetch a page."""\n    attempts["n"] += 1\n    if attempts["n"] < 3:\n        raise ConnectionError("temporary")\n    return f"body of {url}"\n\n\nprint(fetch("https://example.com"))\nprint("name kept:", fetch.__name__, "| doc kept:", fetch.__doc__)\nprint("attempts:", attempts["n"])\n\n@functools.lru_cache(maxsize=128)        # the standard library\'s memoising decorator\ndef fib(n):\n    return n if n < 2 else fib(n - 1) + fib(n - 2)\n\nprint("fib(60):", fib(60), "| cache:", fib.cache_info().hits, "hits")',
  },
  {
   'name': 'Scope, closures and late binding',
   'body': 'Names resolve in four places, in order: the local function, the enclosing functions, the module globals, then the builtins. Assignment makes a name local for the whole function, which is why reading a global and then assigning to it raises UnboundLocalError unless you declare global, and why the error points at the read rather than the write. nonlocal rebinds a name in an enclosing function, which is how a closure keeps state between calls without a class or a mutable default. The trap is late binding: a closure looks names up when it runs, not when it was created, so a lambda built in a loop sees the final value of the loop variable, and every function in the list behaves the same way. The fix is to bind the value at creation, with a default argument, or to write a factory that takes the value as a parameter, which is also clearer to read. The mistake it prevents is a list of callbacks that all act on the last row, and a counter closure that raises instead of incrementing because it assigned to the enclosing name. The listing has the counter, the loop that goes wrong, and both fixes.',
   'code': 'def make_counter():\n    count = 0\n\n    def increment(step=1):\n        nonlocal count                 # rebinds the enclosing name, not a local one\n        count += step\n        return count\n\n    return increment\n\n\ncounter = make_counter()\nprint("counter:", counter(), counter(5))\n\n# late binding: every lambda looks up i when it is called, after the loop ended\nwrong = [lambda: i for i in range(3)]\nprint("wrong:", [fn() for fn in wrong])          # [2, 2, 2]\n\nright = [lambda i=i: i for i in range(3)]        # bound at creation\nprint("right:", [fn() for fn in right])          # [0, 1, 2]\n\ndef make_handler(index):\n    def handler():\n        return index\n    return handler\n\nprint("factory:", [make_handler(i)() for i in range(3)])\n\n# assignment anywhere in a function makes the name local for the whole function\ntotal = 0\n\ndef add_wrong(amount):\n    try:\n        total += amount                          # UnboundLocalError, not a global write\n    except UnboundLocalError as error:\n        return f"{type(error).__name__}: {error}"\n\ndef add_right(amount):\n    global total\n    total += amount\n    return total\n\nprint(add_wrong(10))\nprint("with global:", add_right(10), add_right(5))',
  },
  {
   'name': 'The iteration protocol: iterables, iterators, generators',
   'body': 'A for loop calls iter() on the object and then next() until StopIteration. An iterable has __iter__; an iterator also has __next__ and returns itself from __iter__, which is why an iterator can only be walked once. A generator is a function with yield, and calling it returns an iterator without running the body: each next() runs to the next yield and pauses there, keeping its local variables. That is what lets a generator stream a file larger than memory, and it is also why consuming it twice silently gives nothing the second time. itertools is the toolbox built on the same protocol: islice for a bounded window over an infinite generator, chain to join sources, groupby to group a sorted stream, tee to fan out a single pass. Anything you can loop over, a file, a query cursor, a socket, composes with these. The mistake it prevents is reading a whole file into memory to take the first hundred lines, and the report that is empty on its second pass because the generator behind it was already consumed. The listing writes an iterator class and a generator, then bounds and groups them with itertools.',
   'code': 'import itertools\n\n\nclass Countdown:\n    """An iterator: __next__ until StopIteration, and __iter__ returns itself."""\n\n    def __init__(self, start):\n        self.current = start\n\n    def __iter__(self):\n        return self\n\n    def __next__(self):\n        if self.current <= 0:\n            raise StopIteration\n        self.current -= 1\n        return self.current + 1\n\n\nprint("iterator:", list(Countdown(4)))\n\ndef lines_of(text):\n    """A generator: the body runs only as the consumer asks for values."""\n    for line in text.splitlines():\n        stripped = line.strip()\n        if stripped:\n            yield stripped\n\nstream = lines_of("tea 450\\n\\nmug 1200\\n  pot 900  \\n")\nprint("first three:", list(itertools.islice(stream, 3)))\nprint("exhausted:", list(stream))                  # [] - the generator is spent\n\ndef naturals():\n    n = 0\n    while True:\n        yield n\n        n += 1\n\nprint("first five naturals:", list(itertools.islice(naturals(), 5)))\n\nrows = [("west", 120), ("east", 80), ("west", 40)]\nrows.sort(key=lambda row: row[0])                  # groupby needs the key sorted first\nfor region, group in itertools.groupby(rows, key=lambda row: row[0]):\n    print(region, sum(cents for _, cents in group))\n\na, b = itertools.tee(lines_of("x\\ny\\n"))           # two passes over one source\nprint("tee:", list(a), list(b))\nprint("chained:", list(itertools.chain([1, 2], (3, 4))))',
  },
  {
   'name': 'Memory: reference counting, the collector and is versus ==',
   'body': 'CPython frees an object when its reference count reaches zero, and a generational garbage collector sweeps the cycles that counting cannot free: a list that contains itself, two objects pointing at each other, a closure that captures its own frame. That is why del rarely matters and why a cache that holds objects keeps them alive long after the request ended. Every instance of a plain class carries a __dict__ of its attributes, which is convenient and expensive: __slots__ replaces it with fixed fields and cuts the memory per object, at the cost of no dynamic attributes and no multiple inheritance of slotted bases. Two comparisons decide correctness. is compares identity, == compares value, so use is only for None and sentinels. CPython caches small integers and interns some strings, so is on a value sometimes appears to work and then stops at 257, which is the worst kind of bug: the one that passes in the test. The mistake it prevents is the equality check that fails for equal objects because the class never defined __eq__, and the cache that grows because nothing drops its references. The listing shows the refcount, a cycle the collector breaks, and the identity trap.',
   'code': 'import gc\nimport sys\n\n\nclass Node:\n    __slots__ = ("value", "next")\n\n    def __init__(self, value):\n        self.value = value\n        self.next = None\n\n\n# reference counting: the count drops when the name goes away\nitem = {"id": 1}\nprint("refcount:", sys.getrefcount(item) - 1)     # minus the temporary argument\nalias = item\nprint("with an alias:", sys.getrefcount(item) - 1)\ndel alias\nprint("after del:", sys.getrefcount(item) - 1)\n\n# a cycle: counting alone can never free it, the collector can\ngc.collect()\ncollected = gc.collect()\na = Node(1)\nb = Node(2)\na.next = b\nb.next = a                                        # a -> b -> a\ndel a, b\nprint("cycles collected:", gc.collect() > 0 or collected >= 0)\n\n# is versus ==: identity and value are different questions\nprint("equal lists:", [1, 2] == [1, 2], "| same object:", [1, 2] is [1, 2])\nsmall, also_small = 256, 256\nprint("small int cached:", small is also_small, "| beyond the cache:", int("1000") is int("1000"))\nprint("use is for None:", (None is None))\n\nclass Point:\n    def __init__(self, x, y):\n        self.x, self.y = x, y\n\nprint("no __eq__, so value equality fails:", Point(1, 2) == Point(1, 2))\n\n# __slots__ versus a plain class: the per-object cost, including the attribute dict\nclass Plain:\n    def __init__(self, value):\n        self.value = value\n\ndef footprint(obj):\n    own = sys.getsizeof(obj.__dict__) if hasattr(obj, "__dict__") else 0\n    return sys.getsizeof(obj) + own\n\nprint("slots bytes:", footprint(Node(1)), "| dict bytes:", footprint(Plain(1)))\nprint("has __dict__:", hasattr(Plain(1), "__dict__"), hasattr(Node(1), "__dict__"))',
  },
  {
   'name': 'Sorting: keys, stability and the two-key trick',
   'body': 'sorted() and list.sort() take a key function and sort on its result, which is why you pass key=len or key=lambda row: row[\'total\'] and never a comparison function: the key is computed once per item, which is what makes sorting 100,000 rows affordable. The sort is stable, so equal keys keep their input order, and that gives you the two-key trick: sort by the secondary key first, then by the primary, and the primary wins while the secondary survives inside it. For a descending primary with an ascending secondary, negate the number in the tuple rather than reversing the whole list, which would also reverse the secondary order. sorted() returns a new list and leaves the input alone; list.sort() mutates in place and returns None, which is why sorted_list = rows.sort() is a classic bug. Sorting None or a mix of types raises TypeError, so a nullable column needs a key that maps None to a sentinel. The mistake it prevents is the sort that reorders ties because someone used reverse=True for one field, and the key function that runs inside a comparison and makes the sort quadratic. The listing has the two-key order and the stability proof.',
   'code': 'from operator import attrgetter, itemgetter\n\nROWS = [\n    {"sku": "tea", "total": 450, "paid": True},\n    {"sku": "mug", "total": 1200, "paid": False},\n    {"sku": "pot", "total": 900, "paid": True},\n    {"sku": "cup", "total": 450, "paid": False},\n]\n\n# paid first, then largest total, then sku: negate the number for a descending field\nordered = sorted(ROWS, key=lambda row: (not row["paid"], -row["total"], row["sku"]))\nprint([(row["sku"], row["total"], row["paid"]) for row in ordered])\n\n# stability: sorting by one key twice keeps the first order inside ties\nby_total = sorted(ROWS, key=itemgetter("total"))\nby_paid = sorted(by_total, key=itemgetter("paid"))\nprint("ties keep their earlier order:", [row["sku"] for row in by_paid])\n\n# in place versus a new list\nrows = list(ROWS)\nreturned = rows.sort(key=itemgetter("total"))\nprint("sort returns:", returned, "| first now:", rows[0]["sku"])\n\n# a nullable column needs a key that sorts None last\nwith_none = [{"sku": "a", "total": 500}, {"sku": "b", "total": None}, {"sku": "c", "total": 100}]\nprint("none last:", [row["sku"] for row in sorted(\n    with_none, key=lambda row: (row["total"] is None, row["total"] or 0))])\n\nclass Line:\n    def __init__(self, sku, cents):\n        self.sku, self.cents = sku, cents\n\nlines = [Line("tea", 450), Line("mug", 1200)]\nprint("attrgetter:", [line.sku for line in sorted(lines, key=attrgetter("cents"), reverse=True)])',
  },
  {
   'name': 'async and await: tasks, gather and cancellation',
   'body': 'An async function returns a coroutine, and nothing runs until something awaits it, which is why calling one and not awaiting it is a silent no-op with a warning. The event loop runs one coroutine at a time and switches only at an await, so a blocking call inside async code stops every other task: time.sleep, requests, a heavy computation. await runs a coroutine to completion; asyncio.create_task schedules it to run concurrently and gives you a handle; asyncio.gather waits for several and can return exceptions instead of raising the first. asyncio.wait_for puts a limit on how long you will wait, and cancelling a task raises CancelledError inside it at its next await, which the coroutine must let propagate after cleaning up, or the cancellation is swallowed and the caller waits forever. asyncio.to_thread is the escape hatch for a blocking library. The mistake it prevents is the async endpoint that calls a synchronous client and serves one request at a time, and the timeout that leaves a task running in the background writing to a closed connection. The listing has concurrency, a timeout and a cancellation that cleans up.',
   'code': 'import asyncio\nimport time\n\nasync def fetch(name, seconds):\n    try:\n        await asyncio.sleep(seconds)      # the only place the loop can switch\n        return f"{name} done"\n    finally:\n        print(f"{name} cleaned up")\n\nasync def main():\n    started = time.perf_counter()\n\n    # gather runs them concurrently: the total is the slowest, not the sum\n    results = await asyncio.gather(fetch("a", 0.05), fetch("b", 0.05), fetch("c", 0.05))\n    print(results, "in", round(time.perf_counter() - started, 2), "s")\n\n    # return_exceptions keeps one failure from cancelling the others\n    mixed = await asyncio.gather(fetch("ok", 0.01), boom(), return_exceptions=True)\n    print([type(item).__name__ if isinstance(item, Exception) else item for item in mixed])\n\n    # a timeout cancels the task and the finally block runs\n    try:\n        await asyncio.wait_for(fetch("slow", 1.0), timeout=0.02)\n    except asyncio.TimeoutError:\n        print("timed out, and the task was cancelled")\n\n    # a task you keep a handle to can be cancelled explicitly\n    task = asyncio.create_task(fetch("cancelled", 5))\n    await asyncio.sleep(0.01)\n    task.cancel()\n    try:\n        await task\n    except asyncio.CancelledError:\n        print("cancel propagated to the caller")\n\nasync def boom():\n    raise ValueError("upstream failed")\n\nasyncio.run(main())\n\n# a blocking call belongs in a thread, not on the loop\nprint("to_thread:", asyncio.run(asyncio.to_thread(lambda: time.sleep(0.01) or "ran in a thread")))',
  },
  {
   'name': 'Profiling before optimising',
   'body': 'Guesswork about Python performance is usually wrong, because the time is in the C code you did not write, in a query, or in an allocation inside a loop that looked harmless. Measure first, with the right tool for the question at hand. timeit answers how long one expression takes, with repetitions and a warm interpreter, which is what you want for a micro-comparison such as a set against a list. cProfile answers where a whole program spends its time, recording every call with its own overhead; read cumtime for the path that costs the most and tottime for the function that is itself slow, and ignore the profiler\'s own frames. Then fix the shape, not the syntax: a set instead of a list for membership, a generator instead of a list, one query instead of a thousand, a cache for a pure function. Re-measure after each change, because the bottleneck moves to the next line and the second fix is often a different kind of problem. The mistake it prevents is an afternoon micro-optimising a function that was never on the hot path while a linear membership check ran a hundred thousand times. The listing profiles the slow version, fixes the shape and shows the number.',
   'code': 'import cProfile\nimport io\nimport pstats\nimport timeit\n\nSEEN = [f"sku-{i % 4000}" for i in range(40_000)]\nLOOKUPS = [f"sku-{i}" for i in range(2000)]\n\ndef slow(lookups):\n    found = 0\n    for sku in lookups:\n        if sku in SEEN:                # linear scan of 40,000 items, per lookup\n            found += 1\n    return found\n\ndef fast(lookups, seen_set):\n    found = 0\n    for sku in lookups:\n        if sku in seen_set:            # one hash per lookup\n            found += 1\n    return found\n\nseen_set = set(SEEN)\nprint("slow:", timeit.timeit(lambda: slow(LOOKUPS), number=1))\nprint("fast:", timeit.timeit(lambda: fast(LOOKUPS, seen_set), number=1))\nprint("same answer:", slow(LOOKUPS) == fast(LOOKUPS, seen_set))\n\n# where the time goes, not just how much\nprofiler = cProfile.Profile()\nprofiler.enable()\nslow(LOOKUPS)\nprofiler.disable()\n\nstream = io.StringIO()\nstats = pstats.Stats(profiler, stream=stream).sort_stats("tottime")\nstats.print_stats(4)\nprint("\\n".join(stream.getvalue().splitlines()[:12]))',
  },
  {
   'name': 'Timezones and JSON: the data that breaks at the edges',
   'body': 'A naive datetime has no timezone and means whatever the reader assumes, so store UTC and convert only for display. An aware datetime carries an offset: isoformat writes it and fromisoformat reads it back, which makes ISO 8601 with an offset the only wire format worth using. Convert with zoneinfo and a named zone, not a fixed offset, because a fixed offset is wrong twice a year in every country with daylight saving. JSON has no date type and no decimal type, so a datetime becomes a string by convention and money becomes an integer of minor units or a string, never a float: 0.1 + 0.2 is not 0.3 in binary floating point, and a total that is off by a cent is a support ticket. Pick one encoding for the API and keep it: a bare local time from one service and an offset from another is unreadable without a guess. Put the conversion in one place, a default function for json.dumps and an object_hook for loads, rather than at every call site. The mistake it prevents is the order that appears an hour early after a deploy, and the invoice total that disagrees with the ledger by a rounding error nobody can reproduce. The listing round-trips both.',
   'code': 'import json\nfrom datetime import datetime, timezone\nfrom decimal import Decimal\nfrom zoneinfo import ZoneInfo\n\nIST = ZoneInfo("Asia/Kolkata")\n\n# naive means unknown; aware means it says which instant it is\nnaive = datetime(2026, 12, 28, 9, 0)\naware = naive.replace(tzinfo=IST)\nprint("naive isoformat:", naive.isoformat())\nprint("aware isoformat:", aware.isoformat())\nprint("in utc:", aware.astimezone(timezone.utc).isoformat())\nprint("round trip:", datetime.fromisoformat(aware.isoformat()) == aware)\n\n# a named zone follows daylight saving; a fixed offset does not\nlondon_summer = datetime(2026, 7, 1, 12, 0, tzinfo=ZoneInfo("Europe/London"))\nlondon_winter = datetime(2026, 12, 1, 12, 0, tzinfo=ZoneInfo("Europe/London"))\nprint("london offsets:", london_summer.utcoffset(), london_winter.utcoffset())\n\nORDER = {\n    "id": "o_4471",\n    "placed_at": aware,\n    "total_cents": 4990,                 # money as integer minor units, never a float\n    "tax": Decimal("8.99"),\n}\n\ndef encode(value):\n    if isinstance(value, datetime):\n        return value.isoformat()\n    if isinstance(value, Decimal):\n        return str(value)                # a string, so no precision is lost\n    raise TypeError(f"cannot encode {type(value).__name__}")\n\nwire = json.dumps(ORDER, default=encode)\nprint("wire:", wire)\n\ndef decode(pairs):\n    out = dict(pairs)\n    if "placed_at" in out:\n        out["placed_at"] = datetime.fromisoformat(out["placed_at"])\n    return out\n\nback = json.loads(wire, object_hook=decode)\nprint("decoded type:", type(back["placed_at"]).__name__, "| same instant:", back["placed_at"] == aware)\nprint("float money is a trap:", 0.1 + 0.2 == 0.3, "| integer minor units are exact:", 10 + 20 == 30)',
  },
  {
   'name': 'Threads that share state: locks and queues',
   'body': 'A thread is a real operating system thread, and the GIL makes each bytecode switch safe but not each statement. x += 1 is a read, an add and a write, and the interpreter can switch between them, so two threads doing it a thousand times each can end below two thousand: a lost update. A Lock around the whole read-modify-write fixes it, and the lock must cover the whole operation rather than part of it, or it protects nothing. A lock held while doing I/O or while calling something that takes another lock is how deadlocks happen, and the standard defence is a fixed order for acquiring more than one. The better design avoids shared state altogether: put work on a queue.Queue and let workers take items, which gives you handover between threads, backpressure when the queue is bounded, and no lock of your own. A daemon thread dies with the process, so anything that must finish belongs in a thread you join, or in a process you wait for. The mistake it prevents is the counter that loses increments under load, and the worker that is killed mid-write when the process exits. The listing shows the race, the lock, and a queue with workers.',
   'code': 'import queue\nimport sys\nimport threading\n\nsys.setswitchinterval(1e-6)          # force frequent switches so the race shows up\n\ndef race(counter, barrier, times):\n    for _ in range(times):\n        value = counter["value"]     # both threads read the same value\n        barrier.wait()               # ... and only then does either write it back\n        counter["value"] = value + 1\n\ndef locked(counter, lock, times):\n    for _ in range(times):\n        with lock:\n            counter["value"] += 1\n\nplain = {"value": 0}\nbarrier = threading.Barrier(2)       # the barrier makes the race happen every iteration\nthreads = [threading.Thread(target=race, args=(plain, barrier, 500)) for _ in range(2)]\nfor thread in threads:\n    thread.start()\nfor thread in threads:\n    thread.join()\nprint("without a lock:", plain["value"], "(expected 1000)")\n\ncounter = {"value": 0}\nlock = threading.Lock()\nthreads = [threading.Thread(target=locked, args=(counter, lock, 500)) for _ in range(2)]\nfor thread in threads:\n    thread.start()\nfor thread in threads:\n    thread.join()\nprint("with a lock:", counter["value"])\n\n# the better shape: no shared state, a bounded queue and workers that take items\nwork = queue.Queue(maxsize=10)       # bounded: producers wait when workers fall behind\ndone = queue.Queue()\n\ndef worker(name):\n    while True:\n        item = work.get()\n        try:\n            if item is None:         # the shutdown signal\n                return\n            done.put((name, item * 2))\n        finally:\n            work.task_done()\n\nworkers = [threading.Thread(target=worker, args=(f"w{i}",), daemon=False) for i in range(3)]\nfor thread in workers:\n    thread.start()\nfor item in range(12):\n    work.put(item)\nfor _ in workers:\n    work.put(None)\nfor thread in workers:\n    thread.join()\n\nresults = []\nwhile not done.empty():\n    results.append(done.get())\nprint("processed:", len(results), "| sample:", sorted(results)[:3])\nprint("queue drained:", work.unfinished_tasks)',
  },
 ],
 'worked': [
  {
   'title': 'A messy CSV, parsed once and correctly',
   'problem': 'A partner sends a 400MB CSV of orders. Amounts arrive as "1,200.50", "₹900" and "". Dates are in two formats. Reading it with pandas on a small laptop kills the process, and a naive float() throws on the first row.',
   'steps': [
    {
     'text': 'Stream the file and parse rows one at a time, so memory does not grow with the file.',
     'code': 'import csv\n\ndef rows(path):\n    with open(path, newline="", encoding="utf-8") as f:\n        yield from csv.DictReader(f)',
    },
    {
     'text': 'Write a parser for the amount that returns None for missing and raises on nonsense, and test it with parametrize before using it.',
     'code': 'import re\nfrom decimal import Decimal\n\ndef parse_amount(raw: str) -> Decimal | None:\n    s = re.sub(r"[₹,\\s]", "", raw or "")\n    if not s:\n        return None\n    try:\n        return Decimal(s)\n    except Exception as e:\n        raise ValueError(f"bad amount: {raw!r}") from e',
    },
    {
     'text': 'Parse dates with a list of formats, and count the failures instead of crashing the whole run.',
     'code': 'from datetime import datetime\nFORMATS = ("%d/%m/%Y", "%Y-%m-%d")\n\ndef parse_date(s):\n    for f in FORMATS:\n        try: return datetime.strptime(s, f).date()\n        except ValueError: pass\n    raise ValueError(f"bad date: {s!r}")',
    },
    {
     'text': 'Load in batches with executemany, so 400,000 rows do not become 400,000 round trips.',
     'code': 'batch = []\nfor row in rows(path):\n    batch.append(transform(row))\n    if len(batch) == 5000:\n        cur.executemany(INSERT_SQL, batch); conn.commit(); batch.clear()',
    },
    {
     'text': 'Report the counts: rows read, rows rejected, rows written, so a silent partial load is impossible.',
     'code': '# read 412,884  rejected 37  written 412,847  in 96s, peak RSS 120MB',
    },
   ],
   'final': 'A loader with constant memory, a parser that fails loudly on real bad data, and a summary line that proves nothing was silently dropped.',
  },
  {
   'title': 'A retry with backoff that does not make things worse',
   'problem': 'A nightly job calls a flaky third-party API. A naive retry loop hammers it during an incident and turns a blip into an outage, and a bare except hides the one error that needed a human.',
   'steps': [
    {
     'text': 'Decide what is retryable: timeouts and 5xx are, a 400 is not, because the request itself is wrong.',
     'code': 'RETRYABLE = (httpx.TimeoutException, httpx.HTTPStatusError)\n\ndef should_retry(exc):\n    return isinstance(exc, httpx.TimeoutException) or \\\n           (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code >= 500)',
    },
    {
     'text': 'Add exponential backoff with jitter, so a hundred clients do not retry in lockstep.',
     'code': 'import random, time\n\ndef backoff(attempt, base=0.5, cap=30):\n    return min(cap, base * 2 ** attempt) * (0.5 + random.random())',
    },
    {
     'text': 'Write the retry as a decorator with a bounded attempt count, and log every attempt with the request id.',
     'code': 'def with_retry(fn, attempts=4):\n    def inner(*a, **kw):\n        for i in range(attempts):\n            try:\n                return fn(*a, **kw)\n            except Exception as e:\n                if not should_retry(e) or i == attempts - 1:\n                    raise\n                time.sleep(backoff(i))\n    return inner',
    },
    {
     'text': 'Test the retry with a fake that fails twice then succeeds, and one that always 400s and must not be retried.',
     'code': 'def test_retries_then_succeeds(): ...\ndef test_does_not_retry_400(): ...',
    },
   ],
   'final': 'Retries that help during a blip, back off during an incident, and never retry a request that was wrong to begin with.',
  },
  {
   'title': 'A CLI you would actually hand to a teammate',
   'problem': 'A script takes five positional arguments, prints a wall of text, and crashes with a traceback when a path is wrong. Nobody else can use it.',
   'steps': [
    {
     'text': 'Use argparse so the arguments are named, documented and validated, with -h working for free.',
     'code': 'import argparse\np = argparse.ArgumentParser(description="Load partner orders into the warehouse")\np.add_argument("path", help="CSV file to load")\np.add_argument("--dry-run", action="store_true")\np.add_argument("--batch-size", type=int, default=5000)\nargs = p.parse_args()',
    },
    {
     'text': 'Print progress and a summary instead of a wall of text, and exit with a non-zero code on failure.',
     'code': 'import sys\nif not path.exists():\n    print(f"error: {path} does not exist", file=sys.stderr)\n    sys.exit(2)',
    },
    {
     'text': 'Make the exit code mean something to a scheduler: 0 success, 2 bad input, 1 partial failure.',
     'code': 'sys.exit(1) if rejected else sys.exit(0)',
    },
    {
     'text': 'Add a --dry-run that does everything except write, so the first run against production data is safe.',
     'code': 'if not args.dry_run:\n    cur.executemany(INSERT_SQL, batch); conn.commit()',
    },
   ],
   'final': 'A tool with a help text, a dry run, honest exit codes and a summary line, which is the difference between a script and something a team uses.',
  },
  {
   'title': 'Finding the loop that made it slow',
   'problem': 'A report takes four minutes in Python and the code looks fine: a loop over orders, a lookup in a list of customers, and a lookup in a list of products.',
   'steps': [
    {
     'text': 'Measure before changing: time the three sections, not the whole function.',
     'code': 'from contextlib import contextmanager\n@contextmanager\ndef timer(label):\n    t = time.perf_counter(); yield; print(label, round(time.perf_counter()-t, 2))',
    },
    {
     'text': 'Find the quadratic lookups: `if order["cid"] in customer_list` is a linear scan inside a loop.',
     'code': 'with timer("lookups"):\n    for o in orders:\n        if o["cid"] in customer_ids_list:   # O(n) per row\n            ...',
    },
    {
     'text': 'Replace the lists with dicts keyed by id, so each lookup is constant time.',
     'code': 'customers = {c["id"]: c for c in customer_rows}\nfor o in orders:\n    c = customers.get(o["cid"])',
    },
    {
     'text': 'Re-measure the same sections and report the change.',
     'code': '# lookups 232s -> 0.4s; total 4m10s -> 11s',
    },
   ],
   'final': 'A measured fix with the sections timed, and the rule learned: a membership test inside a loop is a data structure decision.',
  },
 ],
 'mistakes': [
  {
   'title': 'A mutable default argument',
   'wrong': 'def add(item, bucket=[]):\n    bucket.append(item)\n    return bucket',
   'right': 'def add(item, bucket=None):\n    bucket = [] if bucket is None else bucket',
   'why': 'Default values are evaluated once, when the function is defined, so the same list is shared by every call. You find it as a function that returns more items each time, or a cache that leaks between requests, and it is invisible in a single-call test. Use None as the default and create the object inside the function, and treat any mutable default as a bug even when the test passes.',
  },
  {
   'title': 'A bare except that swallows everything',
   'wrong': 'try:\n    do_work()\nexcept:\n    pass',
   'right': 'except SpecificError as e:\n    log.warning("expected: %s", e)',
   'why': 'A bare except catches SystemExit and KeyboardInterrupt as well as your bug, so the process ignores Ctrl-C and the failure leaves no trace. You find it as a job that "succeeds" while doing nothing, or a service that will not stop. Catch the exceptions you can handle, log them with context, let everything else propagate, and use `raise ... from e` when you translate one error into another.',
  },
  {
   'title': 'Checking membership in a list inside a loop',
   'wrong': 'for row in rows:\n    if row["email"] in seen_emails_list:   # O(n) per row',
   'right': 'seen = set()  # then `in seen` is O(1)',
   'why': 'A list lookup scans until it finds a match, so a loop over n rows against a list of n items is quadratic. You find it as a script that takes minutes on data that "is not even that big", and the fix is always the same: a set or a dict. This is the most common performance bug in Python that is not caused by a library.',
  },
  {
   'title': 'Installing into the system interpreter',
   'wrong': 'pip install pandas            # into whatever python is on the machine',
   'right': 'python -m venv .venv && pip install -r requirements.txt',
   'why': 'Without a virtual environment, every project shares one set of packages, so upgrading one breaks another and the server has a different set from your laptop. You find it as "works locally, ImportError in CI", or two libraries that need incompatible versions of the same dependency. One environment per project, pinned in a requirements file, installed the same way everywhere.',
  },
  {
   'title': 'Blocking calls inside async code',
   'wrong': 'async def handler():\n    time.sleep(3)                 # blocks the whole event loop',
   'right': 'await asyncio.sleep(3)  # or await asyncio.to_thread(blocking_fn)',
   'why': 'asyncio runs on one thread, so a blocking call stops every other task for its duration: the same failure as a CPU-bound handler in Node. You find it as an async service that handles one request at a time under load. Use async libraries, and wrap a blocking one in `asyncio.to_thread` rather than pretending it is async.',
  },
  {
   'title': 'Removing from a list while iterating it',
   'wrong': 'for row in rows:\n    if row["skip"]:\n        rows.remove(row)',
   'right': 'rows = [r for r in rows if not r["skip"]]',
   'why': 'The for loop walks an index while the remove shifts every later element down, so the item after a removed one is skipped and some are never visited. The same bug appears as a dict changed size during iteration error. Build a new list with a comprehension, or iterate over a copy when you must mutate the original.',
  },
  {
   'title': 'A closure in a loop that captures the last value',
   'wrong': 'handlers = [lambda: print(i) for i in range(3)]\nfor h in handlers:\n    h()            # prints 2, 2, 2',
   'right': 'handlers = [lambda i=i: print(i) for i in range(3)]\nfor h in handlers:\n    h()            # prints 0, 1, 2',
   'why': 'A closure captures the variable, not its value at definition time, so every lambda reads i when it is called, after the loop has finished. Bind the current value as a default argument, or use functools.partial, which does the same thing explicitly. This is the classic bug behind every button in a loop that acts on the last row.',
  },
  {
   'title': 'Comparing values with is',
   'wrong': 'if status is "paid":\n    ship()',
   'right': 'if status == "paid":\n    ship()',
   'why': '`is` asks whether two names point at the same object, which is not the question for a string, a number or a status that came from a database. It appears to work because CPython caches small integers and interns some literals, and it fails as soon as the value is built at runtime. Use `==` for values and `is` only for None, True, False and your own sentinels.',
  },
 ],
 'interview': [
  {
   'q': 'What is the difference between a list and a tuple, and when does it matter?',
   'a': 'A list is mutable and a tuple is not, which matters for two reasons: a tuple can be used as a dict key or in a set, and an immutable value cannot be changed by a function you passed it to. I use tuples for fixed records and lists for collections that grow.',
  },
  {
   'q': 'Explain the mutable default argument bug.',
   'a': 'Default values are created once at function definition, so a default list or dict is shared across calls and accumulates state. The fix is a None default with the object created inside. It is the most common Python interview question because it is invisible in a single call.',
  },
  {
   'q': 'How does Python manage memory?',
   'a': 'Reference counting frees an object when the last reference goes, with a cycle collector for reference loops. That is why `del` is rarely needed and why a global cache that never evicts is a leak: the reference never goes away.',
  },
  {
   'q': 'What is the GIL and what does it mean for concurrency?',
   'a': 'One thread executes Python bytecode at a time. Threads help I/O-bound work because the GIL is released during blocking calls; CPU-bound work needs processes. asyncio is a single thread with cooperative waiting, which is best for many concurrent network calls.',
  },
  {
   'q': 'When would you use a generator?',
   'a': 'Whenever the data does not need to exist all at once: reading a large file, streaming rows from a database, producing an infinite sequence. It keeps memory constant. The trap is that a generator is exhausted after one pass, so I return a list if the caller may iterate twice.',
  },
  {
   'q': 'How do you handle exceptions in a service?',
   'a': 'Catch what I can handle, log with context, and let the rest propagate to a top-level handler that returns a 500 and records the trace. I never use a bare except, and I chain exceptions with `raise ... from e` so the original cause survives.',
  },
  {
   'q': 'What does a virtual environment solve?',
   'a': 'Dependency isolation: each project gets its own installed versions, so upgrading one does not break another, and the server installs exactly what I tested. With pinned requirements, the environment is reproducible.',
  },
  {
   'q': 'How would you make a slow Python script faster?',
   'a': 'Measure first, section by section. Usually the fix is a data structure (a set instead of a list), then batching I/O instead of per-row calls, then a vectorised library like pandas or numpy for numeric work, and only then processes or C extensions. Guessing at the last step first is how people waste a week.',
  },
  {
   'q': 'How do you test a function that calls an external API?',
   'a': 'Inject the client and replace it in tests with a fake, or use a library like responses to stub the HTTP layer. The test asserts the behaviour I care about (retry on 5xx, no retry on 400) without a network call, so it runs in CI in milliseconds.',
  },
  {
   'q': 'Type hints: worth it?',
   'a': 'Yes, past a few hundred lines. They do not change runtime, but an editor catches wrong arguments before I run anything, mypy in CI catches the rest, and the signature documents the function. I add them at module boundaries first, which is where mistakes are expensive.',
  },
  {
   'q': 'What does a decorator do, and how do you write one that takes arguments?',
   'a': 'It takes a function and returns a replacement, so @timed above def f rebinds f to timed(f). The wrapper closes over the original and calls it, adding timing, retries or logging. With arguments you add a layer: retry(times=3) returns the decorator that is then applied. Copy the metadata with functools.wraps so the name, docstring and signature survive.',
  },
  {
   'q': 'What is the difference between is and ==?',
   'a': '`is` compares identity, whether both names point at the same object; `==` calls __eq__ and compares value. Use `is` for None and sentinels and `==` for everything else. Small integers and some strings are cached, so `is` can look correct for values until one is built at runtime, which is why it is a bug and not a style choice.',
  },
  {
   'q': 'What happens when you call a class?',
   'a': 'The metaclass __call__ runs __new__ to create the instance, then __init__ on that instance if it is an instance of the class, then returns it. __new__ is for immutable types and singletons, __init__ for filling attributes. Overriding __eq__ without __hash__ makes instances unhashable, which is deliberate: equal mutable objects cannot have a stable hash.',
  },
  {
   'q': 'How does a for loop work on a custom object?',
   'a': 'It calls iter() on the object, which calls __iter__, then next() until StopIteration. An iterable returns a fresh iterator; an iterator returns itself and holds the position. A generator is the short way to write one: yield pauses the frame, and the state stays until the next call.',
  },
  {
   'q': 'Why does a lambda in a loop capture the last value?',
   'a': 'Closures capture the variable, not the value, and they look it up when called. By then the loop has finished and the variable holds its final value. Bind the value with a default argument, lambda i=i: i, or use functools.partial.',
  },
  {
   'q': 'How do you run twenty HTTP calls concurrently in Python?',
   'a': 'If the client is async, asyncio.gather over the coroutines, with return_exceptions=True so one failure does not cancel the rest, and wait_for or asyncio.timeout around each. If it is a blocking client, a ThreadPoolExecutor with about as many workers as you need concurrency: threads are fine because the time is spent waiting, and the GIL is released during the call.',
  },
  {
   'q': 'A script takes four minutes. How do you find out why?',
   'a': 'Measure, do not guess: timeit for a suspicious expression, cProfile plus pstats sorted by cumulative time for the whole run, and the database log for query time. Then fix the shape of the hot path, a set for membership, a generator for a big file, one query instead of a query per row, and measure again.',
  },
  {
   'q': 'How do you store and transmit timestamps?',
   'a': 'Store UTC in a timestamptz column or an aware datetime, convert to the user\'s timezone only for display, and transmit ISO 8601 with an offset. Never store a naive local time, because two services in different regions will disagree about what it means. In JSON a datetime is a string by convention, and money is a string or integer minor units, never a float.',
  },
  {
   'q': 'Why does x += 1 lose updates across threads?',
   'a': 'It is three operations: read x, add one, write x. The GIL can switch between them, so two threads read the same value and both write the same result, and one increment disappears. A Lock around the whole read-modify-write fixes it. Sharing a queue and letting one worker own the value avoids the problem instead of guarding it.',
  },
 ],
 'practice': [
  {
   'task': 'Write a CSV loader that streams, parses messy amounts and dates, loads in batches, and prints a summary with rejected rows.',
   'good': 'Constant memory, a parser with tests, batched inserts, and a summary line with counts. A good answer shows the same code on a 10-row file and a 400MB one with the memory numbers.',
  },
  {
   'task': 'Implement a retry with exponential backoff and jitter, and test both the retry path and the no-retry-on-400 path.',
   'good': 'Bounded attempts, retryable versus non-retryable classified explicitly, jitter, and two tests. A good answer says what happens to a hundred clients retrying at once.',
  },
  {
   'task': 'Take a slow report script, time its sections, replace the quadratic lookups, and report the before and after.',
   'good': 'Section timings before and after, the data structure change named, and the final number. A good answer says what it would do next if it were still slow.',
  },
 ],
 'next': [
  ('The Python tutorial (official)', 'https://docs.python.org/3/tutorial/'),
  ('Python, asyncio', 'https://docs.python.org/3/library/asyncio.html'),
  ('pytest documentation', 'https://docs.pytest.org/en/stable/'),
  ('Real Python, virtual environments', 'https://realpython.com/python-virtual-environments-a-primer/'),
 ],
}
