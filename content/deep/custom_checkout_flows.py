# -*- coding: utf-8 -*-
"""Deep page: custom checkout flows."""

from diagrams import chain, steps

PAGE = {
 'title': 'Custom checkout flows',
 'standfirst': 'A checkout is the one page where a bug costs money in both directions: a wrong total charges the customer, and a lost payment leaves you shipping goods you were never paid for. It is also a distributed system pretending to be a form, with a payment provider, a stock system and a tax engine all deciding things at the same moment.',
 'what': {
  'plain': 'A custom checkout is the code between "the customer pressed pay" and "the order exists and the money is somewhere". It owns an order state machine, the authoritative price, the payment authorisation and capture, the stock reservation, the shipping and tax quote, and the reconciliation that runs afterwards when anything above failed. Every one of those is a place where the customer\'s browser, your server and a third party disagree about what happened.',
  'picture': 'A store does 900 orders an hour at peak. A customer taps Pay twice on a slow connection: two requests arrive 400ms apart, both charge the card, and support refunds one three days later. The same week, a webhook is missed and an order sits in pending while the customer emails to ask where their money went. Both bugs are fixed by the same two ideas, a state machine with guarded transitions and an idempotency key per checkout attempt.',
  'aside': 'The flow is not the UI. The UI is a series of screens that can be rebuilt; the state machine and the money are the part that has to be right, and they have to be right when the provider times out, the webhook arrives twice, or the customer closes the tab mid-payment.',
 },
 'why': {
  'problem': 'Every business that sells online meets the same three failures: a duplicate charge, an order that was paid but never created, and a total that did not match what the customer agreed to. None of them are fixed by a better form. They are fixed by deciding, once, which system owns each fact, and writing the code so a retry cannot create a second fact.',
  'before': 'Before hosted checkouts, a small store posted a form to a payment gateway, which redirected back with a result, and the order was written when the redirect arrived. That worked until redirects were lost, providers changed their callback format, and mobile wallets stopped returning to the browser at all. The modern flow keeps the redirect for the user and stops trusting it for the truth.',
  'aside': 'Interviewers use checkout as a system design question because it compresses everything: state machines, idempotency, distributed transactions across systems you do not control, and a hard latency budget. The answer they want is not a framework, it is an order of operations.',
 },
 'concepts': [
  {'name': 'The checkout state machine',
   'body': 'An order has states and the transitions between them are the design. A workable set: draft (a cart being priced), pending_payment (an attempt is in flight at the provider), paid (money captured), fulfilled (shipped or delivered), cancelled, and refunded. Each transition has a guard: paid only from pending_payment, fulfilled only from paid, cancelled from draft or pending_payment but never from fulfilled. Write the transition as a conditional update, so the database refuses an illegal move instead of the application remembering to check. The failure mode is the order that sits in pending_payment forever because nothing owns the timeout, and the order that jumps straight to paid because the browser said so.',
   'code': '''CREATE TABLE orders (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(26) NOT NULL UNIQUE,          -- ULID the client and provider both see
  account_id BIGINT UNSIGNED NOT NULL,
  status ENUM('draft','pending_payment','paid','fulfilled','cancelled','refunded') NOT NULL,
  total DECIMAL(12,2) NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'INR',
  idempotency_key VARCHAR(64) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  paid_at DATETIME(3) NULL,
  UNIQUE KEY uniq_idem (account_id, idempotency_key)
) ENGINE=InnoDB;

-- the guard is the WHERE clause: a legal move only
UPDATE orders SET status = 'paid', paid_at = NOW(3)
WHERE public_id = ? AND status = 'pending_payment';
-- affected rows 0 means someone else already moved it, or the move was illegal''',
   'lang': 'sql'},
  {'name': 'Pricing on the server, never in the browser',
   'body': 'The browser sends what the customer chose, never what it costs. The request carries cart line ids and quantities, or a cart id, and the server recomputes every price from the catalogue, applies the discount rules, and stores the computed total with the order. The same rule covers coupons: validate the code server side, check its window, its minimum, its per customer limit, and apply it to the server\'s own subtotal. Money is stored as DECIMAL or an integer of paise, never a float, and the rounding rule is applied once, at the end, in one place. The failure mode is the customer who edits the request and pays one rupee for a fifty thousand rupee order, and it is not hypothetical: it is one of the oldest ecommerce bugs there is.',
   'code': '''// the request: what, not how much
POST /checkout/quote
{ "cartId": "cart_9f2", "coupon": "DIWALI10" }

// the server recomputes, and only then stores a total
const cart = await carts.get(cartId, accountId);
const lines = await catalogue.priceLines(cart.items);        // current prices, server side
const subtotal = sum(lines.map(l => l.price * l.qty));        // paise, integers
const discount = await coupons.apply(coupon, { accountId, subtotal, lines });
const shipping = await shipping.quote({ pin: address.pin, weight: lines.weight });
const tax = taxFor({ lines, shipping, place: address.state }); // per destination rules
const total = subtotal - discount + shipping + tax;

// the amount sent to the provider is the amount you computed
await payments.authorise({ amount: total, currency: "INR", orderId: order.publicId });
// never: await payments.authorise({ amount: req.body.amount })''',
   'lang': 'js'},
  {'name': 'Authorisation, capture and settlement',
   'body': 'Three different things happen to card money. Authorisation asks the issuer to hold the amount, which succeeds or fails immediately and reserves the funds on the customer\'s card. Capture claims that hold, which can be the full amount or less, and is what actually moves money. Settlement is the provider paying you, usually T+1 or T+2, minus fees. Authorisations expire, typically in a handful of days, so a shop that authorises on Monday and ships on Friday can find the hold gone. The design choice is whether to authorise and capture in one call (simplest, right for most digital goods) or authorise at checkout and capture at dispatch (right when you might ship partially or later). Whichever you pick, store the provider\'s payment id and its state, because that is the only record that matters in a dispute.',
   'code': '''// one step: authorise and capture together, for an instant digital product
const payment = await gateway.payments.create({
  amount: total, currency: "INR", order_id: order.publicId,
  capture: "automatic", method: "card",
});

// two steps: hold now, capture at dispatch, with a reminder before expiry
const auth = await gateway.payments.authorize({ amount: total, currency: "INR" });
await db.query("UPDATE orders SET status='paid', auth_id=?, auth_expires_at=? WHERE public_id=?",
  [auth.id, addDays(new Date(), 5), order.publicId]);

// at dispatch, capture what you actually shipped, not what you hoped
await gateway.payments.capture(auth.id, { amount: shippedTotal });

// and a sweep for holds you will never capture
SELECT public_id, auth_id FROM orders
WHERE status = 'paid' AND fulfilled_at IS NULL AND auth_expires_at < NOW() + INTERVAL 1 DAY;''',
   'lang': 'js'},
  {'name': 'Idempotency: one order per tap',
   'body': 'Every checkout needs a key that identifies the attempt, generated once when the customer lands on the pay screen, sent with the request, and reused by every retry of that attempt. The server stores the key with the response under a unique index, so the second request returns the first result instead of charging again. There are three places this has to hold: your API (one order per key), your call to the provider (one charge per key, using their idempotency header), and your webhook handler (one state change per provider event id). Miss any of the three and a retry somewhere in the chain creates a duplicate. The failure mode is the double click on a slow connection, and the mobile SDK that retries a timed out request without telling you.',
   'code': '''// the client generates it once, on the pay screen
const idempotencyKey = crypto.randomUUID();

// the server makes the retry a read
const existing = await db.oneOrNone(
  "SELECT response FROM idempotency WHERE account_id=? AND key=? AND status='done'",
  [accountId, idempotencyKey]);
if (existing) return res.status(200).json(existing.response);

const claim = await db.oneOrNone(
  "INSERT INTO idempotency (account_id, key, status) VALUES (?,?,'running') " +
  "ON DUPLICATE KEY UPDATE id = id RETURNING id", [accountId, idempotencyKey]);
if (!claim) return res.status(409).json({ code: "checkout_in_progress" });

const order = await createOrder({ cartId, idempotencyKey, accountId });
await db.query("UPDATE idempotency SET status='done', response=? WHERE id=?",
  [JSON.stringify(order), claim.id]);
res.status(201).json(order);''',
   'lang': 'js'},
  {'name': 'Inventory reservation and oversell',
   'body': 'Stock is the resource everyone fights over during a sale. Reading the count, deciding in the application, and writing a new count back is a lost update: two requests read 10, both write 9, and you sold 11. The fix is to make the check part of the write, an UPDATE that only succeeds while enough stock remains, and to check the affected row count. For a cart that sits for twenty minutes before paying, reserve explicitly: a reservation row with an expiry, released by a sweeper, or a short lived counter in Redis that is reconciled against the database. Decide where stock actually decrements, at order creation or at payment confirmation, and write that decision down, because a flash sale will find the gap.',
   'code': '''-- the only correct decrement: condition inside the statement
UPDATE stock SET available = available - ?
WHERE sku = ? AND available >= ?;
-- affected rows 0 means sold out, and the customer gets a clear message

-- reservation with an expiry, for a cart that has not paid yet
INSERT INTO reservations (sku, qty, cart_id, expires_at)
VALUES (?, ?, ?, NOW() + INTERVAL 15 MINUTE);
-- and the sweeper that gives it back
UPDATE stock s JOIN reservations r ON r.sku = s.sku
SET s.available = s.available + r.qty
WHERE r.expires_at < NOW() AND r.released = 0;

-- oversell check after the sale, because it will happen at least once
SELECT sku, SUM(qty) AS sold, (SELECT available FROM stock WHERE sku = x.sku) AS left_
FROM order_items x JOIN orders o ON o.id = x.order_id
WHERE o.status = 'paid' GROUP BY sku HAVING sold > left_;''',
   'lang': 'sql'},
  {'name': 'Shipping, tax and the address',
   'body': 'Two external systems decide part of the total, and both can be slow or wrong. Shipping quotes come from a carrier API or a rate table, and a checkout that waits three seconds on a carrier is a checkout that loses orders, so quote with a short timeout and a documented fallback (a flat rate, or free above a threshold). Tax depends on the destination and the product, and the rule belongs on the server, computed from the address and the line items, never estimated in the browser. The address itself is a validation problem: a PIN code check, a state that must match the PIN, and a phone number that can receive the delivery SMS. Round the tax once, at the end, using one rule, because the difference between two rounding strategies is a reconciliation mismatch every month.',
   'code': '''// quote with a timeout and a fallback the business agreed to
async function shippingQuote({ pin, weight }) {
  try {
    const rates = await carriers.quote({ pin, weight, signal: AbortSignal.timeout(1500) });
    return rates.sort((a, b) => a.price - b.price)[0];
  } catch (err) {
    metrics.increment("checkout.shipping.fallback");
    return { carrier: "standard", price: 4900, etaDays: 5 };   // flat rate, in paise
  }
}

// tax from the destination, computed on the server, stored with the order
const tax = lines.reduce((sum, l) => sum + Math.round(l.amount * rateFor(l.hsn, address.state)), 0);

// the address check that stops most failed deliveries
if (!/^[1-9][0-9]{5}$/.test(pin)) return problem(res, 422, "invalid_pin", "PIN code looks wrong");
if (!stateForPin(pin).includes(address.state)) return problem(res, 422, "state_mismatch", "State does not match the PIN code");''',
   'lang': 'js'},
  {'name': 'Webhooks, pending payments and reconciliation',
   'body': 'The browser coming back to your success page proves nothing: the customer can close the tab, the redirect can be lost, and a hostile client can simply open the URL. The authoritative signal is the provider\'s webhook, signed, retried by the provider, and possibly delivered twice. So the flow is: create the order as pending_payment, send the customer to the provider, and let the webhook move the order to paid. Handle the webhook by verifying the signature against the raw body, deduplicating on the event id, and doing the state change idempotently. Then run a reconciliation job against the provider\'s settlement report every day, because webhooks do get lost, and the only way to find the order that was paid and never marked is to compare your ledger with theirs.',
   'code': '''app.post("/webhooks/payments", express.raw({ type: "application/json" }), async (req, res) => {
  const ok = verifySignature(req.body, req.get("x-signature"), process.env.WEBHOOK_SECRET);
  if (!ok) return res.status(400).end();                 // verify the raw bytes, not parsed JSON

  const event = JSON.parse(req.body.toString());
  const inserted = await db.oneOrNone(
    "INSERT INTO webhook_events (event_id, type) VALUES (?,?) ON DUPLICATE KEY UPDATE event_id = event_id",
    [event.id, event.type]);
  if (!inserted) return res.status(200).end();           // duplicate delivery, already handled

  if (event.type === "payment.captured") {
    await db.query("UPDATE orders SET status='paid', paid_at=NOW(3) WHERE public_id=? AND status='pending_payment'",
      [event.payload.order_id]);
  }
  res.status(200).end();                                 // answer fast, work in a worker
});

-- the daily reconciliation: what the provider says happened vs what you recorded
SELECT p.order_id, p.amount, o.status
FROM provider_settlement p LEFT JOIN orders o ON o.public_id = p.order_id
WHERE p.type = 'capture' AND (o.status IS NULL OR o.status <> 'paid');''',
   'lang': 'js'},
  {'name': 'Latency, guest checkout and abandonment',
   'body': 'The checkout has a latency budget per step, and the payment step is where it is spent. Three seconds on the pay tap is enough to lose a meaningful share of orders on a phone, so the work before the provider call has to be small: the cart is already priced, the address is already validated, the shipping quote is cached for that PIN, and the only thing left is one call and one insert. Guest checkout exists because a forced account is a forced form, and every field is a chance to leave. On failure, restore the cart and the address from the server, not from local storage, so a customer who returns on another device does not start again. Measure the funnel per step, not the page as a whole.',
   'code': '''// the pay handler does the minimum: validate, insert pending, call the provider
const t0 = performance.now();
const order = await orders.createPending({ cartId, addressId, idempotencyKey });   // one insert
const payment = await payments.authorise({ orderId: order.publicId, amount: order.total });
metrics.timing("checkout.pay", performance.now() - t0);   // alert above 2000ms

// cache the quote per PIN so the payment step does not quote again
const key = `ship:${pin}:${weightBucket}`;
const quote = await cache.get(key) ?? await shippingQuote({ pin, weight });

// the funnel, per step, which is the only way to see where it is lost
// cart -> address -> shipping -> payment -> confirmed''',
   'lang': 'js'},
 ],
  'worked': [
   {'title': 'The one rupee order',
    'problem': 'A reseller notices they can pay one rupee for a fifty thousand rupee order by editing the request in devtools. The API took the amount from the request body and passed it straight to the payment provider, and the order total was copied from the same field.',
    'steps': [
     {'text': 'Reproduce it with curl, because a bug you cannot reproduce is a bug you will not fix correctly.',
      'code': '''curl -sS -X POST https://shop.example.com/api/checkout \\
  -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \\
  -d '{"cartId":"cart_9f2","amount":100,"currency":"INR"}'
# {"orderId":"01J...","total":1.00,"status":"pending_payment"}''',
      'lang': 'bash'},
     {'text': 'Remove the amount from the request contract entirely, so the client has no field to lie in.',
      'code': '''const Quote = z.object({ cartId: z.string(), coupon: z.string().optional() });   // no amount, no price
const { cartId, coupon } = Quote.parse(req.body);''',
      'lang': 'js'},
     {'text': 'Recompute from the catalogue in one place, and store the computed total with the order so it cannot drift later.',
      'code': '''const total = await pricing.totalFor({ cartId, accountId, coupon });   // paise, server side
await orders.create({ cartId, accountId, total, currency: "INR" });
await payments.authorise({ orderId, amount: total, currency: "INR" });''',
      'lang': 'js'},
     {'text': 'Prove it: the same edited request now produces the correct total, and a request with no cart gets a 404.',
      'code': '''curl -sS -X POST https://shop.example.com/api/checkout \\
  -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \\
  -d '{"cartId":"cart_9f2","amount":100}'
# {"orderId":"01J...","total":50000.00,"status":"pending_payment"}
# amount in the body is now ignored, and rejected by the schema as an unknown key''',
      'lang': 'bash'}],
    'final': 'A request that cannot carry a price, one place that computes it, and a stored total the payment call reads instead of trusting the caller.'},
   {'title': 'The double order from a double click',
    'problem': 'On a slow connection customers tap Pay twice. Two requests arrive 400ms apart, both create an order, both authorise the card, and support refunds the duplicate three days later. The client had no idempotency key, and the server had no unique constraint.',
    'steps': [
     {'text': 'Confirm the shape of the duplicates: same cart, same account, seconds apart, different orders.',
      'code': '''SELECT cart_id, COUNT(*) n, MIN(created_at) first, MAX(created_at) last
FROM orders WHERE account_id = 42 AND created_at > NOW() - INTERVAL 1 DAY
GROUP BY cart_id HAVING n > 1;''',
      'lang': 'sql'},
     {'text': 'Add the key to the contract and the unique index that enforces it, so the database is the arbiter.',
      'code': '''ALTER TABLE orders ADD UNIQUE KEY uniq_idem (account_id, idempotency_key);
-- duplicate key on the second insert, which the API turns into a replay of the first''',
      'lang': 'sql'},
     {'text': 'Make the second request return the first order instead of an error, because a retry is not a user mistake.',
      'code': '''try {
  const order = await orders.create({ cartId, accountId, idempotencyKey });
  return res.status(201).json(order);
} catch (err) {
  if (err.code === "ER_DUP_ENTRY") {
    const existing = await orders.byIdempotencyKey(accountId, idempotencyKey);
    return res.status(200).json(existing);     // same order, same id, no second charge
  }
  throw err;
}''',
      'lang': 'js'},
     {'text': 'Fire five concurrent requests with one key and count the orders and the charges.',
      'code': '''seq 5 | xargs -P5 -I{} curl -sS -o /dev/null -w "%{http_code}\\n" \\
  -X POST https://shop.example.com/api/checkout \\
  -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \\
  -H 'idempotency-key: 3f6b1c1e-checkout' -d '{"cartId":"cart_9f2"}'
# 201, 200, 200, 200, 200
# orders: 1    provider charges: 1''',
      'lang': 'bash'}],
    'final': 'One order per attempt, enforced by the database, with the retry answered from the first result instead of a second charge.'},
   {'title': 'The flash sale that sold 400 of 100',
    'problem': 'A sale starts at noon with 100 units. By 12:00:04, 400 orders exist. The code read the stock count, checked it in JavaScript, and wrote the new count back, so concurrent requests all saw the same 100.',
    'steps': [
     {'text': 'Reproduce it under load rather than reasoning about it, because the race is invisible at one request per second.',
      'code': '''seq 400 | xargs -P50 -I{} curl -sS -o /dev/null -X POST https://shop.example.com/api/orders \\
  -H "authorization: Bearer $TOKEN" -d '{"sku":"DROP-01","qty":1}'
SELECT COUNT(*) FROM order_items WHERE sku='DROP-01' AND created_at > NOW() - INTERVAL 5 MINUTE;
-- 400''',
      'lang': 'bash'},
     {'text': 'Move the condition into the write, so the database serialises the decision.',
      'code': '''UPDATE stock SET available = available - 1 WHERE sku = 'DROP-01' AND available >= 1;
-- affected rows: 0 -> sold out, return 409 with a clear message''',
      'lang': 'sql'},
     {'text': 'Add a reservation with an expiry for the unpaid window, so a cart that never pays returns the unit.',
      'code': '''INSERT INTO reservations (sku, qty, cart_id, expires_at)
VALUES ('DROP-01', 1, ?, NOW() + INTERVAL 15 MINUTE);
-- a sweeper releases expired rows every minute and increments stock back''',
      'lang': 'sql'},
     {'text': 'Re-run the same load and check both the sold count and the remaining stock.',
      'code': '''-- after: 100 orders created, 300 rejected with 409 sold_out
SELECT COUNT(*) sold FROM order_items WHERE sku='DROP-01' AND created_at > NOW() - INTERVAL 5 MINUTE;
SELECT available FROM stock WHERE sku='DROP-01';   -- 0''',
      'lang': 'sql'}],
    'final': 'A decrement the database cannot get wrong, a reservation window that gives stock back, and a sold-out response the UI can show without a 500.'},
   {'title': 'The paid order that never shipped',
    'problem': 'A customer pays, the redirect fails, the webhook arrives while the API is restarting, and the order stays pending_payment. Nobody notices until the customer emails four days later. Two more orders are in the same state.',
    'steps': [
     {'text': 'Find them by state age, not by waiting for a complaint.',
      'code': '''SELECT public_id, total, created_at FROM orders
WHERE status = 'pending_payment' AND created_at < NOW() - INTERVAL 15 MINUTE;''',
      'lang': 'sql'},
     {'text': 'Ask the provider directly, because the provider knows what happened even when the webhook did not arrive.',
      'code': '''for (const o of staleOrders) {
  const p = await gateway.payments.findByOrderId(o.public_id);   // one call, the truth
  if (p?.status === "captured") await markPaid(o.public_id, p.id);
}''',
      'lang': 'js'},
     {'text': 'Run that as a sweeper every few minutes, so a missed webhook costs minutes rather than days.',
      'code': '''// every 5 minutes, bounded batch, logged
const stale = await orders.stalePending({ olderThanMinutes: 15, limit: 100 });
await Promise.all(stale.map(reconcileWithProvider));
metrics.gauge("checkout.pending_orders", stale.length);''',
      'lang': 'js'},
     {'text': 'Add the daily settlement reconciliation, which catches anything the sweeper missed.',
      'code': '''-- provider report vs your ledger, once a day
SELECT p.order_id, p.amount FROM provider_settlement p
LEFT JOIN orders o ON o.public_id = p.order_id AND o.status = 'paid'
WHERE p.type = 'capture' AND o.id IS NULL;
-- every row here is money you took and did not ship against''',
      'lang': 'sql'}],
    'final': 'A pending state with an owner, a sweeper that asks the provider rather than waiting, and a daily reconciliation that would have found the three orders on day one.'}],
  'mistakes': [
   {'title': 'Taking the amount from the request',
    'wrong': '''await payments.charge({ amount: req.body.amount, currency: req.body.currency });''',
    'right': '''recompute from the cart server side, store the total, and pass that to the provider''',
    'why': 'The browser is under the customer\'s control, so any field it sends can be edited, and a checkout that trusts a price is a discount for anyone with devtools. You find it as orders whose total does not match the catalogue, usually from a single account, and often months after the first one. Remove the field from the contract, compute in one function, and alert on any order whose total differs from the recomputed price.'},
   {'title': 'Treating the return URL as proof of payment',
    'wrong': '''app.get("/checkout/success", (req, res) => orders.markPaid(req.query.orderId));''',
    'right': '''a signed webhook moves the order to paid, and the success page only reads the state''',
    'why': 'The redirect is a browser event, not a payment event: it can be lost, replayed by anyone who types the URL, and it never arrives for wallet payments that leave the browser entirely. You find it as paid orders with no captured payment, or as unpaid orders that shipped because someone opened the success URL. Mark paid only from a verified webhook or a server-side status check with the provider, and let the success page poll your own order state.'},
   {'title': 'No idempotency on the place-order call',
    'wrong': '''app.post("/checkout", async (req, res) => res.json(await orders.create(req.body)));''',
    'right': '''require an idempotency key, unique index on (account_id, key), replay the first response''',
    'why': 'A double tap, an SDK retry or a network timeout with a client that retries all produce two requests, and without a key both create an order and both charge. You find it as duplicate orders within seconds of each other on the same cart, and as refunds that cost more in support time than the order was worth. The unique index is the guarantee; the stored response is what makes the retry pleasant.'},
   {'title': 'Decrementing stock with a read, a check and a write',
    'wrong': '''const s = await stock.get(sku); if (s.available >= qty) await stock.set(sku, s.available - qty);''',
    'right': '''UPDATE stock SET available = available - ? WHERE sku = ? AND available >= ? and check affected rows''',
    'why': 'Two requests read the same count, both decide there is stock, and both write, so the last write wins and you have sold more than you have. It is invisible in testing and certain in a sale. You find it as orders that cannot be fulfilled, as negative stock counts, and as a support queue full of apologies on the busiest day of the year. Put the condition in the statement and treat zero affected rows as sold out.'},
   {'title': 'Doing the whole checkout inside one long request',
    'wrong': '''// one handler: quote shipping, compute tax, charge the card, send email, update stock''',
    'right': '''short synchronous steps, with the slow and retryable work in a queue or a worker''',
    'why': 'The longer the request, the more ways it can time out after the money moved, and every timeout is an ambiguous state you have to reconcile by hand. You find it as requests that fail at 30 seconds with a captured payment, and as email or stock updates that ran twice on a retry. Keep the request to what must be synchronous, then enqueue the rest with an idempotent job keyed by order id.'}],
  'interview': [
   {'q': 'Walk me through the state machine of an order.',
    'a': 'Draft while the cart is being priced, pending_payment once an attempt is in flight at the provider, paid when the payment is captured, fulfilled after dispatch, and cancelled or refunded as the terminal states. Every transition is a conditional update guarded by the current state, so the database refuses an illegal move. The two transitions that matter most are into paid, which only a verified provider signal may cause, and out of pending_payment, which needs an owner so orders cannot sit there forever.'},
   {'q': 'Where does the price come from?',
    'a': 'The server, always. The client sends cart line ids and quantities, and the server recomputes line prices from the catalogue, applies discounts, adds shipping and tax, and stores the total with the order. The amount sent to the payment provider is that stored total, never a number from the request. Money is stored as integer paise or DECIMAL, and rounding happens once, at the end.'},
   {'q': 'Explain authorisation, capture and settlement.',
    'a': 'Authorisation asks the issuer to hold the amount and reserves the funds. Capture claims the hold and moves the money, and can be for less than the authorised amount. Settlement is the provider paying the merchant, usually T+1 or T+2, minus fees. Authorisations expire in days, so if you capture at dispatch you need a reminder before expiry and a sweep for holds you will never capture.'},
   {'q': 'How do you stop a customer being charged twice?',
    'a': 'An idempotency key generated once per checkout attempt and sent on every retry, stored with the response under a unique index on account and key, and passed to the provider as their idempotency header. The second request reads the first result instead of charging again. The same discipline applies to the webhook handler, deduplicated on the provider event id.'},
   {'q': 'Is the return URL enough to mark an order paid?',
    'a': 'No. The redirect is a browser event, so it can be lost, replayed, or never happen at all for wallet payments. The authoritative signal is a signed webhook, verified against the raw body and deduplicated, with a server-side status check as the fallback. The success page should read your own order state rather than set it.'},
   {'q': 'How do you prevent overselling during a flash sale?',
    'a': 'The condition goes inside the write: UPDATE stock SET available = available - ? WHERE sku = ? AND available >= ?, and zero affected rows means sold out. For carts that hold stock before paying, I add a reservation row with an expiry and a sweeper that returns it. I also reconcile sold quantity against remaining stock after the sale, because a sale is the one time the race is guaranteed to be exercised.'},
   {'q': 'What breaks first when the payment provider is slow?',
    'a': 'Your request timeout, which turns a successful charge into an ambiguous result: the money moved and you have no response. The defences are a timeout on the provider call, an idempotency key so the retry cannot double charge, a pending state that owns the ambiguity, and a sweeper that asks the provider what actually happened. Latency budget matters too: three seconds on the pay tap loses orders even when nothing is broken.'},
   {'q': 'How do you compute tax correctly?',
    'a': 'On the server, from the destination address and the product tax category, using the rules for that place, with the rate table versioned so historical orders keep the rate they were charged. Rounding happens once, at the line or the invoice level, and the choice is documented because it is what reconciliation compares. Never trust a tax number from the browser, and never recompute an old order with today\'s rates.'},
   {'q': 'What would you monitor on a checkout?',
    'a': 'The funnel per step with conversion, the p95 and p99 of the pay call, the count of orders older than fifteen minutes in pending_payment, the number of webhook signature failures, the duplicate-key rate on the idempotency index, and a daily reconciliation count of provider captures with no matching paid order. Each of those maps to a failure mode rather than to a feeling.'},
   {'q': 'How would you test a checkout before a sale?',
    'a': 'Load test order creation with concurrent requests against a single SKU to prove the stock decrement holds, replay the same idempotency key from several clients, kill the process between the provider call and the database write, and run the reconciliation with a deliberately lost webhook. Then walk the funnel in staging against the provider sandbox, including the failure paths the provider can return.'}],
  'practice': [
   {'task': 'Build a checkout that recomputes the total server side, and prove the client cannot influence it with a request that carries an amount field.',
    'good': 'The amount field rejected or ignored, one pricing function, the stored total, and a test that asserts the order total equals the recomputed price for a set of carts. A good answer also covers coupons and rounding.'},
   {'task': 'Prove your order creation is idempotent: five parallel requests with one key, then a database count and a provider charge count.',
    'good': 'One order, one charge, four replays, and a unique index in the schema. A good answer explains what happens if the process dies between the charge and the insert.'},
   {'task': 'Reproduce an oversell under load, fix it, and re-run the same load test.',
    'good': 'The failure reproduced with a number, the conditional update, a reservation window, and the after numbers. A good answer also handles the customer-facing message for sold out.'}],
  'next': [
   ('Stripe docs, idempotent requests', 'https://docs.stripe.com/api/idempotent_requests'),
   ('Razorpay docs, capture settings and webhooks', 'https://razorpay.com/docs/payments/payments/capture-settings/'),
   ('Stripe docs, payment intents and the payment lifecycle', 'https://docs.stripe.com/payments/paymentintents/lifecycle'),
   ('Baymard Institute, checkout usability research', 'https://baymard.com/research/checkout-usability'),
   ('RFC 9110, idempotent methods', 'https://www.rfc-editor.org/rfc/rfc9110.html'),
   ],
}

