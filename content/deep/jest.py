from diagrams import chain, steps

PAGE = {
  'title': 'Jest',
  'standfirst': 'Jest is a JavaScript test runner that ships assertions, mocks, snapshots and coverage in one dependency. Learn what each part actually does, and the failure messages that tell you which part you got wrong.',
  'what': {
    'plain': 'Jest runs JavaScript and TypeScript tests. One install gives you a runner that finds test files, an assertion library built on expect, a module mocking system that can replace an import, fake timers, snapshot files, and a coverage report. It runs each test file in its own sandboxed environment with its own module registry, so a mock in one file cannot leak into another. Jest came out of Facebook in 2014 for React, and it became the default for front-end projects; Vitest now competes with it on speed for ES-module projects, but the API and the mental model are nearly the same.',
    'picture': 'You write a file called cart.test.js. Jest finds it by pattern, transforms it if it uses JSX or TypeScript, runs it in a worker, and gives each test its own fresh module registry. beforeEach builds the fixture, the test calls the code, expect records pass or fail, and a snapshot writes or compares a file on disk. At the end you get a summary, a coverage table, and an exit code that CI reads. A failing test prints the assertion, the expected value and the received value, which is usually enough to name the bug.',
    'aside': 'The part that surprises people is the module registry: jest.mock changes what an import returns inside one test file, and nowhere else. That is a feature, and it is also why a mock can appear to do nothing at all.',
  },
  'why': {
    'problem': 'A front-end codebase has components that fetch, format dates, read local storage and render conditionally. Testing any of it by hand in a browser is slow and unrepeatable, and testing it by clicking through a real backend is flaky. Jest gives a fast, deterministic place to state what a function or a component does, with the network, the clock and the storage replaced by something the test controls. It also gives a shared vocabulary: expect, mock, spyOn and snapshot mean the same thing in every JavaScript codebase that uses it.',
    'before': 'Before Jest, a JavaScript project assembled a runner (Mocha), an assertion library (Chai), a mocking library (Sinon), a coverage tool (Istanbul) and a transformer (Babel). Each had its own configuration and its own failure output. Jest bundled all of it, added a jsdom environment so components could be tested without a browser, and made the whole thing work with no configuration for a typical project. The cost of that convenience is a large dependency and a set of defaults, such as fake timers in some versions and snapshot files, that teams inherit without choosing.',
    'aside': 'Jest is not a browser. A test that passes in jsdom can still fail in Safari, because jsdom implements the DOM, not a rendering engine.',
  },
  'concepts': [
    {
      'name': 'The Jest test runner: test, describe, and the CLI',
      'body': 'test (or it) declares a case, describe groups them, and beforeEach, afterEach, beforeAll and afterAll run hooks. Jest discovers files matching testMatch, runs each file in a worker with its own module registry, and reports per test. The CLI is where most of the daily value is: a path filter runs one file, -t filters by test name, --watch reruns on change, --onlyChanged runs what a git diff touches. A test file should be independent of every other, which Jest enforces by isolation rather than by discipline.',
      'code': r"""// cart.test.js
describe('Cart', () => {
  let cart;
  beforeEach(() => { cart = new Cart(); });

  test('starts empty', () => {
    expect(cart.items).toHaveLength(0);
  });

  test.each([[1, 250], [2, 500]])('adds %i item(s) for %i', (qty, total) => {
    cart.add({ sku: 'TEA-01', price: 250 }, qty);
    expect(cart.total()).toBe(total);
  });
});

// npx jest cart.test.js
// npx jest -t "starts empty"
// npx jest --watch --onlyChanged""",
      'lang': 'js',
    },
    {
      'name': 'Matchers: toBe, toEqual, and snapshot testing',
      'body': 'toBe is Object.is: right for primitives and identity, wrong for objects. toEqual compares structure; toStrictEqual also checks class and undefined keys. toMatchObject asserts a subset, which keeps a test alive when unrelated fields are added. toHaveBeenCalledWith works with mock functions. Snapshots serialise a value to a file and compare it next run: powerful for large rendered trees, dangerous as a substitute for an assertion, because a snapshot asserts everything and therefore usually nothing in particular. Use inline snapshots for small values and delete any snapshot file nobody reviews.',
      'code': r"""expect(cart.total()).toBe(500);                              // number
expect(cart.items).toEqual([{ sku: 'TEA-01', qty: 2 }]);
expect(order).toMatchObject({ status: 'placed' });            // subset
expect(price).toBeCloseTo(1179.0, 2);                         // floats
expect(() => cart.add(null)).toThrow(/item/i);

// snapshot: small, reviewed, inline
expect(renderBadge({ count: 3 })).toMatchInlineSnapshot(`"<span>3</span>"`);""",
      'lang': 'js',
    },
    {
      'name': 'Mocking modules with jest.mock and the module registry',
      'body': 'jest.fn creates a mock function. jest.spyOn wraps a method on an object and can be restored. jest.mock replaces a whole module for the file, resolved through the module registry, so every import of that path gets the mock. jest.mocked gives typed access to the mock in TypeScript. The three rules that prevent most confusion: mock at the module boundary the code imports, not the internal function it calls; reset between tests with clearAllMocks or restoreAllMocks, because call history accumulates; and remember that a mock factory is hoisted above imports, so it cannot reference an outer variable unless the name starts with mock.',
      'code': r"""jest.mock('./api', () => ({ charge: jest.fn() }));
import { charge } from './api';
import { pay } from './payments';

beforeEach(() => { jest.clearAllMocks(); });

test('charges once with the order total', async () => {
  charge.mockResolvedValue({ id: 'pay_1', status: 'captured' });
  await pay({ id: 'o-9', total: 125000 });
  expect(charge).toHaveBeenCalledTimes(1);
  expect(charge).toHaveBeenCalledWith(expect.objectContaining({ amount: 125000 }));
});""",
      'lang': 'js',
    },
    {
      'name': 'Fake timers and async: promises, waitFor, and done',
      'body': 'Jest waits for a test that returns a promise, and for one that calls done. It does not wait for work you start and do not return, which is how async tests pass while the feature is broken. For timers, jest.useFakeTimers() replaces setTimeout and Date; jest.advanceTimersByTime(ms) moves the clock and jest.runAllTimers() drains the queue. Fake timers do not flush promise callbacks, so an async function that awaits inside a timer needs its microtasks drained with await Promise.resolve() or by advancing inside await. For component tests, waitFor from Testing Library polls the assertion instead of guessing a delay.',
      'code': r"""test('retries after the backoff', async () => {
  jest.useFakeTimers();
  const send = jest.fn()
    .mockRejectedValueOnce(new Error('503'))
    .mockResolvedValueOnce({ ok: true });

  const p = retry(send, { backoffMs: 1000 });
  await jest.advanceTimersByTimeAsync(1001);
  await expect(p).resolves.toEqual({ ok: true });
  expect(send).toHaveBeenCalledTimes(2);
  jest.useRealTimers();
});

// component: wait for the assertion, never for a duration
await waitFor(() => expect(screen.getByText('Saved')).toBeInTheDocument());""",
      'lang': 'js',
    },
    {
      'name': 'Setup files, global config, and test environments',
      'body': 'jest.config.js is the whole configuration surface: testMatch, transform, moduleNameMapper for aliases and CSS stubs, setupFilesAfterEnv for matchers and cleanup, testEnvironment for jsdom or node, and coverage thresholds. setupFiles run before the test framework is installed, setupFilesAfterEnv after it, which is why matcher extensions belong in the second. A project with both server and browser code uses projects so each gets the right environment and setup. Pin the config in the repo, not in a package.json field nobody reads.',
      'code': r"""// jest.config.js
module.exports = {
  testEnvironment: 'jsdom',
  setupFilesAfterEnv: ['<rootDir>/test/setup.js'],
  moduleNameMapper: { '^@/(.*)$': '<rootDir>/src/$1', '\\.(css|svg)$': '<rootDir>/test/styleMock.js' },
  transform: { '^.+\\.[jt]sx?$': 'babel-jest' },
  coverageThreshold: { global: { lines: 80, branches: 70 } },
};""",
      'lang': 'js',
    },
    {
      'name': 'Coverage: what the numbers do and do not mean',
      'body': 'Jest reports statements, branches, functions and lines, produced by Istanbul instrumentation. The four numbers answer different questions: a file at 100 percent lines with 40 percent branches has untested conditionals, which is where the bugs are. Coverage tells you what ran, never what was checked: a test that calls every function and asserts nothing reaches a high number. Use it to find files nobody exercised and to set a floor that stops the trend getting worse, and never as a target that rewards assertions-free tests.',
      'code': r"""npx jest --coverage --collectCoverageFrom='src/**/*.{js,ts}'
npx jest --coverage --coverageThreshold='{"global":{"branches":70}}'

// a file at 100% lines, 0% branches: the else path has never run
if (order.total > 0) { charge(order); }   // no test for total === 0""",
      'lang': 'js',
    },
    {
      'name': 'Debugging failing tests and flaky suites',
      'body': 'Read the first failure, not the summary: later failures are often cascade. Use --runInBand to remove worker parallelism and see whether the failure is order-dependent, and --detectOpenHandles to find a timer or socket keeping the process alive. A test that passes alone and fails in the suite is almost always shared state: a module-level variable, a mock not reset, a fake timer not restored, or a global fetch stub. A test that passes locally and fails in CI is usually timezone, locale, or Node version. Fix the cause; a retry in CI hides it.',
      'code': r"""npx jest path/to/file.test.js --runInBand
npx jest --detectOpenHandles
npx jest --clearCache            # stale transform cache after a config change

// the most common flake: history accumulating across tests
beforeEach(() => { jest.clearAllMocks(); jest.useRealTimers(); });""",
      'lang': 'bash',
    },
    {
      'name': 'Jest in a real project: monorepo, CI, and sharding',
      'body': 'A monorepo runs Jest per package or once at the root with projects, and either way the important property is that a package test does not import another package’s source. In CI, split the suite with --shard=1/4 across runners, keep --ci so snapshots are never written silently, and cache the transform cache between runs. Budget the runtime: a suite under two minutes gets run locally; a suite over ten gets skipped until a pull request is already open. Measure per file and fix the slowest, usually a test that renders a large tree per case.',
      'code': r"""# CI matrix
strategy: { matrix: { shard: [1, 2, 3, 4] } }
run: npx jest --ci --shard=${{ matrix.shard }}/4 --coverage

# local speed check
npx jest --listTests | wc -l
npx jest --silent --reporters=jest-slow-test-reporter""",
      'lang': 'yaml',
    },
  ],
  'worked': [
    {
      'title': 'A test that passed while the fetch was broken',
      'problem': 'A data hook test reports green in every run. The endpoint has returned a 500 for a week. The test calls the hook and asserts nothing, because the assertion lives in a callback that never runs.',
      'steps': [
        {
          'text': 'Find the shape of the bug: an async call that is started and not returned, so Jest finishes the test before the assertion runs.',
          'code': r"""test('loads orders', () => {
  loadOrders().then((o) => expect(o).toHaveLength(2));   // never awaited
});""",
          'lang': 'js',
        },
        {
          'text': 'Return or await the promise, and assert the resolved value so a rejection fails the test rather than escaping it.',
          'code': r"""test('loads orders', async () => {
  const orders = await loadOrders();
  expect(orders).toHaveLength(2);
  expect(orders[0]).toMatchObject({ id: expect.any(String) });
});""",
          'lang': 'js',
        },
        {
          'text': 'Prove the test can fail: break the endpoint on purpose and confirm the red run names the right reason.',
          'code': r"""// temporarily return 500 from the handler
// npx jest orders.test.js
// Expected: 1 failed, "Request failed with status code 500\"""",
          'lang': 'bash',
        },
        {
          'text': 'Add the guard: a lint rule that bans a non-async test containing .then, plus a CI check that fails when a test file has no expect call.',
          'code': r"""rg -n "test\(.*\(\) => \{" src --glob '*.test.*'   # candidates to review
// eslint rule: jest/expect-expect""",
          'lang': 'bash',
        },
      ],
      'final': 'An awaited test that fails when the endpoint fails, and two checks that stop the next one being written.',
    },
    {
      'title': 'A mock that did nothing at all',
      'problem': 'A test mocks the payments module and asserts it was called once. It fails with "received 0 calls", and the mock clearly says jest.fn(). The code demonstrably calls the function.',
      'steps': [
        {
          'text': 'Check what the code imports. The mock replaced ./api/client, and the module under test imports ../services/payments, which re-exports a different binding.',
          'code': r"""jest.mock('./api/client');            // mocked path
import { charge } from '../services/payments';   // different path, different registry entry""",
          'lang': 'js',
        },
        {
          'text': 'Mock the path the code under test actually imports, and keep the factory in the same file so the path is visible next to the import.',
          'code': r"""jest.mock('../services/payments', () => ({ charge: jest.fn() }));
import { charge } from '../services/payments';
import { pay } from './payments';""",
          'lang': 'js',
        },
        {
          'text': 'Add a sanity assertion that the mock is the same function the module sees, which turns a silent zero into an obvious failure.',
          'code': r"""expect(jest.isMockFunction(charge)).toBe(true);
charge.mockResolvedValue({ ok: true });
await pay(order);
expect(charge).toHaveBeenCalled();""",
          'lang': 'js',
        },
        {
          'text': 'Clear mocks between tests, because a previous test in the same file left call history that made the count look wrong in the other direction.',
          'code': r"""beforeEach(() => jest.clearAllMocks());
// or globally: clearMocks: true in jest.config.js""",
          'lang': 'js',
        },
      ],
      'final': 'A mock on the imported path, a sanity check that it is a mock, and call history cleared per test.',
    },
    {
      'title': 'A suite that fails only in CI',
      'problem': 'Three tests fail in CI on roughly one run in five, and never locally. The team has started re-running the job instead of reading the failure.',
      'steps': [
        {
          'text': 'Get the failure reproducibly: run with --runInBand and then with a fixed worker count to see whether parallelism is involved.',
          'code': r"""npx jest --runInBand            # passes
npx jest --maxWorkers=2         # fails occasionally
npx jest --detectOpenHandles    # names the handle keeping a worker alive""",
          'lang': 'bash',
        },
        {
          'text': 'Look for shared state that survives a worker: a module-level cache, a fake timer left installed, a global fetch stub not restored.',
          'code': r"""// leaked between tests in one worker
global.fetch = jest.fn();            // never restored
jest.useFakeTimers();                // never useRealTimers()

afterEach(() => { jest.restoreAllMocks(); jest.useRealTimers(); });""",
          'lang': 'js',
        },
        {
          'text': 'Check the environment assumptions: timezone, locale and Node version are the three that differ between a laptop and a CI image.',
          'code': r"""TZ=UTC npx jest              # reproduce the CI timezone locally
node -v                      # match the CI image
// or pin in config: testEnvironmentOptions: { TZ: 'UTC' }""",
          'lang': 'bash',
        },
        {
          'text': 'Only after the cause is fixed, add a quarantine tag for anything still flaky, with an owner and a date, so re-running is not the policy.',
          'code': r"""test.skip.each([])('quarantined: date formatting in DST', ...);
// owner: web-platform, review date: two weeks""",
          'lang': 'js',
        },
      ],
      'final': 'A reproducible failure, the leaked state removed, the timezone pinned, and re-running the job no longer the first response.',
    },
    {
      'title': 'A snapshot file with four thousand lines',
      'problem': 'A component library has 1,200 snapshot files. A padding change regenerates all of them, reviewers approve with -u without reading, and a real regression ships inside the noise.',
      'steps': [
        {
          'text': 'Measure the cost: how many snapshot files, how often they change, and how many assertions exist outside them.',
          'code': r"""find src -name '*.snap' | wc -l          # 1,204
git log --oneline -- '*.snap' | wc -l     # 380 commits touching snapshots""",
          'lang': 'bash',
        },
        {
          'text': 'Replace whole-tree snapshots with assertions on the things the test is about: text, role, and one structural property.',
          'code': r"""// before
expect(tree).toMatchSnapshot();
// after
expect(screen.getByRole('button', { name: /pay/i })).toBeDisabled();
expect(screen.getByText('Rs 1,250')).toBeInTheDocument();""",
          'lang': 'js',
        },
        {
          'text': 'Keep snapshots only where the value is small and the whole shape is the contract, and make them inline so they are reviewed in the diff.',
          'code': r"""expect(formatMoney(125000)).toMatchInlineSnapshot(`"Rs 1,250.00"`);""",
          'lang': 'js',
        },
        {
          'text': 'Add a CI rule: no snapshot file may grow without a test change, and --ci so a missing snapshot fails instead of being written.',
          'code': r"""npx jest --ci        # a new snapshot fails the build instead of being created""",
          'lang': 'bash',
        },
      ],
      'final': 'Assertions that state behaviour, snapshots only where the shape is the contract, and no snapshot written silently in CI.',
    },
  ],
  'mistakes': [
    {
      'title': 'An async test that returns nothing',
      'wrong': r"""test('saves', () => {
  save().then(() => expect(store.count()).toBe(1));
});""",
      'right': r"""test('saves', async () => {
  await save();
  expect(store.count()).toBe(1);
});""",
      'why': 'Jest ends the test as soon as the function returns, so the assertion runs afterwards and its failure is either swallowed or blamed on the next test. Mark the test async and await the work.',
    },
    {
      'title': 'Mocking a path the code does not import',
      'wrong': r"""jest.mock('./api');                    // the module under test imports ../services/api""",
      'right': r"""jest.mock('../services/api', () => ({ charge: jest.fn() }));""",
      'why': 'jest.mock registers a mock for one resolved module path. A different path is a different entry in the registry, so the mock exists and the code never sees it, which reads as "the mock is not working".',
    },
    {
      'title': 'Asserting a count without the arguments',
      'wrong': r"""expect(send).toHaveBeenCalledTimes(1);""",
      'right': r"""expect(send).toHaveBeenCalledWith(expect.objectContaining({ to: 'a@example.com', amount: 125000 }));""",
      'why': 'A count proves a call happened, not that it was correct. Wrong recipient, wrong amount and wrong id all pass a count assertion.',
    },
    {
      'title': 'Using a snapshot instead of an assertion',
      'wrong': r"""expect(render(<Invoice order={o} />)).toMatchSnapshot();""",
      'right': r"""expect(screen.getByText('Total: Rs 1,250')).toBeInTheDocument();""",
      'why': 'A snapshot asserts the whole tree, so it fails on any unrelated change and says nothing about the behaviour under test. Reviewers approve it with -u, and a real regression hides in the noise.',
    },
    {
      'title': 'Leaving fake timers and mocks installed',
      'wrong': r"""beforeAll(() => { jest.useFakeTimers(); global.fetch = jest.fn(); });""",
      'right': r"""afterEach(() => { jest.useRealTimers(); jest.restoreAllMocks(); });""",
      'why': 'Timers and global stubs persist for the rest of the file, and in a shared worker they leak further. The next test times out or fetches nothing, in a place unrelated to the cause.',
    },
  ],
  'interview': [
    {
      'q': 'What does Jest actually isolate between test files?',
      'a': 'Each test file runs in its own environment with its own module registry and its own globals, usually in a separate worker process. That is why a jest.mock in one file cannot affect another, and why a module-level variable is reset per file. Within a file, tests share the module registry, which is why call history and timers must be reset in afterEach.',
    },
    {
      'q': 'What is the difference between toBe, toEqual and toStrictEqual?',
      'a': 'toBe uses Object.is, so it is true only for the same value or reference. toEqual compares recursively but ignores undefined properties and class differences. toStrictEqual also checks the prototype and treats undefined keys as significant. I use toBe for primitives, toEqual for plain data, and toMatchObject when I only care about a subset of fields.',
    },
    {
      'q': 'How does jest.mock resolve what to replace?',
      'a': 'It registers a mock against a resolved module path in the registry for that test file. Any import that resolves to the same file gets the mock; a different path, even to the same code through a re-export, gets the real module. That is why a mock can appear to do nothing: the code imports a different path. The factory is hoisted, so it cannot close over outer variables unless the name begins with mock.',
    },
    {
      'q': 'A test passes alone and fails in the full suite. Where do you look?',
      'a': 'Shared state inside the file first: call history not cleared, a fake timer left installed, a global fetch stub, a module-level cache. Then order: run with --runInBand to confirm, and randomise with --randomize if the project supports it. Then environment: timezone and locale, which differ between a laptop and a CI image. The fix is always to remove the shared state, not to add a retry.',
    },
    {
      'q': 'How do you test code that uses setTimeout?',
      'a': 'With fake timers: jest.useFakeTimers in the test, advanceTimersByTime or advanceTimersByTimeAsync to move the clock, then assert. Fake timers do not flush promise callbacks, so an async callback needs the async advance form or an await Promise.resolve() between steps. I always restore real timers in afterEach, because a leaked fake timer makes the next test hang.',
    },
    {
      'q': 'What do the four coverage numbers mean, and which one do you watch?',
      'a': 'Statements and lines count executed code, functions count called functions, and branches count the paths through conditionals. Branches is the one I watch, because an untested else is where the bugs are, and a file can show 100 percent lines with most branches unexercised. I use coverage to find files nobody touched and to hold a floor, never as a target.',
    },
    {
      'q': 'How do you keep a large suite fast in CI?',
      'a': 'Shard with --shard across runners, cache the transform cache between runs, and run only affected packages in a monorepo. Then measure per file and fix the slowest: usually a test that renders a large tree per case or builds an expensive fixture in beforeEach. I keep a runtime budget in CI so the suite cannot silently double.',
    },
    {
      'q': 'When is a snapshot the right tool?',
      'a': 'When the whole serialised value is the contract and it is small enough to review: a formatter output, a generated config, a small component. Inline snapshots are better than files because the diff shows up in the review. For anything larger, explicit assertions on the two or three properties that matter survive refactors and produce readable failures.',
    },
    {
      'q': 'How would you test a component that fetches on mount?',
      'a': 'Mock the fetch at the module or network boundary, render the component, then wait for the assertion rather than for a duration: await screen.findByText(...) or waitFor. Assert the loading state first, then the loaded state, and add a rejection case asserting the error UI. Never sleep, and never assert on the implementation of the hook.',
    },
    {
      'q': 'When would you choose Vitest over Jest?',
      'a': 'When the project is native ESM or Vite-based, because Vitest uses the same transform pipeline as the build, so there is no separate Babel or ts-jest configuration and the run is usually faster. Jest remains the safer choice for a large existing suite, for React Native, and where the ecosystem of Jest-specific tooling is already in place. The API is close enough that the migration is mostly configuration.',
    },
  ],
  'practice': [
    {
      'task': 'Write tests for a pricing function with a percentage discount, a cap and a rounding rule, then prove each test fails when you break the implementation.',
      'good': 'Every test has been seen red for the right reason, money is asserted in integer minor units, and the boundary cases (cap reached, rounding half up) each have their own test.',
    },
    {
      'task': 'Take a component that fetches on mount and write three tests: loading, loaded, and error, with the network mocked and no sleeps.',
      'good': 'The mock is on the path the component imports, the assertions wait for the condition, and the error test asserts the message the user actually sees.',
    },
    {
      'task': 'Diagnose a deliberately flaky test in a suite of twenty, using --runInBand, --detectOpenHandles and a timezone change, then fix the cause.',
      'good': 'The candidate reproduces it on demand, names the category (order, timer, environment), fixes it at the source, and shows the suite passing repeatedly with random order.',
    },
  ],
  'next': [
    ['Jest documentation', 'https://jestjs.io/docs/getting-started'],
    ['Jest CLI reference', 'https://jestjs.io/docs/cli'],
    ['Testing Library: queries and async utilities', 'https://testing-library.com/docs/queries/about/'],
    ['Vitest documentation', 'https://vitest.dev/guide/'],
  ],
}

