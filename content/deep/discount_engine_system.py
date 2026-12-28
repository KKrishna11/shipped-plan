# -*- coding: utf-8 -*-
"""Deep page: Discount engine."""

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
     {
      'name': 'Discount types and the order they apply',
      'body': 'There are four kinds of discount and they are not interchangeable. A line discount reduces one item (20 percent off this shirt). An order discount reduces the subtotal (300 off above 2,000). A shipping discount reduces the delivery fee, which is not the same money as the goods and must not be netted into the item value. A payment discount is funded by the payment provider, like a card offer, and must not change your invoice value at all, only the amount collected. The order of application has to be fixed and documented: line discounts first, then order discounts on the reduced subtotal, then shipping, then tax on whatever is left. Change that order and the same cart costs a different amount, which is why it lives in one function with tests rather than in each endpoint. Write the order down next to the function, and put a test on the sequence rather than on each rule in isolation.',
      'code': '''// one function owns the order. every endpoint calls this, nothing re-implements it.
const round = (n) => Math.round(n * 100) / 100;

function priceCart(cart, offers) {
  // 1. line discounts, applied to each line's own value
  const lines = cart.lines.map((line) => {
    const gross = round(line.unitPrice * line.quantity);
    const lineDiscount = round(
      offers
        .filter((o) => o.scope === "line" && o.matches(line))
        .reduce((sum, o) => sum + o.amountFor(line), 0)
    );
    return { ...line, gross, lineDiscount, net: round(gross - lineDiscount) };
  });

  const subtotal = round(lines.reduce((s, l) => s + l.gross, 0));
  const lineTotal = round(lines.reduce((s, l) => s + l.net, 0));

  // 2. order discounts on the reduced subtotal, never on the gross
  const orderDiscount = round(
    offers
      .filter((o) => o.scope === "order" && o.matches({ lines, subtotal: lineTotal }))
      .reduce((sum, o) => sum + o.amountFor({ lines, subtotal: lineTotal }), 0)
  );
  const discountedGoods = round(lineTotal - orderDiscount);

  // 3. shipping is discounted separately, because it is not goods
  const shipping = round(cart.shipping);
  const shippingDiscount = round(
    offers
      .filter((o) => o.scope === "shipping" && o.matches({ lines, subtotal: lineTotal }))
      .reduce((sum, o) => sum + o.amountFor({ shipping }), 0)
  );
  const shippingDue = Math.max(0, round(shipping - shippingDiscount));

  return {
    lines,
    subtotal,
    lineTotal,
    orderDiscount,
    discountedGoods,
    shipping: shippingDue,
    // 4. tax is computed later, on discountedGoods plus shippingDue
    taxableBase: round(discountedGoods + shippingDue),
  };
}

// a payment-provider offer never touches the invoice, only the amount collected
// { invoiceTotal: 1180, providerDiscount: 100, amountCollected: 1080 }

// the test that matters is the sequence, not the individual rules:
//   cart 3 x 400, line offer 10% on line 1, order offer 300 over 2000
//   -> lineTotal 1080, orderDiscount 0 (subtotal test uses 1080, not 1200)
// that assertion is the one that fails when someone reorders the steps.''',
      'lang': 'js',
     },
     {
      'name': 'Coupons: limits, single use and the race',
      'body': 'A coupon is a row with a code, a rule, and counters: total redemptions, per customer redemptions, a start and an end, and often a budget. The dangerous part is the counter, because checking a count and then incrementing it is a race, and a sale is exactly when a thousand people redeem the last hundred codes at once. Make the check part of the write: a conditional UPDATE that only succeeds while redemptions remain, or a unique index on (coupon, customer) for the per-customer rule, or a short lived lock in Redis keyed by the code. Then store the redemption as its own row with the order id, so a retry can see that this order already used the coupon rather than burning a second use. A counter you increment after the fact is a counter that will be wrong on the day it matters, and the reconciliation afterwards is a refund conversation with the customers who got there first.',
      'code': '''-- the counter is checked inside the write, so two concurrent redemptions
-- cannot both see 99 of 100
with claimed as (
  update coupon
     set redemptions = redemptions + 1
   where code = 'FESTIVE300'
     and now() between valid_from and valid_to
     and (max_redemptions is null or redemptions < max_redemptions)
     and (budget_cents is null or spent_cents + 30000 <= budget_cents)
  returning id, budget_cents
)
insert into coupon_redemption (coupon_id, order_id, customer_id, amount_cents)
select id, 'ord_8812', 'cus_42', 30000 from claimed
on conflict (coupon_id, order_id) do nothing        -- a retry is not a second use
returning id;

-- zero rows means: expired, exhausted, over budget, or already redeemed by this
-- order. the caller cannot tell which from this statement alone, so read the
-- coupon row and the redemption row to say why the code did not apply.

-- the per-customer rule belongs in an index, not in application code
create unique index coupon_once_per_customer
    on coupon_redemption (coupon_id, customer_id)
 where voided_at is null;

-- and the counter has to be repairable: a nightly reconciliation from the
-- redemption rows is what keeps it honest after a crash or a manual refund
update coupon c
   set redemptions = (select count(*) from coupon_redemption r
                       where r.coupon_id = c.id and r.voided_at is null);''',
      'lang': 'sql',
     },
     {
      'name': 'Stacking, exclusivity and priority',
      'body': "Two questions decide every combination: may these two offers apply together, and in what order. Model both explicitly. Exclusivity groups say that a coupon from the festive group cannot be combined with a clearance item offer, and the check is a set intersection rather than a pile of pairwise rules. Priority says which applies first when both could, and whether a later offer applies to the amount left after the earlier one or to the original subtotal; that second choice changes the total, so it belongs in the offer definition rather than in the evaluator's mood. The default that causes the least damage is that offers are exclusive unless someone has deliberately marked them stackable, because the alternative is a customer discovering a combination marketing never priced. The failure mode is emergent stacking: no rule says these cannot combine, so they do, and the discount is larger than any single campaign budget. The audit is a query over the offer table for pairs that share no group, which is the list of combinations nobody priced.",
      'code': '''// exclusivity as groups, priority as an explicit number, and a resolution
// step that is the only place combinations are decided
function selectOffers(candidates) {
  const chosen = [];
  const groupsUsed = new Set();

  // priority desc, then the cheaper offer first: a deterministic order is what
  // makes the total reproducible
  const sorted = [...candidates].sort(
    (a, b) => b.priority - a.priority || a.amount - b.amount
  );

  for (const offer of sorted) {
    const groups = offer.exclusiveGroups ?? [];

    // exclusive by default: an offer with no group may not stack at all
    if (groups.length === 0 && chosen.length > 0) continue;

    // one offer per exclusivity group
    if (groups.some((g) => groupsUsed.has(g))) continue;

    chosen.push(offer);
    groups.forEach((g) => groupsUsed.add(g));
  }

  return chosen;
}

// the two offer shapes, and the difference they make:
const percentOfRemaining = {
  id: "FESTIVE10",
  priority: 10,
  exclusiveGroups: ["festive"],
  amount: 100,
  apply: (base) => Math.round(base * 0.10 * 100) / 100,   // 10% of what is left
};

const fixedFromOriginal = {
  id: "WELCOME300",
  priority: 5,
  exclusiveGroups: ["acquisition"],
  amount: 300,
  apply: () => 300,                                        // 300, whatever came before
};

// cart 2000 with both eligible: FESTIVE10 takes 200 (10% of what is left),
// WELCOME300 takes 300 (a flat amount), so the customer pays 1500. Had
// WELCOME300 been 15% of the remainder, the order would change the answer
// (15% of 1800 is not 15% of 2000), which is why priority is stored on the
// offer rather than implied by the order the rules happen to be listed in.

// the audit: pairs that can combine because they share no group
// select a.code, b.code from offer a join offer b on a.id < b.id
//  where not exists (select 1 from unnest(a.exclusive_groups) g
//                     where g = any(b.exclusive_groups));''',
      'lang': 'js',
     },
     {
      'name': 'A rules engine or plain code',
      'body': 'There is a real choice here. A rules engine represents offers as data, so marketing can create one without a deploy, at the cost of a language nobody fully owns and a debugging session that starts with a JSON blob. Plain code is faster to write, easier to test and much easier to read, at the cost of a deploy per campaign. The honest middle is a small typed rule model (what it applies to, the condition, the benefit, the limits) evaluated by one function, with new campaign shapes added as code but the parameters as data. That gives marketing the numbers and the dates without giving them a language, and it keeps the evaluator small enough to test exhaustively. The failure mode of a full rules engine is the rule that nobody can explain and nobody dares delete, and it will outlive the person who wrote it. The test of whether you need an engine is whether campaign shapes vary more than their parameters; if they only vary in threshold, percent and dates, you need a table, not an engine.',
      'code': '''// the middle: parameters are data, the evaluator is one small function,
// and the shape of a rule is a closed set of types
const RULES = [
  {
    id: "FESTIVE10",
    kind: "percent_off_line",
    category: "apparel",          // what it applies to
    minLineValue: 500,            // the condition
    percent: 10,                  // the benefit
    maxDiscount: 400,             // the limits
    validFrom: "2026-01-01T00:00:00+05:30",
    validTo: "2026-01-31T23:59:59+05:30",
  },
  {
    id: "WELCOME300",
    kind: "fixed_off_order",
    minSubtotal: 2000,
    amount: 300,
    oncePerCustomer: true,
    validFrom: "2026-01-01T00:00:00+05:30",
    validTo: "2026-12-31T23:59:59+05:30",
  },
];

// one evaluator, one switch: a new campaign shape is a new case, reviewed as code
function discountFor(rule, line, now) {
  const from = Date.parse(rule.validFrom);
  const to = Date.parse(rule.validTo);
  if (now < from || now > to) return 0;

  switch (rule.kind) {
    case "percent_off_line": {
      if (line.category !== rule.category) return 0;
      const gross = line.unitPrice * line.quantity;
      if (gross < rule.minLineValue) return 0;
      const raw = (gross * rule.percent) / 100;
      return Math.round(Math.min(raw, rule.maxDiscount) * 100) / 100;
    }
    case "fixed_off_order": {
      if (line.subtotal < rule.minSubtotal) return 0;
      return rule.amount;
    }
    default:
      throw new Error(`unknown rule kind: ${rule.kind}`);
  }
}

// the property worth keeping: adding a campaign changes a row, and a new kind
// of campaign changes one case and its test. nobody edits a JSON blob to find
// out why a cart cost what it did.''',
      'lang': 'js',
     },
     {
      'name': 'Pricing the cart on every change',
      'body': "The cart is repriced on every change: add an item, remove one, change the address, pick a shipping option, apply a code. Each of those can change which offers are valid, so the price shown must be recomputed server side every time rather than patched. That means the quote has a version and an expiry, and the checkout charges the quote the customer saw, not a fresh calculation at payment time, because a campaign ending between the cart and the payment is a customer who agreed to one number and was charged another. Store the quote with the offer ids and amounts, so support can answer why it cost that much, and so the invoice can be rebuilt from facts rather than recalculated with today's rules. A quote also gives you a place to record which offers were rejected, which answers the question support asks most often: why did my code not work. The expiry is not decoration: a quote that never expires is a price the customer can hold for a month while the campaign ends.",
      'code': '''-- the quote is a row, and the checkout charges it rather than repricing
create table quote (
  id            text primary key,
  cart_hash     text        not null,      -- what it was priced for
  currency      text        not null,
  subtotal_cents bigint     not null,
  discount_cents bigint     not null,
  shipping_cents bigint     not null,
  tax_cents     bigint      not null,
  total_cents   bigint      not null,
  offers        jsonb       not null,      -- [{id, amount_cents, scope}]
  rejected      jsonb       not null,      -- [{code, reason}] for support
  version       int         not null default 1,
  expires_at    timestamptz not null,
  created_at    timestamptz not null default now()
);

-- repricing writes a new version rather than editing the old one, so the quote
-- a customer is looking at stays reproducible
insert into quote (id, cart_hash, currency, subtotal_cents, discount_cents,
                   shipping_cents, tax_cents, total_cents, offers, rejected,
                   version, expires_at)
values ('q_7f21', 'sha256:ab12', 'INR', 240000, 50000, 0, 34200, 224200,
        '[{"id":"FESTIVE10","amount_cents":24000,"scope":"line"},
          {"id":"WELCOME300","amount_cents":30000,"scope":"order"}]',
        '[{"code":"BULK5","reason":"min_quantity_not_met"}]',
        1, now() + interval '30 minutes')
returning id, total_cents, expires_at;

-- checkout: take the stored total, and refuse an expired quote instead of
-- silently repricing it
update quote
   set consumed_at = now()
 where id = 'q_7f21'
   and consumed_at is null
   and expires_at > now()
returning total_cents, offers, rejected;

-- zero rows means expired or already used: send the customer back to the cart
-- for a fresh quote rather than charging a number they never saw.''',
      'lang': 'sql',
     },
     {
      'name': 'Allocating a discount across lines',
      'body': 'An order discount has to land somewhere, because returns and refunds work per line and an invoice needs a discount per item. If a 300 order discount sits only at the header, then returning one of three items becomes an argument about how much of the 300 belongs to it. Allocate proportionally to line value, with the rounding remainder distributed by the largest-remainder rule (ties going to the largest line), and store the allocated amount on each line. That allocation is what makes a partial refund correct, and it is what the tax calculation needs, since tax is computed on the discounted line value. The failure mode is an order discount with no allocation, so a partial return either refunds too much or too little, and finance has to fix it by hand. The other requirement is that the allocations sum exactly to the discount: a cent of drift is a reconciliation break that someone will spend a day on, and it is why the remainder goes to one line rather than being left out.',
      'code': '''// proportional allocation with the remainder on the largest line, so the
// allocations sum to the discount exactly
function allocate(totalDiscount, lines) {
  // work in cents so the arithmetic is integers, and keep one unit throughout
  const discountCents = Math.round(totalDiscount * 100);
  const grossCents = lines.map((l) => Math.round(l.unitPrice * l.quantity * 100));
  const subtotalCents = grossCents.reduce((a, b) => a + b, 0);
  if (subtotalCents === 0) return lines.map(() => 0);

  const raw = grossCents.map((g) => (g / subtotalCents) * discountCents);
  const floored = raw.map(Math.floor);
  let remainder = discountCents - floored.reduce((a, b) => a + b, 0);

  // the remainder goes to the lines with the largest fractional part, which is
  // the standard largest-remainder method: deterministic and fair
  const order = raw
    .map((r, i) => ({ i, frac: r - Math.floor(r) }))
    .sort((a, b) => b.frac - a.frac || grossCents[b.i] - grossCents[a.i]);

  const allocated = [...floored];
  for (let k = 0; k < order.length && remainder > 0; k++, remainder--) {
    allocated[order[k].i] += 1;
  }

  return allocated.map((c) => c / 100);
}

// three lines of 400, 400 and 200, order discount 300
const lines = [
  { unitPrice: 400, quantity: 1 },
  { unitPrice: 400, quantity: 1 },
  { unitPrice: 200, quantity: 1 },
];
const alloc = allocate(300, lines);        // [120, 120, 60]
const allocatedCents = alloc.reduce((a, b) => a + Math.round(b * 100), 0);
if (allocatedCents !== Math.round(300 * 100)) {
  throw new Error(`allocation sums to ${allocatedCents}, not the discount`);
}

// a partial return now has a number: return line 2, refund 400 - 120 = 280,
// and the tax on that line is recomputed from the net value, not the list price.''',
      'lang': 'js',
     },
     {
      'name': 'Tax after discount, and the invoice that must match',
      'body': 'Tax is computed on the discounted value, per line, at the rate for that product and destination, and the invoice has to show the discount and the tax consistently with what was charged. That sounds bureaucratic until the first audit or the first customer who asks for a GST invoice and finds the numbers do not add up. The invoice is a legal document in most countries, which means it is immutable: once issued, a correction is a credit note, not an edit. So the invoice is generated from the stored order lines and their allocated discounts, never recalculated, and the tax rate applied is stored with it. The failure mode is recomputing tax at invoice time with a rate that changed, so the invoice total differs from the payment and reconciliation breaks. Two habits prevent it: store the rate and the taxable base on each invoice line, and make the invoice number a sequence that cannot be reused, because a reissued invoice with the same number is a problem in every jurisdiction.',
      'code': '''-- the invoice is built from stored facts, and the rate is stored with it
create table invoice_line (
  invoice_id     text    not null references invoice (id),
  line_no        int     not null,
  description    text    not null,
  gross_cents    bigint  not null,
  discount_cents bigint  not null,      -- the allocated share, from the quote
  net_cents      bigint  not null,      -- gross - discount
  tax_rate_bp    int     not null,      -- basis points, as charged that day
  tax_cents      bigint  not null,
  primary key (invoice_id, line_no)
);

insert into invoice_line (invoice_id, line_no, description, gross_cents,
                          discount_cents, net_cents, tax_rate_bp, tax_cents)
select 'inv_2026_0042',
       l.line_no,
       l.description,
       l.gross_cents,
       l.discount_cents,
       l.gross_cents - l.discount_cents,
       l.tax_rate_bp,
       round((l.gross_cents - l.discount_cents) * l.tax_rate_bp / 10000.0)
from order_line l
where l.order_id = 'ord_8812';

-- the invariant that must hold on every invoice, checked rather than assumed
select i.id,
       i.total_cents,
       sum(il.net_cents + il.tax_cents) as line_total_cents
from invoice i
join invoice_line il on il.invoice_id = i.id
group by i.id, i.total_cents
having i.total_cents <> sum(il.net_cents + il.tax_cents);

-- a correction is a credit note, never an update
insert into credit_note (id, invoice_id, reason, amount_cents)
values ('cn_0007', 'inv_2026_0042', 'price adjustment after issue', 28000);''',
      'lang': 'sql',
     },
     {
      'name': 'Abuse: the same code, ten accounts, one address',
      'body': 'Every public coupon gets abused, and the abuse is not sophisticated: the same person with ten accounts, the same delivery address, a disposable email domain, or a code scraped from a newsletter and posted on a deals forum. The defences are boring and effective: limit per customer by something harder to create than an email (phone, payment instrument, address), require a minimum order value that makes the discount unprofitable to farm, cap the total budget so a leak is bounded, and log every redemption with the device and address so a pattern is visible. The failure mode is a first-order coupon with no cap, discovered by a deals community, redeemed thousands of times against the same address, and by then the money is gone. Budgets bound the damage, but the pattern query is what turns a leak into a fixed rule, because it names the accounts and the addresses that did it. Keep the identifiers long enough to run that query after the fact, which is a retention decision made before the campaign rather than after.',
      'code': '''-- the pattern query that turns a leak into a rule: accounts sharing an
-- address, a device or a payment instrument on one coupon
select r.coupon_id,
       count(distinct r.customer_id)   as customers,
       count(*)                        as redemptions,
       sum(r.amount_cents) / 100.0     as discount_given,
       a.postal_code,
       a.line1_normalised,
       min(r.created_at)               as first_seen,
       max(r.created_at)               as last_seen
from coupon_redemption r
join customer c        on c.id = r.customer_id
join customer_address a on a.customer_id = c.id and a.kind = 'shipping'
where r.created_at >= now() - interval '14 days'
  and r.voided_at is null
group by r.coupon_id, a.postal_code, a.line1_normalised
having count(distinct r.customer_id) >= 3
order by discount_given desc
limit 50;

-- and the same shape by payment instrument, which is harder to recreate than
-- an email address
select r.coupon_id, p.fingerprint, count(distinct r.customer_id) as customers,
       sum(r.amount_cents) / 100.0 as discount_given
from coupon_redemption r
join payment_instrument p on p.customer_id = r.customer_id
where r.created_at >= now() - interval '14 days'
group by r.coupon_id, p.fingerprint
having count(distinct r.customer_id) >= 3
order by discount_given desc;

-- the rule that comes out of it is a cap per address or per instrument, which
-- belongs in the coupon row as data rather than in a person's memory''',
      'lang': 'sql',
     },
     {
      'name': 'Idempotency of discount application',
      'body': 'A discount is money, and money must not be applied twice. Every path that can retry will retry: the customer double-clicks pay, the payment provider sends the same webhook again, the job that finalises the order restarts. So the application of a discount has to be idempotent, which means the second attempt is recognised as the same attempt and changes nothing. The mechanism is an idempotency key owned by the caller, usually the order id, written with a unique constraint in the same transaction as the redemption; the second insert conflicts and the code reads the existing row instead of writing a new one. The subtlety is that the key has to cover the whole effect, not just the coupon: a percentage offer that decrements a campaign budget needs the budget movement keyed the same way, or a retry gives the discount twice and decrements once, or the reverse. And the quote, the redemption and the order status change belong to one transaction, so a crash leaves either all of it or none of it.',
      'code': '''-- the redemption row IS the idempotency record: one order, one application
begin;

-- 1. claim the coupon for this order, once
insert into coupon_redemption (coupon_id, order_id, customer_id, amount_cents,
                               idempotency_key)
values ('cp_42', 'ord_8812', 'cus_7', 30000, 'order:ord_8812:cp_42')
on conflict (idempotency_key) do nothing;

-- 2. the budget moves only if the redemption was actually new
update campaign
   set spent_cents = spent_cents + 30000
 where id = 'camp_festive'
   and exists (select 1 from coupon_redemption
                where idempotency_key = 'order:ord_8812:cp_42'
                  and created_at >= now() - interval '5 seconds');

-- 3. the order records which quote it is paying, once
update orders
   set status = 'paid', quote_id = 'q_7f21'
 where id = 'ord_8812'
   and status = 'pending'
returning id, total_cents, quote_id;

commit;

-- a retry of the whole block: the insert conflicts, the budget update matches
-- nothing (the redemption is older than 5 seconds), and the order update
-- returns zero rows because the status is no longer pending. nothing doubled.
--
-- the trap: keying only the redemption. the budget decrement then runs on every
-- retry, so the campaign exhausts early and later customers see a dead code.''',
      'lang': 'sql',
     },
     {
      'name': 'Performance and caching on every change',
      'body': 'Repricing on every change is correct and expensive: a cart with thirty lines against two hundred live offers is a lot of evaluation per keystroke, and the offer set is the same for every customer in a campaign. The answer is to cache the input, not the output. Cache the compiled offer set per campaign version, invalidated by a version number that changes when marketing edits a campaign, and cache the quote per cart hash so a page refresh does not reprice. What you must not cache is a price without its inputs: a cached total that survives a code being applied is the bug where the discount shows but the charge is full price. The other rule is that the price shown to a customer is a quote with an expiry, so a cache hit is a quote hit rather than a silent reuse of an old total. Measure the evaluation itself too: the common regression is an offer whose matcher queries the database per line, which turns one repricing into a hundred queries.',
      'code': '''// cache the offer set by version, and the quote by cart hash
const offerCache = new Map();     // campaignVersion -> compiled offers
let currentVersion = null;

async function compiledOffers(loadOffers) {
  const version = await loadOffers.currentVersion();      // cheap, one row
  if (version !== currentVersion) {
    // a campaign edit bumps the version, which is the only invalidation event
    offerCache.set(version, await loadOffers.compileAll());
    currentVersion = version;
    for (const key of offerCache.keys()) {
      if (key !== version) offerCache.delete(key);
    }
  }
  return offerCache.get(version);
}

function cartHash(cart) {
  const material = JSON.stringify({
    lines: cart.lines.map((l) => [l.sku, l.quantity, l.unitPrice]),
    codes: [...cart.codes].sort(),
    shipping: cart.shippingOption,
    region: cart.region,
  });
  return require("node:crypto").createHash("sha256").update(material).digest("hex");
}

// a pure pricer, so the cache has nothing to invalidate inside it
function priceCart(cart, offers) {
  const subtotal = cart.lines.reduce((s, l) => s + l.unitPrice * l.quantity, 0);
  const discount = offers
    .filter((o) => o.matches({ cart, subtotal }))
    .reduce((s, o) => s + o.amountFor({ cart, subtotal }), 0);
  return {
    subtotal,
    discount,
    total: Math.round((subtotal - discount + cart.shipping) * 100) / 100,
  };
}

async function quote(cart, deps) {
  const hash = cartHash(cart);

  // a quote hit is still a quote: it carries its own expiry
  const cached = await deps.quoteStore.get(hash);
  if (cached && cached.expiresAt > Date.now()) return cached;

  const offers = await compiledOffers(deps.offers);
  const priced = priceCart(cart, offers);            // pure, no I/O
  const record = {
    ...priced,
    hash,
    campaignVersion: currentVersion,
    expiresAt: Date.now() + 30 * 60 * 1000,
  };
  await deps.quoteStore.put(hash, record);
  return record;
}

// what must never be cached: a total without the codes that produced it, or a
// total that outlives the campaign. both show a discount the charge will not
// honour, which is a support ticket and a refund.
//
// the regression to watch: an offer matcher that hits the database per line.
// thirty lines and a per-line query is thirty round trips per keystroke.''',
      'lang': 'js',
     },
     {
      'name': 'Time-bounded campaigns and scheduling',
      'body': "Every campaign has a window, and the window is the part most often got wrong. Store it as an absolute instant with a timezone, not a date, because a campaign that ends on 31 January ends at a different moment in Mumbai and in Los Angeles, and the customer in the later timezone will argue about it. Decide which timezone owns the campaign and record it, so a start at midnight is midnight where the offer is marketed. Compare against the database clock, not the application server's, because two servers with a minute of skew make a campaign end twice. The boundary itself needs a rule: is valid_to exclusive, so 23:59:59 is inside and 00:00:00 the next day is outside? Then test it, because off-by-one-second is the classic incident. And a scheduled campaign needs to be visible before it starts, so the cart can say that a code is not valid yet rather than that it is invalid, which is a support ticket either way but a shorter one.",
      'code': '''-- the window is an instant with a timezone, and the boundary is decided
create table campaign (
  id            text primary key,
  code          text not null unique,
  timezone      text not null,                 -- 'Asia/Kolkata'
  valid_from    timestamptz not null,
  valid_to      timestamptz not null,          -- exclusive
  budget_cents  bigint,
  spent_cents   bigint not null default 0,
  check (valid_to > valid_from)
);

-- a campaign that runs 1 to 31 January in India: midnight to midnight, the end
-- exclusive, so 31 January 23:59:59 is inside and 1 February 00:00:00 is not
insert into campaign (id, code, timezone, valid_from, valid_to, budget_cents)
values ('camp_festive', 'FESTIVE300', 'Asia/Kolkata',
        timestamptz '2026-01-01 00:00:00+05:30',
        timestamptz '2026-02-01 00:00:00+05:30',
        5000000);

-- the validity check uses the database clock and the exclusive end
select id, code,
       case
         when now() < valid_from then 'not_yet'
         when now() >= valid_to  then 'expired'
         when budget_cents is not null and spent_cents >= budget_cents then 'exhausted'
         else 'valid'
       end as state
from campaign
where code = 'FESTIVE300';

-- 'not_yet' is the state that keeps the support ticket short: the cart can say
-- "this code starts on 1 January" instead of "invalid code".
--
-- the two failures: storing valid_to as a date and comparing to now() at the
-- server's timezone, and comparing against the app server's clock, which is
-- skewed by a minute on one of the two pods.''',
      'lang': 'sql',
     },
     {
      'name': 'Margin impact and analytics',
      'body': 'A discount engine that cannot say what it cost is a machine for spending money quietly. Every applied offer should record its amount, its scope, the campaign it came from and whether it was funded by you or by a partner, so the cost can be attributed per campaign, per product category and per customer segment. The interesting number is not total discount but incremental margin: discount given against the orders that would have happened anyway, which needs a holdout or a before-and-after comparison rather than a total. Two practical measures make it possible: a funded-by field, so a payment-provider offer does not appear as your cost, and a stack of at most a few offers, because a cart with five stacked offers has no single owner to charge. The reporting question to design for is what finance will ask: what did we spend on discounts last month, on which campaigns, and what did it buy.',
      'code': '''-- what the discounts cost, by campaign and by who funded them
select d.campaign_id,
       c.code,
       d.funded_by,                                   -- 'merchant' or 'partner'
       count(distinct d.order_id)                    as orders,
       sum(d.amount_cents) / 100.0                   as discount_given,
       sum(o.gross_cents) / 100.0                    as gross,
       sum(o.total_cents) / 100.0                    as collected,
       round(100.0 * sum(d.amount_cents) / nullif(sum(o.gross_cents), 0), 2)
                                                     as discount_pct_of_gross
from order_discount d
join campaign c on c.id = d.campaign_id
join orders o   on o.id = d.order_id
where d.created_at >= date_trunc('month', now()) - interval '1 month'
  and d.created_at <  date_trunc('month', now())
group by d.campaign_id, c.code, d.funded_by
order by discount_given desc;

-- incremental margin needs a comparison group, not a total: orders that saw the
-- offer against orders that did not, in the same period and segment
select d.campaign_id,
       avg(case when d.campaign_id is not null then o.total_cents end) / 100.0
         as avg_with_offer,
       avg(case when d.campaign_id is null then o.total_cents end) / 100.0
         as avg_without_offer,
       count(*) filter (where d.campaign_id is not null) as with_offer,
       count(*) filter (where d.campaign_id is null)     as without_offer
from orders o
left join order_discount d on d.order_id = o.id
where o.created_at >= date_trunc('month', now()) - interval '1 month'
group by d.campaign_id;

-- the two fields that make this possible are funded_by and campaign_id on the
-- discount row. without them, the discount is a single number on the invoice
-- and nobody can say which campaign to stop.''',
      'lang': 'sql',
     },
     {
      'name': 'Gift cards and loyalty interplay',
      'body': 'Gift cards and loyalty points look like discounts and are not, and treating them as one is how invoices stop reconciling. A gift card is a payment instrument: it reduces the amount collected, not the value of the goods, so tax is computed before it and the invoice total is unchanged. Loyalty redemption is usually the same: points buy a reduction in the amount due, and whether they are taxable depends on the jurisdiction, which is a question for the accountant rather than the engine. Loyalty earning is the mirror image: points are earned on the amount actually paid, so a 300 discount usually reduces the points earned, and a campaign that ignores that quietly gives away a second discount. The other rule is ordering: apply discounts, then tax, then gift card, then payment, and never let a gift card reduce the taxable base unless the law says it does. Refunds follow the same order backwards: refund to the gift card first, up to what it paid.',
      'code': '''// discounts change the price, gift cards change the payment. keep them apart.
function settle(cart, discounts, giftCard, taxRate) {
  const goods = cart.lines.reduce((s, l) => s + l.unitPrice * l.quantity, 0);
  const discounted = goods - discounts.total;                 // price after offers

  const tax = Math.round(discounted * taxRate * 100) / 100;   // tax on the price
  const invoiceTotal = Math.round((discounted + tax + cart.shipping) * 100) / 100;

  // the gift card is payment, so it cannot change the invoice total or the tax
  const giftApplied = Math.min(giftCard.balance, invoiceTotal);
  const cardDue = Math.round((invoiceTotal - giftApplied) * 100) / 100;

  // loyalty is earned on what the customer pays, not on the list price.
  // whether gift-card spend also earns is a program decision, so it is explicit:
  const pointsEarned = Math.floor(cardDue);

  return {
    goods,
    discount: discounts.total,
    discounted,
    tax,
    invoiceTotal,          // unchanged by the gift card
    giftApplied,
    cardDue,               // what the payment provider charges
    pointsEarned,
  };
}

const settled = settle(
  { lines: [{ unitPrice: 1000, quantity: 1 }], shipping: 0 },
  { total: 100 },
  { balance: 400 },
  0.18
);
// goods 1000, discount 100, discounted 900, tax 162, invoiceTotal 1062,
// giftApplied 400, cardDue 662, pointsEarned 662

// the refund walks the same order backwards: the gift card is credited first,
// up to what it paid, and only the remainder goes back to the card
function refund(settled, amount) {
  const toGift = Math.min(settled.giftApplied, amount);
  return { toGiftCard: toGift, toCard: Math.round((amount - toGift) * 100) / 100 };
}

// refunding the whole 1062: 400 back on the gift card, 662 to the card.''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'The stack that gave away 40 percent',
      'problem': 'During a festive sale, customers discover that a 20 percent order offer, a 300 first-order coupon and free shipping all apply together. Average discount goes from 18 to 41 percent, and finance sees it in the weekly margin report three days later.',
      'steps': [
       {
        'text': 'Reproduce the combination and print the offers that applied, which is the data the engine never returned.',
        'code': '''curl -s -X POST localhost:3000/cart/quote -d '{"cartId":"c1","coupon":"FIRST300"}'
# { subtotal: 2400, discountTotal: 960, shipping: 0, total: 1440 }
# applied: festive20 (-480), first300 (-300), freeship (-180)''',
        'lang': 'bash',
       },
       {
        'text': 'Add the two fields the engine was missing: a group and a stackable flag per offer.',
        'code': '''UPDATE offers SET group_name='festive', stackable=0 WHERE id='festive20';
UPDATE offers SET group_name='acquisition', stackable=0 WHERE id='first300';
UPDATE offers SET group_name='shipping', stackable=1 WHERE id='freeship';''',
        'lang': 'sql',
       },
       {
        'text': 'Make selection explicit and return every rejected offer with a reason, so support can explain the price. Keep the priority numbers spaced by ten, so a new offer can be inserted between two existing ones without renumbering everything and changing the behaviour of live campaigns.',
        'code': '''function select(applicable) {
  const chosen = [], rejected = [];
  for (const o of applicable.sort((a, b) => a.priority - b.priority)) {
    const why = chosen.find(c => !c.stackable || !o.stackable || c.group === o.group);
    if (why) { rejected.push({ id: o.id, reason: `cannot stack with ${why.id}` }); continue; }
    chosen.push(o);
  }
  return { chosen, rejected };
}''',
        'lang': 'js',
       },
       {
        'text': 'Replay the same cart and check the discount, then run the combination matrix as a test.',
        'code': '''-- after: festive20 (-480) and freeship (-180); first300 rejected: cannot stack with festive20
-- discount total 660 on 2400, which is 27.5 percent, inside the campaign budget
-- the matrix test asserts every pair of offers: allowed or rejected, never undefined''',
        'lang': 'bash',
       },
      ],
      'final': 'Exclusivity as data rather than as a hope, with a rejection reason per offer, so the same cart can never be priced two ways.',
     },
     {
      'title': 'The last hundred codes sold four hundred times',
      'problem': 'A limited coupon with 100 redemptions is redeemed 412 times in four minutes. The code read the redemption count, compared it to the limit, and wrote the increment, so concurrent requests all saw 99.',
      'steps': [
       {
        'text': 'Confirm from the redemptions table that the overage is concurrent rather than sequential.',
        'code': '''SELECT COUNT(*) redemptions, MIN(created_at), MAX(created_at)
FROM coupon_redemptions WHERE coupon_id = 7;
-- 412 redemptions inside 3 minutes 41 seconds''',
        'lang': 'sql',
       },
       {
        'text': 'Move the limit into the write, so the database decides who gets the last one.',
        'code': '''UPDATE coupons SET redeemed = redeemed + 1
WHERE id = ? AND active = 1 AND redeemed < max_redemptions;
-- 0 rows affected means sold out, and the API returns 409 coupon_exhausted''',
        'lang': 'sql',
       },
       {
        'text': 'Add the per-customer unique index, because the same 30 accounts were redeeming repeatedly.',
        'code': '''ALTER TABLE coupon_redemptions ADD UNIQUE KEY uniq_customer (coupon_id, customer_id);
-- duplicate key on the second use, which the API turns into 409 already_used''',
        'lang': 'sql',
       },
       {
        'text': 'Re-run the load test: two hundred parallel redemptions against a hundred-use coupon.',
        'code': r'''seq 200 | xargs -P50 -I{} curl -s -o /dev/null -w "%{http_code}\n" -X POST localhost:3000/coupons/7/redeem
# 100 x 200, 100 x 409
SELECT COUNT(*) FROM coupon_redemptions WHERE coupon_id=7;   -- 100''',
        'lang': 'bash',
       },
      ],
      'final': 'A limit the database enforces under concurrency, a per-customer constraint instead of a check, and a load test that proves both.',
     },
     {
      'title': 'The return that refunded too much',
      'problem': 'A customer buys three items for 3,000 with a 600 order discount, then returns one item priced at 1,000. The refund is issued for 1,000, but the customer only paid 800 for it, because the discount was never allocated to the lines.',
      'steps': [
       {
        'text': 'Show the gap: the order total, the line prices, and the discount that has no home.',
        'code': '''SELECT o.paid_total, SUM(l.price*l.qty) gross, SUM(l.discount_allocated) allocated
FROM orders o JOIN order_lines l ON l.order_id=o.id WHERE o.id=? GROUP BY o.id;
-- paid 2400, gross 3000, allocated 0''',
        'lang': 'sql',
       },
       {
        'text': 'Allocate the order discount proportionally at order creation, and store it per line.',
        'code': '''function allocate(lines, amount) {
  const base = sum(lines.map(l => l.price * l.qty));
  let left = amount;
  return lines.map((l, i) => {
    const share = i === lines.length - 1 ? left : Math.floor(amount * (l.price*l.qty) / base);
    left -= share;
    return { ...l, discount_allocated: share };
  });
}''',
        'lang': 'js',
       },
       {
        'text': 'Refund the line net of its allocation, not its list price.',
        'code': '''SELECT l.price*l.qty - l.discount_allocated AS refundable FROM order_lines l WHERE l.id=?;
-- 1000 - 200 = 800''',
        'lang': 'sql',
       },
       {
        'text': 'Backfill historical orders and check that allocations sum to the order discount for every one.',
        'code': '''SELECT o.id FROM orders o JOIN order_lines l ON l.order_id=o.id
GROUP BY o.id HAVING SUM(l.discount_allocated) <> o.discount_total;   -- expected 0 rows''',
        'lang': 'sql',
       },
      ],
      'final': 'A discount that lives on the lines it reduced, so a partial return refunds what was actually paid and the invoice adds up.',
     },
     {
      'title': 'The campaign that outlived its budget',
      'problem': 'A first-order coupon with a 300 discount and no budget cap runs for a month. A deals forum finds it, and 6,000 new accounts redeem it against 400 delivery addresses. The cost is 18 lakh, and nobody noticed until the month closed.',
      'steps': [
       {
        'text': 'Quantify the pattern from the redemption log rather than the invoice.',
        'code': '''SELECT address_hash, COUNT(DISTINCT customer_id) accounts, SUM(amount) given
FROM coupon_redemptions WHERE coupon_id=12
GROUP BY address_hash HAVING accounts > 3 ORDER BY given DESC LIMIT 10;''',
        'lang': 'sql',
       },
       {
        'text': 'Add a budget to the coupon, enforced in the same conditional update as the redemption count.',
        'code': '''UPDATE coupons SET redeemed = redeemed + 1, given = given + ?
WHERE id=? AND active=1 AND redeemed < max_redemptions AND given + ? <= budget;''',
        'lang': 'sql',
       },
       {
        'text': 'Add limits that are harder to farm than an email: one per phone hash and one per address hash.',
        'code': '''SELECT COUNT(*) FROM coupon_redemptions
WHERE coupon_id=? AND (phone_hash=? OR address_hash=?);
-- > 0 means this customer or this household has already used it''',
        'lang': 'sql',
       },
       {
        'text': 'Put an alert on the campaign, so a leak is a notification rather than a month-end discovery.',
        'code': '''-- daily: redemptions today against the daily budget, and accounts per address
SELECT SUM(amount) today FROM coupon_redemptions WHERE coupon_id=12 AND created_at > CURDATE();
-- alert above 60 percent of the daily budget by noon''',
        'lang': 'sql',
       },
      ],
      'final': 'A coupon with a budget as well as a count, limits that survive multiple accounts, and an alert that fires while the money is still there.',
     },
    ],
    'mistakes': [
     {
      'title': 'Applying discounts in whatever order the code runs',
      'wrong': '// each rule mutates the total as it is found, so the result depends on array order',
      'right': 'one pricing function with a documented order: line, order, shipping, tax',
      'why': 'Order changes the answer: 20 percent off then 300 off is not the same as 300 off then 20 percent, and the same cart can be priced two ways depending on which rule was loaded first. You find it as a total that changes when nothing in the cart changed, and as support unable to reproduce the price a customer saw. Put the order in one function, store the output with the order, and test the sequence rather than the individual rules.',
     },
     {
      'title': 'Checking a coupon limit and then incrementing it',
      'wrong': 'const c = await getCoupon(code); if (c.redeemed < c.max) await increment(code);',
      'right': 'UPDATE coupons SET redeemed = redeemed + 1 WHERE ... AND redeemed < max_redemptions',
      'why': 'Between the read and the write, every concurrent request sees the same count, so a hundred-use coupon is redeemed hundreds of times in a sale. You find it as redemptions above the limit within seconds of each other, always during a campaign. Make the condition part of the update and treat zero affected rows as exhausted, and add a unique index for the per-customer rule.',
     },
     {
      'title': 'Leaving an order discount at the header',
      'wrong': 'UPDATE orders SET discount_total = 600 WHERE id = ?;',
      'right': 'allocate the discount across lines and store it per line',
      'why': 'Returns and refunds work per line, so an unallocated discount means a partial return refunds the list price and gives back money the customer never paid. You find it as refunds that exceed the order value, and as finance asking why the margin on returns is negative. Allocate proportionally with the remainder on the largest line, and check that the allocations sum to the order discount.',
     },
     {
      'title': 'Recomputing the price at payment time',
      'wrong': "// the checkout recalculates with today's rules and charges that",
      'right': 'a stored quote with an expiry, charged exactly as the customer saw it',
      'why': 'A campaign that ends between the cart and the payment changes the amount the customer agreed to, and a campaign that starts can do the same in the other direction. You find it as payment amounts that differ from the confirmation email, and as disputes you always lose. Store the quote, show it, charge it, and fail with a clear message if it expired rather than silently repricing.',
     },
     {
      'title': 'A first-order coupon with no budget and no household limit',
      'wrong': "INSERT INTO coupons (code, percent, first_order_only) VALUES ('WELCOME', 100, 1);",
      'right': 'a budget, a per-phone and per-address limit, and a daily alert',
      'why': 'A first-order discount is the most farmed offer there is, because creating an account is cheap and the discount is real money. You find it as thousands of redemptions from a handful of addresses after a deals forum post, discovered at month end. Cap the budget in the same statement that redeems, limit by phone and address hash, and alert on the daily spend so a leak is a notification rather than a loss. A deals community will find the code within hours of a public post, so the budget is not a nicety: it is the difference between a bad afternoon and a bad quarter.',
     },
    ],
    'interview': [
     {
      'q': 'What are the kinds of discount, and in what order do they apply?',
      'a': 'Line discounts on individual items, order discounts on the subtotal, shipping discounts on the delivery fee, and provider-funded payment discounts that do not change your invoice. The order I use is line, then order on the reduced subtotal, then shipping, then tax on the discounted goods. The order is the contract, so it lives in one function with tests rather than in each endpoint.',
     },
     {
      'q': 'How do you stop a coupon being used more than its limit during a sale?',
      'a': 'Make the limit part of the write: UPDATE coupons SET redeemed = redeemed + 1 WHERE redeemed < max_redemptions, and treat zero affected rows as exhausted. Add a unique index on (coupon, customer) for the per-customer rule, and a budget column checked in the same statement. Reading the count and then incrementing it is the race that oversells a hundred-use coupon.',
     },
     {
      'q': 'How do you decide what stacks?',
      'a': 'Explicitly, in data: every offer has a group and a stackable flag, and the default is exclusive. The engine returns the chosen offers and a reason for each rejected one, so support can explain a price. Emergent stacking, where no rule forbids a combination, is how a 20 percent offer plus a 300 coupon plus free shipping becomes 40 percent off.',
     },
     {
      'q': 'Rules engine or code?',
      'a': 'A small typed rule model evaluated by one function, with parameters as data and new offer shapes as code. A full rules engine lets marketing ship without a deploy, but it also creates rules nobody can explain, and debugging starts from a JSON blob. I would only go further towards a configurable engine when the number of campaigns per week justifies the cost.',
     },
     {
      'q': 'Why does the quote need to be stored?',
      'a': 'Because the price the customer saw has to be the price they are charged, and the invoice has to be reproducible. A stored quote with the applied offer ids and amounts does all three: it is what the checkout charges, it is what support reads to explain the price, and it is what the invoice is generated from. Recalculating at payment time means a campaign boundary changes the amount.',
     },
     {
      'q': 'How do you allocate an order discount across lines?',
      'a': 'Proportionally to line value, in the smallest currency unit, with the rounding remainder given to the largest line so the parts sum exactly to the discount. It is stored on each line, because returns and refunds are per line and tax is computed on the discounted line value. Without allocation, a partial return refunds the list price and pays out money the customer never spent.',
     },
     {
      'q': 'Where does tax go relative to the discount?',
      'a': 'On the discounted value, per line, at the rate for that product and destination, with the rate stored on the invoice line. The invoice is a legal document, so it is generated from the stored facts and never recalculated, and a correction is a credit note. A nightly check that invoice totals equal payment amounts catches the drift before an audit does.',
     },
     {
      'q': 'How do you handle a partial refund on a discounted order?',
      'a': 'Refund the line net of its allocated discount, plus the tax on that net amount, and refund any shipping share only under the policy you published. Because the allocation is stored, the calculation is a read rather than a judgement call. The failure mode is refunding list price, which overpays, or refunding a percentage of the order discount guessed by a human, which under or overpays.',
     },
     {
      'q': 'What would you monitor on a discount engine?',
      'a': 'Discount as a percentage of gross by campaign and by day, redemption counts against budget, rejections by reason, the rate of quote-expired checkouts, the difference between invoice totals and payments, and accounts per address for first-order offers. Each maps to a failure: a leak, a broken rule, a bad customer experience, or an accounting mismatch.',
     },
     {
      'q': 'How would you test a discount engine?',
      'a': 'A combination matrix: every pair and triple of live offers, asserting allowed or rejected and the resulting total, with the expected numbers written by hand. Then property tests for the invariants that must always hold: the total never goes below zero, allocations sum to the discount, the discounted total equals the sum of line nets plus shipping plus tax. And a replay of real carts from the last month against the new rules, diffed against what was charged.',
     },
     {
      'q': 'Why does the order of discount application have to live in one function?',
      'a': 'Because the same cart costs a different amount depending on whether an order discount applies to the gross subtotal or the one already reduced by line discounts. Putting the sequence in one tested function is what keeps every endpoint and every retry agreeing on the price, and the test that matters asserts the sequence, not each rule alone.',
     },
     {
      'q': 'How do you stop a coupon being redeemed past its limit under load?',
      'a': 'Make the check part of the write: a conditional UPDATE that only increments while redemptions remain, a unique index for the per-customer rule, or a short lock keyed by the code. Then key the redemption by order so a retry does not burn a second use, and reconcile the counter from the redemption rows.',
     },
     {
      'q': 'What is emergent stacking and how do you prevent it?',
      'a': 'Two offers that combine because no rule forbids it, producing a discount larger than either campaign was priced for. Prevent it by making offers exclusive by default, giving each one exclusivity groups and a priority, and auditing the offer table for pairs that share no group, which is the list of combinations nobody priced.',
     },
     {
      'q': 'Why is a discount application idempotency key not enough if you only key the redemption?',
      'a': 'Because the retry still runs the other effects: the campaign budget decrement happens again, so the budget exhausts early and later customers find a dead code. Key every effect, put the redemption, the budget movement and the order status in one transaction, and let the conflict do the work on a retry.',
     },
     {
      'q': 'Gift card or discount?',
      'a': 'A gift card is payment: it reduces the amount collected, not the taxable value of the goods, so the invoice total and tax are unchanged. A discount changes the price, and so the tax. Refunds follow the same order backwards, crediting the gift card first up to what it paid, and loyalty is earned on what was actually paid.',
     },
    ],
    'practice': [
     {
      'task': 'Build a pricing function with a documented order of application, then write the combination matrix for three offers and assert every pair and triple.',
      'good': 'One function, a documented order, a matrix with hand-computed expected totals, and a rejection reason per offer. A good answer includes the invariant tests as well as the examples.',
     },
     {
      'task': 'Reproduce an over-redemption under concurrency, fix it with a conditional update and a unique index, and prove both with a load test.',
      'good': 'The overage reproduced with numbers, the single-statement fix, the constraint for per-customer limits, and the after numbers from the same load. A good answer says what the API returns when the coupon is exhausted.',
     },
     {
      'task': 'Take a discounted order, return one of its lines, and show the refund is correct because the discount was allocated.',
      'good': 'The allocation function, the stored per-line amount, the refund computed from it, and a check that allocations sum to the order discount. A good answer covers the rounding remainder.',
     },
    ],
    'next': [
     ('Stripe docs, coupons and promotion codes', 'https://docs.stripe.com/billing/coupons'),
     ('Shopify docs, discounts and discount codes', 'https://shopify.dev/docs/api/admin-graphql/latest/objects/DiscountCodeNode'),
     ('Martin Fowler, rules engine', 'https://martinfowler.com/bliki/RulesEngine.html'),
     ('GOV.UK, VAT invoice requirements', 'https://www.gov.uk/vat-invoices'),
     ('OWASP, business logic abuse', 'https://owasp.org/www-project-top-ten/'),
    ],
}
