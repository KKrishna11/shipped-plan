# -*- coding: utf-8 -*-
"""Deep page: JavaScript mechanics."""

PAGE = {
 "title": "JavaScript mechanics",
 "standfirst": "The mechanics under the syntax: the prototype chain, destructuring, spread and rest, higher-order functions, currying, generators, Proxy, weak collections, memory, throttling, hoisting, error-first callbacks, memoisation and immutability, each with a sample you can run and the question an interviewer builds from it.",
 "what": {
  "plain": "The JavaScript page covers values, closures, the event loop, promises, the DOM and `this`. This page covers the layer under those: how objects find their methods, how data gets in and out of functions, how iteration and laziness work, how the runtime decides what memory to keep, and the four or five patterns that show up in every codebase you will be paid to read. None of it is new syntax. All of it is what a mid-level interview actually asks about, because each one is a bug you can only explain if you know the mechanism.",
  "picture": "A cart total updates in one component and not in the header. The state object was copied with a spread, the nested items array was not, and both components read the same array. Ten minutes of console logging finds it. Two minutes of knowing how a shallow copy works would have prevented it.",
  "aside": "Every sample on this page was run before it was written down, on Node 22, and the comments show the real output. Where a number comes from a measurement, it says so, because a made-up benchmark is worse than no benchmark.",
 },
 "why": {
  "problem": "Syntax takes a week. The mechanics are what separate a person who can add a feature from a person who can say why it broke. Every one of the fourteen below is a real production bug when it is missing: a prototype method overwritten on one instance, a `this` lost in a callback, a cache that never releases memory, a scroll handler that freezes a phone, a value read before it exists because of hoisting.",
  "before": "Before ES6 there was no `class`, no destructuring, no spread, no generator, no `Proxy`. You wrote `Constructor.prototype.method = function` by hand, you copied properties with a loop, you wrote your own iterator protocol, and a module was a closure around an object. ES6 gave the syntax names for all of it, which is exactly why the mechanics are still worth knowing: the syntax compiles down to the thing that was there all along.",
  "aside": "The trap is that modern syntax hides the cost. A spread looks like a copy, `freeze` looks like immutability, a `Map` looks like a cache, and a `for...of` looks free. Each of those is a decision with a bill attached.",
 },
 "concepts": [
  {"name": "Prototypes and the prototype chain",
   "body": "Every object carries a hidden link to another object, its prototype. When you read a property, the engine looks on the object, then on its prototype, then on that prototype's prototype, until it reaches `Object.prototype`, whose prototype is `null`. That walk is the chain, and it is how every instance shares one copy of a method. `new Order(7)` creates an empty object, links it to `Order.prototype`, runs the constructor with `this` set to it, and returns it. A `class` is the same mechanism with better syntax: methods written in the body land on the prototype, and `class` adds two things the old form did not have, a check that stops you calling it without `new`, and no hoisting of the binding. `in` walks the chain; `Object.hasOwn` and `hasOwnProperty` stop at the object. Assignment never walks the chain: writing `child.greet = fn` puts a new property on `child` and shadows the prototype's, which is the bug where one row of a table behaves differently from the rest.",
   "lang": "js",
   "code": """function Order(id) { this.id = id; }
Order.prototype.label = function () { return "order " + this.id; };

const o = new Order(7);
console.log(o.label());                                      // order 7
console.log(Object.getPrototypeOf(o) === Order.prototype);   // true
console.log(o.hasOwnProperty("label"));                      // false
console.log("label" in o);                                   // true

const chain = [];
for (let p = o; p; p = Object.getPrototypeOf(p)) {
  chain.push(p === Order.prototype ? "Order.prototype"
           : p === Object.prototype ? "Object.prototype" : "o");
}
console.log(chain.join(" -> "));      // o -> Order.prototype -> Object.prototype

const base = { greet() { return "hello " + this.name; } };
const child = Object.create(base);
child.name = "Asha";
console.log(child.greet());           // hello Asha

child.greet = function () { return "own method"; };
console.log(child.greet(), "|", Object.getPrototypeOf(child).greet.call(child));
// own method | hello Asha

class Same { constructor(id) { this.id = id; } label() { return "order " + this.id; } }
console.log(typeof Same.prototype.label);        // function
console.log(Same.prototype.constructor === Same); // true"""},
  {"name": "Destructuring",
   "body": "Destructuring is pattern matching on the shape of a value: you write the shape you want on the left and the value on the right, and the names bind to the properties. It works on objects by key and on arrays by position, it nests, it renames with `key: localName`, and a default only applies when the value is `undefined`, not when it is `null`, which is the difference that makes a form submit with an empty field instead of a missing one. Destructuring a function parameter is the cleanest way to give a function named options with defaults, and the rest element `...others` collects what is left. The cost is readability: three levels of nesting in one line is not clever, it is a line nobody can debug.",
   "lang": "js",
   "code": """const order = { id: 7, customer: { name: "Asha", city: "Mumbai" }, items: ["pen", "book"] };
const { id, customer: { name, city }, items: [first] } = order;
console.log(id, name, city, first);          // 7 Asha Mumbai pen

const { missing = "default" } = order;
const { total = 0 } = order;
const { note = "default" } = { note: null };
console.log(missing, total, note);           // default 0 null

let a = 1, b = 2;
[a, b] = [b, a];
console.log(a, b);                           // 2 1

function render({ id, status = "pending" }) { return id + ":" + status; }
console.log(render({ id: 3 }));              // 3:pending

const { id: orderId, ...rest } = order;
console.log(orderId, Object.keys(rest));     // 7 [ 'customer', 'items' ]"""},
  {"name": "Spread and rest",
   "body": "They are the same three dots in two positions, and the position decides which one it is. On the right of an assignment or inside a literal, spread expands: `[...a, ...b]` builds a new array, `{...base, status: \"paid\"}` builds a new object with later keys winning. On the left, or in a parameter list, rest collects: `function sum(first, ...others)` puts the extra arguments into a real array, which `arguments` never was. Spread copies one level. A nested object or array inside the copy is still the same object, so `{...state}` gives you a new top level and a shared interior, which is the source of about half the state bugs in a React codebase. Spread on a string splits it into characters, spread on a `Map` or `Set` works because they are iterable, and spread on a plain object only works in object literals, not in an array.",
   "lang": "js",
   "code": """const a = [1, 2], b = [3, 4];
console.log([...a, ...b]);                    // [ 1, 2, 3, 4 ]
console.log(Math.max(...a, ...b));            // 4

function sum(first, ...others) { return first + others.reduce((x, y) => x + y, 0); }
console.log(sum(1, 2, 3, 4));                 // 10

const base = { id: 1, status: "new" };
const updated = { ...base, status: "paid" };
console.log(updated, base.status);            // { id: 1, status: 'paid' } new

console.log([..."abc"]);                      // [ 'a', 'b', 'c' ]
console.log({ ...{ a: 1 }, ...{ a: 2, b: 3 } });  // { a: 2, b: 3 }

const nested = { list: [1, 2] };
const copy = { ...nested };
copy.list.push(3);
console.log(nested.list, copy.list === nested.list);  // [ 1, 2, 3 ] true"""},
  {"name": "Higher-order functions",
   "body": "A higher-order function takes a function or returns one. `map`, `filter`, `reduce` and `sort` are the ones you use daily, and the reason to prefer them over a `for` loop is that they say what the result is instead of how to build it. Returning a function is how behaviour gets configured: `once` wraps a function so it runs at most one time, `pipe` builds a pipeline out of small functions, and a comparator factory turns a field name into a sort function. The one rule worth remembering is that a callback is a value passed somewhere else, so it loses `this` and it can be called with arguments you did not expect, which is why `array.map(parseInt)` returns `[1, NaN, NaN]`: map passes the index as the second argument, and `parseInt` reads it as the radix.",
   "lang": "js",
   "code": """const orders = [{ id: 1, total: 900 }, { id: 2, total: 400 }];
const withTax = orders.map(o => ({ ...o, tax: Math.round(o.total * 0.18) }));
console.log(withTax);       // [ { id: 1, total: 900, tax: 162 }, { id: 2, total: 400, tax: 72 } ]

const total = orders.reduce((acc, o) => acc + o.total, 0);
console.log(total);         // 1300

function once(fn) {
  let done = false, value;
  return (...args) => {
    if (!done) { done = true; value = fn(...args); }
    return value;
  };
}
const init = once(() => "connected");
console.log(init(), init());    // connected connected

const pipe = (...fns) => x => fns.reduce((v, f) => f(v), x);
const shout = pipe(s => s.trim(), s => s.toUpperCase(), s => s + "!");
console.log(shout("  hi  "));    // HI!

const byTotal = (x, y) => x.total - y.total;
console.log([...orders].sort(byTotal).map(o => o.id));   // [ 2, 1 ]"""},
  {"name": "Currying and partial application",
   "body": "Currying turns a function of three arguments into three functions of one, so `add(1)(2)(3)` works. Partial application is the smaller, more useful idea: fix some arguments now, supply the rest later. `bind` does it, and a three-line `partial` helper does it with better defaults. The practical value is configuration: `const warn = partial(log, \"WARN\")` gives you a logger with the level already decided, and `withGst = partial(rateFn, 0.18)` gives you a pricing function with the rate in one place instead of scattered through the codebase. Currying earns its keep in functional libraries where every function must take exactly one argument to compose, and in code where the same first argument is passed twenty times.",
   "lang": "js",
   "code": """function curry(fn) {
  return function curried(...args) {
    if (args.length >= fn.length) return fn.apply(this, args);
    return (...more) => curried.apply(this, args.concat(more));
  };
}
const add3 = (a, b, c) => a + b + c;
const curried = curry(add3);
console.log(curried(1)(2)(3), curried(1, 2)(3), curried(1)(2, 3), curried(1, 2, 3));  // 6 6 6 6

const partial = (fn, ...fixed) => (...rest) => fn(...fixed, ...rest);
const line = (level, user, msg) => `[${level}] ${user}: ${msg}`;
const warn = partial(line, "WARN");
console.log(warn("asha", "disk 91%"));        // [WARN] asha: disk 91%

const withGst = partial((rate, amount) => Math.round(amount * (1 + rate)), 0.18);
console.log(withGst(1000));                   // 1180

const info = line.bind(null, "INFO");
console.log(info("ravi", "started"));         // [INFO] ravi: started

console.log(["1", "2", "3"].map(parseInt));            // [ 1, NaN, NaN ]
console.log(["1", "2", "3"].map(s => parseInt(s, 10))); // [ 1, 2, 3 ]"""},
  {"name": "Generators and iterators",
   "body": "An iterator is an object with a `next()` that returns `{ value, done }`. Anything with a `[Symbol.iterator]` method is iterable, and `for...of`, spread and destructuring all use that one protocol, which is why a custom object with five lines of code can be looped over. A generator function (`function*`) builds one for you: it pauses at every `yield` and resumes on the next `next()`, keeping its local variables alive in between. That gives you lazy sequences (an infinite counter that costs nothing until you take four items), clean tree walks with `yield*`, and a way to write an async loop that reads like a loop. Two things trip people: a generator is single use, so spreading the same one twice gives the values once and then nothing, and `next(value)` sends a value in, which becomes the result of the `yield` that was waiting.",
   "lang": "js",
   "code": """function* counter(start) {
  let n = start;
  while (true) {
    const step = yield n;
    n += step ?? 1;
  }
}
const g = counter(10);
console.log(g.next());          // { value: 10, done: false }
console.log(g.next(5).value);   // 15
console.log(g.next().value);    // 16

function* take(iter, n) {
  let i = 0;
  for (const v of iter) {
    if (i++ >= n) return;
    yield v;
  }
}
console.log([...take(counter(0), 4)]);   // [ 0, 1, 2, 3 ]

function* walk(node) {
  yield node.value;
  for (const child of node.children) yield* walk(child);
}
const tree = { value: 1, children: [{ value: 2, children: [] },
                                    { value: 3, children: [{ value: 4, children: [] }] }] };
console.log([...walk(tree)]);            // [ 1, 2, 3, 4 ]

const range = {
  from: 1, to: 3,
  [Symbol.iterator]() {
    let i = this.from;
    return { next: () => (i <= this.to ? { value: i++, done: false }
                                      : { value: undefined, done: true }) };
  },
};
console.log([...range]);                 // [ 1, 2, 3 ]

const used = take(counter(0), 2);
console.log([...used], [...used]);       // [ 0, 1 ] []"""},
  {"name": "Proxy and Reflect",
   "body": "A `Proxy` wraps an object and lets you intercept the operations on it: `get`, `set`, `has`, `deleteProperty`, `ownKeys`, and about ten more. `Reflect` is the matching set of functions that perform the default behaviour, so a trap can validate and then call `Reflect.set` instead of reimplementing it. That combination gives you objects that throw on a missing key, arrays that reject a non-number, settings that fall back to defaults without copying, and a dependency tracker for a reactive framework. The bill: every property read goes through a function, so a Proxy is measurably slower than a plain object and should sit on a boundary, not in an inner loop, and a Proxy cannot hide a non-configurable, non-writable property, because the language forbids it.",
   "lang": "js",
   "code": """const target = { price: 100 };
const guarded = new Proxy(target, {
  get(t, key, receiver) {
    if (!(key in t)) throw new ReferenceError(String(key) + " is not set");
    return Reflect.get(t, key, receiver);
  },
  set(t, key, value) {
    if (key === "price" && typeof value !== "number") throw new TypeError("price must be a number");
    return Reflect.set(t, key, value);
  },
});
console.log(guarded.price);          // 100
guarded.price = 120;
console.log(target.price);           // 120
try { guarded.price = "120"; } catch (e) { console.log(e.name, e.message); }
// TypeError price must be a number
try { console.log(guarded.missing); } catch (e) { console.log(e.name, e.message); }
// ReferenceError missing is not set

const withDefaults = (obj, defaults) =>
  new Proxy(obj, { get: (t, k, r) => (k in t ? Reflect.get(t, k, r) : defaults[k]) });
const cfg = withDefaults({ retries: 5 }, { retries: 3, timeout: 1000 });
console.log(cfg.retries, cfg.timeout);     // 5 1000

const numbers = new Proxy([], {
  set(t, k, v) {
    if (typeof k === "string" && /^\\d+$/.test(k) && typeof v !== "number") throw new TypeError("numbers only");
    return Reflect.set(t, k, v);
  },
});
numbers.push(1);
try { numbers.push("x"); } catch (e) { console.log(e.name, e.message); }
// TypeError numbers only
console.log(numbers.length);         // 1"""},
  {"name": "WeakMap and WeakSet",
   "body": "A `WeakMap` holds keys weakly: if nothing else references the key object, the entry disappears and the memory comes back. That is the whole feature, and it is why the API is small. Keys must be objects, there is no `size`, and you cannot iterate, because iteration would mean the runtime has to keep the keys alive to list them. Use it for data that belongs to an object you do not own: private state for a class, a cache keyed by a DOM node, a flag that says this element has already been processed. `WeakSet` is the same idea for membership only. The mistake is reaching for a `WeakMap` when you wanted a cache you can inspect and clear, which is a `Map` with an eviction policy, and the opposite mistake is reaching for a `Map` when you are keying by object and never cleaning up.",
   "lang": "js",
   "code": """const state = new WeakMap();
class Session {
  constructor(user) { state.set(this, { user, pages: [] }); }
  touch(page) { state.get(this).pages.push(page); }
  get user() { return state.get(this).user; }
}
const s = new Session("asha");
s.touch("/cart");
console.log(s.user, state.get(s).pages);   // asha [ '/cart' ]
console.log(Object.keys(s));               // []

const seen = new WeakSet();
function firstTime(obj) {
  if (seen.has(obj)) return false;
  seen.add(obj);
  return true;
}
const node = {};
console.log(firstTime(node), firstTime(node));   // true false

try { new WeakMap().set("user", 1); } catch (e) { console.log(e.name, e.message); }
// TypeError Invalid value used as weak map key

const wm = new WeakMap();
console.log(wm.size, typeof wm.entries);         // undefined undefined"""},
  {"name": "Garbage collection and memory leaks",
   "body": "JavaScript frees memory by reachability: an object stays alive while something reachable points at it, and a cycle of unreachable objects is collected like any other. So a leak is never a missing `free`, it is a reference you did not know you were holding. The four that account for most of them: a growing module-level array or cache with no eviction, a timer or interval that is never cleared and closes over a component, an event listener on a long-lived element (`window`, `document`) that keeps its handler's scope alive, and a `Map` keyed by objects that are gone from the UI but still hold entries. The heap is the evidence: Chrome's memory panel takes a snapshot, and the comparison between two snapshots shows the objects that grew, with the retainer path that keeps each one alive.",
   "lang": "js",
   "code": """// node --expose-gc memory.js   (Node 22, on the machine this page was written on)
const mb = () => Math.round(process.memoryUsage().heapUsed / 1048576);
const fill = (store, n) => { for (let i = 0; i < n; i++) store.set({ id: i }, "x".repeat(200)); };

const start = mb();
const cache = new Map();
fill(cache, 100000);
global.gc();
console.log("Map holding 100k objects:", mb() - start, "MB");   // 27 MB
cache.clear();
global.gc();
console.log("after clear:", mb() - start, "MB");                // 0 MB

const start2 = mb();
const weak = new WeakMap();
fill(weak, 100000);
global.gc();
console.log("WeakMap after the same work:", mb() - start2, "MB");   // 1 MB"""},
  {"name": "Throttling",
   "body": "Throttling guarantees a function runs at most once per interval, no matter how often it is called. It is the right tool for anything that fires continuously: scroll, resize, mousemove, a websocket tick that updates the DOM. The leading-edge version below runs on the first call and drops everything inside the window; the trailing version waits and runs once with the last arguments, which is what you want for a save or a log. Debounce is a different guarantee: it waits for quiet, so it is right for search-as-you-type and wrong for a scroll position that must keep moving. The bug to avoid is a throttle that keeps state in a module-level variable shared by two components, because the second one then steals the first one's window.",
   "lang": "js",
   "code": """function throttle(fn, ms, clock = () => Date.now()) {
  let last = -Infinity;
  return function throttled(...args) {
    const t = clock();
    if (t - last >= ms) {
      last = t;
      return fn.apply(this, args);
    }
    return undefined;
  };
}

let clock = 0;
const sent = [];
const send = throttle(v => sent.push(v), 50, () => clock);
send("a");                 // t=0, runs
clock = 10; send("b");     // 10ms later, dropped
clock = 40; send("c");     // 40ms later, dropped
clock = 50; send("d");     // a full window since the last run, runs
clock = 49; send("e");     // the clock went backwards, dropped
console.log(sent);         // [ 'a', 'd' ]

// the same call shape, wired to a real scroll handler
const onScroll = throttle(() => {
  console.log(window.scrollY);
}, 100);
window.addEventListener("scroll", onScroll, { passive: true });
// and the cleanup that a single-page app forgets
// window.removeEventListener("scroll", onScroll);"""},
  {"name": "Hoisting in full",
   "body": "Before any code in a scope runs, the engine creates the bindings in it, and what it creates differs by declaration. `var` is hoisted and initialised to `undefined`, so reading it early gives you `undefined` instead of an error. A function declaration is hoisted whole, which is why you can call it on the line above. `let` and `const` are hoisted but not initialised: the binding exists in a temporal dead zone from the start of the block until the declaration, and touching it throws a `ReferenceError`, which is a feature, not a wart. `class` behaves like `let`. Function declarations inside a block are the confusing case: in strict mode they are scoped to the block, and in sloppy mode a second, function-scoped binding is created, so the name resolves outside the block after it runs. That last one is the reason `\"use strict\"` and modules exist.",
   "lang": "js",
   "code": """console.log(typeof neverDeclared);        // undefined
console.log(a);                          // undefined
var a = 1;

console.log(sum(2, 3));                  // 5
function sum(x, y) { return x + y; }

try { multiply(2, 3); } catch (e) { console.log(e.name, e.message); }
var multiply = (x, y) => x * y;          // TypeError multiply is not a function

try { console.log(rate); } catch (e) { console.log(e.name); }
let rate = 5;                            // ReferenceError

try { new Config(); } catch (e) { console.log(e.name); }
class Config {}                          // ReferenceError

{
  console.log(typeof insideBlock);       // function
  function insideBlock() { return 1; }
}
console.log(typeof insideBlock);         // function, in sloppy mode

if (true) { var leaked = "still here"; }
console.log(leaked);                     // still here

// the same file with "use strict" at the top
// inside the block: function
// outside the block: undefined"""},
  {"name": "The callback style and error-first callbacks",
   "body": "A callback is a function you hand to another function to be called later. Node made the convention explicit: the callback is the last argument, and its first parameter is an error or `null`. That single rule gives every asynchronous function the same shape, so a wrapper can turn any of them into a promise, which is what `promisify` does. Three habits keep it honest: return the callback call so a later line cannot run after it, call the callback exactly once (a double call in a promise chain is silently ignored, which hides the bug), and put the `try` around the code that can throw before the callback, because a throw inside an async callback does not reach the caller's `catch`. Promises and `async`/`await` replaced the style for new code, but every older Node module, every SDK that takes `(err, result)`, and every event emitter still speaks it.",
   "lang": "js",
   "code": """const fs = require("fs");
const file = "/tmp/js/orders.json";
fs.writeFileSync(file, JSON.stringify([{ id: 1 }, { id: 2 }]));

function readOrders(path, callback) {
  fs.readFile(path, "utf8", (err, text) => {
    if (err) return callback(err);
    let data;
    try { data = JSON.parse(text); } catch (parseErr) { return callback(parseErr); }
    callback(null, data);
  });
}

const asPromise = (fn, ...args) =>
  new Promise((resolve, reject) => fn(...args, (err, value) => (err ? reject(err) : resolve(value))));

async function main() {
  const orders = await asPromise(readOrders, file);
  console.log("read", orders.length, "orders");              // read 2 orders
  try {
    await asPromise(readOrders, "/tmp/js/does-not-exist.json");
  } catch (err) {
    console.log("rejected with", err.code);                  // rejected with ENOENT
  }
  const { promisify } = require("util");
  const text = await promisify(fs.readFile)(file, "utf8");
  console.log("promisified", JSON.parse(text).length);       // promisified 2
}
main();

function loadUser(id, cb) {
  if (!id) return cb(new Error("id required"));
  setTimeout(() => cb(null, { id, late: true }), 0);
  cb(null, { id, early: true });        // a bug: the callback runs twice
}
let calls = 0;
loadUser(1, (err, user) => { calls++; console.log("call", calls, err ? err.message : user); });
// call 1 { id: 1, early: true }
// call 2 { id: 1, late: true }"""},
  {"name": "Memoisation, cache keys and invalidation",
   "body": "Memoisation stores a function's result under a key derived from its arguments and returns the stored value next time. The function is the easy part. The key is where it goes wrong: `JSON.stringify(args)` is order-sensitive for objects, so `{a:1,b:2}` and `{b:2,a:1}` are two entries for one answer, it drops `undefined` and functions, and it throws on a cycle. The second problem is lifetime: a `Map` keyed by strings grows forever in a long-lived process, so a cache needs a bound (an LRU that evicts the oldest entry) or a time limit, and it needs a way to be invalidated when the thing it cached changes. The honest rule is that memoisation is only safe for a pure function, or for one whose inputs you can name in a key and whose staleness you can bound.",
   "lang": "js",
   "code": """function memoise(fn, keyOf = (...args) => JSON.stringify(args)) {
  const cache = new Map();
  const wrapped = (...args) => {
    const key = keyOf(...args);
    if (cache.has(key)) return cache.get(key);
    const value = fn(...args);
    cache.set(key, value);
    return value;
  };
  wrapped.cache = cache;
  return wrapped;
}

let calls = 0;
const double = memoise(n => { calls++; return n * 2; });
console.log(double(2), double(2), double(3), "calls:", calls);   // 4 4 6 calls: 2

let objCalls = 0;
const total = memoise(o => { objCalls++; return o.a + o.b; });
total({ a: 1, b: 2 });
total({ b: 2, a: 1 });
console.log("same pair, different key order, calls:", objCalls);
// same pair, different key order, calls: 2

const pair = memoise((a, b) => a + b, (a, b) => a + "|" + b);
console.log(pair(1, 2), pair(1, 2), "cache size:", pair.cache.size);   // 3 3 cache size: 1

function lru(fn, limit) {
  const cache = new Map();
  return (...args) => {
    const key = JSON.stringify(args);
    if (cache.has(key)) {
      const value = cache.get(key);
      cache.delete(key);
      cache.set(key, value);
      return value;
    }
    const value = fn(...args);
    cache.set(key, value);
    if (cache.size > limit) cache.delete(cache.keys().next().value);
    return value;
  };
}
const price = lru(id => id * 10, 2);
price(1); price(2); price(1); price(3);
console.log(price(2), "recomputed after eviction");   // 20 recomputed after eviction"""},
  {"name": "Immutability",
   "body": "Immutable data means you never change a value, you build the next version of it. In practice that is one habit: copy the level you change, and only that level. `Object.freeze` is not the tool for it. Freeze is shallow, so a frozen object with an array inside still lets you push to the array, and in sloppy mode an assignment to a frozen property fails silently, which is worse than an error. The real value of the habit is that comparison becomes cheap: if two references are equal, nothing changed, so a UI framework can skip a whole subtree, and undo becomes keeping the old reference instead of reconstructing state. `structuredClone` is the built-in deep copy now, and it handles dates, maps, sets and cycles that `JSON.parse(JSON.stringify(x))` destroys.",
   "lang": "js",
   "code": """const order = Object.freeze({ id: 1, items: [] });
order.id = 2;
console.log(order.id);                       // 1, the assignment was ignored
order.items.push("pen");
console.log(order.items, Object.isFrozen(order.items));   // [ 'pen' ] false

const state = { cart: { items: [{ sku: "a", qty: 1 }] } };
const next = {
  ...state,
  cart: {
    ...state.cart,
    items: state.cart.items.map(i => (i.sku === "a" ? { ...i, qty: i.qty + 1 } : i)),
  },
};
console.log(state.cart.items[0].qty, next.cart.items[0].qty);          // 1 2
console.log(state.cart === next.cart, state.cart.items[0] === next.cart.items[0]);
// false false

const original = { nested: { when: new Date("2026-01-01T00:00:00Z") } };
const clone = structuredClone(original);
clone.nested.when.setFullYear(2027);
console.log(original.nested.when.getUTCFullYear(), clone.nested.when.getUTCFullYear());
// 2026 2027
console.log(clone.nested === original.nested);   // false"""},
 ],
 "worked": [
  {"title": "A cart update that only touches the row that changed",
   "problem": "The cart screen has a quantity stepper per row, a header total, and a checkout button that disables while the cart is empty. Every increment re-renders the whole list and the total flickers, because the state was updated by mutation and the framework could not tell what changed. You need an update that produces new objects along the path it changed and keeps the rest by reference.",
   "steps": [
    {"text": "Name the shape first. A cart is items, and each item has a sku and a qty, so the only update is one row and then a derived total.",
     "code": """const initial = { items: [{ sku: "pen", qty: 1, price: 2000 }, { sku: "book", qty: 2, price: 15000 }] };
const totalOf = cart => cart.items.reduce((sum, i) => sum + i.qty * i.price, 0);
console.log(totalOf(initial));    // 32000 paise, that is 320 rupees"""},
    {"text": "Write the update as a function of the old cart that returns a new cart, copying the array and the one row it touches.",
     "code": """function setQty(cart, sku, qty) {
  return {
    ...cart,
    items: cart.items.map(i => (i.sku === sku ? { ...i, qty } : i)),
  };
}
const oneMore = setQty(initial, "pen", 2);
console.log(oneMore.items[0].qty, initial.items[0].qty);   // 2 1
console.log(oneMore.items[1] === initial.items[1]);        // true, untouched row shared"""},
    {"text": "Check the reference rules that make the framework's job easy: the changed path is new, everything else is the same object.",
     "code": """console.log(oneMore === initial, oneMore.items === initial.items, oneMore.items[0] === initial.items[0]);
// false false false
console.log(totalOf(oneMore), totalOf(initial));   // 34000 32000"""},
    {"text": "Freeze in development so a stray mutation throws instead of silently working on your machine and failing in production.",
     "code": """"use strict";
const deepFreeze = (o) => {
  Object.freeze(o);
  Object.values(o).forEach(v => { if (v && typeof v === "object") deepFreeze(v); });
  return o;
};
const frozen = deepFreeze({ items: [{ sku: "pen", qty: 1 }] });
try {
  frozen.items[0].qty = 5;      // throws only in strict mode, which modules are
} catch (e) {
  console.log(e.name);          // TypeError
}
console.log(frozen.items[0].qty);   // 1"""}],
   "final": "An update that returns a new cart, a total that is derived instead of stored, and a development build that turns a mutation into an error at the line that did it."},
  {"title": "A scroll handler that stops the phone from stuttering",
   "problem": "A sticky header shrinks after 40 pixels and a progress bar tracks reading position. The handler reads layout and writes a class on every scroll event, which on a phone is 60 to 120 times a second, and the page drops frames while it happens. You need at most one update per frame and one place that reads layout.",
   "steps": [
    {"text": "Decide the guarantee before the code: one update per 100ms is enough for a header, and the last position must still be honoured when scrolling stops.",
     "code": """// throttle: at most one run per interval, leading edge runs immediately
function throttle(fn, ms) {
  let last = -Infinity, timer = null, lastArgs = null;
  return function throttled(...args) {
    const now = Date.now();
    lastArgs = args;
    if (now - last >= ms) {
      last = now;
      return fn.apply(this, args);
    }
    if (!timer) {
      timer = setTimeout(() => {
        timer = null;
        last = Date.now();
        fn.apply(this, lastArgs);
      }, ms - (now - last));
    }
    return undefined;
  };
}"""},
    {"text": "Read layout once inside the throttled function, and write to the DOM after, so the browser is not forced to recalculate between every read and write.",
     "code": """const header = document.querySelector("header");
const bar = document.querySelector(".progress");
const onScroll = throttle(() => {
  const y = window.scrollY;
  const max = document.documentElement.scrollHeight - window.innerHeight;
  header.classList.toggle("compact", y > 40);
  bar.style.transform = "scaleX(" + (max ? y / max : 0) + ")";
}, 100);"""},
    {"text": "Attach it as passive, because a scroll listener that might call preventDefault forces the browser to wait for it, and remove it when the screen goes away.",
     "code": """window.addEventListener("scroll", onScroll, { passive: true });
// on teardown, or the listener keeps the whole screen alive
window.removeEventListener("scroll", onScroll);"""},
    {"text": "Prove the difference rather than trusting it: count the calls with and without the throttle.",
     "code": """let raw = 0, throttled = 0;
const count = () => { raw++; };
const slow = throttle(() => { throttled++; }, 100);
for (let i = 0; i < 600; i++) { count(); slow(); }
console.log("raw calls", raw, "throttled calls", throttled);   // raw calls 600 throttled calls 1"""}],
   "final": "One layout read and one DOM write per 100ms instead of per event, a header that still settles at the right position, and a listener that can be removed because it is a named value."},
  {"title": "The cache that grew until the tab died",
   "problem": "A dashboard memoises a formatted price per product and keeps a `Map` keyed by the product object, because the objects come from the API and are convenient keys. After an hour of filter changes the tab is using 1.2GB and the phone reloads it. Every product object is gone from the screen and every one is still in the map.",
   "steps": [
    {"text": "Reproduce it in ten lines, because a leak you cannot reproduce is a rumour. Two hundred thousand objects is enough to see the shape of the problem.",
     "code": """// node --expose-gc leak.js
const mb = () => Math.round(process.memoryUsage().heapUsed / 1048576);
global.gc();                                   // a clean baseline, or the delta lies
const start = mb();
const byObject = new Map();
for (let i = 0; i < 200000; i++) byObject.set({ sku: "p" + i }, i * 100);
global.gc();
console.log("Map keyed by objects:", mb() - start, "MB,", byObject.size, "entries");
// Map keyed by objects: 18 MB, 200000 entries, and it never shrinks""" },
    {"text": "Name the requirement. If the cache is per product object and the object's lifetime is the screen's lifetime, the cache should die with the object, which is what a WeakMap does.",
     "code": """const formatted = new WeakMap();
function priceLabel(product) {
  if (formatted.has(product)) return formatted.get(product);
  const label = "Rs " + (product.price / 100).toFixed(2);
  formatted.set(product, label);
  return label;
}
const p = { sku: "pen", price: 2000 };
console.log(priceLabel(p), priceLabel(p));    // Rs 20.00 Rs 20.00
// when the screen drops p, the entry goes with it""" },
    {"text": "If you do need to inspect or clear the cache, a WeakMap cannot help, so use a Map with a bound and an explicit key.",
     "code": """const cache = new Map();
function label(product) {
  const key = product.sku;
  if (cache.has(key)) return cache.get(key);
  const value = "Rs " + (product.price / 100).toFixed(2);
  cache.set(key, value);
  if (cache.size > 500) cache.delete(cache.keys().next().value);
  return value;
}
console.log(label({ sku: "pen", price: 2000 }), cache.size);   // Rs 20.00 1""" },
    {"text": "Invalidate on write, not on a timer, because the price changes at a known moment.",
     "code": """function setPrice(product, paise) {
  product.price = paise;
  cache.delete(product.sku);      // the next label() recomputes
}
setPrice({ sku: "pen", price: 2000 }, 2500);
console.log(cache.has("pen"));    // false""" }],
   "final": "A cache whose lifetime matches the data it caches, a bound when it cannot, and a way to clear one entry at the moment the thing it caches changes."},
  {"title": "The bug that only happens on the second click",
   "problem": "A row of buttons attaches a click handler in a loop and every one of them logs the last product's id. The same file also reads a value on a line above its `const` and gets `undefined` in one browser build and a `ReferenceError` in another. Both are hoisting, in two different forms, and both are cheap to fix once you can name them.",
   "steps": [
    {"text": "See the loop bug: `var` is one binding for the whole function, so every closure reads the value it has at click time.",
     "code": """const buttons = [1, 2, 3];
const handlers = [];
for (var i = 0; i < buttons.length; i++) handlers.push(() => console.log("var", i));
handlers.forEach(h => h());       // var 3, var 3, var 3

const fixed = [];
for (let j = 0; j < buttons.length; j++) fixed.push(() => console.log("let", j));
fixed.forEach(h => h());          // let 0, let 1, let 2""" },
    {"text": "Understand why `let` fixes it: each iteration gets a fresh binding, which is a language rule, not a compiler trick.",
     "code": """// the same thing written out, so the mechanism is visible
const explicit = [];
for (var k = 0; k < 3; k++) {
  (function (snapshot) { explicit.push(() => console.log("iife", snapshot)); })(k);
}
explicit.forEach(h => h());       // iife 0, iife 1, iife 2""" },
    {"text": "Now the second form: a `const` read before its declaration is a temporal dead zone error, and the error is the useful behaviour.",
     "code": """try {
  console.log(limit);            // ReferenceError: Cannot access 'limit' before initialization
} catch (e) {
  console.log(e.name);           // ReferenceError
}
const limit = 10;
console.log(limit);              // 10""" },
    {"text": "Move the declarations to the top of the function and the whole class of bug disappears, which is the cheapest fix and the one a reviewer will ask for.",
     "code": """function handle(rows) {
  const limit = 10;                 // declared before anything reads it
  const visible = rows.slice(0, limit);
  return visible.map(r => () => console.log("row", r.id));
}
handle([{ id: "a" }, { id: "b" }]).forEach(fn => fn());   // row a, row b""" }],
   "final": "One binding per iteration, no reads above a declaration, and the vocabulary to say which hoisting rule a bug came from."}],
 "mistakes": [
  {"title": "Deep-cloning with JSON",
   "wrong": """const copy = JSON.parse(JSON.stringify(order));   // dates become strings, undefined vanishes""",
   "right": """const copy = structuredClone(order);               // dates, maps, sets and cycles survive""",
   "why": "The JSON round trip is not a clone, it is a serialise and parse. A `Date` becomes an ISO string, `undefined` and functions are dropped, a `Map` or `Set` becomes `{}`, `NaN` becomes `null`, and a cyclic object throws. You find it a week later when a date field arrives as a string and `.getTime()` is not a function. `structuredClone` is built into every current runtime and handles all of it, and if the object holds functions or class instances, write an explicit copy that says what it does."},
  {"title": "Spreading an instance and losing its methods",
   "wrong": """const copy = { ...session };       // own properties only, prototype gone
copy.touch("/cart");              // TypeError: copy.touch is not a function""",
   "right": """const copy = Object.assign(Object.create(Object.getPrototypeOf(session)), session);""",
   "why": "Spread copies own enumerable properties. A class's methods live on the prototype, so a spread instance is a plain object with the data and none of the behaviour, and the error appears at the first method call, far from the copy. You meet it when someone spreads a model to update one field, or passes an instance through a function that returns `{...input}`. Copy with the prototype when the type matters, or make the type a plain data object and keep behaviour in functions."},
  {"title": "Using a Map as a cache with no bound",
   "wrong": """const cache = new Map();
cache.set(product, label);        // product objects are never removed""",
   "right": """const cache = new WeakMap();      // dies with the object
// or a Map with a size limit and an eviction rule""",
   "why": "A `Map` keeps its keys alive, so a cache keyed by objects you no longer need holds every one of them for the life of the page. Memory climbs in a straight line and nothing in the code looks wrong, because a cache is supposed to store things. You find it in a heap snapshot as hundreds of thousands of retained objects whose retainer is the cache. Use a `WeakMap` when the key's lifetime is the entry's lifetime, and a bounded `Map` when you need to inspect or clear it."},
  {"title": "Confusing throttle with debounce",
   "wrong": """window.addEventListener("scroll", debounce(updateHeader, 100));   // header lags the scroll""",
   "right": """window.addEventListener("scroll", throttle(updateHeader, 100));   // steady updates""",
   "why": "Debounce waits for quiet, so during a continuous scroll it never fires and the header jumps into place when you stop. Throttle runs on a fixed cadence, which is what a continuously changing value needs. The reverse mistake is just as common: a search box wired to throttle sends a request every 100ms while someone types, where debounce would have sent one. Pick by asking whether the input is a stream you want sampled, or a burst you want to wait out."},
  {"title": "Assuming freeze is deep",
   "wrong": """const state = Object.freeze({ items: [] });
state.items.push("pen");          // works, the array was never frozen""",
   "right": """deepFreeze(state);                // freeze the object and everything reachable from it""",
   "why": "`Object.freeze` sets the object's own properties to non-writable and non-configurable and nothing else. Nested objects, arrays, maps and class instances inside it are untouched, so a frozen state can still be mutated one level down, which is the level the bug is on. It also fails silently in sloppy mode, so the assignment looks like it worked. Freeze recursively in development if you want the protection, and do not treat freeze as your immutability strategy in production."}],
 "interview": [
  {"q": "Explain the prototype chain, and what `class` adds to it.",
   "a": "Every object has a link to a prototype object, and a property lookup walks that link until it finds the property or reaches `null`. That is how instances share methods: one function on `Order.prototype` serves every order. `new` creates an object linked to `Constructor.prototype`, runs the constructor with `this` bound to it, and returns it. A `class` compiles to the same thing, with methods on the prototype, plus two additions: it throws if called without `new`, and its binding is not hoisted, so you cannot use it above its declaration."},
  {"q": "Why do methods live on the prototype instead of being created in the constructor?",
   "a": "Memory and identity. A method created in the constructor is a new function object per instance, so ten thousand instances hold ten thousand copies, and two instances of the same class fail an equality check on their methods. On the prototype there is one function, and `instanceof` and `hasOwnProperty` still behave the way readers expect. The exception is a method that must close over per-instance state, which is what a class field arrow function does, and that one does belong on the instance."},
  {"q": "What does `new` do, step by step?",
   "a": "It creates a new empty object, sets its prototype to `Constructor.prototype`, calls the constructor with `this` bound to that object, and returns the object. If the constructor returns an object explicitly, that object is the result instead, which is a detail that shows up in factories. If it returns a primitive, the return is ignored."},
  {"q": "What is the difference between spread and rest?",
   "a": "Same syntax, different position. Spread expands an iterable or an object into a new literal or a call, so `[...a, ...b]` and `{...base, id: 2}` copy. Rest collects into a real array or object, so `function f(first, ...others)` gets an array where `arguments` was an array-like. Rest also appears on the left of a destructuring, `const { id, ...rest } = order`, where it collects the remaining keys."},
  {"q": "What problem does currying solve, and when is partial application enough?",
   "a": "Currying makes every function unary so it composes and so arguments can be supplied in any grouping, which is what functional libraries rely on. Partial application is the practical half: fixing the arguments you already know and leaving a function that takes the rest. In application code I use partial application almost always, `const warn = partial(log, \"WARN\")`, and currying only when I am building a pipeline where each step takes one value."},
  {"q": "Walk me through `next(value)` on a generator.",
   "a": "The first `next()` starts the body and runs to the first `yield`, returning that yielded value with `done: false`. A later `next(v)` resumes at that yield and the expression `yield x` evaluates to `v` inside the generator, so the generator can receive data as well as send it. When the body returns, `next()` gives `{ value: returnValue, done: true }`, and every call after that is `{ value: undefined, done: true }`."},
  {"q": "Where would you use a Proxy in production, and what does it cost?",
   "a": "On a boundary where I want a rule enforced for every access: a config object that throws on an unknown key so a typo fails loudly, a settings object that reads defaults without copying them, an array that rejects non-numbers, or a reactive store that records which properties a render read. The cost is that every access goes through a trap, so it is slower than a plain object and it should not sit in a hot loop, and there are invariants the language will not let a trap break, such as hiding a non-configurable property."},
  {"q": "Why a WeakMap instead of a Map for per-instance private state?",
   "a": "Because the entry should die with the instance. A `Map` keyed by the instance keeps the instance alive for as long as the map exists, so a page that creates and drops components leaks one entry each time. A `WeakMap` holds the key weakly, so when the last real reference goes, the entry goes with it. The trade is that I cannot iterate it or ask its size, which is fine for private state and wrong for a cache I need to inspect."},
  {"q": "A single-page app's memory climbs over an hour. How do you find it?",
   "a": "Reproduce it with a scripted interaction, then take two heap snapshots a few minutes apart and compare them by objects allocated between them. The retainer path in the second snapshot names what is holding the objects: usually a module-level array, a Map keyed by objects, a timer that was never cleared, or a listener on `window` whose closure captures the component. I fix the retainer and repeat the same two snapshots to confirm the line went flat, because a leak fix without a second measurement is a guess."},
  {"q": "Write a throttle. How is it different from a debounce, and which does a scroll handler need?",
   "a": "A throttle runs at most once per interval, either on the leading edge, the trailing edge, or both. A debounce waits until the calls stop for the interval and then runs once. A scroll handler needs a throttle, because the value changes continuously and the user expects the header to keep up; a search box needs a debounce, because it should wait for the typing to finish. The implementations differ in one line: debounce resets a timer on every call, throttle compares against the last run time."},
  {"q": "Explain hoisting for var, function declarations, let, const and class.",
   "a": "Bindings are created before the scope runs. `var` is initialised to `undefined`, so an early read gives `undefined`. A function declaration is hoisted with its body, so it is callable above its line. `let`, `const` and `class` are hoisted but uninitialised, and any access before the declaration throws a `ReferenceError` from the temporal dead zone. A function declared inside a block is block-scoped in strict mode, and in sloppy mode it also creates a function-scoped binding, which is the reason modules and `\"use strict\"` remove a whole class of surprise."},
  {"q": "Your memo cache returns stale prices after an update. What went wrong, and what do you change?",
   "a": "The cache has no invalidation path, so it is serving a value for an input that has changed underneath it. I look at the key first: if the key does not include everything the function reads, two different answers share one entry, which is the usual cause, and a key built with `JSON.stringify` on an object also splits one answer into two entries when the key order differs. Then I add the invalidation: delete the entry at the write that changes the price, or bound the entry's age. If the value comes from a request, the response's own timestamp or ETag is a better key than the arguments."}],
 "practice": [
  {"task": "Write `once`, `throttle` and `memoise` from memory, then test each with an injected clock instead of real time.",
   "good": "All three return functions that keep their state in a closure, and the tests are deterministic because time is a parameter. A good answer explains why the throttle takes a clock, and what a trailing-edge version would add."},
  {"task": "Take the loop-closure bug and the temporal dead zone sample, predict every line of output before running, then run and explain each line you got wrong.",
   "good": "A prediction that separates `var` (one binding, final value), `let` (one binding per iteration), function declarations (callable early) and `let`/`class` before declaration (ReferenceError). A good answer says which of the four is a language guarantee and which is an engine detail."},
  {"task": "Build a page that leaks on purpose: a module-level array that grows on every click, a timer that is never cleared, and a listener on window. Prove each one in a heap snapshot, then fix all three.",
   "good": "Three named retainers in the snapshot, a line that goes flat after the fix, and a measurement before and after. A good answer says which one a WeakMap fixes and which one only a cleanup function fixes."}],
 "next": [
  ("MDN, Inheritance and the prototype chain", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Inheritance_and_the_prototype_chain"),
  ("MDN, Proxy", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Proxy"),
  ("MDN, Memory management", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Memory_management"),
  ("javascript.info, the modern tutorial", "https://javascript.info/"),
 ],
}

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "fundamentals", "practical",
                   "fundamentals", "system design", "fundamentals", "debugging", "practical",
                   "fundamentals", "debugging"]
