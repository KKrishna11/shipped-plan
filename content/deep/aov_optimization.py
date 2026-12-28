# -*- coding: utf-8 -*-
"""Deep page: average order value."""

from diagrams import chain, steps

PAGE = {
 'title': 'Average order value',
 'standfirst': 'Average order value is the most quoted and least understood number in commerce. It is a ratio, so it rises when people buy more per order and it also rises when the cheap orders disappear because the business is shrinking. Everything below is about the levers that move it honestly, the arithmetic that keeps a bigger basket profitable, and the tests that tell you a change worked rather than telling you the season did.',
 'what': {
  'plain': 'Average order value is goods revenue divided by the number of orders over a stated window: what an average order is worth before shipping, before tax, and with discounts already taken off. It is not a customer number, not a session number and not a profit number. Because it is a ratio, it can move while nothing about customer behaviour changes, and the first job of anyone optimising it is to write the definition down and compute the numerator and denominator separately so a rise is explainable.',
  'picture': 'A skincare brand runs a free shipping threshold at 1,500 rupees. Average order value was 1,180, so a third of carts sit just under the threshold with one small item in them. Marketing adds a 199 rupee lip balm as a suggested add-on in the cart. AOV climbs to 1,290 and everyone celebrates. Two months later contribution per order has fallen: the lip balm costs 120 to make, ships in its own box, and the orders it pushed over the threshold now ship free. The ratio improved and the business got slightly worse.',
  'aside': 'In an interview this topic is rarely asked as a definition. It shows up as a diagnostic: revenue is flat, AOV is up 8 percent, what do you check first. The answer that lands is orders and mix before anything else, because a ratio that moves in the opposite direction to its denominator is a warning, not a win.',
 },
 'why': {
  'problem': 'Most teams optimise the ratio instead of the business. AOV is easy to raise in ways that lose money: bundle two items at a discount, add a cheap accessory, prune the cheapest products from the catalogue, set a shipping threshold at the current average so half the customers top up by twenty rupees. Each one moves the number. None of them is automatically good, and without a contribution calculation next to the ratio you cannot tell which one you just did.',
  'before': 'Before teams had order level data, AOV was a monthly line in a finance deck, computed once, argued about for ten minutes and never decomposed. The shift that made it a real metric was order level storage: once every line, its cost, its discount and its eventual return sit in the same table as the order, AOV becomes a query you can cut by channel, cohort and basket shape, and the question changes from what is our AOV to which baskets are worth having.',
  'aside': 'There is a second reason this belongs on an engineering page. Every lever here is a system change: a threshold is a pricing rule, a bundle is an inventory relation, an upsell is a latency budget, a test is an assignment service. The reason AOV projects fail is rarely the idea. It is that the system cannot tell you what the change did, because the order does not remember which experiment it was in.',
 },
 'concepts': [
  {'name': 'What AOV actually measures',
   'body': 'Start with the definition, because three teams will have three. Write it as goods revenue after line and order discounts, before shipping, before tax, divided by the count of orders that were placed and not cancelled, over a window you name. Then always compute the denominator next to it. AOV of 1,290 on 4,100 orders and AOV of 1,290 on 3,200 orders are different businesses, and the second one is usually a business that raised prices and lost the customers who used to buy the cheap thing. The second thing to compute is the decomposition: AOV equals units per order times price per unit. Almost every real change lands on one of those two and you want to know which, because they have different costs. Units per order costs you picking, packing and shipping weight. Price per unit costs you conversion. A rise driven by units is a fulfilment problem wearing a growth costume, and a rise driven by price is a demand problem waiting to be discovered a quarter later. The third thing is returns. If your AOV is computed on placed orders and your returns run at 18 percent in the category you just promoted, the number you improved is not the number the finance team keeps. Net the returns into the metric or report them beside it, but never leave them out and call the result revenue. Finally, fix the window and the cut. AOV by month, by channel, by first order versus repeat order, by basket size band. A single blended number across all of those hides the only thing you can act on, which is the segment where the basket is thin and the margin is fine.',
   'code': '''-- the definition, with its denominator and its decomposition, in one pass
WITH windowed AS (
  SELECT o.id,
         o.customer_id,
         SUM(oi.qty * oi.unit_price - oi.line_discount) AS goods,
         SUM(oi.qty) AS units
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.id
  WHERE o.placed_at >= :from_ts AND o.placed_at < :to_ts
    AND o.status NOT IN ('cancelled', 'fraud_review')
  GROUP BY o.id, o.customer_id
)
SELECT COUNT(*)                                        AS orders,
       COUNT(DISTINCT customer_id)                     AS customers,
       ROUND(SUM(goods), 2)                            AS goods_revenue,
       SUM(units)                                      AS units,
       ROUND(SUM(goods) / COUNT(*), 2)                 AS aov,
       ROUND(SUM(units)::numeric / COUNT(*), 2)        AS units_per_order,
       ROUND(SUM(goods) / SUM(units), 2)               AS price_per_unit
FROM windowed;

-- run it twice, this month and last, and read the direction of all four
-- aov up, orders down, units_per_order flat: price went up, demand went down''',
   'lang': 'sql'},
  {'name': 'Units per order and price per unit',
   'body': 'Once AOV is split into units per order and price per unit, the strategy question becomes concrete: which of the two are you trying to move, and what does the move cost. Units per order is bought with friction, not with persuasion. A customer adds a second item because the marginal cost of doing so is low: one click, no new shipping charge, no new decision. That is why bundles, multi-packs and thresholds work at all, and why a recommendation that asks the customer to think about a different category usually does not. Price per unit is bought with assortment and positioning, and it costs conversion. The two interact: raising the price of the entry item pushes some customers up and pushes others out, and the ones pushed out are usually the highest frequency buyers, so the damage shows up in order count before it shows up in revenue. The honest scoreboard for any AOV change is therefore contribution per session, not AOV. Sessions times conversion times AOV gives revenue per session, and revenue per session times contribution margin gives the number that pays for the ads. An upsell that lifts AOV 6 percent and drops conversion 3 percent is a win only if the added items carry the same or better margin, and a threshold that lifts AOV 10 percent while pushing shipping cost onto you is often a loss. Write the arithmetic once, put it in a shared function, and make every proposal show its version of it. When two teams disagree about whether a change is good, they are almost always using different cost assumptions rather than different data.',
   'code': '''# contribution per order, and the per session scoreboard that decides
PAYMENT_FEE_RATE = 0.019
PAYMENT_FEE_FIXED = 3.00
RETURN_RECOVERY = 0.55          # share of a returned item's value you resell

def contribution(order):
    goods = sum(l["qty"] * l["price"] - l["discount"] for l in order["lines"])
    cogs = sum(l["qty"] * l["unit_cost"] for l in order["lines"])
    fees = goods * PAYMENT_FEE_RATE + PAYMENT_FEE_FIXED
    shipping = order["shipping_cost"] - order["shipping_paid"]
    returned = goods * order["expected_return_rate"] * (1 - RETURN_RECOVERY)
    return goods - cogs - fees - shipping - returned

def contribution_per_session(sessions, orders, aov, margin_rate):
    conversion = orders / sessions
    return sessions * conversion * aov * margin_rate / sessions   # = conversion * aov * margin_rate

# the same change read three ways
before = contribution_per_session(100_000, 2_400, 1_180, 0.42)
after  = contribution_per_session(100_000, 2_330, 1_290, 0.31)
print(round(before, 2), round(after, 2))   # 1189.44  vs  932.13: AOV up, money down''',
   'lang': 'python'},
  {'name': 'Bundles, kits and multi-packs',
   'body': 'A bundle is three different things and they behave differently. A fixed bundle is one sellable SKU made of named components at fixed quantities, like a starter kit. A mix-and-match bundle is a rule, pick any three for the price of two and a half, and it has no fixed component list until the customer finishes choosing. A multi-pack is one component at a higher quantity with its own barcode, which is the cheapest of the three to operate and the least interesting to the customer. The engineering question is inventory coupling. A bundle cannot be sold unless every component is in stock, so its availability is the minimum across components of floor(component stock divided by quantity per bundle), and that number has to be recomputed on every stock change rather than on a nightly job, or you will oversell the one component that ran out. Reserving on order means decrementing components, not the bundle, inside the same transaction that writes the order, and a cancelled bundle order has to put all of them back. Margin is the second trap. Teams price a bundle by discounting the sum of list prices, which feels safe and is not, because list price has a margin structure underneath it that differs per component. Price the bundle from cost: sum component cost, add the pick and pack cost of the bundle as one line, then apply your target margin. If that number is above what the market will pay, the bundle is wrong, not the margin. The third trap is cannibalisation: if a meaningful share of bundle buyers would have bought the components anyway at full price, the bundle is a discount you gave to people who were already going to pay. The only way to know is to hold the bundle out from a random slice of traffic for a month and compare contribution, not orders.',
   'code': '''-- availability is the minimum across components, never a stored flag
SELECT b.sku,
       MIN(FLOOR(s.on_hand / bi.qty)) AS sellable
FROM bundles b
JOIN bundle_items bi ON bi.bundle_sku = b.sku
JOIN stock s         ON s.sku = bi.component_sku
WHERE b.active = 1
GROUP BY b.sku;

-- selling one bundle takes stock off every component, in one transaction
BEGIN;
UPDATE stock SET on_hand = on_hand - bi.qty
FROM bundle_items bi
WHERE bi.bundle_sku = :bundle_sku AND stock.sku = bi.component_sku
  AND stock.on_hand >= bi.qty;
-- if the row count is less than the component count, ROLLBACK and say out of stock
COMMIT;''',
   'lang': 'sql'},
  {'name': 'Free shipping thresholds',
   'body': 'A free shipping threshold is a price at which you give away delivery, and it works because the gap between the cart and the threshold is more motivating than a discount of the same value. Two numbers decide whether it makes money: where the threshold sits relative to the distribution of basket values, and what the average shipping cost is in the zones you actually serve. Set the threshold at the current average and you have simply made half of all orders ship free, which is a cost increase with no behaviour change. The useful placement is above the median and below the top quartile, so a large minority of carts are within reach of it. Then measure the gap: for every cart under the threshold, the difference between the threshold and the cart value, and the share of those carts that convert when the gap is shown. The arithmetic that decides the whole thing is incremental. Take the orders that crossed the threshold only because of it, add their goods margin, subtract the shipping cost you now pay on those orders, subtract the shipping revenue you lost on orders that were already above the threshold and used to pay for it. That last term is the one teams forget, and in a store where 40 percent of orders already clear the threshold, it can be larger than the gain. The implementation detail that bites is the comparison. The threshold applies to the value the customer pays for goods after discount, not before, or a 20 percent coupon quietly moves the threshold down by 20 percent. And the check has to run in the pricing function on the server, at the same moment as the discount, so the cart, the checkout page and the invoice cannot disagree about whether shipping is free.',
   'code': '''// one pricing function decides shipping, so no page can disagree with the invoice
function shippingFor(cart, afterDiscount) {
  const zone = rateCard[cart.address.postalCode] || rateCard.default;
  const free = afterDiscount >= THRESHOLD_CENTS;      // threshold on the discounted goods value
  return {
    free,
    gap: Math.max(0, THRESHOLD_CENTS - afterDiscount),
    cost: zone.costCents,                              // what it costs us
    charged: free ? 0 : zone.priceCents,               // what the customer pays
  };
}

// and the query that says whether the threshold paid for itself last month
-- SELECT
--   SUM(CASE WHEN goods >= :threshold AND had_free_shipping = 0 THEN 1 ELSE 0 END) AS crossed,
--   SUM(CASE WHEN goods >= :threshold THEN shipping_cost ELSE 0 END)             AS ship_on_crossed,
--   SUM(CASE WHEN goods >= :threshold THEN shipping_paid_before ELSE 0 END)      AS fees_given_up
-- FROM orders WHERE placed_at >= :from_ts AND placed_at < :to_ts;''',
   'lang': 'js'},
  {'name': 'Upsell and cross-sell placement',
   'body': 'Where an offer appears decides what it can be. On the product page the customer is still deciding what to buy, so a complementary item works and a second unit of the same item does not. In the cart the decision is mostly made and the customer is checking the total, so a cheap add-on that does not change shipping is the easiest yes available. At checkout, almost nothing works except a shipping upgrade or a warranty, because the customer is in a completion mindset and every new decision is a chance to leave. After the purchase, on the confirmation page, conversion is high because the payment is already done and the customer is still in a buying mood, and the cost is that a post purchase order is a second shipment with its own economics. Relevance is the other half. A recommendation slot that shows an unrelated best seller trains customers to ignore the slot, and the damage is invisible in the data because you never see the sale that did not happen. Place offers by category adjacency with a hand written rule per category before you reach for a model, and keep the list short enough that the page still reads like a shop. The engineering constraint that decides more outcomes than the algorithm is latency. A cart page that waits 400 milliseconds for a recommendation service has lost more revenue than the widget will ever add, so the call needs a hard timeout, a cached fallback and a rule that a slow recommendation returns nothing rather than returning late. Record the placement on the order line, because a lift you cannot attribute to a slot is a lift you cannot defend in a review.',
   'code': '''// the widget gets a budget, and nothing on the page waits past it
async function cartAddons(cart, deadlineMs = 120) {
  const key = `addons:${cart.categoryPath}:${cart.currency}`;
  const cached = await cache.get(key);                  // warmed every 10 minutes
  if (cached) return cached;
  try {
    const res = await fetch(`${RECS_URL}/addons`, {
      method: 'POST',
      body: JSON.stringify({ lines: cart.lines.map(l => l.sku) }),
      signal: AbortSignal.timeout(deadlineMs),           // hard ceiling, not a wish
    });
    const items = await res.json();
    await cache.set(key, items, 600);
    return items;
  } catch (err) {
    metrics.increment('addons.timeout');
    return [];                                          // empty beats slow
  }
}

// the order line remembers the slot, so lift is attributable later
await orderItems.insert({ orderId, sku, qty, price, source: 'cart_addon', placement: 'cart_v2' });''',
   'lang': 'js'},
  {'name': 'Quantity breaks and tiered pricing',
   'body': 'A quantity break is a price per unit that falls as the quantity rises, and there are two ways to build one that look similar and behave nothing alike. A flat tier says three or more cost 900 each, so a customer buying three pays 2,700 and a customer buying two pays 2,000. A marginal tier says the first two cost 1,000 each and the third costs 900, so three cost 2,900. The flat tier creates a cliff: two units cost 2,000 and three cost 2,700, which is fine, but if the discount is deep the cliff inverts and three units can cost less than two, which customers find and exploit, and your support queue finds it for you. The marginal tier never inverts because each unit is priced on its own band, which is why every sane utility bill uses it. Under both, the constraint that matters is the margin floor. A quantity break priced off list price can go under cost on the lowest margin SKU in the band, and because the break applies to the whole line it can go under cost on a mixed cart too. Compute the tier price from cost per unit plus your target margin, and refuse to save a rule that puts any SKU in the band below its floor. Then check the fulfilment side: three units of a heavy item can double the shipping cost, so the break that looked like a 9 percent discount is a 14 percent one once the parcel is weighed. The measurement trap is that quantity breaks almost always look good in a before and after, because the customers who use them are the customers who were already buying three. Randomise the offer, or at minimum compare contribution per customer in the exposed cohort against a matched cohort that saw list price.',
   'code': '''# marginal tiers: each unit priced in its own band, so the total never inverts
TIERS = [(1, 1_000), (3, 900), (10, 780)]      # (from_qty, unit_price)

def line_total(qty, tiers=TIERS):
    total, priced = 0, 0
    for i, (start, price) in enumerate(tiers):
        end = tiers[i + 1][0] - 1 if i + 1 < len(tiers) else qty
        take = max(0, min(qty, end) - priced)
        total += take * price
        priced += take
    return total

def check_floor(qty, unit_cost, min_margin=0.35):
    price = line_total(qty) / qty
    margin = (price - unit_cost) / price
    assert margin >= min_margin, f"qty {qty}: margin {margin:.2%} under floor"

for q in (1, 2, 3, 9, 10, 11):
    assert line_total(q) < line_total(q + 1), "the break inverted"''',
   'lang': 'python'},
  {'name': 'AOV against margin, returns and cash',
   'body': 'Every lever on this page raises AOV by making the order bigger, and bigger orders behave differently in three ways that all cost money. They return more. Return rate rises with basket size in most apparel and home categories, because a bigger basket contains more items the customer was unsure about, and the items that come back are the ones that were added as an afterthought. They cost more to fulfil. Picking four items from four bins takes longer than four times picking one, packaging is heavier, and the shipping charge you gave away at the threshold was priced for the average parcel. And they discount deeper. A bundle is a discount, a quantity break is a discount, and a threshold is a discount paid in freight, so the three levers that raise AOV are all the same lever with different accounting. The discipline is to report contribution per order next to AOV, and to alert when the two diverge. A monthly check that compares AOV, gross margin rate, return rate and shipping cost per order as a four line table catches almost every bad AOV programme within one cycle, and it costs one query. The cash angle is the one nobody puts on the slide: a bigger basket ties up more inventory per order, a post purchase upsell ships twice, and a bundle holds stock in components that cannot be sold individually while it waits. If the business funds inventory on 45 day terms and the customer pays on delivery, a 20 percent bigger basket needs roughly 20 percent more working capital, and that is a real number with a real cost.',
   'code': '''-- the four line table that catches a bad AOV programme
SELECT date_trunc('month', o.placed_at)                       AS month,
       COUNT(*)                                               AS orders,
       ROUND(SUM(oi.qty * oi.unit_price - oi.line_discount) / COUNT(*), 2)        AS aov,
       ROUND(1 - SUM(oi.qty * oi.unit_cost)
               / SUM(oi.qty * oi.unit_price - oi.line_discount), 3)               AS gross_margin_rate,
       ROUND(SUM(CASE WHEN r.id IS NOT NULL THEN 1 ELSE 0 END)::numeric
               / COUNT(*), 3)                                                     AS order_return_rate,
       ROUND(SUM(o.shipping_cost - o.shipping_paid) / COUNT(*), 2)                AS net_shipping_per_order
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
LEFT JOIN returns r ON r.order_id = o.id AND r.status = 'approved'
WHERE o.placed_at >= :from_ts AND o.placed_at < :to_ts
  AND o.status NOT IN ('cancelled', 'fraud_review')
GROUP BY 1
ORDER BY 1;''',
   'lang': 'sql'},
  {'name': 'Testing lift without fooling yourself',
   'body': 'An AOV change is a business claim, so it needs a test that could have failed. Four things make the difference between a test and a story. Randomisation at the right unit: assign customers, not sessions, if the change persists for a person, because a customer who sees the bundle on Monday and the control on Tuesday contaminates both arms. A pre computed sample size: work out the number of orders you need to detect the lift you care about, using the variance you actually have, before you start, and write it down, because the temptation to stop when the chart looks good is the main way tests lie. A guardrail set: conversion, contribution per session and return rate, checked with the primary metric, so a winner on AOV that loses on contribution is visible as a loss. And a fixed horizon that covers a full week at minimum, because basket composition moves by day of week and a Tuesday to Thursday test is a test of Tuesdays. The subtler failure is interference. A threshold or a free shipping test changes what everyone pays for shipping, so the control group is not really a control if the shipping rate card changed underneath it. And a seasonal promotion running in both arms during the test inflates variance so much that a real 4 percent lift becomes undetectable, which is why the honest answer to can we test this during the festive sale is usually no, wait three weeks. When the test is impossible, say so and use a holdout cohort over a longer window instead of a before and after with a confident caption.',
   'code': '''# sample size before the test, so the stopping rule is not your mood
import math

def orders_needed(baseline_aov, sd, mde_abs, alpha=0.05, power=0.80):
    z_a = 1.96 if alpha == 0.05 else 1.64
    z_b = 0.84 if power == 0.80 else 1.28
    return math.ceil(2 * ((z_a + z_b) * sd / mde_abs) ** 2)

print(orders_needed(1180, 640, 60))     # about 1790 orders per arm for a 5% lift

# two proportion guardrail: conversion must not fall outside the interval
def two_prop_z(c_a, n_a, c_c, n_c):
    p_a, p_c = c_a / n_a, c_c / n_c
    p = (c_a + c_c) / (n_a + n_c)
    se = math.sqrt(p * (1 - p) * (1 / n_a + 1 / n_c))
    return (p_a - p_c) / se if se else 0.0

z = two_prop_z(2330, 100_000, 2400, 100_000)
print(round(z, 2))    # -1.02: inside noise, so conversion is not the problem
print(round(two_prop_z(2100, 100_000, 2400, 100_000), 2))   # -4.4: real damage''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'The kit that sold below cost',
   'problem': 'A skincare brand sells three products: a cleanser at 690 with a cost of 190, a serum at 1,290 with a cost of 380, and a moisturiser at 890 with a cost of 210. Marketing wants a starter kit at 2,390, described as 15 percent off the 2,870 list total. Finance approves because 15 percent sounds small. Four months later the kit is 30 percent of orders and gross margin has fallen by six points. Work out what happened before writing a line of code.',
   'steps': [
    {'text': 'Price the kit from cost, not from list. The components cost 780. Picking three items takes about 40 seconds against 18 for one, and the kit ships as one parcel with the same 95 rupee freight, so add the pick cost of the extra items and the packaging difference.',
     'code': '''cleanser  190 + serum 380 + moisturiser 210 = 780 cost
kit price 2390  ->  gross 1610  ->  margin 67.4%
selling separately at list 2870  ->  gross 2090  ->  margin 72.8%
the kit is a 480 rupee giveaway, not 15% off a number nobody pays''',
     'lang': 'text'},
    {'text': 'Now check what the kit replaced. Pull the orders that contain the kit and look at what those customers bought in the ninety days before, and what a matched cohort of non buyers bought in the same window.',
     'code': '''-- what the kit buyer used to buy
SELECT p.product_sku, SUM(oi.qty) AS units
FROM orders k
JOIN orders p ON p.customer_id = k.customer_id AND p.placed_at < k.placed_at
JOIN order_items oi ON oi.order_id = p.id
WHERE k.id IN (SELECT order_id FROM order_items WHERE sku = 'KIT-STARTER')
  AND p.placed_at >= k.placed_at - INTERVAL '90 days'
GROUP BY 1 ORDER BY units DESC;''',
     'lang': 'sql'},
    {'text': 'The answer was that 61 percent of kit buyers had bought the serum alone in the previous quarter, at full price. The kit was not adding units to a basket, it was discounting a repeat purchase. Rebuild the kit around the two items nobody rebuys alone and leave the serum out.',
     'code': '''KIT-CALM  = cleanser + moisturiser      cost 400, price 1,390, margin 71.2%
KIT-GLOW  = serum + moisturiser          cost 590, price 1,890, margin 68.8%
no kit contains the hero product a customer already rebuys''',
     'lang': 'text'},
   ],
   'final': 'The kit was repriced to a 71 percent margin and rebuilt without the serum. Kit share of orders fell to 14 percent, AOV fell from 1,340 to 1,290, and contribution per order rose 9 percent. The lesson is that a bundle is a discount with a story, so the only question worth asking is what it replaced.'},
  {'title': 'The threshold that ate the freight',
   'problem': 'A homeware store has an average order value of 1,180, a shipping price of 79 and an average shipping cost of 96. Marketing sets free shipping at 1,500. Orders rise 4 percent, AOV rises to 1,410, and the freight line in the P and L goes from 14,000 a month to 41,000. Nobody can say whether the change made money. Do the incremental arithmetic.',
   'steps': [
    {'text': 'Split last month into the three groups that matter: orders that were already above the threshold, orders that crossed because of it, and orders that stayed below.',
     'code': '''-- with the threshold live, classify every order
SELECT CASE
         WHEN goods >= 1500 AND pre_threshold_goods >= 1500 THEN 'would_have_cleared'
         WHEN goods >= 1500                                   THEN 'crossed_because_of_it'
         ELSE 'below'
       END AS bucket,
       COUNT(*)                                    AS orders,
       ROUND(SUM(goods) / COUNT(*), 2)             AS aov,
       ROUND(SUM(shipping_cost - shipping_paid),2) AS net_freight
FROM orders
WHERE placed_at >= :from_ts AND placed_at < :to_ts
GROUP BY 1;''',
     'lang': 'sql'},
    {'text': 'Read the result. 38 percent of orders would have cleared anyway, and each of those now costs 79 rupees of revenue that used to be collected. That is the term nobody budgeted.',
     'code': '''would_have_cleared   1,180 orders   freight given up  1,180 * 79  =  93,220
crossed_because_of_it  410 orders   extra goods margin (410 * 300 * 0.42) =  51,660
                                    extra freight       (410 * 96)        = -39,360
below                  1,520 orders  unchanged
net                                                                       -80,920''',
     'lang': 'text'},
    {'text': 'Fix it by moving the threshold up and pricing the freight at cost rather than below it. A 1,900 threshold leaves 22 percent of carts within reach and stops giving away freight on orders that were always going to clear it.',
     'code': '''THRESHOLD = 1900
ship_price = 99          # cost 96, so a paid parcel is roughly neutral
# and show the gap only when it is small enough to act on
if (0 < gap && gap <= 350) showGapMessage(gap);''',
     'lang': 'js'},
   ],
   'final': 'At 1,900 the store kept a threshold that still moved 19 percent of carts and cut the freight giveaway by 71 percent. Contribution per order went from a 41 rupee loss on the programme to a 63 rupee gain, on an AOV 40 rupees lower than the 1,500 version. The lower AOV was the better business.'},
  {'title': 'The widget that cost 400 milliseconds',
   'problem': 'A marketplace adds a cart page cross-sell rail backed by a recommendation service. In the A/B test the exposed arm shows AOV up 7 percent and revenue per session down 3 percent. The team wants to ship it because AOV is the metric in their OKR. Find out why both numbers are true.',
   'steps': [
    {'text': 'Check the latency first, because a rail above the fold on the cart page changes when the cart page renders.',
     'code': '''SELECT arm,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY cart_render_ms) AS p50,
       percentile_cont(0.95) WITHIN GROUP (ORDER BY cart_render_ms) AS p95
FROM cart_views WHERE started_at >= :from_ts AND started_at < :to_ts
GROUP BY arm;
-- control: p50 240, p95 610 | exposed: p50 640, p95 1,480''',
     'lang': 'sql'},
    {'text': 'Then check whether the lost sessions are mobile, where the rail pushes the checkout button below the fold as well as slowing the page.',
     'code': '''SELECT device, arm,
       COUNT(*) FILTER (WHERE reached_checkout)::numeric / COUNT(*) AS to_checkout
FROM sessions WHERE started_at >= :from_ts AND started_at < :to_ts
GROUP BY device, arm ORDER BY device, arm;
-- mobile control 0.41, mobile exposed 0.33 | desktop control 0.46, desktop exposed 0.45''',
     'lang': 'sql'},
    {'text': 'Fix the mechanics rather than the idea: render the cart immediately with the rail as a reserved empty slot, fill it only if the recommendation returns inside 120 milliseconds, and put it below the checkout button on small screens.',
     'code': '''// skeleton first, rail filled only inside the budget
<CartSummary />                       // server rendered, no dependency on recs
<div id="addons" data-state="pending"></div>
<CheckoutButton />                    // above the rail on mobile
<script>fillAddons({ deadlineMs: 120, placement: 'cart_below_button' })</script>''',
     'lang': 'html'},
   ],
   'final': 'With the slot reserved and a 120 millisecond budget, p95 cart render went back to 620 milliseconds, conversion recovered to control, and AOV held at plus 4 percent, so revenue per session ended 3.6 percent above control. The idea was fine. The implementation had spent the revenue before the widget earned it.'},
  {'title': 'The test that won on AOV and lost on contribution',
   'problem': 'A subscription coffee brand tests a 3 for 2 offer on its subscription page. After nine days the exposed arm shows AOV up 11 percent with a p value of 0.03, and the growth team wants to call it. The test had a pre registered sample of 2,400 orders per arm and had reached 1,100. Decide what to do, with arithmetic rather than opinion.',
   'steps': [
    {'text': 'Recompute the sample size with the variance actually observed, and see what the current arm sizes can detect.',
     'code': '''orders_needed(baseline_aov=1650, sd=900, mde_abs=100)   # -> 1245 per arm
# at 1,100 per arm the minimum detectable lift is about 106 rupees, not 60
# so an 11% win at day nine is one of several looks, not a result''',
     'lang': 'python'},
    {'text': 'Read the guardrails that were registered with the test, not just the primary metric.',
     'code': '''SELECT arm,
       AVG(aov)                                              AS aov,
       AVG(contribution_per_order)                           AS cpo,
       COUNT(*) FILTER (WHERE cancelled_within_30d)::numeric / COUNT(*) AS churn_30d
FROM sub_orders WHERE experiment = 'three_for_two' GROUP BY arm;
-- exposed: aov 1,830, cpo 402, churn 0.19
-- control: aov 1,650, cpo 455, churn 0.12''',
     'lang': 'sql'},
    {'text': 'Convert the churn difference into money before deciding, because a subscription discount that raises churn is a machine for losing customers at a profit on the first order.',
     'code': '''ltv_gain = 0
ltv_loss = (0.19 - 0.12) * 14 * 455     # 7 points more churn on 14 remaining orders
print(round(402 - 455 + ltv_gain - ltv_loss, 2))   # -97.65 per subscriber''',
     'lang': 'python'},
   ],
   'final': 'The test was stopped at day nine, not because the primary metric failed but because the guardrail did: contribution per order was down 12 percent and 30 day churn was up 7 points, which priced out at roughly 98 rupees of lifetime value lost per subscriber. The offer was rebuilt as a first order only discount with a one time flag, retested, and shipped at a 4 percent contribution gain.'},
 ],
 'mistakes': [
  {'title': 'Reporting one blended AOV for the whole business',
   'wrong': 'The weekly dashboard shows a single AOV figure, so a rise caused by a price increase on the hero product looks identical to a rise caused by a bundle that half the customers took. When the number falls, nobody can say which channel or which cohort moved.',
   'right': 'Report AOV with its denominator, decomposed into units per order and price per unit, and cut by first order versus repeat, by channel, and by basket band. One number for the board, four cuts underneath it.',
   'why': 'A blended ratio is the average of populations that behave differently, and it hides the segment you can act on. In production you catch the problem when two teams present the same AOV and disagree about what caused it, which is a sign that neither of them has the denominator.'},
  {'title': 'Setting the free shipping threshold at the current average',
   'wrong': 'AOV is 1,180, so the threshold goes to 1,180. Half of all orders now ship free, almost nobody changes their cart to reach a threshold they already meet, and freight cost rises with no behaviour change to show for it.',
   'right': 'Place the threshold above the median and below the top quartile, price the paid shipping rate at or near cost, and compute the incremental result including the freight revenue given up on orders that would have cleared anyway.',
   'why': 'A threshold is only a lever if it is reachable but not already reached. The check that catches this is the bucket query: how many orders would have cleared the threshold without it. If that share is above a third, the programme is a freight subsidy.'},
  {'title': 'Pricing a bundle by discounting the sum of list prices',
   'wrong': 'The kit is 15 percent off the sum of the three list prices, which sounds conservative and is applied to a component mix whose margins differ by 30 points. The kit ends up below cost on the lowest margin item and the discount lands on the hero product everyone rebuys.',
   'right': 'Price from component cost plus the extra pick and pack, apply the target margin, and check what the bundle replaced by looking at what buyers bought in the ninety days before.',
   'why': 'List price is a marketing number with a margin structure under it, so a uniform percentage off it is a random discount on cost. You catch it by computing margin per SKU inside the bundle and seeing one of them negative or near zero.'},
  {'title': 'Calling a lift from a before and after across a sale',
   'wrong': 'The upsell rail went live on the first of the month, the festive sale started on the fourth, AOV rose 14 percent, and the rail gets the credit. Next month, with the rail still live, AOV falls 6 percent against the inflated base and the rail gets blamed.',
   'right': 'Randomise at customer level, register the sample size and guardrails before launch, keep the offer identical in both arms, and refuse to test a pricing change while a seasonal promotion is running in both arms.',
   'why': 'Before and after comparisons measure the calendar. In production you catch it by asking what else changed in the window, and if the answer includes a campaign, a price change or a site release, the comparison is not evidence.'},
  {'title': 'Computing AOV on placed orders and leaving returns out',
   'wrong': 'AOV is computed from orders as they are placed, the bundle programme pushes the return rate from 14 to 21 percent in the affected category, and the metric keeps climbing while the net revenue line goes flat.',
   'right': 'Net approved returns into the goods value, or report return rate on the same cut as AOV, and alert when AOV rises while contribution per order falls for two consecutive periods.',
   'why': 'A bigger basket contains more items the customer was unsure about, so the returns arrive three weeks later than the order and land in a different report. The check is a four line monthly table of AOV, gross margin rate, return rate and net shipping per order, read together.'},
 ],
 'interview': [
  {'q': 'What is average order value and what does it not tell you?',
   'a': 'Goods revenue after discount, before shipping and tax, divided by the count of non cancelled orders in a window. It does not tell you how many customers there were, how many orders they placed, whether the basket was profitable, or whether the rise came from selling more per order or from losing the customers who bought less. Always read it with the order count and the units and price decomposition beside it.'},
  {'q': 'AOV is up 8 percent and revenue is flat. What do you check first?',
   'a': 'The denominator. If orders fell by roughly the same proportion, the rise is a mix or price effect and the business shrank. Then split units per order against price per unit to see which lever moved, and cut by first order versus repeat, because losing new customers raises AOV mechanically in most catalogues.'},
  {'q': 'How would you set a free shipping threshold?',
   'a': 'Look at the basket value distribution, put the threshold above the median and below the top quartile so a real share of carts are within reach, price paid shipping at or near cost, and compute the incremental result as extra goods margin on orders that crossed, minus freight cost on those orders, minus freight revenue given up on orders that would have cleared anyway. Then recheck after four weeks, because the distribution moves.'},
  {'q': 'Design the data model for bundles so you never oversell a component.',
   'a': 'A bundles table and a bundle_items table with component SKU and quantity per bundle, stock held only at component level, availability computed as the minimum of floor(on_hand divided by quantity) across components, and reservation done by decrementing each component in one transaction that fails if any component has insufficient stock. A bundle row never carries its own stock count.'},
  {'q': 'Why is a marginal tier safer than a flat tier for quantity pricing?',
   'a': 'A flat tier prices every unit at the tier rate, so deep discounts can make three units cheaper than two and customers exploit the inversion. A marginal tier prices each unit in its own band, so the total is monotonic by construction, and the effective discount is transparent at every quantity. Both still need a margin floor check per SKU in the band.'},
  {'q': 'How do you measure whether an upsell widget earned its place?',
   'a': 'Randomise at customer level, keep the offer identical in both arms, and judge on contribution per session rather than AOV: conversion times AOV times margin rate. Add latency to the guardrails, because a widget that slows the cart page can win on AOV and lose on sessions. Record the placement on the order line so the lift is attributable to the slot and not to the campaign.'},
  {'q': 'What is the minimum sample size question you ask before a test?',
   'a': 'What lift do we need to see for this to be worth shipping, what is the standard deviation of order value, and how many orders per arm does that imply at 80 percent power. Then fix the horizon to cover full weeks, register the guardrails, and agree the stopping rule before launch so nobody reads the chart at day nine and calls it.'},
  {'q': 'A PM says AOV rose 12 percent after we added a bundle and asks you to confirm it worked. What is your answer?',
   'a': 'I would ask what else changed in the window and whether the bundle was randomised. Without randomisation I would look at the orders that took the bundle and compare their contribution against a matched cohort, then check the return rate for the bundled SKUs, because a bundle that lifts AOV and returns at 30 percent is a refund programme. If none of that is available I would say the evidence is a before and after and label it as such.'},
  {'q': 'Where does the recommendation service sit in the cart page request path, and what is its budget?',
   'a': 'Off the critical path: the cart renders from its own data, the rail is a reserved slot, and the recommendation call has a hard timeout of around 120 milliseconds with a cached fallback and an empty result as the last resort. The budget is set by the conversion cost of latency, not by what the service can do, and it is enforced with an abort signal rather than a promise that might resolve late.'},
  {'q': 'How do returns change the AOV picture, and how do you handle them in the metric?',
   'a': 'Return rate rises with basket size in most categories, so the items that lift AOV are disproportionately the items that come back. I net approved returns into goods value or report return rate on the same cut as AOV, and I alert when AOV rises while contribution per order falls across two periods. The order and the return also land weeks apart, so the report has to join them by order rather than compare two monthly totals.'},
 ],
 'practice': [
  {'task': 'Build an AOV decomposition report: for a seeded orders table, compute AOV with its order count, units per order and price per unit, cut by first order versus repeat and by basket band, for two consecutive months, and print the four numbers with their direction.',
   'good': 'A single query or a small script whose output makes the story readable in ten seconds: AOV up 6 percent, orders down 9 percent, units per order flat, price per unit up 15 percent, and the repeat cohort carrying all of the gain. The good version refuses to print AOV without the denominator beside it.'},
  {'task': 'Implement bundle pricing and availability: components with stock, bundles with quantities, a sellable count computed as the minimum across components, and a reserve function that fails cleanly when a component runs out. Add a margin check that refuses to save a bundle priced below a target margin.',
   'good': 'Availability recomputed from components rather than stored, reservation in one transaction with a rollback on shortfall, and a test that sets one component to zero and asserts the bundle disappears from the catalogue within the same request. The margin check runs on save and in the test suite, and the error message names the component.'},
  {'task': 'Build a small experiment harness for a cart add-on: customer level assignment, a registered sample size and guardrails, and a report that shows AOV, conversion, contribution per session and cart render p95 for both arms with confidence intervals.',
   'good': 'Assignment stable per customer across sessions, the sample size computed and stored before launch, the report refusing to show a winner when the horizon is short, and a guardrail breach that stops the experiment automatically. The good version also logs the placement on the order line so a later analysis can attribute the lift.'},
 ],
 'next': [
  ['Discount engine', '/skill/discount-engine-system/'],
  ['Order processing', '/skill/order-processing/'],
 ],
}

