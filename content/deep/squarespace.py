# -*- coding: utf-8 -*-
"""Deep page: Squarespace."""

from diagrams import chain, steps

PAGE = {
 "title": "Squarespace",
 "standfirst": "Squarespace is a hosted website builder: templates, a visual editor, commerce, blogging and hosting in one subscription. The skill is not learning a language, it is knowing what the platform will not let you change, and getting the last ten percent of a design out of it without fighting the tool.",
 "what": {
  "plain": "Squarespace hosts and renders your site. You pick a template, edit pages in a browser with a drag and drop editor, and add content through structured blocks: text, image, gallery, form, product, code. There is no server, no theme files and no build step. You can extend it with custom CSS, HTML and JavaScript in defined places, and you can connect a domain, take payments through Squarespace commerce, and run a blog. Version 7.1 is the current platform, and it changed the model: one template family with sections that can be rearranged, rather than a fixed template you are stuck inside.",
  "picture": "A designer finishes a site, the client duplicates a section to add a new service, and the custom styling on one heading disappears. The CSS targeted an id that Squarespace generated for the original block, and the copy has a new one. Nothing is broken and nothing errors: the rule simply no longer matches.",
  "aside": "Squarespace is the right answer when the site is a marketing site, a portfolio, a blog or a small shop and nobody on the team wants to run a server. It is the wrong answer when you need custom checkout logic, a bespoke content model, or control of the HTML.",
 },
 "why": {
  "problem": "Most small businesses and freelancers need a site that looks good, loads fast and can be edited by someone who is not a developer. Squarespace sells exactly that, so the platform shows up in agency work constantly: build it, hand it over, and support it afterwards. The work is a mix of design, information architecture, a little CSS, DNS and commerce configuration, and knowing which requests are impossible before you promise them.",
  "before": "The alternative used to be WordPress on a host you maintain, or a custom build. WordPress gives control and costs maintenance: updates, plugins, security, backups, and a page builder that slowly degrades. Squarespace trades that control for a fixed, managed platform with a monthly fee, and the trade is usually worth it for sites that are content rather than application.",
  "aside": "The honest limits: you cannot change the checkout, you cannot run server side code, and you cannot take the design with you if you leave. Knowing those three before a project starts is most of the job.",
 },
 "concepts": [
  {"name": "What Squarespace is, and the three limits that decide a project",
   "body": "Squarespace is software as a service for websites. You rent the platform: hosting, SSL, a CDN, the editor, the templates, commerce and email campaigns in one bill. You do not get file system access, a database, or the ability to run server side code. Three limits decide most projects. First, the checkout: Squarespace commerce handles products, variants, taxes, shipping and payments, and its checkout flow is not customisable beyond the settings it exposes, so a business with unusual checkout requirements is on the wrong platform. Second, content structure: pages are built from blocks and collections, and while a blog or a product catalogue is well modelled, a genuinely custom data model is not available. Third, portability: you can export blog and page content as XML, but the design, the styles and the structure do not come with it, so leaving means rebuilding. None of these are flaws, they are the terms of the trade, and a project that starts knowing them does not end in a difficult conversation.",
   "code": r"""/* what you can change, and where it lives */
Design > Custom CSS          per site CSS, applied to every page
Settings > Advanced > Code Injection   header and footer HTML, on plans that allow it
Page > block > Code          an HTML or JavaScript block inside one page
Commerce > Products          product, tax, shipping and checkout settings

/* what you cannot change */
// checkout flow and its markup
// server side code of any kind
// the template's HTML structure or its rendering
// the design, on export: only content leaves

/* before promising a feature, check which of the three it touches */
// custom checkout logic -> not possible on Squarespace
// custom content model -> a different platform
// pixel perfect bespoke layout -> possible, at a cost in CSS""",
   "lang": "css"},
  {"name": "7.1 templates, sections and site structure",
   "body": "In 7.1 a template is a starting arrangement of styles and demo content rather than a locked theme, and switching templates keeps your content. Pages are either standalone pages built from sections, or collections: blog, events, portfolio, store, and each collection has its own item structure and URL pattern. A section is a horizontal band that holds blocks, and sections can be saved and reused across pages, which is how a consistent site is built without repeating work. Navigation is a tree you edit separately from the pages themselves, so a page can exist without being in the menu, which is how landing pages and hidden pages are done. Two structural decisions matter early: the URL structure, because changing slugs later breaks links and needs redirects, and whether content lives on pages or in a collection, because a collection gives you tags, categories, feeds and item pages for free while pages do not.",
   "code": r"""/* a typical 7.1 site structure */
Home                      one page, sections: hero, services, testimonial, cta
About                     standalone page
Services                  standalone page, or a portfolio collection if each has its own page
Journal                   blog collection: item URLs /journal/slug, tags, RSS, categories
Shop                      store collection: product pages, categories, checkout
Contact                   standalone page with a form block
/landing-offer            hidden page, not in navigation, used for a campaign

/* section reuse: build once, save, add to other pages */
// hover a section > save section > add it from the section library
// edits to a saved section do not propagate: it is a copy, not a component

/* navigation is separate from pages */
// Pages panel > Not Linked: pages that exist but are not in the menu""",
   "lang": "bash"},
  {"name": "Fluid Engine and the separate mobile layout",
   "body": "Fluid Engine is the current section editor: a grid where blocks are placed on a coordinate grid and can overlap, rather than stacked in rows. It gives design freedom and it introduces the platform's most common surprise, which is that the mobile layout is edited separately from the desktop layout. Move a block on desktop and the phone view does not follow: you edit both, and a section that looks right on a laptop can be a pile of overlapping blocks on a phone until someone checks. The practical rules are to build desktop first, then open the mobile preview and fix the order and spacing there, to avoid absolute positioning tricks that only work at one width, and to check the middle widths, tablet in particular, because the grid collapses at breakpoints you do not control. Fluid Engine sections and classic sections can coexist on a site, which is why two sections can behave completely differently.",
   "code": r"""/* the workflow that avoids the mobile surprise */
1. build the section on desktop
2. click the mobile preview icon in the section editor
3. rearrange blocks for the phone grid, check order and gaps
4. check tablet width in the browser, not just phone and desktop
5. add the section to the saved library only after both layouts are right

/* what goes wrong */
// block dragged to overlap a heading on desktop: fine at 1440px,
// overlapping text at 768px, stacked out of order at 390px
// absolute positioned decorative element: correct on one width only
// image block with a fixed height: crops the subject on narrow screens

/* the CSS that helps: constrain the content, not the blocks */
.section-border, .content-wrapper { max-width: 1200px; margin-inline: auto; }""",
   "lang": "css"},

  {"name": "Custom CSS: selectors, block ids and specificity",
   "body": "Custom CSS lives in Design > Custom CSS and applies across the site after the template's own styles, which is why a plain selector often wins without any important flag. The selectors you can rely on are the semantic ones: section classes, block types such as .sqs-block-image, collection classes, and the ids that Squarespace generates for each block, which look like #block-yui_3_17_2_1_1699999999999_12345. Those generated ids are the trap: they are unique per block, they change when a block is duplicated, and they change again when content is imported or a page is rebuilt. CSS written against them breaks silently on the copy, which is the single most common support call on a Squarespace site. Write against structure and block type where you can, add a custom class through the block's settings when you need to target one block deliberately, and use the browser's inspector to confirm the selector before writing the rule.",
   "code": r"""/* fragile: the id belongs to this one block and changes on duplicate */
#block-yui_3_17_2_1_1699999999999_12345 h2 { letter-spacing: -0.02em; }

/* durable: target the block type inside a section, or use a custom class */
.section-border h2 { letter-spacing: -0.02em; }
.sqs-block-image .image-caption p { font-size: 0.875rem; opacity: 0.8; }

/* deliberate targeting: add a class in the block settings, then style it */
.brand-eyebrow { text-transform: uppercase; letter-spacing: 0.12em; font-size: 0.75rem; }

/* the tokens worth setting once, instead of styling every block */
:root {
  --brand-ink: #14161a;
  --brand-accent: #2563eb;
  --radius: 10px;
}
h1, h2, h3 { color: var(--brand-ink); }
.sqs-button-element--primary { background: var(--brand-accent); border-radius: var(--radius); }""",
   "lang": "css"},
  {"name": "Code injection, HTML blocks, and what the plan allows",
   "body": "There are three places for code and they are not interchangeable. Code injection in Settings > Advanced puts HTML in the head or the footer of every page, which is where analytics, verification tags, structured data and site wide scripts go; on current plans it requires the Business plan or above, and on a Personal plan the panel is visible but inert, which is a quiet source of the classic nothing happened. An HTML block or a code block inside a page runs in the page body, which is right for an embed, a widget or a one page script. Custom CSS is a separate panel and applies to the whole site. The rules that matter are that injected JavaScript runs on every page whether or not that page needs it, that scripts in the header run before the DOM exists so anything touching elements needs a load or DOMContentLoaded listener, and that anything injected is your responsibility to keep working when the platform changes.",
   "code": r"""<!-- Settings > Advanced > Code Injection > HEADER -->
<!-- site wide, runs before the page renders -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-XXXXXXX"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){ dataLayer.push(arguments); }
  gtag('js', new Date());
  gtag('config', 'G-XXXXXXX');
</script>

<!-- FOOTER: after the DOM, the safer place for DOM work -->
<script>
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('a[href^="mailto:"]').forEach(function (a) {
      a.setAttribute('rel', 'noopener');
    });
  });
</script>

<!-- a page level embed: HTML block, not code injection -->
<div class="custom-widget" data-widget="pricing"></div>
<script src="https://example.com/widget.js" defer></script>

<!-- the plan gate: Personal plan shows the panel, code does nothing -->
<!-- Business plan and above: code injection is live -->""",
   "lang": "html"},
  {"name": "Commerce, forms and the checkout you do not control",
   "body": "Squarespace commerce covers physical and digital products, variants, categories, discounts, taxes, shipping profiles and a checkout that handles payment. The store collection gives each product its own page and URL, and product blocks and summary blocks let products appear outside the store. The limit to state plainly to a client is that the checkout is Squarespace's: you can set the fields it exposes, the emails it sends and the payment processors it supports, and you cannot add a step, change the markup, or run logic at the moment of payment. Forms are similar: a form block collects submissions, stores them, can email a notification and can post to a third party through code, but there is no server side validation and no custom database. That is fine for a contact form and a normal product catalogue, and it is the point at which a project should move to a platform with an API.",
   "code": r"""/* the store, configured rather than coded */
Commerce > Products        product, variants, SKU, weight, dimensions
Commerce > Shipping        profiles by region and weight, or flat and free
Commerce > Taxes           regional tax rules, or a connected tax service
Commerce > Discounts       codes and automatic discounts
Commerce > Checkout        the fields and messages the platform exposes

/* forms: what you get, and where it stops */
// form block > storage: submissions in the panel, email notifications
// post to a third party: a code block or a webhook style integration
// no server side validation, no conditional fields, no custom database

/* the decision line */
// a catalogue and a normal checkout: Squarespace is fine
// a quote builder, a subscription with custom rules, a member area with
// its own logic: an API platform, not this one""",
   "lang": "bash"},
  {"name": "Speed, images and the SEO that is already done for you",
   "body": "Squarespace handles the boring half of performance and SEO: hosting on a CDN, SSL, canonical tags, sitemaps, page titles and descriptions from the page settings, structured data for blog posts and products, and image resizing on upload. What it does not fix is what you put on the page. A full width hero image uploaded at 4000 pixels wide is still a large download on a phone, several fonts in several weights still cost time, and a dozen third party scripts in code injection still block the main thread. The levers you actually have are image dimensions and crop at the right aspect ratio, fewer fonts, deferring anything injected, and removing blocks rather than hiding them. On SEO, the fields that matter are the page title, the meta description, the social image, and clean slugs, plus redirects when a slug changes, because the platform will not invent them for you and a changed URL is a 404 to every link already out there.",
   "code": r"""/* the checks worth running on any Squarespace site */
// 1. image weight: view the largest image in the network panel on a phone
//    a hero should be sized for the display width, not the camera width
// 2. fonts: one or two families, two or three weights, no more
// 3. injected scripts: defer or async, and remove what nobody uses
// 4. hidden blocks: delete them, display:none still ships the asset

/* page level SEO fields, per page */
// Page settings > SEO: title, description, social share image, slug
// Blog post settings: same fields per item, plus tags and categories

/* redirects, needed the moment a slug changes */
Settings > Advanced > URL Mappings
/old-service -> /services 301
/journal/old-post -> /journal/new-post 301

/* what the platform already does */
// sitemap.xml, robots.txt, canonical tags, SSL, CDN, image resizing""",
   "lang": "bash"},
  {"name": "Multi-language: what the platform does and what you build",
   "body": "Squarespace has a site language setting, and it is important to know exactly what it does: it translates the platform's own interface strings, so buttons, form labels, error messages and the cart read in that language. It does not translate your content, and it does not give you a second version of a page. Content in more than one language is therefore a build, and there are three patterns. One site per language, on a subdomain or a subdirectory, which is the most control and the most work, because every page exists twice and both have to be maintained. One site with duplicated pages, using the language prefix in the slug and a language switcher that links between the pairs, which keeps hosting and design in one place but leaves navigation and SEO to you. Or a translation proxy such as Weglot, which rewrites the page in the browser and manages the translations, at a monthly cost and with the usual caveats of anything injected. Whichever you choose, the SEO details are not optional: an hreflang tag per language version, a translated title and description, and a language switcher that a crawler can follow as a link rather than a JavaScript toggle.",
   "code": r"""/* what the setting does, and where it is */
Settings > Language > Site Language
// translates the platform's interface strings: buttons, form labels, cart, errors
// does not translate a single word of your content

/* pattern 1: one site per language */
// example.com        (English)
// de.example.com     (German)  -- a second subscription or a second site
// the most control, the most maintenance: two of everything

/* pattern 2: duplicated pages on one site */
// /services          and  /de/services
// a language switcher that links between the pair, as a real anchor:
<a href="/de/services" hreflang="de" lang="de">Deutsch</a>

/* the hreflang block, in code injection HEADER, on every page of every language */
<link rel="alternate" hreflang="en" href="https://example.com/services" />
<link rel="alternate" hreflang="de" href="https://example.com/de/services" />
<link rel="alternate" hreflang="x-default" href="https://example.com/services" />

/* pattern 3: a translation proxy */
// a script in code injection rewrites the page in the browser
// translations are managed in the service, not in Squarespace
// cost: a subscription, and a page that depends on a third party script""",
   "lang": "html"},
  {"name": "Accessibility: the parts the editor lets you get wrong",
   "body": "A Squarespace site inherits a lot of accessibility for free and can still fail an audit in an afternoon, because the editor makes the wrong choice the easy one. The five failures that come up again and again. Colour contrast, because the palette is chosen by eye and a light grey body text on white passes the preview and fails the ratio. Heading levels, because the heading block lets you pick a size and the level at the same time, and a page that starts at heading 3 is a page with no outline. Alt text, because the image block has the field and it is usually left empty or filled with the filename. Focus states, because custom CSS removes the outline to make buttons look cleaner and removes keyboard navigation with it. And visual order in Fluid Engine, because blocks are placed on a grid and read in the order they were added, so a layout that reads left to right on screen can read out of order in a screen reader. The fix for the last one is to check the tab order, not the picture.",
   "code": r"""/* 1. contrast: check the actual colours, not the palette preview */
/* body text needs 4.5:1 against its background, large text 3:1 */
:root { --brand-ink: #14161a; }        /* 15.9:1 on white: safe */
/* #999999 on white is 2.8:1: fails for body text */

/* 2. headings: the level is structure, the size is a style choice */
/* one h1 per page, then h2 for sections, h3 inside them, never skip */
h3.sqs-block-heading { font-size: 1.125rem; }   /* restyle, do not re-level */

/* 3. alt text: set it in the image block settings, not the filename */
/* decorative image: leave alt empty, so a screen reader skips it */

/* 4. focus: never remove the outline without replacing it */
a:focus-visible, button:focus-visible, .sqs-button-element--primary:focus-visible {
  outline: 2px solid var(--brand-accent);
  outline-offset: 2px;
}

/* 5. Fluid Engine: the DOM order is the reading order */
/* drag a block visually and check the tab order with the keyboard */
/* if the visual order and the DOM order disagree, rebuild the section */""",
   "lang": "css"},
  {"name": "Domains, DNS, email and leaving the platform",
   "body": "A domain is separate from the site. You can buy it through Squarespace, connect one you already own, or move it later, and the difference matters when the site and the mail are not on the same provider. Connecting a domain means pointing DNS records at Squarespace, either by changing nameservers or by adding the records they specify, and the part people break is mail: if the domain's MX records point at a mailbox provider, changing nameservers can take email down until those records are recreated. Buy or transfer the domain somewhere you control, keep a record of every DNS entry before changing anything, and verify mail after the change rather than the next morning. Leaving is the other half: content exports as XML for blog and pages, images can be downloaded, but the design, the styles and the structure do not transfer, so a migration is a rebuild with the content already written.",
   "code": r"""/* before touching DNS, write down what is there */
dig +short MX example.com
dig +short TXT example.com
dig +short A www.example.com

/* connecting a domain you own: either path works */
// 1. nameservers: point them at Squarespace, then recreate MX and TXT
// 2. records: keep existing nameservers, add the A and CNAME they specify
//    this is the safer path when the domain also carries email

/* after the change */
dig +short MX example.com      # mail still routed to the mailbox provider
curl -I https://example.com    # 200 and a valid certificate

/* leaving: what exports and what does not */
// exports: blog and page content as XML, commerce data as CSV
// does not export: design, CSS, section structure, navigation""",
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The custom CSS that stopped working after a section was duplicated",
   "problem": "A styled callout section is duplicated for a second service. The copy loses its styling: the heading is the wrong size, the border is gone. The original still looks right, and nothing in the CSS was edited.",
   "steps": [
    {"text": "Inspect the copy and compare its class and id attributes with the original. The block id contains a generated timestamp and sequence, and the copy has a different one.",
     "code": r"""/* the rule as written */
#block-yui_3_17_2_1_1699999999999_12345 { border-left: 3px solid #2563eb; }

/* the original */
<section id="block-yui_3_17_2_1_1699999999999_12345"> ... </section>
/* the duplicate */
<section id="block-yui_3_17_2_1_1700000000123_98765"> ... </section>"""},
    {"text": "Rewrite the rule against something stable: a custom class added to the block, or the block type inside a section wrapper.",
     "code": r"""/* add the class in the block settings, then style it */
.callout-brand { border-left: 3px solid var(--brand-accent); padding-left: 1.25rem; }
.callout-brand h3 { font-size: 1.25rem; margin-bottom: 0.25rem; }"""},
    {"text": "Apply the class to the copy as well, and check both in the browser rather than in the editor preview, which does not always reflect the published stylesheet.",
     "code": r"""// block settings > Design > custom class: callout-brand
// then on the live page: inspect the copy, confirm the rule applies"""},
    {"text": "Audit for other generated ids, because the same mistake is usually in several rules, and replace them while the context is fresh.",
     "code": r"""/* find them all in the custom CSS panel */
grep -n "#block-yui" custom-css.css
/* each one is a rule that will break on the next duplicate */"""},
   ],
   "final": "Two rules written against a generated id, replaced with one class based rule that survives duplication. On Squarespace, generated ids are for debugging, never for styling: they are unique to a block, not to a design."},
  {"title": "Code injection that did nothing at all",
   "problem": "An analytics script pasted into Code Injection produces no data. The script is correct, it works on a plain HTML page, and the panel accepted it without an error.",
   "steps": [
    {"text": "Check the plan. On current plans code injection requires Business or above, and on a Personal plan the panel still exists and still saves, but the code is not output to the page.",
     "code": r"""// the check: view source on the live site
// if the script tag is not in the HTML, it was never injected
view-source:https://example.com"""},
    {"text": "Confirm which injection area was used. Header code runs before the page exists, so a script that queries elements immediately finds nothing and fails silently in the console.",
     "code": r"""<!-- header: analytics, verification tags, anything not touching the DOM -->
<!-- footer: DOM work, or add a listener -->
<script>
  document.addEventListener('DOMContentLoaded', function () {
    // now the elements exist
  });
</script>"""},
    {"text": "Look for a script error earlier on the page that stops execution, and for a content security policy blocking the domain.",
     "code": r"""// console: blocked by CSP, or a 404 on the script URL
// check the network panel for the request: absent means not injected,
// blocked means a policy or an ad blocker"""},
    {"text": "Verify end to end rather than trusting the panel: load the live site in a private window and confirm the request appears in the network panel and the tool reports a pageview.",
     "code": r"""// private window, no extensions
// network panel filtered on the analytics domain: the request is there
// the vendor dashboard shows a realtime hit within a minute"""},
   ],
   "final": "The site was on a plan that does not output injected code. The lesson is that Squarespace's panels are not all live at every tier, and the only proof is the rendered HTML and the network request, not the saved setting."},
  {"title": "The section that looked perfect on desktop and broken on a phone",
   "problem": "A Fluid Engine section with an overlapping image and a heading looks sharp on a laptop. On a phone the heading sits behind the image and two blocks are in the wrong order.",
   "steps": [
    {"text": "Open the section's mobile preview in the editor and compare it with the phone rendering of the live page. Fluid Engine keeps a separate mobile arrangement, so the desktop positions do not carry over.",
     "code": r"""// editor: section > mobile preview icon
// live: narrow the browser window below the breakpoint, or use a phone"""},
    {"text": "Rearrange the mobile layout: order, spacing and overlaps are set per device, and a block that overlaps deliberately on desktop should usually stack on a phone.",
     "code": r"""/* what to change in the editor, not in CSS */
// 1. drag blocks into a single column order
// 2. remove the overlap between the image and the heading
// 3. reduce the section padding for the narrow width"""},
    {"text": "Check the middle widths as well. Tablet is where a two column layout collapses, and it is the width nobody tests.",
     "code": r"""/* if the tablet width still breaks, constrain the content, not the blocks */
@media (max-width: 1024px) {
  .section-border h1 { font-size: clamp(2rem, 5vw, 3rem); }
}"""},
    {"text": "Verify on real widths and record them, so the next editor does not repeat the check blind.",
     "code": r"""// 390 (phone), 768 (tablet), 1024 (small laptop), 1440 (desktop)
// screenshot each one for the handover document"""},
   ],
   "final": "Two layouts, not one that adapts. Once the mobile arrangement is treated as part of the build rather than a preview, the section holds up, and the handover notes say which widths were checked."},
  {"title": "A beautiful site that took eight seconds to load",
   "problem": "A portfolio site scores badly on a speed test. The hero is a full width photograph, three font families load in five weights, and two chat widgets are injected on every page.",
   "steps": [
    {"text": "Measure on a throttled connection with the network panel open, and sort by transfer size. The hero image is usually the answer before any other change.",
     "code": r"""// the numbers to look at
// largest contentful paint: which element, how many bytes
// total transfer size on a phone profile
// requests: fonts and third party scripts, in order"""},
    {"text": "Fix the images first: crop to the aspect ratio the section actually shows, and upload at roughly twice the display width rather than the camera's width.",
     "code": r"""/* a 1440 wide section, retina: about 2880 is the ceiling */
// a 4000px photograph scaled down by the browser still costs 4000px
// of download on a phone, and the platform's resizing is not magic"""},
    {"text": "Cut the fonts to what the design uses, and remove the injected scripts that nobody reads, rather than deferring all of them.",
     "code": r"""/* two families, three weights, loaded once */
// remove a chat widget that is not used: fewer bytes and fewer main
// thread tasks than any amount of deferring"""},
    {"text": "Re-measure and write the number down. A performance fix without a before and after is a guess that will regress next month.",
     "code": r"""// before: LCP 8.1s, 6.2MB transferred
// after:  LCP 2.3s, 1.1MB transferred
// record both in the handover, with the date and the test profile"""},
   ],
   "final": "Images, fonts and unused scripts, in that order, took the site from eight seconds to about two. The platform had already done its part: the weight was everything the site itself shipped."},
 ],
 "mistakes": [
  {"title": "Styling with the generated block id",
   "wrong": r"""#block-yui_3_17_2_1_1699999999999_12345 { border-left: 3px solid #2563eb; }""",
   "right": r""".callout-brand { border-left: 3px solid var(--brand-accent); }""",
   "why": "The id is generated per block and changes when the block is duplicated, imported or rebuilt. The rule then matches nothing and the styling silently disappears on the copy, which is the most common support call on a Squarespace site. A custom class on the block is stable and reads as intent in the stylesheet."},
  {"title": "Putting DOM code in the header injection",
   "wrong": r"""<!-- Code Injection > Header -->
<script>document.querySelector('.cta').addEventListener('click', track);</script>""",
   "right": r"""<!-- Code Injection > Footer -->
<script>
  document.addEventListener('DOMContentLoaded', function () {
    document.querySelector('.cta').addEventListener('click', track);
  });
</script>""",
   "why": "Header code runs before the body exists, so the selector returns null and the script throws or silently does nothing. It also runs on every page, which is a cost paid site wide for something one page needs. Footer injection plus a load listener is the shape that works."},
  {"title": "Assuming a panel that accepts input actually does something",
   "wrong": r"""// paste analytics into Code Injection on a Personal plan, publish, assume it works""",
   "right": r"""// confirm the plan supports code injection, then verify the tag in the
// rendered HTML and the request in the network panel on the live site""",
   "why": "Panels are not all live at every tier, and a saved setting is not a deployed script. The same applies to a feature that needs a business plan, or a block that is in an unpublished draft. The only proof is the published page, which is why the check belongs at the end of the task rather than in the middle."},
  {"title": "Building only the desktop layout",
   "wrong": r"""// arrange the Fluid Engine section on desktop, publish, done""",
   "right": r"""// arrange desktop, then the mobile preview, then check tablet width,
// then screenshot all three for the handover""",
   "why": "Fluid Engine keeps a separate mobile arrangement, so desktop positions do not carry over and a section that is perfect on a laptop can be a pile of overlapping blocks on a phone. Over half of the traffic to most of these sites is mobile, so the layout that was never checked is the one most people see."},
  {"title": "Changing a slug without a redirect",
   "wrong": r"""// rename /services to /what-we-do, publish, move on""",
   "right": r"""// Settings > Advanced > URL Mappings
/what-we-do -> /services 301   // when the old URL must keep working""",
   "why": "A published URL is a promise to every link, search result and printed QR code that already exists. Changing it produces a 404 and Squarespace does not invent a redirect for you. The fix is one line in URL Mappings, done in the same sitting as the rename, not discovered a month later in a search console report."},
 ],
 "interview": [
  {"q": "What are the three limits that decide whether Squarespace fits a project?",
   "a": "The checkout, which is Squarespace's and not customisable beyond the exposed settings; the content model, which is blocks and collections rather than a custom data model; and portability, because content exports as XML but the design and structure do not. A project that needs custom payment logic, a bespoke content model, or a design that must transfer later is on the wrong platform, and saying so before the build is the valuable part."},
  {"q": "How does 7.1 differ from the older template model?",
   "a": "In 7.1 a template is a starting point for styles and demo content rather than a locked theme, and switching templates keeps the content. Pages are built from sections that can be saved and reused, and Fluid Engine gives a grid based layout with a separate mobile arrangement. The older model tied you to a template's structure, which is why 7.1 sites are easier to restructure later."},
  {"q": "Where does custom code go, and how do you choose?",
   "a": "Custom CSS in the design panel for styling site wide, code injection in the header or footer for site wide scripts, and an HTML or code block inside a page for a single embed. Header runs before the DOM so anything touching elements needs a load listener; footer is safer for DOM work. Code injection needs a Business plan or above, and the panel can look available on a plan where it does nothing."},
  {"q": "Why does custom CSS break when a section is duplicated?",
   "a": "Because the rule was written against a generated block id, which is unique per block and changes on the copy. The rule is still valid, it just matches nothing. Writing against a custom class on the block, or a block type inside a section, survives duplication and reads as intent in the stylesheet."},
  {"q": "What is Fluid Engine's main gotcha?",
   "a": "The mobile layout is edited separately. Desktop positions do not carry over, so a section arranged on a laptop can be overlapping or badly ordered on a phone until someone opens the mobile preview and fixes it. The workflow is desktop first, then mobile, then check tablet, because that is the width nobody tests and where two column layouts collapse."},
  {"q": "How do you make a Squarespace site fast?",
   "a": "The platform already handles hosting, CDN, SSL, image resizing and canonical tags, so the work is what the site ships: images cropped and sized for their display width, one or two font families in a few weights, injected scripts deferred or removed, and hidden blocks deleted rather than hidden. Measure before and after on a throttled phone profile, and write the numbers into the handover."},
  {"q": "A client wants a custom checkout step. What do you say?",
   "a": "That it is not possible on Squarespace. The checkout is the platform's, and you can change the settings it exposes, not the flow or the markup. Options are to change the requirement, use a platform with an API such as Shopify for the commerce side, or keep Squarespace for the marketing site and send buyers elsewhere. Promising it and discovering the limit at launch is the failure to avoid."},
  {"q": "How do you handle a domain that also carries email?",
   "a": "Record the existing DNS first, especially MX and TXT records, then choose the connection path: nameservers pointed at Squarespace mean recreating mail records there, while adding the specific A and CNAME records keeps the existing DNS provider in charge of mail. After the change, verify both the site certificate and that mail still routes, because the site working while email is down is the classic outcome."},
  {"q": "What happens to the site if the client leaves Squarespace?",
   "a": "Blog and page content export as XML, images can be downloaded, commerce data as CSV, and the design, CSS, section structure and navigation do not come with it. A migration is a rebuild with the content already written. That is worth stating at the start of a project, because it changes how much a client should invest in custom CSS that will not transfer."},
  {"q": "How do you hand a Squarespace site over to a non technical editor?",
   "a": "Give them a short document with the pages they own, the blocks they can safely duplicate, the rule that generated ids are never styled, the widths to check, and what not to touch in code injection. Save reusable sections so new pages start consistent, and keep the custom CSS commented by section so the next person can find what they need. A handover that assumes the editor will not open the CSS panel is usually right."},
 ],
 "practice": [
  {"task": "Build a three page site: a home page with a hero and a services section, an about page, and a blog collection with two posts. Save the services section to the library and add it to a second page.",
   "good": "The section appears on both pages with identical styling, the blog items have their own URLs and a working feed, and the navigation matches the pages the client asked for rather than every page that exists."},
  {"task": "Style one block with a custom class, then duplicate the section and confirm the copy keeps the styling. Then write one rule against a generated id, duplicate again, and watch it break.",
   "good": "The class based rule survives both duplicates and the id based rule fails on the copy, which is the lesson learned by doing rather than by reading. The CSS panel ends with no generated ids left in it."},
  {"task": "Take a page with a full width hero, three font families and an injected chat widget, measure it on a throttled phone profile, then fix images, fonts and scripts in that order and measure again.",
   "good": "The second measurement is meaningfully better on largest contentful paint and transfer size, the numbers are recorded with the test profile, and the changes are explainable in one sentence each rather than as a list of tweaks."},
 ],
 "next": [
  ["Wix", "wix"],
  ["Pandas", "pandas"],
  ["Matplotlib", "matplotlib"],
 ],
}

