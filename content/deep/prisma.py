# -*- coding: utf-8 -*-
"""Deep page: Prisma."""
from diagrams import chain, steps

PAGE = {
 'title': 'Prisma',
 'standfirst': 'A TypeScript ORM built around one schema file, a generated client, and a migration history you can read.',
 'what': {
  'plain': 'Prisma is an ORM for TypeScript and Node: you describe your models in a schema.prisma file, a generator produces a typed client, and you query with that client. Migrations are SQL files generated from the schema diff and applied in order. The client is a real object with methods (findMany, create, update) rather than a query builder, so the API is compact, and the trade is that you see the SQL only when you turn logging on.',
  'picture': 'A team adds a comments feature. The schema file gains a Comment model with a relation to Post, one migration is generated, and the client already knows the new type. The page that lists posts with their comment counts runs one query for posts and one per post, and nobody notices until the list has fifty rows on a slow connection.',
  'aside': 'The thing to internalise: the schema file is the source of truth for types and migrations, but it is not the source of truth for query performance. That is still the SQL, and you have to look at it.',
 },
 'why': {
  'problem': 'A TypeScript backend needs typed database access, migrations that are reviewable, and an API a whole team can use without writing the same joins by hand. Hand-rolled SQL with a separate type definition drifts, and query builders make simple things verbose while still letting you write the slow query.',
  'before': 'Before Prisma, the usual choice was a model-based ORM with decorators and lazy relations, or a query builder with a thin type layer. Both work, and both leave the migration history in a state where nobody can say what ran in production and in what order.',
  'aside': 'What you accept: a generated client to keep in sync, a query engine process or binary between you and the database, and less direct control over the exact SQL than a builder gives you.',
 },
 'concepts': [],
 'worked': [
  {'title': 'A post list that runs two queries, not fifty',
   'problem': 'A blog index shows twenty posts with the author name and the three latest comments. The first version fetched posts, then looped for the author and for the comments: forty-one queries for one page.',
   'steps': [
    {'text': 'Ask for the relations inside the list query with select and include.',
     'code': """prisma.post.findMany({ take: 20, select: { id: true, title: true,
  author: { select: { name: true } },
  comments: { take: 3, orderBy: { createdAt: "desc" } } } })"""},
    {'text': 'Turn on the query log and count the queries that actually ran.',
     'code': """new PrismaClient({ log: [{ emit: "event", level: "query" }] })"""},
    {'text': 'If the count is still high, check whether the relation is being loaded per row by a loop you wrote.',
     'code': """// the loop is the bug, not the include
for (const p of posts) await prisma.comment.findMany({ where: { postId: p.id } });"""},
    {'text': 'Add the index the order and filter need, in the schema.',
     'code': """@@index([postId, createdAt])   // on Comment"""}],
   'final': 'Two queries for twenty posts, with the count read off the log rather than assumed. The index is in the schema, so it arrives in the next migration instead of in a ticket.'},
  {'title': 'A migration that needs a rename, not a drop',
   'problem': 'A column called name must become fullName. The generated migration drops name and adds fullName, which loses every value in production.',
   'steps': [
    {'text': 'Generate the migration and read the SQL before applying it.',
     'code': """npx prisma migrate dev --create-only --name rename_full_name
cat prisma/migrations/*/migration.sql"""},
    {'text': 'Replace the drop and add with a rename, and keep the rest of the file.',
     'code': """ALTER TABLE "User" RENAME COLUMN "name" TO "fullName";"""},
    {'text': 'Apply it in development, regenerate the client, and run the type check.',
     'code': """npx prisma migrate dev && npx prisma generate && npx tsc --noEmit"""},
    {'text': 'For a zero-downtime deploy, split it: add, backfill, switch reads, then drop.',
     'code': """-- deploy 1: ADD COLUMN "fullName"; UPDATE orders SET "fullName" = "name"
-- deploy 2: DROP COLUMN "name\""""}],
   'final': 'A migration you wrote rather than accepted, applied in an order that never leaves the old code reading a missing column. The --create-only flag is what makes the review possible.'},
  {'title': 'An interactive transaction that holds stock correctly',
   'problem': 'Placing an order decrements stock and creates the order. Under two concurrent requests, both read available stock of one, both decrement, and the item is sold twice.',
   'steps': [
    {'text': 'Use an interactive transaction so the read and the write share one connection.',
     'code': """await prisma.$transaction(async (tx) => { /* read, check, write */ });"""},
    {'text': 'Make the decrement conditional in SQL rather than in JavaScript.',
     'code': """const r = await tx.$executeRaw`update "Stock" set available = available - ${qty}
  where sku = ${sku} and available >= ${qty}`;
if (r === 0) throw new Error("out of stock");"""},
    {'text': 'Set the timeout deliberately and keep network calls out of the callback.',
     'code': """}, { timeout: 5000 });"""},
    {'text': 'Prove it with two concurrent requests in a test.',
     'code': """await Promise.allSettled([place(sku, 1), place(sku, 1)]);   // one succeeds"""}],
   'final': 'A conditional update inside a transaction is what prevents the double sell; a read-then-write in JavaScript cannot, because the check and the write are not atomic.'},
  {'title': 'Making a report query possible at all',
   'problem': 'Finance wants revenue per day for the last ninety days, grouped, with a running total. The client cannot express it, and the first attempt fetched every order and summed in Node.',
   'steps': [
    {'text': 'Write the query as SQL with a window function, and run it with $queryRaw.',
     'code': """const rows = await prisma.$queryRaw<{ day: Date; revenue: bigint; running: bigint }[]>`
  select date_trunc('day', "placedAt") as day,
         sum("totalCents") as revenue,
         sum(sum("totalCents")) over (order by date_trunc('day', "placedAt")) as running
  from "Order" where "placedAt" >= ${since}
  group by 1 order by 1`;"""},
    {'text': 'Type the result and convert the numeric types once, at the boundary.',
     'code': """rows.map((r) => ({ day: r.day, revenue: Number(r.revenue), running: Number(r.running) }))"""},
    {'text': 'Add the index the range filter needs.',
     'code': """@@index([placedAt])"""},
    {'text': 'Check the plan, since a raw query gets no help from the client.',
     'code': """-- EXPLAIN ANALYZE: Index Scan on "Order_placedAt_idx\""""}],
   'final': 'A window function in SQL, typed at the boundary, with the index in the schema. The aggregation happens where the data is, not after shipping it to Node.'},
 ],
 'mistakes': [
  {'title': 'Creating a client per request',
   'wrong': """app.use((req, res, next) => { req.prisma = new PrismaClient(); next(); });""",
   'right': """export const prisma = new PrismaClient();   // one per process""",
   'why': 'Each client opens connections and starts a query engine, so per-request clients exhaust the database connection limit under load and add latency to every request. You catch it as connection errors that appear only under concurrency, and a connection count that spikes with request rate.'},
  {'title': 'A loop with a query inside',
   'wrong': """for (const p of posts) p.count = await prisma.comment.count({ where: { postId: p.id } });""",
   'right': """include: { _count: { select: { comments: true } } }   // or a groupBy in one query""",
   'why': 'The client has no lazy loading, so an N+1 is always code you wrote, which makes it easy to find and easy to miss in review. You catch it by counting queries per request from the query event, not by looking at the response time on a fast machine.'},
  {'title': 'Accepting the generated migration unread',
   'wrong': """npx prisma migrate dev --name changes   // and commit whatever it wrote""",
   'right': """npx prisma migrate dev --create-only --name rename_full_name   // then read and edit""",
   'why': 'The diff cannot infer intent, so a rename becomes a drop and an add, and a type change can rewrite a table. You catch it in review: the SQL is in the pull request, and a migration nobody read is a schema change nobody approved.'},
  {'title': 'Building without generating the client',
   'wrong': """npm run build   // in CI, with no prisma generate first""",
   'right': """npx prisma generate && npx tsc --noEmit && npm run build""",
   'why': 'The client is generated, so a schema change that is not regenerated compiles against old types and fails at runtime on a field that no longer exists. You catch it as a build that passes locally and a container that throws on the first request touching the changed model.'},
  {'title': 'Using $queryRawUnsafe with a template string',
   'wrong': """prisma.$queryRawUnsafe(`select * from "User" where email = '${email}'`)""",
   'right': """prisma.$queryRaw`select * from "User" where email = ${email}`""",
   'why': 'The unsafe variant takes a finished string, so the value becomes part of the statement and a crafted email changes the query. You catch it in review, with a lint rule that bans the unsafe variants outside a small allowlist.'},
 ],
 'interview': [
  {'q': 'What does the schema file give you that a set of TypeScript interfaces does not?',
   'a': 'It is the source for three things at once: the database migration, the generated client types and the relations the client can include. Interfaces give you types only, and they drift from the database the first time somebody changes a column in a migration and forgets the interface. With Prisma a change to the schema file makes the migration and the types move together.'},
  {'q': 'Explain how include works and what it costs.',
   'a': 'include tells the client to fetch a relation alongside the parent, and the client issues the extra queries and assembles the result, or uses a join depending on the relation and provider. The cost is that a list of twenty posts with two relations can be three or more queries, which is fine, and a loop with a query inside is not. The way to know is the query event log, not intuition.'},
  {'q': 'How do you handle a schema change that needs a data backfill?',
   'a': 'Generate the migration with --create-only so nothing is applied, then edit the SQL to add the new column, backfill it, and only later drop the old one. That means two deploys for a zero-downtime change: one that adds and backfills while old code still reads the old column, and one that removes it once no code reads it. The migration history stays linear and every step is reviewable.'},
  {'q': 'What is the difference between $transaction with an array and with a callback?',
   'a': 'The array form batches independent statements into one transaction, which is what you want for a set of writes that must all land. The callback form gives you a transaction client so you can read, decide and write inside one transaction, which is what you want when the decision depends on the data. The callback holds a connection and has a timeout, so it should contain database work and nothing that waits on a network.'},
  {'q': 'How do you prevent overselling with Prisma?',
   'a': 'Not with a read followed by a write in JavaScript, because the check and the update are two statements even inside a transaction unless the database enforces the condition. Use a conditional update (available >= qty in the where clause or in raw SQL) and treat zero rows affected as out of stock, or take a row lock with a serialisable isolation level. Then prove it with two concurrent requests in a test.'},
  {'q': 'When would you drop to raw SQL?',
   'a': 'For window functions, recursive CTEs, lateral joins, bulk upserts with a complex conflict target, and anything where the plan matters more than the ergonomics. Use $queryRaw with a tagged template so parameters stay bound, type the result with a generic, and keep those queries in one module so they are easy to find, test and explain.'},
  {'q': 'How does Prisma behave in a serverless deployment?',
   'a': 'Every concurrent invocation wants a connection, and the query engine adds to that, so the limit is reached quickly without a pooler. The usual answers are a connection pooler in front of the database, a driver adapter that speaks HTTP, or a provider that pools for you. Creating the client per request makes it worse, so one client per process and a pooler is the shape to aim for.'},
  {'q': 'How do you find a slow query in a Prisma codebase?',
   'a': 'Subscribe to the query event, log anything over a threshold with its duration and parameters, and aggregate by query shape so a repeated query shows up as one line with a count. Then EXPLAIN the real SQL for the worst shape, which the log gives you. The client also logs slow query warnings, which are a useful first signal but not a metric you can alert on.'},
  {'q': 'What would make you choose a query builder over Prisma?',
   'a': 'When the team wants the SQL visible in the code by default, or when the workload is dominated by queries the client cannot express so most of the data layer would be raw anyway. Prisma is strongest when the schema is the centre of the work and the queries are ordinary; a builder is stronger when the queries are the work.'},
  {'q': 'How do you test a data layer built on Prisma?',
   'a': 'Against a real Postgres, with migrations applied, in a container per test run, and each test in a transaction that rolls back or a schema that is reset. Mocking the client tests the mock. The bugs worth catching are in constraints, cascade behaviour and transaction boundaries, and none of those exist in a mock.'},
 ],
 'practice': [
  {'task': 'Model users, posts and comments with the indexes that make a feed page one round of queries, and prove the count.',
   'good': 'A Post model with an author relation and an index on (authorId, publishedAt), a Comment model with an index on (postId, createdAt), and a feed query that selects the author name and the last three comments with a take. The proof is the query log showing a small constant number of queries regardless of page size, and an EXPLAIN showing the index used for the ordering.'},
  {'task': 'A deploy fails with "migration failed, database is not in sync". What do you do?',
   'good': 'Read the failed migration and the migration table to see what actually applied, then decide between resolve --rolled-back and a manual fix, and never edit an applied migration file. If the schema drifted from the history, baseline it deliberately with migrate resolve --applied and document why. The rule is that the database and the migrations folder must agree before anything else runs.'},
  {'task': 'Design the order flow so a retried request cannot create two orders.',
   'good': 'An idempotency key with a unique index, an interactive transaction that creates the order and the audit row together, and a conditional stock decrement that returns zero rows when there is not enough. A retry with the same key returns the existing order instead of creating another, and the test runs the same request twice and asserts one row.'},
 ],
 'next': [
  ['PostgreSQL', '/#/skill/postgresql'],
  ['Drizzle ORM', '/#/skill/drizzle-orm'],
  ['Node.js', '/#/skill/nodejs'],
  ['Query optimization', '/#/skill/query-optimization'],
 ],
}