VIDEOS = {
 'The checkout state machine': {
  'id': 'PWMrsDd36vE', 'title': 'The Order Fulfillment Process Explained in 3 Minutes', 'channel': 'ShipBob',
  'length': '4:37', 'views': '35K',
  'why': 'Shows the states an order passes through in a real fulfilment operation, which is the vocabulary to model before you write any code. It is the business view rather than a state machine implementation, so pair it with the guarded UPDATE on this page.'},
 'Pricing on the server, never in the browser': {
  'id': 'DqhZ9cDfEBw', 'title': 'Excessive trust in client side controls (Video solution, Audio)', 'channel': 'Michael Sommer',
  'length': '2:25', 'views': '20K',
  'why': 'Two and a half minutes that demonstrate editing a client-side control and getting what you asked for, which is the whole bug in one screen recording. Short by design, and the most-watched clip I found on this exact failure.'},
 'Authorisation, capture and settlement': {
  'id': 'gzTYbl2Kwuk', 'title': 'Payment Processing Credit/Debit Cards (Authorization, Clearing and Settlement Basics)', 'channel': '@NurtureLearning',
  'length': '8:54', 'views': '160K',
  'why': 'Explains the parties and the three money movements in plain language, which is what makes authorisation versus capture stop being jargon. The most-watched clear explanation of the card flow I found.'},
 'Idempotency: one order per tap': {
  'id': 'Tt9M0-wtHDo', 'title': 'How Payment APIs Prevent Duplicate Transactions | Prevent Duplicate Transactions| Payment API Design', 'channel': 'Learn Code With Durgesh',
  'length': '14:58', 'views': '4.4K',
  'why': 'Walks the duplicate-charge problem and the key that solves it with API calls on screen. Mid-sized channel, and it stays on the payment path rather than general API design.'},
 'Inventory reservation and oversell': {
  'id': 'U2Acfwcah80', 'title': 'Flash Sale System: System Design Interview (Stripe & Amazon Offers)', 'channel': 'TechPrep',
  'length': '20:20', 'views': '10K',
  'why': 'Treats stock as the contended resource it is during a sale, with reservations and queueing, which is the failure this concept is about. It is a design walkthrough rather than code, so the SQL on this page is the part to keep.'},
 'Shipping, tax and the address': {
  'id': 'kuxLxtnF2ok', 'title': 'Part 2 -  Showing Rates and Taxes at Checkout', 'channel': 'Easyship',
  'length': '1:59', 'views': '723',
  'why': 'A two minute platform clip on showing live rates and taxes at checkout, included because it shows the shape of the data a carrier returns. Small channel and shallow: the server-side rules, rounding and fallbacks are on this page instead.'},
 'Webhooks, pending payments and reconciliation': {
  'id': 'm6DtqSb1BDM', 'title': 'Build a robust Payments service using Idempotency Keys', 'channel': 'Arpit Bhayani',
  'length': '16:36', 'views': '93K',
  'why': 'Builds the service end to end with keys, retries and the ledger, which is the reconciliation mindset in code rather than in a diagram. The best single video here for the money side of a checkout.'},
 'Latency, guest checkout and abandonment': {
  'id': 'cAJO5Ykt0jA', 'title': 'How to Build A Checkout Page That Actually Sells (I Get 460 Sales A Day)', 'channel': 'Maria Wendt',
  'length': '25:57', 'views': '8.4K',
  'why': 'A practitioner talking through the checkout she runs, with the fields and steps she removed and why. It is commerce advice rather than engineering, which is exactly the half engineers skip.'},
}

