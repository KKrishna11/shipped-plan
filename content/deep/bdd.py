from diagrams import chain, steps

PAGE = {
  'title': 'BDD',
  'standfirst': 'Behaviour-driven development puts the conversation before the code: examples everyone can read, scenarios that run as tests, and documentation that cannot quietly go out of date.',
  'what': {
    'plain': 'Behaviour-driven development is a way of agreeing what a feature should do, in examples written in plain language, before anyone writes code. The examples are written in Gherkin, a small structured syntax of Feature, Scenario, Given, When and Then. A runner such as Cucumber turns each step into code that drives the real system, so the same document is both the specification and the test. BDD is not a tool; the tool only makes the conversation executable. Teams that adopt Cucumber without changing how they agree on behaviour get an expensive test framework and no clarity.',
    'picture': 'A product person, a developer and a tester sit down with a story: refunds for late deliveries. They write four examples on cards: refund inside 24 hours, refund after 24 hours, refund for a lost parcel, and no refund when the parcel arrived on time. Each example becomes a scenario. The developer writes step definitions that drive the API. The suite runs in CI. Six months later the scenarios are still the only accurate description of the refund rules, because every change to them had to be made in the same place the code changed.',
    'aside': 'The value is in the three-way conversation, not in the syntax. If the scenarios are written by one person alone after the code exists, BDD has already failed and the file is just a slow test.',
  },
  'why': {
    'problem': 'Most requirement bugs are not coding bugs. They are disagreements that nobody noticed: the developer thought a refund window started at dispatch, the support lead thought it started at delivery, and both were confident. Written prose hides this because it is ambiguous and nobody re-reads it. Examples do not hide it: the moment two people try to write the same example, the disagreement appears, cheaply, before the code exists. That is the whole argument for BDD, and everything else is machinery.',
    'before': 'Dan North coined the term in 2003 while teaching test-driven development, after noticing that the hardest part for teams was not the testing but knowing what to test. He reframed the test as a behaviour with a name, and the sentence structure "Given some context, when an event happens, then an outcome is expected" followed. Cucumber (2008, Aslak Hellesøy) made the plain-language file executable. Since then the practice has split: teams that use BDD to drive conversations, and teams that write Gherkin files after the fact because a manager asked for documentation.',
    'aside': 'The single best diagnostic: read a scenario aloud to someone outside the team. If they can tell you what the system does, the scenario is doing its job.',
  },
  'concepts': [
  {'name': 'From TDD to BDD: behaviour over implementation',
   'body': "TDD asks what should this function do next and answers in code. BDD asks what should the system do for this user and answers in a sentence a non-programmer can argue with. The shift is in vocabulary and audience, not in rigour: a BDD scenario names an observable outcome, a unit test may name an internal method, and that is why a scenario survives a refactor that renames everything while a unit test does not. The cost is real. A scenario runs through the real surface, so it is slower, it needs data, and a failure points at a rule rather than a line. The pattern that works is outside-in: write the scenario that describes the rule, let it fail, then drop into unit tests to build the pieces until the scenario passes. Use BDD where the rule is genuinely ambiguous and a conversation would help, which is pricing, eligibility, refunds, permissions and workflows. Do not use it for a sorting function, a parser or a retry policy, where an example in a unit test is clearer and a hundred times faster.",
   'code': r'''// TDD names the implementation, so it breaks when the implementation moves
describe('RefundPolicy', () => {
  it('returns true when hoursLate > 24', () => {
    expect(new RefundPolicy().isEligible({ hoursLate: 26 })).toBe(true);
  });
});

// BDD names the outcome the business agreed to
// features/refunds.feature
Feature: Refunds for late deliveries

  Scenario: A delivery that arrived a day late
    Given a customer whose delivery arrived 26 hours late
    When the customer asks for a refund
    Then the refund is approved in full''',
   'lang': 'text'},
  {'name': 'Gherkin: features, scenarios, Given When Then',
   'body': "A feature file has one Feature with a short narrative, then scenarios. Given sets up the context, When performs the single action under test, Then states the observable outcome, and And or But continue the previous keyword so a scenario can have several of each without repeating it. Background holds the steps every scenario in the file shares, which is the right home for a signed-in customer and the wrong home for a rule that only some scenarios need. Keep scenarios declarative: describe what the person does, not which endpoint or selector is involved, because a scenario that names a button fails for a reason the business does not care about. A scenario should have exactly one When, since two actions mean two behaviours and a failure tells you nothing. Scenarios must also be independent, runnable alone and in any order, so state created in one cannot be relied on by the next. Tags group scenarios for the report and for selective runs, and the Rule keyword in current Gherkin lets one file carry several rules with their own examples.",
   'code': r'''Feature: Refunds for late deliveries
  As a customer
  I want a refund when my parcel arrives late
  So that a bad experience does not cost me money

  Background:
    Given a customer with a delivered order

  @refunds @money
  Scenario: Refund inside the 24 hour window
    Given the delivery arrived 26 hours late
    When the customer requests a refund
    Then the refund is approved in full
    And the customer is told the amount and the timeline

  Scenario: Refund outside the window
    Given the delivery arrived 2 hours late
    When the customer requests a refund
    Then the refund is refused
    And the customer is told why''',
   'lang': 'text'},
  {'name': 'Step definitions and the glue layer',
   'body': "Each step line is matched to a step definition: a function with a pattern and a body that drives the system. Cucumber expressions match numbers, quoted strings and alternatives without regex gymnastics, and they are the default worth choosing because a regex step is a step nobody dares edit. The step body should call the application the way a user would, through its HTTP surface or its UI, and store what it needs on the World, the per-scenario context object. Keep the glue thin: a step containing business logic cannot be reused, will be duplicated, and turns a specification into a second implementation with no tests. When two steps differ only in a value, pass the value rather than writing a second step. Two mechanical failures are worth knowing about: an ambiguous step, where two patterns match the same line and Cucumber refuses to guess, and an undefined step, which is the normal state of a scenario written before the code and should read as work to do rather than as a broken build.",
   'code': r'''// steps/refunds.steps.js
const { Given, When, Then } = require('@cucumber/cucumber');
const assert = require('node:assert');

Given('a customer with a delivered order', async function () {
  this.customer = await api.createCustomer({ email: `c-${Date.now()}@example.com` });
  this.order = await api.createDeliveredOrder(this.customer.id);
});

Given('the delivery arrived {int} hours late', async function (hours) {
  await api.setDeliveryDelay(this.order.id, hours);   // one value, one step, reused
});

When('the customer requests a refund', async function () {
  this.response = await api.requestRefund(this.order.id);
});

Then('the refund is approved in full', function () {
  assert.equal(this.response.status, 200);
  assert.equal(this.response.body.decision, 'approved_full');
});''',
   'lang': 'javascript'},
  {'name': 'Three amigos and example mapping',
   'body': "The three amigos are the three perspectives that catch different mistakes: product knows the rule, development knows the system, and testing knows what breaks. Example mapping is the twenty-five minute ritual that turns a story into scenarios. The story goes on a yellow card, each rule on a blue card, each concrete example on a green card, and every question nobody in the room can answer on a red card. The output is a set of examples and a list of open questions, and the useful signal is the ratio: when the red cards outnumber the green ones, the story is not ready to build, and the team has learned that in half an hour instead of in the second week of the sprint. Two habits make it work. Use real values, not placeholders, because a concrete example is what surfaces the disagreement about rounding, weekends and edge cases. And write the scenarios down during the conversation rather than after it, since a scenario reconstructed from memory records what the team assumed, which is exactly what the meeting existed to test.",
   'code': r'''Story:   Refund late deliveries
Rule:    a delivery more than 24 hours late is refunded in full
Rule:    a delivery on time is not refunded
Rule:    a lost parcel is refunded regardless of time

Examples (green):
  26h late      -> approved, full
  2h late       -> refused
  lost parcel   -> approved, full
  24h exactly   -> refused          (boundary agreed in the room)

Questions (red):
  who pays the return shipping on a partial refund?
  does the 24 hours include weekends and public holidays?
  what happens if the parcel arrives after the refund was paid?''',
   'lang': 'text'},
  {'name': 'Scenario outlines, data tables, and doc strings',
   'body': "A scenario outline runs the same steps over a table of examples, which covers a rule without writing twelve near-identical scenarios, and the table doubles as documentation of the boundaries. The rule for using one is that the steps stay the same and only the values change; if the steps differ, write separate scenarios, because a twelve-row outline that hides four behaviours is harder to read than four scenarios. Choose the rows that matter: the boundary values and the interesting combinations, not every integer in a range. A data table passes a structured grid to a single step, which is right for filling a form with many fields, and it is usually worth converting the grid into an object in the step definition so the rest of the code sees a model rather than a list of rows. A doc string passes a block of text to one step, which is right for a JSON payload, an email body or a template, and it should carry a content type so the editor highlights it. Keep both small: a data table with forty rows is a fixture that belongs in a file.",
   'code': r'''Scenario Outline: Refund decisions by delay
  Given the delivery arrived <hours> hours late
  When the customer requests a refund
  Then the refund is <decision>

  Examples: boundaries
    | hours | decision      |
    | 0     | refused       |
    | 23    | refused       |
    | 24    | refused       |
    | 25    | approved full |

Scenario: The refund email states the amount and the date
  Given the delivery arrived 26 hours late
  When the customer requests a refund
  Then the customer receives this email:
    """json
    {"template": "refund_approved", "amount": "1299.00", "currency": "INR",
     "credited_by": "2027-01-02"}
    """

Scenario: A partial refund for a damaged item
  Given an order with these lines
    | sku  | qty | price  | damaged |
    | A-1  | 2   | 649.00 | yes     |
    | B-7  | 1   | 199.00 | no      |
  When the customer requests a refund
  Then the refund covers only the damaged line''',
   'lang': 'text'},
  {'name': 'Living documentation and reporting',
   'body': "Because the scenarios execute, the report is generated from the truth: which rules exist, which examples pass, and which are not implemented yet. That makes a useful artefact for people who will never read the code, and a blunt one for the team, because a failing scenario is a rule that is currently broken. Tag scenarios by area and by risk so the report can be grouped for the reader who cares, and publish it where the business already looks rather than in a CI artefact nobody opens. What makes documentation living is not the tool but the commit: the same change updates the rule and the code, so they cannot drift. Two honest limits. Coverage of scenarios measures rules described, not code executed, so a report full of green scenarios says nothing about the branches nobody wrote a rule for. And a report nobody reads is a test suite with extra prose, which is why the three amigos conversation matters more than the formatting of the output.",
   'code': r'''// cucumber.js: two reports, one for the team and one for the reader
module.exports = {
  default: {
    require: ['steps/**/*.js', 'support/**/*.js'],
    format: ['progress',
             'html:reports/cucumber.html',        // for the business
             'json:reports/cucumber.json',        // for the dashboard
             'rerun:reports/rerun.txt'],          // for the fast second pass
    formatOptions: { snippetInterface: 'async-await' },
    worldParameters: { baseUrl: process.env.BASE_URL || 'http://localhost:3000' },
    parallel: 4,
    retry: 0,                                     // a flaky scenario is a bug, not a setting
  },
};

// tag by the reader and the risk, so the report can be sliced
// @refunds @money @regression @blocking''',
   'lang': 'javascript'},
  {'name': 'Browser level BDD with Cucumber and Playwright',
   'body': "A scenario is most convincing when it runs through the interface a person uses. Playwright gives you a browser with reliable waiting; Cucumber gives you the sentences. The pattern that stays maintainable is a thin step layer over a page-object layer: steps say what the user does, page objects know where the button is, so a redesign changes one file. One browser context per scenario, closed afterwards, and no shared login state unless the scenario says so, which is why storage state captured once and reused as a context option is the usual compromise for speed. Turn on tracing and capture a screenshot on failure, because a browser failure with no artifact is a rerun and a guess. Keep the browser suite small and aimed at journeys that cross pages; everything else belongs at the API layer, where a failure points at one thing and the run takes milliseconds. Parallel workers make the suite fast, and they also expose every piece of shared state the scenarios were quietly relying on.",
   'code': r'''// support/world.js
const { World, setWorldConstructor, Before, After, Status } = require('@cucumber/cucumber');
const { chromium } = require('playwright');

class BrowserWorld extends World {
  async open() {
    this.browser = await chromium.launch();
    this.context = await this.browser.newContext({
      baseURL: this.parameters.baseUrl,
      storageState: 'auth/consumer.json',        // a session captured once, reused
    });
    await this.context.tracing.start({ screenshots: true, snapshots: true });
    this.page = await this.context.newPage();
  }

  async close(scenario) {
    if (scenario.result.status === Status.FAILED) {
      await this.page.screenshot({ path: `reports/${scenario.pickle.name}.png`, fullPage: true });
      await this.context.tracing.stop({ path: `reports/${scenario.pickle.name}.zip` });
    }
    await this.context.close();
    await this.browser.close();
  }
}

setWorldConstructor(BrowserWorld);
Before(async function () { await this.open(); });
After(async function (scenario) { await this.close(scenario); });''',
   'lang': 'javascript'},
  {'name': 'Keeping scenarios honest: BDD anti patterns',
   'body': "The failure modes are well known and all of them are about the glue drifting away from the conversation. Scenarios written after the code, which document the implementation and never surprise anyone. Steps that click by selector, which break on a redesign that changed nothing for the user. One enormous scenario that tests everything and diagnoses nothing. Gherkin used as a test script rather than a specification, so the business never reads it and the three amigos never happens. A step library that grows to four hundred steps, most of them used once. Shared state between scenarios that makes the suite pass only in order. The test is simple: if nobody outside the team reads the scenarios, and the scenarios never change before the code does, the team has an expensive test suite with a marketing name. The fix is not a better tool. It is to write the scenario in the conversation, delete the steps nobody reuses, and treat a scenario that needs no discussion as a unit test that got lost.",
   'code': r'''# anti pattern: a script wearing a specification's clothes
Scenario: refund
  Given I go to /orders/42
  When I click "#refund-btn"
  And I wait 2 seconds
  Then I see ".toast-success"

# behaviour: the rule, in the words the business used
Scenario: Refund inside the 24 hour window
  Given the delivery arrived 26 hours late
  When the customer requests a refund
  Then the refund is approved in full
  And the customer is told the amount and the timeline''',
   'lang': 'text'},
  {'name': 'Hooks (before and after)',
   'body': "Hooks are the setup and teardown around a scenario, and they are where a BDD suite gets its isolation or loses it. A Before hook creates the world the scenario needs, a fresh browser context, a fresh customer, a clean database row set. An After hook closes what it opened and captures what a failure needs, a screenshot, a trace, the response body, so the next person can diagnose without a rerun. Both must survive failure: an After hook that throws on a missing page turns one failure into two and hides the first. Ordering matters when several hooks exist, so name them and order them explicitly rather than relying on file order, and scope a hook to a tag when it is expensive, since a login hook that runs for every scenario is minutes of the suite spent on the same three requests. Cucumber also has BeforeAll and AfterAll for work that is genuinely once per run, a database migration or a server start. Keep hooks short and dumb, and put any decision inside them behind a flag, because a hook is the hardest place in a suite to debug.",
   'code': r'''const { Before, After, BeforeAll, AfterAll } = require('@cucumber/cucumber');

let server;

BeforeAll(async function () {
  server = await startTestServer({ port: 0 });       // once per run, not per scenario
});

Before({ tags: '@database' }, async function () {
  await db.truncate(['orders', 'refunds']);          // only the scenarios that need it
  this.clock = fakeClock('2026-12-28T10:00:00+05:30');  // time under control
});

After(async function (scenario) {
  try {
    if (scenario.result.status === 'FAILED' && this.response) {
      console.log('last response', this.response.status, this.response.body);
    }
  } finally {
    await this.context?.close();                     // always, even after a failure
  }
});

AfterAll(async function () {
  await server?.close();
});''',
   'lang': 'javascript'},
  {'name': 'Test pyramid fit and scope',
   'body': "A BDD scenario is the most expensive test you can write: it starts a process, talks to a real surface, needs data, and takes a second where a unit test takes a millisecond. That cost sets its place. Scenarios sit at the top of the pyramid and cover rules and journeys, the things a person would describe in a meeting. Unit tests sit underneath and cover the branches inside those rules, including the ones a scenario would need twenty rows to reach. The middle, an API level scenario that calls the service without a browser, is usually the best value in a web application: it exercises the real contract, stays fast, and points at one component when it fails. A workable ratio for a product team is a few dozen scenarios covering the money and permission rules, a few hundred API tests, and thousands of unit tests. Two signs the pyramid has inverted: a suite that takes forty minutes to tell you a button moved, and a business rule with no scenario at all because writing one felt slow.",
   'code': r'''# a runtime budget per layer, checked in CI so the pyramid cannot quietly invert
import subprocess, sys, time

LAYERS = [
    ("unit",        ["pytest", "-q", "tests/unit"],             60),    # seconds
    ("api",         ["pytest", "-q", "tests/api"],              180),
    ("bdd",         ["npx", "cucumber-js", "--tags", "not @slow"], 240),
    ("browser-bdd", ["npx", "cucumber-js", "--tags", "@journey"], 300),
]

for name, cmd, budget in LAYERS:
    started = time.time()
    rc = subprocess.call(cmd)
    took = time.time() - started
    print(f"{name}: {took:.0f}s of a {budget}s budget, exit {rc}")
    if took > budget:
        sys.exit(f"{name} exceeded its budget: move cases down a layer")''',
   'lang': 'python'},
  {'name': 'Test data management',
   'body': "Most flaky BDD suites are a data problem wearing a timing costume. Three habits fix it. Every scenario creates the data it needs, through the application's own API where one exists and through a factory where it does not, so a scenario reads as a complete story instead of depending on a seed file somebody updated last year. Every scenario uses values that cannot collide with another run, an email with a timestamp or a uuid, so two parallel workers cannot fight over the same customer. And every scenario starts from a known state, either a truncated set of tables or a transaction rolled back at the end, so order does not matter. Production copies are tempting and dangerous: they are large, they contain personal data, and they make a suite depend on a snapshot that drifts. Where a copy is unavoidable, mask the personal columns on the way in and keep the copy versioned. Time is data too: freeze the clock in the world and advance it deliberately, or a scenario that depends on 24 hours will pass in the morning and fail at midnight.",
   'code': r'''import uuid
from datetime import datetime, timezone

def make_customer(api, **overrides):
    """Every scenario builds its own customer; nothing is shared, nothing collides."""
    body = {
        "email": f"bdd-{uuid.uuid4().hex[:12]}@example.com",   # unique per run, per worker
        "name": "BDD Customer",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    body.update(overrides)
    return api.post("/test/customers", json=body).json()

def make_order(api, customer_id, lines=None):
    lines = lines or [{"sku": "A-1", "qty": 1, "price_minor": 64900}]
    return api.post("/test/orders", json={"customer_id": customer_id, "lines": lines}).json()

# and the reset that runs before a @database scenario
def reset(db):
    db.execute("TRUNCATE orders, order_lines, refunds RESTART IDENTITY CASCADE")''',
   'lang': 'python'},
  {'name': 'Shared state between steps',
   'body': "Steps in one scenario have to hand values to each other, and how they do it decides whether the suite can run in parallel. The World object is the answer: a per-scenario context that Cucumber creates fresh for every scenario, so two workers running at once never see each other's data. A module level variable, a global, or a static property on a page object looks like the same thing and is not, because it is shared across scenarios in the same process and across workers in some configurations, and the suite then passes alone and fails in CI. The second rule is that state is passed by value, not by assumption: a step that creates an order stores its id on the world, and the next step reads it, rather than both steps agreeing on a fixed id. The third is that no step should depend on another having run, which is why an implicit ordering, the third step in the file always running before the fourth, is the thing to look for when a scenario fails only in a full run. If two steps need the same thing, one of them should create it.",
   'code': r'''// support/world.js: one fresh context per scenario, nothing module level
const { World, setWorldConstructor } = require('@cucumber/cucumber');

class ApiWorld extends World {
  constructor(options) {
    super(options);
    this.ids = {};                 // per scenario: customer, order, refund
    this.lastResponse = null;
  }
}

setWorldConstructor(ApiWorld);

// steps share through the world, never through a module scope
Given('a customer with a delivered order', async function () {
  this.ids.customer = (await api.createCustomer()).id;
  this.ids.order = (await api.createDeliveredOrder(this.ids.customer)).id;
});

When('the customer requests a refund', async function () {
  this.lastResponse = await api.requestRefund(this.ids.order);   // value, not a convention
});

Then('the refund is approved in full', function () {
  if (!this.lastResponse) throw new Error('no response: the When step did not run');
  if (this.lastResponse.body.decision !== 'approved_full') {
    throw new Error(`expected approved_full, got ${this.lastResponse.body.decision}`);
  }
});''',
   'lang': 'javascript'},
 ],
  'worked': [
    {
      'title': 'A refund rule that three people described three ways',
      'problem': 'Support says a refund is available for 24 hours after delivery. Development built a 24 hour window from dispatch. The product manager believes weekends do not count. The first production complaint arrives on a Monday.',
      'steps': [
        {
          'text': 'Write the examples together, on the spot, with all three people in the room. The disagreement surfaces at example three, which is the point of the exercise.',
          'code': r"""Scenario: Delivered Friday, refund requested Monday
  Given the delivery arrived on Friday at 18:00
  When the customer requests a refund on Monday at 09:00
  Then the refund is approved in full""",
          'lang': 'gherkin',
        },
        {
          'text': 'Add the boundary examples that the argument was really about: 24 hours exactly, 24 hours and one minute, and a weekend inside the window.',
          'code': r"""Scenario Outline: Window measured from delivery
  Given the delivery arrived <elapsed> ago
  When the customer requests a refund
  Then the refund is <decision>

  Examples:
    | elapsed        | decision |
    | 23 hours       | approved |
    | 24 hours       | approved |
    | 24 hours 1 min | refused  |
    | 70 hours       | refused  |""",
          'lang': 'gherkin',
        },
        {
          'text': 'Make the steps declarative so the scenarios survive a UI redesign: no selectors, no URLs, no waiting.',
          'code': r"""Given('the delivery arrived {duration} ago', async function (duration) {
  this.order = await api.deliveredOrder({ customerId: this.customer.id, elapsed: duration });
});

When('the customer requests a refund', async function () {
  this.refund = await api.requestRefund(this.order.id);
});""",
          'lang': 'js',
        },
        {
          'text': 'Pin the decision in one place. The policy lives in code with a single constant, and the scenarios are the specification that proves it.',
          'code': r"""const REFUND_WINDOW = 24 * 60 * 60 * 1000;      // from delivery, calendar time
export const refundable = (order, now) => now - order.deliveredAt <= REFUND_WINDOW;""",
          'lang': 'js',
        },
      ],
      'final': 'One agreed rule, four boundary scenarios, and a policy constant that both support and development can point at.',
    },
    {
      'title': 'A Gherkin suite that takes 40 minutes and finds nothing',
      'problem': 'Two years of scenarios, 600 of them, all driving a browser. A run takes 40 minutes, fails randomly on three, and nobody has read a scenario file since the person who wrote them left.',
      'steps': [
        {
          'text': 'Measure what each scenario is really doing. Most will be unit-level checks smuggled into a browser: validation messages, field formats, arithmetic.',
          'code': r"""grep -c "Scenario:" features/**/*.feature     # 600
# of those, how many need a browser at all? count steps that name a page
grep -l "I am on\|I click" features/**/*.feature | wc -l""",
          'lang': 'bash',
        },
        {
          'text': 'Split the layers. Move the rules to API-level steps and leave a dozen real journeys in the browser. The scenarios stay readable; the runtime collapses.',
          'code': r"""// before: 600 browser scenarios, 40 minutes
// after:  40 API scenarios + 12 browser journeys, 90 seconds
Given('a customer with a delivered order', async function () {
  this.order = await api.deliveredOrder();     // no browser
});""",
          'lang': 'js',
        },
        {
          'text': 'Delete the scenarios nobody would read. If a scenario repeats a rule already covered, or documents a screen that no longer exists, it is a liability that runs on every commit.',
          'code': r"""# a scenario worth keeping states a rule a person would recognise
Scenario: Refund refused after the window closes
# a scenario worth deleting asserts a CSS class
Scenario: refund button has class btn-primary""",
          'lang': 'gherkin',
        },
        {
          'text': 'Put the report in front of the people who asked for the feature, and tag by owner so a red scenario has a name attached to it.',
          'code': r"""@refunds @owner:support
Feature: Refunds for late deliveries

# report published per run, grouped by tag, linked in the support channel""",
          'lang': 'gherkin',
        },
      ],
      'final': 'A ninety-second suite, a dozen browser journeys that matter, and scenarios that a support lead reads and occasionally corrects.',
    },
    {
      'title': 'A checkout journey that passed while checkout was broken',
      'problem': 'The browser scenario clicks Pay and asserts a success message appears. A release ships where the payment provider rejects every card, because the test environment used a stub that always succeeded.',
      'steps': [
        {
          'text': 'Notice the seam: the stub answered for the provider, so the scenario never exercised the failure the provider actually returns.',
          'code': r"""// the stub in the test environment
await page.route('**/payments/**', (r) => r.fulfill({ status: 200, body: '{"status":"captured"}' }));""",
          'lang': 'js',
        },
        {
          'text': 'Add the failure scenarios first, at the API layer where they are cheap: a declined card, a provider timeout, and a duplicate submit.',
          'code': r"""Scenario: Card declined
  Given a customer at checkout with a card the provider declines
  When the customer pays
  Then the order is not created
  And the customer is told the card was declined
  And no money is taken""",
          'lang': 'gherkin',
        },
        {
          'text': 'Then keep one browser journey for the happy path and one for a decline, with the provider stubbed to return the real error shape, captured from the sandbox.',
          'code': r"""// recorded from the sandbox, so the shape cannot drift silently
const DECLINE = { status: 402, body: { error: { code: 'card_declined', decline_code: 'insufficient_funds' } } };
await page.route('**/payments/**', (r) => r.fulfill(DECLINE));""",
          'lang': 'js',
        },
        {
          'text': 'Add a contract check that runs against the sandbox nightly, so a change in the provider’s error shape fails a job with the provider’s name on it rather than a checkout scenario.',
          'code': r"""# nightly.yml
- run: npm run test:contract:payments   # real sandbox, real decline card""",
          'lang': 'yaml',
        },
      ],
      'final': 'Three failure scenarios that fail loudly, one browser journey per outcome, and a nightly contract job that owns the provider shape.',
    },
    {
      'title': 'Example mapping that saved a sprint',
      'problem': 'A story called "flexible cancellation" is estimated at eight days. Nobody can say what it means, and the estimate is a guess dressed as a number.',
      'steps': [
        {
          'text': 'Run the 25-minute session with product, development and testing. Yellow card for the story, blue cards for rules.',
          'code': r"""Story:  Flexible cancellation
Rules:  free before 24h | 50% between 24h and 2h | none inside 2h | refund to original method""",
          'lang': 'text',
        },
        {
          'text': 'Write one example per rule and watch the red cards accumulate. The red cards are the real work, and they are usually policy questions nobody has asked.',
          'code': r"""Questions:
  - does the 24h clock use the booking timezone or the customer's?
  - partial cancellation of a multi-room booking: per room or whole booking?
  - what happens to a non-refundable add-on inside the free window?""",
          'lang': 'text',
        },
        {
          'text': 'Turn the answered rules into scenarios and leave the unanswered ones out. The story is now either smaller or blocked, and both are useful facts a week before the sprint.',
          'code': r"""Scenario: Free cancellation 25 hours before check-in
  Given a booking with check-in in 25 hours
  When the customer cancels
  Then the full amount is refunded

Scenario: Half refund inside 24 hours
  Given a booking with check-in in 6 hours
  When the customer cancels
  Then half the amount is refunded""",
          'lang': 'gherkin',
        },
        {
          'text': 'Re-estimate against the scenarios, not the story. Eight days became three days of build plus a decision from the business, which is a different and more honest plan.',
          'code': r"""# before: 8 days, unknown scope
# after:  3 days for the 6 answered rules
#         blocked on: timezone policy, add-on treatment""",
          'lang': 'text',
        },
      ],
      'final': 'A story split into six buildable rules, two policy questions escalated, and an estimate that survived contact with the code.',
    },
  ],
  'mistakes': [
    {
      'title': 'Writing the Gherkin after the code',
      'wrong': r"""// the feature was built last sprint; the file was written this week
Scenario: refund
  Given I call POST /refunds with order 42
  Then the response is 200""",
      'right': r"""Scenario: Refund inside the 24 hour window
  Given the delivery arrived 26 hours late
  When the customer requests a refund
  Then the refund is approved in full""",
      'why': 'A scenario written from the code can only describe what the code does, including its mistakes. It never causes a disagreement, so the conversation that BDD exists for never happens. The file becomes a second, slower copy of the tests.',
    },
    {
      'title': 'Steps that click on selectors',
      'wrong': r"""When('I click "#refund-btn"', async function () {
  await this.page.click('#refund-btn');
});""",
      'right': r"""When('the customer requests a refund', async function () {
  await this.ordersPage.requestRefund();     // the page object owns the selector
});""",
      'why': 'A scenario naming a CSS selector describes the implementation, so it breaks on every redesign and cannot be read by the person who wrote the requirement. The selector belongs in a page object, where one change fixes every scenario.',
    },
    {
      'title': 'One scenario that tests everything',
      'wrong': r"""Scenario: the whole checkout
  Given a customer, a cart, a coupon, a saved card, an address...
  When they check out, then track the order, then request a refund
  Then 40 things are true""",
      'right': r"""Scenario: Checkout with a valid coupon
Scenario: Checkout with an expired coupon
Scenario: Refund after a completed checkout""",
      'why': 'A long scenario fails at one unknown point and tells you nothing about which rule broke. Separate scenarios give separate diagnoses, run in parallel, and each one is a sentence a person can hold in their head.',
    },
    {
      'title': 'Using BDD as a test-scripting tool',
      'wrong': r"""# a 600-scenario browser suite nobody outside QA has read
# every field validation, every CSS class, every API status code""",
      'right': r"""# scenarios for the rules the business argues about
# unit tests for the validation, API tests for the status codes""",
      'why': 'When Gherkin becomes a scripting language, the suite gets slow and the document stops being read. The cost is real and the benefit, a shared understanding, is gone. Keep scenarios for behaviour worth discussing and use cheaper layers for the rest.',
    },
    {
      'title': 'Shared state between scenarios',
      'wrong': r"""let token;      // module scope: reused across scenarios
Given('a signed-in customer', async function () {
  token = token || await api.login();      // and now every scenario shares one session
});""",
      'right': r"""Given('a signed-in customer', async function () {
  this.customer = await api.createCustomer();
  this.token = await api.login(this.customer);   // per scenario, on the World
});""",
      'why': 'Shared state makes scenarios order-dependent and impossible to run in parallel. A failure then depends on which scenario ran first, which is the most expensive kind of bug to diagnose.',
    },
  ],
  'interview': [
    {
      'q': 'What problem does BDD solve that TDD does not?',
      'a': 'TDD verifies that code does what the developer intended; BDD first establishes what everyone intends. The output of a BDD conversation is an example that product, development and testing have all agreed to, written in words they share. That catches requirement disagreements, which unit tests cannot, because the unit test was written from the same misunderstanding.',
    },
    {
      'q': 'Walk me through what happens from a feature file to a passing test.',
      'a': 'Cucumber parses the feature file into scenarios and steps. For each step it matches the text against step definitions using Cucumber expressions or regex, passing captured values as arguments. The step body drives the system through the application surface and stores state on the World, which is created fresh for each scenario. Hooks run before and after. Results are attached to the scenario, and formatters write reports.',
    },
    {
      'q': 'What belongs in a Background, and what does not?',
      'a': 'Only setup that every scenario in the file genuinely needs and that reads as context: a signed-in customer, a delivered order. Anything that is part of the behaviour under test belongs in the scenario, because a reader must be able to see the precondition that matters. A Background that grows into a dozen steps hides the scenario and usually means the file contains two different features.',
    },
    {
      'q': 'A scenario fails intermittently in CI. How do you diagnose it?',
      'a': 'Reproduce with the seed and run it alone, then in the full suite, then in parallel. Check the usual four: a shared World or module-level state leaking between scenarios, an assertion that runs before the UI or API settled, a dependency on real time or timezone, and shared test data such as a fixed email address that two parallel scenarios both create.',
    },
    {
      'q': 'When is a scenario outline the wrong choice?',
      'a': 'When the rows describe different behaviours rather than the same behaviour with different values. A twelve-row outline whose rows take different paths is a table of unrelated tests wearing one name, and a failure tells you a row number instead of a rule. Use separate scenarios when the steps or the meaning differ, and keep outlines for boundary tables of one rule.',
    },
    {
      'q': 'How do you keep a large Gherkin suite fast?',
      'a': 'Layer it. Most rules go through the API, where a scenario takes milliseconds and a failure points at one service. A dozen journeys go through the browser, because that is where wiring breaks. Run scenarios in parallel with isolated data per scenario, tag the slow layer out of the pre-commit run, and delete scenarios that repeat a rule already covered.',
    },
    {
      'q': 'How would you introduce BDD to a team that already writes tests?',
      'a': 'Start with the conversation, not the tool. Run example mapping on the next two stories and let the team see the questions that surface. Then automate only the examples that came out of that session, at the cheapest layer that can express them. The measure of success is not the number of feature files; it is whether a story gets smaller and clearer before the sprint starts.',
    },
    {
      'q': 'What is the three amigos, and why three specifically?',
      'a': 'Product, development and testing, because each holds a different kind of knowledge: what the business wants, what the system can do, and what will break. Two of them usually agree too easily. The third perspective is what turns an assumption into a question, and example mapping gives that conversation a structure and a time box.',
    },
    {
      'q': 'How do you decide between a browser scenario, an API scenario and a unit test for a rule?',
      'a': 'Ask what could break that only that layer can see. A pricing rule can break in the calculation (unit), in the endpoint contract (API), or in the screen that shows it (browser). Write the rule once at the cheapest layer that catches its likely failure, and add a browser journey only for the flows where the wiring itself is the risk.',
    },
    {
      'q': 'A manager wants Gherkin files as documentation for the whole product. What do you say?',
      'a': 'That scenarios are a good document of decisions, and a bad document of a system. They record the rules the team argued about, in the order they were decided, which is genuinely useful. They do not describe architecture, data or edge cases nobody discussed. Better: keep the scenarios tight and honest, publish the generated report, and let the scenarios be the record of the rules rather than an attempt at a manual.',
    },
  ],
  'practice': [
    {
      'task': 'Take one rule from an existing product (a discount, a cancellation window, a limit) and write five scenarios that a non-technical colleague can read and correct.',
      'good': 'The scenarios use business vocabulary, no selectors or URLs, and at least one boundary case. The colleague can point at a scenario and say what is wrong with it without asking a question.',
    },
    {
      'task': 'Run a 25-minute example mapping session on a story you already know, alone or with two colleagues, and produce the yellow, blue, green and red cards.',
      'good': 'The red cards are real policy questions, at least one of them uncomfortable. The story either got smaller or got blocked, and both outcomes are written down.',
    },
    {
      'task': 'Convert a slow browser scenario into an API scenario plus one browser journey, and measure the runtime before and after.',
      'good': 'The rule is still covered, the browser keeps only the journey that needs it, and the candidate can explain which failure each layer can now catch that the other cannot.',
    },
  ],
  'next': [
    ['Cucumber documentation: Gherkin reference', 'https://github.com/cucumber/gherkin'],
    ['Cucumber.js documentation', 'https://github.com/cucumber/cucumber-js'],
    ['Dan North: Introducing BDD', 'https://dannorth.net/introducing-bdd/'],
    ['Playwright documentation', 'https://playwright.dev/docs/intro'],
  ],
}

