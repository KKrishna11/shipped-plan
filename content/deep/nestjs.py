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
    'concepts': [
        {'name': 'Modules: the unit of structure',
         'body': 'A module is a class with a decorator that lists what it owns and what it exposes. Controllers handle HTTP, providers hold logic, imports bring in other modules, exports decide what other modules may use. That last part is the whole point: a provider that is not exported cannot be reached from another module, so the dependency graph is explicit. Feature modules per domain, one shared module for the database and config, and a root module that imports them. If two modules need each other, the design is usually wrong.',
         'code': '''@Module({
  imports: [DatabaseModule, AuthModule],
  controllers: [OrdersController],
  providers: [OrdersService, OrdersRepository],
  exports: [OrdersService],      // only this is reachable from outside
})
export class OrdersModule {}

@Module({ imports: [OrdersModule, TenantsModule] })
export class AppModule {}''', 'lang': 'ts'},
        {'name': 'Providers and the container',
         'body': 'A provider is a class the container constructs and injects where it is asked for. The default scope is a singleton: one instance per process, created at boot, shared by every request. That is the right default for a service, a repository or a client, and it is why you must not keep per-request state on a singleton. Injection is by constructor type, or by a token when the dependency is an interface or a value. Custom providers exist for exactly that: a token mapped to a factory, a value, or an existing class.',
         'code': '''@Injectable()
export class OrdersService {
  constructor(
    private readonly repo: OrdersRepository,
    @Inject("PAYMENTS") private readonly payments: PaymentsClient,
  ) {}

  async create(dto: CreateOrderDto, userId: string) { ... }
}

@Module({
  providers: [
    OrdersService,
    { provide: "PAYMENTS", useFactory: (cfg: ConfigService) => new PaymentsClient(cfg.get("PAY_KEY")), inject: [ConfigService] },
  ],
})
export class OrdersModule {}''', 'lang': 'ts'},
        {'name': 'Controllers, DTOs and validation',
         'body': 'A controller maps a route to a method and should do three things: take the validated input, call one provider, return the result. Validation belongs in a DTO class with decorators, enforced by a global ValidationPipe with whitelist and transform on, so unknown fields are stripped and types are converted. The pipe returns a 400 with the failing fields, which is the Nest equivalent of a 422 in other stacks. Keep the response out of the controller when it needs shaping: a serializer or an interceptor is the place.',
         'code': '''export class CreateOrderDto {
  @IsArray() @ArrayMinSize(1) items: ItemDto[];
  @IsOptional() @IsString() @MaxLength(40) coupon?: string;
}

@Controller("orders")
export class OrdersController {
  constructor(private readonly orders: OrdersService) {}

  @Post()
  @HttpCode(201)
  create(@Body() dto: CreateOrderDto, @CurrentUser() user: User) {
    return this.orders.create(dto, user.id);      // one call, no logic here
  }
}

// main.ts
app.useGlobalPipes(new ValidationPipe({ whitelist: true, transform: true }));''', 'lang': 'ts'},
        {'name': 'The request lifecycle: guards, pipes, interceptors, filters',
         'body': 'A request passes through middleware, then guards, then interceptors, then pipes, then the handler, then interceptors again, and an exception filter catches anything thrown. Each has one job: a guard answers yes or no before the handler runs, a pipe transforms or validates a value, an interceptor wraps the call so it can time it, log it or map the result, and a filter turns an exception into a response. Putting logic in the wrong one is the most common structural mistake: authorisation in an interceptor runs after the guard should have rejected, and validation in a controller bypasses the pipe.',
         'code': '''@Injectable()
export class TenantGuard implements CanActivate {
  constructor(private readonly tenants: TenantsService) {}
  async canActivate(ctx: ExecutionContext): Promise<boolean> {
    const req = ctx.switchToHttp().getRequest();
    const tenant = await this.tenants.bySlug(req.headers["x-tenant"]);
    if (!tenant) throw new NotFoundException("tenant");
    req.tenant = tenant;                 // available to every provider downstream
    return true;
  }
}

@UseGuards(JwtGuard, TenantGuard)
@Controller("orders")
export class OrdersController {}''', 'lang': 'ts'},
        {'name': 'Scopes: why the request scope is a trap',
         'body': 'Three scopes: singleton (default), request and transient. A request-scoped provider is constructed per request, and everything that injects it becomes request-scoped too, which means a new instance of the whole chain on every request. That is fine for a per-request tenant context and expensive for a service that wraps a database pool. The usual fix is to keep singletons and pass request data as arguments, or use AsyncLocalStorage for context that genuinely has to travel. Reach for the request scope when the alternative is threading a value through fifteen signatures, not before.',
         'code': '''@Injectable({ scope: Scope.REQUEST })
export class TenantContext {
  constructor(@Inject(REQUEST) private readonly req: Request) {}
  get tenantId() { return this.req.tenant.id; }
}

// everything that injects TenantContext is now request-scoped too:
// one instance per request, all the way down the chain''', 'lang': 'ts'},
        {'name': 'Config, database and the boot order',
         'body': 'Config is a provider, not a global read of process.env scattered through the code. Validate it at boot so a missing variable fails the deploy rather than the first request, and inject it where it is needed. The database module exports one connection or one client, and every repository injects it, so there is a single pool with a known size. Anything that must run before the server accepts traffic belongs in a lifecycle hook, and anything that must close on shutdown belongs in one too, so a rolling deploy does not cut a query in half.',
         'code': '''@Module({
  imports: [ConfigModule.forRoot({ isGlobal: true, validate: validateEnv })],
  providers: [
    {
      provide: "DB",
      useFactory: async (cfg: ConfigService) => {
        const pool = new Pool({ connectionString: cfg.getOrThrow("DATABASE_URL"), max: 10 });
        return pool;
      },
      inject: [ConfigService],
    },
  ],
  exports: ["DB"],
})
export class DatabaseModule {}''', 'lang': 'ts'},
        {'name': 'Testing with the testing module',
         'body': 'The container is what makes testing pleasant: `Test.createTestingModule` builds a module graph with the providers you choose, and `.overrideProvider(token).useValue(fake)` replaces a dependency without touching the code under test. Unit tests build the provider alone; integration tests build the module with a real database or a container; end-to-end tests drive the HTTP layer with supertest. The habit that pays is overriding the token rather than monkey-patching, because a token is a seam the framework already gives you.',
         'code': '''const moduleRef = await Test.createTestingModule({
  providers: [OrdersService, { provide: OrdersRepository, useValue: fakeRepo }],
}).compile();

const service = moduleRef.get(OrdersService);

// e2e: the whole app, real HTTP
const app = moduleRef.createNestApplication();
await app.init();
await request(app.getHttpServer()).post("/orders").send(body).expect(201);''', 'lang': 'ts'},
        {'name': 'Deployment: what changes in production',
         'body': 'Nest compiles to plain JavaScript, so production runs `node dist/main.js` behind a process manager or in a container. Three settings decide whether it behaves: trust proxy so client IPs and rate limits are correct, a body size limit, and a shutdown hook that stops accepting connections and closes the pool. Health checks should test the database, not just return 200. And the number of instances multiplies every singleton, which matters for anything holding state in memory: a cache that lives in one process is a bug the moment there are two.',
         'code': '''const app = await NestFactory.create(AppModule);
app.set("trust proxy", 1);
app.use(json({ limit: "100kb" }));
app.enableShutdownHooks();
await app.listen(3000, "0.0.0.0");''', 'lang': 'ts'},
    ],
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
             {'text': 'Keep the pool a singleton and pass the tenant id into the methods that need it.', 'code': '''async create(dto: CreateOrderDto, tenantId: string) { ... }'''},
             {'text': 'Where threading the value is genuinely painful, use AsyncLocalStorage instead of the request scope, so singletons stay singletons.', 'code': '''const als = new AsyncLocalStorage<Tenant>();
// guard: als.run(tenant, () => next.handle())'''},
         ],
         'final': 'One pool, singletons all the way down, and the tenant still available where it is needed. The lesson is that the request scope is contagious: it changes the lifetime of everything it touches.'},
        {'title': 'A test suite that runs in seconds with the container',
         'problem': 'Tests needed a real Postgres and a running server, took three minutes and failed on a fresh machine. The team stopped running them before pushing, and the CI failures were always the same two tests.',
         'steps': [
             {'text': 'Build the provider under test with fakes injected through tokens.', 'code': '''const m = await Test.createTestingModule({ providers: [OrdersService, { provide: OrdersRepository, useValue: fake }] }).compile();'''},
             {'text': 'Override the database token for e2e tests, so the HTTP layer is real and the database is not.', 'code': '''.overrideProvider("DB").useValue(fakeDb)'''},
             {'text': 'Keep one integration test against a real database, tagged, for the SQL a fake cannot prove.', 'code': '''describe.skipIf(!process.env.PG)("integration", () => { ... })'''},
         ],
         'final': 'The unit and e2e suites run in seconds with no infrastructure, and one tagged test covers the SQL. That is the whole benefit of the container: the seams already exist, so tests do not need to invent them.'},
    ],
    'mistakes': [
        {'title': 'Business logic in a controller',
         'wrong': '''@Post()
async create(@Body() dto: CreateOrderDto) {
  const stock = await this.db.query("select ...");   // logic and SQL in the controller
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
            {"text": "Keep one integration test against a real database, tagged and skipped without a connection string.", "code": "describe.skipIf(!process.env.PG)(...)"},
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
