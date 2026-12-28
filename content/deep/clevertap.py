# -*- coding: utf-8 -*-
"""Deep page: CleverTap."""

from diagrams import chain, steps

PAGE = {
 'title': 'CleverTap',
 'standfirst': 'CleverTap is an engagement platform: you send it events and profile data, it builds audiences from them, and it sends messages to those audiences through push, in-app, email and SMS. The hard parts are not the campaigns. They are the identity model, the event taxonomy, and whether the number of people in a segment means what you think it means. This page is about wiring it so the segments are real and the messages land.',
 'what': {
  'plain': 'CleverTap stores two things about a person: a profile, which holds properties that describe them now, and a stream of events, which record what they did and when. Segments are queries over those two, evaluated on a schedule. Campaigns send a message to a segment once. Journeys send a sequence, triggered by an event or a segment entry, with waits and conditions between steps. The SDK on the device and the upload API on the server are the two ways data gets in, and the identity key is what decides whether two records are one person.',
  'picture': 'An app tracks a signup event before the user logs in, so it arrives with an anonymous identifier. After login, the app identifies the user with their phone number and the same person now exists twice: one anonymous profile with the signup and one identified profile with everything after. A journey triggered on signup reaches 40 percent fewer people than it should, and a win back campaign messages people who never left.',
  'aside': 'The interview version is an identity question: how do you keep one person as one profile across devices, anonymous sessions and a server side order feed. The answer is a defined identity contract, not a setting in the dashboard.',
 },
 'why': {
  'problem': 'Engagement platforms fail quietly in three ways. Identity breaks, so the same person is counted twice or two people are merged. The event taxonomy drifts, so a segment built on an event name stops matching when a release renames it. And deliverability degrades, because a campaign that sends too often trains people to disable notifications and there is no undo. None of these produces an error, and all of them look like a targeting problem in the report.',
  'before': 'Before these platforms, engagement was batch email and a cron job. The change is that messages are now triggered by behaviour in near real time, which means the quality of the trigger is the quality of the data. A journey that waits three days after an abandoned cart is only as good as the cart event, and a cart event that fires on a click rather than a saved cart produces a journey that messages people who were just browsing.',
  'aside': 'There is an engineering surface that decides most outcomes and gets the least attention: the send discipline. Frequency caps, quiet hours, per channel limits and suppression lists are configuration that has to be treated like code, with an owner and a review, because a mistake there is visible to every customer at once.',
 },
 'concepts': [
  {'name': 'What CleverTap is: the pieces',
   'body': 'Strip the product tour away and an engagement platform is three things: a store of profiles and events, a query engine that turns them into audiences, and a sender that puts messages on channels. The engineering question is what you own and what it owns. It owns delivery, channel integrations, template rendering and the retry behaviour of a push provider. You own the identity contract, the event taxonomy, the definition of every segment, and the send discipline that decides how often a person hears from you. Teams that treat the platform as the owner of all six end up with duplicate profiles, event names nobody can explain, and a channel that people turn off. The mental model that keeps this honest is that the platform is a database with a mail merge attached: profiles are mutable current state, events are immutable history, segments are saved queries, and campaigns and journeys are just two ways of reading an answer and sending something. Everything downstream inherits the quality of the two writes that feed it, so the identity key and the event names are the decisions that pay back most and the ones you cannot change cheaply later.',
   'code': '''// the two writes everything else depends on
clevertap.onUserLogin.push({ Site: { identity: account.phone } });        // who
clevertap.event.push("order_placed", { order_id, amount, currency });     // what happened

// what you own: identity, taxonomy, segment definitions, send discipline
// what it owns: delivery, channels, templates, retries''',
   'lang': 'js'},
  {'name': 'Events, profiles and the data model',
   'body': 'The data model is small and the discipline is in the names and the types. An event name is a public interface: segments, journeys, dashboards, exports and every downstream warehouse table reference it, so renaming one breaks all of them quietly, at different times, and usually months apart. Pick object_action in snake case, keep it, and version the schema in the repository with the properties each event carries, their types and the moment in the product when it fires. The moment matters as much as the name: order_placed after the payment webhook and order_placed at the review screen are different events wearing the same name, and the second one will double every revenue number you report. Volume is the other thing to design rather than discover. Events that fire on scroll, keystroke or render will arrive in the millions and cost you both storage and the query speed of every segment, so debounce them at the source, sample the ones you only need for trends, and keep the ones that drive money exact. Identity is the third leg: every event has to arrive with the identifier that decides whose it is, and that identifier has to be stable across sessions, devices and the server path, so that the same person on the phone and on the web is one profile and not two.',
   'code': '''// event schema, versioned in the repository, with the firing moment
// v3, 2026-12
// order_placed    { order_id, amount, currency, items }   after payment success webhook
// cart_updated    { items, value, currency }              debounced 5s, at most 1 per 30s
// search_performed{ query, results, filters }             after results render, sampled 20%
// app_open        {}                                      on foreground, deduped per 30 min

clevertap.event.push("order_placed", {
  order_id: order.id, amount: order.total_paise / 100, currency: "INR", items: order.lines.length,
});''',
   'lang': 'js'},
  {'name': 'Custom events versus profile properties',
   'body': 'The distinction is a decision table, and getting it wrong is the most common modelling error in these platforms. Ask three questions about a fact. Do you need its history? Then it is an event. Does it describe the person and change rarely? Then it is a profile property. Does it describe one action? Then it is an event and only an event, even if you also copy the latest value to the profile for convenience. The reason the third rule matters is that a profile property is overwritten, so a segment built on it silently means the most recent value: last_order_amount on the profile answers what did they spend last time, not what have they ever spent, and the two questions look identical in a segment builder. The reason the second rule matters is cost and clarity: profile properties evaluate faster and read better in an audience definition, so current state belongs there rather than being recomputed from events every time. A practical test is to write the question you want to answer and then ask which store can answer it. Did this person place three orders in a week is an event question. Is this person on the annual plan is a profile question. Can we tell how their spend changed over six months is an event question that a profile cannot answer at all.',
   'code': '''// the same fact, two places, two meanings
clevertap.event.push("order_placed", { order_id, amount: 1890, currency: "INR" });   // history
clevertap.profile.push({ Site: { plan: "annual", city: "Mumbai" } });                // current state

// decision table
// history needed          -> event
// current state, rare     -> profile
// single action           -> event only, never profile''',
   'lang': 'js'},
  {'name': 'Segments and audience building',
   'body': 'A segment is a saved query, and its size depends on when it was evaluated and how identity was resolved, which is why two dashboards can disagree about the same audience. Build segments from behaviour rather than from properties where you can, because behaviour is what changes and behaviour is what you are usually trying to influence. Keep the count honest: a segment that includes anonymous profiles will include people you cannot message on every channel, and a segment that includes users who uninstalled will include people whose push will bounce. Both inflate the number and depress the delivery rate. The discipline that makes segments maintainable is a naming convention that says who owns it and what it is for, plus a rule that a segment used by a live campaign is never edited in place, because the campaign will silently change audience mid flight. Version it instead: build the new query, run it as a shadow, compare the sizes, then point the campaign at the new one and archive the old. That one habit prevents the most confusing class of incident in these platforms, where a campaign performed well and then did not, and the only change was a segment edit nobody remembers making.',
   'code': '''// segment hygiene, expressed as the queries you would run against the export
// 1. size by channel reachability
SELECT COUNT(*) AS total,
       COUNT(*) FILTER (WHERE push_opt_in)  AS push_reachable,
       COUNT(*) FILTER (WHERE email_opt_in) AS email_reachable,
       COUNT(*) FILTER (WHERE distinct_id IS NULL) AS anonymous
FROM profiles WHERE segment_name = 'lapsed_90d';

// 2. shadow compare before repointing a campaign
-- SELECT COUNT(*) FROM profiles WHERE <new_query>;''',
   'lang': 'sql'},
  {'name': 'Campaigns: push, in-app, email, SMS',
   'body': 'A campaign is one message to one audience, and the channel decides most of its constraints. Push is free, immediate and the easiest way to lose a user: the platform permission is one switch, people disable it after two irrelevant messages, and there is no way to ask again. In-app messages reach people who are already in the app, which makes them the highest converting and least intrusive channel, and they are invisible to anyone who is not. Email is the most forgiving and the slowest, and its deliverability depends on your sending domain and your list hygiene. SMS is expensive per message, regulated, and in India requires templates and consent that have to be managed outside the platform. The engineering work is the suppression logic that sits across all four: a frequency cap per user per channel per week, a quiet hours window in the user timezone, a global suppression list for people who asked not to be contacted, and a rule that a transactional message never gets blocked by a marketing cap. Every one of those is a setting, and every one of them is a decision that should be written down, because the default is to send, and sending is the mistake that cannot be undone.',
   'code': '''// the checks that must pass before a marketing message is allowed out
function canSend(user, channel, now) {
  if (user.suppressed) return false;                        // global do not contact
  if (user.timezoneHour(now) < 9 || user.timezoneHour(now) > 21) return false;  // quiet hours
  if (countSent(user, channel, lastDays(7)) >= CAP[channel]) return false;      // frequency cap
  if (channel === "push" && !user.pushOptIn) return false;
  return true;
}
const CAP = { push: 3, in_app: 5, email: 2, sms: 1 };''',
   'lang': 'js'},
  {'name': 'Journeys and orchestration',
   'body': 'A journey is a state machine per person: a trigger puts them in, each step either sends, waits or branches, and an exit condition takes them out. The three things that decide whether a journey helps or annoys are the trigger, the wait and the exit. The trigger should be an event that proves intent, fired after the state is committed: a saved cart rather than a click, a completed onboarding step rather than a screen view. The wait should be long enough to be useful and short enough to be relevant, and it should be measured from the event rather than from the journey entry, or a delayed processing queue shifts every message in the sequence. The exit condition is the one teams forget: a cart abandonment journey with no exit on purchase will message people who already bought, which is the single most common cause of an angry support ticket in this category. Journeys also need a frequency cap that spans the journey, not per step, and a rule that a person cannot be in two journeys that both send on the same channel at the same time, or the caps you set per campaign are meaningless. Test with a seed audience and a shortened wait, then read the exit counts before you trust the conversion number.',
   'code': '''// journey definition, written down like a state machine
// trigger: cart_updated where items > 0 and value > 500      (after the cart API returns)
// step 1: wait 4 hours
// step 2: exit if order_placed since entry                   <- the exit everyone forgets
// step 3: push "still thinking about it?"                    (respects the global cap)
// step 4: wait 20 hours
// step 5: exit if order_placed since entry
// step 6: email with the saved cart
// exit: on order_placed, on unsubscribe, on support contact''',
   'lang': 'text'},
  {'name': 'Campaigns versus journeys',
   'body': 'A campaign is a broadcast with an end date, and a journey is a sequence with an exit. Choosing wrong produces either spam or silence, and the choice is usually obvious once you name the trigger. If the trigger is a calendar date or an editorial decision, it is a campaign: a launch, a sale, a newsletter. If the trigger is something the person did, and the message depends on when they did it, it is a journey: onboarding, abandonment, reactivation, renewal. The cost structure differs too, which is why the distinction is not cosmetic. A campaign is a one off spend of attention with a measurable window, so you judge it on delivery, click and conversion inside that window. A journey spends attention continuously and compounds, so you judge it on entry to completion, exit reasons, and the conversion rate of people who went through it against a holdout who did not. The two failure modes are symmetrical: a campaign used for onboarding tells people who already finished to finish, and a journey used for an announcement keeps telling people about news that is a week old. The rule that keeps this legible in a list of two hundred objects is that a campaign carries an end date and a journey carries an exit condition, and both are in the name.',
   'code': '''// naming that carries the contract
// CMP - 2026-12 - black friday announcement - ends 2026-12-01
// JNY - onboarding v4 - exit on first_order or 14d - owner growth

// and the holdout that tells you a journey earned its messages
const inHoldout = hash(user.id) % 100 < 10;''',
   'lang': 'js'},
  {'name': 'The SDK and event integration',
   'body': 'Two paths carry data in, and they fail differently. The SDK runs on the device: it batches, retries when offline, and attaches the identity it happens to know. It is the only way to see in-app behaviour, and it is as unreliable as devices are, so a batch queued in a tunnel can land hours late or never. The server upload API runs from your backend: reliable, idempotent by design if you make it so, and blind to anything the device never told the server. The pattern that works is both, with a rule per event: interface events from the SDK, money and lifecycle events from the server, and one canonical key on both so the streams join. Two things break that join in practice. The first is the anonymous to identified transition, because an event sent before login belongs to an anonymous profile and is only attributed to the person if the identify call carries a key the platform can merge on, which means the anonymous id has to be persisted before login and passed with it. The second is duplicate delivery, because a retry after a timeout is not distinguishable from a first attempt unless you send an idempotency key and check it on the way in. Both failures are invisible until a report is wrong, so the check that catches them is a reconciliation count: events in the warehouse for a day against events in the platform for the same day, by name, with a tolerance you can defend.',
   'code': '''# server side upload: canonical key, idempotency key, and a reconciliation count
def upload(order, db):
    key = f"order_placed:{order.id}"
    if not db.claim_idempotency(key):            # INSERT ... ON CONFLICT DO NOTHING
        return "duplicate"
    payload = {"d": [{
        "identity": order.user_id,               # same key the SDK identifies with
        "type": "event",
        "evtName": "order_placed",
        "evtData": {"order_id": order.id, "amount": order.total_paise / 100, "currency": "INR"},
        "ts": int(order.paid_at.timestamp()),
    }]}
    r = requests.post(f"https://{REGION}.clevertap.com/1/upload", params={"acct_id": ACCT},
                      headers={"X-CleverTap-Account-Id": ACCT, "X-CleverTap-Passcode": PASS,
                               "Content-Type": "application/json"},
                      data=json.dumps(payload), timeout=10)
    return r.status_code == 200''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'The signup journey that reached 60 percent of signups',
   'problem': 'An app fires a signup event from the onboarding screen before the account is created, then identifies the user with their phone number after the account is created. A journey triggered on signup reaches 2,100 people a month against 3,500 actual signups. Support also reports that some users get the welcome series twice. Diagnose the identity problem and fix it without losing the anonymous behaviour.',
   'steps': [
    {'text': 'Compare the journey entry count against the account table, by day, to size the gap rather than guessing at it.',
     'code': '''SELECT DATE(created_at) AS day,
       COUNT(*) AS accounts_created,
       (SELECT COUNT(*) FROM journey_entries WHERE journey = 'welcome_v2' AND DATE(entry_ts) = day) AS journey_entries
FROM accounts WHERE created_at >= CURRENT_DATE() - 30 GROUP BY 1 ORDER BY 1 DESC;''',
     'lang': 'sql'},
    {'text': 'Fire the signup event after the account exists, with the canonical key already attached, and identify before pushing.',
     'code': '''// before: event on the onboarding screen, identity later
// after: identify first, then push, at the moment the account is created
clevertap.onUserLogin.push({ Site: { identity: account.phone, name: account.name } });
clevertap.event.push("signup_completed", { method: "otp", plan: "trial" });''',
     'lang': 'js'},
    {'text': 'Check the duplicate path: a retry on a failed request re-firing the event, and the app start identify re-triggering the journey.',
     'code': '''// the journey trigger must be a one-time event, not an app start condition
// and the push must be guarded against retry
function pushOnce(key, event, props) {
  if (sessionStorage.getItem(key)) return;
  sessionStorage.setItem(key, "1");
  clevertap.event.push(event, props);
}''',
     'lang': 'js'},
   ],
   'final': 'With identification before the event and the trigger changed from a screen view to signup_completed, journey entries matched accounts within 2 percent, and the duplicate welcome series disappeared. The anonymous behaviour before login was preserved by keeping the pre-login events on the anonymous profile and letting the platform merge on identify.'},
  {'title': 'The cart journey that messaged people who already bought',
   'problem': 'A cart abandonment journey sends three messages over four days. Revenue attributed to it is strong, but 22 percent of the people who receive message two have already placed the order, and support gets complaints that read as if the company does not know its own customers. Add the missing exit and measure it properly.',
   'steps': [
    {'text': 'Quantify it from the journey log rather than the dashboard: for each message, how many recipients had ordered since entry.',
     'code': '''SELECT step, COUNT(*) AS sent,
       COUNT(*) FILTER (WHERE EXISTS (
         SELECT 1 FROM orders o WHERE o.user_id = j.user_id AND o.placed_at BETWEEN j.entry_ts AND j.step_ts
       )) AS already_ordered
FROM journey_steps j WHERE journey = 'cart_abandon_v3' AND step >= 2
GROUP BY step ORDER BY step;''',
     'lang': 'sql'},
    {'text': 'Add an exit condition on purchase at every step, and a global suppression so a purchased user cannot re-enter for 7 days.',
     'code': '''// exit at every step, not only at the end
// exit: order_placed since entry  |  unsubscribe  |  support_contact
// re-entry: blocked for 7 days after exit

function canEnter(user, now) {
  if (lastExit(user, "cart_abandon_v3") && daysSince(lastExit(user, "cart_abandon_v3"), now) < 7) return false;
  return cartHasItems(user) && !orderedSince(user, days(7));
}''',
     'lang': 'js'},
    {'text': 'Measure against a holdout, because a cart journey always looks good in attribution: the people who abandon a cart are the people most likely to buy anyway.',
     'code': '''# 10 percent of eligible users never enter; compare 7 day purchase rate
lift = purchase_rate(entered) - purchase_rate(holdout)
print(f"incremental purchase rate: {lift:.3%}")''',
     'lang': 'python'},
   ],
   'final': 'With the exit at every step, messages to already purchased users fell to under 1 percent, and the holdout showed a real incremental purchase rate of 2.4 percent rather than the 11 percent attribution claimed. The journey stayed, with one fewer message, because the third message added nothing against the holdout.'},
  {'title': 'The push campaign that trained people to turn notifications off',
   'problem': 'An app runs a daily re-engagement push to everyone who has not opened in three days. Open rates fall from 6 percent to 1.4 percent over two months, opt-out rate rises from 2 to 11 percent a month, and the growth team concludes that push does not work. There is no cap, no quiet hours and no segment hygiene.',
   'steps': [
    {'text': 'Measure the damage by cohort: opt-out rate per number of pushes received in the month.',
     'code': '''SELECT pushes_received, COUNT(*) AS users,
       ROUND(100.0 * COUNT(*) FILTER (WHERE opted_out) / COUNT(*), 2) AS opt_out_pct
FROM user_month WHERE month = '2026-11' GROUP BY 1 ORDER BY 1;''',
     'lang': 'sql'},
    {'text': 'Put a cap and quiet hours in front of the sender, and make the cap a hard check rather than a setting someone can override.',
     'code': '''function maySendPush(user, now) {
  if (!user.pushOptIn) return false;
  if (user.localHour(now) < 10 || user.localHour(now) > 20) return false;
  if (pushesSent(user, lastDays(7)) >= 3) return false;
  if (user.receivedPushIn(lastHours(24))) return false;
  return true;
}''',
     'lang': 'js'},
    {'text': 'Replace the blanket send with a smaller, behavioural audience and a message that says something the user does not already know.',
     'code': '''// audience: lapsed 14 to 45 days, at least 2 sessions lifetime, not in a journey
// message: the specific thing that changed for them (new arrivals in a browsed category)
// and a holdout so the effect is measurable rather than assumed''',
     'lang': 'text'},
   ],
   'final': 'With a three per week cap, quiet hours and a narrower audience, opt-outs fell to 1.8 percent a month and open rate recovered to 4.9 percent on a fifth of the volume. The channel was never broken. The send discipline was, and the fix was configuration with an owner rather than a better message.'},
  {'title': 'The segment whose size nobody could explain',
   'problem': 'A win back campaign targets users who have not opened the app in 60 days. The segment shows 84,000 users. The analytics team computes 61,000 from the warehouse. The campaign delivers to 47,000. Three numbers, one audience, and the result is judged on a conversion rate computed against the wrong denominator.',
   'steps': [
    {'text': 'Break the segment down by reachability and identity, which is where the first gap lives.',
     'code': '''SELECT COUNT(*) AS segment_size,
       COUNT(*) FILTER (WHERE push_opt_in)  AS push_reachable,
       COUNT(*) FILTER (WHERE email_opt_in) AS email_reachable,
       COUNT(*) FILTER (WHERE is_anonymous) AS anonymous,
       COUNT(*) FILTER (WHERE uninstalled)  AS uninstalled
FROM profiles WHERE segment_name = 'lapsed_60d';''',
     'lang': 'sql'},
    {'text': 'Reconcile the definition against the warehouse query, line by line, because one differing condition explains most of the gap.',
     'code': '''-- platform: last app open > 60 days
-- warehouse: no event of type app_open in 60 days
-- the difference: users who never sent app_open at all, and sessions that only sent profile updates
SELECT COUNT(*) FROM users u WHERE NOT EXISTS (
  SELECT 1 FROM events e WHERE e.user_id = u.id AND e.name = 'app_open' AND e.ts >= now() - interval '60 days'
);''',
     'lang': 'sql'},
    {'text': 'Check the join between the device stream and the server stream, because the remaining gap is usually an identity split rather than a missing event.',
     'code': '''-- the same person, two profiles, because login identified with a different key
SELECT s.user_id, COUNT(DISTINCT s.profile_id) AS profiles
FROM (
  SELECT user_id, profile_id FROM platform_profiles WHERE source = 'sdk'
  UNION ALL
  SELECT user_id, profile_id FROM platform_profiles WHERE source = 'server'
) s GROUP BY s.user_id HAVING COUNT(DISTINCT s.profile_id) > 1;''',
     'lang': 'sql'},
    {'text': 'Report conversion against delivered, not against segment size, and publish the reachable count next to the segment.',
     'code': '''# the only honest denominator for a campaign result
conversion_rate = conversions / delivered
# and the report states: segment 84,000, reachable 49,000, delivered 47,000''',
     'lang': 'python'},
   ],
   'final': 'The 23,000 difference had two causes. About 14,000 were anonymous profiles and uninstalled users the segment counted and no channel could reach. The other 9,000 were one audience split across two profiles, because the SDK identified with a device id at first launch and the server upload identified with the account id, and nothing merged them. Fixing the identify call to pass the persisted anonymous id collapsed the duplicate profiles and moved 9,000 people back into the segment. Reporting against delivered changed the campaign conversion rate from 1.1 to 2.0 percent, and the audience size finally meant something: 47,000 people who could receive a message.'},
 ],
 'mistakes': [
  {'title': 'Firing the signup event before identifying the user',
   'wrong': 'The event goes out from the onboarding screen with an anonymous identifier and the identify call happens after the account is created. The event lives on a profile nobody can message, journeys under reach, and some users get the welcome series twice.',
   'right': 'Identify first, then push the event that proves the account exists, using one canonical key that every SDK call and every server upload shares.',
   'why': 'Identity is resolved at the moment the event is written, and a later identify merges profiles in ways that are hard to predict. You catch it by comparing journey entries against the account table, which shows the gap within a day.'},
  {'title': 'Storing event facts on the profile',
   'wrong': 'Last order amount, last search query and last watched category are all written to the profile, so every segment built on them means the most recent value rather than the history. A win back segment on last order amount silently targets people by their latest order only.',
   'right': 'Keep anything you need a history of on the event with its own properties, and copy only genuinely current state to the profile.',
   'why': 'A profile property is overwritten and the previous value is gone, so the segment answers a different question than the one being asked. You catch it by asking, for each profile property a segment uses, whether anyone will ever want the previous value.'},
  {'title': 'Journeys without an exit condition',
   'wrong': 'A cart abandonment journey sends three messages over four days and never exits on purchase, so a fifth of the recipients have already bought by message two. Support hears about it before analytics does.',
   'right': 'An exit on the conversion event at every step, a re-entry block, and a holdout so the incremental effect is measurable rather than attributed.',
   'why': 'A journey is a state machine and a missing transition keeps sending to people who have moved on. You catch it by joining journey steps to orders between entry and send, which is one query and should run weekly.'},
  {'title': 'Sending without caps or quiet hours',
   'wrong': 'A daily re-engagement push to everyone inactive, at whatever hour the scheduler runs, with no weekly cap. Opt-outs rise from 2 to 11 percent a month and the channel is declared dead.',
   'right': 'A hard cap per user per channel per week, quiet hours in the user local time zone, and a suppression list that transactional messages are exempt from but marketing never is.',
   'why': 'Push permission is one switch and it is spent permanently by irrelevance. You catch it by reporting opt-out rate per number of messages received per month, which makes the relationship visible before it is fatal.'},
  {'title': 'Judging a campaign on segment size rather than delivered',
   'wrong': 'The report divides conversions by the segment count, which includes anonymous profiles and uninstalled devices. The campaign looks worse than it is, and the next one is given a smaller budget for no reason.',
   'right': 'Report reachable and delivered counts beside the segment size, and compute conversion against delivered, stating all three numbers on the report.',
   'why': 'Segment size is a query result, not an audience you can reach, and the gap is usually a fifth to a third. You catch it by breaking the segment down by opt-in and identity before the campaign is sent, not after.'},
 ],
 'interview': [
  {'q': 'What does an engagement platform like CleverTap actually store?',
   'a': 'Two things per person: a profile of current properties, and an immutable stream of events with their own properties. Segments are saved queries over both, evaluated on a schedule, and campaigns and journeys read those answers at send time. The identity key is what decides whether two records are one person, and it is the part most integrations get wrong.'},
  {'q': 'A journey reaches fewer people than the number of signups. How do you investigate?',
   'a': 'Compare journey entries against the account table by day to size the gap, then check the identity: an event fired before identification lands on an anonymous profile. Then check the trigger itself, because a screen view fires on every render while a completed event fires once. And check for duplicates from retries, which cause the opposite symptom.'},
  {'q': 'When does a fact belong on the event and when on the profile?',
   'a': 'Anything you need a history of goes on the event, even if you also copy the latest value to the profile. Anything that describes the person and changes rarely goes on the profile. Anything describing a single action goes only on the event, because a profile property loses the previous value and a segment on it silently means the most recent one.'},
  {'q': 'How would you stop a cart abandonment journey from messaging people who already bought?',
   'a': 'An exit condition on the purchase event at every step, not only at the end, plus a re-entry block for a few days. Then measure it: join journey steps to orders between entry and send and report the share of recipients who had already ordered. If that number is above a couple of percent, the exit is missing or mis-specified.'},
  {'q': 'Design the send discipline for an app with four channels.',
   'a': 'A per user per channel per week cap, quiet hours in the user local time zone, a global suppression list for people who asked not to be contacted, transactional messages exempt from marketing caps, and a rule that a user cannot be in two journeys sending on the same channel at once. All of it enforced in one function in front of the sender, with an owner and a review.'},
  {'q': 'How do you know a campaign or journey actually worked?',
   'a': 'A holdout. For a journey, ten percent of eligible users never enter and the comparison is purchase or retention rate against that group. For a campaign, a randomised slice that does not receive it. Attribution inside the platform will always look good because the audiences are selected for intent, so the holdout is the only number that answers whether the messages caused anything.'},
  {'q': 'A segment shows 84,000 users and the campaign delivers to 47,000. What are the missing 37,000?',
   'a': 'Anonymous profiles with no identity, users who have not opted in to the channel, uninstalled devices whose push will bounce, and users suppressed by a cap or quiet hours. The honest fix is to report reachable and delivered next to segment size, and to compute conversion against delivered.'},
  {'q': 'How would you wire the SDK and the server side upload so the data joins?',
   'a': 'One canonical identity key, present on both. UI events from the SDK, money events from the server, and an explicit identify at login and app start so the anonymous to identified transition is deliberate. Server uploads have to be idempotent, keyed on the event identity, because a retry that duplicates an order corrupts every revenue report.'},
  {'q': 'What would you check before a large push campaign goes out?',
   'a': 'The audience definition and its reachable size, the cap and quiet hours in force, the suppression list, the deep link target on both platforms, the message in a seed send, and the holdout. Then the send time in the users time zones, not the team time zone. Most push incidents are one of those six, and all six are checkable in ten minutes.'},
  {'q': 'How do you keep event names from drifting as the app grows?',
   'a': 'A schema in the repository with names, properties and the moment each event fires, reviewed like an API change, plus a monthly diff between the events actually received and the schema. Renaming is a breaking change, so the pattern is to add the new event, dual write, migrate the segments, then retire the old one.'},
 ],
 'practice': [
  {'task': 'Write an event schema for an app and implement it with one identity key: event names, properties and the moment each fires, with an identify call at login and app start, and a server upload for money events.',
   'good': 'A schema short enough to review, one helper for pushing so no component pushes raw, and an identity transition that is explicit rather than incidental. The good version proves it by comparing journey entries against the accounts table and getting a gap under 2 percent.'},
  {'task': 'Build a send discipline layer: a function in front of every marketing send that enforces a per channel weekly cap, quiet hours in the user time zone, a global suppression list and a journey concurrency rule.',
   'good': 'One function, called by every sender, with a log line for each suppressed send and the reason, and a report of opt-out rate per messages received per month. The good version can say no to a campaign and show why.'},
  {'task': 'Audit a live journey: entry counts against the source of truth, exit coverage at every step, share of recipients who had already converted, and a holdout comparison.',
   'good': 'A one page audit with four numbers and a decision: keep, shorten or kill. The good version finds the missing exit, quantifies the wasted messages, and measures incrementality rather than attribution.'},
 ],
 'next': [
  ['Google Analytics', '/skill/google-analytics/'],
  ['AOV optimization', '/skill/aov-optimization/'],
 ],
}

