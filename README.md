# Shipped — every skill on the sheet, in the order that gets you hired

A static site, plain HTML/CSS/JS, no build step in the browser, phone first. It mirrors Krishna's
Skill Set sheet column by column, gives every skill its own page, and puts a six-stage path over
the top: where to start, what depends on what, and what to build to prove each one.

## Run it

```
python3 -m http.server 8000
```

Then open `http://localhost:8000/`. Opening `index.html` directly from disk also works, except
that the sheet fetch (below) needs a server.

## How the data flows

**What is covered** comes from the sheet. **The writing** comes from this repo.

1. The sheet tab, published as CSV, is the list of categories and skills. Put its link in
   `CONFIG.SHEET_CSV_URL` at the top of `app.js` and the site reads it on every load.
2. If that link is empty or fails, the site uses `data/skills.js`, which is generated from the
   files in `content/`. Same content, no network.
3. `scripts/build_pages.py` turns `content/*.py` into `data/skills.js` and into one static page
   per skill at `skill/<slug>/index.html`. It runs locally before a commit and again in GitHub
   Actions before the deploy, so every skill URL is a real file with its own title and
   description for link previews.

### Publish the tab as CSV

In the sheet: **File → Share → Publish to web → the tab → CSV → Copy link**. It looks like:

```
https://docs.google.com/spreadsheets/d/<SHEET_ID>/gviz/tq?tqx=out:csv&sheet=Sheet1
```

Paste it into `CONFIG.SHEET_CSV_URL` in `app.js`. The tab must be published, or shared as
"anyone with the link can view", or the browser gets a sign-in page instead of CSV.

## The sheet: one column per category

The site reads the sheet exactly as it is written:

- **Row 1** is the category names: `Programming Languages`, `Backend Frameworks & Runtime`, …
  Each column becomes a section on the site, in the order it appears.
- **Rows 2 onwards** are the skills in that category, in the order they are written. Each cell is
  one skill. A skill that appears in two columns is one page, listed in both.
- Nothing else is needed. No track column, no week numbers, no hidden columns.

Adding a skill to a column is enough to make it appear on the site. It shows as **no page yet**
in the contents list until the writing exists, and the coverage line at the top counts it, so a
missing page is visible rather than something you have to hunt for.

## Adding the writing for a new skill

1. Add the cell in the sheet.
2. In `content/part1.py` … `part5.py`, add one entry with the slug of the skill name
   (`C#` is `c-sharp`, `.NET` is `dot-net`, `Google Pub/Sub` is `google-pubsub`):

```python
s("sql",
  learn="Tables, joins, indexes, transactions.",
  matters="Why it still matters when a tool writes the boilerplate.",
  reads=[("PostgreSQL tutorial", "https://www.postgresql.org/docs/current/tutorial.html")],
  sd="The system design idea behind it.",
  build="The smallest thing to build that proves you have it.",
  edge="What a prompt cannot do for you, even now.")
```

3. Run `python3 scripts/build_pages.py`, commit, push. CI rebuilds and deploys.

A thin skill gets a short page. Leave `reads`, `sd` or `edge` empty and that block does not
render; nothing is padded to match a fatter skill.

## The six-stage path

`content/spine.py` holds the order the site argues for: six stages, each with one line of why it
sits where it does, and the categories it draws from. The sheet decides what is covered; this
decides what order a beginner meets it in.

## Deploy

GitHub Pages from `main` via `.github/workflows/static.yml`, which runs `scripts/build_pages.py`
before publishing. A push is a deploy.
