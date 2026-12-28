# -*- coding: utf-8 -*-
"""Deep page: MongoDB."""

from diagrams import chain, steps

PAGE = {
 'title': 'MongoDB',
 'standfirst': 'MongoDB is easy to start and expensive to fix, because the schema decision you make in week one becomes the query you cannot make in month nine. This page is about the document model, the indexes that decide whether a query is 4ms or 4 seconds, and the failure modes that show up only after the data grows.',
 'what': {
  'plain': 'MongoDB stores JSON-like documents in collections. There is no schema enforced by the server unless you add a validator, so the shape of a record lives in your application code. You declare the indexes yourself, query with a JSON-shaped filter language, and build reports with an aggregation pipeline. A production deployment is a replica set: one primary that takes writes, two secondaries that copy them, and a write concern that decides how many of them must have the write before your client hears about it. Everything a relational database gives you by default is something you opt into here: constraints are validators you add, uniqueness is an index option, and a join is either an embedded document or an aggregation stage.',
  'picture': 'An orders service keeps each order as one document with its line items embedded, so the order page is a single read. Then someone embeds reviews inside the product document, a popular product passes 10,000 reviews, and every product read now drags a megabyte of documents through the network. The 16MB document limit arrives later as a write that fails on exactly the products that matter most. The fix is almost never a bigger machine. It is a schema that stops growing with usage.',
  'aside': 'The syntax takes an afternoon. The two decisions that hurt are what you embed and what you index, and both are much cheaper to get right at the start than to change after a million documents exist.',
 },
 'why': {
  'problem': 'Most projects that reach for MongoDB do it because a tutorial did, and then model the data like SQL tables and join them back with $lookup. That works until the collection is large, at which point the queries are slow, the indexes are missing, and nobody can say which document shape the code actually expects. The symptom is always the same shape: one endpoint slower every month, a collection that only grows, and no index that matches the filter the page actually sends.',
  'before': 'Before document databases, a flexible field meant either a column per attribute or an entity-attribute-value table, and both were miserable to query. The document model let one record carry its own shape, which is genuinely better for content, catalogues and event payloads, and worse for anything that needs a join across entities that change independently. Being able to state that trade in one sentence is most of what an interviewer is testing when they ask why you chose a document database.',
  'aside': 'The interview version of this: nobody asks you to write an insert. They ask you to choose between embedding and referencing for a given feature, and to justify an index. Both answers are about access patterns, not syntax.',
 },
 'concepts': [
  {'name': 'Documents, collections and the embedding decision',
   'body': 'One document is the unit of atomicity and the unit of the read. That single fact decides the schema: put together what you read together and what must change together. Embed when the child is small, bounded, and always read with the parent, like order line items. Reference when the child is large, unbounded, shared, or changes on its own schedule, like reviews on a product or a user on many orders. The failure mode is the unbounded array: an array inside a document that grows with usage rather than with the record, which quietly makes every read bigger until the document hits the 16MB limit and writes start failing on your best customers. A useful test before you commit: if the child could outgrow a page, it is a collection. Write the query the page needs first, then decide the shape that answers it in one read.',
   'code': '''// embed: line items belong to exactly one order and are read with it
await db.collection("orders").insertOne({
  _id: new ObjectId(),
  accountId: ObjectId("65f1c0de9a1b2c3d4e5f6a70"),
  status: "paid",
  total: NumberDecimal("4999.00"),
  items: [
    { sku: "TSHIRT-M", qty: 2, price: NumberDecimal("1999.50") },
    { sku: "CAP-01",   qty: 1, price: NumberDecimal("1000.00") },
  ],
  createdAt: new Date(),
});

// reference: reviews are unbounded, so they live in their own collection
await db.collection("reviews").insertOne({
  productId: ObjectId("65f1c0de9a1b2c3d4e5f6a71"),
  authorId: ObjectId("65f1c0de9a1b2c3d4e5f6a72"),
  rating: 4, body: "Fits well", createdAt: new Date(),
});

// the read that decides it: one document, no join
const order = await db.collection("orders").findOne(
  { _id: orderId, accountId }, { projection: { items: 1, total: 1, status: 1 } });''',
   'lang': 'js'},
  {'name': 'BSON types, ObjectId and the 16MB document',
   'body': 'Documents are stored as BSON, which has more types than JSON and a few traps. An ObjectId is 12 bytes: a 4 byte timestamp, a 5 byte random value per process, and a 3 byte counter, which is why it sorts roughly by creation time and why you should not treat it as a secret. Dates must be Date objects, not strings, or every range query and every index behaves differently than you expect. Numbers are int32, int64 or double, and money in a double loses precision exactly the way a float does in any language, so use Decimal128. The hard limit is 16MB per document, and the error when you cross it is BSONObjectTooLarge on a write that used to work. One more trap: an ObjectId is unique per machine and process, not unpredictable, so it is an identifier and never a secret token. Anything a user could guess or enumerate needs a random token instead.',
   'code': '''// money as Decimal128, dates as dates
await db.collection("invoices").insertOne({
  _id: new ObjectId(),
  amount: NumberDecimal("1250.75"),     // not 1250.75 as a double
  issuedAt: new Date("2026-12-01T00:00:00Z"),  // not "2026-12-01"
  dueAt: new Date("2026-12-31T00:00:00Z"),
});

// ObjectId carries its creation time: useful for debugging, not for security
const id = new ObjectId();
id.getTimestamp();   // 2026-12-28T09:41:00.000Z

// the limit, and the error you will actually see
// MongoServerError: object to insert too large.
// size: 17825792, maxSize: 16793600
db.collection("products").updateOne({ _id: pid }, { $push: { reviews: review } });
// once a product has ~100k reviews this throws, and only for popular products''',
   'lang': 'js'},
  {'name': 'Indexes and the ESR rule',
   'body': 'Without an index, every query is a collection scan: MongoDB reads every document in the collection and filters in memory, which is fine at 10,000 documents and fatal at 10 million. A compound index is ordered, so it can only be used from its leading field. The rule for ordering the fields is ESR: Equality fields first, then the Sort field, then Range fields. Get it wrong and the index exists, is large, and never appears in a plan. Every index also costs write time and memory, and MongoDB will not warn you about an index nothing uses. One exception worth knowing: an index that leads with a very low cardinality field, such as a boolean flag, is usually worse than one that leads with the field your filter is most selective on, even when the boolean appears first in the query.',
   'code': '''// the query: filter by two equalities, sort by date, bound by a range
db.orders.find({ accountId: acc, status: "paid", createdAt: { $gte: since } })
         .sort({ createdAt: -1 }).limit(20);

// ESR: Equality, Sort, Range
db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 });

// wrong order: the range in the middle stops the sort being served
db.orders.createIndex({ accountId: 1, createdAt: -1, status: 1 });   // sort still works, filter less selective

// partial index: only the rows this query can ever see
db.orders.createIndex({ createdAt: -1 },
  { partialFilterExpression: { status: "pending" } });

// unique index as a correctness guarantee, not an optimisation
db.orders.createIndex({ accountId: 1, idempotencyKey: 1 }, { unique: true });''',
   'lang': 'js'},
  {'name': 'explain() and the query planner',
   'body': 'explain("executionStats") is the diagnosis, not a guess. Read the winning plan: a COLLSCAN means no index served the filter, an IXSCAN means one did. Then compare three numbers. keysExamined is how many index entries were read, docsExamined is how many documents were fetched, and nReturned is how many you asked for. When keysExamined is a million and nReturned is twenty, the index is wrong or missing. When docsExamined equals keysExamined, the index did not cover the fields you asked for, so every match cost a document read. The one step people skip: run explain with the real filter values, because selectivity depends on the data. When the planner picks badly, the rejected plans section shows which indexes it considered and what it estimated for each, which is how you find out that an index exists but was judged too expensive to use.',
   'code': '''db.orders.find({ accountId: acc, status: "paid" })
         .sort({ createdAt: -1 }).limit(20)
         .explain("executionStats");

// the plan that means a missing index
// "stage": "COLLSCAN"
// "executionStats": { "nReturned": 20, "totalKeysExamined": 0,
//                     "totalDocsExamined": 1284003, "executionTimeMillis": 1840 }

// the plan that means the index works
// "stage": "IXSCAN" -> "FETCH"
// "executionStats": { "nReturned": 20, "totalKeysExamined": 20,
//                     "totalDocsExamined": 20, "executionTimeMillis": 3 }

// covered query: no FETCH at all, because the index holds every field
db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 });
db.orders.find({ accountId: acc, status: "paid" },
               { _id: 0, accountId: 1, status: 1, createdAt: 1 })
         .sort({ createdAt: -1 })
         .explain("executionStats");   // totalDocsExamined: 0''',
   'lang': 'js'},
  {'name': 'The aggregation pipeline',
   'body': 'The pipeline is a list of stages, each taking the previous stage output. The order is the performance: $match and $sort first so indexes can be used and the working set is small, $group and $lookup after. $lookup is a join, and it runs per input document unless the foreign field is indexed, which is how a pipeline that took 200ms in staging takes 12 seconds in production. $facet runs several sub-pipelines over the same input, which is how you return a page and a count in one round trip. allowDiskUse lets a big sort spill to disk instead of failing at the 100MB memory limit. Two rules cover most pipelines: put $match and $sort as early as the semantics allow, and never $lookup into a collection without an index on the foreign field, because that stage runs once per input document.',
   'code': '''db.orders.aggregate([
  { $match: { accountId: acc, status: "paid",
              createdAt: { $gte: new Date("2026-01-01") } } },   // first, and indexed
  { $unwind: "$items" },
  { $group: { _id: "$items.sku", units: { $sum: "$items.qty" },
              revenue: { $sum: { $multiply: ["$items.qty", "$items.price"] } } } },
  { $sort: { revenue: -1 } },
  { $limit: 10 },
], { allowDiskUse: true });

// page and total in one round trip
db.orders.aggregate([
  { $match: { accountId: acc } },
  { $facet: {
      data: [{ $sort: { createdAt: -1 } }, { $limit: 20 }],
      meta: [{ $count: "total" }],
  } },
]);

// $lookup needs an index on the foreign field, or it is a scan per document
db.customers.createIndex({ _id: 1 });   // _id is indexed already
db.orders.createIndex({ customerId: 1 });''',
   'lang': 'js'},
  {'name': 'Atomicity: one document, transactions, and when not to',
   'body': 'A write to one document is atomic: an update with $inc, $push or $set either fully applies or does not, even with concurrent writers. That is why counters and state machines belong in one document. Multi-document transactions exist since 4.0 and cost real latency and lock pressure, so the design goal is to need them rarely. Where you do need one, use a session, retry the whole transaction on TransientTransactionError, and keep it short, because a transaction holds locks and a snapshot for its duration. The failure mode without a transaction is the half-done operation: the order is written, the inventory decrement is not, and no retry can tell which half happened. Transactions also need a replica set: on a standalone server the driver refuses them, which is why a local Docker setup can hide the problem until the first day in production.',
   'code': '''// atomic in one document: two concurrent $inc calls cannot lose each other
await db.collection("counters").updateOne({ _id: "orders" }, { $inc: { seq: 1 } });

// read-and-claim without a race: the filter is the lock
const job = await db.collection("jobs").findOneAndUpdate(
  { status: "queued" },
  { $set: { status: "running", startedAt: new Date(), worker: workerId } },
  { sort: { createdAt: 1 }, returnDocument: "after" });

// multi-document transaction, with the retry the driver docs require
const session = client.startSession();
try {
  await session.withTransaction(async () => {
    await db.collection("orders").insertOne(order, { session });
    await db.collection("inventory").updateOne(
      { sku: order.items[0].sku, available: { $gte: 1 } },
      { $inc: { available: -1 } }, { session });
  }, { writeConcern: { w: "majority" }, readConcern: { level: "snapshot" } });
} finally { await session.endSession(); }
// retry the whole block on TransientTransactionError, not the failed statement''',
   'lang': 'js'},
  {'name': 'Replica sets: write concern, read concern, read preference',
   'body': 'A replica set has one primary and two secondaries by default. Write concern says how many nodes must acknowledge before the client is told the write succeeded: w:1 is the primary only and can be lost in a failover, w:"majority" survives, and j:true forces the write into the on-disk journal before the ack. Read concern decides what a read may see: "local" is whatever the node has, "majority" is data that will not be rolled back, and "snapshot" is for transactions. Read preference decides which node answers: primary reads are current, secondary reads are cheaper and can be stale by seconds, which is why reading your own write from a secondary is the classic "my update disappeared" bug. Note that uniqueness is enforced on the primary, so a duplicate can only come from a missing index, never from the replica set itself.',
   'code': '''// the connection string that survives a failover
mongodb://u:p@n1:27017,n2:27017,n3:27017/app?replicaSet=rs0&w=majority&readPreference=primary

// per-operation overrides
await db.collection("payments").insertOne(doc, { writeConcern: { w: "majority", j: true } });
await db.collection("reports").find({}).readPref("secondaryPreferred");   // stale is fine here

// change streams: react to writes instead of polling
const cs = db.collection("orders").watch(
  [{ $match: { "operationType": { $in: ["insert", "update"] } } }],
  { fullDocument: "updateLookup" });
for await (const change of cs) {
  await notify(change.fullDocument);
}
// a change stream resumes from a token: store it, or you will replay or skip events''',
   'lang': 'js'},
  {'name': 'Schema at scale: unbounded arrays, buckets and online migrations',
   'body': 'Two patterns carry most production MongoDB designs. The bucket pattern groups many small readings into one document per hour or per day, so a year of per-minute metrics is 8,760 documents instead of 525,600, and each one stays far from 16MB. The schema version field lets old and new shapes live side by side, so a migration is a background job rather than a maintenance window. Migrations run in batches with a $set over a range of ids, never one updateMany across 40 million documents, and every write path keeps working during the change because both shapes are readable. The bucket pattern has a cost too: changing one reading means rewriting its whole bucket, so it suits append-heavy data and not records that are edited after the fact.',
   'code': '''// bucket pattern: one document per sensor per hour
await db.collection("readings").updateOne(
  { sensorId: sid, hour: new Date("2026-12-28T09:00:00Z") },
  { $push: { values: { t: new Date(), v: 21.4 } },
    $inc: { count: 1 },
    $setOnInsert: { sensorId: sid, hour: new Date("2026-12-28T09:00:00Z") } },
  { upsert: true });

// TTL index: delete raw data after 90 days
db.collection("readings").createIndex({ hour: 1 }, { expireAfterSeconds: 90 * 86400 });

// online migration in batches, with a schema version the code can branch on
let last = ObjectId("000000000000000000000000");
for (;;) {
  const batch = await db.collection("users")
    .find({ _id: { $gt: last }, schemaVersion: { $exists: false } })
    .sort({ _id: 1 }).limit(1000).toArray();
  if (!batch.length) break;
  await db.collection("users").bulkWrite(batch.map(u => ({
    updateOne: { filter: { _id: u._id },
                update: { $set: { schemaVersion: 2, displayName: u.name ?? "" } } },
  })));
  last = batch[batch.length - 1]._id;
  await sleep(50);   // leave the primary time for real traffic
}''',
   'lang': 'js'},
 ],
  'worked': [
   {'title': 'The product page that grew a megabyte',
    'problem': 'A catalogue service embeds reviews inside each product document. The product page takes 90ms at launch. A year later the top twenty products take 1.4 seconds, the API pods move 400GB a day, and one product starts failing writes with a document-too-large error.',
    'steps': [
     {'text': 'Measure the document, not the collection: sort by size and look at the tail.',
      'code': '''db.products.aggregate([
  { $project: { name: 1, reviews: { $size: "$reviews" },
                bytes: { $bsonSize: "$$ROOT" } } },
  { $sort: { bytes: -1 } }, { $limit: 5 },
]);
// { name: "Cotton T-Shirt", reviews: 41208, bytes: 15983012 }
// { name: "Steel Bottle",  reviews: 18044, bytes: 7012334 }''',
      'lang': 'js'},
     {'text': 'Confirm the cost on the read path: the page fetches the whole array and throws most of it away.',
      'code': '''db.products.findOne({ _id: pid }, { name: 1, "reviews": { $slice: 5 } })
// still reads the full document from disk, then slices in memory
// explain: docsExamined 1, but the document is 15MB''',
      'lang': 'js'},
     {'text': 'Move reviews to their own collection with the indexes the page needs, and keep only a summary on the product.',
      'code': '''db.reviews.createIndex({ productId: 1, createdAt: -1 });
db.reviews.createIndex({ productId: 1, rating: 1 });

db.products.updateOne({ _id: pid }, {
  $set: { ratingAvg: 4.3, ratingCount: 41208 },
  $unset: { reviews: "" },
});''',
      'lang': 'js'},
     {'text': 'Re-measure the same page and the same pod egress, because the point was the number, not the schema.',
      'code': '''// before: 1.4s, 15MB document per read, egress 400GB/day
// after:  38ms, two reads (product 2KB + 5 reviews 4KB), egress 21GB/day
// writes on the biggest product: no longer fail''',
      'lang': 'js'}],
    'final': 'A schema that stops growing with usage: the parent document holds a summary, the child collection holds the unbounded part, and the page costs two small reads instead of one huge one.'},
   {'title': 'The query that had an index and still scanned',
    'problem': 'An admin list filters by account and date range, then sorts by date. There is already an index on { accountId: 1, createdAt: -1, status: 1 }. EXPLAIN says IXSCAN, so the team concludes the database is the problem. It takes 2.6 seconds.',
    'steps': [
     {'text': 'Read the three numbers instead of the stage name.',
      'code': '''db.orders.find({ accountId: acc, status: "paid",
                 createdAt: { $gte: since, $lt: until } })
         .sort({ createdAt: -1 }).limit(20)
         .explain("executionStats").executionStats;
// nReturned: 20, totalKeysExamined: 812004, totalDocsExamined: 812004''',
      'lang': 'js'},
     {'text': 'Name the cause: the range field sits before the equality field, so the index cannot seek to the equality and then walk the sort.',
      'code': '''// wrong: equality, RANGE, equality
{ accountId: 1, createdAt: -1, status: 1 }
// ESR: equality, sort, range
{ accountId: 1, status: 1, createdAt: -1 }''',
      'lang': 'js'},
     {'text': 'Rebuild the index in ESR order, and drop the old one so writes stop paying for it.',
      'code': '''db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 },
  { background: true, name: "esr_orders" });
db.orders.dropIndex("accountId_1_createdAt_-1_status_1");''',
      'lang': 'js'},
     {'text': 'Re-run the identical explain and compare all three numbers.',
      'code': '''// nReturned: 20, totalKeysExamined: 20, totalDocsExamined: 20
// executionTimeMillis: 3 (was 2610)
// the sort stage disappeared from the plan entirely''',
      'lang': 'js'}],
    'final': 'An index that was present but useless, found by reading keysExamined rather than trusting the word IXSCAN, and fixed by field order rather than by adding hardware.'},
   {'title': 'The duplicate order from a retried insert',
    'problem': 'A checkout endpoint inserts an order, then calls the payment provider. On a flaky network the driver retries the insert. Support finds two orders for one cart, one paid and one pending, and the inventory was decremented twice. The collection holds 2.4 million orders and every duplicate pair is within four seconds of itself.',
    'steps': [
     {'text': 'Find the duplicates and confirm the shape: same cart, seconds apart, different _id.',
      'code': '''db.orders.aggregate([
  { $group: { _id: "$cartId", n: { $sum: 1 }, ids: { $push: "$_id" } } },
  { $match: { n: { $gt: 1 } } }, { $limit: 5 },
]);''',
      'lang': 'js'},
     {'text': 'Add the guarantee at the database, not in application code: a unique index on the thing that must be unique.',
      'code': '''db.orders.createIndex({ accountId: 1, cartId: 1 }, { unique: true });
// E11000 duplicate key error collection: app.orders index: accountId_1_cartId_1''',
      'lang': 'js'},
     {'text': 'Make the write idempotent with an upsert, so a retry returns the existing order instead of failing the request.',
      'code': '''const order = await db.collection("orders").findOneAndUpdate(
  { accountId, cartId },
  { $setOnInsert: { items, total, status: "created", createdAt: new Date() } },
  { upsert: true, returnDocument: "after" });
// a retry finds the document and returns it: same _id, no second order''',
      'lang': 'js'},
     {'text': 'Prove it with concurrent requests, then check the inventory count, which is what actually went wrong.',
      'code': '''for i in $(seq 5); do curl -s -X POST localhost:3000/orders -H "authorization: Bearer $T" \\
  -d '{"cartId":"cart_991"}' & done; wait
# orders for cart_991: 1
# inventory decrement: 1  (the second half now runs only for the winner)''',
      'lang': 'bash'}],
    'final': 'A duplicate that cannot be written, a retry that returns the first result, and a client that no longer has to know whether its last request landed.'},
   {'title': 'The update that disappeared for two seconds',
    'problem': 'A user saves a profile change, the page reloads, and the old value is shown. It fixes itself on refresh. The API reads from a secondary with secondaryPreferred to take load off the primary, and the change was written a moment earlier. Support calls it the vanishing save, and it never reproduces on a laptop.',
    'steps': [
     {'text': 'Reproduce with a deliberate pause, so the race is visible instead of occasional.',
      'code': '''await db.collection("users").updateOne({ _id: uid }, { $set: { name: "Asha" } });
const fresh = await db.collection("users").findOne({ _id: uid }).readPref("secondary");
console.log(fresh.name);   // "Asha"? or the old name, depending on replication lag''',
      'lang': 'js'},
     {'text': 'Check the lag, because it tells you how wide the window is.',
      'code': '''rs.printSecondaryReplicationInfo()
// source: n2:27017  syncedTo: Mon Dec 28 2026 14:41:07 GMT
//         0 secs (0 hrs) behind the primary
// on a busy primary under load this is often 1 to 5 seconds''',
      'lang': 'bash'},
     {'text': 'Read your own writes from the primary, and keep secondary reads for pages where stale is acceptable.',
      'code': '''// the write path and anything the user just changed
const me = await db.collection("users").findOne({ _id: uid }).readPref("primary");

// reports and analytics can stay on secondaries
const rows = await db.collection("orders").find({}).readPref("secondaryPreferred");''',
      'lang': 'js'},
     {'text': 'If the whole session must be consistent, use a causal session instead of guessing.',
      'code': '''const session = client.startSession({ causalConsistency: true });
await db.collection("users").updateOne({ _id: uid }, { $set: { name: "Asha" } }, { session });
const me = await db.collection("users").findOne({ _id: uid }, { session });   // never older than the write''',
      'lang': 'js'}],
    'final': 'A stale read understood as replication lag rather than a cache bug, fixed by routing the read that must be current to the primary, and left alone where stale was fine.'}],
  'mistakes': [
   {'title': 'Modeling it like SQL, then joining it back',
    'wrong': '''// three collections, and every page is a $lookup
db.orders.aggregate([{ $lookup: { from: "customers", localField: "customerId",
  foreignField: "_id", as: "customer" } }]);''',
    'right': '''embed what is read together and bounded, reference only what is unbounded or shared''',
    'why': 'If every read needs a join, you have a relational schema paying document-database prices: $lookup runs per input document, has no query planner of its own, and cannot use an index unless the foreign field is indexed. You find it as a page whose latency grows with the number of rows returned, and as explain output full of $lookup stages with high docsExamined. Decide the access pattern first, embed the bounded child, and keep a denormalised summary for the fields the list page shows.'},
   {'title': 'Embedding an array that grows with usage',
    'wrong': '''db.products.updateOne({ _id: pid }, { $push: { reviews: review } });''',
    'right': '''a reviews collection with { productId, createdAt } indexed, and a rating summary on the product''',
    'why': 'An array that grows with time turns every parent read into a megabyte download and eventually hits the 16MB document limit, which fails writes on exactly the busiest documents. You find it as one endpoint slow only for popular items, as BSONObjectTooLarge errors in the log, and as network egress that tracks your catalogue rather than your traffic. Watch the largest documents with $bsonSize, and move any unbounded child to its own collection before it is a problem. The 16MB limit is a wall, not a target to approach gradually.'},
   {'title': 'An index in the wrong order, or no index at all',
    'wrong': '''db.orders.find({ accountId: acc, status: "paid" }).sort({ createdAt: -1 });
// no index, so COLLSCAN over 1.28M documents''',
    'right': '''createIndex({ accountId: 1, status: 1, createdAt: -1 }) and verify with explain''',
    'why': 'A compound index is only usable from its leading field, so an index that starts with the wrong column is a large object nothing reads, and a query without one scans the collection. You find it as latency that grows with collection size rather than with result size, and as keysExamined far above nReturned in explain. Index the equality fields, then the sort field, then the range, and check every new query against explain before it ships.'},
   {'title': 'Reading your own writes from a secondary',
    'wrong': '''db.collection("users").findOne({ _id: uid }).readPref("secondaryPreferred");''',
    'right': '''primary reads for anything the user just changed, secondaries for reports''',
    'why': 'A secondary can be seconds behind, so a save followed by a reload shows the old value and the user concludes the app is broken. You find it as a bug that never reproduces locally, only for users on a busy shard, and that fixes itself on refresh. Route read-after-write traffic to the primary, use a causal session where the whole flow must be consistent, and keep secondary reads for pages where stale data is genuinely acceptable.'},
   {'title': 'Money in doubles and dates in strings',
    'wrong': '''{ total: 1250.75, createdAt: "2026-12-01" }''',
   'right': '''{ total: NumberDecimal("1250.75"), createdAt: new Date("2026-12-01T00:00:00Z") }''',
    'why': 'Doubles cannot represent most decimal amounts exactly, so sums drift and a ledger stops reconciling, and a date stored as a string sorts lexicographically and cannot be compared with a Date in an indexed range query. You find the first as a one-paisa discrepancy that grows with volume, and the second as a date range that returns nothing, or as a TTL index that never expires anything because the field is not a Date. Store money as Decimal128, store instants as Date, and validate the types on the way in with a schema, because the database accepts a string date without complaint and the index then simply never matches.'}],
  'interview': [
   {'q': 'Embed or reference: how do you decide?',
    'a': 'By the access pattern and the growth of the child. If the child is bounded, always read with the parent, and must change atomically with it, embed it: order line items, an address, a settings block. If it is unbounded, shared across parents, or changes on its own schedule, reference it: reviews, activity logs, a user referenced by many orders. The question I ask is what one page read has to fetch, and how big that child can get in three years.'},
   {'q': 'What is the ESR rule?',
    'a': 'The field order for a compound index: Equality fields first, then the Sort field, then Range fields. Equality predicates let the index seek to a narrow slice, the sort field then lets the index serve the ordering instead of an in-memory sort, and the range narrows what is left. Putting the range before the sort is the classic mistake: the index exists, an IXSCAN appears in the plan, and it still examines hundreds of thousands of keys.'},
   {'q': 'How do you read an explain plan?',
    'a': 'Look at winningPlan stage names first, then executionStats. COLLSCAN means no index served the query. IXSCAN means one did, but the numbers decide whether it helped: totalKeysExamined should be close to nReturned, and totalDocsExamined close to keysExamined means the index was not covering. I also run it with real filter values, because selectivity depends on the data and a plan on an empty staging collection proves nothing.'},
   {'q': 'What is atomic in MongoDB by default?',
    'a': 'A single document write is atomic, including updates that touch several fields, like $inc plus $set on the same document. Multi-document operations are not atomic unless you use a transaction. That is why counters, state machines and anything that must change together are designed into one document.'},
   {'q': 'When would you use a multi-document transaction, and what does it cost?',
    'a': 'When two or more documents genuinely must change together and the design cannot be collapsed into one document, such as moving money between two accounts. It costs latency, holds locks and a snapshot for its duration, and needs retry logic on TransientTransactionError. I keep them short, avoid network calls inside them, and treat needing one as a signal that the schema might be wrong.'},
   {'q': 'Explain write concern and read concern.',
    'a': 'Write concern is how many replica set members must acknowledge before the client hears success: w:1 is the primary only, w:"majority" survives a failover, and j:true waits for the journal so an acknowledged write survives a crash. Read concern is what a read may see: local is whatever that node has, majority is data that cannot be rolled back, snapshot is for transactions. I use majority plus journaling for anything that represents money or an irreversible action.'},
   {'q': 'Why does MongoDB have a 16MB document limit, and what do you do about it?',
    'a': 'It bounds the memory and network cost of a single document, which keeps reads predictable and stops one record from dominating a node. When a document approaches it, the schema is wrong: an unbounded array belongs in its own collection, time-series data belongs in buckets, and large binary payloads belong in GridFS or object storage with the id in the document.'},
   {'q': 'How do you paginate a large collection?',
    'a': 'Not with skip: skip walks and discards the skipped documents, so page 500 costs far more than page 1 and it is unstable when documents are inserted. I use a range on an indexed sort key, taking the last value from the previous page as the cursor, or the _id when the sort is by creation. The index has to match the sort, otherwise the database sorts in memory and the memory limit bites.'},
   {'q': 'How do you find and fix a slow query here?',
    'a': 'Start from the slow query log or the profiler, take the actual filter and sort, and run explain with executionStats. The plan tells me whether an index was used and the numbers tell me whether it was useful. Then I either add or reorder the index, reduce the fields returned with a projection, or move a $match earlier in a pipeline. I re-run the same explain afterwards, because the numbers are the proof.'},
   {'q': 'When would you not use MongoDB?',
    'a': 'When the data is genuinely relational and the reports are multi-entity joins, when I need complex multi-row transactions as the normal path, or when the team already runs Postgres well. A relational database with a JSONB column covers flexible fields without giving up joins and constraints. I would pick MongoDB for documents that are read and written as a unit, for variable shapes, and for write-heavy event data with a clear per-document access pattern.'}],
  'practice': [
   {'task': 'Model an order with line items, a customer and reviews, and write down for each relationship whether it is embedded or referenced and why. Then write the three queries the UI needs and confirm each is served by an index.',
    'good': 'An embedding decision justified by access pattern and growth, an index per query, and explain output showing keysExamined close to nReturned. A good answer says what would change the decision if the child became unbounded.'},
   {'task': 'Take a collection, run explain on its main query, and improve it until totalDocsExamined equals nReturned or the query is covered.',
    'good': 'The before and after explain output quoted with numbers, the index order justified with ESR, and the old index dropped. A good answer notices when the index cannot cover because of a projection or a missing field.'},
   {'task': 'Write a batched migration that adds a field to every document without stopping writes, and prove it can be re-run safely.',
    'good': 'Batches of a few thousand ordered by _id, a pause between batches, a schema version the read path understands, and a re-run that changes nothing. A good answer watches replication lag while it runs.'}],
  'next': [
   ('MongoDB manual, data modelling', 'https://www.mongodb.com/docs/manual/data-modeling/'),
   ('MongoDB manual, indexes and ESR guidance', 'https://www.mongodb.com/docs/manual/applications/indexes/'),
   ('MongoDB manual, explain results', 'https://www.mongodb.com/docs/manual/reference/explain-results/'),
   ('MongoDB manual, replica set write concern', 'https://www.mongodb.com/docs/manual/reference/write-concern/'),
   ('MongoDB, building with patterns (schema design patterns)', 'https://www.mongodb.com/blog/post/building-with-patterns-a-summary'),
   ],
}

