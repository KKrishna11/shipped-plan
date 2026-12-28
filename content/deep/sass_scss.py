# -*- coding: utf-8 -*-
"""Deep page: Sass (SCSS)."""

from diagrams import chain, steps

PAGE = {
 "title": "Sass (SCSS)",
 "standfirst": "Sass is the layer between the CSS you wish you could write and the CSS browsers accept. Modern Sass is modules, not imports, and math functions, not slashes, and most of the tutorials you will find online teach the version that is being removed.",
 "what": {
  "plain": "Sass is a stylesheet language that compiles to CSS. It adds variables, nesting, mixins, functions, maps and a module system, and it removes the parts of CSS that are painful at scale: repeated values, no abstraction, and no way to share code between files. There are two syntaxes, .scss which is a superset of CSS, and the older indented .sass. Dart Sass is the implementation everyone uses now, and it is what the sass package installs.",
  "picture": "A stylesheet compiles to 2.1MB because a base class is extended in forty places and the nesting mirrors the markup four levels deep. The team moves the shared rules into a mixin, flattens the selectors, and the same design compiles to 180KB, with the browser doing less work to match selectors on every element.",
  "aside": "Sass does not make CSS better by itself. It makes it easier to write more CSS than you meant to, which is why the rules about nesting depth and @extend matter more than the features.",
 },
 "why": {
  "problem": "Every serious front end has a build step, and Sass is still the language most design systems and component libraries are written in, including Bootstrap. Reading a theme, adding a token, or fixing a broken build means knowing modules, maps and the compiler, not just CSS.",
  "before": "Before preprocessors, a large site meant one enormous CSS file or a pile of files loaded in an order nobody could remember, with colour values copied by hand. Sass put variables and imports into CSS in 2006, and the ideas were good enough that CSS itself has since adopted variables and nesting.",
  "aside": "The trade: you get abstraction and a build step, and you take on a language with its own deprecations, a compiler that can fail your deploy, and the temptation to generate CSS nobody can trace back to a rule.",
 },
 "concepts": [
  {"name": "Sass is two syntaxes and one compiler",
   "body": "The .scss syntax is CSS with extra features, so every valid CSS file is a valid SCSS file, which is why it won. The older .sass syntax drops braces and semicolons and relies on indentation. Both compile with Dart Sass, which is a single binary you install with npm or a package manager, and which replaced the older LibSass and node-sass implementations that are now deprecated. That matters in practice: node-sass bound you to a Node version and a C++ build, and Dart Sass does not, so a build that suddenly cannot install is almost always an old node-sass in a lockfile. The compiler is fast enough to run on save, and it produces a CSS file plus a source map, which is what lets the browser show you the .scss line in devtools instead of the compiled output. The compiler is also the thing that catches your mistakes: an undefined variable, a mixin called with the wrong arguments, or a unit that does not add up is a build failure with a file and a line, not a rule that quietly does nothing in the browser.",
   "code": r"""# install the implementation everyone uses
npm i -D sass

# compile once, then watch
npx sass scss/app.scss public/css/app.css
npx sass scss/app.scss public/css/app.css --watch

# production: compressed, with a source map for debugging in staging
npx sass scss/app.scss public/css/app.css --style=compressed --no-source-map

# the same file in the indented syntax, for comparison
# .sass
$brand: #0f766e
.button
  background: $brand

# and the error that means you are on the old implementation
# Error: Node Sass does not yet support your current environment: Linux 64-bit""",
   "lang": "bash"},
  {"name": "Variables, maps, and scope",
   "body": "A Sass variable starts with a dollar and is resolved at compile time, which is the key difference from a CSS custom property that is resolved by the browser. That means a Sass variable cannot be changed at runtime and does not appear in the output, while --brand-color does. Use Sass variables for the values that decide what CSS gets generated, and CSS custom properties for anything that changes per element or per theme. A map is Sass's object: a key to value structure that can hold colours, breakpoints or spacing, and it is how design tokens are usually expressed. Maps are read with map.get, merged with map.merge and iterated with @each, and the modern form imports the built in module rather than relying on global functions. Scope works like you would expect from a programming language, and reassigning a global inside a block shadows it only for that block, which is a common source of a value that looks set and is not. Scope works like you would expect from a programming language: a variable declared inside a block is local, and !default means assign only if the value is not already set, which is how a library lets a project configure it.",
   "code": r"""@use "sass:map";

// compile time values: these decide what CSS is generated
$brand: #0f766e;
$radius: 0.5rem !default;          // a library default a project can override

// a token map
$colors: (
  "brand": #0f766e,
  "ink": #0b1020,
  "surface": #ffffff,
);

.button {
  background: map.get($colors, "brand");
  border-radius: $radius;
}

// iterate the map to generate utilities
@each $name, $value in $colors {
  .text-#{$name} { color: $value; }
}

// runtime: this one survives into the browser and can change per theme
:root { --brand: #{$brand}; }
.dark { --brand: #14b8a6; }""",
   "lang": "css"},
  {"name": "Nesting and the selector you did not mean",
   "body": "Nesting is the feature that sells Sass and the one that does the most damage. Each level of nesting multiplies the specificity of the selector it produces, so a component nested inside a page inside a theme becomes `.theme .page .card .title`, which is now harder to override than the browser's own defaults and impossible to reuse outside that page. The rule that keeps it sane is to nest for state and context, not to mirror the HTML: `.card { &__title {} &.is-open {} }` is fine, while `.page .section .card .title` is a selector you will regret. The ampersand is the tool: `&` refers to the parent, `&__title` builds a BEM element, `&:hover` and `&.is-open` add state, and `@at-root` escapes the nesting when you need a selector that is genuinely global. Two limits are worth knowing: a nested selector cannot be used for a media query on its own (the query wraps the block, not the selector), and `@extend` inside a nested block produces a selector list that grows with every use, which is how a small stylesheet becomes a 2MB one.",
   "code": r"""// fine: two levels, & for state
.card {
  border-radius: 0.5rem;

  &:hover { box-shadow: 0 4px 12px rgb(0 0 0 / 0.08); }
  &--featured { border: 2px solid var(--brand); }
  &__title { font-weight: 600; }
}

// the version that compiles to a selector nobody can override
.page .content .card .card-body .card-title .icon {
  color: red;
}

// break out when a rule must be global
.card {
  @at-root .icon--card { color: currentColor; }
}

// a media query nested in a selector is fine: it compiles to a top level query
.card { @media (min-width: 768px) { display: grid; } }""",
   "lang": "css"},
  {"name": "Mixins and functions: the difference",
   "body": "A mixin emits CSS. You define it with @mixin, call it with @include, and the declarations are copied into the rule, optionally with arguments and optionally with @content, which lets the caller pass a block in. A function returns a value and emits nothing. You define it with @function and @return, and it is for computation: converting a pixel value to a rem, picking a contrasting text colour for a background, reading a token from a map. The distinction decides where code goes: if the result is declarations, it is a mixin; if the result is a value, it is a function. A mixin called in forty places duplicates its declarations forty times, which is usually right for a small set of properties and wrong for a large block, where a utility class or a shared class is smaller. The rule of thumb that holds up: a mixin for a handful of declarations that must always appear together, a function for anything that computes a value, and a plain class for structure. Mixins also accept default arguments, which is how a component library exposes a sensible focus ring without forcing every caller to pass a colour. @extend is the third option and the one to be careful with: it appends your selector to the extended selector's rule, which can produce long selector lists and surprising cascade order, and it does not work across media queries.",
   "code": r"""// a mixin: emits declarations
@mixin focus-ring($color: currentColor, $width: 2px) {
  outline: $width solid $color;
  outline-offset: 2px;
}

.button:focus-visible { @include focus-ring(#0f766e); }

// a mixin that takes a block
@mixin at-md { @media (min-width: 768px) { @content; } }
.grid { display: block; @include at-md { display: grid; } }

// a function: returns a value, emits nothing
@use "sass:math";
@function rem($px, $base: 16) { @return math.div($px, $base) * 1rem; }
h1 { font-size: rem(32); }        // 2rem

// @extend: works, and it is the one that surprises people
%button-base { padding: 0.5rem 1rem; border-radius: 0.375rem; }
.btn-primary { @extend %button-base; background: #0f766e; }
.btn-ghost   { @extend %button-base; background: transparent; }
// compiles to: .btn-primary, .btn-ghost { padding: 8px 16px; border-radius: 6px; }""",
   "lang": "css"},
  {"name": "Partials, modules and @use",
   "body": "A partial is a file whose name starts with an underscore, which tells the compiler it is not an entry point and should not produce its own CSS file. The module system is what replaced `@import`: `@use 'tokens'` loads a file once, namespaces everything inside it (`tokens.$gap`), and makes the dependency graph explicit, while `@import` loaded the same file again in every place that asked and dumped its contents into the global scope. `@forward` re-exports a module, which is how an `_index.scss` turns a directory into one importable thing. Three habits make the switch painless: one `@use` per dependency at the top of the file, no reliance on globals, and configuration through `@use 'theme' with ($brand: #2563eb)` rather than by setting a variable before the import. The failure the old system caused was silent: two files importing the same variables produced duplicate CSS and, worse, two different values for the same name depending on load order.",
   "code": r"""// scss/_tokens.scss
$brand: #0f766e !default;
$radius: 0.5rem !default;

// scss/_index.scss: the library's public surface
@forward "tokens";
@forward "mixins";

// scss/app.scss: one namespace, explicit configuration
@use "tokens" with ($brand: #7c3aed);
@use "components/button";

.button { background: tokens.$brand; }

// the namespaced access is the point: no collisions
// a.scss: @use "tokens";  .x { color: tokens.$brand }
// b.scss: @use "theme";   .y { color: theme.$brand }

// and the errors that come from getting the order wrong
// Error: This module was already loaded, so it can't be configured using "with".
// Error: Can't find stylesheet to import.
//   ╷ 1 │ @use "tokens";""",
   "lang": "css"},
  {"name": "The build: watch, compile, and where the CSS goes",
   "body": "Sass is a compiler, so the build is a command, and the command belongs in the project rather than in an editor extension. `sass src/main.scss dist/main.css` is the whole toolchain for most projects; `--watch` recompiles on change, `--style=compressed` produces the production file, `--source-map` produces the map you want in development and not in production. The entry point should be one file that `@use`s the rest, because a directory of partials compiled individually produces a directory of CSS files that each duplicate the shared parts. Two habits prevent the usual confusion: commit the compiled CSS only if something downstream needs it without a build step, and if you do, generate it in CI so it cannot drift from the source; and keep the build in `package.json` or the Makefile, so the version of the compiler is pinned and every machine produces the same bytes.",
   "code": r"""// package.json
{
  "scripts": {
    "css:dev": "sass scss/app.scss public/css/app.css --watch --load-path=node_modules",
    "css:build": "sass scss/app.scss public/css/app.css --style=compressed --no-source-map --load-path=node_modules",
    "css:post": "postcss public/css/app.css --use autoprefixer -o public/css/app.css"
  }
}

# the load path is what makes this work
@use "bootstrap/scss/bootstrap" with ($primary: #0f766e);

# in CI: build, then check the size, so a regression is a failed build
npm run css:build
gzip -c public/css/app.css | wc -c      # bytes over the wire, not on disk""",
   "lang": "bash"},
  {"name": "Math, units, and the calc that broke",
   "body": "Sass does arithmetic on numbers with compatible units, and it refuses the ones that make no sense: `10px + 2em` is an error, `10px * 2` is 20px, and dividing two lengths gives a unitless number. The slash became a separator in modern Sass, so `font: 16px/1.5` is a shorthand and not a division; use `math.div(16px, 1.5)` or `calc()` when you mean division. `calc()` is different again: Sass does not evaluate it, it passes it to the browser, so the parts inside must be valid CSS, which means Sass variables need interpolation (`calc(100% - #{$gap})`) while CSS custom properties do not. The bug that catches people is a `calc()` that silently produces an invalid value because a Sass operation inside it was evaluated first, or a percentage arithmetic that produced a unit the browser rejects. When a value looks wrong, print the compiled CSS rather than the source, because the source is not what the browser sees.",
   "code": r"""@use "sass:math";

$gap: 16px;

.col { width: math.div(100%, 3); }        // 33.3333333333%
.half { padding: math.div($gap, 2); }      // 8px

// deprecated and removed in Dart Sass 2.0
// .old { width: $width / 2; }
// Deprecation Warning: Using / for division outside of calc() is deprecated

// units are checked at compile time
// 1px + 1rem  ->  Error: 1px and 1rem are incompatible.

// calc is runtime, so a Sass variable has to be interpolated
$sidebar: 240px;
.layout { width: calc(100% - #{$sidebar}); }

// and when both sides are compile time, do it in Sass and skip calc
.layout { width: 100% - $sidebar; }        // 100% - 240px, still invalid: use calc here""",
   "lang": "css"},
  {"name": "Migrating and shipping: deprecations, and not shipping 2MB of CSS",
   "body": "Sass deprecates features on a schedule, and the ones that matter now are the global built-in functions (moved to `sass:math`, `sass:color`, `sass:list`, `sass:map`), `@import` (replaced by `@use` and `@forward`), and the slash-as-division syntax. The migration tool automates most of it, but the parts it cannot decide are the ones worth reviewing: a `lighten()` call that becomes `color.adjust()` keeps the same result, while a global variable that becomes a module member changes how it is referenced everywhere. On the shipping side, the compiled file is the product, so measure it: uncompressed bytes, gzipped bytes, and how much of it the page actually uses. The usual causes of a 2MB stylesheet are a framework imported whole, `@extend` chains that duplicate selector lists, every theme variant compiled into one file, and source maps or comments left in production. The fix is rarely a Sass feature: it is importing the parts you use, splitting by route, and letting the bundler drop what nothing references.",
   "code": r"""# see what the migration would do, without writing anything
npx sass-migrator module --dry-run --migrate-deps scss/app.scss

# then do it, and migrate the other deprecations
npx sass-migrator module --migrate-deps scss/app.scss
npx sass-migrator division scss/**/*.scss

# and check what the compiler still complains about
npx sass scss/app.scss /tmp/out.css 2>&1 | grep -i deprecat | sort | uniq -c

# the size that matters: over the wire
gzip -c public/css/app.css | wc -c
# before: 2,143,882 bytes of CSS, 210,441 gzipped
# after:    186,120 bytes of CSS,  24,905 gzipped""",
   "lang": "bash"},
 ],
 "worked": [
  {"title": "The stylesheet that compiled to 2MB",
   "problem": "A marketing site's CSS grows to 2.1MB and the build takes 40 seconds. Every page loads it, and Lighthouse marks the site down for unused CSS. Nobody can find the rule that is responsible because there is no single rule.",
   "steps": [
    {"text": "Measure what is actually in the file, grouped by selector, before changing anything.",
     "code": r"""npx sass scss/app.scss /tmp/out.css
wc -c /tmp/out.css
grep -c '^\.' /tmp/out.css                  # 41,000 selectors
grep -o '\.[a-z-]*' /tmp/out.css | sort | uniq -c | sort -rn | head""",
     "lang": "bash"},
    {"text": "Find the duplication. @extend across files and a utility loop over every token pair are the usual pair of causes.",
     "code": r"""%btn { padding: .5rem 1rem; border: 1px solid; border-radius: .375rem; }
// 40 places extend it, and each one appends its selector to the same rule
@each $c in $colors { @each $s in (hover, focus, active) {
  .btn-#{$c}-#{$s} { @extend %btn; }
}}""",
     "lang": "css"},
    {"text": "Replace the extension with a mixin or a component class, so the declarations exist once.",
     "code": r"""@mixin btn { padding: .5rem 1rem; border: 1px solid; border-radius: .375rem; }
.btn { @include btn; }
.btn-primary { background: var(--brand); }   // one class, one modifier""",
     "lang": "css"},
    {"text": "Cut the generated utilities to the ones the design uses, and purge the rest against the templates.",
     "code": r"""// generate only the tokens in use
$spacers: (0: 0, 2: .5rem, 4: 1rem);
@each $k, $v in $spacers { .mt-#{$k} { margin-top: $v; } }""",
     "lang": "css"},
    {"text": "Verify with the numbers that failed: bytes, gzipped bytes, selector count, and the build time.",
     "code": r"""# before: 2,143,882 CSS / 210,441 gzip / 41,000 selectors / 40s build
# after:   186,120 CSS /  24,905 gzip /  2,400 selectors /  3.2s build""",
     "lang": "bash"}],
   "final": "A size problem measured rather than guessed, the duplication removed at its source, and every number re-checked after the change."},
  {"title": "The import that loaded the same variables twice",
   "problem": "A project has a variables file imported by six others, and a build that produces two copies of the same reset rules. Changing a colour works on one page and not another, and the team starts adding !important to force it.",
   "steps": [
    {"text": "Count how many times a file appears in the output, which proves it was loaded more than once.",
     "code": r"""grep -c 'box-sizing: border-box' public/css/app.css   # 3
grep -rn '@import' scss/ | wc -l                       # 41""",
     "lang": "bash"},
    {"text": "Replace @import with @use, which loads a module exactly once no matter how many files reference it.",
     "code": r"""// before
@import "variables";
@import "mixins";

// after
@use "variables" as v;
@use "mixins" as mx;

.x { color: v.$brand; @include mx.focus-ring; }""",
     "lang": "css"},
    {"text": "Publish one entry point with @forward, so consumers do not need to know the file layout.",
     "code": r"""// scss/_index.scss
@forward "tokens";
@forward "mixins";

// scss/app.scss
@use "index" as ui;""",
     "lang": "css"},
    {"text": "Configure the module once, at the entry point, instead of mutating a global before an import.",
     "code": r"""@use "tokens" with ($brand: #7c3aed);
// Error: This module was already loaded, so it can't be configured using "with".
// that error is the feature: it tells you a second configuration was attempted""",
     "lang": "css"},
    {"text": "Verify: one copy of the reset, and the same colour on every page.",
     "code": r"""grep -c 'box-sizing: border-box' public/css/app.css   # 1
grep -c '!important' public/css/app.css                # 0""",
     "lang": "bash"}],
   "final": "Duplicate output traced to duplicate loading, the module system used to load once, and the configuration moved to one place that fails loudly."},
  {"title": "The division that stopped compiling",
   "problem": "A dependency upgrade turns a working build into a wall of deprecation warnings, and then the build fails. The lines named are things like width: $grid / 3, which have compiled for years.",
   "steps": [
    {"text": "Read the warning, which names the replacement and the line.",
     "code": r"""Deprecation Warning: Using / for division outside of calc() is deprecated
and will be removed in Dart Sass 2.0.0.
Recommendation: math.div($grid, 3) or calc($grid / 3)
   ╷
 8 │   width: $grid / 3;""",
     "lang": "bash"},
    {"text": "Add the math module and replace the divisions, keeping calc only where a runtime value is involved.",
     "code": r"""@use "sass:math";
.col { width: math.div($grid, 3); }        // compile time
.col-fluid { width: calc(100% / 3); }      // runtime, leave it to the browser""",
     "lang": "css"},
    {"text": "Run the migrator over the whole tree so the ones you missed are found by the tool, not by a deploy.",
     "code": r"""npx sass-migrator division scss/**/*.scss --dry-run
npx sass-migrator division scss/**/*.scss""",
     "lang": "bash"},
    {"text": "Treat deprecations as build failures in CI, so the next upgrade is not a surprise.",
     "code": r"""npx sass scss/app.scss /tmp/out.css 2>&1 | grep -q 'Deprecation Warning' && exit 1
# or: --silence-deprecation=import for the ones you are still migrating""",
     "lang": "bash"},
    {"text": "Verify the compiled output is identical apart from the intended change.",
     "code": r"""npx sass scss/app.scss /tmp/after.css
diff <(grep -o 'width:[^;]*' /tmp/before.css) <(grep -o 'width:[^;]*' /tmp/after.css)   # no diff""",
     "lang": "bash"}],
   "final": "A deprecation read instead of silenced, the migration done by tool and checked by diff, and CI set up so the next one fails early."},
  {"title": "The theme that could not be configured",
   "problem": "A team vendors a small Sass library and tries to change its brand colour. They edit the variable in the library file, which works until the next update overwrites it, and then they add an override after the import, which produces two shades of the same colour.",
   "steps": [
    {"text": "Read how the library declares its defaults. !default is the signal that it is meant to be configured.",
     "code": r"""// vendor/_tokens.scss
$brand: #0f766e !default;
$radius: 0.5rem !default;""",
     "lang": "css"},
    {"text": "Configure it at the entry point with the module system, before anything else loads it.",
     "code": r"""@use "vendor/tokens" with ($brand: #7c3aed, $radius: 0.75rem);""",
     "lang": "css"},
    {"text": "Remove the local override, which is now redundant and wrong.",
     "code": r"""// delete: .btn { background: #7c3aed !important; }""",
     "lang": "css"},
    {"text": "Prove that every consumer moved, by searching for the old value in the compiled output.",
     "code": r"""grep -c '0f766e' public/css/app.css     # 0
grep -c '7c3aed' public/css/app.css     # 12, buttons, badges, links, focus rings""",
     "lang": "bash"},
    {"text": "Pin the library version and keep the configuration in one file, so the next update does not overwrite a local edit.",
     "code": r"""// package.json: "vendor-ui": "3.2.1"   exact, not ^3.2.1
// scss/app.scss: the only place the theme is configured""",
     "lang": "bash"}],
   "final": "A default read as a configuration point, the theme set once at the entry, and the old value proved gone from the output."},
 ],
 "mistakes": [
  {"title": "Nesting to mirror the HTML",
   "wrong": r""".page .content .card .card-body .card-title { font-size: 1.1rem; }""",
   "right": r""".card__title { font-size: 1.1rem; }""",
   "why": "Every nesting level adds a class to the selector, which raises specificity, slows matching on every element, and makes the rule impossible to reuse outside that exact structure. The CSS grows with the markup, so a design change means editing selectors in several files. You find it as a stylesheet where overriding anything requires three classes and an !important. Nest two or three levels at most, use & for state and modifiers rather than structure, and give the component its own class."},
  {"title": "Using @extend across files and media queries",
   "wrong": r"""%button { padding: .5rem 1rem; }
.btn { @extend %button; }
@media (min-width: 768px) { .btn-lg { @extend %button; } }""",
   "right": r"""@mixin button { padding: .5rem 1rem; }
.btn { @include button; }
@media (min-width: 768px) { .btn-lg { @include button; } }""",
   "why": "@extend appends the extending selector to the extended rule, so a placeholder extended in forty places produces a rule with forty selectors, and the size grows faster than the design does. It also cannot extend a selector that only exists inside another media query, which fails at compile time with a message about the target selector. You find it as a stylesheet that grows quadratically and a build that fails on a refactor. Use a mixin for declarations you want copied, a component class for structure, and reserve @extend for the rare case where the selector relationship itself is the point."},
  {"title": "Relying on global variables and @import",
   "wrong": r"""@import "variables";
@import "buttons";       // loads variables again""",
   "right": r"""@use "tokens" as t;
@use "buttons";""",
   "why": "@import evaluates a file every time it is imported, so a variables file pulled in by six others emits its side effects six times and the cascade depends on import order. It is also deprecated, with removal in Dart Sass 3.0, so the build will stop working rather than warn. You find it as duplicate rules in the output and as a variable that changes value depending on which file imported it first. Move to @use with namespaces, publish one @forward index, and configure with the with() clause."},
  {"title": "Doing math with slashes or inside calc the wrong way",
   "wrong": r""".col { width: $grid / 3; }
.box { width: calc(100% - $sidebar); }""",
   "right": r""".col { width: math.div($grid, 3); }
.box { width: calc(100% - #{$sidebar}); }""",
   "why": "The slash for division is deprecated and removed in Dart Sass 2.0, so an upgrade turns a working build into warnings and then errors. calc is evaluated by the browser, so it cannot read a Sass variable, and without interpolation the declaration is invalid and silently dropped, which shows up as an element with no width rather than an error. You find the first as a wall of deprecation warnings, the second as a layout that works in the compiled file you inspected but not in the browser. Use math.div for compile time math and #{$var} inside calc."},
  {"title": "Compiling with an editor extension instead of the project build",
   "wrong": r"""// VS Code Live Sass Compiler writing public/css/app.css on save""",
   "right": r"""// package.json: "css:build": "sass scss/app.scss public/css/app.css --style=compressed"
npm run css:build""",
   "why": "An extension compiles with its own Sass version, its own settings and no load paths, so two developers produce different CSS from the same source and CI cannot reproduce either. The failure appears as a fix that works locally and not in the deploy, or a build that cannot find a module the extension resolved by accident. You find it when the CSS in production does not match the source. Keep the compiler in the project, pinned in package.json, run by a script, and let the editor only format."},
 ],
 "interview": [
  {"q": "What is the difference between a Sass variable and a CSS custom property?",
   "a": "A Sass variable is resolved at compile time and disappears from the output, so it decides what CSS is generated and cannot change at runtime. A CSS custom property survives into the browser, can be read and changed per element or per theme, and is the right tool for anything that varies at runtime, like dark mode or a component's accent colour."},
  {"q": "Why replace @import with @use?",
   "a": "@import evaluates the file every time it is imported, so side effects repeat, order matters, and every member lands in one global namespace. @use loads a module once, gives it a namespace, and supports configuration with the with() clause that fails if the module is already loaded. @import is also deprecated with removal in Dart Sass 3.0."},
  {"q": "What does @forward do?",
   "a": "It re-exports another module's members as if they belonged to the forwarding file, which is how a library publishes one entry point. Consumers then write @use \"index\" and reach tokens and mixins through one namespace, and the internal file layout can change without breaking them."},
  {"q": "Mixin or function?",
   "a": "A mixin emits declarations, so it is for repeated CSS, and it can take arguments and a @content block. A function returns a value and emits nothing, so it is for computation like converting pixels to rem or choosing a readable text colour for a background. If the output is declarations it is a mixin; if it is a value it is a function."},
  {"q": "What is wrong with @extend?",
   "a": "It appends the extending selector to the extended rule, so heavy use produces rules with dozens of selectors and a file that grows faster than the design. It also fails across media queries, and it moves declarations to wherever the extended selector was defined, which makes the cascade harder to reason about. A mixin or a component class is usually clearer."},
  {"q": "How do you divide in modern Sass?",
   "a": "math.div from the sass:math module. The slash was deprecated in Dart Sass 1.33 because it is also the CSS separator in font shorthand and grid, and it is removed in 2.0. For runtime math I use calc, and if a Sass variable is inside calc it has to be interpolated with #{$var}, because the browser evaluates calc and cannot see Sass."},
  {"q": "Why does calc(100% - $sidebar) not work?",
   "a": "Because calc is evaluated in the browser and $sidebar does not exist there; it is a Sass variable that is resolved at compile time. The declaration is invalid and dropped without an error. Interpolating it, calc(100% - #{$sidebar}), puts the resolved value into the expression so the browser can compute it."},
  {"q": "How do you structure a Sass project so it scales?",
   "a": "Tokens in maps, one entry file per page or app, components in their own partials, a single @forward index for anything reused, and configuration at the entry with with(). Plus a build script in the project rather than an editor extension, and a size check in CI so the stylesheet cannot quietly double."},
  {"q": "How would you migrate a large legacy stylesheet off @import?",
   "a": "Module by module, not all at once, using sass-migrator with a dry run first to see the diff. The failure mode is a global variable becoming namespaced, which is a compile error rather than a visual bug, so it is safe to catch early. Then the division and global function migrations, then CI configured to fail on any remaining deprecation warning."},
  {"q": "A Sass build produces 2MB of CSS. Where do you look?",
   "a": "First at duplication: @extend across files and files imported more than once. Then at generated utilities, because a loop over every token pair can produce thousands of selectors. Then at nesting depth, which multiplies selectors. I measure the compressed size, not the file size, and I check the selector count and the build time before and after, because those numbers are what a reviewer can act on."},
 ],
 "practice": [
  {"task": "Take a page with deeply nested SCSS and refactor it to at most two levels with BEM style classes, then compare selector count and file size.",
   "good": "The same design rendered, a selector count and byte size before and after, and no !important added to compensate. A good answer explains which rules moved to a mixin and which became utilities."},
  {"task": "Convert a project from @import to @use and @forward, with one entry point that configures the theme once.",
   "good": "A dry run of the migrator quoted, the module graph drawn, and a search proving the old colour no longer appears in the output. A good answer shows the error you get when a module is configured twice and why that is useful."},
  {"task": "Build a token map with colours and spacing, generate utilities from it, and keep the compiled CSS under 30KB gzipped.",
   "good": "A map, a loop that generates only the used tokens, and the gzipped size measured. A good answer explains when a utility should be a component class instead, and what happens to the size when the token list doubles."},
 ],
 "next": [
  ("Sass documentation", "https://sass-lang.com/documentation/"),
  ("Sass, @use and modules", "https://sass-lang.com/documentation/at-rules/use/"),
  ("Sass, breaking changes and deprecations", "https://sass-lang.com/documentation/breaking-changes/"),
  ("sass-migrator", "https://sass-lang.com/documentation/cli/migrator/"),
 ],
}

