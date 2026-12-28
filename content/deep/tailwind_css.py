# -*- coding: utf-8 -*-
"""Deep page: Tailwind CSS."""
from diagrams import chain, steps

PAGE = {
 'title': 'Tailwind CSS',
 'standfirst': 'Tailwind is a stylesheet that is generated from the class names in your files. That one sentence explains the speed, the small CSS, the build step, and the bug where a class built from a variable silently does nothing.',
 'what': {
  'plain': 'Tailwind CSS is a utility framework with a compiler. You write small classes in your markup, flex, p-4, text-sm, md:grid-cols-3, and the build scans your files, finds the ones you used, and writes exactly those rules into a CSS file. There is no runtime, no component library and no theme file to keep in sync, because in version 4 the theme lives in CSS itself, in an @theme block.',
  'picture': 'A marketing site ships 14kB of CSS for the whole site, gzipped, because only the 300 classes it uses were emitted. The same team adds a badge component that builds its colour from a prop: bg-${colour}-100. The badge renders unstyled in production and perfectly in dev, and the fix is a lookup object with the four real class strings in it.',
  'aside': 'Tailwind is not a design system. It is a way to write CSS without naming things, and it will happily let you build fourteen shades of grey unless the tokens in @theme say otherwise.',
 },
 'why': {
  'problem': 'Every frontend job now asks for a component library built in a consistent visual language, and hand written CSS gets inconsistent the moment a second person touches it. Tailwind removes the naming problem, keeps spacing and colour on one scale, and ships CSS proportional to what you actually use. It is also what most React and Next.js templates ship with, so a graduate meets it in week one.',
  'before': 'Before utility frameworks, a stylesheet grew by accretion: a class per component, a new class when a component needed a tweak, and a specificity fight when two of them collided. You could not delete CSS because you could not prove it was unused. Atomic CSS inverts that: the classes are fixed, and the unused ones are never generated, so the file only grows when you use something new.',
  'aside': 'The cost is that the design decisions move into the markup. That is good for consistency and bad for reading, which is why the component extraction habits on this page matter as much as the utilities.',
 },
 'concepts': [
  {'name': 'Utility classes, and why the stylesheet stays small',
   'body': 'Every utility is one rule with one job. The build reads your source files as text, finds strings that look like class names, and emits the matching rules. Nothing you did not write is in the file, and a class you delete disappears at the next build. That is why a whole site can ship a small stylesheet while a component library ships hundreds of kilobytes of rules the page never uses. The second consequence is that there is no cascade to fight: two utilities that set the same property are resolved by their order in the generated file, not by where you wrote them, which is why conflicting utilities on one element are a mistake to be fixed rather than a fight to be won. The third is that the design decisions move into the markup, where they are visible in review. That is the trade: a page of class names reads badly and behaves consistently, and the consistency is worth more once a second person edits the page.',
   'lang': 'html',
   'code': """<div class="mx-auto max-w-5xl px-6 py-12">
  <h1 class="text-3xl font-semibold tracking-tight text-slate-900">Invoices</h1>
  <p class="mt-2 text-sm text-slate-500">Everything you have sent this quarter.</p>
  <a href="/invoices/new"
     class="mt-6 inline-flex items-center gap-2 rounded-md bg-slate-900 px-4 py-2
            text-sm font-medium text-white hover:bg-slate-700
            focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900">
    New invoice
  </a>
</div>

<!-- the same thing in hand written CSS, which is fine until the third variation -->
<style>
  .page { margin-inline: auto; max-width: 64rem; padding: 3rem 1.5rem; }
  .page-title { font-size: 1.875rem; font-weight: 600; letter-spacing: -0.025em; }
  .page-sub { margin-top: 0.5rem; font-size: 0.875rem; }
</style>

<!-- and the reason it stays small: this class does not exist until you write it -->
<div class="p-17">17 units of spacing, from the --spacing multiplier</div>""",
  },
  {'name': 'Design tokens in CSS: @theme, spacing and the colour palette',
   'body': 'In version 4 the theme is CSS, not a JavaScript config. @theme defines custom properties, and Tailwind turns each one into a utility and a CSS variable you can use anywhere: --color-brand-500 becomes bg-brand-500, text-brand-500 and var(--color-brand-500). Spacing is a single multiplier, --spacing, which defaults to 0.25rem, so p-4 is that multiplier times four and p-17 works without being declared anywhere. Colours are in oklch, which is why the default palette looks more even than the old one and why an opacity variant is a colour-mix rather than a hand written rgba. The discipline that matters is to keep the token set small and semantic: a brand ramp, a neutral ramp, a danger ramp, and then components that use those rather than reaching for slate-400 in one file and gray-400 in another. A token added to @theme is a decision; a raw palette class in a component is a decision nobody reviewed.',
   'lang': 'css',
   'code': """@import "tailwindcss";

@theme {
  --color-brand-50: oklch(0.97 0.02 250);
  --color-brand-500: oklch(0.62 0.18 250);
  --color-brand-600: oklch(0.55 0.17 250);
  --font-display: "Satoshi", ui-sans-serif, system-ui;
  --spacing: 0.25rem;              /* p-4 = 1rem, p-17 = 4.25rem */
  --breakpoint-3xl: 120rem;        /* a new 3xl: variant */
  --radius-card: 0.875rem;
}

/* use the tokens in custom CSS without guessing values */
.card {
  border-radius: var(--radius-card);
  background: --alpha(var(--color-brand-50) / 60%);
  margin: --spacing(6);
}

/* every token is also a utility, and a variable you can read at runtime */
/* <div class="bg-brand-500 text-brand-50 rounded-[var(--radius-card)]"> */
/* getComputedStyle(el).getPropertyValue('--color-brand-600') */""",
  },
  {'name': 'Arbitrary values: the escape hatch, and what it costs',
   'body': 'Square brackets take any value: w-[37px], bg-[#0b5cff], grid-cols-[1fr_2fr], text-[13px]. Arbitrary properties go further and let you set something Tailwind has no utility for: [mask-type:luminance], [scrollbar-width:thin]. Arbitrary variants let you style a descendant or a state without a plugin: [&>li]:mt-2, [&:nth-child(3)]:border-0. The escape hatch is genuinely useful and it is also the place where a design system leaks. A one-off 37px is fine; the fourth 37px should be a token, because arbitrary values are invisible to the theme, cannot be renamed, and do not appear in any list of what the system allows. The mechanical rule is that the value has to appear literally in a file the scanner reads, so it cannot be assembled from a variable, and the convention worth adopting is to grep for `-[` in review and ask whether each one is a one-off or a missing token.',
   'lang': 'html',
   'code': """<!-- one-off values, when the design really is one-off -->
<div class="w-[37px] bg-[#0b5cff] grid-cols-[1fr_2fr] text-[13px]">Fits in 37px</div>

<!-- a property Tailwind has no utility for -->
<div class="[mask-type:luminance] [scrollbar-width:thin]">Scrolls thin</div>

<!-- arbitrary variants: a child selector or a structural state, no plugin needed -->
<ul class="[&>li]:mt-2 [&>li:last-child]:mt-0">
  <li>One</li>
  <li>Two</li>
</ul>

<!-- the same thing as a token, which is what the fifth occurrence should become -->
@theme {
  --spacing-gutter: 37px;
  --color-electric: #0b5cff;
}
<!-- <div class="w-gutter bg-electric"> -->

<!-- and what does not work: the scanner never sees the assembled string -->
<!-- <div class={`w-[${width}px]`}>  no rule is generated -->""",
  },
  {'name': 'Layout with flex, grid and container queries',
   'body': 'Layout is where Tailwind earns its keep, because the classes map one to one onto CSS you already know: flex, items-center, justify-between, gap-4, grid, grid-cols-12, col-span-4. The breakpoints are mobile first: an unprefixed class applies everywhere, sm: and up override it, and there is no max-width thinking unless you write max-lg: on purpose. Container queries are first class in version 4, with no plugin: mark a wrapper @container and style children with @sm:, @md:, @lg: based on that wrapper width rather than the viewport. That is the difference between a card that looks right in a sidebar and one that only looks right on a wide screen. The other habit that saves an afternoon is min-w-0 on a flex or grid child that contains text, because the default minimum size is the content width and a long string will push the layout wider than its container instead of wrapping.',
   'lang': 'html',
   'code': """<!-- page shell: sidebar on desktop, stacked on mobile -->
<div class="grid grid-cols-1 gap-6 lg:grid-cols-[16rem_1fr]">
  <aside class="hidden lg:block">Filters</aside>
  <main class="min-w-0">Invoices</main>     <!-- min-w-0 stops grid blowout -->
</div>

<!-- container query: the card adapts to its slot, not the window -->
<div class="@container">
  <article class="flex flex-col gap-3 @md:flex-row @md:items-center">
    <img class="h-24 w-24 shrink-0 rounded-lg object-cover" src="/shoe.jpg" alt="" />
    <div class="min-w-0">
      <h3 class="truncate text-sm font-medium">Trail Runner 4</h3>
      <p class="text-xs text-slate-500">Ships in 2 days</p>
    </div>
  </article>
</div>

<!-- the same card in a narrow slot: no viewport breakpoint can express this -->
<div class="grid gap-4 xl:grid-cols-[20rem_1fr]">
  <aside class="w-80"><!-- @container card here: it goes vertical, by its own width --></aside>
</div>""",
  },
  {'name': 'Variants: hover, focus, group, peer and dark mode',
   'body': 'A variant is a prefix that changes when a rule applies, and they stack left to right: md:hover:bg-brand-600 means at the md breakpoint and above, on hover. group lets a parent state style its children (group plus group-hover:), peer does the same for a sibling that comes before it (peer plus peer-checked:), and data- and aria- variants style from attributes you already have: data-[state=open]:, aria-expanded:. Version 4 added not-*, has-* and starting-style, which covers most of what used to need JavaScript. Dark mode in version 4 is a custom variant you declare yourself, which is a change from version 3 where it was a config flag. The failure to avoid is a hover-only affordance: hover does not exist on a touch screen, so anything revealed on hover also needs a focus and a tap path, and focus-visible is the variant that proves the keyboard path works.',
   'lang': 'css',
   'code': """@import "tailwindcss";

/* class based dark mode in v4: declared, not configured */
@custom-variant dark (&:where(.dark, .dark *));

/* in the markup */
/* <div class="group rounded-lg p-4 hover:bg-slate-50 dark:hover:bg-slate-800">
     <h3 class="text-slate-900 group-hover:text-brand-600 dark:text-slate-100">Order 4471</h3>
   </div>
   <input id="ship" type="checkbox" class="peer sr-only" />
   <label for="ship" class="peer-checked:font-semibold peer-checked:text-brand-600">Ship today</label>
   <button data-state="open" class="data-[state=open]:rotate-180">v</button>
   <div class="not-has-[img]:pt-6 has-[img]:pt-0">No image, so more padding</div>
   <button class="focus-visible:outline-2 focus-visible:outline-offset-2">Save</button> */""",
  },
  {'name': 'RTL: logical properties instead of left and right',
   'body': 'A page written with ml-4, text-left, left-0 and border-l is a page that breaks in Arabic or Hebrew, and the fix is not a second stylesheet: it is logical properties, which Tailwind exposes as their own utilities. ms- and me- are margin at the start and end of the writing direction, ps- and pe- are padding, start-0 and end-0 are inset, text-start and text-end are alignment, and rounded-s, border-s and the rest follow the same pattern. With dir="rtl" on the html element, all of them flip and nothing else changes. The things that still need attention are the ones CSS cannot infer: an icon that points right should be mirrored, a chevron in a breadcrumb should be, and a logo should not be; numbers, dates and code stay left to right inside right to left text; and a transform written with translate-x goes the wrong way unless you flip it too, which the rtl: and ltr: variants exist for. The rule to adopt is to treat a physical ml- or left- in review as a bug unless there is a comment saying why.',
   'lang': 'html',
   'code': """<!-- wrong in RTL: physical sides -->
<div class="ml-4 pl-6 text-left border-l-2 border-slate-200">Ship to Dubai</div>

<!-- right in both directions: logical sides, same markup, dir on <html> -->
<html dir="rtl" lang="ar">
<div class="ms-4 ps-6 text-start border-s-2 border-slate-200">Ship to Dubai</div>

<!-- inset and rounding follow the writing direction too -->
<div class="absolute start-0 top-0 rounded-s-lg">New</div>

<!-- a transform has no direction: flip it with the rtl: variant -->
<svg class="rtl:-scale-x-100" viewBox="0 0 16 12"><path d="M1 6h14M9 1l6 5-6 5" stroke="currentColor" fill="none"/></svg>

<!-- numbers, code and dates stay left to right inside RTL text -->
<span dir="ltr" class="inline-block">2026-12-28</span>

<!-- and the one thing CSS cannot fix: a chevron that should not mirror -->
<svg class="rtl:scale-x-100" aria-label="Acme"><use href="#logo"/></svg>""",
  },
  {'name': 'Components, @apply, and keeping class lists sane',
   'body': 'A class list is fine at five utilities and unreadable at thirty, so the first extraction is a component, not a CSS class: put the markup in a React component with a props interface, and the long list lives in one place with a name that means something. @apply is the second tool, and it exists for the cases where you cannot add a component: styling a third party widget, a markdown renderer output, or an email template. What does not work is @apply as a general strategy, because it recreates the class naming problem Tailwind removed, and in version 4 it needs @reference in a scoped style block. For variants of one component, keep the strings in a lookup object or use a small helper, never string interpolation, because the scanner has to see the finished class name in a file. The test of a healthy component is that a designer can change a variant by reading one object rather than grepping the codebase for a hex value.',
   'lang': 'tsx',
   'code': """// the component is the abstraction. props are the variants.
const tone = {
  neutral: "bg-slate-100 text-slate-700",
  success: "bg-emerald-100 text-emerald-800",
  danger: "bg-rose-100 text-rose-800",
} as const;

export function Badge({ tone: t = "neutral", children }: { tone?: keyof typeof tone; children: React.ReactNode }) {
  return <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs ${tone[t]}`}>{children}</span>;
}

// @apply only where a component is impossible: third party markup you do not control
@reference "../app.css";
.select2-container .select2-selection {
  @apply rounded-md border border-slate-300 px-3 py-2 text-sm;
}

// and the variant that needs a conditional class, kept readable
export function Field({ invalid, ...rest }: { invalid?: boolean } & React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...rest}
      aria-invalid={invalid || undefined}
      className={invalid ? "border-rose-500 focus-visible:outline-rose-600"
                         : "border-slate-300 focus-visible:outline-slate-900"}
    />
  );
}""",
  },
  {'name': 'Customising it: @utility, @custom-variant and plugins',
   'body': 'Three extension points cover almost everything. @theme adds tokens, which become utilities automatically. @utility adds a custom utility that works with every variant, so hover:tab-4 and lg:tab-4 exist without you writing them. @custom-variant adds a variant from a selector, which is how dark mode, a brand theme or a print style gets its prefix. A JavaScript plugin still exists for the rare case of generating many utilities from a data structure, and @config lets a project keep an old JavaScript config while migrating. What you should not do is reach for a plugin when a token would do, because a plugin is code that runs at build time and a token is a declaration someone can read. The order to try is token, then @utility, then @custom-variant, then a plugin, and if a design request needs none of them it is probably a component.',
   'lang': 'css',
   'code': """@import "tailwindcss";

/* a utility that composes with variants: hover:, md:, focus: */
@utility tab-4 {
  tab-size: 4;
}

/* a variant from a data attribute, so theme-midnight:bg-black works */
@custom-variant theme-midnight (&:where([data-theme="midnight"] *));

/* a semantic token that generates text-balance, bg-brand-soft and so on */
@theme {
  --color-brand-soft: oklch(0.96 0.03 250);
  --text-balance: 1.05;
}

/* old config still works while you migrate */
/* @config "../tailwind.config.js"; */

/* and a plugin, only when a data structure has to become many utilities */
/* import plugin from "tailwindcss/plugin";
   plugin(({ addUtilities }) => addUtilities({ ".break-anywhere": { "overflow-wrap": "anywhere" } })) */""",
  },
  {'name': 'Class detection, dynamic names and build size',
   'body': 'The scanner reads your files as plain text and looks for strings that could be class names. It does not run your code, so it cannot know what a template literal will produce at runtime. bg-${colour}-500 is not a class name in the file, it is a fragment, and no rule is emitted for it. The docs are blunt about this: do not construct class names dynamically. Write the full strings in a map and pick one, or if the class genuinely cannot appear in source, force it with @source inline(), which also takes variants and ranges. Build size follows from the same rule: only detected classes are emitted, so the size of the CSS is a function of what you wrote, and a safelist full of ranges is how a small file becomes a large one. The related trap is a class name that appears in a comment or in documentation: the scanner cannot tell it from real usage, so it ships a rule nothing uses.',
   'lang': 'tsx',
   'code': """// broken: no rule is generated, so the badge has no background in production
<span className={`bg-${colour}-100 text-${colour}-800`}>New</span>

// fixed: full class strings, so the scanner sees them
const badge = {
  green: "bg-emerald-100 text-emerald-800",
  amber: "bg-amber-100 text-amber-800",
  rose: "bg-rose-100 text-rose-800",
} as const;
<span className={badge[status]}>New</span>

/* app.css: force a class that really cannot appear in source,
   for example one built by a CMS or a markdown plugin */
@import "tailwindcss";
@source inline("{hover:,focus:,}underline");
@source inline("{hover:,}bg-red-{50,{100..900..100},950}");

/* and tell the scanner where the files are, when they are outside the default */
@source "../packages/ui/src/**/*.{ts,tsx}";""",
  },
  {'name': 'Performance: build time, output size, and what the page pays',
   'body': 'Tailwind has no runtime, so the performance question is three separate ones. Build time: the scanner walks the files you point it at, and a project that lets it walk node_modules, a generated JSON dump or a vendored bundle pays for it on every build; @source narrows the set, and a build that used to be instant is usually a directory that appeared in the scan. Output size: the CSS is proportional to the distinct classes used, so a component with a long arbitrary-value list, or a safelist with ranges, is how a small file grows. What the page pays: the CSS is small but the HTML is not, because the class strings are in the markup, repeated in every instance and shipped uncompressed on the wire unless the server compresses it, and a page with a hundred identical cards carries the same forty class names a hundred times before gzip. The practical checks are the built file size in CI, the number of bytes of HTML per component, and a real-device measurement, because a framework that is fast to build can still ship a slow page.',
   'lang': 'bash',
   'code': r"""# the built file, and what is actually in it
npx @tailwindcss/cli -i app.css -o dist/app.css --minify
ls -l dist/app.css | awk '{print $5/1024 " kB"}'

# the classes that take the most space: long arbitrary values are the usual answer
grep -o '\.\S\+' dist/app.css | awk '{print length, $0}' | sort -rn | head -10

# a build that suddenly slowed: what is being scanned
# @source lines in app.css, and the default scan of the project directory
# a vendored bundle, a generated JSON, or a fixtures folder in the tree is the cause

# the check that catches a safelist that got out of hand
grep -c '^\.' dist/app.css        # distinct classes emitted
grep -o 'bg-red-[0-9]\+' dist/app.css | sort -u | wc -l   # 10 shades you never used

# and the page's own cost: compress the HTML, then measure
curl -s -H 'Accept-Encoding: gzip' -o /dev/null -w '%{size_download} bytes\n' https://example.com/""",
  },
  {'name': 'Shipping a design system: tokens, contrast and testing',
   'body': 'A design system in Tailwind is three things: a small token set in @theme, a rule that components use tokens rather than raw palette classes, and a test that keeps both true. The token set is where you decide how many greys exist, what the brand ramp is, and what a card radius means. Contrast is not a token problem you can eyeball: text-slate-400 on white fails WCAG AA at small sizes, and dark mode inverts which combinations fail. Then the unglamorous parts: a visible focus ring on every interactive element, motion behind prefers-reduced-motion, and a visual regression run so a token change is reviewed as a diff instead of discovered in production. The test that holds the most value is the cheapest one: a lint rule that forbids raw palette classes outside the token file, because it turns the convention into something CI enforces rather than something a reviewer remembers.',
   'lang': 'css',
   'code': """@theme {
  /* one neutral ramp, one brand ramp, one danger ramp. nothing else. */
  --color-ink: oklch(0.21 0.01 260);
  --color-paper: oklch(0.99 0.002 260);
  --color-brand-600: oklch(0.55 0.17 250);
  --color-danger-600: oklch(0.55 0.19 25);
}

/* accessible by default: a visible ring, and motion that respects the OS */
@layer base {
  :focus-visible { outline: 2px solid var(--color-brand-600); outline-offset: 2px; }
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
  }
}

/* tests that hold the system together */
/* 1. axe-core in Playwright: zero serious contrast violations per page
   2. visual regression on the component library, one snapshot per variant
   3. a lint rule: no bg-slate-* outside the token file            */""",
  },
 ],
}

