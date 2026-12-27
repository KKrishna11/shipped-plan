# -*- coding: utf-8 -*-
PAGE = {
"title": "JavaScript",
"standfirst": "The language every browser runs. Learn it properly and the frameworks stop being magic; skip it and every bug looks random.",
"what": {
  "plain": "JavaScript is the programming language a web page runs in the browser. It reads the page, waits for things you do (a click, a scroll, a form submit), changes what is on screen, and talks to servers over the network. It is also the language of Node.js, which means the same syntax now runs on servers, build tools and scripts on your laptop.",
  "picture": "Picture a food delivery app. You tap 'Order'. Nothing about that tap is HTML: a JavaScript event listener fires, reads the cart out of memory, sends a POST request to the restaurant's server, shows a spinner while it waits, then replaces the spinner with a confirmation. Later, a WebSocket pushes the rider's location and the same page redraws a moving dot on a map. All of that is one file of JavaScript, running on a phone, with no page reload.",
  "aside": "If you have written Python or Java, the syntax will take an afternoon. The parts that will actually cost you weeks are asynchronous code, `this`, and the fact that types are checked while the program runs rather than before it starts."
},
"why": {
  "problem": "A web page with only HTML and CSS is a document. It cannot remember what you typed, cannot check a form before sending it, cannot update one row of a table without reloading everything. JavaScript exists to make a document into a program, inside a sandbox that is not allowed to read your files or open arbitrary windows.",
  "before": "In 1995 a form had to be validated by sending it to the server and waiting for a page to come back with an error. Netscape asked Brendan Eich for a small scripting language for the browser; he wrote the first version in ten days. It was named JavaScript for marketing reasons, has nothing to do with Java, and was standardised as ECMAScript so that every browser would behave the same way.",
  "aside": "The 2005 arrival of AJAX, pages that fetched data in the background, is the moment the language changed what a website could be. Gmail and Google Maps were the proof."
},
"concepts": [
  {"name": "Values, types and variables",
   "body": "Seven primitives: string, number, boolean, null, undefined, symbol, bigint. Everything else is an object. `const` and `let` declare variables; `const` means the binding cannot be reassigned, not that the value is frozen.",
   "code": "const name = \"Krishna\";      // string\nlet score = 0;                 // number, can change\nconst passed = score > 10;     // boolean, false\nconst nothing = null;          // on purpose\nlet notSetYet;                 // undefined\n\nconsole.log(typeof name);      // \"string\"\nconsole.log(typeof null);      // \"object\"  <- a bug from 1995, still here\n\nconst user = { name: \"Krishna\" };\nuser.name = \"K\";               // allowed: the object changes\n// user = {};                  // TypeError: the binding cannot change"},
  {"name": "Functions, scope and closures",
   "body": "A function keeps a reference to the scope where it was created, not where it is called. That is a closure. It is how counters, memoisation and every `useState` you will ever use actually work.",
   "code": "function makeCounter() {\n  let count = 0;              // lives inside this call\n  return function () {\n    count += 1;               // still reachable after makeCounter returns\n    return count;\n  };\n}\n\nconst next = makeCounter();\nconsole.log(next());          // 1\nconsole.log(next());          // 2\nconst other = makeCounter();\nconsole.log(other());         // 1, a separate closure"},
  {"name": "Objects, arrays and the methods that matter",
   "body": "Most real code is moving data through arrays. Learn `map`, `filter`, `reduce`, `find` and `sort` until you reach for them without thinking. `map` returns a new array; `forEach` does not return anything, which is the classic mix-up.",
   "code": "const orders = [\n  { id: 1, total: 480, status: \"paid\" },\n  { id: 2, total: 1200, status: \"pending\" },\n  { id: 3, total: 75, status: \"paid\" }\n];\n\nconst paid = orders.filter(o => o.status === \"paid\");\nconst ids = paid.map(o => o.id);\nconst revenue = paid.reduce((sum, o) => sum + o.total, 0);\n\nconsole.log(ids);       // [1, 3]\nconsole.log(revenue);   // 555\n\n// sort mutates, so copy first\nconst cheapest = [...orders].sort((a, b) => a.total - b.total);\nconsole.log(cheapest[0].id);   // 3"},
  {"name": "The event loop",
   "body": "JavaScript runs one thing at a time. Slow work (network, timers, file reads) is handed to the browser or to Node, and the result comes back as a callback on a queue. Microtasks (promises) run before macrotasks (timers), which is why a `.then` beats a `setTimeout(0)`.",
   "code": "console.log(\"1\");\nsetTimeout(() => console.log(\"4 timer\"), 0);\nPromise.resolve().then(() => console.log(\"3 promise\"));\nconsole.log(\"2\");\n\n// prints: 1, 2, 3 promise, 4 timer\n// because the whole file runs first, then microtasks, then timers"},
  {"name": "Promises and async/await",
   "body": "A promise is a value that will arrive later, with two outcomes. `async`/`await` is the same thing written so it reads top to bottom. Wrap awaits in try/catch, and never forget that an un-awaited promise swallows its own errors.",
   "code": "async function loadUser(id) {\n  try {\n    const res = await fetch(`/api/users/${id}`);\n    if (!res.ok) throw new Error(`HTTP ${res.status}`);\n    return await res.json();\n  } catch (err) {\n    console.error(\"user failed\", err.message);\n    return null;\n  }\n}\n\n// parallel, not sequential: both start before either is awaited\nconst [a, b] = await Promise.all([loadUser(1), loadUser(2)]);"},
  {"name": "The DOM and events",
   "body": "The browser turns HTML into a tree of nodes. You select nodes, change them, and listen for events. Event delegation, one listener on a parent instead of many on children, is the difference between a list of ten items and a list of ten thousand.",
   "code": "const list = document.querySelector(\"#orders\");\n\nlist.addEventListener(\"click\", (event) => {\n  const row = event.target.closest(\"[data-id]\");\n  if (!row) return;\n  row.classList.toggle(\"done\");\n});\n\n// adding a row later still works: the listener is on the parent\nconst row = document.createElement(\"li\");\nrow.dataset.id = \"4\";\nrow.textContent = \"Order 4\";\nlist.append(row);"},
  {"name": "this, and why it bites",
   "body": "`this` is decided at call time, not at definition time. Arrow functions do not have their own `this`, which is why they fix most of the bugs people blame on the language.",
   "code": "const counter = {\n  count: 0,\n  startBroken() {\n    setTimeout(function () {\n      this.count++;          // this is the timer, not the object\n    }, 0);\n  },\n  startWorking() {\n    setTimeout(() => {\n      this.count++;          // arrow keeps the outer this\n    }, 0);\n  }\n};"},
  {"name": "Modules and the browser's storage",
   "body": "`import`/`export` keeps code in files instead of one giant script. `localStorage` holds strings across reloads, `sessionStorage` dies with the tab, and IndexedDB is the one for real amounts of data. Everything in them is readable by any script on your page, so never store a token you would not paste in a chat.",
   "code": "// cart.js\nexport function addItem(cart, item) {\n  return [...cart, item];\n}\n\n// app.js\nimport { addItem } from \"./cart.js\";\n\nlet cart = JSON.parse(localStorage.getItem(\"cart\") || \"[]\");\ncart = addItem(cart, { id: 7, qty: 1 });\nlocalStorage.setItem(\"cart\", JSON.stringify(cart));"}
],
"worked": [
  {"title": "A search box that waits for you to stop typing",
   "problem": "A search input that fires a request on every keystroke floods the server and returns answers out of order. Debounce it and cancel the request that lost.",
   "steps": [
     {"text": "Start with the naive version so you can see the bug. Every key press fires a fetch, and a slow early request can land after a fast later one, so the box shows results for a word you already deleted.",
      "code": "input.addEventListener(\"input\", async (e) => {\n  const res = await fetch(`/api/search?q=${e.target.value}`);\n  render(await res.json());      // last response wins, which is wrong\n});"},
     {"text": "Add a debounce: run the search 300ms after typing stops. Keep the timer id so each keystroke cancels the previous one.",
      "code": "let timer;\ninput.addEventListener(\"input\", (e) => {\n  clearTimeout(timer);\n  const q = e.target.value;\n  timer = setTimeout(() => search(q), 300);\n});"},
     {"text": "Cancel the in-flight request when a new one starts. AbortController is the supported way; the old promise rejects with an AbortError you can ignore.",
      "code": "let controller;\nasync function search(q) {\n  controller?.abort();\n  controller = new AbortController();\n  try {\n    const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`, {\n      signal: controller.signal\n    });\n    render(await res.json());\n  } catch (err) {\n    if (err.name !== \"AbortError\") showError(err);\n  }\n}"},
     {"text": "Show something while it waits, and an honest empty state. A search that returns nothing should say so rather than leave the last results on screen.",
      "code": "async function search(q) {\n  if (!q.trim()) return render([]);\n  showSpinner();\n  // ...fetch as above...\n  finally { hideSpinner(); }\n}"}
   ],
   "final": "The finished version is about twenty lines: debounce, abort, encode, handle empty. It is also the shape of every search box in every product you will work on."},
  {"title": "Fetching a list, then the details of each item",
   "problem": "You need an order and its customer. Done one after the other it takes two round trips; done wrong it makes a request per row.",
   "steps": [
     {"text": "Sequential is the easy mistake. Each await waits for the previous one, so the page takes the sum of both latencies.",
      "code": "const order = await getOrder(42);       // 300ms\nconst customer = await getCustomer(order.customerId);  // 300ms"},
     {"text": "When the second request needs the first, run them in parallel where you can and sequence only where you must.",
      "code": "const [order, settings] = await Promise.all([\n  getOrder(42),\n  getSettings()\n]);\nconst customer = await getCustomer(order.customerId);"},
     {"text": "For a list, fetch the ids in one request instead of N. That is the difference between 1 request and 200.",
      "code": "const orders = await getOrders();\nconst ids = [...new Set(orders.map(o => o.customerId))];\nconst customers = await getCustomers(ids.join(\",\"));\nconst byId = new Map(customers.map(c => [c.id, c]));\nconst rows = orders.map(o => ({ ...o, customer: byId.get(o.customerId) }));"},
     {"text": "Guard the empty case and the partial failure, because a batch endpoint that fails for one id should not blank the page.",
      "code": "const customers = await getCustomers(ids.join(\",\")).catch(() => []);\n// a missing customer renders as \"Unknown\", not as a crash"}
   ],
   "final": "One request instead of two hundred, a Map for the join, and a fallback when the second call fails. This pattern is most of what 'frontend performance' means in practice."},
  {"title": "A form that tells the truth before and after submit",
   "problem": "A form that only validates on the server makes people wait to learn they forgot the @ sign. A form that only validates in the browser lets bad data through.",
   "steps": [
     {"text": "Validate on the client for speed, with the same rules the server will apply. Keep them in one function so they cannot drift.",
      "code": "function validate(values) {\n  const errors = {};\n  if (!values.email.includes(\"@\")) errors.email = \"Needs an @\";\n  if (values.password.length < 8) errors.password = \"At least 8 characters\";\n  return errors;\n}"},
     {"text": "Show errors next to the field, on blur rather than on every keystroke, so the form is not shouting while someone is still typing.",
      "code": "field.addEventListener(\"blur\", () => {\n  const errors = validate(readForm());\n  showError(field.name, errors[field.name]);\n});"},
     {"text": "On submit, disable the button, send once, and handle the server rejecting it anyway, because the server is the authority.",
      "code": "form.addEventListener(\"submit\", async (e) => {\n  e.preventDefault();\n  const errors = validate(readForm());\n  if (Object.keys(errors).length) return showErrors(errors);\n  button.disabled = true;\n  try {\n    const res = await fetch(\"/api/signup\", { method: \"POST\", body: new FormData(form) });\n    if (res.status === 422) return showErrors((await res.json()).errors);\n    showSuccess();\n  } finally {\n    button.disabled = false;\n  }\n});"}
   ],
   "final": "Client validation for speed, server validation for truth, and a submit button that cannot be double-clicked into two accounts."}
],
"mistakes": [
  {"title": "Using == instead of ===",
   "wrong": "if (id == 0) { ... }   // true for \"0\", false for null? no: true for \"\" too",
   "right": "if (id === 0) { ... }",
   "why": "`==` converts types before comparing, so \"0\" == 0 and \"\" == 0 are both true. `===` compares value and type. The only accepted use of `==` is `x == null`, which catches both null and undefined. You find it when a filter works for every id except 0: a value read from a URL or `localStorage` is the string \"0\", which passes `== 0`. Turn on eslint's `eqeqeq` rule and it fails in review instead of in support."},
  {"title": "Mutating state you did not mean to",
   "wrong": "const sorted = items.sort(byPrice);   // also reorders items",
   "right": "const sorted = [...items].sort(byPrice);",
   "why": "`sort` and `reverse` change the array in place. If that array came from React state or a shared module, every other screen changes with it, and the bug appears somewhere else entirely. You find it when screen B changes after you touched screen A. In development, `Object.freeze(items)` before the call makes the in-place write throw with the line number."},
  {"title": "Awaiting inside a forEach",
   "wrong": "items.forEach(async (i) => { await save(i); });\nconsole.log(\"done\");   // runs before anything is saved",
   "right": "for (const i of items) { await save(i); }\n// or: await Promise.all(items.map(save));",
   "why": "`forEach` ignores the promise its callback returns, so the loop finishes immediately. Use `for...of` for one at a time, `Promise.all` with `map` for all at once. You find it when the success message appears while the network tab is still full of pending requests, or when the last record of a batch is missing from the database."},
  {"title": "Trusting a value that came from outside",
   "wrong": "el.innerHTML = `<b>${comment.text}</b>`;   // runs whatever the commenter typed",
   "right": "el.textContent = comment.text;   // or a sanitiser for real HTML",
   "why": "`innerHTML` parses and executes. A comment containing `<img src=x onerror=...>` runs code in every reader's browser. Use `textContent` for text and a sanitiser only where formatting is genuinely required. You find it by typing `<img src=x onerror=alert(1)>` into every input in staging, and by a Content-Security-Policy in report-only mode, which logs the blocked script instead of running it."}
],
"interview": [
  {"q": "What is a closure, and give a case where you used one on purpose.",
   "a": "A function that keeps access to the scope it was created in, even after that outer function returned. Deliberate uses: a counter with private state, a debounce that remembers its timer id, a function factory that pre-fills config, and every React hook, which is a closure over the render's values."},
  {"q": "Explain the event loop in the time it takes to explain it to a junior.",
   "a": "One call stack runs your code. Anything slow is handed to the host (timers, network). When it finishes, its callback is queued. The stack empties, then the microtask queue drains (promises), then one macrotask (a timer, an event) runs. Repeat. That is why promise callbacks run before setTimeout(0)."},
  {"q": "Difference between let, const and var?",
   "a": "`var` is function-scoped and hoisted as undefined, so it leaks out of blocks and is readable before its line. `let` is block-scoped and hoisted but unusable before declaration. `const` is the same as `let` but cannot be reassigned; the object it points at can still change. Default to const, use let when you must reassign, never use var in new code."},
  {"q": "What does `this` refer to in a normal function versus an arrow function?",
   "a": "In a normal function, `this` is set by how it is called: the object before the dot, the global object (or undefined in strict mode) for a bare call, or whatever `call`/`apply`/`bind` passes. An arrow function has no `this` of its own; it captures the surrounding one, which is why it is the right choice inside callbacks."},
  {"q": "How does prototypal inheritance work, in one paragraph?",
   "a": "Every object has a hidden link to another object, its prototype. Reading a property that is not on the object walks up that chain until it is found or the chain ends at null. Classes are syntax over this: a class method lives on the prototype, which is why instances share one copy of it rather than each holding their own."},
  {"q": "Promise.all versus Promise.allSettled versus Promise.race?",
   "a": "`all` resolves when every promise resolves and rejects on the first failure, losing the results of the others. `allSettled` always resolves, with a per-promise status and value or reason, which is what you want for a dashboard where one panel may fail. `race` settles with the first promise to settle, used for timeouts."},
  {"q": "What is event delegation and when would you not use it?",
   "a": "Attaching one listener to a common ancestor and using `event.target.closest()` to find the element that matters. It survives elements added later and costs one listener instead of hundreds. Skip it when the elements need different behaviour with complex logic, or when the event does not bubble, such as focus and blur without capture."},
  {"q": "Why does `[10, 9, 1].sort()` return [1, 10, 9]?",
   "a": "The default comparator converts items to strings and compares them lexicographically, so '10' comes before '9'. Always pass a comparator: `(a, b) => a - b` for numbers. This is also why sorting objects by a numeric field silently misbehaves when you forget it."},
  {"q": "What is the difference between `null` and `undefined`, and does it matter in practice?",
   "a": "`undefined` means a value was never assigned; `null` is an assignment that says 'nothing, deliberately'. In practice it matters at boundaries: APIs return null for absent fields, and JavaScript returns undefined for missing properties. `x == null` is the one idiomatic loose comparison because it catches both."},
  {"q": "How would you make a slow function not block the UI?",
   "a": "Move it off the main thread: a Web Worker for real computation, or break it into chunks with `setTimeout`/`requestIdleCallback` if it is a loop. The main thread also blocks during layout and paint, so heavy DOM work needs the same treatment: build in a fragment, then insert once."}
],
"practice": [
  {"task": "Write a debounce function from scratch, with a `cancel` method, and use it to search as the user types.",
   "good": "A function that takes a callback and a delay, returns a wrapper that clears the previous timer and sets a new one, and exposes `.cancel()` to clear it. A good answer also handles the arguments and `this` of the last call, and explains why the first keystroke should not wait for the delay."},
  {"task": "Given an array of orders, produce a summary by status with the count and total for each, without mutating the input.",
   "good": "One `reduce` into an object keyed by status, or a `Map` if you want stable order, adding count and total per status. A good answer avoids `sort` on the input, explains why `reduce` beats a loop here, and handles an unknown status appearing later without a crash."},
  {"task": "Build a small table that loads from an API, shows a loading state, an empty state, an error state with a retry, and never shows stale rows after a failed refresh.",
   "good": "Four explicit states rather than one boolean, a retry that re-runs the same request, and the previous data cleared or marked stale on failure. A good answer explains what the user sees in each state and why an empty state is not an error."}
],
"next": [
  ("MDN, JavaScript guide", "https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide"),
  ("javascript.info, the modern tutorial", "https://javascript.info/"),
  ("You Don't Know JS Yet, free to read", "https://github.com/getify/You-Dont-Know-JS"),
  ("web.dev, learn performance", "https://web.dev/learn/performance")
]
}