COMPANY = [
 {
  "title": "A design system team shipping Sass as a package",
  "context": "A platform team maintains the CSS for six products: a token layer, a set of components, and a utility generator, published as one npm package and consumed by every app. Sass is the language of all of it. The team's problems are not visual, they are about a public API: what a consumer can configure, what is private, and what happens when a token changes.",
  "flow": [
   {"step": "Tokens as maps, in one file, with !default so a product can override",
    "code": r"""// tokens/_colors.scss
$colors: (
  'brand': #0f766e,
  'ink': #0b1020,
) !default;"""},
   {"step": "One public entry point that forwards the modules a consumer needs",
    "code": r"""// _index.scss
@forward 'tokens/colors';
@forward 'tokens/space';
@forward 'mixins';"""},
   {"step": "Utilities generated from the maps, limited to the steps the design uses",
    "code": r"""@use 'sass:map';
@use 'tokens/space' as s;
@each $k, $v in s.$space { .mt-#{$k} { margin-top: $v; } }"""},
   {"step": "A consumer configures once, at its entry file, and never edits the package",
    "code": r"""@use '@acme/ui' with ($colors: map.merge($colors, ('brand': #7c3aed)));"""},
   {"step": "CI compiles a fixture app and fails if the CSS size or the public API changes unexpectedly",
    "code": r"""npm run build:fixture && node scripts/size-budget.js   # budget: 40KB gzipped"""},
  ],
  "failures": [
   {"what": "Changing one token breaks three products and nobody knows which until a customer reports it",
    "why": "The token map was public and mutable, so products had been merging their own values into it in different places, and a change to a default silently moved all of them at once.",
    "fix": "Make the token map !default and document it as configurable only at the entry file, keep everything else private by not forwarding it, and add a visual regression check on a fixture app to every release."},
   {"what": "The package's CSS doubles in size between two minor versions",
    "why": "A contributor added a loop that generated a class for every combination of colour and state, which is 14 colours times 5 states times 3 variants, and nothing in CI measured the output.",
    "fix": "A size budget in CI that fails the build above a threshold, plus generating utilities only for the steps in the design, with the combination loops removed in favour of component classes."},
   {"what": "A consumer cannot compile because of an undefined variable after upgrading",
    "why": "The upgrade moved a variable behind a module namespace, and the consumer was reading it as a global because @import had made it one. The compile error is the good outcome; the bad version of this is a silent change of value.",
    "fix": "A changelog entry for every public member that moves, a codemod or a migration note in the release, and the package's own docs showing the namespaced access pattern from the start."},
  ],
  "question": "Six products consume your CSS package. What is public, what is private, and how do you find out that a token change broke something before a customer does?",
 },
 {
  "title": "An agency pipeline that ships one small CSS file",
  "context": "An agency builds marketing sites: a Sass codebase per client, Bootstrap or a bespoke grid, and a CDN in front. The build runs in CI, and the thing that gets a site a good Lighthouse score is not the design, it is the 25KB of CSS that actually arrives. This is the unglamorous half of front end work that separates a fast site from a slow one.",
  "flow": [
   {"step": "One entry file per site, importing only the partials the design uses",
    "code": r"""@use 'base/reset';
@use 'base/type';
@use 'components/hero';
@use 'components/card';"""},
   {"step": "Tokens from the brand, compiled so no runtime lookup is needed for layout",
    "code": r"""$brand: #0f766e;
:root { --brand: #{$brand}; }"""},
   {"step": "Compile compressed in CI, then run PostCSS for autoprefixer",
    "code": r"""npx sass scss/app.scss dist/app.css --style=compressed --no-source-map
npx postcss dist/app.css --use autoprefixer -o dist/app.css"""},
   {"step": "Purge against the built HTML, which is the only list of classes that matters",
    "code": r"""npx purgecss --css dist/app.css --content 'public/**/*.html' --output dist/"""},
   {"step": "Fail the build if the gzipped size crosses the budget for that client",
    "code": r"""test "$(gzip -c dist/app.css | wc -c)" -lt 40000 || exit 1"""},
  ],
  "failures": [
   {"what": "A site scores badly on mobile even though the design is simple",
    "why": "The whole framework was imported for a grid and two buttons, so the CSS was 230KB before compression, and it blocked the first render because it was loaded in the head without preload or critical inlining.",
    "fix": "Compile only the partials in use, purge against the built HTML, inline the critical above the fold CSS, and load the rest with preload so the first paint does not wait for it."},
   {"what": "A class built in JavaScript disappears in production but works locally",
    "why": "PurgeCSS reads the HTML and the JavaScript it is pointed at, and a class name assembled by string concatenation is invisible to it, so the rule was removed in the production build only.",
    "fix": "Keep dynamically built class names in a safelist, or stop building them by concatenation, and run the production build locally before shipping so the difference shows up in review."},
   {"what": "Two developers get different CSS from the same commit",
    "why": "One used an editor extension that compiles on save with its own Sass version, the other used the npm script, and the extension had no load path so it resolved imports differently.",
    "fix": "One build script in package.json, pinned Sass version, no compile on save, and the built CSS is a CI artifact rather than a committed file."},
  ],
  "question": "A client wants the site to score 95 on mobile Lighthouse. Which of your build steps actually move that number, and which ones are habits you inherited?",
 },
]

