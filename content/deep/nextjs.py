# -*- coding: utf-8 -*-
"""Deep page: Next.js."""
from diagrams import chain, steps

PAGE = {
 'title': 'Next.js',
 'standfirst': 'Next.js is React with the server put back in: folders become URLs, data is fetched before the HTML leaves, and the build decides what is static, what is cached and what runs on every request. Almost every bug in a Next.js app is a disagreement about which of those three it is.',
 'what': {
  'plain': 'Next.js is a framework on top of React. The App Router maps folders to URLs. Server Components render on the server, can await a database directly, and send no JavaScript for themselves. Server Actions let a form post run server code without a hand written API. A build step prerenders everything it can and prints what it decided. The parts that bite are the boundaries: which code runs on the server, which code ships to the browser, and which cache a page is reading from.',
  'picture': 'A product page serves a prerendered shell in 40ms and streams the live price 200ms later. A deploy changes the price formatter. Six hours later the page still shows the old price, because the route was cached and nothing invalidated it. The fix is not a new library. It is one cacheTag() on the cached function and one updateTag() in the action that saves a price.',
  'aside': 'Next.js rewards knowing what it did at build time. When a page looks wrong, the first question is not "what is my code doing" but "which cache is this page reading from, and what invalidates it".',
 },
 'why': {
  'problem': 'A student who can build a React page cannot yet ship a product: a product needs URLs that work on a cold load, data fetched on the server, a form that writes to a database, and a build that deploys. Next.js is the shortest path from a component to a URL that a stranger can open. It is also what most small product teams in India actually deploy, so the interview questions are about caching and rendering, not about syntax.',
  'before': 'Before frameworks like this, a server rendered a template and you wrote routes by hand. Then single page apps moved rendering to the browser, which gave fast interactions and slow first loads, plus an API to build and secure. Server Components put rendering back on the server without giving up the client app, and the price is that one codebase now has two environments with a serialization boundary between them.',
  'aside': 'The trade has not changed since the first server frameworks: you get rendering where the data lives, and you take on the responsibility of knowing what is cached and when it is not.',
 },
 'concepts': [
  {'name': 'Server Components, Client Components, and the boundary between them',
   'body': 'A Server Component runs only on the server. It can be async, it can query Postgres directly, and it ships zero JavaScript for itself. A Client Component starts with the "use client" directive, runs on both sides, and ships to the browser. The directive marks a boundary in the module graph: every module that file imports joins the client bundle, which is why one "use client" near the top of a tree can pull half an app into the browser. Props crossing the boundary are serialized into the RSC payload, so functions, class instances and database handles cannot cross it. Pass the four fields the client needs, not the whole row.',
   'lang': 'tsx',
   'code': """// app/orders/[id]/page.tsx  -> a Server Component: no directive, async
import { notFound } from "next/navigation";
import { db } from "@/lib/db";
import { LikeButton } from "./like-button";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;                  // params is a Promise in Next 15+
  const order = await db.order.findUnique({ where: { id } });
  if (!order) notFound();
  // only the fields the button uses cross the boundary
  return <LikeButton orderId={order.id} liked={order.liked} />;
}

// app/orders/[id]/like-button.tsx  -> a Client Component
"use client";
import { useState } from "react";

export function LikeButton({ orderId, liked }: { orderId: string; liked: boolean }) {
  const [on, setOn] = useState(liked);
  return <button onClick={() => setOn(!on)}>{on ? "Liked" : "Like"} {orderId}</button>;
}

// what fails, at render time on the server:
// Error: Functions cannot be passed directly to Client Components
// unless you explicitly expose it by marking it with "use server".""",
  },
  {'name': 'The file-system router: layouts, segments and route groups',
   'body': 'app/ is the router. A folder is a URL segment. page.tsx is the UI for that URL, layout.tsx wraps its segment and every child and does not re-render when you navigate between those children, loading.tsx is the Suspense fallback for the segment, error.tsx is its error boundary, not-found.tsx is its 404, and route.ts is an HTTP handler. A folder in brackets like (shop) groups files without adding a segment, so two sections can have different layouts on the same URL space. [id] is a dynamic segment and [...slug] catches everything left. template.tsx looks like a layout but re-mounts on every navigation, which is what you want for per-route analytics or an enter animation.',
   'lang': 'text',
   'code': """app/
  layout.tsx                 // <html>, <body>, fonts: renders once
  (marketing)/
    about/page.tsx           // /about
  (shop)/
    layout.tsx               // cart drawer, only inside the shop group
    products/[id]/page.tsx   // /products/42
    products/[id]/loading.tsx
    products/[id]/error.tsx
  api/webhooks/route.ts      // POST /api/webhooks

// app/(shop)/products/[id]/error.tsx must be a Client Component
"use client";
export default function Error({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div>
      <p>Could not load this product: {error.message}</p>
      <button onClick={reset}>Try again</button>
    </div>
  );
}

// and the layout that never re-runs:
// app/(shop)/layout.tsx
//   layouts do not re-render on navigation between their children,
//   so an auth check here runs once and then never again""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'Static, dynamic and streaming: what the build decided for you',
   'body': 'Every route ends up in one of three states and the build tells you which. Static: the HTML and the RSC payload were produced at build time and served from the CDN. Dynamic: the route runs on the server for every request. Streaming: a prerendered shell goes out immediately and Suspense boundaries fill in as their promises resolve, so time to first byte stays flat while slow data arrives later. In Next.js 16 with Cache Components enabled, everything is dynamic by default and caching is opt in with the "use cache" directive, which is the opposite of what Next 13 and 14 did. Without Cache Components you are on the older model, where a page was static unless it touched cookies, headers or searchParams. Read the route table after next build instead of guessing.',
   'lang': 'tsx',
   'code': """// next build prints one line per route. Read it.
// Route (app)                    Size     First Load JS
// ○ /                            1.2 kB   96.4 kB     static, prerendered
// ƒ /dashboard                   2.8 kB    118 kB     dynamic, per request
// ○ /products/[id]                890 B    95.1 kB     prerendered from generateStaticParams

// a static shell with a dynamic hole in it
import { Suspense } from "react";

async function LivePrice({ id }: { id: string }) {
  const price = await getPrice(id);          // not cached: runs per request
  return <span>{price}</span>;
}

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <main>
      <h1>Product {id}</h1>
      <Suspense fallback={<span>Checking price...</span>}>
        <LivePrice id={id} />
      </Suspense>
    </main>
  );
}""",
  },
  {'name': 'Data fetching in server components, and the waterfall',
   'body': 'In a Server Component a fetch is a line of code: await it and render the result. Two awaits that do not depend on each other are a waterfall, and waterfalls are the most common reason a page that looks fine is slow. Promise.all runs them together. fetch is memoized for identical URLs within one render pass, but a database client is not, so query once near the top and pass the data down instead of re-querying in every child. With Cache Components, an uncached read needs a Suspense boundary around it, or the whole route blocks until it finishes; the dev overlay names the route and offers the fix.',
   'lang': 'tsx',
   'code': """// slow: 240ms + 190ms + 310ms in series = 740ms before anything renders
const user = await getUser(id);
const orders = await getOrders(id);
const invoices = await getInvoices(id);

// fast: one round trip wide, not three deep
const [user, orders, invoices] = await Promise.all([
  getUser(id),
  getOrders(id),
  getInvoices(id),
]);

// better still when they are independent: stream them separately
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return (
    <>
      <Suspense fallback={<OrdersSkeleton />}><Orders params={params} /></Suspense>
      <Suspense fallback={<InvoicesSkeleton />}><Invoices params={params} /></Suspense>
    </>
  );
}
// p50 for the whole page: 740ms -> 310ms, and first byte at about 15ms""",
  },
  {'name': 'Server Actions: mutations without an API layer',
   'body': 'A Server Action is an async function marked "use server" that a form or a button can call like a local function. Under the hood it compiles to a POST to the current route carrying an action id, and the arguments are serialized. Treat it as a public endpoint, because that is what it is: the id is not a secret and anyone with the page can call it. So authenticate and authorize inside the action, read the session from cookies rather than trusting a hidden field, validate the arguments with a schema, and return only the fields the UI shows. After a write you must invalidate something: updateTag() for read-your-writes in the same request, or revalidatePath() and revalidateTag() when stale-while-revalidate is acceptable.',
   'lang': 'tsx',
   'code': """// app/orders/actions.ts
"use server";
import { z } from "zod";
import { cookies } from "next/headers";
import { updateTag } from "next/cache";
import { db } from "@/lib/db";
import { sessionFrom } from "@/lib/auth";

const Input = z.object({ orderId: z.string().uuid(), note: z.string().max(280) });

export async function addNote(_prev: unknown, formData: FormData) {
  const session = await sessionFrom(await cookies());
  if (!session) throw new Error("Unauthorized");        // not a hidden field
  const input = Input.parse(Object.fromEntries(formData));
  const order = await db.order.findUnique({ where: { id: input.orderId } });
  if (!order || order.userId !== session.userId) throw new Error("Not found");
  await db.note.create({ data: { orderId: order.id, body: input.note } });
  updateTag(`order:${order.id}`);                        // read-your-writes
  return { ok: true };                                   // return only what the UI needs
}

// app/orders/[id]/note-form.tsx
"use client";
import { useActionState } from "react";
import { addNote } from "../actions";

export function NoteForm({ orderId }: { orderId: string }) {
  const [state, action, pending] = useActionState(addNote, null);
  return (
    <form action={action}>
      <input type="hidden" name="orderId" value={orderId} />
      <textarea name="note" maxLength={280} />
      <button disabled={pending}>{pending ? "Saving..." : "Add note"}</button>
    </form>
  );
}""",
  },
]

