# -*- coding: utf-8 -*-
"""Deep page: Google Analytics."""

from diagrams import chain, steps

PAGE = {
 'title': 'Google Analytics',
 'standfirst': 'Google Analytics 4 is a collection pipeline with a reporting interface bolted on top, and almost every number that looks wrong is wrong because of how it was collected. Events arrive from a browser that may be blocking scripts, a session is stitched from an identity that may have changed, and the report you are reading may be thresholded or sampled. This page is about the pipeline: what gets recorded, what gets lost, and how to prove a number before you make a decision with it.',
 'what': {
  'plain': 'GA4 records events. Every interaction is one event with a name, a set of parameters, and a timestamp, tied to a user and a session by identifiers the library manages. Reports are built from those events by grouping, filtering and joining them, which means the report is only as good as the events underneath it. The engineering work is to define the events you need, send them reliably, make them idempotent, and reconcile the totals against a system you trust, such as your order table.',
  'picture': 'A subscription box sends a purchase event from the thank you page. The customer refreshes the page, the event fires again, and the month shows 4,120 purchases against 3,880 orders. Marketing reports a 6 percent conversion lift that is really a refresh. Then the ad blocker numbers arrive: 31 percent of mobile visitors never loaded the tag at all, so the channel that sends the most mobile traffic looks like it converts worst. Two separate problems, both invisible in the interface.',
  'aside': 'In an interview the question is usually about trust: how would you know a number is right. The answer that lands is reconciliation, not configuration. You take a number you can verify from another system and you make the two agree, or you explain the gap in writing.',
 },
 'why': {
  'problem': 'Analytics is a reporting system whose failures are silent and whose defaults are opinionated. A missing event looks like a page that nobody visits. A duplicated event looks like growth. Thresholding removes rows to protect privacy and does not tell you which rows. Sampling gives you an estimate labelled as a total. None of these throws an error, and all of them survive into a deck that somebody makes a budget decision from.',
  'before': 'Universal Analytics counted sessions and pageviews as first class objects, and a pageview was a reliable proxy for interest. GA4 replaced that with events and made everything else a derived property, which is more flexible and much easier to get wrong: a funnel step is now an event you have to define and send, and if the definition drifts between releases, the funnel quietly changes shape without anyone editing it.',
  'aside': 'There is a reason this belongs on an engineering page rather than a marketing one. The three fixes with the largest effect are all code: an idempotent purchase event keyed by order id, a server side collection path that a blocker cannot remove, and a warehouse export that lets you compute the truth yourself. None of them is a setting in the interface.',
 },
 'concepts': [
  {'name': 'What GA4 records',
   'body': 'Everything in GA4 is an event: a name, a timestamp, a set of parameters, and the identifiers of the user and session it belongs to. Some events are collected automatically, like page_view, scroll and session_start. Some are recommended by name so that Google can build reports from them, such as view_item, add_to_cart, begin_checkout and purchase. The rest are yours to name and define, and the naming is a schema decision that outlives the person who made it. Three rules keep it usable. Use snake_case and the recommended names where one exists, because a custom event called Purchase will not populate the ecommerce reports. Keep the parameter set small and stable, because each parameter is a column you will query for years and a change to its meaning breaks every report that used it. And record the same event the same way from every surface, so web and app do not disagree about what add_to_cart means. Scope matters too: an event parameter describes that one event, a user property describes the person and persists, and confusing the two is how a landing page ends up attributed to every later event a person ever fires.',
   'code': '''// one event, one meaning, sent the same way from every surface
gtag("event", "add_to_cart", {
  currency: "INR",
  value: 1890,                       // major units for the value parameter
  items: [{ item_id: "LN-SHIRT-M", item_name: "Linen shirt", price: 1890, quantity: 1 }],
  placement: "pdp_sticky",           // our own parameter: where the button was
});

// and the user property, which persists rather than describing one event
gtag("set", "user_properties", { plan: "annual", signup_month: "2026-11" });''',
   'lang': 'js'},
  {'name': 'Property setup and data streams',
   'body': 'The settings that decide whether the data is comparable are set once and then forgotten, which is why they cause years of quiet confusion. Time zone and currency decide what a day means and how revenue is summed, and a property set to Pacific time reports a different day boundary than a warehouse in IST, so month end never matches. Internal traffic filters keep your own staff and your staging environment out of the numbers, and they only work if the office IPs are current. Unwanted referrals stop payment providers and third party checkout domains from stealing attribution, and the list has to include every domain in your checkout chain or the provider becomes your biggest channel. Cross domain measurement is the same problem in a different form: if a customer moves from shop.example.com to pay.example.com and back, the session breaks into two unless both are configured as one stream. And the retention setting decides how far back you can look, which is a decision you cannot revisit later. Write these into a runbook, because they are not versioned anywhere else and a new property created in a hurry will not have them.',
   'code': '''# the settings worth asserting, because a new property silently defaults
# timezone: Asia/Kolkata, currency: INR, retention: 14 months
# internal traffic: office CIDR + staging hostnames, filter active
# unwanted referrals: razorpay.com, payu.in, shiprocket.com, your own checkout host
# cross domain: shop.example.com + pay.example.com in one stream

# and the assertion in the warehouse, which catches a wrong setting within a day
-- SELECT COUNT(*) FILTER (WHERE DATE(event_timestamp, 'Asia/Kolkata') <> report_date) AS day_boundary_mismatches
-- FROM events WHERE event_date = CURRENT_DATE() - 1;''',
   'lang': 'text'},
  {'name': 'Attribution: who gets the credit',
   'body': 'Attribution is the rule that decides which marketing touch gets credited for a conversion, and every rule is a choice with a bias. GA4 defaults to a data driven model for most conversions, with a last click fallback while the model is learning, and it offers first click, linear, position based and last non direct. The one that matters most in practice is last non direct, because it stops direct traffic from absorbing credit: a customer who sees an ad, then types your URL, converts in a session recorded as direct, and under pure last click the ad gets nothing. The reports also apply a channel grouping that you can edit, and the default grouping has quirks: a paid social click with a broken UTM lands in referral, and an email with no UTM lands in direct. The fix is not to argue about models but to own the input: a consistent UTM taxonomy, one naming convention per channel, and a check that flags sessions whose source looks wrong. Then measure the model against a holdout, because attribution explains a conversion after the fact and does not prove the spend caused it.',
   'code': '''# one UTM taxonomy, enforced at the source rather than in a spreadsheet
def campaign_url(base, channel, campaign, content=None):
    q = {"utm_source": channel, "utm_medium": MEDIUM[channel], "utm_campaign": campaign}
    if content: q["utm_content"] = content
    return f"{base}?{urlencode(q)}"

MEDIUM = {"google_ads": "cpc", "meta_ads": "paid_social", "newsletter": "email", "affiliate": "affiliate"}

# and the audit that finds sessions with a source the channel grouping cannot use
-- SELECT traffic_source.source, traffic_source.medium, COUNT(*) AS sessions
-- FROM sessions WHERE session_date >= :from_date
-- GROUP BY 1, 2 ORDER BY sessions DESC LIMIT 30;''',
   'lang': 'python'},
  {'name': 'Client side versus server side collection',
   'body': 'A browser tag is a script, and a script can be blocked. Ad blockers, privacy browsers and tracking prevention remove a measurable share of client side collection, and the share is not random: it is highest among exactly the users who convert well on some sites. Consent is the other filter: with consent denied, GA4 sends cookieless pings that support modelled conversions and no user level detail. Server side collection moves the send off the browser: the browser talks to your own endpoint on your own domain, and your server forwards to Google through the Measurement Protocol or a server side GTM container. That survives most blockers because the request looks like a first party call, and it lets you enrich events with data the browser never had, like the order total from your database. The cost is that you now own the deduplication: a purchase sent from both the browser and the server counts twice unless both carry the same transaction_id, and events need a stable client_id or user_id to stitch sessions. Do not move everything: page views are cheap in the browser, and the events worth protecting are the ones that feed money reports.',
   'code': '''# server side purchase, idempotent on the order id, with the same client_id
import requests, time, uuid

def send_purchase(order, client_id):
    payload = {
      "client_id": client_id,
      "events": [{
        "name": "purchase",
        "params": {
          "transaction_id": order["id"],          # the dedupe key, same value as the browser
          "currency": "INR",
          "value": order["total_paise"] / 100,
          "items": [{"item_id": l["sku"], "price": l["price_paise"] / 100, "quantity": l["qty"]}
                    for l in order["lines"]],
          "engagement_time_msec": 1,
        },
        "timestamp_micros": int(time.time() * 1_000_000),
      }],
    }
    r = requests.post(f"https://www.google-analytics.com/mp/collect?measurement_id={MID}&api_secret={SECRET}",
                      json=payload, timeout=5)
    return r.status_code == 204''',
   'lang': 'python'},
  {'name': 'Funnels and the events you must not miss',
   'body': 'A funnel in GA4 is a sequence of events, and its shape depends entirely on whether those events exist and fire in the right order. The ecommerce set is the one that matters: view_item_list, view_item, add_to_cart, remove_from_cart, begin_checkout, add_payment_info, purchase. Each has required parameters, and the required ones are the ones reports use: currency and value on every money event, item_id and quantity in the items array. Two failures account for most broken funnels. The first is a missing step: begin_checkout never fires because the checkout is a separate app with its own tag setup, so the funnel shows a cliff between cart and purchase that is an instrumentation gap, not a customer behaviour. The second is a duplicated step: purchase fires on the confirmation page, which reloads, and the count exceeds the order count. Both are fixed in code and both are caught by a comparison against an order table rather than by looking at the funnel. Build the funnel from events you can verify, and put the order count next to the purchase count on the same report so a divergence is visible the day it appears.',
   'code': '''// the ecommerce events, in order, each with the parameters the reports need
gtag("event", "view_item", { currency, value, items: [item] });
gtag("event", "add_to_cart", { currency, value, items: [item] });
gtag("event", "begin_checkout", { currency, value, coupon, items });
gtag("event", "add_payment_info", { currency, value, payment_type, items });
gtag("event", "purchase", { transaction_id, currency, value, tax, shipping, coupon, items });

// and the check that a purchase is counted once, from the warehouse side
-- SELECT event_date, COUNT(DISTINCT transaction_id) AS ga_purchases,
--        (SELECT COUNT(*) FROM orders WHERE DATE(placed_at) = event_date) AS real_orders
-- FROM purchases GROUP BY event_date ORDER BY event_date DESC;''',
   'lang': 'js'},
  {'name': 'Thresholds, sampling and data quality',
   'body': 'Three mechanisms quietly change what a report contains. Thresholding removes rows when a segment could identify individuals, which happens when demographics or signals are enabled and the segment is small, and the report then shows a smaller total with no warning beyond a small icon. The (other) row appears when a dimension has more distinct values than the cardinality limit, so the long tail of page titles or query strings collapses into one bucket that you cannot drill into. Sampling applies to explorations over large date ranges and to some standard reports, and it gives you an estimate: the number is directionally useful and not a total to reconcile against finance. Data freshness is the fourth: standard reports update within a day, and intraday data is incomplete by design, so a report read at 9am on a Monday will not include Sunday night. The practical response is to state the quality on the report, use the warehouse export when you need exact numbers, and treat any small segment with a threshold warning as a signal to go to BigQuery rather than to interpret it. Cardinality is the one you can control: keep custom dimension values bounded, and never send a URL with an id in it as a dimension value.',
   'code': '''# what to check before trusting a segment
# 1. thresholding: look for the icon, or compare the total against the warehouse
# 2. (other): list the top values of the dimension and see if "(other)" is large
# 3. sampling: the exploration header says the sample size
# 4. freshness: intraday data is partial

-- in BigQuery there is no thresholding, which is the reason to export
SELECT event_date, COUNT(*) AS events, COUNT(DISTINCT user_pseudo_id) AS users
FROM `project.analytics_123456789.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20261101' AND '20261130'
GROUP BY event_date ORDER BY event_date;''',
   'lang': 'sql'},
  {'name': 'GA4 versus the warehouse',
   'body': 'The BigQuery export is the difference between reading a report and owning the data. It gives you every event, with no thresholding and no sampling, in a table partitioned by day, and it lets you join analytics to orders, refunds and ad spend in one query. The cost is that the schema is nested: event parameters arrive as repeated key and value records, so every query needs an unnest, and the value column is typed by which of the typed columns is populated, which is why a numeric parameter can arrive as a string if the library sent it as one. Two other details decide whether the export reconciles: user_pseudo_id is the cookie level identity and changes when a cookie is cleared, and the session id is a parameter on each event rather than a column. Write a small view that flattens events, sessions and items once, and query the view forever, because every analyst who writes the unnest themselves will write it slightly differently and the numbers will disagree. Then reconcile monthly against the order table and publish the gap, which is usually a low single digit percentage explained by consent, blockers and clock skew.',
   'code': '''-- one flattening view, so nobody writes the unnest differently
CREATE OR REPLACE VIEW analytics.events_flat AS
SELECT
  PARSE_DATE('%Y%m%d', event_date) AS day,
  event_timestamp,
  event_name,
  user_pseudo_id,
  (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
  (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'transaction_id') AS transaction_id,
  (SELECT value.double_value FROM UNNEST(event_params) WHERE key = 'value') AS value,
  traffic_source.source AS source,
  traffic_source.medium AS medium,
  device.category AS device
FROM `project.analytics_123456789.events_*`
WHERE _TABLE_SUFFIX >= FORMAT_DATE('%Y%m%d', DATE_SUB(CURRENT_DATE(), INTERVAL 400 DAY));''',
   'lang': 'sql'},
  {'name': 'Reports people actually use',
   'body': 'Most GA4 properties have a dashboard nobody reads and a question that gets asked every Monday. The question is usually some form of where did the revenue come from and what did it cost, and the answer needs four things on one page: sessions, conversion rate, revenue and revenue per session, cut by the channel that acquired the session and by the landing page it landed on. Those four numbers turn a traffic report into a decision, because a channel with 40,000 sessions and a 0.2 percent conversion rate is a different conversation from one with 4,000 sessions and 4 percent, and the interface will happily show you neither. Build the report in the warehouse, not in the interface, because you will want to join ad spend, refunds and margin, and the interface cannot. Then keep the report small: one page per question, with the date range and the data lag printed on it, and a definition for every metric so two people reading it do not compute conversion differently. The reports worth keeping are landing page performance, channel performance against spend, checkout funnel by device, and a weekly new versus returning split.',
   'code': '''-- the one report that answers the Monday question
SELECT s.source, s.medium,
       COUNT(*)                                              AS sessions,
       COUNTIF(s.converted)                                  AS conversions,
       ROUND(SAFE_DIVIDE(COUNTIF(s.converted), COUNT(*)) * 100, 2) AS cvr_pct,
       ROUND(SUM(s.revenue) / 100, 2)                        AS revenue,
       ROUND(SAFE_DIVIDE(SUM(s.revenue) / 100, COUNT(*)), 2) AS revenue_per_session
FROM analytics.sessions s
WHERE s.session_date BETWEEN :from_date AND :to_date
GROUP BY 1, 2
HAVING sessions > 100
ORDER BY revenue DESC
LIMIT 50;''',
   'lang': 'sql'},
 ],
 'worked': [
  {'title': 'The purchase that counted twice',
   'problem': 'A subscription box reports 4,120 purchases in a month against 3,880 orders in the database, a 6 percent overcount that marketing reads as a conversion improvement. The thank you page fires purchase on load, customers refresh, and the browser back button re-renders it. Revenue in GA4 is 8 percent above the payment provider. Find it and make it impossible.',
   'steps': [
    {'text': 'Compare at the transaction level rather than the total, because the gap is a set difference and the total hides it.',
     'code': '''SELECT transaction_id, COUNT(*) AS times_seen
FROM analytics.events_flat
WHERE event_name = 'purchase' AND day = :day
GROUP BY 1 HAVING COUNT(*) > 1 ORDER BY times_seen DESC LIMIT 20;''',
     'lang': 'sql'},
    {'text': 'Send transaction_id on every purchase, which is the dedupe key GA4 uses, and stop the client from firing twice at the source.',
     'code': '''// guard on the client, and the key on the event
let purchaseSent = sessionStorage.getItem("purchase_sent");
if (!purchaseSent) {
  gtag("event", "purchase", { transaction_id: order.id, currency, value, items });
  sessionStorage.setItem("purchase_sent", order.id);
}
// and on the server, the same transaction_id, so a retry cannot double count''',
     'lang': 'js'},
    {'text': 'Reconcile daily, and treat any gap over 1 percent as a bug rather than as attribution noise.',
     'code': '''SELECT e.day,
       COUNT(DISTINCT e.transaction_id) AS ga_purchases,
       (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day) AS db_orders,
       ROUND(100.0 * (COUNT(DISTINCT e.transaction_id)
             - (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day))
             / (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day), 2) AS gap_pct
FROM analytics.events_flat e WHERE e.event_name = 'purchase'
GROUP BY 1 ORDER BY 1 DESC;''',
     'lang': 'sql'},
   ],
   'final': 'The refresh duplicate disappeared once transaction_id was sent and the client guard was in place, and the daily gap settled at 0.6 percent, which is the consent and blocker share rather than a bug. The standing rule is that the reconciliation query runs every morning and a gap above 1 percent opens a ticket the same day.'},
  {'title': 'The 31 percent of mobile sessions that never loaded',
   'problem': 'A D2C brand notices that paid social converts at 0.8 percent in GA4 while email converts at 4.1 percent, and the team is about to cut the social budget. The traffic mix says 78 percent of social sessions are mobile, and 31 percent of mobile sessions have no engagement at all: no scroll, no second page, and an average engagement time of zero seconds. Something is missing before the analysis.',
   'steps': [
    {'text': 'Measure the collection gap rather than assuming it: compare sessions recorded by your own server for the same pages against sessions in GA4, by device.',
     'code': '''SELECT device, COUNT(*) AS server_sessions FROM page_hits
WHERE ts >= :from_ts GROUP BY device;
-- mobile: 184,000 server side vs 127,000 in GA4 (31 percent missing)
-- desktop: 96,000 vs 92,000 (4 percent missing)''',
     'lang': 'sql'},
    {'text': 'Move the conversion events to a server side path on your own domain, so a blocker cannot remove them, and keep the same client_id so the session still stitches.',
     'code': '''// browser: send to your own endpoint on your own host
await fetch("/api/collect", { method: "POST", body: JSON.stringify({ event: "purchase", orderId, clientId }) });
// server: forward through the Measurement Protocol, with the same client_id''',
     'lang': 'js'},
    {'text': 'Recompute the channel comparison on the events you now know are complete, before touching the budget.',
     'code': '''SELECT medium,
       COUNT(*) AS sessions,
       COUNTIF(event_name = 'purchase') AS purchases,
       ROUND(100.0 * COUNTIF(event_name = 'purchase') / COUNT(*), 2) AS cvr_pct
FROM analytics.events_flat
WHERE day BETWEEN :from_date AND :to_date
GROUP BY 1 ORDER BY cvr_pct DESC;''',
     'lang': 'sql'},
   ],
   'final': 'With server side collection the mobile gap fell from 31 to 6 percent, and paid social conversion rose from 0.8 to 2.9 percent without a rupee of spend changing. The channel was never the problem: the tag was, and it was blocked most often on the devices that the channel sends.'},
  {'title': 'The thresholded segment that hid a product problem',
   'problem': 'A retailer wants to know why one category is underperforming and builds a GA4 exploration on the category, device and age group. The report shows a small number of users and a thresholding icon, the total does not match the standard report, and the team concludes the segment is too small to matter. Revenue in that category is down 22 percent and nobody can say why.',
   'steps': [
    {'text': 'Recognise the mechanism: with signals or demographics enabled, GA4 removes rows from small segments to protect identity, so the segment you are looking at is incomplete rather than small.',
     'code': '''# the tell: a total that does not add up, plus the thresholding icon
# the fix is not to widen the segment until the icon disappears
# it is to answer the question where nothing is removed''',
     'lang': 'text'},
    {'text': 'Answer it in BigQuery, where the export has every event and no thresholding.',
     'code': '''SELECT device.category AS device,
       COUNT(DISTINCT user_pseudo_id) AS users,
       SUM((SELECT value.double_value FROM UNNEST(event_params) WHERE key = 'value')) AS revenue
FROM `project.analytics_123456789.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20261001' AND '20261130'
  AND event_name = 'purchase'
  AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'item_category') = 'lighting'
GROUP BY 1 ORDER BY revenue DESC;''',
     'lang': 'sql'},
    {'text': 'Join it to the catalogue, because the analytics answer is usually a page or stock problem rather than a traffic one.',
     'code': '''SELECT p.sku, p.stock_status, p.page_p95_ms, SUM(e.revenue) AS revenue
FROM analytics.purchases_by_sku e JOIN products p USING (sku)
WHERE p.category = 'lighting' GROUP BY 1, 2, 3 ORDER BY revenue ASC LIMIT 20;''',
     'lang': 'sql'},
   ],
   'final': 'The category was fine and eleven of its top twenty SKUs had been out of stock for three weeks while their pages still ranked. The thresholded exploration had hidden it by removing the device segment where the stockouts were concentrated. The rule from then on: any question that ends in a decision gets answered in the warehouse, and the interface is for orientation only.'},
  {'title': 'The number that did not match the warehouse',
   'problem': 'Finance reports November revenue of 41.2 crore from the payment provider. GA4 shows 44.8 crore. The warehouse shows 41.4 crore. Three numbers, three owners, and a monthly meeting where nobody can agree which is true. Establish which one to use and what the gaps are made of.',
   'steps': [
    {'text': 'Define each number precisely before comparing: gross or net of tax, before or after refunds, which time zone, and which currency conversion rate.',
     'code': '''-- the three definitions, side by side
-- provider: captured amount, net of refunds, UTC day, settled currency
-- GA4: event value as sent by the page, before refunds, property time zone, no currency conversion
-- warehouse: order total, net of refunds, store time zone, one rate per day''',
     'lang': 'text'},
    {'text': 'Quantify the two known gaps: collection loss and refunds. Both are expected, and neither is a bug once measured.',
     'code': '''SELECT
  SUM(CASE WHEN collected THEN value ELSE 0 END) / 100.0          AS ga_revenue,
  SUM(value) / 100.0                                              AS warehouse_revenue,
  SUM(refunded_value) / 100.0                                     AS refunds,
  ROUND(100.0 * (SUM(CASE WHEN collected THEN value ELSE 0 END) - SUM(value)) / SUM(value), 2) AS gap_pct
FROM analytics.orders_joined WHERE month = '2026-11';''',
     'lang': 'sql'},
    {'text': 'Publish one number as the source of truth for money, and state the others as diagnostics with their gaps named.',
     'code': '''# the convention that ends the meeting
# money: the warehouse, reconciled to the payment provider monthly, gap below 0.5%
# behaviour: GA4, used for rates and funnels, never for totals
# and every report prints which one it uses''',
     'lang': 'text'},
   ],
   'final': 'The warehouse became the money source of truth at 41.4 crore, the provider settled at 41.2 after chargebacks, and GA4 was kept for rates. The published gap was 8.1 percent of GA4 revenue, made up of 6.2 percent collection loss, 1.4 percent refunds recorded later, and 0.5 percent time zone boundary. Naming the gap ended the argument permanently, which is worth more than closing it.'},
 ],
 'mistakes': [
  {'title': 'Sending revenue in minor units',
   'wrong': 'The backend sends value in paise because that is how the order table stores it, and GA4 reports revenue a hundred times too large. Every channel looks profitable and the budget moves accordingly.',
   'right': 'Convert to major units at the edge of the analytics call, once, in a single helper, and assert the value against the order total in the reconciliation query.',
   'why': 'GA4 has no idea what unit you meant, and the mistake is invisible until someone compares the total to the payment provider. You catch it on day one by reconciling a single day of purchases against the order table before the report is ever published.'},
  {'title': 'Using page_view as a funnel step',
   'wrong': 'The checkout funnel is built from page views because the pages exist, so the funnel measures navigation rather than intent. A single page checkout collapses into one step and the funnel shows a cliff that is a routing decision.',
   'right': 'Define an explicit event for each step you care about, fire it at the action rather than the page load, and keep the event name stable across releases with a schema you version.',
   'why': 'Page views change whenever the UI changes, and events that describe intent do not. You catch the drift by comparing the funnel step counts against the server side counts for the same action, which diverge as soon as a route changes.'},
  {'title': 'Trusting direct traffic as a channel',
   'wrong': 'Direct is the largest channel in the report, so the team concludes brand strength. Half of it is email with no UTM, half is a payment provider stealing the session at checkout, and a slice is internal staff.',
   'right': 'Tag every owned channel with a consistent UTM taxonomy, list every checkout domain as an unwanted referral, filter internal traffic by current IP ranges, and audit the top sources monthly.',
   'why': 'Direct is the bucket that catches everything unattributed, so it grows when tagging breaks rather than when brand grows. The audit that catches it is a top 30 source and medium list, read once a month, looking for providers and your own domains.'},
  {'title': 'Shipping events without a schema',
   'wrong': 'Three teams add events as they need them: Purchase, purchase_complete and order_placed all mean the same thing, item names go in a parameter called product in one place and item_name in another, and no report can be built without a mapping table nobody maintains.',
   'right': 'Keep a versioned event schema in the repository, use the recommended names where one exists, review additions like an API change, and generate the client helper from the schema so a typo cannot ship.',
   'why': 'Event names are a public interface to every report, dashboard and export that will ever exist. You catch the drift by listing the event names and parameter keys actually received each month and diffing them against the schema in the repository.'},
  {'title': 'Comparing GA4 to finance without naming the gaps',
   'wrong': 'A deck shows GA4 revenue next to payment provider revenue and the difference is dismissed as attribution. Nobody knows that 6 percent of it is blocked collection and 1.4 percent is refunds recorded later, so nobody trusts either number.',
   'right': 'Publish one money number from the reconciled warehouse, keep GA4 for rates and funnels, and print the measured gap with its components on the report that compares them.',
   'why': 'An unexplained gap discredits every number in the deck, including the ones that are right. The check is a monthly reconciliation with the gap broken into collection loss, refunds, time zone and currency, each measured rather than assumed.'},
 ],
 'interview': [
  {'q': 'What is GA4 actually recording?',
   'a': 'Events. Each one has a name, a timestamp, parameters, and the identifiers of the user and session it belongs to. Reports are groupings over that stream, so a missing or duplicated event changes a report without changing anything in the interface. The three scopes to keep straight are event, session and user, because a parameter applied at the wrong scope is how a landing page ends up attributed to everything a person does later.'},
  {'q': 'Revenue in GA4 is 8 percent above the payment provider. How do you investigate?',
   'a': 'Define both numbers first: gross or net, refunds included or not, which time zone, which currency rate. Then quantify the two expected gaps, blocked collection and refunds recorded later, and the two unexpected ones, duplicate purchase events and wrong units. The transaction level comparison finds duplicates, and the daily reconciliation against the order table gives the size of the rest.'},
  {'q': 'A purchase event is firing twice. What are the causes and the fix?',
   'a': 'Usually a confirmation page that reloads, a client and server both sending, or a single page app that re-renders on navigation. The fix is to send transaction_id on every purchase so GA4 deduplicates, plus a client guard so the same session does not send it twice, plus the server path keyed to the same id. Then reconcile daily so a regression is caught the next morning.'},
  {'q': 'How would you design event collection so an ad blocker cannot remove it?',
   'a': 'Move the events that feed money reports to a first party endpoint on your own domain, and forward them server side through the Measurement Protocol or a server side GTM container. Keep a stable client_id or user_id so the session still stitches, and keep the browser path for page views where the loss does not distort a decision. The trade is that you now own deduplication, so every event that exists in both paths needs one key that both use.'},
  {'q': 'What is thresholding and when does it bite?',
   'a': 'It is Google removing rows from small segments so an individual cannot be identified, which happens when signals or demographics are on and the segment is small. It bites when you slice a report by a demographic dimension to investigate a problem, because the slice you need is exactly the one that gets removed. The answer is to take the question to the BigQuery export, where nothing is removed.'},
  {'q': 'Why do the numbers in an exploration not match the standard report?',
   'a': 'Three usual reasons: sampling in the exploration over a long range, thresholding on a small segment, and a different date range definition because of the property time zone. There is also the identity setting, which changes whether a session counts once or twice. If the number matters, compute it in the warehouse rather than reconciling two interfaces.'},
  {'q': 'Design the funnel instrumentation for a checkout you own end to end.',
   'a': 'An explicit event per step fired at the action: view_item, add_to_cart, begin_checkout, add_payment_info, purchase. Each carries currency, value and the items array with item_id and quantity, and purchase carries transaction_id. The events are declared in a versioned schema and the client helper is generated from it. Server side collection covers the money events, and a daily query compares purchase count and value against the order table.'},
  {'q': 'How do you handle consent without losing all your data?',
   'a': 'Consent mode with a default of denied for everything except what is strictly necessary, updated when the person chooses, so Google can send cookieless pings and model the gap. I would report the modelled and observed numbers separately rather than blending them, and I would keep the money measurement on the server where consent for analytics is recorded and stored with the event.'},
  {'q': 'A stakeholder says the report is wrong because their own browser test did not appear. What do you do?',
   'a': 'Check the three usual causes: an internal traffic filter excluding their IP, a consent choice blocking the tag, or a report latency of up to a day. Then look in the realtime view and in the warehouse for their session. If it is a filter, that is working as designed and the fix is a test property, not a change to production filters.'},
  {'q': 'How would you reconcile analytics with the warehouse every month?',
   'a': 'Take the order table as the money source of truth, compare purchase count and value by day and by transaction id, and split the gap into collection loss, refunds recorded later, time zone boundary and currency conversion. Publish the gap with its components, set a threshold above which it opens a ticket, and keep GA4 for rates and funnels rather than totals.'},
 ],
 'practice': [
  {'task': 'Build a daily reconciliation between GA4 purchase events and your order table: compare counts and values by day and by transaction id, and break the gap into duplicates, missing events, refunds and time zone boundary.',
   'good': 'A query that outputs one row per day with the GA count, the database count, the gap percentage and the split, and a ticket that opens itself when the gap exceeds a threshold. The good version names the duplicate transaction ids rather than only counting them.'},
  {'task': 'Instrument one funnel end to end with an event schema in the repository: view_item, add_to_cart, begin_checkout, add_payment_info, purchase, generated client helper, and a server side path for purchase with the same transaction_id.',
   'good': 'A schema file that a reviewer can read, a generated helper so a typo cannot ship, a funnel that matches the server side counts for each step, and a purchase that cannot be double counted from either path.'},
  {'task': 'Stand up the BigQuery export and build one flattening view over events with session id, transaction id, value, source, medium and device, then write the landing page performance report on top of it.',
   'good': 'One view that every analyst uses, so two people cannot compute the same metric differently, and a report with sessions, conversion rate, revenue and revenue per session per landing page, with the data lag printed on it.'},
 ],
 'next': [
  ['Google Tag Manager', '/skill/google-tag-manager/'],
  ['SEO', '/skill/seo/'],
 ],
}