PROJECTS = [
 {"title": "A token driven theme with generated utilities",
  "brief": "A colour and spacing system expressed as maps, utilities generated from them, and a second brand applied by configuring the entry file, with the compiled size under 30KB gzipped.",
  "time": "A weekend",
  "stack": "Dart Sass, npm, plain HTML",
  "steps": [
   {"text": "Define the tokens as maps first, because everything else is generated from them.",
    "code": r"""$colors: ('brand': #0f766e, 'ink': #0b1020, 'surface': #ffffff) !default;
$space:  (0: 0, 1: .25rem, 2: .5rem, 4: 1rem, 8: 2rem) !default;"""},
   {"text": "Generate only the utilities the design uses, with @each over the maps.",
    "code": r"""@each $k, $v in $space { .mt-#{$k} { margin-top: $v; } .p-#{$k} { padding: $v; } }"""},
   {"text": "Build components that read the tokens through functions, not hardcoded values.",
    "code": r"""@use 'sass:map';
.card { background: map.get($colors, 'surface'); border-radius: .5rem; }"""},
   {"text": "Apply a second brand by configuring the module, with no edits to the components.",
    "code": r"""@use 'theme' with ($colors: ('brand': #7c3aed, 'ink': #111, 'surface': #fff));"""},
   {"text": "Measure the output and check the budget.",
    "code": r"""npx sass scss/app.scss dist/app.css --style=compressed
gzip -c dist/app.css | wc -c     # 18,240 bytes"""}],
  "done": ["A second brand compiles from the same components with one configuration block.",
           "Gzipped CSS under 30KB with no purge step needed.",
           "No component file contains a colour value, only a token lookup.",
           "The utility list matches the design, with no generated class unused."],
  "learn": "That tokens plus generation is what makes a theme changeable, and that the discipline of generating only what is used is what keeps the file small."},
 {"title": "Migrate a legacy stylesheet to modules",
  "brief": "Take a codebase with 40 @import statements, duplicate rules and a wall of deprecation warnings, and end with @use, one public entry point and a clean compile.",
  "time": "Two weekends",
  "stack": "Dart Sass, sass-migrator, git",
  "steps": [
   {"text": "Record the baseline: warnings, output size and the count of duplicated rules.",
    "code": r"""npx sass scss/app.scss /tmp/before.css 2>&1 | grep -c Deprecation
wc -c /tmp/before.css; grep -c 'box-sizing' /tmp/before.css"""},
   {"text": "Run the migrator on one directory at a time, with a dry run first.",
    "code": r"""npx sass-migrator module --dry-run scss/components
npx sass-migrator module scss/components"""},
   {"text": "Add a namespaced entry point and make everything go through it.",
    "code": r"""// scss/_index.scss
@forward 'tokens';
@forward 'components';"""},
   {"text": "Fix the remaining division and global function warnings.",
    "code": r"""npx sass-migrator division scss/**/*.scss
npx sass-migrator built-in-functions scss/**/*.scss"""},
   {"text": "Prove the output is equivalent and the numbers moved.",
    "code": r"""diff <(grep -o 'color:[^;]*' /tmp/before.css | sort -u) <(grep -o 'color:[^;]*' /tmp/after.css | sort -u)
# 0 deprecation warnings, one copy of the reset, 22% smaller"""}],
  "done": ["Zero deprecation warnings on a clean compile.",
           "One entry point that consumers use, with no deep imports left.",
           "The reset appears once in the output instead of three times.",
           "A visual diff of the compiled CSS shows only the intended changes."],
  "learn": "That a migration is a sequence of small, verifiable steps with a baseline and a diff, and that the compiler's warnings are a to do list rather than noise."},
 {"title": "A CSS build with a size budget",
  "brief": "A build that compiles Sass, autoprefixes, purges, and fails when the gzipped result crosses a budget, with the numbers printed on every run.",
  "time": "A weekend",
  "stack": "Dart Sass, PostCSS, purgecss, GitHub Actions",
  "steps": [
   {"text": "Write the pipeline as npm scripts, in the order the tools must run.",
    "code": r'''{
  "css:build": "sass scss/app.scss dist/app.css --style=compressed --no-source-map",
  "css:post":  "postcss dist/app.css --use autoprefixer -o dist/app.css",
  "css:purge": "purgecss --css dist/app.css --content public/**/*.html --output dist/"
}'''},
   {"text": "Add the budget check as a script, not as a human habit.",
    "code": r"""const bytes = require('zlib').gzipSync(require('fs').readFileSync('dist/app.css')).length;
if (bytes > 40000) { console.error('CSS budget exceeded: ' + bytes); process.exit(1); }
console.log('CSS gzipped: ' + bytes + ' bytes');"""},
   {"text": "Run it in CI on every pull request, with the number in the log.",
    "code": r"""- run: npm ci && npm run css:build && npm run css:post && npm run css:purge && node scripts/budget.js"""},
   {"text": "Safelist what purge cannot see, and nothing else.",
    "code": r"""// purgecss.config.js
module.exports = { safelist: ['is-open', 'is-active', /^toast-/] };"""},
   {"text": "Check the effect on a real page, not just the byte count.",
    "code": r"""# before: 230KB CSS, 31KB gzip, LCP 3.4s on mobile
# after:  38KB CSS, 9KB gzip, LCP 1.9s, budget enforced in CI"""}],
  "done": ["The build fails on a pull request that pushes the CSS over budget.",
           "The gzipped size is printed on every run, not discovered in production.",
           "Purge safelists only the classes built in JavaScript, and each one has a comment.",
           "A real page's LCP is measured before and after, not just the file size."],
  "learn": "That a CSS budget is a CI check, not an intention, and that the tools only help when the order and the safelist are deliberate."},
]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "practical", "practical", "fundamentals",
 "practical", "debugging", "system design", "practical", "debugging",
]

