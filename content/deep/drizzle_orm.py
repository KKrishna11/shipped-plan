# -*- coding: utf-8 -*-
"""Deep page: Drizzle ORM."""
from diagrams import chain, steps

PAGE = {
 'title': 'Drizzle ORM',
 'standfirst': 'A TypeScript ORM that does not hide the SQL: you write the schema in TypeScript and the queries look like the SQL they become.',
 'what': {
  'plain': 'Drizzle is an ORM for TypeScript that maps tables and columns to objects you can query with a builder that reads like SQL. There is no lazy loading and no change tracking: a query is a value you build, and it returns typed rows. Migrations are SQL files generated from the schema by drizzle-kit, and the SQL is yours to read and edit. It works on Postgres, MySQL, SQLite and the hosted variants of each, and the SQL dialect is chosen by the import path you use, so the same code style produces MySQL syntax on one project and Postgres syntax on another.',
  'picture': 'A team moves a service from an ORM that hid its queries. A page is slow and nobody can see why, because the ORM issued eleven queries nobody wrote. On Drizzle the same page is one query with an explicit join, the SQL is in the code review, and the slow one is visible because it is written down.',
  'aside': 'The trade is that you have to know SQL. Drizzle gives you the type safety without pretending the database is an object graph, and it will happily let you write a query that scans a million rows.',
 },
 'why': {
  'problem': 'TypeScript services need typed access to a database without losing sight of what SQL actually runs. Object-graph ORMs solve the typing and create two new problems: queries you did not write, and lazy loading that turns one page render into a fan of round trips. Raw SQL solves the visibility and loses the types, so a column rename becomes a runtime error.',
  'before': 'Before this generation of tooling, the choice was a full ORM with models and relations, or a query builder with no types, or hand-written SQL with a schema definition maintained separately. Drizzle closes the gap by generating the types from the schema and keeping the query builder a thin layer over SQL.',
  'aside': 'What you give up: no automatic eager loading unless you ask the relational query API for it, no migrations magic, and no abstraction that saves you from understanding indexes and query plans.',
 },
 'concepts': [
  {'name': 'The schema is TypeScript: pgTable and columns',
   'body': 'Tables are declared with pgTable, columns with a type function, and the primary key, indexes and constraints are declared alongside. That object is both the migration source and the type source, so there is one place a column is defined. Column types map to SQL types explicitly: integer, text, timestamp with time zone, jsonb. Constraints are part of the declaration, which means a unique index you forgot in the migration is also missing from the schema, and the two cannot drift.',
   'lang': 'typescript',
   'code': """import { pgTable, uuid, text, timestamp, integer, uniqueIndex, index } from "drizzle-orm/pg-core";

export const users = pgTable("users", {
  id: uuid("id").primaryKey().defaultRandom(),
  email: text("email").notNull(),
  name: text("name"),
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
}, (t) => ({
  emailUnique: uniqueIndex("users_email_unique").on(t.email),
}));

export const orders = pgTable("orders", {
  id: uuid("id").primaryKey().defaultRandom(),
  userId: uuid("user_id").notNull().references(() => users.id, { onDelete: "cascade" }),
  totalCents: integer("total_cents").notNull(),
  placedAt: timestamp("placed_at", { withTimezone: true }).notNull().defaultNow(),
}, (t) => ({
  byUser: index("orders_user_placed_idx").on(t.userId, t.placedAt),
}));"""},
  {'name': 'Types that come from the schema, not beside it',
   'body': 'Every table exports inferred types: the select type is what a row looks like, the insert type is what you may pass in, and optional columns become optional only there. That distinction is the useful part, because a column with a default is optional on insert and always present on select. Deriving types this way means a migration that adds a column updates every consumer at compile time, instead of at the first request that touches it.',
   'lang': 'typescript',
   'code': """import type { InferSelectModel, InferInsertModel } from "drizzle-orm";
import { users, orders } from "./schema";

export type User = InferSelectModel<typeof users>;        // id, email, name, createdAt
export type NewUser = InferInsertModel<typeof users>;     // id and createdAt optional

// A function that only needs a few columns asks for exactly those:
type OrderSummary = Pick<InferSelectModel<typeof orders>, "id" | "totalCents">;

function formatTotal(o: OrderSummary) {
  return (o.totalCents / 100).toFixed(2);
}"""},
  {'name': 'Queries that look like the SQL they become',
   'body': 'select, from, where, innerJoin, orderBy, limit: the builder mirrors SQL, and the result is typed from the columns you asked for. Because the shape is explicit, you can see the join in review and know how many round trips a request makes. Two habits matter: select only the columns you need, since select() with no argument returns everything, and put the filter in the where clause rather than filtering in JavaScript after the fetch.',
   'lang': 'typescript',
   'code': """import { eq, gte, desc, and, sql } from "drizzle-orm";
import { db } from "./db";
import { orders, users } from "./schema";

const rows = await db
  .select({
    orderId: orders.id,
    total: orders.totalCents,
    email: users.email,
  })
  .from(orders)
  .innerJoin(users, eq(orders.userId, users.id))
  .where(and(eq(users.email, email), gte(orders.placedAt, since)))
  .orderBy(desc(orders.placedAt))
  .limit(20);

// The SQL is available when you need to see it:
const q = db.select({ n: sql<number>`count(*)` }).from(orders);
q.toSQL();   // { sql: 'select count(*) from "orders"', params: [] }"""},
  {'name': 'Relations and the relational query API',
   'body': 'Relations are declared separately from the tables, as a description of how they connect, and the relational query API uses them to fetch a tree in one query with with clauses. That is eager loading you asked for explicitly, which is the point: nothing loads behind your back. The relations declaration does not create foreign keys; those are on the table. Getting both right matters, because a relation without a foreign key produces a join the database cannot index for you.',
   'lang': 'typescript',
   'code': """import { relations } from "drizzle-orm";

export const usersRelations = relations(users, ({ many }) => ({ orders: many(orders) }));
export const ordersRelations = relations(orders, ({ one }) => ({
  user: one(users, { fields: [orders.userId], references: [users.id] }),
}));

// One query, one tree: the user and their last five orders
const result = await db.query.users.findFirst({
  where: eq(users.email, email),
  with: { orders: { orderBy: desc(orders.placedAt), limit: 5 } },
});"""},
  {'name': 'Migrations with drizzle-kit',
   'body': 'drizzle-kit compares the schema to the last snapshot and writes a SQL migration file, which you read, edit and commit. That is the whole model: the SQL is an artefact in the repo, not something generated at boot. Because the files are plain SQL you can add a data backfill, a concurrent index or a lock-aware rewrite that the generator would not produce. The failure mode to watch is a generated migration that drops and recreates a column when it meant to rename one, which loses data silently. A second one is a migration that locks a large table for a rewrite; on a busy database that belongs in a separate deploy with a concurrent index build, not in the same file as a schema change nobody thought twice about.',
   'lang': 'bash',
   'code': """# generate a migration from the schema diff, then read it before committing
npx drizzle-kit generate

# apply pending migrations in a deploy step, never at request time
npx drizzle-kit migrate

# a generated file you must review: a rename becomes drop + add
# ALTER TABLE "users" DROP COLUMN "name";  ALTER TABLE "users" ADD COLUMN "full_name" text;
# edit it to: ALTER TABLE "users" RENAME COLUMN "name" TO "full_name";"""},
  {'name': 'Transactions and the unit of work',
   'body': 'A transaction is a callback that receives a handle, and every query inside it uses that handle rather than the global db. That is the difference between a real transaction and three statements that happen to be adjacent: a query that uses the outer client runs on a different connection, outside the transaction, and will not roll back with it. Nested transactions become savepoints. Keep the callback short, because it holds a connection and a lock for as long as it runs.',
   'lang': 'typescript',
   'code': """await db.transaction(async (tx) => {
  const [order] = await tx.insert(orders)
    .values({ userId, totalCents })
    .returning({ id: orders.id });

  // Must use tx, not db: db would run outside this transaction.
  await tx.update(stock).set({ reserved: sql`${stock.reserved} + 1` }).where(eq(stock.sku, sku));
  return order.id;
});   // commit on return, rollback on throw"""},
  {'name': 'Raw SQL, prepared statements and parameters',
   'body': 'The sql template tag interpolates values as bound parameters, so a value can never become part of the statement text. That is the safe path for the queries the builder cannot express, and it keeps the types when you annotate the result. The unsafe path is sql.raw with string concatenation, which is exactly the injection hole the rest of the library avoids. Prepared statements are the other half: a query you run often can be prepared once and executed with new parameters, which saves planning time on a busy endpoint.',
   'lang': 'typescript',
   'code': """import { sql } from "drizzle-orm";

// Safe: the value is a bound parameter
const rows = await db.execute(sql`
  select id, total_cents from orders
  where placed_at > ${since} and total_cents > ${minCents}
`);

// Prepared once, executed many times
const byEmail = db.select().from(users).where(eq(users.email, sql.placeholder("email"))).prepare("by_email");
await byEmail.execute({ email: "a@example.com" });

// Unsafe: never build a statement from user input
// db.execute(sql.raw(`select * from orders where id = '${id}'`));"""},
  {'name': 'Connecting: drivers, pooling and serverless',
   'body': 'Drizzle wraps a driver rather than replacing it, so the connection story is the driver you chose: node-postgres with a pool for a long-lived server, a serverless driver over HTTP for an edge runtime, and a different import path for each. The pool size is the setting that decides whether a busy service queues or falls over, and in a serverless environment the right answer is usually a pooler in front of the database, not a bigger pool per function. The ORM does not change any of that, and pretending it does is how connection exhaustion happens.',
   'lang': 'typescript',
   'code': """// Long-lived server: one pool for the process
import { Pool } from "pg";
import { drizzle } from "drizzle-orm/node-postgres";
const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });
export const db = drizzle(pool, { schema });

// Serverless or edge: an HTTP driver, no pool per invocation
// import { drizzle } from "drizzle-orm/neon-http";
// export const db = drizzle(process.env.DATABASE_URL!);"""},
 ],
 'worked': [
  {'title': 'One query instead of eleven',
   'problem': 'An account page shows a user, their last five orders and the item count per order. The first version fetched the user, then looped over orders, then counted items per order: eleven round trips for one page.',
   'steps': [
    {'text': 'Write the shape you want in one select with a join and an aggregate.',
     'code': """const rows = await db.select({
  orderId: orders.id, placedAt: orders.placedAt, total: orders.totalCents,
  itemCount: sql<number>`count(${items.id})`.mapWith(Number),
})
.from(orders)
.leftJoin(items, eq(items.orderId, orders.id))
.where(eq(orders.userId, userId))
.groupBy(orders.id, orders.placedAt, orders.totalCents)
.orderBy(desc(orders.placedAt))
.limit(5);"""},
    {'text': 'Check the SQL the builder produced, not just the result.',
     'code': """q.toSQL()   // one statement, one round trip, group by on the order id"""},
    {'text': 'Add the index the query needs, in the schema so it lands in a migration.',
     'code': """index("orders_user_placed_idx").on(t.userId, t.placedAt)"""},
    {'text': 'Measure the page again and record the query count.',
     'code': """// before: 11 queries, 240 ms
// after:  1 query, 9 ms"""}],
   'final': 'One query, one index, and a number you can quote. The join is visible in review, which is the whole reason to use a builder that looks like SQL.'},
  {'title': 'Renaming a column without losing data',
   'problem': 'A column called name has to become full_name. The generated migration drops the old column and adds a new one, which would delete every value.',
   'steps': [
    {'text': 'Change the schema and generate the migration.',
     'code': """npx drizzle-kit generate   // emits DROP COLUMN "name"; ADD COLUMN "full_name" text;"""},
    {'text': 'Read it, and replace the drop and add with a rename.',
     'code': """ALTER TABLE "users" RENAME COLUMN "name" TO "full_name";"""},
    {'text': 'Deploy in two steps if the old code is still running: add, backfill, then remove.',
     'code': """ALTER TABLE "users" ADD COLUMN "full_name" text;
UPDATE "users" SET "full_name" = "name" WHERE "full_name" IS NULL;"""},
    {'text': 'Verify the data survived, and that the types changed with it.',
     'code': """select count(*) from users where full_name is null;   -- 0"""}],
   'final': 'A rename edited by hand, deployed in a compatible order, and verified with a count. The generated file is a draft; the migration you commit is the one you read.'},
  {'title': 'A transaction that actually holds together',
   'problem': 'Placing an order creates the order row, decrements stock and writes an audit row. When the audit write failed, the order and the stock change stayed, because the three statements ran on different connections.',
   'steps': [
    {'text': 'Wrap the work in a transaction callback.',
     'code': """await db.transaction(async (tx) => { /* all three writes */ });"""},
    {'text': 'Use the tx handle for every statement inside it.',
     'code': """await tx.insert(orders).values({ ... });
await tx.update(stock).set({ reserved: sql`${stock.reserved} + 1` });
await tx.insert(audit).values({ ... });"""},
    {'text': 'Test the failure path: throw inside the callback and assert nothing was written.',
     'code': """await expect(db.transaction(async (tx) => { await tx.insert(orders)...; throw new Error("x"); })).rejects;
// then: select count(*) from orders -- unchanged"""},
    {'text': 'Keep the callback short: no network calls, no waiting on a user.',
     'code': """// a payment call inside the callback holds a lock for its full latency"""}],
   'final': 'One handle, one connection, one commit. The failure test is what proves it, because a transaction that only works when nothing fails is not a transaction.'},
  {'title': 'Search that stays fast as the table grows',
   'problem': 'An admin list filters by status and searches by email prefix, sorted by created date. It is fine at ten thousand rows and unusable at two million.',
   'steps': [
    {'text': 'Write the filter and the sort in SQL, not in JavaScript.',
     'code': """where(and(eq(users.status, status), ilike(users.email, `${prefix}%`)))
.orderBy(desc(users.createdAt)).limit(50)"""},
    {'text': 'Add the index that matches the filter and the sort together.',
     'code': """index("users_status_created_idx").on(t.status, t.createdAt)"""},
    {'text': 'For the prefix search, use the index-friendly operator and check the plan.',
     'code': """-- EXPLAIN: Index Scan using users_status_created_idx
-- not: Seq Scan on users"""},
    {'text': 'Prepare the statement, since it runs on every admin page load.',
     'code': """const list = db.select().from(users).where(...).prepare("admin_list");"""}],
   'final': 'A filter and sort the index can serve, a prefix match that uses it, and a prepared statement. The plan is the evidence, not the response time on a developer machine.'},
   {'title': 'An upsert that does not lose a concurrent write',
   'problem': 'A nightly sync inserts or updates a customer from an upstream system. Two sync runs overlap, and the second overwrites a field an operator corrected by hand ten minutes earlier.',
   'steps': [
    {'text': 'Write the upsert as one statement with a conflict clause, not select-then-insert.',
     'code': """await db.insert(customers).values(row)
  .onConflictDoUpdate({ target: customers.externalId,
    set: { name: row.name, syncedAt: new Date() } });"""},
    {'text': 'Only update the fields the sync owns, so hand-edited fields are untouched.',
     'code': """set: { name: sql`excluded.name`, syncedAt: sql`excluded.synced_at` }   // not the whole row"""},
    {'text': 'Add a unique index on the external id, because the conflict clause needs a target to work.',
     'code': """uniqueIndex("customers_external_id_unique").on(t.externalId)"""},
    {'text': 'Test the overlap: run the same upsert twice and assert one row and one value.',
     'code': """select count(*) from customers where external_id = 'c-991';   -- 1"""}],
   'final': 'One statement, a conflict target, and a set clause that names the columns the sync owns. Overlapping runs become idempotent instead of a race that quietly reverts an operator edit.'},
 ],
 'mistakes': [
  {'title': 'Using db inside a transaction',
   'wrong': """await db.transaction(async (tx) => {
  await tx.insert(orders).values(o);
  await db.update(stock).set({ reserved: 1 });   // different connection
});""",
   'right': """await db.transaction(async (tx) => {
  await tx.insert(orders).values(o);
  await tx.update(stock).set({ reserved: 1 });   // same transaction
});""",
   'why': 'The second statement runs outside the transaction on another pooled connection, so it commits on its own and does not roll back. You catch it by throwing inside the callback in a test and asserting the stock did not change.'},
  {'title': 'Selecting every column and using three',
   'wrong': """const rows = await db.select().from(orders);   // whole rows, wide table""",
   'right': """const rows = await db.select({ id: orders.id, total: orders.totalCents }).from(orders);""",
   'why': 'A select-all on a wide table moves every column over the wire, including JSON blobs and text you never render, and it defeats a covering index. You catch it in payload size and in a query that is slow despite a good index.'},
  {'title': 'Filtering in JavaScript after the fetch',
   'wrong': """const all = await db.select().from(users);
const admins = all.filter((u) => u.role === "admin");""",
   'right': """const admins = await db.select().from(users).where(eq(users.role, "admin"));""",
   'why': 'Fetching everything and filtering in memory moves the whole table to the app and makes memory the limit instead of the index. You catch it as a response that gets slower with row count while the query itself looks trivial.'},
  {'title': 'Trusting a generated migration',
   'wrong': """npx drizzle-kit generate && npx drizzle-kit migrate   // in one deploy step""",
   'right': """generate, read the SQL, edit renames and data steps, commit, then migrate""",
   'why': 'The generator infers a drop and an add where you meant a rename, and applying it without reading deletes the data. You catch it in review, which is why the SQL file is in the diff: a migration nobody read is a schema change nobody approved.'},
  {'title': 'Building SQL from strings',
   'wrong': """db.execute(sql.raw(`select * from orders where id = '${id}'`));""",
   'right': """db.execute(sql`select * from orders where id = ${id}`);""",
   'why': 'Concatenation makes the value part of the statement, so a crafted id changes the query. You catch it in review and with a lint rule that bans sql.raw outside a small allowlist.'},
 ],
 'interview': [
  {'q': 'What does Drizzle do that a query builder without types does not?',
   'a': 'It derives the result type from the schema and the columns you selected, so a rename is a compile error rather than a runtime surprise, and the migration comes from the same declaration. The builder itself is a thin layer: the SQL is still visible, and toSQL() shows exactly what will run.'},
  {'q': 'How do migrations work, and where does it go wrong?',
   'a': 'drizzle-kit diffs the schema against the last snapshot and writes a SQL file you commit and apply in a deploy step. It goes wrong when the diff cannot know intent: a rename looks like a drop plus an add, so the generated file must be read and edited. Because the files are plain SQL, data backfills and concurrent index builds belong in them too.'},
  {'q': 'Explain the relational query API and when you would not use it.',
   'a': 'It uses declared relations to fetch a nested tree in one query with with clauses, which is explicit eager loading. You would not use it when the shape is a report with aggregates and grouping, where a hand-written select with groupBy is clearer, or when you need a query the API cannot express, where the sql template tag is the honest tool.'},
  {'q': 'How do you prevent N+1 queries in a codebase like this?',
   'a': 'By making the round trips visible: a query counter per request in development, and a rule that a list endpoint issues one query. In Drizzle that usually means one select with a join or a relational query with with, rather than a map over ids. The failure is easy to introduce because each individual query looks cheap.'},
  {'q': 'What is the risk of a long transaction callback?',
   'a': 'It holds a connection and whatever locks the statements took, so latency inside the callback becomes contention for everyone else, and a pool of ten connections can be exhausted by ten slow transactions. Keep network calls out of it, and do the slow part before or after the transaction.'},
  {'q': 'How would you design pagination for a large table?',
   'a': 'Keyset pagination on an indexed column pair, not offset, because offset makes the database count rows it throws away. In Drizzle that is a where clause comparing the last seen (createdAt, id) pair, with an index on exactly those columns in that order, and a limit. Offset is acceptable only for small, bounded result sets.'},
  {'q': 'When do you drop to raw SQL?',
   'a': 'When the query needs something the builder does not express: a window function, a lateral join, an upsert with a complex conflict clause, a recursive CTE. Use the sql template tag so values stay bound parameters and annotate the result type, and keep those queries in one module so they are easy to find and test.'},
  {'q': 'How do you handle connection pooling in a serverless deployment?',
   'a': 'Not with a pool per function instance, which multiplies connections by concurrency. Use an HTTP-based driver where the provider offers one, or a pooler in front of the database that multiplexes connections, and keep the function concurrency in mind when sizing it. The ORM is not involved in that decision, which is why it has to be made deliberately.'},
  {'q': 'What is the difference between a relation and a foreign key here?',
   'a': 'The foreign key is a database constraint declared on the column, and it is what protects integrity. The relation is a description used by the query API to build joins. You need both: a relation without the key gives you queries that join on unindexed, unenforced columns, and a key without the relation means writing the join by hand.'},
  {'q': 'How do you test code that uses Drizzle?',
   'a': 'Against a real database, ideally a container per test run, with migrations applied and each test in a transaction that rolls back. Mocking the query builder tests your mocks; the interesting bugs are in the SQL, the constraints and the transaction boundaries, and none of those exist in a mock.'},
 ],
 'practice': [
  {'task': 'Model a multi-tenant table with a composite index that serves the main list query, and prove the plan uses it.',
   'good': 'A tenant_id column on every table, with indexes that start with it so a tenant-scoped query never scans across tenants. The list query filters tenant, filters status, orders by created_at: the index is (tenant_id, status, created_at) in that order. The proof is EXPLAIN showing an index scan rather than a sequential scan, and a row estimate that matches the filter.'},
  {'task': 'A generated migration would drop a column that is still read by the running deploy. What do you do?',
   'good': 'Split it: first deploy adds the new column and backfills, the code writes both and reads the new one, then a later deploy removes the old column once no code reads it. The generated SQL is edited to do the safe half, and the migration is reviewed in the pull request like any other risky change.'},
  {'task': 'Design the data layer for an endpoint that must create an order and reserve stock atomically, and be safe to retry.',
   'good': 'One transaction with the order insert, the stock update guarded by a condition on available quantity, and an idempotency key unique index so a retry with the same key returns the first result rather than creating a second order. The test throws after the stock update to prove the rollback, and runs the same request twice to prove the retry.'},
 ],
 'next': [
  ['PostgreSQL', '/#/skill/postgresql'],
  ['Prisma', '/#/skill/prisma'],
  ['Next.js', '/#/skill/nextjs'],
  ['Query optimization', '/#/skill/query-optimization'],
 ],
}

