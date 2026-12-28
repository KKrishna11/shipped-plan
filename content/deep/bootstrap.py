# -*- coding: utf-8 -*-
"""Deep page: Bootstrap."""

from diagrams import chain, steps

PAGE = {
 "title": "Bootstrap",
 "standfirst": "Bootstrap is the fastest way to a page that looks deliberate on a phone and a laptop at the same time. It is also the framework people fight for two years instead of learning, because they override it with CSS instead of reading the grid, the utilities and the Sass.",
 "what": {
  "plain": "Bootstrap 5 is a CSS framework plus a small JavaScript layer. The CSS gives you a twelve column flexbox grid, a spacing and display utility system, form controls, and about twenty components: buttons, cards, modals, dropdowns, navbars, toasts. The JavaScript is vanilla, with no jQuery since version 5, and it is driven by data-bs-* attributes or a small API. You can use it from a CDN, from npm, or compiled from Sass when you need a real theme.",
  "picture": "A team ships an internal admin in a week with Bootstrap from a CDN. Two years later the app has 4,000 lines of custom CSS, every card is styled with !important, and upgrading to 5.3 breaks a hundred screens. The team that reads the Sass variables and the utility scale instead ends up with 300 lines of CSS and a theme that upgrades in an afternoon.",
  "aside": "Bootstrap is opinionated about spacing, type and breakpoints, and those opinions are consistent, which is most of its value. The moment you override them with your own numbers, you keep the file size and lose the consistency.",
 },
 "why": {
  "problem": "Most web work is not a design system: it is a form, a table, a modal and a responsive layout, delivered this week. Bootstrap gives all four with accessible defaults, and it is the fastest way to make something that does not look broken on a phone, which is what a first job actually asks for.",
  "before": "Before Bootstrap, every project rebuilt a grid, a reset, and a set of form styles, and every browser needed its own fixes. Bootstrap packaged the answers, and the utility class idea it popularised is now in every CSS framework, including Tailwind, which is the same idea with a different vocabulary.",
  "aside": "The trade: you get a consistent, tested baseline in one file, and you take on its opinions. Fighting them costs more than learning them, which is the whole lesson of this page.",
 },
 "concepts": [
  {"name": "The grid: containers, rows, and twelve columns",
   "body": "The grid is three nested pieces. A container sets the max width and centres it, and it is the only element that should touch the page edge. A row is a flex container with negative horizontal margins that cancel the column padding, which is why a row must be inside a container and a column must be inside a row. Columns are flex items that divide twelve units: col-6 is half, col-4 is a third, col-md-4 is a third from the md breakpoint up. Gutters are padding on the columns, and in Bootstrap 5 you set them on the row with g-3, which is cleaner than the old margin tricks. Two rules explain most broken layouts: a col must be a direct child of a row, and a row must be inside a container or a container-fluid. Skip either and you get horizontal scrollbars, misaligned columns, or gutters that double at the edges. The grid is also the part people outgrow first: once a design needs a layout the twelve column system cannot express, the honest answer is a few lines of CSS grid in a component, not another row of nesting. Knowing which parts of the framework earn their place, and which are fighting the design, is most of what separates a Bootstrap site that ages well from one that is rewritten in a year. Start from the smallest set of components the page needs, and add the next one when a real screen asks for it. The framework is large, and every piece you import is a piece you now maintain, style and test against the next version. That is also the honest argument for the parts you keep: a component you did not build is a component you did not have to make accessible from scratch, provided you check that it is.",
   "code": r"""<div class="container">
  <div class="row g-4">
    <div class="col-12 col-md-6 col-lg-4">
      <div class="card h-100"><div class="card-body">One</div></div>
    </div>
    <div class="col-12 col-md-6 col-lg-4">...</div>
    <div class="col-12 col-md-6 col-lg-4">...</div>
  </div>
</div>

<!-- auto layout: equal columns with no numbers -->
<div class="row row-cols-1 row-cols-sm-2 row-cols-lg-4 g-3">...</div>

<!-- the three rules that explain broken grids -->
<!-- 1. col must be a direct child of row -->
<!-- 2. row must be inside container or container-fluid -->
<!-- 3. use g-* on the row, not margins on the columns -->""",
   "lang": "html"},
  {"name": "Breakpoints: one layout, three screens",
   "body": "Bootstrap is mobile first: an unprefixed class applies at every width, and a prefixed class applies from that breakpoint upward. So col-12 col-md-6 means full width on a phone and half width from 768px, with no max-width rule anywhere. The breakpoints are sm 576, md 768, lg 992, xl 1200 and xxl 1400, and they are also available on utilities: d-none d-md-block hides something on phones and shows it from md up, and order-2 order-md-1 reorders without touching the HTML order. That last one is a trap worth knowing: visual order and DOM order differ for a screen reader and for keyboard focus, so reordering with order-* is fine for decoration and wrong for content. When a design needs a breakpoint Bootstrap does not have, add it to the Sass map rather than writing a media query by hand, so the utilities and the grid agree.",
   "code": r"""<!-- the same card, three layouts, no media queries -->
<div class="col-12 col-sm-6 col-lg-3">...</div>

<!-- display, order and spacing per breakpoint -->
<div class="d-none d-lg-block">desktop only</div>
<nav class="d-flex flex-column flex-md-row gap-2">...</nav>
<img class="order-2 order-md-1" src="..." alt="">

<!-- adding a breakpoint the design needs, in Sass -->
$grid-breakpoints: (xs: 0, sm: 576px, md: 768px, lg: 992px, xl: 1200px, xxl: 1400px, xxxl: 1800px);

<!-- and the failure mode: visual order that lies to a screen reader -->
<div class="d-flex flex-column flex-md-row">
  <main class="order-2 order-md-1">...</main>
  <aside class="order-1 order-md-2">...</aside>
</div>""",
   "lang": "html"},
  {"name": "Utilities and the spacing scale",
   "body": "Bootstrap 5 ships thousands of utility classes: margin and padding on a 0 to 5 scale, display, flex, gap, text alignment and colour, borders, shadows, sizing and position. The naming is systematic, which is what makes them fast: m for margin, p for padding, then a side (t, b, s, e, x, y), then a size, so mt-3 is margin-top on step three and px-4 is horizontal padding on step four. The scale is derived from one Sass variable, $spacer, so it is consistent across the whole app, which hand written CSS never is. The judgement call is when to stop: a page made of twenty utilities per element is unreadable and impossible to grep, so the rule most teams settle on is utilities for layout and spacing, a component class for anything reused three times, and a custom class the moment a rule needs a comment to explain it. The other half is that utilities are not free: every one you use is in the CSS file whether or not the page needs it, which is what the Sass build solves.",
   "code": r"""<!-- spacing: m/p, side, scale 0 to 5, and auto -->
<div class="mt-3 mb-4 px-2 py-md-4 mx-auto"></div>

<!-- layout without writing CSS -->
<div class="d-flex align-items-center justify-content-between gap-3 flex-wrap">
  <h2 class="h5 mb-0">Orders</h2>
  <button class="btn btn-primary btn-sm">New</button>
</div>

<!-- text, colour and borders -->
<p class="text-muted small text-truncate">...</p>
<span class="badge text-bg-success">paid</span>
<div class="border rounded-3 shadow-sm p-3"></div>

<!-- screen reader only, and its opposite -->
<span class="visually-hidden">Total amount</span>""",
   "lang": "html"},
  {"name": "Forms, labels, and validation that helps",
   "body": "Bootstrap's form classes are mostly about layout and state, and the accessibility is the part that matters. Every input needs a label, associated with for and id, and .form-label is a style not a substitute. Inputs get .form-control, selects .form-select, and checkboxes .form-check-input inside a .form-check wrapper with a .form-check-label. Validation has two halves. Client side, Bootstrap styles .is-invalid and .is-valid, and .invalid-feedback is hidden until its sibling is invalid, which is why the message element must sit next to the input it describes. The form needs novalidate if you want your own validation instead of the browser's bubble, and then you must actually implement it, because novalidate turns the free browser check off. Server side, the same classes are applied from the response, and that is the only validation that counts: anything in the browser can be bypassed, so the rules exist twice and the server is the authority. A form that says invalid on a valid email is almost always a pattern attribute that disagrees with the server's rule, or a validation script that runs before the input is filled.",
   "code": r"""<form class="row g-3" novalidate>
  <div class="col-md-6">
    <label for="email" class="form-label">Email</label>
    <input type="email" class="form-control" id="email" name="email"
           required aria-describedby="emailHelp emailError">
    <div id="emailError" class="invalid-feedback">Enter a valid email address.</div>
    <div id="emailHelp" class="form-text">We send the receipt here.</div>
  </div>
  <div class="col-md-6">
    <label for="qty" class="form-label">Quantity</label>
    <div class="input-group">
      <input type="number" class="form-control" id="qty" name="qty" min="1" max="99" required>
      <span class="input-group-text">units</span>
    </div>
  </div>
  <div class="col-12">
    <div class="form-check">
      <input class="form-check-input" type="checkbox" id="terms" required>
      <label class="form-check-label" for="terms">I accept the terms</label>
    </div>
  </div>
  <div class="col-12"><button class="btn btn-primary" type="submit">Pay</button></div>
</form>

<!-- the pattern that disagrees with the server is the usual cause of "invalid on valid" -->
<input type="email" pattern="[^@]+@[^@]+\.[a-z]{2,3}" required>  <!-- rejects .store -->""",
   "lang": "html"},
  {"name": "Components: modals, dropdowns, and the JavaScript behind them",
   "body": "Components are markup plus behaviour, and the behaviour is a small vanilla JavaScript file. A modal is a div with .modal, a .modal-dialog and a .modal-content, opened by a button with data-bs-toggle=\"modal\" data-bs-target=\"#myModal\", or from code with new bootstrap.Modal(el).show(). Dropdowns, offcanvas, toasts, tabs and tooltips work the same way, and the data attributes are the whole API for the simple cases. Three things cause most component bugs. The bundle must be loaded: bootstrap.bundle.min.js includes Popper, which dropdowns and tooltips need, and bootstrap.min.js does not, so a dropdown silently does nothing with the wrong file. Tooltips and popovers must be initialised in JavaScript, because they are opt in for performance. And two copies of Bootstrap on one page, usually one from a CDN and one from a theme, produce behaviour that works once and then stops, because each copy has its own event listeners and instance registry. The same shape of problem appears when a component is initialised by hand and also by the data attribute API: two instances, one DOM node, and a toggle that closes as fast as it opens. Pick one way to create components in a codebase and write it down, because the second way is what the next developer will copy. A small rule in the README, one line long, prevents most of the component bugs a Bootstrap codebase collects over a year.",
   "code": r"""<button class="btn btn-primary" data-bs-toggle="modal" data-bs-target="#confirm">
  Delete order
</button>

<div class="modal fade" id="confirm" tabindex="-1" aria-labelledby="confirmLabel" aria-hidden="true">
  <div class="modal-dialog modal-dialog-centered">
    <div class="modal-content">
      <div class="modal-header">
        <h2 class="modal-title fs-5" id="confirmLabel">Delete this order?</h2>
        <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
      </div>
      <div class="modal-body">This cannot be undone.</div>
      <div class="modal-footer">
        <button class="btn btn-secondary" data-bs-dismiss="modal">Cancel</button>
        <button class="btn btn-danger" id="confirmDelete">Delete</button>
      </div>
    </div>
  </div>
</div>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"
        integrity="sha384-..." crossorigin="anonymous"></script>
<script>
  // tooltips are opt in, and this is the line everyone forgets
  document.querySelectorAll('[data-bs-toggle="tooltip"]')
    .forEach(el => new bootstrap.Tooltip(el));
</script>""",
   "lang": "html"},
  {"name": "Customising with Sass: variables, maps, and compiling",
   "body": "Overriding Bootstrap with your own CSS is the wrong layer. The framework is built from Sass variables and maps, and changing them at the source is both smaller and more consistent. The variables you are most likely to touch are $primary and the $theme-colors map, $body-bg and $body-color, $font-family-sans-serif, $border-radius and $spacer. Because Sass resolves variables at compile time, the override must come before the import, and with the modern module system the clean way is @use with a configuration block, which fails loudly if you try to configure a variable after it has been used. Adding a colour to $theme-colors generates the whole family: bg-brand, text-brand, btn-brand, border-brand, all consistent. Changing $spacer rescales every spacing utility, which is either exactly what you want or a warning that you should not touch it. The build is one command: sass with your entry file that imports Bootstrap's functions, your overrides, and then the framework.",
   "code": r"""// scss/app.scss
@use "bootstrap/scss/bootstrap" with (
  $primary: #0f766e,
  $border-radius: 0.5rem,
  $font-family-sans-serif: ("Inter", system-ui, sans-serif),
  $enable-shadows: false
);

// adding a colour generates every utility and component variant for it
$theme-colors: map-merge($theme-colors, ("brand": #7c3aed));

// and the build
// npm i bootstrap sass
// npx sass scss/app.scss public/css/app.css --style=compressed --no-source-map

// the error when the order is wrong
// Error: Undefined variable.
//   ╷
// 4 │ $primary: #0f766e,
//   │ ^^^^^^^^^""",
   "lang": "css"},
  {"name": "Accessibility: what you get and what you still owe",
   "body": "Bootstrap gives you more than most frameworks: focus styles that are visible, .visually-hidden for screen reader only text, keyboard handling in modals and dropdowns, aria attributes on the components, and colour contrast that passes on the default palette. What it cannot give you is the content. A button that says Submit with no label, an image with no alt, a form input with a placeholder instead of a label, a div where a button belongs, heading levels that skip from h1 to h4: none of that is a Bootstrap problem and all of it fails an audit. The specific things to check on every page are the ones that are easy to break: a modal must trap focus and return it on close, a dropdown must be operable with the keyboard, text on a custom colour must still pass contrast, and any animation must respect prefers-reduced-motion. Bootstrap's own accessibility documentation says which components are tested and which are not, and it is short, which tells you how much is still your job.",
   "code": r"""<!-- a real button, not a clickable div -->
<button type="button" class="btn btn-link p-0" data-bs-toggle="modal" data-bs-target="#help">
  How does this work?
</button>

<!-- screen reader only text, and a skip link -->
<a class="visually-hidden-focusable" href="#main">Skip to content</a>
<span class="visually-hidden">Opens in a new tab</span>

<!-- icons need a label, decorative images need an empty alt -->
<button class="btn btn-sm" aria-label="Delete order 4471">
  <svg aria-hidden="true">...</svg>
</button>
<img src="chart.png" alt="">

<!-- motion: respect the setting, with Bootstrap's own helper -->
<div class="spinner-border" role="status"><span class="visually-hidden">Loading</span></div>

// css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
}""",
   "lang": "html"},
  {"name": "CSS variables and what actually ships",
   "body": "Since 5.2, Bootstrap's components are written against CSS custom properties: --bs-body-bg, --bs-primary, --bs-border-color, --bs-border-radius. That is a different kind of customisation from Sass. Sass decides values at build time and generates classes; CSS variables change at run time, per element, which is how dark mode works with data-bs-theme=\"dark\" and how a single card can be themed without a new class. Use Sass for the design decisions that apply everywhere and CSS variables for the ones that change at runtime or per subtree. The shipping side is where most projects waste the most bytes: bootstrap.min.css is around 230KB uncompressed and roughly 30KB over the wire with gzip, which is fine, but a project that imports the whole framework for a grid and two buttons is shipping 95 percent unused rules. Compiling from Sass with only the partials you use, or purging against your templates, cuts that to a few kilobytes. Pin an exact version and use the integrity hash for any CDN file, because a floating version is a silent upgrade.",
   "code": r"""/* runtime theming: no rebuild, no new classes */
[data-bs-theme="dark"] { --bs-body-bg: #0b1020; --bs-body-color: #e7ecf3; }

.brand-card {
  --bs-card-bg: #f7f7ff;
  --bs-border-color: #d9d9ef;
}

/* compile only what you use: halves the file before gzip */
// scss/app.scss
@use "bootstrap/scss/functions";
@use "bootstrap/scss/variables";
@use "bootstrap/scss/maps";
@use "bootstrap/scss/mixins";
@use "bootstrap/scss/root";
@use "bootstrap/scss/reboot";
@use "bootstrap/scss/grid";
@use "bootstrap/scss/utilities";
@use "bootstrap/scss/utilities/api";
@use "bootstrap/scss/buttons";
@use "bootstrap/scss/forms";

/* pin it, and verify it */
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
      integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
      crossorigin="anonymous">""",
   "lang": "css"},
 ],
 "worked": [
  {"title": "The modal that worked everywhere except production",
   "problem": "A delete confirmation modal opens on every developer machine. In production the button does nothing, the console shows no error, and the team blames caching for a day.",
   "steps": [
    {"text": "Check the network panel for the JavaScript, not the CSS. The styling works, which makes it look like the component works.",
     "code": r"""// console
typeof bootstrap            // "undefined"
document.querySelector('[data-bs-toggle="modal"]')   // exists, styled, inert""",
     "lang": "bash"},
    {"text": "Find the script tag. A build that copied only the CSS from the CDN is the usual answer.",
     "code": r"""grep -rn "bootstrap" index.html
# <link ... bootstrap.min.css>
# no script tag: the CSS shipped, the JS never did""",
     "lang": "bash"},
    {"text": "Load the bundle, which includes Popper, and defer it so it does not block the page.",
     "code": r"""<script defer src="/vendor/bootstrap.bundle.min.js"></script>
<!-- and if you use npm: import 'bootstrap' once, in the app entry -->""",
     "lang": "html"},
    {"text": "Check for a second copy, which is the other way this fails.",
     "code": r"""// console
document.querySelectorAll('script[src*="bootstrap"]').length   // must be 1""",
     "lang": "bash"},
    {"text": "Verify from a cold cache in a production build, with the modal opened by keyboard.",
     "code": r"""// Tab to the button, Enter opens it, Esc closes it, focus returns to the button
// and the network panel shows one bootstrap bundle, 80KB, from your origin""",
     "lang": "bash"}],
   "final": "A component that was never loaded diagnosed from the console rather than from a cache theory, and a check that there is exactly one copy."},
  {"title": "The grid that looked right on a laptop",
   "problem": "A dashboard is built at 1440px and looks perfect. On a phone the page scrolls sideways, two cards overlap, and the third column is off screen. The team adds a media query and breaks the desktop.",
   "steps": [
    {"text": "Look for the missing structure first: a col outside a row, or a row outside a container.",
     "code": r"""<div class="row">
  <div class="card col-4">...</div>   <!-- col and card on one element: padding fights -->
</div>
<div class="col-4">...</div>          <!-- col with no row: no flex parent -->""",
     "lang": "html"},
    {"text": "Replace fixed column counts with mobile first ones, so the phone case is the default.",
     "code": r"""<div class="container">
  <div class="row g-3">
    <div class="col-12 col-md-6 col-xl-4"><div class="card h-100">...</div></div>
  </div>
</div>""",
     "lang": "html"},
    {"text": "Find the element causing horizontal scroll, which is usually an image or a pre block, not the grid.",
     "code": r"""// console
[...document.querySelectorAll('*')].filter(el => el.scrollWidth > document.documentElement.clientWidth)
  .map(el => el.tagName + '.' + el.className)""",
     "lang": "bash"},
    {"text": "Make media fluid and tables scroll inside their own box.",
     "code": r"""<img src="chart.png" class="img-fluid" alt="">
<div class="table-responsive"><table class="table">...</table></div>""",
     "lang": "html"},
    {"text": "Verify at the real breakpoints, in the browser, not by resizing one window.",
     "code": r"""// 375, 768, 992, 1440: no horizontal scroll, cards stack 1/2/3, and the table scrolls inside""",
     "lang": "bash"}],
   "final": "The structure fixed rather than patched with a media query, the real overflow found, and the layout verified at each breakpoint."},
  {"title": "The theme that was 400 lines of overrides",
   "problem": "A brand needs its own primary colour, a different radius and a custom font. The team adds a custom.css with 400 lines of overrides, most of them !important, and every new component needs three more.",
   "steps": [
    {"text": "Count what is being overridden, which tells you it is the variables, not the components.",
     "code": r"""grep -c '!important' custom.css     # 61
grep -c 'btn-primary' custom.css    # 24""",
     "lang": "bash"},
    {"text": "Move the decisions into a Sass entry file, before the framework is imported.",
     "code": r"""@use "bootstrap/scss/bootstrap" with (
  $primary: #0f766e,
  $border-radius: 0.5rem,
  $font-family-sans-serif: ("Inter", system-ui, sans-serif)
);""",
     "lang": "css"},
    {"text": "Delete the overrides that the variables already cover, and keep only what is genuinely new.",
     "code": r"""/* kept: one component that does not exist in Bootstrap */
.stat-tile { border-inline-start: 4px solid var(--bs-primary); }""",
     "lang": "css"},
    {"text": "Compile and compare the numbers, because the argument is about size and maintenance.",
     "code": r"""// before: bootstrap 232KB + custom 41KB, 61 !important
// after:  app.css 198KB compressed (only the partials used), 0 !important
// time to change the brand colour: 1 line and a rebuild""",
     "lang": "bash"},
    {"text": "Prove it on a page that was not touched: the primary button, badge and link all moved together.",
     "code": r"""<button class="btn btn-primary">Pay</button>
<span class="badge text-bg-primary">new</span>
<a href="#" class="link-primary">details</a>""",
     "lang": "html"}],
   "final": "A theme expressed as variables instead of overrides, the CSS smaller than before, and every component moving together on the next brand change."},
  {"title": "The form that said a valid email was invalid",
   "problem": "A signup form rejects addresses like name@company.store. The regex looks fine, the server accepts them, and support gets a ticket a day from customers who cannot sign up.",
   "steps": [
    {"text": "Read the constraint the browser is actually applying, not the one you remember writing.",
     "code": r"""<input type="email" pattern="[^@]+@[^@]+\.[a-z]{2,3}" required>
<!-- .store is 5 characters: the pattern rejects it -->""",
     "lang": "html"},
    {"text": "Remove constraints you cannot maintain, and let type=email do the basic check.",
     "code": r"""<input type="email" class="form-control" id="email" name="email" required autocomplete="email">""",
     "lang": "html"},
    {"text": "Add novalidate and do the validation in one place, so the message matches the server's rule.",
     "code": r"""<form novalidate id="signup">
<script>
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const res = await fetch('/api/signup', { method: 'POST', body: new FormData(form) });
  const { errors } = await res.json();          // the server is the authority
  document.querySelectorAll('.is-invalid').forEach(el => el.classList.remove('is-invalid'));
  for (const [field, message] of Object.entries(errors ?? {})) {
    const input = form.elements[field];
    input.classList.add('is-invalid');
    input.nextElementSibling.textContent = message;
  }
});
</script>""",
     "lang": "html"},
    {"text": "Keep the same rules on the server, and test the addresses that broke.",
     "code": r"""// PHP or Node: the same list of cases, asserted in a test
// name@company.store, a+tag@example.co.uk, user@sub.domain.io -> valid""",
     "lang": "bash"},
    {"text": "Verify with the addresses from the tickets, and count the signup failures after the fix.",
     "code": r"""// before: 4.1% of signup attempts rejected client side, 0 by the server
// after:  0.2%, all of them genuinely malformed""",
     "lang": "bash"}],
   "final": "A pattern that rejected valid input removed rather than tuned, validation owned by the server, and the failure rate measured before and after."},
 ],
 "mistakes": [
  {"title": "Overriding with !important instead of changing the variables",
   "wrong": r"""/* custom.css, loaded after bootstrap */
.btn-primary { background: #0f766e !important; border-color: #0f766e !important; }
.btn-primary:hover { background: #0b5c56 !important; }""",
   "right": r"""// scss/app.scss
@use "bootstrap/scss/bootstrap" with ($primary: #0f766e);""",
   "why": "An override wins one battle and loses the war: hover, focus, disabled, outline and badge states all keep the old colour, so you write more overrides, and the file grows with every component. It also makes an upgrade a rewrite, because the selectors you were fighting have changed. You find it as a stylesheet with dozens of !important and a design that is subtly inconsistent in the states nobody checked. Change the variable at the source, compile from Sass, and keep custom CSS for what Bootstrap genuinely does not have."},
  {"title": "Mixing Bootstrap 4 and 5 class names",
   "wrong": r"""<div class="form-group">
  <div class="col-xs-6 ml-3">...</div>
</div>""",
   "right": r"""<div class="mb-3">
  <div class="col-6 ms-3">...</div>
</div>""",
   "why": "Bootstrap 5 dropped jQuery, replaced ml/mr with ms/me for logical sides, removed col-xs-* because xs is the default, and removed form-group. Classes from the older version silently do nothing, so the layout loses spacing and the developer concludes the framework is broken. You find it as a page with no margins and no errors. Pick one version, grep the codebase for the removed class names, and upgrade the templates rather than loading both versions."},
  {"title": "Shipping an unpinned CDN link",
   "wrong": r"""<link href="https://cdn.jsdelivr.net/npm/bootstrap@5/dist/css/bootstrap.min.css" rel="stylesheet">""",
   "right": r"""<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
      integrity="sha384-QWTKZyjpPEjISv5WaRU9OFeRpok6YctnYmDr5pNlyT2bRjXh0JMhjY6hW+ALEwIH"
      crossorigin="anonymous" rel="stylesheet">""",
   "why": "A floating major version means the CDN can serve you a new minor release overnight, with changed spacing and renamed utilities, and nothing in your build records that it happened. Without an integrity hash you also cannot tell whether the file you loaded is the file you expect. You find it as a layout that changed with no commit. Pin the exact version, add the integrity attribute, and prefer serving the file from your own origin so the build controls it."},
  {"title": "Relying on Bootstrap's JavaScript without checking focus",
   "wrong": r"""<div class="modal fade" id="m">...</div>
<!-- no aria-labelledby, no aria-hidden, closed with display:none via jQuery -->""",
   "right": r"""<div class="modal fade" id="m" tabindex="-1" aria-labelledby="mLabel" aria-hidden="true">
  <div class="modal-dialog"><div class="modal-content">...</div></div>
</div>""",
   "why": "Bootstrap's modal traps focus and returns it, but only when it is the one controlling the modal. A custom open/close that toggles display, or a second copy of the JS, breaks the trap, and a keyboard user ends up tabbing through the page behind an overlay. You find it with a keyboard, in five seconds, which nobody does before shipping. Use the data attributes or the Modal API, keep one copy of the bundle, and test the modal with Tab, Shift Tab and Escape."},
  {"title": "Writing a custom layout that fights the grid",
   "wrong": r""".card-row { display: flex; width: 1200px; }
.card { width: 30%; margin-right: 3%; }""",
   "right": r"""<div class="row g-3">
  <div class="col-12 col-md-6 col-lg-4"><div class="card h-100">...</div></div>
</div>""",
   "why": "A fixed width row and percentage columns look right at one viewport and break everywhere else, and they do not respond to the gutter system, so the cards drift out of alignment as the container changes. You find it as horizontal scroll on a phone and a layout that needs a new media query for every screen. Use the grid for layout, put the card inside the column rather than on it, and let the breakpoints do the resizing."},
 ],
 "interview": [
  {"q": "Why does a Bootstrap row have negative margins?",
   "a": "Columns carry horizontal padding to create gutters, and the row's negative margin cancels that padding at the outer edges so content lines up with the container. That is why a row must live inside a container and a column must be a direct child of a row: remove either and the compensation is wrong, which shows up as horizontal scroll or misaligned edges."},
  {"q": "How does the mobile first breakpoint system work?",
   "a": "An unprefixed class applies at all widths, and a prefixed class applies from that breakpoint upward. So col-12 col-md-6 is full width by default and half width from 768px, with no max-width rules. Breakpoints are sm 576, md 768, lg 992, xl 1200 and xxl 1400, and the same names work on utilities like d-none d-md-block."},
  {"q": "When do you use a utility class and when a component class?",
   "a": "Utilities for layout and spacing, because they are consistent and obvious at the call site. A component class the moment the same set of rules appears three times, because twenty utilities on one element is unreadable and cannot be changed in one place. The test I use is whether the rule needs a comment to explain it; if it does, it belongs in a class."},
  {"q": "What does a modal need beyond the Bootstrap markup?",
   "a": "A label for the dialog, aria-labelledby pointing at its title, tabindex -1, and a close button with an accessible name. Bootstrap handles focus trapping and returning focus, but only if the modal is opened through its API or data attributes rather than by toggling display. And it needs to be tested with the keyboard, because that is where a broken trap shows up."},
  {"q": "How do you change the primary colour properly?",
   "a": "In Sass, before the framework is imported, by configuring $primary or merging into $theme-colors. That regenerates every component and utility variant that uses it, so buttons, badges, links, outlines and focus rings all move together. Overriding .btn-primary with !important changes one state and leaves the rest, and it breaks on upgrade."},
  {"q": "What is the difference between Sass variables and Bootstrap's CSS variables?",
   "a": "Sass variables are resolved at build time and generate the classes, so they are for design decisions that apply everywhere. CSS custom properties like --bs-body-bg are read at run time, so they can change per element or per theme, which is how dark mode works with data-bs-theme. Use Sass for the system and CSS variables for the things that vary at runtime."},
  {"q": "A dropdown does nothing when clicked. What do you check?",
   "a": "First whether the JavaScript is loaded at all, then whether it is the bundle, because dropdowns and tooltips need Popper and bootstrap.min.js does not include it. Then whether there are two copies of Bootstrap, usually a CDN and a theme, which breaks the instance registry. Tooltips also need explicit initialisation, which is a different failure with the same symptom."},
  {"q": "How would you cut Bootstrap's CSS down for production?",
   "a": "Compile from Sass and import only the partials the project uses, functions, variables, mixins, reboot, grid, utilities and the components in the design, rather than the whole framework. That removes most of the file before gzip. Alternatively purge against the templates, which is riskier because class names built in JavaScript can be missed. Then serve it from your own origin, pinned, with cache headers."},
  {"q": "What accessibility does Bootstrap give you, and what is still yours?",
   "a": "Visible focus styles, visually hidden helpers, keyboard support and aria wiring in the components, and a default palette that passes contrast. It cannot give you labels, alt text, correct heading order, real buttons instead of clickable divs, or content that makes sense. Those are content and markup decisions, and they are what an audit actually fails you on."},
  {"q": "Design a page for a phone and a 1440px desktop without writing media queries.",
   "a": "A container, a row with a gutter, and columns with mobile first prefixes: col-12 for the phone, col-md-6 for the tablet, col-lg-4 for the desktop. Utilities handle the rest: d-none d-lg-block for something that only appears on large screens, flex-column flex-md-row for a nav that changes axis, and order-* only for decoration. If a breakpoint is genuinely missing, add it to the Sass map so the grid and utilities agree rather than writing one media query."},
 ],
 "practice": [
  {"task": "Build a pricing page with three plans that stacks on a phone, goes two across on a tablet and three across on a desktop, with equal height cards.",
   "good": "Container, row with a gutter, col-12 col-md-6 col-lg-4, and h-100 on the cards so they match. A good answer shows the three breakpoints in the browser and explains why the card sits inside the column rather than on it."},
  {"task": "Take a page with a custom.css full of !important and rebuild the theme from Sass variables, then compare the two files.",
   "good": "A Sass entry with the variables configured before the import, the override file reduced to what Bootstrap genuinely lacks, and the size and !important count before and after. A good answer shows one brand change propagating to button, badge and link."},
  {"task": "Build a modal that deletes a row, and prove it with the keyboard: open with Enter, trap focus, close with Escape, focus back on the trigger.",
   "good": "Correct aria attributes, one copy of the bundle, focus returning to the button, and a screenshot of the focus ring. A good answer says what breaks if the modal is opened by toggling display instead of the API."},
 ],
 "next": [
  ("Bootstrap documentation", "https://getbootstrap.com/docs/5.3/getting-started/introduction/"),
  ("Bootstrap grid and breakpoints", "https://getbootstrap.com/docs/5.3/layout/grid/"),
  ("Bootstrap utilities API", "https://getbootstrap.com/docs/5.3/utilities/api/"),
  ("Bootstrap accessibility notes", "https://getbootstrap.com/docs/5.3/getting-started/accessibility/"),
 ],
}

