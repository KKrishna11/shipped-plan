# -*- coding: utf-8 -*-
"""Deep page: .NET."""
from diagrams import chain, steps

PAGE = {
 'title': '.NET',
 'standfirst': '.NET is the platform under C#: a runtime, a build system, a web stack and a container story. This page is about the parts you configure and deploy, which is where most production incidents actually live.',
 'what': {
  'plain': '.NET is a cross platform runtime and framework: the CLR executes compiled IL, the SDK builds projects from a .csproj, ASP.NET Core serves HTTP through a middleware pipeline, and the generic host owns configuration, dependency injection, logging and shutdown. .NET 10 is the current LTS release (November 2025, supported to November 2028) and .NET 11 shipped in November 2026 as a standard term release.',
  'picture': 'A service container is 1.2GB and takes 40 seconds to start, because the image is the SDK rather than the runtime. The same publish, with the right base image and a self contained or framework dependent build, is 110MB and starts in two seconds. Nothing about the application changed.',
  'aside': 'The platform rewards knowing which knob belongs where: configuration in the host, lifetimes in the container, health in the pipeline, and the runtime in the image. Get one of those wrong and the symptom shows up somewhere else.',
 },
 'why': {
  'problem': 'A C# developer who only knows the language cannot ship: they cannot explain why a service takes 40 seconds to start, why a scoped service in a singleton breaks under load, or why the container works locally and dies on deploy. Those are platform questions, and they are the ones asked in interviews for backend roles.',
  'before': 'Before .NET Core, .NET meant Windows, IIS and a global assembly cache, and deployment was copying files to a server someone else configured. The rewrite made it cross platform, side by side installable, container first and configured by code, which is why a .NET service today looks like any other modern backend.',
  'aside': 'The trade: you get one of the most complete standard libraries and a mature runtime, and you take on a platform with a lot of surface: hosting, DI, options, EF Core, health checks. Most of the surface exists because someone had the production problem first.',
 },
 'concepts': [
  {'name': 'The runtime: IL, JIT, AOT and the SDK',
   'body': 'C# compiles to IL, not machine code. The CLR loads an assembly, JITs each method the first time it runs, and tiered compilation starts with a fast unoptimised version and re-JITs the hot ones. That is why the first requests are slower than the steady state, and why a warmup matters. ReadyToRun ships precompiled code to cut startup, NativeAOT compiles the whole app ahead of time for fast start and small images at the cost of reflection and dynamic loading. The SDK builds and runs; the runtime only runs. Confusing the two is the most common container mistake.',
   'lang': 'bash',
   'code': """dotnet --info                 # SDKs and runtimes installed on this machine
dotnet new web -o api && cd api
dotnet run                    # builds and runs with the SDK
dotnet publish -c Release -o out
# out/ contains your dll plus dependencies: this is what the runtime needs

# framework dependent: small, needs the runtime installed
dotnet publish -c Release -r linux-x64 --self-contained false

# self contained: bigger, needs nothing installed
dotnet publish -c Release -r linux-x64 --self-contained true

# Native AOT: fastest start, smallest image, and no runtime JIT
dotnet publish -c Release -r linux-x64 -p:PublishAot=true

# the error you get when the runtime is missing:
# The framework 'Microsoft.AspNetCore.App', version '10.0.0' was not found.""",
  },
  {'name': 'Projects, NuGet and dependency hygiene',
   'body': 'A modern project file is small: an SDK attribute, a target framework, and package references. The SDK decides the defaults (implicit usings, nullable, the build targets), so the .csproj is mostly a list of decisions you made. NuGet resolution is transitive, which means one direct reference can pull in twenty packages, and version conflicts are resolved by "nearest wins", which is not always the version you expected. Central package management (Directory.Packages.props) and a lock file are how a team keeps two services on the same version of a library on purpose.',
   'lang': 'xml',
   'code': """<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <TreatWarningsAsErrors>true</TreatWarningsAsErrors>
    <InvariantGlobalization>false</InvariantGlobalization>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Microsoft.EntityFrameworkCore" Version="10.0.0" />
    <PackageReference Include="Serilog.AspNetCore" Version="8.0.3" />
  </ItemGroup>
</Project>

<!-- Directory.Packages.props: one version per package, for every project -->
<Project>
  <PropertyGroup><ManagePackageVersionsCentrally>true</ManagePackageVersionsCentrally></PropertyGroup>
  <ItemGroup><PackageVersion Include="Microsoft.EntityFrameworkCore" Version="10.0.0" /></ItemGroup>
</Project>

<!-- dotnet list package --include-transitive    what you actually ship -->""",
  },
 ],
}

