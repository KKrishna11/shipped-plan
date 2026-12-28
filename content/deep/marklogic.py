# -*- coding: utf-8 -*-
"""Deep page: MarkLogic."""
from diagrams import chain, steps

PAGE = {
 'title': 'MarkLogic',
 'standfirst': 'A document database where the index is the schema, and a search is a query rather than a workaround.',
 'what': {
  'plain': 'MarkLogic stores documents, JSON or XML, each under a URI, and searches them with an index it builds on ingest. It is a multi-model store: documents, a graph of triples, and a search engine in one server, with ACID transactions across documents. You query with XQuery or server-side JavaScript, or over HTTP, and you ask questions like "documents in this collection where this element is between these values, ranked by relevance".',
  'picture': 'A publisher moves 40 million articles into MarkLogic to replace a search appliance and a relational database. The first queries are slow because nobody declared the range indexes the date filters needed, so the optimizer scans instead of using an index. Once the indexes are declared, the same query returns in milliseconds, and the schema that used to live in a migration file now lives in the index configuration.',
  'aside': 'The thing that surprises people from a relational background: there is no schema to migrate, but there is index configuration to get right, and a query that has no index is a full scan no matter how the document looks.',
 },
 'why': {
  'problem': 'Documents of different shapes arrive from many sources, and you need to search inside them, filter on fields that vary by document type, and keep the whole thing consistent when a load fails halfway. A relational schema fights that: every new source is a migration, and full text search is bolted on from another product.',
  'before': 'Before MarkLogic, the usual stack was a relational database for the records, a separate search engine for text, and a lot of code keeping the two in step. That code is where the bugs live: a document is saved in one system and not indexed in the other, and nobody notices until a search misses it.',
  'aside': 'The trade is that you commit to one product and its way of modelling: URIs, collections, indexes, and a query language most teams have to learn. In exchange, ingest, search and transactions share one consistency model.',
 },
 'concepts': [
  {'name': 'Documents, URIs and the multi-model store',
   'body': r"""Every document has a URI, and that URI is both its identity and its address. There is no table and no column: a document is JSON or XML, stored whole, so a document whose shape changes is not a migration. You reach it by URI as a point lookup, by search through the indexes, or by joining it to other documents through a range index or a triple. The URI is the primary key you design around, and the directory in the URI is real: /article/2026/05/cassandra-at-scale.json can be found by a directory query without any index at all.

The multi-model part is the consequence of that design. The same document is a row to a SQL client when a TDE template projects it, a search result to cts:search, a node in a graph when its triples are loaded, and a JSON object to the REST API. Nothing is copied to make those views; the indexes and templates read the documents that are already there. A worked case: insert an article with two collections and two permissions, read it back by URI, then find the month's articles with a directory query and the same articles by a tag with a word query, all against one copy.

The mistake this prevents: URIs built from a random identifier with no date or type in the path. Every "recent articles" query then becomes a full scan of the collection, and every export becomes a query over everything, because the URI carries no information the directory can use.""",
   'lang': 'javascript',
   'code': r"""// Server-side JavaScript, in Query Console or over the REST API
const doc = {
  title: "Cassandra at scale",
  published: "2026-05-14",
  tags: ["database", "distributed"],
  body: "A partition key decides which node holds a row, and a bad one makes a cluster look slow."
};

// The URI is the identity. Write replaces, so the same URI is an upsert.
xdmp.documentInsert("/article/2026/05/cassandra-at-scale.json", doc, {
  collections: ["article", "published"],
  permissions: [xdmp.permission("app-reader", "read"), xdmp.permission("app-writer", "update")]
});

// Read by URI: a point lookup, no index needed.
const got = cts.doc("/article/2026/05/cassandra-at-scale.json").toObject();
got.title;                                    // "Cassandra at scale"

// Find the month by directory, the topic by word - same single copy of the document.
cts.uris(null, null, cts.directoryQuery("/article/2026/05/", "infinity"));
cts.uris(null, null, cts.wordQuery("partition"));"""},
  {'name': 'Collections, directories and organising without a schema',
   'body': r"""A collection is a label, not a table: one document can carry any number of them, they are set at insert time or changed later without touching the document body, and a query can constrain on them. A directory comes from the URI, so hierarchy exists without a folder table. Together they are the replacement for a schema, and the discipline that makes them work is naming: one URI convention, a small closed set of collections, and a type or status property inside the document that a range index can filter.

A worked case is an invoice that arrives into the invoice collection and the pending-approval collection, then gets approved: xdmp:document-remove-collections and xdmp:document-add-collections change the labels as a metadata operation, so the document body is never rewritten and no index is rebuilt. A search then narrows three ways in one query: the collection says what kind of thing it is, the directory says which year, and a range filter says the total is above a threshold.

The mistake this prevents: a collection per status per month. The vocabulary grows without limit, every transition is a metadata rewrite of a document, and no one can answer "what statuses exist" without scanning. A status belongs in the document, with a range index to filter it, and collections belong to the coarse kinds that never change.""",
   'lang': 'xquery',
   'code': """(: Insert with two collections: it is a member of both, no schema change :)
xdmp:document-insert("/invoice/2026/0412.xml", $invoice,
  <options xmlns="xdmp:document-insert">
    <collections>
      <collection>invoice</collection>
      <collection>pending-approval</collection>
    </collections>
  </options>);

(: Scope a search by collection and directory, then filter inside it :)
cts:search(
  fn:collection("invoice"),
  cts:and-query((
    cts:directory-query("/invoice/2026/", "infinity"),
    cts:element-range-query(xs:QName("total"), ">", 10000)
  ))
);"""},
  {'name': 'Indexes are the schema: range indexes and the optimizer',
   'body': r"""MarkLogic builds a universal index over text and structure as documents are ingested, and you declare range indexes for the values you filter, sort or join on. The difference is not subtle. Without a range index, a filter on published date is applied after the candidate fragments are fetched: the query resolves on whatever it can and then evaluates the comparison per fragment, which is a scan wearing a filter's clothes. With a range index, the comparison resolves in the index and the query fetches only the matches. Adding or changing an index is the closest thing here to a migration, because existing fragments must be reindexed before the index is complete.

A worked case: 40 million articles, a query for everything published since January. Without the index, xdmp:query-trace reports filtering over a large candidate set and the query takes seconds. Declare the element range index through the Admin API, reindex the forests, and the same query resolves in the index and returns in milliseconds. The trace is the tool that tells you which of the two you are looking at.

The mistake this prevents: declaring an index in production and assuming it applies to the documents already stored. Until the reindex finishes, old fragments are not indexed, so results depend on how recently a document arrived and a "missing" record appears for a query that is correct. Reindex per forest with a plan, and watch for the period when both states exist.""",
   'lang': 'xquery',
   'code': """(: Declare a range index through the Admin API, not by hand in a config file :)
import module namespace admin = "http://marklogic.com/xdmp/admin"
  at "/MarkLogic/admin.xqy";
let $cfg := admin:get-configuration()
let $db  := admin:database-get-id($cfg, "content")
let $idx := admin:database-range-element-index(
  "date", "", "published", (), fn:false())
return admin:save-configuration(admin:database-add-range-element-index($cfg, $db, $idx));

(: Now this filter uses the index instead of scanning every document :)
cts:search(fn:collection("article"),
  cts:element-range-query(xs:QName("published"), ">=", xs:date("2026-01-01")));"""},
  {'name': 'Search: cts queries, relevance and facets',
   'body': r"""Search here is a first-class operation, not a LIKE clause. A cts:query is a tree that composes word, element, range, geospatial and path constraints with and, or, not and near, and cts:search returns the documents that satisfy it, ordered by relevance or by a value. Relevance is a score computed from the query terms and their weights, and it is tunable: an element-word-query with a weight makes a hit in the title count more than the same word in the body. Facets come from the same indexes, through a values query that returns distinct values with counts, so the numbers on the page are computed from the same query as the results rather than from a second guess at it.

A worked case: a query that requires two terms, filters by date, weights the title four times, returns the first ten by relevance, and produces the top ten tag counts. The facet call takes the same query as an argument, which is the whole trick: change the query and the counts move with it, so the filter a user sees always adds up to the list they see.

The mistake this prevents: building facets from a different query than the results, usually by dropping the user's search terms so counts "look better". The list and the numbers then disagree, a filter returns fewer rows than its own count promised, and no one trusts the search page again.""",
   'lang': 'xquery',
   'code': """let $q := cts:and-query((
  cts:word-query(("cassandra", "partition"), "and"),
  cts:element-range-query(xs:QName("published"), ">=", xs:date("2025-01-01"))
))
return cts:search(fn:collection("article"), $q)[1 to 10] ! fn:base-uri(.);

(: Facets straight from the index: tag counts inside the same result set :)
cts:element-values(xs:QName("tag"), (), ("frequency-order", "limit=10"), $q);

(: Relevance with a weight, when the title should count more than the body :)
cts:search(fn:collection("article"),
  cts:or-query((
    cts:element-word-query(xs:QName("title"), "partition", (), 4.0),
    cts:word-query("partition")
  )));"""},
  {'name': 'Transactions: ACID across documents',
   'body': r"""A transaction can span many documents, and it commits all of them or none. That is what makes a multi-document update safe without a saga: approve an invoice, adjust the customer balance document and write the audit record inside one transaction, and a failure halfway leaves nothing behind. The concurrency model is optimistic. Two transactions that write the same document conflict, and the loser fails with a conflict error immediately rather than blocking; the read timestamp is taken when the transaction starts, so a long transaction sees the database as it was.

That design puts one obligation on your code: a conflict is normal, so the whole transaction must be retried with a bounded number of attempts and a backoff, and the work must be idempotent so a retry that follows a partially observed success changes nothing. A worked case: the approval transaction wrapped in three attempts, retrying only on the conflict error and re-throwing anything else, with the audit document written at a deterministic URI so a second attempt overwrites rather than duplicates.

The mistake this prevents: retrying only the statement that failed. The transaction is already aborted, so the retry runs outside it and the other two documents are left unwritten. The other version of the same mistake is catching the conflict and returning success, which reports a write that never happened.""",
   'lang': 'javascript',
   'code': """// One transaction across three documents. Either all of it lands or none.
declareUpdate();
const inv = cts.doc("/invoice/2026/0412.json").toObject();
inv.status = "approved";
xdmp.documentInsert("/invoice/2026/0412.json", inv);
xdmp.documentInsert("/audit/2026/0412-approved.json", {
  invoice: "/invoice/2026/0412.json", at: fn.currentDateTime(), by: "app-writer"
});
// A conflict on any of these aborts the whole transaction.

// Retry on conflict, with a bounded number of attempts:
for (let attempt = 0; attempt < 3; attempt++) {
  try { /* the update above */ break; }
  catch (e) { if (e.name !== "XDMP-CONFLICT") throw e; }
}"""},
  {'name': 'The server-side runtime: XQuery, JavaScript and the REST API',
   'body': r"""Code runs inside the database, next to the data, and that is the point: a filter applied server-side never ships documents over the network to be discarded. XQuery and server-side JavaScript are both first class and both call the same cts and xdmp functions, so the choice is a team preference rather than a capability boundary. The REST API exposes the same engine over HTTP: /v1/search for queries, /v1/documents for reads and writes, /v1/eval for ad hoc code, and resource extensions for your own endpoints.

The performance rule is the one that matters, and it is the same rule as in any database: a loop that issues one query per document is N queries even when the loop runs inside the server, and it holds a transaction open while it runs. A worked case is a search that returns 5,000 URIs and then fetches each one to check a tag, versus one cts:and-query that expresses the same condition and returns the same URIs from the index. The second is not a micro-optimisation; it is the difference between a request that finishes and one that blocks merges for minutes.

The mistake this prevents: moving logic into the database because it is "faster", then writing per-document loops there. The network hop disappears and the query count does not, so the code is slower than the client version it replaced and much harder to see in a profile.""",
   'lang': 'javascript',
   'code': """// Slow: one search per document, all inside one transaction.
const results = [];
for (const uri of cts.uris(null, null, cts.collectionQuery("article"))) {
  const doc = cts.doc(uri).toObject();     // N fetches inside the server
  if (doc.tags.includes("cassandra")) results.push(uri);
}

// Fast: one query that expresses the whole condition.
const q = cts.andQuery([
  cts.collectionQuery("article"),
  cts.jsonPropertyValueQuery("tags", "cassandra")
]);
cts.uris(null, null, q);"""},
  {'name': 'Ingestion, TDE and the data hub pattern',
   'body': r"""Most MarkLogic systems ingest from several sources, harmonise the entities and then serve them. The pattern that keeps this maintainable is a data hub with three layers: raw documents land in a staging area exactly as they arrived, harmonised entities are written to a final area by a transform, and TDE templates project relational views over the entities so a SQL client or BI tool sees tables. A TDE template is itself a document that describes a context, rows and columns, and it is deployed as an artefact, which means the view has a version and a review like any other code.

Keeping the staging copy is what makes the pattern worth its disk. When the harmonisation changes, you re-run the transform over the raw documents instead of re-fetching from every source system, and you can prove the old and new entity side by side. A worked case: a CRM account lands at /staging/crm/2026/05/account-991.json, the transform writes /entity/account/991.json with the fields the application queries, and a template with the context /entity/account/*.json exposes id, name, source and updatedAt as columns.

The mistake this prevents: transforming in place. The raw document is gone, so a model change means going back to the source systems that may no longer have the data, and there is no way to re-derive the entity that a report was built on.""",
   'lang': 'javascript',
   'code': """// Staging: keep the source document exactly as it arrived.
xdmp.documentInsert("/staging/crm/2026/05/account-991.json", raw,
  { collections: ["staging", "crm"] });

// Harmonised: the entity the application queries, written by a transform.
const entity = {
  id: raw.accountId,
  name: raw.accountName,
  source: "crm",
  updatedAt: fn.currentDateTime()
};
xdmp.documentInsert("/entity/account/991.json", entity,
  { collections: ["entity", "account"] });

// TDE projects a SQL view over the entity, so a reporting tool sees a table.
// The template is deployed as its own artefact, not inline here."""},
  {'name': 'Scaling: forests, replicas and failover',
   'body': r"""A database is split into forests, each a directory of documents on disk, and each forest is hosted by a node in the cluster. Documents are distributed by URI hash, so a forest is a shard and a replica is a copy hosted on another node. Reads can be served by a replica, which is how search traffic scales without adding load to the primary copies. Failover is per forest: when a node goes down, the replicas of its forests take over on their hosts and the cluster stays available, with no data lost if the replicas were current.

Sizing is therefore a question of forests per node, replicas and disk, not of buying one larger server. A worked case: six forests across three hosts with one replica each, so a host failure moves two forests to their replicas and the cluster keeps serving; a reindex runs forest by forest with updates allowed, so the cluster stays online while the index catches up, and the only visible cost is a period of mixed index state.

The mistake this prevents: one forest per host. A single forest is a single unit of failover and of reindex, so a host failure moves the whole dataset and an index change reindexes everything at once. Many small forests cost more bookkeeping and give you the ability to move, reindex and fail over in pieces.""",
   'lang': 'xquery',
   'code': """(: What the cluster looks like from inside :)
for $f in xdmp:database-forests(xdmp:database("content"))
return <forest name="{xdmp:forest-name($f)}"
              host="{xdmp:host-name(xdmp:forest-host($f))}"
              updates="{xdmp:forest-updates-allowed($f)}"/>;

(: Reindex after an index change, forest by forest, so the cluster stays up :)
for $f in xdmp:database-forests(xdmp:database("content"))
return xdmp:reindex((), (), $f);"""},
  {
           'name': "Backup and restore",
           'body': r"""A backup here is a database-level operation distributed across every node that hosts a forest of that database. You name one backup directory, and that directory must exist on each of those nodes, shared or not, because each node writes the forests it serves into it. The backup is transactional: it takes a consistent view of the data without locking the database, so writes continue during the backup and are simply not in it. Below the directory, each run creates a dated subdirectory with a backup tag and a Forests/ tree, one entry per forest, which is why a restore is a cluster operation rather than a file copy.

Choose the scope deliberately. A database-level backup that includes the Security and Schemas databases restores to exactly the system that existed when it began, permissions included; excluding them gives a smaller backup that is only correct if you have a separate, synchronised process for them. An incremental backup records what changed since the previous backup of the same set, which makes a nightly schedule affordable on a large database. A worked case: a nightly full backup at the weekend and incremental backups on weekdays, one directory per run, with the restore validated against a scratch cluster once a month, because a backup nobody has restored is a hypothesis.

The mistake this prevents: backing up only the forest you were thinking about. A restore of one forest into a database whose other forests moved on produces a database that is internally inconsistent, and the conflict surfaces later as missing documents rather than as a failed restore.""",
           'code': r"""(: A database-level backup, all forests, into a directory that exists on every data node :)
xdmp:database-backup(
  "/space/backups",                     (: the directory, on each data node :)
  xdmp:database-forests(xdmp:database("content")),
  true(),                               (: include the Security database :)
  true(),                               (: include the Schemas database :)
  false()                               (: incremental? false = a full backup :)
);

(: what landed there :)
/space/backups/20260514-1/BackupTag.txt
/space/backups/20260514-1/Forests/content-01/Label
/space/backups/20260514-1/Forests/content-01/000001e1/
/space/backups/20260514-1/Forests/content-01/Journals/
/space/backups/20260514-1/Forests/content-02/000001e1/

(: prove the backup is restorable before you need it :)
xdmp:database-restore-validate(
  "/space/backups/20260514-1",
  xdmp:database-forests(xdmp:database("content"))
);""",
           'lang': "xquery",
  },
  {
           'name': "Security: users, roles, amps",
           'body': r"""Security is documents in the Security database, and the model is small enough to hold in your head. A user belongs to roles; a role can inherit other roles and carries privileges; a document carries permissions, which are pairs of a role and a capability (read, update, insert, execute). A request runs as the authenticated user, and every document read, write or function call is checked against those pairs, which is why permissions travel with the document rather than with a table.

An amp, short for amplified privilege, is the escape hatch: a security-database document that names a function and the extra roles it should run with for a particular document. It exists so that one narrow operation can do something the caller could not otherwise do, such as a publish function that updates a protected document for a user who only has read. The discipline that keeps the model safe is the same as anywhere: give the application's users the least they need, put exceptions in amps with a narrow scope, and never give the app server a single shared account with broad roles, because that makes every per-document permission decorative.

A worked case: an invoice readable by app-reader, updatable by app-writer, and an approval endpoint that runs as a writer through an amp so the approver needs no update permission of their own. The mistake this prevents: granting everyone an admin-equivalent role because the permission errors were inconvenient. Once that happens, field-level and document-level rules stop meaning anything, and the audit trail says every change was made by the application.""",
           'code': r"""(: what a document carries: role and capability pairs, nothing else :)
xdmp:document-insert("/invoice/2026/0412.json", $inv,
  <options xmlns="xdmp:document-insert">
    <permissions>
      <permission><role-name>app-reader</role-name><capability>read</capability></permission>
      <permission><role-name>app-writer</role-name><capability>update</capability></permission>
    </permissions>
  </options>);

(: the effective permissions, as an auditor would read them :)
xdmp:document-get-permissions("/invoice/2026/0412.json")
(: (app-reader, read), (app-writer, update) :)

(: a role that inherits nothing and grants nothing but read on one collection :)
(: users are documents in the Security database; the app server authenticates them,
   and every read is checked against the pairs above. An amp is the documented way to
   let one named function run with extra roles for one document, and nothing more. :)""",
           'lang': "xquery",
  },
  {
           'name': "Tiered storage and compression",
           'body': r"""Tiered storage puts different ranges of data on different storage, so the data a product reads every minute sits on fast local disk and the data it reads once a quarter sits on object storage. The mechanism is a range partition: the database needs a range index on a partition key, a partition key definition, and a set of forests per partition, and it needs the rebalancer enabled with the range assignment policy and locking set to strict. Every forest in a database configured this way must belong to a partition, which is the setting that catches people halfway through a migration.

Compression is not a per-document switch you tune. Fragments are stored in stands, and a stand is a set of compressed binary files in the forest directory, so the storage layer is already compressed and queries never see it. What you actually control is the shape of the data: many tiny documents pay per-fragment overhead that no compression recovers, a single huge document defeats the index granularity, and binary content stored inside documents is better kept outside them. Tiered storage itself needs a license that includes it, so the architecture decision is also a commercial one.

A worked case: partition the article database on published date, with this year's partition on tier one and last year's on tier two, then move a forest between partitions as data ages instead of rewriting documents. The mistake this prevents: enabling partitions without strict locking and the range rebalancer, so documents land in whichever partition the hash chose and a range query reads across tiers it was built to avoid.""",
           'code': r"""# A database that participates in a range-partitioned tiered storage scheme
rebalancer:            enabled, assignment policy = range
locking:               strict
range index:           element "published" (xs:date)      <- the partition key
partition key:         "published"
partitions:            2025-01-01..2025-12-31 -> forests on tier-2 storage
                       2026-01-01..2026-12-31 -> forests on tier-1 storage

# every forest in the database must belong to a partition
GET  /manage/v2/databases/content/partitions
POST /manage/v2/databases/content/partitions        (create, then migrate forests into it)

# moving a year to the cheap tier is a forest migration, not a re-ingest
POST /manage/v2/forests/{id}/properties             (reassign the forest to the partition)

# compression is at the stand level: one stand = compressed binary files in the forest dir
ls /var/opt/MarkLogic/Forests/content-01/           -> Label, Journals/, and stand directories""",
           'lang': "bash",
  },
  {
           'name': "Licensing and cost",
           'body': r"""MarkLogic is commercially licensed, and the terms are negotiated per deployment, so the honest answer to "what does this cost" is a set of inputs rather than a number: how many hosts, how many CPU cores, how many forests and replicas, which add-on features the design depends on, and whether the development and test clusters are covered. Features are gated by the license: tiered storage, for one, requires a license that includes it, and the documentation says so plainly. Confirm current terms with the vendor rather than a blog post or a memory of a quote.

The engineering decisions that move the number are the ones you can still change late: the number of hosts and their core count, the replica count per forest, and how much data stays in the top tier. A worked case is a cluster proposed as eight small hosts for "resilience" against three larger hosts with one replica per forest: the same failure tolerance, more licence units and more inter-node traffic, because the cost follows the cluster shape rather than the data volume. Retention policy is the other lever, since a lifecycle that deletes or tiers out old data changes both storage and the search cost of every query.

The mistake this prevents: sizing the cluster on data volume alone, then discovering at contract time that the licence tracks hosts and cores, so the "cheap" design of many small nodes is the expensive one. Model the cluster shape and the feature list together before the architecture is fixed.""",
           'code': r"""# the inputs a quote is built from, gathered before the design is frozen
hosts:            3 (tier-1) + 2 (tier-2 storage nodes)
cores per host:   8
forests:          18 across the databases, 1 replica each
features:         Tiered Storage (licensed separately), Security, TDE
environments:     prod, staging, dev  - each needs its own licence position
retention:        90 days hot, 2 years in the lower tier, then deleted

# the design choices that move the number
8 small hosts + 1 replica   vs   3 larger hosts + 1 replica
same failure tolerance, more licence units, more inter-node traffic

# ask the vendor for current terms; do not carry a remembered quote into a budget""",
           'lang': "text",
  },
 ],
 'worked': [
  {'title': 'Modelling a product catalogue that changes shape',
   'problem': 'A catalogue has simple products, products with variants, and bundles. Marketing wants to filter by category, price range and availability, and the shape of a product keeps gaining fields. A relational schema would mean a migration per source.',
   'steps': [
    {'text': 'Write the documents as they arrive, with a stable URI and a type field.',
     'code': """// /product/<sku>.json
{ "type": "variant-product", "sku": "TS-100", "title": "Cotton tee",
  "category": ["apparel", "tops"], "variants": [
    { "sku": "TS-100-S", "size": "S", "price": 19.0, "stock": 12 },
    { "sku": "TS-100-M", "size": "M", "price": 19.0, "stock": 0 } ] }"""},
    {'text': 'Declare the range indexes the filters need, before the query matters.',
     'code': """(: category is a string, price a double, stock an int :)
admin:database-add-range-element-index($cfg, $db,
  admin:database-range-element-index("double", "", "price", (), fn:false()))"""},
    {'text': 'Write the query against the index, scoped by collection.',
     'code': """cts:search(fn:collection("product"),
  cts:and-query((
    cts:element-value-query(xs:QName("category"), "apparel"),
    cts:element-range-query(xs:QName("price"), "<=", 25.0)
  )))"""},
    {'text': 'Add a field without a migration: write it on new documents, read old ones with a default.',
     'code': """const stock = doc.stock ?? doc.variants?.reduce((n, v) => n + v.stock, 0) ?? 0;"""}],
   'final': 'Documents that differ in shape live in one collection, the filters use declared indexes, and adding a field is a change to the writer, not a migration. The price you pay is index configuration, which is the real schema here.'},
  {'title': 'A search page with facets that stay fast',
   'problem': 'A news archive needs full text search, a date filter, tag facets with counts, and relevance that favours the headline. The first version ran a query per facet and took four seconds.',
   'steps': [
    {'text': 'Express the whole condition as one cts query.',
     'code': """let $q := cts:and-query((
  cts:word-query(("election", "result"), "and"),
  cts:element-range-query(xs:QName("published"), ">=", xs:date("2026-01-01"))))"""},
    {'text': 'Get facets from the same query, not from a second pass.',
     'code': """cts:element-values(xs:QName("tag"), (), ("frequency-order", "limit=12"), $q)"""},
    {'text': 'Weight the headline above the body for relevance.',
     'code': """cts:or-query((
  cts:element-word-query(xs:QName("headline"), "election", (), 5.0),
  cts:word-query("election")))"""},
    {'text': 'Page the results with a stable order, so page two does not repeat page one.',
     'code': """cts:search(fn:collection("article"), $q, ("score-zero", "unfiltered"))[11 to 20]"""}],
   'final': 'One query, facets from the index, weighted relevance, and a stable page window. The four second page became a search that returns in tens of milliseconds, because nothing is computed twice.'},
  {'title': 'A multi-document write that has to be all or nothing',
   'problem': 'Approving an invoice must update the invoice, decrement a budget document, and write an audit record. A failure between any two leaves the system wrong, and two approvers at once must not both succeed.',
   'steps': [
    {'text': 'Put all three writes in one transaction.',
     'code': """declareUpdate();
xdmp.documentInsert("/invoice/2026/0412.json", approved);
xdmp.documentInsert("/budget/dept-7.json", decremented);
xdmp.documentInsert("/audit/2026/0412.json", audit);"""},
    {'text': 'Let the conflict do the concurrency control: the second approver gets a conflict, not a double spend.',
     'code': """// XDMP-CONFLICT: the budget document changed under this transaction"""},
    {'text': 'Retry a bounded number of times, with the same idempotent body.',
     'code': """for (let i = 0; i < 3; i++) {
  try { approve(invoiceUri); break; }
  catch (e) { if (e.name !== "XDMP-CONFLICT") throw e; }
}"""},
    {'text': 'Prove it by running two approvals at once in a test.',
     'code': """// two clients, same invoice, expect one success and one conflict"""}],
   'final': 'One transaction, optimistic conflicts, a bounded retry, and a test that runs the race on purpose. The invoice cannot be approved twice, and the audit record cannot disagree with the budget.'},
  {'title': 'Adding an index to 40 million documents without an outage',
   'problem': 'A new filter needs a range index on a field that only exists on documents ingested after a certain date. The cluster serves live traffic, and a full reindex in one go would saturate it.',
   'steps': [
    {'text': 'Add the index configuration, then reindex forest by forest.',
     'code': """for $f in xdmp:database-forests(xdmp:database("content"))
return xdmp:reindex((), (), $f);"""},
    {'text': 'Watch the reindex as a job rather than blocking a request on it.',
     'code': """xdmp:forest-status($f)//*:reindexing"""},
    {'text': 'Backfill the missing field in batches, writing new versions of the documents.',
     'code': """// batched transform: read 500 URIs, add the field, write them back
for (const uri of batch) {
  const d = cts.doc(uri).toObject();
  d.region = d.region ?? lookupRegion(d.country);
  xdmp.documentInsert(uri, d);
}"""},
    {'text': 'Verify coverage before trusting the new filter.',
     'code': """cts:estimate(cts:element-range-query(xs:QName("region"), "=", "EU"))"""}],
   'final': 'Index configuration first, reindex per forest, backfill in batches, then verify the estimate. The filter goes live when the documents carry the field and the index answers for them, not when the config was saved.'},
   {'title': 'Finding out why one query is slow, without guessing',
   'problem': 'A report page is slow for one tenant and fine for everyone else. Nobody agrees whether it is the query, the index, or the cluster, and the last two attempts were hardware guesses.',
   'steps': [
    {'text': 'Count the queries the page issues, and how big each result set is.',
     'code': """// instrument once, per request: number of cts:search calls and total results
{ queries: 6, results: 18422, facets: 5 }"""},
    {'text': 'Time the query on its own, then time the same shape against a smaller collection.',
     'code': """xdmp:elapsed-time(cts:search(fn:collection("order"), $q))"""},
    {'text': 'Compare the estimate with the actual count. A huge gap means the index is not narrowing anything.',
     'code': """cts:estimate($q)   -- 4,000,000
count(cts:search(fn:collection("order"), $q))   -- 12"""},
    {'text': 'Check the plan options and the index configuration for the field being filtered.',
     'code': """cts:search(fn:collection("order"), $q, ("filtered"))   -- filtered forces the exact check"""},
    {'text': 'Fix the one thing the numbers point at, then re-measure with the same probe.',
     'code': """// before: 3,900 ms, 6 queries
// after adding the range index and one facet query: 210 ms, 2 queries"""}],
   'final': 'The slow tenant had documents with a field the index did not cover, so the estimate was useless and every filter was evaluated after fetching. The fix was a range index and one facet query, and the measurement is what made it obvious.'},
 ],
 'mistakes': [
  {'title': 'Filtering on a field with no range index',
   'wrong': """cts:search(fn:collection("order"),
  cts:element-value-query(xs:QName("status"), "open"))   -- no index: a scan""",
   'right': """admin:database-add-range-element-index($cfg, $db,
  admin:database-range-element-index("string", "", "status", (), fn:false()))""",
   'why': 'Without an index the value query is evaluated against candidates that had to be fetched first, so the cost is proportional to the collection, not to the matches. You catch it in production by comparing query time with collection size: a filter that gets slower as data grows is not using an index.'},
  {'title': 'One query per document inside the server',
   'wrong': """for (const uri of cts.uris(null, null, cts.collectionQuery("article")))
  if (cts.doc(uri).toObject().tag === "x") hit(uri);""",
   'right': """cts.uris(null, null, cts.andQuery([
  cts.collectionQuery("article"), cts.jsonPropertyValueQuery("tag", "x")]))""",
   'why': 'Running code near the data does not make N queries cheap; it makes them invisible in network graphs while they hold a transaction open. You catch it by watching query counts per request rather than only latency.'},
  {'title': 'Using collections as tables',
   'wrong': """(: one collection per tenant, thousands of them :)
collections: ["tenant-4471", "tenant-4472", ...]""",
   'right': """(: a collection for the type, a directory for the tenant :)
collections: ["invoice"], uri: "/invoice/tenant-4471/2026/0412.json\"""",
   'why': 'Collections are labels and they are not ordered or hierarchical, so a per-tenant collection gives you nothing to range over and the management UI becomes unusable. You catch it when a query has to enumerate collections to build its scope.'},
  {'title': 'Ignoring conflict retries',
   'wrong': """declareUpdate();
xdmp.documentInsert("/budget/dept-7.json", newBudget);   // throws under contention""",
   'right': """for (let i = 0; i < 3; i++) {
  try { declareUpdate(); xdmp.documentInsert(...); break; }
  catch (e) { if (e.name !== "XDMP-CONFLICT") throw e; }
}""",
   'why': 'Optimistic concurrency means contention surfaces as an error, not a wait, so a write path without a retry fails under load exactly when it matters. You catch it as a burst of 500s that correlates with peak traffic and disappears when you retry by hand.'},
  {'title': 'Changing index configuration with no reindex plan',
   'wrong': """(: add an index and assume it is in use immediately :)""",
   'right': """for $f in xdmp:database-forests(xdmp:database("content"))
return xdmp:reindex((), (), $f);   -- one forest at a time, watched""",
   'why': 'The configuration applies at once but documents are only indexed for it as they are reindexed, so queries behave differently across the cluster until it finishes. You catch it by checking the forest reindexing status before you trust a filter in production.'},
 ],
 'interview': [
  {'q': 'What does it mean that MarkLogic is multi-model?',
   'a': 'One server holds JSON and XML documents, a graph of triples, and a search index, and a query can use all three in one transaction. Practically that means a document lookup, a full text search and a relationship traversal do not need three systems kept in step. The honest cost is that you learn one product deeply rather than three tools shallowly.'},
  {'q': 'How do you decide what to index?',
   'a': 'From the queries, the same way you would decide on an index in a relational database: every field you filter, sort, join or facet on needs a range index, and every path you search along needs the appropriate element or path index. The universal index covers text and structure automatically. Then you watch: a query whose time grows with the collection is a query without the index it needs.'},
  {'q': 'Explain how a transaction handles two concurrent writers.',
   'a': 'MarkLogic uses optimistic concurrency: each transaction reads and writes documents, and at commit it checks whether any document it touched changed since it read it. If so, the transaction fails with a conflict rather than blocking. The application retries, which is safe if the work is idempotent. That design keeps reads fast and makes write contention visible as errors you must handle.'},
  {'q': 'How would you design URIs for a document store that will grow for years?',
   'a': 'A hierarchical scheme with the entity type first, then the natural key, then a date or version: /invoice/tenant-4471/2026/0412.json. That makes directory queries possible, keeps related documents adjacent for range deletes and reindexing, and gives every document a stable identity for links. Avoid embedding mutable attributes in the URI, because a rename then becomes a delete and an insert.'},
  {'q': 'A search page takes four seconds. Walk through the diagnosis.',
   'a': 'First find out whether it is one query or many: count the queries per request, because a facet loop is the usual culprit. Then check that each filter has a range index and that the query is not fetching before filtering. Then look at page size and sort: sorting a large result set by a non-indexed value forces a full evaluation. Fixes follow the order: one query, indexed filters, facets from the same query, stable paging.'},
  {'q': 'How does the cluster stay available when a node fails?',
   'a': 'Forests are the unit of storage and each has replicas on other nodes. When a node goes down, the replicas of its forests take over, so the data stays available and the cluster stays writable. The trade is that replication is asynchronous by default, so a failover can lose the last few seconds of writes on that forest. Sizing replicas and forests is how you decide your exposure.'},
  {'q': 'When would you use TDE instead of writing a document for reporting?',
   'a': 'When the consumer speaks SQL: a BI tool, a JDBC connection, an analyst with a query editor. TDE projects a template over the documents so those tools see tables and columns without a copy of the data in another system. If the consumer is your own application code, reading the document directly is simpler and avoids a second model to keep in step.'},
  {'q': 'How do you model a many-to-many relationship?',
   'a': 'Either embed the identifiers and query with a range index or a join, or write triples and traverse them. Embedding is simpler when one side is small and reads are one-directional; triples are better when the relationship is the thing you query from both directions and it carries its own attributes. The failure mode to avoid is embedding a list that grows without bound, which turns every update into a rewrite of a huge document.'},
  {'q': 'What is the risk of doing heavy work inside a server-side transform?',
   'a': 'It holds a transaction open and consumes request threads, so a slow transform reduces the throughput of the whole cluster rather than one client. It also hides the work from your normal latency metrics because the time is spent inside the database. Keep transforms short and idempotent, and do anything that takes seconds in a background task with its own batching.'},
  {'q': 'How do you migrate a document shape across 40 million documents?',
   'a': 'Write the new shape on insert and update from that day on, backfill in batches with a transform that is idempotent, and make readers tolerate both shapes during the transition with a default. Track coverage with an estimate query until it is complete, then remove the compatibility code. Never do a single pass over everything in one transaction: it will not finish and it will block other work.'},
 ],
 'practice': [
  {'task': 'Model a document store for a support inbox: tickets with comments, tags and an assignee, queried by status, tag and assignee, sorted by last activity.',
   'good': 'One ticket document per URI with comments embedded if they are read with the ticket, or comments as separate documents in the same directory if they are long. Range indexes on status, tag and assignee, and a last-activity field maintained by the writer so sorting uses an index. The queries you cannot answer without a second structure are the ones to notice before ingest, not after.'},
  {'task': 'A team reports that a filter is slow only for large tenants. What do you check, in order?',
   'good': 'Whether the filter field has a range index, whether the query is filtered or unfiltered in the plan, how many documents the tenant has compared with the match count, and whether the query fetches documents before evaluating the condition. The likely answer is a missing index or a query that fetches first, and the fix is configuration plus a query rewrite, not more hardware.'},
  {'task': 'Design the ingest path for three sources that disagree about customer identity.',
   'good': 'Raw documents into a staging collection untouched, one harmonisation transform that maps each source to a canonical customer entity, a matching rule with a confidence and a manual review queue for ambiguous matches, and the canonical entity in its own collection with a stable URI. Staging is what makes a re-run possible when the matching rule changes, which it will.'},
 ],
 'next': [
  ['MongoDB', '/#/skill/mongodb'],
  ['Elasticsearch', '/#/skill/elasticsearch'],
  ['PostgreSQL', '/#/skill/postgresql'],
  ['System design', '/#/skill/systemdesign'],
 ],
}

