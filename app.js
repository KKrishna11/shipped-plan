/* Shipped — prototype app. Plain JS, hash routing, no build step.
   Data comes from one fetch: a published Google Sheet tab as CSV.
   If that URL is empty or fails, the bundled data/plan.js is used. */

var CONFIG = {
  // Paste the published-CSV URL of the plan tab here, e.g.
  // https://docs.google.com/spreadsheets/d/<ID>/gviz/tq?tqx=out:csv&sheet=Plan
  SHEET_CSV_URL: ""
};

var STORE_KEY = "shipped.progress.v1";
var main = document.getElementById("main");

/* ---------------- data ---------------- */

function parseCSV(text) {
  var rows = [], row = [], cell = "", i = 0, inQ = false, c;
  text = text.replace(/^\uFEFF/, "");
  while (i < text.length) {
    c = text[i];
    if (inQ) {
      if (c === '"') {
        if (text[i + 1] === '"') { cell += '"'; i += 2; continue; }
        inQ = false; i++; continue;
      }
      cell += c; i++; continue;
    }
    if (c === '"') { inQ = true; i++; continue; }
    if (c === ",") { row.push(cell); cell = ""; i++; continue; }
    if (c === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; i++; continue; }
    if (c === "\r") { i++; continue; }
    cell += c; i++;
  }
  if (cell.length || row.length) { row.push(cell); rows.push(row); }
  return rows.filter(function (r) { return r.some(function (v) { return String(v).trim() !== ""; }); });
}

function rowsFromCSV(text) {
  var grid = parseCSV(text);
  if (!grid.length) return [];
  var head = grid[0].map(function (h) { return String(h).trim(); });
  return grid.slice(1).map(function (r) {
    var o = {};
    head.forEach(function (h, idx) { o[h] = r[idx] === undefined ? "" : String(r[idx]).trim(); });
    return o;
  });
}

function slugify(s) {
  return String(s).toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function splitList(s) {
  return String(s || "").split(/\r?\n|\s\|\s|\|/).map(function (x) { return x.trim(); }).filter(Boolean);
}

function parseReads(s) {
  return splitList(s).map(function (chunk) {
    var m = chunk.match(/https?:\/\/[^\s|)]+/);
    if (!m) return { title: chunk, url: "", host: "" };
    var url = m[0];
    var title = chunk.slice(0, m.index).replace(/[\s\-–—·:,]+$/, "").trim();
    var host = "";
    try { host = new URL(url).hostname.replace(/^www\./, ""); } catch (e) { host = ""; }
    return { title: title || host, url: url, host: host };
  });
}

function normalise(rows) {
  var tracks = [], byName = {};
  rows.forEach(function (r) {
    var tname = r.Track;
    if (!tname) return;
    if (!byName[tname]) {
      byName[tname] = { slug: slugify(tname), name: tname, promise: "", who: "", hours: "", months: [], topics: {}, weeks: [] };
      tracks.push(byName[tname]);
    }
    var t = byName[tname];
    var type = (r.Type || "").toLowerCase();
    if (type === "track") {
      t.promise = r.Learn || "";
      t.who = r.Matters || "";
      t.hours = r.Hours || "";
      if (r.Name) t.name = r.Name;
    } else if (type === "month") {
      t.months.push({ n: parseInt(r.Month || r.Week || "0", 10), name: r.Name || "" });
    } else if (type === "topic") {
      t.topics[r.Name] = {
        name: r.Name,
        weeks: r.Week || "",
        learn: r.Learn || "",
        matters: r.Matters || "",
        reads: parseReads(r.Read),
        sd: r["System design"] || "",
        build: r.Build || ""
      };
    } else if (type === "week") {
      t.weeks.push({
        n: parseInt(r.Week || "0", 10),
        title: r.Name || "",
        topicName: r.Topic || "",
        tasks: splitList(r.Tasks),
        deliverable: r.Deliverable || "",
        hours: r.Hours || "",
        month: parseInt(r.Month || "1", 10)
      });
    }
  });
  tracks.forEach(function (t) {
    t.weeks.sort(function (a, b) { return a.n - b.n; });
    t.months.sort(function (a, b) { return a.n - b.n; });
    t.topicCount = Object.keys(t.topics).length;
  });
  return tracks;
}

/* ---------------- progress ---------------- */

var store = { tasks: {}, shipped: {}, demo: false };

