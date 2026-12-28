# -*- coding: utf-8 -*-
"""Deep page: Google Ads."""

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
     {
      'name': 'The auction: how an ad is chosen',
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
      'lang': 'sql',
     },
     {
      'name': 'Quality score and what it rewards',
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
      'lang': 'sql',
     },
     {
      'name': 'Match types and negative keywords',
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
      'lang': 'sql',
     },
     {
      'name': 'Bidding strategies and their constraints',
      'body': 'A bidding strategy is a control loop with a target, and every target has a requirement it will not tell you about until it fails. Target CPA and target ROAS both need conversion volume to learn: below roughly thirty conversions in thirty days a portfolio target is guessing, and Google will tell you the campaign is limited by conversion volume if you look. Maximise clicks needs nothing and optimises the wrong thing. Manual CPC still exists and is still right for a campaign with no reliable conversion signal, which is more campaigns than admit it. The constraints that break strategies in practice are three. Data quality, because the model optimises whatever you send it, including duplicates and wrong values. Attribution windows, because a target set on a fourteen day window behaves differently from one set on a click only window, and changing the window changes the number the model is chasing. And budget, because a target ROAS with a budget that cannot fund the volume it needs will simply spend the budget at the wrong moments. Change one thing at a time, give a strategy two weeks to learn before judging it, and record what you changed, because an account where three people adjust targets weekly has no strategy at all, only noise.',
      'code': '''# what the strategy is allowed to do, recorded like a config change
# campaign: search_brand_in
# strategy: tROAS 4.5, window 30d click, budget 12,000/day
# requirement: >= 30 conversions / 30 days  (actual: 41)
# changed: 2026-12-01 by ops, previous tROAS 5.2, reason: losing IS to rank on 3 core terms
# next review: 2026-12-15, do not touch before then''',
      'lang': 'text',
     },
     {
      'name': 'Conversion tracking and attribution',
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
      'lang': 'python',
     },
     {
      'name': 'Shopping and feed management',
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
      'lang': 'python',
     },
     {
      'name': 'Scripts and automation',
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
      'lang': 'js',
     },
     {
      'name': 'Campaign structure and budget',
      'body': 'Structure is the shape of the account, and it decides what the algorithm can learn and what a human can control. The rules that hold up: one theme per ad group so the ad can answer the query, campaigns split by budget and by target rather than by convenience, and brand traffic separated from non brand because their economics are completely different and blending them hides both. Budget is the other half and it is where pacing lives. A daily budget is a target rather than a cap, and a campaign can spend up to twice it on a given day, which means a campaign that looks fine weekly can be overspending on the two days it matters. Shared budgets let campaigns compete for one pot, which is right when they are substitutes and wrong when one of them is a brand campaign that must never be starved. The engineering view is that structure is a mapping from intent to budget, and every exception you add is a rule the model has to learn around. Fewer, cleaner campaigns with honest signals beat a segmented account with a conversion action per ad group, which is a pattern people build because it makes the report look organised while it starves every model in it of data.',
      'code': '''-- pacing: spend against budget, by day, for campaigns that overspend
SELECT campaign.name, segments.date,
       metrics.cost_micros / 1e6 AS cost,
       campaign_budget.amount_micros / 1e6 AS daily_budget
FROM campaign
WHERE segments.date DURING LAST_14_DAYS
  AND metrics.cost_micros > campaign_budget.amount_micros * 1.3
ORDER BY segments.date DESC;''',
      'lang': 'sql',
     },
     {
      'name': 'Campaign types: search, Performance Max, display, video',
      'body': 'The campaign type decides where the ad can appear and how much control you keep, and that trade is the whole decision. Search is intent: you bid on the words a person typed, you control the keywords, the match types and the ad copy, and you can see exactly which query triggered the ad. Performance Max is the opposite: you hand over assets, audience signals and a budget, and Google assembles the creative and picks the placements across Search, Shopping, Display, YouTube, Discover and Gmail, reporting at the campaign level with far less query detail. Display is reach and awareness with low intent, sold on impressions and viewability. Video, mostly YouTube, sits between the two, and Demand Gen is the newer name for the social-style placements. The practical rule: search when there is demand to capture and you want control; Performance Max when you have feed and asset volume and want reach beyond your keyword list; display and video when the goal is awareness, measured by reach and brand lift rather than last-click.',
      'code': '''-- one account, every campaign type, and what each one can report
select
  campaign.advertising_channel_type,
  campaign.name,
  metrics.impressions,
  metrics.clicks,
  metrics.cost_micros,
  metrics.conversions,
  metrics.all_conversions
from campaign
where segments.date during last_30_days
  and campaign.status = 'ENABLED'
order by metrics.cost_micros desc;

-- gaql has no expressions in the select list, so cost comes back in micros:
-- divide by 1,000,000 downstream.

-- what the types differ on, in practice:
--
-- SEARCH            keywords, match types, ad copy, search terms report
-- PERFORMANCE_MAX   asset groups, audience signals, no keyword control,
--                   reports at campaign and asset-group level only
-- DISPLAY           placements, topics, audiences; low intent, cheap reach
-- VIDEO             YouTube formats, view rate and view-through conversions
-- DEMAND_GEN        Discover, Gmail, YouTube; social-style creative
--
-- the reporting consequence is the decision: Performance Max cannot tell you
-- which query converted, so it is a poor fit when query-level control is the
-- thing you are buying.''',
      'lang': 'sql',
     },
     {
      'name': 'Audiences and remarketing: first-party lists and the signals you feed them',
      'body': "An audience is a named set of people, built either from your own first-party data (a customer match list uploaded from CRM, a site remarketing tag, an app event list) or from Google's in-market and affinity segments, and it is used in two ways: as a targeting restriction, or as an observation or signal that informs bidding without restricting reach. The distinction matters because restricting to a small list caps volume, while feeding the same list to a smart bidding strategy as a signal lets the algorithm find similar people. The mechanics that bite: a list needs enough matched users before it will serve, so a small B2B list is often unusable as a restriction; membership has a duration, so a 30-day cart abandoner list stops being that after 30 days; and a customer match list requires the uploaded data to be hashed and to have a stated basis for use. Consent mode changes the arithmetic, because a user who declined ads cookies is not added to a remarketing list at all, which is why list sizes shrink and why modelled conversions appear.",
      'code': '''-- performance max spend and return, at campaign level
select
  campaign.name,
  metrics.cost_micros,
  metrics.conversions,
  metrics.conversions_value
from campaign
where campaign.advertising_channel_type = 'PERFORMANCE_MAX'
  and segments.date during last_30_days
order by metrics.cost_micros desc;

-- roas is not a gaql expression: compute conversions_value / (cost_micros / 1e6)
-- in the sheet or the script that reads this report.

-- the audience side: which interests the impressions actually landed on
select
  user_interest.name,
  user_interest.taxonomy_type,
  metrics.impressions,
  metrics.conversions
from user_interest
where segments.date during last_30_days
order by metrics.impressions desc;

-- what to check before trusting a remarketing list:
--   size:        a list under the minimum will not serve, so a small B2B list
--                is a signal for bidding, not a targeting restriction
--   membership:  a 30-day window means the list is not cart abandoners,
--                it is cart abandoners in the last 30 days
--   consent:     users who declined ads cookies are never added, so the list
--                is smaller than the traffic and modelled conversions appear
--   hashing:     customer match uploads are hashed, and the basis for use is
--                a legal question, not a platform setting''',
      'lang': 'sql',
     },
     {
      'name': 'Experiments and A/B testing: what a Google Ads experiment can and cannot prove',
      'body': 'A Google Ads experiment splits traffic between a control campaign and a trial that is a copy with one change, and reports the difference in conversions, cost and revenue with a confidence interval. That is a real experiment, with randomisation at the user level, which is more than most marketing comparisons can claim. The limits are what to plan around: it can only test changes expressible as a campaign setting or a creative, so it cannot test a landing page (that is a separate tool), and a change to bidding strategy or budget inside the trial makes the comparison ambiguous because the algorithm reallocates spend. It also needs enough conversions to reach significance, so a low-volume account will run for weeks and then report an interval that contains zero, which is a real answer rather than a failure. The two mistakes: stopping the experiment when the interval first excludes zero, which is peeking and inflates the false positive rate, and changing the control campaign mid-flight, which breaks the comparison it is the control for.',
      'code': '''# planning an experiment before it runs: how long, and can it even conclude?
import math
from statistics import NormalDist

def required_days(weekly_conversions, baseline_rate, mde_relative, power=0.8, alpha=0.05):
    # Days needed to detect a relative lift, per arm, roughly.
    # Normal approximation for two proportions: a planning estimate, not the
    # analysis. Read the interval the experiment reports.
    normal = NormalDist()
    z_alpha = normal.inv_cdf(1 - alpha / 2)
    z_power = normal.inv_cdf(power)
    p1 = baseline_rate
    p2 = baseline_rate * (1 + mde_relative)
    pooled = (p1 + p2) / 2
    variance = p1 * (1 - p1) + p2 * (1 - p2)
    n_per_arm = ((z_alpha * math.sqrt(2 * pooled * (1 - pooled))
                  + z_power * math.sqrt(variance)) ** 2) / ((p2 - p1) ** 2)
    conversions_per_day = weekly_conversions / 7
    days = (2 * n_per_arm) / conversions_per_day   # both arms share the traffic
    return math.ceil(days), math.ceil(n_per_arm)

for mde in (0.10, 0.20, 0.50):
    days, n = required_days(weekly_conversions=140, baseline_rate=0.035, mde_relative=mde)
    print(f"lift {mde:.0%}: {days} days, {n} conversions per arm")

# lift 10%: 4537 days, 45362 conversions per arm
# lift 20%: 1186 days, 11858 conversions per arm
# lift 50%: 215 days, 2144 conversions per arm
#
# the lesson from those numbers: at 140 conversions a week you can only detect a
# large change, and even a 50% lift needs about seven months. decide the minimum
# effect worth acting on before the experiment starts, and if the traffic cannot
# reach it, change the metric (revenue per user, add-to-cart rate) rather than
# running an experiment that cannot conclude.''',
      'lang': 'python',
     },
     {
      'name': 'Competitor and auction insights: what the data actually measures',
      'body': "Auction insights compares your campaign against the other advertisers who entered the same auctions, using four metrics that each mean something specific. Impression share is the percentage of eligible auctions you appeared in. Overlap rate is how often another advertiser appeared in the same auctions you did. Position above rate is how often their ad ranked above yours when you both appeared. Top of page rate is how often either of you won a slot at the top. What it does not give you is their spend, their conversions, their keywords or their bids, and no report will: those are estimates at best and guesses at worst. The honest use is diagnostic on your own account. If a competitor's position above rate rises while your impression share falls, your bid or quality is losing the auction, and the fix is one of the two. If overlap rate is low, you are not even competing for the same queries, which is a keyword or match type question rather than a bidding one. It is also per campaign and only for campaigns with enough volume, so a small campaign shows nothing.",
      'code': '''-- auction insights are not in the reporting API as a metrics join; they are a
-- separate report, so the diagnostic is a comparison over time, not a query
--
-- the four metrics and what each one tells you:
--
--   search_impression_share   your eligible-auction win rate. falling means you
--                             are losing auctions you could enter
--   search_overlap_rate       how often a competitor was in the same auctions.
--                             low overlap means a different query set
--   search_outranking_share   how often they ranked above you when both appeared.
--                             rising while your share falls = bid or quality
--   search_top_of_page_rate   how often you won a top slot
--
-- the read:
--   share down + outranking up      -> you are being outbid or outranked;
--                                      check quality score and bid, in that order
--   share down + overlap low        -> different auctions entirely: keyword and
--                                      match type problem, not a bidding one
--   share up + conversions flat     -> you are winning cheaper, lower-intent
--                                      auctions; check the search terms report
--
-- what it never gives you: their spend, their conversions, their keywords or
-- their bids. any number claiming to is an estimate, and should be labelled one.''',
      'lang': 'text',
     },
     {
      'name': 'Consent and privacy: what changes when a user declines',
      'body': 'Consent mode is the mechanism that decides what Google can do with a visit, and the practical consequences are large enough to change how a campaign is measured. In the basic version, a tag fires only after consent, so a declined user is invisible: no remarketing list membership, no analytics session, no conversion attributed to that click. In the advanced version, a consent state is sent with every request and Google fills the gap with conversion modelling, which estimates the conversions and revenue from users who declined, using the behaviour of users who accepted. That is why reported conversions can rise after enabling consent mode without any real change in performance, and why the numbers from before and after are not comparable. The other rules that matter: customer match uploads must be hashed and used on a stated legal basis, personalised advertising to audiences built from sensitive categories is restricted, and the ads data retention setting controls how long click and conversion identifiers are kept, which caps how far back you can attribute.',
      'code': '''// consent mode: default denied, updated when the user chooses
// the default call must run before any Google tag
window.dataLayer = window.dataLayer || [];
function gtag() { window.dataLayer.push(arguments); }

gtag('consent', 'default', {
  ad_storage: 'denied',
  ad_user_data: 'denied',
  ad_personalization: 'denied',
  analytics_storage: 'denied',
  wait_for_update: 500,        // ms to wait for the CMP before firing tags
});

// the consent management platform calls this when the user decides
function onConsentDecision(choice) {
  gtag('consent', 'update', {
    ad_storage: choice.marketing ? 'granted' : 'denied',
    ad_user_data: choice.marketing ? 'granted' : 'denied',
    ad_personalization: choice.marketing ? 'granted' : 'denied',
    analytics_storage: choice.analytics ? 'granted' : 'denied',
  });
}

// what each signal controls:
//   ad_storage          cookies and identifiers for advertising
//   ad_user_data        sending user data to Google for ads
//   ad_personalization  remarketing and personalised ads
//   analytics_storage   analytics cookies
//
// with advanced consent mode, a denied user still sends a cookieless ping and
// Google models the missing conversions. reported conversions can therefore rise
// with no change in real performance, so do not compare totals across the switch.''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'The conversion that was counted three times',
      'problem': 'A brand runs a gtag purchase conversion, a GTM purchase tag and a nightly offline upload of the same orders. Reported conversions are 2.8 times the order table, cost per acquisition looks excellent, and the team has tripled the budget. Find the duplication and fix the signal without losing the offline data that is genuinely needed.',
      'steps': [
       {
        'text': 'Compare conversion counts against orders by day and by identifier, so the duplication is a set problem rather than a total.',
        'code': '''SELECT day,
       SUM(CASE WHEN source = 'gtag' THEN 1 ELSE 0 END)    AS gtag_conversions,
       SUM(CASE WHEN source = 'gtm' THEN 1 ELSE 0 END)     AS gtm_conversions,
       SUM(CASE WHEN source = 'offline' THEN 1 ELSE 0 END) AS offline_uploads,
       (SELECT COUNT(*) FROM orders WHERE DATE(placed_at) = day) AS orders
FROM conversion_log GROUP BY day ORDER BY day DESC LIMIT 14;''',
        'lang': 'sql',
       },
       {
        'text': 'Keep one online path and one offline path, with the order id as the shared key, and let the offline upload carry only the orders that never fired online.',
        'code': '''def should_upload_offline(order):
    return not db.exists("conversion_log", order_id=order.id, source="online")

# and the online tag carries the same order id so Google can deduplicate
gtag("event", "conversion", { send_to: "AW-XXXX/YYYY", transaction_id: order.id,
                              value: order.total_paise / 100, currency: "INR" });''',
        'lang': 'js',
       },
       {
        'text': 'Reconcile daily and treat any ratio above 1.05 as a bug, because the bidder is learning from it.',
        'code': '''SELECT day, conversions, orders,
       ROUND(1.0 * conversions / NULLIF(orders, 0), 3) AS ratio
FROM recon_ads ORDER BY day DESC LIMIT 30;
-- a ratio above 1.05 opens a ticket; below 0.9 means conversions are being lost''',
        'lang': 'sql',
       },
      ],
      'final': 'With one online path, one offline path and an order id on both, the ratio settled at 1.02 and cost per acquisition rose to its true value, which was 2.6 times what the account had believed. The budget was cut back to what the unit economics supported, and the account stopped buying conversions that never existed.',
     },
     {
      'title': 'The offline conversions that never landed',
      'problem': 'A high value B2B product sells through a form, and the sale closes in a sales team two to six weeks later. Offline conversions are uploaded weekly by a spreadsheet and a manual API call. Target CPA never learns, the campaign is limited by conversion volume, and the sales team insists the channel works. Work out what is wrong and build the path properly.',
      'steps': [
       {
        'text': 'Check the click identifier and the window: a click id is only valid for a limited period, and a six week close on a 30 day window loses most of the matches.',
        'code': '''SELECT DATE_TRUNC('week', lead.created_at) AS week,
       COUNT(*) AS leads,
       COUNT(*) FILTER (WHERE lead.closed_at - lead.created_at > INTERVAL '30 days') AS closed_after_window,
       COUNT(*) FILTER (WHERE lead.gclid IS NULL) AS no_click_id
FROM leads GROUP BY 1 ORDER BY 1 DESC;''',
        'lang': 'sql',
       },
       {
        'text': 'Upload on the event that matters, within the window, from the CRM rather than a spreadsheet, with a dedupe record.',
        'code': '''def nightly_upload():
    for lead in crm.closed_since(hours=24):
        if not lead.gclid or lead.closed_at - lead.clicked_at > timedelta(days=30):
            record_skip(lead, reason="outside_window")
            continue
        upload_conversion(lead)          # keyed on gclid + lead id''',
        'lang': 'python',
       },
       {
        'text': 'Feed the bidder something it can learn from in the meantime: a qualified lead conversion that fires at form submit with a modelled value, and the closed deal as a second, separate action.',
        'code': '''# two actions, two meanings
# lead_qualified: fires on form submit, value = expected value * close rate, primary for bidding
# deal_closed:    offline upload from CRM, value = actual, secondary (observation only)
# and the expected value is recomputed monthly from the actuals''',
        'lang': 'text',
       },
      ],
      'final': 'Uploading nightly from the CRM inside the identifier window took matched conversions from 31 to 88 percent, and the modelled lead value gave the bidder enough volume to learn before any deal closed. Cost per closed deal fell 34 percent over two months, and the campaign stopped reporting limited by conversion volume.',
     },
     {
      'title': 'The feed that advertised yesterday price',
      'problem': 'A retailer rebuilds the Merchant Center feed nightly at 2am. A flash sale starts at 10am and changes 4,000 prices, the pages update immediately, the feed does not. Disapprovals appear for price mismatch, Shopping impressions collapse by 40 percent for the day, and the same thing happens at every sale.',
      'steps': [
       {
        'text': 'Confirm the mismatch and its cause rather than assuming a policy problem.',
        'code': '''SELECT COUNT(*) AS mismatches
FROM feed_snapshot f JOIN products p USING (sku)
WHERE f.price <> p.price_paise / 100 AND p.active = 1;
-- 4,012 rows, all updated in the last 6 hours''',
        'lang': 'sql',
       },
       {
        'text': 'Make the feed a function of the catalogue rather than a nightly job, and trigger a partial update on any price or availability change.',
        'code': '''# on product change, queue a partial feed update for that sku
def on_product_changed(p):
    queue.push("feed_partial", {"sku": p.sku, "price": p.price_paise / 100,
                                "availability": p.availability})

# and a reconciliation that runs hourly, not nightly
-- SELECT f.sku FROM feed_snapshot f JOIN products p USING (sku)
-- WHERE f.price <> p.price_paise / 100;''',
        'lang': 'python',
       },
       {
        'text': 'Validate before publish, so a bad attribute is caught in your pipeline rather than by a disapproval three hours later.',
        'code': '''def validate(row):
    errors = []
    if not row["title"] or len(row["title"]) > 150: errors.append("title")
    if row["price"] <= 0: errors.append("price")
    if row["availability"] not in ("in_stock", "out_of_stock"): errors.append("availability")
    if errors: raise FeedError(row["id"], errors)''',
        'lang': 'python',
       },
      ],
      'final': 'With partial updates on change and an hourly reconciliation, price mismatches during the next sale were 12 instead of 4,000, and Shopping impressions held through the day. The standing rule is that the feed is generated from the same catalogue read the page uses, so the two cannot disagree for longer than the update takes.',
     },
     {
      'title': 'The target ROAS that learned from the wrong currency',
      'problem': 'A brand sets target ROAS at 4.0 and the campaign spends its budget by 11am every day on broad match traffic. Orders are 1,890 rupees on average, but the conversion value is being sent as 189000 because the tag reads the database column in paise. The bidder thinks every order is worth a hundred times more than it is.',
      'steps': [
       {
        'text': 'Compare reported conversion value per conversion against average order value from the order table.',
        'code': '''SELECT SUM(metrics.all_conversions_value) / SUM(metrics.conversions) AS reported_aov,
       (SELECT AVG(total_paise) / 100 FROM orders WHERE placed_at >= CURRENT_DATE() - 30) AS real_aov
FROM campaign WHERE segments.date DURING LAST_30_DAYS;
-- reported 189,412  vs  real 1,894''',
        'lang': 'sql',
       },
       {
        'text': 'Fix the unit at the single place the tag reads the value, and assert it in a test that compares the tag payload against the order.',
        'code': '''// one helper, used everywhere, converting at the boundary
const toMajor = (paise) => Math.round(paise) / 100;
gtag("event", "conversion", { send_to: "AW-XXXX/YYYY", value: toMajor(order.total_paise),
                              currency: "INR", transaction_id: order.id });

// test: the value sent equals the order total in major units
expect(payload.value).toBeCloseTo(order.total_paise / 100, 2);''',
        'lang': 'js',
       },
       {
        'text': 'Reset the target after fixing the signal, because the model has learned a hundred-fold error and needs a clean learning period.',
        'code': '''# change one thing: value unit fixed, tROAS held at 4.0 for 14 days
# then compare cost per conversion and conversion value / cost against the order table
# and record the change so nobody "fixes" the target while it relearns''',
        'lang': 'text',
       },
      ],
      'final': 'With the value in major units, the bidder stopped treating every order as a luxury purchase: spend spread across the day instead of exhausting by 11am, cost per acquisition settled near the real unit economics, and the ROAS number in the interface finally matched the ROAS the finance team could compute from orders.',
     },
    ],
    'mistakes': [
     {
      'title': 'Counting a page view as a conversion',
      'wrong': 'The conversion action fires on the thank you page, so a refresh, a back button and a shared link all count. Reported conversions run 40 percent above orders and the bidder buys more traffic to feed a number that is not real.',
      'right': 'Fire on the event that proves the outcome, carry the order id, and reconcile conversion count against the order table daily with a threshold that opens a ticket.',
      'why': 'A conversion is a claim about money and the bidder acts on it. You catch it by comparing counts, not by reading the interface, which will happily show the inflated number as growth.',
     },
     {
      'title': 'Sending conversion value in minor units',
      'wrong': 'The tag reads the database column and sends paise, so a 1,890 rupee order reports as 189,000. Target ROAS bids as if every customer is a luxury buyer and the budget is gone by mid morning.',
      'right': 'Convert to major units in one helper at the boundary where analytics meets the application, and assert the payload against the order in a test.',
      'why': 'The bidder cannot know your unit convention, and the error is a factor of a hundred, which looks like extraordinary performance. You catch it by comparing reported value per conversion against average order value from the order table.',
     },
     {
      'title': 'Running a browser tag and an offline upload for the same order',
      'wrong': 'The purchase fires from the site and the same order is uploaded from the CRM a week later, because the offline job was built for leads and never told about web orders. Conversions double and the account looks twice as efficient as it is.',
      'right': 'One online path and one offline path, sharing an identifier, with the offline job skipping anything that already fired online and a dedupe record for every upload.',
      'why': 'Two systems that both claim the same outcome will both be believed. You catch it by reconciling by identifier rather than by total, which shows the same order id appearing under two sources.',
     },
     {
      'title': 'Never reading the search terms report',
      'wrong': 'Broad match is switched on to find new traffic, nobody reads the search terms, and 40 percent of spend goes to queries that could never convert. The account looks like it has a landing page problem.',
      'right': 'A weekly loop that reads search terms, adds negatives above a spend threshold with no conversions, promotes converting queries to exact match, and records every change with a reason.',
      'why': 'Match types describe what is allowed, not what happened, and only the search terms report tells you what happened. You catch it by looking at spend concentration in the search terms report, which is a five minute query.',
     },
     {
      'title': 'Setting a target on a campaign with no conversion volume',
      'wrong': 'A new campaign gets target CPA on day one with four conversions a week, the target is never met, and someone lowers the target to compensate, which reduces delivery further until the campaign stops serving.',
      'right': 'Start with maximise clicks or manual CPC until there is volume, move to a target only above roughly thirty conversions in thirty days, and give every change two weeks before judging it.',
      'why': 'A control loop with no signal chases noise, and lowering the target makes it chase harder. You catch it by checking the conversion volume against the requirement before the strategy is applied, and by recording changes so the pattern is visible.',
     },
    ],
    'interview': [
     {
      'q': 'How does the Google Ads auction actually decide what shows and what you pay?',
      'a': 'A score that combines your bid with expected click through rate, ad relevance and landing page experience decides position against the other eligible ads, and the price is set by what is needed to beat the advertiser below you rather than by your own bid. There is also a threshold below which nothing shows, which is what lost impression share to rank measures.',
     },
     {
      'q': 'Conversions are 2.8 times your order count. How do you find out why?',
      'a': 'Reconcile by identifier rather than by total: pull every conversion with its order id and source, group by source, and look for the same order appearing under two sources. The usual causes are a tag that fires on reload, a browser tag plus an offline upload for the same order, and a second tag added by an agency that nobody removed.',
     },
     {
      'q': 'A client wants to send offline conversions for deals that close in six weeks. What do you build?',
      'a': 'Two actions with different meanings. A qualified lead conversion that fires at form submit with a modelled value, which gives the bidder volume to learn from, and a closed deal uploaded offline from the CRM with the actual value and the click identifier. The upload has to respect the identifier window, run nightly rather than weekly, and dedupe on the lead id.',
     },
     {
      'q': 'What is quality score and would you optimise it directly?',
      'a': 'A one to ten diagnostic built from expected click rate, ad relevance and landing page experience, computed at keyword level against the queries it matched. I would not optimise it directly, because repeating the keyword in the ad lifts click rate without lifting conversion rate. I would use it as the explanation when cost per conversion moves, and fix the ad group theme or the landing page.',
     },
     {
      'q': 'Design the pipeline that keeps a Shopping feed correct during a flash sale.',
      'a': 'Generate the feed from the same catalogue read the page uses, validate every required attribute before publish, and send partial updates on any price or availability change rather than waiting for a nightly rebuild. Then reconcile feed price against page price hourly and treat a mismatch as an incident, because the failure mode is silent disapprovals.',
     },
     {
      'q': 'When is broad match safe?',
      'a': 'When the conversion signal can tell good traffic from bad and there is a weekly loop reading search terms. Broad match finds queries you would not have written, which is valuable if the signal is honest and expensive if it is not. Without negatives and a search terms review, broad match is a budget leak with a good story.',
     },
     {
      'q': 'A campaign is limited by conversion volume. What are your options?',
      'a': 'Either get more volume into the signal or use a strategy that does not need it. More volume means consolidating ad groups and campaigns so the model sees more conversions per decision, adding the offline or phone conversions that are currently invisible, or moving to maximise clicks with manual bid caps while volume builds. Lowering the target makes it worse.',
     },
     {
      'q': 'How do you know your conversion tracking is still correct after a release?',
      'a': 'A daily reconciliation between conversions and orders by identifier, a test in the release pipeline that asserts the tag payload carries the order id, value in major units and the right action, and a canary order placed after every deploy whose conversion is checked in the account. The interface will not tell you a tag stopped firing.',
     },
     {
      'q': 'What would you automate with scripts and what would you keep manual?',
      'a': 'Automate rules you can state precisely: pausing keywords above a spend with no conversions, alerting when a campaign stops spending, annotating deploys. Keep judgement calls manual, because a script that acts on a rule will eventually act on an exception nobody expected, and the change history will not say why.',
     },
     {
      'q': 'A stakeholder says performance dropped after we changed the target. How do you respond?',
      'a': 'I would check what else changed in the same window: budget, bids, creative, landing page, the conversion action, the attribution window. Bidding changes have a learning period of about two weeks, and a change made during a sale is not measurable. If more than one thing changed, the answer is that we cannot attribute it, and the fix is one change at a time with a recorded reason.',
     },
     {
      'q': 'Search or Performance Max for a retailer with a large feed?',
      'a': 'Both, with different jobs. Search captures demand you can name and control, with the search terms report to see the query. Performance Max reaches beyond your keyword list across Shopping, Display, YouTube and Gmail, but reports at campaign and asset-group level, so it cannot tell you which query converted. If query-level control is what you are buying, that is the limit to weigh.',
     },
     {
      'q': 'How is an audience different when it is a signal rather than a targeting restriction?',
      'a': "As a restriction it caps reach to the list's members. As a signal it informs bidding and lets the algorithm find similar people, so a list too small to serve as a restriction is still useful as a signal. Membership duration also changes what the list is: a 30-day cart abandoner list is abandoners in the last 30 days.",
     },
     {
      'q': 'What can a Google Ads experiment not prove?',
      'a': 'Anything that is not a campaign setting or a creative, such as a landing page change, and it needs enough conversions to reach significance, so a small account can only detect a large effect. It also breaks if you change bidding or budget inside the trial or touch the control mid-flight, and stopping when the interval first excludes zero inflates false positives.',
     },
     {
      'q': "A competitor's position-above rate is rising and your impression share is falling. What does that tell you?",
      'a': 'You are losing auctions you were eligible for, to bid or to quality, in that order to check. If overlap rate were low instead, you would not be in the same auctions at all, which is a keyword and match type problem rather than a bidding one. Auction insights never gives you their spend, conversions, keywords or bids.',
     },
     {
      'q': 'Why can reported conversions rise after enabling consent mode?',
      'a': 'Because advanced consent mode sends a cookieless ping for users who declined and Google models the missing conversions from the behaviour of users who accepted. Nothing changed in real performance, so totals from before and after the switch are not comparable.',
     },
    ],
    'practice': [
     {
      'task': 'Build a conversion reconciliation for a Google Ads account: pull conversions and their order identifiers from the account, join them to the order table, and report the ratio by day and by source, with duplicates named rather than counted.',
      'good': 'A daily job that outputs the ratio, the duplicate identifiers and the missing orders, and opens a ticket above 1.05. The good version also shows the reported value per conversion next to the real average order value, which catches a unit error in the same report.',
     },
     {
      'task': 'Build an offline conversion upload for a business whose sales close weeks later: nightly job from the CRM, identifier window respected, dedupe record, modelled lead value recomputed monthly from actuals.',
      'good': 'An upload that never sends the same lead twice, skips and logs the ones outside the window, and reports the matched rate. The good version keeps two conversion actions with two meanings rather than blending them into one.',
     },
     {
      'task': 'Build a feed pipeline with validation and hourly reconciliation: generate from the catalogue, validate required attributes, push partial updates on change, and compare feed price and availability against the page.',
      'good': 'A pipeline that fails before publishing rather than after a disapproval, a partial update path that runs in seconds for one SKU, and an hourly query whose output is zero rows on a good day.',
     },
    ],
    'next': [
     [
      'Google Analytics',
      '/skill/google-analytics/',
     ],
     [
      'Google Tag Manager',
      '/skill/google-tag-manager/',
     ],
    ],
}
