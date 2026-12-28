from diagrams import chain, steps

PAGE = {
  'title': 'TDD',
  'standfirst': 'Test-driven development is a small loop with a large effect: write the failing test, make it pass, clean it up. Learn the loop, the doubles that keep it fast, and the places where it stops paying.',
  'what': {
    'plain': 'Test-driven development is a way of writing code where the test comes first. You write a test for behaviour that does not exist yet, run it, and watch it fail for the reason you expect. Then you write the smallest production code that makes it pass, run the suite again, and only then clean up the design with the tests green. The loop is short, often under two minutes. The point is not test coverage; it is that every line of production code exists because something asked for it. TDD works at any scale: a pure function, a service, a whole feature built outside-in from an acceptance test.',
    'picture': 'A ticket arrives: customers should be charged a late fee after 14 days. You write a test that says so, with a date and a fee. It fails because the fee function does not exist. You add a function that returns zero. Green. You add a second test for day 15. Red. You add the comparison. Green. You notice the function now has three responsibilities and split it, running the tests after each move. Twenty minutes later the feature exists, the tests describe it, and you never debugged anything.',
    'aside': 'TDD is often sold as a testing technique. It is really a design technique that leaves tests behind. The tests are the exhaust, not the engine.',
  },
  'why': {
    'problem': 'Code written before its tests has two problems at once. The design is unverified, because nothing has tried to call it yet, and the behaviour is unverified, because nothing has tried to break it. Both problems get discovered at the worst time: in review, in staging, or in production. TDD moves the discovery to the moment of writing, when changing your mind costs seconds. It also removes the most expensive part of maintenance, which is not writing new code but finding out what the old code was supposed to do.',
    'before': 'Kent Beck described the technique in the late 1990s and published it as Extreme Programming Explained in 1999. It spread with JUnit and the xUnit family, and the red-green-refactor phrasing became the standard vocabulary. The practice has been through two corrections since: the mock-heavy style of the 2000s, which produced tests coupled to implementation, and the reaction against it, which produced a generation of teams that write tests after the fact and call it TDD. What survived is the loop itself and the discipline of the smallest failing step.',
    'aside': 'The failure mode to watch for is a team that says it does TDD and means "we have tests". The distinguishing question is simple: can you show me a test that was red before the code existed?',
  },
  'concepts': [
    {
      'name': 'The red-green-refactor cycle',
      'body': 'Red: write a test for the next behaviour and run it. It must fail, and it must fail for the reason you intended, not because of a syntax error or a missing import. Green: write the least code that passes, including code you find embarrassing, because the next cycle will improve it. Refactor: with the bar green, change the design without changing behaviour, running tests after each small move. The three states are not optional. A test that was never red proves nothing about the code, and refactoring without a green bar is just editing.',
      'code': r"""# red: the behaviour does not exist yet
def test_late_fee_applies_after_fourteen_days():
    loan = Loan(due=date(2026, 3, 1), returned=date(2026, 3, 16))
    assert loan.late_fee() == 50


# green: the least code that passes
class Loan:
    def __init__(self, due, returned):
        self.due, self.returned = due, returned

    def late_fee(self):
        return 50


# refactor: now make the rule real, with a second failing test first
def test_no_fee_on_day_fourteen():
    loan = Loan(due=date(2026, 3, 1), returned=date(2026, 3, 15))
    assert loan.late_fee() == 0""",
      'lang': 'python',
    },
    {
      'name': 'Triangulation and the smallest failing test',
      'body': 'Triangulation means adding a second example that forces the code to generalise. The first test can be passed by a constant; the second makes the constant wrong. Two examples with different inputs and different outputs leave you with no honest choice but the real rule. This is how TDD avoids both traps: over-engineering from a single imagined future, and hard-coding to a single test. When you cannot think of a second example, that is information: either the behaviour is genuinely trivial, or you do not understand the requirement yet and should go and ask.',
      'code': r"""# test 1: forces the existence of the method
assert total([Item(price=100)]) == 100

# test 2: kills the constant
assert total([Item(price=100), Item(price=250)]) == 350

# test 3: kills sum() with a quantity bug
assert total([Item(price=100, qty=3)]) == 300

def total(items):
    return sum(i.price * i.qty for i in items)""",
      'lang': 'python',
    },
    {
      'name': 'Test doubles: stubs, mocks, fakes, and spies',
      'body': 'A stub returns a canned answer. A mock is a stub that also asserts how it was called. A fake is a working lightweight implementation, such as an in-memory repository. A spy records calls without replacing behaviour. The names matter less than the rule: double the boundary you do not control, not the object you are testing. If a test doubles the thing under test, it proves nothing. Prefer fakes for anything with behaviour (repositories, queues), stubs for anything that returns data, and mocks only for the interactions that are the requirement, such as "an email is sent once".',
      'code': r"""from datetime import datetime, timedelta, timezone

# fake: behaves like the real thing, fast
class MemoryUsers:
    def __init__(self): self.rows = {}
    def save(self, u): self.rows[u.id] = u
    def get(self, uid): return self.rows.get(uid)

# stub: returns a canned answer for a boundary
class FixedClock:
    def __init__(self, moment): self.moment = moment
    def now(self): return self.moment

# mock: the interaction itself is the requirement
def test_sends_one_welcome_email():
    mailer = Mock()
    register(MemoryUsers(), FixedClock(datetime(2026, 3, 1)), mailer)
    mailer.send.assert_called_once_with(to="a@example.com", template="welcome")""",
      'lang': 'python',
    },
    {
      'name': 'Outside-in TDD and the walking skeleton',
      'body': 'Outside-in starts at the edge the user touches: an acceptance test that fails because the feature does not exist. You then walk inward, writing unit tests for each collaborator as the acceptance test demands it. The walking skeleton is the first version of that path: one thin slice through every layer, deployed, with the real database, the real queue and the real deploy. It is ugly and it proves the plumbing before you invest in behaviour. The benefit is that integration problems, the expensive kind, appear on day one instead of the week before launch.',
      'code': r"""import json

# acceptance test, written first, failing for the right reason
def test_customer_can_track_an_order(client):
    order_id = client.post("/orders", json={"sku": "TEA-01", "qty": 1}).json()["id"]
    assert client.get(f"/orders/{order_id}").json()["status"] == "placed"

# walking skeleton: every layer present, behaviour minimal
# route -> controller -> service -> repository -> table, deployed, one status value""",
      'lang': 'python',
    },
    {
      'name': 'Unit, integration, and the testing pyramid',
      'body': 'The pyramid is a budget, not a rule. Many fast unit tests at the base, fewer integration tests through real infrastructure, very few end-to-end tests through the browser. Each layer up costs roughly an order of magnitude more time and flakiness, and buys confidence in a different kind of failure. Unit tests catch logic errors. Integration tests catch wiring, SQL, serialisation and transaction errors. End-to-end tests catch the fact that the button was never connected. A team with only end-to-end tests has slow, flaky feedback and no idea what broke. A team with only unit tests ships wiring bugs happily.',
      'code': r"""tests/
  unit/            # pure logic, no I/O, milliseconds
    test_pricing.py
  integration/     # real postgres in a container, one transaction per test
    test_order_repo.py
  acceptance/      # the HTTP surface, one spec per user story
    test_orders_api.py
  e2e/             # browser, three or four critical journeys only
    checkout.spec.ts""",
      'lang': 'text',
    },
    {
      'name': 'Refactoring safely under a green bar',
      'body': 'Refactoring means changing structure without changing behaviour, and it is only safe when the tests can tell you that behaviour did not change. The green bar is the licence. Move in steps small enough that a failure has one plausible cause: rename, extract a function, move a method, replace a conditional with polymorphism. Run the suite after each step, not after the batch. If the tests are so coupled to structure that a rename breaks twenty of them, the tests are the problem, and fixing them is the first refactoring.',
      'code': r"""# step 1: extract, tests still green
def late_fee(loan):
    return 50 if _days_late(loan) > 14 else 0

def _days_late(loan):
    return (loan.returned - loan.due).days - 1

# step 2: name the rule, tests still green
GRACE_DAYS = 14
LATE_FEE = 50

def late_fee(loan):
    return LATE_FEE if _days_late(loan) > GRACE_DAYS else 0""",
      'lang': 'python',
    },
    {
      'name': 'Test speed, determinism, and flaky tests',
      'body': 'A flaky test is worse than no test: it teaches the team to ignore red. Flakiness comes from four sources. Time: the test reads the wall clock. Order: the test depends on state left by another. Concurrency: the test races its own async work. Environment: the test needs the network, a timezone, a locale or a port. Each has a mechanical fix: inject the clock, isolate the fixture, await the actual condition, and fake the boundary. Speed is a design constraint too. A suite that runs in seconds gets run between edits; a suite that runs in minutes gets run before pushing, which is much later than the mistake.',
      'code': r"""import time
from datetime import datetime, timedelta, timezone

# flaky: depends on the wall clock and the machine's timezone
assert format_due(datetime.now()) == "due today"

# deterministic: the clock is an input
assert format_due(datetime(2026, 3, 1, 9, 0)) == "due today"

# flaky: sleeps and hopes
time.sleep(2)
assert queue.size() == 0

# deterministic: waits for the condition, with a bound
wait_until(lambda: queue.size() == 0, timeout=2)""",
      'lang': 'python',
    },
    {
      'name': 'TDD in a legacy codebase',
      'body': 'Legacy code is code without tests, and you cannot refactor it safely until you have some. The entry technique is the characterisation test: run the code, observe what it actually does, and write a test that pins that behaviour, bugs included. You are not asserting what it should do; you are drawing a line around what it does. Then break dependencies one seam at a time, using the techniques Michael Feathers catalogued: extract and override, adapt parameter, break out a method, introduce a seam. Only after the area is pinned do you start changing behaviour with the normal loop.',
      'code': "# 1. characterise: pin what the code does today, including the bug\ndef legacy_invoice_no(order_id: int) -> str:\n    return str(order_id).zfill(7)\n\n\ndef test_invoice_number_pads_to_seven_digits():\n    assert legacy_invoice_no(123) == \"0000123\"\n\n\n# 2. seam: take the dependency as a parameter instead of building it inside\nclass LegacyRepo:\n    def series_for(self, order_id: int) -> str:\n        return \"A\"\n\n\nclass FakeRepo:\n    def __init__(self, series: str) -> None:\n        self.series = series\n\n    def series_for(self, order_id: int) -> str:\n        return self.series\n\n\ndef invoice_no(order_id: int, repo=None) -> str:\n    repo = repo or LegacyRepo()\n    series = repo.series_for(order_id)\n    return series + str(order_id).zfill(7)\n\n\n# 3. now the behaviour change is a normal red-green cycle\ndef test_new_series_prefixes_the_number():\n    assert invoice_no(123, repo=FakeRepo(series=\"B\")).startswith(\"B\")",
      'lang': 'python',
    },
  
  {'name': "A test asserts the promise, not the internals",
   'body': "The useful line between tests is whether a test would survive a rewrite. A test that asserts an outcome survives any refactor that keeps the outcome, which is the definition of a good test: it fails when the behaviour changes and passes when the code is reorganised. A test that asserts an internal call fails on both, so it costs maintenance every time someone renames a helper and buys nothing when the behaviour breaks, because it was checking the route rather than the destination. That is the whole argument against mock-heavy tests, and it is why the exception is a boundary you do not own: a payment gateway, an email provider, a clock. Assert on what the caller can see, and mock only where calling for real is impossible or dangerous. The mistake: a test that verifies a function was called with specific arguments, which passes while the feature is broken and fails when the implementation is improved.",
   'code': "from unittest.mock import patch\n\n\nclass Customer:\n    def __init__(self, orders: int) -> None:\n        self.orders = orders\n\n\nDISCOUNT_TABLE = {12: 0.1}\n\n\ndef price_for(customer: Customer, subtotal: int) -> int:\n    rate = DISCOUNT_TABLE.get(customer.orders, 0.0)\n    return int(subtotal * (1 - rate))\n\n\n# the test knows the promise, not the route to it\ndef test_loyalty_customer_gets_ten_percent_off():\n    assert price_for(Customer(orders=12), subtotal=1000) == 900\n\n\n# what not to write: a test that breaks when the implementation changes\ndef test_calls_the_discount_table():\n    with patch.dict(DISCOUNT_TABLE, {12: 0.1}):\n        price_for(Customer(orders=12), subtotal=1000)\n        assert DISCOUNT_TABLE[12] == 0.1\n\n\n# and the version that survives a refactor, because it asserts the outcome\ndef test_a_new_customer_pays_the_full_price():\n    assert price_for(Customer(orders=0), subtotal=1000) == 1000",
   'lang': "python"},
  {'name': "Arrange, act, assert, and a name that says what broke",
   'body': "A test has three parts and one reason to fail. Arrange builds the state, act performs the one thing under test, assert checks the result, and the structure is worth keeping literal with blank lines and comments because a test that arranges and acts in several places is really several tests wearing one name. The name carries the condition and the outcome, so a red build reads as a sentence and the reader knows what broke without opening the file: refund over the paid amount is rejected tells you the rule, the input and the expectation. One assertion of a concept, not one assert call, is the target: three asserts on one result are one check, while a test that checks two unrelated outcomes should be two tests. The mistake: a test named test_refund that checks five behaviours, so the first failure hides the other four and the fix takes three runs to verify.",
   'code': "class Order:\n    def __init__(self, id: str, total: int, paid: int) -> None:\n        self.id = id\n        self.total = total\n        self.paid = paid\n\n\nclass Result:\n    def __init__(self, kind: str, reason: str = \"\") -> None:\n        self.kind = kind\n        self.reason = reason\n\n\ndef refund(order: Order, amount: int) -> Result:\n    if amount > order.paid:\n        return Result(\"rejected\", \"amount_exceeds_paid\")\n    return Result(\"accepted\")\n\n\n# arrange, act, assert: three blocks, one reason to fail\ndef test_refund_over_the_paid_amount_is_rejected():\n    order = Order(id=\"o1\", total=1000, paid=1000)          # arrange\n    result = refund(order, amount=1500)                    # act\n    assert result.kind == \"rejected\"                       # assert\n    assert result.reason == \"amount_exceeds_paid\"\n\n\n# the name carries the condition and the outcome, so a red build reads as\n# a sentence: test_refund_over_the_paid_amount_is_rejected\ndef test_refund_within_the_paid_amount_is_accepted():\n    assert refund(Order(id=\"o2\", total=1000, paid=1000), 200).kind == \"accepted\"",
   'lang': "python"},
  {'name': "Factories and fixtures: test data you can read",
   'body': "Most of the noise in a test suite is object construction. A factory function with defaults plus keyword overrides removes it: the test names only the field that matters, and every other field is a sane default that changes in one place when the model changes. A fixture is the same idea for something expensive or shared, such as a database connection, an HTTP client or a temporary directory, and it is worth separating from the factory because a fixture has a lifetime and a factory does not. The rules that keep both honest: a fixture cleans up what it created, a factory returns a value rather than mutating a module level object, and neither hides a dependency the test should be making explicit. The mistake: a shared mutable fixture that one test modifies, so the suite passes alone and fails together, and the failure moves to whichever test happens to run next.",
   'code': "import pytest\n\n\ndef make_order(**overrides):\n    order = {\"id\": \"o1\", \"total\": 1000, \"paid\": 1000, \"status\": \"paid\"}\n    order.update(overrides)\n    return order\n\n\ndef refund(order: dict, amount: int) -> dict:\n    if amount > order[\"paid\"]:\n        raise ValueError(\"amount exceeds paid\")\n    return {**order, \"status\": \"refunded\"}\n\n\n# a test names only the field that matters to it\ndef test_refund_marks_the_order_refunded():\n    assert refund(make_order(), 200)[\"status\"] == \"refunded\"\n\n\ndef test_refund_of_a_partially_paid_order_keeps_the_status():\n    order = make_order(paid=400, status=\"partially_paid\")\n    assert refund(order, 400)[\"status\"] == \"refunded\"\n\n\n# a fixture is for the expensive thing, not for every object\n@pytest.fixture\ndef cart():\n    items = []\n    yield items\n    items.clear()\n\n\ndef test_cart_starts_empty(cart):\n    assert cart == []",
   'lang': "python"},
  {'name': "Table-driven tests: one behaviour, many cases",
   'body': "When the same behaviour has several inputs, a table is shorter and better than several functions: one test body, one row per case, and a failure that names the row. It also makes the missing case obvious, because a table invites you to read the boundaries as a set rather than one at a time. Each row should be a case a reader can understand without decoding, so keep the columns small and name them, and resist the temptation to turn the table into a second implementation of the logic. For a rule with a threshold, the rows that matter are just below it, exactly on it and just above it, plus the empty and the maximum. The mistake: a table of twenty rows copied from the implementation's branches, which tests that the code does what the code does and misses the boundary nobody thought of.",
   'code': "import pytest\n\n\ndef shipping_fee(weight_kg: float, express: bool) -> int:\n    base = 40 if weight_kg <= 1 else 40 + int((weight_kg - 1) * 20)\n    return base * 2 if express else base\n\n\n@pytest.mark.parametrize(\"weight,express,expected\", [\n    (0.5, False, 40),\n    (1.0, False, 40),\n    (2.0, False, 60),\n    (0.5, True, 80),\n])\ndef test_shipping_fee(weight, express, expected):\n    assert shipping_fee(weight, express) == expected\n\n\n# one function, four cases, and a failure names the row that broke.\n# The alternative is four near-identical test functions that drift apart.",
   'lang': "python"},
  {'name': "Coverage, branch coverage and mutation testing",
   'body': "Line coverage measures which lines ran, which is a measure of the tests, not of the code. A line can run and be asserted on by nothing, so a suite with high line coverage can still be unable to catch a wrong answer. Branch coverage is stricter and more useful, because it reports the paths that were never taken, which is where the untested silver tier hides. Mutation testing is the honest version: it changes the code, one small edit at a time, and reports the mutants that no test killed, so a surviving mutant is a place where a bug would have shipped. The practical use of all three is direction rather than a target: coverage tells you where to look, and a number enforced as a gate teaches people to write tests that execute lines. The mistake: a coverage gate at ninety percent on a codebase whose tests assert nothing, which is more expensive than no coverage at all and gives a false sense of safety.",
   'code': "def discount(tier: str, subtotal: int) -> int:\n    if tier == \"gold\":\n        return subtotal - 100\n    if tier == \"silver\":\n        return subtotal - 50\n    return subtotal\n\n\n# line coverage: this test runs the first branch and the return\ndef test_gold():\n    assert discount(\"gold\", 1000) == 900\n\n\n# the silver branch is never executed, and no test would fail if the\n# silver discount were deleted: that is what branch coverage shows\nCASES = [(\"gold\", 1000, 900), (\"silver\", 1000, 950), (\"none\", 1000, 1000)]\n\n\ndef test_every_tier():\n    for tier, subtotal, expected in CASES:\n        assert discount(tier, subtotal) == expected\n\n\n# mutation testing goes further: it changes the code and checks that a test\n# fails. A mutant that survives is an assertion that could not catch anything.",
   'lang': "python"},
  {'name': "Seams: the design pressure TDD creates",
   'body': "A seam is a place where a test can change a dependency without editing the code under test, and TDD's real output is more of them. The cheapest seam is a parameter: pass the clock, the client, the repository, and the test supplies a different one with no patching. The next is an interface with two implementations, one real and one for tests, which is what makes a fake possible at all. What you are avoiding is the hidden dependency: a call to datetime.now(), a module level client, a constructor that opens a connection, because each one forces the test to patch something global, and a patch is a statement about an import path that breaks when files move. This is why the design that comes out of TDD looks different from the design that comes out of a whiteboard: the dependencies that were implicit become arguments. The mistake: patching a module level function in twenty tests, which couples every test to the import layout and hides the fact that the function should have been injected.",
   'code': "from datetime import datetime, timezone\n\n\nclass Clock:\n    def now(self) -> datetime:\n        raise NotImplementedError\n\n\nclass SystemClock(Clock):\n    def now(self) -> datetime:\n        return datetime.now(timezone.utc)\n\n\nclass FixedClock(Clock):\n    def __init__(self, moment: datetime) -> None:\n        self.moment = moment\n\n    def now(self) -> datetime:\n        return self.moment\n\n\n# the seam is a parameter, so the test needs no patching and no monkeypatch\ndef is_expired(token: dict, clock: Clock) -> bool:\n    return token[\"expires_at\"] <= clock.now()\n\n\ndef test_a_token_from_yesterday_has_expired():\n    clock = FixedClock(datetime(2026, 12, 28, tzinfo=timezone.utc))\n    token = {\"expires_at\": datetime(2026, 12, 27, tzinfo=timezone.utc)}\n    assert is_expired(token, clock) is True\n\n\ndef test_a_token_from_today_is_still_valid():\n    clock = FixedClock(datetime(2026, 12, 28, tzinfo=timezone.utc))\n    token = {\"expires_at\": datetime(2026, 12, 29, tzinfo=timezone.utc)}\n    assert is_expired(token, clock) is False",
   'lang': "python"},
  {'name': "Test isolation: order, shared state and the database",
   'body': "A test must pass alone and in any order, and the failures that break this rule are the most expensive to debug because they move. Shared mutable state is the cause almost every time: a module level dict, a class attribute, a singleton client with a cache, a database row another test wrote. The fixes are structural rather than careful: build fresh state inside the test, give a fixture a lifetime that ends with cleanup, and at the database level wrap each test in a transaction that is rolled back, or give each run its own schema or container. Randomised order is the check that proves it, because a suite that only passes in file order is a suite with a dependency nobody documented. The mistake: a fixture that seeds data once per session for speed, so every test after the first sees rows it did not create and one test's delete becomes another test's failure.",
   'code': "class Store:\n    def __init__(self) -> None:\n        self.orders = {}\n\n\ndef create_order(store: Store, order_id: str, total: int) -> None:\n    store.orders[order_id] = {\"total\": total}\n\n\n# a fresh store per test: the order of the suite cannot change the result\ndef test_create_order():\n    store = Store()\n    create_order(store, \"o1\", 1000)\n    assert \"o1\" in store.orders\n\n\ndef test_a_new_store_is_empty():\n    store = Store()\n    assert store.orders == {}\n\n\n# at the database level the same idea is a transaction rolled back in a\n# fixture, or a schema per test run, or a container per suite",
   'lang': "python"},
  {'name': "Contract tests between services",
   'body': "Unit tests stop at the boundary and end-to-end tests are slow and flaky, so the gap between two services is where a breaking change ships. A contract test closes it: the consumer writes down the request it makes and the response shape it needs, the provider runs that expectation against its own build, and a change that would break a real consumer fails on the provider's pull request rather than in production. It is a test of the interface, not of the logic, so it stays fast and it fails for exactly one reason. The shape can be as simple as a recorded response checked for the fields and types the consumer reads, which is what a hand-rolled version looks like, or a Pact-style broker that stores the contracts and verifies them in the provider's pipeline. The mistake: a contract that asserts the whole response body byte for byte, so every added field breaks every consumer and the team turns the check off.",
   'code': "# a consumer states what it needs, and the provider checks it can supply it\nCONTRACT = {\n    \"consumer\": \"checkout\",\n    \"provider\": \"orders-api\",\n    \"request\": {\"method\": \"GET\", \"path\": \"/orders/o1\"},\n    \"response\": {\n        \"status\": 200,\n        \"body\": {\"id\": \"string\", \"total\": \"number\", \"currency\": \"string\"},\n    },\n}\n\n\ndef missing_fields(payload: dict, contract: dict) -> list:\n    return [name for name in contract[\"response\"][\"body\"] if name not in payload]\n\n\ndef wrong_types(payload: dict, contract: dict) -> list:\n    kinds = {\"string\": str, \"number\": (int, float)}\n    return [name for name, kind in contract[\"response\"][\"body\"].items()\n            if name in payload and not isinstance(payload[name], kinds[kind])]\n\n\nprint(missing_fields({\"id\": \"o1\", \"total\": 1000, \"currency\": \"INR\"}, CONTRACT))\nprint(missing_fields({\"id\": \"o1\", \"total\": 1000}, CONTRACT))\nprint(wrong_types({\"id\": \"o1\", \"total\": \"1000\", \"currency\": \"INR\"}, CONTRACT))",
   'lang': "python"},
  {'name': "Property-based tests for the cases you did not think of",
   'body': "An example-based test states an input and an output. A property-based test states something that must hold for every input, and lets a generator find the input that breaks it: a round trip that must return the original, a sort whose output must be ordered and a permutation of its input, a parser that must never raise on arbitrary bytes. The value is the shrinking, because a failure arrives as the smallest input that reproduces it rather than as a 400 character random string. The cost is that a property is harder to write than an example, and that a generator can produce inputs your domain does not allow, which is why the properties worth having are the invariants you already believe. Reach for it for encoders, parsers, pricing rules and anything with a round trip. The mistake: a property that restates the implementation, such as asserting that the function returns what the function returns, which passes forever and finds nothing.",
   'code': "def encode(text: str) -> str:\n    return text.replace(\"%\", \"%25\").replace(\" \", \"%20\")\n\n\ndef decode(text: str) -> str:\n    return text.replace(\"%20\", \" \").replace(\"%25\", \"%\")\n\n\n# a property holds for every input, so the examples are only the start\ndef test_round_trip_holds_for_these_inputs():\n    for text in [\"\", \"a b\", \"100% sure\", \"%20 already encoded\"]:\n        assert decode(encode(text)) == text\n\n\n# the same property, with the inputs generated and a failure shrunk to the\n# smallest case that breaks it:\n#\n# from hypothesis import given, strategies as st\n#\n# @given(st.text())\n# def test_round_trip_property(text):\n#     assert decode(encode(text)) == text",
   'lang': "python"},
  {'name': "Don't mock what you do not own",
   'body': "A mock of a third party library encodes your guess about how it behaves, so when the vendor changes a default or a response field the mock keeps agreeing with you and the bug reaches production. The fix is to wrap the third party in an interface you own, with the two or three operations you actually use, and then fake that interface in tests. Now the boundary is one file, the fake is a real implementation of a contract you control, and the vendor's change breaks the wrapper in one place with a test that fails. This is the same reasoning as a port and an adapter, applied to tests: the test double belongs at your boundary, not inside someone else's API. The mistake: mocking an HTTP call to a payment provider and asserting the exact JSON body, which passes while the real endpoint rejects the request because the field name changed last month.",
   'code': "class Gateway:\n    def charge(self, amount: int) -> dict:\n        raise NotImplementedError\n\n\nclass FakeGateway(Gateway):\n    def __init__(self, status: str = \"succeeded\") -> None:\n        self.status = status\n        self.calls = []\n\n    def charge(self, amount: int) -> dict:\n        self.calls.append(amount)\n        return {\"id\": \"ch_1\", \"status\": self.status}\n\n\ndef charge(order: dict, gateway: Gateway, amount: int) -> dict:\n    result = gateway.charge(amount)\n    if result[\"status\"] == \"succeeded\":\n        order[\"status\"] = \"paid\"\n    return order\n\n\n# the fake implements the interface you own, so a vendor change does not\n# reach the test, and the assertion is about the order, not about a call\ndef test_a_successful_charge_marks_the_order_paid():\n    order = {\"id\": \"o1\", \"status\": \"pending\"}\n    gateway = FakeGateway()\n    charge(order, gateway, amount=1000)\n    assert order[\"status\"] == \"paid\"\n    assert gateway.calls == [1000]\n\n\ndef test_a_declined_charge_leaves_the_order_pending():\n    order = {\"id\": \"o2\", \"status\": \"pending\"}\n    charge(order, FakeGateway(status=\"declined\"), amount=1000)\n    assert order[\"status\"] == \"pending\"",
   'lang': "python"}
  ],
  'worked': [
    {
      'title': 'A late fee that is wrong for exactly one customer',
      'problem': 'A library charges a late fee per day, capped at the item price. A borrower is charged twice the cap because the loan spans a month boundary and the day count is computed from a formatted string.',
      'steps': [
        {
          'text': 'Write the failing test from the bug report, in the customer vocabulary: 30 days late on a 200 rupee item must be 200, not 400.',
          'code': r"""def test_fee_never_exceeds_item_price():
    loan = Loan(due=date(2026, 1, 15), returned=date(2026, 2, 16), price=200)
    assert loan.late_fee() == 200     # red: returns 400""",
          'lang': 'python',
        },
        {
          'text': 'Find the actual cause before touching the formula. Print the intermediate day count and see the string parse produce a negative month.',
          'code': r"""# current implementation
days = (self.returned - self.due).days          # 32, fine
months = int(self.returned.strftime("%m")) - int(self.due.strftime("%m"))   # -11
billable = days + months * 30                    # 32 - 330""",
          'lang': 'python',
        },
        {
          'text': 'Add the triangulating tests that would have caught it: same-month, month-boundary, leap day, and a returned-before-due case.',
          'code': r"""@pytest.mark.parametrize("due,returned,expected", [
    (date(2026, 3, 1), date(2026, 3, 10), 0),
    (date(2026, 1, 15), date(2026, 2, 16), 200),
    (date(2024, 2, 28), date(2024, 3, 5), 0),
    (date(2026, 3, 10), date(2026, 3, 1), 0),
])
def test_late_fee(due, returned, expected):
    assert Loan(due=due, returned=returned, price=200).late_fee() == expected""",
          'lang': 'python',
        },
        {
          'text': 'Replace the arithmetic with one subtraction on dates and a cap, then keep the refactor small enough to see the bar stay green.',
          'code': r"""def late_fee(self):
    days = max(0, (self.returned - self.due).days - self.GRACE)
    return min(days * self.RATE, self.price)""",
          'lang': 'python',
        },
      ],
      'final': 'A fee that cannot exceed the price, four boundary tests that pin the rule, and a date calculation with no string formatting in it.',
    },
    {
      'title': 'A feature that took four days and should have taken one',
      'problem': 'A team builds a CSV import for supplier catalogues. They write all the code first, then the tests, then discover the file format has three variants and the importer assumed one.',
      'steps': [
        {
          'text': 'Reproduce the problem as an acceptance test with one real sample of each variant, taken from the supplier emails rather than invented.',
          'code': r"""def test_imports_all_three_supplier_formats(importer, sample):
    for name in ("supplierA.csv", "supplierB.csv", "supplierC.csv"):
        rows = importer.parse(Path("samples") / name)
        assert len(rows) > 0
        assert rows[0].sku and rows[0].price > 0""",
          'lang': 'python',
        },
        {
          'text': 'Walk inward: a unit test per variant that states the difference, so the parser design is forced by evidence instead of guessed.',
          'code': r"""from decimal import Decimal

def test_supplierB_uses_semicolons_and_comma_decimals():
    row = parse_row("SKU-1;1.234,50;12", dialect="B")
    assert row.price == Decimal("1234.50")""",
          'lang': 'python',
        },
        {
          'text': 'Let the tests choose the shape. Three variants that differ only in delimiter and decimal mark become one parser with a dialect parameter, not three parsers.',
          'code': r"""DIALECTS = {
    "A": dict(delimiter=",", decimal="."),
    "B": dict(delimiter=";", decimal=","),
    "C": dict(delimiter="\t", decimal="."),
}""",
          'lang': 'python',
        },
        {
          'text': 'Add the failing tests for the messy cases the suppliers actually send: a blank price, a duplicate sku, a trailing footer row. Each one is a bug that would otherwise be found in production.',
          'code': r"""def test_blank_price_is_rejected_not_zero():
    with pytest.raises(RowError):
        parse_row("SKU-1,,12", dialect="A")""",
          'lang': 'python',
        },
      ],
      'final': 'One importer driven by a dialect table, one test per real format, and the messy rows handled as errors rather than silently imported as zeros.',
    },
    {
      'title': 'A test suite that everyone ignores because it fails at random',
      'problem': 'A payments service has 900 tests and a 30 percent chance of a red run that nobody investigates. Real bugs now ship because red means nothing.',
      'steps': [
        {
          'text': 'Quarantine before fixing. Mark the known-flaky tests, run them separately, and get the main suite to a state where red means a real regression.',
          'code': r"""pytest -m "not flaky"        # the gate
pytest -m flaky              # nightly, reported, not blocking""",
          'lang': 'bash',
        },
        {
          'text': 'Fix by category, starting with time. Replace every datetime.now() in the tests and in the code under test with an injected clock.',
          'code': r"""from datetime import datetime, timedelta, timezone

# before: assert receipt.expires_at > datetime.now()
# after
clock = FakeClock(datetime(2026, 3, 1, 12, 0))
receipt = issue_receipt(clock=clock)
assert receipt.expires_at == datetime(2026, 3, 1, 12, 30)""",
          'lang': 'python',
        },
        {
          'text': 'Then order dependence: run the suite in random order and in parallel, and fix whatever breaks by isolating fixtures rather than by pinning an order.',
          'code': r"""pytest -p no:randomly      # confirm the failure is order-related
pytest --random-order-seed=1   # reproduce it on demand""",
          'lang': 'bash',
        },
        {
          'text': 'Then concurrency: replace sleeps with waits on the actual condition, and give every test its own database schema or transaction so parallel runs cannot collide.',
          'code': r"""import time

# instead of time.sleep(0.5); assert queue.empty()
def wait_until(predicate, timeout=2.0, interval=0.02):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate(): return True
        time.sleep(interval)
    raise AssertionError("condition not met in time")""",
          'lang': 'python',
        },
      ],
      'final': 'A gate that is trustworthy again, flaky tests isolated and counted, and the three sources of randomness removed by construction.',
    },
    {
      'title': 'A design that got simpler because the tests came first',
      'problem': 'A refund feature is being built on top of an order service that takes nine constructor arguments. Every new feature adds a tenth, and the tests are becoming impossible to write.',
      'steps': [
        {
          'text': 'Let the pain show up in a test. Writing the test for refunds first makes the coupling visible: the test needs nine collaborators to say one thing about money.',
          'code': r"""def test_refund_of_partial_order():
    svc = OrderService(db, mailer, clock, tax, inventory, payments, audit, flags, metrics)
    ...""",
          'lang': 'python',
        },
        {
          'text': 'Extract the thing the test actually needs: a RefundService that depends on two collaborators. The old service delegates to it.',
          'code': r"""class RefundService:
    def __init__(self, orders, payments):
        self.orders, self.payments = orders, payments

    def refund(self, order_id, amount):
        order = self.orders.get(order_id)
        return self.payments.refund(order.payment_id, amount)""",
          'lang': 'python',
        },
        {
          'text': 'Move behaviour across in small green steps, running the full suite each time. The acceptance tests stay untouched and prove nothing changed for the user.',
          'code': r"""# OrderService.refund now delegates; the old body is deleted only after
# the acceptance tests for refunds pass against the new path.
def refund(self, order_id, amount):
    return self.refunds.refund(order_id, amount)""",
          'lang': 'python',
        },
        {
          'text': 'Notice the loop produced the design. Nobody planned a RefundService in a meeting; the difficulty of writing the test made the boundary obvious.',
          'code': r"""tests/unit/test_refund_service.py     # 2 collaborators
tests/unit/test_order_service.py      # delegation only
tests/acceptance/test_refunds.py      # unchanged throughout""",
          'lang': 'text',
        },
      ],
      'final': 'A refund path with two dependencies, an order service that no longer knows about payments, and acceptance tests that never had to change.',
    },
  ],
  'mistakes': [
    {
      'title': 'Writing the test after the code and calling it TDD',
      'wrong': r"""# code first, then a test that mirrors it
def apply_discount(total, pct):
    return total - (total * pct / 100)

def test_apply_discount():
    assert apply_discount(1000, 10) == 900   # passes on the first run""",
      'right': r"""def test_discount_rounds_to_the_nearest_paisa():
    assert apply_discount(999, 33) == 669     # red first, and it found a rounding bug

def test_discount_never_exceeds_total():
    assert apply_discount(100, 150) == 0""",
      'why': 'A test that passed the first time it ran has never demonstrated that it can fail, so it proves nothing about the code or about the test. The value of TDD comes from the red step: it is the only moment you learn that your test is actually wired to the behaviour.',
    },
    {
      'title': 'Hard-coding to the first test and stopping',
      'wrong': r"""def total(items):
    return 100          # passes the only test that exists""",
      'right': r"""def total(items):
    return sum(i.price * i.qty for i in items)""",
      'why': 'Passing one example with a constant is legitimate for one cycle, but stopping there leaves a function that only works for that example. Triangulate with a second and third case so the constant becomes impossible, and the general rule has to be written.',
    },
    {
      'title': 'Mocking the thing under test',
      'wrong': r"""def test_checkout():
    checkout = Mock()
    checkout.total.return_value = 500
    assert checkout.total() == 500      # tests the mock""",
      'right': r"""def test_checkout_sums_lines_and_applies_tax():
    co = Checkout(tax=FixedTax(18))
    co.add(Item(price=100, qty=2))
    assert co.total() == 236""",
      'why': 'Doubling the object under test replaces the code you meant to verify with code you wrote in the test. The assertion then compares your mock to itself. Double only the boundaries: network, time, randomness, disk.',
    },
    {
      'title': 'Refactoring and changing behaviour in the same step',
      'wrong': r"""# one commit: rename, extract, and change the rounding rule
git commit -am "cleanup pricing and fix rounding\"""",
      'right': r"""git commit -am "extract pricing rule"        # green, behaviour identical
git commit -am "round half up to nearest paisa"   # red, then green""",
      'why': 'When structure and behaviour change together and a test fails, you cannot tell which change caused it. Separate commits keep the green bar meaningful and keep the blame readable when something breaks later.',
    },
    {
      'title': 'Chasing coverage instead of behaviour',
      'wrong': r"""# every branch hit, no behaviour stated
def test_calculator_branches():
    for a, op, b in [(1, "+", 2), (1, "-", 2), (1, "*", 2), (1, "/", 2)]:
        calculate(a, op, b)""",
      'right': r"""def test_division_by_zero_raises_rather_than_returning_infinity():
    with pytest.raises(ZeroDivisionError):
        calculate(1, "/", 0)""",
      'why': 'Coverage measures lines executed, not behaviour verified. A test that calls every branch and asserts nothing reaches 100 percent and catches nothing. Use coverage to find code nobody exercised, then decide whether the missing thing is a behaviour worth stating.',
    },
  ],
  'interview': [
    {
      'q': 'What are the three steps of the TDD cycle, and why does each matter?',
      'a': 'Red: a new failing test states the next behaviour and proves the test is wired to it. Green: the smallest production change that passes, which keeps you from building what nobody asked for. Refactor: with the bar green, improve the design without changing behaviour, running the suite after each small move. Skipping red produces tests that never proved anything; skipping refactor leaves a design shaped by the order you happened to write things.',
    },
    {
      'q': 'What is triangulation and when do you stop?',
      'a': 'Triangulation is adding examples with different inputs and outputs until a constant or a special case cannot pass, which forces the general rule. You stop when the next example would not change the implementation, only repeat a case you already cover. If you cannot invent a second example, either the behaviour is trivial or the requirement is unclear, and the second case is a question for the person who asked for the feature.',
    },
    {
      'q': 'How do you decide between a fake, a stub and a mock?',
      'a': 'Use a fake when the collaborator has behaviour the test depends on, such as a repository or a queue, because a working in-memory version keeps the test honest. Use a stub when the collaborator only supplies data, such as a clock or a rate table. Use a mock only when the interaction itself is the requirement, such as sending exactly one email or calling a payment API once with an idempotency key.',
    },
    {
      'q': 'Your test suite takes twelve minutes. Where do you start?',
      'a': 'Measure per-test duration and attack the top of the list. Most of the time is real sleeps, real network, or an expensive fixture rebuilt per test. Replace sleeps with waits on the condition, network with fakes plus a small contract layer, and expensive fixtures with one shared read-only instance. Then split the suite into a fast gate that runs on every save and a slow layer that runs on push.',
    },
    {
      'q': 'How does TDD work when you do not know the design yet?',
      'a': 'That is exactly when it helps most. Start outside-in with an acceptance test for the behaviour, then let the difficulty of writing each unit test tell you where the boundaries should be. A test that needs nine collaborators is telling you the object does too much. You still make design decisions, but each one is tested by the act of writing a test against it, before the cost of changing it grows.',
    },
    {
      'q': 'What is a characterisation test and why is it different from a unit test?',
      'a': 'A characterisation test pins what the code does today, including behaviour that looks like a bug, so you can refactor without changing it accidentally. It asserts the observed output rather than the intended one. In legacy work it is the first step: pin, then refactor under the pinned behaviour, then change behaviour deliberately with a normal red-green cycle.',
    },
    {
      'q': 'A test passes locally and fails in CI about once a week. Walk me through the diagnosis.',
      'a': 'First reproduce it: run the suite in random order and in parallel, and look for shared state. Then check the four usual sources: the wall clock and timezone, order dependence through a shared fixture, a race the test does not await, and an environment dependency such as a port, a locale or a network call. Once the category is known the fix is mechanical: inject the clock, isolate the fixture, wait on the condition, fake the boundary.',
    },
    {
      'q': 'Where would you not use TDD?',
      'a': 'Where the feedback loop cannot be short: exploratory spikes where the code will be thrown away, some UI layout work where the judgement is visual, and throwaway scripts. Even then the useful part survives: state the expected behaviour before you check it, and keep the check if the code lives. The practice is a tool for code that will be maintained, and the honest answer is that most production code qualifies.',
    },
    {
      'q': 'How would you introduce TDD to a team that has 200,000 lines and no tests?',
      'a': 'Not with a mandate. Pick one area with a real bug rate and a business owner who feels it, add characterisation tests around it, and fix a couple of bugs test-first so the loop is visible in a pull request. Then make the fast suite a required check on that area only. Teams copy what they see working in their own codebase far more readily than a policy.',
    },
    {
      'q': 'How do unit tests and integration tests divide the work in a service with a database?',
      'a': 'Unit tests own the decisions: pricing rules, state transitions, validation, error mapping, with time and I/O doubled. Integration tests own the things only real infrastructure can prove: the SQL, the transaction boundaries, the unique constraint that fires under concurrency, the serialisation of a response. Acceptance tests own the user journey through the HTTP surface. Each layer should be able to fail for its own reasons, and a bug found by an acceptance test that no unit test could have caught is a signal that a decision is hiding in the wiring.',
    },
  
  {'q': "What makes a test a good test?", 'a': "It asserts an outcome the caller can see, so it survives a refactor and fails when the behaviour changes. It has one reason to fail, it names the condition and the expectation, and it runs fast and deterministically. A test that asserts internal calls fails on both kinds of change and catches neither kind of bug."},
  {'q': "Why does the name of a test matter?", 'a': "Because a red build is read under pressure. A name that carries the condition and the outcome, refund over the paid amount is rejected, tells the reader what rule broke without opening the file, and it forces the author to decide what the single behaviour under test actually is."},
  {'q': "How do you keep test data readable?", 'a': "A factory function with sane defaults and keyword overrides, so each test names only the field it cares about, plus a fixture only for the expensive or shared resource with a lifetime. Never a shared mutable fixture: that is how a suite becomes order dependent and starts failing only when run together."},
  {'q': "When is a table-driven test the right shape?", 'a': "When one behaviour has many inputs: the boundaries of a rule, a parser's cases, a pricing table. One body, one row per case, and a failure that names the row. Keep the rows small enough to read, and include the empty case, the threshold and the maximum rather than one row per branch in the implementation."},
  {'q': "Is high coverage a sign of a good test suite?", 'a': "No. Line coverage says a line ran, not that anything was asserted, so a suite at ninety percent can still be unable to catch a wrong answer. Branch coverage is more useful because it names the untaken paths, and mutation testing is the honest check, because a surviving mutant is a bug no test would catch."},
  {'q': "What is a seam, and why does TDD produce more of them?", 'a': "A place where a test can replace a dependency without editing the code: a parameter, an interface with two implementations, an injection point. Writing the test first forces the hidden dependencies, a global clock or a module level client, to become arguments, which is why the design after TDD has more explicit boundaries."},
  {'q': "A test passes alone and fails in the suite. What is the cause?", 'a': "Shared mutable state: a module level object, a class attribute, a cached singleton, or rows another test wrote to the database. Fix it structurally, with fresh state per test, a fixture that cleans up, and a transaction or schema per test. Randomised ordering is how you prove the fix holds."},
  {'q': "How do you catch a breaking API change between two services?", 'a': "A contract test: the consumer records the request it makes and the response shape it needs, the provider verifies that expectation in its own pipeline, so the change fails on the provider's pull request rather than in production. Assert the fields and types the consumer reads, not the whole body, or every added field breaks every consumer."},
  {'q': "When would you write a property-based test instead of examples?", 'a': "When the behaviour is an invariant rather than a table: a round trip that must return the original, a sort that must be ordered and a permutation, a parser that must not raise. The generator finds the input you would not have written and shrinks it to the smallest failing case. It is a poor fit for a rule with a handful of known cases."},
  {'q': "Why is mocking a third party API a bad idea?", 'a': "Because the mock is your guess about their behaviour, and it keeps agreeing with you after they change. Wrap the vendor in an interface you own, fake that in tests, and let the vendor's change break the one wrapper with a test that fails. That keeps the double at your boundary instead of inside someone else's API."}
  ],
  'practice': [
    {
      'task': 'Build a rate limiter with strict TDD: ten requests per minute per key, with a fake clock. Write down each red step before you take it.',
      'good': 'The log shows at least eight red-green cycles, the first tests are constants, and later ones force the sliding window. The clock is injected from the first test, and no test sleeps.',
    },
    {
      'task': 'Take a function with no tests that formats money for display, write characterisation tests for it, then change one behaviour deliberately with a red-green cycle.',
      'good': 'The characterisation tests assert the current output including any oddity, the refactor keeps them green, and the behaviour change arrives as a new failing test rather than an edit to an existing one.',
    },
    {
      'task': 'Introduce a flaky test on purpose (sleep plus a shared fixture), then diagnose it as if you had inherited it: reproduce, categorise, fix, and prove the fix.',
      'good': 'The candidate can reproduce it on demand with a seed, names the category, and shows the fixed test passing a hundred consecutive runs in random order.',
    },
  ],
  'next': [
    ['Test-Driven Development by Example, Kent Beck (book)', 'https://www.oreilly.com/library/view/test-driven-development/0321146530/'],
    ['Working Effectively with Legacy Code, Michael Feathers (book)', 'https://www.oreilly.com/library/view/working-effectively-with/0131177052/'],
    ['Martin Fowler: Test Pyramid', 'https://martinfowler.com/articles/practical-test-pyramid.html'],
    ['pytest documentation', 'https://docs.pytest.org/en/stable/'],
  ],
}

