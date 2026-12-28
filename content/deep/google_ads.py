# -*- coding: utf-8 -*-
"""Deep page: Google Ads."""

from diagrams import chain, steps

PAGE = {
 'title': 'Google Ads',
 'standfirst': 'Google Ads looks like a marketing tool and behaves like a distributed system with a bidding algorithm on top. The bids are set by a model you cannot see, the conversions it learns from arrive from your site, and the spend lands in a bill you have to reconcile. Almost every account that underperforms is not badly bid: it is badly measured, and the algorithm is optimising honestly towards a number that is wrong.',
 'what': {
  'plain': 'Google Ads is an auction plus a reporting system. You declare campaigns, ad groups, keywords or products, and a bid or a target. At query time an auction decides whether your ad shows and what you pay, using a score that combines your bid with expected click through rate, ad relevance and landing page experience. Then a conversion tag on your site tells Google what happened afterwards, and the bidding strategies learn from those signals. The engineering work is the signal: what counts as a conversion, what value it carries, whether it is counted once, and whether the offline half of it ever arrives.',
  'picture': 'A brand turns on target ROAS with values taken from a tag that sends revenue in paise. The bidder reads a 189,000 rupee order as a 189,000 rupee conversion when the order was 1,890, so it bids aggressively on anything that looks like it converts and burns the budget in a week. Nothing errored. The tag was configured by someone who did not know the database stores minor units, and the algorithm did exactly what it was told.',
  'aside': 'The interview version of this is a measurement question: how do you know your conversion data is right. The answer that lands is reconciliation against orders and a deduplication key, not a discussion about bid strategies.',
 },
 'why': {
  'problem': 'The bidding algorithm is a consumer of your data, and it has no way to know your data is wrong. A duplicated conversion makes a keyword look twice as good. A missing offline conversion makes a keyword that drives phone orders look worthless. A value sent in the wrong unit makes a cheap order look like a luxury one. All three are code bugs in the measurement layer, and all three are invisible in the interface, which shows a number going up and calls it performance.',
  'before': 'Before automated bidding, a human set bids and a human noticed when something was off, because they were looking at the same numbers every day. Automation removed that loop: the model reallocates budget hourly towards whatever the conversion signal says is working, so a bad signal propagates across the account within days and the person who would have noticed is now reading a report the model produced.',
  'aside': 'There is a second engineering surface people ignore: the feed. Shopping and Performance Max campaigns are driven by a product feed generated from your catalogue, and every price, availability and title in it is a claim that has to match the landing page. A feed pipeline is a data product with freshness, validation and reconciliation requirements, and it usually has none of them.',
 },
 'concepts': [
  {'name': 'The auction: how an ad is chosen',
   'body': 'Every search is an auction, and the auction does not simply go to the highest bid. Your position and your price come from a score that combines your bid with an estimate of how likely your ad is to be clicked, how relevant it is to the query, and how the landing page performs. The practical consequences are three. A high bid with a poor expected click rate can lose to a lower bid with a better ad, which is why bid increases sometimes change nothing. Your cost is set by the advertiser below you rather than by your own bid, so raising a bid usually raises your position and only sometimes your price. And the auction has a threshold: below it you get no impression at all, and the report calls that lost impression share to rank, which is a different problem from lost impression share to budget. The two numbers matter because they have opposite fixes. Lost to budget means you ran out of money and the answer is more budget or tighter targeting. Lost to rank means the auction did not want you and the answer is relevance, landing page or bid, in that order. Read them before touching anything, because a campaign that is losing 60 percent of impressions to budget is not a campaign with an ad problem.',
   'code': '''-- impression share, split by the two reasons, which need opposite fixes
SELECT campaign.name,
       metrics.search_impression_share,
       metrics.search_budget_lost_impression_share,
       metrics.search_rank_lost_impression_share
FROM campaign
WHERE segments.date DURING LAST_30_DAYS
  AND campaign.status = 'ENABLED'
ORDER BY metrics.search_budget_lost_impression_share DESC;''',
   'lang': 'sql'},
  {'name': 'Quality score and what it rewards',
   'body': 'Quality score is a diagnostic, not a lever. It is reported as a number from one to ten built from three components: expected click through rate, ad relevance and landing page experience. Two things about it are worth knowing before you spend a week optimising it. It is computed at the keyword level against the queries it matched, so the same keyword can have a different score in different ad groups, and it is a snapshot of historical performance rather than a prediction for today. That means the way to move it is to change what it measures: put the keyword in an ad group whose ads actually answer it, and send the click to a page that answers it quickly. The engineering contribution is the landing page half, which is where quality score and Core Web Vitals overlap: a page that takes four seconds to show the thing the ad promised scores badly and converts badly for the same reason. The trap is chasing the score directly with ad copy that repeats the keyword, which can lift expected click rate while lowering the conversion rate, so you win cheaper clicks that do not buy anything. Track cost per conversion, not quality score, and treat the score as the explanation when the cost moves.',
   'code': '''-- the three components, per keyword, next to what actually matters
SELECT ad_group_criterion.keyword.text,
       metrics.historical_quality_score,
       metrics.historical_creative_quality_score,
       metrics.historical_landing_page_quality_score,
       metrics.cost_micros / 1e6 AS cost,
       metrics.conversions,
       metrics.cost_micros / 1e6 / NULLIF(metrics.conversions, 0) AS cost_per_conv
FROM keyword_view
WHERE segments.date DURING LAST_30_DAYS
ORDER BY cost_per_conv DESC
LIMIT 50;''',
   'lang': 'sql'},
  {'name': 'Match types and negative keywords',
   'body': 'Match types decide which queries your keyword is allowed to answer, and the defaults have drifted towards matching more than you expect. Exact match still matches close variants including reorderings and misspellings. Phrase match matches the meaning, not the string. Broad match will find traffic you never imagined, which is either the best or the worst thing in the account depending on whether the conversion signal can tell good from bad. The control that makes broad match safe is the negative keyword list, and the input is the search terms report: the actual queries that triggered your ads, which is the only place the truth about match types lives. The discipline is a weekly loop. Read the search terms, add negatives for the queries that spent money and could not convert, promote the queries that converted to their own exact match keyword, and keep a shared negative list for the categories you never want. The engineering version of this is a pipeline: pull search terms through the API, join them to conversions, propose negatives above a spend threshold with no conversions, and record every change with who made it and why, because a negative list nobody can audit is how an account slowly strangles its own best traffic.',
   'code': '''# weekly negative keyword proposals, from spend with no conversions
SELECT search_term_view.search_term,
       campaign.name,
       SUM(metrics.cost_micros) / 1e6 AS cost,
       SUM(metrics.conversions) AS conversions,
       SUM(metrics.clicks) AS clicks
FROM search_term_view
WHERE segments.date DURING LAST_7_DAYS
GROUP BY 1, 2
HAVING cost > 500 AND conversions = 0 AND clicks >= 20
ORDER BY cost DESC;''',
   'lang': 'sql'},
  {'name': 'Bidding strategies and their constraints',
   'body': 'A bidding strategy is a control loop with a target, and every target has a requirement it will not tell you about until it fails. Target CPA and target ROAS both need conversion volume to learn: below roughly thirty conversions in thirty days a portfolio target is guessing, and Google will tell you the campaign is limited by conversion volume if you look. Maximise clicks needs nothing and optimises the wrong thing. Manual CPC still exists and is still right for a campaign with no reliable conversion signal, which is more campaigns than admit it. The constraints that break strategies in practice are three. Data quality, because the model optimises whatever you send it, including duplicates and wrong values. Attribution windows, because a target set on a fourteen day window behaves differently from one set on a click only window, and changing the window changes the number the model is chasing. And budget, because a target ROAS with a budget that cannot fund the volume it needs will simply spend the budget at the wrong moments. Change one thing at a time, give a strategy two weeks to learn before judging it, and record what you changed, because an account where three people adjust targets weekly has no strategy at all, only noise.',
   'code': '''# what the strategy is allowed to do, recorded like a config change
# campaign: search_brand_in
# strategy: tROAS 4.5, window 30d click, budget 12,000/day
# requirement: >= 30 conversions / 30 days  (actual: 41)
# changed: 2026-12-01 by ops, previous tROAS 5.2, reason: losing IS to rank on 3 core terms
# next review: 2026-12-15, do not touch before then''',
   'lang': 'text'},
  {'name': 'Conversion tracking and attribution',
   'body': 'A conversion action is a claim that something valuable happened, with a value attached, sent to Google from your site or from your backend. Three decisions in that sentence cause most of the damage. What counts: a page view of the thank you page is not an order, and a tag that fires on a reload counts twice. What value: the order total after discount and before tax, in major units, or the margin if you are bidding to profit, and the same value everywhere. And how it is deduplicated: a purchase can arrive from a browser tag and from an offline upload, and if both are accepted you have taught the bidder that your site converts twice as often as it does. Offline conversion uploads are the half that most accounts get wrong: a lead that closes in a call centre three weeks later has to be uploaded with its click identifier, inside the window the click identifier is valid for, and matched to the same conversion action so it is not counted as a new one. The engineering work is a job that takes the order or lead record, uploads it with the identifier and the value, records the upload, and refuses to upload the same identifier twice.',
   'code': '''# offline conversion upload, deduplicated on the click id and the order
def upload_conversion(row):
    if db.exists("uploaded", click_id=row.gclid, order=row.order_id):
        return "already_uploaded"
    resp = api.conversion_uploads().upload(
        customerId=CID,
        conversionUpload=[{
            "gclid": row.gclid,
            "conversionAction": f"customers/{CID}/conversionActions/{ACTION}",
            "conversionDateTime": row.paid_at.strftime("%Y-%m-%d %H:%M:%S+00:00"),
            "conversionValue": row.total_paise / 100,     # major units, always
            "currencyCode": "INR",
            "orderId": row.order_id,
        }],
    ).execute()
    db.record("uploaded", click_id=row.gclid, order=row.order_id, at=now())
    return resp''',
   'lang': 'python'},
  {'name': 'Shopping and feed management',
   'body': 'A Shopping campaign is driven by a feed, not by keywords, so the feed is the targeting. The Merchant Center feed carries an id, a title, a description, a link, an image, a price, an availability and a brand for every product, and each of those is a claim that Google checks against the landing page. A price in the feed that does not match the price on the page is a disapproval, and disapprovals are silent: the product simply stops showing. The three attributes that decide performance are the title, because that is what matches the query, the price and availability, because a product advertised as in stock that is not is a wasted click and a bad experience, and the product type and Google category, because they decide which campaigns can bid. The engineering work is a pipeline: generate the feed from the catalogue on a schedule, validate every required attribute before publishing, and reconcile the feed price against the page price every day. The freshness requirement is the one people miss: a flash sale that changes prices at 10am needs the feed to change at 10am, and a nightly rebuild will spend the day advertising the price from the night before.',
   'code': '''# feed row generated from the catalogue, validated before publish
def feed_row(p):
    assert p.title and len(p.title) <= 150
    assert p.image_url.startswith("https://")
    assert p.price_paise > 0 and p.availability in ("in_stock", "out_of_stock")
    return {
        "id": p.sku, "title": f"{p.brand} {p.title}", "description": p.short_desc,
        "link": f"https://shop.example.com/products/{p.slug}",
        "image_link": p.image_url,
        "price": f"{p.price_paise / 100:.2f} INR",
        "availability": p.availability,
        "brand": p.brand, "condition": "new",
        "google_product_category": p.google_category,
    }

# and the daily reconciliation that catches a stale feed
-- SELECT f.sku, f.price, p.price_paise / 100 AS page_price
-- FROM feed_snapshot f JOIN products p USING (sku)
-- WHERE f.price <> p.price_paise / 100;''',
   'lang': 'python'},
  {'name': 'Scripts and automation',
   'body': 'Scripts are JavaScript that runs inside your account on a schedule, and they are the cheapest automation available for the work that is too small for a service and too repetitive for a person. The things worth automating are the ones with a rule you can state: pause keywords that spent above a threshold with no conversions, adjust a bid to a position target, alert when a campaign stops spending, annotate the account when a deploy happens. The things not worth automating are anything that needs judgement, because a script that pauses keywords by a rule will eventually pause a keyword that was about to convert, and nobody will be watching. Two constraints shape what you write. Scripts run with a time limit and a quota, so a loop over ten thousand keywords has to be batched and resumable. And every script that changes the account needs a log outside the account, because the change history shows what changed and not why. The same logic belongs in the API when the volume or the scheduling outgrows scripts, and the migration is usually triggered by a timeout rather than a design decision.',
   'code': '''// pause keywords that spent without converting, and log the reason outside the account
const COST_LIMIT = 500;         // account currency
const CLICK_LIMIT = 25;
const since = formattedDate(-14);
const report = AdsApp.report(
  `SELECT AdGroupCriterionId, Criteria, CampaignName, AdGroupName, Cost, Clicks, Conversions
   FROM KEYWORD_VIEW WHERE Segments.Date DURING LAST_14_DAYS`);
const rows = report.rows();
while (rows.hasNext()) {
  const r = rows.next();
  if (Number(r.Cost) < COST_LIMIT || Number(r.Clicks) < CLICK_LIMIT || Number(r.Conversions) > 0) continue;
  const kw = AdsApp.keywords().withIds([r.AdGroupCriterionId]).get().next();
  kw.pause();
  logToSheet({ campaign: r.CampaignName, keyword: r.Criteria, cost: r.Cost, action: "paused", since });
}''',
   'lang': 'js'},
  {'name': 'Campaign structure and budget',
   'body': 'Structure is the shape of the account, and it decides what the algorithm can learn and what a human can control. The rules that hold up: one theme per ad group so the ad can answer the query, campaigns split by budget and by target rather than by convenience, and brand traffic separated from non brand because their economics are completely different and blending them hides both. Budget is the other half and it is where pacing lives. A daily budget is a target rather than a cap, and a campaign can spend up to twice it on a given day, which means a campaign that looks fine weekly can be overspending on the two days it matters. Shared budgets let campaigns compete for one pot, which is right when they are substitutes and wrong when one of them is a brand campaign that must never be starved. The engineering view is that structure is a mapping from intent to budget, and every exception you add is a rule the model has to learn around. Fewer, cleaner campaigns with honest signals beat a segmented account with a conversion action per ad group, which is a pattern people build because it makes the report look organised while it starves every model in it of data.',
   'code': '''-- pacing: spend against budget, by day, for campaigns that overspend
SELECT campaign.name, segments.date,
       metrics.cost_micros / 1e6 AS cost,
       campaign_budget.amount_micros / 1e6 AS daily_budget
FROM campaign
WHERE segments.date DURING LAST_14_DAYS
  AND metrics.cost_micros > campaign_budget.amount_micros * 1.3
ORDER BY segments.date DESC;''',
   'lang': 'sql'},
 ],
 'worked': [
  {'title': 'The conversion that was counted three times',
   'problem': 'A brand runs a gtag purchase conversion, a GTM purchase tag and a nightly offline upload of the same orders. Reported conversions are 2.8 times the order table, cost per acquisition looks excellent, and the team has tripled the budget. Find the duplication and fix the signal without losing the offline data that is genuinely needed.',
   'steps': [
    {'text': 'Compare conversion counts against orders by day and by identifier, so the duplication is a set problem rather than a total.',
     'code': '''SELECT day,
       SUM(CASE WHEN source = 'gtag' THEN 1 ELSE 0 END)    AS gtag_conversions,
       SUM(CASE WHEN source = 'gtm' THEN 1 ELSE 0 END)     AS gtm_conversions,
       SUM(CASE WHEN source = 'offline' THEN 1 ELSE 0 END) AS offline_uploads,
       (SELECT COUNT(*) FROM orders WHERE DATE(placed_at) = day) AS orders
FROM conversion_log GROUP BY day ORDER BY day DESC LIMIT 14;''',
     'lang': 'sql'},
    {'text': 'Keep one online path and one offline path, with the order id as the shared key, and let the offline upload carry only the orders that never fired online.',
     'code': '''def should_upload_offline(order):
    return not db.exists("conversion_log", order_id=order.id, source="online")

# and the online tag carries the same order id so Google can deduplicate
gtag("event", "conversion", { send_to: "AW-XXXX/YYYY", transaction_id: order.id,
                              value: order.total_paise / 100, currency: "INR" });''',
     'lang': 'js'},
    {'text': 'Reconcile daily and treat any ratio above 1.05 as a bug, because the bidder is learning from it.',
     'code': '''SELECT day, conversions, orders,
       ROUND(1.0 * conversions / NULLIF(orders, 0), 3) AS ratio
FROM recon_ads ORDER BY day DESC LIMIT 30;
-- a ratio above 1.05 opens a ticket; below 0.9 means conversions are being lost''',
     'lang': 'sql'},
   ],
   'final': 'With one online path, one offline path and an order id on both, the ratio settled at 1.02 and cost per acquisition rose to its true value, which was 2.6 times what the account had believed. The budget was cut back to what the unit economics supported, and the account stopped buying conversions that never existed.'},
  {'title': 'The offline conversions that never landed',
   'problem': 'A high value B2B product sells through a form, and the sale closes in a sales team two to six weeks later. Offline conversions are uploaded weekly by a spreadsheet and a manual API call. Target CPA never learns, the campaign is limited by conversion volume, and the sales team insists the channel works. Work out what is wrong and build the path properly.',
   'steps': [
    {'text': 'Check the click identifier and the window: a click id is only valid for a limited period, and a six week close on a 30 day window loses most of the matches.',
     'code': '''SELECT DATE_TRUNC('week', lead.created_at) AS week,
       COUNT(*) AS leads,
       COUNT(*) FILTER (WHERE lead.closed_at - lead.created_at > INTERVAL '30 days') AS closed_after_window,
       COUNT(*) FILTER (WHERE lead.gclid IS NULL) AS no_click_id
FROM leads GROUP BY 1 ORDER BY 1 DESC;''',
     'lang': 'sql'},
    {'text': 'Upload on the event that matters, within the window, from the CRM rather than a spreadsheet, with a dedupe record.',
     'code': '''def nightly_upload():
    for lead in crm.closed_since(hours=24):
        if not lead.gclid or lead.closed_at - lead.clicked_at > timedelta(days=30):
            record_skip(lead, reason="outside_window")
            continue
        upload_conversion(lead)          # keyed on gclid + lead id''',
     'lang': 'python'},
    {'text': 'Feed the bidder something it can learn from in the meantime: a qualified lead conversion that fires at form submit with a modelled value, and the closed deal as a second, separate action.',
     'code': '''# two actions, two meanings
# lead_qualified: fires on form submit, value = expected value * close rate, primary for bidding
# deal_closed:    offline upload from CRM, value = actual, secondary (observation only)
# and the expected value is recomputed monthly from the actuals''',
     'lang': 'text'},
   ],
   'final': 'Uploading nightly from the CRM inside the identifier window took matched conversions from 31 to 88 percent, and the modelled lead value gave the bidder enough volume to learn before any deal closed. Cost per closed deal fell 34 percent over two months, and the campaign stopped reporting limited by conversion volume.'},
  {'title': 'The feed that advertised yesterday price',
   'problem': 'A retailer rebuilds the Merchant Center feed nightly at 2am. A flash sale starts at 10am and changes 4,000 prices, the pages update immediately, the feed does not. Disapprovals appear for price mismatch, Shopping impressions collapse by 40 percent for the day, and the same thing happens at every sale.',
   'steps': [
    {'text': 'Confirm the mismatch and its cause rather than assuming a policy problem.',
     'code': '''SELECT COUNT(*) AS mismatches
FROM feed_snapshot f JOIN products p USING (sku)
WHERE f.price <> p.price_paise / 100 AND p.active = 1;
-- 4,012 rows, all updated in the last 6 hours''',
     'lang': 'sql'},
    {'text': 'Make the feed a function of the catalogue rather than a nightly job, and trigger a partial update on any price or availability change.',
     'code': '''# on product change, queue a partial feed update for that sku
def on_product_changed(p):
    queue.push("feed_partial", {"sku": p.sku, "price": p.price_paise / 100,
                                "availability": p.availability})

# and a reconciliation that runs hourly, not nightly
-- SELECT f.sku FROM feed_snapshot f JOIN products p USING (sku)
-- WHERE f.price <> p.price_paise / 100;''',
     'lang': 'python'},
    {'text': 'Validate before publish, so a bad attribute is caught in your pipeline rather than by a disapproval three hours later.',
     'code': '''def validate(row):
    errors = []
    if not row["title"] or len(row["title"]) > 150: errors.append("title")
    if row["price"] <= 0: errors.append("price")
    if row["availability"] not in ("in_stock", "out_of_stock"): errors.append("availability")
    if errors: raise FeedError(row["id"], errors)''',
     'lang': 'python'},
   ],
   'final': 'With partial updates on change and an hourly reconciliation, price mismatches during the next sale were 12 instead of 4,000, and Shopping impressions held through the day. The standing rule is that the feed is generated from the same catalogue read the page uses, so the two cannot disagree for longer than the update takes.'},
  {'title': 'The target ROAS that learned from the wrong currency',
   'problem': 'A brand sets target ROAS at 4.0 and the campaign spends its budget by 11am every day on broad match traffic. Orders are 1,890 rupees on average, but the conversion value is being sent as 189000 because the tag reads the database column in paise. The bidder thinks every order is worth a hundred times more than it is.',
   'steps': [
    {'text': 'Compare reported conversion value per conversion against average order value from the order table.',
     'code': '''SELECT SUM(metrics.all_conversions_value) / SUM(metrics.conversions) AS reported_aov,
       (SELECT AVG(total_paise) / 100 FROM orders WHERE placed_at >= CURRENT_DATE() - 30) AS real_aov
FROM campaign WHERE segments.date DURING LAST_30_DAYS;
-- reported 189,412  vs  real 1,894''',
     'lang': 'sql'},
    {'text': 'Fix the unit at the single place the tag reads the value, and assert it in a test that compares the tag payload against the order.',
     'code': '''// one helper, used everywhere, converting at the boundary
const toMajor = (paise) => Math.round(paise) / 100;
gtag("event", "conversion", { send_to: "AW-XXXX/YYYY", value: toMajor(order.total_paise),
                              currency: "INR", transaction_id: order.id });

// test: the value sent equals the order total in major units
expect(payload.value).toBeCloseTo(order.total_paise / 100, 2);''',
     'lang': 'js'},
    {'text': 'Reset the target after fixing the signal, because the model has learned a hundred-fold error and needs a clean learning period.',
     'code': '''# change one thing: value unit fixed, tROAS held at 4.0 for 14 days
# then compare cost per conversion and conversion value / cost against the order table
# and record the change so nobody "fixes" the target while it relearns''',
     'lang': 'text'},
   ],
   'final': 'With the value in major units, the bidder stopped treating every order as a luxury purchase: spend spread across the day instead of exhausting by 11am, cost per acquisition settled near the real unit economics, and the ROAS number in the interface finally matched the ROAS the finance team could compute from orders.'},
 ],
 'mistakes': [
  {'title': 'Counting a page view as a conversion',
   'wrong': 'The conversion action fires on the thank you page, so a refresh, a back button and a shared link all count. Reported conversions run 40 percent above orders and the bidder buys more traffic to feed a number that is not real.',
   'right': 'Fire on the event that proves the outcome, carry the order id, and reconcile conversion count against the order table daily with a threshold that opens a ticket.',
   'why': 'A conversion is a claim about money and the bidder acts on it. You catch it by comparing counts, not by reading the interface, which will happily show the inflated number as growth.'},
  {'title': 'Sending conversion value in minor units',
   'wrong': 'The tag reads the database column and sends paise, so a 1,890 rupee order reports as 189,000. Target ROAS bids as if every customer is a luxury buyer and the budget is gone by mid morning.',
   'right': 'Convert to major units in one helper at the boundary where analytics meets the application, and assert the payload against the order in a test.',
   'why': 'The bidder cannot know your unit convention, and the error is a factor of a hundred, which looks like extraordinary performance. You catch it by comparing reported value per conversion against average order value from the order table.'},
  {'title': 'Running a browser tag and an offline upload for the same order',
   'wrong': 'The purchase fires from the site and the same order is uploaded from the CRM a week later, because the offline job was built for leads and never told about web orders. Conversions double and the account looks twice as efficient as it is.',
   'right': 'One online path and one offline path, sharing an identifier, with the offline job skipping anything that already fired online and a dedupe record for every upload.',
   'why': 'Two systems that both claim the same outcome will both be believed. You catch it by reconciling by identifier rather than by total, which shows the same order id appearing under two sources.'},
  {'title': 'Never reading the search terms report',
   'wrong': 'Broad match is switched on to find new traffic, nobody reads the search terms, and 40 percent of spend goes to queries that could never convert. The account looks like it has a landing page problem.',
   'right': 'A weekly loop that reads search terms, adds negatives above a spend threshold with no conversions, promotes converting queries to exact match, and records every change with a reason.',
   'why': 'Match types describe what is allowed, not what happened, and only the search terms report tells you what happened. You catch it by looking at spend concentration in the search terms report, which is a five minute query.'},
  {'title': 'Setting a target on a campaign with no conversion volume',
   'wrong': 'A new campaign gets target CPA on day one with four conversions a week, the target is never met, and someone lowers the target to compensate, which reduces delivery further until the campaign stops serving.',
   'right': 'Start with maximise clicks or manual CPC until there is volume, move to a target only above roughly thirty conversions in thirty days, and give every change two weeks before judging it.',
   'why': 'A control loop with no signal chases noise, and lowering the target makes it chase harder. You catch it by checking the conversion volume against the requirement before the strategy is applied, and by recording changes so the pattern is visible.'},
 ],
 'interview': [
  {'q': 'How does the Google Ads auction actually decide what shows and what you pay?',
   'a': 'A score that combines your bid with expected click through rate, ad relevance and landing page experience decides position against the other eligible ads, and the price is set by what is needed to beat the advertiser below you rather than by your own bid. There is also a threshold below which nothing shows, which is what lost impression share to rank measures.'},
  {'q': 'Conversions are 2.8 times your order count. How do you find out why?',
   'a': 'Reconcile by identifier rather than by total: pull every conversion with its order id and source, group by source, and look for the same order appearing under two sources. The usual causes are a tag that fires on reload, a browser tag plus an offline upload for the same order, and a second tag added by an agency that nobody removed.'},
  {'q': 'A client wants to send offline conversions for deals that close in six weeks. What do you build?',
   'a': 'Two actions with different meanings. A qualified lead conversion that fires at form submit with a modelled value, which gives the bidder volume to learn from, and a closed deal uploaded offline from the CRM with the actual value and the click identifier. The upload has to respect the identifier window, run nightly rather than weekly, and dedupe on the lead id.'},
  {'q': 'What is quality score and would you optimise it directly?',
   'a': 'A one to ten diagnostic built from expected click rate, ad relevance and landing page experience, computed at keyword level against the queries it matched. I would not optimise it directly, because repeating the keyword in the ad lifts click rate without lifting conversion rate. I would use it as the explanation when cost per conversion moves, and fix the ad group theme or the landing page.'},
  {'q': 'Design the pipeline that keeps a Shopping feed correct during a flash sale.',
   'a': 'Generate the feed from the same catalogue read the page uses, validate every required attribute before publish, and send partial updates on any price or availability change rather than waiting for a nightly rebuild. Then reconcile feed price against page price hourly and treat a mismatch as an incident, because the failure mode is silent disapprovals.'},
  {'q': 'When is broad match safe?',
   'a': 'When the conversion signal can tell good traffic from bad and there is a weekly loop reading search terms. Broad match finds queries you would not have written, which is valuable if the signal is honest and expensive if it is not. Without negatives and a search terms review, broad match is a budget leak with a good story.'},
  {'q': 'A campaign is limited by conversion volume. What are your options?',
   'a': 'Either get more volume into the signal or use a strategy that does not need it. More volume means consolidating ad groups and campaigns so the model sees more conversions per decision, adding the offline or phone conversions that are currently invisible, or moving to maximise clicks with manual bid caps while volume builds. Lowering the target makes it worse.'},
  {'q': 'How do you know your conversion tracking is still correct after a release?',
   'a': 'A daily reconciliation between conversions and orders by identifier, a test in the release pipeline that asserts the tag payload carries the order id, value in major units and the right action, and a canary order placed after every deploy whose conversion is checked in the account. The interface will not tell you a tag stopped firing.'},
  {'q': 'What would you automate with scripts and what would you keep manual?',
   'a': 'Automate rules you can state precisely: pausing keywords above a spend with no conversions, alerting when a campaign stops spending, annotating deploys. Keep judgement calls manual, because a script that acts on a rule will eventually act on an exception nobody expected, and the change history will not say why.'},
  {'q': 'A stakeholder says performance dropped after we changed the target. How do you respond?',
   'a': 'I would check what else changed in the same window: budget, bids, creative, landing page, the conversion action, the attribution window. Bidding changes have a learning period of about two weeks, and a change made during a sale is not measurable. If more than one thing changed, the answer is that we cannot attribute it, and the fix is one change at a time with a recorded reason.'},
 ],
 'practice': [
  {'task': 'Build a conversion reconciliation for a Google Ads account: pull conversions and their order identifiers from the account, join them to the order table, and report the ratio by day and by source, with duplicates named rather than counted.',
   'good': 'A daily job that outputs the ratio, the duplicate identifiers and the missing orders, and opens a ticket above 1.05. The good version also shows the reported value per conversion next to the real average order value, which catches a unit error in the same report.'},
  {'task': 'Build an offline conversion upload for a business whose sales close weeks later: nightly job from the CRM, identifier window respected, dedupe record, modelled lead value recomputed monthly from actuals.',
   'good': 'An upload that never sends the same lead twice, skips and logs the ones outside the window, and reports the matched rate. The good version keeps two conversion actions with two meanings rather than blending them into one.'},
  {'task': 'Build a feed pipeline with validation and hourly reconciliation: generate from the catalogue, validate required attributes, push partial updates on change, and compare feed price and availability against the page.',
   'good': 'A pipeline that fails before publishing rather than after a disapproval, a partial update path that runs in seconds for one SKU, and an hourly query whose output is zero rows on a good day.'},
 ],
 'next': [
  ['Google Analytics', '/skill/google-analytics/'],
  ['Google Tag Manager', '/skill/google-tag-manager/'],
 ],
}

