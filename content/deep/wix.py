# -*- coding: utf-8 -*-
"""Deep page: Wix."""

from diagrams import chain, steps

PAGE = {
 "title": "Wix",
 "standfirst": "Wix is a hosted website platform with a visual editor, and Velo is the JavaScript layer that lets you go past it. The skill is knowing which parts you build with the editor, which with code, and which the platform will not let you change at all.",
 "what": {
  "plain": "Wix hosts and renders the site. You build pages in a browser editor by dragging elements onto sections, and the platform handles hosting, SSL, a CDN, forms, a blog, a store and a members area. When the visual editor is not enough, Velo adds JavaScript: page code that runs in the browser against the page's elements, backend code that runs on Wix's servers as web modules, and a data layer with collections you define. Wix Studio is the newer editor aimed at agencies, with responsive breakpoints and a different layout model. You never get a server, a database you can reach directly, or control of the checkout.",
  "picture": "A developer adds an element to a page, hides it on desktop, and publishes. On a phone the element is still there, overlapping a heading, because the editor keeps a separate mobile arrangement and hiding is not the same as removing. Nothing errors: the element is simply somewhere you did not look.",
  "aside": "Wix is the right answer for a site a non developer will run, with a few dynamic parts. It is the wrong answer for an application, a custom checkout, or anything that needs a real backend you control.",
 },
 "why": {
  "problem": "Agencies and small teams keep landing on Wix because the client can edit it and nobody has to maintain a server. Then the client asks for one dynamic thing: a member directory, a filtered catalogue, a form that writes to a collection. That is where Velo enters, and where most of the practical skill lives.",
  "before": "The alternative used to be WordPress with plugins, or a custom build with a CMS. WordPress gives control and costs maintenance. Wix trades control for a managed platform and a predictable monthly fee, and Velo is the escape hatch that makes the trade acceptable for sites with a bit of logic in them.",
  "aside": "The limits to state early: the checkout is Wix's, the data layer is collections rather than a schema you own, and code runs in a sandbox with quotas rather than on a server you can SSH into.",
 },
 "concepts": [
  {"name": "What Wix is, and where Velo fits",
   "body": "Wix is a hosted platform: the editor builds pages, the platform serves them, and a subscription covers hosting, a domain, SSL and the business features. Velo is the code layer inside that platform. It has three parts: page code, which runs in the browser and talks to the page's own elements through the $w API; backend code, which runs on Wix's servers as web modules you import from the front end; and Wix Data, collections with permissions that both sides can read and write. That split is the whole mental model. Anything the visitor sees or clicks is page code, anything that must not be trusted to the browser is a backend module, and anything that persists is a collection. There is no server to deploy to, no process to keep alive, and no ability to install a package that needs a native binary.",
   "code": r"""// page code: runs in the browser, talks to this page's elements
$w.onReady(function () {
    $w('#heroTitle').text = 'Welcome back';
});

// backend: a web module in backend/, runs on Wix servers
// backend/members.jsw
import { members } from 'wix-data';
export async function countActive() {
    const result = await members.query().eq('active', true).count();
    return result;
}

// page code importing the backend module
import { countActive } from 'backend/members.jsw';
$w.onReady(async function () {
    $w('#memberCount').text = String(await countActive());
});

// the rule: anything that must not be trusted lives in backend/""",
   "lang": "js"},
  {"name": "The editor model: sections, stacks and the mobile layout",
   "body": "A Wix page is a stack of sections, and each section holds elements positioned on a grid. Classic Wix uses absolute positioning with a separate mobile layout you edit by hand, so an element placed on desktop keeps its own position on the phone until you move it there. Wix Studio changed the model to responsive: sections, containers, stacks and grids that reflow, with breakpoints you can inspect and edit. Both editors let elements be hidden on a breakpoint, which is not the same as removed: a hidden element still loads, still counts towards page weight, and comes back the moment someone changes the visibility setting. The practical discipline is the same in both: build for the narrowest layout you support first, then widen, and check every breakpoint rather than the two the editor previews.",
   "code": r"""/* classic editor: two layouts, edited separately */
// desktop: element at x 420, y 180
// mobile: the same element keeps its own position until you move it
// hiding is per breakpoint, and hidden elements still ship

/* Studio: responsive containers instead of absolute positions */
Section
  Container (max width, padding)
    Stack (vertical, gap 24)
      Text: heading
      Grid (2 columns, collapses to 1 on mobile)
        Card, Card

/* the check that catches most layout bugs */
// 320, 768, 1024, 1440: open each in the published site, not the editor
// an element that is visible on desktop and hidden on mobile is a decision,
// not an accident, so write it down in the handover""",
   "lang": "js"},
  {"name": "Page code and the $w API",
   "body": "Page code is JavaScript attached to one page. It runs in the browser, it can only reach elements on that page, and every element is addressed by its id through $w. Element types have their own properties: a text element has text, an input has value, a repeater has data and forEachItem, a dataset has filters and navigation. The lifecycle matters more than the API: page code must wait for the page and for any dataset to be ready before reading or writing, or it reads empty values and the bug looks random. Events are wired with onClick, onChange and onReady, and a handler that throws stops the rest of that handler silently unless you catch it. The one design rule worth keeping is to treat page code as presentation: format, validate, show and hide. Anything that decides something important belongs in a backend module where the visitor cannot change it.",
   "code": r"""$w.onReady(function () {
    // wait for the dataset before touching its data
    $w('#dataset1').onReady(function () {
        const item = $w('#dataset1').getCurrentItem();
        $w('#subtitle').text = item.subtitle || '';
    });

    // a repeater, one row per record
    $w('#repeater1').onItemReady(function ($item, itemData) {
        $item('#name').text = itemData.name;
        $item('#price').text = itemData.price.toFixed(2);
    });

    // input validation before a save
    $w('#submit').onClick(function () {
        const email = $w('#email').value;
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
            $w('#emailError').text = 'Enter a valid email';
            $w('#emailError').show();
            return;
        }
        $w('#dataset1').setFieldValue('email', email);
        $w('#dataset1').save();
    });
});""",
   "lang": "js"},

  {"name": "Backend modules, HTTP functions and secrets",
   "body": "Backend code lives in the backend folder and comes in two shapes. A web module, a .jsw file, is a set of exported functions that page code imports and calls, and it runs on Wix's servers with full access to collections and secrets. An HTTP function, in http-functions.js, exposes URLs on the site for outside callers, which is how a payment provider webhook or a third party service reaches your code. Secrets are stored in the Secrets Manager and read with wix-secrets-backend, never in page code, because page code ships to the browser and anyone can read it. Scheduled jobs run backend functions on a timer, which is how a nightly cleanup or a digest email works. The constraints are real: each request has a timeout, the runtime is Node with a fixed set of supported packages, and there is no long running process, so anything that needs to run for minutes has to be split into jobs.",
   "code": r"""// backend/members.jsw: called from the page, runs on the server
import { members } from 'wix-data';
import { getSecret } from 'wix-secrets-backend';

export async function invite(email) {
    const key = await getSecret('MAIL_API_KEY');       // never in page code
    const exists = await members.query().eq('email', email).find();
    if (exists.items.length) return { ok: false, reason: 'already a member' };
    await members.insert({ email, active: false, invited: new Date() });
    return { ok: true };
}

// backend/http-functions.js: a URL outside callers can hit
export function post_webhook(request) {
    const body = request.body;
    return {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
        body: { received: true, id: body && body.id },
    };
}

// a scheduled job runs a backend function on the platform timer
export async function nightlyCleanup() { /* ... */ }""",
   "lang": "js"},
  {"name": "Wix Data: collections, queries and permissions",
   "body": "A collection is a table: fields with types, optional indexes, and permissions that decide who can read, create, update and delete. There are two ways to use it, and mixing them carelessly is a classic source of confusion. A dataset is the editor's binding: you drop one on a page, connect elements to it, and it handles paging and filtering with no code. The wix-data API is code: queries with filters, sorting, limits and counts, usable from page code or backend. Datasets are fast to build and awkward to control; the API is explicit and easy to reason about. The limits that matter are that a query returns at most a page of results at a time, so anything that needs all records must loop, and that permissions are enforced on the server, so a page code query as an anonymous visitor only sees what the collection allows that visitor to see.",
   "code": r"""import wixData from 'wix-data';

// a query: filter, sort, page, count
const result = await wixData.query('Products')
    .eq('category', 'skincare')
    .gt('price', 500)
    .descending('created')
    .limit(50)
    .find();
const total = await wixData.query('Products').eq('category', 'skincare').count();

// everything, not just the first page
async function allItems() {
    let items = [], res = await wixData.query('Products').limit(1000).find();
    items = items.concat(res.items);
    while (res.hasNext()) { res = await res.next(); items = items.concat(res.items); }
    return items;
}

// the dataset path, for comparison: no code, bound in the editor
// dataset1 > settings > filter, sort, page size; elements connected to fields""",
   "lang": "js"},
  {"name": "Performance: what makes a Wix page heavy",
   "body": "The platform handles hosting and image resizing, so the weight you control is the weight you add: images uploaded far larger than they display, several fonts in several weights, third party apps that inject their own scripts, and hidden elements that still load. Apps are the big one on Wix because they are easy to add and each one is a script you did not write, often with its own fonts and images. The measurement discipline is the same as on any site: load the published page on a throttled phone profile, sort requests by size, and read the largest contentful paint element. On Wix the fixes are usually cropping and compressing the hero image, reducing fonts to the two the design uses, removing an app nobody uses, and turning off animations that run on scroll across a long page.",
   "code": r"""/* the audit, in order of payoff */
// 1. hero image: view the largest request on a phone profile
//    upload at roughly twice the display width, cropped to the ratio used
// 2. fonts: two families, a few weights, loaded once
// 3. apps: list them, and remove the ones nobody can name a purpose for
// 4. hidden elements: they still ship, so delete rather than hide
// 5. long pages: split a ten section landing page into two

/* what the platform already does */
// CDN, image resizing on upload, HTTP/2, SSL, lazy loading for some elements

/* measure before and after, and write both numbers down */
// LCP before: 6.4s, 5.1MB    after: 2.2s, 1.2MB""",
   "lang": "js"},
  {"name": "SEO on a hosted platform",
   "body": "Wix renders pages on the server for crawlers, which removes the single biggest SEO objection to a builder, and it gives you the fields that matter: page title, description, slug, social image, and per item fields for blog posts and products. What it does not do is write them for you. The failures are mundane: every page shipping the site name as its title, product pages with duplicate descriptions, a slug changed without a redirect, and structured data left to the default when the page is a local business or an article. The other half is content structure: one heading per page, real text rather than text baked into an image, alt text on every meaningful image, and internal links. A hosted platform makes the technical part easy and leaves the editorial part, which is where most of the ranking actually comes from.",
   "code": r"""/* the fields, per page and per item */
// Page settings > SEO: title, description, slug, social share image
// Blog post / product: same fields, plus tags and categories

/* the redirects, done in the same sitting as the rename */
// dashboard > SEO > redirect manager
// /old-page -> /new-page  301

/* structured data */
// Wix adds basic markup for products and blog posts
// for a local business or an article, add JSON-LD in custom code
<script type="application/ld+json">
{"@context":"https://schema.org","@type":"LocalBusiness",
 "name":"Studio Name","address":{"@type":"PostalAddress","addressLocality":"Mumbai"}}
</script>

/* the editorial checks that matter more than any setting */
// one h1 per page, real text not text-in-image, alt text, internal links""",
   "lang": "html"},
  {"name": "Commerce, members, and when to move off Wix",
   "body": "Wix Stores, Wix Bookings, Wix Members and the checkout are platform features with settings rather than code. You configure products, variants, shipping, taxes, discounts and member roles, and you accept that the checkout flow and its markup are not yours to change. Velo can read and write store data and react to orders, which covers a surprising amount: a custom order confirmation, a members area that filters content by role, a booking flow with extra questions. Where it stops is a checkout that needs its own steps, a payment flow with custom logic at the moment of capture, or a data model that needs real relations and reporting. Those are the signals to move to a platform with an API, or to keep Wix for the marketing site and put the transaction somewhere else.",
   "code": r"""/* what you configure rather than code */
// Stores: products, variants, shipping, taxes, discounts, checkout settings
// Members: roles, gated pages, member profiles
// Bookings: services, staff, availability, payments

/* what Velo can do around them */
import { orders } from 'wix-ecom-backend';
export async function onOrderPaid(orderId) {
    const order = await orders.getOrder(orderId);
    // send a custom confirmation, tag a member, update a collection
}

/* the signals to move off */
// a checkout with its own steps or logic at capture time
// a data model that needs real relations and reporting
// a background process that must run for minutes, not seconds""",
   "lang": "js"},
 ],
 "worked": [
  {"title": "The element that vanished on one breakpoint and overlapped on another",
   "problem": "A call to action button is visible in the editor and missing on the published phone view. On a tablet it sits on top of the heading. Nothing in the code changed.",
   "steps": [
    {"text": "Check the element's visibility per breakpoint rather than globally. Both editors store visibility per layout, so an element can be shown on desktop and hidden on mobile with no code involved.",
     "code": r"""// editor: select the element, open the layout panel
// desktop: visible   mobile: hidden   tablet: visible, position unchanged"""},
    {"text": "Check the position on the breakpoint where it overlaps. In the classic editor the mobile layout is a separate arrangement, so the element keeps a position that made sense on desktop.",
     "code": r"""/* classic: move the element in the mobile layout, not the desktop one */
/* Studio: put it in the stack instead of positioning it absolutely, so it
   reflows with the heading rather than over it */"""},
    {"text": "Confirm on the published site at the widths that matter, not in the editor preview, which does not always match the rendered breakpoints.",
     "code": r"""// 320, 768, 1024, 1440 on the live URL
// the button visible at each, never overlapping the heading"""},
    {"text": "Record the decision in the handover so the next editor does not re-hide it, and delete elements that are meant to be gone rather than hiding them.",
     "code": r"""// handover note: "CTA hidden on mobile by design, shown on tablet and up"
// hidden elements still load, so remove rather than hide"""},
   ],
   "final": "Two settings in two different layouts. On a Wix page, visibility and position are per breakpoint, and the editor preview is not the published page, so the check belongs on the live URL at four widths."},
  {"title": "Page code that read an empty dataset",
   "problem": "A product detail page sometimes shows a blank price and an empty description. It works when reloaded, and it never fails on a fast connection.",
   "steps": [
    {"text": "Look at where the data is read. The page code read the dataset's current item at page ready, before the dataset had loaded its record.",
     "code": r"""// the bug
$w.onReady(function () {
    const item = $w('#dataset1').getCurrentItem();   // undefined on a slow load
    $w('#price').text = item.price;
});"""},
    {"text": "Wait for the dataset's own ready event before reading, and guard for a missing record.",
     "code": r"""$w.onReady(function () {
    $w('#dataset1').onReady(function () {
        const item = $w('#dataset1').getCurrentItem();
        if (!item) { $w('#price').text = 'Unavailable'; return; }
        $w('#price').text = item.price.toFixed(2);
    });
});"""},
    {"text": "Check for a second source of the same data. A repeater or a query that also writes the same elements will race the dataset and win or lose unpredictably.",
     "code": r"""// pick one owner per element: the dataset, or a wix-data query
// two writers on one element is the real bug behind the empty price"""},
    {"text": "Reproduce it under throttling rather than on a fast connection, then confirm the fix with the same profile.",
     "code": r"""// devtools: slow 3G, hard reload the item page five times
// before: empty price on two of five loads
// after: the price or the fallback text, every time"""},
   ],
   "final": "The page read before the dataset was ready, and a fast connection hid it. In Velo the ready events are the contract: page, then dataset, then the elements that depend on it."},
  {"title": "The backend call that worked in preview and failed live",
   "problem": "A form calls a backend function to create a member record. It works in preview and returns an error on the published site for every submission.",
   "steps": [
    {"text": "Read the error rather than the form. A backend failure surfaces as a rejected promise, and the message names the reason: a permission, a missing import, or a secret that is not set.",
     "code": r"""// the console on the live site
// Error: WD_PERMISSION_DENIED: not authorized to perform this action
// Error: secret MAIL_API_KEY not found"""},
    {"text": "Check the collection permissions. Backend code runs with elevated access only where the collection allows it, and a collection set to admin only will refuse an anonymous write.",
     "code": r"""// collection > permissions
// read: anyone   create: anyone (or site member)   update: admin
// a form that creates records needs create permission for the visitor"""},
    {"text": "Check the module path and the export. A web module is imported from backend/name.jsw, and the function must be exported by name, which is the difference between a working preview cache and a live 404.",
     "code": r"""// page code
import { invite } from 'backend/members.jsw';   // the .jsw extension
// backend/members.jsw
export async function invite(email) { /* ... */ }"""},
    {"text": "Check the secrets exist in the live environment, and confirm the call with a deliberate error path so the failure is visible in logs rather than silent.",
     "code": r"""try { await invite(email); } catch (e) {
    console.error('invite failed', e.message);
    $w('#formError').text = 'Could not save, try again';
    $w('#formError').show();
}"""},
   ],
   "final": "The collection refused the write for anonymous visitors. Permissions and secrets live on the platform, not in the code, so a preview that works proves nothing about the published site."},
  {"title": "A site that took nine seconds because of the apps",
  "problem": "A services site loads slowly on phones. The images are reasonable and the design is simple, but the page ships more than five megabytes.",
   "steps": [
    {"text": "Sort the network panel by transfer size and read the domains. On Wix the largest requests are often not the site's own assets but scripts and fonts injected by installed apps.",
     "code": r"""// typical list
// cdn.wix.com ... platform bundles
// static.parastorage.com ... app scripts, 3 of them
// fonts from two apps, 5 weights
// one 2.4MB hero image"""},
    {"text": "List the installed apps with the client, name the purpose of each, and remove the ones nobody can justify. This is usually the largest single win.",
     "code": r"""/* the conversation that saves the most bytes */
// chat widget: used twice last quarter, removed
// review widget: replaced by a static section, removed
// countdown app: still used, kept and deferred where possible"""},
    {"text": "Fix the hero image: crop to the ratio the section shows and upload at roughly twice the display width.",
     "code": r"""/* a 1440 section, retina: about 2880 wide is the ceiling */
// a 5000px photo scaled by the browser still costs 5000px of download"""},
    {"text": "Re-measure on the same throttled profile and write both numbers into the handover, so the next app install has something to be measured against.",
     "code": r"""// before: LCP 9.1s, 5.4MB
// after:  LCP 2.4s, 1.3MB
// handover: "no app installs without a before and after measurement\""""},
   ],
   "final": "Three apps and one oversized photograph. On a hosted platform the code you did not write is the weight you did not budget for, which is why the app list is the first place to look."},
 ],
 "mistakes": [
  {"title": "Hiding an element instead of deleting it",
   "wrong": r"""// editor: element set to hidden on mobile, kept for later
// the page still ships it, and the next editor turns it back on by accident""",
   "right": r"""// delete what is not needed, and write down what is deliberately hidden
// handover: "CTA hidden below 480px by design\"""",
   "why": "A hidden element still loads, still counts towards page weight and still appears in the editor for anyone to switch back on. On a page with ten hidden sections that is a measurable cost and a permanent source of confusion. Delete, or document the intent in the handover so hiding reads as a decision rather than an oversight."},
  {"title": "Reading a dataset before it is ready",
   "wrong": r"""$w.onReady(function () {
    const item = $w('#dataset1').getCurrentItem();   // undefined on a slow load
    $w('#price').text = item.price.toFixed(2);
});""",
   "right": r"""$w.onReady(function () {
    $w('#dataset1').onReady(function () {
        const item = $w('#dataset1').getCurrentItem();
        if (!item) { $w('#price').text = 'Unavailable'; return; }
        $w('#price').text = item.price.toFixed(2);
    });
});""",
   "why": "Page ready fires before a dataset has fetched its record, so the read returns nothing and the code throws or renders blank. It works on a fast connection and fails intermittently in the field, which is the worst kind of bug to diagnose. Wait for the dataset, and guard for the missing record rather than assuming one."},
  {"title": "Putting an API key in page code",
   "wrong": r"""// page code
const key = 'sk_live_51H...';   // shipped to every visitor's browser
fetch('https://api.example.com/v1/customers', { headers: { Authorization: key } });""",
   "right": r"""// backend/members.jsw
import { getSecret } from 'wix-secrets-backend';
export async function listCustomers() {
    const key = await getSecret('EXAMPLE_API_KEY');
    // call the API here, return only what the page needs
}""",
   "why": "Page code is delivered to the browser, so a key in it is public the moment the site is published. A backend module keeps the key in the Secrets Manager and returns only the data the page should see. The same rule applies to any logic that decides who may read what: if the visitor can change it, it is not a check."},
  {"title": "Assuming one query returns everything",
   "wrong": r"""const all = await wixData.query('Products').find();
// only the first page of results, silently""",
   "right": r"""let items = [], res = await wixData.query('Products').limit(1000).find();
items = items.concat(res.items);
while (res.hasNext()) { res = await res.next(); items = items.concat(res.items); }""",
   "why": "A query returns a page, not a table, and the default limit is small. The code looks correct, the first twenty records appear, and the twenty first onwards never do, which shows up as a missing product or a total that does not add up. Loop with hasNext, or count separately, and never assume the page size is the data size."},
  {"title": "Styling the editor's generated classes",
   "wrong": r"""/* custom CSS against a class the editor generated for one element */
#comp-kf3j9a2x ._1Hj4k { color: #2563eb !important; }""",
   "right": r"""/* style through the element's own settings, or give it a named class
   in the editor's custom class field and style that */""",
   "why": "The editor regenerates element ids and internal class names when a section is rebuilt or an element is replaced, so a rule written against them stops matching and the styling silently disappears. Element settings and named custom classes are the stable surface, and they survive an edit that a generated selector does not."},
 ],
 "interview": [
  {"q": "What are the three parts of Velo, and what decides which one you use?",
   "a": "Page code runs in the browser against that page's elements through $w; backend web modules run on Wix's servers and can read collections, secrets and APIs; Wix Data collections persist the data with permissions. Presentation and interaction go in page code, anything that must not be trusted to the browser goes in a backend module, and anything that persists goes in a collection with permissions that match who may read and write it."},
  {"q": "Why does a page look right in the editor and broken on a phone?",
   "a": "Because visibility and position are per breakpoint. The classic editor keeps a separate mobile arrangement, so an element positioned on desktop keeps its own position on the phone, and hiding an element on one breakpoint does not remove it. Studio replaces absolute positions with containers and stacks but still has breakpoints to check. The answer is to verify on the published site at 320, 768, 1024 and 1440, not in the editor preview."},
  {"q": "How do you handle secrets on Wix?",
   "a": "Secrets Manager, read through wix-secrets-backend inside a backend module. Never in page code, because page code ships to the browser. The same logic applies to authorization: a check in page code is a convenience for the visitor, not a control, so anything that decides access belongs on the server where the visitor cannot edit it."},
  {"q": "Dataset or wix-data API, and why?",
   "a": "A dataset is an editor binding: fast to wire up, handles paging and filtering with no code, and awkward once the logic grows. The wix-data API is explicit code with filters, sorting, limits and counts, easier to reason about and to test. Choose the dataset for a simple list bound to elements, the API when the page needs conditional queries, aggregation, or writes that must go through a backend module."},
  {"q": "A query returns only some of the records. What is happening?",
   "a": "Queries are paged. The default limit returns a page of results and the rest are behind hasNext and next, so code that reads result.items once sees only the first page. Loop until hasNext is false, raise the limit within what the platform allows, and use count when you only need the total."},
  {"q": "What can a backend module do that page code cannot?",
   "a": "Read secrets, call third party APIs with credentials, write to collections the visitor has no permission for, and run on a timer as a scheduled job. It also enforces rules the visitor cannot change. What it cannot do is run for minutes: requests time out, the runtime is a fixed Node environment, and long work has to be split into jobs."},
  {"q": "How does an outside service reach your Wix site?",
   "a": "Through an HTTP function in http-functions.js, which exposes a URL on the site and receives the request body, headers and query. That is how a payment webhook or a partner integration calls in. The function must verify whatever the caller sends, because the URL is public, and it must return a well formed response quickly rather than doing long work inline."},
  {"q": "How would you make a heavy Wix page faster?",
   "a": "Measure on a throttled phone profile first, then work in order of payoff: crop and resize the hero image, cut fonts to the families and weights the design uses, remove installed apps nobody can justify, delete hidden elements, and split very long pages. The platform already handles CDN, SSL and image resizing, so the weight is almost always what the site itself added."},
  {"q": "What are the SEO basics on a hosted platform?",
   "a": "Real per page titles and descriptions rather than the site name on every page, clean slugs with redirects when they change, alt text and real text instead of text baked into images, one heading per page, and structured data where the page type warrants it. The platform renders pages for crawlers and gives you the fields, so what is left is editorial work, which is where most of the difference is."},
  {"q": "When do you tell a client that Wix is the wrong platform?",
   "a": "When the requirement touches the checkout beyond its settings, needs a data model with real relations and reporting, or needs a background process that runs longer than a request. Also when the design has to transfer later, because content exports and the design does not. Saying it at the start, with the alternative named, is cheaper than discovering it at launch."},
 ],
 "practice": [
  {"task": "Build a members directory: a collection with name, role and photo, a repeater bound to it, a search input that filters with wix-data, and a backend function that counts active members.",
   "good": "The repeater renders one row per record, the search filters on the server rather than in the browser, the count comes from a backend module, and the collection permissions let a visitor read but not write."},
  {"task": "Take one page and make it correct at four widths. Hide nothing permanently, move the mobile arrangement, and check the published URL at 320, 768, 1024 and 1440 with a screenshot of each.",
   "good": "No element overlaps at any width, the four screenshots are in the handover, and anything deliberately hidden is written down with the breakpoint it applies to."},
  {"task": "Audit a Wix site's weight: list the apps, measure the largest requests on a throttled phone profile, remove what nobody uses, fix the hero image, and measure again.",
   "good": "The app list has a purpose next to each entry, the before and after numbers are recorded with the test profile, and the client can say why each remaining app earns its bytes."},
 ],
 "next": [
  ["Pandas", "pandas"],
  ["Matplotlib", "matplotlib"],
  ["Tkinter", "tkinter"],
 ],
}