PAGE['concepts'] += [
  {'name': 'The ASP.NET Core pipeline: middleware, routing and endpoints',
   'body': 'A request enters a chain of middleware and each one can act, pass it on, or stop it. Order is the design: an exception handler has to be first to catch everything, authentication before authorization, routing before anything that reads an endpoint. Endpoint routing matches the URL to an endpoint and then runs the endpoint, which in a minimal API is a delegate and in a controller is an action with filters around it. Middleware is for cross cutting concerns; filters are for things that need to know which action is running.',
   'lang': 'csharp',
   'code': """var app = builder.Build();

app.UseExceptionHandler("/error");      // first: catches everything below it
app.UseHttpsRedirection();
app.UseRouting();                       // match the endpoint
app.UseAuthentication();                // who are you
app.UseAuthorization();                 // may you
app.MapGet("/orders/{id}", async (string id, IOrderService svc, CancellationToken ct) =>
    await svc.GetAsync(id, ct) is { } order ? Results.Ok(order) : Results.NotFound());
app.MapHealthChecks("/health");

app.Run();

// custom middleware is a function: take the next delegate, do something, call it
app.Use(async (ctx, next) =>
{
    var sw = Stopwatch.StartNew();
    await next();
    if (sw.ElapsedMilliseconds > 500)
        app.Logger.LogWarning("slow {Path} {Ms}ms", ctx.Request.Path, sw.ElapsedMilliseconds);
});

// order mistakes you can see in the logs: authorization before authentication
// returns 401 for every authenticated request, and the endpoint looks broken""",
  },
  {'name': 'Configuration and options, validated at startup',
   'body': 'Configuration is a layered set of providers: appsettings.json, then appsettings.{Environment}.json, then environment variables, then user secrets in development, and the last one that has a value wins. Binding it to a typed object with the options pattern is what turns a string lookup into something the compiler and a validator can check. ValidateOnStart is the important flag: it turns a missing connection string into a failed deploy instead of a failed request at 3am. IOptions is a singleton snapshot, IOptionsSnapshot is per request, IOptionsMonitor gives you change notifications.',
   'lang': 'csharp',
   'code': """builder.Services.AddOptions<PricingOptions>()
    .Bind(builder.Configuration.GetSection("Pricing"))
    .Validate(o => o.BaseUrl.StartsWith("https://"), "Pricing:BaseUrl must be https")
    .ValidateOnStart();                      // fail at boot, not on first request

public sealed class PricingOptions
{
    public required string BaseUrl { get; init; }
    public int TimeoutSeconds { get; init; } = 5;
}

public sealed class PricingClient(HttpClient http, IOptions<PricingOptions> opts)
{
    private readonly PricingOptions _o = opts.Value;
}

// precedence, highest last: env vars beat appsettings, which is how containers work
// Pricing__BaseUrl=https://pricing.internal    double underscore nests

// the failure this prevents, which otherwise appears in production only:
// Application startup exception: OptionsValidationException: Pricing:BaseUrl must be https""",
  },
  {'name': 'Hosting, lifetimes and background work',
   'body': 'The generic host owns the container, the configuration, the logging and the shutdown. Every service has a lifetime: transient is a new instance per resolution, scoped is one per request, singleton is one for the process. The scope is created per HTTP request, which is why a DbContext is scoped and why a singleton that takes one is a bug the container will catch in development if you enable scope validation. Background work is an IHostedService or a BackgroundService, started with the host, cancelled on shutdown, and given its own scope because it does not have a request to borrow one from.',
   'lang': 'csharp',
   'code': """builder.Services.AddScoped<IOrderService, OrderService>();     // per request
builder.Services.AddSingleton<IClock, SystemClock>();           // process
builder.Services.AddTransient<IEmailSender, SmtpSender>();      // per resolution
builder.Services.AddHostedService<OutboxPublisher>();           // starts with the host

builder.Host.UseDefaultServiceProvider(o =>
{
    o.ValidateScopes = true;              // a singleton taking a scoped service fails fast
    o.ValidateOnBuild = true;
});

public sealed class OutboxPublisher(IServiceScopeFactory scopes, ILogger<OutboxPublisher> log)
    : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            using var scope = scopes.CreateScope();      // no request to borrow from
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            await PublishBatch(db, ct);
            await Task.Delay(TimeSpan.FromSeconds(5), ct);
        }
    }
}

// the error you get without the scope:
// InvalidOperationException: Cannot consume scoped service 'AppDbContext' from singleton""",
  },
  {'name': 'Data access: EF Core, migrations and pooling',
   'body': 'EF Core is an ORM with a query provider: LINQ becomes SQL, and where it cannot translate, it either throws or evaluates in memory, which is the difference between a fast page and a table scan. The DbContext is a unit of work with a change tracker, scoped to the request, and pooling it with AddDbContextPool avoids reallocating that tracker per request. Migrations are code: dotnet ef migrations add generates them, and a deploy applies them with a script you reviewed, not with EnsureCreated in production. AsNoTracking for reads you do not intend to update is the single cheapest win in most applications.',
   'lang': 'csharp',
   'code': """builder.Services.AddDbContextPool<AppDbContext>(o =>
    o.UseNpgsql(builder.Configuration.GetConnectionString("Db"), npgsql =>
        npgsql.EnableRetryOnFailure(3)));

public sealed class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<Order> Orders => Set<Order>();
    protected override void OnModelCreating(ModelBuilder b) =>
        b.Entity<Order>().HasIndex(o => new { o.CustomerId, o.CreatedAt });
}

// reads that do not need change tracking
var rows = await db.Orders.AsNoTracking()
    .Where(o => o.Status == Status.Open)
    .Select(o => new { o.Id, o.Total })
    .ToListAsync(ct);

// migrations are a build artefact you review
// dotnet ef migrations add AddOrderIndex
// dotnet ef migrations script --idempotent -o migrate.sql   <- what the deploy runs
// never: db.Database.EnsureCreated() in production""",
  },
  {'name': 'Observability: logging, health checks and metrics',
   'body': 'ILogger is structured logging: you pass a message template and values, and the provider decides the format, so the values stay searchable instead of being glued into a string. Health checks are two different questions and should be two endpoints: liveness answers "is the process alive" and readiness answers "can it serve traffic", which means the database and the dependencies. Metrics and traces come from System.Diagnostics.Activity and OpenTelemetry, and dotnet-counters gives you the runtime numbers without any code. The mistake is one health endpoint that checks everything, so a slow dependency restarts every pod.',
   'lang': 'csharp',
   'code': """builder.Services.AddHealthChecks()
    .AddNpgSql(cs, name: "db", tags: ["ready"])
    .AddUrlGroup(new Uri(cfg.PricingBaseUrl), name: "pricing", tags: ["ready"]);

app.MapHealthChecks("/health/live", new HealthCheckOptions { Predicate = _ => false });
app.MapHealthChecks("/health/ready", new HealthCheckOptions
{
    Predicate = c => c.Tags.Contains("ready"),
    ResponseWriter = UIResponseWriter.WriteHealthCheckUIResponse
});

// structured logging: the values are fields, not string fragments
logger.LogInformation("order {OrderId} placed by {CustomerId} for {Total}",
    order.Id, order.CustomerId, order.Total);

// runtime numbers, no code, no agent
// dotnet-counters monitor -p $PID --counters System.Runtime,Microsoft.AspNetCore.Hosting

// and a trace span for the outbound call, so a dependency failure looks like one
using var activity = ActivitySource.StartActivity("pricing.fetch");""",
  },
]

