# -*- coding: utf-8 -*-
"""Deep page."""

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
     {
      'name': 'What GA4 records',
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
      'lang': 'js',
     },
     {
      'name': 'Property setup and data streams',
      'body': 'The settings that decide whether the data is comparable are set once and then forgotten, which is why they cause years of quiet confusion. Time zone and currency decide what a day means and how revenue is summed, and a property set to Pacific time reports a different day boundary than a warehouse in IST, so month end never matches. Internal traffic filters keep your own staff and your staging environment out of the numbers, and they only work if the office IPs are current. Unwanted referrals stop payment providers and third party checkout domains from stealing attribution, and the list has to include every domain in your checkout chain or the provider becomes your biggest channel. Cross domain measurement is the same problem in a different form: if a customer moves from shop.example.com to pay.example.com and back, the session breaks into two unless both are configured as one stream. And the retention setting decides how far back you can look, which is a decision you cannot revisit later. Write these into a runbook, because they are not versioned anywhere else and a new property created in a hurry will not have them.',
      'code': '''# the settings worth asserting, because a new property silently defaults
# timezone: Asia/Kolkata, currency: INR, retention: 14 months
# internal traffic: office CIDR + staging hostnames, filter active
# unwanted referrals: razorpay.com, payu.in, shiprocket.com, your own checkout host
# cross domain: shop.example.com + pay.example.com in one stream

# and the assertion in the warehouse, which catches a wrong setting within a day
-- SELECT COUNT(*) FILTER (WHERE DATE(event_timestamp, 'Asia/Kolkata') <> report_date) AS day_boundary_mismatches
-- FROM events WHERE event_date = CURRENT_DATE() - 1;''',
      'lang': 'text',
     },
     {
      'name': 'Attribution: who gets the credit',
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
      'lang': 'python',
     },
     {
      'name': 'Client side versus server side collection',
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
      'lang': 'python',
     },
     {
      'name': 'Funnels and the events you must not miss',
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
      'lang': 'js',
     },
     {
      'name': 'Thresholds, sampling and data quality',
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
      'lang': 'sql',
     },
     {
      'name': 'GA4 versus the warehouse',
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
      'lang': 'sql',
     },
     {
      'name': 'Reports people actually use',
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
      'lang': 'sql',
     },
     {
      'name': 'Audiences: a rule evaluated by Google, not a query you run',
      'body': 'An audience in GA4 is a named condition over users, such as anyone who added to cart in the last 30 days and has not purchased, and it is evaluated continuously by Google rather than computed when you ask. That design has three consequences worth knowing. Membership is not retroactive: an audience created today has no members until users meet the condition after it was created, which is why a campaign launched on a new audience starts empty. Membership is a list you can export to Ads, so an audience is also the bridge between analytics and media spend, and the same rule can be used as a remarketing list or as a signal. And the definition is not the segment you would write in SQL, because it can only use the events and parameters you collect, so an audience for high-value customers is only as good as the `value` parameter you send. The mistake is treating an audience as a report: it tells you nothing about the past, and a condition with a narrow window can have very few members for weeks.',
      'code': '''// the audience rule, as the events it depends on. the rule itself is created in
// the GA4 UI or Admin API; what makes it work is the data you send.
gtag('event', 'add_to_cart', {
  currency: 'INR',
  value: 1299,
  items: [{ item_id: 'sku_1', item_name: 'Linen shirt', price: 1299, quantity: 1 }],
});

// the rule "added to cart in the last 30 days and not purchased" can only use
// these two events and their parameters. nothing else exists to it.
gtag('event', 'purchase', {
  transaction_id: 'T-8812',
  currency: 'INR',
  value: 1299,
  items: [{ item_id: 'sku_1', price: 1299, quantity: 1 }],
});

// three properties of an audience that decide whether a campaign works:
//   not retroactive    it has no members until users qualify after creation
//   exportable         membership can be shared with Ads as a remarketing list
//   bounded by data    a high-value audience needs a value parameter, or it
//                      cannot be defined at all
//
// the mistake: creating a narrow audience the day a campaign launches and
// expecting reach, when membership only starts accumulating that day.''',
      'lang': 'js',
     },
     {
      'name': 'GA4 versus Universal Analytics: what actually changed',
      'body': "Universal Analytics counted sessions and pageviews; GA4 counts events, and every interaction is one, including the pageview. That is not a rename. In Universal a session was the unit and the reports were built on it, with goals and ecommerce as separate objects; in GA4 the event is the unit, conversions are events you mark, and the session is a derived dimension rather than the spine. Three practical differences decide migrations. Data model: GA4 has no views, so a filtered view becomes a separate property or a comparison in a report. Identity: GA4 reports on users by default and deduplicates across devices only when you send a user id, which changes every number compared with a Universal report. Retention: GA4 keeps event data for 2 or 14 months depending on the setting, and Universal's longer retention does not carry over, so a year-over-year comparison after migration is often impossible. The mistake is expecting the two to agree after a parallel run: they will not, because the session counting and the attribution window differ.",
      'code': '''# what a comparison across the two looks like, and why the numbers differ
#
# universal analytics            ga4
# ----------------------------   -------------------------------------------
# sessions, pageviews            events, with page_view as one of them
# goals (up to 20 per view)      conversions (events marked as key events)
# views (filters on a view)      no views: separate properties or comparisons
# users = client id              users = client id + user_id when you send one
# data retention 14/26/38/50 mo  event data 2 or 14 months
# ecommerce via plugins          items array on each event
#
# the honest migration check, in the warehouse rather than the UI:
#   select count(distinct user_pseudo_id) as ga4_users,
#          count(distinct (select value.string_value from unnest(event_params)
#                           where key = 'user_id')) as identified_users
#   from `project.analytics_123456789.events_*`
#   where _table_suffix between '20260101' and '20260131';
#
# the mistake: running both in parallel for a month and expecting the totals to
# match. session counting, attribution windows and identity resolution all
# changed, so the numbers diverge by design and the useful comparison is
# direction and ratio, not equality.''',
      'lang': 'sql',
     },
     {
      'name': 'Cross-domain tracking: one user across two hostnames',
      'body': "When a journey crosses hostnames, shop.example.com to checkout.example.net, the analytics cookie cannot be read on the second domain, so without help the same person becomes two users and the acquisition credit is lost. GA4's mechanism is a linker parameter: the first domain decorates outbound links with a `_gl` parameter carrying the identifiers, and the second domain accepts it and joins the session. You enable it by listing the domains in the data stream's cross-domain configuration, and then the important part is that the decoration actually happens: a redirect that drops the query string, a form POST, or a link built in JavaScript that ignores the linker all break it, and the break looks like a traffic source of the second domain itself. Two related settings matter. The referral exclusion list, because the second domain would otherwise show up as a referral and start a new session; and the same logic for a payment provider that returns to your domain, which otherwise credits the provider as the source. The mistake is assuming configuration alone fixes it, when the linker has to survive every redirect in the path.",
      'code': '''// the linker parameter is what carries identity across hostnames: the first
// domain decorates outbound links, the second accepts _gl on arrival.
//
// 1. configure both hostnames on the same data stream (Admin > Data streams >
//    Configure tag settings > Configure your domains), and add the second
//    domain to the unwanted referrals list so it does not restart the session.
//
// 2. a plain anchor is decorated automatically. a redirect built by hand is not:
//    the query string has to survive.
const params = new URLSearchParams(window.location.search);
const gl = params.get('_gl');          // present when the linker fired

const target = new URL('https://checkout.example.net/start');
if (gl) target.searchParams.set('_gl', gl);   // carry it, or the user splits

// 3. a server-side redirect that drops the query string breaks the chain:
//    preserve the whole query string, not a whitelist of parameters
//
// 4. the same rule for a payment provider that returns to your domain: add the
//    provider to unwanted referrals, or it is credited as the acquisition source
//
// the symptom of a break: the second domain reports a large share of traffic
// with its own hostname as the source, and the first domain reports a drop off
// at the handoff.''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'The purchase that counted twice',
      'problem': 'A subscription box reports 4,120 purchases in a month against 3,880 orders in the database, a 6 percent overcount that marketing reads as a conversion improvement. The thank you page fires purchase on load, customers refresh, and the browser back button re-renders it. Revenue in GA4 is 8 percent above the payment provider. Find it and make it impossible.',
      'steps': [
       {
        'text': 'Compare at the transaction level rather than the total, because the gap is a set difference and the total hides it.',
        'code': '''SELECT transaction_id, COUNT(*) AS times_seen
FROM analytics.events_flat
WHERE event_name = 'purchase' AND day = :day
GROUP BY 1 HAVING COUNT(*) > 1 ORDER BY times_seen DESC LIMIT 20;''',
        'lang': 'sql',
       },
       {
        'text': 'Send transaction_id on every purchase, which is the dedupe key GA4 uses, and stop the client from firing twice at the source.',
        'code': '''// guard on the client, and the key on the event
let purchaseSent = sessionStorage.getItem("purchase_sent");
if (!purchaseSent) {
  gtag("event", "purchase", { transaction_id: order.id, currency, value, items });
  sessionStorage.setItem("purchase_sent", order.id);
}
// and on the server, the same transaction_id, so a retry cannot double count''',
        'lang': 'js',
       },
       {
        'text': 'Reconcile daily, and treat any gap over 1 percent as a bug rather than as attribution noise.',
        'code': '''SELECT e.day,
       COUNT(DISTINCT e.transaction_id) AS ga_purchases,
       (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day) AS db_orders,
       ROUND(100.0 * (COUNT(DISTINCT e.transaction_id)
             - (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day))
             / (SELECT COUNT(*) FROM orders o WHERE DATE(o.placed_at) = e.day), 2) AS gap_pct
FROM analytics.events_flat e WHERE e.event_name = 'purchase'
GROUP BY 1 ORDER BY 1 DESC;''',
        'lang': 'sql',
       },
      ],
      'final': 'The refresh duplicate disappeared once transaction_id was sent and the client guard was in place, and the daily gap settled at 0.6 percent, which is the consent and blocker share rather than a bug. The standing rule is that the reconciliation query runs every morning and a gap above 1 percent opens a ticket the same day.',
     },
     {
      'title': 'The 31 percent of mobile sessions that never loaded',
      'problem': 'A D2C brand notices that paid social converts at 0.8 percent in GA4 while email converts at 4.1 percent, and the team is about to cut the social budget. The traffic mix says 78 percent of social sessions are mobile, and 31 percent of mobile sessions have no engagement at all: no scroll, no second page, and an average engagement time of zero seconds. Something is missing before the analysis.',
      'steps': [
       {
        'text': 'Measure the collection gap rather than assuming it: compare sessions recorded by your own server for the same pages against sessions in GA4, by device.',
        'code': '''SELECT device, COUNT(*) AS server_sessions FROM page_hits
WHERE ts >= :from_ts GROUP BY device;
-- mobile: 184,000 server side vs 127,000 in GA4 (31 percent missing)
-- desktop: 96,000 vs 92,000 (4 percent missing)''',
        'lang': 'sql',
       },
       {
        'text': 'Move the conversion events to a server side path on your own domain, so a blocker cannot remove them, and keep the same client_id so the session still stitches.',
        'code': '''// browser: send to your own endpoint on your own host
await fetch("/api/collect", { method: "POST", body: JSON.stringify({ event: "purchase", orderId, clientId }) });
// server: forward through the Measurement Protocol, with the same client_id''',
        'lang': 'js',
       },
       {
        'text': 'Recompute the channel comparison on the events you now know are complete, before touching the budget.',
        'code': '''SELECT medium,
       COUNT(*) AS sessions,
       COUNTIF(event_name = 'purchase') AS purchases,
       ROUND(100.0 * COUNTIF(event_name = 'purchase') / COUNT(*), 2) AS cvr_pct
FROM analytics.events_flat
WHERE day BETWEEN :from_date AND :to_date
GROUP BY 1 ORDER BY cvr_pct DESC;''',
        'lang': 'sql',
       },
      ],
      'final': 'With server side collection the mobile gap fell from 31 to 6 percent, and paid social conversion rose from 0.8 to 2.9 percent without a rupee of spend changing. The channel was never the problem: the tag was, and it was blocked most often on the devices that the channel sends.',
     },
     {
      'title': 'The thresholded segment that hid a product problem',
      'problem': 'A retailer wants to know why one category is underperforming and builds a GA4 exploration on the category, device and age group. The report shows a small number of users and a thresholding icon, the total does not match the standard report, and the team concludes the segment is too small to matter. Revenue in that category is down 22 percent and nobody can say why.',
      'steps': [
       {
        'text': 'Recognise the mechanism: with signals or demographics enabled, GA4 removes rows from small segments to protect identity, so the segment you are looking at is incomplete rather than small.',
        'code': '''# the tell: a total that does not add up, plus the thresholding icon
# the fix is not to widen the segment until the icon disappears
# it is to answer the question where nothing is removed''',
        'lang': 'text',
       },
       {
        'text': 'Answer it in BigQuery, where the export has every event and no thresholding.',
        'code': '''SELECT device.category AS device,
       COUNT(DISTINCT user_pseudo_id) AS users,
       SUM((SELECT value.double_value FROM UNNEST(event_params) WHERE key = 'value')) AS revenue
FROM `project.analytics_123456789.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20261001' AND '20261130'
  AND event_name = 'purchase'
  AND (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'item_category') = 'lighting'
GROUP BY 1 ORDER BY revenue DESC;''',
        'lang': 'sql',
       },
       {
        'text': 'Join it to the catalogue, because the analytics answer is usually a page or stock problem rather than a traffic one.',
        'code': '''SELECT p.sku, p.stock_status, p.page_p95_ms, SUM(e.revenue) AS revenue
FROM analytics.purchases_by_sku e JOIN products p USING (sku)
WHERE p.category = 'lighting' GROUP BY 1, 2, 3 ORDER BY revenue ASC LIMIT 20;''',
        'lang': 'sql',
       },
      ],
      'final': 'The category was fine and eleven of its top twenty SKUs had been out of stock for three weeks while their pages still ranked. The thresholded exploration had hidden it by removing the device segment where the stockouts were concentrated. The rule from then on: any question that ends in a decision gets answered in the warehouse, and the interface is for orientation only.',
     },
     {
      'title': 'The number that did not match the warehouse',
      'problem': 'Finance reports November revenue of 41.2 crore from the payment provider. GA4 shows 44.8 crore. The warehouse shows 41.4 crore. Three numbers, three owners, and a monthly meeting where nobody can agree which is true. Establish which one to use and what the gaps are made of.',
      'steps': [
       {
        'text': 'Define each number precisely before comparing: gross or net of tax, before or after refunds, which time zone, and which currency conversion rate.',
        'code': '''-- the three definitions, side by side
-- provider: captured amount, net of refunds, UTC day, settled currency
-- GA4: event value as sent by the page, before refunds, property time zone, no currency conversion
-- warehouse: order total, net of refunds, store time zone, one rate per day''',
        'lang': 'text',
       },
       {
        'text': 'Quantify the two known gaps: collection loss and refunds. Both are expected, and neither is a bug once measured.',
        'code': '''SELECT
  SUM(CASE WHEN collected THEN value ELSE 0 END) / 100.0          AS ga_revenue,
  SUM(value) / 100.0                                              AS warehouse_revenue,
  SUM(refunded_value) / 100.0                                     AS refunds,
  ROUND(100.0 * (SUM(CASE WHEN collected THEN value ELSE 0 END) - SUM(value)) / SUM(value), 2) AS gap_pct
FROM analytics.orders_joined WHERE month = '2026-11';''',
        'lang': 'sql',
       },
       {
        'text': 'Publish one number as the source of truth for money, and state the others as diagnostics with their gaps named.',
        'code': '''# the convention that ends the meeting
# money: the warehouse, reconciled to the payment provider monthly, gap below 0.5%
# behaviour: GA4, used for rates and funnels, never for totals
# and every report prints which one it uses''',
        'lang': 'text',
       },
      ],
      'final': 'The warehouse became the money source of truth at 41.4 crore, the provider settled at 41.2 after chargebacks, and GA4 was kept for rates. The published gap was 8.1 percent of GA4 revenue, made up of 6.2 percent collection loss, 1.4 percent refunds recorded later, and 0.5 percent time zone boundary. Naming the gap ended the argument permanently, which is worth more than closing it.',
     },
    ],
    'mistakes': [
     {
      'title': 'Sending revenue in minor units',
      'wrong': 'The backend sends value in paise because that is how the order table stores it, and GA4 reports revenue a hundred times too large. Every channel looks profitable and the budget moves accordingly.',
      'right': 'Convert to major units at the edge of the analytics call, once, in a single helper, and assert the value against the order total in the reconciliation query.',
      'why': 'GA4 has no idea what unit you meant, and the mistake is invisible until someone compares the total to the payment provider. You catch it on day one by reconciling a single day of purchases against the order table before the report is ever published.',
     },
     {
      'title': 'Using page_view as a funnel step',
      'wrong': 'The checkout funnel is built from page views because the pages exist, so the funnel measures navigation rather than intent. A single page checkout collapses into one step and the funnel shows a cliff that is a routing decision.',
      'right': 'Define an explicit event for each step you care about, fire it at the action rather than the page load, and keep the event name stable across releases with a schema you version.',
      'why': 'Page views change whenever the UI changes, and events that describe intent do not. You catch the drift by comparing the funnel step counts against the server side counts for the same action, which diverge as soon as a route changes.',
     },
     {
      'title': 'Trusting direct traffic as a channel',
      'wrong': 'Direct is the largest channel in the report, so the team concludes brand strength. Half of it is email with no UTM, half is a payment provider stealing the session at checkout, and a slice is internal staff.',
      'right': 'Tag every owned channel with a consistent UTM taxonomy, list every checkout domain as an unwanted referral, filter internal traffic by current IP ranges, and audit the top sources monthly.',
      'why': 'Direct is the bucket that catches everything unattributed, so it grows when tagging breaks rather than when brand grows. The audit that catches it is a top 30 source and medium list, read once a month, looking for providers and your own domains.',
     },
     {
      'title': 'Shipping events without a schema',
      'wrong': 'Three teams add events as they need them: Purchase, purchase_complete and order_placed all mean the same thing, item names go in a parameter called product in one place and item_name in another, and no report can be built without a mapping table nobody maintains.',
      'right': 'Keep a versioned event schema in the repository, use the recommended names where one exists, review additions like an API change, and generate the client helper from the schema so a typo cannot ship.',
      'why': 'Event names are a public interface to every report, dashboard and export that will ever exist. You catch the drift by listing the event names and parameter keys actually received each month and diffing them against the schema in the repository.',
     },
     {
      'title': 'Comparing GA4 to finance without naming the gaps',
      'wrong': 'A deck shows GA4 revenue next to payment provider revenue and the difference is dismissed as attribution. Nobody knows that 6 percent of it is blocked collection and 1.4 percent is refunds recorded later, so nobody trusts either number.',
      'right': 'Publish one money number from the reconciled warehouse, keep GA4 for rates and funnels, and print the measured gap with its components on the report that compares them.',
      'why': 'An unexplained gap discredits every number in the deck, including the ones that are right. The check is a monthly reconciliation with the gap broken into collection loss, refunds, time zone and currency, each measured rather than assumed.',
     },
    ],
    'interview': [
     {
      'q': 'What is GA4 actually recording?',
      'a': 'Events. Each one has a name, a timestamp, parameters, and the identifiers of the user and session it belongs to. Reports are groupings over that stream, so a missing or duplicated event changes a report without changing anything in the interface. The three scopes to keep straight are event, session and user, because a parameter applied at the wrong scope is how a landing page ends up attributed to everything a person does later.',
     },
     {
      'q': 'Revenue in GA4 is 8 percent above the payment provider. How do you investigate?',
      'a': 'Define both numbers first: gross or net, refunds included or not, which time zone, which currency rate. Then quantify the two expected gaps, blocked collection and refunds recorded later, and the two unexpected ones, duplicate purchase events and wrong units. The transaction level comparison finds duplicates, and the daily reconciliation against the order table gives the size of the rest.',
     },
     {
      'q': 'A purchase event is firing twice. What are the causes and the fix?',
      'a': 'Usually a confirmation page that reloads, a client and server both sending, or a single page app that re-renders on navigation. The fix is to send transaction_id on every purchase so GA4 deduplicates, plus a client guard so the same session does not send it twice, plus the server path keyed to the same id. Then reconcile daily so a regression is caught the next morning.',
     },
     {
      'q': 'How would you design event collection so an ad blocker cannot remove it?',
      'a': 'Move the events that feed money reports to a first party endpoint on your own domain, and forward them server side through the Measurement Protocol or a server side GTM container. Keep a stable client_id or user_id so the session still stitches, and keep the browser path for page views where the loss does not distort a decision. The trade is that you now own deduplication, so every event that exists in both paths needs one key that both use.',
     },
     {
      'q': 'What is thresholding and when does it bite?',
      'a': 'It is Google removing rows from small segments so an individual cannot be identified, which happens when signals or demographics are on and the segment is small. It bites when you slice a report by a demographic dimension to investigate a problem, because the slice you need is exactly the one that gets removed. The answer is to take the question to the BigQuery export, where nothing is removed.',
     },
     {
      'q': 'Why do the numbers in an exploration not match the standard report?',
      'a': 'Three usual reasons: sampling in the exploration over a long range, thresholding on a small segment, and a different date range definition because of the property time zone. There is also the identity setting, which changes whether a session counts once or twice. If the number matters, compute it in the warehouse rather than reconciling two interfaces.',
     },
     {
      'q': 'Design the funnel instrumentation for a checkout you own end to end.',
      'a': 'An explicit event per step fired at the action: view_item, add_to_cart, begin_checkout, add_payment_info, purchase. Each carries currency, value and the items array with item_id and quantity, and purchase carries transaction_id. The events are declared in a versioned schema and the client helper is generated from it. Server side collection covers the money events, and a daily query compares purchase count and value against the order table.',
     },
     {
      'q': 'How do you handle consent without losing all your data?',
      'a': 'Consent mode with a default of denied for everything except what is strictly necessary, updated when the person chooses, so Google can send cookieless pings and model the gap. I would report the modelled and observed numbers separately rather than blending them, and I would keep the money measurement on the server where consent for analytics is recorded and stored with the event.',
     },
     {
      'q': 'A stakeholder says the report is wrong because their own browser test did not appear. What do you do?',
      'a': 'Check the three usual causes: an internal traffic filter excluding their IP, a consent choice blocking the tag, or a report latency of up to a day. Then look in the realtime view and in the warehouse for their session. If it is a filter, that is working as designed and the fix is a test property, not a change to production filters.',
     },
     {
      'q': 'How would you reconcile analytics with the warehouse every month?',
      'a': 'Take the order table as the money source of truth, compare purchase count and value by day and by transaction id, and split the gap into collection loss, refunds recorded later, time zone boundary and currency conversion. Publish the gap with its components, set a threshold above which it opens a ticket, and keep GA4 for rates and funnels rather than totals.',
     },
     {
      'q': 'What are the three properties of a GA4 audience that decide whether a campaign works?',
      'a': 'Membership is not retroactive, so it has no members until users qualify after creation. Membership can be exported to Ads as a remarketing list, which makes the audience the bridge to media. And it can only use the events and parameters you actually send, so a high-value audience needs a value parameter or it cannot be defined.',
     },
     {
      'q': 'Why will GA4 and Universal Analytics never agree on the same month?',
      'a': 'Because the unit changed from session to event, views became separate properties, identity resolution changed with user_id, conversions replaced goals, and the attribution window and retention differ. A parallel run diverges by design, so the useful comparison is direction and ratio rather than equality.',
     },
     {
      'q': 'How does cross-domain tracking break in practice?',
      'a': 'The linker decorates outbound links with a _gl parameter and the second domain accepts it, so anything that drops the query string breaks the chain: a redirect, a form POST, a hand-built link. The second domain then appears as its own referral source unless it is on the unwanted referrals list, and a payment provider that returns to your domain does the same.',
     },
    ],
    'practice': [
     {
      'task': 'Build a daily reconciliation between GA4 purchase events and your order table: compare counts and values by day and by transaction id, and break the gap into duplicates, missing events, refunds and time zone boundary.',
      'good': 'A query that outputs one row per day with the GA count, the database count, the gap percentage and the split, and a ticket that opens itself when the gap exceeds a threshold. The good version names the duplicate transaction ids rather than only counting them.',
     },
     {
      'task': 'Instrument one funnel end to end with an event schema in the repository: view_item, add_to_cart, begin_checkout, add_payment_info, purchase, generated client helper, and a server side path for purchase with the same transaction_id.',
      'good': 'A schema file that a reviewer can read, a generated helper so a typo cannot ship, a funnel that matches the server side counts for each step, and a purchase that cannot be double counted from either path.',
     },
     {
      'task': 'Stand up the BigQuery export and build one flattening view over events with session id, transaction id, value, source, medium and device, then write the landing page performance report on top of it.',
      'good': 'One view that every analyst uses, so two people cannot compute the same metric differently, and a report with sessions, conversion rate, revenue and revenue per session per landing page, with the data lag printed on it.',
     },
    ],
    'next': [
     [
      'Google Tag Manager',
      '/skill/google-tag-manager/',
     ],
     [
      'SEO',
      '/skill/seo/',
     ],
    ],
}