COMPANY = [
 {
  "title": "A boutique design studio running client sites",
  "context": "A two person studio builds and maintains marketing sites for about thirty small clients on Squarespace, handing each client a login for day to day edits and keeping the CSS and code injection themselves.",
  "flow": [
   "The studio builds a site from a saved section library and styles blocks with custom classes",
   "The client logs in and edits text, images and blog posts inside the sections they own",
   "A duplicated section keeps its class based styling and the client publishes",
   "The studio keeps code injection and DNS, and checks forms and speed on a schedule"
  ],
  "failures": [
   {
    "what": "A client duplicated a section and their brand styling disappeared, then asked for it to be fixed three times in a month.",
    "why": "The studio's stylesheet targeted the generated block ids from the original build, and every duplicate carried a new id.",
    "fix": "Rewrote the stylesheet against custom classes added in the block settings, then wrote a one page handover note telling the client to copy the class when duplicating a block."
   },
   {
    "what": "A client's contact form stopped delivering enquiries for two weeks before anyone noticed.",
    "why": "The form notification email was set to an address on the client's old domain, which had been moved, and nobody had verified delivery since the migration.",
    "fix": "Moved notifications to an address on the live domain, added a monthly check that submits a test enquiry and confirms it arrives, and added form storage review to the maintenance checklist."
   },
   {
    "what": "One client's site scored badly on speed and the studio could not find the cause in the editor.",
    "why": "Two chat widgets and a heatmap script had been added over a year through code injection, and none of them were used any more, so every page paid for all three.",
    "fix": "Audited the injected scripts against what the client actually used, removed two, deferred the third, and started recording a before and after measurement at the end of each build."
   }
  ],
  "question": "Clients want to edit their own text and images without calling anyone, and the studio wants no servers to patch, no plugin updates and one predictable monthly cost per site."
 },
 {
  "title": "A small ecommerce brand moving off a custom stack",
  "context": "A skincare brand with about forty products and a modest marketing site moved from a custom build to Squarespace commerce, using the store collection, product blocks on landing pages and Squarespace email campaigns.",
  "flow": [
   "The brand team builds a campaign page from saved sections and product blocks",
   "Products live in the store collection with variants, shipping profiles and taxes",
   "A discount code is checked against what the platform supports before it is designed",
   "Old product URLs are mapped to new ones so search traffic survives the move"
  ],
  "failures": [
   {
    "what": "The launch shipped with broken links to the old product URLs, and search traffic dropped for a month.",
    "why": "Product slugs were different on the new platform and no redirects were created, because the migration plan covered content and not URLs.",
    "fix": "Exported the old URL list, mapped every retired path to its new product in URL Mappings, and added a redirect check to the launch checklist for future migrations."
   },
   {
    "what": "A campaign page looked right in the editor and broken on phones, and the brand only found out from a customer.",
    "why": "The page used a Fluid Engine section arranged on desktop only, with an image overlapping a heading that stacked behind it on narrow screens.",
    "fix": "Rearranged the mobile layout for the section, checked tablet width, and made mobile and tablet screenshots part of the publish checklist rather than a preview glance."
   },
   {
    "what": "A discount promotion could not work the way marketing wanted, and the team promised it to customers anyway.",
    "why": "The requirement needed a conditional rule at checkout that the platform does not expose, and the limit was discovered after the campaign was designed.",
    "fix": "Rewrote the offer as a discount code that the platform supports, and added a rule that any promotion is checked against the platform's actual discount capabilities before it is designed."
   }
  ],
  "question": "The previous site needed a developer for every product change and every campaign page, and the brand wanted the team to ship a landing page without a ticket."
 }
]