PAGE['concepts'] += [
  {'name': 'Build and deploy: publish modes, containers and what breaks',
   'body': 'dotnet publish is the deploy artefact: Release configuration, a target runtime, and a decision about self contained versus framework dependent. The container decision is the same decision twice: build in an SDK image, run in the ASP.NET runtime image, and copy only the published output. Multi stage builds keep the image small and the build tools out of production. What breaks in deployment is predictable: the wrong base image version, configuration that was only ever set in appsettings.Development.json, a health check path that does not exist, and a migration that runs at startup on every replica at once.',
   'lang': 'dockerfile',
   'code': """# build stage: the SDK, where the compiler lives
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY *.csproj ./
RUN dotnet restore
COPY . .
RUN dotnet publish -c Release -o /app --no-restore

# runtime stage: the ASP.NET runtime only, no SDK, no source
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
WORKDIR /app
COPY --from=build /app .
ENV ASPNETCORE_URLS=http://+:8080 \\
    ASPNETCORE_ENVIRONMENT=Production \\
    DOTNET_RUNNING_IN_CONTAINER=true
USER $APP_UID
EXPOSE 8080
ENTRYPOINT ["dotnet", "api.dll"]

# the size difference, same app: sdk base 1.2GB, aspnet base about 110MB
# and the startup difference: JIT of a large app on a cold container""",
  },
]

PAGE['worked'] = [
  {'title': 'The service that took 40 seconds to start and 1.2GB to ship',
   'problem': 'A team containerised an API with a single stage Dockerfile that started from the SDK image, copied the source, and ran dotnet run. Every deploy took 40 seconds before the first request succeeded, the image was 1.2GB, and the readiness probe timed out under a rolling deploy.',
   'steps': [
    {'text': 'Measure the image and the startup, because both are visible before you change anything.',
     'code': """docker images api --format '{{.Size}}'      # 1.21GB
docker run --rm api time dotnet api.dll      # 38.4s to first response"""},
    {'text': 'Split the build: SDK stage to publish, runtime stage to run, and copy only the output.',
     'code': """FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
RUN dotnet publish -c Release -o /app
FROM mcr.microsoft.com/dotnet/aspnet:10.0
COPY --from=build /app ."""},
    {'text': 'Cut startup further with ReadyToRun, which precompiles the hot paths for the target platform.',
     'code': """dotnet publish -c Release -r linux-x64 -p:PublishReadyToRun=true"""},
    {'text': 'Re-measure the same two numbers, then the probe that was timing out.',
     'code': """# image 1.21GB -> 112MB, startup 38.4s -> 1.9s
# readiness probe: 3/3 passing within the first 5 seconds of a rolling deploy"""},
    {'text': 'Add the check to CI: fail the build if the image exceeds a size budget or the startup exceeds a limit.',
     'code': """test $(docker inspect -f '{{.Size}}' api) -lt 200000000"""}],
   'final': 'A multi stage build, ReadyToRun for startup, and two budgets in CI so the next 1.2GB image fails a pull request instead of a deploy.'},
  {'title': 'The deploy that started with an empty connection string',
   'problem': 'A service read its connection string from configuration and validated nothing. A new environment was created with the config file copied but one environment variable missing. The app started, health checks passed because they only checked the process, and every request that touched the database returned 500 for eleven minutes until someone read the logs.',
   'steps': [
    {'text': 'Reproduce it locally by starting with the variable unset, which is the test nobody ran.',
     'code': """ASPNETCORE_ENVIRONMENT=Production dotnet api.dll
# Application started. Press Ctrl+C to shut down.
# then: Npgsql.NpgsqlException: The ConnectionString property has not been initialized."""},
    {'text': 'Bind the configuration to a typed object and validate it at startup.',
     'code': """builder.Services.AddOptions<DbOptions>()
    .Bind(builder.Configuration.GetSection("Db"))
    .Validate(o => !string.IsNullOrWhiteSpace(o.ConnectionString), "Db:ConnectionString required")
    .ValidateOnStart();"""},
    {'text': 'Make readiness actually check the dependency, and leave liveness to the process.',
     'code': """builder.Services.AddHealthChecks().AddNpgSql(cs, tags: ["ready"]);
app.MapHealthChecks("/health/ready", new() { Predicate = c => c.Tags.Contains("ready") });"""},
    {'text': 'Prove both paths: a boot with no config fails immediately, and a boot with a bad database fails readiness.',
     'code': """# missing config: OptionsValidationException at startup, container exits 1
# bad db: /health/ready returns 503, the load balancer removes the instance"""}],
   'final': 'A boot that refuses to start without its configuration, a readiness check that knows about the database, and two tests that fail if either regresses.'},
]

