# -*- coding: utf-8 -*-
"""Deep page: CQRS."""

from diagrams import chain, steps

PAGE = {
 "title": "CQRS",
 "standfirst": "Command Query Responsibility Segregation is the observation that the model you write with and the model you read with are rarely the same shape, and that forcing one model to do both is what makes a lot of code awkward. It is a small idea with a large cost, and most of the argument is about whether you are paying for something you need.",
 "what": {
  "plain": "CQRS separates writes from reads at the model level. A command changes state and returns nothing useful: place an order, apply a discount, cancel a booking. A query answers a question and changes nothing: what is in this cart, what did this customer spend last month. The write side owns the invariants and the consistency rules. The read side owns whatever shape the screen needs, and it is built from the write side's changes, usually asynchronously. The two can share a database or not. CQRS is about the models, not about the number of databases.",
  "picture": "An insurance system has one model that serves both the policy edit screen and eleven reports. Every report query fights the normalised schema, so the model grows denormalised fields that the write path has to keep correct, and every new report needs a migration. Separating the two changes the shape of the problem: the write model keeps the invariants and gets simpler, and the reports are built from a projection that can be reshaped without touching the write path.",
  "aside": "The mental model that keeps CQRS honest: it is a trade of consistency for shape. You get a read model designed for the question, and you accept that it lags the write model by some amount. If the lag is unacceptable, you do not need a different design, you need a synchronous read, and that is fine.",
 },
 "why": {
  "problem": "Most applications start with one model, which is the right choice: it is simple and consistent. It stops working when the read and write needs diverge. The write path wants a normalised model with invariants enforced in one place. The read path wants a shape that matches a screen or a report, denormalised, pre-computed, and often across several aggregates. One model serving both accumulates compromise: nullable columns for report convenience, computed fields that must be kept in sync, and queries that reach across the whole schema.",
  "before": "Before CQRS had a name, the same separation existed as a reporting database fed by a nightly job, and as a read replica used for dashboards. Those are CQRS without the vocabulary: a write model and a read model, with a lag nobody measured. The pattern named the idea and made the lag explicit, which is the useful part: once it has a name, it can be designed, measured and put in a service level objective.",
  "aside": "In an interview, the question is almost always about consistency. Anyone can describe two models. The person who can say what happens when a user writes and then immediately reads, and how they handle the gap, has actually built one.",
 },
 "concepts": [
  {"name": "What CQRS is: two models, not two databases",
   "body": "The definition is about models. A command handler loads an aggregate, checks the invariants, applies the change and persists it. A query handler reads a projection that was built for the question and returns it. They can live in the same process, in the same database, or apart; the pattern does not require a message broker or a second store. What it does require is that the read model is derived, so the write model is the source of truth and the read model can be rebuilt from it. That property is what makes the design maintainable: a projection is disposable, and a bug in a read model is fixed by rebuilding it rather than by a data repair.",
   "code": r'''# the two sides, in one process, sharing one database
class PlaceOrder(Command):
    customer_id: str
    lines: list[Line]

def handle_place_order(cmd: PlaceOrder, repo: OrderRepo, bus: EventBus):
    order = Order.new(cmd.customer_id, cmd.lines)   # invariants checked here
    repo.save(order)                                 # the write model
    bus.publish(order.pull_events())                 # the projection updates

def handle_order_summary(query: OrderSummary, read_db):
    return read_db.fetchone("select * from order_summary where id = ?", [query.id])''',
   "lang": "python"},
  {"name": "Why reads and writes want different shapes",
   "body": "A write model is shaped by invariants: it is normalised, it has small aggregates with clear boundaries, and it enforces rules in one place. A read model is shaped by a question: it is flat, it is pre-joined, it is sorted the way the screen sorts, and it may aggregate across several write aggregates that must never be loaded together. The mismatch is not a design flaw, it is the nature of the two jobs. The symptoms of forcing one model to do both are recognisable: computed columns that must be kept in sync by hand, queries that join nine tables, indexes added for a report that slow down writes, and a service method that exists only to feed a screen.",
   "code": r'''-- the write model: normalised, invariants local
orders(id, customer_id, status, created_at)
order_lines(id, order_id, sku, qty, unit_price)

-- the read model: one row per question, pre-joined, pre-sorted
create table order_summary (
  order_id text primary key,
  customer_name text,
  item_count int,
  total_amount numeric,
  last_event_at timestamptz
);
-- rebuilt from events, never written by a command handler''',
   "lang": "sql"},
  {"name": "The write side: commands, aggregates and invariants",
   "body": "The write side is where correctness lives, and it should be the smallest and most carefully tested part of the system. A command is an intention with the data needed to act on it, named in the imperative. An aggregate is the consistency boundary: the thing that is loaded, checked and saved as a unit, and the rule that two changes to the same aggregate cannot interleave. Keeping aggregates small is what keeps the write side fast and the invariants provable, and the temptation to make one big aggregate is the thing that turns a CQRS system back into a monolith with extra steps.",
   "code": r'''class Order:
    def __init__(self, id, customer_id, status, lines):
        self.id, self.customer_id, self.status, self.lines = id, customer_id, status, lines
        self._events = []

    def add_line(self, sku, qty, price):
        if self.status != "draft":
            raise DomainError("only a draft order can change")
        if qty <= 0:
            raise DomainError("quantity must be positive")
        self.lines.append(Line(sku, qty, price))
        self._events.append(LineAdded(self.id, sku, qty, price))

    def pull_events(self):
        events, self._events = self._events, []
        return events''',
   "lang": "python"},
  {"name": "The read side: projections and eventual consistency",
   "body": "A projection is a function from the write side's changes to a read model. It runs asynchronously in most CQRS systems, which is the source of the pattern's main cost: a user can write and then read a value that has not arrived yet. Three things make that survivable. The projection is idempotent and ordered per key, so a replayed or duplicated change produces the same row. The lag is measured and exposed, not assumed. And the user interface is honest about it, either by reading through to the write model for the value the user just changed, or by showing the change as pending. The failure that ruins a CQRS system is a projection that silently stops, because the write side keeps succeeding and the screens quietly go stale.",
   "code": r'''def project_order_summary(event, read_db):
    if event.type == "OrderPlaced":
        read_db.execute("""insert into order_summary (order_id, customer_name, item_count,
                           total_amount, last_event_at) values (?,?,?,?,?)
                           on conflict (order_id) do update set
                           item_count=excluded.item_count, total_amount=excluded.total_amount,
                           last_event_at=excluded.last_event_at""",
                        [event.order_id, event.customer_name, len(event.lines),
                         sum(l.qty * l.price for l in event.lines), event.at])

# and the lag, exposed rather than assumed
# select max(now() - last_event_at) from order_summary;''',
   "lang": "python"},
  {"name": "Event sourcing with CQRS: the pairing and its cost",
   "body": "CQRS is often mentioned with event sourcing, and they are separate decisions. Event sourcing stores the sequence of changes as the source of truth rather than the current state, and the current state is a fold over that sequence. It pairs naturally with CQRS because the same events feed the projections, so a read model is a fold and a rebuild is a replay. The cost is real: you now own schema versioning for events that will live for years, a snapshot strategy so a rebuild is not a million event replay, and a way to answer a question about the current state without folding every aggregate. Teams that adopt both because they sound like a package usually end up with the cost and none of the benefit.",
   "code": r'''# event sourced: the events are the truth, state is a fold
events = store.load("order-8821")          # OrderPlaced, LineAdded, OrderConfirmed
order = fold(Order.empty(), events)        # current state, derived

# a snapshot, so a long lived aggregate does not replay forever
if len(events) > 200:
    store.save_snapshot(order.id, order.state, at_version=len(events))

# and the read model is the same fold, materialised for a question
# rebuild: replay from zero, or from the last snapshot''',
   "lang": "python"},
  {"name": "A walkthrough: the same request in both models",
   "body": "Take one operation and follow it through both sides, because that is where the design becomes concrete. A user changes their delivery address. On the write side that is a command against the order aggregate, which checks that the order has not shipped and emits an address changed event. On the read side that event updates the order summary row and the delivery estimate projection. The user's browser then loads the order page, which reads the summary. If the projection has not caught up, the page shows the old address for a second. That second is the entire cost of the design, and the question is whether the experience it buys is worth it, which for a page with six joins across four aggregates it usually is.",
   "code": r'''# write: a command, with the invariant that matters
def handle_change_address(cmd, repo):
    order = repo.load(cmd.order_id)
    order.change_address(cmd.address)      # raises if already shipped
    repo.save(order)
    return order.pull_events()             # AddressChanged

# read: the projection, and the query the page uses
def on_address_changed(ev, read_db):
    read_db.execute("update order_summary set address = ? where order_id = ?",
                    [ev.address, ev.order_id])

select order_id, address, delivery_estimate from order_summary where order_id = ?;''',
   "lang": "python"},
  {"name": "When CQRS is wrong",
   "body": "CQRS is wrong when the read and write shapes are already the same, which is most CRUD applications, and it is wrong when the domain has no invariants worth protecting, because then the write model has no job. It is also wrong when the team cannot yet operate a projection: an asynchronous read model needs a lag metric, a rebuild procedure and an alert when it stops, and a team without those has replaced a slow query with a permanently wrong screen. And it is wrong as a first move. The order that works is: notice that one model is fighting itself, split the model, keep the database shared, and only then consider separate stores or event sourcing.",
   "code": r'''# the checklist that decides it
# 1. do reads and writes genuinely want different shapes?   (joins, aggregates)
# 2. are there invariants worth a write model?              (yes for money, no for a CMS)
# 3. can you measure and alert on projection lag?           (if not, do not start)
# 4. can a read model be rebuilt from the write side?       (if not, it is not a read model)
# if 1 is no, CQRS is ceremony. if 3 is no, it is a future incident.''',
   "lang": "bash"},
  {"name": "CQRS at scale: a real system, and the operations it needs",
   "body": "In a real system the pattern brings operational obligations, and they are the part that decides whether it survives. The projection needs a checkpoint so it resumes rather than reprocesses, and a replay path so a bad projection can be rebuilt. The write side needs a concurrency rule, usually optimistic, so two commands against the same aggregate do not both win. The read side needs to be rebuildable without downtime, which means a shadow table and a swap. And the whole thing needs the lag metric in a dashboard with an alert, because the failure mode is not an error, it is a screen that stops updating while everything reports healthy.",
   "code": r'''# the operational minimum, in one list
# projection checkpoint:    stored with the projection, advanced in the same transaction
# replay:                   rebuild into a shadow table, then swap
# concurrency:              optimistic, version column, conflict retried by the caller
# lag:                      max(now() - last_event_at) per projection, alerted
# rebuild time:             measured, because it is the recovery time objective

-- the swap, with no downtime
create table order_summary_new (like order_summary including all);
-- replay into it, then:
begin; alter table order_summary rename to order_summary_old;
       alter table order_summary_new rename to order_summary; commit;''',
   "lang": "sql"},
 ],
 "worked": [
  {"title": "The order page that showed the old address",
   "problem": "A team adopts CQRS for an order system. A user changes their delivery address, the save succeeds, the confirmation appears, and the order page still shows the old address for two seconds. Support gets tickets that say the change was not saved.",
   "steps": [
    {"text": "Measure the lag before changing anything, because the number decides the fix.",
     "code": r'''select max(now() - last_event_at) as lag, count(*) filter (where now() - last_event_at > interval '1s') as stale
from order_summary;
-- lag p99: 1.8s, stale rows: 340''',
     "lang": "sql"},
    {"text": "Read through for the value the user just changed, which is the only place the lag is visible to them.",
     "code": r'''# after a command, read the write model for this one aggregate
order = write_repo.load(order_id)          # the user's own change
return render(order, summary=read_db.fetch(order_id))''',
     "lang": "python"},
    {"text": "Make the projection faster for the hot path, because a two second lag is a design smell rather than a law.",
     "code": r'''# before: the projection did four queries per event in one consumer
# after:  one upsert per event, and the consumer batched at 200 events
# lag p99: 1.8s -> 120ms''',
     "lang": "bash"},
    {"text": "Put the lag on a dashboard with an alert, because the failure mode is silent staleness.",
     "code": r'''- alert: OrderSummaryLagHigh
  expr: max(now() - last_event_at) > interval '30s' for 5m''',
     "lang": "sql"},
    {"text": "Verify with the scenario that produced the ticket.",
     "code": r'''# change address, load page immediately, repeat 100 times
# 100/100 show the new address; p99 read after write 140ms''',
     "lang": "bash"}],
   "final": "A measured lag, a read through for the user's own change, a projection made ten times faster, and an alert for the staleness that used to be invisible."},
  {"title": "The projection that stopped at 03:00",
   "problem": "The order summary projection stops consuming events one night. Nothing errors. The write side keeps accepting orders, the dashboards keep loading, and the numbers stop moving. It is found the next afternoon when a customer service agent says the totals are wrong.",
   "steps": [
    {"text": "Find the checkpoint, because a consumer that stopped has a checkpoint that stopped.",
     "code": r'''select projection, last_position, last_updated from projection_checkpoints;
-- order_summary  8842011  2026-12-20 03:02:14   <- 13 hours ago''',
     "lang": "sql"},
    {"text": "Read the consumer's log for the poison message, which is usually one event it cannot handle.",
     "code": r'''# 03:02:14 ERROR projection failed: KeyError 'customer_name'
# the consumer crashed on the event and the supervisor gave up after retries''',
     "lang": "bash"},
    {"text": "Make the failure loud: a heartbeat on the checkpoint, alerted, not a log line.",
     "code": r'''- alert: ProjectionStalled
  expr: time() - projection_last_updated_seconds > 300
  for: 5m''',
     "lang": "sql"},
    {"text": "Make the consumer skip and quarantine a poison event rather than dying, with the event stored for replay.",
     "code": r'''try:
    project(event)
except Exception as exc:
    quarantine.save(event, exc)     # keep it, do not lose it
    log.error("quarantined %s: %s", event.id, exc)''',
     "lang": "python"},
    {"text": "Rebuild from the checkpoint and verify the totals against the write side.",
     "code": r'''# replay from 8842011, then
select sum(total_amount) from order_summary;   -- vs the write model's own total''',
     "lang": "sql"}],
   "final": "A stalled checkpoint found in one query, a poison event quarantined instead of fatal, a heartbeat alert, and a rebuild verified against the write side."},
  {"title": "The aggregate that was too big",
   "problem": "A CQRS system has an Order aggregate that includes every line, every shipment and every refund. Loading it takes 400ms, two commands against the same order always conflict, and the write side cannot keep up at peak.",
   "steps": [
    {"text": "Measure what the aggregate loads, because the cost is proportional to its size.",
     "code": r'''# Order: 1 + 40 lines + 6 shipments + 3 refunds, loaded on every command
# p99 load 400ms, optimistic conflicts 12% of commands at peak''',
     "lang": "bash"},
    {"text": "Split by invariant: which rules actually need to see everything at once, and which do not.",
     "code": r'''# Order (status, customer): the invariant "cannot change once shipped"
# Shipment: its own aggregate, referenced by order_id
# Refund: its own aggregate, with the rule "not more than the total"''',
     "lang": "bash"},
    {"text": "Keep the cross aggregate rules as a policy that reacts to events, not as one big transaction.",
     "code": r'''# the rule "refund cannot exceed the order total" becomes a check in the
# refund handler, reading a small projection of the order total''',
     "lang": "python"},
    {"text": "Re-measure the two numbers that motivated the change.",
     "code": r'''# p99 load: 400ms -> 35ms
# optimistic conflicts: 12% -> 0.4%''',
     "lang": "bash"}],
   "final": "One aggregate split into three by invariant, the cross aggregate rule moved to a policy, and the conflict rate down by an order of magnitude."},
  {"title": "The read model nobody could rebuild",
   "problem": "A projection has a bug: order totals exclude discounts. The fix is a one line change, but the projection was built from a nightly database dump that no longer exists, so there is no way to rebuild it. The team plans a manual data repair across 4 million rows.",
   "steps": [
    {"text": "Establish what the projection was built from, which is the question that should have been asked on day one.",
     "code": r'''# the projection's source was a nightly pg_dump, deleted after 7 days
# the events it was derived from were never retained''',
     "lang": "bash"},
    {"text": "Fix the source of truth first: retain the events, or the change log, so a projection has an input it can be rebuilt from.",
     "code": r'''# from now on: every change is an event in a retained log
# the projection is a function of that log, with a checkpoint''',
     "lang": "bash"},
    {"text": "Reconstruct the missing history from the write model's audit table, which is the best available input for a one time backfill.",
     "code": r'''-- the write model kept an audit row per change: enough to regenerate events
insert into events (id, type, payload, at) select ... from audit where at > '2025-01-01';''',
     "lang": "sql"},
    {"text": "Rebuild into a shadow table and swap, so the repair has no downtime and can be compared first.",
     "code": r'''# replay into order_summary_new, diff against order_summary, then swap
# rows differing: 1,204,338, which is the discount fix''',
     "lang": "bash"},
    {"text": "Write the rule down: a read model that cannot be rebuilt is not a read model, it is a second source of truth.",
     "code": r'''# the check: every projection has a documented rebuild command, and it has
# been run in staging in the last 90 days''',
     "lang": "bash"}],
   "final": "A projection made rebuildable from a retained event log, history backfilled from the audit table, and a shadow rebuild that was diffed before the swap."},
 ],
 "mistakes": [
  {"title": "Adopting CQRS for a CRUD application",
   "wrong": r'''# a CMS with one form per table, now with commands and projections''',
   "right": r'''# one model, because the read and write shapes are already the same''',
   "why": "CQRS costs a second model, a projection, a lag and a rebuild path, and it buys nothing when the read shape equals the write shape. A content management system, an admin panel or a settings screen gains ceremony and a class of bug where the screen lags the save. You find it as a codebase with more handlers than features and a support ticket about a value that appears saved and is not. Ask whether any query joins more than two aggregates; if not, keep one model."},
  {"title": "Treating the read model as a second source of truth",
   "wrong": r'''# a projection written to by both the event handler and an admin tool''',
   "right": r'''# the projection is derived, and a rebuild reproduces it exactly''',
   "why": "The moment something writes to the read model directly, it is no longer derived, and a rebuild silently loses those writes. That is the state where nobody can say whether the screen is right, because there are two truths and no way to reconcile them. You find it as a projection that cannot be rebuilt without a manual repair. Keep every write on the write side, and treat any direct write to a read model as a bug with a name."},
  {"title": "Assuming the projection is always up to date",
   "wrong": r'''# save the order, then redirect to a page that reads the projection''',
   "right": r'''# read through for the user's own change, or show it as pending''',
   "why": "Asynchronous projections lag, and the first place a user sees the lag is their own change on the next screen, which reads as a bug even though the write succeeded. It is the most common complaint about a CQRS system and the cheapest to fix. You find it as a support ticket that says the save did not work. Read through for the value the user just changed, or make the interface honest about pending state."},
  {"title": "No lag metric and no rebuild path",
   "wrong": r'''# the projection runs, and if it stops the logs will show it''',
   "right": r'''# a checkpoint heartbeat alert, and a documented rebuild that has been run''',
   "why": "A stopped projection does not error: the write side keeps succeeding, the pages keep loading, and the data quietly stops being right. That is a silent failure that can last a day, and it is the characteristic failure of this pattern. You find it when someone notices a number that has not moved. Alert on the checkpoint's age, and keep a rebuild procedure that has been exercised, because the rebuild is also your recovery time objective."},
  {"title": "Event sourcing and CQRS as one package",
   "wrong": r'''# we adopted CQRS, so we also made the events the source of truth''',
   "right": r'''# CQRS with a normal write model, and event sourcing only if history is a requirement''',
   "why": "Event sourcing adds event schema versioning for years, snapshots, replay time and a different way of answering any question about current state. Paired with CQRS it is coherent, and it is a much larger commitment than the model split. Teams that take both because they sound like a set usually get the operational cost without the read model benefit. You find it as a system where nobody can query the current state without folding. Decide the two separately, and adopt event sourcing only when the history is genuinely the requirement."},
 ],
 "interview": [
  {"q": "What is CQRS, in one sentence, and what it is not?",
   "a": "It is using a different model for writes than for reads: a write model that owns invariants, and a read model built for the question being asked. It is not two databases, and it does not require a message broker. You can do it inside one process against one database, which is where most teams should start. The part that is not optional is that the read model is derived, so it can be rebuilt from the write side rather than becoming a second source of truth."},
  {"q": "Why would you want it?",
   "a": "When the read and write shapes genuinely diverge. The write model wants to be normalised, small aggregates with the rules enforced in one place; the read model wants to be flat, pre-joined, and sorted the way a screen sorts, often across several aggregates that should never be loaded together. When one model does both, you get computed columns kept in sync by hand, nine table joins, and indexes added for a report that slow the write path. CQRS lets each side be the shape its job wants."},
  {"q": "What does it cost?",
   "a": "Eventual consistency, and the operational work that comes with it. The read model lags, so a user can write and then read a stale value, which needs a read through for their own change or an honest pending state. The projection needs a checkpoint, a lag metric, an alert when it stalls, and a rebuild path. And the team needs to understand that a stopped projection fails silently. That is a real list, and it is why CQRS is wrong for a CRUD application and for a team that cannot yet operate a projection."},
  {"q": "How do you handle the read after write problem?",
   "a": "Three options, in order of preference. Read through to the write model for the specific aggregate the user just changed, which is one query and removes the visible lag entirely. Show the change as pending in the interface, which is honest and works when the read model is genuinely a separate screen. Or make the command wait for the projection to catch up, which couples the write to the read and is usually worse than the first two. What I would not do is claim the lag is too small to matter without a metric that proves it."},
  {"q": "How do you keep a projection correct?",
   "a": "Make it idempotent and ordered per key, so a replayed or duplicated event produces the same row rather than an increment. Store the checkpoint in the same transaction as the projection write, so a crash cannot advance past data it did not apply. Quarantine a poison event rather than dying on it, and keep it so it can be replayed after a fix. And expose the lag as a number, because the failure mode of a projection is not an error, it is a screen that stops updating."},
  {"q": "When would you add event sourcing on top?",
   "a": "When the history is the requirement: an audit trail that must be exact, the ability to answer questions about the past, or a need to rebuild several projections from the same sequence. That is a bigger commitment than the model split, because events live for years and need versioning, you need snapshots so a replay is bounded, and any question about current state either reads a projection or folds the events. I would adopt the two separately, and only add event sourcing when a product requirement asks for history rather than when an architecture diagram does."},
  {"q": "How would you test a CQRS system?",
   "a": "Two levels, because there are two models. The write side gets fast unit tests on the aggregates with the invariants as the assertions, plus a concurrency test that two commands against the same aggregate do not both win. The read side gets a projection test that replays a known event sequence and asserts the resulting rows, which is also the rebuild test. And one end to end test that a command followed by a projection produces the expected read, with the lag accounted for rather than slept through."},
  {"q": "How do you deploy a change to a read model?",
   "a": "As a rebuild, not a migration. Build the new projection into a shadow table, replay from the beginning or from the last snapshot, compare the rows against the old one where they should match, then swap the tables in a transaction. That requires the projection to be a pure function of the events, which is the property that made the pattern worth doing. The measured number is the replay time, because that is the recovery time objective if the projection is ever wrong in production."},
  {"q": "Is CQRS a microservices pattern?",
   "a": "No, and that is a common misconception. It is a model separation that works inside one process, and it is often most useful there, because the read model can be a table in the same database. It becomes a distributed problem when the write and read sides are separate services, which adds the network, ordering and delivery guarantees on top of the consistency question. If someone proposes CQRS and a broker in the same sentence, the broker is a separate decision that needs its own justification."},
  {"q": "Design the read and write sides for an order management system with a heavy reporting requirement.",
   "a": "One write model per aggregate: Order, Shipment, Refund, each small, each with its invariants in the aggregate and optimistic concurrency on a version column. Commands are named for intentions and return only an id. The reporting requirement becomes a set of projections: an order summary for the support screen, a daily revenue table for finance, and a fulfilment queue view, each built from the same events, each with a checkpoint, a lag metric and a rebuild command. The support screen reads through to the write model for the order the agent just edited, so nobody sees a stale value. Reporting reads only projections, never the write tables, which is what keeps the write schema free to change. And the whole thing runs in one database to start, with the option to move a projection out if it needs different scaling."},
 ],
 "practice": [
  {"task": "Split one read model out of a CRUD application, keeping one database.",
   "good": "A projection table built from the write side's changes, with a checkpoint stored in the same transaction. A query handler that reads it, and the write handler unchanged. And the proof: a rebuild from zero that reproduces the current table exactly, and a lag query with a number rather than an assumption."},
  {"task": "Make a projection's failure loud and its recovery boring.",
   "good": "A checkpoint heartbeat alert that fires when the projection stalls, a poison event quarantined with the payload retained, and a rebuild that runs into a shadow table and swaps in a transaction. The replay time measured, because that is the recovery objective."},
  {"task": "Fix the read after write complaint in an existing CQRS system.",
   "good": "The lag measured first, with a p99 rather than an average. A read through for the user's own change, or an explicit pending state in the interface. A faster projection if the lag is genuinely too high, with the before and after. And a test that writes and immediately reads a hundred times, showing the new value every time."},
 ],
 "next": [
  ["Martin Fowler: CQRS, and the risks of adopting it early", "https://martinfowler.com/bliki/CQRS.html"],
  ["Microsoft architecture guide: CQRS pattern and its trade-offs", "https://learn.microsoft.com/en-us/azure/architecture/patterns/cqrs"],
  ["Greg Young: event sourcing, and what a versioned event log really costs", "https://eventstore.com/blog/event-sourcing-basics/"],
  ["Confluent: designing events and schemas for a durable log", "https://developer.confluent.io/courses/event-design/intro/"],
 ],
}
COMPANY = [{
 "title": "An insurance policy system with eleven reports",
 "context": "An insurer's policy system serves an edit screen and eleven regulatory and management reports. One model does both: the schema has grown denormalised fields that the write path must keep correct, every new report needs a migration, and the edit screen has become slow because of the indexes the reports need. The team is asked to make reports cheap without destabilising the write path.",
 "flow": [
  {"step": "Separate the models but keep one database, which is the smallest version of the change",
   "code": r'''# write: policies, coverages, parties (normalised, invariants local)
# read:  report_* tables, one per report, built from the write side's changes''',
   "lang": "sql"},
  {"step": "Publish the changes as events from the write side, in the same transaction as the write",
   "code": r'''# an outbox table, written in the same transaction, read by the projector
insert into outbox (id, type, payload, at) values (?, 'PolicyEndorsed', ?, now());''',
   "lang": "sql"},
  {"step": "Build the first projection for the report that hurts most, with a checkpoint",
   "code": r'''create table report_premium_by_region (
  month date, region text, premium numeric, policies int,
  primary key (month, region));
-- and a checkpoint row advanced in the same transaction as each batch''',
   "lang": "sql"},
  {"step": "Make each report a projection with a rebuild command, so a rule change is a replay rather than a migration",
   "code": r'''# rebuild: truncate, replay from zero (4 minutes), swap
# a regulatory rule change is now a code change and a replay''',
   "lang": "bash"},
  {"step": "Move the indexes off the write tables and onto the projections, which was the point",
   "code": r'''# write table indexes: 9 -> 3
# edit screen p99: 1.9s -> 240ms
# report generation: overnight batch -> a query''',
   "lang": "bash"}],
 "failures": [
  {"what": "A report showed stale figures for a week and a regulatory submission was prepared from it",
   "why": "The projection's consumer had stopped after an event it could not parse, and nothing alerted: the write side was healthy, the report page loaded, and the numbers simply stopped moving. Nobody had a lag metric because the projection had been treated as a batch job.",
   "fix": "A checkpoint heartbeat alert, a poison event quarantined rather than fatal, and a daily comparison between the projection's totals and the write model's own totals for the previous day."},
  {"what": "A rebuild took six hours and had to be abandoned during a business day",
   "why": "The projection did four queries per event and the replay processed 40 million events one at a time, which had never been measured because the projection had only ever run incrementally.",
   "fix": "The projection batched its writes, the replay ran against a shadow table with the swap at the end, and the rebuild time was measured and recorded as a recovery objective. Six hours became nineteen minutes."},
 ],
 "question": "Which report would you convert first, and how would you prove to an auditor that the projection is correct?",
}, {
 "title": "A stock exchange view built with CQRS and event sourcing",
 "context": "A trading platform needs a live order book view for traders and an immutable audit trail for compliance. The write path handles order placement and cancellation at high rate, and the read path serves dashboards that must not query the order tables directly. The team chose event sourcing and CQRS together, because the audit requirement is genuine.",
 "flow": [
  {"step": "Make the event log the source of truth, with the order book as a fold",
   "code": r'''# events: OrderPlaced, OrderCancelled, OrderFilled (append only, partitioned by day)
# state: fold(events) for a symbol, or a snapshot plus the tail''',
   "lang": "bash"},
  {"step": "Serve the read side from projections, never from the order tables",
   "code": r'''create table book_level (
  symbol text, side text, price numeric, qty numeric, updated_at timestamptz,
  primary key (symbol, side, price));''',
   "lang": "sql"},
  {"step": "Set the consistency contract explicitly, because a trader can see a stale book",
   "code": r'''# contract: book lag p99 under 250ms, measured and alerted
# a trader's own order reads through to the write side until the book catches up''',
   "lang": "bash"},
  {"step": "Version the events, because an audit trail outlives the code that wrote it",
   "code": r'''{"type":"OrderPlaced","v":2,"payload":{...},"at":"2026-12-20T09:12:04.221Z"}
# upcasters translate v1 to the current shape at read time''',
   "lang": "json"},
  {"step": "Prove the audit trail, which is the compliance requirement the design exists for",
   "code": r'''# rebuild the book for a day from the events and compare against the recorded
# end of day state: identical, every day, as an automated check''',
   "lang": "bash"}],
 "failures": [
  {"what": "The live book showed a filled order as open for three seconds during a busy open",
   "why": "The projection was ordered per symbol but consumed by a single consumer, so a slow symbol blocked every other symbol, and the lag grew to three seconds at the open while the average stayed at forty milliseconds.",
   "fix": "The consumer was partitioned by symbol so a slow symbol cannot block the rest, the lag alert moved from an average to a per symbol p99, and the trader's own order reads through to the write side until its symbol's book has caught up."},
  {"what": "An event schema change broke the replay of six months of history",
   "why": "A field was renamed in the event payload with no version bump, so the upcaster had nothing to distinguish and the replay of the old events produced rows with a null field, which the compliance report then read as a missing price.",
   "fix": "Event schemas are versioned and immutable, changes are additive, and a replay of a full month runs in staging on every release as a check."},
 ],
 "question": "How would you decide what belongs in the event log, given that every field in it becomes a commitment for years?",
}]
PROJECTS = [
 {"title": "One read model, one database, no broker",
  "brief": "Add a projection to a small application, fed from an outbox in the same database, and prove it can be rebuilt from zero.",
  "time": "A weekend.",
  "stack": "Any language and database, an outbox table, a scheduled projector.",
  "steps": [
   {"text": "Write the outbox in the same transaction as the business change, so an event cannot be lost or invented.",
    "code": r'''begin;
  update orders set status = 'confirmed' where id = ?;
  insert into outbox (id, type, payload, at) values (?, 'OrderConfirmed', ?, now());
commit;''',
    "lang": "sql"},
   {"text": "Build the projection with a checkpoint in the same transaction as the write.",
    "code": r'''def project_batch(rows):
    with db.transaction():
        for row in rows:
            apply(row)
        db.execute("update checkpoint set position = ? where name = 'summary'", [rows[-1].id])''',
    "lang": "python"},
   {"text": "Add a lag query and make it visible before anything else uses the projection.",
    "code": r'''select now() - max(last_event_at) as lag from order_summary;''',
    "lang": "sql"},
   {"text": "Rebuild from zero into a shadow table and diff it, which is the test that it is a projection and not a second truth.",
    "code": r'''# truncate order_summary_new, replay all outbox rows, then
select count(*) from (select * from order_summary except select * from order_summary_new) x;
-- 0''',
    "lang": "sql"},
  ],
  "done": ["An outbox written in the same transaction", "A projector with a transactional checkpoint", "A lag query",
           "A rebuild into a shadow table that diffs to zero", "A read through for the user's own change"],
  "learn": "That CQRS without a broker is still CQRS, and the rebuild is what keeps the read model disposable."},
 {"title": "Make a projection's failure loud",
  "brief": "Take a projection that can stop silently and give it a heartbeat, a quarantine and a rebuild that has been run.",
  "time": "An evening.",
  "stack": "The existing projector, a metrics or monitoring system, a shadow table.",
  "steps": [
   {"text": "Record the checkpoint's age as a metric on every loop, including when there is nothing to do.",
    "code": r'''checkpoint_age_seconds.set(time() - last_checkpoint_at)''',
    "lang": "python"},
   {"text": "Alert on the age, not on errors, because the failure mode is silence.",
    "code": r'''alert: ProjectionStalled
expr: checkpoint_age_seconds > 300''',
    "lang": "yaml"},
   {"text": "Quarantine an event the projector cannot handle instead of dying on it.",
    "code": r'''except Exception as exc:
    quarantine.insert(event_id=row.id, payload=row.payload, error=str(exc))''',
    "lang": "python"},
   {"text": "Run the rebuild once, timed, and record the duration as the recovery objective.",
    "code": r'''# full replay into shadow: 19 minutes, diff zero, swap in one transaction''',
    "lang": "bash"},
  ],
  "done": ["A checkpoint age metric", "An alert on staleness", "A quarantine table with the payloads", "A timed rebuild",
           "A documented recovery objective"],
  "learn": "That a projection fails by going quiet, so the thing to monitor is the heartbeat rather than the error log."},
 {"title": "Split a CRUD model where reads and writes actually diverge",
  "brief": "Find one screen whose query fights the schema, build a read model for it, and leave the write path alone.",
  "time": "A weekend.",
  "stack": "The application, its database, an outbox or change log.",
  "steps": [
   {"text": "Pick the screen by cost: the query with the most joins, or the index added only for it.",
    "code": r'''-- the worst query: 9 joins, p99 1.9s, and 3 indexes that exist only for it''',
    "lang": "sql"},
   {"text": "Design the read model as the screen wants it, flat and pre-sorted.",
    "code": r'''create table order_summary (
  order_id text primary key, customer_name text, item_count int,
  total_amount numeric, address text, updated_at timestamptz);''',
    "lang": "sql"},
   {"text": "Feed it from the write side's changes, with a checkpoint, and leave the write model untouched.",
    "code": r'''# the write handlers do not change; only the outbox write is added''',
    "lang": "python"},
   {"text": "Point the screen at the read model, and check the numbers against the old query for a week.",
    "code": r'''# parallel run: compare the screen's totals against the old query daily
# then remove the indexes the old query needed''',
    "lang": "bash"},
  ],
  "done": ["One screen chosen by measured cost", "A read model shaped for it", "A projection with a checkpoint",
           "A week of parallel comparison", "The report-only indexes dropped from the write tables"],
  "learn": "That the win from CQRS is usually on the write side, because the read model lets the write schema stop carrying the report's indexes."},
]
INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "practical",
 "practical", "practical", "debugging", "practical", "system design",
]

