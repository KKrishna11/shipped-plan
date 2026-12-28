/* Shipped — the whole sheet, in the order that gets you hired.
   Plain JS, hash routing, no build step.
   Coverage comes from one fetch: a published tab of the sheet as CSV.
   The page copy for each skill comes from data/skills.js (generated from content/). */

var CONFIG = {
  // The sheet's own CSV export. Works while the sheet is shared as "anyone with the link can view";
  // no publishing needed. Change the gid if the tab changes.
  SHEET_CSV_URL: "https://docs.google.com/spreadsheets/d/1FJjH0niWtZz5KO19Unowjd-U4kVKjZDL1uDJmkS4D_4/gviz/tq?tqx=out:csv&gid=0"
};

var STORE_KEY = "shipped.progress.v2";
var main = document.getElementById("main");
var store = { shipped: {}, read: {} };

/* ---------- helpers ---------- */
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}
function pad(n) { return (n < 10 ? "0" : "") + n; }
function slugify(name) {
  var k = String(name).trim().toLowerCase();
  var over = { "c#": "c-sharp", ".net": "dot-net", "google pub/sub": "google-pubsub" };
  if (over[k]) return over[k];
  return k.replace(/&/g, " and ").replace(/\./g, "").replace(/\//g, " ")
    .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
function save() { try { localStorage.setItem(STORE_KEY, JSON.stringify(store)); } catch (e) {} }
function readCount() { return Object.keys(store.read || {}).length; }
function isRead(slug) { return !!(store.read && store.read[slug]); }
function totalPages() { return (window.SKILLS_DATA && window.SKILLS_DATA.counts && window.SKILLS_DATA.counts.distinct) || 190; }
function pageTitleOf(slug) {
  if (window.DEEP && window.DEEP[slug]) return window.DEEP[slug].title;
  var b = window.SKILLS_DATA;
  if (b) for (var i = 0; i < b.categories.length; i++) {
    var es = b.categories[i].entries;
    for (var j = 0; j < es.length; j++) if (es[j].slug === slug) return es[j].name;
  }
  return slug;
}
function load() {
  try { var raw = localStorage.getItem(STORE_KEY); if (raw) store = Object.assign(store, JSON.parse(raw)); } catch (e) {}
}

function parseCSV(text) {
  var rows = [], row = [], cell = "", i = 0, inQ = false, c;
  text = text.replace(/^\uFEFF/, "");
  while (i < text.length) {
    c = text[i];
    if (inQ) {
      if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i += 2; continue; } inQ = false; i++; continue; }
      cell += c; i++; continue;
    }
    if (c === '"') { inQ = true; i++; continue; }
    if (c === ",") { row.push(cell); cell = ""; i++; continue; }
    if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; i++; continue; }
    if (c === "\r") { i++; continue; }
    cell += c; i++;
  }
  if (cell.length || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

/* ---------- data ---------- */
var cache = null;

function indexContent(data) {
  var bySlug = {};
  data.categories.forEach(function (c) {
    c.entries.forEach(function (e) {
      if (e.content) bySlug[e.slug] = { content: e.content, category: c.name, name: e.name };
    });
  });
  return bySlug;
}

function fromSheet(rows, bundled) {
  if (!rows.length) return null;
  var head = rows[0].map(function (h) { return String(h).trim(); });
  var bySlug = indexContent(bundled);
  var cats = head.map(function (h) { return { name: h || "Untitled column", entries: [] }; });
  rows.slice(1).forEach(function (r) {
    for (var i = 0; i < head.length; i++) {
      var v = (r[i] || "").trim();
      if (!v) continue;
      var s = slugify(v);
      cats[i].entries.push({ name: v, slug: s, hasPage: !!bySlug[s], content: bySlug[s] ? bySlug[s].content : null });
    }
  });
  return cats.filter(function (c) { return c.name || c.entries.length; });
}

function counts(cats) {
  var seen = {}, entries = 0, pages = 0;
  cats.forEach(function (c) {
    c.entries.forEach(function (e) {
      entries++;
      if (!seen[e.slug]) { seen[e.slug] = 1; if (e.hasPage) pages++; }
    });
  });
  // how many of the sheet's skills actually have a full page written
  var full = 0;
  var deep = window.DEEP || {};
  Object.keys(deep).forEach(function (k) { if (seen[k]) full++; });
  return { entries: entries, distinct: Object.keys(seen).length, pages: pages, full: full };
}

function readCSV(url, bundled) {
  // a cache buster keeps a cell he just edited from being served from Google's cache
  var bust = url.indexOf("docs.google.com") > -1 ? (url + "&_=" + Date.now()) : url;
  var work = fetch(bust, { cache: "no-store" })
    .then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.text(); })
    .then(function (txt) {
      if (!txt || txt.indexOf(",") === -1) throw new Error("not csv");
      var cats = fromSheet(parseCSV(txt), bundled);
      if (!cats || !cats.length) throw new Error("empty");
      return cats;
    });
  // a hung request must not hold the page: fail after 3s so the fallback runs
  return Promise.race([work, new Promise(function (_, reject) {
    setTimeout(function () { reject(new Error("timeout")); }, 3000);
  })]);
}

function getData() {
  if (cache) return Promise.resolve(cache);
  var bundled = window.SKILLS_DATA;
  var base = { categories: bundled.categories, stages: bundled.stages };
  // 1. the sheet itself, 2. the copy CI pulled on the last run, 3. the copy built with the site
  var chain = readCSV(CONFIG.SHEET_CSV_URL, bundled)
    .catch(function () { return readCSV("data/sheet.csv", bundled); })
    .catch(function () { return base.categories; });
  return chain.then(function (cats) {
    var d = { categories: cats, stages: base.stages };
    d.counts = counts(cats);
    d.source = cats === base.categories ? "built in" : "sheet";
    cache = d;
    return d;
  });
}

function findSkill(data, slug) {
  for (var i = 0; i < data.categories.length; i++) {
    var c = data.categories[i];
    for (var j = 0; j < c.entries.length; j++) {
      if (c.entries[j].slug === slug) return { entry: c.entries[j], category: c.name };
    }
  }
  return null;
}

/* ---------- views ---------- */
function coverageLine(c) {
  return '<p class="coverage"><b>' + c.entries + '</b> entries in the sheet · <b>' + c.distinct +
    '</b> distinct skills · <b>' + c.pages + '</b> with a page' +
    (typeof c.full === "number" ? ' · <b>' + c.full + '</b> written in full' : '') +
    (c.pages < c.distinct ? ' · <span class="gap">' + (c.distinct - c.pages) + ' still to write</span>' : '') + "</p>";
}

function resumeStrip() {
  var last = store.last && store.last.slug;
  if (!last) return "";
  var title = pageTitleOf(last);
  var n = readCount(), total = totalPages();
  var pct = total ? Math.round((n / total) * 100) : 0;
  return '<section class="resume">' +
    '<p class="resume-label">Continue where you left off</p>' +
    '<a class="resume-card" href="#/skill/' + esc(last) + '">' +
      '<span class="resume-name">' + esc(title) + "</span>" +
      '<span class="resume-go">pick up &rsaquo;</span>' +
    "</a>" +
    '<div class="resume-progress"><div class="resume-track"><span style="width:' + pct + '%"></span></div>' +
    '<span class="resume-count">' + n + " of " + total + " pages read</span></div>" +
    "</section>";
}

function viewHome(data) {
  var stages = data.stages.map(function (s) {
    return '' +
      '<li class="stage-row">' +
        '<a class="stage-link" href="#/stage/' + s.n + '">' +
          '<span class="stage-no">' + pad(s.n) + "</span>" +
          "<span>" +
            '<span class="stage-name">' + esc(s.name) + "</span>" +
            '<span class="stage-why">' + esc(s.why) + "</span>" +
          "</span>" +
          '<span class="stage-meta">weeks ' + esc(s.weeks) + "<br>" + s.skills.length + " skills</span>" +
        "</a>" +
      "</li>";
  }).join("");

  main.innerHTML = '' +
    '<section class="hero">' +
      '<p class="eyebrow">The six-month path</p>' +
      '<h1 class="display">Every skill on the sheet,<br><em>in the order</em> that gets you hired.</h1>' +
      '<p class="lede">' + data.counts.entries + " entries across " + data.categories.length +
        " areas, " + data.counts.distinct + " distinct skills, each with its own page. The order below is the site's own argument: " +
        "where to start, what depends on what, and what you build to prove each one.</p>" +
      coverageLine(data.counts) +
      '<div class="hero-actions"><a class="btn" href="#/roles">Pick your role</a>' +
        '<a class="btn ghost" href="#/contents">See every skill</a>' +
        '<a class="btn ghost" href="#/tracks">Browse by track</a>' +
        '<a class="btn ghost" href="#/interview">Interview bank</a>' +
        '<a class="btn ghost" href="#/portfolio">Your portfolio</a></div>' +
    "</section>" +
    resumeStrip() +
    '<h2 class="section">The path</h2>' +
    '<ol class="stages">' + stages + "</ol>" +
    '<p class="small">The sheet decides what is covered. This order, and the writing on each page, is the site&rsquo;s own.</p>';
  document.title = "Shipped — every skill on the sheet, in the order that gets you hired";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent=data.counts.distinct + " skills";})();
}


function deepStrip() {
  if (!window.DEEP) return "";
  var order = ["javascript", "kafka", "system-design"];
  var keys = order.filter(function (k) { return window.DEEP[k]; });
  if (!keys.length) return "";
  var cards = keys.map(function (k) {
    var d = window.DEEP[k];
    return '<a class="deep-card" href="#/skill/' + k + '"><span class="deep-name">' + esc(d.title) + "</span>" +
      '<span class="deep-note">' + esc((d.standfirst || "").slice(0, 120)) + "…</span></a>";
  }).join("");
  return '<section class="deep-strip"><p class="label">Written in full so far</p><div class="deep-cards">' + cards + "</div></section>";
}