PAGE['concepts'] += [
  {'name': 'The four caches, tags and revalidation',
   'body': 'Four layers hold a copy of your page and each has its own lifetime. The router cache lives in the browser and decides what a back button serves. The CDN in front of the deployment holds the prerendered HTML. The full route cache on the server holds prerendered pages and their RSC payload. The data cache holds whatever you wrapped in "use cache", keyed by the function arguments and any values it captured. A stale page means one of the four is holding an old copy, and tags are how you name the thing you want to invalidate. Put cacheTag("products") inside the cached function and call updateTag("products") in the action that changes a product. cacheLife sets the lifetime: seconds, minutes, hours, days, weeks, max, or an inline { expire: 3600 }.',
   'lang': 'ts',
   'code': """// lib/data.ts  -> one cached read, named by a tag
import { cacheLife, cacheTag } from "next/cache";

export async function getProduct(id: string) {
  "use cache";
  cacheLife("hours");            // built-in profile; without one you get "default"
  cacheTag(`product:${id}`);     // the name you will invalidate later
  return db.product.findUnique({ where: { id } });
}

// app/admin/actions.ts
"use server";
import { updateTag, revalidateTag, revalidatePath } from "next/cache";

export async function savePrice(id: string, price: number) {
  await db.product.update({ where: { id }, data: { price } });
  updateTag(`product:${id}`);        // Next 16: read-your-writes in this request
  // revalidateTag(`product:${id}`, "max");  // Next 16: stale-while-revalidate instead
  // revalidatePath(`/products/${id}`);      // path based, coarser
}

// the classic bug: a tag that never matches
// writer:   cacheTag("product:" + id)
// reader:   updateTag("products")        -> nothing invalidates, ever""",
  },
  {'name': 'Route handlers, proxy and the runtime you are on',
   'body': 'route.ts exports GET, POST, PUT and friends for real HTTP endpoints: webhooks from a payment provider, callbacks from an OAuth provider, file downloads, anything a browser or another server calls. proxy.ts, which replaced middleware.ts in Next.js 16 and runs on the Node runtime, runs before the matched route on every request; use it for redirects, rewrites, locale detection and a coarse auth gate, not for a database query per request and never as your only authorization, because a Server Action or a direct route handler call does not pass through it. The matcher decides which requests it touches, and a matcher that also catches /_next/static or image requests puts your proxy in front of every asset.',
   'lang': 'ts',
   'code': """// proxy.ts  (Next 16; in 15 and earlier this file was middleware.ts)
import { NextResponse, type NextRequest } from "next/server";

export default function proxy(request: NextRequest) {
  const session = request.cookies.get("session")?.value;
  if (!session && request.nextUrl.pathname.startsWith("/dashboard")) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

// only run where it matters: not on assets, not on the image optimizer
export const config = { matcher: ["/dashboard/:path*", "/login"] };

// app/api/webhooks/stripe/route.ts  -> a real endpoint, verified by signature
import { NextResponse } from "next/server";
import Stripe from "stripe";

const stripe = new Stripe(process.env.STRIPE_SECRET_KEY!);

export async function POST(request: Request) {
  const body = await request.text();                       // raw body, not json()
  const signature = request.headers.get("stripe-signature")!;
  let event: Stripe.Event;
  try {
    event = stripe.webhooks.constructEvent(body, signature, process.env.STRIPE_WEBHOOK_SECRET!);
  } catch {
    return NextResponse.json({ error: "bad signature" }, { status: 400 });
  }
  await handle(event);                                     // idempotent by event.id
  return NextResponse.json({ received: true });
}""",
  },
  {'name': 'Shipping it: build output, environment variables, self-hosting',
   'body': 'next build writes .next/ with prerendered HTML, server chunks and a route manifest, and prints the table that tells you which route is static and which is dynamic. output: "standalone" writes a minimal server with only the node_modules it actually needs, which is what goes in a container. Environment variables are the part that surprises people: only names starting with NEXT_PUBLIC_ are inlined into the client bundle at build time, and any other variable read from client code is replaced with an empty string. That is why "it works locally, it is undefined in production" is almost always a NEXT_PUBLIC_ variable set on the host after the image was built, or a secret read inside a component that ships to the browser. Self-hosting needs three decisions: how the Node process runs, how /_next/static gets cached, and what happens to the cache when you run more than one instance, because the default cache is in memory and per instance.',
   'lang': 'dockerfile',
   'code': """# next.config.ts
const nextConfig = { output: "standalone", cacheComponents: true };
export default nextConfig;

# Dockerfile, three stages, about 180MB final image
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS build
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# NEXT_PUBLIC_* is baked in HERE, not at run time
ARG NEXT_PUBLIC_API_URL
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build

FROM node:22-alpine AS run
WORKDIR /app
ENV NODE_ENV=production
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
EXPOSE 3000
CMD ["node", "server.js"]

# docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com -t shop .
# docker run -p 3000:3000 -e DATABASE_URL=postgresql://app:pw@db:5432/shop shop""",
  },
]