COMPANY = [
 {"title": "An agency running client sites with a dynamic layer",
  "context": "A five person agency builds marketing sites on Wix for small clients, and adds Velo when a client needs a member directory, a filtered catalogue or a form that writes to a collection.",
  "flow": [
   "The agency builds the page in the editor from a saved section set and styles it through element settings",
   "A dynamic section gets a collection, a repeater and page code that binds the fields",
   "Anything that needs a secret or a permission check moves to a backend web module",
   "The client edits text and images, and the agency owns code, collections and DNS"],
  "failures": [
   {"what": "A client's member directory showed the first twenty records and nothing else.",
    "why": "The page used a single wix-data query without following hasNext, so the rest of the collection was never fetched.",
    "fix": "Rewrote the loader to page through results, added a count in the UI so a mismatch would be visible, and put the query behind a backend module with a fixed page size."},
   {"what": "A form that worked in preview failed for every visitor on the live site.",
    "why": "The collection's create permission was set to admin only, and the backend module wrote on behalf of an anonymous visitor.",
    "fix": "Set create permission to anyone for that collection, kept update at admin, and added an explicit error message in the form so a failure is visible rather than silent."},
   {"what": "A landing page took seven seconds on phones and the agency blamed the platform.",
    "why": "Three installed apps injected scripts and fonts, and the hero image had been uploaded at camera resolution.",
    "fix": "Removed two unused apps, cropped and resized the hero, and started recording a before and after measurement whenever an app is installed."},
  ],
  "question": "Which parts of this site does the client own after handover, and which parts must come back to us?"},
 {"title": "A membership business on Wix Members and Stores",
  "context": "A small education business sells courses through Wix Stores and gates lesson pages behind Wix Members, with Velo used to check a member's plan before showing a lesson and to tag members after purchase.",
  "flow": [
   "A visitor buys a course through the store and the order is recorded",
   "A backend function reacts to the paid order and tags the member with the course",
   "The member signs in and the lesson page asks a backend module which courses they own",
   "The page shows the lessons they own and hides the rest, with the check done server side"],
  "failures": [
   {"what": "Lesson pages were visible to anyone who guessed the URL.",
    "why": "The access check lived in page code that hid elements, so the content was still in the page and the check could be skipped.",
    "fix": "Moved the check into a backend module that returns only the lessons a member owns, so unauthorized content never reaches the browser."},
   {"what": "Members who bought a course did not get access until someone added them by hand.",
    "why": "The tagging step relied on an automation that was never configured for the newer product, and nothing reported the gap.",
    "fix": "Added a backend function that tags on order paid, plus a scheduled job that reconciles recent orders against member tags and reports mismatches."},
   {"what": "The member area was slow for everyone after the catalogue grew.",
    "why": "Each page load ran several unfiltered collection queries in page code, and one of them fetched the whole catalogue to filter it in the browser.",
    "fix": "Moved the queries into one backend call with indexed filters and limits, and cached the result per member for the session."},
  ],
  "question": "Where does the paid content actually live, and what stops someone who is not a member from reading it?"},
]