VIDEOS = {
 'What GA4 records': {
  'id': '-Y-RQtYLpHM', 'title': 'Google Analytics 4 tutorial for beginners (2026 update) || GA4 tutorial for beginners || GA4 course',
  'channel': 'Analytics Mania - Google Analytics & Tag Manager', 'length': '63:49', 'views': '117,357',
  'why': 'A full course rather than an explainer, and it is the one that actually shows the event stream and where each automatic event comes from. Sixty four minutes, so use the chapter list for the collection half and skip the reporting half.'},
 'Property setup and data streams': {
  'id': 'sVE6AcTdYoE', 'title': 'Google Analytics 4 (GA4) Tutorial - Complete Setup Guide for Beginners',
  'channel': 'Loves Data', 'length': '25:37', 'views': '43,256',
  'why': 'Walks the property settings that decide comparability: time zone, currency, streams, filters. This is the half of setup that nobody documents and everybody regrets, and it is shown end to end here.'},
 'Attribution: who gets the credit': {
  'id': 'kJSxckE3E6k', 'title': 'GA4 Attribution Models: How They Work',
  'channel': 'Two Octobers', 'length': '15:22', 'views': '3,445',
  'why': 'The clearest explanation of the models and their biases, including last non direct, which is the one that matters for paid traffic. Small channel, and it is specific rather than general.'},
 'Client side versus server side collection': {
  'id': 'bJpPV7yyUCE', 'title': 'Google Tag Manager Server-side tagging tutorial with Google Analytics 4',
  'channel': 'Analytics Mania - Google Analytics & Tag Manager', 'length': '49:32', 'views': '97,805',
  'why': 'The whole server side path built in front of you, including the container, the domain and the GA4 client. Long, and it is the only way to see the moving parts rather than read about them.'},
 'Funnels and the events you must not miss': {
  'id': 'c_AhsKuNrWk', 'title': 'Funnel exploration in Google Analytics 4 | Funnel reports in GA4',
  'channel': 'Analytics Mania - Google Analytics & Tag Manager', 'length': '16:43', 'views': '97,267',
  'why': 'Shows the funnel builder and, more usefully, what a funnel looks like when a step is missing, which is the failure this concept spends its words on.'},
 'Thresholds, sampling and data quality': {
  'id': 'bMNLM4UGRcA', 'title': "'Thresholding Applied' in GA4: What This Means and How to Remove It",
  'channel': 'Lynchpin Analytics', 'length': '7:29', 'views': '120',
  'why': 'The only video I found that explains thresholding as a mechanism rather than a warning icon. Very small channel, and it is exactly the question this concept answers, with the warehouse workaround on this page.'},
 'GA4 versus the warehouse': {
  'id': 'ilP-qNuFsNs', 'title': 'Why Export GA4 Data to BigQuery? | Whiteboard Friday',
  'channel': 'Moz', 'length': '5:19', 'views': '475',
  'why': 'A short argument for the export with the trade offs named, which is the decision this concept asks you to make. Small channel audience on a mainstream channel, and the reasoning is sound.'},
 'Reports people actually use': {
  'id': 'iT-cfaizksc', 'title': '(2026) Google Analytics 4 Tutorial for Beginners: How to Use GA4 & Important Data to Look at',
  'channel': 'Mariah Magazine', 'length': '18:45', 'views': '31,137',
  'why': 'Focuses on which reports are worth reading rather than touring every menu, which is the discipline this concept is about. The warehouse version of the same report is on this page.'},
}

