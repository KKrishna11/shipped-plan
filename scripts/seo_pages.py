#!/usr/bin/env python3
"""SEO layer: render every skill page as real HTML, plus tracks, interview bank,
sitemap, robots and a 404.

Runs after scripts/build_pages.py (locally and in CI). build_pages.py writes a
shell per skill with a title and a description; this fills that shell with the
page's actual text so a crawler reads it without running JavaScript, adds
canonical / Open Graph / Twitter / JSON-LD, and writes the crawl files.

It never touches app.js or build_pages.py, and it overwrites only the files it
owns: skill/<slug>/index.html, tracks/, interview/, 404.html, sitemap.xml,
robots.txt, and one marked block in index.html.
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://kkrishna11.github.io/shipped-plan"
SITE = "Shipped"
AUTHOR = "Krishna Kushwaha"
TAGLINE = ("Every skill on the sheet with its own page: why it still matters when AI "
           "writes the boilerplate, what only understanding gives you, and the smallest "
           "thing to build that proves it.")

# mirrors the TRACKS table in app.js; any category missing here still appears,
# under "Other columns", so no skill is ever dropped from the page
TRACKS = [
    ("Foundations", "The languages and libraries everything else is written in.",
     ["Programming Languages", "Python Libraries"]),
    ("Frontend", "What the user touches, and the tools that build it.",
     ["Frontend Technologies"]),
    ("Backend", "Servers, APIs, databases, auth and messaging.",
     ["Backend Frameworks & Runtime", "API Development", "SQL Databases", "NoSQL Databases",
      "ORM & Database Tools", "Streaming & Messaging", "Authentication & Security"]),
    ("Data", "Moving and predicting on the data a product collects.",
     ["Data Engineering", "Forecasting & Predictive Models"]),
    ("Cloud and DevOps", "Where it runs, how it ships, and how you know it is up.",
     ["Cloud Platforms", "DevOps", "Monitoring & Observability", "Networking & Infrastructure"]),
    ("AI and agents", "Models, retrieval, fine-tuning and the systems built on them.",
     ["AI & Machine Learning", "LLM Engineering", "Machine Learning & Deep Learning",
      "Agentic AI & Google Cloud", "AI Automation"]),
    ("Testing and quality", "How you know it works before someone else finds out.",
     ["Testing & Quality"]),
    ("Commerce and content", "Stores, catalogues, search and the analytics around them.",
     ["E-Commerce Development", "SEO & Analytics", "Product Analytics & Marketing",
      "Search Technologies"]),
    ("Architecture and the job", "Design at scale, the enterprise world, and how teams actually work.",
     ["System Design", "Architecture Patterns", "Enterprise Platforms", "BPM & Workflow Tools",
      "Project Management", "Real-Time Systems"]),
]


# the same page under a second slug (the deep file name vs the sheet's slug). Both URLs
# keep working; the sheet's slug is canonical and the other one stays out of the sitemap.
ALIAS_OF = {"transformer-architecture": "transformers-and-attention-mechanism"}

# deep pages the sheet does not list, filed under the column they belong to
DEEP_ONLY_CATEGORY = {
    "data-structures-and-algorithms": "Programming Languages",
    "javascript-mechanics": "Programming Languages",
    "python-mechanics": "Programming Languages",
    "php-mechanics": "Programming Languages",
    "java-mechanics": "Programming Languages",
    "laravel": "Backend Frameworks & Runtime",
    "system-design": "System Design",
}
VERSION = ""
WRITE_PAGES = "--no-pages" not in sys.argv

def esc(value):
    return html.escape(str(value or ""), quote=True)


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def read_js(name, var):
    path = os.path.join(ROOT, "data", name)
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    start = raw.find("{")
    end = raw.rfind("}")
    return json.loads(raw[start:end + 1])


def asset_version():
    """The ?v= build_pages.py stamped into index.html, reused for the data scripts."""
    path = os.path.join(ROOT, "index.html")
    try:
        with open(path, encoding="utf-8") as f:
            head = f.read()
    except OSError:
        return ""
    m = re.search(r"app\.css\?v=([0-9a-zA-Z._-]+)", head)
    return m.group(1) if m else ""


def code_block(code, lang="js"):
    if not code:
        return ""
    return '<pre class="code"><code class="lang-%s">%s</code></pre>' % (esc(lang), esc(code))


def words_of(node):
    if isinstance(node, str):
        return len(re.findall(r"[A-Za-z0-9'\u2019-]+", node))
    if isinstance(node, list):
        return sum(words_of(v) for v in node)
    if isinstance(node, dict):
        return sum(words_of(v) for v in node.values())
    return 0


def list_items(values):
    return "".join("<li>%s</li>" % esc(v) for v in (values or []))


def step_list(steps):
    out = []
    for step in steps or []:
        if isinstance(step, str):
            out.append('<li class="step"><p class="step-text">%s</p></li>' % esc(step))
            continue
        out.append('<li class="step"><p class="step-text">%s</p>%s</li>'
                   % (esc(step.get("text") or step.get("step") or ""),
                      code_block(step.get("code"), step.get("lang") or "js")))
    return '<ol class="steps">%s</ol>' % "".join(out)


def render_deep(page, category, track_name):
    """The page's own writing, in the same order the app renders it."""
    sections, toc = [], []

    def section(anchor, heading, body):
        toc.append((anchor, heading))
        sections.append('<section id="%s"><h2>%s</h2>%s</section>' % (anchor, esc(heading), body))

    what = page.get("what") or {}
    why = page.get("why") or {}
    body = '<p class="lead-p">%s</p>' % esc(what.get("plain"))
    if what.get("picture"):
        body += '<p class="picture"><span class="label">Where you meet it</span>%s</p>' % esc(what["picture"])
    if what.get("aside"):
        body += '<p class="aside">%s</p>' % esc(what["aside"])
    section("what", "What it is", body)

    body = '<p class="lead-p">%s</p>' % esc(why.get("problem"))
    if why.get("before"):
        body += '<p class="picture"><span class="label">What people did before</span>%s</p>' % esc(why["before"])
    if why.get("aside"):
        body += '<p class="aside">%s</p>' % esc(why["aside"])
    section("why", "Why it exists", body)

    body = ""
    for i, concept in enumerate(page.get("concepts") or []):
        body += ('<div class="concept" id="c-%s"><h3><span class="concept-no">%d</span>%s</h3><p>%s</p>%s</div>'
                 % (slugify(concept.get("name")), i + 1, esc(concept.get("name")),
                    esc(concept.get("body")), code_block(concept.get("code"), concept.get("lang") or "js")))
    section("concepts", "Core concepts, in order", body)

    body = ""
    for i, worked in enumerate(page.get("worked") or []):
        body += ('<div class="worked"><h3><span class="concept-no">%d</span>%s</h3>'
                 '<p class="worked-problem"><span class="label">The problem</span>%s</p>%s'
                 '<p class="worked-final"><span class="label">What you end up with</span>%s</p></div>'
                 % (i + 1, esc(worked.get("title")), esc(worked.get("problem")),
                    step_list(worked.get("steps")), esc(worked.get("final"))))
    section("worked", "Worked examples", body)

    body = ""
    for mistake in page.get("mistakes") or []:
        body += ('<div class="mistake"><h3>%s</h3><div class="wrong"><span class="tag">Wrong</span>%s</div>'
                 '<div class="right"><span class="tag">Right</span>%s</div>'
                 '<p class="why"><span class="label">Why</span>%s</p></div>'
                 % (esc(mistake.get("title")), code_block(mistake.get("wrong"), "js"),
                    code_block(mistake.get("right"), "js"), esc(mistake.get("why"))))
    section("mistakes", "The mistakes everyone makes", body)

    company = page.get("company") or []
    if company:
        body = ""
        for i, block in enumerate(company):
            flow = ""
            for j, step in enumerate(block.get("flow") or []):
                text = step.get("step") if isinstance(step, dict) else str(step)
                flow += ('<li class="flow-step"><span class="flow-no">%d</span><div><p class="flow-text">%s</p>%s</div></li>'
                         % (j + 1, esc(text), code_block((step or {}).get("code") if isinstance(step, dict) else "",
                                                         (step or {}).get("lang", "js") if isinstance(step, dict) else "js")))
            fails = ""
            for fail in block.get("failures") or []:
                if isinstance(fail, str):
                    fails += '<li class="fail"><p class="fail-what">%s</p></li>' % esc(fail)
                else:
                    fails += ('<li class="fail"><p class="fail-what">%s</p>%s%s</li>'
                              % (esc(fail.get("what")),
                                 '<p class="fail-line"><span class="label">Why it happens</span>%s</p>' % esc(fail["why"])
                                 if fail.get("why") else "",
                                 '<p class="fail-line"><span class="label">What fixes it</span>%s</p>' % esc(fail["fix"])
                                 if fail.get("fix") else ""))
            body += ('<div class="company"><h3><span class="concept-no">%d</span>%s</h3>'
                     '<p class="company-context">%s</p><p class="label-row">The flow, in order</p>'
                     '<ol class="flow">%s</ol><p class="label-row">What breaks in production</p>'
                     '<ul class="fails-list">%s</ul>%s</div>'
                     % (i + 1, esc(block.get("title")), esc(block.get("context")), flow, fails,
                        '<p class="company-q"><span class="label">The question that follows</span>%s</p>'
                        % esc(block["question"]) if block.get("question") else ""))
        section("company", "In a real product", body)

    projects = page.get("projects") or []
    if projects:
        body = ""
        for i, project in enumerate(projects):
            steps = ""
            for j, step in enumerate(project.get("steps") or []):
                text = step.get("text") if isinstance(step, dict) else str(step)
                steps += ('<li class="flow-step"><span class="flow-no">%d</span><div><p class="flow-text">%s</p>%s</div></li>'
                          % (j + 1, esc(text),
                             code_block(step.get("code"), step.get("lang") or "js") if isinstance(step, dict) else ""))
            body += ('<div class="proj"><h3><span class="concept-no">%d</span>%s</h3>'
                     '<p class="proj-brief">%s</p><p class="proj-meta">%s &middot; %s</p>'
                     '<p class="label-row">Steps, in order</p><ol class="flow">%s</ol>'
                     '<p class="label-row">What finished looks like</p><ul class="proj-done">%s</ul>'
                     '<p class="proj-learn"><span class="label">What you learn</span>%s</p></div>'
                     % (i + 1, esc(project.get("title")), esc(project.get("brief")),
                        esc(project.get("time")), esc(project.get("stack")), steps,
                        list_items(project.get("done")), esc(project.get("learn"))))
        section("projects", "Projects to build", body)

    questions = page.get("interview") or []
    body = '<p class="interview-note">%d questions, each tagged by the kind of answer it wants. Nothing here is a trick question.</p><ol class="qa">' % len(questions)
    for q in questions:
        body += ('<li><p class="q"><span class="itag">%s</span>%s</p><p class="a">%s</p></li>'
                 % (esc(q.get("kind") or "fundamentals"), esc(q.get("q")), esc(q.get("a"))))
    body += "</ol>"
    section("interview", "Interview questions", body)

    practice = page.get("practice") or []
    if practice:
        body = ""
        for i, item in enumerate(practice):
            task = item.get("task") if isinstance(item, dict) else str(item)
            good = item.get("good") if isinstance(item, dict) else ""
            body += ('<div class="practice"><h3><span class="concept-no">%d</span>%s</h3>'
                     '<p class="part-text"><span class="label">What a good answer looks like</span>%s</p></div>'
                     % (i + 1, esc(task), esc(good)))
        section("practice", "Practice", body)

    reads = page.get("next") or []
    if reads:
        body = '<ul class="reads">'
        for item in reads:
            title, url = (item[0], item[1]) if isinstance(item, (list, tuple)) else (item.get("title"), item.get("url"))
            host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", str(url or "")).split("/")[0])
            body += ('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                     '<span class="read-host">%s</span></li>' % (esc(url), esc(title), esc(host)))
        body += "</ul>"
        section("next", "What to read next", body)

    numbered = "".join('<li><a href="#%s">%s</a></li>' % (anchor, esc(heading))
                       for anchor, heading in toc)
    toc_html = ('<details class="toc-mobile"><summary>Contents</summary><ol>%s</ol></details>'
                '<nav class="toc" aria-label="Contents"><p class="toc-label">Contents</p><ol>%s</ol></nav>'
                % (numbered, numbered))
    return '<article class="deep">%s</article>' % "".join(sections), toc_html, len(toc)


def render_skill_page(page, category, track_name):
    """Skills the sheet lists without a full deep page: the shorter content shape."""
    parts = []
    for no, label, key in (("01", "Why it still matters", "matters"),
                           ("02", "What a prompt cannot do for you", "edge"),
                           ("03", "What to learn", "learn"),
                           ("05", "The system design piece", "sd"),
                           ("06", "The smallest thing to build that proves it", "build")):
        if page.get(key):
            parts.append('<li class="part"><p class="part-label"><span class="part-no">%s</span>%s</p>'
                         '<p class="part-text">%s</p></li>' % (no, esc(label), esc(page[key])))
    if page.get("reads"):
        reads = "".join('<li><a href="%s" target="_blank" rel="noopener noreferrer">%s</a></li>'
                        % (esc(r.get("url")), esc(r.get("title"))) for r in page["reads"])
        parts.append('<li class="part"><p class="part-label"><span class="part-no">04</span>The blogs worth your time</p>'
                     '<ul class="reads">%s</ul></li>' % reads)
    return '<article class="deep"><ol class="parts">%s</ol></article>' % "".join(parts)


def ld_json(blocks):
    out = []
    for block in blocks:
        if not block:
            continue
        raw = json.dumps(block, ensure_ascii=False, separators=(",", ":"))
        out.append('<script type="application/ld+json">%s</script>' % raw.replace("</", "<\\/"))
    return "".join(out)


def website_ld():
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "@id": BASE + "/#website",
        "url": BASE + "/",
        "name": SITE,
        "description": TAGLINE,
        "inLanguage": "en",
        "publisher": {"@type": "Person", "name": AUTHOR},
        "potentialAction": {
            "@type": "SearchAction",
            "target": {"@type": "EntryPoint", "urlTemplate": BASE + "/#/search/{search_term_string}"},
            "query-input": "required name=search_term_string",
        },
    }


