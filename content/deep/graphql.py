from diagrams import chain, steps

PAGE = {
  'title': 'GraphQL',
  'standfirst': 'GraphQL lets the client ask for exactly the fields it needs from one endpoint, and in exchange the server has to answer questions it did not write in advance. Learn the schema, the resolver, the batching problem, the pagination pattern, per-field authorization, and the limits that keep a public graph from melting.',
  'what': {
    'plain': 'GraphQL is a query language and a runtime for APIs, plus a specification that both sides implement. The server publishes a typed schema: object types, fields, arguments, enums, interfaces, and unions. A client sends one document naming the fields it wants, along the relationships it wants to traverse, and the server returns a JSON object shaped exactly like the request. There is one endpoint, usually POST /graphql, and the operation name and variables travel in the body. That shifts power toward the client: one mobile screen can fetch an order, its lines, and the customer name in a single round trip instead of four, and a new screen usually needs no server change at all. It also shifts cost toward the server, because a client can ask for something enormous, deeply nested, or expensive, and the server has to decide what to allow before it executes anything.',
    'picture': 'A storefront app renders an order screen and sends one document asking for order(id) with its status, total, three lines with product names, and the shipping address. The server parses the document, validates it against the schema, walks the query tree, and calls a resolver for each field. The order resolver loads the order; the lines resolver batches every order id in the request into one database query; the product name resolver batches again. One HTTP request, four SQL queries instead of forty, and a response with no fields the screen does not use.',
    'aside': 'One endpoint is not one query. A GraphQL server is a query planner, and every field is a chance to run a database call by accident.',
  },
  'why': {
    'problem': 'REST endpoints are shaped by the server, so every screen either over-fetches or makes several round trips. A mobile order screen that needs an order, its lines, and the customer name becomes three requests and a client-side join, which is slow on a train and awkward to cache. The usual workaround is a bespoke endpoint per screen, and after a year the API has forty endpoints that mostly duplicate each other. GraphQL removes the duplication by letting the client compose the response, at the cost of a server that must handle arbitrary shapes safely.',
    'before': 'Teams tried sparse fieldsets on REST (?fields=id,name,lines.product.name), which works for one level and becomes a query language the moment you need relationships. They tried BFF layers, one backend per frontend, which duplicated logic and drifted. They tried API gateways that joined several REST calls, which moved the join into a service that then needed its own contract. GraphQL formalises the join: a typed graph, one endpoint, and a client-side document. The trade is real, and it is the reason GraphQL is popular for product surfaces with many clients and a poor fit for simple CRUD or file transfer.',
    'aside': 'If every client needs the same fields, a REST endpoint is simpler. GraphQL pays off when clients differ.',
  },
  'concepts': [
    {
      'name': 'The schema is the contract',
      'body': r"""The schema is the single source of truth: types, fields, nullability, arguments, and the operations a client can run. It is written in the Schema Definition Language, checked at startup, and introspectable, which is why tooling can autocomplete queries and generate typed clients. Nullability is the most consequential decision in the file. A field marked non-null (String!) promises a value; if a resolver returns null for it, the error propagates up to the nearest nullable parent, which can null out an entire object. Marking everything non-null feels tidy until one legacy row is missing an email and a whole screen disappears. Design the graph around how clients traverse it, not around database tables: an Order type exposes the fields a screen needs, and a resolver decides where they come from. Deprecate fields with the @deprecated directive and a reason instead of deleting them, and treat a field removal as a breaking change exactly like a REST field removal.""",
      'code': r"""type Order {
  id: ID!
  status: OrderStatus!
  totalCents: Int!
  currency: String!
  lines: [OrderLine!]!
  customer: Customer
  placedAt: DateTime!
  legacyTotal: String @deprecated(reason: "Use totalCents and currency")
}

enum OrderStatus { PENDING PAID SHIPPED CANCELLED }

type Query {
  order(id: ID!): Order
  orders(first: Int = 20, after: String, status: OrderStatus): OrderConnection!
}""",
      'lang': 'graphql',
    },
    {
      'name': 'Queries, fields, and resolvers',
      'body': r"""A query document is a tree of fields, and the executor resolves it top-down: it calls the resolver for order, then for each field inside the selection, then for the fields of the objects those return. A resolver is a function with four arguments: the parent object, the arguments for that field, the context shared across the request, and the info object describing the selection. Most fields need no resolver at all, because the default resolver reads a property with the same name. Write resolvers only where data has to be fetched, computed, or authorized. The context carries the authenticated user, the request id, and the loaders, and it is created once per request, never per field. Keep resolvers small: a resolver that knows about three services and a cache is a resolver nobody can test. Put the work in a domain function, and let the resolver translate arguments and return values. Errors thrown in a resolver become entries in the response's errors array with a path to the field, so a partial response is normal and clients must handle it.""",
      'code': r"""const resolvers = {
  Query: {
    order: async (_parent, { id }, ctx) => ctx.orders.byId(id),
    orders: async (_parent, args, ctx) => ctx.orders.page(args),
  },
  Order: {
    lines: (order, _args, ctx) => ctx.loaders.linesByOrder.load(order.id),
    customer: (order, _args, ctx) => ctx.loaders.customerById.load(order.customerId),
    totalCents: (order) => order.totalCents,
  },
};""",
      'lang': 'js',
    },
    {
      'name': 'Variables, fragments, and directives',
      'body': r"""Variables keep values out of the query text, which matters for two reasons: the server can cache and allowlist the document itself, and values cannot be injected into the query string. Declare them with types, including the default, and pass them separately. Fragments name a reusable selection set, so three screens that need the same order fields share one definition instead of drifting. Inline fragments and the ... on Type syntax let a query select different fields for the concrete types behind an interface or a union. Directives change how a field is executed: @include(if:) and @skip(if:) let a client request a field conditionally without building a second document, and @deprecated is a schema directive. Client-side tooling adds more, but the server only understands the ones it declares, so a document that relies on an unknown directive fails validation. Fragments are also where query cost hides: a fragment used six times in a document multiplies the work six times, which is why cost analysis counts expanded fields, not text.""",
      'code': r"""query OrderScreen($id: ID!, $withCustomer: Boolean = false) {
  order(id: $id) {
    ...OrderFields
    customer @include(if: $withCustomer) { ...CustomerFields }
  }
}

fragment OrderFields on Order { id status totalCents currency placedAt }
fragment CustomerFields on Customer { id name email }""",
      'lang': 'graphql',
    },
    {
      'name': 'Mutations and input types',
      'body': r"""A mutation is a top-level field that changes state, and the spec executes top-level mutation fields serially, in the order written, so a client can rely on sequence. Each mutation takes one input object rather than a long argument list, which makes the contract evolvable: adding an optional field to the input does not change the signature. Return a payload type rather than a bare boolean, so the client gets the created or updated object plus any domain errors it needs to render. Model failures that are part of normal business flow, such as a card decline or a duplicate email, as fields in the payload instead of thrown errors, because a thrown error lands in the global errors array without a type the client can branch on. Reserve thrown errors for unexpected failures. Mutations are the place to be strict about idempotency: a client that retries placeOrder with the same idempotency key should get the same order, not a second one.""",
      'code': r"""input PlaceOrderInput {
  idempotencyKey: String!
  lines: [OrderLineInput!]!
  shippingAddressId: ID!
}

type PlaceOrderPayload {
  order: Order
  userErrors: [UserError!]!
}

type UserError { field: String, code: String!, message: String! }

type Mutation {
  placeOrder(input: PlaceOrderInput!): PlaceOrderPayload!
}""",
      'lang': 'graphql',
    },
    {
      'name': 'N+1 queries and DataLoader',
      'body': r"""The classic GraphQL performance bug: a list of twenty orders, each with a customer field, produces one query for the list and twenty for the customers. Nothing in the query document looks expensive, and the client cannot see the database. The fix is batching per request: a loader collects the ids requested during one tick of the event loop, issues a single query with an IN clause, and hands each caller its slice of the result. DataLoader is the common implementation; the pattern matters more than the library. Loaders live in the request context, never in a module-level singleton, or one user's request will read another user's cached rows. Cache within the request by default and disable cross-request caching unless you can key it by user and permission. Watch for the second-order version of the same bug: a resolver that calls a loader in a loop with await inside the loop defeats batching entirely, because each await yields before the next id is added.""",
      'code': r"""const loaders = {
  customerById: new DataLoader(async (ids) => {
    const rows = await db.query('SELECT * FROM customers WHERE id = ANY($1)', [ids]);
    const byId = new Map(rows.map((r) => [r.id, r]));
    return ids.map((id) => byId.get(id) ?? null);   // same order as ids
  }),
};

// wrong: awaits one id at a time, so nothing batches
for (const o of orders) { await loaders.customerById.load(o.customerId); }

// right: fire all loads, then await once
await Promise.all(orders.map((o) => loaders.customerById.load(o.customerId)));""",
      'lang': 'js',
    },
    {
      'name': 'Cursor pagination and connections',
      'body': r"""Lists in GraphQL are paginated with the connection pattern, popularised by Relay: a field returns an edge list plus pageInfo, where each edge carries a cursor and a node. The client asks for first plus after, or last plus before, and reads hasNextPage to know whether to keep going. The cursor is opaque and encodes a stable position, usually a sort key plus a unique tiebreaker, which is the same keyset paging a good REST API uses. Avoid offset-style page numbers in a graph, because nested lists make offsets ambiguous and expensive. Cap first and last server-side, default them low, and return a clear error when a client asks for more than the maximum rather than silently truncating. totalCount is tempting and often expensive; expose it only on collections where it is cheap or genuinely needed. Name the connection type after the node (OrderConnection, OrderEdge) and keep the shape identical everywhere, so client tooling and cache normalisation work without special cases.""",
      'code': r"""type OrderConnection {
  edges: [OrderEdge!]!
  pageInfo: PageInfo!
  totalCount: Int
}
type OrderEdge { cursor: String!, node: Order! }
type PageInfo { hasNextPage: Boolean!, hasPreviousPage: Boolean!, startCursor: String, endCursor: String }

# client
query { orders(first: 20, after: "eyJ0IjoiMjAyNi0xMi0wMSIsImlkIjoiOWYyYyJ9") {
  edges { cursor node { id status } } pageInfo { hasNextPage endCursor } } }""",
      'lang': 'graphql',
    },
    {
      'name': 'Authorization per field',
      'body': r"""GraphQL makes authorization harder than REST because one request touches many types. A check on the order field is not enough if the Order type exposes a customer field with an email, or a lines field with a supplier cost. Decide per field who may read it, and enforce it in the resolver or a schema directive that wraps it, not in the client and not only at the top level. Two failure modes dominate. The first is authorizing the entry point and trusting everything below it, which leaks nested data. The second is returning null for forbidden fields, which looks identical to a missing value and hides the problem from monitoring. Prefer an explicit error for a forbidden field, or a schema that simply does not expose the field to that audience. Row-level rules still apply: a customer may read their own order and no one else's, so the resolver must scope the query by the authenticated subject rather than trusting an id from the arguments.""",
      'code': r"""const requireScope = (scope) => (next) => (parent, args, ctx, info) => {
  if (!ctx.user?.scopes.includes(scope)) {
    throw new GraphQLError('Forbidden', {
      extensions: { code: 'FORBIDDEN', field: info.fieldName },
    });
  }
  return next(parent, args, ctx, info);
};

Order: {
  supplierCost: requireScope('orders:cost')((order) => order.supplierCost),
}""",
      'lang': 'js',
    },
    {
      'name': 'Cost limits, depth limits, and persisted queries',
      'body': r"""A public graph is a denial-of-service surface by design: one small document can request a million nodes through nested lists. Defend in layers. First, bound the request: reject a document deeper than a fixed depth, reject one that expands to more than a cost budget, and cap the number of aliases and the size of the raw body. Second, bound the execution: per-field timeouts, a per-request query budget in the database, and connection caps on every list. Third, stop arbitrary documents entirely where you can: persisted queries send a hash of a document registered at build time, so production accepts only known documents, and automatic persisted queries (APQ) let a client send a hash first and the full text only on a miss. Add rate limiting by cost rather than by request count, since one expensive query is worth a hundred cheap ones. Log the operation name, the cost, and the resolved field count per request, or you will not know which client is expensive.""",
      'code': r"""# reject before execution
depth 12 > max 8            -> 400 QUERY_TOO_DEEP
estimated cost 4200 > 1000  -> 400 QUERY_TOO_COMPLEX
aliases 300 > max 50        -> 400 TOO_MANY_ALIASES

# persisted query in production
POST /graphql {"extensions":{"persistedQuery":{"version":1,"sha256Hash":"9f2c..."}}}
-> 200 with the cached document, or 404 PERSISTED_QUERY_NOT_FOUND""",
      'lang': 'json',
    },
  ],
  'worked': [
    {
      'title': 'An order screen that took nine seconds',
      'problem': 'A mobile order screen issues one GraphQL query and takes nine seconds. The query looks small: one order, twenty lines, and a product name per line.',
      'steps': [
        {
          'text': 'Count the actual database calls for one request, not the HTTP requests.',
          'code': '1 query for the order + 1 for lines + 20 for product names = 22',
          'lang': 'text',
        },
        {
          'text': 'Add a request-scoped loader for products and call it for every line before awaiting.',
          'code': 'await Promise.all(lines.map((l) => ctx.loaders.productById.load(l.productId)));',
          'lang': 'js',
        },
        {
          'text': 'Verify the batch: one SQL statement with an IN clause, and the same response shape.',
          'code': 'SELECT id, name FROM products WHERE id = ANY($1)   -- 1 call for 20 lines',
          'lang': 'sql',
        },
        {
          'text': 'Add a test that asserts the query count for a fixed fixture, so the next resolver cannot reintroduce the loop.',
          'code': 'assert db.calls == 3   # order, lines, products',
          'lang': 'python',
        },
      ],
      'final': 'Nine seconds becomes a few hundred milliseconds, the response is identical, and the query count is now a test rather than a hope.',
    },
    {
      'title': 'A nested field that leaked another customer\'s email',
      'problem': 'A partner report showed customer emails for orders the caller did not own. The top-level order field checked ownership; the customer field did not.',
      'steps': [
        {
          'text': 'Reproduce with two accounts: fetch a shared order as account B and confirm the nested email appears.',
          'code': 'order(id:"9f2c") { customer { email } }  -> 200 with the owner\'s email',
          'lang': 'graphql',
        },
        {
          'text': 'Scope the entry point by the authenticated subject instead of trusting the id argument.',
          'code': 'ctx.orders.byIdForCustomer(id, ctx.user.customerId)',
          'lang': 'js',
        },
        {
          'text': 'Add a field-level check for sensitive fields, returning a typed FORBIDDEN error instead of null.',
          'code': 'extensions: { code: "FORBIDDEN", field: "email" }',
          'lang': 'js',
        },
        {
          'text': 'Add a test per role that asserts both the allowed and the denied nested read, and assert that null is never used as the denial signal.',
          'code': 'assert resp.errors[0].extensions.code == "FORBIDDEN"',
          'lang': 'python',
        },
      ],
      'final': 'Nested reads are scoped to the caller, denials are visible and typed, and the test suite covers the path that a top-level check could never see.',
    },
    {
      'title': 'A public graph that a single query could stall',
      'problem': 'One client sends a query with six levels of nested lists and a thousand aliases. The database saturates and every other request times out.',
      'steps': [
        {
          'text': 'Capture the offending document from the log by operation name and hash, and measure its cost.',
          'code': 'operationName: "Browse" | depth 9 | aliases 1000 | expanded fields 24k',
          'lang': 'text',
        },
        {
          'text': 'Reject before execution: depth, alias count, and a cost estimate computed from the schema and the requested page sizes.',
          'code': '400 QUERY_TOO_COMPLEX { "cost": 24000, "max": 1000 }',
          'lang': 'json',
        },
        {
          'text': 'Cap every list argument server-side and add a per-request database budget so one query cannot hold a connection.',
          'code': 'first: min(args.first ?? 20, 100)   |   statement_timeout = 2s',
          'lang': 'js',
        },
        {
          'text': 'Move production traffic to persisted queries so unknown documents are refused outright.',
          'code': '404 PERSISTED_QUERY_NOT_FOUND for any hash not in the registry',
          'lang': 'json',
        },
      ],
      'final': 'Expensive documents are refused before they touch a database, the graph stays available under abuse, and legitimate clients keep working because their documents are registered.',
    },
    {
      'title': 'A mutation that created two orders on a retry',
      'problem': 'The app retries placeOrder after a timeout and the customer sees two orders and one duplicate charge.',
      'steps': [
        {
          'text': 'Confirm the duplicate: two orders, same cart, timestamps two seconds apart, no shared identifier between them.',
          'code': 'SELECT id, created_at FROM orders WHERE customer_id = $1 ORDER BY created_at DESC LIMIT 2;',
          'lang': 'sql',
        },
        {
          'text': 'Add an idempotency key to the input and a unique constraint scoped to the customer.',
          'code': 'input PlaceOrderInput { idempotencyKey: String! ... }',
          'lang': 'graphql',
        },
        {
          'text': 'Claim the key and create the order in one transaction, returning the existing order when the key is already used.',
          'code': 'INSERT ... ON CONFLICT (customer_id, idempotency_key) DO NOTHING RETURNING id',
          'lang': 'sql',
        },
        {
          'text': 'Return the duplicate as a payload userError rather than a thrown error, so the client can render it.',
          'code': 'userErrors: [{ field: "idempotencyKey", code: "ALREADY_PLACED", message: "..." }]',
          'lang': 'graphql',
        },
      ],
      'final': 'A retry returns the original order, a genuine conflict is a typed field the client can show, and the unique constraint is the thing that actually prevents the duplicate.',
    },
  ],
  'mistakes': [
    {
      'title': 'Resolving one field at a time',
      'wrong': 'A list resolver maps over ids and awaits a database call inside the loop',
      'right': 'A request-scoped loader collects ids and issues one batched query',
      'why': 'A twenty-item list becomes twenty-one queries, and the client cannot see or fix it. Catch it by counting queries per request in a test with a fixed fixture; a query-count assertion fails the moment someone adds a resolver that loops. The second version of the bug is awaiting inside the loop, which stops the loader from ever batching.',
    },
    {
      'title': 'One authorization check at the entry point',
      'wrong': 'The order field verifies ownership, so every nested field is assumed safe',
      'right': 'Each sensitive field checks the caller, and the query is scoped by the authenticated subject',
      'why': 'A graph is a tree of data, and a nested field can expose what the parent did not intend. Catch it with a test per role that reads nested fields on a shared record, and by treating a forbidden field as a typed error rather than null, which is indistinguishable from an empty value.',
    },
    {
      'title': 'Non-null everywhere',
      'wrong': 'Every field is marked String! and Int! because nulls feel sloppy',
      'right': 'Non-null only where the data model guarantees a value, with nullable fields where a value may genuinely be absent',
      'why': 'A null in a non-null field propagates the error to the nearest nullable parent and can blank an entire screen. Catch it by loading fixtures with missing optional data and asserting the screen still renders, and by reviewing new non-null fields for the legacy rows that will violate them.',
    },
    {
      'title': 'Unbounded depth and page size on a public graph',
      'wrong': 'Accept any document and any first argument, then hope clients behave',
      'right': 'Reject deep or expensive documents before execution, cap page sizes, and use persisted queries in production',
      'why': 'One crafted document can request a million nodes through nested lists, and it looks like a normal request in the access log. Catch it by logging operation name, depth, and estimated cost per request, and by testing a deliberately hostile document in staging to see what your limits actually do.',
    },
    {
      'title': 'Thrown errors for expected business failures',
      'wrong': 'A card decline throws, so the client gets a message string and no code to branch on',
      'right': 'A decline is a typed userError in the payload, and only unexpected failures throw',
      'why': 'The errors array is for exceptional paths, and clients cannot reliably switch on a message. Catch it by reviewing every mutation payload for a userErrors field, and by asserting in tests that a decline returns 200 with a typed error rather than a 500 with a stack trace.',
    },
  ],
  'interview': [
    {
      'q': 'What problem does GraphQL solve that REST does not?',
      'a': 'It lets the client compose the response from a typed graph, so one screen fetches an order, its lines, and a customer in a single round trip without a bespoke endpoint per screen. REST shapes responses on the server, so clients either over-fetch or make several calls. The cost is a server that must plan and bound arbitrary queries, which is why GraphQL suits many differing clients and is overkill for simple CRUD.',
    },
    {
      'q': 'How does the executor decide what to run?',
      'a': 'It parses and validates the document against the schema, then walks the selection set top-down. Each field calls a resolver with the parent object, the arguments, the shared context, and the info object. Fields with no resolver read a property of the same name. The context is created once per request and carries the user and the loaders, so batching and authorization see the same request state.',
    },
    {
      'q': 'What is the N+1 problem in GraphQL and how do you fix it?',
      'a': 'A list of N parents with a nested field produces one query for the list plus N for the nested data. The fix is a request-scoped loader that collects ids during one tick and issues a single batched query, then hands each caller its result. The loader must live in the context, not in a module global, or requests will share cached rows. Also avoid awaiting inside a loop, which prevents batching entirely.',
    },
    {
      'q': 'Why is nullability a design decision and not a detail?',
      'a': 'A non-null field is a promise. If a resolver returns null, the error propagates to the nearest nullable parent, which can null out a whole object and blank a screen. Mark a field non-null only when the data model guarantees a value, and test with fixtures that have missing optional data so a legacy row cannot take down a page.',
    },
    {
      'q': 'How do you paginate a list in GraphQL?',
      'a': 'Use the connection pattern: edges with cursors plus pageInfo with hasNextPage and endCursor. The cursor encodes a stable position, usually a sort key plus a unique tiebreaker, which is keyset paging. Cap first and last server-side, default them low, and return an error when a client asks for more than the maximum instead of silently truncating.',
    },
    {
      'q': 'A mutation fails with a card decline. What should the client receive?',
      'a': 'A 200 response with a payload containing a typed userError, such as a code and a field, because a decline is a normal business outcome the client must render. Thrown errors belong in the errors array for unexpected failures. The client should be able to branch on a code, never on a message string.',
    },
    {
      'q': 'A single query is slow but every other query is fast. How do you find it?',
      'a': 'Log the operation name, the document hash, the depth, the resolved field count, and the database time per request. Then reproduce the exact document in staging with a query counter. Slow single queries are usually a nested list that triggers a per-item resolver, an unbatched loader, or a field that calls a remote service; the field-level timing tells you which.',
    },
    {
      'q': 'How would you protect a public GraphQL endpoint from abuse?',
      'a': 'Bound the document before execution with depth, alias, and cost limits; bound execution with per-request timeouts and capped page sizes; and move production to persisted queries so only registered documents run. Rate limit by estimated cost rather than request count, and log the operation name and cost per request so the expensive client is identifiable.',
    },
    {
      'q': 'Design the data layer for a product graph with orders, customers, and inventory across three services.',
      'a': 'One graph service owns the schema and the resolvers, with a client per downstream service and a loader per entity so ids batch per service call. Keep the domain logic in the services and the graph thin. Cache per request, use connection pagination for every list, and expose only fields the product surfaces need. If a downstream service is slow, a per-field timeout and a partial response with a typed error is better than a stalled whole page.',
    },
    {
      'q': 'When would you choose REST over GraphQL for a new API?',
      'a': 'When the clients are few and their needs are similar, when responses are large binaries or streams, when HTTP caching at the edge matters, or when the team cannot yet invest in cost limits, batching, and per-field authorization. GraphQL pays off with many differing clients and a rich object graph; it costs a query planner you have to operate.',
    },
  ],
  'practice': [
    {
      'task': 'Build a small graph over two tables with a nested list, then prove the N+1 with a query counter and fix it with a loader.',
      'good': 'The counter shows one query per entity after the fix, the loader lives in the request context, and a test asserts the query count for a fixed fixture.',
    },
    {
      'task': 'Add per-field authorization to one sensitive field and write allowed and denied tests for two roles.',
      'good': 'The denial is a typed error rather than null, the entry point is scoped by the authenticated subject, and both roles are covered by tests on a shared record.',
    },
    {
      'task': 'Add depth, alias, and cost limits, then send a deliberately hostile document and record what happens.',
      'good': 'The document is rejected before execution with a code and the measured cost, the legitimate client still works, and the limits are documented with their numbers.',
    },
  ],
  'next': [
    ['GraphQL: learn', 'https://graphql.org/learn/'],
    ['GraphQL specification, October 2021', 'https://spec.graphql.org/October2021/'],
    ['Relay: cursor connections specification', 'https://relay.dev/graphql/connections.htm'],
    ['DataLoader', 'https://github.com/graphql/dataloader'],
    ['GraphQL: serving over HTTP', 'https://graphql.org/learn/serving-over-http/'],
  ],
}