COMPANY = [
  {
    'title': 'A logistics dispatch service where the fee rules are the business',
    'context': 'A same-day delivery company in three cities charges merchants by distance, weight band and time slot, with surcharges for rain and for addresses outside a polygon. Six engineers, a Node service, and a rule that a pricing change ships the same day it is requested. Every pricing rule is written test-first because a wrong fee is a merchant phone call within the hour.',
    'flow': [
      {
        'step': 'The rule arrives as a written example from the commercial team, with a real address pair and the fee they expect. That example becomes the first failing acceptance test, in their words, before anyone opens the pricing module.',
        'code': r"""it('charges the rain surcharge only inside the slot', async () => {
  const fee = await quote({ from: 'BKC', to: 'Bandra West', slot: '18:00-20:00', raining: true });
  expect(fee.total).toBe(14900);   // red: surcharge not implemented
});""",
        'lang': 'js',
      },
      {
        'step': 'Inside the module the rule is triangulated with three examples: surcharge inside the slot, outside the slot, and a slot that straddles the rain window. The straddling case is the one that always breaks the naive implementation.',
        'code': r"""it.each([
  ['18:00-20:00', true, 14900],
  ['10:00-12:00', true, 12900],
  ['18:00-20:00', false, 12900],
])('quotes %s with rain=%s as %i', (slot, raining, expected) => {
  expect(quoteSync({ slot, raining })).toBe(expected);
});""",
        'lang': 'js',
      },
      {
        'step': 'The clock and the weather feed are doubled at the boundary, so the suite runs in milliseconds and never depends on the weather in Mumbai on the day CI runs.',
        'code': r"""const weather = { isRaining: () => true };          // stub
const clock = { now: () => new Date('2026-07-14T19:10:00+05:30') };
const pricing = new Pricing({ weather, clock });""",
        'lang': 'js',
      },
      {
        'step': 'The dispatch allocation, which is where money is really lost, is tested against a real database in a container, because the interesting failures are unique constraints and transaction boundaries under concurrency.',
        'code': r"""it('never assigns the same rider twice under a burst', async () => {
  const ids = await Promise.all([1,2,3,4,5].map(() => dispatch.assign('order-1')));
  expect(new Set(ids).size).toBe(1);       // all callers see the same rider
});""",
        'lang': 'js',
      },
      {
        'step': 'A pricing change is reviewed as a diff of tests first. If the pull request has no red test in its history, the reviewer asks for the example that motivated the change.',
        'code': r"""# review checklist, applied to every pricing PR
- [ ] a failing test exists for the new rule (red commit visible in history)
- [ ] boundary cases covered: slot edges, polygon edge, weight band edge
- [ ] no new call to Date.now() or fetch() inside the module""",
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A rain surcharge charged in a city where it was not raining',
        'why': 'The weather feed returns a city-level flag and the test only ever stubbed one city, so nothing exercised the mapping from polygon to city.',
        'fix': 'Stub the feed per city and add a test that asserts the surcharge is zero for a polygon outside the flagged city, with both cities in the same test.',
      },
      {
        'what': 'Two riders assigned to one order at peak',
        'why': 'The allocation logic was tested with a fake repository that could not enforce the unique constraint, so the race only existed in production.',
        'fix': 'Keep the unit tests for the decision, and add one integration test per allocation rule that runs against the real constraint with concurrent callers.',
      },
      {
        'what': 'A pricing change shipped with all tests green and the fee wrong',
        'why': 'The engineer updated the expected value in the existing test instead of adding a new one, which turned a behaviour change into a passing diff.',
        'fix': 'Review expected-value edits as behaviour changes: they need a linked request and a new case that states the new rule, not an edit to the old one.',
      },
    ],
    'question': 'When a commercial request contradicts a rule that a test already pins, who decides which one is wrong: the test, the request, or the person who wrote the test last year?',
  },
  {
    'title': 'A hospital scheduling integration that had to be testable before it could be trusted',
    'context': 'A healthtech vendor integrates with three hospital information systems to book appointments. Each hospital has its own HL7 dialect, its own downtime window and its own definition of a cancelled slot. The codebase is eight years old, has 12 percent coverage, and every release needs a manual regression run that takes two days.',
    'flow': [
      {
        'step': 'Start with characterisation, not redesign. Record real request and response pairs from each hospital and pin the current parser output against them, including the fields it gets wrong.',
        'code': r"""from datetime import datetime, timedelta, timezone

def test_parses_st_marys_adt_a08_message():
    msg = Path("fixtures/st_marys/a08.txt").read_text()
    event = parse_adt(msg)
    assert event.patient_id == "MRN-88213"
    assert event.appointment_at == datetime(2026, 4, 2, 9, 30)   # local, not UTC (current behaviour)""",
        'lang': 'python',
      },
      {
        'step': 'Create seams one at a time. The parser is a pure function already; the sender is not, so the socket is replaced by an injected transport that the tests can drive.',
        'code': r"""class Hl7Sender:
    def __init__(self, transport):     # was: socket.create_connection(...) inside send()
        self.transport = transport

    def send(self, message):
        return self.transport.write(message.encode("utf-8"))""",
        'lang': 'python',
      },
      {
        'step': 'Write the missing acceptance tests for the three journeys that matter, against the HTTP surface with a stubbed hospital transport: book, reschedule, cancel.',
        'code': r"""import json

def test_reschedule_keeps_the_same_appointment_id(client, stub_hospitals):
    booked = client.post("/appointments", json={"patient": "MRN-88213", "slot": "2026-04-02T09:30"}).json()
    moved = client.patch(f"/appointments/{booked['id']}", json={"slot": "2026-04-03T11:00"}).json()
    assert moved["id"] == booked["id"]
    assert stub_hospitals.last_message().startswith("MSH|^~\\&|")""",
        'lang': 'python',
      },
      {
        'step': 'Now change behaviour with a normal loop. The UTC bug is a red test first, then a fix, with the characterisation test updated in the same commit and the reason recorded.',
        'code': r"""from datetime import datetime, timedelta, timezone

def test_appointment_time_is_interpreted_in_the_hospital_timezone():
    event = parse_adt(Path("fixtures/st_marys/a08.txt").read_text())
    assert event.appointment_at == datetime(2026, 4, 2, 9, 30, tzinfo=ZoneInfo("Asia/Kolkata"))""",
        'lang': 'python',
      },
      {
        'step': 'Replace the two-day manual regression with the suite plus a recorded-fixture replay per hospital, so a release candidate is verified in twenty minutes against traffic the vendor already saw.',
        'code': r"""make verify HOSPITAL=st_marys   # replay 400 recorded messages through the parser
make verify HOSPITAL=apollo     # same suite, different fixtures""",
        'lang': 'bash',
      },
    ],
    'failures': [
      {
        'what': 'A refactor changed the timestamp format and broke two hospitals silently',
        'why': 'The only tests were on the parser, and the serialiser was covered by nothing; the manual regression caught it three days later.',
        'fix': 'Add round-trip tests: parse a recorded message, serialise it, and compare against the original with the fields the hospital actually validates.',
      },
      {
        'what': 'Tests that pass locally and fail in the release pipeline',
        'why': 'A shared fixture directory was rewritten by one test, so the suite only worked in the order the developer happened to run it.',
        'fix': 'Make fixtures read-only and copy into a temp directory per test; run the suite in random order in CI so the dependency cannot come back.',
      },
      {
        'what': 'Nobody trusted the new suite because it failed on the first run for unrelated reasons',
        'why': 'The suite was added on top of code with hidden global state, so 40 tests failed before any work started and the team stopped looking.',
        'fix': 'Land the harness with a known-failing list that is skipped and ticketed, so the suite is green on day one and each item is a small, visible job.',
      },
    ],
    'question': 'Which hospital gets to define what a cancelled slot means when two of them disagree, and what does the schedule show a patient while that is being decided?',
  },
]