function loadStore() {
  try {
    var raw = localStorage.getItem(STORE_KEY);
    if (raw) store = Object.assign(store, JSON.parse(raw));
  } catch (e) { /* private mode or sandboxed frame: stay in memory */ }
}
function saveStore() {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(store)); } catch (e) {}
}
function taskKey(track, week, i) { return track.slug + ":" + week.n + ":" + i; }
function tasksDone(track, week) {
  return week.tasks.filter(function (_, i) { return store.tasks[taskKey(track, week, i)]; }).length;
}
function weekShipped(track, week) {
  if (!week.tasks.length) return !!store.shipped[track.slug + ":" + week.n];
  return tasksDone(track, week) === week.tasks.length;
}
function shippedWeeks(track) {
  return track.weeks.filter(function (w) { return weekShipped(track, w); });
}

/* ---------------- helpers ---------------- */

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}
function el(html) { var d = document.createElement("div"); d.innerHTML = html; return d.firstElementChild; }
function pad(n) { return (n < 10 ? "0" : "") + n; }

var dataPromise = null;
function getTracks() {
  if (!dataPromise) {
    dataPromise = (async function () {
      if (CONFIG.SHEET_CSV_URL) {
        try {
          var res = await fetch(CONFIG.SHEET_CSV_URL, { cache: "no-store" });
          if (res.ok) {
            var txt = await res.text();
            if (txt && txt.indexOf(",") > -1) return normalise(rowsFromCSV(txt));
          }
        } catch (e) { /* fall through to the bundled copy */ }
      }
      if (window.PLAN_DATA && window.PLAN_DATA.rows) return normalise(window.PLAN_DATA.rows);
      return [];
    })();
  }
  return dataPromise;
}

/* ---------------- views ---------------- */

function trackMeta(t) {
  var draft = t.weeks.length < 20;
  var bits = [draft ? t.weeks.length + " weeks written" : t.weeks.length + " weeks", t.topicCount + " skills"];
  if (t.hours) bits.push(t.hours + " hrs a week");
  return bits;
}

function viewHome(tracks) {
  var cards = tracks.map(function (t) {
    var done = shippedWeeks(t).length;
    var draft = t.weeks.length < 24;
    var meta = trackMeta(t).map(function (m) { return "<span>" + esc(m) + "</span>"; }).join("");
    return '' +
      '<a class="track" href="#/t/' + t.slug + '">' +
        '<div class="track-top">' +
          '<h3 class="track-name">' + esc(t.name) + "</h3>" +
          '<span class="track-tag' + (draft ? " draft" : "") + '">' + (draft ? "draft" : "built out") + "</span>" +
        "</div>" +
        '<p class="track-promise">' + esc(t.promise) + "</p>" +
        '<div class="track-meta">' + meta + "<span>" + (done ? done + " shipped" : "nothing shipped yet") + "</span></div>" +
      "</a>";
  }).join("");

  main.innerHTML = '' +
    '<section class="hero">' +
      '<p class="eyebrow">A six-month build log</p>' +
      '<h1 class="display">Six months.<br><em>Twenty-six</em> things that ship.</h1>' +
      '<p class="lede">Pick the role you want. Every week ends in something you build, deploy and can point at. The weeks you finish assemble themselves into a portfolio page you can send a recruiter.</p>' +
      '<div class="hero-rule"><span>No videos to watch</span><span>No certificates</span><span>Just shipped work</span></div>' +
    "</section>" +
    '<h2 class="section">Pick your role</h2>' +
    '<div class="tracks">' + cards + "</div>" +
    '<h2 class="section">How a week works</h2>' +
    '<p class="body">Every skill in the plan has the same five parts: what to learn, the things that actually matter, the blogs worth your time, the system design piece, and the project you build. The plan is a chain of those, not a checklist of videos.</p>' +
    '';
  document.title = "Shipped — six months, twenty-six things that ship";
  document.getElementById("topbar-meta").textContent = "";
}