PAGE['worked'] += [
  {'title': 'The migration that ran on every replica at once',
   'problem': 'A service applied EF Core migrations at startup with Database.Migrate(). It worked with one replica. After scaling to six, every deploy produced duplicate key errors, half applied migrations, and once a lock timeout that left two migrations partially applied.',
   'steps': [
    {'text': 'Reproduce with two replicas: the race is deterministic once you look for it.',
     'code': """docker compose up --scale api=3
# Npgsql.PostgresException: 23505: duplicate key value violates unique constraint "PK_MigrationsHistory\""""},
    {'text': 'Stop migrating at startup: generate an idempotent script at build time and review it.',
     'code': """dotnet ef migrations script --idempotent -o migrate.sql"""},
    {'text': 'Run the script as its own deploy step, once, before the new replicas start.',
     'code': """# pipeline: migrate job -> then rollout
psql "$CONN" -f migrate.sql"""},
    {'text': 'Keep a guard so a startup migration cannot come back.',
     'code': """if (app.Environment.IsProduction()) throw new InvalidOperationException("do not migrate at startup");"""},
    {'text': 'Make the migration itself safe under load: add nullable, backfill, then constrain.',
     'code': """ALTER TABLE orders ADD COLUMN courier_id bigint;      -- fast, no rewrite
UPDATE orders SET courier_id = 7 WHERE courier_id IS NULL;  -- batched
ALTER TABLE orders ALTER COLUMN courier_id SET NOT NULL;    -- only after backfill"""}],
   'final': 'Migrations as a reviewed script in the pipeline, one runner, and a schema change that is safe to apply while the old version is still serving.'},
  {'title': 'The scoped service in a singleton that only failed under load',
   'problem': 'A cache class was registered as a singleton and took an AppDbContext. It worked in development and in every test. In production, under concurrency, requests started failing with "a second operation was started on this context" and connections were never released.',
   'steps': [
    {'text': 'Turn on scope validation, which the development container does by default and production does not.',
     'code': """builder.Host.UseDefaultServiceProvider(o => { o.ValidateScopes = true; o.ValidateOnBuild = true; });"""},
    {'text': 'Read the error for what it says: a singleton cannot consume a scoped service.',
     'code': """// InvalidOperationException: Cannot consume scoped service 'AppDbContext' from singleton 'PriceCache'"""},
    {'text': 'Fix the lifetime properly: the cache does not need the context, it needs a scope per operation.',
     'code': """public sealed class PriceCache(IServiceScopeFactory scopes) : IPriceCache
{
    public async Task<decimal> GetAsync(string sku, CancellationToken ct)
    {
        using var scope = scopes.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        return await db.Prices.Where(p => p.Sku == sku).Select(p => p.Amount).FirstAsync(ct);
    }
}"""},
    {'text': 'Or make the cache genuinely scope free, and keep the database access in a scoped service it calls.',
     'code': """builder.Services.AddSingleton<PriceCache>();     // holds only a factory
builder.Services.AddScoped<PriceReader>();       // holds the DbContext"""},
    {'text': 'Keep ValidateScopes on in production, so the next one fails at deploy.',
     'code': """// production startup now fails fast instead of failing at 400 rps"""}],
   'final': 'Scope validation on everywhere, a singleton that creates its own scope, and a deploy that refuses to start with a captive dependency.'},
]

PAGE['mistakes'] = [
  {'title': 'Shipping the SDK image to production',
   'wrong': 'FROM mcr.microsoft.com/dotnet/sdk:10.0\nCOPY . .\nCMD ["dotnet", "run"]',
   'right': 'build in the SDK image, copy the publish output into the aspnet runtime image',
   'why': 'The SDK is a compiler, a package cache and a CLI, so the image is around ten times larger, the attack surface is bigger, and startup includes a build. You find it as a 1GB image, a 40 second cold start and a readiness probe that times out during a rolling deploy. Use a multi stage build, and put an image size budget in CI.'},
  {'title': 'Registering a singleton that depends on a scoped service',
   'wrong': 'services.AddSingleton<PriceCache>();   // constructor takes AppDbContext',
   'right': 'match the lifetimes, or inject IServiceScopeFactory and create a scope',
   'why': 'The singleton captures one scoped instance for the life of the process, which is not thread safe and never disposed, so you get concurrent-operation errors and a connection that is never returned to the pool. You find it as "a second operation was started on this context", under load only. Turn on ValidateScopes and ValidateOnBuild in every environment so it fails at startup instead.'},
  {'title': 'Validating configuration on first use instead of at startup',
   'wrong': 'var cs = builder.Configuration["Db:ConnectionString"];   // null until it fails',
   'right': 'AddOptions().Bind().Validate().ValidateOnStart()',
   'why': 'A missing value becomes a runtime exception on the first request that needs it, which is usually after the deploy has already replaced the healthy version. You find it as a service that starts, passes a shallow health check and 500s on real traffic. Bind to a typed object, validate the shape, and fail the boot so the orchestrator keeps the old version running.'},
  {'title': 'One health endpoint that checks everything',
   'wrong': 'app.MapHealthChecks("/health");   // includes database, cache, and a partner API',
   'right': 'two endpoints, one predicate each, with tags',
   'why': 'If liveness checks a slow dependency, the orchestrator restarts healthy pods during a partner incident and turns a degradation into an outage. You find it as pods restarting in a loop while the logs show nothing wrong with the process itself. Split it: liveness reports the process, readiness reports the dependencies, and only readiness removes an instance from the load balancer.'},
  {'title': 'Running migrations from every replica at startup',
   'wrong': 'db.Database.Migrate();   // in Program.cs, runs per instance',
   'right': 'an idempotent script applied once by the deploy pipeline',
   'why': 'Several replicas race on the same migration history table, which produces duplicate key errors, lock timeouts and occasionally a half applied schema. You find it the first time you scale past one replica. Generate an idempotent script, run it as its own step before the rollout, and keep the migration itself expand and contract so the old version keeps working.'},
]