COMPANY = [
 {
  "title": "An agency shipping marketing sites on Bootstrap",
  "context": "A ten person agency builds landing pages and small marketing sites for clients, usually in two weeks. The stack is Bootstrap from a CDN, a handful of custom blocks, and a CMS. Every site is a new chance to reinvent the theme, and the ones that reuse a compiled Sass build ship in a day instead of a week. The failures below are the three that repeat across projects.",
  "flow": [
   {"step": "One starter repo with a compiled Sass entry and only the partials in use",
    "code": r"""// scss/app.scss
@use "bootstrap/scss/bootstrap" with ($primary: var(--brand, #0f766e));
// build: npx sass scss/app.scss dist/app.css --style=compressed"""},
   {"step": "Brand colours per client as CSS variables, so one build serves every site",
    "code": r""":root { --brand: #0f766e; --brand-ink: #ffffff; }
[data-brand="acme"] { --brand: #7c3aed; }"""},
   {"step": "Sections built from a small set of blocks, each one a Bootstrap grid with utilities",
    "code": r"""<section class="py-5"><div class="container"><div class="row g-4">
  <div class="col-12 col-lg-6">...</div><div class="col-12 col-lg-6">...</div>
</div></div></section>"""},
   {"step": "Forms post to the CMS with server side validation mirrored in the markup",
    "code": r"""<form novalidate>...<div class="invalid-feedback">...</div></form>
// the CMS returns field errors, the page applies .is-invalid and the message"""},
   {"step": "A Lighthouse and keyboard pass before launch, recorded in the ticket",
    "code": r"""npx lighthouse https://staging.client.com --only-categories=accessibility,performance
# target: accessibility 100, LCP under 2.5s on mobile"""},
  ],
  "failures": [
   {"what": "A client site breaks visually the week after launch and no commit was made",
    "why": "The CDN link pointed at bootstrap@5, a floating version, and a minor release changed spacing defaults. Nothing in the repo recorded which version the site had been tested with.",
    "fix": "Pin the exact version, serve the compiled CSS from the project's own origin, and add the integrity hash if a CDN is used. The build then owns the version, and an upgrade is a commit."},
   {"what": "Every project needs three days of CSS work to match the brand, and the CSS grows with each new block",
    "why": "The theme was applied as overrides in a custom stylesheet rather than as Sass variables, so each component needed its own rules and each new component needed more.",
    "fix": "One Sass entry file per project configuring $primary and the theme maps, plus CSS variables for anything that changes at runtime. The custom CSS shrinks to the blocks Bootstrap does not have."},
   {"what": "A launch is blocked because the contact form is unusable on a phone",
    "why": "Inputs had placeholders instead of labels, the submit button was 28px tall, and the form used a fixed width container, so on a 375px screen the fields overflowed and the tap targets failed the audit.",
    "fix": "Labels on every input, buttons at 44px or more, a container instead of a fixed width, and a keyboard and phone pass in the launch checklist rather than after it."},
  ],
  "question": "You have two weeks per site and a new brand for each. What do you put in the starter repo so the second week is content rather than CSS, and what would you refuse to customise?",
 },
 {
  "title": "An internal admin dashboard with a custom theme",
  "context": "A SaaS company runs its support and finance tools on a Bootstrap admin: tables, filters, modals and forms, used eight hours a day by twelve people. The theme is a compiled Sass build with a dark mode, and the team owns a small set of components on top of Bootstrap rather than a design system of their own. Speed of use matters more than looks.",
  "flow": [
   {"step": "Compile one stylesheet from Sass, with the partials the app uses and the brand variables",
    "code": r"""@use "bootstrap/scss/bootstrap" with (
  $primary: #1d4ed8, $border-radius: 0.375rem, $font-size-base: 0.9375rem);"""},
   {"step": "Dark mode through the theme attribute, not a second stylesheet",
    "code": r"""<html data-bs-theme="dark">
// and a toggle that writes the attribute and remembers it in localStorage"""},
   {"step": "Tables wrapped in .table-responsive, with a sticky header and keyboard focusable rows",
    "code": r"""<div class="table-responsive"><table class="table table-sm table-hover align-middle">
  <thead class="table-light"><tr><th scope="col">Order</th></tr></thead>"""},
   {"step": "Modals for edits, with the form inside and the save button disabled until valid",
    "code": r"""new bootstrap.Modal('#editOrder', { backdrop: 'static' }).show();"""},
   {"step": "One place that decides density and spacing, so a change applies to every screen",
    "code": r"""$spacer: 0.75rem;   // rescales the whole spacing scale
$enable-negative-margins: true;"""},
  ],
  "failures": [
   {"what": "Support agents complain the app is slow after a release, and the table renders in a second",
    "why": "A new filter rendered 2,000 rows with 2,000 tooltips, each initialised with its own instance, and every row carried six utility classes that triggered layout work on hover.",
    "fix": "Paginate or virtualise the table, initialise tooltips once with a delegated selector rather than per element, and keep hover effects to a background change rather than a layout change."},
   {"what": "Dark mode ships and half the screens are unreadable",
    "why": "The dark theme relied on Bootstrap's data-bs-theme, but the custom blocks used hardcoded hex colours and inline styles from an earlier design, so they stayed light on a dark background.",
    "fix": "Move every colour to a CSS variable or a theme map entry, grep for hex codes in the app's own CSS and templates, and check each screen in both themes before the release."},
   {"what": "A modal edit form loses the user's input when they click outside it",
    "why": "The modal was opened with the default backdrop behaviour, and the backdrop click closes the modal, which was fine for a confirmation and wrong for a form with twenty fields.",
    "fix": "Open form modals with backdrop: 'static' and keyboard: false, or warn before discarding, and keep destructive confirmations on the default behaviour where closing is safe."},
  ],
  "question": "Twelve people use this tool all day. Which of your decisions would they notice within a week, and which ones only matter to the team maintaining it?",
 },
]

