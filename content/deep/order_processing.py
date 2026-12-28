# -*- coding: utf-8 -*-
"""Deep page: order processing."""

from diagrams import chain, steps

PAGE = {
 'title': 'Order processing',
 'standfirst': 'Order processing is what happens after the payment succeeds and before the customer gets a parcel. It is the least glamorous system in commerce and the one that decides whether the business looks competent, because every failure here reaches a customer as a wrong parcel, a missing refund or silence.',
 'what': {
  'plain': 'Order processing takes a paid order and turns it into shipments: it allocates stock, decides which warehouse and courier, tells the warehouse what to pick, tracks the parcels, handles the exceptions, and pays refunds when something goes wrong. In code it is a state machine per order and per line item, an event log of what happened, a set of consumers that each own one downstream system, and a reconciliation that runs every day because at least one consumer will have missed something.',
  'picture': 'A brand ships 3,000 orders a day from two warehouses. An order with three items can leave in two parcels, one from each warehouse, and the customer must be told which parcel has what. When the second parcel is delayed the order is not "shipped" and it is not "pending": it is partly fulfilled, and the UI, the support tool and the refund policy all have to understand that state.',
  'aside': 'The hard part is not the happy path, it is the exceptions: a partial refund on a split order, a parcel lost in transit, a warehouse that goes offline mid-pick. Those are the states a naive order table cannot express, and they are where the support tickets come from.',
 },
 'why': {
  'problem': 'Every commerce business eventually has an order nobody can explain: paid twice, shipped twice, refunded but still marked delivered. The cause is almost never the payment provider. It is two systems disagreeing about an order because the step between them was not atomic and nothing was idempotent.',
  'before': 'Before order management systems, a warehouse received a printed pick list and a person marked it done. The order state lived in the warehouse, the payment lived in the bank, and reconciliation was a person with a spreadsheet at month end. The software version of that is a set of services that each own one fact, plus the plumbing that keeps the facts consistent.',
  'aside': 'This is the page where the distributed systems vocabulary earns its keep: sagas, compensation, the outbox pattern, idempotent consumers, dead letters. Each one exists because of a specific failure that costs real money.',
 },
 'concepts': [
  {'name': 'The order lifecycle and who owns each state',
   'body': 'An order is not one state, it is several states at different levels. The order header has a status (created, allocated, partly shipped, shipped, delivered, cancelled, returned). Each line item has its own state, because items ship separately. Each shipment has a state (packed, dispatched, in transit, delivered, lost). The rule that keeps this sane is that one system owns each fact and everything else derives from it: the warehouse owns what was picked, the courier owns where the parcel is, your database owns what the customer paid. The failure mode is a single status column that tries to describe all of it, so support cannot tell "shipped" meaning one of three items left from "shipped" meaning all of them did. A second useful rule: never let two systems write the same field, because whichever writes last wins and the loser is invisible until a customer complains.',
   'code': '''CREATE TABLE orders (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(26) NOT NULL UNIQUE,
  status ENUM('created','allocated','partly_shipped','shipped','delivered','cancelled','returned') NOT NULL,
  paid_total DECIMAL(12,2) NOT NULL,
  refunded_total DECIMAL(12,2) NOT NULL DEFAULT 0,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB;

CREATE TABLE order_lines (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  sku VARCHAR(64) NOT NULL,
  qty INT NOT NULL,
  status ENUM('pending','allocated','shipped','delivered','returned','cancelled') NOT NULL DEFAULT 'pending',
  shipment_id BIGINT UNSIGNED NULL,
  KEY idx_order (order_id)
) ENGINE=InnoDB;

-- the header status is derived, never typed by hand
UPDATE orders o SET o.status = 'partly_shipped'
WHERE o.id = ? AND o.status = 'allocated'
  AND EXISTS (SELECT 1 FROM order_lines l WHERE l.order_id = o.id AND l.status = 'shipped')
  AND EXISTS (SELECT 1 FROM order_lines l WHERE l.order_id = o.id AND l.status <> 'shipped');''',
   'lang': 'sql'},
  {'name': 'Sagas: compensation when a step fails',
   'body': 'An order touches several systems that cannot share a transaction: stock, payment, the warehouse, the courier. A saga replaces the missing transaction with a sequence of local transactions and a compensating action for each step that already succeeded. If stock is reserved and then the courier rejects the address, the compensation is to release the stock. Orchestration puts the sequence in one place that calls each step and decides what to undo; choreography lets each service react to events. Orchestration is easier to reason about when the sequence is the business process, which an order is. The failure mode is a saga with no compensation for one step, so a failure at step four leaves steps one to three applied forever. Write the compensations at the same time as the steps, and log every compensation that itself fails, because a failed undo is a human problem, not a retry.',
   'code': '''async function placeOrder(cmd) {
  const done = [];                     // what to undo, in reverse order
  try {
    const reservation = await stock.reserve(cmd.lines);      done.push(() => stock.release(reservation.id));
    const payment = await payments.capture(cmd.paymentId);   done.push(() => payments.refund(payment.id));
    const shipment = await shipping.create(cmd.address, cmd.lines); done.push(() => shipping.cancel(shipment.id));
    return await orders.markAllocated(cmd.orderId, { reservation, payment, shipment });
  } catch (err) {
    for (const undo of done.reverse()) {
      try { await undo(); } catch (e) { deadLetter.push({ cmd, step: String(undo), error: e.message }); }
    }
    await orders.markFailed(cmd.orderId, err.message);
    throw err;
  }
}''',
   'lang': 'js'},
  {'name': 'The transactional outbox',
   'body': 'The dual write problem is writing to the database and publishing an event as two separate operations: one succeeds, the other fails, and the two systems disagree forever. The outbox fixes it by writing the event into a table in the same transaction as the state change, then having a relay read that table and publish. The relay can be a poller or a change data capture stream; either way it is at least once, so consumers must deduplicate. The failure mode without an outbox is an order that is paid in your database and invisible to the warehouse, which is the most expensive bug in this domain because the customer has been charged for something nobody is packing. The relay matters as much as the table: it has to publish in order, retry on failure, and expose its lag, or you have swapped one silent failure for another.',
   'code': '''BEGIN;
UPDATE orders SET status = 'allocated' WHERE id = ? AND status = 'created';
INSERT INTO outbox (id, aggregate_id, type, payload, created_at)
VALUES (UUID(), ?, 'order.allocated', ?, NOW(3));
COMMIT;
-- the state change and the event are one atomic fact

-- the relay: order by id, publish, mark, never skip
SELECT id, type, payload FROM outbox WHERE published_at IS NULL ORDER BY id LIMIT 100;
-- after a successful publish:
UPDATE outbox SET published_at = NOW(3) WHERE id IN (...);''',
   'lang': 'sql'},
  {'name': 'Retries, backoff and dead letters',
   'body': 'Every consumer will fail sometimes: the warehouse API is down, a payload is malformed, a dependency returns a 500 for an hour. Retrying is right, retrying immediately and forever is not. Retry a bounded number of times with exponential backoff and jitter, then park the message in a dead letter queue with the reason attached, and make the parking visible. Distinguish retryable from permanent failures, because retrying a 400 for a day achieves nothing but a full queue. The failure mode is a poison message at the head of a partition: one malformed order blocks every order behind it, and the queue depth climbs while the on-call engineer looks at the database. Alert on the dead letter count by type, not on the total, because one malformed payload class is a bug and a thousand timeouts is an outage.',
   'code': '''async function handle(message) {
  const attempt = message.attempts + 1;
  try {
    await process(message);
  } catch (err) {
    const permanent = err.status >= 400 && err.status < 500;
    if (permanent || attempt >= 5) {
      await deadLetters.park({ message, attempts: attempt, reason: err.message });  // with the payload
      metrics.increment("orders.dlq", { type: message.type });
      return;
    }
    await queue.retry(message, { delayMs: Math.min(2 ** attempt * 500, 30000) * (0.5 + Math.random()) });
  }
}

-- and a daily look at what is parked, because a dead letter queue nobody reads is a data loss
SELECT type, COUNT(*) FROM dead_letters WHERE created_at > NOW() - INTERVAL 1 DAY GROUP BY type;''',
   'lang': 'js'},
  {'name': 'Allocation, split orders and partial shipments',
   'body': 'Allocation decides which warehouse holds which line, and it is where split orders come from: three items in stock in Mumbai and one only in Delhi means two parcels. Model a shipment as its own entity with its own lines and its own tracking number, and let the order header status be derived from its shipments. Then the UI can say "2 of 4 items shipped" without lying, and support can answer the question the customer actually asked. The failure mode is allocation done by availability at checkout rather than at allocation time, so two warehouses both think they have the last unit and the order waits for a stock correction that nobody schedules. Allocate at the moment you commit to fulfil, and write the allocation down, so the decision can be explained to a customer a week later.',
   'code': '''CREATE TABLE shipments (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  warehouse_id INT NOT NULL,
  courier VARCHAR(32) NULL,
  awb VARCHAR(64) NULL,                 -- tracking number
  status ENUM('packed','dispatched','in_transit','delivered','lost','returned') NOT NULL,
  dispatched_at DATETIME(3) NULL,
  KEY idx_order (order_id)
) ENGINE=InnoDB;

-- allocate per warehouse, atomically, and record the decision
UPDATE stock SET reserved = reserved + ?
WHERE sku = ? AND warehouse_id = ? AND available - reserved >= ?;
-- 0 rows: try the next warehouse, and only then split the order

-- what the customer sees: derived, not stored twice
SELECT o.public_id,
       SUM(l.status = 'shipped') AS shipped_lines,
       COUNT(*) AS total_lines
FROM orders o JOIN order_lines l ON l.order_id = o.id
WHERE o.public_id = ? GROUP BY o.public_id;''',
   'lang': 'sql'},
  {'name': 'Warehouse and ERP integration',
   'body': 'A warehouse management system wants a pick list and returns a dispatch confirmation. An ERP wants invoices and returns stock and credit notes. Both are systems you do not control, both have their own idea of an order id, and both will be down at the worst moment. Integrate over a queue or a webhook with an idempotency key per order, keep a mapping table between your order id and theirs, and never let a synchronous call to a warehouse sit inside a customer request. The failure mode is the integration that works in staging because the warehouse was up, and fails in production by silently dropping orders when it is not. Assume every partner API is slow, occasionally broken and has no idempotency support, and design the mapping table and the queue around that assumption rather than around their documentation.',
   'code': '''CREATE TABLE external_refs (
  entity VARCHAR(32) NOT NULL,        -- 'order' | 'shipment' | 'invoice'
  internal_id VARCHAR(64) NOT NULL,
  system VARCHAR(32) NOT NULL,        -- 'wms' | 'erp' | 'courier'
  external_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (entity, internal_id, system),
  UNIQUE KEY uniq_external (system, external_id)
) ENGINE=InnoDB;

-- push the pick list with a key the warehouse can dedupe on
await wms.createPickList({
  reference: order.publicId,          // your id, stable across retries
  lines: order.lines.map(l => ({ sku: l.sku, qty: l.qty })),
}, { idempotencyKey: `pick:${order.publicId}` });

-- and record their id the moment they answer
await externalRefs.upsert({ entity: "order", internalId: order.publicId, system: "wms", externalId: res.id });''',
   'lang': 'js'},
  {'name': 'Refunds, partial refunds and cancellations',
   'body': 'A refund is not a status change, it is a new money movement with its own id, its own amount and its own state at the provider. Partial refunds are the normal case once orders split: one of three items is returned, so one third of the order is refunded and the rest stands. Model a refund as a row with a provider id, a reason, the lines it covers and an amount, then derive refunded_total from those rows rather than incrementing a column you can never audit. Cancellation before dispatch is a different operation from a return after delivery, and mixing them in one endpoint is how customers get refunded twice. The failure mode is a refund retried after a timeout, which the provider treats as a second refund unless you send the same idempotency key.',
   'code': '''CREATE TABLE refunds (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  provider_refund_id VARCHAR(64) NULL,
  amount DECIMAL(12,2) NOT NULL,
  reason ENUM('cancelled','returned','damaged','goodwill') NOT NULL,
  status ENUM('requested','processing','done','failed') NOT NULL,
  idempotency_key VARCHAR(64) NOT NULL,
  UNIQUE KEY uniq_idem (idempotency_key),
  KEY idx_order (order_id)
) ENGINE=InnoDB;

-- the refund call, safe to retry
const refund = await gateway.refunds.create({
  payment_id: payment.id, amount: paise(amount), reason,
}, { idempotencyKey: `refund:${orderId}:${lineIds.join(",")}` });

-- refunded_total is derived, so it cannot drift from the rows
SELECT o.public_id, o.paid_total, COALESCE(SUM(r.amount), 0) AS refunded
FROM orders o LEFT JOIN refunds r ON r.order_id = o.id AND r.status = 'done'
WHERE o.public_id = ? GROUP BY o.public_id;''',
   'lang': 'sql'},
  {'name': 'Returns and reverse logistics',
   'body': 'A return moves stock backwards: the customer ships the item, the warehouse receives it, someone inspects it, and only then is the refund released and the unit put back on sale or written off. That is a second state machine, per returned item, and it needs its own id and its own events. The commercial rules live here too: a return window, which items are returnable, who pays the shipping, and what happens to a returned item that cannot be resold. The failure mode is refunding on the return request rather than on receipt, which is how a business refunds items it never gets back, and the inverse, receiving stock into available inventory before anyone inspects it, which sells damaged goods to the next customer. Both mistakes are expensive in different ways, and both are avoided by making inspection a required state rather than a note in a support tool.',
   'code': '''CREATE TABLE returns (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_line_id BIGINT UNSIGNED NOT NULL,
  status ENUM('requested','in_transit','received','inspected','refunded','rejected') NOT NULL,
  condition_result ENUM('resellable','damaged','missing') NULL,
  received_at DATETIME(3) NULL,
  UNIQUE KEY uniq_line (order_line_id)   -- one open return per line
) ENGINE=InnoDB;

-- stock only moves after inspection, and the disposition decides where
UPDATE stock SET available = available + 1
WHERE sku = ? AND warehouse_id = ? AND ? = 'resellable';
-- damaged goes to a quarantine bucket, never to available

-- the refund is released by the return, not by the request
UPDATE returns SET status = 'refunded' WHERE id = ? AND status = 'inspected';''',
   'lang': 'sql'},
 ],
  'worked': [
   {'title': 'The order that shipped twice',
    'problem': 'A customer receives two identical parcels. The order shows one shipment. The warehouse picked twice, because the pick-list consumer processed the same message twice after a broker redelivery, and the warehouse API created a new pick list for each call.',
    'steps': [
     {'text': 'Confirm the redelivery from the consumer log rather than guessing, and count how often it happens.',
      'code': '''SELECT type, COUNT(*) FROM dead_letters GROUP BY type;   -- nothing here
-- the log, though, shows two handles for one message id
grep "order.allocated" /var/log/orders-consumer.log | awk '{print $5}' | sort | uniq -c | sort -rn | head''',
      'lang': 'bash'},
     {'text': 'Make the consumer idempotent by recording the event id in the same transaction as the effect.',
      'code': '''BEGIN;
INSERT INTO processed_events (event_id) VALUES (?) ON DUPLICATE KEY UPDATE event_id = event_id;
-- affected rows 0 means already processed: stop here
INSERT INTO pick_lists (order_id, reference) VALUES (?, ?);
COMMIT;''',
      'lang': 'sql'},
     {'text': 'Make the outbound call safe too, because a redelivery can happen after the commit and before the ack.',
      'code': '''await wms.createPickList(payload, { idempotencyKey: `pick:${order.publicId}` });
// the warehouse returns the same pick list for the same key instead of creating a second''',
      'lang': 'js'},
     {'text': 'Replay the same event five times against staging and count pick lists.',
      'code': '''for i in $(seq 5); do curl -s -X POST localhost:3000/_replay -d '{"eventId":"evt_8812"}'; done
SELECT COUNT(*) FROM pick_lists WHERE order_id = '01J8...';   -- 1''',
      'lang': 'bash'}],
    'final': 'A consumer that can see the same message any number of times, and an outbound call that cannot create a second pick list even if it tries.'},
   {'title': 'The order stuck in allocated for two days',
    'problem': 'Thirty orders are paid and allocated, but the warehouse never received them. The code published the event after the database commit, and the process was killed in the gap by a deploy. The event was never sent and nothing noticed.',
    'steps': [
     {'text': 'Find the gap by state age, and count how many orders are in it.',
      'code': '''SELECT status, COUNT(*) FROM orders
WHERE created_at > NOW() - INTERVAL 7 DAY GROUP BY status;
-- allocated: 31, all older than an hour''',
      'lang': 'sql'},
     {'text': 'Replace the dual write with an outbox row written in the same transaction as the state change.',
      'code': '''BEGIN;
UPDATE orders SET status='allocated' WHERE id=? AND status='created';
INSERT INTO outbox (id, aggregate_id, type, payload) VALUES (UUID(), ?, 'order.allocated', ?);
COMMIT;''',
      'lang': 'sql'},
     {'text': 'Run a relay that publishes unpublished rows in order, with a lag metric.',
      'code': '''const rows = await db.query(
  "SELECT id, type, payload FROM outbox WHERE published_at IS NULL ORDER BY id LIMIT 100");
for (const r of rows) {
  await bus.publish(r.type, r.payload);
  await db.query("UPDATE outbox SET published_at = NOW(3) WHERE id = ?", [r.id]);
}
metrics.gauge("outbox.lag_seconds", await db.one("SELECT TIMESTAMPDIFF(SECOND, MIN(created_at), NOW()) s FROM outbox WHERE published_at IS NULL"));''',
      'lang': 'js'},
     {'text': 'Replay the stuck orders through the same path and verify the warehouse has all of them.',
      'code': '''-- republish by hand once, from the outbox, never by re-running business logic
INSERT INTO outbox (id, aggregate_id, type, payload)
SELECT UUID(), o.public_id, 'order.allocated', JSON_OBJECT('orderId', o.public_id)
FROM orders o WHERE o.status='allocated' AND o.created_at < NOW() - INTERVAL 1 HOUR;''',
      'lang': 'sql'}],
    'final': 'A state change and its event written as one fact, a relay with a lag metric, and a replay path that does not re-run the business logic.'},
   {'title': 'The refund that was paid twice',
    'problem': 'A customer returns one of three items. Support issues the refund, the request times out, support clicks again, and the provider refunds twice. The order now shows more refunded than paid.',
    'steps': [
     {'text': 'Reconcile the refunds table against the provider report, which is the only source of truth.',
      'code': '''SELECT r.id, r.amount, p.amount AS provider_amount, p.created_at
FROM refunds r JOIN provider_settlement p ON p.order_id = r.order_id AND p.type='refund'
WHERE r.order_id = ?;''',
      'lang': 'sql'},
     {'text': 'Make the refund idempotent at both ends: a key derived from what is being refunded, and a unique index on it.',
      'code': '''ALTER TABLE refunds ADD UNIQUE KEY uniq_idem (idempotency_key);
-- key = refund:<orderId>:<sorted line ids>, so the same intent is the same key''',
      'lang': 'sql'},
     {'text': 'Derive refunded_total from the rows instead of incrementing a column, and add a constraint that it cannot exceed the paid amount.',
      'code': '''SELECT o.paid_total, COALESCE(SUM(r.amount),0) refunded
FROM orders o LEFT JOIN refunds r ON r.order_id=o.id AND r.status='done'
WHERE o.id=? GROUP BY o.id;
-- application check plus a nightly alert where refunded > paid''',
      'lang': 'sql'},
     {'text': 'Prove it: fire the same refund request three times and count provider refunds.',
      'code': '''for i in 1 2 3; do curl -s -X POST localhost:3000/refunds -H 'idempotency-key: refund:01J8:line3' \\
  -d '{"orderId":"01J8","lineIds":["line3"]}'; done
# one provider refund, two replays answered from the stored result''',
      'lang': 'bash'}],
    'final': 'Refunds that are rows with keys rather than a counter, and a derived total that a retry cannot inflate.'},
   {'title': 'The split shipment nobody explained',
    'problem': 'An order with four items ships from two warehouses. The customer gets one tracking number, the app says "shipped", and then support gets a ticket asking where the other two items are. The second parcel was never dispatched because the first shipment update overwrote the order status.',
    'steps': [
     {'text': 'Reproduce the overwrite: two shipment events, both writing the order header.',
      'code': '''UPDATE orders SET status='shipped' WHERE id=?;   -- shipment 1
UPDATE orders SET status='shipped' WHERE id=?;   -- shipment 2, same value, hides the split''',
      'lang': 'sql'},
     {'text': 'Move the truth to the shipment and line level, and derive the header from them.',
      'code': '''UPDATE order_lines SET status='shipped', shipment_id=? WHERE id IN (...);
-- then recompute the header once, from the lines
UPDATE orders o SET o.status = CASE
  WHEN NOT EXISTS (SELECT 1 FROM order_lines l WHERE l.order_id=o.id AND l.status<>'shipped') THEN 'shipped'
  ELSE 'partly_shipped' END
WHERE o.id=?;''',
      'lang': 'sql'},
     {'text': 'Send one notification per shipment, with the items it contains, instead of one per order.',
      'code': '''await notify.shipmentDispatched({
  orderId, awb, courier,
  items: shipment.lines.map(l => ({ name: l.name, qty: l.qty })),
  remaining: order.lines.filter(l => l.status !== 'shipped').length,
});''',
      'lang': 'js'},
     {'text': 'Check the customer-facing state for a split order in staging, then in production for real split orders.',
      'code': '''SELECT o.public_id, o.status, COUNT(DISTINCT s.id) shipments, COUNT(l.id) lines
FROM orders o JOIN order_lines l ON l.order_id=o.id LEFT JOIN shipments s ON s.order_id=o.id
GROUP BY o.public_id HAVING shipments > 1 LIMIT 5;''',
      'lang': 'sql'}],
    'final': 'A header status that is derived from the lines, one notification per parcel with its contents, and a query that finds every split order so support can see them.'}],
  'mistakes': [
   {'title': 'Writing to the database and publishing the event separately',
    'wrong': '''await db.query("UPDATE orders SET status='allocated' WHERE id=?", [id]);
await bus.publish("order.allocated", { id });        // a crash here loses the event''',
    'right': '''an outbox row in the same transaction, published by a relay''',
    'why': 'The two writes can disagree, and the failure is silent: the order looks fine in your database and does not exist for the warehouse. You find it as orders that are paid and allocated but never picked, usually after a deploy, and always in a batch because the crash hit many requests at once. Write the event in the same transaction as the state change and let a relay publish it with a lag metric.'},
   {'title': 'A consumer that is not idempotent',
    'wrong': '''async function onOrderAllocated(msg) { await wms.createPickList(msg.order); }''',
    'right': '''record the event id in the same transaction as the effect, and key the outbound call too''',
    'why': 'Every broker delivers at least once, so a redelivery after a timeout or a restart is normal, and each redelivery creates a second pick list, a second email or a second parcel. You find it as duplicates that cluster after deploys or incidents, never in quiet periods. Deduplicate on the event id inside the transaction that applies the effect, and send an idempotency key on the outbound call as well.'},
   {'title': 'One status column for a multi-parcel order',
    'wrong': '''orders.status ENUM('pending','shipped','delivered')''',
    'right': '''status per line and per shipment, with the header derived from them''',
    'why': 'An order that ships in two parcels has two truths, and a single column can only hold one of them, so the second update overwrites the first and the customer is told everything shipped when half of it did. You find it as "where is the rest of my order" tickets, and as a support tool that cannot answer the question. Model shipments as entities with their own lines and tracking, and derive the header.'},
   {'title': 'Retrying a failure forever',
    'wrong': '''while (true) { try { await handle(msg); break; } catch (e) {} }''',
    'right': '''bounded retries with backoff, then a dead letter queue with the payload and the reason''',
    'why': 'A permanent failure, like a malformed payload or a 400 from the warehouse, never succeeds, so the retry loop spins, the queue backs up behind the poison message, and everything stops while the CPU burns. You find it as queue depth climbing with a flat success rate, and as one partition with no consumer progress. Classify permanent versus transient, cap the attempts, park what fails, and alert on the parked count.'},
   {'title': 'Treating a refund as a status change',
    'wrong': '''UPDATE orders SET status='refunded' WHERE id=?;   -- no amount, no provider id, no key''',
    'right': '''a refunds table with amount, reason, provider id and an idempotency key, and a derived total''',
    'why': 'Partial refunds, retries and multiple refunds on one order all collapse into a single status, so nobody can say how much was refunded, to which payment, or twice. You find it in the monthly reconciliation as refunds exceeding payments, and in support as a customer who was refunded once and told twice. Model each refund as a row with a key, and derive the totals.'}],
  'interview': [
   {'q': 'What does order processing actually own?',
    'a': 'Everything between a paid payment and a delivered parcel: allocation, warehouse instructions, shipment tracking, exceptions, refunds and returns. The core is a state machine per order and per line, with an event for every transition, and one system owning each fact. The warehouse owns what was picked, the courier owns where the parcel is, my database owns what was paid.'},
   {'q': 'Why not one status column on the order?',
    'a': 'Because an order that ships in two parcels has two truths at once, and a single column forces you to overwrite one of them. Line items and shipments carry the real state, and the header is derived. That is what lets the UI say two of four items shipped and support answer the question the customer asked.'},
   {'q': 'What is a saga and why do you need one here?',
    'a': 'A sequence of local transactions across systems that cannot share one, with a compensating action for each step that already succeeded. Reserving stock, capturing payment and creating a shipment cannot be atomic, so if the shipment fails I release the stock and refund. The important part is that every forward step has a written compensation, or a failure leaves the earlier steps applied forever.'},
   {'q': 'Orchestration or choreography?',
    'a': 'Orchestration when the sequence is the business process and someone has to be able to answer what state it is in, which is the case for an order. Choreography when services are genuinely independent and the flow is simple. I would not mix them in one flow, because then nobody can tell you the current state without reading every service.'},
   {'q': 'What is the outbox pattern and what problem does it solve?',
    'a': 'The dual write problem: writing to the database and publishing an event as two operations means one can fail and leave the systems disagreeing. The outbox writes the event into a table in the same transaction as the state change, and a relay publishes it later, at least once. Consumers then have to be idempotent, which they should be anyway.'},
   {'q': 'How do you make a consumer idempotent?',
    'a': 'Record the event id inside the same transaction as the effect, so a redelivery hits the unique key and stops. And make the outbound call idempotent too, with a key derived from the aggregate, because a redelivery can arrive after the commit and before the acknowledgement. Both halves are needed; either alone still produces duplicates.'},
   {'q': 'What do you do with a message that keeps failing?',
    'a': 'Classify it. A 400 or a malformed payload is permanent, so park it immediately. A timeout or a 503 is transient, so retry with exponential backoff and jitter, a bounded number of times, then park it with the payload and the reason. Then alert on the parked count and review it, because a dead letter queue nobody reads is silent data loss.'},
   {'q': 'How do you handle partial refunds on a split order?',
    'a': 'A refund is a row with an amount, a reason, the lines it covers, a provider id and an idempotency key. The order refunded total is derived from those rows, so it cannot drift. The key is derived from the intent, order plus sorted line ids, so clicking twice does not refund twice, and the provider receives the same key.'},
   {'q': 'When does stock move on a return?',
    'a': 'On inspection, not on the request. The return goes requested, in transit, received, inspected, and only then does the disposition decide where the unit goes: back to available if resellable, to quarantine if damaged. The refund is released by the inspection too, because refunding on the request is how a business pays for items it never gets back.'},
   {'q': 'What would you monitor on an order pipeline?',
    'a': 'Order count by state with the age of the oldest order in each, outbox lag, dead letter count by type, the ratio of allocations to pick-list acknowledgements, shipments with no tracking update in 48 hours, refunds where the total exceeds the paid amount, and a daily reconciliation against the payment provider and the warehouse.'}],
  'practice': [
   {'task': 'Design the schema for an order that can ship in several parcels, and write the queries that produce the customer-facing status and the support view.',
    'good': 'Shipments and lines carrying the state, a derived header, and two queries that answer "what shipped" and "what is left". A good answer shows a split order as a test case.'},
   {'task': 'Take a consumer that calls a warehouse API and make it idempotent end to end, then prove it by replaying the same event five times.',
    'good': 'The event id recorded in the transaction with the effect, an idempotency key on the outbound call, and a count showing one pick list after five deliveries. A good answer says what happens if the process dies between the call and the commit.'},
   {'task': 'Implement a refund endpoint with idempotency and a derived total, then hit it three times with one key and once with a different key.',
    'good': 'One refund for the repeated key, a second refund for the different key, and a total that matches the rows. A good answer also covers what the provider does with a duplicate key.'}],
  'next': [
   ('microservices.io, saga pattern', 'https://microservices.io/patterns/data/saga.html'),
   ('microservices.io, transactional outbox', 'https://microservices.io/patterns/data/transactional-outbox.html'),
   ('AWS, transactional outbox with DynamoDB streams', 'https://aws.amazon.com/blogs/database/implementing-the-outbox-pattern-with-amazon-dynamodb/'),
   ('Stripe docs, refunds and idempotency', 'https://docs.stripe.com/refunds'),
   ('Shopify docs, order and fulfillment APIs', 'https://shopify.dev/docs/api/admin-graphql/latest/objects/Fulfillment'),
   ],
}