COMPANY = [
 {'title': 'The list page that ran fifty queries',
  'context': 'A marketplace admin listed orders with the customer email and the item count. The first version queried the orders, then looped for the customer and again for the items, and it was fine on a staging database with a dozen orders. In production the page took six seconds, the database CPU sat at ninety percent during business hours, and the team spent two days blaming the hosting provider.',
  'flow': [
   {'step': 'The list query fetched orders, and a loop fetched the rest.',
    'code': """const orders = await prisma.order.findMany({ take: 50 });
for (const o of orders) {
  o.user = await prisma.user.findUnique({ where: { id: o.userId } });
  o.items = await prisma.item.findMany({ where: { orderId: o.id } });
}"""},
   {'step': 'Nothing logged queries, so the page looked like one request from the outside.',
    'code': """// no query event, no count, no threshold"""},
   {'step': 'The fix was one query with the relations selected, plus the indexes they needed.',
    'code': """prisma.order.findMany({ take: 50, select: { id: true, totalCents: true,
  user: { select: { email: true } }, items: { select: { sku: true } } } })"""},
   {'step': 'The team added a query counter to the request log and a test that asserts the count.',
    'code': """expect(queryCount()).toBeLessThan(5);"""}],
  'failures': [
   {'what': 'The relations were loaded in a loop rather than in the query.',
    'why': 'The client has no lazy loading, so every extra query is one somebody wrote; the shape looks natural in JavaScript and is the most expensive thing in the request.',
    'fix': 'Select the relations inside the list query, and keep the page to a small constant number of queries regardless of row count.'},
   {'what': 'The page was only ever tested on a small database.',
    'why': 'An N+1 is invisible at ten rows, because ten queries are fast enough to look normal, and it becomes an outage at fifty rows under concurrency.',
    'fix': 'Test against realistic row counts, and assert the query count rather than the wall clock, which varies with the machine.'},
   {'what': 'There was no query logging in production.',
    'why': 'Without a log you cannot tell a slow query from many fast ones, so the first hypothesis was the host, which was the only thing visible.',
    'fix': 'Subscribe to the query event, log slow queries with their shape, and aggregate by shape so a repeated query appears as one line with a count.'}],
  'question': 'How many database queries does your busiest list endpoint run, and would you know if it doubled?'},
 {'title': 'The migration that dropped a column on a Friday',
  'context': 'A team renamed a field on the user model and accepted the generated migration. It dropped the old column and added the new one, which is what a diff can infer. The deploy ran, the old container kept serving for two minutes during the rolling update, and every request that read the old column failed. The data in that column was gone, and the backup was from the night before.',
  'flow': [
   {'step': 'The migration was generated and applied without being read.',
    'code': """ALTER TABLE "User" DROP COLUMN "name"; ALTER TABLE "User" ADD COLUMN "fullName" text;"""},
   {'step': 'The old code was still running during the rolling deploy and read the dropped column.',
    'code': """select id, name from "User"   -- column does not exist"""},
   {'step': 'The correct shape is two deploys: add and backfill, then switch reads, then drop.',
    'code': """-- deploy 1: ADD COLUMN "fullName"; UPDATE "User" SET "fullName" = "name";
-- deploy 2 (after all readers moved): DROP COLUMN "name\""""},
   {'step': 'The team added a review rule: no migration merges without its SQL in the diff and a named reviewer.',
    'code': """npx prisma migrate dev --create-only --name rename_full_name"""}],
  'failures': [
   {'what': 'The generated migration was committed unread.',
    'why': 'A schema diff can only see a column disappearing and another appearing, so a rename is written as a drop and an add, and the data goes with it.',
    'fix': 'Always generate with --create-only, read the SQL, and edit renames and backfills by hand before applying.'},
   {'what': 'A destructive change was deployed in one step.',
    'why': 'During a rolling deploy two versions of the code run at once, so a column cannot be removed until no running version reads it.',
    'fix': 'Split destructive changes: add and backfill, move readers, then remove in a later deploy once the old version is gone.'},
   {'what': 'The backup was treated as the safety net.',
    'why': 'Restoring a nightly backup loses a day of writes and needs a maintenance window, so it turns a schema mistake into an incident with data loss.',
    'fix': 'Prefer reversible steps in the deploy itself: a rename instead of a drop, a backfill before a constraint, and a migration history that can be read.'}],
  'question': 'If your next migration is wrong, what does recovering cost: a rollback, a second deploy, or a restore?'},
]

