# -*- coding: utf-8 -*-
"""Deep page: NestJS."""

PAGE = {
    'title': 'NestJS',
    'standfirst': 'NestJS is Express with an opinion about structure: modules, providers, and a container that wires them together. The framework is not hard. The hard part is knowing what belongs in a provider, what a guard is for, and why the request scope is a trap.',
    'what': {
        'plain': 'NestJS is a TypeScript server framework that runs on Express by default and Fastify if you ask. You describe the application as modules; each module declares controllers that handle HTTP, and providers that hold logic. Nest builds one dependency injection container from those declarations and constructs everything in order at boot. Decorators declare the wiring, and the framework calls your code.',
        'picture': 'A multi-tenant SaaS backend: an auth module that issues tokens and exposes a guard, a tenants module with a provider that resolves the tenant from the request, an orders module with a service and a repository, and a database module that exports one connection. A controller stays five lines because the work is in the provider and the cross-cutting concerns are guards and interceptors.',
        'aside': 'If you come from Express, the first week feels like ceremony. The payoff is that a new developer can find where a request is handled, where the rule lives and where the query is written, because the framework fixes the answer to all three.',
    },
    'why': {
        'problem': 'NestJS shows up in job ads for larger Node backends, especially in fintech and enterprise work, and interviewers ask about the container, the request lifecycle and scopes rather than about syntax. Someone who has only used Express has to explain why a framework would want a container at all.',
        'before': 'Before this style of framework, a Node codebase grew by accretion: a middleware here, a helper there, and three different ways to get a database connection. The structure was whatever the first developer chose, and every new service reinvented it. Angular made the module-and-container idea normal on the frontend, and Nest brought it to the server.',
        'aside': 'Learn it as a discipline rather than a library. The pieces (controllers, services, guards, interceptors) map onto problems you already have in Express; the framework just refuses to let you solve them in nine different places.',
    },
    'concepts': [],
    'worked': [
        {'title': 'A multi-tenant request that cannot leak another tenant data',
         'problem': 'A SaaS backend serves several companies from one database. The first version passed the tenant id from the client in a header and used it in queries. A reviewer found that any authenticated user could read another tenant rows by changing the header, and that three services had forgotten to filter at all.',
         'steps': [
             {'text': 'Resolve the tenant from the authenticated user, not from a client-supplied header, in a guard that runs after auth.', 'code': '''@Injectable()
export class TenantGuard implements CanActivate {
  constructor(private readonly tenants: TenantsService) {}
  async canActivate(ctx: ExecutionContext) {
    const req = ctx.switchToHttp().getRequest();
    req.tenant = await this.tenants.forUser(req.user.id);   // from the token
    return true;
  }
}'''},
             {'text': 'Make the tenant id a required argument of every repository method, so a query without it cannot compile.', 'code': '''async byId(id: string, tenantId: string) {
  return this.db.query("select * from orders where id=$1 and tenant_id=$2", [id, tenantId]);
}'''},
             {'text': 'Add an integration test that creates two tenants and asserts a cross-tenant read returns 404.', 'code': '''await request(server).get(`/orders/${aOrder}`).set(auth(bUser)).expect(404);'''},
         ],
         'final': 'The tenant comes from the token, every repository method demands it, and a test proves the cross-tenant read fails. The header is gone, so there is nothing for a client to spoof.'},
        {'title': 'A validation layer that survives a schema change',
         'problem': 'DTOs were validated by hand in each controller with ifs on `req.body`. Two controllers accepted an amount as a string, one silently coerced it, and a negative amount reached the payment client because only one of the three checked the sign.',
         'steps': [
             {'text': 'Declare the DTO with decorators and turn on a global ValidationPipe with whitelist and transform.', 'code': '''app.useGlobalPipes(new ValidationPipe({ whitelist: true, transform: true, forbidNonWhitelisted: true }));'''},
             {'text': 'Use the typed DTO in the controller signature so the compiler and the runtime agree.', 'code': '''create(@Body() dto: CreateOrderDto, @CurrentUser() user: User) { return this.orders.create(dto, user.id); }'''},
             {'text': 'Test the validation itself, including the negative amount and the unknown field, so the rule cannot be removed by accident.', 'code': '''await request(server).post("/orders").send({ amount: -5 }).expect(400);'''},
         ],
         'final': 'One declaration enforces the rule in every controller, unknown fields are rejected instead of ignored, and a negative amount is a 400 rather than a charge. The controller has no validation code left in it.'},
        {'title': 'Replacing a request-scoped chain that made every request slow',
         'problem': 'A team made the tenant context request-scoped so any service could read it. Everything that injected it became request-scoped too, including the service wrapping the database pool, so a new pool was created per request. Latency tripled and connections ran out under load.',
         'steps': [
             {'text': 'Find what became request-scoped: the dependency graph shows the chain, and the connection count confirms it.', 'code': '''// TenantContext (REQUEST) -> OrdersService -> OrdersRepository -> DB
// 200 concurrent requests, 200 pools'''},
             {'text': 'Keep the pool a singleton and pass the tenant id into the methods that need it.', 'code': '''async create(dto: CreateOrderDto, tenantId: string) {
  return this.repo.insert({ ...dto, tenantId });
}'''},
             {'text': 'Where threading the value is genuinely painful, use AsyncLocalStorage instead of the request scope, so singletons stay singletons.', 'code': '''const als = new AsyncLocalStorage<Tenant>();
// guard: als.run(tenant, () => next.handle())'''},
         ],
         'final': 'One pool, singletons all the way down, and the tenant still available where it is needed. The lesson is that the request scope is contagious: it changes the lifetime of everything it touches.'},
        {'title': 'A test suite that runs in seconds with the container',
         'problem': 'Tests needed a real Postgres and a running server, took three minutes and failed on a fresh machine. The team stopped running them before pushing, and the CI failures were always the same two tests.',
         'steps': [
             {'text': 'Build the provider under test with fakes injected through tokens.', 'code': '''const m = await Test.createTestingModule({ providers: [OrdersService, { provide: OrdersRepository, useValue: fake }] }).compile();'''},
             {'text': 'Override the database token for e2e tests, so the HTTP layer is real and the database is not.', 'code': '''.overrideProvider("DB").useValue(fakeDb)'''},
             {'text': 'Keep one integration test against a real database, tagged, for the SQL a fake cannot prove.', 'code': '''describe.skipIf(!process.env.PG)("integration", () => {
  it("runs the real SQL", async () => {
    const rows = await db.query("select count(*)::int as n from orders");
    expect(rows[0].n).toBeGreaterThanOrEqual(0);
  });
})'''},
         ],
         'final': 'The unit and e2e suites run in seconds with no infrastructure, and one tagged test covers the SQL. That is the whole benefit of the container: the seams already exist, so tests do not need to invent them.'},
    ],
    'mistakes': [
        {'title': 'Business logic in a controller',
         'wrong': '''@Post()
async create(@Body() dto: CreateOrderDto) {
  const stock = await this.db.query("select available from stock where sku = $1", [dto.sku]);   // logic and SQL in the controller
  if (!stock.ok) throw new ConflictException();
  return this.repo.insert(dto);
}''',
         'right': '''@Post()
create(@Body() dto: CreateOrderDto, @CurrentUser() u: User) {
  return this.orders.create(dto, u.id);              // one call
}''',
         'why': 'A controller with logic cannot be tested without HTTP, cannot be reused by a queue consumer, and becomes the place every change collides. Keep the controller to input, one call, output.'},
        {'title': 'Making a service request-scoped for convenience',
         'wrong': '''@Injectable({ scope: Scope.REQUEST })
export class OrdersService { constructor(private db: Db) {} }''',
         'right': '''@Injectable()
export class OrdersService { constructor(private db: Db) {} }
// pass the tenant id as an argument, or use AsyncLocalStorage''',
         'why': 'Request scope is contagious: every provider that injects a request-scoped one becomes request-scoped, so a pool or a client is constructed per request. Latency and connection counts are the first symptoms.'},
        {'title': 'Authorisation in an interceptor',
         'wrong': '''intercept(ctx, next) { if (!ctx.switchToHttp().getRequest().user) throw new UnauthorizedException(); return next.handle(); }''',
         'right': '''@UseGuards(JwtGuard)   // guards run before the handler and before interceptors''',
         'why': 'An interceptor runs after guards and can wrap the handler, so using one for access control puts the check in the wrong phase and hides it from the route table. Guards exist for exactly this and appear in the route metadata a reviewer reads.'},
        {'title': 'Reading process.env all over the code',
         'wrong': '''const key = process.env.PAY_KEY;   // undefined at 2am, in a service three layers deep''',
         'right': '''constructor(private cfg: ConfigService) {}
const key = this.cfg.getOrThrow("PAY_KEY");''',
         'why': 'Scattered environment reads cannot be validated at boot, cannot be overridden in a test, and fail at the worst moment. A validated config provider fails the deploy instead, which is the cheapest place to find a missing variable.'},
        {'title': 'A singleton that keeps per-request state',
         'wrong': '''@Injectable()
export class Ctx { currentUser: User; }   // set per request, shared by all''',
         'right': '''// pass the user as an argument, or use a request-scoped provider deliberately''',
         'why': 'The default scope is one instance per process, so anything stored on it is shared by concurrent requests. Under load one user sees another user data, and the bug is invisible in single-request testing.'},
    ],
    'interview': [
        {'q': 'What does a Nest module actually do?', 'a': 'It groups controllers and providers, imports the modules it depends on, and exports the providers other modules may use. The export list is the boundary: a provider not exported cannot be injected elsewhere, so the dependency graph is explicit and a module cannot quietly reach into another one internals.'},
        {'q': 'How does dependency injection work in Nest, and what is the default scope?', 'a': 'The container reads constructor parameter types and tokens and constructs providers at boot. The default scope is singleton: one instance per process, shared by every request. Request and transient scopes exist but are contagious, so they are chosen deliberately rather than for convenience.'},
        {'q': 'Walk me through the request lifecycle.', 'a': 'Middleware, then guards, then interceptors before the handler, then pipes for the parameters, then the handler, then interceptors on the way out, with exception filters catching anything thrown. Each has one job: a guard decides access, a pipe transforms or validates, an interceptor wraps, a filter formats the error.'},
        {'q': 'Guard or interceptor for authorisation, and why?', 'a': 'Guard. It runs before the handler and its result is a boolean or a thrown exception, and it appears in the route metadata. An interceptor wraps the handler after guards have already run, so access control there is both late and invisible to anyone reading the route definition.'},
        {'q': 'What does a custom provider look like, and when do you need one?', 'a': 'An object with provide and one of useClass, useValue, useFactory or useExisting. You need one when the dependency is an interface, a value such as a config object, or something built by a factory with async setup, because a class type alone cannot express those.'},
        {'q': 'Why is the request scope a trap?', 'a': 'Because it propagates: any provider that injects a request-scoped provider becomes request-scoped itself, so a pool or an HTTP client is constructed per request. Latency and connection exhaustion follow. Pass the value as an argument, or use AsyncLocalStorage, and keep singletons.'},
        {'q': 'How do you validate a request body?', 'a': 'A DTO class with class-validator decorators and a global ValidationPipe with whitelist and transform. Whitelist strips unknown fields, transform converts types, and a failure returns 400 with the field names. The controller signature then takes the typed DTO, so the compiler and the runtime agree.'},
        {'q': 'How do you test a provider that talks to a database?', 'a': 'Build a testing module with the provider and a fake injected through its token, then override the database token for e2e tests so the HTTP layer is real and the database is not. Keep one tagged integration test for the SQL. The token is the seam, so no monkey-patching is needed.'},
        {'q': 'How does a Nest app behave behind a load balancer with several instances?', 'a': 'Each instance has its own container and its own singletons, so any in-memory cache or counter is per instance and must not be treated as shared. Set trust proxy so client IPs are right, keep sessions or rate limits in a shared store, and make shutdown close the pool so a rolling deploy does not cut queries.'},
        {'q': 'A provider is undefined at runtime even though it is declared. What do you check?', 'a': 'Whether the module exports it and the consuming module imports that module, whether the injection token matches exactly, whether a circular import is hiding one side, and whether the provider is registered in the module that actually uses it. Nest reports it at boot as a dependency resolution error, so read the boot log before the request.'},
    ],
    'practice': [
        {'task': 'Build an orders API in Nest with a module per domain, DTO validation, a guard that resolves the tenant from the token, and a repository that requires the tenant id.', 'good': 'A controller with no logic, a 400 naming the failing field, and an integration test where a cross-tenant read returns 404. The module graph should be readable in one screen.'},
        {'task': 'Take a service that was made request-scoped for convenience and remove the scope without losing the tenant context, then measure latency under 100 concurrent requests before and after.', 'good': 'One pool, singletons all the way down, and numbers showing the difference. A good answer explains why the scope propagated and what AsyncLocalStorage buys.'},
        {'task': 'Write the test suite: unit tests for two providers with fake tokens, e2e tests through supertest with the database overridden, and one tagged integration test for the SQL.', 'good': 'The fast suite runs in seconds with no infrastructure, and the integration test is the only one that needs Postgres. Show the override lines rather than describing them.'},
    ],
    'next': [
        ('NestJS documentation', 'https://docs.nestjs.com/'),
        ('NestJS, injection scopes', 'https://docs.nestjs.com/fundamentals/injection-scopes'),
        ('NestJS, guards', 'https://docs.nestjs.com/guards'),
        ('class-validator', 'https://github.com/typestack/class-validator'),
    ],
}