VIDEOS = {
 'What AOV actually measures': {
  'id': '1q1yjUx3hEA', 'title': 'What is AOV (Average Order Value) & Why it Matters for Your Business',
  'channel': 'Kevin Brkal', 'length': '1:52', 'views': '1,062',
  'why': 'Two minutes, and it does the one thing most AOV videos skip: it defines the metric and separates it from revenue and from profit. Small channel, so treat it as the definition rather than as a strategy video.'},
 'Units per order and price per unit': {
  'id': '7VLbfPNBmK8', 'title': 'How To Increase AOV on your Shopify Ecommerce Store (4 Advanced Strategies)',
  'channel': 'Brendan Gillen', 'length': '10:07', 'views': '6,307',
  'why': 'Four levers worked through with a live store, including bundles and the shipping threshold, which is exactly the split this concept makes between adding units and raising price per unit.'},
 'Bundles, kits and multi-packs': {
  'id': 'eNVlNglxCqU', 'title': 'The Ultimate Guide to Bundles in Shopify',
  'channel': 'Christopher Dodd - Shopify Developer', 'length': '10:23', 'views': '14,045',
  'why': 'The most complete treatment of bundle types I found, including the inventory behaviour when one component runs out, which is the failure this concept spends most of its words on.'},
 'Free shipping thresholds': {
  'id': '00glv7loOIQ', 'title': 'How To Offer Free Shipping WITHOUT Losing Money',
  'channel': 'Ecommerce Alley', 'length': '3:39', 'views': '1,369',
  'why': 'Short and it does the arithmetic rather than the vibes: what the threshold costs in freight and where to place it. Small channel, and the numbers are the reason to watch it.'},
 'Upsell and cross-sell placement': {
  'id': '8BGDyZzMN5k', 'title': 'How To Cross-sell, Upsell, and Downsell in Ecommerce',
  'channel': 'Plytix', 'length': '7:36', 'views': '12,586',
  'why': 'Separates the three offer types and says where each belongs in the funnel, which is the placement question this concept is about. The latency and attribution parts are on this page, not in the video.'},
 'Quantity breaks and tiered pricing': {
  'id': 'AmqwRs5ABaw', 'title': 'How to Create Volume Discounts in Shopify | Quantity Breaks Tutorial',
  'channel': 'Styld Shopify Apps', 'length': '6:14', 'views': '169',
  'why': 'A screen recording of quantity breaks being configured, which is the most concrete thing available on a thin topic. Very small channel, and it shows the setup rather than the margin maths, so the marginal tier function on this page is the part to keep.'},
 'AOV against margin, returns and cash': {
  'id': 'e5r7-KT6mQ0', 'title': 'Ecommerce Contribution Margin Explained',
  'channel': 'LedgerGurus: Ecommerce Accounting Experts', 'length': '3:42', 'views': '3,118',
  'why': 'Contribution margin for an ecommerce order, including the shipping and payment costs people leave out, which is the number that has to sit next to AOV. Accounting framing, and that is the point.'},
 'Testing lift without fooling yourself': {
  'id': 'BmNBxAhatYI', 'title': 'A/B testing - Statistical significance for beginners',
  'channel': 'ABoptimization', 'length': '2:56', 'views': '27,909',
  'why': 'The clearest short explanation of what significance does and does not mean, which is the trap in every AOV test. It does not cover guardrails or sample size planning, and those are in the concept above.'},
}