PAGE['interview'] = [
  {'q': 'What happens between C# source and running machine code?',
   'a': 'The compiler emits IL into an assembly. At run time the CLR loads it and the JIT compiles each method on first use, with tiered compilation re-optimising hot methods. ReadyToRun ships precompiled code to cut startup, and NativeAOT compiles the whole application ahead of time at the cost of some reflection and dynamic loading.'},
  {'q': 'Framework dependent or self contained publish?',
   'a': 'Framework dependent is small and needs the matching runtime installed, which is fine when the base image provides it. Self contained bundles the runtime, so the image is larger and the deployment is independent of the host. For containers I use framework dependent with the matching aspnet image, and reach for AOT when startup time is the constraint.'},
  {'q': 'Explain the middleware order in ASP.NET Core and why it matters.',
   'a': 'Middleware runs in registration order and each can short circuit. The exception handler must be first to catch everything below it, authentication must precede authorization, and routing must precede anything that reads the endpoint. Getting it wrong produces 401s for authenticated users or exceptions that never reach the handler.'},
  {'q': 'What is the difference between IOptions, IOptionsSnapshot and IOptionsMonitor?',
   'a': 'IOptions is a singleton snapshot read once, IOptionsSnapshot is recomputed per request, and IOptionsMonitor gives the current value plus change notifications. If configuration can change without a restart, only the monitor sees it. For almost everything else, IOptions plus ValidateOnStart is enough.'},
  {'q': 'How do service lifetimes work, and what is a captive dependency?',
   'a': 'Transient is per resolution, scoped is per request, singleton is per process. A captive dependency is a longer lived service holding a shorter lived one, like a singleton taking a scoped DbContext: it becomes effectively a singleton, which is not thread safe and never disposed. ValidateScopes catches it at startup.'},
  {'q': 'How do you run background work in an ASP.NET Core app?',
   'a': 'An IHostedService or BackgroundService registered with the host, with its own scope created from IServiceScopeFactory because there is no request to borrow one from, and a CancellationToken honoured on shutdown. For anything long or bursty I use a real queue so the work survives a restart.'},
  {'q': 'Why does EF Core sometimes load a whole table?',
   'a': 'Because the query left the translatable subset: a method the provider cannot translate to SQL, or an AsEnumerable/ToList in the middle of the chain moves evaluation to memory. It shows up as a query with no WHERE clause and a page that gets slower as the table grows. Keep the projection translatable and check the generated SQL.'},
  {'q': 'What is the difference between liveness and readiness?',
   'a': 'Liveness asks whether the process is alive and should be restarted if not; readiness asks whether it can serve traffic, which means its dependencies are reachable. One endpoint for both means a slow dependency restarts healthy pods. Separate paths, separate predicates, and readiness removes the instance from the load balancer without killing it.'},
  {'q': 'How do you deploy schema changes with zero downtime?',
   'a': 'Expand and contract: add the new column nullable, deploy code that writes both, backfill in batches, then add the constraint, then remove the old path. Migrations run once from the pipeline as an idempotent script, not from each replica at startup, and every step is safe while the previous version is still serving.'},
  {'q': 'How would you cut the memory and startup time of a .NET service in a container?',
   'a': 'Start with measurement: dotnet-counters for the runtime, the image size, and the time to first response. Then the usual wins: runtime image instead of SDK, ReadyToRun or AOT for startup, Server GC off for small containers, trimming where it is safe, and removing the startup work that should be a background job.'},
]

PAGE['practice'] = [
  {'task': 'Take a minimal API and make it production shaped: options validated at startup, health checks split into live and ready, structured logging, and a multi stage Dockerfile under 200MB. Prove the failure paths.',
   'good': 'A container that exits non-zero with a missing config, a readiness endpoint that returns 503 when the database is down, an image under the budget, and a startup time you measured. A good answer explains which failure each piece catches.'},
  {'task': 'Build a BackgroundService that processes an outbox table every five seconds, with its own scope, a cancellation token, and a test that proves it stops cleanly on shutdown.',
   'good': 'No captive dependencies, a log line per batch, a clean stop within the shutdown timeout, and a test that sends SIGTERM mid batch. A good answer says what happens to an in-flight batch on shutdown.'},
  {'task': 'Deploy a service with EF Core migrations from a pipeline instead of at startup, and show what happens with three replicas before and after.',
   'good': 'The duplicate key error reproduced with three replicas, then a migrate job that runs once before the rollout, and a schema change that is safe while the old version serves. A good answer explains expand and contract.'},
]