function viewContents(data) {
  var ALIAS = {
    js: ["javascript", "nextjs", "nodejs", "expressjs"],
    ts: ["typescript"],
    py: ["python", "pandas", "pytorch"],
    k8s: ["kubernetes"],
    db: ["sql", "nosql", "postgres", "mysql", "mongodb"],
    "react": ["reactjs", "react native"],
    "node": ["nodejs", "nextjs"],
    "ai": ["ai agents", "llm applications", "machine learning"],
    "ml": ["machine learning", "pytorch", "tensorflow"],
    "ci": ["cicd", "ci/cd", "github actions"],
    "api": ["rest apis", "graphql", "grpc", "api design"],
  };
  var rows = [];
  data.categories.forEach(function (c) {
    c.entries.forEach(function (e) {
      var deep = window.DEEP && window.DEEP[e.slug];
      rows.push({
        name: e.name, slug: e.slug, cat: c.name, hasPage: !!e.hasPage,
        deep: !!deep, interview: !!(deep && deep.interview && deep.interview.length),
        key: (e.name + " " + e.slug.replace(/-/g, " ") + " " + c.name).toLowerCase(),
      });
    });
  });
  var interviewCount = rows.filter(function (r) { return r.interview; }).length;

  var state = { q: "", cat: "all", interview: false, page: "all", read: false };

  function matches(r) {
    if (state.cat !== "all" && r.cat !== state.cat) return false;
    if (state.interview && !r.interview) return false;
    if (state.page === "full" && !r.deep) return false;
    if (state.page === "none" && r.hasPage) return false;
    if (state.read && !isRead(r.slug)) return false;
    var q = state.q.trim().toLowerCase();
    if (!q) return true;
    if (q === "interview") return r.interview;
    if (r.key.indexOf(q) > -1) return true;
    var al = ALIAS[q];
    if (al) {
      for (var i = 0; i < al.length; i++) if (r.key.indexOf(al[i]) > -1) return true;
    }
    return false;
  }

  function entryEl(r) {
    var read = isRead(r.slug);
    var cls = "entry" + (r.hasPage ? "" : " missing") + (read ? " read" : "");
    var mark = (read ? '<span class="entry-read" title="You have read this page">read</span>' : "") +
      (r.interview ? '<span class="entry-interview" title="Carries interview questions">interview</span>' : "");
    if (!r.hasPage) return '<span class="' + cls + '">' + esc(r.name) + mark + '<span class="entry-note">no page yet</span></span>';
    return '<a class="' + cls + '" href="#/skill/' + r.slug + '">' + esc(r.name) + mark + "</a>";
  }

  function render() {
    var shown = rows.filter(matches);
    var byCat = {};
    shown.forEach(function (r) { (byCat[r.cat] = byCat[r.cat] || []).push(r); });
    var sections = Object.keys(byCat).map(function (name) {
      return '<section class="cat"><div class="cat-head"><h3 class="cat-name">' + esc(name) + "</h3>" +
        '<span class="cat-count">' + byCat[name].length + "</span></div>" +
        '<ul class="entries">' + byCat[name].map(function (r) { return "<li>" + entryEl(r) + "</li>"; }).join("") + "</ul></section>";
    }).join("");
    document.getElementById("skill-list").innerHTML = sections ||
      '<p class="lede">Nothing matches that. Try a shorter word, or clear the filters.</p>';
    document.getElementById("shown-count").textContent = shown.length + " of " + rows.length + " skills";
  }

  var cats = ["all"].concat(data.categories.map(function (c) { return c.name; }));
  main.innerHTML = "" +
    '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Every skill</span></div>' +
    '<h1 class="plan-title">The sheet, column by column</h1>' +
    '<p class="lede">Same order as your sheet, so you can open them side by side and check every column lines up.</p>' +
    '<p class="track-link"><a href="#/tracks">Or browse the nine tracks &rsaquo;</a></p>' +
    coverageLine(data.counts) +
    '<p class="interview-line"><span class="itag">' + readCount() + ' of ' + data.counts.distinct + ' pages read</span> ' +
    "Tick a page as read on its own page and it shows here.</p>" +
    '<p class="interview-line"><span class="itag">' + interviewCount + ' carry interview questions</span>' +
    "Start with those if a placement season is close.</p>" +
    deepStrip() +
    '<div class="finder">' +
    '<input id="q" class="finder-q" type="search" placeholder="Search a skill, or try js, k8s, interview" aria-label="Search skills" autocomplete="off">' +
    '<select id="cat" class="finder-cat" aria-label="Filter by column">' +
    cats.map(function (c) { return '<option value="' + esc(c) + '">' + (c === "all" ? "Every column" : esc(c)) + "</option>"; }).join("") +
    "</select>" +
    '<div class="finder-chips">' +
    '<button type="button" class="chip" data-f="interview">Interview ready</button>' +
    '<button type="button" class="chip" data-f="full">Full page</button>' +
    '<button type="button" class="chip" data-f="none">No page yet</button>' +
    '<button type="button" class="chip" data-f="read">Read</button>' +
    '<span id="shown-count" class="finder-count"></span>' +
    "</div></div>" +
    '<div class="cats" id="skill-list"></div>';

  var q = document.getElementById("q");
  q.addEventListener("input", function () { state.q = q.value; render(); });
  document.getElementById("cat").addEventListener("change", function (e) { state.cat = e.target.value; render(); });
  [].forEach.call(document.querySelectorAll(".chip"), function (b) {
    b.addEventListener("click", function () {
      var f = b.getAttribute("data-f");
      if (f === "interview") { state.interview = !state.interview; b.classList.toggle("on", state.interview); }
      if (f === "full") { state.page = state.page === "full" ? "all" : "full"; b.classList.toggle("on", state.page === "full"); }
      if (f === "none") { state.page = state.page === "none" ? "all" : "none"; b.classList.toggle("on", state.page === "none"); }
      if (f === "read") { state.read = !state.read; b.classList.toggle("on", state.read); }
      render();
    });
  });
  render();
  document.title = "Every skill on the sheet — Shipped";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent=data.counts.entries + " entries";})();
}

function viewStage(data, n) {
  var st = data.stages.filter(function (s) { return String(s.n) === String(n); })[0];
  if (!st) return viewHome(data);
  var list = st.skills.map(function (s) {
    return '<li><a class="' + (s.hasPage ? "entry" : "entry missing") + '" href="' + (s.hasPage ? "#/skill/" + s.slug : "#/contents") + '">' + esc(s.name) + "</a></li>";
  }).join("");
  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Stage ' + st.n + "</span></div>" +
    '<p class="eyebrow">Stage ' + st.n + " · weeks " + esc(st.weeks) + "</p>" +
    '<h1 class="plan-title">' + esc(st.name) + "</h1>" +
    '<p class="lede">' + esc(st.why) + "</p>" +
    '<h2 class="section">' + st.skills.length + " skills in this stage</h2>" +
    '<ul class="entries wide">' + list + "</ul>" +
    '<div class="pager"><a href="#/">The path</a><span class="spacer"></span>' +
      (st.n > 1 ? '<a href="#/stage/' + (st.n - 1) + '">← Stage ' + (st.n - 1) + "</a>" : "") +
      (st.n < data.stages.length ? '<a href="#/stage/' + (st.n + 1) + '">Stage ' + (st.n + 1) + " →</a>" : "") +
    "</div>";
  document.title = st.name + " — Shipped";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent="Stage " + st.n;})();
}

function part(no, label, body) {
  return '<li class="part"><p class="part-label"><span class="part-no">' + no + "</span>" + esc(label) + "</p>" + body + "</li>";
}

function viewSkill(data, slug) {
  var found = findSkill(data, slug);
  if (!found || !found.entry.hasPage) {
    main.innerHTML = '<h1 class="plan-title">Not written yet</h1><p class="lede">This skill is on the sheet but its page is still being written.</p>' +
      '<p><a class="btn" href="#/contents">Back to the list</a></p>';
    return;
  }
  var e = found.entry, c = e.content;
  var shipped = !!store.shipped[slug];
  var parts = "";
  if (c.matters) parts += part("01", "Why it still matters", '<p class="part-text lead">' + esc(c.matters) + "</p>");
  if (c.edge) parts += part("02", "What a prompt cannot do for you", '<p class="part-text">' + esc(c.edge) + "</p>");
  if (c.learn) parts += part("03", "What to learn", '<p class="part-text">' + esc(c.learn) + "</p>");
  if (c.reads && c.reads.length) {
    var reads = c.reads.map(function (r) {
      var host = "";
      try { host = new URL(r.url).hostname.replace(/^www\./, ""); } catch (err) {}
      return '<li><a href="' + esc(r.url) + '" target="_blank" rel="noopener noreferrer">' + esc(r.title) + "</a>" +
        '<span class="read-host">' + esc(host) + "</span></li>";
    }).join("");
    parts += part("04", "The blogs worth your time", '<ul class="reads">' + reads + "</ul>");
  }
  if (c.sd) parts += part("05", "The system design piece", '<p class="part-text">' + esc(c.sd) + "</p>");
  if (c.build) parts += part(c.sd ? "06" : "05", "The smallest thing to build that proves it", '<p class="part-text">' + esc(c.build) + "</p>");

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/contents">Every skill</a><span class="sep">/</span><span>' + esc(found.category) + "</span></div>" +
    '<section class="week-head">' +
      '<p class="week-kicker">' + esc(found.category) + "</p>" +
      '<h1 class="week-name">' + esc(e.name) + "</h1>" +
      '<div class="week-meta">' + (shipped ? '<span style="color:var(--accent)">shipped</span>' : "<span>not shipped yet</span>") + "</div>" +
    "</section>" +
    '<ol class="parts">' + parts + "</ol>" +
    '<div class="shipbar">' +
      '<div class="shipbar-line"><span class="shipbar-count">' + (shipped ? "On your portfolio" : "Build it, then tick it") + "</span>" +
        (shipped ? '<span class="stamp">Shipped</span>' : "") + "</div>" +
      '<button type="button" class="btn" id="ship-skill" data-slug="' + esc(slug) + '">' + (shipped ? "Shipped — undo" : "I built it") + "</button>" +
    "</div>" +
    '<div class="pager"><a href="#/contents">Every skill</a><span class="spacer"></span><a href="#/portfolio">Portfolio →</a></div>';
  document.title = e.name + " — what it is, what still matters, what to build";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent=found.category;})();
}

