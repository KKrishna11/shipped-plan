# -*- coding: utf-8 -*-
"""Deep page: Data structures and algorithms."""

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
     {
      'name': 'Complexity as a budget, not a certificate',
      'body': 'Big-O is a way to spend a constraint, not a grade to collect. The interview version: read the input size and the time limit, decide what complexity fits, and only then choose the structure. At n up to a few thousand, a nested loop is fine; at n of a hundred thousand, O(n log n) is the target and O(n²) is a timeout; at n of a million, you are looking for one pass. The constant matters more than the exponent at small n, which is why a hash map with a bad hash can lose to a sorted array with binary search. And the complexity that matters is the one inside the loop, not the one on the function: a "single pass" that does `list.pop(0)` is O(n²) because each pop shifts the list. Worked through: counting pairs whose sum is a target is O(n²) with two loops and O(n) with a set, and the set version is not clever, it is the same algorithm with the lookup moved from the loop to the structure.',
      'code': '''import timeit

def pair_count_naive(xs, target):
    count = 0
    for i in range(len(xs)):
        for j in range(i + 1, len(xs)):
            if xs[i] + xs[j] == target:
                count += 1
    return count

def pair_count_set(xs, target):
    seen, count = set(), 0
    for x in xs:
        count += seen.__contains__(target - x)
        seen.add(x)
    return count

xs = list(range(2000))
assert pair_count_naive(xs, 1000) == pair_count_set(xs, 1000)

for fn in (pair_count_naive, pair_count_set):
    print(fn.__name__, "%.1f ms" % (timeit.timeit(lambda: fn(xs, 1000), number=1) * 1000))

# the same algorithm, one structure different: the lookup moved out of the loop.
# read the constraint first: n = 2000 tolerates the naive one, n = 200000 does not.''',
      'lang': 'python',
     },
     {
      'name': 'Arrays: contiguous memory and the cost of a shift',
      'body': 'An array is a block of memory and an index, so reading `a[i]` is one multiplication and one load, which is why iteration over a list is fast and why the cache likes it. The cost is at the edges: inserting at the front shifts every element, deleting from the middle shifts everything after it, and that shift is the O(n) that turns a loop into a quadratic. Two consequences worth stating in an interview. `list.pop(0)` and `list.insert(0, x)` are O(n), so a queue built on a list is O(n²) for n operations, which is why `collections.deque` exists. And slicing copies: `a[1:]` inside a loop allocates a new list each time, so a recursive solution that slices is O(n²) in memory even when it looks linear. Appending to the end is amortised O(1) because the list over-allocates, which is the one thing that makes a list a good stack.',
      'code': '''import timeit
from collections import deque

n = 20_000
data = list(range(n))

def queue_with_list(xs):
    q = list(xs)
    total = 0
    while q:
        total += q.pop(0)          # O(n) per pop: the whole tail shifts
    return total

def queue_with_deque(xs):
    q = deque(xs)
    total = 0
    while q:
        total += q.popleft()       # O(1)
    return total

print("list  %.1f ms" % (timeit.timeit(lambda: queue_with_list(data), number=1) * 1000))
print("deque %.1f ms" % (timeit.timeit(lambda: queue_with_deque(data), number=1) * 1000))

# the trap in recursive code: a[1:] allocates a copy at every level
def total_slicing(xs):
    return 0 if not xs else xs[0] + total_slicing(xs[1:])   # O(n^2) memory and time

def total_index(xs, i=0):
    return 0 if i == len(xs) else xs[i] + total_index(xs, i + 1)   # O(n)

assert total_slicing(data[:100]) == total_index(data[:100])''',
      'lang': 'python',
     },
     {
      'name': 'Hash maps: the structure you actually use',
      'body': 'A hash map is an array plus a hash function plus a collision policy, and the average O(1) is a consequence of the load factor rather than a promise. Three things an interviewer expects you to say. Lookup, insert and delete are O(1) average and O(n) worst case, and the worst case is real when an attacker can choose the keys, which is why Python randomises string hashing per process. Iteration order is insertion order in Python, which is a language guarantee and not a property of hash maps in general. And the key has to be hashable and immutable: a tuple is, a list is not, and a custom object is only if you implement `__hash__` and `__eq__` consistently, because two equal objects must hash the same or the map silently loses entries. The pattern that solves a whole family of interview questions is the seen-set: trade O(n) memory for turning a nested search into one pass.',
      'code': '''from collections import Counter, defaultdict

# the seen-set pattern: one pass instead of a nested loop
def first_duplicate(xs):
    seen = set()
    for x in xs:
        if x in seen:
            return x
        seen.add(x)
    return None

# counting without a get() dance
def word_counts(text):
    return Counter(text.split())

# grouping: the value is a list, and defaultdict builds it on first access
def by_first_letter(words):
    groups = defaultdict(list)
    for w in words:
        groups[w[0]].append(w)
    return dict(groups)

assert first_duplicate([3, 1, 4, 1, 5]) == 1
assert word_counts("a b a").most_common(1) == [("a", 2)]
assert by_first_letter(["apple", "avocado", "fig"])["a"] == ["apple", "avocado"]

# a custom key needs __hash__ and __eq__ to agree, or the map loses entries
class Point:
    __slots__ = ("x", "y")
    def __init__(self, x, y):
        self.x, self.y = x, y
    def __eq__(self, other):
        return isinstance(other, Point) and (self.x, self.y) == (other.x, other.y)
    def __hash__(self):
        return hash((self.x, self.y))

assert len({Point(1, 2), Point(1, 2)}) == 1      # equal and same hash: one entry''',
      'lang': 'python',
     },
     {
      'name': 'Linked lists, stacks and queues, and why deque wins',
      'body': 'A linked list is a set of nodes with pointers, and its selling point is O(1) insert and delete given a reference to the node, at the cost of O(n) lookup and terrible cache behaviour, because the nodes are scattered in memory. That trade is why a linked list rarely wins in practice: a Python list iterates faster than a linked list of the same size, because the processor prefetches contiguous memory. What the questions are really testing is whether you know which end is cheap. A stack is last-in-first-out and a Python list is a perfect stack, since append and pop at the end are amortised O(1). A queue is first-in-first-out and a list is the wrong structure, because pop from the front shifts everything, so `collections.deque` is the answer, with O(1) at both ends. A monotonic stack and a sliding-window deque are the two patterns that turn a nested loop into one pass, and both are worth being able to write from memory.',
      'code': '''from collections import deque

# a stack: the end of a list is O(1) amortised
def is_balanced(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for ch in s:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs:
            if not stack or stack.pop() != pairs[ch]:
                return False
    return not stack

# a queue: deque, because pop(0) on a list is O(n)
def bfs_levels(graph, start):
    seen, order, q = {start}, [], deque([start])
    while q:
        node = q.popleft()
        order.append(node)
        for nxt in graph[node]:
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return order

# a monotonic stack: the next greater element in one pass, not two loops
def next_greater(xs):
    out, stack = [-1] * len(xs), []
    for i, x in enumerate(xs):
        while stack and xs[stack[-1]] < x:
            out[stack.pop()] = x
        stack.append(i)
    return out

assert is_balanced("{[()]}")
assert bfs_levels({"a": ["b", "c"], "b": [], "c": []}, "a") == ["a", "b", "c"]
assert next_greater([2, 1, 3]) == [3, 3, -1]''',
      'lang': 'python',
     },
     {
      'name': 'Trees and heaps: BSTs, balance and the top-k problem',
      'body': 'A binary search tree gives O(log n) search only while it is balanced, and a sorted insertion order degenerates it into a linked list with O(n) search, which is why every real implementation uses a self-balancing variant: a red-black tree in Java, a B-tree in a database index. In Python there is no built-in balanced tree, so the interview answer is a heap or a sorted list depending on the operation mix. A heap is a complete binary tree in an array with the parent smaller than its children, which gives O(1) peek and O(log n) push and pop, and it is the structure for top-k, merging k sorted lists, and a scheduler. The top-k pattern worth memorising: keep a min-heap of size k and push each element, popping when it exceeds k, which is O(n log k) and beats sorting the whole input when k is small.',
      'code': '''import heapq

# the k largest, without sorting everything: a min-heap of size k, O(n log k)
def top_k(xs, k):
    heap = []
    for x in xs:
        heapq.heappush(heap, x)
        if len(heap) > k:
            heapq.heappop(heap)          # drop the smallest of the current best k
    return sorted(heap, reverse=True)

# a heap of tuples gives a priority queue with a tiebreaker, which avoids comparing
# the payload when two priorities are equal
def merge_sorted(lists):
    heap = []
    for i, xs in enumerate(lists):
        if xs:
            heapq.heappush(heap, (xs[0], i, 0))
    out = []
    while heap:
        value, list_i, index = heapq.heappop(heap)
        out.append(value)
        if index + 1 < len(lists[list_i]):
            heapq.heappush(heap, (lists[list_i][index + 1], list_i, index + 1))
    return out

assert top_k([5, 1, 9, 3, 7], 2) == [9, 7]
assert merge_sorted([[1, 4], [2, 5], [3, 6]]) == [1, 2, 3, 4, 5, 6]

# a BST is O(log n) only while balanced: inserting 1..n in order degenerates it to a
# list, which is why Java's TreeMap is red-black and a database index is a B-tree.''',
      'lang': 'python',
     },
     {
      'name': 'Graphs: BFS, DFS, topological order and shortest paths',
      'body': "A graph is nodes and edges, and the four algorithms that cover most questions are BFS, DFS, topological sort and Dijkstra, each tied to one property of the graph. BFS with a queue finds the shortest path in an unweighted graph, because it visits by distance. DFS with a stack or recursion explores a branch fully, which is what you want for connected components, cycle detection and anything with backtracking. A topological order exists only for a directed acyclic graph, and the two ways to produce it are Kahn's algorithm, which repeatedly removes a node with no incoming edges, and a DFS post-order reversed. Dijkstra with a heap handles non-negative weights; a negative weight needs Bellman-Ford, and the interview point is knowing why: Dijkstra finalises a node's distance, and a negative edge can invalidate that. The representation matters too: an adjacency list is O(V+E) memory and the default, an adjacency matrix is O(V²) and only wins for dense graphs.",
      'code': '''import heapq
from collections import deque, defaultdict

def bfs_shortest(graph, start):
    dist = {start: 0}
    q = deque([start])
    while q:
        node = q.popleft()
        for nxt in graph[node]:
            if nxt not in dist:
                dist[nxt] = dist[node] + 1
                q.append(nxt)
    return dist

def topo_sort(graph, nodes):
    indegree = {n: 0 for n in nodes}
    for n in nodes:
        for nxt in graph[n]:
            indegree[nxt] += 1
    q = deque([n for n in nodes if indegree[n] == 0])
    order = []
    while q:
        node = q.popleft()
        order.append(node)
        for nxt in graph[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                q.append(nxt)
    return order if len(order) == len(nodes) else None      # None means a cycle

def dijkstra(graph, start):
    dist = defaultdict(lambda: float("inf"))
    dist[start] = 0
    heap = [(0, start)]
    while heap:
        d, node = heapq.heappop(heap)
        if d > dist[node]:
            continue                       # a stale entry, superseded by a shorter path
        for nxt, weight in graph[node]:
            if d + weight < dist[nxt]:
                dist[nxt] = d + weight
                heapq.heappush(heap, (dist[nxt], nxt))
    return dict(dist)

g = {"a": ["b", "c"], "b": ["d"], "c": ["d"], "d": []}
assert bfs_shortest(g, "a") == {"a": 0, "b": 1, "c": 1, "d": 2}
assert topo_sort(g, list(g)) == ["a", "b", "c", "d"]
weighted = {"a": [("b", 2), ("c", 5)], "b": [("c", 1)], "c": []}
assert dijkstra(weighted, "a") == {"a": 0, "b": 2, "c": 3}   # not the direct edge''',
      'lang': 'python',
     },
     {
      'name': 'Sorting and searching: what the library already does',
      'body': "Python's sort is Timsort, a stable merge sort with O(n log n) worst case and O(n) on data that is already nearly sorted, and `sorted` on a list of tuples sorts by the first element then the second, which removes most custom comparator code. Two things worth knowing. Sorting is stable, so sorting by one key and then another gives a secondary-then-primary order without a compound key. And `key=` is called once per element, while a comparator is called O(n log n) times, which is why `key=` is the right tool even for a computed sort. For searching, `bisect` on a sorted list is O(log n) and is the answer when the data is static and the queries are many. The interview point is not writing quicksort; it is knowing when the sort is the bottleneck, when it can be avoided by a heap, and when a hash map replaces it entirely.",
      'code': '''from bisect import bisect_left, insort
from operator import itemgetter

rows = [("b", 2), ("a", 3), ("b", 1)]

# sort by one key, then another: stability makes it a two-pass composition
by_second = sorted(rows, key=itemgetter(1))
by_first_then_second = sorted(by_second, key=itemgetter(0))
assert by_first_then_second == [("a", 3), ("b", 1), ("b", 2)]

# a key function is called once per element, not once per comparison
by_abs = sorted([-3, 1, -2], key=abs)

# binary search on a sorted list: O(log n), and the insertion point is free
xs = [1, 3, 5, 7]
assert bisect_left(xs, 5) == 2
insort(xs, 4)                       # keeps the list sorted, O(n) for the shift
assert xs == [1, 3, 4, 5, 7]

# when not to sort: the k largest is a heap, and a membership test is a set.
# sorting 10 million rows to answer "is this id present" is the mistake the
# structure choice exists to prevent.''',
      'lang': 'python',
     },
     {
      'name': 'Dynamic programming: the memo table is the algorithm',
      'body': 'Dynamic programming is recursion plus two decisions: what the state is, and in what order to fill it. The state is the smallest set of values that makes the remaining problem identical to a subproblem, and getting it wrong is why a DP solution feels like guessing. The two shapes are top-down, a recursive function with a memo keyed on the state, and bottom-up, a table filled in dependency order; the first is easier to write from the recurrence, the second is usually faster and uses less stack. Worked through: climbing stairs with steps of one or two is `f(n) = f(n-1) + f(n-2)`, and the memo turns an exponential tree into O(n) because each state is computed once. The test for whether DP applies is optimal substructure plus overlapping subproblems: if the subproblems do not repeat, it is divide and conquer, and if the optimal answer does not compose from optimal sub-answers, it is a search problem.',
      'code': '''from functools import lru_cache

# top-down: the recurrence written literally, with a memo
def climb(n):
    @lru_cache(maxsize=None)
    def f(k):
        if k <= 1:
            return 1
        return f(k - 1) + f(k - 2)
    return f(n)

# bottom-up: the same recurrence, two variables instead of a table
def climb_iter(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a

# a two-dimensional state: the edit distance between two strings
def edit_distance(a, b):
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[-1]

assert climb(10) == climb_iter(10) == 89
assert edit_distance("kitten", "sitting") == 3

# the state is the whole design: f(k) above is "ways to reach step k".
# if the subproblems do not repeat, it is divide and conquer, not DP.''',
      'lang': 'python',
     },
     {
      'name': 'Two pointers and sliding window',
      'body': 'Two pointers is the family of solutions where two indices move through the data instead of a nested loop, and it turns O(n²) into O(n) when the data has an order you can exploit. Three shapes worth knowing. Opposite ends moving inward, which needs sorted input: the pair-sum problem, a palindrome check, and the container-with-most-water shape. A slow and a fast pointer, which finds a cycle in a linked list or the middle node in one pass. And a sliding window, where a left and a right index define a range that grows and shrinks, which is the answer to "longest or shortest subarray with property P" whenever P is monotone: adding an element can only make the property more true, and removing one can only make it less. The window is the pattern most likely to be asked, and the invariant is the thing to state out loud: what the window always satisfies, and what the left index is chasing.',
      'code': '''# opposite ends: sorted input, O(n) instead of a nested loop
def two_sum_sorted(xs, target):
    i, j = 0, len(xs) - 1
    while i < j:
        total = xs[i] + xs[j]
        if total == target:
            return (i, j)
        if total < target:
            i += 1
        else:
            j -= 1
    return None

# sliding window: the longest substring without a repeated character
def longest_unique(s):
    last_seen = {}
    left = best = 0
    for right, ch in enumerate(s):
        if ch in last_seen and last_seen[ch] >= left:
            left = last_seen[ch] + 1        # the window always has unique characters
        last_seen[ch] = right
        best = max(best, right - left + 1)
    return best

# fast and slow: the middle of a linked list in one pass
class Node:
    def __init__(self, value, nxt=None):
        self.value, self.next = value, nxt

def middle(head):
    slow = fast = head
    while fast and fast.next:
        slow, fast = slow.next, fast.next.next
    return slow.value

assert two_sum_sorted([1, 2, 4, 7], 9) == (1, 3)
assert longest_unique("abcabcbb") == 3
chain = Node(1, Node(2, Node(3, Node(4))))
assert middle(chain) == 3''',
      'lang': 'python',
     },
     {
      'name': 'Union-find: connectivity with almost constant time',
      'body': 'Union-find, or disjoint set union, answers one question fast: are these two elements in the same group, and if not, merge the groups. The structure is a parent array where each element points at its representative, a `find` that follows the pointers to the root with path compression so the next call is faster, and a `union` that attaches one root to the other by rank or size so the trees stay shallow. With both optimisations the amortised cost is effectively constant, which is why it is the answer to connected components in a graph, cycle detection in an undirected graph, Kruskal\'s minimum spanning tree, and the "accounts merge" family of questions. What it cannot do is split a set or answer a path question: it knows membership, not the route, so a shortest path is still BFS.',
      'code': '''class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n
        self.components = n

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:          # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False                       # already connected: a cycle
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra                   # attach the smaller tree
        self.size[ra] += self.size[rb]
        self.components -= 1
        return True

def count_components(n, edges):
    uf = UnionFind(n)
    for a, b in edges:
        uf.union(a, b)
    return uf.components

assert count_components(5, [(0, 1), (1, 2), (3, 4)]) == 2
assert UnionFind(3).union(0, 1) is True
uf = UnionFind(3)
uf.union(0, 1)
assert uf.union(1, 0) is False                 # a cycle in an undirected graph

# what it cannot do: split a set, or tell you the path. membership, not the route.''',
      'lang': 'python',
     },
     {
      'name': 'Greedy algorithms, and how to know they are wrong',
      'body': 'A greedy algorithm takes the locally best choice and never reconsiders, and the interview skill is not writing one but knowing when it is valid. It is valid when the problem has the greedy-choice property, meaning an optimal solution exists that contains the locally best choice, plus optimal substructure. The counterexample is the fastest way to fail: coin change with denominations 1, 3 and 4 and a target of 6, where greedy takes 4 then 1 then 1 and the optimal is 3 plus 3. Two questions to ask before committing: can I construct an exchange argument, showing that swapping any solution for the greedy choice does not make it worse, and does the problem have a matroid-like structure such as intervals sorted by end time. When the answer is unclear, the safe move is to say so and use dynamic programming, which is slower and correct.',
      'code': '''def greedy_coins(coins, target):
    coins = sorted(coins, reverse=True)
    used, remaining = [], target
    for c in coins:
        while remaining >= c:
            used.append(c)
            remaining -= c
    return used if remaining == 0 else None

def optimal_coins(coins, target):
    best = [0] + [float("inf")] * target
    for amount in range(1, target + 1):
        for c in coins:
            if c <= amount:
                best[amount] = min(best[amount], best[amount - c] + 1)
    return best[target]

# greedy is wrong here: 4 + 1 + 1 uses three coins, 3 + 3 uses two
assert greedy_coins([1, 3, 4], 6) == [4, 1, 1]
assert optimal_coins([1, 3, 4], 6) == 2

# greedy is right here, and the proof is an exchange argument: sort by end time,
# take the next interval that starts after the last one ends.
def max_meetings(intervals):
    intervals = sorted(intervals, key=lambda iv: iv[1])
    count, last_end = 0, float("-inf")
    for start, end in intervals:
        if start >= last_end:
            count += 1
            last_end = end
    return count

assert max_meetings([(1, 4), (3, 5), (0, 6), (5, 7), (8, 9)]) == 3

# the habit: try to break your own greedy choice with a small counterexample first.''',
      'lang': 'python',
     },
     {
      'name': 'Bit manipulation',
      'body': "Bit operations are the fastest thing a CPU does and the source of a family of interview questions: count the set bits, find the single number in a list where every other number appears twice, generate subsets, and check whether a number is a power of two. The identities worth memorising are few. `x & (x - 1)` clears the lowest set bit, which is both a bit count and a power-of-two test. `x & -x` isolates the lowest set bit. `x ^ y` is addition without carry, so XOR of a list cancels pairs. Shifting left multiplies by two, shifting right divides, and Python's integers are arbitrary precision, so a mask is needed where a fixed-width language would overflow. The other use is the bitmask as a state: a set of up to sixty-four flags in one integer, which is how a DP over subsets is written.",
      'code': '''def count_bits(x):
    count = 0
    while x:
        x &= x - 1                 # clears the lowest set bit: one iteration per bit
        count += 1
    return count

def single_number(xs):
    result = 0
    for x in xs:
        result ^= x                # pairs cancel, the odd one out survives
    return result

def is_power_of_two(x):
    return x > 0 and (x & (x - 1)) == 0

def subsets(xs):
    out = []
    for mask in range(1 << len(xs)):
        out.append([xs[i] for i in range(len(xs)) if mask & (1 << i)])
    return out

def lowest_set_bit(x):
    return x & -x

assert count_bits(0b1011) == 3
assert single_number([4, 1, 2, 1, 2]) == 4
assert is_power_of_two(64) and not is_power_of_two(63)
assert len(subsets([1, 2, 3])) == 8
assert lowest_set_bit(0b1100) == 0b100

# the bitmask as a DP state: 2^n subsets, each an integer, is how "visited set"
# problems are written when n is small. Python has arbitrary precision, so a mask
# is only needed where a fixed-width language would overflow.''',
      'lang': 'python',
     },
     {
      'name': 'String algorithms: tries, hashing and the library',
      'body': 'Strings are arrays of characters, so everything above applies, and three tools cover the questions that do not. A trie stores a set of strings by shared prefix, so lookup and prefix search are O(length of the key) regardless of how many strings there are, which is what an autocomplete needs; the cost is memory, since each node is a dict. Rolling hashes compare substrings in O(1) after O(n) preprocessing, which is how a substring search or a duplicate-detection over long strings is done without comparing every character; the risk is a collision, so a good modulus or two independent hashes. And the standard library does the rest: `str.find`, `split`, `Counter`, and `re` for anything with structure. What an interviewer wants is not KMP from memory; it is knowing that a repeated `in` check inside a loop is O(n·m), and that a set of prefixes or a trie makes it O(n).',
      'code': '''class Trie:
    def __init__(self):
        self.root = {}

    def insert(self, word):
        node = self.root
        for ch in word:
            node = node.setdefault(ch, {})
        node["$"] = True                      # end of a word marker

    def search(self, word):
        node = self.root
        for ch in word:
            if ch not in node:
                return False
            node = node[ch]
        return "$" in node

    def starts_with(self, prefix):
        node = self.root
        for ch in prefix:
            if ch not in node:
                return False
            node = node[ch]
        return True

trie = Trie()
for w in ("cart", "car", "carbon"):
    trie.insert(w)

assert trie.search("car") and not trie.search("ca")
assert trie.starts_with("carb")

# rolling hash: compare substrings in O(1) after O(n) preprocessing
def substring_hash(s, length):
    base, mod = 257, (1 << 61) - 1
    h = [0] * (len(s) + 1)
    power = [1] * (len(s) + 1)
    for i, ch in enumerate(s):
        h[i + 1] = (h[i] * base + ord(ch)) % mod
        power[i + 1] = (power[i] * base) % mod
    def get(lo, hi):
        return (h[hi] - h[lo] * power[hi - lo]) % mod
    return get

get = substring_hash("abracadabra", 3)
assert get(0, 3) == get(7, 10)                 # "abr" twice

# and the trap: a repeated `needle in haystack` inside a loop is O(n*m);
# a trie or a set of prefixes makes it O(n).''',
      'lang': 'python',
     },
     {
      'name': 'Interview patterns and practice',
      'body': 'The patterns are a small set and the interview is mostly recognising which one applies before writing a line. Read the constraints first: n up to a few thousand suggests O(n²) is allowed, n of a hundred thousand suggests O(n log n), and n of a million suggests one pass. Then match the shape of the question: a contiguous subarray with a property is a sliding window, a pair with a condition is two pointers or a hash map, top-k is a heap, connectivity is union-find, a shortest path in an unweighted graph is BFS, a choice that repeats is DP, and a sequence of intervals is a sort plus a greedy sweep. Say the approach and its complexity out loud before coding, because a wrong approach caught in ten seconds is a better interview than a correct one written in silence. Then test the edges: empty input, one element, duplicates, negative numbers, and the maximum size.',
      'code': '''# the pattern map, as a decision function you can say out loud
def approach(problem: dict) -> str:
    n = problem["n"]
    if problem.get("contiguous") and problem.get("monotone_property"):
        return "sliding window, O(n)"
    if problem.get("sorted") and problem.get("pair_condition"):
        return "two pointers, O(n)"
    if problem.get("pair_condition") and not problem.get("sorted"):
        return "hash map of seen values, O(n) time, O(n) space"
    if problem.get("top_k") or problem.get("merge_k_sorted"):
        return "heap of size k, O(n log k)"
    if problem.get("connectivity") or problem.get("undirected_cycle"):
        return "union-find, amortised near-constant per operation"
    if problem.get("unweighted_shortest_path"):
        return "BFS with a deque, O(V+E)"
    if problem.get("non_negative_weights_shortest_path"):
        return "Dijkstra with a heap, O(E log V)"
    if problem.get("intervals") or problem.get("scheduling"):
        return "sort by end time, then a greedy sweep, O(n log n)"
    if problem.get("repeated_subproblem") and problem.get("optimal_substructure"):
        return "dynamic programming, state first, then order"
    if n <= 2_000:
        return "O(n^2) is affordable here: state it, then optimise if asked"
    return "one pass with a set or a counter, O(n)"

CASES = [
    {"n": 100_000, "contiguous": True, "monotone_property": True},
    {"n": 10_000, "pair_condition": True, "sorted": True},
    {"n": 1_000_000, "top_k": True},
    {"n": 50_000, "connectivity": True},
    {"n": 2_000},
]
for case in CASES:
    print(case, "->", approach(case))

# the habit that decides the interview: state the pattern and the complexity before
# coding, then test empty, single, duplicates, negatives, and the maximum size.''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'The nightly dedupe that ran for three hours',
      'problem': 'A nightly job compared each new signup against the existing customer list to flag duplicates. It used `if email in customers` where customers was a list of 200,000 rows. At 20,000 new signups it took a little over three hours, it held a database connection the whole time, and a migration on the same table had to wait for it every night.',
      'steps': [
       {
        'text': 'Reproduce the shape at a smaller size and time it, so the cost is a measurement rather than an opinion.',
        'code': '''import random, time
small = [str(random.randint(1, 10**6)) for _ in range(10_000)]
big   = [str(random.randint(1, 10**6)) for _ in range(20_000)]

t = time.perf_counter()
dupes = [x for x in small if x in big]        # list membership: O(n) each
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 1111.3 ms''',
       },
       {
        'text': 'Change one line: make the lookup a set, and confirm the output is identical.',
        'code': '''big_set = set(big)                            # O(n) once
t = time.perf_counter()
dupes2 = [x for x in small if x in big_set]   # O(1) each
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 2.0 ms
assert dupes == dupes2''',
       },
       {
        'text': 'Do the arithmetic for the real sizes before shipping, so the expected win is on record.',
        'code': '''# 10k x 20k took 1.1 s, so 20k x 200k is about 100x the comparisons
# roughly 110 s of pure comparison before Python overhead; the job measured 3h10m
# with the set: 20k lookups, a couple of milliseconds, and then IO''',
       },
       {
        'text': 'Fix the reason it stayed slow: the connection was opened before the loop and held for the whole run.',
        'code': '''# before: conn = connect(); for row in rows: check(row); conn.commit()
# after:  read in pages of 5,000, one short transaction per page
for page in pages(rows, 5_000):
    with conn.transaction():
        write(page)''',
       },
       {
        'text': 'Leave a test that fails if someone reintroduces the pattern.',
        'code': '''def test_no_membership_check_against_a_list():
    tree = ast.parse(Path("jobs/dedupe.py").read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare) and any(isinstance(op, ast.In) for op in node.ops):
            assert not is_name_of_a_list(node.comparators[0]), "use a set" ''',
       },
      ],
      'final': 'A set built once per run, paged transactions instead of one long one, and a test that keeps the next nested loop out of the file. The job went from hours to seconds and stopped blocking migrations.',
     },
     {
      'title': 'The leaderboard that sorted a million rows per request',
      'problem': 'A gaming dashboard showed the top 10 players by score. It loaded every row, sorted the list, sliced ten, and did it again on every page view. At a million rows it took about 300ms of CPU per request, and the endpoint was the most expensive thing in the fleet.',
      'steps': [
       {
        'text': 'Measure both approaches on the real shape of the data: a list of tuples and a key function.',
        'code': '''import heapq, random, time
rows = [(random.randint(1, 10**6), i) for i in range(1_000_000)]

t = time.perf_counter()
top = sorted(rows, key=lambda r: -r[0])[:10]
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 266.1 ms''',
       },
       {
        'text': 'Use a bounded heap: it keeps only k items, so the work stops depending on n the way it did.',
        'code': '''t = time.perf_counter()
top2 = heapq.nlargest(10, rows, key=lambda r: r[0])
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 38.1 ms
assert top == top2''',
       },
       {
        'text': 'Move the work out of the request: the top ten changes on a score write, not on a page view.',
        'code': '''# on every score update, maintain a sorted structure of size 10 in Redis
ZADD leaderboard <score> <player>
ZREVRANGE leaderboard 0 9 WITHSCORES       # O(log n + 10) per read''',
       },
       {
        'text': 'Keep a nightly check that the incremental structure agrees with a full recompute.',
        'code': 'assert redis_top10() == [{"id": r[1], "score": r[0]} for r in heapq.nlargest(10, rows)]',
       },
       {
        'text': 'Watch the number that matters after the change: p99 of the endpoint, not the CPU graph.',
        'code': '''# before: p50 310ms, p99 900ms, 12% of all CPU
# after:  p50 4ms,  p99 11ms, 0.3% of all CPU''',
       },
      ],
      'final': 'A bounded heap for the batch path, a maintained sorted set for the read path, and a nightly equality check between the two. The endpoint stopped being the most expensive thing in the fleet.',
     },
     {
      'title': 'The worker queue that got slower as it drained',
      'problem': 'A job worker pulled tasks from a Python list with pop(0). It was fast when the queue was full and visibly slower as it emptied, so the last hundred jobs took longer than the first thousand. The team assumed the database was slow and added indexes that changed nothing.',
      'steps': [
       {
        'text': 'Time the operation in isolation, because the shape of the slowdown is the clue: it is not the network.',
        'code': '''import time
from collections import deque

xs = list(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    xs.pop(0)                     # every remaining element shifts left
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 122.0 ms''',
       },
       {
        'text': 'Swap the container, not the algorithm, and confirm the work is identical.',
        'code': '''d = deque(range(100_000))
t = time.perf_counter()
for _ in range(20_000):
    d.popleft()                   # O(1), no shifting
print(round((time.perf_counter() - t) * 1000, 1), "ms")     # 0.5 ms''',
       },
       {
        'text': 'Explain the shape: with pop(0) the cost per call grows as the list shrinks, so the tail of the queue is the slow part.',
        'code': '''# 20,000 pops from a 100,000 element list: 116.8 ms
# 20,000 pops from a 20,000 element list:  13.6 ms
# each pop shifts everything after it, so the cost is n^2/2 moves in total,
# and the worker logged the whole drain as one slow request''',
       },
       {
        'text': 'Fix the boundary too: a queue that is drained by several workers should be a real queue, not a list in process memory.',
        'code': '''# in-process: deque, bounded, with a timeout on get
q = deque(maxlen=10_000)
# multi-worker: the broker owns the ordering and the ack
job = redis.brpop(["jobs"], timeout=5)''',
       },
       {
        'text': 'Add the load test that would have shown it: drain a 100k queue and watch per-item latency across the run.',
        'code': '''# per-item p99 at the start of the drain: 1.1 ms, at the end: 0.2 ms
# after deque: flat at 0.02 ms for the whole run''',
       },
      ],
      'final': 'A deque where a list was doing a queue job, a broker for the multi-worker case, and a drain test that shows latency flat instead of improving as the queue empties.',
     },
     {
      'title': 'The recursion that hit the limit on a 5,000 node chain',
      'problem': 'A dependency checker walked a graph recursively to find everything reachable from a package. It worked on every test fixture and crashed in production on a deep dependency chain with RecursionError, which the retry logic then treated as a transient failure and retried four times.',
      'steps': [
       {
        'text': 'Reproduce it with a chain deep enough to pass the default limit, and read the actual error.',
        'code': '''import sys
chain = {i: [i + 1] for i in range(5000)}
chain[5000] = []

def dfs(n):
    for m in chain[n]:
        dfs(m)

dfs(0)
# RecursionError: maximum recursion depth exceeded while calling a Python object
print(sys.getrecursionlimit())      # 1000''',
       },
       {
        'text': 'Rewrite it with an explicit stack: same traversal, no call stack to overflow.',
        'code': '''def dfs_iter(start):
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        stack.extend(chain[n])
    return seen

print(len(dfs_iter(0)))             # 5001 nodes, 0.57 ms''',
       },
       {
        'text': 'Fix the second bug the incident exposed: a RecursionError is not retryable.',
        'code': '''RETRYABLE = (TimeoutError, ConnectionError)
# before: except Exception: retry()
# after:  except RETRYABLE: retry(); except RecursionError: raise''',
       },
       {
        'text': 'Put a depth or size bound on the traversal so the next shape of graph fails loudly and early.',
        'code': '''MAX_NODES = 200_000
if len(seen) > MAX_NODES:
    raise ValueError(f"graph too large: {len(seen)} nodes")''',
       },
       {
        'text': 'Keep the fixture that broke it, because the tests all passed on shallow graphs.',
        'code': '''def test_deep_chain():
    assert len(dfs_iter(build_chain(50_000))) == 50_001''',
       },
      ],
      'final': 'An iterative traversal with a bound, a retry policy that only retries what can succeed on retry, and a deep-chain fixture in the suite.',
     },
    ],
    'mistakes': [
     {
      'title': 'Checking membership against a list inside a loop',
      'wrong': '''for email in new_signups:
    if email in existing_customers:      # existing_customers is a list
        dupes.append(email)''',
      'right': 'existing = set(existing_customers)   # build once, then O(1) per check',
      'why': 'Each `in` on a list walks it, so the loop is O(n*m), and it feels instant at 500 rows and takes hours at 200,000. Measured here: 10,000 lookups against a 20,000 item list took 1,111ms, and 2.0ms against a set, with identical output. You find it in a profile as time inside list.__contains__ rather than in your own functions, and in a job whose runtime grows faster than its input. Any loop that does membership, dedupe or grouping against a second collection is asking for a set or a dict.',
     },
     {
      'title': 'Using a list as a queue',
      'wrong': '''while tasks:
    task = tasks.pop(0)''',
      'right': '''tasks = deque(tasks)
while tasks:
    task = tasks.popleft()''',
      'why': 'pop(0) shifts every remaining element, so draining a queue is O(n^2) and it gets slower the more work you have already done. Measured: 20,000 pops from a 100,000 item list took 122ms, and the same 20,000 popleft calls on a deque took 0.5ms. You find it as a worker that keeps up at the start of a batch and lags at the end, and as a per-item latency graph that slopes. Use deque in process, and a broker queue when more than one process consumes.',
     },
     {
      'title': 'Recursing over data whose depth you do not control',
      'wrong': '''def walk(node):
    for child in node.children:
        walk(child)''',
      'right': 'an explicit stack, plus a bound on the number of nodes visited',
      'why': 'Python stops at a recursion limit of 1,000 frames by default, so a graph or tree deeper than that raises RecursionError, which your retry logic may treat as transient. It passes every fixture because fixtures are shallow. You find it as a production only crash on one customer data shape, and as a stack trace that is 1,000 frames of the same function. Rewrite with a stack, bound the traversal, and keep the deep fixture in the test suite.',
     },
     {
      'title': 'Writing binary search by hand',
      'wrong': '''while lo < hi:
    mid = (lo + hi) // 2
    if arr[mid] < target:
        lo = mid          # never moves: infinite loop''',
      'right': 'i = bisect.bisect_left(arr, target)',
      'why': 'The off-by-one is the bug: lo = mid does not shrink the range, so the loop hangs when the target is in the upper half. The library version is written in C, tested by millions of callers, and takes about 0.16 microseconds on a million items. You find the hand written one as a request that never returns and burns a core, usually only for certain inputs, which is why it survives a demo. Use bisect, and if you must write it, test every index in a small array against a linear scan.',
     },
     {
      'title': 'Reaching for a bigger machine before measuring the growth',
      'wrong': 'the endpoint is slow at 50,000 rows, so upgrade the instance',
      'right': 'run it at n, 2n and 4n, look at the ratio, and fix the structure',
      'why': 'A quadratic loop cannot be bought out of: doubling the instance buys you a constant factor and doubling the data takes it back. The doubling experiment costs ten minutes and tells you which it is: ratio 2 means linear and worth tuning, ratio 4 means quadratic and worth rewriting. You find the pattern in a graph of latency against row count that curves upward, and in a bill that grows with traffic while the query count does not.',
     },
    ],
    'interview': [
     {
      'q': 'How do you decide the approach for a problem you have not seen?',
      'a': 'Read the constraints first: n up to a few thousand allows O(n²), a hundred thousand points at O(n log n), a million at one pass. Then match the shape: contiguous subarray with a monotone property is a sliding window, pair condition is two pointers or a hash map, top-k is a heap, connectivity is union-find, unweighted shortest path is BFS, repeated subproblems are DP. State the pattern and its complexity before coding.',
     },
     {
      'q': 'Why is a queue built on a Python list O(n²)?',
      'a': 'Because pop(0) shifts every remaining element, so n operations cost n²/2 shifts. `collections.deque` gives O(1) at both ends, which is why it is the structure for a queue. The same shift makes `insert(0, x)` and `del a[0]` O(n), and slicing inside a recursive call is the same trap in memory.',
     },
     {
      'q': 'What makes a hash map lookup O(1), and when is it not?',
      'a': 'An array index from a hash plus a good load factor, so it is O(1) average. It degrades to O(n) when many keys collide, which is a real risk when an attacker chooses the keys, which is why Python randomises string hashing. And a custom key has to implement `__hash__` and `__eq__` consistently, or the map silently loses entries.',
     },
     {
      'q': 'When would you use a heap rather than sorting?',
      'a': 'When you need the top k of a large stream, or to merge k sorted lists, or a scheduler. A min-heap of size k gives O(n log k) instead of O(n log n), and it works on a stream you cannot sort because it does not fit in memory. Sorting is the right answer when you need the whole order anyway.',
     },
     {
      'q': 'How do you know a greedy algorithm is valid?',
      'a': 'By proving the greedy-choice property, usually with an exchange argument: any optimal solution can be transformed to include the locally best choice without getting worse. If I cannot argue that, I try to break it with a small counterexample, as coin change does with denominations 1, 3, 4 and a target of 6, and fall back to DP.',
     },
     {
      'q': 'BFS or DFS?',
      'a': "BFS when the answer is a shortest path in an unweighted graph, because it visits by distance. DFS for connected components, cycle detection and anything that needs to explore a branch fully or backtrack. A topological order comes from either: Kahn's algorithm with indegrees, or a DFS post-order reversed.",
     },
     {
      'q': 'Why does Dijkstra need non-negative weights?',
      'a': "Because it finalises a node's distance when it pops it from the heap, on the assumption that no later path can be shorter. A negative edge can make a later path shorter, so the assumption breaks. With negative weights you need Bellman-Ford, which relaxes every edge V-1 times.",
     },
     {
      'q': 'What is union-find good for, and what can it not do?',
      'a': "Connectivity: connected components, cycle detection in an undirected graph, Kruskal's algorithm, account merging. With path compression and union by size it is amortised near constant. It cannot split a set or tell you the path, because it knows membership, not the route.",
     },
     {
      'q': 'What is the invariant in a sliding window solution?',
      'a': 'The property the window always satisfies, and what the left index is chasing. For the longest substring without repeats, the window always contains unique characters, and the left index moves to one past the previous occurrence of the character that just repeated. Stating the invariant is what makes the code obvious rather than a set of index tricks.',
     },
     {
      'q': 'What does `x & (x - 1)` do, and why is it useful?',
      'a': 'It clears the lowest set bit, so looping until zero counts the set bits in one iteration per bit, and the test `x & (x - 1) == 0` identifies a power of two. The related identity `x & -x` isolates the lowest set bit, which is the trick behind a Fenwick tree.',
     },
     {
      'q': 'How do you search for a substring efficiently?',
      'a': 'With a rolling hash for O(1) substring comparison after O(n) preprocessing, or a trie when the set of needles is known and you want a prefix structure, or the library, which is already fast. What to avoid is a `needle in haystack` check inside a loop, which is O(n·m) and turns a linear solution quadratic.',
     },
     {
      'q': 'How do you write a DP solution without guessing?',
      'a': 'Define the state as the smallest set of values that makes the remaining problem identical to a subproblem, write the recurrence from that, then choose top-down with a memo or bottom-up in dependency order. The state is the design; the code is mechanical. If the subproblems do not repeat, it is divide and conquer, not DP.',
     },
     {
      'q': 'What do you do when you get stuck mid-interview?',
      'a': 'Say the brute force and its complexity, then look for the repeated work in it: a lookup that could be a hash map, a scan that could be a window, a re-computation that could be a memo. The interviewer is usually grading the reasoning, so narrating the search for the repeated work is worth more than a silent guess.',
     },
     {
      'q': 'How do you test an algorithm in an interview?',
      'a': 'Walk the code with the smallest non-trivial input, then the edges: empty, one element, all duplicates, negatives, and the maximum size for the constraint. Say what each case would produce before running it, because a wrong expectation is the fastest way to find the bug.',
     },
    ],
    'practice': [
     {
      'task': 'Build a hash map from scratch: buckets, a hash function, chaining, and a resize at a load factor. Then run the doubling experiment on insert and lookup, and compare with dict on the same data.',
      'good': 'A load factor that keeps average probe length flat as n grows, a resize that is O(n) and visible in the timing, and a table showing your map within a small constant of dict. A good answer explains why the worst case is still O(n).',
     },
     {
      'task': 'Take a real 1,000,000 row CSV and produce the top 20 by a numeric column, first with sorted(), then with a bounded heap, then with a maintained structure, and time all three.',
      'good': 'Three timings on the same data with the same output, a memory number for each, and a sentence on which one you would run per request and which per night. A good answer mentions what happens when the file does not fit in memory.',
     },
     {
      'task': 'Build a dependency resolver: parse a list of package requirements, detect cycles, and emit an install order. Then break it with a deep chain and fix the traversal.',
      'good': 'A topological order that is stable across runs, a clear error naming the cycle, a deep chain that does not hit RecursionError, and a test for each case. A good answer says why BFS order is not the same as a valid install order.',
     },
    ],
    'next': [
     ('Python, collections and heapq', 'https://docs.python.org/3/library/collections.html'),
     ('Python, bisect', 'https://docs.python.org/3/library/bisect.html'),
     ('Big-O cheat sheet', 'https://www.bigocheatsheet.com/'),
     ('VisuAlgo, data structure visualisations', 'https://visualgo.net/en'),
    ],
}
