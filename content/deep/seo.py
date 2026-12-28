# -*- coding: utf-8 -*-
"""Deep page: SEO."""

from diagrams import chain, steps

PAGE = {
 'title': 'SEO',
 'standfirst': 'Search engine optimisation is usually sold as a content job and it is mostly an engineering one. Google has to be able to fetch your page, render it, decide what it is about, and keep it in an index that is rebuilt constantly. Every one of those steps can fail silently: the page returns 200 and is empty, the canonical points at a redirect, the structured data promises a price you no longer charge. This page is about making those failures visible and fixing the system that causes them.',
 'what': {
  'plain': 'SEO is the work of making a site crawlable, renderable, indexable and worth ranking for the queries its customers type. The content part is real, but it only pays when four mechanical things are true: the crawler can fetch the URL without being blocked, it can see the same content a person sees, the page declares one canonical address for itself, and its structured data and speed do not work against it. Everything else is measurement, because Google tells you what it did with your URLs if you ask.',
  'picture': 'A shop rewrites its catalogue as a single page app. The pages look perfect in a browser, the marketing team ships forty new product descriptions, and six weeks later organic traffic is down 62 percent. Nothing errored. The server returned 200 for every product URL with an empty div and a script tag, the crawler rendered some of them and gave up on others, and the URLs that did get indexed had the same title on every page because the title was set after hydration.',
  'aside': 'In an interview this is a systems question wearing a marketing hat: what does a crawler see, what does it do with what it sees, and how would you know. The answer that lands names the fetch, the render, the index and the report, in that order, because that is the order in which things break.',
 },
 'why': {
  'problem': 'SEO failures are silent by construction. A broken checkout pages the on-call engineer within a minute. A page that returns 200 but renders nothing pages nobody, because every monitor you have is checking the status code. The damage shows up three to eight weeks later as a traffic decline, by which point the cause is several releases old and the data you need to find it has rotated out of your logs.',
  'before': 'Before rendering was a client side concern, SEO was mostly a template problem: one title tag, one h1, a sitemap, and a canonical on the paginated pages. The crawler got HTML and everything it needed was in the HTML. The shift to JavaScript rendering moved the entire content of the page behind an execution step, and with it moved the failure modes: the crawler now has a render queue, a budget for how much it will execute, and a real chance of seeing a page that is technically fine and practically blank.',
  'aside': 'There is a second reason this belongs on an engineering page. The levers with the largest effect are almost never content: they are a rendering change, a canonical rule, a robots directive, a cache header, and a structured data template. Each one is a code change that a content team cannot make and an engineer will not make unless they can see the effect, which is why the measurement half of this page matters as much as the fixes.',
 },
 'concepts': [
  {'name': 'What search engines actually do',
   'body': 'Four steps, in order, and each one has its own failure. Crawling is a fetch: a bot requests a URL, and it will not fetch what robots.txt disallows, what returns a 4xx or 5xx, or what it has been told is a duplicate of something else. Rendering is an execution step: for pages whose content arrives by JavaScript, the crawler puts the URL in a render queue, runs it in a headless browser, and indexes the result, which is why a page can be fetched successfully and still be indexed as empty. Indexing is a decision: the content is parsed, deduplicated against other URLs, canonicalised, and stored, and a page can be dropped from the index for being a near duplicate of another page. Ranking is a separate process that happens at query time over whatever is in the index. The practical consequence is that these steps are ordered, and a fix only works if it is applied to the step that is failing. If your pages are blocked in robots.txt, no amount of content will help. If your pages are indexed as empty, the problem is rendering and no canonical change will help. When traffic falls, the first question is which step broke, and the answer comes from the reports: crawl stats for fetching, URL inspection with a rendered screenshot for rendering, the pages report for indexing, and query data for ranking. Engineers who skip straight to ranking are guessing.',
   'code': '''# ask the site what a crawler sees, in the order a crawler sees it
curl -sI -A "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" \\
  https://shop.example.com/products/linen-shirt | head -5
# HTTP/2 200, content-type: text/html, cache-control: public, max-age=600

curl -s -A "Googlebot" https://shop.example.com/products/linen-shirt \\
  | python3 -c "import sys,re;h=sys.stdin.read();print('bytes',len(h));print('title',re.findall(r'<title>(.*?)</title>',h)[:1]);print('text',len(re.sub(r'<[^>]+>','',h).split()))"
# bytes 1840, title ['Linen shirt | Shop'], text 12   <- fetched fine, nothing to index

# and compare with what a browser gets after rendering
# (URL Inspection in Search Console shows the rendered HTML and a screenshot)''',
   'lang': 'bash'},
  {'name': 'Crawl budget and robots',
   'body': 'Crawl budget is the number of URLs a search engine will fetch from your site in a period, and for most sites it is generous enough to ignore. For a large site it is not, and the way you lose it is by giving the crawler millions of URLs that do not deserve to exist: filter combinations, sort parameters, session ids, calendar pages with no content. The rule of thumb is that crawl budget is only a real constraint when your site has more than a few hundred thousand URLs or a large share of them are slow, and in both cases the fix is to reduce the number of URLs, not to ask for more crawling. robots.txt is the blunt instrument: a disallow stops the fetch entirely, which means the page cannot be indexed at all, which is exactly what you want for a cart or a search results page and exactly what you do not want for a product page. The mistake that costs the most is blocking CSS and JavaScript in robots.txt to save crawl budget, because the crawler then renders a page without styles or scripts and sees something close to nothing. The second is a stale sitemap: a sitemap that lists URLs which redirect, 404, or are blocked trains the crawler to distrust the file. Keep the sitemap generated from the same source of truth as the canonical tags, so the two cannot disagree, and keep its lastmod honest, because a lastmod that changes on every deploy teaches the crawler to ignore it.',
   'code': '''# robots.txt: allow the crawl, block the things that should never be indexed
ROBOTS = """User-agent: *
Disallow: /cart
Disallow: /checkout
Disallow: /account
Disallow: /*?sort=
Disallow: /*?filter=
Allow: /products/
Allow: /_next/static/
Sitemap: https://shop.example.com/sitemap.xml"""

# never block the asset paths: the render needs them, and a blocked script is an empty page

# the sitemap is generated from the canonical set, not from the database
def sitemap_urls(products):
    for p in products:
        if p.status != "active" or p.canonical != f"/products/{p.slug}":
            continue                      # only the URL that declares itself canonical
        yield {"loc": f"https://shop.example.com/products/{p.slug}",
               "lastmod": p.content_updated_at.date().isoformat()}''',
   'lang': 'python'},
  {'name': 'Rendering: server side or client side',
   'body': 'The single decision with the largest SEO consequence in a modern web stack is what the server returns before any JavaScript runs. A client side rendered page returns a shell, and the content arrives after the crawler executes the bundle, which works but adds a queue, a dependency on your scripts being reachable, and a failure mode where the rendered result differs from what a person sees. Server side rendering returns the content in the HTML, and the crawler sees it on the first fetch with no execution at all. Static generation is the same thing with the HTML built ahead of time. The distinction that matters for links is even simpler: navigation must be real anchors with href attributes. A div with an onClick handler is not a link to a crawler, so a single page app whose menu is divs has a link graph with one node in it, and everything behind that menu is discovered only through the sitemap. Titles, canonicals and meta robots have to be in the server response too, because a title set in a useEffect arrives after the crawler has already decided what the page is about. If you cannot move to server rendering, the fallback is prerendering the routes that matter, which is a cache in front of a browser, and it has to be invalidated when content changes or it will serve last month to the crawler. Test the result, not the intention: fetch the URL with a crawler user agent and read the HTML.',
   'code': '''// the difference, in one line each
// client rendered: the crawler gets this
<div id="root"></div><script src="/app.js"></script>

// server rendered: the crawler gets the product, the title and the canonical
<title>Linen shirt | Shop</title>
<link rel="canonical" href="https://shop.example.com/products/linen-shirt" />
<h1>Linen shirt</h1><p class="price">1,890</p>

// and navigation that a crawler can follow
<a href="/products/linen-shirt">Linen shirt</a>        // yes
<div onClick={() => push('/products/linen-shirt')}>    // invisible''',
   'lang': 'html'},
  {'name': 'Canonical, duplicate and pagination',
   'body': 'A canonical tag is a statement of intent: of these near identical URLs, this one is the page. It is a hint, not a directive, and search engines will sometimes disagree with you when the evidence points elsewhere, which is why the other signals have to agree with it. The signals are the canonical tag, the internal links, the sitemap and the redirects. If your menu links to the version with a tracking parameter and the canonical says the clean URL, you have told the crawler two things, and it will pick one on its own. Duplicates come from four places in practice: host and protocol variants, trailing slashes, case, and parameters. Each has one correct answer, and the answer belongs in middleware rather than in templates, because templates are where rules drift apart. Pagination is the case that people get wrong most often: page two of a listing is not a duplicate of page one, it is a different set of items, and marking it canonical to page one removes those items from discovery. Faceted navigation is the expensive version of the same problem, because filters multiply URLs faster than content, and the usual resolution is to allow the facets that have search demand, canonicalise the rest to the base category, and never let the crawler walk the whole combination space. Decide the rule once, write it in code, and test it with a script that fetches a sample of URLs and asserts the canonical, the status and the robots directive.',
   'code': '''// one middleware decides the address, so no template can disagree
function canonicalFor(req) {
  const url = new URL(req.originalUrl, "https://shop.example.com");
  url.protocol = "https:";                       // one scheme
  url.host = "shop.example.com";                 // one host, no www
  url.search = "";                               // no tracking, no sort
  if (url.pathname.length > 1 && url.pathname.endsWith("/")) url.pathname = url.pathname.slice(0, -1);
  return url.toString();
}

// and the test that keeps it true
for (const path of ["/products/Linen-Shirt/", "/products/linen-shirt?utm_source=x", "/products/linen-shirt"]) {
  const html = await get(path);
  assert.match(html, /rel="canonical" href="https:\\/\\/shop\\.example\\.com\\/products\\/linen-shirt"/);
}''',
   'lang': 'js'},
  {'name': 'Structured data and rich results',
   'body': 'Structured data is machine readable claims about the page, written as JSON-LD and read by search engines to decide whether a result can show a price, a rating, availability or an event date. It is not a ranking factor in the simple sense, and treating it as one leads to stuffing. What it does is change how the result looks, which changes the click through rate on the queries where it appears. The rules that matter are that the claims must match the page and must stay true: a Product block with an offer price that does not match the visible price gets the rich result removed and can affect the whole site over time, and an availability claim of in stock on something you cannot ship is worse than no markup at all. Generate it from the same data the page renders from, in the same request, so a price change cannot leave the markup behind. Then validate it: the Rich Results test for the shape, Search Console for the aggregate, because the report tells you which item types are failing across the site rather than one URL at a time. The types worth the effort are Product with offers, BreadcrumbList, Article, FAQPage where the content really is a FAQ, and Organization on the home page. The types to avoid are the ones you cannot keep accurate, and any markup that describes content the user cannot see on the page, which is the definition of the thing the guidelines call spam.',
   'code': '''// generated in the same render as the page, from the same object
function productJsonLd(p) {
  return {
    "@context": "https://schema.org",
    "@type": "Product",
    name: p.title,
    sku: p.sku,
    image: [p.imageUrl],
    offers: {
      "@type": "Offer",
      priceCurrency: p.currency,          // "INR"
      price: (p.pricePaise / 100).toFixed(2),
      availability: p.inStock ? "https://schema.org/InStock" : "https://schema.org/OutOfStock",
      url: `https://shop.example.com/products/${p.slug}`,
    },
  };
}
// <script type="application/ld+json">${JSON.stringify(productJsonLd(p))}</script>
// and a test: the price in the markup equals the price in the HTML equals the price in the database''',
   'lang': 'js'},
  {'name': 'Core Web Vitals as a ranking input',
   'body': 'The vitals are three numbers about how the page feels: Largest Contentful Paint, which is when the main content appears, Interaction to Next Paint, which is how long the page takes to respond when someone taps something, and Cumulative Layout Shift, which is how much the page moves while it loads. They are measured in the field, from real visitors, not in a lab, which is why a perfect Lighthouse score and a failing field report can both be true: Lighthouse runs on one fast machine with a warm cache, and your field data is the median of your customers on mid range phones on mobile networks. The engineering fixes are boring and effective: serve the hero image in the right size and format and preload it, stop loading fonts that block text, defer third party scripts, reserve space for anything that loads late so nothing jumps, and keep the main thread free during the first interaction. The measurement has to be your own, because the field data in Search Console lags by a month and gives you a distribution, not a diagnosis. Collect the three vitals from real sessions with the PerformanceObserver API, send them with the page type and the connection type, and read the seventy fifth percentile per template. Then fix the template with the worst number, not the page you happen to be looking at.',
   'code': '''// field vitals from real sessions, attributed to a page template
const templateOf = (path) => path
  .replace(/\/products\/[^/]+$/, "/products/:slug")
  .replace(/\/blog\/[^/]+$/, "/blog/:slug");

function reportVitals() {
  const send = (name, value) =>
    navigator.sendBeacon("/vitals", JSON.stringify({ name, value, path: templateOf(location.pathname) }));
  new PerformanceObserver((l) => { for (const e of l.getEntries()) send("LCP", e.startTime); })
    .observe({ type: "largest-contentful-paint", buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) send("CLS", e.value); })
    .observe({ type: "layout-shift", buffered: true });
  new PerformanceObserver((l) => { for (const e of l.getEntries()) send("INP", e.duration); })
    .observe({ type: "event", buffered: true });
}

// and the query that decides, run per template rather than per URL:
// SELECT path, percentile_cont(0.75) WITHIN GROUP (ORDER BY value) AS p75
// FROM vitals WHERE name = 'LCP' AND ts >= :from_ts GROUP BY path ORDER BY p75 DESC;''',
   'lang': 'js'},
  {'name': 'Internal linking and information architecture',
   'body': 'Internal links do three jobs: they let the crawler discover pages, they pass a signal about what a page is about through the anchor text, and they tell a person where they are. A site whose navigation is generated from the same component on every page has a link graph that is a star, with everything one click from the home page and nothing connected to anything else, and the pages that matter most for search are the ones nobody links to in prose. The practical work is to build the link graph from your own HTML and look at it: depth from the home page, inbound internal links per page, and orphan pages that no internal link points at. Orphans are the cheapest win available, because a page that only appears in the sitemap is a page the crawler treats as low priority. Anchor text should describe the destination, and it should vary naturally, because a thousand identical anchors reading click here is a signal that there is nothing to say about the page. Depth matters more than most people think: a product four clicks from the home page gets crawled less often and ranks worse than the same product at two clicks, and the fix is usually a category page that links its children properly rather than a new module. The other half is the shape: category pages that link their products, products that link back to the category and to related products, and a breadcrumb trail that matches the BreadcrumbList markup you emit.',
   'code': '''# crawl your own site and read the graph, rather than guessing at it
import asyncio, re, aiohttp
from collections import defaultdict, deque
from urllib.parse import urljoin, urlparse

HOST = "shop.example.com"

def normalize(base, href):
    url = urljoin(base, href).split("#")[0]
    return url.rstrip("/") or url

def same_host(url):
    return urlparse(url).netloc == HOST

async def crawl(start, limit=500):
    seen, edges = {start}, defaultdict(set)
    q = deque([(start, 0)])
    async with aiohttp.ClientSession() as s:
        while q and len(seen) < limit:
            url, depth = q.popleft()
            async with s.get(url, timeout=10) as r:
                html = await r.text()
            for href in re.findall(r'<a[^>]+href="([^"]+)"', html):
                target = normalize(url, href)
                if same_host(target) and target not in seen:
                    seen.add(target); edges[url].add(target); q.append((target, depth + 1))
    return edges

edges = asyncio.run(crawl("https://shop.example.com/"))
inbound = defaultdict(int)
for src, targets in edges.items():
    for t in targets: inbound[t] += 1
orphans = [u for u in edges if inbound[u] == 0 and u != "https://shop.example.com/"]
print(len(edges), "pages crawled,", len(orphans), "orphans")''',
   'lang': 'python'},
  {'name': 'Measuring SEO: the query funnel',
   'body': 'Search Console is the only place that tells you what happened between a query and a click, and most teams read three of its numbers and stop. The four that matter are impressions, clicks, click through rate and average position, and they only mean something together. Impressions rising with position flat means you are being considered for more queries, which is usually a content or indexation gain. Impressions flat with clicks falling means your snippet lost to a competitor or a rich result, which is a title and description problem. Position improving with clicks flat means you moved from page two to page one for queries nobody searches. Pull the data through the API into your own warehouse, join it to revenue by landing page, and the picture changes from traffic to money: a page with 40,000 impressions, a 1.2 percent click rate and no revenue is a page that ranks for the wrong thing, and a page with 2,000 impressions and a 9 percent click rate may be the most valuable page you have. Add the log file when you need to know what the crawler did rather than what it reported, and remember the lag: the API gives you about sixteen months, the field data lags, and a change you ship today shows up in a fortnight if you are lucky.',
   'code': '''# Search Console API into your warehouse, joined to revenue
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from datetime import date, timedelta

sc = build("searchconsole", "v1", credentials=Credentials.from_authorized_user_file("gsc.json"))
rows = sc.searchanalytics().query(
    siteUrl="sc-domain:shop.example.com",
    body={"startDate": str(date.today() - timedelta(days=28)),
          "endDate": str(date.today() - timedelta(days=2)),
          "dimensions": ["page", "query"], "rowLimit": 25000},
).execute().get("rows", [])

for r in rows:
    page, query = r["keys"]
    print(page, query, r["impressions"], r["clicks"], round(r["ctr"], 3), round(r["position"], 1))

# and the join that turns it into money, run in the warehouse once the rows land:
# SELECT g.page, SUM(g.impressions) AS impressions, SUM(g.clicks) AS clicks,
#        SUM(o.revenue_paise) / 100.0 AS revenue
# FROM gsc_rows g LEFT JOIN orders o ON o.landing_page = g.page
# WHERE g.day >= :from_date GROUP BY g.page ORDER BY revenue DESC NULLS LAST;''',
   'lang': 'python'},
 ],
 'worked': [
  {'title': 'The catalogue that rendered to nothing',
   'problem': 'A furniture shop moves its catalogue from server templates to a React single page app. Six weeks later organic sessions are down 62 percent and revenue from organic is down 71 percent. Nothing alerts: every URL returns 200, the checkout is fine, and the pages look perfect in a browser. Work out where the traffic went and what to change.',
   'steps': [
    {'text': 'Fetch a product URL the way a crawler does, without executing anything, and look at how much text came back.',
     'code': '''curl -s -A "Googlebot" https://shop.example.com/products/oak-desk \\
  | python3 -c "import sys,re;h=sys.stdin.read();print('bytes',len(h));print('text words',len(re.sub(r'<[^>]+>',' ',h).split()))"
# bytes 2114, text words 9   -- the HTML contains a root div and a script''',
     'lang': 'bash'},
    {'text': 'Confirm it is a render problem rather than an index problem: the URLs are still in the index, with the same title on all of them.',
     'code': '''# Search Console, Pages report: 4,120 URLs indexed, all "Crawled - currently not indexed" rising
# URL Inspection on /products/oak-desk: "Crawled", rendered HTML shows <div id="root"></div>
# and the rendered screenshot is a white page with a spinner''',
     'lang': 'text'},
    {'text': 'Move the routes that matter to server rendering, with the title, the canonical and the product content in the first response.',
     'code': '''// next.js app router: the product page is a server component
export default async function Product({ params }) {
  const p = await getProduct(params.slug);        // fetched on the server
  return (<>
    <h1>{p.title}</h1>
    <p className="price">{formatMoney(p.pricePaise)}</p>
    <p>{p.description}</p>
  </>);
}
export async function generateMetadata({ params }) {
  const p = await getProduct(params.slug);
  return { title: `${p.title} | Shop`, alternates: { canonical: `/products/${p.slug}` } };
}''',
     'lang': 'js'},
    {'text': 'Prove it before shipping: assert on the raw HTML in CI, so the next refactor cannot quietly undo it.',
     'code': '''# in the deploy pipeline, against a preview build
assert_raw_html_has("/products/oak-desk", ['<h1>', 'rel="canonical"', 'application/ld+json'])
# and fail the build if the text word count of a product page drops below 150''',
     'lang': 'bash'},
   ],
   'final': 'Server rendering the product, category and article routes restored the content in the first response. Reindexing took nineteen days: indexed pages went from 4,120 with duplicate titles to 3,880 with unique titles, and organic sessions recovered to 84 percent of the old baseline in eight weeks and passed it in twelve. The pages that never recovered were the faceted filter URLs, which is the next worked example.'},
  {'title': 'The faceted navigation that ate the crawl budget',
   'problem': 'A marketplace with 90,000 products allows six filter dimensions with any combination of values, and the URL space is about 1.4 million addresses. The crawler spends its whole budget walking filter permutations, product pages are re-crawled every three weeks instead of every two days, and new products take a month to appear in search. Fix the crawl without losing the filter pages that actually earn traffic.',
   'steps': [
    {'text': 'Find out which filter URLs have search demand, because those are the only ones worth keeping crawlable. Search Console gives you the queries and the landing pages.',
     'code': '''-- pages receiving impressions, grouped by how many filters they carry
SELECT regexp_count(path, 'filter=') AS filter_count,
       COUNT(*) AS pages, SUM(impressions) AS impressions, SUM(clicks) AS clicks
FROM gsc_rows WHERE day >= :from_date GROUP BY 1 ORDER BY 1;
-- 0 filters: 12k pages, 4.1M impressions
-- 1 filter:  38k pages, 900k impressions
-- 2 filters: 210k pages, 120k impressions
-- 3+ filters: 640k pages, 4k impressions   <- almost all of the crawl, none of the value''',
     'lang': 'sql'},
    {'text': 'Allow one and two filter combinations that have demand, make everything deeper canonicalise to the nearest allowed combination, and keep the deep links out of the crawl with a nofollow on the filter controls.',
     'code': '''// the combinations that have search demand, measured from the query data
const DEMANDED = new Set(["colour=black", "colour=black,size=m", "size=m"]);
const baseCategory = (params) => `https://shop.example.com/c/${params.get("category")}`;

function facetPolicy(req) {
  const params = new URL(req.url, "https://shop.example.com").searchParams;
  const filters = params.getAll("filter");
  const key = filters.join(",");
  if (filters.length <= 2 && DEMANDED.has(key)) {
    return { canonical: `https://shop.example.com${req.url}`, robots: "index,follow" };
  }
  return { canonical: baseCategory(params), robots: "noindex,follow" };
}
// the filter UI links with rel="nofollow" so the crawler cannot walk the space''',
     'lang': 'js'},
    {'text': 'Check the result in crawl stats rather than in rankings: the share of fetches going to product pages should rise within two weeks.',
     'code': '''-- crawl stats from your own log, which is faster than waiting for the report
SELECT regexp_replace(path, '/[^/]+$', '/*') AS pattern,
       COUNT(*) AS fetches,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM cdn_logs WHERE ts >= :from_ts AND user_agent ILIKE '%googlebot%'
GROUP BY 1 ORDER BY fetches DESC LIMIT 10;''',
     'lang': 'sql'},
   ],
   'final': 'The crawlable URL space went from 1.4 million to 240,000. Product pages moved from a three week recrawl to a two day recrawl, new products appeared in the index in three days instead of a month, and organic revenue rose 22 percent with no content change at all. The filter pages that had demand kept their traffic because they were the ones left indexable.'},
  {'title': 'The canonical that pointed at a redirect',
   'problem': 'A retail site has four addresses for every product: with and without www, with and without a trailing slash, plus a tracking parameter added by the newsletter. Every template emits a canonical, and every template computes it from the request. Search Console shows 11,000 pages excluded as duplicates of a page that is itself excluded as a redirect, and rankings for the category pages are falling. Explain and fix.',
   'steps': [
    {'text': 'Enumerate what the templates actually emit for one product, by fetching each variant.',
     'code': '''for u in "https://shop.example.com/products/tee" "https://www.shop.example.com/products/tee" \\
         "https://shop.example.com/products/tee/" "https://shop.example.com/products/tee?utm_source=nl"; do
  printf "%s -> " "$u"
  curl -s -A Googlebot "$u" | grep -o 'rel="canonical" href="[^"]*"' | head -1
done
# the ?utm variant canonicals to itself, the www variant canonicals to the www host,
# and the trailing slash variant canonicals to a URL that 301s''',
     'lang': 'bash'},
    {'text': 'Make the address canonicalisation a redirect at the edge first, so only one address ever returns 200, and then let the template emit a canonical that cannot vary with the request.',
     'code': '''# nginx: one host, one scheme, no trailing slash, no tracking params in the canonical space
server {
  listen 80; server_name shop.example.com www.shop.example.com;
  return 301 https://shop.example.com$request_uri;
}
server {
  listen 443 ssl; server_name www.shop.example.com;
  return 301 https://shop.example.com$request_uri;
}
# in the app: canonical built from the route, never from req.url
canonical = `https://shop.example.com${routePath}`;''',
     'lang': 'bash'},
    {'text': 'Add a check to the release pipeline that asserts, for a sample of 200 URLs, that the canonical is absolute, is not the current URL after a redirect, and returns 200 on a fetch.',
     'code': '''import re, urllib.request

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Googlebot"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace")

def parse_canonical(html):
    m = re.search(r'<link[^>]+rel="canonical"[^>]+href="([^"]+)"', html)
    return m.group(1) if m else None

def head_status(url):
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code

SITEMAP = ["https://shop.example.com/products/tee",
           "https://shop.example.com/products/linen-shirt"]

for url in SITEMAP:                               # 200 URLs in a real run
    canon = parse_canonical(fetch(url))
    assert canon and canon.startswith("https://shop.example.com"), url
    assert head_status(canon) == 200, f"{url} canonicals to {canon}, which does not return 200"''',
     'lang': 'python'},
   ],
   'final': 'One address per product returned 200 after the edge redirects, and the canonical stopped varying with the request. The duplicate cluster collapsed from 11,000 pages to 40 within three crawl cycles, and the category pages recovered their rankings in about six weeks. The lesson is that a canonical computed from the request is a canonical that disagrees with itself.'},
  {'title': 'The price in the markup that nobody charged',
   'problem': 'A shop adds Product structured data generated from a cached catalogue snapshot that refreshes every six hours. A flash sale changes prices in the database, the page renders the sale price, the markup still carries the old one. Rich results for the whole site disappear within a week and the shopping feed starts rejecting items. Diagnose it and stop it happening again.',
   'steps': [
    {'text': 'Reproduce the mismatch on one product during a sale and compare the three sources of truth: the rendered page, the JSON-LD, and the database.',
     'code': '''curl -s -A Googlebot https://shop.example.com/products/desk-lamp \\
  | grep -oE '(class="price">[^<]*|"price":"[0-9.]+")'
# class="price">1,290"  and  "price":"1,690"   <- two snapshots, taken hours apart''',
     'lang': 'bash'},
    {'text': 'Generate the markup in the same render as the price, from the same object, and delete the cached copy that fed it.',
     'code': '''// one read, one object, both outputs
const p = await getProduct(slug);           // no cache layer in between
const ld = productJsonLd(p);                // price comes from p, not from a snapshot
return render({ priceHtml: formatMoney(p.pricePaise), jsonLd: ld });''',
     'lang': 'js'},
    {'text': 'Add the invariant to the test suite and to a daily production check, because this class of bug comes back with every caching change.',
     'code': '''-- daily check: any product where markup price differs from page price
SELECT p.sku, p.page_price, p.ld_price
FROM product_price_snapshots p
WHERE p.snapshot_date = CURRENT_DATE AND p.page_price <> p.ld_price;''',
     'lang': 'sql'},
   ],
   'final': 'Rich results returned for 94 percent of eligible products within three weeks and the shopping feed errors cleared. The standing fix was structural: the structured data is generated inside the page render, a daily query asserts page price equals markup price across the catalogue, and any mismatch pages the catalogue team rather than waiting for Search Console to notice.'},
 ],
 'mistakes': [
  {'title': 'Blocking CSS and JavaScript in robots.txt to save crawl budget',
   'wrong': 'A disallow on /_next/ and /static/ looks like a tidy way to stop the crawler wasting fetches on assets. The crawler then renders the page without its styles or scripts, sees an unstyled shell with no content, and indexes that.',
   'right': 'Block only URLs that should never be indexed, such as carts, checkout, account pages and parameter permutations, and always allow the asset paths the render depends on.',
   'why': 'The render uses the same assets a browser does, so blocking them changes what the crawler sees rather than how much it fetches. You catch it by fetching a page with a crawler user agent and comparing the rendered result to what a person sees.'},
  {'title': 'Reporting ranking position as the health of SEO',
   'wrong': 'The monthly report shows average position improving from 14.2 to 11.8 and everyone relaxes. Impressions halved in the same period because the site lost indexation on a whole template, and the surviving queries rank better because they are the easy ones.',
   'right': 'Report impressions, clicks, click through rate and position together, per template, and join clicks to revenue by landing page so a page that ranks well for the wrong query is visible.',
   'why': 'Average position is a ratio over whatever set of queries you still appear for, so it improves when you disappear from the hard ones. The check is to read the four numbers as a row and look for the pair that moved in opposite directions.'},
  {'title': 'Computing the canonical from the request',
   'wrong': 'The template builds the canonical from req.url, so the www host, the trailing slash and the newsletter tracking parameter each canonicalise to themselves. The site now tells the crawler that four addresses are four different pages.',
   'right': 'Redirect every variant to one address at the edge, then build the canonical from the route definition rather than from the request, and assert in CI that the canonical is absolute and returns 200.',
   'why': 'A canonical that varies with the request cannot consolidate anything, and one that points at a redirect is a dead end for the crawler. You catch it by fetching each variant of one URL and printing the canonical, which takes ten seconds and is almost never done.'},
  {'title': 'Maintaining structured data from a separate cache or job',
   'wrong': 'A nightly job writes the JSON-LD into a template cache, and a flash sale changes prices in the database six hours before the markup catches up. The rich result is withdrawn and the shopping feed rejects the items.',
   'right': 'Generate the markup inside the page render from the same object the page renders, and add a daily query that asserts page price equals markup price across the catalogue.',
   'why': 'Any copy of the truth is a future mismatch, and the penalty lands on the whole site rather than the one product. The check is a three column comparison of database, rendered page and markup, run on a sample every day.'},
  {'title': 'Treating the sitemap as a fix for orphan pages',
   'wrong': 'Pages nobody links to are added to the sitemap and considered handled. The crawler treats a sitemap URL with no internal links as low priority, crawls it rarely, and the page sits unindexed for months while the team insists it is submitted.',
   'right': 'Fix the link graph: link the pages from a category, a hub or related content, keep the sitemap generated from the canonical set, and audit for orphans by crawling your own HTML and counting inbound internal links.',
   'why': 'A sitemap is a discovery hint, not a substitute for the site structure that tells a crawler what matters. You catch it by building the internal link graph and listing pages with zero inbound internal links, which is a script, not an opinion.'},
 ],
 'interview': [
  {'q': 'Walk me through what happens between a URL and a search result.',
   'a': 'Four steps. The crawler fetches the URL, subject to robots.txt, status codes and what it already knows. If the content depends on JavaScript, the URL goes to a render queue and is executed in a headless browser, and that rendered result is what gets indexed. Indexing parses the content, deduplicates and canonicalises it against other URLs, and decides whether to keep it. Ranking happens later, at query time, over whatever is in the index. Each step has its own report, which is how you tell which one broke.'},
  {'q': 'Organic traffic dropped 40 percent overnight. What is the first thing you check?',
   'a': 'Whether the pages are still fetchable and indexable before I look at rankings: a robots.txt change, a deploy that added a noindex header, a redirect rule, or a 5xx from an origin. Those are the causes that can act overnight. Then I compare the Pages report and crawl stats against last week, and check whether the drop is one template or the whole site. A ranking-driven drop is usually gradual and template specific, not overnight and uniform.'},
  {'q': 'When is crawl budget a real constraint and what do you do about it?',
   'a': 'It is real when the URL count is large, hundreds of thousands or more, or when a big share of URLs are slow or error. The fix is to reduce the number of URLs that deserve crawling: block or canonicalise parameter permutations, noindex thin filter combinations, remove session ids from URLs, and keep the sitemap generated from the canonical set. Asking for more crawling is not a lever you have.'},
  {'q': 'How would you decide between server rendering and client rendering for a catalogue?',
   'a': 'If search traffic matters for those pages, server render or statically generate them, because the content, the title, the canonical and the structured data all need to be in the first response. Client rendering is fine for pages behind a login or pages that do not need to be found. If a full move is too large, prerender the routes that matter with a cache that is invalidated on content change, and verify by fetching with a crawler user agent and reading the HTML.'},
  {'q': 'Two URLs serve the same product. How do you consolidate them?',
   'a': 'Pick one address, redirect the others to it at the edge, make internal links point at it, and emit a canonical from the route rather than from the request. Then check that the canonical target returns 200 and is not itself a redirect. The signals have to agree, because a canonical that contradicts the internal links is a hint the crawler may ignore.'},
  {'q': 'Design the structured data layer for a marketplace with third party sellers.',
   'a': 'Product with offers per seller, generated in the render from the same object the page shows, with price, currency, availability and condition. Add BreadcrumbList and Organization. The hard part is accuracy at scale: a daily job compares markup price and availability against the rendered page and the database, and a mismatch opens a ticket against the seller feed rather than silently degrading the whole site.'},
  {'q': 'Largest Contentful Paint is 4.2 seconds at p75 on mobile. Where do you look?',
   'a': 'The hero image first: is it served at the display size, in a modern format, and preloaded, or is it discovered late by the CSS. Then render blocking resources, fonts that block text, and third party scripts in the head. I would look at field data split by template and connection type before touching anything, because the p75 for one template is often driven by one page type, and a lab score will not tell me which.'},
  {'q': 'A product page has 40,000 impressions, a 1.1 percent click rate and no revenue. What is your read?',
   'a': 'It ranks for queries it cannot satisfy, or the snippet is unattractive against the results around it. I would pull the queries from Search Console, look at whether they are informational queries landing on a transactional page, and check the title and description against the competitors for those queries. Then either change the page to answer the query or stop targeting it, because impressions without clicks are a signal mismatch rather than a traffic problem.'},
  {'q': 'How do you keep SEO from regressing when six teams ship to the same site?',
   'a': 'Make the invariants executable: a crawl in CI against a preview environment that asserts status, canonical, robots directives, presence of title and h1, and valid structured data on a sample of templates. Plus a daily production crawl that diffs against yesterday. The rules stop living in a document and start failing builds, which is the only kind of documentation that survives a release cadence.'},
  {'q': 'What does a sitemap actually do, and what does it not do?',
   'a': 'It tells a crawler which URLs exist and when they last changed, which helps discovery for new pages. It does not make a page rank, it does not override a canonical, and it does not compensate for having no internal links. A sitemap full of redirects and 404s trains the crawler to deprioritise the file, so it has to be generated from the same source of truth as the canonical tags.'},
 ],
 'practice': [
  {'task': 'Build a crawlability auditor for one site: fetch every URL in the sitemap, record the status, the canonical, the robots directive, the title, the h1 and the presence of JSON-LD, then report the pages that fail each rule and the ones that are canonicalised away from themselves.',
   'good': 'A report that names the failing URLs and the rule they broke, not a score. The good version runs against a preview build in CI so a pull request that adds a noindex header to a product template fails before it merges, and it flags canonical targets that redirect.'},
  {'task': 'Take a client rendered catalogue and make three routes server rendered: a product, a category and an article. Put the title, the canonical, the breadcrumb markup and the product JSON-LD in the first response, and keep the interactive parts hydrated on top.',
   'good': 'Fetching the URL with a crawler user agent returns the product name, price and description in the HTML, the canonical is absolute and returns 200, and the JSON-LD price equals the rendered price. The good version also has a test that fails if the text word count of a product page drops below a threshold.'},
  {'task': 'Build a search performance dashboard that pulls Search Console through the API, stores rows by page and query, and joins them to orders by landing page. Report impressions, clicks, click through rate, position and revenue per template, with the change against the previous period.',
   'good': 'The page shows a template with rising impressions and falling revenue, which is the pattern that matters, and the query level view shows which queries the money comes from. The good version stores the raw API response so a later change to the join does not need a re-pull, and it states the data lag on the page.'},
 ],
 'next': [
  ['Google Analytics', '/skill/google-analytics/'],
  ['Custom checkout flows', '/skill/custom-checkout-flows/'],
 ],
}