function viewPortfolio(data) {
  var items = [];
  data.categories.forEach(function (c) {
    c.entries.forEach(function (e) {
      if (store.shipped[e.slug] && e.content && !items.some(function (x) { return x.slug === e.slug; })) {
        items.push({ slug: e.slug, name: e.name, cat: c.name, build: e.content.build });
      }
    });
  });
  var list = items.map(function (it) {
    return '<li class="work-item"><div class="work-top"><h3 class="work-title"><a href="#/skill/' + it.slug + '">' + esc(it.name) + "</a></h3>" +
      '<span class="work-week">' + esc(it.cat) + "</span></div>" +
      '<p class="work-what">' + esc(it.build) + "</p></li>";
  }).join("");
  var body = items.length
    ? '<ol class="work">' + list + "</ol>"
    : '<div class="empty"><p class="body" style="margin:0 0 4px">Nothing shipped yet.</p>' +
      '<p class="small">Open any skill, build the smallest thing that proves it, and tick it. This page fills itself in.</p>' +
      '<a class="btn" href="#/contents">Pick the first skill</a></div>';

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Portfolio</span></div>' +
    '<section class="portfolio-head">' +
      '<p class="eyebrow">Proof of work</p>' +
      '<h1 class="portfolio-name"><span class="name-field" id="student-name" contenteditable="true" spellcheck="false" role="textbox" aria-label="Your name" data-placeholder="Your name">' + esc(store.name || "") + "</span></h1>" +
      '<div class="portfolio-count"><span><b>' + items.length + "</b> shipped</span><span><b>" + data.counts.distinct + "</b> skills on the sheet</span></div>" +
    "</section>" + body +
    '<div class="pager"><a href="#/contents">Every skill</a><span class="spacer"></span></div>';
  document.title = "Portfolio — Shipped";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent=items.length + " shipped";})();
}


/* ---------- deep learning pages ---------- */
var KEYWORDS = {
  js: "const let var function return if else for while of in new class extends async await try catch finally throw typeof instanceof this null undefined true false import export from default switch case break continue delete do yield",
  py: "def class return if elif else for while in not and or import from as with try except finally raise lambda None True False yield async await pass global",
  sql: "SELECT FROM WHERE JOIN LEFT RIGHT INNER OUTER ON GROUP BY ORDER LIMIT INSERT INTO VALUES UPDATE SET DELETE CREATE INDEX TABLE BEGIN COMMIT ROLLBACK ALTER ADD CONSTRAINT PRIMARY KEY FOREIGN RETURNS AS AND OR NOT NULL",
  java: "public private protected class interface extends implements static final void int long double float boolean char String new return if else for while do switch case break continue try catch finally throw throws import package this super null true false abstract synchronized volatile transient enum record var",
  php: "<?php function return if else elseif endif foreach as for while do switch case break continue class extends implements public private protected static final new echo print require include namespace use try catch finally throw null true false array int string float bool void match fn readonly",
  bash: "curl docker run build if then fi for do done echo export cd git npm node python3 tools sh",
  yaml: "true false"
};