VIDEOS = {
 'The order lifecycle and who owns each state': {
  'id': 'PhbExSoi4TI', 'title': 'Day 2: Order Life Cycle, How OMS Works & Business Capabilities', 'channel': 'Salesforce QuestNest',
  'length': '23:26', 'views': '1.4K',
  'why': 'Walks the order lifecycle as a business process and names who touches each stage, which is the map to model before the schema. Small channel and a commerce-ops view rather than code, so pair it with the derived-status SQL on this page.'},
 'Sagas: compensation when a step fails': {
  'id': 'hkQhqDmriKA', 'title': 'The SAGA Design Pattern Explained in 6 MINUTES | Orchestration vs Choreography', 'channel': 'Marco Lenzo',
  'length': '6:48', 'views': '39K',
  'why': 'Six minutes that draw both styles and show what a compensating action is, which is the whole idea an order needs. It does not use commerce examples, so the mapping to stock and payment is on this page.'},
 'The transactional outbox': {
  'id': '7Js-4GuNogM', 'title': 'The Outbox Pattern is seriously underrated...', 'channel': 'Software Developer Diaries',
  'length': '15:37', 'views': '119K',
  'why': 'Starts from the dual write failure and builds the outbox with a relay, which is the order this page teaches it. The most-watched clear explanation of the pattern I found.'},
 'Retries, backoff and dead letters': {
  'id': 'aNBSd7T-RGA', 'title': 'Kafka Error Handling with Spring Boot | Retry Strategies & Dead Letter Topics | JavaTechie', 'channel': 'Java Techie',
  'length': '28:34', 'views': '62K',
  'why': 'Shows retry topics and a dead letter topic configured and then used, which is the part that is hard to get right from docs alone. The Spring code is incidental; the policy is what transfers.'},
 'Allocation, split orders and partial shipments': {
  'id': 'dXdTQEESxwI', 'title': 'How to Design a Scalable E-Commerce Inventory System (Episode 2)', 'channel': 'LevelUp With Suhail',
  'length': '14:32', 'views': '262',
  'why': 'Continues an inventory design into allocation and multi-warehouse decisions, which is where split orders come from. Small channel, and the only English video I found that stays on allocation rather than on catalogue browsing.'},
 'Warehouse and ERP integration': {
  'id': 'Ff5sFuXfTAg', 'title': 'How WMS Controls an Automated Warehouse | WMS Explained', 'channel': 'Warehouse Tech',
  'length': '9:08', 'views': '2.8K',
  'why': 'Shows what a warehouse system actually does with an order, which is what you need to design the integration and the failure handling. Small channel; it explains the other side of the API, which most engineering videos skip.'},
 'Refunds, partial refunds and cancellations': {
  'id': 'jgcn0mB9ABk', 'title': 'Design a Payment System Like Stripe | System Design Interview', 'channel': 'Sarthak Vinayaka',
  'length': '18:41', 'views': '7.9K',
  'why': 'Covers the ledger view of payments, refunds and idempotency together, which is the mindset that stops a refund from being a status change. It is a design walkthrough, so the SQL here is where the detail lives.'},
 'Returns and reverse logistics': {
  'id': 'r8u-vPd6igg', 'title': 'What is Reverse Logistics ?', 'channel': 'Daily Logistics',
  'length': '3:48', 'views': '54K',
  'why': 'Three minutes that name the reverse flow and why it costs more than the forward one, which is the framing a returns state machine needs. Short and business-level; the inspection and disposition logic is on this page.'},
}