def head(title, desc, url, ld_blocks=(), og_type="article", noindex=False):
    tags = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">',
        "<title>%s</title>" % esc(title),
        '<meta name="description" content="%s">' % esc(desc),
        '<link rel="canonical" href="%s">' % esc(url),
        '<meta name="theme-color" content="#F3EEE3">',
        '<meta property="og:type" content="%s">' % og_type,
        '<meta property="og:site_name" content="%s">' % esc(SITE),
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:description" content="%s">' % esc(desc),
        '<meta property="og:url" content="%s">' % esc(url),
        '<meta name="twitter:card" content="summary">',
        '<meta name="twitter:title" content="%s">' % esc(title),
        '<meta name="twitter:description" content="%s">' % esc(desc),
    ]
    if noindex:
        tags.append('<meta name="robots" content="noindex">')
    tags += [
        '<link rel="preconnect" href="https://fonts.googleapis.com">',
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>',
        '<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">',
        ld_json(ld_blocks),
    ]
    return "\n".join(tags)


def footer(prefix):
    return ('<footer class="foot">'
            '<p class="foot-line">Every skill in this plan comes from one sheet. The page is the site\'s own writing.</p>'
            '<p class="foot-line foot-small"><a href="%s" class="textlink">The path</a> · '
            '<a href="%stracks/" class="textlink">Tracks</a> · '
            '<a href="%sinterview/" class="textlink">Interview bank</a></p></footer>'
            % (prefix, prefix, prefix))