COMPANY = [
  {
    'title': 'A bank onboarding journey specified with the compliance team',
    'context': 'A retail bank rebuilds customer onboarding: identity check, address verification, sanctions screening, account creation. Compliance signs off the rules, engineering builds them, and an auditor asks for evidence that the running system matches the approved policy. The scenarios are the evidence, because the same file that the auditor reads is the file that runs before every release.',
    'flow': [
      {
        'step': 'Compliance writes the rules as examples in a shared document, in the language of the policy, with the specific customer situations that keep coming up in complaints.',
        'code': r"""@onboarding @compliance
Feature: Identity verification for new accounts

  Scenario: Address proof older than 90 days
    Given an applicant whose address proof is 91 days old
    When the application is submitted
    Then the application is referred for manual review
    And the applicant is asked for a recent document""",
        'lang': 'gherkin',
      },
      {
        'step': 'Each step maps to the API the mobile app calls, not to the app itself, so a scenario can run in seconds and a failure names the service that broke the rule.',
        'code': r"""When('the application is submitted', async function () {
  this.res = await api.post('/applications', { applicant: this.applicant, documents: this.docs });
});

Then('the application is referred for manual review', function () {
  assert.equal(this.res.body.decision, 'REFER');
  assert.equal(this.res.body.reason, 'ADDRESS_PROOF_EXPIRED');
});""",
        'lang': 'js',
      },
      {
        'step': 'The screening service is stubbed with recorded responses from the vendor sandbox, so a scenario about address proof never depends on a sanctions list that changes hourly.',
        'code': r"""Given('an applicant who is not on a sanctions list', async function () {
  await vendor.stubScreening({ result: 'clear', reference: 'rec-8812' });
});""",
        'lang': 'js',
      },
      {
        'step': 'Tags carry the audit trail: every scenario is tagged with the policy clause it proves, and the report groups by clause so the auditor can jump from rule to evidence.',
        'code': r"""@policy:AML-4.2 @policy:ADDR-1.1
Scenario: Address proof older than 90 days
# report.html grouped by @policy tag, archived per release""",
        'lang': 'gherkin',
      },
      {
        'step': 'A nightly contract run against the vendor sandbox keeps the stubs honest, and a red run blocks the release train rather than an individual merge.',
        'code': r"""# .github/workflows/nightly.yml
- run: npx cucumber-js --profile contract   # real sandbox, recorded and diffed""",
        'lang': 'yaml',
      },
    ],
    'failures': [
      {
        'what': 'A rule that passed in tests was rejected in the audit',
        'why': 'The scenario proved the API decision but not the customer-visible message, and the policy required specific wording on the referral letter.',
        'fix': 'Assert the message template id in the same scenario, so the policy clause and the customer communication are proven together.',
      },
      {
        'what': 'Scenarios went red for a week after a vendor changed a field name',
        'why': 'Stubs were hand-written from an old vendor document and nothing compared them with the live sandbox, so the drift was invisible until a release.',
        'fix': 'Generate the stub fixtures from a recorded sandbox response and run the contract profile nightly, failing on any shape difference.',
      },
      {
        'what': 'Compliance stopped reading the scenarios after two months',
        'why': 'Developers began editing step wording and adding implementation detail, so the file no longer read like policy and the compliance team lost trust in it.',
        'fix': 'Put the feature files under review by the compliance owner, and add a lint step that rejects steps naming endpoints, selectors or status codes.',
      },
    ],
    'question': 'When a policy clause and a scenario disagree, which one is the source of truth, and who has the authority to change the other?',
  },
  {
    'title': 'A travel platform where scenarios are the contract with operations',
    'context': 'A travel booking platform sells multi-leg trips. Operations handles changes, cancellations and no-shows by hand when the rules fail. The team writes scenarios jointly with the operations lead, who is not technical but knows every real case the rules get wrong, and those scenarios run against the booking API on every deploy.',
    'flow': [
      {
        'step': 'The operations lead describes the last five problem cases from the queue. Each becomes a scenario with the real dates and fare classes, anonymised.',
        'code': r"""Feature: Changing one leg of a multi-leg booking

  Scenario: Change the outbound leg after the return is ticketed
    Given a booking with a ticketed return on 2026-05-20
    And an outbound leg on 2026-05-12
    When the customer moves the outbound leg to 2026-05-14
    Then the fare difference is charged
    And the return leg stays ticketed
    And the customer is told the new check-in time""",
        'lang': 'gherkin',
      },
      {
        'step': 'Steps drive the booking API with a fixture that builds a realistic multi-leg booking, so the scenario is short and the setup is not copied into every file.',
        'code': r"""Given('a booking with a ticketed return on {isoDate}', async function (date) {
  this.booking = await api.createBooking({
    legs: [{ from: 'BOM', to: 'DEL', on: '2026-05-12' }, { from: 'DEL', to: 'BOM', on: date }],
    ticketed: true, fareClass: 'Y',
  });
});""",
        'lang': 'js',
      },
      {
        'step': 'The fare rules come from a fake pricing service seeded with the airline’s published table, so a scenario asserting a fare difference stays stable when the live table changes.',
        'code': r"""await pricing.seed({ 'BOM-DEL': { Y: 8400, differenceRule: 'fare-class' } });""",
        'lang': 'js',
      },
      {
        'step': 'The operations lead reviews new scenarios in the pull request, in the same interface the team uses, and her approval is part of the merge. That is what keeps the wording honest.',
        'code': r"""# pull request template
- [ ] scenarios reviewed by @ops-lead
- [ ] every new scenario names a real case from the queue""",
        'lang': 'text',
      },
      {
        'step': 'A weekly report lists every scenario that changed and every one that failed in production replay, which is how the team finds the rules that operations is quietly working around.',
        'code': r"""npx cucumber-js --format json:reports/weekly.json
node scripts/replay-production.mjs --since 7d --report reports/replay.json""",
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'A change broke a case operations handled daily and no scenario covered',
        'why': 'The suite covered the rules as written in the policy, and the real case was an exception the policy did not mention: a partially flown leg.',
        'fix': 'Replay a week of production bookings through the scenarios weekly, and add a scenario for every case that no scenario matched.',
      },
      {
        'what': 'A scenario passed while the customer received the wrong price',
        'why': 'The assertion checked the booking status but not the amount charged, because the amount was considered a separate concern.',
        'fix': 'Assert money in the same scenario that changes a booking: status, fare difference and the total on the confirmation.',
      },
      {
        'what': 'The operations lead stopped attending the review after a month',
        'why': 'Scenarios started to include implementation vocabulary, and reading them took longer than answering a question in chat.',
        'fix': 'Keep a vocabulary list in the repo and review scenarios for readability first; a scenario that needs a glossary entry to be understood gets rewritten.',
      },
    ],
    'question': 'When operations works around a rule every day, is the workaround a bug to fix or a rule to write down, and who decides before the next release?',
  },
]

