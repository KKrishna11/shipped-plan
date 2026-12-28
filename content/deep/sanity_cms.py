# -*- coding: utf-8 -*-
"""Deep page: Sanity CMS."""
from diagrams import chain, steps

PAGE = {
 'title': 'Sanity CMS',
 'standfirst': 'A content backend where the schema is code you deploy and the query is a language you send, not an API you call.',
 'what': {
  'plain': 'Sanity is a hosted content platform: a document store called the Content Lake, a Studio you run as a React app, a schema defined in TypeScript, and GROQ, a query language you send over HTTP. Content is JSON documents with references between them, and the same documents feed a website, an app and a search index. You do not get an admin panel someone else designed; you get primitives and build the editing experience yourself.',
  'picture': 'A team builds a marketing site on a headless CMS with fixed content types. Marketing wants a page that lists case studies by industry, with a related quote pulled from another document. The fixed types cannot express it, so a developer ships a plugin, then a second content type that duplicates the quote. On Sanity the same request is a schema change and a GROQ projection, both of which are code in the repo.',
  'aside': 'The trade is that you own the Studio: schema, validation, previews and the deploy. That is more work up front than clicking a content model together, and it is why the model stops fighting you in month six.',
 },
 'why': {
  'problem': 'Content lives in more than one place: a page, an app, a PDF, a landing page built by marketing. A traditional CMS couples content to the rendering, so every new surface needs the content copied, and every copy drifts. Meanwhile the editing experience is fixed, so an editor cannot be given a workflow that matches how the team actually works.',
  'before': 'Before headless content platforms, the usual answer was a monolithic CMS with a template layer, or a database with a bespoke admin built on top. The first couples content to one renderer; the second is a project in itself, and the admin is usually the part nobody has time to maintain.',
  'aside': 'The price of decoupling is that nothing renders for you: you get JSON and a query language, and the cache, preview and publish story becomes your design decision.',
 },
 'concepts': [
  {'name': 'The content lake: documents, not pages',
   'body': 'Everything is a document with an _id, an _type and a _rev. There are no tables and no columns: two documents of the same type can carry different fields, which is a gift for content and a trap for code that assumes a shape. Documents are addressed by id, and a page in your site is a projection over several documents, not a row. The _rev matters: it is the revision token that makes an update conditional, and ignoring it is how two editors overwrite each other. The other consequence is that nothing enforces the shape at read time. A field you added last month is missing on every document written before it, so a component that reads it has to cope with undefined rather than trusting the schema. The lake holds history in its own way too: every document has created and updated timestamps, and a draft is a separate document rather than a column, which is why reading drafts is a choice you make per query instead of a permission you hold.',
   'lang': 'javascript',
   'code': """// A document in the Content Lake, as the API returns it
{
  "_id": "9f2c-case-study-acme",
  "_type": "caseStudy",
  "_rev": "T7x9k2mQ",
  "_createdAt": "2026-11-02T09:14:00Z",
  "_updatedAt": "2026-12-18T16:02:11Z",
  "title": "Cutting checkout latency at Acme",
  "slug": { "_type": "slug", "current": "acme-checkout" },
  "industry": { "_type": "reference", "_ref": "industry-retail" },
  "body": [ /* portable text blocks */ ]
}

// The page you render is a projection, not a row: one query returns the
// fields this component needs, with the reference already dereferenced.
const doc = await client.fetch(
  `*[_type == "caseStudy" && slug.current == $slug][0]{
     title,
     "industry": industry->name,
     "updated": _updatedAt
   }`,
  { slug }
);

// A document written before "industry" existed has no field at all, so the
// component reads it as absent rather than assuming it is there.
const industry = doc?.industry ?? "unclassified";"""},
  {'name': 'Schema as code: defineType and defineField',
   'body': 'The schema is a TypeScript file set that the Studio imports, so content types are versioned with the code that renders them. defineType declares a document or object type, defineField declares a field with its validation, and the Studio builds the editing form from that. Validation runs in the Studio and can be bypassed by a direct API write, so anything that matters also needs a check in your app or a webhook that rejects it. A schema change is a deploy, which means it can be reviewed like any other change, and it means the Studio build fails if a field references a type that no longer exists. Two details repay the reading: a field type is a plugin, so slug, image, reference and block all come from the platform, and anything else is a package you add; and the preview config is what an editor sees in a list, so spending five minutes on it changes how the Studio feels to use. The habit that keeps schemas healthy is naming fields for the editor rather than for the database, because the field name is the label unless you override it.',
   'lang': 'typescript',
   'code': """import { defineType, defineField } from "sanity";

export const caseStudy = defineType({
  name: "caseStudy",
  title: "Case study",
  type: "document",
  fields: [
    defineField({
      name: "title", title: "Headline", type: "string",
      validation: (r) => r.required().max(90),
    }),
    defineField({
      name: "slug", title: "URL slug", type: "slug",
      options: { source: "title", maxLength: 96 },
      validation: (r) => r.required(),
    }),
    defineField({
      name: "industry", title: "Industry", type: "reference",
      to: [{ type: "industry" }],
      validation: (r) => r.required(),
    }),
    defineField({
      name: "publishedAt", title: "Published", type: "datetime",
      initialValue: () => new Date().toISOString(),
    }),
    defineField({
      name: "body", title: "Body", type: "array",
      of: [{ type: "block" }, { type: "image", options: { hotspot: true } }],
    }),
  ],
  orderings: [
    { name: "published", title: "Newest first",
      by: [{ field: "publishedAt", direction: "desc" }] },
  ],
  preview: {
    select: { title: "title", subtitle: "industry.name" },
  },
});"""},
  {'name': 'Content modelling: the shape that survives editors',
   'body': 'A content model is judged on three things: what an editor can express without a developer, what the front end can render without guessing, and what a migration can change later. The habits that pass all three. Model the question, not the page: an array of typed section blocks beats forty optional fields, because each block type has its own component and the front end renders a known set. Make required exactly the fields a component assumes, and let the rest be genuinely optional. Reference anything reused, so a quote or an author lives once. Use portable text for prose, not a rich string in a plain text field, because portable text keeps structure that a component can style. Group and label fields for the editor, since the schema is the entire editing experience. And never rename a field in place on a large dataset: add the new one, migrate, then remove the old one, so a half-migrated dataset still renders. The tell that a model has gone wrong is a document type with a field only one team ever fills, which usually means a separate type is hiding inside it.',
   'lang': 'typescript',
   'code': """import { defineType, defineField, defineArrayMember } from "sanity";

// Structure as typed blocks, not forty optional fields.
export const caseStudy = defineType({
  name: "caseStudy",
  type: "document",
  groups: [
    { name: "content", title: "Content", default: true },
    { name: "meta", title: "Publishing" },
  ],
  fields: [
    defineField({ name: "title", type: "string", group: "content",
      validation: (r) => r.required().max(90) }),
    defineField({
      name: "sections", type: "array", group: "content",
      of: [
        defineArrayMember({ type: "textSection" }),
        defineArrayMember({ type: "quoteSection" }),
        defineArrayMember({ type: "imageSection" }),
      ],
      validation: (r) => r.required().min(1),
    }),
    defineField({ name: "publishedAt", type: "datetime", group: "meta" }),
  ],
});

// Prose stays portable text, so the renderer can style marks and links.
export const textSection = defineType({
  name: "textSection",
  type: "object",
  fields: [defineField({
    name: "body", type: "array",
    of: [defineArrayMember({
      type: "block",
      marks: {
        annotations: [
          { name: "link", type: "object", title: "Link",
            fields: [{ name: "href", type: "url" }] },
        ],
      },
    })],
  })],
});

// The tell: a field only one team fills is a type waiting to be split out.
// *[_type == "caseStudy" && count(sections) == 0]   -- documents to migrate"""},
  {'name': 'References and the graph: joins without a join',
   'body': 'A reference is a field with an _ref pointing at another document id. There is no join in the storage layer; the query dereferences it with -> and you get the target document inline. That is how content is normalised without a relational schema: the quote lives once, and every case study references it. The cost is referential integrity: nothing stops a document from being deleted while ten others point at it, so you either block deletes, use weak references for optional links, or write a check that walks the references before a delete. The direction of the reference is a modelling decision worth making deliberately: point from the many to the one, because a query that filters on a reference can use it, while a field holding an array of ids on the target grows without bound. Arrays of references are for ordered lists where the order belongs to the parent, like a page of featured studies. When a dereference returns null, that is a dangling reference, and the page has to render the absence rather than crash on a property of null.',
   'lang': 'javascript',
   'code': """// GROQ dereferences references with ->, at query time
*[_type == "caseStudy" && slug.current == $slug][0]{
  title,
  "industry": industry->{ name, slug },
  "quotes": quotes[]->{ text, "author": author->name },
  body
}

// A weak reference: a string with _weak: true, so a delete is not blocked
{ "_type": "reference", "_ref": "author-4471", "_weak": true }

// A dangling reference returns null, so the page renders the absence
const quotes = (doc.quotes ?? []).filter(Boolean);

// Before deleting a quote, find everything that points at it
const users = await client.fetch(
  `*[references($id)]{ _id, _type, title }`,
  { id: "quote-acme-latency" }
);
if (users.length === 0) await write.delete("quote-acme-latency");"""},
  {'name': 'GROQ: querying with projections',
   'body': 'GROQ is a query language built for JSON: filters in brackets, projections in braces, and pipe stages for ordering, slicing and scoring. You ask for exactly the fields you need, so the response is the shape your component renders, which removes a mapping layer. Parameters are passed separately and never interpolated into the query string. The one habit that matters: filter before projecting and slice after sorting, because the order of the pipeline is the cost model. Three more things make the difference between a query that is fast and one that is not. A filter on a field that is not indexed scans, so the fields you filter on most are worth an index in the schema. A dereference inside a filter forces the join for every candidate document, so filter on the plain field where you can. And a slice bounds the response, which matters because the API returns whole documents when you ask for them, and a hundred case studies with bodies is a megabyte on a page that shows titles. The projection is also a contract: the fields named here are the fields the component may use.',
   'lang': 'javascript',
   'code': """import { createClient } from "@sanity/client";
const client = createClient({ projectId: "abc123", dataset: "production",
  apiVersion: "2025-02-19", useCdn: true });

const query = `*[_type == "caseStudy" && defined(publishedAt)]
  | order(publishedAt desc)[0...10]{
    title,
    "slug": slug.current,
    "industry": industry->name,
    "quoteCount": count(quotes)
  }`;

const rows = await client.fetch(query);          // parameters, never concatenation

// Filter on the plain field, then dereference in the projection only:
// slow  -- *[_type == "caseStudy" && industry->slug.current == $industry]
// fast  -- *[_type == "caseStudy" && industry._ref == $industryId]
const byIndustry = await client.fetch(
  `*[_type == "caseStudy" && industry._ref == $industryId]
     | order(publishedAt desc)[0...20]{ title, "slug": slug.current }`,
  { industryId: "industry-retail" }
);

// One request for a count, rather than fetching rows to measure them
const total = await client.fetch(`count(*[_type == "caseStudy"])`);"""},
  {'name': 'Mutations, patches and the write API',
   'body': 'Writes go through the mutations API: create, createOrReplace, patch, delete, batched in a transaction when they must land together. A patch is a set of operations (set, unset, inc, insert) applied to one document, and it is the safest way to change a field because it does not replace the whole document with a stale copy. Every write needs a token with the right role, and that token is a secret: it belongs on the server, never in a browser bundle. Conditional writes use the revision to avoid a lost update, which is the difference between a retry and an overwrite. Two properties make retries safe. A create with an explicit _id is idempotent, so a retried import does not duplicate a document, while a create without one gets a fresh id every time. And a transaction either lands entirely or not at all, which is what you want when a page and the redirect that points at it must agree. Bulk work belongs in a script that reads in pages and writes patches, not in a loop of single requests, because each request has its own round trip and its own rate budget.',
   'lang': 'javascript',
   'code': """// Server only: the token has write access to the dataset
const write = createClient({ projectId: "abc123", dataset: "production",
  apiVersion: "2025-02-19", token: process.env.SANITY_WRITE_TOKEN, useCdn: false });

// A patch changes one field without replacing the document
await write.patch("case-study-acme").set({ featured: true }).commit();

// A transaction: all of it lands or none of it does
await write.transaction()
  .create({ _type: "redirect", from: "/old", to: "/new" })
  .patch("page-home", (p) => p.set({ heroCaseStudy: { _type: "reference", _ref: "case-study-acme" } }))
  .commit();

// A conditional write: only if the revision is still the one you read
await write.patch("case-study-acme").ifRevisionId(rev).set({ title: next }).commit();

// An idempotent create: the same id twice is one document
await write.createIfNotExists({ _id: "redirect-old-home", _type: "redirect",
  from: "/old-home", to: "/" });

// Increment without reading first, so two writers cannot lose each other
await write.patch("case-study-acme").inc({ viewCount: 1 }).commit();"""},
  {'name': 'Drafts, preview and publishing',
   'body': 'A draft is a second document whose id starts with drafts., so editing never touches what the site serves. Publishing promotes the draft over the published document, and the published id keeps serving traffic until that moment. Reading drafts needs a token and a perspective that includes them, which is why preview is a server-side or token-bearing path and never a public query. The trap is a preview deployment that leaks the token to the browser, or a public query that accidentally reads drafts and shows half-written content. The lifecycle detail that catches people is what happens after publish: the draft document is gone, so an editor who keeps typing after a publish is editing a fresh draft that is now ahead of the published version, which is correct but looks like the publish did not take. The other detail is deletion: deleting a published document while a draft exists leaves the draft, which then publishes back to life. Both are reasons to treat publish as a step with a state, not a button that fires an event.',
   'lang': 'javascript',
   'code': """// Published content, safe for a public CDN: drafts are invisible
const published = createClient({ projectId, dataset, apiVersion, useCdn: true });
await published.fetch('*[_type == "caseStudy"][0]');

// Preview: server side only, with a read token and the drafts perspective
const preview = createClient({ projectId, dataset, apiVersion,
  token: process.env.SANITY_READ_TOKEN, useCdn: false,
  perspective: "previewDrafts" });
await preview.fetch('*[_type == "caseStudy"][0]');   // the draft, if one exists

// Publish one draft by hand: promote it over the published document
await write.transaction()
  .patch("case-study-acme", (p) => p.set({ _id: "case-study-acme" }))
  .delete("drafts.case-study-acme")
  .commit();

// What is still unpublished, which is the editor's real to-do list
const pending = await preview.fetch(
  `*[_id in path("drafts.**")]{ _id, "published": _id in path("drafts.**") }`
);"""},
  {'name': 'Live preview and real-time updates',
   'body': 'Two different features share the word real-time. Live preview is the Studio showing your actual site in an iframe, pointed at a preview route, so an editor types on the left and sees the page on the right. Real-time updates are the listener: a query subscribed over a streaming connection that fires when a mutation touches its result, which is what makes the preview update without a refresh. Both depend on drafts being visible to the reader, so the listener needs the same token and the same previewDrafts perspective as the preview fetch, and it must live on the server or in a route that a signed editor session reaches. The costs are connection and noise. Each open preview holds a streaming connection, and a listener fires per mutation, so a paragraph being typed is a burst of events: debounce the refresh, and re-fetch the query rather than patching state by hand from each event. And always unsubscribe when the editor closes the tab, because a leaked listener keeps a connection open for as long as the process lives.',
   'lang': 'typescript',
   'code': """// app/preview/[...path]/Preview.tsx  (client component behind an editor session)
import { useEffect, useState } from "react";
import { createClient } from "@sanity/client";

const client = createClient({
  projectId: process.env.NEXT_PUBLIC_SANITY_PROJECT_ID!,
  dataset: "production",
  apiVersion: "2025-02-19",
  useCdn: false,                       // a CDN would answer with the cached copy
});

const QUERY = `*[_type == "caseStudy" && slug.current == $slug][0]{ title, body }`;

export function Preview({ slug }: { slug: string }) {
  const [doc, setDoc] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    // the token stays on the server: this route hands the draft JSON down
    const load = () => fetch(`/api/preview?slug=${slug}`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setDoc)
      .catch((e) => setError(String(e.message)));

    load();
    const sub = client
      .listen(QUERY, { slug })
      .subscribe({
        next: (event) => {
          if (event.type !== "mutation") return;
          clearTimeout(timer);
          timer = setTimeout(load, 250);   // a typed paragraph is a burst
        },
        error: (e) => setError(String(e.message)),
      });

    return () => { clearTimeout(timer); sub.unsubscribe(); };
  }, [slug]);

  if (error) return <p>Preview failed: {error}</p>;
  if (!doc) return <p>Loading draft</p>;
  return <article><h1>{doc.title}</h1></article>;
}"""},
  {'name': 'Webhooks, revalidation and the cache boundary',
   'body': 'A headless CMS does not know what your site cached, so publishing changes nothing until something tells the site. The mechanism is a webhook: Sanity sends a filtered payload on create, update or delete, your endpoint verifies the signature, works out which paths or tags are affected, and revalidates them. Without it you either cache nothing and pay on every request, or cache for a fixed time and show content that is minutes stale. The filter belongs in the webhook configuration so you are not woken for every change in the dataset. Three operational details decide whether it holds up. The endpoint must be idempotent, because a webhook can be delivered more than once and a revalidation twice is harmless while a write twice is not. It must answer quickly, because a slow endpoint is retried and retries pile up. And it must survive a deployment gap: a webhook that fires while the site is mid-deploy has to be safe to lose, which is why the tag strategy is better than a list of URLs someone has to maintain.',
   'lang': 'typescript',
   'code': """// app/api/revalidate/route.ts
import { revalidateTag } from "next/cache";
import { isValidSignature } from "@sanity/webhook";

export async function POST(req: Request) {
  const body = await req.text();
  const sig = req.headers.get("sanity-webhook-signature") ?? "";
  if (!(await isValidSignature(body, sig, process.env.SANITY_WEBHOOK_SECRET!))) {
    return new Response("bad signature", { status: 401 });
  }
  const doc = JSON.parse(body);
  // Tag every fetch that read this document, and revalidate the tag.
  revalidateTag(`doc:${doc._id}`);
  if (doc._type === "caseStudy") revalidateTag("caseStudies");
  return Response.json({ revalidated: true, id: doc._id });
}

// The fetch side: one tag per document plus one per collection
import { createClient } from "@sanity/client";
const client = createClient({ projectId: "abc123", dataset: "production",
  apiVersion: "2025-02-19", useCdn: true });

const QUERY = `*[_type == "caseStudy" && slug.current == $slug][0]{ title, body }`;

export async function getCaseStudy(slug: string) {
  return client.fetch(QUERY, { slug }, {
    next: { tags: [`doc:caseStudy-${slug}`, "caseStudies"], revalidate: 3600 },
  });
}"""},
  {'name': 'Localisation: one document, several languages',
   'body': 'There are three ways to hold more than one language, and the choice is the one that decides how much work every later query is. Field level puts an object on every translated field, keyed by locale, so one document holds every language and shared fields like an image or a reference are stored once; the cost is that every query has to pick a locale and every field in the schema becomes an object. Document level writes one document per language and links them with a translations array holding the id of each sibling; queries stay flat and each language can publish on its own schedule, at the cost of duplicated structure and links that a script has to maintain. A dataset per locale isolates teams completely, and makes a cross-language listing or a shared asset awkward. Whichever you pick, two things are not optional: a fallback rule in the query, so a missing translation renders the default language rather than an empty heading, and a slug per locale, because a translated page with the English slug is a page nobody links to.',
   'lang': 'javascript',
   'code': """// Field level: one document, every language on each translated field
{
  "_id": "case-study-acme",
  "_type": "caseStudy",
  "title": { "en": "Cutting checkout latency", "de": "Checkout-Latenz senken" },
  "slug": { "en": { "current": "acme-checkout" }, "de": { "current": "acme-checkout-de" } },
  "hero": { "_type": "image", "_ref": "image-9f2c" }        // shared, stored once
}

// The query picks a locale and falls back, so a missing string is never blank
const q = `*[_type == "caseStudy" && slug[$locale].current == $slug][0]{
  "title": coalesce(title[$locale], title[$default]),
  "body": coalesce(body[$locale], body[$default]),
  "slug": slug[$locale].current
}`;
const doc = await client.fetch(q, { locale: "de", default: "en", slug: "acme-checkout-de" });

// Document level: one document per language, linked both ways
// { "_id": "case-study-acme-de", "language": "de",
//   "translations": [{ "_key": "en", "_ref": "case-study-acme" }] }

// Which translations are still missing, per document
*[_type == "caseStudy" && language == "en" && !defined(translations)]{ _id, title }"""},
  {'name': 'Images, CDN and the asset pipeline',
   'body': 'An image field points at an asset document, and the asset holds the file and its metadata. You never serve the original: the image URL builder takes the asset reference plus width, height, fit, format and quality, and the CDN generates and caches that variant. Hotspot and crop are stored on the reference, so a 16:9 crop and a square crop can both keep the subject in frame. The mistake that costs real money is requesting a new width per pixel value, because every distinct URL is a separate transform and a separate cache entry. Two more things belong in the pipeline. The asset has its own metadata, including dimensions and a palette, which is how you set width and height on the tag and stop the layout shifting as images arrive. And deletion is a reference problem: deleting an asset that a document still points at leaves a broken image, so a cleanup script has to check references first, the same way it does for any other document.',
   'lang': 'javascript',
   'code': """import imageUrlBuilder from "@sanity/image-url";
const builder = imageUrlBuilder(client);

// One asset, two crops, generated on demand and cached at the edge
const hero = builder.image(doc.hero).width(1600).height(900).fit("crop").auto("format").url();
const card = builder.image(doc.hero).width(400).height(300).fit("crop").auto("format").url();

// Bad: a width per breakpoint measurement makes a new transform per request
// builder.image(doc.hero).width(viewportWidth).url()

// Dimensions come from the asset, so the tag reserves space before the image loads
const meta = await client.fetch(
  `*[_id == $ref][0]{ "w": metadata.dimensions.width, "h": metadata.dimensions.height }`,
  { ref: doc.hero.asset._ref }
);
// <img src={hero} width={meta.w} height={meta.h} alt="" />

// Before deleting an asset, check nothing still points at it
const uses = await client.fetch(`count(*[references($id)])`, { id: doc.hero.asset._ref });"""},
  {'name': 'Rate limits, quotas and the API budget',
   'body': 'A project has request limits per dataset, plan limits on documents, assets, bandwidth and API requests, and the public API answers a 429 with a retry hint when you cross the rate. The engineering answer is not a bigger plan, it is fewer requests. Four changes remove most of the pressure: one query with a projection and a slice instead of a loop of single fetches, a CDN in front of anything public so a repeat visitor costs nothing, mutations batched into transactions rather than sent one document at a time, and a backoff that honours the retry hint instead of hammering the endpoint. A build that fetches a thousand documents one at a time is the usual culprit, and it is also the usual cause of a build that takes twenty minutes. The other half is the budget you cannot see: bandwidth from the CDN and asset transforms count against a plan, which is why a fixed set of image widths is cheaper than one per viewport measurement. Alert on 429s, because they are the cheapest warning that a change to the query pattern doubled your request count.',
   'lang': 'javascript',
   'code': """// A fetch that survives a 429: honour the retry hint, add jitter, cap the tries
async function fetchWithRetry(query, params, tries = 5) {
  for (let attempt = 0; ; attempt++) {
    const res = await fetch(
      `https://${projectId}.api.sanity.io/v2025-02-19/data/query/${dataset}` +
        `?query=${encodeURIComponent(query)}&$params=${encodeURIComponent(JSON.stringify(params))}`,
      { headers: { Authorization: `Bearer ${process.env.SANITY_READ_TOKEN}` } }
    );
    if (res.status !== 429 || attempt >= tries - 1) return res.json();
    const hint = Number(res.headers.get("retry-after") ?? 1) * 1000;
    await new Promise((r) => setTimeout(r, hint + Math.random() * 250));
  }
}

// Batch writes: one transaction per chunk, not one request per document
async function importAll(docs, chunk = 100) {
  for (let i = 0; i < docs.length; i += chunk) {
    let tx = write.transaction();
    for (const d of docs.slice(i, i + chunk)) tx = tx.createIfNotExists(d);
    await tx.commit();
  }
}

// One request for a list, instead of one per slug
const all = await client.fetch(`*[_type == "caseStudy"]{ "slug": slug.current, title }`);"""},
 ],
 'worked': [
  {'title': 'Modelling a case study page from the query backwards',
   'problem': 'A case study page needs the study, its industry, one or more customer quotes with author names, and a hero image. Marketing also wants a list page filtered by industry. Two queries, and the schema has to serve both.',
   'steps': [
    {'text': 'Write the two queries first, as GROQ you would like to be able to send.',
     'code': """*[_type == "caseStudy" && slug.current == $slug][0]{ title, body, "industry": industry->name }
*[_type == "caseStudy" && industry->slug.current == $industry]|order(publishedAt desc){ title, "slug": slug.current }"""},
    {'text': 'Turn each part of the projection into a schema field, with the reference where the query dereferences.',
     'code': """defineField({ name: "industry", type: "reference", to: [{ type: "industry" }] }),
defineField({ name: "quotes", type: "array", of: [{ type: "reference", to: [{ type: "quote" }] }] }),"""},
    {'text': 'Put the quote in its own document, so it can appear in several studies without being copied.',
     'code': """{ "_type": "quote", "_id": "quote-acme-latency", "text": "...", "author": { "_ref": "author-4471" } }"""},
    {'text': 'Check the list query is indexable: filter on a reference, sort on a date, slice after the sort.',
     'code': """*[_type == "caseStudy" && industry->slug.current == $industry]|order(publishedAt desc)[0...20]"""}],
   'final': 'Two queries, five document types, and one quote document reused across studies. The page is a projection, so nothing about the site layout leaked into the schema.'},
  {'title': 'A publish flow that cannot lose an edit',
   'problem': 'Two editors open the same page. One publishes, the other saves an older copy ten minutes later, and the first publish is gone. Nobody can prove what happened.',
   'steps': [
    {'text': 'Read the document and keep its revision.',
     'code': """const doc = await client.fetch('*[_id == $id][0]{ _id, _rev, title }', { id });"""},
    {'text': 'Write with a patch and the revision you read, not with a whole document replace.',
     'code': """await write.patch(doc._id).ifRevisionId(doc._rev).set({ title: newTitle }).commit();"""},
    {'text': 'Handle the conflict as a normal outcome, and show the editor both versions.',
     'code': """catch (e) { if (e.statusCode === 409) showConflict(doc, newTitle); else throw e; }"""},
    {'text': 'Prove it: run two writes with the same revision and assert one succeeds.',
     'code': """await Promise.allSettled([writeA(), writeB()]);   // one fulfilled, one rejected"""}],
   'final': 'Patches plus the revision make a lost update impossible instead of unlikely, and the conflict becomes a message the editor can act on rather than a silent overwrite.'},
  {'title': 'Preview that does not leak drafts',
   'problem': 'Editors want to see a page before publishing. The first attempt passed a read token into the browser so the client could fetch drafts, and the token ended up in a public bundle.',
   'steps': [
    {'text': 'Keep the token on the server and make preview a server-rendered route.',
     'code': """// app/preview/[...path]/page.tsx  (server component)
const client = createClient({ ..., token: process.env.SANITY_READ_TOKEN, perspective: "previewDrafts" });"""},
    {'text': 'Gate the preview route behind a signed session, not a query parameter.',
     'code': """if (!(await getEditorSession())) redirect("/login");"""},
    {'text': 'Keep the public path on the published perspective and the CDN, so preview never touches it.',
     'code': """const publicClient = createClient({ ..., useCdn: true });   // no token, no drafts"""},
    {'text': 'Verify with a request to the public URL while a draft differs from the published document.',
     'code': """curl -s https://site.example/case-studies/acme | grep -c "draft title"   # 0"""}],
   'final': 'Preview reads drafts on the server with a token, the public path never sees them, and the check is a curl that greps for the draft text.'},
  {'title': 'Publish to live in seconds, not minutes',
   'problem': 'The site caches pages for ten minutes, so editors publish and then wait, or refresh and complain. Lowering the cache to zero makes the site slow and expensive.',
   'steps': [
    {'text': 'Tag every fetch with the document ids it depends on.',
     'code': """fetch(query, params, { next: { tags: [`doc:${id}`], revalidate: 3600 } })"""},
    {'text': 'Add a webhook filtered to the document types that affect pages.',
     'code': """// webhook filter: _type in ["caseStudy","industry","quote"]"""},
    {'text': 'Verify the signature, then revalidate the tags the document touches.',
     'code': """revalidateTag(`doc:${doc._id}`); revalidateTag("caseStudies");"""},
    {'text': 'Measure the gap: publish, then poll the page and record how long until the new text appears.',
     'code': """for i in $(seq 1 20); do curl -s $URL | grep -q "$NEW" && echo "live after ${i}s" && break; sleep 1; done"""}],
   'final': 'Long cache lifetimes plus targeted revalidation gives both a fast site and a fast publish, and the poll proves the gap rather than assuming it.'},
   {'title': 'Making a hundred editors use one content model',
   'problem': 'Six teams publish to the same site. Each wants its own fields, and the first attempt let everyone add whatever they liked, so the case study type grew forty optional fields and every component had to guess which were filled.',
   'steps': [
    {'text': 'Group the fields by the question they answer, and make the groups visible in the Studio.',
     'code': """defineType({ name: "caseStudy", groups: [
  { name: "content", title: "Content", default: true },
  { name: "seo", title: "SEO" },
  { name: "meta", title: "Publishing" } ], fields: [ /* each field names its group */ ] })"""},
    {'text': 'Make the fields that matter required, and the ones that are optional visibly optional.',
     'code': """defineField({ name: "summary", type: "text", group: "content",
  validation: (r) => r.required().max(200) })"""},
    {'text': 'Replace the pile of optional fields with an array of typed blocks, so structure is explicit.',
     'code': """defineField({ name: "sections", type: "array", of: [
  { type: "textSection" }, { type: "quoteSection" }, { type: "imageSection" } ] })"""},
    {'text': 'Find the documents that predate the model, before the front end assumes the new shape.',
     'code': """*[_type == "caseStudy" && !defined(sections)]   -- count, then migrate them"""}],
   'final': 'Fewer fields, grouped by intent, with structure expressed as typed blocks instead of forty optional strings. The front end renders a known set of section types, and the query for legacy documents tells you what is left to migrate.'},
 ],
 'mistakes': [
  {'title': 'Putting the write token in the browser',
   'wrong': """const client = createClient({ projectId, dataset, token: "sk..." });   // in a client component""",
   'right': """// server only: route handler or server component, token from the environment""",
   'why': 'A token in a browser bundle is a public write credential to your content lake. You catch it by grepping the built bundle for the token prefix in CI, and by rotating the token the day you find one.'},
  {'title': 'Replacing whole documents on every save',
   'wrong': """await client.createOrReplace({ ...doc, title: next });""",
   'right': """await client.patch(doc._id).ifRevisionId(doc._rev).set({ title: next }).commit();""",
   'why': 'A replace writes the copy you hold, so any field another editor changed in the meantime is silently reverted. You catch it when a field keeps reverting to an old value and nobody can reproduce it, because the cause is a save that carried a stale copy.'},
  {'title': 'Querying drafts from the public path',
   'wrong': """createClient({ ..., perspective: "previewDrafts" })   // in the public data layer""",
   'right': """public: published perspective and CDN; preview: token, server side, behind a session""",
   'why': 'The drafts perspective shows unpublished, often half-written content, and with a token it can also expose content that was never meant to be public. You catch it by fetching a public URL while a draft differs from the published document and grepping for the draft text.'},
  {'title': 'Treating Studio validation as a guarantee',
   'wrong': """validation: (r) => r.required()   // and nothing checks the API path""",
   'right': """// webhook or app-side check that rejects a document missing required fields""",
   'why': 'Validation runs in the Studio; a script, an import or a migration can write whatever it likes through the API. You catch it with a nightly query for documents that violate the rule: *[_type == "caseStudy" && !defined(slug.current)].'},
  {'title': 'Generating an image URL per pixel width',
   'wrong': """builder.image(img).width(containerWidth).url()   // a new transform per width""",
   'right': """builder.image(img).width(1600).height(900).fit("crop").auto("format").url()   // a fixed set of sizes""",
   'why': 'Every distinct URL is a separate derivative to generate, store and cache, so a fluid width creates thousands of variants and a slow first paint for each. You catch it in the CDN transform count and in a cache hit ratio that never climbs.'},
 ],
 'interview': [
  {'q': 'What is the Content Lake, and how is it different from a headless CMS with fixed content types?',
   'a': 'It is a hosted document store with a schema you define in code, a query language you send, and assets and a CDN alongside. The difference is not that it is headless; it is that the content model is a deployable artefact rather than a set of fields configured in a UI, so it lives in the repo and can be reviewed, versioned and rolled back with the code that reads it.'},
  {'q': 'Explain how a reference works and what it costs you.',
   'a': 'A reference is a field holding the id of another document, and GROQ dereferences it with -> at query time. That gives you normalisation without joins in storage. The cost is that nothing enforces integrity: a delete can orphan references, so you either block the delete after checking for references, mark optional links as weak so they can dangle, or accept and render the missing case.'},
  {'q': 'How do drafts and publishing work, and how do you keep drafts off the public site?',
   'a': 'A draft is a separate document whose id is prefixed with drafts., so editing never touches the published document until publish replaces it. Reading drafts requires a token and the previewDrafts perspective, so the public data path uses the published perspective and the CDN with no token, and preview is a server route behind an editor session. The check that proves it is a public request while a draft differs.'},
  {'q': 'Design the cache and revalidation story for a Sanity-backed site.',
   'a': 'Cache aggressively and tag every fetch with the ids it depends on plus a collection tag, then let a webhook from Sanity revalidate exactly those tags. Filter the webhook to the document types that matter, verify its signature, and return fast. The result is pages that can be cached for an hour and still go live within seconds of a publish, with no full rebuild.'},
  {'q': 'How would you model a navigation menu that changes often?',
   'a': 'A single document of type navigation holding an array of link objects with an internal or external target, so an editor edits one place and every page reads it. Reference the target documents rather than copying slugs into strings, so a slug change does not break the menu. Then tag the nav fetch separately, so a nav edit revalidates every page without revalidating the content on them.'},
  {'q': 'A page is showing old content after a publish. Walk through the diagnosis.',
   'a': 'First confirm what the API returns with a direct query, which separates a content problem from a cache problem. Then check whether the fetch is served from the CDN with a stale cache, whether the tag was revalidated, and whether the webhook fired and passed signature verification. The usual answer is one of three: the webhook filter excluded that document type, the revalidation ran in a different deployment, or the page was statically generated with no tag at all.'},
  {'q': 'Where do you put validation, and why not only in the Studio?',
   'a': 'In the schema for the editor experience, and again at the write boundary for correctness, because the Studio is one of several clients and the API accepts whatever a token allows. A webhook that inspects a document and writes a validation status, or a check in the mutation path, covers imports and scripts. You can also run a periodic query for violating documents as a safety net.'},
  {'q': 'How do you handle a content migration across a hundred thousand documents?',
   'a': 'Export the dataset first so the migration is reversible, then run a script that reads documents in pages with a projection and writes patches rather than replacements, so concurrent edits are not clobbered. Keep the migration idempotent, log the ids you changed, and run it against a copy of the dataset before production. After it finishes, query for documents that did not change to find the ones your filter missed.'},
  {'q': 'What would make you choose a traditional CMS over Sanity?',
   'a': 'If the team has no one to own a React app and a deploy pipeline for the Studio, or the content model is genuinely fixed and the editing experience can be someone else product. The cost of a code-defined schema is real: every field change is a pull request, and the Studio is one more thing to keep working.'},
  {'q': 'How do you keep the schema and the frontend types in step?',
   'a': 'Generate types from the schema and from the queries, so a query result has a type derived from the schema rather than hand-written. Then a schema change that breaks a query fails the build instead of failing at runtime on a page nobody opened. Where that is not available, keep the queries in one module with the types next to them, so a schema change has one place to update.'},
 ],
 'practice': [
  {'task': 'Model a blog with authors, categories, posts and a newsletter that pulls the three most recent posts per category.',
   'good': 'Author, category and post as documents; post references author and categories; body as portable text. The newsletter query is a GROQ projection that fetches categories and, for each, the latest three posts, with the slice inside the projection so the cost is bounded. You notice that a category with no posts needs a null-safe projection, and that the newsletter should be tagged separately so publishing a post revalidates it.'},
  {'task': 'An editor reports that a change "did not save". What do you check, and in what order?',
   'good': 'Whether the write was a patch or a replace, whether the editor was working on a draft, whether the revision was stale (a 409), and whether the page they are looking at is a cached or preview render. The order matters: content first, then the cache, then the render. Most "did not save" reports are a published document being read while the change is still a draft.'},
  {'task': 'Design preview for a site with a marketing team that is not technical.',
   'good': 'A preview route that renders the draft for anyone with an editor session, a visible banner saying it is a preview, and a publish button that links back to the Studio document. No token in the browser, no query parameter that bypasses the session, and a separate preview deployment so a broken draft cannot affect the public site.'},
 ],
 'next': [
  ['Next.js', '/#/skill/nextjs'],
  ['MongoDB', '/#/skill/mongodb'],
  ['REST APIs', '/#/skill/rest-apis'],
  ['System design', '/#/skill/systemdesign'],
 ],
}