def seo_entry(slug, name, category, track_name, page, word_count, sections, toc_html, body, siblings):
    """Everything the build needs for one skill page: head values, structured data,
    and the page's own text as HTML for the body."""
    url = "%s/skill/%s/" % (BASE, slug)
    alias_of = ALIAS_OF.get(slug)
    canonical = ("%s/skill/%s/" % (BASE, alias_of)) if alias_of else url
    desc = (page.get("standfirst") or page.get("matters") or page.get("learn") or
            "%s on the Shipped plan: what it is, why it still matters, and what to build to prove it." % name)
    desc = re.sub(r"\s+", " ", desc).strip()[:180]
    title = ("%s: the full page" % name) if alias_of else (
        "%s: what it is, what still matters, and what to build" % name)
    jsonld = [{
        "@context": "https://schema.org",
        "@type": "TechArticle",
        "headline": title,
        "name": name,
        "description": desc,
        "url": canonical,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": BASE + "/#website", "name": SITE, "url": BASE + "/"},
        "author": {"@type": "Person", "name": AUTHOR},
        "publisher": {"@type": "Person", "name": AUTHOR},
        "articleSection": category,
        "about": {"@type": "Thing", "name": name},
        "wordCount": word_count,
    }, {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "The path", "item": BASE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Tracks", "item": BASE + "/tracks/"},
            {"@type": "ListItem", "position": 3, "name": name, "item": canonical},
        ],
    }]
    questions = (page.get("interview") or [])[:25]
    if questions:
        jsonld.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [{
                "@type": "Question",
                "name": re.sub(r"\s+", " ", q.get("q") or "").strip(),
                "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"\s+", " ", q.get("a") or "").strip()},
            } for q in questions],
        })
    return {
        "slug": slug,
        "name": name,
        "category": category,
        "track": track_name,
        "title": title,
        "description": desc,
        "canonical": canonical,
        "og": {"type": "article", "site_name": SITE, "title": title, "description": desc, "url": canonical},
        "twitter": {"card": "summary", "title": title, "description": desc},
        "jsonld": jsonld,
        "jsonld_html": ld_json(jsonld),
        "toc_html": toc_html,
        "body_html": body,
        "word_count": word_count,
        "sections": sections,
        "meta_line": "%s words · about %d minutes · %d sections" % (
            format(word_count, ","), max(1, round(word_count / 200)), sections),
        "siblings": [[s, n] for s, n in siblings],
    }