VIDEOS = {
 'What CleverTap is: the pieces': {
  'id': 'Hcv0Fn04rEM', 'title': 'Product Demo: Introduction to CleverTap',
  'channel': 'CleverTap', 'length': '7:15', 'views': '24,120',
  'why': 'The vendor walking through profiles, events, segments and campaigns in one pass, which is the fastest way to see how the pieces relate. It is a demo, so treat the capability claims as marketing and the object model as accurate.'},
 'Events, profiles and the data model': {
  'id': 'laTcVKe_Iqk', 'title': 'CleverTap Events Explained: Real Use Cases + Live Demo [2025 Tutorial]',
  'channel': 'Tanisha Arora', 'length': '14:46', 'views': '3,699',
  'why': 'The clearest third party explanation of how events and profiles are written and what they are used for, with the live product rather than slides. Small channel, and it is specific where the vendor videos stay general.'},
 'Custom events versus profile properties': {
  'id': 'wCAuAZojDIY', 'title': 'CleverTap Events Explained: Custom Events vs. User Profile',
  'channel': 'Chapter Zero', 'length': '7:44', 'views': '188',
  'why': 'The only video I found that treats the event versus profile distinction as the central question, which is exactly the modelling decision this concept covers. Very small channel, and the distinction is right.'},
 'Segments and audience building': {
  'id': 'xFnOMPZwmhE', 'title': "CleverTap's Intent Based Segmentation",
  'channel': 'CleverTap', 'length': '0:43', 'views': '737',
  'why': 'Forty three seconds on building an audience from intent, which is enough to see the interface and nothing about the pitfalls. The hygiene rules, reachability and shadow comparison, are written out on this page because no video covers them.'},
 'Campaigns: push, in-app, email, SMS': {
  'id': 'GTXQKQiZuXs', 'title': 'How to create engaging Web Push Notifications Campaign with CleverTap',
  'channel': 'CleverTap', 'length': '4:07', 'views': '2,862',
  'why': 'A campaign built end to end in the product, which is the mechanical half of this concept. Frequency caps and quiet hours are configuration in the same screens and the send discipline section on this page is the part that matters.'},
 'Journeys and orchestration': {
  'id': 'QAjM6zGfk0I', 'title': "How to use CleverTap's Journeys: Sample Journey creation",
  'channel': 'CleverTap', 'length': '4:05', 'views': '6,574',
  'why': 'A journey built step by step, including waits and conditions, which is the quickest way to understand the state machine. It does not cover exits, which is the failure this concept spends most of its words on.'},
 'Campaigns versus journeys': {
  'id': 'A4UotZoRXnY', 'title': 'How to use CleverTap Journeys: Getting Started',
  'channel': 'CleverTap', 'length': '2:56', 'views': '2,629',
  'why': 'Short orientation on when a journey is the right tool, which is the choice this concept is about. Vendor material, so it does not argue against journeys where a campaign would do better.'},
 'The SDK and event integration': {
  'id': '44d1yU3rUp8', 'title': 'Clevertap Push Notifications in to your android app in less than 5 minutes using clevertap assistant',
  'channel': 'Clevertap Assistant', 'length': '10:17', 'views': '5,168',
  'why': 'Shows the SDK integration and the first event reaching the dashboard, which is the part that has to work before anything else does. Small channel, and the server upload path is on this page because it is not in the video.'},
}