PAGE['worked'] = [
  {'title': 'The price that stayed wrong for six hours',
   'problem': 'A shop caches its product page. A price change made in the admin took effect for logged out visitors immediately and never for anyone else. Support logged 40 complaints in a day and the team shipped a "clear cache" button that nobody trusted.',
   'steps': [
    {'text': 'Reproduce it with curl, which shows exactly which copy each visitor gets.',
     'code': """curl -sI https://shop.example/products/42 | grep -i -E "cache-control|age|x-vercel-cache"
# cache-control: s-maxage=3600, stale-while-revalidate
# age: 1420        <- the CDN copy is 23 minutes old
# the admin page showed the new price, so the database was fine"""},
    {'text': 'Find out what the page actually reads: the cached function had a lifetime but no tag, so nothing could name it.',
     'code': """export async function getProduct(id: string) {
  "use cache";
  cacheLife("hours");        // a lifetime, but no cacheTag: unreachable
  return db.product.findUnique({ where: { id } });
}"""},
    {'text': 'Tag the read, and invalidate the tag in the action that writes the price.',
     'code': """cacheTag(`product:${id}`);          // inside the cached function
// inside savePrice(), after the update:
updateTag(`product:${id}`);        // read-your-writes for the admin
revalidateTag(`product:${id}`, "max");  // everyone else, stale-while-revalidate"""},
    {'text': 'Check the same curl again, this time immediately after a price change.',
     'code': """curl -sI https://shop.example/products/42 | grep -i age
# age: 0   -> a fresh render on the first request after the write"""},
    {'text': 'Add a guard so the next untagged cached function cannot ship quietly.',
     'code': """// lib/data.test.ts
test("every cached function declares a tag", async () => {
  const files = await glob("lib/**/*.ts");
  for (const f of files) {
    const src = await readFile(f, "utf8");
    if (src.includes('"use cache"')) expect(src).toMatch(/cacheTag\\(/);
  }
});"""}],
   'final': 'One tag on the read, one updateTag in the write, and a test that fails when someone adds a cached function with no name. The admin sees their own change instantly and everyone else within one revalidation.'},
  {'title': 'The Server Action anyone could call',
   'problem': 'An orders page had an action that cancelled an order. It read the order id from a hidden form field and cancelled whatever it was given. A user noticed, changed the field in devtools, and cancelled someone else order. Nobody had written a test for it because the UI never let you do that.',
   'steps': [
    {'text': 'Prove it is a public endpoint: call the action id directly with a forged field.',
     'code': """# the compiled action id is in the page source
curl -s https://shop.example/orders | grep -o '"[0-9a-f]\\{40,\\}"' | head -3
# POST it with someone else order id and no cookie at all"""},
    {'text': 'Move the identity out of the form and into the session, and check ownership against the database.',
     'code': """export async function cancelOrder(_prev: unknown, formData: FormData) {
  const session = await sessionFrom(await cookies());
  if (!session) throw new Error("Unauthorized");
  const orderId = z.string().uuid().parse(formData.get("orderId"));
  const order = await db.order.findUnique({ where: { id: orderId } });
  if (!order || order.userId !== session.userId) throw new Error("Not found");
  await db.order.update({ where: { id: order.id }, data: { status: "cancelled" } });
  updateTag(`order:${order.id}`);
}"""},
    {'text': 'Add the two tests that would have caught it, both at the action level, not the UI.',
     'code': """test("refuses without a session", async () => {
  await expect(cancelOrder(null, fd({ orderId: someId }))).rejects.toThrow("Unauthorized");
});
test("refuses another user order", async () => {
  mockSession({ userId: "u1" });
  await expect(cancelOrder(null, fd({ orderId: otherUserOrderId }))).rejects.toThrow("Not found");
});"""},
    {'text': 'Return a shape the form can render, instead of throwing at the user.',
     'code': """// instead of a thrown error reaching the client as a 500
return { ok: false, error: "You cannot cancel this order" };"""},
    {'text': 'Log every refused attempt with the session id, so an attempt pattern is visible.',
     'code': """log.warn({ action: "cancelOrder", userId: session?.userId, orderId }, "refused");
// 3 refusals from one session in a minute is a probe, not a mistake"""}],
   'final': 'An action that authorizes from the session, scopes every query by owner, returns a renderable error, and is covered by tests that call it the way an attacker would.'},
]

PAGE['worked'] += [
  {'title': 'The product page that took 2.4 seconds',
   'problem': 'A product page measured 2.4s p50 on a fast connection. Every query was indexed and the database was idle. The page awaited four things in a row, three of which did not depend on each other, and rendered nothing until all four finished.',
   'steps': [
    {'text': 'Measure where the time goes before touching code, with a timing wrapper around each read.',
     'code': """const t = async <T,>(name: string, fn: () => Promise<T>) => {
  const s = performance.now();
  const out = await fn();
  console.log(name, Math.round(performance.now() - s) + "ms");
  return out;
};
// product 240ms | reviews 190ms | inventory 310ms | recommendations 1650ms"""},
    {'text': 'Split the page so the fast parts are not held hostage by the slow one: one Suspense boundary per independent read.',
     'code': """export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const product = await getProduct(id);          // 240ms, needed for the title
  return (
    <>
      <ProductHeader product={product} />
      <Suspense fallback={<p>Loading reviews...</p>}><Reviews id={id} /></Suspense>
      <Suspense fallback={<p>Loading stock...</p>}><Stock id={id} /></Suspense>
      <Suspense fallback={<p>Loading suggestions...</p>}><Recommendations id={id} /></Suspense>
    </>
  );
}"""},
    {'text': 'Make the slow one cheaper: cache recommendations for an hour, because a list that is an hour old is fine.',
     'code': """async function getRecommendations(id: string) {
  "use cache";
  cacheLife("hours");
  cacheTag(`recs:${id}`);
  return recommender.for(id);        // 1650ms -> about 8ms on a hit
}"""},
    {'text': 'Re-measure the two numbers that matter: time to first byte, and when the last section appears.',
     'code': """// TTFB 2.4s -> 0.18s (the shell)
// reviews visible at 0.42s, stock at 0.55s, recommendations 0.6s warm / 1.9s cold
// p50 largest contentful paint 2.4s -> 0.7s"""},
    {'text': 'Keep the numbers in the repo so the next person cannot regress them silently.',
     'code': """// scripts/latency.mjs runs in CI against a preview deploy
// fails if TTFB > 400ms or LCP > 1200ms on the product page"""}],
   'final': 'A page that sends a shell in under 200ms, streams three independent sections, and caches the one read that was always going to be slow.'},
  {'title': 'The hydration mismatch that only one user could see',
   'problem': 'A dashboard showed "last updated 11:32 PM" to the server and "last updated 5:32 AM" to the browser for one user in another timezone, which React reported as a hydration mismatch. Two other users saw a random id change between server and client render. The error only appeared in production, never in dev.',
   'steps': [
    {'text': 'Read the error instead of guessing. It names the element and the two values.',
     'code': """Error: Hydration failed because the server rendered HTML didn't match the client.
  <span>Last updated 11:32 PM</span>   (server)
  <span>Last updated 5:32 AM</span>    (client)"""},
    {'text': 'Find the three causes in one pass: a formatter that reads the local timezone, a random value in render, and a Date rendered directly.',
     'code': """new Intl.DateTimeFormat().format(date)   // server tz vs browser tz
crypto.randomUUID()                      // different on every render
<span>{new Date().toISOString()}</span>  // never the same twice"""},
    {'text': 'Format on the server with an explicit timezone, and pass the string down.',
     'code': """const fmt = new Intl.DateTimeFormat("en-IN", { timeZone: "Asia/Kolkata", timeStyle: "short" });
<span>{fmt.format(updatedAt)}</span>"""},
    {'text': 'Move genuinely client-only values behind a mounted check or into an effect.',
     'code': """const [id, setId] = useState<string | null>(null);
useEffect(() => setId(crypto.randomUUID()), []);"""},
    {'text': 'Add a rule that catches the class of bug: no Date or random value in a component that renders on both sides.',
     'code': """// eslint rule: no-restricted-syntax for new Date()/Math.random() in JSX
// plus a Playwright run with TZ=America/Los_Angeles against the preview"""}],
   'final': 'Deterministic server output, one explicit timezone, and a lint rule plus a timezone-shifted browser test that catches the next one before a user does.'},
]