from diagrams import chain, steps

DIAGRAMS = {"concept": {
    "The request lifecycle: guards, pipes, interceptors, filters": {
        "svg": chain([
            {"t": "Middleware runs first", "s": "raw request, before routing", "f": "fails here: putting auth in middleware, where it cannot see the route metadata"},
            {"t": "A guard decides access", "s": "canActivate returns true or throws", "f": "fails here: authorising in an interceptor, which runs later and hides from the route"},
            {"t": "Pipes transform the input", "s": "validation and conversion", "f": "fails here: validating by hand in the controller, which skips every other route"},
            {"t": "The handler runs", "s": "one provider call", "f": "fails here: business logic in the controller, untestable without HTTP"},
            {"t": "Interceptors wrap the result", "s": "timing, logging, mapping", "f": "fails here: mutating the response in three interceptors that fight each other"},
            {"t": "A filter catches what threw", "s": "one error shape", "f": "fails here: a filter per controller, so the client sees three error formats"},
        ]),
        "caption": "One request through the Nest pipeline, and the mistake at each phase.",
        "steps": steps(
            ("Middleware runs first", "handles raw request concerns", "body limits, request id, CORS", "auth in middleware cannot read the route metadata that guards use"),
            ("A guard decides access", "answers yes or no", "canActivate with the token user", "authorising in an interceptor puts the check in the wrong phase and hides it from review"),
            ("Pipes transform the input", "validates and converts", "a global ValidationPipe with whitelist", "hand-rolled validation in one controller leaves the other routes unchecked"),
            ("The handler runs", "takes input, calls one provider", "a five-line controller", "logic in the controller cannot be tested without HTTP and collides on every change"),
            ("Interceptors wrap the result", "shapes what goes out", "one interceptor for the response envelope", "several interceptors mutating the same response produce an order-dependent bug"),
            ("A filter catches what threw", "gives one error shape", "one global exception filter with a request id", "a filter per controller means the client sees a different error format per route"),
        ),
    },
    "Scopes: why the request scope is a trap": {
        "svg": chain([
            {"t": "You mark one provider", "s": "scope: Scope.REQUEST", "f": "fails here: doing it for convenience rather than necessity"},
            {"t": "Everything that injects it", "s": "becomes request-scoped too", "f": "fails here: assuming only that one provider changes"},
            {"t": "A pool or client is rebuilt", "s": "per request", "f": "fails here: noticing it only when connections run out"},
            {"t": "Latency and connections climb", "s": "under concurrency", "f": "fails here: raising the pool size instead of removing the scope"},
            {"t": "Pass the value instead", "s": "an argument, or AsyncLocalStorage", "f": "fails here: threading it through fifteen signatures with no context object"},
            {"t": "Singletons stay singletons", "s": "one instance per process", "f": "fails here: storing per-request state on a singleton, which is the opposite bug"},
        ]),
        "caption": "How one scope annotation spreads, and the two ways to get it wrong.",
        "steps": steps(
            ("You mark one provider", "changes a lifetime", "Scope.REQUEST on a context provider", "reaching for the request scope before trying an argument is how this starts"),
            ("Everything that injects it", "inherits the scope", "a chain down to the repository", "the graph is not obvious until you trace it, so trace it before shipping"),
            ("A pool or client is rebuilt", "costs a connection per request", "one pool per process, not per request", "connection exhaustion under load is the symptom that finally shows it"),
            ("Latency and connections climb", "shows under concurrency", "a load test at 100 concurrent requests", "raising max connections hides the cause and moves the failure to the database"),
            ("Pass the value instead", "keeps singletons", "an explicit argument, or AsyncLocalStorage", "AsyncLocalStorage is the escape hatch for context, not for state"),
            ("Singletons stay singletons", "is the goal", "one instance per process", "per-request state on a singleton is the mirror bug: one user sees another user data"),
        ),
    },
}}