PROJECTS = [
 {
  "title": "A three page site with a reusable section",
  "brief": "Home, about and a blog collection, with one section saved to the library and reused. Style a block with a custom class and prove it survives duplication.",
  "time": "",
  "stack": "7.1 structure, sections and library, custom classes, collections",
  "steps": [
   "Build the home page with a hero and a services section",
   "Save the services section to the library and add it to a second page",
   "Style one block with a custom class, duplicate the section, check it survives"
  ],
  "done": [
   "Both pages show the same section with identical styling",
   "The blog collection has item URLs and a working feed",
   "No generated ids are left in the custom CSS"
  ],
  "learn": ""
 },
 {
  "title": "A code injection audit",
  "brief": "Take a site with several injected scripts, list what each one is for, remove what nobody uses, defer the rest, and verify the remaining ones fire in a private window.",
  "time": "",
  "stack": "code injection, plan limits, verification, page weight",
  "steps": [
   "List every script in the header and footer and what it is for",
   "Remove the ones nobody uses and defer the rest",
   "Verify the survivors in a private window on the live site"
  ],
  "done": [
   "Each remaining script has an owner and a reason",
   "No DOM work runs before the document exists",
   "The network panel shows the requests on the published page"
  ],
  "learn": ""
 },
 {
  "title": "A mobile first section rebuild",
  "brief": "Rebuild one broken Fluid Engine section: desktop, then mobile, then tablet at 768, with screenshots at each width for the handover.",
  "time": "",
  "stack": "Fluid Engine, responsive checks, content constraints, handover notes",
  "steps": [
   "Rearrange the section for the phone in the mobile preview",
   "Check tablet width at 768 and constrain the content, not the blocks",
   "Screenshot phone, tablet and desktop for the handover"
  ],
  "done": [
   "All three widths hold without overlap",
   "The handover note names the widths that were checked",
   "The next editor knows which blocks are safe to duplicate"
  ],
  "learn": ""
 }
]


INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "debugging", "practical",
 "practical", "system design", "practical", "fundamentals", "practical",
]

DIAGRAMS = {
 "concept": {
  'Custom CSS: selectors, block ids and specificity': {
   "svg": chain([{'t': 'Block', 's': 'settings: custom class', 'f': 'no class, only a generated id'}, {'t': 'Section', 's': 'wraps the blocks', 'f': 'targeting every section on the site'}, {'t': 'Custom CSS', 's': 'loads after the template', 'f': 'rule written against an id that changed'}, {'t': 'Duplicate', 's': 'keeps the class', 'f': 'new id, styling gone, no error'}]),
   "caption": 'Style what you named, not what the platform generated.',
   "steps": steps(('Name the block', 'custom class in settings', 'a class on the element', 'no class, styling by id'), ('Scope the rule', 'section or block type', 'a selector that matches many', 'selector too broad, other pages change'), ('Load the CSS', 'after the template', 'the rule applied', 'specificity fight, important flags'), ('Duplicate', 'class travels with the block', 'styling intact on the copy', 'generated id changed, styling lost')),
  },
  'Fluid Engine and the separate mobile layout': {
   "svg": chain([{'t': 'Desktop grid', 's': 'blocks placed by hand', 'f': 'overlaps that only work wide'}, {'t': 'Mobile preview', 's': 'separate arrangement', 'f': 'never edited, blocks pile up'}, {'t': 'Tablet width', 's': 'where columns collapse', 'f': 'untested, the layout nobody checks'}, {'t': 'Publish', 's': 'three widths checked', 'f': 'customer finds it first'}]),
   "caption": 'Two layouts and a breakpoint: the section is done when all three are right.',
   "steps": steps(('Arrange desktop', 'design intent', 'a section at 1440', 'absolute placement only'), ('Fix mobile', 'order and spacing', 'a single column that reads', 'preview assumed to follow desktop'), ('Check tablet', 'collapse point', 'a layout at 768 that holds', 'two columns crushed'), ('Verify live', 'published page', 'screenshots at each width', 'editor preview trusted')),
  },
 },
 "company": {},
}