PAGE['mistakes'] = [
  {'title': 'Putting "use client" at the top of the tree',
   'wrong': '// app/layout.tsx\n"use client";\nexport default function RootLayout({ children }) {\n  return <html><body>{children}</body></html>;\n}',
   'right': 'keep the layout a Server Component, and put "use client" on the one button that needs state',
   'why': 'The directive marks a module graph boundary, so every import below it joins the client bundle: the header, the nav, the markdown renderer, the date library. Pages that used to ship 90kB now ship 400kB and the server components inside that tree stop being server components. You find it in the build output, where First Load JS for every route jumps at once, and in the browser bundle analyzer where a component you never imported on the client is suddenly there. Push the boundary down to the leaf that actually needs state, and pass data in as props.'},
  {'title': 'Fetching in useEffect what a Server Component could fetch',
   'wrong': '"use client";\nuseEffect(() => { fetch("/api/orders").then(r => r.json()).then(setOrders); }, []);',
   'right': 'make the page async, await the query, and render the result',
   'why': 'The client version shows a spinner, then a second request after hydration, then a layout shift, and it needs an API route that only exists to feed one component. The server version sends HTML with the data already in it. You find the client version as a waterfall in the network tab: document, then JS, then a fetch, then the content, which is why the page feels slow on a phone even when the server answered in 30ms. Fetch on the server, stream with Suspense, and keep useEffect for things only the browser can do.'},
  {'title': 'Reading a secret in code that ships to the browser',
   'wrong': '"use client";\nconst res = await fetch(`${process.env.API_BASE}/admin/users`, { headers: { Authorization: process.env.API_SECRET } });',
   'right': 'do it in a Server Component, a Server Action or a route handler, and keep the secret unprefixed',
   'why': 'Only variables prefixed NEXT_PUBLIC_ are inlined into the client bundle, and any other variable read from client code is replaced with an empty string, so the call fails in production and passes in dev where the whole env is loaded. Worse, the NEXT_PUBLIC_ version ships the key to every visitor. You find it when an admin endpoint returns 401 in production only, or when someone greps the bundle in devtools and finds a token. Keep secrets server side, add "server-only" to the module that reads them so an accidental client import fails at build time.'},
  {'title': 'Assuming a cache behaviour from a different major version',
   'wrong': '// copied from a 2023 tutorial\nexport async function getData() {\n  const res = await fetch(url);      // "fetch is cached by default"\n  return res.json();\n}',
   'right': 'state the intent: "use cache" with a cacheLife, or nothing cached at all',
   'why': 'Next 13 and 14 cached fetch by default, 15 stopped, and 16 with Cache Components makes caching opt in with an explicit directive. Code copied across versions either serves data nobody meant to cache or hits the API on every request, and both look like a bug in the database. You find it as traffic that does not match the page views, or as content that is hours old with no lifetime in the code. Pin the version in package.json, read the upgrade guide for the major you are on, and make every cached read say out loud what its lifetime is.'},
  {'title': 'Shipping a route with no error or loading boundary',
   'wrong': '// app/reports/page.tsx\nconst rows = await getRows();     // throws on a bad day, whole route 500s',
   'right': 'an error.tsx next to the route, a loading.tsx or a Suspense boundary, and a not-found.tsx',
   'why': 'Without an error boundary the nearest one is the root, so a failed report blanks the entire app shell and the user loses their navigation. Without a Suspense boundary a slow read blocks the whole route, including the parts that were ready. You find it as a 500 rate that spikes with one dependency, and as users reporting the whole site went blank. Add error.tsx per segment so the blast radius is one section, add loading.tsx so the shell paints immediately, and log the error with the route and a request id inside the boundary.'},
]

PAGE['interview'] = [
  {'q': 'What is the difference between a Server Component and a Client Component?',
   'a': 'A Server Component runs only on the server, can be async, can talk to the database directly and ships no JavaScript for itself. A Client Component is marked with "use client", runs on both sides, and ships to the browser. The directive marks a boundary in the module graph, so everything it imports becomes client code too. The practical rule is to keep the boundary at the leaf that needs state or events.'},
  {'q': 'What can cross the boundary between them, and what cannot?',
   'a': 'Props are serialized into the RSC payload, so plain data crosses: strings, numbers, arrays, objects, Date, Map and Set. Functions, class instances and anything with a live connection cannot, and passing one throws a render error on the server. Server Actions are the exception, because they are serialized as an action reference rather than a function. I pass the fields the client uses, not whole database rows.'},
  {'q': 'How does Next.js decide whether a route is static or dynamic?',
   'a': 'On the older model a route was static unless it used a runtime API such as cookies, headers or searchParams, or explicitly opted out. With Cache Components in Next 16 everything runs per request unless you mark a function or component with "use cache", which makes the decision explicit. Either way the build prints the route table and I read it, because that is the only reliable answer.'},
  {'q': 'What does a Server Action compile to, and why does that matter?',
   'a': 'A POST to the current route with an action id, and serialized arguments. That means it is a public endpoint: anyone who can load the page can call it, the id is not a secret, and the form fields are attacker controlled. So authorization happens inside the action, the session is read from cookies rather than a hidden field, arguments are validated, and return values contain only what the UI renders.'},
  {'q': 'How do you invalidate cached data after a mutation?',
   'a': 'Name the data with a tag when it is cached, then invalidate that tag when it changes. In Next 16 that is cacheTag inside the cached function and updateTag in the action when the user must see their own write immediately, or revalidateTag with a cacheLife profile when stale-while-revalidate is acceptable. revalidatePath is the coarser option when the unit is a URL rather than a piece of data.'},
  {'q': 'A page shows data from yesterday. Walk me through finding out why.',
   'a': 'I check the response headers first, because age and cache-control tell me which layer answered, then whether the route was prerendered at build, then whether the read is wrapped in a cached function and what its lifetime is. If all of that looks right I check the tag names on the read and on the invalidation, since a typo there means nothing ever invalidates. Only after that do I suspect the database.'},
  {'q': 'How do you make a slow page fast without changing what it shows?',
   'a': 'Measure the reads first, then remove waterfalls with Promise.all where the reads are independent, cache the one read that is allowed to be old, and stream the rest behind Suspense so the shell paints immediately. The number I care about is time to first byte plus when the last useful section appears, not the total server time.'},
  {'q': 'What causes a hydration mismatch and how do you fix it?',
   'a': 'The server HTML and the first client render disagree: a formatter using the local timezone, a random value or Date.now in render, or a browser-only value read during the first paint. I fix it by formatting on the server with an explicit timezone, passing strings down, and moving genuinely client-only values into an effect. Then a test with a non-UTC timezone keeps it fixed.'},
  {'q': 'What belongs in proxy.ts and what does not?',
   'a': 'Redirects, rewrites, locale detection and a cheap cookie presence check, on a matcher that only covers the routes that need it. Not database queries per request, and not the only authorization check, because Server Actions and route handlers do not go through it. Authorization belongs next to the data, in the action or the query.'},
  {'q': 'How would you self-host a Next.js app that runs on four instances?',
   'a': 'Build with output standalone, put the image behind a CDN for /_next/static, and decide where the cache lives, because the default is in memory and per instance, so a revalidation on one instance does not reach the other three. That means a shared cache handler or a short lifetime plus a CDN purge, and a health endpoint that reports the build id so a stale instance is visible. I would also make the build arg for NEXT_PUBLIC_ variables part of the pipeline, since those are fixed at build time.'},
]

PAGE['practice'] = [
  {'task': 'Build a product page with a prerendered shell, one cached read, and a live stock count that streams in. Change the price from an admin form and prove the page updates for a logged out visitor within one request.',
   'good': 'A curl before and after the change showing age 0, the cached function carrying a cacheTag, updateTag in the action, and a screenshot of the page painting before the stock number arrives. A good answer says which of the four caches held the old copy.'},
  {'task': 'Take an action that writes to the database and attack it: call it with no session, with another user id, and with a malformed payload. Then fix it and add the three tests.',
   'good': 'The three failing cases reproduced first, then the same three returning 401 or a renderable error, with the ownership check in the query rather than in the UI. A good answer explains why the action id is not a secret.'},
  {'task': 'Deploy the app in a container with output standalone, set NEXT_PUBLIC_API_URL at build time, then try setting it only at run time and explain what the browser sees.',
   'good': 'A working image under 250MB, a request log showing the server rendering, and the client bundle showing the inlined value from build time. A good answer explains why the run time variable does not reach the browser and what to do instead.'},
]

PAGE['next'] = [
  ('Next.js documentation', 'https://nextjs.org/docs'),
  ('Next.js Learn, the App Router course', 'https://nextjs.org/learn'),
  ('React, Server Components reference', 'https://react.dev/reference/rsc/server-components'),
  ('Next.js 16 release notes', 'https://nextjs.org/blog/next-16'),
]

