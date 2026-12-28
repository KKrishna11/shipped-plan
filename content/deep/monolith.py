# -*- coding: utf-8 -*-
"""Deep page: Monolith."""

from diagrams import chain, steps

PAGE = {
 "title": "Monolith",
 "standfirst": "A monolith is one deployable unit that contains several things. That is the whole definition, and it says nothing about whether the code inside is well organised. The argument that matters is not monolith against microservices. It is whether the boundaries inside your system are real, and what it costs to enforce them.",
 "what": {
  "plain": "A monolith is a single application: one build, one process, one deploy, one database. Inside it there are modules or packages, and the quality of the system depends on whether those modules are allowed to call each other freely. The modular monolith is the middle position: one deployable, but with explicit module boundaries, no cross module access to internals, and ideally separate schemas. Microservices take the same boundaries and add a network, a separate deploy and a separate database between them, which makes the boundary enforceable and every call fallible.",
  "picture": "A team of six runs a Rails application with 400,000 lines of code. It deploys three times a day, the test suite takes nine minutes, and a new engineer is productive in a week. A consultant suggests microservices for scalability. Two years later there are eleven services, a service mesh, a distributed tracing bill, and an incident where a checkout fails because one service's clock is four seconds off. The application never needed the network. It needed the boundaries, and it could have had them inside one deploy.",
  "aside": "The mental model that makes this page useful: a boundary is only real if crossing it is expensive. In a monolith the cost is a code review rule and a compiler or linter; in microservices it is a network call. Both are ways of making the crossing expensive, and both can be done badly.",
 },
 "why": {
  "problem": "Every system grows, and growth means more people touching more code. The question a monolith answers badly is coordination: if everyone deploys together, everyone waits for everyone. The question microservices answer badly is operations: if everything is a network call, everything can fail independently and you now own distributed tracing, retries, versioning and a fleet of deployments. The reason the debate never ends is that both are answering a real problem, and the right answer depends on which problem you actually have.",
  "before": "Before service oriented architecture, the monolith was simply how software was written, and the failures were the ones everyone knows: a shared database where any query could touch any table, a codebase where a change to one feature broke another, and a release that required three teams to agree. The microservice movement was a response to those failures, and the modular monolith movement is a response to the response: the boundaries were the point, and the network was the expensive way to enforce them.",
  "aside": "In an interview, the answer that lands is about coupling and deployment, not about size. A monolith is not a big program. It is a program where a change to one thing can require deploying everything, and the person who can say why that is the cost, and how to reduce it without a network, has thought about it properly.",
 },
 "concepts": [
  {"name": "What a monolith is, and what it is not",
   "body": r"""A monolith is a single deployable artefact that contains more than one bounded context. It is not a synonym for bad code, a single file, or a lack of structure. Plenty of monoliths are well factored, with modules, interfaces and tests per module; plenty of microservice estates are distributed spaghetti where every service reaches into three others.

The useful distinction is coupling, not size. Can you change the pricing rules without touching checkout, and can you tell whether you broke it? A monolith where both answers are yes is a good system with a single deployment, which is a respectable engineering choice and the default most products should start from. The size of the codebase tells you almost nothing: a 200,000-line monolith with real module boundaries is easier to change than twelve services that share a database.

A worked case: two systems of similar size, one where a pricing change touches three files and runs a module's tests in seconds, and one where the same change requires a full build, a shared staging slot and a release train. The difference is the boundary discipline, not the deployment unit. The mistake this prevents: reading "monolith" as a diagnosis and starting a rewrite when the actual problem was that nobody had drawn a boundary.""",
   "code": r'''# a monolith with real modules: one deploy, explicit boundaries
app/
  catalog/          # public interface: catalog/api.py
    api.py          # the only thing other modules may import
    _internal/      # everything else is private by convention
  pricing/
    api.py
    _internal/
  checkout/
    api.py
    _internal/

# the rule: checkout imports catalog.api, never catalog._internal''',
   "lang": "bash"},
  {"name": "The deployment unit is the real difference",
   "body": r"""The one property that separates a monolith from a service architecture is what must be released together. In a monolith, a change to pricing and a change to checkout ship in the same release, so one rollback undoes both and one bad commit blocks both. That is the cost, and it is a coordination cost rather than a technical one: it appears when more than one team needs to ship on its own schedule.

Everything else people attribute to monoliths is either solvable inside one deploy or a consequence of this single fact. Scaling is solvable by running more copies of the same artefact; language choice is a real constraint but rarely the binding one; reliability is a function of how the process fails, not of how many processes there are.

A worked case: three teams on one deploy, where the release train waits for the slowest team every Thursday. The measurable symptom is lead time, not latency: a one-line change waits days for a slot. The mistake this prevents: arguing about architecture in the abstract when the concrete question is whether a team can ship without asking another team's permission, and whether that is worth the cost of splitting.""",
   "code": r'''# the monolith's release: everything, together
git tag v2026.12.20 && ./deploy.sh v2026.12.20
# pricing fix + checkout feature + a schema migration in one artefact
# rollback reverts all three

# the service version: independently
kubectl set image deploy/pricing pricing:v1.4.2
kubectl set image deploy/checkout checkout:v2.9.0''',
   "lang": "bash"},
  {"name": "Modular monolith: boundaries without a network",
   "body": r"""A modular monolith keeps one deployment and makes the modules real: each has a public interface and private internals, modules talk through those interfaces rather than through each other's tables, and the build enforces it. The enforcement is what distinguishes it from a well-intentioned folder structure, because a boundary that is not checked is a boundary that will be crossed on the first deadline.

The tools exist in every ecosystem: a module system or an architecture test in Java, an import linter in Python, a path restriction in the TypeScript compiler or a lint rule, a package boundary with a private visibility in Go. The rule they enforce is the same: module A may import module B's public surface and nothing else, and no module reads another's tables.

A worked case: an orders module that exposes a service interface and a published view, a billing module that calls the interface, and a build step that fails when billing imports anything from orders' internal namespace. The mistake this prevents: the folder structure that looks modular and is not, which is what most people mean when they say the modular monolith approach did not work for them.""",
   "code": r'''# Python: enforce the boundary with an import linter in CI
# .importlinter
[importlinter]
root_package = app

[importlinter:contract:layers]
name = Modules may not import each other's internals
type = forbidden
source_modules = app.checkout
forbidden_modules = app.pricing._internal, app.catalog._internal''',
   "lang": "ini"},
  {"name": "The same app built both ways, and what actually changed",
   "body": r"""Building one application as a plain monolith and as a modular monolith isolates what the boundary work buys, because the application logic does not change. What changes is where the seams are: an explicit interface per module, a rule that nobody reaches into another module's tables, and a test that fails when someone does.

The measured difference is in change cost rather than runtime. How many files does a typical feature touch, how many tests run, how often does a change in one module break a test in another, and how long does a new engineer take to find where a behaviour lives. Those numbers are the ones to bring to an architecture argument, because they are what the design is supposed to improve and they can be counted before and after.

A worked case: the same feature implemented both ways, where the modular version touched four files in one module and the plain version touched eleven across three, with no difference in response time. The mistake this prevents: arguing from benchmarks. Runtime differences between the two shapes are usually noise, and the argument that wins is about how many people have to agree before a change ships.""",
   "code": r'''# the measurement that decides the argument
# files touched per feature (last 20 features): monolith 7.4, modular 3.1
# cross module test failures per week: 11 -> 2
# deploy frequency and lead time: unchanged, which is the point''',
   "lang": "bash"},
  {"name": "Why a large company rejects microservices",
   "body": r"""The interesting case is not a small team choosing a monolith; it is a company with the engineering budget for anything choosing one. The reason is usually the same: their scaling problem was never the application. A modular monolith on a modern runtime, with a shared-nothing database layer and good caching, handles enormous traffic, and the team keeps one deployment, one debugger and one trace.

What such a company optimises is coordination and operational surface, which are the costs that grow with the number of deployables rather than with request volume. The trade they accept is that boundaries must be enforced in code rather than by a network, and that a genuinely independent scaling need has to be handled inside the process or extracted deliberately.

A worked case: a retailer running its storefront as one deployable with enforced modules, extracting only the search index and the media pipeline, because those two had a different scaling curve and different failure modes. The mistake this prevents: copying a large company's public architecture story without its headcount. The pattern that works at three hundred engineers is often the one that sinks a team of eight.""",
   "code": r'''# the shape that scales inside one deploy
# 1. stateless application processes, many of them, behind a load balancer
# 2. a database per module inside one cluster, or schemas with no cross access
# 3. background jobs as a separate process from the same codebase
# 4. caches at the edges, not inside the modules

# the number that matters is not requests per second, it is deploys per day
# per team, and a monolith can do many if the pipeline is good''',
   "lang": "bash"},
  {"name": "When the monolith becomes the problem",
   "body": r"""A monolith is the problem when the deployment unit becomes a coordination unit that people cannot work around. The symptoms are specific and none of them is code size: two teams block each other on a release, a change to one area requires the whole test suite and a shared release train, a single failing test in an unrelated module stops everyone, and rolling back one team's change reverts another's.

Those symptoms point at two possible fixes, and their order matters. The cheaper one is to fix the pipeline and the boundaries: per-module test selection, a faster build, enforced module interfaces, feature flags so a half-finished change can ship dark. The expensive one is to split the deployment. Splitting first, before the pipeline and boundaries are healthy, produces the same coordination problems plus a network.

A worked case: a team that reduced a 40-minute suite to 6 minutes with affected-module test selection and shipped independently the same week, without splitting anything. The mistake this prevents: treating a split as the fix for a slow pipeline, when the split multiplies the pipeline by the number of services.""",
   "code": r'''# the symptoms, as measurements rather than opinions
# lead time for a one line change: 3 days (target 1 day)
# deploys per week per team: 0.4, blocked on a shared release train
# flaky tests shared across modules: 14, each blocking everyone
# rollbacks that reverted another team's change: 3 last quarter''',
   "lang": "bash"},
  {"name": "Making the modules real: enforcement and the database",
   "body": r"""The boundary that survives is the one the build checks and the database respects. Two rules do most of the work. No module reads another module's tables: it calls the interface, or it reads a view the owning module publishes, which keeps the option of a later split without a data migration. And no module imports another's internals: enforced by an architecture test that runs on every pull request, so the boundary is a failing build rather than a review comment.

The third rule is about transactions. A monolith tempts you to wrap two modules in one transaction, and that coupling is exactly what makes a later split painful, because the two modules now share an atomicity requirement that a network cannot provide. Keep a transaction inside one module's aggregate, and let cross-module effects go through an event or a compensating step.

A worked case: a billing module that reads orders through a published view and never joins to the orders tables, so the day it moved out, the data came with it and nothing else changed. The mistake this prevents: a shared schema with joins across modules, which is the single thing most likely to turn a planned extraction into a rewrite.""",
   "code": r"""-- the rule: a module reads its own tables, or a view its owner publishes
CREATE SCHEMA orders;
CREATE SCHEMA billing;

CREATE VIEW billing.order_totals AS          -- the published surface, owned by orders
  SELECT id, total_cents, currency FROM orders.orders WHERE status = 'paid';

GRANT USAGE ON SCHEMA billing TO app_billing;
GRANT SELECT ON billing.order_totals TO app_billing;
-- and nothing on orders.orders: a query against it fails in CI, not in review

-- the architecture test that keeps it true (Python: import-linter)
-- [importlinter:contract:modules]
-- name = modules do not reach into each other
-- type = forbidden
-- source_modules = billing
-- forbidden_modules = orders.internal""",
   "lang": "sql"},
  {"name": "The honest comparison: performance, cost and team shape",
   "body": "The performance argument is usually weaker than people assume. A monolith avoids network hops and serialisation, so a request that would cross three services is one function call, and a benchmark of the same logic in both shapes typically shows the monolith faster at the median and dramatically simpler at the tail, because there is no partial failure to reason about. What microservices buy is independent scaling of one hot component, independent deploys, and a hard boundary that a team cannot accidentally cross. What they cost is a network, a deployment pipeline per service, versioning between services, distributed tracing, and an on call rotation that now includes the mesh. Both are legitimate, and the deciding inputs are team count, deploy frequency and whether one component genuinely needs different scaling.",
   "code": r'''# the comparison, in the terms that actually decide it
# latency:      monolith avoids ~1-3ms per internal hop
# tail latency: monolith has no partial failure; services do
# scaling:      services scale one component; monolith scales the whole app
# deploy:       monolith ships together; services ship alone
# operations:   monolith 1 pipeline; services N pipelines + discovery + mesh
# the input that decides: how many teams need to ship independently''',
   "lang": "bash"},
  {
           'name': "The big ball of mud failure mode",
           'body': r"""The big ball of mud is what a monolith becomes when no boundary is ever enforced: every module can reach every table, every class can call every other class, and the dependency graph has cycles in it. The symptoms are recognisable long before anyone reads the code. A small change requires reading five unrelated areas. Two features in different parts of the product cannot be worked on at the same time because they touch the same class. Nobody can say which code owns a rule, so it exists in three places and they disagree. The build takes long enough that people batch changes.

The cause is never a single decision. It is a series of reasonable ones: a deadline met by calling into another module's internals, a query written against a table because the interface did not exist yet, a shared "utils" package that grows without limit. Each one is cheaper than the alternative at the moment it is made, which is why the failure mode is so common and why it needs an automated check rather than good intentions.

A worked case: a codebase where the orders table was read by six modules, so the first extraction attempt needed a data migration and a rewrite of all six. The mistake this prevents: concluding that monoliths are the problem. The problem is unenforced boundaries, and a microservice estate with the same habits is harder to fix, not easier.""",
           'code': r"""# the symptoms are measurable before anyone refactors
$ find . -name '*.py' | xargs grep -l "from utils" | wc -l        # 61 files, one shared blob
$ python -m importlinter                                          # 0 contracts, so 0 boundaries
$ ls app/modules                                                   # folders, not modules

# the cycles, which are the part that makes change expensive
orders.service -> billing.service -> orders.service

# the first three contracts, added in this order
[importlinter:contract:1]
name = no module imports another module's internals
type = forbidden
source_modules = orders, billing, catalog
forbidden_modules = orders.internal, billing.internal, catalog.internal

# then: no shared "utils" as a dependency of everything
# then: no module reads another module's tables (checked in CI against the database)""",
           'lang': "bash",
  },
  {
           'name': "Internal events for decoupling",
           'body': r"""An internal event is a way for one module to announce that something happened without knowing who cares. Orders publishes OrderPlaced, billing listens and creates an invoice, notifications listens and sends a receipt. The modules do not import each other, the dependency points at the event rather than at the handler, and adding a fourth listener requires no change to orders.

Inside one process the event is a function call with a small dispatcher, which is the cheapest possible decoupling: no network, no serialisation, no partial failure. The two disciplines that keep it from becoming a hidden dependency graph are a naming rule and a transaction rule. Events are named in the past tense for facts that already happened, not in the imperative for commands, because a command sent through an event bus is a call with extra steps. And the event is published after the write commits, or dispatched in a way that a rollback cancels it, otherwise a listener acts on an order that never existed.

A worked case: OrderPlaced published after the transaction commits, three listeners in three modules, and a test per listener that constructs the event directly. The mistake this prevents: using events to avoid defining an interface. When every module both publishes and listens, nobody can answer "what happens when an order is placed" without searching the whole codebase.""",
           'code': r"""# orders module: publish a fact, after the commit, and know nothing about listeners
def place_order(cmd) -> OrderId:
    with uow.transaction():
        order = Order.create(cmd)
        uow.orders.add(order)
    uow.commit()
    events.publish(OrderPlaced(order_id=order.id, total_cents=order.total_cents))
    return order.id

# billing module: listens, and never imports orders
@events.on(OrderPlaced)
def create_invoice(event: OrderPlaced) -> None:
    invoices.create(order_ref=event.order_id, amount_minor=event.total_cents)

# notifications module: the same event, no change to orders
@events.on(OrderPlaced)
def send_receipt(event: OrderPlaced) -> None:
    mailer.send_receipt(event.order_id)

# past tense for facts. An event named CreateInvoice is a command wearing a hat,
# and a command through a bus is a direct call with extra steps.""",
           'lang': "py",
  },
  {
           'name': "Monolith-first approach",
           'body': r"""Monolith-first means starting with one deployable and one database, with modules drawn inside it, and extracting a service only when a specific pressure justifies it. The pressures are few and recognisable: a component needs a different scaling curve, a different release cadence, a different runtime or language, or a compliance boundary that requires separation. Anything else is usually a coordination problem that a better pipeline and clearer modules fix more cheaply.

The extraction is cheap when the module was already a module. If the code was reachable only through an interface and read data only through a published view, moving it out is a deployment change plus a call across a network. If it reached into tables and internals, the extraction is a rewrite with a data migration, which is the cost people discover halfway through.

A worked case: an image pipeline extracted because it needed GPUs and a queue, while the checkout stayed in the monolith because its scaling matched the rest. The mistake this prevents: starting with services because the team expects to grow. The architecture you need at eight engineers is usually not the one you would design for eighty, and the one for eighty is expensive to carry at eight.""",
           'code': r"""# the decision, written down per candidate, not as a principle
component        pressure                                   decision
checkout         same scaling as the rest, one team         stays in the monolith
image pipeline   GPU workers, queue, different runtime      extract (already a module)
search           different scaling curve, own index         extract
pricing          one team, high change rate                 stays; enforce the module boundary
reporting        read-only, different SLA                   read replica first, extract only if that fails

# the precondition for a cheap extraction, checked before deciding:
#   reachable only through an interface        yes / no
#   reads data only through a published view   yes / no
#   no shared transaction with another module  yes / no""",
           'lang': "text",
  },
  {
           'name': "The distributed monolith anti-pattern",
           'body': r"""A distributed monolith has the deployment shape of microservices and the coupling of a monolith, which is the worst combination available: you pay for the network, the pipelines and the distributed tracing, and you keep the coordination. The signs are specific. Several services must be deployed together for any change to work. They share a database or a schema, so a column rename is a multi-service migration. A request crosses five services synchronously, so the p99 is the sum of five p99s and any one of them can fail the whole call.

The usual cause is splitting by layer rather than by capability: an orders service, a payments service and a notifications service that all need the same order data, so each reads the same tables and each must change when the order changes. Splitting by capability would have put the order, its payment state and its notification preferences in one place, with one owner.

A worked case: three services sharing one schema, a release train that deployed all three together, and a rollback that had to be done in a fixed order. The mistake this prevents: measuring the architecture by the number of services. A distributed monolith has more services than a modular monolith and less ability to change.""",
           'code': r"""# the signs, from the outside
deploy:        orders, billing, notify  -> released together, every time
database:      one schema, three services with write access
call graph:    api -> orders -> billing -> ledger -> notify   (all synchronous)
rollback:      reverse order, or the data is inconsistent

# what it costs, in one number
p99(api) = p99(orders) + p99(billing) + p99(ledger) + p99(notify)   # 40 + 60 + 50 + 30 ms
# and any one of the four failing fails the request

# the split that would have avoided it: by capability, not by layer
#   ordering   (order + its payment state + its notification preferences)
#   ledger     (the money, its own data, no shared tables)
#   delivery   (notifications, fed by events, never called synchronously)""",
           'lang': "text",
  },
  {
           'name': "Deployment risk and blast radius",
           'body': r"""In a monolith every deploy carries every team's change, so the blast radius of one bad commit is the whole product. That is not a reason to split; it is a reason to make the deploy small and reversible. The practices that do it are unglamorous and they compound: trunk-based development with short-lived branches, so a release is a handful of changes rather than forty; feature flags, so code can ship dark and be enabled separately from the deploy; a canary instance or a small traffic slice, so a bad change is seen by one percent before everyone; and a rollback that is a single command and has been rehearsed.

Database changes need their own discipline because they are the part a rollback cannot undo. Expand and contract: add the new column nullable and dual-write, migrate reads, then remove the old column in a later release. A migration that drops or renames in the same release as the code change makes the rollback impossible at exactly the moment you need it.

A worked case: a release train of forty changes replaced by daily deploys of one or two, with flags for anything user-visible, and a rollback that took ninety seconds. The mistake this prevents: a Thursday release of everything, where a regression is unattributable because forty changes went out together and the fastest fix is another deploy of unknown effect.""",
           'code': r"""# the deploy, in the order that keeps the rollback possible
1. migration: add the new column, nullable, no default rewrite
2. deploy:    code writes both columns, reads the old one
3. backfill:  batches, resumable, idempotent
4. deploy:    code reads the new column
5. later:     drop the old column, in its own release

# the flags that decouple shipping from enabling
if (flags.enabled('new-pricing-engine', tenant)) { total = pricingV2(order); }  # dark until enabled
# and a canary that takes 1% before the rest
# rollback: one command, rehearsed, and never blocked by a migration in the same release""",
           'lang': "text",
  },
  {
           'name': "Observability",
           'body': r"""One process makes observability cheap, and most monoliths waste it. A single request produces one trace with every module's span in it, one log line can carry the request id and the user id, and there is no context propagation to configure. The gap is usually attribution: the metrics are per endpoint and nobody can say which module got slower, so a regression in pricing looks like "the API is slow".

The fix is naming discipline. Log with the module as the logger name, so a log query can isolate one module. Emit metrics per route and per module operation, not only per endpoint. Record the time spent in each module's handler on the trace, so a slow request shows which of the five calls inside it was the slow one. None of this needs new infrastructure; it needs the names to be consistent.

A worked case: an endpoint whose p99 doubled, where the trace showed the time was in the tax module's calculation and not in the database, which turned a week of guessing into an afternoon's fix. The mistake this prevents: logging everything at info level so the useful line is buried, and measuring only the outer endpoint so the slow module is invisible until someone reads the code.""",
           'code': r"""# the names that make a monolith observable
logger:   "app.pricing.rules"        # module path, so one query isolates a module
span:     "pricing.calculate"        # a span per module operation, nested in the request
metric:   http_request_duration{route="/checkout", module="pricing"}

# one request, one trace, five spans, and the slow one is visible
POST /checkout                       420 ms
 |- orders.validate                   12 ms
 |- pricing.calculate                310 ms   <- the regression
 |- billing.reserve                   40 ms
 |- notify.queue                       3 ms

# and the log line that makes it searchable
# {"level":"warn","logger":"app.pricing.rules","request_id":"r-8f2","ms":310,"rule":"tiered"}

# the rule: every module logs under its own name and traces its own operation
# otherwise "the API is slow" is the only question the system can answer""",
           'lang': "text",
  },
 ],
 "worked": [
  {"title": "The shared database that made every change a negotiation",
   "problem": "A monolith has five modules and one schema. Every module queries every table. A change to the orders table requires a meeting with three teams, and a pricing bug turns out to have been caused by a query in the reporting module that nobody knew existed.",
   "steps": [
    {"text": "Map who reads and writes what, because the argument is not about code, it is about tables.",
     "code": r'''select table_name, count(distinct module) readers
from table_access_log group by 1 order by 2 desc;
-- orders        5 modules
-- order_items   4 modules
-- price_rule    3 modules''',
     "lang": "sql"},
    {"text": "Give each table one owning module, and publish a view for the readers.",
     "code": r'''create view orders.public_order as
  select id, customer_id, status, total_amount, created_at from orders.order;
grant select on orders.public_order to app_reporting;
revoke all on orders.order from app_reporting;''',
     "lang": "sql"},
    {"text": "Find the queries that reach into another module's table and move them behind the interface.",
     "code": r'''# the audit query, run in CI: any SQL referencing a table it does not own
rg -n 'from\s+(orders|pricing)\.' app/reporting/ | wc -l
# 23 before, 0 after''',
     "lang": "bash"},
    {"text": "Add the architecture test, so the boundary is enforced by the build rather than by memory.",
     "code": r'''# tests/test_boundaries.py
def test_reporting_does_not_import_orders_internals():
    assert not imports("app.reporting", "app.orders._internal")''',
     "lang": "python"},
    {"text": "Measure the change cost afterwards, which is the only evidence the work did anything.",
     "code": r'''# files touched per order-related feature: 6.2 -> 2.4
# cross module test failures per week: 9 -> 1''',
     "lang": "bash"}],
   "final": "A table access map, one owner per table with published views, twenty three cross module queries moved behind interfaces, and an architecture test that keeps them there."},
  {"title": "The release train that blocked four teams",
   "problem": "Four teams work in one monolith. Releases happen on Thursdays, everything goes together, and a failing test in one team's module holds the release for everyone. Lead time for a one line change is three days.",
   "steps": [
    {"text": "Measure what the release actually waits on, which is usually a small number of flaky tests and one migration.",
     "code": r'''# release blocked 6 of the last 8 weeks
# causes: 4 flaky integration tests (5 blocks), 1 migration conflict (1 block)''',
     "lang": "bash"},
    {"text": "Fix the flaky tests and quarantine the rest, which buys more than any architecture change at this stage.",
     "code": r'''# quarantine: run them nightly, not on the release gate
pytest -m "not flaky" --junitxml=report.xml
# and a ticket per quarantined test with an owner''',
     "lang": "bash"},
    {"text": "Make the migrations independent per module, so two teams can ship in the same week without ordering.",
     "code": r'''# one migration directory per module, applied in any order
migrations/orders/2026_12_20_add_status.sql
migrations/pricing/2026_12_20_add_rule.sql
# and a check that no migration touches another module's schema''',
     "lang": "bash"},
    {"text": "Ship on demand rather than on a train, because the train is the coordination cost, not the code.",
     "code": r'''# before: weekly release, 4 teams, 1 artefact
# after:  main is deployable, each merged change deploys
# lead time for a one line change: 3 days -> 4 hours''',
     "lang": "bash"},
    {"text": "Only then decide whether the deployment still needs splitting, with the numbers in front of you.",
     "code": r'''# after the pipeline fix: deploy frequency 4 teams x 6/week
# the coordination problem is gone; the monolith stays''',
     "lang": "bash"}],
   "final": "Flaky tests quarantined, migrations made per module, the release train replaced with deploy on merge, and a decision about splitting made with evidence rather than frustration."},
  {"title": "The microservice split that recreated the monolith's database",
   "problem": "A team splits a monolith into six services. A year later every service reads four tables from a shared database, a change to one table requires six deploys, and the system is slower than before because every request makes four internal calls.",
   "steps": [
    {"text": "Check the actual coupling, which is visible in the database rather than in the service diagram.",
     "code": r'''select table_name, count(distinct service) readers
from table_access_log group by 1 having count(distinct service) > 1;
-- 14 tables, each read by 2 to 6 services''',
     "lang": "sql"},
    {"text": "Pick one boundary that matters and make its data private, rather than splitting everything.",
     "code": r'''# pricing owns price_rule; everyone else calls GET /prices?sku=
# the other services lose their read grant, which is the enforcement''',
     "lang": "bash"},
    {"text": "Replace the synchronous chain with a published event where the caller does not need an answer.",
     "code": r'''# checkout publishes order.placed; the notification service consumes it
# instead of checkout calling notifications and waiting for a response''',
     "lang": "bash"},
    {"text": "Measure the result on the numbers that made you split, not on the architecture diagram.",
     "code": r'''# p99 checkout latency: 940ms -> 410ms
# services needed to change one table: 6 -> 1
# deploys per week: 9 -> 14''',
     "lang": "bash"}],
   "final": "One boundary made real with a private schema, a synchronous call replaced by an event, and the split justified by latency and deploy counts rather than by the diagram."},
  {"title": "The modular monolith that decayed into folders",
   "problem": "A team adopts a modular monolith. Two years later the modules exist as directories, every module imports every other, and a change to the pricing rules breaks a test in the catalog module. The architecture is blamed; the missing enforcement was the cause.",
   "steps": [
    {"text": "Count the imports that cross a module boundary, which quantifies the decay.",
     "code": r'''rg -n 'from app\.(pricing|catalog|orders)\.' app/ | wc -l
# 412 cross module imports, of which 287 reach into _internal''',
     "lang": "bash"},
    {"text": "Define the public interface per module, and make everything else private by naming.",
     "code": r'''# app/pricing/__init__.py exports only the interface
__all__ = ["quote", "PriceQuote"]

# app/pricing/_internal/ holds the rest, and the linter forbids importing it''',
     "lang": "python"},
    {"text": "Add the enforcement to CI, with a baseline so the existing violations do not block everything at once.",
     "code": r'''# import-linter with a baseline file of the 412 existing violations
# the rule: the count may never increase, and each PR must reduce it
lint-imports --baseline .importlinter.baseline''',
     "lang": "bash"},
    {"text": "Fix the worst boundary first, which is the one with the most traffic across it.",
     "code": r'''# pricing -> catalog: 118 imports, replaced by a call to catalog.api
# 287 internal imports -> 42 over three sprints''',
     "lang": "bash"},
    {"text": "Verify the decay has stopped by the metric that showed it.",
     "code": r'''rg -n 'from app\.(pricing|catalog|orders)\._internal' app/ | wc -l
# 287 -> 0, and CI fails if it goes up''',
     "lang": "bash"}],
   "final": "412 cross module imports counted, interfaces defined and internals made private, a CI baseline that ratchets down, and the largest boundary fixed first."},
 ],
 "mistakes": [
  {"title": "Confusing a monolith with unstructured code",
   "wrong": r'''# one package, everything imports everything, and it is called "the monolith"''',
   "right": r'''# modules with a public interface each, and an architecture test that enforces it''',
   "why": "A monolith is a deployment shape, not a code quality verdict. Teams that blame the monolith for coupling usually have a monolith whose modules were never real, and they split the deployment instead of fixing the boundary, which makes the coupling visible over a network and much more expensive. You find it as a service estate where services share a database. Define the interfaces, enforce them with a build check, and see whether the problem was the deployment or the code."},
  {"title": "Splitting services before fixing the pipeline",
   "wrong": r'''# the release train is slow, so we split into eight services''',
   "right": r'''# make main deployable, then decide whether the deployment unit is still the problem''',
   "why": "If a team cannot deploy one artefact quickly, they will not deploy eight quickly, they will deploy eight slowly and debug a network as well. The coordination cost usually comes from a flaky test suite, a shared migration and a manual release process, all of which are cheaper to fix than a distributed system. You find it as a split that did not improve lead time. Fix the pipeline first and re-measure, because sometimes the answer is that the monolith was never the problem."},
  {"title": "Letting modules share tables",
   "wrong": r'''select * from orders.order o join pricing.price_rule p on ...''',
   "right": r'''select * from orders.public_order o join pricing.public_price p on ...''',
   "why": "A shared table is a shared schema, and a shared schema is a boundary that does not exist: any module can change a column, and no module can change one safely. It is also what makes a later split a data migration project instead of a deployment change. You find it as a table with six readers in the access log. Give each table one owner, publish a view for the readers, and enforce it with a grant rather than a convention."},
  {"title": "One transaction across two modules",
   "wrong": r'''with db.transaction():        # writes pricing and orders together
    price = pricing.quote(sku)
    orders.create(customer, price)''',
   "right": r'''price = pricing.quote(sku)     # then orders records the quote it used
orders.create(customer, price)  # one module owns the transaction''',
   "why": "A transaction that spans two modules is the strongest possible coupling: the two cannot be deployed, scaled or extracted separately without breaking atomicity. It feels safe, which is why it spreads. You find it as a function that writes to two schemas in one transaction. Keep the transaction inside one module, pass the result across the boundary as a value, and if you truly need atomicity across modules, that is the signal those two modules are one."},
  {"title": "Choosing microservices for the scaling story",
   "wrong": r'''# we need microservices because we need to scale''',
   "right": r'''# we need to scale one component, so we split that component, or scale the app horizontally''',
   "why": "Most applications scale horizontally as a monolith long past the point where a team can operate a service estate, and the component that genuinely needs different scaling is usually one: a search index, a video transcoder, a report generator. Splitting everything to scale one thing buys a distributed system for a problem that a queue and a worker pool would have solved. You find it as a service architecture where every service has the same replica count. Split the component that needs it, and keep the rest together."},
 ],
 "interview": [
  {"q": "What is a monolith, precisely?",
   "a": "One deployable artefact containing multiple bounded contexts. It is a deployment shape, not a statement about code quality: a monolith can be well factored with enforced module boundaries, and a microservice estate can be a distributed mess. The property that defines it is what must be released together. A change to any part ships the whole artefact, which is a coordination cost that appears when more than one team needs its own schedule."},
  {"q": "When is a monolith the right choice?",
   "a": "When one team or a few teams own the system, when the deploy pipeline is fast and main is deployable, and when no component needs genuinely different scaling. Under those conditions the monolith is simpler to debug, cheaper to operate, and faster at the median because there is no network between components. The mistake is treating that as a permanent verdict: it is the right choice until the deployment unit becomes a coordination bottleneck that the pipeline and the module boundaries cannot fix."},
  {"q": "What makes a modular monolith different from a monolith with folders?",
   "a": "Enforcement. A modular monolith has a public interface per module, private internals, and a build that fails when someone crosses the line: an architecture test, an import linter, a module system, or a lint rule. Without that, the folders are a naming convention and the system decays into a monolith with folders, which is the failure everyone points at when they say the approach does not work. The boundary has to be a failing build rather than a code review comment."},
  {"q": "How do you know a monolith has become the problem?",
   "a": "When the deployment unit becomes a coordination unit people cannot work around. Concretely: lead time for a one line change is measured in days, deploys per week per team are near zero because everyone waits for a release train, a flaky test in an unrelated module blocks everyone, and a rollback of one team's change reverts another's. None of those is about code size or traffic. And the first fix is the pipeline and the module boundaries, not the deployment topology, because the same coordination problem follows you into a service estate."},
  {"q": "How do you enforce module boundaries in a language with no module system?",
   "a": "With a tool that reads the import graph and fails the build. In Python, import-linter with a forbidden-imports contract, plus a baseline so existing violations do not block everything at once and the count can only go down. In TypeScript, an eslint rule or path restrictions in the compiler. The second half is the database: a module may only read its own tables, plus views its owner publishes, enforced by grants rather than by convention. Code and data together are what make the boundary real."},
  {"q": "Would you ever split a monolith?",
   "a": "Yes, when one component needs independent scaling or a genuinely different deployment cadence, or when the number of teams exceeds what one release can coordinate even after the pipeline is fixed. Then I split one boundary at a time, starting with the one that causes the most pain, and I make its data private first because that is the part that is hard to undo later. What I would not do is split everything at once to solve a coordination problem that a better pipeline would have solved."},
  {"q": "What does microservices buy, honestly?",
   "a": "Independent deploys per team, a hard boundary nobody can accidentally cross, independent scaling for the one component that needs it, and the ability to use a different runtime where it earns its place. That is a real list, and for a company with dozens of teams and a mature platform it is worth the cost. The cost is a network between everything, a pipeline per service, versioning between services, distributed tracing, and an on call rotation that now includes service discovery and the mesh."},
  {"q": "How would you compare performance between the two shapes?",
   "a": "On the median and on the tail, separately, because they tell different stories. The median favours the monolith by the internal hop latency, a few milliseconds per call, which adds up on a request that fans out. The tail favours the monolith much more, because there is no partial failure: no service that is up but slow, no retry storm, no timeout that produces a fallback nobody tested. A benchmark of the same logic both ways usually shows the monolith faster, and the reason to choose services anyway is team autonomy, not throughput."},
  {"q": "How do you migrate a monolith towards services without a rewrite?",
   "a": "One boundary at a time, chosen by pain. First make the module's data private inside the monolith, so it owns its schema and other modules read a published view; that is the expensive part and it is reversible. Then move the module behind an interface that could be remote, and call it in process. Then, if the scaling or the deploy cadence actually demands it, move it out and replace the in process call with a network call. Each step is deployable, and the last step is the smallest one, which is the point."},
  {"q": "Design a system for a 200 person engineering org: would you choose a monolith?",
   "a": "Not one monolith, and not two hundred services. I would start with a small number of deployables aligned to the way teams are organised, which is usually five to fifteen, each internally a modular monolith with enforced boundaries and its own schema. The seams between them follow team ownership rather than technical layers, because the seam that matters is the one that lets a team ship without asking. Then the platform work that makes any of it viable: one pipeline pattern, tracing that follows a request across deploys, and a clear rule about which data belongs to whom. The worst outcome is the middle: a distributed system with a shared database, which has the costs of both."},
 ],
 "practice": [
  {"task": "Take a monolith and make one module's boundary real.",
   "good": "A public interface for the module and private internals behind it, with the import rule enforced in CI. A schema the module owns and a published view for its readers, with the grants changed so the old access fails. And the evidence: the cross module import count before and after, and a feature that used to touch six files now touching two."},
  {"task": "Measure whether your monolith is actually the problem.",
   "good": "Lead time for a one line change, deploys per week per team, the number of flaky tests that block the release, and the number of rollbacks that reverted another team's change. A list of the specific blockers rather than a feeling, and a decision written down: fix the pipeline, fix the boundaries, or split, with the number that justifies it."},
  {"task": "Split one component out of a monolith, with the data first.",
   "good": "The component's schema made private inside the monolith first, with other modules reading a view. Then the interface, then the extraction, with the network call replacing the in process one at the last step. And a before and after on the metrics that motivated the split: latency, deploy frequency, or the number of teams that must coordinate a change."},
 ],
 "next": [
  ["Simon Brown: modular monoliths and the C4 model", "https://simonbrown.je/"],
  ["Martin Fowler: monolith first, and the microservice premium", "https://martinfowler.com/bliki/MonolithFirst.html"],
  ["Sam Newman: monolith to microservices, and the seams to look for", "https://samnewman.io/books/monolith-to-microservices/"],
  ["Shopify engineering: the modular monolith and componentisation", "https://shopify.engineering/deconstructing-monolith-designing-software-maximizes-developer-productivity"],
 ],
}
COMPANY = [{
 "title": "A retailer that chose a modular monolith over services",
 "context": "A retailer with 14 engineers runs a Java application of 600,000 lines. It deploys weekly, deploys are stressful, and two teams block each other on the release. A consultant proposes microservices. The CTO asks for the cheapest thing that fixes the actual problem, which is that a change to one area cannot ship without the others.",
 "flow": [
  {"step": "Measure the blockers before choosing an architecture, because the blockers decide it",
   "code": r'''# lead time one line change: 4 days
# release blocked 5 of last 6 weeks by flaky tests
# 14 tables read by 3 or more modules''',
   "lang": "bash"},
  {"step": "Fix the pipeline first: main deployable, flaky tests quarantined, deploy on merge",
   "code": r'''# before: weekly train, manual approval, one artefact
# after:  deploy on merge to main, quarantined flaky suite nightly
# lead time: 4 days -> 6 hours''',
   "lang": "bash"},
  {"step": "Then make the module boundaries real, with interfaces, private schemas and an architecture test",
   "code": r'''[importlinter:contract:layers]
name = modules may not import each other's internals
type = forbidden
source_modules = app.checkout
forbidden_modules = app.pricing._internal, app.catalog._internal''',
   "lang": "ini"},
  {"step": "Move the one component that genuinely needs different scaling into its own process",
   "code": r'''# the search index rebuild: a worker pool reading the same codebase
# not a service, a separate deployment of one module, which is the cheap split''',
   "lang": "bash"},
  {"step": "Re-measure, and record the decision so it is not re-litigated next year",
   "code": r'''# lead time 6 hours, deploys 22/week, cross module test failures 1/week
# decision: stay a single deployable; revisit if two teams need daily independent releases''',
   "lang": "bash"}],
 "failures": [
  {"what": "The first attempt at modules was a folder reorganisation, and nothing changed",
   "why": "The modules were directories with no enforcement, so every module continued to import every other and to query every table. The team concluded that the modular monolith does not work, when what had not been tried was a boundary the build would reject.",
   "fix": "A public interface per module, an import-linter contract in CI with a baseline, and grants that stopped cross module table access. The cross module import count went from 412 to zero over three sprints, and the change cost per feature fell from six files to two."},
  {"what": "A release rollback reverted another team's feature and cost a day",
   "why": "The release was still a train carrying four teams' changes in one artefact, so reverting one bad change reverted all of them. The pipeline had improved but the release unit had not.",
   "fix": "Deploy on merge, with each change independently revertible, and migrations per module so two teams can ship in the same week without ordering. The monolith stayed one artefact; the release stopped being one event."},
 ],
 "question": "What would have to be true for you to split this application into services, and how would you know?",
}, {
 "title": "A team that split too early, and the way back",
 "context": "A startup with eight engineers splits its application into nine services at Series A, on the advice that it will need to scale. Two years later it has a service mesh, a tracing bill, three engineers spending most of their time on infrastructure, and a checkout path that fails when one service's clock drifts. The product is behind.",
 "flow": [
  {"step": "Measure what the architecture costs, in engineering time rather than in elegance",
   "code": r'''# 3 of 8 engineers on platform work
# 40 percent of incidents traced to inter service issues
# deploys: 9 services, 9 pipelines, 1 person who understands the mesh''',
   "lang": "bash"},
  {"step": "Find the services that share a database and a release cadence, because those are one thing pretending to be many",
   "code": r'''# checkout, cart, pricing, orders: one schema, four deploys
# every change touches three of them''',
   "lang": "bash"},
  {"step": "Merge those back into one deployable with real modules, keeping the network only where it earns its place",
   "code": r'''# merged: checkout + cart + pricing + orders -> one app, four modules
# kept as services: search (different scaling), media (different runtime)''',
   "lang": "bash"},
  {"step": "Keep the boundaries that were real, as modules with interfaces and an architecture test",
   "code": r'''# the merge is not a step backwards: the boundary moves from the network
# to a compiler, and the interfaces stay''',
   "lang": "bash"},
  {"step": "Re-measure on the same numbers, including the one that matters most",
   "code": r'''# engineers on platform work: 3 -> 0.5
# inter service incidents: 40% -> 8%
# feature lead time: 11 days -> 3 days''',
   "lang": "bash"}],
 "failures": [
  {"what": "The service estate was slower than the monolith it replaced, at the median and at the tail",
   "why": "A single page load fanned out to eleven internal calls, each with its own timeout and retry policy, and the retries amplified load during incidents. The team had measured throughput in a benchmark and never measured the request path end to end.",
   "fix": "Four services merged into one deployable, and the remaining calls given a single retry budget with circuit breakers. p99 for the checkout path fell from 1.4s to 380ms, and the retry storms stopped."},
  {"what": "Nobody could answer why a request was slow without three tools",
   "why": "Each service logged in its own format and only some propagated the trace context, so a slow request produced four log lines with no shared identifier and a trace that stopped at the first asynchronous hop.",
   "fix": "One structured log format with a trace id everywhere, context propagated through the queue, and a single tracing backend. Then the merge removed four of the hops, which was the larger win."},
 ],
 "question": "How would you decide, for each service, whether to merge it back or keep it separate?",
}]
PROJECTS = [
 {"title": "Enforce one module boundary in a monolith",
  "brief": "Take the messiest boundary in an existing application and make it real: an interface, private internals, and a build that fails when someone crosses it.",
  "time": "A weekend.",
  "stack": "The language's build tooling, an import linter or architecture test, the database.",
  "steps": [
   {"text": "Count the crossings first, so the change has a baseline.",
    "code": r'''rg -n 'from app\.pricing\._internal' app/ | wc -l      # 118
rg -n 'from pricing\.' app/ | wc -l                        # 23 SQL files''',
    "lang": "bash"},
   {"text": "Define the interface, and make everything else private by naming.",
    "code": r'''# app/pricing/__init__.py
__all__ = ["quote", "PriceQuote"]     # the only public names''',
    "lang": "python"},
   {"text": "Add the enforcement with a baseline, so existing violations do not block the team on day one.",
    "code": r'''[importlinter:contract:no-internals]
type = forbidden
source_modules = app.checkout
forbidden_modules = app.pricing._internal''',
    "lang": "ini"},
   {"text": "Make the data private too, with a published view and a grant.",
    "code": r'''create view pricing.public_price as select sku, amount from pricing.rule where active;
grant select on pricing.public_price to app_checkout;
revoke all on pricing.rule from app_checkout;''',
    "lang": "sql"},
   {"text": "Verify the crossings went to zero and cannot come back.",
    "code": r'''rg -n 'from app\.pricing\._internal' app/ | wc -l      # 0
# and CI fails if the count increases''',
    "lang": "bash"},
  ],
  "done": ["A baseline of crossings", "A public interface and private internals", "An enforced contract in CI",
           "A published view with grants", "A zero crossing count that CI protects"],
  "learn": "That a boundary is real when the build rejects the crossing, and a folder is not a boundary."},
 {"title": "Measure whether the monolith is the problem",
  "brief": "Build the four numbers that decide the monolith versus services question for your own system, and write the decision down.",
  "time": "A day.",
  "stack": "Your CI system, git history, incident records.",
  "steps": [
   {"text": "Lead time for a one line change, from commit to production, over the last twenty changes.",
    "code": r'''# median: 4 days; p90: 9 days''',
    "lang": "bash"},
   {"text": "Deploys per week per team, and the number of release blocks with their causes.",
    "code": r'''# 0.4 deploys/week/team; 5 of 6 releases blocked, 4 by flaky tests''',
    "lang": "bash"},
   {"text": "Cross module coupling, as imports and as shared tables.",
    "code": r'''rg -n 'from app\.\w+\._internal' app/ | wc -l        # 287
# and: select table_name, count(distinct module) from access_log group by 1''',
    "lang": "bash"},
   {"text": "Write the decision and the trigger that would reopen it.",
    "code": r'''# decision: fix pipeline and boundaries; do not split
# reopen if: two teams need daily independent releases after the pipeline fix''',
    "lang": "bash"},
  ],
  "done": ["Lead time with a distribution", "Deploy frequency and block causes", "Coupling counts for code and data",
           "A written decision", "A named trigger that would change it"],
  "learn": "That the architecture question is answerable with four numbers, and most of the time the numbers point at the pipeline."},
 {"title": "Split one component out of a monolith, data first",
  "brief": "Extract a single component into its own process, in reversible steps, starting with its schema.",
  "time": "A weekend for a small component.",
  "stack": "The existing application, a database, a queue or an HTTP client.",
  "steps": [
   {"text": "Make the component's data private inside the monolith first, with a published view.",
    "code": r'''create view search.public_doc as select id, title, body from search.document;
grant select on search.public_doc to app_web;
revoke all on search.document from app_web;''',
    "lang": "sql"},
   {"text": "Put the component behind an interface that could be remote, and call it in process.",
    "code": r'''class SearchPort(Protocol):
    def query(self, q: str, limit: int) -> list[Doc]: ...''',
    "lang": "python"},
   {"text": "Run it as a separate process from the same codebase, which is the cheap split.",
    "code": r'''# one worker deployment, reading the same code, with its own scaling
# no new repo, no new pipeline, no new deploy contract''',
    "lang": "bash"},
   {"text": "Only if it still needs it, replace the in process call with a network call, last.",
    "code": r'''# the network is the last step, not the first
# and it is the smallest diff in the whole exercise''',
    "lang": "bash"},
   {"text": "Measure the thing that motivated the split, not the architecture.",
    "code": r'''# index rebuild: 40 min blocking the web app -> 4 min, isolated
# web app p99 during rebuild: 2.1s -> 380ms''',
    "lang": "bash"},
  ],
  "done": ["A private schema with a published view", "An interface that could be remote", "A separate process from the same codebase",
           "The network call only if needed", "A before and after on the motivating metric"],
  "learn": "That the expensive part of a split is the data, and doing it first makes every later step reversible."},
]
INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "practical",
 "debugging", "practical", "practical", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What a monolith is, and what it is not": {
  "svg": chain([
   {"t": "One artefact", "s": "a single build, process and deploy", "f": "fails here: it is called a monolith because of its size, and the real problem is never examined"},
   {"t": "Modules", "s": "bounded contexts inside the artefact", "f": "fails here: modules exist as folders with no interface and no privacy"},
   {"t": "Interfaces", "s": "one public entry point per module", "f": "fails here: every module imports every other's internals"},
   {"t": "One schema", "s": "tables owned by a module, views published for readers", "f": "fails here: six modules read the same table, so no module can change it"},
   {"t": "One deploy", "s": "everything ships together, which is the coordination cost", "f": "fails here: one team's change blocks another's release"},
   {"t": "Enforcement", "s": "an architecture test and grants that fail the build", "f": "fails here: the boundary is a code review comment, so it decays within a year"},
  ]),
  "caption": "What a monolith is made of, and the six places where it stops being a design and becomes an accident.",
  "steps": steps(
   ("One artefact", "is the defining property: one build, one process, one deploy", "a deployable unit containing several contexts", "the word is used as a verdict on quality, so the conversation is about size rather than about coupling, and the actual problem is never measured"),
   ("Modules", "are the bounded contexts inside the artefact, and they exist whether or not anyone named them", "packages or directories with a purpose", "modules that are only folders have no interface and no privacy, so every module can reach into every other and the structure is decoration"),
   ("Interfaces", "give each module one public entry point and keep the rest private", "a small exported surface per module", "when internals are importable, a caller depends on implementation detail and a refactor inside one module breaks three others"),
   ("One schema", "is the strongest coupling in most monoliths, and it is the part a later split cannot avoid", "tables owned by one module, views published for readers", "a table read by six modules cannot be changed by any of them, and extracting one module later becomes a data migration rather than a deployment change"),
   ("One deploy", "is the coordination cost: every change ships with every other change", "a release that carries several teams' work", "when the release is a weekly train, a rollback reverts everyone's change and a flaky test in one module blocks all of them"),
   ("Enforcement", "turns the boundary from a convention into a constraint", "a failing build, and grants that deny the wrong access", "without it the design holds for about a year, then someone takes the shortcut under deadline and the boundary is gone"),
  ),
 },
 "Modular monolith: boundaries without a network": {
  "svg": chain([
   {"t": "Module", "s": "one context with its own code and schema", "f": "fails here: the module's tables are readable by everyone, so the boundary is only in the code"},
   {"t": "Public interface", "s": "the only names another module may import", "f": "fails here: the interface leaks a database row type, so callers depend on the schema"},
   {"t": "In process call", "s": "a function call, with no serialisation and no network", "f": "fails here: a call that writes in two modules makes one transaction span a boundary"},
   {"t": "Enforcement", "s": "an import contract and grants, checked on every pull request", "f": "fails here: a baseline with no ratchet lets the violations grow back"},
   {"t": "Deploy together", "s": "one artefact, with modules that could be separated later", "f": "fails here: the release train returns and the coordination cost is back"},
  ]),
  "caption": "Five steps of a modular monolith, and the shortcut at each one that turns it back into a monolith with folders.",
  "steps": steps(
   ("Module", "owns its code and its schema, so a change inside it is local", "a package with private internals and its own tables", "a module whose tables are readable by everyone has a boundary in name only, and the first cross module query is the end of it"),
   ("Public interface", "is the contract other modules code against, which is what makes a later extraction possible", "a handful of functions and types", "an interface that returns a database row type leaks the schema, so a column change breaks every caller and the boundary did not buy anything"),
   ("In process call", "keeps the simplicity of the monolith: no serialisation, no partial failure, no retry", "a direct call with a clear error contract", "a call that writes in two modules puts one transaction across a boundary, which is the coupling that makes the eventual split expensive"),
   ("Enforcement", "makes the rule a build failure rather than a review comment", "an import contract with a ratcheting baseline", "a baseline that is allowed to grow is a to do list that never gets done, and the violations return with the next deadline"),
   ("Deploy together", "is the point: one artefact, and the option to separate later without rewriting", "a single release with independent modules inside", "when the release becomes a weekly train, the modular monolith has inherited the monolith's coordination cost without a fix, and the boundaries did not help"),
  ),
 },
}}