DIAGRAMS = {"concept": {
 'The transactional outbox': {
  'svg': chain([
   {"t": "Order service", "s": "changes the order state", "f": "fails here: it publishes to the bus after the commit and the process dies in between"},
   {"t": "One transaction", "s": "state change plus outbox row, committed together", "f": "fails here: the event is written outside the transaction, so a rollback leaves a phantom event"},
   {"t": "Outbox table", "s": "holds unpublished events in id order", "f": "fails here: nothing publishes it, so the table grows and no consumer hears anything"},
   {"t": "Relay", "s": "publishes in order, marks published, retries on failure", "f": "fails here: it publishes out of order and a cancel arrives before the create"},
   {"t": "Consumers", "s": "dedupe on event id and apply the effect once", "f": "fails here: a redelivery creates a second pick list because the consumer is not idempotent"},
  ]),
  'caption': "One fact, one table, one relay: how the event and the state stop disagreeing.",
  'steps': steps(
   ("Order service", "decides the transition and writes it as a guarded update", "a transaction containing the state change and the event", "it writes the state, commits, then publishes, and a crash in the gap leaves the warehouse with no order"),
   ("One transaction", "makes the state change and the event row succeed or fail together", "a committed outbox row that describes what happened", "the event is written after the commit in a second statement, so a rollback leaves an event for something that did not happen"),
   ("Outbox table", "holds events until something publishes them, in the order they were written", "unpublished rows, oldest first", "no relay exists, so rows accumulate and the order is invisible downstream while the table grows"),
   ("Relay", "publishes each row, marks it, and retries with backoff on failure", "messages on the bus, plus a lag number", "the relay runs several instances and publishes out of order, so a cancellation arrives before the creation"),
   ("Consumers", "apply the effect once per event, keyed by event id, and are safe to redeliver to", "the downstream state: a pick list, an email, a shipment", "a redelivery creates a second pick list because the consumer has no dedupe key, and the customer gets two parcels"),
  ),
 },
 'Sagas: compensation when a step fails': {
  'svg': chain([
   {"t": "Reserve stock", "s": "takes the units for this order", "f": "fails here: the units are reserved and the next step fails, so nothing releases them"},
   {"t": "Capture payment", "s": "takes the money", "f": "fails here: the provider captures and the response is lost, so the saga thinks it failed"},
   {"t": "Create shipment", "s": "asks the warehouse to pick", "f": "fails here: the courier rejects the address after stock and money moved"},
   {"t": "Compensate", "s": "refunds, releases stock, cancels the shipment, in reverse", "f": "fails here: one compensation has no implementation, so its step stays applied"},
   {"t": "Record the outcome", "s": "marks the order failed with a reason the support tool can show", "f": "fails here: the failure is only in the log, so support retries the whole thing by hand"},
  ]),
  'caption': "The four steps of an order and the undo that each one needs.",
  'steps': steps(
   ("Reserve stock", "takes units so nobody else can buy them while the order is placed", "a reservation id, which is the handle for the undo", "the reservation succeeds and the next step fails, and with no release written the units stay reserved until someone notices"),
   ("Capture payment", "moves the money, once, with an idempotency key so a retry cannot double charge", "a payment id and a captured amount", "the provider captures and the response times out, so the saga believes it failed and compensates a payment that succeeded"),
   ("Create shipment", "turns the order into a pick list at the right warehouse", "a shipment id and a tracking number later", "the courier rejects the address after the money moved, which is the case the compensation exists for"),
   ("Compensate", "runs the undo for each completed step in reverse order, and logs any undo that itself fails", "a released reservation, a refund, a cancelled shipment", "one step has no compensation, so a failure at step three leaves stock held and money taken with no path back"),
   ("Record the outcome", "writes a terminal failed state with a reason, so nobody retries it by hand", "an order state support can read", "the failure exists only in a log line, so support re-runs the whole flow and creates a second order"),
  ),
 },
}, "company": {
 'An order pipeline for 3,000 orders a day': {
  'svg': chain([
   {"t": "Checkout", "s": "writes the order as paid, outbox row in the same commit", "f": "fails here: the outbox row is missing and the warehouse never hears about the order"},
   {"t": "Allocator", "s": "picks warehouses per line, reserves stock", "f": "fails here: two warehouses reserve the same last unit"},
   {"t": "Warehouse (WMS)", "s": "receives the pick list, returns dispatch", "f": "fails here: the WMS is down for an hour and messages pile up behind a poison one"},
   {"t": "Courier", "s": "returns tracking events, including lost", "f": "fails here: tracking webhooks stop and nothing alerts"},
   {"t": "Support and refunds", "s": "reads derived state, issues keyed refunds", "f": "fails here: a partial refund is issued twice on a split order"},
  ]),
  'caption': "Five systems and the one failure each of them is famous for.",
  'steps': steps(
   ("Checkout", "writes the paid order and its event in one transaction", "an order row plus an outbox row", "the outbox insert is skipped on one code path, so a whole class of orders never reaches the warehouse"),
   ("Allocator", "decides which warehouse fulfils each line and reserves the stock atomically", "allocations and reservations per line", "two allocators run in parallel during a deploy and both reserve the same unit, so one order cannot be fulfilled"),
   ("Warehouse", "consumes pick lists and returns dispatch confirmations", "pick, pack and dispatch events with a tracking number", "the warehouse API is down for an hour, a malformed message sits at the head of the queue, and every later order waits behind it"),
   ("Courier", "reports where the parcel is, including when it is lost", "tracking events keyed by AWB", "tracking stops updating and nobody notices, so a lost parcel is discovered by the customer a week later"),
   ("Support and refunds", "reads the derived order state and issues refunds with idempotency keys", "a refund row and a provider refund", "a partial refund is clicked twice on a split order and the customer is refunded for the whole order"),
  ),
 },
}}

