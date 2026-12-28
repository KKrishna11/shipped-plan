from diagrams import chain, steps

PAGE = {
  'title': 'Mixpanel',
  'standfirst': 'Mixpanel is event-based product analytics: you send events, it answers questions about funnels, retention, and segments. Learn the data model, how distinct_id ties a person together, how to read a funnel honestly, and how to keep a lexicon clean enough to trust.',
  'what': {
    'plain': 'Mixpanel is an analytics platform where everything starts with an event. You send records such as checkout_started with properties like cart_value and channel, tagged with a distinct_id that identifies the person or account. Mixpanel stores the events and computes reports over them: funnels with ordered steps, retention by cohort, insights with breakdowns and formulas, and experiments. Its model is deliberately simple, one event stream plus profiles and groups, which makes it quick to adopt and unforgiving of sloppy data. The product surface is reports rather than dashboards of page views, so the value comes from asking a specific behavioural question and being able to trust the answer.',
    'picture': 'A product team wants to know why trial users do not convert. They build a funnel of trial_started, project_created, invite_sent, subscription_started over fourteen days, and break it down by signup channel. Most drop-off is between project creation and invite, and only for users who signed up from a paid campaign. They check retention for the cohort that did invite someone and find it far higher, so they test a prompt on the invite step and read the same funnel and retention charts per variant.',
    'aside': 'Mixpanel answers the question you asked. If the events are inconsistent, it answers a different question with the same confidence.',
  },
  'why': {
    'problem': 'A product team needs to know what people do between screens, not how many pages loaded. Without event data, decisions rest on opinions and the loudest anecdote, and every question about activation or churn becomes an engineering request for a SQL query. A dashboard of traffic numbers cannot tell you where a signup flow loses people or whether the ones who stayed did something different in week one.',
    'before': 'Before event analytics, teams used page-view tools with custom dimensions, or session recordings, or hand-written queries against their own database. Each had a gap: page views miss behaviour inside a single-page app, recordings do not aggregate, and hand-written SQL puts analysis behind an engineering queue. Mixpanel and its peers moved the aggregation into a product with funnels, retention, and cohorts as first-class reports. The trade is that the platform trusts your events, so the discipline moves from writing queries to designing a taxonomy and enforcing it.',
    'aside': 'The tool is not the analysis. A clean event stream plus one good question beats fifty dashboards.',
  },
  'concepts': [
    {
      'name': 'Events, properties, and the tracking plan',
      'body': r"""An event is an action with a name and a time; properties are the facts attached to it. Mixpanel treats event names as top-level objects, so the name is a shared identifier across every report. That makes naming the most consequential decision in the implementation: one convention, usually object_action in snake case, past tense, no dates or versions, and no synonyms for the same action. Properties come in two flavours that behave differently. Event properties describe the occurrence, such as amount or item_count. Super properties persist on the client and are attached to every subsequent event, which is useful for app_version or plan but dangerous when the value changes mid-session. Profile properties describe the person and are updated separately through a profile call. Write a tracking plan that lists every event, its required properties and types, and the owner, then review additions against it. A property that arrives as a string in one client and a number in another will split every group-by silently. Treat the plan as a document with a diff: when an event changes, the pull request shows the old and the new definition, and the lexicon entry is updated in the same change. That habit is what stops the slow drift where three clients send three subtly different versions of the same event and every report quietly answers a different question.""",
      'code': r"""track('order_placed', {
  order_id: 'o_9f2c',
  amount_cents: 4900,
  currency: 'INR',
  item_count: 2
});
// super properties ride along with every event
register({ app_version: '4.12.0', platform: 'ios' });""",
      'lang': 'js',
    },
    {
      'name': 'Identity: distinct_id, identify, and merges',
      'body': r"""Mixpanel identifies a person by distinct_id. Before login, the SDK uses a generated anonymous id; after login you call identify with your own user id, and Mixpanel creates an alias between the two so the earlier anonymous events belong to the same person. The rules that matter: call identify at the moment identity becomes known, before the next tracked event; keep the anonymous id stable for the install; and never identify the same device to two different people without reset, which is how shared devices and account switching corrupt a project. On logout, call reset so the next person on that device starts a new anonymous identity. Merges are one-way and best-effort: if you identify after the key events, the funnel entry step belongs to a different identity and activation looks worse than it is. Test the merge explicitly by tracking before login, identifying, and reading the user's event stream in the UI.""",
      'code': r"""mixpanel.track('plan_viewed', { plan: 'pro' });   // anonymous id
mixpanel.identify('user_42');                      // alias anonymous -> user_42
mixpanel.people.set({ plan: 'pro', country: 'IN' });
mixpanel.track('trial_started', { plan: 'pro' });
// on logout
mixpanel.reset();                                  // new anonymous id for the next person""",
      'lang': 'js',
    },
    {
      'name': 'Funnels: ordered steps and conversion',
      'body': r"""A funnel in Mixpanel counts people who completed a sequence of events, optionally in order, within a conversion window you set. The defaults matter: an unordered funnel with a wide window will count journeys you did not intend, so state the window and the ordering rule beside the chart. Breakdowns are where a funnel earns its keep. Break the same funnel down by channel, platform, plan, or a profile property, and the aggregate number usually splits into two very different populations. Conversion within a window can be measured as within the window or on the last step's occurrence; those two settings produce different percentages on the same data, so compare like with like. Hold on to the step counts, not just the percentage, because a 40 percent conversion from 25 people is noise. A funnel tells you where people stop. It never tells you why, so follow it with the events immediately before the drop-off or a recording of that step. Keep the funnel saved with its settings so the next person reads the same definition rather than rebuilding it from memory, and put the question it answers in the title. A saved report with a stated question is worth more than ten charts nobody can explain, and it survives the person who built it.""",
      'code': r"""funnel: trial_started -> project_created -> invite_sent -> subscription_started
window: 14 days, ordered
breakdown: signup_channel
steps: 1,000 -> 610 -> 240 -> 90
reading: the loss is between project_created and invite_sent""",
      'lang': 'text',
    },
    {
      'name': 'Retention, stickiness, and cohorts',
      'body': r"""Retention in Mixpanel shows how many people from a starting cohort returned to do something in later periods. The two settings that decide the answer are the return event and the retention type. If the return event is app_open, almost any notification counts and retention looks excellent; if it is the action that represents value, the curve is honest. Compounding retention counts anyone who returned in that period or any earlier one, so it can only rise, while unbounded and N-day modes answer different questions again. Stickiness is the frequency view: how many days in a period did people use the product, which separates a daily habit from a weekly errand. Cohorts let you compare groups by the thing they did first, such as inviting a teammate, and that comparison is usually the most actionable chart in the product. Read cohorts over time rather than one curve, because a cohort that starts higher but decays faster is a different problem from one that starts low and flattens.""",
      'code': r"""cohort: first_project_created, weekly
return event: project_opened
type: N-day (returned exactly on day N)
week_0 100% | week_1 44% | week_2 31% | week_3 27%   # flattening = habit
stickiness: 4 of 7 days active -> power users""",
      'lang': 'text',
    },
    {
      'name': 'Insights, breakdowns, and formulas',
      'body': r"""Insights is the general-purpose report: pick events, a metric (total, unique, or per-user average), a time interval, and optional breakdowns and filters. Formulas let you divide one series by another to get a rate that matters, such as orders per active user, instead of two lines that nobody interprets. That is where most misleading dashboards come from: a raw count rises because traffic rose, while the rate that decides the business is flat or falling. Always prefer a rate when you are comparing periods with different population sizes. Group analytics extends the same reports to accounts rather than people, which is essential for B2B: a group profile holds plan, seats, and industry, and a report can be grouped by company so one enthusiastic user does not look like product-market fit. Build a small set of saved reports with stated questions, and delete the ones nobody opens. When a report needs data from billing or support, join it in the warehouse and keep the product report to behaviour, because a metric computed in two systems will eventually disagree with itself in a meeting. Name the owner of each saved report alongside the question it answers, so the next review can retire the ones whose owner has moved on.""",
      'code': r"""insight: unique users of project_opened, weekly
formula: A / B where A = subscription_started, B = trial_started
breakdown: plan, company.industry
group: company_id (B2B), group property: seats""",
      'lang': 'text',
    },
    {
      'name': 'Experiments and rollout measurement',
      'body': r"""Mixpanel experiments compare a control and a variant on a metric you choose, but the trustworthiness comes from the assignment, not the report. Bucket users before they see the variant, keep the bucket stable across sessions and devices, and record the variant as a profile or super property so every report can break down by it. The common failures are familiar: a client-side flag that re-rolls on each launch, a variant that only applies to one platform, and a decision made after three days of peeking. Pre-register the primary metric, the guardrail, the duration, and the sample you need. When a test is small, read the funnel and retention per variant instead of a significance number, and remember that a shipped experiment is also a code change with a cleanup date. Keep the variant property on profiles after the test so later cohorts can be compared, and remove the flag when the test closes.""",
      'code': r"""experiment: invite_prompt_v2
bucket: hash(user_id + "invite_prompt_v2") % 100 < 50   (server-side)
property: exp_invite_prompt_v2 = control | treatment
primary: subscription_started within 14 days
guardrail: support_tickets_per_100_users""",
      'lang': 'text',
    },
    {
      'name': 'Data governance: lexicon, naming, and PII',
      'body': r"""Mixpanel's lexicon is the shared dictionary of event and property definitions, and it is the cheapest governance you will ever do. Every event gets a description, every property a type and an example, and the owner who answers for it. Without that, two teams ship project_created and projectCreated, and every report splits. Governance also covers what must never be sent: passwords, card numbers, government ids, full addresses, and free-text fields where users type personal details. Mixpanel supports deleting a person's data, but the request needs a stable identifier to name, which is another reason identity discipline matters. Review new events weekly against the lexicon, reject unbounded properties, and keep a short list of personal-data properties so a deletion request is executable in minutes rather than days.""",
      'code': r"""lexicon entry:
  event: order_placed
  description: A completed purchase, fired once per order.
  owner: checkout-team
  properties: order_id string, amount_cents integer, currency string
never send: password, card_number, full_address, free_text
deletion: profile delete + event deletion by distinct_id""",
      'lang': 'yaml',
    },
    {
      'name': 'Export, warehouse sync, and cost control',
      'body': r"""Mixpanel is priced by event volume, so the two questions that keep the bill sane are what you send and how long you keep it. Export matters for the other direction: raw events can be exported to a warehouse through the export API or a native pipeline, which lets you join product behaviour with billing and support data. Do the join in the warehouse when the question needs other systems, and keep Mixpanel for the behavioural reports it is good at, because duplicating the same metric in two places guarantees two numbers. Plan the export around a stable event id so a re-import does not duplicate rows, and schedule it with a checkpoint rather than re-pulling everything each run. On cost, review the top events by volume monthly, stop sending what nobody queries, sample high-frequency interaction events, and bound property cardinality so a single noisy event cannot dominate the bill.""",
      'code': r"""# Mixpanel is priced by event volume, so the bill is decided at the client
# the events nobody queries, ranked by volume, before you delete anything
#   $pageview           4.1M / month   kept, but sampling the list-view variant
#   product_impression  2.8M / month   never queried -> stop sending
#   filter_applied      0.9M / month   keep, it explains the funnel drop

# export with a stable id and a checkpoint, so a re-import does not duplicate
GET /api/2.0/export?from_date=2026-12-01&to_date=2026-12-02&project_id=3
# each row carries properties.$insert_id -> the idempotency key in the warehouse
# store the last successful to_date, and start the next run from there""",
      'lang': 'text',
    },
    {
              'name': "Debugging and live view",
              'body': r"""Live View is the only place that shows what your instrumentation actually sent, as it arrives: the event name, every property with its type, the resolved distinct_id and the super properties attached at that moment. Reports are aggregated and delayed, so a funnel showing zero conversions tells you something is wrong without telling you what; Live View tells you whether the event fired, whether a property is a string where a number belongs, and whether the identity was still anonymous.

A working loop is short. Send one event from the client with the SDK's debug flag on, open Live View filtered to that event name, and read the payload. A number arriving as the string "1250" rather than 1250, a missing super property, or a distinct_id that is still the generated anonymous id are the three failures that break every downstream report, and all three are visible in one line. Then check the Lexicon entry for the event: first seen, last seen and volume tell you whether another client is sending a different shape.

A worked case: a payment event that appears in Live View with amount as a string, because the client read it from a form field. Every revenue report is empty until the type is fixed, and no report anywhere says "string". The mistake this prevents: debugging through reports. Changing a funnel's window, ordering and breakdown three times while the actual cause was a property type is an hour spent on the wrong layer.""",
              'code': r"""// the SDK in debug mode logs every call to the console
mixpanel.init('PROJECT_TOKEN', { debug: true, track_pageview: true });

// the event as the client sends it
mixpanel.track('order_paid', {
  order_id: 'o-9',
  amount: 1250,               // number, not '1250' - the report groups by type
  currency: 'INR',
  plan: 'pro',                // also a super property, so it is on every event
});

// then read it back in Live View, filtered to order_paid:
//   event        order_paid
//   distinct_id  user_42            <- not an anonymous id, so identify() ran first
//   amount       1250 (number)      <- a string here breaks every revenue report
//   $os / $browser / plan           <- super properties, attached automatically

// and the Lexicon entry for order_paid: first seen, last seen, volume per client
//   a second client sending amount as a string shows up as a type conflict""",
              'lang': "js",
    },
    {
              'name': "Attribution",
              'body': r"""Attribution answers which touchpoint should get credit for a conversion, and the first thing to understand is that Mixpanel sees events, not impressions. It does not know about an ad someone saw unless something tells it: a utm parameter on the landing page, a referrer, or an explicit touchpoint event you send. The quality of every attribution report is therefore decided by what your client records at the moment of arrival.

The durable approach is to store the answer at the edge. On the first visit, set first-touch properties on the profile once: source, medium, campaign, landing page and date. On every later visit, overwrite last-touch with the same fields. Those two profile properties let you compute either model, for any cohort, at any time, without re-deriving history, and they survive a change of report. Multi-touch needs touchpoint events with the same fields plus a model and a lookback window applied when the report runs.

A worked case: a landing page that parses utm_source, utm_medium and utm_campaign, sets first touch once and last touch every time, then two reports comparing revenue by first touch and by last touch. The answers differ, which is the point: paid search wins on first touch, email wins on last. The mistake this prevents: reporting "the channel" from whichever property was set most recently, with no first-touch record, and then arguing about which channel works from two numbers that were never comparable.""",
              'code': r"""// on every landing, before the first tracked event
const params = new URLSearchParams(location.search);
const touch = {
  utm_source: params.get('utm_source'),
  utm_medium: params.get('utm_medium'),
  utm_campaign: params.get('utm_campaign'),
  landing_page: location.pathname,
};

// first touch: written once per profile, never overwritten
if (!mixpanel.get_property('first_touch_source')) {
  mixpanel.people.set_once({
    first_touch_source: touch.utm_source || 'direct',
    first_touch_medium: touch.utm_medium || 'none',
    first_touch_campaign: touch.utm_campaign || null,
    first_touch_at: new Date().toISOString(),
  });
}

// last touch: overwritten on every visit, so a later report can use either model
mixpanel.people.set({
  last_touch_source: touch.utm_source || 'direct',
  last_touch_medium: touch.utm_medium || 'none',
  last_touch_campaign: touch.utm_campaign || null,
  last_touch_at: new Date().toISOString(),
});

// two reports, same cohort: revenue by first_touch_source and by last_touch_source
// they disagree on purpose; report both rather than picking the flattering one""",
              'lang': "js",
    },
    {
              'name': "Paths and flows",
              'body': r"""A Paths report takes one anchor event and shows the sequences that led to it or followed it, ranked by how many users took them, with a count at each step. It is exploratory rather than confirmatory: you do not need a hypothesis, which is what makes it useful after a funnel shows a drop you cannot explain. The settings decide the answer: direction (before or after the anchor), number of steps, whether to collapse repeated events, and whether to count users or events.

Read it as a map of what happens, never as a cause. A path that appears often describes behaviour, and the same path can appear because the product encourages it or because it is the only route through the UI. High-cardinality events, such as a page_view whose name includes a URL parameter, fill the report with noise, so keep event names coarse and put detail in properties. A long tail of one-user sequences usually means the taxonomy is too granular rather than that users are unpredictable.

A worked case: a checkout funnel that drops 30 percent between cart and payment, and a Paths report anchored on payment_started whose most common predecessor is a reload of the cart page. That is a hypothesis worth testing, and it came from looking rather than guessing. The mistake this prevents: reading a Paths chart as an experiment result and shipping a redesign on it, when the report only says what users did, never what would happen if the product changed.""",
              'code': r"""# Paths, anchored on the step where the funnel drops
anchor:      payment_started
direction:   before            # what led here, not what followed
steps:       5
count by:    unique users
collapse:    repeated events   # three cart_view in a row become one node

# what it shows
cart_view  ->  cart_view  ->  payment_started        1,840 users
cart_view  ->  checkout_started -> payment_started   1,220 users
cart_view  ->  cart_view  ->  cart_view -> payment_started  410 users   <- the reload tail

# the reading: a large group reloads the cart before paying, which is a hypothesis
# about a stale or slow cart, not proof of one. Test it; do not ship a redesign on it.""",
              'lang': "text",
    },
  ],
  'worked': [
    {
      'title': 'A funnel where every new user vanished',
      'problem': 'The signup funnel shows 12 percent conversion from landing to trial, but sales hears from users who completed signup. The entry step is tracked anonymously and the later steps under a user id.',
      'steps': [
        {
          'text': 'Compare the identity on each step: the entry event has an anonymous distinct_id and no identify call before the next step.',
          'code': 'landing_viewed: distinct_id=$device:abc  |  trial_started: distinct_id=user_42',
          'lang': 'text',
        },
        {
          'text': 'Call identify immediately after signup, before the next tracked event, and keep the anonymous id stable per install.',
          'code': "mixpanel.identify('user_42');",
          'lang': 'js',
        },
        {
          'text': 'Verify the merge in the user profile: both the anonymous entry and the signed-in trial should appear in one event stream.',
          'code': 'user_42 timeline: landing_viewed, signup_completed, trial_started',
          'lang': 'text',
        },
        {
          'text': 'Add a regression check that a fresh install produces one identity across the login boundary.',
          'code': 'assert single_identity(events_before, events_after)',
          'lang': 'python',
        },
      ],
      'final': 'The funnel reflects real conversion, the merge is verified rather than assumed, and a test fails the next time someone identifies too late.',
    },
    {
      'title': 'Two event names for one action after a platform rewrite',
      'problem': 'iOS sends project_created and Android sends projectCreated. Every funnel that mixes platforms silently undercounts, and the lexicon has two entries with no owner.',
      'steps': [
        {
          'text': 'Find both names in the lexicon and compare volume to confirm they are the same action.',
          'code': 'project_created 18,400/wk | projectCreated 9,200/wk   -> same action, split by platform',
          'lang': 'text',
        },
        {
          'text': 'Pick the convention, update the non-conforming client, and dual-send for one release so history is continuous.',
          'code': "track('project_created', props); // Android dual-sends both for one version",
          'lang': 'js',
        },
        {
          'text': 'Rename the old event in the lexicon with a description pointing at the replacement, and note the migration date.',
          'code': 'projectCreated: deprecated 2026-12-28, use project_created',
          'lang': 'text',
        },
        {
          'text': 'Add a lexicon review to the release checklist so a new event cannot ship without a description and an owner.',
          'code': 'PR template: event added? lexicon entry? owner?',
          'lang': 'text',
        },
      ],
      'final': 'One name per action across platforms, history preserved through the dual-send window, and a review step that stops the next split.',
    },
    {
      'title': 'Retention that looked fine while churn rose',
      'problem': 'Retention reports 45 percent at week four, but paid churn is climbing. The report uses app_open with compounding retention.',
      'steps': [
        {
          'text': 'Change the return event to the value action and compare the numbers side by side.',
          'code': 'app_open -> 45%   |   project_opened -> 18%',
          'lang': 'text',
        },
        {
          'text': 'Switch from compounding to N-day so a single return cannot inflate every later period.',
          'code': 'type: N-day (returned exactly on day N)',
          'lang': 'text',
        },
        {
          'text': 'Compare two cohorts, before and after the pricing change, to see whether the curve shifted or only started higher.',
          'code': 'cohort 2026-10-05: 100/21/13/10   cohort 2026-12-07: 100/19/9/6',
          'lang': 'text',
        },
        {
          'text': 'Add a stickiness report for the same action so frequency and retention are read together.',
          'code': 'stickiness: 3 of 7 days active, by plan',
          'lang': 'text',
        },
      ],
      'final': 'Retention is measured on the action that means value, in a mode that cannot flatter itself, and the cohort comparison shows the decline the churn number reported.',
    },
    {
      'title': 'A group report that made one user look like a company',
      'problem': 'A B2B dashboard shows 60 percent of accounts active, but the number counts people, so one enthusiastic user at a large account makes the whole account look engaged.',
      'steps': [
        {
          'text': 'Check whether the report is counting users or groups.',
          'code': 'metric: unique users of project_opened   # not accounts',
          'lang': 'text',
        },
        {
          'text': 'Attach a group key to every event and set group properties for seats and plan.',
          'code': "mixpanel.set_group('company', company.id, { seats: 40, plan: 'pro' });",
          'lang': 'js',
        },
        {
          'text': 'Rebuild the report grouped by company and compare with a per-seat metric.',
          'code': 'active_companies / total_companies   and   active_seats / licensed_seats',
          'lang': 'text',
        },
        {
          'text': 'Add a guardrail view: accounts with only one active seat, which is where expansion and churn both hide.',
          'code': 'accounts_with_one_active_seat = 41%',
          'lang': 'text',
        },
      ],
      'final': 'The dashboard measures accounts and seats rather than people, and the one-seat accounts surface a real expansion problem instead of hiding it.',
    },
  ],
  'mistakes': [
    {
      'title': 'Identifying after the important events',
      'wrong': 'Track signup and trial anonymously, then call identify when the user reaches the dashboard',
      'right': 'Identify as soon as identity is known, before the next tracked event, and reset on logout',
      'why': 'The entry steps belong to a different identity, so every funnel starts late and activation looks worse than it is. Catch it by tracking before login in a test, identifying, and reading one user timeline to confirm the merge.',
    },
    {
      'title': 'Using app_open as the retention event',
      'wrong': 'Define retention by opening the app and report 45 percent at week four',
      'right': 'Define retention by the action that represents value, in N-day mode, and compare cohorts',
      'why': 'Any notification or background refresh counts as a return, and compounding mode can only rise. Catch it by reporting the value action beside the loose one and by asking what a returning user actually did.',
    },
    {
      'title': 'Letting the lexicon go stale',
      'wrong': 'Ship new events with no description, no owner, and two spellings of the same action',
      'right': 'A lexicon entry per event with a description, typed properties, and an owner, reviewed before release',
      'why': 'Split names silently undercount every report, and an undocumented property is a guess six months later. Catch it by making the lexicon entry part of the pull request checklist and reviewing volume per event name weekly.',
    },
    {
      'title': 'Reading a funnel percentage without its counts',
      'wrong': 'Report "conversion improved from 30 to 40 percent" from 25 users',
      'right': 'Report step counts and the population, and compare like populations over the same window',
      'why': 'Small samples swing, and a different mix of channels changes the rate without any product change. Catch it by putting counts in the report title and by segmenting before drawing a conclusion.',
    },
    {
      'title': 'Joining the same metric in two systems',
      'wrong': 'Rebuild the activation rate in the warehouse and in Mixpanel, then argue about which is right',
      'right': 'Pick one owner per metric, export raw events for joins, and state where each number is computed',
      'why': 'Two implementations drift on filters, identity, and time zone, and the argument costs more than the metric is worth. Catch it by documenting the owner per metric and by reconciling the two numbers on a schedule instead of ad hoc.',
    },
  ],
  'interview': [
    {
      'q': 'How does Mixpanel decide that two events belong to the same person?',
      'a': 'Every event carries a distinct_id. Before login the SDK uses an anonymous id; calling identify with your own user id creates an alias so the anonymous events belong to that person. Merges are best-effort and one-way, so identify as soon as identity is known and reset on logout, or shared devices and late identifies will corrupt funnels.',
    },
    {
      'q': 'What is the difference between an event property, a super property, and a profile property?',
      'a': 'An event property describes one occurrence, such as amount_cents. A super property persists on the client and is attached to every later event, which suits app_version but is risky when the value changes mid-session. A profile property describes the person and is updated through a people call, so it is what you segment cohorts by.',
    },
    {
      'q': 'Which funnel settings change the number the most?',
      'a': 'The conversion window, whether the steps must be ordered, and the breakdown. A wide window with unordered steps counts journeys you did not intend. Breaking down by channel, platform, or plan usually explains more than the aggregate, and the step counts decide whether the percentage is meaningful.',
    },
    {
      'q': 'Why can retention look healthy while churn is rising?',
      'a': 'Because the return event is loose, such as app_open, or the mode is compounding, which counts anyone who returned in that period or earlier. Switch to the value action and N-day mode, then compare cohorts over time so a higher start with faster decay is visible as the different problem it is.',
    },
    {
      'q': 'When would you use a formula instead of two event counts?',
      'a': 'Whenever you compare periods with different population sizes. Two raw lines invite a wrong conclusion because traffic growth lifts both. A rate such as subscription_started over trial_started, or orders per active user, answers the question directly and survives a change in volume.',
    },
    {
      'q': 'What does group analytics add for a B2B product?',
      'a': 'It reports on accounts rather than people. You attach a company key to events and set group properties such as seats and plan, so a report can show active companies and active seats per account. Without it, one enthusiastic user makes a whole account look engaged and expansion problems stay hidden.',
    },
    {
      'q': 'An event disappears from your reports after a release. How do you find it?',
      'a': 'Check volume per event name and per app version first, then the client code path that fires it. The usual causes are a renamed event, a call site lost in a refactor, or a property type that changed so the event lands with the wrong shape. A volume chart by version shows which release stopped sending it.',
    },
    {
      'q': 'Design the tracking for a two-sided marketplace in Mixpanel.',
      'a': 'Every event carries the actor id plus a role property and a company or seller group key. Separate funnels for supply and demand, a liquidity metric per category that joins both, and a lexicon entry with an owner per event. Bound every enum, keep category as a taxonomy id rather than free text, and review volume weekly so one noisy side does not dominate the bill.',
    },
    {
      'q': 'How do you keep a Mixpanel project from becoming unaffordable?',
      'a': 'Review the top events by volume monthly, stop sending what nobody queries, sample high-frequency interaction events, bound property cardinality, and shorten retention for raw data while keeping the reports people actually use. Cost is a taxonomy problem more often than a pricing problem.',
    },
    {
      'q': 'A stakeholder asks for a dashboard on day one. What do you build?',
      'a': 'One question with a defined event, population, and window, plus the counts behind it. A small number of saved reports with stated questions beats a wall of charts, and each one should name its owner and the decision it informs. Anything that cannot name a decision gets deleted at the next review.',
    },
  ],
  'practice': [
    {
      'task': 'Instrument a three-step flow in a small app and prove that an anonymous event and a signed-in event merge into one profile.',
      'good': 'Identify fires before the first signed-in event, the profile timeline shows both, and a reset test proves a second user on the same device starts clean.',
    },
    {
      'task': 'Build a funnel and a retention report for one question, with a stated window, order, breakdown, and counts.',
      'good': 'The report title carries the population and counts, the retention uses the value action in N-day mode, and the write-up names what the number does not tell you.',
    },
    {
      'task': 'Write five lexicon entries with descriptions, typed properties, and owners, then add a review step to the release checklist.',
      'good': 'Every entry has a description and an owner, the properties are bounded, and the checklist step is what would have caught a split event name.',
    },
  ],
  'next': [
    ['Mixpanel: tracking methods and SDKs', 'https://docs.mixpanel.com/docs/tracking-methods/sdks'],
    ['Mixpanel: property reference', 'https://docs.mixpanel.com/docs/data-structure/property-reference'],
    ['Mixpanel: identity management', 'https://docs.mixpanel.com/docs/tracking-methods/id-management'],
    ['Mixpanel: funnels report', 'https://docs.mixpanel.com/docs/reports/funnels'],
    ['Mixpanel: retention report', 'https://docs.mixpanel.com/docs/reports/retention'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a B2B SaaS with seat-based plans',
    'context': 'This is an illustrative pattern for a B2B product sold per seat, not a report about a named company. Accounts matter more than individuals, so group analytics carries the reporting. Sales, product, and finance all read the same project, which makes the lexicon a shared contract rather than a product-team habit.',
    'flow': [
      {
        'step': 'Every event carries the actor id, a group key for the company, and a role property.',
        'code': "mixpanel.set_group('company', company.id, { plan: 'pro', seats: 40 });",
        'lang': 'js',
      },
      {
        'step': 'Activation is measured per account: first project created, first teammate invited, first report shared.',
        'code': 'funnel: account_created -> project_created -> invite_sent -> report_shared, 21 days',
        'lang': 'text',
      },
      {
        'step': 'Retention is read per company and per seat, so a single active user cannot look like an engaged account.',
        'code': 'active_companies / total_companies  |  active_seats / licensed_seats',
        'lang': 'text',
      },
      {
        'step': 'A weekly lexicon review checks new events for a description, an owner, and bounded properties.',
        'code': 'new events this week: 6 | missing owner: 1 | unbounded property: 1',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'Account activation looks strong while renewals are at risk.',
        'why': 'Reports count users, so one active person per account lifts the number while the rest of the seats are unused.',
        'fix': 'Attach a group key to events, report active seats against licensed seats, and add a view for accounts with a single active seat.',
      },
      {
        'what': 'Two teams quote different activation rates in the same meeting.',
        'why': 'One report uses the ordered funnel over 14 days and the other an unordered funnel over 30 days, and both are called activation.',
        'fix': 'Define each metric once in the lexicon with its window and ordering, name the owner, and link the definition from the report.',
      },
      {
        'what': 'A customer deletion request takes a week to fulfil.',
        'why': 'Events were sent without a stable user id in some clients, so there is no reliable identifier to delete against.',
        'fix': 'Enforce identify before any signed-in event, keep the identifier stable, and keep a list of properties carrying personal data so deletion is a script rather than an investigation.',
      },
    ],
    'question': 'Who owns the definition of an activated account, and how is that definition kept identical in the product report and the board deck?',
  },
  {
    'title': 'Sector deployment pattern: a consumer app with paid acquisition',
    'context': 'This is an illustrative pattern for a consumer mobile app buying installs through paid channels, not a report about a named company. Channel quality decides the budget, so funnels and retention have to be broken down by source from day one. Attribution arrives from the network, which means identity and time zone are the two things most likely to distort the picture.',
    'flow': [
      {
        'step': 'The install event carries the acquisition channel as a super property and the anonymous id from the first launch.',
        'code': "register({ channel: 'meta_paid', campaign: 'dec_retarget' });",
        'lang': 'js',
      },
      {
        'step': 'Signup funnels are broken down by channel, with the same window for every channel so the comparison is fair.',
        'code': 'funnel: install -> onboarding_done -> first_action, 7 days, ordered, breakdown channel',
        'lang': 'text',
      },
      {
        'step': 'Retention is compared per channel cohort on the value action, not on app opens.',
        'code': 'cohort: install_week, by channel | return event: first_action',
        'lang': 'text',
      },
      {
        'step': 'Spend per channel is joined in the warehouse so cost per retained user is visible next to the funnel.',
        'code': 'cac_per_retained_user = spend / users_retained_week4',
        'lang': 'text',
      },
    ],
    'failures': [
      {
        'what': 'A paid channel looks cheap on installs and expensive in reality.',
        'why': 'The funnel stops at signup, so cost is compared per install rather than per retained user.',
        'fix': 'Join spend in the warehouse and report cost per retained user beside the funnel, with the retention definition stated.',
      },
      {
        'what': 'Mobile events arrive late and the funnel undercounts a channel.',
        'why': 'Events queue on the device and flush when the app reopens, so users who completed the step appear to have stopped.',
        'fix': 'Use a window long enough for the flush cycle, check the same funnel at 24 hours and 7 days, and avoid comparing a channel measured hours apart.',
      },
      {
        'what': 'The same person is counted twice after reinstalling.',
        'why': 'A reinstall generates a new anonymous id and identify never links it to the previous user id.',
        'fix': 'Identify on sign-in with the same user id, keep the alias rule documented, and check the duplicate rate on the install event weekly.',
      },
    ],
    'question': 'Which number does the acquisition budget follow, and what makes that number comparable across channels with different volume and delay?',
  },
]

PROJECTS = [
  {
    'title': 'A clean instrumented flow with identity proof',
    'brief': 'Instrument one flow end to end, prove the identity merge, and write the lexicon entries for every event you send.',
    'time': 'One weekend',
    'stack': 'Mixpanel free tier or the HTTP API, any client, a script for the identity test',
    'steps': [
      {
        'text': 'Write the lexicon entries first: names, descriptions, typed properties, owners.',
        'code': 'event: project_created | properties: project_id string, template string',
        'lang': 'yaml',
      },
      {
        'text': 'Instrument the flow with identify before the first signed-in event and reset on logout.',
        'code': "mixpanel.identify('user_42'); ... mixpanel.reset();",
        'lang': 'js',
      },
      {
        'text': 'Send an anonymous event before login and a signed-in event after, then read the profile timeline.',
        'code': 'profile user_42 -> plan_viewed (anon) + project_created',
        'lang': 'text',
      },
      {
        'text': 'Test the shared-device case: reset, sign in as a second user, and confirm no leakage.',
        'code': 'user_7 timeline contains no events from user_42',
        'lang': 'python',
      },
    ],
    'done': [
      'One profile holds both the anonymous and the signed-in event.',
      'A second user on the same device sees no events from the first.',
      'Every event has a lexicon entry with typed properties and an owner.',
      'No property carries unbounded free text.',
    ],
    'learn': 'Identity and naming are the two decisions every report inherits. You will have both proven by a test rather than assumed.',
  },
  {
    'title': 'A funnel and retention pair with counts and a breakdown',
    'brief': 'Answer one product question with a funnel and a retention cohort, and write down what the numbers do not tell you.',
    'time': 'A weekend',
    'stack': 'Mixpanel reports or the export API, a small dataset, a written summary',
    'steps': [
      {
        'text': 'State the question, the population, the window, and the ordering rule before opening the report.',
        'code': 'question: do invited teammates improve retention? population: trials in December',
        'lang': 'text',
      },
      {
        'text': 'Build the funnel with counts and a breakdown by whether an invite happened.',
        'code': 'funnel: trial_started -> project_created -> invite_sent, 14 days, ordered, counts shown',
        'lang': 'text',
      },
      {
        'text': 'Build retention for both cohorts on the value action in N-day mode.',
        'code': 'cohort: invite_sent yes/no | return event: project_opened | N-day',
        'lang': 'text',
      },
      {
        'text': 'Write the limits: what the funnel cannot explain, and the next event or recording that would.',
        'code': 'funnel says where; next step is the event before invite_sent',
        'lang': 'text',
      },
    ],
    'done': [
      'The report title carries the population, window, and counts.',
      'Retention is measured on the value action in N-day mode for both cohorts.',
      'The summary names what the data does not explain.',
      'A next experiment is proposed with a metric and a duration.',
    ],
    'learn': 'A report is an argument with evidence attached. You will have the counts, the breakdown, and the honest limits of both.',
  },
  {
    'title': 'A cost and governance review',
    'brief': 'Audit a project for volume, naming, and personal data, then cut the waste without losing a question the team needs.',
    'time': 'A weekend',
    'stack': 'Mixpanel lexicon and event volume views, the export API, a short written review',
    'steps': [
      {
        'text': 'List the top ten events by volume and mark which ones any saved report actually uses.',
        'code': 'top10 volume -> 3 used, 4 unused, 3 duplicated under two names',
        'lang': 'text',
      },
      {
        'text': 'Find personal data in properties and decide drop, hash, or keep with a documented reason.',
        'code': 'email -> sha256, full_address -> drop, free_text -> drop',
        'lang': 'text',
      },
      {
        'text': 'Merge duplicate event names with a dual-send window and update the lexicon.',
        'code': 'projectCreated -> project_created (dual-send one release)',
        'lang': 'text',
      },
      {
        'text': 'Sample or drop the noisy events and record the expected volume change.',
        'code': 'scroll_depth sampled at 10% -> volume -38%',
        'lang': 'text',
      },
    ],
    'done': [
      'Every event in the top ten has a named consumer or a removal date.',
      'No property carries unhashed personal data.',
      'Duplicate names are merged with a documented window.',
      'The volume change is measured after the cut, not estimated.',
    ],
    'learn': 'Cost and privacy are the same taxonomy problem seen from two sides. You will have an audit that is defensible to finance and to a deletion request.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Identity: distinct_id, identify, and merges': {
      'svg': chain([
        {'t': 'First launch', 's': 'anonymous distinct_id', 'f': 'fails here: a new id is generated on every launch'},
        {'t': 'Events before login', 's': 'tracked against the anonymous id', 'f': 'fails here: they are dropped instead of queued'},
        {'t': 'identify(user_id)', 's': 'aliases anonymous to the person', 'f': 'fails here: called after the important events'},
        {'t': 'Profile merge', 's': 'one timeline, one set of properties', 'f': 'fails here: a stale property overwrites a newer value'},
        {'t': 'reset on logout', 's': 'next person starts clean', 'f': 'fails here: a shared device leaks events between users'},
      ]),
      'caption': 'How one person is stitched together across the login boundary, and where the stitch fails.',
      'steps': steps(*(
        ('First launch', 'generates an anonymous identifier and keeps it stable for the install', 'a distinct_id attached to every early event', 'regenerating it per launch turns one person into many anonymous users'),
        ('Events before login', 'record browsing and intent against the anonymous id', 'events waiting to be merged', 'dropping pre-login events removes the top of every funnel'),
        ('identify', 'binds the anonymous id to your user id at the moment identity is known', 'an alias that joins the two histories', 'identifying after the key event leaves the funnel entry under another identity'),
        ('Profile merge', 'combines events and profile properties under one person', 'one timeline and one property set', 'a property set by an old client can overwrite a newer value if clients disagree on ownership'),
        ('reset on logout', 'clears the identity so the next person starts fresh', 'a clean anonymous session', 'without reset, a shared device shows one user the events of another'),
      )),
    },
    'Funnels: ordered steps and conversion': {
      'svg': chain([
        {'t': 'Question', 's': 'what you actually want to know', 'f': 'fails here: the funnel is built before the question is written'},
        {'t': 'Population', 's': 'who is eligible', 'f': 'fails here: the entry event mixes two very different groups'},
        {'t': 'Steps and window', 's': 'ordered, with a stated conversion window', 'f': 'fails here: defaults are accepted silently'},
        {'t': 'Breakdown', 's': 'channel, platform, plan, group', 'f': 'fails here: the aggregate hides two opposite populations'},
        {'t': 'Next step', 's': 'an event, recording, or experiment', 'f': 'fails here: the drop-off is treated as the cause'},
      ]),
      'caption': 'A funnel is only as honest as the question, the population, and the window you wrote down first.',
      'steps': steps(*(
        ('Question', 'states what decision the funnel informs', 'a hypothesis worth testing', 'a funnel built first and interpreted later finds a story in any shape'),
        ('Population', 'defines who can enter, and how they are identified', 'an entry event and its counts', 'a mixed population of paid and organic users produces a rate that describes neither'),
        ('Steps and window', 'fixes the order and the conversion window', 'one number you can defend', 'defaults accepted without thought let two people report different rates from the same data'),
        ('Breakdown', 'splits the funnel by the property that explains behaviour', 'two or three populations with counts', 'an aggregate hides a channel that converts well and one that never does'),
        ('Next step', 'turns the drop-off into evidence: the preceding event, a recording, or an experiment', 'a change to test', 'reading the drop-off as a cause redesigns a step that was never the problem'),
      )),
    },
  },
}

VIDEOS = {
  'Events, properties, and the tracking plan': {
    'id': 'ROUbb-I38cI',
    'title': 'Mixpanel Tutorial: Everything You Need to Know in 2026',
    'channel': 'Ruben Ugarte',
    'length': 'tutorial',
    'views': '8.6k',
    'why': 'A practitioner covering the data model, events, and properties end to end. The most complete single walkthrough available, and it is not vendor-produced.',
  },
  'Identity: distinct_id, identify, and merges': {
    'id': 'E6FeqVRVZjM',
    'title': 'DWH -> Mixpanel',
    'channel': 'Aaron Krivitzky (AK)',
    'length': 'walkthrough',
    'views': '39',
    'why': 'A walkthrough of importing data into Mixpanel, which is where identifiers and distinct_id mapping have to be decided explicitly. Useful even if you only send events from a client.',
  },
  'Funnels: ordered steps and conversion': {
    'id': 'SUeE53ZlHcs',
    'title': 'How to setup Mixpanel funnels and event properties - Beginner Guide',
    'channel': 'TaskPilot',
    'length': 'beginner guide',
    'views': 'under 100',
    'why': 'A short setup walkthrough for funnels and the properties they rely on. Watch the ordering and window settings, which is where most funnel numbers are decided.',
  },
  'Retention, stickiness, and cohorts': {
    'id': 'M66XGPcCOgU',
    'title': 'Learn to Use Mixpanel: Funnels - Creating Cohorts and Viewing as Flows',
    'channel': 'Mixpanel',
    'length': 'tutorial',
    'views': '3.9k',
    'why': 'Official material on cohorts and flow views, which is the part of retention that people skip. Cohorts are what make a retention curve actionable.',
  },
  'Insights, breakdowns, and formulas': {
    'id': 'sRQCfmvh3vg',
    'title': 'Mixpanel Demo | Self-Serve Digital Analytics in Action',
    'channel': 'Mixpanel',
    'length': 'demo',
    'views': '22.2k',
    'why': 'A full product demo showing insights, breakdowns, and how a report is built from a question. Watch how a formula changes the conclusion.',
  },
  'Experiments and rollout measurement': {
    'id': 'LZfIPCXcIPE',
    'title': 'How Mixpanel Experiments Maximize Impact and Minimize Risk',
    'channel': 'Mixpanel',
    'length': 'demo',
    'views': '1.6k',
    'why': 'Covers the experiment workflow from the vendor, including how results are read. The assignment discipline is still on you.',
  },
  'Data governance: lexicon, naming, and PII': {
    'id': '0YHEdEDfji0',
    'title': 'Building Trust at Scale for Growth and AI: What to Do First, Next, and Later in Data Governance',
    'channel': 'Improving',
    'length': 'conference talk',
    'views': '48',
    'why': 'A governance talk from outside the analytics vendor, which is the right perspective for what may never be collected. Pair it with the lexicon discipline.',
  },
  'Export, warehouse sync, and cost control': {
    'id': 'C5PpgAXzB0c',
    'title': 'Exporting Data from Mixpanel',
    'channel': 'Ruben Ugarte',
    'length': 'walkthrough',
    'views': '197',
    'why': 'Shows the export path in practice, including what a raw export looks like. That is the starting point for any warehouse join.',
  },
}