DIAGRAMS = {"concept": {
 'Events, profiles and the data model': {
  'svg': chain([
   {"t": "App action", "s": "a screen, a tap, an order", "f": "fails here: the event fires before the account exists"},
   {"t": "Identity", "s": "the key that says whose event it is", "f": "fails here: anonymous id, then a later identify"},
   {"t": "Write", "s": "event row plus profile update", "f": "fails here: the same fact is written to the profile and the history is lost"},
   {"t": "Segment", "s": "saved query over profiles and events", "f": "fails here: the segment counts profiles that no channel can reach"},
   {"t": "Message", "s": "campaign or journey step", "f": "fails here: the trigger fires twice and the user is messaged twice"},
  ]),
  'caption': "One action from the app to a message, and the five places identity or history is lost.",
  'steps': steps(
   ("App action", "is what the person did: opened a screen, added an item, placed an order", "a fact worth recording", "the action happens before the account exists, so the event has no stable owner and lands on a profile nobody can message"),
   ("Identity", "attaches the canonical key so the platform knows whose event it is", "an event owned by one person", "the event goes out anonymous and the identify arrives later, so the platform merges two profiles and the journey trigger has already missed"),
   ("Write", "stores the event with its properties and updates the profile with current state", "history plus current state", "a fact that needs a history is written only to the profile, where the next value overwrites it and every segment on it means something else"),
   ("Segment", "evaluates the saved query over both stores on a schedule", "an audience with a size", "the query includes anonymous and uninstalled profiles, so the size is larger than the number of people any channel can reach"),
   ("Message", "sends a campaign or a journey step to the audience", "a delivered message", "the trigger is a screen view rather than a completed action, so the same person enters twice and receives the sequence twice"),
  ),
 },
 'Journeys and orchestration': {
  'svg': chain([
   {"t": "Trigger", "s": "an event that proves intent", "f": "fails here: a click is used instead of a committed cart"},
   {"t": "Wait", "s": "measured from the event, not the queue", "f": "fails here: processing delay shifts every message"},
   {"t": "Condition", "s": "branch on current state", "f": "fails here: the condition reads a profile property that changed"},
   {"t": "Send", "s": "respects cap and quiet hours", "f": "fails here: the journey ignores the global cap"},
   {"t": "Exit", "s": "conversion, unsubscribe, support contact", "f": "fails here: no exit, so buyers keep getting abandoned cart messages"},
  ]),
  'caption': "A journey step by step, with the exit that most journeys forget.",
  'steps': steps(
   ("Trigger", "puts a person into the journey when an event proves intent", "an entry with a timestamp", "the trigger is a button click rather than a saved cart, so the journey messages people who were browsing and never intended to buy"),
   ("Wait", "holds the person for a duration measured from their entry", "a scheduled next step", "the wait is measured from when the queue processed the entry rather than from the event, so a backlog shifts every message in the sequence"),
   ("Condition", "branches on the current state of the profile or the events since entry", "a path through the journey", "the condition reads a profile property that another process overwrites, so two people with the same behaviour take different paths for no reason anyone can explain"),
   ("Send", "delivers the message through a channel, subject to the send discipline", "a message the person receives", "the journey sends on its own schedule and ignores the global frequency cap, so a person in two journeys gets five messages in a week"),
   ("Exit", "removes the person when the outcome happens or they ask to stop", "no further messages", "there is no exit on purchase, so people who already bought keep receiving reminders to complete an order they completed"),
  ),
 },
}, "company": {
 'A fintech app and its engagement platform': {
  'svg': chain([
   {"t": "Signup", "s": "account created, identity set", "f": "fails here: the event fires before the account exists"},
   {"t": "Events", "s": "SDK and server upload with one key", "f": "fails here: the server upload uses a different key and does not join"},
   {"t": "Segments", "s": "behaviour queries, evaluated nightly", "f": "fails here: the segment counts unreachable profiles"},
   {"t": "Journeys", "s": "onboarding and reactivation with exits", "f": "fails here: no exit on the conversion event"},
   {"t": "Send discipline", "s": "caps, quiet hours, suppression", "f": "fails here: each journey caps itself and the total is unbounded"},
  ]),
  'caption': "An engagement stack end to end, and the five places a message goes to the wrong person.",
  'steps': steps(
   ("Signup", "creates the account and sets the canonical identity before anything else is recorded", "a profile with a stable key", "the signup event is pushed from the onboarding screen before the account exists, so the journey that should start on signup never sees it"),
   ("Events", "arrive from the SDK for UI behaviour and from the server for money, both carrying the same key", "one person with one history", "the server upload uses a database id while the SDK uses a phone number, so the two streams never join and revenue events sit on profiles nobody messages"),
   ("Segments", "query behaviour and properties on a schedule and return an audience", "a size and a definition", "the segment includes anonymous profiles and uninstalled devices, so its size overstates reach by a third and campaign results are computed against the wrong denominator"),
   ("Journeys", "sequence messages with waits, conditions and exits", "a delivered sequence", "there is no exit on the conversion event, so people who complete the action keep receiving reminders and support absorbs the complaints"),
   ("Send discipline", "applies caps, quiet hours and suppression across every sender", "a bounded number of messages per person", "each journey enforces its own cap and nothing enforces a total, so a user in three journeys receives nine messages in a week and disables notifications permanently"),
  ),
 },
}}