DIAGRAMS = {
 "concept": {
  'Partials, modules and @use': {
   "svg": chain([{'t': '_tokens.scss', 's': 'declares defaults with !default, so a project can configure them', 'f': 'fails here: a value without !default cannot be overridden without editing the file'}, {'t': '_index.scss', 's': 'forwards the public modules as one entry point', 'f': 'fails here: a private module forwarded by accident becomes part of the API'}, {'t': 'app.scss with @use', 's': 'loads each module once, with a namespace and a configuration', 'f': 'fails here: configuring a module after it loaded throws already loaded'}, {'t': 'Module graph', 's': 'resolves each file exactly once, regardless of how many import it', 'f': 'fails here: a circular reference between two modules is a compile error'}, {'t': 'Compiled CSS', 's': 'contains each rule once, in cascade order', 'f': 'fails here: order changed by the graph, so an override that relied on import order stops working'}, {'t': 'The consumer', 's': 'configures once and uses namespaced members', 'f': 'fails here: reading a variable globally after the move gives Undefined variable'}]),
   "caption": 'How a stylesheet becomes a module graph, and where the configuration has to happen.',
   "steps": steps(('_tokens.scss', 'declares the design values, with !default so they can be configured', 'variables and maps in a namespace', "a token without !default silently wins over the project's configuration, and the only fix is editing a vendored file"), ('_index.scss', 'forwards the modules that are meant to be public', 'one entry point a consumer can @use', 'forgetting to forward a module makes it unreachable, and forwarding everything makes private helpers part of the API you have to support'), ('app.scss', 'loads the modules it needs with a namespace and optional configuration', 'the resolved module graph', 'the with() clause only works on the first load, so configuring after any other file used the module throws a compile error'), ('Module graph', 'evaluates each file once and detects cycles', "one instance of each module's CSS", 'with @import the same file evaluated repeatedly and duplicated its rules; with @use a cycle is an error rather than an infinite loop'), ('Compiled CSS', 'holds each rule once, in the order the graph resolves', 'a single stylesheet for the browser', 'moving from @import to @use can reorder output, which surfaces an override that was only working because of import order'), ('Consumer', 'configures the theme at one entry file and reads namespaced members', 'the final CSS for that product', 'code that read a global variable keeps compiling under @import and breaks under @use, which is why the migration is done in steps with a diff')),
  },
  'The build: watch, compile, and where the CSS goes': {
   "svg": chain([{'t': 'scss/app.scss', 's': 'the entry file, importing only what the page needs', 'f': 'fails here: an entry per page that drifts, so two pages share different resets'}, {'t': 'Dart Sass', 's': 'compiles with a load path so @use can find node_modules', 'f': "fails here: no load path gives Can't find stylesheet to import"}, {'t': 'app.css', 's': 'one file, compressed in production, with maps in development', 'f': 'fails here: source maps shipped to production expose your source layout'}, {'t': 'PostCSS', 's': 'adds prefixes for the browsers you actually support', 'f': 'fails here: running it before purge can leave rules the purge then removes'}, {'t': 'Purge', 's': 'removes selectors that no template uses', 'f': 'fails here: a class built in JavaScript is invisible to it and disappears in production'}, {'t': 'Browser', 's': 'receives a smaller file, gzipped by the CDN', 'f': 'fails here: the budget was measured on disk, not over the wire'}]),
   "caption": 'The path from source to the browser, and the six places a build goes wrong quietly.',
   "steps": steps(('scss/app.scss', 'names the partials this site needs, and nothing else', 'an import graph for the compiler', 'an entry per page looks tidy and produces two stylesheets that disagree about the reset, so a component looks different on each page'), ('Dart Sass', 'resolves modules, applies functions and mixins, and writes CSS', 'a CSS file and a source map', 'a missing load path is the most common first failure on a new machine, and the error names the file but not the missing flag'), ('app.css', 'is the artifact, and in production it should be compressed and without a source map', 'a file for the next tool', 'shipping the map exposes your source structure to anyone who opens devtools, which is a small information leak and a large surprise'), ('PostCSS', 'runs autoprefixer and any other transformation you configured', 'the same CSS with vendor prefixes', 'running purge before this step can remove a rule the prefixer was about to duplicate, and the result differs between machines that ran them in different orders'), ('Purge', 'drops selectors that no template, script or safelist mentions', 'a smaller stylesheet', 'a class assembled by string concatenation is invisible here, so it works in development and disappears in the production build'), ('Browser', 'downloads the gzipped file from the CDN and parses it', 'rendered styles', 'the number that matters is the gzipped transfer size, not the file on disk, and a budget measured the wrong way never fails when it should')),
  },
 },
 "company": {},
}