DIAGRAMS = {"concept": {
 'Authorisation, capture and settlement': {
  'svg': chain([
   {"t": "Checkout page", "s": "collects the choice, not the price", "f": "fails here: the tab closes before the provider call and no attempt exists to reconcile"},
   {"t": "Your server", "s": "prices the cart, writes the order as pending_payment", "f": "fails here: the order is written after the charge, so a crash loses the only record"},
   {"t": "Payment provider", "s": "authorises the amount, holds it on the card", "f": "fails here: the call times out after the hold succeeded and you never learn the payment id"},
   {"t": "Capture", "s": "claims the hold, at dispatch or immediately", "f": "fails here: the authorisation expires before dispatch and the capture fails days later"},
   {"t": "Settlement", "s": "provider pays out T+1 or T+2, minus fees", "f": "fails here: a refund after settlement is a separate flow your ledger does not expect"},
  ]),
  'caption': "The three money movements behind one Pay button, and where each one can stall.",
  'steps': steps(
   ("Checkout page", "sends what the customer chose: cart id, address, payment method, and an idempotency key", "a request with no price in it", "the tab closes mid-payment, so the only record of the attempt is whatever the provider holds"),
   ("Your server", "recomputes the total, stores it, and writes the order as pending_payment before calling anyone", "an order id plus an idempotency key to the provider", "the order is written after the charge, so a crash in between leaves money taken with nothing to attach it to"),
   ("Payment provider", "authorises and returns a payment id with a state", "a payment id, a state, and an expiry date for the hold", "the call times out after the authorisation succeeded, so you retry and the provider answers from its own idempotency store"),
   ("Capture", "claims the authorised amount, in full or in part, when you are ready to ship", "captured funds and a provider event", "the authorisation expires before dispatch, so the capture fails days after the customer paid and the order cannot ship"),
   ("Settlement", "pays the merchant the captured amount minus fees, on the provider's schedule", "a settlement report you reconcile against your ledger", "a refund issued after settlement moves money back outside that report, so reconciliation has to read both directions"),
  ),
 },
 'Webhooks, pending payments and reconciliation': {
  'svg': chain([
   {"t": "Browser redirect", "s": "comes back to the success page", "f": "fails here: it never arrives for a wallet payment that left the browser"},
   {"t": "Signed webhook", "s": "provider reports captured, verified against the raw body", "f": "fails here: the signature is checked on parsed JSON and never verifies"},
   {"t": "Event dedupe", "s": "one row per provider event id", "f": "fails here: a retried webhook marks paid twice and ships twice"},
   {"t": "Order transition", "s": "pending_payment to paid, guarded by the current state", "f": "fails here: the order is already cancelled, and the update silently does nothing"},
   {"t": "Reconciliation", "s": "compares the settlement report with your ledger daily", "f": "fails here: nobody runs it, so a lost webhook is a customer complaint"},
  ]),
  'caption': "Two signals, one of them authoritative, and the job that catches what both missed.",
  'steps': steps(
   ("Browser redirect", "gives the customer a confirmation page and nothing else", "a page that reads your order state", "the redirect is treated as proof of payment, so anyone who opens the URL ships a free order"),
   ("Signed webhook", "carries the provider's version of what happened, signed over the exact bytes sent", "an event id, a type, and a payload with the order id and amount", "the body is parsed before the signature is checked, so the bytes no longer match and every webhook is rejected"),
   ("Event dedupe", "inserts the event id once and drops repeats", "one handler run per event", "a provider retry after your timeout marks the order paid twice and enqueues a second shipment"),
   ("Order transition", "moves pending_payment to paid only if the order is still pending", "a paid order with a paid_at timestamp", "the order was cancelled by the customer minutes earlier, so the guarded update affects zero rows and the money sits unexplained"),
   ("Reconciliation", "compares captures in the settlement report with paid orders in your database", "a list of captures with no order, and orders with no capture", "the job does not exist, so a lost webhook is found by a customer email four days later"),
  ),
 },
}, "company": {
 'A D2C checkout with a two second budget': {
  'svg': chain([
   {"t": "Cart and address", "s": "already priced and validated server side", "f": "fails here: the address is only validated in the browser, so the carrier rejects it after payment"},
   {"t": "Shipping and tax", "s": "quoted with a 1.5s timeout and a flat fallback", "f": "fails here: the carrier API is slow, so the checkout waits and the customer leaves"},
   {"t": "Order write", "s": "pending_payment with an idempotency key", "f": "fails here: no unique key, so a double tap writes two orders"},
   {"t": "Provider call", "s": "authorise with the same key, capture automatic", "f": "fails here: the timeout fires after the charge and the response is lost"},
   {"t": "Webhook and sweeper", "s": "webhook marks paid, sweeper asks the provider about stale orders", "f": "fails here: the webhook is lost during a deploy and nothing else looks"},
  ]),
  'caption': "Five hops between a tap and a paid order, with the budget spent at each one.",
  'steps': steps(
   ("Cart and address", "holds a cart that is already priced and an address that passed a PIN and state check", "a cart id and an address id, nothing else", "the address was validated only in the browser, so the carrier rejects it after the money moved and the order needs a manual fix"),
   ("Shipping and tax", "quotes a rate with a hard timeout and a documented fallback", "a shipping amount and a tax amount the server computed", "the carrier API takes four seconds, the checkout waits, and the customer abandons at the shipping step"),
   ("Order write", "writes the order as pending_payment with the idempotency key from the pay screen", "an order id the rest of the flow can reference", "without a unique key on the idempotency field, a double tap produces two orders and two charges"),
   ("Provider call", "authorises the stored total with the same key, and captures automatically for digital goods", "a payment id and a state", "the client timeout fires at two seconds while the provider is still processing, so the retry must be safe or the customer pays twice"),
   ("Webhook and sweeper", "lets the webhook move the order to paid, and a sweeper asks the provider about anything still pending after fifteen minutes", "a paid order, or a cancelled one with a clear reason", "a deploy restarts the API during the webhook delivery, and without the sweeper the order stays pending until the customer writes in"),
  ),
 },
}}