def seo_head_html(entry):
    """The head tags for one page: one canonical, one og set, one twitter set, the JSON-LD."""
    return "\n".join([
        '<link rel="canonical" href="%s">' % esc(entry["canonical"]),
        '<meta property="og:type" content="%s">' % esc(entry["og"]["type"]),
        '<meta property="og:site_name" content="%s">' % esc(SITE),
        '<meta property="og:title" content="%s">' % esc(entry["title"]),
        '<meta property="og:description" content="%s">' % esc(entry["description"]),
        '<meta property="og:url" content="%s">' % esc(entry["canonical"]),
        '<meta name="twitter:card" content="summary">',
        '<meta name="twitter:title" content="%s">' % esc(entry["title"]),
        '<meta name="twitter:description" content="%s">' % esc(entry["description"]),
        entry["jsonld_html"],
    ])


def body_html(entry, page, prev, next_):
    """The page as a reader without JavaScript gets it: crumbs, the page's own text, pager."""
    name, track_name = entry["name"], entry["track"]
    crumbs = ('<div class="crumbs"><a href="../../tracks/">Tracks</a><span class="sep">/</span>'
              '<span>%s</span><span class="sep">/</span><span>%s</span></div>'
              % (esc(track_name), esc(name)))
    head = ('<header class="deep-head"><h1 class="week-name">%s</h1>'
            '<p class="deep-standfirst">%s</p><p class="deep-meta">%s</p></header>'
            % (esc(name), esc(page.get("standfirst") or ""), esc(entry["meta_line"])))
    pager = ('<nav class="pager deep-pager" aria-label="More skills">%s<span class="spacer"></span>%s</nav>'
             % ('<a href="../%s/">← %s</a>' % (prev[0], esc(prev[1])) if prev else "<span></span>",
                '<a href="../%s/">%s →</a>' % (next_[0], esc(next_[1])) if next_
                else '<a href="../../tracks/">Every track →</a>'))
    more = ""
    if entry["siblings"]:
        more = ('<section class="more"><h2 class="section">More in %s</h2><ul class="entries wide">%s</ul></section>'
                % (esc(track_name), "".join('<li><a class="entry" href="../%s/">%s</a></li>' % (s, esc(n))
                                             for s, n in entry["siblings"])))
    return crumbs + head + entry["toc_html"] + entry["body_html"] + pager + more