VIDEOS = {
 'Documents, collections and the embedding decision': {
  'id': 'QAqK-R9HUhc', 'title': 'MongoDB Schema Design Best Practices', 'channel': 'MongoDB',
  'length': '9:58', 'views': '201K',
  'why': 'From the MongoDB team, and it argues the embedding decision from access patterns rather than from taste, which is the reasoning an interviewer is listening for. The visuals are the shopping-cart and product examples you will actually model.'},
 'BSON types, ObjectId and the 16MB document': {
  'id': 'TQ4KFPzb6vI', 'title': 'ObjectID and BSON in mongoDB', 'channel': 'Hitesh Choudhary',
  'length': '12:49', 'views': '45K',
  'why': 'Walks ObjectId byte by byte and then the BSON types, so the timestamp inside an id stops being magic. It is the most-watched English video that covers ObjectId and BSON together rather than only the id.'},
 'Indexes and the ESR rule': {
  'id': 'Z6_uA61ED8M', 'title': 'MongoDB Compound Index and Indexing', 'channel': 'The Zeroth Mind',
  'length': '9:17', 'views': '21K',
  'why': 'The largest audience I found on compound indexes specifically, and it builds the index order on screen with the query next to it. Small channel relative to the topic, and the only one that showed field order changing the plan.'},
 'explain() and the query planner': {
  'id': 'UMzt4PbHtm8', 'title': 'Tips and Tricks for Query Performance: Let Us .explain() Them', 'channel': 'MongoDB',
  'length': '44:44', 'views': '21K',
  'why': 'A long session from MongoDB on reading plans and the numbers that matter, which is exactly the skill this concept asks for. It is 45 minutes, so watch the first half for executionStats and skip the tooling tour at the end.'},
 'The aggregation pipeline': {
  'id': 'acvyf-Im-NU', 'title': 'Master MongoDB Aggregation Pipeline: $match, $unwind, $group, $project', 'channel': 'MongoDB',
  'length': '5:19', 'views': '9.6K',
  'why': 'Five minutes, four stages, one pipeline built in order, which is the whole shape of the thing. The longer aggregation courses cover more stages but bury the ordering lesson that decides whether a pipeline is fast.'},
 'Atomicity: one document, transactions, and when not to': {
  'id': 'ErszXERETr0', 'title': 'Transactions in MongoDB: Complete Walkthrough', 'channel': 'Engineering Digest',
  'length': '19:37', 'views': '35K',
  'why': 'Shows a session, a commit and a rollback against a real replica set, which is the part people skip when they read about transactions. Watch it for the retry handling as much as the syntax.'},
 'Replica sets: write concern, read concern, read preference': {
  'id': 'ZGHowQHMOoM', 'title': 'Understanding MongoDB Replication: A Step-by-Step Replica Set Creation.', 'channel': 'Ricardo Mello',
  'length': '18:12', 'views': '12K',
  'why': 'Creates a three-node replica set and then breaks it, which is how write concern stops being a checkbox. It does not go deep on read concern levels, so pair it with the write concern page in the docs.'},
 'Schema at scale: unbounded arrays, buckets and online migrations': {
  'id': 'lZDxMjHtaOY', 'title': 'MongoDB Schema Design Patterns | MongoDB Schema Design Best Practices | neeraj garg', 'channel': 'Neeraj Garg',
  'length': '29:06', 'views': '3.5K',
  'why': 'Covers the bucket, computed and subset patterns with the problem each one solves, which is the vocabulary this concept needs. Small channel, and the most complete English walkthrough of the patterns I found.'},
}