VIDEOS = {
 'The auction: how an ad is chosen': {
  'id': 'h3X1wg8bBcU', 'title': 'How Does Google Ads Work - Google Ads Auction System Explained for Beginners',
  'channel': 'Teach Traffic', 'length': '3:23', 'views': '6,685',
  'why': 'Explains the auction and the score behind position in three minutes, which is the mental model everything else on this page assumes. Small channel, and it is accurate where longer videos wander.'},
 'Quality score and what it rewards': {
  'id': 'RCMJyi48F78', 'title': 'How To Improve Google Ads Quality Score for Cheaper Clicks',
  'channel': 'Ben Heath - Google Ads', 'length': '9:48', 'views': '39,595',
  'why': 'Shows the three components and what actually moves them, which is the distinction this concept makes between a diagnostic and a lever. The landing page half of the story is on this page.'},
 'Match types and negative keywords': {
  'id': '_yQoKaP3n_4', 'title': 'How To Choose The RIGHT Google Ads Keyword Match Type',
  'channel': 'Ben Heath - Google Ads', 'length': '11:38', 'views': '39,165',
  'why': 'Match types with real search term examples, including how much broad match now matches, which is the part that costs money. The negative keyword loop is the next video in the same channel and worth the extra ten minutes.'},
 'Bidding strategies and their constraints': {
  'id': 'IKLR3z0dtgs', 'title': "Google Ads Bidding Strategies: The Only Guide You'll Ever Need",
  'channel': 'Grow My Ads', 'length': '25:40', 'views': '47,153',
  'why': 'The longest and most complete treatment of the strategies and their requirements, including the conversion volume problem. Twenty six minutes, and it is the one to watch with the account open.'},
 'Conversion tracking and attribution': {
  'id': 'U3kWbEaRNxg', 'title': 'Google ads conversion tracking with Google Tag Manager (2025)',
  'channel': 'Analytics Mania - Google Analytics & Tag Manager', 'length': '13:59', 'views': '138,210',
  'why': 'A correct end to end setup through GTM, including the deduplication fields, which is where most accounts go wrong. The offline upload path is not covered and is written out on this page.'},
 'Shopping and feed management': {
  'id': 'UcU7Ishu1lY', 'title': 'How To Optimize Your Product Feed & Data In Google Merchant Center',
  'channel': 'KeyCommerce', 'length': '13:09', 'views': '27,378',
  'why': 'Goes attribute by attribute through what the feed needs and what a bad value costs, which is the checklist a feed pipeline has to encode. The pipeline design is on this page.'},
 'Scripts and automation': {
  'id': 'gNNLhbkcr-c', 'title': 'Google Ads Tutorial - Campaign automation with scripts',
  'channel': 'LinkedIn Learning', 'length': '4:40', 'views': '9,122',
  'why': 'Short and it shows a working script with the report it reads, which is enough to start. Old enough that some API names have moved on, and the shape of the thing is unchanged.'},
 'Campaign structure and budget': {
  'id': 'ABnQ4Dc93sQ', 'title': 'The BEST Google Ads Campaign Structure for 2026',
  'channel': 'Ben Heath - Google Ads', 'length': '17:12', 'views': '37,512',
  'why': 'Argues for a specific structure with the reasons, which is more useful than a list of options. The budget pacing half of this concept is on the page because no video treats it as an engineering problem.'},
}

