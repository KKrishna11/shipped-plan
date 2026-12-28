# -*- coding: utf-8 -*-
"""Deep page: Clean Architecture."""

from diagrams import chain, steps

PAGE = {
 "title": "Clean Architecture",
 "standfirst": "Clean architecture is one rule and a set of circles drawn around it: source code dependencies point inward, toward the code that knows the least about the outside world. Everything else, the layers, the names, the interfaces, exists to make that rule hold and to make breaking it visible.",
 "what": {
  "plain": "The code is organised in layers. At the centre are entities: the rules that would be true even if the application did not exist. Around them are use cases: the operations the application performs, one per thing a user or a system can ask for. Around those are interface adapters: controllers, presenters, repositories, which convert between the outside world's format and the use case's. Outside is everything else: the web framework, the database driver, the message broker. The dependency rule says an inner layer may not import an outer one. The framework knows about your use case; your use case does not know about the framework.",
  "picture": "A team has a service where the pricing rules are spread across a controller, an ORM model and three SQL views. Changing a discount rule requires a database migration and a deploy, and the rule cannot be tested without a database. After the split, the rule is a function in the core with unit tests that run in milliseconds, the controller converts an HTTP request into a use case call, and the database is a detail behind a repository interface. The number that changed: the pricing tests went from forty seconds to under one.",
  "aside": "The mental model that keeps this page useful: clean architecture is dependency management, not folder decoration. A project with the four folders and a domain model that imports the ORM has the folders and not the architecture.",
 },
 "why": {
  "problem": "Frameworks and databases change more often than business rules, and they are much harder to test. When the rules depend on the framework, a framework upgrade is a rewrite, a database change is a migration plus a code change, and no test can run without both. The dependency rule inverts that: the volatile things depend on the stable ones, so the stable part, which is where the value is, stays untouched when the volatile part moves.",
  "before": "Before the inversion, the standard shape was a layered application where the data layer sat at the bottom and everything depended on it: controllers called services, services called repositories, and the business rules lived in the service or in the database. That worked and made the database the centre of the design, which is why changing the database, or testing a rule without one, was so expensive. The inversion put the rules at the centre and the database at the edge, which is a different answer to the same question: what should be easy to change?",
  "aside": "In an interview, the answer that lands is about what the boundary buys and what it costs. Anyone can draw the circles. The person who can say which layer their last bug lived in, and why the structure did or did not help, has used it.",
 },
 "concepts": [
  {"name": "The dependency rule: the one rule everything follows",
   "body": "Source code dependencies point inward. Nothing in an inner circle may reference a name declared in an outer one: no framework import in a use case, no SQL in an entity, no HTTP request object in the domain. The rule is about source code, not about runtime: the controller calls the use case at runtime, and the use case does not know the controller exists. That inversion is achieved with an interface declared by the inner layer and implemented by the outer one, which is the only mechanism the pattern really needs. Everything else in clean architecture is a consequence of taking this rule seriously.",
   "code": r'''# the inner layer declares the interface it needs
class OrderRepository(Protocol):
    def save(self, order: Order) -> None: ...
    def get(self, order_id: str) -> Order: ...

class PlaceOrder:
    def __init__(self, repo: OrderRepository):
        self.repo = repo

    def execute(self, cmd) -> str:
        order = Order.new(cmd.customer_id, cmd.lines)   # rules live here
        self.repo.save(order)
        return order.id

# the outer layer implements it, and knows about SQL
class PostgresOrderRepository:
    def save(self, order): self.db.execute("insert into orders ...", order.to_row())''',
   "lang": "python"},
  {"name": "Layers: entities, use cases, adapters, frameworks",
   "body": "The four circles are a vocabulary for where a piece of code belongs. Entities are the rules that hold across use cases: an order cannot be confirmed twice. Use cases are application specific: place an order, cancel an order, and each one orchestrates entities and ports. Interface adapters translate: a controller turns HTTP into a command, a presenter turns a result into a response shape, a repository turns an entity into rows. Frameworks and drivers are the outermost layer and contain almost no code you write: the web framework's routing, the ORM, the queue client. The useful test of placement is not the folder, it is what the file imports.",
   "code": r'''src/
  domain/            # entities: no imports from anywhere else
    order.py
    money.py
  application/       # use cases: imports domain, declares ports
    place_order.py
    ports.py         # OrderRepository, EventPublisher
  adapters/          # implements ports, imports application + domain
    postgres_order_repo.py
    http_controller.py
  infrastructure/    # framework wiring, imports everything
    app_factory.py

# the rule, as a check: domain imports nothing from the other three''',
   "lang": "bash"},
  {"name": "What the boundary buys: a core that tests without a database",
   "body": "The practical payoff is that the rules can be tested as functions. A use case takes a command and a set of ports, and in a test the ports are in memory implementations, so a test of the pricing rules runs in milliseconds and asserts a business rule rather than an HTTP status. That changes what the test suite is for: the core tests are the specification of the rules, and the integration tests are a smaller set that check the adapters against real infrastructure. The teams that get value from clean architecture are the ones whose core tests are fast and whose integration tests are few, because that ratio is the thing the structure exists to make possible.",
   "code": r'''def test_place_order_rejects_empty_cart():
    repo = InMemoryOrders()
    with pytest.raises(DomainError, match="empty"):
        PlaceOrder(repo).execute(PlaceOrderCommand(customer_id="c1", lines=[]))
    assert repo.saved == []            # no database, no server, no network

# and the smaller integration suite, which checks the adapter
def test_postgres_repo_roundtrip(db):
    PostgresOrderRepository(db).save(Order.new("c1", [Line("sku", 1, 100)]))
    assert db.count("orders") == 1''',
   "lang": "python"},
  {"name": "Clean, onion and hexagonal: the same idea, different drawings",
   "body": "Hexagonal architecture, onion architecture and clean architecture are three names for the same inversion. Hexagonal says the application has an inside and an outside, connected by ports and adapters, and refuses to privilege the database over the UI. Onion says the same thing with concentric layers named domain, domain services, application services. Clean architecture restates it with four circles and the dependency rule. The differences are vocabulary and emphasis, not structure, and arguing about which is correct is usually a way to avoid the work of drawing a boundary in a real codebase.",
   "code": r'''# the same boundary, three vocabularies
# hexagonal: port (interface) + adapter (implementation), inside/outside
# onion:     domain model -> domain services -> application services -> infrastructure
# clean:     entities -> use cases -> interface adapters -> frameworks

# and one shared rule: dependencies point at the thing that changes least''',
   "lang": "bash"},
  {"name": "A real project: where the code actually goes",
   "body": "The structure that works in a real project has one folder per circle and a rule about what each may import. Domain holds entities and value objects and imports nothing from the project. Application holds one file per use case and the port interfaces it needs, and imports domain. Adapters hold the implementations and the controllers, and import application and domain. Infrastructure holds the wiring: the framework setup, the dependency injection, the configuration, and it imports everything. The common failure is a folder called domain that contains ORM models, because the ORM was there first, and at that point the dependency rule is already broken and the structure is decoration.",
   "code": r'''# the wiring lives at the edge, and it is the only place that knows all four
def create_app(db, publisher):
    repo = PostgresOrderRepository(db)
    place_order = PlaceOrder(repo, publisher)
    app = FastAPI()

    @app.post("/orders")
    def post_order(body: OrderBody):
        order_id = place_order.execute(PlaceOrderCommand(**body.dict()))
        return {"order_id": order_id}          # the controller knows HTTP, the use case does not

    return app''',
   "lang": "python"},
  {"name": "The violations that creep in, and how they start",
   "body": "Every clean architecture codebase decays the same way, and the first step is always a convenience. A domain object gets a field type from the framework because it was easier than mapping. A use case takes a request object because the controller already had one. A repository returns a query builder because someone wanted to filter in the service. Each of those makes the core depend on the outside, and once one does, the rest follow, because the rule is no longer true and the tests no longer run without the framework. The violation is rarely a big decision. It is a small import that passed review.",
   "code": r'''# the violation, and the shape of the fix
# before: the entity knows about the ORM
class Order(Base):                       # SQLAlchemy base inside the domain
    __tablename__ = "orders"
    id = Column(String, primary_key=True)

# after: the entity is a plain object, and the mapping lives in the adapter
@dataclass
class Order:
    id: str
    lines: list[Line]

class OrderRow(Base):                    # in adapters/
    __tablename__ = "orders"
    id = Column(String, primary_key=True)''',
   "lang": "python"},
  {"name": "Enforcing it: the architecture test that fails the build",
   "body": "A rule that is not checked is a rule that holds until a deadline. The enforcement is a test that reads the import graph and asserts the directions: domain imports nothing from the project, application imports domain but not adapters, adapters may import both. Every language has a tool for it, and the tool matters less than the fact that it runs on every pull request. The second half of enforcement is the baseline, because an existing codebase will have hundreds of violations and a check that fails everything on day one gets deleted. A baseline that can only shrink is what turns the rule from an aspiration into a ratchet.",
   "code": r'''# Python: an import contract, in CI
[importlinter]
root_package = app

[importlinter:contract:clean]
name = dependencies point inward
type = layers
layers =
    app.infrastructure
    app.adapters
    app.application
    app.domain

# and a ratchet, so an existing codebase can adopt it without a rewrite
lint-imports --baseline .importlinter.baseline''',
   "lang": "ini"},
  {"name": "When clean architecture is overkill",
   "body": "It is overkill when the application is a thin layer over a database, which is most internal tools and admin panels: the rules are validation, the reads are queries, and an interface per table adds files without adding a decision. It is overkill when the framework is the product, such as a small service whose value is one integration. And it is overkill when the team cannot maintain the boundary, because a half applied structure is worse than a simple one: it has the indirection and the coupling, and the indirection is the part people notice. The honest version is to apply the dependency rule where the rules are valuable, which is usually the domain, and to let the rest be direct.",
   "code": r'''# the question that decides it
# how many business rules are there, and do they change independently of storage?
#   many and yes  -> the boundary pays for itself
#   few or no     -> a service over the ORM is honest and cheaper

# the middle position that works for most teams
# domain: plain objects with the rules, no framework imports
# application: use cases where the orchestration is not trivial
# everything else: direct, because a repository per table is ceremony''',
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The discount rule that needed a database to test",
   "problem": "A pricing rule lives in a stored procedure and a service method that reads it. Testing the rule means a database, a fixture and forty seconds. A change to the rule needs a migration, and the rule has been wrong twice without anyone noticing.",
   "steps": [
    {"text": "Find where the rule actually lives, which is usually three places at once.",
     "code": r'''# the rule: "a customer with 12 months of history gets 5 percent"
# 1. a SQL view: pricing.customer_discount
# 2. a service method that re-applies it
# 3. a database trigger that updates the column''',
     "lang": "bash"},
    {"text": "Move the rule into a domain function with the inputs it needs, and nothing else.",
     "code": r'''def discount_for(months_of_history: int, plan: str) -> Decimal:
    if months_of_history >= 12:
        return Decimal("0.05")
    return Decimal("0") if plan == "basic" else Decimal("0.02")''',
     "lang": "python"},
    {"text": "Test it as a function, with the cases that were wrong before.",
     "code": r'''@pytest.mark.parametrize("months,plan,expected", [
    (12, "basic", "0.05"), (11, "basic", "0.00"), (11, "pro", "0.02"), (0, "pro", "0.02")])
def test_discount(months, plan, expected):
    assert discount_for(months, plan) == Decimal(expected)''',
     "lang": "python"},
    {"text": "Make the adapter supply the inputs, so the database is a detail again.",
     "code": r'''class SqlCustomerHistory:
    def months_of_history(self, customer_id: str) -> int:
        return self.db.scalar("select months from ... where id = %s", [customer_id])''',
     "lang": "python"},
    {"text": "Delete the duplicates, which is the step that makes the change real.",
     "code": r'''# drop the trigger, the view's rule and the service's copy
# one implementation, one test file, and a rule that can change without a migration''',
     "lang": "bash"}],
   "final": "One rule in one function with four tests, the database reduced to an input, and the duplicate implementations deleted so the rule cannot disagree with itself."},
  {"title": "The use case that took an HTTP request",
   "problem": "A use case's execute method takes the framework's request object, reads headers from it, and returns a response object. The core now imports the web framework, the tests construct fake requests, and the same logic cannot be called from a queue consumer.",
   "steps": [
    {"text": "Look at what the use case actually needs from the request, which is usually three fields.",
     "code": r'''def execute(self, request):
    customer = request.headers["x-customer-id"]     # three fields, one framework
    body = request.json()
    ...''',
     "lang": "python"},
    {"text": "Define a command with those fields and nothing else.",
     "code": r'''@dataclass(frozen=True)
class PlaceOrderCommand:
    customer_id: str
    lines: list[Line]''',
     "lang": "python"},
    {"text": "Move the extraction into the controller, which is the layer that is allowed to know about HTTP.",
     "code": r'''@app.post("/orders")
def post_order(request):
    cmd = PlaceOrderCommand(customer_id=request.headers["x-customer-id"],
                            lines=parse_lines(request.json()))
    return {"order_id": place_order.execute(cmd)}''',
     "lang": "python"},
    {"text": "Add the second caller, which is the proof the boundary was worth it.",
     "code": r'''# the same use case, from a queue consumer, with no HTTP anywhere
def on_message(msg):
    place_order.execute(PlaceOrderCommand(**msg["payload"]))''',
     "lang": "python"},
    {"text": "Add the architecture test, so the framework import cannot come back.",
     "code": r'''# application layer may not import fastapi, flask, django or the ORM''',
     "lang": "bash"}],
   "final": "A command object with three fields, the extraction moved to the controller, a second caller that could not have existed before, and a test that keeps the framework out."},
  {"title": "The domain model that was an ORM model",
   "problem": "A team adopts clean architecture and creates the four folders. A year later the domain folder contains SQLAlchemy models with relationships, lazy loading and a session. The core tests need a database, and nobody can explain what changed.",
   "steps": [
    {"text": "Check what the domain imports, which is the only question that matters.",
     "code": r'''rg -n 'from sqlalchemy|import sqlalchemy' src/domain/ | wc -l
# 23 imports in the domain layer''',
     "lang": "bash"},
    {"text": "Separate the two jobs: a plain entity for the rules, a row model for persistence.",
     "code": r'''@dataclass
class Order:                       # domain: rules, no framework
    id: str
    status: str
    lines: list[Line]

class OrderRow(Base):              # adapters: columns, relationships
    __tablename__ = "orders"''',
     "lang": "python"},
    {"text": "Write the mapping once, in the adapter, and keep it boring.",
     "code": r'''def to_row(order: Order) -> OrderRow: ...
def to_entity(row: OrderRow) -> Order: ...''',
     "lang": "python"},
    {"text": "Fix the layer that hurts most first, rather than all 23 at once.",
     "code": r'''# start with the aggregate that has the rules: pricing or orders
# 23 imports -> 4 over two sprints, then the rest''',
     "lang": "bash"},
    {"text": "Put the check in CI so the count cannot go back up.",
     "code": r'''# fail if any file under src/domain imports an infrastructure package''',
     "lang": "bash"}],
   "final": "The framework imports counted, entities separated from rows with a mapping in the adapter, the worst aggregate fixed first, and a CI check that keeps the domain plain."},
  {"title": "The structure that made a small service slower to change",
   "problem": "A team applies clean architecture to a 4,000 line internal tool: entities, use cases, repositories, presenters. Every new field on a form touches six files. The team concludes the architecture is bad and reverts to controllers calling the ORM.",
   "steps": [
    {"text": "Measure what a change costs, which is files touched per feature.",
     "code": r'''# a new form field: entity, dto, mapper, repository, use case, presenter, test
# 7 files for one nullable column''',
     "lang": "bash"},
    {"text": "Check whether the rules justify the layers, which for a form over a table they usually do not.",
     "code": r'''# business rules in the core: 3 (a required field, a date range, a status)
# all of them validations, none of them needing a use case''',
     "lang": "bash"},
    {"text": "Keep the part that pays and drop the part that does not.",
     "code": r'''# keep: plain entities with the three validations, unit tested
# drop: a repository and a use case per table, and the presenters
# the controller calls the entity and the query directly''',
     "lang": "bash"},
    {"text": "Re-measure, and write the rule down so the next person does not re-litigate it.",
     "code": r'''# files per feature: 7 -> 2
# core tests still run in 200ms
# the note: this service is a form over a table; the layers come back if rules do''',
     "lang": "bash"}],
   "final": "Seven files per field measured, the layers that carried no rule removed, and the validations kept in a tested core."},
 ],
 "mistakes": [
  {"title": "The four folders without the dependency rule",
   "wrong": r'''# domain/, application/, adapters/ exist, and domain imports the ORM''',
   "right": r'''# the rule is checked: domain imports nothing from the project''',
   "why": "Folders are a naming convention and the dependency rule is a constraint, so a project can have the first and not the second and look correct in a screenshot. The tell is a domain model with a table name, a session or a framework base class, and tests that need a database. You find it as a core test suite that takes forty seconds. Enforce the direction with an import check in CI, because the structure will not enforce itself."},
  {"title": "A repository interface per table",
   "wrong": r'''class CustomerRepository: save, get, list, find_by_email, find_by_phone, ...''',
   "right": r'''class Customers(Protocol):
    def by_id(self, id: str) -> Customer: ...
    def save(self, customer: Customer) -> None: ...''',
   "why": "A repository shaped like a table is a generic data access layer with extra steps, and it pushes query logic back into the service, which is the coupling the pattern was supposed to remove. The interface should be shaped by what the use cases need, which is a small number of operations named after the domain. You find it as a repository with twelve methods and one caller. Define ports per use case need, and let the adapter do the querying."},
  {"title": "A use case per CRUD operation",
   "wrong": r'''CreateOrder, UpdateOrder, DeleteOrder, GetOrder, ListOrders''',
   "right": r'''PlaceOrder, CancelOrder, GetOrderSummary''',
   "why": "A use case is an application operation with a business meaning, and mapping one to one onto CRUD produces four classes that add a layer over the ORM and nothing else. The result is the ceremony people complain about when they say clean architecture made things slower, and they are right about that codebase. You find it as more handlers than features. Name use cases after what the business does, and let simple reads be queries."},
  {"title": "A DTO for every layer",
   "wrong": r'''# ControllerDto -> RequestDto -> CommandDto -> DomainDto -> Entity -> Row''',
   "right": r'''# a command at the boundary, an entity in the core, a row in the adapter''',
   "why": "Each mapping layer is code to write, test and keep in sync, and past about three it is more code than the logic it carries. The pattern needs the boundary between the core and the outside; it does not need a data class per hop inside the core. You find it as a feature that touches nine files to add one field. Keep one command at the edge, the entity, and the persistence row, and delete the rest."},
  {"title": "Applying it to a form over a database",
   "wrong": r'''# entities, use cases, repositories and presenters over a table with four columns''',
   "right": r'''# a service and a query, with plain objects for the two rules that exist''',
   "why": "The pattern's value is proportional to the number and volatility of the business rules, and an internal tool with three validations has almost none, so the layers are pure cost: more files per change and indirection with nothing behind it. You find it as a team that reverted and now distrusts the idea. Apply the dependency rule where the rules are, and keep the rest direct, which is a defensible position rather than a compromise."},
 ],
 "interview": [
  {"q": "What is the dependency rule and why is it the whole pattern?",
   "a": "Source code dependencies point inward, so nothing in an inner layer references a name from an outer one. The consequence is that the business rules never import the framework, the database driver or the HTTP types, which means they can be read, tested and changed without any of those. Everything else in clean architecture, the four circles, the interface adapters, the ports, is a way of arranging code so this one rule holds. If the rule does not hold, the layers are folders."},
  {"q": "What are the layers, and what decides where a piece of code belongs?",
   "a": "Entities hold the rules that would be true without the application. Use cases hold the operations the application performs. Interface adapters convert between the outside world's format and the use case's: controllers, presenters, repositories. Frameworks and drivers are the outermost layer and contain very little code you write. The placement test is not the folder, it is the imports: if a file imports a framework or a database driver, it is not in the core, whatever directory it sits in."},
  {"q": "What does this buy, in concrete terms?",
   "a": "A core that tests as functions. A use case takes a command and a set of ports, so a test passes in memory implementations and asserts a business rule in milliseconds, without a database or a server. That changes the test suite: the core tests are the specification of the rules, and a much smaller integration suite checks the adapters against real infrastructure. The second thing it buys is that the volatile parts, framework and storage, become replaceable, because the stable part does not name them."},
  {"q": "What does it cost?",
   "a": "Files and indirection. A feature that would touch a controller and a query now touches a command, a use case, a port, an adapter and a mapping. That is worth it when the rules are numerous and change independently of storage, and it is pure cost when they are not. It also costs discipline: the rule decays with the first convenient import, and it needs an architecture test to survive a deadline. I would not apply it uniformly across an application."},
  {"q": "How do you keep the rule from decaying?",
   "a": "With a test that reads the import graph and fails the build on a violation, plus a baseline so an existing codebase can adopt it without a rewrite and the count can only go down. Every language has a tool for it, and the tool matters less than the fact that it runs on every pull request. The second half is the review habit: a domain object that gains a framework field is a decision, and it should be one, not a convenience in a hurry."},
  {"q": "How does clean architecture relate to hexagonal and onion?",
   "a": "They are the same inversion with different words. Hexagonal says inside and outside, connected by ports and adapters, and refuses to privilege the database over the UI. Onion says the same with concentric layers. Clean restates it with four circles and the dependency rule. The differences are vocabulary and emphasis, and arguing about which is correct is usually a way to avoid drawing a boundary in a real codebase."},
  {"q": "How would you introduce this into an existing codebase?",
   "a": "One boundary at a time, chosen where the rules are dense and the tests are slow. Start with the aggregate that carries the most business logic: extract its rules into plain objects with unit tests, keep the ORM model as a row in the adapter, and write the mapping once. Then add the import check with a baseline so the rest does not get worse. What I would not do is restructure the whole repository into four folders first, because that is a large change with no behaviour and it usually stops halfway."},
  {"q": "Where do transactions fit when the database is at the edge?",
   "a": "A transaction is a boundary around a use case, so the use case should express the unit of work and the adapter should implement it. In practice that means a unit of work or a transaction scope passed in, or a decorator that wraps the use case's execution. What you do not want is the entity opening a session, because then the rule knows about the database again. And a transaction that spans two aggregates is a design signal: either they are one aggregate or the operation should be a saga with an explicit compensation."},
  {"q": "When would you not use it?",
   "a": "When the application is a form over a database, which is most internal tools: the rules are validation, the reads are queries, and an interface per table adds files without adding a decision. When the framework is genuinely the product. And when the team will not maintain the boundary, because a half applied structure is worse than a simple one, since it has both the indirection and the coupling. The honest position is to apply the rule where the rules are, and let the rest be direct."},
  {"q": "Design the structure for a payments service with heavy business rules.",
   "a": "Domain: payment, refund and ledger entities as plain objects, with the invariants as methods and no framework imports, plus value objects for money and currency. Application: use cases named for operations, capture payment, refund payment, settle batch, each taking a command and the ports it needs, and each a transaction boundary. Ports declared by the application: a payment repository, a ledger writer, a gateway client, an event publisher. Adapters: the Postgres implementations, the gateway client with its retries, an HTTP controller that converts requests into commands. Infrastructure: the wiring, the configuration, the queue consumer that calls the same use cases. Tests: the invariants and the use cases in memory, and a small integration suite per adapter. And an import check in CI, because a payments domain is exactly where a convenient framework import costs the most."},
 ],
 "practice": [
  {"task": "Extract one rule from a service into a plain function with tests.",
   "good": "The rule as a function with its inputs explicit and no framework types. Tests for the cases that were wrong before, running in milliseconds. The adapter that supplies the inputs, and the old copy of the rule deleted so there is only one. And the number that motivated it: the test runtime before and after."},
  {"task": "Add an import check to an existing codebase without blocking the team.",
   "good": "A layers contract that names the four layers and the direction. A baseline file of the current violations, with a CI job that fails when the count goes up. One violation fixed in the same pull request, so the ratchet is visibly working."},
  {"task": "Make a use case callable from a second entry point.",
   "good": "A command object at the boundary and a use case that takes it. The HTTP controller converting a request into the command, and a queue consumer calling the same use case with no HTTP types. The proof: a test that runs the use case with a command, and the second caller existing at all, which is what the boundary was for."},
 ],
 "next": [
  ["Robert Martin: the clean architecture article the book grew from", "https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html"],
  ["Alistair Cockburn: hexagonal architecture, ports and adapters", "https://alistair.cockburn.us/hexagonal-architecture/"],
  ["Jeffrey Palermo: the onion architecture", "https://jeffreypalermo.com/2008/07/the-onion-architecture-part-1/"],
  ["Python import linter: contracts for layered architectures", "https://import-linter.readthedocs.io/"],
 ],
}
COMPANY = [{
 "title": "A pricing engine that could only be tested with a database",
 "context": "A subscription company's pricing rules are spread across a stored procedure, a service method and a database trigger. The rules change monthly, each change needs a migration, and the test suite for pricing takes forty seconds per case because every test opens a database. Two pricing bugs reached customers in a quarter.",
 "flow": [
  {"step": "Find every place the rule exists, because a rule in three places is three rules",
   "code": r'''rg -n 'discount' --type sql --type py | grep -v test
# the view, the service method and the trigger''',
   "lang": "bash"},
  {"step": "Move the rule into a domain function with explicit inputs",
   "code": r'''def discount_for(months_of_history: int, plan: str) -> Decimal: ...''',
   "lang": "python"},
  {"step": "Test it as a function, with the two cases that reached customers",
   "code": r'''@pytest.mark.parametrize("months,plan,expected", [...])
def test_discount(months, plan, expected): ...''',
   "lang": "python"},
  {"step": "Make the database an input through a port, so the rule does not know it exists",
   "code": r'''class CustomerHistory(Protocol):
    def months(self, customer_id: str) -> int: ...''',
   "lang": "python"},
  {"step": "Delete the trigger and the view's copy, and add the import check so the rule cannot drift back into SQL",
   "code": r'''# one implementation, one test file, and a CI check that the domain
# imports nothing from the adapters''',
   "lang": "bash"}],
 "failures": [
  {"what": "The same discount was applied twice for customers on an annual plan, and the two implementations disagreed for a month",
   "why": "The stored procedure and the service method had both been updated over two years, each by a different change, and neither was the source of truth. A test would have caught it, and no test could run without a database.",
   "fix": "One function in the domain with four parameterised tests, the other implementations deleted, and a migration that removed the trigger. The rule now changes in one file and the tests run in under a second."},
  {"what": "The team adopted the four folders and the pricing rules stayed in SQL",
   "why": "The restructuring moved files without moving behaviour, so the domain folder contained ORM models and the real rules stayed in the database, where they were invisible to the new structure and to the new tests.",
   "fix": "The work was reordered: the rule was extracted first, with tests, and the folders followed. An import check now fails the build if the domain layer imports the ORM, which is what would have caught the first attempt."},
 ],
 "question": "Which rule in your system would you extract first, and how would you know the extraction did not change behaviour?",
}, {
 "title": "An internal tool where the layers were pure cost",
 "context": "A team of three maintains an internal operations tool: 4,000 lines, eleven screens over one database. Following a conference talk, they adopt clean architecture. Six months later every new field on a form touches seven files, and two of the three engineers want to revert entirely.",
 "flow": [
  {"step": "Measure the cost of a change rather than arguing about it",
   "code": r'''# files per added field: entity, dto, mapper, repo, use case, presenter, test = 7
# median time to add a field: 3 hours''',
   "lang": "bash"},
  {"step": "Count the business rules, because they are what the layers are for",
   "code": r'''# rules in the core: required field, date range, status transition
# all validations, none of them changing independently of the schema''',
   "lang": "bash"},
  {"step": "Keep the core and remove the ceremony",
   "code": r'''# keep: plain entity objects with the three validations, unit tested
# remove: a repository and a use case per table, and the presenters
# the controller validates through the entity and queries directly''',
   "lang": "bash"},
  {"step": "Re-measure on the same numbers",
   "code": r'''# files per field: 7 -> 2
# median time to add a field: 3 hours -> 40 minutes
# core test runtime: unchanged at 200ms''',
   "lang": "bash"},
  {"step": "Write the rule down, so the decision is not re-litigated by the next conference talk",
   "code": r'''# this service is a form over a table: entities for the rules, direct queries
# revisit if the rules grow beyond validation or start changing independently''',
   "lang": "bash"}],
 "failures": [
  {"what": "The team nearly reverted everything, including the part that was working",
   "why": "The complaints were about the ceremony, which was the repository and use case per table, and the discussion treated the whole pattern as one thing. The validations in plain objects with fast tests were the part that had reduced bugs, and they were almost removed with the rest.",
   "fix": "The two parts were separated: the rules stayed as tested plain objects, the per table layers were deleted, and the measurement showed the change cost falling while the core tests stayed fast."},
  {"what": "A new engineer added a rule in the controller because the layers made the right place unclear",
   "why": "With a repository and a use case per table, there was no obvious home for a rule that spanned two tables, so it went wherever the data was. The structure had produced indirection without a clear owner for behaviour.",
   "fix": "One rule, one function, one place, named after the business concept, and a test beside it. The structure now has fewer layers and a clearer answer to where a rule goes."},
 ],
 "question": "What would have to change about this application for the full structure to be worth its cost?",
}]
PROJECTS = [
 {"title": "Extract one rule into a tested core",
  "brief": "Take a rule that currently needs a database to test and make it a function with fast tests, then delete the duplicate implementations.",
  "time": "A weekend.",
  "stack": "The existing application, a test runner, the database.",
  "steps": [
   {"text": "Find every copy of the rule, including the ones in SQL and triggers.",
    "code": r'''rg -n 'discount|surcharge' --type sql --type py --type ts | grep -v test''',
    "lang": "bash"},
   {"text": "Write the rule as a function with explicit inputs and no framework types.",
    "code": r'''def discount_for(months_of_history: int, plan: str) -> Decimal: ...''',
    "lang": "python"},
   {"text": "Test the cases that were wrong before, and the boundaries.",
    "code": r'''@pytest.mark.parametrize("months,plan,expected", [...])
def test_discount(months, plan, expected): ...''',
    "lang": "python"},
   {"text": "Supply the inputs through a port, and delete the other implementations.",
    "code": r'''class CustomerHistory(Protocol):
    def months(self, customer_id: str) -> int: ...''',
    "lang": "python"},
  ],
  "done": ["Every copy of the rule found", "One function with explicit inputs", "Tests for the previous failures and the boundaries",
           "The duplicate implementations deleted", "Test runtime measured before and after"],
  "learn": "That the value of the boundary is a fast test on a business rule, and everything else is bookkeeping."},
 {"title": "An import check with a ratchet",
  "brief": "Add a dependency rule to an existing codebase that has hundreds of violations, without stopping the team.",
  "time": "An evening.",
  "stack": "An import linter for the language, CI, git.",
  "steps": [
   {"text": "Define the layers and the direction, in the tool's own vocabulary.",
    "code": r'''[importlinter:contract:clean]
type = layers
layers = app.infrastructure, app.adapters, app.application, app.domain''',
    "lang": "ini"},
   {"text": "Generate the baseline, so the current violations do not block anything.",
    "code": r'''lint-imports --baseline .importlinter.baseline    # 312 violations recorded''',
    "lang": "bash"},
   {"text": "Make the count a ratchet: it may fall, never rise.",
    "code": r'''# CI fails if the violation count increases by even one''',
    "lang": "bash"},
   {"text": "Fix one in the same pull request, so the mechanism is visibly working.",
    "code": r'''# 312 -> 311, and the diff shows the import moved behind a port''',
    "lang": "bash"},
  ],
  "done": ["A layers contract", "A baseline of current violations", "CI that fails on an increase", "One violation fixed in the same change"],
  "learn": "That a rule nobody checks decays at the first deadline, and a ratchet lets an old codebase adopt one without a rewrite."},
 {"title": "A use case with two entry points",
  "brief": "Make one operation callable from HTTP and from a queue, with the same core and no framework types inside it.",
  "time": "A weekend.",
  "stack": "The application, an HTTP framework, a queue client.",
  "steps": [
   {"text": "Define the command from what the operation needs, not from the request shape.",
    "code": r'''@dataclass(frozen=True)
class PlaceOrderCommand:
    customer_id: str
    lines: list[Line]''',
    "lang": "python"},
   {"text": "Write the use case against the command and its ports.",
    "code": r'''class PlaceOrder:
    def __init__(self, repo: Orders, publisher: EventPublisher): ...
    def execute(self, cmd: PlaceOrderCommand) -> str: ...''',
    "lang": "python"},
   {"text": "Add the HTTP controller that converts a request into the command.",
    "code": r'''@app.post("/orders")
def post_order(request):
    return {"order_id": place_order.execute(to_command(request))}''',
    "lang": "python"},
   {"text": "Add the queue consumer that calls the same use case.",
    "code": r'''def on_message(msg):
    place_order.execute(PlaceOrderCommand(**msg["payload"]))''',
    "lang": "python"},
   {"text": "Add the import check that keeps the framework out of the core.",
    "code": r'''# application may not import fastapi, flask, sqlalchemy''',
    "lang": "bash"},
  ],
  "done": ["A command shaped by the operation", "A use case with ports and no framework types", "An HTTP controller",
           "A queue consumer using the same use case", "An import check in CI"],
  "learn": "That the second entry point is the test of the boundary, because a core that needs the framework cannot have one."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "debugging", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "The dependency rule: the one rule everything follows": {
  "svg": chain([
   {"t": "Entity", "s": "a rule that would hold without the application", "f": "fails here: the entity carries an ORM base class, so the rule needs a database"},
   {"t": "Use case", "s": "one operation, orchestrating entities and ports", "f": "fails here: the use case takes the framework's request object"},
   {"t": "Port", "s": "an interface declared by the inner layer", "f": "fails here: the interface is declared by the adapter, so the direction is reversed"},
   {"t": "Adapter", "s": "the implementation: SQL, HTTP, a queue client", "f": "fails here: the adapter returns a query builder, so filtering leaks into the core"},
   {"t": "Framework", "s": "wiring, configuration, routing", "f": "fails here: the framework is imported by everything, and nothing is replaceable"},
   {"t": "Check", "s": "an import test that fails the build on a violation", "f": "fails here: no check, so the rule holds until the first deadline"},
  ]),
  "caption": "The dependency rule in practice, and the six imports that break it.",
  "steps": steps(
   ("Entity", "holds the rules that would be true even if the application did not exist", "a plain object with methods and no framework types", "an entity that extends the ORM base carries a table name and a session, so the rule cannot be tested or changed without a database"),
   ("Use case", "orchestrates one application operation against entities and ports", "a class with an execute method taking a command", "a use case that takes the framework's request reads headers and returns a response, and the core now depends on the web layer"),
   ("Port", "is an interface the inner layer declares for something it needs from outside", "a protocol with the operations the use case requires", "an interface declared by the adapter and imported by the core inverts the direction, which is the same violation with better names"),
   ("Adapter", "implements the port against a real system, and is where the messy details live", "a class with SQL, HTTP or queue code", "an adapter that hands back a query builder lets the caller compose SQL, so the query logic migrates back into the core"),
   ("Framework", "wires everything at the edge and is the only place that knows all the layers", "an application factory with the dependency injection", "when the framework is imported throughout, an upgrade touches the whole codebase, which is the cost the inversion exists to avoid"),
   ("Check", "turns the rule from a convention into a constraint", "an import contract in CI, with a baseline that can only shrink", "without it the boundary survives until the first deadline, and then one convenient import makes every later one defensible"),
  ),
 },
 "What the boundary buys: a core that tests without a database": {
  "svg": chain([
   {"t": "Command", "s": "what the operation needs, and nothing else", "f": "fails here: the command is the request body, so the core inherits the transport"},
   {"t": "Use case", "s": "the rules, applied in one place", "f": "fails here: the rule lives in the database, and the use case only passes data through"},
   {"t": "Ports", "s": "interfaces for storage, messaging, time", "f": "fails here: time is read from the clock inside the rule, so the test is flaky"},
   {"t": "In memory test", "s": "a fake implementation, asserting the rule", "f": "fails here: the fake is a database emulator, and the test is slow again"},
   {"t": "Adapter test", "s": "a smaller suite against real infrastructure", "f": "fails here: the adapter is never tested, so the mapping is only proven in production"},
   {"t": "Ratio", "s": "many fast core tests, few slow integration tests", "f": "fails here: the ratio is inverted, so the suite is slow and the rules are under tested"},
  ]),
  "caption": "Why the boundary makes testing cheap, and where that stops being true.",
  "steps": steps(
   ("Command", "is defined by the operation, so the core has no dependency on how it arrived", "a plain data object with the fields the use case reads", "a command that is the HTTP request body drags the framework type into the core and makes a second entry point impossible"),
   ("Use case", "is where the rules are applied, and it should contain them rather than pass them to the database", "the orchestration, and the entity methods it calls", "when the rule lives in a stored procedure, the use case is a pass through and the test proves nothing about the rule"),
   ("Ports", "abstract the things the core cannot own: storage, messaging, and the clock", "small interfaces with domain vocabulary", "a rule that reads the system clock directly is untestable at a boundary, which is why time is a port like any other"),
   ("In memory test", "runs the rule in milliseconds and asserts a business outcome", "a test with fakes and an assertion about the domain", "a fake that emulates SQL semantics is a second database to maintain, and the test suite slows down to the speed of the thing it replaced"),
   ("Adapter test", "checks the mapping against the real system, which is where the remaining bugs live", "a small integration suite per adapter", "without it the mapping between entity and row is proven only in production, where a wrong column type is an incident"),
   ("Ratio", "is the measure of whether the structure is doing its job", "hundreds of core tests, a handful of integration tests", "an inverted ratio means the suite is slow and the rules are tested through the database, which is the situation the boundary was meant to end"),
  ),
 },
}}

