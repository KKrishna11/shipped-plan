# -*- coding: utf-8 -*-
"""Deep page: Drizzle ORM."""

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
     {
      'name': 'The schema is TypeScript: pgTable and columns',
      'body': "Tables are declared with pgTable, columns with a type function, and the primary key, indexes and constraints are declared alongside. That object is both the migration source and the type source, so there is one place a column is defined. Column types map to SQL types explicitly: integer, text, timestamp with time zone, jsonb. Worked example: `createdAt: timestamp('created_at', { withTimezone: true }).notNull().defaultNow()` produces a `timestamptz not null default now()` column, and the same declaration makes the select type a `Date` and the insert type optional, so the TypeScript and the DDL cannot disagree. Constraints are part of the declaration, which means a unique index you forgot in the migration is also missing from the schema, and the two cannot drift. The mistake is a schema declared without the indexes the queries need, because Drizzle generates exactly what you wrote: a foreign key without an index on the child column is a missing index, and nothing warns you until a production query plans a sequential scan.",
      'lang': 'typescript',
      'code': '''import { pgTable, uuid, text, timestamp, integer, uniqueIndex, index } from "drizzle-orm/pg-core";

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
}));''',
     },
     {
      'name': 'Types that come from the schema, not beside it',
      'body': 'Every table exports inferred types: the select type is what a row looks like, the insert type is what you may pass in, and optional columns become optional only there. That distinction is the useful part, because a column with a default is optional on insert and always present on select. Worked example: `InferSelectModel<typeof orders>` has `createdAt: Date` and `InferInsertModel<typeof orders>` has `createdAt?: Date`, so a handler that reads a row cannot forget a field that the database always fills, and a handler that inserts one is not forced to pass a value the default provides. Deriving types this way means a migration that adds a column updates every consumer at compile time, instead of at the first request that touches it. The mistake is a hand-written interface beside the table, which is a second definition that compiles happily while the database and the type drift apart, and the drift shows up as `undefined` in a template rather than as a build error.',
      'lang': 'typescript',
      'code': '''import type { InferSelectModel, InferInsertModel } from "drizzle-orm";
import { users, orders } from "./schema";

export type User = InferSelectModel<typeof users>;        // id, email, name, createdAt
export type NewUser = InferInsertModel<typeof users>;     // id and createdAt optional

// A function that only needs a few columns asks for exactly those:
type OrderSummary = Pick<InferSelectModel<typeof orders>, "id" | "totalCents">;

function formatTotal(o: OrderSummary) {
  return (o.totalCents / 100).toFixed(2);
}''',
     },
     {
      'name': 'Queries that look like the SQL they become',
      'body': 'select, from, where, innerJoin, orderBy, limit: the builder mirrors SQL, and the result is typed from the columns you asked for. Because the shape is explicit, you can see the join in review and know how many round trips a request makes. Worked example: `db.select({ id: orders.id, total: orders.totalCents }).from(orders).where(and(eq(orders.customerId, id), gte(orders.createdAt, since))).orderBy(desc(orders.createdAt)).limit(50)` is one statement, and the result type is exactly those two fields, so a change to the select list is a compile error at every use. Two habits matter: select only the columns you need, since select() with no argument returns everything, and put the filter in the where clause rather than filtering in JavaScript after the fetch. The mistakes are a filter in JavaScript, which pulls the table into memory, and a loop that queries per row, which is the N+1 that the builder makes easy to write and just as easy to avoid with an `inArray` filter.',
      'lang': 'typescript',
      'code': '''import { eq, gte, desc, and, sql } from "drizzle-orm";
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
q.toSQL();   // { sql: 'select count(*) from "orders"', params: [] }''',
     },
     {
      'name': 'Relations and the relational query API',
      'body': 'Relations are declared separately from the tables, as a description of how they connect, and the relational query API uses them to fetch a tree in one query with with clauses. That is eager loading you asked for explicitly, which is the point: nothing loads behind your back. Worked example: `db.query.orders.findMany({ where: eq(orders.customerId, id), with: { items: true } })` builds one query with a lateral join for the items, so ten orders cost one round trip rather than eleven, and the result type includes `items` because the relation is declared. The relations declaration does not create foreign keys; those are on the table. Getting both right matters, because a relation without a foreign key produces a join the database cannot index for you. The mistake is calling the plain query builder in a loop with `with` absent, which is the N+1 again, and the related one is a deep `with` tree that silently fetches half the database for one screen.',
      'lang': 'typescript',
      'code': '''import { relations } from "drizzle-orm";

export const usersRelations = relations(users, ({ many }) => ({ orders: many(orders) }));
export const ordersRelations = relations(orders, ({ one }) => ({
  user: one(users, { fields: [orders.userId], references: [users.id] }),
}));

// One query, one tree: the user and their last five orders
const result = await db.query.users.findFirst({
  where: eq(users.email, email),
  with: { orders: { orderBy: desc(orders.placedAt), limit: 5 } },
});''',
     },
     {
      'name': 'Migrations with drizzle-kit',
      'body': 'drizzle-kit compares the schema to the last snapshot and writes a SQL migration file, which you read, edit and commit. That is the whole model: the SQL is an artefact in the repo, not something generated at boot. Because the files are plain SQL you can add a data backfill, a concurrent index or a lock-aware rewrite that the generator would not produce. Worked example: renaming a column produces a drop plus an add, which loses the data; the fix is to edit the generated file into `alter table orders rename column old to new`, and the same file gets a `create index concurrently` line that the generator writes as a plain `create index`. The failure mode to watch is exactly that drop-and-recreate on a rename. A second one is a migration that locks a large table for a rewrite; on a busy database that belongs in a separate deploy with a concurrent index build, not in the same file as a schema change nobody thought twice about. The mistake is running the generator against production and trusting the diff.',
      'lang': 'bash',
      'code': '''# generate a migration from the schema diff, then read it before committing
npx drizzle-kit generate

# apply pending migrations in a deploy step, never at request time
npx drizzle-kit migrate

# a generated file you must review: a rename becomes drop + add
# ALTER TABLE "users" DROP COLUMN "name";  ALTER TABLE "users" ADD COLUMN "full_name" text;
# edit it to: ALTER TABLE "users" RENAME COLUMN "name" TO "full_name";''',
     },
     {
      'name': 'Transactions and the unit of work',
      'body': "A transaction is a callback that receives a handle, and every query inside it uses that handle rather than the global db. That is the difference between a real transaction and three statements that happen to be adjacent: a query that uses the outer client runs on a different connection, outside the transaction, and will not roll back with it. Worked example: `db.transaction(async (tx) => { const [o] = await tx.insert(orders).values(...).returning(); await tx.insert(orderItems).values(...); await tx.update(stock)... })` is atomic, and the same three calls written with `db` inside the callback commit independently, so a failure after the first leaves an order with no items. Nested transactions become savepoints. Keep the callback short, because it holds a connection and a lock for as long as it runs, which is why an external HTTP call inside the callback is a lock held for someone else's timeout. The mistake is catching an error inside the callback and returning normally, which commits the half-written unit of work.",
      'lang': 'typescript',
      'code': '''await db.transaction(async (tx) => {
  const [order] = await tx.insert(orders)
    .values({ userId, totalCents })
    .returning({ id: orders.id });

  // Must use tx, not db: db would run outside this transaction.
  await tx.update(stock).set({ reserved: sql`${stock.reserved} + 1` }).where(eq(stock.sku, sku));
  return order.id;
});   // commit on return, rollback on throw''',
     },
     {
      'name': 'Raw SQL, prepared statements and parameters',
      'body': "The sql template tag interpolates values as bound parameters, so a value can never become part of the statement text. That is the safe path for the queries the builder cannot express, and it keeps the types when you annotate the result. Worked example: `db.execute(sql`select * from orders where customer_id = ${customerId} and created_at > ${since}`)` sends two parameters, and the same query written as `sql.raw('... where customer_id = ' + customerId)` is an injection hole that no amount of escaping in application code fixes. The unsafe path is sql.raw with string concatenation, which is exactly the injection hole the rest of the library avoids. Prepared statements are the other half: a query you run often can be prepared once and executed with new parameters, which saves planning time on a busy endpoint, at the cost of a prepared statement name per connection. The mistake is building an `in` list by joining ids into the string, when the tag takes an array through `inArray` or a `sql.join` of placeholders.",
      'lang': 'typescript',
      'code': '''import { sql } from "drizzle-orm";

// Safe: the value is a bound parameter
const rows = await db.execute(sql`
  select id, total_cents from orders
  where placed_at > ${since} and total_cents > ${minCents}
`);

// Prepared once, executed many times
const byEmail = db.select().from(users).where(eq(users.email, sql.placeholder("email"))).prepare("by_email");
await byEmail.execute({ email: "a@example.com" });

// Unsafe: never build a statement from user input
// db.execute(sql.raw(`select * from orders where id = '${id}'`));''',
     },
     {
      'name': 'Connecting: drivers, pooling and serverless',
      'body': 'Drizzle wraps a driver rather than replacing it, so the connection story is the driver you chose: node-postgres with a pool for a long-lived server, a serverless driver over HTTP for an edge runtime, and a different import path for each. The pool size is the setting that decides whether a busy service queues or falls over, and in a serverless environment the right answer is usually a pooler in front of the database, not a bigger pool per function. Worked example: a service with ten instances and a pool of twenty opens two hundred connections, which is past the default Postgres limit of a hundred, so the tenth instance fails to connect and the restart loop makes it worse; the same service with a pool of five and a pooler in front sits at fifty connections and queues in the pooler, where the wait is visible. The ORM does not change any of that, and pretending it does is how connection exhaustion happens. The mistake is a bigger pool per instance as the fix for connection errors, which is the opposite of the fix.',
      'lang': 'typescript',
      'code': '''// Long-lived server: one pool for the process
import { Pool } from "pg";
import { drizzle } from "drizzle-orm/node-postgres";
const pool = new Pool({ connectionString: process.env.DATABASE_URL, max: 10 });
export const db = drizzle(pool, { schema });

// Serverless or edge: an HTTP driver, no pool per invocation
// import { drizzle } from "drizzle-orm/neon-http";
// export const db = drizzle(process.env.DATABASE_URL!);''',
     },
     {
      'name': 'Validation at boundaries with zod',
      'body': 'Drizzle types exist at compile time, and every value that arrives over the network is unknown at runtime, so the boundary between them needs a runtime check or the type is a lie. The shape that works is one schema per boundary: a zod object parses the request body, and the parsed value is what you pass to the insert, so the database type and the runtime check cannot disagree about what a field is. The two integrations worth knowing: `drizzle-zod` generates a schema from a table for the common case, and hand-written schemas for anything the API does not expose one-to-one, which is most things. The details that matter are coercion (`z.coerce.number()` for a query string, which is always a string), `.strict()` so an unexpected field is an error rather than silently ignored, and parsing the response too when the client is TypeScript, because a wrong shape from the server is otherwise a runtime surprise deep in a component. Worked example: a `price` field sent as a string passes a TypeScript type assertion and fails at insert with a database error nobody can trace to the form; the same request through `z.coerce.number().positive()` fails at the boundary with a field name and a message. The mistake is validating in the handler after the insert, or trusting a `as` cast, which is a promise to the compiler and nothing to the runtime.',
      'code': '''import { z } from "zod";
import { createInsertSchema } from "drizzle-zod";
import { orders } from "./schema";

// generated from the table for the straightforward case
const baseInsert = createInsertSchema(orders, {
  totalCents: z.number().int().positive(),
  customerId: z.string().uuid(),
});

// the API contract, narrower than the table: no id, no createdAt, strict so an
// unexpected field is an error rather than silently dropped
const createOrder = baseInsert
  .pick({ customerId: true, totalCents: true, currency: true })
  .extend({
    currency: z.enum(["INR", "USD", "EUR"]),
    note: z.string().max(500).optional(),
  })
  .strict();

type CreateOrder = z.infer<typeof createOrder>;

export async function handle(req: Request) {
  const body = await req.json().catch(() => null);
  const parsed = createOrder.safeParse(body);
  if (!parsed.success) {
    return Response.json(
      { error: "invalid_request", issues: parsed.error.issues },
      { status: 422 },
    );
  }
  // parsed.data is now a real CreateOrder, not an assertion
  const row: CreateOrder = parsed.data;
  await db.insert(orders).values({
    customerId: row.customerId,
    totalCents: row.totalCents,
    currency: row.currency,
  });
  return Response.json({ ok: true }, { status: 201 });
}

// query strings are always strings: coerce, do not cast
const listQuery = z.object({
  limit: z.coerce.number().int().min(1).max(200).default(50),
  cursor: z.string().optional(),
});

// the mistake: `req.body as CreateOrder`, which is a promise to the compiler and
// nothing to the runtime, and validating after the insert instead of before.''',
      'lang': 'typescript',
     },
     {
      'name': 'Seeding and fixtures',
      'body': "A seed is data the application needs to function, and a fixture is data a test needs to be meaningful; mixing them is why test data ends up in production or production reference data ends up missing in tests. A seed should be idempotent, so running it twice leaves the same state: an insert with `onConflictDoNothing` on a stable natural key, or a check before write, rather than a plain insert that duplicates on the second run. It should live in the repository as code, so a new environment is reproducible, and it should be separated by environment: reference data such as currencies and plans everywhere, demo data only in development. Fixtures belong in the test suite, built per test so one test cannot depend on another's rows, and they should be inserted through the same schema the application uses so a change to a column breaks the fixture at compile time. Worked example: a seed of 40 currencies with `onConflictDoNothing` runs on every deploy and is a no-op after the first; a seed of demo orders without a natural key duplicates every deploy until a customer sees the same fake order four times in a list. The mistake is a seed that truncates tables, which is fine in development and a catastrophe pointed at the wrong environment.",
      'code': '''import { db } from "./client";
import { currencies, plans } from "./schema";

// reference data: idempotent, keyed on a stable natural key, safe to run on
// every deploy
export async function seedReference() {
  await db
    .insert(currencies)
    .values([
      { code: "INR", name: "Indian rupee", minorUnits: 2 },
      { code: "USD", name: "US dollar", minorUnits: 2 },
      { code: "JPY", name: "Japanese yen", minorUnits: 0 },
    ])
    .onConflictDoNothing({ target: currencies.code });   // second run is a no-op

  await db
    .insert(plans)
    .values([
      { code: "free", monthlyCents: 0 },
      { code: "pro", monthlyCents: 99900 },
    ])
    .onConflictDoUpdate({
      target: plans.code,
      set: { monthlyCents: sql`excluded.monthly_cents` },   // prices may change
    });
}

// demo data: development only, and never with a truncate that could point at
// the wrong database
export async function seedDemo() {
  if (process.env.NODE_ENV === "production") {
    throw new Error("seedDemo must never run in production");
  }
  await db
    .insert(customers)
    .values({ id: "11111111-1111-1111-1111-111111111111", email: "demo@example.com" })
    .onConflictDoNothing({ target: customers.id });
}

// the mistake: a plain insert for reference data, which duplicates on every
// deploy, and a truncate in a seed script that gets run against production.''',
      'lang': 'typescript',
     },
     {
      'name': 'Testing with a real database',
      'body': "A mocked database tests your mock, not your SQL, and the failures that matter in an ORM layer are the ones a mock cannot show: a wrong join, a constraint you forgot, a transaction that does not roll back, a type the driver converts differently from what you assumed. The practical shape is a real Postgres per test run, either a container the suite starts or a template database it copies, and a transaction rolled back after each test so tests do not see each other's rows. Two mechanics make that fast enough to run on every commit: create the schema once per run and copy it per test with `create database x template y`, rather than running migrations for every test; and wrap each test in a transaction that is rolled back, which is a begin and a rollback rather than a truncate of every table. The tests that need a committed transaction, such as one that asserts a rollback, opt out and clean up explicitly. Worked example: a test that inserts an order with a duplicate id passes against a mock and fails against Postgres with a unique violation, which is the constraint the production code was relying on. The mistake is a suite that mocks the query builder, which is the one layer where the SQL is the thing worth testing.",
      'code': '''import { afterAll, beforeEach, expect, test } from "vitest";
import { sql } from "drizzle-orm";
import { drizzle } from "drizzle-orm/node-postgres";
import { Pool } from "pg";
import { orders } from "./schema";

const pool = new Pool({ connectionString: process.env.TEST_DATABASE_URL });
const db = drizzle(pool);

// one transaction per test, rolled back afterwards: tests cannot see each other
let tx;
beforeEach(async () => {
  await db.execute(sql`begin`);
  tx = db;
});
afterAll(async () => {
  await db.execute(sql`rollback`);
  await pool.end();
});

test("a duplicate order id is rejected by the constraint, not by code", async () => {
  await tx.insert(orders).values({ id: "o_1", customerId: "c_1", totalCents: 100 });
  await expect(
    tx.insert(orders).values({ id: "o_1", customerId: "c_1", totalCents: 100 }),
  ).rejects.toThrow(/duplicate key/);
});

test("the transaction helper rolls back on a failure", async () => {
  // this one needs a real commit boundary, so it uses its own transaction
  await expect(
    db.transaction(async (t) => {
      await t.insert(orders).values({ id: "o_2", customerId: "c_1", totalCents: 100 });
      throw new Error("boom");
    }),
  ).rejects.toThrow("boom");

  const rows = await db.select().from(orders).where(sql`id = 'o_2'`);
  expect(rows).toHaveLength(0);            // the insert did not survive
});

// what a mock cannot catch: the duplicate key above, a wrong join, a type the
// driver converts differently, and a rollback that does not roll back.
// the schema is created once per run (migrations), and each test pays only a
// begin and a rollback rather than a truncate of every table.''',
      'lang': 'typescript',
     },
    ],
    'worked': [
     {
      'title': 'One query instead of eleven',
      'problem': 'An account page shows a user, their last five orders and the item count per order. The first version fetched the user, then looped over orders, then counted items per order: eleven round trips for one page.',
      'steps': [
       {
        'text': 'Write the shape you want in one select with a join and an aggregate.',
        'code': '''const rows = await db.select({
  orderId: orders.id, placedAt: orders.placedAt, total: orders.totalCents,
  itemCount: sql<number>`count(${items.id})`.mapWith(Number),
})
.from(orders)
.leftJoin(items, eq(items.orderId, orders.id))
.where(eq(orders.userId, userId))
.groupBy(orders.id, orders.placedAt, orders.totalCents)
.orderBy(desc(orders.placedAt))
.limit(5);''',
       },
       {
        'text': 'Check the SQL the builder produced, not just the result.',
        'code': 'q.toSQL()   // one statement, one round trip, group by on the order id',
       },
       {
        'text': 'Add the index the query needs, in the schema so it lands in a migration.',
        'code': 'index("orders_user_placed_idx").on(t.userId, t.placedAt)',
       },
       {
        'text': 'Measure the page again and record the query count.',
        'code': '''// before: 11 queries, 240 ms
// after:  1 query, 9 ms''',
       },
      ],
      'final': 'One query, one index, and a number you can quote. The join is visible in review, which is the whole reason to use a builder that looks like SQL.',
     },
     {
      'title': 'Renaming a column without losing data',
      'problem': 'A column called name has to become full_name. The generated migration drops the old column and adds a new one, which would delete every value.',
      'steps': [
       {
        'text': 'Change the schema and generate the migration.',
        'code': 'npx drizzle-kit generate   // emits DROP COLUMN "name"; ADD COLUMN "full_name" text;',
       },
       {
        'text': 'Read it, and replace the drop and add with a rename.',
        'code': 'ALTER TABLE "users" RENAME COLUMN "name" TO "full_name";',
       },
       {
        'text': 'Deploy in two steps if the old code is still running: add, backfill, then remove.',
        'code': '''ALTER TABLE "users" ADD COLUMN "full_name" text;
UPDATE "users" SET "full_name" = "name" WHERE "full_name" IS NULL;''',
       },
       {
        'text': 'Verify the data survived, and that the types changed with it.',
        'code': 'select count(*) from users where full_name is null;   -- 0',
       },
      ],
      'final': 'A rename edited by hand, deployed in a compatible order, and verified with a count. The generated file is a draft; the migration you commit is the one you read.',
     },
     {
      'title': 'A transaction that actually holds together',
      'problem': 'Placing an order creates the order row, decrements stock and writes an audit row. When the audit write failed, the order and the stock change stayed, because the three statements ran on different connections.',
      'steps': [
       {
        'text': 'Wrap the work in a transaction callback.',
        'code': 'await db.transaction(async (tx) => { /* all three writes */ });',
       },
       {
        'text': 'Use the tx handle for every statement inside it.',
        'code': '''await tx.insert(orders).values({ ... });
await tx.update(stock).set({ reserved: sql`${stock.reserved} + 1` });
await tx.insert(audit).values({ ... });''',
       },
       {
        'text': 'Test the failure path: throw inside the callback and assert nothing was written.',
        'code': '''await expect(db.transaction(async (tx) => { await tx.insert(orders)...; throw new Error("x"); })).rejects;
// then: select count(*) from orders -- unchanged''',
       },
       {
        'text': 'Keep the callback short: no network calls, no waiting on a user.',
        'code': '// a payment call inside the callback holds a lock for its full latency',
       },
      ],
      'final': 'One handle, one connection, one commit. The failure test is what proves it, because a transaction that only works when nothing fails is not a transaction.',
     },
     {
      'title': 'Search that stays fast as the table grows',
      'problem': 'An admin list filters by status and searches by email prefix, sorted by created date. It is fine at ten thousand rows and unusable at two million.',
      'steps': [
       {
        'text': 'Write the filter and the sort in SQL, not in JavaScript.',
        'code': '''where(and(eq(users.status, status), ilike(users.email, `${prefix}%`)))
.orderBy(desc(users.createdAt)).limit(50)''',
       },
       {
        'text': 'Add the index that matches the filter and the sort together.',
        'code': 'index("users_status_created_idx").on(t.status, t.createdAt)',
       },
       {
        'text': 'For the prefix search, use the index-friendly operator and check the plan.',
        'code': '''-- EXPLAIN: Index Scan using users_status_created_idx
-- not: Seq Scan on users''',
       },
       {
        'text': 'Prepare the statement, since it runs on every admin page load.',
        'code': 'const list = db.select().from(users).where(...).prepare("admin_list");',
       },
      ],
      'final': 'A filter and sort the index can serve, a prefix match that uses it, and a prepared statement. The plan is the evidence, not the response time on a developer machine.',
     },
     {
      'title': 'An upsert that does not lose a concurrent write',
      'problem': 'A nightly sync inserts or updates a customer from an upstream system. Two sync runs overlap, and the second overwrites a field an operator corrected by hand ten minutes earlier.',
      'steps': [
       {
        'text': 'Write the upsert as one statement with a conflict clause, not select-then-insert.',
        'code': '''await db.insert(customers).values(row)
  .onConflictDoUpdate({ target: customers.externalId,
    set: { name: row.name, syncedAt: new Date() } });''',
       },
       {
        'text': 'Only update the fields the sync owns, so hand-edited fields are untouched.',
        'code': 'set: { name: sql`excluded.name`, syncedAt: sql`excluded.synced_at` }   // not the whole row',
       },
       {
        'text': 'Add a unique index on the external id, because the conflict clause needs a target to work.',
        'code': 'uniqueIndex("customers_external_id_unique").on(t.externalId)',
       },
       {
        'text': 'Test the overlap: run the same upsert twice and assert one row and one value.',
        'code': "select count(*) from customers where external_id = 'c-991';   -- 1",
       },
      ],
      'final': 'One statement, a conflict target, and a set clause that names the columns the sync owns. Overlapping runs become idempotent instead of a race that quietly reverts an operator edit.',
     },
    ],
    'mistakes': [
     {
      'title': 'Using db inside a transaction',
      'wrong': '''await db.transaction(async (tx) => {
  await tx.insert(orders).values(o);
  await db.update(stock).set({ reserved: 1 });   // different connection
});''',
      'right': '''await db.transaction(async (tx) => {
  await tx.insert(orders).values(o);
  await tx.update(stock).set({ reserved: 1 });   // same transaction
});''',
      'why': 'The second statement runs outside the transaction on another pooled connection, so it commits on its own and does not roll back. You catch it by throwing inside the callback in a test and asserting the stock did not change.',
     },
     {
      'title': 'Selecting every column and using three',
      'wrong': 'const rows = await db.select().from(orders);   // whole rows, wide table',
      'right': 'const rows = await db.select({ id: orders.id, total: orders.totalCents }).from(orders);',
      'why': 'A select-all on a wide table moves every column over the wire, including JSON blobs and text you never render, and it defeats a covering index. You catch it in payload size and in a query that is slow despite a good index.',
     },
     {
      'title': 'Filtering in JavaScript after the fetch',
      'wrong': '''const all = await db.select().from(users);
const admins = all.filter((u) => u.role === "admin");''',
      'right': 'const admins = await db.select().from(users).where(eq(users.role, "admin"));',
      'why': 'Fetching everything and filtering in memory moves the whole table to the app and makes memory the limit instead of the index. You catch it as a response that gets slower with row count while the query itself looks trivial.',
     },
     {
      'title': 'Trusting a generated migration',
      'wrong': 'npx drizzle-kit generate && npx drizzle-kit migrate   // in one deploy step',
      'right': 'generate, read the SQL, edit renames and data steps, commit, then migrate',
      'why': 'The generator infers a drop and an add where you meant a rename, and applying it without reading deletes the data. You catch it in review, which is why the SQL file is in the diff: a migration nobody read is a schema change nobody approved.',
     },
     {
      'title': 'Building SQL from strings',
      'wrong': "db.execute(sql.raw(`select * from orders where id = '${id}'`));",
      'right': 'db.execute(sql`select * from orders where id = ${id}`);',
      'why': 'Concatenation makes the value part of the statement, so a crafted id changes the query. You catch it in review and with a lint rule that bans sql.raw outside a small allowlist.',
     },
    ],
    'interview': [
     {
      'q': 'What does Drizzle do that a query builder without types does not?',
      'a': 'It derives the result type from the schema and the columns you selected, so a rename is a compile error rather than a runtime surprise, and the migration comes from the same declaration. The builder itself is a thin layer: the SQL is still visible, and toSQL() shows exactly what will run.',
     },
     {
      'q': 'How do migrations work, and where does it go wrong?',
      'a': 'drizzle-kit diffs the schema against the last snapshot and writes a SQL file you commit and apply in a deploy step. It goes wrong when the diff cannot know intent: a rename looks like a drop plus an add, so the generated file must be read and edited. Because the files are plain SQL, data backfills and concurrent index builds belong in them too.',
     },
     {
      'q': 'Explain the relational query API and when you would not use it.',
      'a': 'It uses declared relations to fetch a nested tree in one query with with clauses, which is explicit eager loading. You would not use it when the shape is a report with aggregates and grouping, where a hand-written select with groupBy is clearer, or when you need a query the API cannot express, where the sql template tag is the honest tool.',
     },
     {
      'q': 'How do you prevent N+1 queries in a codebase like this?',
      'a': 'By making the round trips visible: a query counter per request in development, and a rule that a list endpoint issues one query. In Drizzle that usually means one select with a join or a relational query with with, rather than a map over ids. The failure is easy to introduce because each individual query looks cheap.',
     },
     {
      'q': 'What is the risk of a long transaction callback?',
      'a': 'It holds a connection and whatever locks the statements took, so latency inside the callback becomes contention for everyone else, and a pool of ten connections can be exhausted by ten slow transactions. Keep network calls out of it, and do the slow part before or after the transaction.',
     },
     {
      'q': 'How would you design pagination for a large table?',
      'a': 'Keyset pagination on an indexed column pair, not offset, because offset makes the database count rows it throws away. In Drizzle that is a where clause comparing the last seen (createdAt, id) pair, with an index on exactly those columns in that order, and a limit. Offset is acceptable only for small, bounded result sets.',
     },
     {
      'q': 'When do you drop to raw SQL?',
      'a': 'When the query needs something the builder does not express: a window function, a lateral join, an upsert with a complex conflict clause, a recursive CTE. Use the sql template tag so values stay bound parameters and annotate the result type, and keep those queries in one module so they are easy to find and test.',
     },
     {
      'q': 'How do you handle connection pooling in a serverless deployment?',
      'a': 'Not with a pool per function instance, which multiplies connections by concurrency. Use an HTTP-based driver where the provider offers one, or a pooler in front of the database that multiplexes connections, and keep the function concurrency in mind when sizing it. The ORM is not involved in that decision, which is why it has to be made deliberately.',
     },
     {
      'q': 'What is the difference between a relation and a foreign key here?',
      'a': 'The foreign key is a database constraint declared on the column, and it is what protects integrity. The relation is a description used by the query API to build joins. You need both: a relation without the key gives you queries that join on unindexed, unenforced columns, and a key without the relation means writing the join by hand.',
     },
     {
      'q': 'How do you test code that uses Drizzle?',
      'a': 'Against a real database, ideally a container per test run, with migrations applied and each test in a transaction that rolls back. Mocking the query builder tests your mocks; the interesting bugs are in the SQL, the constraints and the transaction boundaries, and none of those exist in a mock.',
     },
     {
      'q': 'Where do zod schemas belong relative to Drizzle types?',
      'a': 'At the boundary: Drizzle types are compile-time, and a request body is unknown at runtime, so a zod schema parses it and the parsed value is what goes to the insert. Generate from the table with drizzle-zod for the simple cases, hand-write the rest, use coerce for query strings, and strict so an unexpected field is an error rather than silently dropped.',
     },
     {
      'q': 'What makes a seed safe to run on every deploy?',
      'a': 'Idempotence on a stable natural key: onConflictDoNothing for reference data and onConflictDoUpdate where a value may change. It lives in the repo as code, reference data and demo data are separated, and there is no truncate in it, because a truncate in a seed script is one wrong environment away from an outage.',
     },
     {
      'q': 'Why test against a real Postgres rather than a mocked database?',
      'a': 'Because the failures that matter in an ORM layer are SQL: a wrong join, a missing constraint, a rollback that does not roll back, a type the driver converts differently. A real database with a transaction rolled back per test is fast enough, and a schema created once per run keeps it that way.',
     },
    ],
    'practice': [
     {
      'task': 'Model a multi-tenant table with a composite index that serves the main list query, and prove the plan uses it.',
      'good': 'A tenant_id column on every table, with indexes that start with it so a tenant-scoped query never scans across tenants. The list query filters tenant, filters status, orders by created_at: the index is (tenant_id, status, created_at) in that order. The proof is EXPLAIN showing an index scan rather than a sequential scan, and a row estimate that matches the filter.',
     },
     {
      'task': 'A generated migration would drop a column that is still read by the running deploy. What do you do?',
      'good': 'Split it: first deploy adds the new column and backfills, the code writes both and reads the new one, then a later deploy removes the old column once no code reads it. The generated SQL is edited to do the safe half, and the migration is reviewed in the pull request like any other risky change.',
     },
     {
      'task': 'Design the data layer for an endpoint that must create an order and reserve stock atomically, and be safe to retry.',
      'good': 'One transaction with the order insert, the stock update guarded by a condition on available quantity, and an idempotency key unique index so a retry with the same key returns the first result rather than creating a second order. The test throws after the stock update to prove the rollback, and runs the same request twice to prove the retry.',
     },
    ],
    'next': [
     [
      'PostgreSQL',
      '/#/skill/postgresql',
     ],
     [
      'Prisma',
      '/#/skill/prisma',
     ],
     [
      'Next.js',
      '/#/skill/nextjs',
     ],
     [
      'Query optimization',
      '/#/skill/query-optimization',
     ],
    ],
}
