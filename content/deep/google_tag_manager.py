# -*- coding: utf-8 -*-
"""Deep page: Google Tag Manager."""

PAGE = {
    'title': 'Google Tag Manager',
    'standfirst': 'Google Tag Manager is a JavaScript runtime that other people inject code into, at the worst moment for a page, without a deploy. That is the whole trade: marketing can ship measurement and pixels in minutes, and in exchange your page now executes third party code that you cannot review in a pull request. This page is about running that trade well: a data layer contract instead of DOM scraping, consent that actually gates firing, preview mode as a debugging tool rather than a hope, and governance so a version that broke something can be found and rolled back.',
    'what': {
     'plain': 'A container is a script that loads a set of tags. A tag is code that sends data somewhere. A trigger is the condition that decides when a tag fires, and a variable is a value the tag or trigger reads, either from the page, from a cookie, or from the data layer. Publishing a container creates a numbered version that is served to every visitor, and versions can be compared and rolled back. Everything else in the product is a way of managing those four things across people who are not engineers.',
     'picture': 'A marketing manager adds a heatmap tag on a Friday. The tag injects a script that blocks rendering for 400 milliseconds on mobile, the checkout conversion rate drops two points over the weekend, and the incident is diagnosed on Tuesday after a release is rolled back that had nothing to do with it. The container version that caused it was published at 18:40 on Friday and nobody looked at it because it was not a deploy.',
     'aside': 'In an interview the interesting question is not how to add a tag. It is how you keep a container trustworthy when five people can publish to it: what the data layer contract is, how consent gates firing, how a change is reviewed, and how you would find the tag that slowed the site down.',
    },
    'why': {
     'problem': 'A container is a production deployment channel with no code review, no staging by default and no rollback discipline. Tags run in the browser on your users machines, they can read cookies and the DOM, and they load other scripts that you never see. A broken tag does not throw an error you will notice; it adds latency, sends wrong numbers, or fires before consent. And because it lives outside your deploy pipeline, it is the last place anyone looks when conversion falls.',
     'before': 'Before tag managers, every pixel was a snippet pasted into a template by an engineer, which was slow and at least reviewable. The tag manager removed the engineer from the loop, which is the point, and removed the review with it. The response that works is not to take the tool away but to give it the same shape as code: a versioned contract, a review step, a staging container, and a way to attribute a regression to a version.',
     'aside': 'There is an engineering consequence people miss: a container changes the page performance characteristics without changing the page. If you measure Core Web Vitals per release, you will attribute a container regression to a code release and spend a week on the wrong thing. Measure by container version too, or you will keep making that mistake.',
    },
    'concepts': [
     {
      'name': 'Tags, triggers and variables',
      'body': 'The three objects are simple and the discipline is in what you allow each one to do. A tag sends data: a GA4 event, a conversion pixel, a consent update, a script. A trigger decides when, and the good triggers are almost always custom events from the data layer rather than clicks on a CSS selector, because a selector changes when a designer renames a class and a data layer event does not. A variable reads a value: the page path, a cookie, a data layer key, or a computed value. The rules that keep a container maintainable are worth writing down on day one. Name everything with a prefix that says who owns it and what it does, so a list of forty tags is readable. Never trigger on a CSS selector or a text match if you can push an event instead. Keep variables pointed at the data layer rather than at the DOM, so the tag does not break when the markup changes. And limit what a tag is allowed to do: a tag that reads cookies and writes them, or one that loads an arbitrary script, should be the exception that needs a review, not the default.',
      'code': '''// the data layer push is the contract; the trigger reads it
dataLayer.push({ event: "add_to_cart", ecommerce: { currency: "INR", value: 1890,
  items: [{ item_id: "LN-SHIRT-M", item_name: "Linen shirt", price: 1890, quantity: 1 }] } });

// GTM: trigger = Custom Event, event name = add_to_cart
// GTM: variable = Data Layer Variable, key = ecommerce.value
// GTM: tag = GA4 Event, event name add_to_cart, parameters from those variables

// naming that survives a handover
// tag:    GA4 - add_to_cart - web
// trigger: CE - add_to_cart
// variable: DLV - ecommerce.value''',
      'lang': 'js',
     },
     {
      'name': 'The data layer contract',
      'body': 'The data layer is a plain array on the page that your application writes to and the container reads from. It is the boundary between the people who build the site and the people who configure tags, and like any boundary it works only if it is specified. The contract is a document with three parts: the event names, the parameters each event carries, and the moment in the code when each event is pushed. Without it, tags get configured against whatever happened to be in the DOM that week, and the container becomes a set of selectors that break quietly. Push after the state is committed, not before: an add_to_cart pushed on button click fires even when the API call fails, and then your cart abandonment analysis is built on clicks rather than carts. Push once per action, because a push inside a React render runs on every re-render and a tag that fires five times looks like five times the engagement. And keep the payload flat enough to read, with a version on the contract itself so a tag can be checked against the version it was built for.',
      'code': '''// the contract, in the repository next to the code that implements it
// v3, 2026-11
// add_to_cart  { currency, value, items[] }          after the cart API returns 200
// begin_checkout { currency, value, coupon, items[] } after the checkout route mounts
// purchase     { transaction_id, currency, value, tax, shipping, items[] } on confirmation
// signup       { method }                            after the account is created

export function pushAddToCart(cart) {
  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push({
    event: "add_to_cart",
    contract_version: 3,
    ecommerce: { currency: cart.currency, value: cart.total / 100, items: cart.items },
  });
}''',
      'lang': 'js',
     },
     {
      'name': 'Consent mode and tag firing',
      'body': 'Consent is a state machine, and the tag manager is where it has to be enforced, because the tag manager is what actually fires the pixels. The default state is set before any tag loads, usually denied for everything except what is strictly necessary, and then updated when the person makes a choice. The mistake that gets companies fined is setting the default to granted and updating to denied afterwards, which means the tags fired during the window when nothing had been chosen. The second mistake is enforcing consent in the banner and not in the container, so a tag with no consent requirement still fires. In practice each tag needs a consent type, the container needs a trigger that respects the state, and the data layer needs a consent update event that the container listens for. Keep a record of what was granted per event where you can, because a consent record is the only evidence you have months later, and it has to be stored with the event rather than reconstructed.',
      'code': '''// 1. default, before the container loads
window.dataLayer = window.dataLayer || [];
function gtag(){ dataLayer.push(arguments); }
gtag("consent", "default", {
  ad_storage: "denied", ad_user_data: "denied",
  ad_personalization: "denied", analytics_storage: "denied",
});

// 2. the choice, when the person makes it
gtag("consent", "update", {
  analytics_storage: choice.analytics ? "granted" : "denied",
  ad_storage: choice.marketing ? "granted" : "denied",
});

// 3. the record, stored with the event so it can be proved later
dataLayer.push({ event: "consent_update", consent_state: choice, consent_ts: Date.now() });''',
      'lang': 'js',
     },
     {
      'name': 'Triggers in practice',
      'body': 'Most containers have forty tags and twelve of them fire on the wrong thing. The triggers worth knowing are the ones that express intent rather than mechanics. A custom event trigger reads a data layer push and is the only kind that survives a redesign. A page view trigger filtered by path is fine for a landing page pixel and wrong for anything that must fire once per action. A click trigger on a CSS selector is the most common source of silent breakage, because the class it matches is one design refresh away from changing, and nobody notices until a monthly report is down. A visibility or scroll trigger is useful for engagement measurement and is the easiest way to inflate it. A timer trigger is almost always a mistake. The discipline is to prefer the trigger that describes a business event over the one that describes a browser event, and to keep the trigger list short enough that a person can read it. When you do need a click trigger, make it a specific one with a condition on an attribute you control, not a class name that the design system owns.',
      'code': '''// prefer this: an intent the application owns
dataLayer.push({ event: "checkout_started", step: 1 });

// over this: a class name the design system will rename
// trigger: Click, All Elements, Click Classes contains "btn-checkout-primary"

// if a click trigger is unavoidable, match on an attribute you control
<a href="/checkout" data-track="checkout_start" data-track-step="1">Checkout</a>
// trigger: Click, Click Element matches CSS selector [data-track="checkout_start"]''',
      'lang': 'html',
     },
     {
      'name': 'Custom HTML tags and the risk',
      'body': 'A custom HTML tag is a hole in the page where someone can put arbitrary JavaScript, and it is the most powerful and most dangerous object in the container. It runs in the browser with the page privileges, it can read cookies, localStorage and the DOM, it can load another script from any domain, and it can do all of that after the page has rendered. The legitimate uses are narrow: a vendor whose snippet cannot be expressed as a template, a one off measurement that will not exist next quarter. The illegitimate uses are common: a copy of the GA4 snippet, a copy of a pixel, a scroll listener that duplicates an existing trigger, and a script that another agency added to track something nobody can name now. The controls that make it survivable are a rule that custom HTML needs a named owner and a review, a search in the container for every custom HTML tag and the domain it loads from, and a monitoring script that watches for new external script sources on the page. If your payment pages carry the container, the standard should be no custom HTML at all on those routes, because the blast radius is a card form.',
      'code': '''<script>
  // a custom HTML tag, with the two things it must always carry
  // owner: growth@example.com   expires: 2027-03-31   review: PR 412
  (function () {
    var s = document.createElement("script");
    s.src = "https://cdn.vendor.example/sdk.js";   // the only allowed external host
    s.async = true;
    document.head.appendChild(s);
  })();
</script>

<!-- and the monitor that catches a new host appearing on the page -->
new PerformanceObserver((l) => {
  for (const e of l.getEntries())
    if (e.initiatorType === "script" && !ALLOWED_HOSTS.has(new URL(e.name).host))
      navigator.sendBeacon("/csp-report", JSON.stringify({ host: new URL(e.name).host }));
}).observe({ type: "resource", buffered: true });''',
      'lang': 'html',
     },
     {
      'name': 'Debugging in preview mode',
      'body': 'Preview mode connects a browser to a container draft and shows every tag that fired, did not fire, or fired with which variables, which is the only reliable way to answer why a number is missing. The workflow that works: open preview on the exact URL, reproduce the action once, and read the event list rather than guessing. If the event did not appear in the data layer, the problem is in the application and no tag change will fix it. If it appeared and the tag did not fire, read the trigger condition against the variable values in the same panel. If the tag fired and the network request is missing, the tag is configured but blocked, and the browser console will usually say why. The failures that preview catches fastest are the ones that cost the most: a trigger on the wrong event name, a data layer variable pointed at a key that does not exist, a tag that fires twice because the event is pushed twice, and a consent state that denies everything so nothing fires at all. What preview does not catch is anything that only happens on a device, a logged in state or a slow connection, so the last step is always a real check on a real phone.',
      'code': '''# the three checks, in order, before changing anything
# 1. is the event in the data layer?  (console)
window.dataLayer.filter(e => e.event).map(e => e.event)
# 2. did the tag fire?  (preview panel: Tags -> Fired / Not Fired, and the reason)
# 3. did the request leave?  (devtools Network, filter by the vendor host)
# and the check preview cannot do: a real device, a real account, a throttled connection''',
      'lang': 'text',
     },
     {
      'name': 'Tag weight and page performance',
      'body': 'Every tag is a script, every script costs main thread time, and the container is usually the largest single source of third party JavaScript on a commerce page. The cost is not only download: a tag that runs a listener on scroll, or one that hydrates a widget, competes with the page for the same thread, and the visible symptom is a slow interaction rather than a slow load. The measurement that matters is field data by container version, because a container change is a page change that your release notes do not mention. In the container, the levers are: load the container after the page is interactive rather than in the head, fire non essential tags on a trigger that waits for an interaction or an idle callback, avoid tags that load further scripts synchronously, and delete tags that nobody has read in a year. Set a budget: a number of milliseconds of main thread time per page type, measured in the field, and a rule that a new tag has to fit inside it. Then attribute: tag a release with the container version so a regression can be traced to the version that caused it instead of to the deploy that happened the same afternoon.',
      'code': '''// load the container after the page can respond, not before
if ("requestIdleCallback" in window) requestIdleCallback(loadGtm, { timeout: 3000 });
else window.addEventListener("load", loadGtm, { once: true });

function loadGtm() {
  window.dataLayer = window.dataLayer || [];
  window.dataLayer.push({ "gtm.start": Date.now(), event: "gtm.js" });
  const s = document.createElement("script");
  s.async = true;
  s.src = `https://www.googletagmanager.com/gtm.js?id=${CONTAINER_ID}`;
  document.head.appendChild(s);
}

// and the report that attributes a regression to a version
-- SELECT container_version, COUNT(*) AS sessions,
--        percentile_cont(0.75) WITHIN GROUP (ORDER BY inp_ms) AS inp_p75
-- FROM vitals JOIN page_meta USING (page_key) GROUP BY 1 ORDER BY 1 DESC;''',
      'lang': 'js',
     },
     {
      'name': 'Access, versions and publishing',
      'body': 'The container has an access model and most teams use three of its five roles. Read lets someone see the configuration. Edit lets them change a draft. Publish lets them put a version in front of every visitor, which is the same authority as a deploy to production. Approve is the fourth, and it is the one that turns publishing into a reviewed act: a change needs a second person before it goes live. User management is the fifth, and it is the one that drifts, because agencies come and go and nobody removes their access. Workspaces let two people edit without overwriting each other, and the preview link is how a reviewer sees the change before it ships. The discipline that makes all of it work is a version note that says what changed and why, a staging container that receives the same changes before production, and a rollback that someone has actually rehearsed. When a page breaks and nobody can explain it, the container version list is a deploy log you probably were not reading.',
      'code': '''# the access policy, written down
# read:     analysts, agency read only
# edit:     growth engineers
# approve:  growth lead (and never the same person who edited)
# publish:  growth lead, release manager
# users:    reviewed quarterly, agency accounts expire with the contract

# and the version note that makes a rollback possible
# v241  2026-12-27  growth  GA4 purchase dedupe key added; removes 2 duplicate pixels
# v240  2026-12-19  agency  heatmap tag removed (perf regression on mobile checkout)
# v239  2026-12-11  growth  consent update trigger fixed for Safari''',
      'lang': 'text',
     },
     {
      'name': 'Custom JavaScript variables: a function, a sandbox and a cost',
      'body': "A Custom JavaScript variable is a function body that returns a value, and it is the escape hatch for a value GTM cannot compute from its built-in variable types: parse a path segment, join two data layer fields, normalise a currency code, compute a hash of an order id. Three rules define what it can do. It must be a function that returns, written as `function () { ... }` with no arguments; returning nothing means the variable is undefined and the trigger that depends on it silently does not fire. It runs in the page's JavaScript context, so it can read the DOM and `window`, which also means it can break when the site changes, and it has no access to libraries your page has not loaded. And it is evaluated every time something references it, which on a page with several tags can be many times per event, so a variable that walks a large DOM or loops a thousand rows is a performance cost paid on every tag. For anything a data layer push can provide, prefer the push: the value is then visible in preview mode and does not depend on the DOM.",
      'code': r'''// a Custom JavaScript variable: a function that returns a value
function () {
  // read from the data layer rather than the DOM where you can
  var dl = window.dataLayer || [];
  var last = dl[dl.length - 1] || {};

  // a path segment, e.g. /orders/8812/confirm -> "8812"
  var match = (location.pathname || "").match(/^\/orders\/(\d+)\//);

  // normalise a currency code a form might send in lower case
  var currency = String(last.currency || "INR").toUpperCase();

  return {
    order_id: match ? match[1] : undefined,
    currency: currency,
    is_confirmation: Boolean(match)
  };
}

// three things that go wrong:
//   1. returning nothing: the variable is undefined and the trigger on it
//      never fires, with no error in preview mode
//   2. reading the DOM: the selector breaks on the next deploy and the tag
//      silently stops, so prefer a data layer push
//   3. doing work per evaluation: this runs once per referencing tag per
//      event, so keep it to a few property reads, not a loop over the page''',
      'lang': 'js',
     },
     {
      'name': 'Tag firing priority and sequencing: order you can rely on',
      'body': 'When several tags fire on the same event, GTM does not promise an order unless you ask for one, and the two mechanisms that give you order are different. Tag priority is a number on each tag: higher numbers fire first, which is the right tool when one tag must set a cookie or a global that another reads, and it is only a hint across tags that fire on the same trigger. Tag sequencing is stronger and explicit: a tag can be marked to fire after another tag has fired, or after a setup tag and before a cleanup tag, and the dependent tag fires when the sequence completes rather than on the event. Sequencing is what you use for the case that actually matters: a conversion tag that reads a value another tag computes, or a consent update that must precede the vendor call. The cost is latency and fragility, because a broken setup tag holds back everything after it, so keep the chain to one step and never sequence a tag you do not control.',
      'code': '''// the two mechanisms, as they appear in a container export
{
  "tag": [
    {
      "name": "Consent - update from CMP",
      "tagId": "12",
      "firingTriggerId": ["5"],
      "priority": 100,                 // fires before anything at a lower number
      "type": "html",
      "parameter": [
        { "key": "html", "value": "window.__consentReady = true;" }
      ]
    },
    {
      "name": "GA4 - purchase",
      "tagId": "34",
      "firingTriggerId": ["2147"],
      "priority": 50,
      // sequencing is explicit and stronger than priority: this tag fires when
      // tag 12 has fired, not when the event arrives
      "setupTag": [{ "tagName": "Consent - update from CMP" }],
      "cleanupTag": [],
      "type": "gaawe",
      "parameter": [
        { "key": "eventName", "value": "purchase" },
        { "key": "value", "value": "{{DLV - order value}}" }
      ]
    }
  ]
}

// the rules worth remembering:
//   priority   a hint for tags on the same trigger; higher runs first
//   setupTag   the dependent tag waits for the setup tag to fire
//   cleanupTag runs after the main tag, for teardown
//   a setup tag that fails (an exception, a blocked trigger) holds back the
//   tag after it, so keep the chain to one step and own every link''',
      'lang': 'js',
     },
     {
      'name': 'Server-side GTM: the container you host',
      'body': 'Server-side tagging moves the vendor calls out of the browser: the page still loads a small client container, which sends events to a server container you run (Google hosts it, or you run the image yourself), and the server container parses the request, enriches it, applies consent and forwards it to Google Analytics, Ads or any other vendor. What that buys: a first-party cookie set from your own domain, so the measurement survives third-party cookie blocking and a shorter client-side lifetime; the ability to strip or hash fields before they reach a vendor, which is data minimisation you can point at; and one place to enforce consent rather than a dozen tags each deciding for itself. What it costs: infrastructure to run and monitor, a custom domain with a TLS certificate, an extra hop of latency, and the client container is still there, so this is not a way to avoid GTM in the browser. The common mistake is treating it as a privacy fix on its own: a server container that forwards every field it receives forwards the same PII, just from a different machine.',
      'code': '''// a server-side tag template: the request arrived from the client container,
// and this decides what leaves the server
const getAllEventData = require("getAllEventData");
const sendHttpRequest = require("sendHttpRequest");
const logToConsole = require("logToConsole");
const JSON = require("JSON");

const event = getAllEventData();
logToConsole("server-side event", event.event_name, event.page_location);

// minimise before forwarding: an allow-list, so a new client field cannot leak
// by accident. user_id_hash is already hashed before it reaches this container.
const outbound = {
  client_id: event.client_id,
  event_name: event.event_name,
  page_location: event.page_location,
  currency: event.currency,
  value: event.value,
  user_id_hash: event.user_id_hash,
};

// the drop list, kept explicit so it can be reviewed: email, phone, full IP,
// raw user agent, and any free-text field a form might have put in the event
const FORBIDDEN = ["email", "phone", "ip_override", "user_agent", "search_term"];
for (const field of FORBIDDEN) {
  delete outbound[field];
}

return sendHttpRequest(
  {
    url: "https://region1.google-analytics.com/g/collect",
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(outbound),
  },
  (statusCode) => {
    logToConsole("vendor status", statusCode);
    return { statusCode: statusCode };
  }
);

// the point is the allow-list, not the proxy: a server container that forwards
// every field it receives forwards the same PII from a different machine.''',
      'lang': 'js',
     },
     {
      'name': 'QA and validation: what to check before you publish',
      'body': "A container change is a deploy to production measurement, and it fails silently: a wrong trigger does not throw, it just records nothing. So the checks are the work. Preview mode is the first: connect to the site, walk the real path, and confirm each tag fired on the event you expected with the values you expected, which catches the trigger that fires twice and the variable that returns undefined. Tag Assistant and the vendor's own debug view are the second, because a tag can fire in GTM and still be rejected by the vendor. The third is a data layer contract: a schema for each event, checked in the site's tests or a validator tag, so a missing `value` on a purchase is caught by CI rather than by a week of flat revenue. Then the boring ones: a version with a description, a workspace so two people do not overwrite each other, and a rollback plan, because the previous version is one click away and is the fastest fix at 2 a.m.",
      'code': '''// a data layer contract, checked in the site's test suite rather than by eye
const REQUIRED = {
  purchase: ["transaction_id", "value", "currency", "items"],
  add_to_cart: ["currency", "value", "items"],
  sign_up: ["method"],
};

function validate(event, name) {
  const errors = [];
  for (const field of REQUIRED[name] || []) {
    const value = event[field];
    if (value === undefined || value === null || value === "") {
      errors.push(`missing ${field}`);
    }
  }
  if (event.currency && !/^[A-Z]{3}$/.test(event.currency)) {
    errors.push(`currency is not an ISO code: ${event.currency}`);
  }
  if (event.value !== undefined && !(Number(event.value) >= 0)) {
    errors.push(`value is not a non-negative number: ${event.value}`);
  }
  if (name === "purchase" && Array.isArray(event.items)) {
    const sum = event.items.reduce((s, i) => s + Number(i.price) * Number(i.quantity), 0);
    if (Math.abs(sum - Number(event.value)) > 0.01) {
      errors.push(`items sum to ${sum}, value says ${event.value}`);
    }
  }
  return errors;
}

// in a test: every event shape the site can push must pass
const purchase = {
  event: "purchase",
  transaction_id: "T-8812",
  value: 1299,
  currency: "INR",
  items: [{ item_id: "sku_1", price: 1299, quantity: 1 }],
};
if (validate(purchase, "purchase").length) throw new Error("purchase shape is wrong");

// then in the container: preview mode on the real path, the vendor's debug view
// to confirm the tag was accepted, a described version, and a rollback target.''',
      'lang': 'js',
     },
    ],
    'worked': [
     {
      'title': 'The Friday tag that cost two points of conversion',
      'problem': 'A heatmap tag is added to the container at 18:40 on a Friday by a marketing manager. Over the weekend mobile checkout conversion falls from 3.9 to 1.7 percent. On Monday the team rolls back a frontend release that shipped on Thursday, and the number does not recover. Find the real cause and make the next one findable in an hour.',
      'steps': [
       {
        'text': 'Attribute by container version rather than by release, because the container changed and the code did not.',
        'code': '''SELECT container_version, COUNT(*) AS sessions,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY inp_ms) AS inp_p75,
       ROUND(100.0 * SUM(converted) / COUNT(*), 2) AS cvr_pct
FROM sessions JOIN page_meta USING (page_key)
WHERE page_key = 'checkout' AND day >= :from_date
GROUP BY 1 ORDER BY 1 DESC;
-- v241: inp_p75 640ms, cvr 1.7  |  v240: inp_p75 210ms, cvr 3.9''',
        'lang': 'sql',
       },
       {
        'text': 'Find the tag in the version diff and see what it loads.',
        'code': '''# container versions -> compare v240 with v241
# new tag: "Heatmap - all pages - web", Custom HTML
#   loads https://cdn.heatmap.example/rec.js  (async, but 180KB and a scroll listener)
#   fires on: All Pages, including /checkout''',
        'lang': 'text',
       },
       {
        'text': 'Remove it from the checkout route, move the container load after interactive, and set a main thread budget per page type.',
        'code': r'''// trigger condition on the tag, if it must stay
// fire only when: Page Path does not contain /checkout AND Page Path does not contain /cart
// and load the container late on those routes
if (!/^\/(checkout|cart)/.test(location.pathname)) requestIdleCallback(loadGtm, { timeout: 3000 });''',
        'lang': 'js',
       },
      ],
      'final': 'Conversion returned to 3.8 percent within a day of removing the tag from the checkout route, and the real lesson was process: publishing now requires approve by a second person, every version carries a note, and the vitals report is split by container version so the next Friday change is visible by Saturday morning.',
     },
     {
      'title': 'The purchase that fired five times',
      'problem': 'A React store pushes add_to_cart and purchase into the data layer inside a component effect. Revenue in GA4 is 3.2 times the order table, the container shows the purchase tag firing multiple times per order, and the marketing team has already raised the budget based on the numbers. Diagnose and fix without touching the tag configuration first.',
      'steps': [
       {
        'text': 'Count the pushes per order, not the tag firings, because the tag is doing what it was told.',
        'code': '''// in the console on a confirmation page
window.dataLayer.filter(e => e.event === "purchase").length;   // 5
// and the same order id in every payload, which is the only reason it is recoverable''',
        'lang': 'js',
       },
       {
        'text': 'Move the push out of the render path into the moment the state is committed, and guard it with the order id.',
        'code': '''useEffect(() => {
  if (!order || order.id !== justPaidOrderId) return;      // only the paid order
  if (window.__purchasePushed === order.id) return;        // once per order, per page load
  window.__purchasePushed = order.id;
  dataLayer.push({ event: "purchase", ecommerce: { transaction_id: order.id, value: order.total / 100, currency: order.currency, items: order.items } });
}, [order, justPaidOrderId]);''',
        'lang': 'js',
       },
       {
        'text': 'Add the reconciliation so the next regression is caught by a query rather than by a budget review.',
        'code': '''SELECT day, COUNT(DISTINCT transaction_id) AS ga_orders, db_orders,
       ROUND(1.0 * COUNT(DISTINCT transaction_id) / db_orders, 3) AS ratio
FROM analytics.purchases JOIN order_counts USING (day)
WHERE day >= CURRENT_DATE() - 30 ORDER BY day DESC;''',
        'lang': 'sql',
       },
      ],
      'final': 'With the push moved to the committed state and keyed by order id, the ratio returned to 1.00 within a day and the duplicate revenue disappeared. The tag configuration was never wrong. The page was pushing five events for one order, which is why the rule is that a data layer push belongs to the state transition and not to the render.',
     },
     {
      'title': 'Consent that denied everything and nothing',
      'problem': 'A publisher updates its consent banner. Analytics sessions fall 68 percent overnight, ads still report conversions, and the legal team asks which is true. The banner sets a default of granted, updates to denied when the person declines, and one vendor tag has no consent requirement at all.',
      'steps': [
       {
        'text': 'Check the order of the calls, because a default of granted followed by an update means everything fired in the window before the choice.',
        'code': '''// what the page did
gtag("consent", "default", { analytics_storage: "granted", ad_storage: "granted" });  // wrong order
gtag("consent", "update", { analytics_storage: "denied", ad_storage: "denied" });     // too late

// what it should do
gtag("consent", "default", { analytics_storage: "denied", ad_storage: "denied" });
// then update only after the person chooses''',
        'lang': 'js',
       },
       {
        'text': 'Find every tag with no consent type, because the container is where consent is actually enforced.',
        'code': '''# container audit
# Tags -> filter by consent type: "Not set" -> 11 tags, including one ad pixel
# each needs a consent requirement matching what it stores''',
        'lang': 'text',
       },
       {
        'text': 'Measure the difference between observed and modelled, and report them separately rather than blending them.',
        'code': '''SELECT day,
       SUM(IF(modelled, 0, sessions)) AS observed_sessions,
       SUM(IF(modelled, sessions, 0)) AS modelled_sessions
FROM analytics.sessions WHERE day >= :from_date GROUP BY 1 ORDER BY 1;''',
        'lang': 'sql',
       },
      ],
      'final': 'Setting the default to denied before the container loaded, giving every tag a consent requirement, and reporting modelled sessions separately from observed ones brought the numbers back into a defensible state. Sessions were 22 percent below the pre-change figure, which was the honest cost of the consent that should always have been enforced.',
     },
     {
      'title': 'The container nobody could roll back',
      'problem': 'A checkout page breaks on a Saturday: the pay button does nothing on iOS Safari. The frontend release is rolled back and the problem persists. The container has 214 versions, no notes on any of them since March, four custom HTML tags with no owner, and three agencies with publish access, one of which stopped working for the company a year ago.',
      'steps': [
       {
        'text': 'Bisect the versions by serving an older one to a slice of traffic, because that is the only way to find the change without notes.',
        'code': '''// serve a pinned container version to 5 percent of traffic behind a flag
const version = flags.containerPin || "240";
s.src = `https://www.googletagmanager.com/gtm.js?id=${CONTAINER_ID}&gtm_auth=${AUTH}&gtm_preview=env-${version}`;''',
        'lang': 'js',
       },
       {
        'text': 'Find the offending tag: a custom HTML script that assumes a global which the new checkout does not define.',
        'code': '''// the tag threw before the pay button handler was attached
// "TypeError: undefined is not an object (evaluating 'window.checkout.total')"
// fixed by the tag checking for the object, but the real fix is the tag going away''',
        'lang': 'text',
       },
       {
        'text': 'Put the controls in place: version notes, approve before publish, quarterly access review, and a staging container that gets the same changes first.',
        'code': '''# policy, enforced by habit and by the monthly audit
# every version has a note: what changed, why, who
# publish requires approve by someone other than the editor
# access reviewed quarterly; agency accounts expire with the contract
# staging container id differs from production; changes ship there first''',
        'lang': 'text',
       },
      ],
      'final': 'The tag was removed, the version was pinned back to 238 for the weekend, and the container gained a note on every version, an approve step, and an access review that removed two agency accounts. The bisect that took four hours would have taken ten minutes with version notes, which is the entire argument for writing them.',
     },
    ],
    'mistakes': [
     {
      'title': 'Triggering on CSS selectors and text',
      'wrong': 'A conversion tag fires when the click class contains btn-primary. The design system renames it in a refactor, the tag stops firing, and nobody notices until the monthly report is 40 percent down.',
      'right': 'Push a named event from the application at the moment the action succeeds, and trigger on that event. When a click trigger is unavoidable, match on a data attribute your team owns.',
      'why': 'A selector describes the markup, not the intent, and markup is the part of a site that changes most often. You catch it by listing every click and text trigger in the container and checking whether each one has an event equivalent it could use instead.',
     },
     {
      'title': 'Pushing to the data layer before the action succeeds',
      'wrong': 'The add_to_cart push sits in the button handler, so it fires when the API call fails or the customer changes their mind. Cart abandonment analysis is then built on clicks rather than carts, and it shows a problem that does not exist.',
      'right': 'Push after the state is committed: after the API returns, after the route mounts for a confirmed order, after the account is created. The data layer records what happened, not what was attempted.',
      'why': 'A push is an assertion of fact, and a failed request makes the assertion false. You catch it by comparing pushed events against the server side count of the same action, which diverge as soon as error rates rise.',
     },
     {
      'title': 'Setting consent to granted and updating it afterwards',
      'wrong': 'The banner loads with everything granted and calls update to denied if the person declines. Tags fire in the window before the choice, the record says the person consented, and the record is wrong.',
      'right': 'Set the default to denied before the container loads, update only after an explicit choice, and give every tag a consent requirement in the container so enforcement does not depend on the banner.',
      'why': 'Consent is a state machine and the initial state is the one that matters. You catch it by reading the network tab on a first visit in a clean profile: nothing but the essential should leave before the choice is made.',
     },
     {
      'title': 'Letting custom HTML accumulate without owners',
      'wrong': 'Eleven custom HTML tags, four of them loading external scripts, none with an owner or an expiry. One was added by an agency that left two years ago, and it reads cookies it should not touch.',
      'right': 'Every custom HTML tag carries an owner, a reason and an expiry in its first comment, needs a review to publish, and is audited quarterly. Payment routes allow none at all.',
      'why': 'Custom HTML is arbitrary JavaScript with page privileges, and unreviewed JavaScript is how a card form gets skimmed. You catch it by listing every custom HTML tag and every external host it loads, once a quarter, and deleting what nobody claims.',
     },
     {
      'title': 'Publishing without notes or a second pair of eyes',
      'wrong': 'Two hundred versions, no notes since March, three people who can publish including an agency. When checkout breaks on a Saturday, the bisect takes four hours because there is nothing to read.',
      'right': 'A note on every version saying what changed and why, publish requiring approval by someone other than the editor, a staging container that receives changes first, and a rollback someone has rehearsed.',
      'why': 'The container is a production deployment channel, so it needs the same controls as one. You catch the gap the first time a page breaks and nobody can name the change, which is a test you only want to fail once.',
     },
    ],
    'interview': [
     {
      'q': 'What is a tag manager actually doing in the browser?',
      'a': 'It loads a container script that reads the data layer and a set of triggers, then injects the tags whose conditions are met. Those tags are code from third parties running with the page privileges, which is why the container needs the same controls as a deploy: review, versions, rollback and access limits. The product makes adding measurement easy and makes adding unreviewed JavaScript easy in exactly the same way.',
     },
     {
      'q': 'Why is a data layer better than reading the DOM?',
      'a': 'Because the DOM describes presentation and the data layer describes intent. A selector breaks when a class is renamed; an event name is a contract the application owns. It also puts the shape of the data under version control, so a tag can be checked against the contract version it was built for.',
     },
     {
      'q': 'When exactly should add_to_cart be pushed?',
      'a': 'After the cart API returns success, not on the button click. A push is a statement of fact, and a failed request makes it false. Pushing on click is how cart abandonment reports end up measuring attempts rather than carts.',
     },
     {
      'q': 'How do you enforce consent in a container?',
      'a': 'Default denied before the container loads, an update only after an explicit choice, and a consent requirement on every tag so enforcement does not depend on the banner behaving. Store the consent state with the event where you can, because the record is the only evidence you will have later.',
     },
     {
      'q': 'A tag is slowing the site down. How do you find it?',
      'a': 'Measure field vitals by container version, not by release, because a container change is a page change that your release notes do not mention. Then bisect the container versions, and in preview mode check which tags load further scripts. The fix is usually a tag firing on more routes than it should, or the container loading before the page is interactive.',
     },
     {
      'q': 'Design the container governance for a company with three agencies.',
      'a': 'Four roles: read for analysts, edit for the people who build, approve for a second person who is never the editor, publish for a named release owner. A staging container that receives the same changes first, a note on every version, custom HTML restricted to a named owner with an expiry, and a quarterly access review with agency accounts expiring with their contract.',
     },
     {
      'q': 'What is the difference between a trigger firing and a request leaving?',
      'a': 'The trigger fires the tag in the browser; the tag then makes a network request. A tag can fire and the request can still be blocked, dropped or rejected, so preview mode showing Fired is not proof that the vendor received anything. That distinction is why you check the network tab and the vendor side, not only the preview panel.',
     },
     {
      'q': 'How would you debug a missing purchase event?',
      'a': 'Three steps in order. Is the event in the data layer? If not, the application is at fault and no tag change helps. Did the tag fire? If not, read the trigger against the variable values in the preview panel. Did the request leave? If not, it is blocked or misconfigured. Then check a real device, because preview cannot reproduce everything.',
     },
     {
      'q': 'How do you stop the container from hurting Core Web Vitals?',
      'a': 'Load it after the page is interactive rather than in the head, fire non essential tags on interaction or idle, avoid tags that load further scripts synchronously, and set a main thread budget per page type measured in the field. Then report vitals by container version so a regression is attributable to the change that caused it.',
     },
     {
      'q': 'A marketing manager wants to add a script on the checkout page. What is your answer?',
      'a': 'Not on checkout, and not as unreviewed custom HTML anywhere. The card form is the highest blast radius surface on the site. If the measurement is genuinely needed, the route is a reviewed template tag with a named owner, loaded after the form is interactive, tested on iOS and Android, and removed when the campaign ends.',
     },
     {
      'q': 'What are the rules for a Custom JavaScript variable, and what does it cost?',
      'a': "It must be a function that returns a value, with no arguments; returning nothing makes the variable undefined and a trigger on it never fires. It runs in the page's context with no libraries of its own, so it can read the DOM and break on a deploy, and it is evaluated once per referencing tag per event, so keep it to a few property reads.",
     },
     {
      'q': 'Priority or sequencing for a tag that must run after another?',
      'a': 'Sequencing, because it is explicit: the dependent tag fires when the setup tag has fired rather than when the event arrives. Priority only orders tags that fire on the same trigger. Keep the chain to one step, since a broken setup tag holds back everything after it.',
     },
     {
      'q': 'What does a server-side container actually buy you?',
      'a': 'A first-party cookie set from your own domain so measurement survives third-party cookie blocking, one place to enforce consent, and a strip list applied before data reaches a vendor. It does not remove GTM from the browser, adds infrastructure and a hop, and forwards the same PII if you do not actually strip it.',
     },
     {
      'q': 'How do you catch a broken tag before it costs a week of data?',
      'a': "Preview mode on the real path to confirm each tag fired with the right values, the vendor's own debug view because a tag can fire and still be rejected, and a data layer contract with required fields and cross-checks like items summing to the event value, run in the site's tests. Then a described version and a rollback target.",
     },
    ],
    'practice': [
     {
      'task': 'Write a data layer contract for one funnel and implement it: event names, parameters, and the moment each event is pushed, with a version number and a helper module the application calls. Then configure one container tag per event against it.',
      'good': 'A document short enough to review in five minutes, a helper so no component pushes raw objects, and a container where every trigger is a custom event and no trigger reads a CSS selector. The good version proves itself by counting pushes per action in the console and getting exactly one.',
     },
     {
      'task': 'Audit an existing container: list every tag with its trigger, its consent requirement, its owner and the external hosts it loads. Find the tags nobody can justify and the click triggers that should be events.',
      'good': 'A table with one row per tag and a decision per row: keep, fix, delete. The good version names the two tags loading external scripts with no owner, and the four click triggers that would survive a redesign as events.',
     },
     {
      'task': 'Build the measurement that makes a container regression visible: field vitals and conversion by container version, joined on the page and the day, with a check that alerts when a new version moves p75 interaction time by more than 20 percent.',
      'good': 'A report where every row is a container version, so a Friday publish is visible by Saturday morning, plus an alert that names the version rather than the deploy. The good version also records the version in your own analytics so the join does not depend on guessing.',
     },
    ],
    'next': [
     [
      'Google Analytics',
      '/skill/google-analytics/',
     ],
     [
      'SEO',
      '/skill/seo/',
     ],
    ],
}