PROJECTS = [
  {
    'title': 'A money transfer kata, driven strictly by the loop',
    'brief': 'Build an account transfer service with balances, an overdraft rule, a per-day limit and an audit trail. Every line of production code must be preceded by a failing test you can show.',
    'time': 'One evening',
    'stack': 'Python 3.12, pytest, an in-memory repository',
    'steps': [
      {
        'text': 'Start with the smallest thing that can be true: a new account has the opening balance. Red, green, refactor, commit.',
        'code': r"""def test_new_account_has_opening_balance():
    assert Account.open(1000).balance == 1000""",
        'lang': 'python',
      },
      {
        'text': 'Triangulate the transfer: success, insufficient funds, and a transfer to a closed account. Each one forces a different piece of the rule.',
        'code': r"""def test_transfer_moves_money_both_ways():
    a, b = Account.open(1000), Account.open(0)
    transfer(a, b, 250)
    assert (a.balance, b.balance) == (750, 250)

def test_transfer_beyond_balance_is_rejected():
    with pytest.raises(InsufficientFunds):
        transfer(Account.open(100), Account.open(0), 250)""",
        'lang': 'python',
      },
      {
        'text': 'Add the daily limit with an injected clock, so the test for "the limit resets at midnight" does not take a day.',
        'code': r"""from datetime import datetime, timedelta, timezone

clock = FakeClock(datetime(2026, 3, 1, 23, 59))
transfer(a, b, 10000, clock=clock)
with pytest.raises(DailyLimitExceeded):
    transfer(a, b, 1, clock=clock)
clock.advance(minutes=2)
transfer(a, b, 1, clock=clock)      # new day, new allowance""",
        'lang': 'python',
      },
      {
        'text': 'Add the audit trail as a fake log you can assert on, then keep the whole suite under a second and commit each cycle separately.',
        'code': r"""def test_audit_records_both_sides_of_a_transfer():
    log = MemoryLog()
    transfer(Account.open(500), Account.open(0), 100, log=log)
    assert [(e.side, e.amount) for e in log.entries] == [("debit", 100), ("credit", 100)]""",
        'lang': 'python',
      },
    ],
    'done': [
      'Git history shows at least twelve red-green-refactor commits',
      'Every rule has a boundary test, not just a happy path',
      'Time is injected everywhere and no test sleeps',
      'The suite runs in under a second and is the only thing you trust when refactoring',
    ],
    'learn': 'The rhythm of the loop, triangulation as a design tool, fakes over mocks, and how an injected clock removes a whole category of test.',
  },
  {
    'title': 'A CSV importer built outside-in with a walking skeleton',
    'brief': 'Take three messy supplier spreadsheets and build an importer that a non-technical operator can run, starting from an acceptance test and a thin slice through every layer.',
    'time': 'One weekend',
    'stack': 'Python 3.12, pytest, SQLite, a small CLI',
    'steps': [
      {
        'text': 'Write the acceptance test first, in the operator language: given a file, the catalogue gains the right rows and reports the bad ones.',
        'code': r"""def test_import_reports_bad_rows_without_stopping(tmp_path, db):
    f = tmp_path / "supplierA.csv"
    f.write_text("sku,price,qty\nA-1,100,2\nA-2,notanumber,1\nA-3,50,4\n")
    report = import_catalogue(f, db)
    assert report.imported == 2
    assert report.rejected == [(3, "price not a number")]""",
        'lang': 'python',
      },
      {
        'text': 'Build the walking skeleton: CLI to parser to repository to table, returning zeros. Deploy it or run it end to end before any real parsing exists.',
        'code': r"""python -m catalogue import samples/supplierA.csv
# imported 0, rejected 0   <- ugly, but every layer is wired""",
        'lang': 'bash',
      },
      {
        'text': 'Walk inward with a unit test per dialect, and let the tests decide the design: one parser with a dialect table, not three parsers.',
        'code': r"""from decimal import Decimal

DIALECTS = {"A": dict(delim=",", decimal="."), "B": dict(delim=";", decimal=",")}

@pytest.mark.parametrize("line,dialect,price", [
    ("A-1,1234.50,2", "A", Decimal("1234.50")),
    ("B-1;1234,50;2", "B", Decimal("1234.50")),
])
def test_parses_price_per_dialect(line, dialect, price):
    assert parse_row(line, dialect).price == price""",
        'lang': 'python',
      },
      {
        'text': 'Add the failure cases the operator will actually hit, one red test at a time: duplicate sku, blank price, header row in a different case, a file with a BOM.',
        'code': r"""def test_duplicate_sku_is_rejected_not_overwritten(tmp_path, db):
    ...
    assert report.rejected == [(4, "duplicate sku A-1")]""",
        'lang': 'python',
      },
    ],
    'done': [
      'The acceptance test passes end to end through CLI, parser, repository and database',
      'Each dialect has its own unit tests and a shared parser',
      'Bad rows are reported with their line number and a reason, and the good rows still import',
      'The skeleton was running before any real parsing was written',
    ],
    'learn': 'Outside-in sequencing, the walking skeleton as a way to find integration problems early, and dialect-driven design that emerges from tests.',
  },
  {
    'title': 'A characterisation harness around a legacy pricing module',
    'brief': 'Take a 900-line pricing module with no tests, pin its current behaviour with characterisation tests generated from real inputs, then make one deliberate change safely.',
    'time': 'Two evenings',
    'stack': 'Python 3.12, pytest, a folder of recorded production inputs',
    'steps': [
      {
        'text': 'Collect real inputs. Export a few hundred anonymised orders that the module has already priced in production, with the price it returned.',
        'code': r"""# orders.csv: the inputs the module actually saw last month
# prices.csv: what it charged, which is the truth for now""",
        'lang': 'text',
      },
      {
        'text': 'Write a harness that replays them and pins the output, so every future change either keeps every price identical or fails loudly.',
        'code': r"""@pytest.mark.parametrize("row", load_rows("orders.csv"))
def test_price_is_unchanged_for_recorded_order(row):
    assert legacy_price(row.as_dict()) == row.expected_price""",
        'lang': 'python',
      },
      {
        'text': 'Use the failures to find the surprises: cases where the module throws, or returns a price of zero, or depends on the current date. Each one gets recorded explicitly rather than hidden.',
        'code': r"""def test_zero_price_for_promo_orders_is_current_behaviour():
    # pinned deliberately: promo orders are priced elsewhere downstream
    assert legacy_price({"promo": True, "amount": 1000}) == 0""",
        'lang': 'python',
      },
      {
        'text': 'Now make the intended change with a normal red-green cycle, and use the harness as the proof that nothing else moved.',
        'code': r"""def test_rounds_half_up_instead_of_bankers():
    assert legacy_price({"amount": 1005, "tax": 0.05}) == 1055   # red: returns 1054""",
        'lang': 'python',
      },
    ],
    'done': [
      'Every recorded production order is pinned by a test',
      'Odd behaviour is pinned deliberately with a comment saying why',
      'The intended change is made with a red test, and the harness proves nothing else changed',
      'The harness runs in the same time as the old manual check, in a fraction of the effort',
    ],
    'learn': 'Characterisation testing, seams, and the difference between pinning behaviour and approving it.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals', 'fundamentals', 'practical', 'practical', 'practical',
  'debugging', 'debugging', 'system design', 'system design', 'practical',
]

DIAGRAMS = {
  'concept': {
    'The red-green-refactor cycle': {
      'svg': chain([
        {'t': 'Next behaviour', 's': 'one sentence from the requirement', 'f': 'a vague sentence produces a vague test'},
        {'t': 'RED', 's': 'test written, run, failing on purpose', 'f': 'fails on an import error: you learned nothing'},
        {'t': 'GREEN', 's': 'least code that passes, however ugly', 'f': 'writing the whole design here skips the loop'},
        {'t': 'REFACTOR', 's': 'structure changes, behaviour does not', 'f': 'editing behaviour here hides the change'},
        {'t': 'Commit', 's': 'one small, reversible step', 'f': 'a big commit makes a failure unattributable'},
        {'t': 'Repeat', 's': 'next behaviour, minutes later', 'f': 'batching many tests kills the feedback'},
      ]),
      'caption': 'The loop, with the specific way each state stops teaching you anything.',
      'steps': steps(
        ('Next behaviour', 'Chooses the smallest statement of what should be true next.',
         'A sentence precise enough to become an assertion.',
         'A requirement like "handle refunds" produces a test that asserts nothing specific, and the loop has no target.'),
        ('RED', 'Proves the test is connected to the code path.',
         'A failing run whose message names the missing behaviour.',
         'A failure caused by a typo, a missing import or a wrong fixture path means the test never reached the behaviour.'),
        ('GREEN', 'Writes the least production code that passes.',
         'A green run, often with embarrassing code.',
         'Designing the full solution here produces untested code and a test that only covers the first path.'),
        ('REFACTOR', 'Improves structure with the suite as the safety net.',
         'The same behaviour with a simpler shape, tests still green.',
         'Mixing a behaviour change into a refactor makes a failure ambiguous, and the commit hard to revert.'),
        ('Commit', 'Records one reversible step with its test.',
         'A history where every commit is green.',
         'Large commits lose the property that made the loop useful: a failure with one plausible cause.'),
        ('Repeat', 'Returns to the next behaviour while the context is fresh.',
         'A short cycle, typically minutes.',
         'Batching five tests before running them turns the loop into test-after with extra steps.'),
      ),
    },
    'Triangulation and the smallest failing test': {
      'svg': chain([
        {'t': 'Example 1', 's': 'one input, one expected output', 'f': 'a constant passes it'},
        {'t': 'Example 2', 's': 'different input, different output', 'f': 'same output both times: the test proves nothing'},
        {'t': 'Example 3', 's': 'a boundary or a second dimension', 'f': 'a copy of example 2 adds no pressure'},
        {'t': 'Rule emerges', 's': 'the only implementation that fits all three', 'f': 'an over-fitted special case still passes'},
        {'t': 'Stop', 's': 'next example would not change the code', 'f': 'continuing adds tests, not design'},
      ]),
      'caption': 'Each example squeezes the implementation a little further towards the real rule.',
      'steps': steps(
        ('Example 1', 'Forces the behaviour to exist at all.',
         'A call and an expected value.',
         'Any implementation passes, including return 100, and that is fine for exactly one cycle.'),
        ('Example 2', 'Removes the constant.',
         'A second pair that the constant cannot satisfy.',
         'If both examples expect the same value, the constant survives and you have learned nothing.'),
        ('Example 3', 'Adds a dimension: quantity, boundary, error case.',
         'A case that the naive implementation gets wrong.',
         'A third example that is a copy of the second gives no new pressure and inflates the suite.'),
        ('Rule emerges', 'The general implementation becomes the shortest way to pass.',
         'Production code with a real rule and no special cases.',
         'A chain of if statements tuned to each example passes the suite and will fail the next input.'),
        ('Stop', 'Ends the cycle for this behaviour.',
         'A committed test set that states the rule.',
         'Adding examples that cannot fail keeps you busy without improving the design.'),
      ),
    },
    'Test doubles: stubs, mocks, fakes, and spies': {
      'svg': chain([
        {'t': 'Unit under test', 's': 'the code whose behaviour you are stating', 'f': 'if this is doubled, the test proves nothing'},
        {'t': 'Boundary', 's': 'network, clock, disk, randomness', 'f': 'an un-doubled boundary makes the test slow and flaky'},
        {'t': 'Double', 's': 'stub, fake, spy or mock', 'f': 'the wrong kind couples the test to internals'},
        {'t': 'Interaction', 's': 'calls recorded with arguments', 'f': 'a count with no arguments passes on wrong data'},
        {'t': 'Assertion', 's': 'value for a stub, interaction for a mock', 'f': 'asserting the double instead of the unit'},
      ]),
      'caption': 'Where the line goes: double the boundary, never the thing you are describing.',
      'steps': steps(
        ('Unit under test', 'Holds the behaviour the test exists to state.',
         'A real object, constructed by the test.',
         'Doubling it replaces the code under test with code from the test, and the assertion compares the test to itself.'),
        ('Boundary', 'Identifies what must not run for real.',
         'A seam where a dependency is injected.',
         'A boundary left real turns a millisecond test into a seconds-long test that fails when the network does.'),
        ('Double', 'Chooses the simplest double that works.',
         'A fake with behaviour, a stub with a value, a spy with a record.',
         'A mock where a fake would do couples the test to call order and breaks on every harmless refactor.'),
        ('Interaction', 'Records what crossed the boundary.',
         'Arguments, counts, order.',
         'Asserting only the count lets the wrong recipient, amount or id pass unnoticed.'),
        ('Assertion', 'States the outcome that matters.',
         'A returned value, or a verified interaction.',
         'Asserting on the double rather than the unit means the test passes when the unit does nothing at all.'),
      ),
    },
  },
}

VIDEOS = {
  'The red-green-refactor cycle': {
    'id': 'B1j6k2j2eJg', 'title': 'Test-Driven Development In Python // The Power of Red-Green-Refactor',
    'channel': 'ArjanCodes', 'length': '15:10', 'views': '136,136',
    'why': 'A full cycle on real code, including the embarrassing green step, which is the part most tutorials skip.',
  },
  'Triangulation and the smallest failing test': {
    'id': '2xkb6sfH4wc', 'title': 'Use unit test triangulation to build better code',
    'channel': 'Pluralsight', 'length': '9:08', 'views': '2,719',
    'why': 'Shows how a second and third example force the general rule instead of a constant, with the code evolving on screen.',
  },
  'Test doubles: stubs, mocks, fakes, and spies': {
    'id': 'NPp2pvhGbkM', 'title': 'Unit Tests and Test Doubles like Mocks, Stubs & Fakes',
    'channel': 'The Zeroth Mind', 'length': '17:32', 'views': '150,201',
    'why': 'The clearest comparison of the four double types with a worked example of each, and why the distinction changes the test.',
  },
  'Outside-in TDD and the walking skeleton': {
    'id': 'xYyhNfAkV-A', 'title': 'Follow Walking Skeleton Approach - Modern Software Architecture',
    'channel': 'Synergy Software Architecture', 'length': '6:44', 'views': '176',
    'why': 'Explains the thin end-to-end slice as an architecture habit rather than a testing trick, which is how it pays off.',
  },
  'Unit, integration, and the testing pyramid': {
    'id': 'YaXJeUkBe4Y', 'title': '5 Types of Testing Software Every Developer Needs to Know',
    'channel': 'Alex Hyett', 'length': '6:24', 'views': '244,210',
    'why': 'A quick, accurate tour of the layers and what each one is actually able to catch.',
  },
  'Refactoring safely under a green bar': {
    'id': 'lkZ6Wo65ULA', 'title': 'How to Safely Refactor Legacy Code Using Adapt Parameter',
    'channel': 'Emily Bache', 'length': '13:49', 'views': '6,760',
    'why': 'One seam technique demonstrated end to end with tests as the safety net, which is the skill refactoring under TDD depends on.',
  },
  'Test speed, determinism, and flaky tests': {
    'id': 'CwfohDaRpig', 'title': '3 Reasons for Playwright Flaky Tests (and How To Fix It)',
    'channel': 'Artem Bondar', 'length': '10:42', 'views': '13,652',
    'why': 'Names the three mechanical causes of flakiness and shows the fix for each, which transfers to any test runner.',
  },
  'TDD in a legacy codebase': {
    'id': '-uzOL_NNEOI', 'title': 'Tackling Tough Parts Of Test Driven Development (TDD) With Michael Feathers',
    'channel': 'Modern Software Engineering', 'length': '8:53', 'views': '14,986',
    'why': 'Feathers on why legacy code needs characterisation before change, from the person who wrote the book on it.',
  },
}
