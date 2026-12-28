# -*- coding: utf-8 -*-
"""Deep page: Hexagonal Architecture."""

from diagrams import chain, steps

PAGE = {
 "title": "Hexagonal Architecture",
 "standfirst": "Hexagonal architecture, or ports and adapters, puts the application in the middle and treats everything it talks to as an outside. A database, a web request, a message queue and a test are all equally external. That symmetry is the whole idea, and it is what makes the pattern easier to apply than the diagrams suggest.",
 "what": {
  "plain": "The application core contains the use cases. Around it are ports: interfaces the core declares for what it needs, and interfaces the core exposes for what can drive it. Adapters implement those ports: an HTTP controller drives the application, a Postgres repository is driven by it, and so is a queue consumer or a test double. Nothing in the core imports a framework, a driver or a client. The name comes from a drawing where the application is a hexagon with several sides, because the original point was that there is no top and no bottom: the UI is not above the database, they are both outside.",
  "picture": "A service needs to be callable from an HTTP request and from a nightly batch, and it needs to store data in Postgres in production and in memory in tests. With layers, the HTTP path and the batch path become two code paths that drift. With ports and adapters, there is one use case and two driving adapters, and the storage is a driven adapter swapped by configuration. The test that proves it is a test that calls the same use case from a fake adapter in microseconds.",
  "aside": "The mental model: the hexagon is a symmetry claim, not a shape. Every way in and every way out is an adapter, and the core cannot tell which one is being used. If your core can tell, the pattern is not applied, whatever the drawing says.",
 },
 "why": {
  "problem": "An application that talks to the world through whatever was available first ends up with its logic in the framework's controllers and its rules in the database. Then the second entry point, a batch job or a CLI, becomes a copy of the controller, and the test needs a database because the rules can only run inside one. Ports and adapters answer a specific question: what would this application look like if every external thing were a detail, including the one it was built around?",
  "before": "The layered application put the database at the bottom and the UI at the top, and dependencies pointed down, which made the database the foundation of the design. Cockburn's objection was that this privileged the database and the UI over the application, and that neither deserves it. The hexagonal drawing removes the top and bottom and makes every side equal, which is a small change in the picture and a large change in what a codebase can do.",
  "aside": "In an interview, the question is about symmetry and about testing. Anyone can say ports and adapters. The person who can explain why the test adapter is not a special case, and why a batch job and an HTTP request should be the same shape to the core, has used it.",
 },
 "concepts": [
  {"name": "Ports and adapters: inside and outside",
   "body": "A port is an interface at the boundary of the application, and there are two kinds. A driving port is what the outside uses to invoke the application: place an order, settle a batch. A driven port is what the application needs from outside: store an order, publish an event, read the clock. An adapter implements a port on the outside: a controller implements the driving side by translating HTTP into a call, a repository implements the driven side by translating a call into SQL. The core declares both kinds of interface and imports neither implementation, which is what makes the direction of dependency point inward for every side.",
   "code": r'''# a driving port: what the outside may ask the application to do
class PlaceOrderUseCase(Protocol):
    def execute(self, cmd: PlaceOrderCommand) -> str: ...

# a driven port: what the application needs from outside
class Orders(Protocol):
    def save(self, order: Order) -> None: ...
    def by_id(self, order_id: str) -> Order: ...

class Clock(Protocol):
    def now(self) -> datetime: ...

# the implementation, in an adapter, imports the port and not the reverse
class HttpPlaceOrder:
    def __init__(self, use_case: PlaceOrderUseCase): ...
    def handle(self, request) -> Response: ...''',
   "lang": "python"},
  {"name": "The hexagon is not six sides: why the shape",
   "body": "The number six is arbitrary. The shape exists to say that there is no privileged side: the database is not below the application and the UI is not above it, they are both outside and both reachable only through a port. That matters because it stops the design from assuming one kind of caller. A batch job, an HTTP request, a CLI command and a test are four driving adapters of the same core, and a database, a message broker and an in memory store are three driven adapters. Once you accept the symmetry, the questions about where logic belongs become easy: if it knows about HTTP or SQL, it is an adapter.",
   "code": r'''# four drivers, three driven adapters, one core
# driving:   http_controller, batch_job, cli_command, test_driver
# driven:    postgres_orders, kafka_publisher, in_memory_orders

# the composition root decides which are wired, and it is the only file that knows
def build(env):
    orders = PostgresOrders(env.db) if env.production else InMemoryOrders()
    publisher = KafkaPublisher(env.broker) if env.production else NullPublisher()
    return PlaceOrder(orders, publisher, SystemClock())''',
   "lang": "python"},
  {"name": "Ports: the interface the application declares",
   "body": "The important detail is who declares the interface. In hexagonal architecture the core declares what it needs, in its own vocabulary, and the adapter conforms. That is what keeps the dependency pointing inward and what keeps the interface small: a port declared by the application has three methods because the application needs three, while an interface declared by a database client has twenty because the client has twenty. Ports should be named after the domain, not after the technology: Orders, not OrderRepositoryInterface, and definitely not PostgresGateway.",
   "code": r'''# declared by the core, in domain language, as small as the use case needs
class Ledger(Protocol):
    def post(self, entry: Entry) -> None: ...
    def balance(self, account: str) -> Money: ...

# not this: an interface shaped like the driver it will be implemented with
# class DatabaseGateway(Protocol):
#     def execute(self, sql: str, params: list) -> list: ...
#     def begin(self) -> None: ...

# the second shape leaks SQL into the core through the port itself''',
   "lang": "python"},
  {"name": "Driving and driven adapters: two different directions",
   "body": "The two kinds of adapter are tested differently and fail differently. A driving adapter translates an external event into a call: it parses a request, validates the shape, builds a command, calls the port, and turns the result into a response. Its bugs are about the translation, so its tests are about malformed input and status codes. A driven adapter translates a call into an external effect: it maps an entity to rows, handles the transaction, maps errors back into domain errors. Its bugs are about the mapping and the failure modes, so its tests run against the real system. Confusing the two is common: a controller that contains business rules is a driving adapter that grew, and a repository that returns a query builder is a driven adapter that leaked.",
   "code": r'''# driving adapter: translate, do not decide
def handle(self, request):
    cmd = PlaceOrderCommand(customer_id=request.headers["x-customer"],
                            lines=[Line(l["sku"], l["qty"], l["price"]) for l in request.json()["lines"]])
    order_id = self.use_case.execute(cmd)
    return Response(201, {"order_id": order_id})

# driven adapter: map, and translate failures into domain errors
def save(self, order):
    try:
        self.db.execute("insert into orders ...", order.to_row())
    except UniqueViolation:
        raise OrderAlreadyExists(order.id) from None''',
   "lang": "python"},
  {"name": "Cockburn's own account, and what he insists on",
   "body": "Alistair Cockburn published the pattern in 2005 and has spent years correcting what people made of it. His emphasis: the pattern is about the application being usable by a human, a program, a test or a batch job without change, and about the application being developed and tested in isolation from its runtime devices and databases. He is explicit that it does not require a domain model, does not forbid a framework, and does not prescribe how many layers you have. The one thing he insists on is the inside outside asymmetry: the inside knows nothing of the outside, and the outside is where every technology lives.",
   "code": r'''# Cockburn's acceptance test for the pattern, in one question:
# can this use case run with every driven port replaced by a fake,
# and with no framework started?
def test_place_order_runs_with_no_framework_and_no_database():
    orders, publisher = InMemoryOrders(), RecordingPublisher()
    use_case = PlaceOrder(orders, publisher, FixedClock(datetime(2026, 1, 1)))
    order_id = use_case.execute(PlaceOrderCommand("c-1", [Line("sku-1", 2, Money(500))]))
    assert orders.by_id(order_id).total == Money(1000)
    assert publisher.published == [OrderPlaced(order_id)]''',
   "lang": "python"},
  {"name": "Testing: the reason for the shape",
   "body": "The pattern earns its cost in the test suite. Because every driven port is an interface, the core runs against fakes with no database, no broker and no clock, so the tests for the rules are fast and deterministic. Because every driving port is also an interface, the same core can be driven by a test adapter that speaks in domain terms rather than HTTP, so the tests read as business scenarios. And because the adapters are thin, each one has a small test against its real dependency: a repository test against a container, a controller test that asserts the mapping. The shape of the suite mirrors the shape of the design, which is the clearest sign the pattern is real.",
   "code": r'''# three kinds of test, matching the three kinds of component
# 1. core: fast, no IO, the majority of the suite
def test_rejects_order_over_credit_limit():
    with pytest.raises(CreditLimitExceeded):
        PlaceOrder(InMemoryOrders(), NullPublisher(), FixedClock()).execute(big_order())

# 2. driven adapter: against the real dependency, few of them
@pytest.mark.integration
def test_postgres_orders_round_trips(postgres):
    repo = PostgresOrders(postgres)
    repo.save(sample_order())
    assert repo.by_id(sample_order().id).total == sample_order().total

# 3. driving adapter: the mapping only
def test_http_maps_unknown_sku_to_422(client):
    assert client.post("/orders", json={"lines": [{"sku": "nope", "qty": 1}]}).status_code == 422''',
   "lang": "python"},
  {"name": "Hexagonal in a framework-heavy stack",
   "body": "The pattern is often declared impossible in a stack where the framework owns the entry point, and it is not. The trick is that the framework lives in one adapter: the HTTP framework instantiates a thin handler that builds a command and calls a port. The core is a plain library the framework happens to call. Dependency injection is where this gets tested, because the wiring must live in one composition root and not in annotations scattered through the core. In Spring, that means the core is a plain module with no Spring imports and the adapters are the beans; in Django or FastAPI, the core is imported by the view and imports nothing back. The failure mode is a core that needs the container to start.",
   "code": r'''# the whole framework surface of the application, in one file
# adapters/http/app.py
from fastapi import FastAPI, Request
from application.place_order import PlaceOrder, PlaceOrderCommand
from adapters.postgres.orders import PostgresOrders
from adapters.system.clock import SystemClock

app = FastAPI()
use_case = PlaceOrder(PostgresOrders(pool()), NullPublisher(), SystemClock())

@app.post("/orders")
def place_order(request: Request):
    body = request.json()
    order_id = use_case.execute(PlaceOrderCommand(body["customer_id"], to_lines(body)))
    return {"order_id": order_id}
# application/ imports nothing from fastapi, and a test proves it''',
   "lang": "python"},
  {"name": "Hexagonal against clean and layered",
   "body": "The three names get used interchangeably and they are not the same thing. Layered architecture is the base pattern: horizontal layers with dependencies pointing down, which usually means the database is at the bottom and everything depends on it. Hexagonal keeps the layers but removes the top and bottom: the application is central and every technology is an adapter, with no rule about how many internal layers exist. Clean architecture keeps the hexagonal boundary and adds an internal structure of entities, use cases, interface adapters and frameworks, plus a dependency rule that also governs the inside. In practice a hexagonal codebase is usually also a clean one, because the boundary and the dependency rule come together. The useful distinction is that hexagonal is about the boundary with the outside, and clean is about the shape of the inside.",
   "code": r'''# layered: dependencies point down, the database is the foundation
# ui -> service -> repository -> sqlalchemy -> postgres

# hexagonal: the core is central, everything else is an adapter
# http | batch | cli  ->  core  ->  postgres | kafka | clock

# clean: the hexagonal boundary plus a rule for the inside
# entities <- use cases <- interface adapters <- frameworks''',
   "lang": "text"},
 ],
 "worked": [
  {"title": "Add a nightly batch entry point without touching the core",
   "problem": "A settlement use case is only reachable from an HTTP endpoint. Finance wants the same settlement to run nightly over a file, and the first instinct is to copy the controller logic into a batch job. The hexagon says there is one use case and a second driving adapter.",
   "steps": [
    {"text": "Find the driving port. If the use case is a class with an execute method, the port is that method's signature, and the command object is the input contract.",
     "code": r'''class SettlePeriodUseCase(Protocol):
    def execute(self, cmd: SettlePeriodCommand) -> SettlementResult: ...'''},
    {"text": "Write the batch adapter to build the same command from the file, not from the request. It parses, validates, builds, calls, and reports. It contains no settlement rules.",
     "code": r'''class NightlySettlementJob:
    def __init__(self, use_case: SettlePeriodUseCase): self.use_case = use_case
    def run(self, path):
        for row in csv.DictReader(open(path)):
            try:
                self.use_case.execute(SettlePeriodCommand(row["period"], Money(row["amount"])))
            except DomainError as e:
                log.warning("skipped %s: %s", row["period"], e)'''},
    {"text": "The batch adapter imports the port and the command, never the other way. Nothing in the application package changed, which is the test of whether the boundary was real.",
     "code": r'''# git diff --stat on the commit that added the batch job
# adapters/batch/nightly_settlement.py | 24 ++++++
# 1 file changed, 24 insertions(+)'''},
   ],
   "final": "One use case, two driving adapters, and the core diff is empty. The next entry point costs a file, not a copy."},
  {"title": "Run the core against an in-memory store in tests",
   "problem": "The test suite needs Postgres for every rule test, which makes it slow and flaky. The port already exists, so the fix is an adapter, not a mocking library.",
   "steps": [
    {"text": "Write the in-memory adapter against the port's own semantics, including the errors. If the port raises OrderAlreadyExists, the fake must too, or the tests prove nothing about production.",
     "code": r'''class InMemoryOrders:
    def __init__(self): self.rows: dict[str, Order] = {}
    def save(self, order):
        if order.id in self.rows: raise OrderAlreadyExists(order.id)
        self.rows[order.id] = order
    def by_id(self, order_id):
        if order_id not in self.rows: raise OrderNotFound(order_id)
        return self.rows[order_id]'''},
    {"text": "Point the rule tests at the fake and keep one integration test on the real adapter. The split is the point: many fast tests on the fake, few slow tests on Postgres.",
     "code": r'''@pytest.fixture
def use_case():
    return PlaceOrder(InMemoryOrders(), RecordingPublisher(), FixedClock(NOW))

def test_duplicate_order_is_rejected(use_case):
    use_case.execute(cmd("o-1"))
    with pytest.raises(OrderAlreadyExists): use_case.execute(cmd("o-1"))'''},
    {"text": "Guard against fake drift: run the same conformance test against both adapters, so the fake cannot quietly disagree with the real one.",
     "code": r'''@dataclass
class OrdersContract:
    orders: Orders
    def test_save_then_load(self): ...
    def test_missing_raises(self): ...
    def test_duplicate_raises(self): ...

class TestInMemory(OrdersContract, ...): orders = InMemoryOrders()
class TestPostgres(OrdersContract, ...): orders = PostgresOrders(pg)'''},
   ],
   "final": "The suite drops from minutes to under a second for the rule tests, and the contract test keeps the fake honest. The integration suite stays small because it now tests one adapter, not the application."},
  {"title": "Swap a payment provider behind a driven port",
   "problem": "A payment integration is called directly from the order service, and a second provider is needed for a new market. Direct calls mean a branch in the business logic and a provider SDK in the core.",
   "steps": [
    {"text": "Declare the port in the core's language: charge, refund, and the failures the business cares about. No provider vocabulary, no tokens, no HTTP status codes.",
     "code": r'''class Payments(Protocol):
    def charge(self, ref: str, amount: Money, token: str) -> ChargeId: ...
    def refund(self, charge_id: ChargeId, amount: Money) -> None: ...

class CardDeclined(DomainError): ...
class ProviderUnavailable(DomainError): ...'''},
    {"text": "Implement one adapter per provider, each translating its SDK's failures into the same two domain errors. The mapping table is the adapter's whole job.",
     "code": r'''class StripePayments:
    def charge(self, ref, amount, token):
        try:
            return ChargeId(self.sdk.charge(amount.minor, token, idempotency_key=ref))
        except self.sdk.CardError: raise CardDeclined() from None
        except self.sdk.APIConnectionError: raise ProviderUnavailable() from None'''},
    {"text": "Choose the adapter in the composition root, per market. The core has one code path and the branch lives in wiring, where a wrong choice is visible in one file.",
     "code": r'''def build_payments(market):
    return StripePayments(...) if market == "us" else AdyenPayments(...)'''},
   ],
   "final": "The second provider is an adapter plus a wiring line, and the refund path was written once because both providers speak the same two errors."},
  {"title": "Lay out a repository so the hexagon is visible",
   "problem": "The pattern is agreed on but the directory tree does not show it, so new code lands wherever the author was working. A layout that names the boundary makes the rule enforceable by eye.",
   "steps": [
    {"text": "Three top-level packages: the application, the adapters, and the composition root. The application has no imports outside itself, which is a property you can test.",
     "code": r'''src/
  application/          # the core: use cases, domain, ports
    orders/place_order.py
    orders/ports.py
  adapters/
    http/place_order.py
    postgres/orders.py
    kafka/publisher.py
  bootstrap/
    main.py             # the only file that knows both sides'''},
    {"text": "Put the ports next to the use case that needs them, not in a shared interfaces package. A port used by one use case is easier to keep small when it lives beside it.",
     "code": r'''# application/orders/ports.py
class Orders(Protocol): ...
class Payments(Protocol): ...
class Clock(Protocol): ...'''},
    {"text": "Keep the composition root explicit. One function, named build, that takes configuration and returns the wired use cases. Nothing else in the codebase constructs an adapter.",
     "code": r'''def build(config) -> dict[str, object]:
    orders = PostgresOrders(config.db) if config.db else InMemoryOrders()
    return {"place_order": PlaceOrder(orders, KafkaPublisher(config.broker), SystemClock())}'''},
   ],
   "final": "The tree reads as the pattern, the composition root is one file, and the import test has something specific to check: no module under application imports adapters or a framework."},
 ],
 "mistakes": [
  {"title": "Putting the ports in the wrong place",
   "wrong": "A shared interfaces package at the same level as the application and the adapters, imported by both, with an OrderRepository interface that mirrors the ORM's methods.",
   "right": "Ports declared inside the application, in its own vocabulary, with three methods because the use case needs three.",
   "why": "A port shared with the outside is an interface the driver shapes, which is the dependency the pattern was meant to invert. The tell is method names like execute, session or find_all that describe a database rather than a need. Catch it by reading the port aloud: if it sounds like SQL or HTTP, it is in the wrong place."},
  {"title": "A core that needs the framework to run",
   "wrong": "Use case classes annotated as services, with @Autowired or @Inject fields, so the application package imports the container and cannot be instantiated with a plain constructor in a test.",
   "right": "Plain constructors, dependencies passed in, and the framework's wiring confined to the composition root or the adapter module.",
   "why": "The moment the core imports the container, the tests need the container, and the isolation the pattern exists for is gone. It arrives one annotation at a time, always for a good local reason. Catch it with an import test that fails when any module under application imports a framework package."},
  {"title": "One port per table instead of one per need",
   "wrong": "A repository interface for every entity, with save, delete, find_by_id, find_all, find_by_status and a query method, generated from the schema.",
   "right": "Ports written for what the use cases need, which is usually one or two methods per use case, sometimes grouped, and never a query method.",
   "why": "A schema-shaped port makes the core depend on the shape of the database just as surely as a direct SQL call, and it is much harder to fake in a test. It also tends to grow a query method, which is the database leaking through. Catch it by counting: if a port has more methods than the use cases that use it, it is a table in disguise."},
  {"title": "Adapters that decide",
   "wrong": "A controller that validates credit limits, computes tax and decides whether to retry, because it was the shortest place to put it at the time.",
   "right": "The controller translates input into a command and the result into a response. Rules live in the use case, where every adapter gets them.",
   "why": "Logic in a driving adapter is invisible to the second adapter, so the batch job quietly behaves differently, and it cannot be tested without the HTTP layer. The pattern's promise of one behaviour per entry point breaks silently. Catch it by adding the second driving adapter: every rule that has to be copied is in the wrong place."},
  {"title": "Treating hexagonal as a folder structure",
   "wrong": "Directories named domain, application, infrastructure and interfaces, with infrastructure imported directly by the application because the interface felt like ceremony for one implementation.",
   "right": "The boundary is about imports, not folders. If the application imports the adapter, the folders are decoration.",
   "why": "The pattern's entire value is the direction of the dependency, and a tree that looks right with imports that point the wrong way is worse than no tree because it hides the problem. Catch it with the import test, and by deleting the adapter in a branch to see what fails to compile."},
 ],
 "interview": [
  {"q": "What problem does hexagonal architecture solve that a layered architecture does not?",
   "a": "Layered architecture puts the database at the bottom and points dependencies down, which makes storage and UI the foundation of the design. Hexagonal keeps the idea of a central application but removes the top and bottom: every external thing, database included, is an adapter behind a port the application declares. The practical difference is that the application can then be driven by a batch job or a test without either of them being a special case, and the storage can be swapped without the core noticing. The symmetry is the point, not the number of sides."},
  {"q": "What is the difference between a driving port and a driven port?",
   "a": "A driving port is the interface through which the outside invokes the application: an HTTP controller, a queue consumer or a test driver calls it. A driven port is the interface the application uses to reach the outside: a repository, a publisher, a clock. Both are declared by the core, both are implemented outside it, and the dependency points inward for both. The distinction matters for testing, because a driving port is what you fake to drive scenarios and a driven port is what you fake to isolate the core."},
  {"q": "Why does the hexagon have six sides?",
   "a": "It does not mean anything. Cockburn drew a hexagon because it has enough sides to place several ports around the application without implying an order, and because it is obviously not a box with a top and a bottom. Any number of sides would do. If a design discussion starts from the number, the discussion has drifted from the pattern, which is about symmetry and the direction of dependencies."},
  {"q": "How do you keep the core from depending on the framework in a Spring or Django codebase?",
   "a": "The core is a plain package with plain constructors and no framework imports, and the framework appears only in the adapter modules and the composition root. In Spring that means the beans are the adapters and the use cases are instantiated in configuration; in Django or FastAPI the view constructs or receives the use case and the application package imports nothing back. The rule needs a test, because it decays: an import check that fails the build when anything under application imports the framework is the only thing that holds it over a year."},
  {"q": "Where do transactions belong in this architecture?",
   "a": "In the driven adapter that owns the storage, or in a unit of work the composition root provides. The core expresses intent, which may be one use case call that touches two ports, and the adapter or the unit of work makes that atomic. What must not happen is a transaction object appearing in the use case signature, because that puts the database's concept of atomicity into the application's vocabulary. If a use case genuinely needs a boundary across two adapters, that is a design smell pointing at a missing aggregate or an outbox, not a reason to hand the use case a session."},
  {"q": "How many adapters should a port have before it is worth having?",
   "a": "Two, and one of them is a test double. A port with a single production implementation and no fake is ceremony, and the honest answer is to introduce the port when the second user arrives: a test that needs to run without the database, a second provider, a second entry point. The exception is a driven port you know will be faked heavily from the start, such as a clock or a payment provider, because those earn their interface on the first test. The mistake to avoid is a port per table, which is a schema with extra files."},
  {"q": "What is the difference between hexagonal and clean architecture?",
   "a": "Hexagonal is about the boundary: the application is central and every technology is an adapter, with the core declaring the ports. Clean architecture keeps that boundary and adds a rule for the inside, with entities and use cases as distinct circles and interface adapters between them and the frameworks. In practice they converge, because the dependency rule is what makes both work. The distinction worth stating is that hexagonal answers where the outside goes, and clean answers how the inside is divided."},
  {"q": "How do you test the adapters themselves?",
   "a": "Each adapter has a small test against its real dependency, and those are the only tests that need containers. A repository adapter gets an integration test against a real Postgres, including the error mapping, because the fake cannot prove that. A controller gets a test that asserts the translation: request shape to command, result to status code. A port with two implementations, production and fake, gets a shared contract test run against both, so the fake cannot drift from the real one."},
  {"q": "When would you not use this architecture?",
   "a": "On a short-lived service with one entry point and one datastore, where the boundary buys nothing and the extra interfaces cost a file each. Also inside a CRUD admin tool, where the framework's scaffolding is the whole application. The pattern pays when there are two or more ways in, when the rules are the valuable part and need fast tests, or when an external dependency is expected to change. Applying it everywhere produces a codebase where every entity has a port and no one can find the logic."},
  {"q": "How do you handle a use case that needs to call two adapters atomically, like writing to a database and publishing an event?",
   "a": "Not with a distributed transaction in the core. The usual answer is the outbox pattern: the adapter writes the domain change and the event to the same database in one local transaction, and a separate process publishes from the outbox. The core declares one port, something like an event store, and the adapter does both writes. The use case stays unaware of the mechanism. The wrong answer is a port with begin, commit and rollback on it, which hands the transaction to the application and loses the atomicity guarantee as soon as the publisher is a broker."},
 ],
 "practice": [
  {"task": "Take one use case in a service you own and add a second driving adapter for it: a CLI command or a batch job that builds the same command object and calls the same port.",
   "good": "The core diff is empty. If the second adapter needed a rule copied, that rule was in the first adapter and you have found a real bug: the batch path would have behaved differently."},
  {"task": "Write an import test for the application package that fails if any module under it imports a framework, a driver or an adapter package.",
   "good": "The test passes on a fresh clone and names the offending module when it fails. Run it once with a deliberate import to see the message, because a guard no one has seen fail is a guard no one trusts."},
  {"task": "Replace one driven port's real adapter with an in-memory fake in a test, and add a contract test that runs the same assertions against both.",
   "good": "The fake raises the same domain errors as the real adapter, and the contract test would catch a fake that returns None instead of raising. The rule tests should now run in milliseconds."},
 ],
 "next": [
  ["Clean Architecture", "#/skill/clean-architecture"],
  ["Domain-Driven Design", "#/skill/domain-driven-design"],
  ["Dependency Injection", "#/skill/dependency-injection"],
  ["Testing Strategy", "#/skill/testing-strategy"],
 ],
}