DIAGRAMS = {"concept": {
 "What CQRS is: two models, not two databases": {
  "svg": chain([
   {"t": "Command", "s": "an intention with the data to act on it", "f": "fails here: the command returns a full read model, and the two are coupled again"},
   {"t": "Aggregate", "s": "the consistency boundary, loaded and checked as one unit", "f": "fails here: one aggregate grows to cover everything, and every command conflicts"},
   {"t": "Write model", "s": "normalised, invariants local, source of truth", "f": "fails here: a read model is written directly, so the truth has two places"},
   {"t": "Change event", "s": "what happened, published to the read side", "f": "fails here: the event is published outside the transaction, so it can be lost or invented"},
   {"t": "Projection", "s": "a shape built for one question, derived and disposable", "f": "fails here: the projection stops and the screens go stale in silence"},
   {"t": "Query", "s": "reads the projection, not the write tables", "f": "fails here: a query still joins the write tables, so the write schema is frozen anyway"},
  ]),
  "caption": "The two sides, and the shortcut at each step that collapses them back into one model with extra parts.",
  "steps": steps(
   ("Command", "expresses an intention, so the handler can decide whether it is allowed", "a command object with an id and the data it needs", "a command that returns a full read model makes the caller depend on both shapes, and the separation buys nothing"),
   ("Aggregate", "is the boundary inside which invariants are guaranteed, and it should be small", "an object loaded, validated and saved as a unit", "one aggregate that spans orders, shipments and refunds makes every command conflict and every load slow"),
   ("Write model", "is the source of truth: normalised, with the rules in one place", "tables that only command handlers write", "the moment a projection is written directly by anything else, there are two truths and no rebuild can reproduce the screen"),
   ("Change event", "carries what happened to the read side, and must be written with the change", "an outbox row or an event in a log", "an event published after the commit can be lost on a crash, and an event published before it can be invented"),
   ("Projection", "turns events into the shape a question wants, and can be thrown away", "a table per question, with a checkpoint", "a projection that stalls keeps everything else healthy and quietly stops updating, which is the failure this pattern is most often caught by"),
   ("Query", "reads the projection, which is what lets the write schema change freely", "a single indexed lookup", "a query that still joins the write tables freezes the write schema, so the read model did not remove the coupling it was meant to"),
  ),
 },
 "The read side: projections and eventual consistency": {
  "svg": chain([
   {"t": "Event", "s": "what changed, in order, per key", "f": "fails here: no ordering key, so two events for one row apply in the wrong order"},
   {"t": "Projector", "s": "applies the event to the read model", "f": "fails here: one poison event kills the consumer and everything after it"},
   {"t": "Checkpoint", "s": "how far the projection has consumed", "f": "fails here: advanced before the write commits, so a crash loses events"},
   {"t": "Read model", "s": "the shape one question needs", "f": "fails here: written by something other than the projector, so a rebuild diverges"},
   {"t": "Lag", "s": "how far behind the write side the read model is", "f": "fails here: no metric, so a stalled projection is invisible"},
   {"t": "Rebuild", "s": "replay into a shadow table and swap", "f": "fails here: never run, so the recovery path is a theory"},
  ]),
  "caption": "Six steps from an event to a screen, and the failure that makes the screen quietly wrong.",
  "steps": steps(
   ("Event", "carries one change, in order, with a key that decides its ordering", "an immutable record with a type, a payload and a position", "without an ordering key per aggregate, two events for the same row can be applied in either order and the last one wins at random"),
   ("Projector", "applies events to the read model, idempotently, in batches", "the read model rows, updated or upserted", "a single event the code cannot parse stops the consumer, and every event after it waits, which looks exactly like no traffic"),
   ("Checkpoint", "records how far consumption has got, so a restart resumes", "a position stored with the projection", "a checkpoint advanced before the write commits means a crash loses the events in between, and no retry will look for them again"),
   ("Read model", "is derived, so it can be deleted and rebuilt at any time", "tables shaped for the questions", "any direct write from outside the projector makes it a second source of truth, and a rebuild silently drops those writes"),
   ("Lag", "is the consistency cost, made visible as a number", "the age of the newest applied event, per projection", "with no lag metric, a stalled projection is invisible: the write side succeeds, the pages load, and the data stops moving"),
   ("Rebuild", "is the recovery path and the deployment path for a projection change", "a shadow table, a replay, a comparison, a swap", "a rebuild that has never been run is a theory, and the first time it runs is usually during an incident when its duration matters"),
  ),
 },
}}

