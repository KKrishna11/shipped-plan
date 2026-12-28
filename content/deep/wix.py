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
   "body": r"""Wix is a hosted platform: the editor builds pages, the platform serves them, and a subscription covers hosting, a domain, SSL and the business features. Velo is the code layer inside that platform. It has three parts: page code, which runs in the browser and talks to the page's own elements through the $w API; backend code, which runs on Wix's servers as web modules you import from the front end; and Wix Data, collections with permissions that both sides can read and write. That split is the whole mental model. Anything the visitor sees or clicks is page code, anything that must not be trusted to the browser is a backend module, and anything that persists is a collection. There is no server to deploy to, no process to keep alive, and no ability to install a package that needs a native binary. In practice the split is decided by who will change it: anything an editor should be able to adjust without you stays in the editor, and anything that has to be correct, such as a price rule or a permission check, goes into Velo where it can be reviewed. The mistake people make is building the layout in code because it feels faster, which hands the client a site they cannot edit and you a job of changing headlines by hand.""",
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
   "body": r"""A Wix page is a stack of sections, and each section holds elements positioned on a grid. Classic Wix uses absolute positioning with a separate mobile layout you edit by hand, so an element placed on desktop keeps its own position on the phone until you move it there. Wix Studio changed the model to responsive: sections, containers, stacks and grids that reflow, with breakpoints you can inspect and edit. Both editors let elements be hidden on a breakpoint, which is not the same as removed: a hidden element still loads, still counts towards page weight, and comes back the moment someone changes the visibility setting. The practical discipline is the same in both: build for the narrowest layout you support first, then widen, and check every breakpoint rather than the two the editor previews. The mental model that holds up is a stack per section, with the elements inside it flowing rather than pinned, so the same section can be reordered and reflowed without absolute positions. The mistake people make is laying out desktop first with absolute positioning and then fixing the phone view by dragging, which produces a layout that breaks the moment a longer product name or a translation arrives.""",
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
   "body": r"""Page code is JavaScript attached to one page. It runs in the browser, it can only reach elements on that page, and every element is addressed by its id through $w. Element types have their own properties: a text element has text, an input has value, a repeater has data and forEachItem, a dataset has filters and navigation. The lifecycle matters more than the API: page code must wait for the page and for any dataset to be ready before reading or writing, or it reads empty values and the bug looks random. Events are wired with onClick, onChange and onReady, and a handler that throws stops the rest of that handler silently unless you catch it. The one design rule worth keeping is to treat page code as presentation: format, validate, show and hide. Anything that decides something important belongs in a backend module where the visitor cannot change it. The useful distinction is that $w reaches elements that exist in the DOM now, which is why the same selector inside a repeater item only works inside onItemReady, and why code that runs before onReady silently does nothing. The mistake people make is writing a query at the top level of the file and wondering why the list is empty: the page has not finished loading, so the element exists but the data has not arrived.""",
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
   "body": r"""Backend code lives in the backend folder and comes in two shapes. A web module, a .jsw file, is a set of exported functions that page code imports and calls, and it runs on Wix's servers with full access to collections and secrets. An HTTP function, in http-functions.js, exposes URLs on the site for outside callers, which is how a payment provider webhook or a third party service reaches your code. Secrets are stored in the Secrets Manager and read with wix-secrets-backend, never in page code, because page code ships to the browser and anyone can read it. Scheduled jobs run backend functions on a timer, which is how a nightly cleanup or a digest email works. The constraints are real: each request has a timeout, the runtime is Node with a fixed set of supported packages, and there is no long running process, so anything that needs to run for minutes has to be split into jobs. The rule is simple: page code is public because it ships to the browser, so anything that carries a key, a privileged query or a rule that must hold runs in a backend module and the page calls it. The mistake people make is putting a secret in a backend module but exposing the module's response unfiltered, which leaks the privileged data the module was protecting rather than the key.""",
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
export async function nightlyCleanup() {
    const cutoff = new Date(Date.now() - 30 * 24 * 60 * 60 * 1000);
    const stale = await members.query().lt('invited', cutoff).eq('active', false).limit(100).find();
    for (const item of stale.items) await members.remove(item._id);
    return { removed: stale.items.length };
}""",
   "lang": "js"},
  {"name": "Wix Data: collections, queries and permissions",
   "body": r"""A collection is a table: fields with types, optional indexes, and permissions that decide who can read, create, update and delete. There are two ways to use it, and mixing them carelessly is a classic source of confusion. A dataset is the editor's binding: you drop one on a page, connect elements to it, and it handles paging and filtering with no code. The wix-data API is code: queries with filters, sorting, limits and counts, usable from page code or backend. Datasets are fast to build and awkward to control; the API is explicit and easy to reason about. The limits that matter are that a query returns at most a page of results at a time, so anything that needs all records must loop, and that permissions are enforced on the server, so a page code query as an anonymous visitor only sees what the collection allows that visitor to see. The habit that avoids most of the pain is to design the collection as if it were a table in a real database: typed fields, an indexed field for the lookup you will do most, and permissions that match who is allowed to read it rather than what the page needs. The mistake people make is testing a query as an admin, then shipping it to visitors who are blocked by the collection permission the admin session bypassed.""",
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
   "body": r"""The platform handles hosting and image resizing, so the weight you control is the weight you add: images uploaded far larger than they display, several fonts in several weights, third party apps that inject their own scripts, and hidden elements that still load. Apps are the big one on Wix because they are easy to add and each one is a script you did not write, often with its own fonts and images. The measurement discipline is the same as on any site: load the published page on a throttled phone profile, sort requests by size, and read the largest contentful paint element. On Wix the fixes are usually cropping and compressing the hero image, reducing fonts to the two the design uses, removing an app nobody uses, and turning off animations that run on scroll across a long page. The measurement that decides the work is the network panel on a throttled 4G profile: the hero image, the app scripts and the fonts usually account for most of the bytes, and the platform bundle is rarely the problem. The mistake people make is adding another app to fix a feature, which adds a script to every page, and then wondering why the page got slower after the fix.""",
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
   "body": r"""Wix renders pages on the server for crawlers, which removes the single biggest SEO objection to a builder, and it gives you the fields that matter: page title, description, slug, social image, and per item fields for blog posts and products. What it does not do is write them for you. The failures are mundane: every page shipping the site name as its title, product pages with duplicate descriptions, a slug changed without a redirect, and structured data left to the default when the page is a local business or an article. The other half is content structure: one heading per page, real text rather than text baked into an image, alt text on every meaningful image, and internal links. A hosted platform makes the technical part easy and leaves the editorial part, which is where most of the ranking actually comes from. What you control is real and enough: per page title and description, the heading structure, the image alt text, a slug that matches the content, structured data where the platform supports it, and a sitemap that reflects the pages you want indexed. The mistake people make is optimising a page that should not be indexed at all, or letting a filter or a member page be crawlable and then competing with the page that matters.""",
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
   "body": r"""Wix Stores, Wix Bookings, Wix Members and the checkout are platform features with settings rather than code. You configure products, variants, shipping, taxes, discounts and member roles, and you accept that the checkout flow and its markup are not yours to change. Velo can read and write store data and react to orders, which covers a surprising amount: a custom order confirmation, a members area that filters content by role, a booking flow with extra questions. Where it stops is a checkout that needs its own steps, a payment flow with custom logic at the moment of capture, or a data model that needs real relations and reporting. Those are the signals to move to a platform with an API, or to keep Wix for the marketing site and put the transaction somewhere else. The judgement is about what the business will need in two years: a catalogue with a few products, members-only content and a checkout is well served, while a custom pricing engine, a warehouse integration and a multi-currency contract flow is not. The mistake people make is discovering the ceiling after launch, when the content, the customers and the links are already in a platform whose checkout cannot express the next requirement.""",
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
  {"name": "Datasets, repeaters and the render loop",
   "body": r"""Two things connect a collection to the screen. A dataset is the editor object: you bind an element to a field, it loads a page of items, and you filter it with setFilter. A repeater is the list: you set its data, then fill each item in onItemReady, which runs once per item and is where the element ids inside the repeater exist. The trap is that both are asynchronous and neither is instant. Reading the repeater data before the dataset is ready gives you an empty array, and writing to an element outside onItemReady targets the template rather than the item. Use a dataset when a non-coder will maintain the page, and the wix-data API when the page needs logic the dataset cannot express, but never both for the same list.""",
   "code": r'''// page code: dataset for loading, repeater for rendering
$w.onReady(() => {
    $w('#teamDataset').onReady(() => {
        $w('#teamDataset').setFilter(wixData.filter().eq('published', true));
    });
});

$w('#teamRepeater').onItemReady(($item, itemData, index) => {
    $item('#name').text = itemData.name;
    $item('#role').text = itemData.role || 'Team member';
    $item('#photo').src = itemData.photo || 'wix:image://default-avatar.png';
    $item('#card').onClick(() => {
        wixLocation.to(`/team/${itemData.slug}`);
    });
});''',
   "lang": "js"},
  {"name": "URLs: dynamic pages, the router, and links that stay stable",
   "body": r"""A dynamic page is generated from a collection: the editor picks the collection, the URL pattern, and which fields appear, and every item gets its own address with its own title and description. That is the right tool for anything shaped like a catalogue. The router is the tool for addresses that are not one row: a filtered listing, a nested path, a redirect from an old URL. Both matter for the same reason. The address is the part you cannot change later, because it is in links, ads and search results. Decide the pattern before launch, keep the item id out of the visible path, and add a redirect from the old pattern rather than letting it return a 404.""",
   "code": r'''// routers.js: the prefix "team" catches every path under /team/ first
import { ok, notFound, redirect } from 'wix-router';
import wixData from 'wix-data';

export async function team_Router(request) {
    const { path } = request;                     // the part after /team/
    if (path.length === 0) {
        return ok('team-list', { items: await wixData.query('Team').limit(100).find() });
    }
    const slug = path[0];
    const found = await wixData.query('Team').eq('slug', slug).find();
    if (found.items.length === 0) return notFound();
    return ok('team-item', { item: found.items[0] });
}

// and an old address keeps working instead of returning a 404
export function team_Sitemap(request) {
    return redirect('https://example.com/our-team', 301);
}''',
   "lang": "js"},
  {"name": "Lifecycle: what runs when, and in which scope",
   "body": r"""Page code runs in the browser, once the page is in the DOM, and $w.onReady is the point where elements exist. Site code runs on every page, which makes it the place for the navbar and the cart badge and the wrong place for page logic, because it loads everywhere. Backend modules run on the server, one call at a time, with the caller waiting. The ordering surprises people: a dataset loads after onReady, an element inside a repeater does not exist until onItemReady, and a lightbox opened from page code has its own onReady that runs after the open. If you find yourself adding setTimeout to fix an ordering problem, the code is in the wrong hook, and the delay will be too short on a slow phone.""",
   "code": r'''// site code (masterPage.js): runs on every page, so keep it small
$w.onReady(() => {
    const cart = JSON.parse(localStorage.getItem('cart') || '[]');
    $w('#cartCount').text = String(cart.length);
});

// page code: runs after the page's own elements exist
$w.onReady(async () => {
    const { items } = await wixData.query('Products').eq('featured', true).limit(3).find();
    $w('#featuredRepeater').data = items;         // onItemReady fills each card
});

// a lightbox has its own lifecycle: its elements are not in the page's DOM
$w('#openCart').onClick(() => wixWindow.openLightbox('Cart'));''',
   "lang": "js"},
  {"name": "Debugging: preview, live, console and the site logs",
   "body": r"""Wix gives you three places to look and they are not the same. Preview runs your site against a sandbox copy of the data, so a query that returns nothing in preview is a query problem, while a query that returns nothing only on the live site is usually a permissions or a published-data problem. The browser console shows page code errors and the calls that failed, which is where a rejected backend promise appears. Site Monitoring in the dashboard keeps the backend logs: which function ran, what it returned, and the stack when it threw. The mistake is testing only in preview, because preview bypasses the permission model that the live site enforces.""",
   "code": r'''// wrap the call so the console names the step that failed, not just the promise
import { invite } from 'backend/members.jsw';

$w('#inviteButton').onClick(async () => {
    $w('#status').text = 'Sending';
    try {
        const result = await invite($w('#email').value);
        $w('#status').text = result.ok ? 'Invited' : result.reason;
    } catch (err) {
        console.error('invite failed', err);        // appears in the browser console
        $w('#status').text = 'Something went wrong, try again.';
    }
});''',
   "lang": "js"},
  {"name": "Collection permissions, roles and who the code runs as",
   "body": r"""Every collection has read and write permissions at collection level: anyone, members, or admin, with custom rules per item as the finer option. Page code runs as the visitor, so those rules apply to it, which is why a page that worked for you fails for a logged-out visitor. Backend code can elevate with suppressAuth, and that is the whole reason to move a query to the backend: not to hide it, but to decide the rule yourself and check the role first. Members and roles come from Wix Members, and a role is the right place for a rule like only staff can see unpublished items, because a permission checked in page code can be skipped by anyone with the console open.""",
   "code": r'''// backend/staff.jsw: the only place that may read drafts
import { roles } from 'wix-members-backend';
import wixData from 'wix-data';

export async function draftArticles(memberId) {
    const memberRoles = await roles.listRoles(memberId);      // the caller's roles
    const isStaff = memberRoles.some((r) => r.name === 'Staff');
    if (!isStaff) return { ok: false, reason: 'not staff' };

    const result = await wixData.query('Articles')
        .eq('published', false)
        .find({ suppressAuth: true });                        // backend only
    return { ok: true, items: result.items };
}''',
   "lang": "js"},
  {"name": "Automations, forms and the parts you should not build",
   "body": r"""A surprising share of a small site is plumbing that already exists: a form submission that emails the owner, an order that creates a task in a sheet, a welcome email on signup. Wix Automations covers those with a trigger and an action, no code, and it keeps working when the site is rebuilt. The judgement is where the boundary sits. An automation is right for a notification, a handoff or a reminder, and wrong for anything that must be transactional, ordered or audited, because you cannot test it, version it or read its logs the way you can a backend function. The interview answer says which one you would build and why, rather than refusing the platform.""",
   "code": r'''// when the automation is not enough, the collection event is still the trigger:
// this runs after an item is inserted into Submissions
import wixData from 'wix-data';
import { fetch } from 'wix-fetch';

export async function submissions_afterInsert(item, context) {
    const res = await fetch('https://hooks.example.com/new-lead', {
        method: 'post',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: item._id, email: item.email, source: 'site-form' }),
    });
    if (!res.ok) {
        console.error('lead handoff failed', res.status, item._id);   // in Site Monitoring
    }
    return item;                                                      // must return the item
}''',
   "lang": "js"},
  {"name": "Plan limits: the quotas that become incidents",
   "body": r"""A hosted platform has limits that are not in your code and do arrive in production: media storage, bandwidth, the number of apps a plan allows, form submission storage, and the row limits of the data quota. The pattern of failure is always the same. The site works, a campaign drives traffic, then images stop loading or forms stop saving, and nobody changed anything. Know the plan the client is on before you build, put large media on a CDN or a video host rather than in the site media manager, and check the quota page in the dashboard during the first busy week. It is also the honest input to the is Wix right conversation: a plan that fits today may not fit after the launch the client is planning.""",
   "code": r'''// keep the heavy media off the platform's storage: link it, do not upload it
$w('#heroVideo').src = 'https://cdn.example.com/hero-1080.mp4';

// and measure what the page really pulls before blaming the platform
const started = Date.now();
$w.onReady(() => {
    const ms = Date.now() - started;
    if (ms > 2500) console.warn(`page ready in ${ms}ms, check the media weight`);
});''',
   "lang": "js"},
  {"name": "Headless Wix: your front end, their back end",
   "body": r"""Wix can be the back end for a site you build elsewhere: content, products, members and orders stay in Wix, and your own React or Next front end reads them through the SDK with an API key or an OAuth app. That gives you the editor and the commerce plumbing without the page builder, which is the right trade when a client needs a custom front end and a team that will keep updating content. The costs are real: you own hosting, routing, SEO metadata and caching, and every Wix feature you use through the API has to be wired by hand. Use it when the front end is the product. Do not use it to escape a layout problem, because the layout problem is cheaper to fix in the editor.""",
   "code": r'''// your own app, talking to the Wix back end
import { createClient, ApiKeyStrategy } from '@wix/sdk';
import { items } from '@wix/data';

const wixClient = createClient({
    modules: { items },
    auth: ApiKeyStrategy({
        siteId: process.env.WIX_SITE_ID,
        apiKey: process.env.WIX_API_KEY,        // server side only, never in the browser
    }),
});

export async function getProducts() {
    const { items: rows } = await wixClient.items
        .query('Products')
        .eq('published', true)
        .limit(50)
        .find();
    return rows;
}''',
   "lang": "js"},
 
  {"name": "Custom elements and iframes: extending past the editor",
   "body": r"""When the editor cannot express something, Wix gives you two escape hatches with different costs. An HTML component is an iframe: you write your own HTML, CSS and JavaScript, and it talks to the page through postMessage, which means it is isolated from the page's styles and also invisible to its SEO and its accessibility tree. A custom element is your own web component placed on the page, with the Velo API available to it, so it can read the page's data and be styled with the site's tokens. Reach for the custom element when the widget belongs to the page, and the iframe when it is genuinely a separate application, such as a map, a player or a booking flow from another vendor.""",
   "code": r'''// page code: talk to an HTML component (an iframe) with postMessage
import wixWindow from 'wix-window';

$w.onReady(() => {
    const widget = $w('#bookingWidget');

    widget.onMessage((event) => {
        const msg = event.data;                 // anything the iframe chose to send
        if (msg.type === 'slot-chosen') {
            $w('#chosenSlot').text = msg.slot;
        }
    });

    widget.postMessage({ type: 'init', locationId: 'bandra', locale: 'en-IN' });
});

// and inside the iframe's own document
// window.parent.postMessage({ type: 'slot-chosen', slot: '2027-01-04 11:00' }, '*');
// window.addEventListener('message', (e) => { if (e.data.type === 'init') init(e.data); });''',
   "lang": "js"},
  {"name": "External APIs, integrations and analytics",
   "body": r"""Most integrations on a Wix site are the same three moves: read something from another service, write something to it, and record that it happened. The read and the write belong in a backend module, because they carry a key and because the response has to be filtered before it reaches the page. The recording is analytics, and it is where the data quietly goes missing: an event fired before consent, a custom event with a name nobody queries, a conversion counted twice because the thank-you page can be refreshed. Decide the event names and their parameters before launch, fire them from one place, and check them in the analytics debug view rather than assuming they arrived.""",
   "code": r'''// backend/rates.jsw: the key stays here, the page gets a filtered result
import { fetch } from 'wix-fetch';
import { getSecret } from 'wix-secrets-backend';

export async function latestRate(currency) {
    const key = await getSecret('RATES_API_KEY');
    const res = await fetch(`https://api.example.com/rates/${currency}`, {
        method: 'get',
        headers: { Authorization: `Bearer ${key}` },
    });
    if (!res.ok) return { ok: false, status: res.status };

    const body = await res.json();
    return { ok: true, rate: body.rate, asOf: body.timestamp };   // not the whole payload
}

// page code: one place that records the event, with the parameters you will query
function track(name, params) {
    if (!globalThis.dataLayer) globalThis.dataLayer = [];
    globalThis.dataLayer.push({ event: name, ...params });
}

$w('#enquiryForm').onSubmit(() => {
    track('enquiry_submitted', { form: 'contact', location: 'bandra' });
});''',
   "lang": "js"},
  {"name": "Multilingual: one site, several languages",
   "body": r"""A second language is not a second site. Wix Multilingual keeps one site with a locale per language: the page structure is shared, the text is translated, and the URLs get a locale prefix that search engines can index separately, with the language links between them generated for you. What multilingual does not do is translate your collection content, so a catalogue needs either a field per locale or a separate collection per locale, and that decision is the one to make before the first product is entered. The mistake people make is duplicating pages per language, which doubles the maintenance and splits the ranking between two pages that say the same thing.""",
   "code": r'''import wixData from 'wix-data';
import wixWindow from 'wix-window';

// a collection that carries both locales, with a helper that never returns undefined
function localised(item, locale) {
    const value = locale === 'hi' ? item.titleHi : item.titleEn;
    return value && value.trim() ? value : item.titleEn;      // fall back, never blank
}

$w.onReady(async () => {
    const locale = wixWindow.locale;                          // 'en' or 'hi'
    const { items } = await wixData.query('Products').limit(20).find();

    $w('#productRepeater').data = items.map((item) => ({
        ...item,
        displayTitle: localised(item, locale),
    }));
});''',
   "lang": "js"},
  {"name": "Accessibility on a visual builder",
   "body": r"""A site built by dragging is as accessible as the person who dragged it, and the failures are predictable: an image with no alt text, a button that is a styled box with no keyboard focus, a form whose labels are placeholders, a carousel that moves on its own. Most of the fixes are properties, not code: alt text on every meaningful image, a focus state on every interactive element, contrast checked against the real background, headings used in order. The rest is Velo: an aria label where the visual text is an icon, and a focus order that matches the reading order. Then test it the way a person would, with a keyboard only and a screen reader, because that finds the ones the checklist misses.""",
   "code": r'''$w.onReady(() => {
    // alt text is content, not a property to leave empty
    $w('#heroImage').alt = 'The Bandra atelier entrance at dusk';

    // an icon button has no text, so it needs a label of its own
    $w('#closeButton').accessibility.ariaLabel = 'Close the gallery';
    $w('#closeButton').accessibility.ariaHasPopup = 'dialog';

    // a decorative divider should be skipped rather than announced
    $w('#divider').accessibility.hidden = true;

    // and the carousel should not move on its own
    $w('#gallery').autoplay = false;
});''',
   "lang": "js"},],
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
import { members } from 'wix-data';