COMPANY = [
  {
    'title': 'A React product team where Jest is the merge gate',
    'context': 'A subscription product has one React codebase, 2,400 Jest tests and six engineers. Every pull request runs the suite on four shards; a red run blocks the merge. Two years of snapshot files had made the gate meaningless, so the team spent a quarter replacing snapshots with behaviour assertions and set a branch-coverage floor on the money screens only.',
    'flow': [
      {
        'step': 'Pure logic lives outside components: pricing, eligibility and formatting are plain modules with their own tests, so the money rules are proven without rendering anything.',
        'code': r"""// pricing.test.js
test('caps the discount at the plan price', () => {
  expect(totalWithDiscount({ price: 999, pct: 150 })).toBe(0);
});""",
        'lang': 'js',
      },
      {
        'step': 'Components are tested through what a user sees, with the network mocked at the module the component imports and the assertion waiting for the condition.',
        'code': r"""jest.mock('../services/plans', () => ({ list: jest.fn() }));
test('shows the plans when they load', async () => {
  list.mockResolvedValue([{ id: 'p1', name: 'Pro' }]);
  render(<PlanPicker />);
  expect(await screen.findByText('Pro')).toBeInTheDocument();
});""",
        'lang': 'js',
      },
      {
        'step': 'Snapshots are inline and small, and CI runs with --ci so a new snapshot fails the build instead of being written on the runner.',
        'code': r"""expect(formatMoney(125000)).toMatchInlineSnapshot(`"Rs 1,250.00"`);
// ci: npx jest --ci --shard=$SHARD/4""",
        'lang': 'js',
      },
      {
        'step': 'Coverage has a floor on the directories that handle money, not a global target, so the team chases branches where they matter.',
        'code': r"""coverageThreshold: {
  './src/pricing/': { branches: 90 },
  './src/checkout/': { branches: 85 },
}""",
        'lang': 'js',
      },
      {
        'step': 'A weekly job reports the ten slowest test files, and anything over two seconds gets a look, because the gate only works if it stays fast.',
        'code': r"""npx jest --silent --reporters=jest-slow-test-reporter | head -20""",
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'A checkout bug shipped with a green suite',
        'why': 'The component test asserted that a total element existed, not its value, and a snapshot covered the rest, so a wrong total changed the snapshot and was approved with -u.',
        'fix': 'Assert the amount as text in the test, keep snapshots out of money screens, and require a branch-coverage floor on the checkout directory.',
      },
      {
        'what': 'Two tests failed only on one shard',
        'why': 'A module-level cache in the pricing module was shared by tests in the same worker, so results depended on which tests ran together.',
        'fix': 'Reset the cache in beforeEach, or export a factory instead of a singleton; then randomise test order in one nightly run to keep the property honest.',
      },
      {
        'what': 'The gate took eleven minutes and people merged around it',
        'why': 'Every test rendered a full page component, including ones that only needed a helper function, so most of the runtime was rendering.',
        'fix': 'Move logic tests to plain modules, render only what the test is about, and shard by test file rather than by package.',
      },
    ],
    'question': 'When a snapshot diff is approved with -u, who is accountable for the behaviour change it hides: the author, or the reviewer who approved it?',
  },
  {
    'title': 'A bank web channel migrating a suite from Enzyme',
    'context': 'A retail bank’s web channel has 1,900 Enzyme tests written against component internals. React 18 broke most of them, the team cannot upgrade, and a regulator requires evidence that the transfer screens are tested. The migration to Testing Library and modern Jest is funded as risk reduction, not as cleanup.',
    'flow': [
      {
        'step': 'Inventory by risk: which tests cover money movement, authentication and statements, and which cover presentational components nobody changes.',
        'code': r"""transfer/     412 tests  -> migrate first, assertions preserved
statements/   260 tests  -> migrate second
marketing/    610 tests  -> delete or replace with three smoke tests""",
        'lang': 'text',
      },
      {
        'step': 'Convert by behaviour, not by API: an Enzyme shallow render becomes a Testing Library render of the part the user sees, with the same assertion about the same outcome.',
        'code': r"""// before: wrapper.find('.balance').text()
// after:  screen.getByTestId('balance').textContent
expect(screen.getByTestId('balance')).toHaveTextContent('Rs 1,250.00');""",
        'lang': 'js',
      },
      {
        'step': 'Replace every sleep with a wait on the condition, because the old suite used fixed delays that made it slow and flaky in equal measure.',
        'code': r"""// before: await new Promise((r) => setTimeout(r, 500));
await waitFor(() => expect(screen.getByText('Transfer complete')).toBeInTheDocument());""",
        'lang': 'js',
      },
      {
        'step': 'Keep an evidence trail: each migrated test links to the requirement it proves, so the regulator question has an answer that is not a coverage number.',
        'code': r"""// @requirement TRF-114  (transfer limit enforcement)
test('blocks a transfer above the daily limit', async () => { ... });""",
        'lang': 'js',
      },
      {
        'step': 'Gate the migration on the same assertions passing: a converted test that changes an assertion needs a review from the owner of the requirement.',
        'code': r"""# PR rule: converted test + changed assertion -> requirement owner approval""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A converted test passed while the old one failed',
        'why': 'The old test asserted the disabled state of a specific input; the converted one asserted the button text, which was the same in both states.',
        'fix': 'Convert the assertion, not just the render call: name the outcome the test existed to prove before rewriting it.',
      },
      {
        'what': 'The migrated suite was slower than the Enzyme one',
        'why': 'Every converted test rendered the whole page because that was the easiest translation, and each render mounted a router and a store.',
        'fix': 'Render the component under test with a test-only provider, and reserve whole-page renders for the three journey tests.',
      },
      {
        'what': 'A flaky test blocked the release train for a day',
        'why': 'The old suite stubbed global fetch in a setup file and never restored it, so a converted test inherited a stub that returned a previous test’s data.',
        'fix': 'Restore mocks in afterEach, move the stub into the test that needs it, and add a nightly random-order run to catch the next one.',
      },
    ],
    'question': 'Which tests does the regulator accept as evidence: the migrated ones that now assert user-visible behaviour, or the old ones that asserted internals and no longer run?',
  },
]

PROJECTS = [
  {
    'title': 'A tested pricing module with no component in sight',
    'brief': 'Build a pricing module with a percentage discount, a flat discount, a cap and rounding, then test it with Jest and prove every test can fail.',
    'time': 'One evening',
    'stack': 'Node 20, Jest, plain ES modules',
    'steps': [
      {
        'text': 'Set up Jest with no config beyond the defaults, and write the first test before the function exists.',
        'code': r"""npm i -D jest
// package.json: "test": "jest"
test('an empty cart totals zero', () => expect(total([])).toBe(0));""",
        'lang': 'js',
      },
      {
        'text': 'Add cases that force the real rule: a quantity, a cap, and a rounding boundary at half a paisa.',
        'code': r"""test.each([
  [[{ price: 1000, qty: 2 }], 2000],
  [[{ price: 1000, qty: 2 }], 1400],   // with a 30% cap applied
])('totals %j as %i', (items, expected) => expect(total(items, { capPct: 30 })).toBe(expected));""",
        'lang': 'js',
      },
      {
        'text': 'Assert money in integer minor units and use toBeCloseTo only where a float genuinely appears.',
        'code': r"""expect(withTax(999)).toBe(117882);          // paise, exact
expect(rate(999)).toBeCloseTo(0.18, 5);""",
        'lang': 'js',
      },
      {
        'text': 'Break the implementation on purpose and confirm each test goes red, then restore it. A test you have never seen fail is a test you do not understand.',
        'code': r"""npx jest --watch     # edit the cap, watch exactly the cap test fail""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Every rule has a test, and every test has been seen failing',
      'Money is asserted in integer minor units',
      'Boundary cases (cap reached, rounding half) are covered',
      'The suite runs in under a second with no configuration',
    ],
    'learn': 'The expect API, test.each, money assertions, and the discipline of proving a test can fail.',
  },
  {
    'title': 'A component test suite with a mocked network and no sleeps',
    'brief': 'Test a list component that fetches on mount: loading, loaded and error states, with the network mocked and every assertion waiting for the condition.',
    'time': 'A weekend',
    'stack': 'React, Jest, jsdom, Testing Library',
    'steps': [
      {
        'text': 'Mock the module the component imports, not the global fetch, so the test names the boundary the code actually crosses.',
        'code': r"""jest.mock('../services/orders', () => ({ list: jest.fn() }));
import { list } from '../services/orders';""",
        'lang': 'js',
      },
      {
        'text': 'Assert the loading state, then await the loaded state with findBy, which is a wait on the condition rather than a duration.',
        'code': r"""render(<OrderList />);
expect(screen.getByText('Loading')).toBeInTheDocument();
expect(await screen.findByText('Order o-9')).toBeInTheDocument();""",
        'lang': 'js',
      },
      {
        'text': 'Add the error case, asserting the message a user sees, and the empty case, which is the one people forget.',
        'code': r"""list.mockRejectedValue(new Error('500'));
render(<OrderList />);
expect(await screen.findByText(/could not load/i)).toBeInTheDocument();""",
        'lang': 'js',
      },
      {
        'text': 'Restore mocks and real timers after each test, then run the file twice in a row to prove it is not order-dependent.',
        'code': r"""afterEach(() => { jest.restoreAllMocks(); jest.useRealTimers(); });
npx jest orders.test.js --runInBand --randomize""",
        'lang': 'js',
      },
    ],
    'done': [
      'Loading, loaded, error and empty states each have a test',
      'No test sleeps; every assertion waits for the condition',
      'The network is mocked at the imported module path',
      'The file passes in random order and on a second run',
    ],
    'learn': 'Module mocking, async queries, the four states of a data component, and isolation between tests.',
  },
  {
    'title': 'A suite health report that fails the build',
    'brief': 'Write a Jest reporter that names slow files and tests without assertions, and fails CI when the suite crosses a time budget.',
    'time': 'A few hours',
    'stack': 'Node 20, a custom Jest reporter, GitHub Actions',
    'steps': [
      {
        'text': 'Write a reporter class with onTestResult and onRunComplete, collecting duration and assertion count per file.',
        'code': r"""class Health {
  onTestResult(test, result) { this.rows.push({ file: test.path, ms: result.perfStats.runtime,
                                                asserts: result.numPassingTests }); }
  onRunComplete(_, agg) { /* write json, check budget */ }
}
module.exports = Health;""",
        'lang': 'js',
      },
      {
        'text': 'Flag the two signals that matter: a slow file, and a file whose passing tests have no expect call.',
        'code': r"""const slow = rows.filter((r) => r.ms > 2000);
const empty = rows.filter((r) => r.asserts === 0);""",
        'lang': 'js',
      },
      {
        'text': 'Fail the run on the budget, and write the artifact that a pull request comment can read.',
        'code': r"""if (totalMs > 120000) process.exitCode = 1;
fs.writeFileSync('reports/jest-health.json', JSON.stringify({ slow, empty }, null, 1));""",
        'lang': 'js',
      },
      {
        'text': 'Test the reporter with fixture rows, including the zero-assertion case, because that check is the one most likely to be wrong.',
        'code': r"""test('flags a file with no assertions', () => {
  expect(empty([{ asserts: 0, file: 'a.test.js' }])).toHaveLength(1);
});""",
        'lang': 'js',
      },
    ],
    'done': [
      'The run prints the slowest files and any file that asserted nothing',
      'The build fails when the suite crosses the budget',
      'A JSON artifact is written for a pull request comment',
      'The reporter has its own tests, including the zero-assertion case',
    ],
    'learn': 'The reporter API, exit codes as a contract, and testing the tooling that tests the code.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'fundamentals', 'practical', 'debugging', 'practical',
  'practical', 'system design', 'practical', 'debugging', 'system design',
]

DIAGRAMS = {
  'concept': {
    'The Jest test runner: test, describe, and the CLI': {
      'svg': chain([
        {'t': 'File match', 's': 'testMatch finds *.test.js', 'f': 'a file outside the pattern never runs'},
        {'t': 'Transform', 's': 'Babel or ts-jest compiles the source', 'f': 'a config change leaves a stale cache'},
        {'t': 'Worker + registry', 's': 'one environment per file', 'f': 'module state shared inside a file'},
        {'t': 'Hooks', 's': 'beforeEach builds the fixture', 'f': 'a throwing hook fails the test with a fixture error'},
        {'t': 'Test body', 's': 'expect records pass or fail', 'f': 'an unawaited promise ends the test early'},
        {'t': 'Report + exit', 's': 'summary, coverage, exit code', 'f': 'CI reads only the exit code'},
      ]),
      'caption': 'One test file from discovery to exit code, with the point at which each stage can lie.',
      'steps': steps(
        ('File match', 'Decides which files are tests.',
         'A list of files for the workers.',
         'A file that does not match testMatch is silently skipped, and the suite looks green with no tests in it.'),
        ('Transform', 'Compiles JSX, TypeScript or modern syntax.',
         'JavaScript the runtime can execute.',
         'A transform change with a stale cache runs old code and produces a failure nobody can reproduce after --clearCache.'),
        ('Worker + registry', 'Gives each file its own environment and module registry.',
         'Isolated globals and module instances.',
         'Inside one file the registry is shared, so a module-level variable carries state from test to test.'),
        ('Hooks', 'Builds and tears down the fixture.',
         'A fresh object graph per test.',
         'A hook that throws fails the test before the body, and the message points at the fixture rather than the behaviour.'),
        ('Test body', 'States the behaviour and records expectations.',
         'Pass or fail with expected and received values.',
         'An async call that is not returned ends the test before the assertion, which then passes by default.'),
        ('Report + exit', 'Summarises and sets the process status.',
         'A human-readable summary and a non-zero exit on failure.',
         'A swallowed rejection can leave the exit code at zero, so CI stays green over a real failure.'),
      ),
    },
    'Mocking modules with jest.mock and the module registry': {
      'svg': chain([
        {'t': 'jest.mock(path)', 's': 'registers a mock for a resolved path', 'f': 'a different path is a different entry'},
        {'t': 'Import', 's': 'the module under test resolves its own path', 'f': 'a re-export means the mock is never seen'},
        {'t': 'Factory', 's': 'hoisted above imports', 'f': 'closing over an outer variable throws'},
        {'t': 'Call history', 's': 'accumulates across tests in the file', 'f': 'a count assertion fails on leftover calls'},
        {'t': 'Reset', 's': 'clear, reset or restore in afterEach', 'f': 'nothing reset means order-dependent tests'},
      ]),
      'caption': 'A mock is registered against a path, and the path is the whole trick.',
      'steps': steps(
        ('jest.mock(path)', 'Replaces one module for this file.',
         'A registry entry keyed by the resolved path.',
         'Mocking a path the code does not import creates a mock that exists and is never used, which reads as "the mock is broken".'),
        ('Import', 'Brings the mock or the real module into the test.',
         'A binding the test can assert on.',
         'A re-export means the code under test resolves a different path, so it gets the real module and calls the real network.'),
        ('Factory', 'Supplies the mock implementation.',
         'The exported shape the code expects.',
         'The factory is hoisted, so referencing an outer variable throws unless its name starts with mock.'),
        ('Call history', 'Records every call for assertions.',
         'Counts, arguments and return values per call.',
         'History accumulates across tests in the same file, so a count assertion fails because of an earlier test.'),
        ('Reset', 'Gives each test a clean mock.',
         'Zeroed history, and the original implementation restored.',
         'Without a reset in afterEach or clearMocks in config, tests become order-dependent and fail in random order.'),
      ),
    },
    'Coverage: what the numbers do and do not mean': {
      'svg': chain([
        {'t': 'Instrument', 's': 'Istanbul rewrites the source', 'f': 'a file excluded from collectCoverage is invisible'},
        {'t': 'Execute', 's': 'tests run the instrumented code', 'f': 'a test that asserts nothing still counts'},
        {'t': 'Count', 's': 'statements, branches, functions, lines', 'f': '100% lines with 40% branches hides the else'},
        {'t': 'Threshold', 's': 'a floor per directory', 'f': 'a global target rewards assertion-free tests'},
        {'t': 'Decision', 's': 'which gaps are worth closing', 'f': 'chasing the number instead of the risk'},
      ]),
      'caption': 'Coverage measures execution. Everything it tells you is about what ran.',
      'steps': steps(
        ('Instrument', 'Adds counters to the source before the run.',
         'A map of which statements, branches and functions exist.',
         'Files left out of collectCoverageFrom do not appear at all, so the report can look healthy with the risky module missing.'),
        ('Execute', 'Runs the tests against the instrumented code.',
         'Counters incremented as lines are reached.',
         'A test that calls a function and asserts nothing increments the counters exactly like a good test.'),
        ('Count', 'Reports four numbers per file.',
         'Lines, statements, functions and branches.',
         'A file can show 100 percent lines and 0 percent branches when the else path has never run.'),
        ('Threshold', 'Holds a floor so the trend cannot slip.',
         'A build failure when coverage drops.',
         'A single global target encourages tests written for coverage, which is the opposite of what the number is for.'),
        ('Decision', 'Chooses what to test next.',
         'A list of untested files ranked by risk.',
         'Optimising the percentage rather than the risk produces a suite that covers the easy code and skips the money paths.'),
      ),
    },
  },
}

VIDEOS = {
  'The Jest test runner: test, describe, and the CLI': {
    'id': 'diC9TvwXSUM', 'title': 'Jest Tutorial: Start with Unit Testing in JavaScript',
    'channel': 'camelCase', 'length': '6:50', 'views': '22,482',
    'why': 'A short first run of Jest with describe, test and the CLI, which is exactly the shape this page starts from.',
  },
  'Matchers: toBe, toEqual, and snapshot testing': {
    'id': 'GrfiZNcK4nw', 'title': 'Jest Matchers Explained: toBe() vs toEqual() and When to Use Each',
    'channel': 'TestMu AI (formerly LambdaTest)', 'length': '8:03', 'views': '205',
    'why': 'Goes straight at the toBe versus toEqual confusion with runnable examples, the mistake that breaks the most tests.',
  },
  'Mocking modules with jest.mock and the module registry': {
    'id': '9N8D7U9Am8o', 'title': 'Mock vs Spy in Testing with Jest: Which is Better?',
    'channel': 'Dev tips by MoHo', 'length': '25:12', 'views': '19,066',
    'why': 'Covers jest.mock, jest.fn and spyOn with the module registry explained, which is where most mock confusion comes from.',
  },
  'Fake timers and async: promises, waitFor, and done': {
    'id': 'EAaF1wMcMSw', 'title': 'Jest Async Testing: async/await, Promises & done() Explained',
    'channel': 'TestMu AI (formerly LambdaTest)', 'length': '13:46', 'views': '287',
    'why': 'Shows all three async styles and what goes wrong with each, including the test that ends before its assertion runs.',
  },
  'Setup files, global config, and test environments': {
    'id': 'S5fQNEAod_s', 'title': 'Jest TypeScript Basics: install, config and first test',
    'channel': '26 Brains', 'length': '6:55', 'views': '439',
    'why': 'A clean install-to-config walk with the settings that matter, from transform to test environment.',
  },
  'Coverage: what the numbers do and do not mean': {
    'id': 'Kf0OCNmoIeA', 'title': 'Jest Code Coverage: Branches, Lines, Functions and Thresholds',
    'channel': 'TestMu AI (formerly LambdaTest)', 'length': '20:09', 'views': '642',
    'why': 'Explains all four coverage numbers and how thresholds work, which is the part teams get wrong when they set a target.',
  },
  'Debugging failing tests and flaky suites': {
    'id': '8JvY2DpqBK8', 'title': 'Jest in Strict Mode – Finding and Preventing Flaky Tests',
    'channel': 'Inside Wayfair', 'length': '14:30', 'views': '307',
    'why': 'A conference talk on catching flaky tests systematically rather than re-running the build.',
  },
  'Jest in a real project: monorepo, CI, and sharding': {
    'id': 'TeOSuGRHq7k', 'title': 'How to structure a JS/TS monorepo | From Zero to Turbo',
    'channel': 'Anthony Shew', 'length': '11:58', 'views': '104,377',
    'why': 'Shows the monorepo layout and per-package test wiring that makes a Jest suite shardable in CI.',
  },
}