VIDEOS = {
 'What search engines actually do': {
  'id': 'JuK7NnfyEuc', 'title': 'How Google Search crawls pages',
  'channel': 'Google Search Central', 'length': '6:49', 'views': '150,218',
  'why': 'The crawler described by the people who run it, including how often it refetches and what makes it slow down. It is the first step of the four this concept walks through, and the most useful single video on the page.'},
 'Crawl budget and robots': {
  'id': 'IXNEVt9rZG8', 'title': 'How Robots.txt Works',
  'channel': 'Google Search Central', 'length': '5:55', 'views': '58,025',
  'why': 'Rules, wildcards and the difference between disallow and noindex, from the source. Short enough to watch twice, and it settles the mistake most teams make first: blocking the assets a render needs.'},
 'Rendering: server side or client side': {
  'id': 'LXF8bM4g-J4', 'title': 'How Google Search indexes JavaScript sites - JavaScript SEO',
  'channel': 'Google Search Central', 'length': '3:18', 'views': '85,580',
  'why': 'The render queue explained in three minutes, which is the mental model this concept needs before any framework choice. Old enough that the tooling names have moved on, and the queue itself has not.'},
 'Canonical, duplicate and pagination': {
  'id': '8j_hxBw5B4E', 'title': 'Canonical URLs: How Does Google Pick the One?',
  'channel': 'Google Search Central', 'length': '3:52', 'views': '151,008',
  'why': 'Says plainly that the canonical is a hint and lists the signals that compete with it, which is the part every canonical tutorial leaves out. Watch this before writing a canonical middleware.'},
 'Structured data and rich results': {
  'id': 'hUHjeDylhE8', 'title': 'Structured data for web developers',
  'channel': 'Google Search Central', 'length': '8:30', 'views': '83,381',
  'why': 'The developer view: JSON-LD, required properties, and what happens when the markup disagrees with the page. The longest video here and the one that pays for its length.'},
 'Core Web Vitals as a ranking input': {
  'id': 'M3lA6tJx-a4', 'title': 'Debugging Core Web Vitals with Chrome Devtools',
  'channel': 'Google Search Central', 'length': '4:00', 'views': '10,171',
  'why': 'Shows the DevTools panels that turn a bad LCP into a named cause rather than a number. Small audience for a Google video, and it is the practical half that the field data report cannot give you.'},
 'Internal linking and information architecture': {
  'id': 'kpz9-QZRYn8', 'title': 'How to use Internal Links to Boost Google Rankings',
  'channel': 'Ahrefs', 'length': '8:05', 'views': '78,172',
  'why': 'Covers anchor text, depth and the link graph with a crawler view, which is exactly the graph this concept asks you to build yourself. Agency framing, and the mechanics are sound.'},
 'Measuring SEO: the query funnel': {
  'id': 'ONr5Z7VhNFI', 'title': 'Intro to Google Search Console - Search Console Training',
  'channel': 'Google Search Central', 'length': '3:16', 'views': '894,862',
  'why': 'The tour of the reports this concept reads: performance, pages, URL inspection. Start here if you have never opened Search Console, then read the API section on this page to get the same numbers into your warehouse.'},
}