VIDEOS = {
 "What CQRS is: two models, not two databases": {
  "id": "SvjdJoNPcHs", "title": "Mastering CQRS in Just 5 Minutes",
  "channel": "ByteMonk", "length": "5:48", "views": "72,354",
  "why": "Five minutes that separate the model from the database, which is the distinction this page opens with. Short enough to watch twice, and it does not smuggle in a broker.",
 },
 "Why reads and writes want different shapes": {
  "id": "vNplj9LwQSw", "title": "CQRS System Design Pattern",
  "channel": "Piyush Garg", "length": "33:22", "views": "96,555",
  "why": "A system design walkthrough that spends its time on why the two shapes diverge and what it costs, rather than on the diagram. The most useful long treatment here of the reasoning behind the split.",
 },
 "The write side: commands, aggregates and invariants": {
  "id": "85YbMEb1qkQ", "title": "How to Implement the CQRS Pattern in Clean Architecture (from scratch)",
  "channel": "Milan Jovanović", "length": "17:35", "views": "125,898",
  "why": "Builds the write side from scratch with commands, handlers and aggregates, which is the part of CQRS that has to be right. .NET, and the structure transfers to any language.",
 },
 "The read side: projections and eventual consistency": {
  "id": "Spp-uzXzzdE", "title": "CQRS in Python: Clean Reads, Clean Writes",
  "channel": "ArjanCodes", "length": "22:24", "views": "45,874",
  "why": "A Python implementation with both sides shown, including the read model as a separate shape, which is exactly this concept. Python makes the mechanics visible without framework noise.",
 },
 "Event sourcing with CQRS: the pairing and its cost": {
  "id": "p0wimdpCNGk", "title": "Event Sourcing and CQRS Explained | When should you use them?",
  "channel": "Marco Lenzo", "length": "12:36", "views": "10,600",
  "why": "The only video here that treats the two patterns as separate decisions and asks when each is worth it, which is the argument this concept makes. Small channel, and the framing is the reason it is here.",
 },
 "A walkthrough: the same request in both models": {
  "id": "5aznkIEvkKc", "title": "CQRS & Event Sourcing Code Walk-Through",
  "channel": "CodeOpinion", "length": "14:35", "views": "56,242",
  "why": "Walks a single flow through the write side and the read side in code, which is the concrete version of this concept. Practical, and it shows the seams rather than the theory.",
 },
 "When CQRS is wrong": {
  "id": "1gq1sbyQbuU", "title": "CQRS Explained in 4 Mins | What is CQRS? Pros & Cons",
  "channel": "Master AWS with Yan", "length": "5:20", "views": "2,773",
  "why": "Four minutes with the cons stated plainly, which is the part most CQRS videos skip. A small channel, and it is the shortest honest list of reasons not to adopt it.",
 },
 "CQRS at scale: a real system, and the operations it needs": {
  "id": "E-7TBZxmkXE", "title": "Event Sourcing & CQRS | Stock Exchange Microservices Architecture | System Design",
  "channel": "Tech Primers", "length": "17:12", "views": "35,100",
  "why": "A trading system designed with both patterns, which is the case where the audit requirement genuinely justifies event sourcing. Seventeen minutes, and the operational details are what make it useful.",
 },
}