COMPANY = [
  {
    'title': 'Sector deployment pattern: a marketplace with web and mobile clients',
    'context': 'This is an illustrative pattern for a marketplace whose web app, iOS app, and partner dashboard all read the same catalog and orders, not a report about a named company. The clients differ enough that a single REST response never fits, which is the case where a graph earns its cost. The risk is that a partner with a script can ask for more than any screen needs.',
    'flow': [
      {
        'step': 'The web client sends one document for a product page: product, variants, reviews, and seller name.',
        'code': 'query { product(id:"p1") { title variants { sku priceCents } reviews(first:5){ edges { node { rating } } } seller { name } } }',
        'lang': 'graphql',
      },
      {
        'step': 'The graph validates the document against the schema, computes depth and cost, and rejects anything above the budget.',
        'code': 'depth 6 <= 8 | cost 240 <= 1000 | persisted hash found',
        'lang': 'text',
      },
      {
        'step': 'Resolvers call the catalog service through loaders, so variants for ten products become one downstream call.',
        'code': 'ctx.loaders.variantsByProduct.loadMany(ids)',
        'lang': 'js',
      },
      {
        'step': 'Field-level checks hide seller payout details from anyone without the payout scope, and the response carries a typed error for the denied field.',
        'code': 'seller { name payoutAccount @deprecated }  -> FORBIDDEN on payoutAccount',
        'lang': 'graphql',
      },
    ],
    'failures': [
      {
        'what': 'A partner dashboard times out while normal product pages stay fast.',
        'why': 'The partner queries a deep nested list that expands to thousands of nodes, and there is no cost limit, so one document holds a database connection until it finishes.',
        'fix': 'Add depth, alias, and cost limits computed from the schema and the requested page sizes, reject before execution with a code and the cost, and log cost per operation so the expensive client is visible.',
      },
      {
        'what': 'A product page shows one review author\'s email to every visitor.',
        'why': 'Authorization was checked on the product field only, and the nested reviewer field returned the full user object.',
        'fix': 'Check each sensitive field, return a typed FORBIDDEN error instead of null, and add role-based tests that read nested fields on a shared record.',
      },
      {
        'what': 'A schema change breaks an old mobile build in the field.',
        'why': 'A field was renamed in the schema and the app could not be redeployed, which is a breaking change regardless of the transport.',
        'fix': 'Add the new field, keep the old one populated, mark it @deprecated with a reason and a date, and measure which client versions still select it before removing it.',
      },
    ],
    'question': 'Which client is allowed to run an arbitrary document, and who owns the cost budget when a partner writes a script instead of using a screen?',
  },
  {
    'title': 'Sector deployment pattern: a fintech back office over many services',
    'context': 'This is an illustrative pattern for an internal back office that needs one view over accounts, transactions, and cases spread across several services, not a report about a named company. Here the graph is internal, the clients are few, and the main risks are a slow downstream service and an authorization rule that differs per field.',
    'flow': [
      {
        'step': 'The back office asks for one case with its account, the last ten transactions, and the assigned analyst.',
        'code': 'query { case(id:"c9") { status account { id balanceCents } transactions(first:10){ edges { node { amountCents } } } analyst { name } } }',
        'lang': 'graphql',
      },
      {
        'step': 'Each entity resolver calls its owning service through a loader, with a per-field timeout so one slow service cannot stall the page.',
        'code': 'transactions: withTimeout(1200, () => ctx.loaders.txByAccount.load(id))',
        'lang': 'js',
      },
      {
        'step': 'Sensitive fields such as full account numbers are gated by scope, and the analyst role sees only cases assigned to them.',
        'code': 'account { number @auth(scope:"accounts:read_full") }',
        'lang': 'graphql',
      },
      {
        'step': 'A partial response is expected: a timed-out field returns a typed error with a path, and the UI shows the rest of the case.',
        'code': 'errors: [{ message:"timeout", path:["case","transactions"], extensions:{code:"UPSTREAM_TIMEOUT"} }]',
        'lang': 'json',
      },
    ],
    'failures': [
      {
        'what': 'The case page hangs when the transaction service is slow.',
        'why': 'Resolvers call downstream services without a timeout, so one slow dependency holds the whole request open.',
        'fix': 'Wrap each downstream call in a per-field timeout, return a typed upstream error with a path, and let the client render the rest of the case.',
      },
      {
        'what': 'An analyst can see cases that are not assigned to them.',
        'why': 'The case resolver scopes by id only, and the assignment rule lives in the UI rather than in the resolver.',
        'fix': 'Scope the query by the authenticated analyst, test the denied read for a second analyst, and treat any UI-only rule as no rule at all.',
      },
      {
        'what': 'A new field doubles the page load time for every case.',
        'why': 'The field resolves per case from a service that has no batch endpoint, so a list of cases fans out into one call per case.',
        'fix': 'Add a batch endpoint or a loader that groups ids, measure the downstream call count per request, and add a query-count assertion to the test suite.',
      },
    ],
    'question': 'Which service owns the authorization rule for a field that is assembled in the graph, and what happens when the graph and the service disagree?',
  },
]