COMPANY = [
 {'title': 'The A/B test that turned a static site dynamic',
  'context': 'A marketing site on Next.js served 40,000 page views a day from the CDN at about 30ms. The growth team wanted a headline test, so a variant id was read from a cookie inside the root layout. Within an hour every page was rendered per request: CDN hit rate fell from 94 percent to 6 percent, origin CPU went to 100 percent, and p95 went from 30ms to 1.9s. The deploy was not the problem, and the team spent the first hour looking at the CDN.',
  'flow': [
   {'step': 'The variant was read in the root layout, which every route renders, so every route now needed request data and could not be prerendered.',
    'code': """// app/layout.tsx
const variant = (await cookies()).get("variant")?.value ?? "a";  // every route now dynamic"""},
   {'step': 'The build table showed it: what used to be a column of static routes became dynamic, and nobody read the diff.',
    'code': """# before            # after
○ /                 ƒ /
○ /pricing          ƒ /pricing
○ /blog/[slug]      ƒ /blog/[slug]"""},
   {'step': 'The fix was to stop making the render depend on the cookie: pick the variant on the client after hydration, or serve two prerendered pages and route between them at the edge.',
    'code': """// variant decided in the browser, page stays static
const variant = useVariant();     // reads the cookie in an effect
return <Hero variant={variant} />;"""},
   {'step': 'The test still ran, and the hero swapped about 90ms after paint, which nobody noticed.',
    'code': """// CDN hit rate 6% -> 93%; p95 1.9s -> 41ms; origin CPU back to 20%"""}],
  'failures': [
   {'what': 'The team scaled the origin up first.',
    'why': 'The origin was doing exactly the work it was told to do; the pages had stopped being static, so more capacity only made a slow architecture faster at being slow.',
    'fix': 'Check the build route table and the cache headers before adding capacity. A static route that became dynamic is a code change, not a capacity problem.'},
   {'what': 'The cookie read was moved to a Server Component three levels down instead of removed.',
    'why': 'A runtime API anywhere in the render tree makes the whole route dynamic in the previous model, because the route cannot be prerendered if any part of it needs the request.',
    'fix': 'Keep runtime APIs out of shared layouts and shared components entirely, and if a page truly needs request data, isolate it in a Suspense boundary so the rest of the shell still prerenders.'},
   {'what': 'The variant was put in a cookie with no expiry and no consent check.',
    'why': 'An experiment cookie that lives forever is a tracking cookie, and the team found out during a privacy review after the incident, not before.',
    'fix': 'Give experiment cookies a short max-age, scope them to the path that needs them, and treat assignment as a data decision with an owner.'}],
  'question': 'Which of your layouts reads a cookie or a header, and what did that cost you in prerendered pages?'},
 {'title': 'The framework upgrade that broke checkout on deploy',
  'context': 'A team moved a checkout app from Next.js 15 to 16 over a weekend. Local builds were green and the preview deploy looked fine on the homepage. The first production deploy returned 500 on every product and order route within a minute, and the rollback took eleven minutes because the image had already been replaced.',
  'flow': [
   {'step': 'params and searchParams are Promises now, and the route read them synchronously, which throws at request time rather than at build time.',
    'code': """// Next 15 and 16
export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;     // without the await: a runtime error on every request
}"""},
   {'step': 'middleware.ts was still in the repo, so the auth redirect that lived there stopped being the thing the framework ran first, and the rename to proxy.ts had been missed.',
    'code': """// Next 16: middleware.ts is deprecated, proxy.ts is the network boundary
export default function proxy(request: NextRequest) { /* same logic, new name */ }"""},
   {'step': 'revalidateTag was called with one argument in twelve places, so the tag invalidations logged deprecation warnings and the product pages kept the old cache lifetime.',
    'code': """revalidateTag("products");          // deprecated in 16
revalidateTag("products", "max");   // the SWR behaviour you actually wanted"""},
   {'step': 'The rollback path was a rebuild of the previous tag, which took nine minutes because the pipeline had no prebuilt previous image.',
    'code': """# what they added: keep the last two images tagged and deployable
docker pull registry/shop:previous && docker tag registry/shop:previous registry/shop:current && deploy"""}],
  'failures': [
   {'what': 'The upgrade was verified on the homepage and the build output.',
    'why': 'A build that compiles proves the types line up, not that a route renders: async params and proxy changes only fail when a request arrives, which is the one thing the homepage did not exercise.',
    'fix': 'Run a smoke test against the preview deploy that hits every route shape: a dynamic route, a route with searchParams, a form action, and one authenticated page.'},
   {'what': 'Deprecation warnings in the deploy log were ignored because the build passed.',
    'why': 'Twelve warnings about revalidateTag were the upgrade telling them exactly which call sites changed behaviour, and the only cost of reading them was a minute of log scrolling.',
    'fix': 'Treat framework deprecation warnings as a checklist item in the upgrade PR, and grep the codebase for the API rather than waiting for the warning to find you.'},
   {'what': 'The rollback needed a rebuild.',
    'why': 'A rollback that depends on a build has the same failure modes as the deploy that just broke, and it is slower exactly when the site is down.',
    'fix': 'Keep the last two images tagged and known good, and practise a rollback in staging so the command is boring.'}],
  'question': 'If this deploy went out now, which route would fail first, and how long would the rollback take?'},
]