COMPANY = [
 {'title': 'The publish that took ten minutes to appear',
  'context': 'A marketing site was built on Sanity with static pages cached for ten minutes. Editors published a price change, checked the live site, saw the old number, and published again. The second publish overwrote the first with the same content, and the page finally updated when the cache expired, which everyone read as "the CMS is slow".',
  'flow': [
   {'step': 'The page was cached with a fixed lifetime and no tag, so nothing could invalidate it early.',
    'code': """fetch(query, params, { next: { revalidate: 600 } })   // no tags"""},
   {'step': 'No webhook was configured, so publishing changed the content lake and nothing else.',
    'code': """// Sanity had no idea a site existed"""},
   {'step': 'The fix was a tag per document plus a webhook that revalidates the tags a change touches.',
    'code': """revalidateTag(`doc:${doc._id}`); revalidateTag(doc._type);"""},
   {'step': 'The team measured the gap instead of arguing about it, and got it under two seconds.',
    'code': """publish, then poll the URL once a second until the new text appears"""}],
  'failures': [
   {'what': 'Caching was treated as a frontend detail nobody owned.',
    'why': 'With a headless CMS the cache is the only thing between a publish and the visitor, so a cache without invalidation is a product decision made by accident.',
    'fix': 'Tag every fetch with the document ids and the type it depends on, and make the webhook the only writer of invalidation.'},
   {'what': 'Editors republished to force an update.',
    'why': 'A republish does not touch the cache, so it changes nothing, and it buries the real cause under repeated edits that look like the content is broken.',
    'fix': 'Show the editor when the page went live, and alert on the publish-to-live gap so a stuck invalidation is visible without a support ticket.'},
   {'what': 'The webhook was unfiltered and unverified.',
    'why': 'An unfiltered webhook fires for every change in the dataset, including asset metadata, and an unverified one lets anyone on the internet trigger revalidation storms.',
    'fix': 'Filter on the document types that affect pages and verify the signature before doing any work.'}],
  'question': 'After an editor hits publish, how long until a visitor sees it, and what measures that?'},
 {'title': 'The write token in the browser bundle',
  'context': 'A team added a small in-page form that created a "draft enquiry" document directly from the browser, using a client configured with a write token. The bundle shipped to production, a researcher found the token, and the dataset took a few thousand junk documents overnight.',
  'flow': [
   {'step': 'The client was created in a component, with the token from an environment variable that the bundler inlined.',
    'code': """createClient({ projectId, dataset, token: process.env.NEXT_PUBLIC_SANITY_TOKEN })"""},
   {'step': 'The token had write access to the whole dataset, not one document type.',
    'code': """// a write token is a write token: it can create anything"""},
   {'step': 'The fix moved the write to a route handler with a server token and a validated payload.',
    'code': """// app/api/enquiry/route.ts: parse, validate, then write with a server-only token"""},
   {'step': 'The token was rotated and CI started failing on any token-like string in the bundle.',
    'code': """grep -rE "sk[A-Za-z0-9]{20,}" .next/static && exit 1"""}],
  'failures': [
   {'what': 'A write token was exposed to the browser.',
    'why': 'Anything in a client bundle is public, and a write token is a credential to create and modify content, so the exposure is not a bug in the form but a public write API.',
    'fix': 'Write only from the server, keep the token in a server-side environment variable, and use the narrowest role that does the job.'},
   {'what': 'The token was scoped to the whole dataset.',
    'why': 'A token with dataset-wide write access turns one compromised form into total content control, including deletes.',
    'fix': 'Use a role that can create only the document type the form needs, and rotate tokens on a schedule.'},
   {'what': 'Nothing scanned the bundle for secrets.',
    'why': 'The leak is invisible in review because the token is a variable name, not a literal, so it ships and nobody notices until it is used.',
    'fix': 'Scan the built output for token patterns in CI, and treat a hit as a failed build rather than a warning.'}],
  'question': 'Which of your content writes happen from a browser, and what credential do they carry?'},
]