COMPANY = [
 {'title': 'A fintech app and its engagement platform',
  'context': 'A fintech app with 900,000 monthly active users runs onboarding, reactivation and payment reminder journeys through CleverTap, with push, in-app and SMS. Events come from the Android and iOS SDKs plus a server upload for payments, and the data team keeps a warehouse copy for reporting. Their incidents are all one of three: a journey that reaches fewer people than it should, a user messaged after they already did the thing, or two dashboards that disagree about how many people are in a segment.',
  'flow': [
   {'step': 'One identity key, set before any event that matters, on both the SDK and the server upload.',
    'code': '''// on account creation, identify first
clevertap.onUserLogin.push({ Site: { identity: account.phone, name: account.name, kyc: "pending" } });
clevertap.event.push("account_created", { method: "otp", source: "referral" });

# and the server upload uses the same key
payload = {"d": [{"identity": account.phone, "type": "event", "evtName": "payment_made",
                  "evtData": {"amount": 2499, "currency": "INR", "method": "upi"}}]}''',
    'lang': 'js'},
   {'step': 'Events carry their own properties, and the profile carries only current state.',
    'code': '''// history on the event
clevertap.event.push("payment_made", { amount: 2499, currency: "INR", method: "upi", on_time: true });
// current state on the profile
clevertap.profile.push({ Site: { kyc: "verified", plan: "plus", last_payment_on_time: true } });''',
    'lang': 'js'},
   {'step': 'Every journey has an exit at every step, and a re-entry block.',
    'code': '''// JNY - onboarding v6
// trigger: account_created
// step 1: wait 30 min, exit if kyc_submitted
// step 2: push "finish your KYC"
// step 3: wait 24h, exit if kyc_submitted or payment_made
// step 4: sms with a support link
// exit: kyc_submitted | payment_made | unsubscribe | support_contact
// re-entry blocked 14 days after exit''',
    'lang': 'text'},
   {'step': 'A single send discipline function in front of every sender, with the cap enforced across journeys.',
    'code': '''function maySend(user, channel, now, journeyId) {
  if (user.suppressed) return false;
  if (user.localHour(now) < 9 || user.localHour(now) > 21) return false;
  if (totalSent(user, lastDays(7)) >= 4) return false;
  if (sentOn(user, channel, lastDays(7)) >= CAP[channel]) return false;
  if (activeJourneys(user, channel).filter(j => j !== journeyId).length > 0) return false;
  return true;
}''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'The onboarding journey reached 58 percent of new accounts, and the ones it missed were disproportionately users who signed up from the website and then installed the app.',
    'why': 'The account_created event fired from the onboarding screen before the account existed, so it landed on an anonymous profile, and the identify call that followed merged profiles after the journey trigger had already been evaluated. Web signups then installed the app and identified into a fresh profile with no history.',
    'fix': 'Identify before pushing, one canonical key on every path, and the trigger changed to an event that fires after the account row exists. Journey entries now match new accounts within 2 percent, and a weekly query compares the two.'},
   {'what': 'Users who had already completed KYC kept receiving reminders to complete it, and support tickets about it grew to 400 a month.',
    'why': 'The journey had an exit condition only at the end, not at each step, and the KYC completion event came from the server with a different identity key, so the exit condition could not see it even when it did fire.',
    'fix': 'Exit conditions on every step, an identity fix so the server event joins the same profile, and a weekly audit that joins journey steps to the completion event and reports the share of recipients who had already converted. That share is now under 1 percent.'},
   {'what': 'A user in three journeys received nine messages in a week, disabled push, and the reactivation campaign that depended on push lost a third of its reachable audience in a quarter.',
    'why': 'Each journey enforced its own frequency cap and nothing enforced a total across journeys. The platform settings allowed per campaign caps, and everyone assumed that meant per user.',
    'fix': 'One send discipline function in front of every sender, enforcing a total weekly cap, per channel caps, quiet hours and a rule that a user cannot be in two journeys sending on the same channel. Push opt-out rate fell from 9 to 2.4 percent a month.'},
  ],
  'question': 'A journey reaches fewer people than the source of truth says should qualify. What are the three checks you would run, in order, and what would each one tell you?'},
 {'title': 'A marketplace and its segment definitions',
  'context': 'A marketplace with 1.4 million registered users runs win back, category reactivation and seller nudges through the platform, and the growth team reads segment sizes as if they were audiences. The warehouse team computes the same segments independently for board reporting, and the two disagree by 15 to 40 percent depending on the segment. Their incidents are all one of three: a campaign judged against the wrong denominator, a segment edited in place mid flight, or a message that reached people who had unsubscribed.',
  'flow': [
   {'step': 'Every segment is defined once, in a versioned query, with the platform and the warehouse both derived from the same definition.',
    'code': '''-- segment: lapsed_90d_v3 (owner growth, created 2026-11-04)
SELECT user_id FROM users u
WHERE NOT EXISTS (SELECT 1 FROM events e
                  WHERE e.user_id = u.id AND e.name = 'app_open'
                    AND e.ts >= now() - interval '90 days')
  AND u.deleted_at IS NULL;''',
    'lang': 'sql'},
   {'step': 'Reachability is computed and published next to the size, so nobody reads a segment count as an audience.',
    'code': '''SELECT COUNT(*) AS size,
       COUNT(*) FILTER (WHERE push_opt_in)  AS push_reachable,
       COUNT(*) FILTER (WHERE email_opt_in) AS email_reachable,
       COUNT(*) FILTER (WHERE uninstalled)  AS uninstalled
FROM profiles WHERE segment_name = 'lapsed_90d_v3';''',
    'lang': 'sql'},
   {'step': 'A campaign points at a versioned segment, never at a query that can be edited in place, and a shadow comparison runs before the repoint.',
    'code': '''// CMP - 2026-12 - winback - segment lapsed_90d_v3 - ends 2026-12-20
// before repointing to v4: run both, compare sizes and overlap
-- SELECT COUNT(*) FROM profiles WHERE <v4_query>;
-- SELECT COUNT(*) FROM (SELECT user_id FROM v3 INTERSECT SELECT user_id FROM v4) x;''',
    'lang': 'text'},
   {'step': 'Suppression is enforced at send time against the live subscription state, not against a list exported last week.',
    'code': '''function canSend(user) {
  if (user.unsubscribed_all) return false;
  if (user.bounced_hard) return false;
  if (user.deleted_requested) return false;
  return true;
}''',
    'lang': 'js'},
  ],
  'failures': [
   {'what': 'A win back campaign reported a 1.1 percent conversion rate and was cut, while the same programme in the previous quarter had reported 2.0 percent. Nothing about the campaign had changed except the denominator.',
    'why': 'The report divided conversions by the segment size, which included anonymous profiles and uninstalled devices that no channel could reach. The reachable audience was 47,000 of an 84,000 segment, so every result was understated by nearly half.',
    'fix': 'Reachability is computed and published beside the segment size, and conversion is reported against delivered with all three numbers on the report. The programme was restored and the comparison across quarters became meaningful.'},
   {'what': 'A campaign that had performed well for six weeks collapsed overnight, and nobody could explain it until someone found a segment edit made the same afternoon.',
    'why': 'The segment was edited in place to add an exclusion, so the live campaign silently changed audience mid flight. There was no version, no change log and no shadow comparison, so the effect appeared as an unexplained performance drop.',
    'fix': 'Segments are versioned, campaigns point at a version, and any change is a new version with a shadow comparison of size and overlap before the campaign is repointed. Editing a live segment is now blocked by process and visible in the audit.'},
   {'what': 'A reactivation message reached 3,000 people who had unsubscribed, because the suppression list was exported weekly and the campaign used the export.',
    'why': 'Suppression was a data problem handled by a spreadsheet rather than a check at send time, so any change between the export and the send was invisible to the campaign.',
    'fix': 'Suppression is enforced at send time against live subscription state, with the export kept only for reporting. A pre-send check counts recipients against the live suppression table and blocks the campaign if the overlap is not zero.'},
  ],
  'question': 'Your segment says 84,000 and your campaign delivered to 47,000. How would you explain the difference to a stakeholder in one sentence, and what would you change so the number means the same thing next month?'},
]

PROJECTS = [
 {'title': 'An identity contract with an audit',
  'brief': 'Write the identity contract for an app and implement it: one canonical key, identify at login and app start, server uploads using the same key, and an audit that compares journey entries and event counts against your own database.',
  'time': '5 hours',
  'stack': 'Node 22 or Python, the platform SDK and upload API, Postgres, a weekly audit job',
  'steps': [
   {'text': 'Write the contract: the key, when it is set, and what happens to the anonymous events before it.',
    'code': '''# identity contract v1
# canonical key: phone in E.164, set at account creation and on every app start
# pre-login events stay anonymous and are merged on identify
# server uploads must carry the same phone, never a database id''',
    'lang': 'text'},
   {'text': 'Implement identify before the first event that matters, on both paths.',
    'code': '''clevertap.onUserLogin.push({ Site: { identity: account.phone } });
clevertap.event.push("account_created", { method: "otp" });
# server
upload({"identity": account.phone, "type": "event", "evtName": "payment_made", "evtData": {...}})''',
    'lang': 'js'},
   {'text': 'Audit weekly: journey entries against accounts, and server events against orders, so a broken identity shows up as a ratio.',
    'code': '''SELECT week,
       accounts_created, journey_entries,
       ROUND(1.0 * journey_entries / accounts_created, 3) AS entry_ratio
FROM identity_audit ORDER BY week DESC LIMIT 12;''',
    'lang': 'sql'},
  ],
  'done': [
   'A one page identity contract that a new engineer can follow',
   'Identify before the first event on both the SDK and the server path',
   'A weekly audit with an entry ratio and a payment event ratio, both expected near 1.0',
  ],
  'learn': 'Identity is the schema of an engagement platform. Get it wrong and every segment, journey and report inherits the error, and nothing in the interface will tell you.'},
 {'title': 'A send discipline layer',
  'brief': 'Build one function in front of every marketing send that enforces a total weekly cap, per channel caps, quiet hours in the user time zone, a global suppression list and a journey concurrency rule. Log every suppression with its reason, and report opt-out rate per messages received.',
  'time': '4 hours',
  'stack': 'Node 22, Postgres, a small dashboard',
  'steps': [
   {'text': 'Model the send log so the caps are queryable rather than remembered.',
    'code': '''CREATE TABLE sends (
  id BIGSERIAL PRIMARY KEY, user_id TEXT NOT NULL, channel TEXT NOT NULL,
  campaign TEXT, journey TEXT, sent_at TIMESTAMPTZ NOT NULL, suppressed BOOLEAN NOT NULL,
  reason TEXT
);
CREATE INDEX ON sends (user_id, sent_at DESC);''',
    'lang': 'sql'},
   {'text': 'Enforce in one function, and make every sender call it rather than checking its own caps.',
    'code': '''function maySend(user, channel, now, source) {
  const week = sendsSince(user.id, now, "7 days");
  if (user.suppressed) return deny("suppressed");
  if (user.localHour(now) < 9 || user.localHour(now) > 21) return deny("quiet_hours");
  if (week.length >= 4) return deny("weekly_cap");
  if (week.filter(s => s.channel === channel).length >= CAP[channel]) return deny("channel_cap");
  return allow();
}''',
    'lang': 'js'},
   {'text': 'Report opt-out rate against messages received, which is the number that shows whether the discipline is working.',
    'code': '''SELECT messages_received, COUNT(*) AS users,
       ROUND(100.0 * COUNT(*) FILTER (WHERE opted_out) / COUNT(*), 2) AS opt_out_pct
FROM user_month WHERE month = :month GROUP BY 1 ORDER BY 1;''',
    'lang': 'sql'},
  ],
  'done': [
   'One gate function that every sender calls, with a log row for every send and every suppression',
   'A report of opt-out rate per messages received per month, and a cap that no campaign can bypass',
   'A pre-send check that blocks a campaign whose audience overlaps the live suppression list',
  ],
  'learn': 'A frequency cap is a product decision that has to be enforced in code, because the default in every platform is to send, and sending cannot be undone.'},
 {'title': 'A journey audit with a holdout',
  'brief': 'Audit one live journey end to end: entry count against the source of truth, exit coverage at every step, share of recipients who had already converted, and a ten percent holdout so the incremental effect is measurable.',
  'time': '5 hours',
  'stack': 'SQL, the platform export, a holdout assignment, a one page report',
  'steps': [
   {'text': 'Build the entry audit against the event that should have triggered it.',
    'code': '''SELECT day, triggers, entries, ROUND(1.0 * entries / triggers, 3) AS entry_ratio
FROM journey_audit WHERE journey = 'cart_abandon_v3' ORDER BY day DESC LIMIT 30;''',
    'lang': 'sql'},
   {'text': 'Measure wasted messages: recipients who converted between entry and the send.',
    'code': '''SELECT step, COUNT(*) AS sent,
       COUNT(*) FILTER (WHERE EXISTS (SELECT 1 FROM orders o
         WHERE o.user_id = j.user_id AND o.placed_at BETWEEN j.entry_ts AND j.step_ts)) AS converted_before_send
FROM journey_steps j WHERE journey = 'cart_abandon_v3' GROUP BY step ORDER BY step;''',
     'lang': 'sql'},
   {'text': 'Compare against a holdout, and make the decision from that comparison rather than from attribution.',
    'code': '''lift = purchase_rate(entered) - purchase_rate(holdout)
decision = "keep" if lift > 0.01 else "shorten or kill"''',
     'lang': 'python'},
  ],
  'done': [
   'A one page audit with entry ratio, wasted message share and holdout lift',
   'A decision recorded with the numbers behind it: keep, shorten or kill',
   'The missing exit added and the wasted message share re-measured the following week',
  ],
  'learn': 'A journey always looks good in attribution because it targets intent. The holdout is the only number that says whether the messages added anything.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "fundamentals", "debugging", "system design",
 "practical", "debugging", "system design", "practical", "practical"]

# the five standard interview concepts the page does not cover
PAGE['concepts'] += [
 {'name': 'A/B testing and experiments',
  'body': "An experiment on an engagement platform splits the audience, sends one variant to each arm, and measures a metric that is defined before the test starts. The mechanics are easy and the measurement is where it goes wrong. Decide the primary metric first, a click, a purchase, a retention event, and decide the sample size from the baseline rate and the smallest lift worth caring about, because a test stopped when the dashboard looks good is a test that reports noise. Assign at the profile level rather than the message level, so one person stays in one arm, and keep the control arm genuinely untouched, since a holdout that still receives the old campaign is a comparison of two campaigns rather than a test of one. Two platform-specific traps: a segment that changes size during the test changes the arms, and a journey that also triggers for the control group contaminates it. Read the result on the metric and on the guardrail, an unsubscribes or a revenue-per-recipient figure, because a campaign that lifts clicks and burns the list is a loss.",
  'code': r'''# the experiment definition, and the checks that stop a bad read
from dataclasses import dataclass
import hashlib, math

@dataclass
class Experiment:
    name: str
    primary_metric: str
    baseline: float          # current rate, e.g. 0.042
    mde: float               # smallest lift worth shipping, e.g. 0.10 for 10 percent relative
    alpha: float = 0.05
    power: float = 0.8

    def sample_per_arm(self) -> int:
        p1 = self.baseline
        p2 = self.baseline * (1 + self.mde)
        z_a = 1.96 if self.alpha == 0.05 else 1.64
        z_b = 0.84 if self.power == 0.8 else 1.28
        pooled = (p1 + p2) / 2
        n = ((z_a * math.sqrt(2 * pooled * (1 - pooled))
              + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / ((p2 - p1) ** 2)
        return math.ceil(n)

    def arm(self, profile_id: str) -> str:
        """Stable per profile, so a person stays in one arm across messages."""
        h = int(hashlib.sha256(f"{self.name}:{profile_id}".encode()).hexdigest(), 16)
        return "test" if h % 2 == 0 else "control"

exp = Experiment("winback_2027_01", "purchase_7d", baseline=0.042, mde=0.10)
print("profiles per arm:", exp.sample_per_arm(), "arm:", exp.arm("profile-88"))''',
  'lang': 'python'},
 {'name': 'Personalisation and liquid tags',
  'body': "Personalisation in a campaign is a template with variables, and the variables come from the profile, from an event, or from a catalogue the platform can reach. CleverTap uses liquid-style tags: a name, a fallback, and a conditional block around it. Three rules keep a personalised campaign from becoming an incident. Every variable has a fallback, because a profile without a first name is normal and Dear null is not. Every conditional is tested with the field missing, since a campaign built on a segment where the field exists will eventually be sent to one where it does not. And the personalisation is limited to what the person would recognise as theirs, a name, a plan, a last order, rather than a computed guess about their intent, which reads as surveillance. The other half is rendering: test the template against a real profile in the platform's preview and against an empty one, because the preview uses a profile that has everything and the audience does not.",
  'code': r'''# the template as data, rendered and tested against the profiles that break it
from string import Template

TEMPLATE = """Hi ${first_name},
${plan_line}
${cart_line}
${fallback_footer}"""

def render(profile: dict) -> str:
    first = (profile.get("name") or "").strip().split(" ")[0] or "there"
    plan_line = (f"Your {profile['plan']} plan renews on {profile['renews_on']}."
                 if profile.get("plan") and profile.get("renews_on")
                 else "Your plan is active.")
    items = profile.get("cart_items") or []
    cart_line = (f"You left {len(items)} item{'s' if len(items) != 1 else ''} in your cart."
                 if items else "")
    return Template(TEMPLATE).substitute(
        first_name=first, plan_line=plan_line, cart_line=cart_line,
        fallback_footer="Unsubscribe any time.").replace("\n\n", "\n").strip()

print(render({"name": "Krishna Kushwaha", "plan": "pro", "renews_on": "2027-01-12",
              "cart_items": ["sku_1", "sku_2"]}))
print("---")
print(render({}))          # the profile with nothing: no null, no empty line, no crash''',
  'lang': 'python'},
 {'name': 'Analytics: funnels, cohorts and retention',
  'body': "Three views answer three different questions and they are not interchangeable. A funnel asks where people drop out of a sequence, and it needs an ordered set of events with a window, because an unordered count of steps is a chart that always looks healthy. A cohort asks how a group that started in the same week behaves afterwards, which is the only way to compare a change in the product against a change in the mix of users. Retention asks whether they come back, and the shape of the curve matters more than the number at day thirty: a curve that flattens means a durable product, a curve that keeps falling means the activation was wrong. Two traps. A funnel with no time window counts a user who completed the steps over three months as a conversion in a weekly report. And a retention number computed on all users hides the fact that new users and old users behave completely differently, which is why the cohort split is the first thing to look at.",
  'code': r'''-- an ordered funnel with a window, which is the only kind that means anything
WITH steps AS (
  SELECT profile_id,
         MIN(ts) FILTER (WHERE event = 'app_open')            AS s1,
         MIN(ts) FILTER (WHERE event = 'product_view')        AS s2,
         MIN(ts) FILTER (WHERE event = 'add_to_cart')         AS s3,
         MIN(ts) FILTER (WHERE event = 'purchase')            AS s4
  FROM events
  WHERE ts >= now() - interval '30 days'
  GROUP BY profile_id
)
SELECT COUNT(*) FILTER (WHERE s1 IS NOT NULL)                                    AS opened,
       COUNT(*) FILTER (WHERE s2 > s1 AND s2 < s1 + interval '7 days')           AS viewed,
       COUNT(*) FILTER (WHERE s3 > s2 AND s3 < s1 + interval '7 days')           AS carted,
       COUNT(*) FILTER (WHERE s4 > s3 AND s4 < s1 + interval '7 days')           AS purchased,
       ROUND(100.0 * COUNT(*) FILTER (WHERE s4 > s3 AND s4 < s1 + interval '7 days')
             / NULLIF(COUNT(*) FILTER (WHERE s1 IS NOT NULL), 0), 2)             AS conversion_pct
FROM steps;''',
  'lang': 'sql'},
 {'name': 'Deep links and attribution',
  'body': "A campaign link that opens a website when the app is installed is a campaign that loses the click, so the link has to be a deep link that routes into the app and survives the store when it is not installed. The link carries the destination and the attribution: campaign, channel, creative, and an identifier the platform can join to the profile. Attribution is the harder half. A deferred deep link has to match the install that follows a click to the campaign that caused it, which needs a fingerprint or a deterministic identifier, and the match is best effort rather than certain. Two practical rules. Use one link format across channels and put the campaign parameters in the query string the platform can read, so a change of channel does not need a new link. And measure attribution as a distribution rather than a single number, because last-click attribution will always credit the channel that happened to be last, which is usually the one with the biggest budget rather than the one that worked.",
  'code': r'''# one link builder: destination, campaign parameters, and a fallback to the store
from urllib.parse import urlencode

BASE = "https://links.example.com/open"

def campaign_link(destination: str, campaign: str, channel: str, creative: str,
                  profile_id: str | None = None) -> str:
    params = {
        "deep_link": f"app://{destination}",
        "utm_source": channel,
        "utm_medium": "campaign",
        "utm_campaign": campaign,
        "utm_content": creative,
        "fallback": f"https://example.com/{destination}",
        "install_fallback": "https://play.google.com/store/apps/details?id=com.acme",
    }
    if profile_id:
        params["uid"] = profile_id          # lets the platform join the click to the profile
    return f"{BASE}?{urlencode(params)}"

print(campaign_link("orders/ord_01J8X4", "winback_2027_01", "push", "cart_reminder", "profile-88"))

# and the attribution table that keeps the campaign honest
ATTRIBUTION = {
    "model": "last_click",
    "window_days": 7,
    "known_gap": "the channel with the largest budget wins the credit, so compare cohorts not totals",
}''',
  'lang': 'python'},
 {'name': 'Debugging events and test profiles',
  'body': "Most campaign bugs are data bugs: the event never arrived, arrived with the wrong name, or arrived without the property the segment filters on. The debugging sequence is fixed. Check the event in the platform's live view for one profile, which shows what actually arrived rather than what the SDK was asked to send. Check the property types, because a number sent as a string is a property no numeric filter will ever match. Check the identity, because an event sent before the user logged in is attached to an anonymous profile and never merges. And check the segment itself, by previewing it and reading the count, since a segment built on a property that no event carries is an empty audience that looks like a delivery problem. Test profiles are the other half: a small set of profiles marked as test, excluded from analytics and from real sends, used to trigger a campaign end to end before it goes to the audience. Without them, the first test of a campaign is the campaign.",
  'code': r'''# a test profile, excluded from analytics, and the checks that catch a data bug first
TEST_PROFILES = {"profile-test-1", "profile-test-2"}

def upload_event(client, profile_id: str, event: str, props: dict) -> dict:
    """Send an event the way the SDK does, with the identity and types the platform expects."""
    for key, value in props.items():
        if isinstance(value, bool) or value is None:
            raise ValueError(f"{key}: booleans and nulls are not usable properties")
        if isinstance(value, (int, float)):
            continue                                   # a real number, not "42"
        if not isinstance(value, str):
            raise TypeError(f"{key}: send str, int or float, got {type(value).__name__}")
    return client.upload(profile_id, {"evtName": event, "evtData": props,
                                      "ts": int(time.time())})

def debug_check(profile: dict, segment_props: set[str]) -> list[str]:
    problems = []
    if not profile.get("identity"):
        problems.append("anonymous profile: the event will not merge after login")
    missing = segment_props - set(profile.get("props", {}))
    if missing:
        problems.append(f"segment properties never sent: {sorted(missing)}")
    if profile.get("id") in TEST_PROFILES:
        problems.append("test profile: excluded from analytics by design")
    return problems

print(debug_check({"id": "profile-88", "identity": "c_88",
                   "props": {"plan": "pro"}}, {"plan", "last_purchase_days"}))''',
  'lang': 'python'},
]