# the two standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "Sagas and process managers",
  "body": "A command against one aggregate is a transaction. A business process that spans several aggregates, reserve the stock, charge the card, create the shipment, is not, and a saga is how that gets coordinated without a distributed transaction. Two shapes exist. Choreography has each service react to the previous event and emit its own, which is decoupled and hard to follow once there are six steps. Orchestration has a process manager that knows the sequence, sends the commands, waits for the replies and decides what happens on a failure, which is easier to reason about and becomes a single place where the flow lives. Either way the mechanism is compensation rather than rollback: the card charge is refunded, the stock is released, and each compensating action has to be idempotent because the saga will be retried. The part that decides whether it survives production is state: a process manager persists where each saga is, so a restart resumes rather than loses the middle of a checkout.",
  "code": r'''# an orchestrated saga: persisted state, explicit steps, compensation on failure
from dataclasses import dataclass, field
from enum import Enum

class Step(str, Enum):
    RESERVE = "reserve_stock"
    CHARGE = "charge_card"
    SHIP = "create_shipment"
    DONE = "done"
    COMPENSATED = "compensated"

@dataclass
class CheckoutSaga:
    order_id: str
    state: Step = Step.RESERVE
    done: list[str] = field(default_factory=list)     # what succeeded, so compensation knows
    attempts: int = 0

    def advance(self, services) -> "CheckoutSaga":
        try:
            if self.state is Step.RESERVE:
                services.stock.reserve(self.order_id); self.done.append("stock"); self.state = Step.CHARGE
            elif self.state is Step.CHARGE:
                services.payments.charge(self.order_id); self.done.append("charge"); self.state = Step.SHIP
            elif self.state is Step.SHIP:
                services.shipping.create(self.order_id); self.done.append("shipment"); self.state = Step.DONE
        except Exception:
            self.attempts += 1
            if self.attempts >= 3:
                self.compensate(services)
        return self

    def compensate(self, services) -> None:
        for action in reversed(self.done):            # undo in reverse order, idempotently
            {"charge": services.payments.refund,
             "stock": services.stock.release,
             "shipment": services.shipping.cancel}[action](self.order_id)
        self.state = Step.COMPENSATED''',
  "lang": "python"},
 {"name": "Polyglot persistence",
  "body": "Once the read side is a projection rather than a table next to the write side, the read model can live in whatever store answers the question best, and that is the point of the split: a document store for a product page, a search index for the catalogue, a columnar warehouse for the reporting view, a cache for the hot list. The write side stays in the transactional database that enforces the invariants. Two costs come with it. Every additional store is another thing to operate, back up, secure and monitor, so the number of stores should be justified by a query shape that the primary database genuinely cannot serve, not by preference. And each projection needs its own rebuild path, since a search index with a mapping change is a reindex, not a migration, which means the events have to be replayable or the source has to be re-read. The rule that keeps this from sprawling is one store per query shape with a named owner, and no store that exists because it was interesting.",
  "code": r'''# one write model, three read models, each in the store that answers its question
import json

WRITE_DB = "postgres://orders"          # invariants, transactions, the source of truth
READ_STORES = {
    "order_summary": "redis",           # one row per order, read on every page
    "order_search":  "opensearch",      # full text over items, filters, facets
    "order_analytics": "bigquery",      # aggregates over months
}

def project(event: dict) -> None:
    """One event, three projections, each idempotent on the event id."""
    if event["type"] != "order.updated":
        return
    summary = {"id": event["order_id"], "status": event["status"],
               "total_minor": event["total_minor"]}
    redis.set(f"order:{event['order_id']}", json.dumps(summary))          # cache
    opensearch.index(index="orders", id=event["order_id"], body=summary)   # search
    bigquery.insert_rows_json("acme.analytics.order_events", [event])      # analytics

# and the operational half: each projection can be rebuilt from the log
def rebuild(store: str, events: list[dict]) -> int:
    redis.flushdb() if store == "order_summary" else None
    for e in events:
        project(e)
    return len(events)''',
  "lang": "python"},
]