PROJECTS = [
 {"title": "A members directory with server side search",
  "brief": "A collection, a repeater, a search box that filters through wix-data on the server, and a backend count. Prove the list pages past the first twenty records.",
  "time": "",
  "stack": "Wix Data, repeaters, page code, backend modules",
  "steps": ["Create the collection with fields and read only permissions for visitors",
            "Bind a repeater and render each row from the query result",
            "Add a search input that filters with wix-data and pages through results",
            "Add a backend count and show it next to the list"],
  "done": ["The list shows every record, not just the first page",
           "Search filters on the server and the URL can be shared",
           "The count matches the visible rows"],
  "learn": ""},
 {"title": "A form that writes through a backend module",
  "brief": "A form with validation in page code, a backend module that inserts the record and reads a secret, and an error path the visitor can see.",
  "time": "",
  "stack": "page code, web modules, Secrets Manager, collection permissions",
  "steps": ["Build the form and validate inputs in page code",
            "Write a backend module that inserts the record and reads a secret",
            "Set collection permissions so the write is allowed and the read is not public",
            "Break the secret name on purpose and confirm the error surfaces"],
  "done": ["A valid submission creates exactly one record",
           "An invalid submission shows a message and writes nothing",
           "A backend failure is visible instead of silent"],
  "learn": ""},
 {"title": "A four width layout and weight audit",
  "brief": "Take one heavy page, make it correct at 320, 768, 1024 and 1440, then cut its weight: apps, hero image, fonts, hidden elements.",
  "time": "",
  "stack": "editor layouts, breakpoints, performance measurement",
  "steps": ["Screenshot the published page at the four widths and list the overlaps",
            "Fix the mobile arrangement and the breakpoint visibility",
            "List the installed apps and remove the unused ones",
            "Resize the hero and re-measure on the same throttled profile"],
  "done": ["No overlaps at any of the four widths",
           "The before and after LCP and transfer size are recorded",
           "Each remaining app has a stated purpose in the handover"],
  "learn": ""},
]