function viewPlan(track) {
  var shipped = shippedWeeks(track);
  var shippedNos = {};
  shipped.forEach(function (w) { shippedNos[w.n] = true; });
  var nextWeek = null;
  for (var i = 0; i < track.weeks.length; i++) {
    if (!shippedNos[track.weeks[i].n]) { nextWeek = track.weeks[i]; break; }
  }

  var punch = track.weeks.map(function (w) {
    var cls = shippedNos[w.n] ? "on" : (nextWeek && nextWeek.n === w.n ? "now" : "");
    return '<i class="' + cls + '" title="Week ' + w.n + '"></i>';
  }).join("");

  var months = track.months.map(function (m) {
    var weeks = track.weeks.filter(function (w) { return w.month === m.n; });
    if (!weeks.length) return "";
    var rows = weeks.map(function (w) {
      var topic = track.topics[w.topicName];
      var done = !!shippedNos[w.n];
      return '' +
        '<li class="week-row ' + (done ? "done" : "todo") + '">' +
          '<a class="week-link" href="#/t/' + track.slug + "/w/" + w.n + '">' +
            '<span class="week-no">' + pad(w.n) + "</span>" +
            "<span>" +
              '<span class="week-title">' + esc(w.title) + "</span>" +
              '<span class="week-project">' + esc(topic ? topic.name : "") + "</span>" +
            "</span>" +
            '<span class="week-state">' + (done ? "shipped" : w.tasks.length + " tasks") + "</span>" +
          "</a>" +
        "</li>";
    }).join("");
    return '' +
      '<section class="month">' +
        '<div class="month-head"><span class="month-no">Month ' + m.n + '</span><span class="month-name">' + esc(m.name) + "</span></div>" +
        '<ol class="weeks">' + rows + "</ol>" +
      "</section>";
  }).join("");

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/">All roles</a><span class="sep">/</span><span>' + esc(track.name) + "</span></div>" +
    '<section class="plan-head">' +
      '<h1 class="plan-title">' + esc(track.name) + "</h1>" +
      '<p class="lede">' + esc(track.promise) + "</p>" +
    "</section>" +
    '<div class="progress">' +
      '<div class="progress-top">' +
        '<span class="progress-count"><b>' + shipped.length + "</b> of " + track.weeks.length + " shipped</span>" +
        '<span class="progress-next">' + (nextWeek ? "Next: week " + nextWeek.n : "All done") + "</span>" +
      "</div>" +
      '<div class="punch" aria-hidden="true">' + punch + "</div>" +
    "</div>" +
    '<div class="shipbar">' +
      '<div class="shipbar-line"><span class="shipbar-count">' + (shipped.length ? shipped.length + " things on your portfolio" : "Nothing shipped yet") + "</span></div>" +
      '<a class="btn" href="#/t/' + track.slug + '/portfolio">Open portfolio page</a>' +
    "</div>" +
    '<div class="months">' + months + "</div>" +
    '<div class="pager"><a href="#/">All roles</a><span class="spacer"></span>' +
      (nextWeek ? '<a href="#/t/' + track.slug + "/w/" + nextWeek.n + '">Go to week ' + nextWeek.n + "</a>" : "") +
    "</div>";
  document.title = track.name + " — Shipped";
  document.getElementById("topbar-meta").textContent = shipped.length + "/" + track.weeks.length + " shipped";
}

function part(label, no, body) {
  return '<li class="part"><p class="part-label"><span class="part-no">' + no + "</span>" + esc(label) + "</p>" + body + "</li>";
}

