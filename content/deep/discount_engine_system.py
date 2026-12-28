# -*- coding: utf-8 -*-
"""Deep page: discount engine (system)."""

from diagrams import chain, steps

PAGE = {
 'title': 'Discount engine',
 'standfirst': 'A discount engine is a small program with an outsized blast radius: it decides how much money the business gives away, it runs on every cart change, and every mistake in it is either a customer who was overcharged or a margin that quietly disappeared. The hard part is not the percentage. It is the order of application, the limits, and the invoice that has to match the total forever.',
 'what': {
  'plain': 'A discount engine takes a cart and a set of rules (coupons, automatic offers, tiered pricing, shipping thresholds) and returns a priced cart: which discounts applied, how much each took off, which lines they landed on, and why the ones that did not apply were rejected. It runs on the server on every cart change, it is deterministic for a given input, and its output is stored with the order so the invoice can be reproduced months later.',
  'picture': 'A festive sale runs three offers at once: 20 percent off orders above 2,000, a first-order coupon for 300, and free shipping above 999. A customer stacks all three, the order lands at 40 percent off with free shipping, and finance finds out from the margin report. The engine had no exclusivity rules and no stacking order, so the answer depended on which rule ran last.',
  'aside': 'The interview version is a rule engine question in disguise: how do you represent offers, how do you decide what stacks, and how do you keep the price the customer saw, the price you charged and the invoice you filed identical. Those three agreeing is the whole job.',
 },
 'why': {
  'problem': 'Discounts are the most edited part of any commerce system and the least tested. Marketing wants a new rule by Friday, the rule interacts with two others, and nobody can say what the combination does until customers find it. Without a fixed order of application and explicit exclusivity, the engine becomes a set of if statements whose output depends on insertion order.',
  'before': 'Before engines, discounts were hardcoded: a coupon table with a percent and an expiry, applied once at checkout. That worked until the business wanted first-order-only, category-limited, stackable-with-shipping, per-customer-once offers, at which point the code turned into a decision tree nobody could review, and finance could not answer what a campaign cost.',
  'aside': 'The economics matter as much as the code: an engine that cannot explain itself to finance is an engine that gets replaced by a spreadsheet, and then the margin leaks somewhere worse. The report that matters is discount as a share of gross, per campaign, next to the redemptions that were rejected and why, because a rule that rejects everything is as expensive as one that gives everything away.',
 },
 'concepts': [
  {'name': 'Discount types and the order they apply',
   'body': 'There are four kinds of discount and they are not interchangeable. A line discount reduces one item (20 percent off this shirt). An order discount reduces the subtotal (300 off above 2,000). A shipping discount reduces the delivery fee, which is not the same money as the goods. A payment discount is funded by the payment provider, like a card offer, and must not change your invoice value. The order of application has to be fixed and documented: line discounts first, then order discounts on the reduced subtotal, then shipping, then tax on whatever is left. Change that order and the same cart costs a different amount, which is why it lives in one function with tests rather than in each endpoint. Write the order down next to the function, and put a test on the sequence rather than on each rule in isolation.',
   'code': '''// one function, one documented order, and the result stored with the order
function priceCart(cart, offers) {
  let lines = cart.lines.map(l => ({ ...l, discount: 0 }));
  lines = applyLineOffers(lines, offers);            // 1. per item
  const subtotal = sum(lines.map(l => l.price * l.qty - l.discount));
  const orderDiscount = applyOrderOffers(subtotal, offers);   // 2. on the reduced subtotal
  const shipping = shippingFor(cart.address, subtotal - orderDiscount);
  const shippingDiscount = applyShippingOffers(shipping, offers);  // 3. shipping only
  const taxable = subtotal - orderDiscount;          // 4. tax after discount, never before
  const tax = taxFor(lines, taxable, cart.address);
  return { lines, subtotal, orderDiscount, shipping, shippingDiscount, tax,
           total: taxable + shipping - shippingDiscount + tax };
}''',
   'lang': 'js'},
  {'name': 'Coupons: limits, single use and the race',
   'body': 'A coupon is a row with a code, a rule, and counters: total redemptions, per customer redemptions, a start and an end, and often a budget. The dangerous part is the counter, because checking a count and then incrementing it is a race, and a sale is exactly when a thousand people redeem the last hundred codes at once. Make the check part of the write: a conditional UPDATE that only succeeds while redemptions remain, or a unique index on (coupon, customer) for the per-customer rule, or a short lived lock in Redis keyed by the code. Then store the redemption as its own row with the order id, so a retry can see that this order already used the coupon rather than burning a second use.',
   'code': '''-- the counter is the check: one statement, no read-then-write
UPDATE coupons SET redeemed = redeemed + 1
WHERE code = ? AND active = 1 AND NOW() BETWEEN starts_at AND ends_at
  AND redeemed < max_redemptions;
-- 0 rows affected: exhausted, expired or inactive, and the customer gets a clear message

-- per-customer limit as a constraint, not a query
CREATE TABLE coupon_redemptions (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  coupon_id BIGINT UNSIGNED NOT NULL,
  customer_id BIGINT UNSIGNED NOT NULL,
  order_id BIGINT UNSIGNED NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  UNIQUE KEY uniq_customer (coupon_id, customer_id),
  UNIQUE KEY uniq_order (coupon_id, order_id)
) ENGINE=InnoDB;''',
   'lang': 'sql'},
  {'name': 'Stacking, exclusivity and priority',
   'body': 'Two questions decide every combination: may these two offers apply together, and in what order. Model both explicitly. Exclusivity groups say that a coupon from the festive group cannot be combined with a clearance item offer. Priority says which applies first when both could, and whether a later offer applies to the amount left after the earlier one or to the original subtotal. The default that causes the least damage is that offers are exclusive unless someone has deliberately marked them stackable, because the alternative is a customer discovering a combination marketing never priced. The failure mode is emergent stacking: no rule says these cannot combine, so they do, and the discount is larger than any single campaign budget.',
   'code': '''// each offer declares what it can combine with, and the engine enforces it
const offers = [
  { id: "festive20", group: "festive", stackable: false, priority: 10, apply: ... },
  { id: "first300",  group: "acquisition", stackable: false, priority: 20, apply: ... },
  { id: "freeship",  group: "shipping", stackable: true,  priority: 30, apply: ... },
];

function select(applicable) {
  const chosen = [];
  for (const o of applicable.sort((a, b) => a.priority - b.priority)) {
    const conflict = chosen.some(c => !c.stackable || !o.stackable || c.group === o.group);
    if (conflict) continue;
    chosen.push(o);
  }
  return chosen;
}
// and every rejected offer is returned with a reason, so support can explain it''',
   'lang': 'js'},
  {'name': 'A rules engine or plain code',
   'body': 'There is a real choice here. A rules engine represents offers as data, so marketing can create one without a deploy, at the cost of a language nobody fully owns and a debugging session that starts with a JSON blob. Plain code is faster to write, easier to test and much easier to read, at the cost of a deploy per campaign. The honest middle is a small typed rule model (what it applies to, the condition, the benefit, the limits) evaluated by one function, with new campaign shapes added as code but the parameters as data. The failure mode of a full rules engine is the rule that nobody can explain and nobody dares delete, and it will outlive the person who wrote it.',
   'code': '''// a typed offer, evaluated by one function: data for parameters, code for shapes
type Offer =
  | { kind: "percent"; scope: "line" | "order"; value: number; maxOff?: number; sku?: string }
  | { kind: "flat";    scope: "order"; value: number; minSubtotal: number }
  | { kind: "freeShipping"; minSubtotal: number };

function benefitFor(offer: Offer, cart: Cart): number {
  switch (offer.kind) {
    case "percent": {
      const base = offer.scope === "line" ? cart.lineTotal(offer.sku) : cart.subtotal;
      return Math.min(Math.round(base * offer.value / 100), offer.maxOff ?? Infinity);
    }
    case "flat":    return cart.subtotal >= offer.minSubtotal ? offer.value : 0;
    case "freeShipping": return cart.subtotal >= offer.minSubtotal ? cart.shipping : 0;
  }
}''',
   'lang': 'js'},
  {'name': 'Pricing the cart on every change',
   'body': 'The cart is repriced on every change: add an item, remove one, change the address, pick a shipping option, apply a code. Each of those can change which offers are valid, so the price shown must be recomputed server side every time rather than patched. That means the quote has a version and an expiry, and the checkout charges the quote the customer saw, not a fresh calculation at payment time, because a campaign ending between the cart and the payment is a customer who agreed to one number and was charged another. Store the quote with the offer ids and amounts, so support can answer why it cost that much, and so the invoice can be rebuilt from facts rather than recalculated with today\'s rules. A quote also gives you a place to record which offers were rejected, which answers the question support asks most often: why did my code not work.',
   'code': '''-- the quote is a stored fact, with the offers that produced it
CREATE TABLE quotes (
  id CHAR(26) PRIMARY KEY,
  cart_id CHAR(26) NOT NULL,
  subtotal DECIMAL(12,2) NOT NULL,
  discount_total DECIMAL(12,2) NOT NULL,
  shipping DECIMAL(12,2) NOT NULL,
  tax DECIMAL(12,2) NOT NULL,
  total DECIMAL(12,2) NOT NULL,
  offers JSON NOT NULL,                 -- [{id, amount, scope, lines: [...]}]
  expires_at DATETIME(3) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB;

-- checkout charges the stored total, and fails loudly if the quote expired
const quote = await quotes.get(quoteId);
if (quote.expiresAt < new Date()) return problem(res, 409, "quote_expired", "Prices changed, please review");
await payments.authorise({ amount: quote.total, currency: "INR" });''',
   'lang': 'sql'},
  {'name': 'Allocating a discount across lines',
   'body': 'An order discount has to land somewhere, because returns and refunds work per line and an invoice needs a discount per item. If a 300 order discount sits only at the header, then returning one of three items becomes an argument about how much of the 300 belongs to it. Allocate proportionally to line value, with the rounding remainder going to the largest line, and store the allocated amount on each line. That allocation is what makes a partial refund correct, and it is what the tax calculation needs, since tax is computed on the discounted line value. The failure mode is an order discount with no allocation, so a partial return either refunds too much or too little, and finance has to fix it by hand. The allocation is also what the invoice needs, because tax is computed on the discounted line value rather than the list price.',
   'code': '''// proportional allocation, remainder to the largest line, in paise
function allocate(lines, amount) {
  const base = sum(lines.map(l => l.net));
  let left = amount;
  const out = lines.map((l, i) => {
    const share = i === lines.length - 1
      ? left
      : Math.floor(amount * l.net / base);
    left -= share;
    return { ...l, allocated: share };
  });
  return out;   // sum(out.allocated) === amount, exactly, no rounding drift
}

-- and the line stores it, so a return knows what was actually paid for that item
ALTER TABLE order_lines ADD COLUMN discount_allocated DECIMAL(12,2) NOT NULL DEFAULT 0;''',
   'lang': 'js'},
  {'name': 'Tax after discount, and the invoice that must match',
   'body': 'Tax is computed on the discounted value, per line, at the rate for that product and destination, and the invoice has to show the discount and the tax consistently with what was charged. That sounds bureaucratic until the first audit or the first customer who asks for a GST invoice and finds the numbers do not add up. The invoice is a legal document in most countries, which means it is immutable: once issued, a correction is a credit note, not an edit. So the invoice is generated from the stored order lines and their allocated discounts, never recalculated, and the tax rate applied is stored with it. The failure mode is recomputing tax at invoice time with a rate that changed, so the invoice total differs from the payment and reconciliation breaks.',
   'code': '''-- the invoice line is a snapshot: rate, taxable value, tax, all stored
CREATE TABLE invoice_lines (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  invoice_id BIGINT UNSIGNED NOT NULL,
  sku VARCHAR(64) NOT NULL,
  qty INT NOT NULL,
  gross DECIMAL(12,2) NOT NULL,
  discount DECIMAL(12,2) NOT NULL,
  taxable DECIMAL(12,2) NOT NULL,          -- gross - discount
  tax_rate DECIMAL(5,2) NOT NULL,          -- the rate on the day, not today's
  tax DECIMAL(12,2) NOT NULL,
  KEY idx_invoice (invoice_id)
) ENGINE=InnoDB;

-- the invoice total must equal the payment, and that is a test, not a hope
SELECT i.id, i.total, p.amount FROM invoices i
JOIN payments p ON p.order_id = i.order_id
WHERE i.total <> p.amount;   -- expected: 0 rows, checked nightly''',
   'lang': 'sql'},
  {'name': 'Abuse: the same code, ten accounts, one address',
   'body': 'Every public coupon gets abused, and the abuse is not sophisticated: the same person with ten accounts, the same delivery address, a disposable email domain, or a code scraped from a newsletter and posted on a deals forum. The defences are boring and effective: limit per customer by something harder to create than an email (phone, payment instrument, address), require a minimum order value that makes the discount unprofitable to farm, cap the total budget so a leak is bounded, and log every redemption with the device and address so a pattern is visible. The failure mode is a first-order coupon with no cap, discovered by a deals community, redeemed thousands of times against the same address, and by then the money is gone. Budgets bound the damage, but the pattern query is what turns a leak into a fixed rule, because it names the accounts and the addresses that did it',
   'code': '''-- redemption limits that are harder to farm than an email address
CREATE TABLE coupon_redemptions (
  coupon_id BIGINT UNSIGNED NOT NULL,
  customer_id BIGINT UNSIGNED NOT NULL,
  order_id BIGINT UNSIGNED NOT NULL,
  phone_hash CHAR(64) NULL,
  address_hash CHAR(64) NULL,
  device_id VARCHAR(64) NULL,
  amount DECIMAL(12,2) NOT NULL,
  UNIQUE KEY uniq_customer (coupon_id, customer_id),
  KEY idx_address (coupon_id, address_hash),
  KEY idx_phone (coupon_id, phone_hash)
) ENGINE=InnoDB;

-- the query that finds a farm before the budget is gone
SELECT coupon_id, address_hash, COUNT(DISTINCT customer_id) accounts, SUM(amount) given
FROM coupon_redemptions
GROUP BY coupon_id, address_hash
HAVING accounts > 3 ORDER BY given DESC;''',
   'lang': 'sql'},
 ],
  'worked': [
   {'title': 'The stack that gave away 40 percent',
    'problem': 'During a festive sale, customers discover that a 20 percent order offer, a 300 first-order coupon and free shipping all apply together. Average discount goes from 18 to 41 percent, and finance sees it in the weekly margin report three days later.',
    'steps': [
     {'text': 'Reproduce the combination and print the offers that applied, which is the data the engine never returned.',
      'code': '''curl -s -X POST localhost:3000/cart/quote -d '{"cartId":"c1","coupon":"FIRST300"}'
# { subtotal: 2400, discountTotal: 960, shipping: 0, total: 1440 }
# applied: festive20 (-480), first300 (-300), freeship (-180)''',
      'lang': 'bash'},
     {'text': 'Add the two fields the engine was missing: a group and a stackable flag per offer.',
      'code': '''UPDATE offers SET group_name='festive', stackable=0 WHERE id='festive20';
UPDATE offers SET group_name='acquisition', stackable=0 WHERE id='first300';
UPDATE offers SET group_name='shipping', stackable=1 WHERE id='freeship';''',
      'lang': 'sql'},
     {'text': 'Make selection explicit and return every rejected offer with a reason, so support can explain the price. Keep the priority numbers spaced by ten, so a new offer can be inserted between two existing ones without renumbering everything and changing the behaviour of live campaigns.',
      'code': '''function select(applicable) {
  const chosen = [], rejected = [];
  for (const o of applicable.sort((a, b) => a.priority - b.priority)) {
    const why = chosen.find(c => !c.stackable || !o.stackable || c.group === o.group);
    if (why) { rejected.push({ id: o.id, reason: `cannot stack with ${why.id}` }); continue; }
    chosen.push(o);
  }
  return { chosen, rejected };
}''',
      'lang': 'js'},
     {'text': 'Replay the same cart and check the discount, then run the combination matrix as a test.',
      'code': '''-- after: festive20 (-480) and freeship (-180); first300 rejected: cannot stack with festive20
-- discount total 660 on 2400, which is 27.5 percent, inside the campaign budget
-- the matrix test asserts every pair of offers: allowed or rejected, never undefined''',
      'lang': 'bash'}],
    'final': 'Exclusivity as data rather than as a hope, with a rejection reason per offer, so the same cart can never be priced two ways.'},
   {'title': 'The last hundred codes sold four hundred times',
    'problem': 'A limited coupon with 100 redemptions is redeemed 412 times in four minutes. The code read the redemption count, compared it to the limit, and wrote the increment, so concurrent requests all saw 99.',
    'steps': [
     {'text': 'Confirm from the redemptions table that the overage is concurrent rather than sequential.',
      'code': '''SELECT COUNT(*) redemptions, MIN(created_at), MAX(created_at)
FROM coupon_redemptions WHERE coupon_id = 7;
-- 412 redemptions inside 3 minutes 41 seconds''',
      'lang': 'sql'},
     {'text': 'Move the limit into the write, so the database decides who gets the last one.',
      'code': '''UPDATE coupons SET redeemed = redeemed + 1
WHERE id = ? AND active = 1 AND redeemed < max_redemptions;
-- 0 rows affected means sold out, and the API returns 409 coupon_exhausted''',
      'lang': 'sql'},
     {'text': 'Add the per-customer unique index, because the same 30 accounts were redeeming repeatedly.',
      'code': '''ALTER TABLE coupon_redemptions ADD UNIQUE KEY uniq_customer (coupon_id, customer_id);
-- duplicate key on the second use, which the API turns into 409 already_used''',
      'lang': 'sql'},
     {'text': 'Re-run the load test: two hundred parallel redemptions against a hundred-use coupon.',
      'code': '''seq 200 | xargs -P50 -I{} curl -s -o /dev/null -w "%{http_code}\\n" -X POST localhost:3000/coupons/7/redeem
# 100 x 200, 100 x 409
SELECT COUNT(*) FROM coupon_redemptions WHERE coupon_id=7;   -- 100''',
      'lang': 'bash'}],
    'final': 'A limit the database enforces under concurrency, a per-customer constraint instead of a check, and a load test that proves both.'},
   {'title': 'The return that refunded too much',
    'problem': 'A customer buys three items for 3,000 with a 600 order discount, then returns one item priced at 1,000. The refund is issued for 1,000, but the customer only paid 800 for it, because the discount was never allocated to the lines.',
    'steps': [
     {'text': 'Show the gap: the order total, the line prices, and the discount that has no home.',
      'code': '''SELECT o.paid_total, SUM(l.price*l.qty) gross, SUM(l.discount_allocated) allocated
FROM orders o JOIN order_lines l ON l.order_id=o.id WHERE o.id=? GROUP BY o.id;
-- paid 2400, gross 3000, allocated 0''',
      'lang': 'sql'},
     {'text': 'Allocate the order discount proportionally at order creation, and store it per line.',
      'code': '''function allocate(lines, amount) {
  const base = sum(lines.map(l => l.price * l.qty));
  let left = amount;
  return lines.map((l, i) => {
    const share = i === lines.length - 1 ? left : Math.floor(amount * (l.price*l.qty) / base);
    left -= share;
    return { ...l, discount_allocated: share };
  });
}''',
      'lang': 'js'},
     {'text': 'Refund the line net of its allocation, not its list price.',
      'code': '''SELECT l.price*l.qty - l.discount_allocated AS refundable FROM order_lines l WHERE l.id=?;
-- 1000 - 200 = 800''',
      'lang': 'sql'},
     {'text': 'Backfill historical orders and check that allocations sum to the order discount for every one.',
      'code': '''SELECT o.id FROM orders o JOIN order_lines l ON l.order_id=o.id
GROUP BY o.id HAVING SUM(l.discount_allocated) <> o.discount_total;   -- expected 0 rows''',
      'lang': 'sql'}],
    'final': 'A discount that lives on the lines it reduced, so a partial return refunds what was actually paid and the invoice adds up.'},
   {'title': 'The campaign that outlived its budget',
    'problem': 'A first-order coupon with a 300 discount and no budget cap runs for a month. A deals forum finds it, and 6,000 new accounts redeem it against 400 delivery addresses. The cost is 18 lakh, and nobody noticed until the month closed.',
    'steps': [
     {'text': 'Quantify the pattern from the redemption log rather than the invoice.',
      'code': '''SELECT address_hash, COUNT(DISTINCT customer_id) accounts, SUM(amount) given
FROM coupon_redemptions WHERE coupon_id=12
GROUP BY address_hash HAVING accounts > 3 ORDER BY given DESC LIMIT 10;''',
      'lang': 'sql'},
     {'text': 'Add a budget to the coupon, enforced in the same conditional update as the redemption count.',
      'code': '''UPDATE coupons SET redeemed = redeemed + 1, given = given + ?
WHERE id=? AND active=1 AND redeemed < max_redemptions AND given + ? <= budget;''',
      'lang': 'sql'},
     {'text': 'Add limits that are harder to farm than an email: one per phone hash and one per address hash.',
      'code': '''SELECT COUNT(*) FROM coupon_redemptions
WHERE coupon_id=? AND (phone_hash=? OR address_hash=?);
-- > 0 means this customer or this household has already used it''',
      'lang': 'sql'},
     {'text': 'Put an alert on the campaign, so a leak is a notification rather than a month-end discovery.',
      'code': '''-- daily: redemptions today against the daily budget, and accounts per address
SELECT SUM(amount) today FROM coupon_redemptions WHERE coupon_id=12 AND created_at > CURDATE();
-- alert above 60 percent of the daily budget by noon''',
      'lang': 'sql'}],
    'final': 'A coupon with a budget as well as a count, limits that survive multiple accounts, and an alert that fires while the money is still there.'}],
  'mistakes': [
   {'title': 'Applying discounts in whatever order the code runs',
    'wrong': '''// each rule mutates the total as it is found, so the result depends on array order''',
    'right': '''one pricing function with a documented order: line, order, shipping, tax''',
    'why': 'Order changes the answer: 20 percent off then 300 off is not the same as 300 off then 20 percent, and the same cart can be priced two ways depending on which rule was loaded first. You find it as a total that changes when nothing in the cart changed, and as support unable to reproduce the price a customer saw. Put the order in one function, store the output with the order, and test the sequence rather than the individual rules.'},
   {'title': 'Checking a coupon limit and then incrementing it',
    'wrong': '''const c = await getCoupon(code); if (c.redeemed < c.max) await increment(code);''',
    'right': '''UPDATE coupons SET redeemed = redeemed + 1 WHERE ... AND redeemed < max_redemptions''',
    'why': 'Between the read and the write, every concurrent request sees the same count, so a hundred-use coupon is redeemed hundreds of times in a sale. You find it as redemptions above the limit within seconds of each other, always during a campaign. Make the condition part of the update and treat zero affected rows as exhausted, and add a unique index for the per-customer rule.'},
   {'title': 'Leaving an order discount at the header',
    'wrong': '''UPDATE orders SET discount_total = 600 WHERE id = ?;''',
    'right': '''allocate the discount across lines and store it per line''',
    'why': 'Returns and refunds work per line, so an unallocated discount means a partial return refunds the list price and gives back money the customer never paid. You find it as refunds that exceed the order value, and as finance asking why the margin on returns is negative. Allocate proportionally with the remainder on the largest line, and check that the allocations sum to the order discount.'},
   {'title': 'Recomputing the price at payment time',
    'wrong': '''// the checkout recalculates with today's rules and charges that''',
    'right': '''a stored quote with an expiry, charged exactly as the customer saw it''',
    'why': 'A campaign that ends between the cart and the payment changes the amount the customer agreed to, and a campaign that starts can do the same in the other direction. You find it as payment amounts that differ from the confirmation email, and as disputes you always lose. Store the quote, show it, charge it, and fail with a clear message if it expired rather than silently repricing.'},
   {'title': 'A first-order coupon with no budget and no household limit',
    'wrong': '''INSERT INTO coupons (code, percent, first_order_only) VALUES ('WELCOME', 100, 1);''',
    'right': '''a budget, a per-phone and per-address limit, and a daily alert''',
    'why': 'A first-order discount is the most farmed offer there is, because creating an account is cheap and the discount is real money. You find it as thousands of redemptions from a handful of addresses after a deals forum post, discovered at month end. Cap the budget in the same statement that redeems, limit by phone and address hash, and alert on the daily spend so a leak is a notification rather than a loss. A deals community will find the code within hours of a public post, so the budget is not a nicety: it is the difference between a bad afternoon and a bad quarter.'}],
  'interview': [
   {'q': 'What are the kinds of discount, and in what order do they apply?',
    'a': 'Line discounts on individual items, order discounts on the subtotal, shipping discounts on the delivery fee, and provider-funded payment discounts that do not change your invoice. The order I use is line, then order on the reduced subtotal, then shipping, then tax on the discounted goods. The order is the contract, so it lives in one function with tests rather than in each endpoint.'},
   {'q': 'How do you stop a coupon being used more than its limit during a sale?',
    'a': 'Make the limit part of the write: UPDATE coupons SET redeemed = redeemed + 1 WHERE redeemed < max_redemptions, and treat zero affected rows as exhausted. Add a unique index on (coupon, customer) for the per-customer rule, and a budget column checked in the same statement. Reading the count and then incrementing it is the race that oversells a hundred-use coupon.'},
   {'q': 'How do you decide what stacks?',
    'a': 'Explicitly, in data: every offer has a group and a stackable flag, and the default is exclusive. The engine returns the chosen offers and a reason for each rejected one, so support can explain a price. Emergent stacking, where no rule forbids a combination, is how a 20 percent offer plus a 300 coupon plus free shipping becomes 40 percent off.'},
   {'q': 'Rules engine or code?',
    'a': 'A small typed rule model evaluated by one function, with parameters as data and new offer shapes as code. A full rules engine lets marketing ship without a deploy, but it also creates rules nobody can explain, and debugging starts from a JSON blob. I would only go further towards a configurable engine when the number of campaigns per week justifies the cost.'},
   {'q': 'Why does the quote need to be stored?',
    'a': 'Because the price the customer saw has to be the price they are charged, and the invoice has to be reproducible. A stored quote with the applied offer ids and amounts does all three: it is what the checkout charges, it is what support reads to explain the price, and it is what the invoice is generated from. Recalculating at payment time means a campaign boundary changes the amount.'},
   {'q': 'How do you allocate an order discount across lines?',
    'a': 'Proportionally to line value, in the smallest currency unit, with the rounding remainder given to the largest line so the parts sum exactly to the discount. It is stored on each line, because returns and refunds are per line and tax is computed on the discounted line value. Without allocation, a partial return refunds the list price and pays out money the customer never spent.'},
   {'q': 'Where does tax go relative to the discount?',
    'a': 'On the discounted value, per line, at the rate for that product and destination, with the rate stored on the invoice line. The invoice is a legal document, so it is generated from the stored facts and never recalculated, and a correction is a credit note. A nightly check that invoice totals equal payment amounts catches the drift before an audit does.'},
   {'q': 'How do you handle a partial refund on a discounted order?',
    'a': 'Refund the line net of its allocated discount, plus the tax on that net amount, and refund any shipping share only under the policy you published. Because the allocation is stored, the calculation is a read rather than a judgement call. The failure mode is refunding list price, which overpays, or refunding a percentage of the order discount guessed by a human, which under or overpays.'},
   {'q': 'What would you monitor on a discount engine?',
    'a': 'Discount as a percentage of gross by campaign and by day, redemption counts against budget, rejections by reason, the rate of quote-expired checkouts, the difference between invoice totals and payments, and accounts per address for first-order offers. Each maps to a failure: a leak, a broken rule, a bad customer experience, or an accounting mismatch.'},
   {'q': 'How would you test a discount engine?',
    'a': 'A combination matrix: every pair and triple of live offers, asserting allowed or rejected and the resulting total, with the expected numbers written by hand. Then property tests for the invariants that must always hold: the total never goes below zero, allocations sum to the discount, the discounted total equals the sum of line nets plus shipping plus tax. And a replay of real carts from the last month against the new rules, diffed against what was charged.'}],
  'practice': [
   {'task': 'Build a pricing function with a documented order of application, then write the combination matrix for three offers and assert every pair and triple.',
    'good': 'One function, a documented order, a matrix with hand-computed expected totals, and a rejection reason per offer. A good answer includes the invariant tests as well as the examples.'},
   {'task': 'Reproduce an over-redemption under concurrency, fix it with a conditional update and a unique index, and prove both with a load test.',
    'good': 'The overage reproduced with numbers, the single-statement fix, the constraint for per-customer limits, and the after numbers from the same load. A good answer says what the API returns when the coupon is exhausted.'},
   {'task': 'Take a discounted order, return one of its lines, and show the refund is correct because the discount was allocated.',
    'good': 'The allocation function, the stored per-line amount, the refund computed from it, and a check that allocations sum to the order discount. A good answer covers the rounding remainder.'}],
  'next': [
   ('Stripe docs, coupons and promotion codes', 'https://docs.stripe.com/billing/coupons'),
   ('Shopify docs, discounts and discount codes', 'https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountCodeNode'),
   ('Martin Fowler, rules engine', 'https://martinfowler.com/bliki/RulesEngine.html'),
   ('GOV.UK, VAT invoice requirements', 'https://www.gov.uk/vat-invoices'),
   ('OWASP, business logic abuse', 'https://owasp.org/www-project-top-ten/'),
   ],
}