PROJECTS = [
 {'title': 'A schema and query set for a case study site',
  'brief': 'Build a Studio with case studies, industries, quotes and authors, write the GROQ for a list page and a detail page, and generate TypeScript types from the schema so a broken query fails the build.',
  'time': 'A weekend',
  'stack': 'Sanity Studio, TypeScript, GROQ, a Next.js front end',
  'steps': [
   {'text': 'Define the four document types with the references the queries will dereference.',
    'code': """defineField({ name: "industry", type: "reference", to: [{ type: "industry" }] })"""},
   {'text': 'Write the two queries with explicit projections, not select-all.',
    'code': """*[_type == "caseStudy" && slug.current == $slug][0]{ title, "industry": industry->name }"""},
   {'text': 'Generate types from the schema and type the query result.',
    'code': """type CaseStudy = QueryResult<typeof caseStudyQuery>;"""},
   {'text': 'Break the schema deliberately and confirm the build fails, not the page.',
    'code': """// rename a field, run the type check: the query module errors"""}],
  'done': ['Two queries that return exactly what the components render.', 'Types generated from the schema.', 'A deliberate schema change that fails the build.', 'A list page that sorts and slices inside the query.'],
  'learn': 'The schema is the contract, and generated types are what make a schema change fail loudly instead of quietly.'},
 {'title': 'Publish to live with a measured gap',
  'brief': 'Add tag-based caching, a filtered and signature-verified webhook, and a script that publishes a change and polls the live URL until it appears. Report the gap in seconds.',
  'time': 'An evening',
  'stack': 'Next.js, Sanity webhooks, a small polling script',
  'steps': [
   {'text': 'Tag every fetch with the document id and its type.',
    'code': """fetch(q, p, { next: { tags: [`doc:${id}`, type], revalidate: 3600 } })"""},
   {'text': 'Configure the webhook with a filter and a projection of only the fields you need.',
    'code': """// filter: _type in ["caseStudy","industry"]   projection: {_id, _type}"""},
   {'text': 'Verify the signature, then revalidate exactly those tags.',
    'code': """if (!(await isValidSignature(body, sig, secret))) return new Response("", { status: 401 });"""},
   {'text': 'Measure the publish-to-live gap and record it.',
    'code': """for i in $(seq 1 30); do curl -s $URL | grep -q "$NEW" && echo "$i s" && break; sleep 1; done"""}],
  'done': ['A cache lifetime measured in hours with a publish gap under a few seconds.', 'A rejected request for a bad signature.', 'A recorded gap number rather than an opinion.', 'A webhook that ignores asset-only changes.'],
  'learn': 'Long caches plus targeted invalidation is how a headless CMS feels instant without giving up a CDN.'},
 {'title': 'A reversible content migration',
  'brief': 'Export a dataset, migrate a hundred thousand documents from one field shape to another with patches, run it against a copy first, and prove it is idempotent by running it twice.',
  'time': 'A weekend',
  'stack': 'Sanity CLI export, Node script, the HTTP API',
  'steps': [
   {'text': 'Export the dataset so the migration can be undone.',
    'code': """sanity dataset export production backup.tar.gz"""},
   {'text': 'Read in pages with a projection, and write patches, never replacements.',
    'code': """client.patch(id).set({ "seo.title": doc.title }).unset(["metaTitle"]).commit()"""},
   {'text': 'Make it idempotent: a document already migrated is skipped.',
    'code': """*[_type == "post" && !defined(seo.title)]   -- only the ones that need it"""},
   {'text': 'Run it twice against a copy and diff the counts.',
    'code': """second run: 0 documents changed"""}],
  'done': ['An export you can restore.', 'A migration that changes 0 documents on the second run.', 'A query that finds any document the filter missed.', 'A log of changed ids you can audit.'],
  'learn': 'Patches plus a filter that narrows to unmigrated documents is what makes a migration safe to re-run.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "practical",
                   "practical", "practical", "practical", "system design", "fundamentals"]

DIAGRAMS = {"concept": {
  'The content lake: documents, not pages': {
    'svg': chain([
      {'t': 'A document is created', 's': 'with an _id, a type and a rev', 'f': 'fails here: an id generated by a script collides with one an editor already made'},
      {'t': 'The schema shapes it', 's': 'fields, validation, references', 'f': 'fails here: validation lives in the Studio, so an API write can ignore it'},
      {'t': 'It references others', 's': 'by id, dereferenced at query time', 'f': 'fails here: a delete orphans every document pointing at it'},
      {'t': 'A query projects it', 's': 'GROQ, shaped for one component', 'f': 'fails here: select-all queries ship fields the page never uses'},
      {'t': 'The cache serves it', 's': 'until something invalidates', 'f': 'fails here: no tag and no webhook means a publish waits for the TTL'},
    ]),
    'caption': 'One document from creation to a visitor, and where content systems go wrong.',
    'steps': steps(
      ('A document is created', 'gets an id, a type and a revision', 'a document in the dataset', 'a generated id can collide with an editor document: the tell is a write that silently overwrites content somebody typed'),
      ('The schema shapes it', 'declares fields, validation and previews', 'a form in the Studio', 'validation runs only in the Studio, so a script or import can write anything: check with a query for documents that violate the rule'),
      ('It references others', 'stores ids, not copies', 'a graph the query can walk', 'a delete orphans its references, and the page renders a hole: block deletes after checking, or mark optional links weak'),
      ('A query projects it', 'asks for exactly the fields a component needs', 'JSON in the shape the page renders', 'select-all queries ship whole documents to a page that needs three fields: visible in payload size, not in a screenshot'),
      ('The cache serves it', 'holds the response until a tag is revalidated', 'a fast page and a stale risk', 'no tag and no webhook means every publish waits for the TTL: measure the publish-to-live gap to see it')),
  },
  'Drafts, preview and publishing': {
    'svg': chain([
      {'t': 'Editor opens a document', 's': 'and edits a draft', 'f': 'fails here: the edit lands on the published document because drafts were bypassed'},
      {'t': 'A draft is written', 's': 'id prefixed with drafts.', 'f': 'fails here: the public query reads the draft and shows half-written copy'},
      {'t': 'Preview reads drafts', 's': 'server side, with a token', 'f': 'fails here: the token reaches the browser and becomes a public read credential'},
      {'t': 'Publish promotes it', 's': 'the draft becomes the published doc', 'f': 'fails here: a stale copy republishes and reverts another editor work'},
      {'t': 'The site revalidates', 's': 'by tag, from a webhook', 'f': 'fails here: the webhook filter misses that type, so the page stays stale'},
    ]),
    'caption': 'From an edit to a live page, and the five places drafts leak or get lost.',
    'steps': steps(
      ('Editor opens a document', 'edits a draft copy, not the published one', 'a draft document with its own id', 'if the editor edits the published document directly there is no review step: the tell is content changing on the site mid-edit'),
      ('A draft is written', 'stays invisible to the published perspective', 'a second document in the dataset', 'a public query with the drafts perspective shows unfinished work: catch it by grepping a public page for draft text'),
      ('Preview reads drafts', 'uses a token on the server behind a session', 'a rendered preview page', 'a token in the browser bundle is a public credential: scan the build output for it in CI'),
      ('Publish promotes it', 'replaces the published document with the draft', 'one document, new content', 'a stale copy republished reverts somebody else work: conditional writes on the revision are what prevent it'),
      ('The site revalidates', 'revalidates the tags the document touches', 'a page that updates in seconds', 'a webhook filter that misses a type leaves the page stale: the publish-to-live gap is the metric that catches it')),
  },
}}

VIDEOS = {
 'The content lake: documents, not pages': {
  'id': 'bDVAQZVeebw',
  'title': 'Sanity Crash Course: Learn The Basics in 20 Minutes!', 'channel': 'Sanity', 'length': '24:55', 'views': '152K',
  'why': 'The official crash course: documents, the Studio and a query against real content, which is the fastest way to see that the unit here is a document, not a page.'},
 'Schema as code: defineType and defineField': {
  'id': '3riK4DWWhbw',
  'title': 'Sanity Studio 101 (Headless CMS)', 'channel': 'Sanity', 'length': '10:30', 'views': '35K',
  'why': 'Walks the schema file set and shows how the Studio form is generated from it, which is the mental model for defineType and defineField.'},
 'References and the graph: joins without a join': {
  'id': 'WZx2QYrobsA',
  'title': 'Sanity Schema Fields Explained - A Complete Beginner Guide!', 'channel': 'Ashi Codes', 'length': '6:19', 'views': '545',
  'why': 'A small channel, and it covers the reference field type specifically, including how a reference appears in the Studio and in a query. Nothing better found at this length.'},
 'GROQ: querying with projections': {
  'id': 'luFjCPkgP5s',
  'title': 'GROQ 101 (SQL for JSON)', 'channel': 'Sanity', 'length': '5:24', 'views': '958',
  'why': 'Five minutes on filters, projections and the pipeline, from the people who designed the language. Watch it before writing your first real query.'},
 'Mutations, patches and the write API': {
  'id': '32RP-sG1njE',
  'title': 'Sanity.io Crash Course | Headless CMS', 'channel': 'Traversy Media', 'length': '22:24', 'views': '149K',
  'why': 'Builds a project end to end, including writing documents through the client, which is the write API in practice. Six years old, so check the current client docs for the exact call signatures.'},
 'Drafts, preview and publishing': {
  'id': 'SplLQEaJUcU',
  'title': 'Live by Default Visual Editing with Sanity and Next.js 15', 'channel': 'Sanity', 'length': '11:35', 'views': '7.7K',
  'why': 'Shows the draft-and-preview path with a real front end, which is where the token and perspective decisions actually matter.'},
 'Webhooks, revalidation and the cache boundary': {
  'id': '1B0kcbmu-AI',
  'title': 'Testing Next.js On-Demand ISR on Sanity and Next App', 'channel': 'Daminda Dinesh Imaduwa', 'length': '4:02', 'views': '543',
  'why': 'A small channel, and it tests the thing most teams only assume: that a webhook actually revalidates the page. Short, practical, and it shows the failure case.'},
 'Images, CDN and the asset pipeline': {
  'id': '6f3b2GM9Kvk',
  'title': 'Sanity CMS - Image Sizes, Formats, Cropping, and Hot Spots', 'channel': 'Represent Web Agency', 'length': '4:04', 'views': '454',
  'why': 'Shows hotspot and crop in the Studio and the URL parameters they produce, which is exactly the part that decides whether your images stay in frame at every size.'},
}