PAGE['worked'] = [
  {'title': 'The badge that was invisible in production',
   'problem': 'A status badge took a colour name as a prop and built its classes with a template literal. It looked right in development on every status. In the production build, three of the four statuses rendered as plain text with no background, and the QA pass had only checked "paid".',
   'steps': [
    {'text': 'Reproduce it with a production build, not the dev server, because the two generate classes differently.',
     'code': """npm run build && npx serve dist
# or in Next.js: npm run build && npm start
# the "pending" badge has no background: no bg-amber-100 rule was emitted"""},
    {'text': 'Prove the cause: search the built CSS for the class the browser asked for.',
     'code': """grep -c "bg-amber-100" dist/assets/*.css
# 0     -> never generated
grep -c "bg-emerald-100" dist/assets/*.css
# 1     -> this one survives only because it appears as a full string elsewhere"""},
    {'text': 'Replace the interpolation with a lookup of complete class strings.',
     'code': """const badge = {
  paid: "bg-emerald-100 text-emerald-800",
  pending: "bg-amber-100 text-amber-800",
  failed: "bg-rose-100 text-rose-800",
} as const;
<span className={`rounded-full px-2 text-xs ${badge[status]}`}>{status}</span>"""},
    {'text': 'Add the test that would have caught it: every variant renders with a real background.',
     'code': """for (const s of ["paid", "pending", "failed"]) {
  render(<Badge status={s} />);
  expect(screen.getByText(s)).not.toHaveStyle({ backgroundColor: "rgba(0, 0, 0, 0)" });
}
// and in CI: every class string in the map exists in the built CSS file"""},
    {'text': 'Check the size did not jump, since three more class strings were added.',
     'code': """# before 13.8kB gzip, after 13.9kB: two rules, not a safelist"""}],
   'final': 'A badge with a closed set of variants, a test per variant, and a CI check that the strings exist in the built CSS. The dev-only illusion is gone because the check runs against a production build.'},
  {'title': 'The white flash before dark mode',
   'problem': 'A dashboard had a theme toggle that stored the choice in localStorage. Every reload showed a white page for about 200ms, then snapped to dark. Users called it a flicker; the accessibility review called it a photosensitivity risk.',
   'steps': [
    {'text': 'Confirm the order of events: the HTML paints before any module script runs, so the class lands too late.',
     'code': """<!-- what the page had -->
<script type="module" src="/src/main.tsx"></script>
<!-- main.tsx applied the theme in a useEffect, after the first paint -->"""},
    {'text': 'Declare the dark variant, because in version 4 the class strategy does not exist until you write it.',
     'code': """/* app.css */
@import "tailwindcss";
@custom-variant dark (&:where(.dark, .dark *));"""},
    {'text': 'Put a tiny blocking script in the head that sets the class from storage or the OS setting before the first paint.',
     'code': """<script>
  (function () {
    var saved = localStorage.getItem("theme");
    var dark = saved ? saved === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.classList.toggle("dark", dark);
    document.documentElement.style.colorScheme = dark ? "dark" : "light";
  })();
</script>"""},
    {'text': 'Keep the toggle honest: the server cannot know the theme, so read the DOM on mount instead of assuming a value.',
     'code': """const [dark, setDark] = useState<boolean | null>(null);
useEffect(() => setDark(document.documentElement.classList.contains("dark")), []);
if (dark === null) return <div className="h-9 w-9" />;   // same box, no jump"""},
    {'text': 'Measure it: a cold load with the cache cleared, watching the first paint colour.',
     'code': """// before: first paint #ffffff, .dark applied at about 210ms
// after: first paint #0b0f14, no transition on load"""}],
   'final': 'A theme applied before the first paint by a script that cannot wait for React, and a toggle that reads the DOM instead of assuming a value.'},
]