function hl(code, lang) {
  var kw = (KEYWORDS[lang] || "").split(" ").filter(Boolean);
  var pattern = /(\/\/[^\n]*|#[^\n]*|--[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`|\b\d+(?:\.\d+)?\b)/g;
  var parts = String(code).split(pattern);
  var out = "";
  for (var i = 0; i < parts.length; i++) {
    var t = parts[i];
    if (t === undefined || t === "") continue;
    if (/^\/\//.test(t) || /^#/.test(t) || /^--/.test(t)) { out += '<span class="c-com">' + esc(t) + "</span>"; continue; }
    if (/^["'`]/.test(t)) { out += '<span class="c-str">' + esc(t) + "</span>"; continue; }
    if (/^\d/.test(t)) { out += '<span class="c-num">' + esc(t) + "</span>"; continue; }
    if (kw.length) {
      out += esc(t).replace(/[A-Za-z_][A-Za-z0-9_]*/g, function (w) {
        return kw.indexOf(w) > -1 || kw.indexOf(w.toUpperCase()) > -1
          ? '<span class="c-kw">' + w + "</span>" : w;
      });
    } else {
      out += esc(t);
    }
  }
  return out;
}

function codeLines(code, lang) {
  var lines = String(code).replace(/\s+$/, "").split("\n");
  return lines.map(function (line) { return '<span class="cl">' + hl(line, lang) + "</span>"; }).join("");
}

function figureBlock(d) {
  if (!d || !d.svg) return "";
  var walk = (d.steps || []).map(function (s, i) {
    return '<li><p class="walk-box"><span class="walk-no">' + (i + 1) + "</span>" + esc(s.box) + "</p>" +
      '<p class="walk-line"><span class="label">Responsible for</span>' + esc(s.does) + "</p>" +
      '<p class="walk-line"><span class="label">What travels to the next box</span>' + esc(s.sends) + "</p>" +
      '<p class="walk-line walk-break"><span class="label">Where it breaks, and what you see</span>' + esc(s.breaks) + "</p></li>";
  }).join("");
  return '<figure class="diagram"><div class="diagram-svg">' + d.svg + "</div>" +
    '<figcaption>' + esc(d.caption) + "</figcaption></figure>" +
    (walk ? '<p class="label-row">Reading the diagram</p><ol class="walk">' + walk + "</ol>" : "");
}

function itag(label, big) {
  return '<span class="itag' + (big ? " itag-big" : "") + '">' +
    '<svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M2.5 5.5h11v8h-11z" fill="none" stroke="currentColor" stroke-width="1.2"/><path d="M6 5.5V3.8h4v1.7" fill="none" stroke="currentColor" stroke-width="1.2"/></svg>' +
    esc(label) + "</span>";
}

function videoCard(v) {
  if (!v || !v.id) return "";
  return '<figure class="video">' +
    '<button class="video-play" type="button" data-embed="' + esc(v.id) + '" aria-label="Play video: ' + esc(v.title) + '">' +
    '<img loading="lazy" decoding="async" src="https://i.ytimg.com/vi/' + esc(v.id) + '/hqdefault.jpg" alt="" width="480" height="360">' +
    '<span class="video-btn" aria-hidden="true"></span></button>' +
    '<figcaption><span class="video-title">' + esc(v.title) + "</span>" +
    '<span class="video-meta">' + esc(v.channel) + " · " + esc(v.length) + (v.views ? " · " + esc(v.views) + " views on YouTube" : "") + "</span>" +
    '<span class="video-why">Why this one: ' + esc(v.why) + "</span></figcaption></figure>";
}

function codeBlock(code, lang) {
  var l = lang || "js";
  return '<div class="code"><div class="code-bar"><span>' + esc(l) + '</span>' +
    '<button type="button" class="copy" data-copy>Copy</button></div>' +
    '<pre><code class="lang-' + l + '">' + codeLines(code, l) + "</code></pre></div>";
}

function wordsOf(x) {
  if (typeof x === "string") return (x.match(/[A-Za-z0-9'’-]+/g) || []).length;
  if (Array.isArray(x)) return x.reduce(function (n, v) { return n + wordsOf(v); }, 0);
  if (x && typeof x === "object") return Object.keys(x).reduce(function (n, k) { return n + wordsOf(x[k]); }, 0);
  return 0;
}

function deepOrder() {
  return Object.keys(window.DEEP || {});
}

var deepReloaded = false;
function reloadDeep(slug, again) {
  // a page can arrive before the browser lets go of an older deep.js: fetch it once
  // more, bypassing every cache, so a shipped page never reads as unshipped
  if (deepReloaded) return false;
  deepReloaded = true;
  var src = "";
  Array.prototype.forEach.call(document.scripts, function (s) {
    if (s.src && s.src.indexOf("data/deep.js") > -1) src = s.src.split("?")[0];
  });
  if (!src) return false;
  var el = document.createElement("script");
  el.src = src + "?fresh=" + Date.now();
  el.onload = function () { if (window.DEEP && window.DEEP[slug]) again(); };
  document.head.appendChild(el);
  return true;
}

function readBar(slug) {
  return '<div class="read-bar"><button type="button" class="btn ghost read-toggle" data-read="' + esc(slug) + '">' +
    (isRead(slug) ? "Read — undo" : "Mark as read") + "</button>" +
    '<span class="read-count">' + readCount() + " of " + totalPages() + ' pages read</span>' +
    '<a class="btn ghost read-toggle" href="#/quiz/skill/' + esc(slug) + '">Quiz me on this page</a></div>';
}

function viewDeep(slug) {
  var p = window.DEEP[slug];
  if (!p) return false;
  var order = deepOrder();
  var idx = order.indexOf(slug);
  var prev = idx > 0 ? order[idx - 1] : null;
  var next = idx > -1 && idx < order.length - 1 ? order[idx + 1] : null;
  var words = wordsOf(p);
  var minutes = Math.max(1, Math.round(words / 200));
  var titleOf = function (s) { return (window.DEEP[s] && window.DEEP[s].title) || s; };

  var secs = [
    ["what", "What it is"],
    ["why", "Why it exists"],
    ["concepts", "Core concepts"],
    ["worked", "Worked examples"],
    ["mistakes", "The mistakes everyone makes"],
  ];
  if (p.company && p.company.length) secs.push(["company", "In a real product"]);
  if (p.projects && p.projects.length) secs.push(["projects", "Projects to build"]);
  secs.push(["interview", "Interview questions"]);
  secs.push(["practice", "Practice"]);
  secs.push(["next", "What to read next"]);
  var NUM = {};
  secs.forEach(function (x, i) { NUM[x[0]] = i + 1; });
  var toc = secs.map(function (x) { return [x[0], x[1]]; });   // the <ol> supplies the number, so the text must not repeat it

  var h = "";
  h += '<div class="crumbs"><a href="#/contents">Every skill</a><span class="sep">/</span><span>' + esc(p.title) + "</span></div>";
  h += '<header class="deep-head"><h1 class="week-name">' + esc(p.title) + "</h1>" +
       '<p class="deep-standfirst">' + esc(p.standfirst || "") + "</p>" +
       '<p class="deep-meta">' + words.toLocaleString() + " words · about " + minutes + " minutes · " + (toc.length) + " sections</p>" + readBar(slug) + "</header>";

  h += '<details class="toc-mobile"><summary>Contents</summary><ol>' +
       toc.map(function (t) { return '<li><a href="#' + t[0] + '">' + esc(t[1]) + "</a></li>"; }).join("") +
       "</ol></details>";
  h += '<nav class="toc" aria-label="Contents"><p class="toc-label">Contents</p><ol>' +
       toc.map(function (t) { return '<li><a href="#' + t[0] + '">' + esc(t[1]) + "</a></li>"; }).join("") +
       "</ol></nav>";

  h += '<article class="deep">';
  h += '<div class="ionly-bar"><button type="button" class="ionly-toggle" data-ionly>Show interview only</button>' +
       '<button type="button" class="ionly-back" data-ionly>Back to the full page</button></div>';
  h += '<section id="what"><h2>1. What it is</h2><p class="lead-p">' + esc(p.what.plain) + "</p>" +
       '<p class="picture"><span class="label">Where you meet it</span>' + esc(p.what.picture) + "</p>" +
       (p.what.aside ? '<p class="aside">' + esc(p.what.aside) + "</p>" : "") + "</section>";

  h += '<section id="why"><h2>2. Why it exists</h2><p class="lead-p">' + esc(p.why.problem) + "</p>" +
       '<p class="picture"><span class="label">What people did before</span>' + esc(p.why.before) + "</p>" +
       (p.why.aside ? '<p class="aside">' + esc(p.why.aside) + "</p>" : "") + "</section>";

  h += '<section id="concepts"><h2>3. Core concepts, in order</h2>' +
       p.concepts.map(function (c, i) {
         return '<div class="concept" id="c-' + slugify(c.name) + '">' +
           '<h3><span class="concept-no">' + (i + 1) + "</span>" + esc(c.name) + "</h3>" +
           '<p>' + esc(c.body) + "</p>" + codeBlock(c.code, c.lang || "js") +
           videoCard(p.videos && p.videos[c.name]) +
           figureBlock(p.diagrams && p.diagrams.concept && p.diagrams.concept[c.name]) + "</div>";
       }).join("") + "</section>";

  h += '<section id="worked"><h2>4. Worked examples</h2>' +
       p.worked.map(function (w, i) {
         var steps = w.steps.map(function (s, j) {
           return '<li class="step"><p class="step-text">' + esc(s.text) + "</p>" + codeBlock(s.code, s.lang || "js") + "</li>";
         }).join("");
         return '<div class="worked"><h3><span class="concept-no">' + (i + 1) + "</span>" + esc(w.title) + "</h3>" +
           '<p class="worked-problem"><span class="label">The problem</span>' + esc(w.problem) + "</p>" +
           '<ol class="steps">' + steps + "</ol>" +
           '<p class="worked-final"><span class="label">What you end up with</span>' + esc(w.final) + "</p></div>";
       }).join("") + "</section>";

  h += '<section id="mistakes"><h2>5. The mistakes everyone makes</h2>' +
       p.mistakes.map(function (m) {
         return '<div class="mistake"><h3>' + esc(m.title) + "</h3>" +
           '<div class="wrong"><span class="tag">Wrong</span>' + codeBlock(m.wrong, "js") + "</div>" +
           '<div class="right"><span class="tag">Right</span>' + codeBlock(m.right, "js") + "</div>" +
           '<p class="why"><span class="label">Why</span>' + esc(m.why) + "</p></div>";
       }).join("") + "</section>";

  if (p.company && p.company.length) {
    h += '<section id="company"><h2>' + NUM.company + '. In a real product</h2>' +
         '<p class="section-intro">This is the layer a textbook skips: how the thing actually appears in a company that runs it, where it breaks, and the question that follows.</p>' +
         p.company.map(function (c, i) {
           var flow = c.flow.map(function (s, j) {
             return '<li class="flow-step"><span class="flow-no">' + (j + 1) + "</span>" +
               '<div><p class="flow-text">' + esc(s.step) + "</p>" + codeBlock(s.code, s.lang || "js") + "</div></li>";
           }).join("");
           var fails = (c.failures || []).map(function (f) {
             if (typeof f === "string") {
               return '<li class="fail"><p class="fail-what">' + esc(f) + "</p></li>";
             }
             return '<li class="fail"><p class="fail-what">' + esc(f.what) + "</p>" +
               (f.why ? '<p class="fail-line"><span class="label">Why it happens</span>' + esc(f.why) + "</p>" : "") +
               (f.fix ? '<p class="fail-line"><span class="label">What fixes it</span>' + esc(f.fix) + "</p>" : "") + "</li>";
           }).join("");
           return '<div class="company"><h3><span class="concept-no">' + (i + 1) + "</span>" + esc(c.title) + "</h3>" +
             '<p class="company-context">' + esc(c.context) + "</p>" +
             '<p class="label-row">The flow, in order</p><ol class="flow">' + flow + "</ol>" +
             figureBlock(p.diagrams && p.diagrams.company && p.diagrams.company[c.title]) +
             '<p class="label-row">What breaks in production</p>' +
             '<ul class="fails-list">' + fails + "</ul>" +
             (c.question ? '<p class="company-q"><span class="label">The question that follows</span>' + esc(c.question) + "</p>" : "") + "</div>";
         }).join("") + "</section>";
  }

  if (p.projects && p.projects.length) {
    h += '<section id="projects"><h2>' + NUM.projects + '. Projects to build</h2>' +
      '<p class="lead-p">Each one is sized to finish, and each one is something you can talk about in an interview without inventing anything. The code is a starting point, not the answer.</p>' +
      p.projects.map(function (pr, i) {
        var steps = pr.steps.map(function (st, j) {
          return '<li class="flow-step"><span class="flow-no">' + (j + 1) + "</span>" +
            '<div><p class="flow-text">' + esc(st.text) + "</p>" + (st.code ? codeBlock(st.code, st.lang || "js") : "") + "</div></li>";
        }).join("");
        var done = pr.done.map(function (d) { return "<li>" + esc(d) + "</li>"; }).join("");
        return '<div class="proj"><h3><span class="concept-no">' + (i + 1) + "</span>" + esc(pr.title) + "</h3>" +
          '<p class="proj-brief">' + esc(pr.brief) + "</p>" +
          '<p class="proj-meta">' + esc(pr.time) + " · " + esc(pr.stack) + "</p>" +
          '<p class="label-row">Steps, in order</p><ol class="flow">' + steps + "</ol>" +
          '<p class="label-row">What finished looks like</p><ul class="proj-done">' + done + "</ul>" +
          '<p class="proj-learn"><span class="label">What you learn</span>' + esc(pr.learn) + "</p></div>";
      }).join("") + "</section>";
  }

  h += '<section id="interview"><h2>' + NUM.interview + ". Interview questions" +
       itag("Interview", true) + "</h2>" +
       '<p class="interview-note">' + p.interview.length + " questions, each tagged by the kind of answer it wants. Nothing here is a trick question.</p>" +
       '<ol class="qa">' +
       p.interview.map(function (q) {
         return '<li><p class="q">' + itag(q.kind) + esc(q.q) + '</p><p class="a">' + esc(q.a) + "</p></li>";
       }).join("") + "</ol></section>";

  h += '<section id="practice"><h2>' + NUM.practice + ". Practice</h2>" +
       p.practice.map(function (t, i) {
         return '<div class="practice"><h3><span class="concept-no">' + (i + 1) + "</span>" + esc(t.task) + "</h3>" +
           '<details><summary>What a good answer looks like</summary><p>' + esc(t.good) + "</p></details></div>";
       }).join("") + "</section>";

  h += '<section id="next"><h2>' + NUM.next + '. What to read next</h2><ul class="reads">' +
       (p.next || []).map(function (n) {
         var host = "";
         try { host = new URL(n[1]).hostname.replace(/^www\./, ""); } catch (e) {}
         return '<li><a href="' + esc(n[1]) + '" target="_blank" rel="noopener noreferrer">' + esc(n[0]) + "</a>" +
           '<span class="read-host">' + esc(host) + "</span></li>";
       }).join("") + "</ul></section>";
  h += "</article>";

  h += '<div class="pager deep-pager">' +
    (prev ? '<a href="#/skill/' + prev + '">← ' + esc(titleOf(prev)) + "</a>" : "<span></span>") +
    '<span class="spacer"></span>' +
    (next ? '<a href="#/skill/' + next + '">' + esc(titleOf(next)) + " →</a>" : '<a href="#/contents">Every skill →</a>') +
    "</div>";

  main.innerHTML = h;
  main.classList.add("deep-shell");
  store.last = { slug: slug, at: Date.now() };
  save();
  document.title = p.title + ": what it is, what still matters, and what to build";
  (function(){var tm=document.getElementById("topbar-meta")||document.querySelector(".topbar-meta");if(tm)tm.textContent=minutes + " min read";})();
  if (window.__pendingJump) {
    var jumpTo = window.__pendingJump;
    window.__pendingJump = null;
    setTimeout(function () {
      var el = document.getElementById(jumpTo);
      if (!el) return;
      el.scrollIntoView({ block: "start" });
      el.classList.add("flash");
      setTimeout(function () { el.classList.remove("flash"); }, 2400);
    }, 80);
  }
  return true;
}







/* ---------- study plan ---------- */
function isoDate(d) {
  return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
}
function parseIso(str) {
  var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(str || ""));
  if (!m) return null;
  var d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return isNaN(d.getTime()) ? null : d;
}
function daysBetween(a, b) {
  var one = new Date(a.getFullYear(), a.getMonth(), a.getDate());
  var two = new Date(b.getFullYear(), b.getMonth(), b.getDate());
  return Math.round((two - one) / 86400000);
}
function fmtDay(d) {
  var names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  return names[d.getDay()] + " " + d.getDate() + " " + months[d.getMonth()];
}

function planFor(role, startDate, targetDate) {
  var ordered = [];
  ["core", "important", "good"].forEach(function (tier) {
    role.skills.filter(function (s) { return s.tier === tier; }).forEach(function (s) { ordered.push(s); });
  });
  var totalDays = Math.max(1, daysBetween(startDate, targetDate) + 1);
  var totalHours = ordered.reduce(function (n, s) { return n + s.hours; }, 0);
  var perDay = totalHours / totalDays;
  var days = [];
  var cur = new Date(startDate.getTime());
  var budget = perDay;
  var daySkills = [];
  ordered.forEach(function (s) {
    var left = s.hours;
    while (left > 0.01) {
      var take = Math.min(left, Math.max(0.5, budget));
      daySkills.push({ slug: s.slug, title: s.title, tier: s.tier, hours: take, full: take === left });
      left = Math.round((left - take) * 2) / 2;
      budget = Math.round((budget - take) * 2) / 2;
      if (budget <= 0.25) {
        days.push({ date: new Date(cur.getTime()), skills: daySkills });
        cur = new Date(cur.getTime() + 86400000);
        daySkills = [];
        budget = perDay;
      }
    }
  });
  if (daySkills.length) days.push({ date: new Date(cur.getTime()), skills: daySkills });
  return { days: days, totalHours: totalHours, perDay: perDay, totalDays: totalDays };
}

function viewPlan(data, seg) {
  var slug = seg[1];
  if (!slug) {
    var cards = (window.ROLES || []).map(function (r) {
      return '<a class="quiz-pick" href="#/plan/' + esc(r.slug) + '">' + esc(r.name) + " · " + hoursLabel(r.hours) + "</a>";
    }).join("");
    main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Study plan</span></div>' +
      '<h1 class="plan-title">A plan to a date</h1>' +
      '<p class="lede">Pick a role and a target date. It spreads that role&rsquo;s skills across the days you have, in tier order, using the same hours you see on the role page. Tick pages as read and it tells you when you are behind and what the rest of the days now need.</p>' +
      '<div class="quiz-picks">' + cards + "</div>";
    document.title = "Study plan — Shipped";
    return;
  }
  var role = roleBySlug(slug);
  if (!role) { location.hash = "#/plan"; return; }

  store.plans = store.plans || {};
  var saved = store.plans[slug] || {};
  var today = new Date();
  var defaultTarget = new Date(today.getTime() + 30 * 86400000);
  var targetStr = saved.target || isoDate(defaultTarget);
  var startStr = saved.start || isoDate(today);
  if (!saved.start) { store.plans[slug] = { target: targetStr, start: startStr }; save(); }

  var head = '<div class="crumbs"><a href="#/plan">Study plan</a><span class="sep">/</span><span>' + esc(role.name) + "</span></div>" +
    '<h1 class="plan-title">' + esc(role.name) + "</h1>" +
    '<p class="lede">' + role.skills.length + " skills, " + hoursLabel(role.hours) + " estimated. Set the date you want to be ready by.</p>" +
    '<div class="plan-setup"><label class="plan-label" for="plan-date">Ready by</label>' +
    '<input id="plan-date" class="plan-date" type="date" value="' + esc(targetStr) + '">' +
    '<span class="plan-hint" id="plan-hint"></span></div>';

  function render() {
    var target = parseIso(targetStr) || defaultTarget;
    if (target <= today) target = new Date(today.getTime() + 86400000);
    var plan = planFor(role, today, target);
    var readHours = role.skills.reduce(function (n, s) { return n + (isRead(s.slug) ? s.hours : 0); }, 0);
    var startDate = parseIso(startStr) || today;
    var elapsedDays = Math.max(0, daysBetween(startDate, today));
    var plannedToDate = plan.perDay * elapsedDays;
    var behind = Math.max(0, Math.round((plannedToDate - readHours) * 2) / 2);
    var remainingDays = Math.max(1, daysBetween(today, target) + 1);
    var remainingHours = Math.round((plan.totalHours - readHours) * 2) / 2;
    var newPerDay = Math.round((remainingHours / remainingDays) * 2) / 2;

    var rows = plan.days.map(function (d, i) {
      var isToday = daysBetween(today, d.date) === 0;
      var past = daysBetween(today, d.date) < 0;
      var items = d.skills.map(function (s) {
        var done = isRead(s.slug);
        return '<li class="plan-item' + (done ? " done" : "") + '"><a href="#/skill/' + s.slug + '">' + esc(s.title) + "</a>" +
          '<span class="plan-hours">' + hoursLabel(s.hours) + (s.full ? "" : " part") + "</span>" +
          (done ? '<span class="plan-tick">read</span>' : "") + "</li>";
      }).join("");
      return '<li class="plan-day' + (isToday ? " today" : "") + (past ? " past" : "") + '">' +
        '<div class="plan-day-head"><span class="plan-day-no">Day ' + (i + 1) + "</span>" +
        '<span class="plan-day-date">' + fmtDay(d.date) + "</span>" +
        '<span class="plan-day-hours">' + hoursLabel(d.skills.reduce(function (n, s) { return n + s.hours; }, 0)) + "</span></div>" +
        '<ul class="plan-items">' + items + "</ul></li>";
    }).join("");

    var status = behind > 0.5 && elapsedDays > 0
      ? '<p class="plan-status behind">Behind by ' + hoursLabel(behind) + ". To still finish by " + fmtDay(target) +
        ", the remaining " + hoursLabel(remainingHours) + " has to fit in " + remainingDays + " days: " + hoursLabel(newPerDay) + " a day."
      : '<p class="plan-status ok">On track. ' + hoursLabel(readHours) + " of " + hoursLabel(plan.totalHours) +
        " read, " + hoursLabel(remainingHours) + " to go across " + remainingDays + " days, about " + hoursLabel(newPerDay) + " a day.";

    document.getElementById("plan-body").innerHTML = status +
      '<p class="plan-meta">' + plan.days.length + " study days · " + hoursLabel(plan.perDay) + " a day · starting today</p>" +
      '<ol class="plan-days">' + rows + "</ol>";
  }

  main.innerHTML = head + '<div id="plan-body"></div>';
  var input = document.getElementById("plan-date");
  input.addEventListener("change", function () {
    targetStr = input.value;
    store.plans[slug] = { target: targetStr, start: startStr };
    save();
    render();
  });
  render();
  document.title = role.name + " study plan — Shipped";
}

/* ---------- quiz mode ---------- */
var QUIZ = null;

function quizPool(kind, slug) {
  var deep = window.DEEP || {};
  var out = [];
  if (kind === "skill") {
    var p = deep[slug];
    if (!p || !p.interview) return out;
    p.interview.forEach(function (q) {
      out.push({ slug: slug, title: p.title || slug, q: q.q, a: q.a, kind: q.kind || "fundamentals" });
    });
    return out;
  }
  var r = roleBySlug(slug);
  if (!r) return out;
  r.skills.forEach(function (s) {
    var page = deep[s.slug];
    if (!page || !page.interview) return;
    var weight = s.tier === "core" ? 3 : (s.tier === "important" ? 2 : 1);
    page.interview.forEach(function (q) {
      for (var i = 0; i < weight; i++) {
        out.push({ slug: s.slug, title: page.title || s.slug, q: q.q, a: q.a, kind: q.kind || "fundamentals" });
      }
    });
  });
  return out;
}

function pickQuestions(pool, n) {
  var copy = pool.slice();
  for (var i = copy.length - 1; i > 0; i--) {
    var j = Math.floor(Math.random() * (i + 1));
    var t = copy[i]; copy[i] = copy[j]; copy[j] = t;
  }
  var seen = {}, out = [];
  for (var k = 0; k < copy.length && out.length < n; k++) {
    var key = copy[k].slug + "|" + copy[k].q;
    if (seen[key]) continue;
    seen[key] = true;
    out.push(copy[k]);
  }
  return out;
}

function quizStart(kind, slug, label) {
  var pool = quizPool(kind, slug);
  if (!pool.length) return false;
  QUIZ = { kind: kind, slug: slug, label: label, items: pickQuestions(pool, 10), i: 0, missed: [], done: [], started: Date.now(), timer: null };
  return true;
}

function quizTimerText() {
  if (!QUIZ) return "";
  var secs = Math.round((Date.now() - QUIZ.started) / 1000);
  var m = Math.floor(secs / 60), s = secs % 60;
  return m + ":" + (s < 10 ? "0" : "") + s;
}

function viewQuiz(data, seg) {
  var kind = seg[1], slug = seg[2];

  if (!kind) {
    var roles = (window.ROLES || []).map(function (r) {
      return '<a class="quiz-pick" href="#/quiz/role/' + esc(r.slug) + '">' + esc(r.name) + "</a>";
    }).join("");
    main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Quiz</span></div>' +
      '<h1 class="plan-title">Ten questions, timed</h1>' +
      '<p class="lede">Pick a role and it pulls ten questions from the skills that role needs, weighted to its core. Or open any skill page and use the Quiz button there for that skill alone. You score yourself on the answer, and the weak spots come back at the end with links.</p>' +
      '<h2 class="section">By role</h2><div class="quiz-picks">' + roles + "</div>";
    document.title = "Quiz — Shipped";
    return;
  }

  var label = kind === "role" ? ((roleBySlug(slug) || {}).name || slug) : pageTitleOf(slug);
  if (!QUIZ || QUIZ.kind !== kind || QUIZ.slug !== slug) {
    if (!quizStart(kind, slug, label)) {
      main.innerHTML = '<h1 class="plan-title">No questions for that yet</h1><p class="lede">That page carries no interview questions.</p>';
      return;
    }
  }
  quizRender();
}

function quizRender() {
  if (!QUIZ) return;
  if (QUIZ.timer) { clearInterval(QUIZ.timer); QUIZ.timer = null; }

  if (QUIZ.i >= QUIZ.items.length) return quizResults();

  var item = QUIZ.items[QUIZ.i];
  main.innerHTML = '<div class="crumbs"><a href="#/quiz">Quiz</a><span class="sep">/</span><span>' + esc(QUIZ.label) + "</span></div>" +
    '<header class="quiz-head"><p class="eyebrow">' + esc(QUIZ.label) + "</p>" +
    '<div class="quiz-bar"><span class="quiz-progress">Question ' + (QUIZ.i + 1) + " of " + QUIZ.items.length + "</span>" +
    '<span class="quiz-clock" id="quiz-clock">0:00</span></div></header>' +
    '<section class="quiz-card"><p class="quiz-kind">' + esc(item.kind) + " · " + esc(item.title) + "</p>" +
    '<h2 class="quiz-q">' + esc(item.q) + "</h2>" +
    '<div class="quiz-answer" id="quiz-answer" hidden><p class="label">A good answer</p><p>' + esc(item.a) + "</p></div>" +
    '<div class="quiz-actions" id="quiz-actions">' +
    '<button type="button" class="btn" data-quiz="reveal">Show the answer</button>' +
    '<span class="quiz-hint">Say your answer out loud first. That is the part that transfers.</span>' +
    "</div></section>";

  document.title = "Question " + (QUIZ.i + 1) + " of " + QUIZ.items.length + " — " + QUIZ.label + " quiz — Shipped";
  var clock = document.getElementById("quiz-clock");
  QUIZ.timer = setInterval(function () {
    if (clock) clock.textContent = quizTimerText();
  }, 1000);

  document.getElementById("quiz-actions").addEventListener("click", function (e) {
    var b = e.target.closest("[data-quiz]");
    if (!b) return;
    var act = b.getAttribute("data-quiz");
    if (act === "reveal") {
      document.getElementById("quiz-answer").hidden = false;
      document.getElementById("quiz-actions").innerHTML =
        '<button type="button" class="btn" data-quiz="got">I got it</button>' +
        '<button type="button" class="btn ghost" data-quiz="missed">I missed it</button>';
      return;
    }
    if (act === "got" || act === "missed") {
      QUIZ.done.push({ slug: QUIZ.items[QUIZ.i].slug, ok: act === "got", q: QUIZ.items[QUIZ.i].q, a: QUIZ.items[QUIZ.i].a });
      if (act === "missed") QUIZ.missed.push(QUIZ.items[QUIZ.i]);
      QUIZ.i++;
      quizRender();
    }
  });
}

function quizResults() {
  clearInterval(QUIZ.timer);
  var total = QUIZ.items.length;
  var score = total - QUIZ.missed.length;
  var secs = Math.round((Date.now() - QUIZ.started) / 1000);
  var mm = Math.floor(secs / 60), ss = secs % 60;
  var bySkill = {};
  QUIZ.missed.forEach(function (m) { (bySkill[m.slug] = bySkill[m.slug] || []).push(m); });
  var weak = Object.keys(bySkill).map(function (slug) {
    var items = bySkill[slug];
    return '<li class="weak"><p class="weak-skill"><a href="#/skill/' + slug + '|interview">' + esc(items[0].title) + "</a>" +
      '<span class="weak-count">' + items.length + " missed</span></p>" +
      "<ul>" + items.map(function (m) { return "<li>" + esc(m.q) + "</li>"; }).join("") + "</ul></li>";
  }).join("");
  var verdict = score >= 9 ? "Solid. This is an interview-ready surface."
    : score >= 7 ? "Close. The misses below are the ones to read tonight."
    : score >= 4 ? "Half there. Read the pages under the misses, then run it again."
    : "Start with the pages under the misses, then come back. Nothing here is a trick.";
  main.innerHTML = '<div class="crumbs"><a href="#/quiz">Quiz</a><span class="sep">/</span><span>' + esc(QUIZ.label) + "</span></div>" +
    '<h1 class="plan-title">' + score + " of " + total + "</h1>" +
    '<p class="lede">' + esc(verdict) + " Time: " + mm + ":" + (ss < 10 ? "0" : "") + ss + ".</p>" +
    (weak ? '<h2 class="section">Where it went wrong</h2><ul class="weak-list">' + weak + "</ul>"
          : '<p class="lede">No misses. Try a role path quiz, which mixes the skills.</p>') +
    '<div class="quiz-again"><button type="button" class="btn" data-again="1">Ten more</button>' +
    '<a class="btn ghost" href="#/quiz">Another quiz</a></div>';

  document.querySelector("[data-again]").addEventListener("click", function () {
    quizStart(QUIZ.kind, QUIZ.slug, QUIZ.label);
    quizRender();
  });
  document.title = "Quiz result — Shipped";
}

/* ---------- role paths ---------- */
var TIERS = [["core", "Core"], ["important", "Important"], ["good", "Good to know"]];

function roleBySlug(slug) {
  var list = window.ROLES || [];
  for (var i = 0; i < list.length; i++) if (list[i].slug === slug) return list[i];
  return null;
}

function hoursLabel(h) {
  var n = Math.round(h * 2) / 2;
  return (n % 1 === 0 ? n.toFixed(0) : n.toFixed(1)) + "h";
}

function viewRoles() {
  var roles = window.ROLES || [];
  var cards = roles.map(function (r) {
    return '<a class="role-card" href="#/roles/' + esc(r.slug) + '">' +
      '<span class="role-name">' + esc(r.name) + "</span>" +
      '<span class="role-blurb">' + esc(r.blurb) + "</span>" +
      '<span class="role-meta"><span><b>' + r.core + "</b> core</span>" +
      "<span><b>" + r.skills.length + "</b> skills</span>" +
      "<span><b>" + hoursLabel(r.hours) + "</b> to cover</span></span></a>";
  }).join("");
  main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Role paths</span></div>' +
    '<h1 class="plan-title">Pick the job, get the path</h1>' +
    '<p class="lede">Each role is built from the same 190 skills, but not the same depth: the core skills you cannot skip, the ones a good candidate also has, and the ones that come up in the interview. Every concept links to the place on its page.</p>' +
    '<div class="role-grid">' + cards + "</div>" +
    '<p class="small">Hours are reading plus practice, estimated from each page&rsquo;s own length.</p>';
  document.title = "Role paths — Shipped";
  (function () { var tm = document.querySelector(".topbar-meta"); if (tm) tm.textContent = roles.length + " roles"; })();
}

function viewRole(data, slug) {
  var r = roleBySlug(slug);
  if (!r) return viewRoles();
  var byTier = {};
  r.skills.forEach(function (s) { (byTier[s.tier] = byTier[s.tier] || []).push(s); });

  var sections = TIERS.filter(function (t) { return byTier[t[0]] && byTier[t[0]].length; }).map(function (t) {
    var list = byTier[t[0]];
    var hours = list.reduce(function (n, s) { return n + s.hours; }, 0);
    var rows = list.map(function (s) {
      var cons = (s.concepts || []).map(function (c) {
        return '<a class="rc-link" href="#/skill/' + s.slug + "|" + c.id + '">' + esc(c.name) + "</a>";
      }).join("");
      return '<li class="rc"><div class="rc-head"><a class="rc-skill" href="#/skill/' + s.slug + '">' + esc(s.title) + "</a>" +
        '<span class="rc-hours">' + hoursLabel(s.hours) + "</span></div>" +
        (cons ? '<div class="rc-concepts">' + cons + "</div>" : "") + "</li>";
    }).join("");
    return '<section class="tier tier-' + t[0] + '"><header class="tier-head">' +
      '<h2 class="tier-name">' + esc(t[1]) + '</h2><span class="tier-meta">' + list.length +
      (list.length === 1 ? " skill · " : " skills · ") + hoursLabel(hours) + "</span></header>" +
      '<ul class="rc-list">' + rows + "</ul></section>";
  }).join("");

  var readOfRole = r.skills.filter(function (s) { return isRead(s.slug); }).length;
  main.innerHTML = '<div class="crumbs"><a href="#/roles">Role paths</a><span class="sep">/</span><span>' + esc(r.name) + "</span></div>" +
    '<header class="role-head"><p class="eyebrow">Role path</p>' +
    '<h1 class="plan-title">' + esc(r.name) + "</h1>" +
    '<p class="lede">' + esc(r.blurb) + "</p>" +
    '<p class="role-stats"><span><b>' + r.skills.length + "</b> skills</span><span><b>" + r.core + "</b> core</span>" +
    "<span><b>" + hoursLabel(r.hours) + "</b> estimated</span><span><b>" + readOfRole + "</b> pages read</span></p></header>" +
    '<div class="role-actions"><a class="btn" href="#/quiz/role/' + esc(r.slug) + '">Quiz me on this role</a>' +
    '<a class="btn" href="#/plan/' + esc(r.slug) + '">Build a study plan</a>' +
    '<a class="btn ghost" href="#/roles">All roles</a>' +
    '<a class="btn ghost" href="#/contents">Every skill</a></div>' +
    sections;
  document.title = r.name + " — role path — Shipped";
  (function () { var tm = document.querySelector(".topbar-meta"); if (tm) tm.textContent = r.skills.length + " skills"; })();
}

/* ---------- interview bank: every tagged question on the site ---------- */
var IB_KIND_LABEL = { fundamentals: "fundamentals", practical: "practical", debugging: "debugging", "system design": "system design" };

function interviewBankData() {
  var out = [];
  var kinds = {};
  var deep = window.DEEP || {};
  Object.keys(deep).forEach(function (slug) {
    var p = deep[slug];
    if (!p || !p.interview || !p.interview.length) return;
    out.push({ slug: slug, title: p.title || slug, qs: p.interview });
    p.interview.forEach(function (q) {
      var k = q.kind || "fundamentals";
      kinds[k] = (kinds[k] || 0) + 1;
    });
  });
  out.sort(function (a, b) { return a.title.localeCompare(b.title); });
  return { skills: out, kinds: kinds };
}

function viewInterview() {
  var data = interviewBankData();
  var total = data.skills.reduce(function (n, s) { return n + s.qs.length; }, 0);
  var state = { kind: "all", q: "" };

  var chipHtml = '<button type="button" class="chip on" data-k="all">All ' + total + "</button>" +
    Object.keys(data.kinds).sort().map(function (k) {
      return '<button type="button" class="chip" data-k="' + esc(k) + '">' + esc(IB_KIND_LABEL[k] || k) + " " + data.kinds[k] + "</button>";
    }).join("");

  var body = data.skills.map(function (s) {
    var items = s.qs.map(function (q, i) {
      var kind = q.kind || "fundamentals";
      return '<li class="ib-q" data-kind="' + esc(kind) + '">' +
        '<button class="ib-toggle" type="button">' +
          '<span class="ib-text">' + esc(q.q) + "</span>" +
          '<span class="ib-kind">' + esc(IB_KIND_LABEL[kind] || kind) + "</span>" +
        "</button>" +
        '<div class="ib-a" hidden><p>' + esc(q.a) + "</p>" +
        '<a class="ib-link" href="#/skill/' + s.slug + '|interview">Open on the page &rsaquo;</a></div></li>';
    }).join("");
    return '<section class="ib-skill" data-title="' + esc(s.title.toLowerCase()) + '">' +
      '<h2 class="ib-skill-title"><a href="#/skill/' + s.slug + '">' + esc(s.title) + "</a>" +
      '<span class="ib-count">' + s.qs.length + "</span></h2>" +
      '<ul class="ib-list">' + items + "</ul></section>";
  }).join("");

  main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Interview bank</span></div>' +
    '<h1 class="plan-title">Every interview question on the site</h1>' +
    '<p class="lede">' + total.toLocaleString() + " questions from across the site, each tagged by the kind of answer it wants. Nothing here is a trick question: the answer on each one is the answer a working engineer would give.</p>" +
    '<p class="track-link"><a href="#/quiz">Or take ten of them as a timed quiz &rsaquo;</a></p>' +
    '<div class="finder"><input id="ib-q" class="finder-q" type="search" placeholder="Search the questions" aria-label="Search interview questions" autocomplete="off">' +
    '<div class="finder-chips ib-chips">' + chipHtml + '<span id="ib-shown" class="finder-count"></span></div></div>' +
    '<div id="ib-body">' + body + "</div>";

  function apply() {
    var term = state.q.trim().toLowerCase();
    var shown = 0;
    [].forEach.call(document.querySelectorAll(".ib-skill"), function (sec) {
      var visible = 0;
      [].forEach.call(sec.querySelectorAll(".ib-q"), function (li) {
        var kind = li.getAttribute("data-kind");
        var text = li.querySelector(".ib-text").textContent.toLowerCase();
        var hit = (state.kind === "all" || kind === state.kind) && (!term || text.indexOf(term) > -1);
        li.hidden = !hit;
        if (hit) visible++;
      });
      sec.hidden = visible === 0;
      shown += visible;
    });
    document.getElementById("ib-shown").textContent = shown.toLocaleString() + " of " + total.toLocaleString() + " questions";
  }

  var q = document.getElementById("ib-q");
  q.addEventListener("input", function () { state.q = q.value; apply(); });
  [].forEach.call(document.querySelectorAll(".chip[data-k]"), function (b) {
    b.addEventListener("click", function () {
      state.kind = b.getAttribute("data-k");
      [].forEach.call(document.querySelectorAll(".chip[data-k]"), function (x) { x.classList.toggle("on", x === b); });
      apply();
    });
  });
  main.addEventListener("click", function (e) {
    var t = e.target.closest ? e.target.closest(".ib-toggle") : null;
    if (!t) return;
    var ans = t.parentNode.querySelector(".ib-a");
    if (!ans) return;
    ans.hidden = !ans.hidden;
    t.classList.toggle("open", !ans.hidden);
  });
  apply();
  document.title = "Interview bank — Shipped";
  (function () { var tm = document.querySelector(".topbar-meta"); if (tm) tm.textContent = total.toLocaleString() + " questions"; })();
}

/* ---------- tracks: the sheet's columns, grouped into nine areas ---------- */
var TRACKS = [
  { name: "Foundations", note: "The languages and libraries everything else is written in.",
    cols: ["Programming Languages", "Python Libraries"] },
  { name: "Frontend", note: "What the user touches, and the tools that build it.",
    cols: ["Frontend Technologies"] },
  { name: "Backend", note: "Servers, APIs, databases, auth and messaging.",
    cols: ["Backend Frameworks & Runtime", "API Development", "SQL Databases", "NoSQL Databases",
           "ORM & Database Tools", "Streaming & Messaging", "Authentication & Security"] },
  { name: "Data", note: "Moving and predicting on the data a product collects.",
    cols: ["Data Engineering", "Forecasting & Predictive Models"] },
  { name: "Cloud and DevOps", note: "Where it runs, how it ships, and how you know it is up.",
    cols: ["Cloud Platforms", "DevOps", "Monitoring & Observability", "Networking & Infrastructure"] },
  { name: "AI and agents", note: "Models, retrieval, fine-tuning and the systems built on them.",
    cols: ["AI & Machine Learning", "LLM Engineering", "Machine Learning & Deep Learning",
           "Agentic AI & Google Cloud", "AI Automation"] },
  { name: "Testing and quality", note: "How you know it works before someone else finds out.",
    cols: ["Testing & Quality"] },
  { name: "Commerce and content", note: "Stores, catalogues, search and the analytics around them.",
    cols: ["E-Commerce Development", "SEO & Analytics", "Product Analytics & Marketing", "Search Technologies"] },
  { name: "Architecture and the job", note: "Design at scale, the enterprise world, and how teams actually work.",
    cols: ["System Design", "Architecture Patterns", "Enterprise Platforms", "BPM & Workflow Tools",
           "Project Management", "Real-Time Systems"] }
];

function trackOfCategory(name) {
  for (var i = 0; i < TRACKS.length; i++) if (TRACKS[i].cols.indexOf(name) > -1) return i;
  return -1;
}

function viewTracks(data) {
  var byTrack = TRACKS.map(function () { return []; });
  var loose = [];
  var seenSlug = {};
  data.categories.forEach(function (c) {
    var ti = trackOfCategory(c.name);
    c.entries.forEach(function (e) {
      if (seenSlug[e.slug]) return;
      seenSlug[e.slug] = true;
      var row = { name: e.name, slug: e.slug, cat: c.name, hasPage: !!e.hasPage, deep: !!(window.DEEP && window.DEEP[e.slug]) };
      if (ti < 0) loose.push(row); else byTrack[ti].push(row);
    });
  });
  var total = byTrack.reduce(function (n, list) { return n + list.length; }, 0) + loose.length;

  function entryEl(r) {
    var done = isRead(r.slug);
    return '<li><a class="tk-entry' + (done ? " done" : "") + '" href="#/skill/' + r.slug + '">' +
      '<span class="te-name">' + esc(r.name) + "</span>" +
      '<span class="te-cat">' + esc(r.cat) + "</span>" +
      (done ? '<span class="te-done" aria-label="read">read</span>' : "") + "</a></li>";
  }

  var html = TRACKS.map(function (t, i) {
    var list = byTrack[i];
    var cols = t.cols.map(function (c) { return '<span class="tk-col">' + esc(c) + "</span>"; }).join("");
    return '<section class="tk-sec" id="t-' + slugify(t.name) + '" data-track="' + esc(t.name.toLowerCase()) + '">' +
      '<header class="tk-head"><div class="tk-top"><h2 class="tk-name">' + esc(t.name) + "</h2>" +
      '<span class="tk-count"><b>' + list.length + "</b> skills</span></div>" +
      '<p class="tk-note">' + esc(t.note) + "</p>" +
      '<div class="tk-cols">' + cols + "</div></header>" +
      '<ul class="tk-list">' + list.map(entryEl).join("") + "</ul></section>";
  }).join("");

  if (loose.length) {
    html += '<section class="tk-sec" id="t-other"><header class="tk-head"><div class="tk-top">' +
      '<h2 class="tk-name">Other columns</h2><span class="tk-count"><b>' + loose.length + "</b> skills</span></div>" +
      '<p class="tk-note">Sheet columns that no track claims yet.</p></header>' +
      '<ul class="tk-list">' + loose.map(entryEl).join("") + "</ul></section>";
  }

  main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Tracks</span></div>' +
    '<h1 class="plan-title">The 190, grouped into tracks</h1>' +
    '<p class="lede">Nine areas, built from the sheet&rsquo;s own columns so nothing is invented. Every column the sheet has sits under exactly one track, and each track shows the columns it holds.</p>' +
    '<p class="track-total"><b>' + total + "</b> distinct skills across <b>" + TRACKS.length + "</b> tracks</p>" +
    '<div class="finder"><input id="track-q" class="finder-q" type="search" placeholder="Filter by skill, column or track" aria-label="Filter the tracks" autocomplete="off">' +
    '<div class="finder-chips"><span id="track-shown" class="finder-count"></span></div></div>' +
    '<div id="track-body">' + html + "</div>";

  var q = document.getElementById("track-q");
  function apply() {
    var term = q.value.trim().toLowerCase();
    var shown = 0;
    [].forEach.call(document.querySelectorAll(".tk-sec"), function (sec) {
      var tname = sec.getAttribute("data-track") || "";
      var visible = 0;
      [].forEach.call(sec.querySelectorAll(".tk-entry"), function (a) {
        var hay = a.textContent.toLowerCase() + " " + tname;
        var hit = !term || hay.indexOf(term) > -1;
        a.parentNode.hidden = !hit;
        if (hit) visible++;
      });
      sec.hidden = visible === 0;
      shown += visible;
    });
    document.getElementById("track-shown").textContent = shown + " of " + total + " skills";
  }
  q.addEventListener("input", apply);
  apply();
  document.title = "Tracks — Shipped";
  (function () { var tm = document.querySelector(".topbar-meta"); if (tm) tm.textContent = TRACKS.length + " tracks"; })();
}

/* ---------- site-wide search ---------- */
var ROOT = (function () {
  var sc = document.querySelector('script[src*="app.js"]');
  var src = sc ? sc.getAttribute("src") : "app.js";
  return src.replace(/app\.js.*$/, "");
})();
var ASSET_V = (function () {
  var sc = document.querySelector('script[src*="data/deep.js"]');
  var m = sc && sc.getAttribute("src").match(/[?&]v=([^&]+)/);
  return m ? m[1] : "";
})();
var SEARCH = { rows: null, loading: false, waiting: [], box: null, panel: null, last: "" };

function ensureSearchIndex(cb) {
  if (SEARCH.rows) { if (cb) cb(); return; }
  if (SEARCH.loading) { if (cb) SEARCH.waiting.push(cb); return; }
  SEARCH.loading = true;
  if (cb) SEARCH.waiting.push(cb);
  var sc = document.createElement("script");
  sc.src = ROOT + "data/search.js" + (ASSET_V ? "?v=" + ASSET_V : "");
  sc.onload = function () {
    SEARCH.rows = window.SEARCH_INDEX || [];
    SEARCH.loading = false;
    var w = SEARCH.waiting; SEARCH.waiting = [];
    w.forEach(function (f) { try { f(); } catch (e) {} });
  };
  sc.onerror = function () { SEARCH.loading = false; SEARCH.rows = []; };
  document.head.appendChild(sc);
}

function searchRows(q) {
  q = String(q || "").trim().toLowerCase();
  if (q.length < 2 || !SEARCH.rows) return [];
  var out = [];
  for (var i = 0; i < SEARCH.rows.length; i++) {
    var r = SEARCH.rows[i];
    var ix = r.x.indexOf(q);
    if (ix < 0) continue;
    var h = r.h.toLowerCase();
    var score = 1;
    if (h === q) score = 6;
    else if (h.indexOf(q) === 0) score = 5;
    else if (h.indexOf(q) > -1) score = 4;
    else if (r.t.toLowerCase().indexOf(q) > -1) score = 3;
    if (r.a === "what") score += 0.5;
    out.push({ r: r, score: score, ix: ix });
  }
  out.sort(function (a, b) { return b.score - a.score || a.r.t.localeCompare(b.r.t); });
  return out;
}

function snippet(r, ix, q) {
  var start = Math.max(0, ix - 45);
  var text = r.x.slice(start, start + 150).replace(/\s+/g, " ");
  return (start > 0 ? "…" : "") + text + "…";
}

function resultHref(r) {
  return "#/skill/" + r.s + "|" + r.a;
}

function mountSearch() {
  var bar = document.querySelector(".topbar");
  if (!bar || document.getElementById("site-search")) return;
  var wrap = document.createElement("div");
  wrap.className = "topbar-search";
  var input = document.createElement("input");
  input.id = "site-search";
  input.type = "search";
  input.placeholder = "Search skills and concepts";
  input.setAttribute("aria-label", "Search every skill and concept");
  input.setAttribute("autocomplete", "off");
  input.setAttribute("spellcheck", "false");
  var panel = document.createElement("div");
  panel.className = "search-panel";
  panel.id = "search-panel";
  panel.hidden = true;
  wrap.appendChild(input);
  wrap.appendChild(panel);
  var meta = bar.querySelector(".topbar-meta");
  if (meta) bar.insertBefore(wrap, meta); else bar.appendChild(wrap);
  SEARCH.box = input;
  SEARCH.panel = panel;

  var timer = null;
  function paint() {
    var q = input.value;
    if (q.trim().length < 2) { panel.hidden = true; panel.innerHTML = ""; return; }
    if (!SEARCH.rows) {
      panel.hidden = false;
      panel.innerHTML = '<p class="search-note">Indexing the 190 pages…</p>';
      ensureSearchIndex(paint);
      return;
    }
    var rows = searchRows(q).slice(0, 10);
    if (!rows.length) {
      panel.hidden = false;
      panel.innerHTML = '<p class="search-note">Nothing for “' + esc(q) + '”. Try a shorter word.</p>';
      return;
    }
    var seen = {};
    var html = rows.map(function (x) {
      var r = x.r;
      var first = !seen[r.s];
      seen[r.s] = true;
      return '<a class="search-hit' + (first ? " first" : "") + '" href="' + esc(resultHref(r)) + '" data-jump="' + esc(r.a) + '">' +
        '<span class="hit-page">' + esc(r.t) + "</span>" +
        '<span class="hit-where">' + esc(r.h) + "</span>" +
        '<span class="hit-snip">' + esc(snippet(r, x.ix, q)) + "</span></a>";
    }).join("");
    panel.hidden = false;
    panel.innerHTML = html + '<a class="search-all" href="#/search/' + encodeURIComponent(q.trim()) + '">See every match for “' + esc(q.trim()) + '”</a>';
  }
  SEARCH.paint = paint;
  input.addEventListener("focus", function () { ensureSearchIndex(paint); if (input.value.trim().length > 1) paint(); });
  input.addEventListener("input", function () {
    clearTimeout(timer);
    timer = setTimeout(paint, 110);
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Escape") { panel.hidden = true; input.blur(); }
    if (e.key === "Enter" && input.value.trim().length > 1) {
      panel.hidden = true;
      location.hash = "#/search/" + encodeURIComponent(input.value.trim());
    }
  });
  document.addEventListener("click", function (e) {
    if (!wrap.contains(e.target)) panel.hidden = true;
  });
}

function viewSearch(data, q) {
  var term = String(q || "");
  var ready = !!SEARCH.rows;
  if (!ready) ensureSearchIndex(function () { if (document.getElementById("search-page-q")) viewSearch(data, term); });
  var rows = ready ? searchRows(term) : [];
  var pages = [];
  var byPage = {};
  rows.forEach(function (x) {
    if (!byPage[x.r.s]) { byPage[x.r.s] = []; pages.push(x.r.s); }
    byPage[x.r.s].push(x);
  });
  var body = "";
  if (!ready) {
    body = '<p class="lede">Indexing the 190 pages. This runs once, in the browser, and the box is live as soon as it finishes.</p>';
  } else if (term.trim().length < 2) {
    body = '<p class="lede">Type at least two letters. It searches every skill name, every concept heading, the worked examples, the mistakes, the company sections and the interview questions.</p>';
  } else if (!rows.length) {
    body = '<p class="lede">Nothing matches “' + esc(term) + '”. Try a shorter word, or a single term like cache, shard, token.</p>';
  } else {
    body = pages.map(function (slug) {
      var items = byPage[slug];
      var title = items[0].r.t;
      return '<section class="search-group"><h2 class="search-group-title"><a href="#/skill/' + slug + '">' + esc(title) + "</a>" +
        '<span class="search-group-count">' + items.length + (items.length === 1 ? " match" : " matches") + "</span></h2>" +
        '<ul class="search-list">' + items.slice(0, 8).map(function (x) {
          return '<li><a class="search-hit" href="' + esc(resultHref(x.r)) + '" data-jump="' + esc(x.r.a) + '">' +
            '<span class="hit-where">' + esc(x.r.h) + "</span>" +
            '<span class="hit-snip">' + esc(snippet(x.r, x.ix, term)) + "</span></a></li>";
        }).join("") + "</ul></section>";
    }).join("");
  }
  var head = '<p class="search-count">' + (!ready || term.trim().length < 2 ? "" : rows.length + " matches in " + pages.length + (pages.length === 1 ? " skill" : " skills")) + "</p>";
  main.innerHTML = '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Search</span></div>' +
    '<h1 class="plan-title">Search all 190 skills</h1>' +
    '<div class="finder search-page-finder"><input id="search-page-q" class="finder-q" type="search" value="' + esc(term) + '" placeholder="Search skills and concepts" aria-label="Search every skill and concept" autocomplete="off"></div>' +
    head + body;
  document.title = (term ? "Search: " + term : "Search") + " — Shipped";
  var box = document.getElementById("search-page-q");
  if (box) {
    box.addEventListener("input", function () {
      clearTimeout(box._t);
      box._t = setTimeout(function () {
        var v = box.value.trim();
        history.replaceState(null, "", location.pathname + location.search + (v ? "#/search/" + encodeURIComponent(v) : "#/search"));
        viewSearch(data, v);
        var again = document.getElementById("search-page-q");
        if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
      }, 320);
    });
    if (!term) box.focus();
  }
  (function () { var tm = document.querySelector(".topbar-meta"); if (tm) tm.textContent = "search"; })();
}

/* ---------- router ---------- */
function route() {
  // an in-page anchor such as #company must scroll, not re-route to the home page
  if (location.hash && location.hash.charAt(1) !== "/" && document.body.dataset.skill) {
    var anchorId = location.hash.slice(1);
    try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { location.hash = ""; }
    route();                                   // render the page again, now with a clean URL
    var target = document.getElementById(anchorId);
    if (target) target.scrollIntoView();       // on a click the DOM is already there
    return;
  }
  main.classList.remove("deep-shell");
  var seg = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  function paint(data) {
    if (document.body.dataset.skill && !seg.length) {
      var ownSlug = document.body.dataset.skill;
      if (window.DEEP && window.DEEP[ownSlug]) return viewDeep(ownSlug);
      if (reloadDeep(ownSlug, route)) return viewSkill(data, ownSlug);
      return viewSkill(data, ownSlug);
    }
    if (!seg.length) return viewHome(data);
    if (seg[0] === "contents") return viewContents(data);
    if (seg[0] === "stage") return viewStage(data, seg[1]);
    if (seg[0] === "skill" && seg[1]) {
      var target = seg[1].split("|");
      seg[1] = target[0];
      if (target[1]) window.__pendingJump = target[1];
      if (window.DEEP && window.DEEP[seg[1]]) return viewDeep(seg[1]);
      if (reloadDeep(seg[1], route)) return viewSkill(data, seg[1]);
      return viewSkill(data, seg[1]);
    }
    if (seg[0] === "portfolio") return viewPortfolio(data);
    if (seg[0] === "search") return viewSearch(data, decodeURIComponent(seg[1] || ""));
    if (seg[0] === "tracks") return viewTracks(data);
    if (seg[0] === "interview") return viewInterview();
    if (seg[0] === "roles") return seg[1] ? viewRole(data, seg[1]) : viewRoles();
    if (seg[0] === "quiz") return viewQuiz(data, seg);
    if (seg[0] === "plan") return viewPlan(data, seg);
    return viewHome(data);
  }
  getData().then(paint).catch(function () {
    // a slow or failed sheet fetch must never leave the page blank
    var b = window.SKILLS_DATA || { categories: [], stages: [] };
    var d = { categories: b.categories, stages: b.stages, source: "built in" };
    try { d.counts = counts(d.categories); paint(d); }
    catch (e) { main.innerHTML = '<p class="empty">This page did not load. Reload to try again.</p>'; }
  });
  window.scrollTo(0, 0);
}

document.addEventListener("click", function (e) {
  // a contents entry is a plain #section link: scroll to it here, before the hash
  // changes, so the router never sees it and the page can never re-render as home
  var jump = e.target.closest ? e.target.closest('a[href^="#"]') : null;
  if (jump) {
    var href = jump.getAttribute("href") || "";
    if (href.length > 1 && href.charAt(1) !== "/") {
      var el = document.getElementById(href.slice(1));
      if (el) {
        e.preventDefault();
        el.scrollIntoView();
        return;
      }
    }
  }
  var ionly = e.target.closest ? e.target.closest("[data-ionly]") : null;
  if (ionly) {
    document.body.classList.toggle("ionly");
    if (document.body.classList.contains("ionly")) {
      var iv = document.getElementById("interview");
      if (iv) iv.scrollIntoView();
    } else {
      window.scrollTo(0, 0);
    }
    return;
  }
  var play = e.target.closest ? e.target.closest("[data-embed]") : null;
  if (play) {
    var vid = play.getAttribute("data-embed");
    var frame = document.createElement("iframe");
    frame.src = "https://www.youtube-nocookie.com/embed/" + vid + "?autoplay=1&rel=0&modestbranding=1";
    frame.title = "YouTube video player";
    frame.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    frame.setAttribute("allowfullscreen", "");
    frame.className = "video-frame";
    play.parentNode.replaceChild(frame, play);
    return;
  }
  var copy = e.target.closest ? e.target.closest("[data-copy]") : null;
  if (copy) {
    var pre = copy.parentNode.querySelector("code");
    var text = pre ? pre.textContent : "";
    var done = function () { copy.textContent = "Copied"; setTimeout(function () { copy.textContent = "Copy"; }, 1400); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () { selectCode(pre); done(); });
    } else { selectCode(pre); done(); }
    return;
  }

  var readBtn = e.target.closest ? e.target.closest("[data-read]") : null;
  if (readBtn) {
    var rslug = readBtn.getAttribute("data-read");
    store.read = store.read || {};
    if (store.read[rslug]) delete store.read[rslug]; else store.read[rslug] = Date.now();
    save();
    readBtn.textContent = isRead(rslug) ? "Read — undo" : "Mark as read";
    var rc = document.querySelector(".read-count");
    if (rc) rc.textContent = readCount() + " of " + totalPages() + " pages read";
    return;
  }

  var btn = e.target.closest ? e.target.closest("#ship-skill") : null;
  if (btn) {
    var slug = btn.getAttribute("data-slug");
    if (store.shipped[slug]) delete store.shipped[slug]; else store.shipped[slug] = true;
    save();
    getData().then(function (d) { viewSkill(d, slug); });
  }
});

function selectCode(node) {
  if (!node || !window.getSelection) return;
  var range = document.createRange();
  range.selectNodeContents(node);
  var sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}

document.addEventListener("input", function (e) {
  if (e.target && e.target.id === "student-name") {
    store.name = e.target.textContent.trim().slice(0, 60);
    save();
  }
});

load();
window.addEventListener("hashchange", route);
route();
mountSearch();