PROJECTS = [
  {
    'title': 'A small graph with batching and a query counter',
    'brief': 'Build a graph over orders, lines, and products, expose one connection-paginated list, and prove the N+1 fix with a counter.',
    'time': 'One weekend',
    'stack': 'Apollo Server or graphql-yoga, PostgreSQL or SQLite, DataLoader',
    'steps': [
      {
        'text': 'Define the schema first, with a connection type for orders and a nullable customer field.',
        'code': 'type Query { orders(first: Int = 20, after: String): OrderConnection! }',
        'lang': 'graphql',
      },
      {
        'text': 'Write resolvers that delegate to domain functions, and put loaders in the request context.',
        'code': 'context: () => ({ loaders: makeLoaders(), user })',
        'lang': 'js',
      },
      {
        'text': 'Add a query counter around the database client and print the count per request.',
        'code': 'db.on("query", () => count++)',
        'lang': 'js',
      },
      {
        'text': 'Write a test that asserts three queries for a twenty-order page, then break it on purpose to see it fail.',
        'code': 'assert count == 3',
        'lang': 'python',
      },
    ],
    'done': [
      'A twenty-order page with products runs a constant number of queries.',
      'The loader lives in the context and does not leak between requests.',
      'The connection returns edges, cursors, and hasNextPage correctly.',
      'The query-count test fails when a resolver loops.',
    ],
    'learn': 'Batching is a request-scoped design decision, and a counter turns it into a test. You will have a page where the query count is visible and defended.',
  },
  {
    'title': 'Per-field authorization with role tests',
    'brief': 'Add a sensitive field to a graph, gate it by scope, and prove both the allowed and the denied path for two roles.',
    'time': 'A weekend',
    'stack': 'Any GraphQL server, JWT-based context, a test harness with two fixtures',
    'steps': [
      {
        'text': 'Add the field and a directive or wrapper that checks the caller\'s scopes.',
        'code': 'supplierCost: Int @auth(scope: "orders:cost")',
        'lang': 'graphql',
      },
      {
        'text': 'Scope the entry point by the authenticated subject rather than the id argument.',
        'code': 'ctx.orders.byIdForCustomer(id, ctx.user.customerId)',
        'lang': 'js',
      },
      {
        'text': 'Return a typed error for a denied field, never null.',
        'code': 'extensions: { code: "FORBIDDEN", field: "supplierCost" }',
        'lang': 'js',
      },
      {
        'text': 'Write four tests: allowed read, denied read, cross-tenant read, and a nested read on a shared record.',
        'code': 'pytest -k auth_field  -> 4 passed',
        'lang': 'bash',
      },
    ],
    'done': [
      'A caller without the scope gets FORBIDDEN with the field named.',
      'A cross-tenant id returns not found rather than data.',
      'Nested reads are covered by a test, not only top-level ones.',
      'No denied path returns null, so the UI cannot mistake denial for absence.',
    ],
    'learn': 'Authorization in a graph is per field and per record. You will have the tests that catch the leak a top-level check misses.',
  },
  {
    'title': 'A cost budget and persisted queries',
    'brief': 'Put a public graph behind depth, alias, and cost limits, then move production to persisted queries.',
    'time': 'Two weekends',
    'stack': 'graphql-js validation rules, a cost estimator, a hash registry in CI',
    'steps': [
      {
        'text': 'Implement depth and alias limits as validation rules that run before execution.',
        'code': 'depthLimit(8), aliasLimit(50)',
        'lang': 'js',
      },
      {
        'text': 'Estimate cost from the schema and the requested page sizes, and reject over budget with the number.',
        'code': '400 QUERY_TOO_COMPLEX { cost: 2400, max: 1000 }',
        'lang': 'json',
      },
      {
        'text': 'Register documents at build time and accept only known hashes in production.',
        'code': 'sha256(document) -> registry.json',
        'lang': 'bash',
      },
      {
        'text': 'Send the hostile document and the legitimate one, and record both outcomes.',
        'code': 'hostile -> 400 | legitimate -> 200 with the same payload as before',
        'lang': 'text',
      },
    ],
    'done': [
      'A deep or alias-heavy document is refused before any resolver runs.',
      'The cost is returned in the error so a client can trim its query.',
      'An unknown document hash is refused in production.',
      'Every legitimate client document is in the registry and still works.',
    ],
    'learn': 'A public graph needs a budget, not good intentions. You will have limits that are tested, visible to clients, and enforced before execution.',
  },
]