function viewWeek(track, week) {
  var topic = track.topics[week.topicName] || null;
  var done = tasksDone(track, week);
  var total = week.tasks.length;
  var shipped = weekShipped(track, week);
  var idx = track.weeks.indexOf(week);
  var prev = track.weeks[idx - 1];
  var next = track.weeks[idx + 1];

  var parts = "";
  if (topic) {
    if (topic.learn) parts += part("What to learn", "01", '<p class="part-text lead">' + esc(topic.learn) + "</p>");
    if (topic.matters) parts += part("What actually matters", "02", '<p class="part-text">' + esc(topic.matters) + "</p>");
    if (topic.reads.length) {
      var reads = topic.reads.map(function (r) {
        if (!r.url) return "<li><span>" + esc(r.title) + "</span></li>";
        return '<li><a href="' + esc(r.url) + '" target="_blank" rel="noopener noreferrer">' + esc(r.title) + "</a>" +
          '<span class="read-host">' + esc(r.host) + "</span></li>";
      }).join("");
      parts += part("The blogs worth your time", "03", '<ul class="reads">' + reads + "</ul>");
    }
    if (topic.sd) parts += part("The system design piece", "04", '<p class="part-text">' + esc(topic.sd) + "</p>");
    if (topic.build) parts += part("The project you build", "05", '<p class="part-text">' + esc(topic.build) + "</p>");
  }

  var tasks = week.tasks.map(function (t, i) {
    var isDone = !!store.tasks[taskKey(track, week, i)];
    return '' +
      '<li class="task' + (isDone ? " done" : "") + '">' +
        '<button type="button" class="task-btn" data-task="' + i + '" aria-pressed="' + (isDone ? "true" : "false") + '">' +
          '<span class="task-box" aria-hidden="true"><svg width="12" height="10" viewBox="0 0 12 10" fill="none"><path d="M1 5.4 4.3 8.7 11 1.3" stroke="#F3EEE3" stroke-width="2" stroke-linecap="square"/></svg></span>' +
          '<span class="task-text">' + esc(t) + "</span>" +
        "</button>" +
      "</li>";
  }).join("");

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/t/' + track.slug + '">' + esc(track.name) + '</a><span class="sep">/</span><span>Week ' + week.n + "</span></div>" +
    '<section class="week-head">' +
      '<p class="week-kicker">Week ' + pad(week.n) + " · " + esc(topic ? topic.name : "Build week") + "</p>" +
      '<h1 class="week-name">' + esc(week.title) + "</h1>" +
      '<p class="week-deliverable">' + esc(week.deliverable) + "</p>" +
      '<div class="week-meta"><span>' + total + " tasks</span><span>" + esc(week.hours || track.hours) + " hrs</span>" +
        (shipped ? '<span style="color:var(--accent)">shipped</span>' : "<span>not shipped yet</span>") + "</div>" +
    "</section>" +
    '<ol class="parts">' + parts + "</ol>" +
    '<h2 class="section">This week, in order</h2>' +
    '<ul class="tasks">' + tasks + "</ul>" +
    '<div class="shipbar">' +
      '<div class="shipbar-line"><span class="shipbar-count">' + done + " of " + total + " done</span>" +
        (shipped ? '<span class="stamp">Shipped</span>' : "") + "</div>" +
      '<button type="button" class="btn" id="ship-toggle" data-ship="' + week.n + '"' + (shipped ? "" : " disabled") + ">" +
        (shipped ? "Shipped — undo" : "Finish the tasks to ship") + "</button>" +
    "</div>" +
    '<div class="pager">' +
      (prev ? '<a href="#/t/' + track.slug + "/w/" + prev.n + '">← Week ' + prev.n + "</a>" : "<span></span>") +
      '<span class="spacer"></span>' +
      (next ? '<a href="#/t/' + track.slug + "/w/" + next.n + '">Week ' + next.n + " →</a>" : '<a href="#/t/' + track.slug + '/portfolio">Portfolio →</a>') +
    "</div>";

  document.title = "Week " + week.n + ": " + week.title + " — Shipped";
  document.getElementById("topbar-meta").textContent = track.name + " · wk " + pad(week.n);
}

function viewPortfolio(track) {
  var shipped = shippedWeeks(track);
  var items = shipped.map(function (w) {
    var topic = track.topics[w.topicName];
    return '' +
      '<li class="work-item">' +
        '<div class="work-top">' +
          '<h3 class="work-title">' + esc(w.title) + "</h3>" +
          '<span class="work-week">Week ' + pad(w.n) + "</span>" +
        "</div>" +
        '<p class="work-what">' + esc(w.deliverable) + "</p>" +
        '<p class="work-stack">' + (topic ? '<span class="chip">' + esc(topic.name) + "</span>" : "") +
          (w.hours ? '<span class="chip">' + esc(w.hours) + " hrs</span>" : "") + "</p>" +
      "</li>";
  }).join("");

  var body = shipped.length
    ? '<ol class="work">' + items + "</ol>"
    : '<div class="empty"><p class="body" style="margin:0 0 4px">Nothing shipped yet.</p>' +
      '<p class="small">Week 1 is waiting. Finish its tasks and the first thing you built lands here.</p>' +
      '<a class="btn" href="#/t/' + track.slug + '/w/' + (track.weeks[0] ? track.weeks[0].n : 1) + '">Start week 1</a></div>';

  main.innerHTML = '' +
    '<div class="crumbs"><a href="#/t/' + track.slug + '">' + esc(track.name) + '</a><span class="sep">/</span><span>Portfolio</span></div>' +
    '<section class="portfolio-head">' +
      '<p class="eyebrow">Proof of work</p>' +
      '<h1 class="portfolio-name"><span class="name-field" id="student-name" contenteditable="true" spellcheck="false" role="textbox" aria-label="Your name" data-placeholder="Your name">' + esc(store.name || "") + '</span><br>' + esc(track.name) + ".</h1>" +
      '<p class="portfolio-role">' + esc(track.promise) + "</p>" +
      '<div class="portfolio-count"><span><b>' + shipped.length + "</b> shipped</span>" +
        "<span><b>" + (track.weeks.length - shipped.length) + "</b> to go</span>" +
        "<span><b>" + track.topicCount + "</b> skills</span></div>" +
    "</section>" +
    body +
    '<p class="small" style="margin-top:26px">This page is built from the weeks you ticked. Send it as it is, or keep working and it fills itself in.</p>' +
    '<div class="pager"><a href="#/t/' + track.slug + '">Back to the plan</a><span class="spacer"></span></div>';

  document.title = "Portfolio — " + track.name + " — Shipped";
  document.getElementById("topbar-meta").textContent = shipped.length + " shipped";
}