PROJECTS = [
    {
        "title": "A multi-tenant orders backend",
        "brief": "Build a Nest service with a module per domain, tenant resolved from the token in a guard, DTO validation, and a repository that cannot be called without a tenant id.",
        "time": "A weekend",
        "stack": "NestJS, TypeScript, Postgres, class-validator, Jest, supertest",
        "steps": [
            {"text": "One module per domain, a shared database module that exports a single pool.", "code": "@Module({ imports: [DatabaseModule], controllers: [OrdersController], providers: [OrdersService] })"},
            {"text": "Resolve the tenant in a guard from the authenticated user, not from a header.", "code": "req.tenant = await this.tenants.forUser(req.user.id);"},
            {"text": "Validate with a DTO and a global pipe with whitelist and transform.", "code": "new ValidationPipe({ whitelist: true, transform: true })"},
            {"text": "Make tenantId a required parameter of every repository method.", "code": "byId(id: string, tenantId: string)"},
        ],
        "done": [
            "A cross-tenant read returns 404 in a test that creates two tenants.",
            "Every controller is five lines and calls one provider.",
            "The module graph fits on one screen.",
            "A bad body returns 400 with the failing field names.",
        ],
        "learn": "Structure is the feature: the container makes the boundaries real, not decorative.",
    },
    {
        "title": "A scope audit with numbers",
        "brief": "Take a service with a request-scoped context, remove the scope without losing the context, and prove the improvement with a load test before and after.",
        "time": "A day",
        "stack": "NestJS, AsyncLocalStorage, autocannon or k6",
        "steps": [
            {"text": "Trace the dependency chain that became request-scoped and count the pools under load.", "code": "// TenantContext(REQUEST) -> OrdersService -> Repo -> DB"},
            {"text": "Pass the tenant id as an argument where the chain is short.", "code": "create(dto, tenantId)"},
            {"text": "Use AsyncLocalStorage where the value genuinely has to travel.", "code": "als.run(tenant, () => next.handle())"},
            {"text": "Load test at 100 concurrent requests before and after, and record p95 and connection count.", "code": "autocannon -c 100 -d 30 http://localhost:3000/orders"},
        ],
        "done": [
            "One pool per process after the change.",
            "p95 measured before and after, with both numbers committed.",
            "No per-request state on any singleton.",
        ],
        "learn": "A scope annotation is a lifetime decision, and lifetimes spread through the graph.",
    },
    {
        "title": "A test suite the team actually runs",
        "brief": "Write unit tests with fake tokens, e2e tests with the database overridden, and one tagged integration test, and get the fast suite under five seconds.",
        "time": "An evening",
        "stack": "NestJS testing module, Jest, supertest",
        "steps": [
            {"text": "Unit test a provider alone with its dependencies overridden.", "code": "Test.createTestingModule({ providers: [OrdersService, { provide: OrdersRepository, useValue: fake }] })"},
            {"text": "e2e test through HTTP with the database token overridden.", "code": ".overrideProvider(\"DB\").useValue(fakeDb)"},
            {"text": "Keep one integration test against a real database, tagged and skipped without a connection string.", "code": "describe.skipIf(!process.env.PG)(\"integration\", () => { /* real database tests */ })"},
            {"text": "Time the suite and keep it under five seconds as a rule.", "code": "jest --silent"},
        ],
        "done": [
            "The fast suite needs no database and no port.",
            "The integration test is the only one that needs Postgres.",
            "Overrides use tokens, not monkey-patching.",
            "A new provider gets a test in the same pull request.",
        ],
        "learn": "The container gives you the seams; testing is mostly about using them instead of inventing new ones.",
    },
]

COMPANY = [
    {
        "title": "The tenant header that leaked a customer list",
        "context": "A B2B analytics product ran on Nest with one database for all customers. The tenant came from an x-tenant header the frontend set, and a guard checked that the header existed, not that the user belonged to that tenant. A customer support person pasted a request into a ticket, and a customer changed one header value and read another company dashboards.",
        "question": "Which values in your requests does the client control that decide what data comes back?",
        "flow": [
            {"step": "The guard accepted any tenant header and put it on the request, so the value was trusted rather than derived.",
             "code": "req.tenant = { id: req.headers[\"x-tenant\"] };   // no membership check"},
            {"step": "Repositories filtered by that id, so the leak was consistent and invisible: every query looked correct.",
             "code": "where tenant_id = $1"},
            {"step": "The fix derived the tenant from the authenticated user membership, and removed the header from the contract.",
             "code": "req.tenant = await this.tenants.forUser(req.user.id);"},
            {"step": "A test creates two tenants and asserts a cross-tenant read is a 404, so the rule is enforced by CI.",
             "code": "await request(server).get(`/orders/${bOrder}`).set(auth(aUser)).expect(404);"},
        ],
        "failures": [
            {"what": "The first fix validated that the header value was a known tenant.",
             "why": "It confirmed the tenant existed, which is not the same as confirming the caller belongs to it. The leak continued with a 200 instead of a 500.",
             "fix": "Derive the tenant from the user membership and delete the client-supplied field, so there is nothing to spoof."},
            {"what": "The guard was mounted per controller, and the newest controller did not have it.",
             "why": "A per-controller decorator is a rule enforced by memory, and the fourth controller was written by someone who had not read the first three.",
             "fix": "Mount it at the module or app level, and add a test that walks the route table asserting every route rejects a request without a tenant."},
        ],
    },
    {
        "title": "The request scope that took the API down at 200 users",
        "context": "A fintech API on Nest handled 40 requests a second comfortably. A refactor introduced a request-scoped context provider so services could read the current user. Everything that injected it became request-scoped, including the service wrapping the Postgres pool, so each request opened a pool. At 200 concurrent users the database refused connections and the API returned 500s for eleven minutes.",
        "question": "What in your service would break if the process had to build it once per request?",
        "flow": [
            {"step": "The context was marked request-scoped, and the pool provider sat downstream of it in the same chain.",
             "code": "@Injectable({ scope: Scope.REQUEST }) export class Ctx {}"},
            {"step": "The connection count graph was the clue: it tracked requests per second, not a fixed pool size.",
             "code": "# pg_stat_activity: connections == in-flight requests"},
            {"step": "The fix kept the pool a singleton and passed the user id into the methods that needed it.",
             "code": "async create(dto, userId: string)"},
            {"step": "A load test with 200 concurrent requests became part of CI, so a new scope annotation that spreads would fail a build.",
             "code": "# p95 < 300ms at 200 VUs, connections < 20"},
        ],
        "failures": [
            {"what": "The first response was to raise the database connection limit.",
             "why": "It moved the failure to the database server, where it took the other services down with it, and the real cause was still in the container graph.",
             "fix": "Fix the lifetime, then size the pool deliberately, and watch connection count as a metric rather than a limit to raise."},
            {"what": "A cache was added on top to hide the latency.",
             "why": "The cache made the average look fine while the tail got worse, because the slow path still built a pool per request.",
             "fix": "Remove the scope, then measure again before adding anything that hides the symptom."},
        ],
    },
]

INTERVIEW_KINDS = [
    "fundamentals",
    "fundamentals",
    "fundamentals",
    "practical",
    "practical",
    "practical",
    "practical",
    "practical",
    "system design",
    "debugging",
]

VIDEOS = {
    "Modules: the unit of structure": {
        "id": "2gtiffE3__U",
        "title": "NestJS Crash Course: Learn in 25 Minutes",
        "channel": "Tech Vision", "length": "26:31", "views": "129.5K",
        "why": "Builds a small app and shows the module, the controller and the service in the order Nest expects them, which is the fastest way to see what the structure is for. The most-watched short course available.",
    },
    "Providers and the container": {
        "id": "8T6lEvdbS7Q",
        "title": "NestJs - Service Providers & Dependency Injection [03]",
        "channel": "Computerix", "length": "27:37", "views": "8.7K",
        "why": "Goes past injecting a service into a controller and covers custom providers and tokens, which is where the container stops being magic. Small channel, precise explanation.",
    },
    "Controllers, DTOs and validation": {
        "id": "BzJ_VzecFF4",
        "title": "#18 Validating DTO with Class Validator | Pipes & Dependency Injection | A Complete Nest JS Course",
        "channel": "procademy", "length": "11:43", "views": "5.9K",
        "why": "Writes the DTO with decorators, wires the global ValidationPipe and shows the 400 with the failing fields. That response shape is what a client actually branches on.",
    },
    "The request lifecycle: guards, pipes, interceptors, filters": {
        "id": "x1W3FJ1RJlM",
        "title": "Nest.js | Middleware, Pipes & Interceptors Explained By Example",
        "channel": "Michael Guay", "length": "33:39", "views": "64.3K",
        "why": "The most-watched explanation that treats the phases as an order rather than a list of features, which is exactly the confusion this concept is about.",
    },
    "Scopes: why the request scope is a trap": {
        "id": "-5BibQNnAkY",
        "title": "NestJS Request Scoped Providers: Practical Use Cases",
        "channel": "Computerix", "length": "13:39", "views": "1.9K",
        "why": "Shows what a request-scoped provider is good for and, more usefully, what happens to everything that injects it. Small channel, and it is the only focused treatment of scopes found.",
    },
    "Config, database and the boot order": {
        "id": "ZF9jV6xdcv0",
        "title": "Manage Environment Variables in NestJS (Best Practices + Config Module)",
        "channel": "Sakura Dev", "length": "15:16", "views": "14.5K",
        "why": "Covers ConfigModule, validation at boot and the difference between reading process.env and injecting config, which is the habit this concept argues for.",
    },
    "Testing with the testing module": {
        "id": "aBjmdLmE2zI",
        "title": "Unit Testing in Nest.js with Jest #1 - All About Mock, Testing Service Files",
        "channel": "Coding With Abbas", "length": "53:39", "views": "34.8K",
        "why": "Builds a testing module and mocks a dependency through its token, which is the seam that makes the container worth having in tests. Watch the first twenty minutes for the pattern.",
    },
    "Deployment: what changes in production": {
        "id": "RHzpEDZGDWI",
        "title": "NestJS & Next.js DevOps Course | Docker, CI/CD, Nginx & AWS Deployment",
        "channel": "Sylvaincodes", "length": "2:25:15", "views": "5.4K",
        "why": "The deployment path end to end: a Dockerfile for a compiled Nest app, a reverse proxy, and a CI pipeline. Long, so treat it as a reference for the section you are on.",
    },
}
C = []