def render_into_shell(shell, entry, page, prev, next_):
    """Fill the page the build wrote, keeping its header, footer and script tags, so a
    change to the shell (a new data file, a new script) reaches every page untouched."""
    doc = re.sub(r"<title>.*?</title>", lambda m: "<title>%s</title>" % esc(entry["title"]),
                 shell, count=1, flags=re.S)
    doc = re.sub(r'<meta name="description" content=".*?">',
                 lambda m: '<meta name="description" content="%s">' % esc(entry["description"]),
                 doc, count=1, flags=re.S)
    doc = re.sub(r"\n?<!--seo:head-->.*?<!--/seo:head-->\n?", "", doc, flags=re.S)
    block = "\n<!--seo:head-->\n%s\n<!--/seo:head-->\n" % seo_head_html(entry)
    doc = doc.replace("</head>", block + "</head>", 1)
    doc = re.sub(r"\n{2,}(<!--seo:head-->)", r"\n\1", doc)
    body = body_html(entry, page, prev, next_)

    def fill(match):
        opening = match.group(1).replace('class="shell"', 'class="shell deep-shell"')
        return opening + body + match.group(2)

    return re.sub(r'(<main id="main"[^>]*>).*?(</main>)', fill, doc, count=1, flags=re.S)


def tracks_html(groups, loose, total):
    url = BASE + "/tracks/"
    title = "Tracks: the 190 skills grouped into nine areas — Shipped"
    desc = ("Nine tracks built from the sheet's own columns: %d skills, each with its own page on what "
            "it is, why it still matters, and what to build to prove it." % total)
    ld = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Tracks",
        "url": url,
        "description": desc,
        "isPartOf": {"@type": "WebSite", "@id": BASE + "/#website"},
        "mainEntity": {
            "@type": "ItemList",
            "numberOfItems": total,
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": name,
                 "url": "%s/skill/%s/" % (BASE, slug)}
                for i, (name, slug, _cat) in enumerate([e for group in groups for e in group[1]] + loose)
            ],
        },
    }]
    blocks = []
    for track_name, entries, note, cols in groups:
        if not entries:
            continue
        items = "".join('<li><a class="tk-entry" href="../skill/%s/"><span class="te-name">%s</span>'
                        '<span class="te-cat">%s</span></a></li>' % (slug, esc(name), esc(cat))
                        for name, slug, cat in entries)
        blocks.append('<section class="tk-sec" id="t-%s"><header class="tk-head"><div class="tk-top">'
                      '<h2 class="tk-name">%s</h2><span class="tk-count"><b>%d</b> skills</span></div>'
                      '<p class="tk-note">%s</p><div class="tk-cols">%s</div></header>'
                      '<ul class="tk-list">%s</ul></section>'
                      % (slugify(track_name), esc(track_name), len(entries), esc(note),
                         "".join('<span class="tk-col">%s</span>' % esc(c) for c in cols), items))
    if loose:
        items = "".join('<li><a class="tk-entry" href="../skill/%s/"><span class="te-name">%s</span>'
                        '<span class="te-cat">%s</span></a></li>' % (slug, esc(name), esc(cat))
                        for name, slug, cat in loose)
        blocks.append('<section class="tk-sec" id="t-other"><header class="tk-head"><div class="tk-top">'
                      '<h2 class="tk-name">Other columns</h2><span class="tk-count"><b>%d</b> skills</span></div>'
                      '<p class="tk-note">Sheet columns that no track claims yet.</p></header>'
                      '<ul class="tk-list">%s</ul></section>' % (len(loose), items))
    return """<!doctype html>
<html lang="en">
<head>
%s
<link rel="stylesheet" href="../app.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <a class="brand" href="../"><span class="brand-mark" aria-hidden="true"></span><span class="brand-word">Shipped</span></a>
  <span class="topbar-meta">%d tracks</span>
</header>
<main id="main" class="shell" tabindex="-1">
<div class="crumbs"><a href="../">The path</a><span class="sep">/</span><span>Tracks</span></div>
<h1 class="plan-title">The 190, grouped into tracks</h1>
<p class="lede">Nine areas, built from the sheet's own columns so nothing is invented. Every column the sheet has sits under exactly one track, and each track shows the columns it holds.</p>
<p class="track-total"><b>%d</b> distinct skills across <b>%d</b> tracks</p>
%s
</main>
%s
<script src="../data/skills.js"></script>
<script src="../data/deep.js"></script>
<script src="../app.js"></script>
</body>
</html>
""" % (head(title, desc, url, ld, og_type="website"), len(groups), total, len(groups),
       "".join(blocks), footer("../"))