COMPANY = [
  {"title": "How Cockburn arrived at the pattern",
   "context": "Alistair Cockburn described ports and adapters in 2005 after years of watching the same failure: an application whose logic could only run inside its UI, and later could only run inside its database session, so nobody could test the business rules without the whole stack. He wanted a way to talk about the application as the thing that matters and everything else as replaceable.",
   "flow": [
    {"step": "Name the problem as a shape: the application needs to be usable by a person, a program, a test and a batch job, and developed in isolation from its runtime devices and databases.",
     "code": r'''# Cockburn's framing, in one line:
# the inside knows nothing of the outside; the outside is where technology lives'''},
    {"step": "Draw the application as a shape with no top and no bottom, so that neither the UI nor the database gets to be the foundation.",
     "code": r'''# not this          this
# ui                http  batch  cli  test
#  |                  \    |    /   /
# service             [ application ]
#  |                  /    |    \   \
# repository     postgres kafka clock fake'''},
    {"step": "Insist that the pattern does not require a domain model, a framework or a particular number of internal layers, because the value is the boundary and the direction of dependencies.",
     "code": r'''# the acceptance question, whatever the internals look like:
# can the use case run with every driven port faked and no framework started?'''},
   ],
   "failures": [
    {"what": "The pattern got flattened into a folder convention, with domain, application and infrastructure directories whose imports still point at the database.",
     "why": "Directories are easy to copy and the dependency direction is not visible in a tree, so teams reproduced the look and skipped the rule.",
     "fix": "Test the property instead of drawing it: an import check that fails when the application package imports an adapter or a framework."},
    {"what": "Teams added a port for every entity and a repository per table, which produced more interfaces than use cases and hid the logic.",
     "why": "The port became a schema artefact generated alongside the ORM rather than a statement of what a use case needs.",
     "fix": "Declare ports beside the use case that needs them, in domain words, and delete any port with more methods than its callers."},
   ],
   "question": "If the pattern has no required internal structure, what exactly is it that a reviewer should check?"},
  {"title": "Ports and adapters in a payments platform",
   "context": "A payments platform has to support several acquiring banks, each with its own SDK, error codes and settlement file format. The business rules are the same for all of them, and the failure that keeps happening is a rule implemented once per provider, drifting.",
   "flow": [
    {"step": "Declare the port in the platform's language: authorize, capture, refund, and the failures the business reacts to, with no provider vocabulary.",
     "code": r'''class Acquirer(Protocol):
    def authorize(self, ref: str, amount: Money, card: CardToken) -> AuthId: ...
    def capture(self, auth: AuthId, amount: Money) -> CaptureId: ...
    def refund(self, capture: CaptureId, amount: Money) -> None: ...

class Declined(DomainError): ...
class AcquirerDown(DomainError): ...'''},
    {"step": "Write one adapter per bank, whose only job is translation: its SDK in, the two domain errors out, and a table of its error codes in between.",
     "code": r'''PROVIDER_A_CODES = {"51": Declined, "91": AcquirerDown, "05": Declined}

class ProviderA:
    def authorize(self, ref, amount, card):
        r = self.sdk.auth(amount.minor, card.token, ref)
        if r.code != "00": raise PROVIDER_A_CODES.get(r.code, AcquirerDown)()
        return AuthId(r.auth_id)'''},
    {"step": "Route by market in the composition root, so a wrong acquirer is one line in one file and the core has a single path.",
     "code": r'''def acquirer_for(market, config):
    return {"us": ProviderA, "eu": ProviderB, "in": ProviderC}[market](config)'''},
   ],
   "failures": [
    {"what": "Retry and decline handling lived in the HTTP controller, so the settlement batch retried differently and double-captured a set of payments.",
     "why": "The rule was written where the first integration needed it, and the second entry point had no way to see it.",
     "fix": "Move the retry policy into the use case or a driven port the use case calls, and add a contract test that runs the same scenarios through both driving adapters."},
    {"what": "The provider's error codes leaked into the domain as an enum, so adding a bank meant editing the domain and every switch statement.",
     "why": "The adapter's mapping table was placed in the core because it was easier than converting at the edge.",
     "fix": "Keep one provider-to-domain mapping per adapter and let the core see only the domain errors; a new bank then touches one new file."},
   ],
   "question": "Where should the retry policy for a flaky acquirer live, and how do you prove both entry points behave the same?"},
]