COMPANY = [
 {'title': 'A D2C checkout with a two second budget',
  'context': 'A direct-to-consumer brand in Mumbai runs its own checkout on Node and MySQL, with Razorpay for cards and UPI and a courier API for rates. Peak is about 900 orders an hour during a campaign, the p95 of the pay call is 1.4 seconds, and the team is three engineers. Every incident they have had is on this page: duplicate charges, orders stuck pending, and one flash sale that oversold a jacket.',
  'flow': [
   {'step': 'The cart is priced on the server and the quote is stored, so the pay step has nothing to compute except the payment itself.',
    'code': '''const quote = await pricing.quote({ cartId, accountId, coupon });
await db.query(
  "INSERT INTO order_quotes (cart_id, subtotal, discount, shipping, tax, total, expires_at) VALUES (?,?,?,?,?,?, NOW() + INTERVAL 30 MINUTE)",
  [cartId, quote.subtotal, quote.discount, quote.shipping, quote.tax, quote.total]);''',
    'lang': 'sql'},
   {'step': 'The pay endpoint writes the order as pending_payment with an idempotency key, then calls the provider with the stored total.',
    'code': '''const order = await orders.createPending({ cartId, accountId, idempotencyKey, total: quote.total });
const payment = await gateway.orders.create({
  amount: quote.total, currency: "INR", receipt: order.publicId,
  notes: { order_id: order.publicId },
}, { idempotencyKey });   // the same key, so the provider dedupes too''',
    'lang': 'js'},
   {'step': 'The webhook is the only thing that marks an order paid, verified on the raw body and deduplicated on the event id.',
    'code': '''const ok = verifyHmac(req.body, req.get("x-razorpay-signature"), process.env.RZP_WEBHOOK_SECRET);
if (!ok) return res.status(400).end();
const event = JSON.parse(req.body.toString());
await db.query("INSERT IGNORE INTO webhook_events (event_id, type) VALUES (?,?)", [event.id, event.event]);
await db.query("UPDATE orders SET status='paid', paid_at=NOW(3) WHERE public_id=? AND status='pending_payment'",
  [event.payload.payment.entity.order_id]);''',
    'lang': 'js'},
   {'step': 'A sweeper asks the provider about anything still pending, so a lost webhook costs minutes rather than days.',
    'code': '''SELECT public_id FROM orders
WHERE status = 'pending_payment' AND created_at < NOW() - INTERVAL 15 MINUTE
LIMIT 100;
-- for each: gateway.orders.fetchPayments(public_id), then markPaid if captured''',
    'lang': 'sql'},
   {'step': 'Stock is decremented by a conditional update at order creation, with a reservation released if the payment never completes.',
    'code': '''UPDATE stock SET available = available - 1 WHERE sku = ? AND available >= 1;
-- 0 rows -> 409 sold_out
-- the sweeper releases stock for orders cancelled after 15 minutes unpaid''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Two charges for one order, eleven times in a week, each refunded by hand',
    'why': 'The pay button called the API on every tap, the client had no idempotency key, and the orders table had no unique constraint, so both requests charged. The provider also received two separate orders because the receipt field was generated per request.',
    'fix': 'A key generated on the pay screen, a unique index on (account_id, idempotency_key), and the same key sent to the provider as its idempotency header. The duplicate-key error now returns the first order instead of charging again.'},
   {'what': 'A jacket oversold by 60 units during a two hour campaign',
    'why': 'Stock was read, checked in application code, and written back, so concurrent requests all saw the same available count. The sale was the first time the endpoint saw more than a few requests a second.',
    'fix': 'The condition moved into the UPDATE, with zero affected rows treated as sold out, and a reservation window for unpaid carts. The next campaign was load tested at fifty concurrent requests on a single SKU before it started.'},
   {'what': 'Four orders paid but never fulfilled, found by customers rather than by monitoring',
    'why': 'Webhook delivery hit the API during a rolling deploy, three deliveries got a 502, and the provider retried for a day and then stopped. Nothing in the system asked the provider what happened, and the pending_payment state had no owner.',
    'fix': 'A sweeper every five minutes for orders pending longer than fifteen minutes, a daily reconciliation against the settlement report, and an alert on the count of stale pending orders rather than on error rate alone.'}],
  'question': 'Which of these three would your logs have shown you before a customer did?'},
 {'title': 'A flash sale on a marketplace',
  'context': 'A marketplace runs limited drops: 500 units of a shoe, announced at 8pm, with 40,000 people on the page. The order path is shared with normal traffic, the stock lives in MySQL, and the payment provider rate limits at a few hundred requests a second. The design question is not throughput, it is who is allowed to hold a unit and for how long.',
  'flow': [
   {'step': 'The drop opens with a stock row per variant, and every request takes a conditional decrement before it does anything else.',
    'code': '''UPDATE stock SET available = available - 1, reserved = reserved + 1
WHERE variant_id = ? AND available >= 1;
-- 0 rows -> sold out, and the API answers 409 without touching the provider''',
    'lang': 'sql'},
   {'step': 'A reservation row records the hold and its expiry, so an unpaid cart gives the unit back automatically.',
    'code': '''INSERT INTO reservations (variant_id, cart_id, qty, expires_at)
VALUES (?, ?, 1, NOW() + INTERVAL 10 MINUTE);''',
    'lang': 'sql'},
   {'step': 'The provider call is queued behind a limiter, because a few hundred authorisations a second is the provider\'s limit, not yours.',
    'code': '''// token bucket in Redis, sized to the provider's documented limit
if (!await bucket.take("razorpay:auth", { rate: 150, burst: 300 })) {
  return res.status(429).set("Retry-After", "1").json({ code: "queue_full" });
}''',
    'lang': 'js'},
   {'step': 'The sweeper releases expired reservations in batches, and the drop closes on stock rather than on a timer.',
    'code': '''UPDATE stock s JOIN reservations r ON r.variant_id = s.variant_id
SET s.available = s.available + r.qty, s.reserved = s.reserved - r.qty, r.released = 1
WHERE r.expires_at < NOW() AND r.released = 0 LIMIT 500;''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'The drop sold 800 units of a 500 unit run in ninety seconds',
    'why': 'Two code paths decremented stock: the new drop endpoint used a conditional update, and an older cart endpoint still used read-check-write. Traffic split between them and the old path oversold.',
    'fix': 'One function owns the decrement, and the old endpoint was deleted rather than patched. A load test against a single variant now runs before every drop, and a post-drop reconciliation compares paid order lines against stock movement.'},
   {'what': 'The provider started returning 429s and the checkout showed a generic error',
    'why': 'Forty thousand people arrived in the same minute, the API called the provider on every request, and the provider rate limited at a few hundred a second. The error surfaced as a 500 with no explanation.',
    'fix': 'A token bucket in front of the provider call, sized to the documented limit, returning a 429 with Retry-After that the UI turns into a queue message. Requests beyond the limit wait in the client, not in the database.'},
   {'what': 'Reserved stock never came back and the drop closed with units unsold',
    'why': 'The reservation sweeper ran every hour, but the drop lasted twenty minutes, so every abandoned cart held a unit for the rest of the sale. The expiry was right and the release cadence was wrong.',
    'fix': 'Run the sweeper every minute during a drop, and alert when reserved stock is high while available stock is zero, because that pair means units are held by carts that will never pay.'}],
  'question': 'In a drop, what protects the database: the queue in front of it, or the conditional update inside it?'}]