def interview_html(rows, total_questions):
    url = BASE + "/interview/"
    title = "Interview bank: every interview question on the site — Shipped"
    desc = ("%s interview questions across %d skills, each tagged by the kind of answer it wants, "
            "with the answer a working engineer would give." % (format(total_questions, ","), len(rows)))
    ld = [{
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Interview bank",
        "url": url,
        "description": desc,
        "isPartOf": {"@type": "WebSite", "@id": BASE + "/#website"},
    }]
    blocks = []
    for slug, name, questions in rows:
        items = ""
        for q in questions[:3]:
            items += ('<li class="ib-q"><p class="q"><span class="ib-kind">%s</span>%s</p>'
                      '<p class="a">%s</p></li>'
                      % (esc(q.get("kind") or "fundamentals"), esc(q.get("q")), esc(q.get("a"))))
        more = ""
        if len(questions) > 3:
            more = ('<p class="small"><a href="../skill/%s/#interview">%d more on the %s page &rsaquo;</a></p>'
                    % (slug, len(questions) - 3, esc(name)))
        blocks.append('<section class="ib-skill" id="%s"><h2 class="ib-skill-title">'
                      '<a href="../skill/%s/">%s</a><span class="ib-count">%d</span></h2>'
                      '<ul class="ib-list">%s</ul>%s</section>'
                      % (slug, slug, esc(name), len(questions), items, more))
    return """<!doctype html>
<html lang="en">
<head>
%s
<link rel="stylesheet" href="../app.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <a class="brand" href="../"><span class="brand-mark" aria-hidden="true"></span><span class="brand-word">Shipped</span></a>
  <span class="topbar-meta">%s questions</span>
</header>
<main id="main" class="shell" tabindex="-1">
<div class="crumbs"><a href="../">The path</a><span class="sep">/</span><span>Interview bank</span></div>
<h1 class="plan-title">Every interview question on the site</h1>
<p class="lede">%s questions from across the site, each tagged by the kind of answer it wants. Nothing here is a trick question: the answer on each one is the answer a working engineer would give. The first three per skill are here; open a skill for the rest.</p>
<div id="ib-body">%s</div>
</main>
%s
<script src="../data/skills.js"></script>
<script src="../data/deep.js"></script>
<script src="../app.js"></script>
</body>
</html>
""" % (head(title, desc, url, ld, og_type="website"), format(total_questions, ","),
       format(total_questions, ","), "".join(blocks), footer("../"))