COMPANY = [
 {'title': 'The dashboard that made eleven queries',
  'context': 'A SaaS dashboard moved from an ORM with lazy relations to Drizzle. The first version was a direct translation: fetch the user, loop over their orders, fetch items per order. It worked on seed data with three orders and timed out for a real customer with four hundred, because one page render became eleven sequential queries and one of them returned two thousand rows.',
  'flow': [
   {'step': 'The page fetched a list, then looped and fetched inside the loop.',
    'code': """for (const o of orders) { items.push(await db.select().from(items).where(eq(items.orderId, o.id))); }"""},
   {'step': 'Select-all pulled whole rows for a table with a large JSON column.',
    'code': """db.select().from(items)   -- every column, including payload"""},
   {'step': 'The fix was one query with a join and a count, selecting only the fields rendered.',
    'code': """db.select({ orderId: orders.id, n: sql<number>`count(${items.id})` }).from(orders).leftJoin(...)"""},
   {'step': 'The team added a query counter to the dev server so the next N+1 was visible in review.',
    'code': """// request log: queries=11 -> queries=1"""}],
  'failures': [
   {'what': 'The ORM was translated statement by statement instead of query by query.',
    'why': 'A loop of queries is invisible in a builder that looks like SQL, because each line is fine on its own; the cost is in the number of round trips, which no single line shows.',
    'fix': 'Design the endpoint as one query with a join or a relational with clause, and count queries per request in development.'},
   {'what': 'Select-all on a wide table.',
    'why': 'Every column crosses the wire and the row cannot be served from a covering index, so a query that looks indexed is slow for reasons unrelated to the plan.',
    'fix': 'Select the columns the component renders, which also makes the result type narrow enough to be useful.'},
   {'what': 'No index on the join and sort columns.',
    'why': 'A join on an unindexed foreign key becomes a scan per outer row, which is the difference between a page in milliseconds and a page in seconds once the table grows.',
    'fix': 'Declare the index in the schema next to the column, so it lands in a migration and in review rather than in a ticket.'}],
  'question': 'How many queries does your heaviest page issue, and where would you look to find out?'},
 {'title': 'The transaction that did not include the second statement',
  'context': 'An orders service wrapped its work in a transaction and still ended up with orders whose stock was never reserved. The code called the transaction handle for the insert and the global client for the stock update, so the update ran on another pooled connection and committed on its own. The bug appeared only under load, when the two connections came from different pool slots.',
  'flow': [
   {'step': 'The transaction callback received a handle, and one statement ignored it.',
    'code': """await db.transaction(async (tx) => {
  await tx.insert(orders).values(o);
  await db.update(stock).set({ reserved: sql`${stock.reserved} + 1` });
});"""},
   {'step': 'The stock update committed immediately, so a later failure rolled back only the order.',
    'code': """// audit insert throws -> order gone, stock still decremented"""},
   {'step': 'The fix was to use the handle for every statement, enforced by a lint rule.',
    'code': """// eslint: no-restricted-syntax on db.* inside a transaction callback"""},
   {'step': 'A test now throws inside the callback and asserts nothing changed.',
    'code': """select count(*) from stock where reserved > 0   -- 0"""}],
  'failures': [
   {'what': 'The global client was used inside a transaction.',
    'why': 'A transaction is bound to one connection, so any statement on another connection is outside it and cannot be rolled back with it.',
    'fix': 'Use the handle the callback provides for every statement, and add a test that throws mid-transaction and asserts no partial write.'},
   {'what': 'The bug was invisible in development.',
    'why': 'With a small pool the two statements often land on the same connection by luck, so the failure only appears when the pool is busy and the paths diverge.',
    'fix': 'Test the rollback explicitly rather than relying on a happy path that happens to work locally.'},
   {'what': 'Nothing checked the invariant after the fact.',
    'why': 'An order without a reservation is a data corruption that no error surfaces, so it lives in the database until a customer complains.',
    'fix': 'Run a reconciliation query on a schedule for orders that have no matching reservation, and alert on the count.'}],
  'question': 'If your transaction rolled back right now, what would be left behind?'},
]