PAGE['next'] = [
  ('.NET documentation', 'https://learn.microsoft.com/en-us/dotnet/'),
  ('ASP.NET Core fundamentals', 'https://learn.microsoft.com/en-us/aspnet/core/fundamentals/'),
  ('.NET support policy and release schedule', 'https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core'),
  ('EF Core, migrations', 'https://learn.microsoft.com/en-us/ef/core/managing-schemas/migrations/'),
]

COMPANY = [
 {'title': 'The service that was killed every night for using too much memory',
  'context': 'A .NET API moved from Windows servers to Linux containers. It ran fine on a VM with 8GB. In a container limited to 1GB it was OOMKilled almost every night, at the same time as a nightly report. The team doubled the limit twice before anyone looked at the garbage collector.',
  'flow': [
   {'step': 'The GC had no idea it was in a container, so it sized its heap against the host rather than the limit.',
    'code': """ENV DOTNET_RUNNING_IN_CONTAINER=true   # the runtime needs this to respect limits"""},
   {'step': 'Server GC was on, which assumes many cores and a big heap, and that is the wrong default for a small container.',
    'code': """ENV DOTNET_gcServer=0
ENV DOTNET_GCHeapHardLimit=0x20000000   # 512MB, if the limit must be explicit"""},
   {'step': 'The nightly report allocated large buffers per row, which went to the large object heap and were never pooled.',
    'code': """var buffer = new byte[256 * 1024];      // 85KB+ goes to the LOH, every row
// var buffer = ArrayPool<byte>.Shared.Rent(256 * 1024);"""},
   {'step': 'The measurements after the change, on the same workload and the same limit.',
    'code': """# before: peak 1.9GB, OOMKilled nightly, gen2 every 25s
# after:  peak 480MB, 72 hours stable, gen2 every 6 minutes"""}],
  'failures': [
   {'what': 'The memory limit was doubled, twice.',
    'why': 'The heap was sized against the host and the report allocated without pooling, so any limit was a bigger wall with the same growth behind it.',
    'fix': 'Tell the runtime it is in a container, choose the GC mode deliberately, and remove the allocation before raising a limit.'},
   {'what': 'Server GC was left at its default because it is "the production setting".',
    'why': 'Server GC trades memory for throughput and assumes multiple cores and plenty of RAM; in a small container it is the reason the process is killed.',
    'fix': 'Set the GC mode per deployment shape: workstation GC for a small container, server GC only when the container is sized for it.'},
   {'what': 'The nightly report was treated as a separate problem from the OOM.',
    'why': 'It was the only workload that allocated large buffers, and it ran at the same hour every night, which made the correlation easy to see and easy to ignore.',
    'fix': 'Look at what changed at the time of the crash before looking at the limit: the workload and the limit are usually both involved.'}],
  'question': 'What does your runtime think its memory limit is, and what allocates the most in the hour before your worst incident?'},
 {'title': 'The deploy that returned 502 for forty seconds every time',
  'context': 'A team deployed several times a day and every deploy produced a burst of 502s for about forty seconds. The containers were healthy, the health checks passed, and the logs showed requests being cut off mid-response.',
  'flow': [
   {'step': 'The old instance was stopped as soon as the new one was ready, without waiting for in-flight requests.',
    'code': """# default shutdown timeout is 30s, and nothing was draining"""},
   {'step': 'Readiness was still returning 200 while the process was shutting down, so the load balancer kept sending traffic to it.',
    'code': """app.MapHealthChecks("/health/ready", new() { Predicate = _ => !_shuttingDown });"""},
   {'step': 'The shutdown path was made explicit: mark unready, wait, then stop accepting, then drain.',
    'code': """builder.Services.Configure<HostOptions>(o => o.ShutdownTimeout = TimeSpan.FromSeconds(20));
app.Lifetime.ApplicationStopping.Register(() => _shuttingDown = true);"""},
   {'step': 'Long requests got a cancellation token that fires on shutdown, so they finish or fail fast instead of hanging.',
    'code': """public async Task<IActionResult> Report(CancellationToken ct)   // cancelled on shutdown"""}],
  'failures': [
   {'what': 'The health check interval was shortened to speed the rollout.',
    'why': 'A faster probe does not change what the instance reports: it was reporting ready while draining, so the load balancer kept routing to it.',
    'fix': 'Make readiness depend on the shutdown state, so the instance removes itself before it stops listening.'},
   {'what': 'The shutdown timeout was raised to two minutes to stop the 502s.',
    'why': 'A longer timeout keeps a half dead instance in the pool for longer, and the deploy takes two minutes instead of forty seconds.',
    'fix': 'Drain deliberately: unready, then a short grace period, then cancel long requests, and keep the total inside the orchestrator grace period.'},
   {'what': 'Only the endpoint was load tested, never a deploy under load.',
    'why': 'The failure only exists in the transition, so a test of the steady state can never see it.',
    'fix': 'Run a load test across a deploy in staging and count non-2xx responses; that number is the only proof the fix worked.'}],
  'question': 'During a deploy, what tells the load balancer to stop sending traffic, and how long before the process exits?'},
]