PROJECTS = [
  {
    'title': 'A booking flow in Gherkin, run through Playwright',
    'brief': 'Write scenarios for a small hotel booking site with a real browser underneath, covering search, room selection, guest details and a declined card, with the failure cases written first.',
    'time': 'One weekend',
    'stack': 'Node 20, @cucumber/cucumber, Playwright, a local Express app',
    'steps': [
      {
        'text': 'Set up Cucumber with a World that owns the browser and closes it after every scenario, so no state survives between scenarios.',
        'code': r"""// support/world.js
const { World, setWorldConstructor, Before, After } = require('@cucumber/cucumber');
const { chromium } = require('playwright');
class W extends World {
  async open() {
    this.browser = await chromium.launch();
    this.context = await this.browser.newContext({ baseURL: this.parameters.baseUrl });
    this.page = await this.context.newPage();
  }
}
setWorldConstructor(W);
Before(async function () { await this.open(); });
After(async function () { await this.browser.close(); });""",
        'lang': 'js',
      },
      {
        'text': 'Write the declined-card scenario before the happy path, because that is the one the business loses money on.',
        'code': r"""Scenario: Card declined at payment
  Given a guest booking a double room for 2 nights
  When they pay with a card the provider declines
  Then the booking is not confirmed
  And the room is released back to inventory""",
        'lang': 'gherkin',
      },
      {
        'text': 'Keep the step layer thin and put selectors in page objects, so a redesign changes one file instead of forty scenarios.',
        'code': r"""When('they pay with a card the provider declines', async function () {
  await this.checkoutPage.payWithDeclinedCard();
});
// pages/checkout.page.js owns every selector""",
        'lang': 'js',
      },
      {
        'text': 'Run it in CI with an HTML report and one retry, and treat a retry that passes as a bug to fix rather than a green run.',
        'code': r"""npx cucumber-js --format html:reports/cucumber.html --retry 1 --parallel 2""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Scenarios run through a real browser and reset state between each one',
      'The declined-card and sold-out cases exist and fail when the app regresses',
      'No scenario mentions a selector',
      'The HTML report is readable by someone who has never seen the code',
    ],
    'learn': 'The World object, hooks, Cucumber expressions, page objects and the discipline of keeping scenarios declarative.',
  },
  {
    'title': 'An example-mapping session turned into executable scenarios',
    'brief': 'Pick a real story, run a 25-minute example mapping session, then implement the agreed examples as API-level scenarios with a fake repository underneath.',
    'time': 'One evening',
    'stack': 'Node 20, @cucumber/cucumber, an in-memory repository, a small HTTP service',
    'steps': [
      {
        'text': 'Produce the cards first, in text: story, rules, examples, questions. Keep the questions in the repo next to the feature file.',
        'code': r"""# docs/stories/cancellation.md
Story: Flexible cancellation
Rules: free before 24h | 50% inside 24h | none inside 2h
Questions: timezone of the 24h clock? multi-room bookings?""",
        'lang': 'text',
      },
      {
        'text': 'Write one scenario per rule, and leave the unanswered questions out of the suite with a tagged, skipped placeholder so the gap is visible.',
        'code': r"""@wip @question:timezone
Scenario: Cancellation at the 24 hour boundary
  Given a booking with check-in in exactly 24 hours
  When the customer cancels
  Then the full amount is refunded""",
        'lang': 'gherkin',
      },
      {
        'text': 'Implement the steps against the service with an in-memory repository, so the suite runs in milliseconds and a failure names the rule that broke.',
        'code': r"""Given('a booking with check-in in {int} hours', async function (hours) {
  this.booking = await api.createBooking({ checkIn: addHours(now, hours) });
});""",
        'lang': 'js',
      },
      {
        'text': 'Close the loop: when the business answers a question, unskip the scenario, make it pass, and delete the question from the doc.',
        'code': r"""npx cucumber-js --tags "not @wip"        # the gate
npx cucumber-js --tags "@wip"            # the visible gaps""",
        'lang': 'bash',
      },
    ],
    'done': [
      'Every rule has a scenario, and every open question has a skipped placeholder',
      'The scenarios run in under a second because nothing touches a browser',
      'The story document and the feature file agree on the rules',
      'A question answered by the business turns into a passing scenario the same day',
    ],
    'learn': 'Example mapping as a scoping tool, tags as a way to make gaps visible, and API-level scenarios as the cheap default layer.',
  },
  {
    'title': 'A living documentation pipeline',
    'brief': 'Publish the Cucumber report on every merge so the rules, their status and the gaps are readable by people who never open the repository.',
    'time': 'A few hours',
    'stack': 'Cucumber JSON output, a small Node script, GitHub Pages',
    'steps': [
      {
        'text': 'Emit JSON alongside the console output, and keep it as a build artefact so the history is available per commit.',
        'code': r"""npx cucumber-js --format json:reports/cucumber.json --format progress""",
        'lang': 'bash',
      },
      {
        'text': 'Turn the JSON into a page grouped by tag, with each rule, its scenarios and the last status, and a visible list of skipped ones.',
        'code': r"""const report = require('./reports/cucumber.json');
const byTag = groupBy(report.flatMap((f) => f.elements), (s) => s.tags[0]?.name ?? '@untagged');""",
        'lang': 'js',
      },
      {
        'text': 'Publish it on every merge to main, and link it from the team channel so the first place someone looks for a rule is the report.',
        'code': r"""- run: node scripts/publish-report.mjs
- uses: actions/deploy-pages@v4""",
        'lang': 'yaml',
      },
      {
        'text': 'Add a stale check: a scenario that has not changed while the code it covers changed five times is a scenario nobody is reading.',
        'code': r"""git log --since=90d --name-only -- 'features/**' | sort | uniq -c | sort -n | head""",
        'lang': 'bash',
      },
    ],
    'done': [
      'A published page lists every rule with its scenarios and status',
      'Skipped and WIP scenarios are visible rather than hidden',
      'The page updates on every merge without a manual step',
      'A stale-scenario check runs on a schedule and names candidates for deletion or rewrite',
    ],
    'learn': 'Report generation, tags as a document structure, and the habit of making the suite readable to the people it is written for.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'practical', 'practical', 'debugging', 'practical',
  'system design', 'system design', 'practical', 'system design', 'practical',
]

DIAGRAMS = {
  'concept': {
    'From TDD to BDD: behaviour over implementation': {
      'svg': chain([
        {'t': 'Story', 's': 'a wish in business words', 'f': 'a vague story produces scenarios nobody can argue with'},
        {'t': 'Conversation', 's': 'product, development, testing', 'f': 'skipping it turns BDD into syntax practice'},
        {'t': 'Examples', 's': 'concrete inputs and outcomes', 'f': 'examples that avoid the hard case hide the disagreement'},
        {'t': 'Scenarios', 's': 'Gherkin, declarative, one action', 'f': 'scripted steps make the file unreadable to the business'},
        {'t': 'Automation', 's': 'step definitions drive the real system', 'f': 'logic in steps duplicates the code under test'},
        {'t': 'Report', 's': 'rules, status, gaps', 'f': 'a report nobody opens is documentation nobody reads'},
      ]),
      'caption': 'Where the value is created, and where each stage can quietly turn into a test-scripting exercise.',
      'steps': steps(
        ('Story', 'States the change in language the business already uses.',
         'A sentence with an actor, an action and a reason.',
         'A story written as a technical task gives the conversation nothing to disagree about.'),
        ('Conversation', 'Surfaces the disagreement while it is still cheap.',
         'Shared examples and a list of open questions.',
         'Without the three perspectives, the examples encode one person’s assumptions and the suite proves the wrong rule.'),
        ('Examples', 'Makes each rule concrete enough to check.',
         'Boundary values, real customer situations, edge cases.',
         'Examples chosen to be easy produce scenarios that pass and rules that fail in production.'),
        ('Scenarios', 'Writes the examples down in a form that can run.',
         'Feature files with one action per scenario.',
         'Steps that name endpoints or selectors turn a specification into a script, and the business stops reading it.'),
        ('Automation', 'Connects each sentence to the real system.',
         'Step definitions and a World, driving the application surface.',
         'Business logic inside a step means the test and the product can disagree while both pass.'),
        ('Report', 'Publishes what is proven and what is missing.',
         'A per-rule status page, including skipped scenarios.',
         'A report generated and never opened leaves the team without the feedback that justifies the cost.'),
      ),
    },
    'Step definitions and the glue layer': {
      'svg': chain([
        {'t': 'Feature file', 's': 'Given, When, Then in plain words', 'f': 'two steps with the same text and different meaning'},
        {'t': 'Matcher', 's': 'Cucumber expression or regex', 'f': 'a greedy pattern captures the wrong group'},
        {'t': 'Step body', 's': 'drives the app, no business logic', 'f': 'logic in a step duplicates the product'},
        {'t': 'World', 's': 'per-scenario state and fixtures', 'f': 'module-level state leaks between scenarios'},
        {'t': 'Application', 's': 'HTTP surface, or browser via page objects', 'f': 'a selector in a step breaks on redesign'},
        {'t': 'Result', 's': 'pass, fail, or undefined step', 'f': 'an undefined step is skipped and looks green'},
      ]),
      'caption': 'The glue layer, and the six places a suite stops telling the truth.',
      'steps': steps(
        ('Feature file', 'States the behaviour in sentences a person wrote.',
         'Step text with parameters where values vary.',
         'The same sentence used for two meanings forces an ambiguous matcher, and the wrong step runs.'),
        ('Matcher', 'Binds the sentence to exactly one step definition.',
         'Captured arguments passed to the step body.',
         'An unanchored regex matches a prefix and silently captures the wrong value.'),
        ('Step body', 'Performs the action and stores the result.',
         'State on the World, ready for the Then step.',
         'Assertions and business rules inside a step mean the scenario can pass while the product is wrong.'),
        ('World', 'Holds per-scenario context.',
         'A fresh object for each scenario.',
         'Module-level variables shared across scenarios create order dependence and break parallelism.'),
        ('Application', 'Runs the real surface the user touches.',
         'An HTTP response or a rendered page.',
         'A step that clicks by selector breaks on a redesign that changed nothing for the user.'),
        ('Result', 'Reports the outcome of the scenario.',
         'Pass, fail with a line number, or undefined.',
         'An undefined step is reported as pending, and a suite full of them looks like progress.'),
      ),
    },
    'Scenario outlines, data tables, and doc strings': {
      'svg': chain([
        {'t': 'One rule', 's': 'the same steps every time', 'f': 'two different rules in one outline'},
        {'t': 'Examples table', 's': 'values change, steps do not', 'f': 'a row that takes a different path'},
        {'t': 'Data table', 's': 'a grid for one step', 'f': 'a table used as a database fixture'},
        {'t': 'Doc string', 's': 'a block of text for one step', 'f': 'a payload nobody validates'},
        {'t': 'Readable file', 's': 'a reader sees the boundaries', 'f': 'twelve rows that hide four behaviours'},
      ]),
      'caption': 'Three ways to pass data into a scenario, and the point where each stops being readable.',
      'steps': steps(
        ('One rule', 'Confirms the rows describe the same behaviour.',
         'A single set of steps that fits every row.',
         'An outline whose rows need different steps is several scenarios wearing one name.'),
        ('Examples table', 'Supplies the varying values.',
         'A row per case, with the boundary cases included.',
         'A row that exercises a different path produces a failure reported as a row number, not a rule.'),
        ('Data table', 'Passes a structured grid to one step.',
         'A table the step reads as rows and columns.',
         'A large table becomes a fixture nobody maintains and a scenario nobody reads.'),
        ('Doc string', 'Passes a block of text to one step.',
         'A payload, an email body, a JSON document.',
         'An unvalidated payload in a doc string drifts from the real schema and the test passes on invalid input.'),
        ('Readable file', 'Keeps the file something a person can scan.',
         'A feature file a non-technical colleague can correct.',
         'Length alone is the warning sign: if the table is longer than the rule, the data belongs in a fixture file.'),
      ),
    },
  },
}

VIDEOS = {
  'From TDD to BDD: behaviour over implementation': {
    'id': 'Bq_oz7nCNUA', 'title': 'Test Driven Development vs Behavior Driven Development',
    'channel': 'Modern Software Engineering', 'length': '18:42', 'views': '170,788',
    'why': 'Dave Farley draws the line between the two practices clearly, including what BDD adds that a unit test cannot.',
  },
  'Gherkin: features, scenarios, Given When Then': {
    'id': '2vUHh6nFyFI', 'title': 'Best Practices for Using GIVEN/WHEN/THEN/AND/BUT Gherkin keywords',
    'channel': 'Naveen AutomationLabs', 'length': '28:24', 'views': '47,869',
    'why': 'Goes through the keywords with good and bad examples, which is exactly where most feature files go wrong.',
  },
  'Step definitions and the glue layer': {
    'id': 'MGldZa6amD8', 'title': 'Cucumber JS Tutorial | Master Feature Files and Step Definitions',
    'channel': 'Testing Funda by Zeeshan Asghar', 'length': '12:13', 'views': '27,472',
    'why': 'A working Cucumber JS setup from feature file to step definition, in the same stack this page uses.',
  },
  'Three amigos and example mapping': {
    'id': 'OhDUlzpbeoc', 'title': 'Example Mapping | CukenFest London | Aslak Hellesøy',
    'channel': 'Cucumber', 'length': '15:21', 'views': '8,242',
    'why': 'The technique from the person who created Cucumber, with the card colours and the time box explained.',
  },
  'Scenario outlines, data tables, and doc strings': {
    'id': 'E3__L7LvWwY', 'title': 'DataTable in Cucumber BDD || Scenario Outline vs DataTable',
    'channel': 'PrinceAutomationDestination', 'length': '10:45', 'views': '4,459',
    'why': 'Compares the outline and the data table directly, which is the choice people get wrong most often.',
  },
  'Living documentation and reporting': {
    'id': 'jmObajLF4jQ', 'title': 'Selenium Cucumber Java BDD Framework 12 | How To Create HTML Reports',
    'channel': 'Automation Step by Step', 'length': '17:39', 'views': '97,410',
    'why': 'Builds the HTML report that turns a run into something a non-engineer can read, step by step.',
  },
  'Browser level BDD with Cucumber and Playwright': {
    'id': '-vxkQaQQgjw', 'title': 'Playwright BDD Cucumber Masterclass - Part 1',
    'channel': 'The Testing Academy', 'length': '14:11', 'views': '2,470',
    'why': 'Sets up Cucumber on top of Playwright with a real browser, which is the combination that stays maintainable.',
  },
  'Keeping scenarios honest: BDD anti patterns': {
    'id': 'YUkk2lGLxjA', 'title': 'The TRUTH About Cucumber & Behavior Driven Development (BDD)',
    'channel': 'Modern Software Engineering', 'length': '12:39', 'views': '21,899',
    'why': 'A blunt account of how Cucumber goes wrong in teams, and the test that tells you whether it is working.',
  },
}

# Gherkin doc strings use triple quotes; keep them literal in the rendered code block
for _c in PAGE['concepts']:
    _c['code'] = _c['code'].replace('\\"\\"\\"', '"""')