VIDEOS = {
 'Discount types and the order they apply': {
  'id': 'jbVevoGN_pM', 'title': 'Build Discount Coupon Engine | System Design', 'channel': 'Coder Army',
  'length': '83:18', 'views': '21K',
  'why': 'A full build of a coupon engine, including the schema and the discount types, which is more than any short explainer offers. It is 83 minutes, so treat it as a workshop: watch the modelling half and skim the rest.'},
 'Coupons: limits, single use and the race': {
  'id': 'cVOG_YYO8Mc', 'title': 'Distributed Locking in Spring Boot with Redis | Coupon Redemption System Demo | Full Stack Project', 'channel': 'Codefarm',
  'length': '23:39', 'views': '510',
  'why': 'Builds coupon redemption and then shows the race, which is the failure this concept is about. Small channel, and the only video I found that demonstrates the concurrent redemption rather than describing it.'},
 'Stacking, exclusivity and priority': {
  'id': 'f0em1EHb8Ec', 'title': 'E-commerce Cart & Coupon Engine System Design + LLD | Redis Cart, Coupon Rules, Stacking, Java Code', 'channel': 'Algoforgeeks',
  'length': '12:12', 'views': '177',
  'why': 'The only video that treats stacking as a first class rule rather than an afterthought, with the cart model alongside it. Very small channel, and the topic is exactly the one this concept covers.'},
 'A rules engine or plain code': {
  'id': 'HEPPZFeZ31w', 'title': 'The Rules Engine Design Pattern with C#', 'channel': 'Spyros Katsios',
  'length': '17:37', 'views': '19K',
  'why': 'Shows the pattern implemented and then argues the trade against plain code, which is the decision this concept asks you to make. The C# is incidental; the trade is the transferable part.'},
 'Pricing the cart on every change': {
  'id': 'DGZIA0YB6os', 'title': 'Coupon System Design HLD | Scalable Discount & Promotion Architecture', 'channel': 'ScalaBrix',
  'length': '9:55', 'views': '812',
  'why': 'A high level design that covers where pricing sits in the request path, which is the part that decides whether a cart can be repriced cheaply. Small channel, and it stays on architecture.'},
 'Allocating a discount across lines': {
  'id': 'xOQYl2af-_k', 'title': 'Design a Coupon & Offer Engine | Flash Sale System Design Interview', 'channel': 'HotShard',
  'length': '72:10', 'views': '846',
  'why': 'A long interview-style walkthrough that reaches the allocation question, which almost no short video does. Small channel and long, so use the chapter list rather than watching it end to end.'},
 'Tax after discount, and the invoice that must match': {
  'id': 'cZfb3kaUeh0', 'title': 'Item Wise Discount under GST in Tally Prime | GST Invoice & Discount Entry', 'channel': 'Career Planet Computer Education',
  'length': '6:10', 'views': '3.4K',
  'why': 'Shows a GST invoice with a line level discount and the tax computed after it, which is the arithmetic this concept needs. It is accounting software rather than engineering, so the schema and the reconciliation query are on this page.'},
 'Abuse: the same code, ten accounts, one address': {
  'id': 'S2XUYfkVdgQ', 'title': 'Coupon Fraud: What is Coupon Fraud? How to Avoid Coupon Fraud.', 'channel': 'The Krazy Coupon Lady',
  'length': '5:23', 'views': '94K',
  'why': 'Names the abuse patterns from the coupon community side, which is where the tactics come from, rather than from the defending side. The most-watched explanation of the behaviour this concept defends against.'},
}