VIDEOS = {
 "What a monolith is, and what it is not": {
  "id": "NdeTGlZ__Do", "title": "Monolithic vs Microservice Architecture: Which To Use and When?",
  "channel": "Alex Hyett", "length": "10:42", "views": "210,199",
  "why": "Ten minutes that frame the choice as a trade rather than a maturity ladder, which is the right starting point for this page. The most direct short treatment of the question, with the conditions for each side named.",
 },
 "The deployment unit is the real difference": {
  "id": "qYhRvH9tJKw", "title": "What is a MICROSERVICE ARCHITECTURE and what are its advantages?",
  "channel": "Gaurav Sen", "length": "8:19", "views": "879,155",
  "why": "Explains what a service architecture actually buys, from someone who has built both, which makes the deployment unit argument concrete. Nearly a million views, and it is a clear statement of the other side of this page.",
 },
 "Modular monolith: boundaries without a network": {
  "id": "5OjqD-ow8GE", "title": "Modular Monoliths - Simon Brown - GOTO 2018",
  "channel": "GOTO Conferences", "length": "46:32", "views": "112,397",
  "why": "The talk that made the term mainstream, from the person who drew the diagrams most teams now use. Forty six minutes, and the module boundary argument is the part worth keeping.",
 },
 "The same app built both ways, and what actually changed": {
  "id": "S2zqdX411RQ", "title": "I Built the Same App as a Monolith and a Modular Monolith",
  "channel": "Milan Jovanović", "length": "11:23", "views": "21,936",
  "why": "Builds the same application both ways and shows what changes, which is the comparison this concept asks for rather than an opinion. Small channel, and the side by side is the reason it is here.",
 },
 "Why a large company rejects microservices": {
  "id": "exPjdlMof1k", "title": "Why Shopify Rejected Microservices (And What They Did Instead)",
  "channel": "Milan Jovanović", "length": "15:56", "views": "76,507",
  "why": "A concrete account of a very large system that chose a modular monolith, which is the case that makes the argument hard to dismiss. Secondary reporting rather than a first party talk, and the reasoning holds up.",
 },
 "When the monolith becomes the problem": {
  "id": "4qfsmE11Ejo", "title": "Modular Monoliths and Other Facepalms - Kevlin Henney - NDC London 2026",
  "channel": "NDC Conferences", "length": "1:03:59", "views": "48,577",
  "why": "A sceptical talk about the labels people put on architectures, which is exactly the discipline this concept needs: name the problem before naming the pattern. An hour of conference delivery, and it is the sharpest criticism here of how the terms get used.",
 },
 "Making the modules real: enforcement and the database": {
  "id": "yKnUzBp_yJY", "title": "Modular Monoliths: Goldilocks Architecture? | Steve Smith (Ardalis) & Eric Fleming | .NET Day 2026",
  "channel": "JetBrains", "length": "41:15", "views": "16,180",
  "why": "A practitioner conversation about what actually keeps modules separate in a real codebase, including the enforcement and the database question. .NET flavoured, and the boundary discipline transfers.",
 },
 "The honest comparison: performance, cost and team shape": {
  "id": "bhklFv_VRq8", "title": "How much slower are Microservices? (I tested)",
  "channel": "Arjay McCandless", "length": "12:49", "views": "223,502",
  "why": "An actual measurement of the performance difference rather than an assertion, which is the number people argue about most. The test is a simple service call, so read it as the cost of one hop rather than a whole system.",
 },
}