INTERVIEW_KINDS = [
  'fundamentals',
  'fundamentals',
  'practical',
  'practical',
  'practical',
  'debugging',
  'debugging',
  'system design',
  'system design',
  'system design',
]

DIAGRAMS = {
  "concept": {
    'Queries, fields, and resolvers': {
      'svg': chain([
        {'t': 'Document', 's': 'fields, arguments, variables', 'f': 'fails here: the document is invalid against the schema'},
        {'t': 'Validation', 's': 'types, required args, known fields', 'f': 'fails here: a typo returns an error before execution'},
        {'t': 'Executor', 's': 'walks the selection set top-down', 'f': 'fails here: a resolver throws and the field becomes null'},
        {'t': 'Resolvers', 's': 'parent, args, context, info', 'f': 'fails here: a resolver ignores the context and re-fetches'},
        {'t': 'Response', 's': 'data plus an errors array with paths', 'f': 'fails here: the client ignores errors and renders half a page'},
      ]),
      'caption': 'A document becomes validated fields, then resolver calls, then data plus errors.',
      'steps': steps(*(
        ('Document', 'names the fields and relationships the client wants, with values in variables', 'a parsed document tree', 'putting values in the query text breaks caching and invites injection'),
        ('Validation', 'checks the document against the schema before anything runs', 'a validated selection set', 'skipping validation lets an unknown field reach the executor as a runtime error instead of a clear client error'),
        ('Executor', 'walks the tree, calling one resolver per field with the parent value', 'field-level calls in dependency order', 'a thrown error nulls the field and propagates to the nearest nullable parent'),
        ('Resolvers', 'fetch or compute each field using the shared request context', 'values for each field', 'a resolver that queries per item creates the N+1 pattern the client cannot see'),
        ('Response', 'merges data and collects errors with paths', 'JSON with data and an errors array', 'a client that only reads data renders a partial page as if it were complete'),
      )),
    },
    'N+1 queries and DataLoader': {
      'svg': chain([
        {'t': 'List resolver', 's': 'twenty orders in one query', 'f': 'fails here: the list itself is fine, the cost is below'},
        {'t': 'Per-item resolver', 's': 'called once per parent object', 'f': 'fails here: each call awaits and issues its own query'},
        {'t': 'Loader batch', 's': 'collects ids for one tick', 'f': 'fails here: a module-level cache leaks across users'},
        {'t': 'Single query', 's': 'WHERE id = ANY($1)', 'f': 'fails here: the result is not reordered to match the ids'},
        {'t': 'Per-item result', 's': 'each caller gets its slice', 'f': 'fails here: a missing row returns undefined and nulls a non-null field'},
      ]),
      'caption': 'How twenty nested lookups become one query, and where the batching breaks.',
      'steps': steps(*(
        ('List resolver', 'loads the parent collection in one query', 'twenty parent objects', 'the list looks cheap, so nobody suspects the cost is in the children'),
        ('Per-item resolver', 'runs once for every parent, for every nested field', 'an id per call', 'awaiting inside a loop means each id is fetched before the next is even requested'),
        ('Loader batch', 'collects ids requested during one event-loop tick', 'an array of ids in request order', 'a loader stored in a module global serves one user cached rows belonging to another'),
        ('Single query', 'issues one statement for the whole batch', 'rows for all requested ids', 'returning rows in database order instead of id order silently mismatches callers to values'),
        ('Per-item result', 'hands each caller its own row, and null when missing', 'the field value', 'a missing row on a non-null field nulls the parent and can blank a whole screen'),
      )),
    },
  },
}