C.append({
 "name": "Modules: the unit of structure",
 "lang": "ts",
 "body": "A module is a boundary, not a folder. Everything a module provides is private unless it is in its exports array, so the imports and exports lists are the public surface of that part of the application, and a provider that is not exported cannot be injected anywhere else. That is the enforcement you get for free: if the orders module wants the payments service, it has to import the payments module, and a code review can see the dependency in one line. Feature modules per domain beat a technical split, because a change to an order touches one module rather than four layers. Use a global module for the things every module needs and nobody wants to import forty times, config and a database connection being the usual two, and use a dynamic module with forRoot and forRootAsync when the module needs configuration at registration time. Circular imports between modules are a design smell that forwardRef papers over, and they usually mean two modules should be one or a third module should own the shared piece. The mistake people make is exporting everything from every module to make the imports compile, which turns the boundary into decoration and lets any module reach into any other.",
 "code": """// the boundary is the exports array: unexported providers are private
import { Module, Global } from "@nestjs/common";
import { OrdersController } from "./orders.controller";
import { OrdersService } from "./orders.service";
import { OrdersRepository } from "./orders.repository";
import { PaymentsModule } from "../payments/payments.module";

@Global()
@Module({
  imports: [PaymentsModule],
  controllers: [OrdersController],
  providers: [OrdersService, OrdersRepository],
  exports: [OrdersService],          // the only thing other modules may inject
})
export class OrdersModule {}

// a module that needs orders must import it; nothing else can reach OrdersRepository
@Module({
  imports: [OrdersModule],
  providers: [CheckoutService],
})
export class CheckoutModule {}

// a dynamic module: configuration arrives at registration time
import { DynamicModule } from "@nestjs/common";

@Module({})
export class ReportsModule {
  static forRoot(endpoint: string): DynamicModule {
    return {
      module: ReportsModule,
      providers: [{ provide: "REPORTS_ENDPOINT", useValue: endpoint }, ReportsService],
      exports: [ReportsService],
    };
  }
}

class ReportsService {
  constructor(@Inject("REPORTS_ENDPOINT") private readonly endpoint: string) {}
}""",
})

C.append({
 "name": "Providers and the container",
 "lang": "ts",
 "body": "The container is a map from a token to an instance, and a class provider is just the common case where the token is the class itself. Everything else is a token you write down: useValue for a constant, useClass to swap an implementation, useFactory when the instance needs async setup, and useExisting to alias one token to another so a single instance serves both. That flexibility is how you test: override the token in the testing module and the real dependency never runs. Providers are singletons by default, created once per application, which is why a provider that holds request state is a bug rather than a feature. Lifecycle hooks are the other half: onModuleInit and onApplicationBootstrap run in order and are where you open a connection or warm a cache, and onModuleDestroy and beforeApplicationShutdown are where you close them, provided shutdown hooks are enabled. Circular constructor dependencies need forwardRef on both sides and are a sign the responsibilities are tangled. The mistake people make is reaching for the request scope to give a provider per request state, which rebuilds the dependency graph on every request instead of passing the value as an argument.",
 "code": """// tokens, factories and overrides: the container is a map from token to instance
import { Injectable, Inject, Module } from "@nestjs/common";

export interface Clock {
  now(): Date;
}

@Injectable()
export class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

@Injectable()
export class OrderNumberService {
  constructor(
    @Inject("CLOCK") private readonly clock: Clock,
    @Inject("REGION") private readonly region: string,
  ) {}

  next(): string {
    const stamp = this.clock.now().toISOString().slice(0, 10).replace(/-/g, "");
    return `\${this.region}-\${stamp}-\${Math.floor(Math.random() * 1e6)}`;
  }
}

@Module({
  providers: [
    { provide: "REGION", useValue: "in-south" },
    { provide: "CLOCK", useClass: SystemClock },
    {
      provide: "ORDER_NUMBERS",
      useFactory: async (region: string) => ({ region, ready: true }),
      inject: ["REGION"],
    },
    { provide: Clock, useExisting: "CLOCK" },   // one instance, two tokens
    OrderNumberService,
  ],
  exports: [OrderNumberService, "ORDER_NUMBERS"],
})
export class NumberingModule {}""",
})

C.append({
 "name": "Controllers, DTOs and validation",
 "lang": "ts",
 "body": "A controller is a routing table and nothing else: it takes a request, hands the work to a service, and returns a result. The DTO is where the shape of the input is declared, and the ValidationPipe is what makes the declaration real. Register it globally with whitelist and forbidNonWhitelisted so a field the DTO does not mention is rejected rather than silently passed through, and with transform so a string from the query string becomes a number before it reaches your handler. Without those flags, class-validator only checks the fields it knows about, and an extra property travels straight into your service, which is how mass assignment bugs happen. Declare the response shape too, either with a second DTO or a serializer, so the entity never leaves the process with fields the client should not see. Keep validation rules in the DTO and business rules in the service: the DTO can say an amount is a positive integer, only the service can say the order is allowed to be refunded. The mistake people make is validating in the controller with hand written if statements, which drifts from the DTO, is not reflected in the generated documentation, and misses the one endpoint somebody added in a hurry.",
 "code": """// the DTO declares the shape, the global pipe enforces it and strips the rest
import { Controller, Post, Body, Get, Param, ParseUUIDPipe } from "@nestjs/common";
import { IsInt, IsOptional, IsString, Min, MaxLength, IsArray } from "class-validator";
import { Type } from "class-transformer";

export class CreateOrderDto {
  @IsString()
  @MaxLength(64)
  customerId!: string;

  @IsArray()
  @IsString({ each: true })
  skus!: string[];

  @IsInt()
  @Min(1)
  @Type(() => Number)
  quantity!: number;

  @IsOptional()
  @IsString()
  couponCode?: string;
}

export class OrderResponse {
  id!: string;
  status!: string;
  totalCents!: number;
}

@Controller("orders")
export class OrdersController {
  constructor(private readonly orders: OrdersService) {}

  @Post()
  async create(@Body() dto: CreateOrderDto): Promise<OrderResponse> {
    const order = await this.orders.create(dto);
    return { id: order.id, status: order.status, totalCents: order.totalCents };
  }

  @Get(":id")
  async findOne(@Param("id", new ParseUUIDPipe()) id: string): Promise<OrderResponse> {
    const order = await this.orders.byId(id);
    return { id: order.id, status: order.status, totalCents: order.totalCents };
  }
}

class OrdersService {
  constructor(private readonly repo: { insert(d: CreateOrderDto): Promise<any>; find(id: string): Promise<any> }) {}
  create(dto: CreateOrderDto) { return this.repo.insert(dto); }
  byId(id: string) { return this.repo.find(id); }
}

// main.ts: reject unknown fields, coerce types, do not leak the entity
import { ValidationPipe } from "@nestjs/common";
const app = {} as any;
app.useGlobalPipes(
  new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true }),
);""",
})