DIAGRAMS = {"concept": {
 'explain() and the query planner': {
  'svg': chain([
   {"t": "Driver and query", "s": "sends filter, sort, limit", "f": "fails here: the filter uses a field no index starts with, so nothing can be seeked"},
   {"t": "Planner", "s": "picks a plan from the available indexes and the statistics", "f": "fails here: the chosen plan is a COLLSCAN and nobody reads the plan"},
   {"t": "IXSCAN on the index", "s": "walks the index range in sort order", "f": "fails here: the range field sits before the sort field, so the index walks far more keys than needed"},
   {"t": "FETCH from documents", "s": "reads each matching document for the fields you asked for", "f": "fails here: docsExamined equals keysExamined on a million rows, so every key cost a document read"},
   {"t": "nReturned and the numbers", "s": "twenty documents, and the stats that prove it was cheap", "f": "fails here: the query is fast in staging on 10k documents and slow in production on 10M"},
  ]),
  'caption': "One query through the planner: where a missing or misordered index turns 3ms into 1.8 seconds.",
  'steps': steps(
   ("Driver and query", "sends the filter, sort and limit as one request, with no hint about how to answer it", "a filter and a sort the planner must satisfy", "the filter starts with a field no index leads with, so the planner has nothing to seek and falls back to a scan"),
   ("Planner", "chooses among the available indexes using statistics about the collection", "a winning plan, with the stages in order", "the plan is a COLLSCAN and the team never looks, so the cause stays invisible while latency climbs with collection size"),
   ("IXSCAN", "walks the index range in the order the index stores it, which can serve the sort for free", "matching index keys in sort order", "the range predicate sits before the sort field in the index, so the walk covers hundreds of thousands of keys to return twenty documents"),
   ("FETCH", "reads each matching document to get the fields the projection needs", "documents, then the projected fields", "the projection needs a field the index does not hold, so docsExamined equals keysExamined and the index saved nothing"),
   ("nReturned and stats", "reports twenty documents returned alongside keys and documents examined", "the three numbers you compare", "staging holds 10,000 documents so every plan looks fine, and the same query on 10 million documents is 600 times slower"),
  ),
 },
 'Replica sets: write concern, read concern, read preference': {
  'svg': chain([
   {"t": "Application", "s": "writes with a write concern and reads with a preference", "f": "fails here: it writes with w:1 and reads from a secondary, so the two disagree"},
   {"t": "Primary", "s": "accepts the write, appends to the oplog", "f": "fails here: the primary acknowledges before the journal, then crashes, and the write is gone"},
   {"t": "Secondaries", "s": "replicate the oplog, seconds behind under load", "f": "fails here: replication lag grows during a bulk job and reads go stale"},
   {"t": "Acknowledgement", "s": "w:majority replies once most members have it", "f": "fails here: the client waits longer and a timeout is retried, creating a duplicate without a unique index"},
   {"t": "Change stream", "s": "delivers committed changes to consumers", "f": "fails here: the resume token is not stored, so a restart replays or skips events"},
  ]),
  'caption': "A write crossing a replica set, and the four places consistency is decided.",
  'steps': steps(
   ("Application", "chooses the guarantees per operation instead of accepting a default", "a write concern on writes, a read preference on reads", "it writes with w:1 and immediately reads a secondary, so the page shows data older than the user's own save"),
   ("Primary", "takes every write, orders it, and appends it to the oplog", "the oplog entry that secondaries copy", "the primary acknowledges with j:false and then loses power, so a write the client was told succeeded never reaches disk"),
   ("Secondaries", "apply the oplog in order and serve reads when asked", "the replicated data, and their lag behind the primary", "a nightly bulk job saturates replication, lag reaches seconds, and every secondary read is stale by that much"),
   ("Acknowledgement", "returns success to the client once the write concern is satisfied", "a success the client can act on", "majority acknowledgement is slower, the client times out, retries the insert, and without a unique index the retry creates a second document"),
   ("Change stream", "reads committed changes from the oplog and delivers them in order", "change events plus a resume token", "the consumer restarts without the stored resume token, so it replays old events or skips the ones it missed"),
  ),
 },
}, "company": {
 'An orders service on a three-node replica set': {
  'svg': chain([
   {"t": "Checkout API", "s": "one insert per cart, with a unique key", "f": "fails here: no unique index, so a driver retry writes a second order"},
   {"t": "Primary", "s": "writes with majority and journal", "f": "fails here: the write waits on majority and the client times out, then retries"},
   {"t": "Inventory update", "s": "decrement inside the same transaction", "f": "fails here: the decrement runs outside the transaction and can be applied twice"},
   {"t": "Change stream", "s": "emits the order for notifications and analytics", "f": "fails here: the consumer resumes from the wrong token and double sends"},
   {"t": "Archive job", "s": "moves orders older than a year into a cold collection", "f": "fails here: a single deleteMany over millions of documents stalls the primary"},
  ]),
  'caption': "The five hops an order takes, and what each one costs when it goes wrong.",
  'steps': steps(
   ("Checkout API", "creates one order per cart, and makes the create safe to retry", "an insert carrying accountId and cartId", "the driver retries after a timeout and, with no unique index on cartId, the customer gets two orders and two shipments"),
   ("Primary", "accepts the write and waits for majority plus journal before replying", "an acknowledgement the client can trust", "majority acknowledgement adds milliseconds, the client's timeout is 500ms, and the retry storm begins exactly when the primary is slow"),
   ("Inventory update", "decrements stock inside the same transaction as the order insert", "a committed order and a decremented count", "the decrement runs as a separate call, the second attempt runs it again, and stock drifts below the real number"),
   ("Change stream", "publishes committed order changes to notifications and analytics", "change events with a resume token", "the consumer is restarted without its stored token and either replays a day of events or skips the ones it missed"),
   ("Archive job", "moves old orders to a cold collection in batches, off peak", "smaller working set for the hot collection", "a single deleteMany over millions of documents holds the primary busy, latency spikes for everyone, and the job is retried from the start"),
  ),
 },
}}