PROJECTS = [
  {"title": "Port a service's storage behind a driven port",
   "brief": "Take one repository that is called directly from services and put a port in front of it, with the real adapter and an in-memory fake, without changing any behaviour.",
   "time": "One day",
   "stack": "Python or Java, pytest or JUnit, the project's existing database",
   "steps": [
    {"text": "Declare the port beside the use cases that need it, with only the methods those use cases call.",
     "code": r'''class Orders(Protocol):
    def save(self, order: Order) -> None: ...
    def by_id(self, order_id: str) -> Order: ...'''},
    {"text": "Move the existing database code into an adapter that implements the port and translates driver errors into domain errors.",
     "code": r'''class PostgresOrders:
    def by_id(self, order_id):
        row = self.db.one("select * from orders where id=%s", order_id)
        if row is None: raise OrderNotFound(order_id)
        return Order.from_row(row)'''},
    {"text": "Write the in-memory fake, then a contract test class that both adapters run.",
     "code": r'''class OrdersContract:
    def test_missing_raises(self):
        with pytest.raises(OrderNotFound): self.orders.by_id("nope")'''},
    {"text": "Switch the use cases to the port and delete the direct database imports, then check the rule tests no longer need a database.",
     "code": r'''# before: from db import session
# after:  def __init__(self, orders: Orders): self.orders = orders'''},
   ],
   "done": ["The application package imports no database module", "Rule tests run without a database", "The same contract test passes for both adapters"],
   "learn": "The port only earns its keep when the fake exists and the contract test keeps it honest. Without that, it is an interface with one implementation."},
  {"title": "Add a second driving adapter",
   "brief": "Expose one existing use case through a CLI or a scheduled job that builds the same command object as the HTTP endpoint, and prove the behaviour is identical.",
   "time": "Half a day",
   "stack": "Any language, the service's existing use case",
   "steps": [
    {"text": "Extract the command object from the controller, so both entry points build the same thing.",
     "code": r'''@dataclass(frozen=True)
class PlaceOrderCommand:
    customer_id: str
    lines: list[Line]'''},
    {"text": "Write the second adapter as pure translation: parse, build, call, report. No rules.",
     "code": r'''def main(argv):
    cmd = PlaceOrderCommand(argv.customer, [Line(*l.split(":")) for l in argv.line])
    print(build_use_case().execute(cmd))'''},
    {"text": "Write a scenario test that runs the same inputs through both adapters and compares the outcomes and the errors.",
     "code": r'''@pytest.mark.parametrize("drive", [drive_http, drive_cli])
def test_declined_card_behaves_the_same(drive):
    assert drive(bad_card()) == "declined"'''},
   ],
   "done": ["No rule was copied into the second adapter", "Both adapters produce the same result and the same error for the same input", "The core diff for the change is empty"],
   "learn": "The second adapter is the cheapest audit of whether the boundary is real. Every rule you have to copy is a rule that was in the wrong place."},
  {"title": "Build an import guard and a composition root",
   "brief": "Add the two pieces that keep a hexagonal codebase honest over time: one place that wires everything, and a test that fails when the dependency rule breaks.",
   "time": "Half a day",
   "stack": "Python with ast, or ArchUnit on the JVM",
   "steps": [
    {"text": "Write the composition root as a single build function that takes configuration and returns wired use cases.",
     "code": r'''def build(config):
    orders = PostgresOrders(config.db)
    return PlaceOrder(orders, KafkaPublisher(config.broker), SystemClock())'''},
    {"text": "Write an import test that walks the application package's AST and fails on any import of a framework, a driver or an adapter.",
     "code": r'''FORBIDDEN = ("fastapi", "sqlalchemy", "kafka", "adapters")
def test_application_imports_nothing_outward():
    for path in Path("src/application").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                for a in node.names:
                    assert not a.name.startswith(FORBIDDEN), f"{path} imports {a.name}"'''},
    {"text": "Run it once against a deliberate violation to see the failure message, then wire it into CI next to the unit tests.",
     "code": r'''# CI: pytest tests/architecture -q   # fast, no services needed'''},
   ],
   "done": ["A deliberate framework import in the core fails the build with a clear message", "No adapter is constructed anywhere except the composition root", "The guard runs in CI on every pull request"],
   "learn": "The boundary is a property, and properties decay unless something checks them. One small test is worth more than a page of conventions in a wiki."},
 ]


INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "practical", "practical", "system design", "system design", "debugging", "debugging", "system design"]

DIAGRAMS = {"concept": {
  "Ports and adapters: inside and outside": {
   "svg": chain([
    {"t": "Driving adapters", "s": "HTTP controller, batch job, CLI, test driver", "f": "A rule written here is invisible to the other entry points"},
    {"t": "Driving ports", "s": "Use case interfaces the core exposes", "f": "A port shaped like a request instead of a need"},
    {"t": "Application core", "s": "Use cases and domain rules, no framework imports", "f": "The core starts needing the container to run"},
    {"t": "Driven ports", "s": "Orders, Payments, Clock, declared in domain words", "f": "A port per table with a query method on it"},
    {"t": "Driven adapters", "s": "Postgres, Kafka, provider SDKs, in-memory fakes", "f": "Driver errors escaping to the core unmapped"},
   ]),
   "caption": "The application sits in the middle and every technology is an adapter. The arrows point inward: the core declares the ports, and the outside implements them.",
   "steps": steps(
    ("Start at an entry point", "A caller arrives as a request, a batch row or a test", "The driving adapter", "It contains a rule, so the second entry point behaves differently"),
    ("Translate", "The adapter builds a command in the core's language", "A command object", "It passes a request object straight into the use case"),
    ("Cross the driving port", "The use case interface the core publishes", "A call into the core", "The port mirrors HTTP verbs or status codes"),
    ("Run the core", "Rules execute with no framework and no IO", "A decision or a new state", "The rule needs a session or a container to run"),
    ("Reach outward", "The core asks a driven port for what it needs", "A port call in domain words", "The port exposes SQL or a query builder"),
    ("Effect", "A driven adapter performs the real work", "A row, an event, a charge", "A driver exception escapes without being mapped"),
   ),
  },
  "Testing: the reason for the shape": {
   "svg": chain([
    {"t": "Rule tests", "s": "Core driven by fakes, milliseconds", "f": "Fakes that drift from the real adapters"},
    {"t": "Contract tests", "s": "The same assertions run against fake and real", "f": "Only the fake is tested, so the port is unproven"},
    {"t": "Adapter tests", "s": "One per adapter, against the real dependency", "f": "A repository tested only through mocks"},
    {"t": "Scenario tests", "s": "The same inputs through every driving adapter", "f": "Only the HTTP path is covered"},
    {"t": "Import guard", "s": "A test that fails when the core imports outward", "f": "The boundary decays with no signal"},
   ]),
   "caption": "The test suite mirrors the design: many fast rule tests on fakes, few contract and adapter tests on real dependencies, and one guard that keeps the dependency direction intact.",
   "steps": steps(
    ("Fake the driven side", "Every outbound port gets an in-memory implementation", "An in-memory adapter", "The fake returns None where the real one raises"),
    ("Prove the fake", "The same assertions run against fake and real", "A shared contract test", "The contract only exists for the fake"),
    ("Drive scenarios", "The same command through HTTP, CLI and batch", "A parametrised scenario test", "Only the newest adapter is exercised"),
    ("Test the mapping", "Each adapter against its real dependency", "An integration test per adapter", "Adapters are mocked, so their mapping is untested"),
    ("Guard the rule", "An import check over the core package", "A failing build on violation", "Nothing checks it and the imports drift inward-out"),
   ),
  },
 }}
