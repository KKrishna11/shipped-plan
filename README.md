# Shipped — a six-month plan where every week ends in something you deploy

A working prototype, plain HTML/CSS/JS, no build step, phone first. Pick a role, open the
six-month plan, open a week, tick the tasks, watch the progress move, and open the portfolio
page that the finished weeks build.

## Run it

Open `index.html` in a browser, or serve the folder:

```
python3 -m http.server 8000
```

## Where the data comes from

The whole curriculum is one table. It reaches the site one of two ways, in this order:

1. **A published Google Sheet tab as CSV.** Put the CSV link in `CONFIG.SHEET_CSV_URL` at the
   top of `app.js`. If the fetch works, the site uses the sheet and nothing else.
2. **The bundled copy.** If that URL is empty or the fetch fails, the site falls back to
   `data/plan.js` (generated from `data/plan.csv`). Same rows, no network.

So he can edit the sheet, publish the tab, and the site follows on the next load. `data/plan.csv`
is the editable local copy; `data/plan.js` is what the browser actually reads when there is no
sheet URL.

### Publish the tab as CSV

In the sheet: **File → Share → Publish to web → select the tab → CSV → Copy link**. The link
looks like:

```
https://docs.google.com/spreadsheets/d/<SHEET_ID>/gviz/tq?tqx=out:csv&sheet=Plan
```

Paste it into `CONFIG.SHEET_CSV_URL` in `app.js` and redeploy. The tab must be published (or
shared as "anyone with the link can view"), otherwise the browser gets a sign-in page instead
of CSV.

## The sheet: 15 columns, one header row

One row per **track**, one row per **month**, one row per **skill**, one row per **week**. The
`Type` column says which kind of row it is. Every row uses the same columns; a cell that does
not apply stays empty.

| # | Column | What goes in it |
|---|--------|-----------------|
| A | `Type` | `Track`, `Month`, `Topic` or `Week`. Lower case is fine. |
| B | `Track` | The role this row belongs to, spelled the same on every row: `Full Stack Developer`. |
| C | `Order` | 1, 2, 3… the order rows of that type appear. |
| D | `Name` | Track: the role name. Month: the month's theme, e.g. `The web, without the magic`. Topic: the skill name, e.g. `JavaScript core`. Week: the week's title. |
| E | `Month` | 1 to 6. On a week row, which month it belongs to. |
| F | `Week` | Week number 1–26 on a week row. On a topic row, the weeks it covers: `1` or `2-3`. On a month row, the month number. |
| G | `Topic` | On a week row only: the skill name, spelled exactly as the topic row's `Name`. This is how a week finds its five parts. |
| H | `Learn` | Topic: what to learn, one sentence. Track: the one-line promise. |
| I | `Matters` | Topic: the things that actually matter, the opinionated bit. Track: who the track is for. |
| J | `Read` | Topic: the blogs. One per line, or separated by `|`. Each entry is a title, a dash, then the link. Empty is fine. |
| K | `System design` | Topic: the system design idea behind the skill. Empty is fine. |
| L | `Build` | Topic: the project the student builds to finish the skill. |
| M | `Tasks` | Week: the week's tasks, separated by `|`. Three is the sweet spot. |
| N | `Deliverable` | Week: what exists at the end of the week, in one line. This is what the portfolio shows. |
| O | `Hours` | Week or track: hours a week. |

A skill with no blog and no system design piece is not a different layout: leave `Read` and
`System design` empty and those two blocks simply do not render.

### The five parts of every skill

Every `Topic` row carries the same five fields, in this order: `Learn` (concepts), `Matters`
(the important things), `Read` (the blogs), `System design`, `Build` (the project). The six
month plan is a chain of those nodes, so a week screen always reads top to bottom: learn it,
know what matters, read it, see the system, build it.

## Deploy

GitHub Pages, branch `main`, folder `/`. Every file is static, so a push is a deploy.