COMPANY = [
 {'title': 'The search that was a scan',
  'context': 'A publisher replaced a search appliance and a relational database with one MarkLogic cluster, moved 40 million articles in a month, and launched a search page. It took four seconds. The documents were fine and the cluster was not loaded; the queries were asking for filters that had never been indexed, so every search fetched candidates and then threw most of them away.',
  'flow': [
   {'step': 'The launch page filtered on a date and a section, with no range index on either.',
    'code': """cts:search(fn:collection("article"),
  cts:and-query((
    cts:element-range-query(xs:QName("published"), ">=", xs:date("2026-01-01")),
    cts:element-value-query(xs:QName("section"), "business"))))"""},
   {'step': 'Each facet was a second query, so one page view became six passes over the same candidates.',
    'code': """cts:element-values(xs:QName("tag"), (), (), $q)   -- called once per facet"""},
   {'step': 'The fix was index configuration plus one query with facets from the same result set.',
    'code': """cts:element-values(xs:QName("tag"), (), ("frequency-order", "limit=12"), $q)"""},
   {'step': 'The team added a query-count metric per request, so the next N-query page was visible before launch.',
    'code': """// per request: count of cts:search and cts:element-values calls"""}],
  'failures': [
   {'what': 'The queries were written before the indexes were declared.',
    'why': 'In a document store the index configuration is the schema, and a filter on an unindexed field is evaluated after fetching, so the cost follows the collection size rather than the match count.',
    'fix': 'List every filter, sort and facet the product needs, declare the range indexes for them, and reindex before the query goes live.'},
   {'what': 'Facets were computed with one query each.',
    'why': 'Each extra query re-evaluates the candidate set, so a page with six facets does six times the work of the search it decorates, inside the same request.',
    'fix': 'Pass the same cts:query to a values query so the facets come from the index in one pass, and cache the counts briefly.'},
   {'what': 'Nothing measured queries per request.',
    'why': 'Latency alone does not say whether the problem is one slow query or six fast ones, so the team spent a day tuning hardware for a query-count problem.',
    'fix': 'Instrument query count and result-set size per request, and alert on a page that issues more than a handful of queries.'}],
  'question': 'For your slowest search page, how many queries does one page view actually issue?'},
 {'title': 'The approval that happened twice',
  'context': 'An insurance workflow approved claims by updating a claim document, decrementing a department budget document and writing an audit record. Two approvers clicked at the same moment, both transactions read the same budget, both committed, and the budget was decremented twice with two audit records that each looked correct.',
  'flow': [
   {'step': 'The writes were spread across three requests, so there was no single transaction to conflict.',
    'code': """await save(claim); await save(budget); await save(audit);   // three calls"""},
   {'step': 'The budget was read outside the write, so both requests saw the same balance.',
    'code': """const b = await read("/budget/dept-7.json");   // stale by commit time"""},
   {'step': 'The fix put all three writes in one transaction and let the conflict reject the second.',
    'code': """declareUpdate();
xdmp.documentInsert("/claim/991.json", approved);
xdmp.documentInsert("/budget/dept-7.json", decremented);
xdmp.documentInsert("/audit/991.json", audit);"""},
   {'step': 'The application retried only on conflict, with a bounded count and an idempotent body.',
    'code': """catch (e) { if (e.name !== "XDMP-CONFLICT") throw e; retry(); }"""}],
  'failures': [
   {'what': 'The three documents were written in three separate transactions.',
    'why': 'Multi-document atomicity is exactly what a transaction is for; splitting the writes means any failure between them leaves the system in a state no one designed.',
    'fix': 'One transaction for all three writes, so either the claim, the budget and the audit all change, or none do.'},
   {'what': 'The read happened before the write with no conflict detection.',
    'why': 'Without the document being read inside the same transaction, there is nothing for the commit to check, so two writers both succeed against the same stale value.',
    'fix': 'Read and write inside one transaction and let the optimistic check produce a conflict for the loser.'},
   {'what': 'No test ran two approvals concurrently.',
    'why': 'The race only appears under concurrency, so a sequential test suite passes while the bug is fully present.',
    'fix': 'Add a test that fires two approvals at once and asserts one success and one conflict, and run it in CI.'}],
  'question': 'Which of your writes span more than one document, and what happens when two of them run at once?'},
]