C.append({
 "name": "The request lifecycle: guards, pipes, interceptors, filters",
 "lang": "ts",
 "body": "Every request walks the same path, and knowing the order is what lets you put a concern in the right place. Middleware runs first, has no access to the handler's metadata, and is the right place for raw request work such as a request id. Guards run next and decide whether the request proceeds at all, which is where authentication and authorisation belong, because a guard can read the handler's decorators and can be applied per route. Interceptors wrap the handler, so they see the result and the timing, which makes them the place for logging, caching, serialisation and mapping errors into a shape. Pipes run on the parameters, before the handler, and validate or transform the input. Exception filters catch anything thrown from guards, pipes, interceptors or the handler, and turn it into a response, which is why an unhandled rejection should never reach the client as a stack trace. The order matters in practice: a guard that needs the validated body is in the wrong place, and a filter that wants to log the validated DTO will not have it because the pipe ran after the guard but before the handler. The mistake people make is doing authorisation in an interceptor, which runs after the guard and therefore cannot stop the request cheaply.",
 "code": """// the order: middleware, guard, interceptor, pipe, handler, interceptor, filter
import {
  Injectable, CanActivate, ExecutionContext, NestInterceptor, CallHandler,
  ExceptionFilter, Catch, ArgumentsHost, HttpException, HttpStatus,
} from "@nestjs/common";
import { Observable, tap, catchError, throwError } from "rxjs";

@Injectable()
export class TenantGuard implements CanActivate {
  canActivate(context: ExecutionContext): boolean {
    const req = context.switchToHttp().getRequest();
    const tenant = req.headers["x-tenant-id"];
    if (!tenant) return false;              // 403 before any work happens
    req.tenantId = tenant;
    return true;
  }
}

@Injectable()
export class TimingInterceptor implements NestInterceptor {
  intercept(context: ExecutionContext, next: CallHandler): Observable<unknown> {
    const started = Date.now();
    return next.handle().pipe(
      tap(() => {
        const ms = Date.now() - started;
        if (ms > 500) console.warn("slow handler", context.getClass().name, ms);
      }),
    );
  }
}

@Catch()
export class AllExceptionsFilter implements ExceptionFilter {
  catch(exception: unknown, host: ArgumentsHost) {
    const res = host.switchToHttp().getResponse();
    const status = exception instanceof HttpException
      ? exception.getStatus()
      : HttpStatus.INTERNAL_SERVER_ERROR;
    const message = exception instanceof HttpException
      ? exception.message
      : "internal error";                   // never leak the stack to the client
    res.status(status).json({ status, message });
  }
}""",
})

C.append({
 "name": "Scopes: why the request scope is a trap",
 "lang": "ts",
 "body": "Providers are singletons by default, request scoped providers are created per request, and transient ones per injection. The trap is that scope bubbles up: a singleton that injects a request scoped provider becomes request scoped itself, and so does everything that injects it, until a large part of the graph is rebuilt on every request. That is a real cost in allocation and garbage collection, and it is invisible in code review because the annotation is one line in one file. The legitimate need behind most request scoped providers is per request context, a tenant id, a correlation id, the current user, and the better tool for that is AsyncLocalStorage: one singleton store, set in a middleware or interceptor, read anywhere without threading a parameter through every function. Nest exposes the same idea through a custom provider that reads from the store, or through a small library that wraps it. Use request scope deliberately for the rare case where the provider genuinely holds per request state that cannot live in a store, and never for a database connection, since connections come from a pool and a per request instance defeats it. The mistake people make is annotating a repository as request scoped to get the tenant filter, which rebuilds the repository, the service and the controller for every request.",
 "code": """// per request context without rebuilding the graph: one singleton store
import { Injectable, Module, Global, MiddlewareConsumer, NestModule } from "@nestjs/common";
import { AsyncLocalStorage } from "node:async_hooks";
import { randomUUID } from "node:crypto";

export interface RequestContext {
  requestId: string;
  tenantId?: string;
  userId?: string;
}

@Injectable()
export class ContextStore {
  private readonly als = new AsyncLocalStorage<RequestContext>();

  run<T>(ctx: RequestContext, fn: () => T): T {
    return this.als.run(ctx, fn);
  }

  get(): RequestContext {
    const ctx = this.als.getStore();
    if (!ctx) throw new Error("no request context on this call path");
    return ctx;
  }

  tenantId(): string {
    return this.get().tenantId ?? "unknown";
  }
}

@Injectable()
export class OrdersRepository {
  // singleton, and still tenant aware, because the tenant comes from the store
  constructor(private readonly ctx: ContextStore) {}

  async list(): Promise<string[]> {
    const tenant = this.ctx.tenantId();
    return [`select * from orders where tenant_id = '\${tenant}'`];
  }
}

@Global()
@Module({ providers: [ContextStore, OrdersRepository], exports: [ContextStore, OrdersRepository] })
export class ContextModule implements NestModule {
  constructor(private readonly ctx: ContextStore) {}

  configure(consumer: MiddlewareConsumer) {
    consumer
      .apply((req: any, _res: any, next: () => void) => {
        this.ctx.run({ requestId: randomUUID(), tenantId: req.headers["x-tenant-id"] }, next);
      })
      .forRoutes("*");
  }
}""",
})

C.append({
 "name": "Config, database and the boot order",
 "lang": "ts",
 "body": "Configuration is a boundary: everything the application needs from outside arrives through it, is validated once at boot, and is injected afterwards so no service reads process.env directly. ConfigModule with a validation schema is the cheap version of that, and it fails the process at startup rather than at three in the morning when a missing variable is first used. The database module then consumes that config through forRootAsync, which is what makes the connection settings come from the validated config rather than from a hard coded default. Boot order follows from the module graph: modules are instantiated in dependency order, onModuleInit runs for each, onApplicationBootstrap runs once all of them are ready, and only then does the HTTP server start listening. That ordering is why a warm cache or a queue consumer belongs in onApplicationBootstrap and a connection pool belongs in the module that owns it. Enable shutdown hooks, or a container stop will kill in flight requests instead of draining them. The mistake people make is reading process.env in a service, which makes the dependency invisible, untestable, and different in each environment in a way nothing validates.",
 "code": """// config validated once at boot, then injected; the database built from it
import { Module } from "@nestjs/common";
import { ConfigModule, ConfigService } from "@nestjs/config";
import { TypeOrmModule } from "@nestjs/typeorm";

@Module({
  imports: [
    ConfigModule.forRoot({
      isGlobal: true,
      cache: true,
      validate: (raw: Record<string, string | undefined>) => {
        const required = ["DATABASE_URL", "JWT_SECRET", "PORT"];
        const missing = required.filter((k) => !raw[k]);
        if (missing.length) throw new Error(`missing config: \${missing.join(", ")}`);
        const port = Number(raw.PORT);
        if (!Number.isInteger(port) || port <= 0) throw new Error("PORT must be a positive integer");
        return { ...raw, PORT: port };
      },
    }),
    TypeOrmModule.forRootAsync({
      inject: [ConfigService],
      useFactory: (config: ConfigService) => ({
        type: "postgres" as const,
        url: config.getOrThrow<string>("DATABASE_URL"),
        synchronize: false,                 // migrations own the schema
        migrationsRun: false,
        extra: { max: config.get<number>("DB_POOL_MAX", 10) },
      }),
    }),
  ],
})
export class AppModule {}

// main.ts: drain instead of dying, and only listen once the graph is ready
import { NestFactory } from "@nestjs/core";
import { ValidationPipe } from "@nestjs/common";

async function bootstrap() {
  const app = await NestFactory.create(AppModule, { bufferLogs: true });
  app.enableShutdownHooks();
  app.useGlobalPipes(new ValidationPipe({ whitelist: true, transform: true }));
  await app.listen(Number(process.env.PORT ?? 3000));
}
void bootstrap();""",
})

C.append({
 "name": "Testing with the testing module",
 "lang": "ts",
 "body": "The testing module is the same container with a smaller graph, which is why Nest tests feel like the application: you declare the providers under test, override the ones you do not want to run, and get real dependency injection instead of a pile of mocks wired by hand. Unit tests should override the boundary, meaning the repository or the HTTP client, and keep the service real, because the service is what you are testing. Integration tests should keep the database and override nothing except the clock and the network. End to end tests boot the whole application with the real pipes and guards and drive it over HTTP, which is the only place the lifecycle is exercised. overrideProvider with useValue is the lever, and overrideGuard is the shortcut when a guard is not the subject. Keep one test file per unit and let the compiler fail you when a constructor changes, which is the argument for not typing mocks loosely. The mistake people make is mocking the ORM so thoroughly that the test passes while the query is wrong, and then discovering the join is broken in production because nothing ever executed it.",
 "code": """// unit: real service, overridden boundary, and the container wires it
import { Test, TestingModule } from "@nestjs/testing";
import { OrdersService } from "./orders.service";
import { OrdersRepository } from "./orders.repository";

describe("OrdersService", () => {
  let service: OrdersService;
  let repo: { insert: jest.Mock; find: jest.Mock };

  beforeEach(async () => {
    repo = { insert: jest.fn(), find: jest.fn() };
    const moduleRef: TestingModule = await Test.createTestingModule({
      providers: [
        OrdersService,
        { provide: OrdersRepository, useValue: repo },
        { provide: "CLOCK", useValue: { now: () => new Date("2026-03-01T00:00:00Z") } },
      ],
    }).compile();

    service = moduleRef.get(OrdersService);
  });

  it("returns the created order", async () => {
    repo.insert.mockResolvedValue({ id: "o-1", status: "new", totalCents: 4200 });
    const order = await service.create({
      customerId: "c-1",
      skus: ["sku-1"],
      quantity: 1,
    });
    expect(order.id).toBe("o-1");
    expect(repo.insert).toHaveBeenCalledTimes(1);
  });

  it("fails when the repository fails, rather than returning a fake order", async () => {
    repo.insert.mockRejectedValue(new Error("unique violation"));
    await expect(
      service.create({ customerId: "c-1", skus: ["sku-1"], quantity: 1 }),
    ).rejects.toThrow("unique violation");
  });
});""",
})

