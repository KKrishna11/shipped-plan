# -*- coding: utf-8 -*-
"""Deep page: Python mechanics."""

PAGE = {
 "title": "Python mechanics",
 "standfirst": "The parts of Python that a mid-level interview actually probes: names and identity, late binding, the MRO, descriptors, decorators, context managers, the iterator protocol, exception chaining, dataclasses, the GIL, reference counting, sorting keys and the fact that type hints enforce nothing at runtime.",
 "what": {
  "plain": "The Python page covers syntax, data structures, functions, modules and the standard library. This page covers the machinery underneath: what a name is bound to, when a default argument is evaluated, how attribute access really works, what `with` calls, how the interpreter frees memory, and why two threads do not make a loop twice as fast. Each of the fourteen sections is one mechanism, a sample you can run, and the question it turns into in an interview.",
  "picture": "A function takes a list of filters and a `bucket=[]` default, and every request appends to the same list, so the second user sees the first user's rows. The code has no obvious bug. The default was created once, when the module was imported, and every call that omits it shares that one list.",
  "aside": "Every sample was run on CPython 3.10 before it was written down, and the comments show the real output. The timings were measured on the single-core machine this page was written on, which is stated where it matters, because a number without its conditions is a rumour.",
 },
 "why": {
  "problem": "Python is easy to start and easy to use badly, and the bad uses are quiet: a shared default, an `except` that hides a bug, a thread pool on CPU work, a `del` that frees nothing. None of them raise. They show up as a wrong row in a report, a job that takes an hour longer each month, or a worker that gets killed by the OOM killer at 3am. Knowing the mechanism is the difference between guessing and fixing.",
  "before": "Python 2 made some of this worse: `print` was a statement, strings were bytes, integer division truncated, and comparing objects of different types had an arbitrary order. Python 3 fixed the language and left the mechanics: names are still bindings, defaults are still evaluated once, and the GIL is still there in the default build, which is why these questions have survived every version.",
  "aside": "The trap is that the interpreter is helpful at the wrong moments. It will happily run a function whose annotations say `int` with a string, and it will happily let two threads share a list without a lock, because the GIL protects the interpreter, not your invariants.",
 },
 "concepts": [
  {"name": "Names, identity and copying",
   "body": "A Python name is a label bound to an object, not a box that holds a value. `b = a` binds a second name to the same list, so a mutation through either name is visible through both. `list(a)` and `a[:]` and `copy.copy(a)` make a shallow copy: a new outer container whose elements are the same objects. `copy.deepcopy` walks the structure and copies everything, which is correct and slow, and it will copy things you did not expect, like a database connection if it is reachable. `is` compares identity, the same object; `==` compares value, which calls `__eq__`. Use `is` for `None` and for sentinels, `==` for everything else, because two equal integers or strings are not guaranteed to be the same object.",
   "lang": "python",
   "code": """import copy

a = [1, 2]
b = a
c = list(a)
b.append(3)
print(a, c)                 # [1, 2, 3] [1, 2]

x = 257
y = int("257")
print(x == y, x is y)       # True False

print([] == [], [] is [])   # True False

nested = [[1], [2]]
shallow = copy.copy(nested)
deep = copy.deepcopy(nested)
shallow[0].append(9)
print(nested, deep)         # [[1, 9], [2]] [[1], [2]]"""},
  {"name": "Late binding, and the three places it bites",
   "body": "A default argument is evaluated once, when the `def` runs, and the resulting object is stored on the function. A mutable default is therefore shared by every call that leaves it out, which is the single most common Python bug in review. A closure captures the variable, not its value, so a lambda built inside a loop reads whatever the variable holds when it is finally called, which is the last value. A class body is a namespace that is executed once, so a comprehension inside a class cannot see the class's own names. The fixes are small: `None` plus an explicit default inside the function, a bind at creation time (`lambda i=i: i`), and a plain loop or a module-level function in the class case.",
   "lang": "python",
   "code": """def add(item, bucket=[]):
    bucket.append(item)
    return bucket

print(add(1))       # [1]
print(add(2))       # [1, 2], the same list every time

def add_ok(item, bucket=None):
    bucket = [] if bucket is None else bucket
    return bucket

print(add_ok(1), add_ok(2))    # [1] [2]

fns = [lambda: i for i in range(3)]
print([f() for f in fns])      # [2, 2, 2]

fns = [lambda i=i: i for i in range(3)]
print([f() for f in fns])      # [0, 1, 2]"""},
  {"name": "The MRO and what super() really calls",
   "body": "A class has a method resolution order, a linear list computed from its bases by C3 linearisation, and attribute lookup walks that list in order. `super()` does not mean the parent, it means the next class in that order for the instance's type, which is why a diamond works: every `__init__` in the chain runs exactly once, in MRO order, as long as each one calls `super().__init__`. The chain ends at `object`, which accepts no keyword arguments, so the last `super()` call in a cooperative chain has to pass nothing. When two bases both define a method and neither calls `super()`, the leftmost wins and the other is silently skipped, which is the bug a mixin written for cooperation is meant to avoid.",
   "lang": "python",
   "code": """class A:
    def go(self): return ["A"]
class B(A):
    def go(self): return ["B"] + super().go()
class C(A):
    def go(self): return ["C"] + super().go()
class D(B, C):
    def go(self): return ["D"] + super().go()

print(D().go())                              # ['D', 'B', 'C', 'A']
print([c.__name__ for c in D.__mro__])       # ['D', 'B', 'C', 'A', 'object']

class Base:
    def __init__(self, **kw):
        print("Base", kw)
        super().__init__()          # object takes no keyword arguments
class Left(Base):
    def __init__(self, **kw):
        print("Left")
        super().__init__(**kw)
class Right(Base):
    def __init__(self, **kw):
        print("Right")
        super().__init__(**kw)
class Both(Left, Right):
    def __init__(self, **kw):
        print("Both")
        super().__init__(**kw)

Both(x=1)
# Both
# Left
# Right
# Base {'x': 1}"""},
  {"name": "Descriptors, and what property is made of",
   "body": "A descriptor is an object stored on a class that controls what happens when the attribute is read or written. If it defines `__get__` it is a non-data descriptor, and if it also defines `__set__` or `__delete__` it is a data descriptor, which wins over the instance dictionary. That is the whole trick behind `property`, `classmethod`, `staticmethod` and `__slots__`. `property` is a data descriptor that runs a function on read and another on write, which is how a class keeps validation while callers use plain attribute syntax. `__set_name__` runs at class creation and tells the descriptor the name it was assigned to, so a reusable field type does not need the name passed in. This is also why an attribute stored on the instance under the same name as a data descriptor is unreachable: the descriptor always wins.",
   "lang": "python",
   "code": """class Temp:
    def __init__(self):
        self._c = 0

    @property
    def celsius(self):
        return self._c

    @celsius.setter
    def celsius(self, value):
        if value < -273.15:
            raise ValueError("below absolute zero")
        self._c = value

    @property
    def fahrenheit(self):
        return self._c * 9 / 5 + 32

t = Temp()
t.celsius = 25
print(t.celsius, t.fahrenheit)          # 25 77.0
try:
    t.celsius = -300
except ValueError as exc:
    print("ValueError:", exc)           # ValueError: below absolute zero

class Doubled:
    def __set_name__(self, owner, name):
        self.name = "_" + name

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return getattr(obj, self.name)

    def __set__(self, obj, value):
        setattr(obj, self.name, value * 2)

class Config:
    limit = Doubled()

c = Config()
c.limit = 5
print(c.limit)                          # 10
print(type(Config.limit).__name__)      # Doubled"""},
  {"name": "Decorators, including the ones that take arguments",
   "body": "A decorator is a function that takes a function and returns a replacement, and `@dec` is just `f = dec(f)`. That is why a decorator with arguments needs three layers: the outer function takes the configuration, the middle takes the function, the inner wraps the call. `functools.wraps` copies the name, docstring and signature metadata, which matters because otherwise every logged function is called `wrapper` and your error messages stop naming anything. Decorators stack bottom-up: the one nearest the `def` is applied first, so the topmost one wraps everything. The one thing a decorator cannot do is see the caller's local variables, which is why a decorator that 'logs arguments' logs the arguments passed to the function, not the values inside it.",
   "lang": "python",
   "code": """import functools

def retry(times=2):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            last = None
            for _ in range(times):
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:
                    last = exc
            raise last
        return wrapper
    return decorate

calls = {"n": 0}

@retry(times=3)
def flaky():
    calls["n"] += 1
    if calls["n"] < 3:
        raise RuntimeError("boom " + str(calls["n"]))
    return "ok on attempt " + str(calls["n"])

print(flaky(), calls)       # ok on attempt 3 {'n': 3}
print(flaky.__name__)       # flaky, because functools.wraps copied it

def tag(name):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            return name + "(" + fn(*a, **k) + ")"
        return wrapper
    return deco

@tag("outer")
@tag("inner")
def who():
    return "core"

print(who())                # outer(inner(core))"""},
  {"name": "Context managers",
   "body": "`with` calls `__enter__` on the object and always calls `__exit__` when the block ends, whether it ended normally or with an exception. `__exit__` receives the exception type, the exception and the traceback, and returning a truthy value suppresses the exception, which is exactly how `contextlib.suppress` is built and exactly how a bare `return True` hides a failure you wanted to see. `contextlib.contextmanager` turns a generator into a context manager: the code before `yield` is the enter, the code after is the exit, and the `yield` value is what `as` binds. Put the cleanup in a `finally` inside that generator, or a cancelled request leaves the resource open. `with a, b:` opens two and closes them in reverse order, which is the pattern for a transaction that also holds a lock.",
   "lang": "python",
   "code": """import contextlib

class Guard:
    def __enter__(self):
        print("enter")
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is ValueError:
            print("swallowed:", exc)
            return True         # suppress only this type
        return False

with Guard():
    print("inside")
# enter
# inside

with Guard():
    raise ValueError("bad input")
# enter
# swallowed: bad input

print("still running")      # still running

@contextlib.contextmanager
def tagged(name):
    print("<" + name + ">")
    try:
        yield name
    finally:
        print("</" + name + ">")

with tagged("div") as t:
    print(t)
# <div>
# div
# </div>"""},
  {"name": "Iterables, iterators and generators",
   "body": "An iterable has `__iter__` and returns an iterator; an iterator has `__next__` and raises `StopIteration` when it is done. `for` calls `iter()` once and `next()` until the exception, which is why a file object works in a loop and why a generator works anywhere a list does. A generator function is the shortest way to write an iterator: `yield` suspends the frame and keeps its local variables alive, so a 2GB file can be processed one line at a time with constant memory. `yield from` delegates to another iterable and passes `send()` through. A generator is single use: once it is exhausted, every later `list()` on it is empty, which is the bug behind 'the second export was blank'. If you need to loop twice, either build a list or call the generator function again.",
   "lang": "python",
   "code": """class Countdown:
    def __init__(self, n):
        self.n = n

    def __iter__(self):
        n = self.n
        while n > 0:
            yield n
            n -= 1

print(list(Countdown(3)))          # [3, 2, 1]

def chain(*iterables):
    for it in iterables:
        yield from it

print(list(chain([1, 2], "ab")))   # [1, 2, 'a', 'b']

gen = (x * x for x in range(3))
print(next(gen), next(gen), list(gen))   # 0 1 [4]
print(list(gen))                         # [] exhausted

def adder():
    total = 0
    while True:
        n = yield total
        if n is not None:
            total += n

a = adder()
next(a)
print(a.send(5), a.send(10))       # 5 15"""},
  {"name": "Comprehensions and their own scope",
   "body": "A list comprehension is a loop with a result, and in Python 3 it runs in its own function scope, so the loop variable does not leak. That is a change from Python 2 and it is why `x` still holds the outer value after `[x * x for x in range(4)]`. The order of the clauses is the order of the loops: `for row in matrix for n in row` reads left to right, outer loop first. A generator expression is the same syntax with parentheses and it is lazy, so it is the right tool for a large stream and the wrong tool for anything you need to iterate twice. A dict comprehension with a repeated key silently keeps the last value, which is a quiet way to lose rows in a report.",
   "lang": "python",
   "code": """x = "outer"
squares = [x * x for x in range(4)]
print(squares, x)                  # [0, 1, 4, 9] outer

rows = [{"n": 1}, {"n": 2}]
print([r["n"] for r in rows if r["n"] > 1])    # [2]
print({r["n"]: r["n"] * 10 for r in rows})     # {1: 10, 2: 20}

gen = (r["n"] for r in rows)
print(next(gen), list(gen))        # 1 [2]

matrix = [[1, 2], [3, 4]]
print([n for row in matrix for n in row])      # [1, 2, 3, 4]"""},
  {"name": "Exceptions: chaining, finally and suppression",
   "body": "An exception carries a traceback, a message and, since Python 3, a cause. `raise X from y` sets `__cause__` and prints the original error under the new one, which is the difference between a useful log and a message that hides where the failure started. Without `from`, an exception raised inside an `except` block still keeps the original as `__context__`, but `from` makes the intent explicit and can suppress the chain with `from None`. `finally` runs whatever happened, including on `return`, which is why it is where a lock or a connection belongs. Catching `Exception` and doing nothing is the single most expensive line in most codebases: it turns a crash into a wrong answer.",
   "lang": "python",
   "code": """class ConfigError(Exception):
    pass

class MissingKey(ConfigError):
    def __init__(self, key):
        super().__init__("missing key: " + key)
        self.key = key

def load(cfg):
    if "db" not in cfg:
        raise MissingKey("db")
    return cfg["db"]

try:
    load({})
except MissingKey as exc:
    print(type(exc).__name__, exc, exc.key)     # MissingKey missing key: db db

try:
    try:
        {}["x"]
    except KeyError as exc:
        raise ConfigError("cannot read config") from exc
except ConfigError as exc:
    print(type(exc.__cause__).__name__)         # KeyError

import contextlib
with contextlib.suppress(FileNotFoundError):
    open("/nope/none.txt")
print("continued")                              # continued

def attempt():
    try:
        load({})
    finally:
        print("cleanup runs")

try:
    attempt()
except MissingKey:
    print("caller still sees the error")
# cleanup runs
# caller still sees the error"""},
  {"name": "Dataclasses, slots and frozen",
   "body": "A dataclass writes `__init__`, `__repr__` and `__eq__` from the annotations, and `frozen=True` adds `__hash__` and blocks assignment, which makes the instance usable as a dict key and as a value in a set. A default that is a list or dict needs `field(default_factory=list)`, because a plain default would be the shared object that bites everywhere else in Python. `slots=True` (Python 3.10 and later) replaces the per-instance dictionary with fixed attributes: less memory per object, faster attribute access, and an `AttributeError` for any attribute you did not declare, which catches typos at the cost of flexibility. `order=True` generates the comparison methods, which is how a small value type gets sorting for free.",
   "lang": "python",
   "code": """from dataclasses import dataclass, field

@dataclass(frozen=True)
class Point:
    x: int
    y: int

@dataclass
class Cart:
    items: list = field(default_factory=list)
    note: str = ""

a, b = Point(1, 2), Point(1, 2)
print(a == b, hash(a) == hash(b))     # True True
print(Cart().items is Cart().items)   # False, each instance gets its own list

@dataclass(slots=True)
class Row:
    id: int
    total: int

r = Row(1, 100)
print(r)                              # Row(id=1, total=100)
try:
    r.extra = 1
except AttributeError as exc:
    print("AttributeError:", exc)     # AttributeError: 'Row' object has no attribute 'extra'

@dataclass(order=True)
class Version:
    major: int
    minor: int

print(Version(1, 9) < Version(2, 0))  # True"""},
  {"name": "The GIL: threads, processes and asyncio",
   "body": "In the default CPython build, one thread at a time executes Python bytecode, because the interpreter holds a global lock. Threads still help when the work is waiting: a network call, a disk read or a sleep releases the lock, so five threads waiting on five requests finish in the time of one. Threads do not help when the work is arithmetic, because the lock serialises it. Processes each get their own interpreter and their own lock, so they do scale across cores, at the price of starting up, pickling arguments across the boundary, and no shared memory without extra machinery. `asyncio` is a third option: one thread, many waiting tasks, cooperative, which is the cheapest of the three for thousands of network connections and the worst for a CPU-bound loop. CPython 3.13 added an experimental build without the GIL; the default build still has it, and every answer above is about the default.",
   "lang": "python",
   "code": """import multiprocessing, threading, time

def burn(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

def wait():
    time.sleep(0.2)

N = 30_000_000

t = time.perf_counter()
burn(N)
burn(N)
print("cpu serial   ", round(time.perf_counter() - t, 1), "s")

t = time.perf_counter()
threads = [threading.Thread(target=burn, args=(N,)) for _ in range(2)]
for th in threads:
    th.start()
for th in threads:
    th.join()
print("cpu threads  ", round(time.perf_counter() - t, 1), "s")

t = time.perf_counter()
with multiprocessing.Pool(2) as pool:
    pool.map(burn, [N, N])
print("cpu processes", round(time.perf_counter() - t, 1), "s")

t = time.perf_counter()
for _ in range(5):
    wait()
print("io serial    ", round(time.perf_counter() - t, 1), "s")

t = time.perf_counter()
threads = [threading.Thread(target=wait) for _ in range(5)]
for th in threads:
    th.start()
for th in threads:
    th.join()
print("io threads   ", round(time.perf_counter() - t, 1), "s")

# measured on a single-core machine, so the process pool had no second core to use
# cpu serial    about 2.2 s
# cpu threads   about 2.2 s   <- no gain, the GIL serialises bytecode
# cpu processes about 2.2 s   <- no gain here, one core; on two cores this halves
# io serial     about 1.0 s
# io threads    about 0.2 s   <- waiting releases the lock, so threads pay"""},
  {"name": "Reference counting, cycles and weak references",
   "body": "CPython frees an object when its reference count reaches zero, immediately and predictably. A cycle defeats that: two objects pointing at each other each keep the other's count above zero, so they are only freed when the generational cycle collector runs, which is why `del` can look like it did nothing. `weakref.ref` holds a reference that does not count, so it does not keep the object alive and it returns `None` once the object is gone, which is how a cache can point at objects it does not own. `WeakValueDictionary` is that idea as a dict. `__del__` is not a destructor you should rely on: it runs when the collector gets there, and before Python 3.4 a cycle containing one was never collected at all.",
   "lang": "python",
   "code": """import gc, weakref

class Node:
    def __init__(self, name):
        self.name = name
        self.peer = None

a = Node("a")
b = Node("b")
a.peer = b
b.peer = a          # a cycle: refcounting alone can never reach zero

ref = weakref.ref(a)
del a, b
print("after del, still alive:", ref() is not None)   # True
collected = gc.collect()
print("collected", collected, "objects, now gone:", ref() is None)   # now gone: True

class Tracked:
    pass

t = Tracked()
weak = weakref.WeakValueDictionary()
weak["t"] = t
print("before del:", len(weak))     # 1
del t
print("after del: ", len(weak))     # 0"""},
  {"name": "Sorting, keys and stability",
   "body": "`sorted` returns a new list and `list.sort` sorts in place, and both are stable: equal elements keep their original order, which is what lets you sort by two keys with two passes. A `key` function is called once per element, so it is the place to do the expensive conversion, and the comparison is then done on the returned values. Sorting by one field descending and another ascending is a tuple with a negated number, `(-qty, name)`, or two passes in the right order. The classic bug is sorting strings that are numbers: `[\'10\', \'9\', \'100\']` sorts as text, and the fix is `key=int`, not a custom comparator, because Python 3 removed the comparator argument on purpose.",
   "lang": "python",
   "code": """rows = [{"name": "pen", "qty": 2}, {"name": "book", "qty": 1}, {"name": "bag", "qty": 2}]
print([r["name"] for r in sorted(rows, key=lambda r: (-r["qty"], r["name"]))])
# ['bag', 'pen', 'book']

words = ["bb", "a", "ccc"]
print(sorted(words, key=len))       # ['a', 'bb', 'ccc'], ties keep input order

pairs = [("b", 2), ("a", 1)]
pairs.sort()
print(pairs)                        # [('a', 1), ('b', 2)]

print(sorted([3, 1, 2], reverse=True))          # [3, 2, 1]
print(sorted(["10", "9", "100"]))               # ['10', '100', '9']
print(sorted(["10", "9", "100"], key=int))      # ['9', '10', '100']

nums = [3, 1, 2]
print(sorted(nums), nums)           # [1, 2, 3] [3, 1, 2]
nums.sort()
print(nums)                         # [1, 2, 3]"""},
  {"name": "Type hints are not enforced",
   "body": "Annotations are stored in `__annotations__` and nothing checks them at runtime, so a function that says `int` and receives a string runs and returns whatever the operation gives. That is a feature: it keeps the interpreter fast and lets tools decide how strict to be. The checking happens in a type checker like mypy or pyright, in your editor, before the code runs. Two practical consequences: a hint is documentation that a tool can verify, so a wrong hint is worse than none; and structural typing with `Protocol` lets you describe what a function needs without forcing an inheritance relationship, which is how you accept a file-like object or anything with a `read` method. `from __future__ import annotations` makes annotations lazy strings, which is what lets a class refer to itself in a hint.",
   "lang": "python",
   "code": """from typing import Protocol

def add(a: int, b: int) -> int:
    return a + b

print(add("1", "2"))                        # 12, no error at runtime
print(add.__annotations__["a"].__name__)    # int

class Reader(Protocol):
    def read(self) -> str:
        \"\"\"Return the whole payload.\"\"\"

class FileReader:
    def read(self) -> str:
        return "data"

def load(reader: Reader) -> str:
    return reader.read()

print(load(FileReader()))                   # data, no inheritance needed"""},
 ],
 "worked": [
  {"title": "A request handler that shares state between users",
   "problem": "A handler accumulates rows into a list it keeps as a default argument, and a second request sees the first one's rows. The bug is invisible in a single request and in every test that calls the handler once. You need the state to be per call, and you need a test that fails on the old version.",
   "steps": [
    {"text": "Reproduce it first, with two calls and no other setup, so the bug is a fact and not a theory.",
     "code": """def collect(row, bucket=[]):
    bucket.append(row)
    return bucket

print(collect("a"))     # ['a']
print(collect("b"))     # ['a', 'b']  the same list, from the def line""" },
    {"text": "Fix the default, and make the shared case explicit rather than accidental.",
     "code": """def collect(row, bucket=None):
    if bucket is None:
        bucket = []
    bucket.append(row)
    return bucket

print(collect("a"), collect("b"))    # ['a'] ['b']
shared = []
print(collect("a", shared), collect("b", shared))   # ['a'] ['a', 'b']""" },
    {"text": "Write the test that would have caught it, because the fix is easy to undo.",
     "code": """def test_collect_does_not_share_state():
    assert collect("a") == ["a"]
    assert collect("b") == ["b"]       # fails on the old version with ['a', 'b']""" },
    {"text": "Look for the same shape elsewhere: a dataclass with a list default, a class attribute that should be an instance attribute.",
     "code": """from dataclasses import dataclass, field

@dataclass
class Batch:
    rows: list = field(default_factory=list)   # per instance, not shared

print(Batch().rows is Batch().rows)            # False""" }],
   "final": "A handler whose state lives for one call, a test that would catch the regression, and the same fix applied to the dataclass that had the identical bug."},
  {"title": "A retry decorator you can debug at 2am",
   "problem": "A retry wrapper is swallowing the last error, losing the function's name in the logs, and retrying a validation error that will never succeed. You need it to retry only the errors that are worth retrying, keep the original cause, and still look like the function it wraps.",
   "steps": [
    {"text": "Start with the naive version, so the failure is visible: it retries everything and the traceback says `wrapper`.",
     "code": """def retry(fn):
    def wrapper(*args, **kwargs):
        for _ in range(3):
            try:
                return fn(*args, **kwargs)
            except Exception:
                pass
    return wrapper""" },
    {"text": "Make the retry policy explicit, keep the exception, and re-raise it with its cause intact.",
     "code": """import functools

def retry(times=3, on=(OSError,)):
    def decorate(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            last = None
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except on as exc:
                    last = exc
                    if attempt == times:
                        raise
            raise last
        return wrapper
    return decorate""" },
    {"text": "Prove it retries what it should and stops on what it should not.",
     "code": """attempts = {"n": 0}

@retry(times=3, on=(ConnectionError,))
def fetch():
    attempts["n"] += 1
    if attempts["n"] < 3:
        raise ConnectionError("reset " + str(attempts["n"]))
    return "ok after " + str(attempts["n"])

print(fetch(), attempts)      # ok after 3 {'n': 3}

@retry(times=3, on=(ConnectionError,))
def validate():
    raise ValueError("bad input")

try:
    validate()
except ValueError as exc:
    print("no retry:", exc)   # no retry: bad input""" },
    {"text": "Check the metadata, because a wrapper that hides the name makes every log line useless.",
     "code": """print(fetch.__name__)     # fetch
print(fetch.__doc__)      # whatever the original had""" }],
   "final": "A decorator that retries one class of error, re-raises the last failure with its traceback, keeps the wrapped function's name, and leaves a validation error alone."},
  {"title": "Reading a file too big for memory",
   "problem": "An import reads a 2GB CSV with `read().splitlines()` and the box runs out of memory. The file is line-oriented, the transform is per row, and the output is another file. You need constant memory and a way to see progress.",
   "steps": [
    {"text": "Write the generator that yields one parsed row at a time, so nothing bigger than a row is held.",
     "code": """def rows(path):
    with open(path, newline="") as fh:
        header = fh.readline().rstrip("\\n").split(",")
        for line in fh:
            values = line.rstrip("\\n").split(",")
            yield dict(zip(header, values))""" },
    {"text": "Chain the steps as generators, so the pipeline is lazy end to end and memory stays flat.",
     "code": """def only_paid(records):
    for r in records:
        if r["status"] == "paid":
            yield r

def with_total(records):
    for r in records:
        r["total"] = str(int(r["qty"]) * int(r["price"]))
        yield r

def write(path, records):
    with open(path, "w") as fh:
        fh.write("id,total\\n")
        for r in records:
            fh.write(r["id"] + "," + r["total"] + "\\n")""" },
    {"text": "Run it on a small file and check the output, then reason about memory instead of guessing.",
     "code": """open("/tmp/orders.csv", "w").write(
    "id,status,qty,price\\n1,paid,2,500\\n2,new,1,900\\n3,paid,1,1200\\n")
write("/tmp/out.csv", with_total(only_paid(rows("/tmp/orders.csv"))))
print(open("/tmp/out.csv").read())
# id,total
# 1,1000
# 3,1200""" },
    {"text": "Add the counter without breaking laziness, because a progress line that forces a list defeats the point.",
     "code": """import itertools

seen = 0
for r in with_total(only_paid(rows("/tmp/orders.csv"))):
    seen += 1
print("rows written", seen)     # rows written 2""" }],
   "final": "A pipeline that reads, filters and writes one row at a time, the same code working on a 2GB file, and a count that does not cost memory."},
  {"title": "A batch job that got slower when someone added threads",
   "problem": "A nightly job resizes 4,000 images in Python and took 40 minutes. Someone wrapped the loop in a thread pool and it took 41. The answer is not more threads, and the fix depends on where the time actually goes: arithmetic in Python, or waiting on the disk.",
   "steps": [
    {"text": "Measure the two kinds of work separately, because the right tool differs and the wrong one looks plausible.",
     "code": """import threading, time

def burn(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

def wait():
    time.sleep(0.2)

t = time.perf_counter()
burn(20_000_000); burn(20_000_000)
print("cpu serial ", round(time.perf_counter() - t, 1))     # about 1.5

t = time.perf_counter()
ts = [threading.Thread(target=burn, args=(20_000_000,)) for _ in range(2)]
[x.start() for x in ts]; [x.join() for x in ts]
print("cpu threads", round(time.perf_counter() - t, 1))     # about the same, the GIL""" },
    {"text": "For CPU work, move to processes, and pay the pickling cost once per task rather than once per row.",
     "code": """import multiprocessing

def resize(path):
    return path + ":done"

if __name__ == "__main__":
    paths = ["/tmp/img1.jpg", "/tmp/img2.jpg"]
    with multiprocessing.Pool(4) as pool:
        print(pool.map(resize, paths))   # ['/tmp/img1.jpg:done', '/tmp/img2.jpg:done']""" },
    {"text": "If the work is really waiting on the network, keep threads, and bound them so the other side does not rate-limit you.",
     "code": """from concurrent.futures import ThreadPoolExecutor

def fetch(url):
    return len(url)

with ThreadPoolExecutor(max_workers=8) as pool:
    print(list(pool.map(fetch, ["https://example.com/a", "https://example.com/b"])))   # [21, 21]""" },
    {"text": "Write down the decision rule where the next person will read it, because the next change will be made by someone in a hurry.",
     "code": """# arithmetic in Python -> processes (or a C extension), the GIL serialises threads
# waiting on network or disk -> threads, the lock is released while waiting
# thousands of connections -> asyncio, one thread and a scheduler
# anything that holds a lock across a network call -> neither, fix the lock first""" }],
   "final": "A job whose tool matches the work, a measured before and after, and a comment that stops the next person from repeating the thread-pool guess."}],
 "mistakes": [
  {"title": "The mutable default argument",
   "wrong": """def collect(row, bucket=[]):
    bucket.append(row)
    return bucket""",
   "right": """def collect(row, bucket=None):
    bucket = [] if bucket is None else bucket
    bucket.append(row)
    return bucket""",
   "why": "The default is evaluated once, at the `def`, and stored on the function object. Every call that omits the argument gets that same list, so state leaks between calls, between requests and between tests, and the first request after a deploy inherits whatever the last one left. You find it as a list that grows across requests, or a test that passes alone and fails in a suite. Use `None` and build the container inside the function, and use `field(default_factory=...)` in a dataclass."},
  {"title": "Catching everything and passing",
   "wrong": """try:
    send_receipt(order)
except Exception:
    pass""",
   "right": """try:
    send_receipt(order)
except SMTPError as exc:
    log.warning("receipt failed for %s: %s", order.id, exc)""",
   "why": "A bare except turns a failure into a silent wrong answer: the receipt never goes out, nobody knows, and the customer asks why they never got one. It also swallows the errors you need to find the real bug, including a `NameError` from a typo. You find it by grepping for `except` and reading every one. Catch the specific exception you can handle, log what you caught with the id of the thing it was about, and let everything else crash loudly."},
  {"title": "Modifying a list while iterating it",
   "wrong": """for row in rows:
    if row["status"] == "void":
        rows.remove(row)""",
   "right": """rows = [r for r in rows if r["status"] != "void"]""",
   "why": "Removing from a list shifts every later element down while the loop's index keeps moving forward, so the element right after a removed one is skipped. With two adjacent void rows you keep one, and the bug depends on the data, which is why it survives testing. You find it as a row that should have been deleted and was not. Build a new list with a comprehension, or iterate over a copy when you must mutate in place."},
  {"title": "Comparing values with is",
   "wrong": """if status is "paid":        # works in a test, fails in production
    ship(order)""",
   "right": """if status == "paid":
    ship(order)""",
   "why": "`is` compares identity. Small integers and interned strings sometimes give the same object for two equal values, so the check passes in a small test and fails for a string built at runtime from a database row or a request. It also raises a `SyntaxWarning` on current Python for a literal. Use `is` for `None`, `True`, `False` and sentinels you created yourself, and `==` for values."},
  {"title": "Sorting numbers that arrived as strings",
   "wrong": """sorted(rows, key=lambda r: r["amount"])      # '9' after '100'""",
   "right": """sorted(rows, key=lambda r: int(r["amount"]))""",
   "why": "Everything that comes from a CSV, a form or an API is a string until you convert it, and strings compare character by character, so `'9'` sorts after `'100'`. The output looks sorted, which is why nobody checks, until a report puts a 900 rupee order above a 100,000 rupee one. You find it when a top-ten list has the wrong rows in it. Convert in the key function so the conversion happens once per element, and convert at the boundary of the system so the rest of the code never sees a numeric string."}],
 "interview": [
  {"q": "What is the difference between `is` and `==`?",
   "a": "`==` compares values and calls `__eq__`; `is` compares identity, whether two names point at the same object. I use `is` for `None` and for sentinels, and `==` for everything else, because two equal strings or integers are not guaranteed to be the same object, and CPython's interning of small values makes `is` pass in a test and fail on a value read from a database."},
  {"q": "Why is a mutable default argument dangerous, and how do you fix it?",
   "a": "The default is evaluated once, when the `def` statement runs, and the object is stored on the function, so every call that omits the argument shares it. A list default becomes state that leaks across calls and requests. The fix is `None` as the default and a fresh container inside the function, or `field(default_factory=list)` in a dataclass. It is a debugging question because the symptom appears far from the definition."},
  {"q": "Explain the MRO, and why `super()` is not simply the parent class.",
   "a": "The MRO is the linear order in which a class's bases are searched, computed by C3 linearisation, and it is what `__mro__` shows. `super()` returns a proxy that continues the search from the next class in that order for the instance's actual type, so in a diamond every class runs once and the order is the MRO's order, not the lexical parent's. That is why cooperative multiple inheritance works, and why the last `super().__init__()` in the chain has to call `object` with no arguments."},
  {"q": "What is a descriptor, and how does `property` use one?",
   "a": "A descriptor is an object on a class that defines `__get__`, and optionally `__set__` or `__delete__`, so it controls attribute access. `property` is a data descriptor: reading the attribute calls its getter, assigning calls its setter, and because a data descriptor takes priority over the instance dictionary, it works even if an instance attribute has the same name. `classmethod`, `staticmethod` and `__slots__` are built on the same protocol, and `__set_name__` lets a descriptor learn the name it was assigned to."},
  {"q": "Write a decorator that takes arguments.",
   "a": "Three functions: the outer one takes the configuration and returns a decorator, the decorator takes the function and returns a wrapper, and the wrapper does the work and calls the function. I put `functools.wraps(fn)` on the wrapper so the name, docstring and signature survive, because otherwise every traceback and log line names `wrapper`. If the decorator needs to preserve the signature for introspection, `functools.wraps` handles it, and for anything more I would use a class-based decorator."},
  {"q": "What does `with` actually call, and what happens if `__exit__` returns True?",
   "a": "It calls `__enter__`, binds its return value to the `as` target, runs the block, and always calls `__exit__` with the exception type, value and traceback, or three `None`s if the block succeeded. If `__exit__` returns a truthy value the exception is suppressed and execution continues after the block, which is exactly how `contextlib.suppress` works and exactly how a careless `return True` hides a failure. Cleanup belongs in a `finally` inside a `contextmanager` generator, so it runs even on cancellation."},
  {"q": "What is the difference between an iterable and an iterator, and why is a generator single use?",
   "a": "An iterable has `__iter__` and returns an iterator; an iterator has `__next__` and raises `StopIteration` when exhausted. A generator is an iterator, so once it has been consumed it is done, and a second loop over the same object yields nothing. That is why a function returning a generator cannot be called twice for two consumers, and why a list is the right return when the caller may iterate more than once."},
  {"q": "When do you use threads, processes or asyncio in Python?",
   "a": "Threads when the work waits, because the GIL is released during I/O, so a thread pool turns five sequential requests into one round trip of time. Processes when the work is arithmetic in Python, because each process has its own interpreter and its own GIL, at the cost of startup and pickling. Asyncio when there are thousands of connections and the code is I/O bound, because one thread and a scheduler cost less than thousands of threads. The decision follows the profile, not the fashion."},
  {"q": "Why does `del` not free an object in a cycle, and what does?",
   "a": "CPython frees by reference count, and two objects pointing at each other keep each other's count at one, so deleting the names leaves the pair unreachable but alive. The generational cycle collector finds them by walking container objects and frees the group, which is why `gc.collect()` returns a count and why `weakref.ref` becomes `None` after it. A weak reference is the tool when I want to point at an object without keeping it alive, which is what a cache keyed by objects should use."},
  {"q": "How do you sort by one field descending and another ascending?",
   "a": "A tuple key with the descending field negated: `sorted(rows, key=lambda r: (-r[\"qty\"], r[\"name\"]))`. That works when the field is numeric. When it is a string, I either sort twice, ascending by the second key first and then descending by the first, because Python's sort is stable, or use a wrapper class with a reversed comparison. And I convert numeric strings in the key, because otherwise the sort is lexicographic and looks almost right."},
  {"q": "Do type hints enforce anything at runtime?",
   "a": "No. Annotations are stored in `__annotations__` and the interpreter does not check them, so a function annotated `int` accepts a string and returns whatever the operation produces. Enforcement happens in a type checker before the code runs, which is why a wrong hint is worse than no hint, and why the value is in `mypy` or `pyright` in CI. `Protocol` gives structural typing, so a function can accept anything with the right methods without an inheritance relationship."},
  {"q": "A nightly job's memory grows with every batch and the box gets killed. How do you find it?",
   "a": "I look for the container that outlives the batch: a module-level list or dict that accumulates results, a cache with no bound, a logger handler added per batch, or a cycle holding large objects until the collector runs. `tracemalloc` snapshots between two batches name the allocation site, and `gc.get_objects()` by type shows what is growing. Then I fix the lifetime, not the size: per-batch scope, a bounded cache, or a weak reference, and I measure again across three batches to prove it is flat."}],
 "practice": [
  {"task": "Write a `retry` decorator with a policy argument, a `Timer` context manager, and a generator that reads a file line by line, then test all three.",
   "good": "The decorator retries only the named exceptions and re-raises the last one with `functools.wraps` on the wrapper; the context manager's `__exit__` returns False unless it means to suppress; the reader holds one line at a time. A good answer says what each one does on the failure path, not just the happy path."},
  {"task": "Take the thread-pool version of a CPU-bound job, measure it against a process pool on a multi-core machine, and write down which one you would ship and why.",
   "good": "A measurement with the core count stated, an explanation that the GIL serialises bytecode so threads cannot help arithmetic, and a note on the pickling and startup cost that decides whether processes are worth it at this size."},
  {"task": "Find three functions in a codebase with a mutable default, an `except: pass`, or a `del` that frees nothing, and fix one of each with a test that fails on the old version.",
   "good": "The three named with the line, a test that fails before and passes after, and an explanation of the mechanism rather than the patch. A good answer also says which one a linter would have caught, because that is the version that stops the next one."}],
 "next": [
  ("Python tutorial", "https://docs.python.org/3/tutorial/"),
  ("Python data model", "https://docs.python.org/3/reference/datamodel.html"),
  ("The Python standard library", "https://docs.python.org/3/library/"),
  ("Real Python", "https://realpython.com/"),
 ],
}

INTERVIEW_KINDS = ["fundamentals", "debugging", "fundamentals", "fundamentals", "practical",
                   "fundamentals", "fundamentals", "system design", "debugging", "practical",
                   "fundamentals", "debugging"]