VIDEOS = {
 "The dependency rule: the one rule everything follows": {
  "id": "o_TH-Y78tt4", "title": "The Principles of Clean Architecture by Uncle Bob Martin",
  "channel": "NorfolkDevelopers", "length": "1:13:23", "views": "592,226",
  "why": "The author presenting the idea himself, including the dependency rule and why the arrows point inward. An hour and a quarter, and it is the primary source for everything else on this page.",
 },
 "Layers: entities, use cases, adapters, frameworks": {
  "id": "1OLSE6tX71Y", "title": "Understand Clean Architecture in 7 Minutes",
  "channel": "Amichai Mantinband", "length": "7:01", "views": "232,325",
  "why": "Seven minutes that name the four layers and show what belongs in each, which is the vocabulary this concept needs. The most efficient introduction here.",
 },
 "What the boundary buys: a core that tests without a database": {
  "id": "TQdLgzVk2T8", "title": "The Beginner's Guide to Clean Architecture",
  "channel": "Milan Jovanović", "length": "13:19", "views": "99,290",
  "why": "Frames the pattern around testability and the cost of framework coupling, which is the argument that actually persuades a team. Practical, and it shows the trade rather than selling the structure.",
 },
 "Clean, onion and hexagonal: the same idea, different drawings": {
  "id": "JubdZIdLQ4M", "title": "Hexagonal, Onion & Clean Architecture",
  "channel": "Drawing Boxes", "length": "4:30", "views": "108,101",
  "why": "Four and a half minutes that put the three names side by side and show they are one idea, which settles the argument quickly. The clearest short comparison I found.",
 },
 "A real project: where the code actually goes": {
  "id": "fe4iuaoxGbA", "title": "Clean Architecture Project Setup From Scratch With .NET 7",
  "channel": "Milan Jovanović", "length": "12:01", "views": "198,358",
  "why": "Builds the folder structure and the wiring in a real project, which is where the pattern stops being a diagram. .NET, and the layering and wiring transfer.",
 },
 "The violations that creep in, and how they start": {
  "id": "vfy--b1PsKI", "title": "The Dependency Rule Violation Hiding in your Domain Model",
  "channel": "Green Tea Coding", "length": "10:23", "views": "2,148",
  "why": "Takes one specific violation in a domain model and shows how it gets there, which is more useful than another overview. A small channel, and it is the only video here about decay rather than design.",
 },
 "Enforcing it: the architecture test that fails the build": {
  "id": "On4gcisTCcE", "title": "Stop Clean Architecture Violations in C#! Automate Architecture Tests with NetArchTest",
  "channel": "Vaishnav Engineering", "length": "1:00", "views": "36",
  "why": "One minute on automating the rule so a violation fails the build, which is the part that decides whether the structure survives. Thirty six views, so effectively private, and it is the only enforcement video I found.",
 },
 "When clean architecture is overkill": {
  "id": "u1CBow_qGyQ", "title": "Stop Confusing These 3 Architectures! Clean vs Onion vs N-Tier",
  "channel": "DotNetMastery", "length": "13:46", "views": "5,993",
  "why": "Explains where the three shapes differ and where a layered design is the honest answer, which is the sceptical half of this page. A small channel, and the comparison keeps the pattern in proportion.",
 },
}