C.append({
 "name": "Deployment: what changes in production",
 "lang": "ts",
 "body": "In production the process is a compiled artifact run by node, behind a proxy, with a health check, a shutdown path and logs that go somewhere. Four things change from development. The build: nest build emits dist, and the container runs node dist/main.js with production dependencies only, so the TypeScript compiler and the dev dependencies never ship. The proxy: behind a load balancer you need trust proxy so the request ip and protocol are the real ones, and the client ip is not the balancer. The signals: a SIGTERM has to drain in flight requests, which means enableShutdownHooks and a container grace period long enough for the slowest request, otherwise every deploy drops traffic. The observability: structured logs with a request id, a health endpoint that checks the database rather than just returning 200, and readiness separate from liveness so a rolling deploy does not send traffic to a process that cannot serve it. Then the boring parts that decide incidents: memory limits set above the real working set, one process per container rather than a cluster module inside it, and migrations run as a separate step before the new version starts. The mistake people make is shipping the development start command with a watcher, which restarts the process on file changes and hides a memory leak until the container is killed.",
 "code": """// production bootstrap: proxy aware, draining, with health that checks the database
import { NestFactory } from "@nestjs/core";
import { Logger } from "@nestjs/common";
import { AppModule } from "./app.module";

async function bootstrap() {
  const app = await NestFactory.create(AppModule, { bufferLogs: true });
  const logger = new Logger("bootstrap");

  app.set("trust proxy", 1);                 // the load balancer is one hop away
  app.enableShutdownHooks();                 // SIGTERM drains instead of dropping
  app.enableCors({
    origin: ["https://app.example.com"],
    credentials: true,
    methods: ["GET", "POST", "PATCH", "DELETE"],
  });

  const port = Number(process.env.PORT ?? 3000);
  await app.listen(port);
  logger.log(`listening on \${port} as \${process.env.NODE_ENV ?? "development"}`);

  for (const signal of ["SIGTERM", "SIGINT"] as const) {
    process.on(signal, async () => {
      logger.log(`\${signal} received, closing`);
      await app.close();
      process.exit(0);
    });
  }
}

void bootstrap();

// health controller: liveness is cheap, readiness checks the dependency
import { Controller, Get, ServiceUnavailableException } from "@nestjs/common";
import { DataSource } from "typeorm";

@Controller()
export class HealthController {
  constructor(private readonly db: DataSource) {}

  @Get("healthz")
  live() {
    return { status: "ok" };
  }

  @Get("readyz")
  async ready() {
    try {
      await this.db.query("select 1");
      return { status: "ready" };
    } catch {
      throw new ServiceUnavailableException("database unreachable");
    }
  }
}""",
})

C.append({
 "name": "Migrations",
 "lang": "ts",
 "body": "A schema change is a deployment, and it needs the same discipline: a file in version control, a review, a run in the pipeline, and a way back. With TypeORM the rule that matters is synchronize false in production, always, because synchronize diffs the entities against the database and applies whatever it thinks is right, which includes dropping a column it no longer sees in an entity. Migrations are explicit files with an up and a down, generated from the entity diff and then edited by a person, and they run as a step before the new application version starts rather than inside the boot of every replica. Zero downtime changes follow expand and contract: add the new column as nullable, deploy code that writes both, backfill in batches, switch reads, then drop the old column in a later release. Never combine a rename with a deploy, since the old and new versions run at the same time during a rolling update and each expects a different schema. Seed data belongs in a migration only when the application cannot start without it. The mistake people make is letting synchronize run in staging, where it hides the missing migration until production is the first place the migration is ever needed.",
 "code": """// an explicit migration with a real down, and a pipeline step that runs it first
import { MigrationInterface, QueryRunner, TableColumn } from "typeorm";

export class AddOrderChannel1709300000000 implements MigrationInterface {
  name = "AddOrderChannel1709300000000";

  public async up(queryRunner: QueryRunner): Promise<void> {
    // expand: nullable, so the old version keeps working during the rolling deploy
    await queryRunner.addColumn(
      "orders",
      new TableColumn({ name: "channel", type: "varchar", length: "32", isNullable: true }),
    );
    await queryRunner.query(
      "CREATE INDEX CONCURRENTLY IF NOT EXISTS orders_channel_idx ON orders (channel)",
    );
    // backfill in batches, so a large table does not lock for minutes
    await queryRunner.query(
      "UPDATE orders SET channel = 'web' WHERE channel IS NULL AND id IN " +
        "(SELECT id FROM orders WHERE channel IS NULL LIMIT 10000)",
    );
  }

  public async down(queryRunner: QueryRunner): Promise<void> {
    await queryRunner.query("DROP INDEX CONCURRENTLY IF EXISTS orders_channel_idx");
    await queryRunner.dropColumn("orders", "channel");
  }
}

// the contract step comes in a later release, once nothing reads the old column
export class DropLegacyChannel1709390000000 implements MigrationInterface {
  public async up(queryRunner: QueryRunner): Promise<void> {
    await queryRunner.dropColumn("orders", "legacy_channel");
  }
  public async down(queryRunner: QueryRunner): Promise<void> {
    await queryRunner.addColumn(
      "orders",
      new TableColumn({ name: "legacy_channel", type: "varchar", isNullable: true }),
    );
  }
}

// pipeline, before the new version starts:
// npx typeorm migration:run -d dist/data-source.js
// and never: synchronize: true in production""",
})

C.append({
 "name": "Microservices transport",
 "lang": "ts",
 "body": "Nest's microservice layer is a transport abstraction: the same handler decorators work over TCP, Redis, NATS, RabbitMQ, Kafka and gRPC, and the transport is a configuration choice at bootstrap. There are two shapes of message and they mean different things. A message pattern is request and response, where the caller waits for a reply, which fits a command such as reserve stock. An event pattern is fire and forget, where the producer does not wait and the consumer may be one of many, which fits a fact such as order placed. Choosing the wrong one is the classic mistake: an event pattern where the caller needed an answer means the caller assumes success and the failure is discovered later. Nest handles serialisation and routing but it does not give you retries, idempotency or ordering guarantees, so those are yours, and a consumer must be idempotent because most transports deliver at least once. Validation does not run automatically on the microservice side, so the same ValidationPipe has to be registered there, and exceptions need a filter that translates them into something the caller can receive. A hybrid application runs HTTP for clients and a microservice listener for internal traffic in one process. The mistake people make is building a distributed system with the same synchronous call graph as the monolith, so every request now waits on five network hops with no timeout.",
 "code": """// one process, two entry points: HTTP for clients, a transport for internal calls
import { NestFactory } from "@nestjs/core";
import { Module, Controller, Injectable } from "@nestjs/common";
import { Transport, MicroserviceOptions, MessagePattern, EventPattern, Payload } from "@nestjs/microservices";
import { AppModule } from "./app.module";

@Injectable()
export class StockService {
  async reserve(sku: string, quantity: number): Promise<{ reserved: boolean }> {
    return { reserved: quantity > 0 && sku.length > 0 };
  }
}

@Controller()
export class StockController {
  constructor(private readonly stock: StockService) {}

  // request and response: the caller waits, so a command belongs here
  @MessagePattern({ cmd: "stock.reserve" })
  async reserve(@Payload() data: { sku: string; quantity: number; orderId: string }) {
    const result = await this.stock.reserve(data.sku, data.quantity);
    return { ...result, orderId: data.orderId };
  }

  // fire and forget: a fact, no reply, and the handler must be idempotent
  @EventPattern("order.placed")
  async onOrderPlaced(@Payload() data: { orderId: string; skus: string[] }) {
    for (const sku of data.skus) {
      await this.stock.reserve(sku, 1);
    }
  }
}

@Module({ controllers: [StockController], providers: [StockService] })
export class StockModule {}

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  app.connectMicroservice<MicroserviceOptions>({
    transport: Transport.RMQ,
    options: {
      urls: [process.env.AMQP_URL ?? "amqp://rabbit.internal:5672"],
      queue: "stock.q",
      queueOptions: { durable: true },
      prefetchCount: 20,
      noAck: false,
    },
  });
  await app.startAllMicroservices();
  await app.listen(Number(process.env.PORT ?? 3000));
}
void bootstrap();""",
})