PROJECTS = [
 {'title': 'A production shaped minimal API',
  'brief': 'Build a small API with validated options at startup, split liveness and readiness, structured logging, a multi stage Dockerfile under 200MB, and a startup time you can defend.',
  'time': 'A weekend',
  'stack': '.NET 10, ASP.NET Core minimal APIs, Docker',
  'steps': [
   {'text': 'Bind and validate configuration, and make the app refuse to start without it.',
    'code': """builder.Services.AddOptions<ApiOptions>().Bind(cfg.GetSection("Api")).ValidateOnStart();"""},
   {'text': 'Split the health endpoints and give readiness a real dependency check.',
    'code': """app.MapHealthChecks("/health/live", new() { Predicate = _ => false });"""},
   {'text': 'Add request logging with a correlation id, and a warning for slow requests.',
    'code': """app.Use(async (ctx, next) => { var sw = Stopwatch.StartNew(); await next(); /* log */ });"""},
   {'text': 'Publish into a runtime image and measure size and startup.',
    'code': """docker images api --format '{{.Size}}'; docker run --rm api dotnet api.dll"""}],
  'done': ['A container under 200MB that starts in under 3 seconds.', 'A boot that exits non-zero when configuration is missing.', 'A readiness endpoint that returns 503 when the database is down.', 'A startup log line with the build version and environment.'],
  'learn': 'The platform pieces are the product: config, health, logging and the image are what make a service operable.'},
 {'title': 'An outbox publisher as a background service',
  'brief': 'Write to an outbox table in the same transaction as the business change, then publish from a BackgroundService with its own scope, at-least-once delivery and idempotent consumers.',
  'time': 'A weekend',
  'stack': '.NET, EF Core, a queue or a log file you can inspect',
  'steps': [
   {'text': 'Write the row in the same transaction as the business change, so the event cannot be lost.',
    'code': """db.Outbox.Add(new OutboxMessage(order.Id, payload)); await db.SaveChangesAsync(ct);"""},
   {'text': 'Publish from a BackgroundService with its own scope and a batch size.',
    'code': """using var scope = _scopes.CreateScope();"""},
   {'text': 'Make delivery idempotent: a published_at column and a consumer that dedupes by event id.',
    'code': """UPDATE outbox SET published_at = now() WHERE id = ANY(@ids)"""},
   {'text': 'Prove it survives a restart mid batch: kill the process, restart, and check nothing is lost or double applied.',
    'code': """docker kill api && docker start api"""}],
  'done': ['An event that is written once and published at least once.', 'A consumer that is safe to call twice.', 'A restart test showing no lost or duplicated effects.', 'A log line per batch with the count and the lag.'],
  'learn': 'Reliable messaging is a database pattern first and a queue pattern second.'},
 {'title': 'A zero downtime schema change',
  'brief': 'Add a NOT NULL column to a live table with three replicas serving traffic, using expand and contract, an idempotent migration script in the pipeline, and a load test across the deploy.',
  'time': 'An evening',
  'stack': '.NET, EF Core, Postgres, a load generator',
  'steps': [
   {'text': 'Add the column as nullable and deploy code that writes both old and new paths.',
    'code': """ALTER TABLE orders ADD COLUMN courier_id bigint;"""},
   {'text': 'Backfill in batches while traffic runs.',
    'code': """UPDATE orders SET courier_id = 7 WHERE courier_id IS NULL AND id BETWEEN $1 AND $2;"""},
   {'text': 'Add the constraint, then remove the old path in a later deploy.',
    'code': """ALTER TABLE orders ALTER COLUMN courier_id SET NOT NULL;"""},
   {'text': 'Run a load test across the deploy and count non-2xx.',
    'code': """k6 run --vus 50 --duration 5m load.js"""}],
  'done': ['A migration applied once by the pipeline, not per replica.', 'Zero 5xx during the deploy under load.', 'A rollback plan for each step.', 'A note on which step is the point of no return.'],
  'learn': 'A schema change is a sequence of deploys, and each one has to be safe on its own.'},
]

INTERVIEW_KINDS = ["fundamentals", "practical", "fundamentals", "fundamentals", "fundamentals",
                   "practical", "debugging", "debugging", "system design", "practical"]

VIDEOS = {
 'The runtime: IL, JIT, AOT and the SDK': {
  'id': 'gCHoBJf4htg',
  'title': '.NET CLR Execution Model', 'channel': 'MyPassionFor.NET', 'length': '4:22', 'views': '49K',
  'why': 'Four minutes that draw the path from source to IL to JIT to machine code, which is the model you need before startup time or AOT makes sense.'},
 'Projects, NuGet and dependency hygiene': {
  'id': 'WW3bO1lNDmo',
  'title': 'What is NuGet? | Nuget 101 [1 of 5]', 'channel': 'dotnet', 'length': '3:56', 'views': '98K',
  'why': 'The official short explainer on packages, versions and where they come from. It does not cover central package management, so take that from the project file on this page.'},
 'The ASP.NET Core pipeline: middleware, routing and endpoints': {
  'id': 'UjiOVweDbws',
  'title': 'ASP.NET Core 6 .NET 6 for Beginners (Full Course)', 'channel': 'Viducation 101', 'length': '7:26:28', 'views': '109K',
  'why': 'A full course, not a topic video: watch the middleware and routing chapters, which build the pipeline in order and show the request flow. Use this page for the current version, since the course predates .NET 10.'},
 'Configuration and options, validated at startup': {
  'id': 'SEuZJLCPfTg',
  'title': 'ASP.NET Core Tutorial #7: Configuration and the Options Pattern', 'channel': 'Sysvora', 'length': '8:25', 'views': '6',
  'why': 'A six view video, and the only one found that shows the options pattern with validation rather than a plain configuration lookup. Watch it for the binding, and read ValidateOnStart here because it is the part that prevents the 3am incident.'},
 'Hosting, lifetimes and background work': {
  'id': 'V-8HlozCTOU',
  'title': 'Dependency Injection in ASP.NET Core: Singleton vs Scoped vs Transient Explained!', 'channel': 'Poorna Soysa', 'length': '13:37', 'views': '23K',
  'why': 'The lifetimes explained with the failure each one causes, which is the part that matters. Background services are covered by the code on this page rather than the video.'},
 'Data access: EF Core, migrations and pooling': {
  'id': 'qkJ9keBmQWo',
  'title': 'Entity Framework Best Practices - Should EFCore Be Your Data Access of Choice?', 'channel': 'IAmTimCorey', 'length': '2:33:32', 'views': '862K',
  'why': 'Two and a half hours on doing EF Core well: tracking, projections, pooling and where it stops being the right tool. The most watched serious treatment of the topic, and worth the time.'},
 'Observability: logging, health checks and metrics': {
  'id': 'k3V61hPW7_I',
  'title': '.Net Core Best Practices | Logging | Validation | Mapping | HealthCheck', 'channel': 'Salih Cantekin', 'length': '1:32:43', 'views': '21K',
  'why': 'Covers logging, validation and health checks together, which is how they actually ship. Long, so use the logging and health check sections for this concept.'},
 'Build and deploy: publish modes, containers and what breaks': {
  'id': 'cWMztQwIQNs',
  'title': 'Docker Full Course For .NET Developers', 'channel': 'Julio Casal', 'length': '2:22:01', 'views': '90K',
  'why': 'A complete course on containerising .NET: multi stage builds, compose, and the image size work. The publish flags on this page are the part it covers quickly, so read them here.'},
}