/* ---------------- router ---------------- */

function route() {
  var hash = location.hash.replace(/^#\/?/, "");
  var seg = hash.split("/").filter(Boolean);
  getTracks().then(function (tracks) {
    if (!tracks.length) {
      main.innerHTML = '<p class="body">The plan could not load. Check the sheet URL in app.js or the bundled data/plan.js.</p>';
      return;
    }
    if (!seg.length) return viewHome(tracks);
    if (seg[0] === "t" && seg[1]) {
      var track = tracks.filter(function (t) { return t.slug === seg[1]; })[0];
      if (!track) return viewHome(tracks);
      if (seg[2] === "w" && seg[3]) {
        var week = track.weeks.filter(function (w) { return String(w.n) === seg[3]; })[0];
        return week ? viewWeek(track, week) : viewPlan(track);
      }
      if (seg[2] === "portfolio") return viewPortfolio(track);
      return viewPlan(track);
    }
    return viewHome(tracks);
  });
  window.scrollTo(0, 0);
}

/* ---------------- events ---------------- */

document.addEventListener("input", function (e) {
  if (e.target && e.target.id === "student-name") {
    store.name = e.target.textContent.trim().slice(0, 60);
    saveStore();
  }
});

document.addEventListener("click", function (e) {
  var taskBtn = e.target.closest ? e.target.closest(".task-btn") : null;
  if (taskBtn) {
    var m = location.hash.match(/#\/t\/([^/]+)\/w\/(\d+)/);
    if (!m) return;
    getTracks().then(function (tracks) {
      var track = tracks.filter(function (t) { return t.slug === m[1]; })[0];
      if (!track) return;
      var week = track.weeks.filter(function (w) { return String(w.n) === m[2]; })[0];
      if (!week) return;
      var i = parseInt(taskBtn.getAttribute("data-task"), 10);
      var k = taskKey(track, week, i);
      if (store.tasks[k]) delete store.tasks[k]; else store.tasks[k] = true;
      saveStore();
      viewWeek(track, week);
    });
    return;
  }

  var shipBtn = e.target.closest ? e.target.closest("#ship-toggle") : null;
  if (shipBtn) {
    var mm = location.hash.match(/#\/t\/([^/]+)\/w\/(\d+)/);
    if (!mm) return;
    getTracks().then(function (tracks) {
      var track = tracks.filter(function (t) { return t.slug === mm[1]; })[0];
      if (!track) return;
      var week = track.weeks.filter(function (w) { return String(w.n) === mm[2]; })[0];
      if (!week) return;
      week.tasks.forEach(function (_, i) { delete store.tasks[taskKey(track, week, i)]; });
      delete store.shipped[track.slug + ":" + week.n];
      saveStore();
      viewWeek(track, week);
    });
    return;
  }

  if (e.target.id === "demo-seed") { seedDemo(); }
  if (e.target.id === "demo-reset") { resetDemo(); }
});

/* ---------------- demo progress ---------------- */

function seedDemo() {
  getTracks().then(function (tracks) {
    var track = tracks[0];
    if (!track) return;
    track.weeks.slice(0, 9).forEach(function (w) {
      w.tasks.forEach(function (_, i) { store.tasks[taskKey(track, w, i)] = true; });
    });
    store.demo = true;
    saveStore();
    paintDemoBar();
    route();
  });
}
function resetDemo() {
  store = { tasks: {}, shipped: {}, demo: false };
  saveStore();
  paintDemoBar();
  route();
}
function paintDemoBar() {
  var bar = document.getElementById("demo-bar");
  if (!bar) return;
  bar.hidden = !store.demo;
}

/* ---------------- start ---------------- */

loadStore();
if (/[?&]seed=1/.test(location.search) && !Object.keys(store.tasks).length) {
  var t0 = null;
  getTracks().then(function (tracks) {
    var tr = tracks[0];
    if (!tr) return;
    tr.weeks.slice(0, 9).forEach(function (w) {
      w.tasks.forEach(function (_, i) { store.tasks[taskKey(tr, w, i)] = true; });
    });
    store.demo = true;
    saveStore(); paintDemoBar(); route();
  });
}
paintDemoBar();
window.addEventListener("hashchange", route);
route();