COMPANY = [
 {'title': 'An orders service on a three-node replica set',
  'context': 'A D2C brand runs its checkout on MongoDB: about 40 orders a second at peak, a three-node replica set, and one Node service that also feeds notifications and a warehouse integration. The data is small by internet standards, a few million orders, and the incidents are never about volume. They are about retries, replication lag and one background job at the wrong time.',
  'flow': [
   {'step': 'The driver connects with majority write concern and primary reads, because the order path cannot tolerate a stale read.',
    'code': '''mongodb://u:p@n1:27017,n2:27017,n3:27017/shop
  ?replicaSet=rs0&w=majority&journal=true&readPreference=primary&retryWrites=true''',
    'lang': 'bash'},
   {'step': 'One unique index makes the create safe to retry, and an upsert turns a retry into a read of the first result.',
    'code': '''db.orders.createIndex({ accountId: 1, cartId: 1 }, { unique: true });

const order = await db.collection("orders").findOneAndUpdate(
  { accountId, cartId },
  { $setOnInsert: { items, total, status: "created", createdAt: new Date() } },
  { upsert: true, returnDocument: "after" });''',
    'lang': 'js'},
   {'step': 'Stock moves inside the same transaction as the order, with the retry the driver documentation requires.',
    'code': '''await session.withTransaction(async () => {
  await db.collection("orders").insertOne(order, { session });
  await db.collection("inventory").updateOne(
    { sku, available: { $gte: qty } }, { $inc: { available: -qty } }, { session });
}, { writeConcern: { w: "majority" }, readConcern: { level: "snapshot" } });''',
    'lang': 'js'},
   {'step': 'Downstream systems read a change stream with a stored resume token, so a restart neither replays nor skips.',
    'code': '''const cs = db.collection("orders").watch([], { fullDocument: "updateLookup" });
for await (const change of cs) {
  await notify(change.fullDocument);
  await db.collection("checkpoints").updateOne(
    { _id: "orders-stream" }, { $set: { token: change._id } }, { upsert: true });
}''',
    'lang': 'js'},
   {'step': 'Archiving runs in batches of a few thousand at night, ordered by _id, with a pause between batches.',
    'code': '''db.orders.find({ createdAt: { $lt: cutoff } }).sort({ _id: 1 }).limit(2000)
// move each batch to orders_archive, then delete those exact _ids
// pause 100ms between batches and watch rs.printSecondaryReplicationInfo()''',
    'lang': 'js'}],
  'failures': [
   {'what': 'Two orders and two shipments for one cart, roughly thirty times in a week',
    'why': 'The driver retried an insert after a socket timeout, and there was no unique index on cartId, so both writes succeeded. The client had no idempotency key either, so the API could not tell the retry from a genuine second order.',
    'fix': 'A unique index on (accountId, cartId) plus an upsert on the same key, so a retry returns the first document. The index is the guarantee: application checks race under concurrency.'},
   {'what': 'Stock showing -4 for a best-selling size, with the warehouse disagreeing',
    'why': 'The decrement ran as a separate update after the order insert, so a failed request left the order written and the stock unchanged, and a retried request decremented twice. Nothing was atomic across the two collections.',
    'fix': 'Move the decrement into a transaction with the insert, and make the condition part of the update filter (available >= qty) so an over-sell cannot commit. Then reconcile nightly against the warehouse feed to catch anything the transaction could not.'},
   {'what': 'Order notifications arriving twice for the same order during a deploy',
    'why': 'The change stream consumer restarted without a stored resume token and resumed from the beginning of the oplog window, replaying a day of events into a notifier with no dedupe key.',
    'fix': 'Persist the resume token after each batch, and dedupe on order id in the consumer. The token makes replays rare; the dedupe key makes a replay harmless.'}],
  'question': 'In your own service, which of these three would a user notice before your monitoring did?'},
 {'title': 'A metrics store on the bucket pattern',
  'context': 'A SaaS product stores one reading per device per minute: 3,000 devices, about 4.3 million readings a day, and a dashboard that shows the last 24 hours per device. The first design was one document per reading, which grew the collection to a billion documents in under a year and made every dashboard query a range scan over millions of tiny documents.',
  'flow': [
   {'step': 'Writes go into one document per device per hour, with the reading pushed into an array and a counter incremented.',
    'code': '''db.readings.updateOne(
  { deviceId, hour },
  { $push: { v: { t: now, cpu: 0.42, mem: 0.71 } },
    $inc: { n: 1 }, $min: { minCpu: 0.42 }, $max: { maxCpu: 0.42 },
    $setOnInsert: { deviceId, hour } },
  { upsert: true });''',
    'lang': 'js'},
   {'step': 'The dashboard query matches the device and the hour range first, so the index does the work and the pipeline only touches the buckets it needs.',
    'code': '''db.readings.aggregate([
  { $match: { deviceId: id, hour: { $gte: since } } },
  { $unwind: "$v" },
  { $group: { _id: { $dateTrunc: { date: "$v.t", unit: "minute" } },
              cpu: { $avg: "$v.cpu" } } },
  { $sort: { "_id": 1 } },
]);''',
    'lang': 'js'},
   {'step': 'A TTL index removes raw buckets after 90 days, so the hot collection stays a bounded size.',
    'code': '''db.readings.createIndex({ hour: 1 }, { expireAfterSeconds: 90 * 86400 });
// TTL runs about once a minute and deletes whole documents, so a bucket is removed atomically''',
    'lang': 'js'},
   {'step': 'Dashboards read from a secondary, because a minute of staleness is fine for a chart and the primary should stay free for writes.',
    'code': '''db.readings.find({ deviceId: id }).readPref("secondaryPreferred");''',
    'lang': 'js'}],
  'failures': [
   {'what': 'Dashboard queries timing out after the collection passed 400 million documents',
    'why': 'One document per reading meant every 24 hour chart scanned millions of tiny documents, and the only index was on deviceId, so the time range was filtered after the fetch.',
    'fix': 'Bucket the readings by device and hour, index (deviceId, hour), and put $match first so the pipeline touches a few hundred documents instead of millions. The chart time went from 11 seconds to 240ms.'},
   {'what': 'The TTL index deleted nothing for a month, and the collection grew past the disk alarm',
    'why': 'The field the TTL index pointed at was stored as a string date, not a Date, so the TTL monitor could not compare it and silently skipped every document.',
    'fix': 'Store instants as Date, verify with a single document that a TTL actually removes it in a test collection, and alert on collection size growth rather than on disk alone.'},
   {'what': 'Two devices writing the same bucket lost readings under load',
    'why': 'The upsert without a unique index on (deviceId, hour) created two bucket documents for the same hour when two writers raced, so half the readings went to a document the query did not read.',
    'fix': 'A unique index on (deviceId, hour) turns the race into a duplicate key error that the driver retries into the existing bucket. The index is what makes upsert safe, not the upsert itself.'}],
  'question': 'What is the largest collection you have, and what is its size per document?'}]