DIAGRAMS = {"concept": {
 'The auction: how an ad is chosen': {
  'svg': chain([
   {"t": "Query", "s": "a search with intent and context", "f": "fails here: no keyword in the account can match the query at all"},
   {"t": "Eligibility", "s": "campaign, budget, targeting, policy", "f": "fails here: the campaign is out of budget by 11am and never enters"},
   {"t": "Score", "s": "bid combined with expected click rate and relevance", "f": "fails here: a high bid loses to a better ad and the bid gets raised again"},
   {"t": "Price", "s": "set by the advertiser below you", "f": "fails here: the price is assumed to be the bid, so the report is read wrong"},
   {"t": "Outcome", "s": "impression, click, and a conversion signal later", "f": "fails here: the conversion never arrives, so the auction learns nothing"},
  ]),
  'caption': "A query through the auction, and the five places an advertiser loses without an error.",
  'steps': steps(
   ("Query", "is what the person typed, with their intent and their context", "a query the account might match", "no keyword or feed item can match it, so the account is invisible for the demand it wanted, and the search terms report shows nothing because nothing ran"),
   ("Eligibility", "checks campaign status, budget, targeting, schedule and policy", "an eligible ad or nothing", "the daily budget is spent by mid morning, so the campaign misses every afternoon query and the report shows lost impression share to budget"),
   ("Score", "combines the bid with expected click rate, ad relevance and landing page experience", "a rank against the other ads", "the bid is raised to fix a relevance problem, which raises cost and does not fix position, and the loop repeats weekly"),
   ("Price", "is set by what is needed to beat the advertiser below, not by your bid", "a cost per click", "the team assumes cost equals bid, so a lower bid is expected to lower cost proportionally and the model is misunderstood"),
   ("Outcome", "records the impression and, if the tag fires, the conversion that the bidder learns from", "signal for the next auction", "the conversion is missing or duplicated, so every subsequent auction is priced on a false belief about what worked"),
  ),
 },
 'Conversion tracking and attribution': {
  'svg': chain([
   {"t": "Order", "s": "payment succeeds, order id exists", "f": "fails here: the confirmation page reloads and fires again"},
   {"t": "Tag", "s": "sends action, value, order id", "f": "fails here: value is sent in minor units"},
   {"t": "Dedupe", "s": "one conversion per order id", "f": "fails here: the offline upload sends the same order again"},
   {"t": "Bidder", "s": "learns from the value it received", "f": "fails here: the model optimises towards an inflated number"},
   {"t": "Reconciliation", "s": "conversions against orders, daily", "f": "fails here: nobody compares, so the error runs for a quarter"},
  ]),
  'caption': "One order to one bid decision, and the four places the number changes meaning.",
  'steps': steps(
   ("Order", "is the fact: a payment succeeded and an order id exists", "a record with an id and a total", "the confirmation page fires on load, so a refresh produces a second event for the same order"),
   ("Tag", "sends the conversion action, the value and the order id to Google", "a conversion with a value attached", "the value is read from a column in minor units, so a 1,890 rupee order reports as 189,000 and the bidder believes every customer is a luxury buyer"),
   ("Dedupe", "accepts one conversion per order id across every source", "one conversion for one order", "an offline upload sends the same order from the CRM a week later, and both are accepted, so the order counts twice"),
   ("Bidder", "reallocates budget towards what the signal says works", "bids and budgets that reflect the signal", "the signal is inflated or incomplete, so the model does exactly what it was told and the account spends against a fiction"),
   ("Reconciliation", "compares conversions and values against the order table every day", "the gap and its components", "no comparison exists, so the error is discovered by finance a quarter later, after the budget has moved"),
  ),
 },
}, "company": {
 'A D2C brand and its conversion signal': {
  'svg': chain([
   {"t": "Checkout", "s": "payment confirmed, order written", "f": "fails here: the confirmation route renders twice"},
   {"t": "Browser tag", "s": "conversion with order id and value", "f": "fails here: value in paise, no order id"},
   {"t": "Offline job", "s": "CRM uploads the same orders", "f": "fails here: no check against the online path"},
   {"t": "Bidder", "s": "tROAS on an inflated value", "f": "fails here: the target is met on paper and missed in the bank"},
   {"t": "Finance", "s": "spend against orders, monthly", "f": "fails here: the monthly review is the first time anyone compares"},
  ]),
  'caption': "A purchase from checkout to a bid decision, and the three places the value stops being true.",
  'steps': steps(
   ("Checkout", "confirms payment and writes the order, which is the only place the truth exists", "an order row with an id and a total", "the confirmation route renders twice on a refresh, so the client fires two events for one order and the page has no idea"),
   ("Browser tag", "sends the conversion action with a value and an identifier", "a conversion Google can attribute", "the value is taken from the database column in minor units and the order id is omitted, so the conversion cannot be deduplicated and is a hundred times too valuable"),
   ("Offline job", "uploads closed orders from the CRM for attribution", "a second path for the same outcome", "the job was built for leads and never checks whether the order already fired online, so the same purchase is counted twice"),
   ("Bidder", "adjusts bids and budget to hit the target on the values it received", "spend allocation", "the target is satisfied against a number that is 2.8 times reality, so the budget triples and the unit economics do not"),
   ("Finance", "reconciles spend against orders and margin", "the first honest comparison", "the review happens monthly, so a signal error discovered there has already cost a month of spend and a quarter of learning"),
  ),
 },
}}

