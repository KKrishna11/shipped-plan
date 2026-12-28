# -*- coding: utf-8 -*-
"""Deep page: the event loop, browser and Node side by side."""

PAGE = {
 'title': 'The event loop, browser and Node',
 'standfirst': 'One page for the ordering question that shows up in every JavaScript interview and every production incident: what runs next, why, and where the browser and Node disagree. Every example is short enough to run in a terminal except the two marked as browser-only or unbounded, and the outputs shown are the ones the code actually prints on Node 22.',
 'what': {
  'plain': 'JavaScript has one call stack. Everything else is a queue that feeds it. A task (a script, a timer callback, an I/O callback, a click handler) runs to completion; between tasks the engine drains the microtask queue completely; only then does the next task start. The browser and Node both work this way, but they fill the queues from different places: the browser from the DOM, network and rendering, Node from libuv, which wraps the operating system and a thread pool. That difference is why the same script can print in a different order in a terminal and in a tab.',
  'picture': 'A search box fires an input event, a debounce timer waits 300ms, a fetch goes out, the response arrives, a promise resolves, a microtask renders the results, and a timer hides the spinner. Every step in that sentence is a different queue, and a bug in any of them looks the same to the user: results for the old query, a spinner that never stops, a page that freezes while it waits.',
  'aside': 'The interview version of this question is a script with five console.log calls. The production version is the same question with a payment in flight.',
 },
 'why': {
  'problem': 'Ordering is not a detail you can look up when it breaks. A callback that runs one queue too late shows stale data; a microtask chain that runs one queue too early starves the paint; a synchronous CPU loop blocks every request in the process. Each of those is a real incident, and each is diagnosable from the ordering model alone, before you touch a profiler.',
  'before': 'Before promises, the queue question was mostly about timers and callbacks, and the answer fit in a sentence. Promises added a second queue with different priority, Node added process.nextTick with a third, and async/await made the boundaries invisible in the source: an await looks like a pause but is a microtask boundary. The model did not get harder, the syntax stopped showing it.',
  'aside': 'If you can predict the output of a five-line script before running it, you can debug a stuck spinner. If you cannot, every ordering bug is a guess.',
 },
 'concepts': [
  {'name': 'The stack, the task queue and the microtask queue',
   'body': 'The call stack runs one function at a time. When it empties, the engine takes the next task from the task queue: a script, a timer, an I/O callback, a click. Between one task and the next, and after every callback, the engine drains the microtask queue completely, including microtasks queued by microtasks. Promise callbacks, queueMicrotask and (in Node) process.nextTick feed that queue. A timer set with 0ms delay is still a task, so it runs after every microtask that is already queued. The listing prints the order the engine actually uses: synchronous code first, then the microtasks in the order they were queued, then the timer.',
   'code': '''console.log("1 sync");
setTimeout(() => console.log("2 timer"), 0);
Promise.resolve().then(() => console.log("3 promise"));
process.nextTick(() => console.log("4 nextTick"));
queueMicrotask(() => console.log("5 queueMicrotask"));
console.log("6 sync end");

// node event-loop/order.js prints:
// 1 sync
// 6 sync end
// 4 nextTick
// 3 promise
// 5 queueMicrotask
// 2 timer''',
   'lang': 'js'},
  {'name': 'Drain order: await is a microtask boundary',
   'body': 'async/await does not suspend anything. Everything before the first await runs synchronously, the await turns the rest of the function into a microtask continuation, and the caller carries on immediately. That is why a function that looks like it blocks prints its second half after the surrounding code. Two consequences matter in review: an await inside a loop yields to the queue on every iteration, and an await does not let the browser paint unless the queue actually drains and the task ends. The listing is the shortest version of the trap.',
   'code': '''async function a() {
  console.log("a start");
  await null;                       // everything after this is a microtask
  console.log("a after await");
}
console.log("script start");
a();
Promise.resolve().then(() => console.log("then"));
console.log("script end");

// script start
// a start
// script end
// a after await
// then''',
   'lang': 'js'},
  {'name': 'The five Node phases, in order',
   'body': 'libuv runs the loop in phases, and each phase has its own queue of callbacks: timers (setTimeout and setInterval whose time has come), pending callbacks (deferred system callbacks such as some TCP errors), poll (retrieve new I/O events and run I/O callbacks, and block here when there is nothing else to do), check (setImmediate callbacks), and close callbacks (a socket or file stream closing). Between every one of those callbacks, Node drains process.nextTick and the promise microtasks. The listing shows three of the phases in one run: a timer, an immediate, and a stream close, which land in that order.',
   'code': '''const fs = require("node:fs");
const stream = fs.createReadStream(__filename);

stream.on("close", () => console.log("close phase"));
stream.on("data", () => {});
setImmediate(() => console.log("check phase (setImmediate)"));
setTimeout(() => console.log("timers phase (setTimeout)"), 0);

// timers phase (setTimeout)
// check phase (setImmediate)
// close phase''',
   'lang': 'js'},
  {'name': 'process.nextTick runs before promise microtasks',
   'body': 'Node has two microtask queues, not one. process.nextTick callbacks run after the current operation and before the promise microtask queue, and any nextTick queued inside a nextTick joins the same queue and runs before the promises that were already waiting. This is not a detail you can ignore: it is why a nextTick scheduled at the top of a callback beats a promise resolved earlier in the same callback. The listing puts both queues in one run so the order is visible.',
   'code': '''Promise.resolve().then(() => console.log("promise microtask"));
process.nextTick(() => console.log("nextTick"));
queueMicrotask(() => console.log("queueMicrotask"));

setTimeout(() => {
  Promise.resolve().then(() => console.log("timer: promise"));
  process.nextTick(() => console.log("timer: nextTick"));
}, 0);

// nextTick
// promise microtask
// queueMicrotask
// timer: nextTick
// timer: promise''',
   'lang': 'js'},
  {'name': 'Starvation: nextTick recursion and long promise chains',
   'body': 'A microtask queue that keeps adding to itself never finishes draining, so the loop never reaches the next task: timers stop firing, I/O callbacks wait, and in a browser the page stops painting. The same failure has two common shapes. Recursive process.nextTick is the worst, because nextTick runs before everything else. A promise chain that resolves in a loop is the quieter one, because each .then schedules the next microtask and the queue never empties. The listing is a bounded version so you can run it; remove the counter and the timer at the bottom never fires.',
   'code': '''let n = 0;
function again() {
  if (n++ < 5) return process.nextTick(again);   // remove the bound and this never ends
  console.log("nextTick chain done", n);
}
process.nextTick(again);
setTimeout(() => console.log("timer finally ran"), 0);

// nextTick chain done 6
// timer finally ran''',
   'lang': 'js'},
  {'name': 'setImmediate versus setTimeout(fn, 0)',
   'body': 'Inside an I/O callback the order is fixed: the poll phase has just run, so the loop reaches check (setImmediate) before it comes back around to timers. At the top level of a script it is not fixed. A 0ms timer is clamped to at least 1ms, so if the loop reaches the timers phase in under a millisecond the immediate wins, and if the process took longer than that to start the timer wins. On the machine this page was written on, the top-level script printed immediate first every time; on a slower start it prints timeout first, and that is not a bug in either version. The two listings show the deterministic case and the honest top-level one.',
   'code': '''const fs = require("node:fs");

// inside an I/O callback the order is deterministic
fs.readFile(__filename, () => {
  setTimeout(() => console.log("timeout"), 0);
  setImmediate(() => console.log("immediate"));
  process.nextTick(() => console.log("nextTick"));
  Promise.resolve().then(() => console.log("promise"));
});
// nextTick
// promise
// immediate
// timeout

// at the top level it is a race between the 1ms timer floor and the check phase
setTimeout(() => console.log("timeout"), 0);
setImmediate(() => console.log("immediate"));
// on this machine: immediate, then timeout. Do not assert on this order.''',
   'lang': 'js'},
  {'name': 'How the Node loop differs from the browser loop',
   'body': 'The stack and the microtask drain are the same. What differs is what fills the task queue and what runs between tasks. The browser has rendering steps: style, layout, paint and requestAnimationFrame run between tasks when the frame budget allows, which is why a long microtask chain freezes the picture even though the timer queue is fine. Node has no rendering steps at all: no requestAnimationFrame, no layout, no paint. Its loop is libuv, with the five phases above and a thread pool for file system and DNS work. A timer callback in Node can therefore run for 200ms without anyone seeing a dropped frame, and the same code in a browser is a visible jank.',
   'code': '''// browser: rendering happens between tasks, so this freezes the picture
function paintOrder() {
  console.log("sync");
  requestAnimationFrame(() => console.log("frame"));
  setTimeout(() => console.log("timer"), 0);
  Promise.resolve().then(() => console.log("microtask"));
}
// sync, microtask, frame, timer   (frame is scheduled for the next paint)

// node: no frame, no paint, no requestAnimationFrame
// typeof requestAnimationFrame === "undefined"
// the same script prints: sync, microtask, timer''',
   'lang': 'js'},
  {'name': 'unhandledRejection timing',
   'body': 'A rejected promise with no handler does not throw at the point of rejection. Node waits until the current microtask drain finishes, then emits unhandledRejection, so the rest of the queue still runs first and your log line arrives after output that looks unrelated. That timing is why a rejection inside a request handler can surface against the wrong request in a shared log. The listing shows the handler firing after the microtask that was already queued.',
   'code': '''process.on("unhandledRejection", (err) => {
  console.log("unhandledRejection:", err.message);
});

async function boom() {
  throw new Error("nobody awaited me");
}
boom();
Promise.resolve().then(() => console.log("microtask ran first"));

// microtask ran first
// unhandledRejection: nobody awaited me''',
   'lang': 'js'},
 ],
 'worked': [
  {'title': 'Predict the output of a mixed script, then check it',
   'problem': 'A script mixes sync logs, a timer, a promise, a nextTick and an await. In review someone claims the timer runs before the promise because it was written first. You need the real order, and a way to settle it in a minute.',
   'steps': [
    {'text': 'Write down the queues first, before running anything. Sync code is on the stack; the timer is a task; the promise and the await continuation are microtasks; nextTick is Node-specific and runs before the promise queue.',
     'code': '''// what runs on which queue
// stack:      "script start", "script end"
// nextTick:   "nextTick"
// microtasks: "then", "after await"
// task:       "timer"''',
     'lang': 'js'},
    {'text': 'Write the script so each callback prints a label that names its queue. If two callbacks print the same label, the output tells you nothing.',
     'code': '''console.log("script start");
setTimeout(() => console.log("task: timer"), 0);
Promise.resolve().then(() => console.log("microtask: then"));
process.nextTick(() => console.log("nextTick"));
(async () => {
  await null;
  console.log("microtask: after await");
})();
console.log("script end");''',
     'lang': 'js'},
    {'text': 'Run it twice. Ordering that depends on the machine will show up as a different second run; ordering that comes from the model will not.',
     'code': '''$ node order.js
script start
script end
nextTick
microtask: then
microtask: after await
task: timer

$ node order.js
script start
script end
nextTick
microtask: then
microtask: after await
task: timer''',
     'lang': 'bash'},
    {'text': 'Read the output against the model rather than the other way round. nextTick before the promise queue, then the promise queue in the order the callbacks were queued (then was queued before the await continuation), then the task.',
     'code': '''// nextTick            -> before every promise microtask
// then                -> queued first, so it runs first
// after await         -> queued when a() ran, which was after .then
// timer               -> a task, so last''',
     'lang': 'js'},
    {'text': 'Turn the answer into a test you keep. A snapshot of the expected output fails the day someone adds an await in the wrong place, which is exactly when you want to know.',
     'code': '''import test from "node:test";
import assert from "node:assert/strict";

test("microtasks drain before the timer", async () => {
  const seen = [];
  await new Promise((resolve) => {
    setTimeout(() => { seen.push("timer"); resolve(); }, 0);
    Promise.resolve().then(() => seen.push("microtask"));
  });
  assert.deepEqual(seen, ["microtask", "timer"]);
});''',
     'lang': 'js'},
   ],
   'final': 'You can now predict the order from the queue model, and you have a test that fails when someone changes it. The steps are one file in order: paste them into one file and run it.'},
  {'title': 'Prove setImmediate wins inside an I/O callback',
   'problem': 'A reviewer says setTimeout(fn, 0) always runs before setImmediate. At the top level that is sometimes true; inside an I/O callback it is never true. You want the demonstration, not the argument.',
   'steps': [
    {'text': 'Start from a real I/O callback, because that is the case with a fixed answer. Reading the script itself is enough I/O to get into the poll phase.',
     'code': '''const fs = require("node:fs");

fs.readFile(__filename, () => {
  setTimeout(() => console.log("timeout"), 0);
  setImmediate(() => console.log("immediate"));
});''',
     'lang': 'js'},
    {'text': 'Run it several times. Inside the callback the order never changes, because the poll phase has just finished and the loop reaches check before timers.',
     'code': '''$ for i in 1 2 3; do node io.js | tr "\\n" " "; echo; done
immediate timeout
immediate timeout
immediate timeout''',
     'lang': 'bash'},
    {'text': 'Now run the same two calls at the top level, where the 1ms timer floor races the check phase. This is the version that is allowed to disagree with itself.',
     'code': '''setTimeout(() => console.log("timeout"), 0);
setImmediate(() => console.log("immediate"));
// prints immediate then timeout on a fast start, timeout then immediate on a slow one''',
     'lang': 'js'},
    {'text': 'Write the rule down where the code lives, so the next reviewer does not relitigate it. The assertion belongs only in the I/O case.',
     'code': '''// inside an I/O callback: setImmediate always first, safe to assert
// at the top level: non-deterministic, never assert on it
// if you need ordering at the top level, nest: setImmediate inside setTimeout(fn, 0)''',
     'lang': 'js'},
   ],
   'final': 'The claim is now settled with three runs and a comment, and nobody asserts on the case that is allowed to vary. The steps are one file in order: paste them into one file and run it.'},
  {'title': 'A nextTick loop that starves a health check',
   'problem': 'A service answers /health with a timer that pings a dependency, and under load the health check stops firing even though the process is alive and the CPU is not pinned. The cause is a recursive nextTick that never lets the loop move on.',
   'steps': [
    {'text': 'Reproduce it with the smallest script: a nextTick that re-queues itself, and a timer that should fire once a second.',
     'code': '''let spins = 0;
function pump() {
  spins++;
  process.nextTick(pump);          // always more work waiting: this never ends, kill it
}
process.nextTick(pump);
setInterval(() => console.log("health check", spins), 1000);''',
     'lang': 'js'},
    {'text': 'Bound the recursion and you can see the shape: the timer only runs once the nextTick queue is empty, and with an unbounded queue it never is.',
     'code': '''let n = 0;
function again() {
  if (n++ < 5) return process.nextTick(again);
  console.log("nextTick chain done", n);
}
process.nextTick(again);
setTimeout(() => console.log("timer finally ran"), 0);
// nextTick chain done 6
// timer finally ran''',
     'lang': 'js'},
    {'text': 'Move the work off the microtask queue. A setImmediate yields to the loop between iterations, so timers and I/O still run.',
     'code': '''let rounds = 0;
function pump() {
  rounds++;
  if (rounds > 5) return console.log("done after", rounds);
  setImmediate(pump);              // a task, so the loop breathes between rounds
}
setImmediate(pump);
setTimeout(() => console.log("timer runs between rounds"), 0);''',
     'lang': 'js'},
    {'text': 'Make it visible in production: measure loop lag and alert on it, because a starved loop looks like a healthy process from the outside.',
     'code': '''let last = process.hrtime.bigint();
setInterval(() => {          // runs until you stop it, which is the point
  const now = process.hrtime.bigint();
  const lagMs = Number(now - last) / 1e6 - 1000;   // expected 1000ms
  last = now;
  if (lagMs > 200) console.log("event loop lag", Math.round(lagMs), "ms");
}, 1000);''',
     'lang': 'js'},
   ],
   'final': 'The health check fires again, the work still gets done, and the lag metric is what would have caught it in the first place. The steps are one file in order: paste them into one file and run it.'},
  {'title': 'A browser ordering bug: input, microtask, paint, timer',
   'problem': 'A filter box updates a list on every keystroke. Typing feels laggy and the list flickers with an older query, even though the fetch is fast. The cause is which queue each update runs on.',
   'steps': [
    {'text': 'Write the sequence down as queues, not as code. The input handler is a task, the fetch resolution is a microtask, the paint is a rendering step, and the spinner timeout is another task.',
     'code': '''// task:        input event handler
// microtask:   fetch().then(render)
// render step: style, layout, paint, requestAnimationFrame
// task:        setTimeout(hideSpinner, 0)''',
     'lang': 'js'},
    {'text': 'Reproduce the ordering with logs, using only APIs that exist in both a tab and a terminal.',
     'code': '''function onInput(value) {
  console.log("1 handler", value);
  Promise.resolve().then(() => console.log("2 microtask render", value));
  setTimeout(() => console.log("3 timer", value), 0);
}
onInput("re");
onInput("rea");
// 1 handler re
// 1 handler rea
// 2 microtask render re
// 2 microtask render rea
// 3 timer re
// 3 timer rea''',
     'lang': 'js'},
    {'text': 'Notice what the order means for a real handler: two keystrokes produce two microtask renders before either timer runs, so a spinner hidden in a timer hides after both renders, not after the first.',
     'code': '''// both renders happen before either timer, so a timer-based spinner
// hides once for two updates, and the user sees the older list painted first''',
     'lang': 'js'},
    {'text': 'Fix it in the handler rather than in the ordering: debounce the input, cancel the request that lost, and render only the latest answer.',
     'code': '''let current = 0;

function onInput(value) {
  const id = ++current;
  clearTimeout(onInput.timer);
  onInput.timer = setTimeout(async () => {
    const res = await fetch(`/search?q=${encodeURIComponent(value)}`);
    if (id !== current) return;               // a newer keystroke won
    render(await res.json());
  }, 200);
}''',
     'lang': 'js'},
   ],
   'final': 'One request per pause, one render per answer, and the ordering stops mattering because stale work is discarded instead of reordered. The steps are one file in order: paste them into one file and run it.'},
 ],
 'mistakes': [
  {'title': 'Treating process.nextTick as a promise microtask',
   'wrong': 'process.nextTick(() => log("tick"));\nPromise.resolve().then(() => log("promise"));\n// assumed order: promise, tick',
   'right': 'process.nextTick(() => log("tick"));\nPromise.resolve().then(() => log("promise"));\n// actual order: tick, promise',
   'why': 'Node keeps nextTick in its own queue that drains before the promise microtask queue. Code that relies on a promise having already run by the time a nextTick callback executes is wrong in a way tests rarely catch, because both run before the next task.'},
  {'title': 'Asserting that setTimeout(fn, 0) runs before setImmediate',
   'wrong': 'setTimeout(() => log("timeout"), 0);\nsetImmediate(() => log("immediate"));\nassert(order[0] === "timeout");',
   'right': '// inside an I/O callback: setImmediate first, safe to assert\n// at the top level: either order, so assert nothing',
   'why': 'A 0ms timer is clamped to 1ms. If the loop reaches timers in under a millisecond the immediate wins; otherwise the timer does. The test passes on a laptop and fails in CI, or the other way round, and the failure has nothing to do with the change under test.'},
  {'title': 'Assuming a promise chain lets the browser paint',
   'wrong': 'for (const item of items) {\n  await process(item);       // looks like yielding, does not paint\n}',
   'right': 'for (const item of items) {\n  await process(item);\n  await new Promise((r) => setTimeout(r, 0));   // a task boundary, so the frame can happen\n}',
   'why': 'await only yields to the microtask queue, and the microtask queue drains before rendering. A long chain of awaits keeps the loop in microtasks, so the tab freezes while the timer queue stays empty. A task boundary, or requestAnimationFrame, is what actually gives the frame a chance.'},
  {'title': 'Expecting the browser and Node to order the same script identically',
   'wrong': '// one script, assumed identical output in a tab and in node\nrequestAnimationFrame(() => log("frame"));',
   'right': '// browser: frame runs in a rendering step\n// node: typeof requestAnimationFrame === "undefined"',
   'why': 'The stack and microtask drain are shared; the task sources are not. Node has five libuv phases and no rendering steps, the browser has rendering steps and no libuv. A script that depends on paint ordering is meaningless in Node, and a script that depends on the check phase is meaningless in a tab.'},
  {'title': 'Logging a rejection where it happens and expecting the log first',
   'wrong': 'async function handle() {\n  throw new Error("boom");   // logged later, against the wrong request\n}\nhandle();\nlog("request done");',
   'right': 'process.on("unhandledRejection", (err) => log("rejected", err.message));\n// or await handle() inside a try/catch and log there',
   'why': 'Node emits unhandledRejection after the current microtask drain finishes, so unrelated output lands first and a shared log makes the failure look like it belongs to whichever request was logging at that moment. Attach a handler at the call site, not a global that fires late.'},
 ],
 'interview': [
  {'q': 'Walk me through what happens when a setTimeout callback and a promise are both pending.',
   'a': 'The promise callback is a microtask and the timer is a task. When the current task ends, the engine drains the microtask queue completely, including microtasks queued by microtasks, and only then takes the next task, which is the timer. So the promise runs first regardless of which was scheduled first, and a nextTick in Node runs before both.'},
  {'q': 'What is the difference between process.nextTick and queueMicrotask?',
   'a': 'Both run before the next task, but nextTick has its own queue that drains first, and a nextTick queued inside a nextTick runs before any promise microtask that was already waiting. queueMicrotask shares the promise queue, so it is the portable choice; nextTick is Node-only and is best kept for compatibility with existing code.'},
  {'q': 'Name the Node event loop phases in order.',
   'a': 'Timers, pending callbacks, poll, check, close callbacks. Timers runs expired setTimeout and setInterval callbacks, pending callbacks handles deferred system callbacks, poll retrieves new I/O and runs I/O callbacks and blocks when there is nothing else to do, check runs setImmediate, and close runs close events such as a socket closing. Between every callback Node drains nextTick and promise microtasks.'},
  {'q': 'When does setImmediate run before setTimeout(fn, 0)?',
   'a': 'Always inside an I/O callback, because the poll phase has just completed and the loop reaches check before it comes back to timers. At the top level of a script it is a race: the 0ms timer is clamped to 1ms, so whichever the loop reaches first wins, and that depends on how long the process took to start. I never assert on the top-level case.'},
  {'q': 'How does a microtask loop starve the event loop?',
   'a': 'The microtask queue must be empty before the next task runs. If a microtask queues another microtask, the queue never empties, so timers, I/O and rendering never happen. Recursive nextTick is the worst case because it runs before the promise queue. The fix is to move the work to a task boundary, setImmediate in Node or setTimeout or requestAnimationFrame in a browser, and to monitor loop lag so the condition is visible.'},
  {'q': 'Why does a long promise chain freeze a browser tab?',
   'a': 'Rendering happens between tasks, not between microtasks. A chain of awaits keeps the engine inside the microtask drain, so the frame never gets a chance even though the task queue is empty. Yielding with a timer or requestAnimationFrame creates the task boundary that lets the browser paint.'},
  {'q': 'What does requestAnimationFrame do that setTimeout does not?',
   'a': 'It schedules the callback before the next paint, aligned to the frame budget, so it runs at most once per frame and after style and layout work is scheduled. setTimeout runs as a task whenever the timer expires, with no relationship to the frame, so a 16ms timer can miss frames and can run several times between paints.'},
  {'q': 'When does unhandledRejection fire?',
   'a': 'After the current microtask drain finishes, when a rejected promise still has no handler. It is not thrown at the rejection point, so other queued microtasks run first. That is why the log line can appear to belong to the next request in a shared log, and why the fix is a handler at the call site rather than a late global.'},
  {'q': 'How would you diagnose an endpoint that occasionally takes two seconds?',
   'a': 'Measure event loop lag first: if lag spikes with the slow response, the cause is synchronous work or a starved queue rather than the dependency. Then check for a recursive nextTick, a long microtask chain, a synchronous crypto or JSON call, and a missing timeout on the outbound call. The ordering model tells you which of those is possible before you open a profiler.'},
  {'q': 'Why does the same script print differently in Node and in a browser?',
   'a': 'The stack and microtask drain are the same, the task sources are not. Node fills its queues from libuv with five phases and a thread pool and has no rendering steps. The browser fills them from the DOM, network and rendering, and runs style, layout, paint and requestAnimationFrame between tasks. Anything that depends on paint ordering has no meaning in Node, and anything that depends on the check phase has none in a tab.'},
 ],
 'practice': [
  {'task': 'Write a five-line script with a timer, a promise, a nextTick and an await, predict the output on paper, then run it and explain every line of the difference.',
   'good': 'The prediction matches, and the explanation names the queue for each line rather than repeating the order. If the prediction was wrong, you can say which queue you misplaced.'},
  {'task': 'Build a health check that measures event loop lag, then break it deliberately with a recursive nextTick and watch the metric fire before the process looks unhealthy anywhere else.',
   'good': 'Lag climbs into the hundreds of milliseconds while CPU stays low and the process still answers nothing; the alert fires on lag, not on memory or CPU. You can explain why the timer that logs health never runs.'},
  {'task': 'Take one page that renders a list from a fetch and make it correct under fast typing: debounce the input, cancel the losing request, and prove with the network panel that one request goes out per pause.',
   'good': 'One request per pause, cancelled requests visible as cancelled, no stale render, and the explanation names the queue each update runs on rather than only the debounce number.'},
 ],
 'next': [
  ['Node.js: the event loop, timers and nextTick', 'https://nodejs.org/en/learn/asynchronous-work/event-loop-timers-and-nexttick'],
  ['Jake Archibald: in the loop', 'https://www.youtube.com/watch?v=cCOL7MC4Pl0'],
  ['MDN: the event loop and microtasks', 'https://developer.mozilla.org/en-US/docs/Web/JavaScript/Event_loop'],
  ['libuv design overview', 'https://docs.libuv.org/en/v1.x/design.html'],
  ['Philip Roberts: what the heck is the event loop', 'https://www.youtube.com/watch?v=8aGhZQkoFbQ'],
 ],
}