VIDEOS = {
  "Ports and adapters: inside and outside": {"id": "bDWApqAUjEI", "title": "Hexagonal Architecture, Ports and Adapters explained", "channel": "Alex Hyett", "length": "8:16", "views": "209,684", "why": "The clearest short explanation of the two adapter directions, with a diagram that matches how the pattern is usually drawn in a codebase."},
  "The hexagon is not six sides: why the shape": {"id": "92eWCQrcsvQ", "title": "Hexagonal Architecture: What, Why and How", "channel": "Marco Lenzo", "length": "11:24", "views": "20,194", "why": "Spends its time on why the shape is symmetric and what that buys, rather than on folder names, which is the part most tutorials skip."},
  "Ports: the interface the application declares": {"id": "KEuaRdBJGTY", "title": "Hexagonal Architecture explained with Java examples", "channel": "HappyCoders", "length": "35:31", "views": "14,687", "why": "Long and concrete on writing the ports, including the mistake of letting the port take on the driver's vocabulary."},
  "Driving and driven adapters: two different directions": {"id": "AAh7pQ9Il4c", "title": "Hexagonal Architecture in 10 minutes", "channel": "codippa", "length": "10:43", "views": "2,744", "why": "A small channel, but it separates primary and secondary adapters more explicitly than the larger videos do, which is the distinction people mix up."},
  "Cockburn's own account, and what he insists on": {"id": "ChUlRa0xsWo", "title": "Alistair Cockburn on Hexagonal Architecture", "channel": "iSAQB", "length": "44:41", "views": "4,062", "why": "The pattern's author correcting what people made of it. Worth it for the parts he says are not required, which are the parts argued about most."},
  "Testing: the reason for the shape": {"id": "k0ykTxw7s0Y", "title": "Hexagonal Architecture and testing", "channel": "Tech Excellence", "length": "56:16", "views": "33,709", "why": "A long session built around the test suite rather than the diagram, which is the argument that actually convinces a team."},
  "Hexagonal in a framework-heavy stack": {"id": "zZDbw_lKBT0", "title": "Hexagonal Architecture in a Spring application", "channel": "Developer Summit", "length": "56:11", "views": "1,928", "why": "Only a small channel covers the framework-specific wiring question, and this one shows where the composition root lives in a Spring codebase."},
  "Hexagonal against clean and layered": {"id": "Ef5YLERLU7Y", "title": "Clean Architecture vs Hexagonal Architecture", "channel": "Nexus Dots", "length": "8:40", "views": "2,337", "why": "A short direct comparison of the three names that get used interchangeably. Small channel, but the comparison is the point of the video."},
 }