PAGE['worked'] += [
  {'title': 'The stylesheet that grew from 14kB to 92kB',
   'problem': 'A team added a "design system refresh" and the CSS bundle went from 14kB gzip to 92kB. Nobody could name the commit that did it, because every commit looked small and the bundle was only measured at release.',
   'steps': [
    {'text': 'Measure per commit instead of per release: record the built CSS size in CI on every pull request.',
     'code': """# .github/workflows/ci.yml
- run: npm run build
- run: |
    size=$(gzip -c dist/assets/*.css | wc -c)
    echo "css_gzip_bytes=$size" >> $GITHUB_OUTPUT
    test $size -lt 25000 || (echo "CSS budget exceeded: $size" && exit 1)"""},
    {'text': 'Find what was emitted: group the rules in the built file by prefix and count them.',
     'code': """grep -o '^\\.[a-z-]*' dist/assets/*.css | sort | uniq -c | sort -rn | head -20
#  1841 .bg-red-
#  1841 .text-red-
#    62 .flex"""},
    {'text': 'Trace the red flood to a safelist written as a range, which generates every shade for every variant.',
     'code': """@source inline("{hover:,focus:,}bg-red-{50,{100..900..100},950}");
/* 10 shades x 3 variants x 2 properties = hundreds of rules nobody uses */"""},
    {'text': 'Delete the range and replace it with the three classes the CMS actually emits.',
     'code': """@source inline("bg-red-50 bg-red-600 text-red-700");"""},
    {'text': 'Lock it in with a budget in CI and a note in the pull request template.',
     'code': """# css_gzip_bytes: 92,140 -> 15,980
# budget 25,000, enforced on every pull request"""}],
   'final': 'A CSS budget in CI, a safelist with three entries instead of a range, and a per-pull-request number so the next growth is caught the day it happens.'},
  {'title': 'The utility that would not override the library',
   'problem': 'A team dropped a date picker library into a form. Its stylesheet loaded after the app CSS and beat every utility: the input stayed 40px tall with its own border no matter which classes were added, and the developer response was to sprinkle !important until the file was unmaintainable.',
   'steps': [
    {'text': 'Look at the cascade instead of guessing: which rule wins, and why.',
     'code': """// devtools: the winning rule is .datepicker input { height: 40px; }
// it is unlayered, and unlayered styles beat layered ones"""},
    {'text': 'Import the library into a lower layer so Tailwind utilities keep the last word.',
     'code': """/* app.css */
@import "tailwindcss";
@layer components {
  @import "datepicker/dist/datepicker.css" layer(components);
}"""},
    {'text': 'Where the library cannot be layered, style it once in a scoped block with @apply, instead of per instance.',
     'code': """@reference "../app.css";
.datepicker input {
  @apply h-10 rounded-md border border-slate-300 px-3 text-sm;
}"""},
    {'text': 'Keep the ! modifier for the one case it is meant for: a single property that must win.',
     'code': """<input class="h-10! border-slate-300!" />
<!-- grep for "!": if it appears more than a handful of times, the layering is wrong -->"""},
    {'text': 'Write the check: a screenshot test of the form at two widths, so a regression is visible.',
     'code': """// playwright: expect(form).toHaveScreenshot("datepicker.png", { maxDiffPixels: 20 })"""}],
   'final': 'A library in its own layer, one scoped block instead of scattered overrides, and a visual test on the component that kept breaking.'},
]