DIAGRAMS = {"concept": {
 'What AOV actually measures': {
  'svg': chain([
   {"t": "Order lines", "s": "quantity, unit price, line discount", "f": "fails here: the order stores only a total, so nothing can be decomposed later"},
   {"t": "Goods value", "s": "sum of qty times price minus discount", "f": "fails here: shipping and tax are left inside the goods number and AOV is inflated"},
   {"t": "The ratio", "s": "goods value divided by order count", "f": "fails here: the denominator is dropped from the report, so a shrinking business looks like a growing one"},
   {"t": "Decomposition", "s": "units per order and price per unit", "f": "fails here: the two are blended into one number and nobody knows which lever moved"},
   {"t": "The decision", "s": "contribution per session, not AOV alone", "f": "fails here: the team ships the change on AOV and the margin line moves the other way"},
  ]),
  'caption': "How one order becomes a number, and the four places the number stops meaning anything.",
  'steps': steps(
   ("Order lines", "hold the quantity, the unit price and the line discount for every item on the order", "one row per item, with its cost beside it", "the order keeps only a total, so a month later nobody can say whether the basket got wider or more expensive"),
   ("Goods value", "sums quantity times price minus discount, before shipping and before tax", "the numerator of the ratio", "shipping revenue or tax is left inside the goods figure, which inflates AOV and makes it incomparable with last year"),
   ("The ratio", "divides that value by the count of orders that were placed and not cancelled in the window", "a single number with a window attached", "the denominator is left out of the dashboard, so a rise from losing cheap orders reads as growth"),
   ("Decomposition", "splits the ratio into units per order and price per unit, and cuts it by first order, repeat, channel and basket band", "two levers and the segments where each one moved", "the ratio is reported blended, so the team cannot tell whether they added a unit or raised a price, and the two have completely different costs"),
   ("The decision", "multiplies conversion, AOV and margin rate to get contribution per session, and compares that against the control", "a ship or no ship decision", "the change ships on an AOV win while contribution per session falls, and the loss shows up a quarter later with no owner"),
  ),
 },
 'Free shipping thresholds': {
  'svg': chain([
   {"t": "Cart value", "s": "goods after discount", "f": "fails here: the threshold is compared against the value before discount"},
   {"t": "Gap", "s": "threshold minus cart, floored at zero", "f": "fails here: the gap is shown for carts nowhere near the threshold, so nobody acts"},
   {"t": "Pricing function", "s": "one place decides free or paid", "f": "fails here: cart, checkout and invoice each decide for themselves and disagree"},
   {"t": "Freight", "s": "cost by zone against price charged", "f": "fails here: paid shipping is priced below cost, so every paid parcel loses money too"},
   {"t": "Incremental report", "s": "crossed, already cleared, freight given up", "f": "fails here: the report counts all free orders as wins and the giveaway is invisible"},
  ]),
  'caption': "A threshold from cart value to the report that decides whether it stays.",
  'steps': steps(
   ("Cart value", "is the goods value after every discount, because a coupon must not quietly lower the threshold", "a single number the comparison can use", "the threshold is compared against the pre discount subtotal, so a 20 percent coupon gives away freight 20 percent earlier"),
   ("Gap", "is the distance from the cart to the threshold, computed on the server and shown only when it is small enough to act on", "a message and a suggested add on that closes the gap", "the gap is shown on every cart, including ones 800 rupees away, and customers learn to ignore it"),
   ("Pricing function", "decides free or paid once, inside the same function that applies discounts, and stores the decision on the quote", "one answer that the cart, checkout and invoice all reuse", "the cart page decides free shipping in the browser while the invoice decides again on the server, and the two disagree at the worst moment"),
   ("Freight", "compares the zone cost against what the customer pays, on every order, free or not", "the net freight per order", "paid shipping is priced below cost to look competitive, so the store loses on the parcels that are not free as well as the ones that are"),
   ("Incremental report", "splits orders into crossed because of the threshold, would have cleared anyway, and below, then subtracts the freight revenue given up", "the real effect of the programme", "every free order is counted as a win, so the largest cost in the programme, the freight given away on orders that were always going to clear, never appears"),
  ),
 },
}, "company": {
 'A supplements brand and the threshold it could not afford': {
  'svg': chain([
   {"t": "Pricing rule", "s": "threshold at 1,500, coupons applied first", "f": "fails here: the rule is duplicated in the theme and in the backend"},
   {"t": "Cart message", "s": "gap shown on every cart under the threshold", "f": "fails here: the suggested filler is a 199 item with a 120 cost"},
   {"t": "Checkout", "s": "server prices the quote, freight from the rate card", "f": "fails here: the rate card is stale for two zones"},
   {"t": "Fulfilment", "s": "average parcel cost per order", "f": "fails here: the filler item ships in its own box"},
   {"t": "Monthly report", "s": "AOV, freight, contribution per order", "f": "fails here: the report compares AOV to last month and stops there"},
  ]),
  'caption': "The threshold programme end to end, and where the freight cost hides.",
  'steps': steps(
   ("Pricing rule", "lives in one pricing function with the threshold and the coupon order written next to it", "a quote with free or paid freight and the gap", "the same rule is copied into the storefront theme and the backend, the theme is updated first, and the cart shows free shipping the invoice will not honour"),
   ("Cart message", "shows the gap and a filler suggestion only for carts close enough to cross", "a nudge that converts at a measurable rate", "the filler is a low cost accessory added to every cart under the threshold, so the basket grows and the margin per order falls"),
   ("Checkout", "prices the quote on the server and reads freight from a rate card keyed by postal zone", "an amount the customer agrees to", "the rate card is stale for two zones, so the freight charged is below cost on every order shipped there"),
   ("Fulfilment", "records the actual shipping cost per order against the freight charged", "net freight per order, which the report needs", "the filler item ships separately, doubling the parcel count on exactly the orders the programme was meant to improve"),
   ("Monthly report", "reports AOV, gross margin rate, return rate and net freight per order on one line", "a decision to keep, move or drop the threshold", "the report shows AOV and nothing else, so a 7 percent AOV gain against a 12 percent contribution loss is presented as a win"),
  ),
 },
}}