COMPANY = [
 {'title': 'An order pipeline for 3,000 orders a day',
  'context': 'A D2C apparel brand ships from two warehouses and one 3PL, on MySQL, with a small Node service per responsibility: checkout, allocator, shipments, refunds. Volume is modest, 3,000 orders a day and 4x that in a sale, and the team is five people. Their incidents are never about throughput. They are about a message that arrived twice, an event that never arrived, and a refund that was issued by a human in a hurry.',
  'flow': [
   {'step': 'Checkout writes the order and the event in one transaction, and a relay publishes it.',
    'code': '''BEGIN;
INSERT INTO orders (public_id, status, paid_total) VALUES (?, 'paid', ?);
INSERT INTO order_lines (order_id, sku, qty) VALUES ...;
INSERT INTO outbox (id, aggregate_id, type, payload) VALUES (UUID(), ?, 'order.paid', ?);
COMMIT;''',
    'lang': 'sql'},
   {'step': 'The allocator reserves per warehouse with a conditional update, and records the decision per line.',
    'code': '''UPDATE stock SET reserved = reserved + ?
WHERE sku = ? AND warehouse_id = ? AND available - reserved >= ?;
-- 0 rows: next warehouse, then split the order across two shipments''',
    'lang': 'sql'},
   {'step': 'The WMS consumer dedupes on the event id and sends an idempotency key, so a redelivery cannot create a second pick list.',
    'code': '''BEGIN;
INSERT INTO processed_events (event_id) VALUES (?) ON DUPLICATE KEY UPDATE event_id = event_id;
-- 0 affected: already done, ack and stop
INSERT INTO pick_lists (order_id, warehouse_id) VALUES (?, ?);
COMMIT;
await wms.createPickList(payload, { idempotencyKey: `pick:${orderId}` });''',
    'lang': 'js'},
   {'step': 'Dispatch updates the lines, and the header status is recomputed from them.',
    'code': '''UPDATE order_lines SET status='shipped', shipment_id=? WHERE id IN (...);
UPDATE orders o SET o.status = CASE
  WHEN NOT EXISTS (SELECT 1 FROM order_lines l WHERE l.order_id=o.id AND l.status<>'shipped') THEN 'shipped'
  ELSE 'partly_shipped' END
WHERE o.id=?;''',
    'lang': 'sql'},
   {'step': 'Refunds are rows with a key derived from the intent, and a nightly job flags any order where refunded exceeds paid.',
    'code': '''SELECT o.public_id, o.paid_total, SUM(r.amount) refunded
FROM orders o JOIN refunds r ON r.order_id=o.id AND r.status='done'
GROUP BY o.public_id HAVING refunded > o.paid_total;   -- expected: 0 rows''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Forty orders paid and allocated but never picked, discovered by customers two days later',
    'why': 'One code path published the event after the commit instead of writing the outbox row, and a deploy restarted the process in the gap. Nothing monitored outbox lag or the age of allocated orders, so the gap was invisible.',
    'fix': 'Every path now writes the outbox row in the transaction, a relay publishes with a lag metric, and an alert fires when any order sits in allocated for more than thirty minutes. The stuck orders were replayed from the outbox rather than by re-running business logic.'},
   {'what': 'A customer received two parcels for one order, twice in one week',
    'why': 'The broker redelivered the pick-list message after the consumer took longer than the visibility timeout, and the consumer had no dedupe, so it created a second pick list at the warehouse.',
    'fix': 'The consumer records the event id in the same transaction as its effect, and the WMS call carries an idempotency key derived from the order. A replay test of the same event five times is now part of the release checklist.'},
   {'what': 'A split order refunded in full when one item was returned',
    'why': 'Support issued a refund for the returned line, the request timed out, they clicked again, and the provider processed both because the refund call had no idempotency key and the refunds table had no unique constraint.',
    'fix': 'Refund keys derived from order plus sorted line ids, a unique index on the key, and refunded_total derived from the rows. A nightly check now flags any order where refunded exceeds paid, which would have caught it the same night.'}],
  'question': 'Which of these three would your monitoring have shown you before a customer wrote in?'},
 {'title': 'A 3PL integration that has to survive the 3PL',
  'context': 'A brand outsources fulfilment to a third party logistics provider with an API that is slow, occasionally returns a 500 with an HTML body, and has no idempotency support at all. Volume is 1,200 orders a day, the integration is the only path to shipping, and the 3PL has a maintenance window every Tuesday night.',
  'flow': [
   {'step': 'Orders are pushed as files or API calls from a queue, never from the customer request, with the 3PL reference stored as soon as it exists.',
    'code': '''-- one row per push attempt, so a retry is visible rather than guessed
CREATE TABLE wms_pushes (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  order_id BIGINT UNSIGNED NOT NULL,
  attempt INT NOT NULL DEFAULT 1,
  status ENUM('queued','sent','acked','failed') NOT NULL,
  wms_ref VARCHAR(64) NULL,
  last_error TEXT NULL,
  UNIQUE KEY uniq_order_attempt (order_id, attempt)
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'step': 'Since the 3PL has no idempotency, the mapping table is the dedupe: look up their reference before creating anything.',
    'code': '''const existing = await externalRefs.find({ entity: "order", internalId: orderId, system: "wms" });
if (existing) return existing.externalId;           // already created, do not create again
const created = await wms.createOrder(payload);     // their reference comes back
await externalRefs.upsert({ entity: "order", internalId: orderId, system: "wms", externalId: created.id });''',
    'lang': 'js'},
   {'step': 'The Tuesday maintenance window is a known outage, so the queue pauses and resumes rather than failing orders.',
    'code': '''// 02:00 to 03:00 on Tuesday: do not attempt, just wait
if (isMaintenanceWindow(new Date())) { await queue.delay(message, 30 * 60_000); return; }
// and a circuit breaker for the unexpected outages
if (breaker.open()) { await queue.delay(message, 60_000); return; }''',
    'lang': 'js'},
   {'step': 'Their tracking feed is polled and reconciled, because their webhooks are unreliable.',
    'code': '''-- parcels with no tracking update in 48 hours, checked every hour
SELECT s.awb, s.dispatched_at FROM shipments s
LEFT JOIN tracking_events t ON t.awb = s.awb
WHERE s.status = 'dispatched' AND s.dispatched_at < NOW() - INTERVAL 48 HOUR
  AND (t.id IS NULL OR t.created_at < NOW() - INTERVAL 48 HOUR);''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Two hundred orders created twice at the 3PL in one night',
    'why': 'Their API timed out on create, the retry ran without checking whether the first call had succeeded, and the 3PL has no idempotency, so both calls created orders. The mapping table was written only after a successful response, which the timeout never produced.',
    'fix': 'Write an intent row before the call, with a generated client reference sent in the payload, and treat a duplicate reference from the 3PL as success. Then reconcile their order list against your intent rows daily.'},
   {'what': 'Every Tuesday night the queue filled and the morning was spent clearing it',
    'why': 'Their maintenance window was documented but not encoded, so every retry failed, the backoff grew, and messages hit the dead letter queue while the window was open.',
    'fix': 'Encode the window as a schedule, pause the consumer instead of retrying into a failure, and alert only if the queue has not drained an hour after the window closes.'},
   {'what': 'A parcel was lost and the customer was told it was in transit for nine days',
    'why': 'The tracking feed from the 3PL stopped updating for that AWB, and nothing checked freshness, only presence. The status simply never changed.',
    'fix': 'A freshness check on tracking events, an alert when a dispatched parcel has no update for 48 hours, and a support view that shows the last event time next to the status so a human can see the difference between in transit and stalled.'}],
  'question': 'When a partner has no idempotency support, whose job is it to make the integration safe?'}]

PROJECTS = [
 {'title': 'An order pipeline with an outbox',
  'brief': 'Build the smallest honest order pipeline: checkout writes an order and an event in one transaction, a relay publishes it, and a warehouse consumer creates a pick list. Then kill the process between the commit and the publish, and prove the order still reaches the warehouse.',
  'time': '6 hours',
  'stack': 'Node 22, MySQL, Redis or a local queue as the bus, a fake warehouse API',
  'steps': [
   {'text': 'Write the outbox table and make every state change go through one function that writes both rows.',
    'code': '''CREATE TABLE outbox (
  id CHAR(36) PRIMARY KEY, aggregate_id VARCHAR(64) NOT NULL,
  type VARCHAR(64) NOT NULL, payload JSON NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  published_at DATETIME(3) NULL, KEY idx_unpublished (published_at, created_at)
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'text': 'Write the relay as a loop that publishes in id order and marks what it published.',
    'code': '''for (;;) {
  const rows = await db.query("SELECT id, type, payload FROM outbox WHERE published_at IS NULL ORDER BY created_at LIMIT 100");
  for (const r of rows) {
    await bus.publish(r.type, r.payload);
    await db.query("UPDATE outbox SET published_at=NOW(3) WHERE id=?", [r.id]);
  }
  await sleep(rows.length ? 50 : 500);
}''',
    'lang': 'js'},
   {'text': 'Kill the process with kill -9 between the commit and the publish, restart it, and watch the order arrive anyway.',
    'code': '''kill -9 $(pgrep -f "node relay.js")
# restart, then:
SELECT COUNT(*) FROM pick_lists WHERE order_id = '01J8...';   -- 1
SELECT MAX(TIMESTAMPDIFF(SECOND, created_at, published_at)) FROM outbox;  -- seconds, not hours''',
    'lang': 'bash'},
   {'text': 'Add the consumer dedupe, then replay the same event five times and prove one pick list.',
    'code': '''BEGIN;
INSERT INTO processed_events (event_id) VALUES (?) ON DUPLICATE KEY UPDATE event_id=event_id;
INSERT INTO pick_lists (order_id, reference) VALUES (?, ?);
COMMIT;''',
    'lang': 'sql'}],
  'done': ['An order that survives a kill -9 between commit and publish',
           'A relay with a lag metric and a visible backlog',
           'A consumer that produces one pick list from five deliveries',
           'A README explaining what happens if the relay publishes twice']},
 {'title': 'Split orders and partial fulfilment',
  'brief': 'Model an order that ships from two warehouses in two parcels, and build the customer-facing status, the support view and the notification. Then issue a partial refund on one returned line and check the totals.',
  'time': '5 hours',
  'stack': 'MySQL, Node, a fake WMS and a fake courier',
  'steps': [
   {'text': 'Model shipments as entities with their own lines and tracking, and derive the order header from the lines.',
    'code': '''CREATE TABLE shipments (id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, order_id BIGINT UNSIGNED NOT NULL,
  warehouse_id INT NOT NULL, awb VARCHAR(64) NULL,
  status ENUM('packed','dispatched','delivered','lost') NOT NULL, KEY idx_order (order_id));''',
    'lang': 'sql'},
   {'text': 'Write the two queries the UI needs: what shipped, and what is left.',
    'code': '''SELECT SUM(status='shipped') shipped, COUNT(*) total FROM order_lines WHERE order_id=?;
SELECT sku, qty FROM order_lines WHERE order_id=? AND status <> 'shipped';''',
    'lang': 'sql'},
   {'text': 'Send one notification per shipment, listing only the items in that parcel, and test it with a two parcel order.',
    'code': '''await notify.shipmentDispatched({ orderId, awb, items: shipment.lines, remaining: leftCount });''',
    'lang': 'js'},
   {'text': 'Return one line, refund it with a key, and confirm the order total still reconciles.',
    'code': '''INSERT INTO refunds (order_id, amount, reason, status, idempotency_key)
VALUES (?, ?, 'returned', 'requested', ?);
SELECT paid_total, (SELECT SUM(amount) FROM refunds WHERE order_id=? AND status='done') refunded FROM orders WHERE id=?;''',
    'lang': 'sql'}],
  'done': ['A two parcel order that shows the right status at each stage',
           'One notification per parcel, with the items in that parcel',
           'A partial refund that leaves the order totals consistent',
           'A support view that answers where is the rest of my order']},
 {'title': 'A reconciliation job for the whole pipeline',
  'brief': 'Write the daily job that compares four sources: your orders, the payment provider, the warehouse and the courier. It should find paid-but-not-picked, picked-but-not-dispatched, dispatched-but-not-tracked and refunded-beyond-paid, and write findings rather than fixing anything.',
  'time': '5 hours',
  'stack': 'MySQL, Node, CSV exports from the provider and the WMS',
  'steps': [
   {'text': 'Load the partner exports into tables keyed by their reference, so the join is explicit.',
    'code': '''CREATE TABLE wms_export (order_ref VARCHAR(64) PRIMARY KEY, status VARCHAR(32), dispatched_at DATETIME);
CREATE TABLE courier_export (awb VARCHAR(64) PRIMARY KEY, last_event_at DATETIME, status VARCHAR(32));''',
    'lang': 'sql'},
   {'text': 'Write one query per failure mode, each returning the reference and the amount at stake.',
    'code': '''-- paid but never picked
SELECT o.public_id, o.paid_total FROM orders o
LEFT JOIN wms_export w ON w.order_ref = o.public_id
WHERE o.status IN ('paid','allocated') AND o.created_at < NOW() - INTERVAL 1 DAY AND w.order_ref IS NULL;''',
    'lang': 'sql'},
   {'text': 'Write findings to a table with a day key, and make the job safe to re-run.',
    'code': '''INSERT IGNORE INTO recon_findings (day, kind, ref, amount) VALUES (?,?,?,?);''',
    'lang': 'sql'},
   {'text': 'Run it twice and confirm the second run adds nothing, then put the finding counts on a dashboard.',
    'code': '''node recon.js --day 2026-12-27   # 6 findings
node recon.js --day 2026-12-27   # 0 new findings, 6 already recorded''',
    'lang': 'bash'}],
  'done': ['Four failure modes each with a query and a count',
           'A job that writes findings and never edits order or money data',
           'A re-run that adds nothing, proving idempotence',
           'A dashboard line per failure mode, reviewed weekly']}]

INTERVIEW_KINDS = [
 "fundamentals", "system design", "fundamentals", "system design", "fundamentals",
 "debugging", "debugging", "practical", "practical", "debugging"]