VIDEOS = {
 "Sass is two syntaxes and one compiler": {
  "id": "_a5j7KoflTs", "title": "Sass Tutorial for Beginners - CSS With Superpowers",
  "channel": "freeCodeCamp.org", "length": "2:02:59", "views": "930K",
  "why": "Two hours from installation to a full project, and at 930K views the most complete free course on the language. Long, and it covers the syntaxes and the compiler in the first twenty minutes if that is all you need.",
 },
 "Variables, maps, and scope": {
  "id": "u-f72IQMloA", "title": "Sass Tutorials #2 - The Basics of Variables in Sass",
  "channel": "Syntax", "length": "8:45", "views": "94K",
  "why": "Nine minutes on variables, scope and defaults with the compiled output shown, which is the part that decides whether a theme is configurable. It is fourteen years old and predates modules, so read it for the concepts and use @use for the syntax.",
 },
 "Nesting and the selector you did not mean": {
  "id": "lIiu7h4Oihw", "title": "Learn SCSS (Sass) and BEM naming methodology by refactoring - HTML/CSS Tutorial",
  "channel": "Ironclad Tutorials", "length": "1:32:56", "views": "9.9K",
  "why": "A long refactor of a real stylesheet from deep nesting to BEM with two levels, which is the lesson this concept teaches. Under 10K views, and the only video that shows the before and after on a whole page rather than a snippet.",
 },
 "Mixins and functions: the difference": {
  "id": "F34FF9AizY0", "title": "Sass Tutorials #4 - Using Mixins",
  "channel": "Syntax", "length": "6:21", "views": "56K",
  "why": "Six minutes on @mixin and @include with arguments and a @content block, from a series that keeps each video to one idea. It does not cover functions, which the page's code does, so treat it as the mixin half.",
 },
 "Partials, modules and @use": {
  "id": "CR-a8upNjJ0", "title": "Stop using @import with Sass | @use and @forward explained",
  "channel": "Kevin Powell", "length": "13:13", "views": "279K",
  "why": "Thirteen minutes on why @import is deprecated and how @use and @forward replace it, with a real refactor. At 279K views it is the most watched explanation of the change, and it is the one to watch before touching a legacy build.",
 },
 "The build: watch, compile, and where the CSS goes": {
  "id": "o4cECvhrBo8", "title": "Stop using an extension to compile Sass",
  "channel": "Kevin Powell", "length": "21:39", "views": "135K",
  "why": "Twenty minutes setting up a real npm build instead of an editor extension, which is the difference between a reproducible build and a local habit. 135K views, and it covers the watch and script setup this concept describes.",
 },
 "Math, units, and the calc that broke": {
  "id": "sXE3nwjCY_w", "title": "SASS Tutorial (build your own CSS library) #7 - Using Math",
  "channel": "Net Ninja", "length": "6:31", "views": "38K",
  "why": "Six minutes on arithmetic, units and the built in math functions inside a real library build. It was recorded just as the slash deprecation landed, so pair it with math.div from this page's code.",
 },
 "Migrating and shipping: deprecations, and not shipping 2MB of CSS": {
  "id": "dOnYNEXv9BM", "title": "Sass @import is being replaced with @use and @forward",
  "channel": "Coder Coder", "length": "22:01", "views": "44K",
  "why": "Twenty two minutes on the migration itself: what changes in the files, what breaks, and how to do it incrementally. 44K views, and it is the closest thing to a migration guide in video form.",
 },
}

