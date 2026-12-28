# -*- coding: utf-8 -*-
"""Deep page: MongoDB."""
PAGE = {'title': 'MongoDB',
 'standfirst': 'MongoDB is easy to start and expensive to fix, because the schema decision you make in week one '
               'becomes the query you cannot make in month nine. This page is about the document model, the indexes '
               'that decide whether a query is 4ms or 4 seconds, and the failure modes that show up only after the '
               'data grows.',
 'what': {'plain': 'MongoDB stores JSON-like documents in collections. There is no schema enforced by the server '
                   'unless you add a validator, so the shape of a record lives in your application code. You declare '
                   'the indexes yourself, query with a JSON-shaped filter language, and build reports with an '
                   'aggregation pipeline. A production deployment is a replica set: one primary that takes writes, '
                   'two secondaries that copy them, and a write concern that decides how many of them must have the '
                   'write before your client hears about it. Everything a relational database gives you by default '
                   'is something you opt into here: constraints are validators you add, uniqueness is an index '
                   'option, and a join is either an embedded document or an aggregation stage.',
          'picture': 'An orders service keeps each order as one document with its line items embedded, so the order '
                     'page is a single read. Then someone embeds reviews inside the product document, a popular '
                     'product passes 10,000 reviews, and every product read now drags a megabyte of documents '
                     'through the network. The 16MB document limit arrives later as a write that fails on exactly '
                     'the products that matter most. The fix is almost never a bigger machine. It is a schema that '
                     'stops growing with usage.',
          'aside': 'The syntax takes an afternoon. The two decisions that hurt are what you embed and what you '
                   'index, and both are much cheaper to get right at the start than to change after a million '
                   'documents exist.'},
 'why': {'problem': 'Most projects that reach for MongoDB do it because a tutorial did, and then model the data like '
                    'SQL tables and join them back with $lookup. That works until the collection is large, at which '
                    'point the queries are slow, the indexes are missing, and nobody can say which document shape '
                    'the code actually expects. The symptom is always the same shape: one endpoint slower every '
                    'month, a collection that only grows, and no index that matches the filter the page actually '
                    'sends.',
         'before': 'Before document databases, a flexible field meant either a column per attribute or an '
                   'entity-attribute-value table, and both were miserable to query. The document model let one '
                   'record carry its own shape, which is genuinely better for content, catalogues and event '
                   'payloads, and worse for anything that needs a join across entities that change independently. '
                   'Being able to state that trade in one sentence is most of what an interviewer is testing when '
                   'they ask why you chose a document database.',
         'aside': 'The interview version of this: nobody asks you to write an insert. They ask you to choose between '
                  'embedding and referencing for a given feature, and to justify an index. Both answers are about '
                  'access patterns, not syntax.'},
 'concepts': [{'name': 'Documents, collections and the embedding decision',
               'body': 'One document is the unit of atomicity and the unit of the read. That single fact decides the '
                       'schema: put together what you read together and what must change together. Embed when the '
                       'child is small, bounded, and always read with the parent, like order line items. Reference '
                       'when the child is large, unbounded, shared, or changes on its own schedule, like reviews on '
                       'a product or a user on many orders. The failure mode is the unbounded array: an array inside '
                       'a document that grows with usage rather than with the record, which quietly makes every read '
                       'bigger until the document hits the 16MB limit and writes start failing on your best '
                       'customers. A useful test before you commit: if the child could outgrow a page, it is a '
                       'collection. Write the query the page needs first, then decide the shape that answers it in '
                       'one read.',
               'code': '// embed: line items belong to exactly one order and are read with it\n'
                       'await db.collection("orders").insertOne({\n'
                       '  _id: new ObjectId(),\n'
                       '  accountId: ObjectId("65f1c0de9a1b2c3d4e5f6a70"),\n'
                       '  status: "paid",\n'
                       '  total: NumberDecimal("4999.00"),\n'
                       '  items: [\n'
                       '    { sku: "TSHIRT-M", qty: 2, price: NumberDecimal("1999.50") },\n'
                       '    { sku: "CAP-01",   qty: 1, price: NumberDecimal("1000.00") },\n'
                       '  ],\n'
                       '  createdAt: new Date(),\n'
                       '});\n'
                       '\n'
                       '// reference: reviews are unbounded, so they live in their own collection\n'
                       'await db.collection("reviews").insertOne({\n'
                       '  productId: ObjectId("65f1c0de9a1b2c3d4e5f6a71"),\n'
                       '  authorId: ObjectId("65f1c0de9a1b2c3d4e5f6a72"),\n'
                       '  rating: 4, body: "Fits well", createdAt: new Date(),\n'
                       '});\n'
                       '\n'
                       '// the read that decides it: one document, no join\n'
                       'const order = await db.collection("orders").findOne(\n'
                       '  { _id: orderId, accountId }, { projection: { items: 1, total: 1, status: 1 } });',
               'lang': 'js'},
              {'name': 'BSON types, ObjectId and the 16MB document',
               'body': 'Documents are stored as BSON, which has more types than JSON and a few traps. An ObjectId is '
                       '12 bytes: a 4 byte timestamp, a 5 byte random value per process, and a 3 byte counter, which '
                       'is why it sorts roughly by creation time and why you should not treat it as a secret. Dates '
                       'must be Date objects, not strings, or every range query and every index behaves differently '
                       'than you expect. Numbers are int32, int64 or double, and money in a double loses precision '
                       'exactly the way a float does in any language, so use Decimal128. The hard limit is 16MB per '
                       'document, and the error when you cross it is BSONObjectTooLarge on a write that used to '
                       'work. One more trap: an ObjectId is unique per machine and process, not unpredictable, so it '
                       'is an identifier and never a secret token. Anything a user could guess or enumerate needs a '
                       'random token instead.',
               'code': '// money as Decimal128, dates as dates\n'
                       'await db.collection("invoices").insertOne({\n'
                       '  _id: new ObjectId(),\n'
                       '  amount: NumberDecimal("1250.75"),     // not 1250.75 as a double\n'
                       '  issuedAt: new Date("2026-12-01T00:00:00Z"),  // not "2026-12-01"\n'
                       '  dueAt: new Date("2026-12-31T00:00:00Z"),\n'
                       '});\n'
                       '\n'
                       '// ObjectId carries its creation time: useful for debugging, not for security\n'
                       'const id = new ObjectId();\n'
                       'id.getTimestamp();   // 2026-12-28T09:41:00.000Z\n'
                       '\n'
                       '// the limit, and the error you will actually see\n'
                       '// MongoServerError: object to insert too large.\n'
                       '// size: 17825792, maxSize: 16793600\n'
                       'db.collection("products").updateOne({ _id: pid }, { $push: { reviews: review } });\n'
                       '// once a product has ~100k reviews this throws, and only for popular products',
               'lang': 'js'},
              {'name': 'Indexes and the ESR rule',
               'body': 'Without an index, every query is a collection scan: MongoDB reads every document in the '
                       'collection and filters in memory, which is fine at 10,000 documents and fatal at 10 million. '
                       'A compound index is ordered, so it can only be used from its leading field. The rule for '
                       'ordering the fields is ESR: Equality fields first, then the Sort field, then Range fields. '
                       'Get it wrong and the index exists, is large, and never appears in a plan. Every index also '
                       'costs write time and memory, and MongoDB will not warn you about an index nothing uses. One '
                       'exception worth knowing: an index that leads with a very low cardinality field, such as a '
                       'boolean flag, is usually worse than one that leads with the field your filter is most '
                       'selective on, even when the boolean appears first in the query.',
               'code': '// the query: filter by two equalities, sort by date, bound by a range\n'
                       'db.orders.find({ accountId: acc, status: "paid", createdAt: { $gte: since } })\n'
                       '         .sort({ createdAt: -1 }).limit(20);\n'
                       '\n'
                       '// ESR: Equality, Sort, Range\n'
                       'db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 });\n'
                       '\n'
                       '// wrong order: the range in the middle stops the sort being served\n'
                       'db.orders.createIndex({ accountId: 1, createdAt: -1, status: 1 });   // sort still works, '
                       'filter less selective\n'
                       '\n'
                       '// partial index: only the rows this query can ever see\n'
                       'db.orders.createIndex({ createdAt: -1 },\n'
                       '  { partialFilterExpression: { status: "pending" } });\n'
                       '\n'
                       '// unique index as a correctness guarantee, not an optimisation\n'
                       'db.orders.createIndex({ accountId: 1, idempotencyKey: 1 }, { unique: true });',
               'lang': 'js'},
              {'name': 'explain() and the query planner',
               'body': 'explain("executionStats") is the diagnosis, not a guess. Read the winning plan: a COLLSCAN '
                       'means no index served the filter, an IXSCAN means one did. Then compare three numbers. '
                       'keysExamined is how many index entries were read, docsExamined is how many documents were '
                       'fetched, and nReturned is how many you asked for. When keysExamined is a million and '
                       'nReturned is twenty, the index is wrong or missing. When docsExamined equals keysExamined, '
                       'the index did not cover the fields you asked for, so every match cost a document read. The '
                       'one step people skip: run explain with the real filter values, because selectivity depends '
                       'on the data. When the planner picks badly, the rejected plans section shows which indexes it '
                       'considered and what it estimated for each, which is how you find out that an index exists '
                       'but was judged too expensive to use.',
               'code': 'db.orders.find({ accountId: acc, status: "paid" })\n'
                       '         .sort({ createdAt: -1 }).limit(20)\n'
                       '         .explain("executionStats");\n'
                       '\n'
                       '// the plan that means a missing index\n'
                       '// "stage": "COLLSCAN"\n'
                       '// "executionStats": { "nReturned": 20, "totalKeysExamined": 0,\n'
                       '//                     "totalDocsExamined": 1284003, "executionTimeMillis": 1840 }\n'
                       '\n'
                       '// the plan that means the index works\n'
                       '// "stage": "IXSCAN" -> "FETCH"\n'
                       '// "executionStats": { "nReturned": 20, "totalKeysExamined": 20,\n'
                       '//                     "totalDocsExamined": 20, "executionTimeMillis": 3 }\n'
                       '\n'
                       '// covered query: no FETCH at all, because the index holds every field\n'
                       'db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 });\n'
                       'db.orders.find({ accountId: acc, status: "paid" },\n'
                       '               { _id: 0, accountId: 1, status: 1, createdAt: 1 })\n'
                       '         .sort({ createdAt: -1 })\n'
                       '         .explain("executionStats");   // totalDocsExamined: 0',
               'lang': 'js'},
              {'name': 'The aggregation pipeline',
               'body': 'The pipeline is a list of stages, each taking the previous stage output. The order is the '
                       'performance: $match and $sort first so indexes can be used and the working set is small, '
                       '$group and $lookup after. $lookup is a join, and it runs per input document unless the '
                       'foreign field is indexed, which is how a pipeline that took 200ms in staging takes 12 '
                       'seconds in production. $facet runs several sub-pipelines over the same input, which is how '
                       'you return a page and a count in one round trip. allowDiskUse lets a big sort spill to disk '
                       'instead of failing at the 100MB memory limit. Two rules cover most pipelines: put $match and '
                       '$sort as early as the semantics allow, and never $lookup into a collection without an index '
                       'on the foreign field, because that stage runs once per input document.',
               'code': 'db.orders.aggregate([\n'
                       '  { $match: { accountId: acc, status: "paid",\n'
                       '              createdAt: { $gte: new Date("2026-01-01") } } },   // first, and indexed\n'
                       '  { $unwind: "$items" },\n'
                       '  { $group: { _id: "$items.sku", units: { $sum: "$items.qty" },\n'
                       '              revenue: { $sum: { $multiply: ["$items.qty", "$items.price"] } } } },\n'
                       '  { $sort: { revenue: -1 } },\n'
                       '  { $limit: 10 },\n'
                       '], { allowDiskUse: true });\n'
                       '\n'
                       '// page and total in one round trip\n'
                       'db.orders.aggregate([\n'
                       '  { $match: { accountId: acc } },\n'
                       '  { $facet: {\n'
                       '      data: [{ $sort: { createdAt: -1 } }, { $limit: 20 }],\n'
                       '      meta: [{ $count: "total" }],\n'
                       '  } },\n'
                       ']);\n'
                       '\n'
                       '// $lookup needs an index on the foreign field, or it is a scan per document\n'
                       'db.customers.createIndex({ _id: 1 });   // _id is indexed already\n'
                       'db.orders.createIndex({ customerId: 1 });',
               'lang': 'js'},
              {'name': 'Atomicity: one document, transactions, and when not to',
               'body': 'A write to one document is atomic: an update with $inc, $push or $set either fully applies '
                       'or does not, even with concurrent writers. That is why counters and state machines belong in '
                       'one document. Multi-document transactions exist since 4.0 and cost real latency and lock '
                       'pressure, so the design goal is to need them rarely. Where you do need one, use a session, '
                       'retry the whole transaction on TransientTransactionError, and keep it short, because a '
                       'transaction holds locks and a snapshot for its duration. The failure mode without a '
                       'transaction is the half-done operation: the order is written, the inventory decrement is '
                       'not, and no retry can tell which half happened. Transactions also need a replica set: on a '
                       'standalone server the driver refuses them, which is why a local Docker setup can hide the '
                       'problem until the first day in production.',
               'code': '// atomic in one document: two concurrent $inc calls cannot lose each other\n'
                       'await db.collection("counters").updateOne({ _id: "orders" }, { $inc: { seq: 1 } });\n'
                       '\n'
                       '// read-and-claim without a race: the filter is the lock\n'
                       'const job = await db.collection("jobs").findOneAndUpdate(\n'
                       '  { status: "queued" },\n'
                       '  { $set: { status: "running", startedAt: new Date(), worker: workerId } },\n'
                       '  { sort: { createdAt: 1 }, returnDocument: "after" });\n'
                       '\n'
                       '// multi-document transaction, with the retry the driver docs require\n'
                       'const session = client.startSession();\n'
                       'try {\n'
                       '  await session.withTransaction(async () => {\n'
                       '    await db.collection("orders").insertOne(order, { session });\n'
                       '    await db.collection("inventory").updateOne(\n'
                       '      { sku: order.items[0].sku, available: { $gte: 1 } },\n'
                       '      { $inc: { available: -1 } }, { session });\n'
                       '  }, { writeConcern: { w: "majority" }, readConcern: { level: "snapshot" } });\n'
                       '} finally { await session.endSession(); }\n'
                       '// retry the whole block on TransientTransactionError, not the failed statement',
               'lang': 'js'},
              {'name': 'Replica sets: write concern, read concern, read preference',
               'body': 'A replica set has one primary and two secondaries by default. Write concern says how many '
                       'nodes must acknowledge before the client is told the write succeeded: w:1 is the primary '
                       'only and can be lost in a failover, w:"majority" survives, and j:true forces the write into '
                       'the on-disk journal before the ack. Read concern decides what a read may see: "local" is '
                       'whatever the node has, "majority" is data that will not be rolled back, and "snapshot" is '
                       'for transactions. Read preference decides which node answers: primary reads are current, '
                       'secondary reads are cheaper and can be stale by seconds, which is why reading your own write '
                       'from a secondary is the classic "my update disappeared" bug. Note that uniqueness is '
                       'enforced on the primary, so a duplicate can only come from a missing index, never from the '
                       'replica set itself.',
               'code': '// the connection string that survives a failover\n'
                       'mongodb://u:p@n1:27017,n2:27017,n3:27017/app?replicaSet=rs0&w=majority&readPreference=primary\n'
                       '\n'
                       '// per-operation overrides\n'
                       'await db.collection("payments").insertOne(doc, { writeConcern: { w: "majority", j: true } '
                       '});\n'
                       'await db.collection("reports").find({}).readPref("secondaryPreferred");   // stale is fine '
                       'here\n'
                       '\n'
                       '// change streams: react to writes instead of polling\n'
                       'const cs = db.collection("orders").watch(\n'
                       '  [{ $match: { "operationType": { $in: ["insert", "update"] } } }],\n'
                       '  { fullDocument: "updateLookup" });\n'
                       'for await (const change of cs) {\n'
                       '  await notify(change.fullDocument);\n'
                       '}\n'
                       '// a change stream resumes from a token: store it, or you will replay or skip events',
               'lang': 'js'},
              {'name': 'Schema at scale: unbounded arrays, buckets and online migrations',
               'body': 'Two patterns carry most production MongoDB designs. The bucket pattern groups many small '
                       'readings into one document per hour or per day, so a year of per-minute metrics is 8,760 '
                       'documents instead of 525,600, and each one stays far from 16MB. The schema version field '
                       'lets old and new shapes live side by side, so a migration is a background job rather than a '
                       'maintenance window. Migrations run in batches with a $set over a range of ids, never one '
                       'updateMany across 40 million documents, and every write path keeps working during the change '
                       'because both shapes are readable. The bucket pattern has a cost too: changing one reading '
                       'means rewriting its whole bucket, so it suits append-heavy data and not records that are '
                       'edited after the fact.',
               'code': '// bucket pattern: one document per sensor per hour\n'
                       'await db.collection("readings").updateOne(\n'
                       '  { sensorId: sid, hour: new Date("2026-12-28T09:00:00Z") },\n'
                       '  { $push: { values: { t: new Date(), v: 21.4 } },\n'
                       '    $inc: { count: 1 },\n'
                       '    $setOnInsert: { sensorId: sid, hour: new Date("2026-12-28T09:00:00Z") } },\n'
                       '  { upsert: true });\n'
                       '\n'
                       '// TTL index: delete raw data after 90 days\n'
                       'db.collection("readings").createIndex({ hour: 1 }, { expireAfterSeconds: 90 * 86400 });\n'
                       '\n'
                       '// online migration in batches, with a schema version the code can branch on\n'
                       'let last = ObjectId("000000000000000000000000");\n'
                       'for (;;) {\n'
                       '  const batch = await db.collection("users")\n'
                       '    .find({ _id: { $gt: last }, schemaVersion: { $exists: false } })\n'
                       '    .sort({ _id: 1 }).limit(1000).toArray();\n'
                       '  if (!batch.length) break;\n'
                       '  await db.collection("users").bulkWrite(batch.map(u => ({\n'
                       '    updateOne: { filter: { _id: u._id },\n'
                       '                update: { $set: { schemaVersion: 2, displayName: u.name ?? "" } } },\n'
                       '  })));\n'
                       '  last = batch[batch.length - 1]._id;\n'
                       '  await sleep(50);   // leave the primary time for real traffic\n'
                       '}',
               'lang': 'js'},
              {'name': 'Sharding: the shard key decides everything',
               'body': 'A shard key maps each document to a shard, and the choice decides whether the cluster scales '
                       'or concentrates. A good key has high cardinality, appears in most queries, and does not '
                       'create a hot shard: a monotonically increasing key such as a timestamp sends every new write '
                       'to the same shard, which is the classic mistake. Hashed keys spread writes evenly and cost '
                       'you range queries. A compound key can give both, with the range field first and a high '
                       'cardinality field after it. Two consequences are permanent. The key is chosen at shard time '
                       'and is expensive to change, requiring a reshard. And a query without the key is a '
                       'scatter-gather across every shard, which is slower than the same query on an unsharded '
                       'collection. Choose the key from the queries and the write pattern, not from the document '
                       'shape.',
               'lang': 'js',
               'code': '// the queries first: what will the application filter on?\n'
                       'db.orders.createIndex({ customer_id: 1, created_at: -1 })\n'
                       '\n'
                       '// a monotonic key sends every insert to the last chunk on one shard\n'
                       'sh.shardCollection("shop.orders", { created_at: 1 })\n'
                       '\n'
                       '// a hashed key spreads writes but cannot serve a range query\n'
                       'sh.shardCollection("shop.orders", { customer_id: "hashed" })\n'
                       '\n'
                       '// a compound key: range on the first field, spread on the second\n'
                       'sh.shardCollection("shop.orders", { customer_id: 1, order_id: 1 })\n'
                       '\n'
                       'sh.status()\n'
                       '// shards: rs0 at rs0/host1:27017,host2:27017  and  rs1 at rs1/host3:27017,host4:27017\n'
                       '// chunks: rs0 12, rs1 12   -> even, and no hot shard on writes'},
              {'name': 'Collation: comparisons that respect a language',
               'body': 'By default MongoDB compares strings by their raw bytes, so an uppercase A sorts before a '
                       'lowercase a, and an accented character sorts after every unaccented one. A collation changes '
                       'that for a specific operation: strength, case level, locale and whether accents matter. Two '
                       'uses are common: a case insensitive uniqueness rule, so an email address cannot be '
                       'registered twice with different case, and a sort that a user would recognise as alphabetical '
                       'in their language. The trap is that a collation belongs to the index as well as the query, '
                       'and a query whose collation does not match the index collation cannot use that index, so it '
                       'silently scans. Set the collation on the collection when it is a property of the data, or on '
                       'both the index and the query when it is a property of one search.',
               'lang': 'js',
               'code': '// raw bytes: uppercase sorts before lowercase, and "É" sorts last\n'
                       'db.users.find().sort({ email: 1 })\n'
                       '\n'
                       '// a case and accent insensitive unique index on the address\n'
                       'db.users.createIndex(\n'
                       '  { email: 1 },\n'
                       '  { unique: true, collation: { locale: "en", strength: 2 } }\n'
                       ')\n'
                       '\n'
                       '// the query must carry the same collation, or the index is not used\n'
                       'db.users.find({ email: "ASHA@Example.com" })\n'
                       '        .collation({ locale: "en", strength: 2 })\n'
                       '\n'
                       'db.users.find({ email: "ASHA@Example.com" })\n'
                       '        .collation({ locale: "en", strength: 2 })\n'
                       '        .explain("executionStats").executionStats.totalDocsExamined\n'
                       '// 1 with the collation, and a COLLSCAN over every user without it'},
              {'name': 'Search: text indexes versus a dedicated search engine',
               'body': 'MongoDB has a text index with stemming, stop words and a relevance score, and it is enough '
                       'for a small product search inside one collection. It is not a search engine: no fuzzy '
                       'matching worth the name, no synonyms without work, no faceting beyond aggregation, no typo '
                       'tolerance, and a query that matches many terms can be slow. Atlas Search, built on Apache '
                       'Lucene, adds the features people expect: autocomplete, fuzzy matching, phrase and compound '
                       'queries, facets, and a separate index that does not slow the writes. The decision is volume '
                       'and expectation. A search box over ten thousand products in one collection is a text index. '
                       'A search product with relevance tuning, synonyms and per locale behaviour is a search '
                       'engine, and the honest answer is that a dedicated one costs less than building those '
                       'features on top of a database index.',
               'lang': 'js',
               'code': '// a text index: one per collection, and it costs write throughput\n'
                       'db.products.createIndex({ name: "text", description: "text" },\n'
                       '                        { weights: { name: 5, description: 1 } })\n'
                       '\n'
                       'db.products.find(\n'
                       '  { $text: { $search: "wireless earbuds" } },\n'
                       '  { score: { $meta: "textScore" } }\n'
                       ').sort({ score: { $meta: "textScore" } }).limit(10)\n'
                       '\n'
                       '// Atlas Search: a Lucene index declared next to the collection\n'
                       '// {\n'
                       '//   "mappings": { "dynamic": false, "fields": {\n'
                       '//     "name": [{ "type": "string", "analyzer": "lucene.standard" }],\n'
                       '//     "name.autocomplete": [{ "type": "autocomplete", "tokenization": "edgeGram" }]\n'
                       '//   }}\n'
                       '// }\n'
                       'db.products.aggregate([\n'
                       '  { $search: { index: "default", autocomplete: { query: "wire", path: "name.autocomplete" } '
                       '} },\n'
                       '  { $limit: 10 },\n'
                       '])'},
              {'name': 'Backup and restore: mongodump, snapshots and the oplog',
               'body': 'Three ways to protect a MongoDB deployment, and they fail differently. mongodump writes BSON '
                       'files and restores with mongorestore, which is portable and slow on a large database, and on '
                       'a sharded cluster it needs a balancer stop to be consistent. A filesystem or volume snapshot '
                       'is fast and restores in minutes, and it is only consistent if the journal and the files are '
                       'captured together, which the cloud snapshot tools do when they freeze the volume. A point in '
                       'time restore combines a base backup with the oplog, replaying to a moment, which is what you '
                       'need after a bad deploy at 09:03. A replica set is not a backup: a delete is replicated '
                       'within a second. Rehearse the restore on a copy, because the failure mode is discovering the '
                       'procedure needs a config server nobody backed up.',
               'lang': 'bash',
               'code': '# logical: portable, slow on a big database, per database or collection\n'
                       'mongodump --uri="mongodb://localhost:27017/shop" --gzip --out=/backup/2026-12-01\n'
                       'mongorestore --uri="mongodb://localhost:27017" --gzip --drop /backup/2026-12-01\n'
                       '\n'
                       '# a consistent snapshot on a replica set: stop writes, snapshot, resume\n'
                       "mongosh --eval 'db.fsyncLock()'\n"
                       '# take the volume snapshot here (aws ec2 create-snapshot, or the provider equivalent)\n'
                       "mongosh --eval 'db.fsyncUnlock()'\n"
                       '\n'
                       '# point in time: a base backup plus the oplog window\n'
                       'mongodump --uri="mongodb://localhost:27017" --oplog --out=/backup/base\n'
                       'mongorestore --uri="mongodb://localhost:27017" --oplogReplay \\\n'
                       '  --oplogLimit=1764637380:1 /backup/base\n'
                       '\n'
                       '# and prove it on a copy, with a number you can quote: restore 00:06:40'},
              {'name': 'Monitoring and profiling: which numbers explain a slow cluster',
               'body': 'The database status command gives the counters that matter: connections current and '
                       'available, opcounters for reads and writes, the cache dirty ratio, and the queue lengths for '
                       'readers and writers. A queue length that is consistently above zero means the storage cannot '
                       'keep up, which is a different problem from a slow query. The profiler records slow '
                       'operations with their plan, and it is the honest way to find what the application actually '
                       'runs: enable it at a threshold for a short window, read the shapes, then turn it off, '
                       'because it costs write throughput. At the cluster level, watch replication lag and the oplog '
                       'window, since a secondary that falls behind the oplog window needs a full resync. And watch '
                       'the connection count, because a pool per function instance is the most common way to exhaust '
                       'maxIncomingConnections.',
               'lang': 'js',
               'code': 'db.serverStatus().connections\n'
                       '// { current: 412, available: 587, totalCreated: 91822 }\n'
                       '\n'
                       'db.serverStatus().opcounters\n'
                       '// { insert: 12044, query: 88120, update: 3301, delete: 12, command: 41002 }\n'
                       '\n'
                       'db.serverStatus().wiredTiger.cache\n'
                       '// "bytes currently in the cache", "tracked dirty bytes in the cache"\n'
                       '\n'
                       '// the profiler: a short window, a threshold, then off again\n'
                       'db.setProfilingLevel(1, { slowms: 100 })\n'
                       'db.system.profile.find({ millis: { $gt: 200 } })\n'
                       '  .sort({ ts: -1 }).limit(5)\n'
                       '  .forEach(p => print(p.op, p.ns, p.millis, JSON.stringify(p.planSummary)))\n'
                       'db.setProfilingLevel(0)\n'
                       '\n'
                       'rs.printReplicationInfo()      // the oplog window, in hours'},
              {'name': 'Connection pooling: one pool per process, sized small',
               'body': 'A MongoDB connection is a server side thread and a socket, and the driver pool exists so an '
                       'application reuses a small number of them rather than opening one per request. The '
                       'arithmetic that surprises people is multiplication: twenty function instances with a default '
                       'pool of a hundred is two thousand connections against a limit that is often lower, and the '
                       'failure arrives as connection refused or a timeout during a scale up. Size the pool from the '
                       'concurrency the process actually needs, set a maxPoolSize explicitly, and make sure every '
                       'process shares one client rather than constructing one per request, which leaks pools and '
                       'descriptors. For serverless, where instances come and go, the pool size must be tiny and the '
                       'connection string should point at a proxy that multiplexes, because a hundred cold instances '
                       'each opening a pool is the same arithmetic with worse timing.',
               'lang': 'js',
               'code': '// one client per process, with an explicit pool size\n'
                       'const { MongoClient } = require("mongodb");\n'
                       '\n'
                       'const client = new MongoClient(process.env.MONGODB_URI, {\n'
                       '  maxPoolSize: 20,          // 20 instances -> 400 connections, under the limit\n'
                       '  minPoolSize: 2,\n'
                       '  maxIdleTimeMS: 60000,\n'
                       '  serverSelectionTimeoutMS: 5000,\n'
                       '});\n'
                       '\n'
                       'let db;\n'
                       'async function getDb() {\n'
                       '  if (!db) {\n'
                       '    await client.connect();\n'
                       '    db = client.db("shop");\n'
                       '  }\n'
                       '  return db;                // reused, not reconstructed per request\n'
                       '}\n'
                       '\n'
                       'module.exports = { getDb };\n'
                       '\n'
                       '// check the arithmetic against the server\n'
                       '// db.serverStatus().connections.available'},
              {'name': 'Capacity planning: working set, indexes and disk',
               'body': 'MongoDB performance is mostly a memory question: the working set, meaning the indexes plus '
                       'the documents that queries actually touch, should fit in RAM, and once it does not, every '
                       'read goes to disk and the latency changes shape. The estimate is the index sizes from the '
                       'collection stats plus the hot portion of the documents, and it is worth measuring rather '
                       'than guessing, because an index on a large collection can be a substantial fraction of the '
                       'data size. Disk needs room for the data, the indexes, the oplog and the headroom that '
                       'compaction and a resync require. Then the growth assumptions: write volume per day, '
                       'retention, and the document growth that an unbounded array causes. The number to watch is '
                       'the cache dirty ratio and the read queue, because they tell you the working set no longer '
                       'fits before the p99 does.',
               'lang': 'js',
               'code': '// the size of the data, and of every index on it\n'
                       'db.orders.stats().size            // documents, in bytes\n'
                       'db.orders.stats().totalIndexSize  // all indexes, in bytes\n'
                       'db.orders.stats().indexSizes      // per index\n'
                       '\n'
                       '// the working set estimate: indexes plus the documents that are hot\n'
                       'const s = db.orders.stats()\n'
                       'print("data GB", (s.size / 1e9).toFixed(1),\n'
                       '      "index GB", (s.totalIndexSize / 1e9).toFixed(1))\n'
                       '\n'
                       '// the oplog is disk too, and it has to cover the longest outage you tolerate\n'
                       'db.getSiblingDB("local").oplog.rs.stats().maxSize\n'
                       '\n'
                       '// the signal that the working set no longer fits\n'
                       'db.serverStatus().wiredTiger.cache["tracked dirty bytes in the cache"]'}],
 'worked': [{'title': 'The product page that grew a megabyte',
             'problem': 'A catalogue service embeds reviews inside each product document. The product page takes '
                        '90ms at launch. A year later the top twenty products take 1.4 seconds, the API pods move '
                        '400GB a day, and one product starts failing writes with a document-too-large error.',
             'steps': [{'text': 'Measure the document, not the collection: sort by size and look at the tail.',
                        'code': 'db.products.aggregate([\n'
                                '  { $project: { name: 1, reviews: { $size: "$reviews" },\n'
                                '                bytes: { $bsonSize: "$$ROOT" } } },\n'
                                '  { $sort: { bytes: -1 } }, { $limit: 5 },\n'
                                ']);\n'
                                '// { name: "Cotton T-Shirt", reviews: 41208, bytes: 15983012 }\n'
                                '// { name: "Steel Bottle",  reviews: 18044, bytes: 7012334 }',
                        'lang': 'js'},
                       {'text': 'Confirm the cost on the read path: the page fetches the whole array and throws most '
                                'of it away.',
                        'code': 'db.products.findOne({ _id: pid }, { name: 1, "reviews": { $slice: 5 } })\n'
                                '// still reads the full document from disk, then slices in memory\n'
                                '// explain: docsExamined 1, but the document is 15MB',
                        'lang': 'js'},
                       {'text': 'Move reviews to their own collection with the indexes the page needs, and keep only '
                                'a summary on the product.',
                        'code': 'db.reviews.createIndex({ productId: 1, createdAt: -1 });\n'
                                'db.reviews.createIndex({ productId: 1, rating: 1 });\n'
                                '\n'
                                'db.products.updateOne({ _id: pid }, {\n'
                                '  $set: { ratingAvg: 4.3, ratingCount: 41208 },\n'
                                '  $unset: { reviews: "" },\n'
                                '});',
                        'lang': 'js'},
                       {'text': 'Re-measure the same page and the same pod egress, because the point was the number, '
                                'not the schema.',
                        'code': '// before: 1.4s, 15MB document per read, egress 400GB/day\n'
                                '// after:  38ms, two reads (product 2KB + 5 reviews 4KB), egress 21GB/day\n'
                                '// writes on the biggest product: no longer fail',
                        'lang': 'js'}],
             'final': 'A schema that stops growing with usage: the parent document holds a summary, the child '
                      'collection holds the unbounded part, and the page costs two small reads instead of one huge '
                      'one.'},
            {'title': 'The query that had an index and still scanned',
             'problem': 'An admin list filters by account and date range, then sorts by date. There is already an '
                        'index on { accountId: 1, createdAt: -1, status: 1 }. EXPLAIN says IXSCAN, so the team '
                        'concludes the database is the problem. It takes 2.6 seconds.',
             'steps': [{'text': 'Read the three numbers instead of the stage name.',
                        'code': 'db.orders.find({ accountId: acc, status: "paid",\n'
                                '                 createdAt: { $gte: since, $lt: until } })\n'
                                '         .sort({ createdAt: -1 }).limit(20)\n'
                                '         .explain("executionStats").executionStats;\n'
                                '// nReturned: 20, totalKeysExamined: 812004, totalDocsExamined: 812004',
                        'lang': 'js'},
                       {'text': 'Name the cause: the range field sits before the equality field, so the index cannot '
                                'seek to the equality and then walk the sort.',
                        'code': '// wrong: equality, RANGE, equality\n'
                                '{ accountId: 1, createdAt: -1, status: 1 }\n'
                                '// ESR: equality, sort, range\n'
                                '{ accountId: 1, status: 1, createdAt: -1 }',
                        'lang': 'js'},
                       {'text': 'Rebuild the index in ESR order, and drop the old one so writes stop paying for it.',
                        'code': 'db.orders.createIndex({ accountId: 1, status: 1, createdAt: -1 },\n'
                                '  { background: true, name: "esr_orders" });\n'
                                'db.orders.dropIndex("accountId_1_createdAt_-1_status_1");',
                        'lang': 'js'},
                       {'text': 'Re-run the identical explain and compare all three numbers.',
                        'code': '// nReturned: 20, totalKeysExamined: 20, totalDocsExamined: 20\n'
                                '// executionTimeMillis: 3 (was 2610)\n'
                                '// the sort stage disappeared from the plan entirely',
                        'lang': 'js'}],
             'final': 'An index that was present but useless, found by reading keysExamined rather than trusting the '
                      'word IXSCAN, and fixed by field order rather than by adding hardware.'},
            {'title': 'The duplicate order from a retried insert',
             'problem': 'A checkout endpoint inserts an order, then calls the payment provider. On a flaky network '
                        'the driver retries the insert. Support finds two orders for one cart, one paid and one '
                        'pending, and the inventory was decremented twice. The collection holds 2.4 million orders '
                        'and every duplicate pair is within four seconds of itself.',
             'steps': [{'text': 'Find the duplicates and confirm the shape: same cart, seconds apart, different _id.',
                        'code': 'db.orders.aggregate([\n'
                                '  { $group: { _id: "$cartId", n: { $sum: 1 }, ids: { $push: "$_id" } } },\n'
                                '  { $match: { n: { $gt: 1 } } }, { $limit: 5 },\n'
                                ']);',
                        'lang': 'js'},
                       {'text': 'Add the guarantee at the database, not in application code: a unique index on the '
                                'thing that must be unique.',
                        'code': 'db.orders.createIndex({ accountId: 1, cartId: 1 }, { unique: true });\n'
                                '// E11000 duplicate key error collection: app.orders index: accountId_1_cartId_1',
                        'lang': 'js'},
                       {'text': 'Make the write idempotent with an upsert, so a retry returns the existing order '
                                'instead of failing the request.',
                        'code': 'const order = await db.collection("orders").findOneAndUpdate(\n'
                                '  { accountId, cartId },\n'
                                '  { $setOnInsert: { items, total, status: "created", createdAt: new Date() } },\n'
                                '  { upsert: true, returnDocument: "after" });\n'
                                '// a retry finds the document and returns it: same _id, no second order',
                        'lang': 'js'},
                       {'text': 'Prove it with concurrent requests, then check the inventory count, which is what '
                                'actually went wrong.',
                        'code': 'for i in $(seq 5); do curl -s -X POST localhost:3000/orders -H "authorization: '
                                'Bearer $T" \\\n'
                                '  -d \'{"cartId":"cart_991"}\' & done; wait\n'
                                '# orders for cart_991: 1\n'
                                '# inventory decrement: 1  (the second half now runs only for the winner)',
                        'lang': 'bash'}],
             'final': 'A duplicate that cannot be written, a retry that returns the first result, and a client that '
                      'no longer has to know whether its last request landed.'},
            {'title': 'The update that disappeared for two seconds',
             'problem': 'A user saves a profile change, the page reloads, and the old value is shown. It fixes '
                        'itself on refresh. The API reads from a secondary with secondaryPreferred to take load off '
                        'the primary, and the change was written a moment earlier. Support calls it the vanishing '
                        'save, and it never reproduces on a laptop.',
             'steps': [{'text': 'Reproduce with a deliberate pause, so the race is visible instead of occasional.',
                        'code': 'await db.collection("users").updateOne({ _id: uid }, { $set: { name: "Asha" } });\n'
                                'const fresh = await db.collection("users").findOne({ _id: uid '
                                '}).readPref("secondary");\n'
                                'console.log(fresh.name);   // "Asha"? or the old name, depending on replication lag',
                        'lang': 'js'},
                       {'text': 'Check the lag, because it tells you how wide the window is.',
                        'code': 'rs.printSecondaryReplicationInfo()\n'
                                '// source: n2:27017  syncedTo: Mon Dec 28 2026 14:41:07 GMT\n'
                                '//         0 secs (0 hrs) behind the primary\n'
                                '// on a busy primary under load this is often 1 to 5 seconds',
                        'lang': 'bash'},
                       {'text': 'Read your own writes from the primary, and keep secondary reads for pages where '
                                'stale is acceptable.',
                        'code': '// the write path and anything the user just changed\n'
                                'const me = await db.collection("users").findOne({ _id: uid }).readPref("primary");\n'
                                '\n'
                                '// reports and analytics can stay on secondaries\n'
                                'const rows = await db.collection("orders").find({}).readPref("secondaryPreferred");',
                        'lang': 'js'},
                       {'text': 'If the whole session must be consistent, use a causal session instead of guessing.',
                        'code': 'const session = client.startSession({ causalConsistency: true });\n'
                                'await db.collection("users").updateOne({ _id: uid }, { $set: { name: "Asha" } }, { '
                                'session });\n'
                                'const me = await db.collection("users").findOne({ _id: uid }, { session });   // '
                                'never older than the write',
                        'lang': 'js'}],
             'final': 'A stale read understood as replication lag rather than a cache bug, fixed by routing the read '
                      'that must be current to the primary, and left alone where stale was fine.'}],
 'mistakes': [{'title': 'Modeling it like SQL, then joining it back',
               'wrong': '// three collections, and every page is a $lookup\n'
                        'db.orders.aggregate([{ $lookup: { from: "customers", localField: "customerId",\n'
                        '  foreignField: "_id", as: "customer" } }]);',
               'right': 'embed what is read together and bounded, reference only what is unbounded or shared',
               'why': 'If every read needs a join, you have a relational schema paying document-database prices: '
                      '$lookup runs per input document, has no query planner of its own, and cannot use an index '
                      'unless the foreign field is indexed. You find it as a page whose latency grows with the '
                      'number of rows returned, and as explain output full of $lookup stages with high docsExamined. '
                      'Decide the access pattern first, embed the bounded child, and keep a denormalised summary for '
                      'the fields the list page shows.'},
              {'title': 'Embedding an array that grows with usage',
               'wrong': 'db.products.updateOne({ _id: pid }, { $push: { reviews: review } });',
               'right': 'a reviews collection with { productId, createdAt } indexed, and a rating summary on the '
                        'product',
               'why': 'An array that grows with time turns every parent read into a megabyte download and eventually '
                      'hits the 16MB document limit, which fails writes on exactly the busiest documents. You find '
                      'it as one endpoint slow only for popular items, as BSONObjectTooLarge errors in the log, and '
                      'as network egress that tracks your catalogue rather than your traffic. Watch the largest '
                      'documents with $bsonSize, and move any unbounded child to its own collection before it is a '
                      'problem. The 16MB limit is a wall, not a target to approach gradually.'},
              {'title': 'An index in the wrong order, or no index at all',
               'wrong': 'db.orders.find({ accountId: acc, status: "paid" }).sort({ createdAt: -1 });\n'
                        '// no index, so COLLSCAN over 1.28M documents',
               'right': 'createIndex({ accountId: 1, status: 1, createdAt: -1 }) and verify with explain',
               'why': 'A compound index is only usable from its leading field, so an index that starts with the '
                      'wrong column is a large object nothing reads, and a query without one scans the collection. '
                      'You find it as latency that grows with collection size rather than with result size, and as '
                      'keysExamined far above nReturned in explain. Index the equality fields, then the sort field, '
                      'then the range, and check every new query against explain before it ships.'},
              {'title': 'Reading your own writes from a secondary',
               'wrong': 'db.collection("users").findOne({ _id: uid }).readPref("secondaryPreferred");',
               'right': 'primary reads for anything the user just changed, secondaries for reports',
               'why': 'A secondary can be seconds behind, so a save followed by a reload shows the old value and the '
                      'user concludes the app is broken. You find it as a bug that never reproduces locally, only '
                      'for users on a busy shard, and that fixes itself on refresh. Route read-after-write traffic '
                      'to the primary, use a causal session where the whole flow must be consistent, and keep '
                      'secondary reads for pages where stale data is genuinely acceptable.'},
              {'title': 'Money in doubles and dates in strings',
               'wrong': '{ total: 1250.75, createdAt: "2026-12-01" }',
               'right': '{ total: NumberDecimal("1250.75"), createdAt: new Date("2026-12-01T00:00:00Z") }',
               'why': 'Doubles cannot represent most decimal amounts exactly, so sums drift and a ledger stops '
                      'reconciling, and a date stored as a string sorts lexicographically and cannot be compared '
                      'with a Date in an indexed range query. You find the first as a one-paisa discrepancy that '
                      'grows with volume, and the second as a date range that returns nothing, or as a TTL index '
                      'that never expires anything because the field is not a Date. Store money as Decimal128, store '
                      'instants as Date, and validate the types on the way in with a schema, because the database '
                      'accepts a string date without complaint and the index then simply never matches.'},
              {'title': 'A monotonic shard key',
               'wrong': 'sh.shardCollection("shop.orders", { created_at: 1 })',
               'right': 'a hashed or compound key that spreads writes and appears in the queries',
               'why': 'Every new document lands in the last chunk, so one shard takes all the writes while the '
                      'others idle, and the cluster is slower than one server. You find it as a single hot shard in '
                      'sh.status(). Choose the key from the write pattern and the query pattern, and remember it is '
                      'expensive to change later.'},
              {'title': 'A query without the shard key',
               'wrong': 'db.orders.find({ status: "paid" }) on a collection sharded by customer_id',
               'right': 'include the shard key, or accept that the query is a scatter-gather',
               'why': 'The router sends the query to every shard and merges the results, so latency is the slowest '
                      'shard and cost is the whole cluster. You find it in the profiler as many identical operations '
                      'across shards. Design the key from the queries the application really makes.'},
              {'title': 'A collation on the query but not the index',
               'wrong': 'a case insensitive query against an index created without a collation',
               'right': 'the same collation on the index and the query, or on the collection',
               'why': 'The index cannot serve a comparison it was not built for, so the query silently scans and the '
                      'index looks useless. You find it in explain as a COLLSCAN with totalDocsExamined equal to the '
                      'collection size. Set the collation where the data lives, or on both sides of every search.'},
              {'title': 'Building a search engine on a text index',
               'wrong': 'a text index and a regex for autocomplete and typo tolerance',
               'right': 'Atlas Search or a dedicated engine, with the text index left for simple matches',
               'why': 'Regex for autocomplete cannot use an index efficiently, and relevance tuning, synonyms and '
                      'facets are features you end up building badly. You find it as a search box that takes a '
                      'second and returns poor results. Match the tool to the expectation, not to the collection you '
                      'already have.'},
              {'title': 'Treating a replica set as a backup',
               'wrong': 'three replicas, so a delete can be recovered from a secondary',
               'right': 'a snapshot or dump plus the oplog, rehearsed on a copy',
               'why': 'The delete replicates within a second, so every member has the same data loss. You find it '
                      'when someone drops a collection at 09:03. Keep a point in time restore path that does not '
                      'depend on the replicas.'},
              {'title': 'A pool per request or per function instance',
               'wrong': 'new MongoClient() inside the handler, default pool size, hundreds of instances',
               'right': 'one client per process, an explicit small maxPoolSize, and a proxy in serverless',
               'why': 'Each client opens its own pool, so the connection count multiplies past the server limit and '
                      'the failures arrive during a scale up. You find it in db.serverStatus().connections. Share '
                      'one client, size it, and check the arithmetic before the traffic does.'},
              {'title': 'Planning capacity from the document size alone',
               'wrong': 'data is 40GB and the server has 64GB, so the working set fits',
               'right': 'indexes plus the hot documents, with headroom for the oplog and compaction',
               'why': 'Indexes can be a large fraction of the data size, and once the working set exceeds memory '
                      'every read goes to disk and p99 changes shape. You find it as a dirty cache ratio that stays '
                      'high. Measure index sizes with stats() rather than estimating from documents.'}],
 'interview': [{'q': 'Embed or reference: how do you decide?',
                'a': 'By the access pattern and the growth of the child. If the child is bounded, always read with '
                     'the parent, and must change atomically with it, embed it: order line items, an address, a '
                     'settings block. If it is unbounded, shared across parents, or changes on its own schedule, '
                     'reference it: reviews, activity logs, a user referenced by many orders. The question I ask is '
                     'what one page read has to fetch, and how big that child can get in three years.'},
               {'q': 'What is the ESR rule?',
                'a': 'The field order for a compound index: Equality fields first, then the Sort field, then Range '
                     'fields. Equality predicates let the index seek to a narrow slice, the sort field then lets the '
                     'index serve the ordering instead of an in-memory sort, and the range narrows what is left. '
                     'Putting the range before the sort is the classic mistake: the index exists, an IXSCAN appears '
                     'in the plan, and it still examines hundreds of thousands of keys.'},
               {'q': 'How do you read an explain plan?',
                'a': 'Look at winningPlan stage names first, then executionStats. COLLSCAN means no index served the '
                     'query. IXSCAN means one did, but the numbers decide whether it helped: totalKeysExamined '
                     'should be close to nReturned, and totalDocsExamined close to keysExamined means the index was '
                     'not covering. I also run it with real filter values, because selectivity depends on the data '
                     'and a plan on an empty staging collection proves nothing.'},
               {'q': 'What is atomic in MongoDB by default?',
                'a': 'A single document write is atomic, including updates that touch several fields, like $inc plus '
                     '$set on the same document. Multi-document operations are not atomic unless you use a '
                     'transaction. That is why counters, state machines and anything that must change together are '
                     'designed into one document.'},
               {'q': 'When would you use a multi-document transaction, and what does it cost?',
                'a': 'When two or more documents genuinely must change together and the design cannot be collapsed '
                     'into one document, such as moving money between two accounts. It costs latency, holds locks '
                     'and a snapshot for its duration, and needs retry logic on TransientTransactionError. I keep '
                     'them short, avoid network calls inside them, and treat needing one as a signal that the schema '
                     'might be wrong.'},
               {'q': 'Explain write concern and read concern.',
                'a': 'Write concern is how many replica set members must acknowledge before the client hears '
                     'success: w:1 is the primary only, w:"majority" survives a failover, and j:true waits for the '
                     'journal so an acknowledged write survives a crash. Read concern is what a read may see: local '
                     'is whatever that node has, majority is data that cannot be rolled back, snapshot is for '
                     'transactions. I use majority plus journaling for anything that represents money or an '
                     'irreversible action.'},
               {'q': 'Why does MongoDB have a 16MB document limit, and what do you do about it?',
                'a': 'It bounds the memory and network cost of a single document, which keeps reads predictable and '
                     'stops one record from dominating a node. When a document approaches it, the schema is wrong: '
                     'an unbounded array belongs in its own collection, time-series data belongs in buckets, and '
                     'large binary payloads belong in GridFS or object storage with the id in the document.'},
               {'q': 'How do you paginate a large collection?',
                'a': 'Not with skip: skip walks and discards the skipped documents, so page 500 costs far more than '
                     'page 1 and it is unstable when documents are inserted. I use a range on an indexed sort key, '
                     'taking the last value from the previous page as the cursor, or the _id when the sort is by '
                     'creation. The index has to match the sort, otherwise the database sorts in memory and the '
                     'memory limit bites.'},
               {'q': 'How do you find and fix a slow query here?',
                'a': 'Start from the slow query log or the profiler, take the actual filter and sort, and run '
                     'explain with executionStats. The plan tells me whether an index was used and the numbers tell '
                     'me whether it was useful. Then I either add or reorder the index, reduce the fields returned '
                     'with a projection, or move a $match earlier in a pipeline. I re-run the same explain '
                     'afterwards, because the numbers are the proof.'},
               {'q': 'When would you not use MongoDB?',
                'a': 'When the data is genuinely relational and the reports are multi-entity joins, when I need '
                     'complex multi-row transactions as the normal path, or when the team already runs Postgres '
                     'well. A relational database with a JSONB column covers flexible fields without giving up joins '
                     'and constraints. I would pick MongoDB for documents that are read and written as a unit, for '
                     'variable shapes, and for write-heavy event data with a clear per-document access pattern.'},
               {'q': 'How do you choose a shard key?',
                'a': 'From the queries and the write pattern: high cardinality, present in most queries, and no hot '
                     'shard. A monotonically increasing field sends every insert to one shard, and a purely hashed '
                     'key spreads writes but cannot serve a range query. A compound key can do both. The choice is '
                     'expensive to reverse, so it is a design decision rather than a tuning one.'},
               {'q': 'What happens to a query that does not include the shard key?',
                'a': 'The mongos router sends it to every shard and merges the results, so the latency is the '
                     'slowest shard and the cost is the cluster. It still works, which is why it survives review, '
                     'but it does not scale. If most queries cannot include the key, the key is wrong.'},
               {'q': 'What is a collation and what does it break?',
                'a': 'A per operation set of comparison rules: locale, strength, case and accent sensitivity. It '
                     'makes an email uniqueness rule case insensitive and a sort alphabetical in the user language. '
                     'It breaks index usage when the query collation does not match the index collation, so the '
                     'query scans. I set it on the collection when it describes the data, or on both the index and '
                     'the query.'},
               {'q': 'Text index or a search engine?',
                'a': 'A text index for a simple search inside one collection: stemming, stop words and a relevance '
                     'score. A dedicated engine or Atlas Search for autocomplete, typo tolerance, synonyms, facets '
                     'and relevance tuning, because building those on a text index means regex and a scan. The '
                     'decision is the expectation of the search box, not the size of the collection.'},
               {'q': 'How do you back up a replica set, and what does a snapshot not give you?',
                'a': 'A logical dump with mongodump, or a filesystem snapshot taken with writes frozen, and either '
                     'plus the oplog for a point in time restore. A snapshot alone gives you the moment it was '
                     'taken, not the moment before the bad deploy. A replica set is not a backup at all, because the '
                     'delete is replicated in a second.'},
               {'q': 'Which metrics tell you the cluster is in trouble?',
                'a': 'Connections current versus available, the reader and writer queues in WiredTiger, the cache '
                     'dirty ratio, replication lag and the oplog window. A queue that is consistently above zero '
                     'means the storage cannot keep up, which is not a slow query problem. I also read the profiler '
                     'for a short window to see what the application actually runs.'},
               {'q': 'How many connections should a pool have?',
                'a': 'Few, and explicitly: the concurrency the process needs, multiplied by the number of instances, '
                     'checked against the server limit. One client per process, not per request, and a small pool '
                     'with a proxy in serverless where instances come and go. The failure is multiplication, and it '
                     'arrives as connection refused during a scale up.'},
               {'q': 'How do you size a MongoDB server?',
                'a': 'The working set, which is the indexes plus the documents the queries actually touch, should '
                     'fit in memory; then disk for the data, the indexes, the oplog and the headroom a compaction or '
                     'a resync needs. I read index sizes from stats() rather than estimating, and I watch the dirty '
                     'cache ratio and the read queue for the moment the working set stops fitting.'}],
 'practice': [{'task': 'Model an order with line items, a customer and reviews, and write down for each relationship '
                       'whether it is embedded or referenced and why. Then write the three queries the UI needs and '
                       'confirm each is served by an index.',
               'good': 'An embedding decision justified by access pattern and growth, an index per query, and '
                       'explain output showing keysExamined close to nReturned. A good answer says what would change '
                       'the decision if the child became unbounded.'},
              {'task': 'Take a collection, run explain on its main query, and improve it until totalDocsExamined '
                       'equals nReturned or the query is covered.',
               'good': 'The before and after explain output quoted with numbers, the index order justified with ESR, '
                       'and the old index dropped. A good answer notices when the index cannot cover because of a '
                       'projection or a missing field.'},
              {'task': 'Write a batched migration that adds a field to every document without stopping writes, and '
                       'prove it can be re-run safely.',
               'good': 'Batches of a few thousand ordered by _id, a pause between batches, a schema version the read '
                       'path understands, and a re-run that changes nothing. A good answer watches replication lag '
                       'while it runs.'}],
 'next': [('MongoDB manual, data modelling', 'https://www.mongodb.com/docs/manual/data-modeling/'),
          ('MongoDB manual, indexes and ESR guidance', 'https://www.mongodb.com/docs/manual/applications/indexes/'),
          ('MongoDB manual, explain results', 'https://www.mongodb.com/docs/manual/reference/explain-results/'),
          ('MongoDB manual, replica set write concern',
           'https://www.mongodb.com/docs/manual/reference/write-concern/'),
          ('MongoDB, building with patterns (schema design patterns)',
           'https://www.mongodb.com/blog/post/building-with-patterns-a-summary')]}