PROJECTS = [
 {'title': 'A document store with indexes that earn their place',
  'brief': 'Load 100,000 articles into a single node, run a filtered search with no range index and time it, add the index and reindex, then time the same query again. Add facets from the same query.',
  'time': 'An evening',
  'stack': 'MarkLogic (developer edition), Query Console, a generated data set',
  'steps': [
   {'text': 'Load the documents with a consistent URI scheme and two collections.',
    'code': """xdmp.documentInsert("/article/2026/05/" + id + ".json", doc,
  { collections: ["article", "published"] });"""},
   {'text': 'Time the filter before the index exists.',
    'code': """xdmp:elapsed-time(cts:search(fn:collection("article"),
  cts:element-range-query(xs:QName("published"), ">=", xs:date("2026-01-01"))))"""},
   {'text': 'Declare the range index, reindex, and time the same query.',
    'code': """admin:database-add-range-element-index($cfg, $db, $idx),
xdmp:reindex((), (), $forest)"""},
   {'text': 'Add facets from the same query and record the total page cost.',
    'code': """cts:element-values(xs:QName("tag"), (), ("frequency-order", "limit=10"), $q)"""}],
  'done': ['Two measured timings for the same query, before and after the index.', 'A facet count that comes from one query, not five.', 'A note on which filters still have no index and why.', 'A query-count number per page view.'],
  'learn': 'The index configuration is the schema, and the difference it makes is measurable in one evening.'},
 {'title': 'A transaction that survives two writers',
  'brief': 'Build an approval flow over three documents, then write a test that runs two approvals at the same instant and proves exactly one succeeds. Add the bounded conflict retry.',
  'time': 'A weekend',
  'stack': 'MarkLogic, server-side JavaScript, a small HTTP client for the concurrent test',
  'steps': [
   {'text': 'Write the three updates in one transaction.',
    'code': """declareUpdate();
xdmp.documentInsert("/claim/991.json", approved);
xdmp.documentInsert("/budget/dept-7.json", decremented);
xdmp.documentInsert("/audit/991.json", audit);"""},
   {'text': 'Run two approvals concurrently from the test.',
    'code': """Promise.all([approve(991), approve(991)])   // one wins, one conflicts"""},
   {'text': 'Add the retry, bounded, and make the body idempotent.',
    'code': """for (let i = 0; i < 3; i++) { try { approve(991); break; }
  catch (e) { if (e.name !== "XDMP-CONFLICT") throw e; } }"""},
   {'text': 'Verify the budget moved once and the audit has one record.',
    'code': """cts.search(cts.collectionQuery("audit")).toArray().length"""}],
  'done': ['One success and one conflict in the concurrent test.', 'A budget document decremented exactly once.', 'One audit record per approved claim.', 'A note on how many retries you allow and why.'],
  'learn': 'Optimistic concurrency turns a race into a conflict you handle, and only a concurrent test proves you handled it.'},
 {'title': 'An ingest path with staging and a harmonised entity',
  'brief': 'Ingest two sources that describe the same customers differently, keep raw copies in staging, harmonise into one entity document per customer, and expose a SQL view over the entity with a template.',
  'time': 'A weekend',
  'stack': 'MarkLogic, server-side JavaScript, a TDE template',
  'steps': [
   {'text': 'Write raw documents to staging with source-specific collections.',
    'code': """xdmp.documentInsert("/staging/crm/991.json", raw, { collections: ["staging","crm"] });"""},
   {'text': 'Harmonise into a canonical entity with a stable URI.',
    'code': """xdmp.documentInsert("/entity/customer/991.json", entity, { collections: ["entity","customer"] });"""},
   {'text': 'Deploy a template so the entity is queryable as a table.',
    'code': """// TDE template: context /entity/customer/*.json -> columns id, name, source"""},
   {'text': 'Re-run the harmonisation from staging after a rule change, and show the entity updated.',
    'code': """// same input, new transform, no re-fetch from the sources"""}],
  'done': ['Raw and harmonised copies both present and separately queryable.', 'A SQL view returning rows over the entity.', 'A re-run that proves staging makes the transform repeatable.', 'A note on what a conflicting match does.'],
  'learn': 'Keeping the raw copy is what makes a harmonisation rule changeable, and the entity is what everything else reads.'},
]