PAGE['mistakes'] = [
  {'title': 'Building class names out of variables',
   'wrong': 'const cls = `bg-${colour}-100 text-${colour}-800`;\n<span className={cls}>Paid</span>',
   'right': 'a lookup of complete class strings, or @source inline() when the class truly cannot appear in source',
   'why': 'The compiler scans files as text and never runs your code, so a fragment produces no rule, and the element renders unstyled while the dev server appears to work because its cache is warmer and its class set is larger. You find it in a production build, not in development: grep the built CSS for the class the browser asked for and you get zero matches. Write the full strings, keep the set small, and add a CI check that every variant string exists in the built file.'},
  {'title': 'Rebuilding a component library in CSS with @apply',
   'wrong': '@layer components {\n  .btn { @apply rounded-md px-4 py-2 text-sm font-medium; }\n  .btn-primary { @apply btn bg-brand-600 text-white; }\n}',
   'right': 'a component with props, and @apply only where a component is impossible',
   'why': 'You get the naming problem back, plus a second source of truth: the class list in the component and the CSS block drift, and every new variant needs a new class name that nobody can remember. You find it as a .btn-primary rule with four overrides below it, and as a designer asking for a variation that already exists under a different name. Keep variants as complete class strings in a map, and reserve @apply for third party markup and markdown output you cannot put a component around.'},
  {'title': 'Fighting the cascade with !important',
   'wrong': '<input class="h-10! border-slate-300! text-sm!" />',
   'right': 'put the library in a layer, and style it once in a scoped block',
   'why': 'Every !important raises the cost of the next change, and a third party stylesheet loaded unlayered beats your layered utilities no matter how many you add. You find it by counting: grep the source for "!" and if it appears more than a handful of times, the layering is the real problem. Import library CSS into a named layer, or wrap it in one scoped block with @apply, and keep the modifier for the single property that genuinely has to win.'},
  {'title': 'Removing the focus outline',
   'wrong': '<button class="focus:outline-none">Save</button>',
   'right': '<button class="focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600">Save</button>',
   'why': 'A keyboard user loses the only signal of where they are, which is a WCAG failure and, on a form, a support ticket you cannot reproduce with a mouse. You find it in an accessibility audit or in a keyboard test that nobody runs, and the fix is not a nicer outline but a visible one: style :focus-visible so mouse clicks stay clean and keyboard focus is loud.'},
  {'title': 'Reaching for arbitrary values instead of tokens',
   'wrong': '<div class="p-[13px] text-[15px] text-[#2b2b2b] rounded-[7px]">',
   'right': '<div class="p-3 text-sm text-ink rounded-lg">, with the tokens defined in @theme',
   'why': 'Arbitrary values are the escape hatch, and a codebase full of them has no scale left: thirteen paddings and nine greys, none of which can be changed in one place. You find it when a brand refresh turns into a search and replace, or when two cards that should match are 1px apart. Define the tokens you need in @theme, use them by name, and let the arbitrary value be the exception a reviewer can see in the diff.'},
]

