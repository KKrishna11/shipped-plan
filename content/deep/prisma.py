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
 'concepts': [
  {'name': 'The schema file: models, fields and relations',
   'body': 'schema.prisma declares the datasource, the generator and the models. Each field has a type, and the attributes carry the database detail: @id, @default, @unique, @relation, @@index. Relations are declared on both sides with fields and references, which is how the client knows what to include. Because the file is the single source for types and migrations, a change here is a change to three things at once, and that is the point: they cannot drift.',
   'lang': 'javascript',
   'code': """// prisma/schema.prisma
datasource db {
  provider = "postgresql"
  url      = env("DATABASE_URL")
}

generator client {
  provider = "prisma-client-js"
}

model User {
  id     String  @id @default(uuid())
  email  String  @unique
  name   String?
  orders Order[]
}

model Order {
  id        String   @id @default(uuid())
  userId    String
  user      User     @relation(fields: [userId], references: [id], onDelete: Cascade)
  totalCents Int
  placedAt  DateTime @default(now())

  @@index([userId, placedAt])
}"""},
  {'name': 'The client: generated types and queries',
   'body': 'The generated client exposes a model per table with a fixed set of methods: findUnique, findFirst, findMany, create, createMany, update, updateMany, upsert, delete, count, aggregate. Each returns a type derived from the schema, including the nullability of optional fields. select and include narrow or widen the shape, and the result type follows. The client is generated, so a schema change means regenerating before the types exist, which is why the generate step belongs in your install and your CI.',
   'lang': 'typescript',
   'code': """import { PrismaClient } from "@prisma/client";
const prisma = new PrismaClient();

// Typed result, narrowed by select
const users = await prisma.user.findMany({
  where: { email: { endsWith: "@example.com" } },
  select: { id: true, email: true, name: true },
  orderBy: { email: "asc" },
  take: 20,
});

// Optional fields are typed as nullable, because the schema says so
const first = await prisma.user.findUnique({ where: { email } });
first?.name?.toUpperCase();"""},
  {'name': 'Relations and the N+1 trap',
   'body': 'include fetches a relation in the same request, and the client decides how: often a separate query per relation, joined in memory. That is why a list with an include can still be several queries, and why a loop with a query inside is worse: one per row. The relational API has no lazy loading, which is good, but nothing stops you from writing a map with await inside. The fix is include, or a select with a nested relation and a take, and then looking at the query log to confirm the count.',
   'lang': 'typescript',
   'code': """// One request: posts with their last three comments and the author name
const posts = await prisma.post.findMany({
  take: 20,
  orderBy: { publishedAt: "desc" },
  select: {
    id: true, title: true,
    author: { select: { name: true } },
    comments: { take: 3, orderBy: { createdAt: "desc" }, select: { body: true } },
  },
});

// N+1: one query for the list, then one per row
for (const p of posts) {
  p.commentCount = await prisma.comment.count({ where: { postId: p.id } });
}"""},
  {'name': 'Migrations: dev, deploy and the history',
   'body': 'prisma migrate dev creates a migration from the schema diff, applies it to your development database and regenerates the client. prisma migrate deploy applies pending migrations in a deploy step, with no prompts and no generation. The migrations folder is the history: SQL files plus a lock file, committed and reviewed. The failure mode that hurts is a migration that needs a data backfill or a rename the diff cannot infer, because a drop and add is what the generator will write unless you edit it. Baseline an existing database before you start, or the first migration will try to create tables that already exist.',
   'lang': 'bash',
   'code': """# development: create and apply a migration from the schema diff
npx prisma migrate dev --name add_order_index

# review what it will do, then commit the SQL file it wrote
cat prisma/migrations/*/migration.sql

# deploy: apply pending migrations only, never generate
npx prisma migrate deploy

# an existing database with tables already: mark it as the baseline
npx prisma migrate resolve --applied 20260101000000_init"""},
  {'name': 'Transactions: batch, interactive and isolation',
   'body': 'There are two shapes. A batch transaction takes an array of queries and runs them together: good for independent writes that must all land. An interactive transaction takes a callback with a transaction client, and every query inside must use that client, exactly like any other ORM. The interactive form is where the timeouts live: a default timeout that is generous in development and too long in production, and a callback that holds a connection while it waits on something else. Keep the callback to database work, and set the timeout deliberately.',
   'lang': 'typescript',
   'code': """// Batch: independent writes, one transaction
await prisma.$transaction([
  prisma.order.create({ data: order }),
  prisma.audit.create({ data: { action: "order.created" } }),
]);

// Interactive: read, decide, write, using tx for every statement
await prisma.$transaction(async (tx) => {
  const stock = await tx.stock.findUnique({ where: { sku } });
  if (!stock || stock.available < qty) throw new Error("out of stock");
  await tx.stock.update({ where: { sku }, data: { available: { decrement: qty } } });
  return tx.order.create({ data: { ...order, sku } });
}, { timeout: 5000 });"""},
  {'name': 'Raw SQL and the escape hatch',
   'body': 'Some queries do not fit the client: window functions, a lateral join, a recursive CTE, a bulk upsert with a complex conflict clause. $queryRaw with a tagged template keeps values as bound parameters and the result typed with a generic. $queryRawUnsafe takes a string, which is where injection comes from, so it belongs behind a fixed query and never near user input. $executeRaw is the same for statements that return a count rather than rows. Reaching for raw SQL is not a failure; reaching for it silently, in a file nobody reviews, is.',
   'lang': 'typescript',
   'code': """import { Prisma } from "@prisma/client";

// Tagged template: parameters are bound, result typed by the generic
const rows = await prisma.$queryRaw<{ id: string; total: number }[]>`
  select id, total_cents as total from "Order"
  where "placedAt" > ${since} and "totalCents" > ${min}
  order by "placedAt" desc limit 50`;

// A statement with no rows returned
const changed = await prisma.$executeRaw`
  update "Order" set "totalCents" = "totalCents" where id = ${id}`;

// Never: prisma.$queryRawUnsafe(`select * from "Order" where id = '${id}'`);"""},
  {'name': 'Connection pooling, serverless and the query engine',
   'body': 'Prisma talks to the database through a query engine, so the connection story is not the same as a raw driver. In a long-lived server you size the pool in the connection string and keep one client for the process. In serverless, each concurrent function wants a connection, so a pooler in front of the database is the usual answer, or a driver adapter that talks over HTTP. Creating a client per request is the classic serverless mistake: it opens connections faster than they close, and the database hits its limit under load.',
   'lang': 'typescript',
   'code': """// One client for the process, not one per request
import { PrismaClient } from "@prisma/client";

const globalForPrisma = globalThis as unknown as { prisma?: PrismaClient };
export const prisma = globalForPrisma.prisma ?? new PrismaClient({
  log: [{ emit: "event", level: "query" }],
});
if (process.env.NODE_ENV !== "production") globalForPrisma.prisma = prisma;

// Pool size and timeout live in the URL, which is where the limit is enforced
// postgresql://user:pass@host/db?connection_limit=10&pool_timeout=10"""},
  {'name': 'Production: query logs, slow queries and the generated client',
   'body': 'The generated client is a build artefact, so it has to be generated in CI before the type check and before the build, or a schema change compiles against stale types. In production, subscribe to the query event and log queries over a threshold with their parameters and duration; that is the only way to catch an N+1 that only appears with real data. The query engine also emits warnings for slow queries in the log, which is a good first signal but not a substitute for your own metric.',
   'lang': 'typescript',
   'code': """prisma.$on("query", (e) => {
  const ms = Number(e.duration);
  if (ms > 100) logger.warn({ ms, query: e.query, params: e.params }, "slow query");
});

// CI, in this order: generate, type check, test, build
// npx prisma generate && npx tsc --noEmit && npm test && npm run build"""},
 ],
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
     'code': """-- deploy 1: ADD COLUMN "fullName"; UPDATE ... SET "fullName" = "name"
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
    'code': """prisma.$queryRaw<{ day: Date; revenue: bigint }[]>`...`"""},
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