C.append({
 "name": "GraphQL",
 "lang": "ts",
 "body": "Nest's GraphQL module is code first by default: you decorate classes with ObjectType and Field, resolvers with Resolver and Query or Mutation, and the schema is generated from the TypeScript. That keeps the schema and the types in one place, at the cost of needing a build step to see the schema file. The problem GraphQL introduces that REST does not is the N+1 query: a client asks for fifty orders and each order's customer, and a naive resolver calls the database fifty times, once per parent field. DataLoader is the answer, batching the keys per request tick and caching within the request, and it is not optional at any real scale. Then the things a public GraphQL endpoint needs before it ships: a depth limit and a complexity or cost limit, because a nested query can ask for an exponential amount of work, pagination on every list field rather than an unbounded array, and persisted queries or a query allowlist for mobile clients. Authorisation moves into the field resolver or a guard on the resolver, because the HTTP layer only sees one endpoint. The mistake people make is exposing the ORM entities directly as GraphQL types, which couples the schema to the database and makes every migration a breaking API change.",
 "code": """// code first schema, a resolver, and the DataLoader that removes the N+1
import { Module, Injectable, Scope } from "@nestjs/common";
import { GraphQLModule } from "@nestjs/graphql";
import { ApolloDriver, ApolloDriverConfig } from "@nestjs/apollo";
import { Resolver, Query, Args, ResolveField, Parent, ObjectType, Field, ID, Int } from "@nestjs/graphql";
import DataLoader from "dataloader";

@ObjectType()
export class Customer {
  @Field(() => ID) id!: string;
  @Field() email!: string;
}

@ObjectType()
export class Order {
  @Field(() => ID) id!: string;
  @Field(() => Int) totalCents!: number;
  @Field(() => Customer, { nullable: true }) customer?: Customer;
}

@Injectable({ scope: Scope.REQUEST })
export class CustomerLoader {
  readonly loader: DataLoader<string, Customer>;

  constructor(private readonly db: { customersByIds(ids: string[]): Promise<Customer[]> }) {
    this.loader = new DataLoader(async (ids: readonly string[]) => {
      const rows = await this.db.customersByIds([...ids]);
      const byId = new Map(rows.map((r) => [r.id, r]));
      return ids.map((id) => byId.get(id) ?? new Error(`customer \${id} not found`));
    });
  }
}

@Resolver(() => Order)
export class OrdersResolver {
  constructor(
    private readonly orders: { list(limit: number): Promise<Order[]> },
    private readonly customers: CustomerLoader,
  ) {}

  @Query(() => [Order])
  async orders(@Args("limit", { type: () => Int, defaultValue: 20 }) limit: number) {
    return this.orders.list(Math.min(limit, 100));       // always bounded
  }

  @ResolveField(() => Customer, { nullable: true })
  async customer(@Parent() order: Order & { customerId: string }) {
    return this.customers.loader.load(order.customerId);
  }
}

@Module({
  imports: [
    GraphQLModule.forRoot<ApolloDriverConfig>({
      driver: ApolloDriver,
      autoSchemaFile: "schema.gql",
      sortSchema: true,
      validationRules: [],
    }),
  ],
  providers: [OrdersResolver, CustomerLoader],
})
export class ApiModule {}""",
})

C.append({
 "name": "Swagger and API docs",
 "lang": "ts",
 "body": "The documentation is generated from the code or it is wrong, and Nest makes the generated version cheap: the swagger module reads the controllers and the DTO decorators, builds an OpenAPI document, and serves a UI from it. The detail that decides whether it is useful is the DTO metadata, because a class-validator DTO without ApiProperty produces a schema with no descriptions, no examples and no required flags, so the document technically exists and tells the client nothing. The CLI plugin solves most of it by inferring the properties from the TypeScript types, and the decorators are for the parts inference cannot know: an example, a format, an enum's meaning, a field that is deprecated. Add the auth scheme once with addBearerAuth and mark the controllers, so a reader can actually try a call from the UI. Version the document with the API, and treat a change to it as a change to a public contract, which means reviewing the generated diff. Keep the docs endpoint out of production if the API is not public, or protect it with the same auth as the API. The mistake people make is writing the documentation by hand in a separate file, which is accurate on the day it is written and silently wrong after the second sprint.",
 "code": """// the document is generated from the code, so the decorators are the docs
import { NestFactory } from "@nestjs/core";
import { DocumentBuilder, SwaggerModule, ApiProperty, ApiTags, ApiOperation } from "@nestjs/swagger";
import { Controller, Post, Body } from "@nestjs/common";
import { IsString, IsInt, Min } from "class-validator";

export class CreateOrderDto {
  @ApiProperty({ example: "cust-1041", description: "Customer id from the identity service" })
  @IsString()
  customerId!: string;

  @ApiProperty({ example: 2, minimum: 1 })
  @IsInt()
  @Min(1)
  quantity!: number;
}

@ApiTags("orders")
@Controller("orders")
export class OrdersController {
  @Post()
  @ApiOperation({ summary: "Create an order", description: "Returns the order with its total." })
  create(@Body() dto: CreateOrderDto) {
    return { id: "o-1", ...dto, status: "new" };
  }
}

async function bootstrap(app: any) {
  const config = new DocumentBuilder()
    .setTitle("Orders API")
    .setVersion("1.4.0")
    .addBearerAuth({ type: "http", scheme: "bearer", bearerFormat: "JWT" }, "bearer")
    .addServer("https://api.example.com", "production")
    .build();

  const document = SwaggerModule.createDocument(app, config);
  SwaggerModule.setup("docs", app, document, {
    swaggerOptions: { persistAuthorization: true },
  });

  // keep the schema itself in the build, so a diff shows a breaking change in review
  require("node:fs").writeFileSync("openapi.json", JSON.stringify(document, null, 2));
}
void bootstrap;""",
})

C.append({
 "name": "API versioning",
 "lang": "ts",
 "body": "Nest supports URI, header, media type and custom versioning, and the choice is mostly about who the clients are. URI versioning is the one to pick for a public API because it is visible in logs, cacheable, and impossible to get wrong in a browser or a curl command. Header or media type versioning keeps URLs stable for clients that negotiate, at the cost of being invisible in a log line and easy to forget in a proxy cache key. Whichever you pick, the module gives you per controller and per route version control, a neutral version for endpoints that never change such as health, and a default version for everything that does not declare one. The part that matters more than the mechanism is the policy: a version is a promise, deprecation is announced with a sunset header and a date, and the old version is removed on a schedule rather than when someone notices the traffic is low. Version the behaviour, not the implementation, so a rewrite that keeps the contract does not need a new version. The mistake people make is versioning every change, which produces six live versions of the same endpoint and a client that pins to the oldest one forever.",
 "code": """// URI versioning, per controller, with a neutral version for health
import { NestFactory } from "@nestjs/core";
import { VersioningType, VERSION_NEUTRAL, Controller, Get, Post, Body } from "@nestjs/common";
import { AppModule } from "./app.module";

@Controller({ path: "orders", version: "1" })
export class OrdersV1Controller {
  @Get()
  list() {
    return [{ id: "o-1", total: 4200 }];        // v1 shape, total in cents as a number
  }
}

@Controller({ path: "orders", version: "2" })
export class OrdersV2Controller {
  @Get()
  list() {
    return [{ id: "o-1", total: { amount: 4200, currency: "INR" } }];   // v2 shape
  }

  @Post()
  create(@Body() body: { customerId: string }) {
    return { id: "o-2", customerId: body.customerId };
  }
}

@Controller({ path: "health", version: VERSION_NEUTRAL })
export class HealthController {
  @Get()
  check() {
    return { status: "ok" };
  }
}

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  app.enableVersioning({
    type: VersioningType.URI,
    defaultVersion: "1",
    prefix: "v",
  });
  await app.listen(3000);
}
void bootstrap;

// GET /v1/orders, GET /v2/orders, GET /health (no version in the path)""",
})

C.append({
 "name": "CORS and security headers",
 "lang": "ts",
 "body": "Two different browser protections, often confused. CORS decides whether a page on another origin may read a response, and it is enforced by the browser, so a request can still arrive even when the response is blocked. Security headers decide what the browser is allowed to do with your page at all. In Nest, enableCors takes an origin allowlist, credentials, methods and allowed headers, and the allowlist must be exact origins rather than a wildcard if cookies are involved, because a wildcard with credentials is refused by the browser and a reflected origin is a vulnerability. Helmet sets the headers that matter: HSTS so the first request is not downgraded, a content security policy that stops injected script from running, frame options against clickjacking, and nosniff so a JSON response is not interpreted as something else. Then the cookie settings on top: HttpOnly, Secure, SameSite, and a CSRF token for state changing requests that rely on a cookie. Rate limiting is the last piece, and it belongs at the edge or in a throttler guard, not in a hand written counter. The mistake people make is adding a permissive CORS origin because a frontend on a staging domain was blocked, which turns every site into an allowed caller for an API that authenticates with cookies.",
 "code": """// an exact origin allowlist, helmet headers, and a throttler in front
import { NestFactory } from "@nestjs/core";
import helmet from "helmet";
import { AppModule } from "./app.module";
import { ThrottlerModule, ThrottlerGuard } from "@nestjs/throttler";
import { Module } from "@nestjs/common";
import { APP_GUARD } from "@nestjs/core";

async function bootstrap() {
  const app = await NestFactory.create(AppModule);

  app.use(
    helmet({
      contentSecurityPolicy: {
        directives: {
          defaultSrc: ["'self'"],
          scriptSrc: ["'self'"],
          connectSrc: ["'self'", "https://api.example.com"],
          imgSrc: ["'self'", "data:"],
          frameAncestors: ["'none'"],
        },
      },
      hsts: { maxAge: 31536000, includeSubDomains: true, preload: true },
      referrerPolicy: { policy: "strict-origin-when-cross-origin" },
    }),
  );

  app.enableCors({
    origin: ["https://app.example.com", "https://admin.example.com"],
    credentials: true,
    methods: ["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allowedHeaders: ["Content-Type", "Authorization", "X-CSRF-Token"],
    maxAge: 600,
  });

  await app.listen(3000);
}
void bootstrap();

@Module({
  imports: [ThrottlerModule.forRoot([{ ttl: 60_000, limit: 100 }])],
  providers: [{ provide: APP_GUARD, useClass: ThrottlerGuard }],
})
export class SecurityModule {}""",
})