DIAGRAMS = {"concept": {
 'What search engines actually do': {
  'svg': chain([
   {"t": "Fetch", "s": "crawler requests the URL, subject to robots.txt", "f": "fails here: a disallow or a 5xx stops everything downstream"},
   {"t": "Render", "s": "JavaScript executed in a queue, days later", "f": "fails here: the render sees an empty root div and the bundle never arrives"},
   {"t": "Index", "s": "parse, deduplicate, canonicalise, store", "f": "fails here: the page is treated as a duplicate of another URL and dropped"},
   {"t": "Rank", "s": "query time scoring over the index", "f": "fails here: the page ranks for queries nobody searches"},
   {"t": "Report", "s": "crawl stats, pages, URL inspection, queries", "f": "fails here: nobody reads the report, so the break is found six weeks later"},
  ]),
  'caption': "One URL through four steps, and the report that tells you which step broke.",
  'steps': steps(
   ("Fetch", "requests the URL and follows the response, subject to robots.txt and the site's speed", "an HTML response or a status code", "a disallow, a redirect chain or a 5xx stops the URL here and nothing later can recover it"),
   ("Render", "executes the JavaScript in a queue that can be days behind, and captures the resulting DOM", "the rendered HTML that will be indexed", "the bundle is blocked, errors, or depends on a device API, and the rendered page is an empty shell"),
   ("Index", "parses the content, deduplicates against other URLs, honours or overrides the canonical, and stores the page", "an indexed document with one address", "near duplicate content or a self contradicting canonical means the page is stored as a copy of something else, or not at all"),
   ("Rank", "scores the stored document against a query at request time", "a position for a query", "the page is indexed but matches the wrong queries, so impressions are large and clicks are not"),
   ("Report", "surfaces what happened at each step through crawl stats, the pages report, URL inspection and query data", "the evidence that names the failing step", "nobody looks at the reports, so a rendering or indexation break is diagnosed as a ranking problem and the wrong fix ships"),
  ),
 },
 'Rendering: server side or client side': {
  'svg': chain([
   {"t": "Request", "s": "crawler or browser asks for the URL", "f": "fails here: the response is cached HTML from a build that predates the content"},
   {"t": "First response", "s": "HTML with content, title, canonical, JSON-LD", "f": "fails here: the HTML is a root div and a script tag"},
   {"t": "Execute", "s": "hydration takes over the DOM", "f": "fails here: hydration throws and the page stays as the server sent it"},
   {"t": "Content", "s": "product, price, links as anchors", "f": "fails here: navigation is divs with handlers, so the link graph has one node"},
   {"t": "Index", "s": "what the crawler stores", "f": "fails here: the stored page is the shell, and the title is the default one"},
  ]),
  'caption': "The same page seen through the response, the render and the index.",
  'steps': steps(
   ("Request", "arrives for a product URL, with a crawler or a person on the other end", "a request for one address", "the CDN serves HTML generated at the last build, so a price changed this morning is not in it"),
   ("First response", "carries the content, the title, the canonical and the structured data when the route is server rendered", "HTML a crawler can read with no execution", "the response is a shell, and everything the crawler needs is behind a script that has to be fetched and run"),
   ("Execute", "hydrates the markup so the page becomes interactive", "a live DOM that matches the server output", "hydration fails or renders different content, so the crawler and the person see two different pages"),
   ("Content", "renders prices and navigation, with real anchors carrying hrefs", "a link graph the crawler can walk", "navigation is implemented with click handlers, so every page behind the menu is reachable only through the sitemap"),
   ("Index", "stores whatever the last successful step produced", "one indexed document per address", "the shell is what gets stored, every page shares the default title, and the template quietly leaves the index"),
  ),
 },
}, "company": {
 'A marketplace and its faceted crawl budget': {
  'svg': chain([
   {"t": "Catalogue", "s": "90,000 products, six filter dimensions", "f": "fails here: every combination is a real URL with a 200"},
   {"t": "Filter links", "s": "rendered as crawlable anchors", "f": "fails here: the crawler walks the whole combination space"},
   {"t": "Robots and canonical", "s": "allow the demand, consolidate the rest", "f": "fails here: the canonical points at a page that redirects"},
   {"t": "Sitemap", "s": "generated from the canonical set", "f": "fails here: the sitemap lists filter permutations"},
   {"t": "Crawl stats", "s": "share of fetches by template", "f": "fails here: nobody reads it, so the shift goes unnoticed"},
  ]),
  'caption': "How a filter UI becomes a crawl problem, and the four places to stop it.",
  'steps': steps(
   ("Catalogue", "holds the products and the attributes that can be filtered", "90,000 products and six dimensions", "every filter combination is served as a 200 with its own URL, so the addressable space is 1.4 million pages"),
   ("Filter links", "render as anchors so people can share a filtered view", "a crawlable path through the filter space", "the crawler follows every link, so it spends its budget on permutations with no search demand and never reaches the new products"),
   ("Robots and canonical", "allow the combinations that have demand and canonicalise the rest to the base category", "a crawlable set that matches intent", "the canonical points at a URL that redirects, so the consolidation never happens and both addresses stay in the index"),
   ("Sitemap", "lists the canonical product and category URLs, generated from the same source as the canonical tag", "a file the crawler can trust", "the sitemap includes filter permutations and stale URLs, which teaches the crawler to deprioritise the file"),
   ("Crawl stats", "show the share of fetches by template so a shift is visible within days", "the evidence that the fix worked", "nobody reads crawl stats, so the budget stays on filters for months while the team blames content quality"),
  ),
 },
}}