DIAGRAMS = {"concept": {
  'The ASP.NET Core pipeline: middleware, routing and endpoints': {
    'svg': chain([
      {'t': 'Request arrives', 's': 'Kestrel hands it to the pipeline', 'f': 'fails here: no request id yet, so nothing downstream can be traced'},
      {'t': 'Exception handler', 's': 'first, so it wraps everything', 'f': 'fails here: registered later, it misses every exception above it'},
      {'t': 'Routing', 's': 'matches the URL to an endpoint', 'f': 'fails here: routing after authorization means there is no endpoint to authorize'},
      {'t': 'Authentication then authorization', 's': 'who you are, then may you', 'f': 'fails here: swapped order returns 401 for every authenticated request'},
      {'t': 'Endpoint runs', 's': 'delegate or controller action', 'f': 'fails here: a missing health path means the probe 404s and the pod never goes ready'},
    ]),
    'caption': 'One request through the pipeline, and the five ordering mistakes that break it.',
    'steps': steps(
      ('Request arrives', 'is handed from Kestrel to the first middleware', 'an HttpContext', 'with no correlation id middleware early, every log line from one request is unattributable: add it first, before anything that logs'),
      ('Exception handler', 'catches what everything below it throws', 'a response, instead of a dropped connection', 'registered after other middleware, it cannot see exceptions from the ones above it: it belongs at the top of the chain'),
      ('Routing', 'resolves the endpoint from the URL', 'an endpoint, with its metadata', 'routing after authentication and authorization leaves them without an endpoint to reason about, which is why the order is fixed'),
      ('Authentication then authorization', 'establish identity, then check permission', 'a ClaimsPrincipal, and a decision', 'reversing them returns 401 to authenticated users, and the endpoint looks broken while the code is fine'),
      ('Endpoint runs', 'executes the handler', 'a response, written back up the chain', 'health checks, static files and error pages are all endpoints in this model: a path that was never mapped is a 404 that your probe reports as unhealthy')),
  },
  'Hosting, lifetimes and background work': {
    'svg': chain([
      {'t': 'Host starts', 's': 'builds the container, validates it', 'f': 'fails here: ValidateOnBuild off means a missing registration fails at first request'},
      {'t': 'Singleton created', 's': 'one instance for the process', 'f': 'fails here: it captures a scoped service and holds it forever'},
      {'t': 'Request scope', 's': 'one scope per HTTP request', 'f': 'fails here: a scoped DbContext used after the request ends throws'},
      {'t': 'Background service', 's': 'no request, so it makes its own scope', 'f': 'fails here: injecting a scoped service directly pins one instance forever'},
      {'t': 'Shutdown', 's': 'cancellation, then disposal', 'f': 'fails here: work that ignores the token is killed mid batch'},
    ]),
    'caption': 'Lifetimes across one request and one background loop, and where they leak.',
    'steps': steps(
      ('Host starts', 'builds the service provider and validates registrations', 'a container that can resolve every service', 'with ValidateOnBuild off, a missing registration is a runtime error on the first request that needs it, which in production means a 500 rather than a failed deploy'),
      ('Singleton created', 'is created once and lives for the process', 'one instance, shared by every request', 'a singleton that takes a scoped service captures it: not thread safe, never disposed, and only visible under concurrency'),
      ('Request scope', 'wraps one HTTP request', 'a scope, and the services created in it', 'work that outlives the request, like a fire and forget task, keeps a disposed DbContext and fails at a random later moment'),
      ('Background service', 'runs with no request and no scope', 'its own scope, created per iteration', 'injecting a scoped service into a BackgroundService is the same captive bug: create a scope with IServiceScopeFactory every time'),
      ('Shutdown', 'signals cancellation and disposes the provider', 'a clean stop, within the host timeout', 'a loop that ignores the cancellation token is killed mid batch: honour the token, and keep the batch short enough to finish inside the shutdown window')),
  },
}}