C.append({
 "name": "Monorepo structure",
 "lang": "ts",
 "body": "A monorepo pays off when several applications share code that changes together, and it costs you a build graph, so the decision is about whether that sharing is real. Nest supports it directly: a nest-cli.json with a projects map, applications under apps and shared libraries under libs, and each library published internally as a path alias that the compiler resolves. The discipline that keeps it healthy is that a library has one reason to exist and a narrow exported surface, and an application never imports another application's source. Shared code that only one app uses belongs inside that app until a second consumer appears, because moving it to a library early creates a dependency that is hard to delete later. Builds need to be scoped, so a change to one library does not rebuild and redeploy every application, which is what Nx or a task runner with a dependency graph gives you, along with a cache that makes CI tolerable. Keep one lockfile at the root, or you get two versions of the same dependency in one process. The mistake people make is a libs folder that becomes a dumping ground where every library imports every other, so the build graph is a complete graph and every change touches everything.",
 "code": """// one build graph, two applications, one shared library with a narrow surface
{
  "collection": "@nestjs/schematics",
  "sourceRoot": "apps/api/src",
  "monorepo": true,
  "root": "apps/api",
  "compilerOptions": { "webpack": true, "tsConfigPath": "apps/api/tsconfig.app.json" },
  "projects": {
    "api": { "type": "application", "root": "apps/api", "entryFile": "main" },
    "worker": { "type": "application", "root": "apps/worker", "entryFile": "main" },
    "orders": {
      "type": "library",
      "root": "libs/orders",
      "entryFile": "index",
      "compilerOptions": { "tsConfigPath": "libs/orders/tsconfig.lib.json" }
    }
  }
}

// libs/orders/src/index.ts: the entire public surface of the library
export { OrdersModule } from "./orders.module";
export { OrdersService } from "./orders.service";
export type { Order, CreateOrderInput } from "./orders.types";
// OrdersRepository stays internal: it is not exported, so no app can import it

// tsconfig.json: one path alias per library, resolved by the compiler and the bundler
{
  "compilerOptions": {
    "baseUrl": ".",
    "paths": {
      "@app/orders": ["libs/orders/src/index.ts"],
      "@app/orders/*": ["libs/orders/src/*"]
    }
  }
}

// apps/worker/src/app.module.ts: the worker imports the library, never the api app
import { Module } from "@nestjs/common";
import { OrdersModule } from "@app/orders";

@Module({ imports: [OrdersModule] })
export class WorkerModule {}

// pipeline: build only what changed
// npx nest build api
// npx nest build worker""",
})

PAGE["concepts"] = C

PAGE["mistakes"].extend([
 {
  "title": "synchronize true in production",
  "wrong": "The TypeORM connection runs with synchronize enabled because it is convenient in development, and the first deploy after an entity rename drops the old column and its data.",
  "right": "synchronize false everywhere except a throwaway local database, with explicit migrations that run as a pipeline step before the new version starts.",
  "why": "synchronize makes the database match the entities it can see, which means anything it cannot see looks like something to delete. It is not a migration tool, it is a destructive diff.",
 },
 {
  "title": "A request scoped provider deep in the graph",
  "wrong": "One repository is annotated with the request scope to get the current tenant, and now the repository, its service, its controller and everything that injects them are rebuilt on every request.",
  "right": "A singleton provider that reads the request context from AsyncLocalStorage, so the graph is built once and the tenant is read per call.",
  "why": "Scope bubbles up the injection chain, so one annotation quietly makes a large part of the graph per request. It is a performance change hidden in a single line.",
 },
 {
  "title": "Authorisation in an interceptor",
  "wrong": "The tenant check sits in an interceptor because interceptors can read the handler, so the request is fully parsed and validated before it is rejected.",
  "right": "A guard for the decision, because guards run before the handler and can stop the request with a 403 before any work is done.",
  "why": "Order decides cost. A guard rejects early; an interceptor has already paid for parsing, and it can only replace the result, not prevent the handler from running.",
 },
])

PAGE["interview"].extend([
 {"q": "What actually enforces a module boundary in Nest?",
  "a": "The exports array. A provider that is not exported cannot be injected outside the module that declares it, so the imports and exports lists are the public surface. A global module is the escape hatch for config and database, and using it for domain services turns the boundaries into decoration."},
 {"q": "Where does authorisation belong, and why not an interceptor?",
  "a": "In a guard, because guards run before the handler and before pipes, can read the handler metadata, and can refuse the request without doing any work. An interceptor runs after the guard and wraps the handler, so it can time or transform the result, but using it for authorisation means the request is already parsed and the handler may already have run."},
 {"q": "How do you keep per request context without making the graph request scoped?",
  "a": "AsyncLocalStorage: a singleton store set in a middleware or interceptor, read by any provider through a small service. The injection graph stays singleton, so nothing is rebuilt per request, and the tenant or request id is available without threading it through every function signature."},
 {"q": "What does a zero downtime migration look like?",
  "a": "Expand and contract. Add the new column as nullable in one release, deploy code that writes both, backfill in batches, switch reads, then drop the old column in a later release. Never rename in a single step, because old and new versions run together during a rolling deploy and each expects a different schema."},
 {"q": "A GraphQL query is slow because of N+1. What is the fix?",
  "a": "A DataLoader per request that batches the keys requested in the same tick and caches within the request, so fifty order resolvers produce one customer query. Then bound the query itself with a depth limit and a cost limit, and paginate every list field, because a nested query can otherwise ask for an unbounded amount of work."},
 {"q": "How do you version a public Nest API without accumulating versions forever?",
  "a": "URI versioning for visibility, a version declared per controller, and a neutral version for endpoints like health. Then a policy: a version is a contract, deprecation is announced with a sunset header and a date, and the old version is removed on a schedule. Version behaviour, not implementation, so a rewrite that keeps the contract does not add a version."},
 {"q": "What does a monorepo need before it is worth it?",
  "a": "A real shared code need, a dependency graph with scoped builds so a change to one library does not rebuild everything, one lockfile at the root, and libraries with narrow exported surfaces. Without the build graph and the boundaries, a monorepo is a folder that makes every change touch everything."},
])

INTERVIEW_KINDS.extend(["fundamentals", "practical", "practical", "practical", "practical", "system design", "system design"])

PAGE["concepts"][14]["code"] = '''// one build graph, two applications, one shared library with a narrow surface

// nest-cli.json at the repo root
const nestCliJson = {
  collection: "@nestjs/schematics",
  sourceRoot: "apps/api/src",
  monorepo: true,
  root: "apps/api",
  compilerOptions: { webpack: true, tsConfigPath: "apps/api/tsconfig.app.json" },
  projects: {
    api: { type: "application", root: "apps/api", entryFile: "main" },
    worker: { type: "application", root: "apps/worker", entryFile: "main" },
    orders: {
      type: "library",
      root: "libs/orders",
      entryFile: "index",
      compilerOptions: { tsConfigPath: "libs/orders/tsconfig.lib.json" },
    },
  },
} as const;

// libs/orders/src/index.ts: the entire public surface of the library
export { OrdersModule } from "./orders.module";
export { OrdersService } from "./orders.service";
export type { Order, CreateOrderInput } from "./orders.types";
// OrdersRepository stays internal: it is not exported, so no app can import it

// tsconfig.json: one path alias per library, resolved by the compiler and the bundler
const tsconfigPaths = {
  compilerOptions: {
    baseUrl: ".",
    paths: {
      "@app/orders": ["libs/orders/src/index.ts"],
      "@app/orders/*": ["libs/orders/src/*"],
    },
  },
} as const;

// apps/worker/src/app.module.ts: the worker imports the library, never the api app
import { Module } from "@nestjs/common";
import { OrdersModule } from "@app/orders";

@Module({ imports: [OrdersModule] })
export class WorkerModule {}

console.log(
  "projects:", Object.keys(nestCliJson.projects),
  "aliases:", Object.keys(tsconfigPaths.compilerOptions.paths),
);'''