COMPANY = [
 {'title': 'A marketplace and its faceted crawl budget',
  'context': 'A marketplace lists 90,000 products from 1,200 sellers, with six filter dimensions and a catalogue rendered by Next.js behind a CDN. About 40 percent of organic revenue comes from category pages, and new products are the growth engine. The crawl problem is structural: every filter combination is a valid URL, and the sitemap has grown to 1.4 million entries because it is generated from the database rather than from the canonical set. Their incidents are all one of three: a filter permutation set indexed, a canonical that points at a redirect, or a new product that takes a month to be found.',
  'flow': [
   {'step': 'Decide which filter combinations are allowed to be indexed, and derive everything else from that one function.',
    'code': '''const DEMANDED = new Set(["colour:black", "colour:white", "size:m", "material:oak"]);

function facetPolicy(pathname, params) {
  const filters = params.getAll("filter").sort();
  const allowed = filters.length <= 2 && filters.every(f => DEMANDED.has(f));
  return {
    robots: allowed ? "index,follow" : "noindex,follow",
    canonical: allowed ? absolute(pathname, filters) : baseCategory(pathname),
  };
}''',
    'lang': 'js'},
   {'step': 'Generate the sitemap from the canonical set, so the file and the canonical tags cannot disagree.',
    'code': '''SELECT CONCAT('https://shop.example.com', canonical_path) AS loc,
       DATE(content_updated_at) AS lastmod
FROM urls
WHERE status = 'active' AND indexable = 1
  AND canonical_path = self_path
ORDER BY content_updated_at DESC;''',
    'lang': 'sql'},
   {'step': 'Keep the crawler out of the combination space with nofollow on the filter controls, and keep product links plain.',
    'code': '''<a href="/c/sofas?filter=colour:black" rel="nofollow">Black</a>
<a href="/products/oak-desk">Oak desk</a>     <!-- plain, indexable, one canonical address -->''',
    'lang': 'html'},
   {'step': 'Watch the effect in your own CDN logs, because the Search Console crawl report lags by weeks.',
    'code': '''SELECT regexp_replace(path, '/[^/?]+$', '/*') AS template,
       COUNT(*) AS fetches,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM cdn_logs
WHERE ts >= now() - interval '7 days' AND user_agent ILIKE '%googlebot%'
GROUP BY 1 ORDER BY fetches DESC LIMIT 12;''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'The crawler spent 78 percent of its fetches on filter permutations, product pages were refetched every three weeks, and new listings took four to six weeks to appear in the index.',
    'why': 'The filter UI was built for people and every combination returned 200 with a self canonical, so the crawler treated 1.4 million permutations as first class pages. There was no policy function, so no page could say which combinations mattered.',
    'fix': 'One facet policy function decides indexability and canonical, applied in middleware and in the sitemap generator. The crawlable space went to 240,000 URLs, product recrawl dropped to two days, and new listings appeared in three days.'},
   {'what': 'Category pages lost rankings for six weeks because their canonical pointed at a URL that 301 redirected to itself with a trailing slash variant.',
    'why': 'The canonical was assembled from the request path, and the CDN rewrote trailing slashes after the app had rendered. The template and the edge disagreed about what the address was.',
    'fix': 'Slash normalisation moved to the edge as a redirect before the app ever sees the request, and the canonical is built from the route definition. A CI check fetches 200 sample URLs and asserts the canonical returns 200 with no redirect.'},
   {'what': 'The sitemap reached 1.4 million entries and 60 percent of them were redirects, noindex pages or duplicates, so the crawler began fetching only a fraction of what the file listed.',
    'why': 'The sitemap was generated straight from the products table, which knows nothing about canonicalisation or indexability, and its lastmod changed on every deploy so the crawler learned to ignore it.',
    'fix': 'The sitemap is generated from the same canonical set the middleware produces, capped at the indexable URLs, with lastmod from content_updated_at rather than deploy time. Its size dropped to 240,000 entries and fetch coverage rose sharply within two crawl cycles.'},
  ],
  'question': 'If your filter combinations outnumber your products a hundred to one, how do you decide which of them deserve to be indexable, and what evidence would you use rather than intuition?'},
 {'title': 'A retail brand and its JavaScript catalogue',
  'context': 'A clothing brand with 6,000 SKUs rebuilds its storefront as a React single page app on a CDN, with product data fetched client side from an API. The team ships faster, the pages feel instant for returning visitors, and organic revenue falls 71 percent in six weeks. There is no error, no alert and no incident. Their incidents are all one of three: a template that renders to a shell, a title that is the default on every page, or structured data that describes a price the customer never pays.',
  'flow': [
   {'step': 'Classify every route by whether it needs to be found, and render the ones that do on the server.',
    'code': '''export const dynamic = "force-static";     // category and product routes
export default async function Product({ params }) {
  const p = await getProduct(params.slug);
  return (<main><h1>{p.title}</h1><Price paise={p.pricePaise} /><p>{p.description}</p></main>);
}
export async function generateMetadata({ params }) {
  const p = await getProduct(params.slug);
  return { title: `${p.title} | Brand`, alternates: { canonical: `/products/${p.slug}` } };
}''',
    'lang': 'js'},
   {'step': 'Emit the structured data inside the same render, from the same object as the visible price.',
    'code': '''const ld = { "@context": "https://schema.org", "@type": "Product",
  name: p.title, sku: p.sku,
  offers: { "@type": "Offer", price: (p.pricePaise / 100).toFixed(2),
            priceCurrency: p.currency,
            availability: p.inStock ? "https://schema.org/InStock" : "https://schema.org/OutOfStock" } };
// rendered as <script type="application/ld+json"> in the same response''',
    'lang': 'js'},
   {'step': 'Assert the invariants in CI against a preview deploy, so the next refactor cannot undo the work silently.',
    'code': '''def test_product_pages_are_crawlable(base):
    html = get(f"{base}/products/linen-shirt", ua="Googlebot")
    assert "<h1>" in html
    assert 'rel="canonical"' in html
    assert "application/ld+json" in html
    assert words(strip_tags(html)) >= 150
    assert ld_price(html) == page_price(html)''',
    'lang': 'python'},
   {'step': 'Collect field vitals per template, because the rebuild also changed how fast the pages feel and speed is part of the same problem.',
    'code': '''SELECT template, COUNT(*) AS sessions,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY lcp_ms) AS lcp_p75,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY cls)    AS cls_p75
FROM vitals WHERE ts >= :from_ts GROUP BY template ORDER BY lcp_p75 DESC;''',
    'lang': 'sql'},
  ],
  'failures': [
   {'what': 'Product, category and article pages were indexed as empty shells with the site default title on every one, and organic revenue fell 71 percent in six weeks with no error anywhere.',
    'why': 'The app rendered entirely on the client and the content API was behind a token that the render queue could not obtain, so the rendered DOM was a spinner. Every monitor checked status codes, and every status code was 200.',
    'fix': 'Server rendering for the routes that need to be found, with content fetched on the server and the title and canonical in the first response. A CI assertion on the raw HTML replaced the status code check as the definition of a working page.'},
   {'what': 'Navigation was built from divs with click handlers, so the internal link graph collapsed to a single node and every product was reachable only through the sitemap.',
    'why': 'The component library used a styled div for anything clickable, and nobody had checked what the HTML actually contained. Discovery through the menu had worked in the old site and quietly stopped working in the new one.',
    'fix': 'Navigation and product cards use real anchors with hrefs, and a weekly crawl builds the internal link graph and reports pages with zero inbound internal links. Orphans went from 3,100 to under 40.'},
   {'what': 'Structured data carried a price from a six hour cache while a flash sale changed the visible price, rich results were withdrawn site wide, and the shopping feed started rejecting items.',
    'why': 'The markup was generated by a separate job writing into a template cache, which is a second copy of the truth with its own refresh schedule.',
    'fix': 'The JSON-LD is generated inside the page render from the same object as the price, and a daily query compares page price, markup price and database price, opening a ticket on any mismatch instead of waiting for Search Console to report it.'},
  ],
  'question': 'Your pages return 200 and look correct in a browser. What would you check, and with what command, to know whether a crawler sees the same page you do?'},
]