COMPANY = [
 {'title': 'A D2C brand and its conversion signal',
  'context': 'A D2C brand spends about 40 lakh a month on Google Ads across search, Shopping and Performance Max, with 3,900 orders a month and a Shopify storefront on a custom checkout. Conversion tracking runs through GTM with a gtag purchase event, plus a nightly CRM upload for the wholesale and phone orders that close later. Their incidents are all one of three: a conversion counted twice, a value in the wrong unit, or a keyword that looks worthless because its orders arrive offline.',
  'flow': [
   {'step': 'One purchase event, with the order id and the value in major units, sent from the checkout rather than the confirmation route.',
    'code': '''// fired from the checkout success handler, not from a page effect
gtag("event", "conversion", {
  send_to: "AW-123456789/AbCdEf",
  transaction_id: order.id,
  value: order.total_paise / 100,          // major units, one helper
  currency: "INR",
  items: order.lines.map(l => ({ id: l.sku, price: l.price_paise / 100, quantity: l.qty })),
});''',
    'lang': 'js'},
   {'step': 'The offline upload skips anything that already fired online, and records what it sent.',
    'code': '''def upload_offline(order):
    if db.exists("conversion_log", order_id=order.id, source="online"):
        return "skipped_online"
    if db.exists("uploaded", order_id=order.id):
        return "skipped_duplicate"
    api.upload_conversion(gclid=order.gclid, value=order.total_paise / 100,
                          order_id=order.id, at=order.paid_at)
    db.record("uploaded", order_id=order.id)''',
    'lang': 'python'},
   {'step': 'A daily reconciliation by identifier, with the ratio and the reported value per conversion on one row.',
    'code': '''SELECT day,
       conversions, orders,
       ROUND(1.0 * conversions / NULLIF(orders, 0), 3)     AS ratio,
       ROUND(conversion_value / NULLIF(conversions, 0), 2) AS reported_value_per_conv,
       ROUND((SELECT AVG(total_paise) / 100 FROM orders WHERE DATE(placed_at) = day), 2) AS real_aov
FROM recon_ads ORDER BY day DESC LIMIT 30;''',
    'lang': 'sql'},
   {'step': 'The target is set only when the volume supports it, and every change is recorded with a reason and a review date.',
    'code': '''# campaign: search_nonbrand
# strategy: tROAS 4.0, 30d click window, budget 45,000/day
# requirement: 30 conversions / 30 days (actual 96)
# changed 2026-12-02: value unit fixed, target held for 14 days to relearn
# next review 2026-12-16''',
    'lang': 'text'},
  ],
  'failures': [
   {'what': 'Conversions ran at 2.8 times the order count for a quarter, cost per acquisition looked like a third of the real number, and the monthly budget was tripled on that basis.',
    'why': 'The purchase fired on the confirmation route, which re-rendered on refresh and on back navigation, and the CRM upload added the same orders again because it had been built for leads and never checked the online path. Nobody reconciled conversions against orders, because the ads report was the only number anyone read.',
    'fix': 'The event moved to the checkout success handler with a transaction id, the offline job skips orders that fired online and dedupes on the order id, and a daily reconciliation opens a ticket above a 1.05 ratio. The ratio has held at 1.02 since.'},
   {'what': 'Target ROAS exhausted the daily budget by 11am for six weeks, and the team kept lowering the target, which made delivery worse rather than better.',
    'why': 'Conversion value was sent from a column storing paise, so every order looked a hundred times more valuable and the bidder bought aggressively on the cheapest traffic it could find. The interface showed an extraordinary ROAS, so the number was never questioned.',
    'fix': 'One helper converts to major units at the boundary, a test asserts the payload value against the order total, and the reconciliation report shows reported value per conversion next to the real average order value. The target was held for fourteen days to relearn.'},
   {'what': 'A keyword that drove a third of wholesale revenue was paused for spending 8,000 rupees with no conversions, and the loss took six weeks to notice.',
    'why': 'Wholesale orders close over the phone and arrive through the CRM upload, which was not wired to that campaign, so the keyword had no conversion signal at all. The optimisation script paused on spend without conversions, exactly as instructed.',
    'fix': 'The offline path now covers every channel, the paused keyword was reinstated, and the pause script excludes keywords whose campaign has offline conversions pending. Any rule that pauses on missing signal now requires the signal to be complete first.'},
  ],
  'question': 'Your ads account reports a cost per acquisition that is a third of what finance can compute from orders. What are the three most likely causes, and what query would you run first?'},
 {'title': 'A marketplace and its feed pipeline',
  'context': 'A marketplace lists 60,000 products from 800 sellers and runs Shopping and Performance Max campaigns driven by a Merchant Center feed. The feed is generated by a nightly job from the product database and uploaded in full each night. Prices change during the day, sellers go out of stock without warning, and the catalogue is edited continuously. Their incidents are all one of three: a price mismatch disapproval, a product advertised as in stock that is not, or a feed that fails entirely because one seller sent a malformed row.',
  'flow': [
   {'step': 'The feed is generated from the same read the product page uses, so a price change cannot land in one place and not the other.',
    'code': '''def feed_rows():
    for p in catalogue.indexable():          # same query the page uses
        yield {
            "id": p.sku, "title": f"{p.brand} {p.title}"[:150],
            "link": f"https://shop.example.com/p/{p.slug}",
            "image_link": p.image_url,
            "price": f"{p.price_paise / 100:.2f} INR",
            "availability": "in_stock" if p.stock > 0 else "out_of_stock",
            "brand": p.brand, "condition": "new",
        }''',
    'lang': 'python'},
   {'step': 'Validation runs per row and per batch, so one seller cannot take the whole feed down.',
    'code': '''def publish(rows):
    good, bad = [], []
    for r in rows:
        try: validate(r); good.append(r)
        except FeedError as e: bad.append(e)
    if len(bad) > 0.02 * len(rows):
        alert("feed rejection rate above 2 percent", sample=bad[:20])
    upload(good)
    record_snapshot(good)''',
    'lang': 'python'},
   {'step': 'Partial updates on change, so a flash sale does not wait for the nightly job.',
    'code': '''def on_price_changed(sku, price_paise, stock):
    queue.push("feed_partial", {"id": sku, "price": f"{price_paise / 100:.2f} INR",
                                "availability": "in_stock" if stock > 0 else "out_of_stock"})''',
    'lang': 'python'},
   {'step': 'An hourly reconciliation against the live catalogue, because a stale feed is silent.',
    'code': '''SELECT f.sku, f.price, p.price_paise / 100 AS page_price, f.availability, p.stock
FROM feed_snapshot f JOIN products p USING (sku)
WHERE f.price <> p.price_paise / 100
   OR (f.availability = 'in_stock' AND p.stock = 0)
LIMIT 100;''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'During a flash sale, 4,000 products advertised yesterday prices for a day, disapprovals spiked, Shopping impressions fell 40 percent, and the campaign reported it as a quality problem.',
    'why': 'The feed was rebuilt nightly at 2am while prices changed at 10am, and the page and the feed read the catalogue at different times. Nobody reconciled the two, so the mismatch was invisible until Google enforced it.',
    'fix': 'The feed is generated from the same catalogue read the page uses, price changes trigger a partial update within seconds, and an hourly reconciliation treats a mismatch as an incident. The next sale produced 12 mismatches instead of 4,000.'},
   {'what': 'Products stayed advertised as in stock for up to 18 hours after sellers sold out, spending budget on clicks that landed on an out of stock page.',
    'why': 'Availability in the feed came from a stock column updated by a separate seller sync, and the feed used a cached snapshot of it. There was no check that the feed agreed with the page a customer would see.',
    'fix': 'Availability is derived from the same stock read the page uses, seller stock changes push a partial feed update, and the hourly reconciliation flags any in stock claim against zero stock. Wasted spend on out of stock products fell by 90 percent.'},
   {'what': 'One seller uploaded a malformed row with a price containing a currency symbol, the whole nightly upload was rejected, and the feed went 26 hours stale for 60,000 products.',
    'why': 'Validation ran on the file as a whole rather than per row, so a single bad record failed the batch. The seller feed had no schema check at ingest either, so the bad value reached the generator.',
    'fix': 'Validation is per row with a rejection budget, so a small number of bad rows are dropped and reported rather than failing the batch, and the seller ingest validates types before storing. A rejection rate above 2 percent alerts, and the feed never fails as a whole.'},
  ],
  'question': 'How would you make a feed pipeline that stays correct while prices change every hour, without uploading 60,000 rows every hour?'},
]

PROJECTS = [
 {'title': 'A conversion reconciliation for an ads account',
  'brief': 'Build a daily job that pulls conversions from the Google Ads API, joins them to your order table by identifier, and reports the ratio, duplicates, missing orders and the reported value per conversion against the real average order value.',
  'time': '5 hours',
  'stack': 'Python 3.12, the Google Ads API client, Postgres, a scheduler, a small report page',
  'steps': [
   {'text': 'Pull conversions with their identifiers and source, not just the total, so a duplicate is a row rather than a gap.',
    'code': '''rows = ga_service.search(customer_id=CID, query="""
  SELECT campaign.name, segments.date, metrics.conversions, metrics.conversions_value,
         segments.conversion_action_name
  FROM campaign WHERE segments.date DURING LAST_30_DAYS""")''',
    'lang': 'python'},
   {'text': 'Join to orders by identifier and classify: matched, duplicate, missing, and value mismatch.',
    'code': '''SELECT day,
       COUNT(*) FILTER (WHERE order_id IS NOT NULL AND n = 1) AS matched,
       COUNT(*) FILTER (WHERE n > 1)                          AS duplicated,
       COUNT(*) FILTER (WHERE order_id IS NULL)               AS unmatched,
       COUNT(*) FILTER (WHERE ABS(value - order_total) > 1)   AS value_mismatch
FROM conversions_joined GROUP BY day ORDER BY day DESC;''',
    'lang': 'sql'},
   {'text': 'Alert on the ratio and on value mismatch separately, because they have different causes and different owners.',
    'code': '''if ratio > 1.05: open_ticket("conversion ratio above threshold", duplicates)
if value_mismatch > 0.01 * matched: open_ticket("value mismatch, check units", sample)''',
    'lang': 'python'},
  ],
  'done': [
   'A daily report with matched, duplicated, unmatched and value mismatched counts per day',
   'A ticket that names the duplicate order ids and the value mismatches rather than only a percentage',
   'A runbook line for each alert naming who owns it: tag owner for duplicates, data team for value units',
  ],
  'learn': 'The ads report is a claim, the order table is evidence, and the reconciliation is the only place the two meet. Build the meeting point before you touch a bid.'},
 {'title': 'An offline conversion path with a modelled lead value',
  'brief': 'For a business whose sales close weeks later, build two conversion actions: a qualified lead fired at form submit with a modelled value, and a closed deal uploaded offline from the CRM. Respect the identifier window, dedupe, and recompute the model monthly from actuals.',
  'time': '7 hours',
  'stack': 'Python 3.12, the Google Ads API, a CRM export, Postgres',
  'steps': [
   {'text': 'Compute the modelled value from actual closed deals rather than a guess, and refresh it monthly.',
    'code': '''SELECT DATE_TRUNC('month', closed_at) AS month,
       COUNT(*) AS closed, SUM(value_paise) / 100.0 AS value,
       COUNT(*) FILTER (WHERE closed)::numeric / COUNT(*) AS close_rate
FROM leads GROUP BY 1 ORDER BY 1 DESC;
# modelled value = average deal value * close rate, recomputed monthly''',
    'lang': 'sql'},
   {'text': 'Fire the lead conversion with that value, as the primary action the bidder optimises on.',
    'code': '''gtag("event", "conversion", { send_to: "AW-123456789/Lead01",
  value: MODELLED_VALUE, currency: "INR", transaction_id: lead.id });''',
    'lang': 'js'},
   {'text': 'Upload the closed deal nightly with the click identifier, skipping anything outside the window and anything already uploaded.',
    'code': '''for lead in crm.closed_since(hours=24):
    if not lead.gclid: record_skip(lead, "no_click_id"); continue
    if lead.closed_at - lead.clicked_at > timedelta(days=30): record_skip(lead, "outside_window"); continue
    if db.exists("uploaded", lead_id=lead.id): continue
    upload(lead); db.record("uploaded", lead_id=lead.id)''',
    'lang': 'python'},
  ],
  'done': [
   'Two conversion actions with distinct meanings, one used for bidding and one for observation',
   'A nightly upload with a match rate reported, skips logged with reasons, and no duplicate uploads',
   'A monthly job that recomputes the modelled value from closed deals and records the change',
  ],
  'learn': 'When the outcome arrives later than the auction, you have to give the bidder a stand in that is honest about being one, and then keep correcting it with reality.'},
 {'title': 'A feed pipeline with validation and partial updates',
  'brief': 'Build a Merchant Center feed pipeline from a catalogue: generate rows from the same read the product page uses, validate per row, publish with a rejection budget, send partial updates on price and stock changes, and reconcile hourly against the live catalogue.',
  'time': '6 hours',
  'stack': 'Python 3.12, Postgres, a queue, the Merchant Center API, a scheduler',
  'steps': [
   {'text': 'Generate from the page read, so the feed and the landing page cannot disagree by construction.',
    'code': '''def rows():
    for p in catalogue.indexable():     # the same function the product route calls
        yield row_for(p)''',
    'lang': 'python'},
   {'text': 'Validate per row with a rejection budget, and alert on the rate rather than failing the batch.',
    'code': '''good = [r for r in rows() if valid(r)]
rate = 1 - len(good) / total
if rate > 0.02: alert("feed rejection rate", rate, sample=invalid[:20])''',
    'lang': 'python'},
   {'text': 'Send partial updates for changed SKUs, and reconcile hourly so a stale feed is detected rather than discovered.',
    'code': '''def on_change(sku):
    queue.push("feed_partial", row_for(catalogue.get(sku)))

# hourly
-- SELECT COUNT(*) FROM feed_snapshot f JOIN products p USING (sku)
-- WHERE f.price <> p.price_paise / 100;''',
    'lang': 'python'},
  ],
  'done': [
   'A feed generated from the page read, with per row validation and a rejection budget',
   'Partial updates that land within seconds of a price or stock change',
   'An hourly reconciliation whose output is zero on a good day and a ticket on a bad one',
  ],
  'learn': 'A feed is a public claim about every product you sell. Treat it like an API contract with the same freshness and validation requirements, because the enforcement is automated and it does not warn you.'},
]

INTERVIEW_KINDS = [
 "system design", "debugging", "system design", "fundamentals", "system design",
 "practical", "debugging", "practical", "practical", "debugging"]