PAGE['interview'] = [
  {'q': 'How does Tailwind decide which CSS to generate?',
   'a': 'It scans the source files it can find, matches strings that look like class names, and emits only the rules for the candidates it found. There is no runtime and no purge step you configure in version 4: automatic content detection handles the normal case, and @source adds paths it missed. That is why the CSS file is proportional to what the markup uses.'},
  {'q': 'What changed in version 4 that I should know about?',
   'a': 'Configuration moved into CSS: @theme replaces tailwind.config.js, and every token becomes a CSS variable as well as a utility. The engine was rewritten, with full builds around 3.8x faster and incremental builds without new CSS in microseconds. Container queries, @starting-style, not-* and 3D transforms are built in, colours moved to oklch, and dark mode became a custom variant you declare rather than a config flag.'},
  {'q': 'Container queries or media queries?',
   'a': 'Media queries answer "how wide is the window", container queries answer "how wide is the box I am in". For components that appear in a sidebar, a grid cell and a full width page, container queries are the correct tool, and in version 4 they are first class: @container on the parent, @sm: and @md: on the children. I still use breakpoints for page level layout.'},
  {'q': 'A class is in the markup but the element is unstyled in production. How do you find out why?',
   'a': 'First I check whether the rule exists at all: grep the built CSS for the exact class. If it is missing, the class name was probably built from a variable or the file was not scanned, which @source fixes. If it exists and still loses, it is a cascade problem: an unlayered third party stylesheet, a specificity fight, or the wrong variant prefix for the state I am in.'},
  {'q': 'How do you do dark mode in version 4?',
   'a': 'Declare the variant: @custom-variant dark (&:where(.dark, .dark *)); then toggle the dark class on the html element. To avoid a flash, a small blocking script in the head sets that class from localStorage or prefers-color-scheme before the first paint. The toggle reads the DOM on mount rather than assuming a value the server could not know.'},
  {'q': 'When do you use @apply and when do you write a component?',
   'a': 'A component almost always: it gives the variants a name, a typed props interface and one place to change. @apply is for the cases where no component is possible, third party widget markup, a markdown renderer output, an email template. In version 4 it also needs @reference inside scoped style blocks so the theme is available.'},
  {'q': 'How do you debug a specificity conflict with a library?',
   'a': 'In devtools I find the winning rule and check whether it is layered. If the library is unlayered, it beats layered utilities, so I import its CSS into a layer, or style it once in a scoped block with @apply. I avoid !important because each one makes the next conflict harder, and I keep a screenshot test on the component that keeps breaking.'},
  {'q': 'How would you keep a design system consistent across three apps?',
   'a': 'One token file in a shared package, consumed by each app through @import, with @theme defining the ramps, radii and fonts and nothing else allowed in components. Then enforcement: a lint rule that bans raw palette classes outside the token file, a contrast check in CI, and visual regression on the shared component library so a token change is reviewed as a diff.'},
  {'q': 'How do you keep the CSS bundle small?',
   'a': 'Use the classes, delete the components you stopped using, and be suspicious of safelists. @source inline() is necessary for classes that cannot appear in source, but a range like bg-red-{50,{100..900..100},950} generates hundreds of rules nobody uses. I put a gzip budget in CI so the number is visible on every pull request, not at release.'},
  {'q': 'How would you share a Tailwind setup across a monorepo?',
   'a': 'A package that exports the CSS entry with the @theme block and any @utility and @custom-variant declarations, imported by each app, plus @source entries for the UI package so its classes are detected even though it is in node_modules or a workspace path. The apps own their content paths and their budgets, the package owns the tokens.'},
]