PROJECTS = [
 {'title': 'A crawlability auditor that runs in CI',
  'brief': 'Build a tool that takes a sitemap or a route list, fetches every URL as a crawler, and reports the status, canonical, robots directive, title, h1 and JSON-LD for each. Make it fail a build when a template regresses, and make the report name the URL and the rule rather than producing a score.',
  'time': '5 hours',
  'stack': 'Python 3.12 with httpx and selectolax, a preview deployment, GitHub Actions',
  'steps': [
   {'text': 'Fetch with a crawler user agent, no JavaScript, and record the raw HTML so the checks are on what the crawler gets.',
    'code': '''async def audit(urls):
    async with httpx.AsyncClient(follow_redirects=False, timeout=15) as c:
        for u in urls:
            r = await c.get(u, headers={"User-Agent": "Googlebot/2.1 (+http://www.google.com/bot.html)"})
            yield {"url": u, "status": r.status_code, "html": r.text}''',
    'lang': 'python'},
   {'text': 'Apply the rules and collect violations with the rule name, so a failure says what broke.',
    'code': '''RULES = [
    ("status-200", lambda p: p["status"] == 200),
    ("has-title", lambda p: bool(title(p["html"]))),
    ("canonical-absolute", lambda p: canonical(p["html"]).startswith("https://shop.example.com")),
    ("not-noindex", lambda p: "noindex" not in robots_meta(p["html"])),
    ("has-h1", lambda p: bool(h1(p["html"]))),
    ("jsonld-parses", lambda p: jsonld_ok(p["html"])),
]
violations = [{"url": p["url"], "rule": name} for p in pages for name, ok in RULES if not ok(p)]''',
    'lang': 'python'},
   {'text': 'Fail the build on any violation in the sampled templates, and print a table a person can act on.',
    'code': '''if violations:
    for v in violations[:50]:
        print(f"{v['url']}  FAILED  {v['rule']}")
    raise SystemExit(f"{len(violations)} crawl violations")''',
    'lang': 'python'},
  ],
  'done': [
   'A CLI that audits a sitemap or a route list and writes a machine readable report plus a readable table',
   'A GitHub Action that runs it against the preview URL of every pull request and fails on a violation',
   'A sample of at least 200 URLs covering every template, with the rules documented next to the code',
  ],
  'learn': 'The definition of a working page is not a 200. Writing the rules down as assertions is what stops a template from quietly leaving the index between releases.'},
 {'title': 'Server render three routes and keep the interactions',
  'brief': 'Take a client rendered storefront and move three routes to server rendering: a product, a category and an article. Put the title, canonical, breadcrumb markup and product JSON-LD in the first response, hydrate the interactive parts on top, and prove with a crawler user agent fetch that the content is there.',
  'time': '7 hours',
  'stack': 'Next.js 15 app router, a mock product API, Playwright for the browser checks',
  'steps': [
   {'text': 'Move the data fetch to the server for the three routes, and keep the interactive components as client components underneath.',
    'code': '''// app/products/[slug]/page.tsx  (server component)
import AddToCart from "./AddToCart";        // "use client"
export default async function Page({ params }) {
  const p = await getProduct(params.slug);
  return (<><h1>{p.title}</h1><p>{p.description}</p><AddToCart sku={p.sku} /></>);
}''',
    'lang': 'js'},
   {'text': 'Generate metadata and JSON-LD from the same object, in the same request.',
    'code': '''export async function generateMetadata({ params }) {
  const p = await getProduct(params.slug);
  return { title: `${p.title} | Shop`, alternates: { canonical: `/products/${p.slug}` } };
}
export default async function Page({ params }) {
  const p = await getProduct(params.slug);
  return (<><script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(ld(p)) }} /> ... </>);
}''',
    'lang': 'js'},
   {'text': 'Test with a raw fetch and with a browser, because the two can disagree and only one of them is what a crawler sees.',
    'code': '''curl -s -A Googlebot http://localhost:3000/products/linen-shirt | grep -c "<h1>"
npx playwright test  # hydration still works, add to cart still works''',
    'lang': 'bash'},
  ],
  'done': [
   'Three routes where the raw HTML contains the content, the title, the canonical and valid JSON-LD',
   'Interactive behaviour intact after hydration, verified in a browser test',
   'A CI check on the raw HTML that fails if any of the four elements disappears',
  ],
  'learn': 'Server rendering is not a framework setting, it is a property of the first response. The only proof is fetching the way a crawler fetches and reading what came back.'},
 {'title': 'A search performance warehouse with revenue attached',
  'brief': 'Pull Search Console through the API into a local warehouse, store rows by page and query with the raw response kept, then build a report that joins them to orders by landing page. Show impressions, clicks, click through rate, position and revenue per template with the change against the previous period.',
  'time': '5 hours',
  'stack': 'Python 3.12, DuckDB, the Search Console API, a static HTML report',
  'steps': [
   {'text': 'Pull the data with a fixed window and store the raw JSON before parsing it, so a later change to the join does not need a re-pull.',
    'code': '''resp = sc.searchanalytics().query(siteUrl=SITE, body={
    "startDate": str(start - timedelta(days=28)), "endDate": str(start - timedelta(days=2)),
    "dimensions": ["page", "query"], "rowLimit": 25000}).execute()
db.execute("INSERT INTO raw_gsc VALUES (?, ?, ?)", [str(start), SITE, json.dumps(resp)])''',
    'lang': 'python'},
   {'text': 'Build the join to orders by landing page, keeping pages with no revenue so the mismatch is visible.',
    'code': '''CREATE TABLE perf AS
SELECT r.page, r.query, SUM(r.impressions) AS impressions, SUM(r.clicks) AS clicks,
       ROUND(100.0 * SUM(r.clicks) / NULLIF(SUM(r.impressions), 0), 2) AS ctr,
       AVG(r.position) AS position, SUM(o.revenue_paise) / 100.0 AS revenue
FROM gsc_rows r LEFT JOIN orders o ON o.landing_page = r.page
GROUP BY 1, 2;''',
    'lang': 'sql'},
   {'text': 'Report per template with the period comparison, and put the data lag on the page so nobody reads the last two days as a trend.',
    'code': '''SELECT template,
       SUM(impressions) AS impressions,
       SUM(clicks) AS clicks,
       SUM(revenue) AS revenue,
       SUM(revenue) - LAG(SUM(revenue)) OVER (ORDER BY period) AS revenue_change
FROM perf_with_template GROUP BY template, period ORDER BY revenue DESC;''',
    'lang': 'sql'},
  ],
  'done': [
   'A warehouse table of page and query performance with the raw API response retained',
   'A report joining performance to revenue per template, with a period comparison and the data lag stated',
   'At least one finding written up: a template with rising impressions and falling revenue, or the reverse',
  ],
  'learn': 'Search Console tells you what happened between a query and a click. Revenue tells you whether it mattered. The join between them is the only report worth showing a business.'},
]