PROJECTS = [
 {'title': 'A product page that is fast cold and live when it needs to be',
  'brief': 'Build a product page with a prerendered shell, a cached product read with a tag, a live stock count that streams behind Suspense, and an admin form that changes the price. Prove the page updates for a logged out visitor within one request.',
  'time': 'A weekend',
  'stack': 'Next.js 16 with Cache Components, SQLite or Postgres, a seed script',
  'steps': [
   {'text': 'Seed 1,000 products and build the route with generateStaticParams for the first 50.',
    'code': """export async function generateStaticParams() {
  const rows = await db.product.findMany({ select: { id: true }, take: 50 });
  return rows.map(r => ({ id: r.id }));
}"""},
   {'text': 'Cache the product read with a lifetime and a tag, and keep the stock read uncached inside Suspense.',
    'code': """"use cache"; cacheLife("hours"); cacheTag(`product:${id}`);"""},
   {'text': 'Add the admin action with a session check and updateTag, and log what it invalidated.',
    'code': """await db.product.update({ where: { id }, data: { price } });
updateTag(`product:${id}`);
log.info({ id, tag: `product:${id}` }, "invalidated");"""},
   {'text': 'Measure it: curl the page before and after a price change, and record TTFB and LCP.',
    'code': """curl -sI localhost:3000/products/42 | grep -i age
# 0 after a write, 3600 on a cold cached hit"""}],
  'done': ['A curl transcript showing the cached page and the post-write refresh.', 'A screenshot where the shell paints before the stock number arrives.', 'The route table from next build, with the product route marked static and the stock hole dynamic.', 'A sentence on which cache held the old price in the failing case.'],
  'learn': 'Caching is a decision with a name and a lifetime, and the name is what makes it undoable.'},
 {'title': 'A dashboard with four widgets that stream',
  'brief': 'Build a dashboard where four independent widgets each fetch their own data, each has its own Suspense fallback, and the page shell is prerendered. Then break it deliberately by adding a waterfall and show the measurement.',
  'time': 'A weekend',
  'stack': 'Next.js, a mock slow API with configurable latency, Playwright or a stopwatch',
  'steps': [
   {'text': 'Build the slow API with per-endpoint latency you can dial: 200ms, 400ms, 1800ms.',
    'code': """app.get("/stats/revenue", (_q, res) => setTimeout(() => res.json({ v: 4210 }), 1800));"""},
   {'text': 'Write the page with four Suspense boundaries and no shared await between them.',
    'code': """<Suspense fallback={<Card.Skeleton />}><Revenue /></Suspense>"""},
   {'text': 'Record when each widget appears, then rewrite it with sequential awaits and record again.',
    'code': """// streaming: 0.2s, 0.4s, 1.9s, shell at 0.05s
// waterfall: 0.05s shell, then everything at 2.4s"""},
   {'text': 'Add a regression test that fails if the shell takes longer than 300ms on the slow fixture.',
    'code': """expect(shellMs).toBeLessThan(300);"""}],
  'done': ['Two timing tables, streaming and waterfall, from the same fixture.', 'A screenshot of the page painting with three skeletons and one filled card.', 'A test that fails when someone adds an await above the Suspense boundaries.', 'A note on why the slowest widget does not delay the others.'],
  'learn': 'Streaming is not a setting. It is the shape of your awaits and where you put the boundaries.'},
 {'title': 'Ship it in a container, behind a CDN, with a health check that knows the build',
  'brief': 'Containerise the app with output standalone, put it behind a CDN, expose a health endpoint that reports the build id and database reachability, and run two instances to see what breaks in the cache.',
  'time': 'A weekend',
  'stack': 'Docker, a small VPS or fly.io, Caddy or nginx, Postgres',
  'steps': [
   {'text': 'Build with output standalone and write the three stage Dockerfile, then check the image size.',
    'code': """docker build -t shop . && docker images shop
# about 180MB with node:22-alpine"""},
   {'text': 'Add a health endpoint that reports the build id, the database, and the instance name.',
    'code': """export async function GET() {
  const dbOk = await db.$queryRaw`select 1`.then(() => true).catch(() => false);
  return Response.json({ ok: dbOk, build: process.env.NEXT_BUILD_ID, instance: process.env.HOSTNAME });
}"""},
   {'text': 'Run two instances behind a proxy, change a price, and watch whether the second instance serves the old one.',
    'code': """for i in 1 2 3 4; do curl -s localhost:3000/api/health | jq -r .instance; done"""},
   {'text': 'Fix what you saw: a shared cache handler, or a shorter lifetime plus a CDN purge in the deploy step.',
    'code': """// next.config.ts: cacheHandler pointing at Redis, or cacheLife("minutes")"""}],
  'done': ['A container under 250MB that starts with node server.js and no dev dependencies.', 'A health endpoint whose build id matches the deploy you just made.', 'A transcript showing the stale-instance problem and the fix that removed it.', 'A documented rollback: the previous image tag, pulled and started.'],
  'learn': 'Self-hosting Next.js is mostly the cache and the build id, not the Dockerfile.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "fundamentals", "practical", "practical",
                   "debugging", "practical", "debugging", "system design", "system design"]

VIDEOS = {
 'Server Components, Client Components, and the boundary between them': {
  'id': 'dMCSiA5gzkU',
  'title': 'Next.js 15 Tutorial - 52 - Server and Client Components',
  'channel': 'Codevolution', 'length': '6:19', 'views': '25,449',
  'why': 'Six minutes that build both kinds of component side by side and show where the directive goes, which is the part tutorials usually rush. Watch it before the boundary rules, then read the serialization error in this page and it will make sense.'},
 'The file-system router: layouts, segments and route groups': {
  'id': 'FWlUf4FEQ1M',
  'title': 'Next.js 14 Routing - 15 - Nested Layouts',
  'channel': 'Codevolution', 'length': '4:03', 'views': '122,536',
  'why': 'Shows a nested layout keeping its state while the child route changes, which is the single behaviour that decides where your header, cart and auth checks belong.'},
 'Static, dynamic and streaming: what the build decided for you': {
  'id': 'S5tjBqzs31w',
  'title': 'Next.js CSR vs SSR vs SSG vs ISR and now PPR!',
  'channel': 'ByteGrad', 'length': '34:00', 'views': '57,450',
  'why': 'The only video here that covers all four strategies plus partial prerendering in one place, with the trade-offs named. Long, so watch the ISR and PPR sections if you already know the first two.'},
 'Data fetching in server components, and the waterfall': {
  'id': 'WKfPctdIDek',
  'title': 'Next.js 15 Tutorial - 68 - Fetching Data in Server Components',
  'channel': 'Codevolution', 'length': '4:21', 'views': '26,933',
  'why': 'The shortest honest demonstration that a server component can await a query directly, with no API route in between. Pairs with the Promise.all and Suspense code on this page.'},
 'Server Actions: mutations without an API layer': {
  'id': 'DK7WqcL9Qq4',
  'title': 'Next.js Forms Are Different Now (Server Actions, useActionState, Form Component, Form Backend)',
  'channel': 'ByteGrad', 'length': '14:12', 'views': '22,919',
  'why': 'Builds a real form end to end: the action, useActionState, validation and the pending state. It does not cover authorization, which is why this page spends a worked example on it.'},
 'The four caches, tags and revalidation': {
  'id': 'VBlSe8tvg4U',
  'title': 'Next.js App Router Caching: Explained!',
  'channel': 'Vercel', 'length': '25:22', 'views': '135,623',
  'why': 'From the team that builds it, with the layers drawn out and the tag mechanics shown. Twenty five minutes is the right length for the topic that causes most stale-data bugs.'},
 'Route handlers, proxy and the runtime you are on': {
  'id': 'xSXYG4dVOlc',
  'title': 'Next.js Middleware: When to use it and when to avoid',
  'channel': 'this.stephie', 'length': '4:14', 'views': '5,568',
  'why': 'A small channel with a small audience, and the only video found that argues about when middleware is the wrong tool, which is the point most tutorials skip. Four minutes, and it pairs with the proxy.ts section above.'},
 'Shipping it: build output, environment variables, self-hosting': {
  'id': 'kCRDidMJRsY',
  'title': 'The Ultimate Guide to Self-Hosting Next.js (Hetzner & Coolify)',
  'channel': 'Jan Marshal', 'length': '28:17', 'views': '39,530',
  'why': 'A full self-host walkthrough on a real VPS: build, container, reverse proxy, SSL, deploy hooks. Use it for the deployment shape, and keep this page open for the build-time environment variable trap it does not dwell on.'},
}

DIAGRAMS = {"concept": {
  'Server Components, Client Components, and the boundary between them': {
    'svg': chain([
      {'t': 'Request for /orders/42', 's': 'the router resolves the segment tree', 'f': 'fails here: a layout above it reads a cookie, so the whole route renders per request'},
      {'t': 'Server Components run', 's': 'async, with direct database access', 'f': 'fails here: a client component imports the db module, so the query runs in the browser with no env'},
      {'t': 'RSC payload is built', 's': 'the tree plus serialized props', 'f': 'fails here: a function or class instance passed as a prop cannot be serialized, so the render throws'},
      {'t': 'HTML and payload ship', 's': 'the shell paints before any JS runs', 'f': 'fails here: a whole database row in props makes the inlined payload heavier than the HTML'},
      {'t': 'Client hydrates', 's': 'client components attach their handlers', 'f': 'fails here: a Date or random value in render does not match the server HTML'},
    ]),
    'caption': 'One request across the boundary, and the five places it breaks.',
    'steps': steps(
      ('Request for a URL', 'resolves the folder tree into server and client pieces', 'a params object, a Promise in Next 15 and later', 'a runtime API read in a shared layout makes every route dynamic, so nothing prerenders and the CDN hit rate collapses'),
      ('Server Components run', 'do the data work with direct access, no API layer', 'a rendered element tree, not HTML yet', 'a database module imported into a client component bundles the driver into the browser and fails on a missing env var'),
      ('RSC payload is built', 'serializes props crossing into client components', 'a compact tree with placeholders for client components', 'a callback or class instance in props throws "Functions cannot be passed directly to Client Components" at render time'),
      ('HTML and payload ship', 'lets the browser paint before JavaScript arrives', 'an HTML document with the payload inlined', 'passing whole rows instead of the four fields used inflates the document on every page view'),
      ('Client hydrates', 'attaches event handlers to the existing markup', 'an interactive page', 'a timezone-dependent formatter or Math.random in render produces a hydration mismatch that only some users see'),
    ),
  },
  'The four caches, tags and revalidation': {
    'svg': chain([
      {'t': 'Browser router cache', 's': 'what a back navigation serves', 'f': 'fails here: the back button shows a page from ten minutes ago while the network copy is fresh'},
      {'t': 'CDN edge', 's': 'prerendered HTML with a max age', 'f': 'fails here: age counts up to the full lifetime, so a deploy stays invisible to visitors'},
      {'t': 'Full route cache', 's': 'the prerendered page and payload', 'f': 'fails here: a runtime API anywhere in the tree leaves nothing to store'},
      {'t': 'Data cache ("use cache")', 's': 'entries keyed by arguments and captured values', 'f': 'fails here: no cacheTag, so nothing can name the entry you need to invalidate'},
      {'t': 'Invalidation', 's': 'updateTag, revalidateTag, revalidatePath', 'f': 'fails here: the tag name in the writer does not match the reader, so the write never reaches the cache'},
    ]),
    'caption': 'Four copies of one page, and the five ways the newest one never arrives.',
    'steps': steps(
      ('Browser router cache', 'serves prefetched and visited routes without a request', 'a rendered payload, from memory', 'a stale entry survives a deploy until a hard reload, so the fix is a versioned build id in the payload or a router refresh after a mutation'),
      ('CDN edge', 'answers most requests without touching the origin', 'HTML and static assets with cache headers', 's-maxage longer than your tolerance means a price change waits out the whole window: keep it short and revalidate on write'),
      ('Full route cache', 'holds prerendered pages produced at build time', 'the same HTML plus the RSC payload', 'a cookie read anywhere in the tree means there is nothing to prerender, which is why a variant test can silently undo a static site'),
      ('Data cache', 'holds whatever a "use cache" function returned', 'one entry per argument set and captured value', 'an entry with no tag can only expire on time, so a manual price fix shows the old value until the profile runs out'),
      ('Invalidation', 'tells the layers that their copy is old', 'updateTag for read-your-writes, revalidateTag with a profile for stale-while-revalidate', 'one typo in a tag name is silent: the write succeeds, the page keeps serving old data, and only a curl of the age header shows it'),
    ),
  },
}}
BODIES = {
 0: "A Server Component runs only on the server. It can be async, it can query the database directly, and it ships no JavaScript of its own, which is why the default in the app router is a server component and the client boundary is opt in. A Client Component starts with the use client directive, runs on the server for the initial HTML and then again in the browser, and ships its code and its dependencies. The directive marks a boundary rather than a file: everything imported below it becomes part of the client bundle, so a single use client at the top of a tree pulls the whole subtree to the browser. That is why the pattern is to keep the boundary low and small, a single interactive island such as a search box or a cart button, and to pass it server rendered children rather than making the parent a client component. Props crossing the boundary have to be serialisable, so a function, a Date or a database row with a class instance cannot cross, and that constraint is a useful signal that the boundary is in the wrong place. The mistake people make is marking a layout as a client component to get one interactive element, which turns every page under it into client rendered code and quietly undoes the reason for using the framework.",
 1: "The app directory is the router, and the file names are the contract. A folder is a URL segment, page.tsx is the UI for that URL, layout.tsx wraps that segment and everything under it and does not re-render when you navigate between its children, loading.tsx is the Suspense fallback for the segment, error.tsx is its error boundary, not-found.tsx is its 404, and route.ts is an HTTP handler for the same path. A folder in brackets is a dynamic segment, a folder with three dots inside brackets catches the rest of the path, and a folder in parentheses groups files without adding a segment so two sections can have different layouts over the same URL space. template.tsx looks like a layout but remounts on every navigation, which is what you want for a per page analytics event or an enter animation. Then the rules that decide whether the structure is right: a layout cannot read the search params of the page below it, a page is the only file that receives the params, and a shared piece of UI belongs in a component rather than in a layout if it needs the current route. The mistake people make is putting a data fetch in a layout for data the page needs, which runs for every child route and cannot be revalidated per page.",
 2: "Every route ends up in one of three states and the build prints which. Static means the HTML and the React Server Component payload were produced at build time and are served from the CDN, so the response is fast and the data is as fresh as the last build or revalidation. Dynamic means the route runs on the server for every request, which is what a per user dashboard or a search page needs. Streaming means a prerendered shell goes out immediately and the slow parts arrive as they resolve, which is the state you get for free when a slow component sits inside Suspense. What decides the state is the set of dynamic APIs the route touches: cookies, headers, search params and a fetch with no-store all opt the route into dynamic rendering, and the surprise is usually a small call deep in a component that opts an entire page out of static generation. Reading the build output is the first step of any performance conversation, because it tells you which of your pages are actually being served from the edge and which are paying for a render on every request. The mistake people make is assuming a page is static because it has no obvious dynamic call, when a cookie read three components down made it dynamic months ago.",
 3: "In a server component data fetching is a line of code: await the call and render the result, with no client side fetching library and no loading spinner unless you add Suspense. The trap is the waterfall, where two awaits that do not depend on each other run one after the other, so a page that needs three independent calls takes the sum of their latencies rather than the maximum. Promise.all starts them together, and a Suspense boundary around a slow component lets the rest of the page stream while it resolves, which is usually better than blocking the whole route. Fetch is extended with caching semantics, so the same URL fetched twice in one render is deduplicated, and the cache option decides whether the result is stored, revalidated on a timer, or refetched every time. Where the data comes from matters less than where the boundary is: a server component can query the database directly, and going through your own API route adds a network hop and a second serialisation for no benefit. The mistake people make is putting every slow call behind one Suspense boundary at the top of the page, which gives the user a blank screen until the slowest call finishes and none of the streaming benefit.",
 4: "A Server Action is an async function marked use server that a form or a button can call as if it were local, and under the hood it compiles to a POST to the current route carrying an action id and serialised arguments. That is the whole mental model: it is a public endpoint with a generated name, so it needs the same treatment as one, which means validating the input, checking the session and the permission inside the function rather than trusting that the form only renders for allowed users, and returning a result the UI can display. Progress and error states come from the form hooks, so a submit button can show pending and an error can be rendered next to the field instead of replacing the page. Revalidation is explicit: an action that changes data calls the revalidation for the paths or tags it affected, and without it the user sees the old value until a reload. Actions are also the place to put the mutation that needs several writes, because the whole function runs on the server in one request, so a transaction belongs there rather than in a client handler that makes three calls. The mistake people make is treating the action as trusted because it was defined in the same codebase, when anyone can post to it with any arguments.",
 5: "Four layers hold a copy of your page and each has its own lifetime, which is why a stale value can survive a deploy. The router cache lives in the browser and decides what the back button serves. The CDN in front of the deployment holds the prerendered HTML and payload. The full route cache on the server holds the prerendered result of a static route. The data cache holds the result of individual fetches and database calls. Tags and paths are the invalidation keys: revalidatePath invalidates by route and revalidateTag invalidates everything that was fetched with that tag, and the tag is what makes a targeted invalidation possible when one product changes rather than the whole catalogue. The subtlety is scope, since a revalidation inside a server action applies to the request that ran it, while a revalidation from a route handler or a webhook applies globally, and a client side router refresh only clears the browser layer. The mistake people make is setting a short revalidate everywhere to feel safe, which turns a static page into a render on every request and removes the reason for prerendering it.",
 6: "route.ts exports GET, POST and the rest for real HTTP endpoints: a payment provider's webhook, an OAuth callback, a file download, anything a browser or another server calls directly. The proxy file, which is middleware.ts before Next 16 and proxy.ts after, runs before a request reaches a route or a page, and it is the right place for a redirect, a locale header or a coarse session check, not for the authorisation decision, because it does not know what the handler does and its matcher can miss a path. The runtime is a per route decision: the node runtime gives you the database driver, the filesystem and long lived connections, the edge runtime gives you a fast start and web standard APIs only, and importing a node only module into an edge route fails at build time or at request time depending on the module. Pick node for anything that talks to a database and edge for a redirect or a lightweight personalisation, and declare it explicitly rather than relying on the default. The mistake people make is putting a database call in the proxy to check a session, which either fails on the edge runtime or adds a round trip to every request including static assets.",
 7: "next build writes the build output and prints the table that tells you which routes are static and which are dynamic, which is the first artefact to read before optimising anything. The standalone output writes a minimal server with only the dependencies it needs, which is what you copy into a container rather than the whole node_modules tree. Environment variables are split by prefix for a reason: only the ones marked public are inlined into the client bundle, so a secret without the prefix stays on the server, and a secret with the prefix is published to every browser, which is a mistake that survives code review because the code looks identical either way. Runtime configuration is the other half, since a value baked at build time cannot change per environment, so anything that differs between staging and production has to be read at request time rather than inlined. Then the operational parts: a health endpoint, a graceful shutdown that drains, and a check that the deployment actually serves the new build rather than a cached one. The mistake people make is building one image and promoting it through environments while the public variables were inlined at build time, so staging's API URL ships to production.",
}

for index, body in BODIES.items():
    PAGE["concepts"][index]["body"] = body

C = []

C.append({
 "name": "Rendering modes: SSR, SSG, ISR and CSR",
 "lang": "tsx",
 "body": "The four names describe when the HTML is produced, and the app router replaced the per page choice with a per route inference, so the useful skill is knowing what makes a route take each mode. Static generation produces the HTML at build time and serves the same bytes to everyone, which is the fastest option and the right one for a marketing page or a product detail page that changes hourly. Incremental static regeneration keeps the static delivery and adds a revalidation window, so the first request after the window gets the stale copy and a background render refreshes it, which is the right trade for a catalogue of ten thousand pages. Server side rendering produces the HTML per request, which is what you need when the response depends on the caller, and the cost is a render on every hit. Client side rendering ships a shell and fetches in the browser, which is the old single page app model, and it is now the exception rather than the default because it costs a waterfall and a blank first paint. Then the detail that decides most real pages: a route can be static and still contain a dynamic hole, because a component inside Suspense can read cookies and stream in while the shell is prerendered. The mistake people make is choosing a mode per page by hand in a config, when the framework infers it from the code and a stray dynamic call has already overridden the choice.",
 "code": """// the mode is inferred from what the route touches, and each can be forced explicitly
export const dynamic = "force-static";      // prerender at build, ignore dynamic APIs
export const revalidate = 3600;             // ISR: refresh at most once an hour
// export const dynamic = "force-dynamic";  // render on every request

import { Suspense } from "react";
import { cookies } from "next/headers";

// a static shell with a dynamic hole: the page is prerendered, this part streams
async function Personalised() {
  const session = (await cookies()).get("session")?.value;
  return <span>{session ? "welcome back" : "sign in"}</span>;
}

export default async function Page() {
  const products = await listProducts();      // cached at build, revalidated hourly

  return (
    <main>
      <h1>Catalog</h1>
      <Suspense fallback={<span>loading your session</span>}>
        <Personalised />
      </Suspense>
      <ul>
        {products.map((p) => (
          <li key={p.id}>{p.name}</li>
        ))}
      </ul>
    </main>
  );
}

async function listProducts() {
  return [{ id: "p-1", name: "Running shoes" }];
}""",
})

C.append({
 "name": "Metadata and SEO",
 "lang": "tsx",
 "body": "Metadata in the app router is exported from the page or generated from its data, and the framework merges it from the root layout down, which means a title set in a layout is inherited and a page can override it. The static export is an object for a page whose metadata does not depend on the data, and generateMetadata is an async function for a page whose title comes from the record it just fetched, which is the common case for a product or an article. Then the parts that decide whether the page is found and how it looks when shared: a canonical URL so a filtered listing does not compete with itself, open graph images and descriptions because the link preview is often the first impression, and structured data as JSON-LD for the entities a search engine understands, such as a product with a price and availability. The technical half matters as much: a sitemap generated from the same data as the routes, a robots policy that keeps the account pages out of the index, and the knowledge that a page which only renders on the client shows the crawler an empty shell unless it is prerendered or streamed. The mistake people make is generating a title from a database field without a fallback, so a missing value produces a page titled undefined and a search result nobody clicks.",
 "code": """// app/products/[slug]/page.tsx
import type { Metadata } from "next";

type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { slug } = await params;
  const product = await getProduct(slug);
  if (!product) {
    return { title: "Product not found" };
  }
  const title = product.name || "Product";
  return {
    title,
    description: product.summary || "View this product",
    alternates: { canonical: "https://shop.example.com/products/" + slug },
    openGraph: { title, description: product.summary, images: [product.imageUrl], type: "website" },
  };
}

export default async function Page({ params }: Props) {
  const { slug } = await params;
  const product = await getProduct(slug);
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product?.name,
    offers: { "@type": "Offer", price: (product?.priceCents ?? 0) / 100, priceCurrency: "INR" },
  };

  return (
    <article>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <h1>{product?.name ?? "Product"}</h1>
    </article>
  );
}

async function getProduct(slug: string) {
  return { name: "Running shoes", summary: "Lightweight road shoe", imageUrl: "/shoe.png", priceCents: 420000, slug };
}

// app/sitemap.ts: the same data as the routes, so they cannot drift
export default async function sitemap() {
  const products = await listSlugs();
  return products.map((slug) => ({
    url: "https://shop.example.com/products/" + slug,
    lastModified: new Date(),
    changeFrequency: "weekly" as const,
    priority: 0.7,
  }));
}

async function listSlugs() {
  return ["running-shoes", "trail-shoes"];
}""",
})

C.append({
 "name": "Hydration errors",
 "lang": "tsx",
 "body": "Hydration is React attaching to the HTML the server already sent, and it fails when the markup the client produces does not match that HTML, which is why the error says the tree hydrated but the attributes did not match. The causes are all about something that differs between the two runs. A date formatted with the server's timezone and the browser's. A random value or an id generated at render. A value read from local storage or a cookie during render. A browser extension injecting markup into the body. A component that renders differently when the window exists. The fix is to make the first client render produce exactly what the server produced, and to move the differing value into an effect that runs after hydration, or to suppress hydration for a subtree whose content is genuinely client only. Then the cost of getting it wrong: React throws away the server HTML for the mismatched subtree and re-renders it on the client, which is a flash, a layout shift and a slower first paint, and in production the error is often swallowed into a console warning that nobody sees. The mistake people make is silencing the warning with a suppressHydrationWarning on a large subtree, which hides a real mismatch across the whole page instead of fixing the one value that differs.",
 "code": """// app/components/local-time.tsx
"use client";

import { useEffect, useState } from "react";

// the server cannot know the browser's timezone, so the first render must match the server
export function LocalTime({ iso }: { iso: string }) {
  const [formatted, setFormatted] = useState<string | null>(null);

  useEffect(() => {
    setFormatted(new Date(iso).toLocaleString());
  }, [iso]);

  return <time dateTime={iso} suppressHydrationWarning>{formatted ?? iso}</time>;
}

// a random or time based value must not be part of the first render
export function IdBadge() {
  const [id, setId] = useState("");
  useEffect(() => {
    setId(crypto.randomUUID().slice(0, 8));
  }, []);
  return <span>{id || "pending"}</span>;
}

// browser only state, read after mount, never during render
export function ThemeLabel() {
  const [theme, setTheme] = useState<"light" | "dark" | null>(null);
  useEffect(() => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "dark" : "light");
  }, []);
  return <span>{theme ?? "light"}</span>;
}

// and the pattern that causes it: reading storage during render
export function BadExample() {
  // const theme = localStorage.getItem("theme");   <- different on server and client
  return <span>theme</span>;
}""",
})

PAGE["concepts"].extend(C)

PAGE["mistakes"].extend([
 {
  "title": "A use client at the top of the tree",
  "wrong": "The layout is marked as a client component so one interactive button works, and every page under it becomes client rendered code that ships to the browser.",
  "right": "Keep the boundary low: a small client component for the interactive part, passed the server rendered children it needs.",
  "why": "The directive marks a boundary, not a file. Everything imported below it joins the client bundle, so one line at the top of a layout undoes the server rendering for the whole application.",
 },
 {
  "title": "Silencing a hydration warning with a wide suppress",
  "wrong": "The mismatch warning is suppressed on a large subtree so the console stays clean, and the real difference between the server and client render stays in the page.",
  "right": "Find the value that differs, move it into an effect, and suppress only on the single element whose text is genuinely environment dependent.",
  "why": "Suppressing hides the symptom and keeps the cost: React still discards and re-renders the mismatched subtree, so the flash and the layout shift remain.",
 },
])

PAGE["interview"].extend([
 {"q": "What decides whether a page is static or dynamic in the app router?",
  "a": "The dynamic APIs the route touches. cookies, headers, search params and a fetch with no-store opt the route into dynamic rendering, and the build output tells you which state each route ended up in. A route can be static with a dynamic hole, where a component inside Suspense reads the dynamic value and streams in while the shell is prerendered."},
 {"q": "When would you choose ISR over SSR?",
  "a": "When the same page can be shared by everyone and the data tolerates being a little old: a catalogue, a product page, a blog. ISR serves a static copy and revalidates on a timer or a tag, so most requests never hit the server. SSR is for responses that depend on the caller, such as a dashboard or a search page, where a shared copy would be wrong."},
 {"q": "How do you keep a page indexable when part of it is client rendered?",
  "a": "Prerender or stream the content that matters, so the crawler receives it in the HTML. Metadata comes from generateMetadata, with a canonical URL, an open graph image and JSON-LD for the entities. A sitemap generated from the same data as the routes keeps the URLs in sync, and a client only page that fetches after mount is the case that fails."},
 {"q": "What causes a hydration mismatch, and what does it cost?",
  "a": "Anything that differs between the server render and the first client render: a timezone dependent date, a random id, storage read during render, a browser extension. React discards the mismatched subtree and re-renders it on the client, which is a flash, a layout shift and lost server rendering, and in production it is often only a console warning."},
 {"q": "Why is a secret read at build time a security problem?",
  "a": "Because a variable with the public prefix is inlined into the client bundle at build time, so it ships to every browser and cannot be changed without a rebuild. A secret without the prefix stays on the server. The trap is that one image promoted through environments carries the build time value into production, so runtime configuration belongs in a request time read."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "practical", "debugging", "practical"])