INTERVIEW_KINDS = ["fundamentals", "fundamentals", "practical", "system design", "system design",
                   "practical", "practical", "system design", "practical", "system design"]

DIAGRAMS = {"concept": {
  'Documents, URIs and the multi-model store': {
    'svg': chain([
      {'t': 'A document arrives', 's': 'JSON or XML, from any source', 'f': 'fails here: a document with no natural key forces a generated URI you cannot query'},
      {'t': 'It gets a URI', 's': 'identity and address in one', 'f': 'fails here: a mutable attribute in the URI turns a rename into a delete and an insert'},
      {'t': 'It joins collections', 's': 'labels, not tables', 'f': 'fails here: one collection per tenant gives a scope you must enumerate'},
      {'t': 'It is indexed on write', 's': 'text, structure, ranges', 'f': 'fails here: a field with no range index is filtered after fetching'},
      {'t': 'It is read by query', 's': 'search, range or URI', 'f': 'fails here: a per-document loop inside the server is N queries in one transaction'},
    ]),
    'caption': 'The life of a document, and the five decisions that decide whether it is queryable.',
    'steps': steps(
      ('A document arrives', 'is stored whole, with no schema to migrate', 'a document, and its type', 'no natural key means a generated URI you cannot reconstruct: the tell is code that searches to find something it should have addressed directly'),
      ('It gets a URI', 'gives identity and address in one string', 'a stable path, and a directory', 'a mutable attribute in the URI makes a rename a delete plus an insert: you notice when a link 404s after a data change'),
      ('It joins collections', 'labels the document for scoping queries', 'membership in one or more collections', 'a collection per tenant gives nothing to range over: the symptom is code that lists collections to build its scope'),
      ('It is indexed on write', 'builds text, structure and declared range indexes', 'index entries available to every query', 'an unindexed filter is evaluated after fetching: a query that gets slower as data grows is the signature'),
      ('It is read by query', 'uses the index to find candidates and fetch them', 'documents, or URIs', 'a loop that runs one query per document hides N queries in one transaction: query count per request is the metric that shows it')),
  },
  'Indexes are the schema: range indexes and the optimizer': {
    'svg': chain([
      {'t': 'A query needs a filter', 's': 'on a field the product sorts by', 'f': 'fails here: nobody checks whether that field has an index'},
      {'t': 'Declare the index', 's': 'type, path, collation', 'f': 'fails here: the declared type does not match the values, so the index never answers'},
      {'t': 'Reindex the data', 's': 'forest by forest, watched', 'f': 'fails here: config applies at once, documents only catch up as they are reindexed'},
      {'t': 'The optimizer uses it', 's': 'index intersection before fetch', 'f': 'fails here: a wrong option like unfiltered skips the check you wanted'},
      {'t': 'The query stays fast', 's': 'as the collection grows', 'f': 'fails here: latency that tracks collection size means the index is not being used'},
    ]),
    'caption': 'How a filter becomes an index, and where the configuration goes wrong.',
    'steps': steps(
      ('A query needs a filter', 'asks for a comparison the index may not cover', 'a candidate query plan', 'nobody checks for the index before shipping: the query works in a small test database and collapses at 40 million documents'),
      ('Declare the index', 'sets the scalar type, path and collation', 'a configuration change', 'a type mismatch means the index exists and is never used: you catch it by comparing query times with and without the index on the same data'),
      ('Reindex the data', 'brings existing documents into the new index', 'index entries for old documents', 'the config applies immediately but documents only catch up as they are reindexed: check forest reindexing status before trusting the filter'),
      ('The optimizer uses it', 'chooses index intersection or filtering', 'a plan, and a result set', 'an unfiltered option skips the exact check you wanted: you catch it as a result that includes documents the filter should have excluded'),
      ('The query stays fast', 'in time proportional to matches, not to the collection', 'a bounded response', 'latency that tracks collection size means the index is unused: that comparison is the only honest test')),
  },
}}

