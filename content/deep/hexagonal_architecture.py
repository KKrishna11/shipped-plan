# -*- coding: utf-8 -*-
"""Deep page: Hexagonal architecture."""

PAGE = {
    'title': 'Hexagonal Architecture',
    'standfirst': 'Hexagonal architecture, or ports and adapters, puts the application in the middle and treats everything it talks to as an outside. A database, a web request, a message queue and a test are all equally external. That symmetry is the whole idea, and it is what makes the pattern easier to apply than the diagrams suggest.',
    'what': {
     'plain': 'The application core contains the use cases. Around it are ports: interfaces the core declares for what it needs, and interfaces the core exposes for what can drive it. Adapters implement those ports: an HTTP controller drives the application, a Postgres repository is driven by it, and so is a queue consumer or a test double. Nothing in the core imports a framework, a driver or a client. The name comes from a drawing where the application is a hexagon with several sides, because the original point was that there is no top and no bottom: the UI is not above the database, they are both outside.',
     'picture': 'A service needs to be callable from an HTTP request and from a nightly batch, and it needs to store data in Postgres in production and in memory in tests. With layers, the HTTP path and the batch path become two code paths that drift. With ports and adapters, there is one use case and two driving adapters, and the storage is a driven adapter swapped by configuration. The test that proves it is a test that calls the same use case from a fake adapter in microseconds.',
     'aside': 'The mental model: the hexagon is a symmetry claim, not a shape. Every way in and every way out is an adapter, and the core cannot tell which one is being used. If your core can tell, the pattern is not applied, whatever the drawing says.',
    },
    'why': {
     'problem': "An application that talks to the world through whatever was available first ends up with its logic in the framework's controllers and its rules in the database. Then the second entry point, a batch job or a CLI, becomes a copy of the controller, and the test needs a database because the rules can only run inside one. Ports and adapters answer a specific question: what would this application look like if every external thing were a detail, including the one it was built around?",
     'before': "The layered application put the database at the bottom and the UI at the top, and dependencies pointed down, which made the database the foundation of the design. Cockburn's objection was that this privileged the database and the UI over the application, and that neither deserves it. The hexagonal drawing removes the top and bottom and makes every side equal, which is a small change in the picture and a large change in what a codebase can do.",
     'aside': 'In an interview, the question is about symmetry and about testing. Anyone can say ports and adapters. The person who can explain why the test adapter is not a special case, and why a batch job and an HTTP request should be the same shape to the core, has used it.',
    },
    'concepts': [
     {
      'name': 'Ports and adapters: inside and outside',
      'body': 'A port is a boundary the application declares, and an adapter is a thing outside that implements it. The application states what it needs from the world, a repository, a clock, a payment gateway, a message publisher, and what the world may ask of it, the use cases. The framework, the database and the queue then plug in from outside, and nothing in the middle imports them. That single rule is what the shape buys: the domain code can be read, tested and reasoned about without knowing whether it runs behind HTTP, a CLI or a consumer loop. The worked contrast that makes it concrete: a checkout use case that calls `orders.save(order)` depends on a port with two methods, while the same code calling `psycopg.connect(...).cursor().execute(...)` depends on a driver, a schema and a transaction model all at once. Both work; only the first can be tested without a database, and only the first survives a change of storage.',
      'code': '''from dataclasses import dataclass
from datetime import datetime

# the domain: no framework, no database, no HTTP. this is the inside.
@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int

@dataclass(frozen=True)
class Order:
    id: str
    placed_at: datetime
    lines: list[Line]

@dataclass(frozen=True)
class PlaceOrderCommand:
    order_id: str
    lines: list[Line]

from typing import Protocol

class Orders(Protocol):
    def save(self, order: Order) -> None:
        raise NotImplementedError
    def by_id(self, order_id: str) -> "Order | None":
        raise NotImplementedError

class Clock(Protocol):
    def now(self) -> datetime:
        raise NotImplementedError

class PlaceOrder:
    def __init__(self, orders: Orders, clock: Clock) -> None:
        self.orders = orders
        self.clock = clock

    def execute(self, cmd: PlaceOrderCommand) -> str:
        order = Order(id=cmd.order_id, placed_at=self.clock.now(), lines=cmd.lines)
        self.orders.save(order)
        return order.id

# an adapter, outside: the only file that knows about the database
class PostgresOrders:
    def __init__(self, pool) -> None:
        self.pool = pool

    def save(self, order: Order) -> None:
        with self.pool.connection() as conn:
            conn.execute("insert into orders (id, placed_at) values (%s, %s)",
                         (order.id, order.placed_at))

    def by_id(self, order_id: str) -> "Order | None":
        with self.pool.connection() as conn:
            row = conn.execute("select id, placed_at from orders where id = %s",
                               (order_id,)).fetchone()
        return Order(id=row[0], placed_at=row[1], lines=[]) if row else None

# a second adapter for the same port: the application cannot tell them apart
class InMemoryOrders:
    def __init__(self) -> None:
        self.rows: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self.rows[order.id] = order

    def by_id(self, order_id: str) -> "Order | None":
        return self.rows.get(order_id)

class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 3, 1, 12, 0, 0)

if __name__ == "__main__":
    use_case = PlaceOrder(orders=InMemoryOrders(), clock=FixedClock())
    order_id = use_case.execute(PlaceOrderCommand(order_id="o-1", lines=[Line("SKU-1", 2)]))
    print(order_id)          # o-1
''',
      'lang': 'python',
     },
     {
      'name': 'The hexagon is not six sides: why the shape exists',
      'body': 'The hexagon in the name is a drawing convenience: a shape with room to put several ports on every side, so nobody reads the diagram as a pipeline with a top and a bottom. What the shape encodes is that there is no "up" towards the UI and no "down" towards the database, because both are outside and both plug in the same way. That matters more than it sounds. A layered diagram implies that the UI may talk to the service layer and the service layer to the repository, which is a hierarchy the code then reproduces, and the database ends up in a special position that everything knows about. In the hexagonal drawing, the database is an adapter like the HTTP handler is an adapter, and the application is a closed region that they both point at. Once you have drawn it that way, the dependency rule becomes obvious: arrows point inwards, and anything pointing outwards is a leak.',
      'code': '''# the dependency rule, as a check rather than as a drawing
#   domain/            no imports outside the standard library
#   application/       imports domain and its own ports; never a driver
#   adapters/          imports application, and the driver it adapts
#
# a script that fails the build when an arrow points outwards
import ast
import pathlib
import sys

BANNED_IN_DOMAIN = {"psycopg", "fastapi", "flask", "sqlalchemy", "redis", "requests", "boto3"}

def imports_of(path: pathlib.Path) -> set:
    tree = ast.parse(path.read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names

def check(root: str = "src/domain") -> int:
    bad = []
    for path in pathlib.Path(root).rglob("*.py"):
        for name in imports_of(path) & BANNED_IN_DOMAIN:
            bad.append("%s imports %s" % (path, name))
    for line in bad:
        print(line)
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(check())''',
      'lang': 'python',
     },
     {
      'name': 'Ports: the interface the application declares',
      'body': 'A port belongs to the application, not to the thing that implements it, and the distinction is practical: the interface is written in the domain\'s language, with the domain\'s types, and only then does an adapter translate it into SQL, HTTP or protobuf. So a repository port takes an `Order` and returns an `Order`, not a row, not a cursor and not a page object. Two rules keep ports honest. Keep them narrow: a port with fourteen methods is usually three ports, and the one that is only used by a test is a sign the design is following the database rather than the use case. And return domain types: a port that returns `dict` moves the mapping problem into every caller, which is exactly the coupling the port was meant to remove. The port is also where the transaction boundary is expressed, whether that is an explicit unit of work or a context manager, because "save these two things together" is a promise the application needs and the adapter has to keep.',
      'code': '''from dataclasses import dataclass
from datetime import datetime

# the domain: no framework, no database, no HTTP. this is the inside.
@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int

@dataclass(frozen=True)
class Order:
    id: str
    placed_at: datetime
    lines: list[Line]

@dataclass(frozen=True)
class PlaceOrderCommand:
    order_id: str
    lines: list[Line]

from typing import Iterator, Protocol

@dataclass(frozen=True)
class Reservation:
    id: str
    sku: str
    quantity: int

class OrderNotFound(Exception):
    pass

class OrderRepo(Protocol):
    def add(self, order: Order) -> None:
        raise NotImplementedError
    def get(self, order_id: str) -> Order:
        raise NotImplementedError          # raises OrderNotFound
    def find_open_for_customer(self, customer_id: str) -> Iterator[Order]:
        raise NotImplementedError

class UnitOfWork(Protocol):
    # the transaction boundary is part of the port, not an accident of the driver
    def __enter__(self) -> "UnitOfWork":
        raise NotImplementedError
    def __exit__(self, *exc) -> bool:
        raise NotImplementedError
    def commit(self) -> None:
        raise NotImplementedError

class Inventory(Protocol):
    def reserve(self, sku: str, qty: int) -> Reservation:
        raise NotImplementedError
    def release(self, reservation: Reservation) -> None:
        raise NotImplementedError

# an adapter that satisfies OrderRepo, so the port is demonstrably implementable
class InMemoryOrders:
    def __init__(self) -> None:
        self.rows: dict[str, Order] = {}

    def add(self, order: Order) -> None:
        self.rows[order.id] = order

    def get(self, order_id: str) -> Order:
        try:
            return self.rows[order_id]
        except KeyError:
            raise OrderNotFound(order_id) from None

    def find_open_for_customer(self, customer_id: str) -> Iterator[Order]:
        return iter([o for o in self.rows.values() if o.id.startswith(customer_id)])

# the anti-pattern the rule prevents: a port that leaks the database
class BadRepo(Protocol):
    def execute(self, sql: str, params: tuple) -> list:
        raise NotImplementedError   # callers now know SQL
    def cursor(self) -> object:
        raise NotImplementedError   # callers now know psycopg
''',
      'lang': 'python',
     },
     {
      'name': 'Driving and driven adapters: two different directions',
      'body': "An adapter is either driving the application or driven by it, and the two have different shapes. A driving adapter is an entry point: an HTTP handler, a CLI command, a queue consumer, a scheduled job. It translates the outside request into a command or a query, calls a use case, and translates the result back into a status code, an exit code or an acknowledgement. A driven adapter is an implementation: the Postgres repository, the Stripe client, the S3 uploader. It is called by the application and translates the port's domain types into whatever the outside world wants. The confusion is always in the same direction: an HTTP handler that talks to the database directly, or a repository that knows about HTTP status codes. Two habits keep them apart: a driving adapter never contains a business rule, and a driven adapter never decides anything, it only translates and executes. When you find a decision in an adapter, it belongs in the use case, and moving it is usually a small change that removes a class of bug.",
      'code': '''# driving adapter: translate the request, call the use case, translate the result
from fastapi import APIRouter, HTTPException

router = APIRouter()

@router.post("/orders", status_code=201)
async def place_order(body: PlaceOrderBody, use_case=Depends(place_order_use_case)):
    try:
        order_id = use_case.execute(PlaceOrderCommand(order_id=body.id, lines=body.lines))
    except OutOfStock as exc:
        raise HTTPException(status_code=409, detail={"error": "out_of_stock", "skus": exc.skus})
    return {"id": order_id}

# driven adapter: implement the port, translate, execute, decide nothing
class StripePayments:
    def __init__(self, client, currency: str) -> None:
        self.client = client
        self.currency = currency

    def charge(self, payment: "Payment") -> "ChargeResult":
        intent = self.client.payment_intents.create(
            amount=payment.amount_minor, currency=self.currency,
            idempotency_key=payment.id,          # the domain's id, not a new one
        )
        return ChargeResult(reference=intent.id, ok=intent.status == "succeeded")''',
      'lang': 'python',
     },
     {
      'name': "Cockburn's own account, and what he insists on",
      'body': "Alistair Cockburn's description is deliberately small, and two of his points are the ones people drop. First, the purpose is to let an application be driven equally by users, programs, tests and batch scripts, and to be developed and tested in isolation from its runtime devices and databases. That is why testing is not a benefit of the pattern but the reason for it: if the shape does not make a use case testable without a database, the shape has not been achieved. Second, the pattern is about the inside being unaware of the outside, not about a particular folder layout, a dependency injection framework or the number of layers. He also names the cost, which the summaries skip: more indirection, more interfaces, and a mapping layer that has to be written and maintained. His own framing is that it is for applications with a meaningful domain and several ways in or out, which is a narrower set than the places the pattern gets applied.",
      'code': '''from dataclasses import dataclass
from datetime import datetime

# the domain: no framework, no database, no HTTP. this is the inside.
@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int

@dataclass(frozen=True)
class Order:
    id: str
    placed_at: datetime
    lines: list[Line]

@dataclass(frozen=True)
class PlaceOrderCommand:
    order_id: str
    lines: list[Line]

from typing import Protocol

class Orders(Protocol):
    def save(self, order: Order) -> None:
        raise NotImplementedError
    def by_id(self, order_id: str) -> "Order | None":
        raise NotImplementedError

class Clock(Protocol):
    def now(self) -> datetime:
        raise NotImplementedError

class PlaceOrder:
    def __init__(self, orders: Orders, clock: Clock) -> None:
        self.orders = orders
        self.clock = clock

    def execute(self, cmd: PlaceOrderCommand) -> str:
        order = Order(id=cmd.order_id, placed_at=self.clock.now(), lines=cmd.lines)
        self.orders.save(order)
        return order.id

class InMemoryOrders:
    def __init__(self) -> None:
        self.rows: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self.rows[order.id] = order

    def by_id(self, order_id: str) -> "Order | None":
        return self.rows.get(order_id)

class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 3, 1, 12, 0, 0)

# the test that shows whether the shape was actually achieved: no database, no HTTP
def test_place_order_without_infrastructure() -> None:
    orders, clock = InMemoryOrders(), FixedClock()
    use_case = PlaceOrder(orders=orders, clock=clock)

    order_id = use_case.execute(
        PlaceOrderCommand(order_id="o-1", lines=[Line("SKU-1", 2)])
    )

    saved = orders.by_id(order_id)
    assert saved is not None
    assert saved.placed_at == datetime(2026, 3, 1, 12, 0, 0)   # the clock is a port too
    assert saved.lines == [Line("SKU-1", 2)]

# if this test needs a container, a schema or a running server, the ports are in
# the wrong place - and that is the check Cockburn's description is asking for.
if __name__ == "__main__":
    test_place_order_without_infrastructure()
    print("passed without infrastructure")
''',
      'lang': 'python',
     },
     {
      'name': 'Testing: the reason for the shape',
      'body': 'The pattern pays for itself in tests, and the tests have a shape of their own. Use cases are tested with in-memory adapters and a fixed clock, which makes them fast, deterministic and readable: no container, no schema, no network. Adapters are tested against the real thing, with a real Postgres in a container and a contract test that every implementation of the port must pass, so the fake and the real one cannot drift. Driving adapters get a thin test of their own, which asserts the translation: a 409 for out of stock, a 201 for success, the error body the client expects. What this buys is a test suite where a failure points at one layer. What it costs is discipline: a fake that behaves differently from the real adapter is worse than no fake, which is why the contract test is the piece that keeps the whole arrangement honest.',
      'code': '''from dataclasses import dataclass
from datetime import datetime

# the domain: no framework, no database, no HTTP. this is the inside.
@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int

@dataclass(frozen=True)
class Order:
    id: str
    placed_at: datetime
    lines: list[Line]

@dataclass(frozen=True)
class PlaceOrderCommand:
    order_id: str
    lines: list[Line]

from typing import Protocol, Iterator

class OrderRepo(Protocol):
    def save(self, order: Order) -> None:
        raise NotImplementedError
    def by_id(self, order_id: str) -> "Order | None":
        raise NotImplementedError

# one implementation that needs nothing, one that needs a pool. both are real
# adapters; the contract below is what stops them drifting.
class InMemoryOrders:
    def __init__(self) -> None:
        self.rows: dict[str, Order] = {}

    def save(self, order: Order) -> None:
        self.rows[order.id] = order

    def by_id(self, order_id: str) -> "Order | None":
        return self.rows.get(order_id)

class PostgresOrders:
    def __init__(self, pool) -> None:
        self.pool = pool

    def save(self, order: Order) -> None:
        with self.pool.connection() as conn:
            conn.execute("insert into orders (id, placed_at) values (%s, %s)",
                         (order.id, order.placed_at))

    def by_id(self, order_id: str) -> "Order | None":
        with self.pool.connection() as conn:
            row = conn.execute("select id, placed_at from orders where id = %s",
                               (order_id,)).fetchone()
        return Order(id=row[0], placed_at=row[1], lines=[]) if row else None

# one contract, run against every implementation of the port
class OrderRepoContract:
    def make_repo(self) -> OrderRepo:
        raise NotImplementedError

    def test_round_trip(self) -> None:
        repo = self.make_repo()
        order = Order(id="o-1", placed_at=datetime(2026, 3, 1), lines=[])
        repo.save(order)
        assert repo.by_id("o-1").id == "o-1"

    def test_missing_returns_none(self) -> None:
        assert self.make_repo().by_id("nope") is None

class TestInMemory(OrderRepoContract):
    def make_repo(self) -> OrderRepo:
        return InMemoryOrders()

class TestPostgres(OrderRepoContract):
    def make_repo(self) -> OrderRepo:
        # a fixture that starts a container and hands over a real pool
        return PostgresOrders(pool=test_pool)

# the fake and the real adapter cannot drift, because the same contract runs on
# both. a fake that behaves differently is worse than no fake at all.
if __name__ == "__main__":
    TestInMemory().test_round_trip()
    TestInMemory().test_missing_returns_none()
    print("in-memory adapter satisfies the contract")
''',
      'lang': 'python',
     },
     {
      'name': 'Hexagonal in a framework-heavy stack',
      'body': "The pattern survives contact with a framework if the framework is treated as a driving adapter and nothing more. Concretely: the HTTP handler is a thin translation layer, the ORM models are not the domain entities, and the framework's session or unit of work is wrapped in a port so the use case never imports it. That last point is where most attempts fail, because ORM entities are convenient and the domain model quietly becomes the table. Two pragmatic compromises are worth naming. If the application is genuinely CRUD with no rules, skip the domain layer and let the framework do the work, because a hexagon around a table with no behaviour is indirection with no payoff. And if the team is small and the domain is simple, one module per use case with explicit ports for the two or three real dependencies is enough; the full folder structure can come when the second adapter appears.",
      'code': '''# the wrapper that keeps the framework out of the application
from contextlib import contextmanager

class SqlAlchemyUnitOfWork:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory
        self.session = None

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        self.session = self.session_factory()
        self.orders = SqlAlchemyOrders(self.session)      # an adapter over the session
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is not None:
            self.session.rollback()
        self.session.close()
        return False

    def commit(self) -> None:
        self.session.commit()

# the use case sees only the port
class CancelOrder:
    def __init__(self, uow_factory) -> None:
        self.uow_factory = uow_factory

    def execute(self, order_id: str) -> None:
        with self.uow_factory() as uow:
            order = uow.orders.get(order_id)
            order.cancel()
            uow.orders.save(order)
            uow.commit()

# the framework appears in exactly one file per adapter, and nowhere in application/''',
      'lang': 'python',
     },
     {
      'name': 'Hexagonal against clean and layered',
      'body': 'The three names describe overlapping ideas and the differences are about vocabulary more than about physics. Layered is the default: presentation, business, data, each depending on the one below, with the database at the bottom and therefore in a special position. Hexagonal says there is no bottom: the application is a closed region, and everything else is an adapter on the outside, so the database is no more privileged than the HTTP handler. Clean architecture keeps the same dependency rule and adds named layers, entities, use cases, interface adapters, frameworks, with more ceremony and a stronger opinion about where the boundary sits. In practice, a codebase that follows any of the three has the same two properties: the domain does not import the framework, and the dependencies point inwards. The useful interview answer names those two properties and then says which vocabulary the team uses, rather than arguing about the diagram.',
      'code': '''# the same code, described in each vocabulary, is the same two rules
#
# layered:      presentation -> business -> data -> database
#               (the database is at the bottom, and everything knows it)
#
# hexagonal:    [ http adapter ] [ cli adapter ]  ->  application  ->  [ repo adapter ]
#               (nothing is at the bottom; adapters point inwards)
#
# clean:        frameworks -> interface adapters -> use cases -> entities
#               (the same rule, with more layers named)
#
# the two properties that decide whether any of them is real:
#   1. no import from domain/ or application/ into a framework or driver
#   2. a use case can be executed in a test with in-memory adapters and no server
#
# what differs is vocabulary and the number of folders. arguing about which diagram
# is correct is less useful than checking those two properties in CI.''',
      'lang': 'text',
     },
     {
      'name': 'Multiple adapters per port: the payoff nobody plans for',
      'body': 'The reason to declare a port rather than call a class is that a second implementation is coming, and the second implementation is usually not the one people expect. The obvious pair is a real adapter and a fake for tests. The useful pairs are less obvious: a Postgres repository and an in-memory one for a local run, a Stripe gateway and an invoice-based one for enterprise customers, an S3 store and a filesystem one for the on-premise deployment, an email sender and a Slack notifier behind the same `Notifier` port, a clock and a fixed clock. Each of those is a real requirement that the pattern turns from a rewrite into a class. The test of a port is exactly this: can a second adapter be written without touching the application? If the answer is no, the port is describing one implementation and the abstraction is decoration.',
      'code': r'''# one port, four implementations, and the application does not change
class Notifier(Protocol):
    def send(self, to: str, subject: str, body: str) -> None:
        raise NotImplementedError

class EmailNotifier:
    def __init__(self, smtp) -> None:
        self.smtp = smtp

    def send(self, to: str, subject: str, body: str) -> None:
        self.smtp.sendmail("noreply@example.com", [to], "Subject: %s\n\n%s" % (subject, body))

class SlackNotifier:
    def __init__(self, client, channel: str) -> None:
        self.client, self.channel = client, channel

    def send(self, to: str, subject: str, body: str) -> None:
        self.client.chat_postMessage(channel=self.channel, text="%s: %s" % (subject, body))

class RecordingNotifier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    def send(self, to: str, subject: str, body: str) -> None:
        self.sent.append((to, subject, body))

def notifier_for(config, deps) -> Notifier:
    if config.channel == "email":
        return EmailNotifier(deps.smtp)
    if config.channel == "slack":
        return SlackNotifier(deps.slack, config.slack_channel)
    return RecordingNotifier()          # the local run, and the tests''',
      'lang': 'python',
     },
     {
      'name': 'Anti-corruption layer: the adapter that protects the model',
      'body': "When the thing on the other side is a legacy system, a partner API or a vendor SDK with its own vocabulary, the adapter has a second job beyond translation: it protects the domain from that vocabulary. That is the anti-corruption layer, and it is more than a mapper, because it also absorbs the other system's bad behaviour: its retries, its inconsistent error codes, its nullable fields that mean something, its pagination that has three modes. The layer holds the mapping in one place, translates the foreign error model into the domain's exceptions, and keeps the foreign types out of the use case signatures. The practical test: delete the vendor SDK from the codebase and see how many files fail to compile. If the answer is more than the adapter, the layer is leaking. The cost is real too, since a full anti-corruption layer over a system you barely use is a mapping nobody maintains, which is why it earns its place when the foreign model is large, old or likely to change.",
      'code': '''# the legacy ERP speaks in codes, nullable strings and its own error style
class ErpGateway:
    def __init__(self, client) -> None:
        self.client = client

    def fetch_customer(self, customer_id: str) -> "Customer":
        raw = self.client.call("KNA1_GET", {"KUNNR": customer_id.zfill(10)})
        if raw.get("RETURN", {}).get("TYPE") == "E":
            # the ERP signals "not found" with a message, not a status
            raise CustomerNotFound(customer_id)
        return Customer(
            id=raw["KUNNR"].lstrip("0"),
            name=(raw.get("NAME1") or "").strip() or "unknown",
            country=raw.get("LAND1") or "IN",
        )

# and the domain never sees a KUNNR, a RETURN block or a padding rule:
class CustomerNotFound(Exception):
    pass

class Customer:
    def __init__(self, id: str, name: str, country: str) -> None:
        self.id, self.name, self.country = id, name, country

# the test: delete the vendor SDK and count the files that break.
# one file is an anti-corruption layer. eleven files is a leak with a folder name.''',
      'lang': 'python',
     },
     {
      'name': 'Side effect isolation: the part that is not a database',
      'body': 'Most ports are about reading and writing, and the dangerous ones are about effects: sending an email, charging a card, publishing an event, calling a partner. Those cannot be wrapped in a transaction, so the design has to decide where the effect happens relative to the commit. Two patterns cover most cases. The effect goes through a port, and the adapter is idempotent on a key the domain generates, so a retry after a crash is harmless. Or the effect becomes a record: the use case writes an outbox row in the same transaction as the state change, and a separate process publishes it, which makes the pair atomic and the delivery at-least-once. Either way, the use case does not call `requests.post` inline, because that call cannot be rolled back and the test that covers it needs a network. The port is what makes the effect replaceable in a test, and the outbox is what makes it survive a crash.',
      'code': '''# the effect as a port, recorded in the same transaction as the state change
class Outbox(Protocol):
    def add(self, event: "Event") -> None:
        raise NotImplementedError

class CancelOrder:
    def __init__(self, uow_factory, outbox: Outbox, clock: Clock) -> None:
        self.uow_factory, self.outbox, self.clock = uow_factory, outbox, clock

    def execute(self, order_id: str) -> None:
        with self.uow_factory() as uow:
            order = uow.orders.get(order_id)
            order.cancel(at=self.clock.now())
            uow.orders.save(order)
            self.outbox.add(Event(
                type="order.cancelled",
                key="order.cancelled:%s" % order.id,      # the idempotency key
                payload={"order_id": order.id, "at": self.clock.now().isoformat()},
            ))
            uow.commit()          # state and the intent to publish commit together

# a relay publishes and marks; the consumer dedupes on the key.
# what the use case never does is call the mail API inline: that cannot roll back,
# and the test that covers it would need a network.''',
      'lang': 'python',
     },
     {
      'name': 'Configuration at the edges',
      'body': 'Configuration is an outside concern, so it belongs in the adapters and in the composition root, never in the domain. The practical shape: each adapter takes its own settings as constructor arguments, the composition root reads the environment once and builds the object graph, and the use case receives an interface with no knowledge of where the value came from. That keeps three things true. The domain can be tested with a literal instead of a settings object. A missing setting fails at startup rather than on the first request that needs it. And the same adapter can be pointed at a test container, a staging service and production by constructing it differently, which is the whole point of the pattern. The anti-pattern is a global settings module imported everywhere: it makes the dependency invisible, which is exactly what the ports were meant to fix, and it turns every test into a test of the environment.',
      'code': '''from dataclasses import dataclass
from datetime import datetime

# the domain: no framework, no database, no HTTP. this is the inside.
@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int

@dataclass(frozen=True)
class Order:
    id: str
    placed_at: datetime
    lines: list[Line]

@dataclass(frozen=True)
class PlaceOrderCommand:
    order_id: str
    lines: list[Line]

from typing import Protocol

class Orders(Protocol):
    def save(self, order: Order) -> None:
        raise NotImplementedError
    def by_id(self, order_id: str) -> "Order | None":
        raise NotImplementedError

class Clock(Protocol):
    def now(self) -> datetime:
        raise NotImplementedError

class PlaceOrder:
    def __init__(self, orders: Orders, clock: Clock) -> None:
        self.orders = orders
        self.clock = clock

    def execute(self, cmd: PlaceOrderCommand) -> str:
        order = Order(id=cmd.order_id, placed_at=self.clock.now(), lines=cmd.lines)
        self.orders.save(order)
        return order.id

import os

@dataclass(frozen=True)
class DbSettings:
    dsn: str
    pool_size: int

@dataclass(frozen=True)
class PaymentSettings:
    api_key: str
    currency: str

def load_settings() -> tuple[DbSettings, PaymentSettings]:
    # read once, at the edge, and fail loudly if something is missing
    return (
        DbSettings(dsn=os.environ["DATABASE_URL"],
                   pool_size=int(os.environ.get("DB_POOL", "5"))),
        PaymentSettings(api_key=os.environ["PAYMENTS_KEY"],
                        currency=os.environ.get("CURRENCY", "INR")),
    )

class SystemClock:
    def now(self) -> datetime:
        return datetime.now()

class PostgresOrders:
    def __init__(self, pool) -> None:
        self.pool = pool

    def save(self, order: Order) -> None:
        with self.pool.connection() as conn:
            conn.execute("insert into orders (id, placed_at) values (%s, %s)",
                         (order.id, order.placed_at))

    def by_id(self, order_id: str) -> "Order | None":
        with self.pool.connection() as conn:
            row = conn.execute("select id, placed_at from orders where id = %s",
                               (order_id,)).fetchone()
        return Order(id=row[0], placed_at=row[1], lines=[]) if row else None

def build_use_case(db: DbSettings, pool) -> PlaceOrder:
    # wiring happens here, at the edge, and only here
    return PlaceOrder(orders=PostgresOrders(pool), clock=SystemClock())

if __name__ == "__main__":
    # the test builds the same use case with a literal, no environment at all:
    class InMemoryOrders:
        def __init__(self) -> None:
            self.rows: dict[str, Order] = {}
        def save(self, order: Order) -> None:
            self.rows[order.id] = order
        def by_id(self, order_id: str) -> "Order | None":
            return self.rows.get(order_id)

    class FixedClock:
        def now(self) -> datetime:
            return datetime(2026, 3, 1, 12, 0, 0)

    use_case = PlaceOrder(orders=InMemoryOrders(), clock=FixedClock())
    print(use_case.execute(PlaceOrderCommand("o-1", [Line("SKU-1", 1)])))
''',
      'lang': 'python',
     },
     {
      'name': 'When hexagonal is overkill',
      'body': "The pattern costs indirection, and indirection has to be paid for by something: several entry points, more than one implementation of a real dependency, a domain with rules worth isolating, or a team large enough that the boundary is a coordination tool. Without those, a hexagon around a CRUD service is a set of interfaces with one implementation each, a mapping layer between two identical shapes, and a folder structure that makes a one-line change a five-file change. The honest test is the second adapter: if you cannot name a second implementation of a port that will exist in the next six months, and the domain is mostly field assignment, then the framework's own structure is the right answer and the pattern is ceremony. The middle ground is worth knowing: keep the domain in plain classes with no framework imports, put the ports on the two dependencies that genuinely vary, and skip the rest. That gets most of the testability for a fraction of the structure.",
      'code': '''# the decision, in the order that keeps a team out of trouble
def shape_for(context: dict) -> str:
    if context["entry_points"] == 1 and context["domain_rules"] == "none":
        return "framework default: a handler, a model, a table"
    if context["domain_rules"] == "some" and context["integrations"] <= 1:
        return "plain domain classes + one port for the integration"
    if context["entry_points"] >= 2 or context["integrations"] >= 2:
        return "hexagonal: ports for what varies, adapters per entry point"
    return "plain domain classes + ports for clock, repo, and the one external call"

CASES = [
    {"entry_points": 1, "domain_rules": "none", "integrations": 0},   # admin CRUD
    {"entry_points": 1, "domain_rules": "some", "integrations": 1},   # one payment provider
    {"entry_points": 3, "domain_rules": "many", "integrations": 4},   # the real candidate
]
for case in CASES:
    print(shape_for(case))

# the second adapter is the test. if you cannot name one that will exist in six
# months, the interfaces are decoration and the framework's structure is enough.''',
      'lang': 'python',
     },
     {
      'name': 'Migration from a layered codebase',
      'body': 'Nobody starts with a clean hexagon; the work is moving a layered codebase towards one without a rewrite. The order that works: start with the tests, because a use case that can be tested without a database is the definition of success and the first one proves the direction. Then pick one dependency that genuinely varies, usually the payment provider or the clock, extract a port for it, and make the existing call sites go through it. Then take one use case end to end: a driving adapter that only translates, a use case with no framework imports, a repository behind a port. Leave the rest of the codebase alone, because a big-bang restructure of a working system is a risk with no product value. The measure of progress is not the number of interfaces, it is the number of use cases that a new developer can test and change without understanding the framework, and that number goes up one at a time.',
      'code': '''# the migration, as a sequence with a check at each step
STEPS = [
    ("1. tests first",
     "extract the use case body out of the handler into a function that takes its dependencies"),
    ("2. one port",
     "pick the dependency that actually varies (payments, clock, mail) and put a Protocol in front of it"),
    ("3. one use case end to end",
     "handler translates, use case decides, repository adapter executes; no framework import in the middle"),
    ("4. the contract test",
     "run the same repository contract against the real adapter and the in-memory one"),
    ("5. repeat",
     "one use case per change, behind a feature flag, with the old path deleted in the same release"),
]

def progress(use_cases: list) -> dict:
    total = len(use_cases)
    converted = [u for u in use_cases if u["testable_without_infra"] and not u["imports_framework"]]
    return {"converted": len(converted), "total": total,
            "percent": round(100 * len(converted) / total) if total else 0}

for step, detail in STEPS:
    print(step + ": " + detail)

# the measure is not the number of interfaces. it is the number of use cases a new
# developer can change and test without understanding the framework.''',
      'lang': 'python',
     },
    ],
    'worked': [
     {
      'title': 'Add a nightly batch entry point without touching the core',
      'problem': 'A settlement use case is only reachable from an HTTP endpoint. Finance wants the same settlement to run nightly over a file, and the first instinct is to copy the controller logic into a batch job. The hexagon says there is one use case and a second driving adapter.',
      'steps': [
       {
        'text': "Find the driving port. If the use case is a class with an execute method, the port is that method's signature, and the command object is the input contract.",
        'code': '''class SettlePeriodUseCase(Protocol):
    def execute(self, cmd: SettlePeriodCommand) -> SettlementResult: ...''',
       },
       {
        'text': 'Write the batch adapter to build the same command from the file, not from the request. It parses, validates, builds, calls, and reports. It contains no settlement rules.',
        'code': '''class NightlySettlementJob:
    def __init__(self, use_case: SettlePeriodUseCase): self.use_case = use_case
    def run(self, path):
        for row in csv.DictReader(open(path)):
            try:
                self.use_case.execute(SettlePeriodCommand(row["period"], Money(row["amount"])))
            except DomainError as e:
                log.warning("skipped %s: %s", row["period"], e)''',
       },
       {
        'text': 'The batch adapter imports the port and the command, never the other way. Nothing in the application package changed, which is the test of whether the boundary was real.',
        'code': '''# git diff --stat on the commit that added the batch job
# adapters/batch/nightly_settlement.py | 24 ++++++
# 1 file changed, 24 insertions(+)''',
       },
      ],
      'final': 'One use case, two driving adapters, and the core diff is empty. The next entry point costs a file, not a copy.',
     },
     {
      'title': 'Run the core against an in-memory store in tests',
      'problem': 'The test suite needs Postgres for every rule test, which makes it slow and flaky. The port already exists, so the fix is an adapter, not a mocking library.',
      'steps': [
       {
        'text': "Write the in-memory adapter against the port's own semantics, including the errors. If the port raises OrderAlreadyExists, the fake must too, or the tests prove nothing about production.",
        'code': '''class InMemoryOrders:
    def __init__(self): self.rows: dict[str, Order] = {}
    def save(self, order):
        if order.id in self.rows: raise OrderAlreadyExists(order.id)
        self.rows[order.id] = order
    def by_id(self, order_id):
        if order_id not in self.rows: raise OrderNotFound(order_id)
        return self.rows[order_id]''',
       },
       {
        'text': 'Point the rule tests at the fake and keep one integration test on the real adapter. The split is the point: many fast tests on the fake, few slow tests on Postgres.',
        'code': '''@pytest.fixture
def use_case():
    return PlaceOrder(InMemoryOrders(), RecordingPublisher(), FixedClock(NOW))

def test_duplicate_order_is_rejected(use_case):
    use_case.execute(cmd("o-1"))
    with pytest.raises(OrderAlreadyExists): use_case.execute(cmd("o-1"))''',
       },
       {
        'text': 'Guard against fake drift: run the same conformance test against both adapters, so the fake cannot quietly disagree with the real one.',
        'code': '''@dataclass
class OrdersContract:
    orders: Orders
    def test_save_then_load(self): ...
    def test_missing_raises(self): ...
    def test_duplicate_raises(self): ...

class TestInMemory(OrdersContract, ...): orders = InMemoryOrders()
class TestPostgres(OrdersContract, ...): orders = PostgresOrders(pg)''',
       },
      ],
      'final': 'The suite drops from minutes to under a second for the rule tests, and the contract test keeps the fake honest. The integration suite stays small because it now tests one adapter, not the application.',
     },
     {
      'title': 'Swap a payment provider behind a driven port',
      'problem': 'A payment integration is called directly from the order service, and a second provider is needed for a new market. Direct calls mean a branch in the business logic and a provider SDK in the core.',
      'steps': [
       {
        'text': "Declare the port in the core's language: charge, refund, and the failures the business cares about. No provider vocabulary, no tokens, no HTTP status codes.",
        'code': '''class Payments(Protocol):
    def charge(self, ref: str, amount: Money, token: str) -> ChargeId: ...
    def refund(self, charge_id: ChargeId, amount: Money) -> None: ...

class CardDeclined(DomainError): ...
class ProviderUnavailable(DomainError): ...''',
       },
       {
        'text': "Implement one adapter per provider, each translating its SDK's failures into the same two domain errors. The mapping table is the adapter's whole job.",
        'code': '''class StripePayments:
    def charge(self, ref, amount, token):
        try:
            return ChargeId(self.sdk.charge(amount.minor, token, idempotency_key=ref))
        except self.sdk.CardError: raise CardDeclined() from None
        except self.sdk.APIConnectionError: raise ProviderUnavailable() from None''',
       },
       {
        'text': 'Choose the adapter in the composition root, per market. The core has one code path and the branch lives in wiring, where a wrong choice is visible in one file.',
        'code': '''def build_payments(market):
    return StripePayments(...) if market == "us" else AdyenPayments(...)''',
       },
      ],
      'final': 'The second provider is an adapter plus a wiring line, and the refund path was written once because both providers speak the same two errors.',
     },
     {
      'title': 'Lay out a repository so the hexagon is visible',
      'problem': 'The pattern is agreed on but the directory tree does not show it, so new code lands wherever the author was working. A layout that names the boundary makes the rule enforceable by eye.',
      'steps': [
       {
        'text': 'Three top-level packages: the application, the adapters, and the composition root. The application has no imports outside itself, which is a property you can test.',
        'code': '''src/
  application/          # the core: use cases, domain, ports
    orders/place_order.py
    orders/ports.py
  adapters/
    http/place_order.py
    postgres/orders.py
    kafka/publisher.py
  bootstrap/
    main.py             # the only file that knows both sides''',
       },
       {
        'text': 'Put the ports next to the use case that needs them, not in a shared interfaces package. A port used by one use case is easier to keep small when it lives beside it.',
        'code': '''# application/orders/ports.py
class Orders(Protocol): ...
class Payments(Protocol): ...
class Clock(Protocol): ...''',
       },
       {
        'text': 'Keep the composition root explicit. One function, named build, that takes configuration and returns the wired use cases. Nothing else in the codebase constructs an adapter.',
        'code': '''def build(config) -> dict[str, object]:
    orders = PostgresOrders(config.db) if config.db else InMemoryOrders()
    return {"place_order": PlaceOrder(orders, KafkaPublisher(config.broker), SystemClock())}''',
       },
      ],
      'final': 'The tree reads as the pattern, the composition root is one file, and the import test has something specific to check: no module under application imports adapters or a framework.',
     },
    ],
    'mistakes': [
     {
      'title': 'Putting the ports in the wrong place',
      'wrong': "A shared interfaces package at the same level as the application and the adapters, imported by both, with an OrderRepository interface that mirrors the ORM's methods.",
      'right': 'Ports declared inside the application, in its own vocabulary, with three methods because the use case needs three.',
      'why': 'A port shared with the outside is an interface the driver shapes, which is the dependency the pattern was meant to invert. The tell is method names like execute, session or find_all that describe a database rather than a need. Catch it by reading the port aloud: if it sounds like SQL or HTTP, it is in the wrong place.',
     },
     {
      'title': 'A core that needs the framework to run',
      'wrong': 'Use case classes annotated as services, with @Autowired or @Inject fields, so the application package imports the container and cannot be instantiated with a plain constructor in a test.',
      'right': "Plain constructors, dependencies passed in, and the framework's wiring confined to the composition root or the adapter module.",
      'why': 'The moment the core imports the container, the tests need the container, and the isolation the pattern exists for is gone. It arrives one annotation at a time, always for a good local reason. Catch it with an import test that fails when any module under application imports a framework package.',
     },
     {
      'title': 'One port per table instead of one per need',
      'wrong': 'A repository interface for every entity, with save, delete, find_by_id, find_all, find_by_status and a query method, generated from the schema.',
      'right': 'Ports written for what the use cases need, which is usually one or two methods per use case, sometimes grouped, and never a query method.',
      'why': 'A schema-shaped port makes the core depend on the shape of the database just as surely as a direct SQL call, and it is much harder to fake in a test. It also tends to grow a query method, which is the database leaking through. Catch it by counting: if a port has more methods than the use cases that use it, it is a table in disguise.',
     },
     {
      'title': 'Adapters that decide',
      'wrong': 'A controller that validates credit limits, computes tax and decides whether to retry, because it was the shortest place to put it at the time.',
      'right': 'The controller translates input into a command and the result into a response. Rules live in the use case, where every adapter gets them.',
      'why': "Logic in a driving adapter is invisible to the second adapter, so the batch job quietly behaves differently, and it cannot be tested without the HTTP layer. The pattern's promise of one behaviour per entry point breaks silently. Catch it by adding the second driving adapter: every rule that has to be copied is in the wrong place.",
     },
     {
      'title': 'Treating hexagonal as a folder structure',
      'wrong': 'Directories named domain, application, infrastructure and interfaces, with infrastructure imported directly by the application because the interface felt like ceremony for one implementation.',
      'right': 'The boundary is about imports, not folders. If the application imports the adapter, the folders are decoration.',
      'why': "The pattern's entire value is the direction of the dependency, and a tree that looks right with imports that point the wrong way is worse than no tree because it hides the problem. Catch it with the import test, and by deleting the adapter in a branch to see what fails to compile.",
     },
    ],
    'interview': [
     {
      'q': 'What is the difference between a port and an adapter?',
      'a': 'A port is an interface the application declares in its own language and types; an adapter is an outside implementation that translates between that interface and a driver, a protocol or a vendor API. The application depends on the port and never on the adapter, which is what makes the storage, the framework and the vendor replaceable and the use case testable.',
     },
     {
      'q': 'Why is the shape a hexagon rather than layers?',
      'a': 'Because the drawing is meant to have no top and no bottom: the UI and the database are both outside and both plug in the same way. A layered diagram puts the database at the bottom and makes it special, and the code then reproduces that hierarchy. The shape is a reminder of the dependency rule, not a count of sides.',
     },
     {
      'q': 'What belongs in a port and what does not?',
      'a': 'Domain types and domain operations, and the transaction boundary if the application needs one. Not rows, cursors, SQL, HTTP status codes or vendor objects. A port that returns a dict or exposes a cursor moves the mapping into every caller, which is the coupling the port existed to remove.',
     },
     {
      'q': 'How do driving and driven adapters differ in what they may contain?',
      'a': 'A driving adapter translates a request into a command and the result into a response, and contains no business rule. A driven adapter translates a domain type into a driver call and executes it, and decides nothing. A decision in either place is a rule that belongs in the use case, and moving it usually removes a class of bug.',
     },
     {
      'q': 'What does Cockburn actually insist on?',
      'a': 'That the application can be driven equally by users, programs, tests and batch scripts, and developed and tested in isolation from its runtime devices and databases. Testing is the reason for the pattern, not a side benefit. He also names the cost: more indirection and a mapping layer to maintain, for applications with a meaningful domain and several ways in or out.',
     },
     {
      'q': 'How does the pattern change your test suite?',
      'a': 'Use cases run with in-memory adapters and a fixed clock, so they are fast and deterministic. Adapters are tested against the real thing, and every implementation of a port runs the same contract test so the fake and the real one cannot drift. Driving adapters get a thin test of the translation only, such as a 409 for out of stock.',
     },
     {
      'q': 'Does hexagonal work with a framework like FastAPI or Spring?',
      'a': 'Yes, if the framework is treated as a driving adapter and the ORM session is wrapped in a port. The handler translates, the use case decides, the adapter executes. What fails is letting the ORM entities become the domain model, because then the domain has a framework dependency and the mapping has quietly disappeared.',
     },
     {
      'q': 'Hexagonal, clean and layered: what is the actual difference?',
      'a': 'Vocabulary and ceremony, not physics. All three aim at the same two properties: the domain does not import the framework, and dependencies point inwards. Hexagonal says there is no bottom and everything outside is an adapter; clean names more layers. The useful answer is those two properties, then which vocabulary the team uses.',
     },
     {
      'q': 'How do you know a port is real rather than decoration?',
      'a': 'When a second adapter can be written without touching the application. The second one is usually not the test fake: it is an in-memory repository for local development, an invoice-based payment path for enterprise customers, a filesystem store for an on-premise deployment. If no second implementation is plausible, the interface is ceremony.',
     },
     {
      'q': 'What is an anti-corruption layer, and how do you know it is leaking?',
      'a': "An adapter that protects the domain from a foreign model: it maps the vocabulary and absorbs the other system's bad behaviour, its error codes, its nullable fields, its pagination. The test is to delete the vendor SDK and count the files that break. One file is a layer; eleven is a leak that happens to live in a folder called adapters.",
     },
     {
      'q': 'Where do side effects like sending an email belong?',
      'a': 'Behind a port, either idempotent on a key the domain generates, or recorded as an outbox row in the same transaction as the state change and published by a separate process. What they must not be is an inline HTTP call in the use case, because it cannot be rolled back and the test that covers it needs a network.',
     },
     {
      'q': 'Where does configuration live in this architecture?',
      'a': 'At the edges: each adapter takes its settings as constructor arguments, the composition root reads the environment once and builds the graph, and the use case receives an interface. A global settings module imported everywhere hides the dependency and turns every test into a test of the environment.',
     },
     {
      'q': 'When is hexagonal overkill?',
      'a': 'When there is one entry point, no domain rules, one implementation per dependency and no second adapter on the horizon. Then it is interfaces with one implementation, a mapping layer between identical shapes, and a one-line change that touches five files. Plain domain classes plus ports for the two things that genuinely vary gets most of the testability for a fraction of the structure.',
     },
     {
      'q': 'How do you migrate a layered codebase without a rewrite?',
      'a': 'Tests first, then one port on a dependency that actually varies, then one use case end to end behind a flag, then a contract test that runs against both the real adapter and the fake, then repeat. The measure of progress is the number of use cases a new developer can change and test without understanding the framework, not the number of interfaces.',
     },
    ],
    'practice': [
     {
      'task': 'Take one use case in a service you own and add a second driving adapter for it: a CLI command or a batch job that builds the same command object and calls the same port.',
      'good': 'The core diff is empty. If the second adapter needed a rule copied, that rule was in the first adapter and you have found a real bug: the batch path would have behaved differently.',
     },
     {
      'task': 'Write an import test for the application package that fails if any module under it imports a framework, a driver or an adapter package.',
      'good': 'The test passes on a fresh clone and names the offending module when it fails. Run it once with a deliberate import to see the message, because a guard no one has seen fail is a guard no one trusts.',
     },
     {
      'task': "Replace one driven port's real adapter with an in-memory fake in a test, and add a contract test that runs the same assertions against both.",
      'good': 'The fake raises the same domain errors as the real adapter, and the contract test would catch a fake that returns None instead of raising. The rule tests should now run in milliseconds.',
     },
    ],
    'next': [
     [
      'Clean Architecture',
      '#/skill/clean-architecture',
     ],
     [
      'Domain-Driven Design',
      '#/skill/domain-driven-design',
     ],
     [
      'Dependency Injection',
      '#/skill/dependency-injection',
     ],
     [
      'Testing Strategy',
      '#/skill/testing-strategy',
     ],
    ],
}