PROJECTS = [
 {'title': 'A catalogue with reviews, modelled both ways',
  'brief': 'Build a small catalogue twice: once with reviews embedded in the product, once with reviews in their own collection. Load 50,000 reviews across 200 products, then measure the product page and the review list on both designs. The point is the number, not the opinion.',
  'time': '4 to 5 hours',
  'stack': 'MongoDB 7 in Docker, Node 22, the official mongodb driver, a seed script',
  'steps': [
   {'text': 'Write the seed script so both designs hold identical data, with a realistic distribution: a few products with thousands of reviews, most with a handful.',
    'code': '''// zipf-ish: product 1 gets 12,000 reviews, product 200 gets 3
const counts = Array.from({ length: 200 }, (_, i) => Math.max(3, Math.round(12000 / (i + 1))));
for (const [i, n] of counts.entries()) {
  const docs = Array.from({ length: n }, () => ({ productId: i + 1, rating: 1 + (i % 5), body: "..." }));
  await db.collection("reviews").insertMany(docs);       // design B
}''',
    'lang': 'js'},
   {'text': 'Measure the product page on both designs with the same query shape and log the document size.',
    'code': '''const t = Date.now();
const p = await db.collection("products_embedded").findOne({ _id: 1 });
console.log("embedded", Date.now() - t, "ms", "bytes", Object.bsonSize ? Object.bsonSize(p) : "n/a");

const t2 = Date.now();
const p2 = await db.collection("products").findOne({ _id: 1 });
const r2 = await db.collection("reviews").find({ productId: 1 }).limit(5).toArray();
console.log("referenced", Date.now() - t2, "ms", r2.length);''',
    'lang': 'js'},
   {'text': 'Add the aggregation that keeps a rating summary on the product, and run it as a background job.',
    'code': '''db.reviews.aggregate([
  { $group: { _id: "$productId", avg: { $avg: "$rating" }, n: { $sum: 1 } } },
  { $merge: { into: "products", on: "_id", whenMatched: "merge", whenNotMatched: "discard" } },
]);''',
    'lang': 'js'},
   {'text': 'Write the README with the two timings, the document sizes, and the condition under which you would choose the embedded design anyway.',
    'code': '''# Results
embedded:   1,240ms, 15.9MB document on product 1
referenced:    41ms, 2KB product + 5 reviews
# embedded is still right when the child is bounded: an order with 20 line items''',
    'lang': 'bash'}],
  'done': ['Two schemas holding the same data, with a seed script anyone can run',
           'Measured latency and document size for both, in the README',
           'A unique index on (productId, createdAt) and an explain showing an index scan',
           'A rating summary maintained by an aggregation with $merge',
           'One paragraph on when embedding wins anyway'],
  'learn': 'You will have made the embedding decision with numbers, which is the difference between an opinion and an answer in an interview.'},
 {'title': 'A job queue on findOneAndUpdate',
  'brief': 'Build a work queue in MongoDB with no extra infrastructure: workers claim jobs atomically, retry failures with a backoff, and a change stream wakes an indexer when a job completes. Then prove two workers never take the same job.',
  'time': '4 hours',
  'stack': 'MongoDB replica set (needed for change streams), Node, two worker processes',
  'steps': [
   {'text': 'Write the claim as one atomic findOneAndUpdate, so the filter is the lock and no two workers can win the same document.',
    'code': '''const job = await db.collection("jobs").findOneAndUpdate(
  { status: "queued", runAt: { $lte: new Date() } },
  { $set: { status: "running", startedAt: new Date(), worker: process.pid },
    $inc: { attempts: 1 } },
  { sort: { runAt: 1 }, returnDocument: "after" });
if (!job) return;   // nothing to do''',
    'lang': 'js'},
   {'text': 'Add a visibility timeout, so a worker that dies mid-job does not strand the document in running forever.',
    'code': '''// a sweeper that requeues jobs whose worker went quiet
await db.collection("jobs").updateMany(
  { status: "running", startedAt: { $lt: new Date(Date.now() - 5 * 60_000) } },
  { $set: { status: "queued" } });''',
    'lang': 'js'},
   {'text': 'Run two worker processes against 500 jobs and assert each job ran exactly once.',
    'code': '''node worker.js & node worker.js &
# then, in the shell:
db.jobs.aggregate([{ $group: { _id: "$_id", runs: { $sum: "$attempts" } } },
                   { $match: { runs: { $gt: 1 } } }, { $count: "duplicated" }])
// duplicated: 0''',
    'lang': 'bash'},
   {'text': 'Add a change stream so a consumer reacts to completions instead of polling every second.',
    'code': '''const cs = db.collection("jobs").watch([
  { $match: { "operationType": "update", "updateDescription.updatedFields.status": "done" } },
]);
for await (const c of cs) console.log("done", c.documentKey._id);''',
    'lang': 'js'}],
  'done': ['Two workers, 500 jobs, zero duplicates, proven with an aggregation',
           'A visibility timeout that requeues a job whose worker died',
           'Attempts and backoff stored on the document, so a poison job stops retrying',
           'A change stream consumer that reacts to completion in under a second'],
  'learn': 'You will understand why the filter in findOneAndUpdate is the concurrency control, and what a replica set gives you that a standalone server does not.'},
 {'title': 'A batched migration with a schema version',
  'brief': 'Take a collection of a million documents and add a field to every one of them while reads and writes keep running. Then prove the migration can be stopped, restarted and re-run without changing anything twice.',
  'time': '5 hours',
  'stack': 'MongoDB, Node, a load generator running during the migration',
  'steps': [
   {'text': 'Seed a million documents in the old shape, and start a small load generator that reads and writes throughout.',
    'code': '''for (let i = 0; i < 1000; i++) {
  await db.collection("users").insertMany(Array.from({ length: 1000 }, () => ({
    name: "user", email: "u@example.com", createdAt: new Date(),
  })));
}''',
    'lang': 'js'},
   {'text': 'Write the migration as idempotent batches ordered by _id, with a filter that skips already-migrated documents.',
    'code': '''let last = ObjectId("000000000000000000000000");
let done = 0;
for (;;) {
  const batch = await db.collection("users")
    .find({ _id: { $gt: last }, schemaVersion: { $exists: false } })
    .sort({ _id: 1 }).limit(2000).toArray();
  if (!batch.length) break;
  await db.collection("users").bulkWrite(batch.map(u => ({
    updateOne: { filter: { _id: u._id, schemaVersion: { $exists: false } },
                update: { $set: { schemaVersion: 2, displayName: u.name } } },
  })));
  last = batch[batch.length - 1]._id; done += batch.length;
  if (done % 20000 === 0) console.log(done, (await rsLag()));
  await new Promise(r => setTimeout(r, 25));
}''',
    'lang': 'js'},
   {'text': 'Watch replication lag during the run, and pause if the secondaries fall behind.',
    'code': '''rs.printSecondaryReplicationInfo()
// n2: 0 secs behind, n3: 1 sec behind   -> continue
// n2: 14 secs behind                    -> sleep longer between batches''',
    'lang': 'bash'},
   {'text': 'Re-run the same script and confirm it changes nothing, then remove the old field in a second, separate migration.',
    'code': '''// second run: done 0, because the filter skips every migrated document
// third step, weeks later: unset "name" once no read path uses it
db.users.updateMany({ schemaVersion: 2 }, { $unset: { name: "" } });''',
    'lang': 'js'}],
  'done': ['A million documents migrated with the app serving traffic the whole time',
           'A log line showing replication lag and batch progress',
           'A second run that changes nothing, proving idempotence',
           'A read path that handles both shapes while the migration runs'],
  'learn': 'You will know how to change a schema in place, which is the operation most likely to cause an outage in a document database and the one nobody practises.'}]

INTERVIEW_KINDS = [
 "fundamentals", "fundamentals", "debugging", "fundamentals", "fundamentals",
 "system design", "fundamentals", "practical", "debugging", "system design"]