export async function invite(email) {
    const exists = await members.query().eq('email', email).find();
    if (exists.items.length) return { ok: false, reason: 'already a member' };
    await members.insert({ email, active: false, invited: new Date() });
    return { ok: true };
}"""},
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
     "code": r"""// what the network panel showed, heaviest first
// 2.4 MB  hero image, 4000px wide, displayed at 900px
// 380 KB  three app scripts from static.parastorage.com
// 210 KB  platform bundle from cdn.wix.com
// 140 KB  two font families, five weights
//  90 KB  two more apps loading on the same page"""},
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
const key = 'sk_live_example_key_do_not_use';   // shipped to every visitor's browser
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
  {"q": "How does data get from a collection to a repeater?",
   "a": r"""The dataset loads a page of items and the repeater renders them: I set the repeater data or bind it in the editor, then fill each card in onItemReady, because the elements inside a repeater item only exist there. If the list needs logic the dataset cannot express I skip the dataset and use the wix-data API, set the repeater data myself, and never run both against the same list."""},
  {"q": "How would you give every product its own clean URL and make it findable?",
   "a": r"""A dynamic page on the Products collection with a pattern like /products/{slug}, so each item has a real address with its own title, description and image. The router is for addresses that are not one row, like a filtered listing, and for redirecting an old pattern with a 301. I decide the pattern before launch because the URL ends up in links and search results, and it is the one thing that is expensive to change later."""},
  {"q": "Your page code reads the dataset before it is ready. What do you do?",
   "a": r"""Move the read inside the dataset onReady callback rather than adding a delay. onReady fires when the dataset has loaded, and a setTimeout is a guess that fails on a slow phone. If the code needs an element inside a repeater, it belongs in onItemReady, which runs per item after that item exists."""},
  {"q": "A form works in preview and fails on the live site. Where do you look?",
   "a": r"""Permissions first, because preview runs against a sandbox and often with my own admin session, so a collection rule that blocks a logged-out visitor does not show up there. Then the browser console for the rejected promise, then Site Monitoring for the backend function and its error. The fix is usually a backend function that checks the role and suppresses auth deliberately, not a looser collection rule."""},
  {"q": "How do collection permissions interact with page code?",
   "a": r"""Page code runs as the visitor, so the collection rules apply to it, which is why a query that works for me fails for a visitor. Backend code can bypass them with suppressAuth, and that is the reason to move a query there: not to hide it, but to check the member role myself and then decide. A permission enforced only in page code is not enforced, because the console is open."""},
  {"q": "What do you use automations for instead of code?",
   "a": r"""Notifications, handoffs and reminders: email the owner on a form submission, create a task when an order is paid, send a welcome message on signup. They are maintained outside the code and survive a rebuild. I would not use one for anything transactional, ordered or audited, because I cannot test it or read its logs the way I can a backend function."""},
  {"q": "What plan limits turn into production incidents?",
   "a": r"""Media storage, bandwidth, app slots, form submission storage and the data quota. The failure looks the same every time: nothing changed in the code, a campaign drives traffic, and images stop loading or forms stop saving. So I check the client plan before building, keep large media on a CDN or a video host instead of the site media manager, and watch the quota page through the first busy week."""},
  {"q": "When would you use Wix headless with your own front end?",
   "a": r"""When the front end is the product: a custom React or Next app that needs Wix for content, products, members and orders, with a team that will keep updating content in the editor. I take on hosting, routing, SEO metadata and caching, and every feature has to be wired through the API by hand. It is not a way out of a layout problem, which is cheaper to fix in the editor."""},
 
  {"q": "When would you put a widget in an iframe rather than build it with Velo?",
   "a": r"""When the widget is genuinely a separate application, such as a map, a player or a vendor's booking flow, because the iframe isolates its styles and its scripts from the page. The costs are that it is invisible to the page's SEO and its accessibility tree, and the only way it talks is postMessage. If the widget belongs to the page, reads its data and should be styled with its tokens, a custom element is the better fit."""},
  {"q": "Where does a third-party API call belong, and how do you know the analytics fired?",
   "a": r"""The call belongs in a backend module, because it carries a key and its response has to be filtered before the page sees it. The analytics are the part that silently fails, so I fix the event names and parameters before launch, fire them from one function, and check them in the analytics debug view rather than assuming. A conversion counted twice because a thank-you page can be refreshed is the classic version."""},
  {"q": "A client wants the site in two languages. What decides the build?",
   "a": r"""Whether the content lives in a collection. Wix Multilingual handles the page text, the locale URLs and the language links, but it does not translate collection content, so the decision is a field per locale or a collection per locale, made before the first product is entered. Duplicating pages per language is the thing to avoid, because it doubles the maintenance and splits the ranking."""},
  {"q": "How do you check a visual-builder site is accessible?",
   "a": r"""Properties first: alt text on every meaningful image, a focus state on every interactive element, contrast against the real background, headings in order. Then Velo for the parts a property cannot express, an aria label on an icon button and a focus order that matches reading order. Then the test that finds what the checklist misses: keyboard only, and a screen reader on the enquiry form."""},],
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

INTERVIEW_KINDS = ['fundamentals', 'practical', 'practical', 'practical', 'debugging', 'practical', 'system design', 'practical', 'practical', 'system design', 'practical', 'practical', 'debugging', 'debugging', 'fundamentals', 'practical', 'practical', 'system design', 'practical', 'practical', 'practical', 'practical']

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