COMPANY = [
 {'title': 'A supplements brand and the threshold it could not afford',
  'context': 'A supplements brand sells about 1,900 orders a month at an average order value of 1,180 rupees, with a hero product that is 40 percent of revenue and a long tail of accessories that carry thin margin. Shipping costs 96 rupees a parcel and is sold at 79. The team launches free shipping at 1,500 with a cart message that shows the gap, and the storefront is Shopify with a Node middleware for pricing, MySQL for orders and a warehouse that ships from one location. Every incident in the following year is one of three: a threshold the theme and the backend disagree about, a filler item that costs more than it adds, or a monthly report that shows AOV and nothing else.',
  'flow': [
   {'step': 'The threshold and the coupon order live in one pricing function, and the quote is stored so the cart page and the invoice cannot disagree.',
    'code': '''// pricing.js, the only place that decides freight
const THRESHOLD = 150_000;   // paise, goods value after discount
function quote(cart) {
  const lineDiscount = cart.lines.reduce((s, l) => s + l.discount, 0);
  const goods = cart.lines.reduce((s, l) => s + l.price * l.qty, 0) - lineDiscount;
  const coupon = bestCoupon(cart, goods);            // applied before the threshold test
  const payable = goods - coupon.amount;
  const free = payable >= THRESHOLD;
  return { goods, coupon: coupon.amount, payable, free, gap: free ? 0 : THRESHOLD - payable };
}''',
    'lang': 'js'},
   {'step': 'The cart message shows the gap only when it is close enough to act on, and the suggestion comes from a category adjacency rule rather than a best seller.',
    'code': '''if (quote.gap > 0 && quote.gap <= 35_000) {
  const filler = await fillerFor(cart.lines, quote.gap);   // cost aware, margin >= 45%
  renderGapMessage(quote.gap, filler);                     // "add X to ship free"
}''',
    'lang': 'js'},
   {'step': 'Freight is priced from a rate card keyed by postal zone, and every order stores what it cost to ship as well as what was charged.',
    'code': '''CREATE TABLE freight_rates (
  zone VARCHAR(16) PRIMARY KEY, cost_paise INT NOT NULL, price_paise INT NOT NULL,
  updated_at DATETIME NOT NULL
);
ALTER TABLE orders
  ADD COLUMN shipping_cost_paise INT NULL,
  ADD COLUMN shipping_paid_paise INT NULL,
  ADD COLUMN crossed_threshold TINYINT NOT NULL DEFAULT 0;''',
    'lang': 'sql'},
   {'step': 'The monthly report reads AOV next to the three numbers that decide whether it was worth it.',
    'code': '''SELECT COUNT(*) AS orders,
       ROUND(AVG(goods_paise) / 100, 2)                                   AS aov,
       ROUND(SUM(shipping_cost_paise - shipping_paid_paise) / 100, 2)     AS net_freight,
       ROUND(SUM(contribution_paise) / 100, 2)                            AS contribution,
       ROUND(AVG(crossed_threshold), 3)                                   AS share_crossed
FROM orders WHERE placed_at >= :from_ts AND placed_at < :to_ts;''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'The theme decided free shipping in the browser while the backend decided it again at checkout, and the two used different values: the theme read the subtotal before the coupon, the backend read it after.',
    'why': 'Two implementations of one pricing rule, shipped by two teams on different schedules. The theme was updated on a Tuesday and the backend on the following Thursday, and for two days every cart with a coupon showed free shipping that the invoice then charged for.',
    'fix': 'One pricing function on the server, called by the cart page through an API, with the quote stored and its id passed to checkout. The theme renders the answer and never computes it. A contract test asserts that the cart page and the invoice produce the same total for twenty seeded carts including coupons.'},
   {'what': 'The filler suggestion pushed a 199 rupee lip balm with a 120 rupee cost into every cart under the threshold, and the return rate on that item was 34 percent because it was bought to hit a number rather than because anyone wanted it.',
    'why': 'The filler was chosen for price, not margin or intent, and the returns were attributed to the item rather than to the programme, so nobody connected them to the threshold.',
    'fix': 'Fillers are ranked by contribution after expected returns and must clear a 45 percent margin floor, the suggestion is limited to carts within 350 rupees of the threshold, and the item is excluded from return rate reporting only when it is flagged as a programme add, with the flag reported separately.'},
   {'what': 'The threshold programme looked like a 7 percent AOV win for two quarters while contribution per order fell 12 percent, because 38 percent of orders already cleared the threshold and now ship free.',
    'why': 'The dashboard reported AOV and revenue, and freight lived in a finance spreadsheet that nobody joined to the order table, so the largest cost of the programme never appeared next to its benefit.',
    'fix': 'Every order now stores its shipping cost and whether it crossed the threshold, and the monthly report prints AOV, gross margin rate, return rate and net freight per order as one table. A threshold change is only accepted with that table attached, before and after.'},
  ],
  'question': 'If 38 percent of your orders already clear the threshold, what does a free shipping programme actually buy you, and how would you price the paid tier so that the orders below the threshold stop subsidising the ones above it?'},
 {'title': 'A homeware retailer and its bundle programme',
  'context': 'A homeware retailer with 640 active SKUs, 22,000 orders a month and a warehouse that picks from bins, launches three bundles to lift a flat average order value of 1,410. The bundles are a bedding set, a kitchen starter kit and a three pack of storage boxes. Orders run through a Node service over MySQL, stock is held at component level, and the catalogue is served from a cache refreshed every five minutes. Their incidents are all one of three: a bundle that oversells because availability was cached, a kit priced under cost on one component, or a bundle that replaced a purchase the customer was going to make anyway.',
  'flow': [
   {'step': 'Bundles are a relation, never a stock row: components hold the stock and the bundle holds quantities.',
    'code': '''CREATE TABLE bundles (
  sku VARCHAR(32) PRIMARY KEY, name VARCHAR(120) NOT NULL, price_paise INT NOT NULL,
  active TINYINT NOT NULL DEFAULT 1
);
CREATE TABLE bundle_items (
  bundle_sku VARCHAR(32) NOT NULL, component_sku VARCHAR(32) NOT NULL,
  qty SMALLINT NOT NULL, PRIMARY KEY (bundle_sku, component_sku)
);''',
    'lang': 'sql'},
   {'step': 'Sellable count is computed from components on every read, and the cache key includes the component version so a stock change invalidates it.',
    'code': '''SELECT b.sku, MIN(FLOOR(s.on_hand / bi.qty)) AS sellable
FROM bundles b
JOIN bundle_items bi ON bi.bundle_sku = b.sku
JOIN stock s ON s.sku = bi.component_sku
WHERE b.active = 1
GROUP BY b.sku;''',
    'lang': 'sql'},
   {'step': 'Reserving a bundle takes stock off every component in one transaction, and a shortfall rolls the whole thing back.',
    'code': '''BEGIN;
UPDATE stock s SET on_hand = on_hand - bi.qty
FROM bundle_items bi
WHERE bi.bundle_sku = :bundle AND s.sku = bi.component_sku AND s.on_hand >= bi.qty;
-- expected rowcount = component count; anything less means ROLLBACK and a 409
COMMIT;''',
    'lang': 'sql'},
   {'step': 'The price is checked against cost on save, and the check refuses to store a bundle below the margin floor.',
    'code': '''const cost = components.reduce((s, c) => s + c.cost * c.qty, 0) + pickCost(components.length);
const margin = (bundle.price - cost) / bundle.price;
if (margin < 0.35) throw new Error(`bundle ${bundle.sku} margin ${margin.toFixed(3)} below floor`);''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'The bedding bundle kept selling after the fitted sheet component ran out, because the catalogue cache held a sellable count for five minutes and the checkout did not re-check the component.',
    'why': 'Availability was cached as a number instead of derived, and the reserve step trusted the cached number rather than the conditional update. The five minute window was enough to sell 90 bundles that could not ship.',
    'fix': 'The reserve step decrements components with a conditional update and fails on a shortfall, so the cache can be wrong without selling anything. The cache key now carries a stock version, and an order that fails reservation returns a clear out of stock message with a substitute suggestion.'},
   {'what': 'The kitchen starter kit was priced at 15 percent off the sum of list prices, and one component had a 12 percent margin to begin with, so the kit sold below cost on every unit for six weeks.',
    'why': 'The discount was computed against list price, which carries no information about cost, and no check compared the resulting price to the component cost. The margin report was monthly and by category, so a single SKU inside a bundle was invisible.',
    'fix': 'Bundle prices are computed from cost with a pick cost allowance and a margin floor enforced at save time and in the test suite, and the margin report is per SKU with bundle components expanded, so a component inside a kit can no longer hide.'},
   {'what': 'The bedding bundle was taken by customers who had bought the same sheets alone three weeks earlier, and the programme lifted AOV by 9 percent while contribution per order fell 3 percent.',
    'why': 'The bundle contained the hero product that customers already rebought, so it discounted a purchase that was going to happen. There was no holdout, so the cannibalisation was invisible until a cohort analysis six weeks later.',
    'fix': 'The bundle was rebuilt around slow moving complements and the hero product was removed, with a 10 percent customer level holdout running for six weeks before any rollout decision. Contribution per order, not AOV, is the metric the programme is judged on.'},
  ],
  'question': 'How would you decide whether a bundle is adding a unit to a basket or discounting a purchase the customer was already going to make, using only data you already store?'},
]