VIDEOS = {
 'Documents, URIs and the multi-model store': {
  'id': '4cUqMzsu0F4',
  'title': 'Combining Semantic with Document search and migrating RDBMS data to the MarkLogic database', 'channel': 'Adam Fowler on Tech', 'length': '5:12', 'views': '1.9K',
  'why': 'Shows a document store and a triple store used together in one query, which is the multi-model idea in five minutes. Thirteen years old, and the model it describes is the same one the product still uses.'},
 'Collections, directories and organising without a schema': {
  'id': 'qe-L7sJgt2A',
  'title': 'Fundamentals of the MarkLogic NoSQL Database - learn NoSQL', 'channel': 'Petrina Corine', 'length': '3:10', 'views': '305',
  'why': 'A small channel and a short overview of what the product stores and how documents are grouped. Thin on collections specifically, and the most useful thing found at this length.'},
 'Indexes are the schema: range indexes and the optimizer': {
  'id': 'VaEofqM0aOI',
  'title': 'Efficiently Update MarkLogic Content DB Index with ML Gradle', 'channel': 'vlogize', 'length': '1:21', 'views': '3',
  'why': 'Three views, and it is the only video found that shows an index change and the reindex that has to follow it, which is the operational half of this concept. Watch it for the sequence, not the depth.'},
 'Search: cts queries, relevance and facets': {
  'id': 'fwLW-1ygr5A',
  'title': 'Create a MarkLogic Search Widget', 'channel': 'Gary Russo', 'length': '20:07', 'views': '951',
  'why': 'Builds a search page end to end, so you see cts queries, facets and paging wired to a UI. Old, and the query shapes have not changed.'},
 'Transactions: ACID across documents': {
  'id': 'z2ul-lRKTAQ',
  'title': 'MarkLogic 9: Triples & Documents Together - taking it to the next level', 'channel': 'Progress Data Platform', 'length': '2:12', 'views': '465',
  'why': 'No dedicated transaction video was found, so this is the closest: it shows writes touching documents and triples in one update, which is where multi-document atomicity matters. Read the transaction concept before watching.'},
 'The server-side runtime: XQuery, JavaScript and the REST API': {
  'id': 'DPSmOt8SUvw',
  'title': 'Big Data Solutions - NoSQL with MarkLogic XQuery', 'channel': 'Rochelle Grubbs', 'length': '5:15', 'views': '4.6K',
  'why': 'A short walk through querying documents with XQuery inside the server, which is the runtime this concept is about. The JavaScript side uses the same functions.'},
 'Ingestion, TDE and the data hub pattern': {
  'id': 'yqLDHO8cD_g',
  'title': 'Getting Started with the MarkLogic Data Hub - Data Hub Basics', 'channel': 'Progress Data Platform', 'length': '3:25', 'views': '2.2K',
  'why': 'The official explanation of staging, harmonisation and the final entity, which is exactly the data hub shape this concept describes. Seven years old and still the clearest short version.'},
 'Scaling: forests, replicas and failover': {
  'id': '4UHM_sb9flI',
  'title': 'MLW SF: Elastic, Resilient Architectures With MarkLogic', 'channel': 'Progress Data Platform', 'length': '1:05:23', 'views': '337',
  'why': 'A conference talk on forests, replicas and how the cluster stays available through a node loss. Long and lightly viewed, and the only substantial treatment of the architecture found.'},
}