VIDEOS = {
 "What Squarespace is, and the three limits that decide a project": {
  "id": "y1sXX2XYkJg",
  "title": "Squarespace tutorial for beginners | Full 2026 guide!",
  "channel": "Cybernews",
  "length": "11:21",
  "views": "77K",
  "why": "A current, honest walk through the platform from signup to published site, including the plan differences that decide whether code injection exists for you. Short enough to watch before a client call.",
 },
 "7.1 templates, sections and site structure": {
  "id": "xJvDI6jIf1I",
  "title": "Squarespace Tutorial for Beginners | Step-by-Step (2026)",
  "channel": "Steve Builds Websites",
  "length": "19:35",
  "views": "149K",
  "why": "Builds a real site in 7.1 with sections, navigation and a blog collection, which is the structure this section describes. Recent enough that the editor in the video matches the one you will use.",
 },
 "Fluid Engine and the separate mobile layout": {
  "id": "s1ZM6eqYSio",
  "title": "Using Fluid Engine | Squarespace 7.1",
  "channel": "Squarespace Help",
  "length": "1:31",
  "views": "38K",
  "why": "The vendor's own 90 second explanation of the grid, the overlap behaviour and the mobile toggle. Watch it before touching a section, because the mobile toggle is the thing everyone misses.",
 },
 "Custom CSS: selectors, block ids and specificity": {
  "id": "PCxSYqR5j88",
  "title": "How to Add Custom CSS in Squarespace (Updated for 2025)",
  "channel": "InsideTheSquare with Becca Harpain",
  "length": "5:56",
  "views": "11K",
  "why": "Where the CSS panel is, how to find a selector with the inspector, and how to test a rule before publishing. Practical and current, and it shows the id hunting that this section warns about.",
 },
 "Code injection, HTML blocks, and what the plan allows": {
  "id": "s3oscHXEY44",
  "title": "Squarespace Code Injection and Custom CSS | Squarespace 7.1",
  "channel": "Squarespace Help",
  "length": "2:34",
  "views": "117K",
  "why": "Two and a half minutes from the vendor on exactly which panel takes which code, header versus footer, and the plan requirement. The most efficient video in this list.",
 },
 "Commerce, forms and the checkout you do not control": {
  "id": "uPVXRan67is",
  "title": "Squarespace Tutorial - How To Build a Website For Beginners (2026)",
  "channel": "Santrel Media",
  "length": "15:48",
  "views": "43K",
  "why": "Includes the store and form blocks in a full build, which is the closest the pool gets to commerce setup. It does not cover what the checkout will not let you change, so read the section for the limits.",
 },
 "Speed, images and the SEO that is already done for you": {
  "id": "pSAk80PMJX4",
  "title": "Squarespace Understanding Where to Customize Your Website",
  "channel": "David Alex",
  "length": "12:51",
  "views": "20K",
  "why": "Separates the SEO and design settings from the code panels, which helps when you are deciding where a change belongs. Older and slower paced, and it predates some current panel names.",
 },
 "Domains, DNS, email and leaving the platform": {
  "id": "DBlOKSTzMyA",
  "title": "Squarespace Tutorial 2026: Build a Beautiful Website (Full Step-by-Step)",
  "channel": "Paige Brunton Business",
  "length": "1:51:34",
  "views": "55K",
  "why": "A full length build that includes domain connection and the settings around it, useful if you want one long reference rather than several short ones. Nearly two hours, so watch the domain chapter rather than all of it.",
 },
}