INTERVIEW_KINDS = [
 "fundamentals", "practical", "practical", "practical", "debugging",
 "practical", "system design", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  "The editor model: sections, stacks and the mobile layout": {
   "svg": chain([
    {"t": "Section", "s": "the band on the page", "f": "no section wrapper, elements float free"},
    {"t": "Container", "s": "max width and padding", "f": "full bleed content on a wide screen"},
    {"t": "Stack or grid", "s": "order and reflow", "f": "absolute positions that only fit one width"},
    {"t": "Breakpoints", "s": "checked at 320 to 1440", "f": "mobile layout never edited, blocks overlap"},
   ]),
   "caption": "One page, four widths, and a layout model that has to be right at each of them.",
   "steps": steps(
    ("Start with a section", "groups the content", "a band with padding", "elements placed outside a section drift on resize"),
    ("Constrain inside", "container sets width", "content that stops growing", "full width text on a 1440 screen"),
    ("Reflow with a stack", "order survives narrow widths", "a single column that reads", "absolute positions overlap the heading"),
    ("Check breakpoints", "published page, not preview", "screenshots at four widths", "mobile layout never edited, button hidden"),
   ),
  },
  "Wix Data: collections, queries and permissions": {
   "svg": chain([
    {"t": "Page code", "s": "$w and wix-data", "f": "secrets in page code, visible to visitors"},
    {"t": "Backend module", "s": "trusted logic and secrets", "f": "logic in page code, visitor can change it"},
    {"t": "Query", "s": "filter, sort, limit, hasNext", "f": "one page read as the whole table"},
    {"t": "Collection", "s": "fields and permissions", "f": "anonymous write refused, form fails silently"},
   ]),
   "caption": "Every dynamic Wix feature travels this line, and each hop has its own way of failing.",
   "steps": steps(
    ("Ask from the page", "presentation and input", "a call with the right arguments", "data read before the dataset is ready"),
    ("Decide on the server", "permissions and secrets", "a result the visitor cannot forge", "checks in page code, bypassed"),
    ("Page through the query", "limit and hasNext", "every record, not the first page", "twenty records shown, the rest missing"),
    ("Enforce at the collection", "read and write rules", "a write that is allowed, a read that is not", "create set to admin, every submission fails"),
   ),
  },
 },
 "company": {},
}