DIAGRAMS = {"concept": {
 'What GA4 records': {
  'svg': chain([
   {"t": "Interaction", "s": "a click, a load, a purchase", "f": "fails here: the action happens in an app with no tag at all"},
   {"t": "Event", "s": "name, params, user and session ids", "f": "fails here: the same action is sent under two different names"},
   {"t": "Transport", "s": "browser tag or server side forward", "f": "fails here: a blocker removes the request before it leaves"},
   {"t": "Processing", "s": "identity stitching, session building", "f": "fails here: the client_id changes and one person becomes two"},
   {"t": "Report", "s": "grouped, filtered, sometimes sampled", "f": "fails here: the number is thresholded and nobody notices"},
  ]),
  'caption': "One interaction through five stages, and the four places it can be lost.",
  'steps': steps(
   ("Interaction", "is the thing the customer did: a page load, a click, a completed order", "an action with a time and a context", "the action happens in a surface with no tag, such as the payment provider page or a native app, so it is never recorded at all"),
   ("Event", "names the action and attaches the parameters the reports will group by", "one event with a stable name and a small parameter set", "two teams name the same action differently, so no report can count it, and the fix is a schema rather than a query"),
   ("Transport", "carries the event to Google, from the browser or from your server", "a request that arrives", "a blocker, a consent choice or a network failure removes the request, and the loss is highest on the devices that convert best"),
   ("Processing", "stitches events into sessions and users using the identifiers", "sessions and users the reports can group by", "the identifier changes mid journey, so one person appears as two users and their conversion is split across a session that never converted"),
   ("Report", "groups, filters, thresholds and sometimes samples the processed data", "the number in the interface", "a small segment is thresholded or a long tail collapses into (other), and the report is read as if it were complete"),
  ),
 },
 'Client side versus server side collection': {
  'svg': chain([
   {"t": "Page", "s": "browser loads the tag", "f": "fails here: the tag script is blocked or deferred past the interaction"},
   {"t": "Consent", "s": "choice recorded, mode updated", "f": "fails here: the default is granted and the ping is never sent"},
   {"t": "First party endpoint", "s": "your domain receives the event", "f": "fails here: the endpoint is a different domain and is blocked too"},
   {"t": "Forward", "s": "Measurement Protocol with the same ids", "f": "fails here: a new client_id is minted and the session splits"},
   {"t": "Dedupe", "s": "one transaction_id, one purchase", "f": "fails here: the browser and the server both send and the order counts twice"},
  ]),
  'caption': "The server side path, and the three things it makes your problem.",
  'steps': steps(
   ("Page", "loads the tag in the browser, which is where collection is cheapest and least reliable", "an event sent from the client", "an ad blocker or a deferred script means the event never leaves, and the loss is silent"),
   ("Consent", "records the person's choice and updates consent mode so tags fire or do not", "a state the tags respect", "the default is granted, or the update never fires, and the collection happens without a lawful basis"),
   ("First party endpoint", "receives the event on your own domain, which most blockers do not target", "an event your server now owns", "the endpoint is hosted on a third party domain, so it is blocked exactly like the tag it replaced"),
   ("Forward", "sends the event to Google with the same client_id and user_id so the session stitches", "a processed event in the property", "the server mints a new identifier, so the conversion lands in a session of its own and attribution breaks"),
   ("Dedupe", "uses one key, usually the order id, so a browser and server send of the same purchase count once", "one purchase per order", "both paths send without a shared key, and revenue doubles while the order count does not"),
  ),
 },
}, "company": {
 'A subscription box and its purchase event': {
  'svg': chain([
   {"t": "Checkout", "s": "payment succeeds at the provider", "f": "fails here: the provider page is a different domain and the session breaks"},
   {"t": "Thank you page", "s": "fires purchase with the order id", "f": "fails here: a refresh fires it again"},
   {"t": "Server forward", "s": "same transaction_id, same client_id", "f": "fails here: no shared key, so the order counts twice"},
   {"t": "Property", "s": "deduplicates on transaction_id", "f": "fails here: the parameter is missing so nothing deduplicates"},
   {"t": "Reconciliation", "s": "GA purchases against orders, daily", "f": "fails here: nobody compares, so a 6 percent overcount runs for a quarter"},
  ]),
  'caption': "A purchase from payment to report, with the two places it can be counted twice.",
  'steps': steps(
   ("Checkout", "completes at the payment provider, on a domain that is not yours unless you configured it", "a paid order with an id", "the provider domain is not in the referral exclusion list and not in the cross domain configuration, so the session restarts and the channel is lost"),
   ("Thank you page", "fires purchase with the order id, currency, value and items", "one purchase event in the browser", "the page reloads or the app re-renders and the event fires again, inflating purchases and revenue"),
   ("Server forward", "sends the same purchase from your backend so a blocked browser does not lose it", "a second path to the same event", "the server generates a new client_id or omits transaction_id, so the two paths are two different purchases"),
   ("Property", "deduplicates purchases that share a transaction_id", "one purchase per order id", "the parameter is spelled inconsistently or missing on one path, so deduplication silently does nothing"),
   ("Reconciliation", "compares GA purchase count and value against the order table every day", "the gap and its components", "no comparison exists, so a 6 percent overcount survives a quarter and gets presented as a conversion improvement"),
  ),
 },
}}