def not_found_html():
    url = BASE + "/404.html"
    title = "Page not found — Shipped"
    desc = "That page is not on the site. Every skill page, the tracks and the interview bank are linked from here."
    return """<!doctype html>
<html lang="en">
<head>
%s
<link rel="stylesheet" href="/shipped-plan/app.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <a class="brand" href="/shipped-plan/"><span class="brand-mark" aria-hidden="true"></span><span class="brand-word">Shipped</span></a>
  <span class="topbar-meta">404</span>
</header>
<main id="main" class="shell" tabindex="-1">
<h1 class="plan-title">That page is not here</h1>
<p class="lede">The address you opened is not one of the site's pages. Everything the site has is reachable from these three:</p>
<ul class="entries wide">
  <li><a class="entry" href="/shipped-plan/">The path: every skill in the order that gets you hired</a></li>
  <li><a class="entry" href="/shipped-plan/tracks/">Tracks: the 190 skills grouped into nine areas</a></li>
  <li><a class="entry" href="/shipped-plan/interview/">The interview bank: every question on the site</a></li>
</ul>
</main>
<footer class="foot"><p class="foot-line foot-small"><a href="/shipped-plan/" class="textlink">The path</a> · <a href="/shipped-plan/tracks/" class="textlink">Tracks</a> · <a href="/shipped-plan/interview/" class="textlink">Interview bank</a></p></footer>
</body>
</html>
""" % head(title, desc, url, og_type="website", noindex=True)


def stamp(doc, version):
    """The same ?v= build_pages.py puts on the shell's assets, so a deploy never
    serves a stale deep.js to someone landing on a static page."""
    if not version:
        return doc
    return re.sub(r'((?:app\.css|app\.js|data/skills\.js|data/deep\.js))"', r'\1?v=' + version + '"', doc)


def write(path, text):
    if path.endswith(".html"):
        text = stamp(text, VERSION)
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(text)
    return len(text.encode("utf-8"))


def inject_home(stages, counts):
    """Canonical, Open Graph and WebSite JSON-LD on the home page, plus the path itself
    rendered into the shell so a crawler sees the six stages and their skills."""
    path = os.path.join(ROOT, "index.html")
    with open(path, encoding="utf-8") as f:
        doc = f.read()
    doc = re.sub(r"\n?<!--seo:begin-->.*?<!--seo:end-->", "", doc, flags=re.S)
    doc = re.sub(r"\n{2,}", "\n", doc)
    url = BASE + "/"
    title = "Shipped — every skill on the sheet, in the order that gets you hired"
    stage_rows = "".join(
        '<li class="stage-row"><a class="stage-link" href="#/stage/%d"><span class="stage-no">%02d</span>'
        '<span><span class="stage-name">%s</span><span class="stage-why">%s</span></span>'
        '<span class="stage-meta">weeks %s<br>%d skills</span></a></li>'
        % (stage["n"], stage["n"], esc(stage["name"]), esc(stage["why"]), esc(stage["weeks"]),
           len(stage["skills"])) for stage in stages)
    skill_links = "".join(
        '<li><a class="entry" href="skill/%s/">%s</a></li>' % (s["slug"], esc(s["name"]))
        for stage in stages for s in stage["skills"])
    block = ("\n<!--seo:begin-->\n"
             '<link rel="canonical" href="%s">\n'
             '<meta property="og:type" content="website">\n'
             '<meta property="og:site_name" content="%s">\n'
             '<meta property="og:title" content="%s">\n'
             '<meta property="og:description" content="%s">\n'
             '<meta property="og:url" content="%s">\n'
             '<meta name="twitter:card" content="summary">\n'
             '<meta name="twitter:title" content="%s">\n'
             '<meta name="twitter:description" content="%s">\n'
             '%s\n<!--seo:end-->\n'
             % (url, esc(SITE), esc(title), esc(TAGLINE), url, esc(title), esc(TAGLINE), ld_json([website_ld()])))
    doc = doc.replace("</head>", block + "</head>", 1)
    main_block = ("<!--seo:main--><section class=\"hero\"><p class=\"eyebrow\">The six-month path</p>"
                  "<h1 class=\"display\">Every skill on the sheet,<br><em>in the order</em> that gets you hired.</h1>"
                  "<p class=\"lede\">%d entries across %d areas, %d distinct skills, each with its own page. "
                  "The order below is the site's own argument: where to start, what depends on what, and what you build "
                  "to prove each one.</p><p class=\"coverage\"><b>%d</b> entries in the sheet · <b>%d</b> distinct skills "
                  "· <b>%d</b> with a page · <b>%d</b> written in full</p>"
                  "<p><a class=\"btn\" href=\"tracks/\">Browse by track</a> <a class=\"btn ghost\" href=\"interview/\">Interview bank</a></p></section>"
                  "<h2 class=\"section\">The path</h2><ol class=\"stages\">%s</ol>"
                  "<h2 class=\"section\">Every skill, in one list</h2><ul class=\"entries wide\">%s</ul>"
                  "<!--/seo:main-->"
                  % (counts["entries"], counts["categories"], counts["distinct"], counts["entries"],
                     counts["distinct"], counts["pages"], counts.get("full", 0), stage_rows, skill_links))
    doc = re.sub(r"<!--seo:main-->.*?<!--/seo:main-->", "", doc, flags=re.S)
    doc = doc.replace('<main id="main" class="shell" tabindex="-1"></main>',
                      '<main id="main" class="shell" tabindex="-1">' + main_block + "</main>", 1)
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)


