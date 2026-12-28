from diagrams import chain, steps

PAGE = {
  'title': 'Jasmine',
  'standfirst': 'Jasmine is a behaviour-driven test framework for JavaScript that needs no build step and no browser to run. Learn the spec model, spies, fake clocks and async handling well enough to trust a suite that gates a release.',
  'what': {
    'plain': 'Jasmine is a test framework for JavaScript. You describe behaviour in plain functions, assert with matchers, and run the whole thing with one command. It ships a runner, an assertion library, a spy system for replacing dependencies, a fake clock for time, and a reporter interface, so a new project needs no other test dependency. Specs are files ending in .spec.js (or .spec.ts) that call describe and it. The framework finds them, runs each one in a fresh-ish environment, and reports pass or fail with the stack trace. Jasmine works in Node, in a browser through Karma or a script tag, and inside Angular projects, which have used it as the default since Angular 2.',
    'picture': 'You write a spec file. Jasmine loads it, collects every describe block into a suite tree, then runs the specs in order (or in random order, which is the default). Before each spec the beforeEach hooks run, the spec body executes, expectations record pass or fail, afterEach hooks run, and the runner moves on. At the end a reporter prints the summary and the process exits non-zero if anything failed. That exit code is what a CI pipeline reads.',
    'aside': 'If you have used Jest or Vitest, Jasmine will feel familiar: the syntax came first here, and Jest inherited it. The differences that bite are the fake clock, the matcher registration API, and the absence of module mocking built in.',
  },
  'why': {
    'problem': 'A JavaScript codebase without tests is a codebase where every change is a small gamble. Someone edits a date format in a helper used by forty screens, ships it, and finds out from a customer that invoices now print the wrong month. Jasmine exists to make that gamble cheap: write the expectation once, run it in under a second, and let the machine tell you when behaviour changed. It also makes behaviour readable. A well-written spec is the only documentation that fails when it goes out of date.',
    'before': 'Before frameworks like Jasmine, testing JavaScript meant hand-written HTML pages with alert() calls, or Selenium scripts that drove a real browser and took minutes. JsUnit and later QUnit moved assertions into the browser console. Jasmine (2010, Pivotal Labs) took the describe/it shape from RSpec, ran it in Node as well as the browser, and added spies so a unit could be tested without its network neighbours. The describe/it vocabulary is now the default in almost every JavaScript test tool.',
    'aside': 'The value is not coverage percentage. It is the speed of the feedback loop: a suite that runs in two seconds gets run; a suite that takes four minutes gets skipped on Friday afternoons.',
  },
  'concepts': [
    {
      'name': 'Specs, suites, and the Jasmine lifecycle',
      'body': 'A suite is a describe block, a spec is an it block. describe can nest, and each level can carry its own hooks. Jasmine builds a tree from these calls at load time, then executes it: for each spec it runs beforeEach hooks from the outermost suite inward, then the spec body, then afterEach hooks from the inside out. An it with no expectations still passes, which is the single most common way a suite lies to you. Use pending() to mark a spec you have deliberately not written yet, and fail() to fail one from inside a callback where an expectation would be awkward.',
      'code': r"""// cart.spec.js
describe('Cart', () => {
  let cart;

  beforeEach(() => { cart = new Cart(); });        // runs before every spec

  it('starts empty', () => {
    expect(cart.items.length).toBe(0);
  });

  it('adds an item with its quantity', () => {
    cart.add({ sku: 'TEA-01', price: 250 }, 2);
    expect(cart.items).toEqual([{ sku: 'TEA-01', price: 250, qty: 2 }]);
  });

  it('is not finished yet', () => {
    pending('discount rules are still being decided');
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Matchers and asymmetric equality',
      'body': 'toBe compares with Object.is: right for primitives, wrong for objects. toEqual compares structure and is what you want for arrays and plain objects. toContain works on arrays and strings, toMatch takes a regex, toThrow takes an error type or message. The asymmetric matchers let an expectation describe part of a value: jasmine.any(Number), jasmine.objectContaining({id: 7}), jasmine.arrayContaining([3]), jasmine.stringMatching(/^INV-/) and jasmine.anything(). They matter most with spies, where the argument is a large object and you only care about two of its fields. Read the failure message: Jasmine prints the diff, and a diff that shows forty fields usually means the expectation was too strict.',
      'code': r"""expect(cart.total).toBe(500);                       // number
expect(cart.items).toEqual([{ sku: 'TEA-01', qty: 2 }]);
expect(cart.items).toContain(jasmine.objectContaining({ sku: 'TEA-01' }));
expect(invoice.number).toMatch(/^INV-\d{4}$/);
expect(() => cart.add(null)).toThrowError(TypeError, /item/i);
expect(payload).toEqual(jasmine.objectContaining({
  orderId: jasmine.any(String),
  total: jasmine.any(Number),
}));
expect(0.1 + 0.2).toBeCloseTo(0.3, 5);              // floats, never toBe""",
      'lang': 'js',
    },
    {
      'name': 'Setup and teardown with beforeEach and afterEach',
      'body': 'beforeEach gives every spec a clean starting point; afterEach gives back what the spec borrowed. The distinction that matters is fresh state versus expensive state. A new object per spec is cheap and removes a whole class of order-dependent failures. Starting a database or a server per spec is not, so those go in beforeAll and get cleaned in afterAll, with the specs written so they do not depend on each other. A hook that throws fails the spec it belongs to, which is what you want: a broken fixture should never produce a green run. Keep hooks short enough to read, and never put an expectation in beforeEach unless the fixture itself must be verified.',
      'code': r"""describe('OrderService', () => {
  let db, service;

  beforeAll(async () => { db = await openTestDb(); });   // once, expensive
  afterAll(async () => { await db.close(); });

  beforeEach(async () => {                                // per spec, cheap
    await db.truncate('orders');
    service = new OrderService(db, fakeClock);
  });

  afterEach(() => { jasmine.clock().uninstall(); });      // always give it back

  it('writes one row per order', async () => {
    await service.place({ sku: 'TEA-01', qty: 2 });
    expect(await db.count('orders')).toBe(1);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Spies, calls, and restoring behaviour',
      'body': 'spyOn replaces a property on an object and records every call. and.returnValue fixes the result, and.callFake runs your function, and.callThrough runs the original, and.throwError makes it throw. jasmine.createSpy makes a free-standing spy with no original; jasmine.createSpyObj makes a stub object with several methods and properties at once. Every spy answers .calls: count(), argsFor(n), mostRecent(), allArgs(), reset(). Jasmine restores spies created with spyOn automatically after each spec, so an afterEach is only needed for spies you installed on objects that outlive the suite. Assert on arguments as well as counts: a test that checks "was called once" passes happily when it was called once with the wrong id.',
      'code': r"""describe('Checkout', () => {
  it('charges the exact amount and nothing on failure', async () => {
    const gateway = jasmine.createSpyObj('gateway', ['charge'], { currency: 'INR' });
    gateway.charge.and.resolveTo({ id: 'pay_1', status: 'captured' });

    const checkout = new Checkout(gateway, new MemoryOrders());
    await checkout.pay({ orderId: 'o-9', amount: 125000 });

    expect(gateway.charge).toHaveBeenCalledTimes(1);
    expect(gateway.charge).toHaveBeenCalledWith(
      jasmine.objectContaining({ amount: 125000, currency: 'INR' })
    );
    expect(gateway.charge.calls.mostRecent().args[0].orderId).toBe('o-9');
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Asynchronous specs: done, promises, and async await',
      'body': 'Jasmine supports three async styles. Declare the spec function with a done parameter and call it when the work finishes; return a promise from the spec body; or mark the function async and await inside it. All three make Jasmine wait, and all three fail the spec after DEFAULT_TIMEOUT_INTERVAL, which defaults to 5 seconds. The classic bug is a spec that declares done, starts async work, and forgets to call done on the error path: the spec then hangs until the timeout, or worse, passes because the expectation never ran. An async spec with no expectation and no returned promise passes instantly and proves nothing. When a promise rejects unexpectedly, Jasmine reports the rejection against the spec that was running, which is why a stray unhandled rejection can look like a failure in an unrelated spec.',
      'code': r"""// 1. done, and every path calls it
it('saves the draft', (done) => {
  store.save({ title: 'x' }).then(() => {
    expect(store.count()).toBe(1);
    done();
  }).catch(done.fail);
});

// 2. return the promise
it('rejects an empty title', () => {
  return expectAsync(store.save({ title: '' })).toBeRejectedWithError(/title/);
});

// 3. async/await, the readable one
it('lists recent drafts first', async () => {
  await store.save({ title: 'old', at: 1 });
  await store.save({ title: 'new', at: 2 });
  const rows = await store.recent();
  expect(rows[0].title).toBe('new');
});""",
      'lang': 'js',
    },
    {
      'name': 'Time control with jasmine clock',
      'body': 'jasmine.clock().install() replaces setTimeout, setInterval and Date.now with fakes. tick(milliseconds) advances the fake time and runs whatever became due. mockDate(fixed) pins the clock to a moment so a test that formats "due tomorrow" does not change its answer depending on when CI runs. The two rules that keep this usable: install in beforeEach and uninstall in afterEach, and remember that the fake clock does not flush promise callbacks, so an async function that awaits inside a tick needs its microtasks drained separately. Time control turns a test that sleeps two seconds into a test that runs in a millisecond, and it removes the class of failure that only appears on the last day of a month.',
      'code': r"""describe('Reminder', () => {
  beforeEach(() => { jasmine.clock().install(); jasmine.clock().mockDate(new Date('2026-03-01T09:00:00Z')); });
  afterEach(() => { jasmine.clock().uninstall(); });

  it('fires once at 24 hours before the appointment', () => {
    const sent = [];
    const r = new Reminder((msg) => sent.push(msg), { hoursBefore: 24 });
    r.schedule({ id: 'a1', at: new Date('2026-03-02T09:00:00Z') });

    jasmine.clock().tick(23 * 60 * 60 * 1000);
    expect(sent.length).toBe(0);

    jasmine.clock().tick(60 * 60 * 1000);
    expect(sent).toEqual([jasmine.objectContaining({ id: 'a1' })]);

    jasmine.clock().tick(48 * 60 * 60 * 1000);   // must not repeat
    expect(sent.length).toBe(1);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Custom matchers, equality testers, and reporters',
      'body': 'A custom matcher moves a repeated assertion into one named idea. Register it inside beforeEach with jasmine.addMatchers, return an object whose compare(actual, ...expected) returns {pass, message}, and Jasmine handles negation with .not for you. A custom equality tester changes how toEqual compares one type, which is useful for objects with an internal id or a timestamp that should be ignored. Reporters are how the suite talks to the outside world: addReporter receives specDone, suiteDone and jasmineDone events, which is where a CI annotation, a slow-spec warning or a JSON artifact comes from. Keep reporters dumb. A reporter that fails the run on its own judgement is a second, undocumented test policy.',
      'code': r"""beforeEach(() => {
  jasmine.addMatchers({
    toBeWithinRupees: () => ({
      compare(actual, expected, tolerance) {
        const diff = Math.abs(actual - expected);
        return {
          pass: diff <= tolerance,
          message: `expected ${actual} to be within ${tolerance} of ${expected} (off by ${diff})`,
        };
      },
    }),
  });
});

it('rounds the tax to the nearest rupee', () => {
  expect(totalWithTax(999)).toBeWithinRupees(1179, 1);
});

// a reporter that names the slow specs
jasmine.getEnv().addReporter({
  specDone: (r) => { if (r.duration > 500) console.warn('slow spec:', r.fullName, r.duration + 'ms'); },
});""",
      'lang': 'js',
    },
    {
      'name': 'Running Jasmine: Karma, Node, and CI',
      'body': 'In Node, jasmine-npm is the runner: npx jasmine init writes spec/support/jasmine.json, which lists the spec directory, helpers and options such as random order and failFast. In a browser, Karma (or a plain script tag on a spec runner page) loads the same spec files so DOM behaviour can be tested for real. In Angular, ng test wires Jasmine and Karma together and a browser is required. The CI contract is small: the command exits non-zero on failure, the reporter writes something a human can read, and the run is deterministic. Set random: true so order dependencies surface early, pin the Node version, and keep the whole suite under a couple of minutes or people will stop running it locally.',
      'code': r"""// spec/support/jasmine.json
{
  "spec_dir": "spec",
  "spec_files": ["**/*[sS]pec.?(m)js"],
  "helpers": ["helpers/**/*.js"],
  "random": true,
  "stopSpecOnExpectationFailure": false,
  "failFast": false
}

# package.json
"scripts": {
  "test": "jasmine",
  "test:watch": "nodemon --exec jasmine"
}

# CI
npm ci
npx jasmine --reporter=jasmine-spec-reporter""",
      'lang': 'json',
    },
  ],
  'worked': [
    {
      'title': 'A cart total that is only wrong on the last day of the month',
      'problem': 'The discount rule reads the current date to decide whether a monthly offer is active. The suite passes all month and fails on the 31st, in CI, at night, with nobody watching.',
      'steps': [
        {
          'text': 'Reproduce it before changing anything. Freeze the clock to the failing moment and watch the spec go red. A bug you cannot make fail on demand is a bug you cannot prove you fixed.',
          'code': r"""it('applies the monthly offer on the last day', () => {
  jasmine.clock().install();
  jasmine.clock().mockDate(new Date('2026-01-31T23:30:00+05:30'));
  expect(new Cart().offerActive()).toBe(true);   // red today
});""",
          'lang': 'js',
        },
        {
          'text': 'Find the date arithmetic. The rule compared getDate() to daysInMonth() using a hand-rolled month table that treated every month as 30 days.',
          'code': r"""// before
const isLastDay = new Date().getDate() === 30;

// after: let the platform answer the question
const d = new Date();
const isLastDay = d.getDate() === new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();""",
          'lang': 'js',
        },
        {
          'text': 'Cover the boundaries rather than the happy middle: first day, last day, a leap February, and a timezone offset that pushes the local date over midnight.',
          'code': r"""['2026-01-01', '2026-01-30', '2026-01-31', '2024-02-29', '2026-12-31T23:59:00+05:30']
  .forEach((iso) => {
    it('evaluates the offer correctly on ' + iso, () => {
      jasmine.clock().mockDate(new Date(iso));
      expect(new Cart().offerActive()).toBe(iso.endsWith('31') || iso.startsWith('2024-02-29'));
    });
  });""",
          'lang': 'js',
        },
        {
          'text': 'Make the clock part of the design, not the test. Inject a now() function so production code and specs read the same source of time, and the fake clock becomes a convenience rather than a requirement.',
          'code': r"""export const systemClock = () => Date.now();
export class Cart { constructor(clock = systemClock) { this.now = clock; } }
// in the spec: new Cart(() => new Date('2026-01-31').getTime())""",
          'lang': 'js',
        },
      ],
      'final': 'A rule that can be proven on any date, and four specs that fail loudly if someone reintroduces a hard-coded 30.',
    },
    {
      'title': 'The spy that hid the bug it was supposed to expose',
      'problem': 'A checkout spec stubs the payment gateway to return success. It passes in every environment, including the one where the real gateway rejects amounts with paise in them.',
      'steps': [
        {
          'text': 'Notice what the spy replaced. and.returnValue(success) removes the gateway from the test entirely, so nothing about the real request is exercised.',
          'code': r"""// this asserts the code calls the gateway, not that the gateway would accept it
spyOn(gateway, 'charge').and.returnValue(Promise.resolve({ status: 'captured' }));""",
          'lang': 'js',
        },
        {
          'text': 'Split the two questions. A unit spec proves the amount and the shape of the call. A contract spec, run against the sandbox, proves the gateway accepts that shape.',
          'code': r"""// unit: exact payload
expect(gateway.charge).toHaveBeenCalledWith(jasmine.objectContaining({ amount: 125000, currency: 'INR' }));

// contract: the sandbox answers the real question
it('accepts a 125000 paise charge', async () => {
  const res = await sandboxGateway.charge({ amount: 125000, currency: 'INR', idempotencyKey: 'k-1' });
  expect(res.status).toBe('captured');
});""",
          'lang': 'js',
        },
        {
          'text': 'Assert the call arguments, not just the count. The original bug was an amount of 1250 (rupees) sent where paise were expected, and toHaveBeenCalledTimes(1) was perfectly happy with it.',
          'code': r"""expect(gateway.charge).toHaveBeenCalledTimes(1);
expect(gateway.charge.calls.mostRecent().args[0].amount).toBe(125000);""",
          'lang': 'js',
        },
        {
          'text': 'Keep the spy but make the fake behave like the real thing where it matters: reject invalid amounts in the fake, so a wrong unit fails the unit spec too.',
          'code': r"""gateway.charge.and.callFake(({ amount }) =>
  Number.isInteger(amount) && amount > 0
    ? Promise.resolve({ status: 'captured' })
    : Promise.reject(new Error('amount must be a positive integer in paise')));""",
          'lang': 'js',
        },
      ],
      'final': 'A unit spec that catches the unit error, a contract spec that catches the integration error, and a fake that refuses what the real gateway refuses.',
    },
    {
      'title': 'An async spec that passes while the feature is broken',
      'problem': 'A spec for a save endpoint reports green in every run. The endpoint has been returning a 500 for a week. The spec declares done, calls fetch, and never reaches its expectation.',
      'steps': [
        {
          'text': 'Look for a spec with no expectation, or an expectation inside a callback that never runs. Both are green by construction.',
          'code': r"""it('saves', (done) => {
  fetch('/api/save', { method: 'POST', body: '{}' });
  // no then, no catch, no done(): Jasmine waits 5s, then fails on timeout
});""",
          'lang': 'js',
        },
        {
          'text': 'Make the failure impossible to swallow: return the promise, assert the status, and let a rejection fail the spec.',
          'code': r"""it('saves and returns the new id', async () => {
  const res = await fetch(base + '/api/save', { method: 'POST', body: JSON.stringify({ title: 'x' }) });
  expect(res.status).toBe(201);
  const body = await res.json();
  expect(body.id).toEqual(jasmine.any(String));
});""",
          'lang': 'js',
        },
        {
          'text': 'Prove the spec can fail. Break the endpoint on purpose, run it, and confirm it goes red. A spec you have never seen fail is a spec you do not know the meaning of.',
          'code': r"""// temporarily return 500 from the handler, run:
// npx jasmine spec/save.spec.js
// Expected: 1 spec, 1 failure, "Expected 500 to be 201." """,
          'lang': 'bash',
        },
        {
          'text': 'Add a guard so the suite cannot drift back: a lint rule that bans async spec bodies with no expect, or a custom reporter that fails the run when a spec completes with zero expectations.',
          'code': r"""jasmine.getEnv().addReporter({
  specDone: (r) => {
    if (r.status === 'passed' && r.failedExpectations.length === 0 && r.passedExpectations.length === 0) {
      console.warn('SPEC WITH NO EXPECTATIONS:', r.fullName);
    }
  },
});""",
          'lang': 'js',
        },
      ],
      'final': 'A spec that fails when the feature fails, plus a reporter that names any future spec that asserts nothing.',
    },
    {
      'title': 'Finding the four slow specs in a suite of three thousand',
      'problem': 'The suite takes eleven minutes, so nobody runs it locally, so broken code reaches main, so the suite is blamed for being slow. The real cause is four specs that wait on real time.',
      'steps': [
        {
          'text': 'Measure before optimising. Print duration per spec from a reporter and sort descending. Guessing which specs are slow is reliably wrong.',
          'code': r"""const rows = [];
jasmine.getEnv().addReporter({ specDone: (r) => rows.push([r.duration, r.fullName]) });
process.on('exit', () => {
  rows.sort((a, b) => b[0] - a[0]).slice(0, 20)
      .forEach(([ms, name]) => console.log(String(ms).padStart(6), name));
});""",
          'lang': 'js',
        },
        {
          'text': 'Classify the slow ones. Real sleeps, real network, real file system, or a huge fixture built per spec. Each has a different fix.',
          'code': r"""# typical output
#   4201  Report > renders a month of data
#   2003  Queue > retries after backoff
#    998  Uploads > writes to disk
#      4  Cart > adds an item""",
          'lang': 'text',
        },
        {
          'text': 'Replace time with the fake clock, the network with a fake that answers instantly, and per-spec fixtures with one built in beforeAll and treated as read-only.',
          'code': r"""jasmine.clock().install();
queue.retry({ backoffMs: 2000 });
jasmine.clock().tick(2001);
expect(queue.attempts).toBe(2);   // 2s spec becomes 2ms""",
          'lang': 'js',
        },
        {
          'text': 'Keep it fast with a budget in CI: fail the build when the suite crosses a threshold, so the next slow spec is caught the day it lands rather than a year later.',
          'code': r"""const t0 = Date.now();
jasmine.getEnv().addReporter({ jasmineDone: () => {
  const s = (Date.now() - t0) / 1000;
  if (s > 120) { console.error(`suite took ${s}s, budget is 120s`); process.exitCode = 1; }
}});""",
          'lang': 'js',
        },
      ],
      'final': 'A suite that runs in ninety seconds, a printed list of the slowest specs on every run, and a budget that fails the build when it slips.',
    },
  ],
  'mistakes': [
    {
      'title': 'An it block with no expectation',
      'wrong': r"""it('adds an item', () => {
  cart.add({ sku: 'TEA-01' });        // calls the code, asserts nothing
});""",
      'right': r"""it('adds an item', () => {
  cart.add({ sku: 'TEA-01' });
  expect(cart.items.length).toBe(1);
  expect(cart.items[0].sku).toBe('TEA-01');
});""",
      'why': 'Jasmine treats a spec with no expectations as a pass. The spec runs the code, which is why it looks meaningful in the report, and proves nothing. It is the most common source of a green suite over broken code.',
    },
    {
      'title': 'An async spec that forgets to return or await',
      'wrong': r"""it('loads the order', () => {
  loadOrder('o-1').then((o) => expect(o.id).toBe('o-1'));   // spec ends first
});""",
      'right': r"""it('loads the order', async () => {
  const o = await loadOrder('o-1');
  expect(o.id).toBe('o-1');
});""",
      'why': 'The spec function returns before the promise settles, so Jasmine moves on and reports a pass. The assertion runs later, outside any spec, and its failure is either swallowed or blamed on an unrelated spec.',
    },
    {
      'title': 'Shared mutable fixtures between specs',
      'wrong': r"""const cart = new Cart();                 // module level, shared by every spec
describe('Cart', () => {
  it('adds', () => { cart.add(item); expect(cart.items.length).toBe(1); });
  it('removes', () => { cart.remove(item); expect(cart.items.length).toBe(0); });
});""",
      'right': r"""describe('Cart', () => {
  let cart;
  beforeEach(() => { cart = new Cart(); });
  it('adds', () => { cart.add(item); expect(cart.items.length).toBe(1); });
});""",
      'why': 'With a shared object the second spec only passes because the first one ran. Turn on random order and the suite fails intermittently, in a way that looks like a framework bug and is really a fixture bug.',
    },
    {
      'title': 'Spying on something that does not exist',
      'wrong': r"""spyOn(api, 'fetchUser').and.returnValue(user);   // api.fetchUser is undefined
// Error: fetchUser() method does not exist""",
      'right': r"""const api = jasmine.createSpyObj('api', ['fetchUser']);
api.fetchUser.and.resolveTo(user);""",
      'why': 'spyOn needs a real property to replace. When the dependency is an interface rather than a concrete object, create the object with the spies you need instead of patching a module that may or may not have loaded.',
    },
    {
      'title': 'Asserting on call counts without the arguments',
      'wrong': r"""expect(mailer.send).toHaveBeenCalledTimes(1);""",
      'right': r"""expect(mailer.send).toHaveBeenCalledOnceWith(
  'customer@example.com',
  jasmine.stringMatching(/order o-9/i)
);""",
      'why': 'A count says a call happened, not that it was correct. Wrong recipient, wrong template, wrong id all pass a count assertion. Assert the arguments that carry the meaning, and let the rest of the object be jasmine.any().',
    },
  ],
  'interview': [
    {
      'q': 'Walk me through what happens when Jasmine runs a spec file.',
      'a': 'The file is loaded and its describe and it calls register suites and specs into a tree. The runner walks the tree: for each spec it runs beforeEach hooks outermost-first, then the spec body, then afterEach hooks innermost-first, recording expectations as it goes. Spies installed with spyOn are restored after each spec. At the end, reporters receive specDone and jasmineDone events and the process exit code reflects failures.',
    },
    {
      'q': 'What is the difference between toBe and toEqual?',
      'a': 'toBe uses Object.is, so it is true only for the same value or the same reference. toEqual walks the structure and compares members, so two different objects with the same contents are equal. Use toBe for primitives and for identity checks, toEqual for arrays and object shapes. For floats use toBeCloseTo, because 0.1 + 0.2 is not 0.3.',
    },
    {
      'q': 'How do you test code that depends on the current date?',
      'a': 'Do not depend on it: inject a clock function so the code reads time from one place. In the spec, install jasmine.clock and mockDate a fixed moment, then tick to move forward. That makes the test deterministic and instant, and it lets you cover boundaries such as month end, leap day and a timezone offset that crosses midnight.',
    },
    {
      'q': 'A spec passes locally and fails in CI. Where do you look first?',
      'a': 'Order and environment. Random order is on by default in CI configurations, so a shared fixture that made it pass locally now runs after another spec changed it. Then timezone and locale, because a date format assertion depends on both. Then parallelism and leftover state: a test database not truncated, a fake timer left installed by a failing spec, a spy on a module singleton.',
    },
    {
      'q': 'When would you use a spy with callThrough instead of returnValue?',
      'a': 'When you want the real behaviour plus a record of the call: for example verifying that a cache get was attempted while still letting it return the cached value. callThrough keeps the spec honest about the real path and is useful for instrumentation. returnValue is for cutting a dependency out entirely, and it should be paired with a contract test somewhere else, because nothing in the unit spec exercises the real call.',
    },
    {
      'q': 'What is a spec with no expectations, and why does it matter?',
      'a': 'An it block that calls code but asserts nothing. Jasmine reports it as passed, so it adds confidence it has not earned. It usually appears when someone deletes a failing expectation to get the build green. Catch it with a reporter that flags passed specs with zero expectations, or a lint rule.',
    },
    {
      'q': 'How do you test an async function that awaits inside a timer callback?',
      'a': 'Be explicit about the two queues. The fake clock advances timers; promise callbacks run on microtasks. Tick the clock, then await a resolved promise to let microtasks drain, then assert. If the ordering is genuinely complex, restructure the code so the timer callback does one thing and the async chain is separate, which is easier to test and easier to reason about in production.',
    },
    {
      'q': 'How would you structure specs for a service with a database, an HTTP client and a clock?',
      'a': 'Three layers. Unit specs with all three faked, asserting the logic and the exact calls. Integration specs against a real database in a container, truncated per spec, asserting the queries and transactions. Contract specs against the sandbox of the HTTP dependency. The clock is injected everywhere so time never enters the suite as an ambient dependency. Each layer has its own runtime budget, and the unit layer is the one that runs on every save.',
    },
    {
      'q': 'Your suite takes eleven minutes. How do you get it under two?',
      'a': 'Measure per spec duration first, then attack the top of the list. Real sleeps become fake timers. Real network becomes fakes, with contract tests covering the real calls. Per-spec expensive fixtures move to beforeAll and become read-only. Independent spec files run in parallel processes. Finally set a budget in CI so the suite cannot silently grow back.',
    },
    {
      'q': 'How do you decide what a custom matcher should look like?',
      'a': 'Name the idea, not the mechanics: toBeWithinRupees says what the domain requires, while three arithmetic expectations say how it is computed. The matcher should return pass plus a message that states actual, expected and the difference, because that message is what someone reads at 2 a.m. Register it in beforeEach so each spec gets a fresh matcher, and keep it in a shared helper file so the whole suite speaks the same vocabulary.',
    },
  ],
  'practice': [
    {
      'task': 'Write a spec file for a pricing module that has three rules: a percentage discount, a flat discount, and a cap. Cover the interaction of all three, not each in isolation.',
      'good': 'Specs are named as behaviour (applies the cap after both discounts), each asserts a number rather than a shape, and at least one spec covers the order in which the rules apply. The file reads as a description of the pricing policy.',
    },
    {
      'task': 'Take a function that reads Date.now() directly and make it testable without changing its public behaviour, then prove it with a spec that fails on the old implementation.',
      'good': 'The clock is injected with a default, the spec uses jasmine.clock with mockDate and tick, and the candidate can show the red run from the previous implementation before showing the green one.',
    },
    {
      'task': 'Add a custom matcher and a reporter to an existing suite, then use the reporter output to remove the three slowest specs worth removing.',
      'good': 'The matcher expresses a domain rule and its failure message states actual, expected and difference. The reporter prints durations, and the candidate can name what each removed spec was really testing and where that coverage now lives.',
    },
  ],
  'next': [
    ['Jasmine: Your first suite', 'https://jasmine.github.io/tutorials/your_first_suite'],
    ['Jasmine async specs', 'https://jasmine.github.io/tutorials/async'],
    ['Jasmine global API reference', 'https://jasmine.github.io/api/edge/global'],
    ['jasmine-npm, the Node runner', 'https://github.com/jasmine/jasmine-npm'],
  ],
}

COMPANY = [
  {
    'title': 'A payments dashboard where the suite is the release gate',
    'context': 'A fintech team ships a merchant dashboard: settlements, refunds, payout schedules. Three engineers, a shared staging environment and a hard rule that nothing reaches production on a Friday unless the suite is green. Jasmine runs the unit layer in Node and the component layer in Karma, and the release job refuses to deploy when either is red.',
    'flow': [
      {
        'step': 'The money rules are isolated into pure modules with an injected clock and an injected gateway, so the specs that matter most need no browser, no network and no database.',
        'code': r"""// settlement.js
export function settlementWindow(payouts, { now }) {
  return payouts.filter((p) => p.eligibleAt <= now()).map((p) => p.id);
}""",
        'lang': 'js',
      },
      {
        'step': 'Unit specs cover the arithmetic and the boundaries, with the clock frozen so the answer never depends on when CI runs.',
        'code': r"""beforeEach(() => { jasmine.clock().install(); jasmine.clock().mockDate(new Date('2026-02-28T18:00:00Z')); });
afterEach(() => jasmine.clock().uninstall());

it('holds a payout until its eligibility moment', () => {
  const ids = settlementWindow([{ id: 'p1', eligibleAt: new Date('2026-03-01T00:00:00Z') }],
                               { now: () => Date.now() });
  expect(ids).toEqual([]);
});""",
        'lang': 'js',
      },
      {
        'step': 'A contract layer runs the same payloads against the payment provider sandbox on a nightly job, because a spy cannot tell you whether the provider still accepts your request shape.',
        'code': r"""it('is accepted by the sandbox', async () => {
  const res = await sandbox.payouts.create({ amount: 125000, currency: 'INR', reference: 'p1' });
  expect(res.status).toBe('pending');
});""",
        'lang': 'js',
      },
      {
        'step': 'The release job runs unit and component layers on every pull request and the contract layer on a schedule; a red contract run blocks the next deploy rather than the current merge.',
        'code': r"""# .github/workflows/ci.yml
- run: npm ci
- run: npx jasmine            # unit, ~40s
- run: npx karma start --single-run   # component, ~90s
- run: npm run test:contract  # nightly and pre-release""",
        'lang': 'yaml',
      },
      {
        'step': 'A reporter writes a JSON artifact per run so the team can see which specs are slow or newly flaky across releases, instead of arguing about it from memory.',
        'code': r"""jasmine.getEnv().addReporter({
  jasmineDone: (r) => fs.writeFileSync('reports/jasmine.json',
    JSON.stringify({ overall: r.overallStatus, at: new Date().toISOString() })),
});""",
        'lang': 'js',
      },
    ],
    'failures': [
      {
        'what': 'A refund total that is off by one paise in production only',
        'why': 'The spec asserted toBeCloseTo with two decimal places, so a rounding difference that matters to the ledger passed in tests and failed reconciliation.',
        'fix': 'Assert integer minor units everywhere money is involved, and add a spec that walks a real settlement file through the calculation and compares totals exactly.',
      },
      {
        'what': 'The suite goes green while the payout endpoint returns 500',
        'why': 'The HTTP client was spied with returnValue for the happy path and no spec exercised a non-2xx response, so nothing in the suite ever saw an error path.',
        'fix': 'Give the fake the same rejection behaviour as the real client and add specs for 400, 409 and 500, each asserting what the dashboard shows the merchant.',
      },
      {
        'what': 'A Friday deploy blocked by a spec that fails once a month',
        'why': 'One spec built its fixture with new Date() and compared against a formatted string, so the expected text changed on the first of each month.',
        'fix': 'Freeze the clock with mockDate in that suite, and add a lint rule that bans new Date() with no argument inside spec files.',
      },
    ],
    'question': 'When the unit suite is green but the contract suite is red, who decides whether the release goes out, and what does the dashboard show merchants in the meantime?',
  },
  {
    'title': 'A component library shared by three client applications',
    'context': 'A product studio maintains one component library used by three client apps on different release cadences. Jasmine plus Karma runs the component specs in a real browser, and the library publishes on a tag. The specs are the only thing standing between a CSS change and three broken client sites.',
    'flow': [
      {
        'step': 'Every component gets a spec that renders it into a detached DOM node, asserts the rendered structure and dispatches the events a user would produce.',
        'code': r"""beforeEach(() => {
  host = document.createElement('div');
  document.body.appendChild(host);
  host.innerHTML = '<fh-button variant="primary">Pay</fh-button>';
});
afterEach(() => host.remove());

it('emits a click with the variant attached', () => {
  const btn = host.querySelector('fh-button');
  const spy = jasmine.createSpy('onClick');
  btn.addEventListener('fh-click', spy);
  btn.click();
  expect(spy).toHaveBeenCalledWith(jasmine.objectContaining({ detail: { variant: 'primary' } }));
});""",
        'lang': 'js',
      },
      {
        'step': 'Visual rules are asserted as computed style, not as class names, so a refactor that renames a class but keeps the appearance does not fail the suite.',
        'code': r"""it('renders the primary variant in the brand colour', () => {
  const el = host.querySelector('fh-button');
  expect(getComputedStyle(el).backgroundColor).toBe('rgb(154, 59, 34)');
});""",
        'lang': 'js',
      },
      {
        'step': 'A shared helper file is loaded through the jasmine.json helpers list, so every package in the monorepo gets the same DOM setup and teardown.',
        'code': r"""// spec/support/jasmine.json
{ "helpers": ["helpers/dom.js", "helpers/matchers.js"] }""",
        'lang': 'json',
      },
      {
        'step': 'Karma runs the specs in the browsers the clients actually support, because a component that works in Chrome and breaks in Safari is a support ticket with a screenshot.',
        'code': r"""// karma.conf.js
browsers: ['ChromeHeadless', 'FirefoxHeadless'],
customLaunchers: { SafariTech: { base: 'Safari', flags: ['--headless'] } },
reporters: ['progress', 'kjhtml'],""",
        'lang': 'js',
      },
      {
        'step': 'Publishing is gated on the tag pipeline: the same specs run against the built bundle, not the source, so a build step that mangles the component cannot ship unnoticed.',
        'code': r"""npm run build && npx jasmine --config=spec/support/jasmine.dist.json && npm publish""",
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'A client app breaks after a library patch release',
        'why': 'The specs rendered components from source, while the published bundle was built with a different target that downlevelled a private class field into shared state.',
        'fix': 'Run the spec suite twice, once against source and once against the built bundle, and treat a difference between the two as a release blocker.',
      },
      {
        'what': 'Specs pass on the developer machine and fail in CI with "document is not defined"',
        'why': 'The component package was tested in Node where there is no DOM, and the setup helper assumed a browser without saying so.',
        'fix': 'Split the suites explicitly: DOM specs run under Karma, pure logic under Node, and each package declares which runner owns it in its own jasmine config.',
      },
      {
        'what': 'Nobody trusts a red build because the same three specs fail at random',
        'why': 'The specs appended nodes to document.body and never removed them, so assertions on querySelector sometimes found a node from the previous spec.',
        'fix': 'Remove the host node in afterEach and assert within the host element rather than the document, which makes each spec independent of every other.',
      },
    ],
    'question': 'Which layer owns the promise that a component looks right: the computed-style assertion in the suite, or a visual review before the tag, and what happens when the two disagree?',
  },
]

PROJECTS = [
  {
    'title': 'A tested cart and pricing module with no framework at all',
    'brief': 'Build a small cart with items, quantities, a percentage discount, a flat discount and a cap, then cover it with Jasmine specs that run in Node in under a second.',
    'time': 'One evening',
    'stack': 'Node 20, jasmine-npm, plain ES modules',
    'steps': [
      {
        'text': 'Create the project and initialise Jasmine so the runner, the config and a failing example spec exist before any feature code.',
        'code': r"""mkdir cart && cd cart && npm init -y
npm i -D jasmine
npx jasmine init
npx jasmine      # 1 spec, 1 failure: the example proves the runner works""",
        'lang': 'bash',
      },
      {
        'text': 'Write the first spec before the code: an empty cart totals zero. Run it, watch it fail for the right reason, then write the smallest implementation that passes.',
        'code': r"""import { Cart } from '../src/cart.js';

describe('Cart total', () => {
  it('is zero when empty', () => {
    expect(new Cart().total()).toBe(0);
  });
});""",
        'lang': 'js',
      },
      {
        'text': 'Add the discount rules one at a time, with a spec for the interaction of each pair. The order of application is the design decision, so pin it with a spec.',
        'code': r"""it('applies the flat discount after the percentage and before the cap', () => {
  const c = new Cart();
  c.add({ price: 1000 }, 2);            // 2000
  c.percentOff(10);                     // 1800
  c.flatOff(300);                       // 1500
  c.capAt(1400);                        // 1400
  expect(c.total()).toBe(1400);
});""",
        'lang': 'js',
      },
      {
        'text': 'Freeze time for the expiring-offer spec so it does not depend on when it runs, and add a custom matcher for money so failure messages read in rupees.',
        'code': r"""jasmine.clock().install();
jasmine.clock().mockDate(new Date('2026-03-01T10:00:00+05:30'));
expect(cart.total()).toBeRupees(1400);""",
        'lang': 'js',
      },
    ],
    'done': [
      'The suite runs with npx jasmine in under a second',
      'Every discount rule has a spec, and the interaction order is pinned by a spec',
      'Money is asserted in integer minor units, with a custom matcher for readable failures',
      'A reporter prints the slowest three specs at the end of each run',
    ],
    'learn': 'The describe/it model, matchers, custom matchers, the fake clock and the runner config, on a codebase small enough to read in one sitting.',
  },
  {
    'title': 'An HTTP client suite built on spies and a fake clock',
    'brief': 'Take a client that calls an API with retries, a timeout and a token refresh, and test every branch without touching the network.',
    'time': 'One weekend',
    'stack': 'Node 20, jasmine-npm, global fetch stubbed with a spy object',
    'steps': [
      {
        'text': 'Wrap the transport behind a one-method interface so the spec can replace it with a createSpyObj and the client never knows the difference.',
        'code': r"""export class ApiClient {
  constructor({ transport, clock = Date.now, retries = 3 }) { Object.assign(this, { transport, clock, retries }); }
}""",
        'lang': 'js',
      },
      {
        'text': 'Spec the retry ladder with the fake clock: first call rejects, tick past the backoff, second call resolves, and assert both the count and the delay.',
        'code': r"""const transport = jasmine.createSpyObj('transport', ['send']);
transport.send.and.returnValues(Promise.reject(new Error('503')), Promise.resolve({ ok: true }));

jasmine.clock().install();
const p = client.get('/orders');
jasmine.clock().tick(1000);
await p;
expect(transport.send).toHaveBeenCalledTimes(2);""",
        'lang': 'js',
      },
      {
        'text': 'Spec the token refresh exactly once under concurrency: five parallel calls with an expired token must produce one refresh and five retries, not five refreshes.',
        'code': r"""const results = await Promise.all([1,2,3,4,5].map(() => client.get('/orders')));
expect(auth.refresh).toHaveBeenCalledTimes(1);
expect(transport.send).toHaveBeenCalledTimes(10);   // 5 failed + 5 retried""",
        'lang': 'js',
      },
      {
        'text': 'Add the failure specs: a 500 that exhausts retries, a 400 that must not be retried, and a timeout that surfaces as a typed error rather than a hang.',
        'code': r"""await expectAsync(client.get('/orders')).toBeRejectedWithError(RetryExhausted);
expect(transport.send).toHaveBeenCalledTimes(3);
await expectAsync(client.get('/bad')).toBeRejectedWithError(BadRequest);
expect(transport.send).toHaveBeenCalledTimes(1);""",
        'lang': 'js',
      },
    ],
    'done': [
      'No spec makes a network call, and the suite fails if the real fetch is reached',
      'Retry count, backoff timing and give-up behaviour are each pinned by a spec',
      'Concurrent token refresh is proven to happen once',
      'A 400 is proven not to be retried',
    ],
    'learn': 'Spies with callFake and returnValues, argument assertions, the fake clock with promises, and the discipline of asserting error paths.',
  },
  {
    'title': 'A suite health reporter that fails the build',
    'brief': 'Write a Jasmine reporter that names slow specs, flags specs with no expectations, and exits non-zero when the suite crosses a time budget.',
    'time': 'A few hours',
    'stack': 'Node 20, jasmine-npm, a JSON artifact consumed by CI',
    'steps': [
      {
        'text': 'Collect events instead of printing as you go: specDone and jasmineDone give you duration, status and expectation counts, which is enough for every check.',
        'code': r"""const specs = [];
jasmine.getEnv().addReporter({ specDone: (r) => specs.push(r), jasmineDone: report });""",
        'lang': 'js',
      },
      {
        'text': 'Implement the three checks as pure functions so they can be tested by the same suite they police.',
        'code': r"""export const slow = (rows, ms = 500) => rows.filter((r) => r.duration > ms);
export const empty = (rows) => rows.filter((r) => r.status === 'passed' && r.passedExpectations.length === 0);
export const overBudget = (rows, budgetMs = 120000) => rows.reduce((n, r) => n + r.duration, 0) > budgetMs;""",
        'lang': 'js',
      },
      {
        'text': 'Wire the report into the exit code and write a machine-readable artifact, so the CI job can comment on a pull request with the slow list.',
        'code': r"""function report() {
  const out = { slow: slow(specs), empty: empty(specs), over: overBudget(specs) };
  fs.writeFileSync('reports/suite-health.json', JSON.stringify(out, null, 1));
  if (out.empty.length || out.over) process.exitCode = 1;
}""",
        'lang': 'js',
      },
      {
        'text': 'Test the reporter itself with fixture rows, including the case where a spec passes with zero expectations, which is the check most likely to be wrong.',
        'code': r"""it('flags a passed spec with no expectations', () => {
  expect(empty([{ status: 'passed', passedExpectations: [], fullName: 'x' }]).length).toBe(1);
});""",
        'lang': 'js',
      },
    ],
    'done': [
      'A run prints the five slowest specs and any spec that asserted nothing',
      'The process exits non-zero when the suite crosses the time budget',
      'A JSON artifact lands in reports/ for CI to comment with',
      'The reporter has its own specs, including the zero-expectation case',
    ],
    'learn': 'The reporter API, exit codes as a CI contract, and the habit of testing the tooling that tests your code.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'fundamentals', 'practical', 'debugging', 'practical',
  'debugging', 'practical', 'system design', 'system design', 'practical',
]

DIAGRAMS = {
  'concept': {
    'Specs, suites, and the Jasmine lifecycle': {
      'svg': chain([
        {'t': 'Spec file', 's': 'describe and it calls register suites', 'f': 'a syntax error here loses the whole file'},
        {'t': 'Suite tree', 's': 'nested describes, hooks attached to levels', 'f': 'a spec outside any describe still runs, unlabelled'},
        {'t': 'beforeEach', 's': 'outermost suite first, then inward', 'f': 'a throwing hook fails the spec with a fixture error'},
        {'t': 'Spec body', 's': 'expectations record pass or fail', 'f': 'no expectation at all means an automatic pass'},
        {'t': 'afterEach', 's': 'innermost first, spies restored', 'f': 'a leaked timer or spy poisons the next spec'},
        {'t': 'Reporter', 's': 'specDone and jasmineDone events', 'f': 'a silent reporter hides failures from CI'},
        {'t': 'Exit code', 's': 'non-zero when anything failed', 'f': 'a swallowed rejection still exits zero'},
      ]),
      'caption': 'How one spec travels through Jasmine, and the one place each stage can quietly lie to you.',
      'steps': steps(
        ('Spec file', 'Registers suites and specs at load time; nothing runs yet.',
         'A tree of describe blocks with their it children.',
         'A top-level throw during load drops every spec in the file and the report shows zero specs, not a failure.'),
        ('Suite tree', 'Holds the nesting and the hooks that belong to each level.',
         'An ordered list of specs, each carrying its inherited hooks.',
         'A spec declared outside any describe runs with no shared setup and no readable name in the report.'),
        ('beforeEach', 'Builds the fresh fixture the spec needs.',
         'A ready object graph for the spec body.',
         'A hook that throws fails the spec with the fixture stack trace, which is correct and often mistaken for a product bug.'),
        ('Spec body', 'Exercises the unit and records expectations.',
         'Pass or fail per expectation, plus the diff on failure.',
         'A body with no expectation passes, which is the most common green lie in the whole framework.'),
        ('afterEach', 'Returns borrowed state: timers, spies, DOM nodes, database rows.',
         'A clean environment for the next spec.',
         'A fake clock left installed makes the next spec time out in a place that has nothing to do with the cause.'),
        ('Reporter', 'Turns events into something a human or a pipeline reads.',
         'A summary, a stack trace, an artifact file.',
         'A reporter that swallows failures or a runner whose output nobody parses leaves CI green.'),
        ('Exit code', 'The only signal CI actually reads.',
         'Zero for green, non-zero for red.',
         'An unhandled rejection outside a spec can exit zero on some runners, so the process status is worth asserting once.'),
      ),
    },
    'Spies, calls, and restoring behaviour': {
      'svg': chain([
        {'t': 'Code under test', 's': 'calls dependency.charge(payload)', 'f': 'if the dependency is a singleton, the spy leaks'},
        {'t': 'Spy installed', 's': 'spyOn replaces the property, keeps the original', 'f': 'spyOn on a missing property throws immediately'},
        {'t': 'Programmed answer', 's': 'returnValue, callFake, callThrough, throwError', 'f': 'a fake that never rejects hides every error path'},
        {'t': 'Call record', 's': 'count, args, mostRecent, allArgs', 'f': 'a count without arguments passes on the wrong payload'},
        {'t': 'Assertion', 's': 'toHaveBeenCalledWith, jasmine.objectContaining', 'f': 'an over-strict toEqual breaks on every new field'},
        {'t': 'Restore', 's': 'automatic after the spec for spyOn', 'f': 'createSpyObj state persists if you reuse the object'},
      ]),
      'caption': 'A spy is a stand-in that keeps receipts. The receipts are the part that finds bugs.',
      'steps': steps(
        ('Code under test', 'Calls the dependency exactly as production would.',
         'A function call with a payload.',
         'If the dependency is imported as a module singleton, the spy survives into the next spec file and produces failures far from the cause.'),
        ('Spy installed', 'Replaces one property and remembers the original.',
         'A property that records every call and returns whatever you programmed.',
         'spyOn on an undefined property throws a clear error at setup, which is better than a silent no-op; use createSpyObj for interfaces.'),
        ('Programmed answer', 'Decides what the dependency does during this spec.',
         'A value, a rejection, a thrown error, or the real implementation.',
         'A fake that only ever resolves means no spec exercises the failure branch, which is where the production incident lives.'),
        ('Call record', 'Stores every invocation with its arguments and order.',
         'An array of call objects the assertions read.',
         'Asserting only the count passes when the right number of wrong calls happened.'),
        ('Assertion', 'States what the interaction had to look like.',
         'A pass or fail with the expected and actual call shown.',
         'toEqual on the whole payload fails the moment a new field is added, so assert the fields that carry meaning and allow the rest.'),
        ('Restore', 'Gives the original behaviour back.',
         'An object identical to the one before the spec.',
         'Spies created with createSpyObj are yours to manage; reuse one across specs and the call counts accumulate silently.'),
      ),
    },
    'Asynchronous specs: done, promises, and async await': {
      'svg': chain([
        {'t': 'Spec starts', 's': 'sync body, done parameter, or a returned promise', 'f': 'a done parameter with no call hangs until the timeout'},
        {'t': 'Async work', 's': 'timer, network, promise chain', 'f': 'work started but not returned is abandoned'},
        {'t': 'Settles', 's': 'resolve or reject, or done() called', 'f': 'a rejection with no handler fails an unrelated spec'},
        {'t': 'Expectations', 's': 'run inside the awaited continuation', 'f': 'expectations after the spec ended are invisible'},
        {'t': 'Timeout guard', 's': 'DEFAULT_TIMEOUT_INTERVAL, 5s by default', 'f': 'a slow network turns into a mystery timeout'},
        {'t': 'Result', 's': 'pass, fail with the real stack, or timeout', 'f': 'a timeout message hides the original error'},
      ]),
      'caption': 'Three async styles, one contract: Jasmine must know when the spec is finished.',
      'steps': steps(
        ('Spec starts', 'Chooses the async style for this spec.',
         'Either a synchronous run, a done callback, or a promise back to the runner.',
         'Declaring done and never calling it makes the spec hang until the timeout, which reads as a slow test rather than a bug.'),
        ('Async work', 'Does the thing being tested.',
         'A pending promise or a scheduled callback.',
         'Work started and not returned or awaited is abandoned; the spec passes and the assertion runs after the report is printed.'),
        ('Settles', 'Completes the promise or calls done.',
         'Control returns to the spec body or to the runner.',
         'A rejected promise with no catch surfaces as a global rejection and can be blamed on whichever spec happens to be running.'),
        ('Expectations', 'Assert on the resolved value.',
         'Pass or fail recorded against this spec.',
         'Expectations placed after the point where the spec already returned never count, which is how async specs end up proving nothing.'),
        ('Timeout guard', 'Bounds how long the runner will wait.',
         'A timeout failure attributed to the spec.',
         'The default is five seconds; a real network call inside a spec turns a unit suite into a slow, flaky integration suite.'),
        ('Result', 'Reports the outcome with a stack trace.',
         'A green or red spec with the line that failed.',
         'A timeout message shows where the runner gave up, not where the code broke, so log the last awaited step before raising the limit.'),
      ),
    },
  },
}

VIDEOS = {
  'Specs, suites, and the Jasmine lifecycle': {
    'id': 'nH1Amt_JHLg', 'title': 'Jasmine: BDD Style JavaScript Testing Hello World',
    'channel': 'Chris McNabb', 'length': '7:46', 'views': '8,538',
    'why': 'A short walk from an empty page to a passing describe/it pair, which is exactly the first hour of learning Jasmine.',
  },
  'Matchers and asymmetric equality': {
    'id': 'XR31AC5s2R8', 'title': 'Part 6 - Jasmine Specs with Expect and Match for Protractor',
    'channel': 'Execute Automation', 'length': '4:58', 'views': '10,015',
    'why': 'Walks through expect with the common matchers on strings and arrays, including the ones people confuse with toEqual.',
  },
  'Setup and teardown with beforeEach and afterEach': {
    'id': 'RP2wLIxGzvk', 'title': 'Part 14- BeforeEach and AfterEach Jasmine functions',
    'channel': 'The DotNet Office', 'length': '11:09', 'views': '7,539',
    'why': 'Shows the hook order in a live run, which is the part that is hard to believe from documentation alone.',
  },
  'Spies, calls, and restoring behaviour': {
    'id': 'x2g9tZfPjSQ', 'title': 'Angular Unit Testing - Introduction to Jasmine Spies',
    'channel': 'Angular University', 'length': '9:44', 'views': '28,928',
    'why': 'Covers spyOn, returnValue and callThrough with the call-record assertions, in the framework where most people meet Jasmine.',
  },
  'Asynchronous specs: done, promises, and async await': {
    'id': 'fTdgNeMbF5I', 'title': 'Asynchronous Angular Component Testing - Understanding Jasmine done()',
    'channel': 'Angular University', 'length': '8:34', 'views': '7,898',
    'why': 'The clearest explanation of why done exists and what breaks when a spec returns before the promise settles.',
  },
  'Time control with jasmine clock': {
    'id': 'aneQh5DgboE', 'title': 'Day 4 - Time Travel with Fake Timers - JavaScript Testing for Beginners',
    'channel': 'Marc Littlemore', 'length': '14:50', 'views': '2,153',
    'why': 'Fake timers explained with the same install, tick and uninstall shape jasmine.clock uses, including the promise-draining gotcha.',
  },
  'Custom matchers, equality testers, and reporters': {
    'id': '-_3cs1CuOKU', 'title': 'What is Custom Matcher. How to create our own matcher',
    'channel': 'Leela Web Dev', 'length': '8:30', 'views': '1,664',
    'why': 'Builds a matcher from scratch with the compare function and message, which is the whole API in practice.',
  },
  'Running Jasmine: Karma, Node, and CI': {
    'id': '4nMn02rSS4I', 'title': 'Code Coverage | Angular | Jasmine | Karma Unit Testing',
    'channel': 'Rudra Tech 2014', 'length': '5:53', 'views': '7,990',
    'why': 'Shows the runner wiring and the coverage report that a CI job reads, which is where a suite becomes a gate.',
  },
}