VIDEOS = {
 "What Wix is, and where Velo fits": {
  "id": "iecNmOXDOHM",
  "title": "Velo by Wix 101 - Walkthrough",
  "channel": "Wix",
  "length": "9:57",
  "views": "27.8K",
  "why": "The vendor's own ten minute tour of the three parts: page code, backend, and data. Five years old, so the editor in it is not the one you will open, but the split it explains is unchanged.",
 },
 "The editor model: sections, stacks and the mobile layout": {
  "id": "BLcAyGk29Y4",
  "title": "Getting Started - Wix Studio Editor Dev Tour | Lesson 1.1",
  "channel": "The Wix Wiz",
  "length": "25:22",
  "views": "2.6K",
  "why": "A developer focused tour of the Studio editor: sections, containers, stacks and breakpoints, which is exactly the model this section describes. Small channel, low view count, and the most current editor walkthrough in the pool.",
 },
 "Page code and the $w API": {
  "id": "PBkmNpMybb4",
  "title": "How to start coding in Wix using Velo and add custom features",
  "channel": "MasteringProgramming",
  "length": "14:28",
  "views": "1.5K",
  "why": "Turns on dev mode and writes the first page code against real elements, which is the fastest way past the $w syntax. Small channel, but it shows the editor and the code panel side by side.",
 },
 "Backend modules, HTTP functions and secrets": {
  "id": "rOA5UZkAs3M",
  "title": "Getting Started - Intro to the Backend Wix Server | Lesson 1.3",
  "channel": "The Wix Wiz",
  "length": "33:14",
  "views": "2.1K",
  "why": "A long lesson dedicated to the backend folder and what runs there, which almost nothing else in this pool covers properly. It stops short of HTTP functions, so read the platform docs for those.",
 },
 "Wix Data: collections, queries and permissions": {
  "id": "tKgS2e9_ChY",
  "title": "How to make a Dynamic Search Bar for Wix Data Collections",
  "channel": "The Wix Wiz",
  "length": "17:27",
  "views": "22.3K",
  "why": "Builds a real query against a collection with filters and a repeater, which is the practical half of the data layer. It does not discuss permissions, so pair it with the section's notes on collection rules.",
 },
 "Performance: what makes a Wix page heavy": {
  "id": "0EjInFSQ5C8",
  "title": "Wix Website Tutorial 2026 - Complete Guide for Beginners",
  "channel": "Metics Media",
  "length": "34:30",
  "views": "683K",
  "why": "Not a performance video: a full build. It is here because watching a normal build shows how apps, sections and images accumulate, which is the cause of most heavy Wix pages. Use it to recognise the pattern, not to learn optimisation.",
 },
 "SEO on a hosted platform": {
  "id": "BSAeiuHx7Pc",
  "title": "Wix Website Tutorial 2026 - Full Course for Beginners",
  "channel": "Julian Weber",
  "length": "3:28:31",
  "views": "128.8K",
  "why": "A three and a half hour course that goes end to end, including the settings panels where page titles, descriptions and slugs live. Too long to watch whole; use its chapters when you need to see a settings screen rather than read about it.",
 },
 "Commerce, members, and when to move off Wix": {
  "id": "FSpGyiRX3ck",
  "title": "Wix Review 2026: The Brutal Truth After Building 30+ Sites",
  "channel": "OneHourProfessor",
  "length": "15:59",
  "views": "125.4K",
  "why": "A review rather than a tutorial, and the useful one: it names the limits, including commerce and plan restrictions, from someone who has shipped many sites on the platform. Watch it before promising a client something the platform will not do.",
 },
}