def main():
    global VERSION
    VERSION = asset_version()
    deep = read_js("deep.js", "window.DEEP")
    with open(os.path.join(ROOT, "data", "skills.json"), encoding="utf-8") as f:
        skills = json.load(f)

    # slug -> (display name, category) from the sheet, then every deep page that has no sheet row
    names, categories, has_page = {}, {}, {}
    for category in skills["categories"]:
        for entry in category["entries"]:
            names.setdefault(entry["slug"], entry["name"])
            categories.setdefault(entry["slug"], category["name"])
            has_page[entry["slug"]] = bool(entry["hasPage"])
    for slug, page in deep.items():
        names.setdefault(slug, page.get("title") or slug)
        categories.setdefault(slug, DEEP_ONLY_CATEGORY.get(slug, "Deep dive"))

    track_of = {}
    for track_name, _note, cols in TRACKS:
        for col in cols:
            track_of[col] = track_name

    order = list(deep.keys())
    seo, urls = {}, []
    for i, slug in enumerate(order):
        page = deep[slug]
        category = categories.get(slug, "Deep dive")
        track_name = track_of.get(category, "Other columns")
        name = names.get(slug, slug)
        body, toc_html, sections = render_deep(page, category, track_name)
        words = words_of(page)
        prev = (order[i - 1], names.get(order[i - 1], order[i - 1])) if i > 0 else None
        next_ = (order[i + 1], names.get(order[i + 1], order[i + 1])) if i < len(order) - 1 else None
        siblings = [(s, names.get(s, s)) for s in order
                    if s != slug and track_of.get(categories.get(s), "Other columns") == track_name][:12]
        entry = seo_entry(slug, name, category, track_name, page, words, sections, toc_html, body, siblings)
        seo[slug] = entry
        if WRITE_PAGES:
            shell_path = os.path.join(ROOT, "skill", slug, "index.html")
            with open(shell_path, encoding="utf-8") as f:
                shell = f.read()
            write("skill/%s/index.html" % slug, render_into_shell(shell, entry, page, prev, next_))
        if not ALIAS_OF.get(slug):
            urls.append(entry["canonical"])

    write("data/seo.json", json.dumps(seo, ensure_ascii=False, separators=(",", ":")))
    print("seo entries", len(seo), "bytes", os.path.getsize(os.path.join(ROOT, "data", "seo.json")))

    groups, loose = [], []
    seen = set()
    for track_name, note, cols in TRACKS:
        entries = []
        for category in cols:
            for cat in skills["categories"]:
                if cat["name"] != category:
                    continue
                for entry in cat["entries"]:
                    if entry["slug"] in seen:
                        continue
                    seen.add(entry["slug"])
                    entries.append((entry["name"], entry["slug"], category))
        groups.append((track_name, entries, note, cols))
    for cat in skills["categories"]:
        for entry in cat["entries"]:
            if entry["slug"] not in seen:
                seen.add(entry["slug"])
                loose.append((entry["name"], entry["slug"], cat["name"]))
    for slug in order:
        if slug not in seen:
            seen.add(slug)
            loose.append((names[slug], slug, categories.get(slug, "Deep dive")))
    total = sum(len(g[1]) for g in groups) + len(loose)
    write("tracks/index.html", tracks_html(groups, loose, total))

    ib_rows = [(slug, names.get(slug, slug), page.get("interview") or [])
               for slug, page in sorted(deep.items(), key=lambda kv: (kv[1].get("title") or kv[0]).lower())
               if page.get("interview")]
    total_q = sum(len(qs) for _s, _n, qs in ib_rows)
    write("interview/index.html", interview_html(ib_rows, total_q))

    write("404.html", not_found_html())

    pages = ["%s/" % BASE, BASE + "/tracks/", BASE + "/interview/"] + urls
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for page_url in pages:
        sitemap.append("  <url><loc>%s</loc></url>" % esc(page_url))
    sitemap.append("</urlset>")
    write("sitemap.xml", "\n".join(sitemap) + "\n")
    write("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE)

    counts = {"entries": skills["counts"]["entries"], "distinct": skills["counts"]["distinct"],
              "categories": len(skills["categories"]),
              "pages": sum(1 for e in (entry for c in skills["categories"] for entry in c["entries"]) if e["hasPage"]),
              "full": skills["counts"].get("full", 0)}
    inject_home(skills["stages"], counts)

    print("skill pages written", len(seo) if WRITE_PAGES else 0, "tracks", len(groups), "skills in tracks", total,
          "interview skills", len(ib_rows), "questions", total_q, "sitemap urls", len(pages))


if __name__ == "__main__":
    main()