PROJECTS = [
 {'title': 'A checkout you cannot cheat',
  'brief': 'Build the smallest real checkout: a cart, a quote, an order, a fake payment provider, and a webhook. Then attack your own checkout with curl: change the price, replay the success URL, send the webhook twice, and fire the same idempotency key five times in parallel. Write down what each attack did.',
  'time': '6 hours',
  'stack': 'Node 22, Express, MySQL, a fake provider that can be told to time out',
  'steps': [
   {'text': 'Start with the schema: orders with a status enum, a unique idempotency key, and a stored total computed by the server.',
    'code': '''CREATE TABLE orders (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  public_id CHAR(26) NOT NULL UNIQUE,
  account_id BIGINT UNSIGNED NOT NULL,
  status ENUM('pending_payment','paid','cancelled','refunded') NOT NULL,
  total DECIMAL(12,2) NOT NULL,
  idempotency_key VARCHAR(64) NOT NULL,
  UNIQUE KEY uniq_idem (account_id, idempotency_key)
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'text': 'Write the quote endpoint so the price never comes from the client, and store the quote so the pay step uses the same numbers.',
    'code': '''POST /checkout/quote  { cartId, coupon }
-> { quoteId, subtotal, discount, shipping, tax, total, expiresAt }

POST /checkout/pay    { quoteId, addressId }  + Idempotency-Key header
-> { orderId, status: "pending_payment", paymentUrl }''',
    'lang': 'bash'},
   {'text': 'Write the fake provider with three behaviours you can trigger: succeed, time out after charging, and fail before charging.',
    'code': '''// ?behaviour=timeout_after_charge is the one that teaches you the most
app.post("/provider/charge", (req, res) => {
  const charge = { id: `ch_${n++}`, amount: req.body.amount, status: "captured" };
  charges.push(charge);
  if (req.query.behaviour === "timeout_after_charge") return setTimeout(() => res.destroy(), 2000);
  res.json(charge);
});''',
    'lang': 'js'},
   {'text': 'Attack it, then fix it, then attack it again with the same scripts and keep the output as evidence.',
    'code': '''# price tampering
curl -X POST localhost:3000/checkout/pay -H 'content-type: application/json' \\
  -d '{"quoteId":"q1","amount":100}'        # amount ignored, total from the quote
# replay the success URL
curl localhost:3000/checkout/success?orderId=01J...   # reads state, does not set it
# five parallel pays with one key
seq 5 | xargs -P5 -I{} curl -s -o /dev/null -w "%{http_code} " -X POST localhost:3000/checkout/pay \\
  -H 'idempotency-key: k1' -d '{"quoteId":"q1"}'; echo''',
    'lang': 'bash'}],
  'done': ['A checkout where the client cannot influence the total, proven with a curl attempt',
           'One order and one charge from five parallel requests with the same key',
           'A success page that reads order state instead of writing it',
           'A webhook handler that survives the same event twice',
           'A pending order that a sweeper resolves after a simulated lost webhook'],
  'learn': 'You will have attacked your own checkout, which is the only way to believe the state machine matters. The four scripts are also a demo you can walk an interviewer through.'},
 {'title': 'An oversell-proof stock service',
  'brief': 'Build stock handling that survives a sale: conditional decrement, reservations with expiry, and a reconciliation that compares paid order lines against stock movement. Then run fifty concurrent requests at one SKU and show the numbers.',
  'time': '4 hours',
  'stack': 'Node, MySQL, a load script, one SKU with 100 units',
  'steps': [
   {'text': 'Write the naive version first, so the failure is yours and not a story you read.',
    'code': '''const s = await getStock(sku);
if (s.available >= qty) await setStock(sku, s.available - qty);   // race lives here''',
    'lang': 'js'},
   {'text': 'Run 400 requests at 50 concurrency and record how many orders were created against 100 units.',
    'code': '''seq 400 | xargs -P50 -I{} curl -s -o /dev/null -X POST localhost:3000/orders -d '{"sku":"DROP-01"}'
SELECT COUNT(*) FROM orders WHERE sku='DROP-01';   -- 400 on 100 units''',
    'lang': 'bash'},
   {'text': 'Replace it with the conditional update and re-run the identical load.',
    'code': '''UPDATE stock SET available = available - 1 WHERE sku = ? AND available >= 1;
-- 100 succeed, 300 get 409, available ends at 0''',
    'lang': 'sql'},
   {'text': 'Add reservations for the unpaid window and a sweeper, then test the case where a cart never pays.',
    'code': '''-- reserve, then let the sweeper release
INSERT INTO reservations (sku, qty, cart_id, expires_at) VALUES (?,?,?, NOW() + INTERVAL 10 MINUTE);
UPDATE stock s JOIN reservations r ON r.sku = s.sku
SET s.available = s.available + r.qty WHERE r.expires_at < NOW() AND r.released = 0;''',
    'lang': 'sql'}],
  'done': ['The oversell reproduced with a number, then eliminated with a number',
           'A reservation window with a sweeper, tested with an abandoned cart',
           'A reconciliation query comparing paid lines against stock movement',
           'A 409 response the UI can show as sold out rather than an error'],
  'learn': 'You will be able to answer the flash sale question with a load test you ran, which is more convincing than a design diagram.'},
 {'title': 'A reconciliation job that finds the money',
  'brief': 'Write the job that runs every day and compares what your payment provider says happened with what your database recorded. Build it against a fake provider with deliberately broken cases: a capture with no order, an order paid twice, and a refund you never recorded.',
  'time': '5 hours',
  'stack': 'Node, MySQL, a settlement CSV or a fake provider API',
  'steps': [
   {'text': 'Load a settlement file and your own ledger into two tables, with the provider id as the join key.',
    'code': '''CREATE TABLE provider_settlement (
  provider_id VARCHAR(64) PRIMARY KEY, order_id VARCHAR(26),
  type ENUM('authorize','capture','refund'), amount DECIMAL(12,2), fee DECIMAL(12,2), settled_at DATETIME
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'text': 'Write the three queries that matter: captured but not paid, paid but not captured, and refunded without a refund row.',
    'code': '''-- money taken, order not marked paid
SELECT p.order_id, p.amount FROM provider_settlement p
LEFT JOIN orders o ON o.public_id = p.order_id AND o.status IN ('paid','fulfilled')
WHERE p.type='capture' AND o.id IS NULL;

-- order marked paid, no capture at the provider
SELECT o.public_id FROM orders o
LEFT JOIN provider_settlement p ON p.order_id = o.public_id AND p.type='capture'
WHERE o.status='paid' AND p.provider_id IS NULL;''',
    'lang': 'sql'},
   {'text': 'Make the job idempotent and bounded, and have it write a report rather than fix things silently.',
    'code': '''for (const row of findings) {
  await db.query("INSERT IGNORE INTO recon_findings (day, kind, ref, amount) VALUES (?,?,?,?)",
    [day, row.kind, row.ref, row.amount]);
}
// humans decide what to refund or fix; the job only proves the mismatch''',
    'lang': 'js'},
   {'text': 'Run it against the deliberately broken data and check it finds exactly the three planted cases.',
    'code': '''node recon.js --day 2026-12-27
# captured_no_order  1  order 01J8... amount 4999.00
# paid_no_capture    1  order 01J9... amount 1299.00
# refund_unrecorded  1  order 01JA... amount 4999.00''',
    'lang': 'bash'}],
  'done': ['Three queries that each map to a real failure mode',
           'A job that writes findings and never edits money data',
           'The three planted cases found, and nothing else reported',
           'A daily run scheduled, with the finding count on a dashboard'],
  'learn': 'You will have built the safety net that catches every other bug on this page, and you will know why reconciliation is a job and not a promise.'}]