PROJECTS = [
 {'title': 'A schema, a feed query and a query count',
  'brief': 'Model users, posts and comments, build a feed page that loads twenty posts with author names and comment counts, and assert the number of queries in a test.',
  'time': 'An evening',
  'stack': 'Prisma, Postgres in Docker, a test runner',
  'steps': [
   {'text': 'Write the models with the relations and the indexes the feed needs.',
    'code': """@@index([authorId, publishedAt])   // on Post
@@index([postId, createdAt])      // on Comment"""},
   {'text': 'Generate the migration with --create-only and read it.',
    'code': """npx prisma migrate dev --create-only --name init && cat prisma/migrations/*/migration.sql"""},
   {'text': 'Write the feed as one query with the relations selected.',
    'code': """prisma.post.findMany({ take: 20, select: { title: true, author: { select: { name: true } }, _count: { select: { comments: true } } } })"""},
   {'text': 'Assert the query count in a test and print the SQL for the worst one.',
    'code': """expect(queries).toBeLessThan(4);   // and log each query shape"""}],
  'done': ['A feed page with a query count that does not grow with page size.', 'An index in the schema that the plan uses.', 'A migration a reviewer read.', 'The SQL for the feed query printed once, so the team has seen it.'],
  'learn': 'The client hides the SQL, so the query count and one printed statement are how you keep sight of what runs.'},
 {'title': 'A zero-downtime rename',
  'brief': 'Rename a column across two deploys with no downtime: add and backfill, move every reader, then drop the old column, and prove both versions of the app work during the transition.',
  'time': 'A weekend',
  'stack': 'Prisma, Postgres, two running app versions',
  'steps': [
   {'text': 'Deploy one: add the new column and backfill it in the migration.',
    'code': """ALTER TABLE "User" ADD COLUMN "fullName" text;
UPDATE "User" SET "fullName" = "name" WHERE "fullName" IS NULL;"""},
   {'text': 'Write both columns and read the new one in the app.',
    'code': """data: { name, fullName: name }"""},
   {'text': 'Run the old and new containers side by side and exercise both.',
    'code': """curl old:3000/users; curl new:3001/users   # both 200"""},
   {'text': 'Deploy two: drop the old column once no version reads it.',
    'code': """ALTER TABLE "User" DROP COLUMN "name";"""}],
  'done': ['Two deploys that each leave the app working.', 'A backfill that leaves no nulls.', 'Evidence both versions served traffic during the change.', 'A migration history where each step can be read on its own.'],
  'learn': 'A destructive schema change is a sequence, and the database has to satisfy two versions of the code at once.'},
 {'title': 'A report the client cannot express',
  'brief': 'Build a revenue report with a running total and a per-day grouping using $queryRaw, type the result, add the index the range filter needs, and check the plan.',
  'time': 'An evening',
  'stack': 'Prisma, Postgres, EXPLAIN ANALYZE',
  'steps': [
   {'text': 'Write the SQL with the window function and run it with the tagged template.',
    'code': """prisma.$queryRaw`select date_trunc('day', "placedAt") as day, sum("totalCents") as revenue from "Order" where "placedAt" >= ${since} group by 1 order by 1`"""},
   {'text': 'Type the result and convert numeric types at the boundary.',
    'code': """prisma.$queryRaw<{ day: Date; revenue: bigint }[]>`SELECT date_trunc('day', placed_at) AS day, sum(total_cents) AS revenue FROM orders GROUP BY 1`"""},
   {'text': 'Add the index and check the plan.',
    'code': """@@index([placedAt])   // then EXPLAIN ANALYZE"""},
   {'text': 'Keep the query in one module with a test against seeded data.',
    'code': """expect(rows).toHaveLength(90);"""}],
  'done': ['A report computed in the database, not in Node.', 'A typed result with the bigint conversion in one place.', 'An EXPLAIN showing an index scan.', 'A test with seeded data that pins the numbers.'],
  'learn': 'Raw SQL is a normal tool, and typing it at the boundary is what keeps it from becoming an untyped corner of the codebase.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "practical", "system design", "system design",
                   "practical", "practical", "practical", "practical", "fundamentals"]

DIAGRAMS = {"concept": {
  'The schema file: models, fields and relations': {
    'svg': chain([
      {'t': 'Edit the schema', 's': 'models, fields, relations', 'f': 'fails here: a relation declared on one side only, so the client cannot include it'},
      {'t': 'Generate a migration', 's': 'SQL from the schema diff', 'f': 'fails here: a rename is inferred as drop plus add'},
      {'t': 'Read and edit the SQL', 's': 'renames, backfills, safe order', 'f': 'fails here: committing the file unread, which is how data disappears'},
      {'t': 'Apply it', 's': 'dev now, deploy in CI', 'f': 'fails here: a destructive change while the old version still runs'},
      {'t': 'Generate the client', 's': 'types that follow the schema', 'f': 'fails here: a build without generate, compiling against stale types'},
    ]),
    'caption': 'From a schema edit to a deployed change, and the five places it goes wrong.',
    'steps': steps(
      ('Edit the schema', 'declares models, fields and both sides of a relation', 'a schema and its relations', 'a one-sided relation leaves the client unable to include it: the tell is a type error on a relation you are sure exists'),
      ('Generate a migration', 'diffs the schema against the database history', 'a SQL file in the migrations folder', 'a rename looks like a drop and an add: read the file, or the column goes with its data'),
      ('Read and edit the SQL', 'is where a rename and a backfill are written by hand', 'a migration you can defend', 'committing the generated file unread is the classic data loss: the SQL belongs in the pull request diff'),
      ('Apply it', 'runs in development now and in the deploy later', 'a changed database', 'a destructive change during a rolling deploy breaks the old container: split it into add, switch, remove'),
      ('Generate the client', 'produces types from the schema', 'a client that matches the database', 'a build that skips generate compiles against stale types and fails on the first request: generate before type check in CI')),
  },
  'Relations and the N+1 trap': {
    'svg': chain([
      {'t': 'A list query runs', 's': 'findMany with a take', 'f': 'fails here: the take is large, so the loop after it is large too'},
      {'t': 'A relation is needed', 's': 'author name, comment count', 'f': 'fails here: it is fetched in a loop instead of in the query'},
      {'t': 'One query per row', 's': 'fifty rows, fifty queries', 'f': 'fails here: fast on ten rows, an outage on fifty under load'},
      {'t': 'The fix is a select', 's': 'relations inside the same query', 'f': 'fails here: the include is added but a second loop stays'},
      {'t': 'The count is asserted', 's': 'a test on queries per request', 'f': 'fails here: nobody measures, so the next regression ships silently'},
    ]),
    'caption': 'How a list page becomes fifty queries, and where the fix has to land.',
    'steps': steps(
      ('A list query runs', 'fetches the parent rows with a limit', 'rows to render', 'a large take makes the loop that follows expensive: page size and query count are connected'),
      ('A relation is needed', 'asks for an author or a count per row', 'a shape the component needs', 'fetching it in a loop is the N+1: the code reads naturally and the cost is invisible without a log'),
      ('One query per row', 'multiplies round trips by page size', 'fifty small queries', 'fine on a seeded database and an outage in production: the tell is latency that scales with rows, not with data size'),
      ('The fix is a select', 'asks for the relations inside the list query', 'a constant number of queries', 'an include added while a second loop remains fixes half the problem: re-measure the count after the change'),
      ('The count is asserted', 'turns the fix into a regression test', 'a failing test when it comes back', 'nobody measures, so the next feature reintroduces it: a query count assertion is cheap and catches it in CI')),
  },
}}

VIDEOS = {
 'The schema file: models, fields and relations': {
  'id': '-_nz4q_Cyr4',
  'title': 'Prisma ORM in One Video: Setup, Migrations, CRUD & Best Practices', 'channel': 'Thapa Technical', 'length': '41:25', 'views': '84K',
  'why': 'Starts from the schema file and shows how models, fields and relations turn into a migration and a client, which is the order this page argues for.'},
 'The client: generated types and queries': {
  'id': 'rLRIB6AF2Dg',
  'title': 'Prisma in 100 Seconds', 'channel': 'Fireship', 'length': '2:34', 'views': '754K',
  'why': 'Two minutes to see the schema, the generated client and a typed query, which is the whole shape of the tool before any detail.'},
 'Relations and the N+1 trap': {
  'id': 'XjYD8SQnfUw',
  'title': 'The N+1 Query Problem Explained (Your ORM Is Lying to You)', 'channel': 'prahack', 'length': '8:51', 'views': '1.7K',
  'why': 'Explains the N+1 pattern and shows it happening, which is what makes it recognisable in your own code. Small channel, and it is not Prisma-specific, which is fine because the pattern is not either.'},
 'Migrations: dev, deploy and the history': {
  'id': 'ZaCFsFES5yQ',
  'title': 'Prisma Migrations: A Step-by-Step Guide', 'channel': 'Prisma', 'length': '12:13', 'views': '18K',
  'why': 'From the Prisma team: the dev and deploy commands, what lands in the migrations folder, and why the SQL files are the history. Watch it before your first production migration.'},
 'Transactions: batch, interactive and isolation': {
  'id': 'RebA5J-rlwg',
  'title': 'Learn Prisma In 60 Minutes', 'channel': 'Web Dev Simplified', 'length': '59:25', 'views': '563K',
  'why': 'A full hour that covers the client API including transactions, which is where the two shapes and their timeouts come up. Long, and the pacing suits a first pass over the library.'},
 'Raw SQL and the escape hatch': {
  'id': 'gimSKEsWYb4',
  'title': 'Prisma ORM Full Course 2025 | Become a Prisma Pro in 2.5 Hours', 'channel': 'PedroTech', 'length': '2:36:02', 'views': '120K',
  'why': 'A long course, so jump to the raw query and advanced sections: it covers where the client stops and SQL starts, which is the honest boundary this concept is about.'},
 'Connection pooling, serverless and the query engine': {
  'id': 'PX881bVAPxM',
  'title': 'Prisma essentials: from development to production (Prisma Migrate workflow)', 'channel': 'Neon Postgres', 'length': '8:48', 'views': '9.9K',
  'why': 'Covers the deployment side: the connection string, pooling through a hosted Postgres, and what changes between a laptop and a serverless runtime. No dedicated Prisma pooling video was found, and this is the closest that is honest.'},
 'Production: query logs, slow queries and the generated client': {
  'id': '_QmT0GmQJ8o',
  'title': 'N+1 Query Problem Explained - Fix Slow ORM Performance', 'channel': 'EasyDev', 'length': '8:05', 'views': '705',
  'why': 'A 705 view video that shows how a performance problem hides inside an ORM call and how measuring the queries exposes it, which is the practice this concept asks for.'},
}
C = []

C.append({
 "name": "The schema file: models, fields and relations",
 "lang": "prisma",
 "body": "The schema file is the single source of truth, and it holds three things that are easy to confuse: the data model, the mapping to the database, and the generation input for the client. A model becomes a table, a field becomes a column, and an attribute such as @map or @@map lets the TypeScript name differ from the database name, which is how you keep camelCase in code and snake_case in Postgres without a rename. Relations are declared on both sides, and the side that holds the foreign key carries the fields and the references, while the other side carries the list. Getting that backwards is the most common schema error, and Prisma's error message names the missing opposite field. Types are mapped deliberately: String to text, Int to integer, Decimal for money rather than Float, DateTime with @db.Timestamptz for a timestamp with a zone, and enums for a closed set of values. Then the parts that decide behaviour: @id with @default, @unique for the lookup keys, @@index for the queries you actually run, and @updatedAt for the column that should move on every write. The mistake people make is modelling relations as JSON columns to avoid the relation syntax, which gives up the joins, the referential integrity and the generated types in one decision.",
 "code": """// schema.prisma: the model, the mapping and the generation input in one file
generator client {
  provider = "prisma-client-js"
}

datasource db {
  provider = "postgresql"
  url      = env("DATABASE_URL")
}

enum OrderStatus {
  PLACED
  PAID
  SHIPPED
  CANCELLED
}

model Customer {
  id        String   @id @default(uuid())
  email     String   @unique
  name      String?
  createdAt DateTime @default(now()) @map("created_at")

  orders Order[]

  @@map("customers")
}

model Order {
  id          String      @id @default(uuid())
  status      OrderStatus @default(PLACED)
  totalCents  Int         @map("total_cents")
  placedAt    DateTime    @default(now()) @db.Timestamptz(3)
  updatedAt   DateTime    @updatedAt @map("updated_at")

  customerId String   @map("customer_id")
  customer   Customer @relation(fields: [customerId], references: [id], onDelete: Restrict)

  lines OrderLine[]

  @@index([customerId, placedAt])
  @@index([status])
  @@map("orders")
}

model OrderLine {
  id         String @id @default(uuid())
  sku        String
  quantity   Int
  unitCents  Int    @map("unit_cents")

  orderId String @map("order_id")
  order   Order  @relation(fields: [orderId], references: [id], onDelete: Cascade)

  @@unique([orderId, sku])
  @@map("order_lines")
}""",
})

C.append({
 "name": "The client: generated types and queries",
 "lang": "typescript",
 "body": "The client is generated from the schema, and that generation is the whole value: the types are not annotations you maintain, they are the shape of the database, so a query that selects a field that does not exist fails to compile rather than at runtime. That means generate is part of the build, and a stale client is a class of bug where the code compiles against last week's schema. The query API is small and consistent: findUnique for a unique key, findFirst for anything else, findMany with where, select, include, orderBy, take and skip, plus create, createMany, update, updateMany, upsert and delete. The difference between select and include matters for what crosses the wire and for the generated types: select names the fields you want, include adds a relation on top of all the scalar fields, and using select everywhere is how you avoid leaking a password hash into an API response. Prisma returns plain objects, so mapping to a DTO is a deliberate step, not something the ORM does for you. The mistake people make is writing a repository layer that returns the Prisma type straight to the controller, which couples the API contract to the database schema and makes every migration a breaking change for clients.",
 "code": """import { PrismaClient, Prisma } from "@prisma/client";

const prisma = new PrismaClient();

type OrderSummary = {
  id: string;
  status: string;
  totalCents: number;
  customerEmail: string;
};

export async function listRecentOrders(customerId: string, limit = 20): Promise<OrderSummary[]> {
  const rows = await prisma.order.findMany({
    where: { customerId, status: { in: ["PLACED", "PAID"] } },
    orderBy: [{ placedAt: "desc" }, { id: "desc" }],
    take: Math.min(limit, 100),
    select: {
      id: true,
      status: true,
      totalCents: true,
      customer: { select: { email: true } },     // only the field the response needs
    },
  });

  return rows.map((row) => ({
    id: row.id,
    status: row.status,
    totalCents: row.totalCents,
    customerEmail: row.customer.email,
  }));
}

export async function createOrder(customerId: string, lines: { sku: string; quantity: number; unitCents: number }[]) {
  const totalCents = lines.reduce((sum, l) => sum + l.quantity * l.unitCents, 0);
  return prisma.order.create({
    data: {
      customerId,
      totalCents,
      lines: { create: lines.map((l) => ({ sku: l.sku, quantity: l.quantity, unitCents: l.unitCents })) },
    },
    include: { lines: true },
  });
}

export async function markPaid(orderId: string): Promise<number> {
  const result = await prisma.order.updateMany({
    where: { id: orderId, status: "PLACED" },
    data: { status: "PAID" },
  });
  return result.count;      // 0 means it was already paid or never existed
}

// a unique constraint violation is a known error, not an exception to swallow
export async function safeCreate(email: string) {
  try {
    return await prisma.customer.create({ data: { email } });
  } catch (error) {
    if (error instanceof Prisma.PrismaClientKnownRequestError && error.code === "P2002") {
      return prisma.customer.findUniqueOrThrow({ where: { email } });
    }
    throw error;
  }
}""",
})

C.append({
 "name": "Relations and the N+1 trap",
 "lang": "typescript",
 "body": "Prisma makes relations look free, and they are not: include does not join by default, it runs a second query for the relation and stitches the results in memory, which is fine for one level and a problem in a loop. The N+1 appears when you call findMany on parents and then, inside a map, call findMany on the children of each parent, which is one query per row. The fixes are the same as anywhere else: fetch the children in one query with an in filter and index them by parent id, or use a single query with include when the relation is small, or use the relation load strategy that makes Prisma issue a join instead of a second query, which exists in recent versions and is worth checking against your version and database. Nested writes are the other half: a create with nested create for the lines is one transaction, which is what you want for an order, and a create followed by a loop of line creates is the same N+1 on the write side. Then the shape of the result: include returns a nested object, select lets you pick a subset, and neither is free, so the query you write is the query you pay for. The mistake people make is adding include to every query because the types make it easy, so a list endpoint pulls ten thousand related rows that the response never uses.",
 "code": """import { PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();

// the trap: one query for orders, then one per order for its lines
export async function linesPerOrderSlow(customerId: string) {
  const orders = await prisma.order.findMany({ where: { customerId }, select: { id: true } });
  const out: Record<string, number> = {};
  for (const order of orders) {
    const lines = await prisma.orderLine.findMany({ where: { orderId: order.id } });
    out[order.id] = lines.length;                    // 1 + N queries
  }
  return out;
}

// the fix: one query for the children, indexed by parent
export async function linesPerOrderFast(customerId: string) {
  const orders = await prisma.order.findMany({ where: { customerId }, select: { id: true } });
  const ids = orders.map((o) => o.id);
  const grouped = await prisma.orderLine.groupBy({
    by: ["orderId"],
    where: { orderId: { in: ids } },
    _count: { _all: true },
  });
  const counts = new Map(grouped.map((g) => [g.orderId, g._count._all]));
  return Object.fromEntries(ids.map((id) => [id, counts.get(id) ?? 0]));   // 2 queries
}

// include is a second query per relation, which is fine once and wrong in a loop
export async function ordersWithCustomer(customerId: string) {
  return prisma.order.findMany({
    where: { customerId },
    include: { customer: { select: { email: true } }, lines: { select: { sku: true, quantity: true } } },
    take: 50,
  });
}

// nested writes are one transaction: an order and its lines land together or not at all
export async function createWithLines(customerId: string) {
  return prisma.order.create({
    data: {
      customerId,
      totalCents: 4200,
      lines: {
        create: [
          { sku: "sku-1", quantity: 2, unitCents: 1500 },
          { sku: "sku-2", quantity: 1, unitCents: 1200 },
        ],
      },
    },
    include: { lines: true },
  });
}""",
})

C.append({
 "name": "Migrations: dev, deploy and the history",
 "lang": "bash",
 "body": "Prisma has two migration tools and using the wrong one in the wrong place is how schemas drift. In development, migrate dev compares the schema to the database, writes a SQL migration file, applies it and regenerates the client; it is interactive and it may reset the database, so it never runs in production. In deployment, migrate deploy applies the migrations that are already in the folder, in order, with no prompts and no generation of new ones, and that is the only command a pipeline should run. The migrations folder is the history and it belongs in version control: every migration is a SQL file with a timestamp, plus a lock file recording what has been applied. db push skips migrations entirely and forces the schema onto the database, which is fine for a prototype and dangerous for anything with data. When a migration fails halfway, resolve tells Prisma that a migration was applied or rolled back manually, so the history matches reality again. Then the rules that keep it safe: review the generated SQL, because a rename looks like a drop and a create and loses the column's data; make changes additive when the deploy is rolling, since old and new code run together; and run migrate deploy as a separate step before the new application version starts. The mistake people make is running migrate dev against a shared staging database, where a reset deletes everyone's data.",
 "code": """# development: generate a migration from the schema change and apply it
npx prisma migrate dev --name add_order_channel

# review what it is going to do before it does it
npx prisma migrate diff \\
  --from-migrations prisma/migrations \\
  --to-schema-datamodel prisma/schema.prisma \\
  --shadow-database-url "$SHADOW_DATABASE_URL" \\
  --script

# deployment: apply the existing migrations only, no prompts, no generation
npx prisma migrate deploy

# the history is in the repo, one folder per migration with its SQL
# prisma/migrations/20260228093000_add_order_channel/migration.sql
# prisma/migrations/migration_lock.toml

# a failed migration that you finished by hand: tell Prisma so the history matches
npx prisma migrate resolve --applied 20260228093000_add_order_channel
npx prisma migrate resolve --rolled-back 20260301101500_drop_legacy_channel

# the status, which is what you check when a deploy is stuck
npx prisma migrate status

# a rename is a drop plus an add: make it explicit instead
# ALTER TABLE orders RENAME COLUMN legacy_channel TO channel;
npx prisma migrate dev --create-only --name rename_channel
# then edit the generated SQL, and apply it
npx prisma migrate dev""",
})

C.append({
 "name": "Transactions: batch, interactive and isolation",
 "lang": "typescript",
 "body": "There are two transaction shapes and the choice is about whether the statements depend on each other. A batch transaction takes an array of promises and runs them in one transaction, which is enough when you already know every statement up front, and it is the cheaper of the two because the client does not hold a connection between steps. An interactive transaction gives you a callback with a transaction client, which is what you need when a later statement depends on a result from an earlier one, and it holds a connection for the whole callback, so the callback has to be fast and must not make an HTTP call. Both accept an isolation level and a timeout, and the default matters: read committed lets a concurrent write change what you read, which is exactly the oversell case, so a stock reservation wants serializable or an explicit row lock rather than the default. Nested interactive transactions are not supported, and an interactive transaction inside a batch is a deadlock waiting for a connection. Long transactions also block the pool: ten concurrent requests that each hold a connection for two seconds will exhaust a small pool and make everything else wait. The mistake people make is putting a call to a payment provider inside an interactive transaction, so a slow third party holds a database connection and a lock for the length of its latency.",
 "code": """import { PrismaClient, Prisma } from "@prisma/client";

const prisma = new PrismaClient();

// batch: every statement is known up front, one round trip
export async function placeOrderBatch(customerId: string, totalCents: number) {
  const [order, audit] = await prisma.$transaction([
    prisma.order.create({ data: { customerId, totalCents } }),
    prisma.auditLog.create({ data: { action: "order.placed", actor: customerId } }),
  ]);
  return { order, audit };
}

// interactive: a later statement depends on an earlier result
export async function reserveStock(orderId: string, sku: string, quantity: number) {
  return prisma.$transaction(
    async (tx) => {
      const updated = await tx.$executeRaw`
        UPDATE stock SET available = available - ${quantity}, version = version + 1
        WHERE sku = ${sku} AND available >= ${quantity}
      `;
      if (updated === 0) {
        throw new Error("insufficient stock");
      }
      return tx.reservation.create({ data: { orderId, sku, quantity } });
    },
    { isolationLevel: Prisma.TransactionIsolationLevel.Serializable, timeout: 5000 },
  );
}

// serializable conflicts surface as P2034 and are meant to be retried
export async function withRetry<T>(fn: () => Promise<T>, attempts = 3): Promise<T> {
  for (let i = 1; i <= attempts; i += 1) {
    try {
      return await fn();
    } catch (error) {
      const conflict = error instanceof Prisma.PrismaClientKnownRequestError && error.code === "P2034";
      if (!conflict || i === attempts) {
        throw error;
      }
      await new Promise((resolve) => setTimeout(resolve, 50 * i));
    }
  }
  throw new Error("unreachable");
}""",
})

C.append({
 "name": "Raw SQL and the escape hatch",
 "lang": "typescript",
 "body": "Prisma's query API does not cover everything, and the escape hatch is deliberate: queryRaw for a select, executeRaw for a write, and both are tagged templates where the interpolated values become bound parameters, which is what keeps them safe. The unsafe variants take a string and an array, and they exist for the case where the query itself is built dynamically, which is also the case where an injection lives, so they belong behind a very small allowlist and never behind a user supplied string. The type of a raw result is unknown, so it is on you to declare it, and a raw query that returns a different shape than the type says is a runtime bug the compiler will not catch. Raw is the right tool for a window function, a recursive query, a bulk upsert with ON CONFLICT, a database specific index hint or a performance critical statement the generated SQL handles badly. It is the wrong tool for the ordinary queries, because you lose the generated types, the relation loading and the schema awareness in one step. Inside an interactive transaction the raw calls run on the transaction client, which is how you mix them with the model API in one unit of work. The mistake people make is reaching for queryRawUnsafe to build a dynamic filter, which is exactly the shape of a SQL injection, when the same filter can be built with Prisma.sql fragments that stay parameterised.",
 "code": """import { PrismaClient, Prisma } from "@prisma/client";

const prisma = new PrismaClient();

type DailyRevenue = { day: Date; orders: bigint; net_cents: bigint };

// tagged template: every interpolated value is a bound parameter
export async function dailyRevenue(since: Date): Promise<DailyRevenue[]> {
  return prisma.$queryRaw<DailyRevenue[]>`
    SELECT date_trunc('day', placed_at) AS day,
           count(*)                    AS orders,
           sum(total_cents)            AS net_cents
    FROM orders
    WHERE placed_at >= ${since} AND status <> 'CANCELLED'
    GROUP BY 1
    ORDER BY 1
  `;
}

// a dynamic filter that stays parameterised: Prisma.sql fragments, not string building
export async function searchOrders(status: string | null, minCents: number | null) {
  const filters: Prisma.Sql[] = [Prisma.sql`1 = 1`];
  if (status) {
    filters.push(Prisma.sql`status = ${status}`);
  }
  if (minCents !== null) {
    filters.push(Prisma.sql`total_cents >= ${minCents}`);
  }
  const where = Prisma.join(filters, " AND ");
  return prisma.$queryRaw<{ id: string }[]>`SELECT id FROM orders WHERE ${where} LIMIT 100`;
}

// a write that returns the affected count, inside a transaction
export async function expireReservations() {
  return prisma.$transaction(async (tx) => {
    const expired = await tx.$executeRaw`
      UPDATE stock s
      SET available = available + r.quantity
      FROM reservations r
      WHERE r.sku = s.sku AND r.expires_at < now() AND r.confirmed_at IS NULL
    `;
    await tx.reservation.deleteMany({ where: { expiresAt: { lt: new Date() }, confirmedAt: null } });
    return expired;
  });
}""",
})

C.append({
 "name": "Connection pooling, serverless and the query engine",
 "lang": "typescript",
 "body": "Prisma talks to the database through a query engine, and the connection count is the number that decides whether the app works under load. The pool size comes from the connection limit in the URL, defaulting to a small number per process, which is fine on a server with one process and wrong on serverless, where every concurrent function instance creates its own client and its own pool. A hundred concurrent lambdas with a default pool each will exhaust the database's connection limit, and the failure looks like random timeouts rather than a connection error. The fixes are a pooler in front of the database, a transaction mode pooler with the matching parameter so Prisma does not use prepared statements in a way the pooler cannot follow, and a separate direct URL for migrations, which need a real connection. On serverless, an external pooler or a data proxy is the usual answer, and the client should be created once per process outside the handler so a warm instance reuses it. Then the version detail: newer majors move the engine to a different transport and offer a Rust free client, which changes startup time and memory rather than the API. The mistake people make is creating a new PrismaClient inside every request handler, which opens a pool per request and is the most common cause of connection exhaustion in a Prisma application.",
 "code": """import { PrismaClient } from "@prisma/client";

// one client per process, reused across invocations of a warm serverless function
const globalForPrisma = globalThis as unknown as { prisma?: PrismaClient };

export const prisma =
  globalForPrisma.prisma ??
  new PrismaClient({
    log: [{ emit: "event", level: "warn" }, { emit: "event", level: "error" }],
  });

if (process.env.NODE_ENV !== "production") {
  globalForPrisma.prisma = prisma;      // survive hot reload in development
}

// .env for a server with one process
// DATABASE_URL="postgresql://app:pw@db.internal:5432/shop?connection_limit=10&pool_timeout=10"

// .env for serverless behind a transaction mode pooler: the direct URL is for migrations
// DATABASE_URL="postgresql://app:pw@pooler.internal:6432/shop?pgbouncer=true&connection_limit=1"
// DIRECT_URL="postgresql://app:pw@db.internal:5432/shop"

export async function handler() {
  // the pool is per process, so the number of connections is the number of warm instances
  const [customers, orders] = await Promise.all([
    prisma.customer.count(),
    prisma.order.count(),
  ]);
  return { customers, orders };
}

process.on("beforeExit", async () => {
  await prisma.$disconnect();
});""",
})

C.append({
 "name": "Production: query logs, slow queries and the generated SQL",
 "lang": "bash",
 "body": "In production the client is a black box until you turn on the right logging, and the three things worth having are the query event, the error event and the SQL that a query actually produced. The query event gives you the statement, the parameters, the duration and a timestamp, which is enough to find the slow query and the query count per request; the error event gives you the Prisma error code, which is how you distinguish a unique violation from a connection failure without parsing a message. The generated SQL is available by running a query with the query log on in a development environment, or by asking Postgres for it with pg_stat_statements, which is the better source because it aggregates by normalised statement. Then the settings that change behaviour under load: the log level per environment, because debug logging is expensive, and a query timeout, because a query that runs for a minute holds a connection and a lock. Slow query detection belongs in the database rather than in the client, since the database sees every query including the ones that never reach Prisma. The mistake people make is enabling full query logging in production permanently, which costs CPU on every statement and buries the one slow query in a log of ten million fast ones.",
 "code": """# what Prisma sends, in development, with parameters and timing
DEBUG="prisma:query" node dist/main.js

# the same information from the database, aggregated, which is what you alert on
psql "$DATABASE_URL" -c "
SELECT calls,
       round(total_exec_time::numeric, 1) AS total_ms,
       round(mean_exec_time::numeric, 2)  AS mean_ms,
       rows,
       left(query, 80) AS query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;"

# queries that are slow for a single call rather than in aggregate
psql "$DATABASE_URL" -c "
SELECT pid, now() - query_start AS running, left(query, 60) AS query
FROM pg_stat_activity
WHERE state = 'active' AND now() - query_start > interval '2 seconds';"

# the error codes worth alerting on, rather than parsing messages
# P2002 unique constraint   P2003 foreign key   P2025 record not found
# P2034 transaction conflict, retry it
# P1001 cannot reach the database   P1008 timeout

# a statement timeout, so a bad query fails instead of holding a connection
psql "$DATABASE_URL" -c "ALTER ROLE app SET statement_timeout = '5s';"
psql "$DATABASE_URL" -c "ALTER ROLE app SET lock_timeout = '2s';"

# and the client side limit, so a slow query does not pin the pool
# DATABASE_URL="postgresql://app:pw@db.internal:5432/shop?pool_timeout=10&connection_limit=10\"""",
})

C.append({
 "name": "Seeding",
 "lang": "typescript",
 "body": "A seed script makes a fresh database usable: the reference data the application cannot start without, a few rows to develop against, and a deterministic set that tests can assert on. The mistake is treating it as a one time script, because a seed that only works on an empty database is useless the second time it runs. Write it with upserts keyed on something stable, so running it twice leaves the same state, and wrap the whole thing in a transaction so a failure halfway does not leave a half populated database. Keep the seed in the repository and register it so the tooling can call it, which makes it one command in a fresh checkout and one step in CI. Separate the two purposes: reference data that production also needs is a migration, and sample data for development is a seed, because a production deploy should not insert fake customers. Make the sample data deterministic, with fixed ids or fixed seeds for any randomness, so a test that depends on it does not fail intermittently. The mistake people make is seeding through the HTTP API, which makes the seed slow, dependent on the application running, and unable to set the fields the API does not expose.",
 "code": """import { PrismaClient, OrderStatus } from "@prisma/client";

const prisma = new PrismaClient();

async function main() {
  // reference data the app cannot start without: upsert, so running twice is safe
  const regions = ["west", "north", "south"];
  for (const name of regions) {
    await prisma.region.upsert({
      where: { name },
      update: {},
      create: { name },
    });
  }

  // development fixtures: deterministic, so tests can assert on them
  const customer = await prisma.customer.upsert({
    where: { email: "seed@example.com" },
    update: {},
    create: { email: "seed@example.com", name: "Seed Customer" },
  });

  const existing = await prisma.order.count({ where: { customerId: customer.id } });
  if (existing === 0) {
    await prisma.order.create({
      data: {
        customerId: customer.id,
        status: OrderStatus.PAID,
        totalCents: 4200,
        lines: {
          create: [
            { sku: "sku-1", quantity: 2, unitCents: 1500 },
            { sku: "sku-2", quantity: 1, unitCents: 1200 },
          ],
        },
      },
    });
  }

  console.log("seeded regions, one customer and one order");
}

main()
  .catch((error) => {
    console.error(error);
    process.exitCode = 1;
  })
  .finally(async () => {
    await prisma.$disconnect();
  });

// package.json: one command for a fresh checkout
// {
//   "prisma": { "seed": "tsx prisma/seed.ts" },
//   "scripts": { "db:seed": "prisma db seed" }
// }""",
})

C.append({
 "name": "Pagination: cursor, skip and take",
 "lang": "typescript",
 "body": "Prisma offers two pagination styles and they have the same trade off as raw SQL. Skip and take maps to OFFSET and LIMIT, so page one is cheap and page five thousand makes the database read and discard a quarter of a million rows, and the cost grows with the page number while the response stays the same size. Cursor pagination takes the unique value of the last row you saw, plus a stable sort that ends with that unique field, and asks for the next page after it, which is a seek rather than a scan. The detail that catches people is skip with a cursor: Prisma's cursor is inclusive, so the common pattern is cursor with skip one to exclude the row the cursor points at, and forgetting that repeats the last row on every page. The sort has to be unique and match the cursor, or rows with the same timestamp get skipped or duplicated. What cursor pagination gives up is random access to an arbitrary page, which is fine for a feed and wrong for a report with page numbers, so some endpoints legitimately keep skip and take. Then the count: a total count on every page is its own expensive query, so return it only when the UI needs it. The mistake people make is paginating by createdAt alone, which is not unique, so two orders placed in the same millisecond make a page that drops one of them.",
 "code": """import { PrismaClient } from "@prisma/client";

const prisma = new PrismaClient();

// offset pagination: simple, and it gets slower with every page
export async function pageByOffset(page: number, size = 20) {
  const [rows, total] = await prisma.$transaction([
    prisma.order.findMany({
      orderBy: [{ placedAt: "desc" }, { id: "desc" }],
      skip: page * size,
      take: size,
    }),
    prisma.order.count(),
  ]);
  return { rows, total, page, size };
}

// cursor pagination: seek past the last row, and skip one to exclude the cursor itself
export async function pageByCursor(cursorId?: string, size = 20) {
  const rows = await prisma.order.findMany({
    orderBy: [{ placedAt: "desc" }, { id: "desc" }],
    take: size + 1,                       // one extra tells you whether there is a next page
    ...(cursorId ? { cursor: { id: cursorId }, skip: 1 } : {}),
  });

  const hasMore = rows.length > size;
  const page = hasMore ? rows.slice(0, size) : rows;
  return {
    rows: page,
    nextCursor: hasMore ? page[page.length - 1].id : null,
  };
}

// a stable tiebreaker is not optional: two rows in the same millisecond need the id
export async function pageByPlacedAt(cursor?: { placedAt: Date; id: string }, size = 20) {
  const rows = await prisma.order.findMany({
    where: cursor
      ? {
          OR: [
            { placedAt: { lt: cursor.placedAt } },
            { placedAt: cursor.placedAt, id: { lt: cursor.id } },
          ],
        }
      : undefined,
    orderBy: [{ placedAt: "desc" }, { id: "desc" }],
    take: size,
  });
  const last = rows[rows.length - 1];
  return { rows, nextCursor: last ? { placedAt: last.placedAt, id: last.id } : null };
}""",
})

C.append({
 "name": "Multi-schema and multi-database",
 "lang": "prisma",
 "body": "Two different problems get called multi tenancy and Prisma solves them differently. Multi-schema means several Postgres schemas in one database, each model assigned to one with @@schema, which is the shape for a small number of tenants with hard separation inside one database; it needs the multiSchema feature enabled in the generator, and every model and enum has to say which schema it lives in. Multi-database means a client per database, either several datasource URLs with several generated clients, or one client whose datasourceUrl is overridden at construction, which is the shape for a database per tenant or a read replica. The trade offs are real: a schema per tenant multiplies migrations, since every migration has to be applied to every schema, and a database per tenant multiplies operations, since backups, migrations and monitoring now have N targets. The row level approach, one schema with a tenant_id and a policy, is the cheapest to operate and the easiest to leak from, which is why it needs the database to enforce the filter. Whichever you pick, the tenant must come from the authenticated session and never from a request parameter the client chooses. The mistake people make is starting with a database per tenant for a hundred small customers, then discovering that a migration is a hundred deploys and an analytics query is a hundred connections.",
 "code": """// multi-schema: several Postgres schemas in one database, model by model
generator client {
  provider        = "prisma-client-js"
  previewFeatures = ["multiSchema"]
}

datasource db {
  provider = "postgresql"
  url      = env("DATABASE_URL")
  schemas  = ["public", "tenant_a", "tenant_b"]
}

model Customer {
  id    String @id @default(uuid())
  email String @unique

  @@schema("public")
}

model Order {
  id         String @id @default(uuid())
  customerId String
  totalCents Int

  @@schema("tenant_a")
}

// multi-database: one client per database, or one client with an overridden url
// import { PrismaClient } from "@prisma/client";

// const tenantClients = new Map<string, PrismaClient>();

// export function clientFor(tenantId: string, url: string): PrismaClient {
//   const existing = tenantClients.get(tenantId);
//   if (existing) return existing;
//   const client = new PrismaClient({ datasources: { db: { url } } });
//   tenantClients.set(tenantId, client);
//   return client;
// }

// the tenant comes from the session, never from a request parameter
// const tenantId = session.tenantId;
// const db = clientFor(tenantId, tenantUrls[tenantId]);""",
})

C.append({
 "name": "Extensions and middleware",
 "lang": "typescript",
 "body": "Prisma's client extension mechanism is how you add behaviour without wrapping every call by hand: a query component intercepts model operations, a result component adds computed fields to what comes back, a model component adds new methods, and a client component adds a property to the client itself. The query component is the one people reach for first, and it is the right place for soft deletes, an audit trail, a tenant filter or a timing metric, because it runs for every matching operation rather than for the ones you remembered. It is also the dangerous one: a filter injected in an extension applies to the operations you registered it for and not to raw queries, so a raw statement bypasses the tenant filter silently. The older middleware API is deprecated in favour of extensions, and mixing the two in one codebase is how a rule ends up applied twice. Keep each extension small and named, compose them explicitly, and test the one that enforces security, because a bug there is a data leak rather than a wrong number. The mistake people make is putting a tenant filter in an extension and assuming it covers every query, when the raw escape hatch and any client created without the extension both skip it.",
 "code": """import { PrismaClient, Prisma } from "@prisma/client";

const base = new PrismaClient();

// a query component that enforces a soft delete filter on the models it names
export function withSoftDelete(client: PrismaClient) {
  return client.$extends({
    name: "soft-delete",
    query: {
      order: {
        async findMany({ args, query }) {
          args.where = { ...args.where, deletedAt: null };
          return query(args);
        },
        async findFirst({ args, query }) {
          args.where = { ...args.where, deletedAt: null };
          return query(args);
        },
      },
    },
  });
}

// a result component: a computed field, not a column
export function withOrderTotal(client: ReturnType<typeof withSoftDelete>) {
  return client.$extends({
    name: "order-total",
    result: {
      order: {
        lineTotal: {
          needs: { totalCents: true },
          compute(order) {
            return (order.totalCents / 100).toFixed(2);
          },
        },
      },
    },
  });
}

// a query component that times every operation it can see
export function withTiming(client: ReturnType<typeof withOrderTotal>) {
  return client.$extends({
    name: "timing",
    query: {
      $allModels: {
        async $allOperations({ model, operation, args, query }) {
          const started = Date.now();
          try {
            return await query(args);
          } finally {
            const ms = Date.now() - started;
            if (ms > 200) {
              console.warn("slow prisma query", model, operation, ms);
            }
          }
        },
      },
    },
  });
}

export const db = withTiming(withOrderTotal(withSoftDelete(base)));

async function demo() {
  const orders = await db.order.findMany({ take: 5 });
  console.log(orders.length);
  // a raw query bypasses every extension above: it has to enforce its own filters
  const raw = await db.$queryRaw<{ n: bigint }[]>`SELECT count(*) AS n FROM orders WHERE deleted_at IS NULL`;
  console.log(raw[0].n);
}
void demo;""",
})

C.append({
 "name": "Version upgrades",
 "lang": "bash",
 "body": "A Prisma upgrade is three things at once: a new client, a new schema parser and a new migration engine, so it is worth treating as a project rather than a dependency bump. The order that works is: read the upgrade guide for every major version you cross, pin the CLI and the client to the same version because a mismatch produces confusing generation errors, run the migration diff to see whether the new engine would change anything, regenerate the client, then run the test suite against a real database rather than a mock. The changes that break most often are in the generated types, which get stricter, in the defaults for relations and referential actions, and in the engine itself, since newer majors changed the engine transport and introduced a Rust free client option with a different startup profile. Do the upgrade on a branch with a restored copy of production data, because a migration generated by the new engine can differ from one generated by the old one even when the schema did not change. Keep the migration folder untouched during the upgrade, and treat any newly generated migration as something to review rather than commit. The mistake people make is upgrading the client without the CLI, or the other way round, and then debugging the resulting errors as if they were application bugs.",
 "code": """# one version for the cli, the client and the engine, and a branch to do it on
npm install prisma@6 @prisma/client@6
npx prisma -v            # the CLI, the client and the engine versions must agree

# what would the new engine do to the schema, before you touch the migrations
npx prisma migrate diff \\
  --from-migrations prisma/migrations \\
  --to-schema-datamodel prisma/schema.prisma \\
  --shadow-database-url "$SHADOW_DATABASE_URL" \\
  --script

# a copy of production, restored, is the only place a migration should be tried first
pg_restore --clean --no-owner -d shop_upgrade /backups/shop-latest.dump
DATABASE_URL="postgresql://app:pw@localhost:5432/shop_upgrade" npx prisma migrate deploy

# regenerate, typecheck, and run the suite against the real database
npx prisma generate
npx tsc --noEmit
DATABASE_URL="postgresql://app:pw@localhost:5432/shop_upgrade" npm test

# the schema as the database sees it, which is how you catch drift after an upgrade
npx prisma db pull --print

# and the lock file, so every environment gets the same versions
git diff --stat package-lock.json prisma/migrations""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "A new PrismaClient per request",
  "wrong": "The client is constructed inside the request handler or the route module, so every request opens its own pool and the database connection limit is reached under load.",
  "right": "One client per process, created at module scope, reused across requests, and disconnected on shutdown; on serverless, a pooler in front with a direct URL for migrations.",
  "why": "A Prisma client owns a connection pool. Creating one per request multiplies connections by concurrency, and the failure looks like random timeouts rather than a connection error.",
 },
 {
  "title": "Cursor pagination without skip one",
  "wrong": "The next page is fetched with cursor set to the last row's id and no skip, so the row the cursor points at appears again at the top of every page.",
  "right": "Cursor plus skip one to exclude the cursor row, a sort that ends with the unique field, and one extra row fetched to know whether a next page exists.",
  "why": "Prisma's cursor is inclusive by design. Without skip one, the boundary row is returned twice and the pagination silently duplicates data.",
 },
])

PAGE["interview"].extend([
 {"q": "What does migrate dev do that migrate deploy does not?",
  "a": "migrate dev compares the schema to the database, writes a new migration file, applies it and regenerates the client, and it may reset the database, so it is a development command. migrate deploy only applies the migrations already in the folder, in order, with no prompts and no generation, which is what a pipeline runs before the new application version starts."},
 {"q": "Why is include not free?",
  "a": "Because by default it is a second query for the relation, not a join, so a list of parents with include costs one query per relation level. In a loop that becomes N+1. The fixes are batching the children with an in filter and grouping in memory, using groupBy for counts, or using the relation load strategy that makes Prisma issue a join where the version and database support it."},
 {"q": "How do you keep a raw query safe?",
  "a": "Use the tagged template form, where interpolated values become bound parameters, and build dynamic filters with Prisma.sql fragments joined together rather than string concatenation. The unsafe variants exist for queries that cannot be expressed any other way, and they belong behind an allowlist with no user supplied string reaching them."},
 {"q": "What breaks first in a serverless deployment?",
  "a": "Connections. Each function instance creates its own client and its own pool, so concurrency multiplies connections until the database refuses them. The fixes are a transaction mode pooler with the matching parameter, a connection limit of one per instance, a direct URL for migrations, and a client created outside the handler so warm instances reuse it."},
 {"q": "When would you use a schema per tenant and when a database per tenant?",
  "a": "A schema per tenant when there are few tenants and hard separation inside one database is enough, accepting that every migration runs once per schema. A database per tenant when tenants need their own backups, versions or region, accepting that operations now have N targets. For many small tenants, a shared table with a tenant column and a database enforced filter is usually the right cost."},
])

INTERVIEW_KINDS.extend(["practical", "practical", "practical", "debugging", "system design"])
