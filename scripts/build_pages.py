#!/usr/bin/env python3
"""Build the data file and one page per skill.

Runs locally before a commit and again in GitHub Pages CI, so /skill/<slug>/
exists as a real URL whose title and description a link preview can read.
"""
import json, os, re, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "content"))
import base            # noqa: E402
import part1, part2, part3, part4, part5, part6  # noqa: E402,F401  (they fill base.S)
from edge import EDGE  # noqa: E402
from why import WHY    # noqa: E402
import spine as SP     # noqa: E402  (content/spine.py)

D_S = base.S
D_CATS = base.CATS

OVERRIDES = {"c#": "c-sharp", ".net": "dot-net", "google pub/sub": "google-pubsub"}

def slug(name):
    k = name.strip().lower()
    if k in OVERRIDES:
        return OVERRIDES[k]
    k = k.replace("&", " and ").replace(".", "").replace("/", " ")
    return re.sub(r"[^a-z0-9]+", "-", k).strip("-")

def content_for(name):
    key = slug(name)
    c = D_S.get(key)
    if not c:
        return None
    edge = c.get("edge") or EDGE.get(key, "")
    return {
        "learn": c.get("learn", ""),
        "matters": WHY.get(key) or c.get("matters", ""),
        "reads": [{"title": t, "url": u} for t, u in c.get("reads", [])],
        "sd": c.get("sd", ""),
        "build": c.get("build", ""),
        "edge": edge,
    }

DEEP_SLUGS = {"systemdesign": "system-design"}
# deep pages whose file name differs from the sheet entry slug: the sheet slug is
# the one the site links, and the file-name slug keeps working as an alias
DEEP_ALIASES = {"transformers-and-attention-mechanism": "transformer-architecture"}
COMPANION_ALIAS = {"transformers-and-attention-mechanism": "transformer-architecture"}

EXTRA = {}

def load_deep():
    d = os.path.join(ROOT, "content", "deep")
    if not os.path.isdir(d):
        return {}
    sys.path.insert(0, d)
    pages = {}
    for f in sorted(os.listdir(d)):
        if not f.endswith(".py") or f in ("company.py", "videos.py", "interview_kinds.py", "diagrams.py", "projects.py"):
            continue
        mod = __import__(f[:-3])
        slug = DEEP_SLUGS.get(f[:-3], f[:-3].replace("_", "-"))
        pages[slug] = mod.PAGE
        # a page file may carry its own extras, so a writer never has to edit the shared files
        own = {}
        for attr, key in (("VIDEOS", "videos"), ("DIAGRAMS", "diagrams"), ("PROJECTS", "projects"),
                          ("COMPANY", "company"), ("INTERVIEW_KINDS", "kinds")):
            if hasattr(mod, attr):
                own[key] = getattr(mod, attr)
        if own:
            EXTRA[slug] = own
    for alias, src in DEEP_ALIASES.items():
        if src in pages:
            pages[alias] = pages[src]
    return pages

