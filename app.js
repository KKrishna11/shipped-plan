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
var store = { shipped: {} };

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
  return { entries: entries, distinct: Object.keys(seen).length, pages: pages };
}

function readCSV(url, bundled) {
  // a cache buster keeps a cell he just edited from being served from Google's cache
  var bust = url.indexOf("docs.google.com") > -1 ? (url + "&_=" + Date.now()) : url;
  return fetch(bust, { cache: "no-store" })
    .then(function (r) { if (!r.ok) throw new Error("http " + r.status); return r.text(); })
    .then(function (txt) {
      if (!txt || txt.indexOf(",") === -1) throw new Error("not csv");
      var cats = fromSheet(parseCSV(txt), bundled);
      if (!cats || !cats.length) throw new Error("empty");
      return cats;
    });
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
    (c.pages < c.distinct ? ' · <span class="gap">' + (c.distinct - c.pages) + ' still to write</span>' : '') + "</p>";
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
      '<div class="hero-actions"><a class="btn" href="#/contents">See every skill</a>' +
        '<a class="btn ghost" href="#/portfolio">Your portfolio</a></div>' +
    "</section>" +
    '<h2 class="section">The path</h2>' +
    '<ol class="stages">' + stages + "</ol>" +
    '<p class="small">The sheet decides what is covered. This order, and the writing on each page, is the site&rsquo;s own.</p>';
  document.title = "Shipped — every skill on the sheet, in the order that gets you hired";
  document.getElementById("topbar-meta").textContent = data.counts.distinct + " skills";
}

function viewContents(data) {
  var sections = data.categories.map(function (c) {
    var items = c.entries.map(function (e) {
      var cls = e.hasPage ? "entry" : "entry missing";
      var href = e.hasPage ? '#/skill/' + e.slug : null;
      var label = esc(e.name);
      var inner = href ? '<a class="' + cls + '" href="' + href + '">' + label + "</a>"
                       : '<span class="' + cls + '">' + label + '<span class="entry-note">no page yet</span></span>';
      return "<li>" + inner + "</li>";
    }).join("");
    return '<section class="cat">' +
      '<div class="cat-head"><h3 class="cat-name">' + esc(c.name) + "</h3>" +
      '<span class="cat-count">' + c.entries.length + "</span></div>" +
      '<ul class="entries">' + items + "</ul></section>";
  }).join("");

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/">The path</a><span class="sep">/</span><span>Every skill</span></div>' +
    '<h1 class="plan-title">The sheet, column by column</h1>' +
    '<p class="lede">Same order as your sheet, so you can open them side by side and check every column lines up.</p>' +
    coverageLine(data.counts) +
    '<div class="cats">' + sections + "</div>";
  document.title = "Every skill on the sheet — Shipped";
  document.getElementById("topbar-meta").textContent = data.counts.entries + " entries";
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
  document.getElementById("topbar-meta").textContent = "Stage " + st.n;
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
  document.getElementById("topbar-meta").textContent = found.category;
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
  document.getElementById("topbar-meta").textContent = items.length + " shipped";
}

/* ---------- router ---------- */
function route() {
  var seg = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  getData().then(function (data) {
    if (document.body.dataset.skill) return viewSkill(data, document.body.dataset.skill);
    if (!seg.length) return viewHome(data);
    if (seg[0] === "contents") return viewContents(data);
    if (seg[0] === "stage") return viewStage(data, seg[1]);
    if (seg[0] === "skill" && seg[1]) return viewSkill(data, seg[1]);
    if (seg[0] === "portfolio") return viewPortfolio(data);
    return viewHome(data);
  });
  window.scrollTo(0, 0);
}

document.addEventListener("click", function (e) {
  var btn = e.target.closest ? e.target.closest("#ship-skill") : null;
  if (btn) {
    var slug = btn.getAttribute("data-slug");
    if (store.shipped[slug]) delete store.shipped[slug]; else store.shipped[slug] = true;
    save();
    getData().then(function (d) { viewSkill(d, slug); });
  }
});

document.addEventListener("input", function (e) {
  if (e.target && e.target.id === "student-name") {
    store.name = e.target.textContent.trim().slice(0, 60);
    save();
  }
});

load();
window.addEventListener("hashchange", route);
route();