INTERVIEW_KINDS = [
 "system design", "fundamentals", "fundamentals", "practical", "debugging",
 "debugging", "debugging", "practical", "system design", "practical"]

# the four standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': '3-D Secure and SCA',
  'body': "Strong customer authentication is a regulatory requirement in several markets and a risk tool everywhere: the issuer asks the customer to prove they are the cardholder, with a code, an app approval or a biometric, before the payment is authorised. In the card networks that is 3-D Secure, and the modern version does the check invisibly for most low-risk payments and challenges only the ones that need it, which is why the flow has three outcomes rather than two: frictionless success, a challenge the customer must complete, and a failure. The engineering shape is what matters. The authentication happens on the provider's page or in an iframe, never in your own form, and the result comes back as a token your server uses to authorise the payment. The customer can abandon mid-challenge, so the order stays pending and the webhook decides the outcome. And a challenge adds ten to thirty seconds to the pay tap, which is why it belongs in the latency budget rather than in a surprise.",
  'code': r'''# the server creates the payment intent and tells the client whether a challenge is needed
import stripe

def create_payment(order) -> dict:
    intent = stripe.PaymentIntent.create(
        amount=order.total_minor,
        currency=order.currency,
        customer=order.customer_stripe_id,
        payment_method_types=["card"],
        payment_method_options={"card": {"request_three_d_secure": "automatic"}},
        metadata={"order_id": order.id},
        idempotency_key=f"order-{order.id}",          # one intent per order, however often retried
    )
    return {"client_secret": intent.client_secret,
            "needs_action": intent.status == "requires_action"}   # the challenge, not a failure

# and the authoritative outcome, whichever way the challenge went
def on_webhook(event: dict) -> None:
    intent = event["data"]["object"]
    order_id = intent["metadata"]["order_id"]
    if event["type"] == "payment_intent.succeeded":
        mark_paid(order_id, intent["id"])
    elif event["type"] in ("payment_intent.payment_failed", "payment_intent.canceled"):
        mark_failed(order_id, intent.get("last_payment_error", {}).get("code", "unknown"))''',
  'lang': 'python'},
 {'name': 'PCI scope and card data',
  'body': "The card networks' security standard applies to every system that stores, processes or transmits card data, and the cheapest way to comply is to make sure your systems never touch it. The pattern is tokenisation at the provider: the browser sends the card details directly to the provider's hosted field, the provider returns a token, and your server only ever sees the token, the last four digits and the brand. That keeps the heavy requirements off your infrastructure, and it is why a checkout that posts a card number to your own API is a decision to take on the full audit. Two further rules matter in practice. Never log the request body on a payment endpoint, because a card number in a log is a card number in scope. And be careful with the pieces that creep in: a saved card is a token, a refund is an API call, but a screenshot of a card in a support ticket is card data, and so is a CSV export from a provider dashboard.",
  'code': r'''# hosted fields: the browser talks to the provider, the server only ever sees a token
import re
import stripe

CARD_IN_TEXT = re.compile(r"\b(?:\d[ -]*?){13,19}\b")

def redact(payload: dict) -> dict:
    """Nothing that looks like a card number reaches a log, a queue or a support tool."""
    out = {}
    for k, v in payload.items():
        if isinstance(v, str):
            out[k] = CARD_IN_TEXT.sub("[card]", v)
        elif isinstance(v, dict):
            out[k] = redact(v)
        else:
            out[k] = v
    return out

def pay(order, token: str) -> dict:
    # token comes from the provider's hosted field: the PAN never touched this server
    intent = stripe.PaymentIntent.create(
        amount=order.total_minor, currency=order.currency,
        payment_method=token, confirm=True,
        idempotency_key=f"order-{order.id}")
    # store only what you are allowed to store and what support actually needs
    save_payment_ref(order.id, intent.id, intent.charges.data[0].payment_method_details.card.last4)
    return redact({"status": intent.status, "intent": intent.id})''',
  'lang': 'python'},
 {'name': 'Fraud and risk checks',
  'body': "Fraud checks run between the customer tapping pay and the money being captured, and the design question is what a blocked order costs versus a fraudulent one. Three signals do most of the work: velocity, the same card or address or device trying many orders quickly; mismatch, a billing country, a shipping country and an IP that do not agree; and history, a new account with a high-value order and a first-time card. The provider's own risk score covers a lot of this, and its rules engine lets you decide per outcome: allow, review, block. The pattern that works is to allow the clear ones, hold the ambiguous ones for review, and block only what is clearly bad, because a false block loses a customer permanently while a review costs a few hours. Two rules: never tell the customer why they were declined in detail, since that is a guide for the next attempt, and make the review queue a real queue with an SLA, because a held order that nobody reviews is a cancelled order with extra steps.",
  'code': r'''# allow, review or block, with the reasons recorded and the queue actually worked
from dataclasses import dataclass

@dataclass
class Signals:
    orders_last_hour: int
    billing_country: str
    shipping_country: str
    ip_country: str
    account_age_days: int
    amount_minor: int
    card_seen_before: bool

def assess(s: Signals) -> tuple[str, list[str]]:
    reasons = []
    if s.orders_last_hour > 3:
        reasons.append("velocity")
    if len({s.billing_country, s.shipping_country, s.ip_country}) > 1:
        reasons.append("country_mismatch")
    if s.account_age_days < 1 and s.amount_minor > 500000:
        reasons.append("new_account_high_value")
    if not s.card_seen_before and s.amount_minor > 200000:
        reasons.append("new_card")

    if "velocity" in reasons or len(reasons) >= 3:
        return "block", reasons
    if reasons:
        return "review", reasons          # a person decides, with an SLA on the queue
    return "allow", reasons

print(assess(Signals(1, "IN", "IN", "IN", 400, 129900, True)))
print(assess(Signals(5, "IN", "AE", "NL", 0, 800000, False)))''',
  'lang': 'python'},
 {'name': 'Testing with sandbox and test cards',
  'body': "A payment integration is tested against the provider's sandbox with the provider's test cards, and the point of the exercise is the failure paths rather than the happy one. The sandbox gives you deterministic cards: one that always succeeds, one that is declined, one that requires authentication, one that fails after authorisation. Each of those is a scenario your order state machine has to handle, and the one people forget is the asynchronous one, where the customer never returns to your success page and the only signal is a webhook. Two habits make the tests worth having. Drive the webhook directly rather than through the browser, since the webhook is the authoritative event and a test that only covers the redirect proves nothing about the order that matters. And test the duplicate webhook, because the provider retries and a handler that is not idempotent will mark an order paid twice or ship it twice.",
  'code': r'''# the failure paths, driven through the provider's sandbox and the webhook handler
import pytest
import stripe

CARDS = {
    "success":        "4242424242424242",
    "declined":       "4000000000000002",
    "needs_3ds":      "4000002500003155",
    "fails_on_capture": "4000000000000341",
}

@pytest.mark.parametrize("case,expected_state", [
    ("success", "paid"),
    ("declined", "payment_failed"),
    ("needs_3ds", "requires_action"),
])
def test_checkout_paths(case, expected_state, order, api, provider):
    token = provider.tokenise(CARDS[case])
    resp = api.post("/checkout/pay", json={"order_id": order.id, "token": token})
    assert resp.status_code in (200, 402)
    assert api.get(f"/orders/{order.id}").json()["state"] == expected_state

def test_webhook_is_idempotent(api, order, provider):
    event = provider.webhook_event("payment_intent.succeeded", order.id)
    api.post("/webhooks/payments", json=event)
    api.post("/webhooks/payments", json=event)          # the provider retries: same event twice
    assert api.get(f"/orders/{order.id}").json()["state"] == "paid"
    assert api.get(f"/orders/{order.id}/shipments").json()["count"] == 1''',
  'lang': 'python'},
]