DIAGRAMS = {"concept": {
 'Coupons: limits, single use and the race': {
  'svg': chain([
   {"t": "Customer applies code", "s": "sends the code with the cart", "f": "fails here: the code is applied in the browser and the server never checks it"},
   {"t": "Eligibility check", "s": "window, minimum, category, per customer", "f": "fails here: eligibility is read, then the state changes before the write"},
   {"t": "Counter claim", "s": "one UPDATE that only succeeds under the limit", "f": "fails here: a read-then-write lets every concurrent request see the same count"},
   {"t": "Redemption row", "s": "coupon, customer, order, amount", "f": "fails here: no unique index, so one customer redeems repeatedly"},
   {"t": "Order and invoice", "s": "the amount is stored with the order", "f": "fails here: the discount is recomputed at invoice time with different rules"},
  ]),
  'caption': "One code from tap to invoice, and the two places a limit can be lost.",
  'steps': steps(
   ("Customer applies code", "sends the code with the cart id, and gets a priced quote back", "a code and a cart id", "the code is validated in the browser only, so a hand-written request skips the check entirely"),
   ("Eligibility check", "verifies the window, the minimum spend, the category and whether this customer already used it", "an eligible or ineligible answer with a reason", "eligibility is read, then the redemption is written later, so the answer is stale by the time it matters"),
   ("Counter claim", "increments the counter only while it is under the limit, in one statement", "a claim, or zero rows affected", "a read followed by a write lets a hundred-use coupon be redeemed hundreds of times in a sale"),
   ("Redemption row", "records who used it, on which order, for how much", "the audit row that makes limits enforceable", "without a unique index on coupon and customer, the same account redeems the code every day"),
   ("Order and invoice", "carries the discount amount forward as a stored fact", "the order total and the invoice line", "the invoice recomputes the discount with today's rules and the total no longer matches the payment"),
  ),
 },
 'Allocating a discount across lines': {
  'svg': chain([
   {"t": "Priced lines", "s": "each line has a gross amount", "f": "fails here: the cart has lines but no per-line net, so nothing can absorb the discount"},
   {"t": "Order discount", "s": "one amount for the whole order", "f": "fails here: it stays at the header and never reaches a line"},
   {"t": "Allocation", "s": "proportional shares in paise, remainder to the largest", "f": "fails here: rounding leaves a paise unassigned and totals drift"},
   {"t": "Line net and tax", "s": "tax computed on the discounted line", "f": "fails here: tax is computed on the gross and the invoice overstates it"},
   {"t": "Refund and return", "s": "refund the line net, not the list price", "f": "fails here: a partial return refunds the list price and overpays"},
  ]),
  'caption': "Where an order discount has to land for refunds and tax to be right.",
  'steps': steps(
   ("Priced lines", "holds the gross amount for each line before any order level discount", "line gross values that can be used as weights", "the cart keeps only a total, so there is nothing to allocate against"),
   ("Order discount", "is computed once for the order, from the subtotal and the rules", "one discount amount", "the amount is stored on the order header only, and every downstream calculation has to guess which line it belongs to"),
   ("Allocation", "splits the discount proportionally, in the smallest currency unit, with the remainder on the largest line", "a per-line discount that sums exactly to the order discount", "integer division drops a paise and the sum of the parts no longer equals the whole"),
   ("Line net and tax", "computes tax on the discounted line value at the stored rate", "an invoice line with gross, discount, taxable and tax", "tax is computed on the gross amount, so the invoice overstates the tax and the customer pays more than they should"),
   ("Refund and return", "refunds the line net, which is what the customer actually paid for that item", "a refund that matches the payment", "without allocation the refund uses the list price, and the customer is paid back more than they spent"),
  ),
 },
}, "company": {
 'A festive sale on a discount engine': {
  'svg': chain([
   {"t": "Campaign setup", "s": "offers created with group, budget and limits", "f": "fails here: two offers share a group by accident and both apply"},
   {"t": "Cart pricing", "s": "server recomputes on every change, returns rejections", "f": "fails here: the client caches an old quote and shows a stale price"},
   {"t": "Coupon claim", "s": "conditional update, unique per customer", "f": "fails here: the counter is read then written and the budget is blown"},
   {"t": "Checkout", "s": "charges the stored quote, not a fresh price", "f": "fails here: the campaign ends mid-session and the amount changes"},
   {"t": "Invoice and margin", "s": "stored lines, allocated discounts, daily margin report", "f": "fails here: the invoice is rebuilt from today's rules and no longer matches"},
  ]),
  'caption': "A campaign from setup to margin report, with the five places money leaks.",
  'steps': steps(
   ("Campaign setup", "creates offers with a group, a stackable flag, a budget and a priority", "offer rows the engine can evaluate", "two offers end up in the same group by accident, so the exclusivity rule silently makes one of them dead"),
   ("Cart pricing", "recomputes server side on every change and returns the applied and rejected offers", "a quote with amounts and reasons", "the client caches the quote and shows a price that no longer matches what the server would charge"),
   ("Coupon claim", "claims the counter and the budget in one conditional update, with a per-customer unique index", "a redemption row or a clear rejection", "the counter is read and written separately, so the budget is exceeded within seconds of the sale opening"),
   ("Checkout", "charges the stored quote and refuses an expired one with a message", "a payment for exactly the amount shown", "the amount is recalculated at payment time, the campaign has ended, and the customer is charged more than they agreed"),
   ("Invoice and margin", "generates the invoice from stored lines and allocated discounts, and reports margin daily", "an invoice that matches the payment and a margin number", "the invoice is rebuilt from current rules, the total differs from the payment, and reconciliation fails a month later"),
  ),
 },
}}