PROJECTS = [
 {'title': 'A schema, a migration and a query you can defend',
  'brief': 'Model users, orders and items, generate the migrations, add the index the list query needs, and write the list endpoint as one query. Record query count and timing before and after.',
  'time': 'An evening',
  'stack': 'Drizzle, Postgres in Docker, drizzle-kit',
  'steps': [
   {'text': 'Declare the tables with the foreign keys and the indexes in the schema.',
    'code': """index("orders_user_placed_idx").on(t.userId, t.placedAt)"""},
   {'text': 'Generate the migration and read it before applying.',
    'code': """npx drizzle-kit generate && cat drizzle/*.sql"""},
   {'text': 'Write the endpoint as one select with a join and a count.',
    'code': """db.select({...}).from(orders).leftJoin(items, ...).groupBy(...)"""},
   {'text': 'Prove it with EXPLAIN and a query counter.',
    'code': """-- Index Scan, not Seq Scan; queries=1"""}],
  'done': ['A migration in the diff that a reviewer read.', 'An index that the plan actually uses.', 'One query per page render.', 'Before and after numbers you can quote.'],
  'learn': 'The schema, the migration and the query are one decision, and the plan is the only proof that the index is doing anything.'},
 {'title': 'A transaction with a failing test',
  'brief': 'Build an order flow that reserves stock and writes an audit row in one transaction, then write the test that throws after the reserve and asserts nothing was written.',
  'time': 'An evening',
  'stack': 'Drizzle, Postgres, a test runner',
  'steps': [
   {'text': 'Wrap the writes in a transaction and use the handle everywhere.',
    'code': """await db.transaction(async (tx) => { /* insert, update, audit */ });"""},
   {'text': 'Guard the stock update with a condition, so overselling is impossible.',
    'code': """where(and(eq(stock.sku, sku), gte(stock.available, qty)))"""},
   {'text': 'Add the failure test.',
    'code': """throw inside the callback -> assert order count and reserved count unchanged"""},
   {'text': 'Add a retry with an idempotency key, and test the double submit.',
    'code': """uniqueIndex("orders_idem_unique").on(t.idempotencyKey)"""}],
  'done': ['A rollback proven by a test, not assumed.', 'A conditional update that prevents overselling.', 'A double submit that creates one order.', 'A reconciliation query for orders missing a reservation.'],
  'learn': 'A transaction is only real if a test can fail inside it and show nothing changed.'},
 {'title': 'Keyset pagination on two million rows',
  'brief': 'Build an admin list with filter, prefix search and pagination, then switch from offset to keyset and measure both at depth.',
  'time': 'A weekend',
  'stack': 'Drizzle, Postgres, a seeded dataset of two million rows',
  'steps': [
   {'text': 'Seed realistic data and measure offset pagination at page 1 and page 5000.',
    'code': """select * from users order by created_at desc limit 50 offset 250000;"""},
   {'text': 'Add the composite index for the filter and sort.',
    'code': """index("users_status_created_idx").on(t.status, t.createdAt)"""},
   {'text': 'Replace offset with a keyset cursor.',
    'code': """where(and(eq(users.status, s), lt(users.createdAt, cursorAt)))"""},
   {'text': 'Compare the plans and the timings at depth, and keep the numbers.',
    'code': """-- offset: 1,900 ms, keyset: 3 ms"""}],
  'done': ['Timings for both approaches at the same depth.', 'An index the keyset query actually uses.', 'A stable order with a tiebreaker column.', 'A note on why offset cannot be fixed with an index alone.'],
  'learn': 'Offset cost grows with depth no matter how good the index is, and a cursor turns a scan-and-discard into a range read.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "practical", "system design", "system design",
                   "practical", "practical", "practical", "practical", "fundamentals"]

DIAGRAMS = {"concept": {
  'The schema is TypeScript: pgTable and columns': {
    'svg': chain([
      {'t': 'Declare the table', 's': 'columns, keys, indexes in code', 'f': 'fails here: an index added by hand in the database never reaches the schema'},
      {'t': 'Generate a migration', 's': 'a SQL file from the diff', 'f': 'fails here: a rename is emitted as drop plus add, which deletes the data'},
      {'t': 'Read and edit the SQL', 's': 'renames, backfills, lock-safe steps', 'f': 'fails here: applying an unreviewed migration in the deploy step'},
      {'t': 'Apply it in a deploy', 's': 'once, before the new code serves', 'f': 'fails here: the old code still reads the dropped column'},
      {'t': 'Types follow the schema', 's': 'a rename is a compile error', 'f': 'fails here: hand-written types beside the schema drift silently'},
    ]),
    'caption': 'From a schema change to a deployed column, and the five places it loses data or type safety.',
    'steps': steps(
      ('Declare the table', 'puts columns, keys and indexes in one object', 'a schema and its types', 'an index created by hand in production never reaches the schema: the tell is a query that is fast in production and slow on a fresh database'),
      ('Generate a migration', 'diffs the schema against the last snapshot', 'a SQL file', 'a rename is inferred as a drop plus an add: read the file, or the data goes with the column'),
      ('Read and edit the SQL', 'is where renames, backfills and lock-safe steps go', 'a migration you can defend', 'applying an unreviewed generated file is the classic data loss: the migration belongs in the pull request diff'),
      ('Apply it in a deploy', 'runs before the new code serves traffic', 'a changed database', 'dropping a column the running deploy still reads breaks it: deploy in compatible steps, add then backfill then remove'),
      ('Types follow the schema', 'turn a column rename into a compile error', 'a build that fails instead of a request', 'types written by hand beside the schema drift: derive them, and let the compiler find the consumers')),
  },
  'Transactions and the unit of work': {
    'svg': chain([
      {'t': 'Open a transaction', 's': 'a callback with a handle', 'f': 'fails here: the handle is ignored for one statement'},
      {'t': 'Write through the handle', 's': 'every statement, same connection', 'f': 'fails here: a write on the global client commits on its own'},
      {'t': 'Keep it short', 's': 'no network calls, no user waits', 'f': 'fails here: a payment call inside holds locks for its latency'},
      {'t': 'Commit or throw', 's': 'one outcome for all of it', 'f': 'fails here: an error swallowed in a catch lets a partial write commit'},
      {'t': 'Verify the invariant', 's': 'a reconciliation query', 'f': 'fails here: corruption nobody queries for stays until a customer finds it'},
    ]),
    'caption': 'One transaction, and the five ways a partial write survives it.',
    'steps': steps(
      ('Open a transaction', 'gives the callback a handle bound to one connection', 'a scope for the unit of work', 'ignoring the handle is the bug: statements on the global client run outside and cannot roll back'),
      ('Write through the handle', 'keeps every statement on that connection', 'changes visible only inside the transaction', 'one statement on the global client commits immediately: a test that throws mid-transaction is how you catch it'),
      ('Keep it short', 'limits how long locks and a connection are held', 'a fast commit', 'a network call inside the callback holds locks for its full latency: watch transaction duration, not just query time'),
      ('Commit or throw', 'makes the outcome all or nothing', 'a committed change or none', 'a swallowed error lets the rest commit: never catch inside the callback unless you rethrow'),
      ('Verify the invariant', 'checks the data after the fact', 'a count that should be zero', 'corruption nobody queries for survives: a scheduled reconciliation query is what turns it into an alert')),
  },
}}

VIDEOS = {
 'The schema is TypeScript: pgTable and columns': {
  'id': 'vLze97zZKsU',
  'title': 'Complex Schema Design with Drizzle ORM | Common Patterns', 'channel': 'Syntax', 'length': '45:55', 'views': '71K',
  'why': 'Spends the whole video on schema design: relations, indexes and the shapes that get awkward. The most useful thing to watch before writing your first real table.'},
 'Types that come from the schema, not beside it': {
  'id': 'i_mAHOhpBSA',
  'title': 'Drizzle ORM in 100 Seconds', 'channel': 'Fireship', 'length': '2:54', 'views': '567K',
  'why': 'Two minutes to see the schema, the inferred types and a query in one file, which is the whole pitch before the details.'},
 'Queries that look like the SQL they become': {
  'id': 'hIYNOiZXQ7Y',
  'title': 'Learn Drizzle ORM in 13 mins (crash course)', 'channel': 'Neon Postgres', 'length': '14:00', 'views': '64K',
  'why': 'A short course from a Postgres host: connect, define a table, write selects and joins, and see the SQL. Good for the first hour with the library.'},
 'Relations and the relational query API': {
  'id': '7-NZ0MlPpJA',
  'title': 'Learn Drizzle In 60 Minutes', 'channel': 'Web Dev Simplified', 'length': '56:09', 'views': '153K',
  'why': 'Covers the query API including relations and nested reads, which is the part people get wrong when they expect an ORM to lazy load for them.'},
 'Migrations with drizzle-kit': {
  'id': 'dHTGEQnogPw',
  'title': 'How database migrations work when using Drizzle ORM', 'channel': 'Web Dev Cody', 'length': '6:27', 'views': '21K',
  'why': 'Six minutes on generate, read and apply, including what the snapshot files are for. Exactly the workflow this page argues you must review.'},
 'Transactions and the unit of work': {
  'id': 'bb5r5a9LCak',
  'title': 'Drizzle ORM Postgres Best Practices: Migrations, Transactions, Tests', 'channel': 'Elite Dev News', 'length': '16:35', 'views': '55',
  'why': 'A 55 view video published days ago, and it is the only one found that covers transactions and testing together, which is the pairing that catches the handle bug.'},
 'Raw SQL, prepared statements and parameters': {
  'id': 'O9zxsSl9zgE',
  'title': 'This Drizzle ORM feature is a game changer!', 'channel': 'Marius Espejo', 'length': '9:40', 'views': '21K',
  'why': 'Walks through the feature that keeps you in typed queries for things the builder does not cover, with the parameter handling shown. Short and concrete.'},
 'Connecting: drivers, pooling and serverless': {
  'id': '4QN1BzxF8wM',
  'title': 'I tried 8 different Postgres ORMs', 'channel': 'Beyond Fireship', 'length': '9:46', 'views': '514K',
  'why': 'A comparison rather than a tutorial, useful for the connection and driver story across libraries and for seeing where each one puts the SQL. No dedicated Drizzle pooling video was found.'},
}
