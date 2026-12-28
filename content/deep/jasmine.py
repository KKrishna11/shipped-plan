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
    {
      'name': 'Focused and excluded specs, and the suite that quietly shrinks',
      'body': 'fit and fdescribe mark a spec or a suite as focused, xit and xdescribe mark one as excluded, and the pair behaves in a way that can hide a whole suite. When any focused spec exists, Jasmine runs only those, so a leftover fdescribe on a branch turns a thousand-spec run into three green specs and nothing in the output shouts about it. Excluded specs report as pending, which is honest for a deliberate skip with a reason and dishonest as a way to make a red build green. The control that works is a check in CI that fails on a focused spec, not a rule in a document nobody reads. Keep the reason inside the excluded spec description, because a skip without a reason is a decision the next person cannot review.',
      'code': r"""describe('Pricing', () => {
  fit('runs alone: every other spec in the run is skipped', () => {
    expect(priceOf(100, 0.1)).toBe(90);
  });

  it('does not run while a focused spec exists', () => {
    expect(priceOf(100, 0)).toBe(100);
  });

  xit('is pending, and the reason is in the description', () => {
    expect(priceOf(100, 0.25)).toBe(80);
  });
});

// the guard that belongs in CI: a focused spec is a bug, not a convenience
const fs = require('fs');
const path = require('path');

describe('suite hygiene', () => {
  it('has no focused specs', () => {
    const dir = path.join(__dirname, '..', 'spec');
    const focused = fs.readdirSync(dir)
      .filter((f) => f.endsWith('.spec.js'))
      .filter((f) => /\b(fdescribe|fit)\s*\(/.test(fs.readFileSync(path.join(dir, f), 'utf8')));
    expect(focused).toEqual([]);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'The spec context object, and why arrow functions break it',
      'body': 'Every spec runs with its own this, a fresh object that the beforeEach hooks and the spec body share. Setting this.cart in a beforeEach and reading it in the spec is the original Jasmine idiom for shared setup, and because the context is per spec, nothing leaks between specs. Arrow functions have no this of their own, so a describe or it written as an arrow reads the enclosing module this, which is undefined in strict mode and an empty exports object in a CommonJS module. The symptom is a TypeError on the first property write, or worse, a property set on a shared object that every spec then sees. Either write function callbacks when you use this, or declare a let in the describe closure, which most teams prefer today because it makes the sharing visible in the code.',
      'code': r"""describe('with the spec context', function () {
  beforeEach(function () {
    this.cart = new Cart();
    this.cart.add({ sku: 'TEA-01', price: 250 }, 2);
  });

  it('sees the setup', function () {
    expect(this.cart.total()).toBe(500);
  });

  it('gets its own context', function () {
    expect(this.cart.items.length).toBe(1);   // not 2: the context is per spec
  });
});

describe('with an arrow, which is the trap', () => {
  let cart;

  beforeEach(() => {
    // this is the module this, so this.cart is shared or undefined
    cart = new Cart();
  });

  it('shares a closure variable instead', () => {
    expect(cart.total()).toBe(0);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'beforeAll, shared expensive setup, and the isolation debt',
      'body': 'beforeEach gives every spec its own state and costs one setup per spec. beforeAll runs once for the suite, which is what you want for a database connection, a compiled template or a fixture that takes a second to build. The price is shared mutable state: a spec that changes the shared object changes it for every later spec, and the failure moves depending on order. The rule that keeps this honest is that beforeAll may create things but a spec may not mutate them; if a spec needs a change, it copies first. A failure inside beforeAll fails every spec in the suite, which is correct, and it is also why a beforeAll that touches the network turns one flaky request into a hundred red specs.',
      'code': r"""describe('ReportRenderer', () => {
  let renderer;
  let template;              // expensive, built once for the suite

  beforeAll(async () => {
    template = await compileTemplate('report.hbs');
  });

  beforeEach(() => {
    renderer = new ReportRenderer(template);   // cheap, per spec
  });

  it('renders the title', () => {
    expect(renderer.render({ title: 'Q1' })).toContain('Q1');
  });

  it('does not mutate the shared template', () => {
    const copy = { ...template, partials: { ...template.partials } };
    copy.partials.footer = 'changed';
    expect(template.partials.footer).not.toBe('changed');
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Random order, the seed, and an order-dependent failure',
      'body': 'Jasmine shuffles spec order by default in current versions and prints the seed it used, so an order-dependent failure can be replayed by passing that seed back. This is the most useful debugging feature in the framework, because order dependence is invisible in a suite that always runs the same way. A suite that passes alone and fails together has hidden shared state: a module-level cache, a fake clock left installed, a spy not restored, or a fixture an earlier spec mutated. The fix is to remove the coupling rather than to pin the order, because pinning the order turns a real bug into a schedule. Put the seed from the failing CI run in the ticket, since it is the only record of the exact sequence that broke.',
      'code': r"""// spec/support/jasmine.json
// {
//   "spec_dir": "spec",
//   "spec_files": ["**/*.spec.js"],
//   "helpers": ["helpers/**/*.js"],
//   "random": true
// }

// the run prints its seed, and the same seed replays the order
// npx jasmine --seed=42819

describe('LeakCheck', () => {
  let cache;

  beforeEach(() => { cache = new Map(); });   // per spec, so order cannot matter

  it('starts empty', () => {
    expect(cache.size).toBe(0);
  });

  it('does not see the previous spec', () => {
    cache.set('a', 1);
    expect(cache.size).toBe(1);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Partial matching: any, objectContaining, arrayContaining',
      'body': 'A full toEqual on a large object fails for reasons that have nothing to do with the behaviour under test, so Jasmine ships asymmetric matchers that match a shape. jasmine.any(Number) accepts any number, jasmine.objectContaining accepts an object with at least those keys, jasmine.arrayContaining accepts an array with at least those elements, and jasmine.stringMatching matches a pattern. They compose, so an objectContaining inside an arrayContaining is a readable way to assert that a list contains one entry of a given shape. The trade is precision. A partial match on a response hides a field the caller depends on, so use one where the rest of the value is genuinely irrelevant, such as a timestamp or a generated id, and assert the fields that matter explicitly.',
      'code': r"""const order = {
  id: 'ord_42',
  createdAt: '2026-01-02T03:04:05Z',
  total: 1250,
  lines: [{ sku: 'TEA-01', qty: 2 }, { sku: 'MUG-02', qty: 1 }],
};

expect(order).toEqual(jasmine.objectContaining({ id: 'ord_42', total: 1250 }));
expect(order.createdAt).toEqual(jasmine.any(String));
expect(order.lines).toEqual(
  jasmine.arrayContaining([jasmine.objectContaining({ sku: 'MUG-02' })]));
expect(order.id).toEqual(jasmine.stringMatching(/^ord_/));

// a partial match still checks the fields it names
expect(order).toEqual(jasmine.objectContaining({ total: 9999 }));   // fails: 1250

// a full match is what catches a new field the caller depends on
expect(Object.keys(order).sort()).toEqual(['createdAt', 'id', 'lines', 'total']);""",
      'lang': 'js',
    },
    {
      'name': 'createSpyObj, spyOnProperty, and spying on a module export',
      'body': 'spyOn needs an object that already has the property, which is fine for a method on a service and awkward for a getter or an imported function. jasmine.createSpyObj builds a whole double from a list of names or from an object of return values, which is what you want for a dependency with five methods where the spec uses two. spyOnProperty replaces a getter or a setter and returns a spy, which is how you fake a read-only property such as a flag or a computed length. An ES module export imported as a live binding cannot be replaced with spyOn, so the design that stays testable is to pass the dependency in rather than import it inside the function that uses it. A double that needs five methods is usually a class with five responsibilities.',
      'code': r"""// a whole double, with a return value per method
const gateway = jasmine.createSpyObj('gateway', {
  charge: Promise.resolve({ id: 'ch_1' }),
  refund: Promise.resolve({ id: 're_1' }),
});

const service = new PaymentService(gateway);
await service.pay({ amount: 500 });

expect(gateway.charge).toHaveBeenCalledWith({ amount: 500 });
expect(gateway.refund).not.toHaveBeenCalled();

// a property spy, for a getter you do not control
class Wallet {
  get offset() { return 0; }
}
const wallet = new Wallet();
spyOnProperty(wallet, 'offset', 'get').and.returnValue(500);
expect(wallet.offset).toBe(500);

// a bare spy, when there is no object to attach it to
const onDone = jasmine.createSpy('onDone');
run(onDone);
expect(onDone.calls.count()).toBe(1);""",
      'lang': 'js',
    },
    {
      'name': 'expectAsync, and the expectation that never runs',
      'body': 'expectAsync turns a promise into an assertion you can await, which is the only clean way to assert a rejection without a try/catch that can swallow a pass. toBeResolved, toBeResolvedTo, toBeRejected, toBeRejectedWith and toBeRejectedWithError cover the useful cases, and each one fails the spec when the promise settles the other way. The subtler bug is an expectation inside a then callback that never runs: if the spec does not return or await the promise, Jasmine finishes the spec immediately, the callback is still pending, and the spec passes without ever checking anything. Jasmine will not warn you. Either await the promise and assert after it, or hand the promise to expectAsync so the assertion is the thing the spec waits on.',
      'code': r"""it('rejects an empty order', async () => {
  await expectAsync(placeOrder({ lines: [] }))
    .toBeRejectedWithError(ValidationError, /needs a line/);
});

it('resolves with a total', async () => {
  await expectAsync(placeOrder({ lines: [{ sku: 'TEA-01', price: 250, qty: 2 }] }))
    .toBeResolvedTo(jasmine.objectContaining({ total: 500 }));
});

// the silent pass: nothing returns or awaits the promise
it('is a spec that cannot fail', () => {
  placeOrder({ lines: [] }).then(() => {
    expect(true).toBe(false);      // never runs before the spec ends
  });
});

// the same test, written so the failure is visible
it('is the same test, written so it can fail', async () => {
  await expectAsync(placeOrder({ lines: [] })).toBeRejected();
});""",
      'lang': 'js',
    },
    {
      'name': 'fail() and pending(): failing on purpose and recording a gap',
      'body': 'fail takes a message and marks the spec failed, which is what you reach for inside a callback or a catch where an expectation would read badly. pending takes a reason and marks the spec pending, which is the honest way to record work that is not written yet: the suite stays green, the report shows the gap, and the reason appears in the output. The two get confused with each other and with commenting a spec out. A pending spec is a decision someone can review, and a commented-out spec is a decision nobody can see. A spec that has been pending for two years is a feature nobody finished, so the report is also the place to notice that.',
      'code': r"""it('does not fire the callback early', () => {
  let called = false;
  setTimeout(() => { called = true; }, 10);
  if (called) fail('the timeout should not have fired yet');
  expect(called).toBe(false);
});

it('has not been written yet', () => {
  pending('waiting on the refund API to expose a status field');
  expect(refundStatus('re_1')).toBe('pending');
});

// the report shows two pending specs, so the gap is visible
// npx jasmine
// Pending:
//   1) Refunds has not been written yet
//      waiting on the refund API to expose a status field""",
      'lang': 'js',
    },
    {
      'name': 'The fake clock: what it replaces and what it does not',
      'body': 'jasmine.clock().install() replaces setTimeout, setInterval, clearTimeout, clearInterval and Date with fakes, and tick advances the fake time and runs whatever became due. What it does not fake is a promise: microtasks still run, so a spec that mixes tick with await can observe an order it did not expect. Install it in a beforeEach and uninstall it in an afterEach, because a clock left installed makes every later spec in the file see a frozen Date, which is an order-dependent failure with a very confusing symptom. mockDate pins new Date and Date.now without touching timers, which is usually enough for a formatting bug and much less invasive than a full clock.',
      'code': r"""describe('Debouncer', () => {
  beforeEach(() => { jasmine.clock().install(); });
  afterEach(() => { jasmine.clock().uninstall(); });

  it('waits for the quiet period', () => {
    const calls = [];
    const debounced = debounce((v) => calls.push(v), 300);

    debounced('a');
    debounced('ab');
    jasmine.clock().tick(299);
    expect(calls).toEqual([]);
    jasmine.clock().tick(1);
    expect(calls).toEqual(['ab']);
  });

  it('pins the date without touching timers', () => {
    jasmine.clock().mockDate(new Date('2026-01-31T23:59:00Z'));
    expect(monthEndLabel(new Date())).toBe('31 Jan 2026');
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'DOM specs: fixtures, resetting the document, and what jsdom cannot tell you',
      'body': 'Jasmine runs in a browser or in Node with a DOM, and either way the document is shared between the specs in a file. A fixture appended in one spec is still there in the next, so a query that finds two elements in a shuffled run and one in a fresh run is a test bug, not an application bug. Build the fixture in beforeEach, remove it in afterEach, and keep it small enough to read. In a browser runner the fixture is real HTML, so a layout question can be answered; in jsdom it is a parser and an API with no layout, so assert on structure and attributes and measure nothing. Remove the listeners you attached, because a handler holding a detached node keeps it alive for the rest of the run.',
      'code': r"""describe('OrderList', () => {
  let root;

  beforeEach(() => {
    root = document.createElement('div');
    root.innerHTML = '<ul id="orders"><li data-id="1">One</li></ul>';
    document.body.appendChild(root);
  });

  afterEach(() => {
    root.remove();                 // the document is shared between specs
  });

  it('marks a row as selected on click', () => {
    const list = new OrderList(root.querySelector('#orders'));
    const stop = list.bind();

    root.querySelector('[data-id="1"]').click();

    expect(root.querySelector('[data-id="1"]').className).toContain('selected');
    stop();
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Testing an HTTP call without a network',
      'body': 'A spec that calls a real server fails when the network does and runs a hundred times slower than one that does not. The better fix is to inject the client: a class that takes a fetch function or an http object can be given a spy, and the spec then asserts on the request the code tried to make. The other is to intercept the transport with jasmine-ajax, which replaces XMLHttpRequest and lets a spec stub a URL with a status and a body. jasmine-ajax does not intercept fetch, so a codebase on fetch needs the injected client or a spy on the global. Either way assert the error path, because a 500 response is the half of the client nobody tests until it happens in production.',
      'code': r"""class OrdersApi {
  constructor(http) { this.http = http; }
  async list() {
    const res = await this.http('/api/orders');
    if (!res.ok) throw new Error('orders failed: ' + res.status);
    return res.json();
  }
}

describe('OrdersApi', () => {
  it('returns the parsed body', async () => {
    const http = jasmine.createSpy('http').and.returnValue(
      Promise.resolve({ ok: true, json: () => Promise.resolve([{ id: 1 }]) }));

    await expectAsync(new OrdersApi(http).list()).toBeResolvedTo([{ id: 1 }]);
    expect(http).toHaveBeenCalledWith('/api/orders');
  });

  it('turns a 500 into an error', async () => {
    const http = jasmine.createSpy('http').and.returnValue(
      Promise.resolve({ ok: false, status: 500, json: () => Promise.resolve({}) }));

    await expectAsync(new OrdersApi(http).list()).toBeRejectedWithError(/500/);
  });
});""",
      'lang': 'js',
    },
    {
      'name': 'Coverage, CI reporting, and what a green suite does not prove',
      'body': 'Coverage tells you which lines ran, not which behaviours were checked, so a suite at ninety percent can still miss the case that costs money. Use it to find dead code and unvisited error paths, not as a target, because a target produces specs that execute lines and assert nothing. For CI, a reporter is what turns a run into evidence: the spec reporter for a human log, a JUnit XML reporter for the build system, and a summary that names the slowest specs. Watch duration early, because a suite that grows past a few minutes gets skipped, and a skipped suite is worse than a small one. The number worth tracking is how many specs have never failed, not the percentage of lines that ran.',
      'code': r"""// spec/support/reporter.js: a helper that names the slowest specs
class SlowSpecReporter {
  constructor(thresholdMs = 200) {
    this.thresholdMs = thresholdMs;
    this.slow = [];
  }
  specDone(result) {
    if (result.status === 'passed' && result.duration > this.thresholdMs) {
      this.slow.push([result.fullName, result.duration]);
    }
  }
  jasmineDone() {
    this.slow.sort((a, b) => b[1] - a[1]);
    for (const [name, ms] of this.slow.slice(0, 5)) {
      console.log(ms + 'ms  ' + name);
    }
  }
}

// spec/support/jasmine.json
// { "helpers": ["helpers/**/*.js", "support/reporter.js"], "random": true }
jasmine.getEnv().addReporter(new SlowSpecReporter(200));""",
      'lang': 'js',
    },
    {
      'name': 'Jasmine and Jest: the differences that matter in a migration',
      'body': 'Jest started as a layer over Jasmine and has diverged, so the vocabulary transfers and the details do not. jest.fn() replaces jasmine.createSpy(), jest.spyOn replaces spyOn, useFakeTimers with advanceTimersByTime replaces the clock, and jest.mock replaces a module, which Jasmine has no built in answer for. Jest adds snapshots and a jsdom environment by default; Jasmine adds nothing you did not ask for, which is why Angular still defaults to it. The expectations look alike and behave alike in the common cases: toBe is identity and toEqual is structural in both. The part of a migration that is not mechanical is module mocking, because it changes what a spec is able to reach.',
      'code': r"""// Jasmine
const spy = jasmine.createSpy('send').and.returnValue(1);
spyOn(service, 'send').and.callThrough();
jasmine.clock().install();
jasmine.clock().tick(1000);
await expectAsync(promise).toBeRejectedWithError(/boom/);

// Jest: the same five ideas under different names
const spy2 = jest.fn(() => 1);
jest.spyOn(service, 'send');
jest.useFakeTimers();
jest.advanceTimersByTime(1000);
await expect(promise).rejects.toThrow(/boom/);""",
      'lang': 'js',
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
    {
      'title': 'Leaving a focused spec in the branch',
      'wrong': """fit('works on my machine', () => { ... }) committed and merged""",
      'right': """no focused specs in the tree, enforced by a spec that greps the suite""",
      'why': 'One focused spec turns the whole run into that spec, so the build stays green while every other behaviour goes unchecked. You catch it with a hygiene spec in CI rather than with a review habit, because the green build is exactly what stops anyone looking.'},
    {
      'title': 'Using an arrow function for a spec that needs the context',
      'wrong': """beforeEach(() => { this.cart = new Cart(); });""",
      'right': """beforeEach(function () { this.cart = new Cart(); });""",
      'why': 'An arrow has no this of its own, so the write lands on the module object or throws on undefined, and the spec that reads this.cart fails for a reason that reads like a missing setup. You catch it by using a closure variable instead, which makes the sharing visible and cannot be broken by an arrow.'},
    {
      'title': 'Mutating a beforeAll fixture inside a spec',
      'wrong': """beforeAll(() => { items = []; }); it('adds', () => { items.push(1); });""",
      'right': """build the shared object once, copy it in beforeEach, mutate the copy""",
      'why': 'The mutation survives into every later spec, so the failure depends on order and moves when the suite is shuffled. You catch it by running with a seed that puts the mutating spec first, which is also the fastest way to prove the leak exists.'},
    {
      'title': 'Pinning the order to fix a flaky suite',
      'wrong': """"random": false, because the suite only passes in one order""",
      'right': """find the shared state the order exposes, and remove it""",
      'why': 'A suite that needs a fixed order has a real bug that production will find in a different order, and pinning it hides the bug behind a config line. You catch it by running with the seed from the failing CI run and reading which spec ran first.'},
    {
      'title': 'Matching a whole response with toEqual',
      'wrong': """expect(response).toEqual({ id: 'ord_42', createdAt: expect.anything(), total: 1250 });""",
      'right': """expect(response).toEqual(jasmine.objectContaining({ id: 'ord_42', total: 1250 }));""",
      'why': 'A full match fails on a timestamp or a generated id, and the fix people reach for is deleting the assertion rather than narrowing it. You catch it by naming the fields the behaviour depends on and matching exactly those.'},
    {
      'title': 'Spying on an imported module binding',
      'wrong': """import * as api from './api.js'; spyOn(api, 'get');""",
      'right': """pass the client into the function or class, and spy on the argument""",
      'why': 'A live module binding is read only from the importer, so the spy either throws or replaces a copy nothing calls. You catch it when the spy records zero calls while the real network call clearly happened, and the fix is a constructor parameter rather than a cleverer spy.'},
    {
      'title': 'An expectation inside a then callback that never runs',
      'wrong': """it('checks', () => { load().then(() => { expect(x).toBe(1); }); });""",
      'right': """it('checks', async () => { await expectAsync(load()).toBeResolved(); expect(x).toBe(1); });""",
      'why': 'Jasmine finishes the spec as soon as the synchronous body returns, so the callback runs after the report and the assertion never counts. You catch it by making the spec return or await the promise, which is also the only way the failure has somewhere to land.'},
    {
      'title': 'Using fail() where an expectation belongs',
      'wrong': """if (result !== 3) fail('wrong');""",
      'right': """expect(result).toBe(3);""",
      'why': 'The failure message carries no expected or actual value, so the next person has to reproduce it to learn anything. You catch it by reserving fail for the branch an expectation cannot express, such as a callback that must never be called.'},
    {
      'title': 'Leaving the fake clock installed',
      'wrong': """jasmine.clock().install() inside one spec, with no uninstall""",
      'right': """install in beforeEach, uninstall in afterEach""",
      'why': 'Every later spec in the file sees a frozen Date and pending timers that never fire, which looks like a broken date helper rather than a leaked clock. You catch it by pairing the two calls in the same describe, so the install and the uninstall are impossible to separate in review.'},
    {
      'title': 'Leaving a DOM fixture in the document',
      'wrong': """document.body.appendChild(root) with no cleanup""",
      'right': """remove the fixture in afterEach, or replace the body content""",
      'why': 'The next spec queries a document that already contains the previous fixture, so a count is one too high and the failure depends on order. You catch it by asserting a count in a spec that runs after another, which is exactly the case a shuffled run finds for you.'},
    {
      'title': 'Letting a unit spec call a real server',
      'wrong': """await fetch('http://localhost:8080/api/orders') inside a unit spec""",
      'right': """inject a client, and stub it with a spy that returns a response""",
      'why': 'The spec needs a server, a port and a network, so it fails on a laptop with nothing running and takes seconds instead of milliseconds. You catch it by grepping the spec directory for a URL, which finds the dependency before it becomes a flaky CI job.'},
    {
      'title': 'Chasing a coverage number',
      'wrong': """specs that call a function and assert nothing, to raise the percentage""",
      'right': """specs that assert the error paths and the boundaries, whatever the percentage says""",
      'why': 'Coverage measures lines executed, so a suite can reach a high number while checking almost nothing, and the number makes everyone stop looking. You catch it by reading a few new specs for their assertions rather than their count.'},
    {
      'title': 'Assuming a Jest idiom works in Jasmine',
      'wrong': """jest.fn(), jest.mock() or expect(p).rejects inside a Jasmine suite""",
      'right': """jasmine.createSpy, an injected dependency, and expectAsync""",
      'why': 'The globals do not exist, so the spec fails at the first line with a ReferenceError that reads like a config problem. You catch it in review, and in a migration by moving one file at a time rather than renaming across the tree.'},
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
    {
      'q': 'What do fit and xit do, and why is a focused spec dangerous in CI?',
      'a': 'fit and fdescribe focus the run on those specs, so everything else is skipped while the build reports success. xit and xdescribe exclude a spec and report it as pending. I treat a focused spec as a bug and fail the build on one, because the green tick is what stops anyone noticing that coverage collapsed.'},
    {
      'q': 'What is this inside a spec, and why do arrow functions break it?',
      'a': 'It is a per-spec context object shared by the beforeEach hooks and the spec body, which is how the older Jasmine idiom passes setup along. An arrow function has no this of its own, so it reads the module this instead, which is undefined in strict mode and shared in CommonJS. I use a closure variable in the describe block, which is explicit and immune to that mistake.'},
    {
      'q': 'When do you accept a beforeAll instead of a beforeEach?',
      'a': 'When the setup is expensive and read only, such as a compiled template, a schema migration or a connection. The moment a spec mutates the shared object the isolation is gone, so the rule is that beforeAll creates and specs copy. A failure in beforeAll fails the whole suite, which is correct but also why it should not do network work.'},
    {
      'q': 'A spec passes alone and fails in the suite. How do you find the cause?',
      'a': 'Run with the seed from the failing run, which replays the order, then read which spec ran before the failure. The usual suspects are a module-level cache, an installed fake clock, a spy that was not restored, or a DOM fixture left behind. I fix the leak rather than pinning the order, because a suite that needs an order is a suite hiding a bug.'},
    {
      'q': 'When do you use objectContaining instead of toEqual?',
      'a': 'When part of the value is genuinely not the subject of the test, such as a timestamp, a generated id or a large nested object. I name the fields the behaviour depends on and match those, because a partial match on a response will not notice a field the caller needs going missing.'},
    {
      'q': 'What is createSpyObj for, and what does a double with five methods tell you?',
      'a': 'It builds a whole double from a list of method names or from an object of return values, which saves a chain of spyOn calls for a dependency with several methods. Five methods usually means the class has five responsibilities and the code under test is doing too much, which is a design signal rather than a testing problem.'},
    {
      'q': 'How do you assert a rejected promise, and what is the trap?',
      'a': 'With expectAsync and toBeRejected, toBeRejectedWith or toBeRejectedWithError, awaited so the spec waits for the result. The trap is an expectation inside a then callback on a spec that does not return the promise: the spec finishes first and passes without checking anything. Returning or awaiting the promise is the whole fix.'},
    {
      'q': 'What does the fake clock replace, and what does it not?',
      'a': 'It replaces setTimeout, setInterval, the clear functions and Date, and tick runs whatever became due. It does not fake promises, so microtasks still run and a spec mixing tick with await can see an unexpected order. mockDate is the lighter tool when only the date matters.'},
    {
      'q': 'How do you keep DOM specs independent?',
      'a': 'Build a small fixture in beforeEach, remove it in afterEach, and never rely on what an earlier spec left in the document. In jsdom I assert on structure and attributes and never on layout, because there is no layout engine. Any listener I attach gets removed, since a handler holding a detached node keeps it alive.'},
    {
      'q': 'How do you test code that makes an HTTP call?',
      'a': 'Inject the client and give the spec a spy that returns a response, then assert both the request that was attempted and how the code handles a bad status. That keeps the spec fast and offline, and it forces the error path to be tested. jasmine-ajax is the fallback for code that uses XMLHttpRequest directly, and it does not intercept fetch.'},
    {
      'q': 'What does coverage prove, and what does it not?',
      'a': 'It proves which lines executed. It says nothing about whether an assertion would have caught a change, so a suite can be at ninety percent and still miss the boundary that matters. I use it to find dead code and unvisited error paths, and I never set it as a target, because a target produces specs that run code and assert nothing.'},
    {
      'q': 'How do you keep a suite fast as it grows?',
      'a': 'Report duration per spec, delete or rewrite the slow ones, and keep unit specs free of the network and the filesystem. A suite that takes minutes gets skipped, and a skipped suite is worse than a small one. The other lever is a shared expensive fixture in beforeAll, used read only, so the cost is paid once rather than per spec.'},
    {
      'q': 'What changes if the team moves from Jasmine to Jest?',
      'a': 'Mostly vocabulary: jest.fn for createSpy, spyOn the same, fake timers with advanceTimersByTime, and rejects or resolves instead of expectAsync. The substantive change is module mocking, which Jasmine cannot do, so specs that relied on injection can reach further. I would migrate file by file and keep the assertions, since toBe and toEqual mean the same thing in both.'},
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
  'practical', 'fundamentals', 'practical', 'debugging', 'practical',
  'practical', 'practical', 'debugging', 'practical', 'practical',
  'practical', 'practical', 'practical',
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