COMPANY = [
 {'title': 'A festive sale on a discount engine',
  'context': 'A marketplace runs a ten day festive sale: 4,000 orders an hour at peak, six live offers, and a marketing team that wants to change the rules daily. The engine is a Node service over MySQL, the cart is priced on every change, and finance reconciles discounts against the payment provider every morning. Their incidents are all one of three: a stack nobody priced, a coupon redeemed past its budget, or an invoice that did not match the payment.',
  'flow': [
   {'step': 'Offers are rows with a group, a stackable flag, a priority and a budget, so marketing changes parameters without a deploy.',
    'code': '''CREATE TABLE offers (
  id VARCHAR(32) PRIMARY KEY, kind ENUM('percent','flat','free_shipping') NOT NULL,
  scope ENUM('line','order','shipping') NOT NULL, value DECIMAL(12,2) NOT NULL,
  group_name VARCHAR(32) NOT NULL, stackable TINYINT NOT NULL DEFAULT 0,
  priority INT NOT NULL DEFAULT 100, budget DECIMAL(12,2) NULL, given DECIMAL(12,2) NOT NULL DEFAULT 0,
  starts_at DATETIME NOT NULL, ends_at DATETIME NOT NULL, active TINYINT NOT NULL DEFAULT 1
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'step': 'The cart is priced by one function on every change, and the quote is stored with the offers that produced it.',
    'code': '''const priced = pricing.price(cart, await offers.live(now()));
await quotes.save({ cartId, ...priced, offers: priced.applied, expiresAt: addMinutes(now(), 30) });
res.json(priced);   // includes rejected: [{id, reason}]''',
    'lang': 'js'},
   {'step': 'A coupon claim is one conditional statement, so the budget cannot be exceeded by concurrency.',
    'code': '''UPDATE coupons SET redeemed = redeemed + 1, given = given + ?
WHERE code = ? AND active = 1 AND redeemed < max_redemptions AND given + ? <= budget;
-- 0 rows: exhausted, expired, or over budget, each with its own message''',
    'lang': 'sql'},
   {'step': 'Checkout charges the stored quote and refuses an expired one rather than repricing silently.',
    'code': '''if (quote.expiresAt < now()) return problem(res, 409, "quote_expired", "Prices changed, please review");
await payments.authorise({ amount: quote.total, currency: "INR", orderId });''',
    'lang': 'js'},
   {'step': 'Finance gets a daily number per campaign: gross, discount, margin, and the redemptions that were rejected and why.',
    'code': '''SELECT o.campaign_id, SUM(q.subtotal) gross, SUM(q.discount_total) discount,
       ROUND(100 * SUM(q.discount_total) / SUM(q.subtotal), 1) AS pct
FROM quotes q JOIN orders o ON o.quote_id = q.id
WHERE o.created_at > CURDATE() - INTERVAL 1 DAY GROUP BY o.campaign_id;''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Average discount jumped from 18 to 41 percent on day one of the sale',
    'why': 'Three offers were live with no exclusivity: a 20 percent order offer, a 300 first-order coupon and free shipping. Each was individually priced; the combination was never modelled, and the engine applied everything it could find.',
    'fix': 'Groups and a stackable flag per offer, exclusivity enforced in one selection function, and every rejected offer returned with a reason. The same cart now prices one way, and the campaign total is inside its budget.'},
   {'what': 'A 500-use coupon redeemed 1,900 times in the first hour',
    'why': 'The redemption counter was read, compared, then incremented in a separate statement, so concurrent requests all saw the same count. The sale was the first time the endpoint saw hundreds of requests a second.',
    'fix': 'The limit moved into the UPDATE, zero rows means exhausted, and a unique index on coupon and customer stopped the thirty accounts that were redeeming it repeatedly. A load test with 200 parallel redemptions now runs before every campaign.'},
   {'what': 'Invoices that did not match payments for 60 orders, found in the morning reconciliation',
    'why': 'The invoice was generated at night from current offer rules, and one offer had ended at midnight, so the discount was smaller than the one charged. Nothing compared the invoice total to the payment amount.',
    'fix': 'Invoices are generated from the stored quote and its allocated line discounts, never recalculated, and a nightly query fails loudly when an invoice total differs from its payment. Corrections are credit notes, which is what the tax rules require anyway.'}],
  'question': 'If your discount spend doubled overnight, which report would tell you before your customers did?'},
 {'title': 'A loyalty programme that discounts silently',
  'context': 'A grocery chain runs a loyalty programme: points earned on every order, redeemable as a discount on a later one, plus member-only prices on a few hundred SKUs. Volume is 30,000 orders a day across app and stores, points expire after a year, and the finance team treats unredeemed points as a liability. The engine here is not a coupon: it is a balance that has to be spent exactly once, with an audit trail.',
  'flow': [
   {'step': 'Points are a ledger, not a column: earn and burn are rows, and the balance is a sum.',
    'code': '''CREATE TABLE points_ledger (
  id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY, customer_id BIGINT UNSIGNED NOT NULL,
  order_id BIGINT UNSIGNED NULL, points INT NOT NULL,   -- positive earn, negative burn
  reason ENUM('earn','burn','expire','refund_reversal','adjust') NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  KEY idx_customer (customer_id, created_at)
) ENGINE=InnoDB;''',
    'lang': 'sql'},
   {'step': 'A burn is claimed with a conditional insert, so a balance cannot be spent twice.',
    'code': '''INSERT INTO points_ledger (customer_id, order_id, points, reason)
SELECT ?, ?, -?, 'burn'
WHERE (SELECT COALESCE(SUM(points),0) FROM points_ledger WHERE customer_id = ?) >= ?;
-- 0 rows: insufficient balance, and the checkout says so before payment''',
    'lang': 'sql'},
   {'step': 'Member prices are an offer with a scope, evaluated by the same engine, so the receipt and the invoice agree.',
    'code': '''{ id: "member_price", scope: "line", kind: "percent", value: 10,
  requires: "loyalty_member", group_name: "loyalty", stackable: 0, priority: 5 }''',
    'lang': 'js'},
   {'step': 'Expiry runs as a ledger entry, so the liability decreases with a reason rather than by editing balances.',
    'code': '''INSERT INTO points_ledger (customer_id, points, reason)
SELECT customer_id, -SUM(points), 'expire' FROM points_ledger
WHERE created_at < NOW() - INTERVAL 1 YEAR GROUP BY customer_id HAVING SUM(points) > 0;''',
    'lang': 'sql'}],
  'failures': [
   {'what': 'Members redeeming the same points twice in one checkout',
    'why': 'The burn was a read of the balance followed by an insert, and the checkout retried on a timeout, so two burns were written for one order. There was no link between the burn and the order.',
    'fix': 'The burn is a conditional insert keyed to the order id, so a retry hits the same order and the balance check happens in the same statement. A unique index on (order_id, reason) makes a second burn for one order impossible.'},
   {'what': 'The points liability on the balance sheet was 30 percent higher than the ledger',
    'why': 'Expiry was implemented as a scheduled UPDATE that set a balance column to zero, and the job failed silently for two months. The finance report read the column, not the ledger.',
    'fix': 'Expiry is a ledger entry with a reason, the balance is always a sum, and the finance report reads the same sum. An alert fires if the expiry job has not written entries in 26 hours.'},
   {'what': 'A member price and a coupon both applied to the same line, and the item sold below cost',
    'why': 'Member prices were applied in a different code path from coupons, so the exclusivity rules in the offer engine never saw them. Two engines priced the same line.',
    'fix': 'Member prices became offers in the same engine, with their own group, so exclusivity applies. The rule that a line is priced by exactly one engine is now enforced by a test that fails if two discount sources touch the same line.'}],
  'question': 'Is a loyalty balance money? If it is, what has to be true about the code that spends it?'}]

PROJECTS = [
 {'title': 'A discount engine with a combination matrix',
  'brief': 'Build a pricing function with four offer types, exclusivity groups and a stored quote. Then write the combination matrix: every pair and triple of live offers, with hand-computed expected totals, and the invariants that must always hold.',
  'time': '6 hours',
  'stack': 'Node 22, MySQL, Vitest, a seeded catalogue',
  'steps': [
   {'text': 'Write the pricing function first, with the order of application as a comment and a test per step.',
    'code': '''price(cart, offers) =>
  lineOffers -> subtotal -> orderOffers -> shipping -> shippingOffers -> tax -> total''',
    'lang': 'bash'},
   {'text': 'Model offers as data with group, stackable and priority, and return rejections with reasons.',
    'code': '''function select(applicable) {
  const chosen = [], rejected = [];
  for (const o of applicable.sort((a, b) => a.priority - b.priority)) {
    const why = chosen.find(c => !c.stackable || !o.stackable || c.group === o.group);
    if (why) rejected.push({ id: o.id, reason: `cannot stack with ${why.id}` });
    else chosen.push(o);
  }
  return { chosen, rejected };
}''',
    'lang': 'js'},
   {'text': 'Write the matrix test: every pair and triple, expected total typed by hand, and a failure message that prints the combination.',
    'code': '''for (const combo of pairsAndTriples(offers)) {
  const priced = price(cart, combo);
  expect(priced.total, `combo ${combo.map(o => o.id).join("+")}`).toBe(expected[combo]);
}''',
    'lang': 'js'},
   {'text': 'Add the invariants, which catch the cases the matrix misses.',
    'code': '''expect(priced.total).toBeGreaterThanOrEqual(0);
expect(sum(priced.lines.map(l => l.allocated))).toBe(priced.orderDiscount);
expect(priced.total).toBe(priced.subtotal - priced.orderDiscount + priced.shipping - priced.shippingDiscount + priced.tax);''',
    'lang': 'js'}],
  'done': ['A pricing function whose order of application is documented and tested',
           'Offers as data with exclusivity groups and priorities',
           'A combination matrix with hand-computed totals for every pair and triple',
           'Three invariants that hold for every generated cart']},
 {'title': 'A coupon that survives a sale',
  'brief': 'Build coupon redemption that holds under concurrency: a conditional counter, a per-customer unique index, a budget, and a load test with 500 parallel requests. Then add the abuse query and watch it find a farm you plant.',
  'time': '4 hours',
  'stack': 'MySQL, Node, a load script, seeded accounts',
  'steps': [
   {'text': 'Write the claim as one statement and return a distinct reason for each failure.',
    'code': '''UPDATE coupons SET redeemed = redeemed + 1, given = given + ?
WHERE code = ? AND active = 1 AND NOW() BETWEEN starts_at AND ends_at
  AND redeemed < max_redemptions AND (budget IS NULL OR given + ? <= budget);''',
    'lang': 'sql'},
   {'text': 'Add the per-customer and per-order constraints, and translate duplicate keys into clear errors.',
    'code': '''ALTER TABLE coupon_redemptions ADD UNIQUE KEY uniq_customer (coupon_id, customer_id);
ALTER TABLE coupon_redemptions ADD UNIQUE KEY uniq_order (coupon_id, order_id);''',
    'lang': 'sql'},
   {'text': 'Load test it: 500 parallel redemptions against a 100-use coupon.',
    'code': '''seq 500 | xargs -P100 -I{} curl -s -o /dev/null -w "%{http_code}\\n" -X POST localhost:3000/redeem -d '{"coupon":"SALE"}'
# 100 x 200, 400 x 409
SELECT redeemed FROM coupons WHERE code='SALE';   -- 100''',
    'lang': 'bash'},
   {'text': 'Plant a farm, then run the abuse query and confirm it finds it.',
    'code': '''SELECT address_hash, COUNT(DISTINCT customer_id) accounts, SUM(amount) given
FROM coupon_redemptions WHERE coupon_id=12 GROUP BY address_hash HAVING accounts > 3;''',
    'lang': 'sql'}],
  'done': ['One redemption per use, proven under 500 parallel requests',
           'A budget that stops the campaign at its cap, not after it',
           'Clear errors for exhausted, expired, already used and over budget',
           'An abuse query that finds a planted farm of ten accounts on one address']},
 {'title': 'A refund that respects the discount',
  'brief': 'Take a discounted order with three lines, allocate the order discount across them, and refund one line. Show the refund equals what the customer paid for that item, then do the same for a partial return and a full return.',
  'time': '3 hours',
  'stack': 'MySQL, Node, a small refund fake',
  'steps': [
   {'text': 'Allocate the order discount proportionally, with the remainder on the largest line.',
    'code': '''function allocate(lines, amount) {
  const base = sum(lines.map(l => l.price * l.qty));
  let left = amount;
  return lines.map((l, i) => {
    const share = i === lines.length - 1 ? left : Math.floor(amount * (l.price*l.qty) / base);
    left -= share;
    return { ...l, discount_allocated: share };
  });
}''',
    'lang': 'js'},
   {'text': 'Store it per line and compute the refund from the net, with the tax on the net.',
    'code': '''SELECT price*qty - discount_allocated AS net,
       ROUND((price*qty - discount_allocated) * tax_rate / 100) AS tax
FROM order_lines WHERE id = ?;''',
    'lang': 'sql'},
   {'text': 'Prove the three cases: one line, two lines, all lines. The refunds must sum to the payment.',
    'code': '''-- line 1: 800 net, line 2: 900 net, line 3: 700 net, paid 2400
-- refund line 1 -> 800, then lines 2 and 3 -> 1600, total 2400''',
    'lang': 'bash'},
   {'text': 'Add the nightly invariant: allocations sum to the order discount, refunds never exceed the payment.',
    'code': '''SELECT o.id FROM orders o JOIN order_lines l ON l.order_id=o.id
GROUP BY o.id HAVING SUM(l.discount_allocated) <> o.discount_total;   -- 0 rows''',
    'lang': 'sql'}],
  'done': ['A per-line allocation that sums exactly to the order discount',
           'Refunds computed from the net, with tax on the net',
           'Three refund cases that add up to the original payment',
           'A nightly check for both invariants']}]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "system design", "system design", "practical",
 "practical", "practical", "debugging", "debugging", "practical"]