PAGE['practice'] = [
  {'task': 'Build a pricing card that appears in three places: a sidebar, a two column grid and a full width hero. Make one component that adapts to each slot without viewport breakpoints, and prove it with a screenshot at three container widths.',
   'good': 'One component using @container and @sm:/@md: variants, three screenshots from the same viewport width with different containers, and a note on why a media query could not do it.'},
  {'task': 'Take a component with a colour prop and break it the way this page describes, then fix it and add the CI check that catches the class of bug.',
   'good': 'The broken version failing in a production build and working in dev, the fixed version with complete class strings, and a CI step that greps the built CSS for every variant string.'},
  {'task': 'Give a page a dark mode with no flash, then measure the first paint colour on a cold load with the theme set to dark.',
   'good': 'The blocking head script, the @custom-variant declaration, a toggle that reads the DOM, and a trace showing the first paint already dark. A good answer explains why the effect was too late.'},
]

PAGE['next'] = [
  ('Tailwind CSS documentation', 'https://tailwindcss.com/docs'),
  ('Theme variables', 'https://tailwindcss.com/docs/theme'),
  ('Detecting classes in source files', 'https://tailwindcss.com/docs/detecting-classes-in-source-files'),
  ('Tailwind CSS v4.0 release notes', 'https://tailwindcss.com/blog/tailwindcss-v4'),
]

COMPANY = [
 {'title': 'The brand refresh that took three weeks instead of one',
  'context': 'A team of six had been on Tailwind for two years. A rebrand changed the primary colour, the corner radius and the body font. The estimate was a week. It took three, because the app had 41 distinct greys, 14 radii and 9 font sizes, none of which came from a token: they came from whichever shade looked right in the pull request that added each screen.',
  'flow': [
   {'step': 'The first pass was a search and replace on class names, which missed every arbitrary value and every dark mode override.',
    'code': """// survived the search and replace
<div class="rounded-[7px] bg-[#2b2b2b] dark:bg-[#151515] p-[13px]">"""},
   {'step': 'The team counted the problem before fixing it: distinct colour values in source, grouped by frequency.',
    'code': """grep -rhoE "(bg|text|border)-(slate|gray|zinc|neutral|stone)-[0-9]+" src | sort | uniq -c | sort -rn | head
# 41 distinct values across 5 palettes"""},
   {'step': 'They replaced the palette with six semantic tokens and made the components use them by name.',
    'code': """@theme {
  --color-ink: oklch(0.21 0.01 260);
  --color-ink-muted: oklch(0.45 0.01 260);
  --color-paper: oklch(0.99 0.002 260);
  --color-brand-600: oklch(0.55 0.17 250);
  --color-danger-600: oklch(0.55 0.19 25);
  --color-line: oklch(0.9 0.005 260);
}"""},
   {'step': 'A lint rule stopped the next raw palette class from landing, which is what made the change stick.',
    'code': """// eslint rule: no-restricted-syntax, error on /^(bg|text|border)-(slate|zinc|gray)-/
// 1,208 violations on day one, 0 by the end of the second week"""}],
  'failures': [
   {'what': 'The tokens were added but nothing enforced them.',
    'why': 'A token file only helps if components cannot bypass it, and with utility classes bypassing it is one keystroke away, so the same drift returns in the next sprint.',
    'fix': 'Make the bypass fail review: a lint rule that bans raw palette classes outside the token file, with the allowlist being the token file itself.'},
   {'what': 'The migration searched for class names instead of mapping to meaning.',
    'why': 'text-slate-500 in a caption and text-slate-500 on a disabled button mean different things, and a mechanical replacement gave both the same token, which the designers caught in review.',
    'fix': 'Map by role, not by value: caption, body, muted, disabled. Six roles cover almost every case, and each one is a decision someone made once.'},
   {'what': 'Dark mode had its own hard coded colours that nobody counted.',
    'why': 'Every dark:bg-[#151515] was invisible to a search for the old brand colour, so the dark theme shipped with the old radius and the old grey.',
    'fix': 'Derive dark mode from the same tokens by overriding the token values under .dark, so there is one place to change and nothing to search for.'}],
  'question': 'If the brand colour changed tomorrow, how many files would you open, and how would you know you found them all?'},
 {'title': 'The library upgrade that broke every form',
  'context': 'A date picker library released a minor version. The team upgraded, and every form using it rendered with 40px inputs, doubled borders and a clipped calendar, on a build where the app CSS had not changed at all. Two developers spent a day adding !important classes before anyone looked at the cascade.',
  'flow': [
   {'step': 'The library had moved its stylesheet from a low specificity selector to one that also matched a wrapper class the app used.',
    'code': """/* before */ .datepicker input { height: 34px; }
/* after  */ .dp-root .dp-input { height: 40px; }   /* now beats the utility */"""},
   {'step': 'The app had no layer for third party CSS, so library rules sat unlayered and won against every layered utility.',
    'code': """@import "tailwindcss";
/* unlayered: wins over utilities no matter the order */"""},
   {'step': 'The fix was to import the library into a layer and stop patching per instance.',
    'code': """@layer components {
  @import "datepicker/dist/datepicker.css" layer(components);
}"""},
   {'step': 'A screenshot test on the form was added, because the previous upgrade had been checked on one page by eye.',
    'code': """await expect(page.getByTestId("booking-form")).toHaveScreenshot({ maxDiffPixels: 25 });"""}],
  'failures': [
   {'what': 'The first response was !important on every utility that lost.',
    'why': 'It fixes the instance and raises the cost of the next upgrade, because the next library version will change specificity again and the overrides will not be in the diff.',
    'fix': 'Fix the layer, not the instance: import library CSS into a named layer so utilities keep the last word, and keep ! for the one property that must win.'},
   {'what': 'The upgrade was verified on the page that used the library least.',
    'why': 'A dependency upgrade is a change to every surface that depends on it, and the page with one date input proved nothing about the page with twelve.',
    'fix': 'Keep a route that exercises the component library with every state on it, and run it as a screenshot test in CI on dependency updates.'},
   {'what': 'Nobody read the library changelog, which mentioned the selector change.',
    'why': 'A minor version that touches CSS selectors is a breaking change for anyone who styles that component, and the changelog said so in one line.',
    'fix': 'Treat CSS-affecting dependency bumps as their own pull request with the visual test as the gate, rather than bundling them into a feature branch.'}],
  'question': 'Which of your dependencies ships CSS, and would you notice if its selectors changed?'},
]