PROJECTS = [
 {'title': 'An AOV report that refuses to lie',
  'brief': 'Build a small reporting service over a seeded orders and order_items table that computes AOV with its denominator, decomposes it into units per order and price per unit, and cuts it by first order versus repeat, by channel and by basket band. Make it print the four line contribution table next to the ratio, and make it fail loudly if a caller asks for AOV without a window.',
  'time': '4 hours',
  'stack': 'Postgres 16, Python 3.12 with psycopg, a seed script that generates 90 days of orders with realistic basket shapes',
  'steps': [
   {'text': 'Write the seed first, with three customer types: one item repeat buyers, two to three item baskets, and a rare large basket. Make the mix shift across the 90 days so there is something to detect.',
    'code': '''# seed.py
for day in range(90):
    mix = "single" if day < 45 else "multi"        # the mix shift the report must show
    orders = 60 if mix == "single" else 45         # fewer orders, bigger baskets
    for _ in range(orders):
        write_order(random_basket(mix), day)''',
    'lang': 'python'},
   {'text': 'Write one query that returns the ratio, the denominator and the decomposition for a window, and a second that returns the contribution table. No endpoint may return the first without the second.',
    'code': '''-- aov_window.sql
SELECT COUNT(*) AS orders,
       ROUND(SUM(goods) / COUNT(*), 2)              AS aov,
       ROUND(SUM(units)::numeric / COUNT(*), 2)     AS units_per_order,
       ROUND(SUM(goods) / SUM(units), 2)            AS price_per_unit
FROM (SELECT o.id, SUM(oi.qty * oi.price - oi.discount) AS goods, SUM(oi.qty) AS units
      FROM orders o JOIN order_items oi ON oi.order_id = o.id
      WHERE o.placed_at >= %(from_ts)s AND o.placed_at < %(to_ts)s
      GROUP BY o.id) w;''',
    'lang': 'sql'},
   {'text': 'Add the guard: the endpoint rejects a request with no window, and the response carries a warning field when AOV rises while orders fall.',
    'code': '''if not (from_ts and to_ts):
    raise HTTPError(400, "aov requires an explicit window")
if aov_delta > 0 and orders_delta < 0:
    payload["warning"] = "ratio up, denominator down: check mix before celebrating"''',
    'lang': 'python'},
  ],
  'done': [
   'A CLI and a JSON endpoint that both return orders, AOV, units per order, price per unit and the contribution table',
   'A seeded 90 day dataset where the second half has fewer orders and a higher AOV, and the report says so in one line',
   'A test that fails if anyone adds an endpoint returning AOV alone',
  ],
  'learn': 'A ratio is only useful with its denominator attached, and the cheapest way to enforce that is to make the API incapable of returning one without the other.'},
 {'title': 'A bundle catalogue with component stock',
  'brief': 'Build bundles as a relation over components with a sellable count derived from stock, a reservation that fails cleanly, and a price check that refuses to save a bundle below a margin floor. Then break it on purpose: run concurrent checkouts against the last unit of a component and prove the count never goes negative.',
  'time': '6 hours',
  'stack': 'Node 22, MySQL 8, a small load script, Vitest',
  'steps': [
   {'text': 'Model bundles and components with stock only at component level, and expose a sellable count as a view rather than a column.',
    'code': '''CREATE VIEW bundle_sellable AS
SELECT b.sku, MIN(FLOOR(s.on_hand / bi.qty)) AS sellable
FROM bundles b
JOIN bundle_items bi ON bi.bundle_sku = b.sku
JOIN stock s ON s.sku = bi.component_sku
WHERE b.active = 1
GROUP BY b.sku;''',
    'lang': 'sql'},
   {'text': 'Reserve in one transaction with a conditional update, and treat a rowcount shortfall as out of stock rather than as an error to retry.',
    'code': '''const [res] = await conn.query(
  `UPDATE stock s JOIN bundle_items bi ON bi.component_sku = s.sku
   SET s.on_hand = s.on_hand - bi.qty
   WHERE bi.bundle_sku = ? AND s.on_hand >= bi.qty`, [sku]);
if (res.affectedRows !== componentCount) { await conn.rollback(); return { ok: false, reason: 'component_short' }; }''',
    'lang': 'js'},
   {'text': 'Fire 50 concurrent reservations against a bundle with two units of headroom and assert exactly two succeed and the stock never goes below zero.',
    'code': '''const results = await Promise.all(Array.from({ length: 50 }, () => reserve('KIT-BED', 1)));
assert.equal(results.filter(r => r.ok).length, 2);
const [{ on_hand }] = await q('SELECT on_hand FROM stock WHERE sku = ?', ['SHEET-FITTED']);
assert.ok(on_hand >= 0);''',
    'lang': 'js'},
  ],
  'done': [
   'A bundle API where availability is always derived, never stored, and a stock change shows up on the next read',
   'A concurrency test proving the last unit cannot be oversold, with the component that blocked the reservation named in the response',
   'A price check that refuses to save a bundle below a 35 percent margin and prints the component that caused it',
  ],
  'learn': 'Bundles look like products and behave like foreign keys. Every bug in a bundle programme is a place where the code treated the bundle as if it had its own stock.'},
 {'title': 'A cart add-on experiment harness with guardrails',
  'brief': 'Build the smallest honest experiment system for a cart add-on: customer level assignment, a registered sample size and horizon, guardrails on conversion and contribution per session, and a report that refuses to declare a winner before the horizon. Then run it against a simulated store where the add-on lifts AOV and hurts conversion, and check that it says no.',
  'time': '5 hours',
  'stack': 'Python 3.12 with FastAPI, SQLite, numpy for the simulation, a static HTML report',
  'steps': [
   {'text': 'Assign at customer level with a stable hash so the same person sees the same arm across sessions, and store the assignment with the order.',
    'code': '''def arm_for(customer_id: str, experiment: str, split: float = 0.5) -> str:
    h = hashlib.sha256(f"{experiment}:{customer_id}".encode()).hexdigest()
    return "treatment" if (int(h[:8], 16) % 10_000) / 10_000 < split else "control"''',
    'lang': 'python'},
   {'text': 'Register the sample size and the guardrails before the experiment can start, and refuse to start without them.',
    'code': '''EXPERIMENT = {
  "name": "cart_addon_v1",
  "primary": "contribution_per_session",
  "guardrails": ["conversion", "cart_p95_ms"],
  "orders_needed_per_arm": orders_needed(1180, 640, 60),
  "horizon_days": 14,
}''',
    'lang': 'python'},
   {'text': 'Simulate the store with the add-on lifting AOV 7 percent and conversion falling 3 percent, and make the report read the guardrail before the primary metric.',
    'code': '''sim = run_simulation(aov_lift=0.07, conversion_delta=-0.03, days=14)
verdict = "no ship" if sim.guardrail_breached("conversion") else "review"
print(sim.table(), verdict)      # AOV up, contribution per session down, guardrail breached''',
    'lang': 'python'},
  ],
  'done': [
   'An assignment service that is stable per customer and stored on every order',
   'A report showing primary and guardrail metrics with confidence intervals and a verdict that can say no',
   'A simulation that proves the harness catches an AOV win that costs money',
  ],
  'learn': 'The value of an experiment system is not the p value. It is the registered horizon and the guardrail that stop a team from shipping a ratio win that loses money.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "practical", "system design", "fundamentals",
 "practical", "practical", "debugging", "system design", "debugging"]

# the standard interview concepts the eight above do not cover
PAGE['concepts'] += [
 {'name': 'Subscriptions and replenishment',
  'body': "A subscription breaks AOV as a metric, because the order the customer placed is not the decision the customer made. A subscriber who takes 200 grams of coffee every fortnight has an order value of maybe 600 and a monthly value of 1,300, and a business that reports only AOV will read a subscription programme as a downgrade. Report two numbers instead: value per delivery and value per customer per month, plus the share of revenue that is recurring. The second thing subscriptions change is the discount. A subscribe-and-save rate is a permanent margin cost, not a promotion, and the break-even is churn: a 10 percent discount on a customer who stays 18 months is cheaper than the same discount on a customer who cancels after two deliveries, and most programmes only measure the first. Replenishment timing is the third. A predicted next-order date is only as good as the consumption data behind it, and a customer who runs out is a customer who buys the competitor this week, so ask for consumption, allow a skip, and never make cancelling harder than subscribing.",
  'code': r'''-- value per customer per month, not per order, with the churn that decides it
WITH subs AS (
  SELECT customer_id,
         MIN(placed_at) AS started_at,
         MAX(placed_at) AS last_at,
         COUNT(*)       AS deliveries,
         SUM(goods)     AS goods
  FROM orders
  WHERE subscription_id IS NOT NULL AND status = 'fulfilled'
  GROUP BY customer_id
)
SELECT COUNT(*)                                                      AS subscribers,
       ROUND(AVG(goods / deliveries), 2)                             AS value_per_delivery,
       ROUND(AVG(goods / GREATEST(1, EXTRACT(MONTH FROM AGE(last_at, started_at)))), 2)
                                                                     AS value_per_month,
       ROUND(100.0 * COUNT(*) FILTER (WHERE last_at < now() - interval '60 days')
             / COUNT(*), 1)                                          AS churned_pct
FROM subs;''',
  'lang': 'sql'},
 {'name': 'The LTV and AOV trade-off',
  'body': "AOV and lifetime value pull in opposite directions more often than the growth deck admits. The levers that raise AOV, bundles, quantity breaks, thresholds and paid shipping, all raise the cost of the first order, and the first order is where a new customer decides whether to come back. A store that pushes a 4,000 rupee first basket gets a better AOV and a worse second-order rate, and the second-order rate is where the profit is, because the first order pays for acquisition and the rest pays for the business. The way to see it is cohort revenue over a fixed window, not AOV by month: take the customers acquired in a month, follow their contribution for six or twelve months, and compare cohorts against each other rather than comparing one cohort with itself over time. The other half is payback. If the first order now costs the customer 40 percent more, the acquisition cost a channel can bear falls, and a campaign that looked fine at 300 CAC is not fine at 220. Report payback months next to AOV and the argument settles itself with numbers instead of taste.",
  'code': r'''# cohort contribution over 12 months: the number AOV cannot show you
import pandas as pd

orders = pd.read_sql("""
  SELECT o.customer_id,
         date_trunc('month', c.first_order_at) AS cohort,
         o.placed_at,
         SUM(oi.qty * oi.unit_price - oi.line_discount) AS goods,
         SUM(oi.qty * oi.unit_cost)                     AS cogs
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.id
  JOIN customers c    ON c.id = o.customer_id
  WHERE o.status = 'fulfilled'
  GROUP BY 1, 2, 3
""", con=db)

orders["margin"] = orders.goods - orders.cogs
orders["month_n"] = ((orders.placed_at - orders.cohort) / pd.Timedelta(days=30)).round().astype(int)

cohort = (orders[orders.month_n.between(0, 11)]
          .pivot_table(index="cohort", columns="month_n", values="margin", aggfunc="sum")
          .fillna(0))
print(cohort.cumsum(axis=1).round(0))     # cumulative margin per cohort, month 0 to 11''',
  'lang': 'python'},
 {'name': 'Cart abandonment',
  'body': "Most carts are abandoned, and most of the reasons sit in the checkout rather than in the customer. The measurement comes first: abandonment is not one number but a funnel, so instrument each step, cart view, address, shipping method, payment, confirmation, and compare the drop between them. A cliff at the shipping step is a shipping price problem. A cliff at the account step is a forced registration problem. A cliff at payment is often a card that failed silently, which is the worst one, because the customer believes they ordered. The recovery email is the visible half and the easier half to get wrong: send it once within the hour and once the next day, include the cart, and keep a holdout group that gets nothing, or you will book revenue that would have happened anyway as recovery revenue. The structural fixes are worth more than the emails. Show shipping cost and the delivery date before checkout, allow guest checkout, keep the form to the fields you actually use, offer the wallet the market uses, and never time out a session in the middle of a payment.",
  'code': r'''-- the funnel, step by step, so the cliff is visible
WITH events AS (
  SELECT session_id,
         MAX(CASE WHEN step = 'cart_view'    THEN 1 ELSE 0 END) AS viewed,
         MAX(CASE WHEN step = 'address'      THEN 1 ELSE 0 END) AS addressed,
         MAX(CASE WHEN step = 'shipping'     THEN 1 ELSE 0 END) AS chose_shipping,
         MAX(CASE WHEN step = 'payment'      THEN 1 ELSE 0 END) AS paid,
         MAX(CASE WHEN step = 'confirmation' THEN 1 ELSE 0 END) AS confirmed
  FROM checkout_events
  WHERE ts >= now() - interval '30 days'
  GROUP BY session_id
)
SELECT COUNT(*) FILTER (WHERE viewed)                                        AS carts,
       ROUND(100.0 * COUNT(*) FILTER (WHERE addressed) / NULLIF(COUNT(*) FILTER (WHERE viewed), 0), 1)
                                                                             AS pct_address,
       ROUND(100.0 * COUNT(*) FILTER (WHERE chose_shipping) / NULLIF(COUNT(*) FILTER (WHERE addressed), 0), 1)
                                                                             AS pct_shipping,
       ROUND(100.0 * COUNT(*) FILTER (WHERE confirmed) / NULLIF(COUNT(*) FILTER (WHERE viewed), 0), 1)
                                                                             AS pct_done
FROM events;''',
  'lang': 'sql'},
 {'name': 'Pricing psychology: anchoring and the decoy',
  'body': "Three effects are real enough to plan around and small enough to be oversold. Anchoring: the first price a customer sees shifts what the next one feels like, so an assortment ordered from expensive to cheap makes the middle item look reasonable, and a struck-through original price makes the current one look like a decision. Decoy: a third option that is clearly worse than the one you want to sell makes that option easier to choose, which is why the largest size is often priced just above the middle one. Framing: the same price described per day, per use or per month feels different, and the per-unit price is the honest version that also happens to sell multi-packs. What to be careful about. These effects are measured on averages and evaporate for a customer who already knows the market, they decay as customers learn the pattern, and several are regulated where a reference price has to be a genuine previous price. Test them, keep the test honest with a control, and never let a pricing trick substitute for a product that is worth the money.",
  'code': r'''// three options, one deliberately dominated, so the middle one is easy to choose
const PLANS = [
  { id: 'basic',     price: 49900, seats: 3,  api: false, label: 'Basic' },
  { id: 'team',      price: 99900, seats: 10, api: true,  label: 'Team' },        // the target
  { id: 'team-lite', price: 94900, seats: 3,  api: false, label: 'Team Lite' },   // decoy
];

// per-unit framing computed from the price, so the copy cannot drift from the number
function display(plan) {
  const perSeat = Math.round(plan.price / plan.seats);
  return {
    headline: `${(plan.price / 100).toFixed(0)}/mo`,
    perSeat: `${(perSeat / 100).toFixed(0)} per seat`,
    upsell: plan.id === 'team'
      ? `${plan.seats - 3} more seats and the API for ${((plan.price - 94900) / 100).toFixed(0)} more`
      : null,
  };
}

console.log(PLANS.map((p) => ({ ...p, ...display(p) })));''',
  'lang': 'js'},
 {'name': 'Gift with purchase',
  'body': "A gift with purchase is a threshold with a product attached, and it works for a reason a discount does not: the customer values the gift at its retail price while you pay its cost, so a gift worth 500 that costs you 120 buys more behaviour than a 120 discount. Four rules keep it from becoming a quiet loss. The gift belongs to the order, not the line, so a partial return does not leave the customer holding a free item they no longer qualified for; decide up front whether a return below the threshold claws the gift back, and put that in the terms. The gift SKU needs its own inventory and its own reorder point, because a promotion that runs out of gifts mid-campaign is a support queue. The cost has to enter the margin calculation at cost, not at the retail value the marketing slide uses. And the incrementality check is the same as any threshold: compare customers who crossed it against a matched group who did not see the offer, and look at contribution rather than orders. A gift that lifts AOV and cuts contribution per session is a campaign you ran for the screenshot.",
  'code': r'''-- gift eligibility and its true cost, computed at order time
WITH basket AS (
  SELECT o.id AS order_id,
         SUM(oi.qty * oi.unit_price - oi.line_discount) AS goods
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.id
  WHERE o.placed_at >= now() - interval '7 days'
  GROUP BY o.id
)
SELECT b.order_id,
       b.goods,
       CASE WHEN b.goods >= 2500 THEN 'tote-bag' END                  AS gift_sku,
       COALESCE(g.cost, 0)                                            AS gift_cost,
       ROUND(100.0 * COALESCE(g.cost, 0) / NULLIF(b.goods, 0), 2)     AS gift_pct_of_basket
FROM basket b
LEFT JOIN sku_costs g ON g.sku = 'tote-bag'
WHERE b.goods >= 2000
ORDER BY b.goods DESC
LIMIT 50;''',
  'lang': 'sql'},
 {'name': 'Loyalty and rewards',
  'body': "A points programme is a discount with a delay, and the delay is the only thing that makes it different from cutting prices. Three design choices decide whether it pays. What earns points: revenue earns points for big baskets, which raises AOV and rewards the customers who were already spending, while frequency or category breadth earns points for the behaviour you actually want to change. What the tiers gate: free shipping and early access cost you less than a percentage off and feel like status, which is the point of a tier. And what the liability is: every point issued is a future obligation, so finance needs an outstanding balance and a breakage estimate, and a programme that quietly issues 4 percent of revenue in points has given away 4 percent of revenue whether or not anyone redeems. The measurement that matters is incremental behaviour, and the only way to see it is a holdout: enrol a random slice, compare their contribution and repeat rate against an equivalent slice that was never offered the programme, and report the difference. Most programmes look successful on redemption rates and have never been tested that way.",
  'code': r'''# points issued, redeemed and outstanding: the liability finance needs
import pandas as pd

ledger = pd.read_sql("""
  SELECT date_trunc('month', ts)                     AS month,
         SUM(points) FILTER (WHERE kind = 'earn')     AS issued,
         -SUM(points) FILTER (WHERE kind = 'redeem')  AS redeemed,
         -SUM(points) FILTER (WHERE kind = 'expire')  AS expired
  FROM loyalty_ledger
  WHERE ts >= now() - interval '12 months'
  GROUP BY 1
  ORDER BY 1
""", con=db)

ledger["outstanding"] = (ledger.issued - ledger.redeemed - ledger.expired).cumsum()
ledger["breakage_pct"] = (1 - ledger.redeemed / ledger.issued).round(3) * 100
ledger["liability"] = (ledger.outstanding * 0.01).round(2)     # 100 points = 1 unit of value

print(ledger.tail(12).to_string(index=False))
print("outstanding liability:", ledger.liability.iloc[-1])''',
  'lang': 'python'},
]