COMPANY = [
 {'title': 'A subscription box and its purchase event',
  'context': 'A subscription coffee brand sells on Shopify with a custom checkout on its own domain, about 3,900 orders a month and a paid social programme that is 55 percent of acquisition. Analytics runs through GA4 in the browser, plus a server side container for the events that feed money reports. Their incidents are all one of three: a purchase counted twice, a payment provider that steals the session, or a channel that looks worse than it is because a blocker removed half its conversions.',
  'flow': [
   {'step': 'One purchase event, one transaction id, sent from both the browser and the server.',
    'code': '''// browser
gtag("event", "purchase", { transaction_id: order.id, currency: "INR", value: order.total / 100, items });
// server, same id, same client_id
await mp.send("purchase", { transaction_id: order.id, currency: "INR", value: order.total / 100, items }, clientId);''',
    'lang': 'js'},
   {'step': 'The checkout domain is configured as part of the same stream, and every provider domain is on the referral exclusion list.',
    'code': '''# cross domain: shop.example.com + pay.example.com
# unwanted referrals: razorpay.com, payu.in, shiprocket.com
# and the assertion that catches a provider missing from the list
SELECT source, medium, COUNT(*) AS sessions FROM analytics.sessions
WHERE session_date = CURRENT_DATE() - 1 AND source IN ('razorpay.com','payu.in')
GROUP BY 1, 2;   -- anything here is a missing exclusion''',
    'lang': 'text'},
   {'step': 'The money events go through the server path so a blocker cannot remove them, keyed to the same client id.',
    'code': '''app.post("/api/collect", async (req, res) => {
  const { orderId, clientId } = req.body;
  const order = await orders.byId(orderId);           // the server knows the truth
  await mp.send("purchase", toGaPayload(order), clientId);
  res.status(204).end();
});''',
    'lang': 'js'},
   {'step': 'A daily reconciliation compares the property against the order table and splits the gap.',
    'code': '''SELECT day,
       ga_purchases, db_orders, refunds,
       ROUND(100.0 * (ga_purchases - db_orders) / db_orders, 2) AS gap_pct,
       duplicates, missing
FROM analytics.recon_daily
WHERE day >= CURRENT_DATE() - 30 ORDER BY day DESC;''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'Purchases were 6 percent above the order table for a quarter, and the excess was read as a conversion improvement that justified a spend increase.',
    'why': 'The thank you page fired purchase on load with no client guard, and the client and server paths did not share a transaction id, so a refresh and a retry both counted. Nobody compared the property to the order table, because the report was the order table for everyone who owned the budget.',
    'fix': 'transaction_id on every purchase from both paths, a session storage guard on the client, and a daily reconciliation that opens a ticket when the gap exceeds 1 percent. The gap settled at 0.6 percent, which is the consent and blocker share.'},
   {'what': 'Paid social looked like the worst channel at 0.8 percent conversion while email converted at 4.1 percent, and the social budget was cut by 40 percent before anyone checked the collection rate.',
    'why': 'The tag was blocked on 31 percent of mobile sessions, and paid social is 78 percent mobile. The channel comparison was really a comparison of how well each channel device mix survived a blocker.',
    'fix': 'Money events moved to a server side path on the first party domain with the same client id, which cut the mobile gap from 31 to 6 percent. Recomputing the channel comparison showed social at 2.9 percent, and the budget cut was reversed within two weeks.'},
   {'what': 'Direct traffic was the largest channel for four months, and the team concluded it was brand strength while a payment provider and an untagged newsletter were quietly absorbing credit.',
    'why': 'No referral exclusion for the provider, no UTM convention for the newsletter, and internal staff traffic was unfiltered. Direct is the bucket for everything unattributed, so it grew as tagging broke.',
    'fix': 'A UTM taxonomy enforced by a link builder, every checkout and logistics domain added to the exclusion list, internal IP ranges filtered with a monthly refresh, and a top thirty source and medium audit on the first of every month.'},
  ],
  'question': 'Your purchase count is 6 percent above the order table. How would you find out whether that is duplicates, missing orders or a unit mistake, using queries rather than the interface?'},
 {'title': 'A marketplace and its channel attribution',
  'context': 'A marketplace with 140,000 sessions a day runs six paid channels, an affiliate programme and a large email list. Marketing decisions are made from the GA4 acquisition report, and the finance team reconciles spend against revenue per channel every month. The property has demographics enabled, four years of data, and a BigQuery export that only two people know how to query. Their incidents are all one of three: a channel whose numbers are thresholded, a paid channel that looks unprofitable because of the attribution model, or a report nobody can reproduce.',
  'flow': [
   {'step': 'One flattening view over the export, so every report is built from the same definitions.',
    'code': '''CREATE OR REPLACE VIEW analytics.sessions AS
SELECT PARSE_DATE('%Y%m%d', event_date) AS session_date,
       CONCAT(user_pseudo_id, '.', CAST((SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS STRING)) AS session_key,
       traffic_source.source AS source, traffic_source.medium AS medium,
       device.category AS device,
       MAX(IF(event_name = 'purchase', 1, 0)) AS converted,
       SUM(IF(event_name = 'purchase', (SELECT value.double_value FROM UNNEST(event_params) WHERE key = 'value'), 0)) AS revenue
FROM `project.analytics_123456789.events_*`
WHERE _TABLE_SUFFIX >= FORMAT_DATE('%Y%m%d', DATE_SUB(CURRENT_DATE(), INTERVAL 400 DAY))
GROUP BY 1, 2, 3, 4, 5;''',
    'lang': 'sql'},
   {'step': 'Report the same four numbers per channel, and join spend so cost per acquisition is visible next to conversion rate.',
    'code': '''SELECT s.medium, COUNT(*) AS sessions,
       ROUND(100.0 * SUM(s.converted) / COUNT(*), 2) AS cvr_pct,
       ROUND(SUM(s.revenue), 2) AS revenue,
       ROUND(SUM(sp.spend), 2) AS spend,
       ROUND(SUM(sp.spend) / NULLIF(SUM(s.converted), 0), 2) AS cpa
FROM analytics.sessions s LEFT JOIN ad_spend sp
  ON sp.day = s.session_date AND sp.channel = s.medium
WHERE s.session_date BETWEEN :from_date AND :to_date
GROUP BY 1 ORDER BY revenue DESC;''',
    'lang': 'sql'},
   {'step': 'Run a holdout on the largest paid channel, because attribution explains a conversion and does not prove the spend caused it.',
    'code': '''# geo holdout: two matched metros, one with paid search paused for 21 days
# compare orders per capita in each, against the same 21 days last year
lift = (orders_per_capita(treated) / orders_per_capita(treated_last_year)) / \\
       (orders_per_capita(control) / orders_per_capita(control_last_year)) - 1''',
    'lang': 'python'},
   {'step': 'Publish the report with its definitions and its data lag, so two people cannot compute the same metric differently.',
    'code': '''# report header, printed on the page
# source: BigQuery export, session level view, last complete day 2026-12-26
# conversion: session with at least one purchase event
# revenue: sum of purchase value, gross of refunds, in INR
# spend: platform reported, same day, same currency''',
    'lang': 'text'},
  ],
  'failures': [
   {'what': 'A demographic breakdown used for a budget decision was thresholded, the segment totals were 40 percent below the standard report, and the team concluded the segment was too small to fund.',
    'why': 'Demographics were enabled on a property with a privacy threshold, and the slice that mattered was the small one. The interface showed a warning icon that nobody recognised and the number was read as a total.',
    'fix': 'Questions that end in a decision moved to BigQuery, where the export has no thresholding. The interface is now used for orientation only, and the report header states which source it came from.'},
   {'what': 'Paid search looked unprofitable on a last click model and the budget was cut, while the channel was creating the branded searches that the email programme converted.',
    'why': 'Last click gives credit to the last touch, and the customer journey for this marketplace is three to five touches with a branded search near the end. Nobody had compared models or run a holdout.',
    'fix': 'Reporting moved to last non direct for the paid comparison, with a geo holdout on the largest channel to measure incrementality. The holdout showed 62 percent of the credit last click had given to branded search was real, and the budget was restored partially rather than fully.'},
   {'what': 'Two dashboards showed different revenue per channel for the same month, both labelled GA4, and the marketing and finance meetings disagreed for three weeks.',
    'why': 'One dashboard queried the standard report and the other the export, one included refunds and one did not, and the date range boundaries differed by time zone. Neither printed its definitions.',
    'fix': 'One session level view, one set of metric definitions in the repository, and a report header that prints source, definitions and data lag. The two dashboards were replaced by one, and the definitions are reviewed like code.'},
  ],
  'question': 'If attribution models disagree about which channel earned a conversion, what experiment would you run to find out whether the spend caused it, and what would you measure?'},
]

PROJECTS = [
 {'title': 'A reconciliation that runs itself',
  'brief': 'Build a daily job that pulls purchase events from the GA4 BigQuery export and orders from your database, compares them by day and by transaction id, splits the gap into duplicates, missing events and refunds, and opens a ticket when the gap crosses a threshold.',
  'time': '5 hours',
  'stack': 'Python 3.12, BigQuery client, Postgres, a scheduler, a small Flask page for the output',
  'steps': [
   {'text': 'Query both sides by transaction id rather than by total, so a duplicate and a missing order are different rows rather than one net number.',
    'code': '''SELECT e.transaction_id, 'ga_only' AS side FROM analytics.purchases e
LEFT JOIN orders o USING (transaction_id) WHERE o.id IS NULL AND e.day = :day
UNION ALL
SELECT o.transaction_id, 'db_only' FROM orders o
LEFT JOIN analytics.purchases e USING (transaction_id) WHERE e.transaction_id IS NULL AND DATE(o.placed_at) = :day;''',
    'lang': 'sql'},
   {'text': 'Classify the rows: duplicates are a transaction id appearing more than once, missing orders are db_only, and the rest is explained by consent and blockers.',
    'code': '''dups = [r for r in ga_rows if r.count > 1]
missing = [r for r in db_only if not r.refunded]
gap_pct = 100.0 * (len(ga_rows) - len(db_rows)) / len(db_rows)
if abs(gap_pct) > 1.0:
    open_ticket(f"purchase reconciliation gap {gap_pct:.2f}% on {day}", dups, missing)''',
    'lang': 'python'},
   {'text': 'Publish the thirty day view with the split, so the number has a home instead of living in a meeting.',
    'code': '''SELECT day, ga_purchases, db_orders, duplicates, missing,
       ROUND(100.0 * (ga_purchases - db_orders) / db_orders, 2) AS gap_pct
FROM recon_daily ORDER BY day DESC LIMIT 30;''',
    'lang': 'sql'},
  ],
  'done': [
   'A scheduled job that reconciles every morning and writes one row per day with the gap and its split',
   'A ticket that opens automatically above the threshold, naming the duplicate and missing transaction ids',
   'A page or a query showing thirty days of gap so a regression is obvious the day it starts',
  ],
  'learn': 'A purchase count is a claim about money. The only way to keep it honest is to compare it, every day, against the system that took the payment.'},
 {'title': 'A first party collection path for money events',
  'brief': 'Build a server endpoint on your own domain that receives purchase and refund events from the browser, enriches them with the order from the database, forwards them to GA4 through the Measurement Protocol with a stable client id, and deduplicates on the order id. Then prove it survives a blocker.',
  'time': '6 hours',
  'stack': 'Node 22, Express, Postgres, GA4 Measurement Protocol, a blocker extension for testing',
  'steps': [
   {'text': 'Accept the minimum from the browser and read the truth from the database, so a tampered payload cannot send a wrong value.',
    'code': '''app.post("/api/collect", async (req, res) => {
  const { orderId, clientId } = req.body;
  const order = await orders.byId(orderId);
  if (!order || order.status !== "paid") return res.status(204).end();   // silent, no data
  await mp.send("purchase", payload(order), clientId);
  res.status(204).end();
});''',
    'lang': 'js'},
   {'text': 'Send with the same client id the browser used, and a timestamp, so the event stitches into the right session.',
    'code': '''function payload(o) {
  return { transaction_id: o.id, currency: o.currency, value: o.total_paise / 100,
           items: o.lines.map(l => ({ item_id: l.sku, price: l.price_paise / 100, quantity: l.qty })),
           engagement_time_msec: 1 };
}
await fetch(`${MP_URL}?measurement_id=${MID}&api_secret=${SECRET}`, {
  method: "POST", body: JSON.stringify({ client_id: clientId, events: [{ name: "purchase", params: payload(o) }] }) });''',
    'lang': 'js'},
   {'text': 'Test with a blocker on: the browser event disappears, the server event arrives, and the purchase count still matches the order table.',
    'code': '''# with uBlock on: /api/collect still returns 204, and the export shows one purchase
SELECT COUNT(*) FROM analytics.purchases WHERE day = CURRENT_DATE();   -- 1
SELECT COUNT(*) FROM orders WHERE DATE(placed_at) = CURRENT_DATE();    -- 1''',
    'lang': 'sql'},
  ],
  'done': [
   'A first party endpoint that enriches from the database and forwards with a stable client id',
   'One purchase per order even when both paths send, proven by a test that forces both',
   'A measurement of the collection rate before and after, per device, showing the gap shrinking',
  ],
  'learn': 'Server side collection does not make analytics correct, it makes it complete. Completeness then creates a deduplication problem that you own, and the order id is the only key that solves it.'},
 {'title': 'One session view and the Monday report',
  'brief': 'Stand up the BigQuery export, build a single session level view that every report is built from, and put the four number report on top: sessions, conversion rate, revenue and revenue per session, by channel and by landing page, with spend joined where you have it.',
  'time': '6 hours',
  'stack': 'BigQuery, the GA4 export, dbt or plain SQL, a static report',
  'steps': [
   {'text': 'Flatten the nested parameters once, into a view, and never let a report unnest anything itself.',
    'code': '''CREATE OR REPLACE VIEW analytics.events_flat AS
SELECT PARSE_DATE('%Y%m%d', event_date) AS day, event_name, user_pseudo_id,
       (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS session_id,
       (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'transaction_id') AS transaction_id,
       (SELECT value.double_value FROM UNNEST(event_params) WHERE key = 'value') AS value,
       traffic_source.source AS source, traffic_source.medium AS medium, device.category AS device
FROM `project.analytics_123456789.events_*`;''',
    'lang': 'sql'},
   {'text': 'Aggregate to sessions once, with a conversion flag and revenue, so every report groups the same rows.',
    'code': '''CREATE OR REPLACE VIEW analytics.sessions AS
SELECT day, CONCAT(user_pseudo_id, '.', CAST(session_id AS STRING)) AS session_key,
       source, medium, device,
       MAX(IF(event_name = 'purchase', 1, 0)) AS converted,
       SUM(IF(event_name = 'purchase', value, 0)) AS revenue
FROM analytics.events_flat GROUP BY 1, 2, 3, 4, 5;''',
    'lang': 'sql'},
   {'text': 'Write the Monday report on top, with the definitions and the data lag printed on it.',
    'code': '''SELECT medium, COUNT(*) AS sessions,
       ROUND(100.0 * SUM(converted) / COUNT(*), 2) AS cvr_pct,
       ROUND(SUM(revenue), 2) AS revenue,
       ROUND(SUM(revenue) / COUNT(*), 2) AS revenue_per_session
FROM analytics.sessions WHERE day BETWEEN :from_date AND :to_date
GROUP BY 1 ORDER BY revenue DESC;''',
    'lang': 'sql'},
  ],
  'done': [
   'One events view and one sessions view, with every report built on the sessions view',
   'The four number report by channel and by landing page, with definitions and data lag stated',
   'A written note of the reconciliation gap against the order table, so the report can be trusted',
  ],
  'learn': 'Analytics stops being arguable once one view defines what a session is and one page defines what a number means. Everything else is a disagreement about definitions wearing the costume of a disagreement about data.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "debugging", "system design", "fundamentals",
 "debugging", "system design", "practical", "practical", "practical"]