PROJECTS = [
 {'title': 'A token driven component library with a CSS budget',
  'brief': 'Build eight components from one @theme token file: button, input, badge, card, modal, tabs, table and toast. Add a lint rule that bans raw palette classes, a contrast check, and a gzip budget in CI.',
  'time': 'A weekend',
  'stack': 'React or Vue, Vite, Tailwind CSS v4, Vitest, axe-core',
  'steps': [
   {'text': 'Write the tokens first: two ramps, three radii, three text sizes, two shadows. Nothing else is allowed.',
    'code': """@theme { --color-ink: oklch(0.21 0.01 260); --color-brand-600: oklch(0.55 0.17 250); --color-danger-600: oklch(0.55 0.19 25); --radius-card: 0.875rem; }"""},
   {'text': 'Build the components with variants as complete class strings, not interpolated fragments.',
    'code': """const tone = { neutral: "bg-slate-100 text-slate-700", danger: "bg-rose-100 text-rose-800" } as const;"""},
   {'text': 'Add the enforcement: a lint rule, an axe check per component story, and a CSS size budget.',
    'code': """test css_gzip_bytes -lt 25000"""},
   {'text': 'Record the numbers before and after a token change, so the value of the system is visible.',
    'code': """# brand colour change: 1 file, 2 minutes, 0 visual diffs outside brand surfaces"""}],
  'done': ['Eight components with no raw palette classes outside the token file.', 'A CI job that fails on a contrast violation or a CSS budget breach.', 'One commit that changes the brand colour in one place and nothing else.', 'A README that lists the tokens and what each one means.'],
  'learn': 'A design system is enforced by the build, not by a document nobody opens.'},
 {'title': 'A theme system with no flash, a print stylesheet and a real toggle',
  'brief': 'Give an app light, dark and system themes with no flash on load, a toggle that survives reloads, and print styles that stay readable in either theme.',
  'time': 'An evening',
  'stack': 'Any framework, Tailwind CSS v4, localStorage',
  'steps': [
   {'text': 'Declare the variant and derive both themes from the same tokens.',
    'code': """@custom-variant dark (&:where(.dark, .dark *));"""},
   {'text': 'Set the class in a blocking head script before the first paint.',
    'code': """document.documentElement.classList.toggle("dark", dark);"""},
   {'text': 'Add print styles that ignore the theme and use ink on white.',
    'code': """@media print { :root { --color-paper: #fff; --color-ink: #000; } }"""},
   {'text': 'Test it: cold load in each of the three modes, and a screenshot of the printed page.',
    'code': """// playwright: emulateMedia({ colorScheme: "dark" }) and emulateMedia({ media: "print" })"""}],
  'done': ['Three screenshots of a cold load with no white flash.', 'A printed PDF that is readable in dark mode.', 'A toggle that reflects the system setting until the user chooses.'],
  'learn': 'Theme work is mostly ordering: whoever sets the class first wins the flash.'},
 {'title': 'One card, three slots, container queries only',
  'brief': 'Build a product card that looks right in a 260px sidebar, a 420px grid cell and a 900px hero, using container queries and no viewport breakpoints. Then prove it with three screenshots at one window width.',
  'time': 'An afternoon',
  'stack': 'Any framework, Tailwind CSS v4, Playwright',
  'steps': [
   {'text': 'Mark the wrapper @container and write the card against @sm:, @md: and @lg:.',
    'code': """<div class="@container"><article class="flex flex-col gap-3 @md:flex-row @md:items-center"><img class="h-24 w-24 rounded-lg object-cover" src="/shoe.jpg" alt="" /><h3 class="text-sm font-medium">Trail Runner 4</h3></article></div>"""},
   {'text': 'Give each slot a fixed width so the test is deterministic.',
    'code': """<div style="width:260px"><ProductCard /></div>"""},
   {'text': 'Screenshot all three at one 1280px viewport, so only the container differs.',
    'code': """await page.setViewportSize({ width: 1280, height: 900 });"""},
   {'text': 'Delete every media query from the component and confirm nothing changed.',
    'code': """grep -c "sm:\\|md:\\|lg:" ProductCard.tsx   # 0 viewport variants, 3 container variants"""}],
  'done': ['Three screenshots from one viewport width with visibly different layouts.', 'Zero viewport breakpoints in the component.', 'A note on which slot would have broken with media queries and why.'],
  'learn': 'A component does not know the window. It knows its box, and that is the only width that matters.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "debugging", "practical",
                   "practical", "debugging", "system design", "practical", "system design"]

VIDEOS = {
 'Utility classes, and why the stylesheet stays small': {
  'id': 'mr15Xzb1Ook',
  'title': 'Tailwind in 100 Seconds', 'channel': 'Fireship', 'length': '2:21', 'views': '1,095,532',
  'why': 'Two minutes that get the mental model right: a fixed set of classes, generated from what you use. Watch it for the framing, then read the concept here for the numbers that make it true.'},
 'Design tokens in CSS: @theme, spacing and the colour palette': {
  'id': 'hKoIduxaGRA',
  'title': 'TailwindCSS [v4] Theme Customization - Using Google Fonts in TailwindCSS', 'channel': 'Sanan Ali', 'length': '3:13', 'views': '3,882',
  'why': 'A small channel, 201 subscribers, and one of the few videos that edits an @theme block in version 4 on screen rather than describing a tailwind.config.js that no longer exists. Three minutes, and the font token is the same mechanism as a colour token.'},
 'Layout with flex, grid and container queries': {
  'id': '6biMWgD6_JY',
  'title': 'Tailwind CSS v4 Full Course 2026 | Master Tailwind in One Hour', 'channel': 'JS Mastery', 'length': '54:21', 'views': '2,076,673',
  'why': 'The strongest asset on the topic by reach: a current v4 course that builds layouts with flex and grid in order, so the responsive and container query sections land on real markup. Long, so use it as the reference for the layout concept rather than watching end to end.'},
 'Variants: hover, focus, group, peer and dark mode': {
  'id': 'ROA8PE0WPLk',
  'title': 'The Ultimate Tailwind CSS Series 2025 | Dark Mode | EP-5 | Manu Arora', 'channel': 'Manu Arora', 'length': '28:07', 'views': '9,347',
  'why': 'A full episode on dark mode: the class strategy, the toggle, and the states around it. It predates the version 4 @custom-variant requirement, so pair it with the code on this page for the declaration itself.'},
 'Components, @apply, and keeping class lists sane': {
  'id': 'rKYv5_vDUXU',
  'title': 'Correct Way of Using Custom Classes or Styles in TailwindCSS', 'channel': 'Sanan Ali', 'length': '4:14', 'views': '1,574',
  'why': 'A small channel with a narrow argument, which is exactly the one this concept makes: when a custom class is right and when it is a component in disguise. Four minutes, no filler.'},
 'Customising it: @utility, @custom-variant and plugins': {
  'id': '9I3JQ1q4IMk',
  'title': 'Tailwind CSS v4 for Beginners | Full Course 2026', 'channel': 'Coder Coder', 'length': '136:08', 'views': '105,571',
  'why': 'A long, careful v4 course. Do not watch it end to end for this concept: go to the theme and customisation chapters, which is where @theme and custom utilities are built in the CSS-first model. Best production quality of the Tailwind videos found.'},
 'Class detection, dynamic names and build size': {
  'id': 'MFYrjrD7hyU',
  'title': 'The One GOTCHA of Tailwind Dynamic Class Names', 'channel': 'ExcaliBear Codes', 'length': '4:03', 'views': '550',
  'why': 'A very small channel, 101 subscribers and 550 views, and the only video found that shows this specific failure on its own: a class built from a variable producing no CSS. That is the bug that eats an afternoon, so the small audience is worth it.'},
 'Shipping a design system: tokens, contrast and testing': {
  'id': 'Fa-BzCNRHag',
  'title': 'How to Build a Theme System That Scales | Design Tokens, Tailwind CSS, and UI Architecture', 'channel': 'eugenezalens', 'length': '16:39', 'views': '3,289',
  'why': 'Takes the token layer seriously: naming, themes, and the UI architecture around them, with Tailwind as the implementation. A small channel, but the only one found that treats a token system as an architecture problem rather than a colour palette.'},
}

DIAGRAMS = {"concept": {
  'Utility classes, and why the stylesheet stays small': {
    'svg': chain([
      {'t': 'Your source files', 's': 'tsx, html, md, whatever you wrote', 'f': 'fails here: a class built at runtime is in no file, so it can never be found'},
      {'t': 'The scanner', 's': 'reads text, extracts class-like strings', 'f': 'fails here: a folder or file type it does not scan silently loses its styles'},
      {'t': 'Candidate set', 's': 'every candidate, deduplicated', 'f': 'fails here: a safelist range explodes it into thousands of rules nobody uses'},
      {'t': 'Rule generation', 's': 'one rule per candidate, from the theme', 'f': 'fails here: a token missing from @theme means the utility does not exist at all'},
      {'t': 'The CSS file', 's': '10 to 20kB gzipped for a whole site', 'f': 'fails here: a stale copy at the CDN serves yesterday styles after a deploy'},
    ]),
    'caption': 'From class strings in your files to one small CSS file, and the five places it goes wrong.',
    'steps': steps(
      ('Your source files', 'are the only input: markup, components and content', 'text, not executed code', 'a template literal that builds a class name is a fragment on disk, so nothing matches it and the element is unstyled in production'),
      ('The scanner', 'walks the project and extracts anything that looks like a class', 'a list of candidate strings', 'a component library in a workspace path or a CMS template outside the project is not scanned: add it with @source, or its classes never exist'),
      ('Candidate set', 'deduplicates and normalises what was found', 'one entry per distinct class', 'a safelist written as a range generates every shade and variant: hundreds of rules, and a bundle that triples'),
      ('Rule generation', 'turns candidates into CSS using the theme', 'rules in cascade layers', 'a class that references a token you never defined produces nothing, so check the @theme block before blaming the scanner'),
      ('The CSS file', 'is what the browser actually downloads', 'a hashed asset behind a CDN', 'a long cache with no content hash serves last deploy styles: hash the filename and the problem disappears'),
    ),
  },
  'Class detection, dynamic names and build size': {
    'svg': chain([
      {'t': 'bg-${colour}-100', 's': 'a fragment in the source', 'f': 'fails here: nothing matches it, so no rule is emitted and the badge has no colour'},
      {'t': 'A lookup of full strings', 's': 'green, amber, rose as complete classes', 'f': 'fails here: a new status added to the map without a string renders unstyled again'},
      {'t': '@source inline()', 's': 'forces named classes into the build', 'f': 'fails here: a range emits hundreds of unused rules and the bundle grows quietly'},
      {'t': 'The built CSS', 's': 'only the rules that were found', 'f': 'fails here: nobody measures the size per pull request, so growth is invisible until release'},
      {'t': 'The production page', 's': 'every variant styled, about 15kB gzipped', 'f': 'fails here: dev looked fine because its class set is larger and its cache is warmer'},
    ]),
    'caption': 'Why a class built from a variable disappears, and what to do instead.',
    'steps': steps(
      ('A fragment in the source', 'looks like a class to a human and like a string to the scanner', 'nothing, because it never resolves to a candidate', 'the dev server appears to work and the production build does not: reproduce with a real build before debugging anything else'),
      ('A lookup of full strings', 'puts every real class name in the file where it can be found', 'a map from variant to complete class string', 'the map drifts when a new variant is added without its classes: type the keys and let the compiler complain'),
      ('@source inline()', 'covers classes that genuinely cannot appear in source, like CMS output', 'named classes forced into the build', 'ranges are the trap: bg-red-{50,{100..900..100},950} is hundreds of rules for one feature, and it never gets deleted'),
      ('The built CSS', 'is the artefact that decides whether the page looks right', 'a hashed file with a measurable size', 'without a budget in CI the size is only looked at when a page feels slow, by which point the cause is three sprints old'),
      ('The production page', 'is the only place the truth shows up', 'styled variants and a small download', 'the dev build hides the bug: run one production build per pull request and grep the CSS for the classes your variants use'),
    ),
  },
}}