INTERVIEW_KINDS = [
 "fundamentals", "debugging", "practical", "system design", "practical",
 "system design", "debugging", "debugging", "practical", "fundamentals"]

PAGE["concepts"].extend([
 {"name": "Hreflang and international targeting",
  "body": "Hreflang tells a search engine which version of a page to serve to which language or country, and it only works as a set of mutual declarations. Every version lists every version, including itself, and each one carries the same set with the same codes. A page that points at its German sibling while the German page points at nothing is a broken annotation, and search engines ignore broken sets rather than guessing. Two rules cover most of the failures: the return links must exist, and one member of the set should be x-default, the version served when no language or country matches. Language and country are different axes: en, en-gb and en-in are three valid targets, and using en-gb for all English is a decision, not a default. Hreflang is not a ranking boost and does not replace canonical tags; the canonical of a language version is that version itself, never the English page. Annotate in the head or in the sitemap, pick one and stay consistent, and check the result in the international targeting report rather than assuming it took effect.",
  "code": r"""<link rel="alternate" hreflang="en-in" href="https://shop.example.com/in/products/linen-shirt" />
<link rel="alternate" hreflang="hi-in" href="https://shop.example.com/in/hi/products/linen-shirt" />
<link rel="alternate" hreflang="en-gb" href="https://shop.example.com/uk/products/linen-shirt" />
<link rel="alternate" hreflang="en" href="https://shop.example.com/products/linen-shirt" />
<link rel="alternate" hreflang="x-default" href="https://shop.example.com/products/linen-shirt" />

<!-- every page in the set carries all five lines, including itself -->
<!-- and each page's canonical points at itself, not at the English version -->
<link rel="canonical" href="https://shop.example.com/in/products/linen-shirt" />

<!-- the check: fetch each URL and assert the set is identical and complete -->
<!-- a set that is not mutual is treated as absent, not as partial -->""",
  "lang": "html"},
 {"name": "Hydration, streaming and what the crawler actually receives",
  "body": "Server rendering puts the content in the first response; hydration is the client taking over that HTML and attaching behaviour. The crawler only ever sees the response, so the question that matters is what is in it. Three failures recur. Content that arrives after a client fetch, so the HTML is a shell with a spinner and the words appear a second later, if the crawler waits that long. Hydration mismatches, where the server rendered one thing and the client renders another, which React reports as an error and users see as a flicker; a mismatch usually means the server did not know something the client does, such as the cart count. And interaction-only content: text inside a canvas, a map or an infinite scroll that never appears in the DOM. The test is cheap: fetch the URL with no JavaScript and count the words, then fetch it with a rendering browser and compare. Streaming and partial prerendering change when the HTML arrives, not whether it contains the content, so they are safe for crawlers as long as the shell carries the main text.",
  "code": r"""# what a crawler gets, without executing anything
curl -s -A "Googlebot" https://shop.example.com/products/oak-desk \
  | python3 -c "import sys,re; h=sys.stdin.read(); t=re.sub(r'<[^>]+>',' ',h); print('words', len(t.split())); print('has price', 'Add to cart' in h)"
# words 412, has price True    <- the content is in the response: nothing to fix
# words 9, has price False     <- a shell: the crawler renders a page the user never sees

# the same check in CI, against a preview build
# assert word_count("/products/oak-desk") > 150
# assert "Add to cart" in raw_html("/products/oak-desk")

# and the hydration warning that means the two sides disagree
# Warning: Text content did not match. Server: "Cart (2)" Client: "Cart (3)"
# fix: read the cart on the server too, or render the count only after mount""",
  "lang": "bash"},
 {"name": "Titles and meta descriptions",
  "body": "The title is the one piece of on-page text that appears in every result, and it is both a ranking signal and the thing that decides whether a result is clicked. Three rules do most of the work: one unique title per page, built from the page's own subject rather than a site-wide template, and the distinguishing words first, because the tail is what gets truncated. Truncation is measured in pixels, not characters, and it changes with the query, so the practical budget is roughly 580 pixels, about 60 characters for Latin text and fewer for scripts with wider glyphs. Google rewrites titles it considers poor or mismatched, so a title that stuffs keywords gets replaced by a heading from the page. The meta description is not a ranking factor, but it is the sales copy for the click: write it per page from the same data, keep it around 150 to 160 characters, and accept that it may be replaced by a snippet from the page. Duplicates are the failure to watch: a category with 40 pages sharing one template title gives the crawler 40 pages it cannot tell apart, and the fix is the data, not the template.",
  "code": r"""def title_for(p):
    # the differentiator first: the tail is what gets cut
    return f"{p['title']} - {p['colour']} - {p['brand']} | Shop"

def description_for(p):
    # one sentence with the thing a buyer is looking for, then the offer
    return f"{p['title']} in {p['colour']}. {p['material']}. Free returns within 30 days."

pages = [
    {"title": "Linen shirt", "colour": "white", "brand": "Kora", "material": "Washed linen"},
    {"title": "Linen shirt", "colour": "black", "brand": "Kora", "material": "Washed linen"},
]
titles = [title_for(p) for p in pages]
print(titles)
print(len(set(titles)) == len(titles))      # True: unique per variant, not one template
print(max(len(t) for t in titles))          # 33 characters, inside the pixel budget""",
  "lang": "python"},
 {"name": "Backlinks and authority",
  "body": "Links are still the closest thing search engines have to a vote, and the vote is weighted by the site that casts it: a link from a page that is itself linked to by many others counts for more, which is the idea PageRank formalises. Three properties decide a link's value: the authority of the referring page, the relevance of the topic, and the anchor text, which is the phrase the linker chose and the strongest hint about what the target is. Quantity without quality is noise, and bought links are a liability rather than an asset, because a paid link that is not marked is a violation and the usual outcome is a penalty on the buyer. What engineers can do is smaller and more durable: make the pages worth linking to, keep URLs stable so links do not rot, keep internal links pointing at the pages that matter, and make sure the content is crawlable in the first place. Audit on referring domains rather than raw link count, watch for lost links on the pages that earn traffic, and use rel=sponsored or rel=nofollow honestly on anything paid.",
  "code": r"""# audit what you have: domains, not links
referrals = [
    {"domain": "designweek.example", "links": 3, "authority": 78, "lost": False},
    {"domain": "forum.example", "links": 240, "authority": 12, "lost": False},
    {"domain": "news.example", "links": 1, "authority": 91, "lost": True},
]
by_domain = {}
for r in referrals:
    by_domain.setdefault(r["domain"], {"links": 0, "authority": r["authority"], "lost": r["lost"]})
    by_domain[r["domain"]]["links"] += r["links"]

print("referring domains:", len(by_domain))
print("links from weak domains:", sum(v["links"] for v in by_domain.values() if v["authority"] < 30))
print("lost:", [d for d, v in by_domain.items() if v["lost"]])
# 3 domains, 240 of the 244 links from one forum, one lost link from the strongest domain
# the action is the lost link from the strong domain, not the 240 from the weak one""",
  "lang": "python"},
 {"name": "Content clusters and topical authority",
  "body": "A cluster is one page that answers the head question and a set of pages that answer the questions under it, all linked to each other and to the head. The structure matters more than the word count: it tells a search engine which page is the authority for the topic and which pages support it, and it gives a reader a path. Three things go wrong. Cannibalisation, where two pages target the same query and neither ranks, which you find by grouping queries by the page that receives the impressions and looking for two pages competing for one query. Thin pages, created to fill a cluster and never earning a click, which dilute the site rather than strengthening it. And decay, where a page that used to rank loses impressions slowly and nobody notices, because nobody tracks the cluster over time. The work is measurement: impressions per cluster, pages with impressions but no clicks, and queries where the site ranks in the top 20 but has no page that owns the topic.",
  "code": r"""from collections import defaultdict

rows = [                                         # the shape the Search Console export has
    {"page": "/blog/linen/care", "query": "how to wash linen", "impressions": "4100", "clicks": "260"},
    {"page": "/blog/linen/wash-guide", "query": "how to wash linen", "impressions": "900", "clicks": "41"},
    {"page": "/blog/linen/shrinkage", "query": "does linen shrink", "impressions": "2200", "clicks": "180"},
]
by_query = defaultdict(list)
for r in rows:
    by_query[r["query"]].append((r["page"], int(r["impressions"])))

# cannibalisation: one query, several pages with real impressions
for q, pages in by_query.items():
    strong = [p for p, imp in pages if imp > 200]
    if len(strong) > 1:
        print("split:", q, strong)

# cluster health: impressions against clicks, per cluster prefix
cluster = defaultdict(lambda: [0, 0])
for r in rows:
    prefix = "/blog/linen" if r["page"].startswith("/blog/linen") else "/blog/other"
    cluster[prefix][0] += int(r["impressions"])
    cluster[prefix][1] += int(r["clicks"])
for name, (imp, clk) in cluster.items():
    print(name, imp, clk, round(100 * clk / imp, 1) if imp else 0)""",
  "lang": "python"},
 {"name": "SERP features and the zero-click result",
  "body": "A result page is not ten blue links. Featured snippets, People Also Ask, image and video packs, the local pack, shopping units and AI summaries all take space above and around the organic results, and they change what a click is worth. Two consequences for measurement. A page that ranks third but sits under a snippet and a PAA block gets a fraction of the clicks its position suggests, so a CTR that looks broken by position is often a feature rather than a title problem. And a query answered in full on the results page produces impressions with almost no clicks, which is a real outcome, not a tracking bug: you cannot fix it with a better title, only by being the thing that is quoted. Targeting a feature is mostly structural: a direct answer in the first paragraph, a list or a table where the answer is a list, headings that match the question, and schema that the feature reads. Measure by segmenting queries by position and CTR, then looking at the outliers by hand, because no report tells you which feature appeared.",
  "code": r"""from collections import defaultdict

rows = [
    {"query": "linen shirt", "position": "2.1", "impressions": "8200", "clicks": "96"},
    {"query": "linen shirt price", "position": "1.4", "impressions": "1400", "clicks": "210"},
    {"query": "best linen shirts india", "position": "7.8", "impressions": "3100", "clicks": "88"},
]
by_pos = defaultdict(lambda: [0, 0])
for r in rows:
    pos = int(float(r["position"]))
    bucket = "1-3" if pos <= 3 else "4-10" if pos <= 10 else "11+"
    by_pos[bucket][0] += int(r["impressions"])
    by_pos[bucket][1] += int(r["clicks"])

for bucket, (imp, clk) in sorted(by_pos.items()):
    print(bucket, imp, clk, round(100 * clk / imp, 2))

# a query in position 1-3 with CTR under 2% is the signal: a feature above it,
# a rewritten title, or an intent mismatch. Pull those queries and look by hand.
suspects = [r for r in rows if float(r["position"]) <= 3
            and int(r["impressions"]) > 500 and int(r["clicks"]) / int(r["impressions"]) < 0.02]
print(len(suspects), "queries to inspect")""",
  "lang": "python"},
 {"name": "E-E-A-T: experience, expertise, authority, trust",
  "body": "E-E-A-T is not a score in an algorithm; it is the framework human raters use to judge quality, and the ranking systems are built to approximate it. For an engineer the useful reading is narrower: search engines look for evidence that a page was written by someone who knows the subject, that the site is who it says it is, and that the claims can be checked. That evidence is mostly structural. An author with a real page, a bio and a link to their other work. A published and updated date that means something. Sources linked, not paraphrased without attribution. Contact details, a physical address, a returns policy. Reviews that are real. The topics where it matters most are the ones where bad advice is dangerous, health, money, safety, legal, which is why a finance page needs more of this than a recipe. The failure to avoid is fake authority: an author page with no author, a medical disclaimer on an article that gives medical advice, dates that update on every deploy so every page looks fresh.",
  "code": r"""// the page states who wrote it, when, and where the claims come from
<article>
  <h1>How linen shrinks, and what to do about it</h1>
  <p class="byline">
    By <a rel="author" href="/authors/meera-rao">Meera Rao</a>, textile technologist
    <time datetime="2026-11-02">2 November 2026</time>
  </p>
  <p>Washed linen shrinks about 4% on the first wash at 40C, based on
     <a href="https://example.org/linen-shrinkage-study">this 2019 study</a>.</p>
</article>

<script type="application/ld+json">
{"@context":"https://schema.org","@type":"Article",
 "author":{"@type":"Person","name":"Meera Rao","url":"https://shop.example.com/authors/meera-rao"},
 "datePublished":"2026-11-02","dateModified":"2026-11-02"}
</script>

<!-- and the rules that keep it honest:
     dateModified changes when the content changes, not on every deploy
     the author page exists, lists their other work, and is linked from the article -->""",
  "lang": "html"},
 {"name": "Local SEO and the multi-location site",
  "body": "Local search runs on a different surface: the map pack and the business profile, not only the organic list. Three inputs decide whether a location appears: relevance, which is the category and the content of the page; distance, which you cannot change; and prominence, which is reviews, links and citations. The engineering work is in the first and the third. One page per location, with the address, hours, phone and a map, generated from the same source of truth as the business profile so the two cannot disagree. Consistent name, address and phone across the site and the directories, because an inconsistency is a signal against you. LocalBusiness structured data on each location page, with the same address in the same format. Reviews that are collected and answered rather than bought. And a service-area decision: a business that serves a city without a storefront needs area pages that say something true, because twenty near-identical city pages with the name swapped is the classic doorway-page failure.",
  "code": r"""<script type="application/ld+json">
{"@context":"https://schema.org","@type":"Store",
 "name":"Kora Bandra",
 "address":{"@type":"PostalAddress",
   "streetAddress":"14 Waterfield Road","addressLocality":"Bandra West",
   "addressRegion":"MH","postalCode":"400050","addressCountry":"IN"},
 "telephone":"+91-22-4000-1234",
 "openingHoursSpecification":[{"@type":"OpeningHoursSpecification",
   "dayOfWeek":["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"],
   "opens":"10:30","closes":"20:30"}],
 "url":"https://shop.example.com/stores/bandra"}
</script>

<!-- the rules:
     the address, phone and hours come from the same record as the business profile
     one page per location, each with its own URL, never a query parameter
     the same NAP string everywhere: no "Rd" on one page and "Road" on another -->""",
  "lang": "html"}
])