PROJECTS = [
 {"title": "A responsive pricing page",
  "brief": "Three plans, one page, correct at 375px, 768px and 1440px with no media queries of your own, equal height cards, and a keyboard-usable plan selector.",
  "time": "A day",
  "stack": "Bootstrap 5 from npm, a Sass entry file, plain HTML",
  "steps": [
   {"text": "Start from the grid, mobile first, before any styling.",
    "code": r"""<div class="container py-5"><div class="row g-4">
  <div class="col-12 col-md-6 col-lg-4"><div class="card h-100">...</div></div>
</div></div>"""},
   {"text": "Set the brand from Sass, so the buttons, badges and links all agree.",
    "code": r"""@use "bootstrap/scss/bootstrap" with ($primary: #0f766e, $border-radius: 0.75rem);"""},
   {"text": "Make the recommended plan visible without relying on colour alone.",
    "code": r"""<div class="card h-100 border-primary">
  <div class="card-header bg-primary text-white">Most popular</div>"""},
   {"text": "Make the selector real radio buttons, styled, so the keyboard works.",
    "code": r"""<div class="btn-group" role="group" aria-label="Billing period">
  <input type="radio" class="btn-check" name="period" id="monthly" checked>
  <label class="btn btn-outline-primary" for="monthly">Monthly</label>"""},
   {"text": "Check it at the three widths and with the keyboard only.",
    "code": r"""// 375: one column, no horizontal scroll
// 768: two columns, the third wraps
// 1440: three columns, equal height
// Tab reaches every plan button, focus ring visible"""}],
  "done": ["No horizontal scroll at 375px and no custom media query in the stylesheet.",
           "Cards are equal height at every breakpoint.",
           "The billing toggle works with the keyboard and announces its state.",
           "The stylesheet is a compiled Sass build with the brand variables, not overrides."],
  "learn": "That Bootstrap's grid plus a handful of utilities replaces most custom CSS, and that the Sass variables are the difference between a theme and a pile of overrides."},
 {"title": "A small component layer on top of Bootstrap",
  "brief": "Five components the app actually needs, each a Bootstrap composition with its own class, documented, and usable without reading the markup every time.",
  "time": "Two weekends",
  "stack": "Bootstrap, Sass, a templating layer (Blade, Twig or plain includes)",
  "steps": [
   {"text": "Inventory the screens and list the patterns that repeat three times or more.",
    "code": r"""// stat tile, empty state, data table, form field, confirm modal"""},
   {"text": "Build each one as a partial with a documented contract, not as copy-pasted markup.",
    "code": r"""<!-- partials/stat-tile.html: expects label, value, trend -->
<div class="card h-100"><div class="card-body">
  <p class="text-muted small mb-1">{{ label }}</p>
  <p class="fs-3 fw-semibold mb-0">{{ value }}</p>
</div></div>"""},
   {"text": "Put the CSS for the layer in one Sass file that uses Bootstrap variables, not new numbers.",
    "code": r""".stat-tile { border-inline-start: 4px solid var(--bs-primary); }"""},
   {"text": "Use the components on one real screen and delete the duplicated markup.",
    "code": r"""grep -c 'card-body' src/templates | sort -n   // the count before and after"""},
   {"text": "Document each component with a live example page, which is also the visual test.",
    "code": r"""/styleguide.html   // every component, both themes, keyboard reachable"""}],
  "done": ["Five components, each used at least three times on real screens.",
           "No component redefines a Bootstrap variable; all styling comes from the theme.",
           "A styleguide page renders every component in light and dark.",
           "Duplicated markup for the patterns is gone, measured by a grep count."],
  "learn": "That a component layer is a naming and documentation exercise on top of the framework, and that it only pays off if it removes duplication rather than adding a second vocabulary."},
 {"title": "An accessible modal flow with validation",
  "brief": "A two step form in modals: choose a plan, then enter details. Focus is trapped and returned, Escape is handled, validation errors are announced, and the whole flow works with the keyboard only.",
  "time": "A weekend",
  "stack": "Bootstrap 5 bundle, plain JavaScript, a form endpoint",
  "steps": [
   {"text": "Open the first modal with the API, so Bootstrap owns focus and the trap.",
    "code": r"""const first = new bootstrap.Modal('#stepOne', { backdrop: 'static', keyboard: false });
first.show();"""},
   {"text": "Move to the second step by hiding the first and showing the second in the same handler.",
    "code": r"""first.hide();
second.show();"""},
   {"text": "Validate in one place, apply the classes, and announce the error.",
    "code": r"""input.classList.add('is-invalid');
input.setAttribute('aria-invalid', 'true');
feedback.textContent = message;      // the element referenced by aria-describedby"""},
   {"text": "Return focus to the trigger when the flow ends, including on cancel.",
    "code": r"""document.querySelector('#stepTwo').addEventListener('hidden.bs.modal', () => trigger.focus());"""},
   {"text": "Test the whole flow with Tab, Shift Tab, Enter and Escape, and with a screen reader once.",
    "code": r"""// Tab never leaves the dialog while it is open
// Escape closes only where closing is safe
// focus lands back on the button that started the flow"""}],
  "done": ["Focus stays inside the open dialog and returns to the trigger on close.",
           "Every error is announced, not only coloured red.",
           "The flow completes with the keyboard alone.",
           "One copy of the Bootstrap bundle, verified in the network panel."],
  "learn": "That Bootstrap's components give you the behaviour but the flow is still your design, and accessibility is a set of small decisions about focus and announcements rather than a library you install."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "debugging",
 "practical", "debugging", "practical", "practical", "system design",
]

DIAGRAMS = {
 "concept": {
  'The grid: containers, rows, and twelve columns': {
   "svg": chain([{'t': 'Container', 's': 'sets the max width per breakpoint and centres the page', 'f': 'fails here: content outside a container touches the edge on a phone and overflows on a desktop'}, {'t': 'Row', 's': 'a flex container with negative margins that cancel column padding', 'f': 'fails here: a col outside a row has no flex parent, so the widths do nothing'}, {'t': 'Column', 's': 'takes a share of twelve units and carries the gutter as padding', 'f': 'fails here: a card class on the same element as the col fights the padding'}, {'t': 'Gutter', 's': 'spaces columns via g-* on the row, in both axes', 'f': 'fails here: margins on the columns instead of g-* produce double spacing at the edges'}, {'t': 'Content', 's': "lives inside the column, at the column's width", 'f': 'fails here: a fixed width child, an unconstrained image or a pre block causes horizontal scroll'}, {'t': 'Viewport', 's': 'decides which prefixed classes apply', 'f': 'fails here: desktop first widths look right at 1440 and break every smaller screen'}]),
   "caption": 'Four boxes that make a layout, and the two places it usually breaks.',
   "steps": steps(('Container', 'constrains the page width and centres it, with one max width per breakpoint', 'a bounded box for the content', "without a container the grid's negative margins pull content past the viewport edge, which reads as horizontal scroll on a phone"), ('Row', 'turns on flex, sets the gutter with negative margins, and wraps its columns', 'a flex line of columns', 'a col placed outside a row loses its flex context, so col-6 stops being half and the layout collapses to full width'), ('Column', 'claims units of the twelve column track and applies the gutter as padding', 'a sized flex item', 'putting card or padding utilities on the same element as col changes the box model the gutter depends on, and the columns stop aligning'), ('Gutter', 'spaces the columns horizontally and vertically from one setting on the row', 'consistent gaps between items', 'margins on individual columns instead of g-* double up at the edges and drift as the container resizes'), ('Content', 'fills the column and must be allowed to shrink', 'text, images, tables', 'a fixed width element, an img without img-fluid, or a wide table pushes the whole row wider than the viewport'), ('Viewport', 'decides which prefixed classes apply, mobile first', 'the classes that are active at this width', 'a layout designed desktop first needs a media query for every smaller screen and still breaks between the ones you tested')),
  },
  'Components: modals, dropdowns, and the JavaScript behind them': {
   "svg": chain([{'t': 'data-bs-toggle', 's': 'marks the trigger and names the target component', 'f': 'fails here: a typo in the attribute means no handler is attached and nothing happens'}, {'t': 'Bootstrap JS', 's': 'reads the attributes at load and binds the behaviour', 'f': 'fails here: the CSS loaded but not the bundle, so the page looks right and is inert'}, {'t': 'Popper', 's': 'positions dropdowns, tooltips and popovers', 'f': 'fails here: bootstrap.min.js without the bundle throws about a missing Popper'}, {'t': 'The instance', 's': 'one object per component, holding state and event listeners', 'f': 'fails here: two copies of Bootstrap means two registries, and behaviour works once then stops'}, {'t': 'Focus and aria', 's': 'the trap, the return of focus, and the hidden state', 'f': 'fails here: a custom open that toggles display leaves focus behind the overlay'}, {'t': 'Events', 's': 'shown, hidden, and the lifecycle hooks you build on', 'f': 'fails here: moving to a second modal inside hidden.bs.modal without deferring leaves focus nowhere'}]),
   "caption": 'How an attribute becomes a component, and the five places it goes quiet.',
   "steps": steps(('data-bs-toggle', 'declares that this element controls a component and which one', 'an attribute the JS reads at startup', 'a misspelled attribute is silently ignored: the element renders as a plain button with no error anywhere'), ('Bootstrap JS', 'binds click handlers and manages state for every matching element', 'an event listener and a component instance', 'shipping only the stylesheet is the most common cause of a dead button, and the console says nothing because nothing threw'), ('Popper', 'computes positions for anything that floats', 'coordinates for dropdown and tooltip placement', 'loading bootstrap.min.js instead of the bundle leaves dropdowns and tooltips broken with a console warning about Popper'), ('The instance', 'keeps the open state and the listeners for one component', 'state, and events other code can hook', 'a second copy of Bootstrap on the page creates a second registry, so the first click works and the second is handled by the other copy'), ('Focus and aria', 'move focus into the dialog, trap it, and restore it on close', 'a usable keyboard path', 'toggling display yourself instead of using the API leaves focus on the page behind, which a keyboard user discovers in seconds'), ('Events', 'fire at each lifecycle point so your code can run at the right moment', 'shown, hidden and their pre-events', 'opening the next modal inside hidden without deferring races the focus restore, and focus ends up on the body')),
  },
 },
 "company": {},
}

VIDEOS = {
 "The grid: containers, rows, and twelve columns": {
  "id": "irfbn103AzE", "title": "Bootstrap 5 Crash Course Tutorial #7 - Grid Layout (part 1)",
  "channel": "Net Ninja", "length": "11:57", "views": "204K",
  "why": "Twelve minutes on the grid with the container, row and column relationship drawn out, which is exactly the part that breaks. Part of a numbered series, so the next episode covers the breakpoint prefixes.",
 },
 "Breakpoints: one layout, three screens": {
  "id": "4sosXZsdy-s", "title": "Bootstrap 5 Crash Course | Website Build & Deploy",
  "channel": "Traversy Media", "length": "1:18:48", "views": "1.2M",
  "why": "A full page built and deployed, with the responsive classes used in context rather than listed. At 1.2M views it is the most watched Bootstrap 5 course, and the breakpoint prefixes appear throughout the build.",
 },
 "Utilities and the spacing scale": {
  "id": "7IBbewitYxA", "title": "How does Bootstrap 5 Spacing work? // Bootstrap Spacing Explained",
  "channel": "A Designer Who Codes", "length": "9:10", "views": "16K",
  "why": "Nine minutes decoding m, p, the sides and the 0 to 5 scale with the browser inspector open, which is the fastest way to stop guessing. 16K views, and the clearest explanation of the scale as a system rather than a list.",
 },
 "Forms, labels, and validation that helps": {
  "id": "86os1R4CVww", "title": "Validation - Bootstrap 5 Alpha Responsive Web Development and Design",
  "channel": "Sonar Systems", "length": "8:01", "views": "16K",
  "why": "Eight minutes on is-invalid, invalid-feedback and the novalidate attribute with the markup on screen. It was recorded during the Bootstrap 5 alpha and the validation classes have not changed since, so the technique holds.",
 },
 "Components: modals, dropdowns, and the JavaScript behind them": {
  "id": "tt5uUMQgzl0", "title": "Bootstrap 5 Crash Course Tutorial #16 - Modals",
  "channel": "Net Ninja", "length": "7:53", "views": "120K",
  "why": "Eight minutes building a modal from the data attributes to the JavaScript API, including the dismiss buttons. 120K views, and it shows both ways to open one, which is the distinction that matters when focus breaks.",
 },
 "Customising with Sass: variables, maps, and compiling": {
  "id": "nCX3QVl_PiI", "title": "Bootstrap 5 Crash Course Tutorial #19 - Customizing Bootstrap",
  "channel": "Net Ninja", "length": "16:06", "views": "202K",
  "why": "Sixteen minutes compiling from Sass and overriding variables before the import, which is the only customisation that survives an upgrade. At 202K views it is the most watched video on the topic and it uses the real build, not a CDN override.",
 },
 "Accessibility: what you get and what you still owe": {
  "id": "L5yWnROThP8", "title": "Testing Bootstrap components for accessibility",
  "channel": "Stefany Newman - Accessibility Instructor", "length": "26:05", "views": "1.2K",
  "why": "Twenty six minutes auditing Bootstrap's own components with a screen reader and keyboard, which is the honest answer to what the framework does and does not give you. A small channel at 1.2K views, and there is nothing else on YouTube that tests the components rather than praising them.",
 },
 "CSS variables and what actually ships": {
  "id": "sFcj7UGUcrE", "title": "New Bootstrap Feature - CSS Variables",
  "channel": "Coder Foundry", "length": "14:32", "views": "10K",
  "why": "Fourteen minutes on the CSS custom properties Bootstrap 5.2 added, including theming a subtree and a dark mode. 10K views, and it is the only video that treats runtime theming as separate from Sass customisation.",
 },
}

# the three standard interview concepts the page does not cover
PAGE["concepts"] += [
 {"name": "RTL and localisation",
  "body": "Bootstrap ships a separate stylesheet for right-to-left layouts, and it works because the framework's own utilities are written in logical properties: ms-3 is margin-inline-start, which becomes margin-right in a left-to-right page and margin-left in a right-to-left one. The rule that keeps a localised site from breaking is to use the logical utilities everywhere, so a margin that was on the left of an icon moves with the text instead of staying put. The markup carries the direction: dir=rtl on the html element and lang set to the actual language, which also fixes hyphenation, font selection and the screen reader's pronunciation. Three things still need attention by hand. Icons with a direction, arrows, chevrons and progress indicators, need flipping, and a logo usually does not. Numbers, prices and dates need their own formatting through Intl rather than string concatenation. And a font stack that has no glyphs for the language falls back to something the designer never saw, so the font has to be chosen per script rather than globally.",
  "code": r'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <link rel="stylesheet" href="/css/bootstrap.rtl.min.css">
  <link rel="stylesheet" href="/css/app.css">
</head>
<body>
  <!-- logical utilities: the same class works in both directions -->
  <div class="d-flex align-items-center gap-2">
    <span class="ms-2">إجمالي الطلب</span>
    <span class="badge bg-success" id="total">١٢٩٩٫٠٠</span>
  </div>

  <!-- a directional icon flips, a logo does not -->
  <svg class="icon-chevron" aria-hidden="true"><!-- chevron --></svg>
  <img src="/logo.svg" alt="Acme" class="no-flip">

  <script>
    // numbers, dates and currency formatted for the page's locale, not concatenated
    const fmt = new Intl.NumberFormat(document.documentElement.lang, {
      style: 'currency', currency: 'AED',
    });
    document.getElementById('total').textContent = fmt.format(1299);
  </script>
</body>
</html>''',
  "lang": "html"},
 {"name": "Version migration (4 to 5)",
  "body": "The move from Bootstrap 4 to 5 removed jQuery, replaced the card and form internals, and renamed a set of utilities, so it is a migration rather than an upgrade. The sequence that works is mechanical before it is manual. Take the dependency off a CDN and compile from source, so the version is in the lockfile and the diff is reviewable. Run the official migration tooling or a codemod for the renames it knows, which covers the utilities and the data attributes but not the layout decisions. Then grep for the classes that changed shape: the input group and form row markup, the media object, the custom form controls, and the spacing utilities that gained a new scale. The parts that bite hardest are the ones with no compiler: a component that renders and looks subtly wrong, which is why a visual diff of the main templates is worth more than a green test suite. Plan it as a branch with a deadline rather than a long-lived fork, because two Bootstrap versions in one app is a stylesheet war.",
  "code": r'''# the mechanical part of a 4 to 5 migration, in the order that keeps it reviewable
npm uninstall bootstrap jquery popper.js
npm install bootstrap@5 sass --save-dev          # compile from source, version in the lockfile

npx bootstrap-migrate src/ --write               # renames it knows: utilities, data attributes

# then the renames a codemod misses, checked by hand in one pass
grep -rn --include='*.html' --include='*.jsx' -E \
  'form-group|form-row|input-group-append|input-group-prepend|ml-|mr-|pl-|pr-|custom-(select|checkbox|radio|file)' src/

# the mapping applied in one commit, so the diff is a table
# ml-2 -> ms-2      mr-2 -> me-2      pl-3 -> ps-3      pr-3 -> pe-3
# form-group -> mb-3              form-row -> row g-3
# input-group-append -> input-group (children unwrapped)
# custom-select -> form-select    custom-checkbox -> form-check

npm run build && npx playwright test --grep @visual   # a visual diff, not only unit tests''',
  "lang": "bash"},
 {"name": "Browser support",
  "body": "Bootstrap 5 targets current versions of evergreen browsers and drops Internet Explorer entirely, which is the reason it could remove jQuery and use CSS custom properties. What that means in practice is a short list of things to check before promising support for an older browser: CSS variables, flexbox gap, the :is and :where selectors, and the dialog and popover elements are the features whose absence changes the layout rather than the polish. Two habits keep the support question honest. Decide the matrix from analytics rather than from habit, since supporting a browser two percent of visitors use costs more than the two percent, and state it in the project's readme so it is a decision rather than an assumption. And test the matrix automatically with a Playwright project per browser, because a polyfill that was added for a browser nobody uses is dead weight that still ships to everyone.",
  "code": r'''// playwright.config.js: the support matrix, tested rather than assumed
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    { name: 'firefox',  use: { ...devices['Desktop Firefox'] } },
    { name: 'webkit',   use: { ...devices['Desktop Safari'] } },
    { name: 'mobile',   use: { ...devices['Pixel 7'] } },
  ],
  webServer: { command: 'npm run serve', url: 'http://localhost:3000', reuseExistingServer: true },
});

// tests/support.spec.js: the features whose absence changes the layout
import { test, expect } from '@playwright/test';

test('layout features the design depends on', async ({ page }) => {
  await page.goto('/');
  const ok = await page.evaluate(() => ({
    cssVars: CSS.supports('color', 'var(--bs-primary)'),
    flexGap: CSS.supports('gap', '1rem'),
    isSelector: CSS.supports('selector(:is(a, b))'),
  }));
  expect(ok).toEqual({ cssVars: true, flexGap: true, isSelector: true });
});''',
  "lang": "javascript"},
]