PAGE["concepts"].extend([
 {"name": "Interpolation: putting values inside names",
  "body": "Interpolation is `#{}`, and it is the one Sass feature that works on names rather than values: a selector, a property name, an at-rule, or a string. `.#{$variant}` builds a class name, `#{$side}` builds `margin-#{$side}`, and `[data-theme='#{$name}']` builds an attribute selector. It is not concatenation: `#{$a}-#{$b}` produces a string, while `$a + $b` on strings produces a quoted string, and the two behave differently when they reach the compiler. Three rules keep it predictable. Inside a quoted string, interpolation removes the quotes from the value it inserts, which is usually what you want for a selector and never what you want for content. In a value position it turns the result into an unquoted string, so `width: #{$a + $b}` may produce `20px30px` rather than a sum, and `calc()` is the place for real arithmetic. And CSS custom properties are not evaluated by Sass, so a Sass value has to be interpolated into them: `--gap: #{$gap};` works, `--gap: $gap;` emits the literal `$gap` and silently does nothing.",
  "code": r"""// names built from data: a class per variant and per side
$variants: primary, ghost, danger;

@each $variant in $variants {
  .btn-#{$variant} {
    @if $variant == primary { background: #2563eb; color: #fff; }
    @if $variant == ghost { background: transparent; border: 1px solid #2563eb; }
    @if $variant == danger { background: #b91c1c; color: #fff; }
  }
}

@each $side in top, right, bottom, left {
  .m-#{$side} { margin-#{$side}: 8px; }
}

// CSS custom properties are not evaluated by Sass: interpolate the value
$gap: 12px;
.card {
  --gap: #{$gap};          // --gap: 12px
  padding: var(--gap);
}

// and the trap: interpolation in a value position is a string, not a number
// width: #{$a + $b};     -> may emit 20px30px, which the browser drops""",
  "lang": "css"},
 {"name": "Colour functions and a palette from one brand colour",
  "body": "Sass colour functions are how a design system keeps one source of truth for colour, and the modern module changes which ones you should call. `lighten()` and `darken()` still work but are deprecated, and they were always a blunt tool: `lighten($c, 10%)` adds ten percent of the full lightness range, so the same call on a light and a dark colour produces very different results. `color.adjust($c, $lightness: 10%)` does the same thing with the same caveat, while `color.scale($c, $lightness: 20%)` moves twenty percent of the way to the limit, which is what a designer means and what produces a usable ramp. `color.mix($a, $b, 25%)` blends, `color.change()` sets a channel, and `color.channel($c, 'lightness', $space: hsl)` reads one. The accessibility part is not a Sass feature: a hover state that is 10 percent lighter is often not a visible change on a mid-tone, and contrast has to be checked against the background it will sit on, which is why the palette should be a small set of named tokens rather than a function call scattered through components.",
  "code": r"""@use 'sass:color';

$brand: #2563eb;

// a ramp built by scaling, not by fixed percentages of the whole range
$brand-100: color.scale($brand, $lightness: 80%);
$brand-300: color.scale($brand, $lightness: 40%);
$brand-500: $brand;
$brand-700: color.scale($brand, $lightness: -25%);
$brand-900: color.scale($brand, $lightness: -45%);

// hover and active states that stay visible on a mid tone
.btn {
  background: $brand-500;
  &:hover  { background: $brand-700; }
  &:active { background: $brand-900; }
  &:disabled { background: color.mix($brand, #9ca3af, 30%); }
}

// the check that matters is contrast, and it is not a Sass function:
// $brand-500 on white is about 4.5:1; $brand-300 on white is about 2.4:1 and fails""",
  "lang": "css"},
 {"name": "File organisation: the 7-1 pattern and why it still works",
  "body": "The pattern that has survived is 7-1: seven folders of partials and one entry file that `@use`s them in order. `abstracts` holds variables, functions and mixins with no output of their own. `base` holds resets and element defaults. `layout` holds the page skeleton. `components` holds one file per component. `pages` holds the exceptions. `themes` holds the variable sets for a theme. `vendors` holds third-party CSS you do not edit. The entry file imports them in that order, because order is still the cascade: abstracts first (no output), then base, then layout, then components, then pages and themes. Two things make it work rather than just look tidy. A component file may `@use` abstracts and nothing else, so components cannot depend on each other, which is what stops a stylesheet from becoming a graph. And each folder has an `_index.scss` that `@forward`s its members, so the entry file is seven lines and adding a component touches two files. The failure mode of the alternative, one big file, is not style: it is that nobody can tell what is still used, so nothing is ever deleted.",
  "code": r"""styles/
  main.scss                 // the only entry point
  abstracts/
    _index.scss             // @forward 'tokens'; @forward 'mixins';
    _tokens.scss
    _mixins.scss
  base/
    _reset.scss
    _type.scss
  layout/
    _header.scss
    _grid.scss
  components/
    _button.scss
    _card.scss
  pages/
    _home.scss
  themes/
    _dark.scss
  vendors/
    _normalize.scss

// main.scss, in cascade order, seven lines
@use 'vendors/normalize';
@use 'abstracts';
@use 'base/reset';
@use 'layout/header';
@use 'components/button';
@use 'pages/home';
@use 'themes/dark';""",
  "lang": "css"},
 {"name": "Performance: what actually makes the stylesheet big",
  "body": "Sass compiles fast; the cost that reaches users is the CSS it produces, and the two numbers that matter are the uncompressed bytes and the gzipped bytes, because the second is what goes over the wire. Four things inflate them. A framework imported whole, when the page uses a fraction of it. `@extend` chains, which rewrite every selector that matches and grow the selector list with each use, sometimes exponentially. Nesting that produces long descendant selectors, which are both larger and slower for the browser to match. And theme or variant loops that compile every combination into one file. The measurement is cheap: compile with `--style=compressed`, measure with `wc -c` and `gzip -c | wc -c`, and check coverage in the browser's coverage panel to see how much of the file the page actually uses. The fixes are structural rather than clever: import only the modules you use, split the entry point per route so a page does not download the checkout styles, keep the shared layer small, and let the bundler drop what nothing references. A 200KB stylesheet that gzips to 30KB is usually fine; a 2MB one that gzips to 200KB is a symptom of something being imported twice or extended into a corner.",
  "code": r"""# the numbers that decide, in the order that matters
sass src/main.scss dist/main.css --style=compressed --no-source-map
wc -c dist/main.css                  # 184213 bytes
 gzip -c dist/main.css | wc -c       # 24180 bytes over the wire

# where the bytes went: the largest rules by selector count
# @extend chains: 1 rule, 1,842 selectors
# vendor framework imported whole: 96 KB
# every theme compiled into one file: 41 KB

# the split that fixes the first-load problem
sass src/main.scss dist/main.css --style=compressed      # shared layer
sass src/pages/checkout.scss dist/checkout.css --style=compressed
# and the page loads its own file in addition to the shared one""",
  "lang": "bash"},
 {"name": "Stylelint: the rules that catch what Sass allows",
  "body": "Sass is permissive: it will happily compile six levels of nesting, an unknown function, a misspelled variable that becomes a literal string, and a colour written five different ways. Stylelint is the tool that turns those into errors before the CSS ships. The rules worth turning on are the ones that catch a real problem rather than a preference: `no-descending-specificity` (a later rule that is less specific than an earlier one and will silently lose), `max-nesting-depth`, `selector-class-pattern` to enforce one naming convention, `color-no-invalid-hex`, `scss/at-rule-no-unknown` for a typo in a directive, `scss/no-duplicate-dollar-variables`, and `declaration-block-no-duplicate-properties`. The configuration lives in the repository, the check runs in CI and in a pre-commit hook, and `--fix` handles the formatting rules automatically so the review is about the rules that need a person. The value is not style: a lint rule that bans descending specificity catches the class of bug where a component's styles are overridden by a page's styles and nobody can see why, and that bug otherwise takes an afternoon to find in a browser.",
  "code": r"""// .stylelintrc.json
{
  "extends": ["stylelint-config-standard", "stylelint-config-standard-scss"],
  "rules": {
    "max-nesting-depth": 3,
    "no-descending-specificity": true,
    "selector-class-pattern": "^[a-z][a-z0-9]*(-[a-z0-9]+)*(__[a-z0-9-]+)?(--[a-z0-9-]+)?$",
    "color-no-invalid-hex": true,
    "scss/at-rule-no-unknown": true,
    "scss/no-duplicate-dollar-variables": true,
    "declaration-block-no-duplicate-properties": true
  }
}

// package.json
// "lint:css": "stylelint 'src/**/*.scss' --max-warnings 0"
// "lint:css:fix": "stylelint 'src/**/*.scss' --fix"

// and the rule that fires on the code you were about to merge:
// 12:5  error  Expected selector ".card .title" to come before ".card.is-open .title"  no-descending-specificity""",
  "lang": "css"}
])