VIDEOS = {
  'The schema is the contract': {
    'id': 'pJamhW2xPYw',
    'title': 'GraphQL Schema Design @ Scale (Marc-André Giroux)',
    'channel': 'Apollo GraphQL',
    'length': 'conference talk',
    'views': '34.7k',
    'why': 'A practitioner on how schema decisions age across many clients. Watch it before you mark fields non-null or model a connection for the first time.',
  },
  'Queries, fields, and resolvers': {
    'id': 'pI5CKxyrbiI',
    'title': 'How GraphQL Resolvers Work',
    'channel': 'Ben Awad',
    'length': 'tutorial',
    'views': '43k',
    'why': 'A concrete resolver walkthrough with the four arguments explained. It is the fastest way to stop guessing what the parent value is.',
  },
  'Variables, fragments, and directives': {
    'id': 'KDM5Jf8hR_4',
    'title': 'How to use GraphQL Fragments - 3 of 5',
    'channel': 'ShopifyDevs',
    'length': 'tutorial',
    'views': '8.7k',
    'why': 'Shows fragments in a real client codebase, which is where they either save you or hide duplication. Short and practical.',
  },
  'Mutations and input types': {
    'id': 'YL07NyBXC7M',
    'title': 'Getting Started with GraphQL in .NET',
    'channel': 'Nick Chapsas',
    'length': 'walkthrough',
    'views': '37.8k',
    'why': 'A full server build that includes the mutation path and input types end to end. Useful for seeing the shape of a payload type in working code.',
  },
  'N+1 queries and DataLoader': {
    'id': 'uCbFMZYQbxE',
    'title': 'GraphQL N+1 Problem',
    'channel': 'Ben Awad',
    'length': 'explainer',
    'views': '119k',
    'why': 'The clearest demonstration of the N+1 bug and the loader fix. Watch the query count, not just the code.',
  },
  'Cursor pagination and connections': {
    'id': 'lhVGdErZuN4',
    'title': 'Re-introducing Relay',
    'channel': 'React Conf',
    'length': 'conference talk',
    'views': '25.8k',
    'why': 'Where the connection pattern comes from, explained by the people who built it. The pagination section is the part to copy.',
  },
  'Authorization per field': {
    'id': 'h6zEnE4IBVQ',
    'title': 'GraphQL Security Best Practices',
    'channel': 'StackHawk',
    'length': 'talk',
    'views': '349',
    'why': 'Covers field-level authorization and the leak patterns specific to graphs. Pair it with your own role tests, because a talk cannot prove your graph is safe.',
  },
  'Cost limits, depth limits, and persisted queries': {
    'id': 'j5ae9-rJXBU',
    'title': 'Explained: Persisted Queries, APQs, Safelisting, Trusted Documents',
    'channel': 'Jeff Auriemma',
    'length': 'explainer',
    'views': '92',
    'why': 'A clear explanation of the persisted-query family and when each variant fits. Watch it before you let production accept arbitrary documents.',
  },
}