def main():
    cats, seen = [], set()
    total = 0
    for name, items in D_CATS:
        entries = []
        for it in items:
            total += 1
            c = content_for(it)
            entries.append({"name": it, "slug": slug(it), "hasPage": bool(c), "content": c})
            seen.add(slug(it))
        cats.append({"name": name, "entries": entries})

    stages = []
    for st in SP.SPINE:
        skills = []
        for c in cats:
            if c["name"] in st["covers"]:
                for e in c["entries"]:
                    if e["slug"] not in [x["slug"] for x in skills]:
                        skills.append(e)
        stages.append({"n": st["n"], "name": st["name"], "why": st["why"], "weeks": st["weeks"],
                       "skills": [{"name": s["name"], "slug": s["slug"], "hasPage": s["hasPage"]} for s in skills]})

    data = {"categories": cats, "stages": stages, "counts": {"entries": total, "distinct": len(seen)}}
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    deep = load_deep()
    data["counts"]["full"] = sum(1 for k in deep if k in seen)
    try:
        sys.path.insert(0, os.path.join(ROOT, "content", "deep"))
        import company as COMPANY_MOD
        import videos as VIDEOS_MOD
        import interview_kinds as KINDS_MOD
        import diagrams as DIAGRAMS_MOD
        import projects as PROJECTS_MOD
        def as_list(v):
            # a writer may ship a single company block or a single project as a dict
            if isinstance(v, dict):
                return [v]
            return v or []

        def norm_project(pr):
            # writers have shipped projects as {name, blurb, skills}; map to the renderer's shape
            if not isinstance(pr, dict):
                return pr
            skills = pr.get("skills") or []
            return {
                "title": pr.get("title") or pr.get("name") or "",
                "brief": pr.get("brief") or pr.get("blurb") or "",
                "time": pr.get("time") or "",
                "stack": pr.get("stack") or ", ".join(skills),
                "steps": pr.get("steps") or [],
                "done": pr.get("done") or list(skills),
                "learn": pr.get("learn") or "",
            }

        def norm_company(c):
            # and company blocks as {name, what, why, failures}; map to title/context/question
            if not isinstance(c, dict):
                return c
            fails = []
            for f in (c.get("failures") or []):
                if isinstance(f, str):
                    fails.append({"what": f, "why": "", "fix": ""})
                elif isinstance(f, dict):
                    fails.append({
                        "what": f.get("what") or f.get("title") or "",
                        "why": f.get("why") or f.get("reason") or "",
                        "fix": f.get("fix") or f.get("solution") or "",
                    })
            return {
                "title": c.get("title") or c.get("name") or "",
                "context": c.get("context") or c.get("what") or "",
                "flow": c.get("flow") or [],
                "failures": fails,
                "question": c.get("question") or c.get("why") or "",
            }

        for dslug, page in deep.items():
            ckey = dslug if COMPANY_MOD.COMPANY.get(dslug) else COMPANION_ALIAS.get(dslug, dslug)
            own = EXTRA.get(dslug, {})
            page["company"] = [norm_company(c) for c in as_list(own.get("company") or COMPANY_MOD.COMPANY.get(ckey, []))]
            page["videos"] = own.get("videos") or VIDEOS_MOD.VIDEOS.get(ckey, {})
            diag = own.get("diagrams") or DIAGRAMS_MOD.DIAGRAMS.get(ckey, {})
            if isinstance(diag, dict) and diag and "concept" not in diag and "company" not in diag:
                # a writer may key diagrams straight by concept name, with no wrapper
                diag = {"concept": diag}
            page["diagrams"] = diag
            page["projects"] = [norm_project(pr) for pr in as_list(own.get("projects") or PROJECTS_MOD.PROJECTS.get(ckey, []))]
            kinds = own.get("kinds") or KINDS_MOD.KINDS.get(ckey, [])
            for qi, q in enumerate(page.get("interview", [])):
                q["kind"] = kinds[qi] if qi < len(kinds) else "fundamentals"
    except Exception as e:  # noqa: BLE001
        print("company layer skipped:", e)
    blob = json.dumps(data, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "data", "skills.json"), "w", encoding="utf-8") as f:
        f.write(blob)
    with open(os.path.join(ROOT, "data", "skills.js"), "w", encoding="utf-8") as f:
        f.write("window.SKILLS_DATA = " + blob + ";\n")
    deep_blob = json.dumps(deep, ensure_ascii=False)
    with open(os.path.join(ROOT, "data", "deep.js"), "w", encoding="utf-8") as f:
        f.write("window.DEEP = " + deep_blob + ";\n")

    # a slim search index, fetched only when someone uses the search box, so the
    # first paint never waits for it
    srows = []

    def part(x):
        if isinstance(x, str):
            return x
        if isinstance(x, dict):
            return x.get("step") or x.get("text") or x.get("title") or ""
        return ""

    def srow(slug, title, head, anchor_id, text):
        t = " ".join(str(text or "").split())[:700]
        if t:
            srows.append({"s": slug, "t": title, "h": head, "a": anchor_id, "x": t.lower()})

    for dslug, dpage in deep.items():
        dtitle = dpage.get("title") or dslug
        what = dpage.get("what") or {}
        srow(dslug, dtitle, "the page", "what",
             (dpage.get("standfirst") or "") + " " + (what.get("plain") or "") + " " + (what.get("picture") or ""))
        for c in (dpage.get("concepts") or []):
            cname = c.get("name") or ""
            srow(dslug, dtitle, cname, "c-" + slug(cname), cname + ". " + (c.get("body") or ""))
        for w in (dpage.get("worked") or []):
            srow(dslug, dtitle, "Worked example: " + (w.get("title") or ""), "worked",
                 (w.get("problem") or "") + " " + " ".join(part(st) for st in (w.get("steps") or [])))
        for m in (dpage.get("mistakes") or []):
            srow(dslug, dtitle, "Mistake: " + (m.get("title") or ""), "mistakes",
                 (m.get("why") or "") + " " + (m.get("title") or ""))
        for c in (dpage.get("company") or []):
            srow(dslug, dtitle, "In a real product: " + (c.get("title") or ""), "company",
                 (c.get("context") or "") + " " + " ".join(part(st) for st in (c.get("flow") or [])))
        for q in (dpage.get("interview") or []):
            srow(dslug, dtitle, "Interview: " + (q.get("q") or ""), "interview",
                 (q.get("q") or "") + " " + (q.get("a") or ""))
        for pr in (dpage.get("projects") or []):
            srow(dslug, dtitle, "Project: " + (pr.get("title") or ""), "projects", (pr.get("brief") or ""))
    # role paths: which skills a role needs, at which depth, and which concepts inside them
    def page_words(obj):
        if isinstance(obj, str):
            return len(obj.split())
        if isinstance(obj, list):
            return sum(page_words(x) for x in obj)
        if isinstance(obj, dict):
            return sum(page_words(v) for v in obj.values())
        return 0

    try:
        import roles as ROLES_MOD
        role_out, role_problems = [], []
        for r in ROLES_MOD.ROLES:
            rskills = []
            for entry in r["skills"]:
                rslug, tier, concept_names = entry[0], entry[1], entry[2]
                dpage = deep.get(rslug)
                if not dpage:
                    role_problems.append("%s: no page for %s" % (r["slug"], rslug))
                    continue
                have = [c.get("name") for c in (dpage.get("concepts") or [])]
                keep = []
                for cname in concept_names:
                    if cname not in have:
                        role_problems.append("%s / %s: concept not found: %s" % (r["slug"], rslug, cname))
                        continue
                    keep.append({"name": cname, "id": "c-" + slug(cname)})
                w = page_words(dpage)
                hours = max(2.0, round((w / 200.0) * 4 / 60 * 2) / 2)
                rskills.append({"slug": rslug, "title": dpage.get("title") or rslug, "tier": tier,
                                "hours": hours, "words": w, "concepts": keep})
            total_hours = sum(x["hours"] for x in rskills)
            core = sum(1 for x in rskills if x["tier"] == "core")
            role_out.append({"slug": r["slug"], "name": r["name"], "blurb": r["blurb"],
                             "hours": total_hours, "core": core, "skills": rskills})
        roles_blob = json.dumps(role_out, ensure_ascii=False, separators=(",", ":"))
        with open(os.path.join(ROOT, "data", "roles.js"), "w", encoding="utf-8") as f:
            f.write("window.ROLES = " + roles_blob + ";\n")
        print("roles", len(role_out), "problems", len(role_problems))
        for prob in role_problems:
            print("ROLE PROBLEM:", prob)
    except Exception as e:  # noqa: BLE001
        print("roles skipped:", e)

    search_blob = json.dumps(srows, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(ROOT, "data", "search.js"), "w", encoding="utf-8") as f:
        f.write("window.SEARCH_INDEX = " + search_blob + ";\n")
    print("search rows", len(srows))

    # cache-bust the shell assets with the commit that produced this deploy plus a
    # hash of the asset bytes: the commit gives every deploy its own URL, and the
    # hash covers a scheduled rebuild that changes the data with no new commit
    import hashlib, subprocess
    sha = (os.environ.get("GITHUB_SHA") or "").strip()
    if not sha:
        try:
            sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                          text=True, stderr=subprocess.DEVNULL).strip()
        except Exception:
            sha = ""
    h = hashlib.sha1()
    for asset in ("app.js", "app.css", "data/deep.js", "data/skills.js", "data/search.js", "data/roles.js"):
        with open(os.path.join(ROOT, asset), "rb") as f:
            h.update(f.read())
    ver = (sha[:8] + "-" if sha else "") + h.hexdigest()[:8]
    idx = os.path.join(ROOT, "index.html")
    with open(idx, encoding="utf-8") as f:
        html_idx = f.read()
    html_idx = re.sub(r'(app\.(?:js|css))\?v=[0-9a-z-]*', r'\1?v=' + ver, html_idx)
    html_idx = re.sub(r'(data/(?:deep|skills|roles)\.js)(\?v=[0-9a-z-]*)?', r'\1?v=' + ver, html_idx)
    with open(idx, "w", encoding="utf-8") as f:
        f.write(html_idx)
    SHELL_V = (SHELL.replace('app.css"', 'app.css?v=' + ver + '"').replace('app.js"', 'app.js?v=' + ver + '"')
               .replace('data/deep.js"', 'data/deep.js?v=' + ver + '"').replace('data/skills.js"', 'data/skills.js?v=' + ver + '"')
               .replace('data/roles.js"', 'data/roles.js?v=' + ver + '"'))

    made = 0
    for c in cats:
        for e in c["entries"]:
            out = os.path.join(ROOT, "skill", e["slug"])
            os.makedirs(out, exist_ok=True)
            if not e["hasPage"]:
                # a stub so the sheet's link resolves; the app shows "Not written yet"
                page = SHELL_V.format(
                    title=html.escape("%s: page still to be written" % e["name"]),
                    desc=html.escape("On the sheet, page still to be written."),
                    slug=html.escape(e["slug"]), name=html.escape(e["name"]),
                    cat=html.escape(c["name"]))
                with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
                    f.write(page)
                continue
            title = "%s: what it is, what still matters, and what to build" % e["name"]
            desc = (e["content"]["matters"] or e["content"]["learn"])[:180]
            page = SHELL_V.format(
                title=html.escape(title), desc=html.escape(desc),
                slug=html.escape(e["slug"]), name=html.escape(e["name"]),
                cat=html.escape(c["name"]))
            with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
                f.write(page)
            made += 1
    skill_slugs = set(e["slug"] for c in cats for e in c["entries"])
    for dslug, dpage in deep.items():
        if dslug in skill_slugs:
            continue
        out = os.path.join(ROOT, "skill", dslug)
        os.makedirs(out, exist_ok=True)
        title = "%s: the full page" % dpage.get("title", dslug)
        desc = (dpage.get("standfirst") or "")[:180]
        page = SHELL_V.format(
            title=html.escape(title), desc=html.escape(desc),
            slug=html.escape(dslug), name=html.escape(dpage.get("title", dslug)),
            cat="Deep dive")
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        made += 1
    print("entries", total, "distinct", len(seen), "pages", made, "deep", len(deep))

SHELL = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{name} — Shipped">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<meta name="theme-color" content="#F3EEE3">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../../app.css">
</head>
<body data-skill="{slug}" data-category="{cat}">
<a class="skip" href="#main">Skip to content</a>
<header class="topbar">
  <a class="brand" href="../../"><span class="brand-mark" aria-hidden="true"></span><span class="brand-word">Shipped</span></a>
  <span class="topbar-meta" id="topbar-meta">{cat}</span>
</header>
<main id="main" class="shell" tabindex="-1"><p class="lede">{name}…</p></main>
<footer class="foot">
  <p class="foot-line">Every skill in this plan comes from one sheet. The page is the site's own writing.</p>
  <p class="foot-line foot-small"><a href="../../#/contents" class="textlink">All skills</a> · <a href="../../" class="textlink">The path</a></p>
</footer>
<script src="../../data/skills.js"></script>
<script src="../../data/deep.js"></script>
<script src="../../data/roles.js"></script>
<script src="../../app.js"></script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
