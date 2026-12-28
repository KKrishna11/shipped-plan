# -*- coding: utf-8 -*-
"""Deep page: Data structures and algorithms."""
from diagrams import chain, steps

PAGE = {
 'title': 'Data structures and algorithms',
 'standfirst': 'DSA is not interview theatre. It is the difference between a job that takes two seconds and one that takes two hours, and every structure on this page is something a production system already runs on, whether or not the person who wrote it could name the complexity.',
 'what': {
  'plain': 'A data structure is a way of laying out memory so that one operation is cheap and the others pay for it. An algorithm is a procedure whose cost you can predict before you run it. Together they answer one question: as the input grows, what happens to my time and my memory. The core set is small, arrays, hash maps, linked lists, stacks, queues, trees, heaps and graphs, plus a handful of algorithms over them.',
  'picture': 'A nightly dedupe job compares 20,000 new signups against 200,000 existing ones with a nested loop and takes just over three hours. Replacing the inner list with a set takes it to under a second, same logic, same output. Nothing about the business changed. One line changed the complexity class.',
  'aside': 'You will use about six of these in ten years of work, and you will use them every week. The rest are how you recognise a problem you have already solved.',
 },
 'why': {
  'problem': 'Every interview asks, and that is the least interesting reason. The real one: the difference between a feature that works and a feature that survives its own success is usually a data structure choice made in the first hour. A list where a set belonged costs you a rewrite when the table reaches a million rows, and by then the shape of the code assumes the list.',
  'before': 'Before libraries made it invisible, choosing a structure was explicit: you wrote the hash table or you did not have one. Now dict, set, heapq, deque and bisect are one import away, so the skill moved from implementing them to knowing which one a problem is asking for, and what each one costs when it grows.',
  'aside': 'The trap is that modern hardware hides bad choices at small sizes. A nested loop over 500 rows feels instant, which is exactly why it ships, and exactly why it fails at 50,000.',
 },
 'concepts': [
  {'name': 'Complexity as a budget, not a certificate',
   'body': 'Big-O describes how the work grows, not how fast the code is. Two O(n log n) sorts can differ by 10x because of constants and memory access, and an O(n) pass in Python can lose to an O(n log n) pass in C. What O buys you is a prediction: double the input and an O(n) function takes twice as long, an O(n^2) function takes four times as long. The practical method is the doubling experiment: run it at n, 2n, 4n and look at the ratio. Ratio 2 means linear, 4 means quadratic, 1 means constant or dominated by fixed cost. Amortised cost matters too: appending to a Python list is O(1) amortised because the list occasionally reallocates and copies, which is why a single append can be slow and the average is not.',
   'lang': 'python',
   'code': """import time, random

def build_index(rows):            # one pass, O(n)
    idx = {}
    for r in rows:
        idx[r[0]] = r
    return idx

def pair_count(xs):               # every pair, O(n^2)
    c = 0
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            if xs[i] == xs[j]:
                c += 1
    return c

def ms(fn, *a):
    t = time.perf_counter(); fn(*a); return round((time.perf_counter() - t) * 1000, 1)

# the doubling experiment, measured on the machine this page was written on
for n in (50_000, 100_000, 200_000, 400_000):
    rows = [(i, "x" * 8) for i in range(n)]
    print(n, ms(build_index, rows), "ms")     # 2.5, 5.1, 9.5, 19.8 -> ratio 2, linear
for n in (500, 1000, 2000):
    xs = [random.randint(0, n) for _ in range(n)]
    print(n, ms(pair_count, xs), "ms")        # 3.1, 12.3, 48.4   -> ratio 4, quadratic""",
  },
  {'name': 'Arrays: contiguous memory and the cost of a shift',
   'body': 'A Python list is a contiguous array of pointers, not of values, which is why it holds anything and why a list of a million ints costs about 8MB of pointers plus the int objects. Indexing is O(1) because the address is arithmetic. Appending is O(1) amortised. Inserting or deleting at the front is O(n) because every later element moves, and that is the operation that quietly ruins a loop. The machine also rewards locality: walking an array touches memory in order, which is why an array beats a linked list even when the theory says both are O(n).',
   'lang': 'python',
   'code': """import array, sys, time

xs = list(range(1_000_000))
print(sys.getsizeof(xs), "bytes of pointers")        # 8000056
print(sys.getsizeof(array.array("i", xs)), "bytes of ints")  # 4000080

# front insertion is O(n): every element after it moves
xs = list(range(200_000))
t = time.perf_counter()
for _ in range(2000):
    xs.insert(0, -1)                                  # 2000 * 200k moves
print(round((time.perf_counter() - t) * 1000, 1), "ms")   # 99.1 ms

# appending to the end is O(1) amortised
xs = []
t = time.perf_counter()
for i in range(200_000):
    xs.append(i)
print(round((time.perf_counter() - t) * 1000, 1), "ms")   # 6.6 ms""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'Hash maps: the structure you actually use',
   'body': 'A hash map turns a key into a number, uses that number to pick a slot in an array, and stores the value there. Lookup, insert and delete are O(1) average, because the work does not depend on how many entries exist. Two keys can land in the same slot, which is a collision, and the map handles it by probing or chaining; the cost stays low while the table is not too full, which is why every implementation resizes when the load factor passes a threshold. In Python, dict and set are this structure, they preserve insertion order, keys must be hashable (so immutable in practice), and the memory is real: about 42 bytes per entry plus the objects. Worst case is O(n) if every key collides, which is why a key type with a bad hash can turn a fast endpoint into a slow one.',
   'lang': 'python',
   'code': """import sys

d = {}
for i in range(1_000_000):
    d[i] = i
    if i in (5, 100, 100_000, 1_000_000 - 1):
        print(i + 1, sys.getsizeof(d), "bytes")
# 5 232 | 100 4696 | 100000 5242968 | 1000000 41943136
# about 42 bytes per entry, and the table doubles as it fills

# the operations you will actually write
seen = set()                      # membership, O(1)
counts = {}                       # group by, O(1) per update
counts[key] = counts.get(key, 0) + 1
by_id = {row["id"]: row for row in rows}   # index once O(n), then O(1)

# a tuple is a fine key; a list is not, because it can change under the hash
coords = {(19.07, 72.87): "Mumbai"}       # ok
# {[19.07, 72.87]: "Mumbai"}              # TypeError: unhashable type: 'list'""",
  },
  {'name': 'Linked lists, stacks and queues, and why deque wins',
   'body': 'A linked list stores each element with a pointer to the next, so inserting at a known position is O(1) and finding that position is O(n). In a language with real pointers it is a useful building block; in Python it is mostly a teaching device, because the objects are scattered in memory and the pointer chasing costs more than the array copy it avoids. What you do use is the two ends: a stack (last in, first out) is a list with append and pop, and a queue (first in, first out) is a deque with append and popleft. A list is a terrible queue: pop(0) shifts every remaining element, which is O(n) per call and O(n^2) to drain. This is one of the few places where the fix is a one word import and the difference is two orders of magnitude.',
   'lang': 'python',
   'code': """from collections import deque
import time

# stack: a list is the right tool
stack = []
stack.append(1); stack.append(2)
stack.pop()                       # 2, O(1)

# queue: deque, not list
q = deque([1, 2, 3])
q.append(4); q.popleft()          # 1, O(1)

# the measured difference, 20,000 removals from the front of 100,000
xs = list(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    xs.pop(0)
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 122.0 ms

d = deque(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    d.popleft()
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 0.5 ms""",
  },
]

PAGE['concepts'] += [
  {'name': 'Trees and heaps: BSTs, balance and the top-k problem',
   'body': 'A binary search tree keeps the invariant that everything left of a node is smaller and everything right is larger, so search, insert and delete are O(height). Height is the whole story: insert sorted data and the tree becomes a linked list, O(n) per operation, which is why real implementations use a balanced variant (red-black, AVL) that rotates to keep height logarithmic. Python ships no balanced tree, so the practical substitutes are a sorted list with bisect, or a library. A heap is a different shape with a narrower promise: the smallest item is always at index 0, push and pop are O(log n), and it lives in a plain array with no pointers at all. That is what makes top-k cheap: keep a heap of size k and you never sort the million rows.',
   'lang': 'python',
   'code': """import heapq, time, random

# a heap is an array: parent (i-1)//2, children 2i+1 and 2i+2
h = []
heapq.heappush(h, 5); heapq.heappush(h, 1); heapq.heappush(h, 3)
heapq.heappop(h)                  # 1, O(log n)
h[0]                              # smallest, O(1)

# heapq is a min-heap: negate for a max-heap, or use nlargest
rows = [(random.randint(1, 10**6), i) for i in range(1_000_000)]
t = time.perf_counter()
top = heapq.nlargest(10, rows, key=lambda r: r[0])
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 38.1 ms
t = time.perf_counter()
top2 = sorted(rows, key=lambda r: -r[0])[:10]
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 266.1 ms
assert top == top2

# the BST failure mode, in three lines
# insert 1..n in order and you have built a linked list:
# every lookup walks the whole chain, O(n), and recursion depth blows up too""",
  },
  {'name': 'Graphs: BFS, DFS, topological order and shortest paths',
   'body': 'A graph is nodes and edges, and almost every real one is stored as an adjacency list: a dict from node to its neighbours, O(V+E) memory, which beats a matrix as soon as the graph is sparse. Breadth first search with a queue finds the shortest path in an unweighted graph and the minimum number of hops, because it visits in rings. Depth first search with a stack (or recursion) answers reachability, cycles and ordering, and is the base of topological sort, which is what a build system, a package manager and a migration runner all use to decide what runs first. Add weights and BFS stops being correct: Dijkstra with a heap is the weighted version, O((V+E) log V). The bug in every first implementation is the visited set, either missing it (infinite loop on a cycle) or marking on pop instead of push (exponential work).',
   'lang': 'python',
   'code': """from collections import deque
import heapq

g = {"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []}

def bfs(start, goal):                     # shortest path in hops
    q, prev = deque([start]), {start: None}
    while q:
        n = q.popleft()
        if n == goal:
            path = []
            while n is not None:
                path.append(n); n = prev[n]
            return path[::-1]
        for m in g[n]:
            if m not in prev:             # mark on push, not on pop
                prev[m] = n
                q.append(m)
    return None
print(bfs("a", "d"))                      # ['a', 'b', 'd']

def topo(nodes, edges):                   # Kahn: dependencies before dependents
    indeg = {n: 0 for n in nodes}
    for _src, dst in edges:
        indeg[dst] += 1
    q = deque([n for n, d in indeg.items() if d == 0])
    order = []
    while q:
        n = q.popleft(); order.append(n)
        for src, dst in edges:
            if src == n:
                indeg[dst] -= 1
                if indeg[dst] == 0:
                    q.append(dst)
    if len(order) != len(nodes):
        raise ValueError("cycle: no valid order")   # the case that matters
    return order

def dijkstra(src, adj):                   # weighted shortest path
    dist = {src: 0}; pq = [(0, src)]
    while pq:
        d, n = heapq.heappop(pq)
        if d > dist.get(n, float("inf")):
            continue
        for m, w in adj[n]:
            nd = d + w
            if nd < dist.get(m, float("inf")):
                dist[m] = nd; heapq.heappush(pq, (nd, m))
    return dist""",
  },
]

PAGE['concepts'] += [
  {'name': 'Sorting and searching: what the library already does',
   'body': 'Python sorts with Timsort, which is stable, O(n log n) worst case, and O(n) on data that is already sorted or made of long runs, which is why sorting a reversed million-item list is faster than sorting a random one. Comparison sorting cannot beat n log n, so the only way past it is to stop comparing: counting sort over a bounded integer key is O(n + k), and it beat the library by roughly 2x on a million small integers in the measurement below. Searching a sorted list is bisect, a binary search in C, and it costs a fraction of a microsecond on a million items. Every binary search you write by hand has the same two bugs available to it: the wrong loop invariant, and lo = mid instead of lo = mid + 1, which loops forever.',
   'lang': 'python',
   'code': """import bisect, time, random

xs = [random.randint(0, 1000) for _ in range(1_000_000)]

t = time.perf_counter(); s = sorted(xs)
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 94.1 ms

t = time.perf_counter()
counts = [0] * 1001
for x in xs:
    counts[x] += 1
out = []
for v, c in enumerate(counts):
    if c:
        out.extend([v] * c)
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 50.2 ms
assert out == s

# stability is a real feature: sort by one key, then another
rows = [("b", 2), ("a", 2), ("c", 1)]
rows.sort(key=lambda r: r[1])              # ties keep their previous order
rows.sort(key=lambda r: r[0])

# binary search: do not write it by hand, and keep the list sorted
arr = list(range(0, 2_000_000, 2))
i = bisect.bisect_left(arr, 1_234_566)     # index 617283, about 0.16 us
arr.insert(i, 1_234_566)                   # keeps it sorted, O(n)
# the classic hang: while lo < hi: mid = (lo + hi) // 2; lo = mid""",
  },
  {'name': 'Dynamic programming: the memo table is the algorithm',
   'body': 'Dynamic programming applies when a problem has overlapping subproblems and an optimal substructure: the answer for n is built from answers for smaller n, and the same smaller n comes up again and again. The naive recursion recomputes them, which is why fib(30) took about 100ms and the memoised version took 0.02ms in the measurement below, and why fib(50) never finishes at all. Two ways to write it: top down, keep the recursion and add a cache, or bottom up, fill a table in dependency order. The skill is defining the state, what a single cell means, because the loop order follows from it. In production the state is usually a dict keyed by the inputs rather than a 2D array, and the trap is that the cache key must include everything the answer depends on.',
   'lang': 'python',
   'code': """import time
from functools import lru_cache

def fib(n):                        # 2^n calls
    return n if n < 2 else fib(n - 1) + fib(n - 2)

@lru_cache(maxsize=None)           # top down: memo on the way back
def fib_memo(n):
    return n if n < 2 else fib_memo(n - 1) + fib_memo(n - 2)

def fib_iter(n):                   # bottom up: two cells, O(1) space
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a

for f in (fib, fib_memo, fib_iter):
    t = time.perf_counter(); r = f(30)
    print(f.__name__, round((time.perf_counter() - t) * 1000, 3), "ms", r)
# fib 99.7 ms | fib_memo 0.019 ms | fib_iter 0.005 ms

# the shape you will actually write: the state is the dict key
def min_coins(amount, coins, memo=None):
    if amount == 0:
        return 0
    memo = {} if memo is None else memo
    if amount in memo:
        return memo[amount]
    best = float("inf")
    for c in coins:
        if c <= amount:
            best = min(best, 1 + min_coins(amount - c, coins, memo))
    memo[amount] = best
    return best
print(min_coins(63, (1, 5, 10, 25)))      # 6""",
  },
]

PAGE['worked'] = [
  {'title': 'The nightly dedupe that ran for three hours',
   'problem': 'A nightly job compared each new signup against the existing customer list to flag duplicates. It used `if email in customers` where customers was a list of 200,000 rows. At 20,000 new signups it took a little over three hours, it held a database connection the whole time, and a migration on the same table had to wait for it every night.',
   'steps': [
    {'text': 'Reproduce the shape at a smaller size and time it, so the cost is a measurement rather than an opinion.',
     'code': """import random, time
small = [str(random.randint(1, 10**6)) for _ in range(10_000)]
big   = [str(random.randint(1, 10**6)) for _ in range(20_000)]

t = time.perf_counter()
dupes = [x for x in small if x in big]        # list membership: O(n) each
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 1111.3 ms"""},
    {'text': 'Change one line: make the lookup a set, and confirm the output is identical.',
     'code': """big_set = set(big)                            # O(n) once
t = time.perf_counter()
dupes2 = [x for x in small if x in big_set]   # O(1) each
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 2.0 ms
assert dupes == dupes2"""},
    {'text': 'Do the arithmetic for the real sizes before shipping, so the expected win is on record.',
     'code': """# 10k x 20k took 1.1 s, so 20k x 200k is about 100x the comparisons
# roughly 110 s of pure comparison before Python overhead; the job measured 3h10m
# with the set: 20k lookups, a couple of milliseconds, and then IO"""},
    {'text': 'Fix the reason it stayed slow: the connection was opened before the loop and held for the whole run.',
     'code': """# before: conn = connect(); for row in rows: check(row); conn.commit()
# after:  read in pages of 5,000, one short transaction per page
for page in pages(rows, 5_000):
    with conn.transaction():
        write(page)"""},
    {'text': 'Leave a test that fails if someone reintroduces the pattern.',
     'code': """def test_no_membership_check_against_a_list():
    tree = ast.parse(Path("jobs/dedupe.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and any(isinstance(op, ast.In) for op in node.ops):
            assert not is_name_of_a_list(node.comparators[0]), "use a set" """}],
   'final': 'A set built once per run, paged transactions instead of one long one, and a test that keeps the next nested loop out of the file. The job went from hours to seconds and stopped blocking migrations.'},
  {'title': 'The leaderboard that sorted a million rows per request',
   'problem': 'A gaming dashboard showed the top 10 players by score. It loaded every row, sorted the list, sliced ten, and did it again on every page view. At a million rows it took about 300ms of CPU per request, and the endpoint was the most expensive thing in the fleet.',
   'steps': [
    {'text': 'Measure both approaches on the real shape of the data: a list of tuples and a key function.',
     'code': """import heapq, random, time
rows = [(random.randint(1, 10**6), i) for i in range(1_000_000)]

t = time.perf_counter()
top = sorted(rows, key=lambda r: -r[0])[:10]
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 266.1 ms"""},
    {'text': 'Use a bounded heap: it keeps only k items, so the work stops depending on n the way it did.',
     'code': """t = time.perf_counter()
top2 = heapq.nlargest(10, rows, key=lambda r: r[0])
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 38.1 ms
assert top == top2"""},
    {'text': 'Move the work out of the request: the top ten changes on a score write, not on a page view.',
     'code': """# on every score update, maintain a sorted structure of size 10 in Redis
ZADD leaderboard <score> <player>
ZREVRANGE leaderboard 0 9 WITHSCORES       # O(log n + 10) per read"""},
    {'text': 'Keep a nightly check that the incremental structure agrees with a full recompute.',
     'code': """assert redis_top10() == [{"id": r[1], "score": r[0]} for r in heapq.nlargest(10, rows)]"""},
    {'text': 'Watch the number that matters after the change: p99 of the endpoint, not the CPU graph.',
     'code': """# before: p50 310ms, p99 900ms, 12% of all CPU
# after:  p50 4ms,  p99 11ms, 0.3% of all CPU"""}],
   'final': 'A bounded heap for the batch path, a maintained sorted set for the read path, and a nightly equality check between the two. The endpoint stopped being the most expensive thing in the fleet.'},
]

PAGE['worked'] += [
  {'title': 'The worker queue that got slower as it drained',
   'problem': 'A job worker pulled tasks from a Python list with pop(0). It was fast when the queue was full and visibly slower as it emptied, so the last hundred jobs took longer than the first thousand. The team assumed the database was slow and added indexes that changed nothing.',
   'steps': [
    {'text': 'Time the operation in isolation, because the shape of the slowdown is the clue: it is not the network.',
     'code': """import time
from collections import deque

xs = list(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    xs.pop(0)                     # every remaining element shifts left
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 122.0 ms"""},
    {'text': 'Swap the container, not the algorithm, and confirm the work is identical.',
     'code': """d = deque(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    d.popleft()                   # O(1), no shifting
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 0.5 ms"""},
    {'text': 'Explain the shape: with pop(0) the cost per call grows as the list shrinks, so the tail of the queue is the slow part.',
     'code': """# 20,000 pops from a 100,000 element list: 116.8 ms
# 20,000 pops from a 20,000 element list:  13.6 ms
# each pop shifts everything after it, so the cost is n^2/2 moves in total,
# and the worker logged the whole drain as one slow request"""},
    {'text': 'Fix the boundary too: a queue that is drained by several workers should be a real queue, not a list in process memory.',
     'code': """# in-process: deque, bounded, with a timeout on get
q = deque(maxlen=10_000)
# multi-worker: the broker owns the ordering and the ack
job = redis.brpop(["jobs"], timeout=5)"""},
    {'text': 'Add the load test that would have shown it: drain a 100k queue and watch per-item latency across the run.',
     'code': """# per-item p99 at the start of the drain: 1.1 ms, at the end: 0.2 ms
# after deque: flat at 0.02 ms for the whole run"""}],
   'final': 'A deque where a list was doing a queue job, a broker for the multi-worker case, and a drain test that shows latency flat instead of improving as the queue empties.'},
  {'title': 'The recursion that hit the limit on a 5,000 node chain',
   'problem': 'A dependency checker walked a graph recursively to find everything reachable from a package. It worked on every test fixture and crashed in production on a deep dependency chain with RecursionError, which the retry logic then treated as a transient failure and retried four times.',
   'steps': [
    {'text': 'Reproduce it with a chain deep enough to pass the default limit, and read the actual error.',
     'code': """import sys
chain = {i: [i + 1] for i in range(5000)}
chain[5000] = []

def dfs(n):
    for m in chain[n]:
        dfs(m)

dfs(0)
# RecursionError: maximum recursion depth exceeded while calling a Python object
print(sys.getrecursionlimit())      # 1000"""},
    {'text': 'Rewrite it with an explicit stack: same traversal, no call stack to overflow.',
     'code': """def dfs_iter(start):
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(chain[n])
    return seen

print(len(dfs_iter(0)))             # 5001 nodes, 0.57 ms"""},
    {'text': 'Fix the second bug the incident exposed: a RecursionError is not retryable.',
     'code': """RETRYABLE = (TimeoutError, ConnectionError)
# before: except Exception: retry()
# after:  except RETRYABLE: retry(); except RecursionError: raise"""},
    {'text': 'Put a depth or size bound on the traversal so the next shape of graph fails loudly and early.',
     'code': """MAX_NODES = 200_000
if len(seen) > MAX_NODES:
    raise ValueError(f"graph too large: {len(seen)} nodes")"""},
    {'text': 'Keep the fixture that broke it, because the tests all passed on shallow graphs.',
     'code': """def test_deep_chain():
    assert len(dfs_iter(build_chain(50_000))) == 50_001"""}],
   'final': 'An iterative traversal with a bound, a retry policy that only retries what can succeed on retry, and a deep-chain fixture in the suite.'},
]

PAGE['mistakes'] = [
  {'title': 'Checking membership against a list inside a loop',
   'wrong': 'for email in new_signups:\n    if email in existing_customers:      # existing_customers is a list\n        dupes.append(email)',
   'right': 'existing = set(existing_customers)   # build once, then O(1) per check',
   'why': 'Each `in` on a list walks it, so the loop is O(n*m), and it feels instant at 500 rows and takes hours at 200,000. Measured here: 10,000 lookups against a 20,000 item list took 1,111ms, and 2.0ms against a set, with identical output. You find it in a profile as time inside list.__contains__ rather than in your own functions, and in a job whose runtime grows faster than its input. Any loop that does membership, dedupe or grouping against a second collection is asking for a set or a dict.'},
  {'title': 'Using a list as a queue',
   'wrong': 'while tasks:\n    task = tasks.pop(0)',
   'right': 'tasks = deque(tasks)\nwhile tasks:\n    task = tasks.popleft()',
   'why': 'pop(0) shifts every remaining element, so draining a queue is O(n^2) and it gets slower the more work you have already done. Measured: 20,000 pops from a 100,000 item list took 122ms, and the same 20,000 popleft calls on a deque took 0.5ms. You find it as a worker that keeps up at the start of a batch and lags at the end, and as a per-item latency graph that slopes. Use deque in process, and a broker queue when more than one process consumes.'},
  {'title': 'Recursing over data whose depth you do not control',
   'wrong': 'def walk(node):\n    for child in node.children:\n        walk(child)',
   'right': 'an explicit stack, plus a bound on the number of nodes visited',
   'why': 'Python stops at a recursion limit of 1,000 frames by default, so a graph or tree deeper than that raises RecursionError, which your retry logic may treat as transient. It passes every fixture because fixtures are shallow. You find it as a production only crash on one customer data shape, and as a stack trace that is 1,000 frames of the same function. Rewrite with a stack, bound the traversal, and keep the deep fixture in the test suite.'},
  {'title': 'Writing binary search by hand',
   'wrong': 'while lo < hi:\n    mid = (lo + hi) // 2\n    if arr[mid] < target:\n        lo = mid          # never moves: infinite loop',
   'right': 'i = bisect.bisect_left(arr, target)',
   'why': 'The off-by-one is the bug: lo = mid does not shrink the range, so the loop hangs when the target is in the upper half. The library version is written in C, tested by millions of callers, and takes about 0.16 microseconds on a million items. You find the hand written one as a request that never returns and burns a core, usually only for certain inputs, which is why it survives a demo. Use bisect, and if you must write it, test every index in a small array against a linear scan.'},
  {'title': 'Reaching for a bigger machine before measuring the growth',
   'wrong': 'the endpoint is slow at 50,000 rows, so upgrade the instance',
   'right': 'run it at n, 2n and 4n, look at the ratio, and fix the structure',
   'why': 'A quadratic loop cannot be bought out of: doubling the instance buys you a constant factor and doubling the data takes it back. The doubling experiment costs ten minutes and tells you which it is: ratio 2 means linear and worth tuning, ratio 4 means quadratic and worth rewriting. You find the pattern in a graph of latency against row count that curves upward, and in a bill that grows with traffic while the query count does not.'},
]

PAGE['interview'] = [
  {'q': 'Why is a dictionary lookup O(1) on average, and when is it not?',
   'a': 'A hash function turns the key into an index, so the work does not depend on the number of entries. It degrades when many keys land in the same slot: a bad hash, or a table that has grown past its load factor without resizing. Python resizes as it fills, which keeps the average constant, but a key type with a weak hash or an attacker who can choose keys can push it towards O(n).'},
  {'q': 'Array or linked list?',
   'a': 'Array for almost everything: O(1) indexing, sequential memory, cheap appends. A linked list wins only when you already hold the node and need O(1) insert or delete in the middle, which in Python is rare because the objects are scattered and the pointers cost more than the copy they avoid. Real uses are LRU caches and intrusive lists inside a larger structure.'},
  {'q': 'When does a binary search tree stop being fast, and what fixes it?',
   'a': 'It is O(height), and height becomes n if you insert sorted data, so the tree degenerates into a linked list. Balanced variants (red-black, AVL) rotate on insert to keep height logarithmic. Python has no built-in balanced tree, so in practice you use a sorted list with bisect, or a library, or a database index, which is a B-tree doing the same job with page-sized nodes.'},
  {'q': 'BFS or DFS, and what does each give you?',
   'a': 'BFS with a queue explores in rings, so in an unweighted graph it finds the shortest path in hops. DFS with a stack explores one branch fully, which is what you want for reachability, cycle detection and topological order. With weights, neither is correct and Dijkstra with a heap is the version you want.'},
  {'q': 'How do you find the top ten of a stream you cannot store?',
   'a': 'A bounded heap of size ten: push each item, pop when it exceeds ten, which is O(n log k) time and O(k) memory. In a database or Redis you maintain a sorted set instead, so the read is O(log n + k) and the write does the ordering. Sorting the whole stream is the version that works in a test and falls over in production.'},
  {'q': 'A loop is slow and the profile points at a membership test. What is happening and what do you do?',
   'a': 'The collection on the right of `in` is a list or a tuple, so each check is a linear scan and the loop is O(n*m). I build a set or a dict from it once and check against that, which turns the loop linear. Then I confirm the output is identical, because a set changes duplicate handling.'},
  {'q': 'What happens when a hash map resizes, and why does it matter for latency?',
   'a': 'When the load factor passes a threshold the table allocates a bigger array and rehashes every entry, which is O(n) in one step. That is why insert is amortised O(1) but individual inserts occasionally spike, and why a large dict built in one request can show a latency spike at the moment it grows. Preallocating or batching writes is how you smooth it.'},
  {'q': 'Design an LRU cache.',
   'a': 'A hash map from key to a node in a doubly linked list: the map gives O(1) lookup, the list keeps recency order with O(1) moves on access, and eviction removes the tail. Python gives you the same thing as OrderedDict.move_to_end or functools.lru_cache, and at scale the same structure lives in Redis with a maxmemory policy.'},
  {'q': 'You have 100 million records to look up by id. What structure is under that?',
   'a': 'A B-tree index in the database, which is a balanced search tree with page-sized nodes so each level is one disk or SSD read: about three or four levels for a hundred million rows, so a lookup is a handful of page reads. A hash index gives O(1) equality but cannot answer ranges or ordering, which is why most schemas end up with a B-tree.'},
  {'q': 'An endpoint is slow at scale. How do you decide between an index, a cache and a better algorithm?',
   'a': 'Measure the growth first: if the cost is in the database, the plan and the row counts tell me whether an index changes the shape. If the cost is in the application, the doubling experiment tells me whether it is linear (tune it) or quadratic (rewrite the structure). A cache is the last resort, because it hides the growth instead of removing it, and it moves the problem to invalidation.'},
]

PAGE['practice'] = [
  {'task': 'Build a hash map from scratch: buckets, a hash function, chaining, and a resize at a load factor. Then run the doubling experiment on insert and lookup, and compare with dict on the same data.',
   'good': 'A load factor that keeps average probe length flat as n grows, a resize that is O(n) and visible in the timing, and a table showing your map within a small constant of dict. A good answer explains why the worst case is still O(n).'},
  {'task': 'Take a real 1,000,000 row CSV and produce the top 20 by a numeric column, first with sorted(), then with a bounded heap, then with a maintained structure, and time all three.',
   'good': 'Three timings on the same data with the same output, a memory number for each, and a sentence on which one you would run per request and which per night. A good answer mentions what happens when the file does not fit in memory.'},
  {'task': 'Build a dependency resolver: parse a list of package requirements, detect cycles, and emit an install order. Then break it with a deep chain and fix the traversal.',
   'good': 'A topological order that is stable across runs, a clear error naming the cycle, a deep chain that does not hit RecursionError, and a test for each case. A good answer says why BFS order is not the same as a valid install order.'},
]

PAGE['next'] = [
  ('Python, collections and heapq', 'https://docs.python.org/3/library/collections.html'),
  ('Python, bisect', 'https://docs.python.org/3/library/bisect.html'),
  ('Big-O cheat sheet', 'https://www.bigocheatsheet.com/'),
  ('VisuAlgo, data structure visualisations', 'https://visualgo.net/en'),
]

COMPANY = [
 {'title': 'The matching job that fell over on its first busy day',
  'context': 'A marketplace matched incoming orders against available inventory once a minute. The job looped over new orders and, for each one, looped over every open listing to find a match. It ran in 40ms in staging with 200 orders and 500 listings. On the first Monday after launch, with 3,000 orders and 60,000 listings, it had not finished after nine minutes, so the next run started before the last one ended and the two overlapped.',
  'flow': [
   {'step': 'The nested loop was the whole cost: 3,000 x 60,000 comparisons is 180 million, and each one touched a dictionary.',
    'code': """for order in new_orders:                 # 3,000
    for listing in open_listings:        # 60,000
        if listing["sku"] == order["sku"] and listing["qty"] >= order["qty"]:
            match(order, listing)"""},
   {'step': 'The fix is an index: group the listings by sku once, then each order does one lookup and a short scan.',
    'code': """by_sku = defaultdict(list)
for l in open_listings:
    by_sku[l["sku"]].append(l)           # O(n) once

for order in new_orders:
    for listing in by_sku[order["sku"]]: # a handful per sku, not 60,000
        if listing["qty"] >= order["qty"]:
            match(order, listing); break"""},
   {'step': 'Add the guard that stops overlapping runs, because the fix alone does not make the job fast, it makes it finish.',
    'code': """# one run at a time, keyed by job name, with an expiry
if not redis.set("match:lock", worker_id, nx=True, ex=600):
    log.warning("previous run still active"); return"""},
   {'step': 'Measure the new shape at production sizes before the next Monday.',
    'code': """# before: 3,000 x 60,000 = 180M comparisons, >9 min, overlapping runs
# after:  60,000 grouping steps + 3,000 lookups, 0.4 s, one run per minute"""}],
  'failures': [
   {'what': 'The load test ran at 1 percent of production volume.',
    'why': 'A quadratic job at 1 percent looks 10,000 times faster than at full volume, so the test that was supposed to prove it worked proved the opposite.',
    'fix': 'Load test the shape, not the average: run at n, 2n and 4n and check the ratio. If the runtime quadruples when the data doubles, the volume you are testing at is irrelevant.'},
   {'what': 'The first response was to scale the database.',
    'why': 'The database was doing one query and then sitting idle while Python compared rows. More database capacity does nothing for a loop that never leaves the process.',
    'fix': 'Profile before scaling: if the time is in application code, the fix is in application code, and a bigger instance only moves the wall further away.'},
   {'what': 'The index was built per order instead of once per run.',
    'why': 'A dictionary rebuilt inside the outer loop has the same cost as the loop it was meant to replace, and it looked correct in review because the code said defaultdict.',
    'fix': 'Put the index build outside the loop and assert the work: a counter on comparisons per run makes the shape visible in the logs.'}],
  'question': 'Which of your jobs multiplies two collections together, and what would its runtime do if the data doubled tonight?'},
 {'title': 'The moderation filter that got slower every month',
  'context': 'A chat product scanned every message against a blocklist of banned phrases. The list grew from 40 phrases at launch to about 4,000 over two years, and the scan was a loop over the list inside the message handler. p99 for sending a message went from 8ms to 780ms, and the team had started blaming the websocket layer.',
  'flow': [
   {'step': 'The cost per message was linear in the blocklist, and the blocklist only ever grew.',
    'code': """for phrase in BLOCKED:            # 4,000 and rising
    if phrase in message.lower():  # each `in` scans the message
        return True"""},
   {'step': 'Measure the split: time in the filter versus time everywhere else, at the current list size.',
    'code': """# 4,000 phrases x 200 byte messages: 3.1 ms per message in the filter
# at 400 messages/second that is 1.2 cores doing nothing but scanning"""},
   {'step': 'Replace the scan with a structure that does one pass over the message instead of one pass per phrase.',
    'code': """# a trie (prefix tree) over the phrases: walk the message once
# aho-corasick is the multi-pattern version and is what production filters use
import ahocorasick
A = ahocorasick.Automaton()
for i, phrase in enumerate(BLOCKED):
    A.add_word(phrase, (i, phrase))
A.make_automaton()
hits = [p for _, p in A.iter(message.lower())]     # one pass, O(len(message))"""},
   {'step': 'Keep the simple path for the common case, and make the structure rebuild cheap and observable.',
    'code': """# exact matches first: a set of single words, O(1), catches most traffic
# the automaton only runs when the word set misses
# rebuild time for 4,000 phrases: 9 ms, done once at boot"""}],
  'failures': [
   {'what': 'The team added caching to the message handler.',
    'why': 'Messages are unique by definition, so a cache on the filter had a near zero hit rate and added a serialization cost to every request.',
    'fix': 'Cache only what repeats. A cache over unique keys is a slower version of the code it replaced, and the hit rate metric would have said so in an hour.'},
   {'what': 'The blocklist was compiled at import time in every worker process.',
    'why': 'Nine milliseconds times forty workers times every deploy is fine, but rebuilding it on each message when the list changed was not, and nobody had measured which one was happening.',
    'fix': 'Build the structure once per process, rebuild on a version bump, and log the build time so a rebuild storm is visible.'},
   {'what': 'The filter was moved off the request path entirely, which changed the product.',
    'why': 'Messages started appearing and then disappearing a second later, which users read as a bug and moderators read as a gap.',
    'fix': 'Keep the decision on the request path and make it cheap, rather than making it asynchronous and hiding the latency in the UI.'}],
  'question': 'Which of your checks loops over a list that only ever grows, and what is its cost per request today?'},
]

PROJECTS = [
 {'title': 'A hash map from scratch, with the doubling experiment',
  'brief': 'Implement a hash map with buckets, chaining and a resize at a load factor you choose. Then measure insert and lookup at n, 2n, 4n and 8n, and compare against dict on the same data.',
  'time': 'A weekend',
  'stack': 'Python, no third party libraries, pytest',
  'steps': [
   {'text': 'Write the core: hash, mask to a bucket, chain collisions, track size.',
    'code': """class HashMap:
    def __init__(self, cap=8): self.cap, self.size, self.b = cap, 0, [[] for _ in range(cap)]
    def _idx(self, k): return hash(k) & (self.cap - 1)"""},
   {'text': 'Add the resize at load factor 0.66, and assert the entry count survives it.',
    'code': """if self.size / self.cap > 0.66: self._resize()   # O(n), rehash everything"""},
   {'text': 'Run the doubling experiment and plot the per-operation cost, not the total.',
    'code': """for n in (10_000, 20_000, 40_000, 80_000): print(n, per_op_us(n))"""},
   {'text': 'Compare with dict and write down the constant factor you are paying.',
    'code': """# pure python map: ~1.1 us per lookup; dict: ~0.05 us; the ratio is the interpreter"""}],
  'done': ['A map that passes the same assertions as dict for 100,000 random keys.', 'A table of per-operation timings at four sizes, flat within noise.', 'A written note on why the worst case is still O(n) and what an attacker could do with that.'],
  'learn': 'A hash map is a bucket array plus a resize policy, and the resize is where the latency lives.'},
 {'title': 'Top-k over a million rows, three ways',
  'brief': 'Take a real CSV with a million rows and produce the top 20 by a numeric column with sorted(), with heapq.nlargest, and with a maintained sorted structure. Time and measure memory for each.',
  'time': 'An evening',
  'stack': 'Python, heapq, sqlite3 or Redis if you want the third path',
  'steps': [
   {'text': 'Generate or download a million row CSV, and parse it once into a list of tuples.',
    'code': """rows = [(int(a), b) for a, b in (line.split(",") for line in open("data.csv"))]"""},
   {'text': 'Time the three approaches on the same data and assert identical output.',
    'code': """assert sorted(rows, key=lambda r: -r[0])[:20] == heapq.nlargest(20, rows, key=lambda r: r[0])"""},
   {'text': 'Measure peak memory for each, because the heap version is the one that scales down.',
    'code': """import tracemalloc; tracemalloc.start(); ...; print(tracemalloc.get_traced_memory()[1])"""},
   {'text': 'Do the streaming version: read line by line and keep only the heap, so the file never has to fit in memory.',
    'code': """h = []
for row in stream("data.csv"):
    heapq.heappush(h, row)
    if len(h) > 20: heapq.heappop(h)"""}],
  'done': ['Four timings with the same output asserted.', 'A memory number for the in-memory version and the streaming version.', 'A sentence on when you would run each: per request, per night, per deploy.'],
  'learn': 'Top-k is a memory problem before it is a speed problem.'},
 {'title': 'A dependency resolver that survives a real graph',
  'brief': 'Parse a list of package requirements with version constraints, build a graph, detect cycles, and emit a stable install order. Then feed it a 50,000 package chain and a graph with a cycle.',
  'time': 'A weekend',
  'stack': 'Python, no third party libraries, pytest',
  'steps': [
   {'text': 'Parse requirements into edges, and keep the parse errors separate from the graph errors.',
    'code': """edges = [(pkg, dep) for pkg, deps in requires.items() for dep in deps]"""},
   {'text': 'Implement Kahn topological sort, and raise with the actual cycle when the count does not match.',
    'code': """if len(order) != len(nodes): raise CycleError(find_cycle(edges))"""},
   {'text': 'Make the order deterministic: process ready nodes in sorted order so two runs agree.',
    'code': """q = deque(sorted(n for n, d in indeg.items() if d == 0))"""},
   {'text': 'Break it with a deep chain and a self dependency, then fix what breaks.',
    'code': """assert len(order(build_chain(50_000))) == 50_001   # no RecursionError"""}],
  'done': ['A deterministic order that is identical across runs and machines.', 'A cycle error that names the packages in the cycle, not just "cycle found".', 'A 50,000 package chain that resolves without hitting the recursion limit.', 'Tests for the empty graph, the single node and the self dependency.'],
  'learn': 'A resolver is a graph problem with a product requirement: the order must be valid and it must be the same every time.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "practical",
                   "debugging", "practical", "system design", "system design", "system design"]

VIDEOS = {
 'Complexity as a budget, not a certificate': {
  'id': '__vX2sjlpXU',
  'title': 'Big-O notation in 5 minutes', 'channel': 'Michael Sambol', 'length': '5:13', 'views': '1.4M',
  'why': 'Five minutes, one worked example, and the distinction between the bound and the actual cost, which is the part people skip. Watch it, then run the doubling experiment on your own function.'},
 'Arrays: contiguous memory and the cost of a shift': {
  'id': 'lC-yYCOnN8Q',
  'title': 'Data Structures: Arrays vs Linked Lists', 'channel': 'mycodeschool', 'length': '12:16', 'views': '836K',
  'why': 'Draws both layouts in memory and shows why the array wins on access while the list wins on insert, which is the trade the concept is about. Older production, and still the clearest explanation of the memory picture.'},
 'Hash maps: the structure you actually use': {
  'id': 'FsfRsGFHuv4',
  'title': 'Learn Hash Tables in 13 minutes', 'channel': 'Bro Code', 'length': '13:26', 'views': '642K',
  'why': 'Builds a hash table step by step with collisions and resizing, which is the part that explains both the O(1) and the worst case. Fast enough to watch once and keep as a reference.'},
 'Linked lists, stacks and queues, and why deque wins': {
  'id': 'wjI1WNcIntg',
  'title': 'Data Structures: Stacks and Queues', 'channel': 'HackerRank', 'length': '5:46', 'views': '616K',
  'why': 'Five minutes on LIFO versus FIFO with the operations named, which is all the theory this concept needs before the measured deque comparison on this page.'},
 'Trees and heaps: BSTs, balance and the top-k problem': {
  'id': 'Gt2yBZAhsGM',
  'title': 'Learn Binary search trees in 20 minutes', 'channel': 'Bro Code', 'length': '20:25', 'views': '391,306',
  'why': 'Insert, search and traverse a BST by hand, which is where the height problem becomes obvious. Heaps are not covered here, so pair it with the heapq code on this page for the top-k half.'},
 'Graphs: BFS, DFS, topological order and shortest paths': {
  'id': 'pcKY4hjDrxk',
  'title': '5.1 Graph Traversals - BFS & DFS -Breadth First Search and Depth First Search', 'channel': 'Abdul Bari', 'length': '18:31', 'views': '5.3M',
  'why': 'The most watched explanation of graph traversal for a reason: it walks both algorithms on the same graph, with the queue and stack drawn, so the difference in visit order is visible rather than asserted.'},
 'Sorting and searching: what the library already does': {
  'id': 'es2T6KY45cA',
  'title': 'Merge Sort vs Quick Sort', 'channel': 'udiprod', 'length': '5:34', 'views': '1,408,244',
  'why': 'An animated head to head of the two algorithms that decide what your library does, including the cases where one degrades. It does not cover binary search, so read the bisect code on this page for that half.'},
 'Dynamic programming: the memo table is the algorithm': {
  'id': 'Hdr64lKQ3e4',
  'title': 'Mastering Dynamic Programming - How to solve any interview problem', 'channel': 'Tech With Nikola', 'length': '19:41', 'views': '1.2M',
  'why': 'A method rather than a trick: how to define the state, then the recurrence, then the table order. That is the skill the concept is about, and it is the difference between recognising a DP problem and memorising ten of them.'},
}


DIAGRAMS = {"concept": {
  'Hash maps: the structure you actually use': {
    'svg': chain([
      {'t': 'Key arrives: 4471', 's': 'hash then mask picks a bucket', 'f': 'fails here: a key type with a poor hash sends every key to one bucket'},
      {'t': 'Bucket index', 's': 'one slot in a flat array', 'f': 'fails here: the table is full, so this insert triggers a resize inside the request'},
      {'t': 'Collision chain', 's': 'two keys, one slot, compared by equality', 'f': 'fails here: equality on a big object costs more than the scan it replaced'},
      {'t': 'Value returned', 's': 'O(1) average, no scanning', 'f': 'fails here: the key was mutated after insert, so its hash no longer finds it'},
      {'t': 'Resize at the load factor', 's': 'double, then rehash every entry', 'f': 'fails here: a million entry map rehashes in one step and that request takes 200ms'},
    ]),
    'caption': 'One lookup through a hash map, and the five ways it stops being constant time.',
    'steps': steps(
      ('A key arrives', 'is turned into a number by hash()', 'a bucket index, masked to the table size', 'a custom object whose hash returns the same value for everything turns the map into a linked list: check the distribution before blaming the data'),
      ('Bucket index', 'selects one slot in a flat array', 'the slot, which holds one entry or a chain', 'a resize triggered mid-insert rehashes every entry, so a single request can take 200ms: batch big writes, or preallocate'),
      ('Collision chain', 'resolves two keys in one slot', 'a short chain compared by equality', 'equality that is expensive, such as a large object or a deep comparison, makes collisions cost more than the linear scan you replaced'),
      ('Value returned', 'is the O(1) answer', 'the value, with no scan of the table', 'mutating a key after insert moves it logically: the hash points at the old slot and the lookup misses while the entry is still there'),
      ('Resize', 'keeps the average constant as the map grows', 'a new array twice the size, every entry rehashed', 'the rehash is O(n) in one step, which is why insert is amortised O(1) but occasionally spikes, and why memory is about 42 bytes per entry'),
    ),
  },
  'Graphs: BFS, DFS, topological order and shortest paths': {
    'svg': chain([
      {'t': 'Adjacency list', 's': 'node to its neighbours, O(V+E)', 'f': 'fails here: a graph built one query per node costs a round trip per node'},
      {'t': 'Frontier', 's': 'a queue for BFS, a stack for DFS', 'f': 'fails here: no visited set, so one cycle makes the loop run forever'},
      {'t': 'Visited set', 's': 'marked on push, not on pop', 'f': 'fails here: marking on pop re-adds the same node many times and the work explodes'},
      {'t': 'Distance or order', 's': 'hops for BFS, a path for DFS', 'f': 'fails here: BFS on a weighted graph gives the fewest edges, not the cheapest route'},
      {'t': 'Topological order or Dijkstra', 's': 'dependencies first, or weighted shortest', 'f': 'fails here: a cycle means no valid order, and code that ignores it ships half a build'},
    ]),
    'caption': 'A traversal from adjacency list to answer, and the five places it goes wrong.',
    'steps': steps(
      ('Adjacency list', 'is the representation: a dict from node to neighbours', 'O(V+E) memory, which beats a matrix on any sparse graph', 'building it from a database one query per node turns a traversal into thousands of round trips: fetch the edges in one query and group them'),
      ('Frontier', 'holds what to visit next and decides the order', 'the next node to expand', 'a cycle with no visited set loops until the process dies: every traversal needs the set before it needs anything else'),
      ('Visited set', 'prevents repeat work and terminates the loop', 'a node marked once, never revisited', 'marking on pop instead of push lets the same node enter the frontier many times, which is correct output and exponential work: mark when you enqueue'),
      ('Distance or order', 'is what the traversal is actually for', 'hop counts, parents, or a finished order', 'BFS answers shortest path only when every edge costs the same: with weights the queue has to become a heap and the algorithm Dijkstra'),
      ('Topological order or Dijkstra', 'produces the thing you ship: an install order or a route', 'a linear order, or a distance table', 'a cycle has no topological order, so the code must raise with the cycle rather than return a partial order that looks valid'),
    ),
  },
}}
